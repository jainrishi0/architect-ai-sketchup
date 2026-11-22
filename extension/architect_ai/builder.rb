module ArchitectAI
  DICT = 'architect_ai'.freeze

  # Applies engine operations (millimetres) to the model as ONE undoable step.
  # Any error rolls the whole step back, so a failed build never leaves partial geometry.
  module Builder
    # into:    existing group to build inside (coordinates are then local to it)
    # at:      Point3d to place the new group at
    # replace: name prefix of earlier sibling groups (inside `into`) to remove in the same step
    # root:    an existing group to build into instead of a new one (its storey / zone containers are reused by name)
    # erase:   entities removed in the same undo step (e.g. the room being rebuilt)
    def self.apply(model, operations, name:, into: nil, at: nil, attributes: {}, replace: nil, root: nil, erase: [])
      model.start_operation("ARCHITECT AI: #{name}", true)
      selected = model.selection.to_a # painting grain (Face#position_material) may clear the user's selection
      parent = into ? into.entities : model.active_entities
      if replace
        parent.grep(Sketchup::Group).select { |g| g.name.start_with?(replace) }.each(&:erase!)
      end
      erase.select(&:valid?).each(&:erase!)
      containers = {}
      if root
        seed(root, '', containers)
      else
        root = parent.add_group
        root.name = name
        root.transform!(at.is_a?(Geom::Transformation) ? at : Geom::Transformation.translation(at)) if at
      end
      attributes.each { |k, v| root.set_attribute(DICT, k.to_s, v) }
      operations.each do |op|
        handler = OPS[op['op']] or raise ArgumentError, "unknown operation: #{op['op'].inspect}"
        handler.call(model, op['path'] ? container(model, root, op['path'], containers) : root, into, op)
      end
      dynamic_attributes(root, attributes) if attributes['type'].to_s == 'furniture'
      model.selection.add(selected.select(&:valid?)) if model.selection.empty? && !selected.empty?
      model.commit_operation
      root
    rescue StandardError
      model.abort_operation
      raise
    end

    # W2: a Dynamic Components dictionary on the top-level Studio piece, so SketchUp's Component Options lists its name, template, size
    # (mm), material and door style. Labels and read-only text only (_<name>_label, _<name>_formlabel, _<name>_access = VIEW, units
    # STRING): no formulas and no scale attributes, so nothing can rescale the geometry.
    DC = 'dynamic_attributes'.freeze

    def self.dynamic_attributes(group, attrs)
      params = ((JSON.parse(attrs['spec'].to_s) rescue {}) || {})['params'] || {}
      mat = params.find { |k, _| k.to_s.start_with?('material_') }&.last
      b = group.definition.bounds # own axes: a rotated piece keeps its width / depth
      rows = {
        'piece_name' => ['Name', group.name], 'template' => ['Template', attrs['template'].to_s],
        'width_mm' => ['Width (mm)', b.width.to_mm.round.to_s], 'depth_mm' => ['Depth (mm)', b.height.to_mm.round.to_s],
        'height_mm' => ['Height (mm)', b.depth.to_mm.round.to_s],
        'material' => ['Material', (mat.is_a?(Hash) ? mat['value'] : mat).to_s],
        'door_style' => ['Door style', ((params['door_style'] || {})['value'] || 'overlay').to_s]
      }
      rows.each do |k, (label, value)|
        group.set_attribute(DC, k, value)
        group.set_attribute(DC, "_#{k}_label", k)
        group.set_attribute(DC, "_#{k}_formlabel", label)
        group.set_attribute(DC, "_#{k}_access", 'VIEW')
        group.set_attribute(DC, "_#{k}_units", 'STRING')
      end
    end

    # One undo step, the Ruby API tutorials' pattern: an error aborts it, so the undo stack is never left open.
    # transparent: merged into the previous step (one Ctrl+Z undoes both).
    def self.operation(model, name, transparent: false)
      model.start_operation("ARCHITECT AI: #{name}", true, false, transparent)
      result = yield
      model.commit_operation
      result
    rescue StandardError
      model.abort_operation
      raise
    end

    # Existing containers under `root` (groups typed storey / zone), keyed like container() keys them.
    def self.seed(group, prefix, cache)
      group.entities.grep(Sketchup::Group).each do |g|
        next unless %w[storey zone].include?(g.get_attribute(DICT, 'type'))

        key = prefix.empty? ? g.name : "#{prefix}/#{g.name}"
        cache[key] = g
        seed(g, key, cache)
      end
    end

    # op['path'] = [{name, tag, folder, type, ...}, ...]: nested container groups (storey, room) created once per build,
    # each with its own tag, so the Tags panel can show / hide a storey or a room as well as a system.
    def self.container(model, root, path, cache)
      parent = root
      path.each_with_index do |c, i|
        key = path[0..i].map { |p| p['name'] }.join('/')
        parent = cache[key] ||= begin
          g = parent.entities.add_group
          g.name = c['name']
          g.layer = tag(model, c['tag'], c['folder']) if c['tag']
          c.each { |k, v| g.set_attribute(DICT, k, v.to_s) unless %w[name tag folder].include?(k) }
          g
        end
      end
      parent
    end

    # A tag, created on first use and filed in its tag folder (SketchUp 2021+; older versions keep a flat list).
    def self.tag(model, name, folder = nil)
      layer = node_tag(model, name)
      if folder && model.layers.respond_to?(:add_folder)
        f = model.layers.folders.find { |x| x.name == folder } || model.layers.add_folder(folder)
        f.add_layer(layer) unless layer.folder == f
      end
      layer
    end

    # OpenCutList interoperability: its own attribute dictionary on the material, in the format it reads
    # (type, std_thicknesses, grained, description). Values a user already set in OpenCutList are never overwritten.
    OCL = 'ladb_opencutlist'.freeze

    def self.opencutlist(mat, ocl)
      return if mat.get_attribute(OCL, 'type') # already defined (by OpenCutList or an earlier build): the user's choice

      ocl.each { |k, v| mat.set_attribute(OCL, k, v) }
    end

    def self.material(model, spec)
      return nil unless spec
      # AI4: a material the owner brought in (Architextures, AmbientCG, Cosmos ...) is used exactly as it is
      return model.materials[spec['name']] if spec['model_material'] && model.materials[spec['name']]

      mat = model.materials[spec['name']] || model.materials.add(spec['name'])
      opencutlist(mat, spec['ocl']) if spec['ocl']
      mat.set_attribute(DICT, 'fixed_colour', true) if spec['fixed_colour'] # the finish colour is measured against a photo: Style.grade must not replace it
      # a material is (re)built only when its record changed: textures are files, loading them per part is slow
      sig = JSON.generate(spec.slice('color', 'alpha', 'roughness', 'metallic', 'texture'))
      return mat if mat.get_attribute(DICT, 'spec') == sig

      tex = spec['texture']
      maps = tex && tex['available'] && tex['maps']
      if maps
        mat.texture = [maps['diff'], tex['tile_mm'][0].mm, tex['tile_mm'][1].mm] # real-world size of one tile
        if tex['tint'] # recolour the texture to the finish colour (one weave, several fabric colours)
          mat.color = Sketchup::Color.new(*spec['color'])
          mat.colorize_type = Sketchup::Material::COLORIZE_TINT
        end
      else
        mat.texture = nil
        mat.color = Sketchup::Color.new(*spec['color'])
      end
      mat.alpha = spec['alpha'] if spec['alpha']
      pbr(mat, spec, maps) if mat.respond_to?(:roughness_factor=) # SketchUp 2025+
      mat.set_attribute(DICT, 'spec', sig)
      mat
    end

    # PBR metallic / roughness (SketchUp 2025+): factors always; roughness and normal maps from the texture set.
    def self.pbr(mat, spec, maps)
      mat.metalness_enabled = true
      mat.metallic_factor = spec['metallic'].to_f
      mat.roughness_enabled = true
      mat.roughness_factor = spec['roughness'].to_f
      if maps
        mat.roughness_texture = maps['rough']
        mat.normal_texture = maps['nor_gl']
        mat.normal_style = Sketchup::Material::NORMAL_STYLE_OPENGL # Poly Haven "nor_gl" = OpenGL convention
        mat.normal_enabled = true
      elsif mat.normal_texture
        mat.normal_enabled = false
      end
    end

    def self.box(model, root, _into, op)
      x, y, z = op['origin'].map(&:mm)
      w, d, h = op['size'].map(&:mm)
      group = root.entities.add_group
      group.name = op['name'].to_s
      face = group.entities.add_face([x, y, z], [x + w, y, z], [x + w, y + d, z], [x, y + d, z])
      face.reverse! if face.normal.z < 0
      face.pushpull(h)
      group.material = material(model, op['material']) if op['material']
      group.set_attribute(DICT, 'type', 'part')
      group.set_attribute(DICT, 'category', op['category'].to_s)
      group.layer = tag(model, op['tag'], op['tag_folder']) if op['tag']
      part_extras(model, group, op)
    end

    # Optional on box / solid parts: face_finish (paint, wallpaper, flooring = material of the faces whose local normal
    # matches, independent of the part's own material) and quantity (value, unit, basis) for the BOQ.
    def self.part_extras(model, group, op)
      if (ff = op['face_finish'])
        n = Geom::Vector3d.new(*ff['normal'])
        mat = material(model, ff['material'])
        group.entities.grep(Sketchup::Face).each { |f| f.material = mat if f.normal.samedirection?(n) }
        group.set_attribute(DICT, 'face_finish', ff['material']['name'])
      end
      group.set_attribute(DICT, 'quantity', JSON.generate(op['quantity'])) if op['quantity']
    end

    # Paints a named part of the target group (e.g. a room's "Floor").
    def self.paint(model, _root, into, op)
      raise ArgumentError, 'paint needs a target group' unless into

      part = into.entities.grep(Sketchup::Group).find { |g| g.name == op['target'] }
      part.material = material(model, op['material']) if part
    end

    # Furniture: a component tree from the engine. Each node becomes a component instance; nodes with the
    # same key share ONE definition (four legs = one leg definition), so models stay light and editable.
    # With op['item'] (room layouts) each piece gets its own furniture group, placed by translation(at) *
    # rotation(rot), carrying the same attributes as a Studio item, so it can be edited, updated and scheduled.
    def self.furniture(model, root, _into, op)
      layer = tag(model, op['tag'] || 'AI Furniture', op['tag_folder'])
      target = root
      if (item = op['item'])
        target = root.entities.add_group
        target.name = op['name'].to_s
        target.layer = layer # the item group is tagged like its parts (it was left on Untagged)
        target.transformation = Geom::Transformation.translation(Geom::Vector3d.new(*op['at'].map(&:mm))) *
                                Geom::Transformation.rotation(ORIGIN, Z_AXIS, op['rot'].to_f.degrees)
        item.each { |k, v| target.set_attribute(DICT, k, v.is_a?(String) ? v : JSON.generate(v)) }
      end
      # a model from the owner's library stands in for the generated tree (which is built if the file cannot be used)
      if op['model'] && (inst = Models.place(model, target.entities, op['model']))
        inst.layer = layer
        inst.name = op['name'].to_s
        return inst
      end
      build_node(model, target.entities, op['tree'], {}, layer)
    end

    # Plan symbols (door swings) belong to plan views only: their tag starts hidden in the model; the drawing scenes
    # show it in "AI Plan" and hide it in the 3D views (Actions.make_drawings).
    PLAN_SYMBOLS = 'AI Plan Symbols'.freeze

    def self.node_tag(model, name)
      fresh = model.layers[name].nil?
      layer = model.layers.add(name)
      layer.visible = false if fresh && name == PLAN_SYMBOLS
      layer
    end

    def self.build_node(model, entities, n, cache, tag)
      # hardware-only node: in the schedule, no geometry
      return nil if n['meshes'].empty? && n['children'].empty? && !n['curves']

      # a kit of real parts (bedding) replaces this node's generated children when its file is there
      if n['model'] && (kit = Models.place_kit(model, entities, n['model']))
        kit.name = n['name']
        kit.layer = tag
        return kit
      end

      grained = grain?(n['material'])
      # grain is painted into the definition, so the same part in two woods needs two definitions
      key = n['key'] && (grained ? "#{n['key']}|#{n['material']['id']}" : n['key'])
      defn = key && (cache[key] || model.definitions.find { |d| d.get_attribute(DICT, 'key') == key })
      unless defn
        defn = model.definitions.add(n['name'])
        defn.set_attribute(DICT, 'key', key) if key
        n['meshes'].each { |m| add_mesh(defn.entities, m) }
        (n['curves'] || []).each { |c| defn.entities.add_curve(c.map { |p| Geom::Point3d.new(*p.map(&:mm)) }) } # plan symbols
        n['children'].each { |c| build_node(model, defn.entities, c, cache, tag) }
        grain(defn.entities, material(model, n['material']), n['material']) if grained
        cache[key] = defn if key
      end
      t = Geom::Transformation.translation(Geom::Vector3d.new(*n['at'].map(&:mm))) *
          Geom::Transformation.rotation(ORIGIN, Z_AXIS, n['rot'].to_f.degrees) *
          Geom::Transformation.rotation(ORIGIN, X_AXIS, n['tilt'].to_f.degrees)
      inst = entities.add_instance(defn, t)
      inst.name = n['name']
      inst.material = material(model, n['material']) if n['material']
      inst.layer = n['tag'] ? node_tag(model, n['tag']) : tag
      inst.set_attribute(DICT, 'role', n['role'].to_s)
      inst.set_attribute(DICT, 'motion', JSON.generate(n['motion'])) if n['motion'] # Q6: kinematics of a moving part
      part_record(inst, n['part'], n['hw'])
      inst
    end

    # W1 part contract: a board's manufacturing record (the `ai_part` dictionary Procedural::Casework and Manufacturing read) and a
    # fitting's record (`ai_hw`) go on the INSTANCE: two parts share one definition (Side left and right), their records differ.
    # Numbers are written as floats (the nesting groups sheets by thickness: 18 and 18.0 would split them).
    PART = 'ai_part'.freeze
    HW = 'ai_hw'.freeze

    def self.part_record(inst, part, hw)
      if part
        %w[part kind board band grain].each { |k| inst.set_attribute(PART, k, part[k].to_s) }
        %w[t len wid].each { |k| inst.set_attribute(PART, k, part[k].to_f) }
        inst.set_attribute(PART, 'band_t', JSON.generate(part['band_t'] || {}))
        inst.set_attribute(PART, 'hw', JSON.generate(part['hw'] || []))
      end
      inst.set_attribute(HW, 'json', JSON.generate(hw)) if hw
    end

    # Architectural solid (wall with openings, column, beam, lintel, chajja): one group, its own placement,
    # counted by the BOQ by volume. merge: grid faces that are coplanar are joined into one face per side.
    def self.solid(model, root, _into, op)
      group = root.entities.add_group
      group.name = op['name'].to_s
      group.transformation = Geom::Transformation.translation(Geom::Vector3d.new(*op['at'].map(&:mm))) *
                             Geom::Transformation.rotation(ORIGIN, Z_AXIS, op['rot'].to_f.degrees)
      add_mesh(group.entities, op['mesh'])
      merge_coplanar(group.entities) if op['merge']
      group.material = material(model, op['material']) if op['material']
      grain(group.entities, group.material, op['material']) if grain?(op['material'])
      group.set_attribute(DICT, 'type', 'part')
      group.set_attribute(DICT, 'category', op['category'].to_s)
      group.set_attribute(DICT, 'note', op['note'].to_s) if op['note']
      group.layer = tag(model, op['tag'], op['tag_folder']) if op['tag']
      part_extras(model, group, op)
    end

    def self.grain?(spec)
      t = spec && spec['texture']
      t && t['grain'] && t['available']
    end

    # Wood grain (texture V, vertical in the image) runs along the part's longest axis on every face; on faces square
    # to that axis (end grain) along the next one. One origin per part keeps the grain continuous round its edges.
    # Faces get the material directly (only way to set their UVs); the tile keeps its real-world size.
    def self.grain(entities, mat, spec)
      faces = entities.grep(Sketchup::Face)
      return if faces.empty?

      bb = Geom::BoundingBox.new
      faces.each { |f| bb.add(f.bounds) }
      axes = [X_AXIS, Y_AXIS, Z_AXIS].zip([bb.width, bb.height, bb.depth]).sort_by { |_, d| -d }.map(&:first)
      w, h = spec['texture']['tile_mm'].map(&:mm)
      entities.parent.set_attribute(DICT, 'grain', mat.name) # Apply Material repaints / clears these faces
      faces.each do |f|
        n = f.normal
        g = axes.find { |a| !a.parallel?(n) }
        d = g % n
        v = Geom::Vector3d.new(g.x - n.x * d, g.y - n.y * d, g.z - n.z * d)
        v.normalize!
        u = v * n
        o = bb.min.project_to_plane(f.plane)
        f.position_material(mat, [o, Geom::Point3d.new(0, 0, 0), o.offset(u, w), Geom::Point3d.new(1, 0, 0),
                                  o.offset(v, h), Geom::Point3d.new(0, 1, 0)], true)
      end
    end

    # Grid edges between coplanar faces are hidden (soft + smooth), so each wall side renders as one surface.
    # Erasing them instead would also delete their faces and break the solid.
    def self.merge_coplanar(entities)
      entities.grep(Sketchup::Edge).each do |e|
        next unless e.faces.size == 2

        a, b = e.faces
        next unless a.normal.samedirection?(b.normal) && a.plane.zip(b.plane).all? { |p, q| (p - q).abs < 1e-4 }

        e.soft = true
        e.smooth = true
      end
    end

    SMOOTH = Geom::PolygonMesh::AUTO_SOFTEN | Geom::PolygonMesh::SMOOTH_SOFT_EDGES

    def self.add_mesh(entities, m)
      pm = Geom::PolygonMesh.new(m['v'].size, m['f'].size)
      idx = m['v'].map { |v| pm.add_point(Geom::Point3d.new(v[0].mm, v[1].mm, v[2].mm)) }
      m['f'].each { |f| pm.add_polygon(*f.map { |i| idx[i] }) }
      entities.add_faces_from_mesh(pm, m['smooth'] ? SMOOTH : Geom::PolygonMesh::NO_SMOOTH_OR_HIDE)
      return unless m['smooth']

      # soften edges between gently-angled faces so curved upholstery renders as one smooth surface
      entities.grep(Sketchup::Edge).each do |e|
        next unless e.faces.size == 2 && e.faces[0].normal.angle_between(e.faces[1].normal) < 50.degrees

        e.soft = true
        e.smooth = true
      end
    end

    OPS = { 'box' => method(:box), 'paint' => method(:paint), 'furniture' => method(:furniture), 'solid' => method(:solid) }.freeze
  end
end
