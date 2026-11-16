# frozen_string_literal: true

require 'json'

module ArchitectAI
  # The floor plan screen: what each storey is (level, room height, false ceiling, slab, rooms and their areas), the
  # heights changed through the plan and the design, the plan tools that the engine really has (doors, windows, bays,
  # balconies, partitions, the stair type ...) and a view-only transparency of the walls and floors.
  # Every plan change goes the way a plan edit in words goes: the engine writes the next plan version (plan_edit.py,
  # checked against the planning rules), and that version is built in one undo step (House.plan_use). Nothing here
  # draws geometry of its own.
  module Floorplan
    FT = 304.8
    FT2 = 10.7639
    LIMITS = { 'room_height_mm' => [2400, 4500], 'slab_mm' => [100, 300], 'ceiling_min_mm' => 2400, 'ceiling_drop_mm' => [100, 600] }.freeze
    OPACITY_KEY = 'floorplan_opacity'
    NO_PLAN = 'This house was not drafted from a brief: it has no editable plan (draft one in Design)'
    MAX_FLOORS = 3
    SIDES = { 'n' => 'N', 'e' => 'E', 's' => 'S', 'w' => 'W' }.freeze
    STAIRS = { 'u' => 'U', 'straight' => 'straight', 'l' => 'L', 'spiral' => 'spiral' }.freeze

    # id, group, label, needs, optional, variants [id, label, why not (nil = it works)], why not (nil = it works)
    TOOLS = [
      ['wall_straight', 'Draw room', 'Straight wall', %w[room_id wall], %w[depth_mm width_mm door], [], nil],
      ['room_rect', 'Draw room', 'Rectangular room', %w[room_id wall depth_mm use], %w[width_mm door], [], nil],
      ['external_area', 'Draw room', 'External area', %w[room_id], %w[wall depth_mm width_mm], [['balcony', 'Balcony', nil]], nil],
      ['wall_move', 'Draw room', 'Move wall', %w[room_id wall offset_mm], [], [], nil],
      ['corner_cut', 'Draw room', 'Chamfered corner', %w[room_id], %w[corner size_mm], [], nil],
      ['door', 'Doors and windows', 'Door', %w[room_id wall], %w[offset_mm width_mm to_room_id],
       [['single', 'Single door', nil], ['double', 'Double door', nil], ['sliding', 'Sliding door', nil],
        ['unequal_double', 'Unequal double door', nil], ['frame', 'Door frame', nil]], nil],
      ['door_edit', 'Doors and windows', 'Edit door', %w[room_id], %w[to_room_id width_mm wall offset_mm],
       [['widen', 'Set width', nil], ['move', 'Move along wall', nil], ['remove', 'Remove', nil]], nil],
      ['window', 'Doors and windows', 'Window', %w[room_id], %w[wall offset_mm width_mm depth_mm sill_mm height_mm],
       [['linear', 'Window', nil], ['french', 'French window', nil], ['bay', 'Bay window', nil], ['curved', 'Curved bay window', nil]], nil],
      ['window_edit', 'Doors and windows', 'Edit window', %w[room_id], %w[wall width_mm offset_mm],
       [['resize', 'Set width', nil], ['move', 'Move along wall', nil], ['remove', 'Remove', nil]], nil],
      ['opening', 'Doors and windows', 'Opening', %w[room_id wall], %w[to_room_id offset_mm width_mm sill_mm height_mm],
       [['open_wall', 'Open two rooms into one', nil], ['door_opening', 'Door opening', nil],
        ['custom', 'Custom opening', nil], ['window_opening', 'Window opening', nil]], nil],
      ['column', 'Structures', 'Column', %w[room_id], %w[corner wall offset_mm size_mm grid_mm], [], nil],
      ['beam', 'Structures', 'Beam', %w[room_id wall], %w[offset_mm width_mm size_mm depth_mm],
       [['wall', 'Along a wall', nil], ['columns', 'Between columns', nil]], nil],
      ['staircase', 'Structures', 'Staircase', [], %w[floor confirm],
       [['u', 'U dogleg', nil], ['straight', 'Straight flight', nil], ['l', 'L with quarter landing', nil], ['spiral', 'Spiral', nil]], nil],
      ['flue', 'Structures', 'Flue', %w[room_id corner], %w[size_mm], [], nil],
      ['partition', 'Structures', 'Partition wall', %w[room_id wall], %w[to_room_id door],
       [['glass', 'Framed glass', nil], ['timber', 'Glazed timber', nil], ['slats', 'Slatted timber', nil], ['remove', 'Remove partition', nil]], nil],
      ['niche', 'Structures', 'Niche', %w[room_id wall], %w[offset_mm width_mm height_mm sill_mm depth_mm], [], nil]
    ].freeze

    def self.model = Sketchup.active_model

    def self.json_file(path)
      path && File.file?(path) ? JSON.parse(File.read(path, encoding: 'utf-8')) : nil
    rescue JSON::ParserError
      nil
    end

    # The drafted plan of the house (plan.json of its current version), nil when it was built from a drawing
    def self.bundle(house)
      folders = House.plan_folders(house)
      folders && json_file(File.join(folders[1], 'plan.json'))
    end

    def self.ft(mm) = mm && (mm / FT).round(2)

    def self.ft2(m2) = m2 && (m2 * FT2).round(1)

    # ---- floor_info ----------------------------------------------------------------------------------------------------
    # {house room id => [floor index in the plan, the plan key of the room]}: the plan room the built room stands in
    def self.plan_ids(bundle, rooms)
      out = {}
      return out unless bundle

      rooms.each do |r|
        k = bundle['floors'].index { |f| f['name'] == r['storey'] }
        o = Array(r['outline'])
        if k && !o.empty?
          ox, oy = bundle['floors'][k]['origin'] || [0, 0]
          cx = (o.map(&:first).min + o.map(&:first).max) / 2.0 - ox
          cy = (o.map(&:last).min + o.map(&:last).max) / 2.0 - oy
          key, = bundle['floors'][k]['plan']['rooms'].find { |_, v| cx.between?(v[3], v[5]) && cy.between?(v[4], v[6]) }
          out[r['id']] = [k, key] if key
        end
      end
      out
    end

    # The ceiling decision of a room (design_spec.room): its own, else its room type
    def self.ceiling_of(design, room)
      own = design.dig('rooms', room['id']) || {}
      own['ceiling'] || design.dig('room_types', own['type'] || room['type'], 'ceiling') || design.dig('room_types', 'room', 'ceiling') || { 'type' => 'flat' }
    end

    def self.drop_of(ceiling)
      case ceiling['type']
      when 'false' then ceiling['drop_mm'] || 100
      when 'cove' then ceiling['drop_mm'] || 220
      else 0
      end
    end

    # The stored opacity record; {} when it is missing, not JSON or not a record.
    def self.opacity_saved
      saved = JSON.parse(model.get_attribute(DICT, OPACITY_KEY, '{}').to_s)
      saved.is_a?(Hash) ? saved : {}
    rescue JSON::ParserError
      {}
    end

    def self.opacity_state
      saved = opacity_saved
      %w[walls_pct floors_pct].to_h { |k| [k, saved[k].is_a?(Numeric) ? saved[k] : 100] }
    end

    def self.info(house)
      base = { 'has_house' => !house.nil?, 'editable' => false, 'heights_scope' => 'house', 'limits' => LIMITS, 'opacity' => opacity_state,
               'storeys' => [], 'totals' => nil }
      return base unless house

      rooms = House.read(house, 'rooms', [])
      design = House.read(house, 'design', nil) || {}
      levels = House.read(house, 'storeys', [])
      levels = rooms.map { |r| r['storey'] }.uniq.map { |n| { 'name' => n } } if levels.empty? # a house built before storeys were stored
      slab = (json_file(house.get_attribute(DICT, 'profile_path')) || {})['slab_mm']
      plan = bundle(house)
      ids = plan_ids(plan, rooms)
      names = House.zones(house).to_h { |z| [z.get_attribute(DICT, 'room_id'), z.name.to_s] }
      storeys = levels.each_with_index.map do |lv, i|
        h = lv['top'] && (lv['top'] - lv['z']).round
        rows = rooms.select { |r| r['storey'] == lv['name'] }.map do |r|
          o = Array(r['outline'])
          c = ceiling_of(design, r)
          fk, key = ids[r['id']]
          pname = key && plan['floors'][fk]['plan']['rooms'][key][0]
          { 'id' => r['id'], 'name' => r['name'] || pname || names[r['id']] || r['type'].to_s.capitalize, 'type' => r['type'],
            'area_m2' => r['area_m2'], 'area_ft2' => ft2(r['area_m2']),
            'width_mm' => o.empty? ? nil : (o.map(&:first).max - o.map(&:first).min).round,
            'depth_mm' => o.empty? ? nil : (o.map(&:last).max - o.map(&:last).min).round,
            'ceiling_type' => c['type'], 'ceiling_mm' => h && c['type'] != 'flat' ? h - drop_of(c) : nil, 'plan_id' => key }
        end
        fl = plan && plan['floors'].find { |f| f['name'] == lv['name'] }
        built = fl && ((fl['plan']['W'] + 230) * (fl['plan']['D'] + 230) / 1e6).round(2) # centre lines + the 230 outer wall
        area = rows.sum { |r| r['area_m2'].to_f }.round(2)
        lows = rows.map { |r| r['ceiling_mm'] }.compact
        { 'index' => i, 'name' => lv['name'], 'level_mm' => lv['z']&.round, 'level_ft' => ft(lv['z']),
          'room_height_mm' => h, 'room_height_ft' => ft(h),
          'ceiling_mm' => lows.empty? ? nil : lows.max_by { |v| lows.count(v) }, # the false / cove ceiling most of its rooms have
          'slab_mm' => slab, 'total_height_mm' => h && slab && h + slab, 'total_height_ft' => h && slab && ft(h + slab),
          'rooms' => rows, 'interior_area_m2' => area, 'interior_area_ft2' => ft2(area),
          'built_up_m2' => built, 'built_up_ft2' => ft2(built) }
      end
      area = storeys.sum { |s| s['interior_area_m2'] }.round(2)
      built = storeys.all? { |s| s['built_up_m2'] } && !storeys.empty? ? storeys.sum { |s| s['built_up_m2'] }.round(2) : nil
      top = levels.last && levels.last['top']
      height = top && slab ? (top + slab - levels.first['z']).round : nil # ground floor level to the top of the roof slab
      base.merge('editable' => !plan.nil?, 'storeys' => storeys,
                 'totals' => { 'storeys' => storeys.size, 'rooms' => storeys.sum { |s| s['rooms'].size },
                               'interior_area_m2' => area, 'interior_area_ft2' => ft2(area),
                               'built_up_m2' => built, 'built_up_ft2' => ft2(built),
                               'building_height_mm' => height, 'building_height_ft' => ft(height) })
    end

    def self.floor_info(_args, &done)
      d = info(House.find)
      t = d['totals']
      text = d['has_house'] ? "#{t['storeys']} storeys, #{t['rooms']} rooms, #{t['interior_area_m2']} m2 interior" : 'No house in this model yet'
      done.call(true, text, d)
    end

    # ---- plan operations: the next plan version from the engine, then built in one undo step --------------------------
    def self.run_ops(house, ops, floor, label, &done)
      folders = House.plan_folders(house) or return done.call(false, NO_PLAN)
      Jobs.run('ai.plan_edit', { 'folder' => folders[1], 'ops' => ops, 'floor' => floor.to_i, 'text' => label }, label: label) do |ok, d|
        if !ok
          done.call(false, d)
        elsif d['applied'].empty?
          why = d['refused'].map { |r| r['why'] } + d['questions']
          done.call(false, why.empty? ? 'Nothing to change' : why.join('; '), 'refused' => d['refused'], 'questions' => d['questions'])
        else
          said = d['applied'].map { |a| a['done'] }
          checks = d['checks'] || []
          House.plan_use({ 'folder' => d['folder'], 'label' => label }) do |ok2, t2, d2|
            done.call(ok2, "#{said.join('; ')}. #{t2}",
                      (d2 || {}).merge('applied' => said, 'version' => d['version'], 'folder' => d['folder'],
                                       'checks_passed' => checks.count { |c| c['pass'] }, 'checks' => checks.size,
                                       'failing' => checks.reject { |c| c['pass'] }.map { |c| c['check'] }))
          end
        end
      end
    end

    # What the panel gets after a change: the build result, the QA summary of that build and the storeys as they now are
    def self.finish(ok, text, data, done)
      house = House.find
      qa = house ? House.read(house, 'validation', {})['summary'] : nil
      done.call(ok, text, (data.is_a?(Hash) ? data : {}).merge('validation' => qa, 'floor_info' => info(house)))
    end

    # ---- floor_set -----------------------------------------------------------------------------------------------------
    # The storey by its index (0, or the digits "1" as the panel may send them) or by its name; a name wins over digits.
    def self.storey_of(data, which)
      return data['storeys'].find { |s| s['index'] == which } if which.is_a?(Integer)

      text = which.to_s.strip
      data['storeys'].find { |s| s['name'].to_s.casecmp?(text) } ||
        (text.match?(/\A\d+\z/) ? data['storeys'].find { |s| s['index'] == text.to_i } : nil)
    end

    # A whole number from the arguments: nil when it is not given, :bad when it is not a finite number ("abc", 1e999).
    def self.num(value)
      return nil if value.nil? || value.to_s.strip.empty?

      f = Float(value)
      f.finite? ? f.round : :bad
    rescue ArgumentError, TypeError
      :bad
    end

    # The first of these arguments that is given but is not a number, or nil.
    def self.bad_number(args, keys) = keys.find { |k| num(args[k]) == :bad }

    # The design with a false ceiling `level` above the floor (or none, when it is the room height) in every room of
    # the storey; shafts and garages keep their soffit
    def self.with_ceiling(house, storey, level, height)
      design = JSON.parse(JSON.generate(House.read(house, 'design', nil) || {}))
      design['rooms'] ||= {}
      House.read(house, 'rooms', []).each do |r|
        if r['storey'] == storey && !%w[shaft garage].include?(r['type'])
          own = (design['rooms'][r['id']] ||= {})
          own['ceiling'] = level >= height ? { 'type' => 'flat' } : { 'type' => 'false', 'drop_mm' => height - level }
          own['sources']['ceiling'] = 'user' if own['sources'].is_a?(Hash)
        end
      end
      design
    end

    def self.floor_set(args, &done)
      house = House.find or return done.call(false, 'Build the house first')
      data = info(house)
      st = storey_of(data, args['storey'].nil? ? 0 : args['storey']) or return done.call(false, "No storey #{args['storey']} in this house")
      bad = bad_number(args, %w[room_height_mm slab_mm ceiling_mm])
      return done.call(false, "#{bad}: a number is needed") if bad

      h, s, c = num(args['room_height_mm']), num(args['slab_mm']), num(args['ceiling_mm'])
      return done.call(false, 'Give room_height_mm, slab_mm or ceiling_mm') unless h || s || c
      return done.call(false, "A #{h} mm room height is outside 2400 to 4500 mm") if h && !h.between?(2400, 4500)
      return done.call(false, "A #{s} mm slab is outside 100 to 300 mm") if s && !s.between?(100, 300)

      h = nil if h == st['room_height_mm']
      s = nil if s == st['slab_mm']
      height = h || st['room_height_mm']
      if c
        return done.call(false, 'The room height of this house is not known: build it again first') unless height
        return done.call(false, "A #{c} mm ceiling is under 2400 mm") if c < 2400
        unless c >= height || (height - c).between?(100, 600)
          return done.call(false, "A false ceiling hangs 100 to 600 mm below the slab: #{height - 600} to #{height - 100} mm here " \
                                  "(or #{height} mm for none)")
        end
      end
      return done.call(true, 'Nothing to change: the storey already has these heights', 'floor_info' => data) unless h || s || c
      if (h || s) && !data['editable']
        return done.call(false, "#{NO_PLAN}. Its room height and slab come from the drawing profile and cannot be changed here",
                         'missing' => 'room height and slab of a house built from a drawing (no plan.json to edit)')
      end

      ceiling = lambda do |said|
        now = House.find
        label = c >= height ? "No false ceiling on #{st['name']}" : "False ceiling #{c} mm on #{st['name']}"
        House.rebuild_all(now, with_ceiling(now, st['name'], c, height), label) do |ok, text, d|
          finish(ok, (said + [text]).join('. '), d, done)
        end
      end
      if h || s
        label = "Heights: #{[h && "room #{h} mm", s && "slab #{s} mm"].compact.join(', ')}"
        run_ops(house, [{ 'op' => 'heights', 'room_height' => h, 'slab' => s }.compact], 0, label) do |ok, text, d|
          if ok && c
            ceiling.call([text])
          else
            finish(ok, text, d, done)
          end
        end
      else
        ceiling.call([])
      end
    end

    # ---- floor_add -----------------------------------------------------------------------------------------------------
    def self.floor_add(args, &done)
      where = args['where'].to_s
      return done.call(false, 'where: above or below') unless %w[above below].include?(where)

      if where == 'below'
        return done.call(false, 'A floor below the ground floor (a basement or stilt parking) is not built: the engine puts every plan on the ground slab',
                         'available' => false, 'where' => where)
      end
      house = House.find or return done.call(false, 'Build the house first')
      plan = bundle(house) or return done.call(false, NO_PLAN)
      redraft(plan, args, 'A floor above', &done)
    end

    # ---- floor_opacity: model alpha --------------------------------------------------------------------------------------
    def self.kind_of(ent)
      cat = ent.get_attribute(DICT, 'category').to_s
      if cat.start_with?('Wall')
        'walls'
      elsif cat.start_with?('Floor finish', 'Slab') || (ent.layer && ent.layer.name == 'AI Floor finishes')
        'floors'
      end
    end

    # The materials on the wall parts ('walls'), on the floor parts (finishes and slabs, 'floors') and on everything
    # else ('other') under these entities
    def self.materials(entities, kind, out, seen)
      entities.each do |e|
        if e.is_a?(Sketchup::Face)
          [e.material, e.back_material].compact.each { |m| out[kind || 'other'] << m }
        elsif e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance)
          k = kind || kind_of(e)
          out[k || 'other'] << e.material if e.material
          unless seen.key?([e.definition, k])
            seen[[e.definition, k]] = true
            materials(e.definition.entities, k, out, seen)
          end
        end
      end
      out
    end

    def self.floor_opacity(args, &done)
      House.find or return done.call(false, 'Build the house first')
      bad = bad_number(args, %w[walls_pct floors_pct])
      return done.call(false, "#{bad}: a number is needed") if bad

      saved = opacity_saved
      alpha = saved['alpha'].is_a?(Hash) ? saved['alpha'] : {} # material name => its alpha before the first change
      reset = args['reset'] == true
      before = opacity_state
      pct = %w[walls floors].to_h { |k| [k, reset ? 100 : (num(args["#{k}_pct"]) || before["#{k}_pct"]).clamp(0, 100)] }
      # Only a material that wall parts alone, or floor parts alone, carry is changed. One that furniture, the other
      # kind or anything else in the model also carries is left as it is (and counted), so nothing else turns
      # transparent and no material is written twice.
      used = materials(model.entities, nil, { 'walls' => [], 'floors' => [], 'other' => [] }, {})
      mats = { 'walls' => used['walls'].uniq - used['floors'] - used['other'], 'floors' => used['floors'].uniq - used['walls'] - used['other'] }
      shared = (used['walls'] | used['floors']).size - mats['walls'].size - mats['floors'].size
      opaque = pct.values.all?(100)
      Builder.operation(model, 'wall and floor opacity') do
        names = (mats['walls'] + mats['floors']).map(&:name)
        (alpha.keys - names).each do |name| # changed earlier, shared (or gone) now: back to its own alpha, no longer kept
          a = alpha.delete(name)
          model.materials[name].alpha = a if model.materials[name] && a.is_a?(Numeric)
        end
        %w[walls floors].each do |k|
          mats[k].each do |m|
            alpha[m.name] = m.alpha unless alpha[m.name].is_a?(Numeric)
            m.alpha = alpha[m.name] * pct[k] / 100.0
          end
        end
        if opaque
          dict = model.attribute_dictionary(DICT)
          dict.delete_key(OPACITY_KEY) if dict
        else
          model.set_attribute(DICT, OPACITY_KEY, JSON.generate('alpha' => alpha, 'walls_pct' => pct['walls'], 'floors_pct' => pct['floors']))
        end
      end
      model.active_view.invalidate
      text = if opaque then 'Walls and floors are opaque again'
             else "Walls #{pct['walls']}%, floors #{pct['floors']}% opaque. This changes the materials of the model: it stays in the saved model until Reset"
             end
      text += "; #{shared} material(s) shared with other parts were left as they are" if shared.positive?
      done.call(true, text, 'walls_pct' => pct['walls'], 'floors_pct' => pct['floors'], 'skipped_shared' => shared, 'persists' => !opaque,
                            'materials' => { 'walls' => mats['walls'].size, 'floors' => mats['floors'].size })
    end

    # ---- plan_tools ----------------------------------------------------------------------------------------------------
    def self.tools(house)
      plan = house && bundle(house)
      TOOLS.map do |id, group, label, needs, optional, variants, why|
        vs = variants.map { |v, l, w| { 'id' => v, 'label' => l, 'available' => w.nil? && why.nil?, 'why_not' => w || why } }
        { 'id' => id, 'group' => group, 'label' => label, 'variants' => vs, 'needs' => needs, 'optional' => optional,
          'available' => why.nil?, 'why_not' => why }
      end
    end

    def self.plan_tools(_args, &done)
      house = House.find
      editable = !house.nil? && !House.plan_folders(house).nil?
      list = tools(house)
      n = list.count { |t| t['available'] }
      done.call(true, "#{n} plan tools work, #{list.size - n} are not built yet",
                'tools' => list, 'groups' => ['Draw room', 'Doors and windows', 'Structures'], 'has_house' => !house.nil?,
                'editable' => editable, 'why_not_editable' => editable ? nil : (house ? NO_PLAN : 'Build the house first'))
    end

    # ---- plan_tool_apply -----------------------------------------------------------------------------------------------
    # The plan operation of a tool (plan_edit.py _apply), or a String saying what is wrong with the request.
    # a: room, to (plan keys), side, offset, width, depth, size, corner, door, sill, height, grid, use
    def self.operation(tool, variant, a)
      case tool
      when 'door'
        return door_style(variant, a) if %w[sliding unequal_double frame].include?(variant)

        w = a['width'] || (variant == 'double' ? 1500 : 900)
        return 'A single door is 700 to 1250 mm wide' if variant != 'double' && !w.between?(700, 1250)
        return 'A double door is 1300 to 1800 mm wide' if variant == 'double' && !w.between?(1300, 1800)

        { 'op' => 'door', 'action' => 'add', 'room' => a['room'], 'side' => a['side'], 'to' => a['to'], 'offset' => a['offset'], 'width' => w }
      when 'door_edit'
        return 'Set width needs width_mm' if variant == 'widen' && !a['width']
        return 'Move needs wall (the direction) and offset_mm (how far)' if variant == 'move' && !(a['side'] && a['offset'])

        { 'op' => 'door', 'action' => variant, 'room' => a['room'], 'to' => a['to'], 'width' => a['width'],
          'side' => variant == 'move' ? a['side'] : nil, 'by' => variant == 'move' ? a['offset'] : nil }
      when 'window'
        if variant == 'linear'
          { 'op' => 'window', 'action' => 'add', 'room' => a['room'], 'side' => a['side'], 'width' => a['width'], 'offset' => a['offset'] }
        elsif variant == 'french'
          { 'op' => 'wstyle', 'style' => 'french', 'room' => a['room'], 'side' => a['side'], 'width' => a['width'], 'offset' => a['offset'],
            'sill' => a['sill'], 'height' => a['height'] }
        else
          { 'op' => 'bay', 'room' => a['room'], 'side' => a['side'], 'depth' => a['depth'], 'length' => a['width'],
            'shape' => variant == 'curved' ? 'curved' : 'angled' }
        end
      when 'window_edit'
        { 'op' => 'window', 'action' => variant, 'room' => a['room'], 'side' => a['side'], 'width' => a['width'], 'offset' => a['offset'] }
      when 'opening'
        case variant
        when 'door_opening'
          { 'op' => 'cut', 'kind' => 'door', 'room' => a['room'], 'side' => a['side'], 'to' => a['to'], 'offset' => a['offset'], 'width' => a['width'] }
        when 'window_opening', 'custom'
          return 'A custom opening needs height_mm (and sill_mm if it does not start at 900 mm)' if variant == 'custom' && !a['height']

          { 'op' => 'cut', 'kind' => variant == 'custom' ? 'custom' : 'window', 'room' => a['room'], 'side' => a['side'],
            'offset' => a['offset'], 'width' => a['width'], 'sill' => a['sill'], 'height' => a['height'] }
        else
          { 'op' => 'open', 'room' => a['room'], 'side' => a['side'], 'to' => a['to'] }
        end
      when 'external_area'
        { 'op' => 'balcony', 'room' => a['room'], 'side' => a['side'], 'depth' => a['depth'], 'length' => a['width'] }
      when 'wall_move'
        { 'op' => 'wall', 'room' => a['room'], 'side' => a['side'], 'by' => a['offset'] }
      when 'corner_cut'
        { 'op' => 'chamfer', 'room' => a['room'], 'corner' => a['corner'], 'size' => a['size'] }
      when 'staircase'
        { 'op' => 'stair', 'type' => STAIRS[variant] }
      when 'partition'
        spec = variant == 'remove' ? nil : { 'type' => variant, 'door' => a['door'] }.compact
        { 'op' => 'partition', 'room' => a['room'], 'side' => a['side'], 'to' => a['to'], 'spec' => spec }
      when 'column'
        return 'Column needs a corner, or a wall and offset_mm (a distance along it)' unless a['corner'] || (a['side'] && a['offset'])

        { 'op' => 'column', 'room' => a['room'], 'corner' => a['corner'], 'side' => a['corner'] ? nil : a['side'], 'offset' => a['offset'],
          'size' => a['size'], 'grid' => a['grid'] }
      when 'beam'
        { 'op' => 'beam', 'room' => a['room'], 'side' => a['side'], 'offset' => a['offset'], 'length' => a['width'], 'size' => a['size'],
          'depth' => a['depth'], 'between' => variant == 'columns' }
      when 'niche'
        { 'op' => 'niche', 'room' => a['room'], 'side' => a['side'], 'offset' => a['offset'], 'width' => a['width'], 'height' => a['height'],
          'sill' => a['sill'], 'depth' => a['depth'] }
      when 'flue'
        { 'op' => 'flue', 'room' => a['room'], 'corner' => a['corner'], 'size' => a['size'] }
      when 'wall_straight', 'room_rect'
        { 'op' => 'split', 'room' => a['room'], 'side' => a['side'], 'at' => a['depth'], 'kind' => a['use'], 'width' => a['width'],
          'door' => { 'sliding' => 'sliding', 'open' => 'none' }[a['door']] || 'hinged' }
      end
    end

    # The sliding door, the unequal double door and the door frame: a door (or a doorway) with its style
    def self.door_style(variant, a)
      base = { 'room' => a['room'], 'side' => a['side'], 'to' => a['to'], 'offset' => a['offset'], 'width' => a['width'] }
      return base.merge('op' => 'cut', 'kind' => 'frame') if variant == 'frame'

      base.merge('op' => 'dstyle', 'style' => variant == 'sliding' ? 'sliding' : 'unequal')
    end

    # A stair needs another storey. The planner places the stair core, the stacked walls and the slab opening for all floors
    # together, so the plan is drafted again from the same brief with one more floor (replacing the house, one undo step).
    # It is done only after the owner confirms (confirm = yes); the plan edits made since the draft are lost.
    def self.redraft(plan, args, why, &done)
      brief = plan['brief']
      return done.call(false, 'This plan keeps no brief to draft it again from: draft a new plan in Design with more floors') unless brief.is_a?(Hash)

      floors = brief['floors'].to_i
      floors = plan['floors'].size if floors < 1
      return done.call(false, "The house has #{floors} floors already (#{MAX_FLOORS} is the most the planner drafts)") if floors >= MAX_FLOORS

      unless args['confirm'].to_s.strip.downcase.start_with?('y')
        text = "#{why} needs another storey. This drafts the whole plan again from the same brief with #{floors + 1} floors: the planner places the " \
               'stair core, stacked walls and slab opening for all floors together. Edits made to this plan since the draft are replaced ' \
               '(one undo step brings them back). Nothing changes until you confirm.'
        return done.call(false, text, 'needs' => ['confirm'], 'redraft' => true, 'floors_now' => floors, 'floors_then' => floors + 1)
      end
      House.from_brief('brief' => brief.merge('floors' => floors + 1)) do |ok, text, d|
        d = d.is_a?(Hash) ? d.merge('redrafted' => true, 'floors' => floors + 1) : d
        finish(ok, ok ? "Drafted again with #{floors + 1} floors. #{text}" : text, d, done)
      end
    end

    def self.plan_tool_apply(args, &done)
      house = House.find or return done.call(false, 'Build the house first')
      plan = bundle(house) or return done.call(false, NO_PLAN)
      tool = tools(house).find { |t| t['id'] == args['tool'].to_s } or return done.call(false, "No plan tool #{args['tool']}")
      return done.call(false, "#{tool['label']}: #{tool['why_not']}", 'available' => false) unless tool['available']

      variant = args['variant'].to_s.empty? ? tool['variants'].dig(0, 'id') : args['variant'].to_s
      v = tool['variants'].find { |x| x['id'] == variant }
      return done.call(false, "#{tool['label']} has no variant #{variant}: use #{tool['variants'].map { |x| x['id'] }.join(', ')}") if !tool['variants'].empty? && v.nil?
      return done.call(false, "#{v['label']}: #{v['why_not']}", 'available' => false) if v && !v['available']

      if tool['id'] == 'staircase' && !plan['stair'] # one floor: a stair means a storey above, so the plan is drafted again
        return redraft(plan, args, 'A stair', &done)
      end

      missing = tool['needs'].select { |k| args[k].nil? || args[k].to_s.strip.empty? }
      return done.call(false, "#{tool['label']} needs: #{missing.join(', ')}", 'needs' => tool['needs']) unless missing.empty?

      side = args['wall'].nil? ? nil : SIDES[args['wall'].to_s.strip.downcase[0]]
      return done.call(false, 'wall: n, e, s or w') if args['wall'] && side.nil?

      ids = plan_ids(plan, House.read(house, 'rooms', []))
      floor = (args['floor'] || 0).to_i.clamp(0, plan['floors'].size - 1)
      keys = {}
      %w[room_id to_room_id].each do |k|
        id = args[k].to_s
        unless id.empty?
          fk, key = ids[id]
          fk, key = floor, id if key.nil? && plan['floors'][floor]['plan']['rooms'].key?(id) # the plan key itself
          return done.call(false, "No room #{id} in the plan of this house") unless key

          floor = fk if k == 'room_id'
          return done.call(false, "#{id} is on another floor") if fk != floor

          keys[k] = key
        end
      end
      corner = args['corner'].to_s.upcase
      return done.call(false, 'corner: ne, nw, se or sw') unless corner.empty? || %w[NE NW SE SW].include?(corner)

      bad = bad_number(args, %w[offset_mm width_mm depth_mm size_mm sill_mm height_mm grid_mm])
      return done.call(false, "#{bad}: a number is needed") if bad

      a = { 'room' => keys['room_id'], 'to' => keys['to_room_id'], 'side' => side, 'offset' => num(args['offset_mm']),
            'width' => num(args['width_mm']), 'depth' => num(args['depth_mm']), 'size' => num(args['size_mm']),
            'sill' => num(args['sill_mm']), 'height' => num(args['height_mm']), 'grid' => num(args['grid_mm']),
            'use' => args['use'].to_s.strip.downcase.then { |u| u.empty? ? nil : u },
            'corner' => corner.empty? ? nil : corner, 'door' => %w[hinged sliding open].include?(args['door'].to_s) ? args['door'].to_s : nil }
      op = operation(tool['id'], variant, a)
      return done.call(false, op) if op.is_a?(String)

      label = "Plan tool: #{tool['label']}#{v ? " (#{v['label']})" : ''}"
      run_ops(house, [op.compact], floor, label) { |ok, text, d| finish(ok, text, d, done) }
    end
  end

  module Actions
    def self.floor_info(args, &done) = guard(done) { Floorplan.floor_info(args, &done) }
    def self.floor_set(args, &done) = guard(done) { Floorplan.floor_set(args, &done) }
    def self.floor_add(args, &done) = guard(done) { Floorplan.floor_add(args, &done) }
    def self.floor_opacity(args, &done) = guard(done) { Floorplan.floor_opacity(args, &done) }
    def self.plan_tools(args, &done) = guard(done) { Floorplan.plan_tools(args, &done) }
    def self.plan_tool_apply(args, &done) = guard(done) { Floorplan.plan_tool_apply(args, &done) }
  end
end
