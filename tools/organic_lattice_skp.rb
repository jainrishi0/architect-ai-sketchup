# Organic lattice pendant -> SketchUp component, saved and shot at the fitted camera plus seven orbit views.
# Run in a hidden SketchUp (-RubyStartup). Input: the package json made by tools/organic_lattice_build.py.
# Env: OL_PKG, OL_TEX (clay.png), OL_DIR (output folder), OL_NAME (file stem), OL_SKP (extra copy of the .skp, e.g. the
# model library), OL_TILE (mm per texture tile, default 300).
require 'json'
require 'fileutils'

module OrganicLatticeSkp
  extend self
  PKG = ENV['OL_PKG']
  TEX = ENV['OL_TEX']
  DIR = ENV['OL_DIR']
  NAME = ENV['OL_NAME'] || 'terracotta_chandelier'
  TILE = (ENV['OL_TILE'] || '300').to_f
  OUT = File.join(DIR, 'build_result.json')

  def res = (@res ||= { 'steps' => [] })
  def fin(status) = File.write(OUT, JSON.pretty_generate(res.merge('status' => status)))
  def pt(x, y, z) = Geom::Point3d.new(x.to_f.mm, y.to_f.mm, z.to_f.mm)

  def material(model, name, rgb, tex = nil)
    m = model.materials.add(name)
    m.color = Sketchup::Color.new(*rgb)
    m.texture = tex if tex
    m
  end

  def mesh_faces(entities, verts, tris, mat, flags)
    pm = Geom::PolygonMesh.new
    map = {}
    tris.each do |tri|
      idx = tri.map { |k| map[k] ||= pm.add_point(verts[k]) }
      pm.add_polygon(*idx) if idx.uniq.size == 3
    end
    entities.add_faces_from_mesh(pm, flags, mat, mat)
  end

  def build(model, d)
    defn = model.definitions.add('Terracotta chandelier')
    clay = material(model, 'Terracotta clay', [186, 104, 70], TEX)
    glow = material(model, 'Chandelier outlet glow amber', [255, 214, 158])
    bronze = material(model, 'Chandelier rod bronze', [112, 82, 56])
    disc = material(model, 'Chandelier diffuser warm', [255, 232, 188])
    flags = Geom::PolygonMesh::AUTO_SOFTEN | Geom::PolygonMesh::SMOOTH_SOFT_EDGES
    verts = d['verts'].map { |x, y, z| pt(x, y, z) }
    # clay: one PolygonMesh per dominant axis of the triangle, each with one planar UV (triplanar, tile OL_TILE mm)
    groups = Hash.new { |h, k| h[k] = [] }
    d['faces'].each do |tri|
      p0, p1, p2 = tri.map { |k| d['verts'][k] }
      n = [(p1[1] - p0[1]) * (p2[2] - p0[2]) - (p1[2] - p0[2]) * (p2[1] - p0[1]),
           (p1[2] - p0[2]) * (p2[0] - p0[0]) - (p1[0] - p0[0]) * (p2[2] - p0[2]),
           (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])].map(&:abs)
      groups[n.each_with_index.max[1]] << tri
    end
    pairs = [[1, 2], [0, 2], [0, 1]]
    groups.each do |ax, tris|
      pm = Geom::PolygonMesh.new
      map = {}
      tris.each do |tri|
        idx = tri.map do |k|
          map[k] ||= begin
            i = pm.add_point(verts[k])
            q = d['verts'][k]
            u, v = pairs[ax].map { |t| q[t] / TILE }
            pm.set_uv(i, Geom::Point3d.new(u, v, 1), true)
            pm.set_uv(i, Geom::Point3d.new(u, v, 1), false)
            i
          end
        end
        pm.add_polygon(*idx) if idx.uniq.size == 3
      end
      defn.entities.add_faces_from_mesh(pm, flags, clay, clay)
      res['steps'] << "clay axis #{ax}: #{tris.size}"
    end
    defn.entities.grep(Sketchup::Edge).each do |e|
      next unless e.faces.size == 2
      e.soft = e.smooth = true if e.faces[0].normal.angle_between(e.faces[1].normal) < 50.degrees
    end
    # glow liners: separate smooth revolved surfaces inside the outlets
    (d['liners'] || []).each do |l|
      g = defn.entities.add_group
      g.name = 'Glow liner'
      lv = l['verts'].map { |x, y, z| pt(x, y, z) }
      mesh_faces(g.entities, lv, l['faces'], glow, flags)
    end
    d['discs'].each do |c|
      g = defn.entities.add_group
      g.name = 'Diffuser'
      circ = g.entities.add_circle(pt(c['x'], c['y'], c['z']), Geom::Vector3d.new(0, 0, 1), c['r'].mm, 48)
      f = g.entities.add_face(circ)
      f.material = f.back_material = disc
    end
    # suspension: a small fixing cap on the body, a thin rod, a round ceiling canopy; every rod ends at one ceiling height
    rg = defn.entities.add_group
    rg.name = 'Suspension rods'
    d['rods'].each do |r|
      [[r['z0'] - 5, 14, 14.0], [r['z0'] + 9, r['z1'] - 14 - (r['z0'] + 9), 3.0], [r['z1'] - 14, 14, 45.0]].each do |z, h, rad|
        part = rg.entities.add_group # own group: a circle on the top face of the part below would not make a face
        circ = part.entities.add_circle(pt(r['x'], r['y'], z), Geom::Vector3d.new(0, 0, 1), rad.mm, 24)
        f = part.entities.add_face(circ)
        f.reverse! if f.normal.z < 0
        f.pushpull(h.mm)
      end
    end
    rg.entities.grep(Sketchup::Group).each { |g| g.entities.grep(Sketchup::Face).each { |f| f.material = f.back_material = bronze } }
    defn
  end

  def shoot(view, eye, target, up, fov, path, w, h)
    cam = Sketchup::Camera.new(pt(*eye), pt(*target), Geom::Vector3d.new(*up))
    cam.aspect_ratio = w.to_f / h
    cam.fov = fov # with the aspect set, SketchUp reads the angle as the HORIZONTAL one
    view.camera = cam
    view.write_image(filename: path, width: w, height: h, antialias: true)
  end

  def run
    d = JSON.parse(File.read(PKG))
    res['steps'] << 'start'
    fin('working')
    model = Sketchup.active_model
    FileUtils.mkdir_p(DIR)
    model.entities.clear!
    model.start_operation('organic lattice', true)
    defn = build(model, d)
    inst = model.entities.add_instance(defn, Geom::Transformation.new)
    inst.name = 'Terracotta chandelier'
    model.commit_operation
    res['steps'] << 'built'
    res['faces_in_model'] = defn.entities.grep(Sketchup::Face).size
    ro = model.rendering_options
    ro['BackgroundColor'] = Sketchup::Color.new(78, 66, 56)
    { 'DrawGround' => false, 'DrawHorizon' => false, 'DisplayInstanceAxes' => false, 'EdgeDisplayMode' => 0,
      'DrawSilhouettes' => false }.each do |k, v|
      begin
        ro[k] = v
      rescue StandardError => e
        res['steps'] << "option #{k}: #{e.message}"
      end
    end
    view = model.active_view
    view.write_image(filename: File.join(DIR, 'warmup.png'), width: 320, height: 240)
    shoot(view, d['eye'], d['target'], [0, 0, 1], d['hfov'], File.join(DIR, "#{NAME}_su.png"), d['w'], d['h'])
    res['steps'] << 'fitted camera shot'
    skp = File.join(DIR, "#{NAME}.skp")
    model.save(skp)
    FileUtils.cp(skp, ENV['OL_SKP']) if ENV['OL_SKP'] && !ENV['OL_SKP'].empty?
    # orbit views: the six sides plus a 3/4 from below, around the middle of the body and rods
    top = d['rods'].map { |r| r['z1'] }.max
    c = [0, 0, (top + 0) / 2.0 - 250]
    dist = 4600
    views = { 'front' => [[0, -dist, 0], [0, 0, 1]], 'back' => [[0, dist, 0], [0, 0, 1]],
              'left' => [[-dist, 0, 0], [0, 0, 1]], 'right' => [[dist, 0, 0], [0, 0, 1]],
              'top' => [[0, -1, dist], [0, 1, 0]], 'below' => [[0, -1, -dist], [0, -1, 0]],
              'three_quarter_below' => [[dist * 0.7, -dist * 0.7, -dist * 0.35], [0, 0, 1]] }
    views.each do |nm, (off, up)|
      cc = nm == 'top' || nm == 'below' ? [0, 0, 350] : c
      eye = [cc[0] + off[0], cc[1] + off[1], cc[2] + off[2]]
      shoot(view, eye, cc, up, 38, File.join(DIR, "#{NAME}_view_#{nm}.png"), 1200, 800)
    end
    res['steps'] << 'views'
    fin('saved')
  rescue Exception => e
    res['steps'] << "exc #{e.class} #{e.message} #{e.backtrace.first(6)}"
    fin('error')
  end
end
UI.start_timer(8, false) { OrganicLatticeSkp.run }
