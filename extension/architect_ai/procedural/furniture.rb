# Architect AI Procedural Design Engine - furniture families on the kernel (P5): dining table, dining chair and
# sofa, built from named parts with their construction record (ai_part, as the casework) and returned with the
# ergonomic numbers that matter, measured from the parts. Ranges quoted are common design practice.
module ArchitectAI
  module Procedural
    module Furniture
      module_function

      ERGO = { table_h: 730..760, knee: 600..800, seat_h: 400..470, seat_d: 400..480, sofa_d: 520..680, back_h: 780..1000, coffee_h: 380..460 }.freeze

      def part(g, name, mesh, material, record)
        p = mesh.to_group(g.entities, material: material, name: name, smooth: !record[:board])
        { 'part' => name }.merge(record.transform_keys(&:to_s)).each { |k, v| p.set_attribute(Casework::PART, k, v) }
        p
      end

      def blk(w, d, h) = Shapes.extrude([[0, 0], [w, 0], [w, d], [0, d]], h)

      # Soften the edges between nearly flush faces (a shaped board's curve), keeping its true corners hard.
      def soften!(grp, deg = 25)
        grp.entities.grep(Sketchup::Edge).each do |e|
          f = e.faces
          e.soft = e.smooth = true if f.size == 2 && f[0].normal.angle_between(f[1].normal) < deg.degrees
        end
        grp
      end

      def top_z(g) = g.bounds.max.z.to_mm

      # Dining table l x w x h: 25 mm top with eased edges, four legs tapering 60 -> 40 mm, 20 mm aprons 90 deep set
      # back 15 mm from the leg faces. Origin: the table's front-left corner on the floor.
      def dining_table(ents, x, y, l: 1800, w: 900, h: 750, materials: {})
        g = ents.add_group
        g.name = "Dining table #{l.round} x #{w.round}"
        mt, ml = materials[:top], materials[:leg] || materials[:top]
        top = part(g, 'Top', Shapes.rounded_box(l, w, 25, r_plan: 12, r_top: 6).translate(l / 2.0, w / 2.0, h - 25), mt, board: 'Solid oak 25', t: 25)
        legs = [[60, 60], [l - 60, 60], [l - 60, w - 60], [60, w - 60]].map.with_index do |(lx, ly), i|
          leg = Modify.taper(Shapes.extrude([[-30, -30], [30, -30], [30, 30], [-30, 30]], h - 25), 40 / 60.0, h - 25).translate(lx, ly, 0)
          part(g, "Leg #{i + 1}", leg, ml, board: 'Solid oak 60 sq tapered', t: 60)
        end
        apron_z = h - 25 - 90
        [[90, 45, l - 180, 20], [90, w - 65, l - 180, 20]].each_with_index { |(ax, ay, al, at), i| part(g, "Apron long #{i + 1}", blk(al, at, 90).translate(ax, ay, apron_z), ml, board: 'Solid oak 20', t: 20) }
        [[45, 90, 20, w - 180], [l - 65, 90, 20, w - 180]].each_with_index { |(ax, ay, at, aw), i| part(g, "Apron short #{i + 1}", blk(at, aw, 90).translate(ax, ay, apron_z), ml, board: 'Solid oak 20', t: 20) }
        g.transform!(Geom::Transformation.translation(Procedural.pt([x, y, 0])))
        [g, { 'height_mm' => top_z(top).round(1), 'knee_clearance_mm' => apron_z.round, 'seats' => (l / 600).floor * 2 + (w >= 900 ? 2 : 0),
              'legs' => legs.size, 'ok' => ERGO[:table_h].cover?(top_z(top)) && ERGO[:knee].cover?(apron_z) }]
      end

      # Dining chair: 450 mm seat (cushion top), 440 x 420 seat, back to 850 mm raked 8 degrees, 35 mm legs.
      def dining_chair(ents, x, y, seat_h: 450, back_h: 850, materials: {})
        g = ents.add_group
        g.name = 'Dining chair'
        mf, mc = materials[:frame], materials[:fabric] || materials[:frame]
        sw, sd = 440, 420
        frame_z = seat_h - 60
        part(g, 'Seat frame', blk(sw, sd, 20).translate(0, 0, frame_z), mf, board: 'Birch ply 20', t: 20)
        cushion = part(g, 'Seat cushion', Shapes.rounded_box(sw - 10, sd - 10, 40, r_plan: 25, r_top: 15).translate(sw / 2.0, sd / 2.0, frame_z + 20), mc, foam: 'HR foam 40 kg/m3', t: 40)
        [[0, 0], [sw - 35, 0]].each_with_index { |(lx, ly), i| part(g, "Front leg #{i + 1}", blk(35, 35, frame_z).translate(lx, ly, 0), mf, board: 'Solid ash 35 sq', t: 35) }
        rake = Math.tan(8.degrees)
        [0, sw - 35].each_with_index do |lx, i| # rear legs run on up as the back posts, raked back
          post = blk(35, 35, back_h).transform! { |px, py, pz| [px, py + pz * rake, pz] }.translate(lx, sd - 35, 0)
          part(g, "Rear leg #{i + 1}", post, mf, board: 'Solid ash 35 sq', t: 35)
        end
        bz = back_h - 220
        back = Shapes.rounded_box(sw - 70, 22, 200, r_plan: 8, r_top: 8).transform! { |px, py, pz| [px, py + (pz + bz) * rake, pz] }
        part(g, 'Back rest', back.translate(sw / 2.0, sd - 20, bz), mf, board: 'Steam-bent ash 22', t: 22)
        g.transform!(Geom::Transformation.translation(Procedural.pt([x, y, 0])))
        h = top_z(cushion)
        [g, { 'seat_height_mm' => h.round(1), 'seat_depth_mm' => sd, 'back_height_mm' => back_h, 'rake_deg' => 8,
              'ok' => ERGO[:seat_h].cover?(h) && ERGO[:seat_d].cover?(sd) && ERGO[:back_h].cover?(back_h) }]
      end

      # Sofa: seats x 600 wide, 150 mm arms, 900 deep, seat cushions to 420 mm, back cushions raked 12 degrees, on a
      # recessed plinth. Origin: front-left corner.
      def sofa(ents, x, y, seats: 3, seat_w: 600, depth: 900, seat_h: 420, materials: {})
        g = ents.add_group
        g.name = "Sofa #{seats} seater"
        mf, mc, mp = materials[:fabric], materials[:cushion] || materials[:fabric], materials[:plinth] || materials[:fabric]
        arm = 150
        w = seats * seat_w + 2 * arm
        part(g, 'Plinth', blk(w - 60, depth - 60, 80).translate(30, 30, 0), mp, board: 'Walnut veneered ply 18', t: 18)
        part(g, 'Base', Shapes.rounded_box(w, depth, seat_h - 150 - 80, r_plan: 20, r_top: 10).translate(w / 2.0, depth / 2.0, 80), mf, frame: 'Pine + ply, webbing', t: seat_h - 230)
        back_d = 220
        part(g, 'Back frame', Shapes.rounded_box(w, back_d, 780 - 80, r_plan: 25, r_top: 40).translate(w / 2.0, depth - back_d / 2.0, 80), mf, frame: 'Pine + ply', t: back_d)
        [arm / 2.0, w - arm / 2.0].each_with_index { |ax, i| part(g, "Arm #{i + 1}", Shapes.rounded_box(arm, depth - back_d + 40, 600 - 80, r_plan: 40, r_top: 50).translate(ax, (depth - back_d + 40) / 2.0, 80), mf, frame: 'Pine + ply', t: arm) }
        seat_d = depth - back_d - 20
        cushions = seats.times.map do |i|
          cx = arm + seat_w * i + seat_w / 2.0
          part(g, "Seat cushion #{i + 1}", Shapes.rounded_box(seat_w - 8, seat_d, 150, r_plan: 40, r_top: 50).translate(cx, seat_d / 2.0 + 10, seat_h - 150), mc, foam: 'HR foam 40 + fibre wrap', t: 150)
          rake = Math.tan(12.degrees)
          bc = Shapes.rounded_box(seat_w - 8, 160, 420, r_plan: 50, r_top: 60).transform! { |px, py, pz| [px, py + pz * rake, pz] }
          part(g, "Back cushion #{i + 1}", bc.translate(cx, depth - back_d - 70, seat_h), mc, foam: 'Feather + foam core', t: 160)
          nil
        end
        g.transform!(Geom::Transformation.translation(Procedural.pt([x, y, 0])))
        h = g.entities.grep(Sketchup::Group).select { |p| p.name.start_with?('Seat cushion') }.map { |p| top_z(p) }.max
        [g, { 'width_mm' => w, 'depth_mm' => depth, 'seat_height_mm' => h.round(1), 'seat_depth_mm' => seat_d, 'seats' => seats, 'cushions' => cushions.size * 2,
              'ok' => ERGO[:seat_h].cover?(h) && ERGO[:sofa_d].cover?(seat_d) }]
      end

      # A turned leg (lathe profile) h tall, widest radius r: collar, bead, taper to the foot.
      def turned_leg(h, r)
        Shapes.revolve([[0, 0], [r * 0.55, 0], [r * 0.6, h * 0.06], [r * 0.7, h * 0.5], [r * 0.85, h * 0.78], [r, h * 0.82], [r, h * 0.88],
                        [r * 0.8, h * 0.9], [r * 0.9, h], [0, h]], segments: 24)
      end

      # Neo-classical armchair (bergere), w x depth, front at y = 0 facing -y: four turned legs, upholstered seat rail,
      # seat cushion to seat_h, back and arms. Origin: front-left corner.
      def armchair(ents, x, y, w: 760, depth: 800, seat_h: 450, back_h: 920, arm_h: 620, materials: {})
        g = ents.add_group
        g.name = 'Armchair'
        mf, mw = materials[:fabric], materials[:frame]
        leg_h = 200
        [[45, 45], [w - 45, 45], [w - 45, depth - 45], [45, depth - 45]].each_with_index do |(lx, ly), i|
          part(g, "Leg #{i + 1}", turned_leg(leg_h, 24).translate(lx, ly, 0), mw, board: 'Solid beech, turned', t: 48)
        end
        part(g, 'Seat rail', Shapes.rounded_box(w, depth, 120, r_plan: 30, r_top: 10).translate(w / 2.0, depth / 2.0, leg_h), mf, frame: 'Beech rails, sprung', t: 120)
        back_t = 130
        seat_d = depth - back_t - 30
        cushion = part(g, 'Seat cushion', Shapes.rounded_box(w - 170, seat_d, seat_h - leg_h - 120, r_plan: 40, r_top: 40)
                                                .translate(w / 2.0, seat_d / 2.0 + 10, leg_h + 120), mf, foam: 'HR foam 40 + feather wrap', t: seat_h - leg_h - 120)
        part(g, 'Back', Shapes.rounded_box(w, back_t, back_h - leg_h - 120, r_plan: 40, r_top: 60).translate(w / 2.0, depth - back_t / 2.0, leg_h + 120), mf,
             frame: 'Beech frame, upholstered', t: back_t)
        [40, w - 40].each_with_index do |ax, i|
          part(g, "Arm #{i + 1}", Shapes.rounded_box(80, depth - back_t, arm_h - leg_h - 120, r_plan: 30, r_top: 38).translate(ax, (depth - back_t) / 2.0, leg_h + 120), mf,
               frame: 'Beech frame, upholstered', t: 80)
        end
        g.transform!(Geom::Transformation.translation(Procedural.pt([x, y, 0])))
        h = top_z(cushion)
        [g, { 'seat_height_mm' => h.round(1), 'seat_depth_mm' => seat_d, 'arm_height_mm' => arm_h, 'back_height_mm' => back_h,
              'ok' => ERGO[:seat_h].cover?(h) && ERGO[:sofa_d].cover?(seat_d) }]
      end

      # Coffee table l x w x h: 30 mm marble top with eased edges on a 60 mm apron and four turned legs.
      # Origin: front-left corner.
      def coffee_table(ents, x, y, l: 1200, w: 700, h: 430, materials: {})
        g = ents.add_group
        g.name = "Coffee table #{l.round} x #{w.round}"
        top = part(g, 'Top', Shapes.rounded_box(l, w, 30, r_plan: 20, r_top: 8).translate(l / 2.0, w / 2.0, h - 30), materials[:stone], board: 'Marble 30', t: 30)
        part(g, 'Apron', Shapes.extrude([[60, 60], [l - 60, 60], [l - 60, w - 60], [60, w - 60]], 60).translate(0, 0, h - 90), materials[:frame], board: 'Walnut 22, mitred frame', t: 22)
        [[70, 70], [l - 70, 70], [l - 70, w - 70], [70, w - 70]].each_with_index do |(lx, ly), i|
          part(g, "Leg #{i + 1}", turned_leg(h - 90, 28).translate(lx, ly, 0), materials[:frame], board: 'Solid walnut, turned', t: 56)
        end
        g.transform!(Geom::Transformation.translation(Procedural.pt([x, y, 0])))
        [g, { 'height_mm' => top_z(top).round(1), 'size_mm' => [l, w], 'ok' => ERGO[:coffee_h].cover?(top_z(top)) }]
      end

      # Round pedestal side table (diameter d, height h) centred at (x, y): top, turned column, base disc.
      def side_table(ents, x, y, d: 450, h: 560, materials: {})
        g = ents.add_group
        g.name = 'Side table'
        r = d / 2.0
        part(g, 'Top', Shapes.revolve([[0, 0], [r - 6, 0], [r, 6], [r, 19], [r - 6, 25], [0, 25]], segments: 48).translate(x, y, h - 25), materials[:stone], board: 'Marble 25', t: 25)
        part(g, 'Column', turned_leg(h - 25 - 30, 40).translate(x, y, 30), materials[:frame], board: 'Solid walnut, turned', t: 80)
        part(g, 'Base', Shapes.revolve([[0, 0], [r * 0.7, 0], [r * 0.7, 18], [r * 0.55, 30], [0, 30]], segments: 48).translate(x, y, 0), materials[:frame], board: 'Solid walnut', t: 30)
        g
      end

      # Table lamp at (x, y) standing on z: turned brass base and a shade ('Table lamp' for the light rig).
      def table_lamp(ents, x, y, z, materials: {})
        g = ents.add_group
        g.name = 'Table lamp'
        Shapes.revolve([[0, 0], [80, 0], [60, 200], [12, 210], [12, 300], [0, 300]], segments: 40).translate(x, y, z).to_group(g.entities, material: materials[:brass], name: 'Lamp base')
        Shapes.revolve([[0, 0], [170, 0], [170, 4], [110, 200], [0, 200]], segments: 40).translate(x, y, z + 300).to_group(g.entities, material: materials[:shade], name: 'Lamp shade')
        g
      end

      # Rug w x d (12 mm) with a border band: a field and four border strips, laid from (x, y).
      def rug(ents, x, y, w, d, band: 150, materials: {})
        g = ents.add_group
        g.name = "Rug #{w.round} x #{d.round}"
        part(g, 'Rug field', blk(w - 2 * band, d - 2 * band, 12).translate(x + band, y + band, 0), materials[:field], pile: 'Wool, hand-knotted', t: 12)
        [[x, y, w, band], [x, y + d - band, w, band], [x, y + band, band, d - 2 * band], [x + w - band, y + band, band, d - 2 * band]].each_with_index do |(bx, by, bw, bd), i|
          part(g, "Rug border #{i + 1}", blk(bw, bd, 12).translate(bx, by, 0), materials[:border], pile: 'Wool, hand-knotted', t: 12)
        end
        g
      end
      # ---- pieces read from a photo (FurniMaker's design route): every choice a photo can be read into ----

      # A bench's side outline in x-z (mm, counter-clockwise): the seat platform x0..x1 from zb to zt and its arms. o grows
      # the upper surfaces by o (the upholstery's crown, or shrinks them for o < 0); the point count never depends on o,
      # so outlines with different o loft into one pillowed body.
      def bench_outline(x0, x1, zb, zt, arm, o, seg: 24)
        walk = bench_arm_walk(x0, zt, arm, o, seg)
        flush = arm[:at_ends] && walk.any? # an arm at the end: its outer face is the end
        right = walk.reverse.map { |px, pz| [x0 + x1 - px, pz] }
        [[x0, zb], [x1, zb]] + (flush ? [] : [[x1, zt + o]]) + right + walk + (flush ? [] : [[x0, zt + o]])
      end

      # True when no two edges of a closed 2D loop cross (an outline to loft must never fold over itself).
      def simple_loop?(pts)
        n = pts.size
        side = ->(a, b, c) { (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) }
        apart = ->(u, v) { (u > 1e-6 && v < -1e-6) || (u < -1e-6 && v > 1e-6) }
        n.times.none? do |i|
          p1, p2 = pts[i], pts[(i + 1) % n]
          ((i + 2)...n).any? do |j|
            next false if i.zero? && j == n - 1 # the closing edge meets the first

            p3, p4 = pts[j], pts[(j + 1) % n]
            apart.call(side.call(p3, p4, p1), side.call(p3, p4, p2)) && apart.call(side.call(p1, p2, p3), side.call(p1, p2, p4))
          end
        end
      end

      # The left arm's top edge walked right to left: from its inner foot on the seat over the arm to its outer face.
      def bench_arm_walk(x0, zt, arm, o, seg)
        of = arm[:at_ends] ? x0 : arm[:xa] - o # the outer face
        case arm[:type]
        when 'scroll' # a rolled hump: a dome on a short neck, filleted into the seat on both sides (at the ends, the end is its outer face)
          r, rf, cz = arm[:r], arm[:rf], arm[:cz]
          ro, fr, q = r + o, rf - o, seg / 4 # offsetting outward grows the dome and tightens the concave fillets
          xc = arm[:at_ends] ? x0 + ro : arm[:xa] + r + rf
          inner = (0..q).map { |k| t = Math::PI * (1.5 - 0.5 * k / q); [xc + r + rf + fr * Math.cos(t), zt + rf + fr * Math.sin(t)] }
          dome = (0..seg).map { |k| t = Math::PI * k / seg; [xc + ro * Math.cos(t), cz + ro * Math.sin(t)] }
          outer = arm[:at_ends] ? [[x0, zt + o]] : (0..q).map { |k| t = -Math::PI / 2 * k / q; [xc - r - rf + fr * Math.cos(t), zt + rf + fr * Math.sin(t)] }
          inner + dome + outer
        when 'square' # an upholstered block with rounded top corners
          rc, top, q = arm[:rc] + o, arm[:top] + o, seg / 2
          xi = of + arm[:aw] + 2 * o
          [[xi, zt + o]] + (0..q).map { |k| t = Math::PI / 2 * k / q; [xi - rc + rc * Math.cos(t), top - rc + rc * Math.sin(t)] } +
            (0..q).map { |k| t = Math::PI / 2 * (1 + k.to_f / q); [of + rc + rc * Math.cos(t), top - rc + rc * Math.sin(t)] } + [[of, zt + o]]
        else []
        end
      end

      # Bench l x d, h to the top of its arms (to the seat when it has none); front at y = 0 facing -y, origin the front-left
      # corner on the floor. Choices: arms scroll | square | bolster | none, set_in (the seat runs on past them) or at the
      # ends; base slab_legs | four_legs | metal_frame | plinth; sides contrast (front and back cheek plates in the frame
      # material, the upholstery crowned between them) or upholstered all round; accent: a thin metal line (rails under
      # the seat, a post beside each leg). Built as the real thing, from named parts. materials :fabric, :frame, :accent.
      def bench(ents, x, y, l: 1600, d: 460, h: 560, arms: 'scroll', arm_position: 'set_in', base: 'slab_legs', sides: 'contrast',
                accent: false, materials: {})
        armed = %w[scroll square bolster].include?(arms)
        lo = armed ? 420 : 300 # arms need 120 mm over a 300 mm seat
        raise ArgumentError, "bench #{l} x #{d} x #{h} mm: #{armed ? 'with arms ' : ''}500 x 250 x #{lo} at least, 800 high at most" unless l >= 500 && d >= 250 && h.between?(lo, 800)

        l, d, h = l.to_f, d.to_f, h.to_f
        g = ents.add_group
        g.name = "Bench #{l.round} x #{d.round}"
        mf = materials[:fabric]
        mfr = materials[:frame] || mf
        ma = materials[:accent] || mfr
        crown = 9.0
        seat_h = armed ? (h - [h * (arms == 'scroll' ? 0.22 : 0.26), 120.0].max).clamp(300.0, 480.0) : h # a rolled hump stays low
        zt = seat_h - crown # the cheeks' and end caps' top: the upholstery crowns above it to the seat height
        tp = (seat_h * 0.15).clamp(50.0, 90.0) # a slim platform under the roll
        zb = zt - tp
        at_ends = arm_position == 'ends'
        inset = at_ends ? 0.0 : (l * 0.11).clamp(80.0, 300.0)
        arm = { type: arms, at_ends: at_ends, xa: inset }
        case arms
        when 'scroll'
          rc = h - crown - zt # the hump's rise above the cheeks' top
          arm[:r] = (rc * 0.55).clamp(30.0, 120.0)
          arm[:rf] = (rc * 0.25).clamp(15.0, 40.0) # > the 9 mm crown, so the fillets never invert
          room = (l / 2.0 - 20 - inset) / 2.0 # both humps fit on the bench, apart
          arm[:rf] = [arm[:rf], room * 0.3].min
          arm[:r] = [arm[:r], room - arm[:rf]].min
          arm[:cz] = h - crown - arm[:r]
        when 'square'
          arm.merge!(aw: (l * 0.07).clamp(90.0, 160.0), rc: 25.0, top: h - crown)
        end
        contrast = sides == 'contrast'
        tc = contrast ? 20.0 : 0.0
        off = accent && base != 'metal_frame' ? 2.0 : 0.0 # the trim line stands 2 mm proud of the body, inside the size
        caps = contrast && !(at_ends && %w[scroll square].include?(arms))
        e = caps ? 12.0 : 0.0
        [-12.0, 0.0, crown].each do |o| # the arms must fit the size: an outline that folds would loft into a broken solid
          raise ArgumentError, "bench #{l.round} x #{h.round} mm: its #{arms} arms do not fit; make it longer or higher" unless simple_loop?(bench_outline(0.0, l, zb, zt, arm, o))
        end
        section = ->(x0, x1, o, yy) { Shapes.ccw(bench_outline(x0, x1, zb, zt, arm, o)).reverse.map { |px, pz| [px, yy, pz] } }
        if contrast
          [[off, off + tc], [d - off - tc, d - off]].each_with_index do |(y0, y1), i|
            soften!(part(g, i.zero? ? 'Cheek front' : 'Cheek back', Shapes.skin([section.call(0.0, l, 0.0, y0), section.call(0.0, l, 0.0, y1)]), mfr,
                         board: 'Birch ply 18, lacquered', t: tc))
          end
          crowned = [[0.0, -1.5], [10.0, 5.0], [30.0, crown], [-30.0, crown], [-10.0, 5.0], [0.0, -1.5]]
        else
          crowned = [[0.0, -12.0], [8.0, -1.0], [22.0, 5.0], [45.0, crown], [-45.0, crown], [-22.0, 5.0], [-8.0, -1.0], [0.0, -12.0]]
        end
        y0, y1 = off + tc, d - off - tc # the upholstery between the cheeks: offsets from the front half, then from the back
        crowned = crowned.each_with_index.map { |(dy, o), i| [i < crowned.size / 2 ? y0 + dy : y1 + dy, o] }
        part(g, 'Upholstered body', Shapes.skin(crowned.map { |yy, o| section.call(e, l - e, o, yy) }), mf,
             foam: 'HR foam 35 kg/m3 + fibre wrap on a ply platform', t: tp.round)
        [0.0, l - e].each_with_index { |ex, i| part(g, "End cap #{i + 1}", blk(e, y1 - y0, tp).translate(ex, y0, zb), mfr, board: 'Birch ply 12, lacquered', t: e) } if caps
        if arms == 'bolster'
          rb = (h - seat_h) / 2.0 + 4 # sits 8 mm into the seat's crown, its top at h (h <= 800: rb <= 254)
          [inset + rb, l - inset - rb].each_with_index do |bx, i|
            roll = Shapes.extrude(Shapes.circle(rb, 32), y1 - y0 - 10).transform! { |px, py, pz| [bx + px, y0 + 5 + pz, h - rb - py] }
            part(g, "Bolster #{i + 1}", roll, mf, foam: 'Fibre-filled bolster', t: (2 * rb).round)
          end
        end
        # each end's leg line: under the arm's neck and roll, else in from the end
        foot = { 'scroll' => inset + (arm[:r] || 0) + (at_ends ? 0 : arm[:rf] || 0), 'square' => inset + (arm[:aw] || 0) / 2.0 }.fetch(arms, (l * 0.12).clamp(60.0, 250.0))
        wl = (l * 0.055).clamp(50.0, 120.0)
        foot = foot.clamp(wl / 2 + 14, l / 2 - 60) # a leg and its trim post stay inside the length
        case base
        when 'four_legs'
          [[45, 35], [l - 45, 35], [l - 45, d - 35], [45, d - 35]].each_with_index do |(lx, ly), i|
            part(g, "Leg #{i + 1}", Modify.taper(Shapes.extrude([[-20, -20], [20, -20], [20, 20], [-20, 20]], zb), 0.7, zb).translate(lx, ly, 0), mfr,
                 board: 'Solid ash 40 sq, tapered', t: 40)
          end
        when 'metal_frame'
          [foot, l - foot].each_with_index do |fx, i|
            [[fx - 8, 15, 0, 16, 30, zb], [fx - 8, d - 45, 0, 16, 30, zb], [fx - 8, 15, 0, 16, d - 30, 16]].each_with_index do |(bx, by, bz, bw, bd, bh), j|
              part(g, "Frame #{i + 1}.#{j + 1}", blk(bw, bd, bh).translate(bx, by, bz), ma, board: 'Steel flat bar 30 x 16, powder coated', t: 16)
            end
          end
        when 'plinth'
          part(g, 'Plinth', blk(l - 80, d - 60, zb).translate(40, 30, 0), mfr, board: 'Birch ply 18 box, lacquered', t: 18)
        else
          [foot, l - foot].each_with_index do |fx, i|
            part(g, "Leg #{i + 1}", blk(wl, d - 2 * off, zb).translate(fx - wl / 2.0, off, 0), mfr, board: "Solid ash #{wl.round}, lacquered", t: wl.round) # flush with the cheeks
          end
        end
        if off.positive? # a thin metal line drawn round the piece, 2 mm proud of the cheeks: rails under the seat, a post up each leg's outer edge
          s = 12.0
          [0.0, d - s].each_with_index do |ry, i|
            part(g, "Rail #{i + 1}", blk(l - 40, s, s).translate(20, ry, zb - s), ma, board: 'Brass flat bar 12 x 12', t: s)
            next if base == 'four_legs'

            [foot - wl / 2.0 - s, l - foot + wl / 2.0].each_with_index do |px, j|
              part(g, "Post #{i + 1}.#{j + 1}", blk(s, s, zt).translate(px, ry, 0), ma, board: 'Brass flat bar 12 x 12', t: s)
            end
          end
        end
        g.transform!(Geom::Transformation.translation(Procedural.pt([x, y, 0])))
        [g, { 'length_mm' => l, 'depth_mm' => d, 'height_mm' => h, 'seat_height_mm' => seat_h.round(1), 'arms' => arms, 'base' => base,
              'parts' => g.entities.grep(Sketchup::Group).size, 'ok' => seat_h.between?(380, 480) }]
      end

      # Side table w x d x h for beside a seat, front at y = 0 facing -y; origin the front-left corner on the floor.
      # style c_table (a top reaching over the seat, an upright at the front, a base plate that slides under the seat),
      # pedestal, four_legs or block; shape square or round. Glass panels 10 mm, solid 20 mm; framed: a metal edge bar
      # along the C. materials :top, :frame.
      def occasional_table(ents, x, y, w: 450, d: 450, h: 600, style: 'c_table', shape: 'square', glass: true, framed: true, materials: {})
        raise ArgumentError, "side table #{w} x #{d} x #{h} mm: too small (200 x 200 x 250 at least)" unless w >= 200 && d >= 200 && h >= 250

        w, d, h = w.to_f, d.to_f, h.to_f
        g = ents.add_group
        g.name = "Side table #{w.round} x #{d.round}"
        mt = materials[:top]
        mf = materials[:frame] || mt
        t = glass ? 10.0 : 20.0
        rec = glass ? { board: 'Toughened glass 10', t: 10 } : { board: 'Solid 20', t: 20 }
        round = shape == 'round'
        disc = ->(r, th) { Shapes.revolve([[0, 0], [r - 2, 0], [r, 2], [r, th - 2], [r - 2, th], [0, th]], segments: 64) }
        top = ->(z) { round ? disc.call([w, d].min / 2.0, t).translate(w / 2.0, d / 2.0, z) : blk(w, d, t).translate(0, 0, z) }
        case style
        when 'c_table'
          fb = framed && !round ? [12.0, t + 4].max : 0.0 # the edge bar holds the panel in its middle
          z0 = fb.positive? ? (fb - t) / 2.0 : 0.0
          part(g, 'Top', round ? top.call(h - t) : blk(w - 2 * fb, d, t).translate(fb, 0, fb.positive? ? h - fb + z0 : h - t), mt, **rec)
          part(g, 'Base', round ? top.call(0) : blk(w - 2 * fb, d, t).translate(fb, 0, z0), mt, **rec)
          uw = round ? 80.0 : w - 2 * fb
          uy = round ? d / 2.0 - [w, d].min / 2.0 + 15 : [z0, 0].max # a round one's upright at the discs' front edge
          part(g, 'Upright', blk(uw, t, h - 2 * [t, fb].max).translate((w - uw) / 2.0, uy, [t, fb].max), mt, **rec)
          if fb.positive?
            [0.0, w - fb].each_with_index do |fx, i| # the C edge: top, upright and base bars
              [[fx, 0, h - fb, fb, d, fb], [fx, 0, 0, fb, fb, h], [fx, 0, 0, fb, d, fb]].each_with_index do |(bx, by, bz, bw, bd, bh), j|
                part(g, "Edge #{i + 1}.#{j + 1}", blk(bw, bd, bh).translate(bx, by, bz), mf, board: 'Steel flat bar 12 x 12, bronze finish', t: fb)
              end
            end
          end
        when 'pedestal'
          part(g, 'Top', top.call(h - t), mt, **rec)
          part(g, 'Column', Shapes.revolve([[0, 0], [30, 0], [30, h - t], [0, h - t]], segments: 32).translate(w / 2.0, d / 2.0, 0), mf, board: 'Steel tube 60', t: 60)
          part(g, 'Foot', disc.call([w, d].min * 0.32, 15).translate(w / 2.0, d / 2.0, 0), mf, board: 'Steel disc 15', t: 15)
        when 'block'
          body = round ? disc.call([w, d].min / 2.0, h).translate(w / 2.0, d / 2.0, 0) : Shapes.rounded_box(w, d, h, r_plan: 6, r_top: 4).translate(w / 2.0, d / 2.0, 0)
          part(g, 'Body', body, mt, **rec)
        else
          part(g, 'Top', top.call(h - t), mt, **rec)
          [[30, 30], [w - 30, 30], [w - 30, d - 30], [30, d - 30]].each_with_index do |(lx, ly), i|
            part(g, "Leg #{i + 1}", Shapes.extrude([[-12, -12], [12, -12], [12, 12], [-12, 12]], h - t).translate(lx, ly, 0), mf, board: 'Steel bar 24 sq', t: 24)
          end
        end
        g.transform!(Geom::Transformation.translation(Procedural.pt([x, y, 0])))
        [g, { 'width_mm' => w, 'depth_mm' => d, 'height_mm' => h, 'style' => style, 'shape' => shape, 'parts' => g.entities.grep(Sketchup::Group).size, 'ok' => true }]
      end
    end
  end
end
