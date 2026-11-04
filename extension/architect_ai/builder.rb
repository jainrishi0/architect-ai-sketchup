module ArchitectAI
  DICT = 'architect_ai'.freeze

  # Applies engine operations (millimetres) to the model as ONE undoable step.
  # Any error rolls the whole step back, so a failed build never leaves partial geometry.
  module Builder
    # into:    existing group to build inside (coordinates are then local to it)
    # at:      Point3d to place the new group at
    # replace: name prefix of earlier sibling groups (inside `into`) to remove in the same step
    def self.apply(model, operations, name:, into: nil, at: nil, attributes: {}, replace: nil)
      model.start_operation("ARCHITECT AI: #{name}", true)
      parent = into ? into.entities : model.active_entities
      if replace
        parent.grep(Sketchup::Group).select { |g| g.name.start_with?(replace) }.each(&:erase!)
      end
      root = parent.add_group
      root.name = name
      root.transform!(Geom::Transformation.translation(at)) if at
      attributes.each { |k, v| root.set_attribute(DICT, k.to_s, v) }
      operations.each do |op|
        handler = OPS[op['op']] or raise ArgumentError, "unknown operation: #{op['op'].inspect}"
        handler.call(model, root, into, op)
      end
      model.commit_operation
      root
    rescue StandardError
      model.abort_operation
      raise
    end

    def self.material(model, spec)
      return nil unless spec

      mat = model.materials[spec['name']] || model.materials.add(spec['name'])
      mat.color = Sketchup::Color.new(*spec['color'])
      mat.alpha = spec['alpha'] if spec['alpha']
      mat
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
    end

    # Paints a named part of the target group (e.g. a room's "Floor").
    def self.paint(model, _root, into, op)
      raise ArgumentError, 'paint needs a target group' unless into

      part = into.entities.grep(Sketchup::Group).find { |g| g.name == op['target'] }
      part.material = material(model, op['material']) if part
    end

    OPS = { 'box' => method(:box), 'paint' => method(:paint) }.freeze
  end
end
