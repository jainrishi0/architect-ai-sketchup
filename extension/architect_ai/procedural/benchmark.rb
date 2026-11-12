# Architect AI Procedural Design Engine - drawing benchmark: a bedroom built only with the engine's kernel and
# casework, then documented by the drawing engine (plan, elevations, section, joinery sheet; LayOut + PDF).
module ArchitectAI
  module Procedural
    module Benchmark
      module_function

      W = 4200.0   # room width (x), clear
      D = 3600.0   # room depth (y), clear
      H = 2750.0   # floor to ceiling
      T = 230.0    # wall thickness

      def mat(model, name, rgb, alpha = nil)
        m = model.materials[name] || model.materials.add(name)
        m.color = Sketchup::Color.new(*rgb)
        m.alpha = alpha if alpha
        m
      end

      def box(w, d, h) = Shapes.extrude([[0, 0], [w, 0], [w, d], [0, d]], h)

      # Build the room into the model; returns the facts the drawings and the checks need.
      def build(model)
        m = { wall: mat(model, 'BM wall', [236, 232, 224]), oak: mat(model, 'BM oak', [190, 152, 110]), walnut: mat(model, 'BM walnut', [116, 84, 60]),
              fabric: mat(model, 'BM linen', [222, 214, 198]), white: mat(model, 'BM white', [246, 244, 240]), brass: mat(model, 'BM brass', [184, 150, 96]),
              stone: mat(model, 'BM travertine', [214, 202, 182]), sage: mat(model, 'BM sage', [150, 160, 128]), glass: mat(model, 'BM glass', [200, 220, 225], 0.3) }
        facts = {}
        Procedural.operation('Benchmark bedroom', model) do |ents|
          room = ents.add_group
          room.name = 'Benchmark bedroom'
          e = room.entities
          # walls: four solid boxes, door and window cut with the boolean kernel
          walls = {
            s: box(W + 2 * T, T, H).translate(-T, -T, 0), n: box(W + 2 * T, T, H).translate(-T, D, 0),
            w: box(T, D, H).translate(-T, 0, 0), e: box(T, D, H).translate(W, 0, 0)
          }.to_h { |k, mm_| [k, mm_.to_group(e, material: m[:wall], name: "Wall #{k.upcase}", smooth: false)] }
          door = box(900, T + 20, 2100).translate(W - 400 - 900, -T - 10, 0).to_group(e, name: 'cut', smooth: false)
          walls[:s] = Modify.boolean(:subtract, walls[:s], door)
          win = box(T + 20, 1500, 1350).translate(W - 10, (D - 1500) / 2, 900).to_group(e, name: 'cut', smooth: false)
          walls[:e] = Modify.boolean(:subtract, walls[:e], win)
          box(T, 1500, 1350).translate(W, (D - 1500) / 2, 900).to_group(e, material: m[:glass], name: 'Window glass', smooth: false)
          # floor: herringbone oak, ceiling slab
          Patterns.herringbone(e, 0, 0, W, D, len: 600, wid: 100, t: 15, materials: [m[:oak], m[:walnut]])
          slab = box(W, D, 100).translate(0, 0, H).to_group(e, material: m[:white], name: 'Ceiling slab', smooth: false)
          slab.layer = Drawings.tag(model, 'CEILING SLAB')
          facts[:downlights] = [[900, 900], [W - 900, 900], [900, D - 900], [W - 900, D - 900]]
          facts[:downlights].each do |x, y|
            Shapes.revolve([[0, 0], [45, 0], [45, 8], [38, 8], [38, 3], [0, 3]], segments: 32).translate(x, y, H - 10)
                  .to_group(e, material: m[:white], name: 'Recessed downlight')
          end
          # skirting and cornice, mitred round the room (the path runs clockwise with the room on its left)
          loop = [[0, 0], [0, D], [W, D], [W, 0], [0, 0]].reverse
          Patterns.moulding(e, loop.map { |x, y| [x, y, 0] }, 'skirting_ogee', material: m[:white], name: 'Skirting')
          Patterns.moulding(e, loop.map { |x, y| [x, y, H - 96] }, 'cornice_cove', material: m[:white], name: 'Cornice')
          # bed wall (north): fluted walnut feature, centred on the bed
          bed_cx = 2300.0
          fp = Patterns.fluted_panel(e, 2700, 2700 - 96, pitch: 30, depth: 8)
          fp.transform!(Geom::Transformation.translation(Procedural.pt([bed_cx - 1350, D - 18, 0]))) # back on the wall
          fp.material = m[:walnut]
          # bed: upholstered base, channel headboard, mattress, duvet, pillows
          bw, bl = 1830.0, 1980.0
          bx0, by1 = bed_cx - bw / 2, D - 140
          Shapes.rounded_box(bw, bl, 300, r_plan: 30, r_top: 30).translate(bed_cx, by1 - bl / 2, 80).to_group(e, material: m[:fabric], name: 'Bed base')
          box(bw - 80, bl - 80, 80).translate(bx0 + 40, by1 - bl + 40, 0).to_group(e, material: m[:walnut], name: 'Bed plinth', smooth: false)
          hb = Patterns.channel_tufted(e, 2000, 1000, 10, depth: 110, z0: 300, material: m[:fabric])
          hb.transform!(Geom::Transformation.translation(Procedural.pt([bed_cx - 1000, D - 30, 0])))
          Shapes.superellipsoid(bw / 2 - 20, bl / 2 - 20, 110, e1: 0.12, e2: 0.12).translate(bed_cx, by1 - bl / 2, 490).to_group(e, material: m[:white], name: 'Mattress')
          [-460, 460].each { |dx| Shapes.superellipsoid(330, 110, 200, e1: 0.45, e2: 0.35).translate(bed_cx + dx, by1 - 200, 720).to_group(e, material: m[:white], name: 'Pillow') }
          Shapes.superellipsoid(bw / 2 + 25, 360, 70, e1: 0.25, e2: 0.12).translate(bed_cx, by1 - bl + 520, 560).to_group(e, material: m[:sage], name: 'Throw')
          # nightstands (travertine drums) and a lathe-turned pendant
          [bx0 - 330, bx0 + bw + 330].each do |nx|
            Shapes.revolve([[0, 0], [240, 0], [240, 520], [0, 520]], segments: 48).translate(nx, D - 320, 0).to_group(e, material: m[:stone], name: 'Nightstand')
            Shapes.revolve([[0, 0], [80, 0], [60, 200], [12, 210], [12, 300], [170, 300], [170, 320], [0, 420]], segments: 40).translate(nx, D - 320, 520)
                  .to_group(e, material: m[:brass], name: 'Table lamp')
          end
          # wardrobe (west wall): two bays, flat walnut and fluted glass, built as joinery
          wd = Casework.cabinet(e, 0, 0, 2400, 2400, 600, bays: [{ w: 1, shelves: 4, doors: 2, style: :flat }, { w: 1, drawers: [220, 220], rail: 320, doors: 2, style: :glass }],
                                materials: { carcass: m[:oak], front: m[:walnut], hardware: m[:brass] }, name: 'Wardrobe W1')
          wd.transform!(Geom::Transformation.rotation(ORIGIN, Z_AXIS, 90.degrees)) # front faces +x, into the room
          wd.transform!(Geom::Transformation.translation(Procedural.pt([600, 400, 0])))
          facts[:wardrobe] = wd
          facts[:bed] = { cx: bed_cx, x0: bx0, x1: bx0 + bw, y0: by1 - bl, y1: by1 }
          facts[:room] = room
          # tag classes: the drawings show, hide and weight them (structure heavy, objects medium, finishes thin)
          classes = [[/\A(Wall |Window glass)/, 'STRUCTURE'], [/\A(Cornice|Recessed downlight)/, 'CEILING'], [/\AHerringbone/, 'FLOOR FINISH']]
          e.to_a.each do |x|
            next unless x.respond_to?(:name) && x.respond_to?(:layer=) && x.name != 'Ceiling slab'
            x.layer = Drawings.tag(model, classes.find { |re, _| x.name =~ re }&.last || 'FLOOR AND FF&E')
          end
        end
        facts
      end

      # Annotate and make the scenes; returns the sheet list for Drawings.sheets.
      def drawings(model, facts)
        Drawings.style!(model)
        e = model.entities
        tags = %w[A-101 plan, A-201 elevation, A-202 elevation, A-301 section, J-101 joinery].each_slice(2).map { |n, _| Drawings.tag(model, "DIM #{n}") }
        t_plan, t_ea, t_eb, t_sec, t_j = tags
        t_rcp = Drawings.tag(model, 'DIM A-102 rcp')
        t_det = Drawings.tag(model, 'DIM J-501 details')
        t_slab = Drawings.tag(model, 'CEILING SLAB')
        t_ffe = Drawings.tag(model, 'FLOOR AND FF&E')
        t_str, t_ceil, t_floor = ['STRUCTURE', 'CEILING', 'FLOOR FINISH'].map { |n| Drawings.tag(model, n) }
        cls = { 'obj' => [t_ffe, t_ceil], 'anno' => tags + [t_rcp, t_det] }
        dl = facts[:downlights]
        Drawings.dim_chain(e, [[0, -T, H - 50], [dl[0][0], -T, H - 50], [dl[1][0], -T, H - 50], [W, -T, H - 50]], [0, -500, 0], t_rcp)
        Drawings.dim_chain(e, [[W + T, 0, H - 50], [W + T, dl[0][1], H - 50], [W + T, dl[2][1], H - 50], [W + T, D, H - 50]], [500, 0, 0], t_rcp)
        b = facts[:bed]
        # plan: dimension chains (outside the walls), markers, labels
        Drawings.dim_chain(e, [[-T, -T, 1195], [W - 1300, -T, 1195], [W - 400, -T, 1195], [W + T, -T, 1195]], [0, -500, 0], t_plan)
        Drawings.dim_chain(e, [[W + T, -T, 1195], [W + T, (D - 1500) / 2, 1195], [W + T, (D + 1500) / 2, 1195], [W + T, D + T, 1195]], [500, 0, 0], t_plan)
        Drawings.dim_chain(e, [[-T, D + T, 1195], [b[:x0], D + T, 1195], [b[:x1], D + T, 1195], [W + T, D + T, 1195]], [0, 500, 0], t_plan)
        Drawings.dim_chain(e, [[-T, -T, 1195], [-T, 400, 1195], [-T, 2800, 1195], [-T, D + T, 1195]], [-500, 0, 0], t_plan)
        Drawings.elevation_marker(e, [1700, 750], 'N', 'A', t_plan)
        Drawings.elevation_marker(e, [1150, 750], 'W', 'B', t_plan)
        Drawings.section_marker(e, [W - 1000, -T - 400], [W - 1000, D + T + 400], [-1, 0, 0], 'A', t_plan)
        Drawings.door_swing(e, [W - 400, 0], 900, [-1, 0], [0, 1], t_plan)
        # elevation A (bed wall)
        Drawings.dim_chain(e, [[0, 1350, 0], [b[:x0] - 330 - 240, 1350, 0], [b[:cx] - 1350, 1350, 0], [b[:cx] + 1350, 1350, 0], [W, 1350, 0]], [0, 0, -350], t_ea)
        Drawings.dim_chain(e, [[W, 1350, 0], [W, 1350, 300], [W, 1350, 1300], [W, 1350, H - 96], [W, 1350, H]], [400, 0, 0], t_ea, overall: true)
        # elevation B (wardrobe wall)
        Drawings.dim_chain(e, [[1450, 0, 0], [1450, 400, 0], [1450, 1600, 0], [1450, 2800, 0], [1450, D, 0]], [0, 0, -350], t_eb)
        Drawings.dim_chain(e, [[1450, D, 0], [1450, D, 100], [1450, D, 2400], [1450, D, H]], [0, 400, 0], t_eb)
        # section A-A
        Drawings.dim_chain(e, [[W - 1050, -T, 0], [W - 1050, -T, 2100], [W - 1050, -T, H], [W - 1050, -T, H + 100]], [0, -500, 0], t_sec)
        # joinery sheet: front dims of the wardrobe
        Drawings.dim_chain(e, [[690, 400, 0], [690, 1600, 0], [690, 2800, 0]], [0, 0, -300], t_j)
        Drawings.dim_chain(e, [[690, 2800, 0], [690, 2800, 100], [690, 2800, 2400]], [0, 300, 0], t_j)
        # J-501 detail dimensions (wardrobe: carcass X 0..600 from the wall, shutters 600..618, side L at Y 400..418);
        # section-detail dims sit just behind the cut plane (y 700), on its kept side
        Drawings.dim_chain(e, [[600, 380, 1195], [618, 380, 1195]], [0, -30, 0], t_det)
        Drawings.dim_chain(e, [[660, 400, 1195], [660, 418, 1195]], [20, 0, 0], t_det)
        Drawings.dim_chain(e, [[0, 650, 1195], [12, 650, 1195], [18, 650, 1195]], [0, 20, 0], t_det)
        Drawings.dim_chain(e, [[640, 702, 0], [640, 702, 100], [640, 702, 118]], [20, 0, 0], t_det)
        Drawings.dim_chain(e, [[550, 702, 40], [600, 702, 40]], [0, 0, -20], t_det)
        Drawings.dim_chain(e, [[640, 702, 2382], [640, 702, 2400]], [20, 0, 0], t_det)
        all = tags + [t_rcp, t_slab, t_ffe, t_str, t_ceil, t_floor, t_det]
        pages = []
        pages << Drawings.scene_stack(model, 'A-101 Furnished plan', [W / 2, D / 2, 30000], [W / 2, D / 2, 0], [0, 1, 0], D + 2400, [0, 0, 1195], [0, 0, -1], [t_plan, t_slab, t_ffe, t_str, t_ceil, t_floor], all, cls)
        pages << Drawings.scene_stack(model, 'A-102 Reflected ceiling plan', [W / 2, D / 2, 30000], [W / 2, D / 2, 0], [0, 1, 0], D + 2400, [0, 0, H - 1], [0, 0, -1], [t_rcp, t_str, t_ceil], all, cls)
        pages << Drawings.scene_stack(model, 'A-201 Elevation A', [W / 2, -20000, H / 2], [W / 2, D, H / 2], [0, 0, 1], H + 1400, [0, 1300, 0], [0, 1, 0], [t_ea, t_slab, t_ffe, t_str, t_ceil, t_floor], all, cls)
        pages << Drawings.scene_stack(model, 'A-202 Elevation B', [20000, D / 2, H / 2], [0, D / 2, H / 2], [0, 0, 1], H + 1400, [1500, 0, 0], [-1, 0, 0], [t_eb, t_slab, t_ffe, t_str, t_ceil, t_floor], all, cls)
        pages << Drawings.scene_stack(model, 'A-301 Section A-A', [W + 20000, D / 2, H / 2], [0, D / 2, H / 2], [0, 0, 1], H + 1400, [W - 1000, 0, 0], [-1, 0, 0], [t_sec, t_slab, t_ffe, t_str, t_ceil, t_floor], all, cls)
        pages << Drawings.scene_stack(model, 'J-101 Wardrobe W1', [20000, 1600, 1300], [0, 1600, 1300], [0, 0, 1], 3100, [700, 0, 0], [-1, 0, 0], [t_j, t_slab, t_ffe, t_str, t_ceil, t_floor], all, cls)
        show_d = [t_det, t_slab, t_ffe, t_str, t_ceil, t_floor]
        dp = [[500, 515, :plan], [100, 515, :plan], [480, 135, :sec], [480, 2245, :sec]].each_with_index.map do |(x, y, kind), k|
          if kind == :plan
            Drawings.scene_stack(model, "J-501 detail #{k + 1}", [x, y, 30000], [x, y, 0], [0, 1, 0], 400, [0, 0, 1200], [0, 0, -1], show_d, all, cls)
          else
            Drawings.scene_stack(model, "J-501 detail #{k + 1}", [x, -20000, y], [x, D, y], [0, 0, 1], 400, [0, 700, 0], [0, 1, 0], show_d, all, cls)
          end
        end
        ep = [Drawings.scene_stack(model, 'E-101 Electrical layout', [W / 2, D / 2, 30000], [W / 2, D / 2, 0], [0, 1, 0], D + 2400, [0, 0, 1195], [0, 0, -1], [t_str, t_ffe], all, cls),
              Drawings.scene_stack(model, 'E-102 Lighting layout', [W / 2, D / 2, 30000], [W / 2, D / 2, 0], [0, 1, 0], D + 2400, [0, 0, H - 1], [0, 0, -1], [t_str, t_ceil], all, cls)]
        all.each { |t| t.visible = false }
        [t_slab, t_ffe, t_str, t_ceil, t_floor].each { |t| t.visible = true }
        rt = facts[:room].transformation
        patterns = [[/\AWall /, 'Brick Common Face'], [/\ACeiling slab/, 'Cast-in-place Concrete']]
        hatch = facts[:room].definition.entities.grep(Sketchup::Group).filter_map do |g|
          pat = patterns.find { |re, _| g.name =~ re }&.last
          [g, rt * g.transformation, pat] if pat
        end
        w_hatch = Casework.parts(facts[:wardrobe], rt * facts[:wardrobe].transformation).filter_map do |g, tr|
          board = g.get_attribute(Casework::PART, 'board').to_s
          pat = if board =~ /ply|HDHMR/i then 'Plywood'
                elsif board =~ /Aluminium/i then 'Aluminum'
                end
          [g, tr, pat] if pat
        end
        dv = lambda do |k, title, x, y, w_mm, h_mm, labels|
          pg = dp[k]
          { scene: pg.name, scale: 5, camera: pg.camera, cut: pg.get_attribute('architect_ai', 'cut'), hatch: hatch + w_hatch, stack: true,
            bounds: [x, y, w_mm / 127.0, h_mm / 127.0], labels: labels, caption: "#{k + 1}  #{title}  1:5" } # 127 mm of model per inch at 1:5
        end
        ext = [[-T, -T, 0], [W + T, D + T, H + 100]]
        model.entities.active_section_plane = nil
        cut = Casework.cut_list(facts[:wardrobe])
        sheets = [
          { number: 'A-101', title: 'Furnished floor plan', scene: pages[0].name, scale: 25, camera: pages[0].camera, cut: pages[0].get_attribute('architect_ai', 'cut'), hatch: hatch, stack: true, extent: ext,
            labels: [['WARDROBE W1, SEE J-101', [300, 1600, 1195]], ['KING BED 1830 x 1980', [b[:x0] + 300, b[:y0] + 1500, 1195]],
                     ['OAK HERRINGBONE 600 x 100', [W - 600, 900, 0]], ['TRAVERTINE NIGHTSTAND', [b[:x1] + 330, D - 320, 0]]] },
          { number: 'A-102', title: 'Reflected ceiling plan', scene: pages[1].name, scale: 25, camera: pages[1].camera, cut: pages[1].get_attribute('architect_ai', 'cut'), hatch: hatch, stack: true, extent: ext,
            labels: [['RECESSED DOWNLIGHT, 3000K, 7 W (TYP.)', [dl[3][0], dl[3][1], H]], ['GYPSUM CEILING, MATT WHITE, CH 2750', [W / 2, D / 2, H]],
                     ['COVE CORNICE 58 x 96', [W / 2, 40, H]]] },
          { number: 'A-201', title: 'Elevation A - bed wall', scene: pages[2].name, scale: 25, camera: pages[2].camera, cut: pages[2].get_attribute('architect_ai', 'cut'), hatch: hatch, stack: true, extent: ext,
            labels: [['FLUTED WALNUT PANEL, 30 MM REEDS', [b[:cx] + 900, D, 2100]], ['CHANNEL-TUFTED HEADBOARD, LINEN', [b[:cx] - 300, D, 1150]],
                     ['COVE CORNICE 58 x 96', [200, D, H - 40]], ['TRAVERTINE DRUM NIGHTSTAND', [b[:x1] + 330, D, 300]]] },
          { number: 'A-202', title: 'Elevation B - wardrobe wall', scene: pages[3].name, scale: 25, camera: pages[3].camera, cut: pages[3].get_attribute('architect_ai', 'cut'), hatch: hatch, stack: true, extent: ext,
            labels: [['WALNUT SHUTTERS, BRASS BAR PULLS', [600, 1000, 1500]], ['FLUTED GLASS SHUTTERS, ALUMINIUM FRAMES', [600, 2200, 1700]]] },
          { number: 'A-301', title: 'Section A-A', scene: pages[4].name, scale: 25, camera: pages[4].camera, cut: pages[4].get_attribute('architect_ai', 'cut'), hatch: hatch, stack: true },
          { number: 'J-101', title: 'Wardrobe W1 - joinery', scene: pages[5].name, scale: 20, camera: pages[5].camera, cut: pages[5].get_attribute('architect_ai', 'cut'), hatch: hatch, stack: true,
            notes: ['CUT LIST (from the model)'] + cut.group_by { |r| [r['board'], r['t']] }.map { |(bd, t), rs| "#{rs.size} x #{bd} #{t} mm, #{(rs.sum { |r| r['len'] * r['wid'] } / 1e6).round(2)} m2" } },
          { number: 'J-501', title: 'Wardrobe W1 - details', scale: 5,
            views: [dv.call(0, 'PLAN DETAIL: SIDE AND SHUTTER', 0.8, 0.9, 400, 370,
                            [['SIDE: 18 MM MR PLY, 1 MM EDGE BAND', [450, 409, 1200]], ['SHELF ON 5 MM PINS', [450, 560, 1000]],
                             ['SHUTTER: 18 MM MR PLY + LAMINATE', [609, 620, 1200]]]),
                    dv.call(1, 'PLAN DETAIL: BACK PANEL', 6.6, 0.9, 400, 370,
                            [['SIDE: 18 MM MR PLY', [200, 409, 1200]], ['MASONRY WALL, PLASTERED', [-60, 560, 1200]],
                             ['BACK: 6 MM HDHMR, 8 MM INTO SIDE GROOVE', [15, 640, 1200]]]),
                    dv.call(2, 'SECTION DETAIL: PLINTH AND BOTTOM', 0.8, 5.6, 440, 390,
                            [['BOTTOM: 18 MM MR PLY', [400, 700, 109]], ['SHUTTER OVERLAYS BOTTOM, 1 MM GAP', [609, 700, 250]],
                             ['PLINTH 100, RECESSED 50', [541, 700, 60]], ['OAK HERRINGBONE FLOOR, 15 MM', [350, 700, 8]]]),
                    dv.call(3, 'SECTION DETAIL: TOP AND SHUTTER', 6.6, 5.6, 440, 390,
                            [['TOP: 18 MM MR PLY', [400, 700, 2391]], ['SHUTTER OVERLAYS TOP, 1 MM GAP', [609, 700, 2300]]])] },
          services_sheet('E-101', 'Electrical layout', ep[0], hatch, electrical(facts),
                         [[:switch2, nil, '2-way light switch, 6 A', '1200 door, 750 bed'], [:circle, 'S', '6 A switched socket', '600 bed, 300 other'],
                          [:circle, 'U', 'USB A+C charging socket', '600'], [:circle, 'P', '16 A power socket (AC)', '2100'],
                          [:box, 'AC', 'Split AC indoor unit', '2300'], [:circle, 'TV', 'TV outlet', '1100'], [:circle, 'D', 'Data outlet (CAT6)', '1100']]),
          services_sheet('E-102', 'Lighting and switching layout', ep[1], hatch, lighting(facts),
                         [[:downlight, nil, 'Recessed downlight 3000K 7 W', 'ceiling'], [:lamp, nil, 'Table lamp on bedside socket', '-'],
                          [:switch2, nil, '2-way light switch', '1200 door, 750 bed'], [nil, :solid, 'Switching, lighting circuit', '-'],
                          [nil, :dashed, '2-way strapper', '-']], wiring: [%w[SW1 DL2], %w[DL2 DL1], %w[DL1 DL3], %w[DL3 DL4], ['SW2', 'DL3', true]])
        ]
        [schedule_sheet(model, facts, sheets)] + sheets
      end

      # Electrical points: [id, symbol, mark, [x, y, z] (wall point, mm), inward normal]. Door latch side switches,
      # bedside sockets and USB either side of the bed, TV wall opposite the bed, AC on the window wall.
      def electrical(facts)
        n_s, n_n, n_e = [0, 1], [0, -1], [-1, 0]
        [['SW1', :switch2, nil, [2750, 0, 1200], n_s], ['SW2', :switch2, nil, [650, D, 750], n_n],
         ['S1', :circle, 'S', [900, D, 600], n_n], ['U1', :circle, 'U', [1180, D, 600], n_n],
         ['U2', :circle, 'U', [3420, D, 600], n_n], ['S2', :circle, 'S', [3700, D, 600], n_n],
         ['S3', :circle, 'S', [1800, 0, 300], n_s], ['TV1', :circle, 'TV', [2050, 0, 1100], n_s], ['D1', :circle, 'D', [2300, 0, 1100], n_s],
         ['S5', :circle, 'S', [4000, 0, 300], n_s], ['AC1', :box, 'AC', [W, 2950, 2300], n_e], ['P1', :circle, 'P', [W, 3300, 2100], n_e]]
      end

      # Lighting points read from the model's facts: the four downlights, the two table lamps, the two 2-way switches.
      def lighting(facts)
        b = facts[:bed]
        facts[:downlights].each_with_index.map { |(x, y), i| ["DL#{i + 1}", :downlight, nil, [x, y, H], nil] } +
          [['L1', :lamp, nil, [b[:x0] - 330, D - 320, H], nil], ['L2', :lamp, nil, [b[:x1] + 330, D - 320, H], nil]] +
          electrical(facts).select { |s| s[1] == :switch2 }
      end

      # A services sheet: the plan or RCP underlay shifted right, the legend at the left.
      def services_sheet(number, title, pg, hatch, items, legend, wiring: nil)
        { number: number, title: title, scene: pg.name, scale: 25, camera: pg.camera, cut: pg.get_attribute('architect_ai', 'cut'), hatch: hatch,
          stack: true, bounds: [3.6, 0.6, 8.6, 9.6], services: items, wiring: wiring, legend: legend,
          notes: ['Heights AFFL to the centre of the box.', 'Ratings as marked; final circuiting', 'by the licensed electrician.'] }
      end

      # G-001: sheet index, door and window schedule, furniture and joinery schedule - every size measured from the
      # model (bounds of the named groups), never typed.
      def schedule_sheet(model, facts, sheets)
        room = facts[:room]
        ents = room.definition.entities
        size = ->(g) { b = g.bounds; [b.width, b.height].max_by(2, &:itself).map { |v| v.to_mm.round } + [b.depth.to_mm.round] }
        index = [['G-001', 'Sheet index and schedules', 'NTS']] + sheets.map { |s| [s[:number], s[:title], s[:scale] ? "1:#{s[:scale]}" : 'NTS'] }
        win = ents.grep(Sketchup::Group).find { |g| g.name == 'Window glass' }
        ws = win ? size.call(win) : [0, 0, 0]
        openings = [['D1', 'Door', 'Flush walnut leaf, hinged, opens in', '900 x 2100', 'S wall'],
                    ['W1', 'Window', 'Fixed clear glazing, sill 900', "#{ws[0]} x #{ws[2]}", 'E wall']]
        groups = ents.to_a.select { |x| x.is_a?(Sketchup::Group) || x.is_a?(Sketchup::ComponentInstance) }
        pick = { 'Wardrobe W1' => ['J1', 'Wardrobe, 2 bays, walnut + fluted glass, see J-101'], 'Bed base' => ['F1', 'Upholstered king bed base'],
                 'Nightstand' => ['F2', 'Travertine drum nightstand'], 'Table lamp' => ['L1', 'Brass table lamp'],
                 'Recessed downlight' => ['L2', 'Recessed downlight 3000K 7 W'] }
        furn = pick.map do |name, (code, desc)|
          gs = groups.select { |g| g.name == name || (g.respond_to?(:definition) && g.definition.name == name) }
          next nil if gs.empty?
          s = size.call(gs.first)
          [code, desc, gs.size.to_s, "#{s[0]} x #{s[1]} x #{s[2]}"]
        end.compact
        { number: 'G-001', title: 'Sheet index and schedules',
          tables: [{ title: 'Sheet index', header: %w[No. Title Scale], rows: index, widths: [1.0, 4.2, 1.0] },
                   { title: 'Door and window schedule', header: ['Mark', 'Type', 'Description', 'Size (W x H)', 'Location'], rows: openings, widths: [0.7, 0.9, 3.6, 1.4, 1.1] },
                   { title: 'Furniture, joinery and lighting schedule', header: ['Code', 'Description', 'Qty', 'Size W x D x H (mm)'], rows: furn, widths: [0.7, 4.6, 0.6, 2.0] }] }
      end
    end
  end
end
