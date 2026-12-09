# frozen_string_literal: true

module ArchitectAI
  # An executive office's architecture and dressing, measured from the owner's reference photo (2026-12-09; the numbers
  # are in docs/HANDOVER_OFFICE_PHOTO_MATCH_2026-12-09.md). Asked for with finishes 'back_wall' => 'executive office wall'.
  # Room-local mm: x across from the left wall, y from the front wall toward the back wall (its face at y = d), z up.
  # Distances measured from the camera (eye y = 293) are converted to room y. Measured x and heights scale with the
  # room (x by w / 6600, heights by top / 3710, the reference's size); depths and pitches stay absolute.
  # Fittings are named so that the renderers hang lights in them (blender_link.rb, vray_lights.rb): Recessed downlight,
  # LED strip, Backlight strip, Table lamp.
  module OfficeRoom
    REF_W = 6600.0 # the reference room's width
    REF_CEIL = 3710.0 # its ceiling height (the top of the walls the room generator builds)
    PROUD = 350.0 # the back wall's face plane sits this far in front of the back wall; the shelving is set back behind it

    def self.wanted?(f) = f['back_wall'].to_s.include?('executive office')
    def self.window_left?(f) = f['window_wall'].to_s.include?('left')

    # Everything of the room that is not loose furniture. plan: the layout (to find the desk and the low table).
    # wall_t: the room's wall thickness (the left wall is built here, with its window opening).
    def self.build(g, model, f, w, d, top, plan, wall_t = 100.0)
      fin = ->(rgb, **o) { RoomGenerator.finish(model, rgb, **o) }
      sx, sz = w / REF_W, top / REF_CEIL
      x = ->(v) { v * sx }
      z = ->(v) { v * sz }
      face = d - PROUD
      front = face + 60.0 # the shelving's front, set back behind the face plane
      wood = fin.call(f['feature_colour'] || [62, 44, 32], roughness: 0.45, label: 'dark walnut veneer')
      stone = fin.call(f['stone_colour'] || [112, 106, 98], set: 'concrete_floor_02', roughness: 0.8)
      black = fin.call([22, 22, 22], roughness: 0.5, label: 'black metal')
      brass = fin.call([181, 148, 82], roughness: 0.3, metallic: 1.0, label: 'brass')
      glow = fin.call([255, 226, 180], roughness: 0.9, label: 'lit diffuser')
      wallm = fin.call(f['wall_colour'] || [120, 108, 96], roughness: 0.85, label: 'wall')
      ceilm = fin.call(f['ceiling_colour'] || [240, 237, 232], roughness: 0.9, label: 'ceiling')
      ents = g.entities
      box = ->(name, x0, y0, z0, x1, y1, z1, mat, into = ents) { Procedural::Kitchen.blk(x0, y0, z0, x1, y1, z1).to_group(into, material: mat, name: name, smooth: false) }
      down = lambda do |xv, yv, zv| # a recessed downlight: a disc of light set in the ceiling
        dg = ents.add_group.tap { |q| q.name = 'Recessed downlight' }
        Procedural::Shapes.extrude(Procedural::Shapes.circle(40, 16), 4).translate(xv, yv, zv).to_group(dg.entities, material: glow, name: 'Lamp')
      end
      built = []
      zh, soffit = z.call(3347), z.call(3466) # the header over the wall work; the soffit under the bulkheads
      # 1. the ceiling: a bulkhead along the back wall (457 deep, underside 3466), one along the left wall (318 wide), the
      #    right bulkhead from x 5130 (underside 3372) with a dark grille on its inner face
      box.call('Back bulkhead', 0, d - 457, soffit, w, d, top, ceilm)
      box.call('Left bulkhead', 0, 0, soffit, x.call(318), d, top, ceilm)
      box.call('AC bulkhead', x.call(5130), 0, z.call(3372), w, d, top, ceilm)
      box.call('AC grille', x.call(5130) - 6, 4900, z.call(3372) - 200, x.call(5130), 5700, z.call(3372) - 40, black)
      [828, 2668, 4386].each { |xv| down.call(x.call(xv), d - 228, soffit - 4) } # on the back bulkhead
      [889, 2710, 4320].each { |xv| down.call(x.call(xv), face - 1217, top - 4) } # the main ceiling, in front of the face
      built << 'ceiling bulkheads' << 'ceiling downlights'
      # 2. the bookcase, set back behind the face: uprights at 0-228, 1157-1191 and 1985-2011; two bays with shelves
      #    at 601, 1268, 1961 and 2646 (50 thick); a closed base; a light under each shelf at the back
      sg = ents.add_group.tap { |q| q.name = 'Office shelving' }
      se = sg.entities
      [[0, 228], [1157, 1191], [1985, 2011]].each { |a, b| box.call('Shelf upright', x.call(a), front, 0, x.call(b), d - 18, zh, wood, se) }
      shelves = [601, 1268, 1961, 2646].map { |v| z.call(v) }
      [[228, 1157], [1191, 1985]].each_with_index do |(a, b), bay|
        xa, xb = x.call(a), x.call(b)
        box.call('Base cabinet', xa, front + 12, 0, xb, d - 18, shelves[0] - 50, wood, se)
        shelves.each do |zt|
          box.call('Shelf', xa, front, zt - 50, xb, d - 18, zt, wood, se)
          lg = se.add_group.tap { |q| q.name = 'LED strip' } # under the shelf, at the back: it washes the panel behind
          Procedural::Kitchen.blk(xa + 25, d - 70, zt - 62, xb - 25, d - 58, zt - 52).to_group(lg.entities, material: glow, name: 'Diffuser', smooth: false)
        end
        (shelves + [zh]).each_cons(2).with_index do |(z0, z1), row|
          dress(se, model, fin, xa, xb, front + 40, z0, (z1 - z0) - 60, bay * 4 + row)
        end
      end
      built << 'office shelving'
      # 3. the plain walnut panel, x 2011-3050, its grain running up the panel
      vgrain(box.call('Walnut panel', x.call(2011), face, 0, x.call(3050), face + 18, zh, wood), wood)
      # 4. the fluted panel, x 3050-3557: half-round flutes on a 21 mm pitch, standing 10 mm off the panel
      fa, fb = x.call(3050), x.call(3557)
      box.call('Fluted base', fa, face + 10, 0, fb, face + 18, zh, wood)
      n = ((fb - fa) / 21.0).floor
      x0 = fa + ((fb - fa) - n * 21.0) / 2.0
      fg = ents.add_group.tap { |q| q.name = 'Fluted panel' }
      n.times do |i|
        xc = x0 + 21.0 * (i + 0.5)
        half = (0..12).map { |q| t = Math::PI * q / 12; [xc + 10.5 * Math.cos(t), face + 10 - 10.5 * Math.sin(t)] }
        Procedural::Shapes.extrude(half, zh).to_group(fg.entities, material: wood, name: 'Flute', smooth: true)
      end
      built << 'fluted panel'
      # 5. stone panels either side of a light slit at x 4064, a joint at z 871; the slit is lit from behind its edge
      sl = x.call(4064)
      [[x.call(3557), sl - 9], [sl + 9, x.call(4757)]].each do |a, b|
        box.call('Stone panel', a, face, 0, b, face + 18, zh, stone)
        box.call('Stone joint', a, face - 2, z.call(871) - 3, b, face + 18, z.call(871) + 3, black)
      end
      bl = ents.add_group.tap { |q| q.name = 'Backlight strip' }
      bl.set_attribute('architect_ai', 'shine', [0, -1, 0])
      Procedural::Kitchen.blk(sl - 5, face + 8, z.call(330), sl + 5, face + 14, zh).to_group(bl.entities, material: glow, name: 'Diffuser', smooth: false)
      built << 'stone panels with a light slit'
      # 6. the wall lamp on the right stone panel: a brass disc at z 2046 on a rod from 1581 to 2553
      lx, lz = x.call(4453), z.call(2046)
      box.call('Wall lamp rod', lx - 6, face - 40, z.call(1581), lx + 6, face - 25, z.call(2553), black)
      disc = Procedural::Shapes.revolve([[0, 0], [110, 0], [110, 10], [0, 10]], segments: 32).to_group(ents, material: brass, name: 'Wall lamp disc')
      disc.transform!(Geom::Transformation.translation(Geom::Vector3d.new(lx.mm, (face - 30).mm, lz.mm)) * Geom::Transformation.rotation(ORIGIN, X_AXIS, 90.degrees))
      tl = ents.add_group.tap { |q| q.name = 'Table lamp' } # the renderer hangs a small warm lamp at the disc
      Procedural::Kitchen.blk(lx - 10, face - 50, lz - 10, lx + 10, face - 30, lz + 10).to_group(tl.entities, material: glow, name: 'Lamp', smooth: false)
      built << 'wall lamp'
      # 7. the pier, the niche with its lit top and framed art, the low cabinet and the tripod lamp
      box.call('Pier', x.call(4757), face - 20, 0, x.call(4893), face + 18, zh, wood)
      na, nb = x.call(4893), x.call(6560)
      vgrain(box.call('Niche', na, face, 0, nb, face + 18, zh, wood), wood)
      ng = ents.add_group.tap { |q| q.name = 'LED strip' }
      Procedural::Kitchen.blk(na + 30, face + 8, zh - 26, nb - 30, face + 14, zh - 12).to_group(ng.entities, material: glow, name: 'Diffuser', smooth: false)
      fx0, fx1, fz0, fz1 = x.call(5247), x.call(6207), z.call(1285), z.call(2722)
      box.call('Art frame', fx0, face - 26, fz0, fx1, face, fz1, fin.call([30, 28, 26], roughness: 0.6, label: 'frame'))
      box.call('Art', fx0 + 30, face - 28, fz0 + 30, fx1 - 30, face - 26, fz1 - 30, fin.call([24, 22, 20], roughness: 0.7, label: 'artwork'))
      box.call('Art figure', fx0 + 150, face - 30, fz0 + 200, fx1 - 150, face - 28, fz1 - 220, fin.call([150, 138, 120], roughness: 0.8, label: 'artwork'))
      box.call('Low cabinet', x.call(4745), face - 470, 0, w, face, z.call(780), wood)
      tripod(ents, model, fin, x.call(5111), face - 600, z.call(1424), black, glow)
      built << 'niche with framed art' << 'low cabinet' << 'tripod lamp'
      # 8. the window wall: the left wall is built here with its opening; the blinds, the transom and the pelmet
      if window_left?(f)
        window_wall(ents, model, fin, d, top, z, wallm, black, wall_t)
        backdrop(model, fin, d)
        built << 'window wall with blinds' << 'outside backdrop'
      end
      desk = plan.find { |p| p['kind'] == 'desk' && p['y'] }
      desk_things(ents, model, fin, desk['x'], desk['y'] - 850, desk['size'][0], black, brass) && (built << 'desk things') if desk
      ct = plan.find { |p| p['kind'] == 'coffee_table' && p['y'] }
      tray(ents, model, fin, ct['x'], ct['y'], black) && (built << 'tray, decanter and glass') if ct
      built
    end

    # Walnut's grain runs up the panel: the veneer image is laid with its length up the front face (z).
    def self.vgrain(grp, mat)
      grp.entities.grep(Sketchup::Face).select { |fc| fc.normal.y < -0.5 }.each do |fc|
        bb = fc.bounds
        o = Geom::Point3d.new(bb.min.x, bb.min.y, bb.min.z)
        fc.position_material(mat, [o, Geom::Point3d.new(0, 0, 0), o + Geom::Vector3d.new(0, 0, bb.depth), Geom::Point3d.new(1, 0, 0),
                                   o + Geom::Vector3d.new(bb.width, 0, 0), Geom::Point3d.new(0, 1, 0)], true)
      end
      grp
    end

    # The left wall with its window: the opening from y 1000 to 7155 (the end frame by the back wall), from the sill
    # (120) to the soffit (3466). Blinds from 2180 to 3160 (47 pitch), a transom at 2180, a pelmet to the soffit.
    # Mullions 880 apart, the first two at distance 5332 and 6212 from the camera (y = 293 + distance).
    def self.window_wall(ents, model, fin, d, top, z, wallm, black, t)
      y0, y1 = 1000.0, 7155.0
      soffit, sill, blind_top, blind_low = z.call(3466), z.call(120), z.call(3160), z.call(2180)
      slat = fin.call([196, 194, 188], roughness: 0.6, label: 'blind')
      g = ents.add_group.tap { |q| q.name = 'Window wall' }
      e = g.entities
      box = ->(name, x0, y0_, z0, x1, y1_, z1, mat) { Procedural::Kitchen.blk(x0, y0_, z0, x1, y1_, z1).to_group(e, material: mat, name: name, smooth: false) }
      box.call('Left wall, front', -t, 0, 0, 0, y0, top, wallm)
      box.call('Left wall, back', -t, y1, 0, 0, d, top, wallm)
      box.call('Left wall, below the window', -t, y0, 0, 0, y1, sill, wallm)
      box.call('Left wall, above the window', -t, y0, soffit, 0, y1, top, wallm)
      box.call('Sill', 0, y0 - 40, sill, 200, y1 + 40, 150, black)
      mullions = [5625.0, 6505.0] + (1..5).map { |k| 5625.0 - 880.0 * k }.select { |v| v > y0 + 30 }
      mullions.sort.each { |m| box.call('Mullion', 8, m - 28, 150, 60, m + 28, soffit, black) }
      box.call('End frame', 0, 7090, 150, 60, y1, soffit, black)
      box.call('Transom', 8, y0, blind_low - 60, 60, y1, blind_low, black)
      zz = blind_top
      while zz > blind_low + 10
        box.call('Blind slat', 62, y0 + 20, zz - 5, 100, y1 - 20, zz, slat)
        zz -= 47.0
      end
      box.call('Pelmet', 0, y0, blind_top, 140, y1, soffit, black)
      g
    end

    # The outside, as a real 3D backdrop: a sky wall, a skyline just under the horizon and a canopy of trees below it.
    # A separate top-level group (the room group keeps the room's own bounds).
    def self.backdrop(model, fin, d)
      bg = model.active_entities.add_group.tap { |q| q.name = 'Window backdrop' }
      e = bg.entities
      sky = fin.call([176, 190, 196], roughness: 0.9, label: 'sky')
      tower = fin.call([118, 124, 128], roughness: 0.8, label: 'tower')
      leaf = fin.call([58, 78, 48], roughness: 0.9, label: 'leaf')
      # the sky is the daylight: a panel out past the window that Blender lights toward the room (blender_link light_rig)
      Procedural::Kitchen.blk(-9000, -4000, -300, -8950, d + 4000, 14000).to_group(e, material: sky, name: 'Sky', smooth: false)
      # the daylight and the sky fill: tiny marker groups (invisible) that Blender lights as area lights of this size (blender_link light_rig)
      sun = Procedural::Kitchen.blk(-7905, d / 2.0 - 5, 1645, -7895, d / 2.0 + 5, 1655).to_group(e, material: sky, name: 'Daylight panel', smooth: false)
      sun.set_attribute('architect_ai', 'size_mm', [d + 7000.0, 3300.0])
      fill = Procedural::Kitchen.blk(-5005, d / 2.0 - 5, 1645, -4995, d / 2.0 + 5, 1655).to_group(e, material: sky, name: 'Sky fill', smooth: false)
      fill.set_attribute('architect_ai', 'size_mm', [d + 8000.0, 10000.0])
      heights = [2600, 3400, 2100, 4200, 2900, 3700, 2400, 5000, 3100, 2300, 3900, 2700]
      heights.each_with_index do |h, i|
        yv = -3600 + i * ((d + 7600) / heights.size)
        Procedural::Kitchen.blk(-6200, yv, 0, -5450, yv + 600, h).to_group(e, material: tower, name: 'Tower', smooth: false)
      end
      (-3 .. 3).each do |i|
        (-2 .. 6).each do |j|
          r = 850.0 + 60.0 * ((i + j) % 3)
          xc, yc, zc = -3400.0 - 80.0 * (j % 2), -2000.0 + j * (d / 3.0) + 180.0 * i, 1250.0 + 90.0 * ((i * j) % 4)
          Procedural::Shapes.revolve((0..8).map { |q| [r * Math.sin(Math::PI * q / 8), r - r * Math.cos(Math::PI * q / 8)] }, segments: 16)
                            .translate(xc, yc, zc - r).to_group(e, material: leaf, name: 'Canopy')
        end
      end
      bg
    end

    # The rug's rings: the generated ring tile (textures/rug_rings.png) laid once across the rug's top, in its colour.
    # rug: the rug's instance (built by the room generator); p: its plan item; rgb: the rug colour.
    def self.rug_rings(rug, model, p, rgb)
      tex = RoomGenerator.own_texture(model, 'Rug rings', 'rug_rings.png', rgb.map { |v| [v * 1.25, 255].min }, 1800) # a light greige: the tile's rings read as darker lines
      lb = rug.definition.bounds
      o = Geom::Point3d.new(lb.min.x, lb.min.y, lb.max.z)
      rug.definition.entities.grep(Sketchup::Face).select { |fc| fc.normal.z > 0.5 }.each do |fc|
        fc.position_material(tex, [o, Geom::Point3d.new(0, 0, 0), o + Geom::Vector3d.new(lb.width, 0, 0), Geom::Point3d.new(1, 0, 0),
                                   o + Geom::Vector3d.new(0, lb.height, 0), Geom::Point3d.new(0, 1, 0)], true)
      end
      rug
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

    # A studio lamp on three legs: feet 230 out from the stand on the floor, its head at height h, turned to the room.
    def self.tripod(ents, model, fin, x, y, h, black, glow)
      g = ents.add_group.tap { |q| q.name = 'Tripod lamp' }
      top = [x, y, h - 120]
      3.times do |i|
        a = 2 * Math::PI * i / 3 + 0.5
        foot = [x + 230 * Math.cos(a), y + 230 * Math.sin(a), 0]
        Procedural::Shapes.sweep(Procedural::Shapes.circle(7, 8), [foot, top], up: [1, 0, 0]).to_group(g.entities, material: black, name: 'Leg')
      end
      head = Procedural::Shapes.revolve([[0, 0], [70, 0], [95, 110], [95, 130], [0, 130]], segments: 24).to_group(g.entities, material: black, name: 'Lamp head')
      head.transform!(Geom::Transformation.translation(Geom::Vector3d.new(x.mm, (y + 30).mm, h.mm)) * Geom::Transformation.rotation(ORIGIN, X_AXIS, 90.degrees))
      face = Procedural::Shapes.revolve([[0, 0], [88, 0], [88, 6], [0, 6]], segments: 24).to_group(g.entities, material: glow, name: 'Lens')
      face.transform!(Geom::Transformation.translation(Geom::Vector3d.new(x.mm, (y - 100).mm, h.mm)) * Geom::Transformation.rotation(ORIGIN, X_AXIS, 90.degrees))
      tl = g.entities.add_group.tap { |q| q.name = 'Table lamp' }
      Procedural::Kitchen.blk(x - 12, y - 140, h - 30, x + 12, y - 116, h + 15).to_group(tl.entities, material: glow, name: 'Lamp', smooth: false)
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
