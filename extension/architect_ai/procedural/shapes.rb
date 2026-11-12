# Architect AI Procedural Design Engine - generators (Blender: Screw / Spin, Curve bevel + taper, Skin / loft
# add-ons, primitive operators, Bevel modifier). Each returns a Mesh in mm; write it with Mesh#to_group.
# Profiles are arrays of [x, y] (2D); paths and sections are arrays of [x, y, z].
module ArchitectAI
  module Procedural
    module Shapes
      module_function

      def vsub(a, b) = [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
      def vadd(a, b) = [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
      def vmul(a, s) = [a[0] * s, a[1] * s, a[2] * s]
      def dot(a, b) = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
      def cross(a, b) = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
      def norm(a) = Math.sqrt(dot(a, a))

      def unit(a)
        n = norm(a)
        n < 1e-12 ? a : vmul(a, 1.0 / n)
      end

      # signed area of a 2D loop (> 0 counter-clockwise)
      def area2(loop)
        loop.each_with_index.sum { |p, i| q = loop[(i + 1) % loop.size]; p[0] * q[1] - q[0] * p[1] } / 2.0
      end

      def ccw(loop) = area2(loop) >= 0 ? loop : loop.reverse

      # Closed sections (equal point counts, each a loop of [x, y, z]) joined by quads, capped at both ends
      # unless open: the general skinning operation behind extrude, sweep and loft.
      def skin(sections, cap: true, closed_path: false)
        n = sections.first.size
        raise ArgumentError, 'loft sections need equal point counts' unless sections.all? { |s| s.size == n }
        m = Mesh.new
        rows = sections.map { |s| s.map { |p| m.add_point(p) } }
        segs = closed_path ? rows.size : rows.size - 1
        segs.times do |i|
          a, b = rows[i], rows[(i + 1) % rows.size]
          n.times { |j| m.add_face(a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]) }
        end
        if cap && !closed_path
          m.add_face(rows.first.reverse)
          m.add_face(rows.last)
        end
        m
      end

      # Extrude a 2D profile (in XY) along +Z by h mm.
      def extrude(profile, h)
        p = ccw(profile)
        skin([p.map { |x, y| [x, y, 0.0] }, p.map { |x, y| [x, y, h.to_f] }])
      end

      # Revolve a 2D profile [[r, z], ...] about the Z axis (Blender: Screw / Spin). Points on the axis (r = 0) are
      # welded, so a profile from axis to axis gives a closed solid.
      def revolve(profile, segments: 48, angle: 360.0)
        full = (angle - 360.0).abs < 1e-6
        steps = full ? segments : segments + 1
        rings = (0...steps).map do |i|
          a = (angle * i / segments).degrees
          profile.map { |r, z| [r * Math.cos(a), r * Math.sin(a), z] }
        end
        m = Mesh.new
        idx = rings.map { |ring| ring.map { |p| m.add_point(p) } }
        segs = full ? steps : steps - 1
        segs.times do |i|
          a, b = idx[i], idx[(i + 1) % steps]
          (profile.size - 1).times { |j| m.add_face(a[j], b[j], b[j + 1], a[j + 1]) }
        end
        m.weld!
      end

      # Sweep a closed 2D profile along a 3D path with rotation-minimising (parallel-transport) frames, so the
      # profile never twists on a bend (Blender: curve bevel object / Sweep). up: the profile's Y on the first point.
      # miter: at each corner the section is stretched across the bisector by 1 / cos(half the turn), so a
      # cornice or skirting meets itself in a true mitre instead of pinching.
      # closed: the path is a loop (last point not repeated): every point is mitred and the skin joins end to start,
      # so a picture-frame moulding has four true mitres and no end caps.
      def sweep(profile, path, up: [0, 0, 1], cap: true, miter: true, closed: false)
        prof = ccw(profile)
        nb = path.size
        prev = ->(i) { closed ? path[(i - 1) % nb] : path[[i - 1, 0].max] }
        nxt = ->(i) { closed ? path[(i + 1) % nb] : path[[i + 1, nb - 1].min] }
        # tangent at a corner: the bisector of the two legs (not the chord), so the mitred section lands on the corner
        tangents = path.each_index.map do |i|
          d0, d1 = vsub(path[i], prev.call(i)), vsub(nxt.call(i), path[i])
          next unit(d1) if norm(d0) < 1e-9
          next unit(d0) if norm(d1) < 1e-9

          s = vadd(unit(d0), unit(d1))
          norm(s) < 1e-9 ? unit(d1) : unit(s)
        end
        n = unit(vsub(up, vmul(tangents[0], dot(up, tangents[0]))))
        n = unit(cross(tangents[0], [1, 0, 0])) if norm(n) < 1e-9
        sections = []
        path.each_with_index do |p, i|
          if i.positive? # parallel transport of the normal from the previous tangent to this one
            t0, t1 = tangents[i - 1], tangents[i]
            ax = cross(t0, t1)
            s = norm(ax)
            if s > 1e-9
              ax = vmul(ax, 1.0 / s)
              ang = Math.atan2(s, dot(t0, t1))
              n = rotate(n, ax, ang)
            end
          end
          b = cross(tangents[i], n)
          mdir, mfac = nil, 1.0
          if miter && (closed || (i.positive? && i < nb - 1))
            d0 = unit(vsub(p, prev.call(i)))
            d1 = unit(vsub(nxt.call(i), p))
            turn = Math.acos([[dot(d0, d1), -1.0].max, 1.0].min)
            if turn > 1e-6 && turn < Math::PI - 1e-3
              mdir = unit(vsub(d1, d0))
              mfac = 1.0 / Math.cos(turn / 2)
            end
          end
          sections << prof.map do |x, y|
            o = vadd(vmul(b, x), vmul(n, y))
            o = vadd(o, vmul(mdir, dot(o, mdir) * (mfac - 1))) if mdir
            vadd(p, o)
          end
        end
        skin(sections, cap: cap && !closed, closed_path: closed)
      end

      def rotate(v, axis, ang) # Rodrigues
        c, s = Math.cos(ang), Math.sin(ang)
        vadd(vadd(vmul(v, c), vmul(cross(axis, v), s)), vmul(axis, dot(axis, v) * (1 - c)))
      end

      # Superellipsoid centred at the origin, half sizes a, b, c; e1 (north-south) and e2 (east-west) square it off
      # below 1 (a cushion, a mattress) and round it at 1 (an ellipsoid). Poles welded: a closed solid.
      def superellipsoid(a, b, c, e1: 0.3, e2: 0.3, nu: 16, nv: 32)
        sp = ->(w, e) { w.abs < 1e-12 ? 0.0 : (w <=> 0) * (w.abs**e) }
        m = Mesh.grid(nu, nv, closed_v: true) do |u, v|
          th = -Math::PI / 2 + Math::PI * u
          ph = -Math::PI + 2 * Math::PI * v
          [a * sp.call(Math.cos(th), e1) * sp.call(Math.cos(ph), e2),
           b * sp.call(Math.cos(th), e1) * sp.call(Math.sin(ph), e2),
           c * sp.call(Math.sin(th), e1)]
        end
        m.weld!
      end

      # Rounded rectangle loop (2D), corner radius r, `seg` segments per corner, centred at the origin.
      def rounded_rect(w, d, r, seg: 6)
        r = [[r, w / 2.0, d / 2.0].min, 0].max
        hx, hy = w / 2.0 - r, d / 2.0 - r
        [[hx, -hy, -90], [hx, hy, 0], [-hx, hy, 90], [-hx, -hy, 180]].flat_map do |cx, cy, a0|
          (0..seg).map { |k| a = (a0 + 90.0 * k / seg).degrees; [cx + r * Math.cos(a), cy + r * Math.sin(a)] }
        end
      end

      # A box w x d x h (mm, base at z = 0) with rounded vertical corners (r_plan) and a rounded top edge (r_top):
      # exact dimensions, unlike a superellipsoid. Built as a loft of inset rounded rectangles (Blender: Bevel).
      def rounded_box(w, d, h, r_plan: 20, r_top: 15, seg: 6)
        r_top = [r_top, h, w / 2.0, d / 2.0].min
        base = rounded_rect(w, d, r_plan, seg: seg)
        sections = [base.map { |x, y| [x, y, 0.0] }, base.map { |x, y| [x, y, h - r_top] }]
        (1..seg).each do |k|
          a = (90.0 * k / seg).degrees
          inset = r_top * (1 - Math.cos(a))
          z = h - r_top + r_top * Math.sin(a)
          loop = rounded_rect(w - 2 * inset, d - 2 * inset, [r_plan - inset, 0.5].max, seg: seg)
          sections << loop.map { |x, y| [x, y, z] }
        end
        skin(sections)
      end

      def torus(r_major, r_minor, nu: 32, nv: 16)
        Mesh.grid(nu, nv, closed_u: true, closed_v: true) do |u, v|
          a = 2 * Math::PI * u
          b = 2 * Math::PI * v
          [(r_major + r_minor * Math.cos(b)) * Math.cos(a), (r_major + r_minor * Math.cos(b)) * Math.sin(a), r_minor * Math.sin(b)]
        end
      end

      def circle(r, seg = 24) = (0...seg).map { |k| a = 2 * Math::PI * k / seg; [r * Math.cos(a), r * Math.sin(a)] }
    end

    class Mesh
      # Merge points closer than tol mm and drop faces that collapse (Blender: Merge by Distance).
      def weld!(tol = 0.001)
        key = ->(p) { p.map { |c| (c / tol).round } }
        map, uniq = {}, []
        remap = @points.map do |p|
          k = key.call(p)
          map[k] ||= (uniq << p; uniq.size - 1)
        end
        @points = uniq
        @faces = @faces.map { |f| f.map { |i| remap[i] }.chunk_while { |a, b| a == b }.map(&:first) }
        @faces = @faces.map { |f| f.size > 1 && f.first == f.last ? f[0..-2] : f }.select { |f| f.uniq.size >= 3 }
        self
      end
    end
  end
end
