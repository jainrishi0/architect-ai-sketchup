# Architect AI Procedural Design Engine - architecture generators on the kernel (P5): straight and spiral stairs,
# railings, doors with lining, architraves and a clickable leaf, windows with frames, mullions and glazing.
# Each returns [group, facts]; the facts are the numbers a designer checks (riser, going, 2R+G, headroom, clear
# gaps, glazed area), measured from what was built. Design rules quoted are common practice, not a code claim.
module ArchitectAI
  module Procedural
    module Architecture
      module_function

      BLONDEL = (550..700).freeze # 2R + G, mm: the comfortable-stair rule of thumb

      def box(ents, x0, y0, z0, x1, y1, z1, material, name)
        Shapes.extrude([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], z1 - z0).translate(0, 0, z0).to_group(ents, material: material, name: name, smooth: false)
      end

      # Straight flight rising along +x from (x0, y0, z0), width along +y. Risers: the fewest that keep each riser at
      # or under max_riser; n risers, n - 1 treads, the top riser lands on the upper floor. Treads have a nosing.
      def stair_straight(ents, x0, y0, z0, width, rise, going: 270, max_riser: 175, nosing: 25, tread_t: 40, materials: {})
        n = (rise / max_riser.to_f).ceil
        r = rise / n.to_f
        g = ents.add_group
        g.name = "Straight stair #{n}R"
        e = g.entities
        mt, ms = materials[:tread], materials[:stringer] || materials[:tread]
        (n - 1).times do |i|
          zt = z0 + (i + 1) * r
          box(e, x0 + i * going - nosing, y0 + 40, zt - tread_t, x0 + (i + 1) * going, y0 + width - 40, zt, mt, "Tread #{i + 1}")
          box(e, x0 + i * going, y0 + 40, zt - r, x0 + i * going + 18, y0 + width - 40, zt - tread_t, ms, "Riser #{i + 1}")
        end
        run = (n - 1) * going
        k = r / going.to_f
        top = ->(x) { z0 + r + (x - x0) * k + 50 }        # 50 mm above the nosing line
        bot = ->(x) { top.call(x) - 330 }                  # a 330 mm deep stringer, measured vertically
        xe = x0 + run
        x_floor = x0 + (z0 - bot.call(x0)) / k             # where the stringer's underside meets the floor
        x_cap = xe - 50 / k # the top line reaches the upper floor here: the stringer stops flush with it, no trip edge
        prof = [[x0, z0], [x_floor, z0], [xe, bot.call(xe)], [xe, z0 + rise], [x_cap, z0 + rise], [x0, top.call(x0)]]
        [y0 + 40, y0 + width].each_with_index do |yy, i| # rotate the (x, z) profile up into the XZ plane, 40 mm thick
          Shapes.extrude(prof, 40).transform! { |px, py, pz| [px, yy - pz, py] }.to_group(e, material: ms, name: "Stringer #{i + 1}", smooth: false)
        end
        facts = { 'risers' => n, 'treads' => n - 1, 'riser_mm' => r.round(1), 'going_mm' => going, 'two_r_plus_g' => (2 * r + going).round(1),
                  'run_mm' => run, 'pitch_deg' => Math.atan(k).radians.round(1), 'blondel_ok' => BLONDEL.cover?(2 * r + going),
                  'nosing_line' => [[x0, y0, z0 + r], [xe, y0, z0 + rise]] }
        [g, facts]
      end

      # Spiral stair round a column at (cx, cy): wedge treads over `rotation` degrees. Walk-line going is measured at
      # 2/3 of the way out; headroom is a full turn of risers less the tread.
      def spiral_stair(ents, cx, cy, z0, rise, radius: 900, column_r: 60, rotation: 360, max_riser: 190, tread_t: 40, materials: {})
        n = (rise / max_riser.to_f).ceil
        r = rise / n.to_f
        step = rotation.to_f / n
        g = ents.add_group
        g.name = "Spiral stair #{n}R"
        e = g.entities
        Shapes.extrude(Shapes.circle(column_r, 32), rise + 900).translate(cx, cy, z0).to_group(e, material: materials[:column], name: 'Column', smooth: true)
        n.times do |i|
          a0, a1 = (i * step).degrees, ((i + 1) * step + 2).degrees # 2 degrees of overlap under the next tread
          arc = (0..8).map { |k| a0 + (a1 - a0) * k / 8 }
          poly = arc.map { |a| [cx + radius * Math.cos(a), cy + radius * Math.sin(a)] } + arc.reverse.map { |a| [cx + column_r * 0.9 * Math.cos(a), cy + column_r * 0.9 * Math.sin(a)] }
          zt = z0 + (i + 1) * r
          Shapes.extrude(poly, tread_t).translate(0, 0, zt - tread_t).to_group(e, material: materials[:tread], name: "Tread #{i + 1}", smooth: false)
        end
        walk = column_r + (radius - column_r) * 2 / 3.0
        per_turn = 360.0 / step
        facts = { 'risers' => n, 'riser_mm' => r.round(1), 'step_deg' => step.round(2), 'walkline_going_mm' => (walk * step.degrees).round(1),
                  'headroom_mm' => (per_turn * r - tread_t).round, 'two_r_plus_g' => (2 * r + walk * step.degrees).round(1) }
        [g, facts]
      end

      # Handrail swept along `path` (mm points) `height` above it, with round balusters spaced so the clear gap stays
      # at or under max_gap (100 mm, the child-safety rule of thumb).
      def railing(ents, path, height: 900, max_gap: 100, baluster_r: 12, rail_r: 25, materials: {})
        g = ents.add_group
        g.name = 'Railing'
        e = g.entities
        rail = path.map { |x, y, z| [x, y, z + height] }
        Shapes.sweep(Shapes.circle(rail_r, 24), rail).to_group(e, material: materials[:rail], name: 'Handrail')
        gaps = []
        posts = 0
        path.each_cons(2) do |a, b|
          len = Math.hypot(b[0] - a[0], b[1] - a[1])
          parts = (len / (max_gap + 2 * baluster_r)).ceil
          gaps << len / parts - 2 * baluster_r
          (parts + (b == path.last ? 1 : 0)).times do |k|
            t = k / parts.to_f
            x, y, z = (0..2).map { |c| a[c] + (b[c] - a[c]) * t }
            Shapes.extrude(Shapes.circle(baluster_r, 16), height - rail_r).translate(x, y, z).to_group(e, material: materials[:baluster], name: 'Baluster', smooth: true)
            posts += 1
          end
        end
        [g, { 'balusters' => posts, 'max_clear_gap_mm' => gaps.max.round(1), 'height_mm' => height }]
      end

      # Door in a wall whose inner face is y = y0 (wall from y0 - wall_t to y0): lining, architraves both faces and a
      # 40 mm leaf on three hinges that swings open on click. x0: left side of the clear opening.
      def door(ents, x0, y0, width: 900, height: 2100, wall_t: 230, leaf_t: 40, materials: {})
        g = ents.add_group
        g.name = "Door #{width.round} x #{height.round}"
        e = g.entities
        lt = 32
        mf, ml, mh = materials[:frame], materials[:leaf] || materials[:frame], materials[:hardware]
        box(e, x0 - lt, y0 - wall_t, 0, x0, y0, height + lt, mf, 'Lining jamb L')
        box(e, x0 + width, y0 - wall_t, 0, x0 + width + lt, y0, height + lt, mf, 'Lining jamb R')
        box(e, x0, y0 - wall_t, height, x0 + width, y0, height + lt, mf, 'Lining head')
        [y0, y0 - wall_t - 15].each_with_index do |yy, s| # architraves 60 x 15 on both faces
          box(e, x0 - lt - 60, yy, 0, x0 - lt, yy + 15, height + lt + 60, mf, "Architrave L #{s + 1}")
          box(e, x0 + width + lt, yy, 0, x0 + width + lt + 60, yy + 15, height + lt + 60, mf, "Architrave R #{s + 1}")
          box(e, x0 - lt - 60, yy, height + lt, x0 + width + lt + 60, yy + 15, height + lt + 60, mf, "Architrave head #{s + 1}")
        end
        lg = e.add_group
        ly0 = y0 - 10 - leaf_t
        box(lg.entities, x0 + 3, ly0, 10, x0 + width - 3, ly0 + leaf_t, height - 3, ml, 'Leaf')
        [250, height / 2.0, height - 250].each { |hz| box(lg.entities, x0 + 3, ly0 + leaf_t, hz - 50, x0 + 5, ly0 + leaf_t + 2, hz + 50, mh, 'Hinge') }
        Shapes.sweep(Shapes.circle(9, 12), [[x0 + width - 70, y0 - 10, 1050], [x0 + width - 70, y0 + 45, 1050], [x0 + width - 190, y0 + 45, 1050]]).to_group(lg.entities, material: mh, name: 'Lever')
        Casework.dc_hinge(Casework.to_comp(lg, g.name + ' leaf', [x0 + 3, ly0 + leaf_t, 0]), g.name + ' leaf', -95)
        [g, { 'clear_width_mm' => width, 'clear_height_mm' => height, 'leaf_mm' => [width - 6, height - 13, leaf_t] }]
      end

      # Window in a wall whose inner face is y = y0: an aluminium frame 50 x 70 with mullions/transoms dividing
      # panes_x x panes_y lights, 6 mm glass, and a 25 mm sill board projecting 30 mm into the room.
      def window(ents, x0, y0, sill, width: 1500, height: 1350, wall_t: 230, panes_x: 2, panes_y: 1, materials: {})
        g = ents.add_group
        g.name = "Window #{width.round} x #{height.round}"
        e = g.entities
        fw, fd = 50, 70
        yf = y0 - wall_t / 2.0 - fd / 2.0
        mf = materials[:frame]
        box(e, x0, yf, sill, x0 + fw, yf + fd, sill + height, mf, 'Frame L')
        box(e, x0 + width - fw, yf, sill, x0 + width, yf + fd, sill + height, mf, 'Frame R')
        box(e, x0 + fw, yf, sill, x0 + width - fw, yf + fd, sill + fw, mf, 'Frame bottom')
        box(e, x0 + fw, yf, sill + height - fw, x0 + width - fw, yf + fd, sill + height, mf, 'Frame top')
        lw = (width - 2 * fw - (panes_x - 1) * fw) / panes_x.to_f
        lh = (height - 2 * fw - (panes_y - 1) * fw) / panes_y.to_f
        (1...panes_x).each { |i| box(e, x0 + fw + i * lw + (i - 1) * fw, yf, sill + fw, x0 + fw + i * (lw + fw), yf + fd, sill + height - fw, mf, "Mullion #{i}") }
        (1...panes_y).each { |j| box(e, x0 + fw, yf, sill + fw + j * lh + (j - 1) * fw, x0 + width - fw, yf + fd, sill + fw + j * (lh + fw), mf, "Transom #{j}") }
        panes_x.times do |i|
          panes_y.times do |j|
            gx, gz = x0 + fw + i * (lw + fw), sill + fw + j * (lh + fw)
            box(e, gx, yf + fd / 2.0 - 3, gz, gx + lw, yf + fd / 2.0 + 3, gz + lh, materials[:glass], "Glass #{i + 1}-#{j + 1}")
          end
        end
        box(e, x0 - 30, y0 - wall_t / 2.0 + fd / 2.0, sill - 25, x0 + width + 30, y0 + 30, sill, materials[:sill] || mf, 'Sill board')
        [g, { 'lights' => panes_x * panes_y, 'glass_m2' => (panes_x * panes_y * lw * lh / 1e6).round(3),
              'glazed_ratio' => (panes_x * panes_y * lw * lh / (width * height)).round(3) }]
      end
    end
  end
end
