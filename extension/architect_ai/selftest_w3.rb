# Wave 3 self-test: every modelling tool on a real scenario with assertions on the resulting geometry, plus the
# recipe runner (one undo, abort on error, validation). Steps are lambdas taking `nxt`, like SelfTest.w1_steps; each
# scenario builds its geometry at the model root and erases it again, so the steps are safe to append to the run.
# Append  SelfTestW3.steps  at the END of SelfTest.default_steps (modelling_tools purge touches unused definitions).
module ArchitectAI
  module SelfTestW3
    MT = ModellingTools

    # Records start / commit / abort on the model: a recipe must be exactly one operation.
    module W3OpLog
      def self.log = (@log ||= [])

      def start_operation(*a)
        W3OpLog.log << [:start, a[0]]
        super
      end

      def commit_operation(*a)
        W3OpLog.log << [:commit]
        super
      end

      def abort_operation(*a)
        W3OpLog.log << [:abort]
        super
      end
    end

    def self.model = Sketchup.active_model

    def self.scratch
      m = model
      before = m.entities.map(&:entityID)
      begin
        yield m
      ensure
        m.entities.to_a.each { |e| e.erase! if e.valid? && !before.include?(e.entityID) }
      end
    end

    # a named step: the block gets the model and returns [ok, detail]; errors become a failed step with the line
    def self.t(name)
      SelfTest.sync(name) do
        begin
          scratch { |m| yield m }
        rescue StandardError => e
          [false, "#{e.class}: #{e.message} at #{e.backtrace&.first}"]
        end
      end
    end

    def self.chk(problems, info)
      [problems.empty?, problems.empty? ? info : problems.join('; ')]
    end

    def self.near(a, b, tol)
      (a - b).abs <= tol
    end

    def self.vmm(g) = g.volume * 25.4**3 # cubic inches -> mm3
    def self.sz(e) = [e.bounds.width, e.bounds.height, e.bounds.depth].map { |v| v.to_mm.round(2) }
    def self.mn(e) = e.bounds.min.to_a.map { |v| v.to_mm.round(2) }
    def self.mx(e) = e.bounds.max.to_a.map { |v| v.to_mm.round(2) }

    def self.fails
      yield
      false
    rescue MT::ToolError
      true
    end

    def self.box(ents, x, y, z, w, d, h)
      MT.obox(ents, Geom::Point3d.new(x.mm, y.mm, z.mm), X_AXIS, Y_AXIS, Z_AXIS, w.mm, d.mm, h.mm)
    end

    # an 800 x 300 x 18 mm board from a rectangle face
    def self.board(m, w = 800, d = 300, t = 18, kind: 'shelf')
      f = MT.apply_rect_face(m, origin: [0, 0, 0], w: w, h: d, plane: 'xy')[:entity]
      MT.apply_panel_from_face(m, f, t: t, kind: kind, toward: [0, 0, 1], keep_source: false)[:entity]
    end

    # the six faces of a box group, optionally without one ('top')
    def self.box_faces(ge, w, d, h, skip: nil)
      pts = ->(a) { a.map { |x, y, z| Geom::Point3d.new(x.mm, y.mm, z.mm) } }
      faces = { 'bottom' => [[0, 0, 0], [w, 0, 0], [w, d, 0], [0, d, 0]], 'top' => [[0, 0, h], [w, 0, h], [w, d, h], [0, d, h]],
                'front' => [[0, 0, 0], [w, 0, 0], [w, 0, h], [0, 0, h]], 'back' => [[0, d, 0], [w, d, 0], [w, d, h], [0, d, h]],
                'left' => [[0, 0, 0], [0, d, 0], [0, d, h], [0, 0, h]], 'right' => [[w, 0, 0], [w, d, 0], [w, d, h], [w, 0, h]] }
      faces.each { |k, v| ge.add_face(pts.call(v)) unless k == skip }
    end

    def self.parts(m, before)
      m.entities.grep(Sketchup::Group).select { |g| !before.include?(g.entityID) && g.get_attribute('ai_part', 'part') }
    end

    def self.steps
      [
        t('w3_panel_from_face') do |m|
          faces0 = m.entities.grep(Sketchup::Face).size
          f = MT.apply_rect_face(m, origin: [0, 0, 0], w: 800, h: 300, plane: 'xy')[:entity]
          r = MT.apply_panel_from_face(m, f, t: 18, kind: 'shelf', toward: [0, 0, 1], keep_source: false)
          g = r[:entity]
          p = []
          p << "size #{sz(g)}" unless sz(g) == [800.0, 300.0, 18.0]
          p << 'not a solid' unless g.manifold?
          p << "volume #{vmm(g).round}" unless near(vmm(g), 800 * 300 * 18, 50)
          rec = %w[part board t len wid band grain kind ops hw].map { |k| g.get_attribute('ai_part', k) }
          p << "ai_part #{rec.inspect}" unless rec[0] == 'Shelf' && rec[2] == 18.0 && rec[3] == 800.0 && rec[4] == 300.0 && rec[7] == 'shelf' && rec[8] == '[]' && rec[9] == '[]'
          p << 'source face was not erased' unless m.entities.grep(Sketchup::Face).size == faces0
          p << 'extruded the wrong way (toward +z)' unless mn(g)[2] == 0.0 && mx(g)[2] == 18.0
          chk(p, "800 x 300 x 18 board, ai_part #{rec[0]}/#{rec[7]}, #{vmm(g).round} mm3")
        end,
        t('w3_panel_from_face_with_hole') do |m|
          ents = m.entities
          pts = ->(x0, y0, x1, y1) { [[x0, y0], [x1, y0], [x1, y1], [x0, y1]].map { |x, y| Geom::Point3d.new(x.mm, y.mm, 0) } }
          ents.add_face(pts.call(0, 0, 800, 300))
          h = ents.add_face(pts.call(350, 100, 450, 200))
          h.erase! if h
          f = ents.grep(Sketchup::Face).max_by(&:area)
          g = MT.apply_panel_from_face(m, f, t: 18, toward: [0, 0, 1])[:entity]
          want = (800 * 300 - 100 * 100) * 18
          chk(near(vmm(g), want, want * 0.005) && g.manifold? ? [] : ["volume #{vmm(g).round} != #{want} or not solid"], "hole kept, #{vmm(g).round} mm3")
        end,
        t('w3_drill') do |m|
          b = board(m)
          v0 = vmm(b)
          r1 = MT.apply_drill(m, b, [400, 150, 18], [0, 0, 1], dia: 8, depth: 10)
          b1 = r1[:entity]
          v1 = vmm(b1)
          d1 = v0 - v1
          r2 = MT.apply_drill(m, b1, [200, 150, 18], [0, 0, 1], dia: 8, depth: 30)
          b2 = r2[:entity]
          d2 = v1 - vmm(b2)
          ops = MT.ops_of(b2)
          p = []
          p << "blind hole removed #{d1.round(1)} mm3" unless d1 > 450 && d1 < 550
          p << "through hole removed #{d2.round(1)} mm3" unless d2 > 850 && d2 < 950
          p << "ops #{ops.inspect}" unless ops.size == 2 && ops.all? { |o| o['op'] == 'drill' }
          p << 'not solid after drilling' unless b2.manifold?
          p << 'ai_part lost' unless b2.get_attribute('ai_part', 'kind') == 'shelf'
          chk(p, "blind #{d1.round} mm3, through #{d2.round} mm3, 2 ops recorded")
        end,
        t('w3_groove_rabbet') do |m|
          b = board(m)
          v0 = vmm(b)
          g1 = MT.apply_groove(m, b, [200, 0, 18], [200, 300, 18], [0, 0, 1], width: 8, depth: 6)[:entity]
          v1 = vmm(g1)
          d1 = v0 - v1
          g2 = MT.apply_rabbet(m, g1, [0, 0, 18], [0, 300, 18], [0, 0, 1], [1, 0, 0], width: 9, depth: 9)[:entity]
          d2 = v1 - vmm(g2)
          ops = MT.ops_of(g2).map { |o| o['op'] }
          p = []
          p << "groove removed #{d1.round(1)} (want 14400)" unless near(d1, 8 * 6 * 300, 144)
          p << "rabbet removed #{d2.round(1)} (want 24300)" unless near(d2, 9 * 9 * 300, 243)
          p << "ops #{ops.inspect}" unless ops == %w[groove rabbet]
          p << 'not solid' unless g2.manifold?
          p << "bounds changed #{sz(g2)}" unless sz(g2) == [800.0, 300.0, 18.0]
          chk(p, "groove #{d1.round} mm3, rabbet #{d2.round} mm3")
        end,
        t('w3_round_corner') do |m|
          b = board(m)
          v0 = vmm(b)
          g = MT.apply_round_corner(m, b, corner: [2, 2, 18], radius: 25, axis: [0, 0, 1])[:entity]
          d = v0 - vmm(g)
          p = []
          p << "removed #{d.round(1)} mm3 (want ~2450)" unless d > 2400 && d < 2500
          p << 'not solid' unless g.manifold?
          p << "bounds changed #{sz(g)}" unless sz(g) == [800.0, 300.0, 18.0]
          p << 'faces did not increase' unless g.entities.grep(Sketchup::Face).size > 6
          p << 'oversized radius accepted' unless fails { MT.apply_round_corner(m, g, corner: [800, 300, 18], radius: 400) }
          chk(p, "corner R25 removed #{d.round} mm3")
        end,
        t('w3_edge_profile') do |m|
          b = board(m)
          v0 = vmm(b)
          ring = MT.pick_edges(b, 'top')
          b2 = board(m)
          b2.transform!(Geom::Transformation.translation([0, 0, 500.mm]))
          v20 = vmm(b2)
          r2 = MT.apply_edge_profile(m, b2, MT.pick_edges(b2, 'top'), profile: 'chamfer', size: 3)[:entity]
          dr = v20 - vmm(r2) # the closed ring of four top edges: 4.5 mm2 x 2200 mm less four corner overlaps of 9 mm3
          edges = ring.sort_by { |e| -e.length }.first(2) + [ring.min_by(&:length)] # 800, 800 and one 300: an open chain
          g = MT.apply_edge_profile(m, b, edges, profile: 'chamfer', size: 3)[:entity]
          vg = vmm(g)
          d = v0 - vg
          g2 = MT.apply_edge_profile(m, g, MT.pick_edges(g, 'bottom').sort_by { |e| -e.length }.first(2), profile: 'ovolo', size: 2)[:entity]
          d2 = vg - vmm(g2)
          p = []
          p << "top edges #{ring.size}" unless ring.size == 4
          p << "ring chamfer removed #{dr.round(1)} (want ~9864)" unless dr > 9750 && dr < 9950 && r2.manifold?
          p << "chamfer removed #{d.round(1)} (want ~8532: 4.5 mm2 x 1900 mm less two corner overlaps)" unless d > 8400 && d < 8600
          p << "ovolo removed #{d2.round(1)} (want ~1373: 0.858 x 4 mm2 x 1600 mm)" unless d2 > 1250 && d2 < 1450
          p << 'not solid' unless g2.manifold?
          chk(p, "ring chamfer 3 mm #{dr.round} mm3, chain chamfer 3 mm #{d.round} mm3, ovolo 2 mm #{d2.round} mm3")
        end,
        t('w3_align') do |m|
          a = box(m.entities, 0, 0, 0, 100, 100, 100)
          b = box(m.entities, 500, 300, 50, 200, 100, 100)
          c = box(m.entities, 1000, 600, 200, 50, 100, 100)
          MT.apply_align(m, [a, b, c], axis: 'x', mode: 'min')
          xs = [a, b, c].map { |e| mn(e)[0] }
          MT.apply_align(m, [a, b, c], axis: 'z', mode: 'max')
          zs = [a, b, c].map { |e| mx(e)[2] }
          MT.apply_align(m, [a, b], axis: 'y', mode: 'center')
          cy = [a, b].map { |e| e.bounds.center.y.to_mm.round(2) }
          p = []
          p << "min x #{xs.inspect}" unless xs.all? { |v| v == 0.0 }
          p << "max z #{zs.inspect}" unless zs.all? { |v| v == 100.0 }
          p << "center y #{cy.inspect}" unless cy[0] == cy[1]
          p << 'a single object accepted' unless fails { MT.apply_align(m, [a], axis: 'x') }
          chk(p, 'min x, max z and center y aligned to the first object')
        end,
        t('w3_distribute') do |m|
          a = box(m.entities, 0, 0, 0, 100, 100, 100)
          b = box(m.entities, 150, 0, 0, 100, 100, 100)
          c = box(m.entities, 1000, 0, 0, 100, 100, 100)
          r = MT.apply_distribute(m, [a, b, c], axis: 'x')
          xs = [a, b, c].map { |e| mn(e)[0] }
          MT.apply_distribute(m, [a, b, c], axis: 'x', gap: 50)
          xs2 = [a, b, c].map { |e| mn(e)[0] }
          p = []
          p << "equal gaps: #{xs.inspect}" unless xs == [0.0, 500.0, 1000.0] && near(r[:gap_mm], 400, 0.01)
          p << "fixed gap: #{xs2.inspect}" unless xs2 == [0.0, 150.0, 300.0]
          chk(p, "gap #{r[:gap_mm]} mm, then fixed 50 mm")
        end,
        t('w3_mirror') do |m|
          g0 = m.entities.grep(Sketchup::Group).size
          a = box(m.entities, 100, 0, 0, 100, 50, 80)
          a.set_attribute('ai_w3', 'tag', 'orig')
          r = MT.apply_mirror(m, [a], point: [1000, 0, 0], axis: 'x', copy: true)
          c = r[:entity]
          n_groups = m.entities.grep(Sketchup::Group).size
          r2 = MT.apply_mirror(m, [a], point: [0, 0, 0], axis: 'x', copy: false)
          p = []
          p << "copy x #{mn(c)[0]}..#{mx(c)[0]}" unless near(mn(c)[0], 1800, 0.01) && near(mx(c)[0], 1900, 0.01)
          p << "groups #{n_groups - g0}" unless n_groups - g0 == 2
          p << 'attributes not copied' unless c.get_attribute('ai_w3', 'tag') == 'orig'
          p << "moved original #{mn(a)[0]}..#{mx(a)[0]}" unless near(mn(a)[0], -200, 0.01) && near(mx(a)[0], -100, 0.01)
          p << 'mirrored copy is not solid' unless c.manifold?
          chk(p, 'copy at 1800..1900 mm, original mirrored to -200..-100 mm')
        end,
        t('w3_array_along_path') do |m|
          a = box(m.entities, 0, 0, 0, 100, 100, 100)
          r = MT.apply_array_along_path(m, a, path: [[0, 1000, 0], [2000, 1000, 0]], spacing: 500)
          xs = r[:entities].map { |e| e.bounds.center.x.to_mm.round(1) }
          ys = r[:entities].map { |e| e.bounds.center.y.to_mm.round(1) }
          zs = r[:entities].map { |e| e.bounds.min.z.to_mm.round(1) }
          p = []
          p << "count #{r[:count]}" unless r[:count] == 5
          p << "x #{xs.inspect}" unless xs == [0.0, 500.0, 1000.0, 1500.0, 2000.0]
          p << "y/z #{ys.uniq} #{zs.uniq}" unless ys.uniq == [1000.0] && zs.uniq == [0.0]
          p << 'copies do not share one definition' unless r[:entities].map { |e| e.definition.entityID }.uniq.size == 1
          chk(p, '5 copies every 500 mm on the path, bottom-centre on the line')
        end,
        t('w3_smart_offset') do |m|
          ents = m.entities
          pts = ->(x0, y0, x1, y1) { [[x0, y0], [x1, y0], [x1, y1], [x0, y1]].map { |x, y| Geom::Point3d.new(x.mm, y.mm, 0) } }
          ents.add_face(pts.call(0, 0, 1000, 600))
          h = ents.add_face(pts.call(400, 200, 600, 400))
          h.erase! if h
          f = ents.grep(Sketchup::Face).max_by(&:area)
          r_in = MT.apply_smart_offset(m, f, distance: 50)
          r_out = MT.apply_smart_offset(m, f, distance: -50)
          p = []
          p << "inward area #{r_in[:area_m2]} (want 0.36)" unless near(r_in[:area_m2], 0.36, 0.0005)
          p << "outward area #{r_out[:area_m2]} (want 0.76)" unless near(r_out[:area_m2], 0.76, 0.0005)
          p << "holes #{r_in[:holes]}" unless r_in[:holes] == 1
          p << "result size #{sz(r_out[:entity])}" unless sz(r_out[:entity]) == [1100.0, 700.0, 0.0]
          p << 'too-large offset accepted' unless fails { MT.apply_smart_offset(m, f, distance: 400) }
          chk(p, "in #{r_in[:area_m2]} m2, out #{r_out[:area_m2]} m2, hole kept")
        end,
        t('w3_wall') do |m|
          w = MT.apply_wall(m, [0, 0, 0], [4000, 0, 0], kind: 'external', height: 2700)
          i = MT.apply_wall(m, [0, 1000, 0], [4000, 1000, 0], kind: 'internal')
          f = MT.apply_wall(m, [0, 2000, 0], [4000, 2000, 0], kind: 'fallback')
          l = MT.apply_wall(m, [0, 3000, 0], [4000, 3000, 0], kind: 'internal', justify: 'left')
          g = w[:entity]
          p = []
          p << "external #{sz(g)}" unless sz(g) == [4000.0, 230.0, 2700.0]
          p << "internal #{sz(i[:entity])}" unless sz(i[:entity])[1] == 150.0 && sz(i[:entity])[2] == 2700.0
          p << "fallback #{sz(f[:entity])}" unless sz(f[:entity])[1] == 115.0
          p << "left y #{mn(l[:entity])[1]}..#{mx(l[:entity])[1]}" unless mn(l[:entity])[1] == 3000.0 && mx(l[:entity])[1] == 3150.0
          p << "centre y #{mn(g)[1]}" unless mn(g)[1] == -115.0
          p << "volume #{vmm(g).round}" unless near(vmm(g), 4000 * 230 * 2700, 4000 * 230 * 2700 * 1e-4)
          p << 'attributes' unless g.get_attribute('ai_w3', 'type') == 'wall' && g.get_attribute('ai_w3', 'thickness_mm') == 230.0
          p << 'bad kind accepted' unless fails { MT.apply_wall(m, [0, 0, 0], [1000, 0, 0], kind: 'bogus') }
          chk(p, 'external 230, internal 150, fallback 115, justify left, volume exact')
        end,
        t('w3_opening') do |m|
          wall = MT.apply_wall(m, [0, 0, 0], [4000, 0, 0], kind: 'external', height: 2700)[:entity]
          v0 = vmm(wall)
          r = MT.apply_opening(m, wall, point: [2000, -115, 0], normal: [0, -1, 0], width: 900, height: 2100, kind: 'door')
          w1 = r[:entity]
          l = r[:lintel]
          v1 = vmm(w1)
          d1 = v0 - v1
          r2 = MT.apply_opening(m, w1, point: [1000, -115, 0], normal: [0, -1, 0], width: 600, height: 1200, kind: 'window')
          w2 = r2[:entity]
          d2 = v1 - vmm(w2)
          wy = MT.apply_wall(m, [5000, 0, 0], [5000, 3000, 0], kind: 'external')[:entity]
          vy = vmm(wy)
          ry = MT.apply_opening(m, wy, point: [4885, 1500, 0], normal: [-1, 0, 0], width: 800, height: 2000)
          dy = vy - vmm(ry[:entity])
          p = []
          p << "door removed #{d1.round} (want #{900 * 2100 * 230})" unless near(d1, 900 * 2100 * 230, 900 * 2100 * 230 * 0.001)
          p << "window removed #{d2.round} (want #{600 * 1200 * 230})" unless near(d2, 600 * 1200 * 230, 600 * 1200 * 230 * 0.001)
          p << "wall along y removed #{dy.round} (want #{800 * 2000 * 230})" unless near(dy, 800 * 2000 * 230, 800 * 2000 * 230 * 0.001)
          p << "lintel #{sz(l)} z #{mn(l)[2]}" unless sz(l) == [1200.0, 230.0, 150.0] && mn(l)[2] == 2100.0
          p << 'wall no longer solid' unless w2.manifold? && ry[:entity].manifold?
          p << "window lintel z #{mn(r2[:lintel])[2]}" unless mn(r2[:lintel])[2] == 2100.0
          ops = JSON.parse(w2.get_attribute('ai_w3', 'openings'))
          p << "openings #{ops.map { |o| o['kind'] }}" unless ops.map { |o| o['kind'] } == %w[door window]
          p << 'wall attributes lost' unless w2.get_attribute('ai_w3', 'type') == 'wall'
          p << 'opening beyond the wall accepted' unless fails { MT.apply_opening(m, w2, point: [100, -115, 0], normal: [0, -1, 0], width: 900, height: 2100) }
          p << 'opening taller than the wall accepted' unless fails { MT.apply_opening(m, w2, point: [3200, -115, 0], normal: [0, -1, 0], width: 900, height: 2700) }
          chk(p, "door #{d1.round} mm3 + lintel 1200 x 230 x 150, window sill 900, wall along y")
        end,
        t('w3_roof') do |m|
          g = MT.apply_roof(m, [0, 0, 6000, 4000, 2700], kind: 'gable', pitch: 30, overhang: 500)
          rg = g[:entity]
          rise = 2500 * Math.tan(30 * Math::PI / 180)
          v_gable = 0.5 * 5000 * rise * 7000
          ents = m.entities
          fc = ents.add_face([[0, 0], [6000, 0], [6000, 4000], [0, 4000]].map { |x, y| Geom::Point3d.new(x.mm, y.mm, 2700.mm) })
          h = MT.apply_roof(m, fc, kind: 'hip', pitch: 30, overhang: 500)
          rh = h[:entity]
          v_hip = rise * 5000 * (2 * 7000 + 2000) / 6.0
          p = []
          p << "gable size #{sz(rg)}" unless near(sz(rg)[0], 7000, 0.1) && near(sz(rg)[1], 5000, 0.1) && near(sz(rg)[2], rise, 0.5)
          p << "gable volume #{vmm(rg).round} (want #{v_gable.round})" unless near(vmm(rg), v_gable, v_gable * 0.005) && rg.manifold?
          p << "hip volume #{vmm(rh).round} (want #{v_hip.round})" unless near(vmm(rh), v_hip, v_hip * 0.01) && rh.manifold?
          p << "hip base z #{mn(rh)[2]}" unless near(mn(rh)[2], 2700, 0.01)
          p << 'volume negative (inward faces)' unless rh.volume > 0
          p << 'steep pitch accepted' unless fails { MT.apply_roof(m, [0, 0, 6000, 4000, 2700], pitch: 70) }
          chk(p, "gable rise #{rise.round} mm, volumes gable #{v_gable.round} / hip #{v_hip.round} mm3")
        end,
        t('w3_room_areas') do |m|
          fa = MT.apply_rect_face(m, origin: [0, 0, 0], w: 4000, h: 3000, plane: 'xy', room: 'Living')[:entity]
          gb = m.entities.add_group
          gb.name = 'Room B'
          gb.entities.add_face([[0, 5000], [2000, 5000], [2000, 7500], [0, 7500]].map { |x, y| Geom::Point3d.new(x.mm, y.mm, 0) })
          r = MT.apply_room_areas(m, [fa, gb])
          tbl = JSON.parse(m.get_attribute('ai_w3', 'room_table'))
          p = []
          p << "rows #{r[:rows].map { |x| [x[:name], x[:area_m2]] }}" unless r[:rows].map { |x| x[:area_m2] } == [12.0, 5.0]
          p << "names #{r[:rows].map { |x| x[:name] }}" unless r[:rows].map { |x| x[:name] } == ['Living', 'Room B']
          p << "total #{r[:total_m2]}" unless r[:total_m2] == 17.0
          p << 'area not written on the entities' unless fa.get_attribute('ai_w3', 'area_m2') == 12.0 && gb.get_attribute('ai_w3', 'area_m2') == 5.0
          p << 'table not stored on the model' unless tbl.size == 2
          p << 'report text' unless r[:report].include?('TOTAL') && r[:report].include?('Living')
          chk(p, 'Living 12.00 + Room B 5.00 = 17.00 m2')
        end,
        t('w3_stair') do |m|
          s = MT.apply_stair(m, origin: [0, 0, 0], rise: 3000, shape: 'straight', width: 1100)
          d = MT.apply_stair(m, origin: [0, 3000, 0], rise: 3000, shape: 'dogleg', width: 1000)
          p = []
          p << "straight risers #{s[:risers]}" unless s[:risers] == 18
          p << "dogleg risers #{d[:risers]}" unless d[:risers] >= 16
          p << 'tag' unless s[:entity].get_attribute('ai_w3', 'type') == 'stair'
          p << "straight height #{sz(s[:entity])[2]}" unless sz(s[:entity])[2] >= 2900
          p << 'bad shape accepted' unless fails { MT.apply_stair(m, origin: [0, 0, 0], rise: 3000, shape: 'spiral') }
          chk(p, "straight #{s[:risers]} risers, dogleg #{d[:risers]} risers")
        end,
        t('w3_solid_check') do |m|
          good = box(m.entities, 0, 0, 0, 100, 100, 100)
          open_box = m.entities.add_group
          box_faces(open_box.entities, 100, 100, 100, skip: 'top')
          stray = box(m.entities, 300, 0, 0, 100, 100, 100)
          stray.entities.add_line(Geom::Point3d.new(0, 0, 200.mm), Geom::Point3d.new(50.mm, 0, 200.mm))
          rev = box(m.entities, 600, 0, 0, 100, 100, 100)
          rev.entities.grep(Sketchup::Face).first.reverse!
          r = MT.apply_solid_check(m, [good, open_box, stray, rev])
          row = r[:rows]
          p = []
          p << "good #{row[0]}" unless row[0][:ok] && row[0][:manifold] && row[0][:issues].empty?
          p << "open #{row[1][:open_edges]} #{row[1][:manifold]}" unless !row[1][:manifold] && row[1][:open_edges] == 4
          p << "stray #{row[2][:stray_edges]}" unless row[2][:stray_edges] == 1 && !row[2][:ok]
          p << "reversed #{row[3][:reversed]}" unless row[3][:reversed] >= 1 && !row[3][:ok]
          p << "bad count #{r[:bad]}" unless r[:bad] == 3
          p << 'report' unless r[:report].lines.size == 4
          chk(p, 'solid ok; open box (4 open edges); stray edge; reversed face found')
        end,
        t('w3_solid_repair') do |m|
          rev = box(m.entities, 0, 0, 0, 100, 100, 100)
          rev.entities.grep(Sketchup::Face).first.reverse!
          holey = m.entities.add_group
          box_faces(holey.entities, 100, 100, 100, skip: 'top')
          stray = box(m.entities, 300, 0, 0, 100, 100, 100)
          stray.entities.add_line(Geom::Point3d.new(0, 0, 200.mm), Geom::Point3d.new(50.mm, 0, 200.mm))
          inward = box(m.entities, 600, 0, 0, 100, 100, 100)
          inward.entities.grep(Sketchup::Face).each(&:reverse!)
          split = box(m.entities, 900, 0, 0, 100, 100, 100)
          split.entities.add_line(Geom::Point3d.new(900.mm, 50.mm, 100.mm), Geom::Point3d.new(1000.mm, 50.mm, 100.mm)) # box geometry sits at x 900 inside its group
          before_split = MT.shell_stats(split.entities)
          before_in = MT.shell_stats(inward.entities)
          r = MT.apply_solid_repair(m, [rev, holey, stray, inward, split])
          rows = r[:rows]
          p = []
          p << "reversed face: #{rows[0]}" unless rows[0][:before][:conflicts] >= 1 && rows[0][:after][:conflicts] == 0 && rows[0][:solid_after]
          p << "hole: #{rows[1][:fixes]}" unless rows[1][:fixes][:holes_closed] == 1 && rows[1][:solid_after] && rows[1][:after][:faces] == 6
          p << "stray: #{rows[2][:fixes]}" unless rows[2][:fixes][:stray_deleted] == 1 && rows[2][:after][:stray] == 0
          p << "inward: before #{before_in[:inward]}" unless before_in[:inward] && !rows[3][:after][:inward] && rows[3][:solid_after]
          p << "split top: before #{before_split[:mergeable]}" unless before_split[:mergeable] >= 1 && rows[4][:after][:mergeable] == 0 && rows[4][:after][:faces] == 6
          p << 'volume wrong' unless [rev, inward, split].all? { |g| near(vmm(g), 1_000_000, 10) }
          chk(p, "fixed: reversed face, 4-edge hole, stray edge, inward shell, split coplanar top (#{r[:message]})")
        end,
        t('w3_cleanup') do |m|
          g = box(m.entities, 0, 0, 0, 100, 100, 100)
          g.entities.add_line(Geom::Point3d.new(0, 0, 300.mm), Geom::Point3d.new(50.mm, 0, 300.mm))
          g.entities.add_line(Geom::Point3d.new(0, 50.mm, 100.mm), Geom::Point3d.new(100.mm, 50.mm, 100.mm))
          s0 = MT.shell_stats(g.entities)
          m.definitions.add('w3_unused_definition')
          m.materials.add('w3_unused_material')
          r = MT.apply_cleanup(m, [g], purge: false)
          s1 = MT.shell_stats(g.entities)
          r2 = MT.apply_cleanup(m, [g], purge: true)
          p = []
          p << "stray #{s0[:stray]} -> #{s1[:stray]} (deleted #{r[:stray_deleted]})" unless s0[:stray] == 1 && s1[:stray] == 0 && r[:stray_deleted] == 1
          p << "merge #{s0[:mergeable]} -> #{s1[:mergeable]} (#{r[:merged]})" unless s0[:mergeable] >= 1 && s1[:mergeable] == 0 && r[:merged] >= 1
          p << "faces #{s1[:faces]}" unless s1[:faces] == 6 && g.manifold?
          p << 'unused definition not purged' if m.definitions['w3_unused_definition']
          p << 'unused material not purged' if m.materials['w3_unused_material']
          chk(p, "stray edge and coplanar split removed; purged #{r2[:purged].inspect}")
        end,
        # ---- recipes ----------------------------------------------------------------------------------------------
        t('w3_recipe_validation') do |m|
          Sketchup::Model.prepend(W3OpLog) unless Sketchup::Model.ancestors.include?(W3OpLog)
          W3OpLog.log.clear
          before = m.entities.map(&:entityID)
          bad = [
            { 'name' => 'x', 'steps' => [{ 'tool' => 'frobnicate', 'args' => {} }] },
            { 'name' => 'x', 'steps' => [{ 'tool' => 'wall', 'args' => { 'p0' => [0, 0, 0], 'p1' => 'oops' } }] },
            { 'name' => 'x', 'steps' => [{ 'tool' => 'wall', 'args' => { 'p0' => [0, 0, 0] } }] },
            { 'name' => 'x', 'steps' => [{ 'tool' => 'wall', 'args' => { 'p0' => [0, 0, 0], 'p1' => [1000, 0, 0], 'colour' => 'red' } }] },
            { 'name' => 'x', 'steps' => [{ 'tool' => 'opening', 'args' => { 'wall' => '$nope', 'point' => [0, 0, 0], 'normal' => [0, -1, 0], 'width' => 900, 'height' => 2100 } }] },
            { 'name' => '', 'steps' => [] },
            'not a hash'
          ]
          res = bad.map { |rc| Recipes.run(m, rc) }
          p = []
          res.each_with_index { |r, i| p << "invalid recipe #{i} was accepted" if r[:ok] }
          p << "validation touched the model: #{W3OpLog.log.inspect}" unless W3OpLog.log.empty?
          p << 'model changed' unless m.entities.map(&:entityID) == before
          p << "message #{res[0][:error]}" unless res[0][:error].include?('frobnicate') && res[2][:error].include?('missing p1')
          chk(p, "#{bad.size} invalid recipes rejected before any operation: #{res[1][:error]}")
        end,
        t('w3_recipe_abort_on_error') do |m|
          Sketchup::Model.prepend(W3OpLog) unless Sketchup::Model.ancestors.include?(W3OpLog)
          W3OpLog.log.clear
          before = m.entities.map(&:entityID)
          rec = { 'name' => 'fails_at_3', 'steps' => [
            { 'tool' => 'wall', 'args' => { 'p0' => [0, 0, 0], 'p1' => [4000, 0, 0] } },
            { 'tool' => 'wall', 'args' => { 'p0' => [4000, 0, 0], 'p1' => [4000, 3000, 0] } },
            { 'tool' => 'wall', 'args' => { 'p0' => [4000, 3000, 0], 'p1' => [0, 3000, 0], 'kind' => 'bogus' } },
            { 'tool' => 'wall', 'args' => { 'p0' => [0, 3000, 0], 'p1' => [0, 0, 0] } }
          ] }
          r = Recipes.run(m, rec)
          p = []
          p << 'recipe did not fail' if r[:ok]
          p << "failed step #{r[:failed_step]}" unless r[:failed_step] == 3
          p << "error #{r[:error]}" unless r[:error].include?('step 3') && r[:error].include?('kind')
          p << "model changed: #{(m.entities.map(&:entityID) - before).size} new entities" unless m.entities.map(&:entityID) == before
          p << "operations #{W3OpLog.log.inspect}" unless W3OpLog.log.map(&:first) == %i[start abort]
          chk(p, "stopped at step 3, everything aborted (#{r[:error]})")
        end,
        t('w3_recipe_bookshelf') do |m|
          before = m.entities.map(&:entityID)
          faces0 = m.entities.grep(Sketchup::Face).size
          r = Recipes.run(m, Recipes.bookshelf_recipe)
          ps = parts(m, before)
          kinds = ps.map { |g| g.get_attribute('ai_part', 'kind') }.tally
          total = ps.sum { |g| vmm(g) }
          want = 2 * 18 * 300 * 1800 + 5 * 764 * 294 * 18 + 764 * 6 * 1800
          allb = Geom::BoundingBox.new
          ps.each { |g| allb.add(g.bounds) }
          cut_rows = ps.map { |g| [g.get_attribute('ai_part', 'part'), g.get_attribute('ai_part', 't'), g.get_attribute('ai_part', 'len'), g.get_attribute('ai_part', 'wid')] }
          p = []
          p << "recipe failed: #{r[:error]}" unless r[:ok]
          p << "steps #{r[:steps_run]}" unless r[:steps_run] == 16
          p << "parts #{ps.size} #{kinds}" unless ps.size == 8 && kinds == { 'side' => 2, 'bottom' => 1, 'top' => 1, 'shelf' => 3, 'back' => 1 }
          p << "volume #{total.round} (want #{want})" unless near(total, want, want * 0.002)
          p << "envelope #{[allb.width, allb.height, allb.depth].map { |v| v.to_mm.round(1) }}" unless [allb.width, allb.height, allb.depth].map { |v| v.to_mm.round(1) } == [800.0, 300.0, 1800.0]
          p << 'a part is not solid' unless ps.all?(&:manifold?)
          p << 'source faces left behind' unless m.entities.grep(Sketchup::Face).size == faces0
          p << "cut list #{cut_rows.first}" unless cut_rows.any? { |c| c[1] == 18.0 && c[2] == 1800.0 && c[3] == 300.0 }
          chk(p, "8 boards, #{total.round} mm3, envelope 800 x 300 x 1800, cut-list data on every part")
        end,
        t('w3_recipe_room_with_door') do |m|
          before = m.entities.map(&:entityID)
          r = Recipes.run(m, Recipes.room_with_door_recipe)
          fresh = m.entities.grep(Sketchup::Group).reject { |g| before.include?(g.entityID) }
          walls = fresh.select { |g| g.get_attribute('ai_w3', 'type') == 'wall' }
          lint = fresh.select { |g| g.get_attribute('ai_w3', 'type') == 'lintel' }
          front = walls.find { |g| g.get_attribute('ai_w3', 'openings').to_s != '[]' }
          areas = r[:ok] ? r[:results][-2]['result'] : {}
          chk_rows = r[:ok] ? r[:results][-1]['result']['rows'] : []
          p = []
          p << "recipe failed: #{r[:error]}" unless r[:ok]
          p << "steps #{r[:steps_run]}" unless r[:steps_run] == 8
          p << "walls #{walls.size}" unless walls.size == 4
          p << "lintels #{lint.size}" unless lint.size == 1
          p << "front wall volume #{front && vmm(front).round}" unless front && near(vmm(front), 4000 * 230 * 2700 - 900 * 2100 * 230, 4000 * 230 * 2700 * 0.001)
          p << "area #{areas['total_m2']}" unless near(areas['total_m2'].to_f, 3770 * 2770 / 1.0e6, 0.001)
          p << "solid check #{chk_rows.size} rows" unless chk_rows.size == 4 && chk_rows.all? { |x| x['manifold'] }
          chk(p, "4 walls, door + lintel, room #{areas['total_m2']} m2, all four walls solid after the alias followed the cut wall")
        end,
        ->(nxt) do
          m = model
          Sketchup::Model.prepend(W3OpLog) unless Sketchup::Model.ancestors.include?(W3OpLog)
          W3OpLog.log.clear
          before = m.entities.map(&:entityID)
          r = Recipes.run(m, Recipes.bookshelf_recipe(shelves: 2))
          log = W3OpLog.log.dup
          grown = m.entities.size
          Sketchup.undo
          UI.start_timer(1.5, false) do
            SelfTest.safely('w3_recipe_one_undo', nxt) do
              left = (m.entities.map(&:entityID) - before).size
              p = []
              p << "recipe failed: #{r[:error]}" unless r[:ok]
              p << "operations #{log.inspect}" unless log.map(&:first) == %i[start commit]
              p << 'the recipe built nothing' unless grown > before.size
              p << "ONE undo left #{left} new entities" unless left.zero?
              SelfTest.check('w3_recipe_one_undo', p.empty?, p.empty? ? "#{r[:steps_run]} steps = 1 operation (#{log.first[1]}); one Sketchup.undo removed all #{grown - before.size} entities" : p.join('; '))
              nxt.call
            end
          end
        end,
        t('w3_recipe_files') do |m|
          unless File.directory?(File.dirname(Recipes::DIR))
            next [true, "#{File.dirname(Recipes::DIR)} not available on this PC: file part skipped (recipes are never written to C:)"]
          end
          path = Recipes.save(Recipes.room_with_door_recipe, 'w3_selftest')
          listed = Recipes.list.include?('w3_selftest')
          r = Recipes.run_file('w3_selftest', m)
          File.delete(path) if File.exist?(path)
          p = []
          p << "path #{path}" unless path.start_with?('A:/')
          p << 'not listed' unless listed
          p << "run_file: #{r[:error]}" unless r[:ok] && r[:steps_run] == 8
          chk(p, "saved, listed and ran #{path}")
        end,
        t('w3_tools_registered') do |_m|
          ids = MT::REGISTRY.keys
          miss = ids.reject { |i| MT::CLASSES[i] && MT::CLASSES[i].instance_methods.include?(:onLButtonDown) && MT::CLASSES[i].instance_methods.include?(:onUserText) && MT::CLASSES[i].new.enableVCB? }
          fn = ids.reject { |i| MT.respond_to?("apply_#{i}") }
          rc = (ids - Recipes::SCHEMA.keys)
          p = []
          p << "tools #{ids.size}" unless ids.size == 19
          p << "classes incomplete: #{miss}" unless miss.empty?
          p << "no apply function: #{fn}" unless fn.empty?
          p << "not in recipes: #{rc}" unless rc.empty?
          chk(p, "#{ids.size} tools, each with apply_*, a Sketchup::Tool class with VCB, and a recipe entry")
        end
      ]
    end
  end
end
