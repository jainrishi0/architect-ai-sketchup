require 'json'

module ArchitectAI
  # Q6: moving parts. The engine stores each moving part's kinematics on its instance (attribute "motion"):
  #   hinge: axis [[x, y, z], [x, y, z]] in mm in the parent's frame, limits min / max in degrees;
  #   slide: dir [x, y, z] (unit), limits in mm; coupled: follows its moving parent by that ratio (a bi-fold's 2nd leaf).
  # Open / close / set change only the instance transformation (rigid), in one undoable step. The closed placement is
  # kept on the instance, so the part always returns exactly to where it was built.
  module Motion
    def self.spec(inst)
      s = inst.get_attribute(DICT, 'motion')
      s && JSON.parse(s)
    rescue JSON::ParserError
      nil
    end

    def self.closed(inst)
      t = inst.get_attribute(DICT, 'motion_closed')
      t ? Geom::Transformation.new(t) : inst.transformation
    end

    def self.value(inst) = inst.get_attribute(DICT, 'motion_value').to_f

    def self.kids(inst) = inst.definition.entities.select { |e| e.is_a?(Sketchup::ComponentInstance) || e.is_a?(Sketchup::Group) }

    # Moving parts at or under these entities (a selected door finds its leaf; a selected leaf is itself).
    # unique: make every container on the way unique first, so moving a copied door never moves its twin
    # (only inside an operation: it changes the model).
    def self.movers(entities, out = [], unique: false)
      entities.each do |e|
        next unless e.is_a?(Sketchup::ComponentInstance) || e.is_a?(Sketchup::Group)

        m = spec(e)
        if m && !m['coupled']
          out << e
        else
          e.make_unique if unique && e.definition.count_instances > 1
          movers(kids(e), out, unique: unique)
        end
      end
      out
    end

    # Places a moving part at `v` (degrees or mm, clamped to its limits); coupled children follow.
    def self.place(inst, v)
      m = spec(inst) or return
      lo, hi = [m['min'].to_f, m['max'].to_f].minmax
      v = v.clamp(lo, hi)
      inst.set_attribute(DICT, 'motion_closed', closed(inst).to_a) unless inst.get_attribute(DICT, 'motion_closed')
      # a coupled child moves inside this part's definition: never inside one a copy shares
      inst.make_unique if inst.definition.count_instances > 1 && kids(inst).any? { |c| spec(c)&.dig('coupled') }
      move = if m['type'] == 'hinge'
               a, b = m['axis'].map { |p| Geom::Point3d.new(*p.map(&:mm)) }
               Geom::Transformation.rotation(a, b - a, v.degrees)
             else
               Geom::Transformation.translation(Geom::Vector3d.new(*m['dir'].map { |c| (c * v).mm }))
             end
      inst.transformation = move * closed(inst)
      inst.set_attribute(DICT, 'motion_value', v)
      kids(inst).each do |c|
        cm = spec(c)
        place(c, v * cm['coupled'].to_f) if cm && cm['coupled']
      end
      v
    end

    # fraction 0 = closed, 1 = fully open, for every moving part under `entities`, as ONE undo step.
    def self.set(model, entities, fraction)
      return 0 if movers(entities).empty?

      Builder.operation(model, fraction.zero? ? 'Close' : 'Open') do
        list = movers(entities, unique: true)
        list.each { |i| place(i, spec(i)['max'].to_f * fraction) }
        list.size
      end
    end
  end

  unless file_loaded?(__FILE__)
    UI.add_context_menu_handler do |menu|
      sel = Sketchup.active_model&.selection
      next unless sel && !Motion.movers(sel.to_a).empty?

      menu.add_separator
      menu.add_item('ARCHITECT AI: Open') { Motion.set(Sketchup.active_model, Sketchup.active_model.selection.to_a, 1.0) }
      menu.add_item('ARCHITECT AI: Half open') { Motion.set(Sketchup.active_model, Sketchup.active_model.selection.to_a, 0.5) }
      menu.add_item('ARCHITECT AI: Close') { Motion.set(Sketchup.active_model, Sketchup.active_model.selection.to_a, 0.0) }
    end
    file_loaded(__FILE__)
  end
end
