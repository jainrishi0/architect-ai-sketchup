require 'csv'

module ArchitectAI
  # Every user-facing function. Each takes (args, &done) and calls done.(ok, message, data = nil) exactly once.
  module Actions
    IN3_TO_M3 = 0.0254**3
    ROOM_KEYS = %w[width_mm depth_mm height_mm wall_mm].freeze
    DRAWINGS = ['AI Plan', 'AI Front', 'AI Right', 'AI Iso'].freeze
    @last_boq = nil

    def self.reset
      @last_boq = nil
    end

    # Runs block, turning any exception into a failed done() instead of a silent Ruby error.
    def self.guard(done)
      yield
    rescue StandardError => e
      done.call(false, "#{e.class}: #{e.message}")
    end

    def self.model
      Sketchup.active_model
    end

    def self.selected_room
      e = model.selection.first
      e if e.is_a?(Sketchup::Group) && e.get_attribute(DICT, 'type') == 'room'
    end

    def self.room_params(room)
      ROOM_KEYS.to_h { |k| [k, room.get_attribute(DICT, k)] }
    end

    # New geometry goes 1 m to the right of everything in the model, so it never overlaps existing work.
    def self.free_origin
      b = model.bounds
      b.empty? ? ORIGIN : Geom::Point3d.new(b.max.x + 1000.mm, 0, 0)
    end

    def self.status(_args, &done)
      Bridge.get('/health') { |ok, d| done.call(ok, ok ? "AI engine #{d['version']} connected" : d, d) }
    end

    def self.materials(_args, &done)
      Bridge.get('/v1/materials') { |ok, d| done.call(ok, ok ? "#{d['materials'].size} materials" : d, d) }
    end

    def self.catalog(_args, &done)
      Bridge.get('/v1/furniture/catalog') { |ok, d| done.call(ok, ok ? 'Catalogue loaded' : d, d) }
    end

    def self.build_room(args, &done)
      params = args.slice(*ROOM_KEYS).transform_values(&:to_f)
      Jobs.run('architecture.room', params, label: 'Build room') do |ok, d|
        next done.call(false, d) unless ok

        guard(done) do
          r = d['room']
          room = Builder.apply(model, d['operations'], name: 'ARCHITECT AI Room', at: free_origin,
                                                       attributes: r.merge('type' => 'room'))
          model.selection.clear
          model.selection.add(room)
          model.active_view.zoom(room)
          done.call(true, format('Room %d x %d x %d mm built (Ctrl+Z to undo)',
                                 r['width_mm'], r['depth_mm'], r['height_mm']), 'guid' => room.guid)
        end
      end
    end

    def self.furnish_room(args, &done)
      room = selected_room or return done.call(false, 'Select an ARCHITECT AI room first')
      Jobs.run('interior.layout', { 'room_type' => args['room_type'], 'room' => room_params(room) },
               label: 'Furnish room') do |ok, d|
        next done.call(false, d) unless ok
        next done.call(false, 'The room was deleted while the layout was prepared; nothing changed') unless room.valid?

        guard(done) do
          Builder.apply(model, d['operations'], name: "Interior - #{d['room_type'].capitalize}",
                                                into: room, replace: 'Interior - ')
          n = d['operations'].count { |o| o['op'] == 'box' }
          msg = "#{d['room_type'].capitalize}: #{n} pieces placed, finishes applied"
          msg += ". #{d['warnings'].join('. ')}" unless d['warnings'].empty?
          done.call(true, msg, d)
        end
      end
    end

    def self.insert_furniture(args, &done)
      room = selected_room
      payload = { 'item' => args['item'] }
      payload['room'] = room_params(room) if room
      Jobs.run('furniture.item', payload, label: 'Insert furniture') do |ok, d|
        next done.call(false, d) unless ok
        next done.call(false, 'The room was deleted meanwhile; nothing changed') if room && !room.valid?

        guard(done) do
          name = d['operations'].first['name']
          Builder.apply(model, d['operations'], name: name, into: room, at: room ? nil : free_origin)
          done.call(true, "#{name} inserted#{room ? ' in the selected room' : ''}")
        end
      end
    end

    def self.import_cad(args, &done)
      path = args['path'] || UI.openpanel('Import CAD drawing', '', 'CAD drawings|*.dwg;*.dxf||')
      return done.call(false, 'Import cancelled') unless path

      guard(done) do
        before = model.entities.size
        ok = model.import(path, show_summary: false)
        added = model.entities.size - before
        ok ? done.call(true, "Imported #{File.basename(path)} (#{added} new objects)")
           : done.call(false, "SketchUp could not import #{File.basename(path)}")
      end
    end

    def self.apply_material(args, &done)
      targets = model.selection.select { |e| e.respond_to?(:material=) }
      return done.call(false, 'Select faces, groups or components first') if targets.empty?

      guard(done) do
        model.start_operation("ARCHITECT AI: Material #{args['material']['name']}", true)
        begin
          mat = Builder.material(model, args['material'])
          targets.each { |e| e.material = mat }
          model.commit_operation
        rescue StandardError
          model.abort_operation
          raise
        end
        done.call(true, "#{args['material']['name']} applied to #{targets.size} object(s)")
      end
    end

    def self.drawings(_args, &done)
      return done.call(false, 'The model is empty') if model.bounds.empty?

      guard(done) do
        model.start_operation('ARCHITECT AI: Technical drawings', true)
        begin
          make_drawings
          model.commit_operation
        rescue StandardError
          model.abort_operation
          raise
        end
        done.call(true, "Scenes created: #{DRAWINGS.join(', ')} (plan cut at 1200 mm)")
      end
    end

    def self.make_drawings
      b = model.bounds
      c = b.center
      r = b.diagonal
      ents = model.entities
      cut = ents.grep(Sketchup::SectionPlane).find { |s| s.get_attribute(DICT, 'type') == 'plan_cut' }
      unless cut
        cut = ents.add_section_plane([c.x, c.y, b.min.z + 1200.mm], [0, 0, -1])
        cut.name = 'AI Plan Cut'
        cut.set_attribute(DICT, 'type', 'plan_cut')
      end
      views = {
        'AI Plan' => [[c.x, c.y, c.z + r], [0, 1, 0], cut],
        'AI Front' => [[c.x, c.y - r, c.z], Z_AXIS, nil],
        'AI Right' => [[c.x + r, c.y, c.z], Z_AXIS, nil],
        'AI Iso' => [[c.x + r, c.y - r, c.z + r], Z_AXIS, nil]
      }
      view = model.active_view
      pages = model.pages
      views.each do |name, (eye, up, section)|
        ents.active_section_plane = section
        cam = Sketchup::Camera.new(eye, c, up)
        cam.perspective = false
        view.camera = cam
        view.zoom_extents
        pages.erase(pages[name]) if pages[name]
        pages.add(name)
      end
      pages.selected_page = pages['AI Plan']
    end

    def self.collect_parts(entities, out = [])
      entities.each do |e|
        next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)

        if e.get_attribute(DICT, 'type') == 'part'
          v = e.volume
          out << { 'category' => e.get_attribute(DICT, 'category'), 'name' => e.name,
                   'material' => e.material&.display_name, 'volume_m3' => v.positive? ? v * IN3_TO_M3 : 0 }
        else
          collect_parts(e.definition.entities, out)
        end
      end
      out
    end

    def self.boq(_args, &done)
      parts = collect_parts(model.entities)
      return done.call(false, 'No ARCHITECT AI parts in this model yet') if parts.empty?

      Jobs.run('boq', { 'parts' => parts }, label: 'Calculate BOQ') do |ok, d|
        next done.call(false, d) unless ok

        @last_boq = d
        done.call(true, "#{d['part_count']} parts, #{d['total_volume_m3']} m³ total", d)
      end
    end

    def self.boq_export(args, &done)
      return done.call(false, 'Calculate the BOQ first') unless @last_boq

      path = args['path'] || UI.savepanel('Save BOQ', '', 'ARCHITECT_AI_BOQ.csv')
      return done.call(false, 'Export cancelled') unless path

      guard(done) do
        CSV.open(path, 'w') do |csv|
          csv << ['Category', 'Item', 'Material', 'Count', 'Volume (m3)']
          @last_boq['rows'].each { |r| csv << r.values_at('category', 'item', 'material', 'count', 'volume_m3') }
          csv << ['Total', '', '', @last_boq['part_count'], @last_boq['total_volume_m3']]
        end
        done.call(true, "BOQ saved to #{path}", 'path' => path)
      end
    end

    def self.render(args, &done)
      path = args['path'] || UI.savepanel('Export 4K image', '', 'ARCHITECT_AI_render.png')
      return done.call(false, 'Export cancelled') unless path

      guard(done) do
        ok = model.active_view.write_image(filename: path, width: 3840, height: 2160, antialias: true,
                                           transparent: false)
        ok && File.size?(path) ? done.call(true, "4K image saved to #{path}", 'path' => path)
                               : done.call(false, 'SketchUp could not write the image')
      end
    end

    def self.cancel_job(args, &done)
      Jobs.cancel(args['id']) ? done.call(true, 'Cancel requested') : done.call(false, 'That job already finished')
    end

    def self.restart_engine(_args, &done)
      Engine.retry_now
      done.call(true, 'Checking the AI engine…')
    end

    PUBLIC = %w[status materials catalog build_room furnish_room insert_furniture import_cad
                apply_material drawings boq boq_export render cancel_job restart_engine]
             .to_h { |n| [n, method(n)] }.freeze
  end
end
