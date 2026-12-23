# frozen_string_literal: true

require 'json'
require 'fileutils'
require 'uri'

module ArchitectAI
  # FurniMaker: one furniture photo becomes an editable SketchUp model at real size, saved into the model library so
  # every build can use it. A clean-room take on the photo-to-SketchUp loop of FurniMesh and SUAPP AIM
  # (replica/recon.md), all on this computer. Three routes:
  #   design      the photo read into a design: the local vision model chooses the piece's style (arms, base, sides,
  #               upholstery...) and the photo's own pixels give each part's colour; the piece is then built from clean
  #               named parts with textured materials, like a library model (Procedural::Furniture). Editable: the
  #               choices and colours come back to the window and the piece rebuilds without reading the photo again.
  #               For the kinds with a design (DESIGN_KINDS); the default for them.
  #   mesh        the photo's shape as a surface: TripoSR on the local GPU, run as its own process from its environment
  #               on A: (approved by the owner 2026-11-13). Light, smooth, coloured, scaled to the confirmed size.
  #               Best for upholstered and organic pieces: sofas, armchairs, lamps, decor.
  #   parametric  the local vision model reads the photo and Furniture Studio builds real construction (AIDesign).
  #               Best for casework: tables, cabinets, desks, beds. Editable parts and joinery.
  module FurniMaker
    HOME = (ENV['ARCHITECT_AI_FURNIMAKER'] || 'A:/SKETCHUP/FurniMaker').freeze
    SCRIPT = File.join(__dir__, 'furnimaker', 'furnimaker_mesh.py').freeze
    DESIGN_SCRIPT = File.join(__dir__, 'furnimaker', 'furnimaker_design.py').freeze
    CUTOUT_SCRIPT = File.join(__dir__, 'furnimaker', 'furnimaker_cutout.py').freeze
    DESIGN_KINDS = %w[bench side_table].freeze # route "auto" builds these from a design
    # typical W x D x H (mm) to start from; the owner confirms the real ones
    SIZES = { 'sofa' => [2100, 900, 820], 'armchair' => [800, 850, 850], 'bed' => [1900, 2150, 1100], 'bed_single' => [1050, 2100, 1000],
              'bedside' => [500, 400, 550], 'coffee_table' => [1200, 600, 420], 'side_table' => [500, 500, 550], 'console' => [1200, 400, 780],
              'dining_table' => [1800, 900, 750], 'dining_chair' => [480, 550, 880], 'desk' => [1400, 700, 750], 'office_chair' => [650, 650, 1100],
              'tv_unit' => [1800, 450, 500], 'bench' => [1400, 450, 450], 'vase' => [250, 250, 450], 'plant' => [600, 600, 1500], 'books' => [300, 220, 250],
              'floor_lamp' => [450, 450, 1650], 'table_lamp' => [350, 350, 600], 'decor' => [300, 300, 300], 'pendant' => [450, 450, 600],
              'art' => [900, 60, 700], 'mirror' => [800, 60, 1100] }.freeze
    DETAIL = { 'light' => 10_000, 'standard' => 25_000, 'fine' => 60_000, 'best' => 150_000 }.freeze # best: fabric and soft forms keep their surface; heavy in SketchUp
    MESH_KINDS = %w[sofa armchair dining_chair office_chair bench vase plant floor_lamp table_lamp decor pendant].freeze # route "auto"
    PHOTO = /\.(jpe?g|png|webp|bmp)\z/i

    def self.python = File.join(HOME, 'venv', 'Scripts', 'pythonw.exe') # no console window

    def self.mesh_ready?
      File.file?(python) && File.file?(File.join(HOME, 'TripoSR', 'tsr', 'system.py')) && File.file?(SCRIPT)
    end

    def self.design_ready? = File.file?(python) && File.file?(DESIGN_SCRIPT)

    def self.cutout_ready? = File.file?(python) && File.file?(CUTOUT_SCRIPT)

    # TRELLIS.2 (tools/ai_models/trellis2_run.py, its own venv on A:) makes a textured model from the photo, about 6 to 7 minutes;
    # the mesh script uses it when it is all there and falls back to TripoSR otherwise (FURNIMAKER_BACKEND=triposr forces TripoSR).
    def self.trellis_ready?
      root = ENV['TRELLIS2_ROOT'] || 'A:/AI_MODELS/trellis2'
      ENV['FURNIMAKER_BACKEND'] != 'triposr' && TOOLS_DIR && File.file?(File.join(TOOLS_DIR, 'trellis2_run.py')) &&
        [File.join('.venv', 'Scripts', 'python.exe'), File.join('weights', 'trellis2-4b'),
         File.join('weights', 'dinov3', 'dinov3-vitl16-pretrain-lvd1689m', 'model.safetensors')].all? { |f| File.exist?(File.join(root, f)) }
    end

    def self.route_for(kind, route)
      return route if %w[design mesh parametric].include?(route)
      return 'design' if DESIGN_KINDS.include?(kind) && design_ready?

      MESH_KINDS.include?(kind) && mesh_ready? ? 'mesh' : 'parametric'
    end

    # A photo and a size the owner gave: checked once for every route. Returns [photo, [w, d, h]].
    def self.checked(photo, size)
      raise ArgumentError, 'choose a photo (JPG, PNG, WebP, BMP)' unless File.file?(photo.to_s) && photo.to_s =~ PHOTO

      [File.expand_path(photo.to_s), size_mm(size)]
    end

    # Width, depth, height as numbers (mm) or as typed in any unit ("5' 3\"", "1600 mm", "160 cm", a bare number in the
    # project's unit): [w, d, h] in mm, each within range (a piece of furniture: 50 mm to 4 m).
    def self.size_mm(size, range: 50..4000)
      mm = Array(size).each_with_index.map { |v, i| v.is_a?(String) ? Units.parse(v, %w[Width Depth Height][i] || 'Size').to_mm : v.to_f }
      unless mm.size == 3 && mm.all? { |v| v.finite? && range.cover?(v) }
        raise ArgumentError, "sizes: width, depth and height, each #{size_text([range.min]).first} to #{size_text([range.max]).first}"
      end


      mm
    end

    # The piece's box in a room photo (fractions x0 y0 x1 y1, at least 5 % each way) as script arguments.
    def self.crop_args(crop)
      return [] if crop.nil? || crop == []

      c = crop.is_a?(Array) && crop.size == 4 && crop.all?(Numeric) ? crop.map(&:to_f) : []
      ok = c.size == 4 && c.all? { |v| v.finite? && v.between?(0, 1) } && c[2] - c[0] >= 0.05 && c[3] - c[1] >= 0.05
      raise ArgumentError, 'crop: the box round the piece, as fractions x0 y0 x1 y1 (0-1)' unless ok

      ['--crop', *c.map { |v| v.round(4).to_s }]
    end

    # Boxes round parts the cut-out missed (a mirror or glossy panel): up to 8, fractions x0 y0 x1 y1 (0-1), as --include flags.
    def self.include_args(boxes)
      return [] if boxes.nil? || boxes == []

      ok = boxes.is_a?(Array) && boxes.size <= 8 && boxes.all? do |b|
        b.is_a?(Array) && b.size == 4 && b.all?(Numeric) && b.all? { |v| v.to_f.finite? && v.between?(0, 1) } && b[2] - b[0] >= 0.02 && b[3] - b[1] >= 0.02
      end
      raise ArgumentError, 'include: up to 8 boxes, each as fractions x0 y0 x1 y1 (0-1)' unless ok

      boxes.flat_map { |b| ['--include', *b.map { |v| v.to_f.round(4).to_s }] }
    end

    # Boxes round areas that are not the piece (a leg's side face in a front view, a shadow): up to 8, as --erase flags.
    def self.erase_args(boxes)
      return [] if boxes.nil? || boxes == []

      ok = boxes.is_a?(Array) && boxes.size <= 8 && boxes.all? do |b|
        b.is_a?(Array) && b.size == 4 && b.all?(Numeric) && b.all? { |v| v.to_f.finite? && v.between?(0, 1) } && b[2] - b[0] >= 0.005 && b[3] - b[1] >= 0.005
      end
      raise ArgumentError, 'erase: up to 8 boxes, each as fractions x0 y0 x1 y1 (0-1)' unless ok

      boxes.flat_map { |b| ['--erase', *b.map { |v| v.to_f.round(4).to_s }] }
    end

    # Polygons round parts nothing was kept of (a thin rail, a mesh tray): up to 8, each 3-16 points as flat fractions x1 y1 x2 y2 ... (0-1), as --add flags.
    def self.add_args(polys)
      return [] if polys.nil? || polys == []

      ok = polys.is_a?(Array) && polys.size <= 8 && polys.all? do |p|
        p.is_a?(Array) && p.size.even? && p.size.between?(6, 32) && p.all?(Numeric) && p.all? { |v| v.to_f.finite? && v.between?(0, 1) }
      end
      raise ArgumentError, 'add: up to 8 polygons, each 3-16 points as fractions x1 y1 x2 y2 ... (0-1)' unless ok

      polys.flat_map { |p| ['--add', *p.map { |v| v.to_f.round(4).to_s }] }
    end

    def self.new_job(file)
      job = File.join(HOME, 'jobs', "#{Time.now.strftime('%Y%m%d-%H%M%S')}-#{rand(1000)}")
      FileUtils.mkdir_p(job)
      [job, File.join(job, file)]
    end

    # tools/ai_models (BiRefNet, TRELLIS.2 runners): beside the extension in the repo; from the installed copy, beside the engine
    # the install wrote into config.json. Without it the installed copy fell back to the plain cut-outs and to TripoSR.
    TOOLS_DIR = begin
      cands = [ENV['ARCHITECT_AI_TOOLS'], File.expand_path('../../tools/ai_models', __dir__)]
      begin
        cfg = JSON.parse(File.read(File.join(ENV['LOCALAPPDATA'].to_s, 'ArchitectAI', 'config.json')))
        cands << File.join(File.dirname(cfg['engine_dir'].to_s), 'tools', 'ai_models') if cfg['engine_dir']
      rescue StandardError
        nil
      end
      cands.compact.find { |c| File.file?(File.join(c, 'birefnet_run.py')) }
    end
    ENV_VARS = { 'HF_HOME' => File.join(HOME, 'hf'), 'U2NET_HOME' => File.join(HOME, 'u2net'), 'PYTHONIOENCODING' => 'utf-8' }
               .merge(TOOLS_DIR ? { 'ARCHITECT_AI_TOOLS' => File.expand_path(TOOLS_DIR) } : {}).freeze

    # The mesh process for a photo: [command, env, job folder, out path].
    # Things the owner marked as standing in front of the piece (up to 8 boxes, fractions x0 y0 x1 y1 of the photo): painted
    # out of the photo before the model is made.
    def self.occluder_args(boxes)
      return [] if boxes.nil? || boxes == []

      ok = boxes.is_a?(Array) && boxes.size <= 8 && boxes.all? do |b|
        b.is_a?(Array) && b.size == 4 && b.all?(Numeric) && b.all? { |v| v.to_f.finite? && v.between?(0, 1) } && b[2] - b[0] >= 0.02 && b[3] - b[1] >= 0.02
      end
      raise ArgumentError, 'marks: up to 8 boxes, each as fractions x0 y0 x1 y1 (0-1)' unless ok

      boxes.flat_map { |b| ['--occluder-box', *b.map { |v| v.to_f.round(4).to_s }] }
    end

    # More photos of the same piece, by the side they show ({'back' | 'left' | 'right' => path}), as --view flags: TRELLIS.2
    # then builds those sides from the photos, not from a guess.
    def self.view_args(views)
      return [] if views.nil? || views == {}

      ok = views.is_a?(Hash) && views.all? { |side, path| %w[back left right].include?(side.to_s) && File.file?(path.to_s) && path.to_s =~ PHOTO }
      raise ArgumentError, 'views: photos of the back, left or right of the same piece (JPG, PNG, WebP, BMP)' unless ok

      views.flat_map { |side, path| ['--view', side.to_s, File.expand_path(path.to_s)] }
    end

    def self.mesh_command(photo, size, faces, crop = nil, occluders = nil, views = nil)
      raise ArgumentError, 'the mesh route is not installed (A:/SKETCHUP/FurniMaker)' unless mesh_ready?

      photo, size = checked(photo, size)
      args = crop_args(crop) + occluder_args(occluders) + view_args(views)
      job, out = new_job('mesh.json')
      [[python, SCRIPT, photo, out, '--size', *size.map { |v| v.round(1).to_s }, '--faces', faces.to_i.clamp(1000, 200_000).to_s] + args, ENV_VARS, job, out]
    end

    # The design process for a photo (the vision model and the pixels): [command, env, job folder, out path].
    def self.design_command(photo, kind, crop = nil)
      raise ArgumentError, 'the design route needs the FurniMaker environment (A:/SKETCHUP/FurniMaker)' unless design_ready?
      raise ArgumentError, "no design for #{kind}: designs exist for #{DESIGN_KINDS.join(', ')}" unless DESIGN_KINDS.include?(kind)

      photo, = checked(photo, [1000, 1000, 1000])
      args = crop_args(crop)
      job, out = new_job('design.json')
      [[python, DESIGN_SCRIPT, photo, kind, out] + args, ENV_VARS, job, out]
    end

    def self.start_mesh(photo, size, faces, crop = nil, occluders = nil, views = nil, &on_done)
      start_job(*mesh_command(photo, size, faces, crop, occluders, views), limit: 1200 + 600 * (views || {}).size, &on_done) # each photo more is more sampling
    end

    def self.start_design(photo, kind, crop = nil, &on_done) = start_job(*design_command(photo, kind, crop), &on_done)

    # Start a route's process (SketchUp never waits on it); polls for the result file once a second and calls
    # on_done(result, job) on SketchUp's thread. Gives up after 20 minutes (limit, in seconds).
    def self.start_job(cmd, env, job, out, limit: 1200, &on_done)
      log = File.join(job, 'log.txt')
      pid = HiddenSpawn.spawn(env, *cmd, out: log, err: %i[child out])
      waiter = HiddenSpawn.detach(pid)
      started = Time.now
      timer = UI.start_timer(1.0, true) do
        result = if File.file?(out) then (JSON.parse(File.read(out)) rescue { 'ok' => false, 'error' => 'unreadable result' })
                 elsif !waiter.alive? && !File.file?(out) then { 'ok' => false, 'error' => "the process stopped without a result; see #{log}" }
                 elsif Time.now - started > limit
                   HiddenSpawn.kill(pid, tree: true) # with every process under it: left alive, it holds the GPU against the next job
                   { 'ok' => false, 'error' => "no result after #{limit / 60} minutes; see #{log}" }
                 end
        if result
          UI.stop_timer(timer)
          begin
            on_done.call(result, job)
          rescue StandardError => e # the window must hear of it, or it stays busy: handed back as a failed result
            warn "FurniMaker: #{e.class}: #{e.message}"
            begin
              on_done.call({ 'ok' => false, 'error' => "#{e.class}: #{e.message}" }, job)
            rescue StandardError => e2
              warn "FurniMaker: #{e2.class}: #{e2.message}"
            end
          end
        end
      end
      job
    end

    # The same, waiting for the result (tests and scripted runs).
    def self.run_mesh(photo, size, faces, crop = nil) = run_job(*mesh_command(photo, size, faces, crop))

    def self.run_design(photo, kind, crop = nil) = run_job(*design_command(photo, kind, crop))

    def self.run_job(cmd, env, job, out)
      HiddenSpawn.system(env, *cmd, out: File.join(job, 'log.txt'), err: %i[child out])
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
      return build_textured(model, defn, data, name, verts) if data['texture']

      data['faces'].each_index.group_by { |i| data['face_mat'][i] }.each do |mi, idx|
        pm = Geom::PolygonMesh.new
        map = {}
        idx.each do |fi|
          tri = data['faces'][fi].map { |vi| map[vi] ||= pm.add_point(verts[vi]) }
          pm.add_polygon(*tri) if tri.uniq.size == 3 # a triangle collapsed by rounding is left out
        end
        defn.entities.add_faces_from_mesh(pm, Geom::PolygonMesh::AUTO_SOFTEN | Geom::PolygonMesh::SMOOTH_SOFT_EDGES, mats[mi], mats[mi])
      end
      # one surface: every edge between two faces soft and smooth, the jagged line between colour regions too
      defn.entities.grep(Sketchup::Edge).each { |e| e.soft = e.smooth = true if e.faces.size == 2 }
      defn.set_attribute('architect_ai', 'furnimaker', JSON.generate(data['stats'] || {})) # the extension's dictionary (DICT)
      model.commit_operation
      defn
    rescue StandardError
      model.abort_operation if open_op # never an operation this method did not open
      raise
    end

    # A textured material's sheen: the generator's roughness map, and its metal map when it has one, on the colour
    # texture's UVs (SketchUp 2025+; shown where the model has a reflection environment, and by V-Ray). Left as it was
    # on an older SketchUp or when a map does not load: the sheen never costs the piece. True when the material has it.
    def self.sheen(mat, gloss)
      return false unless gloss.is_a?(Hash) && File.file?(gloss['roughness'].to_s) && mat.respond_to?(:roughness_texture=)

      done = false
      mat.roughness_enabled = true
      mat.roughness_factor = (gloss['roughness_factor'] || 1.0).to_f
      mat.roughness_texture = gloss['roughness']
      done = true # the roughness map is on: a metal map that fails after this leaves the sheen
      return true unless File.file?(gloss['metallic'].to_s) && mat.respond_to?(:metallic_texture=)

      mat.metalness_enabled = true
      mat.metallic_factor = (gloss['metallic_factor'] || 1.0).to_f
      mat.metallic_texture = gloss['metallic']
      true
    rescue StandardError => e
      Procedural.log(:warn, "FurniMaker sheen: #{e.message}") if defined?(Procedural) && Procedural.respond_to?(:log)
      done
    end

    SOFT_ROOM = 'ARCHITECT AI soft room'
    # Measured in the Photoreal face style: a matte grey 128 reads 125, white 240 reads 230 (it clips from 1.5) and polished
    # bronze stays below its own colour. At 0.45 the grey read 80 and oak came out a dark brown.
    SOFT_ROOM_EXPOSURE = 1.2

    # Something for a glossy piece to reflect: SketchUp shows a sheen only by an environment. When the model has none in
    # use, the extension's picture of a soft-lit room is set, for reflections alone (never as the sky). An environment
    # the model already uses is the owner's choice and is left alone. True when this call set one.
    def self.reflections(model)
      hdr = File.join(__dir__, 'textures', 'soft_room.hdr')
      return false unless model.respond_to?(:environments) && model.environments.current.nil? && File.file?(hdr)

      env = model.environments.find { |e| e.name == SOFT_ROOM } || model.environments.add(SOFT_ROOM, hdr) # (name, path): the other way round fails
      env.use_as_skydome = false
      env.use_for_reflections = true
      env.reflection_exposure = SOFT_ROOM_EXPOSURE
      model.environments.current = env
      true
    rescue StandardError => e
      Procedural.log(:warn, "FurniMaker reflections: #{e.message}") if defined?(Procedural) && Procedural.respond_to?(:log)
      false
    end

    PHOTOREAL = 6 # rendering_options['RenderMode'] of the Photoreal face style (2 is Shaded with Textures); found by trying each value
    def self.classic_engine?(model) = model.active_view.respond_to?(:graphics_engine) && model.active_view.graphics_engine == :graphics_engine_classic

    # A sheen is drawn only in the Photoreal face style, and only by SketchUp's new graphics engine. A view that is in
    # Shaded with Textures goes to Photoreal (the same textures, with their gloss); any other face style is the owner's
    # choice and is left alone. True when this call changed it.
    def self.photoreal_view(model)
      ro = model.rendering_options
      return false if classic_engine?(model) || ro['RenderMode'] != 2 || !ro['Texture']

      ro['RenderMode'] = PHOTOREAL
      true
    rescue StandardError => e
      Procedural.log(:warn, "FurniMaker photoreal view: #{e.message}") if defined?(Procedural) && Procedural.respond_to?(:log)
      false
    end

    # What to tell the owner about a glossy piece's sheen: where it shows, or why this SketchUp cannot draw it (its
    # classic graphics engine draws no roughness and no reflections, whatever the material and the model hold).
    def self.sheen_note(model, data)
      return '' unless data.is_a?(Hash) && data['texture'] && data['gloss'].is_a?(Hash) && File.file?(data['gloss']['roughness'].to_s)

      if classic_engine?(model)
        ' Its sheen is set, but this SketchUp is drawing with its classic graphics engine, which shows none: switch to the new graphics engine ' \
          'in Window > Preferences > Graphics and restart SketchUp to see it.'
      elsif model.rendering_options['RenderMode'] == PHOTOREAL
        ' Its sheen shows in the Photoreal face style, which the view is in (View > Face Style changes it).'
      else
        ' Its sheen shows only in the Photoreal face style (View > Face Style).'
      end
    rescue StandardError
      '' # a note only: it never costs the reply
    end

    # The TRELLIS.2 result: one material carrying its texture image, each triangle placed on it by its own UVs (a seam
    # splits a vertex's UV, and a PolygonMesh would keep only one of the two), then every edge soft and smooth. Through
    # Entities#build (SketchUp 2022+): 23,453 faces in 1.5 s, the same to the pixel; added one by one they froze SketchUp for 117 s.
    def self.build_textured(model, defn, data, name, verts)
      mat = model.materials.add("#{name} textured")
      mat.texture = data['texture']
      if sheen(mat, data['gloss'])
        reflections(model)
        photoreal_view(model)
      end
      uv = data['uv']
      skipped = 0
      add = lambda do |into|
        data['faces'].each do |tri|
          pts = tri.map { |i| verts[i] }
          next if tri.uniq.size < 3

          begin
            face = into.add_face(pts)
            next(skipped += 1) unless face

            face.position_material(mat, tri.each_with_index.flat_map { |vi, k| [pts[k], Geom::Point3d.new(uv[vi][0], uv[vi][1], 0)] }, true)
            face.back_material = mat
          rescue ArgumentError, TypeError, RuntimeError # a degenerate triangle is left out, never the whole model
            skipped += 1
          end
        end
      end
      defn.entities.respond_to?(:build) ? defn.entities.build(&add) : add.call(defn.entities)
      warn "FurniMaker: #{skipped} degenerate triangles left out" if skipped.positive?
      defn.entities.grep(Sketchup::Edge).each { |e| e.soft = e.smooth = true if e.faces.size == 2 }
      defn.set_attribute('architect_ai', 'furnimaker', JSON.generate(data['stats'] || {}))
      model.commit_operation
      defn
    end

    # ---- the design route: the photo's design built from clean parts ----
    # suede: the extension's own neutral brushed nap in the cloth's colour (it renders as its colour).
    # plain: a matte cloth in its colour alone. A tinted library image renders darker and redder than its colour in V-Ray
    # (a dusty pink velvet came out coral), so a reading that must match a photo's colour asks for plain.
    FABRICS = { 'velvet' => ['velour_velvet', 0.75], 'linen' => ['rough_linen', 0.9], 'boucle' => ['wool_boucle', 0.95],
                'leather' => ['brown_leather', 0.5], 'plain' => [nil, 0.9], 'suede' => [nil, 0.85] }.freeze
    METALS = { 'brass' => [181, 148, 82], 'bronze' => [122, 92, 62], 'chrome' => [200, 200, 205], 'black' => [34, 34, 36] }.freeze

    # A texture set from the engine's library (assets/textures; its real tile size from textures.json), to be tinted to
    # a colour. nil when the library is not on this computer: the finish is then colour only.
    def self.texture(set)
      cfg = Engine.config
      return nil unless cfg && cfg['engine_dir']

      maps = %w[diff rough nor_gl].to_h { |m| [m, File.join(File.dirname(cfg['engine_dir']), 'assets', 'textures', set, "#{set}_#{m}_1k.jpg")] }
      @tiles ||= JSON.parse(File.read(File.join(cfg['engine_dir'], 'architect_engine', 'textures.json')))['sets']
      tile = @tiles.dig(set, 'tile_mm')
      tile && maps.values.all? { |f| File.file?(f) } ? { 'available' => true, 'maps' => maps, 'tile_mm' => tile, 'tint' => true } : nil
    rescue StandardError
      nil
    end

    # One finish (SketchUp 2025+ PBR through the Builder): named by the piece, the texture and the colour, so an earlier
    # piece in another colour keeps its own.
    def self.finish(model, name, rgb, roughness: 0.6, metallic: 0.0, alpha: nil, set: nil, label: nil)
      kind = label || set || (metallic.positive? ? 'metal' : alpha ? 'glass' : 'finish') # the word renderers key their presets on
      spec = { 'name' => "#{name} #{kind} ##{format('%02x%02x%02x', *rgb)}", 'color' => rgb, 'roughness' => roughness, 'metallic' => metallic }
      spec['alpha'] = alpha if alpha
      spec['texture'] = texture(set) if set
      Builder.material(model, spec)
    end

    # The design's finishes: the upholstery fabric tinted to the photo's colour, the frame as its material, metal trims.
    def self.design_materials(model, data, name)
      d, c = data['design'], data['colours']
      metal = METALS[d['accent']]
      trim = metal && finish(model, name, metal, roughness: 0.3, metallic: d['accent'] == 'black' ? 0.4 : 1.0, label: d['accent'])
      wood = ->(rgb) { finish(model, name, rgb, roughness: 0.5, set: 'walnut_veneer_02') }
      case data['kind']
      when 'bench'
        set, rough = FABRICS.fetch(d['upholstery'], FABRICS['velvet'])
        frame = case d['frame_material']
                when 'wood' then wood.call(c['frame'])
                when 'metal' then finish(model, name, c['frame'], roughness: 0.4, metallic: 1.0, label: 'steel')
                when 'leather' then finish(model, name, c['frame'], roughness: 0.5, set: 'brown_leather')
                else finish(model, name, c['frame'], roughness: 0.3, label: 'lacquer')
                end
        fabric = if d['upholstery'] == 'suede' && defined?(RoomGenerator)
                   RoomGenerator.own_texture(model, "#{name} suede", 'suede_nap.jpg', c['upholstery'], 450)
                 else
                   finish(model, name, c['upholstery'], roughness: rough, set: set, label: set ? nil : 'cloth')
                 end
        { fabric: fabric, frame: frame, accent: trim }
      when 'side_table'
        # a smoked glass reads in a photo as its reflections: a neutral reading is taken as bronze smoke, a tinted one kept
        smoke = c['top'].max - c['top'].min < 18 ? [60, 54, 48] : c['top'].map { |v| v.clamp(60, 255) }
        top = case d['top']
              when 'smoked_glass' then finish(model, name, smoke, roughness: 0.02, alpha: 0.8, label: 'glass') # dark, mirror-like, a little see-through
              when 'clear_glass' then finish(model, name, [214, 226, 224], roughness: 0.03, alpha: 0.3)
              when 'marble' then finish(model, name, c['top'], roughness: 0.2, set: 'marble_01')
              when 'wood' then wood.call(c['top'])
              else finish(model, name, c['top'], roughness: 0.35, metallic: 1.0, label: 'steel')
              end
        frame = case d['frame_material']
                when 'glass' then top
                when 'wood' then wood.call(c['frame'])
                else trim || finish(model, name, c['frame'], roughness: 0.4, metallic: 1.0, label: 'steel')
                end
        styled = d['styling'] == 'decanters' ? { crystal: finish(model, name, [232, 236, 236], roughness: 0.02, alpha: 0.22, label: 'crystal glass'),
                                                 liquid: finish(model, name, [156, 84, 26], roughness: 0.05, alpha: 0.7, label: 'whisky glass') } : {}
        { top: top, frame: frame }.merge(styled)
      else raise ArgumentError, "no design for #{data['kind']}"
      end
    end

    # A design (choices and part colours) built at the confirmed size from Procedural::Furniture's named parts, as one
    # component standing on z = 0 and centred, like the mesh route's. Returns the definition.
    def self.build_design(model, data, size, name)
      raise ArgumentError, data['error'].to_s unless data['ok']

      d = data['design']
      w, dp, h = size
      model.start_operation('FurniMaker: build model', true)
      open_op = true
      mats = design_materials(model, data, name)
      g, facts = case data['kind']
                 when 'bench'
                   Procedural::Furniture.bench(model.entities, 0, 0, l: w, d: dp, h: h, arms: d['arms'], arm_position: d['arm_position'], base: d['base'],
                                                                     sides: d['sides'], accent: d['accent'] != 'none', arm_inset: d['arm_inset'], materials: mats)
                 else
                   Procedural::Furniture.occasional_table(model.entities, 0, 0, w: w, d: dp, h: h, style: d['style'], shape: d['shape'],
                                                                                glass: d['top'].to_s.end_with?('glass'), framed: d['frame_material'] != 'glass',
                                                                                styling: d['styling'] || 'none', materials: mats)
                 end
      inst = g.to_component
      defn = inst.definition
      defn.name = model.definitions.unique_name(name)
      defn.entities.transform_entities(Geom::Transformation.translation(Procedural.pt([-w / 2.0, -dp / 2.0, 0])), defn.entities.to_a)
      defn.set_attribute('architect_ai', 'furnimaker', JSON.generate('route' => 'design', 'kind' => data['kind'], 'design' => d, 'colours' => data['colours'], 'facts' => facts))
      inst.erase!
      model.commit_operation
      defn
    rescue StandardError
      model.abort_operation if open_op # never an operation this method did not open
      raise
    end

    # The owner's changes to a design (choices among its options, colours as #rrggbb, a new size), checked.
    def self.edited(design, a)
      raise ArgumentError, 'design changes: choices and colours by name' unless [a['design'], a['colours']].all? { |x| x.nil? || x.is_a?(Hash) }

      d = design['design'].dup
      (a['design'] || {}).each do |k, v|
        raise ArgumentError, "#{k}: #{v} is not one of its choices" unless design['options'].fetch(k, []).include?(v)

        d[k] = v
      end
      c = design['colours'].dup
      (a['colours'] || {}).each do |k, v|
        raise ArgumentError, "#{k}: a colour as #rrggbb" unless c.key?(k) && v.to_s =~ /\A#\h{6}\z/

        c[k] = v[1..].scan(/../).map { |x| x.to_i(16) }
      end
      size = a['size'] ? size_mm(keep_sides(a['size'], design['size'])) : design['size'] # the photo is not read again: it may have moved
      fits!(design['kind'], d, size)
      design.merge('design' => d, 'colours' => c, 'size' => size)
    end

    # A new size from the window: a side sent as nil (not changed) keeps its current mm, so a width edit never moves the depth by a rounding.
    def self.keep_sides(size, current)
      Array(size).each_with_index.map { |v, i| v.nil? || v.to_s.strip.empty? ? current[i] : v }
    end

    def self.mesh_size(defn)
      b = defn.bounds
      [b.width, b.height, b.depth].map(&:to_mm)
    end

    # The smallest piece each design builds (checked before reading the photo and before a rebuild).
    def self.fits!(kind, design, size)
      w, dp, h = size
      if kind == 'bench'
        lo = design['arms'] == 'none' ? 300 : 420
        raise ArgumentError, "a bench#{lo == 420 ? ' with arms' : ''}: 500 x 250 x #{lo} mm at least, 800 high at most" unless w >= 500 && dp >= 250 && h.between?(lo, 800)
      elsif w < 200 || dp < 200 || h < 250
        raise ArgumentError, 'a side table: 200 x 200 x 250 mm at least'
      end
    end

    # A mesh-route model to a new size: its definition stretched axis by axis about its centre on the floor, so every
    # placed copy changes with it. (A design is rebuilt at the new size instead: its parts keep their proportions.)
    def self.resize_mesh(model, defn, size)
      b = defn.bounds
      now = [b.width, b.height, b.depth].map(&:to_mm)
      raise ArgumentError, 'this model has no size to change' unless now.all?(&:positive?)

      model.start_operation('FurniMaker: change size', true)
      open_op = true
      t = Geom::Transformation.scaling(Geom::Point3d.new(b.center.x, b.center.y, b.min.z), *size.zip(now).map { |want, got| want / got })
      defn.entities.transform_entities(t, defn.entities.to_a)
      model.commit_operation
    rescue StandardError
      model.abort_operation if open_op
      raise
    end

    # The placed copies of an earlier build switched to its rebuild (the old definition then removed), so a change of size,
    # choice or colour shows where the piece already stands; one undo with the rebuild. Returns how many copies.
    def self.swap(model, old, new)
      copies = old.instances.to_a
      return 0 if copies.empty?

      model.start_operation('FurniMaker: update placed copies', true, false, true)
      open_op = true
      moved = copies.count do |i|
        i.definition = new
        true
      rescue StandardError # a locked or otherwise unchangeable copy keeps the old build
        false
      end
      editing = (model.active_path || []).any? { |e| e.respond_to?(:definition) && e.definition == old }
      model.definitions.remove(old) if old.instances.empty? && !editing
      model.commit_operation
      moved
    rescue StandardError
      model.abort_operation if open_op
      raise
    end

    def self.size_text(size) = size.map { |mm| Units.length(mm) }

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

    # FurniMaker with a picture already chosen (AI Studio's "Make a model" on a concept or render result)
    def self.show_photo(path)
      photo = { 'text' => File.basename(path), 'data' => { 'path' => path, 'url' => AIStudio.file_url(path) } }
      if @dialog&.visible?
        @dialog.bring_to_front
        @dialog.execute_script("FM.usePhoto(#{JSON.generate(photo)})")
      else
        @pending_photo = photo # the page asks for 'state' once it has loaded
        show
      end
    end

    def self.create
      d = UI::HtmlDialog.new(dialog_title: 'FurniMaker - ARCHITECT AI', preferences_key: 'ArchitectAI_FurniMaker', width: 560, height: 720,
                             min_width: 460, min_height: 560, resizable: true, style: UI::HtmlDialog::STYLE_DIALOG)
      d.set_file(File.join(__dir__, 'ui', 'furnimaker.html'))
      d.add_action_callback('fm') { |_ctx, json| handle(JSON.parse(json)) }
      d
    end

    def self.reply(id, ok, text, data = {})
      @busy = nil if @busy && @busy == id && (!ok || (data.is_a?(Hash) && data['done'] == true)) # the make's final answer
      @dialog&.execute_script("FM.reply(#{JSON.generate(id: id, ok: ok, text: text.to_s, data: data)})")
    end

    # How far a generated piece had to be stretched in width to the size asked (stats['scale'], mm per unit on each axis).
    # Past 5 % the heights inside it (a seat, arms) end up wrong, and the photo check cannot tell: it looks for the camera
    # that suits the piece best. '' below that. views: the photos it was made from.
    def self.stretch_words(scale, views = nil)
      return '' unless scale.is_a?(Array) && scale.size == 3 && scale.all? { |x| x.to_f.positive? }

      pct = (((scale[2].to_f / scale[0]) - 1) * 100).round # its own width against the width asked
      return '' if pct.abs < 5

      " It came out #{pct.abs} % too #{pct.negative? ? 'narrow' : 'wide'} for the size you gave and was stretched to it, so heights inside it, " \
        "such as a seat or arms, may be off. Check the size#{'; if it is right, a left and a right photo help most' unless (%w[left right] - Array(views)).empty?}."
    end

    def self.handle(msg)
      id, a = msg['id'], msg['args'] || {}
      case msg['action']
      when 'design_reader'
        DesignReader.show
        reply(id, true, 'Design Reader opened')
      when 'asset_kinds'
        reply(id, true, '', { 'kinds' => Models::KINDS, 'advice' => Models::ADVICE })
      when 'asset_source' # Chaos Cosmos (V-Ray's own window), FurniMesh, 3D Warehouse, Architextures, AmbientCG, identic.ai
        reply(id, true, "Opened #{Models.open_source(a['source'].to_s, a['kind'].to_s)}")
      when 'asset_add' # the selected component (a Cosmos or Warehouse model) into the library under its kind
        Actions::PUBLIC.fetch('models_add').call('from' => 'selection', 'kind' => a['kind'].to_s) { |ok, text, data = nil| reply(id, ok, text, data || {}) }
      when 'render_compare' # the current view (framed like the photo) rendered and measured against the photo, or the box drawn on it
        crop = a['crop'].is_a?(Array) && a['crop'].size == 4 ? a['crop'].map(&:to_f) : nil
        PhotoMatch.run(Sketchup.active_model, a['photo'], renderer: a['renderer'].to_s, crop: crop) { |ok, text, data| reply(id, ok, text, data) }
      when 'cutout' # the photo without its background, with the parts kept and added on the photo in this window
        reply(id, true, 'Removing the background…', { 'done' => false })
        Actions::PUBLIC.fetch('image_remove_background').call('image' => a['photo'].to_s, 'box' => a['crop'], 'include' => a['include'], 'add' => a['add'], 'erase' => a['erase']) do |ok, text, data = nil|
          png = data.is_a?(Hash) && data['png']
          url = png && "file:///#{URI::DEFAULT_PARSER.escape(png.tr('\\', '/'), %r{[^A-Za-z0-9\-._~/:]})}"
          reply(id, ok, text, { 'url' => url, 'png' => png, 'done' => true })
        end
      when 'state'
        reply(id, true, mesh_ready? ? 'Mesh route ready (local GPU)' : 'Mesh route not installed: parametric only',
              { 'kinds' => Models::KINDS, 'sizes' => SIZES.transform_values { |s| size_text(s) }, 'detail' => DETAIL.keys, 'mesh' => mesh_ready?,
                'design' => design_ready?, 'design_kinds' => DESIGN_KINDS, 'photo' => @pending_photo.tap { @pending_photo = nil },
                'last' => last_state, 'busy' => !@busy.nil? })
      when 'photo'
        path = UI.openpanel('Furniture photo', Models::DOWNLOADS.find { |d| Dir.exist?(d) }.to_s, 'Images|*.jpg;*.jpeg;*.png;*.webp;*.bmp||')
        url = path && "file:///#{URI::DEFAULT_PARSER.escape(path.tr('\\', '/'), %r{[^A-Za-z0-9\-._~/:]})}"
        path && path =~ PHOTO ? reply(id, true, File.basename(path), { 'path' => path, 'url' => url }) : reply(id, false, 'No photo chosen')
      when 'studio3d_pick'
        path = UI.openpanel('3D model for Studio 3D', Models::DOWNLOADS.find { |d| Dir.exist?(d) }.to_s, '3D models|*.glb;*.gltf;*.fbx;*.obj;*.stl;*.ply||')
        path && path =~ Studio3D::INPUTS ? reply(id, true, File.basename(path), { 'path' => path }) : reply(id, false, 'No 3D file chosen')
      when 'studio3d' # the last model (or a 3D file) taken further in Blender: files out, the SketchUp model untouched
        return reply(id, false, 'Studio 3D is already working: wait for it') if @s3d_busy

        model = Sketchup.active_model
        if a['source'] == 'last'
          return reply(id, false, 'Make a model first, or choose a 3D file') unless @last&.valid? && @last.model.equal?(model)

          dir = File.join(Dir.tmpdir, "architect_ai_s3d_#{Time.now.to_i}")
          FileUtils.mkdir_p(dir)
          src = Studio3D.export_component(model, @last, dir)
          size = @last_route == 'design' && @design ? @design['size'] : mesh_size(@last)
          a = a.merge('name' => a['name'] || @last.name)
        else
          src, size = a['path'].to_s, nil
        end
        a = a.merge('drop_ground' => false) if a['source'] == 'last' && @last_route != 'mesh' # built from parts: no generator plate
        @s3d_busy = true
        begin
          start_s3d(id, src, a, size)
        rescue StandardError
          @s3d_busy = false # a refused option or a missing Blender must not leave it "already working"
          raise
        end
        reply(id, true, 'Studio 3D: working in Blender…', { 'done' => false })
      when 'match_check' # the model made last against its photo: outline and colour, every difference in words
        return reply(id, false, 'Make a model first') unless @last&.valid? && @last.model.equal?(Sketchup.active_model) && @last_photo
        return reply(id, false, 'A check is already running') if @fit_busy

        # a generated mesh is checked as the generator wrote it, against the cut-out it was made from; a model built from
        # parts is written out from its placed copy
        glb = @last_job && Dir[File.join(@last_job, '**', '*.glb')].max_by { |f| File.basename(f) == 'piece_fit.glb' ? 1 : 0 } # the fitted one
        cut = glb && %w[in.png mask.png].map { |n| File.join(@last_job, 'trellis', n) }
        crop = a['crop'].is_a?(Array) && a['crop'].size == 4 ? a['crop'].map(&:to_f) : nil
        src, photo, mask, crop = if glb && cut.all? { |f| File.file?(f) } then [glb, cut[0], cut[1], nil]
                                 elsif glb then [glb, @last_photo, nil, crop]
                                 else
                                   dir = File.join(Dir.tmpdir, "architect_ai_fit_#{Time.now.to_i}")
                                   FileUtils.mkdir_p(dir)
                                   [Studio3D.export_component(Sketchup.active_model, @last, dir), @last_photo, nil, crop]
                                 end
        @fit_busy = true
        begin
          Studio3D.start_match(src, photo, mask: mask, crop: crop, drop_ground: @last_route == 'mesh') do |rep, _job|
            @fit_busy = false
            ok, text, data = Studio3D.match_summary(rep)
            reply(id, ok, text, data.merge('done' => true))
          end
        rescue StandardError
          @fit_busy = false
          raise
        end
        reply(id, true, 'Checking the model against its photo…', { 'done' => false })
      when 'studio3d_folder'
        dir = a['folder'].to_s
        return reply(id, false, 'No Studio 3D folder yet') unless File.directory?(dir) && File.expand_path(dir).start_with?(File.expand_path(File.join(HOME, 'jobs')))

        UI.openURL("file:///#{dir.tr('\\', '/')}")
        reply(id, true, 'Folder opened')
      when 'product_link' # a shop's product page: its picture, kind and sizes (read off the UI thread)
        return reply(id, false, 'Already reading a product page') if @link_thread&.alive?

        url = a['url'].to_s
        @link_thread = Thread.new { ProductLink.fetch_all(url) rescue $! } # rubocop:disable Style/RescueModifier
        started = Time.now
        timer = UI.start_timer(0.3, true) do
          # join with a short wait, not alive?: SketchUp's Ruby runs other threads only while the main one waits in Ruby
          next if @link_thread.join(0.05).nil? && Time.now - started < 90

          UI.stop_timer(timer)
          if @link_thread.alive?
            @link_thread.kill
            next reply(id, false, 'Product link: the site did not answer within 90 s', { 'done' => true })
          end
          res = @link_thread.value
          next reply(id, false, "Product link: #{res.message}", { 'done' => true }) if res.is_a?(Exception)

          facts, path = res
          missing = [facts['kind'] ? nil : 'the kind', facts['size'] ? nil : 'the sizes'].compact
          reply(id, true, "#{facts['name'] || 'Product'}: picture saved#{facts['kind'] ? ", kind: #{facts['kind'].tr('_', ' ')}" : ''}"                           "#{facts['size'] ? ", #{size_text(facts['size']).join(' x ')} (W x D x H)" : ''}"                           "#{missing.empty? ? '' : ". Not on the page: #{missing.join(' and ')} - check them"}",
                { 'done' => true, 'path' => path, 'url' => AIStudio.file_url(path), 'name' => facts['name'], 'kind' => facts['kind'],
                  'size' => facts['size'] && size_text(facts['size']), 'source' => url })
        end
        reply(id, true, 'Reading the product page…', { 'done' => false })
      when 'make'
        @busy = nil if @busy && Time.now - @busy_at > 3300 # a job that never answered (the longest limit, 20 + 3 x 10 minutes, has passed)
        return reply(id, false, 'Already making a model: wait for it to finish', { 'done' => true }) if @busy

        @busy, @busy_at = id, Time.now # one GPU job at a time; cleared by that make's final reply
        make(id, a)
      when 'rebuild', 'resize'
        return reply(id, false, 'A model is being made: wait for it to finish', { 'done' => true }) if @busy

        msg['action'] == 'rebuild' ? rebuild(id, a) : resize(id, a)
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

    # The model made last, as the window shows it after a reopen (nil once it is gone or another model is open).
    def self.last_state
      return nil unless @last&.valid? && @last.model.equal?(Sketchup.active_model)

      out = { 'route' => @last_route, 'done' => true, 'kind' => @last_kind, 'photo' => @last_photo, 'url' => @last_photo && AIStudio.file_url(@last_photo) }
      return out.merge('size_text' => size_text(mesh_size(@last))) unless @last_route == 'design' && @design

      out.merge('size_text' => size_text(@design['size']), 'design' => @design['design'], 'options' => @design['options'], 'notes' => @design['notes'],
                'colours' => @design['colours'].transform_values { |rgb| format('#%02x%02x%02x', *rgb) })
    end

    # What the mesh route's fit to the photo did, in words (stats['fit'] from furnimaker_mesh.py); '' when there is none.
    def self.fit_words(fit)
      return '' unless fit.is_a?(Hash)
      return " Not fitted to the photo: #{fit['why']}." unless fit['done']

      did = []
      did << "the generator's ground plate removed" if fit['ground_removed'].to_i.positive?
      did << "#{fit['parts_not_in_photo_removed']} part(s) the photo does not show removed" if fit['parts_not_in_photo_removed'].to_i.positive?
      did << 'colours corrected to the photo' if fit['colour_gain']
      m = fit['match'] || {}
      sides = (fit['sides'] || {}).map { |k, v| "; #{k} photo: #{v['verdict']}#{v['outline_percent'] ? " (#{v['outline_percent']} %)" : ''}" }.join
      " Fitted to the photo#{did.empty? ? '' : ": #{did.join(', ')}"}. Photo check: #{m['verdict']} (outline #{m['outline_percent']} %)#{sides}."
    end

    def self.start_s3d(id, src, a, size)
      Studio3D.start(src, a, size) do |rep, job|
        @s3d_busy = false
        next reply(id, false, "Studio 3D: #{rep['error'] || 'failed'} (folder: #{job})", { 'done' => true }) unless rep['ok']

        s = Studio3D.summary(rep)
        reply(id, true, "Studio 3D: #{s['text']}. #{s['files'].size} file(s) in #{job}", s.merge('done' => true, 'folder' => job))
      end
    end

    def self.rebuild(id, a)
      return reply(id, false, 'Make a model from a design first') unless @design

      make_design(id, Sketchup.active_model, edited(@design, a), update: true)
    end

    # the last model made, to a new width, depth and height
    def self.resize(id, a)
      model = Sketchup.active_model
      return reply(id, false, 'Make a model first') unless @last&.valid? && @last.model.equal?(model)

      size = size_mm(keep_sides(a['size'], @last_route == 'design' ? @design['size'] : mesh_size(@last)))
      if @last_route == 'design' # rebuilt at the new size: arms, legs and rolls re-proportioned, never stretched
        make_design(id, model, edited(@design, 'size' => size), update: true, controls: false)
      else
        resize_mesh(model, @last, size)
        reply(id, true, "Changed its size to #{size_text(size).join(' x ')}: every placed copy changed with it.",
              { 'route' => @last_route, 'done' => true, 'size_text' => size_text(size) })
      end
    end

    def self.make(id, a)
      kind = a['kind'].to_s
      raise ArgumentError, "unknown kind #{kind}" unless Models::KINDS.include?(kind)

      photo, size = checked(a['photo'], a['size'])
      route = route_for(kind, a['route'].to_s)
      views = a['views'].is_a?(Hash) ? a['views'] : {}
      # said here, where the route is known: "Automatic" picks design or parametric for some kinds
      reply(id, true, 'The other-side photos are used by the mesh route only: this route reads the front photo.', { 'done' => false }) if !views.empty? && route != 'mesh'
      if route == 'design'
        fits!(kind, { 'arms' => 'none' }, size) # the general minimum; arms, once read, need 420 high (the build says so)
        model = Sketchup.active_model
        start_design(photo, kind, a['crop']) do |res, job|
          next reply(id, false, "Design: #{res['error']} (log: #{job})", { 'done' => true }) unless res['ok']
          next reply(id, false, 'The model changed while it was working: make it again in this one', { 'done' => true }) unless Sketchup.active_model.equal?(model)

          make_design(id, model, res.merge('size' => size, 'photo' => photo))
        end
        return reply(id, true, 'Reading the photo: its style with the local vision model, its colours from the pixels (about 10 s)…', { 'route' => 'design', 'done' => false })
      end
      if route == 'parametric'
        reply(id, true, 'Reading the photo with the local vision model, then building the parts…', { 'route' => 'parametric', 'done' => false })
        dims = { 'width' => size[0], 'depth' => size[1], 'height' => size[2] }
        return Actions::PUBLIC['ai_furniture_photo'].call('image_path' => photo, 'dims' => dims, 'save' => a['save'] == true) do |ok, text, data|
          reply(id, ok, "Parametric: #{text}", (data || {}).merge('route' => 'parametric', 'done' => true))
        end
      end
      model = Sketchup.active_model
      start_mesh(photo, size, DETAIL.fetch(a['detail'].to_s, DETAIL['standard']), a['crop'], a['occluders'], a['views']) do |res, job|
        next reply(id, false, "Mesh: #{res['error']} (log: #{job})", { 'done' => true }) unless res['ok']
        next reply(id, false, 'The model changed while it was working: make it again in this one', { 'done' => true }) unless Sketchup.active_model.equal?(model)

        begin
          name = "FurniMaker #{kind.tr('_', ' ')} #{File.basename(photo, '.*')}"
          @last = build(model, res, name)
          @last_route, @last_kind, @last_photo, @last_job = 'mesh', kind, photo, job
          place(model, @last)
        rescue StandardError => e
          next reply(id, false, "Building it in SketchUp failed: #{e.class}: #{e.message}", { 'done' => true })
        end
        s = res['stats']
        lost = Array(s['ignored_views'])
        why = s['trellis_why'].to_s
        lost = if !lost.empty? then " The #{lost.join(', ')} photo#{lost.size > 1 ? 's were' : ' was'} not used: TRELLIS.2 did not #{why.empty? ? 'run' : 'finish'}, so this model is from the front photo alone."
               elsif !why.empty? then ' TRELLIS.2 did not finish, so this is the simpler model in flat colours.'
               else ''
               end
        lost += " #{why}" unless why.empty?
        reply(id, true, "Made a #{kind.tr('_', ' ')}: #{s['faces']} faces, #{res['texture'] ? 'textured (TRELLIS.2)' : "#{res['mats'].size} colours"}, #{size_text(size).join(' x ')}, " \
                        "#{s['seconds']} s on the #{s['device'] == 'cuda' ? 'GPU' : 'CPU'}.#{fit_words(s['fit'])}#{lost}#{stretch_words(s['scale'], s['views']) if s['backend'] == 'trellis2'}#{sheen_note(model, res)} Click to place it; change its size below, then save it to the library.",
              { 'route' => 'mesh', 'done' => true, 'stats' => s, 'size_text' => size_text(size) })
      end
      mins = views.empty? ? '6 to 7' : "#{7 + 3 * views.size} to #{9 + 4 * views.size}"
      wait = trellis_ready? ? "TRELLIS.2 is making a textured model on the GPU from #{views.empty? ? 'the photo' : "#{views.size + 1} photos"}: this takes about #{mins} minutes. SketchUp stays usable, and the model appears here when it is done…" :
                              'Working on the GPU: background off, shape from the photo, then a light SketchUp model (about a minute)…'
      reply(id, true, wait, { 'route' => 'mesh', 'done' => false })
    end

    # Build the current design and hand it to the place tool; a rebuild (update: the owner's new choices, colours or size)
    # replaces the copies already placed instead.
    def self.make_design(id, model, d, update: false, controls: true)
      old = @last if update && @last_route == 'design' && @last&.valid?
      defn = build_design(model, d, d['size'], "FurniMaker #{d['kind'].tr('_', ' ')} #{File.basename(d['photo'], '.*')}")
      moved = old ? swap(model, old, defn) : 0
      @last, @last_route, @last_kind, @last_photo, @last_job = defn, 'design', d['kind'], d['photo'], nil
      @design = d # kept only once it builds: a failed rebuild leaves the last good design
      place(model, defn) if moved.zero?
      read = d['design'].map { |k, v| "#{k.tr('_', ' ')} #{v.tr('_', ' ')}" }.join(', ')
      where = moved.positive? ? "The #{moved == 1 ? 'placed copy is' : "#{moved} placed copies are"} updated" : 'Click to place it'
      extra = d['design']['styling'] == 'decanters' ? ' The decanters stand on the top, above its height (group "Styling": hide or delete it in one click).' : ''
      out = { 'route' => 'design', 'done' => true, 'size_text' => size_text(d['size']) }
      if controls # a size change leaves the choice and colour controls as the owner has them
        out.merge!('design' => d['design'], 'options' => d['options'], 'notes' => d['notes'],
                   'colours' => d['colours'].transform_values { |rgb| format('#%02x%02x%02x', *rgb) })
      end
      reply(id, true, "Made a #{d['kind'].tr('_', ' ')} from its design (#{read}), #{size_text(d['size']).join(' x ')}. #{where}; " \
                      "change its size, any choice or colour below and rebuild, then save it to the library.#{extra}", out)
    rescue StandardError => e
      reply(id, false, "Building it in SketchUp failed: #{e.class}: #{e.message}", { 'done' => true })
    end
  end
end
