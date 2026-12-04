# Architect AI Procedural Design Engine - the engine as allow-listed tools for Claude (P8 of the master command).
# Claude never sends code. Each tool is one fixed engine function with a JSON schema; every argument is typed and
# range-checked here (the trust boundary) and unknown arguments are refused. Every model change is one undo step.
# The MCP bridge (../mcp.rb) lists these beside the ARCHITECT AI actions and dispatches proc_* calls to `call`.
module ArchitectAI
  module Procedural
    module Tools
      module_function

      def num(min, max, default, desc) = { 'type' => 'number', 'minimum' => min, 'maximum' => max, 'default' => default, 'description' => desc }
      def int(min, max, default, desc) = { 'type' => 'integer', 'minimum' => min, 'maximum' => max, 'default' => default, 'description' => desc }
      def enum(values, default, desc) = { 'type' => 'string', 'enum' => values, 'default' => default, 'description' => desc }
      def bool(default, desc) = { 'type' => 'boolean', 'default' => default, 'description' => desc }

      RGB = { 'type' => 'array', 'minItems' => 3, 'maxItems' => 3, 'items' => { 'type' => 'integer', 'minimum' => 0, 'maximum' => 255 },
              'description' => 'colour as [r, g, b]' }.freeze
      POINT = { 'type' => 'array', 'minItems' => 3, 'maxItems' => 3, 'items' => { 'type' => 'number', 'minimum' => -100_000, 'maximum' => 100_000 } }.freeze
      SITE_POINT = { 'type' => 'array', 'minItems' => 3, 'maxItems' => 3, 'items' => { 'type' => 'number', 'minimum' => -10_000_000, 'maximum' => 10_000_000 } }.freeze # a site runs to kilometres
      PLACE = { 'x' => num(-100_000, 100_000, 0, 'position, mm'), 'y' => num(-100_000, 100_000, 0, 'position, mm'),
                'z' => num(-100_000, 100_000, 0, 'position (base), mm'),
                'rotate' => { 'type' => 'integer', 'enum' => [0, 90, 180, 270], 'default' => 0, 'description' => 'turn about the vertical axis, degrees' } }.freeze
      NAME = { 'type' => 'string', 'maxLength' => 60, 'description' => 'name of the new group' }.freeze

      # name => [description, changes the model?, argument schema]
      SPEC = {
        'proc_cabinet' => ['Procedural engine: a construction-grade cabinet (18 mm carcass, 6 mm back in a groove, recessed plinth, shelves, ' \
                           'drawers on runners, shutters on cup hinges, bar handles, cut list). Doors and drawers open on click.', true,
                           { 'width' => num(300, 4000, 1200, 'overall width, mm'), 'height' => num(300, 2800, 2100, 'overall height, mm'),
                             'depth' => num(250, 800, 600, 'carcass depth, mm'), 'plinth' => num(0, 200, 100, 'plinth height, mm'),
                             'bays' => int(1, 6, 2, 'equal bays side by side'), 'doors' => int(0, 2, 2, 'shutters per bay'),
                             'shelves' => int(0, 8, 3, 'adjustable shelves per bay'), 'drawers' => int(0, 4, 0, '200 mm drawers per bay, at the bottom'),
                             'style' => enum(%w[flat fluted glass], 'flat', 'shutter style'), 'name' => NAME }.merge(PLACE)],
        'proc_shape' => ['Procedural engine: a solid primitive - rounded box, superellipsoid (cushion, pebble, pouf), torus or cylinder; ' \
                         'positioned by its base centre', true,
                         { 'kind' => enum(%w[rounded_box superellipsoid torus cylinder], 'rounded_box', 'primitive'),
                           'width' => num(10, 10_000, 600, 'mm'), 'depth' => num(10, 10_000, 600, 'mm'), 'height' => num(10, 10_000, 400, 'mm'),
                           'radius' => num(1, 2000, 30, 'corner radius (rounded box) or tube radius (torus), mm'),
                           'roundness' => num(0.05, 1.0, 0.3, 'superellipsoid exponent: 0.05 boxy .. 1 round'),
                           'color' => RGB, 'name' => NAME }.merge(PLACE)],
        'proc_pattern' => ['Procedural engine: a pattern - herringbone floor (whole planks), fluted panel, slat screen or coffered ceiling', true,
                           { 'kind' => enum(%w[herringbone fluted_panel slat_screen coffered_ceiling], 'herringbone', 'pattern'),
                             'width' => num(100, 20_000, 2400, 'mm (x)'), 'length' => num(100, 20_000, 2400, 'mm: floor/ceiling depth (y) or panel height'),
                             'plank_len' => num(200, 1500, 600, 'herringbone plank length, mm'), 'plank_wid' => num(40, 250, 100, 'herringbone plank width, mm'),
                             'pitch' => num(15, 100, 30, 'flute pitch, mm'), 'slat' => num(15, 150, 40, 'slat width, mm'), 'gap' => num(5, 200, 30, 'slat gap, mm'),
                             'cells_x' => int(1, 12, 3, 'coffers across'), 'cells_y' => int(1, 12, 3, 'coffers along'),
                             'color' => RGB, 'name' => NAME }.merge(PLACE)],
        'proc_moulding' => ['Procedural engine: a moulding (cornice, skirting, dado) swept along points with mitred corners', true,
                            { 'profile' => enum(Patterns::PROFILES.keys, 'skirting_ogee', 'profile'),
                              'points' => { 'type' => 'array', 'minItems' => 2, 'maxItems' => 64, 'items' => POINT, 'description' => 'the run, [[x, y, z], ...] mm' },
                              'closed' => { 'type' => 'boolean', 'default' => false, 'description' => 'join the last point to the first' },
                              'color' => RGB, 'name' => NAME }],
        'proc_stair' => ['Procedural engine: a stair - straight flight (treads with nosing, risers, stringers, optional railing) or spiral ' \
                         'round a column; risers kept at or under max_riser; reports riser, going, 2R+G, headroom', true,
                         { 'kind' => enum(%w[straight spiral], 'straight', 'stair type'), 'rise' => num(300, 6000, 3000, 'floor to floor, mm'),
                           'width' => num(600, 2000, 1000, 'straight flight width, mm'), 'going' => num(220, 350, 270, 'straight flight going, mm'),
                           'max_riser' => num(150, 200, 175, 'largest allowed riser, mm'), 'radius' => num(600, 1500, 900, 'spiral radius, mm'),
                           'rotation' => num(180, 720, 360, 'spiral turn, degrees'), 'railing' => { 'type' => 'boolean', 'default' => true, 'description' => 'railing on a straight flight' } }.merge(PLACE)],
        'proc_opening' => ['Procedural engine: a door (lining, architraves both faces, 40 mm leaf on three hinges, lever; opens on click) or a ' \
                           'window (aluminium frame, mullions and transoms, 6 mm glass, sill board) for a wall whose room face is at y', true,
                           { 'kind' => enum(%w[door window], 'door', 'opening type'), 'width' => num(400, 3000, 900, 'clear width, mm'),
                             'height' => num(300, 3000, 2100, 'clear height, mm'), 'sill' => num(0, 1500, 900, 'window sill height, mm'),
                             'wall_t' => num(75, 450, 230, 'wall thickness, mm'), 'panes_x' => int(1, 6, 2, 'window lights across'),
                             'panes_y' => int(1, 4, 1, 'window lights up') }.merge(PLACE)],
        'proc_furniture' => ['Procedural engine: a furniture piece built from named parts with their construction record - dining table, ' \
                             'dining chair or sofa; reports the ergonomic numbers (heights, seat depth, knee clearance)', true,
                             { 'kind' => enum(%w[dining_table dining_chair sofa], 'dining_table', 'piece'), 'length' => num(900, 3600, 1800, 'table length, mm'),
                               'width' => num(600, 1400, 900, 'table width, mm'), 'height' => num(700, 780, 750, 'table height, mm'),
                               'seats' => int(1, 5, 3, 'sofa seats') }.merge(PLACE)],
        'proc_kitchen' => ['Procedural engine: a modular kitchen from a brief - straight or L-shaped runs of construction-grade units ' \
                           '(blind corner, hob, sink, drawer, base and tall pantry units; wall units, a chimney unit whose shutters hide ' \
                           'the hood flue and duct, a bridge over the fridge), quartz worktop with sink and hob cut-outs, undermount ' \
                           'sink, tap, gas hob, chimney hood, splashback, LED strips. Standard widths fill the runs. Reports the units and ' \
                           'the planning checks (work triangle, landings, hood and wall-unit clearances). The corner (or left end) is at ' \
                           'x, y: run a goes +x along a back wall with fronts facing -y, run b goes -y along the side wall', true,
                           { 'layout' => enum(%w[l_shape straight], 'l_shape', 'run arrangement'),
                             'run_a' => num(2400, 7000, 3900, 'back-wall run from the corner (L) or the left end, mm'),
                             'run_b' => num(1500, 5000, 2600, 'L only: side-wall run from the corner, mm'),
                             'sink_run' => enum(%w[b a], 'b', 'L only: the run carrying the sink (a straight kitchen has it on a)'),
                             'tall_unit' => bool(true, 'tall pantry unit at the end of run a'), 'fridge' => bool(true, '750 space for a refrigerator'),
                             'wall_units' => bool(true, 'wall units, chimney unit and bridge over run a; floating shelves over run b'),
                             'worktop_height' => num(850, 900, 860, 'mm'), 'style' => enum(Kitchen::STYLES.keys, 'olive_oak', 'finish set'),
                             'name' => NAME }.merge(PLACE)],
        'proc_fence' => ['Procedural engine: a railing or fence along a run - balustrade (steel newels, bottom rail, round balusters, handrail), timber ' \
                         'picket fence (capped posts, two rails, pointed pickets), glass railing (steel posts, 12 mm panels with clamps, steel filler ' \
                         'plates in slots too narrow for glass, top rail) or masonry boundary wall (concrete footing, foundation wall, 230 wall, 350 ' \
                         'piers with caps, coping). The run is points, or the selected edges when points are left out. Spacing is the largest ' \
                         'post, newel or pier spacing; balusters and pickets are spaced in between (newels are counted apart from balusters). A gate (gate_at above 0) gets framed leaves in the fence style with hinges and a ' \
                         'latch, hung between two gate posts on a straight stretch. Reports length, posts, gaps and quantities', true,
                         { 'style' => enum(Site::FENCE.keys, 'picket', 'kind of railing or fence'),
                           'height' => num(0, 3000, 0, 'height above the run, 600 - 3000 mm (0: the style default - 1000 railings, 1200 picket, 1800 wall)'),
                           'spacing' => num(0, 4000, 0, 'largest post or pier spacing, 500 - 4000 mm (0: the style default)'),
                           'points' => { 'type' => 'array', 'minItems' => 2, 'maxItems' => 500, 'items' => SITE_POINT, 'description' => 'the run, [[x, y, z], ...] mm; left out: the selected edges' },
                           'closed' => bool(false, 'join the last point to the first (points only; a selected loop is closed by itself)'),
                           'gate_at' => num(0, 10_000_000, 0, 'a gate centred this far along the run from its first point, measured in plan, mm (0: no gate)'),
                           'gate_width' => num(600, 5000, 1000, 'clear opening of the gate between its posts, mm (two leaves past 1800)'),
                           'name' => NAME }],
        'proc_road' => ['Procedural engine: a road along a run - carriageway (edges at the run, 2.5 % camber to the crown), half-battered kerbs both ' \
                        'sides, footpaths falling 1 in 40 to the kerbs, a dashed centre line and edge lines, mitred at corners (draw tight corners as arcs). The run is points, or the selected edges when points ' \
                        'are left out. Reports length and areas for the BOQ', true,
                        { 'width' => num(2500, 30_000, 7000, 'carriageway width, mm (7000: two lanes)'),
                          'footpath' => num(0, 5000, 1500, 'each footpath, mm (0: none)'), 'kerb' => bool(true, '150 x 150 kerbs both sides'),
                          'markings' => bool(true, 'dashed centre line'), 'depth' => num(50, 600, 200, 'pavement depth below the surface, mm'),
                          'points' => { 'type' => 'array', 'minItems' => 2, 'maxItems' => 500, 'items' => SITE_POINT, 'description' => 'the run, [[x, y, z], ...] mm; left out: the selected edges' },
                          'closed' => bool(false, 'join the last point to the first (points only)'), 'name' => NAME }],
        'proc_cut_list' => ['Procedural engine: cut list of the selected cabinet - every part with board, thickness, size and edge banding, and board totals', false, {}],
        'proc_check' => ['Procedural engine: solid check of the selection - closed (manifold), volume and size of each selected group', false, {}]
      }.freeze

      def list = SPEC.transform_values { |d, w, s| [d, w, { 'type' => 'object', 'properties' => s, 'additionalProperties' => false }] }

      # [ok, text, data]; never raises: a refused or failed call is a tool error, the model is left as it was
      def call(name, args, model = Sketchup.active_model)
        spec = SPEC[name] or return [false, "unknown tool #{name}", nil]
        a = validate(spec[2], args.is_a?(Hash) ? args : {})
        send("t_#{name.delete_prefix('proc_')}", a, model)
      rescue ArgumentError => e
        [false, "refused: #{e.message}", nil]
      rescue StandardError => e
        [false, "failed (nothing changed): #{e.class}: #{e.message}", nil]
      end

      def validate(props, args)
        extra = args.keys.map(&:to_s) - props.keys
        raise ArgumentError, "unknown argument(s): #{extra.join(', ')}" if extra.any?
        props.to_h do |k, s|
          v = args.key?(k) ? args[k] : args.fetch(k.to_sym, s['default'])
          [k, v.nil? ? nil : coerce(k, v, s)]
        end
      end

      def coerce(k, v, s)
        case s['type']
        when 'number', 'integer'
          raise ArgumentError, "#{k} must be a number" unless v.is_a?(Numeric) && v.to_f.finite?
          raise ArgumentError, "#{k} must be a whole number" if s['type'] == 'integer' && v != v.to_i
          raise ArgumentError, "#{k} must be one of #{s['enum'].join(', ')}" if s['enum'] && !s['enum'].include?(v)
          raise ArgumentError, "#{k} must be #{s['minimum']}..#{s['maximum']}" if s['minimum'] && !v.between?(s['minimum'], s['maximum'])
          s['type'] == 'integer' ? v.to_i : v.to_f
        when 'string'
          raise ArgumentError, "#{k} must be text" unless v.is_a?(String)
          raise ArgumentError, "#{k} must be one of #{s['enum'].join(', ')}" if s['enum'] && !s['enum'].include?(v)
          raise ArgumentError, "#{k} is longer than #{s['maxLength']}" if s['maxLength'] && v.size > s['maxLength']
          v
        when 'boolean'
          raise ArgumentError, "#{k} must be true or false" unless [true, false].include?(v)
          v
        when 'array'
          raise ArgumentError, "#{k} must be a list of #{s['minItems']}..#{s['maxItems']} items" unless v.is_a?(Array) && v.size.between?(s['minItems'], s['maxItems'])
          v.each_with_index.map { |x, i| coerce("#{k}[#{i}]", x, s['items']) }
        else raise ArgumentError, "#{k}: unsupported schema"
        end
      end

      def mat(model, rgb, fallback)
        rgb ||= fallback
        n = format('AI %02x%02x%02x', *rgb)
        model.materials[n] || model.materials.add(n).tap { |m| m.color = Sketchup::Color.new(*rgb) }
      end

      # turn about Z at (x, y), then lift/move: the placement every building tool shares
      def place!(ent, a, at_origin: true)
        tr = Geom::Transformation.rotation(ORIGIN, Z_AXIS, a['rotate'].degrees)
        tr = Geom::Transformation.translation(Procedural.pt([a['x'], a['y'], a['z']])) * tr if at_origin
        ent.transform!(tr)
        ent
      end

      def summary(ent) = Validate.report(ent)

      def t_cabinet(a, model)
        inner = a['width'] - 36 - 18 * (a['bays'] - 1)
        raise ArgumentError, "bays of #{(inner / a['bays']).round} mm are too narrow (150 minimum)" if inner / a['bays'] < 150
        room = a['height'] - a['plinth'] - 36
        raise ArgumentError, "#{a['drawers']} drawers of 200 mm do not fit in #{room.round} mm" if a['drawers'] * 200 > room - (a['doors'].positive? ? 300 : 0)

        bays = Array.new(a['bays']) { { w: 1, shelves: a['shelves'], doors: a['doors'], style: a['style'].to_sym, drawers: Array.new(a['drawers'], 200) } }
        mats = { carcass: mat(model, nil, [196, 160, 116]), front: mat(model, nil, [122, 88, 62]), hardware: mat(model, nil, [184, 150, 96]) }
        inst = Procedural.operation('Cabinet (tool)', model) do |ents|
          place!(Casework.cabinet(ents, 0, 0, a['width'], a['height'], a['depth'], bays: bays, plinth: a['plinth'], materials: mats, name: a['name'] || 'Cabinet'), a)
        end
        rows = Casework.cut_list(inst)
        [true, "cabinet #{a['width'].round} x #{a['depth'].round} x #{a['height'].round} mm, #{rows.size} parts", { 'parts' => rows.size, 'size_mm' => summary(inst)['size_mm'] }]
      end

      def t_shape(a, model)
        w, d, h, r = a['width'], a['depth'], a['height'], a['radius']
        mesh = case a['kind']
               when 'rounded_box' then Shapes.rounded_box(w, d, h, r_plan: [r, w / 2.1, d / 2.1].min, r_top: [r, h / 2.1].min)
               when 'superellipsoid' then Shapes.superellipsoid(w / 2, d / 2, h / 2, e1: a['roundness'], e2: a['roundness']).translate(0, 0, h / 2)
               when 'torus'
                 raise ArgumentError, 'torus radius must be under half the width' unless r < w / 2
                 Shapes.torus(w / 2 - r, r).translate(0, 0, r)
               else Shapes.extrude(Shapes.circle(w / 2, 48), h)
               end
        g = Procedural.operation("#{a['kind']} (tool)", model) do |ents|
          place!(mesh.to_group(ents, material: mat(model, a['color'], [232, 226, 214]), name: a['name'] || a['kind']), a)
        end
        rep = summary(g)
        [true, "#{a['kind']} #{rep['size_mm'].map(&:round).join(' x ')} mm", rep]
      end

      def t_pattern(a, model)
        m = mat(model, a['color'], [196, 160, 116])
        g = Procedural.operation("#{a['kind']} (tool)", model) do |ents|
          x = case a['kind']
              when 'herringbone' then Patterns.herringbone(ents, 0, 0, a['width'], a['length'], len: a['plank_len'], wid: a['plank_wid'], t: 15, materials: [m, mat(model, nil, [122, 88, 62])])
              when 'fluted_panel' then Patterns.fluted_panel(ents, a['width'], a['length'], pitch: a['pitch'], material: m)
              when 'slat_screen' then Patterns.slat_screen(ents, a['width'], a['length'], sw: a['slat'], gap: a['gap'], material: m)
              else Patterns.coffered_ceiling(ents, a['width'], a['length'], 0, a['cells_x'], a['cells_y'], material: m)
              end
          x.name = a['name'] if a['name']
          place!(x, a)
        end
        [true, "#{a['kind']} #{a['width'].round} x #{a['length'].round} mm", summary(g)]
      end

      # the run of a site tool: the given points, or the one run of selected edges
      def site_run(a, model)
        return [a['points'], a['closed']] if a['points']

        rs = Site.runs(model.selection)
        raise ArgumentError, "#{rs.size} separate runs are selected: select one" if rs.size > 1

        rs[0]
      end

      def t_fence(a, model)
        raise ArgumentError, 'height must be 0 (default) or 600..3000' if a['height'].positive? && a['height'] < 600
        raise ArgumentError, 'spacing must be 0 (default) or 500..4000' if a['spacing'].positive? && a['spacing'] < 500

        path, closed = site_run(a, model)
        facts = nil
        Procedural.operation("#{a['style']} (tool)", model) do |ents| # materials too, so one undo removes them
          ms = case a['style']
               when 'glass' then { post: mat(model, nil, [70, 72, 76]), rail: mat(model, nil, [70, 72, 76]), infill: glass(model) }
               when 'wall' then { infill: mat(model, nil, [214, 206, 190]), post: mat(model, nil, [204, 196, 180]), rail: mat(model, nil, [150, 146, 140]),
                                  footing: mat(model, nil, [170, 170, 166]) }
               when 'balustrade' then { rail: mat(model, nil, [184, 150, 96]), post: mat(model, nil, [60, 58, 56]) }
               else { post: mat(model, nil, [122, 88, 62]), rail: mat(model, nil, [122, 88, 62]), infill: mat(model, nil, [176, 132, 92]) }
               end
          _, facts = Site.fence(ents, path, style: a['style'], height: a['height'].positive? ? a['height'] : nil,
                                            spacing: a['spacing'].positive? ? a['spacing'] : nil, closed: closed, materials: ms.merge(hardware: mat(model, nil, [40, 40, 42])),
                                            name: a['name'], gate_at: a['gate_at'].to_f.positive? ? a['gate_at'] : nil, gate_width: a['gate_width'] || 1000)
        end
        [true, "#{a['style']} #{facts['length_m']} m long", facts]
      end

      def t_road(a, model)
        path, closed = site_run(a, model)
        facts = nil
        Procedural.operation('Road (tool)', model) do |ents|
          ms = { carriageway: mat(model, nil, [64, 64, 66]), kerb: mat(model, nil, [190, 188, 182]), footpath: mat(model, nil, [168, 160, 150]),
                 marking: mat(model, nil, [245, 245, 240]) }
          _, facts = Site.road(ents, path, width: a['width'], footpath: a['footpath'], kerb: a['kerb'], markings: a['markings'], depth: a['depth'],
                                           closed: closed, materials: ms, name: a['name'])
        end
        [true, "road #{facts['length_m']} m long, #{(a['width'] / 1000).round(1)} m carriageway", facts]
      end

      def t_moulding(a, model)
        pts = a['points'] or raise ArgumentError, 'points is required'
        pts += [pts.first] if a['closed']
        raise ArgumentError, 'two consecutive points are the same' if pts.each_cons(2).any? { |p, q| p == q }
        g = Procedural.operation('Moulding (tool)', model) do |ents|
          Patterns.moulding(ents, pts, a['profile'], material: mat(model, a['color'], [246, 244, 240]), name: a['name'] || a['profile'])
        end
        [true, "#{a['profile']} along #{pts.size - 1} runs", summary(g)]
      end

      def glass(model)
        model.materials['AI glass'] || model.materials.add('AI glass').tap { |m| m.color = Sketchup::Color.new(200, 220, 225); m.alpha = 0.3 }
      end

      def t_stair(a, model)
        dark = mat(model, nil, [60, 58, 56])
        ms = { tread: mat(model, nil, [176, 132, 92]), stringer: dark, column: dark, rail: mat(model, nil, [184, 150, 96]), baluster: dark }
        facts = nil
        Procedural.operation("#{a['kind']} stair (tool)", model) do |ents|
          g, facts = if a['kind'] == 'spiral'
                       Architecture.spiral_stair(ents, 0, 0, 0, a['rise'], radius: a['radius'], rotation: a['rotation'], max_riser: a['max_riser'], materials: ms)
                     else
                       Architecture.stair_straight(ents, 0, 0, 0, a['width'], a['rise'], going: a['going'], max_riser: a['max_riser'], materials: ms)
                     end
          if a['railing'] && a['kind'] == 'straight'
            path = facts.delete('nosing_line').map { |x, y, z| [x, y + a['width'] - 20, z] }
            facts['railing'] = Architecture.railing(g.entities, path, materials: ms)[1]
          end
          facts.delete('nosing_line')
          place!(g, a)
        end
        rule = facts['blondel_ok'] == false ? ' - outside the 550-700 mm 2R+G rule' : ''
        [true, "#{a['kind']} stair: #{facts['risers']} risers of #{facts['riser_mm']} mm#{rule}", facts]
      end

      def t_opening(a, model)
        ms = { frame: mat(model, nil, [236, 232, 224]), leaf: mat(model, nil, [122, 88, 62]), hardware: mat(model, nil, [184, 150, 96]), glass: glass(model) }
        facts = nil
        Procedural.operation("#{a['kind']} (tool)", model) do |ents|
          g, facts = if a['kind'] == 'window'
                       Architecture.window(ents, 0, 0, a['sill'], width: a['width'], height: a['height'], wall_t: a['wall_t'], panes_x: a['panes_x'], panes_y: a['panes_y'], materials: ms)
                     else
                       Architecture.door(ents, 0, 0, width: a['width'], height: a['height'], wall_t: a['wall_t'], materials: ms)
                     end
          place!(g, a)
        end
        [true, "#{a['kind']} #{a['width'].round} x #{a['height'].round} mm", facts]
      end

      def t_furniture(a, model)
        ms = { top: mat(model, nil, [176, 132, 92]), frame: mat(model, nil, [122, 88, 62]), fabric: mat(model, nil, [222, 214, 198]),
               cushion: mat(model, nil, [232, 226, 214]), plinth: mat(model, nil, [122, 88, 62]) }
        facts = nil
        Procedural.operation("#{a['kind']} (tool)", model) do |ents|
          g, facts = case a['kind']
                     when 'dining_chair' then Furniture.dining_chair(ents, 0, 0, materials: ms)
                     when 'sofa' then Furniture.sofa(ents, 0, 0, seats: a['seats'], materials: ms)
                     else Furniture.dining_table(ents, 0, 0, l: a['length'], w: a['width'], h: a['height'], materials: ms)
                     end
          place!(g, a)
        end
        [true, "#{a['kind'].tr('_', ' ')}#{facts['ok'] ? '' : ' - outside the ergonomic ranges'}", facts]
      end

      def t_kitchen(a, model)
        pl = Kitchen.plan(layout: a['layout'], run_a: a['run_a'], run_b: a['run_b'], sink_run: a['sink_run'], tall: a['tall_unit'],
                          fridge: a['fridge'], wall_units: a['wall_units']) # raises (refused) when the brief does not fit
        f = nil
        Procedural.operation('Kitchen (tool)', model) do |ents|
          k = ents.add_group
          k.name = a['name'] || "Kitchen, #{a['layout'].tr('_', ' ')}"
          f = Kitchen.build(k.entities, pl, Kitchen.materials(model, a['style']), top: a['worktop_height'])
          place!(k, a)
        end
        rows = Kitchen.check(Kitchen.planning(f)).map { |r| %w[rule measured limit source result].zip(r).to_h }
        units = (pl[:a] + pl[:b] + pl[:wall]).select { |u| u[:code] }.map { |u| { 'code' => u[:code], 'kind' => u[:kind].to_s, 'width' => u[:w].round } }
        fillers = (pl[:a] + pl[:b] + pl[:wall]).select { |u| u[:kind] == :filler }.map { |u| u[:w].round }
        parts = f[:units].values.sum { |u| Casework.cut_list(u[:inst]).size }
        tally = rows.map { |r| r['result'] }.tally
        [true, "#{a['layout'].tr('_', ' ')} kitchen: #{units.size} units, #{parts} parts; planning #{tally['PASS'].to_i} pass, #{tally['FAIL'].to_i} fail, " \
               "#{tally['N/A'].to_i} not measured", { 'units' => units, 'fillers' => fillers, 'parts' => parts, 'planning' => rows }]
      end

      def t_cut_list(_a, model)
        root = model.selection.find { |e| (e.is_a?(Sketchup::ComponentInstance) || e.is_a?(Sketchup::Group)) && Casework.cut_list(e).any? }
        return [false, 'select a cabinet built by the engine (proc_cabinet) first', nil] unless root

        rows = Casework.cut_list(root)
        boards = rows.group_by { |r| [r['board'], r['t']] }.map { |(b, t), rs| { 'board' => b, 't' => t, 'parts' => rs.size, 'area_m2' => (rs.sum { |r| r['len'] * r['wid'] } / 1e6).round(3) } }
        [true, "#{root.name}: #{rows.size} parts on #{boards.size} boards", { 'boards' => boards, 'parts' => rows }]
      end

      def t_check(_a, model)
        sel = model.selection.select { |e| e.is_a?(Sketchup::Group) || e.is_a?(Sketchup::ComponentInstance) }.first(50)
        return [false, 'select one or more groups first', nil] if sel.empty?

        reps = sel.map { |e| { 'name' => e.name }.merge(summary(e)) }
        [true, "#{reps.count { |r| r['solid'] }} of #{reps.size} selected are closed solids", { 'items' => reps }]
      end
    end
  end
end
