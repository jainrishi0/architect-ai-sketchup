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
          box(W, D, 100).translate(0, 0, H).to_group(e, material: m[:white], name: 'Ceiling slab', smooth: false)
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
        end
        facts
      end

      # Annotate and make the scenes; returns the sheet list for Drawings.sheets.
      def drawings(model, facts)
        Drawings.style!(model)
        e = model.entities
        tags = %w[A-101 plan, A-201 elevation, A-202 elevation, A-301 section, J-101 joinery].each_slice(2).map { |n, _| Drawings.tag(model, "DIM #{n}") }
        t_plan, t_ea, t_eb, t_sec, t_j = tags
        b = facts[:bed]
        # plan: dimension chains (outside the walls), markers, labels
        Drawings.dim_chain(e, [[-T, -T, 1195], [W - 1300, -T, 1195], [W - 400, -T, 1195], [W + T, -T, 1195]], [0, -500, 0], t_plan)
        Drawings.dim_chain(e, [[W + T, -T, 1195], [W + T, (D - 1500) / 2, 1195], [W + T, (D + 1500) / 2, 1195], [W + T, D + T, 1195]], [500, 0, 0], t_plan)
        Drawings.dim_chain(e, [[-T, D + T, 1195], [b[:x0], D + T, 1195], [b[:x1], D + T, 1195], [W + T, D + T, 1195]], [0, 500, 0], t_plan)
        Drawings.dim_chain(e, [[-T, -T, 1195], [-T, 400, 1195], [-T, 2800, 1195], [-T, D + T, 1195]], [-500, 0, 0], t_plan)
        Drawings.elevation_marker(e, [1700, 750], 'N', 'A', t_plan)
        Drawings.elevation_marker(e, [1150, 750], 'W', 'B', t_plan)
        Drawings.section_marker(e, [W - 1000, -T - 400], [W - 1000, D + T + 400], [-1, 0, 0], 'A', t_plan)
        Drawings.label(e, 'WARDROBE W1 (SEE J-101)', [300, 1600, 1195], [-700, -1100, 0], t_plan)
        Drawings.label(e, 'KING BED 1830 x 1980', [b[:x0] + 300, b[:y0] + 1500, 1195], [-1300, 900, 0], t_plan)
        Drawings.label(e, 'OAK HERRINGBONE 600 x 100', [W - 500, 1300, 1195], [800, -700, 0], t_plan)
        Drawings.door_swing(e, [W - 400, 0], 900, [-1, 0], [0, 1], t_plan)
        # elevation A (bed wall)
        Drawings.dim_chain(e, [[0, 1350, 0], [b[:x0] - 330 - 240, 1350, 0], [b[:cx] - 1350, 1350, 0], [b[:cx] + 1350, 1350, 0], [W, 1350, 0]], [0, 0, -350], t_ea)
        Drawings.dim_chain(e, [[W, 1350, 0], [W, 1350, 300], [W, 1350, 1300], [W, 1350, H - 96], [W, 1350, H]], [400, 0, 0], t_ea, overall: true)
        Drawings.label(e, 'FLUTED WALNUT PANEL, 30 MM REEDS', [b[:cx] + 900, 1350, 2100], [1400, 0, 1100], t_ea)
        Drawings.label(e, 'CHANNEL-TUFTED HEADBOARD, LINEN', [b[:cx] - 300, 1350, 1150], [-600, 0, 2100], t_ea)
        Drawings.label(e, 'COVE CORNICE 58 x 96', [700, 1350, H - 40], [-200, 0, 700], t_ea)
        Drawings.label(e, 'TRAVERTINE DRUM NIGHTSTAND', [b[:x1] + 330, 1350, 400], [1300, 0, -900], t_ea)
        # elevation B (wardrobe wall)
        Drawings.dim_chain(e, [[1450, 0, 0], [1450, 400, 0], [1450, 1600, 0], [1450, 2800, 0], [1450, D, 0]], [0, 0, -350], t_eb)
        Drawings.dim_chain(e, [[1450, D, 0], [1450, D, 100], [1450, D, 2400], [1450, D, H]], [0, 400, 0], t_eb)
        Drawings.label(e, 'WALNUT SHUTTERS, BRASS BAR PULLS', [1450, 1000, 1500], [0, -500, 900], t_eb)
        Drawings.label(e, 'FLUTED GLASS SHUTTERS IN ALUMINIUM FRAMES', [1450, 2200, 1700], [0, 300, 900], t_eb)
        # section A-A
        Drawings.dim_chain(e, [[W - 1050, -T, 0], [W - 1050, -T, 2100], [W - 1050, -T, H], [W - 1050, -T, H + 100]], [0, -500, 0], t_sec)
        # joinery sheet: front dims of the wardrobe
        Drawings.dim_chain(e, [[690, 400, 0], [690, 1600, 0], [690, 2800, 0]], [0, 0, -300], t_j)
        Drawings.dim_chain(e, [[690, 2800, 0], [690, 2800, 100], [690, 2800, 2400]], [0, 300, 0], t_j)
        all = tags
        pages = []
        pages << Drawings.scene(model, 'A-101 Furnished plan', [W / 2, D / 2, 30000], [W / 2, D / 2, 0], [0, 1, 0], D + 2400, [0, 0, 1195], [0, 0, -1], [t_plan], all)
        pages << Drawings.scene(model, 'A-201 Elevation A', [W / 2, -20000, H / 2], [W / 2, D, H / 2], [0, 0, 1], H + 1400, [0, 1300, 0], [0, 1, 0], [t_ea], all)
        pages << Drawings.scene(model, 'A-202 Elevation B', [20000, D / 2, H / 2], [0, D / 2, H / 2], [0, 0, 1], H + 1400, [1500, 0, 0], [-1, 0, 0], [t_eb], all)
        pages << Drawings.scene(model, 'A-301 Section A-A', [W + 20000, D / 2, H / 2], [0, D / 2, H / 2], [0, 0, 1], H + 1400, [W - 1000, 0, 0], [-1, 0, 0], [t_sec], all)
        pages << Drawings.scene(model, 'J-101 Wardrobe W1', [20000, 1600, 1300], [0, 1600, 1300], [0, 0, 1], 3100, [700, 0, 0], [-1, 0, 0], [t_j], all)
        all.each { |t| t.visible = false }
        model.entities.active_section_plane = nil
        cut = Casework.cut_list(facts[:wardrobe])
        [
          { number: 'A-101', title: 'Furnished floor plan', scene: pages[0].name, scale: 25 },
          { number: 'A-201', title: 'Elevation A - bed wall', scene: pages[1].name, scale: 25 },
          { number: 'A-202', title: 'Elevation B - wardrobe wall', scene: pages[2].name, scale: 25 },
          { number: 'A-301', title: 'Section A-A', scene: pages[3].name, scale: 25 },
          { number: 'J-101', title: 'Wardrobe W1 - joinery', scene: pages[4].name, scale: 20,
            notes: ['CUT LIST (from the model)'] + cut.group_by { |r| [r['board'], r['t']] }.map { |(bd, t), rs| "#{rs.size} x #{bd} #{t} mm, #{(rs.sum { |r| r['len'] * r['wid'] } / 1e6).round(2)} m2" } }
        ]
      end
    end
  end
end
