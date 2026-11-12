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

      # Leader label with an arrow from `at` (mm) out by `vec` (mm).
      def label(ents, text, at, vec, layer)
        on(layer, ents.add_text(text, Procedural.pt(at), Geom::Vector3d.new(*vec.map { |v| Procedural.mm(v) })))
      end

      def style!(model)
        ro = model.rendering_options
        { 'EdgeDisplayMode' => 1, 'DrawSilhouettes' => true, 'SilhouetteWidth' => 2, 'DrawHidden' => false, 'ExtendLines' => false,
          'ForegroundColor' => Sketchup::Color.new(40, 38, 36), 'DisplaySketchAxes' => false, 'SectionCutWidth' => 4,
          'SectionCutFilled' => true, 'SectionDefaultFillColor' => Sketchup::Color.new(150, 146, 140),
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
          vp = Layout::SketchUpModel.new(skp_path, Geom::Bounds2d.new(0.6, 0.6, 11.6, 9.6))
          idx = scene_index(vp, s[:scene])
          vp.current_scene = idx
          vp.perspective = false rescue nil
          vp.render_mode = Layout::SketchUpModel::HYBRID_RENDER rescue nil
          vp.preserve_scale_on_resize = true rescue nil
          vp.scale = 1.0 / s[:scale] if s[:scale]
          vp.line_weight = 0.5 rescue nil
          doc.add_entity(vp, layer, page)
          vp.render if vp.render_needed?
          caption!(doc, layer, page, s)
          facts << { 'sheet' => s[:number], 'scene_index' => idx, 'scale' => (1.0 / vp.scale).round(1) }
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
