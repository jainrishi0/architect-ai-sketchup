# frozen_string_literal: true

module ArchitectAI
  # An executive office's architecture and dressing, as read from the owner's reference (2026-12-09): the back wall as a
  # run of lit shelving, a plain veneer panel, a fluted panel, two stone panels with a light slit and a wall lamp between
  # them, a pier and a niche with framed art over a low cabinet with a tripod lamp; a window wall with blinds; and the
  # things on the desk and the low table. Asked for with finishes 'back_wall' => 'executive office wall'. Room-local mm:
  # x across, the back wall's face at y = d, everything standing out toward -y. Fittings are named so that the renderers
  # hang lights in them (blender_link.rb, vray_lights.rb): Recessed downlight, LED strip, Backlight strip, Table lamp.
  module OfficeRoom
    def self.wanted?(f) = f['back_wall'].to_s.include?('executive office')

    # Everything of the room that is not loose furniture. plan: the layout (to find the desk and the low table).
    def self.build(g, model, f, w, d, top, plan)
      fin = ->(rgb, **o) { RoomGenerator.finish(model, rgb, **o) }
      wood = fin.call(f['feature_colour'] || [62, 44, 32], roughness: 0.45, label: 'dark walnut veneer') # plain: the library's veneer image runs across, the reference's grain runs up
      stone = fin.call(f['stone_colour'] || [112, 106, 98], set: 'concrete_floor_02', roughness: 0.8)
      black = fin.call([22, 22, 22], roughness: 0.5, label: 'black metal')
      brass = fin.call([181, 148, 82], roughness: 0.3, metallic: 1.0, label: 'brass')
      glow = fin.call([255, 226, 180], roughness: 0.9, label: 'lit diffuser')
      zt = top - 300.0 # under the ceiling band
      ents = g.entities
      box = ->(name, x0, y0, z0, x1, y1, z1, mat, into = ents) { Procedural::Kitchen.blk(x0, y0, z0, x1, y1, z1).to_group(into, material: mat, name: name, smooth: false) }
      built = []
      k = w / 5400.0 # the reference's wall is 5400 wide: its parts keep their share of any width
      xs = [0, 150, 1900, 2800, 3250, 4500, 4700, 5400].map { |v| v * k }
      # 1. the wall's skin behind everything
      box.call('Back wall veneer', xs[1], d - 18, 0, w, d, zt, wood)
      box.call('Wall return', 0, d - 18, 0, xs[1], d, zt, fin.call(f['wall_colour'] || [150, 138, 124], roughness: 0.85))
      # 2. the shelving: two bays, four lit shelves over a closed base
      sg = ents.add_group.tap { |x| x.name = 'Office shelving' }
      se = sg.entities
      x0, x1, dep = xs[1], xs[2], 350.0
      mid = (x0 + x1) / 2.0
      levels = [460.0, 1000.0, 1540.0, 2080.0, zt]
      [[x0, x0 + 30], [mid - 15, mid + 15], [x1 - 30, x1]].each { |a, b| box.call('Shelf upright', a, d - dep, 0, b, d - 18, zt, wood, se) }
      box.call('Base cabinet', x0 + 30, d - dep + 12, 0, x1 - 30, d - 18, levels[0] - 30, wood, se)
      levels.each { |z| box.call('Shelf', x0 + 30, d - dep, z - 30, x1 - 30, d - 18, z, wood, se) }
      [[x0 + 30, mid - 15], [mid + 15, x1 - 30]].each_with_index do |(a, b), bay|
        levels.each_cons(2).with_index do |(z0, z1), row|
          lg = se.add_group.tap { |x| x.name = 'LED strip' } # under the shelf above, at the back: it washes the back panel
          Procedural::Kitchen.blk(a + 25, d - 70, z1 - 42, b - 25, d - 58, z1 - 30).to_group(lg.entities, material: glow, name: 'Diffuser', smooth: false)
          dress(se, model, fin, a, b, d - dep + 40, z0, (z1 - z0) - 60, bay * 4 + row)
        end
      end
      built << 'office shelving'
      # 3. the plain panel needs nothing more; 4. the fluted panel: half-round slats
      n = ((xs[4] - xs[3]) / 30.0).floor
      fg = ents.add_group.tap { |x| x.name = 'Fluted panel' }
      n.times do |i|
        cx = xs[3] + (xs[4] - xs[3]) * (i + 0.5) / n
        half = (0..6).map { |q| [cx + 11 * Math.cos(Math::PI * q / 6), d - 18 - 14 * Math.sin(Math::PI * q / 6)] }
        Procedural::Shapes.extrude(half, zt).to_group(fg.entities, material: wood, name: 'Flute', smooth: true)
      end
      built << 'fluted panel'
      # 5. two stone panels, a light slit between them, a joint low down, a wall lamp on the right one
      slit = xs[4] + (xs[5] - xs[4]) * 0.40
      [[xs[4], slit - 9], [slit + 9, xs[5]]].each { |a, b| [[0, 330], [336, zt]].each { |z0, z1| box.call('Stone panel', a, d - 42, z0, b, d - 18, z1, stone) } }
      bl = ents.add_group.tap { |x| x.name = 'Backlight strip' }
      bl.set_attribute('architect_ai', 'shine', [0, -1, 0])
      Procedural::Kitchen.blk(slit - 5, d - 30, 0, slit + 5, d - 24, zt).to_group(bl.entities, material: glow, name: 'Diffuser', smooth: false)
      lx = (slit + 9 + xs[5]) / 2.0
      box.call('Wall lamp rod', lx - 6, d - 60, 1150, lx + 6, d - 48, 2050, black)
      box.call('Wall lamp plate', lx - 28, d - 56, 1480, lx + 28, d - 42, 1680, black)
      disc = Procedural::Shapes.revolve([[0, 0], [95, 0], [95, 10], [0, 10]], segments: 32).to_group(ents, material: brass, name: 'Wall lamp disc')
      disc.transform!(Geom::Transformation.translation(Geom::Vector3d.new(lx.mm, (d - 66).mm, 1580.mm)) * Geom::Transformation.rotation(ORIGIN, X_AXIS, 90.degrees))
      tl = ents.add_group.tap { |x| x.name = 'Table lamp' } # the renderer hangs a small warm lamp at its top
      Procedural::Kitchen.blk(lx - 10, d - 100, 1560, lx + 10, d - 80, 1590).to_group(tl.entities, material: glow, name: 'Lamp', smooth: false)
      built << 'stone panels with a light slit' << 'wall lamp'
      # 6. the pier; 7. the niche: a lit top, framed art, a low cabinet, a tripod lamp
      box.call('Pier', xs[5], d - 80, 0, xs[6], d - 18, zt, wood)
      ng = ents.add_group.tap { |x| x.name = 'LED strip' }
      Procedural::Kitchen.blk(xs[6] + 30, d - 70, zt - 14, w - 30, d - 58, zt - 2).to_group(ng.entities, material: glow, name: 'Diffuser', smooth: false)
      ax = (xs[6] + w) / 2.0
      box.call('Art frame', ax - 310, d - 50, 1050, ax + 310, d - 26, 1950, fin.call([214, 208, 198], roughness: 0.6, label: 'frame'))
      box.call('Art', ax - 262, d - 54, 1098, ax + 262, d - 50, 1902, fin.call([24, 22, 20], roughness: 0.7, label: 'artwork'))
      box.call('Art figure', ax - 120, d - 56, 1180, ax + 120, d - 54, 1600, fin.call([150, 138, 120], roughness: 0.8, label: 'artwork'))
      box.call('Low cabinet', xs[5] + 40, d - 470, 0, w - 20, d - 18, 720, wood)
      box.call('Low cabinet top', xs[5] + 30, d - 480, 720, w - 20, d - 18, 750, wood)
      tripod(ents, model, fin, xs[5] + 260, d - 250, 750, black, glow)
      built << 'niche with framed art' << 'low cabinet' << 'tripod lamp'
      [0.2, 0.5, 0.8].each do |fx| # the main ceiling's own row of downlights, in front of the band
        dl = ents.add_group.tap { |q| q.name = 'Recessed downlight' }
        Procedural::Shapes.extrude(Procedural::Shapes.circle(40, 16), 4).translate(w * fx, d - 1900, top - 4).to_group(dl.entities, material: glow, name: 'Lamp')
      end
      built << 'ceiling downlights'
      window_wall(ents, model, fin, d, zt, black) if f['window_wall'].to_s.include?('left')
      built << 'window wall with blinds' if f['window_wall'].to_s.include?('left')
      desk = plan.find { |p| p['kind'] == 'desk' && p['y'] }
      desk_things(ents, model, fin, desk['x'], desk['y'] - 850, desk['size'][0], black, brass) && (built << 'desk things') if desk
      ct = plan.find { |p| p['kind'] == 'coffee_table' && p['y'] }
      tray(ents, model, fin, ct['x'], ct['y'], black) && (built << 'tray, decanter and glass') if ct
      built
    end

    # A shelf's dressing, by its number: books, frames, vases and small sculptures in the reference's quiet colours.
    def self.dress(ents, model, fin, a, b, y, z, room, n)
      paper = fin.call([222, 214, 200], roughness: 0.8, label: 'book')
      dark = fin.call([30, 28, 26], roughness: 0.6, label: 'object')
      green = fin.call([62, 84, 52], roughness: 0.9, label: 'leaf')
      box = ->(name, x0, y0, z0, x1, y1, z1, mat) { Procedural::Kitchen.blk(x0, y0, z0, x1, y1, z1).to_group(ents, material: mat, name: name, smooth: false) }
      books = lambda do |x, count, h|
        count.times { |i| box.call('Book', x + i * 34, y, z, x + i * 34 + 28, y + 170, z + h - (i % 3) * 18, i.odd? ? paper : dark) }
      end
      stack = ->(x, count) { count.times { |i| box.call('Book flat', x, y, z + i * 26, x + 230 - i * 12, y + 170, z + i * 26 + 22, i.even? ? paper : dark) } }
      vase = lambda do |x, h, mat|
        Procedural::Shapes.revolve([[0, 0], [38, 0], [52, h * 0.35], [30, h * 0.8], [22, h], [0, h]], segments: 24).translate(x, y + 90, z).to_group(ents, material: mat, name: 'Vase')
      end
      plant = lambda do |x, h|
        vase.call(x, h * 0.45, dark)
        Procedural::Shapes.revolve([[0, 0], [70, h * 0.15], [95, h * 0.35], [60, h * 0.55], [0, h * 0.6]], segments: 12).translate(x, y + 90, z + h * 0.4).to_group(ents, material: green, name: 'Plant')
      end
      frame = lambda do |x, fw, fh|
        box.call('Frame', x, y + 150, z, x + fw, y + 168, z + fh, paper)
        box.call('Print', x + 22, y + 146, z + 22, x + fw - 22, y + 150, z + fh - 22, dark)
      end
      disc = lambda do |x, r|
        dg = Procedural::Shapes.revolve([[r * 0.2, 0], [r, 0], [r, 26], [r * 0.2, 26]], segments: 28).to_group(ents, material: dark, name: 'Reel')
        dg.transform!(Geom::Transformation.translation(Geom::Vector3d.new(x.mm, (y + 110).mm, (z + r + 40).mm)) * Geom::Transformation.rotation(ORIGIN, X_AXIS, 90.degrees))
        box.call('Reel stand', x - 90, y + 60, z, x + 90, y + 160, z + 40, dark)
      end
      wide = b - a
      case n
      when 3 then books.call(a + 40, 5, room * 0.62)
                  disc.call(a + wide * 0.68, room * 0.22)
      when 2 then disc.call(a + wide * 0.5, room * 0.30)
      when 1 then frame.call(a + wide * 0.30, 230, room * 0.62)
                  stack.call(a + wide * 0.22, 2)
                  books.call(a + wide * 0.76, 2, room * 0.45)
      when 0 then stack.call(a + wide * 0.34, 2)
                  vase.call(a + wide * 0.75, room * 0.5, dark)
      when 7 then frame.call(a + wide * 0.26, 270, room * 0.78)
                  plant.call(a + wide * 0.80, room * 0.62)
      when 6 then box.call('Clapperboard', a + wide * 0.22, y + 140, z, a + wide * 0.80, y + 160, z + room * 0.60, dark)
                  box.call('Clapper stripes', a + wide * 0.22, y + 136, z + room * 0.60, a + wide * 0.80, y + 160, z + room * 0.72, paper)
      when 5 then stack.call(a + wide * 0.30, 2)
                  plant.call(a + wide * 0.64, room * 0.55)
      else books.call(a + wide * 0.28, 4, room * 0.62)
           vase.call(a + wide * 0.72, room * 0.42, dark)
      end
    end

    # A studio lamp on three legs, standing on z, its head turned to the room with a lamp inside.
    def self.tripod(ents, model, fin, x, y, z, black, glow)
      g = ents.add_group.tap { |q| q.name = 'Tripod lamp' }
      3.times do |i|
        a = 2 * Math::PI * i / 3 + 0.5
        foot = [x + 150 * Math.cos(a), y + 150 * Math.sin(a)]
        leg = Procedural::Shapes.extrude([[-6, -6], [6, -6], [6, 6], [-6, 6]], 470).to_group(g.entities, material: black, name: 'Leg')
        lean = Geom::Vector3d.new(x - foot[0], y - foot[1], 440)
        leg.transform!(Geom::Transformation.axes(Geom::Point3d.new(foot[0].mm, foot[1].mm, z.mm), lean.axes[0], lean.axes[1], lean.normalize))
      end
      head = Procedural::Shapes.revolve([[0, 0], [70, 0], [95, 110], [95, 130], [0, 130]], segments: 24).to_group(g.entities, material: black, name: 'Lamp head')
      head.transform!(Geom::Transformation.translation(Geom::Vector3d.new(x.mm, (y + 30).mm, (z + 530).mm)) * Geom::Transformation.rotation(ORIGIN, X_AXIS, 90.degrees))
      face = Procedural::Shapes.revolve([[0, 0], [88, 0], [88, 6], [0, 6]], segments: 24).to_group(g.entities, material: glow, name: 'Lens')
      face.transform!(Geom::Transformation.translation(Geom::Vector3d.new(x.mm, (y - 100).mm, (z + 530).mm)) * Geom::Transformation.rotation(ORIGIN, X_AXIS, 90.degrees))
      tl = g.entities.add_group.tap { |q| q.name = 'Table lamp' }
      Procedural::Kitchen.blk(x - 12, y - 140, z + 500, x + 12, y - 116, z + 545).to_group(tl.entities, material: glow, name: 'Lamp', smooth: false)
      g
    end

    # The left wall as a window: dark frames, tall panes of sky, slatted blinds let down over the upper part.
    def self.window_wall(ents, model, fin, d, zt, black)
      g = ents.add_group.tap { |q| q.name = 'Window wall' }
      sky = fin.call([176, 190, 196], roughness: 0.9, label: 'sky')
      slat = fin.call([34, 32, 30], roughness: 0.6, label: 'blind')
      box = ->(name, x0, y0, z0, x1, y1, z1, mat) { Procedural::Kitchen.blk(x0, y0, z0, x1, y1, z1).to_group(g.entities, material: mat, name: name, smooth: false) }
      y0, y1 = 900.0, d - 380.0
      box.call('Sky', 2, y0, 120, 8, y1, zt, sky)
      box.call('Sill', 0, y0 - 40, 0, 140, y1 + 40, 120, black)
      n = ((y1 - y0) / 1150.0).round.clamp(2, 6)
      (0..n).each { |i| yy = y0 + (y1 - y0) * i / n; box.call('Mullion', 8, yy - 28, 120, 60, yy + 28, zt, black) }
      box.call('Transom', 8, y0, zt - 60, 60, y1, zt, black)
      low = 120 + (zt - 120) * 0.56 # the blinds come down to here
      z = zt - 70
      while z > low
        box.call('Blind slat', 62, y0 + 20, z, 100, y1 - 20, z + 5, slat)
        z -= 38
      end
      box.call('Blind rail', 60, y0 + 20, low - 24, 104, y1 - 20, low, slat)
      g
    end

    # What stands on the desk: a monitor seen from behind on its foot, a keyboard, a closed notebook, a magazine, and a
    # dark vase of pale dried flowers at the other end. yf: the desk's visitor edge; its top is 750 high, 1000 deep.
    def self.desk_things(ents, model, fin, cx, yf, len, black, brass)
      g = ents.add_group.tap { |q| q.name = 'Desk things' }
      alu = fin.call([176, 176, 178], roughness: 0.35, metallic: 1.0, label: 'aluminium')
      paper = fin.call([226, 220, 208], roughness: 0.8, label: 'paper')
      box = ->(name, x0, y0, z0, x1, y1, z1, mat) { Procedural::Kitchen.blk(x0, y0, z0, x1, y1, z1).to_group(g.entities, material: mat, name: name, smooth: false) }
      z = 750.0
      mx, my = cx + len * 0.16, yf + 430
      box.call('Monitor', mx - 310, my, z + 130, mx + 310, my + 22, z + 500, alu)
      box.call('Monitor foot', mx - 85, my + 10, z, mx + 85, my + 190, z + 8, alu)
      box.call('Monitor stand', mx - 45, my + 18, z + 8, mx + 45, my + 34, z + 260, alu)
      box.call('Keyboard', mx - 250, my + 250, z, mx + 30, my + 360, z + 10, alu)
      box.call('Mouse', mx - 330, my + 280, z, mx - 270, my + 370, z + 22, paper)
      box.call('Notebook', cx - len * 0.12, yf + 300, z, cx - len * 0.12 + 230, yf + 470, z + 22, black)
      box.call('Magazine', cx + len * 0.02, yf + 420, z, cx + len * 0.02 + 260, yf + 610, z + 14, paper)
      vx, vy = cx - len * 0.27, yf + 330
      Procedural::Shapes.revolve([[0, 0], [46, 0], [58, 70], [44, 150], [30, 190], [0, 190]], segments: 24).translate(vx, vy, z).to_group(g.entities, material: black, name: 'Vase')
      bloom = fin.call([226, 212, 190], roughness: 0.95, label: 'dried flowers')
      [[0, 0, 300, 70], [-60, 20, 270, 55], [60, -15, 265, 58], [10, 55, 255, 50], [-25, -50, 250, 52]].each do |dx, dy, dz, r|
        Procedural::Shapes.revolve((0..6).map { |q| [r * Math.sin(Math::PI * q / 6), r - r * Math.cos(Math::PI * q / 6)] }, segments: 12).translate(vx + dx, vy + dy, z + dz - r).to_group(g.entities, material: bloom, name: 'Bloom')
      end
      true
    end

    # On the low table (its top 380 high): a black tray with a square decanter of amber and a tumbler.
    def self.tray(ents, model, fin, x, y, black)
      g = ents.add_group.tap { |q| q.name = 'Tray, decanter and glass' }
      amber = fin.call([150, 84, 36], roughness: 0.15, alpha: 0.75, label: 'glass')
      clear = fin.call([230, 232, 232], roughness: 0.1, alpha: 0.35, label: 'glass')
      z = 380.0
      Procedural::Kitchen.blk(x - 190, y - 130, z, x + 190, y + 130, z + 14).to_group(g.entities, material: black, name: 'Tray', smooth: false)
      Procedural::Kitchen.blk(x - 110, y - 45, z + 14, x - 20, y + 45, z + 150).to_group(g.entities, material: amber, name: 'Decanter', smooth: false)
      Procedural::Shapes.revolve([[0, 0], [16, 0], [16, 40], [24, 48], [24, 70], [0, 70]], segments: 16).translate(x - 65, y, z + 150).to_group(g.entities, material: amber, name: 'Stopper')
      Procedural::Shapes.revolve([[0, 0], [38, 0], [41, 95], [0, 95]], segments: 20).translate(x + 80, y + 10, z + 14).to_group(g.entities, material: clear, name: 'Tumbler')
      true
    end
  end
end
