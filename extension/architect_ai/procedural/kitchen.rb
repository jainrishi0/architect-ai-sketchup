# Architect AI Procedural Design Engine - modular kitchen (P5; benchmark B).
# The units are the casework engine's (18 mm carcasses, grooved backs, drawers on runners, shutters on cup hinges,
# cut list). This module adds what makes them a kitchen: runs of units placed along walls, a stone worktop scribed to
# the runs with the sink and hob cut-outs made by the boolean kernel (the same cut-outs taken out of the unit tops
# below), an undermount sink bowl (an open shell solidified to the steel gauge), a gas hob, a chimney hood, a swept
# mixer tap, an LED strip under the wall units, and running-bond splashback and floor tiles cut to their areas.
# Kitchen.check measures a built kitchen against the NKBA kitchen planning guidelines and the hood makers' range.
module ArchitectAI
  module Procedural
    module Kitchen
      module_function

      # Planning limits, mm: [rule, min, max, source]. NKBA values are its imperial figures in millimetres.
      RULES = [
        ['Worktop height', 850, 915, 'Common practice 850-900; NKBA 36 in'],
        ['Work triangle, each leg', 1219, 2743, 'NKBA: 4 to 9 ft'],
        ['Work triangle, total', 0, 7925, 'NKBA: 26 ft or less'],
        ['Sink landing, larger side', 610, nil, 'NKBA: 24 in one side'],
        ['Sink landing, smaller side', 457, nil, 'NKBA: 18 in the other'],
        ['Hob landing, larger side', 381, nil, 'NKBA: 15 in one side'],
        ['Hob landing, smaller side', 305, nil, 'NKBA: 12 in the other'],
        ['Hood above the hob', 650, 750, 'Hood makers, gas hob'],
        ['Worktop to wall unit', 450, 650, 'Common practice'],
        ['Work aisle', 1067, nil, 'NKBA: 42 in, one cook']
      ].freeze

      def blk(x0, y0, z0, x1, y1, z1) = Shapes.extrude([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], z1 - z0).translate(0, 0, z0)

      # A plan polygon: a rounded rectangle w x d centred on (cx, cy)
      def rrect(cx, cy, w, d, r) = Shapes.rounded_rect(w, d, r).map { |x, y| [cx + x, cy + y] }

      # Where a unit of a run goes. rot 0: back on a north wall at y = at[1], fronts facing -y, s running +x from at[0];
      # rot 90: back on a west wall at x = at[0], fronts facing +x, s running +y from at[1].
      def place(rot, at, s, d, z)
        if rot.zero?
          Geom::Transformation.translation(Procedural.pt([at[0] + s, at[1] - d, z]))
        else
          Geom::Transformation.translation(Procedural.pt([at[0] + d, at[1] + s, z])) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, 90.degrees)
        end
      end

      STANDARD = [900, 800, 600, 500, 450, 400, 300].freeze # carcass widths, mm
      CORNER_W = 1050.0    # blind corner unit
      CORNER_ZONE = 578.0  # the side run passes in front of the corner unit: base depth + shutter
      CORNER_FILLER = 75.0 # keeps the side run's pulls clear of the corner door
      NAMES = { corner: 'Blind corner unit', hob: 'Hob unit', drawers: 'Drawer unit', sink: 'Sink unit', door: 'Base unit', pullout: 'Bottle pull-out',
                tall: 'Tall pantry unit', wall: 'Wall unit', wall_glass: 'Wall unit, glass', chimney: 'Chimney unit', bridge: 'Bridge unit' }.freeze
      STYLES = {
        'olive_oak' => { front: ['olive laminate', [118, 128, 98]], upper: ['oak veneer', [196, 158, 114]], tile: ['ceramic tile celadon', [206, 218, 210]],
                         quartz: ['quartz', [232, 228, 220]] },
        'white_walnut' => { front: ['laminate white', [236, 234, 228]], upper: ['walnut veneer', [116, 84, 60]], tile: ['ceramic tile white', [238, 238, 234]],
                            quartz: ['quartz calacatta', [238, 236, 232]] },
        'graphite_brass' => { front: ['graphite laminate', [64, 66, 68]], upper: ['smoked oak veneer', [118, 94, 70]], tile: ['ceramic tile sage', [176, 190, 170]],
                              quartz: ['quartz grey', [210, 206, 200]] }
      }.freeze

      # The materials of a finish set, named so the Blender link's PBR presets find them.
      def materials(model, style)
        mk = ->(n, rgb) { (model.materials["KT #{n}"] || model.materials.add("KT #{n}")).tap { |x| x.color = Sketchup::Color.new(*rgb) } }
        s = STYLES.fetch(style)
        { front: mk.call(*s[:front]), upper: mk.call(*s[:upper]), tile: mk.call(*s[:tile]), quartz: mk.call(*s[:quartz]),
          carcass: mk.call('carcass laminate', [238, 236, 230]), brass: mk.call('brass', [184, 150, 96]), steel: mk.call('stainless steel', [196, 198, 200]),
          hob: mk.call('hob black ceramic', [22, 22, 24]), iron: mk.call('cast iron', [40, 40, 42]), alu: mk.call('aluminium', [176, 178, 180]),
          led: mk.call('LED diffuser', [255, 248, 228]) }
      end

      # Standard widths filling `len` with the fewest units (50 mm steps): [widths, leftover mm].
      def fill(len)
        n = [(len / 50.0).floor, 0].max
        best = [[]] + Array.new(n)
        (1..n).each do |k|
          STANDARD.each do |w|
            j = k - w / 50
            next if j.negative? || best[j].nil?

            best[k] = best[j] + [w] if best[k].nil? || best[j].size + 1 < best[k].size
          end
        end
        k = n
        k -= 1 while best[k].nil?
        [best[k].sort.reverse, len - k * 50]
      end

      # A layout from a brief, before any geometry: each run's units left to right as seen from the room. Run a lies on
      # the back wall from the corner of an L (or from a straight kitchen's left end), run b on the side wall of an L,
      # from its far end to the corner. Fixed units come first: L - corner, hob, fridge space, tall unit (sink on b);
      # straight - tall, fridge, 400, sink, 600 drawers, hob, which keeps a one-wall triangle inside the NKBA legs.
      # Standard widths fill the rest with the fewest units; a leftover of 150-299 mm becomes a bottle pull-out, one
      # under 150 a scribe filler (on an L's
      # side run it joins the corner filler). Wall units follow run a: a chimney unit over the hob, a bridge over the
      # fridge. Raises ArgumentError when the brief does not fit.
      def plan(layout: 'l_shape', run_a: 3900, run_b: 2600, sink_run: 'b', tall: true, fridge: true, wall_units: true, glass: true,
               codes: { a: 'A', b: 'B', wall: 'WA', tall: 'T' })
        l = layout == 'l_shape'
        sink_run = 'a' unless l
        tail = (fridge ? [[:fridge, 750.0]] : []) + (tall ? [[:tall, 600.0]] : [])
        if l
          head = [[:corner, CORNER_W], [:hob, 900.0]] + (sink_run == 'a' ? [[:drawers, 600.0], [:sink, 900.0]] : [])
          parts = head + tail
        else
          head = tail.reverse + [[:door, 400.0], [:sink, 900.0], [:drawers, 600.0], [:hob, 900.0]]
          parts = head + [[:door, 300.0]] # at least one unit beyond the hob for its landing
        end
        need = parts.sum(&:last)
        raise ArgumentError, "run_a #{run_a.round} mm is too short: #{parts.map { |k, w| "#{k} #{w.round}" }.join(' + ')} = #{need.round} mm" if run_a < need

        ws, left = fill(run_a - (l ? need : head.sum(&:last)))
        mid = ws.each_with_index.map { |w, i| [l && i.zero? && sink_run == 'b' ? :drawers : :door, w.to_f] }
        mid << [left >= 150 ? :pullout : :filler, left] if left.positive?
        a = l ? head + mid + tail : head + mid
        b = []
        if l
          fixed = [[:filler, CORNER_FILLER]] + (sink_run == 'b' ? [[:drawers, 600.0], [:sink, 900.0]] : [])
          need_b = CORNER_ZONE + fixed.sum(&:last)
          raise ArgumentError, "run_b #{run_b.round} mm is too short: corner #{CORNER_ZONE.round} + #{fixed.map { |k, w| "#{k} #{w.round}" }.join(' + ')} = #{need_b.round} mm" if run_b < need_b

          ws_b, left_b = fill(run_b - need_b)
          if left_b >= 150 then ws_b << left_b # a pull-out at the far end
          else fixed[0] = [:filler, CORNER_FILLER + left_b]
          end
          b = (fixed + ws_b.each_with_index.map { |w, i| [w < 300 ? :pullout : (i.zero? && sink_run == 'a' ? :drawers : :door), w.to_f] }).reverse
        end
        n = Hash.new(0)
        code = ->(pre) { "#{pre}#{n[pre] += 1}" }
        a = a.map { |k, w| { kind: k, w: w, code: (code.call(k == :tall ? codes[:tall] : codes[:a]) unless %i[fridge filler].include?(k)) } }
        b = b.reverse.map { |k, w| { kind: k, w: w, code: (code.call(codes[:b]) unless k == :filler) } }.reverse
        wall = []
        if wall_units
          glass_left = glass
          after = false
          wall = a.map do |u|
            k = case u[:kind]
                when :hob then after = true
                               :chimney
                when :fridge then :bridge
                when :tall then :none
                when :filler then :filler
                else
                  if after && glass_left
                    glass_left = false
                    :wall_glass
                  else
                    :wall
                  end
                end
            { kind: k, w: u[:w], code: (code.call(codes[:wall]) unless %i[none filler].include?(k)) }
          end
        end
        { layout: layout, sink_run: sink_run, a: a, b: b, wall: wall }
      end

      # Build a planned kitchen into ents. corner: [x, y] where run a's back wall starts (an L's inside corner); run a
      # runs +x with its back on y and fronts facing -y, run b has its back on x and runs -y away from the corner.
      # m: materials (see `materials`). Returns the facts: units by code, worktop, cut-outs, fittings, spans, corner.
      def build(ents, pl, m, corner: [0, 0], top: 860.0, wt: 40.0, depth: 560.0, wall_z: 1460.0, wall_h: 720.0, wall_d: 350.0, ceiling: 2700.0, shelves: true)
        cx, cy = corner
        l = pl[:layout] == 'l_shape'
        h = top - wt
        ih = h - 100 - 36
        wall_top = wall_z + wall_h
        f = { units: {}, corner: corner, layout: pl[:layout], sink_run: pl[:sink_run], leds: [] }
        cw = { carcass: m[:carcass], front: m[:front], hardware: m[:brass], plinth: m[:front] }
        up = { carcass: m[:carcass], front: m[:upper], hardware: m[:brass] }
        cab = lambda do |u, rot, at, s, uh, d, z, plinth, mats|
          n = u[:w] > 500 ? 2 : 1
          bays = case u[:kind]
                 when :corner then [{ w: 650, shelves: 1 }, { w: u[:w] - 650, shelves: 1, doors: 1, hinge: :right }] # door hung away from the corner
                 when :hob then [{ drawers: [ih / 2.0] * 2 }]
                 when :drawers then [{ drawers: [ih / 4.0, ih / 4.0, ih / 2.0] }]
                 when :sink, :chimney, :bridge then [{ doors: n }]
                 when :pullout then [{ drawers: [ih] }]
                 when :tall then [{ shelves: 5, doors: n }]
                 when :wall_glass then [{ doors: n, shelves: 1, style: :glass }]
                 else [{ doors: n, shelves: 1 }]
                 end
          c = Casework.cabinet(ents, 0, 0, u[:w], uh, d, bays: bays, plinth: plinth, materials: mats, name: "#{u[:code]} #{NAMES[u[:kind]]} #{u[:w].round}")
          c.transform!(place(rot, at, s, d, z))
          c.set_attribute('architect_ai', 'kitchen_unit', u[:code])
          f[:units][u[:code]] = { inst: c, kind: u[:kind], run: rot.zero? ? 'a' : 'b' }
          c
        end
        lay = ->(list) { s = 0.0; list.map { |u| s0 = s; s += u[:w]; [u, s0, s] } }
        pos_a, pos_b, pos_w = lay.call(pl[:a]), lay.call(pl[:b]), lay.call(pl[:wall])
        yb0 = cy - CORNER_ZONE - pl[:b].sum { |u| u[:w] } # far end of run b
        pos_a.each { |u, s0, _| cab.call(u, 0, [cx, cy], s0, u[:kind] == :tall ? wall_top : h, depth, 0, 100, cw) unless %i[fridge filler].include?(u[:kind]) }
        pos_b.each { |u, s0, _| cab.call(u, 90, [cx, yb0], s0, h, depth, 0, 100, cw) unless u[:kind] == :filler }
        counter = pos_a.reject { |u, _, _| %i[fridge tall].include?(u[:kind]) }
        f[:a_span] = [l ? cx + 600 : cx + counter.first[1], cx + counter.last[2]] # an L's back counter starts at the inside corner
        f[:b_span] = [yb0, cy - 600]
        wa0, wa1 = f[:a_span]
        f[:outline] = if l
                        [[cx, yb0], [cx + 600, yb0], [cx + 600, cy - 600], [wa1, cy - 600], [wa1, cy], [cx, cy]]
                      else
                        [[wa0, cy - 600], [wa1, cy - 600], [wa1, cy], [wa0, cy]]
                      end
        find = ->(list, kind) { list.find { |u, _, _| u[:kind] == kind } }
        hu, hs0, hs1 = find.call(pos_a, :hob)
        hob_c = [cx + (hs0 + hs1) / 2.0, cy - 290]
        sink_a = pl[:sink_run] == 'a'
        su, ss0, ss1 = find.call(sink_a ? pos_a : pos_b, :sink)
        sink_c = sink_a ? [cx + (ss0 + ss1) / 2.0, cy - 310] : [cx + 310, yb0 + (ss0 + ss1) / 2.0]
        sw = sink_a ? [740, 420] : [420, 740] # cut-out, x by y
        f[:cutouts] = [["Sink cut-out #{sw[0]} x #{sw[1]}", rrect(*sink_c, *sw, 20)], ['Hob cut-out 740 x 450', rrect(*hob_c, 740, 450, 5)]]
        f[:worktop] = worktop(ents, f[:outline], top, wt, f[:cutouts], material: m[:quartz])
        f[:top_cuts] = [cut_part!(f[:units][su[:code]][:inst], 'Top', rrect(*sink_c, sw[0] + 50, sw[1] + 50, 30), h - 30, h + 10),
                        cut_part!(f[:units][hu[:code]][:inst], 'Top', f[:cutouts][1][1], h - 30, h + 10)]
        f[:sink] = sink_bowl(ents, *sink_c, h, *(sink_a ? [760, 440] : [440, 760]), material: m[:steel])
        f[:tap] = sink_a ? tap(ents, sink_c[0], cy - 50, top, [0, -1], material: m[:steel]) : tap(ents, cx + 50, sink_c[1], top, [1, 0], material: m[:steel])
        f[:hob] = hob(ents, *hob_c, top, materials: { top: m[:hob], steel: m[:steel], brass: m[:brass], iron: m[:iron] })
        hood_z = top + 720 # canopy underside: 720 over the worktop, about 684 over the pan supports
        chimney = pl[:wall].any? { |u| u[:kind] == :chimney }
        f[:hood] = hood(ents, hob_c[0], cy, hood_z, chimney ? wall_top - 19 : ceiling, material: m[:steel], filter: m[:alu])
        pos_w.each do |u, s0, s1|
          case u[:kind]
          when :none then next
          when :filler
            g = ents.add_group
            g.name = 'Scribe filler (wall)'
            Casework.part(g.entities, "Scribe filler #{u[:w].round}", [cx + s0, cy - wall_d - 18, wall_z + 1, cx + s1, cy - wall_d, wall_top - 1], board: 'MR plywood + laminate',
                                                                                                                                          t: 18, len: wall_h - 2, wid: u[:w], material: m[:upper])
          when :chimney # its shutters run the wall-unit line across the hood; the flue and duct stay inside
            zc = hood_z + 300
            c = cab.call(u, 0, [cx, cy], s0, wall_top - zc, wall_d, zc, 0, up)
            flue = [[hob_c[0] - 162, cy - 262], [hob_c[0] + 162, cy - 262], [hob_c[0] + 162, cy + 1], [hob_c[0] - 162, cy + 1]]
            f[:chimney_cuts] = %w[Bottom Back].map { |p| cut_part!(c, p, flue, zc - 10, wall_top - 19) }
            f[:chimney] = c
            f[:duct_axis] = [hob_c[0], wall_top - 18 - 95]
            f[:duct] = duct(ents, hob_c[0], cy, f[:duct_axis][1], material: m[:steel])
          when :bridge
            cab.call(u, 0, [cx, cy], s0, 310, wall_d, wall_top - 310, 0, up)
          else
            cab.call(u, 0, [cx, cy], s0, wall_h, wall_d, wall_z, 0, up)
            f[:leds] << led_strip(ents, [cx + s0 + 30, cy - wall_d + 40], [cx + s1 - 30, cy - wall_d + 40], wall_z, material: m[:led])
          end
        end
        pos_a.each do |u, s0, s1|
          next unless u[:kind] == :filler

          g = ents.add_group
          g.name = 'Scribe filler'
          Casework.part(g.entities, "Scribe filler #{u[:w].round}", [cx + s0, cy - depth - 18, 101, cx + s1, cy - depth, h - 1], board: 'MR plywood + laminate',
                                                                                                                         t: 18, len: h - 102, wid: u[:w], material: m[:front])
        end
        fu = find.call(pos_a, :fridge)
        f[:fridge] = fridge(ents, cx + (fu[1] + fu[2]) / 2.0, cy, material: m[:steel]) if fu
        if l # corner: a blind panel over the blind bay, the filler on run b, the plinth returned round the corner
          n1 = f[:units][pl[:a][0][:code]][:inst]
          door_x = Casework.parts(n1, n1.transformation).select { |g, _| g.get_attribute(Casework::PART, 'part') =~ /shutter 1$/ }
                           .map { |g, tr| (tr * g.definition.bounds.min).x.to_mm }.min # tr already holds the part's own placement
          raise ArgumentError, 'corner unit has no shutter to clear' unless door_x
          door_x = door_x.round(1)
          fb, fs0, = find.call(pos_b, :filler)
          y_f = yb0 + fs0
          g = ents.add_group
          g.name = 'Corner blind panel and filler'
          Casework.part(g.entities, 'Blind panel', [cx, cy - depth - 18, 101, door_x - 2, cy - depth, h - 1], board: 'MR plywood + laminate', t: 18,
                                                                                                         len: h - 102, wid: door_x - 2 - cx, band: 'L1 L2 W1 W2', material: m[:front])
          Casework.part(g.entities, "Corner filler #{fb[:w].round}", [cx + depth, y_f, 101, cx + depth + 18, cy - depth - 18, h - 1], board: 'MR plywood + laminate', t: 18,
                                                                                                                                 len: h - 102, wid: cy - depth - 18 - y_f, band: 'L1 L2', material: m[:front])
          Casework.part(g.entities, 'Plinth return', [cx + depth - 68, y_f - 18, 0, cx + depth - 50, cy - depth + 50, 100], board: 'MR plywood', t: 18,
                                                                                                                    len: cy - depth + 50 - y_f + 18, wid: 100, band: 'L1', material: m[:front])
          f[:door_x] = door_x
        end
        # exposed carcass sides (run ends, beside the fridge space, beside the lower canopy and the bridge) are finished
        ends = lambda do |list, wall, side_run|
          list.each_with_index do |(u, _, _), i|
            rec = u[:code] && f[:units][u[:code]] or next
            next if %i[chimney bridge].include?(u[:kind])

            open = wall ? %i[chimney bridge none] : %i[fridge]
            prev = i.positive? ? list[i - 1][0][:kind] : nil
            nxt = list[i + 1] && list[i + 1][0][:kind]
            mat = wall ? m[:upper] : m[:front]
            finish_end!(rec[:inst], 'Side L', mat) if i.zero? ? (side_run || !l) : open.include?(prev)
            finish_end!(rec[:inst], 'Side R', mat) if !side_run && (nxt.nil? || open.include?(nxt))
          end
        end
        ends.call(pos_a, false, false)
        ends.call(pos_b, false, true)
        ends.call(pos_w, true, false)
        splashback(ents, :x, cy, l ? cx + 8 : wa0, wa1, top, wall_z, material: m[:tile])
        if l
          splashback(ents, :y, cx, yb0, cy - 8, top, wall_z, material: m[:tile])
          if shelves && pl[:wall].any? && pl[:b].any? { |u| u[:code] } # floating oak shelves over the side run's units (off where a window is)
            span = [yb0, cy - CORNER_ZONE - find.call(pos_b, :filler)[0][:w]]
            len = [1200.0, span[1] - span[0]].min
            len = 0 if len < 300 # too short for a shelf
            y0 = (span[0] + span[1] - len) / 2.0
            f[:shelves] = len.zero? ? [] : [1560, 1900].each_with_index.map do |z, k|
              Casework.part(ents, "Floating shelf #{k + 1}", [cx, y0, z, cx + 250, y0 + len, z + 30], board: 'Solid oak', t: 30, len: len, wid: 250, band: '-', material: m[:upper])
            end
          end
        end
        f
      end

      # Round exhaust duct (a 0.8 mm steel shell, diameter 2r) from inside the flue box straight back through the wall
      # behind it (wall_t), axis at height z; the wall needs a core hole of r + 5.
      def duct(ents, x, y_wall, z, r: 75, wall_t: 230, material: nil)
        ring = ->(y) { Shapes.circle(r, 24).reverse.map { |a, b| [x + a, y, z + b] } } # reversed: faces point outward
        Modify.solidify(Shapes.skin([ring.call(y_wall - 130), ring.call(y_wall + wall_t + 30)], cap: false), 0.8)
              .to_group(ents, material: material, name: 'Exhaust duct 150', smooth: true)
      end

      # Refrigerator (appliance by others) in a fridge space centred on x, back 20 off the wall at y_wall: cabinet, freezer
      # and fridge doors, bar handles.
      def fridge(ents, x, y_wall, material: nil)
        fr = ents.add_group
        fr.name = 'Refrigerator (appliance by others)'
        Shapes.rounded_box(700, 630, 1800, r_plan: 15, r_top: 15).translate(x, y_wall - 20 - 315, 0).to_group(fr.entities, material: material, name: 'Fridge cabinet')
        [[10, 1196], [1200, 1798]].each do |z0, z1|
          blk(x - 348, y_wall - 698, z0, x + 348, y_wall - 650, z1).to_group(fr.entities, material: material, name: 'Fridge door', smooth: false)
          Casework.handle(fr.entities, x - 285, y_wall - 698, z0 + (z1 - z0) / 2.0, [z1 - z0 - 200, 600].min, vertical: true, material: material)
        end
        fr
      end

      # Cut a world-space prism (plan polygon, z0..z1) out of a named part inside a unit, in the unit's own definition so
      # the boolean runs in one context; the part keeps its cut-list record. Returns the cut part (nil: no such part).
      def cut_part!(unit, part_name, poly, z0, z1)
        de = unit.definition.entities
        part = de.grep(Sketchup::Group).find { |g| g.name == part_name } or raise ArgumentError, "#{unit.name} has no part #{part_name}"
        tool = Shapes.extrude(poly, z1 - z0).translate(0, 0, z0).to_group(de, name: 'cut', smooth: false)
        tool.transform!(unit.transformation.inverse)
        Modify.boolean(:subtract, part, tool)
      end

      # An exposed carcass side finished like the fronts (the board record says so): a run end, a side beside the
      # hood or an appliance space.
      def finish_end!(unit, side, material)
        g = unit.definition.entities.grep(Sketchup::Group).find { |x| x.name == side } or return nil
        g.material = material
        g.set_attribute(Casework::PART, 'board', 'MR plywood + laminate (finished end)')
        g
      end

      # Stone worktop: the plan outline at top z, thickness t, minus the cut-outs [[name, polygon]]. One solid; its
      # cut-list record carries the net area measured from the solid.
      def worktop(ents, outline, z, t, cutouts, material: nil)
        top = Shapes.extrude(outline, t).translate(0, 0, z - t).to_group(ents, material: material, name: 'Worktop', smooth: false)
        cutouts.each do |_, poly|
          top = Modify.boolean(:subtract, top, Shapes.extrude(poly, t + 20).translate(0, 0, z - t - 10).to_group(ents, name: 'cut', smooth: false))
        end
        net = top.volume.to_f * (25.4**3) / t
        b = top.bounds
        { 'part' => 'Worktop', 'board' => 'Quartz', 't' => t, 'len' => b.width.to_mm.round(1), 'wid' => b.height.to_mm.round(1),
          'band' => 'front edges polished', 'grain' => '-', 'net_area_mm2' => net.round, 'cutouts' => cutouts.map(&:first).join(', ') }
          .each { |k, v| top.set_attribute(Casework::PART, k, v) }
        top
      end

      # Undermount sink bowl: an open rounded box (plan a x b outside, depth, corner radius r, bottom radius rb) built
      # as a surface and solidified inward to the steel gauge, with a strainer; its rim at z (the worktop underside).
      def sink_bowl(ents, cx, cy, z, a, b, depth: 200, r: 30, rb: 25, gauge: 1.2, material: nil)
        g = ents.add_group
        g.name = 'Sink bowl (undermount)'
        zb = z - depth
        rings = (0..4).map do |k|
          th = (90.0 * k / 4).degrees
          inset = rb * (1 - Math.sin(th))
          rrect(cx, cy, a - 2 * inset, b - 2 * inset, [r - inset, 1.0].max).map { |x, y| [x, y, zb + rb * (1 - Math.cos(th))] }
        end
        rings << rings.last.map { |x, y, _| [x, y, z] }
        shell = Shapes.skin(rings, cap: false)
        shell.add_face((0...rings.first.size).to_a.reverse) # the bottom, facing down; the top stays open
        Modify.solidify(shell, gauge).to_group(g.entities, material: material, name: 'Bowl, 1.2 mm stainless', smooth: true)
        Shapes.revolve([[0, 0], [45, 0], [45, 3], [35, 5], [0, 5]], segments: 32).translate(cx, cy, zb + gauge).to_group(g.entities, material: material, name: 'Strainer')
        g
      end

      # Gas hob (front faces -y): 8 mm black ceramic top w x d on the worktop at z, the body hanging into the cut-out,
      # 4 brass burner caps (revolved), cast-iron pan supports, 4 knobs on the front edge.
      def hob(ents, cx, cy, z, w: 860, d: 510, cut: [740, 450], materials: {})
        g = ents.add_group
        g.name = 'Gas hob, 4 burner'
        e = g.entities
        blk(cx - w / 2.0, cy - d / 2.0, z, cx + w / 2.0, cy + d / 2.0, z + 8).to_group(e, material: materials[:top], name: 'Hob top, 8 mm ceramic glass', smooth: false)
        blk(cx - cut[0] / 2.0 + 5, cy - cut[1] / 2.0 + 5, z - 60, cx + cut[0] / 2.0 - 5, cy + cut[1] / 2.0 - 5, z).to_group(e, material: materials[:steel], name: 'Hob body', smooth: false)
        [[-0.25, 0.2, 48], [0.25, 0.2, 40], [-0.25, -0.15, 40], [0.25, -0.15, 62]].each do |fx, fy, rr|
          Shapes.revolve([[0, 0], [rr + 10, 0], [rr + 10, 6], [rr, 10], [rr, 22], [rr - 6, 26], [0, 26]], segments: 40)
                .translate(cx + fx * w, cy + fy * d, z + 8).to_group(e, material: materials[:brass], name: 'Burner')
        end
        [-1, 1].each do |side| # one grate over each pair of burners: frame, a cross bar and fingers toward the burners
          gx0, gx1 = side.negative? ? [cx - w / 2.0 + 25, cx - 8] : [cx + 8, cx + w / 2.0 - 25]
          gy0, gy1 = cy - d / 2.0 + 30, cy + d / 2.0 - 20
          z0, z1 = z + 8, z + 36
          [[gx0, gy0, gx1, gy0 + 10], [gx0, gy1 - 10, gx1, gy1], [gx0, gy0, gx0 + 10, gy1], [gx1 - 10, gy0, gx1, gy1],
           [gx0, (gy0 + gy1) / 2.0 - 5, gx1, (gy0 + gy1) / 2.0 + 5]].each do |x0, y0, x1, y1|
            blk(x0, y0, z1 - 10, x1, y1, z1).to_group(e, material: materials[:iron], name: 'Pan support bar', smooth: false)
          end
          [[gx0, gy0], [gx1 - 10, gy0], [gx0, gy1 - 10], [gx1 - 10, gy1 - 10]].each do |x, y| # feet
            blk(x, y, z0, x + 10, y + 10, z1 - 10).to_group(e, material: materials[:iron], name: 'Pan support foot', smooth: false)
          end
        end
        4.times do |k|
          kx = cx - w / 2.0 + 120 + k * (w - 240) / 3.0
          Shapes.revolve([[0, 0], [20, 0], [20, 16], [15, 22], [0, 22]], segments: 24).translate(kx, cy - d / 2.0 + 28, z + 8)
                .to_group(e, material: materials[:steel], name: 'Knob')
        end
        g
      end

      # Chimney hood (front faces -y), back on the wall at y_wall: a 1.2 mm steel canopy w x d (50 mm rim tapering to
      # the flue, open below and above), its underside at z, an aluminium grease filter in the rim, and a 1 mm flue
      # cover up to top_z (the ceiling). Sheet-metal shells, so a section cuts them as sheet, not as a solid block.
      def hood(ents, cx, y_wall, z, top_z, w: 898, d: 550, flue: [320, 260], material: nil, filter: nil)
        g = ents.add_group
        g.name = 'Chimney hood'
        ring = ->(hw, y0, zz) { [[cx - hw, y0, zz], [cx + hw, y0, zz], [cx + hw, y_wall, zz], [cx - hw, y_wall, zz]] }
        canopy = Shapes.skin([ring.call(w / 2.0, y_wall - d, z), ring.call(w / 2.0, y_wall - d, z + 50), ring.call(flue[0] / 2.0, y_wall - flue[1], z + 300)], cap: false)
        Modify.solidify(canopy, 1.2).to_group(g.entities, material: material, name: 'Hood canopy, 1.2 mm steel', smooth: false)
        blk(cx - w / 2.0 + 6, y_wall - d + 6, z + 20, cx + w / 2.0 - 6, y_wall - 6, z + 23).to_group(g.entities, material: filter || material, name: 'Grease filter, aluminium', smooth: false)
        tube = Shapes.skin([ring.call(flue[0] / 2.0, y_wall - flue[1], z + 300), ring.call(flue[0] / 2.0, y_wall - flue[1], top_z)], cap: false)
        Modify.solidify(tube, 1.0).to_group(g.entities, material: material, name: 'Flue cover, 1 mm steel', smooth: false)
        g
      end

      # Gooseneck mixer tap on the worktop at (x, y, z): a turned body, the spout swept along a rise and a half-circle
      # reaching `reach` toward dir ([dx, dy], unit), and a side lever.
      def tap(ents, x, y, z, dir, reach: 200, rise: 300, material: nil)
        g = ents.add_group
        g.name = 'Mixer tap'
        Shapes.revolve([[0, 0], [28, 0], [28, 6], [22, 10], [22, 60], [0, 60]], segments: 32).translate(x, y, z).to_group(g.entities, material: material, name: 'Tap body')
        r = reach / 2.0
        at = ->(s, zz) { [x + dir[0] * s, y + dir[1] * s, zz] }
        path = [at.call(0, z + 60), at.call(0, z + rise)] + (1..11).map { |k| a = Math::PI * k / 12; at.call(r - r * Math.cos(a), z + rise + r * Math.sin(a)) } +
               [at.call(reach, z + rise), at.call(reach, z + rise - 50)]
        side = [-dir[1], dir[0], 0]
        Shapes.sweep(Shapes.circle(11, 16), path, up: side).to_group(g.entities, material: material, name: 'Spout')
        Shapes.sweep(Shapes.circle(6, 12), [[x, y, z + 45], [x + side[0] * 75, y + side[1] * 75, z + 70]], up: [0, 0, 1]).to_group(g.entities, material: material, name: 'Lever')
        g
      end

      # LED strip in a 16 x 7 aluminium profile under a wall unit, from p0 to p1 (plan, along x or y) at underside z.
      def led_strip(ents, p0, p1, z, material: nil)
        x0, x1 = [p0[0], p1[0]].minmax
        y0, y1 = [p0[1], p1[1]].minmax
        x0, x1 = x0 - 8, x1 + 8 if x0 == x1
        y0, y1 = y0 - 8, y1 + 8 if y0 == y1
        blk(x0, y0, z - 7, x1, y1, z).to_group(ents, material: material, name: 'LED strip', smooth: false)
      end

      # Running-bond tiles l x h (joint j, thickness t) over a wall band s0..s1, z0..z1. axis :x: wall face at y = face,
      # tiles toward -y; axis :y: wall face at x = face, tiles toward +x. Cut tiles at the ends; slivers under 20 mm
      # are left to the tiler. Every tile carries a record (the BOQ counts them).
      def splashback(ents, axis, face, s0, s1, z0, z1, l: 300, h: 75, j: 2, t: 8, material: nil)
        g = ents.add_group
        g.name = 'Splashback tiles'
        ((z1 - z0) / h).floor.times do |r|
          off = r.odd? ? l / 2.0 : 0.0
          a = s0 - off
          while a < s1
            lo, hi = [a + j / 2.0, s0].max, [a + l - j / 2.0, s1].min
            if hi - lo >= 20
              za, zb = z0 + r * h + j / 2.0, z0 + (r + 1) * h - j / 2.0
              box = axis == :x ? [lo, face - t, za, hi, face, zb] : [face, lo, za, face + t, hi, zb]
              Casework.part(g.entities, hi - lo < l - j - 0.5 ? 'Tile (cut)' : 'Tile', box, board: "Ceramic tile #{l} x #{h}", t: t, len: hi - lo, wid: h - j, material: material)
            end
            a += l
          end
        end
        g
      end

      # Square floor tiles (size, joint j, thickness t) laid from (x0, y0) and cut to the room; top at FFL 0.
      def floor_tiles(ents, x0, y0, x1, y1, size: 600, j: 2, t: 10, material: nil)
        g = ents.add_group
        g.name = 'Floor tiles'
        (x0...x1).step(size).each do |a|
          (y0...y1).step(size).each do |b|
            lo = [a + j / 2.0, b + j / 2.0]
            hi = [[a + size - j / 2.0, x1].min, [b + size - j / 2.0, y1].min]
            next if hi[0] - lo[0] < 20 || hi[1] - lo[1] < 20

            cut = hi[0] - lo[0] < size - j - 0.5 || hi[1] - lo[1] < size - j - 0.5
            Casework.part(g.entities, cut ? 'Floor tile (cut)' : 'Floor tile', [lo[0], lo[1], -t, hi[0], hi[1], 0], board: "Porcelain #{size} x #{size}", t: t,
                          len: hi[0] - lo[0], wid: hi[1] - lo[1], material: material)
          end
        end
        g
      end

      # Planning measures of a built kitchen, in its own coordinates: the work triangle at the NKBA centre fronts (run a
      # faces -y, run b faces +x), landings to the next fixture or the end of the counter, the hood over the pan supports
      # (the hob's highest point), the worktop to the first wall unit. Aisles depend on the room: pass them, or N/A.
      def planning(f, aisles: [])
        mm = ->(v) { v.to_mm }
        sink, hob = f[:sink].bounds, f[:hob].bounds
        sink_a = f[:sink_run] == 'a'
        front_a = ->(b) { [mm.call(b.center.x), mm.call(b.min.y)] }
        tri = f[:fridge] && [sink_a ? front_a.call(sink) : [mm.call(sink.max.x), mm.call(sink.center.y)], front_a.call(hob), front_a.call(f[:fridge].bounds)]
        land = lambda do |lo, hi, span, others| # others: [[start, end]] of the other fixtures on the same counter
          [lo - ([span[0]] + others.map(&:last).select { |e| e <= lo + 0.5 }).max, ([span[1]] + others.map(&:first).select { |s| s >= hi - 0.5 }).min - hi]
        end
        hx = [mm.call(hob.min.x), mm.call(hob.max.x)]
        if sink_a
          sx = [mm.call(sink.min.x), mm.call(sink.max.x)]
          sink_l, hob_l = land.call(*sx, f[:a_span], [hx]), land.call(*hx, f[:a_span], [sx])
        else
          sink_l, hob_l = land.call(mm.call(sink.min.y), mm.call(sink.max.y), f[:b_span], []), land.call(*hx, f[:a_span], [])
        end
        top = mm.call(f[:worktop].bounds.max.z)
        wall = f[:units].values.find { |u| %i[wall wall_glass].include?(u[:kind]) }
        { worktop_z: top, triangle: tri, sink_landing: sink_l, hob_landing: hob_l, hood_gap: mm.call(f[:hood].bounds.min.z) - mm.call(hob.max.z),
          wall_gap: wall && mm.call(wall[:inst].bounds.min.z) - top, aisles: aisles }
      end

      # Measure a kitchen against RULES. m: {worktop_z:, triangle: [sink, hob, fridge] plan points or nil, sink_landing:
      # [a, b], hob_landing: [a, b], hood_gap:, wall_gap: or nil, aisles: [mm, ...] or []}. Returns rows [rule, measured,
      # limit, source, PASS | FAIL | N/A]; N/A: not measurable here (no fridge, no wall units, no room).
      def check(m)
        legs = m[:triangle]&.each_with_index&.map { |p, i| q = m[:triangle][(i + 1) % 3]; Math.hypot(q[0] - p[0], q[1] - p[1]) }
        values = { 'Worktop height' => [m[:worktop_z]], 'Work triangle, each leg' => legs, 'Work triangle, total' => legs && [legs.sum],
                   'Sink landing, larger side' => [m[:sink_landing].max], 'Sink landing, smaller side' => [m[:sink_landing].min],
                   'Hob landing, larger side' => [m[:hob_landing].max], 'Hob landing, smaller side' => [m[:hob_landing].min],
                   'Hood above the hob' => [m[:hood_gap]], 'Worktop to wall unit' => m[:wall_gap] && [m[:wall_gap]], 'Work aisle' => m[:aisles] }
        RULES.map do |rule, lo, hi, src|
          v = values[rule]
          limit = if hi.nil? then ">= #{lo}"
                  elsif lo.zero? then "<= #{hi}"
                  else "#{lo}-#{hi}"
                  end
          next [rule, '-', limit, src, 'N/A'] if v.nil? || v.empty?

          ok = v.all? { |x| x >= lo - 0.5 && (hi.nil? || x <= hi + 0.5) }
          [rule, v.map(&:round).join(' / '), limit, src, ok ? 'PASS' : 'FAIL']
        end
      end
    end
  end
end
