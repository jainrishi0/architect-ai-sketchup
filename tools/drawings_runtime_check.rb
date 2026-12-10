# Drawings runtime check, run inside a separate hidden SketchUp by tools/drawings_runtime_check.py (never the owner's windows).
# Loads the extension from ARCHITECT_AI_CHECK_DIR, builds a small house of known sizes in the empty model (a rectangular
# Study 4000 x 3000, an L-shaped Living, a Den with a splayed wall; real door and window holes; a piece of furniture in
# each), then runs every drawing and schedule action on it and checks what they return and write: counts, the dimension
# texts that must be on a drawing, measured areas, and that every file exists and is whole. Writes "PASS name" /
# "FAIL name: why" lines, then "done", to ARCHITECT_AI_CHECK_OUT. Drawings go to ARCHITECT_AI_TEST_OUTDIR only.
require 'json'
require 'fileutils'
require 'zlib'

UI.start_timer(5, false) do
  dir = ENV['ARCHITECT_AI_CHECK_DIR'].to_s
  out = ENV['ARCHITECT_AI_CHECK_OUT'].to_s
  work = ENV['ARCHITECT_AI_TEST_OUTDIR'].to_s
  lines = []
  only = ENV['ARCHITECT_AI_CHECK_ONLY'].to_s
  check = lambda do |name, &blk|
    next if !only.empty? && name !~ /#{only}/i # --only: just the checks whose name matches (the house is always built)

    File.write(out, (lines + ["RUNNING #{name}"]).join("\n")) # progress on disk: a hang shows where it stopped
    r = blk.call
    lines << (r == true ? "PASS #{name}" : "FAIL #{name}: #{r.inspect[0, 400]}")
  rescue Exception => e # rubocop:disable Lint/RescueException
    lines << "FAIL #{name}: #{e.class}: #{e.message[0, 300]} #{e.backtrace&.first}"
  end
  begin
    FileUtils.mkdir_p(work)
    File.read(File.join(dir, 'main.rb'))[/%w\[([^\]]+)\]/, 1].to_s.split.each do |f|
      load File.join(dir, "#{f}.rb")
    rescue Exception => e # rubocop:disable Lint/RescueException -- another file's fault must not hide the drawings' state
      lines << "FAIL load #{f}.rb: #{e.class}: #{e.message.lines.first.to_s.strip[0, 200]}"
    end
    a = ArchitectAI
    d = a::DrawingsAI
    model = Sketchup.active_model
    model.entities.clear!
    uo = model.options['UnitsOptions']
    set_units = lambda do |unit, format|
      uo['LengthUnit'] = unit
      uo['LengthFormat'] = format
    end
    set_units.call(2, 0) # millimetres

    # ---- the house: outlines counter-clockwise, mm
    rooms = [{ 'id' => 'G-R1', 'name' => 'Study', 'type' => 'study', 'storey' => 'Ground', 'area_m2' => 12.0, 'outline' => [[0, 0], [4000, 0], [4000, 3000], [0, 3000]] },
             { 'id' => 'G-R2', 'name' => 'Living', 'type' => 'living', 'storey' => 'Ground', 'area_m2' => 27.0,
               'outline' => [[4150, 0], [10_150, 0], [10_150, 3000], [7150, 3000], [7150, 6000], [4150, 6000]] },
             { 'id' => 'G-R3', 'name' => 'Den', 'type' => 'study', 'storey' => 'Ground', 'area_m2' => 10.9, 'outline' => [[0, 3150], [4000, 3150], [4000, 6000], [1000, 6000], [0, 5000]] }]
    k = 115 / Math.sqrt(2)
    opens = [{ 'ref' => 'G-W1', 'kind' => 'window', 'centre' => [2000, -115], 'wall_mm' => 230, 'width_mm' => 1500, 'height_mm' => 1200, 'sill_mm' => 900, 'exterior' => true },
             { 'ref' => 'G-D1', 'kind' => 'door', 'centre' => [4075, 1500], 'wall_mm' => 150, 'width_mm' => 900, 'height_mm' => 2100, 'sill_mm' => 0 },
             { 'ref' => 'G-W2', 'kind' => 'window', 'centre' => [5650, 6115], 'wall_mm' => 230, 'width_mm' => 1800, 'height_mm' => 1200, 'sill_mm' => 900, 'exterior' => true },
             { 'ref' => 'G-D2', 'kind' => 'door', 'centre' => [4075, 4500], 'wall_mm' => 150, 'width_mm' => 900, 'height_mm' => 2100, 'sill_mm' => 0 },
             { 'ref' => 'G-W3', 'kind' => 'window', 'centre' => [500 - k, 5500 + k], 'wall_mm' => 230, 'width_mm' => 800, 'height_mm' => 1200, 'sill_mm' => 900, 'exterior' => true }]
            .map { |o| o.merge('storey' => 'Ground', 'family' => o['kind'] == 'door' ? 'flush' : 'sliding') }
    height = 3000.0
    pt = ->(x, y, z) { Geom::Point3d.new(x.to_f.mm, y.to_f.mm, z.to_f.mm) }
    mat = lambda do |name, rgb|
      model.materials[name] || model.materials.add(name).tap { |m| m.color = Sketchup::Color.new(*rgb) }
    end
    prism = lambda do |ents, pts, z0, z1, name, attrs, material = nil|
      g = ents.add_group
      g.name = name
      f = g.entities.add_face(pts.map { |x, y| pt.call(x, y, z0) })
      f.reverse! if f.normal.z.negative?
      f.pushpull((z1 - z0).to_f.mm)
      attrs.each { |key, v| g.set_attribute(a::DICT, key, v) }
      g.material = material if material
      g
    end
    zone = lambda do |ents, name, attrs|
      g = ents.add_group
      g.name = name
      attrs.each { |key, v| g.set_attribute(a::DICT, key, v) }
      g
    end
    model.start_operation('Drawings check house', true)
    walls_tag = model.layers['AI Walls'] || model.layers.add('AI Walls')
    house = zone.call(model.entities, 'House', 'type' => 'house')
    storey = zone.call(house.entities, 'Ground', 'type' => 'storey')
    shell = zone.call(storey.entities, 'Shell', 'type' => 'zone', 'zone' => 'shell')
    wg = shell.entities.add_group
    wg.name = 'Walls'
    paint = mat.call('AI White Paint', [240, 238, 232])
    inside = ->(x, y) { rooms.any? { |r| d.in_poly?(x, y, r['outline']) } }
    shared = [['G-R1', 1], ['G-R3', 0], ['G-R3', 1]] # partitions another room's edge already builds: the Living's west wall, the Study's north wall
    wall = lambda do |pts, z0, z1|
      g = prism.call(wg.entities, pts, z0, z1, 'Wall', { 'type' => 'part', 'category' => 'Wall' }, paint)
      g.layer = walls_tag
    end
    posts = {}
    rooms.each do |r|
      o = r['outline']
      m = o.size
      dir = ->(i) { (q = o[(i + 1) % m]) && (l = Math.hypot(q[0] - o[i % m][0], q[1] - o[i % m][1])) && [(q[0] - o[i % m][0]) / l, (q[1] - o[i % m][1]) / l, l] }
      thick = lambda do |i| # an outside wall 230, a partition (a room beyond it) 150
        p = o[i % m]
        ex, ey, l = dir.call(i)
        [0.25, 0.5, 0.75].any? { |f| inside.call(p[0] + (ex * l * f) + (ey * 400), p[1] + (ey * l * f) - (ex * 400)) } ? 150.0 : 230.0
      end
      m.times do |i|
        p = o[i]
        ex, ey, len = dir.call(i)
        n = [ey, -ex]
        t = thick.call(i)
        # the corner at p: where two walls turn outward round the room and one is an outside wall, a post fills the corner
        px, py, = dir.call(i - 1)
        np = [py, -px]
        tp = thick.call(i - 1)
        key = [(p[0] + (((np[0] * tp) + (n[0] * t)) / 2)).round, (p[1] + (((np[1] * tp) + (n[1] * t)) / 2)).round]
        if ((px * ey) - (py * ex)) > 1e-6 && [t, tp].max > 200 && !posts[key]
          posts[key] = true
          wall.call([p, [p[0] + (np[0] * tp), p[1] + (np[1] * tp)], [p[0] + (np[0] * tp) + (n[0] * t), p[1] + (np[1] * tp) + (n[1] * t)], [p[0] + (n[0] * t), p[1] + (n[1] * t)]], 0, height)
        end
        next if shared.include?([r['id'], i])

        qx, qy, = dir.call(i + 1)
        stop = ((ex * qy) - (ey * qx)) < -1e-6 ? len - thick.call(i + 1) : len # at an inward corner the next wall's end closes this one's face
        piece = lambda do |t0, t1, z0, z1| # the wall from t0 to t1 along the edge, z0 to z1, t thick outward
          next if t1 - t0 < 1 || z1 - z0 < 1

          at = ->(tt, off) { [p[0] + (ex * tt) + (n[0] * off), p[1] + (ey * tt) + (n[1] * off)] }
          wall.call([at.call(t0, 0), at.call(t1, 0), at.call(t1, t), at.call(t0, t)], z0, z1)
        end
        holes = opens.filter_map do |op|
          along = ((op['centre'][0] - p[0]) * ex) + ((op['centre'][1] - p[1]) * ey)
          off = ((op['centre'][0] - p[0]) * n[0]) + ((op['centre'][1] - p[1]) * n[1])
          [along, op] if along.between?(0, len) && off.between?(0, t)
        end.sort_by(&:first)
        cur = 0.0
        holes.each do |along, op|
          h0 = along - (op['width_mm'] / 2.0)
          h1 = along + (op['width_mm'] / 2.0)
          piece.call(cur, h0, 0, height)
          piece.call(h0, h1, 0, op['sill_mm'])
          piece.call(h0, h1, op['sill_mm'] + op['height_mm'], height)
          cur = h1
        end
        piece.call(cur, stop, 0, height)
      end
    end
    prism.call(shell.entities, [[-230, -230], [10_380, -230], [10_380, 6230], [-230, 6230]], -150, 0, 'Slab', { 'type' => 'part', 'category' => 'Slab' }, mat.call('AI Concrete', [170, 170, 170]))
    oak = mat.call('AI Oak Plank', [186, 150, 110])
    white = mat.call('AI Ceiling White', [248, 248, 246])
    wood = mat.call('AI Walnut', [110, 78, 56])
    things = { 'G-R1' => ['Table', [1400, 1200, 2600, 1800], 750], 'G-R2' => ['Sofa', [5000, 4800, 7000, 5700], 800], 'G-R3' => ['Cabinet', [2600, 5550, 3800, 5990], 900] }
    rooms.each do |r|
      z = zone.call(storey.entities, r['name'], 'type' => 'zone', 'zone' => 'room', 'room_id' => r['id'])
      prism.call(z.entities, r['outline'], 0, 10, 'Floor', { 'type' => 'part', 'category' => 'Floor finish - Oak plank' }, oak)
      prism.call(z.entities, r['outline'], height - 10, height, 'Ceiling', { 'type' => 'part', 'category' => 'Ceiling paint' }, white)
      name, (x0, y0, x1, y1), h = things[r['id']]
      prism.call(z.entities, [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], 10, 10 + h, name, { 'type' => 'furniture', 'template' => 'check' }, wood)
    end
    # a tall crate standing outside every room, in the Living's notch: no elevation of the Living may show it. Its
    # material names a panelled finish, so wherever it is drawn its faces carry joints on an A-OTHER-PATTERN layer.
    prism.call(storey.entities, [[8200, 4200], [8800, 4200], [8800, 4800], [8200, 4800]], 0, 2600, 'Crate', { 'type' => 'part', 'category' => 'Crate' }, mat.call('AI Panel crate', [200, 60, 200]))
    house.set_attribute(a::DICT, 'rooms', JSON.generate(rooms))
    house.set_attribute(a::DICT, 'storeys', JSON.generate([{ 'name' => 'Ground', 'z' => 0, 'top' => height }]))
    house.set_attribute(a::DICT, 'schedule', JSON.generate(opens))
    model.commit_operation

    # ---- helpers
    act = lambda do |name, args|
      got = nil
      a::Actions.public_send(name, { 'dir' => File.join(work, name) }.merge(args)) { |ok, text, data| got = [ok, text.to_s, data || {}] }
      got or raise "#{name} did not answer before it returned"
    end
    files_in = lambda do |x, acc = []|
      case x
      when Hash then x.each_value { |v| files_in.call(v, acc) }
      when Array then x.each { |v| files_in.call(v, acc) }
      when String then acc << x if x =~ /\.(svg|dxf|png|pdf|csv)\z/i && x =~ %r{[/\\]}
      end
      acc
    end
    whole = lambda do |path| # nil when the file is whole, else what is wrong with it
      return "missing #{File.basename(path)}" unless File.file?(path)

      s = File.binread(path)
      base = File.basename(path)
      case File.extname(path).downcase
      when '.svg'
        t = s.force_encoding('utf-8')
        return "#{base}: not an svg" unless t.include?('<svg') && t.rstrip.end_with?('</svg>')
        return "#{base}: NaN in it" if t =~ /NaN|Infinity/
        n = t.scan(/<(?:path|line|polygon|polyline|rect|circle|image)\b/).size # (a board is a few pictures and their frames)
        return "#{base}: only #{n} shapes" if n < 8
      when '.dxf'
        return "#{base}: no ENTITIES or EOF" unless s.include?('ENTITIES') && s.rstrip.end_with?('EOF')
        return "#{base}: NaN in it" if s =~ /NaN|Infinity/i
      when '.png' then return "#{base}: not a png (#{s.bytesize} bytes)" unless s.bytesize > 2000 && s.byteslice(1, 3) == 'PNG'
      when '.pdf' then return "#{base}: not a pdf (#{s.bytesize} bytes)" unless s.bytesize > 2000 && s.start_with?('%PDF')
      when '.csv' then return "#{base}: empty" if s.lines.size < 2
      end
      nil
    end
    files_ok = lambda do |data, need|
      fs = files_in.call(data).uniq
      bad = fs.filter_map { |f| whole.call(f) }
      next bad.first(3) if bad.any?

      missing = need.reject { |ext| fs.any? { |f| f.downcase.end_with?(ext) } }
      missing.empty? ? nil : "no #{missing.join(', ')} file in the result (#{fs.size} files)"
    end
    texts = ->(path) { File.read(path, encoding: 'utf-8').scan(/<text[^>]*>([^<]*)</).flatten }
    has = ->(path, *words) { (miss = words.reject { |w| texts.call(path).any? { |t| t.include?(w) } }).empty? ? nil : "#{File.basename(path)} lacks #{miss.inspect}" }
    svg_of = ->(e) { e['files']['svg'] }
    all_of = ->(*r) { r.compact.empty? ? true : r.compact }

    # ---- the checks
    check.call('the check house is read: 3 rooms, the Study a compass room, the Living and the Den not') do
      r = d.rooms
      [r.map(&:label), r.map { |x| d.compass_room?(x.outline) }] == [%w[Study Living Den], [true, false, false]] ? true : [r.map(&:label), r.map { |x| d.compass_room?(x.outline) }]
    end
    check.call('drawings_rooms lists the three rooms') do
      ok, text, data = act.call('drawings_rooms', {})
      ok && data['rooms'].size == 3 ? true : [ok, text]
    end
    check.call('drawings_room_plan: the Study with its overall sizes and its opening tags') do
      ok, text, data = act.call('drawings_room_plan', 'room' => 'Study', 'scenes' => false)
      next [ok, text] unless ok

      svg = files_in.call(data).find { |f| f.end_with?('.svg') }
      all_of.call(files_ok.call(data, %w[.svg .dxf]), svg && has.call(svg, '4000', '3000', 'STUDY'))
    end
    check.call('drawings_room_ceiling: ceiling plan and floor plan of the Study') do
      ok, text, data = act.call('drawings_room_ceiling', 'room' => 'Study', 'scenes' => false)
      svgs = files_in.call(data).select { |f| f.end_with?('.svg') }
      ok && svgs.size == 2 ? all_of.call(files_ok.call(data, %w[.svg .dxf])) : [ok, text, svgs.size]
    end
    check.call('drawings_room_elevations: four compass views of the Study, the window and the door on their walls, with their sizes') do
      ok, text, data = act.call('drawings_room_elevations', 'room' => 'Study', 'scenes' => false)
      next [ok, text] unless ok

      el = data['elevations']
      by = el.to_h { |e| [e['wall'], e] }
      next ['openings', el.map { |e| [e['wall'], e['openings']] }] unless el.map { |e| [e['wall'], e['openings']] } == [['N', 0], ['E', 1], ['S', 1], ['W', 0]]

      all_of.call(files_ok.call(data, %w[.svg .dxf]), has.call(svg_of.call(by['N']), '4000', '3000', 'FFL', 'FCL'), has.call(svg_of.call(by['S']), 'W1', 'WINDOW', '1500', '900', '1200'),
                  has.call(svg_of.call(by['E']), 'D1', 'DOOR', '2100'), has.call(svg_of.call(by['W']), 'Table'))
    end
    check.call('drawings_room_elevations with scenes: a scene and its picture for each wall') do
      ok, text, data = act.call('drawings_room_elevations', 'room' => 'Study', 'walls' => %w[N E])
      next [ok, text] unless ok

      pngs = data['scenes'].map { |s| s['png'] }.compact
      data['scenes'].size == 2 && pngs.size == 2 ? all_of.call(*pngs.map { |f| whole.call(f) }) : [data['scenes'].size, pngs.size]
    end
    check.call('drawings_room_elevations: the L-shaped Living gets one elevation for each of its six walls') do
      ok, text, data = act.call('drawings_room_elevations', 'room' => 'Living', 'scenes' => false)
      next [ok, text] unless ok

      el = data['elevations']
      got = [el.size, el.map { |e| e['length_mm'] }.sort, el.sum { |e| e['openings'] }]
      next got unless got == [6, [3000, 3000, 3000, 3000, 6000, 6000], 3]

      long_s = el.find { |e| e['looking'] == 'S' }
      all_of.call(files_ok.call(data, %w[.svg .dxf]), has.call(svg_of.call(long_s), '6000', 'KEY PLAN', 'WALL 1'))
    end
    check.call('the long wall of the L is drawn in two stretches, the one before the notch only 3000 deep') do
      w = d.walls_of(rooms[1]['outline']).find { |x| x[:bearing] == 'S' }
      w[:strips].map { |s| s.map(&:round) } == [[0, 3000, 6000], [3000, 6000, 3000]] ? true : w[:strips]
    end
    check.call('drawings_room_wall_elevations: the splayed wall of the Den true to size (1414), looking NW, with its window') do
      ok, text, data = act.call('drawings_room_wall_elevations', 'room' => 'Den', 'scenes' => false)
      next [ok, text] unless ok

      el = data['elevations']
      sp = el.find { |e| e['looking'] == 'NW' }
      next [el.size, el.map { |e| [e['looking'], e['length_mm'], e['openings']] }] unless el.size == 5 && sp && sp['length_mm'] == 1414 && sp['openings'] == 1

      all_of.call(files_ok.call(data, %w[.svg .dxf]), has.call(svg_of.call(sp), '1414', 'W3', 'WINDOW', '800'))
    end
    check.call('drawings_room_wall_elevations: walls = [2] draws that wall only, with its scene') do
      ok, text, data = act.call('drawings_room_wall_elevations', 'room' => 'Den', 'walls' => [2])
      ok && data['elevations'].map { |e| e['wall'] } == [2] && data['scenes'].size == 1 ? true : [ok, text]
    end
    check.call('drawings_room_wall_elevations: a wall number the room does not have is refused in words') do
      ok, text, = act.call('drawings_room_wall_elevations', 'room' => 'Den', 'walls' => [9], 'scenes' => false)
      !ok && text.include?('1 to 5') ? true : [ok, text]
    end
    check.call('the L-shaped Living: its name on the plan stands inside the room, and its sections cut through the room, not along the notch wall') do
      r = d.rooms.find { |x| x.label == 'Living' }
      next r.inner unless d.in_poly?(r.inner[0], r.inner[1], r.outline) && d.edge_distance(r.inner[0], r.inner[1], r.outline) > 1000

      ok, text, data = act.call('drawings_space_section', 'room' => 'Living', 'direction' => 'both', 'scenes' => false)
      next [ok, text] unless ok

      cuts = data['sections'].map { |x| x['cut_at_mm'] }
      cuts.compact.size == 2 && cuts.none? { |c| [3000, 7150].include?(c.to_f.round) } ? all_of.call(files_ok.call(data, %w[.svg .dxf])) : [cuts, data['sections'].first.keys]
    end
    check.call('a wall of the ground storey is hatched as masonry where it is cut, not as earth fill (the storey is called Ground)') do
      ok, text, data = act.call('drawings_space_section', 'room' => 'Study', 'direction' => 'N', 'scenes' => false)
      next [ok, text] unless ok

      t = texts.call(svg_of.call(data['sections'][0])).join(' | ')
      t =~ /brick/i && t !~ /earth/i ? true : t[0, 300]
    end
    check.call('drawings_space_section: sections of the Study looking north and east, cut walls filled') do
      ok, text, data = act.call('drawings_space_section', 'room' => 'Study', 'direction' => 'both', 'scenes' => false)
      next [ok, text] unless ok

      secs = data['sections']
      secs.size == 2 ? all_of.call(files_ok.call(data, %w[.svg .dxf]), has.call(svg_of.call(secs[0]), 'SECTION', '3000')) : secs.size
    end
    check.call('drawings_room_sheet: the Study on one A1 sheet, 8 drawings and its schedules, as SVG, PDF and PNG') do
      ok, text, data = act.call('drawings_room_sheet', 'room' => 'Study')
      next [ok, text] unless ok

      got = [data['drawings'].size, data['schedules'].keys.sort]
      got == [8, %w[finish furniture openings]] ? all_of.call(files_ok.call(data, %w[.svg .pdf .png]), has.call(data['files']['svg'], 'FINISH SCHEDULE', 'Table', 'Oak plank')) : got
    end
    check.call('drawings_room_sheet: the L-shaped Living on one sheet with all six wall elevations') do
      ok, text, data = act.call('drawings_room_sheet', 'room' => 'Living', 'pdf' => false)
      next [ok, text] unless ok

      n = data['drawings'].map { |x| x['title'] }
      n.size == 10 && n.count { |t| t =~ /\AWALL \d ELEVATION/ } == 6 ? all_of.call(files_ok.call(data, %w[.svg .png])) : n
    end
    # walls: the room's perimeter x 3000 less its doors and windows; a wall face running past a partition counts by its share
    { 'Study' => [12.0, (14.0 * 3) - 1.8 - 1.89], 'Living' => [27.0, (24.0 * 3) - (2 * 1.89) - 2.16], 'Den' => [10.9, (13.1142 * 3) - 1.89 - 0.96] }.each do |name, (floor_m2, walls_m2)|
      check.call("schedules_finish: the #{name} measures #{floor_m2} m2 of oak floor and ceiling and #{walls_m2.round(2)} m2 of wall, net of its doors and windows") do
        ok, text, data = act.call('schedules_finish', 'room' => name)
        next [ok, text] unless ok

        row = data['rooms'].first
        walls = row['walls'].sum { |w| w['area_m2'].to_f }
        got = [row.dig('floor', 'area_m2'), row.dig('floor', 'finish'), row.dig('ceiling', 'area_m2'), walls.round(2)]
        (got[0].to_f - floor_m2).abs < 0.06 && got[1] == 'Oak plank' && (got[2].to_f - floor_m2).abs < 0.06 && (walls - walls_m2).abs < 0.15 ? all_of.call(files_ok.call(data, %w[.csv])) : [got, walls_m2.round(2)]
      end
    end
    check.call('schedules_finish all: one row for each room') do
      ok, text, data = act.call('schedules_finish', 'all' => true)
      ok && data['rooms'].size == 3 ? true : [ok, text, data.keys]
    end
    check.call('schedules_doors_windows all: 2 doors and 3 windows, each with the rooms it joins') do
      ok, text, data = act.call('schedules_doors_windows', 'all' => true)
      next [ok, text] unless ok

      rows = data['openings'].to_h { |r| [r['ref'], [r['kind'], r['room'], r['connects_to'], r['width_mm']]] }
      want = { 'G-D1' => ['door', 'Study / Living', '-', 900], 'G-D2' => ['door', 'Living / Den', '-', 900], 'G-W1' => ['window', 'Study', 'Outside', 1500],
               'G-W2' => ['window', 'Living', 'Outside', 1800], 'G-W3' => ['window', 'Den', 'Outside', 800] }
      rows == want ? all_of.call(files_ok.call(data, %w[.csv])) : rows
    end
    check.call('schedules_furniture: the Study has its table, 1200 x 600 x 750') do
      ok, text, data = act.call('schedules_furniture', 'room' => 'Study')
      next [ok, text] unless ok

      flat = JSON.generate(data)
      flat.include?('Table') && flat =~ /1200\D+600\D+750/ ? all_of.call(files_ok.call(data, %w[.csv])) : flat[0, 300]
    end
    { 'model_elevations' => 4, 'model_section' => 1, 'model_plan' => 1, 'model_drawing_set' => 7 }.each do |name, n|
      check.call("#{name}: #{n} drawing(s) of the whole model, with level marks") do
        ok, text, data = act.call(name, 'scope' => 'model', 'scenes' => false)
        next [ok, text] unless ok

        data['drawings'].size == n ? all_of.call(files_ok.call(data, %w[.svg .dxf])) : [data['drawings'].size, text]
      end
    end
    # ---- presentation sheets and views of the same house
    { 'present_board' => [{ 'room' => 'Study' }, 'the board of the Study: its wall elevations above matching views'],
      'present_room_axon_sheet' => [{ 'room' => 'Study' }, 'the labelled axonometric section sheet of the Study'],
      'present_furniture_sheet' => [{ 'object' => 'Table' }, 'the detail sheet of the table'],
      'present_views' => [{ 'kinds' => %w[plan dollhouse], 'width' => 1200 }, 'plan and dollhouse views as scenes and pictures'] }.each do |name, (args, what)|
      check.call("#{name}: #{what}") do
        ok, text, data = act.call(name, args)
        next [ok, text] unless ok

        fs = files_in.call(data).uniq
        fs.empty? ? ['no file in the result', data.keys] : all_of.call(*fs.map { |f| whole.call(f) })
      end
    end
    check.call('present_style then present_restore: the view takes the presentation style and gives the old one back') do
      before = model.rendering_options['EdgeColorMode']
      ok, text, = act.call('present_style', 'variant' => 'clean_white')
      next [ok, text] unless ok

      ok2, text2, = act.call('present_restore', {})
      ok2 && model.rendering_options['EdgeColorMode'] == before ? true : [ok2, text2]
    end
    check.call('the long south wall of the Living does not show the crate standing in its notch, though an outside elevation does') do
      ok, text, data = act.call('drawings_room_wall_elevations', 'room' => 'Living', 'walls' => [1], 'scenes' => false)
      next [ok, text] unless ok

      e = data['elevations'][0]
      seen = Dir.glob(File.join(work, '**', '*.dxf')).select { |f| File.read(f).include?('A-OTHER-PATTERN') }.map { |f| File.basename(f) }
      next ['the crate is drawn nowhere: the check cannot tell', seen] if (seen - [File.basename(e['files']['dxf'])]).empty?

      e['looking'] == 'S' && !File.read(e['files']['dxf']).include?('A-OTHER-PATTERN') ? true : [e['looking'], seen]
    end
    check.call('schedules_finish: the walls of the Study by side: east 7.11 m2 (3000 x 3000 less its door), north 12.0, though the east face runs on past it') do
      ok, text, data = act.call('schedules_finish', 'room' => 'Study')
      next [ok, text] unless ok

      by = data['rooms'][0]['walls_by_side'].transform_values { |l| l.sum { |w| w['area_m2'].to_f }.round(2) }
      (by['E'].to_f - 7.11).abs < 0.1 && (by['N'].to_f - 12.0).abs < 0.1 && (by['S'].to_f - 10.2).abs < 0.1 && (by['W'].to_f - 9.0).abs < 0.1 ? true : by
    end
    check.call('present_board: the board of the L-shaped Living has its six walls, each a bare drawing marked not to scale, every picture found') do
      ok, text, data = act.call('present_board', 'room' => 'Living', 'pdf' => false)
      next [ok, text] unless ok

      svg = data['files']['svg']
      t = File.read(svg, encoding: 'utf-8')
      hrefs = t.scan(/<image[^>]*href="([^"]+)"/).flatten
      lost = hrefs.reject { |h| File.file?(File.expand_path(h, File.dirname(svg))) }
      els = data['elevations']
      bad = els.reject { |el| (x = File.read(el['files']['svg'], encoding: 'utf-8')).include?('Not to scale') && !x.include?('Scale 1:') && !x.include?('ARCHITECT AI') }
      els.size == 6 && data['views'].size == 6 && hrefs.size >= 12 && els.all? { |el| el['wall'].is_a?(Integer) && el['scale'] == 'NTS' } && lost.empty? && bad.empty? && t.include?('WALL 1, LOOKING S') ? true : [els.size, data['views'].size, hrefs.size, lost, bad.map { |el| el['wall'] }]
    end
    check.call('present_deck: a PowerPoint deck of the Study and the L-shaped Living: a cover, two views, a sheet and a board each') do
      ok, text, data = act.call('present_deck', 'rooms' => %w[Study Living], 'background' => false)
      next [ok, text] unless ok

      z = File.binread(data['pptx'])
      data['slides'] == 7 && data['skipped'].empty? && z.start_with?('PK') && z.include?('ppt/slides/slide7.xml') && data['cover'] ? true : [data['slides'], data['skipped'], text]
    end
    check.call('present_deck leaves the model as it was: its scenes and its style; two rooms of one name get a drawing each') do
      pages = model.pages.map(&:name)
      look = a::Present.snapshot(model)
      den = model.entities.grep(Sketchup::Group).find { |h| h.get_attribute(a::DICT, 'type') == 'house' }.entities.grep(Sketchup::Group)
                  .flat_map { |st| st.entities.grep(Sketchup::Group) }.find { |z| z.get_attribute(a::DICT, 'room_id') == 'G-R3' }
      den.name = 'Study' # the Den is a second Study for this check
      ok, text, data = begin
        act.call('present_deck', 'rooms' => %w[G-R1 G-R3], 'views' => false, 'background' => false)
      ensure
        den.name = 'Den'
      end
      next [ok, text] unless ok

      zf = data['pptx']
      media = []
      text = +''
      b = File.binread(zf)
      at = 0
      while (at = b.index("PK".b, at)) # the deck's parts, one after another
        method = b.byteslice(at + 8, 2).unpack1('v')
        nlen, xlen = b.byteslice(at + 26, 4).unpack('vv')
        name = b.byteslice(at + 30, nlen)
        size = b.byteslice(at + 18, 4).unpack1('V')
        part = b.byteslice(at + 30 + nlen + xlen, size)
        part = Zlib::Inflate.new(-Zlib::MAX_WBITS).inflate(part) if method == 8
        media << part.hash if name.start_with?('ppt/media/')
        text << part.force_encoding('utf-8') if name.start_with?('ppt/slides/slide')
        at += 30 + nlen + xlen + size
      end
      same_look = a::Present.snapshot(model) == look
      titles = text.scan(/STUDY \(GROUND, G-R[13]\)/).uniq.size # (slide titles are in capitals)
      [model.pages.map(&:name) == pages, same_look, media.size, media.uniq.size, titles == 2] == [true, true, 4, 4, true] ? true : [model.pages.map(&:name) == pages, same_look, media.size, media.uniq.size, titles]
    end
    check.call('present_deck: a room that does not exist is refused in words') do
      ok, text, = act.call('present_deck', 'rooms' => %w[Garage], 'background' => false)
      !ok && text.include?('Garage') ? true : [ok, text]
    end
    check.call('feet and inches: the same plan reads 13\' 1 1/2" across, and no millimetre figure') do
      set_units.call(0, 1)
      ok, text, data = act.call('drawings_room_plan', 'room' => 'Study', 'scenes' => false, 'dxf' => false)
      set_units.call(2, 0)
      next [ok, text] unless ok

      t = texts.call(files_in.call(data).find { |f| f.end_with?('.svg') })
      t.any? { |x| x.include?("13'") } && t.none? { |x| x.strip == '4000' } ? true : t.first(12)
    end
    check.call('a room that does not exist is refused, naming the rooms there are') do
      ok, text, = act.call('drawings_room_plan', 'room' => 'Garage')
      !ok && text.include?('Study') ? true : [ok, text]
    end
    # ---- renovation phases: the Study's table is to be removed, a new partition goes into the Living
    check.call('phase_set marks the selected table demolish; phase_list counts it') do
      table = d.rooms.find { |r| r.label == 'Study' }.zone.entities.grep(Sketchup::Group).find { |g| g.name == 'Table' }
      model.selection.clear
      model.selection.add(table)
      ok, text, data = act.call('phase_set', 'phase' => 'demolish')
      ok2, _t, d2 = act.call('phase_list', {})
      bad, said, = act.call('phase_set', 'phase' => 'rebuild')
      ok && data['count'] == 1 && ok2 && d2['counts'] == { 'demolish' => 1 } && !bad && said.include?('existing, demolish, new') ? true : [ok, text, d2, said]
    end
    living = d.rooms.find { |r| r.label == 'Living' }.zone
    nw = prism.call(living.entities, [[5500, 1000], [7500, 1000], [7500, 1100], [5500, 1100]], 10, 2990, 'New partition', { 'type' => 'part', 'category' => 'Wall' }, paint)
    nw.layer = walls_tag
    nw.set_attribute(a::DICT, 'phase', 'new')
    dxf_of = ->(data) { File.read(files_in.call(data).find { |f| f.end_with?('.dxf') }) }
    svg_of_plan = ->(data) { File.read(files_in.call(data).find { |f| f.end_with?('.svg') }, encoding: 'utf-8') }
    check.call('demolition plan of the Study: the table dashed on its own -DEMO layer, the title says so') do
      ok, text, data = act.call('drawings_room_plan', 'room' => 'Study', 'phase' => 'demolition', 'scenes' => false)
      next [ok, text] unless ok

      x = dxf_of.call(data)
      v = svg_of_plan.call(data)
      x.include?('A-FURN-DEMO') && v.include?('stroke-dasharray') && v.include?('Demolition') ? all_of.call(files_ok.call(data, %w[.svg .dxf])) : [x.scan(/A-[A-Z-]+/).uniq, v.include?('stroke-dasharray')]
    end
    check.call('proposed plan of the Study: the table is gone (no furniture layer, not named); the existing plan still has it') do
      ok, text, data = act.call('drawings_room_plan', 'room' => 'Study', 'phase' => 'proposed', 'scenes' => false)
      ok2, text2, data2 = act.call('drawings_room_plan', 'room' => 'Study', 'phase' => 'existing', 'scenes' => false)
      next [ok, text, ok2, text2] unless ok && ok2
      next ['the two phases share a file', data['dir']] if files_in.call(data).sort == files_in.call(data2).sort

      x = dxf_of.call(data)
      e = dxf_of.call(data2)
      !x.include?('A-FURN') && !texts.call(files_in.call(data).find { |f| f.end_with?('.svg') }).any? { |t| t.include?('Table') } && e.include?('A-FURN') && !e.include?('DEMO') ? true : [x.scan(/A-[A-Z-]+/).uniq, e.scan(/A-[A-Z-]+/).uniq]
    end
    check.call('the new partition: drawn heavier on -NEW layers in the proposed plan, left out of the existing and demolition plans') do
      got = %w[proposed existing demolition].map do |ph|
        ok, text, data = act.call('drawings_room_plan', 'room' => 'Living', 'phase' => ph, 'scenes' => false)
        ok ? dxf_of.call(data).include?('-NEW') : text
      end
      got == [true, false, false] ? true : got
    end
    check.call('a phase every drawing action takes; a wrong one is refused in words') do
      ok, text, data = act.call('model_plan', 'scope' => 'model', 'phase' => 'demolition', 'scenes' => false)
      bad, said, = act.call('drawings_room_sheet', 'room' => 'Study', 'phase' => 'future')
      ok && dxf_of.call(data).include?('-DEMO') && !bad && said.include?('existing, demolition, proposed') ? true : [ok, text, said]
    end
    check.call('the DXF colours the -DEMO layers grey (9) and the -NEW layers blue (5)') do
      ok, text, data = act.call('drawings_room_plan', 'room' => 'Study', 'phase' => 'demolition', 'scenes' => false)
      ok2, text2, data2 = act.call('drawings_room_plan', 'room' => 'Living', 'phase' => 'proposed', 'scenes' => false)
      next [ok, text, ok2, text2] unless ok && ok2

      table = ->(x) { x.scan(/^\s*2\r?\n([^\r\n]+)\r?\n\s*70\r?\n\s*\d+\r?\n\s*62\r?\n\s*(\d+)/).to_h }
      pick = ->(x, tag) { table.call(x).select { |k, _| k.include?(tag) && !k.end_with?('-HATCH', '-PATTERN') } }
      demo = pick.call(dxf_of.call(data), '-DEMO')
      fresh = pick.call(dxf_of.call(data2), '-NEW')
      !demo.empty? && !fresh.empty? && demo.values.uniq == ['9'] && fresh.values.uniq == ['5'] ? true : [demo, fresh]
    end
    # a new door: an opening group marked new where G-D2 stands; the existing building has no G-D2 yet
    dg = prism.call(model.entities, [[4000, 4050], [4150, 4050], [4150, 4950], [4000, 4950]], 0, 2100, 'Door G-D2', { 'type' => 'opening' }, paint)
    dg.set_attribute(a::DICT, 'phase', 'new')
    check.call('a door marked new: out of the existing door schedule, in the proposed one') do
      ok, text, data = act.call('schedules_doors_windows', 'all' => true, 'phase' => 'existing')
      ok2, text2, data2 = act.call('schedules_doors_windows', 'all' => true, 'phase' => 'proposed')
      refs = ->(dd) { (dd['openings'] || []).map { |r| r['ref'] }.sort }
      next [ok, text, ok2, text2] unless ok && ok2

      !refs.call(data).include?('G-D2') && refs.call(data2).include?('G-D2') ? true : [refs.call(data), refs.call(data2), data.keys]
    end
    dg.erase!
    # the deck made in the background (the last check): the action answers later, SketchUp runs its timers between the
    # deck's steps, so the result file is written when the deck's answer comes (or after 600 s without one)
    bg_name = 'present_deck in the background: the call returns at once, a second deck is refused, then the deck is written'
    if only.empty? || bg_name =~ /#{only}/i
      answer = nil
      second = nil
      t0 = Time.now
      a::Actions.present_deck({ 'dir' => File.join(work, 'deck_bg'), 'rooms' => %w[Study], 'views' => false }) { |ok, text, data| answer = [ok, text.to_s, data || {}] }
      early = answer.nil?
      a::Actions.present_deck({ 'dir' => File.join(work, 'deck_bg2'), 'rooms' => %w[Study], 'views' => false }) { |ok, text, _d| second = [ok, text.to_s] }
      deferred = true
      wait = nil
      wait = lambda do
        next UI.start_timer(0.5, false) { wait.call } if answer.nil? && Time.now - t0 < 600

        ok, text, data = answer || [false, 'no answer in 600 s', {}]
        pptx = data['pptx']
        r = early && second && !second[0] && second[1].include?('already being made') && ok && pptx && File.file?(pptx) && data['slides'].to_i == 3 ? true : [early, second, ok, text[0, 200], data['slides']]
        lines << (r == true ? "PASS #{bg_name}" : "FAIL #{bg_name}: #{r.inspect[0, 400]}")
        begin
          model.save(File.join(work, 'check_house.skp'))
        ensure
          File.write(out, (lines + ['done']).join("\n")) # the result file is written whatever the save does
        end
      end
      wait.call
    end
    model.save(File.join(work, 'check_house.skp')) unless deferred
  rescue Exception => e # rubocop:disable Lint/RescueException
    lines << "FAIL the check itself: #{e.class}: #{e.message[0, 300]} #{e.backtrace&.first(3)&.join(' | ')}"
    deferred = false
  end
  File.write(out, (lines + ['done']).join("\n")) unless deferred
end
