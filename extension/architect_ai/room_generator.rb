# frozen_string_literal: true

require 'json'

module ArchitectAI
  # Room Generator: a photo of a whole room becomes that room in SketchUp, furnished to the plan the photo shows, all on
  # this computer. The local vision model reads the room (furnimaker/room_design.py): every piece it sees, each as a kind
  # with its place in the room ("left of the main piece", "at the foot of the main piece"...) and its box in the photo,
  # and the finishes (floor, walls, the feature wall, the rug); the photo's pixels give every colour. The room is built at
  # the confirmed size (or inside the selected room): floor and walls in the photo's finishes, the feature wall, and each
  # piece from the engine's own generators - the bench and side tables through FurniMaker's design route, read from their
  # boxes in the photo - placed by its role round the main piece (bed, sofa, dining table or desk). Kinds with no
  # generator come from the model library when it holds one; otherwise they are listed as not built, never stood in for.
  # The owner changes the list (keep, kind, place) and rebuilds without reading the photo again.
  module RoomGenerator
    SCRIPT = File.join(__dir__, 'furnimaker', 'room_design.py').freeze
    SIZE = [4800, 4500, 3000].freeze # a room to start from: 15' 9" x 14' 9", 9' 10" high
    ROLES = ['against the back wall', 'left of the main piece', 'right of the main piece', 'at the foot of the main piece',
             'beside the bench', 'on the floor under the main piece', 'on the ceiling', 'on a table', 'against the left wall',
             'against the right wall', 'in the left corner', 'in the right corner', 'in the middle of the room', 'on the back wall'].freeze
    KINDS = %w[bed bed_single bench side_table bedside table_lamp floor_lamp pendant rug sofa armchair coffee_table dining_table
               dining_chair desk office_chair wardrobe console tv_unit plant vase decor books art mirror].freeze
    FLOORS = { 'herringbone wood' => 'herringbone_parquet', 'plank wood' => 'wood_floor', 'marble' => 'marble_tiles',
               'tile' => 'floor_tiles_06', 'carpet' => 'wool_boucle', 'concrete' => 'concrete_floor_02' }.freeze
    FEATURES = { 'mural panel' => [nil, 0.85], 'upholstered panel' => ['velour_velvet', 0.8], 'wood panelling' => ['walnut_veneer_02', 0.5],
                 'stone' => ['marble_01', 0.3] }.freeze
    ANCHORS = { 'bedroom' => %w[bed bed_single], 'living room' => %w[sofa], 'dining room' => %w[dining_table], 'study' => %w[desk] }.freeze
    WALL = 100.0
    INSET = 150.0 # inside a selected room: its walls' allowance

    def self.ready? = FurniMaker.design_ready? && File.file?(SCRIPT)

    # The reading process for a photo: [command, env, job folder, out path].
    def self.command(photo)
      raise ArgumentError, 'the Room Generator needs the FurniMaker environment (A:/SKETCHUP/FurniMaker)' unless ready?

      photo, = FurniMaker.checked(photo, [1000, 1000, 1000])
      job, out = FurniMaker.new_job('room.json')
      [[FurniMaker.python, SCRIPT, photo, out], FurniMaker::ENV_VARS, job, out]
    end

    def self.start(photo, &on_done) = FurniMaker.start_job(*command(photo), &on_done)

    def self.run(photo) = FurniMaker.run_job(*command(photo))

    # The room to furnish, [x0, y0, z0, w, d, h, shell]: the selected group or component's footprint (inside its walls),
    # else a new room of the given size beside the model, built with its floor and walls.
    def self.target(model, size, use_selection)
      if use_selection
        s = model.selection.to_a.select { |e| e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance) }
        raise ArgumentError, 'select the room to furnish (one group or component), or give its size' unless s.size == 1

        b = s.first.bounds
        w, d = b.width.to_mm - 2 * INSET, b.height.to_mm - 2 * INSET
        raise ArgumentError, 'the selected room is smaller than 2 x 2 m inside' unless w >= 2000 && d >= 2000

        return [b.min.x.to_mm + INSET, b.min.y.to_mm + INSET, b.min.z.to_mm, w, d, [b.depth.to_mm, 2400.0].max, false]
      end
      w, d, h = FurniMaker.size_mm(size, range: 2000..20_000)
      raise ArgumentError, 'a room: 2.4 m high at least' unless h >= 2400

      x0 = model.entities.length.zero? ? 0.0 : model.bounds.max.x.to_mm + 1500
      [x0, 0.0, 0.0, w, d, h, true]
    end

    # The owner's changes to the reading: [{keep, kind, role}] by item, checked.
    def self.edited(data, changes)
      raise ArgumentError, 'changes: one entry per piece' unless changes.is_a?(Array) && changes.size == data['items'].size

      items = data['items'].zip(changes).filter_map do |it, c|
        raise ArgumentError, 'a change: keep, kind and role' unless c.is_a?(Hash)
        next nil if c['keep'] == false
        raise ArgumentError, "#{c['kind']}: not a kind the generator knows" unless KINDS.include?(c['kind'] || it['kind'])
        raise ArgumentError, "#{c['role']}: not a place it knows" unless ROLES.include?(c['role'] || it['role'])

        it.merge('kind' => c['kind'] || it['kind'], 'role' => c['role'] || it['role'])
      end
      data.merge('items' => items)
    end

    def self.feature?(f) = !(f.nil? || f['feature_wall'].nil? || f['feature_wall'].to_s == 'none')

    def self.side(it, cx)
      return -1 if it['role'].to_s.include?('left')
      return 1 if it['role'].to_s.include?('right')

      box = it['box']
      box ? ((box[0] + box[2]) / 2.0 < cx ? -1 : 1) : 1
    end

    # Where everything goes, room-local mm (x across, y deep, the back wall at y = d, the front open toward -y): an array of
    # {kind, item, x, y (centre), back (the back face's y, for pieces set against a wall), z, size, rot}. Pure arithmetic,
    # so it is decided (and tested) before anything is built.
    def self.layout(data, w, d, h)
      items = data['items']
      type = data['room_type']
      anchors = ANCHORS.fetch(type, ANCHORS['bedroom'])
      anchor = items.find { |i| anchors.include?(i['kind']) } || items.find { |i| ANCHORS.values.flatten.include?(i['kind']) }
      fp = feature?(data['finishes']) ? 40.0 : 0.0
      back = d - fp - 10 # the furniture's back line
      out = []
      used = []
      take = ->(it) { used << it.object_id; it }
      cx = w / 2.0
      case anchor && anchor['kind']
      when 'bed', 'bed_single', nil
        mw = anchor && anchor['kind'] == 'bed_single' ? 1050.0 : (w >= 3600 ? 1800.0 : 1500.0)
        ml = 2000.0
        raise ArgumentError, "a bed needs a room #{FurniMaker.size_text([ml + 900]).first} deep at least" if anchor && back - ml < 900
        raise ArgumentError, "a bed needs a room #{FurniMaker.size_text([mw + 600]).first} wide at least" if anchor && w < mw + 600
        out << { 'kind' => anchor ? anchor['kind'] : 'bed', 'item' => anchor, 'x' => cx, 'back' => back, 'size' => [mw, ml] } if anchor
        take.call(anchor) if anchor
        half = mw / 2.0 + 100 # the bed's base is 40 wider, the headboard 160
        foot = back - ml - 140
        bedsides = items.select { |i| %w[bedside side_table].include?(i['kind']) && i['role'] =~ /left|right/ && !used.include?(i.object_id) }.first(2)
        tops = {}
        bedsides.each do |it|
          s = side(it, 0.5)
          s = -s if tops.key?(s)
          bw = 520.0
          x = cx + s * (half + 60 + bw / 2)
          next unless (x - bw / 2).positive? && x + bw / 2 < w

          out << { 'kind' => 'bedside', 'item' => take.call(it), 'x' => x, 'back' => back, 'size' => [bw, 420.0, 520.0] }
          tops[s] = [x, back - 210, 520.0]
        end
        lit = []
        items.select { |i| i['kind'] == 'table_lamp' && !used.include?(i.object_id) }.first(2).each do |it|
          s = side(it, 0.5)
          s = -s if lit.include?(s)
          t = tops[s] or next
          lit << s
          out << { 'kind' => 'table_lamp', 'item' => take.call(it), 'x' => t[0] - 70, 'y' => t[1], 'z' => t[2] }
        end
        free = tops.keys # each bedside top holds one small piece beside its lamp
        items.select { |i| %w[vase books decor].include?(i['kind']) && i['role'] !~ /back wall|foot|bench/ && !used.include?(i.object_id) }.each do |it|
          s = side(it, 0.5)
          s = free.include?(s) ? s : free.first
          break unless s

          free.delete(s)
          t = tops[s]
          out << { 'kind' => it['kind'], 'item' => take.call(it), 'x' => t[0] + 150, 'y' => t[1] + 40, 'z' => t[2], 'on_top' => true,
                   'library' => it['kind'] != 'vase' }
        end
        stood = []
        items.select { |i| i['kind'] == 'floor_lamp' && !used.include?(i.object_id) }.first(2).each do |it|
          s = side(it, 0.5)
          s = -s if stood.include?(s)
          stood << s
          x = cx + s * (half + 60 + 520 + 60 + 160)
          next unless x - 160 > 0 && x + 160 < w

          out << { 'kind' => 'floor_lamp', 'item' => take.call(it), 'x' => x, 'y' => back - 250 }
        end
        if anchor && foot - 80 - 460 >= 300 && (bench = items.find { |i| i['kind'] == 'bench' && !used.include?(i.object_id) })
          bl = [mw + 100, w - 600].min
          out << { 'kind' => 'bench', 'item' => take.call(bench), 'x' => cx, 'back' => foot - 80, 'size' => [bl, 460.0, 560.0] }
          bench_front = foot - 80 - 460
          if (ct = items.find { |i| (i['kind'] == 'side_table' || (i['kind'] == 'decor' && i['role'] =~ /foot|bench/)) && !used.include?(i.object_id) })
            out << { 'kind' => 'c_table', 'item' => take.call(ct), 'x' => cx + bl * 0.22, 'y' => bench_front - 120, 'rot' => 45, 'size' => [450.0, 450.0, 500.0] }
          end
        end
        if data.dig('finishes', 'rug_shape') != 'none' && (rug = items.find { |i| i['kind'] == 'rug' && !used.include?(i.object_id) })
          dia = [[w, d].min * 0.85, 3000.0, [w, d].min - 200].min
          y = foot.clamp(dia / 2 + 50, d - dia / 2 - 50)
          out << { 'kind' => 'rug', 'item' => take.call(rug), 'x' => cx, 'y' => y, 'size' => [dia, dia] }
        end
        pend = items.select { |i| i['kind'] == 'pendant' && !used.include?(i.object_id) }.first(2)
        pend.each_with_index do |it, i|
          off = pend.size == 2 ? (i.zero? ? -1 : 1) * 480.0 : 0.0
          out << { 'kind' => 'pendant', 'item' => take.call(it), 'x' => cx + off, 'y' => foot + 200, 'z' => h - 900, 'size' => [900.0] }
        end
      when 'sofa'
        sw = [[w - 1600, 2400].min, 1500].max
        out << { 'kind' => 'sofa', 'item' => take.call(anchor), 'x' => cx, 'back' => back, 'size' => [sw, 900.0] }
        front = back - 900
        if (ct = items.find { |i| i['kind'] == 'coffee_table' && !used.include?(i.object_id) })
          out << { 'kind' => 'coffee_table', 'item' => take.call(ct), 'x' => cx, 'y' => front - 450 - 300, 'size' => [1200.0, 600.0] }
        end
        items.select { |i| i['kind'] == 'armchair' && !used.include?(i.object_id) }.first(2).each_with_index do |it, i|
          s = side(it, 0.5)
          x = (cx + s * (sw / 2.0 - 200)).clamp(500.0, w - 500)
          out << { 'kind' => 'armchair', 'item' => take.call(it), 'x' => x, 'y' => [front - 1700, 500].max, 'rot' => 180 }
        end
        items.select { |i| %w[side_table bedside].include?(i['kind']) && !used.include?(i.object_id) }.first(2).each do |it|
          s = side(it, 0.5)
          x = cx + s * (sw / 2.0 + 300)
          next unless x - 225 > 0 && x + 225 < w

          out << { 'kind' => 'round_side_table', 'item' => take.call(it), 'x' => x, 'y' => back - 300 }
        end
        if (rug = items.find { |i| i['kind'] == 'rug' && !used.include?(i.object_id) })
          out << { 'kind' => 'rug', 'item' => take.call(rug), 'x' => cx, 'y' => front - 700, 'size' => [[sw + 400, w - 400].min, 2000.0] }
        end
        items.select { |i| i['kind'] == 'pendant' && !used.include?(i.object_id) }.first(1).each do |it|
          out << { 'kind' => 'pendant', 'item' => take.call(it), 'x' => cx, 'y' => front - 750, 'z' => h - 900, 'size' => [600.0] }
        end
      when 'dining_table'
        n = [[items.count { |i| i['kind'] == 'dining_chair' }, 4].max, 8].min
        tl = [n > 6 ? 2200.0 : 1800.0, w - 1400].min
        raise ArgumentError, 'a dining table needs a room 2.6 x 2.6 m at least' if tl < 1200 || d < 2600
        out << { 'kind' => 'dining_table', 'item' => take.call(anchor), 'x' => cx, 'y' => d / 2.0, 'size' => [tl, 900.0] }
        chairs = items.select { |i| i['kind'] == 'dining_chair' }
        n.times do |i|
          s = i.even? ? -1 : 1
          k = i / 2
          out << { 'kind' => 'dining_chair', 'item' => chairs[i] && take.call(chairs[i]), 'x' => cx - tl / 2 + tl * (k + 0.5) / (n / 2.0).ceil,
                   'y' => d / 2.0 + s * 650, 'rot' => s.negative? ? 180 : 0 } # its seat toward the table
        end
        items.select { |i| i['kind'] == 'pendant' && !used.include?(i.object_id) }.first(1).each do |it|
          out << { 'kind' => 'pendant', 'item' => take.call(it), 'x' => cx, 'y' => d / 2.0, 'z' => h - 1000, 'size' => [600.0] }
        end
      else # a study: the desk against the back wall, a chair before it
        out << { 'kind' => anchor['kind'], 'item' => take.call(anchor), 'x' => cx, 'back' => back, 'library' => true }
      end
      # the rest: from the model library at a wall by its role, or not built
      items.reject { |i| used.include?(i.object_id) }.each do |it|
        next if fp.positive? && %w[decor art].include?(it['kind']) && it['role'] == 'on the back wall' # that is the feature wall

        out << { 'kind' => it['kind'], 'item' => it, 'library' => true, 'wall' => it['role'].to_s.include?('left') ? -1 : 1 }
      end
      out
    end

    def self.finish(model, rgb, set: nil, roughness: 0.7, metallic: 0.0, alpha: nil, label: nil)
      FurniMaker.finish(model, 'Room', rgb.map(&:to_i), set: set, roughness: roughness, metallic: metallic, alpha: alpha, label: label)
    end

    # A built group moved so its footprint's centre is at (x, y), or its back face on `back`; z lifts it.
    def self.put(grp, x:, y: nil, back: nil, z: 0.0, rot: 0)
      grp.transform!(Geom::Transformation.rotation(grp.bounds.center, Z_AXIS, rot.degrees)) unless rot.to_i.zero?
      b = grp.bounds
      ty = back ? back.mm - b.max.y : (y || 0).mm - b.center.y
      grp.transform!(Geom::Transformation.translation(Geom::Vector3d.new(x.mm - b.center.x, ty, z.mm - b.min.z)))
      grp
    end

    def self.colour(it, fallback) = (it && it['colour'].is_a?(Array) && it['colour'].size == 3 ? it['colour'] : fallback)

    # The pieces read by the design route (bench, side tables): each from its box in the photo, padded, as FurniMaker
    # would read it; built as a definition before the room's own operation (the design build is an operation of its own).
    def self.designs(model, photo, plan, name, cache)
      plan.each do |p|
        kind = { 'bench' => 'bench', 'c_table' => 'side_table' }[p['kind']] or next
        box = p.dig('item', 'box')
        crop = box && [[box[0] - 0.02, 0].max, [box[1] - 0.02, 0].max, [box[2] + 0.02, 1].min, [box[3] + 0.02, 1].min]
        crop = nil if crop && (crop[2] - crop[0] < 0.05 || crop[3] - crop[1] < 0.05)
        key = [kind, crop, p['size'], p.dig('item', 'kind')].inspect
        next p['defn'] = cache[key] if cache[key]&.valid?

        res = FurniMaker.run_design(photo, kind, crop)
        next p['note'] = "#{kind}: #{res['error']}" unless res['ok']

        res = res.merge('design' => res['design'].merge('styling' => 'decanters')) if kind == 'side_table' && p.dig('item', 'kind') == 'decor'
        p['defn'] = cache[key] = FurniMaker.build_design(model, res.merge('size' => p['size'], 'photo' => photo), p['size'], "#{name} #{p['kind'].tr('_', ' ')}")
      rescue StandardError => e
        p['note'] = "#{p['kind']}: #{e.message}"
      end
    end

    # The room built from a reading (or the owner's edit of it) inside `room` (target). One undo for the room itself.
    # Returns [group, facts].
    def self.build(model, data, room, photo, name, replace: nil)
      raise ArgumentError, data['error'].to_s unless data['ok']

      x0, y0, z0, w, d, h, shell = room
      plan = layout(data, w, d, h)
      designs(model, photo, plan, name, data['designs'] ||= {}) if photo
      lib = Models.catalog(model).group_by { |m| m['kind'] }
      f = data['finishes'] || {}
      model.start_operation('Room Generator: build the room', true)
      open_op = true
      replace.erase! if replace&.valid? # a rebuild takes the earlier room's place
      g = model.active_entities.add_group
      g.name = "Room Generator #{name}"
      e = g.entities
      built, skipped = [], []
      taken = [] # the footprints of the pieces standing on the floor
      runs = { -1 => 300.0, 1 => 300.0 } # along each side wall, from the front
      fl = finish(model, f['floor_colour'] || [150, 120, 90], set: FLOORS[f['floor']] || 'wood_floor', roughness: 0.5)
      wall = finish(model, f['wall_colour'] || [214, 206, 194], roughness: 0.9)
      if shell
        Procedural::Furniture.part(g, 'Floor', Procedural::Furniture.blk(w, d, 20).translate(0, 0, -20), fl, board: "Floor: #{f['floor']}", t: 20)
        [['Back wall', [-WALL, d, 0, w + 2 * WALL, WALL]], ['Left wall', [-WALL, 0, 0, WALL, d]], ['Right wall', [w, 0, 0, WALL, d]]].each do |nm, (wx, wy, _, ww, wd)|
          Procedural::Furniture.part(g, nm, Procedural::Furniture.blk(ww, wd, h).translate(wx, wy, -20), wall, board: "Wall: #{f['walls']}", t: WALL)
        end
        built << 'floor' << 'walls'
      end
      if feature?(f)
        set, rough = FEATURES.fetch(f['feature_wall'], [nil, 0.8])
        anchor = plan.find { |p| %w[bed bed_single sofa].include?(p['kind']) }
        fw = [[(anchor ? anchor['size'][0] : 2000) + 1600, w - 200].min, 1200].max
        panel = Procedural::Furniture.part(g, "Feature wall (#{f['feature_wall']})", Procedural::Furniture.blk(fw, 40, [h - 300, 2900].min),
                                           finish(model, f['feature_colour'] || [120, 90, 80], set: set, roughness: rough), board: 'Feature wall panel', t: 40)
        put(panel, x: anchor ? anchor['x'] : w / 2.0, back: d)
        built << 'feature wall'
      end
      plan.each do |p|
        it = p['item']
        c = colour(it, [150, 140, 130])
        pe = g.entities
        grp = if p['library'] # a kind with no generator here, or one more than the plan holds: the model library's, if any
                m = (lib[p['kind']] || []).first
                next skipped << "#{p['kind'].tr('_', ' ')} (#{it && it['role']}): no generator for it here and none in the model library; add one (step 6) or make it with FurniMaker" unless m

                scale = 1.0
                if p['on_top'] # a small piece on a bedside top: no wider than the space beside the lamp
                  centre, rot = [p['x'], p['y']], m['rot']
                  scale = [1.0, 220.0 / [m['w'], m['d']].max].min
                else # against a side wall, facing into the room
                  s = p['wall']
                  turned = (m['rot'].to_i % 180).positive?
                  mw, md = turned ? [m['d'], m['w']] : [m['w'], m['d']]
                  centre = [s.negative? ? md / 2.0 + 20 : w - md / 2.0 - 20, runs[s] + mw / 2.0]
                  runs[s] += mw + 150
                  rot = m['rot'].to_i + (s.negative? ? 90 : -90)
                end
                inst = Models.place(model, pe, 'path' => m['path'], 'scale' => [scale], 'centre' => centre, 'base' => p['z'].to_f, 'rot' => rot)
                next skipped << "#{p['kind']}: the library model could not be placed" unless inst

                b = inst.bounds
                fits = b.min.x.to_mm >= -1 && b.min.y.to_mm >= -1 && b.max.x.to_mm <= w + 1 && b.max.y.to_mm <= d + 1
                clear = p['on_top'] || taken.none? { |t| b.intersect(t).valid? && b.intersect(t).width.to_mm > 1 && b.intersect(t).height.to_mm > 1 }
                unless fits && clear
                  pe.erase_entities(inst)
                  next skipped << "#{p['kind']}: no room for it by the #{p['wall'].to_i.negative? ? 'left' : 'right'} wall"
                end
                inst
              else
              case p['kind']
              when 'bed', 'bed_single'
                mats = { fabric: finish(model, c, roughness: 0.95), wood: finish(model, [40, 36, 34], roughness: 0.4),
                         linen: finish(model, [236, 232, 224], set: 'rough_linen', roughness: 0.9), throw: finish(model, [205, 200, 192], set: 'wool_boucle', roughness: 0.95) }
                put(Procedural::Sanitary.bed(pe, w: p['size'][0], l: p['size'][1], materials: mats).first, x: p['x'], back: p['back'])
              when 'bedside'
                put(Procedural::Furniture.occasional_table(pe, 0, 0, w: p['size'][0], d: p['size'][1], h: p['size'][2], style: 'block', glass: false, framed: false,
                                                           materials: { top: finish(model, c, roughness: 0.6) }).first, x: p['x'], back: p['back'])
              when 'table_lamp'
                Procedural::Furniture.table_lamp(pe, p['x'], p['y'], p['z'], materials: { brass: finish(model, [181, 148, 82], metallic: 1.0, roughness: 0.3, label: 'brass'),
                                                                                          shade: finish(model, c, roughness: 0.9) })
              when 'vase'
                vase = Procedural::Shapes.revolve([[0, 0], [45, 0], [60, 60], [40, 160], [22, 220], [26, 240], [0, 240]], segments: 32).translate(p['x'], p['y'], p['z'])
                vase.to_group(pe, material: finish(model, c, roughness: 0.3), name: 'Vase')
              when 'floor_lamp'
                fg = pe.add_group.tap { |x| x.name = 'Floor lamp' }
                Procedural::Shapes.revolve([[0, 0], [160, 0], [160, 20], [12, 30], [12, 1500], [0, 1500]], segments: 32).to_group(fg.entities, material: finish(model, [181, 148, 82], metallic: 1.0, roughness: 0.3, label: 'brass'), name: 'Stand')
                Procedural::Shapes.revolve([[0, 1300], [130, 1300], [150, 1650], [0, 1650]], segments: 32).to_group(fg.entities, material: finish(model, c, roughness: 0.05, alpha: 0.35, label: 'glass'), name: 'Glass shade')
                put(fg, x: p['x'], y: p['y'])
              when 'bench', 'c_table'
                next skipped << (p['note'] || "#{p['kind']}: not read") unless p['defn']

                inst = pe.add_instance(p['defn'], IDENTITY)
                p['kind'] == 'bench' ? put(inst, x: p['x'], back: p['back']) : put(inst, x: p['x'], y: p['y'], rot: p['rot'].to_i)
              when 'rug'
                rug = if f['rug_shape'] == 'rectangular'
                        Procedural::Furniture.blk(p['size'][0], p['size'][1] * 0.75, 12)
                      else
                        Procedural::Shapes.extrude(Procedural::Shapes.circle(p['size'][0] / 2.0, 96), 12)
                      end
                put(Procedural::Furniture.part(g, 'Rug', rug, finish(model, f['rug_colour'] || c, set: 'poly_wool_herringbone', roughness: 1.0), board: 'Rug, wool', t: 12), x: p['x'], y: p['y'])
              when 'pendant'
                Procedural::Biophilic.pendant(pe, p['x'], p['y'], h, p['z'], d: p['size'][0], material: finish(model, c, roughness: 0.5))
              when 'sofa'
                seats = [(p['size'][0] - 300) / 600.0, 2].max.floor
                put(Procedural::Furniture.sofa(pe, 0, 0, seats: seats, materials: { fabric: finish(model, c, set: 'velour_velvet', roughness: 0.75) }).first, x: p['x'], back: p['back'])
              when 'coffee_table'
                put(Procedural::Furniture.coffee_table(pe, 0, 0, materials: { stone: finish(model, [222, 218, 210], set: 'marble_01', roughness: 0.2), frame: finish(model, c, roughness: 0.5) }).first, x: p['x'], y: p['y'])
              when 'armchair'
                put(Procedural::Furniture.armchair(pe, 0, 0, materials: { fabric: finish(model, c, set: 'velour_velvet', roughness: 0.75), frame: finish(model, [70, 50, 35], roughness: 0.5) }).first, x: p['x'], y: p['y'], rot: p['rot'].to_i)
              when 'round_side_table'
                put(Procedural::Furniture.side_table(pe, 0, 0, materials: { stone: finish(model, [222, 218, 210], set: 'marble_01', roughness: 0.2), frame: finish(model, c, roughness: 0.5) }), x: p['x'], y: p['y'])
              when 'dining_table'
                put(Procedural::Furniture.dining_table(pe, 0, 0, l: p['size'][0], w: p['size'][1], materials: { top: finish(model, c, set: 'oak_veneer_01', roughness: 0.5) }).first, x: p['x'], y: p['y'])
              when 'dining_chair'
                put(Procedural::Furniture.dining_chair(pe, 0, 0, materials: { frame: finish(model, [70, 50, 35], roughness: 0.5), fabric: finish(model, c, set: 'rough_linen', roughness: 0.9) }).first, x: p['x'], y: p['y'], rot: p['rot'].to_i)
              else
                skipped << "#{p['kind']}: no place for it in this layout"
                nil
              end
              end
        next unless grp

        built << p['kind']
        taken << grp.bounds if %w[bed bed_single bedside bench floor_lamp sofa armchair coffee_table dining_table dining_chair round_side_table].include?(p['kind']) || (p['library'] && !p['on_top'])
      end
      g.transform!(Geom::Transformation.translation(Geom::Vector3d.new(x0.mm, y0.mm, z0.mm)))
      g.set_attribute('architect_ai', 'room_generator', JSON.generate('room' => [w, d, h], 'type' => data['room_type'], 'built' => built))
      model.commit_operation
      [g, { 'built' => built, 'skipped' => skipped, 'room_mm' => [w, d, h].map(&:round), 'type' => data['room_type'], 'plan' => plan.map { |p| p.slice('kind', 'x', 'y', 'back') } }]
    rescue StandardError
      model.abort_operation if open_op
      raise
    end

    # ---- the Room Generator window ----
    @dialog = nil

    def self.show
      @dialog ||= create
      @dialog.visible? ? @dialog.bring_to_front : @dialog.show
    end

    def self.create
      d = UI::HtmlDialog.new(dialog_title: 'Room Generator - ARCHITECT AI', preferences_key: 'ArchitectAI_RoomGenerator', width: 600, height: 760,
                             min_width: 480, min_height: 560, resizable: true, style: UI::HtmlDialog::STYLE_DIALOG)
      d.set_file(File.join(__dir__, 'ui', 'room_generator.html'))
      d.add_action_callback('rg') { |_ctx, json| handle(JSON.parse(json)) }
      d
    end

    def self.reply(id, ok, text, data = {})
      @dialog&.execute_script("RG.reply(#{JSON.generate(id: id, ok: ok, text: text.to_s, data: data)})")
    end

    def self.handle(msg)
      id, a = msg['id'], msg['args'] || {}
      case msg['action']
      when 'state'
        reply(id, ready?, ready? ? 'Ready: the local vision model reads the room' : 'Needs the FurniMaker environment on A:',
              { 'size' => FurniMaker.size_text(SIZE), 'kinds' => KINDS, 'roles' => ROLES })
      when 'photo'
        path = UI.openpanel('Room photo', Models::DOWNLOADS.find { |dd| Dir.exist?(dd) }.to_s, 'Images|*.jpg;*.jpeg;*.png;*.webp;*.bmp||')
        url = path && "file:///#{URI::DEFAULT_PARSER.escape(path.tr('\\', '/'), %r{[^A-Za-z0-9\-._~/:]})}"
        path && path =~ FurniMaker::PHOTO ? reply(id, true, File.basename(path), { 'path' => path, 'url' => url }) : reply(id, false, 'No photo chosen')
      when 'generate'
        return reply(id, false, 'Already reading a room: wait for it to finish') if @busy

        model = Sketchup.active_model
        room = target(model, a['size'], a['selection'] == true)
        photo, = FurniMaker.checked(a['photo'], [1000, 1000, 1000])
        @busy = true
        start(photo) do |res, job|
          @busy = false
          next reply(id, false, "Reading the room: #{res['error']} (log: #{job})", { 'done' => true }) unless res['ok']
          next reply(id, false, 'The model changed while it was working: generate it again in this one', { 'done' => true }) unless Sketchup.active_model.equal?(model)

          @reading = res.merge('photo' => photo, 'room' => room)
          make(id, model, @reading)
        end
        reply(id, true, 'Reading the room with the local vision model: its pieces, their places and its finishes (about 20 s)…', { 'done' => false })
      when 'rebuild'
        return reply(id, false, 'Generate a room first') unless @reading

        make(id, Sketchup.active_model, edited(@reading, a['items']), replace: @group)
      else reply(id, false, "Unknown action #{msg['action']}")
      end
    rescue StandardError => e
      reply(id, false, "#{e.class}: #{e.message}")
    end

    def self.make(id, model, data, replace: nil)
      g, facts = build(model, data, data['room'], data['photo'], File.basename(data['photo'], '.*'), replace: replace)
      @group, @reading = g, data # kept only once it builds: a failed rebuild leaves the last good room and its list
      model.active_view.zoom(g)
      reply(id, true, "Built the #{data['room_type']} (#{FurniMaker.size_text(facts['room_mm']).join(' x ')}): #{facts['built'].map { |k| k.tr('_', ' ') }.join(', ')}." +
                      (facts['skipped'].empty? ? '' : " Not built: #{facts['skipped'].join('; ')}."),
            { 'done' => true, 'items' => data['items'].map { |i| i.slice('kind', 'role') }, 'finishes' => data['finishes'], 'notes' => data['notes'] })
    rescue StandardError => e
      reply(id, false, "Building the room failed: #{e.class}: #{e.message}", { 'done' => true })
    end
  end
end
