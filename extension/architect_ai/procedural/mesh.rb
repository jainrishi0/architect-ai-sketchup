# Architect AI Procedural Design Engine - a minimal mesh: points (mm) and polygon index lists.
# The Blender equivalent is a bmesh: geometry is built and edited as data, then written to the model once.
# Writing goes through Geom::PolygonMesh (one call, fast, auto-softened) instead of face-by-face entity edits.
module ArchitectAI
  module Procedural
    class Mesh
      attr_reader :points, :faces

      def initialize(points = [], faces = [])
        @points = points.map { |p| p.map(&:to_f) }
        @faces = faces.map(&:dup)
      end

      def add_point(p)
        @points << p.map(&:to_f)
        @points.size - 1
      end

      def add_face(*idx)
        @faces << idx.flatten
        self
      end

      def dup
        Mesh.new(@points.map(&:dup), @faces.map(&:dup))
      end

      def transform!(&fn)
        @points.map! { |p| fn.call(p) }
        self
      end

      def translate(dx, dy, dz)
        dup.transform! { |p| [p[0] + dx, p[1] + dy, p[2] + dz] }
      end

      def bounds
        xs, ys, zs = @points.transpose
        [[xs.min, ys.min, zs.min], [xs.max, ys.max, zs.max]]
      end

      def quad?
        @faces.all? { |f| f.size == 4 }
      end

      # true when a quad's 4th point lies within 0.01 mm of the plane of the first three
      def planar?(f)
        a, b, c, d = f.first(4).map { |i| @points[i] }
        u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]]
        v = [c[0] - a[0], c[1] - a[1], c[2] - a[2]]
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        l = Math.sqrt(n.sum { |x| x * x })
        return false if l < 1e-12
        ((d[0] - a[0]) * n[0] + (d[1] - a[1]) * n[1] + (d[2] - a[2]) * n[2]).abs / l < 0.01
      end

      # A grid of (nu + 1) x (nv + 1) samples of fn(u, v) -> [x, y, z], u and v in [0, 1]. closed_u / closed_v wrap
      # the last row onto the first (a revolve, a tube); quads are wound so normals face out for a right-handed f.
      def self.grid(nu, nv, closed_u: false, closed_v: false, &fn)
        m = Mesh.new
        cu = closed_u ? nu : nu + 1
        cv = closed_v ? nv : nv + 1
        idx = Array.new(cu) { |i| Array.new(cv) { |j| m.add_point(fn.call(i.to_f / nu, j.to_f / nv)) } }
        nu.times do |i|
          nv.times do |j|
            i2 = closed_u ? (i + 1) % cu : i + 1
            j2 = closed_v ? (j + 1) % cv : j + 1
            m.add_face(idx[i][j], idx[i2][j], idx[i2][j2], idx[i][j2])
          end
        end
        m
      end

      # Write into `entities` as a group: triangulated through PolygonMesh, smoothed (soft + smooth edges between
      # faces whose normals differ by less than the model's soften angle). Returns the group.
      # uv_tile: mm per texture repeat; with a textured material the faces are box-mapped at world scale.
      def to_group(entities, material: nil, name: nil, smooth: true, uv_tile: nil)
        g = entities.add_group
        g.name = name if name
        pm = Geom::PolygonMesh.new(@points.size, @faces.size * 2)
        ids = @points.map { |p| pm.add_point(Procedural.pt(p)) }
        @faces.each do |f|
          q = f.map { |i| ids[i] }.uniq
          next if q.size < 3
          if q.size > 4 || (q.size == 4 && planar?(f))
            pm.add_polygon(q) # caps and planar quads stay one face (concave caps are fine for PolygonMesh)
          else
            (1...(q.size - 1)).each { |k| pm.add_polygon(q[0], q[k], q[k + 1]) }
          end
        end
        flags = smooth ? (Geom::PolygonMesh::AUTO_SOFTEN | Geom::PolygonMesh::SMOOTH_SOFT_EDGES) : Geom::PolygonMesh::NO_SMOOTH_OR_HIDE
        g.entities.add_faces_from_mesh(pm, flags, material)
        g.material = material if material
        Modify.box_map!(g, material, uv_tile) if uv_tile && material&.texture
        g
      end
    end
  end
end
