# Architect AI Procedural Design Engine - drawing engine.
# Real drawings from the model, not screenshots: orthographic scenes cut by section planes (plan at 1200 above the
# floor, elevations, sections), dimension chains measured from the geometry, elevation / section markers, finish
# labels on per-drawing tags; then LayOut sheets (Layout API) with model viewports at a true scale, a border, a
# title block and sheet numbers, exported to PDF. Sizes in mm; LayOut paper in inches (A3 landscape).
module ArchitectAI
  module Procedural
    module Drawings
      module_function

      A3 = [16.535, 11.693].freeze

      def tag(model, name)
        model.layers[name] || model.layers.add(name)
      end

      def on(tag_, ent)
        ent.layer = tag_
        ent
      end

      # A dimension chain through points (mm, in order along one direction) offset by `off` (mm vector), plus an
      # overall dimension further out when there is more than one segment. Returns the dimensions.
      def dim_chain(ents, points, off, layer, overall: true)
        dims = points.each_cons(2).map do |a, b|
          on(layer, ents.add_dimension_linear(Procedural.pt(a), Procedural.pt(b), Geom::Vector3d.new(*off.map { |v| Procedural.mm(v) })))
        end
        if overall && points.size > 2
          o2 = off.map { |v| v * 1.8 }
          dims << on(layer, ents.add_dimension_linear(Procedural.pt(points.first), Procedural.pt(points.last), Geom::Vector3d.new(*o2.map { |v| Procedural.mm(v) })))
        end
        dims
      end

      # Elevation marker (plan symbol): a 500 mm circle with a solid pointer toward the wall it looks at, and its
      # letter. dir: 'N' | 'S' | 'E' | 'W' (the direction the viewer looks).
      def elevation_marker(ents, at, dir, letter, layer, z: 1195)
        g = on(layer, ents.add_group)
        g.name = "Elevation marker #{letter}"
        c = Procedural.pt([at[0], at[1], z])
        g.entities.add_circle(c, Z_AXIS, Procedural.mm(250), 32)
        ang = { 'N' => 90, 'S' => 270, 'E' => 0, 'W' => 180 }.fetch(dir).degrees
        tip = [at[0] + 420 * Math.cos(ang), at[1] + 420 * Math.sin(ang), z]
        l = [at[0] + 250 * Math.cos(ang + 0.75), at[1] + 250 * Math.sin(ang + 0.75), z]
        r = [at[0] + 250 * Math.cos(ang - 0.75), at[1] + 250 * Math.sin(ang - 0.75), z]
        tri = g.entities.add_face(Procedural.pt(tip), Procedural.pt(l), Procedural.pt(r))
        tri.material = 'black' if tri
        t = g.entities.add_text(letter, c)
        t.layer = layer
        g
      end

      # Section marker: a chain line across the plan with end bubbles and arrows toward the look direction.
      def section_marker(ents, a, b, look, label, layer, z: 1195)
        g = on(layer, ents.add_group)
        g.name = "Section marker #{label}"
        pa, pb = Procedural.pt([a[0], a[1], z]), Procedural.pt([b[0], b[1], z])
        g.entities.add_line(pa, pb)
        [pa, pb].each do |p|
          g.entities.add_circle(p, Z_AXIS, Procedural.mm(180), 24)
          g.entities.add_text(label, p).layer = layer
          tip = p.offset(Geom::Vector3d.new(*look.map { |v| Procedural.mm(v * 380) }))
          g.entities.add_line(p, tip)
        end
        g
      end

      # Plan door symbol: the leaf drawn open at 90 degrees and its swing arc, at floor level.
      def door_swing(ents, hinge, leaf_mm, closed_dir, open_dir, layer, z: 20)
        g = on(layer, ents.add_group)
        g.name = 'Door swing'
        h = Procedural.pt([hinge[0], hinge[1], z])
        tip = Procedural.pt([hinge[0] + open_dir[0] * leaf_mm, hinge[1] + open_dir[1] * leaf_mm, z])
        g.entities.add_line(h, tip)
        a0 = Math.atan2(closed_dir[1], closed_dir[0])
        a1 = Math.atan2(open_dir[1], open_dir[0])
        a1 += 2 * Math::PI while a1 < a0 - Math::PI
        a1 -= 2 * Math::PI while a1 > a0 + Math::PI
        g.entities.add_arc(h, Geom::Vector3d.new(Math.cos(a0), Math.sin(a0), 0), Z_AXIS, Procedural.mm(leaf_mm), 0, a1 - a0, 16) if a1 > a0
        g.entities.add_arc(h, Geom::Vector3d.new(Math.cos(a1), Math.sin(a1), 0), Z_AXIS, Procedural.mm(leaf_mm), 0, a0 - a1, 16) if a1 <= a0
        g
      end

      VP = [0.6, 0.6, 11.6, 9.6].freeze # model viewport on the sheet: x, y, width, height (in)
      # Line-weight classes (pt per pixel of SketchUp line width): the full view thin, objects medium. The cut is the
      # heaviest class, drawn as the outline of the section hatches (CUT_STROKE, pt): a viewport of the cut structure
      # alone would paint the walls beyond over everything in front of them.
      # 'anno' (dimensions, markers) is restacked on top: the objects viewport's faces would otherwise cover them.
      LINE_WEIGHTS = { base: 0.15, 'obj' => 0.35, 'anno' => 0.15 }.freeze
      CUT_STROKE = 1.2
      PATTERNS = File.join(ENV['ProgramData'] || 'C:/ProgramData', "SketchUp/SketchUp 20#{Sketchup.version.to_i}/LayOut/PatternFills/Material Symbols")

      # Model point (mm array or Point3d) -> sheet point (in). LayOut keeps the scene's camera target at the viewport
      # centre at true scale, so the mapping is the camera axes over the scale.
      def paper_map(cam, scale, bounds = VP)
        right = (cam.direction * cam.up).normalize
        up = cam.up.normalize
        cx, cy = bounds[0] + bounds[2] / 2, bounds[1] + bounds[3] / 2
        lambda do |p|
          v = (p.is_a?(Array) ? Procedural.pt(p) : p) - cam.target
          [cx + v.dot(right) / scale, cy - v.dot(up) / scale]
        end
      end

      # The section of a solid group by a plane: closed loops of world points. Every mesh triangle crossing the plane
      # gives a segment; segments are chained end to end. The cut planes never pass through a vertex of the benchmark.
      def slice(group, tr, origin, normal)
        segs = []
        group.definition.entities.grep(Sketchup::Face).each do |f|
          m = f.mesh
          m.polygons.each do |poly|
            ps = poly.map { |i| tr * m.point_at(i.abs) }
            ds = ps.map { |p| (p - origin).dot(normal) }
            cut = (0...ps.size).filter_map do |a|
              b = (a + 1) % ps.size
              next if (ds[a] > 0) == (ds[b] > 0)
              t = ds[a] / (ds[a] - ds[b])
              Geom.linear_combination(1 - t, ps[a], t, ps[b])
            end
            segs << cut if cut.size == 2 && cut[0].distance(cut[1]) > 0.001
          end
        end
        key = ->(p) { p.to_a.map { |v| (v * 1000).round } }
        at = Hash.new { |h, k| h[k] = [] }
        segs.each_with_index { |(a, b), i| at[key[a]] << i; at[key[b]] << i }
        used = {}
        segs.each_index.filter_map do |i|
          next if used[i]
          used[i] = true
          lp = [segs[i][0]]
          cur = segs[i][1]
          while (j = at[key[cur]].find { |k| !used[k] })
            used[j] = true
            lp << cur
            cur = key[segs[j][0]] == key[cur] ? segs[j][1] : segs[j][0]
          end
          lp if lp.size >= 3
        end
      end

      # Section hatches on top of the viewports: each [group, world transformation, LayOut material symbol] in
      # s[:hatch] is sliced by the sheet's cut plane and every loop is pattern-filled. Returns {'regions', 'area_mm2'}.
      # shortcut: a slice with a hole would be drawn as overlapping fills (none in the benchmark); bridge holes when one appears.
      def hatch!(doc, layer, page, s)
        origin = Procedural.pt(s[:cut][0, 3])
        normal = Geom::Vector3d.new(*s[:cut][3, 3]).normalize
        bounds = s[:bounds] || VP
        to_paper = paper_map(s[:camera], s[:scale], bounds)
        regions, area = 0, 0.0
        s[:hatch].each do |g, tr, pattern|
          file = File.join(PATTERNS, "#{pattern}.png")
          raise ArgumentError, "hatch pattern missing: #{file}" unless File.exist?(file)
          slice(g, tr, origin, normal).each do |lp|
            pts = clip(lp.map(&to_paper), bounds).map { |x, y| Geom::Point2d.new(x, y) }
            next if pts.size < 3
            path = Layout::Path.new(pts[0], pts[1])
            pts[2..].each { |p| path.append_point(p) }
            path.close
            st = path.style
            st.stroked = true
            st.stroke_width = CUT_STROKE
            st.solid_filled = false
            st.pattern_filled = true
            st.pattern_fill_path = file
            st.pattern_fill_scale = 1.0 # finer tiles alias to grey at print/preview resolution
            path.style = st
            doc.add_entity(path, layer, page)
            regions += 1
            area += (pts + [pts[0]]).each_cons(2).sum { |a, b| a.x * b.y - b.x * a.y }.abs / 2
          end
        end
        { 'regions' => regions, 'area_mm2' => (area * (25.4 * s[:scale])**2).round, 'stroke' => CUT_STROKE }
      end

      # A polygon ([[x, y]]) clipped to a rectangle [x, y, w, h] (Sutherland-Hodgman): a cropped detail viewport shows
      # only part of a cut, so its hatch must stop at the crop.
      def clip(pts, b)
        x0, y0, x1, y1 = b[0], b[1], b[0] + b[2], b[1] + b[3]
        [[0, x0, 1], [0, x1, -1], [1, y0, 1], [1, y1, -1]].reduce(pts) do |poly, (k, edge, sign)|
          next [] if poly.empty?
          inside = ->(p) { (p[k] - edge) * sign >= 0 }
          (poly + [poly[0]]).each_cons(2).flat_map do |a, b2|
            cross = lambda do
              t = (edge - a[k]) / (b2[k] - a[k])
              [a[0] + t * (b2[0] - a[0]), a[1] + t * (b2[1] - a[1])]
            end
            if inside[b2] then inside[a] ? [b2] : [cross.call, b2]
            elsif inside[a] then [cross.call]
            else []
            end
          end
        end
      end

      # A drawing as stacked scenes, one per line-weight class: the full view, then "<name> | <class>" showing only that
      # class's tags (classes: {'obj' => tags}). Returns the full view's page.
      def scene_stack(model, name, eye, target, up, height_mm, cut_pt, cut_normal, show_tags, all_tags, classes)
        pg = scene(model, name, eye, target, up, height_mm, cut_pt, cut_normal, show_tags, all_tags)
        classes.each { |k, ts| scene(model, "#{name} | #{k}", eye, target, up, height_mm, cut_pt, cut_normal, show_tags & ts, all_tags) }
        pg
      end

      # Sheet labels, drawn in LayOut (never hidden by the model, never on a dimension): each text sits in the viewport
      # corner nearest its point, clear of the drawing's extent, with a leader to the point. LayOut keeps the scene's
      # camera target at the viewport centre, so a model point maps to paper through the camera axes and the scale.
      # labels: [[text, [x, y, z] mm]]; extent: [[min], [max]] mm. Returns {'count', 'clear'}.
      # With no extent (a cropped detail) the texts form a column right of the viewport, each near its point's height.
      def labels!(doc, layer, page, cam, scale, labels, extent, bounds: VP)
        to_paper = paper_map(cam, scale, bounds)
        if extent
          corners = extent[0].zip(extent[1]).then { |(x0, x1), (y0, y1), (z0, z1)| [x0, x1].product([y0, y1], [z0, z1]) }.map(&to_paper)
          ex0, ex1 = corners.map(&:first).minmax
          ey0, ey1 = corners.map(&:last).minmax
        else
          ex0, ey0, ex1, ey1 = bounds[0], bounds[1], bounds[0] + bounds[2], bounds[1] + bounds[3]
        end
        slots = Hash.new(0)
        last_y = -1.0
        boxes = labels.map { |str, at| [str, to_paper.call(at)] }
                      .sort_by { |_, (_, py)| extent.nil? || py >= (ey0 + ey1) / 2 ? py : -py } # nearest the drawing takes the first slot
                      .map do |str, (px, py)|
          if extent
            left, top = px < (ex0 + ex1) / 2, py < (ey0 + ey1) / 2
            k = (slots[[left, top]] += 1) - 1
            tx = left ? ex0 - 0.2 : ex1 + 0.2
            ty = top ? ey0 - 0.25 - k * 0.32 : ey1 + 0.25 + k * 0.32
          else
            left = false
            tx = ex1 + 0.3
            ty = last_y = [py, last_y + 0.3].max
          end
          anchor = left ? Layout::FormattedText::ANCHOR_TYPE_CENTER_RIGHT : Layout::FormattedText::ANCHOR_TYPE_CENTER_LEFT
          t = Layout::FormattedText.new(str, Geom::Point2d.new(tx, ty), anchor)
          st = t.style
          st.font_size = 7 rescue nil
          st.font_family = 'Arial' rescue nil
          t.style = st
          doc.add_entity(t, layer, page)
          leader = Layout::Path.new(Geom::Point2d.new(px, py), Geom::Point2d.new(tx + (left ? 0.12 : -0.12), ty))
          leader.append_point(Geom::Point2d.new(tx + (left ? 0.04 : -0.04), ty))
          ls = leader.style
          ls.stroke_width = 0.35 rescue nil
          ls.start_arrow_type = Layout::Style::ARROW_FILLED_CIRCLE rescue nil
          ls.start_arrow_size = 0.75 rescue nil
          leader.style = ls
          doc.add_entity(leader, layer, page)
          b = t.bounds
          [b.upper_left.x, b.upper_left.y, b.lower_right.x, b.lower_right.y]
        end
        hit = ->(a, b) { a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3] }
        clear = boxes.all? do |bx|
          bx[0] >= 0.45 && bx[2] <= A3[0] - 4.05 && bx[1] >= 0.45 && bx[3] <= A3[1] - 1.2 && !hit.call(bx, [ex0, ey0, ex1, ey1]) # inside the border, left of the title block, above the caption
        end && boxes.combination(2).none? { |a, b| hit.call(a, b) }
        { 'count' => boxes.size, 'clear' => clear }
      end

      # A ruled table on a LayOut page at (x, y) top-left; widths in inches. Returns the y below it.
      def table!(doc, layer, page, x, y, title, header, rows, widths, row_h: 0.28)
        text(doc, layer, page, title.upcase, x, y, size: 10, bold: true)
        y += 0.32
        ([header] + rows).each_with_index do |row, r|
          cx = x
          row.each_with_index do |cell, c|
            rect(doc, layer, page, cx, y, widths[c], row_h, stroke: r.zero? ? 0.8 : 0.35)
            text(doc, layer, page, cell.to_s, cx + 0.06, y + 0.07, size: 7, bold: r.zero?) unless cell.to_s.empty? # LayOut refuses empty text
            cx += widths[c]
          end
          y += row_h
        end
        y
      end

      def style!(model)
        ro = model.rendering_options
        { 'EdgeDisplayMode' => 1, 'DrawSilhouettes' => true, 'SilhouetteWidth' => 2, 'DrawHidden' => false, 'ExtendLines' => false,
          'ForegroundColor' => Sketchup::Color.new(40, 38, 36), 'DisplaySketchAxes' => false, 'SectionCutWidth' => 3,
          'SectionCutFilled' => true, 'SectionDefaultFillColor' => Sketchup::Color.new(214, 210, 204),
          'SectionDefaultCutColor' => Sketchup::Color.new(20, 20, 20), 'DisplaySectionPlanes' => false,
          'BackgroundColor' => Sketchup::Color.new(255, 255, 255), 'DrawGround' => false, 'DrawHorizon' => false, 'DisplayWatermarks' => false }.each do |k, v|
          begin
            ro[k] = v
          rescue StandardError => e
            Procedural.log(:warn, "rendering option #{k}: #{e.message}")
          end
        end
        model.shadow_info['DisplayShadows'] = false rescue nil
        # drawings in whole millimetres with no unit suffix; scene changes must not animate (exports caught mid-move)
        u = model.options['UnitsOptions']
        { 'LengthUnit' => 2, 'LengthFormat' => 0, 'LengthPrecision' => 0, 'SuppressUnitsDisplay' => true }.each { |k, v| u[k] = v rescue nil }
        model.options['PageOptions']['ShowTransition'] = false rescue nil
        model.styles.update_selected_style rescue nil # scenes take the STYLE, not the loose options
      end

      # An orthographic scene: a section plane (point, normal = view direction), a camera and the tags it shows.
      # Returns the page. height_mm: the view's height on the model (sets the framing; LayOut sets the true scale).
      def scene(model, name, eye, target, up, height_mm, cut_pt, cut_normal, show_tags, all_tags)
        sp = model.entities.add_section_plane([Procedural.pt(cut_pt), Geom::Vector3d.new(*cut_normal)])
        sp.name = "Cut #{name}" rescue nil
        all_tags.each { |t| t.visible = show_tags.include?(t) }
        model.entities.active_section_plane = sp
        cam = Sketchup::Camera.new(Procedural.pt(eye), Procedural.pt(target), Geom::Vector3d.new(*up))
        cam.perspective = false
        cam.height = Procedural.mm(height_mm)
        model.active_view.camera = cam
        pg = model.pages[name] || model.pages.add(name)
        pg.use_section_planes = true rescue nil
        pg.use_hidden_layers = true rescue nil
        pg.set_attribute('architect_ai', 'cut', cut_pt + cut_normal) # the hatching reads the cut plane back
        pg.update
        pg
      end

      # LayOut sheets: [{number:, title:, scene:, scale: 50, notes: [...] }] -> .layout and .pdf; returns facts.
      def sheets(skp_path, sheets, out_base, project:, client: '', date: Time.now.strftime('%Y-%m-%d'), revision: 'P1')
        doc = Layout::Document.new
        doc.page_info.width = A3[0]
        doc.page_info.height = A3[1]
        doc.page_info.left_margin = doc.page_info.right_margin = 0.4 rescue nil
        layer = doc.layers.first
        facts = []
        sheets.each_with_index do |s, i|
          page = i.zero? ? doc.pages.first : doc.pages.add(s[:title])
          page.name = "#{s[:number]} #{s[:title]}" rescue nil
          border!(doc, layer, page)
          title_block!(doc, layer, page, s, project, client, date, revision, i + 1, sheets.size)
          if s[:tables] # a schedule sheet: ruled tables read from the model, no viewport
            ty = 1.0
            s[:tables].each { |t| ty = table!(doc, layer, page, 0.8, ty, t[:title], t[:header], t[:rows], t[:widths], row_h: t[:row_h] || 0.28) + 0.45 }
            caption!(doc, layer, page, s)
            facts << { 'sheet' => s[:number], 'tables' => s[:tables].map { |t| t[:rows].size } }
            next
          end
          if s[:draw] # drawn directly in LayOut (CNC panels, nesting): the lambda returns its facts
            df = s[:draw].call(doc, layer, page)
            caption!(doc, layer, page, s)
            facts << { 'sheet' => s[:number], 'scale' => s[:scale]&.to_f, 'drawn' => df }
            next
          end
          if s[:views] # a detail sheet: several cropped viewports, each with its own caption
            vf = s[:views].map { |v| view!(doc, layer, page, skp_path, v) }
            caption!(doc, layer, page, s)
            facts << { 'sheet' => s[:number], 'scale' => s[:scale].to_f, 'views' => vf }
            next
          end
          f = view!(doc, layer, page, skp_path, s)
          caption!(doc, layer, page, s)
          facts << { 'sheet' => s[:number] }.merge(f)
        end
        doc.save("#{out_base}.layout")
        doc.export("#{out_base}.pdf")
        begin # a PNG of every sheet beside the PDF, for review without a PDF reader
          doc.export("#{out_base}.png", { 'start_page' => 1, 'end_page' => sheets.size, 'dpi' => 110 })
        rescue StandardError => e
          Procedural.log(:warn, "png export: #{e.message}")
        end
        facts
      end

      # One model view on a sheet: stacked line-weight viewports in v[:bounds] (default: the full drawing area), then
      # hatches, labels and an optional caption under it. Returns the view's facts.
      def view!(doc, layer, page, skp_path, v)
        bounds = v[:bounds] || VP
        # line-weight classes: stacked viewports of the same view, upper ones heavier with no background
        stack = [[v[:scene], LINE_WEIGHTS[:base]]] + (v[:stack] ? %w[obj anno].map { |k| ["#{v[:scene]} | #{k}", LINE_WEIGHTS[k]] } : [])
        vps = stack.each_with_index.map do |(scene_name, weight), k|
          x = Layout::SketchUpModel.new(skp_path, Geom::Bounds2d.new(*bounds))
          x.current_scene = scene_index(x, scene_name)
          x.perspective = false rescue nil
          x.render_mode = Layout::SketchUpModel::HYBRID_RENDER rescue nil
          x.preserve_scale_on_resize = true rescue nil
          x.scale = 1.0 / v[:scale] if v[:scale]
          x.line_weight = weight
          x.display_background = false if k.positive?
          doc.add_entity(x, layer, page)
          x.render if x.render_needed?
          x
        end
        vp = vps.first
        hat = hatch!(doc, layer, page, v) if v[:hatch]
        lab = labels!(doc, layer, page, v[:camera], v[:scale], v[:labels], v[:extent], bounds: bounds) if v[:labels]
        text(doc, layer, page, v[:caption], bounds[0], bounds[1] + bounds[3] + 0.12, size: 8, bold: true) if v[:caption]
        svc = services!(doc, layer, page, v, bounds) if v[:services]
        svc['legend'] = legend!(doc, layer, page, v[:legend], 0.7, 0.9) if svc && v[:legend]
        { 'scene_index' => scene_index(vp, v[:scene]), 'scale' => (1.0 / vp.scale).round(1), 'labels' => lab, 'hatch' => hat, 'services' => svc,
          'weights' => vps.map { |x| x.line_weight.round(2) }, 'backgrounds' => vps.map(&:display_background?) }.compact
      end

      def styled(e, width: 0.5, fill: nil)
        st = e.style
        st.stroke_width = width rescue nil
        if fill
          st.solid_filled = true
          st.fill_color = Sketchup::Color.new(*fill)
        else
          st.solid_filled = false rescue nil
        end
        e.style = st
        e
      end

      # A services symbol centred at (x, y) on the sheet: :circle or :box with a mark (sockets, TV, data, AC),
      # :switch / :switch2 (one-way / two-way), :downlight (circle with a cross), :lamp (circle with a centre ring).
      def symbol!(doc, layer, page, glyph, mark, x, y, r: 0.075)
        put = ->(e) { doc.add_entity(e, layer, page) }
        pt = ->(a, b) { Geom::Point2d.new(a, b) }
        line = ->(a, b) { put.(styled(Layout::Path.new(pt.(*a), pt.(*b)), width: 0.5)) }
        case glyph
        when :circle, :downlight, :lamp
          put.(styled(Layout::Ellipse.new(Geom::Bounds2d.new(x - r, y - r, 2 * r, 2 * r)), fill: [255, 255, 255]))
          if glyph == :downlight
            k = r * 0.7
            line.([x - k, y - k], [x + k, y + k])
            line.([x - k, y + k], [x + k, y - k])
          elsif glyph == :lamp
            put.(styled(Layout::Ellipse.new(Geom::Bounds2d.new(x - r * 0.4, y - r * 0.4, r * 0.8, r * 0.8))))
          end
        when :box
          put.(styled(Layout::Rectangle.new(Geom::Bounds2d.new(x - r * 1.5, y - r, r * 3, r * 2)), fill: [255, 255, 255]))
        when :switch, :switch2
          line.([x, y], [x + r * 1.6, y - r * 1.6])
          line.([x + r * 1.6, y - r * 1.6], [x + r * 2.2, y - r * 1.0])
          line.([x + r * 1.1, y - r * 1.1], [x + r * 1.7, y - r * 0.5]) if glyph == :switch2
          put.(styled(Layout::Ellipse.new(Geom::Bounds2d.new(x - r * 0.45, y - r * 0.45, r * 0.9, r * 0.9)), fill: [20, 20, 20]))
        else raise ArgumentError, "unknown symbol #{glyph}"
        end
        return unless mark && %i[circle box].include?(glyph)

        t = Layout::FormattedText.new(mark, pt.(x, y), Layout::FormattedText::ANCHOR_TYPE_CENTER_CENTER)
        st = t.style
        st.font_size = mark.size > 1 ? 4.5 : 6 rescue nil
        st.font_family = 'Arial' rescue nil
        t.style = st
        put.(t)
      end

      # Services on a plan view: every item [id, glyph, mark, [x, y, z] mm, inward normal [nx, ny]] sits 120 mm into
      # the room from its wall point; wiring [[from id, to id, two_way?]] is a shallow arc between symbol centres
      # (dashed when two-way), drawn first so the symbols' white fill covers its ends. Returns the facts.
      def services!(doc, layer, page, v, bounds)
        to_paper = paper_map(v[:camera], v[:scale], bounds)
        pos = v[:services].to_h do |id, _g, _m, at, n|
          n ||= [0, 0]
          [id, to_paper.call([at[0] + n[0] * 120, at[1] + n[1] * 120, at[2] || 0])]
        end
        wires = (v[:wiring] || []).map do |a, b, two_way|
          pa, pb = pos.fetch(a), pos.fetch(b)
          dx, dy = pb[0] - pa[0], pb[1] - pa[1]
          cx, cy = (pa[0] + pb[0]) / 2 - dy * 0.18, (pa[1] + pb[1]) / 2 + dx * 0.18
          pts = (0..16).map do |i|
            t = i / 16.0
            Geom::Point2d.new((1 - t)**2 * pa[0] + 2 * (1 - t) * t * cx + t * t * pb[0], (1 - t)**2 * pa[1] + 2 * (1 - t) * t * cy + t * t * pb[1])
          end
          path = Layout::Path.new(pts[0], pts[1])
          pts[2..].each { |p| path.append_point(p) }
          st = path.style
          st.stroke_width = 0.35 rescue nil
          st.stroke_pattern = Layout::Style::STROKE_PATTERN_DASH if two_way rescue nil
          path.style = st
          doc.add_entity(path, layer, page)
          path
        end
        v[:services].each { |id, g, m, _at, _n| symbol!(doc, layer, page, g, m, *pos[id]) }
        x0, y0, x1, y1 = bounds[0], bounds[1], bounds[0] + bounds[2], bounds[1] + bounds[3]
        { 'symbols' => pos.size, 'wires' => wires.size, 'inside' => pos.values.all? { |x, y| x.between?(x0, x1) && y.between?(y0, y1) },
          'kinds' => v[:services].map { |s| s[1].to_s }.tally }
      end

      # Legend: a ruled table whose first column carries each symbol. rows: [[glyph or nil, mark, description, height]]
      def legend!(doc, layer, page, rows, x, y)
        row_h = 0.3
        table!(doc, layer, page, x, y, 'Legend', ['', 'Description', 'Height AFFL'], rows.map { |_g, _m, desc, h| ['', desc, h] }, [0.45, 1.6, 1.0], row_h: row_h)
        rows.each_with_index do |(g, m, _d, _h), i|
          cy = y + 0.32 + row_h * (i + 1) + row_h / 2
          if g
            symbol!(doc, layer, page, g, m, x + (g.to_s.start_with?('switch') ? 0.16 : 0.225), cy)
          else # a wiring sample: m is :solid or :dashed
            path = Layout::Path.new(Geom::Point2d.new(x + 0.06, cy), Geom::Point2d.new(x + 0.39, cy))
            st = path.style
            st.stroke_width = 0.35 rescue nil
            st.stroke_pattern = Layout::Style::STROKE_PATTERN_DASH if m == :dashed rescue nil
            path.style = st
            doc.add_entity(path, layer, page)
          end
        end
        rows.size
      end

      def scene_index(vp, name)
        names = vp.scenes
        i = names.index(name)
        raise ArgumentError, "scene '#{name}' not in #{names.inspect}" unless i
        i
      end

      def rect(doc, layer, page, x, y, w, h, stroke: 0.5)
        r = Layout::Rectangle.new(Geom::Bounds2d.new(x, y, w, h))
        st = r.style
        st.stroke_width = stroke
        st.solid_filled = false rescue nil
        r.style = st
        doc.add_entity(r, layer, page)
        r
      end

      def text(doc, layer, page, str, x, y, size: 9, bold: false)
        t = Layout::FormattedText.new(str, Geom::Point2d.new(x, y), Layout::FormattedText::ANCHOR_TYPE_TOP_LEFT)
        st = t.style
        st.font_size = size rescue nil
        st.font_family = 'Arial' rescue nil
        st.text_bold = bold rescue nil
        t.style = st
        doc.add_entity(t, layer, page)
        t
      end

      def border!(doc, layer, page)
        rect(doc, layer, page, 0.4, 0.4, A3[0] - 0.8, A3[1] - 0.8, stroke: 1.5)
      end

      # Title block in the right-hand strip (3.6 in wide): notes at the top, the record (project ... drawn by) at the foot.
      def title_block!(doc, layer, page, s, project, client, date, revision, n, total)
        x = A3[0] - 4.0
        rect(doc, layer, page, x, 0.4, 3.6, A3[1] - 0.8, stroke: 1.0)
        rows = [['PROJECT', project], ['CLIENT', client], ['DRAWING TITLE', s[:title]], ['DRAWING NO.', s[:number]],
                ['SCALE', s[:scale] ? "1:#{s[:scale]} @ A3" : 'NTS'], ['DATE', date], ['REVISION', revision], ['SHEET', "#{n} of #{total}"],
                ['DRAWN BY', 'ARCHITECT AI']]
        y = A3[1] - 0.4 - 0.62 * rows.size
        rows.each do |k, v| # LayOut paper: origin top-left, y down
          rect(doc, layer, page, x, y, 3.6, 0.62, stroke: 0.35)
          text(doc, layer, page, k, x + 0.1, y + 0.08, size: 6)
          text(doc, layer, page, v.to_s, x + 0.1, y + 0.27, size: 9, bold: k =~ /TITLE|NO\./ ? true : false)
          y += 0.62
        end
        notes = ['NOTES', '1. All dimensions in millimetres.', '2. Do not scale; verify on site.', '3. Generated from the model by',
                 '   the Architect AI drawing engine.'] + Array(s[:notes])
        notes.each_with_index { |nl, i| text(doc, layer, page, nl, x + 0.1, 0.6 + i * 0.22, size: i.zero? ? 8 : 7, bold: i.zero?) }
      end

      def caption!(doc, layer, page, s)
        text(doc, layer, page, "#{s[:number]}  #{s[:title].upcase}", 0.7, A3[1] - 1.05, size: 11, bold: true)
        text(doc, layer, page, s[:scale] ? "SCALE 1:#{s[:scale]}" : 'NOT TO SCALE', 0.7, A3[1] - 0.78, size: 8)
      end
    end
  end
end
