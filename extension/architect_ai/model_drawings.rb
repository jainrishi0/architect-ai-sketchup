# Drawings of ANY SketchUp model, not only houses built by ARCHITECT AI: the four exterior elevations, sections on any
# line (a selected edge, two points, or N/E/S/W at a distance), and plans at any height, of the whole model or of the
# selected groups, components and faces. Reuses the DrawingsAI renderer (hidden surfaces by depth, cut faces filled and
# hatched) and its writers (SVG, DXF, PDF) and scenes. The model is read once per command, so a full set is quick.
require 'json'

module ArchitectAI
  module ModelDrawings
    D = DrawingsAI
    Scope = Struct.new(:label, :id, :storey, :title_line)
    UP = [0.0, 0.0, 1.0].freeze
    # an elevation of the north side is seen from the north, looking south
    LOOK_FROM = { 'N' => 'S', 'E' => 'W', 'S' => 'N', 'W' => 'E' }.freeze
    PLAN_CUT = 1200.0
    MIN_LEVEL_M2 = 1.5
    STOREY_GAP = 400.0
    LEVEL_SHARE = 0.25
    MAX_FACES = 250_000
    MAX_SET_PLANS = 6
    CEILING_VOID = 1000.0
    NOT_LEVEL = /\b(?:false ceiling|ceiling|soffit|bulkhead|(?:queen|king|double|single|twin|bunk|day|sofa)[ -]?bed|bed[ -]?(?:frame|base)|mattress|sofa|couch|settee|wardrobe|table|desk|chair|cabinet|counter|shelf|shelves|bench|ottoman|dresser|sideboard|bookcase|tv unit|bathtub|basin)s?\b/i
    POINTS = %w[north north-east east south-east south south-west west north-west].freeze

    def self.model = Sketchup.active_model

    # ------------------------------------------------------------------ what is drawn
    def self.context(args)
      raise 'Close the group or component being edited (click outside it), then draw again' if model.active_path

      t0 = Time.now
      sel = model.selection.to_a
      edges = sel.grep(Sketchup::Edge)
      solid = sel.select { |e| e.is_a?(Sketchup::Face) || e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance) }
      use_sel = args['scope'].to_s != 'model' && solid.any?
      geo = D.harvest(use_sel ? solid : model.entities, Geom::Transformation.new, nil)
      raise(use_sel ? 'The selection has no visible faces to draw' : 'The model has no visible faces to draw') if geo[:faces].empty?
      if geo[:faces].size > MAX_FACES
        raise "#{geo[:faces].size} faces is more than #{MAX_FACES} that can be drawn without freezing SketchUp: select the part to draw (a building, a storey) and draw again"
      end

      geo[:faces] = D.simplify(geo[:faces])

      pts = geo[:faces].flat_map(&:outer)
      bb = (0..2).map { |i| pts.map { |p| p[i] }.minmax }
      label = use_sel ? selection_label(solid) : (model.title.to_s.empty? ? 'Whole model' : model.title.to_s)
      levels = levels_of(geo)
      north = Float(args['north_angle'] || model.shadow_info['NorthAngle'] || 0, exception: false)
      raise 'north_angle must be a number of degrees' unless north

      { roots: (use_sel ? solid : model.entities.to_a), north: north, geo: geo, bb: bb, ground: ground_of(args, levels, bb[2][0]), levels: levels, scope: nil, edges: edges, t0: t0 }.tap do |c|
        c[:scope] = Scope.new(label, use_sel ? 'selection' : 'model', '', "Drawn from: #{use_sel ? 'the selection' : 'the whole model'} (#{geo[:faces].size} faces)")
        c[:dir] = D.out_dir(args, c[:scope])
        c[:base] = D.safe(label).then { |s| s.empty? ? 'model' : s }
      end
    end

    # ground: given; or a floor level at the model's origin height (a slab on grade at z 0) near the bottom of the drawing;
    # or the lowest level when it is at the bottom; else the bottom itself (a selected table: its top is no ground)
    def self.ground_of(args, levels, bottom)
      return args['ground_mm'].to_f if args['ground_mm']

      near = ->(z) { z - bottom <= 300 }
      (levels.find { |z| z.abs <= 300 && near.call(z) } || levels.find(&near) || bottom).to_f
    end

    def self.selection_label(solid)
      return "Selection (#{solid.size} items)" unless solid.size == 1

      e = solid[0]
      name = e.is_a?(Sketchup::Face) ? '' : e.name.to_s
      name = e.definition.name.to_s if name.empty? && e.is_a?(Sketchup::ComponentInstance)
      name.empty? ? 'Selection' : name
    end

    def self.area_xy(l) = l.each_with_index.sum { |p, i| (q = l[(i + 1) % l.size]) && ((p[0] * q[1]) - (q[0] * p[1])) }.abs / 2.0

    # floor levels: z of large horizontal faces (slabs, floors, terraces, flat roofs), joined within 50 mm. A face drawn on
    # the ground often has its back up, so either side counts (a soffit within 400 mm of its slab is dropped below).
    # Furniture, decor, lights and openings never make a level; a level has 1.5 m2 or more and a quarter of the largest
    # (a bed, a counter or the wall tops under a pitched roof are not storeys).
    def self.levels_of(geo)
      # the building's footprint: the plan box of its walls (vertical faces). A site plane, podium or terrain far larger than
      # the building counts only for the part inside that box, so it cannot hide the floors above it.
      # A compound wall round a site is no part of it: walls under 2400 mm high count only when nothing taller stands. Of the
      # tall walls only the cluster with the most wall area counts (a face-me tree, a lamp post or a neighbour stands apart).
      # shortcut: a boundary wall 2.4 m or taller with more wall area than the house still widens the box; a site tag would be exact
      walls = geo[:faces].select { |f| f.n[2].abs < 0.1 && !%i[furniture decor lighting].include?(f.cls) }
      tall = walls.select { |f| (zs = f.outer.map { |p| p[2] }).max - zs.min >= 2400 }
      walls = tall.empty? ? walls : tall
      clusters = wall_clusters(walls)
      box = ->(fs) { [0, 1].map { |i| fs.flat_map(&:outer).map { |p| p[i] }.minmax } }
      # a cluster that is one straight run (two facing walls with no ends drawn) has no plan area: then every cluster with a
      # quarter of its wall area or more counts too
      main = clusters.first
      main = clusters.take_while { |fs| wall_area(fs) >= wall_area(clusters.first) / 4 }.flatten if main && box.(main).any? { |lo, hi| hi - lo < 1000 }
      fx, fy = box.(main) if main
      bins = []
      geo[:faces].each do |f|
        next if f.n[2].abs < 0.995 || %i[furniture decor lighting opening].include?(f.cls)
        # a false ceiling or soffit, or furniture, named so (its own group, not the groups round that) is never a floor level:
        # in a model with no floor slab the top of a bed or a sofa would otherwise be the largest flat face
        next if f.cls == :ceiling || [(f.name if f.respond_to?(:name)), (f.near if f.respond_to?(:near))].join(' ') =~ NOT_LEVEL

        a = (area_xy(f.outer) - f.holes.sum { |h| area_xy(h) }) / 1.0e6
        if fx
          xs, ys = [0, 1].map { |i| f.outer.map { |p| p[i] }.minmax }
          inside = [[xs[1], fx[1]].min - [xs[0], fx[0]].max, 0].max * [[ys[1], fy[1]].min - [ys[0], fy[0]].max, 0].max / 1.0e6
          a = [a, inside].min
        end
        next if a < 0.2

        z = f.outer.sum { |p| p[2] } / f.outer.size
        b = bins.find { |x| (x[0] - z).abs <= 50 } || (bins << [z, 0.0, 0.0]).last
        b[1] += a
        b[2] += a if f.n[2].positive?
      end
      return [] if bins.empty?

      # a storey is 400 mm or more above the next: of two close surfaces seen from above the higher is the level (a plinth over
      # the site plane, a screed over a slab); one seen only from below (the soffit under a roof slab) comes last
      most = bins.map { |b| b[1] }.max
      kept = []
      big = [MIN_LEVEL_M2, most * LEVEL_SHARE].max
      ups = bins.select { |b| b[2].positive? && b[1] >= big }.map(&:first) # a sill or a step over a back-up slab is no floor
      bins.sort_by { |z, _, up| [up.positive? ? 0 : 1, -z] }.each do |z, a, up|
        next if a < big || kept.any? { |k| (k - z).abs < STOREY_GAP }
        # a surface seen only from below (a false ceiling, a soffit) with a floor up to 1 m above it is no level
        next if up.zero? && ups.any? { |u| u > z && u - z <= CEILING_VOID }

        kept << z
      end
      kept.sort.first(12)
    end

    def self.wall_area(fs) = fs.sum { |f| f.outer.each_cons(2).sum { |p, q| Math.hypot(q[0] - p[0], q[1] - p[1]) } / 2.0 * f.outer.map { |p| p[2] }.minmax.then { |lo, hi| hi - lo } }

    # vertical faces grouped where their plan boxes lie within 1 m of each other; the groups, most wall area first
    def self.wall_clusters(faces)
      return faces.empty? ? [] : [faces] if faces.size < 2

      boxes = faces.map { |f| [0, 1].map { |i| f.outer.map { |p| p[i] }.minmax } }
      near = ->(a, b) { [0, 1].all? { |i| a[i][0] - 1000 <= b[i][1] && b[i][0] - 1000 <= a[i][1] } }
      group = Array.new(faces.size) { |i| i }
      root = ->(i) { i = group[i] while group[i] != i; i }
      # 2 m grid cells: only faces sharing a cell (each box grown by 1 m) are compared, not every pair
      cells = Hash.new { |h, k| h[k] = [] }
      boxes.each_with_index do |(xs, ys), i|
        ((xs[0] - 1000).div(2000)..(xs[1] + 1000).div(2000)).each { |cx| ((ys[0] - 1000).div(2000)..(ys[1] + 1000).div(2000)).each { |cy| cells[[cx, cy]] << i } }
      end
      cells.each_value { |ix| ix.combination(2) { |i, j| group[root.(j)] = root.(i) if root.(i) != root.(j) && near.(boxes[i], boxes[j]) } }
      faces.each_index.group_by { |i| root.(i) }.values.map { |ix| ix.map { |i| faces[i] } }.sort_by { |fs| -wall_area(fs) }
    end

    def self.corners(bb) = bb[0].product(bb[1], bb[2])
    def self.span(bb, axis) = corners(bb).map { |c| D.dot(c, axis) }.minmax
    def self.centre(bb) = bb.map { |a, b| (a + b) / 2.0 }

    def self.rel(z, ground)
      d = z - ground
      d.abs < 1 ? '+0' : "#{d.negative? ? '-' : '+'}#{D.fmt(d.abs)}"
    end

    # a level tag in metres to 3 decimals, as Indian drawings write it: +3.000, -0.450, ±0.000
    def self.lvl(z, ground)
      d = (z - ground) / 1000.0
      d.abs < 0.0005 ? "±0.000" : format('%+.3f', d)
    end

    # true compass bearing (degrees clockwise from north) of a plan direction in the model, for the model's north angle
    def self.compass(v, north) = ((Math.atan2(v[0], v[1]) * 180 / Math::PI) + (Simulation::NORTH_SIGN * north)) % 360

    # a compass word: 'north' when the bearing is on a point of the compass, else the nearest point and the bearing
    def self.bearing_name(v, north = 0.0)
      d = compass(v, north)
      i = (d / 45).round % 8
      off = (((d - (i * 45)) + 180) % 360) - 180
      off.abs < 0.5 ? POINTS[i] : "#{POINTS[i]} (#{d.round % 360} degrees)"
    end

    # ------------------------------------------------------------------ views
    def self.elevation_view(side, bb)
      v = D::DIRS[LOOK_FROM[side]]
      d0, d1 = span(bb, v)
      { v: v, up: UP, right: D.unit(D.cross(v, UP)), d0: d0 - 10, d1: d1 + 10 }
    end

    # a cut line: a given pair of plan points, the longest selected edge, or look N/E/S/W at a distance (centre by default)
    def self.section_view(c, args)
      line = args['line_mm'] || longest_edge(c[:edges])
      if line
        ok = line.is_a?(Array) && line.size == 2 && line.all? { |q| q.is_a?(Array) && q.size >= 2 && q.first(2).all? { |x| x.is_a?(Numeric) } }
        raise 'line_mm must be two plan points in mm, like [[0, 0], [10000, 0]]' unless ok

        a, b = line.map { |p| [p[0].to_f, p[1].to_f, 0.0] }
        len = Math.hypot(b[0] - a[0], b[1] - a[1])
        raise 'The section line needs a length in plan (a vertical edge cannot be a section line)' if len < 10

        v = D.cross(UP, [(b[0] - a[0]) / len, (b[1] - a[1]) / len, 0.0]) # looks to the left of the line, walking from its first end
        v = v.map(&:-@) if args['flip']
        at = D.dot(a, v)
        where = "on the line (#{a[0].round}, #{a[1].round}) - (#{b[0].round}, #{b[1].round}) mm"
      else
        side = (args['look'] || 'N').to_s.upcase[0]
        raise 'look must be N, E, S or W (the direction the section looks)' unless D::DIRS[side]

        v = D::DIRS[side]
        ax = %w[N S].include?(side) ? 1 : 0
        pos = (args['at_mm'] || centre(c[:bb])[ax]).to_f
        at = pos * v[ax]
        where = "at #{ax == 1 ? 'y' : 'x'} = #{pos.round} mm"
      end
      lo, hi = span(c[:bb], v)
      # an elevation may be drawn from a line outside the model (it looks at it); a section must cut it
      raise "The #{args['kind'] == 'elevation' ? 'elevation' : 'section'} #{where} misses the drawing: it lies outside the model" unless at < hi && (args['kind'] == 'elevation' || at > lo)

      [{ v: v, up: UP, right: D.unit(D.cross(v, UP)), d0: at + D::NUDGE, d1: hi + 10 }, where, at]
    end

    def self.longest_edge(edges)
      e = edges.max_by { |x| Math.hypot(x.end.position.x - x.start.position.x, x.end.position.y - x.start.position.y) }
      e && [e.start.position, e.end.position].map { |p| [p.x * D::MM, p.y * D::MM] }
    end

    def self.plan_view(zc, z0)
      { v: [0.0, 0.0, -1.0], up: [0.0, 1.0, 0.0], right: [1.0, 0.0, 0.0], d0: -(zc + D::NUDGE), d1: -(z0 - 10), zmin: z0 - 10, zmax: zc + D::NUDGE }
    end

    # ------------------------------------------------------------------ drawings
    def self.vertical(c, view, title, sub, number, caps, urange = nil)
      u0, u1 = urange || span(c[:bb], view[:right])
      z0, z1 = c[:bb][2]
      levels = c[:levels]
      if urange # on a drawn line: as high as what lies beyond the line, within its width (not the whole model)
        zs = c[:geo][:faces].select do |g| # a face reaching into the strip beyond the line
          us = g.outer.map { |p| D.dot(p, view[:right]) }
          us.min <= u1 && us.max >= u0 && g.outer.any? { |p| D.dot(p, view[:v]) >= view[:d0] - 1 }
        end.flat_map { |g| g.outer.map { |p| p[2] } }
        z0, z1 = zs.minmax unless zs.empty?
        levels = levels.select { |z| z.between?(z0 - 1, z1 + 1) }
      end
      m = 100.0
      shapes = D.render(c[:geo], view, [u0 - m, z0 - m, u1 + m, z1 + m], caps: caps)
      build = lambda do |k|
        d = D::Drawing.new(title, sub, [u0 - m, z0 - m, u1 + m, z1 + m], k, shapes, number)
        d.line([u0 - (4 * k), c[:ground]], [u1 + (4 * k), c[:ground]], sw: 0.5, layer: 'A-GROUND')
        d.dim_h(u0, u1, z0 - m, z0 - m - (6 * k), D.fmt(u1 - u0))
        d.dim_v(z0, z1, u1 + m, u1 + m + (6 * k), D.fmt(z1 - z0))
        last = nil
        (levels + [z1]).uniq.sort.each do |z|
          next if last && z - last < 3.2 * k

          tag = (z - z1).abs < 1 ? 'TOP' : ((z - c[:ground]).abs < 1 ? 'GL' : 'FFL')
          D.level_mark(d, u0 - m - (1.5 * k), z, "#{lvl(z, c[:ground])} #{tag}", k)
          last = z
        end
        if caps # a section: earth under the ground line, notes on what is cut
          D.earth_band(d, u0 - (4 * k), u1 + (4 * k), c[:ground], [z0 - m, c[:ground] - (6 * k)].min) if c[:ground] > z0 - m
          D.material_notes(d, u1 + m + (14 * k), k, z0 - m)
        end
        vertical_detail(d, c, view, [u0, z0, u1, z1], k)
        d.add_title(z0 - m - (11.5 * k))
        lx = u1 + m + (caps ? 62 : 16) * k
        lb = (D.hatch_legend(d, lx, z1, k) if caps) || z1
        D.scale_bar(d, lx, [z0 - m - (12 * k), lb - (8 * k)].min, k)
        d
      end
      D.fit_scale(c[:scope], build, [420.0, 297.0])
    end

    # ------------------------------------------------------------------ detail: what the model's names and shapes say
    FINISH_ITEM = /panel|cladding|wall ?paper|veneer|mirror|fluted|louv|art ?work|painting|frame|shelf|shelves|niche|headboard|backdrop|feature wall|wainscot/i

    # the doors, windows, named furniture and room-named groups of what is drawn, each from the outermost instance that
    # says what it is (a handle or a sill is part of its door or window): { kind: 'door' | 'window' | 'ventilator' |
    # 'item' | 'room', name:, words:, box: [x0, y0, z0, x1, y1, z1] mm, and for an opening w: (width), h:, ax: (its
    # width direction in plan) measured in its own axes, so a rotated wall is no matter }
    def self.objects(c)
      c[:objects] ||= begin
        out = []
        walk = lambda do |ents, tr, depth|
          ents.each do |e|
            next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
            next unless e.visible? && e.layer.visible?

            t = tr * e.transformation
            comp = e.is_a?(Sketchup::ComponentInstance)
            words = [e.name, (e.definition.name if comp), (e.layer.name unless e.layer.name == 'Layer0'), e.get_attribute(DICT, 'category')].map(&:to_s).reject(&:empty?).join(' ')
            lb = e.definition.bounds
            cs = (0..7).map { |i| t * lb.corner(i) }
            box = (0..2).map { |i| cs.map { |p| p[i] * D::MM }.minmax }.transpose.flatten
            ty = e.get_attribute(DICT, 'type')
            kind = ModelDetail.opening_kind(words) || (ty == 'opening' ? (words =~ /window/i ? 'window' : 'door') : nil)
            if kind
              sx, sy, sz = [1, 2, 4].map { |i| cs[0].distance(cs[i]) * D::MM }
              dir = sx >= sy ? cs[1] - cs[0] : cs[2] - cs[0]
              len = Math.hypot(dir.x, dir.y)
              out << { kind: kind, words: words, box: box, w: [sx, sy].max, h: sz, ax: len.positive? ? [dir.x / len, dir.y / len] : [1.0, 0.0] }
              next
            end
            name = ModelDetail.clean_name(e.name.to_s.empty? && comp ? e.definition.name : e.name)
            plan = [box[3] - box[0], box[4] - box[1]].max
            if name && words =~ ModelDetail::ROOM_WORDS && plan > 1500
              out << { kind: 'room', name: name, words: words, box: box }
            elsif name && (ty == 'furniture' || ((words !~ ModelDetail::FABRIC || words =~ FINISH_ITEM) && plan < 6000 && box[5] - box[2] < 3600))
              out << { kind: 'item', name: name, words: words, box: box }
              next
            end
            walk.call(comp ? e.definition.entities : e.entities, t, depth + 1) if depth < 12
          end
        end
        walk.call(c[:roots], Geom::Transformation.new, 0)
        out
      end
    end

    # every door, window and ventilator drawn, its sill above the floor level under it, and its mark (D1, W1, V1: the
    # same kind and size share one through the whole model, so a plan and an elevation agree); and the schedule rows
    def self.openings(c)
      c[:openings] ||= begin
        ops = objects(c).select { |o| %w[door window ventilator].include?(o[:kind]) }.map do |o|
          base = c[:levels].select { |lv| lv <= o[:box][2] + 1 }.max || c[:ground]
          o.merge(sill: [o[:box][2] - base, 0].max)
        end
        mk, rows = ModelDetail.marks(ops)
        ops.each_with_index { |o, i| o[:mark] = mk[i] }
        [ops, rows]
      end
    end

    # the openings on the storey from `base` (their head above it, their sill below the next floor) and its schedule
    def self.storey_openings(c, base, zc)
      top = c[:levels].select { |z| z > zc }.min || (base + 4000)
      all, rows = openings(c)
      ops = all.select { |o| o[:box][5] > base + 300 && o[:box][2] < top - 100 }
      n = ops.map { |o| o[:mark] }.tally
      [ops, rows.select { |rw| n[rw[0]] }.map { |rw| rw[0..4] + [n[rw[0]]] }]
    end

    # the rooms a plan's walls enclose. What stops a room at a doorway: the walls cut again above door height (the wall
    # over a door), and a line across each door and window; furniture standing in a room is no wall
    def self.find_rooms(c, shapes, ops, base, zc, z0, win)
      items = objects(c).select { |o| o[:kind] == 'item' }.map { |o| o[:box] }
      caps = lambda do |shs|
        shs.select { |s| s[:cls] == :cap && s[:loops] }.map { |s| s[:loops][0] }.reject do |l|
          (lx0, lx1), (ly0, ly1) = [0, 1].map { |i| l.map { |p| p[i] }.minmax }
          items.any? { |b| lx0 >= b[0] - 50 && lx1 <= b[3] + 50 && ly0 >= b[1] - 50 && ly1 <= b[4] + 50 }
        end
      end
      loops = caps.call(shapes)
      zh = base + 2250
      loops += caps.call(D.render(c[:geo], plan_view(zh, z0), win, caps: true, plan: true)) if zh > zc + 200 && zh < c[:bb][2][1] - 50
      plugs = ops.map do |o|
        cx = (o[:box][0] + o[:box][3]) / 2.0
        cy = (o[:box][1] + o[:box][4]) / 2.0
        h = o[:w] / 2.0
        [[cx - (o[:ax][0] * h), cy - (o[:ax][1] * h)], [cx + (o[:ax][0] * h), cy + (o[:ax][1] * h)]]
      end
      return nil if loops.size < 3

      rs = ModelDetail.rooms(loops + plugs, win)
      named = objects(c).select { |o| o[:kind] == 'room' && o[:box][2] < zc && o[:box][5] > base }
      stuff = objects(c).select { |o| o[:kind] == 'item' && o[:box][2] < base + 1500 && o[:box][5] > base }
      ceil = c[:geo][:faces].select { |g| g.n[2] < -0.95 && g.outer[0][2] > base + 1800 && g.outer[0][2] < base + 6000 }
      at = ->(b) { rs.at((b[0] + b[3]) / 2.0, (b[1] + b[4]) / 2.0) }
      rs.list.each do |rm|
        rm[:name] = ModelDetail.room_name(named.select { |o| at.call(o[:box]) == rm[:id] }.map { |o| o[:name] }, stuff.select { |o| at.call(o[:box]) == rm[:id] }.map { |o| o[:words] })
        zs = ceil.select { |g| (q = g.outer).size >= 3 && rs.at(q.sum { |p| p[0] } / q.size, q.sum { |p| p[1] } / q.size) == rm[:id] }.map { |g| g.outer[0][2] }
        rm[:ch] = (zs.min - base).round if zs.any?
      end
      rs
    end

    # a tag in each room: its name, its area, its ceiling height (CH), where it fits
    def self.plan_rooms(d, c, rs, k)
      return unless rs

      rs.list.each_with_index do |rm, i|
        lines = [rm[:name] || "ROOM #{i + 1}", "#{format('%.1f', rm[:area_m2])} sq.m"]
        lines << "CH +#{rm[:ch]}" if rm[:ch]
        wide = lines.map { |t| d.tw(t, 2.4) }.max * k
        next if wide > (rm[:bbox][2] - rm[:bbox][0]) - 200 || 3 * 3.6 * k > (rm[:bbox][3] - rm[:bbox][1]) # no room for its tag at this scale

        x, y = rm[:at]
        lines.each_with_index { |t, j| d.text([x, y + ((0.8 - (j * 3.4)) * k)], t, size: j.zero? ? 2.4 : 1.9, bold: j.zero?, halo: true, layer: 'A-ANNO-ROOM') }
      end
    end

    # each door, window and ventilator marked (D1, W1, V1) beside its middle, keyed to the schedule
    def self.plan_openings(d, ops, k)
      ops.each do |o|
        cx = (o[:box][0] + o[:box][3]) / 2.0
        cy = (o[:box][1] + o[:box][4]) / 2.0
        nx = -o[:ax][1]
        ny = o[:ax][0]
        p = [cx + (nx * 5 * k), cy + (ny * 5 * k)] # off the wall, on one side
        d.circle(p, 2.3, sw: 0.18, fill: '#ffffff', layer: 'A-ANNO-OPEN') if o[:kind] == 'door'
        d.poly([[[p[0] - (2.6 * k), p[1] - (1.7 * k)], [p[0] + (2.6 * k), p[1] - (1.7 * k)], [p[0] + (2.6 * k), p[1] + (1.7 * k)], [p[0] - (2.6 * k), p[1] + (1.7 * k)]]],
               fill: '#ffffff', stroke: D::INK, sw: 0.18, layer: 'A-ANNO-OPEN') unless o[:kind] == 'door'
        d.text([p[0], p[1] - (0.7 * k)], o[:mark], size: 1.9, bold: true, layer: 'A-ANNO-OPEN')
      end
    end

    # the opening schedule (mark, kind, size, sill, number) and how the areas were measured, from (x, y) down; the y under it
    def self.opening_schedule(d, rows, rs, x, y, k)
      lines = []
      unless rows.empty?
        lines << ['OPENINGS', true]
        rows.each { |mk, kind, w, h, s, nos| lines << ["#{mk.ljust(4)} #{kind.upcase.ljust(10)} #{w} x #{h}  SILL #{s}  NOS #{nos}", false] }
      end
      lines << ['Room areas: inside the walls at the plan cut, approx. (+/- 0.1 sq.m); CH: lowest ceiling over the room', false] if rs && rs.list.any?
      lines.each_with_index { |(t, b), i| d.text([x, y - (i * 3.6 * k)], t, size: b ? 2.0 : 1.7, bold: b, anchor: 'start', layer: 'A-ANNO-SCHED') }
      y - (lines.size * 3.6 * k)
    end

    # what is seen from a view, on a section or an elevation: each door and window not hidden by something nearer, marked,
    # with its width, sill and height at an interior scale (1:50 or larger); named furniture and finishes labelled above
    def self.vertical_detail(d, c, view, win, k)
      u0, z0, u1, z1 = win
      near = lambda do |b| # the part of a box beyond the cut, its middle, and whether something nearer hides that middle
        ds = [[b[0], b[1]], [b[3], b[1]], [b[0], b[4]], [b[3], b[4]]].map { |x, y| D.dot([x, y, 0.0], view[:v]) }
        next nil if ds.max < view[:d0] - 1 || ds.min > view[:d1]

        us = [[b[0], b[1]], [b[3], b[1]], [b[0], b[4]], [b[3], b[4]]].map { |x, y| D.dot([x, y, 0.0], view[:right]) }
        u = (us.min + us.max) / 2.0
        z = (b[2] + b[5]) / 2.0
        next nil if u < u0 || u > u1 || z < z0 || z > z1

        [u, z, us.min, us.max, [ds.min, view[:d0]].max]
      end
      faces = c[:geo][:faces].map do |g|
        q = g.outer.map { |p| D.proj(p, view) }
        dep = g.outer.map { |p| D.dot(p, view[:v]) }
        [q, dep.min, dep.max, q.map(&:first).minmax, q.map(&:last).minmax]
      end
      hidden = lambda do |u, z, dmin|
        faces.any? do |q, fd0, _fd1, (qu0, qu1), (qz0, qz1)|
          fd0 >= view[:d0] - 1 && fd0 < dmin - 60 && u > qu0 && u < qu1 && z > qz0 && z < qz1 && D.inside_eo?([u, z], [q])
        end
      end
      big = k <= 50
      openings(c)[0].each do |o|
        next if (o[:ax][0] * view[:right][0]) + (o[:ax][1] * view[:right][1]) < 0.7 && (o[:ax][0] * view[:right][0]) + (o[:ax][1] * view[:right][1]) > -0.7 # seen edge-on

        u, z, ua, ub, dmin = near.call(o[:box]) || next
        next if hidden.call(u, z, dmin)

        base = o[:box][2] - o[:sill]
        d.text([u, z - (0.7 * k)], big ? "#{o[:mark]}  #{o[:w].round} x #{o[:h].round}" : o[:mark], size: 1.9, bold: true, halo: true, layer: 'A-ANNO-OPEN')
        next unless big

        d.dim_h(ua, ub, o[:box][5], o[:box][5] + (4.5 * k), D.fmt(ub - ua))
        d.dim_v(base, o[:box][2], ua, ua - (4.5 * k), D.fmt(o[:box][2] - base)) if o[:box][2] - base > 50
        d.dim_v(o[:box][2], o[:box][5], ua, ua - (4.5 * k), D.fmt(o[:box][5] - o[:box][2]))
      end
      return unless big

      its = objects(c).select { |o| o[:kind] == 'item' }.filter_map do |o|
        u, z, ua, ub, dmin = near.call(o[:box]) || next
        next if hidden.call(u, z, dmin) || ub - ua < 150

        t = "#{o[:name].upcase}  #{D.fmt(ub - ua)} x #{D.fmt(o[:box][5] - o[:box][2])} H"
        [t, u, o[:box][5], d.tw(t, 1.8) * k]
      end
      ModelDetail.label_rows(its, 2 * k, 4).each do |t, u, top, row|
        ly = z1 + (9 * k) + (row * 3.4 * k)
        d.line([u, top], [u, ly - (0.6 * k)], sw: 0.1, color: '#666666', layer: 'A-ANNO-LABEL')
        d.circle([u, top], 0.5, fill: D::INK, sw: 0.1, layer: 'A-ANNO-LABEL')
        d.text([u, ly], t, size: 1.8, layer: 'A-ANNO-LABEL')
      end
    end

    # the lines drawn with the Section / Elevation tool, kept in the model
    def self.marks(mdl)
      v = JSON.parse(mdl.get_attribute('ArchitectAI', LineTool::MARKS, '[]').to_s)
      v.is_a?(Array) ? v.select { |x| x.is_a?(Hash) && x['line'].is_a?(Array) && x['line'].size == 2 } : []
    rescue JSON::ParserError
      []
    end

    # a section mark (chain line, a bubble with the letter and an arrow at each end, the way it looks) or an elevation
    # mark (a solid line, a filled arrow) on a plan
    def self.plan_mark(d, mk, k)
      a, b = mk['line'].map { |p| [p[0].to_f, p[1].to_f] }
      len = Math.hypot(b[0] - a[0], b[1] - a[1])
      return if len < 1

      t = [(b[0] - a[0]) / len, (b[1] - a[1]) / len]
      v = [-t[1], t[0]] # the look: left of the line, as section_view
      v = v.map(&:-@) if mk['flip']
      sec = mk['kind'] != 'elevation'
      d.line(a, b, sw: 0.35, dash: sec ? '6 1.5 1 1.5' : nil, layer: 'A-ANNO-SECT')
      [[a, -1], [b, 1]].each do |p, sg|
        c = [p[0] + (sg * t[0] * 4.5 * k), p[1] + (sg * t[1] * 4.5 * k)]
        d.line(p, c, sw: 0.35, layer: 'A-ANNO-SECT')
        d.circle(c, 3.2, sw: 0.3, fill: '#ffffff', layer: 'A-ANNO-SECT')
        d.text([c[0], c[1] - (1.0 * k)], mk['letter'].to_s, size: 2.6, bold: true, layer: 'A-ANNO-SECT')
        tip = [c[0] + (v[0] * 6.5 * k), c[1] + (v[1] * 6.5 * k)]
        w = [c[0] + (v[0] * 3.2 * k) + (t[0] * 2.2 * k), c[1] + (v[1] * 3.2 * k) + (t[1] * 2.2 * k)]
        e = [c[0] + (v[0] * 3.2 * k) - (t[0] * 2.2 * k), c[1] + (v[1] * 3.2 * k) - (t[1] * 2.2 * k)]
        d.poly([[tip, w, e]], fill: '#000000', stroke: '#000000', sw: 0.1, layer: 'A-ANNO-SECT')
      end
    end

    def self.plan_note(c, zc)
      base = c[:levels].select { |z| z < zc }.max
      base ? "Cut #{D.fmt(zc - base)} above level #{rel(base, c[:ground])}, looking down" : "Cut #{D.fmt(zc - c[:ground])} above ground, looking down"
    end

    def self.plan(c, zc, number)
      z0 = c[:bb][2][0]
      # overall size of what the plan shows: the parts below the cut (a roof overhang above it is not in the plan)
      low = c[:geo][:faces].flat_map(&:outer).select { |p| p[2] <= zc } # a face crossing the cut has a corner below it
      low = c[:geo][:faces].flat_map(&:outer) if low.empty?
      (x0, x1), (y0, y1) = [0, 1].map { |i| low.map { |p| p[i] }.minmax }
      m = 100.0
      win = [x0 - m, y0 - m, x1 + m, y1 + m]
      shapes = D.render(c[:geo], plan_view(zc, z0), win, caps: true, plan: true)
      base = c[:levels].select { |z| z < zc - 1 }.max || c[:ground]
      ops, sched = storey_openings(c, base, zc)
      rooms = find_rooms(c, shapes, ops, base, zc, z0, win)
      build = lambda do |k|
        d = D::Drawing.new("PLAN AT #{lvl(zc, c[:ground])}", plan_note(c, zc), win, k, shapes, number)
        d.dim_h(x0, x1, y0 - m, y0 - m - (6 * k), D.fmt(x1 - x0))
        d.dim_v(y0, y1, x0 - m, x0 - m - (6 * k), D.fmt(y1 - y0))
        D.north_arrow(d, x1 + m + (8 * k), y1 - (9 * k), k, -Simulation::NORTH_SIGN * c[:north])
        d.add_title(y0 - m - (11.5 * k))
        # only the marks on or near what this plan shows (a mark across another building stays off it)
        marks(model).each { |mk| plan_mark(d, mk, k) if mk['line'].transpose.then { |xs, ys| xs.max > x0 - 2000 && xs.min < x1 + 2000 && ys.max > y0 - 2000 && ys.min < y1 + 2000 } }
        plan_rooms(d, c, rooms, k)
        plan_openings(d, ops, k)
        lb = D.hatch_legend(d, x1 + m + (4 * k), y1 - (22 * k), k) || (y1 - (22 * k))
        lb = opening_schedule(d, sched, rooms, x1 + m + (4 * k), lb - (4 * k), k)
        D.scale_bar(d, x1 + m + (4 * k), [y0 - m - (12 * k), lb - (8 * k)].min, k) # under the legend, never through it
        d
      end
      D.fit_scale(c[:scope], build, [420.0, 297.0])
    end

    # ------------------------------------------------------------------ scenes (camera views in SketchUp, with a live section plane)
    def self.scene(c, name, view, png, plane: nil)
      cx, cy, cz = centre(c[:bb])
      u0, u1 = span(c[:bb], view[:right])
      w0, w1 = span(c[:bb], view[:up])
      diag = Math.sqrt(c[:bb].sum { |a, b| (b - a)**2 })
      v = view[:v]
      if plane
        p = [cx, cy, cz].zip(v).map { |q, vv| q + (vv * (plane - D.dot([cx, cy, cz], v))) }
        eye = p.zip(v).map { |q, vv| q - (vv * 1500) }
      else
        p = nil
        eye = [cx, cy, cz].zip(v).map { |q, vv| q - (vv * (diag + 3000)) }
      end
      target = (p || [cx, cy, cz]).zip(v).map { |q, vv| q + (vv * 1500) }
      { name: name, plane_pt: p, plane_n: v, eye: eye, target: target, up: view[:up], width_mm: u1 - u0 + 1000, height_mm: w1 - w0 + 1000, png: png }
    end

    # ------------------------------------------------------------------ jobs: each returns [file entry, scene spec]
    def self.job_elevation(c, side, args, i)
      view = elevation_view(side, c[:bb])
      faces = bearing_name(D::DIRS[side], c[:north]) # the side named by the true compass, for the model's north angle
      k, d = vertical(c, view, "#{faces.upcase} ELEVATION", "Seen from the #{faces}, looking #{bearing_name(view[:v], c[:north])}", D.sheet_number('A-2', i + 1), false)
      word = faces.sub(/ \(.*/, '')
      name = "#{c[:base]}_elevation_#{word}"
      [{ 'kind' => 'elevation', 'side' => side, 'faces' => faces, 'name' => d.title, 'scale' => "1:#{k}", 'files' => D.write_drawing(c[:scope], d, c[:dir], name, d.number, args), 'shapes' => d.shapes.size },
       scene(c, "AI Model - #{word.capitalize} elevation", view, File.join(c[:dir], "#{name}.png"))]
    end

    def self.job_section(c, args, letter, i)
      view, where, at = section_view(c, args)
      elev = args['kind'].to_s == 'elevation'
      # on a drawn line the drawing is only as wide as the line (a wall of a room, a run of joinery)
      ur = (line = args['line_mm']) && args['limit'] != false ? line.map { |p| D.dot([p[0].to_f, p[1].to_f, 0.0], view[:right]) }.minmax : nil
      raise 'The line is too short to draw along' if ur && ur[1] - ur[0] < 100

      title = elev ? "ELEVATION #{letter}" : "SECTION #{letter}-#{letter}"
      sub = "Looking #{bearing_name(view[:v], c[:north])}, #{elev ? 'from' : 'cut'} #{where}"
      k, d = vertical(c, view, title, sub, D.sheet_number(elev ? 'A-2' : 'A-3', i + 1 + (elev ? 10 : 0)), !elev, ur)
      name = "#{c[:base]}_#{elev ? 'elevation' : 'section'}_#{D.safe(letter).downcase}"
      [{ 'kind' => elev ? 'elevation' : 'section', 'letter' => letter, 'cut' => where, 'look' => bearing_name(view[:v], c[:north]), 'name' => d.title, 'scale' => "1:#{k}",
         'files' => D.write_drawing(c[:scope], d, c[:dir], name, d.number, args), 'shapes' => d.shapes.size },
       scene(c, "AI Model - #{elev ? "Elevation #{letter}" : "Section #{letter}-#{letter}"}", view, File.join(c[:dir], "#{name}.png"), plane: at)]
    end

    def self.job_plan(c, zc, i)
      z0, z1 = c[:bb][2]
      raise "The plan cut at #{D.fmt(zc)} lies outside the model (#{D.fmt(z0)} to #{D.fmt(z1)}; #{D.unit_note.downcase})" unless zc > z0 && zc < z1

      k, d = plan(c, zc, D.sheet_number('A-1', i + 1))
      name = "#{c[:base]}_plan_#{D.safe(rel(zc, c[:ground])).sub(/\A\+?/, '')}"
      cx, cy, = centre(c[:bb])
      spec = { name: "AI Model - Plan at #{rel(zc, c[:ground])}", plane_pt: [cx, cy, zc], plane_n: [0, 0, -1],
               eye: [cx, cy, z1 + 5000], target: [cx, cy, z0], up: [0, 1, 0],
               width_mm: c[:bb][0][1] - c[:bb][0][0] + 1000, height_mm: c[:bb][1][1] - c[:bb][1][0] + 1000, png: File.join(c[:dir], "#{name}.png") }
      [{ 'kind' => 'plan', 'cut_mm' => zc.round, 'name' => d.title, 'scale' => "1:#{k}", 'files' => D.write_drawing(c[:scope], d, c[:dir], name, d.number, args_of(c)), 'shapes' => d.shapes.size }, spec]
    end

    def self.args_of(c) = c[:args] || {}

    # the levels a plan is cut above: a model with no floor slab (walls standing on nothing, a false ceiling the only large
    # flat face) is planned from the ground too
    def self.floor_levels(c)
      top = c[:bb][2][1]
      lv = c[:levels].dup
      lv.unshift(c[:ground]) if (lv.empty? || lv.first + PLAN_CUT >= top) && lv.none? { |z| (z - c[:ground]).abs < 1 }
      # a level whose plan cut would pass the next level up (a site plane 450 under the plinth) is the same storey: planned once
      lv = lv.each_with_index.reject { |z, i| lv[i + 1] && lv[i + 1] - z < PLAN_CUT }.map(&:first)
      # a cut over the top of the model (a roof level) draws nothing; kept only when it is all there is (a low selection)
      inside = lv.select { |z| z + PLAN_CUT < top }
      inside.empty? ? lv.first(1) : inside
    end

    def self.plan_cuts(c, args)
      return Array(args['cut_mm']).map(&:to_f) if args['cut_mm']

      lv = floor_levels(c)
      if args['level']
        v = args['level']
        i = v.is_a?(Float) ? (v.round if v == v.round) : Integer(v, exception: false) # 1.5 is no level
        raise "level must be 0 to #{lv.size - 1}: the model has #{lv.size} level(s) at #{lv.map { |z| rel(z, c[:ground]) }.join(', ')}" unless i&.between?(0, lv.size - 1)

        return [lv[i] + PLAN_CUT]
      end
      [lv.first + PLAN_CUT]
    end

    # ------------------------------------------------------------------ the actions
    def self.finish(c, jobs, args, what, &done)
      out = jobs.map(&:first)
      scenes = args['scenes'] == false ? [] : D.make_scenes(jobs.map(&:last), png: args['png'] != false, keep_view: true, op_name: 'Model drawings')
      out.each_with_index { |o, i| o['scene'] = scenes[i] }
      secs = (Time.now - c[:t0]).round(1)
      done.call(true, "#{out.size} #{what} of #{c[:scope].label} in #{secs} s: #{out.map { |o| File.basename(o['files']['svg']) }.join(', ')} (folder #{c[:dir]})#{c[:note] ? ". #{c[:note]}" : ''}",
                'drawings' => out, 'scenes' => scenes, 'dir' => c[:dir], 'seconds' => secs, 'faces' => c[:geo][:faces].size,
                'bounds_mm' => c[:bb].map { |a| a.map(&:round) }, 'levels' => c[:levels].map { |z| rel(z, c[:ground]) }, 'plan_levels' => floor_levels(c).map { |z| rel(z, c[:ground]) }, 'scope' => c[:scope].label,
                'ground_mm' => c[:ground].round, 'north_angle' => c[:north], 'note' => c[:note])
    end

    def self.sides_of(args)
      s = Array(args['sides'] || D::SIDES).map { |x| x.to_s.upcase[0] }.uniq.select { |x| D::DIRS[x] }
      raise 'sides must be some of N, E, S, W' if s.empty?

      s
    end

    def self.elevations(args, &done)
      c = context(args).merge(args: args)
      jobs = sides_of(args).each_with_index.map { |s, i| job_elevation(c, s, args, D::SIDES.index(s)) }
      finish(c, jobs, args, 'elevation(s)', &done)
    end

    def self.section(args, &done)
      c = context(args).merge(args: args)
      letter = (args['name'] || 'A').to_s.strip[0, 3].upcase
      letter = 'A' if letter.empty?
      finish(c, [job_section(c, args, letter, 0)], args, args['kind'].to_s == 'elevation' ? 'elevation' : 'section', &done)
    end

    def self.plans(args, &done)
      c = context(args).merge(args: args)
      jobs = plan_cuts(c, args).each_with_index.map { |z, i| job_plan(c, z, i) }
      finish(c, jobs, args, 'plan(s)', &done)
    end

    # the whole set from one reading of the model: 4 elevations, 2 sections through the middle (A looking north, B looking
    # east), and a plan 1200 mm above every floor level
    def self.set(args, &done)
      c = context(args).merge(args: args)
      plain = args.reject { |key, _| %w[line_mm at_mm look flip].include?(key) }
      jobs = D::SIDES.each_with_index.map { |s, i| job_elevation(c, s, args, i) }
      jobs << job_section(c.merge(edges: []), plain.merge('look' => 'N'), 'A', 0)
      jobs << job_section(c.merge(edges: []), plain.merge('look' => 'E'), 'B', 1)
      z0, z1 = c[:bb][2]
      cuts = floor_levels(c).map { |z| z + PLAN_CUT }.select { |z| z > z0 && z < z1 }
      cuts.first(MAX_SET_PLANS).each_with_index { |z, i| jobs << job_plan(c, z, i) }
      c[:note] = "#{cuts.size - MAX_SET_PLANS} upper level(s) not planned: draw them with Plan (level)" if cuts.size > MAX_SET_PLANS
      finish(c, jobs, args, 'drawings', &done)
    end
  end

  module ModelDrawings
    # forget the section and elevation marks drawn with the line tool (the drawings already made stay)
    def self.clear_marks(mdl = Sketchup.active_model)
      mdl.start_operation('Clear section marks', true)
      [LineTool::LETTERS, LineTool::MARKS].each { |key| mdl.delete_attribute('ArchitectAI', key) }
      mdl.commit_operation
    end

    # A SketchUp tool: click the start and the end of a line on the plan, move to the side to look at (the arrow shows
    # the direction), click again; a section (cut and hatched) or an elevation (seen from the line, nothing cut) of
    # everything beyond, as wide as the line, is drawn from the whole model. Esc starts again.
    class LineTool
      LETTERS = 'line_drawing_letter'.freeze
      MARKS = 'line_drawing_marks'.freeze

      def initialize(kind)
        @kind = kind
        @ip = Sketchup::InputPoint.new
        @ip0 = Sketchup::InputPoint.new # the first point: the second infers from it (on axis, parallel)
        @pts = []
        @side = 1
      end

      def activate = reset
      def deactivate(view) = view.invalidate
      def onCancel(_reason, view) = reset(view)
      def resume(view) = view.invalidate

      def reset(view = Sketchup.active_model.active_view)
        @pts = []
        @side = 1
        @cursor = nil
        status
        view.invalidate
      end

      def status
        Sketchup.status_text = ["#{@kind.capitalize} line: click its start", "#{@kind.capitalize} line: click its end",
                                "#{@kind.capitalize}: move to the side to look at, then click (Esc starts again)"][@pts.size]
      end

      def plane_point(view, x, y)
        ray = view.pickray(x, y)
        Geom.intersect_line_plane(ray, [@pts[0], Geom::Vector3d.new(0, 0, 1)])
      end

      def onMouseMove(_flags, x, y, view)
        if @pts.size == 2
          q = plane_point(view, x, y)
          if q
            a, b = @pts
            cr = ((b.x - a.x) * (q.y - a.y)) - ((b.y - a.y) * (q.x - a.x))
            @side = cr >= 0 ? 1 : -1
          end
        else
          pick(view, x, y)
          @cursor = @ip.position
          view.tooltip = @ip.tooltip
        end
        view.invalidate
      end

      def pick(view, x, y) = @pts.empty? ? @ip.pick(view, x, y) : @ip.pick(view, x, y, @ip0)

      def onLButtonDown(_flags, x, y, view)
        if @pts.size < 2
          pick(view, x, y)
          p = @ip.position
          p = Geom::Point3d.new(p.x, p.y, @pts[0].z) if @pts[0] # the line is level, at the height of its start
          return if @pts[0] && @pts[0].distance(p) < 1.mm

          @ip0.copy!(@ip) if @pts.empty?
          @pts << p
          status
          view.invalidate
          return
        end
        run(view)
      end

      def run(view)
        a, b = @pts.map { |p| [p.x * D::MM, p.y * D::MM] }
        flip = @side.negative?
        kind = @kind
        mdl = Sketchup.active_model
        n = mdl.get_attribute('ArchitectAI', LETTERS, 0).to_i
        letter = ('A'.ord + (n % 26)).chr + (n >= 26 ? (n / 26).to_s : '')
        reset(view)
        mdl.select_tool(nil)
        # the left of the line (walking from its start) is the default look; the other side flips it. The letter is used
        # and the mark kept on the plan only once the drawing is made
        ArchitectAI.run_quick('model_section', 'line_mm' => [a, b], 'flip' => flip, 'kind' => kind, 'name' => letter, 'scope' => 'model') do |ok|
          next unless ok

          mdl.start_operation('Section mark', true)
          mdl.set_attribute('ArchitectAI', LETTERS, n + 1)
          marks = ModelDrawings.marks(mdl).reject { |x| x['letter'] == letter } << { 'letter' => letter, 'kind' => kind, 'line' => [a, b], 'flip' => flip }
          mdl.set_attribute('ArchitectAI', MARKS, JSON.generate(marks.last(60)))
          mdl.commit_operation
        end
      end

      def draw(view)
        @ip.draw(view) if @pts.size < 2 && @ip.valid?
        pts = @pts.dup
        pts << Geom::Point3d.new(@cursor.x, @cursor.y, pts[0].z) if pts.size == 1 && @cursor
        return if pts.size < 2

        view.drawing_color = @kind == 'section' ? 'Red' : 'Blue'
        view.line_width = 3
        view.line_stipple = @kind == 'section' ? '-.-' : ''
        view.draw(GL_LINES, pts[0], pts[1])
        view.line_stipple = ''
        arrows.each do |e, tip, base, dir, size|
          view.draw(GL_LINES, e, tip)
          view.draw(GL_POLYGON, [tip, base.offset(dir, size * 0.45), base.offset(dir, -size * 0.45)])
        end
      end

      # the arrow at each end of a finished line, pointing the way the drawing looks: [end, tip, base, along, size]
      def arrows
        return [] unless @pts.size == 2

        a, b = @pts
        dir = Geom::Vector3d.new(b.x - a.x, b.y - a.y, 0)
        dir.normalize!
        nrm = Geom::Vector3d.new(-dir.y * @side, dir.x * @side, 0) # the look direction
        size = [a.distance(b) * 0.12, 300.mm].max
        [a, b].map { |e| [e, e.offset(nrm, size * 1.6), e.offset(nrm, size * 0.6), dir, size] }
      end

      def getExtents
        bb = Geom::BoundingBox.new
        @pts.each { |p| bb.add(p) }
        bb.add(@cursor) if @cursor
        arrows.each { |_, tip| bb.add(tip) }
        bb
      end
    end
  end

  module Actions
    def self.model_elevations(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { ModelDrawings.elevations(args, &done) } }
    def self.model_section(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { ModelDrawings.section(args, &done) } }
    def self.model_plan(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { ModelDrawings.plans(args, &done) } }
    def self.model_drawing_set(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { ModelDrawings.set(args, &done) } }
  end
end
