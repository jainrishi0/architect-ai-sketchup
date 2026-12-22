require 'json'
autoload :CSV, 'csv' # read on first use, not at every SketchUp start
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
    SCALES = [10, 15, 20, 25, 30, 40, 50, 60, 75, 100, 150, 200, 250, 300, 500, 750, 1000, 1250, 1500, 2000, 2500, 5000, 10_000].freeze # site scales last: a campus or a terrain still fits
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

    # a drawing made to be set on a board at another size says so instead of a scale (room_elevations 'bare')
    def self.nts = @nts
    def self.with_nts(flag)
      before = @nts
      @nts = flag
      yield
    ensure
      @nts = before
    end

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
      def inner = (@inner ||= DrawingsAI.inner_point(outline)) # a point well inside the room: (cx, cy) is on the notch wall of an L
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
        return [r.inner[0], r.inner[1], (r.z0 + r.z1) / 2] if r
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

    # every opening of the room's storey, with its centre
    def self.openings_of_storey(room)
      memo([:ops_storey, room.storey]) do
        house = House.find
        (house ? House.read(house, 'schedule', []) : []).filter_map do |o|
          next unless o['storey'] == room.storey && o['centre']
          next unless phase_style(opening_phase(o))

          o.merge('cx' => o['centre'][0].to_f, 'cy' => o['centre'][1].to_f)
        end
      end
    end

    # the phase of a door or window of the house schedule: that of a phased opening group, wall or partition its centre
    # stands in (an opening in a demolished wall goes with the wall), else none (existing)
    # shortcut: plan position only, not the storey; a phased wall right above or below on another storey would also match
    def self.opening_phase(o)
      return nil unless @phase_view && o['centre']

      x, y = o['centre'].map(&:to_f)
      hit = phase_boxes.find { |b, _| x.between?(b[0] - 50, b[3] + 50) && y.between?(b[1] - 50, b[4] + 50) }
      hit && hit[1]
    end

    # plan boxes of the openings, walls and partitions drawn demolish or new
    def self.phase_boxes
      memo([:phase_boxes]) do
        out = []
        walk = lambda do |ents, tr, parent|
          ents.each do |e|
            next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)

            ph = effective_phase(e, parent)
            if %w[demolish new].include?(ph) && (e.get_attribute(DICT, 'type') == 'opening' || e.layer.name == 'AI Walls' ||
                                                 e.get_attribute(DICT, 'category').to_s =~ /wall|partition/i)
              out << [bounds_mm(e.bounds, tr), ph]
            end
            walk.call(e.is_a?(Sketchup::Group) ? e.entities : e.definition.entities, tr * e.transformation, ph)
          end
        end
        walk.call(model.entities, Geom::Transformation.new, nil)
        out.sort_by { |b, _| (b[3] - b[0]) * (b[4] - b[1]) } # the smallest box first: an opening's own mark beats its wall's
      end
    end

    def self.openings_calc(room)
      house = House.find
      return [] unless house

      House.read(house, 'schedule', []).filter_map do |o|
        next unless o['storey'] == room.storey && o['centre']
        next unless phase_style(opening_phase(o)) # an opening the drawing's phase leaves out is neither drawn nor tagged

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
    Face3 = Struct.new(:outer, :holes, :n, :rgb, :alpha, :cls, :owner, :cull, :name, :mat, :cat, :soft, :parts, :hint, :near, :phase) # hint: names and tags of the groups it sits in (for its hatch); near: the name and tag of its own group and its own tag; soft: keys of its soft/smooth edges; parts: the facets a merged patch was made of (cut exactly)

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

    # a tag and every tag folder it sits in (SketchUp 2021+) are visible
    def self.tag_visible?(layer)
      return false unless layer.visible?

      f = layer.respond_to?(:folder) ? layer.folder : nil
      while f
        return false unless f.visible?

        f = f.respond_to?(:folder) ? f.folder : nil
      end
      true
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
            next if e.hidden? || !tag_visible?(e.layer)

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
            soft = nil
            if outer.size <= 4 && holes.empty? # a facet of a curved surface (soft or smooth edges): simplify joins the facets
              soft = e.edges.select { |ed| ed.soft? || ed.smooth? }.map { |ed| mesh_key(pt(ed.start.position, tr), pt(ed.end.position, tr)) }
              soft = nil if soft.empty?
            end
            tag = e.layer.name == 'Layer0' ? '' : e.layer.name
            out[:faces] << Face3.new(outer, holes, n, rgb, m ? m.alpha : 1.0, ctx[:cls] || :other, ctx[:owner], ctx[:cull], ctx[:name],
                                     m && (m.display_name || m.name), ctx[:cat], soft, nil, "#{ctx[:hint]} #{tag}", "#{ctx[:near]} #{tag}", ctx[:phase])
          when Sketchup::Edge
            out[:symbols] << [pt(e.start.position, tr), pt(e.end.position, tr), ctx[:phase]] if ctx[:sym] && !e.hidden?
          when Sketchup::Group, Sketchup::ComponentInstance
            sym = ctx[:sym] || e.layer.name == Builder::PLAN_SYMBOLS
            next if !sym && (e.hidden? || !tag_visible?(e.layer))

            t = tr * e.transformation
            next if region && !hit?(e.bounds, tr, region)

            ty = e.get_attribute(DICT, 'type')
            c = ctx.merge(sym: sym, owner: (counter += 1), flip: det3(t).negative?)
            c[:phase] = effective_phase(e, ctx[:phase]) # a renovation phase holds for everything inside
            # the words that say what it is: its name, its component's name and its tag, with those of the groups around it
            nm = [e.name, (e.definition.name if e.is_a?(Sketchup::ComponentInstance)), (e.layer.name unless e.layer.name == 'Layer0')]
            # (a house or a storey is no material: a storey called "Ground" made every wall in it earth fill; a room's
            # name, "Stone terrace", may well be one)
            c[:hint] = %w[house storey].include?(ty) ? ctx[:hint].to_s : ([ctx[:hint]] + nm).compact.reject(&:empty?).join(' ')
            c[:near] = nm.compact.reject(&:empty?).join(' ')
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
    SOFT_COS = Math.cos(45 * Math::PI / 180)
    MAX_PATCH = 64 # facets in one patch: a whole terrain or vault as one polygon would break the depth order

    def self.mesh_key(a, b) = [a.map { |v| (v * 10).round }, b.map { |v| (v * 10).round }].sort.hash # one Integer per edge: light on big meshes

    # Mesh faces (triangles and small quads of furniture, decor, lights) that touch, share a material colour and lean less than
    # 20 degrees from the first face of the patch become ONE polygon: its outline is the boundary of the patch. So the drawing
    # keeps the edges between differently facing faces and the open edges, and loses the triangulation diagonals.
    # Facets of any curved surface (a column, a vault, terrain: faces joined by soft or smooth edges) join the same way across
    # those edges, up to 45 degrees from the first facet, so a cylinder shows a few lines and not one per segment.
    def self.simplify(faces)
      furn = %i[furniture decor lighting]
      keep, mesh = faces.partition { |f| !(f.outer.size <= 4 && f.holes.empty? && (furn.include?(f.cls) || f.soft)) }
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
          size = 1
          until queue.empty? || size >= MAX_PATCH
            t = list[queue.pop]
            t.outer.each_with_index do |a, j|
              edges[[key.call(a), key.call(t.outer[(j + 1) % t.outer.size])].sort].each do |q|
                next if group[q]

                o = list[q]
                ek = [key.call(a), key.call(t.outer[(j + 1) % t.outer.size])].sort.hash
                along_soft = t.soft&.include?(ek) && o.soft&.include?(ek)
                next unless (along_soft ? dot(o.n, list[i].n) > SOFT_COS : furn.include?(o.cls) && furn.include?(t.cls) && dot(o.n, list[i].n) > MERGE_COS) &&
                            o.mat == list[i].mat && o.rgb == list[i].rgb && (o.alpha - list[i].alpha).abs < 0.05

                break if size >= MAX_PATCH

                group[q] = gid
                queue << q
                size += 1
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
          # its soft boundary: seams to the next patch of the same curved surface, drawn only where they are an outline
          seams = cnt.select { |k, c| c == 1 && ids.any? { |i| list[i].soft&.include?(k.hash) } }.keys.map(&:hash)
          keep << Face3.new(loops[0], loops[1..], f0.n, f0.rgb, f0.alpha, f0.cls, f0.owner, f0.cull, f0.name, f0.mat, f0.cat, seams.empty? ? nil : seams,
                            ids.map { |i| list[i] }, f0.hint, f0.near, f0.phase)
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

    # Closed loops from segments whose ends meet (within 1/res mm). Chains that never close (a single-face wall, a gap in
    # loose geometry) are added to `open` as polylines when it is given, so a cut through them still shows.
    def self.chain(segs, res: 20, open: nil)
      # an end within 1/res mm of one already seen is that point (neighbouring grid cells searched, so no rounding edge splits it)
      tol2 = (1.0 / res)**2
      cells = Hash.new { |h, k| h[k] = [] }
      ids = {}
      n = 0
      key = lambda do |p|
        ids[p] ||= begin
          c = p.map { |v| (v * res).floor }
          near = c.map { |x| [x - 1, x, x + 1] }.then { |a| a[0].product(*a[1..]) }
          hit = near.lazy.flat_map { |k| cells.fetch(k, []) }.find { |q, _| q.zip(p).sum { |x, y| (x - y)**2 } <= tol2 }
          hit ? hit[1] : (cells[c] << [p, n += 1]) && n
        end
      end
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
        if cur == start && pts.size >= 4
          loops << pts[0...-1]
        elsif open && !(cur == start && pts.size <= 3) # a stub under the tolerance (a cut through a vertex) is no line
          open << pts
        end
      end
      loops
    end

    # Hidden surfaces by depth order (far to near), cut faces filled on top. Returns drawing shapes in model mm of the view.
    # ---- renovation phases
    # A group or component tagged with a phase (phase_set: existing, demolish, new; untagged is existing) is drawn as
    # the drawing's phase asks (drawings_* and model_* actions, phase = existing | demolition | proposed): existing, the
    # building before the work (new work left out); demolition, what is removed dashed on -DEMO layers over what stays;
    # proposed, the building after it (removals left out), new work heavier on -NEW layers. No phase: everything, as is.
    PHASE_VIEWS = { 'existing' => { 'existing' => :plain, 'demolish' => :plain },
                    'demolition' => { 'existing' => :plain, 'demolish' => :demo },
                    'proposed' => { 'existing' => :plain, 'new' => :new } }.freeze
    PHASES = %w[existing demolish new].freeze

    def self.phase_view = @phase_view

    def self.with_phase(view)
      v = view.to_s.strip.downcase
      raise "phase must be one of #{PHASE_VIEWS.keys.join(', ')} (or none)" unless v.empty? || PHASE_VIEWS.key?(v)

      before = @phase_view
      @phase_view = v.empty? ? nil : v
      yield
    ensure
      @phase_view = before
    end

    # each face's look in the drawing's phase: :plain, :demo, :new, or nil (not drawn)
    def self.phase_style(face_phase, view = @phase_view)
      return :plain unless view

      PHASE_VIEWS[view][PHASES.include?(face_phase) ? face_phase : 'existing']
    end

    def self.render(geo, view, win, caps: false, plan: false)
      return render_plain(geo, view, win, caps: caps, plan: plan) unless @phase_view

      # one pass over everything drawn, so what is in front hides what is behind across phases; each shape keeps its
      # face's phase (:ph) and is restyled by it
      faces = geo[:faces].select { |f| phase_style(f.phase) }
      syms = geo[:symbols].select { |s| phase_style(s[2]) }
      render_plain(geo.merge(faces: faces, symbols: syms), view, win, caps: caps, plan: plan).map do |sh|
        style = phase_style(sh.delete(:ph))
        style == :plain ? sh : phase_look(sh, style)
      end
    end

    # the phase a group or component is drawn in: a demolished or new group holds for everything inside it, otherwise
    # the piece's own mark, otherwise its parent's
    def self.effective_phase(e, parent)
      return parent if %w[demolish new].include?(parent)

      e.get_attribute(DICT, 'phase') || parent
    end

    # what is removed: outlines only, grey and dashed; what is new: heavier. Each on its own CAD layer.
    def self.phase_look(sh, style)
      sh = sh.merge(layer: "#{sh[:layer]}-#{style == :demo ? 'DEMO' : 'NEW'}")
      if style == :demo
        return sh.merge(color: '#6a6a6a', dash: '1.6 0.9') if sh[:t] == :line

        return sh.merge(fill: nil, stroke: '#6a6a6a', sw: [sh[:sw].to_f, 0.18].max, dash: '1.6 0.9', pattern: nil, hatch: nil, cls: :demo) if sh[:t] == :poly
      end
      sh[:sw] ? sh.merge(sw: sh[:sw].to_f * 1.6) : sh
    end

    def self.render_plain(geo, view, win, caps: false, plan: false)
      v = view[:v]
      items = []
      segs = Hash.new { |h, k| h[k] = [] }
      owner_cls = {}
      owner_hatch = {}
      owner_ph = {}
      boxes = nil
      # a merged patch facing both towards and away from the view (a column at its silhouette) is drawn facet by facet
      faces = geo[:faces].flat_map do |f|
        next [f] unless f.parts

        cs = f.parts.map { |g| dot(g.n, v) }
        cs.all? { |c| c < -0.003 } || cs.all? { |c| c > 0.01 } ? [f] : f.parts
      end
      faces.each do |f|
        cosv = dot(f.n, v)
        if caps
          (f.parts || [f]).each do |g| # a merged patch is cut facet by facet: a curved wall cuts as its arc, not a chord
            ds = g.outer.map { |p| dot(p, v) - view[:d0] }
            next unless ds.any? { |d| d > 0 } && ds.any? { |d| d <= 0 }

            dir = cross(v, g.n)
            next unless dot(dir, dir) > 1e-6

            pts = []
            ([g.outer] + g.holes).each do |l|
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
            owner_ph[f.owner] ||= f.phase
            owner_hatch[f.owner] ||= hatch_pick(f.cls, [f.mat, f.name, f.hint, f.cat])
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
      # a soft edge (between facets or patches of one curved surface) is an outline only where one side faces the view
      front = Hash.new(0)
      items.each { |_, f, _, cosv| f.soft&.each { |k| front[k] += 1 } if cosv < -0.003 }
      items.sort_by { |d, _, _, _| -d }.each do |_, f, flat, cosv|
        base = f.rgb || TINT[f.cls] || TINT[:other]
        mix = f.cls == :wall || f.cls == :structure ? 0.55 : 0.45
        lum = base.sum / 3.0
        mix = [mix, (190 - lum) / (255 - lum)].max if lum < 190 # a dark material stays a light tone: lines and joints must read
        shade = 0.9 + (0.1 * cosv.abs)
        col = base.map { |c| ((((c + ((255 - c) * mix)) * shade) / 8.0).round * 8).clamp(0, 255) } # steps of 8: equal neighbours merge into one path
        fill = format('#%02x%02x%02x', *col)
        heavy = f.cls == :wall || f.cls == :structure ? 0.18 : 0.12
        tri = f.outer.size == 3 && (f.cls == :furniture || f.cls == :decor)
        op = f.alpha.to_f < 0.99 ? [f.alpha.to_f, 0.35].max : 1.0
        # a wall face square to an elevation or section shows its material's joints (brick courses, stone, cladding)
        surf = !plan && cosv < -0.9 && f.cls != :lighting ? surface_for("#{f.mat} #{f.hint} #{f.name} #{f.cat}") : nil
        if f.soft
          # painted in its own colour (the DXF then keeps only edges no other such face shares), outlined in the SVG
          # by its hard edges and the soft ones on the silhouette
          creases = []
          shapes << { t: :poly, loops: flat, fill: fill, stroke: fill, sw: 0.05, op: op, layer: LAYERS[f.cls] || 'A-OTHER', cls: f.cls, creases: creases, ph: f.phase }
          ([f.outer] + f.holes).each do |l|
            l.each_with_index do |a, j|
              b = l[(j + 1) % l.size]
              k = mesh_key(a, b)
              next if f.soft.include?(k) && front[k] > 1

              seg = clip_depth(a, b, v, view[:d0], view[:d1])
              seg &&= clip_seg(proj(seg[0], view), proj(seg[1], view), win)
              next unless seg

              creases << seg # the DXF takes it from the face, with hidden lines removed
              shapes << { t: :line, a: seg[0], b: seg[1], sw: heavy, color: INK, dash: nil, layer: LAYERS[f.cls] || 'A-OTHER', svg_only: true, ph: f.phase }
            end
          end
        else
          shapes << { t: :poly, loops: flat, fill: fill, stroke: tri ? fill : INK, sw: tri ? 0.05 : heavy, op: op, layer: LAYERS[f.cls] || 'A-OTHER', cls: f.cls, pattern: surf, ph: f.phase }.compact
        end
        next unless plan && f.cls == :floorfin && cosv.abs > 0.9

        pat = floor_pattern(f.mat.to_s)
        shapes << { t: :poly, loops: flat, fill: "url(##{pat})", stroke: nil, sw: 0, op: 1.0, layer: 'A-FLOOR', cls: :hatch, ph: f.phase } if pat
      end
      order = %i[structure wall floorfin ceiling wallfin trim furniture decor lighting opening other]
      segs.sort_by { |o, _| order.index(owner_cls[o]) || 99 }.each do |o, sg|
        cls = owner_cls[o]
        open = []
        loops = chain(sg, res: 2, open: open).filter_map { |l| clip_rect(l, win) } # ends within 0.5 mm meet: loose models leave gaps
        open.each do |pl| # a cut that never closes: drawn as a heavy cut line, not dropped
          pl.each_cons(2) do |a, b|
            seg = clip_seg(a, b, win)
            shapes << { t: :line, a: seg[0], b: seg[1], sw: 0.5, color: '#000000', dash: nil, layer: "#{LAYERS[cls] || 'A-OTHER'}-CUT", ph: owner_ph[o] } if seg
          end
        end
        next if loops.empty?

        layer = "#{LAYERS[cls] || 'A-OTHER'}-CUT"
        if %i[furniture decor lighting opening].include?(cls) && [nil, 'none'].include?(owner_hatch[o]) # nothing says what it is made of: a light tone
          shapes << { t: :poly, loops: loops, fill: CAP[cls][0], stroke: '#000000', sw: 0.3, op: 1.0, layer: layer, cls: :cap, ph: owner_ph[o] }
          next
        end

        # walls, structure and any other cut element: white with its material's hatch (drawn by the writers at the sheet's
        # scale), a heavy outline for what carries load or encloses
        key = owner_hatch[o] || 'none'
        if key == 'none' && cls == :other
          boxes ||= geo[:faces].each_with_object({}) do |g, h|
            b = (h[g.owner] ||= [Float::INFINITY, Float::INFINITY, Float::INFINITY, -Float::INFINITY, -Float::INFINITY, -Float::INFINITY])
            g.outer.each { |p| 3.times { |i| b[i] = p[i] if p[i] < b[i]; b[i + 3] = p[i] if p[i] > b[i + 3] } }
          end
          key = structural_guess(boxes[o])
        end
        heavy = %i[wall structure].include?(cls) || %w[rcc pcc brick block stone].include?(key)
        fill = HATCHES[key][:fill] || (key == 'none' ? '#d6d6d6' : '#ffffff')
        shapes << { t: :poly, loops: loops, fill: fill, stroke: '#000000', sw: heavy ? 0.5 : 0.3, op: 1.0, layer: layer, cls: :cap, hatch: key, ph: owner_ph[o] }
      end
      if plan
        geo[:symbols].each do |a, b, ph|
          next unless a[2] > view[:zmin] && a[2] < view[:zmax]

          seg = clip_seg([a[0], a[1]], [b[0], b[1]], win)
          shapes << { t: :line, a: seg[0], b: seg[1], sw: 0.13, color: '#444444', dash: nil, layer: 'A-DOOR-SWING', ph: ph } if seg
        end
      end
      shapes
    end

    # the part of a 3D segment with d0 <= p.v <= d1 (between the cut and the far plane of the view), or nil
    def self.clip_depth(a, b, v, d0, d1)
      da = dot(a, v)
      db = dot(b, v)
      t0 = 0.0
      t1 = 1.0
      [[da - d0, db - d0], [d1 - da, d1 - db]].each do |fa, fb| # keep where f >= 0
        next if fa >= 0 && fb >= 0
        return nil if fa < 0 && fb < 0

        t = fa / (fa - fb)
        fa < 0 ? t0 = [t0, t].max : t1 = [t1, t].min
      end
      t1 - t0 > 1e-9 ? [lerp3(a, b, t0), lerp3(a, b, t1)] : nil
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
        ph = { 'existing' => 'Existing', 'demolition' => 'Demolition: removed work dashed', 'proposed' => 'Proposed: new work heavy' }[DrawingsAI.phase_view]
        text([cx, y_base - (9.2 * @k)], "#{@sub}   #{DrawingsAI.nts ? 'Not to scale' : "Scale 1:#{@k.round}"}#{ph ? "   #{ph}" : ''}", size: 2.2, layer: 'A-TEXT')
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

        next unless phase_style(effective_phase(e, room.zone.get_attribute(DICT, 'phase'))) # a piece the drawing's phase leaves out is not named or scheduled either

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

        a = face_area_in(f.outer, f.holes, f.n, room.outline) / 1e6 # its part on this room's side, less its own doors and windows there
        next unless a > 1e-6

        m = matname(f.mat || 'unfinished')
        by[m] += a
        wx = -f.n[0] # the face looks into the room: its wall lies the other way (a face running on past a partition has its middle on the next wall's line)
        wy = -f.n[1]
        side = if wy > 0.9 then 'N' elsif wy < -0.9 then 'S' elsif wx > 0.9 then 'E' elsif wx < -0.9 then 'W' end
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
      d = File.join(d, @phase_view) if @phase_view && !args['dir_exact'] # an existing and a proposed plan of one room never overwrite each other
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
        next unless o['centre'] && phase_style(opening_phase(o))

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

    # ---- wall by wall
    # A room that is not a rectangle on the N/E/S/W axes (an L, a bay, a splayed wall) has more than four walls, and no
    # compass view shows a slanted one true to size. Here every wall of the outline is seen square-on from inside the
    # room. Plain geometry on [x, y] mm, checked without SketchUp by tools/test_wall_elevations.rb.
    WALL_MIN_MM = 300.0 # a shorter edge is a return, a nib or a jog: part of the wall it interrupts
    COMPASS_REACH_MM = 1000.0 # a corner, or a stretch of the bounding box outside the room, further than this inside the box is a notch
    CURVE_FACET_MM = 1500.0 # facets shorter than this, each turning less than CURVE_TURN_DEG, three or more: one curved wall
    CURVE_TURN_DEG = 25.0
    CURVE_MAX_DEG = 180.0 # an arc spans at most a half round (its bends and one facet's own): a round room is two curved walls
    BEARINGS = %w[N NE E SE S SW W NW].freeze

    # the outline counter-clockwise, without repeated points (a closed ring's last point, a doubled corner) and without
    # points on a straight run (one point goes at a time, each checked against the neighbours it then has); it keeps its
    # own start, so a wall's number does not change when a corner moves a fraction of a millimetre
    def self.clean_outline(outline)
      o = outline.map { |p| [p[0].to_f, p[1].to_f] }
      o = o.each_with_index.reject { |p, i| o.size > 1 && Math.hypot(p[0] - o[i - 1][0], p[1] - o[i - 1][1]) < 1.0 }.map(&:first)
      while o.size > 3
        i = o.each_index.find do |j|
          a = o[j - 1]
          b = o[(j + 1) % o.size]
          (((o[j][0] - a[0]) * (b[1] - a[1])) - ((o[j][1] - a[1]) * (b[0] - a[0]))).abs < [Math.hypot(b[0] - a[0], b[1] - a[1]), 1e-6].max
        end
        break unless i

        o.delete_at(i)
      end
      o.reverse! if (0.5 * o.each_with_index.sum { |a, i| (b = o[(i + 1) % o.size]) && ((a[0] * b[1]) - (b[0] * a[1])) }).negative?
      o
    end

    # Can four compass views show the room? Yes when every wall is on an axis and nothing of the room's bounding box
    # that is not room lies deep inside the box: nibs, columns, jogs and a wardrobe recess pass; an L does not, a thin
    # one (a corridor's) neither, whose notch corner is close to the box's sides but whose notch is not.
    def self.compass_room?(outline)
      o = clean_outline(outline)
      xs = o.map(&:first).minmax
      ys = o.map(&:last).minmax
      deep = ->(x, y) { [x - xs[0], xs[1] - x, y - ys[0], ys[1] - y].min > COMPASS_REACH_MM }
      axes = o.each_with_index.all? do |a, i|
        b = o[(i + 1) % o.size]
        dx = (a[0] - b[0]).abs
        dy = (a[1] - b[1]).abs
        (Math.hypot(dx, dy) < WALL_MIN_MM || [dx, dy].min < (0.02 * [dx, dy].max) + 1) && !deep.call(a[0], a[1])
      end
      n = 32
      axes && (1...n).to_a.product((1...n).to_a).none? do |i, j|
        x = xs[0] + ((xs[1] - xs[0]) * i / n.to_f)
        y = ys[0] + ((ys[1] - ys[0]) * j / n.to_f)
        deep.call(x, y) && !inside_outline?(x, y, o)
      end
    end

    # The walls of an outline in its own order, numbered from 1. Pieces of one wall either side of a nib, a column or a
    # jog (parallel, less than WALL_MIN_MM from the first piece's plane) are one wall, on the plane of its longest piece;
    # a run of short facets that turn a little each (a round room, a curved bay) is one curved wall, drawn on its chord.
    # Each wall: ends a and b (the room on the left going a to b), len, v (unit, out of the room through the wall), the
    # compass word of v, back (how far a piece of it lies behind its plane), curved, and strips [[t0, t1, depth], ...]
    # along a to b: how far the room reaches back from each stretch of the wall, so the view never looks past a notch
    # or a slanted wall into the next room.
    def self.walls_of(outline)
      o = clean_outline(outline)
      runs = []
      o.each_with_index do |a, i|
        b = o[(i + 1) % o.size]
        len = Math.hypot(b[0] - a[0], b[1] - a[1])
        next if len < WALL_MIN_MM

        e = { a: a, b: b, len: len, v: [(b[1] - a[1]) / len, (a[0] - b[0]) / len, 0.0] }
        same_wall?(runs.last, e) ? runs.last << e : runs << [e]
      end
      runs.last.concat(runs.shift) if runs.size > 1 && same_wall?(runs.last, runs.first.first) && runs.first.all? { |e| on_plane?(runs.last.first, e) }
      curves(runs).each_with_index.map do |parts, i|
        curved = parts.any? { |e| ((e[:v][0] * parts[0][:v][0]) + (e[:v][1] * parts[0][:v][1])) < 0.9995 }
        if curved # drawn on its chord (curves() keeps a curve under CURVE_MAX_DEG, so the chord has a length and a side)
          a0 = parts.first[:a]
          b0 = parts.last[:b]
          l = [Math.hypot(b0[0] - a0[0], b0[1] - a0[1]), 1e-6].max
          ref = { a: a0, v: [(b0[1] - a0[1]) / l, (a0[0] - b0[0]) / l, 0.0] }
        else
          ref = parts.max_by { |e| e[:len] }
        end
        v = ref[:v]
        off = ->(p) { ((p[0] - ref[:a][0]) * v[0]) + ((p[1] - ref[:a][1]) * v[1]) }
        a, b = [parts.first[:a], parts.last[:b]].map { |p| [p[0] - (v[0] * off.call(p)), p[1] - (v[1] * off.call(p))] }
        w = { n: i + 1, a: a, b: b, len: Math.hypot(b[0] - a[0], b[1] - a[1]), v: v, bearing: BEARINGS[((Math.atan2(v[0], v[1]) * 4 / Math::PI).round) % 8],
              back: [parts.flat_map { |e| [off.call(e[:a]), off.call(e[:b])] }.max, 0.0].max, curved: curved,
              front: [-parts.flat_map { |e| [off.call(e[:a]), off.call(e[:b])] }.min, 0.0].max } # how far a piece stands before its plane
        w[:strips] = wall_strips(o, w)
        w[:depth] = w[:strips].map(&:last).max
        w
      end
    end

    # one wall goes on: parallel to the run, its plane within WALL_MIN_MM of the run's first piece (steps do not add up
    # to a wall that wanders off), starting near where the last piece ended
    def self.same_wall?(run, e)
      l = run&.last or return false
      ((l[:v][0] * e[:v][0]) + (l[:v][1] * e[:v][1])) > 0.9995 && on_plane?(run.first, e) && Math.hypot(e[:a][0] - l[:b][0], e[:a][1] - l[:b][1]) < 3 * WALL_MIN_MM
    end

    # e is parallel to f and its plane within WALL_MIN_MM of f's
    def self.on_plane?(f, e)
      ((f[:v][0] * e[:v][0]) + (f[:v][1] * e[:v][1])) > 0.9995 && (((e[:a][0] - f[:a][0]) * f[:v][0]) + ((e[:a][1] - f[:a][1]) * f[:v][1])).abs < WALL_MIN_MM
    end

    # runs of three or more short single-edge walls that each turn a little the same way become one run (a curved wall),
    # turning CURVE_MAX_DEG at most; a curve running across the outline's start is joined up as walls are
    def self.curves(runs)
      bend = ->(p, q) { Math.atan2((p[:v][0] * q[:v][1]) - (p[:v][1] * q[:v][0]), (p[:v][0] * q[:v][0]) + (p[:v][1] * q[:v][1])) * 180 / Math::PI }
      fits = lambda do |g, e| # e carries the curve g on
        t = bend.call(g[:parts].last, e)
        t.abs.between?(0.5, CURVE_TURN_DEG) && (g[:sign].nil? || (t <=> 0) == g[:sign]) && g[:turn] + (2 * t.abs) <= CURVE_MAX_DEG + 1e-6
      end
      groups = []
      runs.each do |r|
        g = groups.last
        facet = r.size == 1 && r[0][:len] < CURVE_FACET_MM
        if g && g[:facet] && facet && fits.call(g, r[0])
          t = bend.call(g[:parts].last, r[0])
          g[:parts] << r[0]
          g[:sign] = t <=> 0
          g[:turn] += t.abs
        else
          groups << { parts: r, facet: facet, sign: nil, turn: 0.0 }
        end
      end
      first = groups.first
      last = groups.last
      if groups.size > 1 && first[:facet] && last[:facet] && fits.call(last, first[:parts][0])
        whole = last[:parts] + first[:parts]
        turn = whole.each_cons(2).sum { |p, q| bend.call(p, q).abs }
        signs = whole.each_cons(2).map { |p, q| bend.call(p, q) <=> 0 }.uniq
        if turn + (turn / (whole.size - 1)) <= CURVE_MAX_DEG + 1e-6 && signs.size == 1 && whole.each_cons(2).all? { |p, q| bend.call(p, q).abs.between?(0.5, CURVE_TURN_DEG) }
          last[:parts] = whole
          groups.shift
        end
      end
      groups.flat_map { |g| g[:facet] && g[:parts].size < 3 ? g[:parts].map { |e| [e] } : [g[:parts]] }
    end

    # the stretches of a wall between the corners of the room that stand before it, each with the room's depth there: a
    # stretch whose depth changes along it (a slanted wall opposite) is halved until it does not, and keeps its least
    def self.wall_strips(o, w)
      ex = (w[:b][0] - w[:a][0]) / w[:len]
      ey = (w[:b][1] - w[:a][1]) / w[:len]
      ts = ([0.0, w[:len]] + o.map { |p| ((p[0] - w[:a][0]) * ex) + ((p[1] - w[:a][1]) * ey) }.select { |t| t > 1.0 && t < w[:len] - 1.0 }).sort
      ts = ts.each_with_object([]) { |t, out| out << t if out.empty? || t - out.last > 1.0 }
      at = ->(t) { wall_depth(o, [w[:a][0] + (ex * t), w[:a][1] + (ey * t)], w[:v]) }
      strips = []
      split = lambda do |t0, t1, level|
        ds = [0.001, 0.25, 0.5, 0.75, 0.999].map { |f| at.call(t0 + ((t1 - t0) * f)) }
        if ds.max - ds.min > 300 && t1 - t0 > 400 && level < 3
          m = (t0 + t1) / 2.0
          split.call(t0, m, level + 1)
          split.call(m, t1, level + 1)
        else
          strips << [t0, t1, ds.min]
        end
      end
      ts.each_cons(2) { |t0, t1| split.call(t0, t1, 0) }
      strips.each_with_object([]) do |s, out| # each strip is one render: neighbours within 300 of each other are one, at the lesser depth
        if out.any? && (out.last[2] - s[2]).abs < 300.0
          out.last[1] = s[1]
          out.last[2] = [out.last[2], s[2]].min
        else
          out << s.dup
        end
      end
    end

    # how far the room reaches back from a point of a wall's plane: a sight line from 1 mm outside the plane, along -v,
    # leaves the room at its far side. The start is in the room (a recess, a curved bay behind the plane) or not (the
    # wall itself, a nib or a column before it, a thin fin wall): the first crossing or the second.
    def self.wall_depth(o, p, v)
      px = p[0] + v[0]
      py = p[1] + v[1]
      hits = o.each_with_index.filter_map do |c, i|
        e = o[(i + 1) % o.size]
        ex = e[0] - c[0]
        ey = e[1] - c[1]
        den = (ex * v[1]) - (ey * v[0])
        next if den.abs < 1e-9

        s = (((c[1] - py) * ex) - ((c[0] - px) * ey)) / -den
        u = (((c[0] - px) * v[1]) - ((c[1] - py) * v[0])) / -den
        s if s > 1e-6 && u >= 0.0 && u < 1.0 # (a corner counts once)
      end.sort
      k = inside_outline?(px, py, o) ? 0 : 1
      hits.size <= k ? 0.0 : hits[k] - 1.0
    end

    # is a plan point (an opening's centre, on its wall's centre line) in this wall, within tol of its room face
    def self.on_wall?(w, x, y, tol)
      dx = x - w[:a][0]
      dy = y - w[:a][1]
      along = ((dx * (w[:b][0] - w[:a][0])) + (dy * (w[:b][1] - w[:a][1]))) / w[:len]
      along.between?(-60.0, w[:len] + 60.0) && ((dx * w[:v][0]) + (dy * w[:v][1])).between?(-tol - w[:front].to_f, tol + w[:back])
    end

    # looking square at one wall from inside: thick = how far past the room face the view reaches (the wall itself);
    # from t0 to t1 along the wall (default all of it), as deep as `depth`
    def self.view_wall(w, thick, t0 = 0.0, t1 = w[:len], depth = w[:depth])
      dw = (w[:a][0] * w[:v][0]) + (w[:a][1] * w[:v][1])
      r = [w[:v][1], -w[:v][0], 0.0]
      us = [t0, t1].map { |t| ((w[:a][0] + ((w[:b][0] - w[:a][0]) * t / w[:len])) * r[0]) + ((w[:a][1] + ((w[:b][1] - w[:a][1]) * t / w[:len])) * r[1]) }.minmax
      { v: w[:v], up: [0.0, 0.0, 1.0], right: r, d0: dw - depth + 1.0, d1: dw + thick + w[:back] + 5, lat: us }
    end

    # the key plan in paper mm, fitted in a box, north up: the whole outline as [[a, b], ...] and each wall as [a, b, this wall?, number]
    def self.key_plan(outline, walls, n, box)
      o = clean_outline(outline)
      xs = o.map(&:first).minmax
      ys = o.map(&:last).minmax
      s = box / [xs[1] - xs[0], ys[1] - ys[0], 1.0].max
      to = ->(p) { [(p[0] - xs[0]) * s, (p[1] - ys[0]) * s] }
      { outline: o.each_with_index.map { |p, i| [to.call(p), to.call(o[(i + 1) % o.size])] }, walls: walls.map { |w| [to.call(w[:a]), to.call(w[:b]), w[:n] == n, w[:n]] } }
    end

    # The room sheet's drawings set out in rows, in their order, each as wide as it is: sizes [[w, h], ...] in paper mm,
    # `width` to fill, `gap` between. A row breaks when the next drawing does not fit. nil when one is wider than the
    # sheet. Rows: { y:, h:, cells: [[index, x], ...] }.
    def self.sheet_rows(sizes, width, gap)
      return nil if sizes.any? { |sw, _| sw > width }

      rows = []
      sizes.each_with_index do |(sw, sh), i|
        r = rows.last
        x = r ? r[:cells].last[1] + sizes[r[:cells].last[0]][0] + gap : 0.0
        if r && x + sw <= width
          r[:cells] << [i, x]
          r[:h] = [r[:h], sh].max
        else
          rows << { y: r ? r[:y] + r[:h] + gap : 0.0, h: sh, cells: [[i, 0.0]] }
        end
      end
      rows.each_cons(2) { |a, b| b[:y] = a[:y] + a[:h] + gap } # a row's height is only known once it is full
      rows
    end

    def self.inside_outline?(x, y, o)
      c = false
      o.each_with_index do |a, i|
        b = o[(i + 1) % o.size]
        c = !c if (a[1] > y) != (b[1] > y) && x < ((b[0] - a[0]) * (y - a[1]) / (b[1] - a[1])) + a[0]
      end
      c
    end

    def self.edge_distance(x, y, o)
      o.each_with_index.map do |a, i|
        b = o[(i + 1) % o.size]
        dx = b[0] - a[0]
        dy = b[1] - a[1]
        l2 = (dx * dx) + (dy * dy)
        t = l2.zero? ? 0.0 : ((((x - a[0]) * dx) + ((y - a[1]) * dy)) / l2).clamp(0.0, 1.0)
        Math.hypot(x - (a[0] + (dx * t)), y - (a[1] + (dy * t)))
      end.min
    end

    # A point well inside the room, for its name on a plan and for where its sections cut: the middle of its bounding box
    # when that is in the room and 300 clear of the walls, or nearly as clear as any point of it (every ordinary room,
    # a closet, a corridor: nothing moves); else, of a 48 x 48 grid over the box, the clearest point, the one nearest the middle of
    # those. The middle of an L's box is on its notch wall.
    def self.inner_point(outline)
      o = outline.map { |p| [p[0].to_f, p[1].to_f] }
      xs = o.map(&:first).minmax
      ys = o.map(&:last).minmax
      mid = [xs.sum / 2.0, ys.sum / 2.0]
      grid = (1..47).to_a.product((1..47).to_a).map { |i, j| [xs[0] + ((xs[1] - xs[0]) * i / 48.0), ys[0] + ((ys[1] - ys[0]) * j / 48.0)] }
                    .select { |x, y| inside_outline?(x, y, o) }.map { |x, y| [x, y, edge_distance(x, y, o)] }
      best = grid.map(&:last).max.to_f
      return mid if grid.empty? || (inside_outline?(mid[0], mid[1], o) && edge_distance(mid[0], mid[1], o) >= [300.0, 0.9 * best].min)

      grid.max_by { |x, y, dist| [(dist / 10).round, -Math.hypot(x - mid[0], y - mid[1])] }.first(2)
    end

    # mm2 of an upright face (outer loop and holes as 3D points, normal n into the room) on this room's side of its wall:
    # one wall face often runs on past a partition, and a door or a window in it is in one room only. The face is cut
    # into the stretches along it that face the room; each stretch's area is the outline's less the holes'.
    def self.face_area_in(outer, holes, n, outline)
      e = [-n[1], n[0]]
      l = Math.hypot(e[0], e[1])
      return 0.0 if l < 1e-6

      e = e.map { |c| c / l }
      u = ->(p) { (p[0] * e[0]) + (p[1] * e[1]) }
      lo, hi = outer.map(&u).minmax
      return 0.0 if hi - lo < 1e-6

      a = outer.min_by(&u)
      at = ->(t) { [a[0] + (e[0] * t) + (n[0] * 30), a[1] + (e[1] * t) + (n[1] * 30)] } # 30 before the face, t along it from its start
      # the face's line crosses the room's outline here: between two crossings it is in the room or out of it all the way
      cuts = outline.each_with_index.filter_map do |c, i|
        q = outline[(i + 1) % outline.size]
        p0 = at.call(0.0)
        dx = q[0] - c[0]
        dy = q[1] - c[1]
        den = (e[0] * dy) - (e[1] * dx)
        next if den.abs < 1e-9

        t = (((c[0] - p0[0]) * dy) - ((c[1] - p0[1]) * dx)) / den
        s = (((c[0] - p0[0]) * e[1]) - ((c[1] - p0[1]) * e[0])) / den
        t if s.between?(0.0, 1.0) && t > 0 && t < hi - lo
      end
      ts = ([0.0, hi - lo] + cuts).sort
      spans = ts.each_cons(2).select { |t0, t1| t1 - t0 > 1e-6 && inside_outline?(*at.call((t0 + t1) / 2.0), outline) }.map { |t0, t1| [lo + t0, lo + t1] }
      spans.sum { |u0, u1| area3(clip_u(outer, u, u0, u1)) - holes.sum { |h| area3(clip_u(h, u, u0, u1)) } }
    end

    # the part of a 3D loop with u0 <= u(p) <= u1
    def self.clip_u(loop, u, u0, u1)
      [[1.0, u0], [-1.0, -u1]].reduce(loop) do |pts, (s, c)|
        next [] if pts.size < 3

        pts.each_with_index.flat_map do |p, i|
          q = pts[(i + 1) % pts.size]
          fp = (s * u.call(p)) - c
          fq = (s * u.call(q)) - c
          out = fp >= 0 ? [p] : []
          out << (0..2).map { |k| p[k] + ((q[k] - p[k]) * (fp / (fp - fq))) } if (fp >= 0) != (fq >= 0)
          out
        end
      end
    end

    # area of a planar 3D loop (Newell)
    def self.area3(l)
      return 0.0 if l.size < 3

      nx = ny = nz = 0.0
      l.each_with_index do |p, i|
        q = l[(i + 1) % l.size]
        nx += (p[1] - q[1]) * (p[2] + q[2])
        ny += (p[2] - q[2]) * (p[0] + q[0])
        nz += (p[0] - q[0]) * (p[1] + q[1])
      end
      0.5 * Math.sqrt((nx * nx) + (ny * ny) + (nz * nz))
    end
    # ---- end wall by wall

    # an outside wall is thicker: one on an axis that lies on the house's own outer face; a slanted wall is taken as one
    # (too deep a view shows a little of what stands against its far side, too shallow a one loses its window)
    def self.wall_thick(room, w)
      b = room.walls
      return WALL_INT_MM unless b
      return WALL_EXT_MM unless w[:v].first(2).all? { |c| c.abs > 0.999 || c.abs < 0.001 }

      face = { [0, 1] => [w[:a][1], b[4]], [0, -1] => [w[:a][1], b[1]], [1, 0] => [w[:a][0], b[3]], [-1, 0] => [w[:a][0], b[0]] }[w[:v].first(2).all? { |c| c.abs > 0.999 || c.abs < 0.001 } ? w[:v].first(2).map(&:round) : nil]
      face && (face[0] - face[1]).abs < 420 ? WALL_EXT_MM : WALL_INT_MM
    end

    def self.openings_on(room, w)
      openings_of_storey(room).select { |o| on_wall?(w, o['cx'], o['cy'], ((o['wall_mm'] || 150).to_f / 2) + 45) }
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
      d.text([room.inner[0], room.inner[1] + (2.0 * k)], room.label.upcase, size: 3.0, bold: true, halo: true)
      d.text([room.inner[0], room.inner[1] - (2.0 * k)], area_text(room.area_m2), size: 2.4, halo: true)
      items_of(room).select { |i| i['kind'] == 'Furniture' }.each do |i|
        b = i['bbox']
        d.text([(b[0] + b[3]) / 2.0, (b[1] + b[4]) / 2.0], i['name'], size: 1.7, halo: true)
      end
      north_arrow(d, room.x1 + (15 * k), room.y1 + (2 * k), k)
      d.add_title(room.y0 - (r2 + (6 * k)))
      hatch_legend(d, room.x1 + (24 * k), room.y1 - (6 * k), k)
      d
    end

    # deg: where true north points on the sheet, clockwise from up (the model's north angle)
    def self.north_arrow(d, x, y, k, deg = 0.0)
      a = deg * Math::PI / 180
      c = y + (3.5 * k) # turns about its middle
      rot = ->(px, py) { [x + ((px - x) * Math.cos(a)) + ((py - c) * Math.sin(a)), c - ((px - x) * Math.sin(a)) + ((py - c) * Math.cos(a))] }
      d.poly([[rot.(x, y + (7 * k)), rot.(x - (2 * k), y), rot.(x, y + (2 * k)), rot.(x + (2 * k), y)]], fill: INK, stroke: INK, sw: 0.2)
      d.text(rot.(x, y + (8.5 * k)), 'N', size: 2.6, bold: true)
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
      d.text([room.inner[0], room.inner[1] + (1.5 * k)], room.label.upcase, size: 2.6, bold: true, halo: true)
      d.text([room.inner[0], room.inner[1] - (2.5 * k)], "Ceiling: #{ceil['finish']} / FCL +#{fmt(room.height)}", size: 2.0, halo: true)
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
    def self.annotate_openings(d, room, view, side, k, list = nil)
      (list || openings_of(room).select { |o| o['side'] == side }).each do |o|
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

    # one wall of the room, square-on (any angle): its openings dimensioned, the pieces before it named, and a key plan
    # that says which wall this is
    def self.wall_elevation_drawing(room, shapes, w, view, walls, k, number)
      win = [view[:lat][0], room.z0, view[:lat][1], room.z1]
      what = w[:curved] ? "curved wall drawn on its chord, #{fmt(w[:len])} across" : "wall #{fmt(w[:len])} long"
      d = Drawing.new("#{w[:curved] ? 'CURVED ' : ''}WALL #{w[:n]} ELEVATION - #{room.label.upcase}", "Looking #{w[:bearing]}, #{what}", win, k, shapes, number)
      room_frame(d, room, win, k)
      annotate_openings(d, room, view, nil, k, openings_on(room, w))
      before = lambda do |i| # only a piece whose middle stands before this wall is named: its leader must land inside the frame
        b = i['bbox']
        proj([(b[0] + b[3]) / 2.0, (b[1] + b[4]) / 2.0, 0.0], view)[0].between?(win[0], win[2])
      end
      label_items(d, room, view, win, k, side_filter: before)
      d.dim_h(win[0], win[2], room.z0, room.z0 - (6 * k), fmt(win[2] - win[0]))
      d.dim_v(room.z0, room.z1, win[2], win[2] + (6 * k), fmt(room.height))
      level_mark(d, win[0] - (1.5 * k), room.z0, 'FFL +0', k)
      level_mark(d, win[0] - (1.5 * k), room.z1, "FCL +#{fmt(room.height)}", k)
      kx = win[2] + (16 * k)
      kz = room.z0 + (6 * k)
      key = key_plan(room.outline, walls, w[:n], 30.0)
      key[:outline].each { |a, b| d.line([kx + (a[0] * k), kz + (a[1] * k)], [kx + (b[0] * k), kz + (b[1] * k)], sw: 0.18, layer: 'A-ANNO') }
      key[:walls].each do |a, b, this, n|
        pa = [kx + (a[0] * k), kz + (a[1] * k)]
        pb = [kx + (b[0] * k), kz + (b[1] * k)]
        d.line(pa, pb, sw: 0.7, layer: 'A-ANNO') if this
        d.text([(pa[0] + pb[0]) / 2.0, ((pa[1] + pb[1]) / 2.0) + (0.6 * k)], n.to_s, size: this ? 2.8 : 1.9, bold: this, halo: true)
      end
      d.text([kx + (15 * k), kz - (4 * k)], 'KEY PLAN (north up)', size: 1.9)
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
      hatch_legend(d, win[2] + (14 * k), room.z1, k)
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
        if s[:pattern] # a face with its joints: the joints right after it, so what is painted later still hides both
          flush.call
          dd = s[:loops].map { |l| "M#{l.map { |x, y| "#{mx.call(x)} #{my.call(y)}" }.join('L')}Z" }.join('')
          op = s[:op] && s[:op] < 0.99 ? %( fill-opacity="#{f(s[:op])}") : ''
          out << %(<path d="#{dd}" fill="#{s[:fill]}"#{op} stroke="none" fill-rule="evenodd"/>)
          js = surface_segments(s[:loops], s[:pattern], k)
          out << %(<path d="#{js.map { |a, b| "M#{mx.call(a[0])} #{my.call(a[1])}L#{mx.call(b[0])} #{my.call(b[1])}" }.join}" stroke="#4a4a4a" stroke-width="0.13" fill="none"/>) unless js.empty?
          out << %(<path d="#{dd}" fill="none" stroke="#{s[:stroke]}" stroke-width="#{f(s[:sw])}" stroke-linejoin="round"/>)
          next
        end
        if s[:hatch]
          flush.call
          dd = s[:loops].map { |l| "M#{l.map { |x, y| "#{mx.call(x)} #{my.call(y)}" }.join('L')}Z" }.join('')
          out << %(<path d="#{dd}" fill="#{s[:fill]}" stroke="none" fill-rule="evenodd"/>)
          hs = shape_hatch(s, k)
          out << %(<path d="#{hs.map { |a, b| "M#{mx.call(a[0])} #{my.call(a[1])}L#{mx.call(b[0])} #{my.call(b[1])}" }.join}" stroke="#{INK}" stroke-width="0.13" stroke-linecap="round" fill="none"/>) unless hs.empty?
          out << %(<path d="#{dd}" fill="none" stroke="#{s[:stroke]}" stroke-width="#{f(s[:sw])}" stroke-linejoin="round"/>)
          next
        end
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
          xs = l.map(&:first)
          ys = l.map(&:last)
          bx = [xs.min, ys.min, xs.max, ys.max]
          e = 0.05 * k # one merged path loses the depth order inside it, so a face that overlaps the run starts a new path
          over = buf && bx[0] < buf[:bx][2] - e && bx[2] > buf[:bx][0] + e && bx[1] < buf[:bx][3] - e && bx[3] > buf[:bx][1] + e
          flush.call if buf && (buf[:fill] != s[:fill] || buf[:op] != op || buf[:st] != st || over)
          buf ||= { fill: s[:fill], op: op, st: st, d: [], bx: bx }
          buf[:bx] = [[buf[:bx][0], bx[0]].min, [buf[:bx][1], bx[1]].min, [buf[:bx][2], bx[2]].max, [buf[:bx][3], bx[3]].max]
          buf[:d] << "M#{l.map { |x, y| "#{mx.call(x)} #{my.call(y)}" }.join('L')}Z"
          next
        end
        flush.call
        case s[:t]
        when :poly
          dd = s[:loops].map { |l| "M#{l.map { |x, y| "#{mx.call(x)} #{my.call(y)}" }.join('L')}Z" }.join('')
          fill = s[:fill] || 'none'
          st = s[:stroke] ? %( stroke="#{s[:stroke]}" stroke-width="#{f(s[:sw])}" stroke-linejoin="round"#{s[:dash] ? %( stroke-dasharray="#{s[:dash]}") : ''}) : ' stroke="none"'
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
      t.call(x + 3, y + 27.5, room.respond_to?(:title_line) ? room.title_line : "Room: #{room.label} (#{room.id}), #{room.storey}", 3.4)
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
    # bare: the drawing alone, as large as itself with a 4 mm margin, no sheet border or title block (to set on a board)
    def self.single_svg(room, d, number, paper = [420.0, 297.0], bare: false)
      w, h = paper
      ex = d.extent
      ew = (ex[2] - ex[0]) / d.k
      eh = (ex[3] - ex[1]) / d.k
      return [([svg_open(ew + 8, eh + 8)] + svg_shapes(d.shapes, d.k, ex[0], ex[3], 4, 4) + ['</svg>']).join("
"), ew, eh] if bare

      tx = 12 + (((w - 24) - ew) / 2)
      ty = 12 + (((h - 24 - 40) - eh) / 2)
      s = [svg_open(w, h), %(<rect x="10" y="10" width="#{f(w - 20)}" height="#{f(h - 20)}" fill="none" stroke="#{INK}" stroke-width="0.7"/>)]
      s.concat(svg_shapes(d.shapes, d.k, ex[0], ex[3], tx, ty))
      s.concat(title_block(room, number, d.title, "1:#{d.k.round}", w, h))
      s << '</svg>'
      [s.join("\n"), ew, eh]
    end

    # ---- material hatches (sections and plans): real line work, the same in the SVG and the DXF
    # The patterns are AutoCAD's standard ones, line for line as acadiso.pat defines them, so a drawing reads the way a
    # CAD office draws it: ANSI31 brick and masonry, ANSI31 + AR-CONC reinforced concrete, AR-CONC plain concrete,
    # EARTH ground, GRAVEL hardcore, AR-SAND sand and plaster, ANSI32 steel, ANSI37 block, INSUL insulation, NET tile.
    # A family is [angle, x-origin, y-origin, shift along, spacing across, dashes]: dashes as in a .pat file (a positive
    # length a dash, a negative one a gap, 0 a dot). Lengths are pattern units; HATCHES gives the scale to paper mm.
    # AAI-* are ARCHITECT AI's own for materials AutoCAD has no section pattern for (timber, board, gypsum, stone).
    PATTERNS = {
      'ANSI31' => [[45, 0, 0, 0, 3.175]],
      'ANSI32' => [[45, 0, 0, 0, 9.525], [45, 4.49013, 0, 0, 9.525]],
      'ANSI37' => [[45, 0, 0, 0, 3.175], [135, 0, 0, 0, 3.175]],
      'AR-CONC' => [[50, 0, 0, 104.896, -149.807, [19.05, -209.55]], [355, 0, 0, -51.76101082, 187.25814969, [15.24, -167.64058417]],
                    [100.4514447, 15.182007, -1.3282535, 145.5569059, -176.270089, [16.1900088, -178.0902446]],
                    [46.1842, 0, 50.8, 157.343, -224.71, [28.575, -314.325]],
                    [96.63555761, 22.5899, 47.2965, 218.33577212, -264.40480444, [24.28502314, -267.13560816]],
                    [351.18415117, 0, 50.8, 196.67912063, 280.88740361, [22.85996707, -251.45973192]],
                    [21, 25.4, 38.1, 104.89565868, -149.80652586, [19.05, -209.55]], [326, 25.4, 38.1, -51.7604, 187.258, [15.24, -167.64]],
                    [71.451445, 38.0345326, 29.5779001, 145.5567546, -176.2700748, [16.1900088, -178.0899376]],
                    [37.5, 0, 0, 53.9242, 65.2018, [0, -165.608, 0, -170.18, 0, -168.275]],
                    [7.5, 0, 0, 79.3242, 90.6018, [0, -97.028, 0, -161.798, 0, -64.135]],
                    [-32.5, -56.642, 0, 117.434, 68.0212, [0, -63.5, 0, -198.12, 0, -262.89]],
                    [-42.5, -82.042, 0, 92.0344, 118.821, [0, -82.55, 0, -131.572, 0, -186.69]]],
      'AR-SAND' => [[37.5, 0, 0, 28.5242, 39.8018, [0, -38.608, 0, -43.18, 0, -41.275]], [7.5, 0, 0, 53.9242, 65.2018, [0, -20.828, 0, -34.798, 0, -13.335]],
                    [-32.5, -31.242, 0, 66.6344, 42.6212, [0, -12.7, 0, -45.72, 0, -59.69]], [-42.5, -31.242, 0, 41.2344, 68.0212, [0, -6.35, 0, -29.972, 0, -34.29]]],
      'EARTH' => [[0, 0, 0, 6.35, 6.35, [6.35, -6.35]], [0, 0, 2.38125, 6.35, 6.35, [6.35, -6.35]], [0, 0, 4.7625, 6.35, 6.35, [6.35, -6.35]],
                  [90, 0.79375, 5.55625, 6.35, 6.35, [6.35, -6.35]], [90, 3.175, 5.55625, 6.35, 6.35, [6.35, -6.35]], [90, 5.55625, 5.55625, 6.35, 6.35, [6.35, -6.35]]],
      'GRAVEL' => [[228.0127875, 18.288, 25.4, 305.85067529778, 1.88796713245, [3.4172144, -338.30483639565]],
                   [184.969741, 16.002, 22.86, -305.8545235377, 1.10019612724, [5.8640472, -580.54048893524]],
                   [132.5104471, 10.16, 22.352, -377.59492241548, 1.56030959675, [4.1348152, -409.347227941]],
                   [267.273689, 0.254, 16.002, -508.63316875916, 1.20815479432, [5.3400452, -528.66437425738]],
                   [292.83365418, 0.0, 10.668, -330.19770134945, 1.23208097566, [5.236337, -518.39807745344]],
                   [357.273689, 2.032, 5.842, -508.63316875916, 1.20815479432, [5.3400452, -528.66437425738]],
                   [37.69424047, 7.366, 5.588, -416.58997273292, 0.91357450169, [7.0619366, -699.13115314247]],
                   [72.25532837, 12.954, 9.906, 586.40373773403, 0.96766293399, [6.6671952, -660.05256601905]],
                   [121.42956562, 14.986, 16.256, 387.71230339293, 1.2040754753, [5.35813, -530.45545698712]],
                   [175.2363583, 12.192, 20.828, -280.5442400419, 2.10935518695, [6.1171328, -299.7393695]],
                   [222.3974378, 6.096, 21.336, 413.48123885686, 0.81554484621, [7.9107792, -783.16772512177]],
                   [138.81407483, 25.4, 15.748, 234.164238558, 2.38943100688, [2.7000454, -267.30565824344]],
                   [171.4692344, 23.368, 17.526, -334.082478726, 1.25594916784, [5.1368198, -508.5463899704]],
                   [225.0, 18.288, 18.288, 17.96051224214, 17.96051224214, [3.5920934, -32.32893108428]],
                   [203.19859051, 16.51, 21.336, -136.74251918, 3.33518339548, [1.9344132, -191.50622368894]],
                   [291.80140949, 14.732, 20.574, -80.18324702488, 4.71666158921, [2.7356562, -134.0475299]],
                   [30.96375653, 15.748, 18.034, 91.47734531502, 4.35606406258, [4.4431966, -143.6629815291]],
                   [161.56505118, 19.558, 20.32, -56.2252967978, 8.03218525675, [3.2128714, -77.10898116828]],
                   [16.389540334, 0.0, 20.574, 265.17991128726, 1.43340492604, [4.50088, -445.58826672539]],
                   [70.34617594, 4.318, 21.844, -297.29446803469, 1.70858889651, [3.7759894, -373.822156782]],
                   [293.19859051, 19.558, 25.4, -136.7425191801, 3.33518339548, [3.868801, -189.57183588894]],
                   [343.61045967, 21.082, 21.844, -265.17991128725, 1.433404926, [4.50088, -445.5882667254]],
                   [339.44395478, 0.0, 4.826, -136.75087638398, 2.97284513779, [4.340352, -212.67734313106]],
                   [294.7751406, 4.064, 3.302, -306.90424056705, 1.77401295215, [3.6367212, -360.0359338072]],
                   [66.80140949, 19.812, 0.0, 136.74251918012, 3.33518339452, [3.868801, -189.57183588894]],
                   [17.35402464, 21.336, 3.556, -345.47402804977, 1.51523696536, [4.2578274, -421.523759802]],
                   [69.44395478, 7.366, 0.0, -136.75087638396, 2.97284513874, [2.170176, -214.84751913106]],
                   [101.309932474, 18.288, 0.0, 104.60834648271, 4.98134983255, [1.295146, -128.21994964526]],
                   [165.963756532, 18.034, 1.27, -80.085263387, 6.16040487582, [5.236337, -99.49054589069]],
                   [186.00900596, 12.954, 2.54, -255.26337856879, 1.32949676118, [4.85267, -480.41364863337]],
                   [303.69006753, 15.748, 15.748, -56.35753993648, 7.0446924921, [3.6632388, -87.9177635968]],
                   [353.15722659, 17.78, 12.7, 434.77679606606, 1.0087628707, [6.3955676, -633.16009065031]],
                   [60.9453959, 24.13, 11.938, -204.76648550216, 2.46706609031, [2.6150824, -258.8939231811]],
                   [90.0, 25.4, 14.224, 25.4, 25.4, [1.524, -23.876]],
                   [120.25643716, 12.446, 3.302, -204.77318477297, 1.8283320086, [3.5286696, -349.339407732]],
                   [48.0127875, 10.668, 6.35, 305.85067529778, 1.88796713138, [6.8344288, -334.88762199565]],
                   [0.0, 15.24, 11.43, 25.4, 25.4, [6.604, -18.796]],
                   [325.3048465, 21.844, 11.43, 310.04235091354, -1.6064370526, [4.0160956, -397.5931672414]],
                   [254.0546041, 25.146, 9.144, 104.6687497289, 3.48895832444, [3.6982908, -181.21650038772]],
                   [207.64597536, 24.13, 5.588, 545.36007557253, 1.07143433066, [6.021451, -596.12464422938]],
                   [175.42607874, 18.796, 2.794, 331.1739336186, 1.01276432357, [6.3702946, -630.6584645624]]],
      'INSUL' => [[0, 0, 0, 0, 9.525], [0, 0, 3.175, 0, 9.525, [3.175, -3.175]], [0, 0, 6.35, 0, 9.525, [3.175, -3.175]]],
  'NET' => [[0, 0, 0, 0, 3.175], [90, 0, 0, 0, 3.175]],
'ANSI33' => [[45, 0, 0, 0, 6.35], [45, 4.49013, 0, 0, 6.35, [3.175, -1.5875]]],
'ANSI34' => [[45, 0, 0, 0, 19.05], [45, 4.49013, 0, 0, 19.05], [45, 8.98026, 0, 0, 19.05], [45, 13.4704, 0, 0, 19.05]],
'ANSI35' => [[45, 0, 0, 0, 6.35], [45, 4.49013, 0, 0, 6.35, [7.9375, -1.5875, 0, -1.5875]]],
'ANSI36' => [[45, 0, 0, 5.55625, 3.175, [7.9375, -1.5875, 0, -1.5875]]],
'ANSI38' => [[45, 0, 0, 0, 3.175], [135, 0, 0, 6.35, 3.175, [7.9375, -4.7625]]],
'CORK' => [[0, 0, 0, 0, 3.175], [135, 1.5875, -1.5875, 0, 8.98026, [4.49013, -4.49013]], [135, 2.38125, -1.5875, 0, 8.98026, [4.49013, -4.49013]],
           [135, 3.175, -1.5875, 0, 8.98026, [4.49013, -4.49013]]],
'CROSS' => [[0, 0, 0, 6.35, 6.35, [3.175, -9.525]], [90, 1.5875, -1.5875, 6.35, 6.35, [3.175, -9.525]]],
'DOTS' => [[0, 0, 0, 0.79375, 1.5875, [0, -1.5875]]],
'GRASS' => [[90, 0, 0, 17.96051224, 17.96051224, [4.7625, -31.15852448]], [45, 0, 0, 0, 25.4, [4.7625, -20.6375]], [135, 0, 0, 0, 25.4, [4.7625, -20.6375]]],
'ZIGZAG' => [[0, 0, 0, 3.175, 3.175, [3.175, -3.175]], [90, 3.175, 0, 3.175, 3.175, [3.175, -3.175]]],
'AR-HBONE' => [[45, 0, 0, 101.6, 101.6, [304.8, -101.6]], [135, 71.842, 71.842, 101.6, -101.6, [304.8, -101.6]]],
'AR-PARQ1' => [[90, 0, 0, 304.8, 304.8, [304.8, -304.8]], [90, 50.8, 0, 304.8, 304.8, [304.8, -304.8]], [90, 101.6, 0, 304.8, 304.8, [304.8, -304.8]],
               [90, 152.4, 0, 304.8, 304.8, [304.8, -304.8]], [90, 203.2, 0, 304.8, 304.8, [304.8, -304.8]], [90, 254, 0, 304.8, 304.8, [304.8, -304.8]],
               [90, 304.8, 0, 304.8, 304.8, [304.8, -304.8]], [0, 0, 304.8, 304.8, -304.8, [304.8, -304.8]], [0, 0, 355.6, 304.8, -304.8, [304.8, -304.8]],
               [0, 0, 406.4, 304.8, -304.8, [304.8, -304.8]], [0, 0, 457.2, 304.8, -304.8, [304.8, -304.8]], [0, 0, 508, 304.8, -304.8, [304.8, -304.8]],
               [0, 0, 558.8, 304.8, -304.8, [304.8, -304.8]], [0, 0, 609.6, 304.8, -304.8, [304.8, -304.8]]],
'AR-RROOF' => [[0, 0, 0, 55.88, 25.4, [381, -50.8, 127, -25.4]], [0, 33.782, 12.7, -25.4, 33.782, [76.2, -8.382, 152.4, -19.05]],
               [0, 12.7, 21.59, 132.08, 17.018, [203.2, -35.56, 101.6, -25.4]]],
'AAI-REFLECT' => [[45, 0, 0, 900, 220, [180, -1400]], [45, 60, 0, 900, 220, [110, -1470]]], # glass / mirror in elevation: short diagonal glints
'AAI-FLUTE' => [[90, 0, 0, 0, 30]], # fluted panel, 30 mm flutes
'AAI-SLAT' => [[90, 0, 0, 0, 75]], # slats, battens, louvres
'AAI-PANEL' => [[90, 0, 0, 0, 600], [0, 0, 0, 0, 1200]], # panelling 600 wide, joints every 1200
      'AAI-STONE' => [[45, 0, 0, 1.7, 1.6, [2.4, -1.0]], [135, 0, 0, 0.5, 3.2, [1.0, -2.4]]],
      'AAI-TIMBER' => [[0, 0, 0, 4.1, 0.8, [7.0, -1.2]]],
      'AAI-BOARD' => [[0, 0, 0, 0, 0.5]],
      'AAI-GYPSUM' => [[45, 0, 0, 0.6, 0.9, [0.4, -0.8]]]
    }.freeze

    # each material: its name, the patterns drawn over each other [pattern, scale to paper mm], a fill
    HATCHES = {
      'rcc' => { name: 'RCC (reinforced concrete)', pats: [['ANSI31', 0.4], ['AR-CONC', 0.03]] },
      'pcc' => { name: 'PCC / screed (plain concrete)', pats: [['AR-CONC', 0.03]] },
      'brick' => { name: 'Brick masonry', pats: [['ANSI31', 0.4]] },
      'block' => { name: 'Concrete / AAC block', pats: [['ANSI37', 0.7]] },
      'stone' => { name: 'Stone masonry', pats: [['AAI-STONE', 1.0]] },
      'earth' => { name: 'Earth / ground', pats: [['EARTH', 0.4]] },
      'hardcore' => { name: 'Hardcore / rubble soling', pats: [['GRAVEL', 0.5]] },
      'sand' => { name: 'Sand filling', pats: [['AR-SAND', 0.04]] },
      'timber' => { name: 'Timber', pats: [['AAI-TIMBER', 1.0]] },
      'board' => { name: 'Plywood / board', pats: [['AAI-BOARD', 1.0]] },
      'steel' => { name: 'Steel / metal', pats: [['ANSI32', 0.3]] },
      'insulation' => { name: 'Insulation', pats: [['INSUL', 0.3]] },
      'plaster' => { name: 'Plaster / render', pats: [['AR-SAND', 0.03]] },
      'gypsum' => { name: 'Gypsum board', pats: [['AAI-GYPSUM', 1.0]] },
      'tile' => { name: 'Tile / stone finish', pats: [['NET', 0.4]] },
      'marble' => { name: 'Marble / granite / stone slab', pats: [['ANSI36', 0.4]] },
      'aluminium' => { name: 'Aluminium', pats: [['ANSI38', 0.4]] },
      'brass' => { name: 'Brass / copper / bronze', pats: [['ANSI33', 0.4]] },
      'plastic' => { name: 'Plastic / PVC / acrylic / rubber', pats: [['ANSI34', 0.25]] },
      'firebrick' => { name: 'Fire brick / refractory', pats: [['ANSI35', 0.4]] },
      'fabric' => { name: 'Fabric / foam / upholstery', pats: [['ZIGZAG', 0.4]] },
      'carpet' => { name: 'Carpet / rug', pats: [['DOTS', 0.6]] },
      'cork' => { name: 'Cork', pats: [['CORK', 0.4]] },
      'grass' => { name: 'Grass / topsoil', pats: [['GRASS', 0.25]] },
      'glass' => { name: 'Glass / mirror', pats: [], fill: '#dcecf2' },
      'none' => { name: 'Cut (material not given)', pats: [] }
    }.freeze
    HATCH_MAX = 30_000 # segments in one region; a denser hatch is spaced out (a huge cut stays quick)

    # an unnamed element by its shape (box [x0, y0, z0, x1, y1, z1], mm): a column (2.4 m or more tall, 200 - 900 across),
    # a beam (long, 150 - 600 wide, 200 - 900 deep, above 1.5 m) or a slab (100 - 300 thick, 2.4 m or more each way) is
    # RCC; else no guess (a box, a plinth or a shelf stays unhatched)
    def self.structural_guess(b)
      return 'none' unless b

      dx, dy, dz = (0..2).map { |i| b[i + 3] - b[i] }
      w, l = [dx, dy].minmax
      return 'rcc' if dz >= 2400 && dz >= 3 * l && w >= 200 && l <= 900
      return 'rcc' if l >= 3 * [w, dz].max && w.between?(150, 600) && dz.between?(200, 900) && b[2] > 1500
      return 'rcc' if dz.between?(100, 300) && w >= 2400

      'none'
    end

    # a convex clip of a loop to a box [x0, y0, x1, y1] (Sutherland-Hodgman)
    def self.clip_loop(l, box)
      [[0, box[0], 1], [0, box[2], -1], [1, box[1], 1], [1, box[3], -1]].reduce(l) do |pts, (ax, lim, sg)|
        next pts if pts.empty?

        inn = ->(p) { sg * (p[ax] - lim) >= 0 }
        pts.each_with_index.flat_map do |p, i|
          q = pts[i - 1]
          cut = lambda do
            t = (lim - q[ax]) / (p[ax] - q[ax]).to_f
            [q[0] + (t * (p[0] - q[0])), q[1] + (t * (p[1] - q[1]))]
          end
          if inn.(p)
            inn.(q) ? [p] : [cut.call, p]
          else
            inn.(q) ? [cut.call] : []
          end
        end
      end
    end

    # earth below the ground line of a section, from u0 to u1, down to `bottom`: painted first, so what is cut below
    # ground covers it; its hatch lines stop at those cuts (cut_by), for a writer that does not paint over (DXF)
    def self.earth_band(d, u0, u1, ground, bottom)
      return if bottom >= ground - 1

      caps = d.shapes.select { |x| x[:cls] == :cap && x[:loops] }.map { |x| x[:loops][0] }.select do |l|
        xs, ys = l.transpose
        xs.max > u0 && xs.min < u1 && ys.min < ground && ys.max > bottom
      end
      d.poly([[[u0, bottom], [u1, bottom], [u1, ground], [u0, ground]]], fill: '#ffffff', stroke: 'none', sw: 0, cls: :cap, hatch: 'earth',
                                                                         layer: 'A-GROUND', note: false, cut_by: caps)
      d.shapes.unshift(d.shapes.pop)
    end

    # a scale bar from (x, y): about 50 mm long on paper, in round metres, alternate parts filled
    def self.scale_bar(d, x, y, k)
      total = [200, 500, 1000, 2000, 2500, 5000, 10_000, 20_000, 25_000, 50_000, 100_000].min_by { |t| ((t / k) - 50).abs }
      parts = (total / k) > 30 ? 5 : 4
      step = total / parts.to_f
      h = 1.2 * k
      parts.times do |i|
        a = x + (i * step)
        d.poly([[[a, y], [a + step, y], [a + step, y + h], [a, y + h]]], fill: i.even? ? INK : '#ffffff', stroke: INK, sw: 0.15, layer: 'A-ANNO-SCALE')
      end
      [0, parts].each { |i| d.text([x + (i * step), y + h + (0.8 * k)], i.zero? ? '0' : (total >= 1000 ? "#{(total / 1000.0).to_s.sub(/\.0\z/, '')} m" : "#{total} mm"), size: 1.8, layer: 'A-ANNO-SCALE') }
      d.text([x + total + (2 * k), y], "1:#{k.round}", size: 1.8, anchor: 'start', layer: 'A-ANNO-SCALE')
    end

    NOTE = { 'rcc' => 'RCC', 'pcc' => 'PCC', 'brick' => 'BRICK MASONRY', 'block' => 'BLOCK MASONRY', 'stone' => 'STONE MASONRY',
             'hardcore' => 'HARDCORE / SOLING', 'sand' => 'SAND FILLING', 'timber' => 'TIMBER', 'board' => 'BOARD', 'steel' => 'STEEL',
             'insulation' => 'INSULATION', 'plaster' => 'PLASTER', 'gypsum' => 'GYPSUM BOARD', 'tile' => 'TILE', 'glass' => 'GLASS', 'earth' => 'EARTH FILL', 'marble' => 'STONE SLAB', 'aluminium' => 'ALUMINIUM', 'brass' => 'BRASS',
             'plastic' => 'PLASTIC / PVC', 'firebrick' => 'FIRE BRICK', 'fabric' => 'UPHOLSTERY', 'carpet' => 'CARPET', 'cork' => 'CORK', 'grass' => 'GRASS' }.freeze

    NOTE_ORDER = %w[rcc pcc brick block stone steel timber board glass insulation].freeze

    # notes on what is cut ("230 THK BRICK MASONRY", "RCC 300 x 450"), one per material and size, in a column at x with
    # leaders to the elements; at most 10, the structure first, none below `bottom`; an odd shape gets no size note
    def self.material_notes(d, x, k, bottom = -Float::INFINITY)
      seen = {}
      d.shapes.each do |s|
        next unless s[:cls] == :cap && NOTE[s[:hatch]] && s[:note] != false

        l = s[:loops][0]
        (x0, x1), (y0, y1) = [0, 1].map { |i| l.map { |p| p[i] }.minmax }
        w = (x1 - x0).round
        h = (y1 - y0).round
        next if [w, h].min < 1
        next if poly_area2(l).abs < 0.8 * (x1 - x0) * (y1 - y0) # not a plain rectangle: its size would mislead

        # small: both sizes; long one way: its thickness; long both ways (a wall cut along its length): the name alone
        txt = if [w, h].max < 1000 then "#{NOTE[s[:hatch]]} #{w} x #{h}"
              elsif [w, h].min < 1000 then "#{[w, h].min} THK #{NOTE[s[:hatch]]}"
              else NOTE[s[:hatch]]
              end
        seen[txt] ||= [[(x0 + x1) / 2.0, (y0 + y1) / 2.0], NOTE_ORDER.index(s[:hatch]) || NOTE_ORDER.size]
      end
      y = Float::INFINITY
      picked = seen.each_with_index.sort_by { |(_, (_, rank)), i| [rank, i] }.first(10).map(&:first)
      picked.sort_by { |_, (p, _)| -p[1] }.each do |txt, (p, _)|
        y = [p[1], y - (4.5 * k)].min
        break if y < bottom

        d.line(p, [x - (2 * k), y], sw: 0.13, layer: 'A-ANNO-NOTE')
        d.line([x - (2 * k), y], [x - (0.5 * k), y], sw: 0.13, layer: 'A-ANNO-NOTE')
        d.poly([[[p[0] - (0.4 * k), p[1] - (0.4 * k)], [p[0] + (0.4 * k), p[1] - (0.4 * k)], [p[0] + (0.4 * k), p[1] + (0.4 * k)], [p[0] - (0.4 * k), p[1] + (0.4 * k)]]], fill: INK, stroke: INK, sw: 0.1, layer: 'A-ANNO-NOTE')
        d.text([x, y - (0.6 * k)], txt, size: 1.8, anchor: 'start', layer: 'A-ANNO-NOTE')
      end
    end

    # the hatch of a cut element from its words: material, tag, group / component names, ARCHITECT AI category; nil when
    # nothing names a material and fallback is false
    def self.hatch_for(cls, words, fallback = true)
      w = words.to_s.downcase.tr('_-', '  ').gsub(/(\d)([a-z])/, '\1 \2').gsub(/([a-z])(\d)/, '\1 \2')
      key = material_word(w)
      # a wall or a frame is not made of its finish ("Wall tile", "plastered column"): the finish is its own layer
      key = nil if %i[wall structure].include?(cls) && %w[tile plaster marble carpet fabric grass].include?(key)
      return key if key || !fallback

      { structure: 'rcc', wall: 'brick', ceiling: 'gypsum', wallfin: 'plaster', floorfin: 'tile' }[cls] || 'none'
    end

    # an element's hatch from its own material and name before its groups' names and its category
    def self.hatch_pick(cls, parts)
      parts.each { |p| (key = hatch_for(cls, p, false)) && (return key) }
      hatch_for(cls, '')
    end

    # the material a run of (lower-case) words names, or nil: what it is made of comes first ("steel beam" is steel,
    # "concrete block" is block); the element ("column", "slab") only says RCC when no material is named
    def self.material_word(w)
      return 'firebrick' if w =~ /fire ?brick|refractor/
      return 'aluminium' if w =~ /alumin|\bacp\b|alucobond|composite panel/
      return 'brass' if w =~ /brass|copper|bronze/
      return 'cork' if w =~ /\bcork\b/
      return 'carpet' if w =~ /carpet|\brugs?\b|\bdhurrie/
      return 'fabric' if w =~ /fabric|upholster|cushion|\bfoam|mattress|leather|rexine|velvet|\blinen\b|cotton|\bsofa seat|curtain|drape/
      return 'plastic' if w =~ /\bu?pvc\b|acrylic|plastic|rubber|vinyl|corian|polycarbonate|\bhdpe\b|\bwpc\b/
      return 'grass' if w =~ /\bgrass|\blawn|\bturf\b|topsoil/
      return 'glass' if w =~ /mirror/
      return 'marble' if w =~ /marble|granite|\bslate\b|quartz|\bonyx\b|\bkota\b|\bshahabad\b|\bstone (?:top|counter|slab)/ && w !~ /tile/
      return 'insulation' if w =~ /insulat|rockwool|glass ?wool|mineral wool|\bxps\b|\beps\b|\bpuf\b/
      return 'steel' if w =~ /steel|\bms\b|\bss\b|\bmetal\b(?! bed)|\biron\b|\bi ?section|hollow section/
      return 'tile' if w =~ /tile|vitrified|ceramic|terrazzo|travertine|mosaic/
      return 'glass' if w =~ /glass|glazing|glazed/
      return 'block' if w =~ /\baac\b|siporex|\bcmu\b|(?:concrete|cement|masonry|hollow|solid|fly ash) blocks?|block ?work|\bblocks? (?:wall|masonry|partition)/
      return 'brick' if w =~ /brick/
      return 'stone' if w =~ /stone|rubble masonry|laterite|\bashlar/
      return 'board' if w =~ /plywood|\bply\b|\bmdf\b|particle ?board|veneer|laminate|\bhdf\b/
      return 'timber' if w =~ /wood|timber|teak|\boak\b|walnut|\bpine\b|\bsal\b|bamboo|\bcane\b|decking|\bdeck\b(?! *slab)/
      return 'gypsum' if w =~ /gypsum|plasterboard|false ceiling|\bpop\b/
      return 'plaster' if w =~ /plaster|render|putty|stucco/
      return 'hardcore' if w =~ /hardcore|soling|\bgravel|aggregate/
      return 'sand' if w =~ /\bsand\b(?! ?stone)|sand fill|sand cushion/
      return 'pcc' if w =~ /\bpcc\b|plain cement|plain concrete|screed|\blean\b|blinding|\bdpc\b|damp proof course|(?:concrete|mortar) bed/
      return 'rcc' if w =~ /\brcc\b|r\.c\.c|reinforced|concrete|\bbeams?\b|\bcolumns?\b|\bslabs?\b|lintel|footing|foundation|\braft\b|\bpiles?\b|shear wall|chajja|sunshade|\bstairs?\b|staircase/
      return 'brick' if w =~ /parapet/
      return 'earth' if w =~ /\bearth\b|\bsoil\b|\bground\b(?! *(?:floor|level|fl\b))|\bfill\b|backfill|terrain/

      nil
    end

    # surfaces seen in elevation, at their true size in mm (a brick course is 75 mm whatever the scale):
    # [angle, spacing, dashes, offset, shift per row]; a stretcher bond comes from joints offset half a brick each course
    SURFACES = {
      'brick' => [[0, 75, nil, 0], [90, 115, [75, 75], 0, 75]],
      'block' => [[0, 200, nil, 0], [90, 200, [200, 200], 0, 200]],
      'stone' => [[0, 300, nil, 0], [90, 225, [300, 300], 0, 300]],
      'tile' => [[0, 600, nil, 0], [90, 600, nil, 0]],
      'timber' => [[90, 150, nil, 0]],
      'board' => [[90, 1200, nil, 0], [0, 2400, nil, 0]],
      'exposed' => [[0, 600, nil, 0], [90, 1200, [600, 600], 0, 600]]
    }.freeze
    # surfaces drawn with a .pat pattern at true size (scale 1 = pattern units are mm)
    SURFACE_PATS = { 'herringbone' => ['AR-HBONE', 0.5], 'parquet' => ['AR-PARQ1', 0.5], 'shingle' => ['AR-RROOF', 1.0], 'grass' => ['GRASS', 8.0],
                     'reflect' => ['AAI-REFLECT', 1.0], 'fluted' => ['AAI-FLUTE', 1.0], 'slat' => ['AAI-SLAT', 1.0], 'panel' => ['AAI-PANEL', 1.0],
                     'marble' => ['ANSI36', 25.0], 'carpet' => ['DOTS', 20.0] }.freeze

    # the surface pattern of a face seen in elevation: only when its words name the material (a plain wall stays plain)
    def self.surface_for(words)
      w = words.to_s.downcase
      return 'exposed' if w =~ /exposed concrete|fair.?face|board.?marked|b[eé]ton brut|shuttered concrete/
      return 'fluted' if w =~ /flute|fluting|reeded/
      return 'slat' if w =~ /\bslats?\b|batten|louv(?:re|er)|\brafters?\b|jaali|\bfins?\b/
      return 'panel' if w =~ /panell?ing|\bpanels?\b|wainscot|boiserie|cladding panel/
      return 'herringbone' if w =~ /herring ?bone|chevron/
      return 'parquet' if w =~ /parquet/
      return 'shingle' if w =~ /shingle|roof ?tile|mangalore/
      return 'reflect' if w =~ /mirror|glass|glazing|glazed/ && w !~ /glass ?wool|glazed tile/
      return nil if w =~ /plaster|paint|render|putty|stucco|wall ?paper/

      key = hatch_for(:other, w)
      SURFACES.key?(key) || SURFACE_PATS.key?(key) ? key : nil
    end

    # its line work in model mm, or none when the joints would be closer than 0.6 mm on paper at 1:k, or so many that
    # drawing them would hang SketchUp (shortcut: such a surface is left plain; space the joints out if that is missed)
    def self.surface_segments(loops, key, k)
      pts = loops.flatten(1)
      return [] if pts.size < 3

      (x0, x1), (y0, y1) = [0, 1].map { |i| pts.map { |p| p[i] }.minmax }
      area = (x1 - x0) * (y1 - y0)
      diag = Math.hypot(x1 - x0, y1 - y0)
      if (sp = SURFACE_PATS[key])
        pat, sc = sp
        fams = PATTERNS[pat]
        return [] if fams.map { |l| l[4].abs }.min * sc / k < 0.6

        est = fams.sum do |l|
          gap = [l[4].abs, 1e-9].max * sc
          l[5] ? (area / (gap * [l[5].sum(&:abs) * sc, 1e-9].max) * l[5].count { |q| q >= 0 }) + (diag / gap) : diag / gap
        end
        return [] if est > HATCH_MAX

        return fams.flat_map { |ang, ox, oy, dx, dy, dashes| pat_family(loops, ang, ox * sc, oy * sc, dx * sc, dy * sc, dashes&.map { |q| q * sc }, 0.15 * k) }
      end
      fam = SURFACES[key] or return []
      return [] if fam.map { |f| f[1] }.min / k < 0.6
      return [] if fam.sum { |_, gap, dashes| dashes ? (area / (gap * dashes.sum)) + (diag / gap) : diag / gap } > HATCH_MAX

      fam.flat_map { |ang, gap, dashes, off, shift| hatch_family(loops, ang, gap, dashes, off, shift) }
    end

    def self.hatch_layer(s) = "#{s[:layer].sub(/-CUT\z/, '')}-HATCH"

    # a key of the hatches on a sheet, from (x, y) downwards: a sample of each and its name; the y under it (nil: none)
    def self.hatch_legend(d, x, y, k)
      keys = d.shapes.filter_map { |s| s[:hatch] if s[:cls] == :cap }.uniq
      return if keys.empty?

      d.text([x, y], 'MATERIALS', size: 2.0, anchor: 'start', bold: true)
      keys.each_with_index do |key, i|
        yy = y - ((i + 1) * 6.5 * k)
        sq = [[[x, yy - (4 * k)], [x + (7 * k), yy - (4 * k)], [x + (7 * k), yy], [x, yy]]]
        d.poly(sq, fill: HATCHES[key][:fill] || (key == 'none' ? '#d6d6d6' : '#ffffff'), stroke: '#000000', sw: 0.25, cls: :cap, hatch: key, layer: 'A-ANNO-LEGEND')
        pn = HATCHES[key][:pats].map(&:first).reject { |p| p.start_with?('AAI') }
        d.text([x + (9 * k), yy - (2.8 * k)], pn.empty? ? HATCHES[key][:name] : "#{HATCHES[key][:name]} (#{pn.join(' + ')})", size: 1.9, anchor: 'start')
      end
      y - ((keys.size + 1) * 6.5 * k)
    end

    # a point inside the even-odd area of loops
    def self.inside_eo?(p, loops)
      inside = false
      loops.each do |l|
        l.each_with_index do |a, i|
          b = l[i - 1]
          next if (a[1] > p[1]) == (b[1] > p[1])

          inside = !inside if p[0] < a[0] + ((p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]).to_f)
        end
      end
      inside
    end

    # the line work of a hatch inside loops (model mm) at scale 1:k, as [[a, b], ...]
    def self.hatch_segments(loops, key, k)
      h = HATCHES[key] or return []
      pts = loops.flatten(1)
      return [] if pts.size < 3 || h[:pats].empty?

      (x0, x1), (y0, y1) = [0, 1].map { |i| pts.map { |p| p[i] }.minmax }
      diag = Math.hypot(x1 - x0, y1 - y0)
      return [] if diag <= 0

      area = [loops.map { |l| poly_area2(l).abs }.max, (x1 - x0) * (y1 - y0)].min
      gen = lambda do |thin|
        h[:pats].flat_map do |p, sc|
          mm = sc * k * thin # pattern units to model mm
          PATTERNS[p].flat_map { |ang, ox, oy, dx, dy, dashes| pat_family(loops, ang, ox * mm, oy * mm, dx * mm, dy * mm, dashes&.map { |q| q * mm }, 0.15 * k) }
        end
      end
      # spaced out when it would be too dense to be quick or legible (a huge slab in a small-scale section): a plain
      # family has its rows (fewer by thin), a dashed one rows times dashes (fewer by thin squared)
      plain = 0.0
      dashed = 0.0
      h[:pats].each do |p, sc|
        PATTERNS[p].each do |l|
          gap = [l[4].abs, 1e-9].max * sc * k
          if l[5]
            dashed += (area / (gap * [l[5].sum(&:abs) * sc * k, 1e-9].max) * l[5].count { |q| q >= 0 }) + (diag / gap)
          else
            plain += diag / gap
          end
        end
      end
      thin = 1.0
      thin *= 1.25 while (plain / thin) + (dashed / (thin**2)) > HATCH_MAX
      out = gen.call(thin)
      out = gen.call(thin * Math.sqrt(out.size / HATCH_MAX.to_f)) if out.size > 2 * HATCH_MAX # the estimate was low
      out
    end

    # the hatch lines of a shape, less what lies inside its cut_by loops
    def self.shape_hatch(s, k)
      (s[:cut_by] || []).reduce(hatch_segments(s[:loops], s[:hatch], k)) { |segs, l| seg_outside(segs, l) }
    end

    # the parts of segments [[a, b], ...] outside a loop
    def self.seg_outside(segs, l)
      (bx0, bx1), (by0, by1) = [0, 1].map { |i| l.map { |p| p[i] }.minmax }
      segs.flat_map do |a, b|
        next [[a, b]] if [a[0], b[0]].max < bx0 || [a[0], b[0]].min > bx1 || [a[1], b[1]].max < by0 || [a[1], b[1]].min > by1

        dx = (b[0] - a[0]).to_f
        dy = b[1] - a[1]
        ts = [0.0, 1.0]
        l.each_with_index do |p, i|
          q = l[i - 1]
          ex = p[0] - q[0]
          ey = p[1] - q[1]
          den = (dx * ey) - (dy * ex)
          next if den.abs < 1e-12

          tt = (((q[0] - a[0]) * ey) - ((q[1] - a[1]) * ex)) / den
          u = (((q[0] - a[0]) * dy) - ((q[1] - a[1]) * dx)) / den
          ts << tt if tt.positive? && tt < 1 && u >= 0 && u <= 1
        end
        ts.sort.each_cons(2).filter_map do |t0, t1|
          next if t1 - t0 < 1e-9
          next if inside_eo?([a[0] + ((t0 + t1) / 2 * dx), a[1] + ((t0 + t1) / 2 * dy)], [l])

          [[a[0] + (t0 * dx), a[1] + (t0 * dy)], [a[0] + (t1 * dx), a[1] + (t1 * dy)]]
        end
      end
    end

    # one line family of a .pat pattern, clipped to the even-odd area of loops: lines `dy` apart across, each `dx` further
    # along than the one before; dashes [dash, -gap, 0 (a dot, drawn `dot` long), ...]
    def self.pat_family(loops, ang, ox, oy, dx, dy, dashes, dot)
      return [] if dy.abs < 1e-9

      c = Math.cos(ang * Math::PI / 180)
      s = Math.sin(ang * Math::PI / 180)
      rot = loops.map { |l| l.map { |x, y| [(x * c) + (y * s), (-x * s) + (y * c)] } } # line direction becomes +u
      ou = (ox * c) + (oy * s)
      ov = (-ox * s) + (oy * c)
      vs = rot.flatten(1).map(&:last)
      n0, n1 = [(vs.min - ov) / dy, (vs.max - ov) / dy].minmax
      along = rot.flat_map { |l| l.each_with_index.filter_map { |q, i| [q[1], *[q[0], l[i - 1][0]].minmax] if (q[1] - l[i - 1][1]).abs < 1e-6 } }
      pat = dashes&.map { |d| d.zero? ? [true, dot, 0.0] : [d.positive?, d.abs, d.abs] }
      out = []
      (n0.ceil..n1.floor).each do |n|
        v = ov + (n * dy)
        xs = []
        rot.each do |l|
          l.each_with_index do |a, i|
            b = l[i - 1]
            next if (a[1] > v) == (b[1] > v)

            xs << (a[0] + ((v - a[1]) * (b[0] - a[0]) / (b[1] - a[1])))
          end
        end
        # a row on an edge only doubles the outline there: drop that stretch, keep the rest of the row
        on_edge = along.select { |w, _, _| (w - v).abs < 1e-3 }.map { |_, e0, e1| [e0, e1] }
        xs.sort.each_slice(2) do |u0, u1|
          next unless u1

          spans = on_edge.reduce([[u0, u1]]) { |acc, (e0, e1)| acc.flat_map { |p0, p1| [[p0, [p1, e0].min], [[p0, e1].max, p1]].select { |q0, q1| q1 - q0 > 1e-6 } } }
          spans.each do |p0, p1|
            pieces = pat ? pat_dash(p0, p1, pat, ou + (n * dx)) : [[p0, p1]]
            pieces.each { |q0, q1| out << [[(q0 * c) - (v * s), (q0 * s) + (v * c)], [(q1 * c) - (v * s), (q1 * s) + (v * c)]] }
          end
        end
      end
      out
    end

    # the dashes of a .pat dash list [[on, length, advance], ...] along u0..u1 (a dot is drawn short and takes no room),
    # the pattern starting at u = start
    def self.pat_dash(u0, u1, pat, start)
      period = pat.sum { |e| e[2] }
      return [[u0, u1]] if period <= 0

      out = []
      t = start + (((u0 - start) / period).floor * period)
      while t < u1
        pat.each do |on, len, adv|
          a = [t, u0].max
          b = [t + len, u1].min
          out << [a, b] if on && b > a
          t += adv
        end
      end
      out
    end

    # one family of parallel lines at `ang` degrees, `sp` apart, clipped to the even-odd area of loops
    def self.hatch_family(loops, ang, sp, dashes, off, row_shift = nil)
      c = Math.cos(ang * Math::PI / 180)
      s = Math.sin(ang * Math::PI / 180)
      rot = loops.map { |l| l.map { |x, y| [(x * c) + (y * s), (-x * s) + (y * c)] } } # line direction becomes +u
      vs = rot.flatten(1).map(&:last)
      out = []
      n0 = ((vs.min - off) / sp).ceil
      n1 = ((vs.max - off) / sp).floor
      # a line along an edge would only double the outline
      along = rot.flat_map { |l| l.each_with_index.filter_map { |q, i| q[1] if (q[1] - l[i - 1][1]).abs < 1e-6 } }
      (n0..n1).each do |n|
        v = off + (n * sp)
        next if along.any? { |w| (w - v).abs < 1e-3 }

        xs = []
        rot.each do |l|
          l.each_with_index do |a, i|
            b = l[i - 1]
            next if (a[1] > v) == (b[1] > v)

            xs << (a[0] + ((v - a[1]) * (b[0] - a[0]) / (b[1] - a[1])))
          end
        end
        xs.sort.each_slice(2) do |u0, u1|
          next unless u1

          pieces = dashes ? dash(u0, u1, dashes, n * (row_shift || (dashes[0] * 0.5))) : [[u0, u1]]
          pieces.each { |p0, p1| out << [[(p0 * c) - (v * s), (p0 * s) + (v * c)], [(p1 * c) - (v * s), (p1 * s) + (v * c)]] }
        end
      end
      out
    end

    # the dashes of a pattern [dash, gap, ...] along u0..u1, the pattern starting at u = 0 shifted by `shift`
    def self.dash(u0, u1, pat, shift)
      period = pat.sum
      out = []
      t = (((u0 + shift) / period).floor * period) - shift
      while t < u1
        on = true
        pat.each do |len|
          a = [t, u0].max
          b = [t + len, u1].min
          out << [a, b] if on && b > a
          t += len
          on = !on
        end
      end
      out
    end

    # ---- hidden lines for the DXF: the SVG hides back edges by painting near faces over them, a DXF has no fills, so each
    # face edge is cut against the opaque faces painted after it (nearer) and only the visible pieces are written.
    def self.hl_face?(s) = s[:t] == :poly && s[:cls] && !%i[cap hatch].include?(s[:cls]) && s[:stroke]
    def self.occluder?(s) = s[:t] == :poly && s[:cls] && s[:cls] != :hatch && s[:fill] && !s[:fill].start_with?('url') && s[:op].to_f >= 0.99

    def self.loops_box(loops)
      pts = loops.flatten(1)
      xs = pts.map(&:first)
      ys = pts.map(&:last)
      [xs.min, ys.min, xs.max, ys.max]
    end

    def self.seg_key(a, b) = [[a[0].round(1), a[1].round(1)], [b[0].round(1), b[1].round(1)]].sort

    # p inside the even-odd area of loops and more than eps from every edge (an edge on the outline stays visible)
    def self.inside_strict?(p, loops, eps)
      inside = false
      loops.each do |l|
        l.each_with_index do |a, i|
          b = l[i - 1]
          inside = !inside if (a[1] > p[1]) != (b[1] > p[1]) && p[0] < a[0] + ((b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]).to_f)
        end
      end
      return false unless inside

      loops.none? do |l|
        l.each_with_index.any? do |a, i|
          b = l[i - 1]
          dx = b[0] - a[0]
          dy = b[1] - a[1]
          ll = (dx * dx) + (dy * dy)
          t = ll.zero? ? 0.0 : (((p[0] - a[0]) * dx) + ((p[1] - a[1]) * dy)) / ll
          t = t.clamp(0.0, 1.0)
          Math.hypot(p[0] - (a[0] + (t * dx)), p[1] - (a[1] + (t * dy))) <= eps
        end
      end
    end

    # the parameter ranges [t0, t1] of segment a-b that lie inside the occluding loops
    def self.covered(a, b, loops, eps)
      rx = b[0] - a[0]
      ry = b[1] - a[1]
      ts = [0.0, 1.0]
      loops.each do |l|
        l.each_with_index do |c, i|
          d = l[i - 1]
          sx = d[0] - c[0]
          sy = d[1] - c[1]
          den = (rx * sy) - (ry * sx)
          next if den.abs < 1e-12

          qx = c[0] - a[0]
          qy = c[1] - a[1]
          t = ((qx * sy) - (qy * sx)) / den.to_f
          u = ((qx * ry) - (qy * rx)) / den.to_f
          ts << t if t > 0 && t < 1 && u >= 0 && u <= 1
        end
      end
      ts = ts.sort.uniq
      out = []
      ts.each_cons(2) do |t0, t1|
        tm = (t0 + t1) / 2
        next unless inside_strict?([a[0] + (rx * tm), a[1] + (ry * tm)], loops, eps)

        out.last && (out.last[1] - t0).abs < 1e-9 ? out.last[1] = t1 : out << [t0, t1]
      end
      out
    end

    def self.subtract(pieces, cuts)
      cuts.each do |c0, c1|
        pieces = pieces.flat_map { |p0, p1| c1 <= p0 || c0 >= p1 ? [[p0, p1]] : [[p0, c0], [c1, p1]].select { |x, y| y - x > 1e-9 } }
      end
      pieces
    end

    # [[layer, a, b], ...]: the visible pieces of every face edge, each once. A mesh edge drawn in its face's own colour
    # (a triangulated sofa, a curved panel) is written only where it is an outline: an edge two such faces share is not.
    # A face's joints (brick courses in elevation) are hidden like its edges, on their own layer. scale: the sheet's 1:k.
    def self.visible_edges(shapes, eps, scale = eps / 0.05)
      occ = []
      shapes.each_with_index { |s, i| occ << [i, loops_box(s[:loops]), s[:loops]] if occluder?(s) }
      faces = shapes.each_index.select { |i| hl_face?(shapes[i]) }
      return [] if faces.empty?

      boxes = occ.map { |o| o[1] }
      gx0 = boxes.map { |b| b[0] }.min || 0.0
      gy0 = boxes.map { |b| b[1] }.min || 0.0
      span = [(boxes.map { |b| b[2] }.max || 1.0) - gx0, (boxes.map { |b| b[3] }.max || 1.0) - gy0, 1.0].max
      cell = span / 64.0
      cells = lambda do |b|
        xs = (((b[0] - gx0) / cell).floor..((b[2] - gx0) / cell).floor)
        ys = (((b[1] - gy0) / cell).floor..((b[3] - gy0) / cell).floor)
        xs.flat_map { |x| ys.map { |y| [x, y] } }
      end
      grid = {}
      bigs = [] # an occluder over more than 64 cells (a whole wall) is kept once here, not in every cell
      occ.each_with_index do |o, n|
        cs = cells.call(o[1])
        cs.size > 64 ? bigs << n : cs.each { |c| (grid[c] ||= []) << n }
      end
      out = {}
      shared = Hash.new(0)
      faces.each do |i|
        s = shapes[i]
        soft = s[:stroke] == s[:fill]
        after = occ.bsearch_index { |o| o[0] > i } || occ.size # occluders painted after this face (occ is in paint order)
        big_after = bigs[(bigs.bsearch_index { |x| x >= after } || bigs.size)..]
        edges = s[:loops].flat_map { |l| l.each_with_index.map { |b, j| [l[j - 1], b, s[:layer], soft] } }
        edges.concat(s[:creases].map { |a, b| [a, b, s[:layer], false] }) if s[:creases] # a hard edge of a curved patch
        edges.concat(surface_segments(s[:loops], s[:pattern], scale).map { |a, b| [a, b, "#{s[:layer]}-PATTERN", false] }) if s[:pattern]
        edges.each do |a, b, layer, esoft|
          len = Math.hypot(b[0] - a[0], b[1] - a[1])
          next if len < eps

          key = seg_key(a, b)
          sb = [[a[0], b[0]].min, [a[1], b[1]].min, [a[0], b[0]].max, [a[1], b[1]].max]
          # only what is painted later can hide this edge: each cell list is in paint order, so start there
          cand = cells.call(sb).flat_map { |c| (g = grid[c]) ? g[(g.bsearch_index { |x| x >= after } || g.size)..] : [] }.uniq + big_after
          pieces = [[0.0, 1.0]]
          cand.sort.each do |n|
            oi, ob, ol = occ[n]
            next if oi <= i || ob[0] > sb[2] || ob[2] < sb[0] || ob[1] > sb[3] || ob[3] < sb[1]

            pieces = subtract(pieces, covered(a, b, ol, eps))
            break if pieces.empty?
          end
          # visible pieces, along the edge as its key runs (so two faces sharing it add to one record)
          flip = [[a[0].round(1), a[1].round(1)], [b[0].round(1), b[1].round(1)]] != key
          vis = pieces.select { |t0, t1| (t1 - t0) * len >= eps }.map { |t0, t1| flip ? [1 - t1, 1 - t0] : [t0, t1] }
          next if vis.empty?

          shared[key] += 1 if esoft # only faces that show the edge count: a hidden back facet removes no outline
          e = (out[key] ||= [layer, flip ? b : a, flip ? a : b, true, []])
          e[3] &&= esoft
          e[4].concat(vis)
        end
      end
      # each edge once: the union of what its faces show (no stacked duplicates in the DXF)
      out.flat_map do |k, (layer, a, b, soft, iv)|
        next [] if soft && shared[k] > 1

        len = Math.hypot(b[0] - a[0], b[1] - a[1])
        iv.sort.each_with_object([]) { |(t0, t1), u| u.last && t0 <= u.last[1] + (eps / len) ? u.last[1] = [u.last[1], t1].max : u << [t0, t1] }
          .map { |t0, t1| [layer, [a[0] + ((b[0] - a[0]) * t0), a[1] + ((b[1] - a[1]) * t0)], [a[0] + ((b[0] - a[0]) * t1), a[1] + ((b[1] - a[1]) * t1)]] }
      end
    end

    # DXF (R12, one polyline per outline, text, lines) in model mm of the view
    def self.dxf(d)
      lay = (d.shapes.map { |s| s[:layer] } + d.shapes.select { |s| s[:hatch] }.map { |s| hatch_layer(s) } +
             d.shapes.select { |s| s[:pattern] }.map { |s| "#{s[:layer]}-PATTERN" }).uniq.compact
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
      (['0'] + lay).each do |l|
        add.call(0, 'LAYER')
        add.call(2, l)
        add.call(70, 0)
        add.call(62, l.end_with?('-HATCH', '-PATTERN') ? 8 : (l.include?('-DEMO') ? 9 : (l.include?('-NEW') ? 5 : (l.include?('CUT') ? 1 : (l.include?('DIMS') ? 3 : (l.include?('TEXT') ? 2 : 7))))))
        add.call(6, 'CONTINUOUS')
      end
      add.call(0, 'ENDTAB')
      add.call(0, 'ENDSEC')
      add.call(0, 'SECTION')
      add.call(2, 'ENTITIES')
      seen = visible_edges(d.shapes, 0.05 * d.k)
      seen.each do |layer, a, b|
        add.call(0, 'LINE')
        add.call(8, layer)
        add.call(10, format('%.3f', a[0]))
        add.call(20, format('%.3f', a[1]))
        add.call(30, 0)
        add.call(11, format('%.3f', b[0]))
        add.call(21, format('%.3f', b[1]))
        add.call(31, 0)
      end
      d.shapes.each do |s|
        case s[:t]
        when :poly
          next if s[:cls] == :hatch || hl_face?(s)

          (s[:stroke] == 'none' ? [] : s[:loops]).each do |l|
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
          shape_hatch(s, d.k).each do |a, b| # the hatch as plain LINEs on its own layer (any CAD reads them)
            add.call(0, 'LINE')
            add.call(8, hatch_layer(s))
            add.call(10, format('%.3f', a[0]))
            add.call(20, format('%.3f', a[1]))
            add.call(30, 0)
            add.call(11, format('%.3f', b[0]))
            add.call(21, format('%.3f', b[1]))
            add.call(31, 0)
          end if s[:hatch]
        when :line
          next if s[:svg_only] # an outline the DXF already has from its face edges (hidden lines removed there)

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
          add.call(1, s[:text].gsub("\u00B1", "%%p").encode("ascii", undef: :replace, invalid: :replace, replace: "?"))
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
    SCENE_RO = %w[DisplaySectionPlanes DisplaySectionCuts SectionCutFilled].freeze

    # keep_view: put the user's section display and selected scene back afterwards (a drawing of any model must not change it)
    def self.make_scenes(specs, png: true, png_w: 1600, keep_view: false, op_name: 'Room drawings')
      view = model.active_view
      saved_cam = view.camera
      saved_sp = model.entities.active_section_plane
      saved_ro = SCENE_RO.to_h { |k| [k, (model.rendering_options[k] rescue nil)] }
      saved_page = model.pages.selected_page
      made = []
      specs = specs.map { |s| s.merge(name: "#{s[:name]} (#{@phase_view})") } if @phase_view # its own scenes, beside the unphased ones
      Builder.operation(model, op_name) do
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
        if keep_view
          saved_ro.each { |k, val| model.rendering_options[k] = val unless val.nil? }
          model.pages.selected_page = saved_page if saved_page&.valid?
          view.camera = saved_cam # selecting a scene moves the camera: the user's own view comes back
        else
          pg = model.pages[specs.last[:name]]
          model.pages.selected_page = pg if pg
        end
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
      svg, = single_svg(room, d, number, bare: args['bare'] == true)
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
      base = %w[N S].include?(side) ? (p ? p[1] : room.inner[1]) : (p ? p[0] : room.inner[0]) # through the room itself, not along the notch wall of an L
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
      return room_wall_elevations(args, &done) if args['walls'].nil? && !compass_room?(room.outline) # an L or a splayed room: every wall, not four compass views

      with_nts(args['bare'] == true) { compass_elevations(room, args, &done) }
    end

    def self.compass_elevations(room, args, &done)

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
        files << { 'wall' => side, 'name' => d.title, 'scale' => nts ? 'NTS' : "1:#{k}", 'files' => fs, 'openings' => openings_of(room).count { |o| o['side'] == side } }
        specs << scene_spec(room, :elevation, side, view, nil, dir, base)
      end
      scenes = args['scenes'] == false ? [] : make_scenes(specs, png: args['png'] != false)
      done.call(true, "#{files.size} elevation(s) of #{room.label}: #{files.map { |f| File.basename(f['files']['svg']) }.join(', ')} (folder #{dir})",
                'room' => room_summary(room), 'elevations' => files, 'scenes' => scenes, 'dir' => dir)
    end

    # a wall's view and what is seen in it: each stretch of the wall only as deep as the room is there
    def self.wall_shapes(geo, room, w)
      thick = wall_thick(room, w)
      shapes = w[:strips].flat_map do |t0, t1, depth|
        sv = view_wall(w, thick, t0, t1, depth)
        render(geo, sv, [sv[:lat][0], room.z0, sv[:lat][1], room.z1])
      end
      [view_wall(w, thick), shapes]
    end

    # ---- action: one elevation for every wall of the room, at any angle (walls: their numbers, default all)
    def self.room_wall_elevations(args, &done)
      fresh!
      room = find_room(args)
      with_nts(args['bare'] == true) { wall_elevations(room, args, &done) }
    end

    def self.wall_elevations(room, args, &done)
      all = walls_of(room.outline)
      asked = Array(args['walls'])
      pick = asked.map { |x| Integer(x, exception: false) }
      raise "walls must be numbers from 1 to #{all.size}" unless pick.all? { |x| x && x.between?(1, all.size) }

      walls = asked.empty? ? all : all.select { |w| pick.include?(w[:n]) }

      geo = geometry_checked(room)
      dir = out_dir(args, room)
      base = safe(room.label)
      files = []
      specs = []
      walls.each do |w|
        view, shapes = wall_shapes(geo, room, w)
        number = sheet_number('A-2', 10 + w[:n])
        k, d = fit_scale(room, ->(kk) { wall_elevation_drawing(room, shapes, w, view, all, kk, number) }, [420.0, 297.0])
        name = "#{base}_elevation_wall_#{w[:n]}"
        fs = write_drawing(room, d, dir, name, number, args)
        files << { 'wall' => w[:n], 'looking' => w[:bearing], 'length_mm' => w[:len].round, 'name' => d.title, 'scale' => nts ? 'NTS' : "1:#{k}", 'files' => fs, 'openings' => openings_on(room, w).size }
        mid = [(w[:a][0] + w[:b][0]) / 2.0, (w[:a][1] + w[:b][1]) / 2.0]
        shallow = w[:strips].map(&:last).min # the scene has one cut plane: at the room's shallowest reach, so it stays inside the room
        near = [mid[0] - (w[:v][0] * (shallow - 1)), mid[1] - (w[:v][1] * (shallow - 1)), room.z0]
        zc = room.z0 + (room.height / 2)
        specs << { name: "AI Elevation - #{room.label} - wall #{w[:n]}", plane_pt: near, plane_n: w[:v],
                   eye: [near[0] - (w[:v][0] * 1500), near[1] - (w[:v][1] * 1500), zc], target: [near[0] + (w[:v][0] * 1500), near[1] + (w[:v][1] * 1500), zc],
                   up: [0, 0, 1], width_mm: [w[:len], room.height / 2.0].max, height_mm: room.height, png: File.join(dir, "#{name}.png") } # (a narrow wall's picture is not a strip 16 000 px tall)
      end
      scenes = args['scenes'] == false ? [] : make_scenes(specs, png: args['png'] != false)
      done.call(true, "#{files.size} wall elevation(s) of #{room.label} (#{all.size} walls): #{files.map { |f| File.basename(f['files']['svg']) }.join(', ')} (folder #{dir})",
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

    # ---- action: the whole sheet of the room: plan, ceiling plan, two sections, its elevations (four compass views, or
    # one per wall of a room they cannot show, in rows of four), three schedules, title block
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
      walls = compass_room?(room.outline) ? nil : walls_of(room.outline)
      elev = if walls
               walls.to_h { |wl| [wl[:n], wall_shapes(geo, room, wl)] }
             else
               SIDES.to_h { |side| [side, render(geo, view_elevation(room, side), [lateral(room, side)[0], room.z0, lateral(room, side)[1], room.z1])] }
             end
      tables = schedule_tables(room)
      w = 841.0
      h = 594.0
      builders = lambda do |kk|
        [plan_drawing(room, geo, plan_shapes, kk, 'A-101'), rcp_drawing(room, rcp_shapes, kk, 'A-102')] +
          secs.each_with_index.map { |(side, at, sh), i| section_drawing(room, sh, side, at, kk, "A-30#{i + 1}", %w[A B][i]) } +
          (if walls
             walls.map { |wl| wall_elevation_drawing(room, elev[wl[:n]][1], wl, elev[wl[:n]][0], walls, kk, "A-2#{10 + wl[:n]}") }
           else
             SIDES.each_with_index.map { |side, i| elevation_drawing(room, elev[side], side, kk, "A-20#{i + 1}") }
           end)
      end
      tbl_svg = []
      tbl_h = 0.0
      tw_total = 0.0
      layout = nil
      SCALES.each do |kk|
        ds = builders.call(kk)
        exs = ds.map(&:extent)
        sizes = exs.map { |e| [(e[2] - e[0]) / kk, (e[3] - e[1]) / kk] }
        rows = sheet_rows(sizes, w - 36, 6.0) or next
        trows = tables.values.map { |_, r| [r.size, 18].min }.max + 1
        sh = (trows * 4.3) + 10
        next if 18 + rows.sum { |r| r[:h] + 6 } + 8 + sh + 14 > h

        layout = [kk, ds, exs, rows]
        break
      end
      raise 'The room is too large for one A1 sheet at 1:200: draw its views separately' unless layout

      kk, ds, exs, rows = layout
      s = [svg_open(w, h), %(<rect x="10" y="10" width="#{f(w - 20)}" height="#{f(h - 20)}" fill="none" stroke="#{INK}" stroke-width="0.8"/>)]
      rows.each do |r|
        r[:cells].each do |i, cx|
          d = ds[i]
          ex = exs[i]
          s.concat(svg_shapes(d.shapes, kk, ex[0], ex[3], 18 + cx, 18 + r[:y]))
          s << %(<text x="#{f(18 + cx)}" y="#{f(18 + r[:y] - 1.5)}" font-family="Arial" font-size="2.4" fill="#555">#{esc(d.number)}</text>)
        end
      end
      ty = 18 + rows.sum { |r| r[:h] + 6 } + 14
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

  module DrawingsAI
    # ---- actions: renovation phases on the model
    # phase_set: the selected groups and components become existing, demolish or new (clear: no phase, read as existing).
    def self.phase_set(args, &done)
      ph = args['phase'].to_s.strip.downcase
      raise "phase must be one of #{PHASES.join(', ')} or clear" unless PHASES.include?(ph) || ph == 'clear'

      sel = model.selection.to_a.select { |e| e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance) }
      raise 'Select the groups or components to mark (walls, partitions, fittings) first' if sel.empty?

      model.start_operation("Phase: #{ph}", true)
      sel.each { |e| ph == 'clear' ? e.delete_attribute(DICT, 'phase') : e.set_attribute(DICT, 'phase', ph) }
      model.commit_operation
      done.call(true, "#{sel.size} object(s) #{ph == 'clear' ? 'no longer phased' : "marked #{ph}"}. Draw with phase = existing, demolition or proposed.",
                'phase' => ph, 'count' => sel.size, 'counts' => phase_counts)
    end

    def self.phase_list(_args, &done)
      c = phase_counts
      done.call(true, c.empty? ? 'Nothing in the model is phased: every drawing shows it as existing' : c.map { |k, v| "#{v} #{k}" }.join(', '), 'counts' => c)
    end

    # groups and components with a phase of their own, anywhere in the model: { 'demolish' => 3, 'new' => 5 }
    def self.phase_counts
      out = Hash.new(0)
      walk = lambda do |ents|
        ents.each do |e|
          next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)

          ph = e.get_attribute(DICT, 'phase')
          out[ph] += 1 if ph
          walk.call(e.is_a?(Sketchup::Group) ? e.entities : e.definition.entities)
        end
      end
      walk.call(model.entities)
      out
    end
  end

  module Actions
    def self.drawings_rooms(args, &done) = guard(done) { DrawingsAI.list_rooms(args, &done) }
    def self.drawings_space_section(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { DrawingsAI.space_section(args, &done) } }
    def self.drawings_room_elevations(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { DrawingsAI.room_elevations(args, &done) } }
    def self.drawings_room_wall_elevations(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { DrawingsAI.room_wall_elevations(args, &done) } }
    def self.drawings_room_ceiling(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { DrawingsAI.room_ceiling(args, &done) } }
    def self.drawings_room_plan(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { DrawingsAI.room_plan(args, &done) } }
    def self.drawings_room_sheet(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { DrawingsAI.room_sheet(args, &done) } }
    def self.schedules_finish(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { DrawingsAI.schedules_finish(args, &done) } }
    def self.phase_set(args, &done) = guard(done) { DrawingsAI.phase_set(args, &done) }
    def self.phase_list(args, &done) = guard(done) { DrawingsAI.phase_list(args, &done) }
    def self.schedules_doors_windows(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { DrawingsAI.schedules_doors_windows(args, &done) } }
    def self.schedules_furniture(args, &done) = guard(done) { DrawingsAI.with_phase(args['phase']) { DrawingsAI.schedules_furniture(args, &done) } }
  end
end
