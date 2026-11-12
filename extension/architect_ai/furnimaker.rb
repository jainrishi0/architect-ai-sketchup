# frozen_string_literal: true

require 'json'
require 'fileutils'
require 'uri'

module ArchitectAI
  # FurniMaker: one furniture photo becomes an editable SketchUp model at real size, saved into the model library so
  # every build can use it. A clean-room take on the photo-to-SketchUp loop of FurniMesh and SUAPP AIM
  # (replica/recon.md), all on this computer. Two routes:
  #   mesh        the photo's shape as a surface: TripoSR on the local GPU, run as its own process from its environment
  #               on A: (approved by the owner 2026-11-13). Light, smooth, coloured, scaled to the confirmed size.
  #               Best for upholstered and organic pieces: sofas, armchairs, lamps, decor.
  #   parametric  the local vision model reads the photo and Furniture Studio builds real construction (AIDesign).
  #               Best for casework: tables, cabinets, desks, beds. Editable parts and joinery.
  module FurniMaker
    HOME = (ENV['ARCHITECT_AI_FURNIMAKER'] || 'A:/SKETCHUP/FurniMaker').freeze
    SCRIPT = File.join(__dir__, 'furnimaker', 'furnimaker_mesh.py').freeze
    # typical W x D x H (mm) to start from; the owner confirms the real ones
    SIZES = { 'sofa' => [2100, 900, 820], 'armchair' => [800, 850, 850], 'bed' => [1900, 2150, 1100], 'bed_single' => [1050, 2100, 1000],
              'bedside' => [500, 400, 550], 'coffee_table' => [1200, 600, 420], 'side_table' => [500, 500, 550], 'console' => [1200, 400, 780],
              'dining_table' => [1800, 900, 750], 'dining_chair' => [480, 550, 880], 'desk' => [1400, 700, 750], 'office_chair' => [650, 650, 1100],
              'tv_unit' => [1800, 450, 500], 'bench' => [1400, 450, 450], 'vase' => [250, 250, 450], 'plant' => [600, 600, 1500], 'books' => [300, 220, 250],
              'floor_lamp' => [450, 450, 1650], 'table_lamp' => [350, 350, 600], 'decor' => [300, 300, 300], 'pendant' => [450, 450, 600],
              'art' => [900, 60, 700], 'mirror' => [800, 60, 1100] }.freeze
    DETAIL = { 'light' => 10_000, 'standard' => 25_000, 'fine' => 60_000 }.freeze
    MESH_KINDS = %w[sofa armchair dining_chair office_chair bench vase plant floor_lamp table_lamp decor pendant].freeze # route "auto"
    PHOTO = /\.(jpe?g|png|webp|bmp)\z/i

    def self.python = File.join(HOME, 'venv', 'Scripts', 'pythonw.exe') # no console window

    def self.mesh_ready?
      File.file?(python) && File.file?(File.join(HOME, 'TripoSR', 'tsr', 'system.py')) && File.file?(SCRIPT)
    end

    def self.route_for(kind, route)
      return route if %w[mesh parametric].include?(route)

      MESH_KINDS.include?(kind) && mesh_ready? ? 'mesh' : 'parametric'
    end

    # A photo and a size the owner gave: checked once for both routes. Returns [photo, [w, d, h]].
    def self.checked(photo, size)
      raise ArgumentError, 'choose a photo (JPG, PNG, WebP, BMP)' unless File.file?(photo.to_s) && photo.to_s =~ PHOTO

      size = Array(size).map(&:to_f)
      raise ArgumentError, 'sizes: width, depth, height in mm (50-4000)' unless size.size == 3 && size.all? { |v| v.finite? && v.between?(50, 4000) }

      [File.expand_path(photo.to_s), size]
    end

    # The mesh process for a photo: [command, env, job folder, out path].
    def self.mesh_command(photo, size, faces)
      raise ArgumentError, 'the mesh route is not installed (A:/SKETCHUP/FurniMaker)' unless mesh_ready?

      photo, size = checked(photo, size)

      job = File.join(HOME, 'jobs', "#{Time.now.strftime('%Y%m%d-%H%M%S')}-#{rand(1000)}")
      FileUtils.mkdir_p(job)
      out = File.join(job, 'mesh.json')
      env = { 'HF_HOME' => File.join(HOME, 'hf'), 'U2NET_HOME' => File.join(HOME, 'u2net'), 'PYTHONIOENCODING' => 'utf-8' }
      cmd = [python, SCRIPT, photo, out, '--size', *size.map { |v| v.round(1).to_s }, '--faces', faces.to_i.clamp(1000, 200_000).to_s]
      [cmd, env, job, out]
    end

    # Start the mesh route as its own process (SketchUp never waits on it); polls for the result file once a second and
    # calls on_done(result, job) on SketchUp's thread. Gives up after 20 minutes.
    def self.start_mesh(photo, size, faces, &on_done)
      cmd, env, job, out = mesh_command(photo, size, faces)
      log = File.join(job, 'log.txt')
      pid = Process.spawn(env, *cmd, out: log, err: %i[child out])
      waiter = Process.detach(pid)
      started = Time.now
      timer = UI.start_timer(1.0, true) do
        result = if File.file?(out) then (JSON.parse(File.read(out)) rescue { 'ok' => false, 'error' => 'unreadable result' })
                 elsif !waiter.alive? && !File.file?(out) then { 'ok' => false, 'error' => "the process stopped without a result; see #{log}" }
                 elsif Time.now - started > 1200 then { 'ok' => false, 'error' => "no result after 20 minutes; see #{log}" }
                 end
        if result
          UI.stop_timer(timer)
          begin
            on_done.call(result, job)
          rescue StandardError => e
            warn "FurniMaker: #{e.class}: #{e.message}"
          end
        end
      end
      job
    end

    # The same, waiting for the result (tests and scripted runs).
    def self.run_mesh(photo, size, faces)
      cmd, env, job, out = mesh_command(photo, size, faces)
      system(env, *cmd, out: File.join(job, 'log.txt'), err: %i[child out])
      File.file?(out) ? JSON.parse(File.read(out)) : { 'ok' => false, 'error' => "no result; see #{File.join(job, 'log.txt')}" }
    end

    # The mesh result as one component: a material per colour, soft and smooth edges (surfaces, not triangles), the
    # piece standing on z = 0 and centred. Returns the definition.
    def self.build(model, data, name)
      raise ArgumentError, data['error'].to_s unless data['ok']

      verts = data['verts'].map { |x, y, z| Geom::Point3d.new(x.mm, y.mm, z.mm) }
      model.start_operation('FurniMaker: build model', true)
      open_op = true
      defn = model.definitions.add(name)
      mats = data['mats'].each_with_index.map do |rgb, i|
        m = model.materials.add("#{name} colour #{i + 1}")
        m.color = Sketchup::Color.new(*rgb)
        m
      end
      data['faces'].each_index.group_by { |i| data['face_mat'][i] }.each do |mi, idx|
        pm = Geom::PolygonMesh.new
        map = {}
        idx.each do |fi|
          tri = data['faces'][fi].map { |vi| map[vi] ||= pm.add_point(verts[vi]) }
          pm.add_polygon(*tri) if tri.uniq.size == 3 # a triangle collapsed by rounding is left out
        end
        defn.entities.add_faces_from_mesh(pm, Geom::PolygonMesh::AUTO_SOFTEN | Geom::PolygonMesh::SMOOTH_SOFT_EDGES, mats[mi], mats[mi])
      end
      defn.set_attribute('architect_ai', 'furnimaker', JSON.generate(data['stats'] || {})) # the extension's dictionary (DICT)
      model.commit_operation
      defn
    rescue StandardError
      model.abort_operation if open_op # never an operation this method did not open
      raise
    end

    # Hand a made model to SketchUp's place tool; save it into the library under its kind.
    def self.place(model, defn) = model.place_component(defn)

    def self.save(defn, kind) = Models.add_definition(defn, kind)

    # ---- the FurniMaker window ----
    @dialog = nil
    @last = nil # the definition made last, for Place and Save

    def self.show
      @dialog ||= create
      @dialog.visible? ? @dialog.bring_to_front : @dialog.show
    end

    def self.create
      d = UI::HtmlDialog.new(dialog_title: 'FurniMaker - ARCHITECT AI', preferences_key: 'ArchitectAI_FurniMaker', width: 560, height: 720,
                             min_width: 460, min_height: 560, resizable: true, style: UI::HtmlDialog::STYLE_DIALOG)
      d.set_file(File.join(__dir__, 'ui', 'furnimaker.html'))
      d.add_action_callback('fm') { |_ctx, json| handle(JSON.parse(json)) }
      d
    end

    def self.reply(id, ok, text, data = {})
      @dialog&.execute_script("FM.reply(#{JSON.generate(id: id, ok: ok, text: text.to_s, data: data)})")
    end

    def self.handle(msg)
      id, a = msg['id'], msg['args'] || {}
      case msg['action']
      when 'state'
        reply(id, true, mesh_ready? ? 'Mesh route ready (local GPU)' : 'Mesh route not installed: parametric only',
              { 'kinds' => Models::KINDS, 'sizes' => SIZES, 'detail' => DETAIL.keys, 'mesh' => mesh_ready? })
      when 'photo'
        path = UI.openpanel('Furniture photo', Models::DOWNLOADS.find { |d| Dir.exist?(d) }.to_s, 'Images|*.jpg;*.jpeg;*.png;*.webp;*.bmp||')
        url = path && "file:///#{URI::DEFAULT_PARSER.escape(path.tr('\\', '/'), %r{[^A-Za-z0-9\-._~/:]})}"
        path && path =~ PHOTO ? reply(id, true, File.basename(path), { 'path' => path, 'url' => url }) : reply(id, false, 'No photo chosen')
      when 'make' then make(id, a)
      when 'place'
        return reply(id, false, 'Make a model first') unless @last&.valid? && @last.model.equal?(Sketchup.active_model)

        place(Sketchup.active_model, @last)
        reply(id, true, 'Click in the model to place it')
      when 'save'
        return reply(id, false, 'Make a model first') unless @last&.valid? && @last.model.equal?(Sketchup.active_model)

        path = save(@last, a['kind'].to_s)
        reply(id, true, "Saved to the model library: #{a['kind'].to_s.tr('_', ' ')} / #{File.basename(path)}", { 'path' => path })
      else reply(id, false, "Unknown action #{msg['action']}")
      end
    rescue StandardError => e
      reply(id, false, "#{e.class}: #{e.message}")
    end

    def self.make(id, a)
      kind = a['kind'].to_s
      raise ArgumentError, "unknown kind #{kind}" unless Models::KINDS.include?(kind)

      photo, size = checked(a['photo'], a['size'])
      route = route_for(kind, a['route'].to_s)
      if route == 'parametric'
        reply(id, true, 'Reading the photo with the local vision model, then building the parts…', { 'route' => 'parametric', 'done' => false })
        dims = { 'width' => size[0], 'depth' => size[1], 'height' => size[2] }
        return Actions::PUBLIC['ai_furniture_photo'].call('image_path' => photo, 'dims' => dims, 'save' => a['save'] == true) do |ok, text, data|
          reply(id, ok, "Parametric: #{text}", (data || {}).merge('route' => 'parametric', 'done' => true))
        end
      end
      model = Sketchup.active_model
      start_mesh(photo, size, DETAIL.fetch(a['detail'].to_s, DETAIL['standard'])) do |res, job|
        next reply(id, false, "Mesh: #{res['error']} (log: #{job})", { 'done' => true }) unless res['ok']
        next reply(id, false, 'The model changed while it was working: make it again in this one', { 'done' => true }) unless Sketchup.active_model.equal?(model)

        begin
          name = "FurniMaker #{kind.tr('_', ' ')} #{File.basename(photo, '.*')}"
          @last = build(model, res, name)
          place(model, @last)
        rescue StandardError => e
          next reply(id, false, "Building it in SketchUp failed: #{e.class}: #{e.message}", { 'done' => true })
        end
        s = res['stats']
        reply(id, true, "Made a #{kind.tr('_', ' ')}: #{s['faces']} faces, #{res['mats'].size} colours, #{size.map(&:round).join(' x ')} mm, " \
                        "#{s['seconds']} s on the #{s['device'] == 'cuda' ? 'GPU' : 'CPU'}. Click to place it, then save it to the library.",
              { 'route' => 'mesh', 'done' => true, 'stats' => s })
      end
      reply(id, true, 'Working on the GPU: background off, shape from the photo, then a light SketchUp model (about a minute)…', { 'route' => 'mesh', 'done' => false })
    end
  end
end
