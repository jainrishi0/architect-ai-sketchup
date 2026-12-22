autoload :CSV, 'csv' # read on first use, not at every SketchUp start
require_relative 'furniture_studio'
require_relative 'furniture_ai'
require_relative 'site_terrain'

module ArchitectAI
  # Every user-facing function. Each takes (args, &done) and calls done.(ok, message, data = nil) exactly once.
  module Actions
    IN3_TO_M3 = 0.0254**3
    ROOM_KEYS = %w[width_mm depth_mm height_mm wall_mm].freeze
    DRAWINGS = ['AI Plan', 'AI Front', 'AI Right', 'AI Iso'].freeze
    @last_boq = nil

    # W3: interactive modelling tools and JSON recipes (modelling_tools.rb, recipes.rb)
    def self.modelling_tools_list(_args, &done)
      done.call(true, "#{ModellingTools::REGISTRY.size} tools",
                { 'tools' => ModellingTools::REGISTRY.values.map { |t| { 'id' => t[:id].to_s, 'label' => t[:label], 'workspace' => t[:workspace], 'desc' => t[:desc] } },
                  'recipes' => (Recipes.list rescue []) })
    end

    def self.modelling_tool(args, &done)
      ModellingTools.activate(args['tool'])
      done.call(true, "Tool #{args['tool']} is active: pick in the viewport (type values in the measurements box)", {})
    rescue StandardError => e
      done.call(false, e.message)
    end

    def self.recipe_run(args, &done)
      r = args['recipe'] ? Recipes.run(Sketchup.active_model, args['recipe']) : Recipes.run_file(args['name'].to_s)
      done.call(r[:ok] ? true : false, r[:ok] ? "Recipe #{r[:name]}: #{r[:steps_run]} steps, one undo" : r[:error].to_s, JSON.parse(JSON.generate(r)))
    rescue StandardError => e
      done.call(false, e.message)
    end

    def self.recipe_list(_args, &done) = done.call(true, "#{Recipes.list.size} recipes", { 'recipes' => Recipes.list })

    def self.recipe_save(args, &done)
      done.call(true, 'saved', { 'path' => Recipes.save(args['recipe'], args['file']) })
    rescue StandardError => e
      done.call(false, e.message)
    end

    def self.recipe_examples(_args, &done)
      done.call(true, 'example recipes saved', { 'paths' => Recipes.install_examples })
    rescue StandardError => e
      done.call(false, e.message)
    end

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
      out = ROOM_KEYS.to_h { |k| [k, room.get_attribute(DICT, k)] }
      openings = room.get_attribute(DICT, 'openings') # rooms built before A1 have none
      out['openings'] = JSON.parse(openings) if openings
      # per-wall thickness (D1) and, for finished rooms (B), trim, wall finishes and wall points; older rooms have none
      %w[walls_mm trim wall_finish wall_items].each do |k|
        v = room.get_attribute(DICT, k)
        out[k] = JSON.parse(v) if v.is_a?(String) && v.start_with?('{', '[')
      end
      out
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
      Bridge.get('/v1/furniture/catalog') do |ok, d|
        next done.call(false, d) unless ok

        d['items'].each { |i| i['size_text'] = i['size_mm'].map { |v| Units.length(v) }.join(' × ') }
        done.call(true, 'Catalogue loaded', d)
      end
    end

    def self.project(_args, &done)
      done.call(true, Units.info(model)[:label], Units.info(model).merge(defaults: room_defaults))
    end

    def self.set_project_units(args, &done)
      guard(done) do
        Units.apply(model, args['unit'])
        reset # quantities computed in the old unit must not be shown or exported in the new one
        Panel.project_changed
        done.call(true, "Project units: #{Units::SYSTEMS[args['unit']][:label]}. Geometry was not changed.")
      end
    end

    def self.new_project(_args, &done)
      Sketchup.file_new # SketchUp asks to save changes first; the unit dialog follows for the new model
      done.call(true, 'New project')
    end

    ROOM_FIELDS = { 'width' => 'Width', 'depth' => 'Depth', 'height' => 'Wall height', 'wall' => 'Wall thickness' }.freeze
    ROOM_DEFAULTS_MM = { 'width' => 4000, 'depth' => 5000, 'height' => 3000, 'wall' => 200 }.freeze

    PLAN_CUT_MM = 1200

    # Lengths shown in the panel, formatted in the project unit.
    def self.room_defaults
      # site fields too: their text carries its unit, so a feet project sees and edits feet (a bare number stays mm)
      ROOM_DEFAULTS_MM.transform_values { |mm| Units.length(mm) }
                      .merge('plan_cut' => Units.length(PLAN_CUT_MM), 'st-setback' => Units.length(3000), 'st-hmax' => Units.length(15_000))
    end

    MAX_MM = 100_000 # same limit as the engine (validate.LIMIT_MM), reported here in the project unit

    # Panel sends text ("4 m", "13' 1 1/2\""); internal callers may send *_mm numbers. Engine works in mm.
    def self.room_input(args)
      preset = args['preset'].to_s.empty? ? 'plain' : args['preset'].to_s
      raise ArgumentError, 'Construction must be plain or finished' unless %w[plain finished].include?(preset)

      ROOM_FIELDS.each_with_object({ 'preset' => preset }) do |(k, label), out|
        if args[k]
          mm = Units.parse(args[k], label).to_mm
          raise ArgumentError, "#{label} must be at most #{Units.length(MAX_MM)}" if mm > MAX_MM

          out["#{k}_mm"] = mm
        elsif args["#{k}_mm"]
          out["#{k}_mm"] = args["#{k}_mm"].to_f
        end
      end
    end

    def self.build_room(args, &done)
      params = begin
        room_input(args)
      rescue ArgumentError => e
        return done.call(false, e.message)
      end
      Jobs.run('architecture.room', params, label: 'Build room') do |ok, d|
        next done.call(false, d) unless ok

        guard(done) do
          room, text = place_room(d, 'ARCHITECT AI Room')
          done.call(true, "#{text} (Ctrl+Z to undo)", 'guid' => room.guid)
        end
      end
    end

    # Upgrade room (B): rebuilds a plain room as a finished room in place, as ONE undo step. Size and openings are kept,
    # furniture laid out by Furnish moves into the new room unchanged; skirting and wall points keep clear of it.
    def self.upgrade_room(_args, &done)
      room = selected_room or return done.call(false, 'Select an ARCHITECT AI room first')
      return done.call(false, 'This room is already a finished room') if room.get_attribute(DICT, 'finished')
      return done.call(false, 'The demo room is already finished') if room.get_attribute(DICT, 'demo')
      # the new room is built in the open context at the old room's transformation, so both must share it
      return done.call(false, 'Close the group being edited, then select the room again') unless room.parent.entities == model.active_entities

      # engine shell parts carry an architect_ai 'type'; everything else in the room (Furnish and Insert furniture groups,
      # the user's own groups and components) is kept. Loose edges / faces cannot be carried over, so refuse instead.
      if room.entities.any? { |e| e.is_a?(Sketchup::Edge) || e.is_a?(Sketchup::Face) }
        return done.call(false, 'The room has loose lines or faces drawn inside it; make them a group first, then upgrade')
      end

      interiors = room.entities.select { |e| (e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)) && !e.get_attribute(DICT, 'type') }
      foot = interiors.flat_map do |ig|
        kids = ig.definition.entities.select { |e| e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance) }
        pieces = kids.empty? ? [[ig, IDENTITY]] : kids.map { |e| [e, ig.transformation] }
        # rugs and curtains (A5) are soft goods: skirting runs behind them, so they are not footprints
        pieces.reject { |e, _| e.get_attribute(DICT, 'category').to_s.start_with?('Styling') }.map do |e, tr|
          bb = Geom::BoundingBox.new
          8.times { |i| bb.add(e.bounds.corner(i).transform(tr)) }
          [bb.min.to_a.map(&:to_mm), bb.max.to_a.map(&:to_mm)]
        end
      end
      params = room_params(room).merge('preset' => 'finished', 'existing_furniture' => foot)
      Jobs.run('architecture.room', params, label: 'Upgrade room') do |ok, d|
        next done.call(false, d) unless ok
        next done.call(false, 'The room was deleted meanwhile; nothing changed') unless room.valid?

        guard(done) do
          interiors.select!(&:valid?)
          kept = interiors.map { |e| e.name.empty? ? e.definition.name : e.name } # read before the old room is erased
          new_room, = place_room(d, room.name, room.transformation)
          model.start_operation('ARCHITECT AI: Upgrade room', true, false, true) # merges with the build: one Ctrl+Z
          begin
            interiors.each do |ig|
              copy = new_room.entities.add_instance(ig.definition, ig.transformation)
              copy.name = ig.name
              copy.layer = ig.layer
              copy.material = ig.material
              ig.attribute_dictionaries&.each { |ad| ad.each_pair { |k, v| copy.set_attribute(ad.name, k, v) } }
            end
            room.erase!
            model.commit_operation
          rescue StandardError
            model.abort_operation
            raise
          end
          msg = "Room upgraded to a finished room: plaster and paint, skirting, cornice, false ceiling, lights and switches; size and openings kept"
          msg += kept.empty? ? '' : "; kept in place: #{kept.join(', ')}; any earlier wall paint is replaced by the finished walls"
          msg += ". #{d['warnings'].join('. ')}" unless d['warnings'].empty?
          done.call(true, "#{msg} (Ctrl+Z to undo)", 'guid' => new_room.guid)
        end
      end
    end

    # Builds an engine room (shell, openings and any furniture) as ONE undo step, beside the model unless `at` is given.
    def self.place_room(d, name, at = free_origin)
      r = d['room']
      attrs = r.reject { |_, v| v.is_a?(Hash) || v.is_a?(Array) }.merge('type' => 'room')
      r.each { |k, v| attrs[k] = JSON.generate(v) if v.is_a?(Hash) || v.is_a?(Array) } # openings, walls, structure...
      room = Builder.apply(model, d['operations'], name: name, at: at, attributes: attrs)
      model.selection.clear
      model.selection.add(room)
      model.active_view.zoom(room)
      size = %w[width_mm depth_mm height_mm].map { |k| Units.length(r[k]) }.join(' × ')
      opened = (r['openings'] || []).map { |o| "#{o['id']} #{o['type']} #{o['kind']} (#{o['wall']} wall)" }
      text = "Room #{size} built"
      text += " with #{opened.join(', ')}; RCC frame shown for visualisation only (not structural design)" unless opened.empty?
      [room, text]
    end

    # The integrated demonstration room: every working generator in one model (see engine demo.py).
    def self.build_demo_room(_args, &done)
      Jobs.run('architecture.demo', {}, label: 'Build demo room') do |ok, d|
        next done.call(false, d) unless ok

        guard(done) do
          room, text = place_room(d, 'ARCHITECT AI Demo Room')
          text = text.sub('Room', 'Demo room') + "; plastered and finished brick, AAC and gypsum-partition walls, partition door D2, " \
                                                 "cove and flat false ceilings (#{d['room']['detail']} detail), skirting, cornice, lighting and electrical points; " \
                                                 "furniture: #{d['items'].map { |i| i['name'] }.tally.map { |n, c| c > 1 ? "#{c} × #{n}" : n }.join(', ')}"
          text += ". #{d['warnings'].join('. ')}" unless d['warnings'].empty?
          done.call(true, "#{text} (Ctrl+Z to undo)", 'guid' => room.guid, 'items' => d['items'], 'warnings' => d['warnings'])
        end
      end
    end

    def self.furnish_room(args, &done)
      room = selected_room or return done.call(false, 'Select an ARCHITECT AI room first')
      if room.get_attribute(DICT, 'demo')
        return done.call(false, 'The demo room is already furnished around its partition; build a plain room to try the layouts')
      end

      Jobs.run('interior.layout', { 'room_type' => args['room_type'], 'room' => room_params(room) },
               label: 'Furnish room') do |ok, d|
        next done.call(false, d) unless ok
        next done.call(false, 'The room was deleted while the layout was prepared; nothing changed') unless room.valid?

        guard(done) do
          Builder.apply(model, d['operations'], name: "Interior - #{d['room_type'].capitalize}",
                                                into: room, replace: 'Interior - ')
          real = d['items'].map { |i| i['name'] } # every piece is built by its generator (no placeholder blocks)
          msg = "#{d['room_type'].capitalize}: #{real.size} pieces of built furniture"
          msg += " (#{real.tally.map { |n, c| c > 1 ? "#{c} × #{n}" : n }.join(', ')})" unless real.empty?
          msg += "; styling: #{d['styling'].join(', ')}" unless (d['styling'] || []).empty?
          msg += d['operations'].any? { |o| o['op'] == 'paint' } ? '; finishes applied' : "; the room's own finishes kept"
          msg += ". #{d['warnings'].join('. ')}" unless d['warnings'].empty?
          done.call(true, msg, d.merge('operations' => nil)) # trees are large; the panel needs only the summary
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
          done.call(true, "#{name} built#{room ? ' in the selected room' : ''} (real construction; edit it in Furniture Studio)")
        end
      end
    end

    # mm per drawing unit -> [name, singular, SketchUp importer unit]
    DRAWING_UNITS = { 1.0 => %w[millimetres millimetre millimeters], 10.0 => %w[centimetres centimetre centimeters],
                      1000.0 => %w[metres metre meters], 25.4 => %w[inches inch inches],
                      304.8 => %w[feet foot feet], 914.4 => %w[yards yard yards] }.freeze
    ASK_UNITS = { 'Millimetres' => 1.0, 'Centimetres' => 10.0, 'Metres' => 1000.0, 'Inches' => 25.4,
                  'Feet' => 304.8 }.freeze
    SAME_SYSTEM = { 'mm' => [1.0], 'cm' => [10.0], 'm' => [1000.0], 'ft_in' => [25.4, 304.8] }.freeze

    # DXF units come from the file ($INSUNITS via the engine's inventory); if missing, or for DWG, the user
    # chooses. If they differ from the project, the user confirms a true-size import; the size is then checked.
    def self.import_cad(args, &done)
      path = args['path'] || UI.openpanel('Import CAD drawing', '', 'CAD drawings|*.dwg;*.dxf||')
      return done.call(false, 'Import cancelled') unless path

      ext = File.extname(path).downcase
      return done.call(false, 'Only .dxf and .dwg drawings can be imported') unless %w[.dxf .dwg].include?(ext)
      return import_with_units(path, nil, nil, args, &done) if ext == '.dwg' # DWG units cannot be read here

      Jobs.run('cad.inventory', { 'path' => path }, label: 'Read drawing units') do |ok, inv|
        next done.call(false, inv) unless ok

        u = inv['units']
        import_with_units(path, u['needs_user'] ? nil : u['mm_per_unit'], inv['extents'], args, &done)
      end
    end

    # Image to CAD: a PNG or JPEG plan drawing becomes an editable DXF (engine cad.from_image). Scale is never guessed:
    # mm_per_px, or known_mm with known_px, or overall_width_mm; without one the DXF is in pixels and the answer says so.
    def self.cad_from_image(args, &done)
      path = args['image'] || UI.openpanel('Plan picture to turn into a CAD drawing', '', 'Pictures|*.png;*.jpg;*.jpeg||')
      return done.call(false, 'Cancelled') unless path
      return done.call(false, 'Only .png and .jpg pictures can be read') unless %w[.png .jpg .jpeg].include?(File.extname(path).downcase)

      params = args.slice('mm_per_px', 'known_mm', 'known_px', 'overall_width_mm', 'dir').merge('image' => path)
      Jobs.run('cad.from_image', params, label: 'Image to CAD') do |ok, d|
        next done.call(false, d) unless ok

        text = "#{d['walls']} wall outline(s), #{d['lines']} line(s), #{d['rooms_found']} closed room(s); #{(d['ink_explained'] * 100).round}% of the ink explained, " \
               "#{d['unclassified_boxes']} piece(s) left on A-UNCLASSIFIED#{d['boxes_omitted'].to_i.positive? ? " (#{d['boxes_omitted']} smaller ones counted, not drawn)" : ''}. " \
               "#{d['scaled'] ? "Scale #{d['mm_per_px']} mm per pixel." : 'UNSCALED: the DXF is in pixels.'} #{d['warnings'].join(' ')} #{d['dxf']}"
        done.call(true, text.strip, d.merge('files' => { 'dxf' => d['dxf'], 'overlay' => d['overlay'], 'report' => d['report'] }))
      end
    end

    # Background remover: a picture without its background (transparent PNG + a mask), cut out on this computer by FurniMaker's
    # own cut-out (SAM, a local rembg model, or the cut of a plain backdrop). box = the subject's box as fractions
    # [x0, y0, x1, y1] of the picture: the cut-out is made inside it, everything outside is transparent. include = boxes round
    # parts it missed (a metal or mirror panel reflects the room, so it looks like background): the subject's pixels inside are joined.
    # add = polygons round parts nothing was kept of (a thin rail, a mesh tray): added to the subject as drawn.
    # erase = boxes round areas that are not the piece: made transparent before the kept and added parts go in.
    def self.image_remove_background(args, &done)
      guard(done) do
        path = args['image'] || UI.openpanel('Picture to remove the background from', '', 'Pictures|*.png;*.jpg;*.jpeg;*.webp;*.bmp||')
        next done.call(false, 'Cancelled') unless path

        raise ArgumentError, 'the background remover needs the FurniMaker environment (A:/SKETCHUP/FurniMaker)' unless FurniMaker.cutout_ready?

        photo, = FurniMaker.checked(path, [1000, 1000, 1000])
        dir = File.expand_path(args['dir'].to_s.strip.empty? ? File.join(File.dirname(photo), "#{File.basename(photo, '.*')}_cutout") : args['dir'].to_s)
        job, out = FurniMaker.new_job('cutout.json')
        cmd = [FurniMaker.python, FurniMaker::CUTOUT_SCRIPT, photo, out, '--out-dir', dir] + FurniMaker.crop_args(args['box']) + FurniMaker.include_args(args['include']) + FurniMaker.add_args(args['add']) + FurniMaker.erase_args(args['erase'])
        FurniMaker.start_job(cmd, FurniMaker::ENV_VARS, job, out) do |res, j|
          next done.call(false, "Background remover: #{res['error'] || 'failed'} (log: #{j})") unless res['ok']

          text = "Background removed (#{res['how']}): #{(res['share'].to_f * 100).round}% of the picture kept. #{res['warning']} #{res['png']}".squeeze(' ')
          begin
            done.call(true, text, res.merge('files' => { 'png' => res['png'], 'mask' => res['mask'] }))
          rescue StandardError => e # the caller's own fault: said once, never answered twice
            warn "image_remove_background: #{e.class}: #{e.message}"
          end
        end
      end
    end

    def self.measure(entities)
      bb = Geom::BoundingBox.new
      entities.each { |e| bb.add(e.bounds) }
      [bb.width.to_mm, bb.height.to_mm]
    end

    def self.true_size?(want, got)
      want.zip(got).all? { |w, g| (w - g).abs <= [0.5, w * 1e-4].max }
    end

    def self.ask_drawing_unit(path)
      r = UI.inputbox(['Drawing unit'], ['Millimetres'], [ASK_UNITS.keys.join('|')],
                      "#{File.basename(path)}: units are not stored in the file")
      r && ASK_UNITS[r[0]]
    end

    def self.import_with_units(path, mm_per_unit, extents, args, &done)
      guard(done) do
        source = mm_per_unit ? 'read from the file' : 'chosen by you'
        mm_per_unit ||= args['drawing_mm_per_unit']&.to_f || ask_drawing_unit(path)
        next done.call(false, 'Import cancelled: the drawing units are needed') unless mm_per_unit

        name, one, importer = DRAWING_UNITS.find { |k, _| (k - mm_per_unit).abs < 1e-9 }&.last
        next done.call(false, "Unsupported drawing unit (1 unit = #{Units.length(mm_per_unit)})") unless importer

        project = Units.current(model)
        unless args['confirm'] || SAME_SYSTEM.fetch(project, []).include?(mm_per_unit)
          msg = "This drawing is in #{name} (#{source}); the project uses #{Units.info(model)[:label]}.\n\n" \
                "Import it at true size? 1 #{one} = #{Units.length(mm_per_unit)}.\n" \
                'Your drawing file is not changed.'
          next done.call(false, 'Import cancelled') unless UI.messagebox(msg, MB_OKCANCEL) == IDOK
        end

        before = model.entities.to_a
        ok = model.import(path, show_summary: false, units: importer)
        next done.call(false, "SketchUp could not import #{File.basename(path)}") unless ok

        added = model.entities.to_a - before
        got = measure(added)
        data = { 'drawing_unit' => name, 'size_mm' => got }
        text = "Imported #{File.basename(path)} (drawing in #{name}, #{source})"
        if extents
          want = extents['size'].map { |v| v * mm_per_unit }
          data['expected_mm'] = want
          unless true_size?(want, got)
            # SketchUp's importer applies its own unit guess (inches when the file has none). Correct it with one
            # uniform scale about the drawing origin, so coordinates stay where the drawing puts them.
            f = want[0] / got[0]
            next done.call(false, "Import size could not be verified (#{got.map { |g| Units.length(g) }.join(' × ')} imported, #{want.map { |w| Units.length(w) }.join(' × ')} expected); press Ctrl+Z") unless (want[1] / got[1] - f).abs < 1e-6 * f.abs
            Builder.operation(model, 'Drawing to true size', transparent: true) do # merges with the import
              model.entities.transform_entities(Geom::Transformation.scaling(ORIGIN, f), added)
            end
            got = data['size_mm'] = measure(added)
            data['rescaled_by'] = f
          end
          data['true_size'] = true_size?(want, got)
          text += data['true_size'] ? ': true size confirmed' : ': SIZE MISMATCH, press Ctrl+Z'
        else
          text += ' (DWG: size cannot be verified against the file)'
        end
        done.call(true, "#{text}, #{Units.length(got[0])} × #{Units.length(got[1])}", data)
      end
    end

    def self.apply_material(args, &done)
      targets = model.selection.select { |e| e.respond_to?(:material=) }
      return done.call(false, 'Select faces, groups or components first') if targets.empty?

      guard(done) do
        model.start_operation("ARCHITECT AI: Material #{args['material']['name']}", true)
        begin
          mat = Builder.material(model, args['material'])
          targets.each do |e|
            e.material = mat
            # parts with painted wood grain: their faces carry the old wood, so repaint them (this part only)
            next unless e.respond_to?(:definition) && e.definition.get_attribute(DICT, 'grain')

            e.make_unique
            faces = e.definition.entities.grep(Sketchup::Face)
            if Builder.grain?(args['material'])
              Builder.grain(e.definition.entities, mat, args['material'])
            else
              faces.each { |f| f.material = nil }
              e.definition.delete_attribute(DICT, 'grain')
            end
          end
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
        done.call(true, "Scenes created: #{DRAWINGS.join(', ')} (plan cut at #{Units.length(PLAN_CUT_MM)})")
      end
    end

    EYE_MM = 1500
    VIEW_FOV = 60.0
    # viewport preview style captured by the presentation scenes: no profile outlines, soft sun shadows with a bright
    # shadow side (otherwise ceilings and inner walls read almost black)
    PREVIEW_RENDER = { 'DrawSilhouettes' => false }.freeze
    PREVIEW_SHADOW = { 'DisplayShadows' => true, 'Light' => 80, 'Dark' => 60, 'UseSunForAllShading' => false }.freeze

    # inside-wall point of an opening's centre and the inward direction (offsets run round the room from the south wall)
    def self.opening_point(o, w, d)
      off = o['offset'].to_f
      { 'S' => [[off, 0], [0, 1]], 'E' => [[w, off], [-1, 0]], 'N' => [[w - off, d], [0, -1]], 'W' => [[0, d - off], [1, 0]] }[o['wall']]
    end

    # Eye-level presentation scenes of the selected room: entrance, far corner, window wall. Two-point perspective
    # (camera and target at the same height, so walls stay vertical). Room coordinates are inside the walls.
    def self.presentation_views(_args, &done)
      room = selected_room or return done.call(false, 'Select an ARCHITECT AI room first')

      guard(done) do
        p = room_params(room)
        walls = p['walls_mm'] || {}
        tw, ts = (walls['W'] || p['wall_mm']).to_f, (walls['S'] || p['wall_mm']).to_f
        w = p['width_mm'].to_f - tw - (walls['E'] || p['wall_mm']).to_f
        d = p['depth_mm'].to_f - ts - (walls['N'] || p['wall_mm']).to_f
        at = ->(x, y) { Geom::Point3d.new((x + tw).mm, (y + ts).mm, EYE_MM.mm).transform(room.transformation) }
        openings = p['openings'] || []
        door = openings.find { |o| o['kind'] == 'door' } || { 'wall' => 'S', 'offset' => w / 2 }
        (dx, dy), (nx, ny) = opening_point(door, w, d)
        centre = [w / 2, d / 2]
        corners = [[450, 450], [w - 450, 450], [w - 450, d - 450], [450, d - 450]]
        far = corners.max_by { |cx, cy| (cx - dx)**2 + (cy - dy)**2 }
        # entrance looks at the far corner (two walls in view, not one flat wall); the corner view looks back at the centre
        views = { 'Entrance' => [[dx + nx * 700, dy + ny * 700], far], 'Corner' => [far, centre] }
        win = openings.select { |o| o['kind'] == 'window' }.max_by { |o| o['width'].to_f }
        if win
          (wx, wy), (vx, vy) = opening_point(win, w, d)
          span = vx.zero? ? d : w
          views['Window wall'] = [[wx + vx * (span - 700), wy + vy * (span - 700)], [wx, wy]]
        end
        model.start_operation('ARCHITECT AI: Presentation views', true)
        ro, si = model.rendering_options, model.shadow_info
        saved = [PREVIEW_RENDER.keys.to_h { |k| [k, ro[k]] }, PREVIEW_SHADOW.keys.to_h { |k| [k, si[k]] }, model.active_view.camera]
        begin
          PREVIEW_RENDER.each { |k, v| ro[k] = v }
          PREVIEW_SHADOW.each { |k, v| si[k] = v }
          names = views.map do |label, (eye, target)|
            name = "AI View - #{label}"
            model.pages.erase(model.pages[name]) if model.pages[name]
            model.active_view.camera = Sketchup::Camera.new(at.call(*eye), at.call(*target), Z_AXIS, true, VIEW_FOV)
            model.pages.add(name).description = 'Viewport preview (SketchUp style and sun shadows), not a render'
            name
          end
          saved[0].each { |k, v| ro[k] = v } # the user's own view settings come back; the scenes keep the preview style
          saved[1].each { |k, v| si[k] = v }
          model.active_view.camera = saved[2]
          model.commit_operation
          done.call(true, "Scenes created: #{names.join(', ')} (eye level #{Units.length(EYE_MM)}; viewport previews, not renders)",
                    'scenes' => names)
        rescue StandardError
          model.abort_operation
          raise
        end
      end
    end

    def self.make_drawings
      b = model.bounds
      c = b.center
      r = b.diagonal
      ents = model.entities
      cut = ents.grep(Sketchup::SectionPlane).find { |s| s.get_attribute(DICT, 'type') == 'plan_cut' }
      unless cut
        cut = ents.add_section_plane([c.x, c.y, b.min.z + PLAN_CUT_MM.mm], [0, 0, -1])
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
        symbols = model.layers[Builder::PLAN_SYMBOLS]
        symbols.visible = (name == 'AI Plan') if symbols # captured by the scene: swing arcs in the plan only
        pages.add(name)
      end
      pages.selected_page = pages['AI Plan']
    end

    # Volume scale of a transformation: |det| of its 3x3 part. SketchUp keeps uniform scale in element 15.
    def self.volume_factor(tr)
      a = tr.to_a
      det = a[0] * (a[5] * a[10] - a[9] * a[6]) - a[4] * (a[1] * a[10] - a[9] * a[2]) + a[8] * (a[1] * a[6] - a[5] * a[2])
      (det / a[15]**3).abs
    end

    # Sum of the closed-solid leaf parts of a furniture item (cubic inches), scaled by the transformations above them.
    def self.solid_volume(entities, tr)
      entities.grep(Sketchup::ComponentInstance).sum do |c|
        kids = c.definition.entities.grep(Sketchup::ComponentInstance)
        t = tr * c.transformation
        # #volume includes the instance's own transformation, not those above it (as for groups)
        own = kids.empty? && c.manifold? && c.volume.positive? ? c.volume * volume_factor(tr) : 0
        own + solid_volume(c.definition.entities, t)
      end
    end

    # parent: accumulated transformation of the groups above, since Group#volume ignores them
    def self.collect_parts(entities, parent = IDENTITY, out = [])
      entities.each do |e|
        next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)

        if e.get_attribute(DICT, 'type') == 'part'
          v = e.volume
          row = { 'category' => e.get_attribute(DICT, 'category'), 'name' => e.name,
                  'material' => e.get_attribute(DICT, 'face_finish') || e.material&.display_name,
                  'volume_m3' => v.positive? ? v * volume_factor(parent) * IN3_TO_M3 : 0 }
          q = e.get_attribute(DICT, 'quantity')
          row['quantity'] = JSON.parse(q) if q # engine-stated quantity with its basis (modelled / calculated / estimate)
          out << row
        elsif e.get_attribute(DICT, 'type') == 'opening' # doors and windows: one row each; parts in their schedule
          out << { 'category' => e.get_attribute(DICT, 'kind').to_s.capitalize, 'name' => e.name,
                   'material' => 'Several (see opening schedule)', 'volume_m3' => 0 }
        elsif e.get_attribute(DICT, 'type') == 'furniture' # built furniture: one row per item; boards etc. in its schedule
          out << { 'category' => 'Furniture', 'name' => "Furniture - #{e.name}", 'material' => 'Several (see furniture schedule)',
                   'volume_m3' => solid_volume(e.definition.entities, parent * e.transformation) * IN3_TO_M3 }
        else
          collect_parts(e.definition.entities, parent * e.transformation, out)
        end
      end
      out
    end

    def self.boq(_args, &done)
      parts = collect_parts(model.entities)
      return done.call(false, 'No ARCHITECT AI parts in this model yet') if parts.empty?

      Jobs.run('boq', { 'parts' => parts }, label: 'Calculate BOQ') do |ok, d|
        next done.call(false, d) unless ok

        # engine quantities are m³; shown and exported in the project's volume unit
        d['rows'].each do |r|
          r['volume'] = Units.volume(model, r['volume_m3'])[0].round(3)
          next unless r['quantity']

          # stated quantities in the project's units (lengths in m or ft)
          v, u = case r['unit']
                 when 'm2' then Units.area(model, r['quantity'])
                 when 'm3' then Units.volume(model, r['quantity'])
                 when 'm' then Units.current(model) == 'ft_in' ? [r['quantity'] / 0.3048, 'ft'] : [r['quantity'], 'm']
                 else [r['quantity'], r['unit']]
                 end
          r['quantity_text'] = "#{v.round(3)} #{u}"
        end
        d['total_volume'], d['volume_unit'] = Units.volume(model, d['total_volume_m3'])
        d['total_volume'] = d['total_volume'].round(3)
        @last_boq = d
        done.call(true, "#{d['part_count']} parts, #{d['total_volume']} #{d['volume_unit']} total", d)
      end
    end

    def self.boq_export(args, &done)
      return done.call(false, 'Calculate the BOQ first') unless @last_boq

      path = args['path'] || UI.savepanel('Save BOQ', '', 'ARCHITECT_AI_BOQ.csv')
      return done.call(false, 'Export cancelled') unless path

      guard(done) do
        CSV.open(path, 'w') do |csv|
          csv << ['Category', 'Item', 'Material', 'Count', "Volume (#{@last_boq['volume_unit']})", 'Quantity', 'Basis']
          @last_boq['rows'].each { |r| csv << r.values_at('category', 'item', 'material', 'count', 'volume', 'quantity_text', 'basis') }
          csv << ['Total', '', '', @last_boq['part_count'], @last_boq['total_volume'], '', '']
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

    def self.render_photoreal(args, &done)
      guard(done) { RenderExport.photoreal(model, dry_run: args['dry_run'] == true, &done) }
    end

    def self.cancel_job(args, &done)
      Jobs.cancel(args['id']) || Deck.cancel(args['id']) ? done.call(true, 'Cancel requested') : done.call(false, 'That job already finished')
    end

    # AI1: whole-house design workspace (house.rb)
    def self.house_analyse(args, &done)
      guard(done) { House.analyse(args, &done) }
    end

    def self.house_build(args, &done)
      guard(done) { House.build(args, &done) }
    end

    def self.house_from_drawing(args, &done)
      guard(done) { House.build_from_drawing(args, &done) }
    end

    def self.house_import_and_build(args, &done)
      guard(done) { House.import_and_build(args, &done) }
    end

    def self.house_concepts(args, &done)
      guard(done) { House.concepts(args, &done) }
    end

    def self.house_apply_concept(args, &done)
      guard(done) { House.apply_concept(args, &done) }
    end

    def self.house_alternatives(args, &done)
      guard(done) { House.alternatives(args, &done) }
    end

    def self.house_keep(args, &done)
      guard(done) { House.keep(args, &done) }
    end

    def self.house_history(args, &done)
      guard(done) { House.history(args, &done) }
    end

    def self.house_restore(args, &done)
      guard(done) { House.restore(args, &done) }
    end

    def self.house_undo(args, &done)
      guard(done) { House.undo(args, &done) }
    end

    def self.house_rebuild_room(args, &done)
      guard(done) { House.rebuild_room(args, &done) }
    end

    def self.house_reference(args, &done)
      guard(done) { House.reference(args, &done) }
    end

    def self.house_package(args, &done)
      guard(done) { Package.build(args, &done) }
    end

    def self.house_rcp(args, &done)
      guard(done) { House.rcp(args, &done) }
    end

    def self.house_coohom_import(args, &done)
      guard(done) { House.coohom_import(args, &done) }
    end

    def self.house_qa(args, &done)
      guard(done) { House.qa(args, &done) }
    end

    def self.house_coohom_export(args, &done)
      guard(done) { House.coohom_export(args, &done) }
    end

    def self.house_instruct(args, &done)
      guard(done) { House.instruct(args, &done) }
    end

    # AI4: the local model (Ollama on this computer). Status for the Design tab; a client's brief read into a form.
    def self.ai_status(_args, &done)
      Jobs.run('ai.status', {}, label: 'Local AI status') { |ok, d| done.call(ok, ok ? (d['model'] ? "Local AI: #{d['model']}" : (d['note'] || 'Ollama is not running')) : d, ok ? d : nil) }
    end

    def self.ai_brief(args, &done)
      Jobs.run('ai.brief', { 'text' => args['text'].to_s }, label: 'Read brief (local AI)') do |ok, d|
        done.call(ok, ok ? "Brief read by #{d['model']}: #{d['brief']['bhk']} BHK, #{d['brief']['rooms'].size} room types; programme of #{d['programme']['rooms'].size} rooms, #{d['programme']['rooms_m2']} m2#{d['programme']['fits'] ? '' : ' (does not fit)'}" : d, ok ? d : nil)
      end
    end

    # FurniMaker (a furniture photo to a model at its real size) opens in its own window, from the panel's step 12.
    def self.furnimaker_open(_args, &done)
      guard(done) do
        FurniMaker.show
        done.call(true, 'FurniMaker is open in its own window')
      end
    end

    # The Room Generator (a photo of a whole room to that room, furnished) opens in its own window, from step 13.
    def self.design_reader_open(_args, &done)
      guard(done) do
        DesignReader.show
        done.call(true, 'The Design Reader is open in its own window')
      end
    end

    def self.room_generator_open(_args, &done)
      guard(done) do
        RoomGenerator.show
        done.call(true, 'The Room Generator is open in its own window')
      end
    end

    def self.room_generator_spaces(args, &done) = guard(done) { RoomGenerator.spaces_action(args, &done) }

    def self.room_generator_generate(args, &done) = guard(done) { RoomGenerator.generate_action(args, &done) }

    # Room references: images per room, each a room photo (the room is generated to match) or a mood board (its style
    # is applied to that room); stored on the house, kept across rebuilds.
    def self.room_refs_list(args, &done) = guard(done) { RoomRefs.list(args, &done) }

    def self.room_refs_add(args, &done) = guard(done) { RoomRefs.add(args, &done) }

    def self.room_refs_remove(args, &done) = guard(done) { RoomRefs.remove(args, &done) }

    def self.room_refs_generate(args, &done) = guard(done) { RoomRefs.generate(args, &done) }

    # Command bar: plain words -> a plan of whitelisted actions (args text, provider, attached: photo paths).
    def self.command_plan(args, &done) = guard(done) { Commander.plan(args['text'], args['provider'], args['attached'], args, &done) }

    # Copilot: the owner Project rules (args text saves them) and the conversation kept with the model (args add, clear).
    def self.command_rules(args, &done) = guard(done) { done.call(true, 'Project rules', 'rules' => args.key?('text') ? Commander.set_rules(args['text']) : Commander.rules) }
    def self.command_context(args, &done) = guard(done) { done.call(true, 'Context', Commander.context_chip(args)) }
    def self.command_history(args, &done) = guard(done) { done.call(true, 'Copilot conversation', 'history' => Commander.history_action(args)) }
    def self.ar_export(args, &done) = guard(done) { ArExport.run(args, &done) }

    # Command bar: run a plan's steps in order (args steps, attached); anything outside the action list is refused.
    def self.command_run(args, &done) = guard(done) { Commander.run(args['steps'], args['attached'], &done) }

    # Command bar: a photo to attach (the file picker); its path stays on this computer.
    def self.command_attach(_args, &done)
      guard(done) do
        path = UI.openpanel('Attach a photo', Models::DOWNLOADS.find { |d| Dir.exist?(d) }.to_s, 'Images|*.jpg;*.jpeg;*.png;*.webp;*.bmp||')
        path && path =~ FurniMaker::PHOTO ? done.call(true, File.basename(path), 'path' => path) : done.call(false, 'No photo chosen')
      end
    end

    def self.room_generator_change(args, &done)
      guard(done) { RoomGenerator.change_action(args, &done) }
    end

    # AI connections: args set: true saves one (kind, model, base_url, key; clear: true removes it). Keys are never sent back.
    def self.ai_providers(args, &done)
      guard(done) do
        # a pasted key alone: provider, models and the check are worked out (Commander.connect_key); the key is never sent back
        next Commander.connect_key(args['key']) { |ok, text, list| done.call(ok, text, 'providers' => list) } if args['connect'] == true

        list = args['set'] == true ? Commander.set_provider(args) : Commander.providers
        done.call(true, args['set'] == true ? "Saved the #{args['kind']} connection" : 'AI connections', 'providers' => list)
      end
    end

    # Cross-check: every connected AI (the local ones, and each cloud AI under AI connections) scores the same thing and
    # must approve it. what: plan (folder: a drafted plan's folder, default the open house's plan), design (the open
    # house's interior design), or text (facts given). Only rooms, sizes and finishes are sent: no names, paths or keys.
    def self.ai_review(args, &done)
      guard(done) do
        what = args['what'].to_s.empty? ? 'plan' : args['what'].to_s
        house = House.find
        facts = case what
                when 'text' then args['text'].to_s
                when 'design'
                  raise ArgumentError, 'Build the house first' unless house

                  rooms = House.read(house, 'rooms', []).map { |r| "#{r['id']} #{r['name'] || r['type']} (#{r['type']}, #{r['area_m2']} m2, #{r['storey']})" }
                  d = House.read(house, 'design', {})
                  "Interior design of a house. Rooms:\n#{rooms.join("\n")}\nStyle: #{d['style'] || 'none set'}; concept: #{d['concept'] || 'none'}.\n" \
                    "Decisions by room type: #{JSON.generate(d['room_types'] || {})}\nDecisions by room: #{JSON.generate(d['rooms'] || {})}"
                when 'plan'
                  folder = args['folder'].to_s.empty? ? house&.get_attribute(DICT, 'plan_folder').to_s : args['folder'].to_s
                  raise ArgumentError, 'No drafted plan: draft one from a brief first (or give its folder)' unless File.file?(File.join(folder, 'plan.json'))

                  Commander.plan_facts(folder)
                else raise ArgumentError, 'what: plan, design or text'
                end
        Commander.review(what == 'design' ? 'design' : 'plan', facts, args['kinds'].is_a?(Array) ? args['kinds'] : nil, &done)
      end
    end

    # The owner's model library (.skp files by kind): where it is and what it holds; open: show the folder.
    def self.models_status(args, &done)
      guard(done) do
        s = Models.summary
        UI.openURL("file:///#{s['folder']}") if args['open'] == true # File.expand_path gives forward slashes
        kinds = s['by_kind'].map { |k, n| "#{k} #{n}" }.join(', ')
        done.call(true, s['models'].zero? ? "Model library is empty: put .skp files in #{s['folder']} (one folder per kind)" :
                                            "Model library: #{s['models']} models (#{kinds}) in #{s['folder']}", s)
      end
    end

    # The model library picker: the models of a kind (sizes as indexed), the sources, the kinds.
    def self.models_library(args, &done)
      guard(done) do
        kind = args['kind'].to_s
        items = Models.catalog(model).select { |m| kind.empty? || m['kind'] == kind }
                      .map { |m| m.slice('kind', 'path', 'w', 'd', 'h', 'faces', 'rot').merge('name' => File.basename(m['path'], '.skp')) }
        done.call(true, "#{items.size} #{kind.empty? ? '' : "#{kind.tr('_', ' ')} "}models in the library", { 'kind' => kind, 'kinds' => Models::KINDS, 'items' => items, 'advice' => Models::ADVICE,
                                                                                                           'sources' => Models::SOURCES.map { |id, s| { 'id' => id, 'name' => s['name'], 'note' => s['note'], 'what' => s['what'] || 'models' } } })
      end
    end

    def self.models_source(args, &done)
      guard(done) { done.call(true, "Opened #{Models.open_source(args['source'].to_s, args['kind'].to_s)}") }
    end

    # Add to the library: a downloaded .skp the owner chooses, or the selected component (from 3D Warehouse, say).
    def self.models_add(args, &done)
      guard(done) do
        kind, rot = args['kind'].to_s, args['rot'].to_i
        scaled = false
        dest = if args['from'] == 'selection'
                 inst = model.selection.grep(Sketchup::ComponentInstance).first
                 next done.call(false, 'Select one component in the model first (a 3D Warehouse model is one)') unless inst

                 t = inst.transformation # a scaled instance: the library keeps the definition's own size
                 scaled = [t.xaxis, t.yaxis, t.zaxis].any? { |v| (v.length.to_f - 1).abs > 1e-3 }
                 Models.add_definition(inst.definition, kind, rot: rot)
               else
                 path = UI.openpanel('Add a downloaded model to the library', Models::DOWNLOADS.find { |d| Dir.exist?(d) }.to_s, 'SketchUp models|*.skp||')
                 next done.call(false, 'No file chosen') unless path

                 Models.add_file(path, kind, rot: rot)
               end
        note = scaled ? ' (it was scaled in the model; the library keeps its own size)' : ''
        done.call(true, "Added #{File.basename(dest)} to #{kind.tr('_', ' ')}#{note}", { 'path' => dest })
      end
    end

    def self.models_place(args, &done)
      guard(done) do
        Models.pick(model, args['path'], args['rot'].to_i)
        done.call(true, 'Click in the model to place it')
      end
    end

    # The Assets library (assets.rb): furniture, materials and treatments, built-in and the owner's own
    def self.assets_list(args, &done) = guard(done) { Assets.list(args, &done) }
    def self.assets_add_material(args, &done) = guard(done) { Assets.add_material(args, &done) }
    def self.assets_add_furniture(args, &done) = guard(done) { Assets.add_furniture(args, &done) }
    def self.assets_import_folder(args, &done) = guard(done) { Assets.import_folder(args, &done) }
    def self.assets_thumbs(args, &done) = guard(done) { Assets.thumbs_build(args, &done) }
    def self.assets_use(args, &done) = guard(done) { Assets.use(args, &done) }
    def self.assets_update(args, &done) = guard(done) { Assets.update(args, &done) }
    def self.assets_materials(args, &done) = guard(done) { Assets.materials(args, &done) }

    # Opens a drawing, sheet, render or video ARCHITECT AI wrote, in the default app: only files inside its own output folders.
    OPEN_DIRS = %r{/(ArchitectAI Renders|ArchitectAI|[^/]*_drawings|[^/]*_climate_sheets|[^/]*_cad_sheets|[^/]*_present)/}i
    OPEN_EXT = %w[.svg .dxf .pdf .png .jpg .jpeg .mp4 .html .csv .exr .pptx].freeze
    def self.open_file(args, &done)
      guard(done) do
        path = File.expand_path(args['path'].to_s)
        unix = path.tr('\\', '/')
        ok = File.file?(path) && OPEN_EXT.include?(File.extname(path).downcase) && unix.match?(OPEN_DIRS)
        next done.call(false, 'Only drawings, sheets, renders and videos ARCHITECT AI wrote can be opened here') unless ok

        UI.openURL("file:///#{unix}")
        done.call(true, "Opened #{File.basename(path)}", 'path' => path)
      end
    end

    # The project chip's picker opens a saved model from the recent-projects list (projects.json) only.
    def self.project_open(args, &done)
      guard(done) do
        path = File.expand_path(args['path'].to_s)
        list = File.file?(House::PROJECTS) ? (JSON.parse(File.read(House::PROJECTS)) rescue []) : []
        known = list.any? { |p| p['path'].to_s.downcase.end_with?('.skp') && File.expand_path(p['path'].to_s).casecmp?(path) }
        next done.call(false, 'Only a saved project from the recent list can be opened here') unless known
        next done.call(false, "#{File.basename(path)} is no longer on disk") unless File.file?(path)
        next done.call(true, "#{File.basename(path)} is already open", 'path' => path) if !model.path.empty? && File.expand_path(model.path).casecmp?(path)

        done.call(true, "Opening #{File.basename(path)}", 'path' => path)
        UI.start_timer(0.3, false) { Sketchup.open_file(path) } # after the reply: SketchUp may first ask to save this model
      end
    end

    def self.ai_reference(args, &done)
      guard(done) { House.reference_ai(args, &done) }
    end

    def self.ai_plan(args, &done)
      guard(done) { House.from_brief(args, &done) }
    end

    # AI4-1 / AI4-6: edit the drafted plan in words (a preview version), build a version or option, list them
    def self.plan_edit(args, &done)
      guard(done) { House.plan_edit(args, &done) }
    end

    def self.plan_use(args, &done)
      guard(done) { House.plan_use(args, &done) }
    end

    def self.plan_versions(args, &done)
      guard(done) { House.plan_versions(args, &done) }
    end

    # AI6: the project record, its relations and what a change reaches
    def self.project_record(args, &done)
      guard(done) { House.project(args, &done) }
    end

    def self.project_budget(args, &done)
      guard(done) { House.budget(args, &done) }
    end

    # Directive v2 Parts 9-12: studios, critique, jury and synthesis on a brief, in the engine; reads only, builds nothing
    def self.plan_competition(args, &done)
      brief = args['brief']
      return done.call(false, 'plan_competition needs brief: an object such as {"bhk": 2, "carpet_sqft": 1000}') unless brief.is_a?(Hash)

      params = { 'brief' => brief, 'rounds' => args['rounds'] || 2 }
      params['style'] = args['style'].to_s if args['style']
      Jobs.run('design.competition', params, label: 'Design competition') do |ok, d|
        next done.call(false, d) unless ok

        f = d['final']
        head = f ? "winner #{f['source']} #{f['studio']}: #{f['score']}/10 on #{f['coverage_pct']} % of the jury weights" : 'the jury rejected every proposal'
        rank = d['jury']['ranking'].to_h { |x| [x['studio'], x] }
        studios = d['studios'].map do |s|
          m = s['measured']
          { 'id' => s['id'], 'arrangement' => s['arrangement'], 'palette' => s['palette'], 'score' => s['jury']['score'],
            'passes_gates' => s['jury']['passes_gates'], 'failed_gates' => (rank[s['id']] || {})['failed_gates'] || [],
            'footprint_mm' => m['footprint_mm'], 'carpet_m2' => m['carpet_m2'], 'max_span_mm' => m['max_span_mm'],
            'downlights' => (s['lighting'] || {}).values.sum { |v| v['downlights'] }, 'floor_m2' => s['floor_m2'] }
        end
        done.call(true, "Design competition: #{d['studios'].size} studios; #{head}",
                  'studios' => studios, 'final' => f, 'ranking' => d['jury']['ranking'], 'notes' => d['notes'], 'not_scored' => d['not_scored'], 'report_md' => d['report_md'])
      end
    end

    # AI5: AI Design from reference images (selected room / wall / piece), its assistant, furniture from a photo
    def self.ai_design_status(args, &done)
      guard(done) { AIDesign.status(args, &done) }
    end

    def self.ai_design_add_ref(args, &done)
      guard(done) { AIDesign.add_reference(args, &done) }
    end

    def self.ai_design_clear(args, &done)
      guard(done) { AIDesign.clear_references(args, &done) }
    end

    def self.ai_design_run(args, &done)
      guard(done) { AIDesign.design(args, &done) }
    end

    def self.ai_design_apply(args, &done)
      guard(done) { AIDesign.apply(args, &done) }
    end

    def self.ai_design_chat(args, &done)
      guard(done) { AIDesign.assistant(args, &done) }
    end

    def self.ai_furniture_photo(args, &done)
      guard(done) { AIDesign.furniture(args, &done) }
    end

    def self.ai_design_set_ref(args, &done)
      guard(done) { AIDesign.set_reference(args, &done) }
    end

    def self.ai_design_add_pieces(args, &done)
      guard(done) { AIDesign.add_pieces(args, &done) }
    end

    def self.ai_restyle_piece(args, &done)
      guard(done) { AIDesign.replace_piece(args, &done) }
    end

    def self.ai_piece_sheet(args, &done)
      guard(done) { AIDesign.piece_sheet(args, &done) }
    end

    def self.restart_engine(_args, &done)
      Engine.retry_now
      done.call(true, 'Checking the AI engine…')
    end

    # These create geometry, drawings or quantities: refused until the project's units are chosen.
    NEEDS_UNITS = %w[build_room build_demo_room upgrade_room furnish_room insert_furniture design_furniture furniture_variations update_furniture furniture_brief house_documents house_scenes project_pipeline
                     import_cad drawings presentation_views boq boq_export furniture_schedule furniture_schedule_export
                     house_analyse house_build house_rebuild_room house_from_drawing house_import_and_build
                     floor_set floor_add plan_tool_apply presets_add presets_remove presets_import_folder presets_apply presets_previews_build object_flip object_rotate object_align object_duplicate object_replace object_delete layers_regenerate object_set object_material_replace object_material_adjust render_ai_cameras render_ai_walkthrough render_ai_storyboard sim_sun_set sim_shadow_study drawings_space_section drawings_room_elevations drawings_room_wall_elevations drawings_room_ceiling drawings_room_plan drawings_room_sheet house_apply_concept house_keep house_restore house_undo house_instruct house_design house_rcp house_package house_coohom_export house_coohom_import ai_plan ai_reference plan_edit plan_use ai_design_apply ai_design_chat ai_furniture_photo ai_design_add_pieces ai_restyle_piece ai_piece_sheet project_budget room_refs_add room_refs_remove room_refs_generate assets_use present_views present_room_axon_sheet present_furniture_sheet present_board present_deck].freeze

    def self.house_documents(args, &done) = House.documents(args, &done)
    def self.house_scenes(args, &done) = House.scenes(args, &done)
    def self.project_pipeline(args, &done) = House.pipeline(args, &done)
    def self.dashboard(args, &done) = House.dashboard(args, &done)
    def self.navigator(args, &done) = guard(done) { House.navigator(args, &done) }
    def self.house_layout(args, &done) = guard(done) { House.layout_document(args, &done) }
    def self.navigator_show(args, &done) = guard(done) { House.navigator_show(args, &done) }

    def self.gated(name)
      m = method(name)
      lambda do |args, &done|
        next m.call(args, &done) if Units.ready?(model)

        Panel.show
        done.call(false, 'Choose the project measurement system first')
      end
    end

    PUBLIC = %w[status materials catalog project set_project_units new_project build_room build_demo_room upgrade_room furnish_room
                insert_furniture design_furniture furniture_catalog furniture_variations furniture_selected update_furniture
                furniture_schedule furniture_schedule_export furniture_manufacturing furniture_shop_sheet furniture_nl furniture_fit terrain_from_contours site_massing_build modelling_tools_list modelling_tool recipe_run recipe_list recipe_save recipe_examples import_cad cad_from_image image_remove_background apply_material drawings presentation_views boq boq_export render render_photoreal cancel_job restart_engine
                house_analyse house_build house_rebuild_room house_from_drawing house_import_and_build
                house_concepts house_apply_concept house_alternatives house_keep house_history house_restore house_undo
                house_reference house_instruct house_design house_rcp house_package house_coohom_export house_qa house_coohom_import ai_status ai_brief ai_plan furnimaker_open room_generator_open design_reader_open room_generator_change
                room_generator_spaces room_generator_generate room_refs_list room_refs_add room_refs_remove room_refs_generate command_plan command_run command_attach command_rules command_history command_context workspace ar_export ai_providers ai_review models_status models_library models_source models_add models_place ai_reference plan_edit plan_use plan_versions
                ai_design_status ai_design_add_ref ai_design_clear ai_design_run ai_design_apply ai_design_chat ai_furniture_photo
                ai_design_set_ref ai_design_add_pieces ai_restyle_piece ai_piece_sheet project_record project_budget plan_competition furniture_brief house_documents house_scenes project_pipeline dashboard navigator navigator_show model_snapshot concept_images panel_size house_layout
                assets_list assets_add_material assets_add_furniture assets_import_folder assets_thumbs assets_use assets_update assets_materials
                object_selected object_set object_material_replace object_material_adjust viewport_look
                presets_list presets_add presets_remove presets_import_folder presets_apply presets_previews_build
                floor_info floor_set floor_add floor_opacity plan_tools plan_tool_apply
                object_flip object_rotate object_align object_duplicate object_replace object_visibility object_delete
                site_lookup site_last site_sun site_apply_sun site_open_map
                layers_list layers_isolate layers_toggle layers_show_all layers_select layers_regenerate
                phase_set phase_list drawings_rooms drawings_space_section drawings_room_elevations drawings_room_wall_elevations drawings_room_ceiling drawings_room_plan drawings_room_sheet model_elevations model_section model_plan model_drawing_set schedules_finish schedules_doors_windows schedules_furniture
                sim_report sim_sun_set sim_shadow_study climate_sheets_build climate_sheets_spec_from_prompt climate_sheets_list site_search site_sun_view
                render_caps render_estimate render_start render_status render_cancel render_gallery render_open render_cameras render_pause render_resume
                render_ai_caps render_ai_direct render_ai_status render_ai_cancel render_ai_cameras render_ai_walkthrough render_ai_storyboard render_ai_enhance ai_view_render_start ai_view_render_status ai_view_render_cancel ai_concept_start ai_video_start ai_day_night_start ai_render_batch ai_board_start ai_studio_open open_file project_open
                present_style present_restore present_views present_room_axon_sheet present_furniture_sheet present_board present_deck
                cad_wardrobe_sheets cad_ceiling_halo cad_feature_walls cad_interior_sheets cad_plan_audit cad_block_library]
             .to_h { |n| [n, NEEDS_UNITS.include?(n) ? gated(n) : method(n)] }.freeze
  end
end
