# Architect AI Procedural Design Engine - furniture manufacturing (P5 / P6; benchmark F).
# From a casework cabinet in the model to shop data: every board part as a flat panel (its length, width and
# thickness axes found from its measured box), the machining on each panel worked out from the assembly as built -
# hinge cup bores where the model's hinges are, mounting-plate holes on the side beside them, shelf-pin holes under
# every shelf, cam-and-dowel connectors at every carcass joint, back grooves, handle and runner holes - nesting on
# 2440 x 1220 boards (kerf, trim, grain kept), edge banding and hardware totals, and one DXF per panel (outline, drill
# layers named by diameter and depth, grooves, edge bores) that is read back. System 32 figures: 37 from the front
# edge, 32 pitch; cup 35 x 13; minifix cam 15 at 34, bolt 5; dowel 8.
module ArchitectAI
  module Procedural
    module Manufacturing
      module_function

      SHEET = [2440.0, 1220.0].freeze
      SHEETS = { 'HDHMR' => [2440.0, 1830.0] }.freeze # 6 mm backs come 8 x 6 ft: a wardrobe back fits whole
      KERF = 4.0
      TRIM = 10.0
      BOARD = /plywood|HDHMR|MDF|laminate/i # parts that are cut from sheets (not runners, glass or aluminium)

      # Every board part of a cabinet as a panel: the record, the world box, and the axes: L (the record's length),
      # W, T (thickness). Points map to panel coordinates [L, W] measured from the box's low corner.
      def panels(cab)
        Casework.parts(cab, cab.transformation).filter_map do |g, tr|
          rec = %w[part board t len wid band grain].to_h { |k| [k, g.get_attribute(Casework::PART, k)] }
          next unless rec['board'].to_s =~ BOARD

          b = Geom::BoundingBox.new
          db = g.definition.bounds
          8.times { |k| b.add(tr * db.corner(k)) }
          mn = [b.min.x, b.min.y, b.min.z].map(&:to_mm)
          mx = [b.max.x, b.max.y, b.max.z].map(&:to_mm)
          ext = mx.zip(mn).map { |a, c| a - c }
          ta = (0..2).min_by { |i| (ext[i] - rec['t'].to_f).abs }
          rest = [0, 1, 2] - [ta]
          # length axis: the one matching the record's length; on a tie (a square panel) the vertical one, then x
          la = rest.min_by { |i| [((ext[i] - rec['len'].to_f).abs / 0.5).round, i == 2 ? 0 : 1, i] }
          wa = (rest - [la]).first
          { g: g, rec: rec, name: rec['part'], min: mn, max: mx, axes: [la, wa, ta], size: [ext[la], ext[wa], ext[ta]], ops: [] }
        end
      end

      def at(p, pt) = [(pt[p[:axes][0]] - p[:min][p[:axes][0]]).round(1), (pt[p[:axes][1]] - p[:min][p[:axes][1]]).round(1)]

      def wc(tr, g) = (tr * g.definition.bounds.center).to_a.map(&:to_mm) # a group's world centre, mm

      # The vertical carcass panel (side or partition) nearest to world point pt across x, covering it in y and z.
      def support(ps, pt)
        ps.select { |p| p[:name] =~ /\A(Side [LR]|Partition)/ && p[:min][2] <= pt[2] && p[:max][2] >= pt[2] && p[:min][1] <= pt[1] + 1 && p[:max][1] >= pt[1] - 1 }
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

      # Work out the machining of a cabinet's panels from the cabinet as built (an unrotated cabinet: doors face -y,
      # depth along y). Every op says its face: A / B, THRU or EDGE. Returns the panels with their ops and the joints.
      def machine(cab)
        ps = panels(cab)
        by = ->(re) { ps.select { |p| p[:name] =~ re } }
        cc = cab.bounds.center.to_a.map(&:to_mm)
        dr = ->(p, pt, d, depth, why, **tag) { p[:ops] << { kind: :drill, at: at(p, pt), d: d, depth: depth, why: why, face: tag.delete(:face) || side_of(p, pt, cc), **tag } }
        comps = cab.definition.entities.grep(Sketchup::ComponentInstance)
        # hinge cups on the doors, where the model's hinges are, and the mounting plates on the side beside them
        comps.each do |comp|
          tr = cab.transformation * comp.transformation
          door = ps.find { |p| p[:g].parent == comp.definition && p[:name] =~ /shutter \d\z/ } or next
          comp.definition.entities.grep(Sketchup::Group).select { |h| h.name =~ /\ACup hinge/ }.each do |h|
            cup = h.entities.grep(Sketchup::Group).find { |x| x.name == 'Cup' }
            c = wc(tr * h.transformation * cup.transformation, cup)
            hid = "#{cab.name} #{h.persistent_id}" # ties the mounting-plate holes to their cup
            dr.call(door, c, 35, 13, 'hinge cup', id: hid)
            [-22.5, 22.5].each { |dz| dr.call(door, [c[0] + (door[:min][0] + door[:max][0] < 2 * c[0] ? -9.5 : 9.5), c[1], c[2] + dz], 8, 10, 'hinge dowel') }
            side = support(ps, [c[0], door[:max][1] + 40, c[2]])
            [-16, 16].each { |dz| dr.call(side, [c[0], side[:min][1] + 37, c[2] + dz], 5, 13, 'hinge plate', pair: hid) } if side
          end
        end
        # handle holes through the doors and drawer fronts, at the handle stand-offs
        comps.each do |comp|
          tr = cab.transformation * comp.transformation
          front = ps.find { |p| p[:g].parent == comp.definition && p[:name] =~ /(shutter \d|drawer \d front)\z/ } or next
          comp.definition.entities.grep(Sketchup::Group).select { |x| x.name == 'Bar handle' }.each do |hg|
            hg.entities.grep(Sketchup::Group).select { |x| x.name == 'Stand-off' }.each do |s|
              dr.call(front, wc(tr * hg.transformation * s.transformation, s), 5, front[:size][2], 'handle', face: 'THRU')
            end
          end
        end
        # shelf pins: two each end of every shelf, System 32: 37 from the carcass front, the rear row on the 32 grid
        by.call(/shelf \d+\z/).each do |sh|
          z = sh[:min][2] - 6
          [sh[:min][0] - 2, sh[:max][0] + 2].each do |x|
            sp = support(ps, [x, sh[:min][1] + 40, z]) or next
            front = sp[:min][1] + 37
            rear = front + 32 * ((sh[:max][1] - 37 - front) / 32).floor
            [front, rear].each { |y| dr.call(sp, [x, y, z], 5, 13, 'shelf pin') }
          end
        end
        # runner screws: three per runner on the panel it is fixed to, 37 + 224 n from the runner's front
        comps.each do |comp|
          tr = cab.transformation * comp.transformation
          comp.definition.entities.grep(Sketchup::Group).select { |x| x.get_attribute(Casework::PART, 'part').to_s =~ /runner/ }.each do |r|
            b = Geom::BoundingBox.new
            8.times { |k| b.add(tr * r.transformation * r.definition.bounds.corner(k)) }
            y0, y1 = b.min.y.to_mm, b.max.y.to_mm
            cx, cz = b.center.x.to_mm, b.center.z.to_mm
            (0..2).map { |k| y0 + 37 + k * 224 }.select { |y| y < y1 - 20 }.each do |y|
              sp = support(ps, [cx, y, cz])
              dr.call(sp, [cx, y, cz], 4, 11, 'runner screw') if sp
            end
          end
        end
        # cam and dowel connectors where a panel's end meets another panel's face (carcass joints only)
        fixed = ps.select { |p| p[:name] =~ /\A(Side [LR]|Top|Bottom|Partition|Plinth)/ }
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
          back = a[:name] =~ /\A(Top|Bottom)/ ? 20 : 0 # top and bottom: clear of the back groove
          cams = w1 - w0 >= 2 * 37 + back + 40 ? [w0 + 37, w1 - 37 - back] : [(w0 + w1) / 2.0] # a narrow panel takes one cam
          dowels = w1 - w0 > 300 ? [(cams.first + cams.last) / 2.0] : []
          tmid = (a[:min][ta_] + a[:max][ta_]) / 2.0
          pt = lambda do |l, w, t|
            q = [0, 0, 0]
            q[la] = l
            q[wa] = w
            q[ta_] = t
            q
          end
          cams.each do |w|
            dr.call(a, pt.call(end_l + inner * 34, w, tmid), 15, 13, 'cam')
            a[:ops] << { kind: :edge, at: at(a, pt.call(end_l, w, tmid)), d: 8, depth: 34, why: 'cam bolt (edge)', face: 'EDGE' }
            dr.call(b, pt.call(end_l, w, tmid), 5, 11, 'cam bolt')
          end
          dowels.each do |w|
            a[:ops] << { kind: :edge, at: at(a, pt.call(end_l, w, tmid)), d: 8, depth: 25, why: 'dowel (edge)', face: 'EDGE' }
            dr.call(b, pt.call(end_l, w, tmid), 8, 12, 'dowel')
          end
        end
        # back groove, 8 x 8, on the inner faces of the sides, top and bottom, centred on the back panel
        back = ps.find { |p| p[:name] == 'Back' }
        by.call(/\A(Side [LR]|Top|Bottom)\z/).each do |p|
          next unless back && p[:axes][1] == 1 # the panel's width runs with the cabinet's depth

          w = (back[:min][1] + back[:max][1]) / 2.0 - p[:min][1]
          mid = [0, 1, 2].map { |i| (p[:min][i] + p[:max][i]) / 2.0 }
          p[:ops] << { kind: :groove, from: [0.0, w.round(1)], to: [p[:size][0].round(1), w.round(1)], width: 8, depth: 8, why: 'back groove', face: side_of(p, mid, cc) }
        end
        { panels: ps, joints: joints }
      end

      # Nest panels (L x W) on sheets: guillotine shelves, widest first; grain 'L' keeps L along the sheet's length,
      # others may turn. kerf between parts, trim at the sheet edges. Returns [placements, sheets per board].
      def nest(ps, kerf: KERF, trim: TRIM)
        out = []
        ps.group_by { |p| [p[:rec]['board'], p[:rec]['t']] }.each do |(board, t), group|
          sheet = SHEETS.find { |k, _| board.start_with?(k) }&.last || SHEET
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

      # Edge banding in metres by board, from each panel's measured length and width and its banded edges.
      def banding(ps)
        ps.each_with_object(Hash.new(0.0)) do |p, h|
          band = p[:rec]['band'].to_s.split
          next if band.empty? || band == ['-']

          h[p[:rec]['board']] += (band.count { |b| b.start_with?('L') } * p[:size][0] + band.count { |b| b.start_with?('W') } * p[:size][1]) / 1000.0
        end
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
