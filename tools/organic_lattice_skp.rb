# Organic lattice pendant -> SketchUp component, saved and shot at the fitted camera. Run in a hidden SketchUp
# (-RubyStartup). Input: the package json made by tools/organic_lattice_build.py. Env: OL_PKG, OL_TEX (clay.png),
# OL_DIR (output folder), OL_NAME (file stem), OL_SKP (extra copy of the .skp, e.g. the model library).
require 'json'
require 'fileutils'

module OrganicLatticeSkp
  extend self
  PKG = ENV['OL_PKG']
  TEX = ENV['OL_TEX']
  DIR = ENV['OL_DIR']
  NAME = ENV['OL_NAME'] || 'terracotta_chandelier'
  TILE = (ENV['OL_TILE'] || '300').to_f # mm covered by one texture tile
  OUT = File.join(DIR, 'build_result.json')

  def res = (@res ||= { 'steps' => [] })
  def fin(status) = File.write(OUT, JSON.pretty_generate(res.merge('status' => status)))
  def pt(x, y, z) = Geom::Point3d.new(x.to_f.mm, y.to_f.mm, z.to_f.mm)

  def material(model, name, rgb, tex = nil, alpha = nil)
    m = model.materials.add(name)
    m.color = Sketchup::Color.new(*rgb)
    m.texture = tex if tex
    m.alpha = alpha if alpha
    m
  end

  def build(model, d)
    defn = model.definitions.add('Terracotta chandelier')
    clay = material(model, 'Terracotta clay', [186, 104, 70], TEX)
    glow1 = material(model, 'Chandelier outlet glow amber', [255, 205, 140])
    glow2 = material(model, 'Chandelier hole glow amber', [232, 154, 96])
    bronze = material(model, 'Chandelier rod bronze', [112, 82, 56])
    disc = material(model, 'Chandelier diffuser warm', [255, 226, 176])
    verts = d['verts'].map { |x, y, z| pt(x, y, z) }
    # one PolygonMesh per class (add_face one by one is far too slow on 60k+ triangles); the clay is split by the
    # dominant axis of each triangle so every part has one planar UV mapping (triplanar, tile 0.5 m)
    groups = Hash.new { |h, k| h[k] = [] }
    d['faces'].each_with_index do |tri, i|
      c = d['cls'][i]
      if c == 0
        p0, p1, p2 = tri.map { |k| d['verts'][k] }
        n = [(p1[1] - p0[1]) * (p2[2] - p0[2]) - (p1[2] - p0[2]) * (p2[1] - p0[1]),
             (p1[2] - p0[2]) * (p2[0] - p0[0]) - (p1[0] - p0[0]) * (p2[2] - p0[2]),
             (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])].map(&:abs)
        groups[[0, n.each_with_index.max[1]]] << tri
      else
        groups[[c, 0]] << tri
      end
    end
    pairs = [[1, 2], [0, 2], [0, 1]]
    flags = Geom::PolygonMesh::AUTO_SOFTEN | Geom::PolygonMesh::SMOOTH_SOFT_EDGES
    groups.each do |(c, ax), tris|
      pm = Geom::PolygonMesh.new
      map = {}
      tris.each do |tri|
        idx = tri.map do |k|
          map[k] ||= begin
            i = pm.add_point(verts[k])
            if c == 0
              q = d['verts'][k]
              u, v = pairs[ax].map { |t| q[t] / TILE }
              pm.set_uv(i, Geom::Point3d.new(u, v, 1), true)
              pm.set_uv(i, Geom::Point3d.new(u, v, 1), false)
            end
            i
          end
        end
        pm.add_polygon(*idx) if idx.uniq.size == 3
      end
      m = c == 0 ? clay : (c == 1 ? glow1 : glow2)
      defn.entities.add_faces_from_mesh(pm, flags, m, m)
      res['steps'] << "mesh class #{c}/#{ax}: #{tris.size}"
      fin('working')
    end
    # one soft surface; the rim of every outlet (a sharp turn) stays a visible edge
    defn.entities.grep(Sketchup::Edge).each do |e|
      next unless e.faces.size == 2
      a = e.faces[0].normal.angle_between(e.faces[1].normal)
      e.soft = e.smooth = true if a < 50.degrees
    end
    d['discs'].each do |c|
      g = defn.entities.add_group
      g.name = 'Diffuser'
      circ = g.entities.add_circle(pt(c['x'], c['y'], c['z']), Geom::Vector3d.new(0, 0, 1), c['r'].mm, 40)
      f = g.entities.add_face(circ)
      f.material = f.back_material = disc
    end
    rg = defn.entities.add_group
    rg.name = 'Suspension rods'
    d['rods'].each do |r|
      circ = rg.entities.add_circle(pt(r['x'], r['y'], r['z0']), Geom::Vector3d.new(0, 0, 1), 3.mm, 12)
      f = rg.entities.add_face(circ)
      f.reverse! if f.normal.z < 0
      f.pushpull(((r['z1'] - r['z0'])).mm)
    end
    rg.entities.grep(Sketchup::Face).each { |f| f.material = f.back_material = bronze }
    defn
  end

  def shoot(view, d, path, w, h)
    cam = Sketchup::Camera.new(pt(*d['eye']), pt(*d['target']), Geom::Vector3d.new(*d['up'].then { |u| [0, 0, 1] }))
    cam.aspect_ratio = w.to_f / h
    cam.fov = d['hfov'] # with the aspect set, SketchUp reads the angle as the HORIZONTAL one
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
    ro['DrawGround'] = false
    ro['DrawHorizon'] = false
    { 'DisplayInstanceAxes' => false, 'EdgeDisplayMode' => 0, 'DrawSilhouettes' => false, 'DrawHiddenGeometry' => false }.each do |k, v|
      begin
        ro[k] = v
      rescue StandardError => e
        res['steps'] << "option #{k}: #{e.message}"
      end
    end
    view = model.active_view
    view.write_image(filename: File.join(DIR, 'warmup.png'), width: 320, height: 240)
    w, h = d['w'], d['h']
    shoot(view, d, File.join(DIR, "#{NAME}_su.png"), w, h)
    res['steps'] << 'shot'
    skp = File.join(DIR, "#{NAME}.skp")
    model.save(skp)
    FileUtils.cp(skp, ENV['OL_SKP']) if ENV['OL_SKP'] && !ENV['OL_SKP'].empty?
    # the silhouette is read from the shot itself: the background is one flat colour (78,66,56)
    fin('saved')
  rescue Exception => e
    res['steps'] << "exc #{e.class} #{e.message} #{e.backtrace.first(6)}"
    fin('error')
  end
end
UI.start_timer(8, false) { OrganicLatticeSkp.run }
