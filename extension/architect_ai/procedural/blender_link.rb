# Architect AI Procedural Design Engine - Blender as a separate application (P9). Blender runs as its own process
# (its own window, or headless), started and supervised from SketchUp, driven over an allow-listed command socket
# (blender_link_server.py): status, send the model, sync the camera, render, save and open .blend, quit. Nothing
# Blender does can raise inside SketchUp: every call times out, a dead or hung Blender is reported, and only the
# process this link started is ever ended.
require 'json'
require 'socket'
require 'securerandom'
require 'timeout'

require 'fileutils'

module ArchitectAI
  module Procedural
    module BlenderLink
      module_function

      PORT = 9878 # blender-mcp uses 9876 and the ARCHITECT AI MCP bridge 9877

      def state = (@state ||= {})

      def workdir = state[:workdir]

      def exe = Exchange.blender

      def running?
        pid = state[:pid] or return false
        HiddenSpawn.alive?(pid)
      rescue Errno::ECHILD, Errno::ESRCH
        false
      end

      # Start Blender (window: its own application window; background: headless) and wait until it answers.
      def start(workdir, window: true, wait: 90)
        return { 'ok' => true, 'already' => true }.merge(call('ping')) if running?
        return { 'ok' => false, 'error' => 'Blender not installed' } unless exe

        Dir.mkdir(workdir) unless Dir.exist?(workdir)
        state.replace(workdir: File.expand_path(workdir), token: SecureRandom.hex(32))
        env = { 'ARCHITECT_AI_BLENDER_TOKEN' => state[:token], 'ARCHITECT_AI_BLENDER_PORT' => PORT.to_s, 'ARCHITECT_AI_BLENDER_WORKDIR' => state[:workdir] }
        script = File.join(__dir__, 'blender_link_server.py')
        args = window ? [exe, '--python', script] : [exe, '-b', '--factory-startup', '--python', script]
        log = File.join(state[:workdir], 'blender_link.log')
        # window: Blender's own application window stays visible; the headless one (-b) gets no console window
        state[:pid] = window ? Process.spawn(env, *args, %i[out err] => [log, 'w']) : HiddenSpawn.spawn(env, *args, %i[out err] => [log, 'w'])
        t0 = Time.now
        until Time.now - t0 > wait
          r = call('ping', {}, timeout: 2)
          return r.merge('seconds' => (Time.now - t0).round(1)) if r['ok']
          return { 'ok' => false, 'error' => "Blender exited during start-up (see #{log})" } unless running?
          sleep 0.5
        end
        { 'ok' => false, 'error' => "Blender did not answer within #{wait} s" }
      end

      # One command; returns {'ok', 'result' | 'error'}. Never raises.
      def call(command, args = {}, timeout: 600)
        return { 'ok' => false, 'error' => 'Blender is not running' } unless state[:pid] && running?

        Timeout.timeout(timeout) do
          s = TCPSocket.new('127.0.0.1', PORT)
          begin
            data = JSON.generate('token' => state[:token], 'command' => command, 'args' => args)
            s.write([data.bytesize].pack('N') + data)
            n = s.read(4)&.unpack1('N') or raise IOError, 'no reply'
            JSON.parse(s.read(n))
          ensure
            s.close
          end
        end
      rescue Timeout::Error
        { 'ok' => false, 'error' => "Blender did not answer within #{timeout} s" }
      rescue StandardError => e
        { 'ok' => false, 'error' => "#{e.class}: #{e.message}" }
      end

      def status
        return { 'running' => false } unless running?

        r = call('scene_info', {}, timeout: 10)
        { 'running' => true, 'pid' => state[:pid], 'answering' => r['ok'] }.merge(r['result'] || { 'error' => r['error'] })
      end

      # With its images (a mural, a cloth's weave, a rug's pile), in inches, Z up: what the import expects.
      OBJ = { units: 'inches', swap_yz: false, texture_maps: true, triangulated_faces: true, doublesided_faces: false, edges: false }.freeze

      # The SketchUp model as OBJ (every tag but annotation shown, as Exchange does), loaded into Blender.
      def send_model(model)
        files = Exchange.export_all(model, workdir, 'sketchup_model', %w[obj], 'obj' => OBJ)
        obj = files['obj']
        return { 'ok' => false, 'error' => 'OBJ export failed' } unless obj && obj['ok']

        call('import_obj', { 'path' => obj['path'], 'scale' => 0.0254 })
      end

      def sync_camera(cam)
        mm = ->(p) { p.to_a.map { |v| v.to_mm.round(2) } }
        call('camera', { 'eye_mm' => mm.call(cam.eye), 'target_mm' => mm.call(cam.target), 'fov' => cam.fov })
      end

      # PBR presets by material-name keyword (P7). Values are the usual starting points, tuned by eye, not measured.
      PBR = [[%w[oak walnut wood plank], { 'roughness' => 0.45, 'coat' => 0.15 }], [%w[brass bronze gold], { 'metallic' => 1.0, 'roughness' => 0.28 }],
             [%w[steel aluminium chrome], { 'metallic' => 1.0, 'roughness' => 0.2 }], [%w[linen boucle fabric velvet sage], { 'roughness' => 0.9, 'sheen' => 0.5 }],
             [%w[glass], { 'transmission' => 1.0, 'roughness' => 0.02, 'ior' => 1.5 }], [%w[travertine stone marble], { 'roughness' => 0.35 }],
             [%w[white wall plaster paint], { 'roughness' => 0.75 }], [%w[laminate lacquer], { 'roughness' => 0.4 }],
             [%w[ceramic tile], { 'roughness' => 0.15, 'coat' => 0.4 }], [%w[quartz porcelain], { 'roughness' => 0.3 }],
             [['spot wash', 'edge wash', 'spot_wash', 'edge_wash'], { 'alpha' => 0.0 }]].freeze # (the glows painted for SketchUp's own view: clear in a render, whose lights throw them)

      # The model's light fittings as Blender lights: recessed downlights -> spots aimed down (LED watts x 4 as Blender
      # watts, an artistic calibration, not photometric), table lamps -> warm points in the shade, window glass ->
      # an area light in the opening facing the room (daylight through it).
      def light_rig(model)
        found = []
        walk = lambda do |ents, tr, kel = nil| # kel: a lamp colour the owner asked for (AI4 'kelvin' on the light's group)
          ents.each do |e|
            next unless e.respond_to?(:definition)
            name = e.name.to_s.empty? ? e.definition.name : e.name
            t = tr * e.transformation
            k = e.get_attribute('architect_ai', 'kelvin')
            k = k ? k.to_f : kel
            if name =~ /\A(Recessed downlight|Table lamp|Window glass|Daylight panel|Sky fill|LED strip|Backlight strip|Chandelier candle|Sconce candle|Pendant shade|Window \d+ x \d+)/
              b = Geom::BoundingBox.new
              e.definition.entities.each { |x| b.add(x.bounds) if x.respond_to?(:bounds) }
              found << [Regexp.last_match(1), t, b, e, k]
            else
              walk.call(e.definition.entities, t, k)
            end
          end
        end
        walk.call(model.entities, Geom::Transformation.new)
        mid = model.bounds.center
        found.map do |kind, t, b, e, kel|
          c = t * b.center
          mm = ->(p) { p.to_a.map { |v| v.to_mm.round(1) } }
          l = case kind
          when 'Recessed downlight' then { 'kind' => 'SPOT', 'location_mm' => mm.call(Geom::Point3d.new(c.x, c.y, (t * b.min).z - 0.8)), 'watts' => 7 * 4, 'kelvin' => 3000, 'beam_deg' => 70 }
          when 'Table lamp' then { 'kind' => 'POINT', 'location_mm' => mm.call(Geom::Point3d.new(c.x, c.y, (t * b.max).z - 3.0)), 'watts' => 15, 'kelvin' => 2700, 'radius_mm' => 60 }
          when 'Pendant shade' # the lamp inside the dome
            { 'kind' => 'POINT', 'location_mm' => mm.call(Geom::Point3d.new(c.x, c.y, (t * b.min).z + Procedural.mm(110))), 'watts' => 30, 'kelvin' => 2700, 'radius_mm' => 40 }
          when 'Chandelier candle', 'Sconce candle' # a candle-lamp flame just over the candle
            { 'kind' => 'POINT', 'location_mm' => mm.call(Geom::Point3d.new(c.x, c.y, (t * b.max).z + Procedural.mm(20))), 'watts' => 12, 'kelvin' => 2200, 'radius_mm' => 12 }
          when 'Daylight panel', 'Sky fill' # a tiny marker group with the light's size on it: the daylight comes in through the opening (facing the room); the sky fill lights the backdrop from the room's side
            sz = e.get_attribute('architect_ai', 'size_mm') || [b.height.to_mm.round, b.depth.to_mm.round]
            { 'kind' => 'AREA', 'location_mm' => mm.call(c), 'direction' => (kind == 'Sky fill' ? [-1, 0, 0] : [1, 0, 0]), 'watts' => (kind == 'Sky fill' ? 400 : 1200), 'kelvin' => 5800, 'size_mm' => sz }
          when 'Backlight strip' # a strip standing up behind a panel's edge: it shines the way its maker wrote on it (out past the edge, a little forward)
            shine = Geom::Vector3d.new(*(e.get_attribute('architect_ai', 'shine') || [1, 0, 0])).transform(t).normalize.to_a.map { |v| v.round(4) }
            { 'kind' => 'AREA', 'location_mm' => mm.call(c), 'direction' => shine, 'watts' => (b.depth.to_mm / 1000.0 * 14).round(1), 'kelvin' => 2700, # (a glow in a gap, not a wash: 40 W/m burnt the edge out in Cycles)
              'size_mm' => [20, b.depth.to_mm.round] }
          when 'LED strip' # 10 W/m tape x 4, as the downlights: a long thin area light facing down
            w, d = b.width.to_mm, b.height.to_mm
            { 'kind' => 'AREA', 'location_mm' => mm.call(Geom::Point3d.new(c.x, c.y, (t * b.min).z - 0.5)), 'direction' => [0, 0, -1], 'watts' => ([w, d].max / 1000.0 * 40).round(1),
              'kelvin' => 3000, 'size_mm' => [w.round, d.round] }
          else
            w, h = [b.width, b.height].max.to_mm, b.depth.to_mm
            into = Geom::Vector3d.new(mid.x - c.x, mid.y - c.y, 0)
            into = (into.x.abs > into.y.abs ? Geom::Vector3d.new(into.x <=> 0, 0, 0) : Geom::Vector3d.new(0, into.y <=> 0, 0))
            { 'kind' => 'AREA', 'location_mm' => mm.call(c.offset(into, 2)), 'direction' => into.to_a, 'watts' => 120, 'kelvin' => 5500, 'size_mm' => [w.round, h.round] }
          end
          l = l.merge('kelvin' => kel) if kel && kel.between?(2200, 6500) && kind !~ /\AWindow/ # daylight keeps its own colour
          l.merge('fitting' => kind)
        end
      end

      # An interior's soft lights, as the V-Ray look has them: one from above the camera into the room, one from under
      # the ceiling where the camera looks (found by a ray; none without a ceiling). Blender watts, set by measuring
      # the picture's zones against the owner's bedroom photo; daylight-white, so the lamps alone read warm.
      def soft_lights(model)
        cam = model.active_view.camera
        mm = ->(p) { p.to_a.map { |v| v.to_mm.round(1) } }
        from = cam.eye.offset(Z_AXIS, 1200.mm)
        aim = cam.eye.offset(cam.direction, 4000.mm).offset(Z_AXIS, -800.mm)
        out = [{ 'kind' => 'AREA', 'location_mm' => mm.call(from), 'direction' => (aim - from).normalize.to_a, 'watts' => 280, 'kelvin' => 6500, 'size_mm' => [4000, 4000], 'fitting' => 'soft light' }]
        [1700, 3500, 5300, 7000].each do |ahead| # under the ceiling at steps into the view, so the far wall is lit as the near floor is (a Blender light falls off with distance); none where no ceiling is overhead
          mid = cam.eye.offset(cam.direction, ahead.mm)
          top = model.raytest([Geom::Point3d.new(mid.x, mid.y, cam.eye.z), Z_AXIS])
          next unless top && (top[0].z - cam.eye.z).to_mm.between?(600, 6000)

          out << { 'kind' => 'AREA', 'location_mm' => mm.call(top[0].offset(Z_AXIS, -15.mm)), 'direction' => [0, 0, -1], 'watts' => 80, 'kelvin' => 6500, 'size_mm' => [2400, 1500], 'fitting' => 'soft light' }
        end
        out
      end

      # The relief (normal) and roughness images of the model's materials, copied into the work folder for Blender: an
      # OBJ carries a material's colour image only, and a cloth without its relief renders flat.
      def relief_maps(model)
        return [] unless Sketchup::Material.method_defined?(:normal_texture)

        dir = File.join(workdir, 'maps')
        Dir.mkdir(dir) unless Dir.exist?(dir)
        model.materials.filter_map do |mat|
          files = { 'normal' => mat.normal_texture, 'rough' => mat.roughness_texture }.filter_map do |k, tx|
            src = tx&.filename.to_s
            next unless File.file?(src)

            dst = File.join(dir, File.basename(src))
            FileUtils.cp(src, dst) unless File.file?(dst) && File.size(dst) == File.size(src)
            [k, dst]
          end.to_h
          files.empty? ? nil : files.merge('name' => mat.display_name)
        end
      rescue StandardError => e
        Procedural.log(:warn, "relief maps: #{e.message}")
        []
      end

      def light_and_materials(model, interior: false)
        rig = light_rig(model).reject { |l| interior && l['fitting'].to_s.start_with?('Window') }
        l = call('lights', { 'lights' => rig + (interior ? soft_lights(model) : []), 'ambient' => interior ? 0.2 : 0.05 })
        m = call('materials', { 'presets' => PBR, 'maps' => relief_maps(model) })
        { 'ok' => l['ok'] && m['ok'], 'lights' => l['result'] || l['error'], 'materials' => m['result'] || m['error'] }
      end

      def render(name, samples: 16, width: 640, height: 360, exposure: 0.0, view: nil)
        call('render', { 'path' => File.join(workdir, name), 'samples' => samples, 'width' => width, 'height' => height, 'exposure' => exposure, 'view' => view }.compact)
      end

      # The active view as one lit picture at `path`, rendered by Blender (Cycles) with the model's images and the
      # room's own lights: Blender is started without a window if it is not running, and stopped again if this started it.
      def picture(model, path, width: 1600, height: 1200, samples: 128, exposure: -0.9)
        mine = !running?
        r = start(File.dirname(path), window: false)
        return r unless r['ok']

        steps = [-> { send_model(model) }, -> { sync_camera(model.active_view.camera) }, -> { light_and_materials(model, interior: true) },
                 -> { render(File.basename(path), samples: samples, width: width, height: height, exposure: exposure, view: 'Standard') }] # Standard: the materials' own colours (Blender's default view washes a pale room out)
        steps.each do |step|
          r = step.call
          return r unless r['ok']
        end
        r.merge('path' => path)
      ensure
        stop if mine
      end

      def save(name) = call('save', { 'path' => File.join(workdir, name) })

      def open_file(name) = call('open_file', { 'path' => File.join(workdir, name) })

      # Ask Blender to quit; end the process this link started if it has not gone in `grace` seconds. In its window
      # Blender loads the user's own add-ons, and some shut down slowly (V-Ray for Blender: about 16 s here).
      def stop(grace: 45)
        return { 'ok' => true, 'was_running' => false } unless running?

        call('quit', {}, timeout: 5)
        t0 = Time.now
        sleep 0.3 while running? && Time.now - t0 < grace
        forced = running?
        HiddenSpawn.kill(state[:pid]) if forced
        { 'ok' => true, 'forced' => forced, 'seconds' => (Time.now - t0).round(1) }
      end

      # The Blender window panel in SketchUp: launch, status, send the model, camera, render, save, stop.
      def panel
        @dlg&.close
        @dlg = UI::HtmlDialog.new(dialog_title: 'Architect AI - Blender', preferences_key: 'ArchitectAIBlender', width: 420, height: 560, style: UI::HtmlDialog::STYLE_DIALOG)
        work = File.join(File.dirname(Sketchup.active_model.path.to_s.empty? ? File.join(Dir.home, 'x') : Sketchup.active_model.path), 'ArchitectAI_Blender')
        act = lambda do |name, &blk|
          @dlg.add_action_callback(name) do |_c, *_a|
            r = begin
              blk.call
            rescue StandardError => e
              { 'ok' => false, 'error' => e.message }
            end
            @dlg.execute_script("show(#{JSON.generate(r)})")
          end
        end
        act.call('launch') { start(work, window: true) }
        act.call('status') { status }
        act.call('send') { send_model(Sketchup.active_model) }
        act.call('camera') { sync_camera(Sketchup.active_model.active_view.camera) }
        act.call('render') { render('render.png', samples: 64, width: 1280, height: 720) }
        act.call('save') { save('scene.blend') }
        act.call('stop') { stop }
        @dlg.set_html(<<~HTML)
          <html><body style="font:13px Segoe UI;margin:14px">
          <h3>Blender (separate application)</h3>
          <p>Work folder: #{work}</p>
          #{%w[launch status send camera render save stop].map { |k| "<button onclick=\"sketchup.#{k}()\">#{k.capitalize}</button>" }.join(' ')}
          <pre id="out" style="white-space:pre-wrap;background:#f4f2ef;padding:8px;margin-top:12px"></pre>
          <img id="img" style="max-width:100%">
          <script>function show(r){document.getElementById('out').textContent=JSON.stringify(r,null,1);
          var p=r.result&&r.result.path; if(p&&p.endsWith('.png'))document.getElementById('img').src='file:///'+p.replace(/\\\\/g,'/')+'?'+Date.now();}</script>
          </body></html>
        HTML
        @dlg.show
      end
    end
  end
end
