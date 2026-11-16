require 'json'
require 'fileutils'

module ArchitectAI
  # AI Render this view: the current SketchUp camera becomes a photoreal interior picture. SketchUp writes the inputs for that camera
  # (textured view with shadows, a line-only view, a true depth view from fog, a flat-colour material view, the scene facts) and puts
  # every option it changed back; tools/ai_models/ai_render.py (SDXL photoreal checkpoint + ControlNet, geometry gate, 4K) runs in a
  # window-less process. Results: <project folder or Documents>/ArchitectAI Renders/<date>/ai_view_<time>/ (never overwritten, JSON sidecar).
  module AIViewRender
    PRESETS = %w[morning golden evening moody bright none].freeze # Morning sun shaft, Golden hour, Evening warm lamps, Moody luxury night, Bright airy day
    ALIASES = { 'night' => 'evening', 'overcast' => 'bright' }.freeze
    ASPECTS = %w[view 16:9 4:5 3:4 9:16].freeze
    SUN_TIME = { 'morning' => [9, 15], 'golden' => [17, 30] }.freeze # hour, minute; others keep the model time
    CAPTURE_LONG = 2048 # px, long side of the captured buffers (portrait crops come out of it)
    MAT_WORDS = [[/walnut/i, 'dark walnut wood'], [/teak|rosewood|mahogany/i, 'rich teak wood'], [/oak/i, 'natural oak wood'],
                 [/veneer|wood|timber|plywood|laminate|parquet|deck/i, 'wood'], [/marble/i, 'polished marble'],
                 [/granite/i, 'granite stone'], [/quartz|stone|travertine|terrazzo/i, 'stone'], [/porcelain|ceramic|tile/i, 'ceramic tiles'],
                 [/velvet/i, 'velvet fabric'], [/linen|cotton|fabric|cloth|upholster|cushion|curtain/i, 'linen fabric'],
                 [/leather/i, 'leather'], [/brass|gold|bronze/i, 'brushed brass'], [/chrome|steel|metal|alumin/i, 'metal'],
                 [/glass|mirror/i, 'glass'], [/concrete|microcement|cement|rcc/i, 'microcement'], [/plaster|paint|wall/i, 'painted plaster'],
                 [/rug|carpet/i, 'woven rug']].freeze
    LIGHT_RX = /lamp|light|pendant|chandelier|sconce|spot|led|bulb/i

    def self.model = Sketchup.active_model
    def self.jobs = (@jobs ||= {})
    def self.queue = (@queue ||= [])

    def self.models_root = ENV['ARCHITECT_AI_MODELS'] || 'A:/SKETCHUP/ArchitectAI Models/ai_models'

    def self.python
      %w[pythonw.exe python.exe].map { |n| File.join(models_root, '.venv', 'Scripts', n) }.find { |p| File.file?(p) }
    end

    def self.script
      cands = [ENV['ARCHITECT_AI_TOOLS'], File.join(__dir__, '..', '..', 'tools', 'ai_models')]
      begin
        cfg = JSON.parse(File.read(File.join(ENV['LOCALAPPDATA'].to_s, 'ArchitectAI', 'config.json')))
        cands << File.join(File.dirname(cfg['engine_dir'].to_s), 'tools', 'ai_models') if cfg['engine_dir']
      rescue StandardError
        nil
      end
      dir = cands.compact.find { |c| File.file?(File.join(c, 'ai_render.py')) }
      dir && File.expand_path(File.join(dir, 'ai_render.py'))
    end

    def self.out_root(folder = nil)
      base = folder || (model.path.to_s.empty? ? File.join(ENV['USERPROFILE'] || Dir.home, 'Documents') : File.dirname(model.path))
      File.join(base, 'ArchitectAI Renders', Time.now.strftime('%Y-%m-%d'))
    end

    # ---------- capture ----------
    # Temporarily sets rendering / shadow options, writes one image, and always puts every changed option back.
    def self.with_options(ro_set, si_set = {})
      ro = model.rendering_options
      si = model.shadow_info
      old_ro = ro_set.keys.to_h { |k| [k, ro[k]] }
      old_si = si_set.keys.to_h { |k| [k, si[k]] }
      ro_set.each { |k, v| ro[k] = v rescue nil }
      si_set.each { |k, v| si[k] = v rescue nil }
      yield
    ensure
      old_ro&.each { |k, v| ro[k] = v rescue nil }
      old_si&.each { |k, v| si[k] = v rescue nil }
    end

    def self.size_for(view)
      w, h = view.vpwidth.to_f, view.vpheight.to_f
      w >= h ? [CAPTURE_LONG, (CAPTURE_LONG * h / w).round] : [(CAPTURE_LONG * w / h).round, CAPTURE_LONG]
    end

    def self.write(view, path, w, h, aa = true)
      view.write_image(filename: path, width: w, height: h, antialias: aa, transparent: false) && File.size?(path) or
        raise "SketchUp could not write #{File.basename(path)}"
      path
    end

    # Coarse ray grid: hit points, materials per surface, the nearest / farthest distance (for the fog depth range).
    def self.survey(view, nx = 32, ny = 18)
      eye = view.camera.eye
      hits = []
      ny.times do |j|
        nx.times do |i|
          x = view.vpwidth * (i + 0.5) / nx
          y = view.vpheight * (j + 0.5) / ny
          hit = model.raytest(view.pickray(x, y), true)
          hits << [hit, eye.distance(hit[0])] if hit
        end
      end
      hits
    end

    def self.material_of(path)
      face = path.last
      m = face.respond_to?(:material) && face.material
      m ||= path.reverse.find { |e| e.respond_to?(:material) && e.material }&.material
      m
    end

    def self.surface_of(path, point, eye)
      face = path.last
      return 'surfaces' unless face.is_a?(Sketchup::Face)

      tr = path[0..-2].select { |e| e.respond_to?(:transformation) }.inject(Geom::Transformation.new) { |t, e| t * e.transformation }
      n = face.normal.transform(tr)
      n.normalize! if n.valid?
      furn = path[0..-2].any? { |e| e.is_a?(Sketchup::ComponentInstance) }
      return 'furniture' if furn
      return(point.z < eye.z ? 'floor' : 'ceiling') if n.z.abs > 0.8

      'walls'
    end

    def self.words_for(name)
      MAT_WORDS.find { |rx, _| name =~ rx }&.last
    end

    # Scene facts for the prompt: room type (the room group under the camera), style, the materials in view (share by surface),
    # lamps in view (screen points for the night glow), time of day.
    def self.facts(view, hits, args)
      eye = view.camera.eye
      mats = Hash.new(0)
      names = {}
      hits.each do |(pt, path), _d|
        m = material_of(path)
        next unless m

        key = [words_for(m.display_name) || m.display_name.tr('_', ' ').downcase[0, 30], surface_of(path, pt, eye)]
        mats[key] += 1
        names[key] ||= m.display_name
      end
      total = [hits.size, 1].max
      materials = mats.sort_by { |_, n| -n }.first(6).map do |(words, surf), n|
        { 'words' => words, 'surface' => surf, 'name' => names[[words, surf]], 'share' => (n.to_f / total).round(3) }
      end
      lights = []
      model.active_entities.grep(Sketchup::ComponentInstance).each { |ci| collect_lights(ci, Geom::Transformation.new, view, lights) }
      down = model.raytest([eye, Geom::Vector3d.new(0, 0, -1)], true)
      room = args['room_type'] || (down && down[1].map { |e| e.get_attribute(DICT, 'type') rescue nil }.compact.find { |t| t != 'room' })
      room ||= (down && down[1].map { |e| e.get_attribute(DICT, 'room_type') rescue nil }.compact.first)
      dir = view.camera.direction
      med = hits.map(&:last).sort[hits.size / 2].to_mm
      kind = dir.z < -0.85 ? 'top' : (med < 1300 ? 'closeup' : 'eye')
      { 'view_kind' => kind, 'room_type' => room || 'interior', 'style' => args['style'] || model.get_attribute(DICT, 'style') || 'modern',
        'materials' => materials, 'lights' => lights.first(12), 'preset' => args['preset'],
        'time' => model.shadow_info['ShadowTime'].to_s, 'hits' => hits.size }
    end

    def self.collect_lights(ci, tr, view, out, depth = 0)
      return if depth > 3 || out.size > 24 || !ci.visible?

      t = tr * ci.transformation
      if ci.definition.name =~ LIGHT_RX || ci.name.to_s =~ LIGHT_RX
        c = ci.definition.bounds.center.transform(t)
        if view.camera.direction % (c - view.camera.eye) > 0
          s = view.screen_coords(c)
          x, y = s.x / view.vpwidth, s.y / view.vpheight
          out << { 'x' => x.round(3), 'y' => y.round(3), 'name' => ci.definition.name[0, 40] } if x.between?(0, 1) && y.between?(0, 1)
        end
        return
      end
      ci.definition.entities.grep(Sketchup::ComponentInstance).each { |c| collect_lights(c, t, view, out, depth + 1) }
    end

    # All inputs for the current camera into dir. Returns { 'view','lines','depth','seg','facts', 'size' }.
    def self.capture(dir, args = {})
      FileUtils.mkdir_p(dir)
      view = model.active_view
      w, h = size_for(view)
      preset = args['preset'] || 'morning'
      hits = survey(view)
      raise 'the camera sees nothing: point the view at the room' if hits.empty?

      d = hits.map(&:last)
      near, far = d.min * 0.9, d.max * 1.05
      out = { 'size' => [w, h] }
      plain = { 'DrawSilhouettes' => false, 'DrawDepthQue' => false, 'ExtendLines' => false, 'DrawLineEnds' => false,
                'DisplayInstanceAxes' => false, 'HideConstructionGeometry' => true, 'DisplayWatermarks' => false,
                'DisplaySectionPlanes' => false, 'DisplayText' => false, 'DisplayDims' => false, 'DisplayFog' => false,
                'ModelTransparency' => false }
      sun = SUN_TIME[preset]
      si = { 'DisplayShadows' => true, 'UseSunForAllShading' => true, 'Light' => 85, 'Dark' => 45 }
      if sun
        t = model.shadow_info['ShadowTime']
        si['ShadowTime'] = Time.utc(t.year, t.month, t.day, sun[0], sun[1])
      end
      %w[evening moody bright].include?(preset) && si.merge!('DisplayShadows' => false, 'Light' => 60, 'Dark' => 60)
      with_options(plain.merge('RenderMode' => 2, 'Texture' => true, 'EdgeDisplayMode' => 0), si) do
        out['view'] = write(view, File.join(dir, 'view.png'), w, h)
      end
      with_options(plain.merge('RenderMode' => 1, 'EdgeDisplayMode' => 1, 'EdgeColorMode' => 0,
                               'ForegroundColor' => Sketchup::Color.new(0, 0, 0), 'BackgroundColor' => Sketchup::Color.new(255, 255, 255),
                               'DrawHorizon' => false, 'DrawGround' => false), 'DisplayShadows' => false) do
        out['lines'] = write(view, File.join(dir, 'lines.png'), w, h)
      end
      # true depth: every face one flat colour, black fog from the nearest to the farthest hit (near = bright, as Depth Anything)
      white = Sketchup::Color.new(255, 255, 255)
      with_options(plain.merge('RenderMode' => 5, 'EdgeDisplayMode' => 0, 'FaceFrontColor' => white,
                               'FaceBackColor' => white, 'DisplayFog' => true, 'FogUseBkColor' => false,
                               'FogColor' => Sketchup::Color.new(0, 0, 0), 'FogStartDist' => near, 'FogEndDist' => far,
                               'BackgroundColor' => Sketchup::Color.new(0, 0, 0), 'DrawHorizon' => false, 'DrawGround' => false),
                   'DisplayShadows' => false, 'UseSunForAllShading' => true, 'Light' => 0, 'Dark' => 100) do
        out['depth'] = write(view, File.join(dir, 'depth.png'), w, h, false)
      end
      # material regions: shaded colours without textures, flat light, no anti-aliasing (one colour per material)
      with_options(plain.merge('RenderMode' => 2, 'Texture' => false, 'EdgeDisplayMode' => 0,
                               'DrawHorizon' => false, 'DrawGround' => false), 'DisplayShadows' => false,
                   'UseSunForAllShading' => true, 'Light' => 0, 'Dark' => 100) do
        out['seg'] = write(view, File.join(dir, 'seg.png'), w, h, false)
      end
      f = facts(view, hits, args.merge('preset' => preset))
      f['depth_range_mm'] = [near.to_mm.round, far.to_mm.round]
      out['facts'] = File.join(dir, 'facts.json')
      File.write(out['facts'], JSON.pretty_generate(f))
      out['facts_data'] = f
      out
    end

    # ---------- GPU guard ----------
    def self.gpu_state
      q = HiddenSpawn.capture('nvidia-smi', '--query-gpu=utilization.gpu,memory.used,memory.total', '--format=csv,noheader,nounits',
                              timeout: 10, merge_err: false).first.to_s.split(',').map(&:to_i) # window-less (a backtick opens a console)
      lock = File.join(ENV['LOCALAPPDATA'].to_s, 'ArchitectAI', 'gpu.lock')
      locked = File.file?(lock) && Time.now - File.mtime(lock) < 1800
      if locked # the owner process may be gone after a crash
        pid = File.read(lock).to_i
        locked = HiddenSpawn.capture('tasklist', '/FI', "PID eq #{pid}", '/NH', timeout: 10, merge_err: false).first.to_s.include?(pid.to_s) if pid.positive?
      end
      busy_jobs = jobs.values.count { |j| j['status'] == 'running' }
      { 'util_pct' => q[0], 'mem_used_mb' => q[1], 'mem_total_mb' => q[2], 'lock' => locked,
        'busy' => (q[0].to_i >= 30) || locked || busy_jobs.positive? }
    rescue StandardError
      { 'busy' => false }
    end

    # ---------- actions ----------
    def self.ai_view_render_start(args, &done)
      args = (args || {}).transform_keys(&:to_s)
      preset = ALIASES.fetch(args['preset'].to_s, (args['preset'] || 'morning').to_s)
      return done.call(false, "Unknown preset #{preset}: #{PRESETS.join(', ')}") unless PRESETS.include?(preset)

      aspect = (args['aspect'] || 'view').to_s
      return done.call(false, "Unknown aspect #{aspect}: #{ASPECTS.join(', ')}") unless ASPECTS.include?(aspect)

      init = (args['init'] || 'view').to_s
      cycles = args['cycles_path'].to_s
      return done.call(false, 'init cycles needs cycles_path: a Cycles render of this view') if init == 'cycles' && !File.file?(cycles)

      py = python
      sc = script
      return done.call(false, "The local AI models are not installed (#{models_root})") unless py
      return done.call(false, 'ai_render.py was not found (tools/ai_models)') unless sc

      strength = args['strength'] ? args['strength'].to_f : (init == 'cycles' ? 0.4 : 0.6)
      return done.call(false, 'strength must be 0.1 to 0.85') unless strength.between?(0.1, 0.85)

      id = "aiv#{Time.now.strftime('%H%M%S')}#{rand(100..999)}"
      dir = File.join(out_root(args['folder']), "ai_view_#{Time.now.strftime('%H%M%S')}")
      dir += "_#{rand(1000)}" while File.exist?(dir)
      inputs = capture(File.join(dir, 'inputs'), args.merge('preset' => preset))
      job = { 'preset' => preset, 'strength' => strength, 'preserve' => (args['preserve'] || 0.6).to_f.clamp(0.0, 1.0),
              'variations' => (args['variations'] || 3).to_i.clamp(1, 6), 'aspect' => aspect,
              'final' => %w[4k 2k none].include?(args['size'].to_s) ? args['size'].to_s : '4k',
              'seed' => (args['seed'] || rand(1..99_999)).to_i, 'in' => inputs['view'], 'lines' => inputs['lines'],
              'depth' => inputs['depth'], 'seg' => inputs['seg'], 'facts' => inputs['facts'], 'out_dir' => dir, 'name' => 'ai_view',
              'status' => File.join(dir, 'status.json'), 'engine' => %w[local cloud auto].include?(args['engine'].to_s) ? args['engine'].to_s : 'local',
              'consent' => args['consent'] == true, 'ai_dir' => File.join(__dir__, 'ai') }
      job['init'] = cycles if init == 'cycles'
      job['checkpoint'] = args['checkpoint'] if args['checkpoint']
      job['style_ref'] = args['style_ref'].to_s if args['style_ref'] # 'auto' = the owner reference for the mood, or an image path
      job['style_scale'] = args['style_scale'].to_f.clamp(0.0, 1.0) if args['style_scale']
      File.write(File.join(dir, 'job.json'), JSON.pretty_generate(job))
      j = { 'id' => id, 'status' => 'queued', 'dir' => dir, 'inputs' => inputs.reject { |k, _| k == 'facts_data' },
            'facts' => inputs['facts_data'], 'job' => File.join(dir, 'job.json'), 'started' => Time.now.to_f, '_py' => py, '_sc' => sc }
      jobs[id] = j
      gpu = gpu_state
      if gpu['busy']
        j['message'] = "Queued: the graphics card is busy (#{gpu['lock'] ? 'another AI model' : "#{gpu['util_pct']} % in use"}); it starts by itself when it is free"
        queue << id
        pump_later
      else
        launch(j)
      end
      done.call(true, j['message'] || 'AI render started', public_job(j))
    end

    def self.pump_later
      return if @pump

      @pump = UI.start_timer(20, true) do
        queue.reject! { |qid| !jobs[qid] || jobs[qid]['status'] != 'queued' }
        if queue.empty?
          UI.stop_timer(@pump)
          @pump = nil
        elsif !gpu_state['busy']
          launch(jobs[queue.shift])
        end
      end
    end

    def self.launch(j)
      log = File.join(j['dir'], 'log.txt')
      j['_pid'] = HiddenSpawn.spawn(j['_py'], j['_sc'], '--job', j['job'], out: log, err: %i[child out])
      j['_waiter'] = HiddenSpawn.detach(j['_pid'])
      j['status'] = 'running'
      j['message'] = 'Starting the AI models'
      j['launched'] = Time.now.to_f
    rescue StandardError => e
      j['status'] = 'failed'
      j['error'] = "#{e.class}: #{e.message}"
    end

    def self.public_job(j) = j.reject { |k, _| k.start_with?('_') }

    def self.refresh(j)
      return j unless j['status'] == 'running'

      st = (JSON.parse(File.read(File.join(j['dir'], 'status.json'))) rescue nil)
      if st
        j['stage'] = st['stage']
        j['progress'] = st['progress']
        j['message'] = st['message']
        j['variations_done'] = st['done'] if st['done']
      end
      if st && %w[done failed].include?(st['stage']) && st['result']
        r = st['result']
        j['result'] = r
        j['status'] = r['ok'] ? (r['all_rejected'] ? 'rejected' : 'done') : 'failed'
        j['error'] = r['error'] unless r['ok']
        j['seconds'] = (Time.now.to_f - j['launched'].to_f).round
      elsif j['_waiter'] && !j['_waiter'].alive?
        tail = (File.read(File.join(j['dir'], 'log.txt'))[-600..] rescue '').to_s
        line = tail.lines.reverse.find { |l| l.start_with?('{') }
        r = (JSON.parse(line) rescue nil) if line
        j['status'] = 'failed'
        j['error'] = r && r['error'] == 'gpu_busy' ? 'The graphics card became busy; start again when it is free' : (r && r['error']) || "the AI process stopped: #{tail[-300..] || tail}"
      end
      j
    end

    def self.ai_view_render_status(args, &done)
      j = jobs[(args || {})['id'].to_s]
      return done.call(false, 'No AI render with that id') unless j

      refresh(j)
      done.call(true, j['message'] || j['status'], public_job(j))
    end

    def self.ai_view_render_cancel(args, &done)
      j = jobs[(args || {})['id'].to_s]
      return done.call(false, 'No AI render with that id') unless j
      return done.call(false, "That AI render already #{j['status']}") unless %w[queued running].include?(j['status'])

      if j['_pid']
        HiddenSpawn.kill(j['_pid'], tree: true)
        lock = File.join(ENV['LOCALAPPDATA'].to_s, 'ArchitectAI', 'gpu.lock')
        File.delete(lock) if File.file?(lock) && File.read(lock).strip == j['_pid'].to_s
      end
      queue.delete(j['id'])
      j['status'] = 'cancelled'
      j['message'] = 'Cancelled'
      done.call(true, 'Cancelled', public_job(j))
    end
  end

  module Actions
    def self.ai_view_render_start(args, &done) = guard(done) { AIViewRender.ai_view_render_start(args, &done) }
    def self.ai_view_render_status(args, &done) = guard(done) { AIViewRender.ai_view_render_status(args, &done) }
    def self.ai_view_render_cancel(args, &done) = guard(done) { AIViewRender.ai_view_render_cancel(args, &done) }
  end
end
