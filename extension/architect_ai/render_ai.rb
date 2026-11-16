require 'json'
require 'fileutils'
require 'net/http'
require 'securerandom'

module ArchitectAI
  # The AI layer of ARCHITECT AI Render (RenderStudio): an art director that critiques draft renders and tunes the next one, a camera
  # planner (room views, panorama points, a smooth walkthrough path as SketchUp scenes), a fast mode, and picture enhancers that are
  # off until their model / key exists. Real 3D rule: nothing here projects or pastes an image onto the model; enhancers act on the
  # output picture only and are rejected when its edges (the geometry) no longer match the render.
  # RenderStudio is only called through its public methods (render_start, render_status, room_cameras, walk_route, still_camera, dims).
  # The maths and the model calls live in ai/render_ai.py (tested without SketchUp: ai/test_render_ai.py).
  module RenderAI
    SCRIPT = File.join(__dir__, 'ai', 'render_ai.py').freeze
    OLLAMA = 'http://127.0.0.1:11434'.freeze
    ESRGAN = File.join(ENV['ARCHITECT_AI_FURNIMAKER'] || 'A:/SKETCHUP/FurniMaker', 'upscale', 'weights', 'RealESRGAN_x4plus.pth').freeze
    PAGE_FLAG = 'render_ai'.freeze
    DRAFT_W = 1280
    FAST_W = 960
    class Refused < StandardError; end

    def self.model = Sketchup.active_model

    def self.jobs = (@jobs ||= {})

    def self.log(msg) = (Procedural.log(:info, "render ai: #{msg}") rescue nil)

    # ---- python jobs ----------------------------------------------------------------------------------------------------------
    def self.python = (Commander.python rescue 'pythonw')

    # Run `ai/render_ai.py <cmd>` on a request hash; blk.call(result hash) when it answers (on SketchUp's thread).
    # gpu: true queues the job behind any running render and any other big GPU model (one at a time, never during a render).
    def self.py(cmd, req, gpu: false, &blk)
      start = lambda do |release|
        job, out = FurniMaker.new_job("render_ai_#{cmd}.json")
        rf = File.join(job, 'request.json')
        File.write(rf, JSON.generate(req))
        FurniMaker.start_job([python, SCRIPT, cmd, rf, out], FurniMaker::ENV_VARS, job, out) do |res, j|
          release.call
          blk.call(res.merge('_job' => j))
        end
      end
      gpu ? gpu_run(cmd, &start) : start.call(-> {})
    end

    # ---- the GPU queue: one big model at a time, never beside a render --------------------------------------------------------------
    def self.gpu_queue = (@gpu_queue ||= [])

    def self.gpu_busy? = @gpu_busy ? true : false

    def self.gpu_run(label, &blk)
      gpu_queue << [label, blk]
      gpu_pump
    end

    def self.gpu_pump
      return if @gpu_busy || gpu_queue.empty?

      if RenderStudio.active # a render owns the GPU: look again in 2 s
        unless @gpu_timer
          @gpu_timer = true
          UI.start_timer(2, false) do
            @gpu_timer = false
            gpu_pump
          end
        end
        return
      end
      @gpu_busy = true
      _label, blk = gpu_queue.shift
      blk.call(lambda do
        @gpu_busy = false
        gpu_pump
      end)
    end

    # Does the renderer read lighting.sun_strength / sky_strength / interior_gain yet? (the hook is listed in docs/PANEL_ACTIONS_RENDER_AI.md)
    def self.native_lighting?
      File.read(RenderStudio::SCRIPT).include?('sun_strength')
    rescue StandardError
      false
    end

    def self.http_json(path, secs = 5)
      u = URI("#{OLLAMA}#{path}")
      Net::HTTP.start(u.host, u.port, open_timeout: secs, read_timeout: secs) { |h| JSON.parse(h.get(u.path).body) }
    rescue StandardError
      nil
    end

    # ---- caps ---------------------------------------------------------------------------------------------------------------------
    # The local model manifest (written by the model installer; docs/LOCAL_AI_MODELS.md): { 'upscaler' => id, 'enhancer' => id, 'depth' => id } for what is installed.
    def self.manifest_models
      path = File.join(ENV['ARCHITECT_AI_MODELS'] || 'A:/SKETCHUP/ArchitectAI Models/ai_models', 'manifest.json')
      m = JSON.parse(File.read(path))
      m = m['models'] if m.is_a?(Hash) && m['models']
      rows = m.is_a?(Hash) ? m.map { |k, v| v.is_a?(Hash) ? { 'id' => k }.merge(v) : nil } : m
      kinds = { 'upscaler' => /esrgan|upscal/, 'enhancer' => /sdxl|controlnet|enhanc|realism/, 'depth' => /depth/ }
      out = {}
      rows.compact.each do |r|
        next if r['installed'] == false || r['available'] == false || r['cli'].to_s.empty?

        text = %w[id kind type role name].map { |k| r[k].to_s }.join(' ').downcase
        kinds.each { |k, rx| out[k] ||= (r['id'] || r['name']).to_s if text =~ rx }
      end
      out
    rescue StandardError
      {}
    end

    def self.render_ai_caps(_args, &done)
      tags = http_json('/api/tags')
      names = tags ? tags['models'].map { |m| m['name'] } : []
      vision = %w[qwen3-vl:8b-instruct qwen3-vl qwen2.5vl llava minicpm-v gemma3].filter_map { |w| names.find { |n| n.start_with?(w) } }.first
      prov = (Commander.providers rescue [])
      key = prov.any? { |p| p['kind'] == 'openai' && p['key_set'] }
      gem = prov.any? { |p| p['kind'] == 'gemini' && p['key_set'] }
      mf = manifest_models
      weights = File.file?(ESRGAN)
      torch = File.file?(FurniMaker.python)
      builtin_up = weights && torch
      RenderStudio.render_caps({}) do |_ok, _t, rc|
        eng = (rc['engines'] || []).find { |e| e['name'] == 'cycles' } || {}
        data = {
          'art_director' => { 'available' => !vision.nil?, 'model' => vision, 'fallback' => 'image statistics (histogram, clipped %, colour cast, noise, edge tilt)',
                              'reason' => vision ? nil : 'not available: Ollama is not running or has no vision model (qwen3-vl / qwen2.5vl); the statistics fallback still works' },
          'render_engine' => { 'name' => 'ARCHITECT AI Render (Blender Cycles)', 'available' => eng['available'] ? true : false, 'device' => eng['device'], 'max' => eng['max'] },
          'camera_planner' => { 'available' => !House.find.nil?, 'reason' => House.find ? nil : 'no house in the model (draft one with ai_plan)' },
          'camera_director' => { 'available' => !House.find.nil?, 'reading' => 'local text model, else keywords', 'action' => 'render_ai_storyboard' },
          'fast' => { 'available' => eng['available'] ? true : false, 'denoise' => 'OIDN with albedo and normal guides (set in the renderer)',
                      'upscale' => mf['upscaler'] || builtin_up ? "#{mf['upscaler'] || 'Real-ESRGAN x4 (built-in)'} for fast 4K / 8K, labelled AI-upscaled" : 'not available: no upscaler installed' },
          'manifest' => { 'path' => File.join(ENV['ARCHITECT_AI_MODELS'] || 'A:/SKETCHUP/ArchitectAI Models/ai_models', 'manifest.json'), 'models' => mf },
          'enhance' => {
            'provider_modes' => { 'local' => 'local models only (default)', 'hybrid' => 'local first; cloud only with consent: true when local gave no passing result', 'cloud' => 'Gemini or OpenAI, only with a key and consent: true; only the picture is sent' },
            'local_enhancer' => mf['enhancer'] ? { 'available' => true, 'model' => mf['enhancer'] } :
                                                 { 'available' => false, 'reason' => 'not available: the SDXL + ControlNet enhancer is not in the model manifest yet (docs/LOCAL_AI_MODELS.md)' },
            'local_upscaler' => mf['upscaler'] || builtin_up ? { 'available' => true, 'model' => mf['upscaler'] || 'Real-ESRGAN x4plus (built-in)' } :
                                                               { 'available' => false, 'reason' => 'not available: no upscaler in the manifest and no Real-ESRGAN weights' },
            'depth' => mf['depth'] ? { 'available' => true, 'model' => mf['depth'] } : { 'available' => false, 'reason' => 'not available: no depth model in the manifest (the enhancer then runs without a depth map)' },
            'gpt_image_edit' => key ? { 'available' => true, 'model' => 'gpt-image-1', 'needs' => 'consent: true on each call' } :
                                      { 'available' => false, 'reason' => 'not available: needs owner approval for an OpenAI key (AI connections)' },
            'gemini_image_edit' => gem ? { 'available' => true, 'model' => 'gemini-2.5-flash-image', 'needs' => 'consent: true on each call' } :
                                         { 'available' => false, 'reason' => 'not available: needs owner approval for a Gemini key (AI connections)' },
            'protection' => 'blocks whose edges moved are put back from the render; the whole result must pass the edge gate against the original; originals are never overwritten',
            'gpu' => 'one big model at a time; queued behind any running render'
          },
          'native_lighting_knobs' => native_lighting?,
          'missing_renderer_hooks' => native_lighting? ? [] : ['lighting.sun_strength', 'lighting.sky_strength', 'lighting.interior_gain (read by render_studio_blender.py)'],
          'busy' => RenderStudio.active&.fetch('id'), 'gpu_queue' => gpu_queue.size, 'gpu_busy' => gpu_busy?
        }
        done.call(true, "AI render layer: art director #{vision ? "ready (#{vision})" : 'statistics only'}; enhancer #{mf['enhancer'] ? 'ready' : 'off'}, upscaler #{mf['upscaler'] || builtin_up ? 'ready' : 'off'}, cloud #{key || gem ? 'key set (consent per picture)' : 'off'}", data)
      end
    end

    # ---- settings helpers ---------------------------------------------------------------------------------------------------------
    def self.str(h) = (h || {}).transform_keys(&:to_s)

    # The view's base camera in mm: { eye, target, hfov } from args camera (render_start camera shape) or a scene / room name.
    def self.base_camera(cam)
      cam = str(cam)
      cam = { 'source' => 'scene', 'scene' => cam['scene_name'] } if cam['scene_name']
      RenderStudio.still_camera({ 'type' => 'photo', 'camera' => cam, 'width' => 1920, 'height' => 1080 })
    end

    # The render_start camera for one round: the base view with the parameter state's lens, height, back-off, two-point, depth of field.
    def self.camera_for(base, p, extra = {})
      e = base['eye'].map(&:to_f)
      t = base['target'].map(&:to_f)
      dx, dy = t[0] - e[0], t[1] - e[1]
      l = Math.hypot(dx, dy)
      back = p['back_off_mm'].to_f
      if back.positive? && l > 1
        e = [e[0] - dx / l * back, e[1] - dy / l * back, e[2]]
        t = [t[0] - dx / l * back, t[1] - dy / l * back, t[2]]
      end
      if p['eye_height_mm']
        dz = p['eye_height_mm'].to_f - e[2]
        e[2] += dz
        t[2] += dz
      end
      cam = { 'source' => 'custom', 'eye' => e.map { |v| v.round(1) }, 'target' => t.map { |v| v.round(1) } }
      p['focal_mm'] ? cam['focal_mm'] = p['focal_mm'] : cam['fov'] = base['hfov'] || 60
      cam['two_point'] = true if p['two_point']
      cam['dof'] = p['dof'] if p['dof']
      cam.merge(extra)
    end

    def self.deep_merge(a, b) = a.merge(b) { |_k, x, y| x.is_a?(Hash) && y.is_a?(Hash) ? deep_merge(x, y) : y }

    def self.size_for(type, st)
      RenderStudio.dims(type, st)
    end

    # ---- the art director ---------------------------------------------------------------------------------------------------------
    # args: camera (render_start camera: current | scene + scene | room + room_id | custom) or scene_name; type (photo | panorama, default photo);
    #       settings (render_start settings for the FINAL render: resolution, quality (default high), lighting, post, aspect, name ...);
    #       rounds (draft rounds, default 2, 0 = none), mode 'directed' (default) | 'fast', draft_samples, use_model (false = statistics only),
    #       upscale (fast mode: true | false | auto = for 4K and above)
    # Answers at once with the AI job; poll render_ai_status {id}. Rounds are draft renders (quality draft, 1280 wide, cycles + OIDN).
    def self.render_ai_direct(args, &done)
      busy = RenderStudio.active
      return done.call(false, "A render is already running (#{busy['id']}); wait or cancel it", 'id' => busy['id']) if busy

      args = str(args)
      type = (args['type'] || 'photo').to_s
      raise Refused, 'render_ai_direct makes still pictures: type photo or panorama (use render_ai_walkthrough for video)' unless %w[photo panorama].include?(type)

      st = str(args['settings'])
      fast = args['mode'].to_s == 'fast'
      st['quality'] ||= fast ? 'draft' : 'high'
      w, h = size_for(type, st)
      base = base_camera(args['camera'] || { 'source' => 'current' })
      id = "ai#{SecureRandom.hex(3)}"
      rounds = fast ? (args['rounds'] || 0).to_i : (args['rounds'] || 2).to_i.clamp(0, 6)
      up = args['upscale'].to_s
      upscale = fast && (up == 'true' || (up != 'false' && w * h >= 3840 * 2160)) && File.file?(ESRGAN)
      j = { 'id' => id, 'kind' => 'render_ai_direct', 'status' => 'running', 'stage' => 'starting', 'mode' => fast ? 'fast' : 'directed', 'type' => type, 'rounds_planned' => rounds,
            'final_size' => [w, h], 'rounds' => [], 'started_at' => Time.now.to_f, 'notes' => [], 'upscale' => upscale,
            '_args' => args, '_st' => st, '_base' => base, '_params' => nil, '_phase' => 'next_round', '_native' => native_lighting?, '_cam_extra' => args['camera'].is_a?(Hash) ? str(args['camera']).slice('two_point', 'dof') : {} }
      j['_params'] = default_params(args['draft_samples'] || (fast ? 6 : 16))
      j['_params']['two_point'] = true if j['_cam_extra']['two_point']
      j['_params']['dof'] = j['_cam_extra']['dof'] if j['_cam_extra']['dof']
      jobs[id] = j
      j['notes'] << 'sun / sky / interior-light strength are not read by the renderer yet: their effect is carried by exposure and contrast' unless j['_native']
      j['notes'] << 'no vision model: the art director works from image statistics' if args['use_model'] == false
      timer(j) { advance(j) }
      done.call(true, "AI render #{id} started: #{rounds} draft round(s), then #{fast ? "fast #{w}x#{h}" : "final #{w}x#{h}"}", public_job(j))
    rescue Refused, RenderStudio::Refused => e
      done.call(false, e.message, 'refused' => true)
    end

    def self.default_params(samples)
      { 'exposure' => 0.0, 'white_balance_k' => nil, 'contrast' => 0.0, 'bloom' => 0.0, 'sun_strength' => 1.0, 'sky_strength' => 1.0, 'interior_gain' => 1.0, 'focal_mm' => nil,
        'eye_height_mm' => nil, 'back_off_mm' => 0.0, 'two_point' => false, 'dof' => nil, 'samples' => samples.to_i, 'denoise' => true }
    end

    def self.public_job(j) = j.reject { |k, _| k.start_with?('_') }

    def self.fail_job(j, msg)
      j['status'] = 'failed'
      j['stage'] = 'failed'
      j['error'] = msg
      j['finished_at'] = Time.now.to_f
      log("job #{j['id']} failed: #{msg}")
    end

    def self.timer(j, secs = 1.5, &blk)
      UI.start_timer(secs, false) do
        next if %w[done failed cancelled].include?(j['status'])

        begin
          blk.call
        rescue StandardError => e
          fail_job(j, "#{e.class}: #{e.message}")
        end
        timer(j, secs, &blk) unless %w[done failed cancelled].include?(j['status'])
      end
    end

    # draft width / height of the final picture's aspect
    def self.draft_size(j, wide)
      w, h = j['final_size']
      [wide, ((wide * h / w.to_f) / 2).round * 2]
    end

    def self.round_settings(j, p, draft)
      st = deep_merge(j['_st'], {})
      r = to_render(p, j['_native'])
      post = deep_merge(str(st['post']), r['post'])
      cam = camera_for(j['_base'], p, j['_cam_extra'])
      light = st['lighting'].is_a?(Hash) ? str(st['lighting']) : { 'mode' => st['lighting'] || 'day' }
      light = deep_merge(light, r['lighting'])
      s = st.merge('post' => post, 'camera' => cam, 'lighting' => light)
      if draft
        w, h = draft_size(j, j['mode'] == 'fast' ? FAST_W : DRAFT_W)
        s = s.reject { |k, _| %w[resolution aspect].include?(k) }.merge('width' => w, 'height' => h, 'quality' => 'draft', 'samples' => p['samples'],
                                                                         'name' => "#{j['id']}_draft#{j['rounds'].size + 1}")
      end
      s
    end

    # Parameter state -> render settings pieces (the same maths the tests cover, kept here so a round needs no extra process).
    def self.to_render(p, native)
      post = { 'exposure' => p['exposure'].to_f.round(3), 'contrast' => p['contrast'].to_f.round(3), 'denoise' => p['denoise'] != false }
      post['white_balance_k'] = p['white_balance_k'].round if p['white_balance_k']
      post['bloom'] = p['bloom'].round(3) if p['bloom'].to_f.positive?
      light = native ? { 'sun_strength' => p['sun_strength'], 'sky_strength' => p['sky_strength'], 'interior_gain' => p['interior_gain'] } : {}
      { 'post' => post, 'lighting' => light }
    end

    # One step of the director's state machine, called from the job timer.
    def self.advance(j)
      case j['_phase']
      when 'next_round'
        return if gpu_busy? # an enhancer or the vision model holds the GPU: never two big models, never a render beside them

        done_rounds = j['rounds'].size
        if done_rounds >= j['rounds_planned']
          return start_final(j)
        end

        j['_phase'] = 'wait_render'
        j['stage'] = "draft #{done_rounds + 1}/#{j['rounds_planned']}: rendering"
        p = j['_params']
        type = j['type']
        RenderStudio.render_start('type' => type, 'settings' => round_settings(j, p, true)) do |ok, text, data|
          unless ok
            fail_job(j, "draft render refused: #{text}")
            next
          end
          j['_render'] = data['id']
        end
      when 'wait_render'
        rs = RenderStudio.jobs[j['_render']]
        return unless rs

        case rs['status']
        when 'failed' then fail_job(j, "draft render failed: #{rs['error']}")
        when 'cancelled' then j['status'] = 'cancelled'
        when 'done' then critique(j, rs)
        else j['progress'] = rs['progress']
        end
      when 'wait_final'
        rs = RenderStudio.jobs[j['_render']]
        return unless rs

        j['final'] = { 'render_id' => rs['id'], 'status' => rs['status'], 'stage' => rs['stage'], 'progress' => rs['progress'], 'eta_s' => rs['eta_s'], 'output' => rs['output'] }
        case rs['status']
        when 'failed' then fail_job(j, "final render failed: #{rs['error']}")
        when 'cancelled' then j['status'] = 'cancelled'
        when 'done' then finish(j, rs)
        end
      end
    end

    def self.critique(j, rs)
      j['_phase'] = 'wait_critique'
      j['stage'] = "draft #{j['rounds'].size + 1}: art director looking at the picture"
      p = j['_params']
      py('critique', { 'image' => rs['output'], 'params' => p, 'round' => j['rounds'].size + 1, 'native_lighting' => j['_native'], 'use_model' => j['_args']['use_model'] != false }, gpu: true) do |res|
        if res['ok'] == false || res['error']
          fail_job(j, "art director: #{res['error']} (log: #{res['_job']})")
        else
          row = { 'round' => j['rounds'].size + 1, 'render_id' => rs['id'], 'image' => rs['output'], 'params' => p, 'score' => res['score'], 'verdicts' => res['verdicts'],
                  'source' => res['source'], 'model' => res['model'], 'model_error' => res['model_error'], 'overrides' => res['overrides'], 'stats' => res['stats'].slice('median', 'clipped_high', 'cast_rb', 'noise', 'texture'),
                  'changes' => res['changes'], 'seconds' => (Time.now.to_f - j['started_at']).round(1) }
          j['rounds'] << row
          j['_params'] = res['next_params']
          j['rounds_planned'] = j['rounds'].size if res['changes'].empty? || res['score'].to_f >= 9.0 # nothing left to fix: on to the final
          j['_phase'] = 'next_round'
        end
      end
    end

    # The best rendered round (highest score; the first when equal) gives the parameters of the final render.
    def self.start_final(j)
      best = j['rounds'].max_by.with_index { |r, i| [r['score'].to_f, -i] }
      p = best ? best['params'] : j['_params']
      j['best_round'] = best && best['round']
      st = round_settings(j, p, false)
      fast = j['mode'] == 'fast'
      w, h = j['final_size']
      if fast
        st = st.merge('quality' => 'draft', 'samples' => (j['_args']['samples'] || 6).to_i)
        if j['upscale'] # render half size, enlarge x2 with the local network, geometry-checked
          st = st.reject { |k, _| %w[resolution aspect width height].include?(k) }.merge('width' => w / 2, 'height' => h / 2)
        end
      end
      st['name'] ||= "#{j['id']}_#{fast ? 'fast' : 'final'}"
      j['final_params'] = p
      j['_phase'] = 'wait_final'
      j['stage'] = fast ? 'fast render' : 'final render'
      RenderStudio.render_start('type' => j['type'], 'settings' => st) do |ok, text, data|
        if ok
          j['_render'] = data['id']
        else
          fail_job(j, "final render refused: #{text}")
        end
      end
    end

    def self.finish(j, rs)
      j['native_output'] = rs['output']
      return finish_done(j, rs['output']) unless j['upscale']

      j['_phase'] = 'wait_enhance'
      j['stage'] = 'enlarging with the local upscaler (geometry-checked)'
      py('enhance', { 'image' => rs['output'], 'mode' => 'local', 'stages' => ['upscale'], 'scale' => 2.0, 'blend' => 0.8 }, gpu: true) do |res|
        if res['ok']
          j['enhance'] = res.reject { |k, _| k == '_job' }
          finish_done(j, res['output'], res['label'])
        else
          j['notes'] << "enlarging was rejected or failed (#{res['error']}): only the native #{j['final_size'].map { |v| v / 2 }.join('x')} picture exists"
          finish_done(j, rs['output'])
        end
      end
    end

    # output = the picture to show; label = nil for a native render, "AI-upscaled" / "AI-enhanced" for AI output. The native picture is always kept.
    def self.finish_done(j, out, label = nil)
      j['output'] = out
      j['output_label'] = label || 'native render'
      j['native_render'] = label.nil?
      j['status'] = 'done'
      j['stage'] = 'done'
      j['finished_at'] = Time.now.to_f
      j['seconds'] = (j['finished_at'] - j['started_at']).round(1)
      j['before'] = j['rounds'].first && j['rounds'].first['image']
      File.write(File.join(File.dirname(out), "#{File.basename(out, '.*')}.render_ai.json"), JSON.pretty_generate(public_job(j))) rescue nil
    end

    def self.render_ai_status(args, &done)
      j = jobs[str(args)['id'].to_s] or return done.call(false, "No AI render job #{args['id'].inspect}")

      done.call(true, "#{j['status']}: #{j['stage']}", public_job(j).merge('elapsed_s' => ((j['finished_at'] || Time.now.to_f) - j['started_at']).round(1)))
    end

    def self.render_ai_cancel(args, &done)
      j = jobs[str(args)['id'].to_s] or return done.call(false, "No AI render job #{args['id'].inspect}")

      j['status'] = 'cancelled'
      RenderStudio.render_cancel('id' => j['_render']) { |*| nil } if j['_render']
      done.call(true, "AI render #{j['id']} cancelled", public_job(j))
    end

    # ---- the camera planner ---------------------------------------------------------------------------------------------------------
    # The windows of the model as points [x, y, z] mm: every leaf component on the AI Windows tag.
    def self.window_points(house)
      out = []
      walk = lambda do |ents, tr|
        ents.each do |e|
          next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)

          kids = (e.respond_to?(:definition) ? e.definition.entities : e.entities).select { |k| k.is_a?(Sketchup::Group) || k.is_a?(Sketchup::ComponentInstance) }
          if e.layer && e.layer.name == 'AI Windows' && kids.empty?
            c = e.bounds.center.transform(tr)
            out << [c.x.to_mm.round, c.y.to_mm.round, c.z.to_mm.round]
          else
            walk.call(e.respond_to?(:definition) ? e.definition.entities : e.entities, tr * e.transformation)
          end
        end
      end
      walk.call(house.entities, house.transformation)
      out
    end

    def self.page_names = model.pages.map(&:name)

    def self.ours?(page) = page.get_attribute(DICT, PAGE_FLAG) == true

    # One scene for a camera { name, eye, target (mm), focal_mm | hfov }; replaces an earlier scene of ours with the same name.
    def self.make_scene(name, eye, target, hfov)
      old = model.pages.find { |pg| pg.name == name }
      model.pages.erase(old) if old && ours?(old)
      name = "#{name} (AI)" if model.pages.any? { |pg| pg.name == name } # a scene of the owner with this name stays
      cam = Sketchup::Camera.new(Geom::Point3d.new(*eye.map(&:mm)), Geom::Point3d.new(*target.map(&:mm)), Geom::Vector3d.new(0, 0, 1))
      cam.perspective = true
      if cam.fov_is_height?
        v = model.active_view
        cam.fov = (2 * Math.atan(Math.tan(hfov.degrees / 2) * v.vpheight.to_f / v.vpwidth)).radians
      else
        cam.fov = hfov
      end
      model.active_view.camera = cam
      page = model.pages.add(name, 1)
      page.set_attribute(DICT, PAGE_FLAG, true)
      name
    end

    def self.last_plan = @last_plan

    # args: rooms [ids or names] (default all), scenes true (default: create SketchUp scenes), walk true (default), pano true (default),
    #       speed_mm_s (walk, default 1100), eye_mm (walk, default 1500)
    def self.render_ai_cameras(args, &done)
      args = str(args)
      house = House.find or raise Refused, 'No house in the model: draft one first (ai_plan)'
      rc = RenderStudio.room_cameras(house)
      want = Array(args['rooms'])
      rc = rc.select { |r| want.any? { |w| r['id'].to_s == w.to_s || r['name'].to_s.casecmp(w.to_s).zero? } } unless want.empty?
      raise Refused, 'No rooms found (see render_cameras)' if rc.empty?

      route = args['walk'] == false ? nil : RenderStudio.walk_route(house)
      req = { 'rooms' => rc.map { |r| { 'id' => r['id'], 'name' => r['name'], 'type' => r['type'], 'outline' => r['outline'], 'z' => r['centre'][2] - RenderStudio::EYE_MM } },
              'windows' => window_points(house), 'doors' => route ? route['doors'].map { |i| route['points'][i] } : [] }
      if route
        req['route'] = { 'points' => route['points'].map { |p| p[0, 2] }, 'doors' => route['doors'] }
        req['speed_mm_s'] = (args['speed_mm_s'] || 1100).to_f
        req['eye_mm'] = (args['eye_mm'] || 1500).to_f
      end
      py('plan', req) do |res|
        next done.call(false, "Camera planner: #{res['error']} (log: #{res['_job']})") if res['ok'] == false || res['error']

        begin
          out = make_plan(res, args, house)
          @last_plan = out
          done.call(true, "#{out['rooms'].size} room(s) planned, #{out['scenes'].size} scene(s) created#{out['walk'] ? ", walkthrough #{out['walk']['length_m']} m / #{out['walk']['duration_s']} s" : ''}", out)
        rescue StandardError => e
          done.call(false, "Camera planner: #{e.class}: #{e.message}")
        end
      end
    rescue Refused, RenderStudio::Refused => e
      done.call(false, e.message, 'refused' => true)
    end

    def self.make_plan(res, args, _house)
      scenes = []
      view = model.active_view
      saved = view.camera.dup rescue nil
      create = args['scenes'] != false
      walk = res['walk']
      Builder.operation(model, 'AI cameras') do
        if create
          res['rooms'].each do |r|
            %w[hero corner].each do |k|
              c = r[k] or next
              c['scene'] = make_scene(c['name'], c['eye'], c['target'], c['hfov'])
              scenes << c['scene']
            end
            if args['pano'] != false
              pn = r['pano']
              pn['target'] = [pn['eye'][0], pn['eye'][1] + 1000, pn['eye'][2]]
              pn['scene'] = make_scene(pn['name'], pn['eye'], pn['target'], 90.0)
              scenes << pn['scene']
            end
          end
          if walk
            ours = model.pages.select { |pg| pg.name.start_with?('AI path ') && ours?(pg) }
            ours.each { |pg| model.pages.erase(pg) }
            walk['scenes'] = walk['keyframes'].each_with_index.map { |k, i| make_scene(format('AI path %03d', i + 1), k['eye'], k['target'], 84.0) }
            scenes.concat(walk['scenes'])
          end
        end
      end
      view.camera = saved if saved
      { 'rooms' => res['rooms'], 'walk' => walk && walk.reject { |k, _| k == 'points' }.merge('points_mm' => walk['points'].each_slice(5).map(&:first)),
        'scenes' => scenes, 'pano_points' => res['rooms'].map { |r| { 'name' => r['pano']['name'], 'eye' => r['pano']['eye'] } },
        'render_args' => render_args(res, walk) }
    end

    # ready-made render_start arguments for the planned views
    def self.render_args(res, walk)
      out = { 'photos' => res['rooms'].flat_map { |r| %w[hero corner].filter_map { |k| r[k] && { 'name' => r[k]['name'], 'args' => { 'type' => 'photo', 'settings' => { 'camera' => { 'source' => 'scene', 'scene' => r[k]['scene'], 'focal_mm' => r[k]['focal_mm'], 'two_point' => true } } } } } },
              'panoramas' => res['rooms'].map { |r| { 'name' => r['pano']['name'], 'args' => { 'type' => 'panorama', 'settings' => { 'camera' => { 'source' => 'custom', 'eye' => r['pano']['eye'], 'target' => r['pano']['target'] || r['pano']['eye'] } } } } },
              'tour' => { 'type' => 'tour', 'settings' => { 'cameras' => res['rooms'].map { |r| { 'name' => r['name'], 'eye' => r['pano']['eye'] } } } } }
      out['video'] = { 'type' => 'video', 'settings' => { 'duration' => walk['duration_s'], 'camera' => { 'scenes' => walk['scenes'], 'focal_mm' => 20, 'two_point' => true } } } if walk && walk['scenes']
      out
    end

    # ---- walkthrough --------------------------------------------------------------------------------------------------------------
    # args: type video (default: the AI path, scene keyframes) | tour (a 360 panorama at every planned room) | walkthrough (the house's own door route),
    #       duration_s (default: path length at speed_mm_s), speed_mm_s, fast (true: draft quality, 6 samples), settings (resolution, fps, lighting, quality ...),
    #       replan (true: plan again even if a plan exists)
    def self.render_ai_walkthrough(args, &done)
      args = str(args)
      busy = RenderStudio.active
      return done.call(false, "A render is already running (#{busy['id']}); wait or cancel it", 'id' => busy['id']) if busy

      type = (args['type'] || 'video').to_s
      st = str(args['settings'])
      if args['fast'] == true
        st['quality'] = 'draft'
        st['samples'] ||= type == 'tour' ? 8 : 6
      end
      st['duration'] = args['duration_s'] if args['duration_s']
      start = lambda do |plan|
        begin
          case type
          when 'video'
            w = plan['walk'] or raise Refused, 'No walkthrough path: this house has no door route (build it with house_build)'
            st['camera'] = deep_merge({ 'scenes' => w['scenes'], 'focal_mm' => 20, 'two_point' => true }, str(st['camera']))
            st['duration'] ||= w['duration_s']
            fast_walk = (w['length_m'] / st['duration'].to_f).round(1)
            w['notes'] << "requested duration walks #{fast_walk} m/s (a calm walk is 1.1): use duration_s #{w['duration_s']} or longer" if fast_walk > 2.0
            RenderStudio.render_start('type' => 'video', 'settings' => st) { |ok, t, d| done.call(ok, ok ? "AI walkthrough #{d['id']}: #{w['length_m']} m in #{st['duration']} s. #{t}" : t, (d || {}).merge('path' => w.slice('length_m', 'duration_s', 'speed_mm_s', 'checks', 'notes'))) }
          when 'tour'
            st['cameras'] = plan['pano_points']
            RenderStudio.render_start('type' => 'tour', 'settings' => st) { |ok, t, d| done.call(ok, t, d) }
          when 'walkthrough'
            RenderStudio.render_start('type' => 'walkthrough', 'settings' => st) { |ok, t, d| done.call(ok, t, d) }
          else raise Refused, 'type: video, tour or walkthrough'
          end
        rescue Refused, RenderStudio::Refused => e
          done.call(false, e.message, 'refused' => true)
        end
      end
      have = @last_plan && args['replan'] != true && (type != 'video' || @last_plan['walk']) && (@last_plan['scenes'] || []).all? { |n| page_names.include?(n) }
      return start.call(@last_plan) if have
      return start.call({}) if type == 'walkthrough'

      render_ai_cameras({ 'scenes' => true }) { |ok, t, plan| ok ? start.call(plan) : done.call(false, t, plan) }
    rescue Refused, RenderStudio::Refused => e
      done.call(false, e.message, 'refused' => true)
    end

    # ---- the AI camera director: a sentence -> a storyboard to approve -> segments rendered and joined --------------------------------------
    def self.storyboards = (@storyboards ||= {})

    # Propose: { text, settings {resolution, quality, fps ...}, use_model (false = keywords only) } -> the plan (shots, segments with camera keyframes,
    # duration, speed, transitions, estimate). Nothing is rendered or created in the model.
    # Approve: { id, approve: true, settings? } -> the scenes are created, each segment is rendered in turn, and ffmpeg joins them with dissolves.
    def self.render_ai_storyboard(args, &done)
      args = str(args)
      return storyboard_render(args, &done) if args['approve'] == true

      raise Refused, 'text: describe the film, e.g. 90-second walkthrough, start aerial, entrance, living, kitchen, master bedroom, terrace, end sunset' if args['text'].to_s.strip.empty?

      house = House.find or raise Refused, 'No house in the model: draft one first (ai_plan)'
      rc = RenderStudio.room_cameras(house)
      route = RenderStudio.walk_route(house)
      entry = route && rc.find { |r| RenderStudio.point_in(route['points'][0], r['outline']) }
      b = house.bounds
      st = str(args['settings'])
      req = { 'text' => args['text'].to_s, 'use_model' => args['use_model'] != false, 'fps' => (st['fps'] || 24).to_i, 'entry_room' => entry && entry['id'],
              'rooms' => rc.map { |r| { 'id' => r['id'], 'name' => r['name'], 'type' => r['type'], 'outline' => r['outline'], 'z' => r['centre'][2] - RenderStudio::EYE_MM } },
              'legs' => route ? route['legs'].map { |a, d, c| [a[0, 2], d[0, 2], c[0, 2]] } : [], 'bounds_mm' => [RenderStudio.mm(b.min), RenderStudio.mm(b.max)] }
      py('story', req) do |res|
        next done.call(false, "Camera director: #{res['error']} (log: #{res['_job']})") if res['ok'] == false || res['error']

        id = "sb#{SecureRandom.hex(3)}"
        res = res.merge('id' => id)
        res.delete('ok')
        est = str(st).merge('resolution' => st['resolution'] || '1080p', 'quality' => st['quality'] || 'high', 'duration' => res['planned_s'], 'fps' => res['fps'])
        RenderStudio.render_estimate({ 'type' => 'video', 'settings' => est }) { |ok, t, d| res['estimate'] = ok ? { 'text' => t, 'seconds' => d['seconds'], 'engine' => d['engine'], 'frames' => d['frames'] } : { 'text' => t } }
        storyboards[id] = res.merge('_settings' => st)
        kinds = res['segments'].map { |s| "#{s['kind']} #{s['seconds']} s" }.join(', ')
        done.call(true, "Storyboard #{id} (read by #{res['reading']}): #{res['shots'].size} shots in #{res['segments'].size} segments (#{kinds}), #{res['planned_s']} s at #{res['fps']} fps" \
                        "#{res['speed_m_s'] ? ", walking #{res['speed_m_s']} m/s" : ''}. Render estimate: #{res['estimate']['text']}. Approve with { id: #{id}, approve: true }.", res.reject { |k, _| k == '_job' })
      end
    rescue Refused, RenderStudio::Refused => e
      done.call(false, e.message, 'refused' => true)
    end

    def self.storyboard_render(args, &done)
      sb = storyboards[args['id'].to_s] or raise Refused, 'No such storyboard: propose one first (text) and approve its id'
      busy = RenderStudio.active
      return done.call(false, "A render is already running (#{busy['id']}); wait or cancel it", 'id' => busy['id']) if busy

      st = str(sb['_settings']).merge(str(args['settings']))
      st['resolution'] ||= '1080p' unless st['width']
      st['quality'] ||= 'high'
      st['fps'] = sb['fps']
      view = model.active_view
      saved = (view.camera.dup rescue nil)
      Builder.operation(model, 'AI storyboard') do
        sb['segments'].each_with_index do |sg, i|
          sg['scenes'] = sg['keyframes'].each_with_index.map { |k, n| make_scene(format('AI %s s%d %02d', sb['id'], i + 1, n + 1), k['eye'], k['target'], 84.0) }
        end
      end
      view.camera = saved if saved
      sb['status'] = 'approved'
      id = "ai#{SecureRandom.hex(3)}"
      j = { 'id' => id, 'kind' => 'storyboard', 'status' => 'running', 'stage' => 'starting', 'storyboard' => sb['id'], 'segments' => [], 'started_at' => Time.now.to_f, 'notes' => [],
            '_sb' => sb, '_st' => st, '_i' => -1, '_phase' => 'next_segment' }
      jobs[id] = j
      timer(j) { advance_story(j) }
      done.call(true, "Storyboard #{sb['id']} approved: rendering #{sb['segments'].size} segments, job #{id}", public_job(j))
    rescue Refused, RenderStudio::Refused => e
      done.call(false, e.message, 'refused' => true)
    end

    def self.advance_story(j)
      sb = j['_sb']
      case j['_phase']
      when 'next_segment'
        return if gpu_busy?

        j['_i'] += 1
        return join_story(j) if j['_i'] >= sb['segments'].size

        sg = sb['segments'][j['_i']]
        s = j['_st'].reject { |k, _| k == 'duration' }.merge('duration' => [sg['seconds'].to_f, 1.0].max, 'lighting' => sg['lighting'],
                                                              'camera' => { 'scenes' => sg['scenes'], 'focal_mm' => sg['kind'] == 'aerial' ? 28 : 20, 'two_point' => true }, 'name' => "#{j['id']}_seg#{j['_i'] + 1}")
        j['stage'] = "segment #{j['_i'] + 1}/#{sb['segments'].size} (#{sg['kind']}): rendering"
        j['_phase'] = 'wait_seg'
        j['_render'] = nil
        RenderStudio.render_start('type' => 'video', 'settings' => s) { |ok, t, d| ok ? j['_render'] = d['id'] : fail_job(j, "segment #{j['_i'] + 1} refused: #{t}") }
      when 'wait_seg'
        rs = RenderStudio.jobs[j['_render']]
        return unless rs

        j['progress'] = ((j['_i'] + rs['progress'].to_f) / sb['segments'].size).round(3)
        case rs['status']
        when 'failed' then fail_job(j, "segment #{j['_i'] + 1} failed: #{rs['error']}")
        when 'cancelled' then j['status'] = 'cancelled'
        when 'done'
          j['segments'] << { 'kind' => sb['segments'][j['_i']]['kind'], 'output' => rs['output'], 'seconds' => sb['segments'][j['_i']]['seconds'] }
          j['_phase'] = 'next_segment'
        end
      when 'wait_join'
        return if j['_thr'].alive?

        if j['_thr'].value.success? && File.size?(j['output'])
          j['status'] = 'done'
          j['stage'] = 'done'
          j['progress'] = 1.0
          j['finished_at'] = Time.now.to_f
          j['seconds'] = (j['finished_at'] - j['started_at']).round(1)
          sb['status'] = 'rendered'
        else
          fail_job(j, "ffmpeg could not join the segments (see #{j['_log']}); the segment films are in #{File.dirname(j['segments'][0]['output'])}")
        end
      end
    end

    # The segment films joined: dissolve between segments (xfade), re-encoded once.
    def self.join_story(j)
      sb = j['_sb']
      files = j['segments'].map { |s| s['output'] }
      j['output'] = File.join(File.dirname(files[0]), "#{sb['id']}_storyboard.mp4")
      j['native_render'] = true
      ff = RenderStudio.env['ffmpeg']
      return fail_job(j, "No ffmpeg found: the segment films are separate files (#{files.join(', ')})") unless ff

      secs = sb['segments'].map { |s| s['seconds'].to_f }
      cmd = [ff, '-y'] + files.flat_map { |f| ['-i', f] }
      if files.size == 1
        cmd += ['-c', 'copy', j['output']]
      else
        label = '[0:v]'
        acc = secs[0]
        chain = (1...files.size).map do |i|
          d = sb['segments'][i]['transition_in'] == 'cut' ? 0.04 : [0.8, secs[i] / 3, secs[i - 1] / 3].min
          out = i == files.size - 1 ? '[v]' : "[x#{i}]"
          part = "#{label}[#{i}:v]xfade=transition=fade:duration=#{d.round(3)}:offset=#{(acc - d).round(3)}#{out}"
          label = out
          acc += secs[i] - d
          part
        end
        cmd += ['-filter_complex', chain.join(';'), '-map', '[v]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', j['output']]
      end
      j['_log'] = File.join(File.dirname(files[0]), "#{sb['id']}_join.log")
      pid = HiddenSpawn.spawn(*cmd, in: File::NULL, out: j['_log'], err: [:child, :out], close_others: true)
      j['_thr'] = HiddenSpawn.detach(pid)
      j['_phase'] = 'wait_join'
      j['stage'] = 'joining the segments'
    end

    # ---- enhancers ------------------------------------------------------------------------------------------------------------------
    # args: image (path) or id (a finished render / AI job), mode local (default) | hybrid | cloud, consent (true: a cloud model may be sent this picture),
    #       scale (default 2), blend (0..1 network share of the upscale), stages [enhance, upscale], output (never the original)
    # Local = the models in the model manifest (SDXL + ControlNet enhancer, depth, upscaler; else the built-in Real-ESRGAN); queued behind renders.
    def self.render_ai_enhance(args, &done)
      args = str(args)
      img = args['image'].to_s
      if img.empty? && args['id']
        j = RenderStudio.jobs[args['id']] || jobs[args['id']] || {}
        img = (j['native_output'] || j['output']).to_s # an AI job: enhance its native picture
      end
      raise Refused, 'image (a path) or id (a finished render) is needed' if img.empty?
      raise Refused, "No such picture: #{img}" unless File.file?(img)
      raise Refused, 'Only .png and .jpg pictures are enhanced' unless img =~ /\.(png|jpe?g)\z/i

      py('enhance', args.slice('mode', 'consent', 'scale', 'blend', 'stages', 'output').merge('image' => img), gpu: true) do |res|
        data = res.reject { |k, _| k == '_job' }
        if res['ok']
          done.call(true, "#{res['label']} (#{res['provider']}): #{res['output']}; the native render stays at #{img}. Geometry gate: recall #{res['gate']['recall']}, precision #{res['gate']['precision']}", data)
        else
          done.call(false, res['error'].to_s, data)
        end
      end
    rescue Refused => e
      done.call(false, e.message, 'refused' => true)
    end

  end

  module Actions
    def self.render_ai_caps(args, &done) = guard(done) { RenderAI.render_ai_caps(args, &done) }
    def self.render_ai_storyboard(args, &done) = guard(done) { RenderAI.render_ai_storyboard(args, &done) }
    def self.render_ai_direct(args, &done) = guard(done) { RenderAI.render_ai_direct(args, &done) }
    def self.render_ai_status(args, &done) = guard(done) { RenderAI.render_ai_status(args, &done) }
    def self.render_ai_cancel(args, &done) = guard(done) { RenderAI.render_ai_cancel(args, &done) }
    def self.render_ai_cameras(args, &done) = guard(done) { RenderAI.render_ai_cameras(args, &done) }
    def self.render_ai_walkthrough(args, &done) = guard(done) { RenderAI.render_ai_walkthrough(args, &done) }
    def self.render_ai_enhance(args, &done) = guard(done) { RenderAI.render_ai_enhance(args, &done) }
  end
end
