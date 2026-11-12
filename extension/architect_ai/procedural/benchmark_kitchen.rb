# Architect AI Procedural Design Engine - benchmark B: an L-shaped modular kitchen built only with the engine
# (casework units, kitchen fittings, kernel shapes and booleans), checked against the kitchen planning guidelines and
# documented by the drawing engine (schedules, plan, two elevations, section, 1:5 details; LayOut + PDF).
module ArchitectAI
  module Procedural
    module BenchmarkKitchen
      module_function

      W = 3900.0   # room width (x), clear
      D = 3200.0   # room depth (y), clear
      H = 2700.0   # floor to ceiling
      T = 230.0    # wall thickness
      TOP = 860.0  # worktop height (FFL to top)
      WT = 40.0    # worktop thickness
      BASE_D = 560.0
      WALL_Z = 1460.0
      SINK = [310.0, 1497.0] # bowl centre (plan)
      HOB = [1500.0, 2910.0] # hob centre (plan)

      def mat(model, name, rgb, alpha = nil) = Benchmark.mat(model, name, rgb, alpha)

      def box(w, d, h) = Benchmark.box(w, d, h)

      # Build the kitchen; returns the facts the checks and drawings need.
      def build(model)
        m = { wall: mat(model, 'KB wall paint', [238, 234, 226]), ceiling: mat(model, 'KB ceiling paint', [246, 244, 240]),
              carcass: mat(model, 'KB carcass laminate', [238, 236, 230]), front: mat(model, 'KB olive laminate', [118, 128, 98]),
              upper: mat(model, 'KB oak veneer', [196, 158, 114]), brass: mat(model, 'KB brass', [184, 150, 96]),
              quartz: mat(model, 'KB quartz worktop', [232, 228, 220]), tile: mat(model, 'KB ceramic tile', [206, 218, 210]),
              floor: mat(model, 'KB porcelain floor', [170, 163, 154]), steel: mat(model, 'KB stainless steel', [196, 198, 200]),
              hob: mat(model, 'KB hob black ceramic', [22, 22, 24]), iron: mat(model, 'KB cast iron', [40, 40, 42]),
              alu: mat(model, 'KB aluminium', [176, 178, 180]), led: mat(model, 'KB LED diffuser', [255, 248, 228]),
              glass: mat(model, 'KB glass', [200, 220, 225], 0.3) }
        cw = { carcass: m[:carcass], front: m[:front], hardware: m[:brass], plinth: m[:front] }
        facts = { units: {} }
        Procedural.operation('Benchmark kitchen', model) do |ents|
          room = ents.add_group
          room.name = 'Benchmark kitchen'
          e = room.entities
          walls = {
            s: box(W + 2 * T, T, H).translate(-T, -T, 0), n: box(W + 2 * T, T, H).translate(-T, D, 0),
            w: box(T, D, H).translate(-T, 0, 0), e: box(T, D, H).translate(W, 0, 0)
          }.to_h { |k, mm_| [k, mm_.to_group(e, material: m[:wall], name: "Wall #{k.upcase}", smooth: false)] }
          door = box(T + 20, 900, 2100).translate(W - 10, 400, 0).to_group(e, name: 'cut', smooth: false)
          walls[:e] = Modify.boolean(:subtract, walls[:e], door)
          win = box(1500, T + 20, 1200).translate(1200, -T - 10, 900).to_group(e, name: 'cut', smooth: false)
          walls[:s] = Modify.boolean(:subtract, walls[:s], win)
          box(1500, T, 1200).translate(1200, -T, 900).to_group(e, material: m[:glass], name: 'Window glass', smooth: false)
          Kitchen.floor_tiles(e, 0, 0, W, D, material: m[:floor])
          slab = box(W, D, 100).translate(0, 0, H).to_group(e, material: m[:ceiling], name: 'Ceiling slab', smooth: false)
          slab.layer = Drawings.tag(model, 'CEILING SLAB')
          facts[:downlights] = [[1250, 2550], [2250, 2550], [650, 1350], [650, 2050], [2250, 1300]]
          facts[:downlights].each do |x, y|
            Shapes.revolve([[0, 0], [45, 0], [45, 8], [38, 8], [38, 3], [0, 3]], segments: 32).translate(x, y, H - 10)
                  .to_group(e, material: m[:ceiling], name: 'Recessed downlight')
          end
          # base units: north run (corner unit, hob unit, drawers, fridge space), west run (450, sink 900, drawers 600)
          north = Kitchen.run(e, [0, D], 0, [
                                { code: 'N1', name: 'N1 Blind corner unit 1050', w: 1050, bays: [{ w: 650, shelves: 1 }, { w: 400, shelves: 1, doors: 1, hinge: :right }] },
                                { code: 'N2', name: 'N2 Hob unit 900', w: 900, bays: [{ drawers: [342, 342] }] },
                                { code: 'N3', name: 'N3 Drawer unit 600', w: 600, bays: [{ drawers: [171, 171, 342] }] }
                              ], h: TOP - WT, d: BASE_D, materials: cw)
          west = Kitchen.run(e, [0, 597], 90, [
                               { code: 'W3', name: 'W3 Base unit 450', w: 450, bays: [{ doors: 1, shelves: 1 }] },
                               { code: 'W1', name: 'W1 Sink unit 900', w: 900, bays: [{ doors: 2 }] },
                               { code: 'W2', name: 'W2 Drawer unit 600', w: 600, bays: [{ drawers: [228, 228, 228] }] }
                             ], h: TOP - WT, d: BASE_D, materials: cw)
          tall = Kitchen.run(e, [3300, D], 0, [{ code: 'T1', name: 'T1 Tall pantry unit 600', w: 600, bays: [{ shelves: 5, doors: 2 }] }],
                             h: WALL_Z + 720, d: BASE_D, materials: cw)
          up = { carcass: m[:carcass], front: m[:upper], hardware: m[:brass] }
          wall_units = Kitchen.run(e, [0, D], 0, [
                                     { code: 'WN1', name: 'WN1 Wall unit 1050', w: 1050, bays: [{ doors: 2, shelves: 1 }] }, { w: 900 },
                                     { code: 'WN2', name: 'WN2 Wall unit 600, glass', w: 600, bays: [{ doors: 2, shelves: 1, style: :glass }] }
                                   ], h: 720, d: 350, z: WALL_Z, plinth: 0, materials: up)
          bridge = Kitchen.run(e, [2550, D], 0, [{ code: 'WN3', name: 'WN3 Bridge unit 750', w: 750, bays: [{ doors: 2 }] }],
                               h: 310, d: 350, z: WALL_Z + 720 - 310, plinth: 0, materials: up)
          (north + west + tall + wall_units + bridge).each { |c, s0, s1, code| facts[:units][code] = { inst: c, s0: s0, s1: s1 } }
          # corner: a blind panel over the blind bay, a 75 filler on the west run, the plinth returned round the corner
          n1 = facts[:units]['N1'][:inst]
          door_x = Casework.parts(n1, n1.transformation).select { |g, _| g.get_attribute(Casework::PART, 'part') =~ /shutter 1$/ }
                           .map { |g, tr| (tr * g.definition.bounds.min).x.to_mm }.min.round(1) # tr already holds the part's own placement
          [%w[W3 Side\ L], %w[N3 Side\ R], %w[T1 Side\ L]].each { |c, s| Kitchen.finish_end!(facts[:units][c][:inst], s, m[:front]) }
          [%w[WN1 Side\ R], %w[WN2 Side\ L]].each { |c, s| Kitchen.finish_end!(facts[:units][c][:inst], s, m[:upper]) }
          corner = e.add_group
          corner.name = 'Corner blind panel and filler'
          Casework.part(corner.entities, 'Blind panel', [0, D - BASE_D - 18, 101, door_x - 2, D - BASE_D, TOP - WT - 1], board: 'MR plywood + laminate', t: 18,
                                                                                                                  len: TOP - WT - 102, wid: door_x - 2, band: 'L1 L2 W1 W2', material: m[:front])
          y_w2 = 597 + 450 + 900 + 600
          Casework.part(corner.entities, 'Corner filler 75', [BASE_D, y_w2, 101, BASE_D + 18, D - BASE_D - 18, TOP - WT - 1], board: 'MR plywood + laminate', t: 18,
                                                                                                                   len: TOP - WT - 102, wid: D - BASE_D - 18 - y_w2, band: 'L1 L2', material: m[:front])
          Casework.part(corner.entities, 'Plinth return', [BASE_D - 68, y_w2 - 18, 0, BASE_D - 50, D - BASE_D + 50, 100], board: 'MR plywood', t: 18,
                                                                                                               len: D - BASE_D + 50 - y_w2 + 18, wid: 100, band: 'L1', material: m[:front])
          facts[:door_x] = door_x
          # worktop with the sink and hob cut-outs; the same cut-outs out of the unit tops below
          sink_cut = Kitchen.rrect(*SINK, 420, 740, 20)
          hob_cut = Kitchen.rrect(*HOB, 740, 450, 5)
          outline = [[0, 597], [600, 597], [600, D - 600], [2550, D - 600], [2550, D], [0, D]]
          facts[:cutouts] = [['Sink cut-out 420 x 740', sink_cut], ['Hob cut-out 740 x 450', hob_cut]]
          facts[:worktop] = Kitchen.worktop(e, outline, TOP, WT, facts[:cutouts], material: m[:quartz])
          facts[:outline] = outline
          facts[:top_cuts] = [Kitchen.cut_part!(facts[:units]['W1'][:inst], 'Top', Kitchen.rrect(*SINK, 470, 790, 30), TOP - WT - 30, TOP - WT + 10),
                              Kitchen.cut_part!(facts[:units]['N2'][:inst], 'Top', hob_cut, TOP - WT - 30, TOP - WT + 10)]
          facts[:sink] = Kitchen.sink_bowl(e, *SINK, TOP - WT, 440, 760, material: m[:steel])
          facts[:tap] = Kitchen.tap(e, 50, SINK[1], TOP, [1, 0], material: m[:steel])
          facts[:hob] = Kitchen.hob(e, *HOB, TOP, materials: { top: m[:hob], steel: m[:steel], brass: m[:brass], iron: m[:iron] })
          facts[:hood] = Kitchen.hood(e, HOB[0], D, 1580, H, material: m[:steel], filter: m[:alu])
          facts[:leds] = [Kitchen.led_strip(e, [30, D - 310], [1020, D - 310], WALL_Z, material: m[:led]),
                          Kitchen.led_strip(e, [1980, D - 310], [2520, D - 310], WALL_Z, material: m[:led])]
          Kitchen.splashback(e, :x, D, 8, 2550, TOP, WALL_Z, material: m[:tile])
          Kitchen.splashback(e, :y, 0, 597, D - 8, TOP, WALL_Z, material: m[:tile])
          # refrigerator (appliance by others): cabinet body, freezer and fridge doors, bar handles
          fr = e.add_group
          fr.name = 'Refrigerator (appliance by others)'
          Shapes.rounded_box(700, 630, 1800, r_plan: 15, r_top: 15).translate(2925, D - 20 - 315, 0).to_group(fr.entities, material: m[:steel], name: 'Fridge cabinet')
          [[10, 1196], [1200, 1798]].each do |z0, z1|
            Kitchen.blk(2577, D - 698, z0, 3273, D - 650, z1).to_group(fr.entities, material: m[:steel], name: 'Fridge door', smooth: false)
            Casework.handle(fr.entities, 2640, D - 698, z0 + (z1 - z0) / 2.0, [z1 - z0 - 200, 600].min, vertical: true, material: m[:steel])
          end
          facts[:fridge] = fr
          # floating oak shelves on the west wall
          [1560, 1900].each_with_index do |z, k|
            Casework.part(e, "Floating shelf #{k + 1}", [0, 1047, z, 250, 2247, z + 30], board: 'Solid oak', t: 30, len: 1200, wid: 250, band: '-', material: m[:upper])
          end
          facts[:room] = room
          classes = [[/\A(Wall |Window glass)/, 'STRUCTURE'], [/\ARecessed downlight/, 'CEILING'], [/\AFloor tiles/, 'FLOOR FINISH']]
          e.to_a.each do |x|
            next unless x.respond_to?(:name) && x.respond_to?(:layer=) && x.name != 'Ceiling slab'
            x.layer = Drawings.tag(model, classes.find { |re, _| x.name =~ re }&.last || 'FLOOR AND FF&E')
          end
        end
        facts
      end

      # Measured planning facts: work triangle at the centre fronts, landings along each run, hood and wall-unit
      # clearances, aisles from the run fronts to the opposite walls. Every number comes from the model's bounds.
      def planning(facts)
        rt = facts[:room].transformation
        wb = ->(g) { b = Geom::BoundingBox.new; g.bounds.then { |x| b.add(rt * x.min, rt * x.max) }; b }
        mm = ->(l) { l.to_mm }
        ctr = [W / 2, D / 2]
        sink, hob, fridge = wb.call(facts[:sink]), wb.call(facts[:hob]), wb.call(facts[:fridge])
        tri = [sink, hob, fridge].map do |b|
          c = b.center
          dx, dy = ctr[0] - mm.call(c.x), ctr[1] - mm.call(c.y)
          dx.abs > dy.abs ? [mm.call(dx.positive? ? b.max.x : b.min.x), mm.call(c.y)] : [mm.call(c.x), mm.call(dy.positive? ? b.max.y : b.min.y)]
        end
        w3, n3 = wb.call(facts[:units]['W3'][:inst]), wb.call(facts[:units]['N3'][:inst])
        hood = wb.call(facts[:hood])
        wn1 = wb.call(facts[:units]['WN1'][:inst])
        top = wb.call(facts[:worktop])
        # the hob is measured to its pan supports (its highest point), the strictest reading of the makers' range
        { worktop_z: mm.call(top.max.z), triangle: tri,
          sink_landing: [mm.call(sink.min.y) - mm.call(w3.min.y), (D - 600) - mm.call(sink.max.y)],
          hob_landing: [mm.call(hob.min.x) - 600, mm.call(n3.max.x) - mm.call(hob.max.x)],
          hood_gap: mm.call(hood.min.z) - mm.call(hob.max.z), wall_gap: mm.call(wn1.min.z) - mm.call(top.max.z),
          aisles: [facts[:outline][2][1], W - facts[:outline][1][0], mm.call(fridge.min.y)] } # run fronts and the fridge to the opposite walls
      end

      # Annotate, make the scenes; returns the sheet list for Drawings.sheets.
      def drawings(model, facts)
        Drawings.style!(model)
        e = model.entities
        t_plan, t_ea, t_eb, t_sec, t_det = ['K-101 plan', 'K-201 elevation', 'K-202 elevation', 'K-301 section', 'K-501 details'].map { |n| Drawings.tag(model, "DIM #{n}") }
        t_slab = Drawings.tag(model, 'CEILING SLAB')
        t_ffe = Drawings.tag(model, 'FLOOR AND FF&E')
        t_str, t_ceil, t_floor = ['STRUCTURE', 'CEILING', 'FLOOR FINISH'].map { |n| Drawings.tag(model, n) }
        tags = [t_plan, t_ea, t_eb, t_sec, t_det]
        cls = { 'obj' => [t_ffe, t_ceil], 'anno' => tags }
        runs_x = [0, 1050, 1950, 2550, 3300, W]
        runs_y = [0, 597, 1047, 1947, 2547, D - 578, D]
        # plan
        Drawings.dim_chain(e, runs_x.map { |x| [x, D + T, 1195] }, [0, 500, 0], t_plan)
        Drawings.dim_chain(e, runs_y.map { |y| [-T, y, 1195] }, [-500, 0, 0], t_plan)
        Drawings.dim_chain(e, [[-T, -T, 1195], [1200, -T, 1195], [2700, -T, 1195], [W + T, -T, 1195]], [0, -500, 0], t_plan)
        Drawings.dim_chain(e, [[W + T, -T, 1195], [W + T, 400, 1195], [W + T, 1300, 1195], [W + T, D + T, 1195]], [500, 0, 0], t_plan)
        pl = planning(facts)
        tri = Drawings.on(t_plan, e.add_group)
        tri.name = 'Work triangle'
        cx, cy = pl[:triangle].transpose.map { |v| v.sum / 3.0 }
        pl[:triangle].each_with_index do |p, i|
          q = pl[:triangle][(i + 1) % 3]
          tri.entities.add_line(Procedural.pt(p + [900]), Procedural.pt(q + [900]))
          mx, my = (p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0
          nx, ny = q[1] - p[1], -(q[0] - p[0])
          l = Math.hypot(nx, ny)
          s = (nx * (mx - cx) + ny * (my - cy)).positive? ? 1 : -1 # offset away from the triangle's centre
          Drawings.on(t_plan, e.add_dimension_linear(Procedural.pt(p + [900]), Procedural.pt(q + [900]), Geom::Vector3d.new(Procedural.mm(s * nx / l * 120), Procedural.mm(s * ny / l * 120), 0)))
        end
        Drawings.elevation_marker(e, [2000, 1700], 'N', 'A', t_plan)
        Drawings.elevation_marker(e, [1400, 1300], 'W', 'B', t_plan)
        Drawings.section_marker(e, [1500, -T - 1150], [1500, D + T + 1150], [-1, 0, 0], 'A', t_plan) # beyond the overall dimensions
        Drawings.door_swing(e, [W, 400], 900, [0, 1], [-1, 0], t_plan)
        # elevation A (north run), dims just inside the cut at y 2400
        Drawings.dim_chain(e, runs_x.map { |x| [x, 2450, 0] }, [0, 0, -350], t_ea)
        Drawings.dim_chain(e, [0, 100, TOP - WT, TOP, WALL_Z, WALL_Z + 720, H].map { |z| [W, 2450, z] }, [400, 0, 0], t_ea)
        hob_top = (facts[:room].transformation * facts[:hob].bounds.max).z.to_mm.round(1)
        Drawings.dim_chain(e, [[1500, 2450, hob_top], [1500, 2450, 1580]], [-300, 0, 0], t_ea)
        # elevation B (west run), dims just inside the cut at x 700
        Drawings.dim_chain(e, runs_y.map { |y| [650, y, 0] }, [0, 0, -350], t_eb)
        Drawings.dim_chain(e, [0, 100, TOP - WT, TOP, 1560, 1900, H].map { |z| [650, 0, z] }, [0, -400, 0], t_eb)
        # section A-A through the hob unit and hood
        Drawings.dim_chain(e, [0, 100, TOP - WT, TOP, 1580, H].map { |z| [1450, D - 600, z] }, [0, -500, 0], t_sec)
        Drawings.dim_chain(e, [D - 600, D - 578, D - 560, D].map { |y| [1450, y, 1000] }, [0, 0, 250], t_sec)
        # K-501 details: worktop edge, plinth, sink edge, wall-unit underside (dims just behind each cut, on its kept side)
        Drawings.dim_chain(e, [[2200, D - 600, TOP], [2200, D - 578, TOP]], [0, 0, 40], t_det) # tiny 1:5 dims apart, never chained
        Drawings.dim_chain(e, [[2200, D - 578, 700], [2200, D - 560, 700]], [0, 0, -25], t_det)
        Drawings.dim_chain(e, [[2200, D - 600, TOP - WT], [2200, D - 600, TOP]], [0, -30, 0], t_det)
        Drawings.dim_chain(e, [[2200, D - 578, 0], [2200, D - 578, 100]], [0, -40, 0], t_det)
        Drawings.dim_chain(e, [[2200, D - 560, 30], [2200, D - 510, 30]], [0, 0, -20], t_det)
        Drawings.dim_chain(e, [[520, 1550, TOP], [530, 1550, TOP]], [0, 0, 60], t_det)
        Drawings.dim_chain(e, [[530, 1550, TOP], [600, 1550, TOP]], [0, 0, 25], t_det)
        Drawings.dim_chain(e, [[575, 1550, TOP - WT - 200], [575, 1550, TOP - WT], [575, 1550, TOP]], [25, 0, 0], t_det)
        Drawings.dim_chain(e, [[2200, D - 350, WALL_Z - 7], [2200, D - 350, WALL_Z]], [0, -30, 0], t_det)
        Drawings.dim_chain(e, [[2200, D - 350, WALL_Z], [2200, D - 350, WALL_Z + 18]], [0, -65, 0], t_det)
        all = tags + [t_slab, t_ffe, t_str, t_ceil, t_floor]
        base = [t_slab, t_ffe, t_str, t_ceil, t_floor]
        pages = [
          Drawings.scene_stack(model, 'K-101 Kitchen plan', [W / 2, D / 2, 30000], [W / 2, D / 2, 0], [0, 1, 0], D + 2400, [0, 0, 1195], [0, 0, -1], [t_plan] + base, all, cls),
          Drawings.scene_stack(model, 'K-201 Elevation A', [W / 2, -20000, H / 2], [W / 2, D, H / 2], [0, 0, 1], H + 1400, [0, 2400, 0], [0, 1, 0], [t_ea] + base, all, cls),
          Drawings.scene_stack(model, 'K-202 Elevation B', [20000, D / 2, H / 2], [0, D / 2, H / 2], [0, 0, 1], H + 1400, [700, 0, 0], [-1, 0, 0], [t_eb] + base, all, cls),
          Drawings.scene_stack(model, 'K-301 Section A-A', [W + 20000, D / 2, H / 2], [0, D / 2, H / 2], [0, 0, 1], H + 1400, [1500, 0, 0], [-1, 0, 0], [t_sec] + base, all, cls)
        ]
        dp = [[2250, D - 560, 800, :x], [2250, D - 540, 100, :x], [540, SINK[1], 790, :y], [2250, D - 330, 1470, :x]].each_with_index.map do |(a, b, z, look), k|
          if look == :x
            Drawings.scene_stack(model, "K-501 detail #{k + 1}", [a + 20000, b, z], [0, b, z], [0, 0, 1], 400, [a, 0, 0], [-1, 0, 0], [t_det] + base, all, cls)
          else
            Drawings.scene_stack(model, "K-501 detail #{k + 1}", [a, -20000, z], [a, D, z], [0, 0, 1], 400, [0, b, 0], [0, 1, 0], [t_det] + base, all, cls)
          end
        end
        all.each { |t| t.visible = false }
        base.each { |t| t.visible = true }
        model.entities.active_section_plane = nil
        hatch, full = hatches(facts)
        ext = [[-T, -T, 0], [W + T, D + T, H + 100]]
        sv = lambda do |pg, number, title, scale, labels = nil|
          { number: number, title: title, scene: pg.name, scale: scale, camera: pg.camera, cut: pg.get_attribute('architect_ai', 'cut'), hatch: hatch, stack: true,
            extent: ext, labels: labels }.compact
        end
        dv = lambda do |k, title, x, y, labels|
          pg = dp[k]
          { scene: pg.name, scale: 5, camera: pg.camera, cut: pg.get_attribute('architect_ai', 'cut'), hatch: full, stack: true,
            bounds: [x, y, 400 / 127.0, 370 / 127.0], labels: labels, caption: "#{k + 1}  #{title}  1:5" }
        end
        sheets = [
          sv.call(pages[0], 'K-101', 'Kitchen plan', 25,
                  [['QUARTZ WORKTOP 40 ON 820 BASE UNITS', [1800, 2800, TOP]], ['UNDERMOUNT SINK 440 x 760, MIXER TAP', [SINK[0], SINK[1], TOP]],
                   ['GAS HOB 860 x 510, HOOD OVER', [HOB[0], HOB[1], TOP]], ['REFRIGERATOR 700 (BY OTHERS)', [2925, 2850, 1195]],
                   ['TALL PANTRY T1, 2 DOORS, 5 SHELVES', [3600, 2900, 1195]], ['PORCELAIN FLOOR 600 x 600', [2600, 700, 0]],
                   ["WORK TRIANGLE #{pl[:triangle].each_with_index.sum { |p, i| q = pl[:triangle][(i + 1) % 3]; Math.hypot(q[0] - p[0], q[1] - p[1]) }.round} (NKBA <= 7925)", [1300, 2100, 900]]]),
          sv.call(pages[1], 'K-201', 'Elevation A - north run', 25,
                  [['OAK WALL UNITS 720, LED UNDER', [500, D, 1850]], ['FLUTED GLASS, ALU FRAMES', [2250, D, 1850]],
                   ['CERAMIC SPLASHBACK 300 x 75', [800, D, 1150]], ['OLIVE LAMINATE, BRASS PULLS', [2250, D, 400]],
                   ['CHIMNEY HOOD 900, STAINLESS', [1500, D, 2100]]]),
          sv.call(pages[2], 'K-202', 'Elevation B - west run', 25,
                  [['OAK FLOATING SHELVES 1200 x 250 x 30', [0, 1650, 1930]], ['SINK UNIT W1, 2 DOORS', [BASE_D, 1497, 400]],
                   ['CORNER FILLER 75', [BASE_D, 2585, 500]], ['QUARTZ WORKTOP 40', [300, 800, TOP]]]),
          sv.call(pages[3], 'K-301', 'Section A-A through the hob', 25),
          { number: 'K-501', title: 'Kitchen details', scale: 5,
            views: [dv.call(0, 'WORKTOP EDGE AND DRAWER FRONT', 0.8, 0.9,
                            [['QUARTZ WORKTOP 40, POLISHED EDGE', [2250, D - 590, TOP - 20]], ['CARCASS TOP 18 MR PLY', [2250, D - 400, TOP - WT - 9]],
                             ['DRAWER FRONT 18, LAMINATE', [2250, D - 569, 700]]]),
                    dv.call(1, 'PLINTH AND TOE KICK', 6.6, 0.9,
                            [['BOTTOM 18 MR PLY', [2250, D - 400, 109]], ['PLINTH 100, RECESSED 50', [2250, D - 501, 60]], ['PORCELAIN TILE 10', [2250, D - 650, -5]]]),
                    dv.call(2, 'UNDERMOUNT SINK EDGE', 0.8, 5.6,
                            [['STONE OVERHANGS THE BOWL 10', [525, SINK[1], TOP - 20]], ['BOWL 1.2 MM STAINLESS', [528, SINK[1], 700]],
                             ['SINK UNIT TOP CUT AROUND THE BOWL', [560, SINK[1], TOP - WT - 9]]]),
                    dv.call(3, 'WALL UNIT UNDERSIDE AND LED', 6.6, 5.6,
                            [['LED STRIP IN 16 x 7 ALUMINIUM PROFILE', [2250, D - 310, WALL_Z - 4]], ['BOTTOM 18 MR PLY', [2250, D - 200, WALL_Z + 9]],
                             ['OAK VENEER SHUTTER 18', [2250, D - 359, WALL_Z + 60]]])] }
        ]
        schedules(model, facts, pl, sheets) + sheets
      end

      # Section hatches: [group, world transformation, LayOut pattern]. hatch: walls, slab and worktop (the 1:20 / 1:25
      # sheets); full: every board, tile, the worktop and the sheet steel too (the 1:5 details).
      def hatches(facts)
        rt = facts[:room].transformation
        ents = facts[:room].definition.entities
        walls = ents.grep(Sketchup::Group).filter_map do |g|
          pat = { /\AWall / => 'Brick Common Face', /\ACeiling slab/ => 'Cast-in-place Concrete' }.find { |re, _| g.name =~ re }&.last
          [g, rt * g.transformation, pat] if pat
        end
        top = [[facts[:worktop], rt * facts[:worktop].transformation, 'Terrazzo']]
        board = lambda do |g|
          case g.get_attribute(Casework::PART, 'board').to_s
          when /ply|HDHMR|Solid oak/i then 'Plywood'
          when /Aluminium/i then 'Aluminum'
          when /tile|Porcelain/i then 'Ceramic Tile'
          end
        end
        parts = ents.to_a.select { |x| x.is_a?(Sketchup::ComponentInstance) || (x.is_a?(Sketchup::Group) && x.name =~ /\A(Corner|Splashback|Floor tiles)/) }
                    .flat_map { |x| Casework.parts(x, rt * x.transformation) }
                    .filter_map { |g, tr| (p = board.call(g)) && [g, tr, p] }
        steel = [facts[:sink], facts[:hood]].flat_map { |x| x.entities.grep(Sketchup::Group).map { |g| [g, rt * x.transformation * g.transformation, 'Sheet Metal'] } }
        led = facts[:leds].map { |g| [g, rt * g.transformation, 'Aluminum'] }
        [walls + top, walls + top + parts + steel + led]
      end

      # K-001 / K-002: sheet index, cabinet schedule, fittings, the planning checks and the BOQ - every size, count and
      # area read from the model.
      def schedules(model, facts, pl, sheets)
        rt = facts[:room].transformation
        rows = facts[:units].sort_by { |c, _| c }.map do |code, u|
          inst = u[:inst]
          cl = Casework.cut_list(inst)
          de = inst.definition.entities.grep(Sketchup::Group)
          sl, sr = %w[Side\ L Side\ R].map { |n| de.find { |g| g.name == n }.bounds }
          size = [sr.max.x - sl.min.x, sl.max.y - sl.min.y, sl.max.z].map { |v| v.to_mm.round }
          drawers = cl.count { |r| r['part'] =~ /drawer \d front$/ }
          doors = cl.count { |r| r['part'] =~ /shutter \d( stile L)?$/ }
          area = cl.select { |r| r['board'].to_s =~ /ply|HDHMR/i }.sum { |r| r['len'] * r['wid'] } / 1e6
          [code, inst.name.sub(/\A\w+ /, ''), [doors.positive? ? "#{doors} door#{'s' if doors > 1}" : nil, drawers.positive? ? "#{drawers} drawer#{'s' if drawers > 1}" : nil].compact.join(', '),
           size.join(' x '), format('%.2f', area)]
        end
        sz = ->(g) { b = g.bounds; [b.width, b.height, b.depth].map { |v| v.to_mm.round }.join(' x ') }
        fittings = [['S1', 'Undermount sink bowl, 1.2 mm stainless, strainer', sz.call(facts[:sink]), 'Cut-out 420 x 740'],
                    ['S2', 'Gooseneck mixer tap, stainless', sz.call(facts[:tap]), 'Deck mounted'],
                    ['A1', 'Gas hob, 4 burners, ceramic glass top', sz.call(facts[:hob]), 'Cut-out 740 x 450'],
                    ['A2', 'Chimney hood, stainless, grease filter', sz.call(facts[:hood]), "Underside #{(rt * facts[:hood].bounds.min).z.to_mm.round} AFFL"],
                    ['A3', 'Refrigerator (appliance by others)', sz.call(facts[:fridge]), '50 ventilation above'],
                    ['L1', 'LED strip in aluminium profile, under wall units', "#{(facts[:leds].sum { |g| g.bounds.width.to_mm } / 1000).round(2)} m", '2 runs']]
        checks = Kitchen.check(pl)
        all_parts = facts[:units].values.flat_map { |u| Casework.cut_list(u[:inst]) }
        ents = facts[:room].definition.entities
        tiles = ents.grep(Sketchup::Group).select { |g| g.name == 'Splashback tiles' }.flat_map { |g| g.entities.grep(Sketchup::Group) }
        floor = ents.grep(Sketchup::Group).find { |g| g.name == 'Floor tiles' }.entities.grep(Sketchup::Group)
        hw = facts[:units].values.sum { |u| count_named(u[:inst].definition.entities, /\A(Cup hinge|Bar handle)/) }
        boq = [['Quartz worktop 40, net of cut-outs', format('%.2f', facts[:worktop].get_attribute(Casework::PART, 'net_area_mm2') / 1e6), 'm2', 'Measured from the solid'],
               ['Splashback tiles 300 x 75 (full / cut)', "#{tiles.count { |g| g.name == 'Tile' }} / #{tiles.count { |g| g.name == 'Tile (cut)' }}", 'nr', 'Counted'],
               ['Splashback area', format('%.2f', tiles.sum { |g| g.get_attribute(Casework::PART, 'len') * g.get_attribute(Casework::PART, 'wid') } / 1e6), 'm2', 'Tile faces'],
               ['Floor tiles 600 x 600 (full / cut)', "#{floor.count { |g| g.name == 'Floor tile' }} / #{floor.count { |g| g.name == 'Floor tile (cut)' }}", 'nr', 'Counted'],
               ['Boards: MR ply 18 / HDHMR 6 / birch ply 15', %w[MR\ plywood HDHMR Birch].map { |b| format('%.2f', all_parts.select { |r| r['board'].to_s.start_with?(b) }.sum { |r| r['len'] * r['wid'] } / 1e6) }.join(' / '), 'm2', 'Cut list, no wastage'],
               ['Hinges and bar handles', hw.to_s, 'nr', 'Counted'],
               ['Drawer runner pairs', (all_parts.count { |r| r['part'] =~ /runner/ } / 2).to_s, 'pair', 'Counted']]
        index = [['K-001', 'Schedules', 'NTS'], ['K-002', 'Planning checks and BOQ', 'NTS']] + sheets.map { |s| [s[:number], s[:title], s[:scale] ? "1:#{s[:scale]}" : 'NTS'] }
        facts[:boq] = boq
        facts[:checks] = checks
        facts[:schedule] = rows
        [{ number: 'K-001', title: 'Schedules',
           tables: [{ title: 'Sheet index', header: %w[No. Title Scale], rows: index, widths: [1.0, 4.2, 1.0] },
                    { title: 'Cabinet schedule', header: ['Code', 'Unit', 'Fronts', 'Carcass W x D x H', 'Board m2'], rows: rows, widths: [0.6, 3.2, 1.6, 1.8, 0.9] },
                    { title: 'Appliances and fittings', header: %w[Code Description Size Note], rows: fittings, widths: [0.6, 4.0, 1.8, 1.9] }] },
         { number: 'K-002', title: 'Planning checks and BOQ',
           tables: [{ title: 'Kitchen planning checks (measured from the model)', header: %w[Rule Measured Limit Source Result], rows: checks, widths: [2.2, 1.4, 1.0, 2.9, 0.7] },
                    { title: 'Bill of quantities', header: %w[Item Quantity Unit Basis], rows: boq, widths: [3.6, 1.6, 0.6, 2.4] }] }]
      end

      def count_named(ents, re)
        ents.to_a.sum do |x|
          next 0 unless x.is_a?(Sketchup::Group) || x.is_a?(Sketchup::ComponentInstance)
          (x.name =~ re ? 1 : 0) + count_named(x.definition.entities, re)
        end
      end
    end
  end
end
