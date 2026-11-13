# Architect AI Procedural Design Engine - Blender as a separate application (P9). Blender runs as its own process
# (its own window, or headless), started and supervised from SketchUp, driven over an allow-listed command socket
# (blender_link_server.py): status, send the model, sync the camera, render, save and open .blend, quit. Nothing
# Blender does can raise inside SketchUp: every call times out, a dead or hung Blender is reported, and only the
# process this link started is ever ended.
require 'json'
require 'socket'
require 'securerandom'
require 'timeout'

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
        Process.waitpid(pid, Process::WNOHANG).nil?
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
        state[:pid] = Process.spawn(env, *args, %i[out err] => [log, 'w'])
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

      # The SketchUp model as OBJ (every tag but annotation shown, as Exchange does), loaded into Blender.
      def send_model(model)
        files = Exchange.export_all(model, workdir, 'sketchup_model', %w[obj])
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
             [%w[ceramic tile], { 'roughness' => 0.15, 'coat' => 0.4 }], [%w[quartz porcelain], { 'roughness' => 0.3 }]].freeze

      # The model's light fittings as Blender lights: recessed downlights -> spots aimed down (LED watts x 4 as Blender
      # watts, an artistic calibration, not photometric), table lamps -> warm points in the shade, window glass ->
      # an area light in the opening facing the room (daylight through it).
      def light_rig(model)
        found = []
        walk = lambda do |ents, tr|
          ents.each do |e|
            next unless e.respond_to?(:definition)
            name = e.name.to_s.empty? ? e.definition.name : e.name
            t = tr * e.transformation
            if name =~ /\A(Recessed downlight|Table lamp|Window glass|LED strip|Backlight strip|Chandelier candle|Sconce candle|Pendant shade|Window \d+ x \d+)/
              b = Geom::BoundingBox.new
              e.definition.entities.each { |x| b.add(x.bounds) if x.respond_to?(:bounds) }
              found << [Regexp.last_match(1), t, b, e]
            else
              walk.call(e.definition.entities, t)
            end
          end
        end
        walk.call(model.entities, Geom::Transformation.new)
        mid = model.bounds.center
        found.map do |kind, t, b, e|
          c = t * b.center
          mm = ->(p) { p.to_a.map { |v| v.to_mm.round(1) } }
          l = case kind
          when 'Recessed downlight' then { 'kind' => 'SPOT', 'location_mm' => mm.call(Geom::Point3d.new(c.x, c.y, (t * b.min).z - 0.8)), 'watts' => 7 * 4, 'kelvin' => 3000, 'beam_deg' => 70 }
          when 'Table lamp' then { 'kind' => 'POINT', 'location_mm' => mm.call(Geom::Point3d.new(c.x, c.y, (t * b.max).z - 3.0)), 'watts' => 15, 'kelvin' => 2700, 'radius_mm' => 60 }
          when 'Pendant shade' # the lamp inside the dome
            { 'kind' => 'POINT', 'location_mm' => mm.call(Geom::Point3d.new(c.x, c.y, (t * b.min).z + Procedural.mm(110))), 'watts' => 30, 'kelvin' => 2700, 'radius_mm' => 40 }
          when 'Chandelier candle', 'Sconce candle' # a candle-lamp flame just over the candle
            { 'kind' => 'POINT', 'location_mm' => mm.call(Geom::Point3d.new(c.x, c.y, (t * b.max).z + Procedural.mm(20))), 'watts' => 12, 'kelvin' => 2200, 'radius_mm' => 12 }
          when 'Backlight strip' # a strip standing up behind a panel's edge: it shines the way its maker wrote on it (out past the edge, a little forward)
            shine = Geom::Vector3d.new(*(e.get_attribute('architect_ai', 'shine') || [1, 0, 0])).transform(t).normalize.to_a.map { |v| v.round(4) }
            { 'kind' => 'AREA', 'location_mm' => mm.call(c), 'direction' => shine, 'watts' => (b.depth.to_mm / 1000.0 * 40).round(1), 'kelvin' => 2700,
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
          l.merge('fitting' => kind)
        end
      end

      def light_and_materials(model)
        l = call('lights', { 'lights' => light_rig(model) })
        m = call('materials', { 'presets' => PBR })
        { 'ok' => l['ok'] && m['ok'], 'lights' => l['result'] || l['error'], 'materials' => m['result'] || m['error'] }
      end

      def render(name, samples: 16, width: 640, height: 360, exposure: 0.0)
        call('render', { 'path' => File.join(workdir, name), 'samples' => samples, 'width' => width, 'height' => height, 'exposure' => exposure })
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
        Process.kill('KILL', state[:pid]) if forced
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
