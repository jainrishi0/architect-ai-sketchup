require 'json'
require 'csv'
require 'fileutils'
require 'tmpdir'

module ArchitectAI
  # Drawing intelligence: the section, the four interior elevations, the floor plan and the reflected ceiling plan of ONE
  # room, drawn from the real 3D model, plus the room's finish, door / window and furniture schedules and a sheet.
  #
  # How a drawing is made: the geometry of the room (walls, slabs, finishes, furniture, doors, windows) is read from the
  # model, clipped by the cut plane of the view, projected on parallel (orthographic) axes, hidden surfaces removed by depth
  # order, and the cut faces filled as poche. The same cut plane and camera are also made as SketchUp section-plane scenes
  # (parallel projection), so the drawing and the scene always show the same thing. Dimensions and labels are computed
  # from the model (room outline, schedule rows of the house, furniture bounds), never typed.
  # Output: SVG (vector), DXF (outlines, layers), a PNG of every scene, a PDF / PNG of the sheet (headless Chrome or Edge).
  module DrawingsAI
    MM = 25.4
    SIDES = %w[N E S W].freeze
    SIDE_NAMES = { 'N' => 'North', 'E' => 'East', 'S' => 'South', 'W' => 'West' }.freeze
    DIRS = { 'N' => [0.0, 1.0, 0.0], 'E' => [1.0, 0.0, 0.0], 'S' => [0.0, -1.0, 0.0], 'W' => [-1.0, 0.0, 0.0] }.freeze
    PLAN_CUT_MM = 1200.0
    NUDGE = 0.37 # a cut never lies exactly on a face of the model
    WALL_EXT_MM = 230.0
    WALL_INT_MM = 150.0
    SCALES = [10, 15, 20, 25, 30, 40, 50, 60, 75, 100, 150, 200].freeze
    INK = '#161616'.freeze
    BROWSERS = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
                'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe'].freeze
    CAP = { wall: ['#2b2b2b', nil], structure: ['#cfcfcf', 'hatch-concrete'], furniture: ['#b8b8b8', nil], wallfin: ['#6e6e6e', nil],
            opening: ['#8f8f8f', nil], floorfin: ['#9a9186', nil], ceiling: ['#8a8a8a', nil], decor: ['#a8a8a8', nil], trim: ['#8a8a8a', nil],
            lighting: ['#777777', nil], other: ['#9a9a9a', nil] }.freeze
    TINT = { wall: [236, 234, 230], structure: [226, 226, 226], furniture: [214, 205, 192], wallfin: [240, 238, 234], opening: [205, 196, 184],
             floorfin: [222, 212, 196], ceiling: [248, 248, 246], decor: [225, 218, 208], trim: [235, 232, 226], lighting: [252, 250, 240],
             other: [232, 232, 232] }.freeze
    LAYERS = { wall: 'A-WALL', structure: 'A-STRUCT', furniture: 'A-FURN', wallfin: 'A-FINISH', opening: 'A-OPENING', floorfin: 'A-FLOOR',
               ceiling: 'A-CEILING', decor: 'A-DECOR', trim: 'A-TRIM', lighting: 'A-LIGHT', other: 'A-OTHER' }.freeze

    def self.model = Sketchup.active_model

    # results that stay the same inside one action (the reads of a room are not repeated for every scale tried)
    def self.memo(key)
      @memo ||= {}
      @memo.key?(key) ? @memo[key] : (@memo[key] = yield)
    end

    def self.fresh! = @memo = {}

    # ------------------------------------------------------------------ small vector maths (arrays of floats, mm)
    def self.dot(a, b) = (a[0] * b[0]) + (a[1] * b[1]) + (a[2] * b[2])
    def self.cross(a, b) = [(a[1] * b[2]) - (a[2] * b[1]), (a[2] * b[0]) - (a[0] * b[2]), (a[0] * b[1]) - (a[1] * b[0])]

    def self.unit(a)
      l = Math.sqrt(dot(a, a))
      l < 1e-12 ? a : a.map { |x| x / l }
    end

    def self.lerp3(a, b, t) = [a[0] + ((b[0] - a[0]) * t), a[1] + ((b[1] - a[1]) * t), a[2] + ((b[2] - a[2]) * t)]
    def self.pt(p, tr) = (q = p.transform(tr)) && [q.x * MM, q.y * MM, q.z * MM]
    def self.det3(t) = (m = t.to_a) && dot([m[0], m[1], m[2]], cross([m[4], m[5], m[6]], [m[8], m[9], m[10]]))

    # area (mm2) of a flat loop of 3D points (Newell)
    def self.loop_area(l)
      s = [0.0, 0.0, 0.0]
      l.each_with_index do |a, i|
        b = l[(i + 1) % l.size]
        c = cross(a, b)
        s = [s[0] + c[0], s[1] + c[1], s[2] + c[2]]
      end
      0.5 * Math.sqrt(dot(s, s))
    end

    def self.poly_area2(l) = 0.5 * l.each_with_index.sum { |a, i| (b = l[(i + 1) % l.size]) && ((a[0] * b[1]) - (b[0] * a[1])) }

    def self.in_poly?(x, y, poly)
      inside = false
      j = poly.size - 1
      poly.each_with_index do |a, i|
        b = poly[j]
        inside = !inside if (a[1] > y) != (b[1] > y) && x < ((b[0] - a[0]) * (y - a[1]) / (b[1] - a[1])) + a[0]
        j = i
      end
      inside
    end

    # ------------------------------------------------------------------ rooms
    # One room of the house: where it is, how big, which group holds its parts.
    Room = Struct.new(:id, :name, :type, :storey, :outline, :zone, :zone_tr, :z0, :z1, :area_m2, :bbox, :walls, keyword_init: true) do
      def label = name.to_s.empty? ? id : name
      def x0 = bbox[0]
      def y0 = bbox[1]
      def x1 = bbox[2]
      def y1 = bbox[3]
      def cx = (x0 + x1) / 2.0
      def cy = (y0 + y1) / 2.0
      def height = z1 - z0
    end

    def self.rooms
      house = House.find or return []
      data = House.read(house, 'rooms', [])
      levels = House.read(house, 'storeys', [])
      zones = {}
      House.storey_groups(house).each do |s|
        st = house.transformation * s.transformation
        sh = s.entities.grep(Sketchup::Group).find { |z| z.get_attribute(DICT, 'type') == 'zone' && z.get_attribute(DICT, 'zone') == 'shell' }
        wl = sh && sh.entities.grep(Sketchup::Group).find { |g| g.name.to_s.start_with?('Walls') }
        wb = wl && bounds_mm(wl.bounds, st * sh.transformation)
        s.entities.grep(Sketchup::Group).each do |z|
          zones[z.get_attribute(DICT, 'room_id')] = [z, st * z.transformation, wb] if z.get_attribute(DICT, 'type') == 'zone' && z.get_attribute(DICT, 'zone') == 'room'
        end
      end
      data.filter_map do |r|
        zone, ztr, wb = zones[r['id']]
        o = Array(r['outline'])
        next if o.size < 3

        lv = levels.find { |l| l['name'] == r['storey'] }
        zb = zone ? bounds_mm(zone.bounds, house.transformation) : nil
        z0 = lv && lv['z'] ? lv['z'].to_f : (zb ? zb[2] : 0.0)
        z1 = lv && lv['top'] ? lv['top'].to_f : (zb ? zb[5] : z0 + 3000.0)
        xs = o.map(&:first)
        ys = o.map(&:last)
        Room.new(id: r['id'], name: zone ? zone.name : r['name'], type: r['type'], storey: r['storey'], outline: o, zone: zone, zone_tr: ztr,
                 z0: z0, z1: z1, area_m2: r['area_m2'], bbox: [xs.min, ys.min, xs.max, ys.max], walls: wb)
      end
    end

    # world bounding box [x0,y0,z0,x1,y1,z1] in mm of a SketchUp bounding box given in the space of tr
    def self.bounds_mm(b, tr)
      pts = (0..7).map { |i| pt(b.corner(i), tr) }
      [pts.map { |p| p[0] }.min, pts.map { |p| p[1] }.min, pts.map { |p| p[2] }.min, pts.map { |p| p[0] }.max, pts.map { |p| p[1] }.max, pts.map { |p| p[2] }.max]
    end

    # The room the owner means: args room / room_id (id or name), point_mm [x, y, z?] (a click), else the selection
    # (a room group, or any object / face inside a room).
    def self.find_room(args)
      all = rooms
      raise 'Build a house first (AI Plan or House > Build): there are no rooms to draw' if all.empty?

      key = (args['room_id'] || args['room']).to_s.strip
      unless key.empty?
        hit = all.find { |r| r.id.to_s.casecmp?(key) } || all.select { |r| r.label.to_s.casecmp?(key) }.first || all.select { |r| r.label.to_s.downcase.include?(key.downcase) }.first
        raise "No room called #{key.inspect}. Rooms: #{all.map { |r| "#{r.label} (#{r.id})" }.join(', ')}" unless hit

        return hit
      end
      p = args['point_mm']
      p ||= selection_point
      raise 'Select a room (or an object inside it), or pass room, room_id or point_mm' unless p

      room_at(all, p) or raise "No room at x #{p[0].round} mm, y #{p[1].round} mm: select a space inside a room"
    end

    def self.room_at(all, p)
      cands = all.select { |r| in_poly?(p[0].to_f, p[1].to_f, r.outline) }
      cands = cands.select { |r| p[2].nil? || (p[2].to_f >= r.z0 - 300 && p[2].to_f <= r.z1 + 300) } unless cands.size < 2
      cands.min_by { |r| (r.z0 - p[2].to_f).abs }
    end

    # centre of the selection in world mm: a room group first, else the middle of whatever is selected
    def self.selection_point
      sel = model.selection.to_a
      return nil if sel.empty?

      sel.each do |e|
        next unless e.respond_to?(:get_attribute) && e.get_attribute(DICT, 'type') == 'zone' && e.get_attribute(DICT, 'room_id')

        r = rooms.find { |q| q.id == e.get_attribute(DICT, 'room_id') }
        return [r.cx, r.cy, (r.z0 + r.z1) / 2] if r
      end
      tr = model.edit_transform
      bb = Geom::BoundingBox.new
      sel.each { |e| bb.add(e.bounds) if e.respond_to?(:bounds) }
      return nil if bb.empty?

      c = pt(bb.center, tr)
      c
    end

    def self.room_summary(r)
      { 'id' => r.id, 'name' => r.label, 'type' => r.type, 'storey' => r.storey, 'area_m2' => r.area_m2,
        'width_mm' => (r.x1 - r.x0).round, 'depth_mm' => (r.y1 - r.y0).round, 'height_mm' => r.height.round }
    end

    def self.list_rooms(_args, &done)
      fresh!
      all = rooms
      return done.call(false, 'Build a house first: there are no rooms yet') if all.empty?

      done.call(true, "#{all.size} rooms: #{all.map(&:label).join(', ')}", 'rooms' => all.map { |r| room_summary(r) })
    end

    # ------------------------------------------------------------------ openings (doors, windows) of a room from the house schedule
    def self.wall_mm(room, side)
      b = room.walls
      return WALL_INT_MM unless b

      edge = { 'N' => [room.y1, b[4]], 'S' => [room.y0, b[1]], 'E' => [room.x1, b[3]], 'W' => [room.x0, b[0]] }[side]
      (edge[0] - edge[1]).abs < 420 ? WALL_EXT_MM : WALL_INT_MM
    end

    # the schedule rows (ref, kind, width ...) standing in a wall of this room, with the wall side and the position across it
    def self.openings_of(room) = memo([:ops, room.id]) { openings_calc(room) }

    def self.openings_calc(room)
      house = House.find
      return [] unless house

      House.read(house, 'schedule', []).filter_map do |o|
        next unless o['storey'] == room.storey && o['centre']

        cx, cy = o['centre'].map(&:to_f)
        tol = (o['wall_mm'] || 150).to_f / 2 + 45
        side = if cx.between?(room.x0 - 60, room.x1 + 60) && (cy - room.y1).abs <= tol then 'N'
               elsif cx.between?(room.x0 - 60, room.x1 + 60) && (cy - room.y0).abs <= tol then 'S'
               elsif cy.between?(room.y0 - 60, room.y1 + 60) && (cx - room.x1).abs <= tol then 'E'
               elsif cy.between?(room.y0 - 60, room.y1 + 60) && (cx - room.x0).abs <= tol then 'W'
               end
        next unless side

        o.merge('side' => side, 'cx' => cx, 'cy' => cy)
      end
    end

    # ------------------------------------------------------------------ reading the model's geometry
    Face3 = Struct.new(:outer, :holes, :n, :rgb, :alpha, :cls, :owner, :cull, :name, :mat, :cat)

    def self.classify(e, ty)
      cat = e.get_attribute(DICT, 'category').to_s
      return :furniture if ty == 'furniture'
      return :opening if ty == 'opening'

      layer = e.layer.name
      if layer == 'AI Walls' || cat =~ /\AWall/ then :wall
      elsif cat =~ /\A(Slab|Beam|Lintel|Roof)/i || layer =~ /Structure/ then :structure
      elsif cat =~ /wall lining|\AFinish/i then :wallfin
      elsif cat =~ /\AFloor finish/i then :floorfin
      elsif cat =~ /\ACeiling/i then :ceiling
      elsif cat =~ /\ALighting/i then :lighting
      elsif cat =~ /Skirting|Cornice/i then :trim
      elsif cat =~ /\A(Styling|Decor)/i then :decor
      else :other
      end
    end

    def self.hit?(bb, tr, region)
      return false if bb.empty?

      b = bounds_mm(bb, tr)
      b[0] <= region[3] && b[3] >= region[0] && b[1] <= region[4] && b[4] >= region[1] && b[2] <= region[5] && b[5] >= region[2]
    end

    # Walk the model from `ents` (placed by `root_tr`) and collect every visible face and, for plan views, the swing symbols.
    # region [x0,y0,z0,x1,y1,z1] in mm limits the search; nil takes everything.
    def self.harvest(ents, root_tr, region)
      out = { faces: [], symbols: [] }
      counter = 0
      walk = nil
      walk = lambda do |list, tr, ctx|
        list.each do |e|
          case e
          when Sketchup::Face
            next if e.hidden?

            outer = e.outer_loop.vertices.map { |v| pt(v.position, tr) }
            if region
              xs = outer.map { |p| p[0] }
              ys = outer.map { |p| p[1] }
              zs = outer.map { |p| p[2] }
              next unless xs.min <= region[3] && xs.max >= region[0] && ys.min <= region[4] && ys.max >= region[1] && zs.min <= region[5] && zs.max >= region[2]
            end
            next if ctx[:sym]

            n = unit(e.normal.transform(tr).to_a.map(&:to_f))
            n = n.map(&:-@) if ctx[:flip]
            holes = e.loops.reject(&:outer?).map { |l| l.vertices.map { |v| pt(v.position, tr) } }
            m = e.material || ctx[:mat]
            rgb = m ? [m.color.red, m.color.green, m.color.blue] : nil
            out[:faces] << Face3.new(outer, holes, n, rgb, m ? m.alpha : 1.0, ctx[:cls] || :other, ctx[:owner], ctx[:cull], ctx[:name],
                                     m && (m.display_name || m.name), ctx[:cat])
          when Sketchup::Edge
            out[:symbols] << [pt(e.start.position, tr), pt(e.end.position, tr)] if ctx[:sym] && !e.hidden?
          when Sketchup::Group, Sketchup::ComponentInstance
            sym = ctx[:sym] || e.layer.name == Builder::PLAN_SYMBOLS
            next if !sym && (e.hidden? || !e.layer.visible?)

            t = tr * e.transformation
            next if region && !hit?(e.bounds, tr, region)

            ty = e.get_attribute(DICT, 'type')
            c = ctx.merge(sym: sym, owner: (counter += 1), flip: det3(t).negative?)
            c[:mat] = e.material if e.material
            if %w[part furniture opening].include?(ty) && c[:cls].nil?
              c[:cls] = classify(e, ty)
              c[:name] = e.name.to_s
              c[:cat] = e.get_attribute(DICT, 'category').to_s
            end
            c[:cull] = begin
              e.manifold?
            rescue StandardError
              false
            end
            walk.call(e.is_a?(Sketchup::Group) ? e.entities : e.definition.entities, t, c)
          end
        end
      end
      walk.call(ents, root_tr, { cls: nil })
      out
    end

    def self.room_geometry(room)
      house = House.find
      region = [room.x0 - 700, room.y0 - 700, room.z0 - 450, room.x1 + 700, room.y1 + 700, room.z1 + 450]
      geo = harvest(house.entities, house.transformation, region)
      geo[:faces] = simplify(geo[:faces])
      geo
    end

    MERGE_COS = Math.cos(20 * Math::PI / 180)

    # Mesh faces (triangles and small quads of furniture, decor, lights) that touch, share a material colour and lean less than
    # 20 degrees from the first face of the patch become ONE polygon: its outline is the boundary of the patch. So the drawing
    # keeps the edges between differently facing faces and the open edges, and loses the triangulation diagonals.
    def self.simplify(faces)
      keep, mesh = faces.partition { |f| !(f.outer.size <= 4 && f.holes.empty? && %i[furniture decor lighting].include?(f.cls)) }
      key = ->(p) { p.map { |v| (v * 10).round } }
      mesh.group_by(&:owner).each_value do |list|
        edges = Hash.new { |h, k| h[k] = [] }
        list.each_with_index do |f, i|
          f.outer.each_with_index { |a, j| edges[[key.call(a), key.call(f.outer[(j + 1) % f.outer.size])].sort] << i }
        end
        group = Array.new(list.size)
        gid = 0
        list.each_index do |i|
          next if group[i]

          group[i] = gid
          queue = [i]
          until queue.empty?
            t = list[queue.pop]
            t.outer.each_with_index do |a, j|
              edges[[key.call(a), key.call(t.outer[(j + 1) % t.outer.size])].sort].each do |q|
                next if group[q]

                o = list[q]
                next unless dot(o.n, list[i].n) > MERGE_COS && o.mat == list[i].mat && o.rgb == list[i].rgb && (o.alpha - list[i].alpha).abs < 0.05

                group[q] = gid
                queue << q
              end
            end
          end
          gid += 1
        end
        list.each_index.group_by { |i| group[i] }.each_value do |ids|
          if ids.size == 1
            keep << list[ids[0]]
            next
          end
          cnt = Hash.new(0)
          segs = {}
          ids.each do |i|
            o = list[i].outer
            o.each_with_index do |a, j|
              b = o[(j + 1) % o.size]
              k = [key.call(a), key.call(b)].sort
              cnt[k] += 1
              segs[k] = [a, b]
            end
          end
          loops = chain(cnt.select { |_, c| c == 1 }.keys.map { |k| segs[k] })
          if loops.empty?
            ids.each { |i| keep << list[i] }
            next
          end
          loops.sort_by! { |l| -loop_area(l) }
          f0 = list[ids[0]]
          keep << Face3.new(loops[0], loops[1..], f0.n, f0.rgb, f0.alpha, f0.cls, f0.owner, f0.cull, f0.name, f0.mat, f0.cat)
        end
      end
      keep
    end

    # ------------------------------------------------------------------ cutting and projecting
    # keep the part of a loop with n.p >= d
    def self.clip3(loop, n, d)
      out = []
      loop.each_with_index do |a, i|
        b = loop[(i + 1) % loop.size]
        da = dot(n, a) - d
        db = dot(n, b) - d
        out << a if da >= 0
        out << lerp3(a, b, da / (da - db)) if (da >= 0) != (db >= 0)
      end
      out.size >= 3 ? out : nil
    end

    def self.clip_rect(poly, win)
      [[0, win[0], 1], [0, win[2], -1], [1, win[1], 1], [1, win[3], -1]].each do |axis, lim, sgn|
        res = []
        poly.each_with_index do |a, i|
          b = poly[(i + 1) % poly.size]
          da = (a[axis] - lim) * sgn
          db = (b[axis] - lim) * sgn
          res << a if da >= 0
          next unless (da >= 0) != (db >= 0)

          t = da / (da - db)
          res << [a[0] + ((b[0] - a[0]) * t), a[1] + ((b[1] - a[1]) * t)]
        end
        return nil if res.size < 3

        poly = res
      end
      poly
    end

    def self.proj(p, view) = [dot(p, view[:right]), dot(p, view[:up])]

    def self.chain(segs)
      key = ->(p) { p.map { |v| (v * 20).round } } # 2D or 3D points
      adj = Hash.new { |h, k| h[k] = [] }
      segs.each_with_index do |(a, b), i|
        adj[key.call(a)] << [i, 0]
        adj[key.call(b)] << [i, 1]
      end
      used = Array.new(segs.size, false)
      loops = []
      segs.each_index do |i|
        next if used[i]

        used[i] = true
        pts = [segs[i][0], segs[i][1]]
        start = key.call(pts[0])
        cur = key.call(pts[1])
        guard = 0
        while cur != start && (guard += 1) < 200_000
          nxt = adj[cur].find { |j, _| !used[j] }
          break unless nxt

          j, e = nxt
          used[j] = true
          p2 = e.zero? ? segs[j][1] : segs[j][0]
          pts << p2
          cur = key.call(p2)
        end
        loops << pts[0...-1] if cur == start && pts.size >= 4
      end
      loops
    end

    # Hidden surfaces by depth order (far to near), cut faces filled on top. Returns drawing shapes in model mm of the view.
    def self.render(geo, view, win, caps: false, plan: false)
      v = view[:v]
      items = []
      segs = Hash.new { |h, k| h[k] = [] }
      owner_cls = {}
      geo[:faces].each do |f|
        cosv = dot(f.n, v)
        if caps
          ds = f.outer.map { |p| dot(p, v) - view[:d0] }
          if ds.any? { |d| d > 0 } && ds.any? { |d| d <= 0 }
            dir = cross(v, f.n)
            if dot(dir, dir) > 1e-6
              pts = []
              ([f.outer] + f.holes).each do |l|
                l.each_with_index do |a, i|
                  b = l[(i + 1) % l.size]
                  da = dot(a, v) - view[:d0]
                  db = dot(b, v) - view[:d0]
                  pts << lerp3(a, b, da / (da - db)) if (da > 0) != (db > 0)
                end
              end
              pts.sort_by! { |p| dot(p, dir) }
              pts.each_slice(2) { |a, b| segs[f.owner] << [proj(a, view), proj(b, view)] if b }
              owner_cls[f.owner] ||= f.cls
            end
          end
        end
        next if f.cull && cosv > 0.01
        next if cosv.abs < 0.003

        outer = clip3(f.outer, v, view[:d0])
        outer &&= clip3(outer, v.map(&:-@), -view[:d1])
        next unless outer

        loops = [outer] + f.holes.filter_map { |h| (l = clip3(h, v, view[:d0])) && clip3(l, v.map(&:-@), -view[:d1]) }
        flat = loops.map { |l| l.map { |p| proj(p, view) } }
        outer2 = clip_rect(flat[0], win)
        next unless outer2

        flat = [outer2] + flat[1..].filter_map { |l| clip_rect(l, win) }
        depth = outer.sum { |p| dot(p, v) } / outer.size
        items << [depth, f, flat, cosv]
      end
      shapes = []
      items.sort_by { |d, _, _, _| -d }.each do |_, f, flat, cosv|
        base = f.rgb || TINT[f.cls] || TINT[:other]
        mix = f.cls == :wall || f.cls == :structure ? 0.55 : 0.45
        shade = 0.9 + (0.1 * cosv.abs)
        col = base.map { |c| ((((c + ((255 - c) * mix)) * shade) / 8.0).round * 8).clamp(0, 255) } # steps of 8: equal neighbours merge into one path
        fill = format('#%02x%02x%02x', *col)
        heavy = f.cls == :wall || f.cls == :structure ? 0.18 : 0.12
        tri = f.outer.size == 3 && (f.cls == :furniture || f.cls == :decor)
        shapes << { t: :poly, loops: flat, fill: fill, stroke: tri ? fill : INK, sw: tri ? 0.05 : heavy, op: f.alpha.to_f < 0.99 ? [f.alpha.to_f, 0.35].max : 1.0, layer: LAYERS[f.cls] || 'A-OTHER', cls: f.cls }
        next unless plan && f.cls == :floorfin && cosv.abs > 0.9

        pat = floor_pattern(f.mat.to_s)
        shapes << { t: :poly, loops: flat, fill: "url(##{pat})", stroke: nil, sw: 0, op: 1.0, layer: 'A-FLOOR', cls: :hatch } if pat
      end
      order = %i[structure wall floorfin ceiling wallfin trim furniture decor lighting opening other]
      segs.sort_by { |o, _| order.index(owner_cls[o]) || 99 }.each do |o, sg|
        loops = chain(sg).filter_map { |l| clip_rect(l, win) }
        next if loops.empty?

        cls = owner_cls[o]
        fill, pat = CAP[cls] || CAP[:other]
        shapes << { t: :poly, loops: loops, fill: fill, stroke: '#000000', sw: cls == :wall || cls == :structure ? 0.5 : 0.3, op: 1.0, layer: "#{LAYERS[cls] || 'A-OTHER'}-CUT", cls: :cap }
        shapes << { t: :poly, loops: loops, fill: "url(##{pat})", stroke: nil, sw: 0, op: 1.0, layer: "#{LAYERS[cls]}-CUT", cls: :hatch } if pat
      end
      if plan
        geo[:symbols].each do |a, b|
          next unless a[2] > view[:zmin] && a[2] < view[:zmax]

          seg = clip_seg([a[0], a[1]], [b[0], b[1]], win)
          shapes << { t: :line, a: seg[0], b: seg[1], sw: 0.13, color: '#444444', dash: nil, layer: 'A-DOOR-SWING' } if seg
        end
      end
      shapes
    end

    # Liang-Barsky: the part of a segment inside the window, or nil
    def self.clip_seg(a, b, win)
      t0 = 0.0
      t1 = 1.0
      dx = b[0] - a[0]
      dy = b[1] - a[1]
      [[-dx, a[0] - win[0]], [dx, win[2] - a[0]], [-dy, a[1] - win[1]], [dy, win[3] - a[1]]].each do |pp, q|
        if pp.zero?
          return nil if q < 0
        else
          r = q / pp
          if pp < 0
            return nil if r > t1

            t0 = r if r > t0
          else
            return nil if r < t0

            t1 = r if r < t1
          end
        end
      end
      [[a[0] + (dx * t0), a[1] + (dy * t0)], [a[0] + (dx * t1), a[1] + (dy * t1)]]
    end

    def self.floor_pattern(mat)
      case mat.downcase
      when /parquet|wood|oak|teak|walnut|timber|laminate|plank/ then 'floor-wood'
      when /tile|marble|granite|stone|vitrified|terrazzo|travertine|slate/ then 'floor-tile'
      end
    end

    # ------------------------------------------------------------------ a drawing: shapes + annotation, in model mm of its view
    class Drawing
      attr_reader :title, :sub, :k, :win, :shapes, :number

      def initialize(title, sub, win, k, shapes, number)
        @title = title
        @sub = sub
        @win = win
        @k = k.to_f
        @shapes = shapes.dup
        @number = number
      end

      def poly(loops, **o) = @shapes << { t: :poly, loops: loops, fill: nil, stroke: INK, sw: 0.15, op: 1.0, layer: 'A-ANNO' }.merge(o)
      def line(a, b, sw: 0.15, color: INK, dash: nil, layer: 'A-ANNO') = @shapes << { t: :line, a: a, b: b, sw: sw, color: color, dash: dash, layer: layer }

      def text(at, str, size: 2.2, anchor: 'middle', rot: 0, color: INK, halo: false, bold: false, layer: 'A-TEXT')
        @shapes << { t: :text, at: at, text: str.to_s, size: size, anchor: anchor, rot: rot, color: color, halo: halo, bold: bold, layer: layer }
      end

      def circle(c, r_paper, **o) = @shapes << { t: :circle, c: c, r: r_paper, fill: nil, stroke: INK, sw: 0.18, layer: 'A-ANNO' }.merge(o)

      # horizontal dimension between x1 and x2, the dimension line at y_dim, extension lines from y_obj
      def dim_h(x1, x2, y_obj, y_dim, str)
        s = y_dim >= y_obj ? 1 : -1
        [x1, x2].each { |x| line([x, y_obj + (s * 1.2 * @k)], [x, y_dim + (s * 1.8 * @k)], sw: 0.1, layer: 'A-DIMS') }
        line([x1, y_dim], [x2, y_dim], sw: 0.14, layer: 'A-DIMS')
        [x1, x2].each { |x| line([x - (0.9 * @k), y_dim - (0.9 * @k)], [x + (0.9 * @k), y_dim + (0.9 * @k)], sw: 0.3, layer: 'A-DIMS') }
        text([(x1 + x2) / 2.0, y_dim + (0.7 * @k)], str, size: 2.0, layer: 'A-DIMS')
      end

      def dim_v(y1, y2, x_obj, x_dim, str)
        s = x_dim >= x_obj ? 1 : -1
        [y1, y2].each { |y| line([x_obj + (s * 1.2 * @k), y], [x_dim + (s * 1.8 * @k), y], sw: 0.1, layer: 'A-DIMS') }
        line([x_dim, y1], [x_dim, y2], sw: 0.14, layer: 'A-DIMS')
        [y1, y2].each { |y| line([x_dim - (0.9 * @k), y - (0.9 * @k)], [x_dim + (0.9 * @k), y + (0.9 * @k)], sw: 0.3, layer: 'A-DIMS') }
        text([x_dim - (0.7 * @k), (y1 + y2) / 2.0], str, size: 2.0, rot: 90, layer: 'A-DIMS')
      end

      # leaf of a title: a bold name, the scale and a short note under the drawing
      def add_title(y_base)
        cx = (@win[0] + @win[2]) / 2.0
        text([cx, y_base - (5.5 * @k)], @title, size: 3.4, bold: true, layer: 'A-TEXT')
        text([cx, y_base - (9.2 * @k)], "#{@sub}   Scale 1:#{@k.round}", size: 2.2, layer: 'A-TEXT')
        line([cx - (30 * @k), y_base - (7.1 * @k)], [cx + (30 * @k), y_base - (7.1 * @k)], sw: 0.35, layer: 'A-TEXT')
      end

      def tw(str, size) = str.to_s.length * size * 0.56

      # bounding box [x0,y0,x1,y1] of everything that is drawn as annotation, with the window
      def extent
        x0, y0, x1, y1 = @win
        @shapes.each do |s|
          case s[:t]
          when :line
            [s[:a], s[:b]].each { |p| x0 = [x0, p[0]].min; x1 = [x1, p[0]].max; y0 = [y0, p[1]].min; y1 = [y1, p[1]].max }
          when :text
            w = tw(s[:text], s[:size]) * @k
            h = s[:size] * @k
            if s[:rot] == 90
              x0 = [x0, s[:at][0] - h].min
              x1 = [x1, s[:at][0] + (h * 0.3)].max
              y0 = [y0, s[:at][1] - (w / 2)].min
              y1 = [y1, s[:at][1] + (w / 2)].max
            else
              lx = s[:at][0] - (w / 2)
              lx = s[:at][0] if s[:anchor] == 'start'
              lx = s[:at][0] - w if s[:anchor] == 'end'
              x0 = [x0, lx].min
              x1 = [x1, lx + w].max
              y0 = [y0, s[:at][1] - (h * 0.3)].min
              y1 = [y1, s[:at][1] + h].max
            end
          when :circle
            x0 = [x0, s[:c][0] - (s[:r] * @k)].min
            x1 = [x1, s[:c][0] + (s[:r] * @k)].max
            y0 = [y0, s[:c][1] - (s[:r] * @k)].min
            y1 = [y1, s[:c][1] + (s[:r] * @k)].max
          end
        end
        [x0, y0, x1, y1]
      end
    end

    # ------------------------------------------------------------------ text helpers
    def self.fmt(mm)
      case Units.current(model)
      when 'ft_in' then Units.length(mm)
      when 'm' then format('%.3f', mm / 1000.0)
      when 'cm' then format('%.1f', mm / 10.0)
      else mm.round.to_s
      end
    end

    def self.unit_note
      { 'ft_in' => 'All dimensions in feet and inches', 'm' => 'All dimensions in metres', 'cm' => 'All dimensions in centimetres' }.fetch(Units.current(model), 'All dimensions in millimetres')
    end

    def self.area_text(m2)
      v, u = Units.area(model, m2.to_f)
      "#{v.round(2)} #{u}"
    end

    def self.clean(name, room = nil)
      s = name.to_s.sub(/\s+-\s+A-[A-Z]\d+\z/, '').sub(/\s+-\s+#{Regexp.escape(room&.storey.to_s)}.*\z/i, '')
      s.sub(/\s+\d+\s*x\s*\d+\s*mm\z/i, '').strip
    end

    def self.safe(name) = name.to_s.gsub(/[^A-Za-z0-9._-]+/, '_').gsub(/\A_+|_+\z/, '')

    # ------------------------------------------------------------------ what stands in the room (furniture, decor, lighting)
    def self.items_of(room) = memo([:items, room.id]) { items_calc(room) }

    def self.items_calc(room)
      return [] unless room.zone

      room.zone.entities.filter_map do |e|
        next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)

        ty = e.get_attribute(DICT, 'type')
        cat = e.get_attribute(DICT, 'category').to_s
        kind = if ty == 'furniture' then 'Furniture'
               elsif cat =~ /\AStyling - Rug/i then 'Rug'
               elsif cat =~ /\AStyling - Curtain/i then 'Curtains'
               elsif cat =~ /\A(Styling|Decor)/i then 'Decor'
               elsif cat =~ /\ALighting/i then 'Lighting'
               end
        next unless kind

        d = e.respond_to?(:definition) ? e.definition : e
        lb = d.bounds
        tr = e.transformation
        size = [lb.width * tr.xscale, lb.height * tr.yscale, lb.depth * tr.zscale].map { |x| (x.to_f * MM).round }
        { 'name' => clean(e.name, room).then { |n| kind == 'Lighting' ? n.sub(/\s+\d+\z/, '') : n }, 'kind' => kind, 'template' => e.get_attribute(DICT, 'template'), 'size_mm' => size,
          'bbox' => bounds_mm(e.bounds, room.zone_tr), 'ent' => e }
      end
    end

    # ------------------------------------------------------------------ schedules
    def self.zone_faces(room)
      harvest(room.zone.entities, room.zone_tr, nil)[:faces]
    end

    def self.faces_area_m2(faces) = faces.sum { |f| (loop_area(f.outer) - f.holes.sum { |h| loop_area(h) }) / 1e6 }

    def self.matname(m) = m.to_s.sub(/\AAI /, '')

    def self.wall_finishes(room)
      faces = zone_faces(room)
      lining = faces.select { |f| f.cls == :wallfin }
      src = lining
      if src.empty?
        house = House.find
        walls = harvest(house.entities, house.transformation, [room.x0 - 400, room.y0 - 400, room.z0 - 10, room.x1 + 400, room.y1 + 400, room.z1 + 10])[:faces].select { |f| f.cls == :wall }
        src = walls
      end
      by = Hash.new(0.0)
      sides = Hash.new { |h, k| h[k] = Hash.new(0.0) }
      src.each do |f|
        next if f.n[2].abs > 0.2

        c = [f.outer.sum { |p| p[0] } / f.outer.size, f.outer.sum { |p| p[1] } / f.outer.size]
        next unless in_poly?(c[0] + (f.n[0] * 30), c[1] + (f.n[1] * 30), room.outline)

        a = (loop_area(f.outer) - f.holes.sum { |h| loop_area(h) }) / 1e6
        m = matname(f.mat || 'unfinished')
        by[m] += a
        side = if (c[1] - room.y1).abs < 60 then 'N' elsif (c[1] - room.y0).abs < 60 then 'S' elsif (c[0] - room.x1).abs < 60 then 'E' elsif (c[0] - room.x0).abs < 60 then 'W' end
        sides[side][m] += a if side
      end
      [by, sides, !lining.empty?]
    end

    def self.finish_row(room) = memo([:fin, room.id]) { finish_calc(room) }

    def self.finish_calc(room)
      faces = zone_faces(room)
      floor = faces.select { |f| f.cls == :floorfin && f.n[2] > 0.9 }
      ceil = faces.select { |f| f.cls == :ceiling && f.n[2] < -0.9 }
      by, sides, lined = wall_finishes(room)
      part = lambda do |rx|
        room.zone.entities.find { |e| (e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)) && e.get_attribute(DICT, 'category').to_s =~ rx }
      end
      cat_of = ->(rx) { (pe = part.call(rx)) && pe.get_attribute(DICT, 'category').to_s }
      topmat = lambda do |fs|
        t = Hash.new(0.0)
        fs.each { |f| t[matname(f.mat || 'unfinished')] += (loop_area(f.outer) - f.holes.sum { |h| loop_area(h) }) / 1e6 }
        t.max_by { |_, a| a }&.first
      end
      floor_cat = cat_of.call(/\AFloor finish/i)
      {
        'room_id' => room.id, 'room' => room.label, 'type' => room.type, 'storey' => room.storey,
        'area_m2' => room.area_m2.to_f.round(2), 'height_mm' => room.height.round,
        'floor' => { 'finish' => floor_cat ? floor_cat.sub(/\AFloor finish - /i, '') : (topmat.call(floor) || 'not modelled'), 'material' => topmat.call(floor), 'area_m2' => faces_area_m2(floor).round(2) },
        'walls' => by.sort_by { |_, a| -a }.map { |m, a| { 'finish' => m, 'area_m2' => a.round(2) } },
        'walls_by_side' => sides.transform_values { |h| h.map { |m, a| { 'finish' => m, 'area_m2' => a.round(2) } } },
        'wall_basis' => lined ? 'wall lining (room-side faces, net of openings)' : 'wall faces (room-side, net of openings)',
        'ceiling' => { 'finish' => cat_of.call(/\ACeiling/i)&.sub(/\ACeiling\s*/i, '') || 'not modelled', 'material' => topmat.call(ceil), 'area_m2' => faces_area_m2(ceil).round(2) },
        'skirting' => (cat_of.call(/Skirting/i) ? 'yes' : 'no'), 'cornice' => (cat_of.call(/Cornice/i) ? 'yes' : 'no'),
        'lights' => room.zone.entities.grep(Sketchup::Group).select { |g| g.get_attribute(DICT, 'category').to_s =~ /\ALighting/i }.map { |g| g.name.to_s.sub(/\s+\d+\z/, '') }.tally
      }
    end

    def self.out_dir(args, room = nil)
      d = args['dir'] || (model.path.empty? ? File.join(Dir.tmpdir, 'ArchitectAI', 'drawings') : File.join(File.dirname(model.path), "#{model.title}_drawings"))
      d = File.join(d, safe(room.label)) if room && !args['dir_exact']
      FileUtils.mkdir_p(d)
      d
    end

    def self.write_csv(path, header, rows)
      CSV.open(path, 'w') do |c|
        c << header
        rows.each { |r| c << r }
      end
      path
    end

    # the rooms a schedule is for: one (room / point / selection) or every room of the house (args all = true)
    def self.schedule_rooms(args)
      args['all'] ? rooms : [find_room(args)]
    end

    def self.finish_table(rows)
      lines = []
      rows.each do |r|
        lines << [r['room'], 'Floor', r['floor']['finish'], r['floor']['material'] || '-', r['floor']['area_m2']]
        r['walls'].each { |w| lines << [r['room'], 'Walls', w['finish'], w['finish'], w['area_m2']] }
        lines << [r['room'], 'Ceiling', r['ceiling']['finish'], r['ceiling']['material'] || '-', r['ceiling']['area_m2']]
        lines << [r['room'], 'Skirting', r['skirting'], '-', ''] if r['skirting'] == 'yes'
        lines << [r['room'], 'Cornice', r['cornice'], '-', ''] if r['cornice'] == 'yes'
      end
      lines
    end

    def self.schedules_finish(args, &done)
      fresh!
      rs = schedule_rooms(args)
      rows = rs.map { |r| finish_row(r) }
      totals = Hash.new(0.0)
      rows.each do |r|
        totals[['Floor', r['floor']['finish']]] += r['floor']['area_m2']
        r['walls'].each { |w| totals[['Walls', w['finish']]] += w['area_m2'] }
        totals[['Ceiling', r['ceiling']['finish']]] += r['ceiling']['area_m2']
      end
      sum = totals.map { |(s, f), a| { 'surface' => s, 'finish' => f, 'area_m2' => a.round(2), 'area_text' => area_text(a) } }
      table = finish_table(rows)
      path = write_csv(File.join(out_dir(args, rs.size == 1 ? rs[0] : nil), "#{rs.size == 1 ? safe(rs[0].label) : 'house'}_finish_schedule.csv"),
                       ['Room', 'Surface', 'Finish', 'Material', 'Area (m2)'], table)
      done.call(true, "Finish schedule: #{rows.size} room(s), #{table.size} lines. #{path}",
                'rooms' => rows, 'totals' => sum, 'table' => table, 'csv' => path)
    end

    # rooms either side of an opening, found by probing across the wall
    def self.rooms_by_opening(all, o)
      d = (o['wall_mm'] || 150).to_f / 2 + 70
      at = ->(x, y) { all.find { |r| r.storey == o['storey'] && in_poly?(x, y, r.outline) } }
      pairs = [[at.call(o['cx'] - d, o['cy']), at.call(o['cx'] + d, o['cy'])], [at.call(o['cx'], o['cy'] - d), at.call(o['cx'], o['cy'] + d)]]
      pairs.find { |a, b| a != b } || [nil, nil]
    end

    def self.schedules_doors_windows(args, &done)
      fresh!
      all = rooms
      rs = schedule_rooms(args)
      house = House.find or return done.call(false, 'Build a house first')
      sched = House.read(house, 'schedule', [])
      rows = []
      sched.each do |o|
        next unless o['centre']

        o = o.merge('cx' => o['centre'][0].to_f, 'cy' => o['centre'][1].to_f)
        a, b = rooms_by_opening(all, o)
        mine = rs.select { |r| r.id == a&.id || r.id == b&.id }
        next if mine.empty?

        other = mine.size == 1 ? [a, b].find { |x| x && x.id != mine[0].id } : nil
        rows << { 'ref' => o['ref'], 'kind' => o['kind'], 'room' => mine.map(&:label).join(' / '), 'rooms' => mine.map(&:id),
                  'connects_to' => other ? other.label : (mine.size == 1 && (a.nil? || b.nil?) ? 'Outside' : '-'),
                  'width_mm' => o['width_mm'], 'height_mm' => o['height_mm'], 'sill_mm' => o['sill_mm'], 'head_mm' => o['kind'] == 'window' ? o['sill_mm'].to_i + o['height_mm'].to_i : o['height_mm'],
                  'family' => o['family'], 'exterior' => o['exterior'], 'wall_mm' => o['wall_mm'], 'storey' => o['storey'] }
      end
      rows.sort_by! { |r| [r['kind'].to_s, r['ref'].to_s] }
      groups = rows.group_by { |r| [r['kind'], r['width_mm'], r['height_mm'], r['sill_mm'], r['family']] }
      summary = groups.map do |(kind, w, h, s, fam), rr|
        { 'kind' => kind, 'width_mm' => w, 'height_mm' => h, 'sill_mm' => s, 'family' => fam, 'count' => rr.size, 'refs' => rr.map { |x| x['ref'] } }
      end
      table = rows.map { |r| [r['ref'], r['kind'], r['room'], r['connects_to'], r['width_mm'], r['height_mm'], r['sill_mm'], r['family'], r['exterior'] ? 'exterior' : 'interior'] }
      path = write_csv(File.join(out_dir(args, rs.size == 1 ? rs[0] : nil), "#{rs.size == 1 ? safe(rs[0].label) : 'house'}_door_window_schedule.csv"),
                       ['Ref', 'Type', 'Room', 'Leads to', 'Width (mm)', 'Height (mm)', 'Sill (mm)', 'Style', 'Wall'], table)
      done.call(true, "Door / window schedule: #{rows.size} opening(s) (#{rows.count { |r| r['kind'] == 'door' }} doors, #{rows.count { |r| r['kind'] == 'window' }} windows). #{path}",
                'openings' => rows, 'summary' => summary, 'table' => table, 'csv' => path)
    end

    def self.furniture_row(room)
      items = items_of(room)
      items.map do |i|
        sch = begin
          JSON.parse(i['ent'].get_attribute(DICT, 'schedule').to_s)
        rescue StandardError
          {}
        end
        mats = Array(sch['cutting_list']).map { |b| matname(b['material']) }.uniq
        mats = [matname(i['ent'].material&.display_name || '-')] if mats.empty?
        { 'room' => room.label, 'name' => i['name'], 'kind' => i['kind'], 'template' => i['template'],
          'width_mm' => i['size_mm'][0], 'depth_mm' => i['size_mm'][1], 'height_mm' => i['size_mm'][2],
          'materials' => mats.first(4).join(', '), 'boards' => Array(sch['cutting_list']).sum { |b| b['qty'].to_i },
          'hardware' => Array(sch['hardware']).sum { |h| h['qty'].to_i } }
      end
    end

    # Furniture, soft furnishings, decor and lighting standing in the room(s); furniture items carry the fabrication
    # schedule (boards, hardware) the Furniture Studio stored on them (same data as furniture_schedule).
    def self.schedules_furniture(args, &done)
      fresh!
      rs = schedule_rooms(args)
      rows = rs.flat_map { |r| furniture_row(r) }
      lights = rows.select { |r| r['kind'] == 'Lighting' }
      lines = rows.reject { |r| r['kind'] == 'Lighting' }
      lights_sum = lights.group_by { |r| [r['room'], r['name']] }.map { |(rm, n), l| { 'room' => rm, 'fitting' => n, 'qty' => l.size } }
      table = lines.map { |r| [r['room'], r['name'], r['kind'], r['width_mm'], r['depth_mm'], r['height_mm'], r['materials'], r['boards'].zero? ? '-' : r['boards']] }
      lights_sum.each { |l| table << [l['room'], l['fitting'], 'Lighting', '', '', '', '', l['qty']] }
      path = write_csv(File.join(out_dir(args, rs.size == 1 ? rs[0] : nil), "#{rs.size == 1 ? safe(rs[0].label) : 'house'}_furniture_schedule.csv"),
                       ['Room', 'Item', 'Type', 'Width (mm)', 'Depth (mm)', 'Height (mm)', 'Materials', 'Boards / Qty'], table)
      done.call(true, "Furniture schedule: #{lines.size} item(s), #{lights.size} light fitting(s). #{path}",
                'items' => lines, 'lighting' => lights_sum, 'table' => table, 'csv' => path)
    end

    # the three schedules as plain data for the sheet
    def self.schedule_tables(room)
      fr = finish_row(room)
      fin = finish_table([fr]).map { |r| [r[1], r[2], r[3], r[4].to_s.empty? ? '' : format('%.2f', r[4])] }
      all = rooms
      ops = []
      (House.find && House.read(House.find, 'schedule', [])).to_a.each do |o|
        next unless o['centre']

        oo = o.merge('cx' => o['centre'][0].to_f, 'cy' => o['centre'][1].to_f)
        a, b = rooms_by_opening(all, oo)
        next unless a&.id == room.id || b&.id == room.id

        other = [a, b].find { |x| x && x.id != room.id }
        ops << [o['ref'], o['kind'], "#{o['width_mm']} x #{o['height_mm']}", o['sill_mm'].to_i.zero? ? '-' : o['sill_mm'], o['family'].to_s, other ? other.label : 'Outside']
      end
      ops.sort_by! { |r| [r[1].to_s, r[0].to_s] }
      fur = furniture_row(room)
      furt = fur.reject { |r| r['kind'] == 'Lighting' }.map { |r| [r['name'], r['kind'], "#{r['width_mm']} x #{r['depth_mm']} x #{r['height_mm']}", r['materials']] }
      lights = fur.select { |r| r['kind'] == 'Lighting' }.map { |r| r['name'] }.tally
      furt << ["#{lights.map { |n, c| "#{c} x #{n}" }.join(', ')}", 'Lighting', '', ''] unless lights.empty?
      { 'finish' => [['Surface', 'Finish', 'Material', 'Area m2'], fin], 'openings' => [%w[Ref Type Size Sill Style Leads], ops],
        'furniture' => [['Item', 'Type', 'W x D x H (mm)', 'Material'], furt] }
    end

    # ------------------------------------------------------------------ views
    def self.view_plan(room)
      zc = room.z0 + PLAN_CUT_MM + NUDGE
      { v: [0.0, 0.0, -1.0], up: [0.0, 1.0, 0.0], right: [1.0, 0.0, 0.0], d0: -zc, d1: -(room.z0 - 260), zmin: room.z0 - 260, zmax: zc }
    end

    # reflected ceiling plan: seen from below, drawn as if seen through the floor (x to the right, as the plan)
    def self.view_rcp(room)
      zc = room.z1 - 300 + NUDGE
      { v: [0.0, 0.0, 1.0], up: [0.0, 1.0, 0.0], right: [1.0, 0.0, 0.0], d0: zc, d1: room.z1 + 320, zmin: zc, zmax: room.z1 + 320 }
    end

    # looking from inside the room at one wall; the near plane is the room face of the opposite wall
    def self.view_elevation(room, side)
      v = DIRS[side]
      far = { 'N' => room.y1, 'S' => -room.y0, 'E' => room.x1, 'W' => -room.x0 }[side]
      near = { 'N' => room.y0, 'S' => -room.y1, 'E' => room.x0, 'W' => -room.x1 }[side]
      { v: v, up: [0.0, 0.0, 1.0], right: unit(cross(v, [0.0, 0.0, 1.0])), d0: near + 1.0, d1: far + wall_mm(room, side) + 5 }
    end

    # section looking `side`, the cut plane at `at` (mm along the looking axis, world)
    def self.view_section(room, side, at)
      v = DIRS[side]
      cut = (v[0] + v[1]).positive? ? at + NUDGE : -(at - NUDGE)
      far = { 'N' => room.y1, 'S' => -room.y0, 'E' => room.x1, 'W' => -room.x0 }[side]
      { v: v, up: [0.0, 0.0, 1.0], right: unit(cross(v, [0.0, 0.0, 1.0])), d0: cut, d1: far + wall_mm(room, side) + 5 }
    end

    # lateral limits (u) of the room for a looking direction: the two side walls
    def self.lateral(room, side)
      if %w[N S].include?(side)
        side == 'N' ? [room.x0, room.x1] : [-room.x1, -room.x0]
      else
        side == 'E' ? [-room.y1, -room.y0] : [room.y0, room.y1]
      end
    end

    # world mm of (u, w) of a view: used to turn a plan point of an object into view coordinates
    def self.u_of(view, x, y, z = 0.0) = proj([x, y, z], view)

    # ---- the drawings ---------------------------------------------------------------------------------------------------
    def self.plan_drawing(room, geo, shapes, k, number)
      view = view_plan(room)
      m = 260.0
      win = [room.x0 - m, room.y0 - m, room.x1 + m, room.y1 + m]
      d = Drawing.new("FLOOR PLAN - #{room.label.upcase}", "Cut #{fmt(PLAN_CUT_MM)} above floor", win, k, shapes, number)
      ops = openings_of(room)
      # dimension chains: openings along every wall (outer row), the room overall (second row, bottom and left)
      r1 = 7.0 * k
      r2 = 13.0 * k
      cuts_of = lambda do |side|
        list = ops.select { |o| o['side'] == side }.sort_by { |o| %w[N S].include?(side) ? o['cx'] : o['cy'] }
        span = %w[N S].include?(side) ? [room.x0, room.x1] : [room.y0, room.y1]
        cuts = [span[0]]
        list.each do |o|
          c = %w[N S].include?(side) ? o['cx'] : o['cy']
          w = o['width_mm'].to_f
          cuts << (c - (w / 2)) << (c + (w / 2))
        end
        cuts << span[1]
        cuts = cuts.sort.each_with_object([]) { |c, a| a << c if a.empty? || c > a.last + 1 }
        cuts
      end
      draw_chain = lambda do |side, cuts|
        return if cuts.size < 3

        cuts.each_cons(2) do |a, b|
          case side
          when 'S' then d.dim_h(a, b, room.y0 - 150, room.y0 - 150 - r1, fmt(b - a))
          when 'N' then d.dim_h(a, b, room.y1 + 150, room.y1 + 150 + r1, fmt(b - a))
          when 'W' then d.dim_v(a, b, room.x0 - 150, room.x0 - 150 - r1, fmt(b - a))
          when 'E' then d.dim_v(a, b, room.x1 + 150, room.x1 + 150 + r1, fmt(b - a))
          end
        end
      end
      SIDES.each { |s| draw_chain.call(s, cuts_of.call(s)) }
      d.dim_h(room.x0, room.x1, room.y0 - 150, room.y0 - 150 - r2, fmt(room.x1 - room.x0))
      d.dim_h(room.x0, room.x1, room.y1 + 150, room.y1 + 150 + r2, fmt(room.x1 - room.x0)) if ops.any? { |o| o['side'] == 'N' }
      d.dim_v(room.y0, room.y1, room.x0 - 150, room.x0 - 150 - r2, fmt(room.y1 - room.y0))
      # openings: tag inside the room next to the opening
      ops.each do |o|
        off = { 'N' => [0, -1], 'S' => [0, 1], 'E' => [-1, 0], 'W' => [1, 0] }[o['side']]
        tx = o['cx'] + (off[0] * (o['wall_mm'].to_f / 2 + (4.5 * k)))
        ty = o['cy'] + (off[1] * (o['wall_mm'].to_f / 2 + (4.5 * k)))
        d.text([tx, ty - (0.7 * k)], o['ref'].to_s.sub(/\A[A-Z]+-/, ''), size: 1.9, halo: true, bold: true)
      end
      # room name and area in the middle, furniture names on the pieces
      d.text([room.cx, room.cy + (2.0 * k)], room.label.upcase, size: 3.0, bold: true, halo: true)
      d.text([room.cx, room.cy - (2.0 * k)], area_text(room.area_m2), size: 2.4, halo: true)
      items_of(room).select { |i| i['kind'] == 'Furniture' }.each do |i|
        b = i['bbox']
        d.text([(b[0] + b[3]) / 2.0, (b[1] + b[4]) / 2.0], i['name'], size: 1.7, halo: true)
      end
      north_arrow(d, room.x1 + (15 * k), room.y1 + (2 * k), k)
      d.add_title(room.y0 - (r2 + (6 * k)))
      d
    end

    def self.north_arrow(d, x, y, k)
      d.poly([[[x, y + (7 * k)], [x - (2 * k), y], [x, y + (2 * k)], [x + (2 * k), y]]], fill: INK, stroke: INK, sw: 0.2)
      d.text([x, y + (8.5 * k)], 'N', size: 2.6, bold: true)
    end

    def self.rcp_drawing(room, shapes, k, number)
      m = 260.0
      win = [room.x0 - m, room.y0 - m, room.x1 + m, room.y1 + m]
      d = Drawing.new("REFLECTED CEILING PLAN - #{room.label.upcase}", "Seen from below, drawn as a plan", win, k, shapes, number)
      d.dim_h(room.x0, room.x1, room.y0 - 150, room.y0 - 150 - (7 * k), fmt(room.x1 - room.x0))
      d.dim_v(room.y0, room.y1, room.x0 - 150, room.x0 - 150 - (7 * k), fmt(room.y1 - room.y0))
      items = items_of(room).select { |i| i['kind'] == 'Lighting' }
      items.group_by { |i| i['name'] }.each_with_index do |(n, l), idx|
        y = room.y1 + (6 * k) + (idx * 3.6 * k)
        d.text([room.x0, y], "#{l.size} x #{n}", size: 2.0, anchor: 'start')
      end
      ceil = finish_row(room)['ceiling']
      d.text([room.cx, room.cy + (1.5 * k)], room.label.upcase, size: 2.6, bold: true, halo: true)
      d.text([room.cx, room.cy - (2.5 * k)], "Ceiling: #{ceil['finish']} / FCL +#{fmt(room.height)}", size: 2.0, halo: true)
      north_arrow(d, room.x1 + (15 * k), room.y1 + (2 * k), k)
      d.add_title(room.y0 - (12 * k))
      d
    end

    # labels of the pieces seen in a vertical view, in rows above the ceiling line, joined to their pieces by leaders
    def self.label_items(d, room, view, win, k, side_filter: nil)
      its = items_of(room).select { |i| %w[Furniture Decor Curtains].include?(i['kind']) }
      placed = []
      its.each do |i|
        b = i['bbox']
        corners = [[b[0], b[1]], [b[3], b[1]], [b[0], b[4]], [b[3], b[4]]]
        us = corners.map { |x, y| proj([x, y, 0.0], view)[0] }
        depth_ok = [[b[0], b[1]], [b[3], b[4]]].any? { |x, y| dot([x, y, 0.0], view[:v]) >= view[:d0] - 1 && dot([x, y, 0.0], view[:v]) <= view[:d1] }
        next unless depth_ok
        next if us.max < win[0] || us.min > win[2]
        next if b[5] - b[2] < 250 && i['kind'] != 'Decor'
        next if side_filter && !side_filter.call(i)

        placed << [i, (us.min + us.max) / 2.0, b[5], us.min, us.max]
      end
      placed.sort_by! { |_, u, _, _, _| u }
      rows = []
      placed.each do |i, u, top, _lo, _hi|
        text = "#{i['name']}  #{fmt(i['size_mm'][0])} x #{fmt(i['size_mm'][2])} h"
        w = d.tw(text, 1.9) * k
        row = (0..5).find { |r| rows[r].nil? || rows[r] + (2 * k) < u - (w / 2) }
        row ||= 5
        rows[row] = u + (w / 2)
        ly = room.z1 + (9 * k) + (row * 3.4 * k)
        d.line([u, top], [u, ly - (0.6 * k)], sw: 0.1, color: '#666666', layer: 'A-TEXT')
        d.circle([u, top], 0.5, fill: INK, sw: 0.1)
        d.text([u, ly], text, size: 1.9, layer: 'A-TEXT')
      end
      rows.compact.size
    end

    # dimensions and tags of the openings in the wall that the view looks at
    def self.annotate_openings(d, room, view, side, k)
      openings_of(room).select { |o| o['side'] == side }.each do |o|
        u, = proj([o['cx'], o['cy'], 0.0], view)
        w = o['width_mm'].to_f
        sill = o['kind'] == 'window' ? o['sill_mm'].to_f : 0.0
        top = o['kind'] == 'window' ? sill + o['height_mm'].to_f : o['height_mm'].to_f
        zb = room.z0 + sill
        zt = room.z0 + top
        d.dim_h(u - (w / 2), u + (w / 2), zt, zt + (4.5 * k), fmt(w))
        d.dim_v(room.z0, zb, u - (w / 2), u - (w / 2) - (4.5 * k), fmt(sill)) if sill > 1
        d.dim_v(zb, zt, u - (w / 2), u - (w / 2) - (4.5 * k), fmt(zt - zb))
        d.text([u, (zb + zt) / 2.0], "#{o['ref'].to_s.sub(/\A[A-Z]+-/, '')}  #{o['kind'] == 'window' ? 'WINDOW' : 'DOOR'}", size: 2.0, halo: true, bold: true)
      end
    end

    def self.finish_notes(d, room, y, k, lateral0)
      fr = finish_row(room)
      lines = ["Floor: #{fr['floor']['finish']}", "Ceiling: #{fr['ceiling']['finish']} (FCL +#{fmt(room.height)})"]
      fr['walls'].first(3).each { |w| lines << "Wall: #{w['finish']}" }
      lines.each_with_index { |l, i| d.text([lateral0, y - (i * 3.3 * k)], l, size: 1.9, anchor: 'start') }
      lines.size
    end

    def self.elevation_drawing(room, shapes, side, k, number)
      view = view_elevation(room, side)
      lat = lateral(room, side)
      win = [lat[0], room.z0, lat[1], room.z1]
      d = Drawing.new("#{SIDE_NAMES[side].upcase} WALL ELEVATION - #{room.label.upcase}", "Looking #{SIDE_NAMES[side].downcase}", win, k, shapes, number)
      room_frame(d, room, win, k)
      annotate_openings(d, room, view, side, k)
      label_items(d, room, view, win, k)
      d.dim_h(win[0], win[2], room.z0, room.z0 - (6 * k), fmt(win[2] - win[0]))
      d.dim_v(room.z0, room.z1, win[2], win[2] + (6 * k), fmt(room.height))
      level_mark(d, win[0] - (1.5 * k), room.z0, 'FFL +0', k)
      level_mark(d, win[0] - (1.5 * k), room.z1, "FCL +#{fmt(room.height)}", k)
      n = finish_notes(d, room, room.z0 - (11.5 * k), k, win[0])
      d.add_title(room.z0 - ((11.5 + (3.3 * n)) * k))
      d
    end

    def self.room_frame(d, room, win, k)
      d.line([win[0] - (4 * k), room.z0], [win[2] + (4 * k), room.z0], sw: 0.5, layer: 'A-GROUND')
      d.line([win[0], room.z0], [win[0], room.z1], sw: 0.35, layer: 'A-WALL-CUT')
      d.line([win[2], room.z0], [win[2], room.z1], sw: 0.35, layer: 'A-WALL-CUT')
      d.line([win[0], room.z1], [win[2], room.z1], sw: 0.35, layer: 'A-WALL-CUT')
    end

    def self.level_mark(d, x, z, str, k)
      d.poly([[[x, z], [x - (1.4 * k), z + (1.4 * k)], [x + (1.4 * k), z + (1.4 * k)]]], fill: INK, stroke: INK, sw: 0.1)
      d.line([x - (2 * k), z], [x + (2 * k), z], sw: 0.2)
      d.text([x - (2.6 * k), z + (0.5 * k)], str, size: 1.9, anchor: 'end')
    end

    def self.section_drawing(room, shapes, side, at, k, number, letter)
      view = view_section(room, side, at)
      lat = lateral(room, side)
      t = wall_mm(room, %w[N S].include?(side) ? 'W' : 'N')
      win = [lat[0] - t, room.z0 - 205, lat[1] + t, room.z1 + 205]
      d = Drawing.new("SECTION #{letter}-#{letter} - #{room.label.upcase}", "Looking #{SIDE_NAMES[side].downcase}", win, k, shapes, number)
      d.line([lat[0], room.z0], [lat[1], room.z0], sw: 0.5, layer: 'A-GROUND')
      annotate_openings(d, room, view, side, k)
      label_items(d, room, view, [lat[0], room.z0, lat[1], room.z1], k, side_filter: nil)
      d.dim_h(lat[0], lat[1], room.z0 - 205, room.z0 - 205 - (6 * k), fmt(lat[1] - lat[0]))
      d.dim_v(room.z0, room.z1, win[2], win[2] + (6 * k), fmt(room.height))
      level_mark(d, win[0] - (1.5 * k), room.z0, 'FFL +0', k)
      level_mark(d, win[0] - (1.5 * k), room.z1, "FCL +#{fmt(room.height)}", k)
      n = finish_notes(d, room, room.z0 - 205 - (11.5 * k), k, win[0])
      d.add_title(room.z0 - 205 - ((11.5 + (3.3 * n)) * k))
      d
    end

    # ------------------------------------------------------------------ writing: SVG, DXF
    def self.f(x) = format('%.2f', x)
    def self.esc(s) = s.to_s.gsub('&', '&amp;').gsub('<', '&lt;').gsub('>', '&gt;')

    SVG_DEFS = <<~DEFS.freeze
      <defs>
      <pattern id="hatch-concrete" width="2.4" height="2.4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="2.4" stroke="#444" stroke-width="0.14"/></pattern>
      <pattern id="floor-wood" width="40" height="3.2" patternUnits="userSpaceOnUse"><line x1="0" y1="3.2" x2="40" y2="3.2" stroke="#8a6f4e" stroke-width="0.09"/><line x1="12" y1="0" x2="12" y2="3.2" stroke="#8a6f4e" stroke-width="0.07"/><line x1="31" y1="0" x2="31" y2="3.2" stroke="#8a6f4e" stroke-width="0.07"/></pattern>
      <pattern id="floor-tile" width="6" height="6" patternUnits="userSpaceOnUse"><path d="M0 0H6V6" fill="none" stroke="#8d8d8d" stroke-width="0.09"/></pattern>
      </defs>
    DEFS

    # shape -> SVG, model mm mapped to paper mm by (x - ox) / k + tx, (oy - y) / k + ty
    def self.svg_shapes(shapes, k, ox, oy, tx, ty, clip: nil)
      mx = ->(x) { format('%.1f', ((x - ox) / k) + tx) }
      my = ->(y) { format('%.1f', ((oy - y) / k) + ty) }
      out = []
      buf = nil # run of equal-style single-loop polygons written as ONE path (winding made equal, filled non-zero)
      flush = lambda do
        next unless buf

        out << %(<path d="#{buf[:d].join('')}" fill="#{buf[:fill]}"#{buf[:op]}#{buf[:st]} fill-rule="nonzero"/>)
        buf = nil
      end
      shapes.each do |s|
        if s[:t] == :poly && s[:cls] != :cap && s[:cls] != :hatch && s[:sw] && s[:sw] <= 0.2
          l = s[:loops][0]
          xs = l.map(&:first)
          ys = l.map(&:last)
          next if (xs.max - xs.min) < 0.3 * k && (ys.max - ys.min) < 0.3 * k # under 0.3 mm on paper: not drawn
        end
        if s[:t] == :poly && s[:loops].size == 1 && s[:fill] && !s[:fill].start_with?('url')
          l = s[:loops][0]
          l = l.reverse if poly_area2(l).negative?
          op = s[:op] && s[:op] < 0.99 ? %( fill-opacity="#{f(s[:op])}") : ''
          st = s[:stroke] ? %( stroke="#{s[:stroke]}" stroke-width="#{f(s[:sw])}" stroke-linejoin="round") : ' stroke="none"'
          flush.call if buf && (buf[:fill] != s[:fill] || buf[:op] != op || buf[:st] != st)
          buf ||= { fill: s[:fill], op: op, st: st, d: [] }
          buf[:d] << "M#{l.map { |x, y| "#{mx.call(x)} #{my.call(y)}" }.join('L')}Z"
          next
        end
        flush.call
        case s[:t]
        when :poly
          dd = s[:loops].map { |l| "M#{l.map { |x, y| "#{mx.call(x)} #{my.call(y)}" }.join('L')}Z" }.join('')
          fill = s[:fill] || 'none'
          st = s[:stroke] ? %( stroke="#{s[:stroke]}" stroke-width="#{f(s[:sw])}" stroke-linejoin="round") : ' stroke="none"'
          op = s[:op] && s[:op] < 0.99 ? %( fill-opacity="#{f(s[:op])}") : ''
          out << %(<path d="#{dd}" fill="#{fill}"#{op}#{st} fill-rule="evenodd"/>)
        when :line
          da = s[:dash] ? %( stroke-dasharray="#{s[:dash]}") : ''
          out << %(<line x1="#{mx.call(s[:a][0])}" y1="#{my.call(s[:a][1])}" x2="#{mx.call(s[:b][0])}" y2="#{my.call(s[:b][1])}" stroke="#{s[:color]}" stroke-width="#{f(s[:sw])}" stroke-linecap="round"#{da}/>)
        when :circle
          out << %(<circle cx="#{mx.call(s[:c][0])}" cy="#{my.call(s[:c][1])}" r="#{f(s[:r])}" fill="#{s[:fill] || 'none'}" stroke="#{s[:stroke] || 'none'}" stroke-width="#{f(s[:sw])}"/>)
        when :text
          x = format('%.2f', ((s[:at][0] - ox) / k) + tx)
          y = format('%.2f', ((oy - s[:at][1]) / k) + ty)
          rot = s[:rot].to_f.zero? ? '' : %( transform="rotate(#{-s[:rot].to_i} #{x} #{y})")
          halo = s[:halo] ? %( stroke="#ffffff" stroke-width="#{f(s[:size] * 0.32)}" stroke-linejoin="round" paint-order="stroke") : ''
          out << %(<text x="#{x}" y="#{y}" font-family="Arial, Helvetica, sans-serif" font-size="#{f(s[:size])}" text-anchor="#{s[:anchor]}" fill="#{s[:color]}"#{s[:bold] ? ' font-weight="bold"' : ''}#{halo}#{rot}>#{esc(s[:text])}</text>)
        end
      end
      flush.call
      out
    end

    def self.svg_open(w, h)
      %(<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="#{w}mm" height="#{h}mm" viewBox="0 0 #{w} #{h}">\n#{SVG_DEFS}<rect width="#{w}" height="#{h}" fill="#ffffff"/>\n)
    end

    def self.title_block(room, number, sheet_title, scale_txt, w, h, tbw = 185.0)
      x = w - 10 - tbw
      y = h - 10 - 44
      proj = model.title.to_s.empty? ? 'Untitled project' : model.title
      s = []
      s << %(<rect x="#{f(x)}" y="#{f(y)}" width="#{f(tbw)}" height="44" fill="#fff" stroke="#{INK}" stroke-width="0.5"/>)
      s << %(<line x1="#{f(x)}" y1="#{f(y + 12)}" x2="#{f(x + tbw)}" y2="#{f(y + 12)}" stroke="#{INK}" stroke-width="0.3"/>)
      s << %(<line x1="#{f(x + 120)}" y1="#{f(y)}" x2="#{f(x + 120)}" y2="#{f(y + 44)}" stroke="#{INK}" stroke-width="0.3"/>)
      s << %(<line x1="#{f(x)}" y1="#{f(y + 31)}" x2="#{f(x + 120)}" y2="#{f(y + 31)}" stroke="#{INK}" stroke-width="0.3"/>)
      t = lambda do |tx, ty, str, size, bold = false|
        s << %(<text x="#{f(tx)}" y="#{f(ty)}" font-family="Arial, Helvetica, sans-serif" font-size="#{size}"#{bold ? ' font-weight="bold"' : ''} fill="#{INK}">#{esc(str)}</text>)
      end
      t.call(x + 3, y + 8.5, 'ARCHITECT AI', 6, true)
      t.call(x + 3, y + 20, "Project: #{proj}", 3.4)
      t.call(x + 3, y + 27.5, "Room: #{room.label} (#{room.id}), #{room.storey}", 3.4)
      t.call(x + 3, y + 39, sheet_title, 3.8, true)
      t.call(x + 124, y + 6.5, 'Sheet', 2.4)
      t.call(x + 124, y + 11, number, 4.6, true)
      t.call(x + 124, y + 19, "Scale  #{scale_txt}", 3.0)
      t.call(x + 124, y + 25, "Date  #{Time.now.strftime('%Y-%m-%d')}", 3.0)
      t.call(x + 124, y + 31, unit_note.sub('All dimensions in ', 'Dims in '), 2.6)
      s
    end

    def self.table_svg(x, y, title, header, rows, size = 2.1, max_rows = 18)
      rows = rows.first(max_rows)
      all = [header] + rows
      cols = header.size
      widths = (0...cols).map { |c| [all.map { |r| r[c].to_s.length }.max * size * 0.55, 8].max + 3 }
      s = []
      s << %(<text x="#{f(x)}" y="#{f(y - 2)}" font-family="Arial, Helvetica, sans-serif" font-size="#{size + 0.9}" font-weight="bold" fill="#{INK}">#{esc(title)}</text>)
      rh = size * 2.0
      tw = widths.sum
      all.each_with_index do |r, i|
        yy = y + (i * rh)
        s << %(<rect x="#{f(x)}" y="#{f(yy)}" width="#{f(tw)}" height="#{f(rh)}" fill="#{i.zero? ? '#e7e7e7' : '#fff'}" stroke="#{INK}" stroke-width="0.12"/>)
        cx = x
        r.each_with_index do |c, ci|
          s << %(<text x="#{f(cx + 1.2)}" y="#{f(yy + (rh * 0.7))}" font-family="Arial, Helvetica, sans-serif" font-size="#{size}"#{i.zero? ? ' font-weight="bold"' : ''} fill="#{INK}">#{esc(c)}</text>)
          cx += widths[ci]
          s << %(<line x1="#{f(cx)}" y1="#{f(yy)}" x2="#{f(cx)}" y2="#{f(yy + rh)}" stroke="#{INK}" stroke-width="0.08"/>) if ci < cols - 1
        end
      end
      [s, tw, (all.size * rh)]
    end

    # one drawing on its own sheet
    def self.single_svg(room, d, number, paper = [420.0, 297.0])
      w, h = paper
      ex = d.extent
      ew = (ex[2] - ex[0]) / d.k
      eh = (ex[3] - ex[1]) / d.k
      tx = 12 + (((w - 24) - ew) / 2)
      ty = 12 + (((h - 24 - 40) - eh) / 2)
      s = [svg_open(w, h), %(<rect x="10" y="10" width="#{f(w - 20)}" height="#{f(h - 20)}" fill="none" stroke="#{INK}" stroke-width="0.7"/>)]
      s.concat(svg_shapes(d.shapes, d.k, ex[0], ex[3], tx, ty))
      s.concat(title_block(room, number, d.title, "1:#{d.k.round}", w, h))
      s << '</svg>'
      [s.join("\n"), ew, eh]
    end

    # DXF (R12, one polyline per outline, text, lines) in model mm of the view
    def self.dxf(d)
      lay = d.shapes.map { |s| s[:layer] }.uniq.compact
      o = String.new
      add = ->(code, val) { o << "#{code}\n#{val}\n" }
      add.call(0, 'SECTION')
      add.call(2, 'HEADER')
      add.call(9, '$ACADVER')
      add.call(1, 'AC1009')
      add.call(9, '$INSUNITS')
      add.call(70, 4)
      add.call(0, 'ENDSEC')
      add.call(0, 'SECTION')
      add.call(2, 'TABLES')
      add.call(0, 'TABLE')
      add.call(2, 'LAYER')
      add.call(70, lay.size + 1)
      (['0'] + lay).each_with_index do |l, i|
        add.call(0, 'LAYER')
        add.call(2, l)
        add.call(70, 0)
        add.call(62, l.include?('CUT') ? 1 : (l.include?('DIMS') ? 3 : (l.include?('TEXT') ? 2 : 7 + (i % 1))))
        add.call(6, 'CONTINUOUS')
      end
      add.call(0, 'ENDTAB')
      add.call(0, 'ENDSEC')
      add.call(0, 'SECTION')
      add.call(2, 'ENTITIES')
      d.shapes.each do |s|
        case s[:t]
        when :poly
          next if s[:cls] == :hatch

          s[:loops].each do |l|
            add.call(0, 'POLYLINE')
            add.call(8, s[:layer])
            add.call(66, 1)
            add.call(70, 1)
            l.each do |x, y|
              add.call(0, 'VERTEX')
              add.call(8, s[:layer])
              add.call(10, format('%.3f', x))
              add.call(20, format('%.3f', y))
              add.call(30, 0)
            end
            add.call(0, 'SEQEND')
            add.call(8, s[:layer])
          end
        when :line
          add.call(0, 'LINE')
          add.call(8, s[:layer])
          add.call(10, format('%.3f', s[:a][0]))
          add.call(20, format('%.3f', s[:a][1]))
          add.call(30, 0)
          add.call(11, format('%.3f', s[:b][0]))
          add.call(21, format('%.3f', s[:b][1]))
          add.call(31, 0)
        when :circle
          add.call(0, 'CIRCLE')
          add.call(8, s[:layer])
          add.call(10, format('%.3f', s[:c][0]))
          add.call(20, format('%.3f', s[:c][1]))
          add.call(30, 0)
          add.call(40, format('%.3f', s[:r] * d.k))
        when :text
          w = d.tw(s[:text], s[:size]) * d.k
          x, y = s[:at]
          if s[:rot] != 90
            x -= (s[:anchor] == 'middle' ? w / 2 : (s[:anchor] == 'end' ? w : 0))
          else
            y -= w / 2
          end
          add.call(0, 'TEXT')
          add.call(8, s[:layer])
          add.call(10, format('%.3f', x))
          add.call(20, format('%.3f', y))
          add.call(30, 0)
          add.call(40, format('%.3f', s[:size] * d.k))
          add.call(1, s[:text])
          add.call(50, s[:rot].to_i)
        end
      end
      add.call(0, 'ENDSEC')
      add.call(0, 'EOF')
      o
    end

    # PDF / PNG of an SVG with the installed Chrome or Edge in headless mode (their own temporary profile); nil when none is found
    def self.browser = BROWSERS.find { |b| File.file?(b) }

    def self.run_browser(args_list, wait_for, timeout = 90)
      b = browser or return false
      prof = File.join(Dir.tmpdir, "ai_draw_profile_#{Process.pid}_#{rand(1_000_000)}")
      cmd = [b, '--headless=new', '--disable-gpu', '--no-first-run', '--hide-scrollbars', "--user-data-dir=#{prof}"] + args_list
      pid = HiddenSpawn.spawn(*cmd, %i[out err] => File::NULL)
      t = Time.now
      while Time.now - t < timeout
        done = begin
          HiddenSpawn.wait(pid, Process::WNOHANG)
        rescue StandardError
          pid
        end
        break if done
        break if File.file?(wait_for) && File.size(wait_for).positive? && Time.now - t > 2 && (Time.now - File.mtime(wait_for)) > 1.0

        sleep 0.4
      end
      begin
        HiddenSpawn.kill(pid, tree: true)
      rescue StandardError
        nil
      end
      begin
        HiddenSpawn.wait(pid)
      rescue StandardError
        nil
      end
      FileUtils.rm_rf(prof)
      File.file?(wait_for) && File.size(wait_for).positive?
    rescue StandardError
      false
    end

    def self.file_url(path) = "file:///#{File.expand_path(path).tr('\\', '/').gsub(' ', '%20')}"

    def self.svg_to_pdf(svg, pdf, w_mm, h_mm)
      html = pdf.sub(/\.pdf\z/i, '.print.html')
      File.write(html, "<!doctype html><html><head><meta charset=\"utf-8\"><style>@page{size:#{w_mm}mm #{h_mm}mm;margin:0}html,body{margin:0;padding:0}svg{display:block}</style></head><body>#{File.read(svg, encoding: 'utf-8').sub(/\A<\?xml[^>]*>\s*/, '')}</body></html>")
      FileUtils.rm_f(pdf)
      ok = run_browser(['--no-pdf-header-footer', "--print-to-pdf=#{pdf}", file_url(html)], pdf)
      FileUtils.rm_f(html)
      ok
    end

    def self.svg_to_png(svg, png, w_mm, h_mm, scale = 1.0)
      px = [(w_mm * 96 / 25.4 * scale).round, (h_mm * 96 / 25.4 * scale).round]
      html = png.sub(/\.png\z/i, '.shot.html')
      File.write(html, "<!doctype html><html><head><meta charset=\"utf-8\"><style>html,body{margin:0;padding:0;background:#fff}svg{display:block;width:#{px[0]}px;height:#{px[1]}px}</style></head><body>#{File.read(svg, encoding: 'utf-8').sub(/\A<\?xml[^>]*>\s*/, '').sub(/<svg ([^>]*?)width="[^"]*" height="[^"]*"/, '<svg \1')}</body></html>")
      FileUtils.rm_f(png)
      ok = run_browser(["--screenshot=#{png}", "--window-size=#{px[0]},#{px[1]}", '--force-device-scale-factor=1', '--default-background-color=FFFFFFFF', file_url(html)], png)
      FileUtils.rm_f(html)
      ok
    end

    # ------------------------------------------------------------------ SketchUp scenes (section plane + parallel camera)
    # spec: name, kind, point (world mm) and normal of the section plane (nil for none), eye, target, up, height_mm, png
    def self.make_scenes(specs, png: true, png_w: 1600)
      view = model.active_view
      saved_cam = view.camera
      saved_sp = model.entities.active_section_plane
      made = []
      Builder.operation(model, 'Room drawings') do
        (model.active_path || []).size.times { model.close_active } if model.active_path
        specs.each do |s|
          model.entities.grep(Sketchup::SectionPlane).select { |q| q.name == s[:name] }.each(&:erase!)
          sp = nil
          if s[:plane_pt]
            sp = model.entities.add_section_plane([Geom::Point3d.new(*s[:plane_pt].map(&:mm)), Geom::Vector3d.new(*s[:plane_n])])
            sp.name = s[:name]
            sp.set_attribute(DICT, 'type', 'room_drawing')
          end
          model.entities.active_section_plane = sp
          cam = Sketchup::Camera.new(Geom::Point3d.new(*s[:eye].map(&:mm)), Geom::Point3d.new(*s[:target].map(&:mm)), Geom::Vector3d.new(*s[:up]), false)
          cam.height = s[:height_mm].mm
          view.camera = cam
          begin
            ro = model.rendering_options
            ro['DisplaySectionPlanes'] = false
            ro['DisplaySectionCuts'] = true
            ro['SectionCutFilled'] = true
          rescue StandardError
            nil
          end
          pages = model.pages
          pages.erase(pages[s[:name]]) if pages[s[:name]]
          pages.add(s[:name])
          file = nil
          if png && s[:png]
            h = (png_w * s[:height_mm] / s[:width_mm]).round
            begin
              view.write_image(filename: s[:png], width: png_w, height: h, antialias: true, transparent: false)
              file = s[:png] if File.file?(s[:png]) && File.size(s[:png]).positive?
            rescue StandardError
              file = nil
            end
          end
          made << { 'scene' => s[:name], 'png' => file, 'section_plane' => sp ? s[:name] : nil }
        end
        # the plane active before may be one of the room's own planes just erased and made again (a second run): never reactivate a deleted one
        model.entities.active_section_plane = saved_sp&.valid? ? saved_sp : nil
        view.camera = saved_cam
        pg = model.pages[specs.last[:name]]
        model.pages.selected_page = pg if pg
      end
      made
    end

    def self.scene_spec(room, kind, key, view, k_dir, dir, base)
      case kind
      when :plan
        { name: "AI Plan - #{room.label}", plane_pt: [room.cx, room.cy, room.z0 + PLAN_CUT_MM], plane_n: [0, 0, -1],
          eye: [room.cx, room.cy, room.z0 + 8000], target: [room.cx, room.cy, room.z0], up: [0, 1, 0], width_mm: room.x1 - room.x0 + 700, height_mm: room.y1 - room.y0 + 700,
          png: File.join(dir, "#{base}_floor_plan.png") }
      when :rcp
        { name: "AI RCP - #{room.label} (looking up)", plane_pt: [room.cx, room.cy, room.z1 - 300], plane_n: [0, 0, 1],
          eye: [room.cx, room.cy, room.z1 - 6000], target: [room.cx, room.cy, room.z1], up: [0, 1, 0], width_mm: room.x1 - room.x0 + 700, height_mm: room.y1 - room.y0 + 700,
          png: File.join(dir, "#{base}_ceiling_plan.png") }
      when :elevation
        v = DIRS[key]
        near = { 'N' => [room.cx, room.y0 + 1, room.z0], 'S' => [room.cx, room.y1 - 1, room.z0], 'E' => [room.x0 + 1, room.cy, room.z0], 'W' => [room.x1 - 1, room.cy, room.z0] }[key]
        lat = lateral(room, key)
        { name: "AI Elevation - #{room.label} - #{SIDE_NAMES[key]} wall", plane_pt: near, plane_n: v,
          eye: [near[0] - (v[0] * 1500), near[1] - (v[1] * 1500), room.z0 + (room.height / 2)], target: [near[0] + (v[0] * 1500), near[1] + (v[1] * 1500), room.z0 + (room.height / 2)],
          up: [0, 0, 1], width_mm: lat[1] - lat[0], height_mm: room.height, png: File.join(dir, "#{base}_elevation_#{SIDE_NAMES[key].downcase}.png") }
      when :section
        v = DIRS[key]
        at = k_dir
        pt0 = %w[N S].include?(key) ? [room.cx, at, room.z0] : [at, room.cy, room.z0]
        lat = lateral(room, key)
        { name: "AI Section - #{room.label} - looking #{SIDE_NAMES[key]}", plane_pt: pt0, plane_n: v,
          eye: [pt0[0] - (v[0] * 1500), pt0[1] - (v[1] * 1500), room.z0 + (room.height / 2)], target: [pt0[0] + (v[0] * 1500), pt0[1] + (v[1] * 1500), room.z0 + (room.height / 2)],
          up: [0, 0, 1], width_mm: lat[1] - lat[0] + 460, height_mm: room.height + 410, png: File.join(dir, "#{base}_section_#{SIDE_NAMES[key].downcase}.png") }
      end
    end

    # ------------------------------------------------------------------ the actions
    def self.sheet_number(prefix, i) = "#{prefix}-#{100 + i}"

    def self.fit_scale(room, build, paper)
      SCALES.each do |k|
        d = build.call(k)
        ex = d.extent
        return [k, d] if ((ex[2] - ex[0]) / k) <= paper[0] - 30 && ((ex[3] - ex[1]) / k) <= paper[1] - 30 - 40
      end
      [SCALES.last, build.call(SCALES.last)]
    end

    def self.write_drawing(room, d, dir, base, number, args)
      svg, = single_svg(room, d, number)
      files = {}
      files['svg'] = File.join(dir, "#{base}.svg")
      File.write(files['svg'], svg, encoding: 'utf-8')
      if args['dxf'] != false
        files['dxf'] = File.join(dir, "#{base}.dxf")
        File.write(files['dxf'], dxf(d), encoding: 'utf-8')
      end
      files['pdf'] = svg_to_pdf(files['svg'], File.join(dir, "#{base}.pdf"), 420, 297) ? File.join(dir, "#{base}.pdf") : nil if args['pdf']
      files.compact
    end

    def self.geometry_checked(room)
      geo = room_geometry(room)
      raise "No geometry was found around #{room.label}: the house may be empty or hidden" if geo[:faces].empty?

      geo
    end

    def self.cut_at(room, side, args)
      v = DIRS[side]
      given = args['at_mm']
      given = given[side] if given.is_a?(Hash)
      p = args['point_mm']
      base = %w[N S].include?(side) ? (p ? p[1] : room.cy) : (p ? p[0] : room.cx)
      (given || base).to_f
    end

    def self.cache_key(*a) = a.join('|')

    # ---- action: section(s) through the clicked room
    def self.space_section(args, &done)
      fresh!
      room = find_room(args)
      dirs = case (args['direction'] || 'both').to_s.upcase
             when 'BOTH' then %w[N E]
             when 'N', 'E', 'S', 'W' then [(args['direction'] || 'N').to_s.upcase]
             else raise 'direction must be both, N, E, S or W (the direction the section looks)'
             end
      geo = geometry_checked(room)
      dir = out_dir(args, room)
      base = safe(room.label)
      files = []
      specs = []
      dirs.each_with_index do |side, i|
        at = cut_at(room, side, args)
        view = view_section(room, side, at)
        lat = lateral(room, side)
        t = wall_mm(room, %w[N S].include?(side) ? 'W' : 'N')
        win = [lat[0] - t, room.z0 - 205, lat[1] + t, room.z1 + 205]
        shapes = render(geo, view, win, caps: true)
        letter = %w[A B C D][i]
        number = sheet_number('A-3', i + 1)
        k, d = fit_scale(room, ->(kk) { section_drawing(room, shapes, side, at, kk, number, letter) }, [420.0, 297.0])
        name = "#{base}_section_#{SIDE_NAMES[side].downcase}"
        fs = write_drawing(room, d, dir, name, number, args)
        files << { 'side' => side, 'name' => d.title, 'scale' => "1:#{k}", 'cut_at_mm' => at.round, 'files' => fs, 'shapes' => d.shapes.size }
        specs << scene_spec(room, :section, side, view, at, dir, base)
      end
      scenes = args['scenes'] == false ? [] : make_scenes(specs, png: args['png'] != false)
      files.each { |f| f['scene'] = scenes.find { |s| s['scene'].to_s.include?("looking #{SIDE_NAMES[f['side']]}") } }
      done.call(true, "#{files.size} section(s) of #{room.label}: #{files.map { |f| File.basename(f['files']['svg']) }.join(', ')} (folder #{dir})",
                'room' => room_summary(room), 'sections' => files, 'scenes' => scenes, 'dir' => dir)
    end

    # ---- action: the interior elevations of the room's walls
    def self.room_elevations(args, &done)
      fresh!
      room = find_room(args)
      walls = Array(args['walls'] || SIDES).map { |w| w.to_s.upcase[0] }.select { |w| SIDES.include?(w) }
      raise 'walls must be some of N, E, S, W' if walls.empty?

      geo = geometry_checked(room)
      dir = out_dir(args, room)
      base = safe(room.label)
      files = []
      specs = []
      walls.each_with_index do |side, i|
        view = view_elevation(room, side)
        lat = lateral(room, side)
        win = [lat[0], room.z0, lat[1], room.z1]
        shapes = render(geo, view, win)
        number = sheet_number('A-2', SIDES.index(side) + 1)
        k, d = fit_scale(room, ->(kk) { elevation_drawing(room, shapes, side, kk, number) }, [420.0, 297.0])
        name = "#{base}_elevation_#{SIDE_NAMES[side].downcase}"
        fs = write_drawing(room, d, dir, name, number, args)
        files << { 'wall' => side, 'name' => d.title, 'scale' => "1:#{k}", 'files' => fs, 'openings' => openings_of(room).count { |o| o['side'] == side } }
        specs << scene_spec(room, :elevation, side, view, nil, dir, base)
      end
      scenes = args['scenes'] == false ? [] : make_scenes(specs, png: args['png'] != false)
      done.call(true, "#{files.size} elevation(s) of #{room.label}: #{files.map { |f| File.basename(f['files']['svg']) }.join(', ')} (folder #{dir})",
                'room' => room_summary(room), 'elevations' => files, 'scenes' => scenes, 'dir' => dir)
    end

    # ---- action: the reflected ceiling plan (and the dimensioned floor plan with plan: true)
    def self.room_plans(args, which, &done)
      fresh!
      room = find_room(args)
      geo = geometry_checked(room)
      dir = out_dir(args, room)
      base = safe(room.label)
      m = 260.0
      win = [room.x0 - m, room.y0 - m, room.x1 + m, room.y1 + m]
      out = {}
      specs = []
      if which.include?(:rcp)
        shapes = render(geo, view_rcp(room), win, caps: true)
        k, d = fit_scale(room, ->(kk) { rcp_drawing(room, shapes, kk, 'A-102') }, [420.0, 297.0])
        out['ceiling_plan'] = { 'name' => d.title, 'scale' => "1:#{k}", 'files' => write_drawing(room, d, dir, "#{base}_ceiling_plan", 'A-102', args) }
        specs << scene_spec(room, :rcp, nil, nil, nil, dir, base)
      end
      if which.include?(:plan)
        shapes = render(geo, view_plan(room), win, caps: true, plan: true)
        k, d = fit_scale(room, ->(kk) { plan_drawing(room, geo, shapes, kk, 'A-101') }, [420.0, 297.0])
        out['floor_plan'] = { 'name' => d.title, 'scale' => "1:#{k}", 'files' => write_drawing(room, d, dir, "#{base}_floor_plan", 'A-101', args) }
        specs << scene_spec(room, :plan, nil, nil, nil, dir, base)
      end
      scenes = args['scenes'] == false ? [] : make_scenes(specs, png: args['png'] != false)
      done.call(true, "#{out.keys.map { |k| k.tr('_', ' ') }.join(' and ')} of #{room.label} drawn (folder #{dir})", out.merge('room' => room_summary(room), 'scenes' => scenes, 'dir' => dir))
    end

    def self.room_ceiling(args, &done) = room_plans(args, [:rcp, :plan], &done)
    def self.room_plan(args, &done) = room_plans(args, [:plan], &done)

    # ---- action: the whole sheet of the room: plan, ceiling plan, two sections, four elevations, three schedules, title block
    def self.room_sheet(args, &done)
      fresh!
      room = find_room(args)
      geo = geometry_checked(room)
      dir = out_dir(args, room)
      base = safe(room.label)
      m = 260.0
      pwin = [room.x0 - m, room.y0 - m, room.x1 + m, room.y1 + m]
      plan_shapes = render(geo, view_plan(room), pwin, caps: true, plan: true)
      rcp_shapes = render(geo, view_rcp(room), pwin, caps: true)
      secs = %w[N E].map do |side|
        at = cut_at(room, side, args)
        view = view_section(room, side, at)
        lat = lateral(room, side)
        t = wall_mm(room, %w[N S].include?(side) ? 'W' : 'N')
        [side, at, render(geo, view, [lat[0] - t, room.z0 - 205, lat[1] + t, room.z1 + 205], caps: true)]
      end
      elev = SIDES.to_h { |side| [side, render(geo, view_elevation(room, side), [lateral(room, side)[0], room.z0, lateral(room, side)[1], room.z1])] }
      tables = schedule_tables(room)
      w = 841.0
      h = 594.0
      builders = lambda do |kk|
        [plan_drawing(room, geo, plan_shapes, kk, 'A-101'), rcp_drawing(room, rcp_shapes, kk, 'A-102')] +
          secs.each_with_index.map { |(side, at, sh), i| section_drawing(room, sh, side, at, kk, "A-30#{i + 1}", %w[A B][i]) } +
          SIDES.each_with_index.map { |side, i| elevation_drawing(room, elev[side], side, kk, "A-20#{i + 1}") }
      end
      tbl_svg = []
      tbl_h = 0.0
      tw_total = 0.0
      layout = nil
      SCALES.each do |kk|
        ds = builders.call(kk)
        exs = ds.map(&:extent)
        sizes = exs.map { |e| [(e[2] - e[0]) / kk, (e[3] - e[1]) / kk] }
        cw = (w - 36 - (3 * 6)) / 4.0
        next if sizes.any? { |sw, _| sw > cw }

        rh1 = sizes[0..3].map(&:last).max
        rh2 = sizes[4..7].map(&:last).max
        rows = tables.values.map { |_, r| [r.size, 18].min }.max + 1
        sh = (rows * 4.3) + 10
        next if 18 + rh1 + 6 + rh2 + 8 + sh + 14 > h

        layout = [kk, ds, exs, sizes, cw, rh1, rh2, sh]
        break
      end
      raise 'The room is too large for one A1 sheet at 1:200: draw its views separately' unless layout

      kk, ds, exs, _sizes, cw, rh1, rh2, sh = layout
      s = [svg_open(w, h), %(<rect x="10" y="10" width="#{f(w - 20)}" height="#{f(h - 20)}" fill="none" stroke="#{INK}" stroke-width="0.8"/>)]
      cells = (0..3).map { |c| [18 + (c * (cw + 6)), 18] } + (0..3).map { |c| [18 + (c * (cw + 6)), 18 + rh1 + 6] }
      ds.each_with_index do |d, i|
        cx, cy = cells[i]
        ex = exs[i]
        s.concat(svg_shapes(d.shapes, kk, ex[0], ex[3], cx, cy))
        s << %(<text x="#{f(cx)}" y="#{f(cy - 1.5)}" font-family="Arial" font-size="2.4" fill="#555">#{esc(d.number)}</text>)
      end
      ty = 18 + rh1 + 6 + rh2 + 14
      x = 18.0
      tables.each do |title, (hdr, rows)|
        t, tw, = table_svg(x, ty, title == 'finish' ? 'FINISH SCHEDULE' : title == 'openings' ? 'DOOR AND WINDOW SCHEDULE' : 'FURNITURE AND FITTINGS SCHEDULE', hdr, rows)
        s.concat(t)
        x += tw + 8
      end
      s.concat(title_block(room, 'A-001', "#{room.label.upcase} - ROOM DRAWINGS", "1:#{kk}", w, h))
      s << '</svg>'
      files = {}
      files['svg'] = File.join(dir, "#{base}_sheet.svg")
      File.write(files['svg'], s.join("\n"), encoding: 'utf-8')
      files['pdf'] = File.join(dir, "#{base}_sheet.pdf") if args['pdf'] != false && svg_to_pdf(files['svg'], File.join(dir, "#{base}_sheet.pdf"), w.to_i, h.to_i)
      files['png'] = File.join(dir, "#{base}_sheet.png") if args['png'] != false && svg_to_png(files['svg'], File.join(dir, "#{base}_sheet.png"), w, h, 1.0)
      names = ds.each_with_index.map { |d, i| { 'number' => d.number, 'title' => d.title, 'scale' => "1:#{kk}" } }
      done.call(true, "Sheet of #{room.label} at 1:#{kk} (A1): #{names.size} drawings and 3 schedules. #{files['svg']}",
                'room' => room_summary(room), 'files' => files, 'scale' => "1:#{kk}", 'paper' => 'A1 841 x 594 mm', 'drawings' => names,
                'schedules' => tables.transform_values { |(hdr, rows)| { 'header' => hdr, 'rows' => rows } }, 'dir' => dir)
    end
  end

  module Actions
    def self.drawings_rooms(args, &done) = guard(done) { DrawingsAI.list_rooms(args, &done) }
    def self.drawings_space_section(args, &done) = guard(done) { DrawingsAI.space_section(args, &done) }
    def self.drawings_room_elevations(args, &done) = guard(done) { DrawingsAI.room_elevations(args, &done) }
    def self.drawings_room_ceiling(args, &done) = guard(done) { DrawingsAI.room_ceiling(args, &done) }
    def self.drawings_room_plan(args, &done) = guard(done) { DrawingsAI.room_plan(args, &done) }
    def self.drawings_room_sheet(args, &done) = guard(done) { DrawingsAI.room_sheet(args, &done) }
    def self.schedules_finish(args, &done) = guard(done) { DrawingsAI.schedules_finish(args, &done) }
    def self.schedules_doors_windows(args, &done) = guard(done) { DrawingsAI.schedules_doors_windows(args, &done) }
    def self.schedules_furniture(args, &done) = guard(done) { DrawingsAI.schedules_furniture(args, &done) }
  end
end
