# frozen_string_literal: true

module ArchitectAI
  # The detail on drawings of any model, worked out from geometry and names alone (plain Ruby, no SketchUp, so it can
  # be tested outside it): the rooms a plan's walls enclose and what to call them, what is a door, a window or a
  # piece of furniture, the marks keyed to the opening schedule, and where labels go without running into each other.
  module ModelDetail
    # ------------------------------------------------------------------ names
    GENERIC = /\A(?:group|component|comp|untitled|object|mesh|solid|geometry|block|instance|copy|new|part|\d+)\b/i
    # building fabric: drawn and hatched, never labelled as an item
    FABRIC = /\b(?:walls?|slabs?|floors?|ceilings?|beams?|columns?|roofs?|plinths?|footings?|foundation|lintels?|parapets?|stairs?|steps?|ground|terrain|site|skirting|cornice|storey|level|building|house|plot|grid)\b/i
    ROOM_WORDS = /\b(?:master bed ?room|bed ?room|kids room|guest room|kitchen|pantry|toilet|bath(?:room)?|powder room|wash ?room|living(?: room)?|drawing room|family room|lounge|dining|study|office|work ?room|library|lobby|foyer|entrance|passage|corridor|hall|balcony|terrace|verandah|sit ?out|utility|wash area|store(?: room)?|puja|pooja|mandir|dress(?:ing)?|walk ?in|closet|garage|parking|home theat(?:re|er)|media room|gym|servant room|maid room|lift|staircase|reception|cabin|conference|meeting room|pantry)\b/i

    # a name as a reader would write it, or nil when it says nothing ("Group#12", "Component 3", "")
    def self.clean_name(s)
      t = s.to_s.gsub(/#\d+/, ' ').tr('_', ' ').gsub(/\s+/, ' ').strip
      return nil if t.empty? || t =~ GENERIC || t.length < 3

      t
    end

    def self.norm(words) = words.to_s.downcase.tr('_-', '  ').gsub(/(\d)([a-z])/, '\1 \2').gsub(/([a-z])(\d)/, '\1 \2')

    # door, window or ventilator from an instance's words; nil for a part of one (a handle, a sill, a hinge) or anything else
    def self.opening_kind(words)
      w = norm(words)
      return nil if w =~ /handle|knob|hinge|\block\b|latch|tower bolt|stopper|closer|\bsill\b|\bgrill|curtain|blind|\bpelmet|architrave|door ?stop|\bmat\b|wardrobe|cabinet|cupboard|shutter (?:of|for) (?:a )?(?:cabinet|wardrobe)/
      return 'ventilator' if w =~ /ventilator|\bvent\b|louv(?:re|er) window/
      return 'door' if w =~ /\bdoors?\b|\bdr\b|french window|main entrance|\bgate\b(?! valve)/
      return 'window' if w =~ /windows?\b|\bwin\b|casement|fixed glass|glazing unit|fenestration|\bbay\b/

      nil
    end

    # the room a set of items stands in, from what is in it: [name] or nil
    INFER = [
      [/\b(?:hob|cook ?top|cooker|chimney|kitchen|fridge|refrigerator|microwave|oven|dish ?washer)\b/, 'KITCHEN'],
      [/\b(?:shower|bath ?tub|bathtub|jacuzzi)\b/, 'BATH'],
      [/\b(?:wc|w c|toilet|commode|water closet|urinal|wash ?basin|vanity|bidet)\b/, 'TOILET'],
      [/\b(?:bed|cot|bunk)\b(?! ?side)(?! ?sheet)/, 'BEDROOM'],
      [/\bdining\b/, 'DINING'],
      [/\b(?:sofa|couch|tv unit|television|armchair|lounge chair|coffee table|centre table|center table|sectional)\b/, 'LIVING'],
      [/\b(?:desk|study|bookshelf|book shelf|workstation)\b/, 'STUDY'],
      [/\b(?:washing machine|washer|dryer|utility)\b/, 'UTILITY'],
      [/\b(?:wardrobe|dresser|dressing)\b/, 'DRESS'],
      [/\b(?:puja|pooja|mandir|temple)\b/, 'PUJA'],
      [/\b(?:car|scooter|bike)\b/, 'PARKING']
    ].freeze

    def self.room_name(named, items)
      named.each do |n|
        m = norm(n).match(ROOM_WORDS) or next
        t = clean_name(n)
        return (t && t.length <= 24 ? t : m[0]).upcase
      end
      words = items.map { |i| norm(i) }.join(' | ')
      INFER.each { |re, name| return name if words =~ re }
      nil
    end

    # ------------------------------------------------------------------ rooms from a plan
    Rooms = Struct.new(:list, :grid, :nx, :ny, :ox, :oy, :cell) do
      # the index of the room at plan point (x, y), or nil
      def at(x, y)
        i = ((x - ox) / cell).floor
        j = ((y - oy) / cell).floor
        return nil if i.negative? || j.negative? || i >= nx || j >= ny

        v = grid[(j * nx) + i]
        v&.positive? ? v - 1 : nil
      end
    end

    MIN_ROOM = 1.5e6 # mm2: smaller enclosed bits (a duct, the inside of a hollow column) are no room
    MAX_CELLS = 450_000

    # the rooms enclosed by barrier loops (cut walls, plugs across openings) inside box [x0, y0, x1, y1], mm: each
    # { area_m2:, at: [x, y] (the point furthest from any wall, for the tag), clear: mm to the nearest wall, bbox: }.
    # Raster: walls are filled into cells of 25 mm or more, grown one cell to seal hairline gaps between parts, the
    # outside flooded from the border; what is left, in pieces, are the rooms (their area measured without the growth)
    def self.rooms(barriers, box)
      x0, y0, x1, y1 = box
      cell = [[Math.sqrt((x1 - x0) * (y1 - y0) / MAX_CELLS.to_f), 25.0].max, 200.0].min
      nx = ((x1 - x0) / cell).ceil + 4
      ny = ((y1 - y0) / cell).ceil + 4
      ox = x0 - (2 * cell)
      oy = y0 - (2 * cell)
      wall = Array.new(nx * ny, false)
      barriers.each { |l| fill(wall, l, nx, ny, ox, oy, cell) if l.size >= 2 }
      seal = wall.dup # one cell of growth
      wall.each_with_index do |b, idx|
        next unless b

        i = idx % nx
        j = idx / nx
        [-1, 0, 1].each { |dj| [-1, 0, 1].each { |di| (ii = i + di).between?(0, nx - 1) && (jj = j + dj).between?(0, ny - 1) && (seal[(jj * nx) + ii] = true) } }
      end
      lab = Array.new(nx * ny, 0) # 0 unvisited, -1 outside, n room n
      comps = []
      (0...(nx * ny)).each do |s|
        next if seal[s] || lab[s] != 0

        cells = []
        border = false
        q = [s]
        lab[s] = -2
        until q.empty?
          c = q.pop
          cells << c
          i = c % nx
          j = c / nx
          border ||= i.zero? || j.zero? || i == nx - 1 || j == ny - 1
          [[i - 1, j], [i + 1, j], [i, j - 1], [i, j + 1]].each do |a, b|
            next unless a.between?(0, nx - 1) && b.between?(0, ny - 1)

            t = (b * nx) + a
            next if seal[t] || lab[t] != 0

            lab[t] = -2
            q << t
          end
        end
        if border
          cells.each { |c| lab[c] = -1 }
        else
          comps << cells
          cells.each { |c| lab[c] = comps.size }
        end
      end
      # give back the growth: free cells next to a room join it (two steps, never across a real wall)
      2.times do
        add = []
        lab.each_with_index do |v, c|
          next unless v.zero? && !wall[c]

          i = c % nx
          j = c / nx
          n = [[i - 1, j], [i + 1, j], [i, j - 1], [i, j + 1]].map { |a, b| a.between?(0, nx - 1) && b.between?(0, ny - 1) ? lab[(b * nx) + a] : 0 }.find(&:positive?)
          add << [c, n] if n
        end
        add.each { |c, n| lab[c] = n; comps[n - 1] << c }
      end
      dist = chamfer(lab, nx, ny)
      list = comps.each_with_index.filter_map do |cells, ci|
        area = cells.size * cell * cell
        is = cells.map { |c| c % nx }
        js = cells.map { |c| c / nx }
        bw = (is.max - is.min + 1) * cell
        bh = (js.max - js.min + 1) * cell
        next if area < MIN_ROOM || [bw, bh].min < 700

        best = cells.max_by { |c| dist[c] }
        { id: ci, area_m2: area / 1e6, at: [ox + ((best % nx) + 0.5) * cell, oy + ((best / nx) + 0.5) * cell], clear: dist[best] * cell / 3.0,
          bbox: [ox + (is.min * cell), oy + (js.min * cell), ox + ((is.max + 1) * cell), oy + ((js.max + 1) * cell)] }
      end
      keep = list.each_with_index.to_h { |r, i| [r[:id] + 1, i + 1] }
      grid = lab.map { |v| keep[v] || 0 }
      list.each_with_index { |r, i| r[:id] = i }
      Rooms.new(list, grid, nx, ny, ox, oy, cell)
    end

    # a loop (or a polyline of 2+ points) into the cells: its inside by scanline at cell centres, its edges sampled
    def self.fill(wall, l, nx, ny, ox, oy, cell)
      if l.size >= 3
        ys = l.map { |p| p[1] }
        j0 = [((ys.min - oy) / cell).floor, 0].max
        j1 = [((ys.max - oy) / cell).ceil, ny - 1].min
        (j0..j1).each do |j|
          yc = oy + ((j + 0.5) * cell)
          xs = []
          l.each_with_index do |a, k|
            b = l[k - 1]
            next if (a[1] > yc) == (b[1] > yc)

            xs << (a[0] + ((yc - a[1]) * (b[0] - a[0]) / (b[1] - a[1]).to_f))
          end
          xs.sort.each_slice(2) do |xa, xb|
            next unless xb

            ((((xa - ox) / cell) - 0.5).ceil..(((xb - ox) / cell) - 0.5).floor).each { |i| wall[(j * nx) + i] = true if i.between?(0, nx - 1) }
          end
        end
      end
      pairs = l.size >= 3 ? l.each_with_index.map { |a, k| [l[k - 1], a] } : l.each_cons(2).to_a
      # the edges themselves only for a line or a loop too thin for the scanline to catch (a sampled edge marks every
      # cell it touches: on a thick wall that would eat half a cell off each room)
      if l.size >= 3
        per = pairs.sum { |a, b| Math.hypot(b[0] - a[0], b[1] - a[1]) }
        area = l.each_with_index.sum { |a, k| (l[k - 1][0] * a[1]) - (a[0] * l[k - 1][1]) }.abs / 2.0
        return if area > per * cell * 1.5
      end
      pairs.each do |a, b|
        n = [(Math.hypot(b[0] - a[0], b[1] - a[1]) / (cell * 0.5)).ceil, 1].max
        (0..n).each do |s|
          i = ((a[0] + ((b[0] - a[0]) * s / n.to_f) - ox) / cell).floor
          j = ((a[1] + ((b[1] - a[1]) * s / n.to_f) - oy) / cell).floor
          wall[(j * nx) + i] = true if i.between?(0, nx - 1) && j.between?(0, ny - 1)
        end
      end
    end

    # distance of each room cell to the nearest non-room cell (chamfer 3-4, in thirds of a cell)
    def self.chamfer(lab, nx, ny)
      big = 1 << 30
      d = lab.map { |v| v.positive? ? big : 0 }
      fwd = [[-1, 0, 3], [0, -1, 3], [-1, -1, 4], [1, -1, 4]]
      bwd = [[1, 0, 3], [0, 1, 3], [1, 1, 4], [-1, 1, 4]]
      [[fwd, (0...ny), (0...nx)], [bwd, (ny - 1).downto(0), (nx - 1).downto(0)]].each do |mask, jr, ir|
        jr.each do |j|
          ir.each do |i|
            c = (j * nx) + i
            next if d[c].zero?

            mask.each do |di, dj, w|
              a = i + di
              b = j + dj
              v = a.between?(0, nx - 1) && b.between?(0, ny - 1) ? d[(b * nx) + a] + w : w
              d[c] = v if v < d[c]
            end
          end
        end
      end
      d
    end

    # ------------------------------------------------------------------ openings
    # marks keyed to the schedule: the same kind and size share a mark (D1, W1, V1), widest first; returns
    # [marks per opening, schedule rows [mark, kind, width, height, sill, count]]
    def self.marks(ops)
      key = ->(o) { [o[:kind], (o[:w] / 10.0).round * 10, (o[:h] / 10.0).round * 10, (o[:sill] / 10.0).round * 10] }
      groups = ops.group_by { |o| key.call(o) }
      rows = []
      %w[door window ventilator].each do |kind|
        groups.keys.select { |g| g[0] == kind }.sort_by { |g| [-g[1], -g[2], g[3]] }.each_with_index do |g, i|
          rows << ["#{kind[0].upcase}#{i + 1}", kind, g[1], g[2], g[3], groups[g].size]
        end
      end
      by = rows.to_h { |r| [[r[1], r[2], r[3], r[4]], r[0]] }
      [ops.map { |o| by[key.call(o)] }, rows]
    end

    # labels set in rows above a drawing so they do not overlap: items [[text, u, top, width]] (model mm) ->
    # [[text, u, top, row]], at most `max_rows` rows, the rest dropped (nearest the middle kept first)
    def self.label_rows(items, gap, max_rows = 4)
      rows = []
      items.sort_by { |_, u, _, _| u }.filter_map do |text, u, top, w|
        r = (0...max_rows).find { |i| rows[i].nil? || rows[i] + gap < u - (w / 2.0) }
        next unless r

        rows[r] = u + (w / 2.0)
        [text, u, top, r]
      end
    end
  end
end
