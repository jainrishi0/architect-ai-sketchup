# ARCHITECT AI Wave 3 - interactive modelling tools.
# Every tool is a pure, testable `self.apply_<tool>(model, ...)` (all lengths in mm, points as [x, y, z] mm or
# Geom::Point3d where noted) that runs inside ONE undo operation (aborted and re-raised as ToolError on failure),
# plus a thin Sketchup::Tool class (generated from the REGISTRY entry below) that only collects picks and typed
# values (VCB) and calls the apply function. Recipes (recipes.rb) call the same apply functions.
# Coordinates: board / wall / opening tools work in the PARENT coordinates of the target (the model root, or an
# untransformed context); that is where all new groups are created.
require 'json'
require 'tmpdir'

module ArchitectAI
  # Geom::Vector3d#* is the cross product in SketchUp; this file means scaling when the operand is a number.
  # A refinement: active in this file only, every other caller keeps SketchUp's meaning.
  module VectorScale
    refine Geom::Vector3d do
      def *(other)
        other.is_a?(Numeric) ? Geom::Vector3d.new(x * other, y * other, z * other) : super
      end
    end
  end
end
using ArchitectAI::VectorScale

module ArchitectAI
  module ModellingTools
    class ToolError < StandardError; end

    W3 = 'ai_w3'.freeze        # attributes written by the architecture tools (type, thickness_mm, area_m2, ...)
    PART = 'ai_part'.freeze    # same dictionary as Procedural::Casework::PART (the cut-list contract)
    MARGIN = 1.0               # mm: cutters overshoot the board by this, so no cut ever leaves a coplanar skin
    AX = { 'x' => 0, 'y' => 1, 'z' => 2 }.freeze
    WALL_MM = { 'external' => 230, 'internal' => 150, 'fallback' => 115 }.freeze # repo wall standard (115 = tight plots)
    IN2_TO_M2 = 0.0254 * 0.0254
    IN3_TO_M3 = 0.0254**3

    @depth = 0

    # ---- operation wrapper ---------------------------------------------------------------------------------------
    # ONE start_operation / commit_operation at the outermost call; an apply called from inside another (a recipe)
    # just runs inside the open operation. On any error the operation is aborted and the error re-raised.
    # NEVER `return` from inside the block passed to operation (it would skip the commit).
    def self.operation(model, name)
      return yield if @depth.positive?

      model.start_operation("AI: #{name}", true)
      @depth = 1
      begin
        result = yield
        model.commit_operation
        result
      rescue StandardError
        model.abort_operation
        raise
      ensure
        @depth = 0
      end
    end

    # ---- argument helpers ----------------------------------------------------------------------------------------
    def self.num(v, what)
      x = v.is_a?(String) ? Float(v) : v
      raise ToolError, "#{what} must be a number" unless x.is_a?(Numeric) && x.to_f.finite?

      x.to_f
    rescue ArgumentError
      raise ToolError, "#{what} must be a number"
    end

    def self.pos(v, what)
      x = num(v, what)
      raise ToolError, "#{what} must be greater than zero" unless x > 0

      x
    end

    def self.pt3(a, what = 'point')
      return a if a.is_a?(Geom::Point3d)
      raise ToolError, "#{what} must be [x, y, z] in mm" unless a.is_a?(Array) && a.size == 3 && a.all? { |v| v.is_a?(Numeric) }

      Geom::Point3d.new(a[0].to_f.mm, a[1].to_f.mm, a[2].to_f.mm)
    end

    def self.vec3(a, what = 'vector')
      v = if a.is_a?(Geom::Vector3d)
            a.clone
          else
            raise ToolError, "#{what} must be [x, y, z]" unless a.is_a?(Array) && a.size == 3 && a.all? { |q| q.is_a?(Numeric) }

            Geom::Vector3d.new(a[0].to_f, a[1].to_f, a[2].to_f)
          end
      raise ToolError, "#{what} must not be zero" if v.length < 1e-9

      v.normalize
    end

    def self.mm_a(p)
      [p.x.to_mm, p.y.to_mm, p.z.to_mm].map { |v| v.round(3) }
    end

    def self.dotp(p, v)
      p.x * v.x + p.y * v.y + p.z * v.z
    end

    def self.entities_of(t)
      raise ToolError, 'expected a group or component' unless t.respond_to?(:valid?) && t.valid?

      if t.is_a?(Sketchup::Group)
        t.entities
      elsif t.is_a?(Sketchup::ComponentInstance)
        t.definition.entities
      else
        raise ToolError, "expected a group or component, got #{t.class}"
      end
    end

    def self.instance?(e)
      e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
    end

    # ---- construction helpers --------------------------------------------------------------------------------------
    # A closed prism: `loops` = [outer, hole, ...] point arrays (parent coordinates), pushed `dist` (inches) along
    # `dir` (either sign of the face normal is handled). Built in its own group, returns the group.
    def self.extrude_loop(ents, loops, dir, dist, name: nil)
      g = ents.add_group
      g.name = name if name
      ge = g.entities
      outer = ge.add_face(loops[0])
      raise ToolError, 'could not make a face (degenerate outline)' unless outer

      loops[1..-1].to_a.each do |l|
        h = ge.add_face(l)
        h.erase! if h && h.valid?
      end
      f = ge.grep(Sketchup::Face).max_by(&:area)
      d = dir.normalize
      sign = f.normal.dot(d) >= 0 ? 1.0 : -1.0
      f.pushpull(sign * dist.to_f)
      g
    end

    # Box with corner `o` and edges ux*lx, uy*ly (the section), extruded along uz by lz. Lengths in inches.
    def self.obox(ents, o, ux, uy, uz, lx, ly, lz, name: nil)
      a = o
      b = a + ux.normalize * lx.to_f
      c = b + uy.normalize * ly.to_f
      d = a + uy.normalize * ly.to_f
      extrude_loop(ents, [[a, b, c, d]], uz, lz, name: name)
    end

    def self.circle_pts(c, n, r, seg = 24)
      ax = n.axes
      u = ax[0]
      v = ax[1]
      (0...seg).map do |k|
        a = 2.0 * Math::PI * k / seg
        c + u * (r.to_f * Math.cos(a)) + v * (r.to_f * Math.sin(a))
      end
    end

    def self.face_extents(face)
      e = face.outer_loop.edges.max_by(&:length)
      u = e.line[1].normalize
      v = face.normal.cross(u).normalize
      us = []
      vs = []
      face.outer_loop.vertices.each do |vx|
        p = vx.position
        pv = Geom::Vector3d.new(p.x, p.y, p.z)
        us << pv.dot(u)
        vs << pv.dot(v)
      end
      a = (us.max - us.min).to_mm
      b = (vs.max - vs.min).to_mm
      a >= b ? [a, b] : [b, a]
    end

    def self.ops_of(g)
      JSON.parse(g.get_attribute(PART, 'ops') || '[]')
    rescue JSON::ParserError
      []
    end

    def self.add_op(g, op)
      ops = ops_of(g)
      ops << op
      g.set_attribute(PART, 'ops', JSON.generate(ops))
    end

    def self.write_part(g, part:, board:, t:, len:, wid:, band:, grain:, kind:)
      { 'part' => part, 'board' => board, 't' => t, 'len' => len.round(1), 'wid' => wid.round(1), 'band' => band, 'grain' => grain,
        'kind' => kind, 'ops' => '[]', 'hw' => '[]' }.each { |k, v| g.set_attribute(PART, k, v) }
    end

    def self.volume_m3(g)
      g.respond_to?(:volume) && g.volume.is_a?(Numeric) && g.volume > 0 ? (g.volume * IN3_TO_M3).round(9) : nil
    end

    # board minus cutter, as one boolean; the result keeps the board's name, layer and attributes (Modify.boolean).
    # Refuses a cut that removes nothing (a misplaced cutter must never look like success).
    def self.cut(board, cutter, label)
      unless board.respond_to?(:manifold?) && board.manifold?
        cutter.erase! if cutter.valid?
        raise ToolError, "#{label}: the board must be a closed solid group (run Solid Check)"
      end
      before = board.volume
      cv = cutter.volume.abs # a cutter extruded against its face normal reports a negative volume
      cm = cutter.manifold?
      res = begin
        Procedural::Modify.boolean(:subtract, board, cutter)
      rescue ArgumentError => e
        raise ToolError, "#{label}: #{e.message}"
      end
      raise ToolError, "#{label}: the cut failed" unless res && res.valid?

      unless res.manifold? # corner cuts can leave split coplanar faces or loose edges that read as non-solid
        merge_coplanar!(res.entities)
        res.entities.grep(Sketchup::Edge).select { |e| e.valid? && e.faces.empty? }.each(&:erase!)
      end
      raise ToolError, "#{label}: the cut removed nothing (cutter does not reach the board)" unless res.volume < before - 1e-9
      raise ToolError, "#{label}: unexpected result volume (the boolean did not keep the board): board #{(before * 16_387.064).round} mm3, cutter #{(cv * 16_387.064).round} mm3 manifold #{cm}, result #{(res.volume * 16_387.064).round} mm3" if res.volume < before - cv - 1e-6

      res
    end

    def self.describe(e)
      return nil unless e.respond_to?(:valid?) && e.valid?

      { 'pid' => e.persistent_id, 'type' => e.typename, 'name' => (e.respond_to?(:name) ? e.name.to_s : '') }
    end

    # ==== FURNITURE / JOINERY ====================================================================================
    # Face -> board of thickness t (mm) pushed out along the face normal (or `toward` a given [x,y,z] direction,
    # or 'in'). Holes in the face become holes in the board. Writes the ai_part record.
    def self.apply_panel_from_face(model, face, t:, kind: 'panel', name: nil, band: '', grain: 'L', board: 'MR plywood',
                                   direction: 'out', toward: nil, keep_source: true)
      raise ToolError, 'pick a face' unless face.is_a?(Sketchup::Face) && face.valid?
      raise ToolError, 'direction must be out or in' unless %w[out in].include?(direction.to_s)

      thick = pos(t, 'thickness')
      tw = toward ? vec3(toward, 'toward') : nil
      operation(model, 'Panel from face') do
        ents = face.parent.entities
        outer, inner = face.loops.partition(&:outer?)
        loops = [outer[0].vertices.map(&:position)] + inner.map { |l| l.vertices.map(&:position) }
        n = face.normal
        dir = if tw
                n.dot(tw) >= 0 ? n : n.reverse
              else
                direction.to_s == 'out' ? n : n.reverse
              end
        len, wid = face_extents(face)
        g = extrude_loop(ents, loops, dir, thick.mm, name: (name || kind.to_s.capitalize))
        unless keep_source
          edges = face.edges
          face.erase!
          edges.each { |e| e.erase! if e.valid? && e.faces.empty? }
        end
        write_part(g, part: g.name, board: board, t: thick, len: len, wid: wid, band: band, grain: grain, kind: kind.to_s)
        { entity: g, len_mm: len.round(1), wid_mm: wid.round(1), t_mm: thick, volume_m3: volume_m3(g),
          message: "#{g.name}: #{len.round} x #{wid.round} x #{thick.round(1)} mm" }
      end
    end

    # Round hole of `dia` mm, `depth` mm deep, going into the board from `point` (on a face) against `normal`
    # (the face normal pointing out of the board). A real cylinder is subtracted; the op is also recorded in ai_part ops.
    def self.apply_drill(model, board, point, normal, dia:, depth:)
      d = pos(dia, 'diameter')
      dp = pos(depth, 'depth')
      p = pt3(point, 'point')
      n = vec3(normal, 'normal')
      operation(model, 'Drill') do
        ents = board.parent.entities
        start = p + n * MARGIN.mm
        cutter = extrude_loop(ents, [circle_pts(start, n, (d / 2.0).mm, 24)], n.reverse, (dp + MARGIN).mm, name: 'drill cutter')
        res = cut(board, cutter, 'Drill')
        add_op(res, { 'op' => 'drill', 'dia' => d, 'depth' => dp, 'at' => mm_a(p), 'normal' => [n.x.round(4), n.y.round(4), n.z.round(4)] })
        { entity: res, replaced: board, dia_mm: d, depth_mm: dp, message: "hole #{d} x #{dp} mm" }
      end
    end

    # A box cutter along a segment a -> b on a face: section from side*s0 to side*s1 (mm from the line) and depth
    # mm below the face (up = face normal pointing out of the board); `ext` mm of overshoot at both ends.
    def self.slot_cutter(ents, a, b, up, side, s0, s1, depth, ext, name)
      dir = (b - a).normalize
      len = a.distance(b)
      o = a - dir * ext.mm + up * MARGIN.mm + side * s0.mm
      obox(ents, o, side, up.reverse, dir, (s1 - s0).mm, (depth + MARGIN).mm, len + 2 * ext.mm, name: name)
    end

    # Groove / dado of `width` x `depth` mm centred on the line p0 -> p1 drawn on a board face (normal = out of the board).
    # through: runs out through both ends (a dado); false: stops exactly at p0 and p1.
    def self.apply_groove(model, board, p0, p1, normal, width:, depth:, through: true)
      w = pos(width, 'width')
      dp = pos(depth, 'depth')
      a = pt3(p0, 'p0')
      b = pt3(p1, 'p1')
      n = vec3(normal, 'normal')
      raise ToolError, 'groove line is too short' if a.distance(b) < 1.mm

      operation(model, 'Groove') do
        dir = (b - a).normalize
        side = dir.cross(n).normalize
        cutter = slot_cutter(board.parent.entities, a, b, n, side, -w / 2.0, w / 2.0, dp, through ? 1.0 : 0.0, 'groove cutter')
        res = cut(board, cutter, 'Groove')
        add_op(res, { 'op' => 'groove', 'width' => w, 'depth' => dp, 'from' => mm_a(a), 'to' => mm_a(b), 'stopped' => !through })
        { entity: res, replaced: board, message: "groove #{w} x #{dp} mm, #{a.distance(b).to_mm.round} mm long" }
      end
    end

    # Rabbet (rebate) along the edge p0 -> p1: `width` mm in from the edge along the face (toward `inward`, a unit
    # vector in the face plane pointing from the edge into the board) and `depth` mm deep.
    def self.apply_rabbet(model, board, p0, p1, normal, inward, width:, depth:)
      w = pos(width, 'width')
      dp = pos(depth, 'depth')
      a = pt3(p0, 'p0')
      b = pt3(p1, 'p1')
      n = vec3(normal, 'normal')
      inw = vec3(inward, 'inward')
      raise ToolError, 'rabbet edge is too short' if a.distance(b) < 1.mm
      raise ToolError, 'inward must lie in the face plane (perpendicular to the normal)' if inw.dot(n).abs > 0.05

      operation(model, 'Rabbet') do
        cutter = slot_cutter(board.parent.entities, a, b, n, inw, -MARGIN, w, dp, 1.0, 'rabbet cutter')
        res = cut(board, cutter, 'Rabbet')
        add_op(res, { 'op' => 'rabbet', 'width' => w, 'depth' => dp, 'from' => mm_a(a), 'to' => mm_a(b) })
        { entity: res, replaced: board, message: "rabbet #{w} x #{dp} mm" }
      end
    end

    # The 2D region removed at a right-angle corner `c` (edges e1, e2 are unit vectors leaving the corner, s = size
    # in inches): a chamfer triangle or a quarter-round, with overshoot outside the board.
    # m: the overshoot outside the board; the two outer sides slant by it, so cutters with different m never
    # share a plane (joined cutters stay solid).
    def self.corner_loop(c, e1, e2, s, style, m = MARGIN.mm)
      pts = [c - e1 * m - e2 * m, c + e1 * (s + m) - e2 * m, c + e1 * s]
      unless style == 'chamfer'
        k = c + e1 * s + e2 * s
        n = 10
        (1...n).each do |i|
          a = (Math::PI / 2.0) * i / n
          pts << (k + e2.reverse * (s * Math.cos(a)) + e1.reverse * (s * Math.sin(a)))
        end
      end
      pts << (c + e2 * s)
      pts << (c - e1 * m + e2 * (s + m))
      pts
    end

    # Round the board corner nearest `corner` (a point near the corner, parent coordinates) about `axis` (the
    # direction the corner is seen along, e.g. [0, 0, 1] for a corner in plan) with `radius` mm.
    def self.apply_round_corner(model, board, corner:, radius:, axis: [0, 0, 1])
      r = pos(radius, 'radius')
      ax = vec3(axis, 'axis')
      cp = pt3(corner, 'corner')
      ents = entities_of(board)
      tr = board.transformation
      verts = ents.grep(Sketchup::Edge).flat_map(&:vertices).uniq
      raise ToolError, 'the board has no edges' if verts.empty?

      v = verts.min_by { |x| x.position.transform(tr).distance(cp) }
      c = v.position.transform(tr)
      es = v.edges.select { |e| e.line[1].normalize.dot(ax).abs < 0.01 }
      raise ToolError, 'the corner needs two edges perpendicular to the axis' if es.size < 2

      dirs = es.first(2).map { |e| (e.other_vertex(v).position.transform(tr) - c) }
      lens = dirs.map(&:length)
      e1 = dirs[0].normalize
      e2 = dirs[1].normalize
      raise ToolError, 'the corner is not square' if e1.dot(e2).abs > 0.01
      raise ToolError, 'radius is larger than the board edges at this corner' if r.mm >= lens.min - 0.01.mm

      lo = verts.map { |x| dotp(x.position.transform(tr), ax) }.min
      hi = verts.map { |x| dotp(x.position.transform(tr), ax) }.max
      operation(model, 'Round corner') do
        c0 = c + ax * (lo - MARGIN.mm - dotp(c, ax))
        cutter = extrude_loop(board.parent.entities, [corner_loop(c0, e1, e2, r.mm, 'round')], ax, hi - lo + 2 * MARGIN.mm, name: 'corner cutter')
        res = cut(board, cutter, 'Round corner')
        add_op(res, { 'op' => 'round_corner', 'radius' => r, 'at' => mm_a(c) })
        { entity: res, replaced: board, radius_mm: r, message: "corner radius #{r} mm" }
      end
    end

    def self.inward_dir(face, edge)
      d = face.normal.cross(edge.line[1].normalize).normalize
      mid = Geom::Point3d.linear_combination(0.5, edge.start.position, 0.5, edge.end.position)
      d = d.reverse if dotp(face.bounds.center - mid, d) < 0
      d
    end

    # Chamfer or round-over ("ovolo") of `size` mm along the given edges of ONE board group (right-angle edges
    # between two faces). The profile is swept as a cutter along each edge and subtracted.
    def self.apply_edge_profile(model, board, edges, profile: 'chamfer', size:)
      s = pos(size, 'size')
      style = profile.to_s
      style = 'round' if style == 'ovolo'
      raise ToolError, 'profile must be chamfer, round or ovolo' unless %w[chamfer round].include?(style)

      es = Array(edges).select { |e| e.is_a?(Sketchup::Edge) && e.valid? }
      raise ToolError, 'select at least one edge of the board' if es.empty?

      tr = board.transformation
      specs = es.map do |e|
        fs = e.faces
        raise ToolError, 'every edge must border two faces' unless fs.size == 2
        raise ToolError, 'only right-angle edges can be profiled' if fs[0].normal.dot(fs[1].normal).abs > 0.01

        a = e.start.position.transform(tr)
        b = e.end.position.transform(tr)
        e1 = inward_dir(fs[0], e).transform(tr).normalize
        e2 = inward_dir(fs[1], e).transform(tr).normalize
        [a, b, e1, e2]
      end
      operation(model, 'Edge profile') do
        ents = board.parent.entities
        cutters = specs.each_with_index.map do |(a, b, e1, e2), i|
          dir = (b - a).normalize
          # a wide overshoot (tiny corner faces broke the booleans), the ends longer than the sides: no shared planes
          ext = s.mm + 30.mm # longer than the side margin: neighbouring cutters never share a plane at a corner
          start = a - dir * ext
          extrude_loop(ents, [corner_loop(start, e1, e2, s.mm, style, 10.mm * (1 + 0.37 * i))], dir, a.distance(b) + 2 * ext, name: 'profile cutter')
        end
        cur = board
        cutters.each { |c| cur = cut(cur, c, 'Edge profile') }
        add_op(cur, { 'op' => 'edge_profile', 'profile' => style, 'size' => s, 'edges' => es.size })
        { entity: cur, replaced: board, edges: es.size, message: "#{style} #{s} mm on #{es.size} edge(s)" }
      end
    end

    # Edges of a board (group) by position: where = top | bottom | front | back | left | right | all
    # (an edge qualifies when both ends lie on that extreme of the board's bounds, parent coordinates).
    def self.pick_edges(board, where)
      ents = entities_of(board)
      tr = board.transformation
      edges = ents.grep(Sketchup::Edge)
      return edges if where.to_s == 'all'

      idx, hi = { 'top' => [2, true], 'bottom' => [2, false], 'front' => [1, false], 'back' => [1, true], 'left' => [0, false], 'right' => [0, true] }.fetch(where.to_s) do
        raise ToolError, 'where must be top, bottom, front, back, left, right or all'
      end
      b = board.bounds
      target = hi ? b.max[idx] : b.min[idx]
      edges.select { |e| [e.start, e.end].all? { |v| (v.position.transform(tr)[idx] - target).abs < 0.01.mm } }
    end

    # ==== TRANSFORM ================================================================================================
    def self.axis_index(axis)
      AX.fetch(axis.to_s.downcase) { raise ToolError, 'axis must be x, y or z' }
    end

    def self.axis_val(e, ax, mode)
      b = e.bounds
      case mode
      when 'min' then b.min[ax]
      when 'max' then b.max[ax]
      else b.center[ax]
      end
    end

    def self.shift(e, ax, d)
      v = [0.0, 0.0, 0.0]
      v[ax] = d.to_f
      e.transform!(Geom::Transformation.translation(Geom::Vector3d.new(*v)))
    end

    # Align the others to the FIRST entity's min / center / max on an axis (groups and components only).
    def self.apply_align(model, entities, axis:, mode: 'min')
      ax = axis_index(axis)
      raise ToolError, 'mode must be min, center or max' unless %w[min center max].include?(mode.to_s)

      list = Array(entities).select { |e| e.respond_to?(:valid?) && e.valid? }
      raise ToolError, 'select at least two groups or components' if list.size < 2
      raise ToolError, 'align works on groups and components' unless list.all? { |e| instance?(e) }

      operation(model, 'Align') do
        target = axis_val(list[0], ax, mode.to_s)
        list[1..-1].each { |e| shift(e, ax, target - axis_val(e, ax, mode.to_s)) }
        { entity: list[0], moved: list.size - 1, message: "aligned #{list.size - 1} to #{mode} #{axis}" }
      end
    end

    # Equal gaps along an axis. gap nil: first and last stay, the rest spread evenly; gap mm: placed one after
    # another from the first.
    def self.apply_distribute(model, entities, axis:, gap: nil)
      ax = axis_index(axis)
      list = Array(entities).select { |e| e.respond_to?(:valid?) && e.valid? }
      raise ToolError, 'select at least three groups or components (two with a gap)' if list.size < (gap ? 2 : 3)
      raise ToolError, 'distribute works on groups and components' unless list.all? { |e| instance?(e) }

      operation(model, 'Distribute') do
        sorted = list.sort_by { |e| e.bounds.min[ax] }
        widths = sorted.map { |e| e.bounds.max[ax] - e.bounds.min[ax] }
        g = if gap
              num(gap, 'gap').mm
            else
              (sorted.last.bounds.max[ax] - sorted.first.bounds.min[ax] - widths.sum) / (sorted.size - 1)
            end
        cursor = sorted.first.bounds.min[ax]
        sorted.each_with_index do |e, i|
          shift(e, ax, cursor - e.bounds.min[ax])
          cursor += widths[i] + g
        end
        { entity: sorted.first, gap_mm: g.to_mm.round(3), message: "gap #{g.to_mm.round} mm" }
      end
    end

    # Mirror about the plane through `point` perpendicular to `axis`. copy: the originals stay and mirrored copies are added.
    def self.apply_mirror(model, entities, point:, axis: 'x', copy: true)
      i = axis_index(axis)
      p = pt3(point, 'point')
      list = Array(entities).select { |e| e.respond_to?(:valid?) && e.valid? }
      raise ToolError, 'select at least one group or component' if list.empty?
      raise ToolError, 'mirror works on groups and components' unless list.all? { |e| instance?(e) }

      s = [1.0, 1.0, 1.0]
      s[i] = -1.0
      mt = Geom::Transformation.scaling(p, s[0], s[1], s[2])
      operation(model, 'Mirror') do
        out = list.map do |e|
          if copy
            if e.is_a?(Sketchup::Group)
              c = e.copy
              c.transform!(mt)
            else
              c = e.parent.entities.add_instance(e.definition, mt * e.transformation)
            end
            c.name = e.name
            (e.attribute_dictionaries || []).each { |d| d.each_pair { |k, v| c.set_attribute(d.name, k, v) } }
            c
          else
            e.transform!(mt)
            e
          end
        end
        { entity: out.first, entities: out, message: "#{copy ? 'mirrored copy of' : 'mirrored'} #{out.size}" }
      end
    end

    # Instances of `source` every `spacing` mm along a polyline `path` ([[x,y,z] mm, ...]), turned to its
    # direction (Modify.array_along). Each copy stands with the bottom centre of the source on the path.
    def self.apply_array_along_path(model, source, path:, spacing:)
      raise ToolError, 'pick the group or component to repeat' unless instance?(source) && source.valid?
      raise ToolError, 'path needs at least two points [x, y, z] in mm' unless path.is_a?(Array) && path.size >= 2 && path.all? { |q| q.is_a?(Array) && q.size == 3 }

      sp = pos(spacing, 'spacing')
      operation(model, 'Array along path') do
        inst = source.is_a?(Sketchup::Group) ? source.to_component : source
        bb = inst.definition.bounds
        anchor = Geom::Vector3d.new((bb.min.x + bb.max.x) / 2.0, (bb.min.y + bb.max.y) / 2.0, bb.min.z)
        back = Geom::Transformation.translation(anchor.reverse)
        list = Procedural::Modify.array_along(inst.parent.entities, inst.definition, path.map { |q| q.map(&:to_f) }, sp)
        list.each { |c| c.transform!(c.transformation * back * c.transformation.inverse) }
        raise ToolError, 'no copies fit on that path' if list.empty?

        { entity: list.first, entities: list, source: inst, count: list.size, message: "#{list.size} copies every #{sp.round} mm" }
      end
    end

    def self.loop_area(pts, n)
      s = Geom::Vector3d.new(0, 0, 0)
      pts.each_with_index do |p, i|
        q = pts[(i + 1) % pts.size]
        s += Geom::Vector3d.new(p.x, p.y, p.z).cross(Geom::Vector3d.new(q.x, q.y, q.z))
      end
      0.5 * s.dot(n)
    end

    # One loop moved `d` (inches) toward the face material: miter offset, keeping every corner.
    def self.offset_loop(face, loop, d)
      pts = loop.vertices.map(&:position)
      n = face.normal
      ms = pts.each_index.map do |i|
        a = pts[i]
        b = pts[(i + 1) % pts.size]
        dir = (b - a).normalize
        m = n.cross(dir).normalize
        mid = Geom::Point3d.linear_combination(0.5, a, 0.5, b)
        face.classify_point(mid + m * 0.1.mm) == Sketchup::Face::PointInside ? m : m.reverse
      end
      new_pts = pts.each_index.map do |i|
        m1 = ms[i - 1]
        m2 = ms[i]
        den = 1.0 + m1.dot(m2)
        raise ToolError, 'the outline has a hairpin corner that cannot be offset' if den < 1e-3

        pts[i] + (m1 + m2) * (d / den)
      end
      [pts, new_pts]
    end

    # Offset a face outline by `distance` mm (+ inward toward the material, - outward). Outer boundary and holes
    # move together (holes grow when the face shrinks). The result is a new face inside its own group; replace: true
    # also removes the source face.
    def self.apply_smart_offset(model, face, distance:, replace: false)
      raise ToolError, 'pick a face' unless face.is_a?(Sketchup::Face) && face.valid?

      dist = num(distance, 'distance')
      raise ToolError, 'offset distance must not be zero' if dist.abs < 1e-6

      d = dist.mm
      n = face.normal
      pairs = face.loops.map { |lp| [lp.outer?, *offset_loop(face, lp, d)] }
      pairs.each do |outer, old, nw|
        a0 = loop_area(old, n)
        a1 = loop_area(nw, n)
        raise ToolError, 'offset is too large for this outline' if a0 * a1 <= 0
        raise ToolError, 'offset is too large for this outline' if outer && (dist > 0 ? a1.abs >= a0.abs : a1.abs <= a0.abs)
      end
      operation(model, 'Smart offset') do
        ents = face.parent.entities
        g = ents.add_group
        g.name = 'Offset face'
        outer = pairs.find { |o, _, _| o }
        nf = g.entities.add_face(outer[2])
        pairs.reject { |o, _, _| o }.each do |_, _, nw|
          h = g.entities.add_face(nw)
          h.erase! if h && h.valid?
        end
        nf = g.entities.grep(Sketchup::Face).max_by(&:area)
        area = nf.area * IN2_TO_M2
        face.erase! if replace
        { entity: g, face: nf, area_m2: area.round(6), holes: pairs.count { |o, _, _| !o }, message: "offset #{dist} mm, area #{area.round(3)} m2" }
      end
    end

    # ==== ARCHITECTURE =============================================================================================
    # Straight wall from p0 to p1 (plan, mm; z of p0 is the base). kind picks the repo standard thickness (external
    # 230, internal 150, fallback 115) unless thickness is given. justify: center | left | right of the p0 -> p1 line.
    def self.apply_wall(model, p0, p1, kind: 'external', thickness: nil, height: 2700, justify: 'center', name: nil)
      raise ToolError, "kind must be one of #{WALL_MM.keys.join(', ')}" unless WALL_MM.key?(kind.to_s)
      raise ToolError, 'justify must be center, left or right' unless %w[center left right].include?(justify.to_s)

      t = thickness ? pos(thickness, 'thickness') : WALL_MM[kind.to_s].to_f
      h = pos(height, 'height')
      a = pt3(p0, 'p0')
      b = Geom::Point3d.new(pt3(p1, 'p1').x, pt3(p1, 'p1').y, a.z)
      raise ToolError, 'wall is too short' if a.distance(b) < 50.mm

      operation(model, 'Wall') do
        dir = (b - a).normalize
        side = Z_AXIS.cross(dir).normalize # left of the direction
        o = case justify.to_s
            when 'center' then a - side * (t / 2.0).mm
            when 'left' then a
            else a - side * t.mm
            end
        g = obox(model.active_entities, o, dir, side, Z_AXIS, a.distance(b), t.mm, h.mm, name: (name || "Wall #{kind} #{t.round}"))
        { 'type' => 'wall', 'kind' => kind.to_s, 'thickness_mm' => t, 'height_mm' => h, 'openings' => '[]' }.each { |k, v| g.set_attribute(W3, k, v) }
        { entity: g, length_mm: a.distance(b).to_mm.round(1), thickness_mm: t, height_mm: h, message: "wall #{t.round} x #{h.round} mm" }
      end
    end

    # Opening through a wall at `point` on its face (normal = the face normal, horizontal). Cuts the full thickness
    # and adds a lintel (default 150 mm deep, 150 mm bearing each side) above it. sill nil: door 0, window 900.
    def self.apply_opening(model, wall, point:, normal:, width:, height:, kind: 'door', sill: nil, lintel: true, bearing: 150, lintel_h: 150)
      raise ToolError, 'pick a wall (a solid group)' unless wall.is_a?(Sketchup::Group) && wall.valid?
      raise ToolError, 'kind must be door or window' unless %w[door window].include?(kind.to_s)

      w = pos(width, 'width')
      h = pos(height, 'height')
      sl = sill.nil? ? (kind.to_s == 'door' ? 0.0 : 900.0) : num(sill, 'sill')
      raise ToolError, 'sill must not be negative' if sl < 0

      bear = num(bearing, 'bearing')
      lh = lintel ? pos(lintel_h, 'lintel depth') : 0.0
      c = pt3(point, 'point')
      nn = vec3(normal, 'normal')
      raise ToolError, 'the wall face must be vertical' if nn.z.abs > 0.2

      n = Geom::Vector3d.new(nn.x, nn.y, 0).normalize
      across = Z_AXIS.cross(n).normalize
      bb = wall.bounds
      zb = bb.min.z
      ns = (0..7).map { |i| dotp(bb.corner(i), n) }
      as = (0..7).map { |i| dotp(bb.corner(i), across) }
      lo = ns.min
      hi = ns.max
      cd = dotp(c, across)
      raise ToolError, 'opening and lintel exceed the wall height' if (sl + h + lh).mm > (bb.max.z - bb.min.z) + 0.01.mm
      raise ToolError, 'opening does not fit inside the wall length' if cd - (w / 2.0).mm - (lintel ? bear.mm : 0) < as.min - 0.01.mm || cd + (w / 2.0).mm + (lintel ? bear.mm : 0) > as.max + 0.01.mm

      operation(model, "#{kind.to_s.capitalize} opening") do
        ents = wall.parent.entities
        at = ->(plane) { c + n * (plane - dotp(c, n)) }
        base = at.call(hi + MARGIN.mm)
        base = Geom::Point3d.new(base.x, base.y, zb + sl.mm)
        o = base - across * (w / 2.0).mm
        cutter = obox(ents, o, across, Z_AXIS, n.reverse, w.mm, h.mm, (hi - lo) + 2 * MARGIN.mm, name: 'opening cutter')
        res = cut(wall, cutter, 'Opening')
        ops = JSON.parse(res.get_attribute(W3, 'openings') || '[]')
        ops << { 'kind' => kind.to_s, 'width_mm' => w, 'height_mm' => h, 'sill_mm' => sl, 'at' => mm_a(c) }
        res.set_attribute(W3, 'openings', JSON.generate(ops))
        lin = nil
        if lintel
          lb = at.call(hi)
          lb = Geom::Point3d.new(lb.x, lb.y, zb + (sl + h).mm)
          lo_pt = lb - across * (w / 2.0 + bear).mm
          lin = obox(ents, lo_pt, across, n.reverse, Z_AXIS, (w + 2 * bear).mm, hi - lo, lh.mm, name: 'Lintel')
          { 'type' => 'lintel', 'bearing_mm' => bear, 'depth_mm' => lh, 'span_mm' => w + 2 * bear }.each { |k, v| lin.set_attribute(W3, k, v) }
        end
        { entity: res, replaced: wall, lintel: lin, removed_m3: nil, message: "#{kind} #{w.round} x #{h.round} mm#{lintel ? ', lintel ' + (w + 2 * bear).round.to_s + ' mm' : ''}" }
      end
    end

    # Gable or hip roof over the bounding rectangle of a horizontal face (or [x0, y0, x1, y1, z] in mm) with
    # pitch (degrees, 5-60) and overhang (mm, measured from the walls). A solid massing roof: ridge along the long side.
    def self.apply_roof(model, source, kind: 'gable', pitch: 25, overhang: 600)
      raise ToolError, 'kind must be gable or hip' unless %w[gable hip].include?(kind.to_s)

      pt = num(pitch, 'pitch')
      raise ToolError, 'pitch must be between 5 and 60 degrees' unless pt >= 5 && pt <= 60

      ov = num(overhang, 'overhang')
      raise ToolError, 'overhang must be between 0 and 2000 mm' unless ov >= 0 && ov <= 2000

      if source.is_a?(Sketchup::Face)
        raise ToolError, 'pick a horizontal face' unless source.valid? && source.normal.z.abs > 0.999

        bb = source.bounds
        x0, y0, x1, y1, z = bb.min.x, bb.min.y, bb.max.x, bb.max.y, bb.min.z
        ents = source.parent.entities
      else
        raise ToolError, 'give a horizontal face or [x0, y0, x1, y1, z] in mm' unless source.is_a?(Array) && source.size == 5 && source.all? { |q| q.is_a?(Numeric) }

        x0, y0, x1, y1, z = source.map { |q| q.to_f.mm }
        ents = model.active_entities
      end
      raise ToolError, 'the roof footprint is degenerate' if (x1 - x0) < 100.mm || (y1 - y0) < 100.mm

      along_x = (x1 - x0) >= (y1 - y0)
      u0, u1, v0, v1 = along_x ? [x0, x1, y0, y1] : [y0, y1, x0, x1]
      o = ov.mm
      uu0 = u0 - o
      uu1 = u1 + o
      vv0 = v0 - o
      vv1 = v1 + o
      vm = (v0 + v1) / 2.0
      half = (vv1 - vv0) / 2.0
      rise = half * Math.tan(pt.degrees)
      m = ->(u, v, zz) { along_x ? Geom::Point3d.new(u, v, zz) : Geom::Point3d.new(v, u, zz) }
      operation(model, "#{kind.to_s.capitalize} roof") do
        g = nil
        if kind.to_s == 'gable'
          g = extrude_loop(ents, [[m.call(uu0, vv0, z), m.call(uu0, vv1, z), m.call(uu0, vm, z + rise)]], along_x ? X_AXIS : Y_AXIS, uu1 - uu0, name: 'Gable roof')
        else
          g = ents.add_group
          g.name = 'Hip roof'
          ge = g.entities
          a = m.call(uu0, vv0, z)
          b = m.call(uu1, vv0, z)
          cc = m.call(uu1, vv1, z)
          d = m.call(uu0, vv1, z)
          ge.add_face(a, b, cc, d)
          if (uu1 - uu0) - 2 * half < 0.01.mm
            apex = m.call((uu0 + uu1) / 2.0, vm, z + rise)
            [[a, b], [b, cc], [cc, d], [d, a]].each { |p, q| ge.add_face(p, q, apex) }
          else
            r1 = m.call(uu0 + half, vm, z + rise)
            r2 = m.call(uu1 - half, vm, z + rise)
            ge.add_face(a, b, r2, r1)
            ge.add_face(b, cc, r2)
            ge.add_face(cc, d, r1, r2)
            ge.add_face(d, a, r1)
          end
          raise ToolError, 'hip roof did not close into a solid' unless g.manifold?

          reorient!(ge)
        end
        { 'type' => 'roof', 'kind' => kind.to_s, 'pitch_deg' => pt, 'overhang_mm' => ov, 'rise_mm' => rise.to_mm.round(1) }.each { |k, v| g.set_attribute(W3, k, v) }
        { entity: g, rise_mm: rise.to_mm.round(1), pitch_deg: pt, volume_m3: volume_m3(g), message: "#{kind} roof #{pt.round(1)} deg, rise #{rise.to_mm.round} mm" }
      end
    end

    # Horizontal face of a room group: the largest face that faces up or down.
    def self.room_face(e)
      if e.is_a?(Sketchup::Face)
        e
      elsif e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
        entities_of(e).grep(Sketchup::Face).select { |f| f.normal.z.abs > 0.999 }.max_by(&:area)
      end
    end

    def self.room_name(e)
      n = e.get_attribute(W3, 'room')
      n = nil unless n.is_a?(String) && !n.empty?
      n || (e.respond_to?(:name) && !e.name.to_s.empty? ? e.name.to_s : "Room #{e.entityID}")
    end

    def self.room_like?(e)
      return false unless e.is_a?(Sketchup::Face) || instance?(e)

      e.get_attribute(W3, 'room') ? true : false
    end

    # Area table (m2) of rooms: groups or faces carrying the room attribute (rect_face / tools tag them), or the
    # entities passed in. Writes area_m2 on each room and the table on the model; returns rows and the total.
    def self.apply_room_areas(model, rooms = nil)
      list = rooms ? Array(rooms).select { |e| e.respond_to?(:valid?) && e.valid? } : model.active_entities.to_a.select { |e| room_like?(e) || (instance?(e) && e.name.to_s =~ /\Aroom/i) }
      raise ToolError, 'no rooms found: tag faces or groups as rooms, or pass them in' if list.empty?

      operation(model, 'Room areas') do
        rows = list.map do |e|
          f = room_face(e)
          raise ToolError, "#{room_name(e)} has no horizontal face to measure" unless f

          a = (f.area * IN2_TO_M2).round(3)
          e.set_attribute(W3, 'area_m2', a)
          { name: room_name(e), area_m2: a, entity: e }
        end
        total = rows.sum { |r| r[:area_m2] }.round(3)
        model.set_attribute(W3, 'room_table', JSON.generate(rows.map { |r| { 'name' => r[:name], 'area_m2' => r[:area_m2] } }))
        text = rows.map { |r| format('%-24s %8.2f m2', r[:name], r[:area_m2]) }.join("\n") + format("\n%-24s %8.2f m2", 'TOTAL', total)
        { entity: rows.first[:entity], rows: rows, total_m2: total, report: text, message: "#{rows.size} rooms, #{total} m2" }
      end
    end

    # Stair from structure.rb / architecture.rb: shape straight (rises along +x) or dogleg. origin / rise / width / going in mm.
    def self.apply_stair(model, origin:, rise:, shape: 'straight', width: 1100, going: 270, max_riser: 170)
      o = origin.is_a?(Array) && origin.size == 3 && origin.all? { |q| q.is_a?(Numeric) } ? origin.map(&:to_f) : raise(ToolError, 'origin must be [x, y, z] in mm')
      r = pos(rise, 'rise')
      raise ToolError, 'shape must be straight or dogleg' unless %w[straight dogleg].include?(shape.to_s)

      operation(model, "#{shape.to_s.capitalize} stair") do
        ents = model.active_entities
        if shape.to_s == 'straight'
          g, facts = Procedural::Architecture.stair_straight(ents, o[0], o[1], o[2], width.to_f, r, going: going.to_f, max_riser: max_riser.to_f)
          risers = facts['risers']
        else
          g, facts = Procedural::Structure.dogleg(ents, o[0], o[1], o[2], r, w: width.to_f, going: going.to_f, max_riser: max_riser.to_f)
          risers = facts[:flights].sum { |f| f['risers'] }
        end
        { 'type' => 'stair', 'shape' => shape.to_s, 'rise_mm' => r, 'risers' => risers }.each { |k, v| g.set_attribute(W3, k, v) }
        { entity: g, risers: risers, message: "#{shape} stair, #{risers} risers" }
      end
    end

    # ==== GEOMETRY QUALITY ======================================================================================
    def self.sid(e)
      e.entityID
    end

    # Signed volume of the closed shell by the divergence theorem: > 0 when the normals point outward.
    def self.signed_volume(ents)
      ents.grep(Sketchup::Face).sum do |f|
        p = f.vertices[0].position
        f.area * f.normal.dot(Geom::Vector3d.new(p.x, p.y, p.z)) / 3.0
      end
    end

    def self.coplanar_edges(ents)
      ents.grep(Sketchup::Edge).select do |e|
        fs = e.faces
        fs.size == 2 && fs[0].normal.samedirection?(fs[1].normal) && fs[0].material == fs[1].material &&
          fs[0].back_material == fs[1].back_material && fs[0].layer == fs[1].layer
      end
    end

    def self.shell_stats(ents)
      edges = ents.grep(Sketchup::Edge)
      faces = ents.grep(Sketchup::Face)
      conflicts = edges.select do |e|
        fs = e.faces
        fs.size == 2 && e.reversed_in?(fs[0]) == e.reversed_in?(fs[1])
      end
      stray = edges.select { |e| e.faces.empty? }
      open_e = edges.select { |e| e.faces.size == 1 }
      nonm = edges.select { |e| e.faces.size > 2 }
      { faces: faces.size, edges: edges.size, stray: stray.size, open: open_e.size, nonmanifold: nonm.size, conflicts: conflicts.size,
        mergeable: coplanar_edges(ents).size, inward: (open_e.empty? && !faces.empty? && signed_volume(ents) < 0) }
    end

    # Report for each group / component (model selection or root when none given): manifold?, holes (open edges),
    # stray edges, internal faces (edges with 3+ faces), reversed faces (orientation conflicts, inward shell) and
    # mergeable coplanar faces. Read-only.
    def self.apply_solid_check(model, targets = nil)
      list = targets ? Array(targets) : (model.selection.select { |e| instance?(e) }.then { |s| s.empty? ? model.active_entities.select { |e| instance?(e) } : s })
      list = list.select { |e| e.respond_to?(:valid?) && e.valid? }
      raise ToolError, 'no groups or components to check' if list.empty?
      raise ToolError, 'solid check works on groups and components' unless list.all? { |e| instance?(e) }

      rows = list.map do |t|
        s = shell_stats(entities_of(t))
        issues = []
        issues << "#{s[:open]} open edge(s) (hole)" if s[:open] > 0
        issues << "#{s[:stray]} stray edge(s)" if s[:stray] > 0
        issues << "#{s[:nonmanifold]} edge(s) shared by 3+ faces (internal faces)" if s[:nonmanifold] > 0
        issues << "#{s[:conflicts]} reversed face boundary(ies)" if s[:conflicts] > 0
        issues << 'normals point inward' if s[:inward]
        issues << 'empty' if s[:faces].zero?
        { name: (t.name.to_s.empty? ? t.typename : t.name), pid: t.persistent_id, manifold: t.manifold?, faces: s[:faces], edges: s[:edges],
          open_edges: s[:open], stray_edges: s[:stray], internal_edges: s[:nonmanifold], reversed: s[:conflicts], inward: s[:inward],
          mergeable_coplanar: s[:mergeable], volume_m3: (t.manifold? ? volume_m3(t) : nil), issues: issues, ok: t.manifold? && issues.empty? }
      end
      bad = rows.count { |r| !r[:ok] }
      text = rows.map { |r| "#{r[:ok] ? 'OK  ' : 'FAIL'} #{r[:name]}: #{r[:manifold] ? 'solid' : 'NOT solid'}, #{r[:faces]} faces#{r[:issues].empty? ? '' : ' - ' + r[:issues].join('; ')}" }.join("\n")
      { entity: list.first, rows: rows, bad: bad, report: text, message: "#{rows.size} checked, #{bad} with problems" }
    end

    # Make orientation consistent across each connected shell (flip the odd faces out), then flip the whole shell
    # when it points inward. Returns the number of faces flipped.
    def self.reorient!(ents)
      seen = {}
      flipped = 0
      ents.grep(Sketchup::Face).each do |start|
        next if seen[sid(start)]

        seen[sid(start)] = true
        queue = [start]
        until queue.empty?
          f = queue.shift
          f.edges.each do |e|
            fs = e.faces
            next unless fs.size == 2

            o = fs.find { |x| sid(x) != sid(f) }
            next if o.nil? || seen[sid(o)]

            seen[sid(o)] = true
            if e.reversed_in?(f) == e.reversed_in?(o)
              o.reverse!
              flipped += 1
            end
            queue << o
          end
        end
      end
      if signed_volume(ents) < 0 && ents.grep(Sketchup::Edge).none? { |e| e.faces.size == 1 }
        ents.grep(Sketchup::Face).each(&:reverse!)
        flipped += ents.grep(Sketchup::Face).size
      end
      flipped
    end

    # Close planar open boundary loops of at most max_edges edges with a face. Returns how many were closed.
    def self.close_holes!(ents, max_edges)
      used = {}
      closed = 0
      ents.grep(Sketchup::Edge).select { |e| e.faces.size == 1 }.each do |e0|
        next if used[sid(e0)]

        used[sid(e0)] = true
        chain = [e0]
        start_v = e0.start
        cur_v = e0.end
        until sid(cur_v) == sid(start_v) || chain.size > max_edges
          nxt = cur_v.edges.find { |x| x.faces.size == 1 && !used[sid(x)] }
          break unless nxt

          used[sid(nxt)] = true
          chain << nxt
          cur_v = nxt.other_vertex(cur_v)
        end
        next unless sid(cur_v) == sid(start_v) && chain.size >= 3 && chain.size <= max_edges

        pts = chain.map { |e| e.start.position }
        plane = Geom.fit_plane_to_points(*pts)
        next unless pts.all? { |p| p.distance_to_plane(plane) < 0.1.mm }

        begin
          ents.add_face(chain)
          closed += 1
        rescue ArgumentError
          next
        end
      end
      closed
    end

    def self.merge_coplanar!(ents)
      n = 0
      coplanar_edges(ents).each do |e|
        next unless e.valid?

        e.erase!
        n += 1
      end
      n
    end

    # Repair each group / component: delete stray edges, fix reversed faces (and an inward shell), close small
    # planar holes (up to max_hole_edges edges), merge coplanar faces. Returns before / after reports.
    def self.apply_solid_repair(model, targets, close_holes: true, max_hole_edges: 12, merge: true)
      list = Array(targets).select { |e| e.respond_to?(:valid?) && e.valid? }
      raise ToolError, 'select the groups or components to repair' if list.empty?
      raise ToolError, 'solid repair works on groups and components' unless list.all? { |e| instance?(e) }

      operation(model, 'Solid repair') do
        rows = list.map do |t|
          ents = entities_of(t)
          before = shell_stats(ents)
          fixes = { stray_deleted: 0, faces_flipped: 0, holes_closed: 0, merged: 0 }
          ents.grep(Sketchup::Edge).select { |e| e.faces.empty? }.each do |e|
            e.erase! if e.valid?
            fixes[:stray_deleted] += 1
          end
          fixes[:faces_flipped] += reorient!(ents)
          if close_holes
            fixes[:holes_closed] = close_holes!(ents, max_hole_edges.to_i)
            fixes[:faces_flipped] += reorient!(ents) if fixes[:holes_closed] > 0
          end
          fixes[:merged] = merge_coplanar!(ents) if merge
          after = shell_stats(ents)
          { name: (t.name.to_s.empty? ? t.typename : t.name), pid: t.persistent_id, fixes: fixes, before: before, after: after, solid_after: t.manifold? }
        end
        done = rows.sum { |r| r[:fixes].values.sum }
        { entity: list.first, rows: rows, message: "#{done} fix(es) on #{rows.size} object(s), #{rows.count { |r| r[:solid_after] }} solid" }
      end
    end

    def self.collect_scopes(ents, acc = [], seen = {})
      acc << ents
      ents.each do |e|
        next unless instance?(e)

        d = e.is_a?(Sketchup::Group) ? e.entities : e.definition.entities
        key = e.is_a?(Sketchup::Group) ? e.entityID : e.definition.entityID
        next if seen[key]

        seen[key] = true
        collect_scopes(d, acc, seen)
      end
      acc
    end

    # Cleanup of the given groups / components (or the whole model): delete stray edges, merge coplanar faces
    # (same material and tag), and purge unused definitions, materials and tags.
    def self.apply_cleanup(model, targets = nil, purge: false, merge: true)
      scopes = if targets
                 list = Array(targets).select { |e| e.respond_to?(:valid?) && e.valid? }
                 raise ToolError, 'cleanup works on groups and components' unless list.all? { |e| instance?(e) }

                 list.flat_map { |t| collect_scopes(entities_of(t)) }
               else
                 collect_scopes(model.entities)
               end
      operation(model, 'Cleanup') do
        stray = 0
        merged = 0
        scopes.uniq { |s| s.object_id }.each do |ents|
          ents.grep(Sketchup::Edge).select { |e| e.faces.empty? }.each do |e|
            e.erase! if e.valid?
            stray += 1
          end
          merged += merge_coplanar!(ents) if merge
        end
        purged = { definitions: 0, materials: 0, tags: 0 }
        if purge
          { definitions: model.definitions, materials: model.materials, tags: model.layers }.each do |k, col|
            next unless col.respond_to?(:purge_unused)

            n0 = col.count
            col.purge_unused
            purged[k] = n0 - col.count
          end
        end
        { entity: nil, stray_deleted: stray, merged: merged, purged: purged, message: "#{stray} stray edge(s), #{merged} coplanar merge(s), purged #{purged.values.sum}" }
      end
    end

    # ==== helper for recipes: a rectangle face (not a menu tool) ============================================
    PLANES = { 'xy' => [X_AXIS, Y_AXIS], 'xz' => [X_AXIS, Z_AXIS], 'yz' => [Y_AXIS, Z_AXIS] }.freeze

    def self.apply_rect_face(model, origin:, w:, h:, plane: 'xy', room: nil)
      pl = PLANES.fetch(plane.to_s) { raise ToolError, 'plane must be xy, xz or yz' }
      o = pt3(origin, 'origin')
      ww = pos(w, 'w').mm
      hh = pos(h, 'h').mm
      operation(model, 'Rectangle') do
        f = model.active_entities.add_face(o, o + pl[0] * ww, o + pl[0] * ww + pl[1] * hh, o + pl[1] * hh)
        raise ToolError, 'could not make the rectangle' unless f

        f.set_attribute(W3, 'room', room.to_s) if room
        { entity: f, message: "rectangle #{w} x #{h} mm" }
      end
    end

    # ==== REGISTRY + interactive tools =============================================================================
    REGISTRY = {}
    CLASSES = {}
    WORKSPACES = [['joinery', 'Furniture and Joinery'], ['transform', 'Transform'], ['architecture', 'Architecture'], ['quality', 'Geometry Quality']].freeze

    def self.close_edit(model)
      model.close_active while model.active_path && !model.active_path.empty?
    end

    def self.selection_instances(model)
      s = model.selection.select { |e| instance?(e) }
      raise ToolError, 'select the groups or components first' if s.empty?

      s
    end

    def self.board_of(pick)
      b = pick[:board]
      raise ToolError, 'pick a face on a board (a group)' unless b.is_a?(Sketchup::Group)

      b
    end

    def self.nrm_a(n)
      [n.x, n.y, n.z]
    end

    def self.tool(id, label, workspace, picks, params, desc, &run)
      REGISTRY[id] = { id: id, label: label, workspace: workspace, picks: picks, params: params, desc: desc, run: run }
    end

    # ---- tool definitions: picks are collected in order; params are typed in the VCB (Enter cycles to the next)
    tool('panel_from_face', 'Panel from Face', 'joinery', [:face], [{ key: 't', label: 'Thickness mm', default: 18.0, type: :num }, { key: 'kind', label: 'Kind', default: 'panel', type: :str }],
         'Click a face: it becomes a board. Type thickness in mm.') do |m, p, v|
      apply_panel_from_face(m, p[0][:face], t: v['t'], kind: v['kind'])
    end
    tool('drill', 'Drill Hole', 'joinery', [:face_point], [{ key: 'dia', label: 'Diameter mm', default: 8.0, type: :num }, { key: 'depth', label: 'Depth mm', default: 12.0, type: :num }],
         'Click a board face where the hole goes. Type diameter, then depth (mm).') do |m, p, v|
      b = board_of(p[0])
      close_edit(m)
      apply_drill(m, b, mm_a(p[0][:point]), nrm_a(p[0][:normal]), dia: v['dia'], depth: v['depth'])
    end
    tool('groove', 'Groove / Dado', 'joinery', %i[face_point point], [{ key: 'width', label: 'Width mm', default: 8.0, type: :num }, { key: 'depth', label: 'Depth mm', default: 8.0, type: :num }],
         'Click the groove start on a board face, then its end. Type width, then depth (mm).') do |m, p, v|
      b = board_of(p[0])
      close_edit(m)
      p1 = p[1].project_to_plane([p[0][:point], p[0][:normal]])
      apply_groove(m, b, mm_a(p[0][:point]), mm_a(p1), nrm_a(p[0][:normal]), width: v['width'], depth: v['depth'])
    end
    tool('rabbet', 'Rabbet', 'joinery', %i[face_point point], [{ key: 'width', label: 'Width mm', default: 9.0, type: :num }, { key: 'depth', label: 'Depth mm', default: 9.0, type: :num }],
         'Click the start of the board edge on its face, then the end of that edge. Type width, then depth (mm).') do |m, p, v|
      b = board_of(p[0])
      close_edit(m)
      n = p[0][:normal]
      p0 = p[0][:point]
      p1 = p[1].project_to_plane([p0, n])
      dir = (p1 - p0).normalize
      inward = n.cross(dir).normalize
      inward = inward.reverse if dotp(p[0][:center] - p0, inward) < 0
      apply_rabbet(m, b, mm_a(p0), mm_a(p1), nrm_a(n), nrm_a(inward), width: v['width'], depth: v['depth'])
    end
    tool('round_corner', 'Round Corner', 'joinery', [:face_point], [{ key: 'radius', label: 'Radius mm', default: 25.0, type: :num }],
         'Click near the board corner on the face you see (plan view is best). Type radius (mm).') do |m, p, v|
      b = board_of(p[0])
      close_edit(m)
      apply_round_corner(m, b, corner: mm_a(p[0][:point]), radius: v['radius'], axis: nrm_a(p[0][:normal]))
    end
    tool('edge_profile', 'Edge Profile', 'joinery', [:edges], [{ key: 'profile', label: 'Profile', default: 'chamfer', type: :str }, { key: 'size', label: 'Size mm', default: 3.0, type: :num }],
         'Open the board (double-click), select its edges, click here. Type profile (chamfer or ovolo), then size (mm).') do |m, p, v|
      b = m.active_path&.last
      raise ToolError, 'open the board for editing (double-click it) and select its edges first' unless b.is_a?(Sketchup::Group)

      close_edit(m)
      apply_edge_profile(m, b, p[0], profile: v['profile'], size: v['size'])
    end
    tool('align', 'Align', 'transform', %i[entity selection], [{ key: 'axis', label: 'Axis', default: 'x', type: :str }, { key: 'mode', label: 'Mode', default: 'min', type: :str }],
         'Click the reference object, then click again with the others selected. Type axis (x/y/z), then min / center / max.') do |m, p, v|
      apply_align(m, [p[0]] + (p[1] - [p[0]]), axis: v['axis'], mode: v['mode'])
    end
    tool('distribute', 'Distribute', 'transform', [:selection], [{ key: 'axis', label: 'Axis', default: 'x', type: :str }],
         'Select three or more objects, click. Gaps become equal along the axis (type x, y or z).') do |m, p, v|
      apply_distribute(m, p[0], axis: v['axis'])
    end
    tool('mirror', 'Mirror', 'transform', %i[selection point], [{ key: 'axis', label: 'Axis', default: 'x', type: :str }],
         'Select objects, click, then click a point on the mirror plane. Type the axis the plane faces (x, y or z).') do |m, p, v|
      apply_mirror(m, p[0], point: mm_a(p[1]), axis: v['axis'], copy: true)
    end
    tool('array_along_path', 'Array Along Path', 'transform', %i[entity edges], [{ key: 'spacing', label: 'Spacing mm', default: 300.0, type: :num }],
         'Click the object to repeat, then select the path edges and click. Type spacing (mm).') do |m, p, v|
      apply_array_along_path(m, p[0], path: chain_points(p[1]), spacing: v['spacing'])
    end
    tool('smart_offset', 'Smart Offset', 'transform', [:face], [{ key: 'distance', label: 'Distance mm', default: 50.0, type: :num }],
         'Click a face. Type the distance in mm: positive inward, negative outward. Holes are kept.') do |m, p, v|
      apply_smart_offset(m, p[0][:face], distance: v['distance'])
    end
    tool('wall', 'Wall', 'architecture', %i[point point], [{ key: 'kind', label: 'Kind', default: 'external', type: :str }, { key: 'height', label: 'Height mm', default: 2700.0, type: :num }],
         'Click the wall start and end. Type external (230), internal (150) or fallback (115), then the height (mm).') do |m, p, v|
      apply_wall(m, mm_a(p[0]), mm_a(p[1]), kind: v['kind'], height: v['height'])
    end
    tool('opening', 'Door / Window Opening', 'architecture', [:face_point],
         [{ key: 'kind', label: 'Kind', default: 'door', type: :str }, { key: 'width', label: 'Width mm', default: 900.0, type: :num }, { key: 'height', label: 'Height mm', default: 2100.0, type: :num }, { key: 'sill', label: 'Sill mm (-1 auto)', default: -1.0, type: :num }],
         'Click a wall face where the opening is centred. Type door or window, width, height, sill (mm).') do |m, p, v|
      w = board_of(p[0])
      close_edit(m)
      apply_opening(m, w, point: mm_a(p[0][:point]), normal: nrm_a(p[0][:normal]), width: v['width'], height: v['height'], kind: v['kind'], sill: v['sill'].to_f < 0 ? nil : v['sill'])
    end
    tool('roof', 'Roof', 'architecture', [:face], [{ key: 'kind', label: 'Kind', default: 'gable', type: :str }, { key: 'pitch', label: 'Pitch deg', default: 25.0, type: :num }, { key: 'overhang', label: 'Overhang mm', default: 600.0, type: :num }],
         'Click a horizontal face (the wall top or floor outline). Type gable or hip, pitch (deg), overhang (mm).') do |m, p, v|
      apply_roof(m, p[0][:face], kind: v['kind'], pitch: v['pitch'], overhang: v['overhang'])
    end
    tool('room_areas', 'Room Areas', 'architecture', [:click], [],
         'Click: the area table (m2) of every room (faces or groups tagged as rooms, or named Room...).') do |m, _p, _v|
      sel = m.selection.select { |e| e.is_a?(Sketchup::Face) || instance?(e) }
      apply_room_areas(m, sel.empty? ? nil : sel)
    end
    tool('stair', 'Stair', 'architecture', [:point], [{ key: 'shape', label: 'Shape', default: 'straight', type: :str }, { key: 'rise', label: 'Floor rise mm', default: 3000.0, type: :num }, { key: 'width', label: 'Width mm', default: 1100.0, type: :num }],
         'Click the foot of the stair. Type straight or dogleg, the floor-to-floor rise (mm), then the width (mm).') do |m, p, v|
      apply_stair(m, origin: mm_a(p[0]), rise: v['rise'], shape: v['shape'], width: v['width'])
    end
    tool('solid_check', 'Solid Check', 'quality', [:click], [],
         'Select groups or components (or none for all) and click: manifold, holes, stray edges, reversed faces, internal faces.') do |m, _p, _v|
      sel = m.selection.select { |e| instance?(e) }
      apply_solid_check(m, sel.empty? ? nil : sel)
    end
    tool('solid_repair', 'Solid Repair', 'quality', [:selection], [],
         'Select groups or components and click: reversed faces, stray edges, small holes and coplanar faces are fixed.') do |m, p, _v|
      apply_solid_repair(m, p[0])
    end
    tool('cleanup', 'Cleanup', 'quality', [:click], [],
         'Click: stray edges and coplanar splits removed, unused definitions, materials and tags purged (selection only, or all).') do |m, _p, _v|
      sel = m.selection.select { |e| instance?(e) }
      apply_cleanup(m, sel.empty? ? nil : sel)
    end

    # Ordered polyline from a set of connected edges (world mm points).
    def self.chain_points(edges)
      es = Array(edges).select { |e| e.is_a?(Sketchup::Edge) && e.valid? }
      raise ToolError, 'select the path edges' if es.empty?

      ends = Hash.new(0)
      es.each { |e| [e.start, e.end].each { |v| ends[sid(v)] += 1 } }
      first = es.find { |e| ends[sid(e.start)] == 1 || ends[sid(e.end)] == 1 } || es[0]
      cur_v = ends[sid(first.start)] == 1 ? first.start : (ends[sid(first.end)] == 1 ? first.end : first.start)
      pts = [cur_v.position]
      left = es.dup
      while (e = left.find { |x| sid(x.start) == sid(cur_v) || sid(x.end) == sid(cur_v) })
        left.delete(e)
        cur_v = e.other_vertex(cur_v)
        pts << cur_v.position
      end
      mm_list = pts.map { |p| mm_a(p) }
      raise ToolError, 'the path edges are not one connected line' unless left.empty?

      mm_list
    end

    PICK_TEXT = { face: 'click a face', face_point: 'click a point on a face', point: 'click a point', entity: 'click an object',
                  selection: 'select objects, then click', edges: 'select edges, then click', click: 'click to run' }.freeze

    # Generic collector: shows the prompts, gathers picks and VCB values, calls the REGISTRY runner.
    class PickTool
      def self.spec
        @spec
      end

      def spec
        self.class.spec
      end

      def activate
        @model = Sketchup.active_model
        @ip = Sketchup::InputPoint.new
        @picks = []
        @vals = spec[:params].map { |p| p[:default] }
        @pi = 0
        @hover = nil
        refresh(@model.active_view)
      end

      def deactivate(view)
        view.invalidate
      end

      def resume(view)
        refresh(view)
      end

      def suspend(view)
        view.invalidate
      end

      def enableVCB?
        true
      end

      def onCancel(_reason, view)
        if @picks.empty?
          @model.select_tool(nil)
        else
          @picks = []
          refresh(view)
        end
      end

      def refresh(view)
        kind = spec[:picks][@picks.size]
        vals = spec[:params].each_with_index.map { |p, i| "#{p[:label]} #{@vals[i]}" }.join(', ')
        Sketchup.status_text = "#{spec[:label]}: #{PICK_TEXT[kind]}. #{spec[:desc]}#{vals.empty? ? '' : ' [' + vals + ']'}"
        par = spec[:params][@pi]
        Sketchup.vcb_label = par ? par[:label] : ''
        Sketchup.vcb_value = par ? @vals[@pi].to_s : ''
        view.invalidate
      end

      def parse_val(text, par)
        s = text.to_s.strip
        raise ArgumentError, 'empty' if s.empty?
        return s.downcase if par[:type] == :str

        Float(s.sub(/\s*mm\z/i, ''))
      rescue ArgumentError
        raise if par[:type] == :str

        s.to_l.to_mm
      end

      def onUserText(text, view)
        par = spec[:params][@pi]
        return unless par

        @vals[@pi] = parse_val(text, par)
        @pi = (@pi + 1) % spec[:params].size
        refresh(view)
      rescue StandardError => e
        UI.beep
        Sketchup.status_text = "Could not read #{text}: #{e.message}"
      end

      def pick_face(view, x, y)
        ph = view.pick_helper
        ph.do_pick(x, y)
        ph.count.times do |i|
          leaf = ph.leaf_at(i)
          next unless leaf.is_a?(Sketchup::Face)

          path = ph.path_at(i) || []
          board = path.reverse.find { |e| e.is_a?(Sketchup::Group) }
          return { face: leaf, tr: ph.transformation_at(i), path: path, board: board }
        end
        nil
      end

      def pick_entity(view, x, y)
        ph = view.pick_helper
        ph.do_pick(x, y)
        ph.count.times do |i|
          path = ph.path_at(i) || []
          e = path.find { |q| ModellingTools.instance?(q) }
          return e if e
        end
        nil
      end

      def onMouseMove(_flags, x, y, view)
        @ip.pick(view, x, y)
        kind = spec[:picks][@picks.size]
        if %i[face face_point].include?(kind)
          h = pick_face(view, x, y)
          @hover = h ? h[:face].outer_loop.vertices.map { |v| v.position.transform(h[:tr]) } : nil
        else
          @hover = nil
        end
        view.tooltip = @ip.tooltip if @ip.valid?
        view.invalidate
      end

      def onLButtonDown(_flags, x, y, view)
        kind = spec[:picks][@picks.size]
        case kind
        when :face
          h = pick_face(view, x, y)
          return deny('No face under the cursor') unless h

          @picks << h
        when :face_point
          h = pick_face(view, x, y)
          return deny('No face under the cursor') unless h

          @ip.pick(view, x, y)
          n = h[:face].normal.transform(h[:tr]).normalize
          n.reverse! if n.dot(view.camera.direction) > 0 # the side you are looking at
          h[:point] = @ip.position
          h[:normal] = n
          h[:center] = h[:face].bounds.center.transform(h[:tr])
          @picks << h
        when :point
          @ip.pick(view, x, y)
          @picks << @ip.position
        when :entity
          e = pick_entity(view, x, y)
          return deny('No group or component under the cursor') unless e

          @picks << e
        when :selection
          s = @model.selection.to_a
          return deny('Select objects first') if s.empty?

          @picks << s
        when :edges
          s = @model.selection.grep(Sketchup::Edge)
          return deny('Select edges first') if s.empty?

          @picks << s
        when :click
          @picks << true
        end
        @picks.size >= spec[:picks].size ? finish(view) : refresh(view)
      end

      def deny(msg)
        Sketchup.status_text = msg
        nil
      end

      def onReturn(view)
        finish(view) if spec[:picks][@picks.size] == :click || (spec[:picks][@picks.size] == :selection && !@model.selection.empty?)
      end

      def finish(view)
        vals = {}
        spec[:params].each_with_index { |p, i| vals[p[:key]] = @vals[i] }
        r = spec[:run].call(@model, @picks, vals)
        Sketchup.status_text = "#{spec[:label]}: #{r[:message]}"
        UI.messagebox(r[:report]) if r[:report] && !ENV['ARCHITECT_AI_SELFTEST']
        @model.selection.clear
        @model.selection.add(r[:entity]) if r[:entity].respond_to?(:valid?) && r[:entity].valid? && r[:entity].is_a?(Sketchup::Drawingelement)
      rescue StandardError => e
        Sketchup.status_text = "#{spec[:label]} failed: #{e.message}"
        UI.messagebox("#{spec[:label]}: #{e.message}") unless ENV['ARCHITECT_AI_SELFTEST']
      ensure
        @picks = []
        refresh(view)
      end

      def draw(view)
        @ip.draw(view) if @ip && @ip.valid?
        if @hover && @hover.size > 2
          view.drawing_color = 'orange'
          view.line_width = 3
          view.draw(GL_LINE_LOOP, @hover)
        end
        pts = @picks.grep(Geom::Point3d) + @picks.grep(Hash).map { |h| h[:point] }.compact
        view.draw_points(pts, 8, 2, 'red') unless pts.empty?
        return unless pts.size >= 1 && @ip && @ip.valid? && spec[:picks][@picks.size] == :point

        view.drawing_color = 'red'
        view.line_width = 1
        view.draw_lines([pts.last, @ip.position])
      end
    end

    REGISTRY.each_value do |s|
      klass = Class.new(PickTool)
      klass.instance_variable_set(:@spec, s)
      const_set("#{s[:id].split('_').map(&:capitalize).join}Tool", klass)
      CLASSES[s[:id]] = klass
    end

    def self.activate(id)
      klass = CLASSES.fetch(id.to_s) { raise ToolError, "unknown tool #{id}" }
      Sketchup.active_model.select_tool(klass.new)
    end
  end
end

require_relative 'recipes'

# Menu + toolbar: Extensions > ARCHITECT AI > Modelling Tools (a submenu per workspace) and one toolbar. Registered once.
unless file_loaded?(__FILE__)
  begin
    mt = UI.menu('Extensions').add_submenu('ARCHITECT AI').add_submenu('Modelling Tools')
    tb = UI::Toolbar.new('ARCHITECT AI Modelling')
    ArchitectAI::ModellingTools::WORKSPACES.each do |ws, title|
      sub = mt.add_submenu(title)
      ArchitectAI::ModellingTools::REGISTRY.each_value.select { |t| t[:workspace] == ws }.each do |t|
        cmd = UI::Command.new(t[:label]) { ArchitectAI::ModellingTools.activate(t[:id]) }
        icon = File.join(__dir__, 'icons', "mt_#{t[:id]}.svg")
        cmd.small_icon = cmd.large_icon = icon if File.exist?(icon)
        cmd.tooltip = t[:label]
        cmd.status_bar_text = t[:desc]
        sub.add_item(cmd)
        tb.add_item(cmd)
      end
    end
    if defined?(ArchitectAI::Recipes)
      mt.add_separator
      mt.add_item('Run Recipe (JSON)...') do
        path = UI.openpanel('Run a recipe', ArchitectAI::Recipes::DIR, '*.json')
        if path
          r = ArchitectAI::Recipes.run_file(path)
          Sketchup.status_text = r[:ok] ? "Recipe #{r[:name]}: #{r[:steps_run]} steps" : "Recipe stopped at step #{r[:failed_step]}: #{r[:error]}"
          UI.messagebox(Sketchup.status_text)
        end
      end
      mt.add_item('Install Example Recipes') do
        UI.messagebox("Saved: #{ArchitectAI::Recipes.install_examples.join(', ')}")
      rescue StandardError => e
        UI.messagebox("Could not save recipes: #{e.message}")
      end
    end
    tb.get_last_state == TB_NEVER_SHOWN ? tb.show : tb.restore
  rescue StandardError => e
    File.write(File.join(ENV['LOCALAPPDATA'] || Dir.tmpdir, 'ArchitectAI', 'load_error.log'), "#{Time.now} modelling_tools menu: #{e.class}: #{e.message}\n", mode: 'a') rescue nil
  end
  file_loaded(__FILE__)
end
