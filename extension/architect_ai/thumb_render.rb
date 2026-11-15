require 'json'
require 'digest'
require 'fileutils'

module ArchitectAI
  # Product-style previews for the Assets library (the owner, 2026-11-15: look like Coohom).
  #   material   Blender (background process, Cycles, denoised) renders a bevelled sample board plus a sphere with the
  #              material real colour / roughness / normal maps (thumb_blender.py). Without Blender: a SketchUp studio scene.
  #   furniture  a SketchUp studio scene: the .skp alone on a light-grey sweep, three-quarter view, soft shadows and
  #              ambient occlusion, textures on, edges off; written at 1024 px and shrunk to 512 px in the background.
  #   treatment  the same studio scene with a real model of the treatment (panelled wall, niches, partition, cove ceiling).
  # SketchUp is never held for more than a time budget per call; Blender is a separate process polled by a UI timer.
  module ThumbRender
    VERSION = 1 # bump: every preview is rebuilt
    SIZE = 512
    BIG = 1024
    TREATMENTS = %w[panels_neoclassical panels_art_deco panels_wainscot panels_niche rail_dado rail_picture wall_feature partition_glass partition_timber partition_slats ceiling_cove ceiling_flat].freeze
    PY = File.join(__dir__, 'thumb_blender.py')
    BG = Sketchup::Color.new(232, 233, 236)

    @queue = []   # entries waiting for Blender
    @run = nil    # the Blender batch in flight
    @pending = {} # id => true while queued or rendering
    @done = []    # [{'id', 'file'}] finished since the last call
    @timer = nil

    class << self
      attr_reader :pending

      def blender
        ENV['ARCHITECT_AI_BLENDER'] || Dir['C:/Program Files/Blender Foundation/Blender */blender.exe'].max
      end

      def work_dir = File.join(Assets.thumbs, '_work')
      def keys_file = File.join(Assets.thumbs, '_keys.json')

      def keys
        File.file?(keys_file) ? JSON.parse(File.read(keys_file)) : {}
      rescue JSON::ParserError
        {}
      end

      def set_keys(pairs)
        k = keys.merge(pairs)
        tmp = "#{keys_file}.tmp"
        File.write(tmp, JSON.generate(k))
        File.rename(tmp, keys_file)
      end

      # A preview is current when its file exists and was made from the same source (and this renderer version).
      def current?(id, key, file, keys = self.keys)
        File.file?(file) && File.size(file).positive? && keys[id] == "#{VERSION}:#{key}"
      end

      # ---- Blender side ---------------------------------------------------------------------------------------

      def material_job(spec)
        maps = {}
        tex = spec['texture']
        maps = tex['maps'] || {} if tex && tex['available']
        { 'kind' => 'material', 'color' => spec['color'], 'alpha' => spec['alpha'], 'roughness' => spec['roughness'], 'metallic' => spec['metallic'],
          'category' => spec['category'].to_s.downcase, 'tile_mm' => tex && tex['tile_mm'], 'tint' => tex && tex['tint'], 'maps' => maps }
      end

      def material_key(job)
        stamps = (job['maps'] || {}).values.map { |f| File.file?(f) ? File.mtime(f).to_i : 0 }
        Digest::MD5.hexdigest(JSON.generate(job) + stamps.join(','))[0, 12]
      end

      # entries: [{'id', 'file', 'key', 'job' => {kind...}}]. Returns at once; the picture appears when Blender is done.
      def enqueue(entries)
        entries = entries.reject { |e| @pending[e['id']] }
        entries.each { |e| @pending[e['id']] = true }
        @queue.concat(entries)
        pump
        entries.size
      end

      def pump
        start_batch if @run.nil? && !@queue.empty?
        @timer ||= UI.start_timer(0.7, true) { poll } unless @run.nil? && @queue.empty?
      end

      def start_batch
        exe = blender
        batch = @queue.shift(12)
        dir = File.join(work_dir, "b#{Process.clock_gettime(Process::CLOCK_MONOTONIC).to_i}_#{rand(9999)}")
        FileUtils.mkdir_p(dir)
        jobs = batch.each_with_index.map { |e, i| e['job'].merge('out' => File.join(dir, "#{i}.png")) }
        result = File.join(dir, 'result.json')
        File.write(File.join(dir, 'jobs.json'), JSON.generate('jobs' => jobs, 'size' => SIZE, 'samples' => 64, 'result' => result))
        pid = Process.spawn(exe, '-b', '--factory-startup', '-P', PY, '--', File.join(dir, 'jobs.json'), %i[out err] => File::NULL)
        @run = { 'pid' => pid, 'dir' => dir, 'result' => result, 'batch' => batch, 't0' => Time.now }
      rescue StandardError
        batch&.each { |e| @pending.delete(e['id']) }
        @run = nil
      end

      def poll
        if @run
          r = @run
          fin = File.file?(r['result'])
          over = Time.now - r['t0'] > 60 + 12 * r['batch'].size
          if fin || over || !alive?(r['pid'])
            Process.kill('KILL', r['pid']) rescue nil
            finish(r, fin ? (JSON.parse(File.read(r['result'])) rescue {}) : {})
            @run = nil
          end
        end
        start_batch if @run.nil? && !@queue.empty?
        return unless @run.nil? && @queue.empty?

        UI.stop_timer(@timer) if @timer
        @timer = nil
      end

      def alive?(pid)
        Process.waitpid(pid, Process::WNOHANG).nil?
      rescue SystemCallError
        false
      end

      def finish(run, res)
        pairs = {}
        run['batch'].each_with_index do |e, i|
          out = File.join(run['dir'], "#{i}.png")
          if File.file?(out) && File.size(out).positive?
            File.delete(e['file']) if File.file?(e['file'])
            File.rename(out, e['file'])
            pairs[e['id']] = "#{VERSION}:#{e['key']}"
            @done << { 'id' => e['id'], 'file' => e['file'] }
            Array(e['cleanup']).each { |f| File.delete(f) if File.file?(f) }
          end
          @pending.delete(e['id'])
        end
        set_keys(pairs) unless pairs.empty?
        File.write(File.join(Assets.thumbs, '_last_batch.json'), JSON.generate(res.merge('seconds' => (Time.now - run['t0']).round(1)))) rescue nil
        FileUtils.rm_rf(run['dir'])
      end

      # Previews finished in the background since the last call (the panel reads them as "built").
      def drain = @done.shift(@done.size)
      def busy? = !@run.nil? || !@queue.empty?

      # ---- SketchUp studio ------------------------------------------------------------------------------------

      def mm(v) = v.to_f.mm

      def opts(model)
        ro = model.rendering_options
        si = model.shadow_info
        [ro, si]
      end

      RO = { 'BackgroundColor' => BG, 'SkyColor' => BG, 'GroundColor' => BG, 'DrawGround' => true, 'DrawHorizon' => false, 'EdgeDisplayMode' => false,
             'DrawSilhouettes' => false, 'DisplayInstanceAxes' => false, 'DisplayWatermarks' => false, 'FogDisplay' => false, 'RenderMode' => 3,
             'Texture' => true, 'DisplaySectionPlanes' => false, 'DisplaySectionCuts' => false, 'DisplayColorByLayer' => false,
             'AmbientOcclusion' => true, 'AmbientOcclusionIntensity' => 0.6, 'AmbientOcclusionBias' => 0.02, 'AmbientOcclusionRadius' => 0.6,
             'GroundTransparency' => 0.0, 'DisplayGround' => true }.freeze

      def ao_keys(ro)
        ro.keys.grep(/Occlusion|AO/i)
      end

      # Renders the block's geometry (added to `ents`, millimetres) on the light-grey studio set and writes `file`.
      # Everything it touched (visibility, view, options, shadows) is put back.
      def stage(model, file, size: BIG, azim: -36.0, elev: 25.0, fov: 28.0, fit: 1.14, drop: 0.0, lift: nil, fit_box: nil, sun: [6, 21, 15, 30], light: 72, dark: 52)
        view = model.active_view
        ro, si = opts(model)
        saved_ro = RO.keys.select { |k| (ro[k] rescue nil).nil? ? false : true }.to_h { |k| [k, ro[k]] }
        saved_ro.merge!(ao_keys(ro).to_h { |k| [k, ro[k]] })
        saved_si = %w[DisplayShadows DisplayOnGroundPlane DisplayOnAllFaces UseSunForAllShading Light Dark ShadowTime Latitude Longitude NorthAngle TZOffset].to_h { |k| [k, (si[k] rescue nil)] }
        cam = view.camera
        saved_cam = [cam.eye, cam.target, cam.up, cam.fov, cam.perspective?]
        hidden = model.entities.select { |e| e.respond_to?(:visible?) && e.visible? && e.respond_to?(:visible=) }
        hidden.each { |e| e.visible = false }
        group = model.entities.add_group
        begin
          yield group.entities
          b = fit_box || group.bounds
          return false if b.empty?
          zmin = b.min.z

          dz = lift ? lift.mm - zmin : (zmin.abs > 0.001.mm ? -zmin : 0.0) # a lifted ceiling vignette, or stands on the floor
          group.transformation = Geom::Transformation.translation([0, 0, dz]) unless dz.zero?
          if fit_box
            b = Geom::BoundingBox.new
            b.add(fit_box.min.offset([0, 0, dz]), fit_box.max.offset([0, 0, dz]))
          else
            b = group.bounds
          end
          RO.each { |k, v| (ro[k] = v) if saved_ro.key?(k) }
          { 'DisplayShadows' => true, 'DisplayOnGroundPlane' => true, 'DisplayOnAllFaces' => true, 'UseSunForAllShading' => false, 'Light' => light, 'Dark' => dark,
            'Latitude' => 40.0, 'Longitude' => 0.0, 'NorthAngle' => 0.0, 'TZOffset' => 0.0, 'ShadowTime' => Time.utc(2026, sun[0], sun[1], sun[2], sun[3]) }.each { |k, v| si[k] = v rescue nil }
          c = b.center
          a = azim * Math::PI / 180.0
          e = elev * Math::PI / 180.0
          dir = Geom::Vector3d.new(-Math.sin(a) * Math.cos(e), Math.cos(a) * Math.cos(e), -Math.sin(e)) # eye to centre
          right = dir.cross(Geom::Vector3d.new(0, 0, 1)).normalize
          upv = right.cross(dir).normalize
          t = Math.tan(fov * Math::PI / 360.0)
          # distance so every box corner is inside the frame (perspective): a corner at depth d + rel.dir needs
          # |across| / t <= d + rel.dir, so d >= |across| / t - rel.dir; the farthest need over the 8 corners, plus margin
          d = (0..7).map do |n|
            rel = b.corner(n) - c
            [rel.dot(right).abs, rel.dot(upv).abs].max / t - rel.dot(dir)
          end.max * fit
          eye = c.offset(dir.reverse, d)
          tgt = Geom::Point3d.new(c.x, c.y, c.z - b.depth * drop)
          nc = Sketchup::Camera.new(eye, tgt, Geom::Vector3d.new(0, 0, 1), true, fov)
          nc.aspect_ratio = 1.0 # square picture whatever shape the SketchUp window is
          view.camera = nc
          view.refresh
          File.delete(file) if File.file?(file)
          view.write_image(filename: file, width: size, height: size, antialias: true, transparent: false, compression: 0.0)
          File.file?(file) && File.size(file).positive?
        ensure
          group.erase! if group.valid?
          hidden.each { |h| h.visible = true if h.valid? }
          view.camera = Sketchup::Camera.new(*saved_cam[0, 3], saved_cam[4], saved_cam[3])
          saved_ro.each { |k, v| ro[k] = v rescue nil }
          saved_si.each { |k, v| (si[k] = v) unless v.nil? rescue nil }
        end
      end

      # The 1024 px picture is shrunk to SIZE by Blender in the background; until then (or without Blender) it stays as it is.
      def shrink_later(id, file, key)
        big = "#{file}.big.png"
        FileUtils.cp(file, big)
        if blender
          enqueue([{ 'id' => id, 'file' => file, 'key' => key, 'cleanup' => [big], 'job' => { 'kind' => 'shrink', 'src' => big } }])
        else
          set_keys(id => "#{VERSION}:#{key}")
          File.delete(big)
        end
      end

      JUNK = /person|people|human|figure|entourage|logo|text|scale|\bman\b|woman/i

      def faces_in(e)
        case e
        when Sketchup::Face then 1
        when Sketchup::Group then e.entities.sum { |x| faces_in(x) }
        when Sketchup::ComponentInstance then e.definition.entities.sum { |x| faces_in(x) }
        else 0
        end
      end

      # Library models often carry a scale figure, a logo or stray geometry far from the piece: those are hidden (this
      # runs inside the aborted operation, so the file is untouched) and the picture is framed on the piece alone.
      # Returns the bounds of what stays, or nil to use everything.
      def core_box(defn)
        parts = defn.entities.select { |e| e.respond_to?(:bounds) && e.respond_to?(:visible=) && !e.bounds.empty? }
        anchor = parts.max_by { |e| faces_in(e) }
        return nil unless anchor && faces_in(anchor).positive?

        m = anchor.bounds.diagonal * 0.75
        ex = Geom::BoundingBox.new
        ex.add(anchor.bounds.min.offset([-m, -m, -m]), anchor.bounds.max.offset([m, m, m]))
        box = Geom::BoundingBox.new
        parts.each do |e|
          name = e.respond_to?(:definition) ? "#{e.name} #{e.definition.name}" : (e.respond_to?(:name) ? e.name.to_s : '')
          if e != anchor && (name =~ JUNK || (e.bounds.diagonal > anchor.bounds.diagonal * 2.5 && faces_in(e) < faces_in(anchor) * 0.1))
            e.visible = false
          else
            box.add(e.bounds)
          end
        end
        box.empty? ? nil : box
      end

      def furniture(model, defn, id, key)
        file = Assets.thumb_file(id)
        box = (core_box(defn) rescue nil)
        ok = stage(model, "#{file}.tmp.png", fit_box: box) { |ents| ents.add_instance(defn, Geom::Transformation.new) }
        return false unless ok

        File.delete(file) if File.file?(file)
        File.rename("#{file}.tmp.png", file)
        shrink_later(id, file, key)
        true
      end

      # ---- model-built samples (treatments; material fallback) ---------------------------------------------------

      def mat(model, name, rgb, alpha = nil)
        m = model.materials[name] || model.materials.add(name)
        m.color = Sketchup::Color.new(*rgb)
        m.alpha = alpha if alpha
        m
      end

      # A box from its minimum corner, millimetres, as its own group.
      def bx(ents, x, y, z, w, d, h, m)
        g = ents.add_group
        f = g.entities.add_face([mm(x), mm(y), mm(z)], [mm(x + w), mm(y), mm(z)], [mm(x + w), mm(y + d), mm(z)], [mm(x), mm(y + d), mm(z)])
        f.reverse! if f.normal.z < 0
        f.pushpull(mm(h))
        g.material = m
        g
      end

      def sphere(ents, cx, cy, cz, r, m, seg = 28)
        mesh = Geom::PolygonMesh.new
        rings = seg / 2
        pt = ->(i, j) { th = Math::PI * i / rings; ph = 2 * Math::PI * j / seg; Geom::Point3d.new(mm(cx + r * Math.sin(th) * Math.cos(ph)), mm(cy + r * Math.sin(th) * Math.sin(ph)), mm(cz + r * Math.cos(th))) }
        rings.times { |i| seg.times { |j| mesh.add_polygon(pt.call(i, j), pt.call(i + 1, j), pt.call(i + 1, (j + 1) % seg), pt.call(i, (j + 1) % seg)) } }
        g = ents.add_group
        g.entities.add_faces_from_mesh(mesh, 12, m)
        g
      end

      def material_scene(ents, model, m)
        bx(ents, -300, -300, 0, 600, 600, 45, m)
        sphere(ents, 200, -180, 45 + 115, 115, m)
      end

      def floor(ents, model, w = 2600, d = 2000)
        bx(ents, -w / 2, -d + 100, -40, w, d, 40, mat(model, 'ARCH_floor', [206, 190, 166]))
      end

      # One back wall 2400 wide and a short return on the left, with `blk` adding the treatment; kinds below.
      def wall_scene(ents, model, kind, spec = nil)
        paint = mat(model, 'ARCH_paint', [234, 227, 216])
        trim = mat(model, 'ARCH_trim', [244, 242, 238])
        floor(ents, model)
        bx(ents, 1100, -1000, 0, 100, 1000, 2400, paint) # right return (the camera looks from the left)
        wall = ents.add_group
        wall.entities.add_face([mm(-1200), 0, 0], [mm(1200), 0, 0], [mm(1200), 0, mm(2400)], [mm(-1200), 0, mm(2400)])
        f = wall.entities.grep(Sketchup::Face).first
        f.reverse! if f.normal.y < 0
        f.pushpull(mm(140)) # extruded toward +y
        wall.material = paint
        yield(trim, paint, wall) if block_given?
      end

      def frame(ents, x, z, w, h, t, depth, m, y = 0) # a raised rectangular moulding frame on the wall face (y = 0)
        bx(ents, x, y - depth, z, w, depth, t, m)
        bx(ents, x, y - depth, z + h - t, w, depth, t, m)
        bx(ents, x, y - depth, z + t, t, depth, h - 2 * t, m)
        bx(ents, x + w - t, y - depth, z + t, t, depth, h - 2 * t, m)
      end

      def niche(wall, x, z, w, h, depth)
        f = wall.entities.grep(Sketchup::Face).find { |q| q.normal.y.abs > 0.99 && q.bounds.min.y.abs < 0.001.mm }
        return unless f

        loop_face = wall.entities.add_face([mm(x), 0, mm(z)], [mm(x + w), 0, mm(z)], [mm(x + w), 0, mm(z + h)], [mm(x), 0, mm(z + h)])
        loop_face.pushpull(loop_face.normal.y < 0 ? -mm(depth) : mm(depth))
      end

      def disc(ents, cx, cy, z, r, h, m)
        g = ents.add_group
        g.entities.add_circle([mm(cx), mm(cy), mm(z)], Geom::Vector3d.new(0, 0, 1), mm(r), 24)
        f = g.entities.grep(Sketchup::Face).first || g.entities.add_face(g.entities.grep(Sketchup::Edge))
        f.reverse! if f.normal.z < 0
        f.pushpull(mm(h))
        g.material = m
        g
      end

      # A ceiling seen from below as a small room corner: the slab, two short walls, the treatment, the lights lit.
      # Built with the slab underside at 900 over walls hanging 900 (the render raises it, see TREATMENT_VIEW lift).
      def ceiling_scene(ents, model, kind)
        paint = mat(model, 'ARCH_paint', [234, 227, 216])
        trim = mat(model, 'ARCH_trim', [244, 242, 238])
        lit = mat(model, 'ARCH_lit', [255, 240, 205])
        black = mat(model, 'ARCH_black', [34, 34, 36])
        brass = mat(model, 'ARCH_brass', [196, 160, 92])
        bx(ents, -1300, -1100, 900, 2600, 1240, 60, paint)   # the slab
        bx(ents, -1300, 0, 0, 2600, 140, 900, paint)         # back wall stub
        bx(ents, 1200, -1100, 0, 100, 1100, 900, paint)      # right wall stub
        bx(ents, -1300, -40, 860, 2500, 40, 40, trim)        # cornice along the back wall
        bx(ents, 1160, -1100, 860, 40, 1100, 40, trim)       # and the right wall
        case kind
        when 'ceiling_cove'
          bx(ents, -1300, -450, 680, 2050, 450, 220, trim)   # drop band along the back wall
          bx(ents, 750, -1100, 680, 450, 1100, 220, trim)    # and the right wall
          bx(ents, -1300, -510, 896, 2050, 60, 4, lit)       # the lit cove, glowing on the slab
          bx(ents, 690, -1100, 896, 60, 650, 4, lit)
          [-700, 0].each { |x| disc(ents, x, -800, 900, 55, -10, lit) }
        when 'ceiling_flat'
          [-700, 0, 700].each { |x| [-850, -420].each { |y| disc(ents, x, y, 900, 50, -12, lit) } }
          bx(ents, -1300, -1100, 900, 2600, 6, 4, trim) # a shadow-gap line at the front edge
        when 'downlights'
          [-800, -270, 260, 790].each { |x| [-900, -450].each { |y| disc(ents, x, y, 900, 55, -14, lit) } }
        when 'pendants'
          [-650, 0, 650].each_with_index do |x, i|
            h = 520 + i * 90
            bx(ents, x - 4, -550 - 4, 900 - h, 8, 8, h, black)
            sphere(ents, x, -550, 900 - h - 80, 140, i == 1 ? brass : trim, 24)
            disc(ents, x, -550, 900, 45, -14, black)
          end
        when 'track'
          bx(ents, -1100, -600, 886, 2200, 36, 14, black)
          [-800, -270, 260, 790].each_with_index do |x, i|
            bx(ents, x - 4, -590, 700, 8, 8, 186, black)
            sphere(ents, x, -582, 660, 75, black, 16)
            disc(ents, x, -582, 590, 55, 10, lit) if i.positive?
          end
        end
        true
      end

      # A bathroom piece on a floor with the back wall behind it (WC, basin, bath, shower).
      def bath_scene(ents, model, kind)
        white = mat(model, 'ARCH_ceramic', [247, 247, 245])
        tile = mat(model, 'ARCH_tile', [226, 222, 214])
        stone = mat(model, 'ARCH_stone', [214, 208, 198])
        wood = mat(model, 'ARCH_vanity', [150, 110, 76])
        chrome = mat(model, 'ARCH_chrome', [200, 204, 208])
        glass = mat(model, 'ARCH_glass', [190, 214, 220], 0.3)
        mirror = mat(model, 'ARCH_mirror', [196, 210, 216])
        floor(ents, model, 2000, 1800)
        bx(ents, -1000, 0, 0, 2000, 60, 2200, tile)
        case kind
        when 'wc'
          Procedural::Sanitary.wc(ents, materials: { ceramic: white, seat: white })
        when 'basin'
          Procedural::Sanitary.vanity(ents, w: 800, materials: { carcass: wood, front: wood, metal: chrome, stone: stone, ceramic: white, mirror: mirror })
        when 'shower'
          Procedural::Sanitary.shower(ents, -450, -900, 450, 0, 0, open: %i[s], wall: :n, materials: { stone: stone, metal: chrome, glass: glass })
        when 'bath'
          bx(ents, -850, -750, 0, 1700, 750, 110, white)
          bx(ents, -850, -750, 110, 1700, 70, 440, white)
          bx(ents, -850, -70, 110, 1700, 70, 440, white)
          bx(ents, -850, -750, 110, 70, 750, 440, white)
          bx(ents, 780, -750, 110, 70, 750, 440, white)
          bx(ents, -780, -680, 110, 1560, 610, 8, glass)
          bx(ents, 0, -45, 550, 16, 30, 160, chrome)
        end
        true
      end

      def treatment(model, ents, id)
        gold = mat(model, 'ARCH_brass', [196, 160, 92])
        case id
        when 'panels_neoclassical'
          wall_scene(ents, model, id) do |trim, _p, _w|
            bx(ents, -1200, -30, 880, 2400, 30, 60, trim)   # dado rail
            bx(ents, -1200, -20, 0, 2400, 20, 140, trim)    # skirting
            4.times { |i| frame(ents, -1120 + i * 590, 200, 520, 640, 35, 16, trim) }
            4.times { |i| frame(ents, -1120 + i * 590, 1100, 520, 1000, 35, 16, trim) }
            bx(ents, -1200, -35, 2330, 2400, 35, 70, trim)  # crown
          end
        when 'panels_art_deco'
          dark = mat(model, 'ARCH_deco', [78, 92, 96])
          wall_scene(ents, model, id) do |trim, _p, _w|
            bx(ents, -1200, -18, 0, 2400, 18, 2400, dark)    # upholstered feature wall
            23.times { |i| bx(ents, -1150 + i * 105, -34, 140, 55, 16, 2160, dark) } # flutes
            12.times { |i| bx(ents, -1200, -40, 140 + i * 200, 2400, 6, 10, gold) if i.even? } # brass inlay
            bx(ents, -1200, -40, 2300, 2400, 40, 100, trim)
            bx(ents, -1200, -30, 0, 2400, 30, 140, trim)
          end
        when 'panels_wainscot'
          wall_scene(ents, model, id) do |trim, _p, _w|
            bx(ents, -1200, -14, 0, 2400, 14, 1000, trim)
            20.times { |i| bx(ents, -1150 + i * 120, -24, 120, 24, 10, 820, trim) } # battens
            bx(ents, -1200, -40, 1000, 2400, 40, 36, trim) # cap rail
            bx(ents, -1200, -30, 0, 2400, 30, 140, trim)
          end
        when 'panels_niche'
          wall_scene(ents, model, id) do |trim, _p, wall|
            dark = mat(model, 'ARCH_nichebk', [70, 52, 40])
            lit = mat(model, 'ARCH_lit', [255, 238, 200])
            warm = mat(model, 'ARCH_decor', [190, 140, 92])
            [-900, -250, 400].each { |x| niche(wall, x, 700, 500, 1200, 110) }
            wall.entities.grep(Sketchup::Face).each do |f| # the niche insides: a dark back so the recess reads
              next unless f.bounds.max.y > 1.mm && f.bounds.max.y < 112.mm

              f.material = dark
              f.back_material = dark
            end
            [-900, -250, 400].each do |x|
              bx(ents, x - 30, -30, 660, 560, 30, 30, trim)
              bx(ents, x + 10, 6, 1862, 480, 22, 12, lit)         # the light strip under the niche head
              bx(ents, x + 6, 6, 1280, 488, 100, 16, trim)        # a shelf
              sphere(ents, x + 250, 60, 700 + 100, 100, warm, 20) # a vase on the sill
            end
            bx(ents, -1200, -30, 0, 2400, 30, 140, trim)
          end
        when 'rail_dado'
          wall_scene(ents, model, id) do |trim, _p, _w|
            lower = mat(model, 'ARCH_lower', [112, 128, 120])
            bx(ents, -1200, -10, 0, 2400, 10, 900, lower)
            bx(ents, -1200, -34, 880, 2400, 34, 50, trim)
            bx(ents, -1200, -20, 0, 2400, 20, 150, trim)
          end
        when 'rail_picture'
          wall_scene(ents, model, id) do |trim, _p, _w|
            bx(ents, -1200, -30, 2150, 2400, 30, 55, trim)
            bx(ents, -1200, -20, 0, 2400, 20, 150, trim)
            art = mat(model, 'ARCH_art', [168, 120, 84])
            [-700, 150].each do |x|
              bx(ents, x, -35, 1180, 760, 35, 940, mat(model, 'ARCH_frame', [48, 44, 40]))
              bx(ents, x + 50, -40, 1230, 660, 8, 840, art)
            end
          end
        when 'wall_feature'
          wood = mat(model, 'ARCH_feature', [112, 78, 52])
          wall_scene(ents, model, id) do |trim, _p, _w|
            bx(ents, -1200, -20, 0, 2400, 20, 2400, wood)
            30.times { |i| bx(ents, -1190 + i * 80, -34, 140, 36, 14, 2160, mat(model, 'ARCH_feature2', [130, 92, 62])) }
            bx(ents, -1200, -20, 0, 2400, 20, 140, trim)
          end
        when 'partition_glass'
          floor(ents, model, 2400, 1600)
          black = mat(model, 'ARCH_black', [34, 34, 36])
          glass = mat(model, 'ARCH_glass', [190, 214, 220], 0.28)
          bx(ents, -900, -25, 0, 1800, 50, 40, black)
          bx(ents, -900, -25, 2360, 1800, 50, 40, black)
          [-900, -300, 300, 860].each { |x| bx(ents, x, -25, 40, 40, 50, 2320, black) }
          [-860, -260, 340].each { |x| bx(ents, x, -6, 40, 560, 12, 2320, glass) }
          bx(ents, -900, -25, 1000, 1800, 50, 30, black)
        when 'partition_timber'
          floor(ents, model, 2400, 1600)
          wood = mat(model, 'ARCH_timber', [150, 108, 72])
          bx(ents, -900, -45, 0, 1800, 90, 2400, mat(model, 'ARCH_core', [118, 84, 56]))
          15.times { |i| bx(ents, -900 + i * 120, -55, 0, 118, 12, 2400, i.even? ? wood : mat(model, 'ARCH_timber2', [138, 98, 64])) }
          bx(ents, -920, -50, 0, 20, 100, 2400, wood)
          bx(ents, 900, -50, 0, 20, 100, 2400, wood)
        when 'partition_slats'
          floor(ents, model, 2400, 1600)
          wood = mat(model, 'ARCH_slat', [160, 116, 76])
          bx(ents, -900, -25, 0, 1800, 50, 50, wood)
          bx(ents, -900, -25, 2350, 1800, 50, 50, wood)
          27.times { |i| bx(ents, -900 + i * 67, -20, 50, 28, 40, 2300, wood) }
        when 'ceiling_cove', 'ceiling_flat', 'fix:downlights', 'fix:pendants', 'fix:track'
          ceiling_scene(ents, model, id.sub('fix:', ''))
        else
          return false
        end
        true
      end

      CEILING_VIEW = { elev: -22.0, azim: -30.0, fov: 34.0, lift: 2800, dark: 78, light: 58, fit: 1.1, sun: [3, 20, 11, 0] }.freeze
      TREATMENT_VIEW = { 'ceiling_cove' => CEILING_VIEW, 'ceiling_flat' => CEILING_VIEW, 'panels_niche' => { elev: 12.0, azim: -30.0, fit: 1.1 },
                         'partition_glass' => {}, 'partition_timber' => {}, 'partition_slats' => {} }.freeze

      # Fixtures: the bathroom pieces and the lights, each as a small scene (the ceiling ones a ceiling corner seen from below).
      def fixture_render(model, id, key)
        slug = id.sub('fix:', '')
        file = Assets.thumb_file(id)
        ceiling = %w[downlights pendants track].include?(slug)
        view = ceiling ? CEILING_VIEW : { sun: [3, 20, 13, 0], fit: 1.18, elev: 22.0, azim: -34.0 }
        view = view.merge(fit: 1.3, elev: 14.0, azim: -30.0) if slug == 'shower'
        ok = stage(model, "#{file}.tmp.png", **view) do |ents|
          case slug
          when 'wall_lights'
            wall_scene(ents, model, id) do |trim, _p, _w|
              brass = mat(model, 'ARCH_brass', [196, 160, 92])
              lit = mat(model, 'ARCH_lit', [255, 238, 200])
              [-500, 500].each do |x|
                bx(ents, x - 40, -30, 1500, 80, 30, 200, brass)
                sphere(ents, x, -110, 1650, 85, lit, 20)
                bx(ents, x - 70, -4, 1700, 140, 4, 700, lit) # the glow up the wall
              end
              bx(ents, -1200, -30, 0, 2400, 30, 140, trim)
            end
          when 'downlights', 'pendants', 'track' then ceiling_scene(ents, model, slug)
          else bath_scene(ents, model, slug)
          end
        end
        return false unless ok

        File.delete(file) if File.file?(file)
        File.rename("#{file}.tmp.png", file)
        shrink_later(id, file, key)
        true
      end

      # A furniture template: the engine's tree (fetched by assets.rb) built in the studio like a library model.
      def template_render(model, id, key, tree)
        file = Assets.thumb_file(id)
        ok = stage(model, "#{file}.tmp.png") do |ents|
          Builder::OPS['furniture'].call(model, ents.add_group, nil, 'op' => 'furniture', 'tree' => tree)
        end
        return false unless ok

        File.delete(file) if File.file?(file)
        File.rename("#{file}.tmp.png", file)
        shrink_later(id, file, key)
        true
      end

      def treatment_render(model, id, key)
        slug = id.sub('trt:', '')
        file = Assets.thumb_file(id)
        view = { sun: [3, 20, 13, 0], fit: 1.14 }.merge(TREATMENT_VIEW.fetch(slug, {}))
        ok = stage(model, "#{file}.tmp.png", **view) { |ents| treatment(model, ents, slug) || raise(ArgumentError, "no sample for #{id}") }
        return false unless ok

        File.delete(file) if File.file?(file)
        File.rename("#{file}.tmp.png", file)
        shrink_later(id, file, key)
        true
      end

      # SketchUp-only material preview (no Blender): the sample board and sphere in the studio scene.
      def material_fallback(model, mat_obj, id, key)
        file = Assets.thumb_file(id)
        ok = stage(model, "#{file}.tmp.png", elev: 32.0, fit: 1.0) { |ents| material_scene(ents, model, mat_obj) }
        return false unless ok

        File.delete(file) if File.file?(file)
        File.rename("#{file}.tmp.png", file)
        shrink_later(id, file, key)
        true
      end
    end
  end
end
