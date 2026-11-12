# Architect AI Procedural Design Engine - benchmark D: a biophilic restaurant built only with the engine (green wall,
# indoor tree, timber baffle ceiling, banquette, tables and chairs, woven pendants), its seating and egress checked
# against IBC figures and planning practice, documented (schedules, plan, RCP, green-wall elevation) and rendered.
module ArchitectAI
  module Procedural
    module BenchmarkRestaurant
      module_function

      W = 12_000.0
      D = 8400.0
      H = 3600.0
      T = 300.0
      BAFFLE_Z = 3200.0
      ENTRY = [5400.0, 6600.0].freeze # south wall, x
      EXIT2 = [6100.0, 7100.0].freeze # west wall, y
      WINDOWS = [[1200.0, 3600.0], [8400.0, 10_800.0]].freeze # south wall, x; sill 600, 2200 high
      TREE = [6000.0, 4700.0].freeze
      FOUR_TOPS = [[2400, 2000], [4800, 2000], [7200, 2000], [9600, 2000], [2400, 4700], [9600, 4700]].freeze # table centres
      TWO_TOPS_X = (0...8).map { |i| 2400 + 100 + i * 900 }.freeze # left edges of the 700 tables on the banquette

      def mat(model, name, rgb, alpha = nil) = Benchmark.mat(model, name, rgb, alpha)

      def box(w, d, h) = Benchmark.box(w, d, h)

      # A chair at (cx, edge) facing +y (south side of a table) or -y (north side): front edge `edge`, centred on cx.
      def chair(e, cx, edge, facing, m)
        c, = Furniture.dining_chair(e, 0, 0, materials: m)
        tr = facing == :north ? Geom::Transformation.translation(Procedural.pt([cx + 220, edge, 0])) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, 180.degrees)
                              : Geom::Transformation.translation(Procedural.pt([cx - 220, edge, 0]))
        c.transform!(tr)
        c
      end

      def build(model)
        m = { wall: mat(model, 'RB lime plaster', [222, 214, 198]), floor: mat(model, 'RB stone floor', [176, 168, 154]), ceiling: mat(model, 'RB ceiling paint', [232, 228, 220]),
              oak: mat(model, 'RB oak', [182, 140, 98]), walnut: mat(model, 'RB walnut', [104, 74, 52]), velvet: mat(model, 'RB velvet olive', [104, 112, 72]),
              cane: mat(model, 'RB linen cane', [204, 184, 146]), steel: mat(model, 'RB black steel', [44, 44, 46]), felt: mat(model, 'RB felt grey', [86, 88, 84]),
              leaf: mat(model, 'RB leaf green', [88, 134, 62]), leaf2: mat(model, 'RB leaf dark', [44, 82, 44]), bark: mat(model, 'RB bark wood', [96, 76, 58]),
              concrete: mat(model, 'RB concrete', [168, 164, 156]), soil: mat(model, 'RB soil', [64, 50, 40]), glass: mat(model, 'RB glass', [200, 220, 225], 0.3),
              brass: mat(model, 'RB brass', [184, 150, 96]) }
        f = {}
        Procedural.operation('Benchmark restaurant', model) do |ents|
          room = ents.add_group
          room.name = 'Benchmark restaurant'
          e = room.entities
          walls = {
            s: box(W + 2 * T, T, H).translate(-T, -T, 0), n: box(W + 2 * T, T, H).translate(-T, D, 0),
            w: box(T, D, H).translate(-T, 0, 0), e: box(T, D, H).translate(W, 0, 0)
          }.to_h { |k, mm_| [k, mm_.to_group(e, material: m[:wall], name: "Wall #{k.upcase}", smooth: false)] }
          walls[:s] = Modify.boolean(:subtract, walls[:s], box(ENTRY[1] - ENTRY[0], T + 20, 2400).translate(ENTRY[0], -T - 10, 0).to_group(e, name: 'cut', smooth: false))
          dg, = Architecture.door(e, ENTRY[0], 0, width: ENTRY[1] - ENTRY[0], height: 2400, wall_t: T, materials: { frame: m[:oak], leaf: m[:oak], hardware: m[:brass] })
          WINDOWS.each do |x0, x1|
            walls[:s] = Modify.boolean(:subtract, walls[:s], box(x1 - x0, T + 20, 2200).translate(x0, -T - 10, 600).to_group(e, name: 'cut', smooth: false))
            Architecture.window(e, x0, 0, 600, width: x1 - x0, height: 2200, wall_t: T, panes_x: 3, panes_y: 2, materials: { frame: m[:steel], glass: m[:glass] })
          end
          walls[:w] = Modify.boolean(:subtract, walls[:w], box(T + 20, EXIT2[1] - EXIT2[0], 2200).translate(-T - 10, EXIT2[0], 0).to_group(e, name: 'cut', smooth: false))
          xg, = Architecture.door(e, 0, 0, width: EXIT2[1] - EXIT2[0], height: 2200, wall_t: T, materials: { frame: m[:steel], leaf: m[:steel], hardware: m[:brass] })
          xg.transform!(Geom::Transformation.translation(Procedural.pt([0, EXIT2[1], 0])) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, -90.degrees))
          f[:doors] = [dg, xg]
          Kitchen.blk(0, 0, -20, W, D, 0).to_group(e, material: m[:floor], name: 'Floor stone 20', smooth: false)
          slab = box(W, D, 150).translate(0, 0, H).to_group(e, material: m[:ceiling], name: 'Ceiling slab', smooth: false)
          slab.layer = Drawings.tag(model, 'CEILING SLAB')
          f[:baffles], f[:baffle_count], xs = Biophilic.baffle_ceiling(e, 1200, 1200, W - 1200, D - 1200, BAFFLE_Z, slab_z: H, material: m[:oak], rod: m[:steel])
          gaps = xs.each_cons(2).map { |a, b| (a + 40 + b) / 2.0 } # pendant cords drop from the slab through a gap
          north = NeoClassical.wall([0, D, 0], [1, 0, 0], [0, -1, 0], W)
          f[:green_wall], f[:green] = Biophilic.green_wall(e, north, 2400, 9600, 1200, 3300, materials: { steel: m[:steel], felt: m[:felt], leaf: m[:leaf], leaf2: m[:leaf2] })
          f[:tree], f[:tree_facts] = Biophilic.tree(e, *TREE, height: 2900, planter: [1400, 450], materials: { concrete: m[:concrete], soil: m[:soil], bark: m[:bark], leaf: m[:leaf] })
          f[:banquette] = Biophilic.banquette(e, 2400, 9600, D, materials: { frame: m[:oak], fabric: m[:velvet] })
          fm = { top: m[:oak], leg: m[:walnut], frame: m[:walnut], fabric: m[:cane] }
          f[:tables], f[:chairs], f[:pendants] = [], [], []
          FOUR_TOPS.each do |cx, cy|
            t, f[:table_facts] = Furniture.dining_table(e, cx - 600, cy - 400, l: 1200, w: 800, materials: fm)
            f[:tables] << t
            [cx - 300, cx + 300].each do |x|
              f[:chairs] << chair(e, x, cy - 400 + 50, :north, fm) # south side, facing the table
              f[:chairs] << chair(e, x, cy + 400 - 50, :south, fm) # north side
            end
            f[:pendants] << Biophilic.pendant(e, gaps.min_by { |gx| (gx - cx).abs }, cy, H, 750 + 750, material: m[:cane])
          end
          ty0 = D - 520 - 50 - 700
          TWO_TOPS_X.each do |x|
            t, = Furniture.dining_table(e, x, ty0, l: 700, w: 700, materials: fm)
            f[:tables] << t
            f[:chairs] << chair(e, x + 350, ty0 + 50, :north, fm)
          end
          f.merge!(room: room, walls: walls, seats: FOUR_TOPS.size * 4 + TWO_TOPS_X.size * 2)
          classes = [[/\A(Wall |Window |Door )/, 'STRUCTURE'], [/\A(Timber baffle|Pendant)/, 'CEILING'], [/\AFloor/, 'FLOOR FINISH']]
          e.to_a.each do |x|
            next unless x.respond_to?(:name) && x.respond_to?(:layer=) && x.name != 'Ceiling slab'
            x.layer = Drawings.tag(model, classes.find { |re, _| x.name =~ re }&.last || 'FLOOR AND FF&E')
          end
        end
        f
      end

      # Seating groups (a table with its chairs) as plan boxes [x0, y0, x1, y1] in mm, from the model.
      def groups(f)
        # the banquette joins its two-tops into one group (60 mm: table edge to seat front)
        boxes = (f[:tables] + f[:chairs] + [f[:banquette]]).map { |g| b = g.bounds; [b.min.x, b.min.y, b.max.x, b.max.y].map(&:to_mm) }
        near = ->(m, o) { m[0] < o[2] + 60 && o[0] < m[2] + 60 && m[1] < o[3] + 60 && o[1] < m[3] + 60 }
        merged = boxes.map(&:dup)
        loop do # merge until no two boxes touch: order-independent
          pair = merged.each_index.to_a.combination(2).find { |i, j| near.call(merged[i], merged[j]) } or break
          o = merged.delete_at(pair[1])
          m = merged[pair[0]]
          m.replace([[m[0], o[0]].min, [m[1], o[1]].min, [m[2], o[2]].max, [m[3], o[3]].max])
        end
        merged
      end

      # Planning and egress measures from the model: occupant load (IBC Table 1004.5, unconcentrated tables and chairs,
      # 15 sq ft net per occupant), exits needed and their separation (IBC 1006 / 1007, unsprinklered), door width per
      # occupant (IBC 1005.3.2), aisles between seating groups (900, practice), the entrance route, pendants over tables
      # and their cords through the baffle gaps, the tree top under the baffles.
      def planning(f)
        mm = ->(v) { v.to_mm }
        planter = f[:tree].entities.grep(Sketchup::Group).find { |g| g.name == 'Planter' }.bounds
        net = W * D - (planter.width.to_mm * planter.height.to_mm) - (7200 * 520)
        load = (net / 1e6 / 1.394).floor
        gs = groups(f)
        gaps = gs.combination(2).filter_map do |a, b|
          dx = [b[0] - a[2], a[0] - b[2]].max
          dy = [b[1] - a[3], a[1] - b[3]].max
          next if dx.negative? && dy.negative?

          [dx, dy].max if (dx.negative? || dy.negative?) # facing groups (overlap on one axis): the aisle between them
        end
        jambs = [ENTRY.map { |x| [x, 0.0] }, EXIT2.map { |y| [0.0, y] }] # nearest edges of the two exit openings
        sep = jambs[0].product(jambs[1]).map { |a, b| Math.hypot(a[0] - b[0], a[1] - b[1]) }.min
        row = gs.select { |b| b[3] < TREE[1] - 1000 } # the row between the entrance and the tree
        blocked = row.any? { |b| b[0] < ENTRY[1] - 1 && b[2] > ENTRY[0] + 1 }
        left = (row.select { |b| b[2] <= ENTRY[0] + 1 }.map { |b| b[2] } + [0.0]).max
        right = (row.select { |b| b[0] >= ENTRY[1] - 1 }.map { |b| b[0] } + [W]).min
        corridor = blocked ? 0.0 : right - left
        bx = f[:baffles].entities.grep(Sketchup::Group).select { |g| g.name == 'Baffle' }.map { |g| [mm.call(g.bounds.min.x), mm.call(g.bounds.max.x)] }
        cords = f[:pendants].map { |p| c = p.entities.grep(Sketchup::Group).find { |x| x.name == 'Cord' }.bounds; [mm.call(c.min.x), mm.call(c.max.x)] }
        clash = cords.count { |a, b| bx.any? { |p, q| a < q && p < b } }
        tables4 = f[:tables].first(FOUR_TOPS.size)
        pend = f[:pendants].zip(tables4).map { |p, t| mm.call(p.entities.grep(Sketchup::Group).find { |x| x.name == 'Shade' }.bounds.min.z) - mm.call(t.bounds.max.z) }
        tree_top = mm.call(f[:tree].bounds.max.z)
        [['Seats within the occupant load', [load - f[:seats]], 0, nil, "IBC Table 1004.5: #{load} occupants (15 sq ft net)"],
         ['Exit access doorways for the load', [f[:doors].size - (load > 49 ? 2 : 1)], 0, nil, 'IBC 1006.2.1: 2 above 49'],
         ['Exit separation / half the diagonal', [sep / (Math.hypot(W, D) / 2)], 1.0, nil, 'IBC 1007.1.1 (unsprinklered)'],
         ['Door width per occupant', [(ENTRY[1] - ENTRY[0] + EXIT2[1] - EXIT2[0]) / 2.0 / (load * 5.08)], 1.0, nil, 'IBC 1005.3.2: 5.08 mm each'],
         ['Aisle between seating groups', gaps, 900, nil, 'Planning practice (900)'],
         ['Entrance route to the tree', [corridor], 1200, nil, 'Planning practice (A117.1 minimum 915)'],
         ['Pendant cords clear of the baffles', [clash], 0, 0, 'Through the gaps to the slab'],
         ['Pendant over the table', pend, 700, 860, 'Common practice (28-34 in)'],
         ['Tree under the baffles', [BAFFLE_Z - tree_top], 150, nil, 'Clear of the ceiling'],
         ['Green wall planted share', [f[:green]['planted_m2'] / f[:green]['area_m2']], 0.7, nil, 'Modules cover the frame']]
          .map do |rule, v, lo, hi, src|
            ok = v.all? { |x| x >= lo - 1e-6 && (hi.nil? || x <= hi + 0.5) }
            [rule, v.map { |x| x.abs < 10 ? x.round(2) : x.round }.join(' / '), hi ? "#{lo}-#{hi}" : ">= #{lo}", src, ok ? 'PASS' : 'FAIL']
          end
      end

      def drawings(model, f)
        Drawings.style!(model)
        e = model.entities
        t_plan, t_rcp, t_el = ['R-101 plan', 'R-102 rcp', 'R-201 elevation'].map { |n| Drawings.tag(model, "DIM #{n}") }
        t_slab, t_ffe = Drawings.tag(model, 'CEILING SLAB'), Drawings.tag(model, 'FLOOR AND FF&E')
        t_str, t_ceil, t_floor = ['STRUCTURE', 'CEILING', 'FLOOR FINISH'].map { |n| Drawings.tag(model, n) }
        tags = [t_plan, t_rcp, t_el]
        cls = { 'obj' => [t_ffe, t_ceil], 'anno' => tags }
        z = 1195
        Drawings.dim_chain(e, [[-T, -T, z], [WINDOWS[0][0], -T, z], [WINDOWS[0][1], -T, z], [ENTRY[0], -T, z], [ENTRY[1], -T, z], [WINDOWS[1][0], -T, z], [WINDOWS[1][1], -T, z], [W + T, -T, z]],
                           [0, -600, 0], t_plan)
        Drawings.dim_chain(e, [[-T, -T, z], [-T, EXIT2[0], z], [-T, EXIT2[1], z], [-T, D + T, z]], [-600, 0, 0], t_plan)
        Drawings.dim_chain(e, [1800, 3000, 4200, 5400, 6600, 7800].map { |x| [x, 650, 800] }, [0, -100, 0], t_plan, overall: false) # clear of the chairs
        gs = groups(f)
        r1 = gs.select { |b| b[3] < TREE[1] - 1000 }.map { |b| b[3] }.max # the row by the windows
        r2 = gs.select { |b| b[1] > TREE[1] - 1500 && b[3] < D - 1000 }.map { |b| b[1] }.min
        Drawings.dim_chain(e, [[2400, r1, 800], [2400, r2, 800]], [-700, 0, 0], t_plan) # aisle between the rows
        Drawings.dim_chain(e, [[W + T, -T, z], [W + T, D + T, z]], [600, 0, 0], t_plan)
        Drawings.door_swing(e, [ENTRY[1], 0], ENTRY[1] - ENTRY[0], [-1, 0], [0, 1], t_plan)
        zc = BAFFLE_Z - 1
        Drawings.dim_chain(e, [[0, -T, zc], [1200, -T, zc], [W - 1200, -T, zc], [W, -T, zc]], [0, -600, 0], t_rcp)
        Drawings.dim_chain(e, [[1200, 1300, zc], [1350, 1300, zc]], [0, -120, 0], t_rcp, overall: false) # baffle pitch 150
        ye = D - 1000
        Drawings.dim_chain(e, [[-T, ye, 0], [2400, ye, 0], [9600, ye, 0], [W + T, ye, 0]], [0, 0, -500], t_el)
        Drawings.dim_chain(e, [0, 380, 1200, 3300, H].map { |zz| [W + T, ye, zz] }, [600, 0, 0], t_el, overall: false)
        all = tags + [t_slab, t_ffe, t_str, t_ceil, t_floor]
        base = [t_slab, t_ffe, t_str, t_ceil, t_floor]
        pages = [
          Drawings.scene_stack(model, 'R-101 Plan', [W / 2, D / 2, 30000], [W / 2, D / 2, 0], [0, 1, 0], D + 3000, [0, 0, z], [0, 0, -1], [t_plan] + base, all, cls),
          Drawings.scene_stack(model, 'R-102 Reflected ceiling plan', [W / 2, D / 2, 30000], [W / 2, D / 2, 0], [0, 1, 0], D + 3000, [0, 0, BAFFLE_Z - 20], [0, 0, -1], [t_rcp, t_str, t_ceil], all, cls),
          Drawings.scene_stack(model, 'R-201 Green wall elevation', [W / 2, -20000, H / 2], [W / 2, D, H / 2], [0, 0, 1], H + 1600, [0, ye - 50, 0], [0, 1, 0], [t_el] + base, all, cls)
        ]
        all.each { |t| t.visible = false }
        base.each { |t| t.visible = true }
        model.entities.active_section_plane = nil
        rt = f[:room].transformation
        hatch = f[:room].definition.entities.grep(Sketchup::Group).filter_map do |g|
          p = { /\AWall / => 'Brick Common Face', /\ACeiling slab/ => 'Cast-in-place Concrete', /\AFloor stone/ => 'Stone Random Ashlar' }.find { |re, _| g.name =~ re }&.last
          [g, rt * g.transformation, p] if p
        end
        ext = [[-T, -T, 0], [W + T, D + T, H + 150]]
        sv = lambda do |pg, number, title, labels|
          { number: number, title: title, scene: pg.name, scale: 75, camera: pg.camera, cut: pg.get_attribute('architect_ai', 'cut'), hatch: hatch, stack: true,
            extent: ext, labels: labels }
        end
        pl = planning(f)
        sheets = [
          sv.call(pages[0], 'R-101', 'Seating plan', [['BANQUETTE, 8 TWO-TOPS', [6000, 7800, 450]], ['FOUR-TOP 1200 x 800 (TYP.)', [2400, 2000, 750]],
                                                     ['INDOOR TREE IN PLANTER 1400', [TREE[0], TREE[1], 450]], ['MAIN ENTRANCE 1200', [6000, -150, 1195]], ['SECOND EXIT 1000', [-150, 6600, 1195]]]),
          sv.call(pages[1], 'R-102', 'Reflected ceiling plan', [['OAK BAFFLES 40 x 200 AT 150', [3000, 3000, BAFFLE_Z]], ['WOVEN PENDANT OVER EACH FOUR-TOP', [2400, 2000, BAFFLE_Z]]]),
          sv.call(pages[2], 'R-201', 'Green wall elevation', [['GREEN WALL, 33 FELT MODULES 600', [4000, D, 2600]], ['VELVET BANQUETTE, CHANNEL BACK', [8000, D, 600]],
                                                             ['BLACK STEEL FRAME 40', [9600, D, 3200]]])
        ]
        index = [['R-001', 'Schedules and checks', 'NTS']] + sheets.map { |s| [s[:number], s[:title], '1:75'] }
        seating = [['Four-tops, chairs both sides', FOUR_TOPS.size.to_s, (FOUR_TOPS.size * 4).to_s], ['Two-tops on the banquette', TWO_TOPS_X.size.to_s, (TWO_TOPS_X.size * 2).to_s],
                   ['Total seats', (FOUR_TOPS.size + TWO_TOPS_X.size).to_s, f[:seats].to_s]]
        planting = [['Green wall', "#{f[:green]['modules']} modules, #{f[:green]['leaves']} plants", "#{f[:green]['area_m2']} m2 frame"],
                    ['Indoor tree', "#{f[:tree_facts]['tips']} branch tips, #{f[:tree_facts]['leaves']} leaves", "#{f[:tree_facts]['height_mm']} high, planter 1400"],
                    ['Timber baffles', "#{f[:baffle_count]} baffles 40 x 200", 'Oak, 150 pitch']]
        [{ number: 'R-001', title: 'Schedules and checks',
           tables: [{ title: 'Sheet index', header: %w[No. Title Scale], rows: index, widths: [1.0, 4.2, 1.0] },
                    { title: 'Seating', header: %w[Zone Tables Seats], rows: seating, widths: [3.6, 1.0, 1.0] },
                    { title: 'Planting and ceiling', header: %w[Item Count Note], rows: planting, widths: [1.6, 3.4, 2.6] },
                    { title: 'Egress and planning checks (measured from the model)', header: %w[Rule Measured Limit Source Result], rows: pl, widths: [2.6, 1.6, 0.8, 2.6, 0.7] }] }] + sheets
      end
    end
  end
end
