# frozen_string_literal: true

require 'json'
require 'date'
require 'fileutils'
require 'tmpdir'

module ArchitectAI
  # Site and climate: the owner gives a place (address, name, Google Maps link or lat/lon), the floor or height of the space
  # and optionally the facing of the main facade. The engine (site.py) reads the surroundings and the climate from free,
  # no-key services and works out the sun; this file runs it as a job, keeps the last result on the model so the page can
  # reload it, sets SketchUp shadows to the site and opens the place in the browser. No Google Maps API is used.
  module Site
    SITE_DICT = 'ArchitectAI_site'
    LAST_KEY = 'last'

    def self.model = Sketchup.active_model

    def self.num(v)
      s = v.to_s.strip
      s.empty? ? nil : Float(s)
    rescue ArgumentError, TypeError
      nil
    end

    # The last lookup stored on the model, or nil.
    def self.last
      raw = model.get_attribute(SITE_DICT, LAST_KEY)
      raw.is_a?(String) && !raw.empty? ? JSON.parse(raw) : nil
    rescue JSON::ParserError
      nil
    end

    def self.store(result)
      model.start_operation('ARCHITECT AI: store site lookup', true)
      model.set_attribute(SITE_DICT, LAST_KEY, JSON.generate(result))
      model.commit_operation
    rescue StandardError
      model.abort_operation
      raise
    end

    def self.summary(d)
      loc = d['location'] || {}
      kp = d.dig('climate', 'koppen')
      ann = d.dig('climate', 'annual')
      bits = [loc['name'] || loc['display_name'] || 'Site']
      bits << "Koppen #{kp['code']} (#{kp['name']})" if kp
      bits << "#{ann['tmean_c']} C mean, #{ann['precip_mm']} mm rain a year" if ann
      warn_n = Array(d['warnings']).size
      bits << "#{warn_n} part(s) unavailable" if warn_n.positive?
      bits.join(', ')
    end

    # args: query (address, place or pasted map link) or lat + lon; floor or height_m; facing_deg; radius_m; roof_area_m2;
    # default_levels; refresh (true = ignore the cache)
    def self.lookup(args, &done)
      params = { 'query' => args['query'].to_s.strip }
      %w[lat lon floor height_m facing_deg radius_m roof_area_m2 default_levels].each do |k|
        v = num(args[k])
        params[k] = v unless v.nil?
      end
      params['refresh'] = true if args['refresh'] == true
      # the plot outline drawn on the map: [[lat, lon], ...], the front edge (index, nil = nearest road) and the setbacks in metres
      plot = Array(args['plot']).map { |p| Array(p).first(2).map { |v| num(v) } }.select { |a, b| a && b && a.abs <= 90 && b.abs <= 180 }
      if plot.size >= 3
        params['plot'] = plot
        params['front_edge'] = num(args['front_edge']).to_i if num(args['front_edge'])
        sb = args['setbacks_m'].is_a?(Hash) ? args['setbacks_m'].to_h { |k, v| [k.to_s, num(v)] }.reject { |_, v| v.nil? || v.negative? } : {}
        params['setbacks_m'] = sb unless sb.empty?
      end
      if params['query'].empty? && !(params.key?('lat') && params.key?('lon'))
        return done.call(false, 'Give an address, a place name, a Google Maps link or lat and lon', nil)
      end

      Jobs.run('site.lookup', params, label: 'Site and climate') do |ok, d|
        if ok && d.is_a?(Hash)
          begin
            store(d)
          rescue StandardError => e
            d['warnings'] = Array(d['warnings']) + ["The lookup could not be stored on the model (#{e.message})"]
          end
          done.call(true, summary(d), d)
        else
          done.call(false, d.to_s, nil)
        end
      end
    end

    # Address search for the page (Nominatim through the engine: cached, polite, one User-Agent). args: query
    def self.search(args, &done)
      q = args['query'].to_s.strip
      return done.call(false, 'Type an address to search', nil) if q.empty?

      Jobs.run('site.search', { 'query' => q[0, 200] }, label: 'Address search') do |ok, d|
        ok ? done.call(true, "#{Array(d['hits']).size} place(s) found", d) : done.call(false, d.to_s, nil)
      end
    end

    # The stored lookup, for reloading the page.
    def self.last_lookup(_args, &done)
      d = last
      d ? done.call(true, summary(d), d) : done.call(true, 'No site lookup stored in this model yet', nil)
    end

    # args: lat, lon (else the stored lookup), date YYYY-MM-DD, time HH:MM local, utc_offset_h. No date and time = now.
    def self.sun(args, &done)
      stored = last
      lat = num(args['lat']) || stored&.dig('location', 'lat')
      lon = num(args['lon']) || stored&.dig('location', 'lon')
      return done.call(false, 'Give lat and lon, or run a site lookup first', nil) unless lat && lon

      params = { 'lat' => lat, 'lon' => lon }
      params['date'] = args['date'].to_s unless args['date'].to_s.empty?
      params['time'] = args['time'].to_s unless args['time'].to_s.empty?
      off = num(args['utc_offset_h']) || (args['lat'].nil? ? stored&.dig('location', 'utc_offset_h') : nil)
      params['utc_offset_h'] = off if off
      Jobs.run('site.sun', params, label: 'Sun position') do |ok, d|
        if ok
          done.call(true, "Sun #{d['altitude_deg']} deg high, azimuth #{d['azimuth_deg']} deg (#{d['compass']}) at #{d['time']} on #{d['date']}", d)
        else
          done.call(false, d.to_s, nil)
        end
      end
    end

    # The compass direction (model azimuth, clockwise from +Y) the front door of the built house faces: the widest exterior door.
    def self.front_model_az
      house = House.find or return nil
      door = House.read(house, 'schedule', []).select { |o| o['exterior'] && o['kind'] != 'window' }.max_by { |o| o['width_mm'].to_f }
      return nil unless door

      hit = Simulation.nearest_room(Simulation.collect(house)['rooms'], door) or return nil
      v = Geom::Vector3d.new(hit[1][0], hit[1][1], 0).transform(house.transformation)
      { 'az' => (Math.atan2(v.x, v.y) * 180 / Math::PI) % 360, 'door' => door['ref'], 'room' => hit[0]['name'] }
    end

    # SketchUp sun now: altitude and compass azimuth (model azimuth turned by the north angle)
    def self.sketchup_sun(si)
      v = si['SunDirection']
      return nil unless v

      alt = Math.asin([[v.z, 1.0].min, -1.0].max) * 180 / Math::PI
      { 'altitude_deg' => alt.round(2), 'azimuth_deg' => (((Math.atan2(v.x, v.y) * 180 / Math::PI) + Simulation::NORTH_SIGN * si['NorthAngle'].to_f) % 360).round(2) }
    end

    # Sets the SketchUp shadow settings from the stored lookup: latitude, longitude, time zone, north angle and the shadow time.
    # args: north_angle (degrees: the compass bearing of the model +Y axis is -north_angle; nil keeps the model setting), align_plot
    # (true: turn north so the front door of the house faces the front edge of the plot drawn on the map), date YYYY-MM-DD + time
    # HH:MM (local; no date keeps the shadow time), show_shadows (default true). Answers with the SketchUp sun and the computed sun
    # (NOAA, site.py) for the same moment, and the difference.
    def self.apply_sun(args, &done)
      d = last
      loc = d && d['location']
      return done.call(false, 'Run a site lookup first: there is no location stored in this model', nil) unless loc

      si = model.shadow_info
      north = num(args['north_angle'])
      align = nil
      if args['align_plot']
        ff = d.dig('plot', 'front_facing_deg')
        return done.call(false, 'Draw the plot outline on the map and look up the site first: there is no plot front to turn to', nil) unless ff

        fr = front_model_az
        return done.call(false, 'Build the house first: its front door gives the direction to turn', nil) unless fr

        north = ((fr['az'] - ff.to_f) % 360).round(1)
        align = fr.merge('plot_front_deg' => ff, 'north_angle' => north)
      end
      tz = loc['utc_offset_h'].to_f
      at = nil
      if args['date'].to_s =~ /\A(\d{4})-(\d{2})-(\d{2})\z/
        y, mo, dd = Regexp.last_match.captures.map(&:to_i)
        hh, mi = (args['time'].to_s =~ /\A(\d{1,2}):(\d{2})/ ? [Regexp.last_match(1).to_i, Regexp.last_match(2).to_i] : [12, 0])
        at = [y, mo, dd, hh, mi]
      end
      model.start_operation('ARCHITECT AI: site sun', true)
      begin
        si['Latitude'] = loc['lat'].to_f
        si['Longitude'] = loc['lon'].to_f
        si['TZOffset'] = tz
        si['NorthAngle'] = north % 360 if north
        si['City'] = loc['city'].to_s unless loc['city'].to_s.empty?
        si['Country'] = loc['country'].to_s unless loc['country'].to_s.empty?
        si['DisplayShadows'] = true unless args['show_shadows'] == false
        if at
          # SketchUp reads the clock fields of ShadowTime in its own way: Simulation finds the offset that puts noon at solar noon
          Simulation.calibrate(si, tz)
          Simulation.set_time(si, tz, at[1], at[2], at[3], at[4], at[0])
        end
        model.commit_operation
      rescue StandardError
        model.abort_operation
        raise
      end
      su = sketchup_sun(si)
      data = { 'lat' => si['Latitude'], 'lon' => si['Longitude'], 'tz_offset_h' => si['TZOffset'], 'north_angle' => si['NorthAngle'],
               'shadow_time_utc' => si['ShadowTime'].to_s, 'sketchup_sun' => su, 'aligned_to_plot' => align }
      text = "Shadows set to #{loc['name'] || 'the site'} (lat #{data['lat'].round(4)}, lon #{data['lon'].round(4)}, UTC#{format('%+g', data['tz_offset_h'])}, north #{data['north_angle'].to_f.round(1)} deg)"
      text += ", front door #{align['door']} turned to face the plot front (#{align['plot_front_deg']} deg)" if align
      return done.call(true, text, data) unless at

      Jobs.run('site.sun', { 'lat' => loc['lat'], 'lon' => loc['lon'], 'utc_offset_h' => tz, 'date' => args['date'].to_s, 'time' => format('%02d:%02d', at[3], at[4]) },
               label: 'Sun position') do |ok, s|
        if ok && su && s.is_a?(Hash)
          data['computed_sun'] = s
          data['difference_deg'] = { 'altitude' => (su['altitude_deg'] - s['altitude_deg'].to_f).round(2),
                                     'azimuth' => (((su['azimuth_deg'] - s['azimuth_deg'].to_f + 540) % 360) - 180).round(2) }
          text += format('; SketchUp sun %.1f deg high at %.1f deg, computed %.1f deg at %.1f deg', su['altitude_deg'], su['azimuth_deg'], s['altitude_deg'], s['azimuth_deg'])
        end
        done.call(true, text, data)
      end
    end

    # The time slider on the page: sets the SketchUp sun of the site to a month / hour (the 21st) and writes a top-down picture
    # of the model with its shadows, so the page shows where the sun falls inside the rooms then. The camera is put back; the
    # shadow time stays (that is the point). args: month 1..12, hour 5..19 (decimal), width (default 900)
    def self.sun_view(args, &done)
      d = last
      loc = d && d['location']
      return done.call(false, 'Run a site lookup first', nil) unless loc

      mo = num(args['month']).to_i.clamp(1, 12)
      h = (num(args['hour']) || 12.0).clamp(4.0, 20.0)
      si = model.shadow_info
      tz = loc['utc_offset_h'].to_f
      view = model.active_view
      cam = view.camera
      saved = [cam.eye, cam.target, cam.up, cam.perspective?, cam.perspective? ? cam.fov : cam.height]
      path = File.join(Dir.tmpdir, 'ArchitectAI', 'sun_view', format('sun_%02d_%04d.png', mo, (h * 100).round))
      FileUtils.mkdir_p(File.dirname(path))
      begin
        si['Latitude'] = loc['lat'].to_f
        si['Longitude'] = loc['lon'].to_f
        si['TZOffset'] = tz
        si['DisplayShadows'] = true
        Simulation.calibrate(si, tz)
        Simulation.set_time(si, tz, mo, 21, h.floor, ((h - h.floor) * 60).round)
        su = sketchup_sun(si)
        house = House.find
        bb = house ? house.bounds : model.bounds
        c = bb.center
        view.camera = Sketchup::Camera.new(c.offset(Z_AXIS, bb.diagonal * 3), c, Y_AXIS)
        view.camera.perspective = false
        house ? view.zoom(house) : view.zoom_extents
        view.camera.height = view.camera.height * 1.25
        w = (num(args['width']) || 900).to_i.clamp(320, 1600)
        ok = view.write_image(filename: path, width: w, height: (w * 0.75).round, antialias: true, transparent: false)
      ensure
        nc = Sketchup::Camera.new(saved[0], saved[1], saved[2])
        nc.perspective = saved[3]
        saved[3] ? nc.fov = saved[4] : nc.height = saved[4]
        view.camera = nc
      end
      return done.call(false, 'The picture of the shadows could not be written', nil) unless ok

      done.call(true, format('Sun on 21 %s at %02d:%02d: %.0f deg high, from %.0f deg', Date::ABBR_MONTHNAMES[mo], h.floor, ((h - h.floor) * 60).round,
                             su ? su['altitude_deg'] : 0, su ? su['azimuth_deg'] : 0),
                { 'image' => path, 'month' => mo, 'hour' => h, 'sketchup_sun' => su, 'above_horizon' => su && su['altitude_deg'] > 0 })
    end

    # args: provider google (default) | osm; lat, lon (else the stored lookup)
    def self.open_map(args, &done)
      stored = last
      lat = num(args['lat']) || stored&.dig('location', 'lat')
      lon = num(args['lon']) || stored&.dig('location', 'lon')
      return done.call(false, 'Give lat and lon, or run a site lookup first', nil) unless lat && lon

      osm = args['provider'].to_s == 'osm'
      url = if osm
              format('https://www.openstreetmap.org/?mlat=%.6f&mlon=%.6f#map=18/%.6f/%.6f', lat, lon, lat, lon)
            else
              format('https://www.google.com/maps/search/?api=1&query=%.6f,%.6f', lat, lon)
            end
      UI.openURL(url)
      done.call(true, "Opened the place in #{osm ? 'OpenStreetMap' : 'Google Maps'} in your browser", { 'url' => url, 'provider' => osm ? 'osm' : 'google' })
    end
  end

  module Actions
    def self.site_lookup(args, &done) = guard(done) { Site.lookup(args, &done) }
    def self.site_last(args, &done) = guard(done) { Site.last_lookup(args, &done) }
    def self.site_sun(args, &done) = guard(done) { Site.sun(args, &done) }
    def self.site_apply_sun(args, &done) = guard(done) { Site.apply_sun(args, &done) }
    def self.site_open_map(args, &done) = guard(done) { Site.open_map(args, &done) }
    def self.site_search(args, &done) = guard(done) { Site.search(args, &done) }
    def self.site_sun_view(args, &done) = guard(done) { Site.sun_view(args, &done) }
  end
end
