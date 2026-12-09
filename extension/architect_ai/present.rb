# frozen_string_literal: true

require 'json'
require 'fileutils'

module ArchitectAI
  # How a built house is SHOWN (owner, 2026-11-15: "see how beautiful these models are looking; those are not even renders,
  # those are just SketchUp models"). Nothing here changes the design: it sets the SketchUp display style, makes the
  # presentation scenes and 4K pictures, and composes sheets from the real model.
  # - style: the reference look (white, thin dark edges, textures, soft sun, ambient occlusion, grey poche), four variants,
  #   the user's own style remembered once and given back by restore;
  # - views: roof-off dollhouse axonometric and top-down plan per floor (scenes + PNG), per-room cut-away isometrics (PNG),
  #   per-room eye-level perspectives (scenes + PNG);
  # - room_axon_sheet: a cut-away room with leader-line callouts read from its real parts, and its main dimensions;
  # - furniture_sheet: top / front views with dimensions, an exploded axonometric, a perspective with callouts and a
  #   Material & Finishes legend from the piece's own materials;
  # - board: the room's dimensioned wall elevations (DrawingsAI) above matching eye-level views of the same walls.
  # Temporary model changes (cuts inside groups, hidden rooms, an exploded piece) are made inside an operation that is
  # aborted after the pictures are taken, so the model is never left changed.
  module Present
    SCENE = 'AI Present - '
    PREV_KEY = 'present_prev_style'
    CUR_KEY = 'present_style'
    CUT_MM = 2400.0 # walls of the dollhouse and the cut-aways are cut here (reference 09)
    EYE_MM = 1300.0
    W4K = 3840
    INK = '#1d1d1b'
    FONT = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif"

    def self.model = Sketchup.active_model
    def self.c(*a) = Sketchup::Color.new(*a)

    # ------------------------------------------------------------------ style
    BASE = {
      'DrawHorizon' => false, 'DrawGround' => false, 'DrawUnderground' => false, 'DisplayFog' => false,
      'EdgeDisplayMode' => 1, 'EdgeColorMode' => 1, 'DrawSilhouettes' => false, 'SilhouetteWidth' => 1, 'DrawDepthQue' => false,
      'ExtendLines' => false, 'DrawLineEnds' => false, 'JitterEdges' => false, 'DrawBackEdges' => false, 'DrawProfilesOnly' => false,
      'DrawHidden' => false, 'DrawHiddenGeometry' => false, 'DrawHiddenObjects' => false,
      'DisplaySketchAxes' => false, 'HideConstructionGeometry' => true, 'DisplayInstanceAxes' => false, 'DisplayWatermarks' => false,
      'SectionCutFilled' => true, 'SectionCutDrawEdges' => true, 'SectionCutWidth' => 2, 'DisplaySectionPlanes' => false, 'DisplaySectionCuts' => true,
      'SectionDefaultFillColor' => [176, 175, 171], 'SectionDefaultCutColor' => [34, 34, 32],
      'Texture' => true, 'RenderMode' => 2, 'DisplayColorByLayer' => false, 'MaterialTransparency' => true,
      'AmbientOcclusion' => true
    }.freeze
    SUN = { 'DisplayShadows' => true, 'UseSunForAllShading' => true, 'DisplayOnGroundPlane' => true, 'DisplayOnAllFaces' => true,
            'EdgesCastShadows' => false }.freeze
    VARIANTS = {
      'clean_white' => ['Clean white', { 'BackgroundColor' => [255, 255, 255], 'ForegroundColor' => [38, 37, 35] }, { 'Light' => 80, 'Dark' => 50 }],
      'linework' => ['Linework', { 'BackgroundColor' => [255, 255, 255], 'ForegroundColor' => [25, 25, 25], 'Texture' => false, 'RenderMode' => 5,
                                   'FaceFrontColor' => [255, 255, 255], 'FaceBackColor' => [255, 255, 255], 'SilhouetteWidth' => 2,
                                   'SectionDefaultFillColor' => [214, 214, 212] }, { 'Light' => 86, 'Dark' => 62 }],
      'presentation' => ['Presentation', { 'BackgroundColor' => [250, 249, 247], 'ForegroundColor' => [70, 66, 61], 'SilhouetteWidth' => 1 },
                         { 'Light' => 76, 'Dark' => 40 }],
      'dark_studio' => ['Dark studio', { 'BackgroundColor' => [32, 33, 36], 'ForegroundColor' => [22, 22, 22], 'SilhouetteWidth' => 1,
                                         'SectionDefaultFillColor' => [96, 96, 98] }, { 'Light' => 74, 'Dark' => 38 }]
    }.freeze

    def self.ser(v) = v.is_a?(Sketchup::Color) ? { 'rgba' => v.to_a } : v
    def self.des(v) = v.is_a?(Hash) && v['rgba'] ? c(*v['rgba']) : v

    # Sets one variant; only keys this SketchUp reports are written. Returns [set, missing].
    def self.apply_look(m, key)
      _label, ro_v, sun_v = VARIANTS.fetch(key)
      ro, si = m.rendering_options, m.shadow_info
      set, missing = [], []
      BASE.merge(ro_v).each do |k, v|
        next missing << k unless ro.keys.include?(k)

        ro[k] = v.is_a?(Array) ? c(*v) : v
        set << k
      end
      SUN.merge(sun_v).each do |k, v|
        next missing << k unless si.keys.include?(k)

        si[k] = v
        set << k
      end
      # mid-afternoon equinox sun: long enough shadows to read depth, high enough to light the rooms through the windows
      si['ShadowTime'] = Time.utc(2026, 3, 21, 14, 0) if si.keys.include?('ShadowTime')
      env = skydome(m)
      if env.respond_to?(:use_as_skydome=) # no sky behind the model (the image light still lights it and shows in reflections)
        env.use_as_skydome = false
        set << 'Environment skydome off'
      end
      m.set_attribute(DICT, CUR_KEY, key)
      [set, missing]
    end

    def self.skydome(m)
      m.respond_to?(:environments) ? m.environments.current : nil
    rescue StandardError
      nil
    end

    def self.snapshot(m)
      ro, si = m.rendering_options, m.shadow_info
      env = skydome(m)
      keys = (BASE.keys + VARIANTS.values.flat_map { |v| v[1].keys }).uniq
      skeys = (SUN.keys + %w[Light Dark ShadowTime]).uniq
      { 'rendering' => keys.select { |k| ro.keys.include?(k) }.to_h { |k| [k, ser(ro[k])] },
        'shadow' => skeys.select { |k| si.keys.include?(k) }.to_h { |k| [k, k == 'ShadowTime' ? si[k].to_i : si[k]] },
        'skydome' => env.respond_to?(:use_as_skydome?) ? env.use_as_skydome? : nil }
    end

    def self.status_data
      cur = model.get_attribute(DICT, CUR_KEY)
      { 'current' => cur, 'variants' => VARIANTS.map { |k, v| { 'id' => k, 'label' => v[0] } },
        'has_previous' => !model.get_attribute(DICT, PREV_KEY).nil?,
        'ambient_occlusion' => model.rendering_options.keys.include?('AmbientOcclusion') }
    end

    def self.style(args, &done)
      key = args['variant'].to_s
      return done.call(true, "Style: #{VARIANTS.dig(model.get_attribute(DICT, CUR_KEY).to_s, 0) || 'your own'}", status_data) if key.empty? || key == 'status'
      return done.call(false, "Unknown style #{key.inspect}: one of #{VARIANTS.keys.join(', ')}") unless VARIANTS[key]

      set = missing = nil
      Builder.operation(model, "Style: #{VARIANTS[key][0]}") do
        model.set_attribute(DICT, PREV_KEY, JSON.generate(snapshot(model))) unless model.get_attribute(DICT, PREV_KEY) # the user's own look, once
        set, missing = apply_look(model, key)
      end
      done.call(true, "#{VARIANTS[key][0]} style on (#{set.size} settings#{missing.empty? ? '' : "; this SketchUp lacks #{missing.join(', ')}"})",
                status_data.merge('set' => set, 'missing' => missing))
    end

    # a look taken by snapshot, put back
    def self.put_look(m, data)
      ro, si = m.rendering_options, m.shadow_info
      data['rendering'].each { |k, v| ro[k] = des(v) if ro.keys.include?(k) }
      data['shadow'].each { |k, v| si[k] = k == 'ShadowTime' ? Time.at(v.to_i).utc : v if si.keys.include?(k) }
      env = skydome(m)
      env.use_as_skydome = data['skydome'] if env.respond_to?(:use_as_skydome=) && [true, false].include?(data['skydome'])
    end

    def self.restore(_args, &done)
      prev = model.get_attribute(DICT, PREV_KEY)
      return done.call(true, 'Nothing to restore: the style was not changed by Present', status_data) unless prev

      data = JSON.parse(prev)
      Builder.operation(model, 'Restore my style') do
        put_look(model, data)
        model.attribute_dictionary(DICT)&.delete_key(PREV_KEY)
        model.attribute_dictionary(DICT)&.delete_key(CUR_KEY)
      end
      done.call(true, 'Your previous style is back', status_data)
    end

    # ------------------------------------------------------------------ geometry helpers (world mm arrays)
    def self.sub(a, b) = [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
    def self.add(a, b) = [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
    def self.mul(a, k) = [a[0] * k, a[1] * k, a[2] * k]
    def self.dot(a, b) = (a[0] * b[0]) + (a[1] * b[1]) + (a[2] * b[2])
    def self.cross(a, b) = [(a[1] * b[2]) - (a[2] * b[1]), (a[2] * b[0]) - (a[0] * b[2]), (a[0] * b[1]) - (a[1] * b[0])]

    def self.unit(a)
      l = Math.sqrt(dot(a, a))
      l.zero? ? a : mul(a, 1.0 / l)
    end

    def self.p3(a) = Geom::Point3d.new(a[0].mm, a[1].mm, a[2].mm)
    def self.box_pts(b) = [b[0], b[3]].product([b[1], b[4]], [b[2], b[5]])
    def self.wbox(e, tr) = DrawingsAI.bounds_mm(e.bounds, tr)

    # A camera as plain numbers: projection of world mm points to pixels of a W x H picture
    Cam = Struct.new(:eye, :target, :up, :persp, :fov, :height, :aspect) do
      def d = Present.unit(Present.sub(target, eye))
      def r = Present.unit(Present.cross(d, up))
      def u = Present.cross(r, d)

      def ndc(p)
        v = Present.sub(p, eye)
        x, y, z = Present.dot(v, r), Present.dot(v, u), Present.dot(v, d)
        if persp
          t = Math.tan(fov * Math::PI / 360.0)
          z <= 1 ? nil : [x / z / (t * aspect), y / z / t]
        else
          [x / (height / 2.0 * aspect), y / (height / 2.0)]
        end
      end

      def px(p, w, h)
        n = ndc(p) or return nil
        [(n[0] + 1) / 2.0 * w, (1 - n[1]) / 2.0 * h]
      end

      def su
        cam = Sketchup::Camera.new(Present.p3(eye), Present.p3(target), Geom::Vector3d.new(*up), persp, persp ? fov : 30.0)
        cam.height = height.mm unless persp
        cam.aspect_ratio = aspect if cam.respond_to?(:aspect_ratio=)
        # fov is the VERTICAL angle here (ndc, fov_for): SketchUp takes it as the horizontal one unless the camera says otherwise
        cam.fov = 2 * Math.atan(Math.tan(fov * Math::PI / 360.0) * aspect) * 180 / Math::PI if persp && !cam.fov_is_height?
        cam
      end
    end

    # parallel camera looking along dir, framing pts with a margin
    def self.fit_parallel(pts, dir, aspect, margin = 0.06, up: [0, 0, 1])
      cen = mul(pts.reduce([0, 0, 0]) { |s, p| add(s, p) }, 1.0 / pts.size)
      eye = sub(cen, mul(unit(dir), 200_000))
      cam = Cam.new(eye, cen, up, false, 30.0, 1.0, aspect)
      xs, ys = pts.map { |p| dot(sub(p, eye), cam.r) }, pts.map { |p| dot(sub(p, eye), cam.u) }
      shift = add(mul(cam.r, (xs.min + xs.max) / 2.0), mul(cam.u, (ys.min + ys.max) / 2.0))
      cam.eye = add(eye, shift)
      cam.target = add(cen, shift)
      cam.height = [ys.max - ys.min, (xs.max - xs.min) / aspect].max * (1 + (2 * margin))
      cam
    end

    # perspective camera from eye to target: the vertical fov that shows every point (nil when one is behind the eye)
    def self.fov_for(eye, target, pts, aspect, margin = 0.05)
      cam = Cam.new(eye, target, [0, 0, 1], true, 50.0, nil, aspect)
      m = pts.map do |p|
        v = sub(p, eye)
        z = dot(v, cam.d)
        return nil if z < 50

        [dot(v, cam.u).abs / z, dot(v, cam.r).abs / z / aspect].max
      end.max
      2 * Math.atan(m * (1 + margin)) * 180 / Math::PI
    end

    # how far (mm) one can look from p along dir before the first surface of the model (far when nothing is hit)
    def self.clear_mm(p, dir, far = 40_000.0)
      o = p3(p)
      hit = model.raytrace([o, Geom::Vector3d.new(*dir)], true)
      hit ? o.distance(hit[0]).to_mm : far
    rescue StandardError
      far
    end

    def self.shoot(cam, path, w, h)
      model.active_view.camera = cam.su
      model.active_view.write_image(filename: path, width: w.round, height: h.round, antialias: true, transparent: false)
      File.file?(path)
    end

    # the scene keeps the camera without a fixed aspect ratio (no grey bars in the viewport)
    def self.scene(name, cam, note)
      sc = cam.su
      sc.aspect_ratio = 0.0 if sc.respond_to?(:aspect_ratio=)
      model.active_view.camera = sc
      pg = model.pages[name]
      model.pages.erase(pg) if pg
      pg = model.pages.add(name, PAGE_USE_ALL)
      pg.description = note
      name
    end

    def self.out_dir(args, sub = nil)
      base = args['dir'].to_s
      if base.empty?
        title = model.title.to_s.empty? ? 'Untitled' : model.title
        base = model.path.to_s.empty? ? File.join(ENV['LOCALAPPDATA'] || Dir.tmpdir, 'ArchitectAI', 'present', "#{DrawingsAI.safe(title)}_present") : File.join(File.dirname(model.path), "#{title}_present")
      end
      d = sub ? File.join(base, sub) : base
      FileUtils.mkdir_p(d)
      d
    end

    def self.house! = House.find || raise('Build a house first (Design > AI plan): there is nothing to present')

    # rooms worth presenting: bedrooms, living, dining, kitchen, study ... (not halls, wardrobes, baths, utility); args rooms = ids / names
    MAIN = /bed|living|dining|kitchen|study|family|lounge|guest|office|drawing/i
    def self.pick_rooms(args)
      all = DrawingsAI.rooms
      raise 'Build a house first (Design > AI plan): there are no rooms' if all.empty?

      want = Array(args['rooms']).map(&:to_s).reject(&:empty?)
      return all.select { |r| r.type.to_s =~ MAIN && r.area_m2.to_f >= 6 } if want.empty? || want == ['all']

      want.map { |k| all.find { |r| r.id.to_s.casecmp?(k) } || all.find { |r| r.label.to_s.downcase.include?(k.downcase) } || raise("No room #{k.inspect}") }
    end

    def self.one_room(args)
      return DrawingsAI.find_room(args) if args['room'] || args['room_id'] || args['point_mm'] || DrawingsAI.selection_point

      all = DrawingsAI.rooms
      raise 'Build a house first: there are no rooms' if all.empty?

      all.select { |r| r.type.to_s =~ /bed/i }.max_by { |r| r.area_m2.to_f } || all.max_by { |r| r.area_m2.to_f }
    end

    # furniture and other placed things of a room: {ent, tr, bb (world mm), kind, name}
    def self.items(room)
      return [] unless room.zone

      room.zone.entities.filter_map do |e|
        next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
        next if e.hidden?

        ty, cat = e.get_attribute(DICT, 'type').to_s, e.get_attribute(DICT, 'category').to_s
        kind = DrawingsAI.classify(e, ty)
        { ent: e, tr: room.zone_tr, bb: wbox(e, room.zone_tr), kind: kind, cat: cat, type: ty, name: DrawingsAI.clean(e.name.to_s.empty? && e.respond_to?(:definition) ? e.definition.name : e.name, room) }
      end
    end

    def self.furniture(room) = items(room).select { |i| i[:type] == 'furniture' }
    def self.foot(bb) = (bb[3] - bb[0]) * (bb[4] - bb[1])
    def self.hero(room) = furniture(room).max_by { |i| foot(i[:bb]) * [i[:bb][5] - i[:bb][2], 300].max }

    def self.ceiling_mm(room)
      zs = items(room).select { |i| i[:cat] =~ /\ACeiling/i }.map { |i| i[:bb][2] }
      ((zs.max || (room.z1 - 6)) - room.z0).round
    end

    # the two walls to look at: per axis the side with more furniture against it (the bed head, the sofa back, the units)
    def self.back_sides(room)
      score = Hash.new(0.0)
      items(room).each do |i|
        b = i[:bb]
        next unless %i[furniture decor lighting].include?(i[:kind]) || i[:cat] =~ /Joinery|Kitchen|Wardrobe/i

        vol = foot(b) * [b[5] - b[2], 50].max
        score['W'] += vol if b[0] - room.x0 < 700
        score['E'] += vol if room.x1 - b[3] < 700
        score['S'] += vol if b[1] - room.y0 < 700
        score['N'] += vol if room.y1 - b[4] < 700
      end
      [score['W'] >= score['E'] ? 'W' : 'E', score['N'] >= score['S'] ? 'N' : 'S']
    end

    # ------------------------------------------------------------------ temporary model changes
    def self.temporarily
      model.start_operation('ARCHITECT AI: presentation (temporary)', true)
      yield
    ensure
      model.abort_operation
    end

    # an active section plane in the given entities (point / normal given in world mm, turned into that context)
    def self.cut(ents, tr, point, normal)
      inv = tr.inverse
      sp = ents.add_section_plane([p3(point).transform(inv), Geom::Vector3d.new(*normal).transform(inv)])
      ents.active_section_plane = sp
      sp
    end

    def self.storeys(house) = House.storey_groups(house)

    # cuts away the two near walls of a room: one plane in the house, one in every storey (nested planes all cut);
    # the other rooms are hidden. top_mm: also cut horizontally there (nil keeps the ceiling).
    def self.open_room(house, room, near_x, near_y, top_mm)
      htr = house.transformation
      ny = near_y == 'S' ? [[0, room.y0 + 40, 0], [0, 1, 0]] : [[0, room.y1 - 40, 0], [0, -1, 0]]
      nx = near_x == 'W' ? [[room.x0 + 40, 0, 0], [1, 0, 0]] : [[room.x1 - 40, 0, 0], [-1, 0, 0]]
      cut(house.entities, htr, *ny)
      storeys(house).each do |s|
        cut(s.entities, htr * s.transformation, *nx)
        s.entities.grep(Sketchup::Group).each do |z|
          z.hidden = true if z.get_attribute(DICT, 'zone') == 'room' && z.get_attribute(DICT, 'room_id') != room.id
        end
      end
      cut(model.entities, IDENTITY, [0, 0, top_mm], [0, 0, -1]) if top_mm
      clear_corner(house, room, near_x, near_y)
    end

    # The fill of an outer section plane is not clipped by a plane in a nested group: the near-near corner of the walls,
    # cut away by the inner plane, would still stand as a grey post. Its wall geometry is removed (temporary step only).
    def self.clear_corner(house, room, near_x, near_y)
      bx = near_x == 'W' ? [room.x0 - 800, room.x0 + 60] : [room.x1 - 60, room.x1 + 800]
      by = near_y == 'N' ? [room.y1 - 60, room.y1 + 800] : [room.y0 - 800, room.y0 + 60]
      blk = [bx[0], by[0], room.z0 - 900, bx[1], by[1], room.z1 + 900]
      storeys(house).each do |s|
        s.entities.grep(Sketchup::Group).select { |z| z.get_attribute(DICT, 'zone') == 'shell' }.each do |sh|
          sh.entities.grep(Sketchup::Group).select { |g| g.get_attribute(DICT, 'category').to_s =~ /\AWall/i }.each do |g|
            tr = house.transformation * s.transformation * sh.transformation * g.transformation
            b = wbox(g, house.transformation * s.transformation * sh.transformation)
            next unless b[0] < blk[3] && b[3] > blk[0] && b[1] < blk[4] && b[4] > blk[1]

            ents = g.entities
            inv = tr.inverse
            cutter = ents.add_group
            pts = box_pts(blk).map { |q| p3(q).transform(inv) }
            lo = Geom::Point3d.new(pts.map(&:x).min, pts.map(&:y).min, pts.map(&:z).min)
            hi = Geom::Point3d.new(pts.map(&:x).max, pts.map(&:y).max, pts.map(&:z).max)
            f = cutter.entities.add_face([lo.x, lo.y, lo.z], [hi.x, lo.y, lo.z], [hi.x, hi.y, lo.z], [lo.x, hi.y, lo.z])
            f.pushpull(f.normal.z.negative? ? -(hi.z - lo.z) : (hi.z - lo.z))
            ents.intersect_with(false, IDENTITY, ents, IDENTITY, false, cutter.entities.to_a)
            cutter.erase!
            inside = lambda do |e|
              c = e.bounds.center
              c.x > lo.x && c.x < hi.x && c.y > lo.y && c.y < hi.y
            end
            ents.erase_entities(ents.grep(Sketchup::Face).select { |x| inside.call(x) })
            ents.erase_entities(ents.grep(Sketchup::Edge).select { |x| x.faces.empty? || inside.call(x) })
          end
        end
      end
    rescue StandardError => e
      warn "ARCHITECT AI present: corner not cleared (#{e.message})"
    end

    # the room as a box for framing and clipping: the back walls included, the near walls cut
    def self.room_box(room, bx, by, top)
      wt = 250.0
      [bx == 'W' ? room.x0 - wt : room.x0 + 40, by == 'S' ? room.y0 - wt : room.y0 + 40, room.z0 - 220,
       bx == 'E' ? room.x1 + wt : room.x1 - 40, by == 'N' ? room.y1 + wt : room.y1 - 40, top]
    end

    def self.hull(pts)
      pts = pts.uniq.sort
      return pts if pts.size < 3

      cr = ->(o, a, b) { ((a[0] - o[0]) * (b[1] - o[1])) - ((a[1] - o[1]) * (b[0] - o[0])) }
      lo, up = [], []
      pts.each { |p| lo.pop while lo.size >= 2 && cr.call(lo[-2], lo[-1], p) <= 0; lo << p }
      pts.reverse_each { |p| up.pop while up.size >= 2 && cr.call(up[-2], up[-1], p) <= 0; up << p }
      lo[0...-1] + up[0...-1]
    end

    # a picture cut to the outline of the room box (white around it): through the browser, like the drawings
    def self.clip_png(raw, out, poly, w, h)
      pts = poly.map { |x, y| "#{x.round(1)},#{y.round(1)}" }.join(' ')
      svg = out.sub(/\.png\z/i, '.clip.svg')
      File.write(svg, %(<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="#{w}" height="#{h}" viewBox="0 0 #{w} #{h}">) +
                      %(<defs><clipPath id="c"><polygon points="#{pts}"/></clipPath></defs><rect width="#{w}" height="#{h}" fill="#fff"/>) +
                      %(<image href="#{File.basename(raw)}" width="#{w}" height="#{h}" clip-path="url(#c)"/></svg>))
      ok = DrawingsAI.svg_to_png(svg, out, w * 25.4 / 96, h * 25.4 / 96)
      FileUtils.rm_f(svg)
      ok
    end

    # ------------------------------------------------------------------ views
    def self.views(args, &done)
      house = house!
      DrawingsAI.fresh!
      kinds = Array(args['kinds']).map(&:to_s)
      kinds = %w[dollhouse plan cutaway eye] if kinds.empty?
      rooms = kinds.intersect?(%w[cutaway eye]) ? pick_rooms(args) : []
      dir = out_dir(args, 'views')
      w = (args['width'] || W4K).to_i.clamp(800, 7680)
      h = (w * 9 / 16.0).round
      cut_mm = (args['cut_mm'] || CUT_MM).to_f
      look = args['style'].to_s
      look = model.get_attribute(DICT, CUR_KEY) || 'clean_white' unless VARIANTS[look]
      view = model.active_view
      saved_cam = view.camera
      shots, scenes, notes = [], [], []
      quiet = args['pictures_only'] == true # (present_deck) pictures only: no scenes made or removed, the style put back after
      before = snapshot(model) if quiet
      model.start_operation('ARCHITECT AI: presentation views', true)
      begin
        model.set_attribute(DICT, PREV_KEY, JSON.generate(snapshot(model))) unless quiet || model.get_attribute(DICT, PREV_KEY)
        apply_look(model, look)
        unless quiet
          model.pages.to_a.select { |pg| pg.name.start_with?(SCENE) }.each { |pg| model.pages.erase(pg) }
          model.entities.grep(Sketchup::SectionPlane).select { |s| s.get_attribute(DICT, 'type') == 'present_cut' }.each(&:erase!)
        end
        levels = House.read(house, 'storeys', []).reject { |s| s['name'].to_s =~ /roof/i }
        hb = DrawingsAI.bounds_mm(house.bounds, IDENTITY)
        levels.each do |st|
          z0 = st['z'].to_f
          next unless kinds.intersect?(%w[dollhouse plan])

          sp = model.entities.add_section_plane([p3([0, 0, z0 + cut_mm]), Geom::Vector3d.new(0, 0, -1)])
          sp.set_attribute(DICT, 'type', 'present_cut')
          sp.name = "AI Present cut - #{st['name']}" if sp.respond_to?(:name=)
          model.entities.active_section_plane = sp
          box = [hb[0], hb[1], z0 - 450, hb[3], hb[4], z0 + cut_mm]
          tag = DrawingsAI.safe(st['name'].to_s.downcase)
          if kinds.include?('dollhouse')
            cam = fit_parallel(box_pts(box), [-1.0, 1.15, -1.05], w.to_f / h, 0.05)
            f = File.join(dir, "dollhouse_#{tag}.png")
            shots << { 'kind' => 'dollhouse', 'name' => "Dollhouse - #{st['name']}", 'png' => f, 'ok' => shoot(cam, f, w, h) }
            scenes << scene("#{SCENE}Dollhouse #{st['name']}", cam, "Roof-off axonometric, walls cut at #{cut_mm.round} mm") unless quiet
          end
          if kinds.include?('plan')
            cam = fit_parallel(box_pts(box), [0, 0, -1], w.to_f / h, 0.04, up: [0, 1, 0])
            f = File.join(dir, "plan_#{tag}.png")
            si = model.shadow_info
            gp = si['DisplayOnGroundPlane']
            si['DisplayOnGroundPlane'] = false # straight down, the house's shadow on the ground is a grey slab beside the plan
            shots << { 'kind' => 'plan', 'name' => "Plan - #{st['name']}", 'png' => f, 'ok' => shoot(cam, f, w, h) }
            scenes << scene("#{SCENE}Plan #{st['name']}", cam, 'Top-down plan with furniture and shadows') unless quiet
            si['DisplayOnGroundPlane'] = gp
          end
          model.entities.active_section_plane = nil
          sp.erase! if quiet
        end
        # rooms of the same name on two storeys (Bedroom, Living) get the storey in their name: one file and one scene each
        rl = ->(r) { rooms.count { |o| o.label == r.label } > 1 ? "#{r.label} #{r.storey}" : r.label }
        if kinds.include?('eye')
          rooms.each do |room|
            list = eye_views(room, w.to_f / h, (args['per_room'] || 3).to_i.clamp(1, 4))
            notes << "#{rl.call(room)}: no standpoint clear of the furniture" if list.empty?
            list.each_with_index do |cam, i|
              f = File.join(dir, "eye_#{DrawingsAI.safe(rl.call(room).downcase)}_#{i + 1}.png")
              shots << { 'kind' => 'eye', 'room' => room.id, 'name' => "#{rl.call(room)} - view #{i + 1}", 'png' => f, 'ok' => shoot(cam, f, w, h) }
              scenes << scene("#{SCENE}#{rl.call(room)} view #{i + 1}", cam, "Eye level #{EYE_MM.round} mm, two-point perspective") unless quiet
            end
          end
        end
        view.camera = saved_cam
        put_look(model, before) if quiet
        model.commit_operation
      rescue StandardError
        model.abort_operation
        raise
      end
      if kinds.include?('cutaway')
        rooms.each do |room|
          f = File.join(dir, "cutaway_#{DrawingsAI.safe(rl.call(room).downcase)}.png")
          ok = cutaway(house, room, f, w, (w * 0.75).round, cut_mm)
          shots << { 'kind' => 'cutaway', 'room' => room.id, 'name' => "#{rl.call(room)} - cut-away", 'png' => f, 'ok' => ok }
        end
        view.camera = saved_cam
      end
      shots.each do |s|
        next unless s['ok']

        s['check'] = Package.check_image(s['png']) # its size test is for the package's own size: here a picture passes when it is not blank
        s['check']['ok'] = s['check']['spread'].to_f > 4 && s['check']['width'].to_i >= 800
      end
      bad = shots.reject { |s| s['ok'] && s.dig('check', 'ok') }
      done.call(bad.empty? && !shots.empty?, "#{shots.size} pictures (#{w} px wide) and #{scenes.size} scenes in #{dir}" \
                                              "#{bad.empty? ? '' : "; #{bad.size} failed: #{bad.map { |s| s['name'] }.join(', ')}"}#{notes.empty? ? '' : "; #{notes.join('; ')}"}",
                'dir' => dir, 'images' => shots, 'scenes' => scenes, 'style' => look, 'notes' => notes)
    end

    # per-room cut-away isometric: two near walls cut, ceiling cut at cut_mm, other rooms hidden, clipped to the room
    def self.cutaway(house, room, path, w, h, cut_mm)
      bx, by = back_sides(room)
      nx, ny = bx == 'W' ? 'E' : 'W', by == 'N' ? 'S' : 'N'
      dirv = [nx == 'E' ? -1.0 : 1.0, ny == 'S' ? 1.0 : -1.0, -1.15] # looking from the near corner, down at ~39 degrees
      box = room_box(room, bx, by, room.z0 + cut_mm)
      cam = fit_parallel(box_pts(box), dirv, w.to_f / h, 0.05)
      raw = path.sub(/\.png\z/i, '.raw.png')
      ok = false
      temporarily do
        open_room(house, room, nx, ny, room.z0 + cut_mm)
        ok = shoot(cam, raw, w, h)
      end
      return false unless ok

      poly = hull(box_pts(box).map { |p| cam.px(p, w, h) })
      done = clip_png(raw, path, poly, w, h)
      done ? FileUtils.rm_f(raw) : FileUtils.mv(raw, path)
      File.file?(path)
    end

    # eye-level standpoints: room corners and wall middles 450 mm in, never inside furniture, looking across the room past
    # the main piece with the verticals straight; the main piece must be whole in the picture. Best first.
    def self.eye_views(room, aspect, n)
      hero_i = hero(room)
      solid = items(room).select { |i| %i[furniture decor other].include?(i[:kind]) && i[:bb][5] - i[:bb][2] > 250 && i[:cat] !~ /Rug|Curtain/i }
      z = room.z0 + EYE_MM
      inset = 450.0
      xs = [room.x0 + inset, room.cx, room.x1 - inset]
      ys = [room.y0 + inset, room.cy, room.y1 - inset]
      cands = xs.product(ys).reject { |x, y| x == room.cx && y == room.cy }
      hc = hero_i ? [(hero_i[:bb][0] + hero_i[:bb][3]) / 2.0, (hero_i[:bb][1] + hero_i[:bb][4]) / 2.0] : [room.cx, room.cy]
      out = cands.filter_map do |x, y|
        next unless DrawingsAI.in_poly?(x, y, room.outline)
        next if solid.any? { |i| x > i[:bb][0] - 200 && x < i[:bb][3] + 200 && y > i[:bb][1] - 200 && y < i[:bb][4] + 200 }

        opp = [room.x0 + room.x1 - x, room.y0 + room.y1 - y]
        aim = [(opp[0] + hc[0]) / 2.0, (opp[1] + hc[1]) / 2.0]
        next if Math.hypot(aim[0] - x, aim[1] - y) < 900

        eye, target = [x, y, z], [aim[0], aim[1], z]
        dd = Math.hypot(aim[0] - x, aim[1] - y)
        open_mm = clear_mm(eye, [(aim[0] - x) / dd, (aim[1] - y) / dd, 0])
        next if open_mm < 1800 # looking straight into a partition or a wall: no picture
        need = hero_i ? fov_for(eye, target, box_pts(hero_i[:bb]), aspect) : 50.0
        whole = need && need <= 64
        fov = [[need || 64, 46.0].max, 64.0].min
        fov = [fov, 68.0].max if open_mm < 3500 # a short run to the far wall: a wider lens so the view shows the room, not one wall
        dist = hero_i ? Math.hypot(hc[0] - x, hc[1] - y) / 1000.0 : 1.0
        [Cam.new(eye, target, [0, 0, 1], true, fov, nil, aspect), (whole ? 10 : 0) + dist - ((fov - 50).abs / 20.0) + (([open_mm, 9000].min / 3000.0))]
      end
      picked = []
      out.sort_by { |_c, s| -s }.each do |cam, _s|
        next if picked.any? { |p| Math.hypot(p.eye[0] - cam.eye[0], p.eye[1] - cam.eye[1]) < 1500 }

        picked << cam
        break if picked.size >= n
      end
      picked
    end

    # ------------------------------------------------------------------ sheets: shared SVG pieces
    def self.esc(s) = s.to_s.gsub('&', '&amp;').gsub('<', '&lt;').gsub('>', '&gt;').gsub('"', '&quot;')
    def self.f1(v) = v.round(2)

    def self.text(x, y, s, size: 2.6, anchor: 'start', weight: 400, fill: INK, rot: nil, spacing: 0.15)
      tr = rot ? %( transform="rotate(#{f1(rot)} #{f1(x)} #{f1(y)})") : ''
      %(<text x="#{f1(x)}" y="#{f1(y)}" font-size="#{size}" font-weight="#{weight}" text-anchor="#{anchor}" letter-spacing="#{spacing}" fill="#{fill}"#{tr}>#{esc(s)}</text>)
    end

    def self.line(a, b, w: 0.18, color: INK, dash: nil)
      %(<line x1="#{f1(a[0])}" y1="#{f1(a[1])}" x2="#{f1(b[0])}" y2="#{f1(b[1])}" stroke="#{color}" stroke-width="#{w}"#{dash ? %( stroke-dasharray="#{dash}") : ''}/>)
    end

    # an aligned dimension between two sheet points, offset by off (mm, to the left of a->b), with ticks and its value
    def self.dim(a, b, off, label, size: 2.4)
      dx, dy = b[0] - a[0], b[1] - a[1]
      l = Math.hypot(dx, dy)
      return '' if l < 4

      nx, ny = -dy / l * off, dx / l * off
      a2, b2 = [a[0] + nx, a[1] + ny], [b[0] + nx, b[1] + ny]
      ang = Math.atan2(dy, dx) * 180 / Math::PI
      ang += 180 if ang > 90 || ang < -90
      t = ->(p) { line([p[0] - (dx / l * 1.2) + (dy / l * 1.2), p[1] - (dy / l * 1.2) - (dx / l * 1.2)], [p[0] + (dx / l * 1.2) - (dy / l * 1.2), p[1] + (dy / l * 1.2) + (dx / l * 1.2)], w: 0.3) }
      mid = [(a2[0] + b2[0]) / 2 + (nx / off.abs * 1.6 * (off.positive? ? 1 : -1)), (a2[1] + b2[1]) / 2 + (ny / off.abs * 1.6 * (off.positive? ? 1 : -1))]
      line(a, a2, w: 0.12, color: '#555') + line(b, b2, w: 0.12, color: '#555') + line(a2, b2, w: 0.2) + t.call(a2) + t.call(b2) +
        text(mid[0], mid[1] + (size / 3), label, size: size, anchor: 'middle', rot: ang, weight: 500)
    end

    def self.mm_text(v) = "#{v.round} mm"

    def self.sheet(w, h, body)
      %(<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="#{w}mm" height="#{h}mm" viewBox="0 0 #{w} #{h}" font-family="#{FONT}">) +
        %(<rect width="#{w}" height="#{h}" fill="#fff"/>#{body}</svg>)
    end

    def self.image(file, x, y, w, h, clip: nil)
      cp = clip ? %( clip-path="url(##{clip})") : ''
      %(<image href="#{esc(File.basename(file))}" x="#{f1(x)}" y="#{f1(y)}" width="#{f1(w)}" height="#{f1(h)}" preserveAspectRatio="xMidYMid meet"#{cp}/>)
    end

    def self.title_block(w, h, title, sub)
      x = w - 120
      %(<g>#{line([x, h - 24], [w - 10, h - 24], w: 0.35)}#{text(x, h - 17, title.upcase, size: 4.2, weight: 600, spacing: 0.4)}) +
        %(#{text(x, h - 11.5, sub, size: 2.4, fill: '#555')}#{text(x, h - 7, "ARCHITECT AI  ·  #{Time.now.strftime('%d %b %Y')}  ·  not to scale", size: 2.1, fill: '#888', spacing: 0.3)}</g>)
    end

    # leader-line callouts in a column at x_col: labels keep the top-to-bottom order of their anchors, spaced >= gap
    def self.callouts(list, x_col, y0, y1, side: :right, gap: 9.0)
      return '' if list.empty?

      list = list.sort_by { |c| c[:at][1] }
      ys = list.map { |c| c[:at][1].clamp(y0, y1) }
      ys.each_index { |i| ys[i] = [ys[i], ys[i - 1] + gap].max if i.positive? }
      over = ys.last - y1
      if over.positive?
        ys.map! { |y| y - over }
        (ys.size - 2).downto(0) { |i| ys[i] = [ys[i], ys[i + 1] - gap].min }
      end
      elbow = side == :right ? x_col - 4 : x_col + 4
      list.each_with_index.map do |c, i|
        y = ys[i]
        tx = side == :right ? x_col : x_col
        lines = c[:label].scan(/.{1,30}(?:\s|\z)/).map(&:strip).reject(&:empty?).first(2)
        %(<circle cx="#{f1(c[:at][0])}" cy="#{f1(c[:at][1])}" r="0.7" fill="#{INK}"/>) +
          line(c[:at], [elbow, y], w: 0.16) + line([elbow, y], [side == :right ? tx - 1 : tx + 1, y], w: 0.16) +
          lines.each_with_index.map { |l, j| text(side == :right ? tx : tx, y + 0.9 + (j * 3.2), l, size: 2.5, anchor: side == :right ? 'start' : 'end', weight: 500, spacing: 0.25) }.join
      end.join
    end

    def self.write_sheet(dir, base, svg, w, h, pdf: true)
      files = { 'svg' => File.join(dir, "#{base}.svg") }
      File.write(files['svg'], svg, encoding: 'utf-8')
      png = File.join(dir, "#{base}.png")
      files['png'] = png if DrawingsAI.svg_to_png(files['svg'], png, w, h, 2.0)
      pdfp = File.join(dir, "#{base}.pdf")
      files['pdf'] = pdfp if pdf && DrawingsAI.svg_to_pdf(files['svg'], pdfp, w, h)
      files
    end

    # the material covering most of a part (faces and nested parts, two levels down); nil for none
    def self.materials_of(e, depth = 0, tr = IDENTITY, acc = Hash.new(0.0), inherit = nil)
      ents = e.respond_to?(:definition) ? e.definition.entities : e.entities
      own = e.material || inherit
      ents.each do |x|
        if x.is_a?(Sketchup::Face)
          m = x.material || own
          acc[m] += x.area if m
        elsif depth < 3 && (x.is_a?(Sketchup::Group) || x.is_a?(Sketchup::ComponentInstance)) && !x.hidden?
          materials_of(x, depth + 1, tr, acc, x.material || own)
        end
      end
      acc
    end

    GENERIC_MAT = /\A(<?auto>?|\d+|material\d*|default|untitled\w*|group\d*)\z/i

    # a plain colour word for a SketchUp colour
    def self.color_word(c)
      return 'neutral' unless c

      r, g, b = c.red, c.green, c.blue
      v = [r, g, b].max
      mn = [r, g, b].min
      return(v > 215 ? 'white' : v > 160 ? 'light grey' : v > 95 ? 'grey' : 'charcoal') if v - mn < 18

      d = (v - mn).to_f
      h = if v == r then (60 * ((g - b) / d)) % 360 elsif v == g then (60 * (((b - r) / d) + 2)) elsif d.zero? then 0 else (60 * (((r - g) / d) + 4)) end
      sat = d / v
      return(v > 190 ? 'cream' : 'taupe') if h.between?(20, 65) && sat < 0.3

      case h
      when 0...20, 340..360 then 'red'
      when 20...45 then v < 170 ? 'brown' : 'orange'
      when 45...70 then 'sand'
      when 70...165 then 'green'
      when 165...200 then 'teal'
      when 200...260 then 'blue'
      when 260...300 then 'purple'
      else 'pink'
      end
    end

    def self.mat_name(m)
      return nil unless m

      s = (m.respond_to?(:display_name) ? m.display_name : m.name).to_s.sub(/\AAI\s+/i, '').tr('_', ' ')
      s = s.sub(/\s*\[.*\]\z/, '').sub(/\s*#\d+\z/, '').sub(/\s+\d+\z/, '').strip
      s = s.delete('[]').sub(/\s+\d+\z/, '').strip if s.include?('[')
      # an unnamed or numbered import material gets an honest description, never <AUTO> or 138813
      return "#{m.texture ? 'Textured finish' : 'Painted finish'}, #{color_word(m.color)}" if s.empty? || s =~ GENERIC_MAT

      s
    end

    def self.main_mat(e) = mat_name(materials_of(e).max_by { |_m, a| a }&.first)

    # ------------------------------------------------------------------ labelled axonometric room section sheet
    def self.room_axon_sheet(args, &done)
      house = house!
      DrawingsAI.fresh!
      room = one_room(args)
      dir = out_dir(args, "sheets/#{DrawingsAI.safe(room.label)}")
      bx, by = back_sides(room)
      nx, ny = bx == 'W' ? 'E' : 'W', by == 'N' ? 'S' : 'N'
      ch = ceiling_mm(room)
      top = room.z0 + ch + 160
      box = room_box(room, bx, by, top)
      pts = box_pts(box)
      # perspective from outside the near corner, eye between floor and ceiling: the floor and the ceiling both show
      ncx, ncy = nx == 'E' ? room.x1 : room.x0, ny == 'S' ? room.y0 : room.y1
      out = unit([ncx - room.cx, ncy - room.cy, 0])
      target = [room.cx, room.cy, room.z0 + (ch * 0.45)]
      cam = nil
      [1.6, 2.0, 2.5, 3.1, 3.8].each do |k|
        dist = Math.hypot(room.x1 - room.x0, room.y1 - room.y0) * k
        eye = add([room.cx, room.cy, room.z0 + (ch * 0.62)], mul(out, dist))
        fov = fov_for(eye, target, pts, 1.0, 0.04)
        cam = Cam.new(eye, target, [0, 0, 1], true, fov, nil, 1.0) if fov
        break if fov && fov <= 34
      end
      raise "No camera position frames #{room.label}" unless cam

      size = (args['width'] || 2600).to_i.clamp(1000, 6000)
      raw = File.join(dir, "#{DrawingsAI.safe(room.label)}_axon.png")
      saved = model.active_view.camera
      ok = false
      temporarily do
        apply_look(model, VARIANTS[model.get_attribute(DICT, CUR_KEY).to_s] ? model.get_attribute(DICT, CUR_KEY) : 'clean_white')
        open_room(house, room, nx, ny, nil)
        ok = shoot(cam, raw, size, size)
      end
      model.active_view.camera = saved
      raise 'The picture of the room could not be written' unless ok

      # sheet A3 landscape, image square at left
      sw, sh = 420.0, 297.0
      ix, iy, is = 14.0, 16.0, 266.0
      at = lambda do |p|
        q = cam.px(p, size, size)
        q && [ix + (q[0] / size * is), iy + (q[1] / size * is)]
      end
      poly = hull(pts.filter_map { |p| at.call(p) })
      body = +%(<defs><clipPath id="room"><polygon points="#{poly.map { |x, y| "#{f1(x)},#{f1(y)}" }.join(' ')}"/></clipPath></defs>)
      body << image(raw, ix, iy, is, is, clip: 'room')
      body << %(<polygon points="#{poly.map { |x, y| "#{f1(x)},#{f1(y)}" }.join(' ')}" fill="none" stroke="#{INK}" stroke-width="0.3"/>)
      labels = axon_labels(room, house, bx, by, ny, ch).filter_map do |lab|
        q = at.call(lab[:p])
        q && DrawingsAI.in_poly?(q[0], q[1], poly) ? { at: q, label: lab[:label] } : nil
      end
      labels = labels.group_by { |l| l[:label] }.map { |_k, v| v.first }.first(13)
      body << callouts(labels, 300, 26, 262)
      # dimensions: room width and depth along the tops of the back walls, ceiling height at the outer back corner
      xb = bx == 'W' ? room.x0 : room.x1
      yb = by == 'N' ? room.y1 : room.y0
      ztop = room.z0 + ch
      wa, wb = at.call([room.x0, yb, ztop]), at.call([room.x1, yb, ztop])
      da, db = at.call([xb, room.y0, ztop]), at.call([xb, room.y1, ztop])
      ha, hb = at.call([xb, yb, room.z0]), at.call([xb, yb, ztop])
      sgn = ->(a, b) { (a[0] - b[0]).abs > (a[1] - b[1]).abs ? (a[0] < b[0] ? 1 : -1) : (a[1] > b[1] ? 1 : -1) }
      body << dim(wa, wb, 9 * sgn.call(wa, wb), "ROOM WIDTH  #{mm_text(room.x1 - room.x0)}") if wa && wb
      body << dim(da, db, 9 * sgn.call(da, db), "ROOM DEPTH  #{mm_text(room.y1 - room.y0)}") if da && db
      if ha && hb
        outer = [ix + is / 2.0 > ha[0] ? -1 : 1].first
        body << dim(ha, hb, 7 * outer * (hb[1] < ha[1] ? 1 : -1), "CEILING HEIGHT  #{mm_text(ch)}")
      end
      hi = hero(room)
      if hi
        b = hi[:bb]
        corner = [nx == 'E' ? b[3] : b[0], ny == 'S' ? b[1] : b[4]]
        fa, fb = at.call([corner[0], corner[1], b[2]]), at.call([corner[0], corner[1], b[5]])
        body << dim(fa, fb, -5, "#{hi[:name].upcase} HEIGHT #{(b[5] - b[2]).round}", size: 2.0) if fa && fb
      end
      body << text(14, 11, "#{room.label.upcase}  —  AXONOMETRIC SECTION", size: 4.6, weight: 600, spacing: 0.5)
      body << title_block(sw, sh, room.label, "#{room.storey}  ·  #{((room.x1 - room.x0) / 1000.0).round(2)} x #{((room.y1 - room.y0) / 1000.0).round(2)} m  ·  ceiling #{(ch / 1000.0).round(2)} m")
      base = "#{DrawingsAI.safe(room.label)}_axon_section_sheet"
      files = write_sheet(dir, base, sheet(sw, sh, body), sw, sh, pdf: args['pdf'] != false)
      done.call(files.key?('png'), "Axonometric section sheet of #{room.label}: #{labels.size} callouts from its parts#{files['pdf'] ? ', SVG + PNG + PDF' : ', SVG + PNG'} in #{dir}",
                'room' => DrawingsAI.room_summary(room), 'files' => files, 'image' => raw, 'callouts' => labels.map { |l| l[:label] }, 'dir' => dir)
    end

    # labels and 3D anchor points of the parts of a room (what the room really has; nothing typed)
    def self.axon_labels(room, house, bx, by, ny, ch)
      out = []
      yb = by == 'N' ? room.y1 - 8 : room.y0 + 8
      xb = bx == 'W' ? room.x0 + 8 : room.x1 - 8
      near = [bx == 'W' ? room.x1 : room.x0, by == 'N' ? room.y0 : room.y1]
      far = [bx == 'W' ? room.x0 : room.x1, by == 'N' ? room.y1 : room.y0]
      lerp = ->(t) { [near[0] + ((far[0] - near[0]) * t), near[1] + ((far[1] - near[1]) * t)] }
      prio = ->(c) { { ceiling: 0, wallfin: 1, decor: 2, lighting: 3, furniture: 4, other: 6, floorfin: 7, trim: 8 }.fetch(c, 9) }
      items(room).sort_by { |i| [prio.call(i[:kind]), -foot(i[:bb])] }.each do |i|
        b = i[:bb]
        cen = [(b[0] + b[3]) / 2.0, (b[1] + b[4]) / 2.0]
        mat = main_mat(i[:ent])
        cat = i[:cat]
        lab, p = case
                 when i[:type] == 'furniture' then [i[:name], [cen[0], cen[1], b[2] + ((b[5] - b[2]) * 0.7)]]
                 when cat =~ /\AFloor finish\s*-\s*(.+)/i then ["#{Regexp.last_match(1)} flooring on RCC slab", [*lerp.call(0.22), b[5]]]
                 when cat =~ /\ACeiling\s*-\s*(.+)/i then ["Ceiling #{Regexp.last_match(1)}#{mat ? " (#{mat})" : ''}", [cen[0], cen[1], b[2]]]
                 when cat =~ /\ACeiling/i then ["Ceiling: #{mat || cat.sub(/\ACeiling\s*/i, '').delete('()')}", [*lerp.call(0.75), b[2]]]
                 when cat =~ /wall lining|\AFinish/i then ["Wall finish: #{mat || 'paint'}", [(room.x0 + room.x1) / 2.0 * 0 + (bx == 'W' ? (room.x0 + room.x1) / 2.0 : (room.x0 + room.x1) / 2.0), yb, room.z0 + (ch * 0.72)]]
                 when cat =~ /\AStyling\s*-\s*Rug/i then ['Rug', [(b[0] * 0.3) + (b[3] * 0.7), (b[1] * 0.5) + (b[4] * 0.5), b[5]]]
                 when cat =~ /\AStyling\s*-\s*(.+)/i then [Regexp.last_match(1), [cen[0], cen[1], b[2] + ((b[5] - b[2]) * 0.6)]]
                 when cat =~ /\ALighting/i then [i[:name].to_s.sub(/[\s_-]*\d+\z/, ''), [cen[0], cen[1], b[2] + ((b[5] - b[2]) * 0.3)]]
                 when cat =~ /Skirting|Cornice/i then [cat, cat =~ /Cornice/i ? [xb, (room.y0 + room.y1) / 2.0, b[5] - 40] : [xb, (room.y0 + room.y1) / 2.0, b[2] + 30]]
                 when i[:kind] == :decor then [i[:name], [cen[0], cen[1], (b[2] + b[5]) / 2.0]]
                 when !cat.empty? then [cat.split(/\s*\(/).first, [cen[0], cen[1], (b[2] + b[5]) / 2.0]]
                 end
        out << { label: lab.to_s.upcase, p: p } if lab
      end
      # seven downlights are one callout, not seven leader lines
      out = out.group_by { |o| o[:label] }.map { |l, a| a.size > 1 ? { label: "#{l} X#{a.size}", p: a.first[:p] } : a.first }
      slab = storeys(house).flat_map { |s| s.entities.grep(Sketchup::Group).select { |z| z.get_attribute(DICT, 'zone') == 'shell' }.map { |z| [s, z] } }
                           .flat_map { |s, z| z.entities.grep(Sketchup::Group).select { |g| g.get_attribute(DICT, 'category').to_s =~ /\ASlab/i }.map { |g| [g, house.transformation * s.transformation * z.transformation] } }
                           .find { |g, tr| (b = wbox(g, tr)) && b[5].between?(room.z0 - 50, room.z0 + 50) }
      if slab
        b = wbox(*slab)
        out << { label: "RCC floor slab #{(b[5] - b[2]).round} mm", p: [(room.x0 + room.x1) / 2.0, ny == 'S' ? room.y0 + 41 : room.y1 - 41, (b[2] + b[5]) / 2.0] }
      end
      out
    end

    # ------------------------------------------------------------------ furniture detail sheet
    def self.find_piece(args)
      all = DrawingsAI.rooms.flat_map { |r| furniture(r).map { |i| i.merge(room: r) } }
      raise 'There is no furniture in the house' if all.empty?

      sel = model.selection.first
      if sel
        hit = all.find { |i| i[:ent] == sel }
        return hit if hit
      end
      key = args['object'].to_s.strip.downcase
      unless key.empty?
        hit = all.select { |i| i[:name].downcase.include?(key) || i[:ent].name.downcase.include?(key) }.max_by { |i| foot(i[:bb]) }
        return hit if hit

        raise "No furniture called #{args['object'].inspect}. Pieces: #{all.map { |i| i[:name] }.uniq.first(30).join(', ')}"
      end
      all.find { |i| i[:name] =~ /dining table/i } || all.max_by { |i| foot(i[:bb]) }
    end

    def self.furniture_sheet(args, &done)
      house = house!
      DrawingsAI.fresh!
      main = find_piece(args)
      room = main[:room]
      mb = main[:bb]
      set = [main]
      if args['set'] != false
        grow = 900.0
        set += furniture(room).reject { |i| i[:ent] == main[:ent] }.select do |i|
          b = i[:bb]
          b[0] < mb[3] + grow && b[3] > mb[0] - grow && b[1] < mb[4] + grow && b[4] > mb[1] - grow && foot(b) < foot(mb)
        end
      end
      sb = [set.map { |i| i[:bb][0] }.min, set.map { |i| i[:bb][1] }.min, set.map { |i| i[:bb][2] }.min, set.map { |i| i[:bb][3] }.max, set.map { |i| i[:bb][4] }.max, set.map { |i| i[:bb][5] }.max]
      name = main[:name]
      dir = out_dir(args, "sheets/#{DrawingsAI.safe(name)}")
      base = DrawingsAI.safe(name.downcase)
      along_x = mb[3] - mb[0] >= mb[4] - mb[1]
      pics = {}
      notes = []
      saved = model.active_view.camera
      cams = {}
      temporarily do
        apply_look(model, VARIANTS[model.get_attribute(DICT, CUR_KEY).to_s] ? model.get_attribute(DICT, CUR_KEY) : 'clean_white')
        isolate(house, room, set.map { |i| i[:ent] })
        model.shadow_info['DisplayShadows'] = false
        # top view of the set
        cams['top'] = fit_parallel(box_pts(sb), [0, 0, -1], 1.25, 0.08, up: [0, 1, 0])
        pics['top'] = File.join(dir, "#{base}_top.png")
        shoot(cams['top'], pics['top'], 1600, 1280)
        # front view of the main piece only
        set.each { |i| i[:ent].hidden = true unless i[:ent] == main[:ent] }
        cams['front'] = fit_parallel(box_pts(mb), along_x ? [0, 1, 0] : [-1, 0, 0], 1.0, 0.1)
        pics['front'] = File.join(dir, "#{base}_front.png")
        shoot(cams['front'], pics['front'], 1200, 1200)
        model.shadow_info['DisplayShadows'] = true
        # exploded axonometric of its parts
        n = explode(main[:ent])
        notes << "#{name} is one closed piece of one material: no parts to explode" if n < 2
        eb = wbox(main[:ent], room.zone_tr)
        pad = [eb[3] - eb[0], eb[4] - eb[1], eb[5] - eb[2]].max * 0.45
        eb = [eb[0] - pad, eb[1] - pad, eb[2] - pad, eb[3] + pad, eb[4] + pad, eb[5] + pad] if n >= 2
        cams['exploded'] = fit_parallel(box_pts(eb), [-1.0, 1.0, -0.85], 1.0, 0.06)
        pics['exploded'] = File.join(dir, "#{base}_exploded.png")
        shoot(cams['exploded'], pics['exploded'], 1400, 1400)
      end
      # the perspective with callouts (set whole, nothing exploded), in its own temporary step
      temporarily do
        isolate(house, room, set.map { |i| i[:ent] })
        c3 = [(sb[0] + sb[3]) / 2.0, (sb[1] + sb[4]) / 2.0, sb[2] + ((sb[5] - sb[2]) * 0.35)]
        span = [sb[3] - sb[0], sb[4] - sb[1], 1000].max
        eye = add(c3, [-0.9 * span, (along_x ? -1.5 : 1.5) * span, (sb[5] - sb[2]) + (span * 0.9)])
        fov = fov_for(eye, c3, box_pts(sb), 1.4, 0.06) || 40.0
        cams['persp'] = Cam.new(eye, c3, [0, 0, 1], true, fov, nil, 1.4)
        pics['persp'] = File.join(dir, "#{base}_perspective.png")
        shoot(cams['persp'], pics['persp'], 2100, 1500)
      end
      model.active_view.camera = saved
      mats = set.each_with_object(Hash.new(0.0)) { |i, acc| materials_of(i[:ent]).each { |m, a| acc[m] += a } }
                .sort_by { |_m, a| -a }.map(&:first).select { |m| mat_name(m) }.uniq { |m| mat_name(m) }.first(6)
      sw, sh = 420.0, 297.0
      body = +text(14, 13, "#{name.upcase}  —  DETAILED PLANS", size: 4.6, weight: 600, spacing: 0.5)
      # top view with the set and the piece dimensioned
      box_img = ->(key, x, y, w, h, pw, ph) { [image(pics[key], x, y, w, h), ->(p) { (q = cams[key].px(p, pw, ph)) && [x + (q[0] / pw * w), y + (q[1] / ph * h)] }] }
      img, tp = box_img.call('top', 14, 24, 140, 112, 1600, 1280)
      body << img
      z = sb[5]
      a, b = tp.call([sb[0], sb[1], z]), tp.call([sb[3], sb[1], z])
      body << dim(a, b, -7, mm_text(sb[3] - sb[0]))
      a, b = tp.call([sb[3], sb[1], z]), tp.call([sb[3], sb[4], z])
      body << dim(a, b, -7, mm_text(sb[4] - sb[1]))
      if set.size > 1
        a, b = tp.call([mb[0], mb[4], z]), tp.call([mb[3], mb[4], z])
        body << dim(a, b, 5, mm_text(mb[3] - mb[0]), size: 2.0)
      end
      body << text(84, 141, 'TOP VIEW', size: 3.2, anchor: 'middle', weight: 600, spacing: 0.4)
      # front view
      img, fp = box_img.call('front', 166, 24, 100, 100, 1200, 1200)
      body << img
      y = along_x ? mb[1] : mb[3]
      fa = along_x ? [mb[0], y, mb[2]] : [mb[3], mb[1], mb[2]]
      fb = along_x ? [mb[3], y, mb[2]] : [mb[3], mb[4], mb[2]]
      ft = along_x ? [mb[3], y, mb[5]] : [mb[3], mb[4], mb[5]]
      a, b, t = fp.call(fa), fp.call(fb), fp.call(ft)
      body << dim(a, b, 6, mm_text(along_x ? mb[3] - mb[0] : mb[4] - mb[1])) if a && b
      body << dim(b, t, 6, mm_text(mb[5] - mb[2])) if b && t
      body << text(216, 141, 'FRONT', size: 3.2, anchor: 'middle', weight: 600, spacing: 0.4)
      # exploded
      img, = box_img.call('exploded', 280, 18, 128, 128, 1400, 1400)
      body << img
      body << text(344, 150, n_parts_label(notes), size: 2.6, anchor: 'middle', weight: 600, spacing: 0.4)
      # materials
      body << text(14, 160, 'Material & Finishes', size: 5.0, weight: 400)
      mats.each_with_index do |m, i|
        yy = 167 + (i * 15)
        sw_file = swatch(m, dir, "#{base}_swatch_#{i}")
        body << (sw_file ? image(sw_file, 14, yy, 16, 12) : %(<rect x="14" y="#{yy}" width="16" height="12" fill="#{hex(m.color)}"/>))
        body << %(<rect x="14" y="#{yy}" width="16" height="12" fill="none" stroke="#999" stroke-width="0.15"/>)
        body << text(33, yy + 5, mat_name(m).upcase, size: 2.6, weight: 500, spacing: 0.25)
        body << text(33, yy + 9, m.texture ? 'TEXTURE' : 'COLOUR', size: 2.1, fill: '#777', spacing: 0.25)
      end
      # perspective with callouts
      img, pp = box_img.call('persp', 112, 156, 182, 130, 2100, 1500)
      body << img
      calls = set.uniq { |i| i[:name] }.filter_map { |i| (q = pp.call([(i[:bb][0] + i[:bb][3]) / 2.0, (i[:bb][1] + i[:bb][4]) / 2.0, i[:bb][2] + ((i[:bb][5] - i[:bb][2]) * 0.55)])) && { at: q, label: i[:name].upcase } }
      calls += material_spots(main, room).filter_map { |lab, p| (q = pp.call(p)) && { at: q, label: lab } }
      body << callouts(calls.uniq { |c| c[:label] }.first(8), 304, 162, 282)
      body << title_block(sw, sh, name, "#{room.label}  ·  #{set.size} piece#{set.size == 1 ? '' : 's'}  ·  #{mm_text(sb[3] - sb[0])} x #{mm_text(sb[4] - sb[1])}")
      files = write_sheet(dir, "#{base}_detail_sheet", sheet(sw, sh, body), sw, sh, pdf: args['pdf'] != false)
      done.call(files.key?('png'), "Detail sheet of #{name}: top, front, exploded, perspective, #{mats.size} materials#{notes.empty? ? '' : " (#{notes.join('; ')})"} in #{dir}",
                'piece' => name, 'room' => room.label, 'set' => set.map { |i| i[:name] }, 'files' => files, 'views' => pics, 'materials' => mats.map { |m| mat_name(m) },
                'notes' => notes, 'dir' => dir)
    end

    def self.n_parts_label(notes) = notes.any? { |n| n.include?('explode') } ? 'AXONOMETRIC' : 'EXPLODED AXONOMETRIC'

    def self.hex(col) = col ? format('#%02x%02x%02x', col.red, col.green, col.blue) : '#cccccc'

    def self.swatch(m, dir, base)
      return nil unless m.texture

      path = File.join(dir, "#{base}.png")
      ok = begin
        m.texture.write(path)
      rescue StandardError
        false
      end
      ok = (m.texture.image_rep.save_file(path) rescue false) unless ok && File.file?(path)
      File.file?(path) ? path : nil
    end

    # hides everything of the house but the given pieces (inside a temporary step)
    def self.isolate(house, room, keep)
      storeys(house).each do |s|
        s.entities.each do |z|
          next unless z.is_a?(Sketchup::Group) || z.is_a?(Sketchup::ComponentInstance)

          z.hidden = true unless z == room.zone
        end
      end
      model.entities.each { |e| e.hidden = true if (e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)) && e != house }
      room.zone.entities.each { |e| e.hidden = true if (e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)) && !keep.include?(e) }
    end

    # pulls the parts of a piece apart (inside a temporary step); a piece made of loose faces is split into its connected
    # solids first. Returns the number of parts.
    def self.explode(inst)
      d = inst.respond_to?(:definition) ? inst.definition : inst.entities.parent
      ents = d.entities
      kids = ents.select { |e| e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance) }
      # a piece wrapped in one group (a generator piece inside its own group): take the wrapper off
      3.times do
        break unless kids.size == 1 && ents.grep(Sketchup::Face).empty?

        inst = kids[0]
        d = inst.respond_to?(:definition) ? inst.definition : inst.entities.parent
        ents = d.entities
        kids = ents.select { |e| e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance) }
      end
      if kids.size < 2
        faces = ents.grep(Sketchup::Face)
        return kids.size if faces.empty? || faces.size > 40_000

        seen = {}
        clusters = []
        faces.each do |f|
          next if seen[f]

          cl = f.all_connected
          cl.each { |x| seen[x] = true }
          clusters << cl
        end
        return explode_by_material(inst) if clusters.size < 2 || clusters.size > 80

        kids += clusters.map { |cl| ents.add_group(cl) }
      end
      bb = d.bounds
      pc = bb.center
      gap = [bb.depth, bb.width, bb.height].max * 0.22
      kids.sort_by { |k| k.bounds.center.z }.each_with_index do |k, i|
        v = k.bounds.center - pc
        off = Geom::Vector3d.new(v.x * 0.55, v.y * 0.55, (v.z * 0.6) + ((i - (kids.size / 2.0)) * gap * 0.6))
        ents.transform_entities(Geom::Transformation.translation(off), k)
      end
      kids.size
    end

    # a piece that is one connected mesh: one copy per main material (faces of the other materials erased from the copy), pulled apart.
    # Runs inside a temporary step. Returns the number of parts.
    def self.explode_by_material(inst)
      defn = inst.definition
      area = Hash.new(0.0)
      defn.entities.grep(Sketchup::Face).each { |f| area[f.material || inst.material] += f.area }
      keep = area.sort_by { |_m, a| -a }.first(6).map(&:first)
      return 1 if keep.size < 2

      parent = inst.parent.entities
      bb = inst.bounds
      pc = bb.center
      gap = [bb.depth, bb.width, bb.height].max * 0.22
      copies = keep.map do |m|
        c = parent.add_instance(defn, inst.transformation)
        c.make_unique
        c.definition.entities.grep(Sketchup::Face).select { |f| (f.material || inst.material) != m }.each(&:erase!)
        c.definition.entities.grep(Sketchup::Edge).select { |e| e.faces.empty? }.each(&:erase!)
        c
      end
      inst.hidden = true
      copies.sort_by { |c| c.bounds.center.z }.each_with_index do |c, i|
        v = c.bounds.center - pc
        off = Geom::Vector3d.new(v.x * 0.9, v.y * 0.9, (v.z * 0.5) + ((i - (copies.size / 2.0)) * gap * 0.5))
        c.transform!(Geom::Transformation.translation(off))
      end
      copies.size
    end

    # a callout per main material of the piece, on the largest face with that material that looks up or out
    def self.material_spots(item, _room)
      best = {}
      walk = lambda do |ents, tr, inherit, depth|
        ents.each do |e|
          if e.is_a?(Sketchup::Face)
            m = e.material || inherit
            next unless m

            a = e.area
            best[m] = [a, e, tr] if !best[m] || a > best[m][0]
          elsif depth < 3 && (e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance))
            walk.call(e.definition.entities, tr * e.transformation, e.material || inherit, depth + 1)
          end
        end
      end
      e = item[:ent]
      walk.call(e.definition.entities, item[:tr] * e.transformation, e.material, 0)
      best.sort_by { |_m, v| -v[0] }.first(4).filter_map do |m, (_a, f, tr)|
        nm = mat_name(m) or next
        cen = f.bounds.center.transform(tr)
        [nm.upcase, [cen.x.to_mm, cen.y.to_mm, cen.z.to_mm]]
      end
    end

    # ------------------------------------------------------------------ drawing + view board
    def self.board(args, &done)
      house = house!
      DrawingsAI.fresh!
      room = one_room(args)
      dir = out_dir(args, "sheets/#{DrawingsAI.safe(room.label)}")
      given = Array(args['walls'])
      # a room four compass views cannot show (an L, a splayed wall): its walls by number, as the room's own elevations
      numbered = given.empty? ? !DrawingsAI.compass_room?(room.outline) : given.all? { |x| Integer(x, exception: false) }
      ea = { 'room_id' => room.id, 'dir' => File.join(dir, 'elevations'), 'scenes' => false, 'dxf' => false, 'bare' => true }
      elev = nil
      if numbered
        DrawingsAI.room_wall_elevations(ea.merge('walls' => given.map(&:to_i))) { |ok, t, d| elev = [ok, t, d] }
      else
        walls = (given.empty? ? %w[N E S W] : given).map { |s| s.to_s.upcase[0] }.select { |s| %w[N E S W].include?(s) }
        DrawingsAI.room_elevations(ea.merge('walls' => walls)) { |ok, t, d| elev = [ok, t, d] }
      end
      raise "Elevations failed: #{elev && elev[1]}" unless elev && elev[0]

      walls = elev[2]['elevations'].map { |e| e['wall'] } if numbered
      by_n = numbered ? DrawingsAI.walls_of(room.outline).to_h { |w| [w[:n], w] } : {}

      DrawingsAI.fresh!
      imgs = Array(args['images'])
      ch = ceiling_mm(room)
      solid = items(room).select { |i| i[:type] == 'furniture' && i[:bb][5] - i[:bb][2] > 250 }
      vw, vh = 1500, 2000
      views = {}
      saved = model.active_view.camera
      walls.each_with_index do |side, k|
        given = imgs[k].to_s
        next views[side] = given if !given.empty? && File.file?(given)

        cam = numbered ? wall_cam_n(room, by_n[side], ch, solid, vw.to_f / vh) : wall_cam(room, side, ch, solid, vw.to_f / vh)
        next unless cam

        f = File.join(dir, "#{DrawingsAI.safe(room.label)}_view_#{side}.png")
        views[side] = f if shoot(cam, f, vw, vh)
      end
      model.active_view.camera = saved
      sw, sh = 841.0, 594.0
      n = walls.size
      gx = 16.0
      cols = [n, 4].min # more than four walls: rows of four, an elevation over its view in each
      bands = (n / cols.to_f).ceil
      colw = (sw - 40 - ((cols - 1) * gx)) / cols
      band = (sh - 34 - 30) / bands # the height one row of walls may take
      eh = [colw / (420.0 / 297.0), (band - 36) * 0.45].min
      vhh = [colw * vh / vw, band - eh - 36].min
      body = +text(20, 22, "#{room.label.upcase}  —  WALL ELEVATIONS AND VIEWS", size: 8, weight: 600, spacing: 0.8)
      names = { 'N' => 'NORTH WALL', 'E' => 'EAST WALL', 'S' => 'SOUTH WALL', 'W' => 'WEST WALL' }
      by_n.each_value { |w| names[w[:n]] = "#{w[:curved] ? 'CURVED ' : ''}WALL #{w[:n]}, LOOKING #{w[:bearing]}" }
      walls.each_with_index do |side, k|
        x = 20 + ((k % cols) * (colw + gx))
        y0 = 34 + ((k / cols) * band)
        e = elev[2]['elevations'].find { |el| el['wall'] == side }
        svgf = e && e['files'] && e['files']['svg']
        if svgf
          # the elevation writer may add a folder (elevations/<room>/): point at the file where it really is
          rel = File.expand_path(svgf).tr('\\', '/').sub("#{File.expand_path(dir).tr('\\', '/')}/", '')
          body << %(<image href="#{esc(rel)}" x="#{f1(x)}" y="#{f1(y0)}" width="#{f1(colw)}" height="#{f1(eh)}" preserveAspectRatio="xMidYMid meet"/>)
        end
        body << %(<rect x="#{f1(x)}" y="#{f1(y0)}" width="#{f1(colw)}" height="#{f1(eh)}" fill="none" stroke="#ccc" stroke-width="0.3"/>)
        body << text(x, y0 + eh + 9, "#{k + 1}  ELEVATION — #{names[side]}", size: 4.2, weight: 600, spacing: 0.4)
        vy = y0 + eh + 18
        if views[side]
          FileUtils.cp(views[side], File.join(dir, File.basename(views[side]))) unless File.dirname(File.expand_path(views[side])) == File.expand_path(dir)
          body << image(views[side], x, vy, colw, vhh)
        end
        body << %(<rect x="#{f1(x)}" y="#{f1(vy)}" width="#{f1(colw)}" height="#{f1(vhh)}" fill="none" stroke="#ccc" stroke-width="0.3"/>)
        body << text(x, vy + vhh + 9, "#{k + 1}  VIEW — #{names[side]}#{imgs[k].to_s.empty? ? '' : '  (render)'}", size: 4.2, weight: 600, spacing: 0.4)
      end
      body << %(<g transform="translate(#{sw - 420 + 10}, #{sh - 297}) scale(1)">#{title_block(420, 297, room.label, "#{room.storey}  ·  elevations from the model  ·  views: SketchUp viewport")}</g>)
      base = "#{DrawingsAI.safe(room.label)}_board"
      files = write_sheet(dir, base, sheet(sw, sh, body), sw, sh, pdf: args['pdf'] != false)
      done.call(files.key?('png'), "Board of #{room.label}: #{n} elevations above #{views.size} matching views in #{dir}",
                'room' => DrawingsAI.room_summary(room), 'files' => files, 'views' => views, 'elevations' => elev[2]['elevations'], 'dir' => dir)
    end

    # wall_cam for a wall of any angle (DrawingsAI.walls_of): from inside, square on to it, clear of furniture
    def self.wall_cam_n(room, w, ch, solid, aspect)
      return nil unless w

      z = room.z0 + EYE_MM
      v = w[:v]
      along = [-v[1], v[0]]
      mid = [(w[:a][0] + w[:b][0]) / 2.0, (w[:a][1] + w[:b][1]) / 2.0]
      span = (w[:strips].find { |t0, t1, _| (w[:len] / 2.0).between?(t0, t1) } || [0, 0, w[:depth]]).last
      pts = [w[:a], w[:b]].flat_map { |x, y| [[x, y, room.z0], [x, y, room.z0 + ch]] }
      best = nil
      [0.92, 0.8, 0.68, 0.55].product([0, 500, -500, 900, -900]).each do |k, slide|
        e = [mid[0] - (v[0] * span * k) + (along[0] * slide), mid[1] - (v[1] * span * k) + (along[1] * slide), z]
        next unless DrawingsAI.in_poly?(e[0], e[1], room.outline)
        next if solid.any? { |i| e[0] > i[:bb][0] - 150 && e[0] < i[:bb][3] + 150 && e[1] > i[:bb][1] - 150 && e[1] < i[:bb][4] + 150 }

        tgt = [e[0] + (v[0] * 1000), e[1] + (v[1] * 1000), z]
        fov = fov_for(e, tgt, pts, aspect, 0.03) or next
        ratio = clear_mm(e, [v[0], v[1], 0]) / (span * k)
        cam = Cam.new(e, tgt, [0, 0, 1], true, [fov, 75].min, nil, aspect)
        return cam if ratio.between?(0.85, 1.25)

        score = [ratio.between?(0.5, 3.0) ? 1 : 0, -(ratio - 1).abs]
        best = [score, cam] if best.nil? || (score <=> best[0]).positive?
      end
      best && best[1]
    end

    # an eye-level view square on to one wall from the opposite side, clear of furniture, the whole wall in the picture
    def self.wall_cam(room, side, ch, solid, aspect)
      z = room.z0 + EYE_MM
      inward = { 'N' => [0, -1], 'S' => [0, 1], 'E' => [-1, 0], 'W' => [1, 0] }[side]
      wall_pt = { 'N' => [room.cx, room.y1], 'S' => [room.cx, room.y0], 'E' => [room.x1, room.cy], 'W' => [room.x0, room.cy] }[side]
      span = inward[0].zero? ? room.y1 - room.y0 : room.x1 - room.x0
      corners = if inward[0].zero?
                  [[room.x0, wall_pt[1]], [room.x1, wall_pt[1]]]
                else
                  [[wall_pt[0], room.y0], [wall_pt[0], room.y1]]
                end
      pts = corners.flat_map { |x, y| [[x, y, room.z0], [x, y, room.z0 + ch]] }
      best = nil
      [0.92, 0.8, 0.68, 0.55].product([0, 500, -500, 900, -900]).each do |k, slide|
        e = [wall_pt[0] + (inward[0] * span * k) + (inward[1].zero? ? 0 : slide), wall_pt[1] + (inward[1] * span * k) + (inward[0].zero? ? 0 : slide), z]
        next unless DrawingsAI.in_poly?(e[0], e[1], room.outline)
        next if solid.any? { |i| e[0] > i[:bb][0] - 150 && e[0] < i[:bb][3] + 150 && e[1] > i[:bb][1] - 150 && e[1] < i[:bb][4] + 150 }

        tgt = [e[0] - (inward[0] * 1000), e[1] - (inward[1] * 1000), z]
        fov = fov_for(e, tgt, pts, aspect, 0.03)
        next unless fov

        # ray check: the first surface must be the wall we are shooting (not a partition, not open air)
        dist = span * k
        seen = clear_mm(e, [-inward[0], -inward[1], 0])
        ratio = seen / dist
        cam = Cam.new(e, tgt, [0, 0, 1], true, [fov, 75].min, nil, aspect)
        return cam if ratio.between?(0.85, 1.25)
        best ||= [0, -99.0, cam]

        best = [ratio.between?(0.5, 3.0) ? 1 : 0, -(ratio - 1).abs, cam] if best.nil? || ([ratio.between?(0.5, 3.0) ? 1 : 0, -(ratio - 1).abs] <=> best[0, 2]) > 0
      end
      return best[2] if best

      nil
    end
  end

  module Actions
    def self.present_style(args, &done) = guard(done) { Present.style(args, &done) }
    def self.present_restore(args, &done) = guard(done) { Present.restore(args, &done) }
    def self.present_views(args, &done) = guard(done) { Present.views(args, &done) }
    def self.present_room_axon_sheet(args, &done) = guard(done) { Present.room_axon_sheet(args, &done) }
    def self.present_furniture_sheet(args, &done) = guard(done) { Present.furniture_sheet(args, &done) }
    def self.present_board(args, &done) = guard(done) { Present.board(args, &done) }
  end
end
