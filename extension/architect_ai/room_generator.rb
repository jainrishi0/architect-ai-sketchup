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
               dining_chair desk office_chair wardrobe console tv_unit plant vase decor books art mirror shoe_cabinet mandir].freeze
    # Wall pieces with no generator of their own, built as joinery by the casework engine when the model library has
    # none: [w, d, h, bays, each bay]; the desk as a table.
    CASE = { 'wardrobe' => [1800, 600, 2100, 3, { doors: 1, shelves: 4 }], 'tv_unit' => [1800, 420, 450, 3, { drawers: [280] }],
             'console' => [1200, 400, 800, 2, { doors: 1, shelves: 1 }], 'books' => [900, 350, 2000, 2, { doors: 0, shelves: 5 }],
             'shoe_cabinet' => [900, 350, 1000, 2, { doors: 1, shelves: 4 }], 'mandir' => [900, 450, 1800, 1, { doors: 0, shelves: 2 }],
             'desk' => [1400, 650, 750] }.freeze
    FLOORS = { 'herringbone wood' => 'herringbone_parquet', 'plank wood' => 'wood_floor', 'marble' => 'marble_tiles',
               'tile' => 'floor_tiles_06', 'carpet' => 'wool_boucle', 'concrete' => 'concrete_floor_02' }.freeze
    FEATURES = { 'mural panel' => [nil, 0.85], 'upholstered panel' => ['velour_velvet', 0.8], 'wood panelling' => ['walnut_veneer_02', 0.5],
                 'stone' => ['marble_01', 0.3] }.freeze
    ANCHORS = { 'bedroom' => %w[bed bed_single], 'living room' => %w[sofa], 'dining room' => %w[dining_table], 'study' => %w[desk],
                'kitchen' => [], 'bathroom' => [], 'utility' => [], # fittings, not a main piece
                'balcony' => [], 'foyer' => [], 'pooja room' => [], 'dressing room' => [], 'home theatre' => %w[sofa] }.freeze
    # A project room's type (and name) -> the generator's room type
    TYPES = { /utility|laundry|wash area/ => 'utility', /kitchen|pantry/ => 'kitchen', /bath|toilet|\bwc\b|wash|powder|shower/ => 'bathroom',
              /dressing|walk-in|wardrobe/ => 'dressing room', /pooja|puja|prayer|mandir/ => 'pooja room', /theat|media/ => 'home theatre',
              /bed|master|guest|kid/ => 'bedroom', /living|lounge|drawing|family/ => 'living room', /dining/ => 'dining room',
              /study|office|library/ => 'study', /balcon|terrace|deck|sit-out|verandah/ => 'balcony', /foyer|entrance|lobby|passage|corridor/ => 'foyer' }.freeze
    WALLS = %w[auto north east south west].freeze
    # what a generated room takes the place of in the house: its loose pieces (set aside on a hidden tag, never deleted)
    REPLACES = { 'kitchen' => ['AI Joinery'], 'bathroom' => ['AI Sanitary'] }.freeze
    REPLACED = 'AI Replaced by Room Generator'
    WALL = 100.0
    INSET = 150.0 # inside a selected room: its walls' allowance

    def self.ready? = FurniMaker.design_ready? && File.file?(SCRIPT)

    # The reading process for a photo: [command, env, job folder, out path].
    def self.command(photo, type = nil)
      raise ArgumentError, 'the Room Generator needs the FurniMaker environment (A:/SKETCHUP/FurniMaker)' unless ready?

      photo, = FurniMaker.checked(photo, [1000, 1000, 1000])
      job, out = FurniMaker.new_job('room.json')
      [[FurniMaker.python, SCRIPT, photo, out] + (type ? ['--type', type] : []), FurniMaker::ENV_VARS, job, out]
    end

    # A specification saved beside the photo (<photo name>.spec.json: a reading with its finishes and pieces checked by a
    # person or a stronger reader) is used as it stands, with no new reading: the same photo gives the same room, at once.
    # A malformed one is ignored (the photo is read again) and why is kept in @spec_skipped for the owner's notes.
    def self.spec_for(photo)
      @spec_skipped = nil
      path = File.join(File.dirname(photo), "#{File.basename(photo, '.*')}.spec.json")
      return nil unless File.file?(path)

      spec = JSON.parse(File.read(path, encoding: 'utf-8'))
      ok = spec.is_a?(Hash) && spec['items'].is_a?(Array) && spec['finishes'].is_a?(Hash)
      @spec_skipped = "#{File.basename(path)} was not used: it needs \"items\" (a list) and \"finishes\"" unless ok
      ok ? spec.merge('ok' => true, 'notes' => ["built from the saved specification #{File.basename(path)}"] + Array(spec['notes'])) : nil
    rescue StandardError => e
      @spec_skipped = "#{File.basename(path)} was not used: #{e.class == JSON::ParserError ? 'it is not valid JSON' : e.message}"
      nil
    end

    def self.start(photo, type = nil, &on_done)
      if (spec = spec_for(photo))
        UI.start_timer(0, false) do # a saved specification: no job, so a failure while building is handed back here
          on_done.call(type ? spec.merge('room_type' => type) : spec, File.dirname(photo))
        rescue StandardError => e
          on_done.call({ 'ok' => false, 'error' => "#{e.class}: #{e.message}" }, File.dirname(photo))
        end
        return
      end
      FurniMaker.start_job(*command(photo, type), &on_done)
    end

    def self.run(photo, type = nil) = FurniMaker.run_job(*command(photo, type))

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

    # How far across from the main piece a reading stands, scaled from the photo: its box's centre against the main
    # piece's box, in the main piece's real width (aw). nil without both boxes.
    def self.across(it, anchor, aw)
      b, a = it && it['box'], anchor && anchor['box']
      return nil unless b && a && a[2] - a[0] > 0.05

      ((b[0] + b[2]) / 2.0 - (a[0] + a[2]) / 2.0) / (a[2] - a[0]) * aw
    end

    def self.within?(inner, outer) = inner && outer && (inner[0] + inner[2]) / 2 > outer[0] && (inner[0] + inner[2]) / 2 < outer[2] && (inner[1] + inner[3]) / 2 > outer[1] && (inner[1] + inner[3]) / 2 < outer[3]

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
      return kitchen_plan(data, w, d) if data['room_type'] == 'kitchen'
      return bathroom_plan(data, w, d) if %w[bathroom utility].include?(data['room_type'])

      items = data['items']
      type = data['room_type']
      anchors = ANCHORS.fetch(type, ANCHORS['bedroom'])
      anchor = items.find { |i| anchors.include?(i['kind']) } || items.find { |i| ANCHORS.values.flatten.include?(i['kind']) }
      fp = feature?(data['finishes']) ? (data['finishes']['back_wall'].to_s.include?('curved') ? 370.0 : 40.0) : 0.0 # a dished screen's wings stand 360 proud
      back = d - fp - 10 # the furniture's back line
      deep = [arch_depth(data['finishes']) - fp + 10, 0.0].max # what the side walls or columns stand proud of the furniture's back line
      out = []
      used = []
      take = ->(it) { used << it.object_id; it }
      cx = w / 2.0
      case anchor && anchor['kind']
      when 'bed', 'bed_single', nil
        mw = anchor && anchor['kind'] == 'bed_single' ? 1050.0 : (w >= 3600 ? 1800.0 : 1500.0)
        mw = anchor['size'][0].to_f.clamp(900.0, [2200.0, w - 600].min) if anchor && anchor['size'].is_a?(Array) && anchor['size'][0].to_f >= 900 # the mattress the photo measures
        ml = 2000.0
        raise ArgumentError, "a bed needs a room #{FurniMaker.size_text([ml + 900]).first} deep at least" if anchor && back - ml < 900
        raise ArgumentError, "a bed needs a room #{FurniMaker.size_text([mw + 600]).first} wide at least" if anchor && w < mw + 600
        platform = data['finishes']['bed'] == 'no headboard, low platform'
        platform = false if platform && w < mw + 584 + 2 * side_lining(data['finishes']) + 200 # a room too narrow for the platform (584 wider than its mattress) gets the plain bed
        out << { 'kind' => anchor ? anchor['kind'] : 'bed', 'item' => anchor, 'x' => cx, 'back' => back, 'size' => [mw, ml], 'platform' => platform } if anchor
        take.call(anchor) if anchor
        half = mw / 2.0 + (platform ? 312 : 100) # the bed's base is 40 wider, the headboard 160; a platform 584
        foot = back - ml - (platform ? 100 : 140)
        bedsides = items.select { |i| %w[bedside side_table].include?(i['kind']) && i['role'] =~ /left|right/ && !used.include?(i.object_id) }.first(2)
        tops = {}
        bedsides.each do |it|
          s = side(it, 0.5)
          s = -s if tops.key?(s)
          bw, gap = 520.0, 60.0
          if platform # as measured from the photo: plinth (380), trough (660), plinth (100) out to the side wall, as far as the room's width allows
            free = [cx, w - cx].min - half - 40 - side_lining(data['finishes'])
            bw = [[660.0, free * 0.6].min, 520.0].max
            gap = (free - bw - 100).clamp(20.0, 500.0)
          end
          x = cx + s * (half + gap + bw / 2)
          next unless (x - bw / 2).positive? && x + bw / 2 < w

          if platform # as in the photo: a polished bronze trough flush with the bed's boucle plinth, the plinth carried out past it
            bx0, bx1 = x - bw / 2, x + bw / 2
            edge_in = 20.0 + side_lining(data['finishes'])
            [s.negative? ? [bx1, cx - half + 20] : [cx + half - 20, bx0], s.negative? ? [edge_in, bx0] : [bx1, w - edge_in]].each do |a, b| # out to the side wall, as the photo
              out << { 'kind' => 'plinth', 'rect' => [[a, b].min, back - deep - 700, [a, b].max, back - deep], 'item' => anchor } if (b - a).abs > 5
            end
            out << { 'kind' => 'bedside', 'item' => take.call(it), 'x' => x, 'back' => back - deep, 'size' => [bw, 700.0, 250.0], 'bronze' => true } # flush with the plinth, front and top
            tops[s] = [x, back - deep - 350, 250.0]
          else
            out << { 'kind' => 'bedside', 'item' => take.call(it), 'x' => x, 'back' => back - deep, 'size' => [bw, 420.0, 520.0] }
            tops[s] = [x, back - deep - 210, 520.0]
          end
        end
        lit = []
        items.select { |i| i['kind'] == 'table_lamp' && !used.include?(i.object_id) }.first(2).each do |it|
          s = side(it, 0.5)
          s = -s if lit.include?(s)
          t = tops[s] or next
          lit << s
          out << { 'kind' => 'table_lamp', 'item' => take.call(it), 'x' => t[0] - 70, 'y' => t[1], 'z' => t[2] }
        end
        stood = []
        items.select { |i| i['kind'] == 'floor_lamp' && !used.include?(i.object_id) }.first(2).each do |it|
          s = side(it, 0.5)
          s = -s if stood.include?(s)
          stood << s
          if data['finishes']['floor_lamp'].to_s.include?('glass') && tops[s] && !lit.include?(s) # as in the photo: on the bedside
            lit << s
            next out << { 'kind' => 'floor_lamp', 'item' => take.call(it), 'x' => tops[s][0] - s * 110, 'y' => tops[s][1], 'z' => tops[s][2] } # a little toward the bed
          end
          x = cx + s * (half + 60 + 520 + 60 + 160)
          next unless x - 160 > 0 && x + 160 < w

          out << { 'kind' => 'floor_lamp', 'item' => take.call(it), 'x' => x, 'y' => back - deep - 250 }
        end
        if data['finishes']['linear_light'] == 'yes' && (s = [1, -1].find { |q| tops[q] && !lit.include?(q) }) # a bar light on wires over a free bedside
          out << { 'kind' => 'linear_light', 'x' => tops[s][0] - s * 270, 'y' => tops[s][1], 'z' => 760.0 } # low over the bedside, toward the bed, as the photo measures
        end
        if anchor && foot - 80 - 460 >= 300 && (bench = items.find { |i| i['kind'] == 'bench' && !used.include?(i.object_id) })
          bl = [mw + 100, w - 600].min
          out << { 'kind' => 'bench', 'item' => take.call(bench), 'x' => cx, 'back' => foot - 80, 'size' => [bl, 460.0, 560.0] }
          bench_front = foot - 80 - 460
          # decanters or glasses standing over the bench stand on its C table: they place it, and it carries them
          dec = items.find { |i| %w[decor vase books].include?(i['kind']) && !used.include?(i.object_id) && within?(i['box'], bench['box']) }
          if (ct = items.find { |i| (i['kind'] == 'side_table' || (i['kind'] == 'decor' && i['role'] =~ /foot|bench/)) && !used.include?(i.object_id) } || dec)
            dx = across(dec || ct, anchor, mw + 40) || bl * 0.22
            ctx = (cx + dx).clamp(cx - bl / 2 + 250, cx + bl / 2 - 250)
            out << { 'kind' => 'c_table', 'item' => take.call(ct), 'x' => ctx, 'y' => bench_front + 60, 'rot' => 45, 'size' => [450.0, 450.0, 440.0], # (its top over the seat, its upright in front)
                    
                     'styling' => dec ? 'decanters' : nil }
            take.call(dec) if dec
          end
        end
        free = tops.keys # each bedside top holds one small piece beside its lamp
        items.select { |i| %w[vase books decor].include?(i['kind']) && i['role'] !~ /back wall|foot|bench/ && !used.include?(i.object_id) }.each do |it|
          s = side(it, 0.5)
          s = free.include?(s) ? s : free.first
          break unless s

          free.delete(s)
          t = tops[s]
          out << { 'kind' => it['kind'], 'item' => take.call(it), 'x' => t[0] + 150 - s * 140, 'y' => t[1] - 110, 'z' => t[2], 'on_top' => true,
                   'library' => it['kind'] != 'vase' }
        end
        if data.dig('finishes', 'rug_shape') != 'none' && (rug = items.find { |i| i['kind'] == 'rug' && !used.include?(i.object_id) })
          dia = [[w, d].min * 0.85, 3000.0, [w, d].min - 200].min
          dia = [data['finishes']['rug_size'].to_f, [w, d].min - 200].min if data['finishes']['rug_size'].to_f >= 1000 # the size the owner or the reading gives
          y = foot.clamp(dia / 2 + 50, d - dia / 2 - 50)
          out << { 'kind' => 'rug', 'item' => take.call(rug), 'x' => cx, 'y' => y, 'size' => [dia, dia] }
        end
        pend = items.select { |i| i['kind'] == 'pendant' && !used.include?(i.object_id) }.first(2)
        ps = data['photo_size'] || [1, 1]
        spots = pend.map { |it| [it, across(it, anchor, mw + 40)] }
        if pend.size == 1 && (b = pend[0]['box']) && (b[2] - b[0]) * ps[0] > 1.7 * (b[3] - b[1]) * ps[1]
          q = across({ 'box' => [b[0], b[1], b[0] + (b[2] - b[0]) / 2, b[3]] }, anchor, mw + 40) # a box twice as wide as tall holds a pair
          spots = [[pend[0], q], [pend[0], 2 * (spots[0][1] || 0) - (q || 0)]] if q
        end
        dia = spots.size == 2 ? 700.0 : 850.0
        if spots.size == 2 && spots.all? { |_, dx| dx } && (spots[0][1] - spots[1][1]).abs < dia + 60 # never touching
          mid = (spots[0][1] + spots[1][1]) / 2.0
          spots = [[spots[0][0], mid - (dia + 60) / 2.0], [spots[1][0], mid + (dia + 60) / 2.0]].sort_by { |_, dx| dx }
        end
        if data['finishes']['pendants'].to_s.include?('tilted') && spots.any? # as the photo: two domes close under the ceiling, leaning apart, touching
          dia = (data['finishes']['pendant_size'] || 680).to_f.clamp(300.0, 1200.0) # measured from the owner's photo: 680 across, 28 degrees, over the bed's foot
          it = take.call(spots[0][0])
          spots.drop(1).each { |o, _| take.call(o) }
          [[-1, 28.0], [1, -28.0]].each { |sd, tl| out << { 'kind' => 'pendant', 'item' => it, 'x' => cx + sd * (dia / 2 + 6), 'y' => foot - 280, 'z' => h - 500, 'size' => [dia], 'tilt' => tl } }
          spots = []
        end
        spots.each_with_index do |(it, dx), i|
          dx ||= spots.size == 2 ? (i.zero? ? -1 : 1) * (dia + 60) / 2.0 : 0.0
          out << { 'kind' => 'pendant', 'item' => take.call(it), 'x' => (cx + dx).clamp(dia / 2 + 100, w - dia / 2 - 100), 'y' => foot + 200, 'z' => h - 900, 'size' => [dia] }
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
      when 'desk'
        if Curved.have?('desk_executive') && d >= 4400 && w >= 3800
          # an executive office, as the owner's reference: the desk across the room facing the way in, its chair behind
          # it, two visitor chairs before it turned in toward it, a low table before them, a rug under the group
          dl = [[w - 1400, 2400.0].min, 2000.0].max
          yf = (d * 0.50).clamp(2000.0, back - 2350) # the desk's visitor edge
          at = lambda do |pc| # a piece the reading measured in the photo stands where it was measured: 'at' [x, y] mm in the room, 'rot', 'size' on its item
            it = pc['item']
            pc['x'], pc['y'] = it['at'].map(&:to_f) if it['at'].is_a?(Array) && it['at'].size == 2
            pc['rot'] = it['rot'] if it['rot']
            pc['size'] = it['size'] if it['size'].is_a?(Array)
            out << pc
          end
          at.call({ 'kind' => 'desk', 'item' => take.call(anchor), 'x' => cx, 'y' => yf + 470, 'size' => [dl, 940.0] })
          if (oc = items.find { |i| i['kind'] == 'office_chair' && !used.include?(i.object_id) })
            at.call({ 'kind' => 'office_chair', 'item' => take.call(oc), 'x' => cx - dl * 0.06, 'y' => yf + 1450 })
          end
          items.select { |i| i['kind'] == 'armchair' && !used.include?(i.object_id) }.each_with_index do |it, i|
            next if i > 1 && !it['at'] # a third chair only where the photo places it

            s = i.zero? ? -1 : 1
            at.call({ 'kind' => 'armchair', 'item' => take.call(it), 'x' => cx + s * [dl * 0.44, w / 2.0 - 550].min, 'y' => yf - 650, 'rot' => 180 + s * 28 })
          end
          if (ct = items.find { |i| i['kind'] == 'coffee_table' && !used.include?(i.object_id) })
            at.call({ 'kind' => 'coffee_table', 'item' => take.call(ct), 'x' => cx, 'y' => yf - 1500, 'size' => [800.0, 800.0] })
          end
          if (rug = items.find { |i| i['kind'] == 'rug' && !used.include?(i.object_id) })
            at.call({ 'kind' => 'rug', 'item' => take.call(rug), 'x' => cx, 'y' => yf - 500, 'size' => [[w - 600, 3800.0].min, [d - 800, 3200.0].min] })
          end
        else # a small study: the desk against the back wall
          out << { 'kind' => anchor['kind'], 'item' => take.call(anchor), 'x' => cx, 'back' => back, 'library' => true }
        end
      else # a study: the desk against the back wall, a chair before it
        out << { 'kind' => anchor['kind'], 'item' => take.call(anchor), 'x' => cx, 'back' => back, 'library' => true }
      end
      # the rest: from the model library at a wall by its role, or not built
      items.reject { |i| used.include?(i.object_id) }.each do |it|
        next if fp.positive? && %w[decor art].include?(it['kind']) && it['role'] == 'on the back wall' # that is the feature wall

        out << { 'kind' => it['kind'], 'item' => it, 'library' => true, 'wall' => it['role'].to_s.include?('left') ? -1 : 1 }
      end
      out.each do |q| # a piece the reading moves a little from where the plan puts it: its `shift` [across, toward the back wall] in mm
        sh = q.dig('item', 'shift')
        next unless sh.is_a?(Array) && sh.size == 2 && %w[c_table bench vase floor_lamp linear_light pendant].include?(q['kind'])

        q['x'] += sh[0].to_f if q['x']
        q['y'] ? q['y'] += sh[1].to_f : (q['back'] += sh[1].to_f if q['back'])
      end
      design_check(out, data, w, d, h)
    end

    # The design check: the plan measured against the room before anything is built, each failure answered with what is
    # done instead, all noted for the owner (data['check']). A 600 walkway each side of the bed (else a 1500 bed, the
    # pieces beside it moved in); 750 clear between the bench (or the C table) and the front wall, where the door is
    # (else it is left out); pendants 2100 clear of the floor unless over the bed (else raised); nothing outside the room.
    def self.design_check(out, data, w, d, h)
      notes = (data['check'] = [])
      bed = out.find { |p| %w[bed bed_single].include?(p['kind']) && p['size'] }
      if bed
        extra = bed['platform'] ? 150.0 : 80.0
        walk = ->(b) { [b['x'] - b['size'][0] / 2.0 - extra, w - b['x'] - b['size'][0] / 2.0 - extra].min }
        if walk.call(bed) < 600 && bed['size'][0] > 1500
          was = walk.call(bed).round
          bed['size'] = [1500.0, bed['size'][1]]
          out.each do |p| # the pieces beside the bed come 150 closer to it
            next if p.equal?(bed) || !(p['x'] || p['rect'])

            sd = (p['x'] || (p['rect'][0] + p['rect'][2]) / 2.0) < bed['x'] ? 1 : -1
            next unless %w[bedside table_lamp floor_lamp vase plinth].include?(p['kind']) || p['on_top']

            p['x'] += sd * 150 if p['x']
            p['rect'] = [p['rect'][0] + sd * 150, p['rect'][1], p['rect'][2] + sd * 150, p['rect'][3]] if p['rect']
          end
          notes << "the walkway beside a 1800 bed would be #{was} mm (600 wanted): built a 1500 bed, the bedsides moved in"
        end
        notes << "the walkway beside the bed is #{walk.call(bed).round} mm (600 wanted): no smaller bed to change to" if walk.call(bed) < 600
      end
      out.select { |p| %w[bench c_table].include?(p['kind']) }.each do |p|
        front = p['back'] ? p['back'] - p['size'][1] : p['y'].to_f - 300
        next if front >= 750

        out.delete(p)
        notes << "#{p['kind'].tr('_', ' ')}: only #{front.round} mm left to the front wall (750 wanted to walk past it): left out"
      end
      out.select { |p| p['kind'] == 'pendant' && p['z'] && p['z'] < 2100 }.each do |p|
        over = bed && (p['x'] - bed['x']).abs < bed['size'][0] / 2.0 && p['y'].to_f > (bed['back'] || d) - bed['size'][1]
        next if over

        p['z'] = [2100.0, h - 400].min
        notes << "a pendant away from the bed raised to #{p['z'].round} mm above the floor (2100 wanted to walk under it)"
      end
      out.reject! do |p|
        x, y = p['x'], p['y'] || p['back']
        bad = x && y && (x.negative? || x > w || y.negative? || y > d)
        notes << "#{p['kind'].tr('_', ' ')}: its place fell outside the room: left out" if bad
        bad
      end
      out
    end

    # The finish maker handed to Curved.build: each baked part's colour and texture set as a room finish.
    def self.curved_finish(model)
      ->(rgb, set:, roughness:, metallic:) { finish(model, rgb, set: set, roughness: roughness, metallic: metallic) }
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

    # A dome pendant hanging from the ceiling (z_top) to z: a deep shade of radius d / 2 in the photo's colour, 5 mm thick,
    # lined white inside (2 mm) and open below, as the photo's glowing domes; a cord. A group named 'Pendant shade' so the
    # Blender link hangs its lamp inside.
    # tilt (degrees, + opens toward -x): the dome fixed close under the ceiling on a short stem and turned, as a pair
    # of ceiling domes leaning away from each other.
    def self.pendant(ents, model, x, y, z_top, z, d, rgb, tilt: 0)
      g = ents.add_group
      g.name = 'Pendant shade'
      r = d / 2.0
      depth = tilt.zero? ? r * 0.85 : r # a tilted ceiling dome is a full half sphere
      n = 16
      curve = (1...n).map { |k| t = Math::PI / 2 * k / n; [r * Math.cos(t), depth * Math.sin(t)] }
      # the shell between two offsets of the dome (mm in from the outside), up to the 14 mm cord hole
      shell = lambda do |a, b|
        out = curve.map { |px, pz| [px - a, pz - a] }.select { |px, pz| px > 30 && pz > 0 }
        inn = curve.reverse.map { |px, pz| [px - b, pz - b] }.select { |px, pz| px > 20 && pz > 0 }
        m = Procedural::Shapes.revolve([[r - a, 0]] + out + [[14, depth - a], [14, depth - b]] + inn + [[r - b, 0], [r - a, 0]], segments: 48)
        next m.translate(x, y, z) if tilt.zero?

        ca, sa = Math.cos(tilt.degrees), Math.sin(tilt.degrees) # turned about its crown
        m.transform! { |px, py, pz| [px * ca + pz * sa, py, -px * sa + pz * ca] }.translate(x, y, z_top - depth + 12) # turned about its centre, its crown just into the ceiling: no stem shows
      end
      shell.call(0, 5).to_group(g.entities, material: finish(model, rgb, roughness: 0.5), name: 'Shade')
      shell.call(5, 7).to_group(g.entities, material: finish(model, [250, 248, 242], roughness: 0.6, label: 'shade lining'), name: 'Shade lining')
      Procedural::Shapes.sweep(Procedural::Shapes.circle(tilt.zero? ? 3 : 40, tilt.zero? ? 8 : 16), [[x, y, z_top], [x, y, tilt.zero? ? z + depth : z_top - 30]], up: [1, 0, 0]) # a tilted dome: its fixing, inside the shade
                        .to_group(g.entities, material: finish(model, [30, 30, 30], roughness: 0.5), name: tilt.zero? ? 'Cord' : 'Stem')
      g
    end

    # A material from one of the extension's own texture images (extension/architect_ai/textures), in a colour, one tile
    # `size` mm across.
    def self.own_texture(model, name, file, rgb, size)
      path = File.join(__dir__, 'textures', file)
      return finish(model, rgb, roughness: 1.0) unless File.file?(path)

      id = "Room #{name} ##{format('%02x%02x%02x', *rgb.map(&:to_i))} #{size.round}"
      model.materials[id] || model.materials.add(id).tap do |m|
        m.texture = path
        m.texture.size = size.mm
        m.color = Sketchup::Color.new(*rgb.map(&:to_i)) # the image in this colour
      end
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
        over = p.dig('item', 'design') # the reading's own word on this piece's design and colours wins over the close look
        key = [kind, crop, p['size'], p.dig('item', 'kind'), p['styling'], over, p.dig('item', 'colours')].inspect
        next p['defn'] = cache[key] if cache[key]&.valid?

        res = FurniMaker.run_design(photo, kind, crop)
        next p['note'] = "#{kind}: #{res['error']}" unless res['ok']

        res = res.merge('design' => res['design'].merge(over)) if over.is_a?(Hash)
        res = res.merge('colours' => res['colours'].merge(p.dig('item', 'colours'))) if p.dig('item', 'colours').is_a?(Hash)
        res = res.merge('design' => res['design'].merge('styling' => 'decanters')) if kind == 'side_table' && (p['styling'] || p.dig('item', 'kind') == 'decor')
        p['defn'] = cache[key] = FurniMaker.build_design(model, res.merge('size' => p['size'], 'photo' => photo), p['size'], "#{name} #{p['kind'].tr('_', ' ')}")
      rescue StandardError => e
        p['note'] = "#{p['kind']}: #{e.message}"
      end
    end

    # The room built from a reading (or the owner's edit of it) inside `room` (target). One undo for the room itself.
    # Returns [group, facts].
    def self.build(model, data, room, photo, name, replace: nil)
      raise ArgumentError, data['error'].to_s unless data['ok']

      x0, y0, z0, w, d, h, shell, turn, space = room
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
      runs = { -1 => 300.0, 1 => 300.0 } # along each side wall, from the front; past a door near that wall (its 900 swing kept clear)
      (space && space['doors'] || []).each { |dx, dy| [-1, 1].each { |sd| runs[sd] = [runs[sd], dy + 600.0].max if (sd.negative? ? dx : w - dx) < 1000 } }
      panes = (space && space['windows'] || []).map { |wx0, wx1, wy0, wy1, _| [wx0 < 400 ? -1 : (wx1 > w - 400 ? 1 : 0), wy0, wy1] }.reject { |sd, *| sd.zero? } # windows in the side walls: [side, from, to]
      fl = finish(model, f['floor_colour'] || [150, 120, 90], set: FLOORS[f['floor']] || 'wood_floor', roughness: 0.8) # (0.5 renders as a wet floor)
      if fl.respond_to?(:roughness_texture) && fl.roughness_texture # a lacquered set's own roughness image renders as a wet floor: one even satin instead
        begin
          fl.roughness_texture = nil
          fl.roughness_factor = 0.8
        rescue StandardError
          nil
        end
      end
      if fl.texture && f['floor_scale'].to_f.between?(0.3, 5.0) # the pattern larger or smaller than the set's own size, as the photo's planks measure
        base = fl.get_attribute('architect_ai', 'base_size') || [fl.texture.width.to_f, fl.texture.height.to_f]
        fl.set_attribute('architect_ai', 'base_size', base)
        fl.texture.size = base.map { |v| v * f['floor_scale'].to_f }
      end
      wall = finish(model, f['wall_colour'] || [214, 206, 194], roughness: 0.9)
      own = ->(key) { (n = f[key]).is_a?(String) && !n.empty? ? model.materials[n] : nil } # a material already in the model (from Architextures, AmbientCG, Cosmos) named in the reading
      fl = own.call('floor_material') || fl
      wall = own.call('wall_material') || wall
      if shell
        Procedural::Furniture.part(g, 'Floor', Procedural::Furniture.blk(w, d, 20).translate(0, 0, -20), fl, board: "Floor: #{f['floor']}", t: 20)
        walls = [['Back wall', [-WALL, d, 0, w + 2 * WALL, WALL]], ['Left wall', [-WALL, 0, 0, WALL, d]], ['Right wall', [w, 0, 0, WALL, d]]]
        walls.reject! { |nm, _| nm == 'Left wall' } if OfficeRoom.wanted?(f) && OfficeRoom.window_left?(f) # the office builds its left wall with the window opening
        walls.each do |nm, (wx, wy, _, ww, wd)|
          Procedural::Furniture.part(g, nm, Procedural::Furniture.blk(ww, wd, h).translate(wx, wy, -20), wall, board: "Wall: #{f['walls']}", t: WALL)
        end
        Procedural::Furniture.part(g, 'Ceiling', Procedural::Furniture.blk(w + 2 * WALL, d + WALL, 20).translate(-WALL, 0, h - 40),
                                   finish(model, f['ceiling_colour'] || [240, 237, 232], roughness: 0.9), board: 'Ceiling, plaster', t: 20)
        built << 'floor' << 'walls' << 'ceiling'
      end
      if OfficeRoom.wanted?(f) # an executive office's own back wall, window wall and dressing (office_room.rb)
        otop = shell ? h - 40 : h
        built.concat(OfficeRoom.build(g, model, f, w, d, otop, plan, WALL))
        built << 'ceiling cove' if cove(g, model, f, w, d, otop)
      elsif feature?(f)
        set, rough = FEATURES.fetch(f['feature_wall'], [nil, 0.8])
        anchor = plan.find { |p| %w[bed bed_single sofa].include?(p['kind']) }
        aw = anchor ? anchor['size'][0] + (anchor['platform'] ? 300 : 160) : 2000
        fw = f['feature_share'] ? w * f['feature_share'].to_f : (f['feature_width'] ? aw * f['feature_width'].to_f : aw + 1600)
        fw = [[fw, w - 200].min, 1200].max # as wide as the photo shows it: its share of the back wall, else against the bed
        top = shell ? h - 40 : h
        built.concat(feature_wall(g, model, f, anchor ? anchor['x'] : w / 2.0, fw, w, d, top, own.call('feature_material') || finish(model, f['feature_colour'] || [120, 90, 80], set: set, roughness: rough),
                                  wall))
        built << 'ceiling cove' if cove(g, model, f, w, d, top)
      end
      plan.each do |p|
        it = p['item']
        c = colour(it, [150, 140, 130])
        pe = g.entities
        grp = if p['library'] # a kind with no generator here, or one more than the plan holds: the model library's, if any
                m = (lib[p['kind']] || []).first
                made = !m && !p['on_top'] && CASE.key?(p['kind']) ? casework(pe, model, p['kind'], c) : nil
                next skipped << "#{p['kind'].tr('_', ' ')} (#{it && it['role']}): no generator for it here and none in the model library; add one (step 6) or make it with FurniMaker" unless m || made

                m = { 'w' => made.bounds.width.to_mm, 'd' => made.bounds.height.to_mm, 'rot' => 0 } if made
                scale = 1.0
                if p['on_top'] # a small piece on a bedside top: no wider than the space beside the lamp
                  centre, rot = [p['x'], p['y']], m['rot']
                  scale = [1.0, 220.0 / [m['w'], m['d']].max].min
                elsif p['back'] # the main piece (a study's desk): against the back wall
                  rot = m['rot'].to_i
                  centre = [p['x'], p['back'] - ((rot % 180).positive? ? m['w'] : m['d']) / 2.0]
                else # against a side wall, facing into the room
                  s = p['wall']
                  turned = (m['rot'].to_i % 180).positive?
                  mw, md = turned ? [m['d'], m['w']] : [m['w'], m['d']]
                  panes.select { |sd, *| sd == s }.sort_by { |_, a0, _| a0 }.each { |_, a0, a1| runs[s] = a1 + 100 if runs[s] < a1 + 100 && runs[s] + mw > a0 - 100 } # past a window, never across it
                  centre = [s.negative? ? md / 2.0 + 20 : w - md / 2.0 - 20, runs[s] + mw / 2.0]
                  runs[s] += mw + 150
                  rot = m['rot'].to_i + (s.negative? ? 90 : -90)
                end
                inst = if made
                         made.transform!(Geom::Transformation.rotation(made.bounds.center, Z_AXIS, rot.to_i.degrees)) unless rot.to_i.zero?
                         put(made, x: centre[0], y: centre[1], z: p['z'].to_f)
                       else
                         Models.place(model, pe, 'path' => m['path'], 'scale' => [scale], 'centre' => centre, 'base' => p['z'].to_f, 'rot' => rot)
                       end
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
                         linen: finish(model, f['bedding_colour'] || [236, 232, 224], roughness: 0.9),
                         throw: finish(model, (f['bedding_colour'] || [236, 232, 224]).map { |v| (v * 0.87).round }, roughness: 0.95) } # the bedding as the photo's
                mats[:fabric] = finish(model, c, set: 'curly_teddy_natural', roughness: 0.97) if p['platform'] # a nubby pile: the boucle set reads as a plaid at this size
                if p['platform'] # the bedding in real cloth from the texture library (a scanned weave with its relief), in the photo's colour: linen for the duvet and pillows, a knit for the band turned back over it
                  bc = f['bedding_colour'] || [236, 232, 224]
                  mats[:linen] = finish(model, bc, set: 'rough_linen', roughness: 0.9)
                  mats[:pillow] = finish(model, bc.map { |v| (v * 0.88).round }, set: 'rough_linen', roughness: 0.9)
                  mats[:throw] = finish(model, bc.map { |v| (v * 0.92).round }, set: 'cotton_jersey', roughness: 0.95)
                end
                put(Procedural::Sanitary.bed(pe, w: p['size'][0], l: p['size'][1], materials: mats, headboard: !p['platform']).first, x: p['x'], back: p['back'])
              when 'plinth'
                px0, py0, px1, py1 = p['rect']
                Procedural::Furniture.part(g, 'Bedside plinth', Procedural::Kitchen.blk(px0, py0, 0, px1, py1, 250),
                                           finish(model, c, set: 'curly_teddy_natural', roughness: 0.97), board: 'Plinth, upholstered', t: 250)
              when 'bedside'
                if p['bronze'] # as the owner's photo read close up: a dark mirror-polished top flush with the plinth, a bowl of bronze hanging under it, dark behind
                  bl, bd, bh = p['size']
                  tg = pe.add_group.tap { |x| x.name = 'Bedside trough, bronze' }
                  shade = ->(k) { c.map { |v| (v * k).round } }
                  # (read again at zoom: a closed bronze box set 55 back from the plinth's face, its front bowed out like a bowl's side - nothing shows under it)
                  Procedural::Kitchen.blk(0, 55, bh - 36, bl, bd, bh).to_group(tg.entities, material: finish(model, shade.call(0.75), metallic: 1.0, roughness: 0.06, label: 'bronze'), name: 'Top', smooth: false) # a mirror: it shows the room, as the photo's
                  Procedural::Kitchen.blk(0, 55, 0, bl, 67, bh - 36).to_group(tg.entities, material: finish(model, shade.call(1.2), metallic: 1.0, roughness: 0.1, label: 'bronze'), name: 'Front', smooth: false)
                  ba, bb, bc = bl / 2.0 - 14, 48.0, bh - 36 - 8 # the bow's half width, how far it stands out, and its drop
                  bowl = Procedural::Shapes.revolve((0..12).map { |q| t = (-90 + 90.0 * q / 12).degrees; [100 * Math.cos(t), 100 * Math.sin(t)] } + [[0.0, 0.0]], segments: 40)
                                           .transform! { |a, b, cc| [a * ba / 100, b * bb / 100, cc * bc / 100] }.translate(bl / 2.0, 58, bh - 36)
                  Procedural::Furniture.soften!(bowl.to_group(tg.entities, material: finish(model, shade.call(1.4), metallic: 1.0, roughness: 0.08, label: 'bronze'), name: 'Bowl'))
                  next put(tg, x: p['x'], back: p['back']).then { built << 'bedside' }
                end

                put(Procedural::Furniture.occasional_table(pe, 0, 0, w: p['size'][0], d: p['size'][1], h: p['size'][2], style: 'block', glass: false, framed: false,
                                                           materials: { top: finish(model, c, roughness: 0.6) }).first, x: p['x'], back: p['back'], z: p['z'].to_f)
              when 'table_lamp'
                Procedural::Furniture.table_lamp(pe, p['x'], p['y'], p['z'], materials: { brass: finish(model, [181, 148, 82], metallic: 1.0, roughness: 0.3, label: 'brass'),
                                                                                          shade: finish(model, c, roughness: 0.9) })
              when 'vase'
                if f['vase_style'].to_s.include?('branches') # as the photo: a low bronze bowl on a foot, bare twisting branches reaching up and across
                  vg = pe.add_group.tap { |x| x.name = 'Branch bowl' }
                  bz = finish(model, [70, 54, 40], metallic: 1.0, roughness: 0.3, label: 'bronze')
                  Procedural::Shapes.revolve([[0, 0], [44, 0], [42, 8], [14, 24], [11, 70], [22, 84], [11, 98], [15, 110], [104, 150], [108, 158], [0, 158]], segments: 24) # a dish on a knopped stem
                                    .to_group(vg.entities, material: bz, name: 'Bowl')
                  twig = finish(model, [36, 30, 26], roughness: 0.85)
                  bs = p['x'] > w / 2.0 ? -1 : 1 # the branches lean toward the bed
                  [[[520, 0, 700], 1.5, 55, 0.0], [[380, 30, 760], 2.0, 45, 1.2], [[200, -20, 560], 1.2, 40, 2.3], [[300, 20, 430], 1.8, 50, 0.6], [[-60, 10, 520], 1.3, 35, 3.0],
                   [[110, -30, 640], 2.4, 30, 4.1]].each do |tip, turns, amp, ph| # each from the bowl to its tip, twisting as corkscrew hazel does
                    path = (0..16).map do |q|
                      t = q / 16.0
                      wob = amp * Math.sin(Math::PI * t)
                      [bs * (tip[0] * t + wob * Math.sin(turns * 2 * Math::PI * t + ph)), tip[1] * t + wob * 0.5 * Math.cos(turns * 2 * Math::PI * t + ph),
                       150 + (tip[2] - 150) * t**0.8 + wob * 0.6 * Math.sin(turns * 3.1 * Math::PI * t + 2 * ph)]
                    end
                    Procedural::Shapes.sweep(Procedural::Shapes.circle(3.2, 5), path, up: [0, 1, 0]).to_group(vg.entities, material: twig, name: 'Branch')
                  end
                  vb = vg.bounds # (put centres a group: the bowl, not the spread of its branches, stands on the spot)
                  next put(vg, x: p['x'] - 150 + vb.center.x.to_mm, y: p['y'] + vb.center.y.to_mm, z: p['z'].to_f).then { built << 'vase' }
                end
                vase = Procedural::Shapes.revolve([[0, 0], [45, 0], [60, 60], [40, 160], [22, 220], [26, 240], [0, 240]], segments: 32).translate(p['x'], p['y'], p['z'])
                vase.to_group(pe, material: finish(model, c, roughness: 0.3), name: 'Vase')
              when 'floor_lamp'
                fg = pe.add_group.tap { |x| x.name = 'Floor lamp' }
                if f['floor_lamp'].to_s.include?('glass') # a glass column on a dark foot, a globe on top (its lamp inside)
                  glass = finish(model, [160, 150, 138], roughness: 0.05, alpha: 0.26, label: 'glass') # as the photo: a tall tapered clear-glass cone, three fine wires up inside it, a black collar, a clear globe
                  Procedural::Shapes.revolve([[0, 0], [138, 0], [52, 640], [0, 640]], segments: 32).to_group(fg.entities, material: glass, name: 'Glass cone')
                  dark = finish(model, [30, 28, 26], roughness: 0.4)
                  3.times do |q|
                    ca, sa = Math.cos(2 * Math::PI * q / 3 + 0.5), Math.sin(2 * Math::PI * q / 3 + 0.5)
                    Procedural::Shapes.sweep(Procedural::Shapes.circle(1.5, 5), [[95 * ca, 95 * sa, 6], [34 * ca, 34 * sa, 640]], up: [-sa, ca, 0]).to_group(fg.entities, material: dark, name: 'Wire')
                  end
                  Procedural::Shapes.revolve([[0, 640], [56, 640], [56, 664], [44, 668], [44, 688], [0, 688]], segments: 24).to_group(fg.entities, material: dark, name: 'Collar')
                  globe = fg.entities.add_group.tap { |x| x.name = 'Table lamp globe' }
                  Procedural::Shapes.revolve((0..16).map { |k| t = Math::PI * k / 16 - Math::PI / 2; [133 * Math.cos(t), 812 + 133 * Math.sin(t)] }, segments: 32)
                                    .to_group(globe.entities, material: finish(model, [128, 116, 100], roughness: 0.05, alpha: 0.4, label: 'glass'), name: 'Globe') # smoky, the small lamp seen inside
                  Procedural::Shapes.revolve((0..10).map { |k| t = Math::PI * k / 10 - Math::PI / 2; [20 * Math.cos(t), 790 + 20 * Math.sin(t)] }, segments: 16)
                                    .to_group(globe.entities, material: finish(model, [240, 212, 168], roughness: 0.4, label: 'lamp'), name: 'Lamp')
                else
                  Procedural::Shapes.revolve([[0, 0], [160, 0], [160, 20], [12, 30], [12, 1500], [0, 1500]], segments: 32).to_group(fg.entities, material: finish(model, [181, 148, 82], metallic: 1.0, roughness: 0.3, label: 'brass'), name: 'Stand')
                  Procedural::Shapes.revolve([[0, 1300], [130, 1300], [150, 1650], [0, 1650]], segments: 32).to_group(fg.entities, material: finish(model, c, roughness: 0.05, alpha: 0.35, label: 'glass'), name: 'Glass shade')
                end
                put(fg, x: p['x'], y: p['y'], z: p['z'].to_f)
              when 'linear_light' # two slim bars on two wires from the ceiling (lit), as in the photo
                lg = pe.add_group.tap { |x| x.name = 'Linear pendant' }
                dark = finish(model, [36, 34, 32], metallic: 0.6, roughness: 0.35, label: 'bronze')
                [0.0, 120.0].each_with_index do |dz, q| # as the photo measures: two bars 860 long, 120 apart
                  bar = lg.entities.add_group.tap { |x| x.name = 'Linear pendant bar' } # (the owner: no pool of light under it - a renderer hangs no light here; its small lamp head shows)
                  Procedural::Kitchen.blk(-430, -12, dz, 430, 12, dz + 14).to_group(bar.entities, material: dark, name: 'Bar', smooth: false)
                end
                hx = (p['x'] > w / 2.0 ? -1 : 1) * 405 # a small lamp head under the upper bar's end nearest the bed
                Procedural::Shapes.revolve([[0, 0], [22, 0], [8, 34], [0, 34]], segments: 16).translate(hx, 0, 86)
                                  .to_group(lg.entities, material: finish(model, [255, 246, 226], roughness: 0.3, label: 'LED diffuser'), name: 'Lamp head')
                [-405, 405].each { |wx| Procedural::Shapes.sweep(Procedural::Shapes.circle(1.5, 6), [[wx, 0, 134], [wx, 0, h - p['z'] - 40]], up: [1, 0, 0]).to_group(lg.entities, material: dark, name: 'Wire') }
                put(lg, x: p['x'], y: p['y'], z: p['z'])
              when 'bench', 'c_table'
                next skipped << (p['note'] || "#{p['kind']}: not read") unless p['defn']

                inst = pe.add_instance(p['defn'], IDENTITY)
                p['kind'] == 'bench' ? put(inst, x: p['x'], back: p['back']) : put(inst, x: p['x'], y: p['y'], rot: p['rot'].to_i)
              when 'rug'
                rug = if f['rug_shape'] == 'rectangular'
                        Procedural::Furniture.blk(p['size'][0], p['size'][1] * (p.dig('item', 'size') ? 1.0 : 0.75), 12) # a measured rug is its own size
                      else
                        rr = p['size'][0] / 2.0
                        outline = Procedural::Shapes.circle(rr, 96)
                        if f['rug_shape'].to_s.include?('lobe') # one outline of two rounds: the rug and a smaller lobe out to its front right (as the owner's photo measures)
                          lc, lr = [0.93 * rr, -0.63 * rr], 0.525 * rr
                          o = [lc[0] * 0.6, lc[1] * 0.6] # a point inside both rounds: the outline is what each ray from it reaches last
                          lim_lo, lim_hi = side_lining(f) + 40 - p['x'], w - side_lining(f) - 40 - p['x'] # ... kept inside the room, wherever the rug stands
                          outline = (0...160).map do |q|
                            dx, dy = Math.cos(2 * Math::PI * q / 160), Math.sin(2 * Math::PI * q / 160)
                            reach = [[[0.0, 0.0], rr], [lc, lr]].map do |(qx, qy), rad|
                              fx, fy = o[0] - qx, o[1] - qy
                              b = fx * dx + fy * dy
                              disc = b * b - (fx * fx + fy * fy - rad * rad)
                              disc.negative? ? 0.0 : Math.sqrt(disc) - b
                            end.max
                            [(o[0] + dx * reach).clamp([lim_lo, -rr].min, [lim_hi, rr].max), o[1] + dy * reach]
                          end
                          xs, ys = outline.map(&:first).minmax, outline.map(&:last).minmax
                          p = p.merge('x' => p['x'] + xs.sum / 2.0, 'y' => p['y'] + ys.sum / 2.0) # (put centres the whole outline: the rug's own round stays where it was planned)
                        end
                        Procedural::Shapes.extrude(outline, 12)
                      end
                rm = if f['rug_pile'].to_s =~ /shag|distress/ # one drift of light and dark across the whole rug, in its colour
                       own_texture(model, 'Rug distressed', 'rug_distressed.jpg', f['rug_colour'] || c, p['size'][0])
                     else
                       finish(model, f['rug_colour'] || c, set: 'poly_wool_herringbone', roughness: 1.0)
                     end
                rgp = put(Procedural::Furniture.part(g, 'Rug', rug, rm, board: 'Rug, wool', t: 12), x: p['x'], y: p['y'])
                edge_m = finish(model, (f['rug_colour'] || c).map { |v| (v * 0.8).round }, roughness: 1.0)
                rgp.definition.entities.grep(Sketchup::Face).each { |fc| fc.material = edge_m if fc.normal.z.abs < 0.5 } # its edge plain: the image smears into dashes there
                if f['rug_pile'].to_s =~ /shag|distress/ # the one image laid once across the rug, corner to corner (no seam through its middle)
                  lb = rgp.definition.bounds
                  o = Geom::Point3d.new(lb.min.x, lb.min.y, lb.max.z)
                  rgp.definition.entities.grep(Sketchup::Face).select { |fc| fc.normal.z > 0.5 }.each do |fc|
                    fc.position_material(rm, [o, Geom::Point3d.new(0, 0, 0), o + Geom::Vector3d.new(lb.width, 0, 0), Geom::Point3d.new(1, 0, 0),
                                              o + Geom::Vector3d.new(0, lb.height, 0), Geom::Point3d.new(0, 1, 0)], true)
                  end
                end
                OfficeRoom.rug_rings(rgp, model, p, f['rug_colour'] || c) if f['rug_pattern'] == 'rings'
                rgp
              when 'pendant'
                pendant(pe, model, p['x'], p['y'], shell ? h - 40 : h, p['z'], p['size'][0], c, tilt: p['tilt'].to_f)
              when 'kitchen'
                next unless p['plan']

                k = p['fit']
                m = Procedural::Kitchen.materials(model, 'white_walnut').merge(
                  front: finish(model, k['base_unit_colour'] || [236, 234, 228], roughness: 0.4), upper: finish(model, k['wall_unit_colour'] || [116, 84, 60], roughness: 0.4),
                  quartz: finish(model, k['worktop_colour'] || [232, 228, 220], roughness: 0.2), tile: finish(model, k['splashback_colour'] || [238, 238, 234], roughness: 0.3))
                kg = pe.add_group
                kg.name = "Kitchen (#{p['layout'].tr('_', ' ')})"
                Procedural::Kitchen.build(kg.entities, p['plan'], m, corner: [0, d], ceiling: h)
                kg
              when 'island' # drawers to the working side, a stone top with waterfall ends and an overhang to the room side, stools under it
                k = p['fit'] || {}
                il, idp = p['size']
                ig = pe.add_group.tap { |x| x.name = "Kitchen island #{il.round} x #{idp.round}" }
                mats = { carcass: finish(model, [238, 236, 230], roughness: 0.6, label: 'carcass laminate'), front: finish(model, k['base_unit_colour'] || [116, 84, 60], set: 'walnut_veneer_02', roughness: 0.45),
                         hardware: finish(model, [184, 150, 96], metallic: 1.0, roughness: 0.3, label: 'brass') }
                bays = Array.new((il / 600).round) { { drawers: [200.0, 270.0, 350.0] } }
                Procedural::Casework.cabinet(ig.entities, 20, 0, il - 40, 820, idp - 20, bays: bays, materials: mats, name: 'Island units')
                stone = finish(model, k['worktop_colour'] || [232, 228, 222], set: 'marble_01', roughness: 0.15)
                Procedural::Casework.part(ig.entities, 'Island top', [0, -18, 820, il, idp + 300, 860], board: 'Stone 40', t: 40, len: il, wid: idp + 318, material: stone)
                [[0, 20], [il - 20, il]].each { |a, b| Procedural::Casework.part(ig.entities, 'Waterfall end', [a, -18, 0, b, idp + 300, 820], board: 'Stone 20', t: 20, len: 820, wid: idp + 318, material: stone) }
                seat = finish(model, [60, 50, 44], roughness: 0.6, label: 'leather')
                brass = mats[:hardware]
                p['stools'].to_i.times do |q| # 680 seats, 600 apart, tucked half under the overhang (the room side is +y here, turned below)
                  sx = il / 2.0 + (q - (p['stools'] - 1) / 2.0) * 600
                  sy = idp + 300 - 60
                  sg = ig.entities.add_group.tap { |x| x.name = 'Bar stool' }
                  Procedural::Shapes.revolve([[0, 630], [190, 630], [190, 680], [0, 680]], segments: 32).translate(sx, sy, 0).to_group(sg.entities, material: seat, name: 'Seat')
                  Procedural::Shapes.revolve([[0, 0], [170, 0], [170, 12], [16, 20], [16, 630], [0, 630]], segments: 32).translate(sx, sy, 0).to_group(sg.entities, material: brass, name: 'Base')
                end
                put(ig, x: p['x'], y: p['y'], rot: 180) # its drawers face the run along the back wall, its stools the room
              when 'shower'
                next unless p['rect']

                sx0, sy0, sx1, sy1 = p['rect']
                Procedural::Sanitary.shower(pe, sx0, sy0, sx1, sy1, 0, open: p['open'].map(&:to_sym), wall: :n, materials: bath_mats(model, data)).first
              when 'bathtub'
                next unless p['rect']

                bathtub(pe, *p['rect'], bath_mats(model, data))
              when 'wc', 'vanity', 'washer'
                next unless p['wall']

                mats = bath_mats(model, data)
                piece = { 'wc' => -> { Procedural::Sanitary.wc(pe, materials: mats) }, 'vanity' => -> { Procedural::Sanitary.vanity(pe, w: p['w'], materials: mats) },
                          'washer' => -> { Procedural::Sanitary.washer(pe, materials: mats) } }[p['kind']].call
                on_wall(piece, p['wall'], p['s'], w, d)
              when 'sofa'
                seats = [(p['size'][0] - 300) / 600.0, 2].max.floor
                put(Procedural::Furniture.sofa(pe, 0, 0, seats: seats, materials: { fabric: finish(model, c, set: 'velour_velvet', roughness: 0.75) }).first, x: p['x'], back: p['back'])
              when 'desk' # the curved executive desk (curved.rb): walnut in a cream rim, a sculpted pylon, a side cabinet
                put(Curved.build(pe, 'desk_executive', size: p['size'], colours: { 'top' => c }, finish: curved_finish(model)), x: p['x'], y: p['y'])
              when 'office_chair'
                put(Curved.build(pe, 'executive_chair_shell', size: p['size'], colours: { 'cushion' => c, 'back' => c, 'head' => c, 'arm pad' => c }, finish: curved_finish(model)), x: p['x'], y: p['y'], rot: p['rot'].to_i)
              when 'coffee_table'
                if p['size'] && (p['size'][0] == p['size'][1] || p.dig('item', 'size')) && Curved.have?('coffee_table_soft')
                  put(Curved.build(pe, 'coffee_table_soft', size: [p['size'][0], p['size'][1], p['size'][2]], finish: curved_finish(model)), x: p['x'], y: p['y'])
                else
                  put(Procedural::Furniture.coffee_table(pe, 0, 0, materials: { stone: finish(model, [222, 218, 210], set: 'marble_01', roughness: 0.2), frame: finish(model, c, roughness: 0.5) }).first, x: p['x'], y: p['y'])
                end
              when 'armchair'
                # a curved tub chair (curved.rb) in the photo's colour: the block armchair only when its file is missing
                if Curved.have?('armchair_tub')
                  put(Curved.build(pe, 'armchair_tub', colours: { 'back' => c, 'upholstered' => c }, finish: curved_finish(model)), x: p['x'], y: p['y'], rot: p['rot'].to_i)
                else
                  put(Procedural::Furniture.armchair(pe, 0, 0, materials: { fabric: finish(model, c, set: 'velour_velvet', roughness: 0.75), frame: finish(model, [70, 50, 35], roughness: 0.5) }).first, x: p['x'], y: p['y'], rot: p['rot'].to_i)
                end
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

        # A piece the owner chose to take from the model library (a Chaos Cosmos, FurniMesh or 3D Warehouse model added
        # under its kind): placed where the plan put the built one, at its own real size, turned as the plan turns it.
        if f['library_pieces'].is_a?(Array) && f['library_pieces'].include?(p['kind']) && !p['library'] && (m = (lib[p['kind']] || []).first)
          b = grp.bounds
          inst = Models.place(model, pe, 'path' => m['path'], 'scale' => [1.0], 'centre' => [b.center.x.to_mm, b.center.y.to_mm], 'base' => b.min.z.to_mm,
                                         'rot' => m['rot'].to_i + p['rot'].to_i)
          if inst
            grp.erase!
            grp = inst
            built << "#{p['kind']} (library model #{File.basename(m['path'], '.skp')})"
          end
        end
        built << p['kind'] unless built.last.to_s.start_with?("#{p['kind']} (library model")
        taken << grp.bounds if %w[bed bed_single bedside bench floor_lamp sofa armchair coffee_table dining_table dining_chair round_side_table desk office_chair].include?(p['kind']) || (p['library'] && !p['on_top'])
      end
      g.transform!(Geom::Transformation.translation(Geom::Vector3d.new(x0.mm, y0.mm, z0.mm)) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, turn.to_f.degrees))
      aside = space ? set_aside(model, space, data['room_type'], z0, h) : 0
      g.set_attribute('architect_ai', 'room_generator', JSON.generate('room' => [w, d, h], 'type' => data['room_type'], 'built' => built, 'space' => space && space['id']))
      model.commit_operation
      [g, { 'built' => built, 'skipped' => skipped + plan.filter_map { |p| p['skip'] }, 'notes' => plan.filter_map { |p| p['note'] } + (data['check'] || []), 'room_mm' => [w, d, h].map(&:round),
            'type' => data['room_type'], 'set_aside' => aside, 'space' => space && space['name'],
            'plan' => plan.map { |p| p.slice('kind', 'x', 'y', 'back') } }]
    rescue StandardError
      model.abort_operation if open_op
      raise
    end

    # ---- kitchens and bathrooms: their fittings, planned along the walls (room-local mm, the back wall at y = d) ----

    # A kitchen in the photo's layout, planned by the casework engine: run a along the back wall from the left corner, an
    # L's run b down the left wall leaving 900 at the front for the way in. An island kitchen: the run along the back wall
    # and a free-standing island before it (island_plan). U-shaped and galley kitchens are built as an L (noted). A room
    # too small for the photo's units drops the tall unit, then the fridge space, then the L.
    def self.kitchen_plan(data, w, d)
      k = data['kitchen'] || {}
      island = k['layout'].to_s.start_with?('island') && island_plan(w, d)
      want = k['layout'] == 'straight' || island ? 'straight' : 'l_shape'
      notes = %w[U-shaped galley].include?(k['layout']) ? ["a #{k['layout']} kitchen is built as an L-shaped one"] : []
      notes << 'no room for an island (1050 to walk round it, 900 in front of it): built as an L' if k['layout'].to_s.start_with?('island') && !island
      full = { tall: k['tall_unit'] != 'no', fridge: k['fridge'] != 'none seen', wall_units: k['wall_units'] != 'no' }
      why = nil
      [want, 'straight'].uniq.each do |lay|
        [full, full.merge(tall: false), full.merge(tall: false, fridge: false)].uniq.each do |opts|
          pl = Procedural::Kitchen.plan(layout: lay, run_a: w, run_b: [d - 900, 3000].min, **opts)
          dropped = opts.select { |key, v| !v && full[key] }.keys.map { |key| { tall: 'the tall unit', fridge: 'the fridge space' }[key] }
          notes << "no room for an L: built straight" if lay != want
          notes << "no room for #{dropped.join(' and ')}" if dropped.any?
          notes << "the hood's duct goes out through the back wall: make sure it is an outside wall" if opts[:wall_units]
          return [{ 'kind' => 'kitchen', 'layout' => lay, 'plan' => pl, 'fit' => k, 'x' => w / 2.0, 'y' => d, 'note' => "kitchen: #{notes.join('; ')}" }] +
                 (island && lay == 'straight' ? [island.merge('fit' => k)] : [])
        rescue ArgumentError => e
          why = e.message
        end
      end
      [{ 'kind' => 'kitchen', 'skip' => "kitchen: #{why}" }]
    end

    # An island before the run along the back wall: 1050 clear between the run's front (600 deep) and the island's
    # working side, the island 900 deep plus a 300 overhang for stools on the room side, 900 kept clear in front of it,
    # 900 clear at each end. Its length in 600 bays, 1200 to 3000. nil when the room is too small.
    def self.island_plan(w, d)
      len = [((w - 1800) / 600).floor * 600.0, 3000.0].min
      y_work = d - 600 - 1050 # the island's working face, toward the run
      return nil if len < 1200 || y_work - 900 - 300 - 900 < 0

      { 'kind' => 'island', 'x' => w / 2.0, 'y' => y_work - 450 - 150, 'size' => [len, 900.0], 'stools' => (len / 600).floor - 1 }
    end

    # A bathroom: the shower in the back-left corner, a bathtub along the right wall, then the vanity, the WC (400 clear
    # each side of its centre) and the washer along the back wall from the left, the rest down the right wall (when no
    # bathtub stands there) and then the left; 600 at the front kept clear for the door. What has no wall left is listed
    # as not built.
    def self.bathroom_plan(data, w, d)
      f = data['bathroom'] || data['utility'] || {}
      out = []
      x, sd, right = 0.0, 0.0, w
      if f['shower'].to_s != 'none'
        sw, sd = f['shower'] == 'walk-in shower' ? [1200.0, 900.0] : [900.0, 900.0]
        sw = [sw, w - 100].min
        out << { 'kind' => 'shower', 'rect' => [0.0, d - sd, sw, d], 'open' => f['shower'] == 'walk-in shower' ? %w[e] : %w[s e] }
        x = sw + 100
      end
      if f['bathtub'] == 'yes'
        if w - 760 >= x + 800 && d >= 1800
          out << { 'kind' => 'bathtub', 'rect' => [w - 750.0, d - 1700, w, d] }
          right = w - 760
        else
          out << { 'kind' => 'bathtub', 'skip' => 'bathtub: no room for 1700 x 750 beside the rest' }
        end
      end
      ly = d - sd - 100
      ry = nil # the right wall's run starts once the back wall is full: clear of what stands in its corner
      pieces = []
      pieces << ['vanity', f['vanity'] == 'double basin' ? 1200.0 : 600.0] unless f['vanity'] == 'none'
      pieces << ['wc', 0.0] unless f['wc'] == 'none'
      pieces << ['washer', 600.0] if f['washer'] == 'yes'
      pieces.each do |kind, pw|
        span = kind == 'wc' ? 800.0 : pw + 100
        note = { 'wc' => (f['wc'] == 'wall-hung' ? 'the WC is built close-coupled' : nil), 'vanity' => (f['vanity'] == 'double basin' ? 'the double vanity has one basin' : nil) }[kind]
        ry ||= x > w - 700 ? d - 600 : d - 100 if right == w && x + span > right
        if x + span <= right
          out << { 'kind' => kind, 'wall' => 'back', 's' => x + span / 2, 'w' => pw, 'note' => note }
          x += span
        elsif ry && ry - span >= 600
          out << { 'kind' => kind, 'wall' => 'right', 's' => ry - span / 2, 'w' => pw, 'note' => note }
          ry -= span
        elsif ly - span >= 600
          out << { 'kind' => kind, 'wall' => 'left', 's' => ly - span / 2, 'w' => pw, 'note' => note }
          ly -= span
        else
          out << { 'kind' => kind, 'skip' => "#{kind}: no wall space left for it" }
        end
      end
      out
    end

    def self.bath_mats(model, data)
      f = data['bathroom'] || data['utility'] || {}
      { ceramic: finish(model, [246, 246, 244], roughness: 0.15), seat: finish(model, [240, 240, 238], roughness: 0.3),
        carcass: finish(model, [238, 236, 230], roughness: 0.6), front: finish(model, f['vanity_colour'] || [120, 96, 72], roughness: 0.4),
        stone: finish(model, f['stone_colour'] || [232, 228, 222], roughness: 0.2),
        metal: finish(model, [196, 198, 200], metallic: 1.0, roughness: 0.25, label: 'chrome'),
        mirror: finish(model, [214, 222, 226], metallic: 1.0, roughness: 0.02, label: 'mirror'),
        glass: finish(model, [220, 232, 232], roughness: 0.05, alpha: 0.3, label: 'glass'), body: finish(model, [244, 244, 242], roughness: 0.4) }
    end

    # A built-in bathtub on a plan rectangle, open toward -x: panels to 540, a 20 mm deck with the bath cut out, the bath
    # (the kitchen's solidified bowl, 6 mm) under it.
    def self.bathtub(ents, x0, y0, x1, y1, m)
      g = ents.add_group
      g.name = 'Bathtub'
      e = g.entities
      k = Procedural::Kitchen
      k.blk(x0, y0, 0, x0 + 20, y1, 540).to_group(e, material: m[:ceramic], name: 'Bath panel', smooth: false)
      k.blk(x0 + 20, y0, 0, x1, y0 + 20, 540).to_group(e, material: m[:ceramic], name: 'Bath end panel', smooth: false)
      cx, cy, iw, il = (x0 + x1) / 2.0, (y0 + y1) / 2.0, x1 - x0 - 150, y1 - y0 - 150
      k.worktop(e, [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], 560, 20, [['Bath cut-out', k.rrect(cx, cy, iw, il, 120)]], material: m[:stone])
      k.sink_bowl(e, cx, cy, 540, iw + 20, il + 20, depth: 420, r: 140, rb: 120, gauge: 6, material: m[:ceramic]).name = 'Bath'
      g
    end

    # The side walls are lined 250 when niches sit in them (the room is that much narrower each side).
    def self.side_lining(f) = feature?(f) && f['side_niches'].to_s.include?('niche') ? 250.0 : 0.0

    # What the niches or round pilasters beside the feature wall take off the back wall (the bedsides stand in front).
    def self.arch_depth(f)
      return 0.0 unless feature?(f)

      f['side_niches'].to_s.include?('niche') ? 300.0 : (f['pilasters'].to_s.include?('pilaster') ? 160.0 : 0.0) # the side wall panels 300 proud, columns 150
    end

    # The feature wall as the photo shows it, centred on cx, fw wide, from the floor to the ceiling (or to a cove): its
    # panels (curved ones bowed 60 mm forward, like a folding screen, 6 mm apart; else one flat panel) in the photo's
    # mural - its crop above the bed, mapped across the whole wall from the height it starts at - or its colour; round
    # pilasters either side; lit niches with a shelf in the zones out to the side walls. Returns what it built.
    def self.feature_wall(g, model, f, cx, fw, w, d, top, colour, wall)
      built = []
      ztop = f['ceiling'].to_s.include?('cove') ? top - 450 : (f['ceiling'].to_s.include?('dropped band') ? top - 250 : top)
      img = f['feature_image']
      mural = if img.is_a?(String) && File.file?(img)
                name = "Room mural #{File.basename(File.dirname(img))}"
                model.materials[name] || model.materials.add(name).tap { |m| m.texture = img }
              end
      curved = f['back_wall'].to_s.include?('curved')
      x0 = cx - fw / 2.0
      z0 = ztop * f['feature_image_from'].to_f.clamp(0.0, 0.9)
      # Curved, as the photo read at 3x: a screen of dished units side by side (two for an even panel count), each flat
      # at the back with BOTH ends sweeping forward into the room (a quarter sweep 300 wide, 280 deep), so the units
      # meet in a point at the middle and the screen's outer edges stand forward. Else one flat panel.
      units = curved ? [[f['feature_panels'].to_i / 2, 1].max, 3].min : 1
      unit = fw / units
      wing, reach, thick = [300.0, unit * 0.3].min, (curved ? 280.0 : 0.0), 40.0
      off = lambda do |u| # how far forward of its flat a unit stands, u along it
        e = [u, unit - u].min
        curved && e < wing ? reach * (1 - Math.sqrt([1 - ((wing - e) / wing)**2, 0].max)) : 0.0
      end
      units.times do |i|
        ux = x0 + i * unit
        us = (0..(curved ? 44 : 1)).map { |q| unit * q / (curved ? 44.0 : 1.0) }
        flat = d - (curved ? 80 : 40) # the flat's front face
        outline = us.map { |u| [ux + u, flat - off.call(u)] } + us.reverse.map { |u| [ux + u, curved ? flat - off.call(u) + thick : d] }
        grp = Procedural::Furniture.part(g, "Feature wall (#{f['feature_wall']}) #{curved ? 'dished unit' : 'panel'} #{i + 1}", Procedural::Shapes.extrude(outline, ztop), colour,
                                         board: 'Feature wall panel', t: 40)
        Procedural::Furniture.soften!(grp) # a swept panel, not a faceted one
        next unless mural

        built << 'mural from the photo' if i.zero?
        grp.entities.grep(Sketchup::Face).each do |fc| # the mural across the whole wall: each face placed by where it is
          next unless fc.normal.y < -0.05

          pts = fc.vertices.first(3).map(&:position)
          fc.position_material(mural, pts.flat_map { |q| [q, Geom::Point3d.new((q.x.to_mm - x0) / fw, (q.z.to_mm - z0) / (ztop - z0), 0)] }, true)
        end
      end

      built << 'feature wall'
      # The owner's addition: a warm LED strip up the back of the screen near each outer edge, ONLY BEHIND it (the owner:
      # "only behind, not in front"): it shines on the wall behind the screen, so from the room a line of glow shows in
      # the gap at the screen's edge and nothing is lit on the wall's face in front (`backlight` in the finishes). The
      # strip is a group named 'Backlight strip' (a renderer hangs its light there); the glow behind is its own
      # see-through image, so it also reads in SketchUp's own view.
      backlit = curved && !['', 'none', 'no'].include?(f['backlight'].to_s)
      reveal = 60.0 # the shadow gap between the screen's edge and the wall panel beside it (the photo measures about 60): the backlight shows in it
      halo = lambda do |pts, span = 1.0| # faces behind the screen that the strip lights ([x, y] in the room), brightest first; span: how much of the fade they take
        png = File.join(__dir__, 'textures', 'edge_wash.png')
        next unless backlit && File.file?(png)

        mat = model.materials['Room edge wash'] || model.materials.add('Room edge wash').tap { |m| m.texture = png }
        hg = g.entities.add_group.tap { |x| x.name = 'Backlight glow' }
        len = pts.each_cons(2).sum { |a, b| Math.hypot(b[0] - a[0], b[1] - a[1]) }
        run = 0.0
        pts.each_cons(2) do |a, b|
          seg = Math.hypot(b[0] - a[0], b[1] - a[1])
          quad = [[a, 0.0], [b, 0.0], [b, ztop], [a, ztop]].map { |(px, py), z| Procedural.pt([px, py, z]) }
          uv = [[run / len, 0], [(run + seg) / len, 0], [(run + seg) / len, 1], [run / len, 1]].map { |q, v| Geom::Point3d.new(q * span, v, 0) }
          fc = hg.entities.add_face(quad)
          [true, false].each { |front| fc.position_material(mat, quad.zip(uv).flatten, front) }
          fc.edges.each { |e| e.hidden = true }
          run += seg
        end
      end
      if backlit
        glowing = finish(model, [255, 226, 180], roughness: 0.3, label: 'LED diffuser')
        behind = d - 80 - off.call(70) + thick # the screen's back face, 70 in from its edge: out of sight from the room
        [[x0, 1], [x0 + fw, -1]].each do |ex, inw|
          a, b = [ex + inw * 62, ex + inw * 78].minmax
          sg = g.entities.add_group.tap { |x| x.name = 'Backlight strip' }
          sg.set_attribute('architect_ai', 'shine', [-inw * 0.8, 0.6, 0.0]) # at the wall behind and out toward the gap at the edge
          Procedural::Kitchen.blk(a, behind, 40, b, behind + 12, ztop - 40).to_group(sg.entities, material: glowing, name: 'LED diffuser', smooth: false)
          halo.call([[ex + inw * 70, d - 3], [ex - inw * (reveal - 3), d - 3]], 0.3) # the wall behind the screen, from the strip out to the gap
          halo.call([[ex - inw * (reveal - 3), d - 3], [ex - inw * (reveal - 3), d - 296]], 0.45) if f['side_niches'].to_s.include?('niche') # the side panel's end, facing into the gap: what the room sees glow
        end
        built << 'backlight behind the screen'
      end
      edge = fw / 2.0
      if f['pilasters'].to_s.include?('pilaster') # as the photo, from the mural outward: a shadow reveal, one wide half-round column, two slim rods
        [-1, 1].each do |sd|
          e0 = cx + sd * (fw / 2.0 + 250) # a plain strip of wall after the mural
          # the same group both sides, not a mirror: two slim rods then the wide half-round, read left to right
          (sd.negative? ? [[105.0, 0.0], [13.0, 230.0], [13.0, 264.0]] : [[13.0, 0.0], [13.0, 34.0], [105.0, 80.0]]).each do |r, off|
            xc = e0 + sd * (off + r)
            half = (0..20).map { |k| t = Math::PI * k / 20; [xc - r * Math.cos(t), d - r * Math.sin(t)] }
            Procedural::Furniture.soften!(Procedural::Furniture.part(g, r > 50 ? 'Half-round column' : 'Rod', Procedural::Shapes.extrude(half, ztop), wall, board: 'Column, plaster', t: r))
          end
        end
        edge += 250 + 290 + 20
        built << 'pilasters'
      end
      if f['side_niches'].to_s.include?('niche') # each side, as the photo: a flush wall plane; a niche recessed in its inner part; a thin curved hood and a ledge across it; a rounded corner into the side wall
        k = Procedural::Kitchen
        led = finish(model, [255, 246, 226], roughness: 0.3, label: 'LED diffuser')
        dn, zb, zt = 300.0, 980.0, [1640.0, ztop - 400].min
        yf = d - dn
        rc = (f['corner_radius'] || 305).to_f.clamp(100.0, 900.0) # the corner's curve: 1 ft, as the owner gave it and as the photo measures once the side walls stand where they do (6 in to 1 ft; `corner_radius` sets it)
        dark = finish(model, [58, 46, 36], metallic: 0.6, roughness: 0.35, label: 'bronze')
        groove = finish(model, wall.color.to_a.first(3).map { |v| (v * 0.62).round }, roughness: 0.9, label: 'groove') # the pockets read as soft grooves in the wall, as the photo's
        [[0.0, cx - edge], [cx + edge, w]].each do |nx0, nx1|
          next if nx1 - nx0 < 900

          left = nx0.zero?
          side, sg = (left ? nx0 : nx1), (left ? 1 : -1)
          # The wall beside the mural as the owner's close view shows it, u along it from the side wall: the corner curved
          # round (rc) with the NICHE cut through the curve and on into the flat face; the flat face; a half-round bead
          # standing proud; TWO deep slots with a fin between them (bronze-dark inside); then a gentle scoop - the wall
          # hollowed 110 over 430 - up to the mural's edge. (A column, a rounded return and a swell were each tried and were
          # wrong; the owner confirmed the hollow.)
          bead_r, fin_w, slot_d, scoop_w, scoop_d = 42.0, 35.0, 100.0, 430.0, 110.0
          slot_near, slot_far = 22.0, 45.0 # as the photo: the narrow pocket beside the bead, the wide one beside the scoop
          xe = (left ? nx1 : nx0) - sg * reveal # the scoop ends a shadow gap short of the mural's edge
          zone = (xe - side).abs - (2 * bead_r + slot_near + slot_far + fin_w + scoop_w) # the flat face
          next if zone < 400
          rc = [rc, zone - 250 - 100].min # the side wall's lining (250) and a little flat face always left before the bead

          s0 = zone + 2 * bead_r
          s1, s2, s3 = s0 + slot_near, s0 + slot_near + fin_w, s0 + slot_near + fin_w + slot_far
          place = ->(poly) { left ? poly : poly.reverse.map { |u, y| [w - u, y] } } # (u, y) to the room, either side
          at = ->(u) { side + sg * u }
          bead = (1..11).map { |q| t = Math::PI * q / 12; [zone + bead_r - bead_r * Math.cos(t), yf - bead_r * Math.sin(t)] }
          scoop = (1..15).map { |q| t = q / 16.0; [s3 + scoop_w * t, yf + scoop_d * Math.sin(Math::PI * t)] } # hollowed into the wall (the owner: keep this curve; a swell was wrong)
          face = [[0.0, yf], [zone, yf]] + bead + [[s0, yf], [s0, yf + slot_d], [s1, yf + slot_d], [s1, yf], [s2, yf], [s2, yf + slot_d], [s3, yf + slot_d], [s3, yf]] +
                 scoop + [[s3 + scoop_w, yf], [s3 + scoop_w, d], [0.0, d]]
          [[s0, s1], [s2, s3]].each do |a, b|
            xs = [at.call(a), at.call(b)].minmax
            [[xs[0], yf + slot_d - 3, xs[1], yf + slot_d], [xs[0], yf + 2, xs[0] + 3, yf + slot_d], [xs[1] - 3, yf + 2, xs[1], yf + slot_d]].each do |lx0, ly0, lx1, ly1| # its back and both sides
              Procedural::Furniture.part(g, 'Slot lining', k.blk(lx0, ly0, 0, lx1, ly1, ztop), groove, board: 'Slot lining, plaster', t: 3)
            end
          end
          fill = Procedural::Furniture.part(g, 'Side wall panel', Procedural::Shapes.extrude(place.call(face), ztop), wall, board: 'Wall panel, plaster', t: dn)
          arc = (1..12).map { |q| t = (180.0 - 90.0 * q / 12).degrees; [rc + rc * Math.cos(t), yf - rc + rc * Math.sin(t)] }
          corner = nil # (the corner is built below: the side wall's lining and the curve into it)
          # The corner as measured from the owner's photo: the side wall is lined (250) so a niche can sit in it; the back
          # face turns into that lining in a curve of radius rc (1 ft); and the NICHE WRAPS THE CORNER - it starts on the
          # back face just before the curve, follows the curve, and runs on along the side wall - 200 deep, with a thin
          # hood and ledge running round with it and two small spots under the hood. (u from the side wall, y into the room.)
          lin = 250.0
          cc = [lin + rc, yf - rc] # the curve's centre
          run = [[zone * 0.7, 520.0].min, 300.0].max # how far the niche runs along the side wall
          lead = (zone - lin - rc - 90).clamp(0.0, 400.0) # ... and how far it starts before the curve, on the back face: to 90 short of the bead, as the photo measures
          polar = ->(r, deg) { [cc[0] + r * Math.cos(deg.degrees), cc[1] + r * Math.sin(deg.degrees)] } # 90: where the curve leaves the back face; 180: where it meets the side wall
          room = ->(u, y) { [left ? u : w - u, y] }
          path = lambda do |off| # the wall's face from the back face round the corner and along the side wall, `off` into the wall (negative: into the room)
            ramp = off.positive? ? [lead, 160.0].min : 0.0 # the recess runs out to nothing at its inner end, over 160 (the owner: it fades into the face)
            [[lin + rc + lead, yf + (ramp.positive? ? 2 : off)], [lin + rc + lead - ramp, yf + off]].uniq + (0..14).map { |q| polar.call(rc + off, 90 + 90.0 * q / 14) } + [[lin - off, yf - rc - run]]
          end
          glow = finish(model, wall.color.to_a.first(3).map { |v| (v * 0.9).round }, roughness: 0.9, label: 'niche plaster') # a shade deeper than the wall: its spots light it
          cut_ok = true
          lining = Procedural::Furniture.part(g, 'Side wall lining', Procedural::Shapes.extrude(place.call([[0.0, 0.0], [lin, 0.0], [lin, yf], [0.0, yf]]), ztop), wall, board: 'Wall lining, plaster', t: lin)
          curve = Procedural::Furniture.part(g, 'Corner curve', Procedural::Shapes.extrude(place.call([[lin, yf], [lin, yf - rc]] + (1..14).map { |q| polar.call(rc, 180 - 90.0 * q / 14) }), ztop), wall,
                                             board: 'Corner, plaster', t: rc)
          [corner, lining, curve].each do |piece| # one wall: no seam runs up it
            next unless piece&.valid?

            begin
              fill = Procedural::Modify.boolean(:union, fill, piece)
            rescue StandardError
              cut_ok = false
            end
          end
          cut = Procedural::Shapes.extrude(place.call(path.call(200) + path.call(-40).reverse), zt - zb).translate(0, 0, zb).to_group(g.entities, material: glow, name: 'cut', smooth: false) # its faces line the niche
          begin
            fill = Procedural::Modify.boolean(:subtract, fill, cut)
            fill.name = 'Side wall with corner niche'
          rescue StandardError
            cut.erase! if cut&.valid?
            cut_ok = false
          end
          Procedural::Furniture.soften!(fill) if fill.valid?
          built << 'side wall (its niche could not be cut)' unless cut_ok
          if fill.valid? # the recess read as depth, as the photo: its soffit in shadow, its back and ends darker than the wall, its sill catching the light
            base = wall.color.to_a.first(3)
            tone = ->(k, label) { finish(model, base.map { |v| [(v * k).round, 255].min }, roughness: 0.9, label: label) }
            soffit, deep, sill = tone.call(0.6, 'niche soffit'), tone.call(0.84, 'niche back'), tone.call(1.06, 'niche sill')
            fill.entities.grep(Sketchup::Face).each do |fc|
              next unless fc.material == glow

              fc.material = fc.normal.z < -0.5 ? soffit : (fc.normal.z > 0.5 ? sill : deep)
            end
          end
          band = lambda do |proud, more| # a thin band round the corner on the wall's face, a little longer than the niche at each end (`more`), `proud` of the wall, thickest in the curve
            front = [[lin + rc + lead + more, yf - proud * 0.3]] + (0..14).map { |q| polar.call(rc - proud * (0.5 + 0.5 * Math.sin(Math::PI * q / 14)), 90 + 90.0 * q / 14) } +
                    [[lin + proud * 0.3, yf - rc - run - more]]
            back = [[lin + rc + lead + more, yf + 5]] + (0..14).map { |q| polar.call(rc + 5, 90 + 90.0 * q / 14) } + [[lin - 5, yf - rc - run - more]]
            back + front.reverse
          end
          Procedural::Furniture.soften!(Procedural::Furniture.part(g, 'Niche ledge', Procedural::Shapes.extrude(place.call(band.call(16, 120)), 8).translate(0, 0, zb - 8), wall, board: 'Ledge', t: 8))
          Procedural::Furniture.soften!(Procedural::Furniture.part(g, 'Niche hood', Procedural::Shapes.extrude(place.call(band.call(48, 160)), 8).translate(0, 0, zt), wall, board: 'Hood, plaster', t: 8))
          wash = model.materials['Room spot wash'] || model.materials.add('Room spot wash').tap do |m| # the pool a spot throws down a wall: warm, fading out (its own image, see-through)
            png = File.join(__dir__, 'textures', 'spot_wash.png')
            m.texture = png if File.file?(png)
          end
          [135].each do |a| # one spot in the middle of the niche's soffit (the owner: one in the centre, not two), with the pool of light it throws down the niche's back
            lx, ly = room.call(*polar.call(rc + 110, a))
            dl = g.entities.add_group.tap { |x| x.name = 'Recessed downlight' }
            Procedural::Shapes.revolve([[26, 0], [38, 0], [38, 7], [26, 7], [26, 0]], segments: 20).translate(lx, ly, zt - 7).to_group(dl.entities, material: dark, name: 'Trim ring')
            Procedural::Shapes.extrude(Procedural::Shapes.circle(26, 16), 4).translate(lx, ly, zt - 4).to_group(dl.entities, material: led, name: 'Lamp')
            next unless wash.texture

            c0 = polar.call(rc + 196, a) # just in front of the niche's back, facing the room
            tx, ty = -Math.sin(a.degrees), Math.cos(a.degrees)
            hw, drop = 120.0, [zt - zb - 30, 420.0].min
            pts = [[-hw, zt - 12 - drop], [hw, zt - 12 - drop], [hw, zt - 12], [-hw, zt - 12]].map do |k, z|
              px, py = room.call(c0[0] + tx * k, c0[1] + ty * k)
              Procedural.pt([px, py, z])
            end
            wg = g.entities.add_group.tap { |x| x.name = 'Spot light pool' }
            fc = wg.entities.add_face(pts)
            uv = [[0, 0], [1, 0], [1, 1], [0, 1]].map { |q, v| Geom::Point3d.new(q, v, 0) }
            fc.position_material(wash, pts.zip(uv).flatten, true)
            fc.position_material(wash, pts.zip(uv).flatten, false)
            fc.edges.each { |e| e.hidden = true }
          end
          if f['niche_decor'].to_s.include?('vase') # a slim bronze stem vase with a few dried stems on the sill
            vx, vy = room.call(*polar.call(rc + 100, 156)) # beside the light, not under it
            bronze = finish(model, [92, 70, 48], metallic: 1.0, roughness: 0.3, label: 'bronze')
            vg = g.entities.add_group.tap { |x| x.name = 'Niche vase' }
            Procedural::Shapes.revolve([[0, 0], [16, 0], [20, 60], [12, 200], [9, 260], [0, 260]], segments: 16).translate(vx, vy, zb).to_group(vg.entities, material: bronze, name: 'Vase')
            [[-25, 150], [10, 210], [30, 120]].each do |lean, len|
              Procedural::Shapes.sweep(Procedural::Shapes.circle(2, 6), [[vx, vy, zb + 250], [vx + lean * 0.4, vy, zb + 250 + len * 0.6], [vx + lean, vy, zb + 250 + len]], up: [0, 1, 0])
                                .to_group(vg.entities, material: finish(model, [40, 34, 30], roughness: 0.8), name: 'Stem')
            end
            built << 'niche vase'
          end
          built << 'niche'
        end
      end
      built
    end

    # A curved cove where the ceiling meets the back wall (radius 450), and two slot lights running into the room
    # beside the left wall, as the photo's ceiling; only when the photo has one. Returns whether it built.
    def self.cove(g, model, f, w, d, top)
      return false unless %w[cove slot dropped\ band downlight].any? { |k| f['ceiling'].to_s.include?(k) }

      ceil = finish(model, f['ceiling_colour'] || [240, 237, 232], roughness: 0.9)
      if f['ceiling'].to_s.include?('dropped band') # a band 250 lower along the back wall, its front edge an S-curve (deeper at the left), four downlights in it
        edge = (0..24).map { |q| x = w * (24 - q) / 24.0; [x, d - (1050 + 350 * Math.cos(Math::PI * x / w))] }
        band = Procedural::Furniture.part(g, 'Ceiling band', Procedural::Shapes.extrude(edge.reverse + [[w, d], [0.0, d]], 250).translate(0, 0, top - 250), ceil, board: 'Dropped ceiling, plaster', t: 250)
        Procedural::Furniture.soften!(band)
        riser = finish(model, ceil.color.to_a.first(3).map { |v| (v * 0.86).round }, roughness: 0.9, label: 'ceiling band face') # its face in the ceiling's own tone: SketchUp shows an upright face lighter than the ceiling over it
        band.definition.entities.grep(Sketchup::Face).each { |fc| fc.material = riser if fc.normal.z.abs < 0.3 }
        led = finish(model, [255, 246, 226], roughness: 0.3, label: 'LED diffuser')
        [0.1, 0.3, 0.7, 0.9].each do |fx|
          lit = fx.between?(0.2, 0.8) # the owner: no pool of light on the corner walls - the two outer fittings are there, as the photo's, and unlit
          dl = g.entities.add_group.tap { |x| x.name = lit ? 'Recessed downlight' : 'Downlight, unlit' }
          Procedural::Shapes.extrude(Procedural::Shapes.circle(40, 16), 4).translate(w * fx, d - 380, top - 254).to_group(dl.entities, material: led, name: 'Lamp')
        end
      end
      if f['ceiling'].to_s.include?('cove')
        r, n = 450.0, 12
        prof = [[0.0, 0.0]] + (0..n).map { |k| t = Math::PI / 2 * (n - k) / n; [r - r * Math.cos(t), r - r * Math.sin(t)] }
        cv = Procedural::Shapes.extrude(prof, w).transform! { |a, b, s| [s, d - a, top - b] }
        Procedural::Furniture.part(g, 'Ceiling cove', cv, ceil, board: 'Cove, plaster', t: r)
      end
      if f['ceiling'].to_s.include?('downlights by the back wall') # a flat ceiling with one small recessed fitting each side, 380 from the back wall: the owner's photo, read again at 4x (it has no dropped band). The owner had their pools of light removed: fittings without light.
        [0.104, 0.896].each do |fx|
          dl = g.entities.add_group.tap { |x| x.name = 'Downlight, unlit' }
          Procedural::Shapes.extrude(Procedural::Shapes.circle(40, 16), 4).translate(w * fx, d - 380, top - 4)
                            .to_group(dl.entities, material: finish(model, [255, 246, 226], roughness: 0.3, label: 'LED diffuser'), name: 'Lamp')
        end
      end
      return true unless f['ceiling'].to_s.include?('slot') # the two dark slots are one bedroom's ceiling, not every room's

      slot = finish(model, [24, 24, 24], roughness: 0.5, label: 'slot diffuser')
      [w * 0.21, w * 0.21 + 135].each do |sx| # as the photo measures: 1115 and 1250 from the left wall in a 5350 room, stopping 1300 short of the back wall
        Procedural::Kitchen.blk(sx - 20, 300, top - 15, sx + 20, d - 1300, top).to_group(g.entities, material: slot, name: 'Ceiling slot', smooth: false) # dark, as the photo's: not lit (a renderer hangs no light here)
      end
      true
    end

    # A CASE piece at the origin, back on y = 0, facing -y: joinery in the photo's colour (the desk: a table).
    def self.casework(ents, model, kind, rgb)
      w, d, h, n, bay = CASE.fetch(kind)
      return Procedural::Furniture.dining_table(ents, 0, 0, l: w, w: d, materials: { top: finish(model, rgb, set: 'oak_veneer_01', roughness: 0.5) }).first if kind == 'desk'

      Procedural::Casework.cabinet(ents, -w / 2.0, -d, w, h, d, bays: Array.new(n) { bay.merge(w: w / n.to_f) }, name: kind.tr('_', ' ').capitalize,
                                   materials: { carcass: finish(model, [238, 236, 230], roughness: 0.6), front: finish(model, rgb, roughness: 0.45),
                                                hardware: finish(model, [181, 148, 82], metallic: 1.0, roughness: 0.3, label: 'brass') })
    end

    # A piece built facing -y with its back on y = 0, set against a wall of the room at s along it (centre).
    def self.on_wall(grp, wall, s, w, d)
      return put(grp, x: s, back: d) if wall == 'back'

      grp.transform!(Geom::Transformation.rotation(grp.bounds.center, Z_AXIS, (wall == 'right' ? -90 : 90).degrees))
      b = grp.bounds
      grp.transform!(Geom::Transformation.translation(Geom::Vector3d.new(wall == 'right' ? w.mm - b.max.x : -b.min.x, s.mm - b.center.y, -b.min.z)))
      grp
    end

    # ---- the open project's spaces: the rooms of the ARCHITECT AI house ----

    # the house's own type first; its name only when the type says nothing ("Master bedroom, en-suite bath" is a bedroom)
    def self.gen_type(room) = [room['type'], room['name']].lazy.filter_map { |t| TYPES.find { |re, _| t.to_s.downcase =~ re }&.last }.first

    # The house's rooms that have an outline: [{id, name, type, storey, area_m2, generator_type}].
    def self.spaces(model)
      house = House.find(model) or return []
      House.read(house, 'rooms', []).filter_map do |r|
        next unless r['outline'].is_a?(Array) && r['outline'].size >= 3

        { 'id' => r['id'], 'name' => (r['name'] || r['type'].to_s.capitalize), 'type' => r['type'], 'storey' => r['storey'],
          'area_m2' => r['area_m2'], 'generator_type' => gen_type(r) }
      end
    end

    # The largest axis-aligned rectangle inside a room outline [[x, y], ...]: [x0, y0, x1, y1], from the grid its own
    # corners make (exact for a room with square corners).
    def self.largest_rect(pts)
      xs, ys = pts.map { |q| q[0].to_f }.uniq.sort, pts.map { |q| q[1].to_f }.uniq.sort
      inside = lambda do |px, py|
        c = false
        pts.each_with_index do |(x1, y1), i|
          x2, y2 = pts[i - 1]
          c = !c if (y1 > py) != (y2 > py) && px < (x2 - x1) * (py - y1) / (y2 - y1).to_f + x1
        end
        c
      end
      cell = (0...xs.size - 1).map { |i| (0...ys.size - 1).map { |j| inside.call((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2) } }
      best = nil
      (0...xs.size - 1).each do |i0|
        (i0...xs.size - 1).each do |i1|
          (0...ys.size - 1).each do |j0|
            (j0...ys.size - 1).each do |j1|
              break unless (i0..i1).all? { |i| cell[i][j1] } # a taller rectangle only adds rows that fail
              next unless (i0..i1).all? { |i| (j0..j1).all? { |j| cell[i][j] } }

              a = (xs[i1 + 1] - xs[i0]) * (ys[j1 + 1] - ys[j0])
              best = [a, xs[i0], ys[j0], xs[i1 + 1], ys[j1 + 1]] if best.nil? || a > best[0]
            end
          end
        end
      end
      best && best[1..]
    end

    def self.label_of(e) = e.is_a?(Sketchup::ComponentInstance) ? "#{e.name} #{e.definition.name}" : e.name.to_s

    # Every group or component under ents with its world transformation (not descending into a piece the block accepts).
    def self.each_piece(ents, tr, &blk)
      ents.each do |e|
        next unless e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
        next if blk.call(e, tr)

        each_piece(e.definition.entities, tr * e.transformation, &blk)
      end
    end

    # The floor level and clear height at a point of a room: straight down through the house to the room's own floor
    # finish ("Floor finish - <storey> ..."), the ceiling being the last surface passed above it that is not a piece of
    # furniture. Falls back to the house's base and 2700.
    def self.levels(model, house, x, y, storey)
      pt = Geom::Point3d.new(x.mm, y.mm, house.bounds.max.z + 1000.mm)
      above = nil
      60.times do
        hit = model.raytest([pt, Geom::Vector3d.new(0, 0, -1)], true) or break
        names = hit[1].map { |e| e.respond_to?(:definition) || e.is_a?(Sketchup::Group) ? label_of(e) : '' }
        return [hit[0].z.to_mm, above ? above - hit[0].z.to_mm : 2700.0] if names.any? { |n| n.include?("Floor finish - #{storey} ") }

        above = hit[0].z.to_mm if names.any? { |n| n =~ /Ceiling|Slab|Roof/ }
        pt = hit[0].offset(Geom::Vector3d.new(0, 0, -1), 1.mm)
      end
      [house.bounds.min.z.to_mm, 2700.0]
    end

    # The room to build in for a project space (id or name): [x0, y0, z0, w, d, h, false, turn, space]. wall: the back
    # wall (the bed's head, the kitchen's run) - auto takes the side across from the room's door, else its longest side.
    # shortcut: the house is taken as moved, not turned (its origin only); turn the room by hand for a turned house.
    def self.space_target(model, ref, wall = 'auto')
      house = House.find(model) or raise ArgumentError, 'no project here: build the house first (or furnish a selected room)'
      r = House.read(house, 'rooms', []).find { |x| x['id'] == ref.to_s } ||
          House.read(house, 'rooms', []).find { |x| x['name'].to_s.casecmp?(ref.to_s.strip) } or raise ArgumentError, "no space #{ref} in this project"
      raise ArgumentError, "wall: one of #{WALLS.join(', ')}" unless WALLS.include?(wall.to_s)

      rect = largest_rect(r['outline']) or raise ArgumentError, "#{r['name'] || r['id']}: its outline is not readable"
      o = house.transformation.origin
      ox, oy = o.x.to_mm, o.y.to_mm
      x0, y0, x1, y1 = rect[0] + ox + 20, rect[1] + oy + 20, rect[2] + ox - 20, rect[3] + oy - 20
      z0, h = levels(model, house, (x0 + x1) / 2, (y0 + y1) / 2, r['storey'])
      doors = []
      each_piece(house.entities, house.transformation) do |e, tr|
        next false unless label_of(e).start_with?('Door ')

        c = e.bounds.center.transform(tr)
        doors << [c.x.to_mm, c.y.to_mm, c.z.to_mm]
        true
      end
      near = doors.select { |dx, dy, dz| dz.between?(z0 - 100, z0 + h) && dx.between?(x0 - 400, x1 + 400) && dy.between?(y0 - 400, y1 + 400) }
      # the room as it stands, read before anything is designed into it: its windows and beams too (never changed)
      windows, beams = [], []
      each_piece(house.entities, house.transformation) do |e, tr|
        kind = label_of(e)[/\A(Window|Beam)\b/, 1] or next false
        pts = (0..7).map { |q| e.bounds.corner(q).transform(tr) }
        bx, by, bz = [:x, :y, :z].map { |ax| pts.map { |q| q.send(ax).to_mm }.minmax }
        hit = bz[1] > z0 + 100 && bz[0] < z0 + h + 300 && bx[1] > x0 - 400 && bx[0] < x1 + 400 && by[1] > y0 - 400 && by[0] < y1 + 400
        (kind == 'Window' ? windows : beams) << [bx, by, bz] if hit
        true
      end
      side_of = lambda do |bx, by| # the wall of the room an opening stands in
        cxm, cym = (bx[0] + bx[1]) / 2, (by[0] + by[1]) / 2
        { 'north' => (cym - y1).abs, 'south' => (cym - y0).abs, 'east' => (cxm - x1).abs, 'west' => (cxm - x0).abs }.min_by { |_, v| v }.first
      end
      glazed = windows.map { |bx, by, _| side_of.call(bx, by) }.uniq
      if wall.to_s == 'auto'
        has = { 'north' => near.any? { |dx, dy| (dy - y1).abs < 400 && dx.between?(x0, x1) }, 'south' => near.any? { |dx, dy| (dy - y0).abs < 400 && dx.between?(x0, x1) },
                'east' => near.any? { |dx, dy| (dx - x1).abs < 400 && dy.between?(y0, y1) }, 'west' => near.any? { |dx, dy| (dx - x0).abs < 400 && dy.between?(y0, y1) } }
        across = { 'north' => 'south', 'south' => 'north', 'east' => 'west', 'west' => 'east' }
        free = has.reject { |_, v| v }.keys
        solid = free - glazed # a wall with neither door nor window first: nothing is set against a window
        long = ->(k) { %w[north south].include?(k) ? x1 - x0 : y1 - y0 }
        wall = solid.find { |k| has[across[k]] } || solid.max_by(&long) || free.find { |k| has[across[k]] } || free.max_by(&long) || 'north'
      end
      w, d = %w[north south].include?(wall) ? [x1 - x0, y1 - y0] : [y1 - y0, x1 - x0]
      raise ArgumentError, "#{r['name'] || r['id']}: #{FurniMaker.size_text([w, d]).join(' x ')} inside is too small to furnish" if w < 1200 || d < 1200

      at, turn = { 'north' => [[x0, y0], 0], 'south' => [[x1, y1], 180], 'east' => [[x0, y1], -90], 'west' => [[x1, y0], 90] }.fetch(wall)
      a = -turn.degrees # the doors in the room's own frame (x across, y in from the front)
      to_local = ->(px, py) { [(px - at[0]) * Math.cos(a) - (py - at[1]) * Math.sin(a), (px - at[0]) * Math.sin(a) + (py - at[1]) * Math.cos(a)].map(&:round) }
      local = near.map { |dx, dy| to_local.call(dx, dy) }
      win_local = windows.map { |bx, by, bz| [to_local.call(bx[0], by[0]), to_local.call(bx[1], by[1])].transpose.map(&:minmax).flatten + [(bz[0] - z0).round] } # [x0, x1, y0, y1, sill]
      beam_local = beams.map { |bx, by, bz| [to_local.call(bx[0], by[0]), to_local.call(bx[1], by[1])].transpose.map(&:minmax).flatten + [(bz[0] - z0).round] } # [x0, x1, y0, y1, underside]
      report = "#{near.size} door#{'s' unless near.size == 1}, #{windows.size} window#{'s' unless windows.size == 1}" \
               "#{glazed.empty? ? '' : " (#{glazed.join(', ')})"}, #{beams.size} beam#{'s' unless beams.size == 1}; back wall #{wall}; nothing of the structure is changed"
      [at[0], at[1], z0, w, d, [h, 2100.0].max, false, turn,
       { 'id' => r['id'], 'name' => r['name'], 'storey' => r['storey'], 'type' => gen_type(r), 'wall' => wall, 'rect' => [x0, y0, x1, y1], 'doors' => local,
         'windows' => win_local, 'beams' => beam_local, 'analysis' => report }]
    end

    # The house's own loose pieces standing in the space (furniture and styling; a kitchen's joinery, a bathroom's
    # fittings) moved to a hidden tag, never deleted: the generated room takes their place. Returns how many.
    def self.set_aside(model, space, type, z0, h)
      house = House.find(model) or return 0
      tags = ['AI Furniture', 'AI Styling'] + REPLACES.fetch(type, [])
      x0, y0, x1, y1 = space['rect']
      found = []
      each_piece(house.entities, house.transformation) do |e, tr|
        next false unless e.layer && tags.include?(e.layer.name)

        c = e.bounds.center.transform(tr)
        found << e if c.x.to_mm.between?(x0, x1) && c.y.to_mm.between?(y0, y1) && c.z.to_mm.between?(z0 - 50, z0 + h)
        true
      end
      tag = model.layers[REPLACED] || model.layers.add(REPLACED)
      tag.visible = false
      found.each { |e| e.layer = tag }
      found.size
    end

    # ---- actions (the command line, the MCP bridge) ----

    def self.spaces_action(_args, &done)
      list = spaces(Sketchup.active_model)
      done.call(true, list.empty? ? 'No project spaces here: build the house first' : "#{list.size} spaces: #{list.map { |s| s['name'] }.join(', ')}", 'spaces' => list)
    end

    # args: photo (a file the owner picked), space (id or name) or size [w, d, h], wall (auto|north|east|south|west), type.
    def self.generate_action(args, &done)
      return done.call(false, 'Already reading a room: wait for it to finish') if @busy

      model = Sketchup.active_model
      photo, = FurniMaker.checked(args['photo'], [1000, 1000, 1000])
      saved = spec_for(photo)
      skipped = @spec_skipped
      size = args['size'] # the specification's own room, unless a size was typed (the window always sends its default)
      size = saved['room_size'] if saved && saved['room_size'] && (size.nil? || size.to_a.map(&:to_s) == FurniMaker.size_text(SIZE))
      room = args['space'].to_s.empty? ? target(model, size || SIZE, args['selection'] == true) : space_target(model, args['space'], args['wall'] || 'auto')
      type = args['type'] || room[8]&.dig('type')
      raise ArgumentError, "type: one of #{(ANCHORS.keys).join(', ')}" if type && !ANCHORS.key?(type)

      @busy = true
      start(photo, type) do |res, job|
        @busy = false
        next done.call(false, "Reading the room: #{res['error']} (log: #{job})") unless res['ok']
        next done.call(false, 'The model changed while it was working: generate it again in this one') unless Sketchup.active_model.equal?(model)

        res = res.merge('notes' => [skipped] + Array(res['notes'])) if skipped
        @reading = res.merge('photo' => photo, 'room' => room)
        out = make(model, @reading)
        # The wall chosen for the room's back can leave it too shallow for its main piece (a bed needs 2.9 m in front of
        # the wall it stands against) where the room turned a quarter fits: with the wall left to ARCHITECT AI, the
        # other walls are tried before the room is refused. A wall the owner named is never changed.
        if !out[0] && out[1].to_s.include?('needs a room') && !args['space'].to_s.empty? && (args['wall'] || 'auto').to_s == 'auto'
          (WALLS - ['auto']).each do |wl|
            alt = begin
              space_target(model, args['space'], wl)
            rescue ArgumentError
              nil
            end
            next if alt.nil? || alt[7] == room[7]

            @reading = res.merge('photo' => photo, 'room' => alt)
            out = make(model, @reading)
            break if out[0]
          end
        end
        done.call(*out)
      end
    rescue StandardError => e
      @busy = false
      done.call(false, "#{e.class}: #{e.message}")
    end

    # "Change this or that": only the named finishes and pieces of the last room change, and it is rebuilt in place.
    # args: finishes {key => value} (any finish the reading holds: floor, rug_size, ceiling, bedding_colour ...);
    # drop [kinds to leave out]; set [{kind:, colour: [r, g, b]}] (a piece's colour).
    def self.change_action(args, &done)
      return done.call(false, 'Generate a room first') unless @reading
      return done.call(false, 'Already working: wait for it to finish') if @busy

      data = Marshal.load(Marshal.dump(@reading.reject { |k, _| k == 'designs' })).merge('designs' => @reading['designs'])
      changed = []
      (args['finishes'] || {}).each do |k, v|
        raise ArgumentError, "#{k}: not a finish of this room (#{data['finishes'].keys.join(', ')})" unless data['finishes'].key?(k.to_s) || %w[rug_size rug_pile ceiling_colour bedding_colour pendants niche_decor vase_style linear_light library_pieces floor_material wall_material feature_material].include?(k.to_s)

        data['finishes'][k.to_s] = v
        changed << "#{k} = #{v}"
      end
      Array(args['drop']).each do |kind|
        n = data['items'].size
        data['items'].reject! { |i| i['kind'] == kind.to_s }
        changed << "#{kind} left out" if data['items'].size < n
      end
      Array(args['set']).each do |c|
        data['items'].select { |i| i['kind'] == c['kind'].to_s }.each { |i| i['colour'] = c['colour'].map(&:to_i).first(3) } if c.is_a?(Hash) && c['colour'].is_a?(Array) && c['colour'].size == 3
        changed << "#{c['kind']} colour" if c.is_a?(Hash)
      end
      return done.call(false, 'Nothing to change: give finishes, drop or set') if changed.empty?

      ok, text, extra = make(Sketchup.active_model, data, replace: @group)
      done.call(ok, ok ? "Changed only #{changed.join('; ')}. #{text}" : text, extra)
    rescue StandardError => e
      done.call(false, "#{e.class}: #{e.message}")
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
        # a reopened window gets the last room back while it is still in this model, and hears if a reading is still running
        last = if @reading && @group&.valid? && @group.model.equal?(Sketchup.active_model)
                 { 'done' => true, 'items' => @reading['items'].map { |i| i.slice('kind', 'role') }, 'finishes' => @reading['finishes'],
                   'notes' => @reading['notes'], 'photo' => @reading['photo'], 'url' => AIStudio.file_url(@reading['photo']) }
               end
        reply(id, ready?, ready? ? 'Ready: the local vision model reads the room' : 'Needs the FurniMaker environment on A:',
              { 'size' => FurniMaker.size_text(SIZE), 'kinds' => KINDS, 'roles' => ROLES, 'spaces' => spaces(Sketchup.active_model), 'walls' => WALLS,
                'last' => last, 'busy' => @busy == true })
      when 'photo'
        path = UI.openpanel('Room photo', Models::DOWNLOADS.find { |dd| Dir.exist?(dd) }.to_s, 'Images|*.jpg;*.jpeg;*.png;*.webp;*.bmp||')
        url = path && "file:///#{URI::DEFAULT_PARSER.escape(path.tr('\\', '/'), %r{[^A-Za-z0-9\-._~/:]})}"
        path && path =~ FurniMaker::PHOTO ? reply(id, true, File.basename(path), { 'path' => path, 'url' => url }) : reply(id, false, 'No photo chosen')
      when 'generate' # the same path as the room_generator_generate action: one behaviour from the window and from the copilot
        return reply(id, false, 'Already reading a room: wait for it to finish') if @busy

        reply(id, true, 'Reading the room with the local vision model: its pieces, their places and its finishes (about 20-40 s)…', { 'done' => false })
        generate_action(a) { |ok, text, data = nil| reply(id, ok, text, (data || {}).merge('done' => true)) }
      when 'spaces'
        reply(id, true, '', { 'spaces' => spaces(Sketchup.active_model) })
      when 'design_reader'
        DesignReader.show
        reply(id, true, 'Design Reader opened')
      when 'asset_kinds'
        reply(id, true, '', { 'kinds' => Models::KINDS, 'advice' => Models::ADVICE })
      when 'asset_source' # Chaos Cosmos (V-Ray's own window), FurniMesh, 3D Warehouse, Architextures, AmbientCG, identic.ai
        reply(id, true, "Opened #{Models.open_source(a['source'].to_s, a['kind'].to_s)}")
      when 'asset_use' # every piece of the room the model library has a model for, taken from the library (rebuilt in place)
        have = Models.catalog(Sketchup.active_model).map { |m| m['kind'] }.uniq
        return reply(id, false, 'The model library has no models yet: place one from Chaos Cosmos, FurniMesh or 3D Warehouse, select it and add it') if have.empty?

        change_action('finishes' => { 'library_pieces' => have }) { |ok, text, data| reply(id, ok, "Library models for #{have.map { |k| k.tr('_', ' ') }.join(', ')}. #{text}", data || {}) }
      when 'asset_add' # the selected component (a Cosmos or Warehouse model) into the library under its kind
        Actions::PUBLIC.fetch('models_add').call('from' => 'selection', 'kind' => a['kind'].to_s) { |ok, text, data = nil| reply(id, ok, text, data || {}) }
      when 'render_compare' # the room rendered from the photo's viewpoint and measured against the photo
        PhotoMatch.run(Sketchup.active_model, a['photo'] || @reading&.dig('photo'), renderer: a['renderer'].to_s) { |ok, text, data| reply(id, ok, text, data) }
      when 'command_plan', 'command_run', 'command_attach', 'ai_providers' # the window's prompt line: the Command bar's own actions
        Actions::PUBLIC.fetch(msg['action']).call(a) do |ok, text, data = nil|
          if msg['action'] == 'command_plan' && ok && data.is_a?(Hash) && data['steps'].is_a?(Array) # mark the steps that change the model, as AI Studio does
            cat = Commander.catalog
            data = data.merge('steps' => data['steps'].map { |s| s.is_a?(Hash) ? s.merge('changes' => cat.dig(s['action'], 1) == true) : s })
          end
          reply(id, ok, text, data || {})
        end
      when 'rebuild'
        return reply(id, false, 'Generate a room first') unless @reading
        return reply(id, false, 'Already reading a room: wait for it to finish') if @busy

        reply(id, *make(Sketchup.active_model, edited(@reading, a['items']), replace: @group))
      else reply(id, false, "Unknown action #{msg['action']}")
      end
    rescue StandardError => e
      reply(id, false, "#{e.class}: #{e.message}")
    end

    # Builds a reading; [ok, text, data] for the window or an action.
    # SketchUp's own view of a generated room, as lit as SketchUp itself can show it: ambient occlusion (the soft shadow
    # where surfaces meet) and an environment for reflections (the extension's own image of a soft-lit room: metals and
    # glass mirror it). SketchUp does not compute lamp light: that is the renderer's picture.
    def self.light_view(model)
      ro = model.rendering_options
      { 'AmbientOcclusion' => true, 'AmbientOcclusionIntensity' => 0.9, 'AmbientOcclusionDistance' => 24.0 }.each { |k, v| ro[k] = v if ro.keys.include?(k) }
      hdr = File.join(__dir__, 'textures', 'soft_room.hdr')
      return unless model.respond_to?(:environments) && File.file?(hdr)

      env = model.environments.find { |e| e.name == 'ARCHITECT AI soft room' } || model.environments.add(hdr, 'ARCHITECT AI soft room')
      env.use_as_skydome = false
      env.use_for_reflections = true
      env.reflection_exposure = 0.45 # (at 1 polished bronze glows like a lamp)
      model.environments.current = env
    rescue StandardError => e
      Procedural.log(:warn, "light view: #{e.message}")
    end

    def self.make(model, data, replace: nil)
      g, facts = build(model, data, data['room'], data['photo'], File.basename(data['photo'], '.*'), replace: replace)
      light_view(model)
      PhotoMatch.viewpoint(model, g, inside: !data['room'][8].nil?) # the scene a render is compared with the photo from
      @group, @reading = g, data # kept only once it builds: a failed rebuild leaves the last good room and its list
      model.active_view.zoom(g)
      where = facts['space'] ? " in #{facts['space']}" : ''
      where += " (the room read first: #{data['room'][8]['analysis']})" if data['room'][8] && data['room'][8]['analysis']
      [true, "Built the #{data['room_type']}#{where} (#{FurniMaker.size_text(facts['room_mm']).join(' x ')}): #{facts['built'].map { |k| k.tr('_', ' ') }.join(', ')}." +
             (facts['skipped'].empty? ? '' : " Not built: #{facts['skipped'].join('; ')}.") + (facts['notes'].empty? ? '' : " Notes: #{facts['notes'].join('; ')}.") +
             (facts['set_aside'].to_i.positive? ? " #{facts['set_aside']} of the house's own pieces there moved to the hidden tag '#{REPLACED}'." : ''),
       { 'done' => true, 'items' => data['items'].map { |i| i.slice('kind', 'role') }, 'finishes' => data['finishes'], 'notes' => data['notes'] }]
    rescue StandardError => e
      [false, "Building the room failed: #{e.class}: #{e.message}", { 'done' => true }]
    end
  end
end
