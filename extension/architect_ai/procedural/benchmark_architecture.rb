# Architect AI Procedural Design Engine - benchmark E: complex architecture. A two-storey RC frame building with a
# roof terrace, built only with the engine: frame (columns, beams, slabs with stair wells), infill walls with windows
# and a door, a stacked dog-leg stair to the roof, handrails and glass guards, a curtain-wall south facade with fins,
# a parapet, a stair head room and a pergola. Checked (frame rules of thumb, stair geometry, headroom by ray casting,
# guards, facade) and documented (schedules, two plans, elevation, two sections, details) and rendered (daylight).
module ArchitectAI
  module Procedural
    module BenchmarkArchitecture
      module_function

      XS = [0.0, 4500.0, 9000.0, 13_500.0].freeze
      YS = [0.0, 4000.0, 8000.0].freeze
      L1, L2 = 3300.0, 6600.0
      STAIR = [9755.0, 4300.0].freeze # flight 1 start: its half landing (2430 + 1200) bears on the east wall at 13385
      WELL = [9755.0, 4300.0, 13_385.0, 6600.0].freeze
      # first floor: the slab stays 200 under the foot of the upper flight 1; the roof well is the full rectangle
      OPENINGS = { 3300.0 => [[9955.0, 4300.0, 13_385.0, 5500.0], [9755.0, 5500.0, 13_385.0, 6600.0]], 6600.0 => [[9755.0, 4300.0, 13_385.0, 6600.0]] }.freeze
      HEAD = [8425.0, 4000.0, 13_650.0, 7420.0].freeze # stair head room on the roof (outer); its east wall stands on the east edge
      ENTRY_Y = [1500.0, 2500.0].freeze # west wall door

      def mat(model, name, rgb, alpha = nil) = Benchmark.mat(model, name, rgb, alpha)

      def box(ents, *a) = Structure.box(ents, *a)

      def build(model)
        m = { concrete: mat(model, 'EA concrete', [176, 172, 166]), wall: mat(model, 'EA wall paint', [226, 220, 208]), alu: mat(model, 'EA aluminium dark', [70, 72, 76]),
              glass: mat(model, 'EA glass', [170, 196, 206], 0.35), spandrel: mat(model, 'EA spandrel steel', [86, 88, 92]), tread: mat(model, 'EA oak tread', [176, 136, 94]),
              steel: mat(model, 'EA black steel', [44, 44, 46]), timber: mat(model, 'EA timber pergola', [150, 112, 76]), coping: mat(model, 'EA stone coping', [200, 194, 182]),
              floor: mat(model, 'EA stone floor', [190, 184, 172]), door: mat(model, 'EA oak door', [150, 112, 76]) }
        f = {}
        Procedural.operation('Benchmark architecture', model) do |ents|
          root = ents.add_group
          root.name = 'Benchmark building'
          e = root.entities
          x0, x1, y0, y1 = XS.first - 150, XS.last + 150, YS.first - 150, YS.last + 150
          box(e, x0, y0, -150, x1, y1, 0, m[:floor], 'Ground slab')
          site = box(e, -10_000, -14_000, -175, 24_000, 18_000, -150, mat(model, 'EA site grass', [104, 128, 76]), 'Site ground')
          f[:frame], f[:frame_facts] = Structure.frame(e, XS, YS, [L1, L2], openings: OPENINGS, materials: { concrete: m[:concrete] })
          # infill walls between the columns on the north, west and east grid lines (230, to the beam soffits)
          walls = []
          [[0, L1 - 450], [L1, L2 - 450]].each do |za, zb|
            XS.each_cons(2) { |a, c| walls << box(e, a + 150, YS.last - 115, za, c - 150, YS.last + 115, zb, m[:wall], 'Wall N') }
            [XS.first, XS.last].each { |x| YS.each_cons(2) { |a, c| walls << box(e, x - 115, a + 150, za, x + 115, c - 150, zb, m[:wall], x.zero? ? 'Wall W' : 'Wall E') } }
          end
          f[:windows] = []
          [[1500, 3000], [6000, 7500]].product([[900, 2100], [L1 + 900, L1 + 2100]]).each do |(wx0, wx1), (wz0, wz1)|
            i = walls.index { |w| w.name == 'Wall N' && w.bounds.min.x.to_mm <= wx0 && w.bounds.max.x.to_mm >= wx1 && w.bounds.min.z.to_mm <= wz0 && w.bounds.max.z.to_mm >= wz1 }
            walls[i] = Modify.boolean(:subtract, walls[i], box(e, wx0, YS.last - 130, wz0, wx1, YS.last + 130, wz1, nil, 'cut'))
            f[:windows] << box(e, wx0, YS.last - 5, wz0, wx1, YS.last + 5, wz1, m[:glass], 'Window glass')
          end
          i = walls.index { |w| w.name == 'Wall W' && w.bounds.min.y.to_mm <= ENTRY_Y[0] && w.bounds.max.y.to_mm >= ENTRY_Y[1] && w.bounds.min.z.to_mm < 10 }
          walls[i] = Modify.boolean(:subtract, walls[i], box(e, -125, ENTRY_Y[0], 0, 125, ENTRY_Y[1], 2100, nil, 'cut'))
          dg, = Architecture.door(e, 0, 0, width: ENTRY_Y[1] - ENTRY_Y[0], height: 2100, wall_t: 230, materials: { frame: m[:door], leaf: m[:door], hardware: m[:steel] })
          dg.transform!(Geom::Transformation.translation(Procedural.pt([115, ENTRY_Y[1], 0])) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, -90.degrees))
          f[:walls] = walls
          # stair: two stacked dog-legs, ground to first, first to roof; handrails on the inner sides
          sm = { tread: m[:tread], stringer: m[:steel], landing: m[:concrete] }
          f[:stairs] = [0.0, L1].map { |z0| Structure.dogleg(e, *STAIR, z0, L1, materials: sm) }
          # every open side: handrails (900) on both sides of each flight, guards (1070) on the landings' open edges
          rm = { rail: m[:tread], baluster: m[:steel] }
          f[:rails] = f[:stairs].flat_map do |_, sf|
            r = sf[:flights][0]['riser_mm']
            xs, xe, xl = STAIR[0], STAIR[0] + sf[:run_mm], STAIR[0] + sf[:run_mm] + sf[:landing_depth]
            z0, zh = sf[:lines][0][2], sf[:lines][0][2] + L1 / 2
            ys, yn = STAIR[1] + 30, STAIR[1] + 2 * sf[:width] + sf[:gap] - 30
            yi1, yi2 = STAIR[1] + sf[:width] - 30, STAIR[1] + sf[:width] + sf[:gap] + 30
            [[[[xs, yi1, z0 + r], [xe, yi1, zh]], 900, :handrail], [[[xs, ys, z0 + r], [xe, ys, zh]], 900, :handrail],
             [[[xe, yi2, zh + r], [xs, yi2, z0 + L1]], 900, :handrail], [[[xe, yn, zh + r], [xs, yn, z0 + L1]], 900, :handrail],
             [[[xe, ys, zh], [xl - 30, ys, zh]], 1070, :guard], [[[xe, yn, zh], [xl - 30, yn, zh]], 1070, :guard]].map do |path, hgt, kind|
              g, rf = Architecture.railing(e, path, height: hgt, materials: rm)
              { g: g, facts: rf, z: path.first[2], kind: kind }
            end
          end
          # glass guards on the open edges of both wells (on the slab, 30 back from the edge)
          f[:guards] = [L1, L2].flat_map do |z|
            sx = z == L1 ? WELL[0] + 200 : WELL[0]
            runs = [[[WELL[0], WELL[3] + 30, z], [WELL[2], WELL[3] + 30, z]], [[WELL[2], WELL[1] - 30, z], [sx, WELL[1] - 30, z]]]
            runs << [[WELL[0] - 30, WELL[1] - 30, z], [WELL[0] - 30, WELL[1] + 1200, z]] if z == L2 # roof: nothing leaves here, the edge is guarded
            runs.map { |path| Structure.glass_balustrade(e, path, materials: m) + [z] }
          end
          # south facade: curtain wall over the frame, spandrel bands over each slab edge and the parapet
          f[:facade], f[:facade_facts] = Structure.curtain_wall(e, x0, x1, y0 - 50, 0, L2 + 1100, bands: [[L1 - 600, L1 + 100], [L2 - 600, L2 + 1100]], fin: 300,
                                                                materials: { alu: m[:alu], glass: m[:glass], spandrel: m[:spandrel] })
          f[:parapet], f[:parapet_facts] = Structure.parapet(e, x0, y0, x1, y1, L2, materials: { wall: m[:wall], coping: m[:coping] })
          pe = f[:parapet].entities # the head room's east wall replaces that stretch of parapet
          pe.grep(Sketchup::Group).select { |g| g.bounds.min.x.to_mm > HEAD[2] - 400 }.each do |g|
            Modify.boolean(:subtract, g, box(pe, HEAD[2] - 300, HEAD[1], L2 - 10, HEAD[2] + 100, HEAD[3], L2 + 1200, nil, 'cut'))
          end
          # stair head room on the roof: walls round the well and the arrival, a door to the terrace, its own slab
          hx0, hy0, hx1, hy1 = HEAD
          hz = L2 + 2550
          head = [[hx0, hy0, hx1, hy0 + 230], [hx0, hy1 - 230, hx1, hy1], [hx0, hy0 + 230, hx0 + 230, hy1 - 230], [hx1 - 230, hy0 + 230, hx1, hy1 - 230]]
                 .map { |a, b, c, d| box(e, a, b, L2, c, d, hz, m[:wall], 'Head room wall') }
          head[0] = Modify.boolean(:subtract, head[0], box(e, hx0 + 330, hy0 - 10, L2, hx0 + 1230, hy0 + 240, L2 + 2100, nil, 'cut'))
          f[:head_slab] = box(e, hx0, hy0, hz, hx1, hy1, hz + 150, m[:concrete], 'Head room slab')
          f[:head] = head
          f[:pergola], f[:pergola_facts] = Structure.pergola(e, 600, 600, 3900, 3400, L2, materials: { timber: m[:timber] })
          f[:root] = root
          classes = [[/\A(Wall |Window |Door |Curtain wall|Parapet|Head room|RC frame|Ground slab)/, 'STRUCTURE'], [/\AFloor/, 'FLOOR FINISH'], [/\ASite/, 'SITE']]
          e.to_a.each do |x|
            next unless x.respond_to?(:name) && x.respond_to?(:layer=)
            x.layer = Drawings.tag(model, classes.find { |re, _| x.name =~ re }&.last || 'FLOOR AND FF&E')
          end
        end
        f
      end

      # Headroom along every flight, measured in the model: rays straight up from 1 mm above each tread, at its nosing and
      # at its centre on the walking line, to the first thing they hit (stair, landing, slab, beam or head-room slab). A
      # ray that hits nothing is -1 (a fail): every tread here has a floor or roof over it.
      def headroom(model, f)
        f[:stairs].flat_map do |_, sf|
          sf[:lines].each_with_index.flat_map do |((ax, ay), (bx, by), za, zb), k|
            fl = sf[:flights][k]
            n = fl['treads']
            (0...n).flat_map do |i|
              z = za + (i + 1) * fl['riser_mm']
              [(i + 0.05) / n, (i + 0.5) / n].map do |t|
                hit = model.raytest([Procedural.pt([ax + (bx - ax) * t, ay + (by - ay) * t, z + 1]), Z_AXIS])
                hit ? hit[0].z.to_mm - z : -1.0
              end
            end
          end
        end
      end

      # Rules measured on the model: frame sizes against rules of thumb and IS 13920 minimums, the stair against NBC
      # 2016 (residential) and IBC figures, headroom (rays), guards, the facade's spandrels over the slab edges.
      def checks(model, f)
        ff = f[:frame_facts]
        b, d = ff['beam_mm']
        fl = f[:stairs].flat_map { |_, sf| sf[:flights] }
        land = f[:stairs].map { |_, sf| sf[:landing_depth] - sf[:width] }
        hr = headroom(model, f)
        # heights measured from the geometry: a rail's centre line is its handrail's underside + 25; a glass guard's top
        # is its cap rail's top; the parapet's top is the highest coping
        rail_h = lambda do |r|
          hr_ = r[:g].entities.grep(Sketchup::Group).find { |x| x.name == 'Handrail' }
          hr_.bounds.min.z.to_mm + 25 - r[:z]
        end
        hand = f[:rails].select { |r| r[:kind] == :handrail }
        lguard = f[:rails].select { |r| r[:kind] == :guard }
        glass_h = f[:guards].map { |g, _, z| g.entities.grep(Sketchup::Group).find { |x| x.name == 'Cap rail' }.bounds.max.z.to_mm - z }
        para_h = f[:parapet].entities.grep(Sketchup::Group).select { |x| x.name == 'Coping' }.map { |x| x.bounds.max.z.to_mm }.max - L2
        sides = f[:stairs].map { |g, _| f[:rails].count { |r| r[:z] >= g.bounds.min.z.to_mm - 1 && r[:z] <= g.bounds.max.z.to_mm } }
        bands = f[:facade_facts]['bands']
        covered = [L1, L2].map { |z| bands.any? { |lo, hi| lo <= z - d && hi >= z } }
        full = (XS.last - XS.first + 300) * (YS.last - YS.first + 300) * ff['slab_mm'] / 1e9
        well = f[:frame_facts][:slabs].zip([L1, L2]).map do |s, lv|
          hole = OPENINGS[lv].sum { |a, b, c, d| (c - a) * (d - b) } * ff['slab_mm'] / 1e9
          (s.volume.to_f * (0.0254**3) - (full - hole)).abs
        end
        rows = [['Column size', [ff['column_mm']], 300, nil, 'IS 13920: 300 minimum'],
                ['Beam width', [b], 200, nil, 'IS 13920: 200 minimum'],
                ['Beam span / depth', [ff['max_span_mm'] / d.to_f], 0, 12, 'Rule of thumb: depth >= span / 12'],
                ['Slab thickness / span', [ff['slab_mm'] / (ff['max_span_mm'] / 30.0)], 1.0, nil, 'Rule of thumb: span / 30'],
                ['Stair wells cut from the slabs (m3 off)', well, 0, 0.001, 'Slab less its openings'],
                ['Riser', fl.map { |x| x['riser_mm'] }, 0, 190, 'NBC 2016 residential: 190 max'],
                ['Going', fl.map { |x| x['going_mm'] }, 250, nil, 'NBC 2016 residential: 250 min'],
                ['2R + G', fl.map { |x| x['two_r_plus_g'] }, 550, 700, 'Blondel rule of thumb'],
                ['Landing depth beyond the flight width', land, 0, nil, 'Landing at least the stair width'],
                ['Headroom over the treads (rays)', [hr.min], 2200, nil, 'NBC 2016: 2.2 m'],
                ['Open sides guarded per dog-leg (4 flight sides, 2 landing edges)', sides, 6, 6, 'Every drop of more than 30 in'],
                ['Handrail height (measured)', hand.map { |r| rail_h.call(r) }, 864, 965, 'IBC 1014.2: 34-38 in'],
                ['Baluster clear gaps', f[:rails].map { |r| r[:facts]['max_clear_gap_mm'] }, 0, 100, 'IBC 1015.4: 4 in sphere'],
                ['Guard height, landings and wells (measured)', lguard.map { |r| rail_h.call(r) } + glass_h, 1067, nil, 'IBC 1015.3: 42 in'],
                ['Parapet height (measured)', [para_h], 1067, nil, 'IBC 1015.3: 42 in'],
                ['Spandrels over the slab edges', covered.map { |c| c ? 1 : 0 }, 1, nil, 'Beam and slab edge behind opaque panels'],
                ['Facade glazed ratio', [f[:facade_facts]['glazed_ratio']], 0.4, 0.8, 'Design target']]
        rows.map do |rule, v, lo, hi, src|
          ok = v.all? { |x| x >= lo - 1e-6 && (hi.nil? || x <= hi + 1e-6) }
          [rule, v.map { |x| x.abs < 20 ? x.round(3) : x.round }.uniq.join(' / '), hi ? "#{lo}-#{hi}" : ">= #{lo}", src, ok ? 'PASS' : 'FAIL']
        end
      end

      def drawings(model, f)
        rows = checks(model, f) # before any tag or section plane changes what the rays can hit
        Drawings.style!(model)
        e = model.entities
        tp1, tp2, tel, ts1, ts2, tdt = ['E-101 plan', 'E-102 plan', 'E-201 elevation', 'E-301 section', 'E-302 section', 'E-501 details'].map { |n| Drawings.tag(model, "DIM #{n}") }
        t_ffe, t_str, t_floor = Drawings.tag(model, 'FLOOR AND FF&E'), Drawings.tag(model, 'STRUCTURE'), Drawings.tag(model, 'FLOOR FINISH')
        tags = [tp1, tp2, tel, ts1, ts2, tdt]
        t_site = Drawings.tag(model, 'SITE') # the site ground: renders only, never on a drawing
        cls = { 'obj' => [t_ffe], 'anno' => tags }
        x0, x1, y0, y1 = XS.first - 150, XS.last + 150, YS.first - 150, YS.last + 150
        [[tp1, 1195], [tp2, L1 + 1195]].each do |t, z|
          Drawings.dim_chain(e, XS.map { |x| [x, y1 + 300, z] }, [0, 500, 0], t)
          Drawings.dim_chain(e, YS.map { |y| [x1 + 300, y, z] }, [500, 0, 0], t)
          Drawings.dim_chain(e, [[WELL[0], WELL[1], z], [WELL[2], WELL[1], z]], [0, -350, 0], t)
          Drawings.dim_chain(e, [[WELL[0] - 100, WELL[1], z], [WELL[0] - 100, WELL[1] + 1100, z], [WELL[0] - 100, WELL[1] + 1200, z], [WELL[0] - 100, WELL[3], z]], [-300, 0, 0], t, overall: false)
        end
        Drawings.dim_chain(e, [[x0 - 300, y0, 1195], [x0 - 300, ENTRY_Y[0], 1195], [x0 - 300, ENTRY_Y[1], 1195]], [-500, 0, 0], tp1, overall: false)
        ye = y0 - 1500
        Drawings.dim_chain(e, [0, L1, L2, L2 + 1100, L2 + 2700].map { |z| [x1 + 300, ye, z] }, [500, 0, 0], tel, overall: false)
        Drawings.dim_chain(e, [[x0, ye, -300], [x1, ye, -300]], [0, 0, -400], tel)
        ys = STAIR[1] + 550
        sf = f[:stairs][0][1]
        Drawings.dim_chain(e, [[STAIR[0], ys, -400], [STAIR[0] + sf[:run_mm], ys, -400], [STAIR[0] + sf[:run_mm] + sf[:landing_depth], ys, -400]], [0, 0, -300], ts1, overall: false)
        Drawings.dim_chain(e, [0, L1 / 2, L1, L1 * 1.5, L2, L2 + 2550].map { |z| [x1 + 300, ys, z] }, [500, 0, 0], ts1, overall: false)
        xb = 6750
        Drawings.dim_chain(e, [[xb, y0, -400], [xb, YS[1], -400], [xb, y1, -400]], [0, 0, -300], ts2)
        Drawings.dim_chain(e, [0, L1 - 450, L1 - 150, L1, L2 - 450, L2 - 150, L2, L2 + 1100].map { |z| [xb, y0 - 900, z] }, [0, -400, 0], ts2, overall: false)
        Drawings.dim_chain(e, [[xb, y0 - 50, L1 + 250], [xb, y0 - 200, L1 + 250], [xb, y0 - 500, L1 + 250]], [0, 0, 60], tdt, overall: false) # mullion 150, fin 300
        Drawings.dim_chain(e, [[xb, y0 + 300, L1 - 600], [xb, y0 + 300, L1 + 100]], [0, 60, 0], tdt)                                         # spandrel band
        Drawings.dim_chain(e, [[xb, y1 - 230, L2 + 1150], [xb, y1, L2 + 1150]], [0, 0, 60], tdt)                                              # parapet 230
        Drawings.dim_chain(e, [[xb, y1 + 120, L2], [xb, y1 + 120, L2 + 1050], [xb, y1 + 120, L2 + 1100]], [0, 60, 0], tdt, overall: false)
        all = tags + [t_ffe, t_str, t_floor, t_site]
        base = [t_ffe, t_str, t_floor]
        h = L2 + 3000
        pages = [
          Drawings.scene_stack(model, 'E-101 Ground floor plan', [6750, 4000, 40000], [6750, 4000, 0], [0, 1, 0], 11_000, [0, 0, 1195], [0, 0, -1], [tp1] + base, all, cls),
          Drawings.scene_stack(model, 'E-102 First floor plan', [6750, 4000, 40000], [6750, 4000, 0], [0, 1, 0], 11_000, [0, 0, L1 + 1195], [0, 0, -1], [tp2] + base, all, cls),
          Drawings.scene_stack(model, 'E-201 South elevation', [6750, -30000, h / 2], [6750, 8000, h / 2], [0, 0, 1], h + 2000, [0, ye + 100, 0], [0, 1, 0], [tel] + base, all, cls),
          Drawings.scene_stack(model, 'E-301 Section A-A, stair', [6750, -30000, h / 2], [6750, 8000, h / 2], [0, 0, 1], h + 2000, [0, ys, 0], [0, 1, 0], [ts1] + base, all, cls),
          Drawings.scene_stack(model, 'E-302 Section B-B', [40000, 4000, h / 2], [0, 4000, h / 2], [0, 0, 1], h + 2000, [xb, 0, 0], [-1, 0, 0], [ts2] + base, all, cls)
        ]
        dp = [[y0 - 280, L1 - 50], [y1 - 100, L2 + 900], [STAIR[0] + sf[:run_mm] + 300, L1 / 2]].each_with_index.map do |(a, zz), k|
          if k < 2
            Drawings.scene_stack(model, "E-501 detail #{k + 1}", [xb + 20000, a, zz], [0, a, zz], [0, 0, 1], 800, [xb, 0, 0], [-1, 0, 0], [tdt] + base, all, cls)
          else
            Drawings.scene_stack(model, "E-501 detail #{k + 1}", [a, -20000, zz], [a, 8000, zz], [0, 0, 1], 800, [0, ys, 0], [0, 1, 0], [tdt] + base, all, cls)
          end
        end
        all.each { |t| t.visible = false }
        base.each { |t| t.visible = true }
        model.entities.active_section_plane = nil
        rt = f[:root].transformation
        conc = f[:frame].entities.grep(Sketchup::Group).map { |g| [g, rt * f[:frame].transformation * g.transformation, 'Cast-in-place Concrete'] }
        brick = (f[:walls] + f[:head]).map { |g| [g, rt * g.transformation, 'Brick Common Face'] } +
                f[:parapet].entities.grep(Sketchup::Group).select { |g| g.name == 'Parapet wall' }.map { |g| [g, rt * f[:parapet].transformation * g.transformation, 'Brick Common Face'] }
        ground = f[:root].definition.entities.grep(Sketchup::Group).select { |g| g.name =~ /Ground slab|Head room slab/ }.map { |g| [g, rt * g.transformation, 'Cast-in-place Concrete'] }
        alu = f[:facade].entities.grep(Sketchup::Group).select { |g| g.name =~ /Mullion|Fin|Transom/ }.map { |g| [g, rt * f[:facade].transformation * g.transformation, 'Aluminum'] }
        land = f[:stairs].flat_map { |g, sf| [sf[:landing], sf[:landing_foot]].map { |x| [x, rt * g.transformation * x.transformation, 'Cast-in-place Concrete'] } }
        hatch = conc + brick + ground + land
        ext = [[x0, y0 - 500, -150], [x1, y1, L2 + 2700]]
        sv = lambda do |pg, number, title, scale, labels|
          { number: number, title: title, scene: pg.name, scale: scale, camera: pg.camera, cut: pg.get_attribute('architect_ai', 'cut'), hatch: hatch, stack: true, extent: ext, labels: labels }
        end
        dv = lambda do |k, title, x, y, labels|
          pg = dp[k]
          { scene: pg.name, scale: 10, camera: pg.camera, cut: pg.get_attribute('architect_ai', 'cut'), hatch: hatch + alu, stack: true,
            bounds: [x, y, 800 / 254.0, 740 / 254.0], labels: labels, caption: "#{k + 1}  #{title}  1:10" }
        end
        sheets = [
          sv.call(pages[0], 'E-101', 'Ground floor plan', 100, [['DOG-LEG STAIR 2 x 10 RISERS', [11_000, 5400, 1195]], ['ENTRANCE DOOR', [0, 2000, 1195]], ['CURTAIN WALL, FINS', [3000, -300, 1195]]]),
          sv.call(pages[1], 'E-102', 'First floor plan', 100, [['GLASS GUARD 1070 AT THE WELL', [11_000, WELL[3] + 30, L1 + 1195]], ['RC COLUMN 300 (TYP.)', [4500, 4000, L1 + 1195]]]),
          sv.call(pages[2], 'E-201', 'South elevation', 100, [['CURTAIN WALL, 50 x 300 FINS', [4000, y0 - 300, 2000]], ['SPANDREL BAND OVER SLAB', [9000, y0 - 300, L1]],
                                                            ['TIMBER PERGOLA', [2200, 2000, L2 + 2400]], ['STAIR HEAD ROOM', [11_000, 5700, L2 + 2000]]]),
          sv.call(pages[3], 'E-301', 'Section A-A through the stair', 100, [['FLIGHT 10 x 165 / 270', [10_200, ys, 900]], ['HALF LANDING', [12_500, ys, L1 / 2]],
                                                                           ['RC SLAB 150, BEAM 230 x 450', [4500, ys, L1]]]),
          sv.call(pages[4], 'E-302', 'Section B-B', 100, [['CURTAIN WALL', [xb, y0 - 200, 4800]], ['PARAPET 1100, COPING', [xb, y1, L2 + 1000]], ['WINDOW 1500 x 1200', [xb, y1, 1500]]]),
          { number: 'E-501', title: 'Details', scale: 10,
            views: [dv.call(0, 'SLAB EDGE, SPANDREL, FIN', 0.8, 0.9, [['FIN 50 x 300', [xb, y0 - 500, L1 + 100]], ['SPANDREL PANEL', [xb, y0 - 125, L1 - 200]], ['SLAB 150', [xb, 200, L1 - 75]]]),
                    dv.call(1, 'PARAPET AND COPING', 6.6, 0.9, [['STONE COPING 50', [xb, y1 - 100, L2 + 1075]], ['PARAPET 230 BRICK', [xb, y1 - 115, L2 + 700]], ['ROOF SLAB 150', [xb, y1 - 400, L2 - 75]]]),
                    dv.call(2, 'HALF LANDING', 0.8, 5.6, [['LANDING SLAB 150', [STAIR[0] + sf[:run_mm] + 500, ys, L1 / 2 - 75]], ['OAK TREAD 40', [STAIR[0] + sf[:run_mm] - 100, ys, L1 / 2 - 20]]])] }
        ]
        index = [['E-001', 'Schedules and checks', 'NTS']] + sheets.map { |s| [s[:number], s[:title], "1:#{s[:scale]}"] }
        ff = f[:frame_facts]
        struct = [['Columns 300 x 300', ff[:columns].size.to_s, "0 to #{L2.round}"], ['Beams 230 x 450', ff[:beams].size.to_s, "spans to #{ff['max_span_mm'].round}"],
                  ['Slabs 150 (wells cut)', ff[:slabs].size.to_s, "+#{L1.round}, +#{L2.round}"]]
        stair = f[:stairs].flat_map { |_, s| s[:flights] }.each_with_index.map { |x, i| ["Flight #{i + 1}", "#{x['risers']} x #{x['riser_mm']}", "#{x['treads']} x #{x['going_mm']}", x['two_r_plus_g'].to_s] }
        [{ number: 'E-001', title: 'Schedules and checks',
           tables: [{ title: 'Sheet index', header: %w[No. Title Scale], rows: index, widths: [1.0, 4.2, 1.0] },
                    { title: 'Structure (read from the model)', header: %w[Member Count Note], rows: struct, widths: [2.4, 0.8, 2.4] },
                    { title: 'Stair flights', header: ['Flight', 'Risers', 'Treads', '2R+G'], rows: stair, widths: [1.2, 1.4, 1.4, 1.0] },
                    { title: 'Checks (measured)', header: %w[Rule Measured Limit Source Result], rows: rows, widths: [2.8, 1.4, 0.8, 2.4, 0.7] }] }] + sheets
      end
    end
  end
end
