# Architect AI Procedural Design Engine - benchmark C: a neo-classical living room built only with the engine
# (panelling by rule, chimney breast and fireplace, tray ceiling with cornices, rose and chandelier, furniture group),
# checked (panel symmetry, clearances, hearth, chandelier) and documented (schedules, plan, RCP, two elevations,
# 1:5 moulding details; LayOut + PDF).
module ArchitectAI
  module Procedural
    module BenchmarkLiving
      module_function

      W = 5400.0
      D = 4500.0
      H = 3200.0
      T = 230.0
      SOFFIT_Z = 3050.0  # bulkhead underside round the tray
      SOFFIT_W = 500.0
      CORNICE_Z = 2970.0 # cornice_classic is 80 high, under the soffit
      DADO_Z = 900.0
      LOWER = [280.0, 800.0].freeze   # panel tiers (z): skirting 180 + 100 .. dado - 100
      UPPER = [1080.0, 2820.0].freeze # dado rail top 930 + 150 .. cornice - 150
      BREAST = [1800.0, 3600.0].freeze
      BREAST_P = 450.0
      WINDOWS = [[1100.0, 2100.0], [3300.0, 4300.0]].freeze # x ranges, sill 1040, 1800 high
      SILL, WIN_H = 1040.0, 1800.0
      DOOR = [500.0, 1500.0].freeze # east wall, y range; 2400 high

      def mat(model, name, rgb, alpha = nil) = Benchmark.mat(model, name, rgb, alpha)

      def box(w, d, h) = Benchmark.box(w, d, h)

      def walls_frames
        { n: NeoClassical.wall([0, D, 0], [1, 0, 0], [0, -1, 0], W), s: NeoClassical.wall([W, 0, 0], [-1, 0, 0], [0, 1, 0], W),
          w: NeoClassical.wall([0, 0, 0], [0, 1, 0], [1, 0, 0], D), e: NeoClassical.wall([W, D, 0], [0, -1, 0], [-1, 0, 0], D) }
      end

      def build(model)
        m = { wall: mat(model, 'LR wall paint', [218, 208, 192]), oak2: mat(model, 'LR oak dark', [160, 120, 84]), trim: mat(model, 'LR paint trim', [244, 241, 234]), ceiling: mat(model, 'LR ceiling paint', [248, 246, 242]),
              oak: mat(model, 'LR oak', [186, 146, 104]), walnut: mat(model, 'LR walnut', [104, 74, 52]), marble: mat(model, 'LR marble', [236, 232, 226]),
              linen: mat(model, 'LR linen', [214, 204, 186]), velvet: mat(model, 'LR velvet sage', [128, 140, 116]), brass: mat(model, 'LR brass', [184, 150, 96]),
              gilt: mat(model, 'LR gold leaf', [196, 164, 98]), mirror: mat(model, 'LR mirror chrome', [210, 214, 218]), candle: mat(model, 'LR candle wax', [246, 240, 226]),
              firebrick: mat(model, 'LR firebrick', [92, 60, 48]), iron: mat(model, 'LR cast iron', [40, 40, 42]), field: mat(model, 'LR rug field', [168, 174, 176]),
              border: mat(model, 'LR rug border', [62, 78, 100]), shade: mat(model, 'LR linen shade', [240, 232, 216]), glass: mat(model, 'LR glass', [200, 220, 225], 0.3),
              frame: mat(model, 'LR window paint', [244, 241, 234]) }
        f = {}
        Procedural.operation('Benchmark living room', model) do |ents|
          room = ents.add_group
          room.name = 'Benchmark living room'
          e = room.entities
          walls = {
            s: box(W + 2 * T, T, H).translate(-T, -T, 0), n: box(W + 2 * T, T, H).translate(-T, D, 0),
            w: box(T, D, H).translate(-T, 0, 0), e: box(T, D, H).translate(W, 0, 0)
          }.to_h { |k, mm_| [k, mm_.to_group(e, material: m[:wall], name: "Wall #{k.upcase}", smooth: false)] }
          walls[:e] = Modify.boolean(:subtract, walls[:e], box(T + 20, DOOR[1] - DOOR[0], 2400).translate(W - 10, DOOR[0], 0).to_group(e, name: 'cut', smooth: false))
          WINDOWS.each do |x0, x1|
            walls[:s] = Modify.boolean(:subtract, walls[:s], box(x1 - x0, T + 20, WIN_H).translate(x0, -T - 10, SILL).to_group(e, name: 'cut', smooth: false))
            Architecture.window(e, x0, 0, SILL, width: x1 - x0, height: WIN_H, wall_t: T, panes_x: 2, panes_y: 3, materials: { frame: m[:frame], glass: m[:glass], sill: m[:trim] })
          end
          dg, = Architecture.door(e, 0, 0, width: DOOR[1] - DOOR[0], height: 2400, wall_t: T, materials: { frame: m[:trim], leaf: m[:trim], hardware: m[:brass] })
          dg.transform!(Geom::Transformation.translation(Procedural.pt([W, DOOR[0], 0])) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, 90.degrees))
          f[:door] = dg
          # floor: oak herringbone inside a walnut border band 300 wide
          hb = Patterns.herringbone(e, 300, 300, W - 300, D - 300, len: 600, wid: 100, t: 15, materials: [m[:oak], m[:oak2]])
          fb = e.add_group
          fb.name = 'Floor border'
          [[0, 0, W, 300], [0, D - 300, W, D], [0, 300, 300, D - 300], [W - 300, 300, W, D - 300]].each_with_index do |(x0, y0, x1, y1), i|
            Casework.part(fb.entities, "Border #{i + 1}", [x0, y0, 0, x1, y1, 15], board: 'Walnut 15', t: 15, len: [x1 - x0, y1 - y0].max, wid: [x1 - x0, y1 - y0].min, material: m[:walnut])
          end
          [hb, fb].each { |x| x.transform!(Geom::Transformation.translation(Procedural.pt([0, 0, -15]))) } # finished floor level 0: furniture and rug stand on it
          # ceiling: slab, soffit round a raised tray, cornices, rose, downlights in the soffit
          slab = box(W, D, 100).translate(0, 0, H).to_group(e, material: m[:ceiling], name: 'Ceiling slab', smooth: false)
          slab.layer = Drawings.tag(model, 'CEILING SLAB')
          sw = SOFFIT_W
          [[0, 0, W, sw], [0, D - sw, W, D], [0, sw, sw, D - sw], [W - sw, sw, W, D - sw]].each_with_index do |(x0, y0, x1, y1), i|
            Kitchen.blk(x0, y0, SOFFIT_Z, x1, y1, H).to_group(e, material: m[:ceiling], name: "Ceiling soffit #{i + 1}", smooth: false)
          end
          perimeter = [[0, 0], [W, 0], [W, D], [BREAST[1], D], [BREAST[1], D - BREAST_P], [BREAST[0], D - BREAST_P], [BREAST[0], D], [0, D]]
          f[:cornice] = Patterns.moulding(e, perimeter.map { |x, y| [x, y, CORNICE_Z] }, 'cornice_classic', material: m[:trim], name: 'Cornice', closed: true)
          tray = [[sw, sw], [W - sw, sw], [W - sw, D - sw], [sw, D - sw]]
          f[:tray_cornice] = Patterns.moulding(e, tray.map { |x, y| [x, y, H - 96] }, 'cornice_cove', material: m[:trim], name: 'Tray cornice', closed: true)
          f[:rose] = NeoClassical.ceiling_rose(e, W / 2, D / 2, H, material: m[:trim])
          f[:chandelier] = NeoClassical.chandelier(e, W / 2, D / 2, H - 78, 2550, material: m[:brass], candle: m[:candle])
          f[:downlights] = [[250, 1500], [250, 3000], [W - 250, 1500], [W - 250, 3000]]
          f[:downlights].each do |x, y|
            Shapes.revolve([[0, 0], [45, 0], [45, 8], [38, 8], [38, 3], [0, 3]], segments: 32).translate(x, y, SOFFIT_Z - 8).to_group(e, material: m[:ceiling], name: 'Recessed downlight') # trim against the soffit
          end
          # chimney breast and fireplace
          fg, fp = NeoClassical.fireplace(e, *BREAST, D, BREAST_P, SOFFIT_Z, materials: { wall: m[:wall], marble: m[:marble], iron: m[:iron], mirror: m[:mirror],
                                                                                             firebrick: m[:firebrick], gilt: m[:gilt] })
          f[:fireplace] = fg
          f[:fp] = fp
          # skirting and dado rail: open runs stopping at the door architraves and at the fireplace jambs
          a0, a1 = DOOR[0] - 92, DOOR[1] + 92
          j0, j1 = fp[:opening][0] - 200, fp[:opening][1] + 200
          runs = [[[W, a1], [W, D], [BREAST[1], D], [BREAST[1], D - BREAST_P], [j1, D - BREAST_P]],
                  [[j0, D - BREAST_P], [BREAST[0], D - BREAST_P], [BREAST[0], D], [0, D], [0, 0], [W, 0], [W, a0]]]
          f[:skirting] = runs.map { |r| Patterns.moulding(e, r.map { |x, y| [x, y, 0] }, NeoClassical::SKIRTING, material: m[:trim], name: 'Skirting') }
          f[:dado] = runs.map { |r| Patterns.moulding(e, r.map { |x, y| [x, y, DADO_Z] }, 'dado_rail', material: m[:trim], name: 'Dado rail') }
          # panelling by rule, window architraves, sconces either side of the mirror
          wf = walls_frames
          s_of = ->(w, x) { w[:u][0].negative? ? W - x : x } # s along the south wall
          win_s = WINDOWS.map { |x0, x1| [s_of.call(wf[:s], x1) - 90, s_of.call(wf[:s], x0) + 90] }.sort
          door_s = [D - a1, D - a0]
          f[:panels] = {}
          f[:panels][:n] = NeoClassical.panelling(e, wf[:n], [[0, BREAST[0]], [BREAST[1], W]], lower: LOWER, upper: UPPER, material: m[:trim])
          f[:panels][:w] = NeoClassical.panelling(e, wf[:w], [[0, D]], lower: LOWER, upper: UPPER, material: m[:trim])
          f[:panels][:s] = NeoClassical.panelling(e, wf[:s], [[0, win_s[0][0]], [win_s[0][1], win_s[1][0]], [win_s[1][1], W]], lower: LOWER, upper: UPPER,
                                                  extra: win_s.map { |a, b| [a, b, *LOWER] }, material: m[:trim])
          f[:panels][:e] = NeoClassical.panelling(e, wf[:e], [[0, door_s[0]], [door_s[1], D]], lower: LOWER, upper: UPPER,
                                                  extra: [[door_s[0], door_s[1], 2400 + 92 + 100, UPPER[1]]], material: m[:trim])
          f[:architraves] = win_s.map { |a, b| NeoClassical.frame(e, wf[:s], a, b, SILL - 90, SILL + WIN_H + 90, profile: NeoClassical::ARCHITRAVE, name: 'Window architrave', material: m[:trim]) }
          face = NeoClassical.wall([BREAST[0], fp[:face_y], 0], [1, 0, 0], [0, -1, 0], BREAST[1] - BREAST[0])
          f[:sconces] = [150, BREAST[1] - BREAST[0] - 150].map { |s| NeoClassical.sconce(e, face, s, 1750, material: m[:brass], candle: m[:candle]) }
          # furniture: sofa facing the fireplace, armchairs either side, coffee table, side tables with lamps, rug
          fm = { fabric: m[:linen], cushion: m[:linen], plinth: m[:walnut], frame: m[:walnut], stone: m[:marble], brass: m[:brass], shade: m[:shade] }
          sofa, f[:sofa_facts] = Furniture.sofa(e, 0, 0, seats: 3, materials: fm)
          sofa.transform!(Geom::Transformation.translation(Procedural.pt([3750, 1900, 0])) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, 180.degrees))
          cw, f[:chair_facts] = Furniture.armchair(e, 0, 0, materials: { fabric: m[:velvet], frame: m[:walnut] })
          cw.transform!(Geom::Transformation.translation(Procedural.pt([1700, 2320, 0])) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, 90.degrees))
          ce, = Furniture.armchair(e, 0, 0, materials: { fabric: m[:velvet], frame: m[:walnut] })
          ce.transform!(Geom::Transformation.translation(Procedural.pt([3700, 3080, 0])) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, -90.degrees))
          table, f[:table_facts] = Furniture.coffee_table(e, 2100, 2350, materials: fm)
          f[:side_tables] = [[1400, 1450], [4000, 1450]].map { |x, y| Furniture.side_table(e, x, y, materials: fm) }
          f[:lamps] = [[1400, 1450], [4000, 1450]].map { |x, y| Furniture.table_lamp(e, x, y, 560, materials: fm) }
          f[:rug] = Furniture.rug(e, 1100, 1150, 3200, 2250, materials: { field: m[:field], border: m[:border] })
          f.merge!(sofa: sofa, chairs: [cw, ce], table: table, room: room, walls: walls)
          classes = [[/\A(Wall |Window |Chimney breast)/, 'STRUCTURE'], [/\A(Recessed downlight|Ceiling soffit|Tray cornice|Ceiling rose|Chandelier)/, 'CEILING'],
                     [/\A(Herringbone|Floor border)/, 'FLOOR FINISH']]
          e.to_a.each do |x|
            next unless x.respond_to?(:name) && x.respond_to?(:layer=) && x.name != 'Ceiling slab'
            x.layer = Drawings.tag(model, classes.find { |re, _| x.name =~ re }&.last || 'FLOOR AND FF&E')
          end
        end
        f
      end

      # Each panel frame read back from the model as [s0, s1, z0, z1] on its wall (bounds through the wall's axes).
      def panels_measured(f)
        wf = walls_frames
        f[:panels].to_h do |k, (g, _)|
          w = wf[k]
          rows = g.entities.grep(Sketchup::Group).map do |fr|
            b = fr.bounds
            ss = (0..7).map { |c| p = b.corner(c).to_a.map(&:to_mm); (0..2).sum { |i| (p[i] - w[:o][i]) * w[:u][i] } }
            [ss.min.round(1), ss.max.round(1), b.min.z.to_mm.round(1), b.max.z.to_mm.round(1)]
          end
          [k, rows.sort]
        end
      end

      # Planning measures, from the model's bounds: clearances, circulation, conversation, hearth, chandelier.
      def planning(f)
        mm = ->(v) { v.to_mm }
        bb = ->(g) { g.bounds }
        sofa, table = bb.call(f[:sofa]), bb.call(f[:table])
        cw, ce = f[:chairs].map { |c| bb.call(c) }
        fp = f[:fp]
        op0, op1, = fp[:opening]
        hb = bb.call(fp[:hearth])
        furn = [f[:sofa], f[:table], *f[:chairs], *f[:side_tables]].map { |g| bb.call(g) }
        door_box = [W - (DOOR[1] - DOOR[0]), DOOR[0], W, DOOR[1]]
        hits_door = furn.count { |b| mm.call(b.max.x) > door_box[0] && mm.call(b.min.x) < door_box[2] && mm.call(b.max.y) > door_box[1] && mm.call(b.min.y) < door_box[3] }
        seats = [[mm.call(sofa.center.x), mm.call(sofa.center.y)], [mm.call(cw.center.x), mm.call(cw.center.y)], [mm.call(ce.center.x), mm.call(ce.center.y)]]
        conv = seats.combination(2).map { |a, b| Math.hypot(a[0] - b[0], a[1] - b[1]) }
        ch = bb.call(f[:chandelier])
        rose = bb.call(f[:rose])
        [['Sofa to coffee table', mm.call(table.min.y) - mm.call(sofa.max.y), 400, 460, 'Common practice'],
         ['Armchairs to coffee table', [mm.call(table.min.x) - mm.call(cw.max.x), mm.call(ce.min.x) - mm.call(table.max.x)], 400, 460, 'Common practice'],
         ['Circulation behind seating', [mm.call(cw.min.x), W - mm.call(ce.max.x), mm.call(sofa.min.y)], 900, nil, 'Common practice (900)'],
         ['Conversation distance', conv, 0, 3000, 'Common practice (3 m)'],
         ['Door swing clear of furniture', [hits_door], 0, 0, 'Pieces inside the swing'],
         ['Coffee table height', [mm.call(table.max.z)], 380, 460, 'Common practice'],
         ['Hearth beyond the opening, front', [fp[:face_y] - mm.call(hb.min.y)], 508, nil, 'IRC R1001.10, opening >= 6 sq ft'],
         ['Hearth beyond the opening, each side', [op0 - mm.call(hb.min.x), mm.call(hb.max.x) - op1], 305, nil, 'IRC R1001.10'],
         ['Furniture to the firebox face', [fp[:face_y] - furn.map { |b| mm.call(b.max.y) }.max], 914, nil, 'Common practice (3 ft)'],
         ['Chandelier underside', [mm.call(ch.min.z)], 2100, nil, 'Headroom, common practice'],
         ['Chandelier on the rose axis', [Math.hypot(mm.call(ch.center.x) - mm.call(rose.center.x), mm.call(ch.center.y) - mm.call(rose.center.y))], 0, 1, 'Centred within 1 mm']]
          .map do |rule, v, lo, hi, src|
            v = Array(v)
            ok = v.all? { |x| x >= lo - 0.5 && (hi.nil? || x <= hi + 0.5) }
            limit = if hi.nil? then ">= #{lo}"
                    elsif lo.zero? then "<= #{hi}"
                    else "#{lo}-#{hi}"
                    end
            [rule, v.map { |x| x.round }.join(' / '), limit, src, ok ? 'PASS' : 'FAIL']
          end
      end

      def drawings(model, f)
        Drawings.style!(model)
        e = model.entities
        t_plan, t_rcp, t_ea, t_eb, t_det = ['L-101 plan', 'L-102 rcp', 'L-201 elevation', 'L-202 elevation', 'L-501 details'].map { |n| Drawings.tag(model, "DIM #{n}") }
        t_slab, t_ffe = Drawings.tag(model, 'CEILING SLAB'), Drawings.tag(model, 'FLOOR AND FF&E')
        t_str, t_ceil, t_floor = ['STRUCTURE', 'CEILING', 'FLOOR FINISH'].map { |n| Drawings.tag(model, n) }
        tags = [t_plan, t_rcp, t_ea, t_eb, t_det]
        cls = { 'obj' => [t_ffe, t_ceil], 'anno' => tags }
        fp = f[:fp]
        z = 1195
        # plan: walls and openings, breast, furniture clearances, hearth
        Drawings.dim_chain(e, [[-T, -T, z], [WINDOWS[0][0], -T, z], [WINDOWS[0][1], -T, z], [WINDOWS[1][0], -T, z], [WINDOWS[1][1], -T, z], [W + T, -T, z]], [0, -500, 0], t_plan)
        Drawings.dim_chain(e, [[W + T, -T, z], [W + T, DOOR[0], z], [W + T, DOOR[1], z], [W + T, D + T, z]], [500, 0, 0], t_plan)
        Drawings.dim_chain(e, [[-T, D + T, z], [BREAST[0], D + T, z], [BREAST[1], D + T, z], [W + T, D + T, z]], [0, 500, 0], t_plan)
        Drawings.dim_chain(e, [[-T, -T, z], [-T, D + T, z]], [-500, 0, 0], t_plan)
        Drawings.dim_chain(e, [[2700, 1900, 600], [2700, 2350, 600]], [-400, 0, 0], t_plan)                # sofa to table 450
        Drawings.dim_chain(e, [[1700, 2900, 600], [2100, 2900, 600], [3300, 2900, 600], [3700, 2900, 600]], [0, 400, 0], t_plan, overall: false)
        Drawings.dim_chain(e, [[0, 2200, 600], [900, 2200, 600]], [0, 150, 0], t_plan)                         # passage 900 (on its own line)
        Drawings.dim_chain(e, [[2700, 0, 600], [2700, 1000, 600]], [300, 0, 0], t_plan)                     # behind the sofa 1000
        Drawings.dim_chain(e, [[1900, fp[:face_y] - 600, 40], [1900, fp[:face_y], 40]], [-300, 0, 0], t_plan) # hearth 600
        Drawings.elevation_marker(e, [2700, 3300], 'N', 'A', t_plan)
        Drawings.elevation_marker(e, [2700, 600], 'S', 'B', t_plan)
        Drawings.door_swing(e, [W, DOOR[0]], DOOR[1] - DOOR[0], [0, 1], [-1, 0], t_plan)
        # RCP: soffit, tray, rose / chandelier centre, downlights
        zc = H - 1
        Drawings.dim_chain(e, [[0, -T, zc], [SOFFIT_W, -T, zc], [W / 2, -T, zc], [W - SOFFIT_W, -T, zc], [W, -T, zc]], [0, -500, 0], t_rcp)
        Drawings.dim_chain(e, [[W + T, 0, zc], [W + T, SOFFIT_W, zc], [W + T, D / 2, zc], [W + T, D - SOFFIT_W, zc], [W + T, D, zc]], [500, 0, 0], t_rcp)
        Drawings.dim_chain(e, [[-T, 0, zc], [-T, 1500, zc], [-T, 3000, zc], [-T, D, zc]], [-500, 0, 0], t_rcp)
        # elevation A (fireplace wall): panel layout, heights, fireplace
        ya = D - 600
        np_ = panels_measured(f)[:n].select { |r| r[2] > 1000 }.flat_map { |s0, s1, _, _| [s0, s1] }
        Drawings.dim_chain(e, ([0] + np_[0, 4] + [BREAST[0]]).map { |x| [x, ya, UPPER[1] + 300] }, [0, 0, 150], t_ea, overall: false)
        Drawings.dim_chain(e, [0, 180, LOWER[0], LOWER[1], DADO_Z, DADO_Z + 30, UPPER[0], UPPER[1], CORNICE_Z, SOFFIT_Z, H].map { |zz| [-T, ya, zz] }, [-400, 0, 0], t_ea, overall: false)
        Drawings.dim_chain(e, [[fp[:opening][0], ya, 450], [fp[:opening][1], ya, 450]], [0, 0, -100], t_ea)
        Drawings.dim_chain(e, [[W / 2 + 900, ya, 0], [W / 2 + 900, ya, fp[:opening][2]], [W / 2 + 900, ya, fp[:shelf_z]]], [450, 0, 0], t_ea)
        Drawings.dim_chain(e, [[-T, ya, 0], [BREAST[0], ya, 0], [BREAST[1], ya, 0], [W + T, ya, 0]], [0, 0, -350], t_ea)
        # elevation B (window wall)
        yb = 600
        Drawings.dim_chain(e, [[W + T, yb, 0], [WINDOWS[1][1], yb, 0], [WINDOWS[1][0], yb, 0], [WINDOWS[0][1], yb, 0], [WINDOWS[0][0], yb, 0], [-T, yb, 0]], [0, 0, -350], t_eb)
        Drawings.dim_chain(e, [0, SILL, SILL + WIN_H, H].map { |zz| [W + T, yb, zz] }, [400, 0, 0], t_eb, overall: false)
        # L-501 details: cornice and soffit, dado rail, skirting (section through the west wall at y 1500), mantel (x 2700)
        Drawings.dim_chain(e, [[0, 1550, CORNICE_Z - 20], [62, 1550, CORNICE_Z - 20]], [0, 0, -15], t_det)
        Drawings.dim_chain(e, [[250, 1550, CORNICE_Z], [250, 1550, SOFFIT_Z], [250, 1550, H]], [40, 0, 0], t_det, overall: false)
        Drawings.dim_chain(e, [[90, 1550, DADO_Z], [90, 1550, DADO_Z + 30]], [30, 0, 0], t_det)
        Drawings.dim_chain(e, [[0, 1550, DADO_Z + 60], [16, 1550, DADO_Z + 60]], [0, 0, 20], t_det)
        Drawings.dim_chain(e, [[90, 1550, 0], [90, 1550, 180]], [30, 0, 0], t_det)
        Drawings.dim_chain(e, [[0, 1550, 220], [20, 1550, 220]], [0, 0, 20], t_det)
        Drawings.dim_chain(e, [[2650, fp[:face_y] - 200, fp[:shelf_z] + 20], [2650, fp[:face_y], fp[:shelf_z] + 20]], [0, 0, 30], t_det)
        Drawings.dim_chain(e, [[2650, fp[:face_y] - 230, fp[:shelf_z] - 60], [2650, fp[:face_y] - 230, fp[:shelf_z]]], [0, -30, 0], t_det)
        all = tags + [t_slab, t_ffe, t_str, t_ceil, t_floor]
        base = [t_slab, t_ffe, t_str, t_ceil, t_floor]
        ext = [[-T, -T, 0], [W + T, D + T, H + 100]]
        pages = [
          Drawings.scene_stack(model, 'L-101 Furnished plan', [W / 2, D / 2, 30000], [W / 2, D / 2, 0], [0, 1, 0], D + 2600, [0, 0, z], [0, 0, -1], [t_plan] + base, all, cls),
          Drawings.scene_stack(model, 'L-102 Reflected ceiling plan', [W / 2, D / 2, 30000], [W / 2, D / 2, 0], [0, 1, 0], D + 2600, [0, 0, SOFFIT_Z - 20], [0, 0, -1], [t_rcp, t_str, t_ceil], all, cls),
          Drawings.scene_stack(model, 'L-201 Elevation A', [W / 2, -20000, H / 2], [W / 2, D, H / 2], [0, 0, 1], H + 1400, [0, ya - 100, 0], [0, 1, 0], [t_ea] + base, all, cls),
          Drawings.scene_stack(model, 'L-202 Elevation B', [W / 2, 20000, H / 2], [W / 2, 0, H / 2], [0, 0, 1], H + 1400, [0, yb + 50, 0], [0, -1, 0], [t_eb] + base, all, cls)
        ]
        dp = [[100, 3010, 1550, :y], [60, 900, 1550, :y], [60, 110, 1550, :y], [fp[:face_y] - 150, fp[:shelf_z] - 30, 2700, :x]].each_with_index.map do |(a, zz, cut, look), k|
          if look == :y
            Drawings.scene_stack(model, "L-501 detail #{k + 1}", [a, -20000, zz], [a, D, zz], [0, 0, 1], 400, [0, cut, 0], [0, 1, 0], [t_det] + base, all, cls)
          else
            Drawings.scene_stack(model, "L-501 detail #{k + 1}", [cut + 20000, a, zz], [0, a, zz], [0, 0, 1], 400, [cut, 0, 0], [-1, 0, 0], [t_det] + base, all, cls)
          end
        end
        all.each { |t| t.visible = false }
        base.each { |t| t.visible = true }
        model.entities.active_section_plane = nil
        hatch, full = hatches(f)
        sv = lambda do |pg, number, title, scale, labels = nil|
          { number: number, title: title, scene: pg.name, scale: scale, camera: pg.camera, cut: pg.get_attribute('architect_ai', 'cut'), hatch: hatch, stack: true,
            extent: ext, labels: labels }.compact
        end
        dv = lambda do |k, title, x, y, labels|
          pg = dp[k]
          { scene: pg.name, scale: 5, camera: pg.camera, cut: pg.get_attribute('architect_ai', 'cut'), hatch: full, stack: true,
            bounds: [x, y, 400 / 127.0, 370 / 127.0], labels: labels, caption: "#{k + 1}  #{title}  1:5" }
        end
        pl = planning(f)
        sheets = [
          sv.call(pages[0], 'L-101', 'Furnished plan', 30,
                  [['FIREPLACE, MARBLE SURROUND', [2700, 3900, 1195]], ['3 SEAT SOFA, LINEN', [2700, 1450, 600]], ['ARMCHAIR, SAGE VELVET', [1300, 2700, 600]],
                   ['MARBLE COFFEE TABLE 1200 x 700', [2700, 2700, 430]], ['OAK HERRINGBONE, WALNUT BORDER', [4900, 600, 0]]]),
          sv.call(pages[1], 'L-102', 'Reflected ceiling plan', 30,
                  [['TRAY CEILING 3200, SOFFIT 3050', [3800, 3000, H]], ['CEILING ROSE 600, CHANDELIER', [W / 2, D / 2, H]], ['DOWNLIGHT IN SOFFIT (TYP.)', [W - 250, 3000, SOFFIT_Z]]]),
          sv.call(pages[2], 'L-201', 'Elevation A - fireplace wall', 30,
                  [['PICTURE-FRAME PANELS', [900, D, 1900]], ['CORNICE AND TRAY SOFFIT', [600, D, 3010]], ['MARBLE SURROUND, FLUTED', [2420, D - 500, 600]],
                   ['GILT MIRROR, BRASS SCONCES', [3300, D - 450, 2200]], ['DADO RAIL 900', [4700, D, 915]]]),
          sv.call(pages[3], 'L-202', 'Elevation B - window wall', 30,
                  [['MOULDED ARCHITRAVE', [1100, 0, 2000]], ['PANEL UNDER THE SILL', [1600, 0, 540]], ['SKIRTING 180', [4800, 0, 90]]]),
          { number: 'L-501', title: 'Moulding details', scale: 5,
            views: [dv.call(0, 'CORNICE AND SOFFIT', 0.8, 0.9, [['SOFFIT, GYPSUM, 150 DROP', [250, 1550, 3125]], ['CORNICE 62 x 80', [30, 1550, 3000]], ['WALL, PLASTERED', [-100, 1550, 2900]]]),
                    dv.call(1, 'DADO RAIL AND PANEL', 6.6, 0.9, [['DADO RAIL 16 x 30', [10, 1550, 915]], ['PANEL MOULDING 40 x 18', [9, 1550, 780]], ['WALL, PLASTERED', [-100, 1550, 1000]]]),
                    dv.call(2, 'SKIRTING', 0.8, 5.6, [['SKIRTING 20 x 180', [10, 1550, 100]], ['OAK FLOOR 15', [150, 1550, -8]], ['WALL, PLASTERED', [-100, 1550, 200]]]),
                    dv.call(3, 'MANTEL SHELF', 6.6, 5.6, [['MARBLE SHELF 60, 200 DEEP', [2700, fp[:face_y] - 100, fp[:shelf_z] - 30]], ['BED MOULDING 30 x 40', [2700, fp[:face_y] - 55, fp[:shelf_z] - 80]],
                                                           ['MARBLE FRIEZE', [2700, fp[:face_y] - 20, fp[:shelf_z] - 150]]])] }
        ]
        [schedule(f, pl, sheets)] + sheets
      end

      # Hatches: walls and breast (brick), slab and soffit (concrete / plaster), the 1:5 details add the mouldings
      # (plaster), floor (timber) and the marble.
      def hatches(f)
        rt = f[:room].transformation
        ents = f[:room].definition.entities
        pick = { /\A(Wall |Chimney breast)/ => 'Brick Common Face', /\ACeiling slab/ => 'Cast-in-place Concrete', /\ACeiling soffit/ => 'Plaster' }
        base = ents.grep(Sketchup::Group).filter_map { |g| (p = pick.find { |re, _| g.name =~ re }&.last) && [g, rt * g.transformation, p] }
        trim = ents.grep(Sketchup::Group).select { |g| g.name =~ /\A(Cornice|Tray cornice|Skirting|Dado rail)/ }.map { |g| [g, rt * g.transformation, 'Plaster'] }
        panels = f[:panels].values.flat_map { |g, _| g.entities.grep(Sketchup::Group).map { |x| [x, rt * g.transformation * x.transformation, 'Plaster'] } }
        floor = ents.grep(Sketchup::Group).select { |g| g.name =~ /\A(Herringbone|Floor border)/ }.flat_map { |g| g.entities.grep(Sketchup::Group).map { |x| [x, rt * g.transformation * x.transformation, 'Plywood'] } }
        marble = f[:fireplace].entities.grep(Sketchup::Group).select { |g| g.name =~ /\A(Jamb \d|Frieze|Mantel|Hearth)/ }.map { |g| [g, rt * f[:fireplace].transformation * g.transformation, 'Terrazzo'] }
        [base, base + trim + panels + floor + marble]
      end

      def schedule(f, pl, sheets)
        sz = ->(g) { b = g.bounds; [b.width, b.height, b.depth].map { |v| v.to_mm.round }.join(' x ') }
        index = [['L-001', 'Schedules and checks', 'NTS']] + sheets.map { |s| [s[:number], s[:title], s[:scale] ? "1:#{s[:scale]}" : 'NTS'] }
        furn = [['F1', '3 seat sofa, linen, walnut plinth', '1', sz.call(f[:sofa])], ['F2', 'Armchair, sage velvet, turned legs', '2', sz.call(f[:chairs][0])],
                ['F3', 'Coffee table, marble on turned walnut legs', '1', sz.call(f[:table])], ['F4', 'Pedestal side table, marble top', '2', sz.call(f[:side_tables][0])],
                ['F5', 'Rug, hand-knotted wool, border band', '1', sz.call(f[:rug])], ['L1', 'Six-arm chandelier, brass', '1', sz.call(f[:chandelier])],
                ['L2', 'Wall sconce, brass', '2', sz.call(f[:sconces][0])], ['L3', 'Table lamp, brass, linen shade', '2', sz.call(f[:lamps][0])],
                ['L4', 'Recessed downlight in the soffit', f[:downlights].size.to_s, '90 dia.']]
        pm = panels_measured(f)
        panels = pm.map do |k, rows|
          widths = rows.map { |s0, s1, _, _| (s1 - s0).round }.uniq.sort
          [{ n: 'North (fireplace)', s: 'South (windows)', w: 'West', e: 'East (door)' }[k], rows.size.to_s, widths.join(', '), rows.map { |_, _, z0, z1| (z1 - z0).round }.uniq.sort.join(', ')]
        end
        { number: 'L-001', title: 'Schedules and checks',
          tables: [{ title: 'Sheet index', header: %w[No. Title Scale], rows: index, widths: [1.0, 4.2, 1.0] },
                   { title: 'Furniture and lighting schedule', header: ['Code', 'Description', 'Qty', 'Size W x D x H (mm)'], rows: furn, widths: [0.6, 4.2, 0.5, 2.0] },
                   { title: 'Wall panelling (measured)', header: ['Wall', 'Panels', 'Widths (mm)', 'Heights (mm)'], rows: panels, widths: [1.8, 0.8, 3.0, 1.6] },
                   { title: 'Planning checks (measured from the model)', header: %w[Rule Measured Limit Source Result], rows: pl, widths: [2.6, 1.5, 0.8, 2.6, 0.7] }] }
      end
    end
  end
end
