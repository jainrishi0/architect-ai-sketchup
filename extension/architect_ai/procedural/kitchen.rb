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

      # A run of units, left to right as seen from the room: [{code:, name:, w:, bays: [...]}] or {w:} for a space
      # (an appliance, a filler). h: unit height incl. plinth; z: underside. Returns [[instance, s0, s1, code]].
      def run(ents, at, rot, units, h:, d:, z: 0, plinth: 100, materials: {})
        s = 0.0
        units.filter_map do |u|
          s0 = s
          s += u[:w]
          next unless u[:bays]

          c = Casework.cabinet(ents, 0, 0, u[:w], h, d, bays: u[:bays], plinth: plinth, materials: materials, name: u[:name])
          c.transform!(place(rot, at, s0, d, z))
          c.set_attribute('architect_ai', 'kitchen_unit', u[:code])
          [c, s0, s, u[:code]]
        end
      end

      # Cut a world-space prism (plan polygon, z0..z1) out of a named part inside a unit, in the unit's own definition so
      # the boolean runs in one context; the part keeps its cut-list record. Returns the cut part (nil: no such part).
      def cut_part!(unit, part_name, poly, z0, z1)
        de = unit.definition.entities
        part = de.grep(Sketchup::Group).find { |g| g.name == part_name } or return nil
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

      # The NKBA "centre front" of a fitting: its plan centre moved to the bounding-box face that looks into the room.
      def centre_front(ent, room_centre)
        b = ent.bounds
        c = b.center
        dx, dy = room_centre[0] - c.x.to_mm, room_centre[1] - c.y.to_mm
        if dx.abs > dy.abs
          [(dx.positive? ? b.max.x : b.min.x).to_mm, c.y.to_mm]
        else
          [c.x.to_mm, (dy.positive? ? b.max.y : b.min.y).to_mm]
        end
      end

      # Measure a kitchen against RULES. m: {worktop_z:, triangle: [sink, hob, fridge] plan points, sink_landing: [a, b],
      # hob_landing: [a, b], hood_gap:, wall_gap:, aisles: [mm, ...]}. Returns rows [rule, measured, limit, source, ok].
      def check(m)
        legs = m[:triangle].each_with_index.map { |p, i| q = m[:triangle][(i + 1) % 3]; Math.hypot(q[0] - p[0], q[1] - p[1]) }
        values = { 'Worktop height' => [m[:worktop_z]], 'Work triangle, each leg' => legs, 'Work triangle, total' => [legs.sum],
                   'Sink landing, larger side' => [m[:sink_landing].max], 'Sink landing, smaller side' => [m[:sink_landing].min],
                   'Hob landing, larger side' => [m[:hob_landing].max], 'Hob landing, smaller side' => [m[:hob_landing].min],
                   'Hood above the hob' => [m[:hood_gap]], 'Worktop to wall unit' => [m[:wall_gap]], 'Work aisle' => m[:aisles] }
        RULES.map do |rule, lo, hi, src|
          v = values[rule]
          ok = v.all? { |x| x >= lo - 0.5 && (hi.nil? || x <= hi + 0.5) }
          limit = if hi.nil? then ">= #{lo}"
                  elsif lo.zero? then "<= #{hi}"
                  else "#{lo}-#{hi}"
                  end
          [rule, v.map(&:round).join(' / '), limit, src, ok ? 'PASS' : 'FAIL']
        end
      end
    end
  end
end
