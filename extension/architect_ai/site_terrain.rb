require 'json'

module ArchitectAI
  # W5: site terrain and massing. Terrain: the selected contour edges / curves (each at its own height) are sent to the engine
  # (/v1/site/terrain), which returns a triangulated surface; it is built as one smoothed group of Geom::PolygonMesh faces inside
  # a single operation (one Ctrl+Z). Massing: a selected plot face + planning limits -> the buildable envelope and one extruded
  # block per floor (/v1/site/massing). Both are plain actions with the usual (args, &done) signature.
  #
  # Selection for terrain_from_contours: contour edges and curves (any heights); optionally faces: with two or more faces the
  # largest is the site boundary and the next one is a flat pad (finished level = args['level'], else the height of that face);
  # a single face is the boundary. Everything is read in model coordinates and sent in millimetres.
  module Actions
    IDENTITY_TRANSFORM = Geom::Transformation.new
    TERRAIN_SMOOTH = 12 # Geom::PolygonMesh::SMOOTH_SOFT_EDGES (4) | AUTO_SOFTEN (8)

    def self.mm_arg(value, label)
      return nil if value.nil? || (value.is_a?(String) && value.strip.empty?)

      return value.to_f unless value.is_a?(String)

      Float(value.strip) # the panel fields and commander args are in mm
    rescue ArgumentError
      Units.parse(value, label).to_mm
    end

    # Selected entities with the transformation of the group or component they sit in (a selected group is searched one level deep).
    def self.site_flat_entities(sel)
      out = []
      sel.each do |e|
        if e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
          ents = e.is_a?(Sketchup::Group) ? e.entities : e.definition.entities
          ents.each { |c| out << [c, e.transformation] if c.is_a?(Sketchup::Edge) || c.is_a?(Sketchup::Face) }
        elsif e.is_a?(Sketchup::Edge) || e.is_a?(Sketchup::Face)
          out << [e, IDENTITY_TRANSFORM]
        end
      end
      out
    end


    def self.site_pt_mm(pt, tr)
      p = pt.transform(tr)
      [p.x.to_mm.round(2), p.y.to_mm.round(2), p.z.to_mm.round(2)]
    end

    # Contours: one polyline of [x, y, z] mm per curve, one per loose edge.
    def self.terrain_contours(flat)
      seen = {}
      lines = []
      faces = flat.map(&:first).grep(Sketchup::Face)
      flat.each do |e, tr|
        next unless e.is_a?(Sketchup::Edge)
        next if e.faces.any? { |f| faces.include?(f) } # the outline of a selected boundary / pad face is not a contour

        if e.curve
          next if seen[e.curve]

          seen[e.curve] = true
          lines << { 'points' => e.curve.vertices.map { |v| site_pt_mm(v.position, tr) }, 'closed' => e.curve.vertices.first == e.curve.vertices.last }
        else
          lines << { 'points' => [site_pt_mm(e.start.position, tr), site_pt_mm(e.end.position, tr)] }
        end
      end
      lines
    end

    def self.face_loop_mm(face, tr)
      face.outer_loop.vertices.map { |v| p = site_pt_mm(v.position, tr); [p[0], p[1]] }
    end

    # Faces of the selection, largest first: [[loop mm, z mm, face]]
    def self.site_faces(flat)
      faces = flat.select { |e, _| e.is_a?(Sketchup::Face) }
      faces.sort_by { |f, _| -f.area }.map { |f, tr| [face_loop_mm(f, tr), site_pt_mm(f.vertices.first.position, tr)[2], f] }
    end

    def self.terrain_from_contours(args, &done)
      guard(done) do
        flat = site_flat_entities(model.selection)
        lines = terrain_contours(flat)
        return done.call(false, 'Select the contour edges or curves (each at its own height) first') if lines.empty?

        payload = { 'contours' => lines, 'max_spacing_mm' => (mm_arg(args['max_spacing'], 'Max spacing') || 2000.0) }
        faces = site_faces(flat)
        payload['boundary'] = faces[0][0] if faces.size >= 1
        if faces.size >= 2
          payload['pad'] = faces[1][0]
          level = mm_arg(args['level'], 'Level')
          payload['level'] = level || faces[1][1]
        end
        Bridge.post('/v1/site/terrain', payload) do |ok, d|
          next done.call(false, d) unless ok

          guard(done) do
            group = build_terrain(d)
            cf = d['cut_fill']
            msg = "Terrain: #{d['triangle_count']} triangles, #{Units.length(d['z_min'])} to #{Units.length(d['z_max'])}, mean slope #{d['slope_deg_mean']} deg"
            msg += ", cut #{cf['cut_m3']} m3 / fill #{cf['fill_m3']} m3 at #{Units.length(cf['level_mm'])}" if cf
            done.call(true, msg, 'entity' => group.entityID, 'triangles' => d['triangle_count'], 'z_min' => d['z_min'], 'z_max' => d['z_max'],
                                 'slope_deg_mean' => d['slope_deg_mean'], 'slope_deg_max' => d['slope_deg_max'], 'flat_triangles' => d['flat_triangles'],
                                 'plan_area_m2' => (d['plan_area_mm2'] / 1e6).round(2), 'cut_fill' => cf, 'warnings' => d['warnings'])
          end
        end
      end
    end

    # One group, one operation: the engine mesh (0-based vertices and triangles, millimetres) as a smoothed PolygonMesh.
    def self.build_terrain(d)
      verts = d['vertices']
      tris = d['triangles']
      Builder.operation(model, 'Terrain from contours') do
        group = model.entities.add_group
        group.name = 'Terrain'
        mesh = Geom::PolygonMesh.new(verts.size, tris.size)
        idx = verts.map { |v| mesh.add_point(Geom::Point3d.new(v[0].mm, v[1].mm, v[2].mm)) } # add_point answers the 1-based index
        tris.each { |t| mesh.add_polygon(idx[t[0]], idx[t[1]], idx[t[2]]) }
        group.entities.fill_from_mesh(mesh, true, TERRAIN_SMOOTH)
        mat = model.materials['AI Terrain'] || model.materials.add('AI Terrain')
        mat.color = Sketchup::Color.new(150, 160, 118)
        group.material = mat
        group.set_attribute(DICT, 'type', 'terrain')
        group.set_attribute(DICT, 'terrain', JSON.generate({ 'z_min' => d['z_min'], 'z_max' => d['z_max'], 'slope_deg_mean' => d['slope_deg_mean'],
                                                            'plan_area_mm2' => d['plan_area_mm2'], 'cut_fill' => d['cut_fill'] }))
        group
      end
    end

    # ---- massing -------------------------------------------------------------------------------------------------------
    # The plot: args['plot'] ([[x, y] mm, ...]) or the largest horizontal face of the selection.
    def self.site_plot(args)
      @plot_z = (args['plot_z'] || 0).to_f
      return args['plot'] if args['plot'].is_a?(Array) && args['plot'].size >= 3

      flat = site_flat_entities(model.selection)
      flat = flat.select { |e, _| e.is_a?(Sketchup::Face) && e.normal.z.abs > 0.99 }
      best = flat.max_by { |f, _| f.area }
      return nil unless best

      @plot_z = site_pt_mm(best[0].vertices.first.position, best[1])[2] # the massing sits on the plot face
      face_loop_mm(best[0], best[1])
    end

    def self.site_massing_build(args, &done)
      guard(done) do
        plot = site_plot(args)
        return done.call(false, 'Select the plot (a flat face), or pass the plot corners') unless plot

        sb = {}
        %w[front side rear].each { |k| v = mm_arg(args["setback_#{k}"], "#{k.capitalize} setback"); sb[k] = v if v }
        uniform = mm_arg(args['setback'], 'Setback')
        payload = { 'plot' => plot, 'setbacks' => (sb.empty? ? uniform : sb), 'front_edge' => (args['front_edge'] || 0).to_i,
                    'floor_height_mm' => (mm_arg(args['floor_height'], 'Floor height') || 3000.0) }
        payload['far'] = args['far'].to_f unless args['far'].to_s.strip.empty?
        payload['coverage_pct'] = args['coverage_pct'].to_f unless args['coverage_pct'].to_s.strip.empty?
        h = mm_arg(args['height_limit'], 'Height limit')
        payload['height_limit_mm'] = h if h
        payload['max_floors'] = args['max_floors'].to_i unless args['max_floors'].to_s.strip.empty?
        Bridge.post('/v1/site/massing', payload) do |ok, d|
          next done.call(false, d) unless ok

          guard(done) do
            group = build_massing(d, plot)
            msg = "Massing: #{d['floors']} floors, FAR #{d['far_achieved']}, coverage #{d['coverage_achieved_pct']} %, height #{Units.length(d['height_mm'])}"
            msg += " (limits reached: #{d['binding'].join(', ')})" unless d['binding'].empty?
            done.call(true, msg, 'entity' => group.entityID, 'floors' => d['floors'], 'far_achieved' => d['far_achieved'],
                                 'coverage_pct' => d['coverage_achieved_pct'], 'binding' => d['binding'], 'warnings' => d['warnings'],
                                 'envelope' => d['envelope'], 'envelope_area_m2' => (d['envelope_area_mm2'] / 1e6).round(2))
          end
        end
      end
    end

    def self.massing_face(ents, poly, z_mm)
      pts = poly.map { |p| Geom::Point3d.new(p[0].mm, p[1].mm, z_mm.mm) }
      face = ents.add_face(pts)
      face.reverse! if face.normal.z < 0
      face
    end

    # One group: the envelope outline at ground level and a group per floor block, each extruded by its floor height.
    def self.build_massing(d, _plot)
      z0 = @plot_z.to_f # mm: the plot face level (site_plot)
      Builder.operation(model, 'Site massing') do
        group = model.entities.add_group
        group.name = 'Massing'
        group.set_attribute(DICT, 'type', 'massing')
        group.set_attribute(DICT, 'massing', JSON.generate({ 'floors' => d['floors'], 'far' => d['far_achieved'],
                                                            'coverage_pct' => d['coverage_achieved_pct'], 'binding' => d['binding'] }))
        env = group.entities.add_group
        env.name = 'Buildable envelope'
        massing_face(env.entities, d['envelope'], z0)
        d['blocks'].each do |b|
          fg = group.entities.add_group
          fg.name = "Floor #{b['floor'] + 1}#{b['partial'] ? ' (part)' : ''}"
          face = massing_face(fg.entities, b['polygon'], b['z0_mm'] + z0)
          face.pushpull((b['z1_mm'] - b['z0_mm']).mm)
          fg.set_attribute(DICT, 'type', 'massing_floor')
          fg.set_attribute(DICT, 'area_mm2', b['area_mm2'])
        end
        group
      end
    end
  end
end
