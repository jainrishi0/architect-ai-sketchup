require 'json'
require 'fileutils'
require 'uri'
require 'tmpdir'
require 'digest'

module ArchitectAI
  # AI Studio: one window for the five AI tools, all on this computer's GPU, one job at a time.
  #   Render  - AI Render this view (AIViewRender: SDXL + ControlNet, geometry gate)
  #   Concept - a brief in words to concept images (tools/ai_models/concept.py, SDXL text to image)
  #   Video   - a still to a short camera move (tools/ai_models/still_video.py, 2.5D depth parallax; camera move only)
  #   Model   - a photo to an editable model (FurniMaker, Room Generator)
  #   Agent   - plain words to planned steps over every tool (the Command bar)
  # Concept and video jobs live in AIViewRender's job table, so they share its GPU queue, status and cancel
  # (ai_view_render_status / ai_view_render_cancel answer for every AI job). Results: ArchitectAI Renders/<date>/.
  module AIStudio
    PRESET_GROUPS = { # concept.py PRESETS, in its order (tools/ai_models/test_studio.py checks they match)
      'style' => %w[photo watercolour pencil marker clay collage diagram cinematic],
      'light' => %w[dawn noon golden dusk night overcast],
      'weather' => %w[rain fog snow monsoon],
      'view' => %w[eye aerial worm section closeup wide],
      'mood' => %w[calm lively luxury raw playful biophilic],
      'material' => %w[timber concrete brick stone glass terracotta],
      'place' => %w[tropical desert waterfront dense_city hillside indian]
    }.freeze
    PRESETS = PRESET_GROUPS.values.flatten.freeze
    DISCIPLINES = %w[architecture interior landscape urban product].freeze
    ASPECTS = %w[16:9 4:3 3:2 1:1 3:4 2:3 9:16 21:9].freeze
    MODES = %w[fast balanced best].freeze
    MOVES = %w[push_in pull_out pan_left pan_right rise fall orbit_left orbit_right].freeze
    IMAGE = /\.(png|jpe?g|webp|bmp)\z/i
    RESULT = /\.(png|jpe?g|webp|mp4|json|pdf)\z/i # what the window may open
    OPS = %w[text image fill extend remove upscale tile].freeze # concept.py --op
    HD = %w[none 2k 4k 8k].freeze
    MAX_BOARD = 24 # board.py MAX_PICTURES
    AUDIO = /\.(mp3|wav|m4a|aac|ogg|flac)\z/i # still_video.py --audio
    EFFECTS = %w[rain snow fog].freeze # still_video.py --effects
    PRESETS_FILE = File.join(ENV['LOCALAPPDATA'] || Dir.tmpdir, 'ArchitectAI', 'studio_presets.json').freeze
    # what the window may call through Actions (everything else is refused)
    ACTIONS = %w[ai_view_render_start ai_view_render_status ai_view_render_cancel ai_concept_start ai_video_start ai_day_night_start
                 ai_render_batch ai_board_start command_plan command_run].freeze

    def self.tool(name)
      s = AIViewRender.script
      s && File.join(File.dirname(s), name)
    end

    # python and the tool script, or an error text
    def self.ready(name)
      return [nil, "The local AI models are not installed (#{AIViewRender.models_root})"] unless AIViewRender.python

      sc = tool(name)
      sc && File.file?(sc) ? [sc, nil] : [nil, "#{name} was not found (tools/ai_models)"]
    end

    def self.new_dir(kind, folder = nil)
      dir = File.join(AIViewRender.out_root(folder), "#{kind}_#{Time.now.strftime('%H%M%S')}")
      dir += "_#{rand(1000)}" while File.exist?(dir)
      FileUtils.mkdir_p(dir)
      dir
    end

    # one job into AIViewRender's table: launched now, or queued while the GPU is busy or an earlier step it needs (after) runs
    def self.enqueue(kind, sc, job, dir, after = nil, cpu: false, &done)
      py = AIViewRender.python
      id = AIViewRender.new_id(kind[0, 3])
      after = AIViewRender.chain(after) # only in / end / style_ref, only existing jobs
      job = job.merge('out_dir' => dir, 'status' => File.join(dir, 'status.json'))
      File.write(File.join(dir, 'job.json'), JSON.pretty_generate(job))
      j = { 'id' => id, 'kind' => kind, 'status' => 'queued', 'dir' => dir, 'job' => File.join(dir, 'job.json'),
            'started' => Time.now.to_f, '_py' => py, '_sc' => sc }
      j['after'] = after if after
      AIViewRender.jobs[id] = j
      gpu = after || cpu || !AIViewRender.queue.empty? ? nil : AIViewRender.gpu_state
      if after || (!cpu && (gpu.nil? || gpu['busy'])) # never ahead of a job waiting for the GPU
        j['message'] = after ? 'Waiting for the step before it' : gpu && gpu['reading'] ? 'Checking the graphics card: it starts in a few seconds if it is free' : 'Queued: the graphics card is busy; it starts by itself when it is free'
        AIViewRender.queue << id
        AIViewRender.pump_later
      else
        AIViewRender.launch(j)
        return done.call(false, "#{kind.capitalize} did not start: #{j['error']}", AIViewRender.public_job(j)) if j['status'] == 'failed'
      end
      AIViewRender.save
      done.call(true, j['message'] || "#{kind.capitalize} started", AIViewRender.public_job(j))
    end

    # A3 pages (PNG + one PDF) of chosen results: paths (pictures the window shows), ids (AI jobs), or the last n results.
    # CPU only, so it never waits behind a GPU job. Only AI Studio results go on a board.
    def self.board_start(args, &done)
      a = (args || {}).transform_keys(&:to_s)
      per = (a['per_page'] || 2).to_i
      return done.call(false, 'per_page must be 1, 2 or 4') unless [1, 2, 4].include?(per)

      all = AIViewRender.jobs.values
      owner = ->(p) { all.find { |x| x['dir'] && p.start_with?("#{File.expand_path(x['dir'])}/") } }
      paths = Array(a['paths']).map { |p| File.expand_path(p.to_s) }
      if paths.empty?
        ids = Array(a['ids']).map(&:to_s)
        done_jobs = all.select { |x| x['status'] == 'done' && %w[concept ai_render].include?(x.dig('result', 'tool')) && AIViewRender.result_image(x).to_s =~ IMAGE }
        picked = if ids.empty?
                   done_jobs.sort_by { |x| x['started'].to_f }.last((a['last'] || 4).to_i.clamp(1, MAX_BOARD))
                 else
                   missing = ids.reject { |i| done_jobs.any? { |x| x['id'] == i } }
                   return done.call(false, "Not a finished picture result: #{missing.join(', ')}") unless missing.empty?

                   ids.map { |i| done_jobs.find { |x| x['id'] == i } }
                 end
        all_pics = picked.flat_map { |x| pictures_of(x) }.uniq # every picture of each job, as ticking them in the gallery would
        if all_pics.size > MAX_BOARD # said, never silent: 'last' keeps the newest, ids keep the order given
          note = "#{all_pics.size} pictures, #{ids.empty? ? 'the newest' : 'the first'} #{MAX_BOARD} used"
          all_pics = ids.empty? ? all_pics.last(MAX_BOARD) : all_pics.first(MAX_BOARD)
        end
        paths = all_pics
      end
      paths = paths.uniq
      return done.call(false, 'Choose the results to put on the board (tick them in the gallery)') if paths.empty?
      return done.call(false, "At most #{MAX_BOARD} pictures on one board") if paths.size > MAX_BOARD

      pics = paths.map do |p|
        j = owner.call(p)
        ok = j && %w[concept ai_render].include?(j.dig('result', 'tool')) && outputs_of(j).include?(p) && p =~ IMAGE && File.file?(p)
        return done.call(false, "Only AI Studio picture results go on a board: #{File.basename(p)}") unless ok

        { 'path' => p, 'caption' => caption(j) }
      end
      sc, err = ready('board.py')
      return done.call(false, err) if err

      m = Sketchup.active_model
      title = a['title'].to_s.strip
      title = m.title.to_s.empty? ? 'Design views' : m.title if title.empty?
      job = { 'pictures' => pics, 'title' => title[0, 80], 'subtitle' => a['subtitle'].to_s[0, 160], 'per_page' => per, 'name' => 'board' }
      enqueue('board', sc, job, new_dir('board', a['folder']), cpu: true) { |ok, text, data| done.call(ok, ok && note ? "#{text} (#{note})" : text, data) }
    end

    # the pictures a finished job shows in the gallery (the window's outputsOf): its outputs, or final, best and the
    # variations that passed the geometry gate
    def self.pictures_of(j)
      r = j['result'].is_a?(Hash) ? j['result'] : {}
      list = if r['outputs'].is_a?(Array)
               r['outputs'].map { |o| o.is_a?(Hash) && o['path'] }
             else
               [r['final'], r['best']] + Array(r['variations']).map { |v| v.is_a?(Hash) && !(v['gate'].is_a?(Hash) && v['gate']['pass'] == false) && v['path'] }
             end
      list.select { |x| x.is_a?(String) && x =~ IMAGE }.map { |x| File.expand_path(x) }.select { |x| File.file?(x) }.uniq
    end

    # every picture a job made (never its inputs: a depth pass or a mask is not a result)
    def self.outputs_of(j)
      r = j['result'].is_a?(Hash) ? j['result'] : {}
      list = [r['final'], r['best']] + Array(r['variations']).map { |v| v.is_a?(Hash) && v['path'] } + Array(r['outputs']).map { |o| o.is_a?(Hash) && o['path'] }
      list.select { |x| x.is_a?(String) && !x.empty? }.map { |x| File.expand_path(x) }
    end

    # one line under a picture on a board: what made it, from its own result (nothing invented)
    def self.caption(j)
      r = j['result'].is_a?(Hash) ? j['result'] : {}
      words = if r['tool'] == 'concept'
                op = { 'text' => 'Concept', 'image' => 'Concept from a picture', 'fill' => 'Edit: replace', 'remove' => 'Edit: remove',
                       'extend' => 'Edit: extend', 'upscale' => 'Upscaled', 'tile' => 'Seamless material' }.fetch(r['op'].to_s, 'Concept')
                [op, r['brief'].to_s.strip[0, 90], r['op'] == 'tile' ? '' : Array(r['presets']).join(' ').tr('_', ' ')]
              else
                ['AI render', r['mood'], j['scene'] && "scene #{j['scene']}"]
              end
      words.map(&:to_s).reject(&:empty?).join('  ·  ')
    end

    # a mask painted in the window (a PNG data URL) into dir/mask.png; nil when none was sent
    def self.write_mask(data_url, dir)
      return nil if data_url.to_s.empty?

      m = data_url.to_s.match(%r{\Adata:image/png;base64,([A-Za-z0-9+/=]+)\z}) or raise ArgumentError, 'the mask must be a PNG picture'
      bin = m[1].unpack1('m0')
      raise ArgumentError, 'the mask is too large' if bin.bytesize > 20_000_000
      raise ArgumentError, 'the mask is not a PNG picture' unless bin.start_with?("\x89PNG".b)

      path = File.join(dir, 'mask.png')
      File.binwrite(path, bin)
      path
    end

    # a render job for the current camera, through AI Render (shared queue); returns [id, nil] or [nil, error]
    def self.render_job(args)
      out = nil
      AIViewRender.ai_view_render_start(args) { |ok, text, data = nil| out = ok ? [data['id'], nil] : [nil, text] }
      out || [nil, 'the render did not start']
    end

    def self.concept_start(args, &done)
      a = (args || {}).transform_keys(&:to_s)
      op = (a['op'] || 'text').to_s
      return done.call(false, "op must be one of #{OPS.join(', ')}") unless OPS.include?(op)

      brief = a['brief'].to_s.strip
      return done.call(false, 'Write a brief: what to show, in a few words') if brief.empty? && !%w[remove upscale].include?(op)
      return done.call(false, 'Choose the size to upscale to: 2k, 4k or 8k') if op == 'upscale' && !%w[2k 4k 8k].include?(a['hd'].to_s)
      init = a['init'].to_s
      return done.call(false, "Choose the picture to #{op == 'image' ? 'redraw' : op}") if !%w[text tile].include?(op) && !(File.file?(init) && init =~ IMAGE)

      if op == 'upscale' # refused now, not after waiting in the queue
        long = (Sketchup::ImageRep.new(init).then { |r| [r.width, r.height].max } rescue nil)
        target = { '2k' => 2048, '4k' => 3840, '8k' => 7680 }[a['hd'].to_s]
        return done.call(false, "The picture is already #{long} px long: choose a larger size than #{a['hd']}") if long && long >= target
        return done.call(false, "The picture is only #{long} px long: too small to reach #{a['hd']} (at most 16x larger)") if long && target > long * 16
      end
      return done.call(false, 'Paint the part to change on the picture first') if %w[fill remove].include?(op) && a['mask_png'].to_s.empty?

      presets = op == 'tile' ? [] : Array(a['presets']).map(&:to_s) # a material tile has its own prompt: style chips do not apply
      bad = presets - PRESETS
      return done.call(false, "Unknown preset(s) #{bad.join(', ')}: #{PRESETS.join(' ')}") unless bad.empty?

      { 'discipline' => DISCIPLINES, 'aspect' => ASPECTS, 'mode' => MODES, 'hd' => HD }.each do |k, ok|
        return done.call(false, "#{k} must be one of #{ok.join(', ')}") if a[k] && !ok.include?(a[k].to_s)
      end
      ref = a['style_ref'].to_s
      return done.call(false, 'The style reference must be a picture file') unless ref.empty? || (File.file?(ref) && ref =~ IMAGE)

      job = { 'brief' => brief[0, 1500], 'presets' => presets, 'discipline' => a['discipline'] || 'architecture', 'aspect' => a['aspect'] || '16:9',
              'mode' => a['mode'] || 'balanced', 'hd' => a['hd'] || 'none', 'count' => (a['count'] || 2).to_i.clamp(1, 4),
              'seed' => (a['seed'] || rand(1..99_999)).to_i, 'name' => 'concept' }
      job.merge!('style_ref' => ref, 'style_scale' => (a['style_scale'] || 0.6).to_f.clamp(0.0, 1.0)) unless ref.empty?
      job.merge!('op' => op, 'negative' => a['negative'].to_s[0, 500])
      job.merge!('init' => init, 'strength' => (a['strength'] || 0.7).to_f.clamp(0.15, 0.95), 'keep' => (a['keep'] || 0.6).to_f.clamp(0.0, 1.0)) unless %w[text tile].include?(op)
      sc, err = ready('concept.py')
      return done.call(false, err) if err

      dir = new_dir('concept', a['folder'])
      begin
        mask = write_mask(a['mask_png'], dir)
      rescue ArgumentError => e
        FileUtils.rm_rf(dir)
        return done.call(false, e.message)
      end
      job['mask'] = mask if mask
      enqueue('concept', sc, job, dir, &done)
    end

    # source: 'view' (the current camera, with SketchUp's true depth) or 'image' (image: a picture file, its depth estimated)
    def self.video_start(args, &done)
      a = (args || {}).transform_keys(&:to_s)
      move = (a['move'] || 'push_in').to_s
      return done.call(false, "move must be one of #{MOVES.join(', ')}") unless MOVES.include?(move)

      secs = (a['seconds'] || 5).to_f
      return done.call(false, 'seconds must be 1 to 20') unless secs.between?(1, 20)

      fps = (a['fps'] || 24).to_i
      return done.call(false, 'fps must be 24, 25 or 30') unless [24, 25, 30].include?(fps)

      effects = Array(a['effects']).map(&:to_s)
      return done.call(false, "effects must be from #{EFFECTS.join(', ')}") unless (effects - EFFECTS).empty?

      audio = a['audio'].to_s
      return done.call(false, 'The sound must be a sound file (mp3, wav, m4a, aac, ogg, flac)') unless audio.empty? || (File.file?(audio) && audio =~ AUDIO)

      job = { 'move' => move, 'seconds' => secs, 'fps' => fps, 'amount' => (a['amount'] || 1.0).to_f.clamp(0.2, 2.0),
              'long' => (a['long'] || 1920).to_i.clamp(640, 3840), 'name' => 'video', 'effects' => effects.join(','),
              'intensity' => (a['intensity'] || 1.0).to_f.clamp(0.2, 2.0) }
      job.merge!('audio' => audio, 'audio_volume' => (a['audio_volume'] || 1.0).to_f.clamp(0.0, 2.0)) unless audio.empty?
      source = (a['source'] || 'view').to_s
      return done.call(false, 'source must be view, image or render') unless %w[view image render].include?(source)
      return render_then_video(a, job, &done) if source == 'render'

      view = source == 'view'
      img = a['image'].to_s
      return done.call(false, 'Pick a picture for the video') unless view || (File.file?(img) && img =~ IMAGE)

      end_img = a['end_image'].to_s
      return done.call(false, 'The end picture must be a picture file') unless end_img.empty? || (File.file?(end_img) && end_img =~ IMAGE)

      sc, err = ready('still_video.py')
      return done.call(false, err) if err

      dir = new_dir('video', a['folder']) # only once the request is good: a refused one leaves no empty folder
      begin
        if view
          inputs = AIViewRender.capture(File.join(dir, 'inputs'), 'preset' => 'none')
          job.merge!('in' => inputs['view'], 'depth' => inputs['depth'])
        else
          job['in'] = img
        end
      rescue StandardError
        FileUtils.rm_rf(dir)
        raise
      end
      job['end'] = end_img unless end_img.empty?
      enqueue('video', sc, job, dir, &done)
    end

    # source 'render': AI Render this view first, then move through the render, with SketchUp's true depth of the same camera
    def self.render_then_video(a, job, &done)
      sc, err = ready('still_video.py')
      return done.call(false, err) if err

      rid, err = render_job('preset' => (a['preset'] || 'golden').to_s, 'variations' => 1, 'size' => '2k', 'seed' => a['seed'], 'folder' => a['folder'])
      return done.call(false, "The render step: #{err}") unless rid

      job['depth'] = AIViewRender.jobs[rid]['inputs']['depth']
      enqueue('video', sc, job, new_dir('video', a['folder']), { 'in' => rid }, &done)
    end

    # Day to night: two AI renders of this view (same seed and camera: one day mood, one evening), then a video that moves
    # through the view and cross-fades from day to night. Three jobs in the queue, each starts when the one before is done.
    # scenes: 'all' or [names] = the same for every saved scene (three jobs per scene).
    def self.day_night_start(args, &done)
      a = (args || {}).transform_keys(&:to_s)
      day, night = [a['day'] || 'bright', a['night'] || 'evening'].map { |x| AIViewRender::ALIASES.fetch(x.to_s, x.to_s) }
      bad = [day, night] - AIViewRender::PRESETS
      return done.call(false, "Unknown mood #{bad.join(', ')}: #{AIViewRender::PRESETS.join(', ')}") unless bad.empty?

      move = (a['move'] || 'push_in').to_s
      return done.call(false, "move must be one of #{MOVES.join(', ')}") unless MOVES.include?(move)

      sc, err = ready('still_video.py')
      return done.call(false, err) if err

      seed = (a['seed'] || rand(1..99_999)).to_i
      scenes = a['scenes']
      scenes = nil if scenes.respond_to?(:empty?) && scenes.empty? # [] or "" means this view, never every scene
      unless scenes
        ids, err = day_night_here(a, day, night, move, seed, sc)
        return done.call(false, err) unless ids

        return done.call(true, "Day to night: 2 renders, then the video (#{ids.join(', ')})",
                         AIViewRender.public_job(AIViewRender.jobs[ids[2]]).merge('chain' => ids[0, 2]))
      end

      m = Sketchup.active_model
      pages, err = pick_scenes(m, scenes, 6)
      return done.call(false, err) unless pages

      all = []
      failed = each_scene(m, pages) do |pg|
        ids, err = day_night_here(a, day, night, move, seed, sc)
        next "Scene #{pg.name}: #{err}" unless ids

        ids.each { |i| AIViewRender.jobs[i]['scene'] = pg.name }
        all.concat(ids)
        nil
      end
      if failed
        cancel_all(all)
        return done.call(false, failed)
      end
      done.call(true, "Day to night for #{pages.size} scene(s): #{all.size} jobs queued#{@tab_note}", 'ids' => all,
                'jobs' => all.map { |i| AIViewRender.public_job(AIViewRender.jobs[i]) })
    end

    # the three chained jobs for the current camera: [day id, night id, video id] or [nil, error]
    def self.day_night_here(a, day, night, move, seed, sc)
      d_id, err = render_job('preset' => day, 'variations' => 1, 'size' => '2k', 'seed' => seed, 'folder' => a['folder'])
      return [nil, "The day render: #{err}"] unless d_id

      n_id, err = render_job('preset' => night, 'variations' => 1, 'size' => '2k', 'seed' => seed, 'folder' => a['folder'])
      unless n_id
        cancel_all([d_id]) # nothing would follow it
        return [nil, "The night render: #{err}"]
      end
      depth = AIViewRender.jobs[d_id]['inputs']['depth'] # one camera: the same true depth for the day and the night picture
      job = { 'move' => move, 'seconds' => (a['seconds'] || 6).to_f.clamp(1, 20), 'fps' => 24, 'amount' => (a['amount'] || 0.8).to_f.clamp(0.2, 2.0),
              'long' => 1920, 'name' => 'day_night', 'depth' => depth, 'end_depth' => depth }
      v_id = nil
      verr = nil
      enqueue('video', sc, job, new_dir('day_night', a['folder']), { 'in' => d_id, 'end' => n_id }) { |ok, text, data| ok ? v_id = data['id'] : verr = text }
      unless v_id
        cancel_all([d_id, n_id])
        return [nil, "The video step: #{verr}"]
      end
      [[d_id, n_id, v_id], nil]
    end

    # the saved scenes to use: all, or the named ones; [pages, nil] or [nil, error]
    def self.pick_scenes(m, names, limit)
      pages = m.pages.to_a
      return [nil, 'No scenes to use: save views as scenes (View > Animation > Add Scene) first'] if pages.empty?

      wanted = names.nil? || names.to_s == 'all' ? [] : Array(names).map(&:to_s).reject(&:empty?)
      unless wanted.empty?
        pages = pages.select { |pg| wanted.include?(pg.name) }
        return [nil, "No saved scene named #{wanted.join(', ')}: #{m.pages.map(&:name).join(', ')}"] if pages.empty?
      end
      return [nil, "At most #{limit} scenes at once"] if pages.size > limit

      [pages, nil]
    end

    # Runs the block once per scene with that whole scene applied (camera, tags, style, section planes, shadow time; no
    # transition), then puts the owner's live view back exactly, all in one undo step. The block returns nil, or an error text
    # that stops the loop; each_scene returns that text (or nil).
    def self.each_scene(m, pages)
      view = m.active_view
      cam = view.camera
      keep = Sketchup::Camera.new(cam.eye, cam.target, cam.up, cam.perspective?, cam.fov)
      (keep.height = cam.height) rescue nil unless cam.perspective? # an orthographic view keeps its zoom
      if (cam.is_2d? rescue false) # two-point / panned 2D views keep their pan and scale
        (keep.is_2d = true) rescue nil
        (keep.scale_2d = cam.scale_2d) rescue nil
        (keep.center_2d = cam.center_2d) rescue nil
      end
      keep_page = m.pages.selected_page
      @tab_note = keep_page ? '' : ". The scene tab now shows #{pages.last.name} (SketchUp cannot unselect a tab); your view is as it was, so do not Update that scene"
      live = live_view(m)
      # scenes that store hidden geometry or hidden objects change them (two separate scene settings since SketchUp 2020.1)
      hidden = (pages + [keep_page].compact).any? { |pg| (pg.use_hidden_geometry? || pg.use_hidden_objects?) rescue true } ? hidden_now(m) : nil # re-selecting the owner's own scene applies its hidden state too
      po = m.options['PageOptions']
      keep_t = (po['TransitionTime'] rescue nil)
      keep_show = (po['ShowTransition'] rescue nil)
      m.start_operation('AI Studio: scenes', true) # one undo step: an Undo never half-restores the owner's view
      begin
        (po['ShowTransition'] = false) rescue nil
        (po['TransitionTime'] = 0.0) rescue nil
        pages.each do |pg|
          m.pages.selected_page = pg
          err = begin
            yield pg
          rescue StandardError => e
            "Scene #{pg.name}: #{e.class}: #{e.message}"
          end
          return err if err
        end
        nil
      ensure
        # each step on its own: one that fails never leaves the operation open or skips the rest
        (m.pages.selected_page = keep_page if keep_page) rescue nil # the scene tab as it was, then the live view on top of it
        put_back(m, live) rescue nil
        (hidden_back(m, hidden) if hidden) rescue nil
        (view.camera = keep) rescue nil
        (po['TransitionTime'] = keep_t unless keep_t.nil?) rescue nil
        (po['ShowTransition'] = keep_show unless keep_show.nil?) rescue nil
        m.commit_operation
      end
    end

    # Every saved scene (or the named ones) rendered with one mood and seed; with match true every scene after the first
    # takes the first result as its style picture, so the set reads as one project. The owner's view is put back afterwards.
    def self.render_batch(args, &done)
      a = (args || {}).transform_keys(&:to_s)
      m = Sketchup.active_model
      pages, err = pick_scenes(m, a['scenes'], 12)
      return done.call(false, err.sub('use', 'render')) unless pages

      preset = AIViewRender::ALIASES.fetch((a['preset'] || 'morning').to_s, (a['preset'] || 'morning').to_s)
      return done.call(false, "Unknown mood #{preset}: #{AIViewRender::PRESETS.join(', ')}") unless AIViewRender::PRESETS.include?(preset)

      seed = (a['seed'] || rand(1..99_999)).to_i
      ids = []
      failed = each_scene(m, pages) do |pg|
        base = { 'preset' => preset, 'variations' => (a['variations'] || 1).to_i.clamp(1, 3), 'seed' => seed, 'size' => a['size'] || '2k',
                 'aspect' => a['aspect'] || 'view', 'folder' => a['folder'] }
        base['style_ref'] = a['style_ref'] if a['style_ref'].to_s =~ IMAGE && File.file?(a['style_ref'].to_s)
        base.merge!('_after' => { 'style_ref' => ids.first }, 'style_scale' => 0.5) if a['match'] != false && ids.any? && !base['style_ref']
        id, err = render_job(base)
        next "Scene #{pg.name}: #{err}" unless id

        AIViewRender.jobs[id]['scene'] = pg.name
        ids << id
        nil
      end
      if failed
        cancel_all(ids) # the scenes already queued would be an incomplete set
        return done.call(false, failed)
      end
      done.call(true, "#{ids.size} scene(s) queued: #{pages.map(&:name).join(', ')}#{@tab_note}", 'ids' => ids,
                'jobs' => ids.map { |i| AIViewRender.public_job(AIViewRender.jobs[i]) })
    end

    # Words for a concept brief from the current view, read from the model itself: room type, style, the materials in view by
    # surface (largest share first), lamps, and the kind of view. Nothing is invented: what the model does not say is left out.
    def self.describe_view
      hits = AIViewRender.survey(Sketchup.active_model.active_view)
      raise 'the camera sees nothing: point the view at the design' if hits.empty?

      f = AIViewRender.facts(Sketchup.active_model.active_view, hits, {})
      mats = f['materials'].first(5).map { |x| "#{x['words']} #{x['surface']}".strip }.uniq
      kind = { 'top' => 'seen from above', 'closeup' => 'close-up view', 'eye' => 'eye-level view' }[f['view_kind']]
      lamps = f['lights'].size
      style = Sketchup.active_model.get_attribute(ArchitectAI::DICT, 'style') # only a style the model stores (facts defaults it)
      room = f['room_known'] ? f['room_type'].to_s.tr('_', ' ') : nil # facts says 'interior' when no room is tagged: unknown here
      head = "#{style} #{room}".strip
      parts = [head.empty? ? 'a design' : head]
      parts << "with #{mats.join(', ')}" unless mats.empty?
      parts << "#{lamps} light fitting#{'s' unless lamps == 1} in view" if lamps.positive?
      parts << kind if kind
      interior = f['room_known'] && f['view_kind'] != 'top'
      { 'brief' => parts.join(', '), 'discipline' => interior ? 'interior' : 'architecture', 'facts' => f.reject { |k, _| k == 'lights' } }
    end

    def self.pairs(opts) # SketchUp's option objects iterate only with a block (no enumerator)
      out = []
      opts.each_pair { |k, v| out << [k, v] }
      out
    end

    # what selecting a scene changes, as the owner has it now (not as any saved scene has it)
    def self.live_view(m)
      { 'style' => m.styles.selected_style, 'tags' => m.layers.to_a.map { |l| [l, l.visible?] },
        'ro' => pairs(m.rendering_options), 'si' => pairs(m.shadow_info),
        'section' => (m.entities.active_section_plane rescue nil),
        'inner_sections' => m.definitions.reject(&:image?).map { |d| [d, (d.entities.active_section_plane rescue nil)] },
        'folders' => tag_folders(m).map { |f| [f, f.visible?] }, 'axes' => (m.axes.transformation rescue nil) }
    end

    # every tag folder, nested ones too (SketchUp 2021+; none before)
    def self.tag_folders(m)
      return [] unless m.layers.respond_to?(:folders)

      walk = ->(fs) { fs.flat_map { |f| [f] + walk.call(f.folders) } }
      walk.call(m.layers.folders)
    end

    def self.put_back(m, live)
      (m.styles.selected_style = live['style']) rescue nil
      live['tags'].each { |l, v| (l.visible = v) if l.valid? && l.visible? != v rescue nil }
      live['ro'].each { |k, v| (m.rendering_options[k] = v) if m.rendering_options[k] != v rescue nil }
      live['si'].each { |k, v| (m.shadow_info[k] = v) if m.shadow_info[k] != v rescue nil }
      (m.entities.active_section_plane = live['section']) rescue nil
      live['inner_sections'].each { |d, s| (d.entities.active_section_plane = s) if d.valid? && d.entities.active_section_plane != s rescue nil }
      live['folders'].each { |f, v| (f.visible = v) if f.valid? && f.visible? != v rescue nil }
      if (tr = live['axes']) && tr.to_a != (m.axes.transformation.to_a rescue nil)
        (m.axes.set(tr.origin, tr.xaxis, tr.yaxis, tr.zaxis)) rescue nil
      end
    end

    # every drawing element of the model (top level and inside every definition) with whether it is hidden now
    def self.each_element(m, &blk)
      m.entities.each { |e| blk.call(e) if e.is_a?(Sketchup::Drawingelement) }
      m.definitions.each { |d| d.entities.each { |e| blk.call(e) if e.is_a?(Sketchup::Drawingelement) } unless d.image? }
    end

    def self.hidden_now(m)
      out = {}
      each_element(m) { |e| out[e] = true if e.hidden? }
      out
    end

    def self.hidden_back(m, was)
      each_element(m) { |e| ((e.hidden = was.key?(e)) if e.valid? && e.hidden? != was.key?(e)) rescue nil } # one element that refuses never stops the rest
    end

    # what a result was made from: a concept edit's own picture, or the SketchUp view an AI render started from (nil for words)
    def self.before_of(j)
      r = j['result'].is_a?(Hash) ? j['result'] : {}
      init = r['init'].to_s
      return init if r['tool'] == 'concept' && init =~ IMAGE && File.file?(init)
      return nil unless r['tool'] == 'ai_render' || j['kind'] == 'render'

      view = j.dig('inputs', 'view').to_s
      view = (Dir.glob('inputs/view*.png', base: j['dir'].to_s).first&.then { |f| File.join(j['dir'].to_s, f) }).to_s unless File.file?(view) # restored from history (base: a [ in the folder name is not a pattern)
      File.file?(view) ? view : nil
    end

    # a new model material from a tile picture, one tile = size_mm square, in one undo step; never replaces an existing material
    def self.add_material(path, size_mm, name)
      size = size_mm.to_f
      raise ArgumentError, 'size_mm: the real size of one tile, 50 to 10000 mm' unless size.between?(50, 10_000)

      m = Sketchup.active_model
      base = "AI #{name.to_s.gsub(/[^\p{Word} .-]/, ' ').squeeze(' ').strip[0, 40]}".strip
      label = base
      label = "#{base} #{(2..).find { |k| !m.materials["#{base} #{k}"] }}" if m.materials[base]
      m.start_operation("Add material #{label}", true)
      begin
        mat = m.materials.add(label)
        mat.texture = path
        mat.texture.size = size.mm
        mat.set_attribute(ArchitectAI::DICT, 'ai_tile', File.basename(path)) # the file name only: a shared .skp never carries the owner's folders
        m.commit_operation
        mat
      rescue StandardError
        m.abort_operation
        raise
      end
    end

    def self.cancel_all(ids)
      ids.each { |i| AIViewRender.ai_view_render_cancel('id' => i) { |*| nil } }
    end

    # ---- results kept between sessions ----
    def self.history(limit = 60)
      roots = [AIViewRender.out_root, AIViewRender.out_root(File.join(ENV['USERPROFILE'] || Dir.home, 'Documents'))].map { |r| File.dirname(r) }.uniq
      dirs = roots.flat_map do |r| # newest date folders first, and only as many as the list needs: the scan never grows with years of results
        found = []
        Dir.glob('*/', base: r).sort.reverse_each do |day|
          found.concat(Dir.glob('*/status.json', base: File.join(r, day)).map { |f| File.join(r, day, f) }) # base: a [ in a name is not a pattern
          break if found.size >= limit * 2
        end
        found
      end
      items = dirs.sort_by { |f| -File.mtime(f).to_f }.first(limit * 2).filter_map do |f|
        st = (JSON.parse(File.read(f)) rescue nil)
        next unless st && st['stage'] == 'done' && st['result'].is_a?(Hash) && st['result']['ok']

        r = st['result']
        kind = { 'still_video' => 'video', 'concept' => 'concept', 'board' => 'board' }.fetch(r['tool'], 'render')
        { 'kind' => kind, 'dir' => File.dirname(f), 'time' => File.mtime(f).to_f, 'result' => r }
      end
      items.first(limit)
    end

    def self.presets_load = ((JSON.parse(File.read(PRESETS_FILE)) rescue []).select { |x| x.is_a?(Hash) && x['name'] })

    def self.presets_save(list)
      FileUtils.mkdir_p(File.dirname(PRESETS_FILE))
      File.write(PRESETS_FILE, JSON.pretty_generate(list))
      list
    end

    # ---- the window ----
    def self.show(tab = nil)
      @tab = tab.to_s if tab
      @dialog ||= create
      if @dialog.visible?
        @dialog.bring_to_front
        @dialog.execute_script("ST.tab(#{@tab.to_json})") if tab
      else
        @dialog.show # the page (re)loads and asks for 'state', which carries the tab
      end
    end

    def self.create
      d = UI::HtmlDialog.new(dialog_title: 'AI Studio - ARCHITECT AI', preferences_key: 'ArchitectAI_AIStudio', width: 620, height: 780,
                             min_width: 480, min_height: 560, resizable: true, style: UI::HtmlDialog::STYLE_DIALOG)
      d.set_file(File.join(__dir__, 'ui', 'ai_studio.html'))
      d.add_action_callback('st') { |_ctx, json| handle(json) }
      d
    end

    def self.reply(id, ok, text, data = {})
      @dialog&.execute_script("ST.reply(#{JSON.generate(id: id, ok: ok, text: text.to_s, data: data || {})})")
    end

    def self.file_url(path) = "file:///#{URI::DEFAULT_PARSER.escape(path.tr('\\', '/'), %r{[^A-Za-z0-9\-._~/:]})}"

    def self.handle(json)
      msg = JSON.parse(json.to_s)
      id, a = msg['id'], msg['args'] || {}
      case msg['action']
      when 'state' # also the tab to show and the AI jobs still going, so a reopened window keeps following them
        live = AIViewRender.jobs.values.select { |j| %w[queued running].include?(j['status']) }.map { |j| AIViewRender.public_job(j) }
        reply(id, true, AIViewRender.python ? 'Local AI ready' : "Local AI models not found (#{AIViewRender.models_root})",
              'groups' => PRESET_GROUPS, 'hd' => HD, 'tab' => @tab.tap { @tab = nil }, 'jobs' => live, 'disciplines' => DISCIPLINES, 'aspects' => ASPECTS, 'modes' => MODES, 'moves' => MOVES,
              'moods' => AIViewRender::PRESETS, 'render_aspects' => AIViewRender::ASPECTS, 'ready' => !AIViewRender.python.nil?,
              'tile_size' => Units.length(600)) # a material tile's default size, shown in the project unit
      when 'history' # finished results of earlier sessions (status.json in ArchitectAI Renders/<date>/<job>/)
        items = history
        items.each do |it| # known to the window (Open, Animate…); stable ids, so a later session does not add copies
          hid = "h#{Digest::MD5.hexdigest(it['dir'])[0, 12]}"
          next if AIViewRender.jobs.values.any? { |j| j['dir'] && File.expand_path(j['dir']) == File.expand_path(it['dir']) } # already known this session

          AIViewRender.jobs[hid] ||= { 'id' => hid, 'kind' => it['kind'], 'status' => 'done', 'dir' => it['dir'], 'result' => it['result'], 'started' => it['time'] }
        end
        reply(id, true, "#{items.size} earlier result(s)", 'items' => items)
      when 'presets' # the owner's saved settings: {op: list | save (name, tab, settings) | delete (name)}
        list = presets_load
        case a['op']
        when 'save'
          name = a['name'].to_s.strip[0, 60]
          return reply(id, false, 'Give the preset a name') if name.empty?

          list = presets_save(list.reject { |x| x['name'] == name } + [{ 'name' => name, 'tab' => a['tab'].to_s, 'settings' => a['settings'].is_a?(Hash) ? a['settings'] : {} }])
        when 'delete' then list = presets_save(list.reject { |x| x['name'] == a['name'].to_s })
        end
        reply(id, true, "#{list.size} saved preset(s)", 'presets' => list)
      when 'scenes'
        reply(id, true, '', 'scenes' => Sketchup.active_model.pages.map(&:name))
      when 'model_from' # a result picture into FurniMaker, ready to make a model from it
        path = File.expand_path(a['path'].to_s)
        return reply(id, false, 'Choose a picture result first') unless path =~ IMAGE && File.file?(path)

        FurniMaker.show_photo(path)
        reply(id, true, 'FurniMaker opened with this picture')
      when 'pick'
        if a['kind'] == 'sound'
          path = UI.openpanel(a['title'] || 'Sound', '', 'Sound|*.mp3;*.wav;*.m4a;*.aac;*.ogg;*.flac||')
          return reply(id, path && path =~ AUDIO ? true : false, path ? File.basename(path) : 'No sound chosen', 'path' => path)
        end
        path = UI.openpanel(a['title'] || 'Picture', '', 'Pictures|*.png;*.jpg;*.jpeg;*.webp;*.bmp||')
        path && path =~ IMAGE ? reply(id, true, File.basename(path), 'path' => path, 'url' => file_url(path)) : reply(id, false, 'No picture chosen')
      when 'describe_view' # a concept brief from the model's own view facts
        reply(id, true, 'Brief written from this view', describe_view)
      when 'open'
        path = File.expand_path(a['path'].to_s) # resolves ".." before the check
        known = path =~ RESULT && AIViewRender.jobs.values.any? { |j| j['dir'] && path.start_with?("#{File.expand_path(j['dir'])}/") }
        return reply(id, false, 'Only AI Studio results can be opened from here') unless known && File.file?(path)

        UI.openURL(file_url(a['folder'] ? File.dirname(path) : path))
        reply(id, true, 'Opened')
      when 'before' # the picture a result was made from, for the before / after compare
        path = File.expand_path(a['path'].to_s)
        j = AIViewRender.jobs.values.find { |x| x['dir'] && path.start_with?("#{File.expand_path(x['dir'])}/") }
        return reply(id, false, 'Only AI Studio results can be compared') unless j && outputs_of(j).include?(path) && File.file?(path)

        src = before_of(j)
        gone = !j.dig('result', 'init').to_s.empty? && j.dig('result', 'init') != 'view' && !src
        src ? reply(id, true, '', 'path' => src, 'url' => file_url(src)) : reply(id, false, gone ? 'The picture it was made from is no longer there' : 'This result was made from words only: nothing to compare with')
      when 'material_from' # a seamless tile result into the model's materials, at its real size (painting it stays the owner's step)
        path = File.expand_path(a['path'].to_s)
        j = AIViewRender.jobs.values.find { |x| x['dir'] && path.start_with?("#{File.expand_path(x['dir'])}/") }
        return reply(id, false, 'Only an AI Studio material result can be added') unless j && outputs_of(j).include?(path) && path =~ IMAGE && File.file?(path) && j.dig('result', 'op') == 'tile'

        # the window sends the tile size as typed, in the project unit ("600 mm", "2'"); scripts may still send size_mm
        mm = a['size'].to_s.strip.empty? ? a['size_mm'].to_f : Units.parse(a['size'], 'Tile size').to_mm
        mat = add_material(path, mm, a['name'].to_s.strip.empty? ? j.dig('result', 'brief') : a['name'])
        reply(id, true, "#{mat.display_name} added to the model's materials (#{Units.length(mm)} a tile): paint it with the Paint Bucket or the Inspector's Replace material",
              'material' => mat.name)
      when 'urls' # file:// links for result thumbnails
        reply(id, true, '', 'urls' => Array(a['paths']).to_h { |p| [p, file_url(p.to_s)] })
      when 'furnimaker'
        FurniMaker.show
        reply(id, true, 'FurniMaker opened')
      when 'room_generator'
        RoomGenerator.show
        reply(id, true, 'Room Generator opened')
      else
        name = msg['action'].to_s
        return reply(id, false, "Not an AI Studio action: #{name}") unless ACTIONS.include?(name)

        Actions::PUBLIC.fetch(name).call(a) do |ok, text, data = nil|
          if name == 'command_plan' && ok && data.is_a?(Hash) && data['steps'].is_a?(Array) # mark the steps that change the model
            cat = Commander.catalog
            data = data.merge('steps' => data['steps'].map { |s| s.is_a?(Hash) ? s.merge('changes' => cat.dig(s['action'], 1) == true) : s })
          end
          reply(id, ok, text, data)
        end
      end
    rescue StandardError => e # a bad message included: the page's handler still gets an answer
      id ||= json.to_s[/"id"\s*:\s*(\d+)/, 1]&.to_i # unparsable JSON: its id read from the text
      reply(id, false, "#{e.class}: #{e.message}")
    end
  end

  module Actions
    def self.ai_concept_start(args, &done) = guard(done) { AIStudio.concept_start(args, &done) }
    def self.ai_video_start(args, &done) = guard(done) { AIStudio.video_start(args, &done) }
    def self.ai_day_night_start(args, &done) = guard(done) { AIStudio.day_night_start(args, &done) }
    def self.ai_render_batch(args, &done) = guard(done) { AIStudio.render_batch(args, &done) }
    def self.ai_board_start(args, &done) = guard(done) { AIStudio.board_start(args, &done) }

    def self.ai_studio_open(args, &done)
      guard(done) do
        AIStudio.show(args && args['tab'])
        done.call(true, 'AI Studio is open in its own window')
      end
    end
  end
end
