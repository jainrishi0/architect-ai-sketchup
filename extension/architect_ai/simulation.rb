# frozen_string_literal: true

require 'json'
require 'fileutils'
require 'tmpdir'

module ArchitectAI
  # Live simulation of the built house: sun path and shadow study, daylight, ventilation, areas and the rule check, in one
  # report. Everything is worked out from the real model: the window schedule and room outlines the house was built from
  # (stored on the house group), SketchUp's own sun for the site (Site.apply_sun sets latitude / longitude / time zone),
  # the 10-year wind rose and facade obstruction of the stored site lookup, Floorplan.info for the areas and the rule
  # results the house QA stored at build time (House 'validation'). Nothing is looked up on the network here.
  #
  # Rules used (planning guidance from the repo knowledge base, not code compliance; a qualified person confirms):
  #   daylight   glazing >= 1/10 of the floor of a habitable room (KB kitchen.window 0.1 ratio; CI001 hard rule 1/10;
  #              NBC 2016 Part 8 lighting and ventilation as summarised in INDIA_BYELAWS / PRO_PROGRESS)
  #   ventilation openable area >= 1/20 of the floor of a habitable room (same source); a bath or WC needs 0.3 m2 of
  #              window or ventilator or an adjacent shaft (KB bath.ventilation, 0.3 m2 with a side of 0.3 m)
  # An opening only counts as glazing when it is an exterior window with a window part: "open (unglazed)" openings,
  # passages, door frames and doors never count as glazing.
  module Simulation
    DAYLIGHT_MIN = 0.10
    OPENABLE_MIN = 0.05
    BATH_VENT_M2 = 0.3
    HABITABLE = %w[bedroom living dining kitchen study].freeze
    WET = %w[bathroom toilet wc utility].freeze
    DATES = [['21 Mar', 3, 21], ['21 Jun', 6, 21], ['21 Dec', 12, 21]].freeze
    # share of a window that opens: sliding leaves open half, a casement nearly all, a french door most, an open
    # (unglazed) opening all of it (it ventilates but is not glazing)
    OPENABLE = { 'casement' => 0.9, 'sliding' => 0.5, 'french' => 0.8, 'open (unglazed)' => 1.0 }.freeze
    NEAR_WALL_MM = 600
    SUN_STEP_MIN = 30
    # model azimuth (clockwise from +Y) + this factor x NorthAngle = compass azimuth; checked against SketchUp's sun in the test
    NORTH_SIGN = -1

    def self.model = Sketchup.active_model

    # ---- small helpers ---------------------------------------------------------------------------------------------
    def self.num(v)
      s = v.to_s.strip
      s.empty? ? nil : Float(s)
    rescue ArgumentError, TypeError
      nil
    end

    def self.compass_name(deg)
      %w[N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW][((deg % 360) / 22.5 + 0.5).floor % 16]
    end

    def self.cardinal(deg) = %w[N E S W][(((deg % 360) + 45) / 90).floor % 4]

    def self.angle_diff(a, b) = ((a - b + 540) % 360 - 180).abs

    def self.inside?(poly, x, y)
      ins = false
      j = poly.size - 1
      poly.each_with_index do |(xi, yi), i|
        xj, yj = poly[j]
        ins = !ins if (yi > y) != (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi
        j = i
      end
      ins
    end

    # nearest point of a polygon boundary: [distance, outward unit normal [nx, ny]]
    def self.nearest_edge(poly, x, y)
      best = nil
      poly.each_with_index do |(ax, ay), i|
        bx, by = poly[(i + 1) % poly.size]
        dx = bx - ax
        dy = by - ay
        len2 = dx * dx + dy * dy
        next if len2.zero?

        t = [[((x - ax) * dx + (y - ay) * dy) / len2, 0.0].max, 1.0].min
        px = ax + t * dx
        py = ay + t * dy
        d = Math.hypot(x - px, y - py)
        next unless best.nil? || d < best[0]

        len = Math.sqrt(len2)
        n = [dy / len, -dx / len]
        eps = 50.0
        n = [-n[0], -n[1]] if inside?(poly, px + n[0] * eps, py + n[1] * eps) # pointing into the room: flip to outward
        best = [d, n]
      end
      best
    end

    # ---- the site and SketchUp's sun -------------------------------------------------------------------------------
    def self.site = Site.last

    def self.shadow_state(si)
      { 'time' => si['ShadowTime'], 'shadows' => si['DisplayShadows'], 'north' => si['NorthAngle'], 'lat' => si['Latitude'],
        'lon' => si['Longitude'], 'tz' => si['TZOffset'] }
    end

    def self.restore_shadows(si, st)
      si['ShadowTime'] = st['time']
      si['DisplayShadows'] = st['shadows']
      si['NorthAngle'] = st['north']
    end

    # SketchUp reads the clock fields of ShadowTime in its own way (version dependent); the offset that makes the sun noon at
    # the solar noon of the site is found once per run on the equinox: naive local clock, minus the zone offset, or plus it.
    def self.calibrate(si, tz)
      best = [-999.0, 0]
      [0, -tz * 3600, tz * 3600].each do |shift|
        si['ShadowTime'] = Time.utc(Time.now.year, 3, 21, 12, 0) + shift
        v = si['SunDirection']
        alt = v ? v.z : -1.0
        best = [alt, shift] if alt > best[0] + 1e-6
      end
      @shift = best[1]
    end

    def self.set_time(si, _tz, month, day, hour, min = 0, year = Time.now.year)
      si['ShadowTime'] = Time.utc(year, month, day, hour, min) + (@shift || 0)
    end

    # SketchUp's sun at a local time: { vec: unit vector towards the sun (model space), alt, az (model azimuth from +Y) }
    def self.sun_at(si, tz, month, day, hour, min = 0)
      set_time(si, tz, month, day, hour, min)
      v = si['SunDirection']
      return nil unless v

      v = v.reverse if v.z.negative? && hour.between?(9, 15) # SketchUp points the vector at the sun; guard against the reverse
      alt = Math.asin([[v.z, 1.0].min, -1.0].max) * 180 / Math::PI
      { 'vec' => [v.x, v.y, v.z], 'alt' => alt, 'az' => (Math.atan2(v.x, v.y) * 180 / Math::PI) % 360 }
    end

    def self.north_angle(si) = si['NorthAngle'].to_f

    def self.compass_of(model_az, north) = (model_az + NORTH_SIGN * north) % 360

    # sun samples for a date: every SUN_STEP_MIN minutes while the sun is above the horizon
    def self.day_samples(si, tz, month, day)
      out = []
      (5 * 60..19 * 60).step(SUN_STEP_MIN) do |m|
        s = sun_at(si, tz, month, day, m / 60, m % 60)
        out << s if s && s['alt'] > 2.0
      end
      out
    end

    # ---- the house: rooms, windows ---------------------------------------------------------------------------------
    # rooms (Floorplan.info rows joined with the stored outlines), windows (schedule joined to the room they light)
    def self.collect(house)
      info = Floorplan.info(house)
      rows = info['storeys'].flat_map { |st| st['rooms'].map { |r| r.merge('storey' => st['name']) } }
      stored = House.read(house, 'rooms', [])
      outlines = stored.to_h { |r| [r['id'], Array(r['outline']).map { |p| [p[0].to_f, p[1].to_f] }] }
      rooms = rows.map { |r| r.merge('outline' => outlines[r['id']] || []) }
      sched = House.read(house, 'schedule', [])
      tr = house.transformation
      windows = []
      unglazed = []
      interior = 0
      sched.each do |o|
        next unless o['kind'] == 'window'

        if !o['exterior']
          interior += 1
          next
        end
        room = nearest_room(rooms, o)
        entry = { 'ref' => o['ref'], 'storey' => o['storey'], 'family' => o['family'], 'width_mm' => o['width_mm'], 'height_mm' => o['height_mm'],
                  'sill_mm' => o['sill_mm'], 'room_id' => room && room[0]['id'], 'glazed' => o['family'] != 'open (unglazed)' }
        if room
          n = room[1]
          v = Geom::Vector3d.new(n[0], n[1], 0).transform(tr)
          entry['normal'] = [v.x / v.length, v.y / v.length]
          entry['model_az'] = (Math.atan2(v.x, v.y) * 180 / Math::PI) % 360
        end
        # an open (unglazed) opening ventilates but never counts as glazing
        unglazed << entry.reject { |k, _| %w[normal model_az glazed].include?(k) }.merge('counted_as_glazing' => false) unless entry['glazed']
        windows << entry
      end
      # door-kind exterior openings are never glazing: listed so the page can say what was left out
      sched.each do |o|
        next unless o['kind'] != 'window' && o['exterior']

        unglazed << { 'ref' => o['ref'], 'storey' => o['storey'], 'family' => o['family'], 'width_mm' => o['width_mm'], 'counted_as_glazing' => false,
                      'room_id' => nil }
      end
      { 'info' => info, 'rooms' => rooms, 'windows' => windows.reject { |w| w['room_id'].nil? }, 'unglazed' => unglazed, 'interior_windows' => interior }
    end

    # [room, outward normal] of the room whose boundary is nearest the opening (same storey, within a wall thickness)
    def self.nearest_room(rooms, o)
      x, y = o['centre']
      best = nil
      rooms.each do |r|
        next unless r['storey'] == o['storey'] && r['outline'].size >= 3

        d, n = nearest_edge(r['outline'], x.to_f, y.to_f)
        best = [r, n, d] if d <= NEAR_WALL_MM && (best.nil? || d < best[2])
      end
      best && [best[0], best[1]]
    end

    def self.glazing_m2(w) = w['glazed'] ? (w['width_mm'].to_f * w['height_mm'].to_f / 1e6) : 0.0

    def self.openable_m2(w)
      f = OPENABLE[w['family']] || 0.9
      w['width_mm'].to_f * w['height_mm'].to_f / 1e6 * f
    end

    # ---- per-room figures ------------------------------------------------------------------------------------------
    def self.obstruction_loss(site, cardinal)
      f = Array(site&.dig('obstruction', 'facades')).find { |x| x['facade'] == cardinal }
      f ? f['lost_pct'].to_f : 0.0
    end

    def self.sun_hours(win, samples_by_date, site, north)
      return nil unless win['normal']

      n = win['normal']
      comp = compass_of(win['model_az'], north)
      lost = obstruction_loss(site, cardinal(comp))
      out = {}
      samples_by_date.each do |label, ss|
        h = ss.count { |s| s['vec'][0] * n[0] + s['vec'][1] * n[1] > 0.05 } * SUN_STEP_MIN / 60.0
        out[label] = { 'open_sky_h' => h.round(1), 'after_obstruction_h' => (h * (1 - lost / 100.0)).round(1) }
      end
      out
    end

    def self.score(ratio, winter_h)
      (60 * [ratio / DAYLIGHT_MIN, 1.0].min + 15 * [[ratio - DAYLIGHT_MIN, 0].max / 0.05, 1.0].min + 25 * [winter_h / 2.0, 1.0].min).round
    end

    def self.wind_info(site)
      w = site&.dig('wind_rose')
      return nil unless w

      seas = w['prevailing_by_season'] || {}
      { 'annual_from_deg' => w.dig('prevailing', 'deg'), 'annual_from' => w.dig('prevailing', 'name'),
        'monsoon_from_deg' => seas.dig('Jun-Sep', 'deg'), 'monsoon_from' => seas.dig('Jun-Sep', 'name'),
        'winter_from_deg' => seas.dig('Dec-Feb', 'deg'), 'calm_pct' => w['calm_pct'] }
    end

    def self.wind_role(comp, wind_deg)
      return nil unless wind_deg

      d = angle_diff(comp, wind_deg)
      d <= 67.5 ? 'windward' : d >= 112.5 ? 'leeward' : 'side'
    end

    def self.rooms_report(data, samples, site, north)
      wind = wind_info(site)
      shafts = data['rooms'].select { |r| r['type'] == 'shaft' }
      data['rooms'].map do |r|
        wins = data['windows'].select { |w| w['room_id'] == r['id'] }
        area = r['area_m2'].to_f
        glaz = wins.sum { |w| glazing_m2(w) }
        openable = wins.sum { |w| openable_m2(w) }
        hab = HABITABLE.include?(r['type'])
        wet = WET.include?(r['type'])
        rows = wins.map do |w|
          comp = w['model_az'] && compass_of(w['model_az'], north)
          { 'ref' => w['ref'], 'family' => w['family'], 'glazed' => w['glazed'], 'width_mm' => w['width_mm'], 'height_mm' => w['height_mm'],
            'glazing_m2' => glazing_m2(w).round(2), 'openable_m2' => openable_m2(w).round(2),
            'compass_deg' => comp&.round(1), 'orientation' => comp && cardinal(comp), 'orientation_16' => comp && compass_name(comp),
            'wind' => wind && comp ? wind_role(comp, wind['annual_from_deg']) : nil,
            'sun_hours' => sun_hours(w, samples, site, north) }
        end
        dl = { 'applies' => hab, 'rule' => 'SIM-DL-1: glazing >= 1/10 of the floor (KB kitchen.window 0.1; CI001 hard rule; NBC 2016 Part 8 summary, confirm locally)',
               'glazing_m2' => glaz.round(2), 'glazing_to_floor' => area.positive? ? (glaz / area).round(3) : 0.0 }
        winter = rows.map { |w| w.dig('sun_hours', '21 Dec', 'after_obstruction_h') || 0 }.max || 0
        dl['direct_sun_h'] = DATES.to_h { |l, _, _| [l, rows.map { |w| w.dig('sun_hours', l, 'after_obstruction_h') || 0 }.sum.round(1)] }
        dl['best_window_winter_h'] = winter
        if hab
          dl['pass'] = dl['glazing_to_floor'] >= DAYLIGHT_MIN - 1e-9
          dl['score'] = score(dl['glazing_to_floor'], winter)
          dl['grade'] = dl['score'] >= 85 ? 'good' : dl['score'] >= 60 ? 'adequate' : 'poor'
        end
        orients = rows.map { |w| w['orientation'] }.compact.uniq
        walls = orients.size
        cross = walls >= 2
        vent = { 'applies' => hab || wet,
                 'rule' => hab ? 'SIM-VT-1: openable area >= 1/20 of the floor (NBC 2016 Part 8 summary, confirm locally)' :
                                'SIM-VT-2: bath or WC window / ventilator >= 0.3 m2 or an adjacent shaft (KB bath.ventilation)',
                 'openable_m2' => openable.round(2), 'openable_to_floor' => area.positive? ? (openable / area).round(3) : 0.0,
                 'wall_orientations' => orients, 'cross_ventilation' => cross }
        if wind
          roles = rows.map { |w| w['wind'] }.compact
          vent['wind'] = { 'prevailing_from' => wind['annual_from'], 'prevailing_from_deg' => wind['annual_from_deg'], 'roles' => roles.tally,
                           'through_flow' => roles.include?('windward') && roles.include?('leeward') ? 'good' : roles.include?('windward') ? 'inlet only' : roles.include?('leeward') ? 'outlet only' : 'none' }
        end
        if hab
          vent['pass'] = vent['openable_to_floor'] >= OPENABLE_MIN - 1e-9
        elsif wet
          shaft = shafts.any? { |s| s['storey'] == r['storey'] && near_rooms?(r, s) }
          vent['shaft_adjacent'] = shaft
          vent['pass'] = openable >= BATH_VENT_M2 || shaft
        end
        { 'id' => r['id'], 'name' => r['name'], 'type' => r['type'], 'storey' => r['storey'], 'area_m2' => area, 'area_ft2' => r['area_ft2'],
          'windows' => rows, 'daylight' => dl, 'ventilation' => vent }
      end
    end

    def self.near_rooms?(a, b)
      a['outline'].any? { |(x, y)| nearest_edge(b['outline'], x, y)&.first.to_f <= 400 } && b['outline'].size >= 3
    end

    # ---- issues: simulation findings + the stored rule results -----------------------------------------------------
    def self.issues_for(rooms, house, data, wind)
      out = []
      rooms.each do |r|
        if r['daylight']['applies'] && !r['daylight']['pass']
          out << { 'scope' => r['id'], 'room' => r['name'], 'id' => 'SIM-DL-1', 'status' => 'fail',
                   'message' => "#{r['name']}: glazing is #{(r['daylight']['glazing_to_floor'] * 100).round(1)} % of the floor, below 10 %",
                   'fix' => "Add or widen a window in an outer wall: about #{[(r['area_m2'] * DAYLIGHT_MIN - r['daylight']['glazing_m2']), 0].max.round(2)} m2 more glazing", 'source' => r['daylight']['rule'] }
        end
        v = r['ventilation']
        next unless v['applies']

        if v.key?('pass') && !v['pass']
          out << { 'scope' => r['id'], 'room' => r['name'], 'id' => WET.include?(r['type']) ? 'SIM-VT-2' : 'SIM-VT-1',
                   'status' => WET.include?(r['type']) ? 'warn' : 'fail',
                   'message' => WET.include?(r['type']) ? "#{r['name']}: no window or ventilator of 0.3 m2 and no adjacent shaft" : "#{r['name']}: openable area is #{(v['openable_to_floor'] * 100).round(1)} % of the floor, below 5 %",
                   'fix' => WET.include?(r['type']) ? 'Put a window or ventilator (0.3 m2, side 0.3 m) in an outer wall, or a shaft beside the room' : 'Use opening sashes (casement) or enlarge the window', 'source' => v['rule'] }
        end
        if HABITABLE.include?(r['type']) && !v['cross_ventilation']
          out << { 'scope' => r['id'], 'room' => r['name'], 'id' => 'SIM-VT-3', 'status' => 'warn',
                   'message' => "#{r['name']}: openings on #{v['wall_orientations'].size} wall orientation only, no cross ventilation",
                   'fix' => 'Add a window or ventilator on a second outer wall, or keep the door open to a ventilated passage', 'source' => 'planning guidance: openings on two walls' }
        end
        if v.dig('wind', 'through_flow') == 'none' && !v['wall_orientations'].empty?
          out << { 'scope' => r['id'], 'room' => r['name'], 'id' => 'SIM-VT-4', 'status' => 'warn',
                   'message' => "#{r['name']}: windows face #{v['wall_orientations'].join('/')} but the prevailing wind is from #{v['wind']['prevailing_from']}: they are side-on to it",
                   'fix' => 'A window on the windward or leeward wall would catch the breeze', 'source' => 'site wind rose' }
        end
      end
      qa = House.read(house, 'validation', {})
      Array(qa['results']).each do |x|
        next unless x['result'] == 'fail'

        st = %w[error blocker].include?(x['severity']) ? 'fail' : 'warn'
        out << { 'scope' => 'house', 'id' => x['id'], 'status' => st, 'message' => "#{x['description']}: #{Array(x['evidence']).first(3).join('; ')}",
                 'fix' => x['fix'], 'source' => x['source'], 'category' => x['category'], 'human_review' => x['human_review'] }
      end
      out
    end

    # ---- sim_report ------------------------------------------------------------------------------------------------
    # args: north_angle (deg, default the model setting; applied with the site), dates (not used here)
    def self.sim_report(args, &done)
      house = House.find or return done.call(false, 'Build the house first', nil)
      d = site or return done.call(false, 'Run a site lookup first (site_lookup): the sun and wind come from the site', nil)
      loc = d['location'] || {}
      si = model.shadow_info
      saved = shadow_state(si)
      begin
        si['NorthAngle'] = num(args['north_angle']) if num(args['north_angle'])
        tz = loc['utc_offset_h'].to_f
        si['Latitude'] = loc['lat'].to_f
        si['Longitude'] = loc['lon'].to_f
        si['TZOffset'] = tz
        calibrate(si, tz)
        north = north_angle(si)
        samples = DATES.to_h { |l, m, dd| [l, day_samples(si, tz, m, dd)] }
        data = collect(house)
        rooms = rooms_report(data, samples, d, north)
        issues = issues_for(rooms, house, data, d)
      ensure
        si['Latitude'] = saved['lat'] if saved['lat']
        si['Longitude'] = saved['lon'] if saved['lon']
        si['TZOffset'] = saved['tz'] if saved['tz']
        restore_shadows(si, saved)
      end
      info = data['info']
      hab = rooms.select { |r| r['daylight']['applies'] }
      scored = hab.map { |r| r['daylight']['score'] }
      by_orient = Hash.new(0.0)
      rooms.each { |r| r['windows'].each { |w| by_orient[w['orientation']] += w['glazing_m2'] if w['orientation'] } }
      fails = issues.count { |i| i['status'] == 'fail' }
      warns = issues.count { |i| i['status'] == 'warn' }
      summary = { 'status' => fails.positive? ? 'fail' : warns.positive? ? 'warn' : 'pass', 'fail' => fails, 'warn' => warns,
                  'pass' => hab.count { |r| r['daylight']['pass'] } + rooms.count { |r| r['ventilation']['applies'] && r['ventilation']['pass'] },
                  'rooms' => rooms.size }
      totals = info['totals'] || {}
      built_src = 'floor plan (centre lines + 230 mm wall)'
      if totals['built_up_m2'].nil?
        per = data['rooms'].group_by { |r| r['storey'] }.transform_values do |rs|
          pts = rs.flat_map { |r| r['outline'] }
          pts.empty? ? 0.0 : ((pts.map(&:first).max - pts.map(&:first).min + 460) * (pts.map(&:last).max - pts.map(&:last).min + 460) / 1e6).round(2)
        end
        info['storeys'].each { |st| st['built_up_m2'] ||= per[st['name']] }
        bu = per.values.sum
        totals = totals.merge('built_up_m2' => bu.round(2), 'built_up_ft2' => (bu * 10.7639).round(1))
        built_src = 'estimate: bounding box of the rooms plus the walls (no drafted plan stored on this house)'
      end
      res = {
        'site' => { 'name' => loc['name'] || loc['display_name'], 'lat' => loc['lat'], 'lon' => loc['lon'], 'utc_offset_h' => tz, 'north_angle' => north,
                    'wind' => wind_info(d), 'obstruction_used' => !d['obstruction'].nil? },
        'areas' => { 'built_up_source' => built_src, 'carpet_m2' => totals['interior_area_m2'], 'built_up_m2' => totals['built_up_m2'], 'carpet_ft2' => totals['interior_area_ft2'],
                     'built_up_ft2' => totals['built_up_ft2'], 'storeys' => info['storeys'].map { |s| { 'name' => s['name'], 'carpet_m2' => s['interior_area_m2'], 'built_up_m2' => s['built_up_m2'], 'rooms' => s['rooms'].size } } },
        'rooms' => rooms,
        'house' => { 'daylight_mean_score' => scored.empty? ? nil : (scored.sum.to_f / scored.size).round, 'habitable_rooms' => hab.size,
                     'daylight_pass' => hab.count { |r| r['daylight']['pass'] }, 'glazing_m2' => rooms.sum { |r| r['daylight']['glazing_m2'] }.round(2),
                     'glazing_to_carpet' => totals['interior_area_m2'].to_f.positive? ? (rooms.sum { |r| r['daylight']['glazing_m2'] } / totals['interior_area_m2']).round(3) : nil,
                     'glazing_by_orientation_m2' => by_orient.transform_values { |v| v.round(2) },
                     'cross_ventilated' => rooms.count { |r| HABITABLE.include?(r['type']) && r['ventilation']['cross_ventilation'] },
                     'sun_dates' => DATES.map(&:first) },
        'issues' => issues, 'summary' => summary,
        'excluded_openings' => data['unglazed'], 'interior_windows_ignored' => data['interior_windows'],
        'notes' => ['Planning guidance from the repo knowledge base, not code compliance; confirm with a qualified person.',
                    'Direct sun hours: SketchUp sun every 30 min against each window outward normal, reduced by the stored site obstruction (surrounding buildings, per facade); the house own overhangs and trees are not modelled.',
                    'Unglazed openings, passages, door frames and doors are never counted as glazing.']
      }
      done.call(true, "Simulation #{summary['status']}: #{rooms.size} rooms, carpet #{totals['interior_area_m2']} m2, " \
                      "daylight #{res['house']['daylight_pass']}/#{hab.size} habitable rooms pass, #{fails} fail, #{warns} warn", res)
    end

    # ---- sim_sun_set -----------------------------------------------------------------------------------------------
    # args: date YYYY-MM-DD (default 21 Jun this year), time HH:MM local (default 12:00), north_angle, show_shadows
    def self.sim_sun_set(args, &done)
      d = site or return done.call(false, 'Run a site lookup first (site_lookup)', nil)
      date = args['date'].to_s.empty? ? format('%04d-06-21', Time.now.year) : args['date'].to_s
      time = args['time'].to_s.empty? ? '12:00' : args['time'].to_s
      unless date =~ /\A(\d{4})-(\d{2})-(\d{2})\z/ && time =~ /\A(\d{1,2}):(\d{2})/
        return done.call(false, 'date is YYYY-MM-DD and time is HH:MM', nil)
      end

      y, mo, dd = date.scan(/\d+/).map(&:to_i)
      hh, mi = time.scan(/\d+/).first(2).map(&:to_i)
      north = num(args['north_angle']) || north_angle(model.shadow_info)
      # location, zone, north and shadows from the site (Site.apply_sun); the clock is set here, with the calibrated offset
      Site.apply_sun({ 'north_angle' => north, 'show_shadows' => args['show_shadows'] }) do |ok, text, sd|
        next done.call(false, text, nil) unless ok

        si = model.shadow_info
        calibrate(si, d.dig('location', 'utc_offset_h').to_f)
        set_time(si, 0, mo, dd, hh, mi, y)
        v = si['SunDirection']
        alt = Math.asin([[v.z, 1.0].min, -1.0].max) * 180 / Math::PI
        az = compass_of((Math.atan2(v.x, v.y) * 180 / Math::PI) % 360, north_angle(si))
        done.call(true, "#{text}; #{date} #{time}: sun #{alt.round(1)} deg high, compass azimuth #{az.round(1)} (#{compass_name(az)})",
                  sd.merge('date' => date, 'time' => time, 'altitude_deg' => alt.round(2), 'compass_azimuth_deg' => az.round(2), 'above_horizon' => alt.positive?))
      end
    end

    # ---- sim_shadow_study ------------------------------------------------------------------------------------------
    # args: dates ["2026-03-21", ...] (default 21 Mar / 21 Jun / 21 Dec), hours [9..17] or from_h/to_h/step_h, mode images|scenes|both
    # (default images), folder (default a temp folder), width (default 1280), north_angle
    def self.sim_shadow_study(args, &done)
      d = site or return done.call(false, 'Run a site lookup first (site_lookup)', nil)
      loc = d['location'] || {}
      si = model.shadow_info
      saved = shadow_state(si)
      year = Time.now.year
      dates = Array(args['dates']).map(&:to_s).reject(&:empty?)
      dates = DATES.map { |_, m, dd| format('%04d-%02d-%02d', year, m, dd) } if dates.empty?
      hours = Array(args['hours']).map { |h| num(h) }.compact
      if hours.empty?
        a = num(args['from_h']) || 9
        b = num(args['to_h']) || 17
        st = num(args['step_h']) || 1
        return done.call(false, 'step_h must be above 0', nil) unless st.positive?

        hours = (a..b).step(st).to_a
      end
      mode = %w[images scenes both].include?(args['mode'].to_s) ? args['mode'].to_s : 'images'
      return done.call(false, 'At most 60 shots in one study', nil) if dates.size * hours.size > 60

      folder = args['folder'].to_s.empty? ? File.join(Dir.tmpdir, 'ArchitectAI_shadow_study') : args['folder'].to_s
      FileUtils.mkdir_p(folder) if mode != 'scenes'
      width = (num(args['width']) || 1280).to_i.clamp(320, 3840)
      view = model.active_view
      height = (width * 9 / 16.0).round
      tz = loc['utc_offset_h'].to_f
      shots = []
      model.start_operation('ARCHITECT AI: shadow study', true)
      begin
        si['Latitude'] = loc['lat'].to_f
        si['Longitude'] = loc['lon'].to_f
        si['TZOffset'] = tz
        si['NorthAngle'] = num(args['north_angle']) if num(args['north_angle'])
        si['DisplayShadows'] = true
        calibrate(si, tz)
        north = north_angle(si)
        dates.each do |ds|
          m = ds.match(/\A(\d{4})-(\d{2})-(\d{2})\z/) or raise ArgumentError, "date #{ds} is not YYYY-MM-DD"
          hours.each do |h|
            hh = h.floor
            mi = ((h - hh) * 60).round
            set_time(si, tz, m[2].to_i, m[3].to_i, hh, mi, m[1].to_i)
            v = si['SunDirection']
            alt = Math.asin([[v.z, 1.0].min, -1.0].max) * 180 / Math::PI
            label = format('%s %02d:%02d', ds, hh, mi)
            shot = { 'date' => ds, 'time' => format('%02d:%02d', hh, mi), 'sun_altitude_deg' => alt.round(1),
                     'sun_compass_deg' => compass_of((Math.atan2(v.x, v.y) * 180 / Math::PI) % 360, north).round(1), 'above_horizon' => alt.positive? }
            if %w[images both].include?(mode)
              path = File.join(folder, format('shadow_%s_%02d%02d.png', ds, hh, mi))
              shot['image'] = path if view.write_image(filename: path, width: width, height: height, antialias: false, transparent: false)
            end
            if %w[scenes both].include?(mode)
              page = model.pages.add("SIM #{label}")
              page.update(Sketchup::Page::PAGE_USE_SHADOW_INFO) if defined?(Sketchup::Page::PAGE_USE_SHADOW_INFO)
              shot['scene'] = page.name
            end
            shots << shot
          end
        end
        model.commit_operation
      rescue StandardError
        model.abort_operation
        restore_shadows(si, saved)
        raise
      end
      restore_shadows(si, saved)
      done.call(true, "Shadow study: #{shots.size} shots (#{mode}) for #{loc['name'] || 'the site'}",
                { 'mode' => mode, 'folder' => mode == 'scenes' ? nil : folder, 'shots' => shots, 'dates' => dates, 'hours' => hours })
    end
  end

  module Actions
    def self.sim_report(args, &done) = guard(done) { Simulation.sim_report(args, &done) }
    def self.sim_sun_set(args, &done) = guard(done) { Simulation.sim_sun_set(args, &done) }
    def self.sim_shadow_study(args, &done) = guard(done) { Simulation.sim_shadow_study(args, &done) }
  end
end
