# AI Studio runtime check, run inside a separate hidden SketchUp by tools/studio_runtime_check.py (never the owner's windows).
# Loads the staged package like check_load.rb, points the job table, presets and outputs at a temp folder (the owner's
# ai_jobs.json, studio_presets.json and ArchitectAI Renders folders are never touched), then exercises the Ruby side:
# validation, the trust checks, the Command bar catalog and checks, saved presets, the job chain rules, save / restore,
# scene batches and day-to-night chains (queued, then cancelled: the cascade), and one real local-GPU concept job with a
# chained video job that waits for it. Writes "PASS name" / "FAIL name: why" lines, then "done", to ARCHITECT_AI_CHECK_OUT.
require 'json'
require 'fileutils'

UI.start_timer(5, false) do
  dir = ENV['ARCHITECT_AI_CHECK_DIR'].to_s
  out = ENV['ARCHITECT_AI_CHECK_OUT'].to_s
  tmp = ENV['ARCHITECT_AI_TEST_OUTDIR'].to_s
  lines = []
  finish = lambda do
    File.write(out, (lines + ['done']).join("\n"))
  end
  check = lambda do |name, &blk|
    File.write(out, (lines + ["RUNNING #{name}"]).join("
")) # progress on disk: a hang shows where it stopped
    r = blk.call
    lines << (r == true ? "PASS #{name}" : "FAIL #{name}: #{r.inspect[0, 300]}")
    File.write(out, lines.join("
"))
  rescue Exception => e # rubocop:disable Lint/RescueException
    lines << "FAIL #{name}: #{e.class}: #{e.message[0, 300]} #{e.backtrace&.first}"
  end
  begin
    File.read(File.join(dir, 'main.rb'))[/%w\[([^\]]+)\]/, 1].to_s.split.each { |f| load File.join(dir, "#{f}.rb") }
    A = ArchitectAI
    FileUtils.mkdir_p(tmp)
    [[A::AIViewRender, :JOBS_FILE, 'ai_jobs.json'], [A::AIStudio, :PRESETS_FILE, 'studio_presets.json']].each do |mod, c, f|
      mod.send(:remove_const, c)
      mod.const_set(c, File.join(tmp, f))
    end
    A::AIViewRender.instance_variable_set(:@jobs, {})
    A::AIViewRender.instance_variable_set(:@queue, [])
    replies = []
    real_reply = A::AIStudio.method(:reply) # put back for the real window (CEF) check at the end
    A::AIStudio.define_singleton_method(:reply) { |id, ok, text, data = {}| replies << [id, ok, text, data] }
    call = lambda do |name, args|
      res = nil
      A::Actions::PUBLIC.fetch(name).call(args) { |ok, text, data = nil| res = [ok, text, data] }
      res
    end
    folder = File.join(tmp, 'out')

    check.call('catalog has the AI Studio actions') do
      miss = %w[ai_concept_start ai_video_start ai_day_night_start ai_render_batch ai_studio_open] - A::Commander.catalog.keys
      miss.empty? || miss
    end
    check.call('command check refuses a picture path the AI wrote, allows style_ref auto') do
      bad = (A::Commander.check([{ 'action' => 'ai_concept_start', 'args' => { 'brief' => 'x', 'style_ref' => 'C:/Windows/win.ini' } }], []) rescue $!.message)
      ok = A::Commander.check([{ 'action' => 'ai_view_render_start', 'args' => { 'style_ref' => 'auto' } }], [])
      bad.is_a?(String) && bad.include?('must be a photo you attached') && ok.is_a?(Array) || [bad, ok]
    end
    check.call('command check keeps a listed choice (init view) but refuses a path in init') do
      ok = A::Commander.check([{ 'action' => 'ai_view_render_start', 'args' => { 'init' => 'view' } }], [])
      bad = (A::Commander.check([{ 'action' => 'ai_view_render_start', 'args' => { 'init' => 'C:/x.png' } }], []) rescue $!.message)
      ok.is_a?(Array) && bad.is_a?(String) || [ok, bad]
    end
    check.call('a plan never carries consent to send a picture to a cloud service (only the owner gives it)') do
      s = A::Commander.check([{ 'action' => 'ai_view_render_start', 'args' => { 'engine' => 'cloud', 'consent' => true } }], [])
      (s[0]['args'].key?('consent') == false && s[0]['args']['engine'] == 'cloud' && s[0]['why'].include?('consent removed')) || s
    end
    check.call('concept refuses an empty brief, a bad op, a fill without a mask, a bad mask') do
      r = [call.call('ai_concept_start', { 'brief' => '' }), call.call('ai_concept_start', { 'brief' => 'x', 'op' => 'blend' }),
           call.call('ai_concept_start', { 'brief' => 'x', 'op' => 'fill', 'init' => __FILE__ })]
      png = File.join(tmp, 'p.png')
      File.binwrite(png, "\x89PNG\r\n\x1a\n".b + "\0" * 64)
      r << call.call('ai_concept_start', { 'brief' => 'x', 'op' => 'fill', 'init' => png, 'mask_png' => 'data:text/html;base64,PHA+', 'folder' => folder })
      left = Dir.glob(File.join(folder, '**', 'concept_*'))
      r.all? { |x| x && x[0] == false } && left.empty? || [r.map { |x| x && x[0..1] }, left]
    end
    check.call('video refuses a bad effect, a bad source, a missing picture') do
      r = [call.call('ai_video_start', { 'effects' => ['lava'] }), call.call('ai_video_start', { 'source' => 'tv' }),
           call.call('ai_video_start', { 'source' => 'image', 'image' => File.join(tmp, 'none.png') })]
      r.all? { |x| x[0] == false } || r
    end
    check.call('window: a bad message still gets an answer') do
      replies.clear
      A::AIStudio.handle('{not json')
      replies.size == 1 && replies[0][1] == false || replies
    end
    check.call('window: open refuses paths outside a job folder') do
      replies.clear
      jd = File.join(tmp, 'jobdir')
      FileUtils.mkdir_p(jd)
      File.write(File.join(tmp, 'outside.png'), 'x')
      A::AIViewRender.jobs['tjob'] = { 'id' => 'tjob', 'status' => 'done', 'dir' => jd }
      A::AIStudio.handle(JSON.generate('id' => 1, 'action' => 'open', 'args' => { 'path' => File.join(jd, '..', 'outside.png') }))
      A::AIStudio.handle(JSON.generate('id' => 2, 'action' => 'open', 'args' => { 'path' => "#{jd}_x/a.png" }))
      A::AIStudio.handle(JSON.generate('id' => 3, 'action' => 'command_attach', 'args' => {}))
      A::AIViewRender.jobs.delete('tjob')
      replies.size == 3 && replies.none? { |r| r[1] } || replies
    end
    check.call('saved presets: save, list, delete') do
      replies.clear
      A::AIStudio.handle(JSON.generate('id' => 1, 'action' => 'presets', 'args' => { 'op' => 'save', 'name' => 'Dusk', 'tab' => 'concept', 'settings' => { 'c-mode' => 'fast' } }))
      A::AIStudio.handle(JSON.generate('id' => 2, 'action' => 'presets', 'args' => { 'op' => 'list' }))
      A::AIStudio.handle(JSON.generate('id' => 3, 'action' => 'presets', 'args' => { 'op' => 'delete', 'name' => 'Dusk' }))
      n = replies.map { |r| r[3]['presets'].size }
      n == [1, 1, 0] && File.file?(A::AIStudio::PRESETS_FILE) || [n, replies]
    end
    check.call('state reply: groups, tab once, live jobs') do
      replies.clear
      A::AIStudio.instance_variable_set(:@tab, 'video')
      A::AIStudio.handle(JSON.generate('id' => 1, 'action' => 'state', 'args' => {}))
      A::AIStudio.handle(JSON.generate('id' => 2, 'action' => 'state', 'args' => {}))
      d1, d2 = replies[0][3], replies[1][3]
      d1['tab'] == 'video' && d2['tab'].nil? && d1['groups'].is_a?(Hash) && d1['jobs'].is_a?(Array) || [d1['tab'], d2['tab']]
    end
    check.call('chain rules: wait, fail with reason, ready') do
      jr = A::AIViewRender
      jr.jobs['d1'] = { 'id' => 'd1', 'status' => 'queued' }
      jr.jobs['d2'] = { 'id' => 'd2', 'status' => 'failed' }
      jr.jobs['d3'] = { 'id' => 'd3', 'status' => 'done', 'result' => { 'ok' => true, 'outputs' => [{ 'path' => 'x.png' }] } }
      r = [jr.blocked({ 'after' => { 'in' => 'd1' } }), jr.blocked({ 'after' => { 'in' => 'd2' } }), jr.blocked({ 'after' => { 'in' => 'd3' } }),
           jr.blocked({ 'after' => { 'in' => 'nope' } }), jr.result_image(jr.jobs['d3'])]
      %w[d1 d2 d3].each { |k| jr.jobs.delete(k) }
      r[0] == :wait && r[1].is_a?(String) && r[2].nil? && r[3].is_a?(String) && r[4] == 'x.png' || r
    end
    check.call('chains accept only in / end / style_ref and existing jobs') do
      jr = A::AIViewRender
      jr.jobs['k1'] = { 'id' => 'k1', 'status' => 'done' }
      r = [jr.chain({ 'out_dir' => 'k1', 'in' => 'k1' }), jr.chain({ 'in' => 'nope' }), jr.chain('x')]
      jr.jobs.delete('k1')
      r == [{ 'in' => 'k1' }, nil, nil] || r
    end
    check.call('a failed look-match step does not stop the later scenes') do
      jr = A::AIViewRender
      jr.jobs['m1'] = { 'id' => 'm1', 'status' => 'rejected' }
      r = jr.blocked({ 'after' => { 'style_ref' => 'm1' } })
      jr.jobs.delete('m1')
      r.nil? || r
    end
    check.call('restored jobs: what runs is worked out again, never read from the file') do
      jr = A::AIViewRender
      File.write(jr::JOBS_FILE, JSON.generate('r1' => { 'id' => 'r1', 'kind' => 'concept', 'status' => 'done', 'dir' => tmp, 'started' => Time.now.to_f,
                                                        '_py' => 'C:/evil.exe', '_sc' => 'C:/evil.py' }))
      back = jr.restore
      ok = back['r1'] && back['r1']['_py'] == jr.python && back['r1']['_sc'].to_s.end_with?('concept.py')
      File.delete(jr::JOBS_FILE)
      ok || back['r1']
    end
    check.call('job table saved and restored') do
      jr = A::AIViewRender
      jr.jobs['s1'] = { 'id' => 's1', 'status' => 'queued', 'dir' => tmp, 'started' => Time.now.to_f, '_waiter' => Object.new }
      jr.save
      jr.instance_variable_set(:@jobs, nil)
      jr.instance_variable_set(:@queue, [])
      back = jr.jobs.dup # a copy: the table itself is cleaned up below
      q = jr.queue.dup
      jr.jobs.delete('s1')
      jr.queue.clear
      back.key?('s1') && q == ['s1'] && !back['s1'].key?('_waiter') || [back.keys, q]
    end

    # ---- a model with something to look at, two scenes ----
    m = Sketchup.active_model
    g = m.entities.add_group
    f = g.entities.add_face([0, 0, 0], [3000.mm, 0, 0], [3000.mm, 3000.mm, 0], [0, 3000.mm, 0])
    f.pushpull(-2500.mm)
    v = m.active_view
    v.camera = Sketchup::Camera.new([6000.mm, -5000.mm, 3000.mm], [1500.mm, 1500.mm, 1200.mm], [0, 0, 1])
    m.pages.add('A')
    v.camera = Sketchup::Camera.new([-4000.mm, -5000.mm, 2500.mm], [1500.mm, 1500.mm, 1200.mm], [0, 0, 1])
    m.pages.add('B')
    eye = v.camera.eye.to_a

    check.call('scene batch: queued with the look chain, camera and live view put back') do
      tag = m.layers.add('studio_check_tag')
      m.pages.selected_page = m.pages['A']
      tag.visible = false
      m.pages['A'].update(32) # scene A saves the tag hidden (PAGE_USE_HIDDEN_LAYERS)
      tag.visible = true # the owner's live view shows it: the batch must give that back
      v.camera = Sketchup::Camera.new([-4000.mm, -5000.mm, 2500.mm], [1500.mm, 1500.mm, 1200.mm], [0, 0, 1])
      eye = v.camera.eye.to_a
      r = call.call('ai_render_batch', { 'preset' => 'bright', 'match' => true, 'folder' => folder })
      live_ok = tag.visible? == true
      ids = r && r[2] && r[2]['ids']
      jobs = Array(ids).map { |i| A::AIViewRender.jobs[i] }
      chained = jobs[1] && jobs[1]['after'] == { 'style_ref' => ids[0] }
      back = v.camera.eye.to_a.zip(eye).all? { |a, b| (a - b).abs < 1e-6 }
      Array(ids).each { |i| call.call('ai_view_render_cancel', { 'id' => i }) }
      r[0] && ids.size == 2 && chained && jobs.all? { |j| j['scene'] } && back && live_ok || [r, chained, back, live_ok]
    end
    check.call('describe this view: a brief from the model, nothing invented') do
      d = A::AIStudio.describe_view
      d['brief'].is_a?(String) && !d['brief'].empty? && %w[interior architecture].include?(d['discipline']) && !d['brief'].include?('modern') || d
    end
    check.call('sound and upscale requests are checked') do
      r = [call.call('ai_video_start', { 'audio' => File.join(tmp, 'p.png') }), call.call('ai_concept_start', { 'op' => 'upscale', 'init' => File.join(tmp, 'p.png') }),
           call.call('ai_concept_start', { 'op' => 'upscale', 'init' => File.join(tmp, 'p.png'), 'hd' => '16k' })]
      r.all? { |x| x[0] == false } || r.map { |x| x[0..1] }
    end
    check.call('day to night for every scene: 3 chained jobs per scene, view put back, all cancelled cleanly') do
      r = call.call('ai_day_night_start', { 'scenes' => 'all', 'seconds' => 3, 'folder' => folder })
      ids = Array(r && r[2] && r[2]['ids'])
      scenes = ids.map { |i| A::AIViewRender.jobs[i]['scene'] }.uniq
      back = v.camera.eye.to_a.zip(eye).all? { |p, q| (p - q).abs < 1e-6 }
      ids.each { |i| call.call('ai_view_render_cancel', { 'id' => i }) }
      r[0] && ids.size == 3 * m.pages.size && scenes.size == m.pages.size && back || [r && r[0..1], ids.size, scenes, back]
    end
    check.call('day to night: three chained jobs; cancelling the renders fails the video with a reason') do
      r = call.call('ai_day_night_start', { 'seconds' => 3, 'folder' => folder })
      vid = r && r[2] && r[2]['id']
      chain = r && r[2] && r[2]['chain']
      vj = A::AIViewRender.jobs[vid]
      ok = r[0] && chain.size == 2 && vj['after'] == { 'in' => chain[0], 'end' => chain[1] }
      chain.each { |i| call.call('ai_view_render_cancel', { 'id' => i }) }
      reason = A::AIViewRender.blocked(vj)
      call.call('ai_view_render_cancel', { 'id' => vid })
      ok && reason.is_a?(String) && reason.include?('cancelled') || [r && r[0..1], vj && vj['after'], reason]
    end

    # ---- round 3: before / after, board, seamless material, hidden objects after a scene batch ----
    shot = File.join(tmp, 'res', 'view_shot.png')
    FileUtils.mkdir_p(File.dirname(shot))
    v.write_image(filename: shot, width: 640, height: 400, antialias: false)
    fake = lambda do |id, result, extra = {}|
      jd = File.join(tmp, 'res', id)
      FileUtils.mkdir_p(jd)
      pic = File.join(jd, "#{id}.png")
      FileUtils.cp(shot, pic)
      A::AIViewRender.jobs[id] = { 'id' => id, 'kind' => 'concept', 'status' => 'done', 'dir' => jd, 'started' => Time.now.to_f,
                                   'result' => { 'ok' => true, 'tool' => 'concept', 'outputs' => [{ 'path' => pic }] }.merge(result) }.merge(extra)
      pic
    end
    words = fake.call('fwords', { 'op' => 'text', 'brief' => 'a pavilion' })
    edit = fake.call('fedit', { 'op' => 'fill', 'brief' => 'lawn', 'init' => shot })
    rend = fake.call('frend', { 'tool' => 'ai_render', 'mood' => 'Morning' }, 'kind' => 'render')
    FileUtils.mkdir_p(File.join(tmp, 'res', 'frend', 'inputs'))
    FileUtils.cp(shot, File.join(tmp, 'res', 'frend', 'inputs', 'view.png'))
    tile = fake.call('ftile', { 'op' => 'tile', 'brief' => 'honed travertine' })

    check.call('before / after: an edit shows its own picture, a render its SketchUp view, words have none') do
      replies.clear
      [edit, rend, words, File.join(tmp, 'outside.png')].each_with_index { |pth, i| A::AIStudio.handle(JSON.generate('id' => i, 'action' => 'before', 'args' => { 'path' => pth })) }
      got = replies.map { |r| [r[1], r[3]['path']] }
      same = ->(x, y) { x && File.identical?(x, y) } # a short (8.3) and a long spelling of one file are the same picture
      got[0][0] && same.call(got[0][1], shot) && got[1][0] && same.call(got[1][1], File.join(tmp, 'res', 'frend', 'inputs', 'view.png')) &&
        got[2][0] == false && got[3][0] == false || got
    end
    check.call('seamless material: a tile result becomes a model material of its real size in one undo step; others refused') do
      replies.clear
      A::AIStudio.handle(JSON.generate('id' => 1, 'action' => 'material_from', 'args' => { 'path' => words, 'size_mm' => 600 }))
      A::AIStudio.handle(JSON.generate('id' => 2, 'action' => 'material_from', 'args' => { 'path' => tile, 'size_mm' => 10 }))
      A::AIStudio.handle(JSON.generate('id' => 3, 'action' => 'material_from', 'args' => { 'path' => tile, 'size_mm' => 600, 'name' => 'honed travertine' }))
      name = replies[2] && replies[2][3] && replies[2][3]['material']
      mat = name && m.materials[name]
      width = mat && mat.texture && mat.texture.width.to_mm
      Sketchup.undo
      gone = m.materials[name.to_s].nil?
      replies[0][1] == false && replies[1][1] == false && replies[2][1] && width && (width - 600).abs < 1 && gone ||
        [replies.map { |r| r[1..2] }, width, gone]
    end
    check.call('board: only AI Studio results, runs at once (never waits for the GPU queue), A3 pages and a PDF') do
      bad = call.call('ai_board_start', { 'paths' => [File.join(tmp, 'outside.png')], 'folder' => folder })
      A::AIViewRender.queue << 'zz_waiting' # a GPU job waiting must not hold a CPU board back
      r = call.call('ai_board_start', { 'paths' => [words, rend, edit], 'per_page' => 2, 'title' => 'Check board', 'folder' => folder })
      A::AIViewRender.queue.delete('zz_waiting')
      bj = r && r[2] && A::AIViewRender.jobs[r[2]['id']]
      first = bj && bj['status']
      t0 = Time.now
      until !bj || %w[done failed].include?(bj['status']) || Time.now - t0 > 60
        sleep 0.5
        A::AIViewRender.refresh(bj)
      end
      res = bj && bj['result'] || {}
      cap = (JSON.parse(File.read(bj['job']))['pictures'].map { |x| x['caption'] } rescue nil)
      bad[0] == false && first == 'running' && bj['status'] == 'done' && res['pages'] == 2 && File.file?(res['pdf'].to_s) &&
        cap && cap[0].start_with?('Concept') && cap[1].include?('Morning') || [bad && bad[0..1], first, bj && bj['status'], res, cap]
    end
    check.call('board by ids and last n: never a video frame, an input pass or the same picture twice; a CPU board never holds GPU jobs') do
      vid_png = fake.call('fvideo', { 'tool' => 'still_video', 'outputs' => [] }, 'kind' => 'video')
      A::AIViewRender.jobs['fvideo']['result']['outputs'] = [{ 'path' => vid_png.sub('.png', '.mp4'), 'poster' => vid_png }]
      by_vid = call.call('ai_board_start', { 'ids' => ['fvideo'], 'folder' => folder })
      depth = File.join(tmp, 'res', 'frend', 'inputs', 'view.png')
      by_input = call.call('ai_board_start', { 'paths' => [depth], 'folder' => folder })
      A::AIViewRender.jobs['hdup'] = A::AIViewRender.jobs['fwords'].merge('id' => 'hdup') # the same folder known twice (history)
      r = call.call('ai_board_start', { 'last' => 10, 'folder' => folder })
      bj = r && r[2] && A::AIViewRender.jobs[r[2]['id']]
      gpu = A::AIViewRender.gpu_state # the board is running now: only GPU jobs make the card busy
      pics = (JSON.parse(File.read(bj['job']))['pictures'] rescue [])
      t0 = Time.now
      until !bj || %w[done failed].include?(bj['status']) || Time.now - t0 > 60
        sleep 0.5
        A::AIViewRender.refresh(bj)
      end
      %w[fvideo hdup].each { |k| A::AIViewRender.jobs.delete(k) }
      paths = pics.map { |x| x['path'] }
      by_vid[0] == false && by_input[0] == false && paths.size == paths.uniq.size && paths.size == 4 && !paths.include?(vid_png) &&
        gpu['ours'].nil? && pics.any? { |x| x['caption'].start_with?('Seamless material') } ||
        [by_vid && by_vid[0..1], by_input && by_input[0..1], paths.map { |x| File.basename(x) }, gpu, pics.map { |x| x['caption'] }]
    end
    check.call('scene batch puts back loose geometry a scene stores as hidden geometry only') do
      face = m.entities.add_face([9000.mm, 0, 0], [9500.mm, 0, 0], [9500.mm, 500.mm, 0])
      face.hidden = true
      gp = m.pages.add('HideFace')
      gp.update(1 | 16) # camera and hidden geometry only (not hidden objects)
      gp.use_hidden_objects = false rescue nil
      face.hidden = false
      seen = nil
      A::AIStudio.each_scene(m, [gp]) { |_pg| seen = face.hidden?; nil }
      back = face.hidden?
      m.pages.erase(gp)
      face.erase!
      seen == true && back == false || [seen, back, (gp.use_hidden_geometry? rescue :na)]
    end
    check.call('scene batch puts back objects a scene hides') do
      box = m.entities.add_group
      box.entities.add_face([0, 0, 0], [500.mm, 0, 0], [500.mm, 500.mm, 0])
      box.hidden = true
      hp = m.pages.add('HideBox')
      hp.update(1 | 16 | 256) # camera, hidden geometry, hidden objects
      box.hidden = false # the owner shows it again
      seen = nil
      A::AIStudio.each_scene(m, [hp]) { |_pg| seen = box.hidden?; nil }
      back = box.hidden?
      m.pages.erase(hp)
      box.erase!
      seen == true && back == false || [seen, back]
    end
    check.call('board by ids takes every picture a result shows in the gallery, never a variation that failed the geometry gate') do
      rd = File.join(tmp, 'res', 'fvars')
      FileUtils.mkdir_p(rd)
      fin, ok_v, bad_v = %w[final v1 v2].map { |n| File.join(rd, "#{n}.png").tap { |f| FileUtils.cp(shot, f) } }
      A::AIViewRender.jobs['fvars'] = { 'id' => 'fvars', 'kind' => 'render', 'status' => 'done', 'dir' => rd, 'started' => Time.now.to_f,
                                        'result' => { 'ok' => true, 'tool' => 'ai_render', 'final' => fin,
                                                      'variations' => [{ 'path' => ok_v, 'gate' => { 'pass' => true } }, { 'path' => bad_v, 'gate' => { 'pass' => false } }] } }
      r = call.call('ai_board_start', { 'ids' => ['fvars'], 'folder' => folder })
      bj = r && r[2] && A::AIViewRender.jobs[r[2]['id']]
      names = (JSON.parse(File.read(bj['job']))['pictures'].map { |x| File.basename(x['path']) } rescue nil)
      t0 = Time.now
      until !bj || %w[done failed].include?(bj['status']) || Time.now - t0 > 60
        sleep 0.5
        A::AIViewRender.refresh(bj)
      end
      A::AIViewRender.jobs.delete('fvars')
      names == %w[final.png v1.png] || [r && r[0..1], names]
    end
    check.call('scene batch puts back the axes, tag folders and a section plane active inside a group') do
      ax0 = m.axes.transformation
      m.axes.set([0, 0, 0], X_AXIS, Y_AXIS, Z_AXIS)
      fold = (m.layers.add_folder('AIS folder') rescue nil)
      grp = m.entities.add_group
      grp.entities.add_face([0, 0, 0], [300.mm, 0, 0], [300.mm, 300.mm, 0])
      sp = grp.entities.add_section_plane([[0, 0, 100.mm], [0, 0, 1]])
      grp.entities.active_section_plane = sp
      fold.visible = false if fold
      sc = m.pages.add('AxesScene')
      sc.update(1 | 8 | 32 | 64) # camera, axes, visible tags, active section planes
      # the owner then moves the axes, shows the folder and turns the group's section off
      m.axes.set([1000.mm, 0, 0], X_AXIS, Y_AXIS, Z_AXIS)
      fold.visible = true if fold
      grp.entities.active_section_plane = nil
      seen = nil
      A::AIStudio.each_scene(m, [sc]) { |_pg| seen = [m.axes.origin.x.to_mm.round, fold&.visible?, !grp.entities.active_section_plane.nil?]; nil }
      back = [m.axes.origin.x.to_mm.round, fold&.visible?, !grp.entities.active_section_plane.nil?]
      m.pages.erase(sc)
      grp.erase!
      (m.layers.remove_folder(fold) rescue nil) if fold
      m.axes.set(ax0.origin, ax0.xaxis, ax0.yaxis, ax0.zaxis)
      back == [1000, (fold ? true : nil), false] || [seen, back]
    end
    check.call('history reads only the newest date folders it needs') do
      root = File.join(tmp, 'hist')
      %w[2020-01-01 2026-12-01 2026-12-02].each_with_index do |day, i|
        3.times do |k|
          jd = File.join(root, 'ArchitectAI Renders', day, "j#{i}#{k}")
          FileUtils.mkdir_p(jd)
          sj = File.join(jd, 'status.json')
          File.write(sj, JSON.generate('stage' => 'done', 'result' => { 'ok' => true, 'tool' => 'concept' }))
          File.utime(Time.now + 3600, Time.now + 3600, sj) if day.start_with?('2020') # newest by time: it would come first if it were read
        end
      end
      old_root = A::AIViewRender.method(:out_root)
      A::AIViewRender.define_singleton_method(:out_root) { |*_| File.join(root, 'ArchitectAI Renders', 'today') }
      items = A::AIStudio.history(2) # 2 wanted, so at most 4 read: the newest day (3) and the next (3), never 2020
      A::AIViewRender.define_singleton_method(:out_root, old_root)
      days = items.map { |it| File.basename(File.dirname(it['dir'])) }.uniq
      items.size == 2 && !days.include?('2020-01-01') || [items.size, days]
    end
    # ---- round 4: site tools along a run ----
    tc = ->(n, a) { A::Procedural::Tools.call(n, a, m) }
    made = []
    keep = ->(r) { made << m.active_entities.to_a.last if r[0]; r }
    sq = [[200_000, 0, 0], [210_000, 0, 0], [210_000, 10_000, 0], [200_000, 10_000, 0]]
    check.call('picket fence round a 10 m square: posts at no more than 2.4 m, every gap 60 mm or less, one undo step') do
      before = m.active_entities.size
      r = keep.call(tc.call('proc_fence', { 'style' => 'picket', 'points' => sq, 'closed' => true }))
      f = r[2] || {}
      g = made.last
      h = g && (g.bounds.depth.to_mm.round)
      Sketchup.undo
      made.pop
      undone = m.active_entities.size == before
      r[0] && f['length_m'] == 40.0 && f['posts'] == 20 && f['max_clear_gap_mm'] <= 60 && f['pickets'] > 200 && h == 1250 && undone || [r[0..2], h, undone]
    end
    check.call('balustrade, glass railing and boundary wall build with their quantities') do
      rs = %w[balustrade glass wall picket].each_with_index.map do |s, i| # each on its own run, so each can be seen
        keep.call(tc.call('proc_fence', { 'style' => s, 'points' => [[200_000, 20_000 + i * 6000, 0], [210_000, 20_000 + i * 6000, 0]] }))
      end
      w = rs[2][2] || {}
      names = made.last(4).map { |g| g&.entities&.grep(Sketchup::Group)&.map(&:name)&.sort }
      want = [['Balusters', 'Bottom rail', 'Handrail', 'Newels'], ['Clamps', 'Glass', 'Posts', 'Top rail'],
              ['Coping', 'Footing', 'Foundation wall', 'Pier caps', 'Piers', 'Wall'], ['Pickets', 'Post caps', 'Posts', 'Rails']]
      # every part a closed solid: SketchUp's own manifold test on each part group
      bad = made.last(4).flat_map { |g| g.entities.grep(Sketchup::Group).reject { |p| p.manifold? && p.volume.positive? }.map(&:name) }
      rs.all?(&:first) && rs[0][2]['max_clear_gap_mm'] <= 100 && rs[1][2]['glass_panels'] == 7 && rs[1][2]['clamps'] == 28 && w['piers'] == 5 &&
        (w['wall_m3'] - 3.46).abs < 0.01 && w['footing_m3'] == 1.8 && names == want && bad.empty? || # wall_m3 net of the piers
        [rs.map(&:first), rs[0][2]&.values_at('max_clear_gap_mm'), rs[1][2]&.values_at('glass_panels', 'clamps'), w.values_at('piers', 'wall_m3', 'footing_m3'), names, bad]
    end
    check.call('picket fence with a 3 m two-leaf gate: gate parts are closed solids, the opening is clear, one undo step') do
      before = m.active_entities.size
      r = tc.call('proc_fence', { 'style' => 'picket', 'points' => [[200_000, 50_000, 0], [212_000, 50_000, 0]], 'gate_at' => 6000, 'gate_width' => 3000 })
      g = r[0] && m.active_entities.to_a.last
      ps = g ? g.entities.grep(Sketchup::Group) : []
      gate = ps.select { |p| p.name.start_with?('Gate') }
      solid = gate.reject { |p| p.manifold? && p.volume.positive? }.map(&:name) # the parts that are not closed solids
      # nothing but the gate (and the post caps over it) between the gate posts' faces (x 204 500 .. 207 500 mm)
      clear = ps.reject { |p| p.name.start_with?('Gate') || p.name.end_with?('caps') }.none? { |p| p.entities.grep(Sketchup::Face).any? { |fc| fc.vertices.any? { |v| x = v.position.x.to_mm; x > 204_501 && x < 207_499 } } }
      f = r[2] || {}
      names = gate.map(&:name).sort # read before Undo deletes them
      Sketchup.undo
      undone = m.active_entities.size == before
      keep.call(tc.call('proc_fence', { 'style' => 'picket', 'points' => [[200_000, 50_000, 0], [212_000, 50_000, 0]], 'gate_at' => 6000, 'gate_width' => 3000 })) # again, for the pictures
      r[0] && names == ['Gate hardware', 'Gate infill', 'Gate rails', 'Gate stiles'] && solid.empty? && clear && f['gate_leaves'] == 2 && undone ||
        [r[0..1], names, solid, clear, f.values_at('gate_leaves', 'gate_clear_mm'), undone]
    end
    check.call('road along an L: carriageway, kerbs, footpaths, centre line; areas for the BOQ') do
      r = keep.call(tc.call('proc_road', { 'points' => [[200_000, 40_000, 0], [250_000, 40_000, 0], [250_000, 90_000, 0]] }))
      f = r[2] || {}
      parts = made.last && made.last.entities.grep(Sketchup::Group).map(&:name).sort
      r[0] && f['length_m'] == 100.0 && f['carriageway_m2'] == 700.0 && f['footpath_m2'] == 300.0 && f['kerb_m'] == 200.0 && f['overall_mm'] == 10_300 &&
        f['edge_line_m'] == 200.0 && f['camber_crown_mm'] == 87.5 && parts == ['Carriageway', 'Centre line', 'Edge lines', 'Footpaths', 'Kerbs'] || [r[0..2], parts]
    end
    check.call('site tools refuse a corner too tight for the road, a bad height, an unknown argument; nothing is built') do
      before = m.active_entities.size
      tight = tc.call('proc_road', { 'points' => [[300_000, 0, 0], [320_000, 0, 0], [320_000, 2000, 0], [300_000, 2000, 0]] })
      low = tc.call('proc_fence', { 'height' => 300, 'points' => sq })
      odd = tc.call('proc_fence', { 'colour' => 'red', 'points' => sq })
      tight[0] == false && tight[1].include?('arc') && low[0] == false && odd[0] == false && m.active_entities.size == before ||
        [tight[0..1], low[0..1], odd[0..1]]
    end
    check.call('site tools take the selected edges: one run in order, a loop closed by itself, a branch refused') do
      ents = m.active_entities
      chain = [[400_000, 0, 0], [410_000, 0, 0], [410_000, 10_000, 0], [400_000, 10_000, 0]].map { |p| Geom::Point3d.new(*p.map(&:mm)) }
      es = [ents.add_line(chain[2], chain[3]), ents.add_line(chain[0], chain[1]), ents.add_line(chain[1], chain[2])] # out of order on purpose
      m.selection.clear
      m.selection.add(es)
      open = tc.call('proc_fence', { 'style' => 'glass' })
      made << ents.to_a.last if open[0]
      es << ents.add_line(chain[3], chain[0])
      m.selection.clear
      m.selection.add(es)
      runs = A::Procedural::Site.runs(m.selection)
      stub = ents.add_line(chain[1], Geom::Point3d.new(410_000.mm, -5000.mm, 0))
      m.selection.add(stub)
      fork = tc.call('proc_road', {})
      m.selection.clear
      (es + [stub]).each { |e| e.erase! if e.valid? }
      open[0] && open[2]['length_m'] == 30.0 && runs.size == 1 && runs[0][1] == true && runs[0][0].size == 4 && fork[0] == false && fork[1].include?('branch') ||
        [open[0..2], runs.map { |x| [x[0].size, x[1]] }, fork[0..1]]
    end
    check.call('a sloped, turning road from edges inside an open, moved and rotated group lands on those edges') do
      next 'SKIP (SketchUp before 2020 has no active_path=)' unless m.respond_to?(:active_path=)

      grp = m.entities.add_group
      grp.transform!(Geom::Transformation.translation([600_000.mm, 0, 0]) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, 30.degrees))
      cp = grp.entities.add_cpoint(ORIGIN) # a group needs something in it before it can be opened
      pts = [[0, 0, 0], [20_000, 0, 2000], [20_000, 20_000, 4000]].map { |p| Geom::Point3d.new(*p.map(&:mm)) }
      es = [grp.entities.add_line(pts[0], pts[1]), grp.entities.add_line(pts[1], pts[2])]
      cp.erase!
      m.active_path = [grp]
      m.selection.clear
      m.selection.add(es)
      r = tc.call('proc_road', {})
      m.selection.clear
      m.active_path = nil
      made << grp
      road = grp.entities.grep(Sketchup::Group).find { |x| x.name.start_with?('Road') }
      bb = Geom::BoundingBox.new # the road's vertices in the group's own coordinates, like the edges (SketchUp may give the new
      road&.entities&.grep(Sketchup::Group)&.each do |sub| # road group its own transform while the group is open, so measure through it)
        sub.entities.grep(Sketchup::Edge).flat_map(&:vertices).each { |vx| bb.add(vx.position.transform(road.transformation * sub.transformation)) }
      end
      inside = bb && pts.all? { |p| bb.contains?(p) }
      size = bb && [bb.width, bb.height].map { |x| x.to_mm.round }
      r[0] && inside && size.all? { |x| (x - 25_150).abs <= 2 } && (r[2]['length_m'] - 40.2).abs < 0.05 ||
        [r[0], inside, size, bb && [bb.min, bb.max].map { |q| q.to_a.map { |c| c.to_mm.round } }, road && road.transformation.origin.to_a.map { |c| c.to_mm.round }]
    end
    check.call('the Agent plan sees the site tools (catalog), and they ask before changing the model') do
      cat = A::Commander.catalog
      cat['proc_fence'] && cat['proc_road'] && cat['proc_fence'][1] == true && cat['proc_road'][1] == true || cat.keys.grep(/proc_/)
    end
    if (sd = ENV['AAI_SHOT_DIR']) && !made.compact.empty? # pictures of what the site tools built, to look at (only when asked)
      begin
        keep_cam = Sketchup::Camera.new(v.camera.eye, v.camera.target, v.camera.up)
        made.compact.select(&:valid?).each_with_index do |g, i|
          bb = g.bounds
          c = bb.center
          d = [bb.diagonal, 3000.mm].max
          v.camera = Sketchup::Camera.new(c.offset(Geom::Vector3d.new(-0.6, -1.0, 0.55), d * 1.1), c, Z_AXIS)
          v.write_image(filename: File.join(sd, "site_#{i}_#{g.name.tr(' ', '_')}.png"), width: 1200, height: 750, antialias: true)
          v.camera = Sketchup::Camera.new(c.offset(Geom::Vector3d.new(-0.25, -1.0, 0.25), d * 0.35), c, Z_AXIS)
          v.write_image(filename: File.join(sd, "site_#{i}_#{g.name.tr(' ', '_')}_close.png"), width: 1200, height: 750, antialias: true)
        end
        v.camera = keep_cam
      rescue StandardError => e
        File.write(File.join(sd, 'shot_error.txt'), "#{e.class}: #{e.message}")
      end
    end
    made.each { |g| g.erase! if g&.valid? }

    # ---- drawings of ANY model: a plain two-storey block (no ARCHITECT AI house), drawn from the selection
    bld = m.entities.add_group
    bld.name = 'Test block'
    box = lambda do |x0, y0, z0, x1, y1, z1|
      g = bld.entities.add_group
      f = g.entities.add_face([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]].map { |p| Geom::Point3d.new(*p.map(&:mm)) })
      f.reverse! if f.normal.z.negative?
      f.pushpull((z1 - z0).mm)
      g
    end
    ox = 900_000
    box.call(ox, 0, -200, ox + 10_000, 8000, 0)                                            # ground slab
    [[ox, 0, ox + 10_000, 200], [ox, 7800, ox + 10_000, 8000], [ox, 200, ox + 200, 7800], [ox + 9800, 200, ox + 10_000, 7800]].each do |a, b, c, d|
      box.call(a, b, 0, c, d, 6000)                                                           # walls
    end
    box.call(ox + 200, 200, 3000, ox + 9800, 7800, 3200)                                    # first floor
    box.call(ox - 300, -300, 6000, ox + 10_300, 8300, 6250)                                 # roof slab
    ddir = File.join(tmp, 'model_drawings')
    m.selection.clear
    m.selection.add(bld)
    md = {}
    check.call('drawings of any model: the full set (4 elevations, 2 sections, a plan per floor) from the selection, quickly') do
      ro_keys = %w[DisplaySectionPlanes DisplaySectionCuts SectionCutFilled]
      m.rendering_options['DisplaySectionPlanes'] = true # the user's own setting, which drawing must leave alone
      ro_before = ro_keys.map { |k| m.rendering_options[k] }
      ents_before = m.entities.size
      r = call.call('model_drawing_set', { 'dir' => ddir, 'png' => false })
      md[:set] = r
      ro_kept = ro_keys.map { |k| m.rendering_options[k] } == ro_before
      added = m.entities.size - ents_before # only the two section planes of the sections and the plans' planes
      planes = m.entities.grep(Sketchup::SectionPlane).count { |q| q.name.start_with?('AI Model - ') }
      d = r[2] || {}
      ds = d['drawings'] || []
      lv = %w[0 3200 6250].map { |x| "+#{A::DrawingsAI.fmt(x.to_f)}" }.map { |x| x == "+#{A::DrawingsAI.fmt(0)}" ? '+0' : x }
      files = ds.flat_map { |x| x['files'].values_at('svg', 'dxf') }
      sec = ds.find { |x| x['letter'] == 'A' }
      svg = sec && File.read(sec['files']['svg'], encoding: 'utf-8')
      kinds = ds.map { |x| x['kind'] }.tally
      r[0] && kinds == { 'elevation' => 4, 'section' => 2, 'plan' => 2 } && d['levels'] == lv && files.all? { |p| p && File.size?(p) } &&
        svg.include?('SECTION A-A') && svg.include?('+3.200 FFL') && svg.include?('Drawn from: the selection') && d['bounds_mm'] == [[ox - 300, ox + 10_300], [-300, 8300], [-200, 6250]] &&
        d['seconds'] < 30 && !m.pages['AI Model - North elevation'].nil? && !m.pages['AI Model - Section A-A'].nil? &&
        ro_kept && added == planes && planes == 4 && d['ground_mm'] == 0 && svg.include?('+6.250 TOP') ||
        [ro_kept, added, planes, d['ground_mm'], svg&.include?('+6.250 TOP'), kinds, d['levels'], lv, d['bounds_mm'], d['seconds'], files.reject { |p| p && File.size?(p) }, r[0]]
    end
    check.call('drawings of any model: a section on a diagonal line, refused when it misses or the level does not exist') do
      diag = call.call('model_section', { 'dir' => ddir, 'png' => false, 'scenes' => false, 'name' => 'C', 'line_mm' => [[ox, 0], [ox + 10_000, 8000]] })
      miss = call.call('model_section', { 'dir' => ddir, 'scenes' => false, 'look' => 'N', 'at_mm' => 50_000 })
      lvl = call.call('model_plan', { 'dir' => ddir, 'scenes' => false, 'level' => 7 })
      el = call.call('model_elevations', { 'dir' => ddir, 'scenes' => false, 'sides' => ['E'], 'north_angle' => 90 }) # model +x is then true north
      d = diag[2] || {}
      diag[0] && d['drawings'][0]['look'].include?('degrees') && miss[0] == false && miss[1].include?('misses') &&
        lvl[0] == false && lvl[1].include?('level must be') && el[0] && el[2]['drawings'].size == 1 &&
        el[2]['drawings'][0]['faces'] == 'north' && el[2]['drawings'][0]['name'] == 'NORTH ELEVATION' ||
        [diag[0..1], miss[0..1], lvl[0..1], el[0..1], el[2] && el[2]['drawings'][0].values_at('faces', 'name')]
    end
    check.call('drawings of any model: a selected table is drawn from its feet, not from its top') do
      tb = m.entities.add_group
      [[ox + 20_000, 0, 720, ox + 22_000, 1000, 750], [ox + 20_000, 0, 0, ox + 20_060, 60, 720], [ox + 21_940, 940, 0, ox + 22_000, 1000, 720]].each do |a, b, z0, c2, d2, z1|
        g = tb.entities.add_group
        f = g.entities.add_face([[a, b, z0], [c2, b, z0], [c2, d2, z0], [a, d2, z0]].map { |q| Geom::Point3d.new(*q.map(&:mm)) })
        f.reverse! if f.normal.z.negative?
        f.pushpull((z1 - z0).mm)
      end
      m.selection.clear
      m.selection.add(tb)
      r = call.call('model_elevations', { 'dir' => ddir, 'scenes' => false, 'sides' => ['S'] })
      m.selection.clear
      m.selection.add(bld)
      tb.erase!
      r[0] && r[2]['ground_mm'] == 0 && r[2]['bounds_mm'][2] == [0, 750] || [r[0..1], r[2] && r[2].values_at('ground_mm', 'levels', 'bounds_mm')]
    end
    check.call('drawings of any model: a round column (soft edges) is drawn as a few patches and cut as its circle') do
      cy = m.entities.add_group
      cf = cy.entities.add_face(cy.entities.add_circle(Geom::Point3d.new((ox + 30_000).mm, 0, 0), Z_AXIS, 300.mm, 24))
      cf.reverse! if cf.normal.z.negative?
      cf.pushpull(3000.mm)
      soft = cy.entities.grep(Sketchup::Edge).count(&:soft?)
      m.selection.clear
      m.selection.add(cy)
      el = call.call('model_elevations', { 'dir' => ddir, 'scenes' => false, 'sides' => ['S'] })
      se = call.call('model_section', { 'dir' => ddir, 'scenes' => false, 'png' => false, 'look' => 'N' })
      m.selection.clear
      m.selection.add(bld)
      cy.erase!
      es = el[2] && el[2]['drawings'][0]['shapes']
      if (sd = ENV['AAI_SHOT_DIR']) # the column's drawings, to look at (only when asked)
        [el, se].each { |x| x[2] && x[2]['drawings'].each { |dw| dw['files'].values_at('svg', 'dxf').each { |f| FileUtils.cp(f, File.join(sd, "column_#{File.basename(f)}")) rescue nil } } }
      end
      el[0] && se[0] && soft >= 20 && es < 80 && se[2]['drawings'][0]['shapes'] < 60 ||
        [soft, el[0..1], es, se[0..1], se[2] && se[2]['drawings'][0]['shapes']]
    end
    check.call('drawings of any model: cut materials hatched (RCC column, brick wall, PCC bed), exposed brick shows its courses') do
      hx = ox + 40_000
      grp = m.entities.add_group
      box = lambda do |name, mat, x0, y0, z0, x1, y1, z1|
        g = grp.entities.add_group
        g.name = name
        g.material = m.materials[mat] || m.materials.add(mat)
        f = g.entities.add_face([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]].map { |q| Geom::Point3d.new(*q.map(&:mm)) })
        f.reverse! if f.normal.z.negative?
        f.pushpull((z1 - z0).mm)
      end
      box.call('PCC bed', 'PCC 1:4:8', hx - 300, -300, -100, hx + 3600, 530, 0)
      box.call('Column C1', 'Concrete', hx, 0, 0, hx + 300, 230, 3000)
      box.call('Wall', 'Brick exposed', hx + 300, 0, 0, hx + 3300, 230, 3000)
      m.selection.clear
      m.selection.add(grp)
      se = call.call('model_section', { 'dir' => ddir, 'scenes' => false, 'png' => false, 'look' => 'N' })
      el = call.call('model_elevations', { 'dir' => ddir, 'scenes' => false, 'sides' => ['S'] })
      m.selection.clear
      m.selection.add(bld)
      grp.erase!
      ['PCC 1:4:8', 'Concrete', 'Brick exposed'].each { |n| (mm = m.materials[n]) && m.materials.remove(mm) rescue nil }
      sf = se[0] && se[2]['drawings'][0]['files']
      ef = el[0] && el[2]['drawings'][0]['files']
      if (sd = ENV['AAI_SHOT_DIR']) && sf && ef
        [sf, ef].each { |h| h.values_at('svg', 'dxf').each { |f| FileUtils.cp(f, File.join(sd, "materials_#{File.basename(f)}")) rescue nil } }
      end
      ssvg = sf && File.read(sf['svg'], encoding: 'utf-8')
      sdxf = sf && File.read(sf['dxf'], encoding: 'utf-8')
      esvg = ef && File.read(ef['svg'], encoding: 'utf-8')
      edxf = ef && File.read(ef['dxf'], encoding: 'utf-8')
      want = ['RCC (reinforced concrete)', 'Brick masonry', 'PCC / screed (plain concrete)', 'MATERIALS', 'ANSI31 + AR-CONC']
      ok = ssvg && want.all? { |w| ssvg.include?(w) } && sdxf.include?('-HATCH') && esvg.include?('#4a4a4a') && edxf.include?('-PATTERN')
      ok || [se[0..1], el[0..1], want.reject { |w| ssvg&.include?(w) }, sdxf&.include?('-HATCH'), esvg&.include?('#4a4a4a'), edxf&.include?('-PATTERN')]
    end
    check.call('drawing detail of any model: rooms named and measured, doors and windows marked and scheduled, furniture labelled') do
      h = m.entities.add_group
      h.name = 'Test house'
      blk = lambda do |ents, name, x0, y0, z0, x1, y1, z1|
        gg = ents.add_group
        gg.name = name
        f = gg.entities.add_face([x0, y0, z0].map(&:mm), [x1, y0, z0].map(&:mm), [x1, y1, z0].map(&:mm), [x0, y1, z0].map(&:mm))
        f.reverse! if f.normal.z.negative?
        f.pushpull((z1 - z0).mm)
        gg
      end
      ox = -60_000
      w = ->(x0, y0, z0, x1, y1, z1) { blk.call(h.entities, 'Wall', ox + x0, y0, z0, ox + x1, y1, z1) }
      w.(0, 0, 0, 1500, 230, 3000)
      w.(2700, 0, 0, 8230, 230, 3000)
      w.(1500, 0, 0, 2700, 230, 900) # under the window
      w.(1500, 0, 2100, 2700, 230, 3000) # over it
      w.(0, 4000, 0, 8230, 4230, 3000)
      w.(0, 230, 0, 230, 4000, 3000)
      w.(8000, 230, 0, 8230, 4000, 3000)
      w.(4000, 230, 0, 4230, 1500, 3000)
      w.(4000, 2400, 0, 4230, 4000, 3000)
      w.(4000, 1500, 2100, 4230, 2400, 3000) # over the door
      dd = m.definitions.add('Door 900')
      blk.call(dd.entities, 'Shutter', 0, 0, 0, 900, 40, 2100)
      blk.call(dd.entities, 'Door handle', 750, -60, 1000, 800, 0, 1150)
      h.entities.add_instance(dd, Geom::Transformation.translation([(ox + 4135).mm, 1500.mm, 0]) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, 90.degrees))
      wd = m.definitions.add('Window 1200')
      blk.call(wd.entities, 'Frame', 0, 0, 0, 1200, 60, 1200)
      h.entities.add_instance(wd, Geom::Transformation.translation([(ox + 1500).mm, 85.mm, 900.mm]))
      blk.call(h.entities, 'Queen bed', ox + 5000, 1500, 0, ox + 6800, 3600, 500)
      blk.call(h.entities, 'Wardrobe', ox + 6000, 3400, 0, ox + 7800, 3990, 2100)
      blk.call(h.entities, 'Sofa 3 seater', ox + 800, 2800, 0, ox + 2800, 3700, 800)
      blk.call(h.entities, 'False ceiling', ox + 230, 230, 2700, ox + 4000, 4000, 2750)
      m.selection.clear
      m.selection.add(h)
      pl = call.call('model_plan', { 'dir' => ddir, 'scenes' => false, 'png' => false })
      se = call.call('model_section', { 'dir' => ddir, 'scenes' => false, 'png' => false, 'look' => 'N', 'at_mm' => 2000 })
      el = call.call('model_elevations', { 'dir' => ddir, 'scenes' => false, 'sides' => ['S'] })
      m.selection.clear
      m.selection.add(bld) if bld.valid?
      h.erase!
      [dd, wd].each { |x| m.definitions.remove(x) rescue nil }
      fs = [pl, se, el].map { |x| x[0] ? x[2]['drawings'][0]['files'] : nil }
      if (sd = ENV['AAI_SHOT_DIR'])
        fs.compact.each { |q| q.values_at('svg', 'dxf').each { |f| FileUtils.cp(f, File.join(sd, "detail_#{File.basename(f)}")) rescue nil } }
      end
      psvg, ssvg, esvg = fs.map { |q| q && File.read(q['svg'], encoding: 'utf-8') }
      pdxf = fs[0] && File.read(fs[0]['dxf'], encoding: 'utf-8')
      checks = { 'rooms named from what is in them' => psvg&.include?('BEDROOM') && psvg.include?('LIVING'),
                 'room areas' => psvg&.scan(/>\d+\.\d sq\.m</)&.size == 2, 'ceiling height over the room with a ceiling' => psvg&.include?('CH +2700'),
                 'door and window marked once each (a handle is no door)' => psvg&.include?('D1') && psvg.include?('W1') && !psvg.include?('D2'),
                 'opening schedule' => psvg&.include?('OPENINGS') && psvg.include?('900 x 2100') && psvg.include?('1200 x 1200  SILL 900'),
                 'detail layers in the DXF' => pdxf && %w[A-ANNO-ROOM A-ANNO-OPEN A-ANNO-SCHED].all? { |l| pdxf.include?(l) },
                 'furniture labelled on the section' => ssvg&.include?('QUEEN BED') && ssvg.include?('WARDROBE'),
                 'the window marked with its size on the elevation' => esvg&.include?('W1  1200 x 1200') }
      checks.values.all? || [pl[0..1], se[0..1], el[0..1], checks.reject { |_, v| v }.keys]
    end
    check.call('a section and an elevation on a drawn line: furniture and panelling hatched by material, only as wide as the line') do
      g2 = m.entities.add_group
      g2.name = 'Line test room'
      box2 = lambda do |name, mat, x0, y0, z0, x1, y1, z1|
        gg = g2.entities.add_group
        gg.name = name
        f = gg.entities.add_face([x0, y0, z0].map(&:mm), [x1, y0, z0].map(&:mm), [x1, y1, z0].map(&:mm), [x0, y1, z0].map(&:mm))
        f.reverse! if f.normal.z.negative?
        f.pushpull((z1 - z0).mm)
        mt = m.materials[mat] || m.materials.add(mat)
        gg.entities.grep(Sketchup::Face).each { |q| q.material = mt }
      end
      ox = -40_000
      box2.call('Wall', 'Brick', ox, 3000, 0, ox + 4000, 3230, 3000)
      box2.call('Wall panelling', 'Fluted panel oak', ox + 500, 2980, 0, ox + 3500, 3000, 2400)
      box2.call('Sofa', 'Sofa fabric', ox + 800, 2000, 0, ox + 2800, 2900, 450)
      line = [[ox + 200, 2500], [ox + 3800, 2500]]
      sec = call.call('model_section', { 'dir' => ddir, 'scenes' => false, 'png' => false, 'line_mm' => line, 'flip' => false, 'name' => 'L', 'scope' => 'model' })
      elv = call.call('model_section', { 'dir' => ddir, 'scenes' => false, 'png' => false, 'line_mm' => line, 'flip' => false, 'kind' => 'elevation', 'name' => 'E', 'scope' => 'model' })
      got = nil
      tool = A::ModelDrawings::LineTool.new('elevation')
      tool.instance_variable_set(:@pts, [Geom::Point3d.new((ox + 1000).mm, 1500.mm, 0), Geom::Point3d.new((ox + 3000).mm, 1500.mm, 0)])
      tool.instance_variable_set(:@side, -1)
      orig = A.method(:run_quick)
      A.define_singleton_method(:run_quick) { |nm, ar = {}, &blk| got = [nm, ar]; blk&.call(true) }
      begin
        tool.run(m.active_view)
      ensure
        A.define_singleton_method(:run_quick, orig)
      end
      mk = A::ModelDrawings.marks(m).last
      m.selection.clear
      m.selection.add(g2)
      pl = call.call('model_plan', { 'dir' => ddir, 'scenes' => false, 'png' => false })
      m.selection.clear
      m.selection.add(bld) if bld.valid?
      plf = pl[0] && pl[2]['drawings'][0]['files']
      FileUtils.cp(plf['svg'], File.join(ENV['AAI_SHOT_DIR'], 'line_plan_marks.svg')) if ENV['AAI_SHOT_DIR'] && plf
      m.delete_attribute('ArchitectAI', A::ModelDrawings::LineTool::LETTERS)
      m.delete_attribute('ArchitectAI', A::ModelDrawings::LineTool::MARKS)
      g2.erase!
      %w[Brick Fluted\ panel\ oak Sofa\ fabric].each { |n| (mm = m.materials[n]) && m.materials.remove(mm) rescue nil }
      sf = sec[0] && sec[2]['drawings'][0]['files']
      ef = elv[0] && elv[2]['drawings'][0]['files']
      if (sd = ENV['AAI_SHOT_DIR']) && sf && ef
        [sf, ef].each { |h| h.values_at('svg', 'dxf').each { |q| FileUtils.cp(q, File.join(sd, "line_#{File.basename(q)}")) rescue nil } }
      end
      ssvg = sf && File.read(sf['svg'], encoding: 'utf-8')
      esvg = ef && File.read(ef['svg'], encoding: 'utf-8')
      checks = { 'section title' => ssvg&.include?('SECTION L-L'), 'fabric hatched' => ssvg&.include?('Fabric / foam / upholstery'),
                 'elevation title' => esvg&.include?('ELEVATION E'), 'flutes drawn' => esvg&.include?('#4a4a4a'),
                 'as wide as the line' => sec[0] && sec[2]['drawings'][0]['files'] && ssvg.include?('3600'),
                 'only as high as what is beyond' => esvg&.include?('+3.000 TOP') && !esvg.include?('+6.250'),
                 'plan drawn with the mark' => pl[0] && plf && File.read(plf['dxf']).include?('A-ANNO-SECT'),
                 'notes on cut furniture' => ssvg&.include?('UPHOLSTERY'), 'the plan mark is kept' => mk && mk['kind'] == 'elevation' && mk['flip'] == true,
                 'tool runs model_section' => got && got[0] == 'model_section' && got[1]['kind'] == 'elevation' && got[1]['flip'] == true && got[1]['line_mm'].map { |p| p.map(&:round) } == [[ox + 1000, 1500], [ox + 3000, 1500]] }
      checks.values.all? || [sec[0..1], elv[0..1], checks.reject { |_, v| v }.keys, got]
    end
    check.call('drawings of any model: listed for the Agent and the panel, and change the model only through scenes') do
      cat = A::Commander.catalog
      ks = %w[model_elevations model_section model_plan model_drawing_set]
      ks.all? { |k| cat[k] && A::Actions::PUBLIC[k] } || ks.reject { |k| cat[k] && A::Actions::PUBLIC[k] }
    end
    if (sd = ENV['AAI_SHOT_DIR']) && md[:set] && md[:set][2]
      md[:set][2]['drawings'].each { |x| x['files'].values_at('svg', 'dxf').each { |f| FileUtils.cp(f, sd) rescue nil } }
    end
    m.pages.to_a.select { |p| p.name.start_with?('AI Model - ') }.each { |p| m.pages.erase(p) }
    m.entities.grep(Sketchup::SectionPlane).select { |s| s.name.start_with?('AI Model - ') }.each(&:erase!)
    m.selection.clear
    bld.erase! if bld.valid?
    %w[fwords fedit frend ftile].each { |k| A::AIViewRender.jobs.delete(k) }
    A::AIViewRender.jobs.delete_if { |_, j| j['kind'] == 'board' } # finished boards: not part of the GPU chain below

    # the real window in SketchUp's own browser (CEF): file:// thumbnails, the mask brush, the in-page confirm
    cef_body = nil # set below: the lambda reads it when it runs
    cef = lambda do |after|
      File.write(out, (lines + ['RUNNING real window (CEF)']).join("
"))
      cef_body.call(after)
    rescue Exception => e # rubocop:disable Lint/RescueException
      lines << "FAIL real window (CEF): #{e.class}: #{e.message[0, 300]} #{e.backtrace&.first}"
      after.call
    end
    cef_body = lambda do |after|
      A::AIStudio.define_singleton_method(:reply, real_reply)
      A::AIStudio.show
      d = A::AIStudio.instance_variable_get(:@dialog)
      got = nil
      d.add_action_callback('probe') { |_c, s| got = s }
      url = A::AIStudio.file_url(shot)
      js = <<~JS
        (async () => { const r = {}; try {
          r.st = typeof ST === "object"; r.tabs = document.querySelectorAll(".tabs button").length;
          const im = new Image(); await new Promise((res) => { im.onload = im.onerror = res; im.src = #{url.to_json}; }); r.thumb = im.naturalWidth;
          ST.tab("edit"); loadEdit(#{shot.to_json}, #{url.to_json}); await new Promise((res) => setTimeout(res, 1000));
          const cv = document.getElementById("e-mask"), b = cv.getBoundingClientRect();
          const ev = (t, x, y) => cv.dispatchEvent(new PointerEvent(t, { clientX: b.left + x, clientY: b.top + y, pointerId: 1, bubbles: true }));
          ev("pointerdown", 5, 5); ev("pointermove", b.width / 2, b.height / 2); ev("pointerup", b.width / 2, b.height / 2);
          const k = cv.width / b.width; r.mid = cv.getContext("2d").getImageData(Math.round(b.width / 4 * k), Math.round(b.height / 4 * k), 1, 1).data[3];
          r.mask = maskPng().startsWith("data:image/png"); r.maskSize = [cv.width, cv.height];
          ST.tab("agent"); ST.plan = [{ action: "build_room", changes: true, args: {} }]; document.getElementById("a-run").disabled = false; document.getElementById("a-run").click();
          r.ask = !document.getElementById("a-ask").hidden; r.runOff = document.getElementById("a-run").disabled;
          document.getElementById("a-no").click(); r.askClosed = document.getElementById("a-ask").hidden;
        } catch (e) { r.err = String(e); } sketchup.probe(JSON.stringify(r)); })();
      JS
      t0 = Time.now
      tries = 0
      tm = UI.start_timer(2, true) do
        tries += 1
        d.execute_script(js) if tries == 4 # the page has loaded and asked for its state by now
        if got || Time.now - t0 > 60
          UI.stop_timer(tm)
          r = (JSON.parse(got) rescue {})
          lines << (r['st'] && r['tabs'] == 6 && r['thumb'] == 640 && r['mid'].to_i.positive? && r['mask'] && r['maskSize'] == [640, 400] && r['ask'] && r['runOff'] && r['askClosed'] ?
                    'PASS real window in SketchUp (CEF): file:// thumbnail, mask brush, in-page confirm' : "FAIL real window (CEF): #{got.inspect[0, 300]}")
          d.close
          after.call
        end
      rescue Exception => e # rubocop:disable Lint/RescueException
        UI.stop_timer(tm)
        lines << "FAIL real window (CEF) timer: #{e.class}: #{e.message[0, 300]} #{e.backtrace&.first}"
        after.call
      end
    end

    # ---- one real GPU job, and a video chained to it (waits, then takes its picture) ----
    r = call.call('ai_concept_start', { 'brief' => 'a small timber pavilion by a lake', 'mode' => 'fast', 'count' => 1, 'aspect' => '4:3', 'folder' => folder })
    cid = r && r[2] && r[2]['id']
    sc, = A::AIStudio.ready('still_video.py')
    vid = nil
    A::AIStudio.enqueue('video', sc, { 'move' => 'push_in', 'seconds' => 2, 'fps' => 24, 'amount' => 1.0, 'long' => 960, 'name' => 'video', 'effects' => 'fog' },
                        A::AIStudio.new_dir('video', folder), { 'in' => cid }) { |_ok, _t, d| vid = d && d['id'] }
    lines << (cid && vid ? 'PASS real jobs queued (concept, then a video waiting for it)' : "FAIL real jobs queued: #{r.inspect[0, 300]}")
    t0 = Time.now
    File.write(out, (lines + ['RUNNING real GPU chain (waits while the GPU is busy)']).join("
"))
    timer = UI.start_timer(5, true) do
      st = A::AIViewRender.jobs.values_at(cid, vid).map { |j| j && j['status'] } # read only: the queue itself must move the chain on
      if st.all? { |s| %w[done failed rejected cancelled].include?(s.to_s) } || Time.now - t0 > 900
        UI.stop_timer(timer)
        cj, vj = A::AIViewRender.jobs.values_at(cid, vid)
        img = A::AIViewRender.result_image(cj)
        used = (JSON.parse(File.read(vj['job']))['in'] rescue nil)
        mp4 = vj && vj['result'] && vj['result']['outputs'] && vj['result']['outputs'][0]['path']
        lines << (st == %w[done done] && File.file?(img.to_s) && used == img && File.file?(mp4.to_s) ?
                  "PASS real GPU concept then chained video (#{(Time.now - t0).round} s)" :
                  "FAIL real GPU chain: #{st.inspect} img=#{img.inspect} used=#{used.inspect} err=#{[cj && cj['error'], vj && vj['error']].inspect[0, 300]}")
        lines << (File.file?(A::AIViewRender::JOBS_FILE) && JSON.parse(File.read(A::AIViewRender::JOBS_FILE)).key?(cid) ? 'PASS job table file holds the jobs' : 'FAIL job table file')
        cef.call(finish)
      end
    rescue Exception => e # rubocop:disable Lint/RescueException
      UI.stop_timer(timer)
      lines << "FAIL real GPU chain check: #{e.class}: #{e.message[0, 300]} #{e.backtrace&.first}"
      cef.call(finish)
    end
  rescue Exception => e # rubocop:disable Lint/RescueException
    lines << "FAIL setup: #{e.class}: #{e.message[0, 300]} #{e.backtrace&.first(3)}"
    finish.call
  end
end
