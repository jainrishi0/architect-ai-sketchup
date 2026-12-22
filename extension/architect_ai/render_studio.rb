require 'json'
require 'fileutils'
autoload :Open3, 'open3' # read on first use, not at every SketchUp start
require 'securerandom'
require 'timeout'

module ArchitectAI
  # Render Studio backend (Coohom-style RENDER page): photo, panorama 360, video, walkthrough and top view, with quality
  # tiers, resolutions to 24K, lighting presets, cameras and post. Engines are found at run time and used best first:
  #   vray     V-Ray for SketchUp (photo / top, to 8K; never started when it is not loaded; no licence is ever accepted here)
  #   cycles   Blender Cycles in the background (everything, panorama included; pictures above 16 MP are rendered in
  #            horizontal bands and joined, so 16K / 18K need no more memory than 4K)
  #   eevee    Blender Eevee in the background (draft tier, no panorama)
  #   viewport SketchUp studio look (shadows + ambient occlusion), the fast tier
  # Jobs run in the background (one at a time): render_start answers at once, render_status shows progress / eta,
  # render_cancel stops it. Results land in <project folder or Documents>/ArchitectAI Renders/<date>/ with a JSON sidecar.
  module RenderStudio
    RES = { '720p' => 720, '1080p' => 1080, '1440p' => 1440, '2k' => 1440, '2160p' => 2160, '4k' => 2160, '4320p' => 4320, '8k' => 4320,
            '16k' => 8640, '18k' => 9720, '24k' => 12_960 }.freeze # 24k = 23040x12960 (298 MP, tiled); 'custom' = give width and height
    ASPECTS = { '16:9' => [16, 9], '4:5' => [4, 5], '4:3' => [4, 3], '1:1' => [1, 1], '9:16' => [9, 16], '2:1' => [2, 1] }.freeze
    TYPES = %w[photo panorama video walkthrough top tour].freeze
    TOUR_MAX = 50
    TOUR_PX = [8192, 4096].freeze # a browser texture
    QUALITIES = %w[fast draft standard high ultra].freeze
    FPS = [24, 25, 30, 50, 60].freeze
    LIGHTING = %w[warm_evening day golden_hour dusk night overcast site_sun].freeze
    ENGINES = %w[viewport eevee cycles vray].freeze
    MAX_PX = 23_040 * 12_960
    FINAL_PX = 20_000_000 # from here (8K: 4320x5400 and up) a still renders in final quality
    FINAL_SAMPLES = 256
    PASSES = %w[depth normal object_index material_index denoise_albedo denoise_normal].freeze
    VIEWPORT_MAX = [8192, 8192].freeze # tested value is written to the caps by the test run (see docs)
    VRAY_MAX_PX = 7680 * 4320
    BAND_PX = 16_000_000
    STILL_SAMPLES = { 'draft' => 24, 'standard' => 96, 'high' => 256, 'ultra' => 640 }.freeze
    VIDEO_SAMPLES = { 'draft' => 12, 'standard' => 24, 'high' => 48, 'ultra' => 96 }.freeze
    VRAY_MINUTES = { 'standard' => 2.0, 'high' => 4.0, 'ultra' => 8.0 }.freeze
    CUTAWAY = /roof|ceiling|terrace.*slab/i.freeze
    EYE_MM = 1600
    # Measured 2026-11-15 round 3 (RTX 3080 Ti, OptiX, tiled, the 2BHK): 4K cycles 96 samples 90 s; 16K 2 samples 265 s; 24K 1 sample 532 s; 1080p frames on the fast tier 1.3-2.1 s (8 samples).
    # (round 2 had: 1080p cycles 12 samples 40.7 s; 15360x8640 cycles 2 samples 524 s; eevee 1080p 38 s; viewport 1080p 3.5 s.)
    # Cycles and Eevee carry a per-megapixel cost that does not depend on samples (metering, denoise, band join, PNG): 'cycles_fixed'.
    # 'cycles_fast' / 'cycles_fast_fixed': the frame-sequence tier (animation render, persistent data, fewer bounces) per MP-sample / per MP of one frame.
    DEFAULT_CAL = { 'cycles' => 0.14, 'cycles_fixed' => 4.5, 'cycles_fast' => 0.05, 'cycles_fast_fixed' => 0.5, 'eevee' => 3.4, 'viewport' => 1.3, 'blender_overhead' => 90.0 }.freeze # s per MP-sample / MP / MP-sample / MP / MP / MP / s
    SUN = { 'warm_evening' => 19.0, 'day' => 11.5, 'golden_hour' => 17.6, 'dusk' => 18.4, 'night' => 21.0, 'overcast' => 12.0 }.freeze # hours, the viewport tier's sun
    SCRIPT = File.join(__dir__, 'render_studio_blender.py')
    # a picture, not a drawing: no edges, profiles, hidden geometry, section marks or axes while the viewport tier writes it
    # (apply_look saves the model's own values and restore_view puts them back)
    CLEAN_STYLE = { 'EdgeDisplayMode' => false, 'DrawSilhouettes' => false, 'DisplayInstanceAxes' => false, 'DrawHiddenGeometry' => false,
                    'DrawHiddenObjects' => false, 'DisplaySectionPlanes' => false, 'DisplaySectionCuts' => false, 'DisplayFog' => false,
                    'DisplayWatermarks' => false, 'DisplayText' => false, 'DisplayDims' => false }.freeze

    def self.model = Sketchup.active_model

    def self.jobs = (@jobs ||= {})

    def self.log(msg) = (Procedural.log(:info, "render studio: #{msg}") rescue nil)

    # the work folder (scene export, job.json, log) goes with the job; ARCHITECT_AI_KEEP_RENDER_WORK=1 keeps it for Blender-only tuning runs
    def self.drop_work(j) = (FileUtils.rm_rf(j['_work']) unless ENV['ARCHITECT_AI_KEEP_RENDER_WORK'])

    # ---- environment ------------------------------------------------------------------------------------------------------
    def self.which(name)
      dirs = ENV['PATH'].to_s.split(File::PATH_SEPARATOR) + [File.join(ENV['LOCALAPPDATA'].to_s, 'Microsoft', 'WinGet', 'Links'), 'C:/ffmpeg/bin']
      dirs.map { |d| File.join(d, "#{name}.exe") }.find { |f| File.file?(f) }
    end

    def self.run(*cmd, secs: 8)
      Timeout.timeout(secs) { HiddenSpawn.capture(*cmd, timeout: secs).first.to_s }
    rescue StandardError
      ''
    end

    def self.env
      @env ||= begin
        blender = (Procedural::Exchange.blender rescue nil)
        ff = ENV['ARCHITECT_AI_FFMPEG'] || which('ffmpeg')
        gpu = run('nvidia-smi', '--query-gpu=name,memory.total', '--format=csv,noheader').lines.first.to_s.strip
        ram = run('powershell', '-NoProfile', '-Command', '(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory', secs: 15).to_f / (1024**3)
        vdir = 'C:/Program Files/Chaos/V-Ray/V-Ray for SketchUp'
        { 'blender' => blender, 'blender_version' => blender && run(blender, '--version').lines.first.to_s.strip,
          'ffmpeg' => ff, 'ffmpeg_version' => ff && run(ff, '-version').lines.first.to_s.strip[0, 40],
          'gpu' => gpu.empty? ? nil : gpu, 'ram_gb' => ram.round(1), 'vray_installed' => File.directory?(vdir) }
      end
    end

    def self.vray_loaded? = (defined?(VRayLights) && VRayLights.available?) ? true : false

    def self.cal_path = File.join(ENV['LOCALAPPDATA'] || Dir.tmpdir, 'ArchitectAI', 'render_calibration.json')

    def self.cal
      # a learned value outside 0.25x..4x of the measured default is a bad sample (a cancelled or pausing run): ignored
      DEFAULT_CAL.merge(JSON.parse(File.read(cal_path)).select { |k, v| DEFAULT_CAL[k] && v.is_a?(Numeric) && v.between?(DEFAULT_CAL[k] * 0.25, DEFAULT_CAL[k] * 4) })
    rescue StandardError
      DEFAULT_CAL.dup
    end

    def self.learn(key, value)
      return unless value.is_a?(Numeric) && value.between?(DEFAULT_CAL[key] * 0.25, DEFAULT_CAL[key] * 4)

      c = cal
      c[key] = (c[key] * 0.4 + value * 0.6).round(5)
      FileUtils.mkdir_p(File.dirname(cal_path))
      File.write(cal_path, JSON.pretty_generate(c))
    rescue StandardError
      nil
    end

    def self.root(folder = nil)
      base = folder || (model.path.to_s.empty? ? File.join(ENV['USERPROFILE'] || Dir.home, 'Documents') : File.dirname(model.path))
      File.join(base, 'ArchitectAI Renders')
    end

    # ---- settings -------------------------------------------------------------------------------------------------------------
    class Refused < StandardError; end

    def self.dims(type, s)
      if s['width'] && s['height']
        w, h = s['width'].to_i, s['height'].to_i
      else
        r = RES[s['resolution'].to_s.downcase] or raise Refused, "Unknown resolution #{s['resolution'].inspect}; use one of 720p, 1080p, 1440p (2k), 2160p (4k), 4320p (8k), 16k, 18k, 24k or give width and height (resolution custom)"
        pano = %w[panorama tour].include?(type)
        r = 8640 if pano && r * r * 2 > MAX_PX * 1.001
        a, b = pano ? [2, 1] : (ASPECTS[s['aspect'].to_s] || ASPECTS['16:9'])
        w, h = a >= b ? [(r * a / b.to_f).round, r] : [r, (r * b / a.to_f).round]
        w, h = [r * 2, r] if pano
      end
      w += w % 2
      h += h % 2
      raise Refused, "Size #{w}x#{h} is not valid" if w < 64 || h < 64
      raise Refused, "Size #{w}x#{h} is above 24K (23040x12960); no engine here goes higher" if w * h > MAX_PX * 1.001
      raise Refused, "A panorama must be 2:1 (got #{w}x#{h})" if %w[panorama tour].include?(type) && (w - 2 * h).abs > 2

      [w, h]
    end

    def self.normalize(type, s)
      raise Refused, "Unknown type #{type.inspect}; use #{TYPES.join(', ')}" unless TYPES.include?(type)

      s = (s || {}).transform_keys(&:to_s)
      q = (s['quality'] || 'standard').to_s
      raise Refused, "Unknown quality #{q.inspect}; use #{QUALITIES.join(', ')}" unless QUALITIES.include?(q)

      eng = s['engine'].to_s.empty? || s['engine'] == 'auto' ? nil : s['engine'].to_s
      raise Refused, "Unknown engine #{eng.inspect}; use auto, #{ENGINES.join(', ')}" if eng && !ENGINES.include?(eng)

      s = s.merge('width' => TOUR_PX[0] / 2, 'height' => TOUR_PX[1] / 2) if false
      s = s.merge('width' => 4096, 'height' => 2048) if type == 'tour' && !s['resolution'] && !s['width']
      w, h = dims(type, s)
      raise Refused, "Tour panoramas are limited to #{TOUR_PX.join('x')} (a browser texture); #{w}x#{h} is above it" if type == 'tour' && (w > TOUR_PX[0] || h > TOUR_PX[1])
      room_cam = s['camera'].is_a?(Hash) && (s['camera'].transform_keys(&:to_s)['source'].to_s == 'room' || s['camera'].transform_keys(&:to_s)['auto_interior'] == true)
      light = (s['lighting'] || (room_cam ? 'warm_evening' : 'day')) # a room's own photo is a warm evening unless asked otherwise
      light = { 'mode' => light } if light.is_a?(String)
      light = light.transform_keys(&:to_s)
      raise Refused, "Unknown lighting #{light['mode'].inspect}; use #{LIGHTING.join(', ')}" unless LIGHTING.include?(light['mode'])

      %w[sun_strength sky_strength interior_gain].each do |k| # multipliers on the sun lamp, the sky and the room's lamps (1 = as the preset)
        next unless light.key?(k) && !light[k].nil?

        v = Float(light[k]) rescue raise(Refused, "lighting.#{k} must be a number (a multiplier, 1 = the preset)")
        raise Refused, "lighting.#{k} must be between 0 and 10" unless v.between?(0, 10)

        light[k] = v
      end
      passes = Array(s['passes']).map(&:to_s)
      raise Refused, "Unknown pass #{(passes - PASSES).first.inspect}; use #{PASSES.join(', ')}" unless (passes - PASSES).empty?

      tile_mp = s['tile_mp'] ? s['tile_mp'].to_f : nil
      raise Refused, 'tile_mp (megapixels per tile) must be between 0.2 and 80' if tile_mp && !tile_mp.between?(0.2, 80)

      video = %w[video walkthrough].include?(type)
      fps = (s['fps'] || 24).to_i
      raise Refused, "fps must be one of #{FPS.join(', ')}" if video && !FPS.include?(fps)

      dur = s['duration'] || s['duration_s']
      dur = dur.to_f if dur
      path = s.dig('camera', 'path') || s.dig('camera', :path)
      if video && dur.nil? && path.is_a?(Array) && path.size >= 2 && path.all? { |p| p.is_a?(Hash) && (p['t'] || p[:t]) } # a timed path sets its own length
        ts = path.map { |p| (p['t'] || p[:t]).to_f }
        dur = (ts.max - ts.min).round(3) if ts.max > ts.min
      end
      raise Refused, 'duration must be between 1 and 600 seconds' if video && dur && !dur.between?(1, 600)

      cam = (s['camera'] || {}).transform_keys(&:to_s)
      post = (s['post'] || {}).transform_keys(&:to_s)
      fast = s['fast'] == true
      samples = s['samples'] ? s['samples'].to_i : (fast && video ? 8 : (video ? VIDEO_SAMPLES : STILL_SAMPLES)[q == 'fast' ? 'draft' : q])
      # final quality (stills): at least 256 samples, a tight noise threshold and extra micro-detail on every picture finish, so a very large
      # picture (8K to 24K) stays sharp where the 1K library maps run out; automatic from 33 MP, or asked with settings.final_quality
      final = !video && !%w[panorama tour].include?(type) && (s['final_quality'] == true || w * h >= FINAL_PX)
      samples = [samples, FINAL_SAMPLES].max if final && !s['samples']
      { 'type' => type, 'quality' => q, 'engine_request' => eng, 'width' => w, 'height' => h, 'fps' => video ? fps : nil,
        'duration_s' => dur, 'lighting' => light, 'camera' => cam, 'post' => post, 'samples' => samples,
        'folder' => s['folder'], 'jpeg' => s['jpeg'] == true, 'tour' => { 'rooms' => s['rooms'], 'cameras' => s['cameras'], 'start' => s['start'], 'music' => s['music'] },
        'camera_used' => nil, 'name' => s['name'], 'top_mode' => (s['top_mode'] || 'plan').to_s, 'keep_frames' => s['keep_frames'] == true,
        'vray_minutes' => (s['vray_minutes'] || VRAY_MINUTES[q] || 2.0).to_f, 'passes' => passes, 'exr' => s['exr'] == true, 'fast' => fast, 'tile_mp' => tile_mp, 'final_quality' => final,
        # optional, off by default: 4x Real-ESRGAN (portable ncnn-vulkan) after a finished still; ignored when the tool is not installed
        'upscale_x4' => !video && s['upscale_x4'] == true && upscale_tool }
    end

    # ---- engines: who can do what ---------------------------------------------------------------------------------------------
    # [true] or [false, reason]
    def self.can?(engine, cfg)
      type, w, h = cfg.values_at('type', 'width', 'height')
      type = 'panorama' if type == 'tour'
      px = w * h
      e = env
      case engine
      when 'viewport'
        return [false, 'The viewport cannot make a 360 panorama'] if type == 'panorama'
        return [false, "The viewport tier is limited to #{VIEWPORT_MAX.join('x')} (SketchUp image export); #{w}x#{h} is above it"] if w > VIEWPORT_MAX[0] || h > VIEWPORT_MAX[1]
      when 'eevee'
        return [false, 'Blender is not installed'] unless e['blender']
        return [false, 'Eevee has no panoramic camera: use Cycles'] if type == 'panorama'
      when 'cycles'
        return [false, 'Blender is not installed'] unless e['blender']
        return [false, "Not enough memory for #{w}x#{h}: the joined picture needs about #{(px * 6 / 1e6).round} MB, this PC has #{e['ram_gb']} GB"] if e['ram_gb'].to_f.positive? && px * 6 / 1e9 > e['ram_gb'] * 0.5
      when 'vray'
        return [false, 'V-Ray is off by default (a V-Ray start can hang SketchUp); set ARCHITECT_AI_VRAY=1 to allow it, or use ARCHITECT AI Render'] unless ENV['ARCHITECT_AI_VRAY'] == '1'
        return [false, 'V-Ray for SketchUp is not installed'] unless e['vray_installed']
        return [false, 'V-Ray is installed but not loaded in SketchUp (it is loaded with its extension; ARCHITECT AI never starts a trial or accepts a licence)'] unless vray_loaded?
        return [false, 'V-Ray renders stills only here (photo and top view)'] unless %w[photo top].include?(type)
        return [false, "V-Ray is used to 8K (7680x4320) here; #{w}x#{h} is above it (Cycles joins bands up to 18K)"] if px > VRAY_MAX_PX
      else
        return [false, "Unknown engine #{engine}"]
      end
      [true]
    end

    # ARCHITECT AI Render (Blender Cycles on the local GPU, built in) is the default engine; V-Ray is only used when asked for by name.
    ORDER = { 'fast' => %w[viewport], 'draft' => %w[cycles eevee], 'standard' => %w[cycles], 'high' => %w[cycles], 'ultra' => %w[cycles] }.freeze

    # The engine for this job: the requested one if it can do it, else the first of the tier's list that can.
    def self.pick(cfg)
      want = cfg['engine_request']
      if want
        ok, why = can?(want, cfg)
        raise Refused, "#{want} cannot render this: #{why}" unless ok

        return [want, []]
      end
      notes = []
      list = ORDER[cfg['quality']] + (cfg['quality'] == 'fast' ? [] : [])
      list.each do |en|
        ok, why = can?(en, cfg)
        return [en, notes] if ok

        notes << "#{en}: #{why}"
      end
      if cfg['quality'] == 'fast' && cfg['type'] == 'panorama'
        ok, = can?('cycles', cfg)
        return ['cycles', notes + ['fast tier has no panorama: Cycles at draft samples is used instead']] if ok
      end
      raise Refused, "No engine can render this at #{cfg['quality']}: #{notes.join('; ')}"
    end

    def self.frames_of(cfg)
      return 1 unless cfg['fps']

      ((cfg['duration_s'] || 10.0) * cfg['fps']).round
    end

    def self.bands_of(cfg) = [(cfg['width'] * cfg['height'] / BAND_PX.to_f).ceil, 1].max

    def self.estimate_seconds(engine, cfg)
      c = cal
      mp = cfg['width'] * cfg['height'] / 1e6
      n = frames_of(cfg)
      case engine
      when 'viewport' then n * (0.8 + mp * c['viewport'])
      when 'eevee' then c['blender_overhead'] + n * (1.0 + mp * c['eevee'])
      when 'cycles'
        if cfg['fps'] && (cfg['fast'] || cfg['samples'] <= 32) # frame sequence: one animation render, frames cost the render alone
          c['blender_overhead'] + n * mp * (cfg['samples'] * c['cycles_fast'] + c['cycles_fast_fixed'])
        else
          c['blender_overhead'] + n * ((cfg['fps'] ? 5.0 : 0.0) + mp * (cfg['samples'] * c['cycles'] + c['cycles_fixed']))
        end
      else 60 + cfg['vray_minutes'] * 60
      end
    end

    def self.human(sec)
      sec = sec.round
      sec < 90 ? "#{sec} s" : (sec < 5400 ? "#{(sec / 60.0).round} min" : format('%.1f h', sec / 3600.0))
    end

    def self.estimate(args, &done)
      cfg = normalize(args['type'].to_s, args['settings'])
      cfg['duration_s'] ||= default_duration(cfg)
      engine, notes = pick(cfg.merge('type' => cfg['type'] == 'tour' ? 'panorama' : cfg['type']))
      sec = estimate_seconds(engine, cfg)
      sec *= tour_cameras(cfg).size if cfg['type'] == 'tour'
      mp = cfg['width'] * cfg['height'] / 1e6
      data = { 'engine' => engine, 'width' => cfg['width'], 'height' => cfg['height'], 'megapixels' => mp.round(2), 'frames' => frames_of(cfg),
               'fps' => cfg['fps'], 'duration_s' => cfg['duration_s'], 'samples' => cfg['samples'], 'bands' => engine == 'cycles' || engine == 'eevee' ? bands_of(cfg) : 1,
               'final_quality' => cfg['final_quality'] ? true : false, 'seconds' => sec.round, 'human' => human(sec), 'memory_mb' => (cfg['width'] * cfg['height'] * 6 / 1e6).round,
               'notes' => notes, 'calibrated' => File.file?(cal_path) }
      data['warning'] = 'Estimate is long; it can be cancelled any time' if sec > 3600
      done.call(true, "#{cfg['width']}x#{cfg['height']} #{cfg['type']} with #{engine}: about #{human(sec)}", data)
    rescue Refused => e
      done.call(false, e.message, 'refused' => true)
    end

    def self.render_estimate(args, &done) = estimate(args, &done)

    def self.default_duration(cfg)
      return nil unless cfg['fps']

      if cfg['type'] == 'walkthrough'
        r = walk_route
        r ? [[(r['length_m'] / 1.0).round, 10].max, 600].min.to_f : 20.0 # about 1 m/s: a house walk
      else
        [(scene_cameras.size - 1) * 4.0, 8.0].max
      end
    rescue StandardError
      20.0
    end

    def self.render_caps(_args, &done)
      e = env
      all = { '720p' => 720, '1080p' => 1080, '1440p' => 1440, '2160p' => 2160, '4320p' => 4320, '16k' => 8640, '18k' => 9720, '24k' => 12_960 }
      reach = {}
      ENGINES.each do |en|
        reach[en] = all.keys.select do |r|
          w, h = dims('photo', 'resolution' => r)
          can?(en, { 'type' => 'photo', 'width' => w, 'height' => h })[0]
        end
      end
      eng = lambda do |name, ok, why, extra = {}|
        { 'name' => name, 'available' => ok, 'reason' => ok ? nil : why, 'resolutions' => reach[name],
          'types' => name == 'vray' ? %w[photo top] : (name == 'cycles' ? TYPES : (name == 'eevee' ? %w[photo video walkthrough top] : %w[photo video walkthrough top])) }.merge(extra)
      end
      engines = [
        eng.call('vray', reach['vray'].any?, can?('vray', { 'type' => 'photo', 'width' => 1920, 'height' => 1080 })[1],
                 'installed' => e['vray_installed'], 'loaded' => vray_loaded?, 'licence' => 'not checked here: V-Ray reports a licence problem when a render starts; it is never accepted or started for you', 'max' => '7680x4320'),
        eng.call('cycles', !e['blender'].nil?, 'Blender is not installed', 'version' => e['blender_version'], 'device' => e['gpu'] ? "GPU (#{e['gpu']})" : 'CPU',
                 'bands_above_px' => BAND_PX, 'max' => '23040x12960', 'tiles' => 'overlapping tiles sized by the free video memory, feathered and seam-checked', 'passes' => PASSES, 'exr' => true,
                 'fast' => 'frame sequences: settings.fast true (8 samples, animation render, persistent data)', 'pause_resume' => 'render_cancel {id, pause: true}; render_start {resume: id}'),
        eng.call('eevee', !e['blender'].nil?, 'Blender is not installed', 'version' => e['blender_version']),
        eng.call('viewport', true, nil, 'max' => VIEWPORT_MAX.join('x'), 'look' => 'studio: shadows + ambient occlusion')
      ]
      res = all.keys.to_h { |r| [r, dims('photo', 'resolution' => r)] }
      done.call(true, "Engines: #{engines.select { |x| x['available'] }.map { |x| x['name'] }.join(', ')}",
                'engines' => engines, 'types' => TYPES, 'qualities' => QUALITIES, 'resolutions' => res,
                'panorama_resolutions' => all.keys.to_h { |r| [r, dims('panorama', 'resolution' => r)] },
                'aspects' => ASPECTS.keys, 'fps' => FPS, 'lighting' => LIGHTING,
                'quality_engines' => ORDER, 'samples' => { 'still' => STILL_SAMPLES, 'video' => VIDEO_SAMPLES },
                'ffmpeg' => e['ffmpeg'] && { 'path' => e['ffmpeg'], 'version' => e['ffmpeg_version'] },
                'gpu' => e['gpu'], 'ram_gb' => e['ram_gb'], 'root' => root, 'busy' => active&.fetch('id'),
                'post' => { 'exposure' => 'stops, -3..3', 'white_balance_k' => '2000..10000', 'contrast' => '-1..1', 'bloom' => '0..1', 'denoise' => 'true/false' },
                'lighting_knobs' => { 'sun_strength' => '0..10, multiplier (1 = preset)', 'sky_strength' => '0..10', 'interior_gain' => '0..10, the room lamps', 'date_time' => 'site_sun with lighting.date YYYY-MM-DD and lighting.time HH:MM (local)' },
                'camera' => { 'path' => '[{eye mm, target mm, fov | lens, t}] for video / walkthrough', 'source' => 'current | scene | room | custom', 'eye_height_mm' => EYE_MM, 'fov' => 'horizontal degrees', 'focal_mm' => '35 mm equivalent', 'two_point' => 'true/false' })
    end

    # ---- cameras --------------------------------------------------------------------------------------------------------------
    def self.mm(p) = p.to_a.map { |v| v.to_mm.round(1) }

    def self.hfov_of(cam)
      return cam.fov if !cam.fov_is_height?

      v = model.active_view
      (2 * Math.atan(Math.tan(cam.fov.degrees / 2) * v.vpwidth.to_f / v.vpheight)).radians
    end

    def self.cam_rec(name, cam)
      v = model.active_view
      persp = cam.perspective?
      { 'name' => name, 'eye' => mm(cam.eye), 'target' => mm(cam.target), 'hfov' => persp ? hfov_of(cam).round(2) : nil, 'perspective' => persp,
        # SketchUp keeps the VERTICAL field of view when it writes a picture of another shape than the viewport; a render of the same
        # view must too (hfov alone re-derived a wider vertical angle for a portrait picture: the render showed far more than the viewport)
        'vfov' => persp && cam.fov_is_height? ? cam.fov.round(3) : nil,
        'height_mm' => persp ? nil : cam.height.to_mm.round, 'aspect' => (v.vpwidth.to_f / v.vpheight).round(3) }
    end

    def self.scene_cameras = model.pages.map { |p| cam_rec(p.name, p.camera) }

    def self.hide_tags(rx)
      hid = model.layers.select { |l| l.name =~ rx && l.visible? }
      hid.each { |l| l.visible = false }
      hid
    end

    def self.room_cameras(house = House.find, heroes: true)
      return [] unless house

      views = House.read(house, 'views', [])
      rooms = House.read(house, 'rooms', [])
      levels = House.read(house, 'storeys', [])
      out = []
      rooms.each do |r|
        o = Array(r['outline'])
        v = views.find { |x| x['name'].to_s.downcase.include?(r['name'].to_s.downcase) && !r['name'].to_s.empty? } ||
            views.find { |x| x['room_id'] == r['id'] || x['room'] == r['id'] }
        z = (levels.find { |l| l['name'] == r['storey'] } || {})['z'] || 0
        if v
          cx, cy = o.empty? ? [v['eye'][0], v['eye'][1]] : [o.sum { |q| q[0] } / o.size.to_f, o.sum { |q| q[1] } / o.size.to_f]
          out << { 'id' => r['id'], 'name' => r['name'] || r['type'], 'type' => r['type'], 'storey' => r['storey'], 'centre' => [cx.round, cy.round, z + EYE_MM], 'outline' => o, 'eye' => v['eye'], 'target' => v['target'],
                   'hfov' => v['fov'] || 60, 'source' => 'house_views' }
        elsif o.size >= 3
          cx, cy = o.sum { |p| p[0] } / o.size.to_f, o.sum { |p| p[1] } / o.size.to_f
          far = o.max_by { |p| Math.hypot(p[0] - cx, p[1] - cy) } # the corner farthest from the middle: the widest view
          d = Math.hypot(far[0] - cx, far[1] - cy)
          k = d > 1 ? 350.0 / d : 0
          out << { 'id' => r['id'], 'name' => r['name'] || r['type'], 'type' => r['type'], 'storey' => r['storey'], 'centre' => [cx.round, cy.round, z + EYE_MM], 'outline' => o,
                   'eye' => [(far[0] + (cx - far[0]) * k).round, (far[1] + (cy - far[1]) * k).round, z + EYE_MM],
                   'target' => [cx.round, cy.round, z + 1000], 'hfov' => 70, 'source' => 'auto_corner' }
        end
      end
      out.each do |c| # a planned composed view replaces the plain corner camera
        h = heroes ? hero_cache[c['id']] : nil
        next unless h && h['eye'] && !h['none']

        c.update('eye' => h['eye'], 'target' => h['target'], 'hfov' => h['hfov'], 'focal_mm' => h['focal_mm'], 'two_point' => true, 'source' => 'hero', 'score' => h['score'])
      end
      out
    end

    # Rooms in plan order with the doors between them (the house's own walkthrough record), as a route through the doors.
    def self.walk_route(house = House.find)
      return nil unless house

      w = House.read(house, 'views_extra', []).find { |v| v['kind'] == 'walkthrough' }
      return nil unless w && w['path'].is_a?(Array) && w['path'].size >= 3

      key = ->(p) { [p[0].round, p[1].round] }
      pts = w['path']
      parent = {}
      legs = pts[1..].each_slice(3).select { |s| s.size == 3 && s[1] != s[2] }
      legs.each { |a, d, b| parent[key.call(b)] = [key.call(a), d] unless parent.key?(key.call(b)) }
      centre = {}
      pts.each { |p| centre[key.call(p)] = p }
      up = lambda do |k|
        c = [k]
        c << parent[c.last][0] while parent[c.last] && c.size < 100
        c
      end
      cur = key.call(pts[0])
      route = [pts[0]]
      doors = []
      names = w['rooms'] || []
      legs.each do |a, d, b|
        ka = key.call(a)
        unless ka == cur # go back through the doors already used, never through a wall
          cu, ca = up.call(cur), up.call(ka)
          common = (cu & ca).first
          next unless common

          cu[0...cu.index(common)].each { |k| doors << route.size; route << parent[k][1]; route << centre[parent[k][0]] }
          ca[0...ca.index(common)].reverse.each { |k| doors << route.size; route << parent[k][1]; route << centre[k] }
        end
        doors << route.size
        route << d << b
        cur = key.call(b)
      end
      len = route.each_cons(2).sum { |p, q| Math.hypot(q[0] - p[0], q[1] - p[1]) } / 1000.0
      { 'points' => route, 'legs' => legs, 'doors' => doors, 'rooms' => names, 'length_m' => len.round(1), 'eye_mm' => w['eye_mm'] || EYE_MM }
    end

    def self.chaikin(pts, times = 2)
      times.times do
        n = [pts.first]
        pts.each_cons(2) do |p, q|
          n << p.each_index.map { |i| p[i] * 0.75 + q[i] * 0.25 } << p.each_index.map { |i| p[i] * 0.25 + q[i] * 0.75 }
        end
        n << pts.last
        pts = n
      end
      pts
    end

    # n points evenly spaced along the polyline (by length); ease: gentle start and stop.
    def self.resample(pts, n, ease: true)
      cum = [0.0]
      pts.each_cons(2) { |p, q| cum << cum.last + Math.sqrt(p.each_index.sum { |i| (q[i] - p[i])**2 }) }
      total = cum.last
      return [pts.first] * n if total <= 0

      (0...n).map do |i|
        u = n == 1 ? 0.0 : i / (n - 1.0)
        u += 0.15 * (u * u * (3 - 2 * u) - u) if ease
        s = u * total
        j = (1...cum.size).find { |x| cum[x] >= s } || cum.size - 1
        t = (s - cum[j - 1]) / [cum[j] - cum[j - 1], 1e-9].max
        pts[j - 1].each_index.map { |k| pts[j - 1][k] + (pts[j][k] - pts[j - 1][k]) * t }
      end
    end

    # Per-frame poses (mm) along the house walk: eye on the smoothed route at eye height, target a little ahead, its direction
    # averaged over ~0.7 s so the camera turns into a corner instead of snapping.
    def self.walk_frames(route, n, fps, eye_mm)
      path = chaikin(route['points'].map { |p| [p[0].to_f, p[1].to_f, eye_mm.to_f] }, 2)
      eyes = resample(path, n)
      ahead = [(fps * 0.5).round, 2].max
      dirs = eyes.each_index.map do |i|
        j = [i + ahead, n - 1].min
        a, b = j > i ? [eyes[i], eyes[j]] : [eyes[[i - ahead, 0].max], eyes[i]]
        d = [b[0] - a[0], b[1] - a[1]]
        l = Math.hypot(*d)
        l > 1e-6 ? [d[0] / l, d[1] / l] : [0.0, 1.0]
      end
      w = [(fps * 0.7).round, 2].max # the heading averaged over the frames either side: it turns into a corner, not snaps
      eyes.each_with_index.map do |e, i|
        lo, hi = [i - w, 0].max, [i + w, n - 1].min
        dx, dy = (lo..hi).sum { |k| dirs[k][0] }, (lo..hi).sum { |k| dirs[k][1] }
        l = Math.hypot(dx, dy)
        dx, dy = l > 1e-6 ? [dx / l, dy / l] : dirs[i]
        { 'eye' => e, 'target' => [e[0] + dx * 2500.0, e[1] + dy * 2500.0, e[2] - 120] }
      end
    end

    # Camera path over saved scenes: eye and target each follow a smooth curve through the scenes in order.
    def self.scene_frames(cams, n)
      eyes = resample(catmull(cams.map { |c| c['eye'].map(&:to_f) }), n)
      tgts = resample(catmull(cams.map { |c| c['target'].map(&:to_f) }), n)
      eyes.each_index.map { |i| { 'eye' => eyes[i], 'target' => tgts[i] } }
    end

    def self.catmull(pts, per = 24)
      return pts if pts.size < 3

      out = []
      p = [pts.first] + pts + [pts.last]
      (1...p.size - 2).each do |i|
        (0...per).each do |s|
          t = s / per.to_f
          out << p[i].each_index.map do |k|
            0.5 * ((2 * p[i][k]) + (-p[i - 1][k] + p[i + 1][k]) * t + (2 * p[i - 1][k] - 5 * p[i][k] + 4 * p[i + 1][k] - p[i + 2][k]) * t * t +
                   (-p[i - 1][k] + 3 * p[i][k] - 3 * p[i + 1][k] + p[i + 2][k]) * t**3)
          end
        end
      end
      out << pts.last
    end

    def self.render_cameras(_args, &done)
      house = House.find
      v = model.active_view
      cur = cam_rec('current_view', v.camera)
      route = walk_route(house)
      data = { 'current' => cur, 'scenes' => scene_cameras, 'rooms' => room_cameras(house), 'eye_height_mm' => EYE_MM,
               'house_bounds_mm' => house && [mm(house.bounds.min), mm(house.bounds.max)] }
      if route
        sm = chaikin(route['points'].map { |p| [p[0].to_f, p[1].to_f, EYE_MM.to_f] }, 2)
        data['walkthrough'] = { 'available' => true, 'rooms' => route['rooms'], 'length_m' => route['length_m'], 'door_indexes' => route['doors'],
                                'points_mm' => route['points'].map { |p| p.map { |x| x.round } },
                                'preview_mm' => resample(sm, [(route['length_m'] * 1000 / 400).round, 8].max, ease: false).map { |p| p.map(&:round) },
                                'default_duration_s' => default_duration({ 'type' => 'walkthrough', 'fps' => 24 }) }
      else
        data['walkthrough'] = { 'available' => false, 'reason' => house ? 'This house has no walkthrough path (build it with house_build)' : 'No house in the model' }
      end
      # the SketchUp view is a poor default when it is not inside a room (an aerial view of the house): the composed view of the main room is
      eye = v.camera.eye
      inside = data['rooms'].any? { |r| pip2([eye.x.to_mm, eye.y.to_mm], r['outline']) } && eye.z.to_mm < 4500
      main_room = data['rooms'].find { |r| r['type'].to_s =~ /living|drawing/i } || data['rooms'].find { |r| r['type'].to_s =~ /bed/i } || data['rooms'].first
      data['current_view_poor'] = !inside && !main_room.nil?
      data['default_camera'] = "room:#{main_room['id']}" if data['current_view_poor']
      data['auto_interior'] = data['rooms'].empty? && interior_hint?(model) # no room records (not an AI house): Blender composes a view inside the furnished room from the geometry
      done.call(true, "#{data['scenes'].size} scenes, #{data['rooms'].size} room cameras#{route ? ", walkthrough #{route['length_m']} m" : ''}", data)
      plan_heroes([]) { |_ok| nil } if house && !data['rooms'].empty? # the composed views are planned in the background, so a render of a room starts at once
    end

    # ---- composed room views (ai/render_ai.py plan_hero): the hero piece whole, nothing in the lens, wide lens, eye 1.3 m, verticals straight ----
    FURNITURE_TAGS = ['AI Furniture', 'AI Decor', 'AI Joinery', 'AI Soft furnishings', 'AI Sanitary'].freeze
    OPENING_TAGS = ['AI Doors', 'AI Windows'].freeze

    def self.hero_cache = (@hero_cache ||= {})

    # true when the model holds furniture of a room (a bed, sofa, wardrobe, dining table...) in its groups or components, down three levels
    def self.interior_hint?(model, ents = nil, depth = 0)
      (ents || model.entities).each do |e|
        next unless e.respond_to?(:name)

        nm = e.name.to_s
        nm = e.definition.name.to_s if nm.empty? && e.respond_to?(:definition)
        return true if nm =~ /(bed|sofa|wardrobe|dining|sanitary)|bed_base/i
        next if depth >= 3

        kids = e.respond_to?(:definition) ? e.definition.entities : (e.respond_to?(:entities) ? e.entities : nil)
        return true if kids && interior_hint?(model, kids, depth + 1)
      end
      false
    end

    # Every furniture piece, door and window of the house as { 'name', 'tag', 'min', 'max' } in world mm (the groups of the storeys, rooms and shell).
    def self.house_items(house = House.find)
      out = []
      return out unless house

      walk = lambda do |ents, tr|
        ents.each do |e|
          next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)

          tag = e.layer.name.to_s
          sub = e.respond_to?(:definition) ? e.definition.entities : e.entities
          if FURNITURE_TAGS.include?(tag) || OPENING_TAGS.include?(tag)
            b = e.bounds
            pts = (0..7).map { |i| b.corner(i).transform(tr) }
            nm = e.name.to_s.empty? && e.respond_to?(:definition) ? e.definition.name : e.name
            out << { 'name' => nm.to_s, 'tag' => tag, 'min' => [pts.map(&:x).min, pts.map(&:y).min, pts.map(&:z).min].map { |v| v.to_mm.round }, 'max' => [pts.map(&:x).max, pts.map(&:y).max, pts.map(&:z).max].map { |v| v.to_mm.round } }
          elsif tag.start_with?('AI Storey', 'AI Room', 'AI Shell')
            walk.call(sub, tr * e.transformation)
          end
        end
      end
      walk.call(house.entities, house.transformation)
      out
    end

    def self.pip2(pt, poly)
      inside = false
      poly.each_with_index do |a, i|
        b = poly[i - 1]
        inside = !inside if (a[1] > pt[1]) != (b[1] > pt[1]) && pt[0] < (b[0] - a[0]) * (pt[1] - a[1]) / (b[1] - a[1]).to_f + a[0]
      end
      inside
    end

    # The planner's request for rooms (records of room_cameras): furniture inside each outline, the doors and windows of the house.
    def self.hero_request(rooms, items)
      ctr = ->(i) { [(i['min'][0] + i['max'][0]) / 2.0, (i['min'][1] + i['max'][1]) / 2.0, (i['min'][2] + i['max'][2]) / 2.0] }
      rr = rooms.map do |r|
        xs, ys = r['outline'].map { |p| p[0] }, r['outline'].map { |p| p[1] }
        fur = items.select { |i| FURNITURE_TAGS.include?(i['tag']) && pip2(ctr.call(i), r['outline']) && (i['max'][0] - i['min'][0]) < (xs.max - xs.min) * 1.1 && (i['max'][1] - i['min'][1]) < (ys.max - ys.min) * 1.1 }
        { 'id' => r['id'], 'name' => r['name'], 'type' => r['type'], 'outline' => r['outline'], 'z' => r['centre'][2] - EYE_MM,
          'furniture' => fur.map { |i| { 'name' => i['name'], 'min' => i['min'], 'max' => i['max'] } } }
      end
      { 'rooms' => rr, 'windows' => items.select { |i| i['tag'] == 'AI Windows' }.map { |i| ctr.call(i).map(&:round) },
        'doors' => items.select { |i| i['tag'] == 'AI Doors' }.map { |i| ctr.call(i).map(&:round) } }
    end

    def self.hero_fp(r) = [r['outline'], (r['furniture'] || []).map { |f| [f['name'], f['min'], f['max']] }].hash

    # Plans (in the background, one python run) the composed view of each room id; blk.call(true) when the cache is filled. A failed plan is
    # remembered as "none" for this furniture, so the old room camera is used and the plan is not asked again.
    def self.plan_heroes(room_ids, &blk)
      house = House.find
      rooms = house ? room_cameras(house, heroes: false) : []
      want = room_ids.empty? ? rooms : rooms.select { |r| room_ids.any? { |w| r['id'].to_s == w.to_s || r['name'].to_s.casecmp(w.to_s).zero? } }
      req = hero_request(want, house_items(house))
      todo = req['rooms'].reject { |r| (hero_cache[r['id']] || {})['fp'] == hero_fp(r) }
      return blk.call(true) if todo.empty?

      fps = todo.to_h { |r| [r['id'], hero_fp(r)] }
      RenderAI.py('plan', req.merge('rooms' => todo)) do |res|
        (res['rooms'] || []).each do |pr|
          h = pr['hero']
          hero_cache[pr['id']] = (h && h['eye'] ? h.merge('fp' => fps[pr['id']]) : { 'none' => true, 'fp' => fps[pr['id']] })
        end
        todo.each { |r| hero_cache[r['id']] ||= { 'none' => true, 'fp' => fps[r['id']] } }
        log("hero views planned for #{todo.size} room(s)#{res['error'] ? ": #{res['error']}" : ''}")
        blk.call(!res['error'])
      end
    rescue StandardError => e
      log("hero plan: #{e.class}: #{e.message}")
      blk.call(false)
    end

    # Is the composed view of this room ready (planned for the furniture as it is now)?
    def self.hero_fresh?(room_id)
      house = House.find
      return true unless house

      rooms = room_cameras(house, heroes: false)
      r = rooms.find { |x| x['id'].to_s == room_id.to_s || x['name'].to_s.casecmp(room_id.to_s).zero? } or return true
      rq = hero_request([r], house_items(house))['rooms'].first
      (hero_cache[r['id']] || {})['fp'] == hero_fp(rq)
    end

    # The camera of a still, in mm, with the settings' overrides: { 'eye', 'target', 'hfov', 'perspective', 'height_mm', 'name' }
    def self.still_camera(cfg)
      c = cfg['camera']
      src = (c['source'] || (cfg['type'] == 'top' ? 'top' : 'current')).to_s
      base = case src
             when 'scene'
               pg = model.pages.find { |p| p.name == c['scene'] } or raise Refused, "No scene named #{c['scene'].inspect}"
               cam_rec(pg.name, pg.camera)
             when 'room'
               r = room_cameras.find { |x| x['id'].to_s == c['room_id'].to_s || x['name'].to_s.casecmp(c['room_id'].to_s).zero? } or raise Refused, "No room #{c['room_id'].inspect}; see render_cameras"
               { 'name' => r['name'], 'eye' => r['eye'], 'target' => r['target'], 'hfov' => r['hfov'], 'perspective' => true, 'two_point' => r['two_point'] }
             when 'custom'
               raise Refused, 'camera.eye and camera.target (mm) are needed for a custom camera' unless c['eye'] && c['target']

               { 'name' => 'custom', 'eye' => c['eye'].map(&:to_f), 'target' => c['target'].map(&:to_f), 'hfov' => 60, 'perspective' => true }
             when 'top'
               top_camera(cfg)
             else
               cam_rec('current_view', model.active_view.camera)
             end
      base = base.merge('eye' => base['eye'].dup)
      base['eye'][2] = c['eye_height_mm'].to_f if c['eye_height_mm'] && src != 'top'
      base['hfov'] = (2 * Math.atan(18.0 / c['focal_mm'].to_f)).radians if c['focal_mm'] && base['perspective']
      base['hfov'] = c['fov'].to_f if c['fov'] && base['perspective']
      base = base.merge('vfov' => nil) if (c['fov'] || c['focal_mm']) && base['perspective'] # an explicit lens overrides the viewport's
      base['hfov'] ||= 60
      base
    end

    def self.top_camera(cfg)
      house = House.find
      b = house ? house.bounds : model.bounds
      lo, hi = mm(b.min), mm(b.max)
      cx, cy, cz = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2
      asp = cfg['width'].to_f / cfg['height']
      if cfg['top_mode'] == 'plan'
        need = [hi[1] - lo[1], (hi[0] - lo[0]) / asp].max * 1.08
        { 'name' => 'top_plan', 'eye' => [cx, cy, hi[2] + 20_000], 'target' => [cx, cy, cz], 'perspective' => false, 'height_mm' => need.round, 'up_plan' => true }
      else
        d = Math.sqrt((hi[0] - lo[0])**2 + (hi[1] - lo[1])**2)
        eye = [cx - d, cy - d, cz + 1.2 * d]
        ax = model.pages.map { |p| p.name }.find { |n| n =~ /axonometric/i }
        base = { 'name' => 'top_axonometric', 'eye' => eye, 'target' => [cx, cy, cz], 'perspective' => false }
        base['height_mm'] = ortho_fit(base, [lo, hi], asp)
        base['source_scene'] = ax
        base
      end
    end

    # The visible height of an orthographic view that holds the bounds (all 8 corners projected on the view's axes), plus 6 %.
    def self.ortho_fit(cam, b, asp)
      e, t = cam['eye'], cam['target']
      f = [t[0] - e[0], t[1] - e[1], t[2] - e[2]]
      fl = Math.sqrt(f.sum { |x| x * x })
      f = f.map { |x| x / fl }
      r = [f[1], -f[0], 0.0]
      rl = Math.hypot(r[0], r[1])
      r = r.map { |x| x / rl }
      u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
      xs, ys = [], []
      [b[0][0], b[1][0]].product([b[0][1], b[1][1]], [b[0][2], b[1][2]]).each do |p|
        d = [p[0] - t[0], p[1] - t[1], p[2] - t[2]]
        xs << d[0] * r[0] + d[1] * r[1] + d[2] * r[2]
        ys << d[0] * u[0] + d[1] * u[1] + d[2] * u[2]
      end
      ([xs.map(&:abs).max * 2 / asp, ys.map(&:abs).max * 2].max * 1.06).round
    end

    # ---- jobs -----------------------------------------------------------------------------------------------------------------
    def self.active = jobs.values.find { |j| %w[exporting rendering encoding posting].include?(j['status']) }

    def self.public_job(j)
      j.reject { |k, _| k.start_with?('_') }
    end

    def self.render_start(args, &done)
      return render_resume(args, &done) if args['resume'] # render_start resume: <id of a paused frame sequence>

      busy = active
      return done.call(false, "A render is already running (#{busy['id']}); cancel it or wait", 'id' => busy['id']) if busy

      args = from_gallery(args) if args['from']
      type = args['type'].to_s
      cfg = normalize(type, args['settings'])
      cfg['duration_s'] ||= default_duration(cfg)
      return start_tour(args, cfg, &done) if type == 'tour'

      if type == 'photo' && cfg['camera']['source'].to_s == 'room' && !args['_planned'] && !hero_fresh?(cfg['camera']['room_id'])
        return plan_heroes([cfg['camera']['room_id']]) { |_ok| render_start(args.merge('_planned' => true), &done) } # the composed view of this room first (a few seconds)
      end

      engine, notes = pick(cfg)

      id = SecureRandom.hex(4)
      stamp = Time.now
      dir = File.join(root(cfg['folder']), stamp.strftime('%Y-%m-%d'))
      FileUtils.mkdir_p(dir)
      stem = (cfg['name'] || "#{model.title.to_s.empty? ? 'model' : model.title}_#{type}_#{cfg['width']}x#{cfg['height']}_#{stamp.strftime('%H%M%S')}").gsub(/[^\w.\- ]+/, '_')
      video = %w[video walkthrough].include?(type)
      sec = estimate_seconds(engine, cfg)
      j = { 'id' => id, 'type' => type, 'engine' => engine, 'quality' => cfg['quality'], 'status' => 'queued', 'stage' => 'queued', 'progress' => 0.0,
            'width' => cfg['width'], 'height' => cfg['height'], 'fps' => cfg['fps'], 'frames' => frames_of(cfg), 'duration_s' => cfg['duration_s'],
            'estimate_s' => sec.round, 'eta_s' => sec.round, 'started_at' => stamp.to_f, 'notes' => notes,
            'output' => File.join(dir, "#{stem}#{video ? '.mp4' : '.png'}"), 'thumb' => File.join(dir, "#{stem}.thumb.jpg"),
            'sidecar' => File.join(dir, "#{stem}.json"), 'folder' => dir, '_cfg' => cfg, '_work' => File.join(dir, ".work_#{id}") }
      jobs[id] = j
      begin
        case engine
        when 'viewport' then start_viewport(j)
        when 'vray' then start_vray(j)
        else start_blender(j)
        end
      rescue Refused => e
        fail_job(j, e.message)
        return done.call(false, e.message, 'id' => id)
      end
      done.call(true, "Render #{id} started: #{type} #{cfg['width']}x#{cfg['height']} with #{engine}, about #{human(sec)}", public_job(j).merge('estimate_human' => human(sec)))
    rescue Refused => e
      done.call(false, e.message, 'refused' => true)
    end

    def self.fail_job(j, msg)
      j['status'] = 'failed'
      j['stage'] = 'failed'
      j['error'] = msg
      j['finished_at'] = Time.now.to_f
      write_sidecar(j)
      log("job #{j['id']} failed: #{msg}")
    end

    def self.finish_job(j)
      j['status'] = 'done'
      j['stage'] = 'done'
      j['progress'] = 1.0
      j['eta_s'] = 0
      j['finished_at'] = Time.now.to_f
      j['seconds'] = (j['finished_at'] - j['started_at']).round(1)
      j['bytes'] ||= File.size?(j['output'])
      write_sidecar(j)
    end

    def self.write_sidecar(j)
      cfg = j['_cfg']
      side = public_job(j).merge('kind' => 'architectai_render', 'version' => 1, 'settings' => cfg, 'created' => Time.at(j['started_at']).strftime('%Y-%m-%d %H:%M:%S'),
                                 'blender' => env['blender_version'], 'model' => model.title)
      File.write(j['sidecar'], JSON.pretty_generate(side))
    rescue StandardError => e
      log("sidecar: #{e.message}")
    end

    def self.render_status(args, &done)
      j = jobs[args['id'].to_s] or return done.call(false, "No render job #{args['id'].inspect}")

      poll_blender(j) if j['_thr']
      el = (j['finished_at'] || Time.now.to_f) - j['started_at']
      j['elapsed_s'] = el.round(1)
      done.call(true, "#{j['status']}: #{j['stage']} #{(j['progress'] * 100).round}%", public_job(j))
    end

    def self.render_cancel(args, &done)
      j = jobs[args['id'].to_s] or return done.call(false, "No render job #{args['id'].inspect}")
      return render_pause(args, &done) if args['pause'] == true
      return done.call(false, "Render #{j['id']} already #{j['status']}") unless %w[exporting rendering encoding posting queued touring paused].include?(j['status'])

      j['_cancel'] = true
      if j['type'] == 'tour' && j['_sub'] && jobs[j['_sub']]
        j['status'] = 'cancelled'
        render_cancel({ 'id' => j['_sub'] }) { |*| nil }
      end
      if j['_pid']
        HiddenSpawn.kill(j['_pid'], tree: true) # Blender and the ffmpeg under it
      end
      if j['engine'] == 'vray'
        begin
          ::VRay::Context.active&.renderer&.stop
        rescue StandardError
          nil
        end
      end
      j['status'] = 'cancelled'
      j['stage'] = 'cancelled'
      j['finished_at'] = Time.now.to_f
      restore_view(j)
      write_sidecar(j)
      UI.start_timer(2, false) do # the half-made files go once Blender has let go of them (a paused film's frames too)
        drop_work(j)
        FileUtils.rm_rf(j['_job']['frames_dir']) if j['_job'] && j['_job']['frames_dir'] && !ENV['ARCHITECT_AI_KEEP_RENDER_WORK']
      rescue StandardError
        nil
      end
      done.call(true, "Render #{j['id']} cancelled", public_job(j))
    end

    def self.render_gallery(args, &done)
      dir = root(args['folder'])
      rows = Dir.glob(File.join(dir, '*', '*.json')).filter_map do |f|
        s = JSON.parse(File.read(f))
        next unless s['kind'] == 'architectai_render'

        out = s['output']
        s.merge('sidecar' => f, 'exists' => out ? File.file?(out) : false, 'file_bytes' => out && File.size?(out),
                'thumb_exists' => s['thumb'] ? File.file?(s['thumb']) : false, 'is_video' => out.to_s.end_with?('.mp4'))
      rescue StandardError
        nil
      end
      rows.sort_by! { |r| r['created'].to_s }.reverse!
      done.call(true, "#{rows.size} render(s) in #{dir}", 'root' => dir, 'items' => rows)
    end

    def self.render_open(args, &done)
      path = File.expand_path(args['path'].to_s)
      return done.call(false, 'Only files in an ArchitectAI Renders folder can be opened') unless path.tr('\\', '/').include?('/ArchitectAI Renders/') && File.file?(path)

      UI.openURL("file:///#{path.tr('\\', '/')}")
      done.call(true, "Opened #{File.basename(path)}", 'path' => path)
    end

    # ---- one job's camera and frames -------------------------------------------------------------------------------------------
    def self.frames_for(j)
      cfg = j['_cfg']
      n = j['frames']
      c = cfg['camera']
      eye_h = (c['eye_height_mm'] || EYE_MM).to_f
      return path_frames(c['path'], n, j) if c['path']

      if cfg['type'] == 'walkthrough'
        route = walk_route or raise Refused, 'This house has no walkthrough path; build it with house_build first (render_cameras shows what is available)'
        j['route_length_m'] = route['length_m']
        sp = route['length_m'] / cfg['duration_s']
        j['notes'] << "walking speed #{sp.round(1)} m/s (a calm walk is about 1.2): use a longer duration for a slower walk" if sp > 2.0
        walk_frames(route, n, cfg['fps'], eye_h)
      else
        names = Array(c['scenes'])
        cams = names.empty? ? model.pages.select { |p| p.camera.perspective? }.map { |p| cam_rec(p.name, p.camera) } : names.map { |nm| (model.pages.find { |p| p.name == nm } or raise Refused, "No scene #{nm.inspect}").then { |p| cam_rec(p.name, p.camera) } }
        raise Refused, 'A video needs at least 2 perspective scenes (settings.camera.scenes lists their names)' if cams.size < 2

        scene_frames(cams, n)
      end
    end

    # settings.camera.path = [{ eye:[mm], target:[mm], fov (horizontal deg) | lens / focal_mm (35 mm equivalent), t (seconds) }]: a custom walk-through.
    # With a t on every point the points are keyframes (the Blender side resamples them to the frame rate and the length); without,
    # the path is cut into n equal steps along its points.
    def self.path_frames(path, n, j)
      raise Refused, 'camera.path must be a list of at least 2 points {eye, target}' unless path.is_a?(Array) && path.size >= 2

      pts = path.each_with_index.map do |p, i|
        raise Refused, "camera.path[#{i}] must be an object {eye:[x,y,z], target:[x,y,z]} in mm" unless p.is_a?(Hash)

        p = p.transform_keys(&:to_s)
        %w[eye target].each do |k|
          raise Refused, "camera.path[#{i}].#{k} must be [x, y, z] in mm" unless p[k].is_a?(Array) && p[k].size == 3 && p[k].all? { |v| v.is_a?(Numeric) }
        end
        fov = p['fov'] && p['fov'].to_f
        lens = (p['lens'] || p['focal_mm']) && (p['lens'] || p['focal_mm']).to_f
        raise Refused, "camera.path[#{i}].fov must be between 10 and 150 degrees" if fov && !fov.between?(10, 150)
        raise Refused, "camera.path[#{i}].lens must be between 8 and 400 mm" if lens && !lens.between?(8, 400)

        { 'eye' => p['eye'].map(&:to_f), 'target' => p['target'].map(&:to_f), 'fov' => fov, 'lens' => lens, 't' => p['t'] && p['t'].to_f }.compact
      end
      j['notes'] << "custom camera path of #{pts.size} points" if j
      if pts.all? { |q| q['t'] }
        ts = pts.map { |q| q['t'] }
        raise Refused, 'camera.path t values must increase' unless ts.each_cons(2).all? { |a, b| b >= a } && ts.last > ts.first

        return pts
      end
      pos = lambda do |u, key|
        i = [(u * (pts.size - 1)).floor, pts.size - 2].min
        f = u * (pts.size - 1) - i
        pts[i][key].zip(pts[i + 1][key]).map { |a, b| a + (b - a) * f }
      end
      Array.new(n) do |k|
        u = n == 1 ? 0.0 : k.to_f / (n - 1)
        a = pts[[(u * (pts.size - 1)).floor, pts.size - 2].min]
        { 'eye' => pos.call(u, 'eye'), 'target' => pos.call(u, 'target'), 'fov' => a['fov'], 'lens' => a['lens'] }.compact
      end
    end

    def self.hfov_to_vfov(h, w, hh) = (2 * Math.atan(Math.tan(h.degrees / 2) * hh.to_f / w)).radians

    def self.lighting_hash(cfg, sun, interior = false)
      l = cfg['lighting'].dup
      l['night'] = %w[night dusk golden_hour warm_evening].include?(l['mode']) || interior # the model's own lamps are on (always inside a room)
      if l['mode'] == 'site_sun' && l['date'] && l['time'] # the site's sun at a date and local time (Simulation's calibrated shadow time; site_apply_sun's raw offset is not used)
        at = sun_at_local(l['date'], l['time'])
        sun = at if at
      end
      l['sun_elevation'] ||= sun[:elevation] if l['mode'] == 'site_sun' && sun
      l['sun_azimuth'] ||= sun[:rotation] if l['mode'] == 'site_sun' && sun
      l
    end

    # { elevation:, rotation: } of the model's sun on 'YYYY-MM-DD' at local 'HH:MM', by Simulation's method (it finds, once, how SketchUp
    # reads the clock fields of ShadowTime); the model's own shadow time is put back. Nil when it cannot be told.
    def self.sun_at_local(date, time)
      y, mo, d = date.to_s.split('-').map(&:to_i)
      hh, mi = time.to_s.split(':').map(&:to_i)
      return nil unless y && mo && d && hh

      si = model.shadow_info
      saved = si['ShadowTime']
      tz = si['TZOffset'].to_f
      Simulation.calibrate(si, tz)
      s = Simulation.sun_at(si, tz, mo, d, hh, mi || 0)
      s && { elevation: s['alt'].round(2), rotation: s['az'].round(2) }
    rescue StandardError, NameError => e
      log("sun at #{date} #{time}: #{e.message}")
      nil
    ensure
      si['ShadowTime'] = saved if si && saved
    end

    # The sun at the model's own shadow time: elevation and the angle (clockwise from model +Y) the Cycles set-up expects.
    def self.site_sun
      d = model.shadow_info['SunDirection']
      return nil unless d

      { elevation: Math.asin(d.z / d.length).radians.round(2), rotation: (Math.atan2(d.x, d.y).radians % 360).round(2) }
    rescue StandardError
      nil
    end

    # ---- Blender jobs (cycles / eevee) -----------------------------------------------------------------------------------------
    def self.cycles_script
      alt = File.join(File.dirname((Engine.config['engine_dir'] rescue '.')), 'tools', 'blender_cycles.py')
      File.file?(alt) ? alt : File.expand_path('../../tools/blender_cycles.py', __dir__)
    end

    def self.start_blender(j)
      cfg = j['_cfg']
      e = env
      raise Refused, 'Blender is not installed' unless e['blender']

      FileUtils.mkdir_p(j['_work'])
      j['status'] = 'exporting'
      j['stage'] = 'exporting the model'
      video = %w[video walkthrough].include?(cfg['type'])
      cam = video ? nil : still_camera(cfg)
      cfg['camera_used'] = cam
      frames = video ? frames_for(j) : nil
      hid = cfg['type'] == 'top' && cfg['top_mode'] != 'full' ? hide_tags(CUTAWAY) : []
      base = File.join(j['_work'], 'scene')
      begin
        RenderExport.export(model, base, [{ 'name' => 'studio', 'eye' => model.bounds.center, 'target' => model.bounds.center, 'fov' => 50 }])
      ensure
        hid.each { |l| l.visible = true }
      end
      m = ->(p) { p.map { |v| (v / 1000.0).round(4) } }
      aspect = cfg['width'].to_f / cfg['height']
      vfov = ->(h) { hfov_to_vfov(h, cfg['width'], cfg['height']).round(3) }
      cams = cam ? [{ 'eye' => m.call(cam['eye']), 'target' => m.call(cam['target']), 'fov' => cam['perspective'] ? (cam['vfov'] || vfov.call(cam['hfov'])) : 50,
                      'ortho_height_m' => cam['perspective'] ? nil : (cam['height_mm'] / 1000.0).round(3) }] : [{ 'eye' => [0, 0, 1.6], 'target' => [0, 1, 1.6], 'fov' => vfov.call((cfg['camera']['fov'] || 70).to_f) }]
      if frames
        fv = vfov.call((cfg['camera']['focal_mm'] ? (2 * Math.atan(18.0 / cfg['camera']['focal_mm'].to_f)).radians : (cfg['camera']['fov'] || 70)).to_f)
        cams[0]['fov'] = fv
      end
      job = { 'base' => base, 'cycles_script' => cycles_script, 'type' => cfg['type'],
              'engine' => j['engine'] == 'eevee' ? 'EEVEE' : 'CYCLES', 'samples' => cfg['samples'], 'width' => cfg['width'], 'height' => cfg['height'],
              'bands' => j['engine'] == 'cycles' || j['engine'] == 'eevee' ? bands_of(cfg) : 1, 'lighting' => lighting_hash(cfg, site_sun, (House.find&.bounds&.contains?(Geom::Point3d.new(*(cam || frames.first)['eye'].map(&:mm))) ? true : false)), 'post' => cfg['post'],
              'cameras' => cams, 'two_point' => (cfg['camera']['two_point'] == true || (cam && cam['two_point'])) ? true : false, 'dof' => cfg['camera']['dof'], 'auto_interior' => cfg['camera']['auto_interior'] == true, 'output' => j['output'], 'thumb' => j['thumb'], 'jpeg' => cfg['jpeg'] ? j['output'].sub(/\.png\z/, '.jpg') : nil,
              'progress' => File.join(j['_work'], 'progress.json'), 'result' => File.join(j['_work'], 'result.json'), 'ffmpeg' => e['ffmpeg'],
              'fps' => cfg['fps'], 'frames_dir' => File.join(File.dirname(j['output']), "#{File.basename(j['output'], '.*')}_frames"),
              'frames' => frames && frames.map { |f| { 'eye' => m.call(f['eye']), 'target' => m.call(f['target']), 'fov' => f['fov'], 'lens' => f['lens'], 't' => f['t'] }.compact },
              'level' => cfg['type'] == 'panorama', 'duration_s' => cfg['duration_s'], 'passes' => cfg['passes'], 'exr' => cfg['exr'] ? true : nil, 'fast' => cfg['fast'] ? true : nil,
              'tile_mp' => cfg['tile_mp'], 'final_quality' => cfg['final_quality'] ? true : nil, 'control' => File.join(j['_work'], 'control.txt'),
              'fixtures' => (Procedural::BlenderLink.light_rig(model) rescue nil) } # the model's own typed fixtures (mm), for lamps the Blender side does not find by name
      cams[0]['level'] = cfg['type'] == 'panorama'
      if cfg['type'] == 'photo' && cfg['camera']['source'].to_s == 'room' # the planned views of the room: Blender ray-tests them against the real geometry and takes the first that passes
        rm = room_cameras(House.find, heroes: false).find { |x| x['id'].to_s == cfg['camera']['room_id'].to_s || x['name'].to_s.casecmp(cfg['camera']['room_id'].to_s).zero? }
        hc = rm && hero_cache[rm['id']]
        job['hero'] = { 'candidates' => hc['candidates'], 'boxes' => hc['hero_boxes'] || [] } if hc && hc['candidates']
      end
      raise Refused, "Renderer script missing: #{job['cycles_script']}" unless File.file?(job['cycles_script'])

      j['_job'] = job
      launch_blender(j)
    end

    # (also how a paused frame sequence goes on: the same job file with resume set)
    def self.launch_blender(j)
      job = j['_job']
      jp = File.join(j['_work'], 'job.json')
      File.write(jp, JSON.generate(job))
      log_path = File.join(j['_work'], 'blender.log')
      pid = HiddenSpawn.spawn(env['blender'], '-b', '--factory-startup', '--python-exit-code', '1', '--python', SCRIPT, '--', jp,
                          in: File::NULL, out: log_path, err: [:child, :out], close_others: true)
      j['_pid'] = pid
      j['_thr'] = HiddenSpawn.detach(pid)
      j['_log'] = log_path
      j['status'] = 'rendering'
      j['stage'] = 'starting Blender'
      timer(j) { poll_blender(j) }
    end

    # Pause a frame sequence: Blender stops after the frames of the second it is on and exits; render_resume (or render_start with
    # resume: <id>) goes on from the last finished frame, with the exposure the first run metered.
    def self.render_pause(args, &done)
      j = jobs[args['id'].to_s] or return done.call(false, "No render job #{args['id'].inspect}")
      return done.call(false, 'Only a frame sequence (video, walkthrough) can be paused; a picture has no frame to stop at') unless j['_job'] && j['_job']['frames']
      return done.call(false, "Render #{j['id']} is #{j['status']}, not rendering") unless j['status'] == 'rendering'

      File.write(j['_job']['control'], 'pause')
      j['stage'] = 'pausing'
      done.call(true, "Render #{j['id']} will pause after the frames now rendering", public_job(j))
    end

    def self.render_resume(args, &done)
      id = (args['id'] || args['resume']).to_s
      j = jobs[id] or return done.call(false, "No render job #{id.inspect}")
      return done.call(false, "Render #{j['id']} is #{j['status']}, not paused") unless j['status'] == 'paused'

      busy = active
      return done.call(false, "A render is already running (#{busy['id']}); cancel it or wait", 'id' => busy['id']) if busy

      job = j['_job']
      File.delete(job['control']) if File.file?(job['control'])
      job['resume'] = true
      job['lighting'] = job['lighting'].merge('exposure_resume' => j['_paused_exposure']) if j['_paused_exposure']
      File.delete(job['result']) if File.file?(job['result'])
      launch_blender(j)
      done.call(true, "Render #{j['id']} resumed from frame #{j['frames_done'].to_i + 1}", public_job(j))
    end

    def self.timer(j, secs = 1.5, &blk)
      UI.start_timer(secs, false) do
        next if %w[done failed cancelled paused].include?(j['status'])

        begin
          blk.call
        rescue StandardError => e
          fail_job(j, "#{e.class}: #{e.message}")
        end
        timer(j, secs, &blk) unless %w[done failed cancelled paused].include?(j['status'])
      end
    end

    STAGE_SPAN = { 'loading' => [0.0, 0.08], 'metering' => [0.08, 0.12], 'rendering' => [0.12, 0.93], 'post' => [0.93, 0.96], 'encoding' => [0.96, 0.99], 'done' => [1.0, 1.0] }.freeze

    def self.poll_blender(j)
      return if %w[done failed cancelled paused].include?(j['status'])

      pf = j['_job']['progress']
      if File.file?(pf)
        p = JSON.parse(File.read(pf)) rescue nil
        if p
          lo, hi = STAGE_SPAN[p['stage']] || [0, 1]
          j['stage'] = p['stage']
          j['stage'] = "rendering band #{p['band']}/#{p['bands']}" if p['band']
          j['stage'] = "rendering frame #{p['frame']}/#{p['frames']}" if p['frame']
          j['progress'] = (lo + (hi - lo) * (p['done'].to_f / [p['total'].to_f, 1].max)).round(3)
          j['eta_s'] = p['stage'] == 'rendering' && p['eta_s'] ? (p['eta_s'] + 15).round : [j['estimate_s'] - (Time.now.to_f - j['started_at']), 5].max.round
        end
      end
      return if j['_thr'].alive?

      res = File.file?(j['_job']['result']) ? JSON.parse(File.read(j['_job']['result'])) : nil
      st = j['_thr'].value
      rc = st.respond_to?(:exitstatus) ? st.exitstatus : st.to_i
      rc = (res ? 0 : 1) if rc.nil? # no exit code (a crash code Ruby maps to a signal): the result file the script writes last decides
      if rc.zero? && res && res['paused'] # a frame sequence stopped on request: its frames and work folder stay for the resume
        j['status'] = 'paused'
        j['frames_done'] = res['frames_done']
        j['_paused_exposure'] = res['exposure_total']
        j['stage'] = "paused after frame #{res['frames_done']} of #{res['frames']}"
        j['progress'] = (res['frames_done'].to_f / [res['frames'].to_f, 1].max * 0.93).round(3)
        j['eta_s'] = nil
        write_sidecar(j)
        return
      end
      if rc != 0 || !res
        tail = File.file?(j['_log']) ? File.read(j['_log']).lines.last(6).join.strip[-500..] : ''
        return fail_job(j, "Blender stopped (exit #{rc}): #{tail}")
      end
      j['output'] = res['output'] if res['output'] && File.file?(res['output']) # (a finished file is never overwritten: the Blender side may have chosen _2)
      return fail_job(j, "Blender wrote no picture at #{j['output']}") unless File.size?(j['output'])

      j['extra_files'] = res['extra_files'] if res['extra_files']
      j['tiles'] = res['tiles'] if res['tiles']
      j['sun_aim'] = res['sun_aim'] if res['sun_aim']
      j['frame_seconds'] = res['frame_seconds'] if res['frame_seconds']
      j['lights'] = res['lights'] if res['lights']
      return fail_job(j, "ffmpeg failed: #{res['ffmpeg_error']}") if res['ffmpeg_rc'].to_i != 0 && j['_cfg']['fps'] && res['ffmpeg_rc']

      j['result'] = res
      j['device'] = res['device']
      j['metered_stops'] = res['metered_stops']
      j['notes'] << 'No ffmpeg found: the frames are in the _frames folder, not an mp4' unless !j['_cfg']['fps'] || env['ffmpeg']
      if j['_cfg']['fps'] && !j['_cfg']['keep_frames'] && File.file?(j['output'])
        FileUtils.rm_rf(j['_job']['frames_dir']) # our own temporary frames, once the film is encoded
      end
      mp = j['width'] * j['height'] / 1e6
      secs = res['seconds'].to_f
      n = [j['frames'], 1].max
      if j['engine'] == 'cycles' && res['fast'] && res['frame_seconds'] && res['frame_seconds']['mean'].to_f.positive?
        c = cal # a fast frame sequence: the seconds per frame measured inside Blender give the frame cost, the rest of the run is the overhead
        per_mp = (res['frame_seconds']['mean'] + res['frame_seconds']['post_mean'].to_f) / [mp, 1e-6].max
        fixed = per_mp - j['_cfg']['samples'] * c['cycles_fast']
        learn('cycles_fast_fixed', fixed) if fixed.positive?
        ovh = secs - n * (res['frame_seconds']['mean'] + res['frame_seconds']['post_mean'].to_f)
        learn('blender_overhead', ovh) if ovh.positive?
      elsif j['engine'] == 'cycles'
        c = cal
        per_mp = (secs - c['blender_overhead']) / n / [mp, 1e-6].max
        if j['_cfg']['samples'] <= 16 # a cheap render shows the fixed per-MP cost, a rich one the per-sample cost
          fixed = per_mp - j['_cfg']['samples'] * c['cycles']
          learn('cycles_fixed', fixed) if fixed.positive?
        else
          per = (per_mp - c['cycles_fixed']) / j['_cfg']['samples']
          learn('cycles', per) if per.positive? && mp * j['_cfg']['samples'] * n > 50
        end
      elsif j['engine'] == 'eevee'
        per = (secs - cal['blender_overhead']) / n / mp
        learn('eevee', per) if per.positive?
      end
      drop_work(j)
      return upscale_x4(j) { finish_job(j) } if j['_cfg']['upscale_x4'] && File.file?(j['output'].to_s)

      finish_job(j)
    end

    # ---- optional "Upscale to 18K" (4x) after the final render ----------------------------------------------------------------
    # Portable realesrgan-ncnn-vulkan (BSD-3, on A:, no Python / torch). A 4.5K render becomes 18K as <stem>_x4.png; the render itself is kept.
    UPSCALE_DIR = (ENV['ARCHITECT_AI_NCNN'] || 'A:/AI_MODELS/realesrgan_ncnn/bin').freeze

    def self.upscale_tool
      File.file?(File.join(UPSCALE_DIR, 'realesrgan-ncnn-vulkan.exe')) && File.file?(File.join(UPSCALE_DIR, 'models', 'realesrgan-x4plus.bin'))
    end

    def self.upscale_x4(j, &after)
      out = j['output'].sub(/\.\w+\z/, '_x4.png')
      j['stage'] = 'upscaling x4'
      pid = HiddenSpawn.spawn(File.join(UPSCALE_DIR, 'realesrgan-ncnn-vulkan.exe'), '-i', j['output'], '-o', out, '-n', 'realesrgan-x4plus', '-s', '4', '-f', 'png',
                              chdir: UPSCALE_DIR, in: File::NULL, out: File::NULL, err: File::NULL, close_others: true)
      j['_pid'] = pid
      thr = HiddenSpawn.detach(pid)
      timer(j, 1.0) do
        next if thr.alive?

        j['_pid'] = nil
        if thr.value.exitstatus == 0 && File.size?(out)
          j['output_x4'] = out
          j['notes'] << 'Upscaled 4x with Real-ESRGAN (AI-upscaled, not rendered at that size)'
        else
          j['notes'] << 'Upscale to 18K failed: the render itself is unchanged'
        end
        after.call
      end
    end

    # ---- viewport jobs ----------------------------------------------------------------------------------------------------------
    def self.apply_look(j)
      v = model.active_view
      c0 = v.camera
      j['_saved'] = { 'camera' => [c0.eye, c0.target, c0.up, c0.perspective?, c0.fov, c0.perspective? ? nil : c0.height], 'ro' => Inspector.put(model.rendering_options, Inspector::LOOK.merge(CLEAN_STYLE)), 'si' => Inspector.put(model.shadow_info, Inspector::SHADOWS),
                      'time' => model.shadow_info['ShadowTime'], 'shadows' => model.shadow_info['DisplayShadows'], 'tags' => [] }
      mode = j['_cfg']['lighting']['mode']
      si = model.shadow_info
      if mode == 'site_sun'
        nil # the model's own sun
      elsif mode == 'overcast' || mode == 'night'
        si['DisplayShadows'] = mode == 'overcast' ? false : false
      else
        t = SUN[mode]
        d = si['ShadowTime']
        si['ShadowTime'] = Time.utc(d.year, d.month, d.day, t.floor, ((t % 1) * 60).round)
        si['DisplayShadows'] = true
      end
      j['notes'] << 'Viewport tier: lighting presets move the sun only; lamps, dusk and night glow need Cycles / V-Ray' if %w[dusk night golden_hour warm_evening].include?(mode)
      j['_saved']['tags'] = hide_tags(CUTAWAY) if j['_cfg']['type'] == 'top' && j['_cfg']['top_mode'] != 'full'
    end

    def self.restore_view(j)
      s = j['_saved'] or return

      j['_saved'] = nil
      Inspector.restore(model.rendering_options, s['ro'])
      Inspector.restore(model.shadow_info, s['si'])
      model.shadow_info['ShadowTime'] = s['time'] if s['time']
      s['tags'].each { |l| l.visible = true }
      e, t, u, pe, fv, ht = s['camera']
      cam = Sketchup::Camera.new(e, t, u, pe, fv)
      cam.height = ht if ht
      model.active_view.camera = cam
    rescue StandardError => e
      log("restore view: #{e.message}")
    end

    def self.put_camera(c, w, h)
      up = Geom::Vector3d.new(0, c['up_plan'] ? 1 : 0, c['up_plan'] ? 0 : 1)
      eye = Geom::Point3d.new(*c['eye'].map(&:mm))
      tgt = Geom::Point3d.new(*c['target'].map(&:mm))
      cam = Sketchup::Camera.new(eye, tgt, up, c['perspective'] != false, c['hfov'] || 60.0)
      cam.height = c['height_mm'].mm if c['perspective'] == false
      cam.aspect_ratio = w.to_f / h
      model.active_view.camera = cam
      cam
    end

    def self.start_viewport(j)
      cfg = j['_cfg']
      w, h = cfg['width'], cfg['height']
      video = %w[video walkthrough].include?(cfg['type'])
      FileUtils.mkdir_p(j['_work'])
      apply_look(j)
      frames = video ? frames_for(j) : nil
      cam = video ? nil : still_camera(cfg)
      fov = (cfg['camera']['focal_mm'] ? (2 * Math.atan(18.0 / cfg['camera']['focal_mm'].to_f)).radians : (cfg['camera']['fov'] || 70)).to_f
      dir = video ? File.join(j['_work'], 'frames') : nil
      FileUtils.mkdir_p(dir) if dir
      j['status'] = 'rendering'
      i = 0
      n = video ? frames.size : 1
      step = lambda do
        next if j['_cancel']

        begin
          if video
            f = frames[i]
            put_camera({ 'eye' => f['eye'], 'target' => f['target'], 'hfov' => fov }, w, h)
            ok = model.active_view.write_image(filename: File.join(dir, format('frame_%05d.png', i + 1)), width: w, height: h, antialias: true, transparent: false)
          else
            put_camera(cam, w, h)
            ok = model.active_view.write_image(filename: j['output'], width: w, height: h, antialias: true, transparent: false)
          end
          raise "SketchUp could not write the image (#{w}x#{h})" unless ok

          i += 1
          j['stage'] = video ? "frame #{i}/#{n}" : 'writing the image'
          j['progress'] = (i / n.to_f * 0.9).round(3)
          el = Time.now.to_f - j['started_at']
          j['eta_s'] = (el / i * (n - i)).round
          if i < n
            UI.start_timer(0.02, false, &step)
          else
            finish_viewport(j, dir)
          end
        rescue StandardError => e
          restore_view(j)
          fail_job(j, "#{e.class}: #{e.message}")
        end
      end
      UI.start_timer(0.1, false, &step)
    end

    def self.finish_viewport(j, frames_dir)
      cfg = j['_cfg']
      restore_view(j)
      j['stage'] = 'posting'
      j['status'] = 'posting'
      if frames_dir
        j['status'] = 'encoding'
        j['stage'] = 'encoding'
        ff = env['ffmpeg']
        unless ff
          j['notes'] << 'No ffmpeg found: frames kept next to the output'
          FileUtils.mv(frames_dir, File.join(File.dirname(j['output']), "#{File.basename(j['output'], '.*')}_frames"))
          return finish_job(j)
        end
        Thread.new do
          cmd = [ff, '-y', '-loglevel', 'error', '-framerate', cfg['fps'].to_s, '-i', File.join(frames_dir, 'frame_%05d.png'), '-c:v', 'libx264',
                 '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium', '-movflags', '+faststart', j['output']]
          _, st = HiddenSpawn.capture(*cmd)
          j['_enc_ok'] = st.success?
        end
        timer(j, 1.0) do
          next if j['_enc_ok'].nil?

          if j['_enc_ok'] && File.size?(j['output'])
            first = File.join(frames_dir, 'frame_00001.png')
            FileUtils.cp(first, j['thumb'].sub(/\.jpg\z/, '.png')) if File.file?(first)
            j['thumb'] = j['thumb'].sub(/\.jpg\z/, '.png')
            drop_work(j)
            finish_job(j)
          else
            fail_job(j, 'ffmpeg could not encode the frames')
          end
        end
      else
        post_pass(j) { |ok, msg| ok ? (drop_work(j); finish_job(j)) : fail_job(j, msg) }
      end
    end

    # A picture made without Blender (viewport, V-Ray) gets the post (and its thumbnail) from a small Blender job, when asked or
    # when a thumbnail is needed and Blender exists; otherwise the thumbnail is the picture itself.
    # level: the picture is metered and lifted to a mid-grey median (V-Ray comes out a little dim).
    def self.post_pass(j, level: false, &after)
      cfg = j['_cfg']
      post = cfg['post'].reject { |k, v| k == 'denoise' || v.nil? || v == 0 }
      e = env
      return (j['thumb'] = j['output']; after.call(true)) if !e['blender'] || (post.empty? && !level && j['width'] * j['height'] <= 8_000_000)

      job = { 'post_only' => true, 'input' => j['output'], 'output' => j['output'], 'thumb' => j['thumb'], 'width' => j['width'], 'height' => j['height'],
              'post' => post, 'auto_level' => level ? 0.40 : nil, 'lighting' => { 'mode' => 'day' }, 'progress' => File.join(j['_work'], 'post_progress.json'),
              'result' => File.join(j['_work'], 'post_result.json'), 'base' => '', 'samples' => 1 }
      FileUtils.mkdir_p(j['_work'])
      jp = File.join(j['_work'], 'post_job.json')
      File.write(jp, JSON.generate(job))
      j['stage'] = 'post'
      pid = HiddenSpawn.spawn(e['blender'], '-b', '--factory-startup', '--python-exit-code', '1', '--python', SCRIPT, '--', jp, in: File::NULL, out: File::NULL, err: File::NULL, close_others: true)
      j['_pid'] = pid
      thr = HiddenSpawn.detach(pid)
      timer(j, 1.0) do
        next if thr.alive?

        j['_pid'] = nil
        ok = (thr.value.exitstatus || (File.file?(job['result']) ? 0 : 1)) == 0 && File.file?(job['result'])
        after.call(ok, ok ? nil : 'The post pass (Blender) failed')
      end
    end

    # ---- render again from a gallery item (draft first, then higher resolution) -----------------------------------------------
    # args: { 'from' => sidecar path or job id, 'settings' => overrides (resolution, quality, ...) }. The camera the item was
    # rendered from is kept, so the new picture is the same view, only better.
    def self.from_gallery(args)
      f = args['from'].to_s
      side = File.file?(f) ? f : (jobs[f] && jobs[f]['sidecar'])
      side = Dir.glob(File.join(root, '*', '*.json')).find { |x| (JSON.parse(File.read(x))['id'] rescue nil) == f } unless side && File.file?(side)
      raise Refused, "No gallery item #{f.inspect}" unless side && File.file?(side)

      old = JSON.parse(File.read(side))
      st = (old['settings'] || {}).dup
      st['engine'] = st.delete('engine_request')
      st['duration'] = st.delete('duration_s')
      over = (args['settings'] || {}).transform_keys(&:to_s)
      if over['resolution'] || over['aspect']
        st.delete('width')
        st.delete('height')
      end
      cu = st.delete('camera_used')
      st['camera'] = { 'source' => 'custom', 'eye' => cu['eye'], 'target' => cu['target'], 'fov' => cu['hfov'], 'two_point' => st['camera'] && st['camera']['two_point'] } if cu && cu['perspective'] != false
      st['samples'] = nil if over['quality'] && !over['samples']
      args.merge('type' => old['type'], 'settings' => st.reject { |_, v| v.nil? }.merge(over)).reject { |k, _| k == 'from' }
    end

    # ---- 720 degree tour: one panorama per room, linked at the doors, one offline HTML viewer ----------------------------------
    def self.point_in(pt, poly)
      inside = false
      poly.each_index do |i|
        a, b = poly[i], poly[i - 1]
        inside = !inside if (a[1] > pt[1]) != (b[1] > pt[1]) && pt[0] < (b[0] - a[0]) * (pt[1] - a[1]) / (b[1] - a[1]).to_f + a[0]
      end
      inside
    end

    # [{name, id, eye, centre-based}] from settings rooms (ids or names) or cameras ([{name, eye}]), at most TOUR_MAX
    def self.tour_cameras(cfg)
      t = cfg['tour']
      eye_h = (cfg['camera']['eye_height_mm'] || EYE_MM).to_f
      list = Array(t['cameras'])
      out = if list.empty?
              rooms = room_cameras
              raise Refused, 'No rooms to tour: build a house first, or give settings.cameras' if rooms.empty?

              sel = Array(t['rooms']).empty? ? rooms : Array(t['rooms']).map { |r| rooms.find { |x| x['id'].to_s == r.to_s || x['name'].to_s.casecmp(r.to_s).zero? } or raise Refused, "No room #{r.inspect} (render_cameras lists them)" }
              sel.map { |r| { 'id' => r['id'], 'name' => r['name'], 'eye' => [r['centre'][0], r['centre'][1], r['centre'][2] - EYE_MM + eye_h], 'outline' => r['outline'] } }
            else
              list.each_with_index.map { |c, i| { 'id' => c['id'] || "cam#{i + 1}", 'name' => c['name'] || "View #{i + 1}", 'eye' => c['eye'].map(&:to_f), 'outline' => nil } }
            end
      raise Refused, "A tour has at most #{TOUR_MAX} panoramas (got #{out.size})" if out.size > TOUR_MAX
      raise Refused, 'A tour needs at least one panorama' if out.empty?

      out
    end

    # Hotspots: a door between two toured rooms is a link in both; yaw clockwise from model +Y, pitch up (degrees).
    def self.tour_links(cams)
      route = walk_route
      return {} unless route

      rooms = House.read(House.find, 'rooms', [])
      room_of = ->(pt) { (rooms.find { |r| Array(r['outline']).size >= 3 && point_in(pt, r['outline']) } || {})['id'] }
      idx = cams.each_index.to_h { |i| [cams[i]['id'].to_s, i] }
      links = Hash.new { |h, k| h[k] = [] }
      route['legs'].each do |a, d, b|
        ia, ib = idx[room_of.call(a).to_s], idx[room_of.call(b).to_s]
        next unless ia && ib && ia != ib

        [[ia, ib], [ib, ia]].each do |from, to|
          e = cams[from]['eye']
          dx, dy = d[0] - e[0], d[1] - e[1]
          next if links[from].any? { |l| l['to'] == to }

          links[from] << { 'to' => to, 'yaw' => (Math.atan2(dx, dy).radians % 360).round(1), 'pitch' => -4.0, 'label' => cams[to]['name'] }
        end
      end
      links
    end

    def self.start_tour(args, cfg, &done)
      cams = tour_cameras(cfg)
      n = cams.size
      cfg['jpeg'] = true
      sub, = pick(cfg.merge('type' => 'panorama'))
      stamp = Time.now
      dir = File.join(root(cfg['folder']), stamp.strftime('%Y-%m-%d'))
      FileUtils.mkdir_p(dir)
      stem = (cfg['name'] || "#{model.title.to_s.empty? ? 'model' : model.title}_tour_#{stamp.strftime('%H%M%S')}").gsub(/[^\w.\- ]+/, '_')
      tdir = File.join(dir, "#{stem}_tour")
      per = estimate_seconds(sub, cfg)
      links = tour_links(cams)
      start = cams.index { |c| c['id'].to_s == cfg['tour']['start'].to_s || c['name'].to_s.casecmp(cfg['tour']['start'].to_s).zero? } || 0
      tj = { 'id' => SecureRandom.hex(4), 'type' => 'tour', 'engine' => sub, 'quality' => cfg['quality'], 'status' => 'touring', 'stage' => "panorama 1/#{n}",
             'progress' => 0.0, 'width' => cfg['width'], 'height' => cfg['height'], 'frames' => n, 'estimate_s' => (per * n).round, 'eta_s' => (per * n).round,
             'started_at' => stamp.to_f, 'notes' => [], 'output' => File.join(tdir, 'index.html'), 'thumb' => nil, 'sidecar' => File.join(dir, "#{stem}.json"), 'folder' => dir,
             '_cfg' => cfg, 'panos' => [] }
      jobs[tj['id']] = tj
      i = 0
      adv = lambda do
        if i >= n
          begin
            build_viewer(tj, cams, links, start, tdir, stem)
            finish_job(tj)
          rescue StandardError => e
            fail_job(tj, "viewer: #{e.class}: #{e.message}")
          end
          next
        end
        c = cams[i]
        st = { 'quality' => cfg['quality'], 'engine' => cfg['engine_request'], 'width' => cfg['width'], 'height' => cfg['height'], 'lighting' => cfg['lighting'],
               'post' => cfg['post'], 'samples' => cfg['samples'], 'folder' => cfg['folder'], 'name' => "#{stem}_pano#{i + 1}", 'jpeg' => true,
               'camera' => { 'source' => 'custom', 'eye' => c['eye'], 'target' => [c['eye'][0], c['eye'][1] + 1000, c['eye'][2]] } }
        render_start({ 'type' => 'panorama', 'settings' => st }) do |ok, text, d|
          next fail_job(tj, "panorama #{i + 1}/#{n}: #{text}") unless ok

          tj['_sub'] = d['id']
          tj['stage'] = "panorama #{i + 1}/#{n}"
        end
      end
      timer(tj, 2.0) do
        sj = jobs[tj['_sub']]
        next adv.call if sj.nil? && i.zero? && tj['panos'].empty? && !tj['_started'] && (tj['_started'] = true)
        next unless sj

        poll_blender(sj) if sj['_thr']
        tj['progress'] = ((i + sj['progress'].to_f) / n * 0.97).round(3)
        tj['eta_s'] = [(n - i - sj['progress'].to_f) * per, 5].max.round
        if sj['status'] == 'done'
          tj['panos'] << sj
          i += 1
          tj['_sub'] = nil
          adv.call
        elsif %w[failed cancelled].include?(sj['status'])
          fail_job(tj, "panorama #{i + 1}/#{n} #{sj['status']}: #{sj['error']}") unless tj['status'] == 'cancelled'
        end
      end
      done.call(true, "Tour #{tj['id']} started: #{n} panorama(s) #{cfg['width']}x#{cfg['height']} with #{sub}, about #{human(per * n)}", public_job(tj).merge('estimate_human' => human(per * n)))
    end

    VIEWER = <<~'HTML'
      <!doctype html><meta charset="utf-8"><title>__TITLE__</title><meta name="viewport" content="width=device-width,initial-scale=1">
      <style>html,body{margin:0;height:100%;background:#111;overflow:hidden;font:14px system-ui,sans-serif;color:#fff}canvas{width:100%;height:100%;display:block;touch-action:none;cursor:grab}
      .hs{position:absolute;transform:translate(-50%,-50%);padding:8px 12px;border-radius:20px;background:rgba(255,255,255,.9);color:#222;border:0;cursor:pointer;font:600 13px system-ui;box-shadow:0 2px 10px #0006}
      #bar{position:absolute;left:12px;top:12px;display:flex;gap:8px}#bar button,#bar select{background:#000a;color:#fff;border:1px solid #fff4;border-radius:8px;padding:6px 10px;font:inherit}
      #nm{position:absolute;left:0;right:0;bottom:14px;text-align:center;text-shadow:0 1px 6px #000;pointer-events:none}</style>
      <canvas id="c"></canvas><div id="bar"><select id="sel"></select><button id="mus">Music</button></div><div id="nm"></div><audio id="au" loop></audio>
      __SCRIPTS__
      <script>
      var T=__TOUR__,c=document.getElementById('c'),gl=c.getContext('webgl'),cur=-1,yaw=0,pit=0,fov=75,tex=gl.createTexture(),hsEl=[],R=Math.PI/180;
      function sh(t,s){var x=gl.createShader(t);gl.shaderSource(x,s);gl.compileShader(x);return x}
      var pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,'attribute vec2 a;varying vec2 v;void main(){v=a;gl_Position=vec4(a,0.,1.);}'));
      gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,'precision highp float;varying vec2 v;uniform sampler2D t;uniform float asp,tf,y,p;void main(){vec3 d=normalize(vec3(v.x*asp*tf,v.y*tf,1.0));float cp=cos(p),sp=sin(p);d=vec3(d.x,d.y*cp+d.z*sp,-d.y*sp+d.z*cp);float cy=cos(y),sy=sin(y);d=vec3(d.x*cy+d.z*sy,d.y,-d.x*sy+d.z*cy);gl_FragColor=texture2D(t,vec2(0.5+atan(d.x,d.z)/6.2831853,0.5+asin(d.y)/3.1415927));}'));
      gl.linkProgram(pr);gl.useProgram(pr);var b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);
      var al=gl.getAttribLocation(pr,'a');gl.enableVertexAttribArray(al);gl.vertexAttribPointer(al,2,gl.FLOAT,false,0,0);
      function U(n){return gl.getUniformLocation(pr,n)}
      function go(i,yw){cur=i;var P=T.panos[i];document.getElementById('sel').value=i;document.getElementById('nm').textContent=P.name;var im=new Image();im.onload=function(){var s=im;var m=gl.getParameter(gl.MAX_TEXTURE_SIZE);if(im.width>m){s=document.createElement('canvas');s.width=m;s.height=m/2;s.getContext('2d').drawImage(im,0,0,s.width,s.height)}
      gl.bindTexture(gl.TEXTURE_2D,tex);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,s);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE)};im.src=PANOS[i];
      if(yw!=null)yaw=yw*R;pit=0;hsEl.forEach(function(e){e.remove()});hsEl=P.hotspots.map(function(h){var e=document.createElement('button');e.className='hs';e.textContent=h.label;e.onclick=function(ev){ev.stopPropagation();go(h.to,h.yaw)};document.body.appendChild(e);return e})}
      function draw(){var w=c.clientWidth,h=c.clientHeight;if(c.width!=w||c.height!=h){c.width=w;c.height=h}gl.viewport(0,0,w,h);var asp=w/h,tf=Math.tan(fov*R/2);
      gl.uniform1f(U('asp'),asp);gl.uniform1f(U('tf'),tf);gl.uniform1f(U('y'),yaw);gl.uniform1f(U('p'),pit);gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
      if(cur>=0)T.panos[cur].hotspots.forEach(function(H,k){var q=H.pitch*R,hh=H.yaw*R,wx=Math.sin(hh)*Math.cos(q),wy=Math.sin(q),wz=Math.cos(hh)*Math.cos(q);
      var x1=wx*Math.cos(yaw)-wz*Math.sin(yaw),z1=wx*Math.sin(yaw)+wz*Math.cos(yaw),y2=wy*Math.cos(pit)-z1*Math.sin(pit),z2=wy*Math.sin(pit)+z1*Math.cos(pit),e=hsEl[k];
      if(!e)return;if(z2>0.05){e.style.display='';e.style.left=((x1/(z2*tf*asp))*0.5+0.5)*w+'px';e.style.top=(0.5-(y2/(z2*tf))*0.5)*h+'px'}else e.style.display='none'});requestAnimationFrame(draw)}
      var sel=document.getElementById('sel');T.panos.forEach(function(P,i){var o=document.createElement('option');o.value=i;o.textContent=P.name;sel.appendChild(o)});sel.onchange=function(){go(+sel.value,0)};
      var dn=null;c.onpointerdown=function(e){dn=[e.clientX,e.clientY];c.setPointerCapture(e.pointerId)};c.onpointerup=function(){dn=null};
      c.onpointermove=function(e){if(!dn)return;var k=fov*R/c.clientHeight;yaw-=(e.clientX-dn[0])*k;pit=Math.max(-1.4,Math.min(1.4,pit+(e.clientY-dn[1])*k));dn=[e.clientX,e.clientY]};
      c.onwheel=function(e){fov=Math.max(30,Math.min(100,fov+e.deltaY*0.04));e.preventDefault()};
      var au=document.getElementById('au'),mb=document.getElementById('mus');if(T.music){au.src=T.music;mb.onclick=function(){au.paused?au.play():au.pause()}}else mb.style.display='none';
      go(T.start,0);draw();
      </script>
    HTML

    def self.build_viewer(tj, cams, links, start, tdir, stem)
      require 'base64'
      FileUtils.mkdir_p(tdir)
      panos = tj['panos'].each_with_index.map do |sj, i|
        jpg = sj['output'].sub(/\.png\z/, '.jpg')
        raise "panorama #{i + 1} has no JPEG (#{jpg})" unless File.file?(jpg)

        File.write(File.join(tdir, "pano_#{i}.js"), "PANOS[#{i}]=#{JSON.generate("data:image/jpeg;base64,#{Base64.strict_encode64(File.binread(jpg))}")};")
        FileUtils.mv(jpg, File.join(tdir, "pano_#{i}.jpg"))
        { 'name' => cams[i]['name'], 'hotspots' => links[i] || [] }
      end
      music = tj['_cfg']['tour']['music']
      mfile = nil
      if music && File.file?(music)
        mfile = "music#{File.extname(music)}"
        FileUtils.cp(music, File.join(tdir, mfile))
      end
      File.write(File.join(tdir, 'panos.js'), 'var PANOS=[];')
      scripts = (['panos.js'] + (0...panos.size).map { |i| "pano_#{i}.js" }).map { |f| "<script src=\"#{f}\"></script>" }.join("\n")
      html = VIEWER.sub('__TITLE__') { "#{model.title} tour" }.sub('__SCRIPTS__') { scripts }.sub('__TOUR__') { JSON.generate('start' => start, 'music' => mfile, 'panos' => panos) }
      File.write(File.join(tdir, 'index.html'), html)
      tj['thumb'] = tj['panos'].first['thumb']
      tj['tour'] = { 'folder' => tdir, 'rooms' => panos.map { |p| p['name'] }, 'hotspots' => panos.sum { |p| p['hotspots'].size }, 'start' => start, 'music' => mfile }
      tj['bytes'] = Dir.glob(File.join(tdir, '*')).sum { |f| File.size(f) }
    end

    # ---- V-Ray jobs ----------------------------------------------------------------------------------------------------------------
    # Cleaner V-Ray result where the API takes it: the denoiser channel on, a lower noise threshold. Each setting is tried on
    # its own and what did not take is said in the job notes.
    def self.vray_polish(j)
      ctx = ::VRay::Context.active
      return unless ctx

      sc = ctx.scene
      took, missed = [], []
      { '/RenderChannelDenoiser' => { enabled: 1 }, '/SettingsImageSampler' => { progressive_threshold: 0.006 } }.each do |plugin, props|
        props.each do |k, v|
          sc.change { sc[plugin][k] = v }
          took << "#{plugin}.#{k}"
        rescue StandardError => e
          missed << "#{plugin}.#{k} (#{e.class})"
        end
      end
      j['notes'] << "V-Ray look: #{took.join(', ')} set#{missed.empty? ? '' : "; not set: #{missed.join(', ')}"}; the picture is levelled to mid grey afterwards"
    rescue StandardError => e
      j['notes'] << "V-Ray look settings skipped (#{e.class}: #{e.message[0, 80]})"
    end

    def self.start_vray(j)
      cfg = j['_cfg']
      cam = still_camera(cfg)
      FileUtils.mkdir_p(j['_work'])
      apply_look(j)
      put_camera(cam, cfg['width'], cfg['height'])
      house = House.find
      eye = model.active_view.camera.eye
      interior = house ? house.bounds.contains?(eye) : false
      j['status'] = 'rendering'
      j['stage'] = 'V-Ray production render'
      j['notes'] << 'V-Ray: the sun time follows the lighting preset; post (white balance, contrast, bloom) is applied afterwards'
      minutes = cfg['vray_minutes']
      # vray_polish(j) # off: with it V-Ray render_start hung SketchUp before starting (2026-11-15); the Blender auto-level keeps the exposure
      j['estimate_s'] = (minutes * 60 + 60).round
      t0 = Time.now
      ticker = UI.start_timer(2, true) do
        next if %w[done failed cancelled].include?(j['status'])

        el = Time.now - t0
        j['progress'] = [el / (minutes * 60 + 20), 0.95].min.round(3)
        j['eta_s'] = [minutes * 60 - el + 20, 5].max.round
      end
      started = VRayLights.render(j['output'], width: cfg['width'], height: cfg['height'], minutes: minutes, interior: interior) do |ok, text|
        UI.stop_timer(ticker)
        restore_view(j)
        next if j['status'] == 'cancelled'

        if ok && File.size?(j['output'])
          post_pass(j, level: true) { |ok2, msg| ok2 ? (drop_work(j); finish_job(j)) : fail_job(j, msg) }
        else
          fail_job(j, "V-Ray: #{text}")
        end
      end
      return if started

      UI.stop_timer(ticker)
      restore_view(j)
      raise Refused, 'V-Ray did not start (see its message); nothing was rendered'
    end
  end
  module Actions
    def self.render_caps(args, &done) = guard(done) { RenderStudio.render_caps(args, &done) }
    def self.render_estimate(args, &done) = guard(done) { RenderStudio.render_estimate(args, &done) }
    def self.render_start(args, &done) = guard(done) { RenderStudio.render_start(args, &done) }
    def self.render_status(args, &done) = guard(done) { RenderStudio.render_status(args, &done) }
    def self.render_cancel(args, &done) = guard(done) { RenderStudio.render_cancel(args, &done) }
    def self.render_gallery(args, &done) = guard(done) { RenderStudio.render_gallery(args, &done) }
    def self.render_open(args, &done) = guard(done) { RenderStudio.render_open(args, &done) }
    def self.render_cameras(args, &done) = guard(done) { RenderStudio.render_cameras(args, &done) }
    def self.render_pause(args, &done) = guard(done) { RenderStudio.render_pause(args, &done) }
    def self.render_resume(args, &done) = guard(done) { RenderStudio.render_resume(args, &done) }
  end
end
