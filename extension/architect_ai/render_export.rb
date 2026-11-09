require 'json'

module ArchitectAI
  # Photoreal hand-off, Stage 2.
  # - D5 Render has no public API (checked 2026-11-09). Its official route is the D5 LiveSync plugin, which reads the
  #   SketchUp model as it is: materials (SketchUp 2025+ PBR: roughness, metallic, normal maps), textures at real size,
  #   scenes and tags. `d5_readiness` checks those properties; nothing here touches D5 itself.
  # - Independent route (open source): `export` writes the model as OBJ plus <base>.render.json (PBR records and
  #   cameras); tools/render_cycles.py renders it in Blender Cycles, headless.
  module RenderExport
    # Every ARCHITECT AI material with what a LiveSync renderer reads from it; problems listed by name.
    def self.d5_readiness(model)
      ours = model.materials.select { |m| m.get_attribute(DICT, 'spec') }
      problems = []
      textured = 0
      ours.each do |m|
        spec = JSON.parse(m.get_attribute(DICT, 'spec'))
        tex = spec['texture']
        if tex && tex['available']
          textured += 1
          w = m.texture && m.texture.width.to_mm
          problems << "#{m.name}: texture size #{w&.round} mm, finish says #{tex['tile_mm'][0]} mm" unless w && (w - tex['tile_mm'][0]).abs < 1
          problems << "#{m.name}: no normal map" if m.respond_to?(:normal_texture) && !m.normal_texture
        end
        problems << "#{m.name}: no PBR roughness" if m.respond_to?(:roughness_enabled?) && !m.roughness_enabled?
      end
      { 'materials' => ours.size, 'textured' => textured, 'scenes' => model.pages.map(&:name),
        'tags' => model.layers.size, 'emitters' => ours.map(&:name).grep(/LED Emitter/), 'problems' => problems }
    end

    # Panel button: the current view plus every perspective scene, rendered by tools/render_cycles.py in the background.
    # Calls done at once (the render takes minutes); the status bar reports when the images are written.
    # dry_run: export only (tests: the selftest runner waits for every child process of SketchUp)
    def self.photoreal(model, dry_run: false, &done)
      return done.call(false, 'Save the model first: the images are written next to it') if model.path.empty?

      cfg = Engine.config
      script = File.join(File.dirname(cfg['engine_dir']), 'tools', 'render_cycles.py')
      return done.call(false, "Renderer script missing: #{script}") unless File.file?(script)

      base = File.join(File.dirname(model.path), "#{model.title}.photoreal")
      view = model.active_view
      aspect = view.vpwidth.to_f / view.vpheight
      cam = lambda do |name, c, interior| # Cycles takes the vertical field of view
        fov = c.fov_is_height? ? c.fov : (2 * Math.atan(Math.tan(c.fov.degrees / 2) / aspect)).radians
        { 'name' => name, 'eye' => c.eye, 'target' => c.target, 'fov' => fov, 'exposure' => interior ? 1.5 : 0 }
      end
      house = House.find(model)
      inside = ->(c) { house && house.bounds.contains?(c.eye) }
      cams = [cam.call('current_view', model.active_view.camera, inside.call(model.active_view.camera))]
      model.pages.each { |p| cams << cam.call(p.name.downcase.gsub(/[^a-z0-9]+/, '_'), p.camera, inside.call(p.camera)) if p.camera.perspective? }
      export(model, base, cams)
      return done.call(true, "Exported #{cams.size} view(s) for Blender (dry run)", 'views' => cams.map { |c| c['name'] }) if dry_run

      report = "#{base}.cycles_report.json"
      File.delete(report) if File.exist?(report)
      pid = Process.spawn(cfg['pythonw'], script, base, '--samples', '256', '--size', '2560x1600', in: File::NULL, out: File::NULL, err: File::NULL, close_others: true)
      Process.detach(pid) # a background render: SketchUp neither waits for it nor shares its console handles
      started = Time.now
      check = lambda do
        next UI.start_timer(5, false) { check.call } if !File.exist?(report) && Time.now - started < 3600

        err = File.exist?(report) && (JSON.parse(File.read(report))['error'] rescue 'unreadable report')
        Sketchup.status_text = if !File.exist?(report) then 'ARCHITECT AI: photoreal render did not finish within an hour'
                               elsif err then "ARCHITECT AI: photoreal render failed: #{err}"
                               else "ARCHITECT AI: photoreal renders saved as #{base}.cycles_*.png"
                               end
      end
      check.call
      done.call(true, "Rendering #{cams.size} view(s) in Blender Cycles in the background; images: #{base}.cycles_<view>.png", 'views' => cams.map { |c| c['name'] })
    end

    # cameras: [{ 'name', 'eye' => Point3d, 'target' => Point3d, 'fov' => degrees (vertical), 'exposure' => stops (optional) }]
    def self.export(model, base, cameras)
      ok = model.export("#{base}.obj", { triangulated_faces: true, doublesided_faces: false, edges: false, texture_maps: true,
                                         swap_yz: false, units: 'meter', selectionset_only: false, show_summary: false })
      raise IOError, "SketchUp could not export #{base}.obj" unless ok && File.exist?("#{base}.obj")

      mats = model.materials.to_h do |m|
        spec = m.get_attribute(DICT, 'spec')
        rec = spec ? JSON.parse(spec) : { 'color' => m.color.to_a.first(3), 'alpha' => m.alpha }
        [m.name, rec.merge('emitter' => m.name.include?('LED Emitter'))]
      end
      m = ->(p) { p.to_a.map { |v| v.to_m.round(4) } }
      cams = cameras.map { |c| { 'name' => c['name'], 'eye' => m.call(c['eye']), 'target' => m.call(c['target']), 'fov' => c['fov'], 'exposure' => c['exposure'] || 0 } }
      File.write("#{base}.render.json", JSON.pretty_generate('obj' => "#{base}.obj", 'units' => 'm', 'materials' => mats, 'cameras' => cams))
      "#{base}.render.json"
    end
  end
end
