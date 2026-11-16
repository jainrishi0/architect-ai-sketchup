# frozen_string_literal: true

require 'json'
require 'fileutils'
require 'tmpdir'

module ArchitectAI
  # Climate and environmental analysis drawing sheets of the built house for its site: climate data, sun path, shadow plans,
  # ventilation / airflow, daylight, sun section and an axonometric with sun shadows, each in three versions (rendered,
  # AutoCAD style, custom). This file reads the real model (rooms, openings, storeys, SketchUp north angle) and the stored
  # site lookup into one plain scene and hands it to the engine (climate_sheets.py), which draws and writes SVG / PNG /
  # PDF / DXF. Nothing here changes the model.
  module ClimateSheets
    KIND = 'climate.sheets'
    SPEC_KIND = 'climate.spec'
    DICT = 'ArchitectAI_climate_sheets'
    SHEETS = %w[climate sunpath shadows ventilation daylight section axon site envsection shading timeline charts].freeze
    VERSIONS = %w[rendered cad custom].freeze

    def self.model = Sketchup.active_model

    def self.num(v)
      s = v.to_s.strip
      s.empty? ? nil : Float(s)
    rescue ArgumentError, TypeError
      nil
    end

    def self.rot(p, a) = [p[0] * Math.cos(a) - p[1] * Math.sin(a), p[0] * Math.sin(a) + p[1] * Math.cos(a)]

    # the house group may be turned about z: the plan is drawn in model space, so rooms and openings are turned with it
    def self.house_angle(house)
      x = house.transformation.xaxis
      Math.atan2(x.y, x.x)
    end

    # site lookup without the parts the sheets do not draw (forecast, non-building features): keeps the scene small
    def self.slim_site(d)
      return nil unless d.is_a?(Hash)

      s = d.reject { |k, _| %w[forecast links sources].include?(k) }
      sr = s['surroundings']
      if sr.is_a?(Hash)
        sr = sr.dup
        sr['features'] = Array(sr['features']).select { |f| %w[building road tree green water].include?(f.dig('properties', 'class')) }.map { |f| f.reject { |k, _| %w[geometry ll].include?(k) } }
        s['surroundings'] = sr
      end
      s
    end

    # The scene the engine draws: rooms, openings (rotated into model space), storeys, north angle, site.
    def self.scene(args = {})
      house = House.find or raise 'Build a house first (AI Plan or House > Build): there are no rooms to draw'
      info = Floorplan.info(house)
      rows = info['storeys'].flat_map { |st| st['rooms'].map { |r| r.merge('storey' => st['name']) } }
      stored = House.read(house, 'rooms', [])
      outlines = stored.to_h { |r| [r['id'], Array(r['outline']).map { |p| [p[0].to_f, p[1].to_f] }] }
      local = rows.map { |r| r.merge('outline' => outlines[r['id']] || []) }
      a = house_angle(house)
      rooms = local.map do |r|
        { 'id' => r['id'], 'name' => r['name'], 'type' => r['type'], 'storey' => r['storey'], 'area_m2' => r['area_m2'],
          'outline' => r['outline'].map { |p| rot(p, a).map { |v| v.round(1) } } }
      end
      openings = House.read(house, 'schedule', []).map do |o|
        c = o['centre'] || [0, 0]
        e = { 'ref' => o['ref'], 'kind' => o['kind'], 'exterior' => o['exterior'] ? true : false, 'width_mm' => o['width_mm'], 'wall_mm' => o['wall_mm'],
              'family' => o['family'], 'height_mm' => o['height_mm'], 'sill_mm' => o['sill_mm'], 'storey' => o['storey'], 'glazed' => o['glazed'] != false,
              'centre' => rot([c[0].to_f, c[1].to_f], a).map { |v| v.round(1) } }
        if o['exterior'] && o['kind'] == 'window' && (hit = Simulation.nearest_room(local, o))
          e['normal'] = rot(hit[1], a).map { |v| v.round(4) }
          e['room_id'] = hit[0]['id']
        end
        e
      end
      si = model.shadow_info
      north = num(args['north_angle']) || si['NorthAngle'].to_f
      st = House.read(house, 'storeys', []).map { |l| { 'name' => l['name'], 'z' => l['z'], 'top' => l['top'] } }
      site = Site.last
      loc = site && site['location']
      { 'name' => (model.title.to_s.empty? ? 'House' : model.title), 'north_angle' => north, 'rooms' => rooms, 'openings' => openings, 'storeys' => st,
        'site' => slim_site(site), 'lat' => loc && loc['lat'], 'lon' => loc && loc['lon'], 'utc_offset_h' => loc && loc['utc_offset_h'],
        'place' => loc && (loc['name'] || loc['display_name']), 'carpet_m2' => info['carpet_m2'] || info.dig('totals', 'carpet_m2'),
        'house_angle_deg' => (a * 180 / Math::PI).round(2) }
    end

    # Layers (tags) left out of the exterior mesh: everything inside the rooms and the small fittings.
    MESH_SKIP = /furniture|lighting|ceiling|floor finish|wall finish|trim|plan symbol|\Aai room|downlight|fixture|decor|curtain|rug\b/i

    # The real exterior of the house as faces for the axonometric sheet: walls, slabs, windows, doors, roof, stairs, parapets,
    # balconies. Each polygon is [palette index, visible-edge bit mask, x0, y0, z0, x1, ...] in mm, house-local points turned by the
    # house angle (the same frame as the room outlines). { 'pal' => [[r, g, b, layer]], 'polys' => [...], 'n' => count, 'capped' => bool }
    def self.mesh(args = {})
      house = House.find or return nil

      ang = house_angle(house)
      cap = (num(args['mesh_cap']) || 60_000).to_i
      pal = {}
      polys = []
      capped = false
      lname = ->(e, inh) { e.layer && e.layer.name != 'Layer0' ? e.layer.name : inh }
      walk = lambda do |ents, tr, inh, mat|
        ents.each do |e|
          if polys.size >= cap
            capped = true
            break
          end
          next if e.respond_to?(:visible?) && !e.visible?

          if e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
            ln = lname.call(e, inh)
            next if ln =~ MESH_SKIP || (e.layer && !e.layer.visible?)

            sub = e.is_a?(Sketchup::Group) ? e.entities : e.definition.entities
            walk.call(sub, tr * e.transformation, ln, e.material || mat)
          elsif e.is_a?(Sketchup::Face)
            ln = lname.call(e, inh)
            next if ln =~ MESH_SKIP || (e.layer && !e.layer.visible?)

            m = e.material || e.back_material || mat
            c = m ? m.color : nil
            key = [c ? c.red : 200, c ? c.green : 200, c ? c.blue : 200, ln.to_s.sub(/\AAI /, '')]
            pal[key] ||= pal.size
            pm = e.mesh(0)
            pts = (1..pm.count_points).map do |i|
              q = pm.point_at(i).transform(tr)
              x, y = rot([q.x.to_mm, q.y.to_mm], ang)
              [x.round, y.round, q.z.to_mm.round]
            end
            pm.polygons.each do |pg|
              mask = 0
              flat = []
              pg.each_with_index do |ix, j|
                mask |= (1 << j) if ix.positive?
                flat.concat(pts[ix.abs - 1])
              end
              polys << ([pal[key], mask] + flat)
            end
          end
        end
      end
      walk.call(house.entities, Geom::Transformation.new, nil, nil)
      { 'pal' => pal.keys, 'polys' => polys, 'n' => polys.size, 'capped' => capped }
    rescue StandardError => e
      { 'pal' => [], 'polys' => [], 'n' => 0, 'error' => "#{e.class}: #{e.message}"[0, 200] }
    end

    def self.out_dir(args)
      d = args['dir'] || (model.path.empty? ? File.join(Dir.tmpdir, 'ArchitectAI', 'climate_sheets') : File.join(File.dirname(model.path), "#{model.title}_climate_sheets"))
      FileUtils.mkdir_p(d)
      d
    end

    def self.list_arg(v, all)
      l = v.is_a?(Array) ? v.map(&:to_s) : (v.to_s.strip.empty? || v.to_s == 'all' ? all : v.to_s.split(/[,\s]+/))
      l & all
    end

    def self.last_build
      raw = model.get_attribute(DICT, 'last')
      raw.is_a?(String) && !raw.empty? ? JSON.parse(raw) : nil
    rescue JSON::ParserError
      nil
    end

    def self.remember(d)
      model.start_operation('ARCHITECT AI: remember climate sheets', true)
      model.set_attribute(DICT, 'last', JSON.generate(d))
      model.commit_operation
    rescue StandardError
      model.abort_operation
    end

    # args: version rendered | cad | custom | all (default cad), or versions [..]; sheets [ids] (default all); spec {..} (the custom
    # version and the options of the others, see docs/PANEL_ACTIONS_CLIMATE_SHEETS.md); storey (name | "all"); dir; formats
    # ["svg","png","pdf","dxf"] (default all); lat/lon/utc_offset_h when no site lookup is stored (climate then comes from the web
    # cache or the offline model); render_images [png paths] to place on the rendered sheets; no_network true.
    def self.build(args, &done)
      sc = scene(args)
      unless sc['lat'] || num(args['lat'])
        return done.call(false, 'Run a site lookup first (site_lookup) or give lat and lon: the sheets need the place for the sun and the climate', nil)
      end
      sc['lat'] = num(args['lat']) if num(args['lat'])
      sc['lon'] = num(args['lon']) if num(args['lon'])
      sc['utc_offset_h'] = num(args['utc_offset_h']) if num(args['utc_offset_h'])
      versions = list_arg(args['versions'] || args['version'] || 'cad', VERSIONS)
      sheets = list_arg(args['sheets'], SHEETS)
      return done.call(false, "Unknown version. Use #{VERSIONS.join(', ')} or all", nil) if versions.empty?
      return done.call(false, "Unknown sheet. Use #{SHEETS.join(', ')} or all", nil) if sheets.empty?

      sc['mesh'] = mesh(args) if sheets.include?('axon') && args['mesh'] != false
      go = lambda do |imgs|
        params = { 'scene' => sc, 'versions' => versions, 'sheets' => sheets, 'spec' => args['spec'].is_a?(Hash) ? args['spec'] : {}, 'dir' => out_dir(args),
                   'storey' => args['storey'], 'formats' => args['formats'], 'no_network' => args['no_network'] ? true : false,
                   'render_images' => Array(args['render_images']).select { |f| File.file?(f.to_s) }.map { |f| { 'path' => f, 'caption' => 'ARCHITECT AI Render' } } + imgs }
        Jobs.run(KIND, params, label: 'Climate sheets') do |ok, d|
          unless ok
            next done.call(false, d.to_s, nil)
          end

          remember('dir' => d['dir'], 'built' => d['built'].map { |b| b.slice('sheet', 'title', 'storey', 'sheet_no', 'version', 'files') })
          d['warnings'] = Array(d['warnings']) + @render_notes.to_a
          done.call(true, "Built #{d['built'].size} sheet(s) in #{d['dir']}", d)
        end
      end
      want_render = args['render'] != false && versions.include?('rendered') && sheets.include?('axon')
      return go.call([]) unless want_render

      render_views(args, sc) { |imgs| go.call(imgs) }
    end

    # Two sun-lit 3D views of the real model for the rendered axon sheet: SketchUp's own viewport with the site sun and shadows
    # (summer afternoon, winter noon), parallel projection from the side the sun lights. Camera, shadow settings and the time are
    # put back afterwards; nothing in the model changes. A view that cannot be written is named in the warnings and left out.
    def self.render_views(args, sc, &cb)
      @render_notes = []
      return cb.call([]) unless sc['lat'] && Site.last && (house = House.find)

      cases = [['Summer, 21 Jun 15:00', 6, 21, 15], ['Winter, 21 Dec 12:00', 12, 21, 12]]
      cases = cases.first(num(args['render_views']).to_i) if num(args['render_views'])
      view = model.active_view
      cam = view.camera
      saved_cam = [cam.eye, cam.target, cam.up, cam.perspective?, cam.perspective? ? cam.fov : cam.height]
      si = model.shadow_info
      st = Simulation.shadow_state(si)
      loc = Site.last['location'] || {}
      dir = File.join(out_dir(args), 'views')
      FileUtils.mkdir_p(dir)
      out = []
      begin
        si['Latitude'] = loc['lat'].to_f
        si['Longitude'] = loc['lon'].to_f
        si['TZOffset'] = loc['utc_offset_h'].to_f
        Simulation.calibrate(si, loc['utc_offset_h'].to_f)
        si['DisplayShadows'] = true
        bb = house.bounds
        c = bb.center
        r = bb.diagonal
        cases.each do |label, mo, dd, hh|
          s = Simulation.sun_at(si, 0, mo, dd, hh, 0)
          unless s && s['alt'] > 4
            @render_notes << "3D view #{label}: sun below the horizon"
            next
          end
          # look from 40 deg beside the sun direction, 32 deg down: lit facades and the cast shadow both show
          a = (s['az'] + 40) * Math::PI / 180
          d = Geom::Vector3d.new(Math.sin(a) * Math.cos(0.56), Math.cos(a) * Math.cos(0.56), Math.sin(0.56))
          eye = c.offset(d, r * 3)
          view.camera = Sketchup::Camera.new(eye, c, Z_AXIS)
          view.camera.perspective = false
          view.zoom(house)
          view.camera.height = view.camera.height * 1.35
          path = File.join(dir, format('view_%02d%02d_%02d.png', mo, dd, hh))
          ok = view.write_image(filename: path, width: 1600, height: 1200, antialias: true, transparent: false)
          if ok && File.file?(path)
            out << { 'path' => path, 'caption' => "3D view, SketchUp sun and shadows: #{label}" }
          else
            @render_notes << "3D view #{label} could not be written"
          end
        end
      rescue StandardError => e
        @render_notes << "3D views skipped: #{e.message[0, 160]}"
      ensure
        si['Latitude'] = st['lat'] if st['lat']
        si['Longitude'] = st['lon'] if st['lon']
        si['TZOffset'] = st['tz'] if st['tz']
        Simulation.restore_shadows(si, st)
        nc = Sketchup::Camera.new(saved_cam[0], saved_cam[1], saved_cam[2])
        nc.perspective = saved_cam[3]
        saved_cam[3] ? nc.fov = saved_cam[4] : nc.height = saved_cam[4]
        view.camera = nc
      end
      cb.call(out)
    end

    # SketchUp's own sun for the site at a local time: { alt, az (model azimuth from +Y) }; the shadow settings are put back
    def self.sun_for(month, day, hour)
      return nil unless defined?(Simulation)

      si = model.shadow_info
      tz = si['TZOffset'].to_f
      st = Simulation.shadow_state(si)
      begin
        Simulation.calibrate(si, tz)
        Simulation.sun_at(si, tz, month, day, hour, 0)
      ensure
        Simulation.restore_shadows(si, st)
      end
    end

    # args: prompt (what the owner wants changed, in words); spec (the current spec, optional); provider (local | openai | gemini | anthropic), model
    def self.spec_from_prompt(args, &done)
      prompt = args['prompt'].to_s.strip
      return done.call(false, 'Write what to change, for example: make the airflow arrows blue and thicker, add a monsoon wind diagram, A2 landscape', nil) if prompt.empty?

      params = { 'prompt' => prompt, 'spec' => args['spec'].is_a?(Hash) ? args['spec'] : {}, 'provider' => args['provider'], 'model' => args['model'] }
      Jobs.run(SPEC_KIND, params, label: 'Sheet options from words') do |ok, d|
        ok ? done.call(true, "Options updated (#{d['via']}): #{Array(d['changes']).join('; ')}", d) : done.call(false, d.to_s, nil)
      end
    end

    # the catalogue the panel draws its pickers from, plus the last build
    def self.list(_args, &done)
      lb = last_build
      done.call(true, "#{SHEETS.size} sheets in #{VERSIONS.size} versions", { 'sheets' => SHEETS, 'versions' => VERSIONS, 'last' => lb,
                                                                            'paper' => %w[A1 A2 A3], 'formats' => %w[svg png pdf dxf] })
    end

    # opens a built file (or its folder) with the system viewer: args path
    def self.open_file(args, &done)
      path = args['path'].to_s
      return done.call(false, 'Give the path of a built sheet file', nil) unless File.exist?(path)

      UI.openURL("file:///#{File.expand_path(path).tr('\\', '/').gsub(' ', '%20')}")
      done.call(true, "Opened #{File.basename(path)}", { 'path' => path })
    end
  end

  module Actions
    def self.climate_sheets_build(args, &done) = guard(done) { ClimateSheets.build(args, &done) }
    def self.climate_sheets_spec_from_prompt(args, &done) = guard(done) { ClimateSheets.spec_from_prompt(args, &done) }
    def self.climate_sheets_list(args, &done) = guard(done) { ClimateSheets.list(args, &done) }
    def self.climate_sheets_open(args, &done) = guard(done) { ClimateSheets.open_file(args, &done) }
  end
end
