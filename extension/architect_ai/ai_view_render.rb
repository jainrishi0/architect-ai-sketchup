require 'json'
require 'fileutils'
require 'tmpdir'
require 'securerandom'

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
    # AI jobs (render, concept, video), shared by AI Render and AI Studio. Saved to ai_jobs.json at every change, so a
    # reopened window or a restarted SketchUp still follows jobs that run on, and starts the ones still waiting.
    JOBS_FILE = File.join(ENV['LOCALAPPDATA'] || Dir.tmpdir, 'ArchitectAI', 'ai_jobs.json').freeze
    def self.jobs = (@jobs ||= restore)
    def self.queue = (@queue ||= [])

    TOOL_SCRIPTS = { 'concept' => 'concept.py', 'video' => 'still_video.py', 'board' => 'board.py' }.freeze # other kinds: ai_render.py
    CPU_KINDS = %w[board].freeze # jobs that never use the graphics card: they neither wait for it nor hold it

    def self.restore
      @queue ||= []
      saved = (JSON.parse(File.read(JOBS_FILE)) rescue {})
      saved = {} unless saved.is_a?(Hash)
      fresh = saved.select { |_, j| j.is_a?(Hash) && Time.now.to_f - j['started'].to_f < 86_400 && j['dir'] && Dir.exist?(j['dir'].to_s) }
      fresh.each_value do |j|
        # what runs is worked out again from this install, never taken from the file
        j['_py'] = python
        j['_sc'] = TOOL_SCRIPTS[j['kind']] ? (script && File.join(File.dirname(script), TOOL_SCRIPTS[j['kind']])) : script
        j['_restored'] = true
        @queue << j['id'] if j['status'] == 'queued'
      end
      UI.start_timer(1, false) { pump_later } unless @queue.empty? && fresh.values.none? { |j| j['status'] == 'running' }
      fresh
    end

    def self.save
      FileUtils.mkdir_p(File.dirname(JOBS_FILE))
      tmp = "#{JOBS_FILE}.#{Process.pid}.tmp"
      File.write(tmp, JSON.generate(jobs.transform_values { |j| j.reject { |k, _| %w[_waiter _py _sc _restored _checked].include?(k) } }))
      File.rename(tmp, JOBS_FILE) # atomic: a reader never sees half a file
    rescue StandardError
      nil # a job table that cannot be saved still works for this session
    end

    # the tasklist row of a pid, or nil (a whole-field match, so pid 12 never matches 1234); :unknown when tasklist fails
    def self.task(pid)
      out = HiddenSpawn.capture('tasklist', '/FI', "PID eq #{pid.to_i}", '/FO', 'CSV', '/NH', timeout: 10, merge_err: false).first.to_s
      out.split("\n").map { |l| l.strip.delete_prefix('"').delete_suffix('"').split('","') }.find { |f| f[1] == pid.to_i.to_s }
    rescue StandardError
      :unknown
    end

    def self.alive?(pid) = !task(pid).nil? # unknown counts as alive (busy), never as free

    # a restored job's process: only a python process counts (after a restart the pid may belong to anything else)
    def self.our_process?(pid)
      t = task(pid)
      t == :unknown || (t.is_a?(Array) && t[0].to_s.match?(/\Apythonw?\.exe\z/i))
    end

    def self.new_id(prefix)
      id = nil
      id = "#{prefix}#{Time.now.strftime('%H%M%S')}#{SecureRandom.hex(2)}" while id.nil? || jobs.key?(id)
      id
    end

    CHAIN_KEYS = %w[in end style_ref].freeze # the job options a chain may fill (anything else is refused)
    OPTIONAL_CHAIN = %w[style_ref].freeze # a look to match: the job runs without it when that step fails

    # a valid 'after' (option => an existing job id), or nil
    def self.chain(after)
      return nil unless after.is_a?(Hash) && !after.empty?

      after.to_h { |k, v| [k.to_s, v.to_s] }.select { |k, v| CHAIN_KEYS.include?(k) && jobs.key?(v) }.then { |h| h.empty? ? nil : h }
    end

    # a finished job's main picture (render: final or best; concept / video: the first output)
    def self.result_image(j)
      r = j && j['result'] || {}
      r['final'] || r['best'] || (r['outputs'].is_a?(Array) && r['outputs'].first && (r['outputs'].first['poster'] || r['outputs'].first['path']))
    end

    # a job that waits on others ('after' => { job option => earlier job id }): nil = ready, :wait, or an error text
    def self.blocked(j)
      (j['after'] || {}).each do |key, dep|
        d = jobs[dep]
        next if OPTIONAL_CHAIN.include?(key) && (!d || !%w[queued running].include?(d['status'])) # ended: run without that look
        return "the step it needs (#{dep}) is missing" unless d
        return :wait if %w[queued running].include?(d['status'])
        return "the #{key} step (#{d['kind'] || 'render'}) #{d['status']}" unless d['status'] == 'done' && result_image(d)
      end
      nil
    end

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
      { 'view_kind' => kind, 'room_type' => room || 'interior', 'room_known' => !room.nil?, 'style' => args['style'] || model.get_attribute(DICT, 'style') || 'modern',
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
    # [use %, memory used MB, memory total MB] from nvidia-smi, [] when it cannot be read, nil while no answer under 30 s old
    # is held (the first call, or the first after a pause: an old answer says nothing about the card now).
    # nvidia-smi writes to a file that a later call reads: SketchUp's own thread never waits for it (it took up to 10 s
    # on a loaded PC, and the window froze for as long). An external app's use changes slowly: asked at most every 15 s.
    def self.gpu_reading
      now = Time.now.to_f
      file = File.join(Dir.tmpdir, "ai_gpu_#{Process.pid}.csv")
      if @gpu_pid && !HiddenSpawn.alive?(@gpu_pid)
        @gpu_seen = [@gpu_asked, (File.read(file).split(',').map(&:to_i) rescue [])] # as old as the question, not as its reading
        @gpu_pid = nil
      elsif @gpu_pid && now - @gpu_asked > 20 # it hangs: ended, and counted as unreadable
        HiddenSpawn.kill(@gpu_pid) # no tree: taskkill would make SketchUp wait
        HiddenSpawn.detach(@gpu_pid) # its handle is released when it has ended
        @gpu_seen = [now, []]
        @gpu_pid = nil
      end
      if @gpu_pid.nil? && !(@gpu_seen && now - @gpu_seen[0] < 15)
        @gpu_asked = now
        @gpu_pid = (HiddenSpawn.spawn('nvidia-smi', '--query-gpu=utilization.gpu,memory.used,memory.total', '--format=csv,noheader,nounits',
                                      in: File::NULL, out: file, err: File::NULL) rescue nil)
        @gpu_seen = [now, []] unless @gpu_pid # no nvidia-smi on this PC: a failure is cached too
      end
      @gpu_seen && now - @gpu_seen[0] < 30 ? @gpu_seen[1] : nil
    end

    def self.gpu_state
      jobs.each_value { |j| refresh(j) rescue nil } # a job finishes only when read: one nobody polls would hold the GPU queue forever
      busy_jobs = jobs.values.count { |j| j['status'] == 'running' && !CPU_KINDS.include?(j['kind']) }
      return { 'busy' => true, 'lock' => false, 'ours' => busy_jobs } if busy_jobs.positive? # no nvidia-smi on the UI thread while our job runs

      lock = File.join(ENV['LOCALAPPDATA'].to_s, 'ArchitectAI', 'gpu.lock') # read on every call: another app may take it any second
      locked = File.file?(lock) && Time.now - File.mtime(lock) < 1800
      if locked # the owner process may be gone after a crash; tasklist at most every 15 s for the same lock
        pid = File.read(lock).to_i
        key = [pid, File.mtime(lock).to_i / 60]
        @lock_seen = [Time.now.to_f, key, (pid.positive? ? alive?(pid) : true)] unless @lock_seen && @lock_seen[1] == key && Time.now.to_f - @lock_seen[0] < 15
        locked = @lock_seen[2]
      end
      q = gpu_reading
      return { 'busy' => true, 'lock' => locked, 'reading' => true } unless q # the first answer is on its way: asked again by the next call (the pump, 5 s)

      { 'util_pct' => q[0], 'mem_used_mb' => q[1], 'mem_total_mb' => q[2], 'lock' => locked, 'busy' => (q[0].to_i >= 30) || locked }
    rescue StandardError # nvidia-smi / tasklist unreadable: still busy while our own job runs or a lock file is fresh
      lock = File.join(ENV['LOCALAPPDATA'].to_s, 'ArchitectAI', 'gpu.lock')
      { 'busy' => busy_jobs.to_i.positive? || (File.file?(lock) && Time.now - File.mtime(lock) < 1800) }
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

      id = new_id('aiv')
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
      j['after'] = chain(args['_after']) # AI Studio chains (e.g. match the first render's look); nil when none or invalid
      j.delete('after') unless j['after']
      gpu = j['after'] || !queue.empty? ? { 'busy' => true } : gpu_state
      if gpu['busy']
        j['message'] = j['after'] ? 'Waiting for the step before it' : gpu['reading'] ? 'Checking the graphics card: it starts in a few seconds if it is free' : "Queued: the graphics card is busy (#{gpu['util_pct'] && !gpu['lock'] ? "#{gpu['util_pct']} % in use" : 'another AI job is running'}); it starts by itself when it is free"
        queue << id
        pump_later
      else
        launch(j)
        return done.call(false, "The AI render did not start: #{j['error']}", public_job(j)) if j['status'] == 'failed'
      end
      save
      done.call(true, j['message'] || 'AI render started', public_job(j))
    end

    def self.pump_later
      return if @pump

      @pump = UI.start_timer(5, true) do
        jobs.each_value { |j| refresh(j) rescue nil } # finished steps are seen even when no window polls them
        queue.reject! { |qid| !jobs[qid] || jobs[qid]['status'] != 'queued' }
        queue.dup.each do |qid| # a job whose earlier step failed fails too, with the reason
          b = blocked(jobs[qid])
          next unless b.is_a?(String)

          jobs[qid].merge!('status' => 'failed', 'error' => "Not started: #{b}")
          queue.delete(qid)
          save
        end
        nxt = queue.find { |qid| blocked(jobs[qid]).nil? && jobs[qid]['not_before'].to_f <= Time.now.to_f } # the oldest ready job
        if queue.empty? && jobs.values.none? { |j| j['status'] == 'running' } # keep reading running jobs until they end
          UI.stop_timer(@pump)
          @pump = nil
        elsif nxt && !gpu_state['busy']
          queue.delete(nxt)
          launch(jobs[nxt])
          save
        end
      end
    end

    def self.launch(j)
      if j['after'] # the earlier steps' pictures into this job's inputs
        job = JSON.parse(File.read(j['job']))
        j['after'].each do |key, dep| # key = the job option it fills: in, end, style_ref (an optional look may be missing)
          img = result_image(jobs[dep])
          job[key] = img if CHAIN_KEYS.include?(key) && img
        end
        File.write(j['job'], JSON.pretty_generate(job))
      end
      raise 'the AI tools were not found in this install' unless j['_py'] && j['_sc'] && File.file?(j['_py'].to_s) && File.file?(j['_sc'].to_s)
      log = File.join(j['dir'], 'log.txt')
      j['_pid'] = HiddenSpawn.spawn(j['_py'], j['_sc'], '--job', j['job'], out: log, err: %i[child out])
      j['_waiter'] = HiddenSpawn.detach(j['_pid'])
      j['status'] = 'running'
      j['message'] = 'Starting the AI models'
      j['launched'] = Time.now.to_f
      pump_later # the pump reads it until it ends, so its result (and any chain after it) never waits for a window
    rescue StandardError => e
      j['status'] = 'failed'
      j['error'] = "#{e.class}: #{e.message}"
    end

    def self.public_job(j) = j.reject { |k, _| k.start_with?('_') }

    # the job's process has ended (a restored job: checked at most every 30 s, and a pid that is not python counts as gone)
    def self.gone?(j)
      return !j['_waiter'].alive? if j['_waiter']
      return false unless j['_pid']
      return false if j['_checked'] && Time.now.to_f - j['_checked'] < 30

      j['_checked'] = Time.now.to_f
      !our_process?(j['_pid'])
    end

    def self.refresh_done(j, st)
      r = st['result']
      j['result'] = r
      j['status'] = r['ok'] ? (r['all_rejected'] ? 'rejected' : 'done') : 'failed'
      j['error'] = r['error'] unless r['ok']
      j['seconds'] = (Time.now.to_f - j['launched'].to_f).round
      save
      j
    end

    MAX_RUN_S = 3 * 3600 # no AI job runs this long: past it the job is lost (its pid may even belong to another python now)

    def self.refresh(j)
      return j unless j['status'] == 'running'

      if j['launched'] && Time.now.to_f - j['launched'].to_f > MAX_RUN_S
        HiddenSpawn.kill(j['_pid'], tree: true) if j['_pid'] && our_process?(j['_pid']) rescue nil # stuck: free the GPU too
        j.merge!('status' => 'failed', 'error' => 'it ran for more than 3 hours without finishing; the job was given up')
        save
        return j
      end

      st = (JSON.parse(File.read(File.join(j['dir'], 'status.json'))) rescue nil)
      if st
        j['stage'] = st['stage']
        j['progress'] = st['progress']
        j['message'] = st['message']
        j['variations_done'] = st['done'] if st['done']
      end
      if st && %w[done failed].include?(st['stage']) && st['result']
        return refresh_done(j, st)
      elsif gone?(j)
        st = (JSON.parse(File.read(File.join(j['dir'], 'status.json'))) rescue nil) # it may have finished just before it exited
        return refresh_done(j, st) if st && %w[done failed].include?(st['stage']) && st['result']

        log = (File.read(File.join(j['dir'], 'log.txt')) rescue '').to_s
        tail = log[-600..] || log
        line = log.lines.reverse.find { |l| l.lstrip.start_with?('{') } # the whole log: a gpu_busy line lists processes and is long
        r = (JSON.parse(line) rescue nil) if line
        if r && r['error'] == 'gpu_busy' && j['busy_retries'].to_i < 3 # another app took the card: wait in the queue again
          j.merge!('status' => 'queued', 'busy_retries' => j['busy_retries'].to_i + 1, 'message' => 'Waiting: the graphics card became busy',
                   'not_before' => Time.now.to_f + 20 * (j['busy_retries'].to_i + 1)) # back off before trying again
          j.delete('_waiter')
          j.delete('_pid') # that process is gone: a Cancel must never kill whatever reuses its pid
          queue << j['id'] unless queue.include?(j['id'])
          pump_later
        else
          j['status'] = 'failed'
          j['error'] = r && r['error'] == 'gpu_busy' ? 'The graphics card stayed busy; start again when it is free' : (r && r['error']) || "the AI process stopped: #{tail[-300..] || tail}"
        end
      end
      save unless j['status'] == 'running'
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

      if j['_pid'] && (!j['_restored'] || our_process?(j['_pid'])) # never kill a pid that now belongs to something else
        HiddenSpawn.kill(j['_pid'], tree: true)
        lock = File.join(ENV['LOCALAPPDATA'].to_s, 'ArchitectAI', 'gpu.lock')
        held = (File.read(lock).strip rescue '')
        File.delete(lock) if File.file?(lock) && (held == j['_pid'].to_s || (held.to_i.positive? && !alive?(held))) # also a child's lock, once it is gone
      end
      queue.delete(j['id'])
      j['status'] = 'cancelled'
      j['message'] = 'Cancelled'
      save
      done.call(true, 'Cancelled', public_job(j))
    end
  end

  module Actions
    def self.ai_view_render_start(args, &done) = guard(done) { AIViewRender.ai_view_render_start(args, &done) }
    def self.ai_view_render_status(args, &done) = guard(done) { AIViewRender.ai_view_render_status(args, &done) }
    def self.ai_view_render_cancel(args, &done) = guard(done) { AIViewRender.ai_view_render_cancel(args, &done) }
  end
end

# saved jobs are picked up after a restart without waiting for the first AI action (followed, or started when still queued)
UI.start_timer(15, false) { ArchitectAI::AIViewRender.jobs rescue nil } unless file_loaded?(File.join(__dir__, 'ai_view_render.rb#jobs'))
file_loaded(File.join(__dir__, 'ai_view_render.rb#jobs'))
