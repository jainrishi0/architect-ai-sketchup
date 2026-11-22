# Architect AI Procedural Design Engine - furniture manufacturing (P5 / P6; benchmark F; W1 for Studio pieces).
# From a casework cabinet in the model to shop data: every board part as a flat panel (its length, width and
# thickness axes found from its measured box), the machining on each panel worked out from the assembly as built -
# hinge cup bores where the model's hinges are, mounting-plate holes on the side beside them, shelf-pin holes under
# every shelf, cam-and-dowel connectors at every carcass joint, back grooves, handle and runner holes - nesting on
# 2440 x 1220 boards (kerf, trim, grain kept), edge banding and hardware totals, and one DXF per panel (outline, drill
# layers named by diameter and depth, grooves, edge bores) that is read back. System 32 figures: 37 from the front
# edge, 32 pitch; cup 35 x 13; minifix cam 15 at 34, bolt 5; dowel 8.
#
# Two builders feed it. Engine B (procedural/casework.rb) names its parts and hardware groups; engine A (the Furniture Studio,
# Python furniture/*.py built by builder.rb) writes the shared `ai_part` contract on every board instance (part, kind, board, t,
# len, wid, band, band_t, grain) and an `ai_hw` record on every fitting (hinge cup, handle holes, runner boxes). machine() matches
# on `kind`; the name patterns stay as the fallback for B's parts. Drilling figures, sheet size, trim and kerf are read from the
# shared JSON (engine/architect_engine/furniture/standards: hardware.json, india.json); the constants below are only the fallback.
require 'json'

module ArchitectAI
  module Procedural
    module Manufacturing
      module_function

      SHEET = [2440.0, 1220.0].freeze
      SHEETS = { 'HDHMR' => [2440.0, 1830.0] }.freeze # 6 mm backs come 8 x 6 ft: a wardrobe back fits whole
      KERF = 4.0
      TRIM = 10.0
      BOARD = /plywood|HDHMR|MDF|laminate|particle|solid wood|veneer/i # parts that are cut from sheets (not runners, glass or aluminium)
      # the part kind of a part with no `kind` in its record (engine B's names)
      KIND_BY_NAME = [[/\ASide( |\z)/, 'side'], [/\APartition/, 'partition'], [/\ATop\z/, 'top'], [/\ABottom\z/, 'bottom'], [/\APlinth/, 'plinth'],
                      [/\ABack\b/, 'back'], [/shutter \d\z/, 'shutter'], [/drawer \d front\z/, 'drawer_front'], [/shelf \d+\z/, 'shelf_adj']].freeze
      CARCASS = %w[side partition top bottom plinth shelf_fixed].freeze # panels that meet at cam-and-dowel joints
      SUPPORT = %w[side partition].freeze # vertical carcass panels that carry hinge plates, shelf pins and runners
      LEAF = %w[shutter shutter_stile].freeze # door parts that take cup bores and handle holes (a framed leaf: its stiles; the rails and the infill take none)

      # The shared standards (hardware.json + india.json), read from the engine folder; the fallback below holds the same figures.
      def standards
        @standards ||= load_standards
      end

      def load_standards
        dirs = [(ArchitectAI::Engine.config || {})['engine_dir'], File.expand_path('../../../engine', __dir__)].compact
        dir = dirs.map { |d| File.join(d, 'architect_engine', 'furniture', 'standards') }.find { |d| File.exist?(File.join(d, 'hardware.json')) }
        return FALLBACK.merge('source' => 'fallback') unless dir

        india = JSON.parse(File.read(File.join(dir, 'india.json')))
        { 'hw' => JSON.parse(File.read(File.join(dir, 'hardware.json'))), 'boards' => india['boards'], 'casework' => india['casework'],
          'prices' => india['prices'], 'source' => 'json' }
      rescue StandardError
        FALLBACK.merge('source' => 'fallback')
      end

      FALLBACK = {
        'hw' => { 'hinges' => { 'cup' => { 'cup_d_mm' => 35, 'cup_depth_mm' => 13, 'cup_edge_mm' => 22.0, 'unit_price' => 55,
                                           'cup_dowel' => { 'd_mm' => 8, 'depth_mm' => 10, 'pitch_mm' => 45, 'behind_cup_mm' => 9.5 },
                                           'plate' => { 'holes' => { 'd_mm' => 5, 'depth_mm' => 13, 'pitch_mm' => 32, 'front_mm' => 37 } } } },
                  'slides' => { 'telescopic' => { 'unit_price' => 650, 'screws' => { 'd_mm' => 4, 'depth_mm' => 11, 'first_mm' => 37, 'pitch_mm' => 224, 'count' => 3 } } },
                  'cams' => { 'minifix' => { 'cam_d_mm' => 15, 'cam_depth_mm' => 13, 'cam_from_end_mm' => 34, 'bolt_edge' => { 'd_mm' => 8, 'depth_mm' => 34 },
                                             'bolt_face' => { 'd_mm' => 5, 'depth_mm' => 11 }, 'inset_mm' => 37, 'pitch_mm' => 400, 'min_per_joint' => 2, 'unit_price' => 18 } },
                  'dowels' => { 'wood' => { 'd_mm' => 8, 'edge_depth_mm' => 25, 'face_depth_mm' => 12, 'joint_min_length_mm' => 300, 'unit_price' => 2 } },
                  'shelf_pins' => { 'system32' => { 'd_mm' => 5, 'depth_mm' => 13, 'pitch_mm' => 32, 'front_mm' => 37, 'below_shelf_mm' => 6, 'unit_price' => 3 } },
                  'handles' => { 'bar' => { 'hole_d_mm' => 5, 'unit_price' => 220 } },
                  'back_groove' => { 'width_mm' => 8, 'depth_mm' => 8 } },
        'boards' => { 'sheet_mm' => [2440, 1220], 'trim_mm' => 10, 'kerf_mm' => 4, 'edge_band_visible_mm' => 2.0, 'edge_band_hidden_mm' => 0.8 },
        'casework' => { 'hinge_rule' => [[900, 2], [1600, 3], [2000, 4], [2400, 5], [99_999, 6]] },
        'prices' => { 'currency' => 'INR', 'price_basis' => 'indicative', 'sheets' => [{ 'match' => '', 'price' => 3000 }], 'banding_per_m' => { '0.8' => 6, '2.0' => 18 },
                      'glass_per_sqm' => { 'default' => 2600 }, 'labour_pct' => 0 }
      }.freeze

      def hw = standards['hw']

      def sheet_size = standards['boards']['sheet_mm'].map(&:to_f)

      # How many hinges a door of this height takes: the shared rule (india.json casework.hinge_rule), read by the Python engine too.
      def hinge_count(height_mm) = standards['casework']['hinge_rule'].find { |limit, _| height_mm <= limit }&.last || 2

      # Cams and dowels for one carcass butt joint whose contact is `length` mm long: the one rule (Python: hardware.joint_fittings).
      def joint_fittings(length)
        c, d = hw['cams']['minifix'], hw['dowels']['wood']
        cams = [c['min_per_joint'], (length / c['pitch_mm'].to_f).ceil].max
        [cams, length > d['joint_min_length_mm'] ? [1, cams - 1].max : 0]
      end

      def kind_of(rec)
        k = rec['kind'].to_s
        return k unless k.empty?

        KIND_BY_NAME.find { |re, _| rec['part'].to_s =~ re }&.last
      end

      # The door part of the mover whose definition is pdef that is nearest to world point pt (x, z): the slab itself, or the stile of a
      # framed leaf under the point: the cup bores and handle holes land on the part that carries the hinge or the handle.
      def leaf_part(ps, pdef, pt, kinds = LEAF, name_re = nil)
        ps.select { |p| p[:g].parent == pdef && (kinds.include?(p[:kind]) || (name_re && p[:name] =~ name_re)) }.min_by do |p|
          dx = [p[:min][0] - pt[0], pt[0] - p[:max][0], 0].max
          dz = [p[:min][2] - pt[2], pt[2] - p[:max][2], 0].max
          dx * dx + dz * dz
        end
      end

      # The world bounding box of a group or instance whose definition is seen through transformation tr: [min, max] in mm.
      def world_box(g, tr)
        b = Geom::BoundingBox.new
        db = g.definition.bounds
        8.times { |k| b.add(tr * db.corner(k)) }
        [[b.min.x, b.min.y, b.min.z].map(&:to_mm), [b.max.x, b.max.y, b.max.z].map(&:to_mm)]
      end

      # Every board part of a cabinet as a panel: the record, the world box, and the axes: L (the record's length),
      # W, T (thickness). Points map to panel coordinates [L, W] measured from the box's low corner.
      def panels(cab)
        Casework.parts(cab, cab.transformation).filter_map do |g, tr|
          rec = %w[part kind board t len wid band grain].to_h { |k| [k, g.get_attribute(Casework::PART, k)] }
          next unless rec['board'].to_s =~ BOARD

          rec['band_t'] = (JSON.parse(g.get_attribute(Casework::PART, 'band_t').to_s) rescue {}) || {}
          mn, mx = world_box(g, tr)
          ext = mx.zip(mn).map { |a, c| a - c }
          ta = (0..2).min_by { |i| (ext[i] - rec['t'].to_f).abs }
          rest = [0, 1, 2] - [ta]
          # length axis: the one matching the record's length; on a tie (a square panel) the vertical one, then x
          la = rest.min_by { |i| [((ext[i] - rec['len'].to_f).abs / 0.5).round, i == 2 ? 0 : 1, i] }
          wa = (rest - [la]).first
          { g: g, rec: rec, name: rec['part'], kind: kind_of(rec), min: mn, max: mx, axes: [la, wa, ta], size: [ext[la], ext[wa], ext[ta]], ops: [] }
        end
      end

      def at(p, pt) = [(pt[p[:axes][0]] - p[:min][p[:axes][0]]).round(1), (pt[p[:axes][1]] - p[:min][p[:axes][1]]).round(1)]

      def wc(tr, g) = (tr * g.definition.bounds.center).to_a.map(&:to_mm) # a group's world centre, mm

      # The vertical carcass panel (side or partition) nearest to world point pt across x, covering it in y and z.
      def support(ps, pt)
        ps.select { |p| SUPPORT.include?(p[:kind]) && p[:min][2] <= pt[2] && p[:max][2] >= pt[2] && p[:min][1] <= pt[1] + 1 && p[:max][1] >= pt[1] - 1 }
          .min_by { |p| ((p[:min][0] + p[:max][0]) / 2 - pt[0]).abs }
      end

      # Which face of panel p a bore at world point pt is drilled from: A (the low side of its thickness axis) or B. A
      # point on the centre plane takes the face toward `inner` (the cabinet's centre): connectors go in inner faces.
      def side_of(p, pt, inner)
        ta = p[:axes][2]
        c = (p[:min][ta] + p[:max][ta]) / 2.0
        return 'B' if pt[ta] > c + 0.5
        return 'A' if pt[ta] < c - 0.5

        inner[ta] > c ? 'B' : 'A'
      end

      # Every non-board group or instance under the cabinet (movers, hinges, handles, runners, rods): [entity, world transformation,
      # the definition that holds it]. Board parts are panels() and are not entered.
      def fittings(cab)
        out = []
        walk = lambda do |inst, tr|
          inst.definition.entities.each do |x|
            next unless x.is_a?(Sketchup::Group) || x.is_a?(Sketchup::ComponentInstance)
            next if x.get_attribute(Casework::PART, 'part')

            t = tr * x.transformation
            out << [x, t, inst.definition]
            walk.call(x, t)
          end
        end
        walk.call(cab, cab.transformation)
        out
      end

      def hw_record(x)
        json = x.get_attribute('ai_hw', 'json')
        json ? JSON.parse(json) : nil
      rescue StandardError
        nil
      end

      def pt_mm(tr, p) = (tr * Geom::Point3d.new(p[0].mm, p[1].mm, p[2].mm)).to_a.map(&:to_mm)

      # Work out the machining of a cabinet's panels from the cabinet as built (an unrotated cabinet: doors face -y,
      # depth along y). Every op says its face: A / B, THRU or EDGE. Returns the panels with their ops, the joints and the
      # fittings found: { panels:, joints:, hinges:, handles:, runners: } (runners: one per runner box).
      def machine(cab)
        ps = panels(cab)
        by = ->(*kinds) { ps.select { |p| kinds.include?(p[:kind]) } }
        cc = cab.bounds.center.to_a.map(&:to_mm)
        dr = ->(p, pt, d, depth, why, **tag) { p[:ops] << { kind: :drill, at: at(p, pt), d: d, depth: depth, why: why, face: tag.delete(:face) || side_of(p, pt, cc), **tag } }
        fit = fittings(cab)
        found = { hinges: 0, handles: 0, runners: 0, track_m: 0.0, rollers: 0, glass_clips: 0, glass: [] }
        cup = hw['hinges']['cup']
        # hinge cups on the doors, where the model's hinges are, and the mounting plates on the side beside them. A hinge is an `ai_hw`
        # record (engine A, a child of the door's mover) or a group named 'Cup hinge' with a 'Cup' child (engine B).
        fit.each do |x, tr, pdef|
          rec = hw_record(x)
          if rec && rec['type'] == 'cup_hinge'
            c = tr.origin.to_a.map(&:to_mm)
            d, depth = rec['d'] || cup['cup_d_mm'], rec['depth'] || cup['cup_depth_mm']
          elsif x.name =~ /\ACup hinge/ && x.is_a?(Sketchup::Group)
            cg = x.entities.grep(Sketchup::Group).find { |y| y.name == 'Cup' } or next
            c = wc(tr * cg.transformation, cg)
            d, depth = cup['cup_d_mm'], cup['cup_depth_mm']
          else
            next
          end
          door = leaf_part(ps, pdef, c) or next # a framed leaf: its stile under the cup; a sliding leaf has no hinge, so no cup
          found[:hinges] += 1
          hid = "#{cab.name} #{x.persistent_id}" # ties the mounting-plate holes to their cup
          dr.call(door, c, d, depth, 'hinge cup', id: hid)
          dw = cup['cup_dowel']
          [-1, 1].each { |s| dr.call(door, [c[0] + (door[:min][0] + door[:max][0] < 2 * c[0] ? -dw['behind_cup_mm'] : dw['behind_cup_mm']), c[1], c[2] + s * dw['pitch_mm'] / 2.0], dw['d_mm'], dw['depth_mm'], 'hinge dowel') }
          side = support(ps, [c[0], door[:max][1] + 40, c[2]])
          ph = cup['plate']['holes']
          [-1, 1].each { |s| dr.call(side, [c[0], side[:min][1] + ph['front_mm'], c[2] + s * ph['pitch_mm'] / 2.0], ph['d_mm'], ph['depth_mm'], 'hinge plate', pair: hid) } if side
        end
        # handle holes through the doors and drawer fronts: engine A's handle records list its holes; engine B's bar handle has stand-offs
        fit.each do |x, tr, pdef|
          rec = hw_record(x)
          front = leaf_part(ps, pdef, tr.origin.to_a.map(&:to_mm), LEAF + ['drawer_front'], /drawer \d front\z/) or next
          if rec && rec['type'] == 'handle'
            found[:handles] += 1
            rec['holes'].each { |h| dr.call(front, pt_mm(tr, h), rec['d'] || hw['handles'].values.first['hole_d_mm'], front[:size][2], 'handle', face: 'THRU') }
          elsif x.is_a?(Sketchup::Group) && x.name == 'Bar handle'
            found[:handles] += 1
            x.entities.grep(Sketchup::Group).select { |s| s.name == 'Stand-off' }.each do |s|
              dr.call(front, wc(tr * s.transformation, s), hw['handles']['bar']['hole_d_mm'], front[:size][2], 'handle', face: 'THRU')
            end
          end
        end
        # sliding track sets (metres of top + bottom track, one roller set per leaf), glass clips and the glass panes (area by thickness)
        fit.each do |x, _, _|
          rec = hw_record(x) or next
          if rec['type'] == 'track'
            found[:track_m] += rec['length_mm'].to_f / 1000.0
            found[:rollers] += rec['leaves'].to_i
          elsif rec['type'] == 'glass_clip'
            found[:glass_clips] += 1
          end
        end
        Casework.parts(cab, cab.transformation).each do |g, _|
          next unless g.get_attribute(Casework::PART, 'kind').to_s == 'glass'

          found[:glass] << [g.get_attribute(Casework::PART, 't').to_f, g.get_attribute(Casework::PART, 'len').to_f * g.get_attribute(Casework::PART, 'wid').to_f / 1_000_000.0]
        end
        # shelf pins: two each end of every adjustable shelf, System 32: 37 from the carcass front, the rear row on the 32 grid
        sp32 = hw['shelf_pins']['system32']
        by.call('shelf_adj').each do |sh|
          z = sh[:min][2] - sp32['below_shelf_mm']
          [sh[:min][0] - 2, sh[:max][0] + 2].each do |x|
            sp = support(ps, [x, sh[:min][1] + 40, z]) or next
            front = sp[:min][1] + sp32['front_mm']
            rear = front + sp32['pitch_mm'] * ((sh[:max][1] - sp32['front_mm'] - front) / sp32['pitch_mm']).floor
            [front, rear].each { |y| dr.call(sp, [x, y, z], sp32['d_mm'], sp32['depth_mm'], 'shelf pin') }
          end
        end
        # runner screws: three per runner on the panel it is fixed to, 37 + 224 n from the runner's front. A runner is an `ai_hw`
        # record with its boxes (engine A) or a part named 'runner' (engine B).
        sc = hw['slides']['telescopic']['screws']
        boxes = []
        fit.each do |x, tr, _|
          rec = hw_record(x)
          next unless rec && rec['type'] == 'runner'

          rec['boxes'].each do |bx|
            pts = (0..7).map { |k| pt_mm(tr, [bx[(k & 1).zero? ? 0 : 3], bx[(k & 2).zero? ? 1 : 4], bx[(k & 4).zero? ? 2 : 5]]) }
            boxes << [pts.map { |q| q[1] }.min, pts.map { |q| q[1] }.max, pts.sum { |q| q[0] } / 8.0, pts.sum { |q| q[2] } / 8.0]
          end
        end
        Casework.parts(cab, cab.transformation).each do |g, tr|
          next unless g.get_attribute(Casework::PART, 'part').to_s =~ /runner/

          mn, mx = world_box(g, tr)
          boxes << [mn[1], mx[1], (mn[0] + mx[0]) / 2.0, (mn[2] + mx[2]) / 2.0]
        end
        found[:runners] = boxes.size
        boxes.each do |y0, y1, cx, cz|
          (0...sc['count']).map { |k| y0 + sc['first_mm'] + k * sc['pitch_mm'] }.select { |y| y < y1 - 20 }.each do |y|
            sp = support(ps, [cx, y, cz])
            dr.call(sp, [cx, y, cz], sc['d_mm'], sc['depth_mm'], 'runner screw') if sp
          end
        end
        # cam and dowel connectors where a panel's end meets another panel's face (carcass joints only; Joinery.joints counts the same)
        cam = hw['cams']['minifix']
        dowel = hw['dowels']['wood']
        fixed = ps.select { |p| CARCASS.include?(p[:kind]) }
        joints = 0
        fixed.permutation(2).each do |a, b|
          la, wa, ta_ = a[:axes]
          next unless la == b[:axes][2]

          face = [[a[:min][la], b[:max][la]], [a[:max][la], b[:min][la]]].find { |u, v| (u - v).abs < 1 } or next
          next unless a[:min][wa] >= b[:min][wa] - 1 && a[:max][wa] <= b[:max][wa] + 1 && a[:min][ta_] >= b[:min][ta_] - 1 && a[:max][ta_] <= b[:max][ta_] + 1

          joints += 1
          end_l = face[0] # world coordinate of the touching end along a's length
          inner = end_l == a[:min][la] ? 1 : -1
          w0, w1 = a[:min][wa], a[:max][wa]
          back = %w[top bottom].include?(a[:kind]) ? 20 : 0 # top and bottom: clear of the back groove
          ncams, ndowels = joint_fittings(w1 - w0)
          inset = [cam['inset_mm'], (w1 - w0) / 4.0].min
          cams = (0...ncams).map { |i| w0 + inset + i * ((w1 - w0) - 2 * inset - back) / (ncams - 1).to_f }
          dowels = cams.each_cons(2).map { |u, v| (u + v) / 2.0 }.first(ndowels)
          tmid = (a[:min][ta_] + a[:max][ta_]) / 2.0
          pt = lambda do |l, w, t|
            q = [0, 0, 0]
            q[la] = l
            q[wa] = w
            q[ta_] = t
            q
          end
          cams.each do |w|
            dr.call(a, pt.call(end_l + inner * cam['cam_from_end_mm'], w, tmid), cam['cam_d_mm'], cam['cam_depth_mm'], 'cam')
            a[:ops] << { kind: :edge, at: at(a, pt.call(end_l, w, tmid)), d: cam['bolt_edge']['d_mm'], depth: cam['bolt_edge']['depth_mm'], why: 'cam bolt (edge)', face: 'EDGE' }
            dr.call(b, pt.call(end_l, w, tmid), cam['bolt_face']['d_mm'], cam['bolt_face']['depth_mm'], 'cam bolt')
          end
          dowels.each do |w|
            a[:ops] << { kind: :edge, at: at(a, pt.call(end_l, w, tmid)), d: dowel['d_mm'], depth: dowel['edge_depth_mm'], why: 'dowel (edge)', face: 'EDGE' }
            dr.call(b, pt.call(end_l, w, tmid), dowel['d_mm'], dowel['face_depth_mm'], 'dowel')
          end
        end
        # back groove, 8 x 8, on the inner faces of the sides, top and bottom, centred on the back panel; skipped where the groove would
        # fall outside the panel (engine A's top and bottom stop short of the back rebate)
        gv = hw['back_groove']
        back = by.call('back').first
        by.call('side', 'top', 'bottom').each do |p|
          next unless back && p[:axes][1] == 1 # the panel's width runs with the cabinet's depth

          w = (back[:min][1] + back[:max][1]) / 2.0 - p[:min][1]
          next unless w.between?(0, p[:size][1])

          mid = [0, 1, 2].map { |i| (p[:min][i] + p[:max][i]) / 2.0 }
          p[:ops] << { kind: :groove, from: [0.0, w.round(1)], to: [p[:size][0].round(1), w.round(1)], width: gv['width_mm'], depth: gv['depth_mm'], why: 'back groove', face: side_of(p, mid, cc) }
        end
        { panels: ps, joints: joints, **found }
      end

      # The sheet a board is cut from: its own size for the boards that come bigger (SHEETS), else the standard sheet (india.json).
      def sheet_for(board) = SHEETS.find { |k, _| board.start_with?(k) }&.last || sheet_size

      def kerf_trim = [standards['boards']['kerf_mm'].to_f, standards['boards']['trim_mm'].to_f]

      # Whether a panel fits its sheet inside the trim (a part with no grain may turn).
      def fits?(p, trim: kerf_trim[1])
        sheet = sheet_for(p[:rec]['board'].to_s)
        ul, uw = sheet[0] - 2 * trim, sheet[1] - 2 * trim
        l, w = p[:size][0], p[:size][1]
        (l <= ul && w <= uw) || (p[:rec]['grain'] != 'L' && w <= ul && l <= uw)
      end

      # Nest panels (L x W) on sheets: guillotine shelves, widest first; grain 'L' keeps L along the sheet's length,
      # others may turn. kerf between parts, trim at the sheet edges (india.json). Returns [placements, sheets per board].
      def nest(ps, kerf: kerf_trim[0], trim: kerf_trim[1])
        out = []
        ps.group_by { |p| [p[:rec]['board'], p[:rec]['t'].to_f] }.each do |(board, t), group|
          sheet = sheet_for(board)
          usable = [sheet[0] - 2 * trim, sheet[1] - 2 * trim]
          sheets = []
          group.sort_by { |p| [-p[:size][1], -p[:size][0]] }.each do |p|
            l, w = p[:size][0], p[:size][1]
            turn = p[:rec]['grain'] != 'L' && (l > usable[0] || w > usable[1]) # turn only a part with no grain, and only if it must
            l, w = w, l if turn
            raise ArgumentError, "#{p[:name]} #{l.round} x #{w.round} does not fit a #{sheet[0].round} x #{sheet[1].round} sheet" if l > usable[0] || w > usable[1]

            spot = nil
            sheets.each_with_index do |s, si|
              s[:shelves].each do |sh|
                next unless w <= sh[:h] + 0.01 && sh[:x] + l <= usable[0] + 0.01

                spot = [si, sh]
                break
              end
              break if spot
              next unless s[:y] + w <= usable[1] + 0.01

              sh = { y: s[:y], h: w, x: 0.0 }
              s[:shelves] << sh
              s[:y] += w + kerf
              spot = [si, sh]
              break
            end
            unless spot
              sheets << { shelves: [{ y: 0.0, h: w, x: 0.0 }], y: w + kerf }
              spot = [sheets.size - 1, sheets.last[:shelves].first]
            end
            si, sh = spot
            out << { panel: p, board: board, t: t, sheet: si, x: trim + sh[:x], y: trim + sh[:y], l: l, w: w, turned: turn, size: sheet }
            sh[:x] += l + kerf
          end
        end
        counts = out.group_by { |o| [o[:board], o[:t]] }.transform_values { |os| os.map { |o| o[:sheet] }.max + 1 }
        [out, counts]
      end

      # Nest what fits and name what does not (a top longer than a sheet is a part to join or reorder, not a crash):
      # { placed:, sheets: { [board, t] => n }, oversize: [panel names] }.
      def nest_all(ps)
        ok, big = ps.partition { |p| fits?(p) }
        placed, sheets = nest(ok)
        { placed: placed, sheets: sheets, oversize: big.map { |p| p[:name] } }
      end

      # Edge banding in metres by band thickness (mm): each token of a panel's band record counts its length (L) or width (W) at the
      # thickness the record gives it (2.0 visible, 0.8 hidden; the record is from standards/india.json). Hidden edges count too.
      def banding_by_thickness(ps)
        ps.each_with_object(Hash.new(0.0)) do |p, h|
          p[:rec]['band'].to_s.split.each do |tok|
            next if tok == '-'

            mm = (p[:rec]['band_t'] || {})[tok] || standards['boards']['edge_band_visible_mm']
            h[mm.to_f] += (tok.start_with?('L') ? p[:size][0] : p[:size][1]) / 1000.0
          end
        end
      end

      # Edge banding in metres by board, from each panel's measured length and width and its banded edges.
      def banding(ps)
        ps.each_with_object(Hash.new(0.0)) do |p, h|
          band = p[:rec]['band'].to_s.split
          next if band.empty? || band == ['-']

          h[p[:rec]['board']] += (band.count { |b| b.start_with?('L') } * p[:size][0] + band.count { |b| b.start_with?('W') } * p[:size][1]) / 1000.0
        end
      end

      # Hardware counted from the machining and the fittings found: { item => [qty, indicative unit price] } (prices: hardware.json).
      def hardware_totals(results)
        ops = results.flat_map { |r| r[:panels].flat_map { |p| p[:ops] } }
        n = ->(why) { ops.count { |o| o[:why] == why } }
        hinge = hw['hinges']['cup']
        list = {
          'Concealed hinge 35 mm' => [results.sum { |r| r[:hinges] }, hinge['unit_price']],
          'Cam-lock (minifix) set' => [n.call('cam'), hw['cams']['minifix']['unit_price']],
          'Dowel 8 x 30 mm (carcass joints)' => [n.call('dowel'), hw['dowels']['wood']['unit_price']],
          'Shelf support pin' => [n.call('shelf pin'), hw['shelf_pins']['system32']['unit_price']],
          'Handle' => [results.sum { |r| r[:handles] }, hw['handles'].values.first['unit_price']],
          'Telescopic runner (one side)' => [results.sum { |r| r[:runners] }, hw['slides']['telescopic']['unit_price'] / 2.0],
          'Sliding door track set, top + bottom (per m)' => [results.sum { |r| r[:track_m] }.round(3), hw.dig('sliding', 'track', 'unit_price') || 0],
          'Sliding door roller set (one per leaf)' => [results.sum { |r| r[:rollers] }, hw.dig('sliding', 'roller', 'unit_price') || 0],
          'Glass retaining clip' => [results.sum { |r| r[:glass_clips] }, hw.dig('glass', 'clip', 'unit_price') || 0]
        }
        list.reject { |_, (q, _)| q.zero? }
      end

      # The sheet price of a board at thickness t: the first row of india.json prices.sheets whose text is in the board name (and thickness).
      def sheet_price(board, t)
        rows = (standards['prices'] || {})['sheets'] || []
        rows.find { |r| board.to_s.include?(r['match'].to_s) && (r['t_mm'].nil? || (r['t_mm'].to_f - t.to_f).abs < 0.01) }&.fetch('price') || 0
      end

      # INDICATIVE cost of a run in INR (prices: india.json prices + hardware.json unit prices; to confirm with suppliers): boards by the
      # sheets the nesting used x the sheet price, edge band by metres at its thickness, glass by area, hardware by quantity, optional labour %.
      # Returns { currency:, basis:, rows: [{ section:, item:, qty:, unit:, rate:, amount: }], materials:, hardware:, labour_pct:, labour:, total: }.
      def costing(sheets, band_t, hardware, glass, labour_pct: nil)
        pr = standards['prices'] || {}
        row = ->(section, item, qty, unit, rate) { { section: section, item: item, qty: qty, unit: unit, rate: rate.to_f, amount: (qty * rate.to_f).round(2) } }
        rows = []
        sheets.sort_by { |(b, t), _| [b.to_s, t.to_f] }.each { |(b, t), n| rows << row.call('Boards', "#{b} #{t.to_f.round(1)} mm, sheet", n, 'sheet', sheet_price(b, t)) }
        band_t.sort.each { |mm, m| rows << row.call('Edge banding', "Edge band #{format('%.1f', mm)} mm", m.round(2), 'm', (pr['banding_per_m'] || {})[format('%.1f', mm)] || 0) }
        glass.group_by { |t, _| t }.sort.each do |t, g|
          per = pr['glass_per_sqm'] || {}
          rows << row.call('Glass', "Toughened glass #{t % 1 == 0 ? t.to_i : t} mm", g.sum { |_, a| a }.round(3), 'sq m', per[(t % 1 == 0 ? t.to_i : t).to_s] || per['default'] || 0)
        end
        hardware.each { |item, (q, price)| rows << row.call('Hardware', item, q, item.include?('per m') ? 'm' : 'nos', price) }
        sub = ->(*sections) { rows.select { |r| sections.include?(r[:section]) }.sum { |r| r[:amount] }.round(2) }
        mat, hwc = sub.call('Boards', 'Edge banding', 'Glass'), sub.call('Hardware')
        pct = (labour_pct || pr['labour_pct'] || 0).to_f
        lab = ((mat + hwc) * pct / 100.0).round(2)
        { currency: pr['currency'] || 'INR', basis: pr['price_basis'] || 'indicative', rows: rows, materials: mat, hardware: hwc, labour_pct: pct, labour: lab, total: (mat + hwc + lab).round(2) }
      end

      # The whole job for a set of cabinets: machine each, nest, band, count hardware and write one DXF per panel into dir (read back).
      # labour_pct: workshop labour as a percentage of materials + hardware (default india.json prices.labour_pct, 0).
      # Returns { panels:, cabinets:, joints:, nest:, sheets:, oversize:, banding:, banding_by_thickness:, hardware:, cost:, dxf: { dir:, files:, read_back: } }.
      def run(cabs, dir, labour_pct: nil)
        results = cabs.map { |c| machine(c) }
        ps = results.each_with_index.flat_map do |r, i|
          r[:panels].each_with_index { |p, k| p[:code] = format('%s_%02d_%03d_%s', 'C', i + 1, k + 1, p[:name].to_s.gsub(/[^A-Za-z0-9]+/, '_')[0, 40]) }
        end
        n = nest_all(ps)
        require 'fileutils'
        FileUtils.mkdir_p(dir)
        Dir[File.join(dir, '*.dxf')].each { |f| File.delete(f) }
        files = ps.map { |p| dxf(p, File.join(dir, "#{p[:code]}.dxf")) }
        back = files.zip(ps).map { |f, p| [p, read_dxf(f)] }
        bad = back.reject { |p, r| r[:vertices] == 4 && (r[:outline][0] - p[:size][0]).abs < 0.02 && (r[:outline][1] - p[:size][1]).abs < 0.02 && r[:circles] == p[:ops].count { |o| o[:kind] == :drill } }
        { panels: ps, results: results, joints: results.sum { |r| r[:joints] }, nest: n[:placed], sheets: n[:sheets], oversize: n[:oversize],
          banding: banding(ps), banding_by_thickness: banding_by_thickness(ps), hardware: hardware_totals(results),
          cost: costing(n[:sheets], banding_by_thickness(ps), hardware_totals(results), results.flat_map { |r| r[:glass] }, labour_pct: labour_pct),
          dxf: { dir: dir, files: files.size, read_back: files.size - bad.size, bad: bad.map { |p, _| p[:code] } } }
      end

      # The DXF layer of an op: the tool and depth, then the face (A / B, THRU) - the convention CAM layer mapping reads.
      def layer(o)
        case o[:kind]
        when :drill then "DRILL_D#{o[:d]}_Z#{o[:depth].round}_#{o[:face]}"
        when :groove then "GROOVE_W#{o[:width]}_Z#{o[:depth]}_#{o[:face]}"
        else "EDGE_D#{o[:d]}_Z#{o[:depth]}"
        end
      end

      # One panel as a DXF R12 (mm): a LAYER table, the CUT outline as a closed POLYLINE, bores as circles, grooves as
      # lines, edge bores as points, each on its layer. Returns the path.
      def dxf(p, path)
        l, w = p[:size][0], p[:size][1]
        names = ['CUT'] + p[:ops].map { |o| layer(o) }.uniq
        s = +"0\nSECTION\n2\nTABLES\n0\nTABLE\n2\nLAYER\n70\n#{names.size}\n"
        names.each { |n| s << "0\nLAYER\n2\n#{n}\n70\n0\n62\n7\n6\nCONTINUOUS\n" }
        s << "0\nENDTAB\n0\nENDSEC\n0\nSECTION\n2\nENTITIES\n0\nPOLYLINE\n8\nCUT\n66\n1\n10\n0.0\n20\n0.0\n30\n0.0\n70\n1\n"
        [[0, 0], [l, 0], [l, w], [0, w]].each { |x, y| s << "0\nVERTEX\n8\nCUT\n10\n#{x.round(2)}\n20\n#{y.round(2)}\n30\n0.0\n" }
        s << "0\nSEQEND\n8\nCUT\n"
        p[:ops].each do |o|
          case o[:kind]
          when :drill then s << "0\nCIRCLE\n8\n#{layer(o)}\n10\n#{o[:at][0]}\n20\n#{o[:at][1]}\n30\n0.0\n40\n#{o[:d] / 2.0}\n"
          when :groove then s << "0\nLINE\n8\n#{layer(o)}\n10\n#{o[:from][0]}\n20\n#{o[:from][1]}\n30\n0.0\n11\n#{o[:to][0]}\n21\n#{o[:to][1]}\n31\n0.0\n"
          when :edge then s << "0\nPOINT\n8\n#{layer(o)}\n10\n#{o[:at][0]}\n20\n#{o[:at][1]}\n30\n0.0\n"
          end
        end
        s << "0\nENDSEC\n0\nEOF\n"
        File.write(path, s)
        path
      end

      # Read a panel DXF back: entity counts by type and layer, the outline's size.
      def read_dxf(path)
        pairs = File.read(path).split("\n").map(&:strip).each_slice(2).to_a
        ents = []
        pairs.each do |code, val|
          ents << { type: val, layer: nil, xs: [], ys: [] } if code == '0'
          next if ents.empty?

          ents.last[:layer] = val if code == '8'
          ents.last[:xs] << val.to_f if code == '10'
          ents.last[:ys] << val.to_f if code == '20'
        end
        verts = ents.select { |x| x[:type] == 'VERTEX' }
        { circles: ents.count { |x| x[:type] == 'CIRCLE' }, lines: ents.count { |x| x[:type] == 'LINE' }, points: ents.count { |x| x[:type] == 'POINT' },
          layers: ents.map { |x| x[:layer] }.compact.uniq, outline: [verts.map { |v| v[:xs].first }.max.to_f, verts.map { |v| v[:ys].first }.max.to_f], vertices: verts.size }
      end
    end
  end
end
