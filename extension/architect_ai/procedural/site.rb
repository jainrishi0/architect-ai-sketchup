# Architect AI Procedural Design Engine - site works along a run of edges: railings and fences (balustrade, timber
# picket, glass, masonry boundary wall with piers) and roads (carriageway, kerbs, footpaths, centre line).
# Runs are lists of [x, y, z] mm points; a run can come from the owner's selected edges (`runs`). Every builder
# returns [group, facts] with the quantities a BOQ needs. Dimensions are defaults the owner can change; check them
# against the project's own standards (MASTER_DIMENSIONS / NBC India) before issuing drawings.
require 'set'

module ArchitectAI
  module Procedural
    module Site
      module_function

      FENCE = { # style => default height, post spacing (mm)
        'balustrade' => [1000, 1500], 'picket' => [1200, 2400], 'glass' => [1000, 1500], 'wall' => [1800, 3000]
      }.freeze
      HALF = { 'balustrade' => 25, 'picket' => 45, 'glass' => 25, 'wall' => 150 }.freeze # widest swept part above ground, each side (wall: its coping)
      POST = { 'balustrade' => 80, 'picket' => 90, 'glass' => 50, 'wall' => 350 }.freeze # post, newel or pier width
      CAP = 20_000 # posts, pickets, balusters, panes or dashes in one call: past this, split the run
      CORNER = 22 * Math::PI / 180 # a sharper turn is a corner: it gets a post and bays restart (24-, 18-sided circles turn 15, 20)

      # ---- the owner's menu: a short dialog, then the same allow-listed tool the AI uses ----
      # The menus show and read lengths in the project unit ("1.2 m", "4'"; a bare number is in that unit); the tools take mm.
      def menu_mm(text, label)
        s = text.to_s.strip
        s.empty? || s.match?(/\A0*\.?0*\z/) ? 0.0 : Units.parse(s, label).to_mm # 0 keeps its meaning: the default, or none
      end

      def menu_fence
        r = UI.inputbox(['Style', 'Height (0 = default)', 'Largest post spacing (0 = default)', 'Gate centre along the run (0 = no gate)', 'Gate opening'],
                        ['picket', '0', '0', '0', Units.length(1000)], [FENCE.keys.join('|'), '', '', '', ''], 'Railing / fence along the selected edges')
        return unless r

        report(Tools.call('proc_fence', { 'style' => r[0], 'height' => menu_mm(r[1], 'Height'), 'spacing' => menu_mm(r[2], 'Post spacing'),
                                          'gate_at' => menu_mm(r[3], 'Gate centre'), 'gate_width' => menu_mm(r[4], 'Gate opening') }))
      rescue ArgumentError => e
        UI.messagebox("ARCHITECT AI site tool: #{e.message}")
      end

      def menu_road
        r = UI.inputbox(['Carriageway width', 'Each footpath (0 = none)', 'Kerbs', 'Centre line'], [Units.length(7000), Units.length(1500), 'yes', 'yes'],
                        ['', '', 'yes|no', 'yes|no'], 'Road along the selected edges')
        return unless r

        report(Tools.call('proc_road', { 'width' => menu_mm(r[0], 'Carriageway width'), 'footpath' => menu_mm(r[1], 'Footpath'),
                                         'kerb' => r[2] == 'yes', 'markings' => r[3] == 'yes' }))
      rescue ArgumentError => e
        UI.messagebox("ARCHITECT AI site tool: #{e.message}")
      end

      def report(res)
        ok, text, facts = res
        msg = ok ? "#{text}

#{(facts || {}).map { |k, v| "#{k.tr('_', ' ')}: #{v}" }.join("
")}" : text
        UI.messagebox("ARCHITECT AI site tool: #{msg}")
      end


      # The selected edges as ordered runs: [[points_mm, closed], ...]. A branch (three or more edges at one point)
      # is refused, because it has no single order.
      def runs(selection)
        edges = selection.grep(Sketchup::Edge)
        raise ArgumentError, 'select the edges of a run first (a line, an arc or a loop)' if edges.empty?

        at = Hash.new { |h, k| h[k] = [] }
        edges.each { |e| e.vertices.each { |v| at[v] << e } }
        fork = at.find { |_, es| es.size > 2 }
        raise ArgumentError, "the selected edges branch at #{fork[0].position.to_a.map { |c| c.to_mm.round }.inspect} mm: select one run at a time" if fork

        left = Set.new(edges)
        ends = at.select { |_, es| es.size == 1 }.keys
        out = []
        until left.empty?
          start_v = ends.find { |v| left.include?(at[v][0]) } || left.first.start
          v, pts = start_v, [start_v]
          while (e = at[v].find { |x| left.include?(x) })
            left.delete(e)
            v = e.other_vertex(v)
            pts << v
          end
          closed = pts.size > 2 && pts.first == pts.last
          pts.pop if closed
          out << [pts.map { |p| p.position.to_a.map(&:to_mm) }, closed]
        end
        out
      end

      # one Mesh from many (a fence of 500 pickets is one group, not 500)
      def merge(meshes)
        m = Mesh.new
        meshes.each do |x|
          base = m.points.size
          x.points.each { |p| m.add_point(p) }
          x.faces.each { |f| m.add_face(f.map { |i| i + base }) }
        end
        m
      end

      # a box w (along u) x t (across) x h, centred on c in plan, base at c's z
      def block(c, u, w, t, h)
        v = [-u[1], u[0]]
        foot = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map { |a, b| [c[0] + u[0] * w / 2.0 * a + v[0] * t / 2.0 * b, c[1] + u[1] * w / 2.0 * a + v[1] * t / 2.0 * b] }
        Shapes.extrude(foot, h).translate(0, 0, c[2])
      end

      # a board w wide (along u), t thick, h tall with a 45 degree pointed top; c is the centre of its foot
      def pointed(c, u, w, t, h)
        v = [-u[1], u[0]]
        prof = [[-w / 2.0, 0], [w / 2.0, 0], [w / 2.0, h - w / 2.0], [0, h], [-w / 2.0, h - w / 2.0]]
        secs = [-t / 2.0, t / 2.0].map { |o| prof.map { |a, z| [c[0] + u[0] * a + v[0] * o, c[1] + u[1] * a + v[1] * o, c[2] + z] } }
        orient(Shapes.skin(secs, cap: true))
      end

      # Bars `bar` wide spaced evenly in each bay between posts `post` wide, every clear gap at most `max_gap`:
      # [bar centre distances, the clear gap of each bay]. A bay no longer than its post gets no bar and no gap.
      def infill(bays, post, bar, max_gap)
        at, gaps = [], []
        bays.each do |a, b|
          clear = b - a - post
          next unless clear.positive?

          k = ((clear - max_gap) / (bar + max_gap)).ceil.clamp(0, CAP + 1) # the fewest bars that keep every gap in limit
          gap = (clear - k * bar) / (k + 1)
          gaps << gap
          k.times { |q| at << a + post / 2.0 + gap * (q + 1) + bar * q + bar / 2.0 }
        end
        [at, gaps]
      end

      def segs(path, closed) = closed ? path.zip(path.rotate) : path.each_cons(2).to_a

      def dir(a, b)
        l = Math.hypot(b[0] - a[0], b[1] - a[1])
        if l < 1
          raise ArgumentError, "the run has a vertical edge or a repeated point at #{a.first(2).map(&:round).inspect} mm: " \
                               'a site run follows the ground, so select edges that run along it'
        end

        [[(b[0] - a[0]) / l, (b[1] - a[1]) / l], l]
      end

      def lerp(a, b, t) = (0..2).map { |k| a[k] + (b[k] - a[k]) * t }

      def len3(a, b) = Math.sqrt((0..2).sum { |k| (b[k] - a[k])**2 })

      # the plan turn at point i of a run (0 at the ends of an open run)
      def turn_at(path, closed, i)
        n = path.size
        return 0.0 if !closed && (i.zero? || i == n - 1)

        u0, = dir(path[(i - 1) % n], path[i])
        u1, = dir(path[i], path[(i + 1) % n])
        Math.acos((u0[0] * u1[0] + u0[1] * u1[1]).clamp(-1.0, 1.0))
      end

      # signed volume (mm3); positive when the faces wind outward. Measured from the first point, so far-off site
      # coordinates do not cost precision.
      def volume(m)
        o = m.points[0]
        m.faces.sum do |f|
          a = m.points[f[0]].zip(o).map { |p, q| p - q }
          (1...(f.size - 1)).sum do |k|
            b = m.points[f[k]].zip(o).map { |p, q| p - q }
            c = m.points[f[k + 1]].zip(o).map { |p, q| p - q }
            a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])
          end
        end / 6.0
      end

      def orient(m)
        m.faces.each(&:reverse!) if volume(m).negative?
        m
      end

      # A solid along a polyline whose cross-section is [[lateral, up], ...]: lateral is horizontal, to the left of the
      # run in plan, and up is world Z. So every section is plumb and level across, on slopes and round turns alike,
      # and corners are mitred in plan.
      def band(pts, closed, profile)
        n = pts.size
        ds = segs(pts, closed).map { |a, b| dir(a, b)[0] }
        secs = pts.each_with_index.map do |p, i|
          u0 = closed || i.positive? ? ds[(i - 1) % ds.size] : ds[0]
          u1 = closed || i < n - 1 ? ds[i % ds.size] : ds[-1]
          n0 = [-u0[1], u0[0]]
          m = [n0[0] - u1[1], n0[1] + u1[0]]
          ml = Math.hypot(*m)
          m = [m[0] / ml, m[1] / ml]
          sc = 1.0 / (m[0] * n0[0] + m[1] * n0[1]) # mitre: the section widens so both legs keep their width
          profile.map { |lat, up| [p[0] + m[0] * sc * lat, p[1] + m[1] * sc * lat, p[2] + up] }
        end
        orient(Shapes.skin(secs, cap: !closed, closed_path: closed))
      end

      def cap!(n, what)
        raise ArgumentError, "this would make #{n} #{what}; the limit is #{CAP} in one go: split the run into parts" if n > CAP
      end

      # A run measured along its plan length: positions by distance, the pieces between two distances, and the
      # stretches between corners (posts and bays are spaced per stretch, so an arc's short edges get no post each).
      class Run
        attr_reader :pts, :closed, :total

        def initialize(pts, closed)
          raise ArgumentError, 'a run needs at least 2 points' if pts.size < 2
          raise ArgumentError, 'a closed run needs at least 3 points' if closed && pts.size < 3

          @pts = pts.map { |p| p.map(&:to_f) }
          @closed = closed
          @segs = Site.segs(@pts, closed)
          @cum = [0.0]
          @segs.each { |a, b| @cum << @cum.last + Site.dir(a, b)[1] }
          @total = @cum.last
        end

        def length3d = @segs.sum { |a, b| Site.len3(a, b) }

        # [point, plan direction] at plan distance s (wrapped round a closed run)
        def at(s)
          s = @closed ? s % @total : s.clamp(0.0, @total)
          i = ((@cum.bsearch_index { |c| c > s } || @cum.size) - 1).clamp(0, @segs.size - 1)
          a, b = @segs[i]
          u, l = Site.dir(a, b)
          [Site.lerp(a, b, (s - @cum[i]) / l), u]
        end

        # the plan direction at s; at a corner, the leg that leaves it (so square posts stay square to a leg)
        def heading(s) = at(s)[1]

        # the polyline from s0 to s1 (s0 < s1, at most one lap), with the run's own points in between
        def pieces(s0, s1)
          n = @pts.size
          ds = @cum.first(n)
          ds += ds.map { |d| d + @total } if @closed
          mid = ds.each_with_index.select { |d, _| d > s0 + 1 && d < s1 - 1 }.map { |_, k| @pts[k % n] }
          [at(s0)[0], *mid, at(s1)[0]]
        end

        def stretches(corner = CORNER)
          cs = (0...@pts.size).select { |i| Site.turn_at(@pts, @closed, i) > corner }.map { |i| @cum[i] }
          return ([0.0] + cs + [@total]).uniq.each_cons(2).to_a unless @closed

          cs = [0.0] if cs.empty?
          cs.each_with_index.map { |c, k| [c, k + 1 < cs.size ? cs[k + 1] : cs[0] + @total] }
        end

        # distances of posts: every corner, and evenly between at no more than `spacing`
        def stations(spacing, corner = CORNER)
          out = stretches(corner).flat_map do |s0, s1|
            n = [((s1 - s0) / spacing - 1e-9).ceil, 1].max
            (0...n).map { |k| s0 + (s1 - s0) * k / n }
          end
          @closed ? out : out << @total
        end

        # true when the run turns (more than half a degree) strictly between plan distances s0 and s1
        def turns_between?(s0, s1)
          n = @pts.size
          (0...(@closed ? 2 * n : n)).any? do |k|
            d = @cum[k % n] + (k >= n ? @total : 0)
            d > s0 + 1 && d < s1 - 1 && Site.turn_at(@pts, @closed, k % n) > 0.5 * Math::PI / 180
          end
        end

        # consecutive stations as [from, to] (the last bay of a loop closes onto the first station)
        def bays(st) = @closed ? st.each_with_index.map { |s, k| [s, k + 1 < st.size ? st[k + 1] : st[0] + @total] } : st.each_cons(2).to_a
      end

      # A railing or fence along a run, optionally with a gate: `gate_at` is the gate's centre, measured in plan along the
      # run from its first point, and `gate_width` its clear opening between the two gate posts.
      def fence(ents, path, style: 'picket', height: nil, spacing: nil, closed: false, materials: {}, name: nil, gate_at: nil, gate_width: 1000)
        raise ArgumentError, "style must be one of #{FENCE.keys.join(', ')}" unless FENCE.key?(style)

        height ||= FENCE[style][0]
        spacing ||= FENCE[style][1]
        run = Run.new(path, closed)
        check_turns(path, closed, HALF[style])
        est = { 'balustrade' => run.total / 124, 'picket' => run.total / spacing + run.total / 150, 'glass' => 6 * run.total / spacing,
                'wall' => run.total / spacing }[style]
        cap!(est.round, 'pieces') # a quick estimate first, so a huge run is refused at once
        gate = gate_at && plan_gate(run, style, gate_at.to_f, gate_width.to_f)
        made = (gate ? gate[:pieces] : [[run, closed]]).map { |r, c| fence_parts(r, c, style, height, spacing, materials) }
        parts = made.flat_map(&:first)
        gp, gf = gate ? gate_parts(style, height, gate, materials) : [[], {}]
        parts += gp
        parts = parts.group_by { |x| x[2] }.map { |nm, xs| [merge(xs.map(&:first)), xs[0][1], nm, xs[0][3]] } # one group per part
        facts = { 'style' => style, 'length_m' => (run.length3d / 1000).round(2), 'height_mm' => height.round }.merge(combine(made.map(&:last)))
        facts.merge!(gate[:facts]).merge!(gf) { |_, x, y| "#{x}; #{y}" } if gate
        g = ents.add_group
        g.name = name || { 'balustrade' => 'Balustrade', 'picket' => 'Picket fence', 'glass' => 'Glass railing', 'wall' => 'Boundary wall' }[style]
        parts.each { |m, mat, nm, sm| m.to_group(g.entities, material: mat, name: nm, smooth: sm) unless m.faces.empty? }
        [g, facts]
      end

      # the facts of the pieces either side of a gate as one set: counts and quantities add up, the worst gap wins
      def combine(fs)
        fs.reduce do |a, b|
          a.merge(b) do |k, x, y|
            case k
            when 'max_clear_gap_mm' then [x, y].max
            when 'footing_width_mm', 'gap_under_bottom_rail_mm' then [x, y].min
            when 'warning', 'footing_note' then x == y ? x : "#{x}; #{y}"
            else x.is_a?(Numeric) ? (x + y).round(2) : x
            end
          end
        end
      end

      # The parts of one fence along `run`: [[mesh, material, name, smooth], ...] and its facts.
      def fence_parts(run, closed, style, height, spacing, materials)
        facts = {}
        parts = [] # [mesh, material, name, smooth], built only once everything is planned and under the cap
        case style
        when 'balustrade' # 80 x 80 steel newels at corners, ends and no more than `spacing` apart, a 40 x 40 bottom rail 50 mm
          # above the run, 24 mm round balusters between with every gap 100 mm or less, a 50 mm round handrail on top
          st = run.stations(spacing)
          bars, gaps = infill(run.bays(st), 80, 24, 100)
          cap!(st.size + bars.size, 'newels and balusters')
          parts << [merge(st.map { |s| block(run.at(s)[0], run.heading(s), 80, 80, height - 25) }), materials[:post], 'Newels', false] # up to the handrail's underside
          parts << [merge(bars.map { |s| c = run.at(s)[0]; Shapes.extrude(Shapes.circle(12, 16), height - 85).translate(c[0], c[1], c[2] + 70) }), materials[:post], 'Balusters', true]
          parts << [band(run.pts, closed, [[-20, 50], [20, 50], [20, 90], [-20, 90]]), materials[:post], 'Bottom rail', false]
          parts << [band(run.pts, closed, Shapes.circle(25, 24).map { |x, y| [x, height + y] }), materials[:rail], 'Handrail', true]
          facts['newels'] = st.size
          facts['balusters'] = bars.size
          facts['max_clear_gap_mm'] = (gaps.max || 0).round(1)
          facts['gap_under_bottom_rail_mm'] = 50
        when 'picket' # 90 x 90 posts with 110 x 110 caps, two 40 x 90 rails, 20 x 90 pointed pickets with gaps of 60 mm or less
          st = run.stations(spacing)
          boards, gaps = infill(run.bays(st), 90, 90, 60)
          cap!(st.size + boards.size, 'posts and pickets')
          parts << [merge(st.map { |s| block(run.at(s)[0], run.heading(s), 90, 90, height + 30) }), materials[:post], 'Posts', false]
          parts << [merge(st.map { |s| c = run.at(s)[0]; block([c[0], c[1], c[2] + height + 30], run.heading(s), 110, 110, 20) }), materials[:post], 'Post caps', false]
          parts << [merge([250, height - 250].map { |z| band(run.pts, closed, [[-20, z - 45], [20, z - 45], [20, z + 45], [-20, z + 45]]) }), materials[:rail], 'Rails', false]
          pk = boards.map do |s|
            c, u = run.at(s)
            pointed([c[0] + u[1] * 30, c[1] - u[0] * 30, c[2] + 50], u, 90, 20, height - 100) # on one face of the rails
          end
          parts << [merge(pk), materials[:infill], 'Pickets', false]
          facts['posts'] = st.size
          facts['pickets'] = boards.size
          facts['max_clear_gap_mm'] = (gaps.max || 0).round(1)
        when 'glass' # 50 x 50 steel posts, 12 mm glass from 100 mm up to 50 under the 50 x 50 top rail, held by two clamps
          # each side; a slot too narrow for a pane gets a 10 mm steel filler plate instead
          st = run.stations(spacing, 1 * Math::PI / 180) # a post at every kink: panes are flat toughened glass
          slots = run.bays(st).filter_map { |a, b| [a + 35, b - 35] if b - a - 70 >= 20 } # 10 mm clear each side of a post; no open slot over 90
          panes, plates = slots.partition { |a, b| b - a >= 150 } # glass under 150 mm wide is not worth toughening and fixing
          cap!(st.size + 5 * panes.size + plates.size, 'posts, panes, clamps and plates')
          parts << [merge(st.map { |s| block(run.at(s)[0], run.heading(s), 50, 50, height - 50) }), materials[:post], 'Posts', false]
          gl = panes.map { |a, b| band(run.pieces(a, b), false, [[-6, 100], [6, 100], [6, height - 100], [-6, height - 100]]) }
          parts << [merge(gl), materials[:infill], 'Glass', false]
          fp = plates.map { |a, b| band(run.pieces(a, b), false, [[-5, 100], [5, 100], [5, height - 100], [-5, height - 100]]) }
          parts << [merge(fp), materials[:post], 'Filler plates', false]
          cl = panes.flat_map do |a, b| # 40 x 30 x 60 clamps from the post face 30 mm onto the glass, low and high
            [a + 10, b - 10].product([250, height - 310]).map { |s, z| c = run.at(s)[0]; block([c[0], c[1], c[2] + z], run.heading(s), 40, 30, 60) }
          end
          parts << [merge(cl), materials[:post], 'Clamps', false]
          parts << [band(run.pts, closed, [[-25, height - 50], [25, height - 50], [25, height], [-25, height]]), materials[:rail], 'Top rail', false]
          facts['posts'] = st.size
          facts['glass_panels'] = panes.size
          facts['glass_m2'] = (panes.sum { |a, b| b - a } * (height - 200) / 1e6).round(2)
          facts['clamps'] = cl.size
          facts['filler_plates'] = plates.size
          if plates.size > panes.size # a tight arc drawn with many short edges: posts at every kink leave no room for glass
            facts['warning'] = "#{plates.size} slots are under 150 mm and got steel plates: for glass, make the edges between kinks 220 mm or longer (on a curve, fewer, longer edges)"
          end
        when 'wall' # 230 masonry wall on a 230 x 300 foundation wall and a 600 x 300 concrete footing 600 mm down,
          # 350 x 350 piers from the footing with 400 x 400 x 60 caps, 300 x 50 coping
          raise ArgumentError, 'a boundary wall run needs at least 700 mm (a pier at each end)' if !closed && run.total < 700

          st = run.stations(spacing)
          cap!(st.size, 'piers')
          fw = begin # the 600 footing, or 300 where short returns would fold a 600 one over itself
            check_turns(run.pts, closed, 300)
            600
          rescue ArgumentError
            300
          end
          parts << [band(run.pts, closed, [[-fw / 2, -600], [fw / 2, -600], [fw / 2, -300], [-fw / 2, -300]]), materials[:footing], 'Footing', false]
          if fw < 600 # a 300 footing is narrower than a pier: each pier gets its own 600 x 600 pad
            parts << [merge(st.map { |q| c = run.at(q)[0]; block([c[0], c[1], c[2] - 600], run.heading(q), 600, 600, 300) }), materials[:footing], 'Pier pads', false]
          end
          parts << [band(run.pts, closed, [[-115, -300], [115, -300], [115, 0], [-115, 0]]), materials[:infill], 'Foundation wall', false]
          parts << [band(run.pts, closed, [[-115, 0], [115, 0], [115, height - 50], [-115, height - 50]]), materials[:infill], 'Wall', false]
          parts << [merge(st.map { |s| c = run.at(s)[0]; block([c[0], c[1], c[2] - 300], run.heading(s), 350, 350, height + 400) }), materials[:post], 'Piers', false]
          parts << [merge(st.map { |s| c = run.at(s)[0]; block([c[0], c[1], c[2] + height + 100], run.heading(s), 400, 400, 60) }), materials[:rail], 'Pier caps', false]
          parts << [band(run.pts, closed, [[-150, height - 50], [150, height - 50], [150, height], [-150, height]]), materials[:rail], 'Coping', false]
          net = [run.total - 350 * st.size + (closed ? 0 : 350), 0].max # less the piers (an open run's end piers are half outside it)
          facts['piers'] = st.size
          # a vertical face on a slope is a parallelogram: its area is plan length x height
          facts['wall_m2'] = (net * (height - 50) / 1e6).round(2) # above ground, net of the piers
          facts['wall_m3'] = (net * (height - 50) * 230 / 1e9).round(2)
          facts['foundation_wall_m3'] = (net * 300 * 230 / 1e9).round(2)
          facts['footing_m3'] = (run.total * fw * 300 / 1e9).round(2)
          facts['footing_width_mm'] = fw
          facts['footing_note'] = 'narrowed to 300 along the whole run because of a short return; piers stand on 600 x 600 pads (widen the long legs by hand if needed)' if fw < 600
          facts['pier_pads'] = fw < 600 ? st.size : 0
          facts['pier_m3'] = (st.size * 350 * 350 * (height + 400) / 1e9).round(2)
        end
        [parts, facts]
      end

      # Where a gate goes: the fence either side of it (each ending in a gate post) and the two post faces the gate hangs
      # between. The gate needs a straight stretch and enough fence left on each side for its own posts.
      def plan_gate(run, style, at, width)
        raise ArgumentError, 'gate_width must be 600 - 5000 mm' unless width.between?(600, 5000)

        pw = POST[style]
        span = width + pw # gate post centre to gate post centre
        least = style == 'wall' ? 700 : 2 * pw
        if run.closed
          g0 = (at - span / 2.0) % run.total
          g1 = g0 + span
          rest = [[g1, g0 + run.total]]
        else
          g0 = at - span / 2.0
          g1 = at + span / 2.0
          rest = [[0.0, g0], [g1, run.total]]
        end
        short = rest.map { |a, b| b - a }.min
        if short < least
          raise ArgumentError, "a #{width.round} mm gate centred #{at.round} mm along the run leaves #{[short, 0].max.round} mm of #{style} on one side; " \
                               "it needs at least #{least} mm there: move the gate (gate_at is its centre, measured along the run from its first point)"
        end
        raise ArgumentError, 'a gate needs a straight stretch: the run turns inside the gate opening; move the gate along the run' if run.turns_between?(g0, g1)

        a = run.at(g0 + pw / 2.0)[0]
        b = run.at(g1 - pw / 2.0)[0]
        { pieces: rest.map { |x, y| [Run.new(run.pieces(x, y), false), false] }, a: a, b: b, width: width,
          facts: { 'gate_clear_mm' => width.round, 'gate_leaves' => width > 1800 ? 2 : 1, 'gate_at_m' => (at / 1000).round(2),
                   'gate_centre_mm' => run.at(at)[0].map(&:round), 'run_start_mm' => run.pts[0].map(&:round),
                   'gate_note' => 'length_m includes the gate opening; wall, footing, rails and coping stop at the gate posts' } }
      end

      # A framed gate between two post faces: one leaf, or two meeting in the middle past 1800 mm. Stiles and three rails
      # 50 x 50, infill in the fence's style (pointed pickets, 20 mm bars at gaps of 100 or less, or 12 mm glass), two hinges
      # a leaf and a latch. The leaf hangs level, 50 mm over the higher end of the ground under it.
      def gate_parts(style, height, gate, materials)
        a, b = gate[:a], gate[:b]
        u, len = dir(a, b)
        ground = ->(t) { a[2] + (b[2] - a[2]) * t / len }
        h = style == 'picket' ? height - 150 : height - 50 # a picket gate's frame stays under its board tops, level with the fence's
        at = ->(t, z) { [a[0] + u[0] * t, a[1] + u[1] * t, z] }
        leaves = len > 1800 ? [[10, len / 2 - 5], [len / 2 + 5, len - 10]] : [[10, len - 10]] # 10 mm at hinges and latch
        stiles, rails, fill, hw = [], [], [], [] # stiles and rails apart: in one group their touching faces would merge
        gaps = []
        leaves.each_with_index do |(s0, s1), i|
          lo, hi = [ground.call(s0), ground.call(s1)].minmax
          zb = hi + 50 # each leaf hangs level, 50 mm over the higher end of the ground under it
          gaps << zb - lo
          mid = (s0 + s1) / 2
          stiles << block(at.call(s0 + 25, zb), u, 50, 50, h) << block(at.call(s1 - 25, zb), u, 50, 50, h)
          zs = style == 'glass' ? [zb, zb + h - 50] : [zb, zb + h / 2 - 25, zb + h - 50] # no middle rail through a glass pane
          zs.each { |z| rails << block(at.call(mid, z), u, s1 - s0 - 100, 50, 50) } # between the stiles
          case style
          when 'picket'
            boards, = infill([[s0, s1]], 0, 90, 60)
            fill.concat(boards.map { |t| c = at.call(t, zb); pointed([c[0] + u[1] * 30, c[1] - u[0] * 30, zb], u, 90, 20, height - 100) })
          when 'glass'
            fill << block(at.call(mid, zb + 50), u, s1 - s0 - 100, 12, h - 100)
          else
            bars, = infill([[s0 + 25, s1 - 25]], 50, 20, 100)
            fill.concat(bars.map { |t| block(at.call(t, zb + 50), u, 20, 20, h - 100) })
          end
          hinge = i.zero? ? s0 - 5 : s1 + 5 # in the gap beside the post, into the post face
          [zb + 150, zb + h - 250].each { |z| hw << block(at.call(hinge, z), u, 30, 60, 100) }
          if i.zero?
            hw << block(at.call(s1 - 25, zb + h / 2 + 50), u, 60, 70, 40) # latch on the closing stile
          else # drop bolt on the second leaf's closing stile, on the face away from the infill, from 50 into the ground to 300 up
            gz = ground.call(s0 + 25) - 50
            c = at.call(s0 + 25, gz)
            hw << block([c[0] - u[1] * 35, c[1] + u[0] * 35, gz], u, 20, 20, zb + 300 - gz)
          end
        end
        facts = { 'gate_ground_gap_mm' => gaps.max.round }
        if gaps.max > 100 && %w[balustrade glass].include?(style)
          facts['warning'] = "the gate leaves #{gaps.max.round} mm under its low end on this slope, more than the 100 mm a guarding railing should: " \
                             'level the ground at the gate or use a narrower gate'
        end
        [[[merge(stiles), materials[:post], 'Gate stiles', false], [merge(rails), materials[:post], 'Gate rails', false],
          [merge(fill), %w[picket glass].include?(style) ? materials[:infill] : materials[:post], 'Gate infill', false],
          [merge(hw), materials[:hardware] || materials[:post], 'Gate hardware', false]], facts]
      end

      # A mitred offset of `half` mm reaches half * tan(turn / 2) along each leg from a corner; where the reaches from
      # both ends of a leg add up to more than the leg, the offset folds over itself. Refused rather than built wrong.
      def check_turns(path, closed, half)
        n = path.size
        turns = (0...n).map { |i| turn_at(path, closed, i) }
        reach = turns.map { |t| half * Math.tan([t, Math::PI * 0.9].min / 2) }
        segs(path, closed).each_with_index do |(a, b), i|
          j = (i + 1) % n
          bad = [i, j].find { |k| turns[k] >= Math::PI * 0.9 }
          bad ||= (reach[i] > reach[j] ? i : j) if reach[i] + reach[j] > dir(a, b)[1] + 1
          next unless bad

          raise ArgumentError, "the run turns #{(turns[bad] * 180 / Math::PI).round} degrees at #{path[bad].first(2).map(&:round).inspect} mm with legs too short " \
                               "for a width of #{(2 * half).round} mm: draw that corner as an arc (several short edges) or make it narrower"
        end
      end

      # Carriageway with its edges at the run and a 2.5 % camber up to the crown, half-battered kerbs both sides,
      # footpaths falling 1 in 40 back to the kerb, a dashed centre line and solid edge lines, mitred at corners.
      # The camber, fall and kerb section are defaults: check them against the project's road standard.
      def road(ents, path, width: 7000, footpath: 1500, kerb: true, markings: true, depth: 200, closed: false, materials: {}, name: nil)
        run = Run.new(path, closed)
        cap!((run.total / 7500).round, 'centre-line dashes')
        kw, kh = kerb ? [150, 150] : [0, 0]
        half = width / 2.0
        outer = half + kw + footpath
        check_turns(path, closed, outer)
        crown = half * 0.025
        cz = ->(x) { crown * (1 - x.abs / half) } # the carriageway's top, x across from the centre
        fall = footpath / 40.0
        last = closed ? run.total - 7500 : run.total - 3000 # a loop keeps its 4.5 m gap back to the first dash
        starts = markings ? (0..(last / 7500).floor).map { |k| k * 7500.0 } : [] # 3 m dashes, 4.5 m gaps
        cap!(starts.size, 'centre-line dashes')
        strip = ->(prof) { band(run.pts, closed, prof) }
        side = ->(prof) { [strip.call(prof), strip.call(prof.map { |x, z| [-x, z] })] } # right side and its mirror
        g = ents.add_group
        g.name = name || "Road #{(width / 1000.0).round(1)} m"
        e = g.entities
        strip.call([[-half, -depth], [half, -depth], [half, 0], [0, crown], [-half, 0]]).to_group(e, material: materials[:carriageway], name: 'Carriageway', smooth: false)
        if kerb # 25 mm batter on the road face
          merge(side.call([[half, -depth], [half + kw, -depth], [half + kw, kh], [half + 25, kh], [half, kh - 25]])).to_group(e, material: materials[:kerb], name: 'Kerbs', smooth: false)
        end
        if footpath.positive?
          merge(side.call([[half + kw, -depth], [outer, -depth], [outer, kh + fall], [half + kw, kh]])).to_group(e, material: materials[:footpath], name: 'Footpaths', smooth: false)
        end
        unless starts.empty? # 100 mm wide, 3 mm proud at the crown, following the run's slope and curves
          dash = [[-50, cz.call(50)], [0, crown], [50, cz.call(50)], [50, cz.call(50) + 3], [0, crown + 3], [-50, cz.call(50) + 3]] # on the crown
          merge(starts.map { |s| band(run.pieces(s, s + 3000), false, dash) }).to_group(e, material: materials[:marking], name: 'Centre line', smooth: false)
        end
        if markings && half > 1000 # 100 mm solid lines 150 mm in from each edge
          x0, x1 = half - 250, half - 150
          merge(side.call([[x0, cz.call(x0)], [x1, cz.call(x1)], [x1, cz.call(x1) + 3], [x0, cz.call(x0) + 3]])).to_group(e, material: materials[:marking], name: 'Edge lines', smooth: false)
        end
        l3 = run.length3d
        [g, { 'length_m' => (l3 / 1000).round(2), 'carriageway_m2' => (l3 * width / 1e6).round(2),
              'kerb_m' => kerb ? (2 * l3 / 1000).round(2) : 0, 'footpath_m2' => (2 * l3 * footpath / 1e6).round(2),
              'width_mm' => width.round, 'overall_mm' => (2 * outer).round, 'centre_line_dashes' => starts.size,
              'edge_line_m' => markings && half > 1000 ? (2 * l3 / 1000).round(2) : 0, 'camber_crown_mm' => crown.round(1),
              'footpath_fall' => footpath.positive? ? '1 in 40 to the kerb' : 'none' }]
      end
    end
  end
end
