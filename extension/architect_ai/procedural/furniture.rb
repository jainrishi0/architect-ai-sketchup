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

      # One image laid across a soft solid as one cloth. Left to itself SketchUp places an image on each small face
      # separately and a creased pillow shows it in splinters; here every face carrying `mat` is placed by where it is:
      # seen along `along` (:z a cloth lying flat, :y the face of a cushion standing up), a face edge-on to that view
      # by its height instead. The image's own tile size is kept.
      def lay_cloth!(grp, mat, along = :z)
        return grp unless mat.respond_to?(:texture) && mat.texture

        tile = [mat.texture.width.to_mm, mat.texture.height.to_mm]
        return grp unless tile.all?(&:positive?)

        flat = along == :z ? ->(q) { [q.x.to_mm, q.y.to_mm] } : ->(q) { [q.x.to_mm, q.z.to_mm] }
        side = along == :z ? ->(q, n) { [(n.x.abs > n.y.abs ? q.y : q.x).to_mm, q.z.to_mm] } : ->(q, _n) { [q.y.to_mm, q.z.to_mm] }
        grp.entities.grep(Sketchup::Face).each do |f|
          next unless f.material == mat

          pts = f.vertices.first(3).map(&:position)
          n = f.normal
          on = (along == :z ? n.z.abs : n.y.abs) < 0.3
          uv = pts.map { |q| (on ? side.call(q, n) : flat.call(q)).zip(tile).map { |v, t| v / t } }
          next if ((uv[1][0] - uv[0][0]) * (uv[2][1] - uv[0][1]) - (uv[2][0] - uv[0][0]) * (uv[1][1] - uv[0][1])).abs < 1e-9

          f.position_material(mat, pts.zip(uv.map { |a, b| Geom::Point3d.new(a, b, 0) }).flatten, true)
        end
        grp
      end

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

      # A bench's side outline in x-z (mm, counter-clockwise), grown by o all round (o < 0 shrinks it): the seat deck x0..x1
      # from zb to zt, its ends rounded (the top corners radius ends[:re], the bottom ones ends[:rb]), and its arms. The point
      # count never depends on o, so outlines with different o loft into one upholstered body whose every edge rolls over.
      def bench_outline(x0, x1, zb, zt, arm, o, ends, seg: 24)
        q = seg / 4
        re, rc = ends[:re], ends[:rb]
        walk = bench_arm_walk(x0, zt, arm, o, seg)
        flush = arm[:at_ends] && walk.any? # an arm at the end: its outer face is the end
        corner = flush ? [] : [[x0 + re, zt + o]] + (1..q).map { |k| t = Math::PI / 2 * (1 + k.to_f / q); [x0 + re + (re + o) * Math.cos(t), zt - re + (re + o) * Math.sin(t)] }
        foot = (0..q).map { |k| t = Math::PI * (1 + 0.5 * k / q); [x0 + rc + (rc + o) * Math.cos(t), zb + rc + (rc + o) * Math.sin(t)] }
        left = walk + corner + foot # from the seat's middle out over the left arm, round the end and under it
        left.reverse.map { |px, pz| [x0 + x1 - px, pz] } + left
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

      # A scroll arm sized to its bench: a roll of radius r centred at (xc, cz), its top at h, lifted on a short neck. Each
      # side drops straight from the roll's widest point to a concave fillet into the seat (outer radius rf, inner rs a little
      # softer); a roll sitting low on the seat instead meets it in an S of arcs tangent to it, never an undercut. Shrunk until
      # both rolls fit on the seat, apart.
      def scroll_arm(l, h, zt, crown, inset, at_ends, x0)
        r0 = ((h - crown - zt) / 1.8).clamp(25.0, 140.0)
        [1.0, 0.85, 0.7, 0.55, 0.42, 0.32, 0.25].each do |s|
          r = [r0 * s, 25.0].max
          cz = h - crown - r
          lift = cz - zt
          rf = [0.3 * r, crown + 6].max # > the crown: offset by it, a concave fillet never inverts
          oneck = lift > rf
          dxo = oneck ? r + rf : Math.sqrt((r + rf)**2 - (rf - lift)**2)
          rs = [0.45 * r, crown + 6].max
          ineck = lift > rs # else an S: rs >= the lift, so the sweep meets the roll on its lower half
          dxi = ineck ? r + rs : Math.sqrt((r + rs)**2 - (rs - lift)**2)
          xc = at_ends ? x0 + r : inset + dxo
          return { r: r, cz: cz, xc: xc, xs: xc + dxi, xo: xc - dxo, rs: rs, rf: rf, ineck: ineck, oneck: oneck } if xc + dxi <= l / 2.0 - 20
        end
        raise ArgumentError, "bench #{l.round} x #{h.round} mm: its scroll arms do not fit; make it longer or lower"
      end

      # The left arm's top edge walked from its inner foot on the seat over the arm to its outer face, grown by o.
      def bench_arm_walk(x0, zt, arm, o, seg)
        q = seg / 4
        at = ->(cx, cy, rad, t) { [cx + rad * Math.cos(t), cy + rad * Math.sin(t)] }
        case arm[:type]
        when 'scroll'
          r, cz, xc, rs, rf = arm[:r], arm[:cz], arm[:xc], arm[:rs], arm[:rf]
          ang = ->(ax, az, bx, bz) { Math.atan2(bz - az, bx - ax) }
          if arm[:ineck] # a quarter fillet off the seat, then straight up the neck to the roll's widest point
            inner = (0..q).map { |k| at.call(xc + r + rs, zt + rs, rs - o, -Math::PI / 2 * (1 + k.to_f / q)) } + [[xc + r + o, cz]]
            p0 = 0.0
          else # the sweep from the seat to where it meets the roll
            fi = [arm[:xs], zt + rs]
            t1 = ang.call(*fi, xc, cz)
            t1 -= 2 * Math::PI while t1 > -Math::PI / 2
            inner = (0..q).map { |k| at.call(*fi, rs - o, -Math::PI / 2 + (t1 + Math::PI / 2) * k / q) }
            p0 = ang.call(xc, cz, *fi)
          end
          p1 = arm[:at_ends] || arm[:oneck] ? Math::PI : ang.call(xc, cz, arm[:xo], zt + rf)
          p1 += 2 * Math::PI while p1 <= p0
          hs = seg / 2 # the roll in two halves, so its crest is a point: the arm tops out at exactly h
          roll = (1..hs).map { |k| at.call(xc, cz, r + o, p0 + (Math::PI / 2 - p0) * k / hs) } +
                 (1..hs).map { |k| at.call(xc, cz, r + o, Math::PI / 2 + (p1 - Math::PI / 2) * k / hs) }
          return inner + roll if arm[:at_ends] # the end drops straight from the roll's widest point
          return inner + roll + (0..q).map { |k| at.call(xc - r - rf, zt + rf, rf - o, -Math::PI / 2 * k / q) } if arm[:oneck]

          fo = [arm[:xo], zt + rf]
          s0 = ang.call(*fo, xc, cz)
          inner + roll + (1..q).map { |k| at.call(*fo, rf - o, s0 + (-Math::PI / 2 - s0) * k / q) }
        when 'square' # an upholstered block with rounded top corners
          rc, top, h2 = arm[:rc] + o, arm[:top] + o, seg / 2
          of = arm[:at_ends] ? x0 - o : arm[:xa] - o # the outer face
          xi = of + arm[:aw] + 2 * o
          [[xi, zt + o]] + (0..h2).map { |k| at.call(xi - rc, top - rc, rc, Math::PI / 2 * k / h2) } +
            (0..h2).map { |k| at.call(of + rc, top - rc, rc, Math::PI / 2 * (1 + k.to_f / h2)) } + [[of, zt + o]]
        else []
        end
      end

      # Bench l x d, h to the top of its arms (to the seat when it has none); front at y = 0 facing -y, origin the front-left
      # corner on the floor. One upholstered body lofted front to back: every edge (the front, the back, the ends, the
      # underside) rolls over on a bullnose, the seat and the arms' tops crowned. Choices: arms scroll | square | bolster |
      # none, set_in (the seat runs on past them) or at the ends; base slab_legs | four_legs | metal_frame | plinth; sides
      # contrast (the front and back faces and everything below the rolled seat edge in the frame material, the upholstery
      # on top, as a two-tone upholstered bench) or upholstered all round; accent: a thin metal line inlaid in the faces
      # (a rail along their foot, a post up each leg's outer edge and on up the arm's end). materials :fabric, :frame, :accent.
      # arm_inset: how far in from each end a set-in arm starts, as a share of the length (0.09 unless given).
      def bench(ents, x, y, l: 1900, d: 460, h: 520, arms: 'scroll', arm_position: 'set_in', base: 'slab_legs', sides: 'contrast',
                accent: false, arm_inset: nil, materials: {})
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
        seat_h = armed ? (h - [h * (arms == 'scroll' ? 0.3 : 0.26), 120.0].max).clamp(300.0, 480.0) : h
        zt = seat_h - crown # the seat's line; the upholstery crowns above it to the seat height
        tp = (seat_h * 0.23).clamp(60.0, 120.0) # the seat deck: in front, a band of the frame material
        zb = zt - tp
        rb = (tp * 0.07).clamp(5.0, 8.0) # the tight bullnose every edge rolls over on: the faces read crisp, the upholstery soft
        ends = { re: [tp * 0.4, rb + 6].max, rb: [tp * 0.32, rb + 6].max } # the ends' top and bottom corner radii
        at_ends = arm_position == 'ends'
        inset = at_ends ? 0.0 : (l * (arm_inset || 0.09).to_f.clamp(0.04, 0.3)).clamp(80.0, arm_inset ? 400.0 : 300.0)
        arm = { type: arms, at_ends: at_ends, xa: inset }
        case arms
        when 'scroll' then arm.merge!(scroll_arm(l, h, zt, crown, inset, at_ends, crown))
        when 'square' then arm.merge!(aw: (l * 0.07).clamp(90.0, 160.0), rc: 25.0, top: h - crown)
        end
        [-rb, 0.0, crown].each do |o| # an outline that folds would loft into a broken solid
          raise ArgumentError, "bench #{l.round} x #{h.round} mm: its #{arms} arms do not fit; make it longer or higher" unless simple_loop?(bench_outline(crown, l - crown, zb, zt, arm, o, ends))
        end
        contrast = sides == 'contrast'
        off = accent && base != 'metal_frame' ? 2.0 : 0.0 # the trim line stands 2 mm proud of the body, inside the size
        y0, y1 = off, d - off
        # the outline drawn crown in from the ends: grown by the crown, the ends land on the length
        section = ->(o, yy) { Shapes.ccw(bench_outline(crown, l - crown, zb, zt, arm, o, ends)).reverse.map { |px, pz| [px, yy, pz] } }
        half = (0..4).map { |k| t = Math::PI * (1 - 0.125 * k); [y0 + rb + rb * Math.cos(t), -rb + rb * Math.sin(t)] } +
               [[y0 + rb + 22, crown * 0.6], [y0 + rb + 60, crown]] # the bullnose from the face, then the crown
        prof = half + half.reverse.map { |yy, o| [y0 + y1 - yy, o] }
        body = part(g, 'Upholstered body', Shapes.skin(prof.map { |yy, o| section.call(o, yy) }), mf,
                    foam: 'HR foam 35 kg/m3 + fibre wrap on a ply deck', t: tp.round)
        lay_cloth!(body, mf)
        if contrast # the frame material on the front and back faces and all round below the seat's rolled edge
          lim = zt - rb + 0.5
          body.entities.grep(Sketchup::Face).each do |f|
            next unless f.vertices.size > 4 || f.vertices.all? { |v| v.position.z.to_mm <= lim }

            f.material = mfr
            f.back_material = mfr
          end
        end
        if arms == 'bolster'
          rr = (h - seat_h) / 2.0 + 4 # sits 8 mm into the seat's crown, its top at h (h <= 800: rr <= 254)
          [inset + rr, l - inset - rr].each_with_index do |bx, i|
            roll = Shapes.extrude(Shapes.circle(rr, 32), y1 - y0 - 16).transform! { |px, py, pz| [bx + px, y0 + 8 + pz, h - rr - py] }
            part(g, "Bolster #{i + 1}", roll, mf, foam: 'Fibre-filled bolster', t: (2 * rr).round)
          end
        end
        wl = (l * 0.032).clamp(40.0, 80.0) # a slim panel leg (it read as a block at 100)
        foot = case arms # each end's leg line: under the roll, under the arm, else in from the end
               when 'scroll' then arm[:xc]
               when 'square' then inset + arm[:aw] / 2.0
               else (l * 0.12).clamp(60.0, 250.0)
               end
        foot = foot.clamp(wl / 2 + crown + ends[:rb] + 4, l / 2 - 60) # a leg and its trim post stay inside the length, clear of the rounded ends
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
        when 'cross_legs' # a slim panel under each arm and one rail from leg to leg at mid height: an H under the seat
          [foot, l - foot].each_with_index do |fx, i|
            part(g, "Leg #{i + 1}", blk(40, d - 2 * off, zb + rb).translate(fx - 20, off, 0), mfr, board: 'Solid ash 40, lacquered', t: 40)
          end
          part(g, 'Leg rail', blk(l - 2 * foot - 40, 30, 30).translate(foot + 20, d / 2.0 - 15, zb * 0.45), mfr, board: 'Solid ash 30, lacquered', t: 30)
        else # a slab under each end, flush with the faces, up to the faces' rolled lower edge
          [foot, l - foot].each_with_index do |fx, i|
            part(g, "Leg #{i + 1}", blk(wl, d - 2 * off, zb + rb).translate(fx - wl / 2.0, off, 0), mfr, board: "Solid ash #{wl.round}, lacquered", t: wl.round)
          end
        end
        if off.positive? # a thin metal line inlaid round the piece: a rail along the foot of each face, a post up each leg's outer edge
          s = 12.0
          up = arms == 'scroll' && (foot - wl / 2.0 + s / 2 - arm[:xc]).abs < arm[:r] - rb - 4 ? arm[:cz] : zt - rb - 3 # on up the roll's end
          [[0.0, off], [d - off, d]].each_with_index do |(ya, yb), i| # the rail on the face; a post crossing it 0.5 mm behind
            part(g, "Rail #{i + 1}", blk(l - 2 * (crown + ends[:rb]), yb - ya, s).translate(crown + ends[:rb], ya, zb + rb), ma, board: 'Brass flat bar 10 x 2, inlaid', t: s)
            next if %w[four_legs plinth].include?(base)

            ys, ye = i.zero? ? [0.5, off] : [d - off, d - 0.5]
            [foot - wl / 2.0, l - foot + wl / 2.0 - s].each_with_index do |px, j|
              part(g, "Post #{i + 1}.#{j + 1}", blk(s, ye - ys, up).translate(px, ys, 0), ma, board: 'Brass flat bar 10 x 2, inlaid', t: s)
            end
          end
        end
        g.transform!(Geom::Transformation.translation(Procedural.pt([x, y, 0])))
        [g, { 'length_mm' => l, 'depth_mm' => d, 'height_mm' => h, 'seat_height_mm' => seat_h.round(1), 'arms' => arms, 'base' => base,
              'parts' => g.entities.grep(Sketchup::Group).size, 'ok' => seat_h.between?(380, 480) }]
      end

      # Side table w x d x h for beside a seat, front at y = 0 facing -y; origin the front-left corner on the floor.
      # style c_table (a top reaching over the seat, one upright at the front, a base plate that slides under the seat, all
      # thin panels meeting edge to edge), pedestal, four_legs or block; shape square or round. Glass panels 10 mm, solid
      # 20 mm. framed: a 10 mm lip of the frame material round the top, a tray. styling decanters: a decanter set on the top
      # (tops 380 mm and up), standing above h. materials :top, :frame, :crystal, :liquid.
      def occasional_table(ents, x, y, w: 450, d: 450, h: 600, style: 'c_table', shape: 'square', glass: true, framed: true, styling: 'none', materials: {})
        raise ArgumentError, "side table #{w} x #{d} x #{h} mm: too small (200 x 200 x 250 at least)" unless w >= 200 && d >= 200 && h >= 250

        w, d, h = w.to_f, d.to_f, h.to_f
        g = ents.add_group
        g.name = "Side table #{w.round} x #{d.round}"
        mt = materials[:top]
        mf = materials[:frame] || mt
        t = glass ? 10.0 : 20.0
        rec = glass ? { board: 'Toughened glass 10', t: 10 } : { board: 'Solid 20', t: 20 }
        round = shape == 'round'
        rad = [w, d].min / 2.0
        lip = framed && style != 'block' ? 10.0 : 0.0
        tz = h - lip - t # the top panel's underside
        disc = ->(r, th) { Shapes.revolve([[0, 0], [r - 2, 0], [r, 2], [r, th - 2], [r - 2, th], [0, th]], segments: 64) }
        top = ->(z) { round ? disc.call(rad, t).translate(w / 2.0, d / 2.0, z) : blk(w, d, t).translate(0, 0, z) }
        case style
        when 'c_table'
          part(g, 'Top', top.call(tz), mt, **rec)
          part(g, 'Base', top.call(0), mt, **rec)
          uw = round ? 80.0 : w
          uy = round ? d / 2.0 - rad + 15 : 0.0 # a round one's upright just inside the discs' front edge
          part(g, 'Upright', blk(uw, t, tz - t).translate((w - uw) / 2.0, uy, t), mt, **rec)
        when 'pedestal'
          part(g, 'Top', top.call(tz), mt, **rec)
          part(g, 'Column', Shapes.revolve([[0, 0], [30, 0], [30, tz], [0, tz]], segments: 32).translate(w / 2.0, d / 2.0, 0), mf, board: 'Steel tube 60', t: 60)
          part(g, 'Foot', disc.call([w, d].min * 0.32, 15).translate(w / 2.0, d / 2.0, 0), mf, board: 'Steel disc 15', t: 15)
        when 'block'
          body = round ? disc.call(rad, h).translate(w / 2.0, d / 2.0, 0) : Shapes.rounded_box(w, d, h, r_plan: 6, r_top: 4).translate(w / 2.0, d / 2.0, 0)
          part(g, 'Body', body, mt, **rec)
        else
          part(g, 'Top', top.call(tz), mt, **rec)
          [[30, 30], [w - 30, 30], [w - 30, d - 30], [30, d - 30]].each_with_index do |(lx, ly), i|
            part(g, "Leg #{i + 1}", Shapes.extrude([[-12, -12], [12, -12], [12, 12], [-12, 12]], tz).translate(lx, ly, 0), mf, board: 'Steel bar 24 sq', t: 24)
          end
        end
        if lip.positive? # the tray's lip, standing on the top's edge
          lrec = { board: 'Steel flat bar 10 x 6', t: 6 }
          if round
            part(g, 'Lip', Shapes.revolve([[rad - 6, 0], [rad, 0], [rad, lip], [rad - 6, lip], [rad - 6, 0]], segments: 64).translate(w / 2.0, d / 2.0, h - lip), mf, **lrec)
          else
            [[0, 0, w, 6], [0, d - 6, w, 6], [0, 6, 6, d - 12], [w - 6, 6, 6, d - 12]].each_with_index do |(bx, by, bw, bd), i|
              part(g, "Lip #{i + 1}", blk(bw, bd, lip).translate(bx, by, h - lip), mf, **lrec)
            end
          end
        end
        # the set stands within the top: a square top's own box, a round top's inscribed square
        box = round ? [w / 2.0 - rad / Math.sqrt(2), d / 2.0 - rad / Math.sqrt(2), rad * Math.sqrt(2), rad * Math.sqrt(2)] : [0.0, 0.0, w, d]
        styled = styling == 'decanters' && style != 'block' && box[2..].min >= 380
        decanter_set(g, box, h - lip, materials) if styled
        g.transform!(Geom::Transformation.translation(Procedural.pt([x, y, 0])))
        [g, { 'width_mm' => w, 'depth_mm' => d, 'height_mm' => h, 'style' => style, 'shape' => shape, 'styling' => styled ? 'decanters' : 'none',
              'parts' => g.entities.grep(Sketchup::Group).size, 'ok' => true }]
      end

      # A decanter set standing on a top at height z, within box [x, y, w, d] (380 mm and up each way): a round and a cut
      # octagonal decanter, both hollow crystal with whisky in and a faceted stopper, a coupe and a tumbler with whisky.
      # One group 'Styling' in g (so it is hidden or deleted in one click), its parts named.
      def decanter_set(g, box, z, materials)
        bx, by, w, d = box
        g = g.entities.add_group.tap { |sg| sg.name = 'Styling' } # its parts drawn in the box, then the group moved onto it
        cr, lq = materials[:crystal], materials[:liquid]
        crystal, whisky = { decor: 'Crystal glass' }, { decor: 'Whisky' }
        body = [[0, 0], [44, 0], [48, 6], [50, 60], [48, 118], [38, 148], [15, 178], [12, 212], [16, 219], [16, 225], # outside, base to lip
                [13, 225], [9, 212], [9, 180], [35, 148], [45, 118], [47, 60], [45, 10], [0, 10]] # inside, lip to base
        drink = [[0, 10.5], [44.5, 10.5], [46.5, 60], [44.5, 100], [0, 100]]
        stopper = [[0, 0], [5, 0], [5, 12], [20, 26], [22, 36], [13, 50], [0, 53]]
        [[0.30, 0.62, 48, 0.72], [0.56, 0.66, 8, 0.62]].each_with_index do |(fx, fy, seg, k), i| # a 200 mm and a 170 mm decanter
          sc = ->(pr) { pr.map { |r, zz| [r * k, zz * k] } }
          at = [w * fx, d * fy, z]
          part(g, "Styling decanter #{i + 1}", Shapes.revolve(sc.call(body), segments: seg).translate(*at), cr, **crystal)
          part(g, "Styling decanter #{i + 1} whisky", Shapes.revolve(sc.call(drink), segments: seg).translate(*at), lq, **whisky)
          part(g, "Styling stopper #{i + 1}", Shapes.revolve(sc.call(stopper), segments: 10).translate(at[0], at[1], z + 213 * k), cr, **crystal)
        end
        small = ->(pr) { pr.map { |r, zz| [r * 0.75, zz * 0.75] } }
        coupe = [[0, 0], [34, 0], [34, 3], [6, 7], [4, 9], [4, 92], [8, 98], [46, 116], [50, 124], [47, 125], [6, 103], [0, 103]]
        part(g, 'Styling coupe', Shapes.revolve(small.call(coupe), segments: 40).translate(w * 0.78, d * 0.35, z), cr, **crystal)
        part(g, 'Styling coupe whisky', Shapes.revolve(small.call([[0, 103.5], [6, 103.5], [36, 119.5], [0, 119.5]]), segments: 40).translate(w * 0.78, d * 0.35, z), lq, **whisky)
        part(g, 'Styling tumbler', Shapes.revolve(small.call([[0, 0], [38, 0], [40, 82], [36, 82], [34, 14], [0, 14]]), segments: 40).translate(w * 0.52, d * 0.28, z), cr, **crystal)
        part(g, 'Styling tumbler whisky', Shapes.revolve(small.call([[0, 14.5], [33.8, 14.5], [34.4, 38], [0, 38]]), segments: 40).translate(w * 0.52, d * 0.28, z), lq, **whisky)
        g.transform!(Geom::Transformation.translation(Procedural.pt([bx, by, 0])))
      end
    end
  end
end
