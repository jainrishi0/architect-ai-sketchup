# Architect AI Procedural Design Engine - neo-classical interior elements (P5; benchmark C).
# Wall panelling laid out by rule: picture-frame mouldings swept round closed loops (four true mitres), panels of
# equal width with equal margins in every wall segment, the dado tier under the upper tier, segments mirrored about
# the wall's axis. A chimney breast with a fireplace: firebox cut by the boolean kernel and lined with firebrick, a
# marble surround with fluted jambs, frieze and a moulded mantel shelf, a hearth sized to the opening, an overmantel
# mirror. A tray ceiling (soffit with its own cornice), a ceiling rose, a six-arm chandelier and wall sconces.
module ArchitectAI
  module Procedural
    module NeoClassical
      module_function

      # Profiles [[x across, y out of the wall], ...] for frame mouldings swept round a loop (x > 0 faces out of the frame)
      PANEL = [[-20, 0], [20, 0], [20, 5], [15, 9], [12, 15], [4, 18], [-6, 16], [-14, 10], [-20, 6]].freeze # 40 x 18 bolection
      ARCHITRAVE = [[-45, 0], [45, 0], [45, 12], [36, 18], [20, 22], [0, 24], [-20, 22], [-36, 16], [-45, 8]].freeze # 90 x 24
      MIRROR = [[-35, 0], [35, 0], [35, 10], [28, 22], [14, 30], [-6, 32], [-24, 26], [-35, 14]].freeze # 70 x 32
      SKIRTING = [[0, 0], [20, 0], [20, 140], [16, 148], [12, 158], [10, 168], [6, 180], [0, 180]].freeze # 20 x 180, on a wall run
      MANTEL_BED = [[0, 0], [6, 0], [6, 6], [14, 12], [24, 26], [30, 40], [0, 40]].freeze # under the mantel shelf

      # A wall seen from the room: o the point at s = 0, z = 0 on its face, u the direction of s (left to right), n into
      # the room. Points: pt(w, s, z, d) = o + u s + z + n d.
      def wall(o, u, n, len) = { o: o, u: u, n: n, len: len }

      def pt(w, s, z, d = 0) = [0, 1, 2].map { |i| w[:o][i] + w[:u][i] * s + w[:n][i] * d + (i == 2 ? z : 0) }

      # A picture frame on wall w with its outer edge at s0..s1, z0..z1: the profile (half-width hw) swept round a
      # closed loop at the frame's centreline, standing out of the wall along n.
      def frame(ents, w, s0, s1, z0, z1, profile: PANEL, name: 'Panel moulding', material: nil)
        hw = profile.map(&:first).max
        raise ArgumentError, "#{name} #{(s1 - s0).round} x #{(z1 - z0).round} is too small for its #{2 * hw} moulding" if s1 - s0 <= 2 * hw + 20 || z1 - z0 <= 2 * hw + 20
        loop = [[s0 + hw, z0 + hw], [s1 - hw, z0 + hw], [s1 - hw, z1 - hw], [s0 + hw, z1 - hw]].map { |s, z| pt(w, s, z) }
        Shapes.sweep(profile, loop, up: w[:n], closed: true).to_group(ents, material: material, name: name, smooth: false)
      end

      # Panels in one wall segment a..b: n of equal width, margin m at both ends and gap g between them, none wider
      # than pmax. Returns [[s0, s1], ...].
      def layout(a, b, m: 100, g: 100, pmax: 1000)
        n = [((b - a - 2 * m + g).to_f / (pmax + g)).ceil, 1].max
        w = (b - a - 2 * m - (n - 1) * g).to_f / n
        Array.new(n) { |i| [a + m + i * (w + g), a + m + i * (w + g) + w] }
      end

      # Panelling of one wall: segments [[a, b], ...] for both tiers, extra [[a, b, z0, z1]] single panels (under a
      # window, over a door). Returns the frames and the layout facts for the checks.
      def panelling(ents, w, segments, lower:, upper:, extra: [], material: nil)
        g = ents.add_group
        g.name = 'Wall panelling'
        rows = []
        segments.each do |a, b|
          layout(a, b).each do |s0, s1|
            [lower, upper].each { |z0, z1| frame(g.entities, w, s0, s1, z0, z1, material: material); rows << [s0, s1, z0, z1, a, b] }
          end
        end
        extra.each { |s0, s1, z0, z1| frame(g.entities, w, s0, s1, z0, z1, material: material); rows << [s0, s1, z0, z1, nil, nil] }
        [g, rows]
      end

      # Chimney breast (bx0..bx1 on a north wall at y_wall, projecting `proj` into the room, full height h) with the
      # fireplace on its face: firebox fw x fh cut back `fd` and lined with 50 mm firebrick, cast-iron basket, marble
      # surround (fluted jambs jw wide, frieze, moulded mantel shelf), marble hearth hw x hd, overmantel mirror.
      def fireplace(ents, bx0, bx1, y_wall, proj, h, fw: 900, fh: 900, fd: 400, jw: 200, hearth: [1600, 600], materials: {})
        mw, mm_, mi, mg = materials[:wall], materials[:marble], materials[:iron], materials[:mirror]
        cx = (bx0 + bx1) / 2.0
        yf = y_wall - proj # the breast's face
        breast = Kitchen.blk(bx0, yf, 0, bx1, y_wall, h).to_group(ents, material: mw, name: 'Chimney breast', smooth: false)
        cut = Kitchen.blk(cx - fw / 2.0, yf - 10, -10, cx + fw / 2.0, yf + fd, fh).to_group(ents, name: 'cut', smooth: false)
        breast = Modify.boolean(:subtract, breast, cut)
        g = ents.add_group
        g.name = 'Fireplace'
        e = g.entities
        lb = 50 # firebrick lining: back and both cheeks
        Kitchen.blk(cx - fw / 2.0, yf + fd - lb, 0, cx + fw / 2.0, yf + fd, fh).to_group(e, material: materials[:firebrick], name: 'Firebrick back', smooth: false)
        [[cx - fw / 2.0, cx - fw / 2.0 + lb], [cx + fw / 2.0 - lb, cx + fw / 2.0]].each_with_index do |(x0, x1), i|
          Kitchen.blk(x0, yf, 0, x1, yf + fd - lb, fh).to_group(e, material: materials[:firebrick], name: "Firebrick cheek #{i + 1}", smooth: false)
        end
        (0..6).each do |k| # basket: 7 cast-iron bars on two cradles
          bx = cx - 240 + k * 80
          Kitchen.blk(bx - 8, yf + 90, 120, bx + 8, yf + 300, 136).to_group(e, material: mi, name: 'Basket bar', smooth: false)
        end
        [cx - 250, cx + 250].each { |x| Kitchen.blk(x - 10, yf + 80, 0, x + 10, yf + 310, 120).to_group(e, material: mi, name: 'Basket cradle', smooth: false) }
        # surround: fluted jambs, frieze, mantel shelf with a bed moulding under it
        jh, sz = fh + 150, 60
        [cx - fw / 2.0 - jw, cx + fw / 2.0].each_with_index do |x0, i|
          Kitchen.blk(x0, yf - 40, 0, x0 + jw, yf, jh).to_group(e, material: mm_, name: "Jamb #{i + 1}", smooth: false)
          fp = Patterns.fluted_panel(e, jw - 40, jh - 200, pitch: 20, depth: 5, t: 10, material: mm_)
          fp.name = "Jamb fluting #{i + 1}"
          fp.transform!(Geom::Transformation.translation(Procedural.pt([x0 + 20 + (jw - 40 - ((jw - 40) / 20).floor * 20) / 2.0, yf - 40, 100])))
        end
        Kitchen.blk(cx - fw / 2.0, yf - 40, fh, cx + fw / 2.0, yf, jh).to_group(e, material: mm_, name: 'Frieze', smooth: false)
        sx0, sx1 = cx - fw / 2.0 - jw - 70, cx + fw / 2.0 + jw + 70
        shelf = Kitchen.blk(sx0, yf - 200, jh, sx1, yf, jh + sz).to_group(e, material: mm_, name: 'Mantel shelf', smooth: false)
        Patterns.moulding(e, [[cx + fw / 2.0 + jw, yf, jh - 40], [cx + fw / 2.0 + jw, yf - 40, jh - 40], [cx - fw / 2.0 - jw, yf - 40, jh - 40], [cx - fw / 2.0 - jw, yf, jh - 40]],
                          MANTEL_BED, material: mm_, name: 'Mantel bed moulding')
        hearth_g = Kitchen.blk(cx - hearth[0] / 2.0, yf - hearth[1], 0, cx + hearth[0] / 2.0, yf, 30).to_group(e, material: mm_, name: 'Hearth', smooth: false)
        mirror_w = Kitchen.blk(cx - 560, yf - 6, jh + sz + 260, cx + 560, yf, jh + sz + 260 + 1300).to_group(e, material: mg, name: 'Overmantel mirror glass', smooth: false)
        mw_ = wall([bx0, yf, 0], [1, 0, 0], [0, -1, 0], bx1 - bx0)
        frame(e, mw_, cx - bx0 - 600, cx - bx0 + 600, jh + sz + 220, jh + sz + 220 + 1380, profile: MIRROR, name: 'Mirror frame', material: materials[:gilt])
        [g, { breast: breast, face_y: yf, opening: [cx - fw / 2.0, cx + fw / 2.0, fh], hearth: hearth_g, shelf: shelf, mirror: mirror_w,
              shelf_z: jh + sz, hearth_size: hearth }]
      end

      # Ceiling rose (diameter d) on the ceiling at z: a turned profile with a bead and a centre boss, facing down.
      def ceiling_rose(ents, cx, cy, z, d: 600, material: nil)
        r = d / 2.0
        prof = [[0, 0], [r, 0], [r, -8], [r - 12, -14], [r - 30, -16], [r - 40, -26], [r - 70, -30], [r - 90, -40], [r * 0.45, -44],
                [r * 0.4, -54], [r * 0.3, -58], [r * 0.18, -70], [0, -78]]
        Shapes.revolve(prof, segments: 64).translate(cx, cy, z).to_group(ents, material: material, name: 'Ceiling rose', smooth: true)
      end

      # Six-arm chandelier hanging from (cx, cy, z_top) with its candles at z_c: rod, turned column, S-curved arms,
      # candle cups and candles (the light rig reads each 'Chandelier candle'). Returns the group.
      def chandelier(ents, cx, cy, z_top, z_c, arms: 6, reach: 380, material: nil, candle: nil)
        g = ents.add_group
        g.name = 'Chandelier'
        e = g.entities
        col_top = z_c + 60
        Shapes.sweep(Shapes.circle(7, 12), [[cx, cy, z_top], [cx, cy, col_top + 60]], up: [1, 0, 0]).to_group(e, material: material, name: 'Rod')
        Shapes.revolve([[0, 0], [30, 0], [42, 20], [30, 50], [18, 90], [34, 140], [55, 170], [40, 200], [16, 230], [22, 250], [0, 260]], segments: 40)
              .translate(cx, cy, col_top - 200).to_group(e, material: material, name: 'Column') # column col_top - 200 .. col_top + 60
        arms.times do |k|
          a = 2 * Math::PI * k / arms
          d = [Math.cos(a), Math.sin(a)]
          at = ->(s, zz) { [cx + d[0] * s, cy + d[1] * s, zz] }
          path = (0..10).map { |i| t = i / 10.0; at.call(40 + (reach - 40) * t, col_top - 160 + 120 * Math.sin(Math::PI * t) - 40 * t) } + [at.call(reach, z_c - 30)]
          Shapes.sweep(Shapes.circle(8, 10), path, up: [-d[1], d[0], 0]).to_group(e, material: material, name: 'Arm')
          Shapes.revolve([[0, 0], [14, 0], [36, 18], [30, 26], [16, 22], [16, 30], [0, 30]], segments: 24).translate(*at.call(reach, z_c - 30)).to_group(e, material: material, name: 'Candle cup')
          Shapes.revolve([[0, 0], [11, 0], [11, 90], [0, 96]], segments: 16).translate(*at.call(reach, z_c)).to_group(e, material: candle, name: 'Chandelier candle')
        end
        g
      end

      # Wall sconce on wall w at (s, z): back plate, swept arm, candle cup and candle ('Wall sconce' for the light rig).
      def sconce(ents, w, s, z, material: nil, candle: nil)
        g = ents.add_group
        g.name = 'Wall sconce'
        e = g.entities
        n = w[:n]
        plate = Shapes.revolve([[0, 0], [45, 0], [45, 8], [30, 16], [0, 18]], segments: 32)
        tr = Geom::Transformation.new(Procedural.pt(pt(w, s, z)), Geom::Vector3d.new(*n)) # plate axis out of the wall
        plate.to_group(e, material: material, name: 'Back plate').transform!(tr)
        path = [pt(w, s, z, 15), pt(w, s, z + 40, 120), pt(w, s, z + 60, 200)]
        Shapes.sweep(Shapes.circle(7, 10), path, up: w[:u]).to_group(e, material: material, name: 'Arm')
        top = pt(w, s, z + 60, 200)
        Shapes.revolve([[0, 0], [12, 0], [32, 16], [26, 22], [14, 20], [14, 26], [0, 26]], segments: 24).translate(*top).to_group(e, material: material, name: 'Candle cup')
        Shapes.revolve([[0, 0], [11, 0], [11, 120], [0, 126]], segments: 16).translate(top[0], top[1], top[2] + 20).to_group(e, material: candle, name: 'Sconce candle')
        g
      end
    end
  end
end
