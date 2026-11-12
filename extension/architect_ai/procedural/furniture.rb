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
    end
  end
end
