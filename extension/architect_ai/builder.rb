module ArchitectAI
  # Applies engine operations (millimetres) to the model as one undoable step.
  module Builder
    def self.apply(model, operations)
      model.start_operation('ARCHITECT AI: Build', true)
      root = model.active_entities.add_group
      root.name = 'ARCHITECT AI'
      operations.each do |op|
        handler = OPS[op['op']] or raise ArgumentError, "unknown operation: #{op['op'].inspect}"
        handler.call(root.entities, op)
      end
      model.commit_operation
      root
    rescue StandardError
      model.abort_operation
      raise
    end

    def self.box(entities, op)
      x, y, z = op['origin'].map(&:mm)
      w, d, h = op['size'].map(&:mm)
      group = entities.add_group
      group.name = op['name'].to_s
      face = group.entities.add_face([x, y, z], [x + w, y, z], [x + w, y + d, z], [x, y + d, z])
      face.reverse! if face.normal.z < 0
      face.pushpull(h)
      group
    end

    OPS = { 'box' => method(:box) }.freeze
  end
end
