# Architect AI Procedural Design Engine - parametric casework with real construction.
# A cabinet is built the way a joinery shop builds it: 18 mm board carcass (sides full height, top and bottom
# between them), a 6 mm back let into a 8 mm groove, a recessed plinth, adjustable shelves, drawer boxes (15 mm
# sides, 6 mm bottom) on full-extension runners behind 18 mm fronts, shutters on 35 mm cup hinges, bar handles.
# Every part is a named group carrying its manufacturing data (part, board, thickness, length x width, grain,
# edge banding), so the cut list is read from the model, not from the parameters. Doors swing and drawers slide
# on click (Dynamic Components: a custom attribute animated by onclick drives _rotz / _y formulas).
module ArchitectAI
  module Procedural
    module Casework
      module_function

      PART = 'ai_part'
      DC = 'dynamic_attributes'

      # A rectangular part (x0..x1, y0..y1, z0..z1 in mm) with its manufacturing record; `len` and `wid` are the
      # panel's face sizes, `t` its thickness; band: edges with 1 mm edge banding ('L1 L2 W1 W2' notation).
      def part(ents, name, box, board:, t:, len:, wid:, band: '', grain: 'L', material: nil)
        x0, y0, z0, x1, y1, z1 = box
        m = Shapes.extrude([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], z1 - z0).translate(0, 0, z0)
        g = m.to_group(ents, material: material, name: name, smooth: false)
        { 'part' => name, 'board' => board, 't' => t, 'len' => len.round(1), 'wid' => wid.round(1), 'band' => band, 'grain' => grain }
          .each { |k, v| g.set_attribute(PART, k, v) }
        g
      end

      def dc_hinge(inst, name, angle)
        [inst, inst.definition].each do |o|
          { '_name' => name, '_lengthunits' => 'CENTIMETERS', 'swing' => 0.0, '_swing_label' => 'swing', 'rotz' => 0.0,
            '_rotz_formula' => 'swing', 'onclick' => "ANIMATE(\"swing\",0,#{angle})", '_onclick_label' => 'onClick' }.each { |k, v| o.set_attribute(DC, k, v) }
        end
        inst
      end

      def dc_slide(inst, name, axis, dist_cm)
        start_cm = (inst.transformation.origin.send(axis).to_f * 2.54).round(3)
        [inst, inst.definition].each do |o|
          { '_name' => name, '_lengthunits' => 'CENTIMETERS', 'slide' => 0.0, '_slide_label' => 'slide',
            "_#{axis}_formula" => "#{start_cm}+slide", 'onclick' => "ANIMATE(\"slide\",0,#{dist_cm})", '_onclick_label' => 'onClick' }.each { |k, v| o.set_attribute(DC, k, v) }
        end
        inst
      end

      def dc_parent(g, name)
        inst = g.to_component
        inst.definition.name = name
        inst.name = name
        [inst, inst.definition].each { |o| o.set_attribute(DC, '_name', name); o.set_attribute(DC, '_lengthunits', 'CENTIMETERS') }
        inst
      end

      # group -> component whose origin is at `o` (mm, in the parent's coordinates): the hinge or slide reference
      def to_comp(g, name, o)
        inst = g.to_component
        inst.definition.name = name
        shift = Geom::Transformation.translation(ORIGIN - inst.transformation.inverse * Procedural.pt(o))
        inst.definition.entities.transform_entities(shift, inst.definition.entities.to_a)
        inst.transform!(shift.inverse)
        inst.name = name
        inst
      end

      # A bar handle (brass), length l, on a door face at x, y_face, z (vertical) or along x (horizontal)
      def handle(ents, x, y, z, l, vertical:, material: nil)
        g = ents.add_group
        g.name = 'Bar handle'
        path = vertical ? [[x, y - 35, z - l / 2.0], [x, y - 35, z + l / 2.0]] : [[x - l / 2.0, y - 35, z], [x + l / 2.0, y - 35, z]]
        Shapes.sweep(Shapes.circle(6, 12), path).to_group(g.entities, material: material, name: 'Bar')
        [-1, 1].each do |s|
          px, pz = vertical ? [x, z + s * (l / 2.0 - 20)] : [x + s * (l / 2.0 - 20), z]
          Shapes.sweep(Shapes.circle(5, 10), [[px, y, pz], [px, y - 35, pz]]).to_group(g.entities, material: material, name: 'Stand-off')
        end
        g
      end

      # A cup hinge (35 mm cup, arm, plate) at the hinge edge of a shutter: hardware, not geometry decoration.
      # The arm runs from the cup toward the carcass side the shutter hangs on (dir -1: hinge on the left edge).
      def hinge(ents, x, y, z, dir: -1, material: nil)
        g = ents.add_group
        g.name = 'Cup hinge 35 mm'
        Shapes.revolve([[0, 0], [17.5, 0], [17.5, 12], [0, 12]], segments: 16).translate(x, y, z).to_group(g.entities, material: material, name: 'Cup')
        arm = dir.negative? ? [[-20, -8], [0, -8], [0, 8], [-20, 8]] : [[0, -8], [20, -8], [20, 8], [0, 8]]
        Shapes.extrude(arm, 10).translate(x, y + 12, z - 5).to_group(g.entities, material: material, name: 'Arm', smooth: false)
        g
      end

      # Build a cabinet at origin (x0, y0) [front-left-bottom, front face at y0, back at y0 + d].
      #   bays:   [{w:, shelves:, drawers: [h, ...] (from the bottom), doors: 0|1|2, style: :flat|:fluted|:glass, hinge: :left|:right}]
      def cabinet(entities, x0, y0, w, h, d, bays:, plinth: 100, t: 18, back_t: 6, gap: 2, materials: {}, name: 'Cabinet')
        mc = materials[:carcass]
        mf = materials[:front] || mc
        mh = materials[:hardware]
        outer = entities.add_group
        outer.name = name
        e = outer.entities
        z0 = plinth
        hb = h - plinth
        part(e, 'Side L', [x0, y0, z0, x0 + t, y0 + d, h], board: 'MR plywood', t: t, len: hb, wid: d, band: 'L1', material: mc)
        part(e, 'Side R', [x0 + w - t, y0, z0, x0 + w, y0 + d, h], board: 'MR plywood', t: t, len: hb, wid: d, band: 'L1', material: mc)
        part(e, 'Bottom', [x0 + t, y0, z0, x0 + w - t, y0 + d, z0 + t], board: 'MR plywood', t: t, len: w - 2 * t, wid: d, band: 'L1', material: mc)
        part(e, 'Top', [x0 + t, y0, h - t, x0 + w - t, y0 + d, h], board: 'MR plywood', t: t, len: w - 2 * t, wid: d, band: 'L1', material: mc)
        # back in an 8 mm groove 12 mm from the rear edge: its size includes the two 8 mm tongues each way
        part(e, 'Back', [x0 + t - 8, y0 + d - 12 - back_t, z0 + t - 8, x0 + w - t + 8, y0 + d - 12, h - t + 8],
             board: 'HDHMR', t: back_t, len: hb - 2 * t + 16, wid: w - 2 * t + 16, band: '', grain: '-', material: mc) # HDHMR has no grain: it may turn to nest
        if plinth.positive? # wall units hang with no plinth
          part(e, 'Plinth (recessed 50)', [x0 + t, y0 + 50, 0, x0 + w - t, y0 + 50 + t, plinth], board: 'MR plywood', t: t, len: w - 2 * t, wid: plinth, band: 'L1', material: materials[:plinth] || mc)
        end
        # bays separated by full-depth partitions
        bx = x0 + t
        inner_w = w - 2 * t - t * (bays.size - 1)
        total = bays.sum { |b| b[:w] || 0 }
        bays.each_with_index do |bay, bi|
          bw = bay[:w] ? bay[:w] * inner_w / total.to_f : inner_w / bays.size.to_f
          if bi.positive?
            part(e, "Partition #{bi}", [bx - t, y0, z0 + t, bx, y0 + d - 12 - back_t, h - t], board: 'MR plywood', t: t, len: hb - 2 * t, wid: d - 12 - back_t, band: 'L1', material: mc)
          end
          ov = [bi.zero? ? t : t / 2.0, bi == bays.size - 1 ? t : t / 2.0] # full overlay on sides, half on partitions
          build_bay(e, bay, bx, y0, z0 + t, bw, h - t - (z0 + t), d - 12 - back_t, t, gap, mc, mf, mh, "#{name} bay #{bi + 1}", ov)
          bx += bw + t
        end
        dc_parent(outer, name)
      end

      def build_bay(e, bay, x0, y0, z0, w, h, d, t, gap, mc, mf, mh, label, ov = [t, t])
        zcur = z0
        (bay[:drawers] || []).each_with_index do |dh, i|
          drawer(e, x0, y0, zcur, w, dh, d, t, gap, mc, mf, mh, "#{label} drawer #{i + 1}", ov, drop: i.zero? ? t : 0)
          zcur += dh
        end
        # shelves evenly over the rest (adjustable: 5 mm pins, 2 mm setback)
        rest = z0 + h - zcur
        n = bay[:shelves] || 0
        n.times do |k|
          z = zcur + rest * (k + 1) / (n + 1.0)
          part(e, "#{label} shelf #{k + 1}", [x0 + 1, y0 + 20, z, x0 + w - 1, y0 + d - 2, z + t], board: 'MR plywood', t: t, len: w - 2, wid: d - 22, band: 'L1', material: mc)
        end
        rod = bay[:rail]
        if rod
          Shapes.sweep(Shapes.circle(12.5, 16), [[x0 + 5, y0 + d / 2.0, z0 + h - rod], [x0 + w - 5, y0 + d / 2.0, z0 + h - rod]]).to_group(e, material: mh, name: "#{label} hanging rail")
        end
        doors = bay[:doors] || 0
        return if doors.zero?
        dz0 = (bay[:drawers] || []).empty? ? zcur - t : zcur # the lowest front overlays the bottom board
        dh = z0 + h + t - dz0 # shutters overlay the top board
        dw = (w + ov[0] + ov[1]) / doors.to_f
        doors.times do |k|
          sx0 = x0 - ov[0] + k * dw + gap / 2.0
          sx1 = sx0 + dw - gap
          hinge_left = doors == 1 ? bay[:hinge] != :right : k.zero? # a single door hangs left unless hinge: :right
          shutter(e, sx0, y0, dz0 + gap / 2.0, sx1, dz0 + dh - gap / 2.0, t, hinge_left, bay[:style] || :flat, mf, mh, "#{label} shutter #{k + 1}")
        end
      end

      def shutter(e, x0, y0, z0, x1, z1, t, hinge_left, style, mf, mh, name)
        g = e.add_group
        ge = g.entities
        w, h = x1 - x0, z1 - z0
        case style
        when :glass
          part(ge, "#{name} stile L", [x0, y0 - t, z0, x0 + 40, y0, z1], board: 'Aluminium profile', t: t, len: h, wid: 40, material: mh)
          part(ge, "#{name} stile R", [x1 - 40, y0 - t, z0, x1, y0, z1], board: 'Aluminium profile', t: t, len: h, wid: 40, material: mh)
          part(ge, "#{name} rail B", [x0 + 40, y0 - t, z0, x1 - 40, y0, z0 + 40], board: 'Aluminium profile', t: t, len: w - 80, wid: 40, material: mh)
          part(ge, "#{name} rail T", [x0 + 40, y0 - t, z1 - 40, x1 - 40, y0, z1], board: 'Aluminium profile', t: t, len: w - 80, wid: 40, material: mh)
          gl = part(ge, "#{name} fluted glass", [x0 + 40, y0 - t / 2.0 - 2, z0 + 40, x1 - 40, y0 - t / 2.0 + 2, z1 - 40], board: 'Fluted glass 4 mm', t: 4, len: h - 80, wid: w - 80)
          gl.material = (Sketchup.active_model.materials['PE fluted glass'] || Sketchup.active_model.materials.add('PE fluted glass')).tap { |m| m.color = Sketchup::Color.new(170, 150, 120); m.alpha = 0.45 }
        when :fluted
          part(ge, name, [x0, y0 - t, z0, x1, y0 - 4, z1], board: 'MR plywood + veneer', t: t, len: h, wid: w, band: 'L1 L2 W1 W2', material: mf)
          n = (w / 28).floor
          n.times do |i|
            fx = x0 + (w - n * 28) / 2.0 + i * 28 + 14
            Shapes.sweep(Shapes.circle(9, 10).map { |a, b| [a, b * 0.45] }, [[fx, y0 - t - 0.5, z0 + 6], [fx, y0 - t - 0.5, z1 - 6]], up: [0, -1, 0])
                  .to_group(ge, material: mf, name: 'Reed')
          end
        else
          part(ge, name, [x0, y0 - t, z0, x1, y0, z1], board: 'MR plywood + laminate', t: t, len: h, wid: w, band: 'L1 L2 W1 W2', material: mf)
        end
        hx = hinge_left ? x0 + 22 : x1 - 22
        # W1: how many hinges, one rule for both engines (standards india.json casework.hinge_rule), spread from 100 mm below the top to 100 mm above the bottom
        n_h = [Manufacturing.hinge_count(h), 2].max
        (0...n_h).map { |i| z0 + 100 + i * (h - 200) / (n_h - 1.0) }.each { |hz| hinge(ge, hx, y0, hz, dir: hinge_left ? -1 : 1, material: mh) }
        handle(ge, hinge_left ? x1 - 40 : x0 + 40, y0 - t, (z0 + z1) / 2.0, [h * 0.35, 600].min, vertical: true, material: mh)
        comp = to_comp(g, name, [hinge_left ? x0 : x1, y0 - t, z0])
        dc_hinge(comp, name, hinge_left ? -100 : 100)
      end

      # drop: how far the front reaches below the box (the lowest front overlays the carcass bottom board)
      def drawer(e, x0, y0, z0, w, h, d, t, gap, mc, mf, mh, name, ov = [t, t], drop: 0)
        g = e.add_group
        ge = g.entities
        side = 15
        run = 13 # runner clearance each side
        bx0, bx1 = x0 + run, x0 + w - run
        bz0, bz1 = z0 + 20, z0 + h - 40
        by0, by1 = y0 + 2, y0 + [d - 10, 550].min
        part(ge, "#{name} side L", [bx0, by0, bz0, bx0 + side, by1, bz1], board: 'Birch plywood', t: side, len: by1 - by0, wid: bz1 - bz0, band: 'L1', material: mc)
        part(ge, "#{name} side R", [bx1 - side, by0, bz0, bx1, by1, bz1], board: 'Birch plywood', t: side, len: by1 - by0, wid: bz1 - bz0, band: 'L1', material: mc)
        part(ge, "#{name} back", [bx0 + side, by1 - side, bz0, bx1 - side, by1, bz1 - 10], board: 'Birch plywood', t: side, len: bx1 - bx0 - 2 * side, wid: bz1 - bz0 - 10, band: 'L1', material: mc)
        part(ge, "#{name} box front", [bx0 + side, by0, bz0, bx1 - side, by0 + side, bz1], board: 'Birch plywood', t: side, len: bx1 - bx0 - 2 * side, wid: bz1 - bz0, band: 'L1', material: mc)
        part(ge, "#{name} bottom", [bx0 + side, by0 + side, bz0, bx1 - side, by1 - side, bz0 + 6], board: 'HDHMR', t: 6, len: bx1 - bx0 - 2 * side, wid: by1 - by0 - 2 * side, material: mc)
        part(ge, "#{name} front", [x0 - ov[0] + gap / 2.0, y0 - t, z0 - drop + gap / 2.0, x0 + w + ov[1] - gap / 2.0, y0, z0 + h - gap / 2.0], board: 'MR plywood + laminate',
             t: t, len: w + ov[0] + ov[1] - gap, wid: h + drop - gap, band: 'L1 L2 W1 W2', material: mf)
        [bx0 - run, bx1].each { |rx| part(ge, "#{name} runner", [rx, by0, bz0 + 10, rx + run, by1, bz0 + 55], board: 'Full-extension runner 45 kg', t: run, len: by1 - by0, wid: 45, material: mh) }
        handle(ge, x0 + w / 2.0, y0 - t, z0 + h / 2.0, [w * 0.4, 400].min, vertical: false, material: mh)
        comp = to_comp(g, name, [x0, y0 - t, z0])
        dc_slide(comp, name, 'y', -((by1 - by0) * 0.85 / 10.0).round(1))
      end

      # Cut list read back from the model: every part group under `root`, with its manufacturing record.
      # Every part of a cabinet with its world transformation: [[group, transformation]] (tr: the root's own).
      def parts(root, tr)
        root.definition.entities.flat_map do |x|
          next [] unless x.is_a?(Sketchup::Group) || x.is_a?(Sketchup::ComponentInstance)
          t = tr * x.transformation
          x.get_attribute(PART, 'part') ? [[x, t]] : parts(x, t)
        end
      end

      def cut_list(root)
        rows = []
        walk = lambda do |ents|
          ents.each do |x|
            next unless x.is_a?(Sketchup::Group) || x.is_a?(Sketchup::ComponentInstance)
            if x.get_attribute(PART, 'part')
              rows << %w[part board t len wid band grain].to_h { |k| [k, x.get_attribute(PART, k)] }
            end
            walk.call(x.definition.entities)
          end
        end
        walk.call(root.definition.entities)
        rows
      end

      # Exploded axonometric: a copy of the cabinet with every part pushed out from the cabinet's centre by `factor`
      def explode(entities, cabinet, factor: 0.6, offset: [0, 0, 0])
        cp = entities.add_instance(cabinet.definition, Geom::Transformation.translation(Procedural.pt(offset)) * cabinet.transformation)
        cp.make_unique
        c = cp.definition.bounds.center
        cp.definition.entities.to_a.each do |x|
          next unless x.respond_to?(:bounds)
          v = x.bounds.center - c
          x.transform!(Geom::Transformation.translation(Geom::Vector3d.new(v.x * factor, v.y * factor, v.z * factor)))
        end
        cp.name = "#{cabinet.name} (exploded)"
        cp
      end
    end
  end
end
