# Architect AI Procedural Design Engine - benchmark G: a complete residential project. A two-storey house on a
# 13 x 10 m RC frame, built only with the engine: the frame, 230 walls and 115 partitions with the doors and windows cut
# in, floor finishes, a dog-leg stair with handrails and a glass guard round the well, an L kitchen from the kitchen
# planner (chimney unit over the hob), four bathrooms (WC, vanity, shower), beds, wardrobes, living furniture and a
# parapet. Checked by measuring the model (rooms by rays against NBC 2016 figures, fittings by rays against IPC
# clearances, door linings, the stair, the kitchen planning, frame rules of thumb), scheduled (rooms, doors, windows,
# joinery nested to sheets, quantities), drawn (plans, elevations, a section, enlarged plans) and rendered.
module ArchitectAI
  module Procedural
    module BenchmarkResidence
      module_function

      XS = [0.0, 4000.0, 9000.0, 13_000.0].freeze
      YS = [0.0, 5000.0, 10_000.0].freeze
      L1, L2 = 3200.0, 6400.0 # first floor finish level, roof slab top
      FIN, SLAB = 12.0, 150.0 # floor finish on the slabs, slab thickness
      # per storey: finish level, slab top (walls stand on it), slab soffit (partitions stop here), beam soffit (grid walls)
      FLOORS = [{ z: 0.0, slab: -FIN, soffit: L1 - FIN - SLAB, beam: L1 - FIN - 450 }, { z: L1, slab: L1 - FIN, soffit: L2 - SLAB, beam: L2 - 450 }].freeze
      STAIR = [5455.0, 7785.0].freeze # flight 1 foot: run 2430 + landing 1000 ends on the x = 9000 wall face (8885)
      WELL = [5455.0, 7785.0, 8885.0, 9885.0].freeze
      BAYS_X = [[150.0, 3850.0], [4150.0, 8850.0], [9150.0, 12_850.0]].freeze # wall runs between the 300 columns
      BAYS_Y = [[150.0, 4850.0], [5150.0, 9850.0]].freeze
      BATHS = [[10_485.0, 2885.0, 12_885.0, 4885.0], [10_485.0, 7885.0, 12_885.0, 9885.0]].freeze # in the east bays, both storeys
      MASTER_BATH = [115.0, 7000.0, 3885.0, 9885.0].freeze
      ROT = { s: 0, n: 180, e: 90, w: -90 }.freeze
      SKIP = /\A(Recessed downlight|Pendant shade|Table lamp)/ # rays pass light fittings (rooms are measured to the building)
      # [mark, storey, wall axis, wall line, clear opening start, clear width, clear height, wall t, room side (+1 / -1), room]
      # Round 2 (GPT / Gemini reviews): the master suite is entered through the dressing room from the upper hall, the
      # common bath door is round the corner from the entrance, bath doors are 800, the lounge opens to a balcony, the
      # kitchen has a utility.
      DOORS = [['D01', 0, :y, 13_000.0, 5800.0, 1000.0, 2400.0, 230.0, -1, 'Foyer'], ['D02', 0, :x, 5000.0, 2800.0, 900.0, 2100.0, 230.0, 1, 'Kitchen'],
               ['D03', 0, :x, 5000.0, 9300.0, 900.0, 2100.0, 230.0, -1, 'Guest bedroom'], ['D04', 0, :x, 2827.5, 10_600.0, 800.0, 2100.0, 115.0, 1, 'Guest bath'],
               ['D05', 0, :y, 10_427.5, 8000.0, 800.0, 2100.0, 115.0, 1, 'Common bath'], ['D06', 1, :y, 4000.0, 5500.0, 900.0, 2100.0, 230.0, -1, 'Dressing'],
               ['D07', 1, :x, 5000.0, 2800.0, 900.0, 2100.0, 230.0, -1, 'Master bedroom'], ['D08', 1, :x, 6942.5, 2800.0, 800.0, 2100.0, 115.0, 1, 'Master bath'],
               ['D09', 1, :y, 9000.0, 3810.0, 900.0, 2100.0, 230.0, 1, 'Bedroom 2'], ['D10', 1, :x, 2827.5, 10_600.0, 800.0, 2100.0, 115.0, 1, 'Bath 2'],
               ['D11', 1, :y, 9000.0, 6000.0, 900.0, 2100.0, 230.0, 1, 'Bedroom 3'], ['D12', 1, :x, 7827.5, 10_600.0, 800.0, 2100.0, 115.0, 1, 'Bath 3'],
               ['D13', 1, :x, 0.0, 7600.0, 1000.0, 2100.0, 230.0, 1, 'Lounge'], ['D14', 0, :x, 6357.5, 1000.0, 800.0, 2100.0, 115.0, 1, 'Utility']].freeze
      GLASS_DOORS = %w[D13].freeze # the balcony door: a glass leaf
      # [mark, storey, wall axis, wall line, start, width, sill, height, lights across, room]; all in the outer walls
      WINDOWS = [['W01', 0, :x, 0.0, 1000.0, 1800.0, 600.0, 1800.0, 2, 'Living and dining'], ['W02', 0, :y, 0.0, 1600.0, 1500.0, 900.0, 1500.0, 2, 'Living and dining'],
                 ['W03', 0, :x, 0.0, 5100.0, 2800.0, 450.0, 2100.0, 4, 'Living and dining'], ['W04', 0, :y, 0.0, 6500.0, 700.0, 900.0, 1600.0, 1, 'Kitchen'],
                 ['W05', 0, :x, 0.0, 9600.0, 1800.0, 900.0, 1500.0, 2, 'Guest bedroom'], ['W06', 0, :y, 13_000.0, 4000.0, 750.0, 1800.0, 600.0, 1, 'Guest bath'],
                 ['W07', 0, :y, 13_000.0, 9000.0, 750.0, 1800.0, 600.0, 1, 'Common bath'], ['W08', 1, :x, 0.0, 1000.0, 1800.0, 900.0, 1500.0, 2, 'Master bedroom'],
                 ['W09', 1, :y, 0.0, 1700.0, 1500.0, 900.0, 1500.0, 2, 'Master bedroom'], ['W10', 1, :y, 0.0, 7300.0, 1200.0, 1200.0, 1000.0, 2, 'Master bath'],
                 ['W11', 1, :x, 0.0, 4300.0, 2100.0, 600.0, 1800.0, 3, 'Lounge'], ['W12', 1, :x, 0.0, 9600.0, 1800.0, 900.0, 1500.0, 2, 'Bedroom 2'],
                 ['W13', 1, :y, 13_000.0, 4000.0, 750.0, 1800.0, 600.0, 1, 'Bath 2'], ['W14', 1, :y, 13_000.0, 5600.0, 1500.0, 900.0, 1500.0, 2, 'Bedroom 3'],
                 ['W15', 1, :y, 13_000.0, 9000.0, 750.0, 1800.0, 600.0, 1, 'Bath 3'], ['W16', 0, :y, 0.0, 5300.0, 800.0, 1100.0, 1000.0, 2, 'Utility'],
                 ['W17', 0, :y, 0.0, 7600.0, 1000.0, 1470.0, 800.0, 2, 'Kitchen']].freeze # W17: over the sink run, above the splashback
      UTILITY = [115.0, 5115.0, 1800.0, 6300.0].freeze # its door swings into the kitchen
      BALCONY = [4150.0, -1650.0, 8850.0, -150.0].freeze # off the lounge, 1.5 m, on a cantilevered slab
      PLOT = [-3150.0, -4650.0, 17_650.0, 13_150.0].freeze # setbacks: front (east, road) 4.5, rear (west) 3.0, north 3.0, south 3.0 beyond the balcony

      def mat(model, name, rgb, alpha = nil) = Benchmark.mat(model, "RS #{name}", rgb, alpha)

      def box(ents, *a) = Structure.box(ents, *a)

      def rect(x0, y0, x1, y1) = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]

      # [storey, name, kind, plan polygon (ccw), finish, reference point clear of furniture and fittings, or nil]
      def rooms
        c1 = [[9115.0, 115.0], [12_885.0, 115.0], [12_885.0, 2770.0], [10_370.0, 2770.0], [10_370.0, 4885.0], [9115.0, 4885.0]] # east bay less its bath
        c2 = c1.map { |x, y| [x, y + 5000] }
        hall = [[4115.0, 4885.0], [8885.0, 4885.0], [8885.0, 7785.0], [5455.0, 7785.0], [5455.0, 9885.0], [4115.0, 9885.0]] # less the well
        kitchen = [[1915.0, 5115.0], [3885.0, 5115.0], [3885.0, 9885.0], [115.0, 9885.0], [115.0, 6415.0], [1915.0, 6415.0]] # less the utility
        lounge = [[4115.0, 115.0], [8885.0, 115.0], [8885.0, 3600.0], [7685.0, 3600.0], [7685.0, 4885.0], [4115.0, 4885.0]] # less bedroom 2's lobby
        [[0, 'Living and dining', :habitable, rect(115, 115, 8885, 4885), :marble, [3000, 1000]], [0, 'Kitchen', :kitchen, kitchen, :tile, [2400, 6200]],
         [0, 'Utility', :utility, rect(*UTILITY), :tile, [1300, 6000]],
         [0, 'Stair hall', :circulation, rect(4115, 4885, 8885, 9885), :marble, nil], [0, 'Foyer', :circulation, c2, :marble, nil],
         [0, 'Common bath', :bath, rect(*BATHS[1]), :tile, [11_000, 8300]], [0, 'Guest bedroom', :habitable, c1, :oak, [11_800, 1442]],
         [0, 'Guest bath', :bath, rect(*BATHS[0]), :tile, [11_000, 3300]], [1, 'Master bedroom', :habitable, rect(115, 115, 3885, 4885), :oak, [3000, 800]],
         [1, 'Dressing', :dressing, rect(115, 5115, 3885, 6885), :oak, nil], [1, 'Master bath', :bath, rect(*MASTER_BATH), :tile, [2400, 7500]],
         [1, 'Lounge', :habitable, lounge, :marble, [4500, 800]], [1, 'Bedroom 2 lobby', :circulation, rect(7800, 3715, 8885, 4885), :marble, nil],
         [1, 'Balcony', :balcony, rect(*BALCONY), :tile, nil], [1, 'Upper hall', :circulation, hall, :marble, nil],
         [1, 'Bedroom 2', :habitable, c1, :oak, [11_800, 1442]], [1, 'Bath 2', :bath, rect(*BATHS[0]), :tile, [11_000, 3300]],
         [1, 'Bedroom 3', :habitable, c2, :oak, [9700, 5500]], [1, 'Bath 3', :bath, rect(*BATHS[1]), :tile, [11_000, 8300]]]
      end

      # Grid walls, 230 from the slab to the beam soffit: [storey, axis, line, [s0, s1]]; axis :x runs along x on y = line.
      def grid_walls
        outer = ->(fl) { [[:x, 0.0, BAYS_X], [:x, 10_000.0, BAYS_X], [:y, 0.0, BAYS_Y], [:y, 13_000.0, BAYS_Y]].flat_map { |ax, c, bays| bays.map { |b| [fl, ax, c, b] } } }
        inner = [[0, :x, 5000.0, BAYS_X[0]], [0, :x, 5000.0, BAYS_X[2]], [0, :y, 4000.0, BAYS_Y[1]], [0, :y, 9000.0, BAYS_Y[0]], [0, :y, 9000.0, BAYS_Y[1]],
                 [1, :x, 5000.0, BAYS_X[0]], [1, :x, 5000.0, BAYS_X[2]], [1, :y, 4000.0, BAYS_Y[0]], [1, :y, 4000.0, BAYS_Y[1]], [1, :y, 9000.0, BAYS_Y[0]], [1, :y, 9000.0, BAYS_Y[1]]]
        outer.call(0) + outer.call(1) + inner
      end

      # Partitions, 115 from the slab to its soffit: [storey, axis, centre line, s0, s1] - the baths' west and south
      # sides (the south one runs past the corner), the master bath's south side.
      def partitions
        [0, 1].product(BATHS).flat_map { |fl, (x0, y0, x1, y1)| [[fl, :y, x0 - 57.5, y0, y1], [fl, :x, y0 - 57.5, x0 - 115, x1]] } +
          [[1, :x, MASTER_BATH[1] - 57.5, 115.0, 3885.0], # the master bath's south side
           [0, :y, UTILITY[2] + 57.5, UTILITY[1], UTILITY[3]], [0, :x, UTILITY[3] + 57.5, UTILITY[0], UTILITY[2] + 115], # the utility
           [1, :y, 7742.5, 3600.0, 4885.0], [1, :x, 3657.5, 7800.0, 8885.0]] # bedroom 2's lobby off the upper hall
      end

      # An opening built at the origin (along +x from 0, wall from y = -t to 0, room toward +y) turned into the wall on
      # `line` along `ax`, from s0, with the room on `side` (+1 / -1 across the wall), at storey level z.
      def opening_tr(ax, line, s0, w, t, side, z)
        tr = ->(x, y, deg) { Geom::Transformation.translation(Procedural.pt([x, y, z])) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, deg.degrees) }
        if ax == :x
          side.positive? ? tr.call(s0, line + t / 2.0, 0) : tr.call(s0 + w, line - t / 2.0, 180)
        else
          side.negative? ? tr.call(line - t / 2.0, s0, 90) : tr.call(line + t / 2.0, s0 + w, -90)
        end
      end

      # Turn a piece built facing -y to face `face`, then set its plan box's min / mid / max (per axis) at (ax, ay) and its
      # base at z.
      def put!(g, face, ax, ay, z, align: %i[min min])
        g.transform!(Geom::Transformation.rotation(ORIGIN, Z_AXIS, ROT.fetch(face).degrees))
        b = g.bounds
        at = ->(lo, hi, a) { { min: lo, max: hi, mid: (lo + hi) / 2.0 }.fetch(a) }
        v = [ax - at.call(b.min.x.to_mm, b.max.x.to_mm, align[0]), ay - at.call(b.min.y.to_mm, b.max.y.to_mm, align[1]), z - b.min.z.to_mm]
        g.transform!(Geom::Transformation.translation(Geom::Vector3d.new(*v.map { |c| Procedural.mm(c) })))
        g
      end

      def inside?(poly, x, y)
        poly.each_with_index.count { |(x1, y1), i| x2, y2 = poly[i - 1]; (y1 > y) != (y2 > y) && x < (x2 - x1) * (y - y1) / (y2 - y1) + x1 }.odd?
      end

      def materials(model)
        { concrete: mat(model, 'concrete', [176, 172, 166]), wall: mat(model, 'wall paint', [234, 228, 216]), site: mat(model, 'site grass', [104, 128, 76]),
          marble: mat(model, 'marble floor', [228, 222, 212]), oak: mat(model, 'oak floor', [172, 132, 92]), tile: mat(model, 'porcelain tile floor', [196, 192, 186]),
          alu: mat(model, 'aluminium dark', [70, 72, 76]), glass: mat(model, 'glass', [170, 196, 206], 0.35), steel: mat(model, 'black steel', [44, 44, 46]),
          door: mat(model, 'walnut door', [116, 84, 60]), brass: mat(model, 'brass', [184, 150, 96]), tread: mat(model, 'oak tread', [176, 136, 94]),
          stone: mat(model, 'stone sill and coping', [214, 208, 196]), ceramic: mat(model, 'vitreous ceramic', [244, 244, 242]), chrome: mat(model, 'mirror chrome', [208, 212, 214]),
          lacquer: mat(model, 'lacquer greige', [214, 206, 192]), carcass: mat(model, 'carcass laminate', [238, 236, 230]), walnut: mat(model, 'walnut', [116, 84, 60]),
          linen: mat(model, 'linen', [226, 218, 204]), velvet: mat(model, 'velvet sage', [128, 140, 112]), boucle: mat(model, 'boucle fabric', [236, 230, 220]),
          field: mat(model, 'wool rug field', [196, 178, 150]), border: mat(model, 'wool rug border', [120, 96, 72]), shade: mat(model, 'linen shade', [244, 236, 220]),
          candle: mat(model, 'candle wax', [250, 244, 230]), white: mat(model, 'white downlight', [246, 244, 240]) }
      end

      def build(model)
        m = materials(model)
        f = { walls: [], doors: [], windows: [], rooms: [], baths: [], beds: [], joinery: [] }
        Procedural.operation('Benchmark residence', model) do |ents|
          root = ents.add_group
          root.name = 'Benchmark residence'
          e = root.entities
          f[:root] = root
          f[:slab] = box(e, -150, -150, -150 - FIN, 13_150, 10_150, -FIN, m[:concrete], 'Ground slab')
          box(e, -12_000, -14_000, -190, 26_000, 22_000, -165, m[:site], 'Site ground')
          f[:frame], f[:frame_facts] = Structure.frame(e, XS, YS, [L1 - FIN, L2], openings: { L1 - FIN => [WELL] }, materials: { concrete: m[:concrete] })
          grid_walls.each do |fl, ax, c, (s0, s1)|
            st = FLOORS[fl]
            a = ax == :x ? [s0, c - 115, s1, c + 115] : [c - 115, s0, c + 115, s1]
            f[:walls] << { g: box(e, a[0], a[1], st[:slab], a[2], a[3], st[:beam], m[:wall], 'Wall 230'), fl: fl, axis: ax, c: c, s: [s0, s1], t: 230.0 }
          end
          partitions.each do |fl, ax, c, s0, s1|
            st = FLOORS[fl]
            a = ax == :x ? [s0, c - 57.5, s1, c + 57.5] : [c - 57.5, s0, c + 57.5, s1]
            f[:walls] << { g: box(e, a[0], a[1], st[:slab], a[2], a[3], st[:soffit], m[:wall], 'Partition 115'), fl: fl, axis: ax, c: c, s: [s0, s1], t: 115.0 }
          end
          # openings: cut the wall the opening sits in (a door with its 32 linings), then set the door or window in it
          cut = lambda do |fl, ax, c, s0, w, z0, z1|
            i = f[:walls].index { |x| x[:fl] == fl && x[:axis] == ax && (x[:c] - c).abs < 1 && x[:s][0] <= s0 + 1 && x[:s][1] >= s0 + w - 1 }
            raise ArgumentError, "no wall takes the opening at #{[fl, ax, c, s0, w]}" unless i

            wl = f[:walls][i]
            a = ax == :x ? [s0, c - wl[:t] / 2 - 10, s0 + w, c + wl[:t] / 2 + 10] : [c - wl[:t] / 2 - 10, s0, c + wl[:t] / 2 + 10, s0 + w]
            wl[:g] = Modify.boolean(:subtract, wl[:g], box(e, a[0], a[1], z0, a[2], a[3], z1, nil, 'cut'))
          end
          dm = { frame: m[:door], leaf: m[:door], hardware: m[:brass] }
          DOORS.each do |mark, fl, ax, c, s0, w, h, t, side, room|
            z = FLOORS[fl][:z]
            cut.call(fl, ax, c, s0 - 32, w + 64, FLOORS[fl][:slab] - 1, z + h + 32)
            g, df = Architecture.door(e, 0, 0, width: w, height: h, wall_t: t, materials: GLASS_DOORS.include?(mark) ? dm.merge(leaf: m[:glass]) : dm)
            g.transform!(opening_tr(ax, c, s0, w, t, side, z))
            g.name = "Door #{mark}"
            f[:doors] << { mark: mark, g: g, fl: fl, axis: ax, room: room, facts: df, t: t, z: z }
          end
          cut.call(0, :y, 9000.0, 5600.0, 1500.0, -FIN - 1, 2400.0) # cased opening, stair hall to foyer
          WINDOWS.each do |mark, fl, ax, c, s0, w, sill, h, nx, room|
            z = FLOORS[fl][:z]
            cut.call(fl, ax, c, s0, w, z + sill, z + sill + h)
            g, wf = Architecture.window(e, 0, 0, sill, width: w, height: h, wall_t: 230, panes_x: nx, materials: { frame: m[:alu], glass: m[:glass], sill: m[:stone] })
            g.transform!(opening_tr(ax, c, s0, w, 230, c.zero? ? 1 : -1, z)) # outer walls: the room is inside the building
            f[:windows] << { mark: mark, g: g, fl: fl, axis: ax, room: room, facts: wf, sill: sill, lights: nx, z: z }
          end
          # floor finishes (12 on the slab, top at the storey level) and recessed downlights at the quarter points
          rooms.each do |fl, name, kind, poly, fin, ref|
            st = FLOORS[fl]
            g = Shapes.extrude(poly, FIN).translate(0, 0, st[:slab]).to_group(e, material: m[fin], name: "Floor #{name}", smooth: false)
            f[:rooms] << { name: name, fl: fl, kind: kind, poly: poly, finish: g, fin: fin, ref: ref, z: st[:z] }
            next if kind == :balcony # open to the sky: no downlights
            xs, ys = poly.map(&:first), poly.map(&:last)
            [0.25, 0.75].product([0.25, 0.75]).each do |u, v|
              x, y = xs.min + u * (xs.max - xs.min), ys.min + v * (ys.max - ys.min)
              next if !inside?(poly, x, y) || (x.between?(WELL[0], WELL[2]) && y.between?(WELL[1], WELL[3]))

              Shapes.revolve([[0, 0], [45, 0], [45, 8], [38, 8], [38, 3], [0, 3]], segments: 32).translate(x, y, st[:soffit] - 8)
                    .to_group(e, material: m[:white], name: 'Recessed downlight')
            end
          end
          # stair: one dog-leg, ground to first; handrails both sides of each flight, a guard on the landing's open edge,
          # a glass guard round the well's open edges upstairs (the arrival side stays open), a chandelier in the well
          f[:stair], f[:stair_facts] = Structure.dogleg(e, *STAIR, 0.0, L1, w: 1000, gap: 100, ld: 1000, materials: { tread: m[:tread], stringer: m[:steel], landing: m[:concrete] })
          sf = f[:stair_facts]
          r = sf[:flights][0]['riser_mm']
          xs, xe = STAIR[0], STAIR[0] + sf[:run_mm]
          xl, zh = xe + sf[:landing_depth], L1 / 2
          ys, yn = STAIR[1] + 30, STAIR[1] + 2 * sf[:width] + sf[:gap] - 30
          yi1, yi2 = STAIR[1] + sf[:width] - 30, STAIR[1] + sf[:width] + sf[:gap] + 30
          f[:rails] = [[[[xs, yi1, r], [xe, yi1, zh]], 900, :handrail], [[[xs, ys, r], [xe, ys, zh]], 900, :handrail],
                       [[[xe, yi2, zh + r], [xs, yi2, L1]], 900, :handrail], [[[xe, yn, zh + r], [xs, yn, L1]], 900, :handrail],
                       [[[xe, ys, zh], [xl - 30, ys, zh]], 1070, :guard]].map do |path, hgt, kind|
            g, rf = Architecture.railing(e, path, height: hgt, materials: { rail: m[:tread], baluster: m[:steel] })
            { g: g, facts: rf, z: path.first[2], kind: kind, path: path, len: Math.hypot(path[1][0] - path[0][0], path[1][1] - path[0][1]) }
          end
          gp = [[WELL[2], WELL[1] - 30, L1], [WELL[0] - 30, WELL[1] - 30, L1], [WELL[0] - 30, WELL[1] + sf[:width] + sf[:gap], L1]]
          f[:guard], f[:guard_facts] = Structure.glass_balustrade(e, gp, materials: m)
          f[:guard_len] = gp.each_cons(2).sum { |a, b| Math.hypot(b[0] - a[0], b[1] - a[1]) }
          NeoClassical.chandelier(e, (WELL[0] + WELL[2]) / 2, (WELL[1] + WELL[3]) / 2, FLOORS[1][:soffit], 4800, material: m[:brass], candle: m[:candle])
          # the kitchen: an L from the engine's planner and builder in the north-west room, sink on the west run; the
          # hood duct leaves through the north wall (core-drilled)
          km = Kitchen.materials(model, 'white_walnut')
          pl = Kitchen.plan(layout: 'l_shape', run_a: 3770, run_b: 2600, sink_run: 'b', codes: { a: 'KA', b: 'KB', wall: 'KW', tall: 'KT' }) # the window and utility below it
          f[:kitchen] = Kitchen.build(e, pl, km, corner: [115.0, 9885.0], ceiling: FLOORS[0][:soffit], shelves: false) # W17 is over the side run
          f[:kitchen][:plan] = pl
          dx, dz = f[:kitchen][:duct_axis]
          ring = ->(y) { Shapes.circle(80, 24).reverse.map { |a, b| [dx + a, y, dz + b] } }
          i = f[:walls].index { |w| w[:fl].zero? && w[:axis] == :x && w[:c] == 10_000.0 && w[:s][0] < dx && w[:s][1] > dx }
          f[:walls][i][:g] = Modify.boolean(:subtract, f[:walls][i][:g], Shapes.skin([ring.call(9875), ring.call(10_125)]).to_group(e, name: 'cut', smooth: false))
          # baths: fittings on the north wall - shower at one end (glass on its open sides), the WC, the vanity
          sm = { stone: m[:stone], metal: m[:chrome], glass: m[:glass], ceramic: m[:ceramic], carcass: m[:carcass], front: m[:walnut], mirror: m[:chrome] }
          bath = lambda do |fl, rc, shower_end, sw, wc_x, van_x, van_w|
            x0, _, x1, y1 = rc
            z = FLOORS[fl][:z]
            sx = shower_end == :e ? [x1 - sw, x1] : [x0, x0 + sw]
            sh, shf = Sanitary.shower(e, sx[0], y1 - 1200, sx[1], y1, z, open: [shower_end == :e ? :w : :e, :s], wall: :n, materials: sm)
            wc = put!(Sanitary.wc(e, materials: sm), :s, wc_x, y1, z, align: %i[mid max])
            van = put!(Sanitary.vanity(e, w: van_w, materials: sm), :s, van_x, y1, z, align: %i[mid max])
            f[:baths] << { fl: fl, rect: rc, shower: sh, shower_facts: shf, wc: wc, vanity: van, z: z }
          end
          [0, 1].product(BATHS).each { |fl, rc| bath.call(fl, rc, :e, 800, rc[2] - 1200, rc[2] - 1990, 600) }
          bath.call(1, MASTER_BATH, :w, 1200, 1850, 3000, 1200)
          # bedrooms: bed, side tables with lamps; joinery from the casework engine
          bm = { fabric: m[:boucle], wood: m[:walnut], linen: m[:linen], throw: m[:velvet] }
          fm = { fabric: m[:linen], cushion: m[:linen], plinth: m[:walnut], frame: m[:walnut], stone: m[:marble], brass: m[:brass], shade: m[:shade], top: m[:walnut], leg: m[:walnut] }
          cm = { carcass: m[:carcass], front: m[:lacquer], hardware: m[:brass] }
          lift = ->(g, z) { g.transform!(Geom::Transformation.translation(Procedural.pt([0, 0, z]))) }
          bed = lambda do |fl, w, face, ax, ay, align, tables|
            z = FLOORS[fl][:z]
            g, = Sanitary.bed(e, w: w, materials: bm)
            f[:beds] << put!(g, face, ax, ay, z, align: align)
            tables.each do |x, y|
              t, = Furniture.side_table(e, x, y, materials: fm)
              lift.call(t, z)
              Furniture.table_lamp(e, x, y, z + 560, materials: fm)
            end
          end
          cab = lambda do |name, w, h, d, bays, face, ax, ay, z, align|
            c = Casework.cabinet(e, 0, 0, w, h, d, bays: bays, materials: cm, name: name)
            f[:joinery] << put!(c, face, ax, ay, z, align: align)
          end
          three = [{ shelves: 4, doors: 1 }, { shelves: 4, doors: 1 }, { shelves: 4, doors: 1, hinge: :right }]
          [0, 1].each do |fl|
            bed.call(fl, 1500, :e, 9115, 1442, %i[min mid], [[9375, 367], [9375, 2517]]) # guest bedroom, bedroom 2: head on the west wall
            cab.call('Wardrobe 1800', 1800, 2100, 600, three, :w, 12_885, 1442, FLOORS[fl][:z], %i[max mid])
          end
          bed.call(1, 1800, :e, 115, 2300, %i[min mid], [[375, 1075], [375, 3525]]) # master
          bed.call(1, 1500, :n, 11_300, 5115, %i[mid min], [[10_225, 5375], [12_375, 5375]]) # bedroom 3: head on the south wall
          cab.call('Wardrobe 1800', 1800, 2100, 600, three, :e, 9115, 8800, L1, %i[min mid])
          cab.call('Wardrobe 1600', 1600, 2400, 600, [{ shelves: 5, doors: 1 }, { shelves: 5, doors: 1, hinge: :right }], :e, 115, 6000, L1, %i[min mid])
          cab.call('Dresser 1200', 1200, 800, 450, [{ drawers: [664 / 3.0] * 3 }], :w, 3885, 2100, L1, %i[max mid])
          cab.call('Under-stair store 1500', 1500, 1350, 600, [{ doors: 2, shelves: 1 }], :s, 5900, 9885, 0.0, %i[min max])
          # living (ground) and lounge (first): sofa facing the TV wall, coffee table, two armchairs, rug, lamps
          [0, 1].each do |fl|
            z = FLOORS[fl][:z]
            s, = Furniture.sofa(e, 0, 0, seats: 3, materials: fm)
            put!(s, :e, 5000, 2500, z, align: %i[min mid])
            ct, = Furniture.coffee_table(e, 0, 0, materials: fm)
            put!(ct, :e, 6650, 2500, z, align: %i[mid mid])
            [[:n, 700, :min], [:s, 4300, :max]].each do |face, y, al|
              a, = Furniture.armchair(e, 0, 0, materials: { fabric: m[:velvet], frame: m[:walnut] })
              put!(a, face, 6900, y, z, align: [:mid, al])
            end
            rg, = Furniture.rug(e, 5500, 1300, 3000, 2400, materials: { field: m[:field], border: m[:border] })
            lift.call(rg, z)
            [[5450, 1150], [5450, 3850]].each do |x, y|
              t, = Furniture.side_table(e, x, y, materials: fm)
              lift.call(t, z)
              Furniture.table_lamp(e, x, y, z + 560, materials: fm)
            end
            cab.call('TV unit 2100', 2100, 500, 450, [{ doors: 2 }, { doors: 2 }], :w, 8885, 2500, z, %i[max mid])
          end
          # dining: table for six under two pendants
          Furniture.dining_table(e, 1100, 2050, l: 1800, w: 900, materials: fm)
          [1400, 2000, 2600].each do |cx|
            [[:n, 2120, :max], [:s, 2880, :min]].each do |face, y, al|
              c, = Furniture.dining_chair(e, 0, 0, materials: { frame: m[:walnut], fabric: m[:linen] })
              put!(c, face, cx, y, 0.0, align: [:mid, al])
            end
          end
          [1550, 2450].each { |x| Biophilic.pendant(e, x, 2500, FLOORS[0][:soffit], 1500, d: 380, material: m[:brass]) }
          f[:parapet], = Structure.parapet(e, -150, -150, 13_150, 10_150, L2, materials: { wall: m[:wall], coping: m[:stone] })
          # the lounge balcony: a cantilevered slab with its finish (a room) and a frameless glass guard on its three open edges
          bx0, by0, bx1, by1 = BALCONY
          f[:balcony_slab] = box(e, bx0, by0, L1 - FIN - SLAB, bx1, by1, L1 - FIN, m[:concrete], 'Balcony slab')
          f[:balcony_guard], = Structure.glass_balustrade(e, [[bx0 + 30, by1, L1], [bx0 + 30, by0 + 30, L1], [bx1 - 30, by0 + 30, L1], [bx1 - 30, by1, L1]], materials: m)
          # the utility: a washing machine under its window (west wall) and a utility sink on its south wall
          ux = UTILITY[0]
          put!(Sanitary.washer(e, materials: { body: m[:ceramic], glass: m[:glass], metal: m[:chrome] }), :e, ux, 5700, 0.0, align: %i[min mid])
          put!(Sanitary.vanity(e, w: 600, materials: sm), :n, ux + 1135, UTILITY[1], 0.0, align: %i[mid min]).name = 'Utility sink'
          # a slatted walnut screen between the living and the stair hall, leaving the way to the stair open
          sc = Patterns.slat_screen(e, 3350, 2700, material: m[:walnut])
          sc.transform!(Geom::Transformation.translation(Procedural.pt([5500, 4970, 0])))
          cab.call('Shoe cabinet 1200', 1200, 900, 400, [{ doors: 2, shelves: 2 }], :n, 11_600, 5115, 0.0, %i[mid min])
          # the site: a compound wall on the plot line with a gate to the road (east) and a paved forecourt to the entrance
          px0, py0, px1, py1 = PLOT
          gate = [4500.0, 8000.0]
          [[px0, py0, px1, py0 + 230], [px0, py1 - 230, px1, py1], [px0, py0 + 230, px0 + 230, py1 - 230],
           [px1 - 230, py0 + 230, px1, gate[0]], [px1 - 230, gate[1], px1, py1 - 230]].each { |a, b, c, d| box(e, a, b, -165, c, d, 1500, m[:stone], 'Site compound wall') }
          box(e, px1 - 180, gate[0], -165, px1 - 140, gate[1], 1500, m[:steel], 'Site gate')
          box(e, 13_150, gate[0] - 500, -175, px1 - 230, gate[1] + 500, -150, m[:stone], 'Site forecourt')
          f[:plot] = PLOT
          classes = [[/\A(Wall |Partition|Window |Door |Parapet|RC frame|Ground slab|Balcony slab|Dog-leg stair|Railing|Glass balustrade)/, 'STRUCTURE'], [/\AFloor /, 'FLOOR FINISH'], [/\ASite/, 'SITE']]
          e.to_a.each do |x|
            next unless x.respond_to?(:name) && x.respond_to?(:layer=)

            ffe = x.bounds.min.z.to_mm >= L1 - FIN - 1 ? 'FF&E UPPER' : 'FLOOR AND FF&E'
            x.layer = Drawings.tag(model, classes.find { |re, _| x.name =~ re }&.last || ffe)
          end
        end
        f
      end

      # The first thing a ray from `from` (mm) along `dir` hits, passing light fittings: its distance in mm, or nil.
      def ray(model, from, dir, skip: SKIP)
        p0 = Procedural.pt(from)
        v = Geom::Vector3d.new(*dir)
        gone = 0.0
        8.times do
          hit = model.raytest([p0, v]) or return nil
          d = p0.distance(hit[0]).to_mm
          return gone + d unless hit[1].any? { |x| x.respond_to?(:name) && x.name.to_s =~ skip }

          gone += d + 1
          p0 = hit[0].offset(v, 1.mm)
        end
        nil
      end

      # The world box of a group's child groups named like `re` (the root sits at the origin).
      def world_box(g, re)
        b = Geom::BoundingBox.new
        g.entities.grep(Sketchup::Group).select { |x| x.name =~ re }.each { |x| 8.times { |k| b.add(g.transformation * x.bounds.corner(k)) } }
        b
      end

      # Headroom over every tread of both flights: rays up from 1 mm over the tread at its nosing and its centre on the
      # walking line to the first thing they hit; a miss is -1 (a fail: every tread here has the roof over it).
      def headroom(model, sf)
        sf[:lines].each_with_index.flat_map do |((ax, ay), (bx, by), za, _), k|
          fl = sf[:flights][k]
          n = fl['treads']
          (0...n).flat_map do |i|
            z = za + (i + 1) * fl['riser_mm']
            [(i + 0.05) / n, (i + 0.5) / n].map { |t| (ray(model, [ax + (bx - ax) * t, ay + (by - ay) * t, z + 1], [0, 0, 1]) || -2.0) + 1 }
          end
        end + [0.2, 0.5, 0.8].map do |u| # the half landing
          x0, y0, x1, y1 = sf[:footprint]
          (ray(model, [x1 - sf[:landing_depth] / 2, y0 + u * (y1 - y0), L1 / 2 + 1], [0, 0, 1]) || -2.0) + 1
        end
      end

      # Rail and guard heights measured on the model, by rays down from under the roof: onto the rail's top and onto the
      # tread, landing or floor beside it. On a flight the height is taken at mid-tread to the nosing line (the tread top
      # plus half a riser: the line through the nosings rises one riser per going).
      def rail_heights(model, f)
        sf = f[:stair_facts]
        skip = /\A(Recessed downlight|Pendant shade|Table lamp|Chandelier)/
        top = ->(x, y) { L2 - 300 - (ray(model, [x, y, L2 - 300], [0, 0, -1], skip: skip) || 1e5) }
        going, riser = sf[:flights][0]['going_mm'], sf[:flights][0]['riser_mm']
        mid = STAIR[1] + sf[:width] + sf[:gap] / 2.0 # between the flights
        f[:rails].to_h do |r|
          (x0, y0, _), (x1, _, _) = r[:path]
          if r[:kind] == :handrail
            xm = x0 + (x1 <=> x0) * 4.5 * going # the middle of the fifth tread
            walk = y0 < mid ? STAIR[1] + sf[:width] / 2.0 : STAIR[1] + 1.5 * sf[:width] + sf[:gap]
            [r, top.call(xm, y0) - (top.call(xm, walk) + riser / 2.0)]
          else
            xm = (x0 + x1) / 2.0
            [r, top.call(xm, y0) - top.call(xm, STAIR[1] + 500)]
          end
        end.merge(glass: top.call(7000, WELL[1] - 30) - top.call(7000, WELL[1] - 400), balcony: top.call(6500, BALCONY[1] + 30) - top.call(6500, BALCONY[1] + 700))
      end

      # Clearances round a bath's fittings, by rays (every fitting here backs on a north wall and faces -y): WC centre to
      # the nearest thing either side (at 300 and in the vanity top's thickness), clear space in front of the WC and the
      # vanity, and the shower's inside size (the tray less the screens).
      def fixtures(model, b)
        z = b[:z]
        wb = b[:wc].bounds
        cx, cy = wb.center.x.to_mm, wb.center.y.to_mm
        lo, hi = wb.min.x.to_mm, wb.max.x.to_mm
        side = [300, 830].flat_map do |h|
          [(ray(model, [hi + 1, cy, z + h], [1, 0, 0]) || -1e4) + hi + 1 - cx, (ray(model, [lo - 1, cy, z + h], [-1, 0, 0]) || -1e4) + cx - lo + 1]
        end.min
        front = (ray(model, [cx, wb.min.y.to_mm - 1, z + 300], [0, -1, 0]) || -2.0) + 1
        vb = b[:vanity].bounds
        vx, vlo, vhi = vb.center.x.to_mm, vb.min.x.to_mm, vb.max.x.to_mm
        lav = (ray(model, [vx, vb.min.y.to_mm - 1, z + 500], [0, -1, 0]) || -2.0) + 1
        # over the vanity top (840) and the WC (780): walls and screens; the WC is the centre-to-centre rule
        lav_side = [(ray(model, [vhi + 1, vb.center.y.to_mm, z + 900], [1, 0, 0]) || -1e4) + vhi + 1 - vx, (ray(model, [vlo - 1, vb.center.y.to_mm, z + 900], [-1, 0, 0]) || -1e4) + vx - vlo + 1].min
        tray = b[:shower].entities.grep(Sketchup::Group).find { |x| x.name == 'Shower tray' }.bounds
        o = b[:shower_facts]['open']
        sw = tray.width.to_mm - 10 * o.count { |s| %i[e w].include?(s) }
        sd = tray.height.to_mm - 10 * o.count { |s| %i[n s].include?(s) }
        { wc_side: side, wc_front: front, lav_front: lav, lav_side: lav_side, wc_lav: (cx - vx).abs, shower_min: [sw, sd].min, shower_m2: sw * sd / 1e6 }
      end

      # Everything the checks and schedules read, measured on the model: rooms (finish area, rays for clear width and
      # height, window openings), door linings, window frames, bath clearances.
      def measure(model, f)
        windows = f[:windows].map do |w|
          b = world_box(w[:g], /\AFrame /)
          w.merge(width: [b.width, b.height].max.to_mm, height: b.depth.to_mm)
        end
        rs = f[:rooms].map do |r|
          top = r[:finish].entities.grep(Sketchup::Face).select { |fc| fc.normal.z > 0.99 }.max_by(&:area)
          q = { area: top.area * 0.00064516, open_m2: windows.select { |w| w[:fl] == r[:fl] && w[:room] == r[:name] }.sum { |w| w[:width] * w[:height] / 1e6 } }
          if r[:ref]
            x, y = r[:ref]
            d = ->(dir) { ray(model, [x, y, r[:z] + 2650], dir) || -1e4 } # above the furniture and the window heads, under the beams
            q[:height] = (ray(model, [x, y, r[:z] + 1], [0, 0, 1]) || -2.0) + 1
            q[:width] = [d.call([1, 0, 0]) + d.call([-1, 0, 0]), d.call([0, 1, 0]) + d.call([0, -1, 0])].min
          end
          r.merge(q)
        end
        doors = f[:doors].map do |d|
          jl, jr = world_box(d[:g], /\ALining jamb L/), world_box(d[:g], /\ALining jamb R/)
          a = d[:axis] == :x ? 0 : 1
          w = [jl.min[a], jr.min[a]].max.to_mm - [jl.max[a], jr.max[a]].min.to_mm
          d.merge(width: w, height: world_box(d[:g], /\ALining head/).min.z.to_mm - d[:z])
        end
        { rooms: rs, doors: doors, windows: windows, baths: f[:baths].map { |b| b.merge(fixtures(model, b)) } }
      end

      def kitchen_rows(f)
        k = f[:kitchen]
        o = k[:outline]
        Kitchen.check(Kitchen.planning(k, aisles: [o[2][1] - 5115, 3885 - o[1][0], k[:fridge].bounds.min.y.to_mm - 5115]))
      end

      # Rules on the measurements: rooms (NBC 2016 Part 3), doors, fittings (IPC), the stair, the frame.
      def checks(model, f, mz)
        rs = mz[:rooms]
        of = ->(k) { rs.select { |r| r[:kind] == k } }
        hab, kit, bath, util = of.call(:habitable), of.call(:kitchen), of.call(:bath), of.call(:utility)
        stacked = bath.select { |r| r[:fl] == 1 }.map do |r| # an upper bath over a wet room below: the soil stack runs straight down
          x, y = r[:ref]
          below = rs.find { |q| q[:fl].zero? && inside?(q[:poly], x, y) }
          below && %i[bath kitchen utility].include?(below[:kind]) ? 1 : 0
        end
        sb = f[:frame_facts][:slabs][0].bounds # the slab edges, from the frame in the model
        px0, py0, px1, py1 = f[:plot]
        south = [sb.min.y, f[:balcony_slab].bounds.min.y].min.to_mm # the building line includes the balcony
        setback = [px1 - sb.max.x.to_mm, sb.min.x.to_mm - px0, south - py0, py1 - sb.max.y.to_mm].map { |v| v / 1000.0 }
        ds = mz[:doors]
        ent = ds.select { |d| d[:mark] == 'D01' }
        bathd = ds.select { |d| d[:t] == 115.0 }
        roomd = ds - ent - bathd
        bx = mz[:baths]
        sf = f[:stair_facts]
        fl = sf[:flights]
        hr = headroom(model, sf)
        rh = rail_heights(model, f)
        ff = f[:frame_facts]
        b, d = ff['beam_mm']
        full = (XS.last - XS.first + 300) * (YS.last - YS.first + 300) * ff['slab_mm'] / 1e9
        hole = (WELL[2] - WELL[0]) * (WELL[3] - WELL[1]) * ff['slab_mm'] / 1e9
        well = (ff[:slabs][0].volume.to_f * (0.0254**3) - (full - hole)).abs
        rows = [['Habitable rooms: area, m2', hab.map { |r| r[:area] }, 9.5, nil, 'NBC 2016 Part 3: 9.5 m2'],
                ['Habitable rooms: width at the ref. point (rays)', hab.map { |r| r[:width] }, 2400, nil, 'NBC 2016 Part 3: 2.4 m'],
                ['Habitable rooms: height to the slab (rays)', hab.map { |r| r[:height] }, 2750, nil, 'NBC 2016 Part 3: 2.75 m'],
                ['Kitchen: area, m2', kit.map { |r| r[:area] }, 5.0, nil, 'NBC 2016 Part 3: 5.0 m2'],
                ['Kitchen: width at the ref. point (rays)', kit.map { |r| r[:width] }, 1800, nil, 'NBC 2016 Part 3: 1.8 m'],
                ['Kitchen: height to the slab (rays)', kit.map { |r| r[:height] }, 2750, nil, 'NBC 2016 Part 3: 2.75 m'],
                ['Baths (bath and WC): area, m2', bath.map { |r| r[:area] }, 2.8, nil, 'NBC 2016 Part 3: 2.8 m2'],
                ['Baths: width at the ref. point (rays)', bath.map { |r| r[:width] }, 1200, nil, 'NBC 2016 Part 3: 1.2 m'],
                ['Baths: height to the slab (rays)', bath.map { |r| r[:height] }, 2200, nil, 'NBC 2016 Part 3: 2.2 m'],
                ['Window openings (incl. frames) / floor', (hab + kit).map { |r| r[:open_m2] / r[:area] }, 0.1, nil, 'NBC 2016 Part 3: 1/10'],
                ['Bath and utility ventilators, m2', (bath + util).map { |r| r[:open_m2] }, 0.3, nil, 'NBC 2016 Part 3: 0.3 m2'],
                ['Upper baths over wet rooms below', stacked, 1, nil, 'Stacked soil stacks (services)'],
                ['Setbacks E (road), W, S, N, m', setback, 3.0, nil, 'Design; local DCR governs'],
                ['Entrance door: clear width (lining)', ent.map { |x| x[:width] }, 1000, nil, 'NBC 2016 Part 4: exit door'],
                ['Room doors: clear width (lining)', roomd.map { |x| x[:width] }, 900, nil, 'Design minimum'],
                ['Bath doors: clear width (lining)', bathd.map { |x| x[:width] }, 750, nil, 'Design minimum'],
                ['Doors: clear height (lining)', ds.map { |x| x[:height] }, 2000, nil, 'NBC 2016 Part 4: 2.0 m'],
                ['WC centre to side obstruction (rays)', bx.map { |x| x[:wc_side] }, 381, nil, 'IPC 405.3.1: 15 in'],
                ['Clear space in front of WC (rays)', bx.map { |x| x[:wc_front] }, 533, nil, 'IPC 405.3.1: 21 in'],
                ['Clear space in front of lavatory (rays)', bx.map { |x| x[:lav_front] }, 533, nil, 'IPC 405.3.1: 21 in'],
                ['Lavatory centre to side obstruction (rays)', bx.map { |x| x[:lav_side] }, 381, nil, 'IPC 405.3.1: 15 in'],
                ['WC to lavatory, centre to centre', bx.map { |x| x[:wc_lav] }, 762, nil, 'IPC 405.3.1: 30 in'],
                ['Shower inside: least dimension', bx.map { |x| x[:shower_min] }, 762, nil, 'IPC 417.4: 30 in'],
                ['Shower inside: area, m2', bx.map { |x| x[:shower_m2] }, 0.581, nil, 'IPC 417.4: 900 sq in'],
                ['Stair: riser', fl.map { |x| x['riser_mm'] }, 0, 190, 'NBC 2016 residential: 190 max'],
                ['Stair: going', fl.map { |x| x['going_mm'] }, 250, nil, 'NBC 2016 residential: 250 min'],
                ['Stair: 2R + G', fl.map { |x| x['two_r_plus_g'] }, 550, 700, 'Blondel rule of thumb'],
                ['Stair: flight width', [sf[:width]], 1000, nil, 'NBC 2016 Part 4: 1.0 m'],
                ['Stair: landing depth', [sf[:landing_depth]], sf[:width], nil, 'At least the flight width'],
                ['Stair: headroom over the treads (rays)', [hr.min], 2200, nil, 'NBC 2016: 2.2 m'],
                ['Handrail top over the nosing line (rays)', f[:rails].select { |r| r[:kind] == :handrail }.map { |r| rh[r] }, 864, 965, 'IBC 1014.2: 34-38 in'],
                ['Guard tops: landing and well (rays)', f[:rails].select { |r| r[:kind] == :guard }.map { |r| rh[r] } + [rh[:glass], rh[:balcony]], 1067, nil, 'IBC 1015.3: 42 in'],
                ['Baluster clear gaps', f[:rails].map { |r| r[:facts]['max_clear_gap_mm'] }, 0, 100, 'IBC 1015.4: 4 in sphere'],
                ['Frame: column size', [ff['column_mm']], 300, nil, 'IS 13920: 300 minimum'],
                ['Frame: beam width', [b], 200, nil, 'IS 13920: 200 minimum'],
                ['Frame: beam span / depth', [ff['max_span_mm'] / d.to_f], 0, 12, 'Rule of thumb: span / 12'],
                ['Frame: stair well cut from the slab, m3 off', [well], 0, 0.001, 'Slab less its opening']]
        rows.map do |rule, v, lo, hi, src|
          ok = v.any? && v.all? { |x| x >= lo - 0.01 && (hi.nil? || x <= hi + 0.01) } # 0.01: inch-to-mm round-off at a limit
          fmt = ->(x) { x.abs < 20 ? x.round(2) : x.round }
          shown = v.map(&fmt).uniq.size == 1 ? fmt.call(v[0]).to_s : "#{fmt.call(v.min)}-#{fmt.call(v.max)} (#{v.size})"
          [rule, shown, hi ? "#{lo.round(2)}-#{hi}" : ">= #{lo}", src, ok ? 'PASS' : 'FAIL']
        end
      end

      def drawings(model, f)
        mz = measure(model, f) # before any tag or section plane changes what the rays can hit
        rows = checks(model, f, mz)
        krows = kitchen_rows(f)
        Drawings.style!(model)
        e = model.entities
        tp1, tp2, tes, tee, tsc, tk, tb = ['G-101 plan', 'G-102 plan', 'G-201 elevation', 'G-202 elevation', 'G-301 section', 'G-401 kitchen', 'G-401 bath'].map { |n| Drawings.tag(model, "DIM #{n}") }
        t_ffe, t_up = Drawings.tag(model, 'FLOOR AND FF&E'), Drawings.tag(model, 'FF&E UPPER')
        t_str, t_floor = Drawings.tag(model, 'STRUCTURE'), Drawings.tag(model, 'FLOOR FINISH')
        tsp = Drawings.tag(model, 'DIM G-100 site')
        tags = [tsp, tp1, tp2, tes, tee, tsc, tk, tb]
        t_site = Drawings.tag(model, 'SITE') # renders only
        cls = { 'obj' => [t_ffe, t_up], 'anno' => tags }
        sf = f[:stair_facts]
        xe = STAIR[0] + sf[:run_mm]
        xl = xe + sf[:landing_depth]
        south = [0, 1000, 2800, 5100, 7900, 9600, 11_400, 13_000]
        [[tp1, 1195.0], [tp2, L1 + 1195]].each do |t, z|
          Drawings.dim_chain(e, XS.map { |x| [x, 10_415, z] }, [0, 500, 0], t)
          Drawings.dim_chain(e, YS.map { |y| [13_415, y, z] }, [500, 0, 0], t)
        end
        Drawings.dim_chain(e, south.map { |x| [x, -415, 1195] }, [0, -500, 0], tp1, overall: false)
        Drawings.dim_chain(e, [0, 1000, 2800, 4300, 6400, 7600, 8600, 9600, 11_400, 13_000].map { |x| [x, -1950, L1 + 1195] }, [0, -500, 0], tp2, overall: false) # below the balcony
        Drawings.dim_chain(e, [[STAIR[0], 7485, 1195], [xe, 7485, 1195], [xl, 7485, 1195]], [0, -300, 0], tp1, overall: false)
        Drawings.dim_chain(e, [[WELL[0] - 300, WELL[1], L1 + 1195], [WELL[0] - 300, WELL[3], L1 + 1195]], [-300, 0, 0], tp2)
        ye, xe2, ys = -1650.0, 14_650.0, STAIR[1] + 500
        Drawings.dim_chain(e, [0, L1, L2, L2 + 1100].map { |z| [13_415, ye, z] }, [500, 0, 0], tes, overall: false)
        Drawings.dim_chain(e, [[-150, ye, -300], [13_150, ye, -300]], [0, 0, -400], tes)
        Drawings.dim_chain(e, YS.map { |y| [xe2, y, -300] }, [0, 0, -400], tee)
        Drawings.dim_chain(e, [0, L1, L2, L2 + 1100].map { |z| [xe2, -415, z] }, [0, -500, 0], tee, overall: false)
        Drawings.dim_chain(e, [[STAIR[0], ys, -400], [xe, ys, -400], [xl, ys, -400]], [0, 0, -300], tsc, overall: false)
        Drawings.dim_chain(e, [0, L1 / 2, L1, L2, L2 + 1100].map { |z| [13_415, ys, z] }, [500, 0, 0], tsc, overall: false)
        Drawings.dim_chain(e, [[115, 5415, 1195], [3885, 5415, 1195]], [0, -150, 0], tk)
        Drawings.dim_chain(e, [[3585, 5115, 1195], [3585, 9885, 1195]], [-150, 0, 0], tk)
        Drawings.dim_chain(e, [[115, 7300, L1 + 1195], [3885, 7300, L1 + 1195]], [0, -150, 0], tb)
        Drawings.dim_chain(e, [[3585, 7000, L1 + 1195], [3585, 9885, L1 + 1195]], [-150, 0, 0], tb)
        px0, py0, px1, py1 = PLOT
        Drawings.dim_chain(e, [px0, -150, 13_150, px1].map { |x| [x, py1 + 600, 0] }, [0, 600, 0], tsp, overall: false) # setbacks
        Drawings.dim_chain(e, [py0, -150, 10_150, py1].map { |y| [px1 + 600, y, 0] }, [600, 0, 0], tsp, overall: false)
        Drawings.dim_chain(e, [[px0, py1 + 2000, 0], [px1, py1 + 2000, 0]], [0, 600, 0], tsp) # the plot, on its own line outside
        Drawings.dim_chain(e, [[px1 + 2000, py0, 0], [px1 + 2000, py1, 0]], [600, 0, 0], tsp)
        all = tags + [t_ffe, t_up, t_str, t_floor, t_site]
        shell = [t_str, t_floor]
        base = [t_ffe, t_up] + shell
        h = L2 + 2100
        st = ->(name, eye, tgt, up, ht, cut, n, t) { Drawings.scene_stack(model, name, eye, tgt, up, ht, cut, n, t, all, cls) }
        site = st.call('G-100 Site plan', [(px0 + px1) / 2, (py0 + py1) / 2, 60_000], [(px0 + px1) / 2, (py0 + py1) / 2, 0], [0, 1, 0], 19_000, [0, 0, L2 + 4000], [0, 0, -1],
                       [tsp, t_site] + shell)
        pages = [st.call('G-101 Ground floor plan', [6500, 5000, 40_000], [6500, 5000, 0], [0, 1, 0], 13_000, [0, 0, 1195], [0, 0, -1], [tp1, t_ffe] + shell),
                 st.call('G-102 First floor plan', [6500, 5000, 40_000], [6500, 5000, 0], [0, 1, 0], 13_000, [0, 0, L1 + 1195], [0, 0, -1], [tp2, t_up] + shell),
                 st.call('G-201 South elevation', [6500, -30_000, h / 2], [6500, 10_000, h / 2], [0, 0, 1], h + 2000, [0, ye - 600, 0], [0, 1, 0], [tes] + shell),
                 st.call('G-202 East elevation', [40_000, 5000, h / 2], [0, 5000, h / 2], [0, 0, 1], h + 2000, [xe2 + 600, 0, 0], [-1, 0, 0], [tee] + shell),
                 st.call('G-301 Section A-A', [6500, -30_000, h / 2], [6500, 10_000, h / 2], [0, 0, 1], h + 2000, [0, ys, 0], [0, 1, 0], [tsc] + base),
                 st.call('G-401 Kitchen', [2000, 7500, 40_000], [2000, 7500, 0], [0, 1, 0], 5400, [0, 0, 1195], [0, 0, -1], [tk, t_ffe] + shell),
                 st.call('G-401 Master bath', [2000, 8442, 40_000], [2000, 8442, 0], [0, 1, 0], 3400, [0, 0, L1 + 1195], [0, 0, -1], [tb, t_up] + shell)]
        all.each { |t| t.visible = false }
        base.each { |t| t.visible = true }
        model.entities.active_section_plane = nil
        rt = f[:root].transformation
        conc = f[:frame].entities.grep(Sketchup::Group).map { |g| [g, rt * f[:frame].transformation * g.transformation, 'Cast-in-place Concrete'] }
        brick = f[:walls].map { |w| [w[:g], rt * w[:g].transformation, 'Brick Common Face'] } +
                f[:parapet].entities.grep(Sketchup::Group).select { |g| g.name == 'Parapet wall' }.map { |g| [g, rt * f[:parapet].transformation * g.transformation, 'Brick Common Face'] }
        land = [sf[:landing], sf[:landing_foot]].map { |x| [x, rt * f[:stair].transformation * x.transformation, 'Cast-in-place Concrete'] }
        hatch = conc + brick + land + [[f[:slab], rt * f[:slab].transformation, 'Cast-in-place Concrete']]
        ext = [[-1100, -1100, -300], [14_100, 11_100, L2 + 1200]]
        sv = lambda do |pg, number, title, labels, scale = 100, ex = ext|
          { number: number, title: title, scene: pg.name, scale: scale, camera: pg.camera, cut: pg.get_attribute('architect_ai', 'cut'), hatch: hatch, stack: true, extent: ex, labels: labels }
        end
        dv = lambda do |pg, title, y, w, ht, labels|
          { scene: pg.name, scale: 40, camera: pg.camera, cut: pg.get_attribute('architect_ai', 'cut'), hatch: hatch, stack: true,
            bounds: [0.8, y, w / 1016.0, ht / 1016.0], labels: labels, caption: "#{title}  1:40" }
        end
        rl = lambda do |fl, z|
          mz[:rooms].select { |r| r[:fl] == fl }.map do |r|
            xs, yy = r[:poly].map(&:first), r[:poly].map(&:last)
            ["#{r[:name].upcase} #{r[:area].round(1)} M2", [*(r[:ref] || [(xs.min + xs.max) / 2, (yy.min + yy.max) / 2]), z]]
          end
        end
        k = f[:kitchen]
        kc = ->(g) { [g.bounds.center.x.to_mm, g.bounds.center.y.to_mm, 1195] }
        r1 = sf[:flights][0]
        sheets = [
          sv.call(site, 'G-100', 'Site plan', [["PLOT #{((px1 - px0) / 1000).round(1)} x #{((py1 - py0) / 1000).round(1)} M", [px0 + 1500, py1 - 115, 0]],
                                               ['COMPOUND WALL 1500, GATE 3500', [px1 - 115, 9000, 0]], ['FORECOURT TO THE ENTRANCE', [15_000, 6200, 0]],
                                               ['BALCONY OVER THE LAWN', [6500, -900, L1]]], 200, [[px0 - 1500, py0 - 1500, -300], [px1 + 3500, py1 + 3500, L2 + 1200]]),
          sv.call(pages[0], 'G-101', 'Ground floor plan', rl.call(0, 1195) + [['ENTRANCE DOOR 1000', [13_000, 6300, 1195]], ['DOG-LEG STAIR 2 x 10 RISERS', [7000, 8300, 1195]]]),
          sv.call(pages[1], 'G-102', 'First floor plan', rl.call(1, L1 + 1195) + [['GLASS GUARD 1070 AT THE WELL', [7000, WELL[1] - 30, L1 + 1195]]], 100, [[-1100, -3100, -300], [14_100, 11_100, L2 + 1200]]), # its dims run below the balcony
          sv.call(pages[2], 'G-201', 'South elevation', [['PARAPET 1100, STONE COPING', [6500, -150, L2 + 1050]], ['ALUMINIUM WINDOWS, 6 GLASS', [1900, -115, 1500]],
                                                          ['LIVING WINDOW 2800 x 2100', [6500, -115, 1500]], ['RC FRAME, BRICK INFILL', [4000, -150, L1 + 2000]]]),
          sv.call(pages[3], 'G-202', 'East elevation (entrance)', [['ENTRANCE DOOR 1000 x 2400', [13_115, 6300, 1200]], ['BATH VENTILATORS 750 x 600', [13_115, 9375, 2100]],
                                                                    ['PARAPET 1100', [13_150, 2000, L2 + 1050]]]),
          sv.call(pages[4], 'G-301', 'Section A-A through the stair', [["FLIGHTS #{r1['risers']} x #{r1['riser_mm'].round} / #{r1['going_mm'].round}", [6500, ys, 900]], ['HALF LANDING 1000', [xe + 500, ys, L1 / 2]],
                                                                         ['RC SLAB 150, BEAM 230 x 450', [2000, ys, L1 - FIN]], ['CHANDELIER IN THE WELL', [7170, 8835, 4900]]]),
          { number: 'G-401', title: 'Kitchen and master bath', scale: 40,
            views: [dv.call(pages[5], 'KITCHEN PLAN', 0.8, 4400, 5400, [['HOB, CHIMNEY UNIT OVER', kc.call(k[:hob])], ['SINK ON THE WEST RUN', kc.call(k[:sink])],
                                                                        ['FRIDGE, TALL UNIT', kc.call(k[:fridge])], ['WINDOW 700 x 1600', [115, 6850, 1195]], ['WINDOW OVER THE SPLASHBACK', [115, 8100, 1195]]]),
                    dv.call(pages[6], 'MASTER BATH PLAN', 6.6, 4400, 3400, [['WALK-IN SHOWER 1200 x 1200', [715, 9285, L1 + 1195]], ['WC', [1850, 9560, L1 + 1195]],
                                                                            ['VANITY 1200, MIRROR', [3000, 9650, L1 + 1195]], ['DOOR 800 FROM THE DRESSING', [3175, 6942, L1 + 1195]]])] }
        ]
        drawn = sheets.map { |s| [s[:number], s[:title], "1:#{s[:scale]}"] }
        index = [['G-001', 'Schedules: sheets, rooms', 'NTS'], ['G-002', 'Design-stage checks (measured)', 'NTS'], ['G-003', 'Doors and windows', 'NTS'], ['G-004', 'Kitchen, joinery, quantities', 'NTS']] + drawn
        room_rows = mz[:rooms].map do |r|
          [r[:name], r[:fl].zero? ? 'G' : 'F', r[:area].round(2).to_s, r[:width] ? r[:width].round.to_s : '-', r[:height] ? r[:height].round.to_s : '-',
           r[:open_m2].positive? ? "#{(100 * r[:open_m2] / r[:area]).round(1)} %" : '-', r[:fin].to_s]
        end
        door_rows = mz[:doors].map { |d| [d[:mark], d[:fl].zero? ? 'G' : 'F', d[:room], "#{d[:width].round} x #{d[:height].round}", d[:facts]['leaf_mm'].map(&:round).join(' x '), d[:t].round.to_s] }
        win_rows = mz[:windows].map do |w|
          [w[:mark], w[:fl].zero? ? 'G' : 'F', w[:room], "#{w[:width].round} x #{w[:height].round}", w[:sill].round.to_s, w[:lights].to_s, (w[:width] * w[:height] / 1e6).round(2).to_s]
        end
        cabs = f[:joinery] + f[:baths].map { |b| b[:vanity].entities.grep(Sketchup::ComponentInstance).find { |x| x.name == 'Vanity base' } }
        ps = cabs.flat_map { |c| Manufacturing.panels(c) }
        _, nsheets = Manufacturing.nest(ps)
        join_rows = cabs.group_by(&:name).map { |n, cs| [n, cs.size.to_s, Manufacturing.panels(cs.first).size.to_s] } +
                    nsheets.map { |(bd, t), n| ["#{bd} #{t}: sheets, nested", n.to_s, '-'] }
        f[:joinery_panels] = ps.size
        f[:nested] = nsheets
        vol = ->(gs) { (gs.sum { |g| g.volume.to_f } * (0.0254**3)).round(2).to_s }
        fin = mz[:rooms].group_by { |r| r[:fin] }.map { |fn, rr| ["Floor finish: #{fn}", rr.sum { |r| r[:area] }.round(1).to_s, 'm2'] }
        boq = [['RC frame: columns, beams, slabs', vol.call(f[:frame].entities.grep(Sketchup::Group)), 'm3'], ['Ground slab', vol.call([f[:slab]]), 'm3'],
               ['Brick walls 230', vol.call(f[:walls].select { |w| w[:t] == 230.0 }.map { |w| w[:g] }), 'm3'],
               ['Brick partitions 115', vol.call(f[:walls].select { |w| w[:t] == 115.0 }.map { |w| w[:g] }), 'm3']] + fin +
              [['Doors / windows', "#{mz[:doors].size} / #{mz[:windows].size}", 'no.'], ['WC, vanity, shower sets', f[:baths].size.to_s, 'sets'],
               ['Kitchen units', k[:units].size.to_s, 'no.'], ['Glass guard / stair rails', "#{(f[:guard_len] / 1000).round(2)} / #{(f[:rails].sum { |r| r[:len] } / 1000).round(2)}", 'm']]
        f[:boq] = boq
        cw = [3.0, 1.3, 0.9, 2.6, 0.7]
        [{ number: 'G-001', title: 'Schedules: sheets, rooms',
           tables: [{ title: 'Sheet index', header: %w[No. Title Scale], rows: index, widths: [1.0, 4.2, 1.0], row_h: 0.24 },
                    { title: 'Rooms (measured: finish area, clear width and height by rays, window openings)', header: ['Room', 'Storey', 'Area m2', 'Width', 'Height', 'Openings', 'Finish'],
                      rows: room_rows, widths: [2.2, 0.6, 0.9, 0.8, 0.8, 1.0, 1.0], row_h: 0.24 }] },
         { number: 'G-002', title: 'Design-stage checks (measured)', tables: [{ title: 'Design-stage checks, measured on the model (not a statutory certificate)', header: %w[Rule Measured Limit Source Result], rows: rows, widths: cw, row_h: 0.24 }] },
         { number: 'G-003', title: 'Doors and windows',
           tables: [{ title: 'Doors (clear sizes measured between the linings)', header: ['Mark', 'Storey', 'Room', 'Clear W x H', 'Leaf', 'Wall'], rows: door_rows, widths: [0.7, 0.6, 1.8, 1.4, 1.6, 0.6], row_h: 0.24 },
                    { title: 'Windows (frame sizes measured)', header: ['Mark', 'Storey', 'Room', 'W x H', 'Sill', 'Lights', 'm2'], rows: win_rows, widths: [0.7, 0.6, 1.8, 1.4, 0.6, 0.6, 0.6], row_h: 0.24 }] },
         { number: 'G-004', title: 'Kitchen, joinery, quantities',
           tables: [{ title: 'Kitchen planning (NKBA, measured)', header: %w[Rule Measured Limit Source Result], rows: krows, widths: cw, row_h: 0.24 },
                    { title: 'Joinery (casework engine; board panels nested to sheets)', header: %w[Cabinet Qty Panels], rows: join_rows, widths: [3.4, 0.8, 0.8], row_h: 0.24 },
                    { title: 'Quantities (from the model)', header: %w[Item Quantity Unit], rows: boq, widths: [3.4, 1.4, 0.6], row_h: 0.24 }] }] + sheets
      end
    end
  end
end
