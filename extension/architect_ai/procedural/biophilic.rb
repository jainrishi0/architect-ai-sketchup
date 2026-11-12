# Architect AI Procedural Design Engine - biophilic elements (P5; benchmark D, a restaurant).
# A living green wall (steel frame, 600 mm felt-pocket modules, plants as instances of a few leaf components placed by
# a seeded generator), an indoor tree (tapered trunk and branches grown recursively, leaf clusters at the tips) in a
# turned concrete planter, a timber baffle ceiling, an upholstered banquette on a casework base, and woven pendant
# shades. Seeded: the same arguments always give the same plants.
module ArchitectAI
  module Procedural
    module Biophilic
      module_function

      # A leaf component (a thin superellipsoid, l x w), made once per model per kind.
      def leaf_def(model, kind, material)
        name = "AI leaf #{kind}"
        d = model.definitions[name]
        if d && d.entities.size.positive?
          d.entities.grep(Sketchup::Group).each { |x| x.material = material } # reused: this run's material
          return d
        end

        d ||= model.definitions.add(name)
        l, w = kind == :broad ? [220, 100] : [140, 45]
        Shapes.superellipsoid(l / 2.0, w / 2.0, 3, e1: 0.6, e2: 0.9, nu: 6, nv: 10).translate(l / 2.0, 0, 0).to_group(d.entities, material: material, name: 'Leaf')
        d
      end

      # Green wall on wall w (NeoClassical.wall frame) over s0..s1, z0..z1: a 40 mm steel channel frame, 600 x 600 felt
      # pocket modules 60 deep, and per module `per` leaves (two kinds) turned and tilted by the seeded generator.
      # Returns [group, facts].
      def green_wall(ents, w, s0, s1, z0, z1, per: 28, seed: 7, materials: {})
        model = ents.respond_to?(:model) ? ents.model : Sketchup.active_model
        rng = Random.new(seed)
        g = ents.add_group
        g.name = 'Green wall'
        e = g.entities
        pt = ->(s, z, d) { NeoClassical.pt(w, s, z, d) }
        box = lambda do |a, b, za, zb, d0, d1, mat, name| # an axis-aligned box on the wall: s a..b, z za..zb, depth d0..d1
          ps = [pt.call(a, za, d0), pt.call(b, za, d0), pt.call(b, za, d1), pt.call(a, za, d1)].map { |p| [p[0], p[1]] }
          Shapes.extrude(ps, zb - za).translate(0, 0, za).to_group(e, material: mat, name: name, smooth: false)
        end
        [[s0, s0 + 40], [s1 - 40, s1]].each { |a, b| box.call(a, b, z0, z1, 0, 60, materials[:steel], 'Frame post') }
        [[z0, z0 + 40], [z1 - 40, z1]].each { |za, zb| box.call(s0 + 40, s1 - 40, za, zb, 0, 60, materials[:steel], 'Frame rail') }
        nx, nz = ((s1 - s0 - 80) / 600.0).floor, ((z1 - z0 - 80) / 600.0).floor
        ms = s0 + 40 + (s1 - s0 - 80 - nx * 600) / 2.0
        mz = z0 + 40 + (z1 - z0 - 80 - nz * 600) / 2.0
        defs = { broad: leaf_def(model, :broad, materials[:leaf]), fine: leaf_def(model, :fine, materials[:leaf2] || materials[:leaf]) }
        leaves = 0
        nx.times do |i|
          nz.times do |k|
            a, za = ms + i * 600, mz + k * 600
            box.call(a + 2, a + 598, za + 2, za + 598, 0, 60, materials[:felt], 'Felt pocket module')
            per.times do
              s, zz = a + 40 + rng.rand * 520, za + 40 + rng.rand * 520
              kind = rng.rand < 0.55 ? :broad : :fine
              base = Geom::Point3d.new(*pt.call(s, zz, 60).map { |v| Procedural.mm(v) })
              out = Geom::Vector3d.new(*w[:n])
              tr = Geom::Transformation.translation(base) *
                   Geom::Transformation.rotation(ORIGIN, out, rng.rand * 2 * Math::PI) * # turn about the wall normal
                   Geom::Transformation.axes(ORIGIN, Geom::Vector3d.new(*w[:u]), Geom::Vector3d.new(*Shapes.cross(w[:n], w[:u])), out) * # leaf along the wall, z out of it
                   Geom::Transformation.rotation(ORIGIN, Y_AXIS, -(25 + rng.rand * 35).degrees) # tilt out of it
              inst = e.add_instance(defs[kind], tr)
              inst.name = "Plant leaf #{kind}"
              leaves += 1
            end
          end
        end
        [g, { 'modules' => nx * nz, 'leaves' => leaves, 'area_m2' => ((s1 - s0) * (z1 - z0) / 1e6).round(2), 'planted_m2' => (nx * nz * 0.36).round(2) }]
      end

      # Indoor tree in a planter at (x, y): planter (turned concrete, d x h, soil top), a tapered trunk and branches
      # grown `depth` levels by the seeded generator, a leaf cluster of instances at every tip. Returns [group, facts].
      def tree(ents, x, y, height: 3000, planter: [1200, 450], depth: 3, seed: 11, materials: {})
        model = ents.respond_to?(:model) ? ents.model : Sketchup.active_model
        rng = Random.new(seed)
        g = ents.add_group
        g.name = 'Indoor tree'
        e = g.entities
        pr, ph = planter[0] / 2.0, planter[1]
        Shapes.revolve([[0, 0], [pr - 40, 0], [pr, 30], [pr, ph], [pr - 50, ph], [pr - 50, 60], [0, 60]], segments: 48).translate(x, y, 0).to_group(e, material: materials[:concrete], name: 'Planter')
        Shapes.revolve([[0, 0], [pr - 52, 0], [pr - 52, 25], [0, 40]], segments: 48).translate(x, y, ph - 60).to_group(e, material: materials[:soil], name: 'Soil')
        leaf = leaf_def(model, :broad, materials[:leaf])
        crown = e.add_group
        crown.name = 'Tree crown'
        e = crown.entities # trunk, branches and leaves: scaled to the height below
        tips = []
        grow = lambda do |p, dir, len, r, level|
          q = Shapes.vadd(p, Shapes.vmul(dir, len))
          up = dir[2].abs > 0.9 ? [1, 0, 0] : [0, 0, 1]
          Shapes.sweep(Shapes.circle(r, 10), [p, Shapes.vadd(p, Shapes.vmul(dir, len * 0.5)), q], up: up)
                .to_group(e, material: materials[:bark], name: level.zero? ? 'Trunk' : 'Branch') # thinner each level
          if level >= depth
            tips << q
            return
          end
          n = level.zero? ? 4 : 3
          n.times do |k|
            a = 2 * Math::PI * (k + rng.rand * 0.4) / n
            tilt = (level.zero? ? 35 : 28 + rng.rand * 18).degrees
            nd = Shapes.unit([Math.sin(tilt) * Math.cos(a) + dir[0] * 0.4, Math.sin(tilt) * Math.sin(a) + dir[1] * 0.4, Math.cos(tilt) + dir[2] * 0.4])
            grow.call(q, nd, len * (0.62 + rng.rand * 0.1), r * 0.62, level + 1)
          end
        end
        grow.call([x, y, ph - 40], [0, 0, 1], height * 0.42, 70, 0)
        n_leaves = 0
        tips.each do |tp|
          18.times do
            off = [rng.rand * 320 - 160, rng.rand * 320 - 160, rng.rand * 220 - 60]
            base = Geom::Point3d.new(*Shapes.vadd(tp, off).map { |v| Procedural.mm(v) })
            tr = Geom::Transformation.translation(base) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, rng.rand * 2 * Math::PI) *
                 Geom::Transformation.rotation(ORIGIN, Y_AXIS, -(10 + rng.rand * 50).degrees)
            e.add_instance(leaf, tr).name = 'Tree leaf'
            n_leaves += 1
          end
        end
        base = ph - 40
        grown = crown.bounds.max.z.to_mm
        crown.transform!(Geom::Transformation.scaling(Procedural.pt([x, y, base]), (height - base) / (grown - base))) if grown > height
        top = g.bounds.max.z.to_mm
        [g, { 'tips' => tips.size, 'leaves' => n_leaves, 'height_mm' => top.round, 'grown_mm' => grown.round, 'planter' => planter }]
      end

      # Timber baffle ceiling: baffles bw x bd (deep) at pitch over x0..x1 (running along y from y0 to y1), hung with
      # their underside at z on two 8 mm rods each up to the slab at slab_z. Returns [group, count, baffle x starts].
      def baffle_ceiling(ents, x0, y0, x1, y1, z, bw: 40, bd: 200, pitch: 150, slab_z: nil, material: nil, rod: nil)
        g = ents.add_group
        g.name = 'Timber baffle ceiling'
        n = ((x1 - x0 - bw) / pitch).floor + 1
        off = (x1 - x0 - bw - (n - 1) * pitch) / 2.0
        n.times do |i|
          bx = x0 + off + i * pitch
          Casework.part(g.entities, 'Baffle', [bx, y0, z, bx + bw, y1, z + bd], board: 'Solid oak baffle', t: bw, len: y1 - y0, wid: bd, band: '-', material: material)
          [y0 + 300, y1 - 300].each { |ry| Shapes.sweep(Shapes.circle(4, 8), [[bx + bw / 2.0, ry, z + bd], [bx + bw / 2.0, ry, slab_z]], up: [1, 0, 0]).to_group(g.entities, material: rod || material, name: 'Hanger rod') } if slab_z
        end
        [g, n, Array.new(n) { |i| x0 + off + i * pitch }]
      end

      # Upholstered banquette along a north wall (back on y_wall, x0..x1): a casework plinth box 450 deep to the seat,
      # a seat cushion to 460, and a channel-tufted back. Returns the group.
      def banquette(ents, x0, x1, y_wall, materials: {})
        g = ents.add_group
        g.name = 'Banquette'
        e = g.entities
        Casework.part(e, 'Banquette base', [x0, y_wall - 520, 0, x1, y_wall, 380], board: 'MR plywood box, oak veneer', t: 18, len: x1 - x0, wid: 520, material: materials[:frame])
        Furniture.part(g, 'Seat cushion', Shapes.rounded_box(x1 - x0 - 20, 460, 80, r_plan: 30, r_top: 30).translate((x0 + x1) / 2.0, y_wall - 290, 380), materials[:fabric],
                       foam: 'HR foam 40 + fibre wrap', t: 80)
        back = Patterns.channel_tufted(e, x1 - x0, 520, ((x1 - x0) / 220).round, depth: 100, z0: 460, material: materials[:fabric])
        back.transform!(Geom::Transformation.translation(Procedural.pt([x0, y_wall, 0])))
        g
      end

      # Woven pendant shade hanging from z_top with its lamp at z: cord and a dome ('Pendant shade' for the light rig).
      def pendant(ents, x, y, z_top, z, d: 420, material: nil)
        g = ents.add_group
        g.name = 'Pendant shade'
        r = d / 2.0
        Shapes.sweep(Shapes.circle(3, 8), [[x, y, z_top], [x, y, z + 180]], up: [1, 0, 0]).to_group(g.entities, material: material, name: 'Cord')
        # a closed loop off the axis (6 mm wall, 20 mm cord hole), first point repeated so the revolve closes it
        Shapes.revolve([[r, 0], [r, 6], [r * 0.82, 90], [r * 0.45, 165], [16, 180], [10, 180], [10, 172], [r * 0.43, 158], [r * 0.79, 86], [r - 6, 6], [r - 6, 0], [r, 0]], segments: 40)
              .translate(x, y, z).to_group(g.entities, material: material, name: 'Shade')
        g
      end
    end
  end
end
