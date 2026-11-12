# Architect AI Procedural Design Engine - architectural and joinery patterns built from the generators.
# Every function takes real dimensions in mm, builds into `entities` and returns the group it made.
module ArchitectAI
  module Procedural
    module Patterns
      module_function

      # Moulding profiles [[x (projection from the wall), z], ...] in mm, closed back to the wall.
      PROFILES = {
        'cornice_cove' => [[0, 0], [12, 0], [12, 8], [20, 14], [32, 30], [44, 52], [52, 76], [58, 96], [0, 96]],
        'cornice_classic' => [[0, 0], [8, 0], [8, 10], [18, 14], [22, 26], [34, 34], [44, 52], [50, 60], [62, 66], [62, 80], [0, 80]],
        'skirting_ogee' => [[0, 0], [18, 0], [18, 70], [14, 80], [10, 88], [8, 100], [0, 100]],
        'dado_rail' => [[0, 0], [10, 0], [16, 8], [16, 22], [10, 30], [0, 30]]
      }.freeze

      # A moulding swept along a run of wall (path in mm, z of the run), profile from PROFILES or [[x, z]...].
      # Profiles are swept with their x pointing away from the wall: give the path with the room on its left.
      # closed: the path is a loop round the room (last point not repeated), mitred at every corner, no end cuts.
      def moulding(entities, path, profile, material: nil, name: 'Moulding', closed: false)
        prof = profile.is_a?(String) ? PROFILES.fetch(profile) : profile
        loop = prof.map { |x, z| [-x, z] } # left of the path = into the room
        m = Shapes.sweep(loop, path, up: [0, 0, 1], closed: closed)
        m.to_group(entities, material: material, name: name, smooth: false)
      end

      # A fluted (reeded) panel w x h mm, flutes `pitch` mm apart, `depth` mm deep, on a backing board `t` thick;
      # its face is the plane y = 0, flutes standing out toward -y.
      def fluted_panel(entities, w, h, pitch: 30, depth: 8, t: 18, material: nil)
        n = (w / pitch).floor
        r = pitch / 2.0
        prof = [[0, t]]
        n.times do |i|
          (0..8).each { |k| a = Math::PI * k / 8; prof << [i * pitch + r - r * Math.cos(a), -depth * Math.sin(a)] }
        end
        prof << [n * pitch, t]
        # the 2D profile lies in XY (x across, y depth) and is extruded up z to the panel height
        Shapes.extrude(prof, h).to_group(entities, material: material, name: "Fluted panel #{w.round} x #{h.round}", smooth: true)
      end

      # Channel-tufted upholstery: `n` vertical soft channels across w x h, each a squared superellipsoid
      # (Blender equivalent: cloth / subdivided channels). Base at z = z0, face toward -y.
      def channel_tufted(entities, w, h, n, depth: 90, z0: 0, material: nil)
        g = entities.add_group
        g.name = "Channel tufted panel #{w.round} x #{h.round}"
        cw = w / n.to_f
        n.times do |i|
          s = Shapes.superellipsoid(cw / 2 + 1, depth / 2.0, h / 2.0, e1: 0.12, e2: 0.5, nu: 12, nv: 20)
          s.translate(cw * (i + 0.5), -depth / 2.0, z0 + h / 2.0).to_group(g.entities, material: material, name: "Channel #{i + 1}")
        end
        g
      end

      # Herringbone floor inside an x0..x1, y0..y1 rectangle: planks len x wid mm at 45 degrees, each a thin slab
      # (thickness t), two tones alternating. trim: planks crossing the room edge are cut to it (pieces under
      # 100 mm2 dropped) so the floor is covered wall to wall; trim: false keeps whole planks whose centre is inside.
      # Tiling (in a frame turned 45 degrees, planks axis-aligned): along a chain, plank H_k spans u in
      # [k w, k w + L], v in [k w, (k + 1) w] and V_k spans u in [k w, (k + 1) w], v in [(k + 1) w, (k + 1) w + L];
      # chains repeat by (L, -L). Each pair covers 2 L w, so the lattice (w, w), (L, -L) tiles the floor exactly.
      def herringbone(entities, x0, y0, x1, y1, len: 600, wid: 100, t: 12, materials: [nil, nil], trim: true)
        g = entities.add_group
        g.name = 'Herringbone floor'
        s2 = Math.sqrt(2)
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        to_xy = ->(u, v) { [cx + (u - v) / s2, cy + (u + v) / s2] }
        reach = Math.hypot(x1 - x0, y1 - y0) + len
        kmax = (reach / wid).ceil + 2
        smax = (reach / len).ceil + 2
        (-smax..smax).each do |s|
          (-kmax..kmax).each do |k|
            ou, ov = s * len, -s * len
            [[[k * wid, k * wid], [k * wid + len, (k + 1) * wid]], [[k * wid, (k + 1) * wid], [(k + 1) * wid, (k + 1) * wid + len]]].each_with_index do |((u0, v0), (u1, v1)), side|
              corners = [[u0, v0], [u1, v0], [u1, v1], [u0, v1]].map { |u, v| to_xy.call(u + ou, v + ov) }
              whole = corners.all? { |px, py| px.between?(x0, x1) && py.between?(y0, y1) }
              if trim
                piece = whole ? corners : Drawings.clip(corners, [x0, y0, x1 - x0, y1 - y0])
                next if piece.size < 3 || Shapes.area2(piece).abs < 100
              else
                mx = corners.sum { |p| p[0] } / 4
                my = corners.sum { |p| p[1] } / 4
                next unless mx.between?(x0, x1) && my.between?(y0, y1)
                piece = corners
              end
              Shapes.extrude(piece, t).to_group(g.entities, material: materials[side], name: whole ? 'Plank' : 'Plank (cut)', smooth: false)
            end
          end
        end
        g
      end

      # Vertical slatted screen: slats sw x sd mm, `gap` mm apart, height h, spanning width w.
      def slat_screen(entities, w, h, sw: 40, sd: 60, gap: 30, material: nil)
        g = entities.add_group
        g.name = "Slat screen #{w.round} x #{h.round}"
        slat = Shapes.rounded_box(sw, sd, h, r_plan: 3, r_top: 3, seg: 2)
        defn = g.entities.add_group
        slat.to_group(defn.entities, material: material, name: 'Slat')
        comp = defn.to_component
        n = ((w + gap) / (sw + gap)).floor
        comp.transform!(Geom::Transformation.translation(Procedural.pt([sw / 2.0, sd / 2.0, 0])))
        Modify.array_linear(g.entities, comp.definition, n - 1, [sw + gap, 0, 0], origin: [sw / 2.0 + sw + gap, sd / 2.0, 0])
        g
      end

      # Coffered ceiling: a grid of beams (bw wide, bd deep) over w x d at z = ceiling height, nx x ny coffers.
      def coffered_ceiling(entities, w, d, z, nx, ny, bw: 150, bd: 120, material: nil)
        g = entities.add_group
        g.name = "Coffered ceiling #{nx} x #{ny}"
        (0..nx).each do |i|
          x = w * i / nx.to_f
          Shapes.extrude([[x - bw / 2, 0], [x + bw / 2, 0], [x + bw / 2, d], [x - bw / 2, d]], bd).translate(0, 0, z - bd)
                .to_group(g.entities, material: material, name: 'Beam X', smooth: false)
        end
        (0..ny).each do |j|
          y = d * j / ny.to_f
          Shapes.extrude([[0, y - bw / 2], [w, y - bw / 2], [w, y + bw / 2], [0, y + bw / 2]], bd).translate(0, 0, z - bd)
                .to_group(g.entities, material: material, name: 'Beam Y', smooth: false)
        end
        g
      end
    end
  end
end
