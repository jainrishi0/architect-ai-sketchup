# Architect AI Procedural Design Engine - modifiers (Blender: Subdivision Surface, Simple Deform bend / twist /
# taper, Displace, Array, Boolean). Mesh modifiers are pure functions on Mesh data, so they stack and re-run
# non-destructively from the same parameters; arrays instance one component definition; booleans use SketchUp's
# solid tools on groups.
module ArchitectAI
  module Procedural
    module Modify
      module_function

      # Catmull-Clark subdivision of a polygon mesh, `levels` times; the result is all quads. Boundary edges use
      # the crease rule (edge midpoint, boundary vertex = (m1 + 6p + m2) / 8), so open meshes keep their outline.
      def subdivide(mesh, levels = 1)
        levels.times { mesh = cc_once(mesh) }
        mesh
      end

      def cc_once(mesh)
        pts, faces = mesh.points, mesh.faces
        avg = ->(list) { s = [0.0, 0.0, 0.0]; list.each { |p| 3.times { |k| s[k] += p[k] } }; s.map { |v| v / list.size } }
        fpt = faces.map { |f| avg.call(f.map { |i| pts[i] }) }
        edge_faces = Hash.new { |h, k| h[k] = [] }
        faces.each_with_index do |f, fi|
          f.each_index { |k| a, b = f[k], f[(k + 1) % f.size]; edge_faces[[a, b].minmax] << fi }
        end
        out = Mesh.new
        ept = {}
        edge_faces.each do |(a, b), fs|
          mid = avg.call([pts[a], pts[b]])
          ept[[a, b]] = out.add_point(fs.size == 2 ? avg.call([pts[a], pts[b], fpt[fs[0]], fpt[fs[1]]]) : mid)
        end
        v_faces = Hash.new { |h, k| h[k] = [] }
        v_edges = Hash.new { |h, k| h[k] = [] }
        faces.each_with_index { |f, fi| f.each { |i| v_faces[i] << fi } }
        edge_faces.each_key { |(a, b)| v_edges[a] << [a, b]; v_edges[b] << [a, b] }
        vpt = {}
        pts.each_index do |i|
          next unless v_faces.key?(i)
          bnd = v_edges[i].select { |e| edge_faces[e].size == 1 }
          p = pts[i]
          np = if bnd.size >= 2
                 m1, m2 = bnd.first(2).map { |e| pts[e[0] == i ? e[1] : e[0]] }
                 [0, 1, 2].map { |k| (m1[k] + 6 * p[k] + m2[k]) / 8.0 }
               else
                 n = v_faces[i].size.to_f
                 f = avg.call(v_faces[i].map { |fi| fpt[fi] })
                 r = avg.call(v_edges[i].map { |e| avg.call([pts[e[0]], pts[e[1]]]) })
                 [0, 1, 2].map { |k| (f[k] + 2 * r[k] + (n - 3) * p[k]) / n }
               end
          vpt[i] = out.add_point(np)
        end
        fidx = fpt.map { |p| out.add_point(p) }
        faces.each_with_index do |f, fi|
          f.each_index do |k|
            prev, cur, nxt = f[k - 1], f[k], f[(k + 1) % f.size]
            out.add_face(vpt[cur], ept[[cur, nxt].minmax], fidx[fi], ept[[prev, cur].minmax])
          end
        end
        out
      end

      # Bend about the Z axis: x along the mesh maps onto an arc of the given angle (degrees) over `length` mm.
      def bend(mesh, angle, length)
        return mesh.dup if angle.zero?
        r = length / (angle.degrees)
        mesh.dup.transform! do |x, y, z|
          th = x / r
          [(r - y) * Math.sin(th), r - (r - y) * Math.cos(th), z]
        end
      end

      # Twist about Z: `angle` degrees per `height` mm, linear in z.
      def twist(mesh, angle, height)
        mesh.dup.transform! do |x, y, z|
          a = (angle * z / height).degrees
          [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a), z]
        end
      end

      # Taper in x and y with height: scale factor goes from 1 at z = 0 to `top` at z = height.
      def taper(mesh, top, height)
        mesh.dup.transform! { |x, y, z| s = 1 + (top - 1) * z / height; [x * s, y * s, z] }
      end

      # Displace along the vertex-to-centre direction by a smooth value-noise field (deterministic for a seed):
      # stone, plaster relief, organic surfaces (Blender: Displace with a noise texture).
      def displace(mesh, amount, scale, seed: 1)
        (lo, hi) = mesh.bounds
        c = [0, 1, 2].map { |k| (lo[k] + hi[k]) / 2.0 }
        mesh.dup.transform! do |p|
          d = Shapes.unit(Shapes.vsub(p, c))
          n = noise3(p[0] / scale, p[1] / scale, p[2] / scale, seed)
          Shapes.vadd(p, Shapes.vmul(d, amount * n))
        end
      end

      # Smooth value noise in [-1, 1]: trilinear interpolation of hashed lattice values.
      def noise3(x, y, z, seed)
        xi, yi, zi = x.floor, y.floor, z.floor
        xf, yf, zf = x - xi, y - yi, z - zi
        s = ->(t) { t * t * (3 - 2 * t) }
        h = lambda do |i, j, k|
          n = (i * 374_761_393 + j * 668_265_263 + k * 2_147_483_647 + seed * 144_665) & 0xffffffff
          n = ((n ^ (n >> 13)) * 1_274_126_177) & 0xffffffff
          (n & 0xffff) / 32_767.5 - 1.0
        end
        lerp = ->(a, b, t) { a + (b - a) * t }
        u, v, w = s.call(xf), s.call(yf), s.call(zf)
        x00 = lerp.call(h.call(xi, yi, zi), h.call(xi + 1, yi, zi), u)
        x10 = lerp.call(h.call(xi, yi + 1, zi), h.call(xi + 1, yi + 1, zi), u)
        x01 = lerp.call(h.call(xi, yi, zi + 1), h.call(xi + 1, yi, zi + 1), u)
        x11 = lerp.call(h.call(xi, yi + 1, zi + 1), h.call(xi + 1, yi + 1, zi + 1), u)
        lerp.call(lerp.call(x00, x10, v), lerp.call(x01, x11, v), w)
      end

      # ---- arrays: instances of ONE definition (light models, edit one -> all change) ----------------------------
      def array_linear(entities, definition, count, step_mm, origin: [0, 0, 0])
        (0...count).map do |i|
          t = Geom::Transformation.translation(Procedural.pt([origin[0] + step_mm[0] * i, origin[1] + step_mm[1] * i, origin[2] + step_mm[2] * i]))
          entities.add_instance(definition, t)
        end
      end

      def array_grid(entities, definition, nx, ny, dx, dy, origin: [0, 0, 0])
        (0...nx).flat_map { |i| (0...ny).map { |j| entities.add_instance(definition, Geom::Transformation.translation(Procedural.pt([origin[0] + dx * i, origin[1] + dy * j, origin[2]]))) } }
      end

      def array_radial(entities, definition, count, radius, center: [0, 0, 0], face_center: true)
        (0...count).map do |i|
          a = 2 * Math::PI * i / count
          p = Procedural.pt([center[0] + radius * Math.cos(a), center[1] + radius * Math.sin(a), center[2]])
          t = Geom::Transformation.translation(p)
          t *= Geom::Transformation.rotation(ORIGIN, Z_AXIS, a) if face_center
          entities.add_instance(definition, t)
        end
      end

      # Instances spaced every `spacing` mm along a polyline, turned to its direction (stair balusters, lights on a cove).
      def array_along(entities, definition, path, spacing)
        out = []
        acc = 0.0
        path.each_cons(2) do |a, b|
          seg = Shapes.norm(Shapes.vsub(b, a))
          dir = Shapes.unit(Shapes.vsub(b, a))
          ang = Math.atan2(dir[1], dir[0])
          d = acc.abs < 1e-9 ? (out.empty? ? 0.0 : spacing) : spacing - acc # a corner point is placed once
          while d <= seg + 1e-9
            p = Shapes.vadd(a, Shapes.vmul(dir, d))
            out << entities.add_instance(definition, Geom::Transformation.translation(Procedural.pt(p)) * Geom::Transformation.rotation(ORIGIN, Z_AXIS, ang))
            d += spacing
          end
          acc = (acc + seg) % spacing
        end
        out
      end

      # ---- booleans on solid groups (SketchUp solid tools; both must be manifold) --------------------------------
      # Solidify (Blender's modifier): an open surface mesh becomes a closed shell of thickness t. Points move t
      # along the averaged vertex normal, against the face winding; the offset copy is wound the other way and every
      # boundary edge (used by one face) gets a side quad, so the result is manifold. even: each vertex moves to the
      # point t inside every adjacent face plane (least squares; exact where up to three planes meet), so walls meeting
      # at a sharp corner keep the full thickness instead of t x cos 45 (Blender: Solidify, Even Thickness).
      def solidify(mesh, t, even: true)
        pts, faces = mesh.points, mesh.faces
        newell = lambda do |f| # polygon normal of any planar or slightly warped face
          n = [0.0, 0.0, 0.0]
          f.each_with_index do |i, k|
            p, q = pts[i], pts[f[(k + 1) % f.size]]
            n[0] += (p[1] - q[1]) * (p[2] + q[2])
            n[1] += (p[2] - q[2]) * (p[0] + q[0])
            n[2] += (p[0] - q[0]) * (p[1] + q[1])
          end
          Shapes.unit(n)
        end
        fn = faces.map { |f| newell.call(f) }
        vn = Array.new(pts.size) { [0.0, 0.0, 0.0] }
        faces.each_with_index { |f, k| f.each { |i| vn[i] = Shapes.vadd(vn[i], fn[k]) } }
        vn.map! { |v| Shapes.unit(v) }
        adj = Array.new(pts.size) { [] }
        faces.each_with_index { |f, k| f.uniq.each { |i| adj[i] << fn[k] } }
        inner = pts.each_with_index.map { |p, i| Shapes.vsub(p, even ? even_offset(adj[i], vn[i], t) : Shapes.vmul(vn[i], t)) }
        n0 = pts.size
        edge_use = Hash.new(0)
        faces.each { |f| f.each_with_index { |a, k| edge_use[[a, f[(k + 1) % f.size]].sort] += 1 } }
        out = faces.map(&:dup) + faces.map { |f| f.reverse.map { |i| i + n0 } }
        faces.each do |f|
          f.each_with_index do |a, k|
            b = f[(k + 1) % f.size]
            out << [b, a, a + n0, b + n0] if edge_use[[a, b].sort] == 1
          end
        end
        Mesh.new(pts + inner, out)
      end

      # The offset v with n . v = t for every adjacent face normal n (least squares), lightly pulled toward t x vn so a
      # flat or two-face vertex stays determined; Cramer's rule on the 3 x 3 normal equations.
      def even_offset(normals, vn, t)
        lam = 1e-3 * normals.size
        a = Array.new(3) { |r| Array.new(3) { |c| r == c ? lam : 0.0 } }
        b = vn.map { |x| lam * t * x }
        normals.each { |n| 3.times { |r| 3.times { |c| a[r][c] += n[r] * n[c] }; b[r] += t * n[r] } }
        det = ->(m) { m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]) }
        d0 = det.call(a)
        return Shapes.vmul(vn, t) if d0.abs < 1e-12
        (0..2).map { |k| det.call(a.map.with_index { |row, r| row.each_with_index.map { |v, c| c == k ? b[r] : v } }) / d0 }
      end

      # Box (triplanar) texture mapping, Blender's "Box" projection: every face takes the texture at world scale
      # (tile mm per repeat) projected along its dominant normal axis, placed with Face#position_material.
      # Returns the number of faces mapped.
      def box_map!(group, material, tile)
        ents = group.respond_to?(:definition) ? group.definition.entities : group.entities
        l = Procedural.mm(tile)
        uv = ->(p, a, b) { Geom::Point3d.new(p.to_a[a] / l, p.to_a[b] / l, 0) }
        ents.grep(Sketchup::Face).count do |f|
          n = f.normal
          k = [n.x.abs, n.y.abs, n.z.abs].each_with_index.max[1]
          a, b = [[1, 2], [0, 2], [0, 1]][k]
          axis = ->(i) { v = Geom::Vector3d.new(*[0, 1, 2].map { |j| j == i ? 1.0 : 0.0 }); v - Geom::Vector3d.new(n.x * v.dot(n), n.y * v.dot(n), n.z * v.dot(n)) }
          o = f.vertices.first.position
          p1 = o.offset(axis.call(a), l)
          p2 = o.offset(axis.call(b), l)
          f.position_material(material, [o, uv.call(o, a, b), p1, uv.call(p1, a, b), p2, uv.call(p2, a, b)], true)
          f.position_material(material, [o, uv.call(o, a, b), p1, uv.call(p1, a, b), p2, uv.call(p2, a, b)], false)
          true
        end
      end

      def boolean(op, a, b)
        Validate.solid!(a, 'boolean operand A')
        Validate.solid!(b, 'boolean operand B')
        name, layer = a.name, a.layer
        attrs = (a.attribute_dictionaries || []).map { |d| [d.name, d.keys.zip(d.values)] } # e.g. a part's cut-list record
        r = case op
            when :union then a.union(b)
            when :subtract then b.subtract(a) # SketchUp: other.subtract(self) keeps `other` minus self
            when :intersect then a.intersect(b)
            else raise ArgumentError, "unknown boolean #{op}"
            end
        r.name = name # SketchUp's result is a fresh group: keep A's identity
        r.layer = layer
        attrs.each { |dn, kv| kv.each { |k, v| r.set_attribute(dn, k, v) } }
        r
      end
    end
  end
end
