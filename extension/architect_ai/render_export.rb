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
