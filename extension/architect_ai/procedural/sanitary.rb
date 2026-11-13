# Architect AI Procedural Design Engine - bathroom fittings and the bed (P5; benchmark G).
# Each piece except the shower is built at the origin with its back on y = 0, centred on x = 0, facing -y, so a caller
# can turn it to face any way and set its back on a wall. WC: a close-coupled cistern and a vitreous pan, pedestal and
# seat from superellipsoids and rounded boxes. Vanity: a casework base, a stone top with the basin cut out, an
# undermount basin (the kitchen's solidified bowl), a tap and a mirror. Shower (built in place): a stone tray, a fixed
# 10 mm glass screen on its open sides, a riser, an arm and a head, a drain. Bed: plinth, upholstered base,
# channel-tufted headboard, mattress, pillows and a throw.
module ArchitectAI
  module Procedural
    module Sanitary
      module_function

      # Close-coupled WC: cistern 380 x 180 from 400 to 780 on the wall, pan 320 wide with its rim at 400, seat to 430;
      # 650 from the wall to the seat front.
      def wc(ents, materials: {})
        g = ents.add_group
        g.name = 'WC'
        e = g.entities
        mv, ms = materials[:ceramic], materials[:seat] || materials[:ceramic]
        Shapes.rounded_box(380, 180, 380, r_plan: 30, r_top: 20).translate(0, -90, 400).to_group(e, material: mv, name: 'Cistern')
        Shapes.superellipsoid(160, 200, 200, e1: 0.6, e2: 0.7).translate(0, -420, 200).to_group(e, material: mv, name: 'Pan')
        Shapes.rounded_box(300, 260, 200, r_plan: 60, r_top: 10).translate(0, -280, 0).to_group(e, material: mv, name: 'Pedestal')
        Shapes.superellipsoid(180, 230, 15, e1: 0.4, e2: 0.6).translate(0, -420, 415).to_group(e, material: ms, name: 'Seat')
        g
      end

      # Vanity w wide: a 450-deep casework base to 820, a 20 mm stone top (470 deep, 10 proud each end) with the basin
      # cut-out, an undermount basin, a tap, and a mirror w x 900 from 1100 on the wall.
      def vanity(ents, w: 600, materials: {})
        g = ents.add_group
        g.name = "Vanity #{w.round}"
        e = g.entities
        Casework.cabinet(e, -w / 2.0, -450, w, 820, 450, bays: [{ doors: w > 500 ? 2 : 1 }],
                                                             materials: { carcass: materials[:carcass], front: materials[:front], hardware: materials[:metal] }, name: 'Vanity base')
        Kitchen.worktop(e, [[-w / 2.0 - 10, -470], [w / 2.0 + 10, -470], [w / 2.0 + 10, 0], [-w / 2.0 - 10, 0]], 840, 20,
                        [['Basin cut-out 380 x 280', Kitchen.rrect(0, -240, 380, 280, 30)]], material: materials[:stone])
        Kitchen.sink_bowl(e, 0, -240, 820, 400, 300, depth: 150, r: 40, rb: 30, material: materials[:ceramic]).name = 'Basin (undermount)'
        Kitchen.tap(e, 0, -40, 840, [0, -1], reach: 150, rise: 200, material: materials[:metal])
        Kitchen.blk(-w / 2.0, -6, 1100, w / 2.0, 0, 2000).to_group(e, material: materials[:mirror], name: 'Mirror')
        g
      end

      # Front-loading washing machine 600 x 600 x 850: a rounded body, a round glass door 340 across at 420, a control
      # strip. Back on y = 0, facing -y.
      def washer(ents, materials: {})
        g = ents.add_group
        g.name = 'Washing machine'
        e = g.entities
        Shapes.rounded_box(600, 600, 850, r_plan: 25, r_top: 20).translate(0, -300, 0).to_group(e, material: materials[:body], name: 'Washer body')
        Shapes.extrude(Shapes.circle(170, 32), 25).transform! { |x, y, z| [x, -595 - z, 420 + y] }.to_group(e, material: materials[:glass], name: 'Washer door')
        Kitchen.blk(-280, -604, 770, 280, -598, 830).to_group(e, material: materials[:metal], name: 'Washer controls', smooth: false)
        g
      end

      # Shower on a plan rectangle (world, mm) on the floor at z: a 40 mm stone tray, a fixed 10 mm glass screen inside
      # each open edge (:s, :n, :e, :w), a riser 40 off the `wall` side, an arm 300 into the shower and a 220 head, a
      # drain. Returns [group, facts].
      def shower(ents, x0, y0, x1, y1, z, open: [:s], wall: :n, materials: {})
        g = ents.add_group
        g.name = 'Shower'
        e = g.entities
        Kitchen.blk(x0, y0, z, x1, y1, z + 40).to_group(e, material: materials[:stone], name: 'Shower tray', smooth: false)
        Shapes.extrude(Shapes.circle(45, 24), 3).translate((x0 + x1) / 2.0, (y0 + y1) / 2.0, z + 40).to_group(e, material: materials[:metal], name: 'Drain')
        open.each do |side|
          a, b, c, d = { s: [x0, y0, x1, y0 + 10], n: [x0, y1 - 10, x1, y1], w: [x0, y0, x0 + 10, y1], e: [x1 - 10, y0, x1, y1] }.fetch(side)
          Kitchen.blk(a, b, z + 40, c, d, z + 2000).to_group(e, material: materials[:glass], name: 'Shower screen 10', smooth: false)
        end
        hx, hy = { n: [(x0 + x1) / 2.0, y1 - 40], s: [(x0 + x1) / 2.0, y0 + 40], e: [x1 - 40, (y0 + y1) / 2.0], w: [x0 + 40, (y0 + y1) / 2.0] }.fetch(wall)
        dx, dy = { n: [0, -1], s: [0, 1], e: [-1, 0], w: [1, 0] }.fetch(wall) # from the wall into the shower
        Shapes.sweep(Shapes.circle(10, 12), [[hx, hy, z + 900], [hx, hy, z + 2100]], up: [1, 0, 0]).to_group(e, material: materials[:metal], name: 'Shower riser')
        Shapes.sweep(Shapes.circle(10, 12), [[hx, hy, z + 2100], [hx + dx * 300, hy + dy * 300, z + 2100]]).to_group(e, material: materials[:metal], name: 'Shower arm')
        Shapes.extrude(Shapes.circle(110, 32), 10).translate(hx + dx * 300, hy + dy * 300, z + 2075).to_group(e, material: materials[:metal], name: 'Shower head')
        [g, { 'size_mm' => [x1 - x0, y1 - y0], 'open' => open }]
      end

      # Bed for a w x l mattress, head on y = 0, foot toward -y: recessed plinth to 100, upholstered base to 350, mattress
      # to 550, a channel-tufted headboard to 1100, two pillows, a throw. Returns [group, facts].
      # headboard: false - a low platform bed instead, as measured from the owner's photo: an upholstered platform 292
      # wider each side and 80 longer, to 250; the mattress to 430 (below a bench's seat and a C table's top); two soft
      # square pillows a side leaning on the wall; a duvet over the mattress and down its sides to the platform, its
      # top turned back below the pillows (materials :pillow, and :throw for the turned-back band).
      # How far a cloth's surface is creased at (x, y) mm, 0 to about 1: a few ridges, each at its own angle and spacing,
      # sharp along its crest and fading in and out along its length, so no two creases repeat (seed: another cloth).
      # sharp: how narrow a crest is (3 a pressed crease, 1.5 the soft fold of a filled pillow).
      def fold(x, y, seed = 0.0, sharp = 3)
        [[0.9, 150.0, 1.3], [2.1, 95.0, 0.4], [-0.6, 210.0, 2.2], [1.5, 62.0, 3.1], [-1.9, 130.0, 0.9]].each_with_index.sum do |(ang, wave, ph), i|
          c, s = Math.cos(ang + seed), Math.sin(ang + seed)
          u, v = x * c + y * s, y * c - x * s
          crest = 1 - Math.sin(u / wave * Math::PI + ph + seed * (i + 1)).abs
          crest**sharp * (0.5 + 0.5 * Math.sin(v / (wave * 1.7) + 2 * ph)) / Math.sqrt(i + 1.0)
        end
      end

      def bed(ents, w: 1800, l: 2000, materials: {}, headboard: true)
        g = ents.add_group
        g.name = "Bed #{w.round} x #{l.round}"
        e = g.entities
        mf, mw, ml = materials[:fabric], materials[:wood], materials[:linen] || materials[:fabric]
        unless headboard
          bw, bl = w + 584, l + 80
          Kitchen.blk(-bw / 2.0 + 20, -bl + 20, 0, bw / 2.0 - 20, -20, 30).to_group(e, material: mw, name: 'Bed plinth', smooth: false) # a shadow gap
          Shapes.rounded_box(bw, bl, 220, r_plan: 60, r_top: 40).translate(0, -bl / 2.0, 30).to_group(e, material: mf, name: 'Bed base')
          Shapes.superellipsoid(w / 2.0 - 10, l / 2.0 - 30, 90, e1: 0.12, e2: 0.12).translate(0, -l / 2.0 - 30, 340).to_group(e, material: ml, name: 'Mattress')
          mp = materials[:pillow] || ml
          pillow = lambda do |hw, hh, th, lean, px, py, pz| # a soft square pillow standing, its top leaning back `lean` degrees: a lens through its thickness, pinched at its edges
            sl, cl = Math.sin(lean.degrees), Math.cos(lean.degrees)
            Shapes.superellipsoid(hw, hh, th, e1: 1.0, e2: 0.42, nu: 40, nv: 80)
                  .transform! { |x, y, z| z <= 0 ? [x, y, z] : [x, y, z + 18 * (z / th) * (fold(x * 0.7, y * 0.7, px / 300.0 + lean / 9.0, 1.5) - 0.55)] } # the broad soft folds of a filled pillow: no two alike (narrow creases rendered as veins)
                  .transform! { |x, y, z| [x, y * sl - z * cl, y * cl + z * sl] }.translate(px, py, pz).to_group(e, material: mp, name: 'Pillow').then { |pg| Furniture.lay_cloth!(pg, mp, :y) }
          end
          [-(w / 4.0 - 80), w / 4.0 - 80].each do |px| # as the photo measures: each 830 wide, standing 310 over the mattress
            pillow.call(w / 4.0 - 85, 175, 70, 20, px, -120, 578) # against the wall
            pillow.call(w / 4.0 - 105, 150, 65, 34, px, -275, 548) # a second leaning on it
          end
          da, db = w / 2.0 + 55, l / 2.0 - 150
          Shapes.superellipsoid(da, db, 105, e1: 0.5, e2: 0.12, nu: 36, nv: 220).transform! do |x, y, z| # the folds a duvet falls in: gathered where it drops down the sides and foot, creased across its top - none of them regular
            side = (((x / da).abs - 0.78) / 0.22).clamp(0.0, 1.0)
            foot = ((-y / db - 0.78) / 0.22).clamp(0.0, 1.0)
            [x + (x <=> 0) * 30 * side * (fold(y * 1.6, z * 2.0, 2.0 + (x <=> 0)) - 0.3), y - 30 * foot * (fold(x * 1.6, z * 2.0, 4.0) - 0.3),
             z + (z > 0 ? 20 * (fold(x * 0.8, y * 0.8, 1.0) - 0.3) * (1 - 0.5 * [side, foot].max) : 0)]
          end.translate(0, -l / 2.0 - 175, 345).to_group(e, material: ml, name: 'Duvet').then { |dg| Furniture.lay_cloth!(dg, ml) } # over the mattress, down its sides to the platform
          Shapes.superellipsoid(w / 2.0 + 57, 330, 12, e1: 0.5, e2: 0.1).translate(0, -665, 446).to_group(e, material: materials[:throw] || ml, name: 'Duvet fold').then { |fg| Furniture.lay_cloth!(fg, materials[:throw] || ml) } # its top turned back below the pillows
          Shapes.superellipsoid(w / 2.0 + 58, 30, 20, e1: 1.0, e2: 0.1).translate(0, -665 - 325, 452).to_group(e, material: materials[:throw] || ml, name: 'Duvet fold edge') # the turned-back band's rolled edge
          return [g, { 'mattress_mm' => [w, l], 'top_mm' => 430, 'footprint_mm' => [bw, bl] }]
        end
        Kitchen.blk(-w / 2.0 + 60, -l + 60, 0, w / 2.0 - 60, -100, 100).to_group(e, material: mw, name: 'Bed plinth', smooth: false)
        Shapes.rounded_box(w + 40, l, 250, r_plan: 30, r_top: 30).translate(0, -l / 2.0 - 40, 100).to_group(e, material: mf, name: 'Bed base')
        hb = Patterns.channel_tufted(e, w + 160, 900, ((w + 160) / 200).round, depth: 100, z0: 200, material: mf)
        hb.transform!(Geom::Transformation.translation(Procedural.pt([-(w + 160) / 2.0, 0, 0])))
        Shapes.superellipsoid(w / 2.0 - 10, l / 2.0 - 30, 100, e1: 0.12, e2: 0.12).translate(0, -l / 2.0 - 60, 450).to_group(e, material: ml, name: 'Mattress')
        [-w / 4.0, w / 4.0].each { |px| Shapes.superellipsoid(w / 4.0 - 40, 110, 90, e1: 0.45, e2: 0.35).translate(px, -260, 620).to_group(e, material: ml, name: 'Pillow') }
        Shapes.superellipsoid(w / 2.0 + 20, 320, 50, e1: 0.25, e2: 0.12).translate(0, -l + 420, 560).to_group(e, material: materials[:throw] || mf, name: 'Throw')
        [g, { 'mattress_mm' => [w, l], 'top_mm' => 550 }]
      end
    end
  end
end
