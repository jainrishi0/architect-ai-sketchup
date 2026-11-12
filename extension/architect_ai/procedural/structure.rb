# Architect AI Procedural Design Engine - building structure and envelope (P5; benchmark E, complex architecture).
# An RC frame on a grid (columns through all storeys, beams on every grid line at every level, slabs with openings cut
# by the boolean kernel), a stacked dog-leg stair (flights from the straight-flight generator, half landings), a
# curtain wall (mullions, transoms, glass, opaque spandrel bands over the slab edges, external fins), a frameless
# glass balustrade, a parapet with coping and a timber pergola. Sizes are design inputs checked against rules of thumb
# by the benchmark; nothing here is a structural design.
module ArchitectAI
  module Procedural
    module Structure
      module_function

      def box(ents, x0, y0, z0, x1, y1, z1, mat, name)
        Architecture.box(ents, [x0, x1].min, [y0, y1].min, [z0, z1].min, [x0, x1].max, [y0, y1].max, [z0, z1].max, mat, name)
      end

      # RC frame: columns (col square) at every grid point from z = 0 to the top level, beams (b wide, d deep overall,
      # top at each level) between the columns on every grid line, a slab (t thick, top at each level) over the grid's
      # extent with openings { level => [[x0, y0, x1, y1], ...] } cut out. Returns [group, facts].
      def frame(ents, xs, ys, levels, col: 300, beam: [230, 450], slab_t: 150, openings: {}, materials: {})
        g = ents.add_group
        g.name = 'RC frame'
        e = g.entities
        mc = materials[:concrete]
        b, d = beam
        h = col / 2.0
        cols = xs.product(ys).map { |x, y| box(e, x - h, y - h, 0, x + h, y + h, levels.max, mc, 'Column 300') }
        beams, slabs = [], []
        levels.each do |z|
          ys.each { |y| xs.each_cons(2) { |a, c| beams << box(e, a + h, y - b / 2.0, z - d, c - h, y + b / 2.0, z - slab_t, mc, 'Beam X') } }
          xs.each { |x| ys.each_cons(2) { |a, c| beams << box(e, x - b / 2.0, a + h, z - d, x + b / 2.0, c - h, z - slab_t, mc, 'Beam Y') } }
          s = box(e, xs.first - h, ys.first - h, z - slab_t, xs.last + h, ys.last + h, z, mc, "Slab +#{z.round}")
          (openings[z] || []).each { |x0, y0, x1, y1| s = Modify.boolean(:subtract, s, box(e, x0, y0, z - slab_t - 10, x1, y1, z + 10, nil, 'cut')) }
          slabs << s
        end
        spans = xs.each_cons(2).map { |a, c| c - a } + ys.each_cons(2).map { |a, c| c - a }
        [g, { columns: cols, beams: beams, slabs: slabs, 'max_span_mm' => spans.max, 'beam_mm' => beam, 'slab_mm' => slab_t, 'column_mm' => col }]
      end

      # Dog-leg stair from z0 up `rise`: flight 1 rises +x from (x0, y0) on width w, a half landing (depth ld) past its
      # top, flight 2 returns -x beside it after a gap. Equal flights; risers at or under max_riser. Returns [group,
      # facts]: both flights' facts, the footprint and each flight's walking line [[start xy], [end xy], z start, z end].
      def dogleg(ents, x0, y0, z0, rise, w: 1100, gap: 100, ld: 1200, going: 270, max_riser: 170, materials: {})
        g = ents.add_group
        g.name = "Dog-leg stair +#{z0.round}"
        e = g.entities
        half = rise / 2.0
        f1, a = Architecture.stair_straight(e, x0, y0, z0, w, half, going: going, max_riser: max_riser, materials: materials)
        xe = x0 + a['run_mm']
        land = box(e, xe, y0, z0 + half - 150, xe + ld, y0 + 2 * w + gap, z0 + half, materials[:landing] || materials[:tread], 'Half landing')
        # the landing carries on 200 under the foot of flight 2 (its bottom riser and stringer ends bear on it)
        foot = box(e, xe - 200, y0 + w + gap, z0 + half - 150, xe, y0 + 2 * w + gap, z0 + half, materials[:landing] || materials[:tread], 'Half landing, under flight 2')
        f2, b = Architecture.stair_straight(e, 0, 0, 0, w, half, going: going, max_riser: max_riser, materials: materials)
        # flight 2: turned to rise along -x from the landing edge, on the far side of the gap
        f2.transform!(Geom::Transformation.translation(Procedural.pt([xe, y0 + 2 * w + gap, z0 + half])) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, 180.degrees))
        f1.name, f2.name = 'Flight 1', 'Flight 2'
        [g, { flights: [a, b], landing: land, landing_foot: foot, run_mm: a['run_mm'], footprint: [x0, y0, xe + ld, y0 + 2 * w + gap], width: w, gap: gap, landing_depth: ld,
              lines: [[[x0, y0 + w / 2.0], [xe, y0 + w / 2.0], z0, z0 + half], [[xe, y0 + 1.5 * w + gap], [x0, y0 + 1.5 * w + gap], z0 + half, z0 + rise]] }]
      end

      # Curtain wall on the plane y = y_face (outside toward -y) from x0 to x1 and z0 to z1: mullions 50 x 150 at the
      # module, external fins (50 x fin) on the inner mullions, opaque spandrel bands [[lo, hi], ...] (over the slab
      # edges) framed by transoms, 10 mm glass in the zones between. Returns [group, facts].
      def curtain_wall(ents, x0, x1, y_face, z0, z1, bands:, module_w: 1000, fin: 300, materials: {})
        g = ents.add_group
        g.name = 'Curtain wall'
        e = g.entities
        ma, mg, ms = materials[:alu], materials[:glass], materials[:spandrel] || materials[:alu]
        n = ((x1 - x0) / module_w).round
        mw = (x1 - x0) / n
        xs = Array.new(n + 1) { |i| x0 + i * mw }
        xs.each_with_index do |x, i|
          box(e, x - 25, y_face - 150, z0, x + 25, y_face, z1, ma, 'Mullion')
          box(e, x - 25, y_face - 150 - fin, z0 + 50, x + 25, y_face - 150, z1 - 50, ma, 'Fin') unless i.zero? || i == n
        end
        edges = [z0] + bands.flatten + [z1]
        zones = edges.each_slice(2).map { |lo, hi| [lo + 50, hi - 50] }.select { |lo, hi| hi - lo >= 100 } # vision glass between the bands
        glass = 0.0
        xs.each_cons(2) do |a, c|
          box(e, a + 25, y_face - 100, z0, c - 25, y_face - 50, z0 + 50, ma, 'Transom')
          box(e, a + 25, y_face - 100, z1 - 50, c - 25, y_face - 50, z1, ma, 'Transom')
          bands.each do |lo, hi|
            box(e, a + 25, y_face - 90, lo, c - 25, y_face - 60, [hi, z1 - 50].min, ms, 'Spandrel panel') # stops under the head transom
            box(e, a + 25, y_face - 100, lo - 50, c - 25, y_face - 50, lo, ma, 'Transom')
            box(e, a + 25, y_face - 100, hi, c - 25, y_face - 50, hi + 50, ma, 'Transom') if hi + 50 <= z1 - 50
          end
          zones.each do |lo, hi|
            box(e, a + 25, y_face - 80, lo, c - 25, y_face - 70, hi, mg, 'Glass')
            glass += (c - a - 50) * (hi - lo)
          end
        end
        [g, { 'modules' => n, 'module_mm' => mw.round(1), 'fins' => n - 1, 'glazed_ratio' => (glass / ((x1 - x0) * (z1 - z0))).round(3), 'bands' => bands, 'zones' => zones }]
      end

      # Frameless glass balustrade along a polyline (mm points at the finished floor): 12 mm laminated panels at most
      # 1 m wide, 10 mm apart, in a 50 x 120 base channel, a 40 x 30 steel cap rail; top at `height`. Returns [group, facts].
      def glass_balustrade(ents, path, height: 1070, materials: {})
        g = ents.add_group
        g.name = 'Glass balustrade'
        e = g.entities
        panels = 0
        path.each_cons(2) do |a, b|
          len = Math.hypot(b[0] - a[0], b[1] - a[1])
          u = [(b[0] - a[0]) / len, (b[1] - a[1]) / len]
          v = [-u[1], u[0]]
          at = ->(s, o) { [a[0] + u[0] * s + v[0] * o, a[1] + u[1] * s + v[1] * o] }
          n = (len / 1000.0).ceil
          n.times do |k|
            s0, s1 = k * len / n + 5, (k + 1) * len / n - 5
            Shapes.extrude([at.call(s0, -6), at.call(s1, -6), at.call(s1, 6), at.call(s0, 6)], height - 30 - 60).translate(0, 0, a[2] + 60)
                  .to_group(e, material: materials[:glass], name: 'Glass panel 12 laminated', smooth: false)
            panels += 1
          end
          Shapes.extrude([at.call(0, -25), at.call(len, -25), at.call(len, 25), at.call(0, 25)], 120).translate(0, 0, a[2])
                .to_group(e, material: materials[:steel], name: 'Base channel', smooth: false)
        end
        Shapes.sweep([[-20, 0], [20, 0], [20, 30], [-20, 30]], path.map { |x, y, z| [x, y, z + height - 30] }).to_group(e, material: materials[:steel], name: 'Cap rail', smooth: false)
        [g, { 'height_mm' => height, 'panels' => panels, 'panel_gap_mm' => 10 }]
      end

      # Parapet inside the roof rectangle x0..x1, y0..y1 at roof level z: walls t thick, h high, with a 50 mm coping
      # overhanging 25 each side. Returns [group, facts].
      def parapet(ents, x0, y0, x1, y1, z, t: 230, h: 1100, materials: {})
        g = ents.add_group
        g.name = 'Parapet'
        e = g.entities
        [[x0, y0, x1, y0 + t, 25], [x0, y1 - t, x1, y1, 25], [x0, y0 + t, x0 + t, y1 - t, -25], [x1 - t, y0 + t, x1, y1 - t, -25]].each do |a, b, c, d, ey|
          box(e, a, b, z, c, d, z + h - 50, materials[:wall], 'Parapet wall')
          box(e, a - 25, b - ey, z + h - 50, c + 25, d + ey, z + h, materials[:coping], 'Coping') # side copings stop at the long ones
        end
        [g, { 'height_mm' => h }]
      end

      # Timber pergola over x0..x1, y0..y1 on a roof at z: 150 square posts at the corners, 75 x 250 beams along x on
      # the post lines, 50 x 150 rafters along y at `pitch`; top at z + height. Returns [group, facts].
      def pergola(ents, x0, y0, x1, y1, z, height: 2700, pitch: 400, materials: {})
        g = ents.add_group
        g.name = 'Pergola'
        e = g.entities
        mt = materials[:timber]
        [[x0, y0], [x1, y0], [x0, y1], [x1, y1]].each { |x, y| box(e, x - 75, y - 75, z, x + 75, y + 75, z + height - 400, mt, 'Post 150') }
        [y0, y1].each { |y| box(e, x0 - 300, y - 37.5, z + height - 400, x1 + 300, y + 37.5, z + height - 150, mt, 'Beam 75 x 250') }
        n = ((x1 - x0 + 400) / pitch).floor
        n.times do |i|
          xr = x0 - 200 + i * pitch + 25
          box(e, xr - 25, y0 - 300, z + height - 150, xr + 25, y1 + 300, z + height, mt, 'Rafter 50 x 150')
        end
        [g, { 'rafters' => n, 'height_mm' => height }]
      end
    end
  end
end
