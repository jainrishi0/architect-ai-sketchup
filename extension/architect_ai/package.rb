require 'json'
autoload :CSV, 'csv' # read on first use, not at every SketchUp start

module ArchitectAI
  # Q10: the presentation package of a built house, generated in one call, into a folder next to the saved model:
  # exterior views, per storey a plan, a cutaway, a dollhouse and a reflected ceiling plan, an eye-level view of every
  # room, the door / window schedule and stair data as CSV, and checklist.json with a check of every image (written,
  # right size, not blank). Viewport images (SketchUp styles); photoreal images come from the Photoreal render button.
  module Package
    W, H = 1920, 1200

    def self.model = Sketchup.active_model

    def self.build(args, &done)
      house = House.find or return done.call(false, 'Build the house first')
      return done.call(false, 'Save the model first: the package is written next to it') if model.path.empty? && !args['dir']

      dir = args['dir'] || File.join(File.dirname(model.path), "#{model.title}_package") # tests pass a dir
      Dir.mkdir(dir) unless Dir.exist?(dir)
      read = ->(k, d) { (v = house.get_attribute(DICT, k)) ? JSON.parse(v) : d }
      storeys, views, schedule = read.call('storeys', []), read.call('views', []), read.call('schedule', [])
      view = model.active_view
      ro = model.rendering_options
      saved_cam = view.camera
      kept = { 'EdgeColorMode' => ro['EdgeColorMode'], 'DrawGround' => ro['DrawGround'], 'DisplaySectionPlanes' => ro['DisplaySectionPlanes'] }
      ro['DisplaySectionPlanes'] = false
      ro['DrawGround'] = false
      shots = []
      shot = lambda do |file, kind, eye, target, persp: true, fov: 60.0, height: nil|
        down = (target - eye).parallel?(Z_AXIS)
        cam = Sketchup::Camera.new(eye, target, down ? Y_AXIS : Z_AXIS, persp, fov)
        cam.height = height if height
        view.camera = cam
        path = File.join(dir, "#{file}.png")
        view.write_image(filename: path, width: W, height: H, antialias: true, transparent: false)
        shots << { 'file' => File.basename(path), 'kind' => kind, 'check' => check_image(path) }
      end
      parts = house.entities.grep(Sketchup::Group)
      b = house.bounds
      c = b.center
      r = b.diagonal / 2
      shot.call('01_exterior_se', 'exterior', c.offset(Geom::Vector3d.new(1, -1.2, 0.7), r * 2.2), c)
      shot.call('02_exterior_nw', 'exterior', c.offset(Geom::Vector3d.new(-1, 1.2, 0.7), r * 2.2), c)
      storeys.each_with_index do |st, i|
        tag = "#{10 + i * 10}_#{st['name'].downcase}"
        above = parts.select { |g| g.bounds.min.z.to_mm > st['top'] - 100 }
        above.each { |g| g.hidden = true }
        pl = parts.select { |g| !g.hidden? }
        pb = Geom::BoundingBox.new
        pl.each { |g| pb.add(g.bounds) }
        shot.call("#{tag}_plan", 'plan', pb.center.offset(Z_AXIS, 50_000.mm), pb.center, persp: false, height: [pb.width, pb.height * 1.6].max * 1.05)
        shot.call("#{tag}_cutaway", 'cutaway', pb.center.offset(Geom::Vector3d.new(0.9, -1.1, 1.3), pb.diagonal * 1.15), pb.center)
        above.each { |g| g.hidden = false }
        sp = model.entities.add_section_plane([Geom::Point3d.new(0, 0, (st['z'] + 1400).mm), Geom::Vector3d.new(0, 0, -1)])
        model.entities.active_section_plane = sp
        shot.call("#{tag}_dollhouse", 'dollhouse', pb.center.offset(Geom::Vector3d.new(1, -1, 0.82), 60_000.mm), pb.center,
                  persp: false, height: pb.diagonal * 0.78)
        model.entities.active_section_plane = nil
        sp.erase!
        # reflected ceiling plan: cut 2 m up, looking up at the ceilings and lights (true view from below)
        zc = (st['z'] + 2000).mm
        rp = model.entities.add_section_plane([Geom::Point3d.new(0, 0, zc), Geom::Vector3d.new(0, 0, 1)])
        model.entities.active_section_plane = rp
        shot.call("#{tag}_rcp", 'rcp', Geom::Point3d.new(pb.center.x, pb.center.y, zc - 1000.mm), Geom::Point3d.new(pb.center.x, pb.center.y, zc),
                  persp: false, height: [pb.width, pb.height].max * 1.1)
        model.entities.active_section_plane = nil
        rp.erase!
      end
      views.each_with_index do |v, i|
        shot.call(format('%02d_view_%s', 60 + i, v['name'].downcase.tr(' ', '_')), 'eye level',
                  Geom::Point3d.new(*v['eye'].map(&:mm)), Geom::Point3d.new(*v['target'].map(&:mm)), fov: (v['fov'] || 65).to_f)
      end
      unless schedule.empty?
        CSV.open(File.join(dir, 'opening_schedule.csv'), 'w') do |csv|
          keys = %w[ref storey kind family exterior width_mm height_mm sill_mm wall_mm]
          csv << keys
          schedule.each { |row| csv << keys.map { |k| row[k] } }
        end
      end
      stairs = read.call('stairs', {})
      File.write(File.join(dir, 'stairs.json'), JSON.pretty_generate(stairs)) unless stairs.empty?
      ok = shots.all? { |s| s['check']['ok'] }
      File.write(File.join(dir, 'checklist.json'), JSON.pretty_generate('images' => shots, 'all_ok' => ok, 'schedule_rows' => schedule.size,
                                                                        'note' => 'viewport images; photoreal: Rendering > Photoreal render'))
      done.call(ok, "Presentation package: #{shots.size} images#{schedule.empty? ? '' : ', opening schedule'}" \
                    "#{stairs.empty? ? '' : ', stair data'} in #{dir}#{ok ? '' : ' (some images failed their check: see checklist.json)'}",
                'dir' => dir, 'images' => shots, 'schedule_rows' => schedule.size)
    ensure
      kept&.each { |k, v| ro[k] = v }
      view.camera = saved_cam if saved_cam
    end

    # An image passes when it was written at the right size and is not blank: sampled pixels vary.
    def self.check_image(path)
      return { 'ok' => false, 'why' => 'not written' } unless File.exist?(path)

      rep = Sketchup::ImageRep.new(path)
      lum = (0...24).flat_map { |j| (0...32).map { |i| c = rep.color_at_uv((i + 0.5) / 32, (j + 0.5) / 24); 0.2126 * c.red + 0.7152 * c.green + 0.0722 * c.blue } }
      mean = lum.sum / lum.size
      spread = Math.sqrt(lum.sum { |l| (l - mean)**2 } / lum.size)
      size_ok = rep.width == W && rep.height == H
      { 'ok' => size_ok && spread > 4, 'width' => rep.width, 'height' => rep.height, 'mean' => mean.round(1), 'spread' => spread.round(1) }
    end
  end
end
