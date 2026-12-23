"""Studio 3D: what happens to a generated 3D model after it exists, in headless Blender (bpy). One script, three front ends:
the FurniMaker window, ARCHITECT AI's actions and the studio3d skill all call this. Clean-room; no third-party presets or assets.

  blender -b --factory-startup -P studio3d.py -- IN OUT_DIR --ops OPS.json [--report REPORT.json]
  blender -b --factory-startup -P studio3d.py -- --selftest OUT_DIR

IN: .glb .gltf .fbx .obj .stl .ply. OPS: a JSON list run in order, each {"op": ...}:
  {"op": "normalize", "size_mm": [w, d, h] | null, "floor": true}  metres in Blender, centred, standing on z = 0; scaled to the size given
  {"op": "segment", "by": "loose" | "material" | "crease", "min_faces": 50, "angle": 50}
        one mesh into named parts: pieces that touch nothing, per material, or cut along inward creases (a fused piece)
  {"op": "cut", "name": "Door L", "box_mm": [x0, y0, z0, x1, y1, z1]}  the faces inside a box become a named part (a door on a one-piece model)
  {"op": "paint", "box_mm": [x0, y0, z0, x1, y1, z1] | "part": name, "colour": [r, g, b], "roughness": 0.5, "metallic": 0}
        a region (or a named part) given a new finish; the mesh is cut along the box so the finish ends on a clean line
  {"op": "rig", "animate": "none" | "idle" | "wave" | "walk"}         a two-legged upright figure: bones from its proportions, skin weights, a clip
  {"op": "retopo", "mode": "lowpoly" | "quad", "faces": 20000}       lowpoly: shape-keeping decimation; quad: QuadriFlow quads
  {"op": "style", "kind": "voxel" | "brick" | "faceted", "size_mm": 40}  voxel blocks; blocks with studs; flat low-poly facets
  {"op": "animate", "preset": "turntable" | "explode" | "build" | "open", "seconds": 4, "fps": 24, "motion": [...]}
        open: each part that moves, as {"part": name-or-regex, "hinge": {"axis": [x,y,z], "pivot": [x,y,z] mm, "deg": 100}}
        or {"part": ..., "slide": {"dir": [x,y,z], "mm": 400}}; without "motion", parts named door/leaf/lid hinge and drawer slides
  {"op": "export", "formats": ["glb", "fbx", "obj", "stl", "usdz", "3mf"], "name": "model"}
  {"op": "match", "photo": path, "mask": path | null, "crop": [x0, y0, x1, y1] | null, "front": false, "side": null | "front" | "back" | "left" | "right"}
        the model against its photo: outline and colour from the best-fitting view, every difference in words, match.png
        (photo | model | where they differ). A verdict only: matches, close, does not match, or not measured (and why)
  {"op": "fit_photo", "photo": path, "mask": path | null, "prune": true, "tint": true, "front": false}
        toward the photo by what it shows: parts the photo does not show are removed, colours corrected to the photo's
  {"op": "segment", "by": "colour"}                                    a one-skin textured model split by finish, read from its texture
  {"op": "join", "name": "Piece"}                                      the parts back into one mesh
  {"op": "repair", "hole_edges": 64, "scrap_percent": 0.5}           open scraps dropped, small holes filled, faces outward
  {"op": "preview", "frame": 1 | "mid", "px": 768, "yaw": 0, "elev": 15, "distance": 1.2}   (yaw / elev / distance optional)
  {"op": "preview", "frame": 1 | "mid", "px": 768}                    one Workbench frame as PNG (to check the result by eye)
Every op writes a line into the report (what it did, counts, sizes); the run stops at the first failure and says why.
"""
import json, math, os, re, sys, time
import bpy, bmesh
from mathutils import Vector, Matrix

IMPORT = {".glb": lambda p: bpy.ops.import_scene.gltf(filepath=p), ".gltf": lambda p: bpy.ops.import_scene.gltf(filepath=p),
          ".fbx": lambda p: bpy.ops.import_scene.fbx(filepath=p), ".obj": lambda p: bpy.ops.wm.obj_import(filepath=p, use_split_groups=True, use_split_objects=True),  # keeps part names
          ".stl": lambda p: bpy.ops.wm.stl_import(filepath=p), ".ply": lambda p: bpy.ops.wm.ply_import(filepath=p)}
DOOR = re.compile(r"door|leaf|lid|flap", re.I)
DRAWER = re.compile(r"drawer", re.I)


def meshes():
    return [o for o in bpy.context.scene.objects if o.type == "MESH"]


def faces():
    return sum(len(o.data.polygons) for o in meshes())


def bounds(objs=None):
    pts = [o.matrix_world @ Vector(c) for o in (objs or meshes()) for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def size_mm():
    lo, hi = bounds()
    return [round((hi[i] - lo[i]) * 1000, 1) for i in range(3)]


def select_only(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def apply_transforms(objs):
    select_only(objs)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def islands(bm):
    """How many separate pieces a mesh is, by connected vertices."""
    seen, n = set(), 0
    for v in bm.verts:
        if v.index in seen:
            continue
        n += 1
        stack = [v]
        seen.add(v.index)
        while stack:
            for e in stack.pop().link_edges:
                for w in e.verts:
                    if w.index not in seen:
                        seen.add(w.index)
                        stack.append(w)
    return n


def weld_seams(o):
    """A textured GLB or OBJ repeats a vertex wherever the texture has a seam, so one skin arrives as thousands of loose
    scraps: it then reads as a torn shell, splits into hundreds of false parts, and loses surface to the photo fit. The
    repeats are welded (the texture is kept: it sits on the face corners) - but only when the mesh is shattered and
    welding mends it. A piece built from a few touching solids stays as it was."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    before, nv = islands(bm), len(bm.verts)
    if before <= 20:
        bm.free()
        return 0
    lo, hi = bounds([o])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=max((hi - lo).length * 1e-6, 1e-9))
    bm.verts.index_update()
    gone = nv - len(bm.verts) if islands(bm) * 4 <= before else 0
    if gone:
        bm.to_mesh(o.data)
        o.data.update()
    bm.free()
    return gone


def load(path):
    ext = os.path.splitext(path)[1].lower()
    if ext not in IMPORT:
        raise ValueError(f"cannot read {ext} (use {', '.join(sorted(IMPORT))})")
    IMPORT[ext](path)
    ms = meshes()
    if not ms:
        raise ValueError("the file has no mesh")
    # empties and armatures from glTF/FBX: keep the meshes where they are in the world, then drop the rest
    for o in ms:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for o in [o for o in bpy.context.scene.objects if o.type != "MESH"]:
        bpy.data.objects.remove(o)
    apply_transforms(ms)
    welded = sum(weld_seams(o) for o in ms)
    return {"parts": len(ms), "faces": faces(), "size_mm": size_mm(), "seam_vertices_welded": welded}


# ---- ops ----
def op_normalize(a):
    ms = meshes()
    lo, hi = bounds(ms)
    want = a.get("size_mm")
    if want:
        cur = [hi[i] - lo[i] for i in range(3)]
        if min(cur) <= 0:
            raise ValueError("the model is flat in one direction: no size to scale")
        k = [want[i] / 1000.0 / cur[i] for i in range(3)]
        for o in ms:
            o.matrix_world = Matrix.Diagonal((*k, 1.0)) @ o.matrix_world
        apply_transforms(ms)
        lo, hi = bounds(ms)
    shift = Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z if a.get("floor", True) else -(lo.z + hi.z) / 2))
    for o in ms:
        o.location += shift
    apply_transforms(ms)
    return {"size_mm": size_mm()}


def colour_split(o, most=4, apart=0.22, rounds=8):
    """A one-skin textured model split by what it is made of, read from its texture: the colour under each face, grouped
    (at most `most` finishes, two that are closer than `apart` are one), then evened out between neighbours so a
    speck of shadow does not become a part. Each finish gets its own material slot, so the split by material follows.
    Returns the finishes found as [(name, faces)], or [] when the model has no texture or is one colour."""
    import numpy as np
    me = o.data
    img = next((n.image for m in me.materials if m and m.node_tree for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image), None)
    if img is None or not me.uv_layers.active or not me.polygons:
        return []
    w, h = img.size
    px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(h, w, 4)[..., :3]
    nl, nf = len(me.loops), len(me.polygons)
    uv = np.empty(nl * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(nl, 2)
    start = np.empty(nf, np.int32); total = np.empty(nf, np.int32)
    me.polygons.foreach_get("loop_start", start); me.polygons.foreach_get("loop_total", total)
    mid = np.add.reduceat(uv, start, axis=0) / total[:, None]
    rgb = px[np.clip((mid[:, 1] % 1.0 * h).astype(int), 0, h - 1), np.clip((mid[:, 0] % 1.0 * w).astype(int), 0, w - 1)]
    order = np.argsort(rgb.sum(axis=1))
    cen = np.array([rgb[order[int((i + 0.5) * nf / most)]] for i in range(most)])  # seeded from dark to light: the same answer every run
    for _ in range(12):
        lab = np.argmin(((rgb[:, None, :] - cen[None]) ** 2).sum(axis=2), axis=1)
        cen = np.array([rgb[lab == k].mean(axis=0) if (lab == k).any() else cen[k] for k in range(len(cen))])
    group = list(range(len(cen)))  # finishes too close to tell apart are one
    for i in range(len(cen)):
        for j in range(i):
            if np.linalg.norm(cen[i] - cen[j]) < apart:
                group[i] = group[j]
                break
    lab = np.array(group)[lab]
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    near = [[g.index for e in f.edges for g in e.link_faces if g is not f] for f in bm.faces]
    bm.free()
    for _ in range(rounds):  # a face takes the finish most of its neighbours have
        new = lab.copy()
        for i, ns in enumerate(near):
            if ns:
                vals, counts = np.unique(lab[ns], return_counts=True)
                if counts.max() * 2 > len(ns) and vals[counts.argmax()] != lab[i]:
                    new[i] = vals[counts.argmax()]
        if (new == lab).all():
            break
        lab = new
    kinds = [k for k in np.unique(lab) if (lab == k).sum() >= max(0.01 * nf, 4)]
    if len(kinds) < 2:
        return []
    lab = np.array([k if k in kinds else kinds[int(np.argmin([np.linalg.norm(cen[k] - cen[q]) for q in kinds]))] for k in lab])
    kinds.sort(key=lambda k: -float(cen[k].sum()))  # lightest first
    words = ["Light", "Dark"] if len(kinds) == 2 else ["Light"] + [f"Mid {i}" if len(kinds) > 3 else "Mid" for i in range(1, len(kinds) - 1)] + ["Dark"]
    base = me.materials[0]
    me.materials.clear()
    out = []
    for word, k in zip(words, kinds):
        m = base.copy(); m.name = f"{word} finish"
        me.materials.append(m)
        out.append((word, int((lab == k).sum())))
    slot = {k: i for i, k in enumerate(kinds)}
    me.polygons.foreach_set("material_index", np.array([slot[k] for k in lab], np.int32))
    me.update()
    return out


def op_segment(a):
    by, min_f = a.get("by", "loose"), int(a.get("min_faces", 50))
    before, finishes = len(meshes()), []
    generic = re.compile(r"^(mesh|object|model|geometry|group|component|source|piece|node|default|untitled|part)[\s_\d.-]*$|^\d+$", re.I)
    base = lambda n: re.sub(r"\.\d{3}$", "", n)
    # a model that arrives as several named parts is already split: a door with its handle stays one part
    parted = by == "loose" and len(meshes()) >= 2 and not any(generic.match(base(o.name)) for o in meshes())
    for o in list(meshes()):
        if parted:
            break
        if by == "crease":
            # parts of a fused piece meet at inward (concave) creases: the surface is cut along them, so a door proud of its
            # cabinet, or a cushion sunk in its frame, becomes a piece of its own (a clean mesh works best)
            bm = bmesh.new(); bm.from_mesh(o.data)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            thr = math.radians(float(a.get("angle", 50)))
            cut = [e for e in bm.edges if len(e.link_faces) == 2 and not e.is_convex and e.calc_face_angle(0.0) > thr]
            if cut:
                bmesh.ops.split_edges(bm, edges=cut)
            bm.to_mesh(o.data); bm.free()
        if by == "colour":
            finishes += colour_split(o)
        select_only([o])
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.separate(type="MATERIAL" if by in ("material", "colour") else "LOOSE")
        bpy.ops.object.mode_set(mode="OBJECT")
    ms = meshes()
    # a crumb is small in size AND in faces: a 6-face door is a part, a 40-face speck of noise is not
    lo_all, hi_all = bounds(ms)
    diag = max((hi_all - lo_all).length, 1e-6)
    tiny = lambda o: (lambda lo, hi: (hi - lo).length < 0.05 * diag)(*bounds([o]))
    crumbs = [o for o in ms if len(o.data.polygons) < min_f and tiny(o)]
    keep = [o for o in ms if o not in crumbs] or ms[:1]
    # small loose pieces (a bolt, a crumb of noise) join the nearest kept part, never vanish. One join per kept part:
    # a torn generator mesh has thousands of crumbs, and a join for each took over half an hour
    mid = lambda o: o.matrix_world @ (sum((Vector(v) for v in o.bound_box), Vector()) / 8)
    kept_mid, groups = [(k, mid(k)) for k in keep], {}
    for c in crumbs:
        if c not in keep:
            cc = mid(c)
            groups.setdefault(min(kept_mid, key=lambda km: (km[1] - cc).length)[0], []).append(c)
    for near, cs in groups.items():
        select_only([near] + cs)
        bpy.context.view_layer.objects.active = near
        bpy.ops.object.join()
    # a generator's ground plate (a thin slab under the piece, much wider than it) is not part of the furniture
    dropped = 0
    if a.get("drop_ground", True) and len(meshes()) > 1:
        lo_all, hi_all = bounds()
        def dims(o):
            lo, hi = bounds([o])
            return lo, hi - lo
        # thin slabs at the very bottom (a plate's top and underside often come out as two shells)
        flats = [o for o in meshes() if dims(o)[1].z < 0.06 * max(dims(o)[1].x, dims(o)[1].y)  # seen up to 3.6 % on a real plate
                 and dims(o)[0].z - lo_all.z < 0.08 * max(hi_all.z - lo_all.z, 0.01)]  # scraps can hang a little under a plate
        rest = [o for o in meshes() if o not in flats]
        if flats and rest:
            flo, fhi = bounds(flats)
            tol = 0.01 * max(hi_all.x - lo_all.x, hi_all.y - lo_all.y)
            slab_top = fhi.z + 0.01 * max(hi_all.z - lo_all.z, 0.01)
            rlo, rhi = bounds(rest)
            # a generator's plate fills its whole canvas: it holds everything and is as wide as the model's largest side
            # (a lamp's base or a table's foot is neither, and is kept)
            canvas = 0.9 * max(hi_all - lo_all)
            holds = flo.x - tol <= rlo.x and flo.y - tol <= rlo.y and fhi.x + tol >= rhi.x and fhi.y + tol >= rhi.y
            if holds and fhi.x - flo.x >= canvas and fhi.y - flo.y >= canvas:
                # stray shells rise from the plate at its very edge; scraps lie within its thickness; the piece is the rest
                def stray(o):
                    lo, hi = bounds([o])
                    edge = lo.x - flo.x < tol or lo.y - flo.y < tol or fhi.x - hi.x < tol or fhi.y - hi.y < tol
                    return hi.z <= slab_top or (edge and lo.z <= slab_top)
                core = [o for o in rest if not stray(o)]
                if core:
                    clo, chi = bounds(core)
                    if (fhi.x - flo.x) * (fhi.y - flo.y) >= 2 * (chi.x - clo.x) * (chi.y - clo.y):
                        def under(o):  # a flat foot or sled base lies under the piece: kept, though it is as thin as the plate
                            c = centre(o)
                            return bounds([o])[1].z <= slab_top and clo.x <= c.x <= chi.x and clo.y <= c.y <= chi.y
                        for o in flats + [o for o in rest if o not in core and not under(o)]:
                            bpy.data.objects.remove(o); dropped += 1
    # names by height (Base, Body, Top), or by the material they carry
    # a part keeps a meaningful name it came with ("Door L"); split pieces and exporters' names ("Mesh", "Object.003") get one
    ms = sorted(meshes(), key=lambda o: bounds([o])[0].z)
    counts = {}
    for o in ms:
        counts[base(o.name)] = counts.get(base(o.name), 0) + 1
    for i, o in enumerate(ms):
        used = o.data.materials[o.data.polygons[0].material_index] if o.data.materials and o.data.polygons else None
        mat = used.name if used else ""  # the finish its faces carry (a split part keeps every slot, so not the first one)
        if by == "material" and mat:
            o.name = mat
        elif by == "colour" and finishes and mat.endswith(" finish"):
            o.name = mat[:-7] + " part"
        elif counts[base(o.name)] > 1 or generic.match(base(o.name)):
            o.name = f"Part {i + 1:02d}"
        else:
            o.name = base(o.name)
    fronts = name_fronts(ms) if by == "crease" else []
    return {"parts_before": before, "parts": len(ms), "ground_plates_removed": dropped, "fronts_named": fronts, "finishes": finishes, "names": [o.name for o in ms]}


def name_fronts(ms):
    """Doors and drawer fronts among the parts of a one-piece model, by their shape: a thin panel on the front face (-Y),
    wide and low = a drawer, otherwise a door, left or right of the middle. Named so that "open" finds them."""
    if len(ms) < 2:
        return []
    lo_all, hi_all = bounds(ms)
    size = hi_all - lo_all
    panels = []
    for o in ms:
        lo, hi = bounds([o])
        d = hi - lo
        if d.y < 0.15 * max(d.x, d.z) and lo.y - lo_all.y < 0.1 * max(size.y, 1e-6) and d.x * d.z >= 0.03 * size.x * size.z and d.x * d.z < 0.9 * size.x * size.z:
            panels.append((o, lo, hi, d))
    named, drawers, doors = [], 0, {"L": 0, "R": 0}
    mid = (lo_all.x + hi_all.x) / 2
    for o, lo, hi, d in sorted(panels, key=lambda t: (-t[2].z, t[1].x)):
        if d.x > 1.6 * d.z:
            drawers += 1
            o.name = "Drawer" if drawers == 1 else f"Drawer {drawers}"
        else:
            side = "L" if (lo.x + hi.x) / 2 < mid else "R"
            doors[side] += 1
            o.name = f"Door {side}" if doors[side] == 1 else f"Door {side} {doors[side]}"
        named.append(o.name)
    return named


def op_retopo(a):
    mode, target = a.get("mode", "lowpoly"), int(a.get("faces", 20000))
    total = max(faces(), 1)
    for o in meshes():
        share = max(int(target * len(o.data.polygons) / total), 12)
        select_only([o])
        if mode == "quad":
            bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.remove_doubles(threshold=0.0005); bpy.ops.object.mode_set(mode="OBJECT")
            try:
                r = bpy.ops.object.quadriflow_remesh(target_faces=share, use_mesh_symmetry=False, use_preserve_sharp=True, use_preserve_boundary=True)
            except RuntimeError as e:
                r = {"CANCELLED"}
            if "FINISHED" not in r:  # QuadriFlow needs a closed manifold: fall back to a voxel remesh then quads by decimation
                m = o.modifiers.new("vox", "REMESH"); m.mode = "VOXEL"
                d = max(o.dimensions) or 1.0
                m.voxel_size = d / max(math.sqrt(share) * 1.2, 8)
                bpy.ops.object.modifier_apply(modifier=m.name)
        else:  # Decimate counts triangles: a quad is two
            tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
            if tris <= share:
                continue
            m = o.modifiers.new("dec", "DECIMATE"); m.ratio = share / tris
            bpy.ops.object.modifier_apply(modifier=m.name)
        o.data.shade_smooth() if hasattr(o.data, "shade_smooth") else None
    quads = sum(1 for o in meshes() for p in o.data.polygons if len(p.vertices) == 4)
    return {"faces": faces(), "quad_share": round(quads / max(faces(), 1), 3)}


def op_style(a):
    kind, s = a.get("kind", "voxel"), float(a.get("size_mm", 40)) / 1000.0
    for o in meshes():
        select_only([o])
        if kind in ("voxel", "brick"):
            m = o.modifiers.new("blocks", "REMESH"); m.mode = "BLOCKS"
            d = max(o.dimensions) or s
            # blocks of size s: the octree splits the largest side 2^depth times, scaled down to cells of exactly s
            depth = max(1, min(10, math.ceil(math.log2(max(d / s, 2)))))
            m.octree_depth, m.scale = depth, min(0.99, max(0.05, (d / s) / 2 ** depth))
            m.use_remove_disconnected = False
            bpy.ops.object.modifier_apply(modifier=m.name)
        elif kind == "faceted":
            m = o.modifiers.new("facet", "DECIMATE"); m.decimate_type = "COLLAPSE"; m.ratio = min(1.0, 400 / max(len(o.data.polygons), 1))
            bpy.ops.object.modifier_apply(modifier=m.name)
        else:
            raise ValueError(f"style: voxel, brick or faceted (not {kind})")
        for p in o.data.polygons:
            p.use_smooth = False
    studs = 0
    if kind == "brick":  # a stud on every upward block face, a block's width apart
        r = s * 0.3
        for o in list(meshes()):
            mw, seen = o.matrix_world, set()
            for p in o.data.polygons:
                if (mw.to_3x3() @ p.normal).z > 0.9:
                    c = mw @ p.center
                    key = (round(c.x / s), round(c.y / s), round(c.z / (s / 4)))
                    if key in seen:
                        continue
                    seen.add(key)
                    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=r, depth=s * 0.35, location=(c.x, c.y, c.z + s * 0.175))
                    stud = bpy.context.active_object
                    stud.data.materials.append(o.active_material) if o.active_material else None
                    stud.parent = o
                    stud.matrix_parent_inverse = o.matrix_world.inverted()
                    studs += 1
            kids = [k for k in o.children if k.type == "MESH"]
            if kids:
                select_only([o] + kids); bpy.context.view_layer.objects.active = o; bpy.ops.object.join()
    return {"faces": faces(), "studs": studs}


def op_cut(a):
    """A named part cut out of a fused mesh by a box (world mm, after normalize): the faces inside it become their own part,
    so a door or a drawer front on a one-piece model can then hinge or slide. The cut edges are left open (a shell)."""
    b = [v / 1000.0 for v in a["box_mm"]]
    lo, hi = Vector((min(b[0], b[3]), min(b[1], b[4]), min(b[2], b[5]))), Vector((max(b[0], b[3]), max(b[1], b[4]), max(b[2], b[5])))
    name, made, total = a.get("name", "Cut part"), [], 0
    for o in list(meshes()):
        olo, ohi = bounds([o])
        if any(ohi[i] < lo[i] or olo[i] > hi[i] for i in range(3)):
            continue
        bm = bmesh.new(); bm.from_mesh(o.data)
        inv = o.matrix_world.inverted()
        for i in range(3):  # a clean edge along each face of the box
            for co, sgn in ((lo, 1), (hi, -1)):
                n = Vector((0, 0, 0)); n[i] = sgn
                p = Vector((0, 0, 0)); p[i] = co[i]
                geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
                bmesh.ops.bisect_plane(bm, geom=geom, plane_co=inv @ p, plane_no=(inv.to_3x3().transposed().inverted() @ n).normalized(), dist=1e-7)
        eps = 1e-6
        inside = [f for f in bm.faces if all(lo[i] - eps <= (o.matrix_world @ f.calc_center_median())[i] <= hi[i] + eps for i in range(3))]
        if not inside or len(inside) == len(bm.faces):
            bm.free(); continue
        for f in bm.faces:
            f.select = f in set(inside)
        bm.to_mesh(o.data); bm.free()
        before = set(meshes())
        select_only([o])
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT")
        made += [m for m in meshes() if m not in before]
        total += len(inside)
    if not made:
        raise ValueError(f"cut: nothing of the model lies inside the box {a['box_mm']} (sizes in mm, after normalize)")
    if len(made) > 1:
        select_only(made); bpy.ops.object.join()
    part = bpy.context.view_layer.objects.active if len(made) > 1 else made[0]
    part.name = name
    return {"part": part.name, "faces": total, "parts": len(meshes())}


def op_paint(a):
    """Repaint a region: every face inside a box (world mm, after normalize), or a whole named part, gets a new finish -
    a colour, with how rough and how metallic it is. The mesh is cut cleanly along the box, so the new finish ends on a
    straight line. Replaces the texture there with the flat colour (a brush over the surface, not an image edit)."""
    col = [float(c) for c in a.get("colour", [0.8, 0.8, 0.8])]
    if len(col) != 3 or not all(0 <= c <= 1 for c in col):
        raise ValueError("paint: colour as [r, g, b], each 0-1")
    to_lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    mat = bpy.data.materials.new(a.get("finish", "Painted finish"))
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*[to_lin(c) for c in col], 1)
    bsdf.inputs["Roughness"].default_value = float(a.get("roughness", 0.5))
    bsdf.inputs["Metallic"].default_value = float(a.get("metallic", 0.0))
    mat.diffuse_color = (*[to_lin(c) for c in col], 1)
    painted, parts = 0, []
    if a.get("part"):
        pat = re.compile(a["part"], re.I)
        hits = [o for o in meshes() if o.name == a["part"] or pat.search(o.name)]
        if not hits:
            raise ValueError(f"paint: no part matches {a['part']!r}")
        for o in hits:
            o.data.materials.clear(); o.data.materials.append(mat)
            painted += len(o.data.polygons); parts.append(o.name)
    else:
        b = [v / 1000.0 for v in a["box_mm"]]
        lo, hi = Vector((min(b[0], b[3]), min(b[1], b[4]), min(b[2], b[5]))), Vector((max(b[0], b[3]), max(b[1], b[4]), max(b[2], b[5])))
        for o in meshes():
            olo, ohi = bounds([o])
            if any(ohi[i] < lo[i] or olo[i] > hi[i] for i in range(3)):
                continue
            bm = bmesh.new(); bm.from_mesh(o.data)
            inv = o.matrix_world.inverted()
            for i in range(3):
                for co, sgn in ((lo, 1), (hi, -1)):
                    n = Vector((0, 0, 0)); n[i] = sgn
                    pt = Vector((0, 0, 0)); pt[i] = co[i]
                    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=inv @ pt,
                                           plane_no=(inv.to_3x3().transposed().inverted() @ n).normalized(), dist=1e-7)
            eps = 1e-6
            inside = [f for f in bm.faces if all(lo[i] - eps <= (o.matrix_world @ f.calc_center_median())[i] <= hi[i] + eps for i in range(3))]
            if inside:
                o.data.materials.append(mat)
                slot = len(o.data.materials) - 1
                for f in inside:
                    f.material_index = slot
                painted += len(inside); parts.append(o.name)
            bm.to_mesh(o.data); bm.free()
        if not painted:
            raise ValueError(f"paint: nothing of the model lies inside the box {a['box_mm']} (sizes in mm, after normalize)")
    return {"faces_painted": painted, "parts": parts, "finish": mat.name, "colour": col}


# a two-legged figure standing upright (Z up), arms out (T) or down and out (A): bones placed from its own proportions
def op_rig(a):
    ms = meshes()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = [o.matrix_world @ v.co for o in ms for v in o.data.vertices]
    lo, hi = bounds(ms)
    H, cx, cy = hi.z - lo.z, (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
    if H <= 0 or H < 0.8 * max(hi.x - lo.x, hi.y - lo.y) * 0.6:
        raise ValueError("rig: needs an upright two-legged figure (taller than it is deep), standing on the floor")
    z = lambda f: lo.z + f * H
    side = {}
    for s, sg in (("L", 1), ("R", -1)):  # L is the figure's left = +X when it faces -Y
        arm = [p for p in pts if sg * (p.x - cx) > 0.8 * (hi.x - lo.x) / 2]
        hand = Vector((cx + sg * (hi.x - lo.x) / 2, cy, sum(p.z for p in arm) / len(arm))) if arm else Vector((cx + sg * 0.3 * H, cy, z(0.45)))
        feet = [p for p in pts if p.z < z(0.08) and sg * (p.x - cx) > 0]
        fx = sum(p.x for p in feet) / len(feet) if feet else cx + sg * 0.08 * H
        side[s] = {"shoulder": Vector((cx + sg * 0.11 * H, cy, z(0.81))), "hand": hand,
                   "hip": Vector((cx + sg * max(abs(fx - cx), 0.03 * H) * 0.9, cy, z(0.52))), "foot": Vector((fx, cy, lo.z + 0.02 * H))}
    arm_data = bpy.data.armatures.new("Rig")
    rig = bpy.data.objects.new("Rig", arm_data)
    bpy.context.scene.collection.objects.link(rig)
    select_only([rig]); bpy.ops.object.mode_set(mode="EDIT")
    def bone(name, head, tail, parent=None, connect=False):
        b = arm_data.edit_bones.new(name); b.head, b.tail = head, tail
        if parent:
            b.parent, b.use_connect = arm_data.edit_bones[parent], connect
        return b
    c = lambda f: Vector((cx, cy, z(f)))
    bone("hips", c(0.52), c(0.60)); bone("spine", c(0.60), c(0.72), "hips", True); bone("chest", c(0.72), c(0.83), "spine", True)
    bone("head", c(0.86), c(1.0), "chest")
    for s, d in side.items():
        el = (d["shoulder"] + d["hand"]) / 2
        bone(f"upper_arm.{s}", d["shoulder"], el, "chest"); bone(f"forearm.{s}", el, d["hand"], f"upper_arm.{s}", True)
        knee = (d["hip"] + d["foot"]) / 2 + Vector((0, -0.01 * H, 0))
        bone(f"thigh.{s}", d["hip"], knee, "hips"); bone(f"shin.{s}", knee, d["foot"], f"thigh.{s}", True)
    bpy.ops.object.mode_set(mode="OBJECT")
    how = "automatic weights"
    select_only(ms + [rig]); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    def weighted(o):
        return any(g.weight > 0 for v in o.data.vertices for g in v.groups)
    if not all(weighted(o) for o in ms):  # bone heat fails on open or self-crossing meshes: weights by distance to each bone
        for o in ms:
            o.vertex_groups.clear()
            for m in [m for m in o.modifiers if m.type == "ARMATURE"]:
                o.modifiers.remove(m)
        select_only(ms + [rig]); bpy.context.view_layer.objects.active = rig
        bpy.ops.object.parent_set(type="ARMATURE_ENVELOPE")
        how = "envelope weights (the mesh is open or crosses itself)"
        if not all(weighted(o) for o in ms):
            raise ValueError("rig: the mesh could not be bound to the bones")
    clip = a.get("animate", "none")
    fps, secs = int(a.get("fps", 24)), float(a.get("seconds", 4))
    n = max(int(fps * secs), 8)
    sc = bpy.context.scene
    if clip != "none":
        sc.render.fps, sc.frame_start, sc.frame_end = fps, 1, n
        pb = rig.pose.bones
        for b in pb:
            b.rotation_mode = "QUATERNION"
        def pose(f, **rot):  # bone name (dots as __) -> (world axis, degrees): turned about that axis as the figure stands
            for b in pb:
                ax, deg = rot.get(b.name.replace(".", "__"), ("X", 0))
                rest = b.bone.matrix_local.to_3x3()
                b.rotation_quaternion = (rest.inverted() @ Matrix.Rotation(math.radians(deg), 3, ax) @ rest).to_quaternion()
                b.keyframe_insert("rotation_quaternion", frame=f)
        q = [1, 1 + n // 4, 1 + n // 2, 1 + 3 * n // 4, n]
        if clip == "idle":
            for f, k in zip(q, (0, 1, 0, -1, 0)):
                pose(f, chest=("Y", 2 * k), head=("Z", -4 * k), spine=("X", 1.5 * k))
        elif clip == "wave":  # the right arm (at -X) goes up, the forearm waves
            for f, k in zip(q, (0, 1, -1, 1, 0)):
                up = 0 if f in (1, n) else 1
                pose(f, upper_arm__R=("Y", 60 * up), forearm__R=("Y", (25 + 20 * k) * up), head=("Y", -4 * up))
        elif clip == "walk":  # in place: legs swing about the side-to-side axis, arms opposite
            for f, k in zip(q, (0, 1, 0, -1, 0)):
                pose(f, thigh__L=("X", 28 * k), thigh__R=("X", -28 * k), shin__L=("X", 20 * max(k, 0)), shin__R=("X", 20 * max(-k, 0)),
                     upper_arm__L=("Z", 20 * k), upper_arm__R=("Z", 20 * k), chest=("Z", -4 * k))
        else:
            raise ValueError(f"rig animate: none, idle, wave or walk (not {clip})")
        sc.frame_set(1)
    return {"bones": len(arm_data.bones), "weights": how, "clip": clip, "frames": n if clip != "none" else 0}


def deformed_bounds():
    """Bounds of the meshes as posed on the current frame (armature applied)."""
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in meshes():
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        pts += [ev.matrix_world @ v.co for v in me.vertices]
        ev.to_mesh_clear()
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def export_3mf(path):
    """3MF (the 3D-printing package): a zip with one XML model, millimetres, one object per part. Written here because
    Blender ships no 3MF writer. Geometry only (no colour)."""
    import zipfile
    from xml.sax.saxutils import quoteattr
    dg = bpy.context.evaluated_depsgraph_get()
    objs, items = [], []
    for i, o in enumerate(meshes(), 1):
        ev = o.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles()
        mw = ev.matrix_world
        vs = "".join('<vertex x="%.4f" y="%.4f" z="%.4f"/>' % tuple((mw @ v.co) * 1000.0) for v in me.vertices)
        ts = "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(t.vertices) for t in me.loop_triangles)
        ev.to_mesh_clear()
        objs.append(f'<object id="{i}" type="model" name={quoteattr(o.name)}><mesh><vertices>{vs}</vertices><triangles>{ts}</triangles></mesh></object>')
        items.append(f'<item objectid="{i}"/>')
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             f'<resources>{"".join(objs)}</resources><build>{"".join(items)}</build></model>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                    '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        zf.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        zf.writestr("3D/3dmodel.model", model)


def read_3mf(path):
    """What a 3MF holds, read back: unit, part names, triangle count, size in mm."""
    import zipfile
    import xml.etree.ElementTree as ET
    ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
    with zipfile.ZipFile(path) as zf:
        root = ET.fromstring(zf.read("3D/3dmodel.model"))
    vs = [(float(v.get("x")), float(v.get("y")), float(v.get("z"))) for v in root.iterfind(".//m:vertex", ns)]
    return {"unit": root.get("unit"), "names": [o.get("name") for o in root.iterfind(".//m:object", ns)],
            "triangles": len(root.findall(".//m:triangle", ns)), "items": len(root.findall(".//m:item", ns)),
            "size_mm": [round(max(v[i] for v in vs) - min(v[i] for v in vs), 1) for i in range(3)]}


def centre(o):
    lo, hi = bounds([o])
    return (lo + hi) / 2


def key(o, frame):
    o.keyframe_insert("location", frame=frame)
    o.keyframe_insert("rotation_euler", frame=frame)
    o.keyframe_insert("scale", frame=frame)


def op_animate(a):
    sc = bpy.context.scene
    fps, secs = int(a.get("fps", 24)), float(a.get("seconds", 4))
    n = max(int(fps * secs), 2)
    sc.render.fps, sc.frame_start, sc.frame_end = fps, 1, n
    ms = meshes()
    preset = a.get("preset", "turntable")
    moved = []
    if preset == "turntable":
        root = bpy.data.objects.new("Turntable", None)
        sc.collection.objects.link(root)
        for o in ms:
            o.parent = root
        root.rotation_euler = (0, 0, 0); key(root, 1)
        root.rotation_euler = (0, 0, 2 * math.pi); key(root, n)
        for fc in root.animation_data.action.fcurves if hasattr(root.animation_data.action, "fcurves") else []:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
        moved = ["Turntable"]
    elif preset in ("explode", "build"):
        if len(ms) < 2:
            raise ValueError(f"{preset} needs separate parts: segment the model first (one fused mesh cannot come apart)")
        lo, hi = bounds(ms)
        mid, span = (lo + hi) / 2, max((hi - lo).length, 0.1)
        order = sorted(ms, key=lambda o: centre(o).z)
        for i, o in enumerate(order):
            home = o.location.copy()
            out = centre(o) - mid
            out = out.normalized() if out.length > 1e-6 else Vector((0, 0, 1))
            if preset == "explode":  # together, apart, together again
                o.location = home; key(o, 1); key(o, max(n // 6, 2))
                o.location = home + out * span * 0.45; key(o, n // 2)
                o.location = home; key(o, n - max(n // 6, 1)); key(o, n)
            else:  # each part drops in from above, bottom first
                f0 = 1 + int(i * (n * 0.8) / len(order))
                o.location = home + Vector((0, 0, span)); o.scale = (0.001, 0.001, 0.001); key(o, 1); key(o, f0)
                o.location = home; o.scale = (1, 1, 1); key(o, min(f0 + max(n // (len(order) + 2), 4), n))
            moved.append(o.name)
    elif preset == "open":
        motion = a.get("motion")
        if not motion:  # parts named door / drawer: hinge on the outer vertical edge, slide forward (-Y, the front)
            motion = []
            lo_all, hi_all = bounds(ms)
            mid_x = (lo_all.x + hi_all.x) / 2
            for o in ms:
                lo, hi = bounds([o])
                if DRAWER.search(o.name):
                    motion.append({"part": o.name, "slide": {"dir": [0, -1, 0], "mm": round((hi_all.y - lo_all.y) * 700)}})
                elif DOOR.search(o.name):
                    left = (lo.x + hi.x) / 2 < mid_x
                    px = lo.x if left else hi.x
                    motion.append({"part": o.name, "hinge": {"axis": [0, 0, 1], "pivot": [px * 1000, lo.y * 1000, lo.z * 1000], "deg": -100 if left else 100}})
        if not motion:
            raise ValueError("open: no moving parts (name them door / drawer / lid, or give \"motion\")")
        for mv in motion:
            pat = re.compile(mv["part"], re.I) if isinstance(mv.get("part"), str) else None
            hits = [o for o in ms if pat and (o.name == mv["part"] or pat.search(o.name))]
            if not hits:
                raise ValueError(f"open: no part matches {mv.get('part')!r}")
            for o in hits:
                home = o.matrix_world.copy()
                if "hinge" in mv:
                    h = mv["hinge"]
                    piv = Vector(h["pivot"]) / 1000.0
                    rot = Matrix.Rotation(math.radians(h.get("deg", 90)), 4, Vector(h.get("axis", [0, 0, 1])).normalized())
                    shut, opened = home, Matrix.Translation(piv) @ rot @ Matrix.Translation(-piv) @ home
                else:
                    s = mv["slide"]
                    shut, opened = home, Matrix.Translation(Vector(s.get("dir", [0, -1, 0])).normalized() * s.get("mm", 300) / 1000.0) @ home
                for f, m in ((1, shut), (max(n // 5, 2), shut), (n // 2, opened), (n - max(n // 5, 1), opened), (n, shut)):
                    o.matrix_world = m; key(o, f)
                o.matrix_world = home
                moved.append(o.name)
    else:
        raise ValueError(f"animate: turntable, explode, build or open (not {preset})")
    sc.frame_set(1)
    return {"preset": preset, "frames": n, "fps": fps, "moving": moved}


def op_export(a, out_dir):
    name = re.sub(r"[^\w.-]+", "_", a.get("name", "model"))[:60] or "model"
    files = {}
    anim = any(o.animation_data for o in bpy.context.scene.objects)
    for fmt in a.get("formats", ["glb"]):
        p = os.path.join(out_dir, f"{name}.{fmt}")
        bpy.ops.object.select_all(action="SELECT")
        if fmt == "glb":
            # one clip for the whole piece: each part's action goes on an NLA track of the same name, which glTF merges into
            # one animation (per-part actions would be separate clips, and a viewer plays only one at a time)
            held = []
            for o in bpy.context.scene.objects:
                ad = o.animation_data
                if ad and ad.action:
                    tr = ad.nla_tracks.new(); tr.name = "Clip"
                    tr.strips.new("Clip", int(ad.action.frame_range[0]), ad.action)
                    held.append((o, ad.action, tr)); ad.action = None
            try:
                bpy.ops.export_scene.gltf(filepath=p, export_format="GLB", export_animations=anim,
                                          export_animation_mode="NLA_TRACKS" if held else "ACTIONS", export_apply=True)
            finally:
                for o, act, tr in held:
                    o.animation_data.nla_tracks.remove(tr); o.animation_data.action = act
        elif fmt == "fbx":
            bpy.ops.export_scene.fbx(filepath=p, bake_anim=anim, apply_unit_scale=True, add_leaf_bones=False)
        elif fmt == "obj":
            bpy.ops.wm.obj_export(filepath=p, export_materials=True)
        elif fmt == "stl":
            bpy.ops.wm.stl_export(filepath=p)
        elif fmt == "usdz":
            bpy.ops.wm.usd_export(filepath=p, export_animation=anim)
        elif fmt == "3mf":
            export_3mf(p)
        else:
            raise ValueError(f"export: glb, fbx, obj, stl, usdz or 3mf (not {fmt})")
        if not os.path.isfile(p) or os.path.getsize(p) < 64:
            raise RuntimeError(f"export {fmt}: no file written")
        files[fmt] = {"path": p, "bytes": os.path.getsize(p)}
    return {"files": files, "animated": anim}


def op_preview(a, out_dir):
    sc = bpy.context.scene
    f = a.get("frame", 1)
    sc.frame_set(int((sc.frame_start + sc.frame_end) / 2) if f == "mid" else int(f))
    lo, hi = bounds()
    mid, span = (lo + hi) / 2, max((hi - lo).length, 0.1)
    cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
    sc.collection.objects.link(cam)
    if "yaw" in a or "elev" in a:  # a chosen viewpoint: yaw 0 looks at the front (-y), elev above the horizon, degrees
        y, e = math.radians(float(a.get("yaw", 0))), math.radians(float(a.get("elev", 15)))
        view = Vector((math.sin(y) * math.cos(e), -math.cos(y) * math.cos(e), math.sin(e)))
    else:
        view = Vector((0.9, -1.3, 0.7)).normalized()
    cam.location = mid + view * span * float(a.get("distance", 1.2))  # the piece fills the frame (it was a quarter of it)
    cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = float(a.get("lens", 40))
    sc.camera = cam
    # the real materials under soft light (metal and texture as they are); Workbench only where that engine is missing
    engines = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    eevee = next((e for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE") if e in engines), None)
    if a.get("engine", "eevee") == "eevee" and eevee:
        return preview_eevee(a, out_dir, cam, eevee, mid, span)
    sc.render.engine = "BLENDER_WORKBENCH"
    textured = any(n.type == "TEX_IMAGE" and n.image for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes)
    sc.display.shading.light, sc.display.shading.color_type = "STUDIO", "TEXTURE" if textured else "MATERIAL"
    sc.display.shading.show_cavity = True
    px = int(a.get("px", 768))
    sc.render.resolution_x = sc.render.resolution_y = px
    p = os.path.join(out_dir, f"preview_{sc.frame_current:04d}.png")
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
    return {"png": p, "frame": sc.frame_current}


# ---- match: the model set against the photo it was made from ----
def read_image(path):
    """An image file as a float array (rows top to bottom, RGBA 0-1, as stored: sRGB)."""
    import numpy as np
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape(h, w, 4)[::-1].copy()


def write_image(path, arr):
    import numpy as np
    h, w = arr.shape[:2]
    img = bpy.data.images.new("out", w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(arr[::-1], dtype=np.float32).ravel())
    img.filepath_raw, img.file_format = path, "PNG"
    img.save(); bpy.data.images.remove(img)


def render_view(yaw, elev, res, out_dir, dist=None):
    """The model alone from yaw (0 = its front, degrees) and elevation: flat colours, clear background. Seen straight on
    (orthographic), or with a camera's perspective from `dist` times the model's diagonal away."""
    sc = bpy.context.scene
    lo, hi = bounds()
    mid, span = (lo + hi) / 2, max((hi - lo).length, 0.01)
    y, e = math.radians(yaw), math.radians(elev)
    d = Vector((math.sin(y) * math.cos(e), -math.cos(y) * math.cos(e), math.sin(e)))
    cam = bpy.data.objects.new("MatchCam", bpy.data.cameras.new("MatchCam"))
    sc.collection.objects.link(cam)
    cam.data.type, cam.data.ortho_scale = "ORTHO", span * 1.05
    cam.data.clip_end = span * 10
    cam.location = mid + d * span * 3
    if dist:
        cam.data.type, cam.data.angle = "PERSP", 2 * math.asin(min(0.55 / dist, 0.95))
        cam.data.clip_start = span * 0.01  # the default (0.1 m) cuts into a small piece seen from near
        cam.location = mid + d * span * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    textured = any(n.type == "TEX_IMAGE" and n.image for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes)
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_cavity, sh.show_shadows = "FLAT", "TEXTURE" if textured else "MATERIAL", False, False
    sc.render.film_transparent = True
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    path = os.path.join(out_dir, "_match_view.png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
    arr = read_image(path)
    os.remove(path)
    return arr


def resize_nn(arr, h, w):
    import numpy as np
    yi = np.clip((np.arange(h) * arr.shape[0] / h).astype(int), 0, arr.shape[0] - 1)
    xi = np.clip((np.arange(w) * arr.shape[1] / w).astype(int), 0, arr.shape[1] - 1)
    return arr[np.ix_(yi, xi)]


def tight(view):
    """A rendered view cut to the model's own box: (rgb, mask, box) - box (y0, y1, x0, x1) so a part's render can be cut the same."""
    import numpy as np
    m = view[..., 3] > 0.5
    ys, xs = np.nonzero(m)
    if len(ys) == 0:
        return None
    box = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
    return view[box[0]:box[1], box[2]:box[3], :3], m[box[0]:box[1], box[2]:box[3]], box


def place(src_rgb, src_m, H, W, size, cy, cx):
    """The cut view set into the photo's frame (H x W): its longer side `size` of the frame's longer side, its centre at
    (cy, cx) as fractions of the frame. What falls outside the frame is cut off, as the photo's edge cuts the piece."""
    import numpy as np
    k = size * max(H, W) / max(src_m.shape)
    h, w = max(int(round(src_m.shape[0] * k)), 1), max(int(round(src_m.shape[1] * k)), 1)
    m, c = resize_nn(src_m, h, w), resize_nn(src_rgb, h, w)
    y0, x0 = int(round(cy * H - h / 2)), int(round(cx * W - w / 2))
    out_m, out_c = np.zeros((H, W), bool), np.ones((H, W, 3), np.float32)
    ys, ye, xs, xe = max(y0, 0), min(y0 + h, H), max(x0, 0), min(x0 + w, W)
    if ys < ye and xs < xe:
        out_m[ys:ye, xs:xe] = m[ys - y0:ye - y0, xs - x0:xe - x0]
        out_c[ys:ye, xs:xe] = c[ys - y0:ye - y0, xs - x0:xe - x0]
    return out_c, out_m


def relit(P, V, both, light=None):
    """The model's flat colours as the photo's light would show them: (colours, brightness, sheen). One brightness and one
    sheen (a neutral lift) for the whole piece, fitted to the photo where the two overlap, or the `light` (brightness,
    sheen) given. A photo is lit and a texture is not: the true model of a black leather chair read 'darker than its
    photo' everywhere. Hue is left alone. Both are kept to what a photo's light does (brightness 0.6 to 1.8, the lift
    at most 0.05 of white): wider, and a black model passed for a grey one, walnut for oak. What is left over is a
    difference, named by match and corrected by fit_photo."""
    import numpy as np
    lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    if light:
        a, s = light
    elif both.sum() < 20:
        return V, 1.0, 0.0
    else:
        p, v = lin(P[both]).mean(axis=1), lin(V[both]).mean(axis=1)
        # the darker and the lighter half of each, not pixel against pixel: the two never line up exactly
        (pl, ph), (vl, vh) = ((x[x <= np.median(x)].mean(), x[x >= np.median(x)].mean()) for x in (p, v))
        a = float(np.clip((ph - pl) / (vh - vl), 0.6, 1.8)) if vh - vl > 0.01 else float(np.clip(p.mean() / max(v.mean(), 1e-3), 0.6, 1.8))
        s = float(np.clip(p.mean() / a - v.mean(), 0.0, 0.05 / a))
        a = float(np.clip(p.mean() / max(v.mean() + s, 1e-3), 0.6, 1.8))
        s = min(s, 0.05 / a)
    out = np.clip(a * (lin(V) + s), 0, 1)
    return np.where(out <= 0.0031308, out * 12.92, 1.055 * np.maximum(out, 1e-9) ** (1 / 2.4) - 0.055).astype(np.float32), a, s


def photo_cutout(a):
    """The photo and the piece's mask in it: (rgb, mask, how) or (None, None, why not)."""
    import numpy as np
    photo = read_image(a["photo"])
    rgb, alpha = photo[..., :3], photo[..., 3]
    if a.get("mask"):
        m = read_image(a["mask"])
        if m.shape[:2] != rgb.shape[:2]:
            raise ValueError("the mask is not the photo's size")
        mask, how = m[..., :3].mean(axis=2) > 0.5, "the mask given"
    elif alpha.min() < 0.5:
        mask, how = alpha > 0.5, "the photo's transparency"
    else:
        h, w = rgb.shape[:2]
        b = max(int(min(h, w) * 0.03), 1)
        edge = np.concatenate([rgb[:b].reshape(-1, 3), rgb[-b:].reshape(-1, 3), rgb[:, :b].reshape(-1, 3), rgb[:, -b:].reshape(-1, 3)])
        bg = np.median(edge, axis=0)
        if np.abs(edge - bg).mean() > 0.06:
            return None, None, "the photo's background is not plain and no cut-out was given: the outline cannot be compared"
        mask, how = np.abs(rgb - bg).sum(axis=2) > 0.18, "the photo's plain background"
    if a.get("crop"):
        x0, y0, x1, y1 = a["crop"]
        h, w = mask.shape
        keep = np.zeros_like(mask); keep[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = True
        mask = mask & keep
    if mask.mean() < 0.01:
        return None, None, "nothing of the piece was found in the photo"
    return rgb, mask, how


def seen_side(a):
    """Which side of the model a photo is known to show, from an op's arguments: "side", or "front": true."""
    return a.get("side") or ("front" if a.get("front") else None)


def align(rgb, mask, out_dir, top_views=1, front=None):
    """Where the model sits in the photo: the camera (yaw, elevation, distance - None is straight on) and the placement in
    the frame that fit its outline best, colour (under the photo's light, see relit) deciding between views. A piece the photo's edge cuts is fitted on what the photo shows.
    front: the side the photo is known to show ("front" for a model made from that photo, or "back", "left", "right"; True
    is "front"), so only views within a quarter turn of it are tried, a view straight from the next side not among them.
    A chair's outline is nearly the same from behind, and its back was chosen (yaw 195) on a front photo."""
    import numpy as np
    centre = {"front": 0, "right": 90, "back": 180, "left": 270}.get("front" if front is True else front)
    away = lambda yaw: centre is not None and abs((yaw - centre + 180) % 360 - 180) >= 90
    L = 72
    H, W = (L, max(int(round(L * mask.shape[1] / mask.shape[0])), 8)) if mask.shape[0] >= mask.shape[1] else (max(int(round(L * mask.shape[0] / mask.shape[1])), 8), L)
    pm, pc = resize_nn(mask, H, W), resize_nn(rgb, H, W)
    ys, xs = np.nonzero(pm)
    by0, by1, bx0, bx1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    cut = bool(pm[0].any() or pm[-1].any() or pm[:, 0].any() or pm[:, -1].any())
    base = max(by1 - by0, bx1 - bx0) / max(H, W)
    cy0, cx0 = (by0 + by1) / 2 / H, (bx0 + bx1) / 2 / W
    # the model may be larger than what the photo shows of it (the edge cuts it, or the generator added a piece beside it)
    sizes = [base * f for f in (0.94, 1.0, 1.06, 1.15, 1.3, 1.5, 1.75, 2.0, 2.3)]
    offs = [(dy * (by1 - by0) / H, dx * (bx1 - bx0) / W) for dy in np.linspace(-0.45, 0.45, 9) for dx in np.linspace(-0.45, 0.45, 9)]
    n_pm = int(pm.sum())

    def score_at(t, size, cy, cx, resized=None, pm=pm, H=H, W=W, n_pm=n_pm):
        k = size * max(H, W) / max(t[1].shape)
        h, w = max(int(round(t[1].shape[0] * k)), 1), max(int(round(t[1].shape[1] * k)), 1)
        m = resized if resized is not None else resize_nn(t[1], h, w)
        y0, x0 = int(round(cy * H - h / 2)), int(round(cx * W - w / 2))
        ys, ye, xs, xe = max(y0, 0), min(y0 + h, H), max(x0, 0), min(x0 + w, W)
        if ys >= ye or xs >= xe:
            return 0.0
        sub = m[ys - y0:ye - y0, xs - x0:xe - x0]
        inter = int((pm[ys:ye, xs:xe] & sub).sum())
        return inter / max(n_pm + int(sub.sum()) - inter, 1)

    def view(yaw, elev, dist):  # one view of the coarse round: its best placement, and its colours under its own light
        if away(yaw):
            return None
        t = tight(render_view(yaw, elev, 160, out_dir, dist))
        if t is None:
            return None
        top = None
        for size in sizes:
            k = size * max(H, W) / max(t[1].shape)
            m = resize_nn(t[1], max(int(round(t[1].shape[0] * k)), 1), max(int(round(t[1].shape[1] * k)), 1))
            for dy, dx in offs:
                iou = score_at(t, size, cy0 + dy, cx0 + dx, m)
                if top is None or iou > top[0]:
                    top = (iou, size, cy0 + dy, cx0 + dx)
        vc, vm = place(t[0], t[1], H, W, *top[1:])
        ov = pm & vm
        lit, bright, sheen = relit(pc, vc, ov)
        own = top[0] - 2 * (float(np.abs(pc[ov] - lit[ov]).mean()) if ov.any() else 1.0) - 0.2 * abs(math.log(bright)) - sheen
        return {"iou": top[0], "yaw": yaw, "elev": elev, "dist": dist, "size": top[1], "cy": top[2], "cx": top[3], "cut_by_photo_edge": cut,
                "px": (vc, ov), "light": (bright, sheen), "own": own}

    # the photo's cut-out at the size the verdict is measured at, and a view's outline against it
    N = 256
    Hh, Wh = (N, max(int(round(N * W / H)), 8)) if H >= W else (max(int(round(N * H / W)), 8), N)
    pmh = resize_nn(mask, Hh, Wh)
    kw = {"pm": pmh, "H": Hh, "W": Wh, "n_pm": int(pmh.sum())}

    hy, hx = np.nonzero(pmh)
    hy0, hy1, hx0, hx1 = hy.min(), hy.max() + 1, hx.min(), hx.max() + 1

    def outline(yaw, elev, dist, near, px=False):  # (fit, size, cy, cx): the outline from one camera; px: and its colours, placed
        t = tight(render_view(yaw, elev, 320, out_dir, dist))
        if t is None:
            return None
        # placed near `near`, and box on box with the photo's cut-out (by height, by width, between) unless the photo's edge
        # cuts the piece: a camera's perspective changes the view's box, and a search round one placement missed the best
        th, tw = t[1].shape
        starts = [near] + ([] if cut else [(k * max(th, tw) / max(Hh, Wh), (hy0 + hy1) / 2 / Hh, (hx0 + hx1) / 2 / Wh)
                                           for k in ((hy1 - hy0) / th, (hx1 - hx0) / tw, ((hy1 - hy0) / th + (hx1 - hx0) / tw) / 2)])
        top = (0.0, *near)
        for s0, cy, cx in starts:
            for size in [s0 * f for f in (0.96, 0.98, 1.0, 1.02, 1.04)]:
                k = size * max(Hh, Wh) / max(th, tw)
                m = resize_nn(t[1], max(int(round(th * k)), 1), max(int(round(tw * k)), 1))
                for dy in np.linspace(-0.03, 0.03, 5):
                    for dx in np.linspace(-0.03, 0.03, 5):
                        iou = score_at(t, size, cy + dy, cx + dx, m, **kw)
                        if iou > top[0]:
                            top = (iou, size, cy + dy, cx + dx)
        return (*top, *place(t[0], t[1], Hh, Wh, *top[1:])) if px else top

    # a photo is taken by a camera: each view straight on (None) and with a near camera's perspective (1.5 diagonals away).
    # Straight on alone, the true model of a chair fitted its own photo at 77 %, and turned 15 degrees at 80 %.
    cands = [c for c in (view(yaw, elev, dist) for dist in (None, 1.5) for elev in (0, 15, 30) for yaw in range(0, 360, 15)) if c]
    # the light is the photo's, one for all views: fitted on the view whose outline fits best (among equals, the one that
    # needs the plainest light). Fitted for each view on its own, a plain side or back, brightened, passed for the front.
    top_iou = max(c["iou"] for c in cands)
    light = max((c for c in cands if c["iou"] >= top_iou - 0.02), key=lambda c: c["own"])["light"]
    for c in cands:
        vc, ov = c.pop("px")
        # colour counts double: a view that hides an added piece behind the model has a fine outline and the wrong colours
        c["score"] = c["iou"] - 2 * (float(np.abs(pc[ov] - relit(pc, vc, ov, light)[0][ov]).mean()) if ov.any() else 1.0)
        del c["light"], c["own"]
    # the coarse round's outline is rough (a pixel there is over a point of it, and a camera's view lost to the straight-on
    # one on colour alone): the best few are measured again at the verdict's size before one is chosen
    # (outline and colour, under the light of the one whose outline fits best)
    pch, few = resize_nn(rgb, Hh, Wh), []
    for c in sorted(cands, key=lambda c: -c["score"])[:6]:
        o = outline(c["yaw"], c["elev"], c["dist"], (c["size"], c["cy"], c["cx"]), px=True)
        if o:
            c["iou"], c["size"], c["cy"], c["cx"] = o[:4]
            few.append((c, o[4], pmh & o[5]))
    if few:  # the light again, by the same rule: among outlines that fit as well, the one that needs the plainest light
        top_iou = max(f[0]["iou"] for f in few)
        own = lambda f: (lambda lit, b_, s_: (-2 * (float(np.abs(pch[f[2]] - lit[f[2]]).mean()) if f[2].any() else 1.0) - 0.2 * abs(math.log(b_)) - s_, (b_, s_)))(*relit(pch, f[1], f[2]))
        light = max((own(f) for f in few if f[0]["iou"] >= top_iou - 0.02), key=lambda x: x[0])[1]
    for c, vc, ov in few:
        c["score"] = c["iou"] - 2 * (float(np.abs(pch[ov] - relit(pch, vc, ov, light)[0][ov]).mean()) if ov.any() else 1.0)
    best = dict(max((f[0] for f in few) if few else cands, key=lambda c: c["score"]))
    # the best view from each quarter turn as well (a piece hidden from one side shows from another), unless far worse
    best["others"] = [] if top_views <= 1 else [c for c in (max((c for c in cands if c["yaw"] // 90 == q), key=lambda c: c["score"], default=None) for q in range(4))
                                                if c and c["score"] > best["score"] - 0.25 and (c["yaw"], c["elev"]) != (best["yaw"], best["elev"])]
    # between the coarse round's steps, by the outline alone: 5 degrees round, 5 up or down, then the camera's distance.
    # The true chair: 97 % from the camera's place. No larger steps and never by colour: a shortened cabinet fits a tall
    # one's photo from higher up and further round, and colour pulled a chair that fits at 92 % to a view at 85 %.
    def take(yaw, elev, dist):
        if away(yaw) or not -10 <= elev <= 60:
            return
        c = outline(yaw, elev, dist, (best["size"], best["cy"], best["cx"]))
        if c and c[0] > best["iou"] + 0.005:  # a clear gain only: the view the coarse round found stays unless another is better
            best.update(yaw=yaw, elev=elev, dist=dist, iou=c[0], size=c[1], cy=c[2], cx=c[3])

    y0, e0 = best["yaw"], best["elev"]
    for dy in (-5, 5):
        take((y0 + dy) % 360, e0, best["dist"])
    for de in (-5, 5):
        take(best["yaw"], e0 + de, best["dist"])
    for dist in (4.0, 2.5, 1.9, 1.7, 1.3):
        take(best["yaw"], best["elev"], dist)
    t = tight(render_view(best["yaw"], best["elev"], 512, out_dir, best["dist"]))
    best["iou"] = score_at(t, best["size"], best["cy"], best["cx"], **kw)
    for step in (4.0, 2.0, 1.0):
        for size in [best["size"] * f for f in (1 - step / 100, 1 - step / 200, 1.0, 1 + step / 200, 1 + step / 100)]:
            for dy in np.linspace(-step, step, 5) / Hh:
                for dx in np.linspace(-step, step, 5) / Wh:
                    iou = score_at(t, size, best["cy"] + dy, best["cx"] + dx, **kw)
                    if iou > best["iou"]:
                        best.update(iou=iou, size=size, cy=best["cy"] + dy, cx=best["cx"] + dx)
    return best


def frame_pair(rgb, mask, fit, out_dir, N=256, only=None, res=512):
    """The photo and the model's view at the fitted placement, both in the photo's frame at N on the longer side.
    only: render just that part (the others hidden), cut and placed exactly as the whole model is."""
    import numpy as np
    H, W = (N, max(int(round(N * mask.shape[1] / mask.shape[0])), 8)) if mask.shape[0] >= mask.shape[1] else (max(int(round(N * mask.shape[0] / mask.shape[1])), 8), N)
    P, PM = resize_nn(rgb, H, W), resize_nn(mask, H, W)
    full = tight(render_view(fit["yaw"], fit["elev"], res, out_dir, fit.get("dist")))
    src = full
    if only is not None:
        hidden = [o for o in meshes() if o is not only]
        for o in hidden:
            o.hide_render = True
        v = render_view(fit["yaw"], fit["elev"], res, out_dir, fit.get("dist"))
        for o in hidden:
            o.hide_render = False
        y0, y1, x0, x1 = full[2]
        src = (v[y0:y1, x0:x1, :3], v[y0:y1, x0:x1, 3] > 0.5)
    V, VM = place(src[0], src[1], H, W, fit["size"], fit["cy"], fit["cx"])
    return P, PM, V, VM


WHERE = [["upper left", "top", "upper right"], ["left", "middle", "right"], ["lower left", "bottom", "lower right"]]


def solidity():
    """Is the model a closed solid or a torn shell? Open edges (an edge with one face) as a share of all edges, after
    welding seams, and the number of separate pieces. A photo-shaped relief has a fine outline and fails here."""
    edges = opened = pieces = 0
    for o in meshes():
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        edges += len(bm.edges); opened += sum(1 for e in bm.edges if len(e.link_faces) == 1)
        seen = set()
        for v in bm.verts:
            if v.index in seen:
                continue
            pieces += 1
            stack = [v]
            while stack:
                x = stack.pop()
                if x.index in seen:
                    continue
                seen.add(x.index)
                stack += [e.other_vert(x) for e in x.link_edges if e.other_vert(x).index not in seen]
        bm.free()
    return {"open_edges_percent": round(100.0 * opened / max(edges, 1), 1), "pieces": pieces}


def op_match_many(a, out_dir):
    """One model against several photos of the same piece (`photos`: paths, or {photo, mask, crop} each): every photo
    measured on its own, the verdict the worst of them. A check only: the model is still made from one photo."""
    order = ["matches", "close", "does not match", "not measured"]
    rs = []
    for i, ph in enumerate(a["photos"]):
        one = {"front": a.get("front"), "side": a.get("side"), **(ph if isinstance(ph, dict) else {"photo": ph})}
        rs.append(dict(op_match({**one, "png_name": f"match_{i + 1}.png"}, out_dir), photo=one.get("photo")))
    worst = max(rs, key=lambda r: order.index(r["verdict"]))
    sides = {(r["view"]["yaw"] // 45) for r in rs if r.get("view")}
    return {"verdict": worst["verdict"], "matches": all(r["matches"] for r in rs), "photos": rs, "sides_seen": len(sides),
            "limits": "each photo is measured on its own against the one model; photos that fit the same side add no new evidence"}


def op_match(a, out_dir):
    """How far the model is from its photo: outline (the best-fitting view and placement) and colour, with every difference
    in words. A verdict, never a change. Needs the piece cut out: a mask image, the photo's own transparency, or a plain background."""
    import numpy as np
    rgb, mask, how = photo_cutout(a)
    if rgb is None:
        return {"verdict": "not measured", "matches": False, "differences": [], "why": how}
    fit = align(rgb, mask, out_dir, front=seen_side(a))
    P, PM, V, VM = frame_pair(rgb, mask, fit, out_dir)
    H, W = PM.shape
    both = PM & VM
    iou = float(both.sum() / max((PM | VM).sum(), 1))
    V, bright, sheen = relit(P, V, both)
    blur = lambda x: sum(np.roll(np.roll(x, i, 0), j, 1) for i in (-3, 0, 3) for j in (-3, 0, 3)) / 9.0
    cd = np.abs(blur(P) - blur(V)).mean(axis=2)
    colour = float(cd[both].mean()) if both.any() else 1.0
    diffs = []
    ys, xs = np.nonzero(PM | VM)  # the 3 x 3 grid is laid over the piece (photo and model together), not the empty frame
    gy, gx = np.linspace(ys.min(), ys.max() + 1, 4).astype(int), np.linspace(xs.min(), xs.max() + 1, 4).astype(int)
    for r in range(3):
        for c in range(3):
            sl = (slice(gy[r], gy[r + 1]), slice(gx[c], gx[c + 1]))
            pm, vm, bo = PM[sl], VM[sl], both[sl]
            cell = max(pm.size, 1)
            if (pm & ~vm).sum() > 0.12 * cell:
                diffs.append(f"{WHERE[r][c]}: the photo shows more there than the model has ({round(100 * (pm & ~vm).sum() / cell)} % of that area missing)")
            if (vm & ~pm).sum() > 0.12 * cell:
                diffs.append(f"{WHERE[r][c]}: the model has more there than the photo shows ({round(100 * (vm & ~pm).sum() / cell)} % extra)")
            if bo.sum() > 0.1 * cell:
                dp, dv = P[sl][bo].mean(axis=0), V[sl][bo].mean(axis=0)
                if np.abs(dp - dv).mean() > 0.15:
                    lum = float(dv.mean() - dp.mean())
                    tone = "darker" if lum < -0.08 else "lighter" if lum > 0.08 else "a different colour"
                    diffs.append(f"{WHERE[r][c]}: the model is {tone} than the photo (#%02x%02x%02x against #%02x%02x%02x)" %
                                 (*[int(round(float(x) * 255)) for x in dv], *[int(round(float(x) * 255)) for x in dp]))
    sol = solidity()
    if sol["open_edges_percent"] > float(a.get("open_edges", 3.0)):
        diffs.append(f"the model is an open or torn shell, not a solid piece ({sol['open_edges_percent']} % of its edges are open, in {sol['pieces']} separate pieces): "
                     "it may fit the photo from this side and be hollow or flat from another")
    # with the camera found, true models fit their own photos at 92 to 98 % and another chair at 81 %: 85 was too easy
    ok_iou, ok_col = float(a.get("outline", 0.90)), float(a.get("colour", 0.10))
    verdict = "matches" if iou >= ok_iou and colour <= ok_col and not diffs else "close" if iou >= ok_iou - 0.07 and colour <= ok_col + 0.08 and len(diffs) <= 2 else "does not match"
    white = np.ones((H, W, 3), np.float32)
    dm = white.copy(); dm[both] = (0.75, 0.9, 0.75); dm[PM & ~VM] = (0.9, 0.2, 0.2); dm[VM & ~PM] = (0.2, 0.35, 0.9)
    pp, vv = white.copy(), white.copy(); pp[PM] = P[PM]; vv[VM] = V[VM]
    sheet = np.concatenate([pp, vv, dm], axis=1)
    path = os.path.join(out_dir, a.get("png_name", "match.png"))
    write_image(path, np.dstack([sheet, np.ones(sheet.shape[:2], np.float32)]))
    return {"verdict": verdict, "matches": verdict == "matches", "outline_percent": round(iou * 100), "colour_off_percent": round(colour * 100),
            "view": {"yaw": fit["yaw"], "elevation": fit["elev"], "camera_distance": fit["dist"]}, "light": {"brightness": round(bright, 2), "sheen": round(sheen, 3)},
            "cut_by_photo_edge": fit["cut_by_photo_edge"], "cut_out_from": how,
            "solid": sol, "differences": diffs, "png": path,
            "limits": "outline and colour from the best-fitting camera view (the model's flat colours under one brightness and one sheen fitted to the photo), plus whether the model is a closed solid; not its depth or shape from other sides, not fine detail, not the photo's lens or shadows; unless the side the photo shows is given, a plain back under a brighter light can pass for the front"
                      + ("; the photo's edge cuts the piece, so only what the photo shows is compared" if fit["cut_by_photo_edge"] else "")}


def op_fit_photo(a, out_dir):
    """The model brought toward its photo, by what the photo itself shows: parts the photo does not show are removed
    (another piece the generator added), and the colours are corrected to the photo's. Never adds or reshapes anything."""
    import numpy as np
    rgb, mask, how = photo_cutout(a)
    if rgb is None:
        return {"changed": False, "why": how, "removed": [], "gain": None}
    def tint(fit):
        P, PM, V, VM = frame_pair(rgb, mask, fit, out_dir)
        both = PM & VM
        if both.sum() <= 100:
            return None
        # only what the photo's light does not explain: a lit photo of the true model must leave its texture alone
        g = np.clip(P[both].mean(axis=0) / np.maximum(relit(P, V, both)[0][both].mean(axis=0), 1e-3), 0.5, 1.6)
        if np.abs(g - 1).max() <= 0.03:
            return None
        done, undo = set(), []
        to_lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        to_srgb = lambda c: c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
        for m in bpy.data.materials:
            imgs = [n.image for n in (m.node_tree.nodes if m.node_tree else []) if n.type == "TEX_IMAGE" and n.image]
            for img in imgs:
                if img.name in done:
                    continue
                done.add(img.name)
                w, h = img.size
                buf = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(buf)
                undo.append(lambda img=img, keep=buf.copy(): (img.pixels.foreach_set(keep), img.save()))
                buf = buf.reshape(-1, 4); buf[:, :3] = np.clip(buf[:, :3] * g, 0, 1)
                img.pixels.foreach_set(buf.ravel())
                img.filepath_raw, img.file_format = os.path.join(out_dir, f"texture_fit_{len(done)}.png"), "PNG"
                img.save()
            if not imgs:
                c = m.diffuse_color
                undo.append(lambda m=m, keep=tuple(c): setattr(m, "diffuse_color", keep))
                m.diffuse_color = (*[to_lin(min(to_srgb(c[i]) * float(g[i]), 1.0)) for i in range(3)], c[3])
        # kept only if the model is then nearer its photo. One gain for the whole piece cannot mend a contrast that differs
        # (glossy leather beside matt wood: the photo lifts the leather alone), and took a chair from 14 % off to 16 %.
        off = lambda V_, b_: float(np.abs(P[b_] - relit(P, V_, b_)[0][b_]).mean())
        V2, VM2 = frame_pair(rgb, mask, fit, out_dir)[2:]
        if (PM & VM2).sum() > 100 and off(V2, PM & VM2) > off(V, both) - 0.002:
            for u in undo:
                u()
            return None
        return g

    # colours first (a rough correction), so the view is then chosen on true colours; then the parts; then colours again
    fit = align(rgb, mask, out_dir, front=seen_side(a))
    gain = np.ones(3)
    if a.get("tint", True):
        g = tint(fit)
        if g is not None:
            gain = gain * g
            fit = align(rgb, mask, out_dir, front=seen_side(a))
    removed, kept_note = [], None
    if a.get("prune", True) and len(meshes()) > 1:
        total = faces()
        inside = float(a.get("inside", 0.3))
        # an added piece can hide behind the model from some views, where the outline then looks fine: each of the best
        # few views is judged with its stray parts taken away, and the view that then fits best says which parts go
        fit = align(rgb, mask, out_dir, top_views=5, front=seen_side(a))
        # the photo's own colours (coarse bins holding at least 1 % of the cut-out), to judge a part the frame does not show
        px = rgb[mask]
        bins, counts = np.unique((px * 7.999).astype(int), axis=0, return_counts=True)
        palette = (bins[counts >= 0.01 * len(px)] + 0.5) / 8.0

        def colour_absent(o):  # the part alone, flat colours: is its colour anywhere in the photo's cut-out?
            hidden = [x for x in meshes() if x is not o]
            for x in hidden:
                x.hide_render = True
            v = render_view(fit["yaw"], fit["elev"], 96, out_dir, fit.get("dist"))
            for x in hidden:
                x.hide_render = False
            m = v[..., 3] > 0.5
            if m.sum() < 6 or len(palette) == 0:
                return False
            return float(np.abs(palette - v[..., :3][m].mean(axis=0)).mean(axis=1).min()) > float(a.get("colour_gap", 0.2))

        choice = None
        for cand in [fit] + fit.pop("others"):
            PM, keep_m, drop = None, None, []
            for o in meshes():
                _, PM, _, VM = frame_pair(rgb, mask, cand, out_dir, N=96, only=o, res=160)
                seen = int(VM.sum())
                if seen < 12 and not cand["cut_by_photo_edge"]:
                    drop.append((o, 0))  # wholly outside a photo that shows the whole piece: not part of it
                elif seen < 12 and colour_absent(o):
                    drop.append((o, 0))  # outside what a cut photo shows, and in a colour the photo has nowhere
                elif seen >= 12 and (PM & VM).sum() / seen < inside:
                    drop.append((o, round(100 * (PM & VM).sum() / seen)))
                else:
                    keep_m = VM if keep_m is None else keep_m | VM
            if keep_m is None:
                continue
            iou = (PM & keep_m).sum() / max((PM | keep_m).sum(), 1)
            if choice is None or iou > choice[0]:
                choice = (float(iou), drop)
        drop = choice[1] if choice else []
        if sum(len(o.data.polygons) for o, _ in drop) > 0.5 * total:
            kept_note = "more than half the model lies outside the photo's cut-out: nothing removed (check the cut-out)"
        else:
            for o, pct in drop:
                removed.append({"part": o.name, "faces": len(o.data.polygons), "inside_photo_percent": pct})
                bpy.data.objects.remove(o)
            if drop:
                fit = align(rgb, mask, out_dir, front=seen_side(a))
                if a.get("tint", True):
                    g = tint(fit)
                    gain = gain * g if g is not None else gain
    gain = [round(float(x), 3) for x in gain] if np.abs(gain - 1).max() > 0.03 else None
    return {"changed": bool(removed or gain), "removed": removed, "kept_note": kept_note, "gain": gain, "parts": len(meshes()),
            "view": {"yaw": fit["yaw"], "elevation": fit["elev"], "camera_distance": fit.get("dist")}, "cut_out_from": how}


def op_repair(a):
    """Close what a generator leaves open. Loose scraps that are open shells and hold under `scrap_percent` of the faces
    are dropped (a closed small piece is a real part and stays); holes with up to `hole_edges` edges round them are
    filled; faces are turned outward. A wide opening (an open shelf back) is left: it is the piece's shape. Filled faces
    take the colour at the texture's corner, so a large fill can show."""
    hole, scrap = int(a.get("hole_edges", 64)), float(a.get("scrap_percent", 0.5))
    before, filled, dropped = solidity(), 0, 0
    total = max(faces(), 1)
    for o in meshes():
        bm = bmesh.new(); bm.from_mesh(o.data)
        seen = set()
        for v in list(bm.verts):
            if not v.is_valid or v.index in seen:
                continue
            comp, stack = [], [v]
            seen.add(v.index)
            while stack:
                x = stack.pop(); comp.append(x)
                for e in x.link_edges:
                    y = e.other_vert(x)
                    if y.index not in seen:
                        seen.add(y.index); stack.append(y)
            fs = {f for x in comp for f in x.link_faces}
            if len(fs) < scrap / 100.0 * total and any(len(e.link_faces) == 1 for x in comp for e in x.link_edges):
                dropped += 1
                bmesh.ops.delete(bm, geom=comp, context="VERTS")
        n0 = len(bm.faces)
        rim = [e for e in bm.edges if len(e.link_faces) == 1]
        if rim:
            bmesh.ops.holes_fill(bm, edges=rim, sides=hole)
            new = bm.faces[n0:] if len(bm.faces) > n0 else []
            bm.faces.ensure_lookup_table()
            filled += len(bm.faces) - n0
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        if bm.faces:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(o.data); o.data.update(); bm.free()
    for o in [o for o in meshes() if not o.data.polygons]:
        bpy.data.objects.remove(o)
    return {"scraps_removed": dropped, "holes_filled": filled, "before": before, "after": solidity()}


def op_join(a):
    ms = meshes()
    if len(ms) > 1:
        select_only(ms); bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active if len(ms) > 1 else ms[0]
    o.name = a.get("name", "Piece")
    return {"parts": 1, "faces": faces()}


def preview_eevee(a, out_dir, cam, engine, mid, span):
    sc = bpy.context.scene
    sc.render.engine = engine
    world = sc.world or bpy.data.worlds.new("Preview")
    sc.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.92, 0.92, 0.92, 1), 0.45  # soft fill: at 1.0 every pale finish burnt out to white
    sun = bpy.data.objects.new("PreviewSun", bpy.data.lights.new("PreviewSun", "SUN"))
    sc.collection.objects.link(sun)
    sun.data.energy = 2.2
    if a.get("light") == "warm":  # an evening interior: a dim warm fill and one warm key, to set beside a moody reference
        bg.inputs[0].default_value, bg.inputs[1].default_value = (0.30, 0.23, 0.17, 1), 0.5
        sun.data.energy, sun.data.color = 1.1, (1.0, 0.80, 0.58)
    sun.rotation_euler = (math.radians(50), 0, math.radians(35))
    px = int(a.get("px", 768))
    sc.render.resolution_x = sc.render.resolution_y = px
    sc.view_settings.view_transform = "Standard"
    p = os.path.join(out_dir, f"preview_{sc.frame_current:04d}.png")
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam); bpy.data.objects.remove(sun)
    return {"png": p, "frame": sc.frame_current, "engine": engine}


OPS = {"normalize": op_normalize, "segment": op_segment, "retopo": op_retopo, "style": op_style, "animate": op_animate, "cut": op_cut, "rig": op_rig, "join": op_join, "paint": op_paint, "repair": op_repair}


def run(inp, out_dir, ops):
    os.makedirs(out_dir, exist_ok=True)
    report = {"input": inp, "started": time.strftime("%Y-%m-%d %H:%M:%S"), "blender": bpy.app.version_string, "steps": []}
    if inp:
        clear_scene()
        report["loaded"] = load(inp)
    for a in ops:
        t = time.time()
        name = a.get("op")
        try:
            if name == "export":
                out = op_export(a, out_dir)
            elif name == "preview":
                out = op_preview(a, out_dir)
            elif name == "match":
                out = op_match_many(a, out_dir) if a.get("photos") else op_match(a, out_dir)
            elif name == "fit_photo":
                out = op_fit_photo(a, out_dir)
            elif name in OPS:
                out = OPS[name](a)
            else:
                raise ValueError(f"unknown op {name!r} (normalize segment cut paint join retopo style animate rig export preview match fit_photo)")
            report["steps"].append({"op": name, "ok": True, "seconds": round(time.time() - t, 2), **out})
        except Exception as e:
            report["steps"].append({"op": name, "ok": False, "error": f"{type(e).__name__}: {e}"})
            report["ok"] = False
            return report
    report["ok"] = True
    return report


# ---- self-test: a synthetic cabinet (body, two doors, a drawer) through every op; nothing from the owner's files ----
def build_cabinet():
    clear_scene()
    def box(name, x0, y0, z0, x1, y1, z1, rgb):
        bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2000, (y0 + y1) / 2000, (z0 + z1) / 2000))
        o = bpy.context.active_object
        o.scale = ((x1 - x0) / 1000, (y1 - y0) / 1000, (z1 - z0) / 1000)
        apply_transforms([o])
        o.name = name
        mat = bpy.data.materials.new(name + " finish"); mat.diffuse_color = (*rgb, 1)
        o.data.materials.append(mat)
        return o
    box("Body", -400, -200, 0, 400, 200, 900, (0.55, 0.4, 0.28))
    box("Door L", -398, -220, 20, -2, -200, 680, (0.8, 0.75, 0.68))
    box("Door R", 2, -220, 20, 398, -200, 680, (0.8, 0.75, 0.68))
    box("Drawer", -398, -220, 700, 398, -200, 880, (0.6, 0.62, 0.66))


def selftest(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    checks = []
    def check(name, ok, info=""):
        checks.append({"check": name, "ok": bool(ok), "info": str(info)[:300]})
    build_cabinet()
    r = run(None, out_dir, [{"op": "animate", "preset": "open", "seconds": 2}, {"op": "export", "formats": ["glb", "fbx", "obj", "stl", "usdz"], "name": "cabinet"},
                            {"op": "preview", "frame": "mid", "px": 384}])
    st = {s["op"]: s for s in r["steps"]}
    check("open: both doors hinge and the drawer slides, keyed over the clip", r["ok"] and sorted(st["animate"]["moving"]) == ["Door L", "Door R", "Drawer"], st.get("animate"))
    sc = bpy.context.scene
    d = bpy.data.objects["Drawer"]
    sc.frame_set(sc.frame_end // 2); y_open = d.matrix_world.translation.y
    sc.frame_set(1); y_shut = d.matrix_world.translation.y
    check("open: the drawer slides out 0.7 of the cabinet's depth (420 mm with the doors: 294 mm) and is home at the start", abs((y_shut - y_open) * 1000 - 294) < 1, (y_shut - y_open) * 1000)
    dl = bpy.data.objects["Door L"]
    sc.frame_set(sc.frame_end // 2); rz = dl.matrix_world.to_euler().z
    check("open: the left door swings 100 degrees about its outer edge", abs(abs(math.degrees(rz)) - 100) < 0.5, math.degrees(rz))
    sc.frame_set(1)
    files = st["export"]["files"]
    check("export: glb fbx obj stl usdz all written", r["ok"] and len(files) == 5 and all(f["bytes"] > 64 for f in files.values()), {k: v["bytes"] for k, v in files.items()})
    check("preview: a frame rendered to PNG", os.path.isfile(st["preview"]["png"]), st["preview"]["png"])

    # round trip: the animated GLB read back keeps its parts and its animation
    clear_scene(); bpy.ops.import_scene.gltf(filepath=files["glb"]["path"])
    acts = [o for o in meshes() if o.animation_data and (o.animation_data.action or o.animation_data.nla_tracks)]
    sc = bpy.context.scene; sc.frame_set(1); y0 = bpy.data.objects["Drawer"].matrix_world.translation.y
    ys = []  # the imported scene keeps its own frame range: sample the clip's 2 s (48 frames) for the drawer's furthest point
    for f in range(1, 49):
        sc.frame_set(f); ys.append(bpy.data.objects["Drawer"].matrix_world.translation.y)
    y1 = min(ys)
    check("glb round trip: 4 parts back, the 3 moving ones animated, the drawer out at mid-clip", len(meshes()) == 4 and len(acts) == 3 and (y0 - y1) > 0.2,
          f"{len(meshes())} meshes, {len(acts)} animated, drawer {round((y0 - y1) * 1000)} mm")

    # a fused model: segment it into parts, then explode and build; sizes normalised; retopology both ways; styles
    build_cabinet()
    for o in meshes():
        o.location.x += 0  # keep as built
    select_only(meshes()); bpy.ops.object.join(); bpy.context.active_object.name = "Fused"
    r = run(None, out_dir, [{"op": "segment", "by": "loose", "min_faces": 4}, {"op": "normalize", "size_mm": [1600, 800, 1800]},
                            {"op": "animate", "preset": "explode", "seconds": 2}])
    st = {s["op"]: s for s in r["steps"]}
    check("segment: the fused cabinet comes apart into its 4 pieces", r["ok"] and st["segment"]["parts"] == 4, st.get("segment"))
    check("normalize: scaled to 1600 x 800 x 1800 mm on the floor", r["ok"] and all(abs(a - b) < 1 for a, b in zip(st["normalize"]["size_mm"], [1600, 800, 1800])), st.get("normalize"))
    check("explode: every part moves", r["ok"] and len(st["animate"]["moving"]) == 4, st.get("animate"))

    build_cabinet()
    r = run(None, out_dir, [{"op": "segment"}, {"op": "animate", "preset": "open"}])
    st = {s["op"]: s for s in r["steps"]}
    check("segment (defaults): 6-face boxes are parts, not crumbs; their names kept, so open still finds the doors and drawer",
          r["ok"] and sorted(st["segment"]["names"]) == ["Body", "Door L", "Door R", "Drawer"] and len(st["animate"]["moving"]) == 3, st)

    build_cabinet()  # a handle on a door: two shells in one named part
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.05, -0.235, 0.35)); hd = bpy.context.active_object
    hd.scale = (0.02, 0.03, 0.15); apply_transforms([hd])
    select_only([bpy.data.objects["Door L"], hd]); bpy.context.view_layer.objects.active = bpy.data.objects["Door L"]; bpy.ops.object.join()
    r = run(None, out_dir, [{"op": "segment"}, {"op": "animate", "preset": "open"}])
    st = {s["op"]: s for s in r["steps"]}
    check("segment: a model that arrives as named parts is not split again (a door keeps its handle and its name, and opens)",
          r["ok"] and sorted(st["segment"]["names"]) == ["Body", "Door L", "Door R", "Drawer"] and len(st["animate"]["moving"]) == 3, st.get("segment") or r["steps"])

    def solid(name, x0, y0, z0, x1, y1, z1):
        bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)); o = bpy.context.active_object
        o.scale = (x1 - x0, y1 - y0, z1 - z0); apply_transforms([o]); o.name = name
    for label, boxes in (("pedestal table (foot, column, a top the foot's size)", [(-.3, -.3, 0, .3, .3, .02), (-.04, -.04, .02, .04, .04, .7), (-.3, -.3, .7, .3, .3, .73)]),
                         ("floor lamp (a wide thin base, a pole, a shade)", [(-.15, -.15, 0, .15, .15, .015), (-.01, -.01, .015, .01, .01, 1.4), (-.1, -.1, 1.4, .1, .1, 1.6)]),
                         ("low table on a plinth wider than its top", [(-.5, -.5, 0, .5, .5, .02), (-.3, -.3, .02, .3, .3, .35), (-.45, -.45, .35, .45, .45, .38)])):
        clear_scene()
        for i, bx in enumerate(boxes):
            solid(f"m{i}", *bx)
        select_only(meshes()); bpy.ops.object.join(); bpy.context.active_object.name = "Mesh"
        r = run(None, out_dir, [{"op": "segment", "min_faces": 1}])
        check(f"segment keeps real furniture: {label} loses nothing", r["ok"] and r["steps"][0]["ground_plates_removed"] == 0 and r["steps"][0]["parts"] == 3, r["steps"][0])

    build_cabinet()  # a generator's ground plate under the piece, as two thin shells (top and underside)
    for z0, z1 in ((-12, -6), (-6, 0)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, (z0 + z1) / 2000)); p = bpy.context.active_object
        p.scale = (1.6, 1.6, (z1 - z0) / 1000); apply_transforms([p])
    select_only(meshes()); bpy.ops.object.join()
    r = run(None, out_dir, [{"op": "segment", "by": "loose", "min_faces": 4}, {"op": "normalize"}])
    st = {s["op"]: s for s in r["steps"]}
    check("segment: the ground plate (two thin shells) is removed and the cabinet's 4 parts kept, 800 x 420 x 900 mm",
          r["ok"] and st["segment"]["ground_plates_removed"] == 2 and st["segment"]["parts"] == 4 and
          all(abs(a - b) < 1 for a, b in zip(st["normalize"]["size_mm"], [800, 420, 900])), (st.get("segment"), st.get("normalize")))

    clear_scene(); bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=0.4)
    r = run(None, out_dir, [{"op": "retopo", "mode": "lowpoly", "faces": 800}])
    check("retopo lowpoly: 8064 faces down to about 800", r["ok"] and 500 <= r["steps"][0]["faces"] <= 1000, r["steps"][0])
    clear_scene(); bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=0.4)
    r = run(None, out_dir, [{"op": "retopo", "mode": "quad", "faces": 1500}])
    check("retopo quad: mostly quads", r["ok"] and r["steps"][0]["quad_share"] > 0.9, r["steps"][0])
    clear_scene(); bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=0.4)
    r = run(None, out_dir, [{"op": "style", "kind": "brick", "size_mm": 80}, {"op": "preview", "px": 384}])
    lo, hi = bounds()
    check("style brick: 80 mm blocks (about 10 across a 0.8 m sphere) with studs on top", r["ok"] and r["steps"][0]["studs"] > 30 and 0.7 < (hi.x - lo.x) < 0.95,
          (r["steps"][0] if r["steps"] else r, round((hi.x - lo.x) * 1000)))
    clear_scene(); bpy.ops.mesh.primitive_cube_add()
    r = run(None, out_dir, [{"op": "animate", "preset": "explode"}])
    check("explode on one fused mesh is refused with the reason", not r["ok"] and "segment the model first" in r["steps"][0]["error"], r["steps"][0])
    # a fused cabinet (one watertight mesh, doors proud of the body): split at its creases, or a door cut out by a box
    def fused():
        build_cabinet()
        body = bpy.data.objects["Body"]
        for nm in ("Door L", "Door R", "Drawer"):
            m = body.modifiers.new("u", "BOOLEAN"); m.operation, m.object, m.solver = "UNION", bpy.data.objects[nm], "EXACT"
            select_only([body]); bpy.ops.object.modifier_apply(modifier=m.name)
            bpy.data.objects.remove(bpy.data.objects[nm])
        body.name = "Mesh"
    fused()
    r = run(None, out_dir, [{"op": "segment", "by": "crease", "min_faces": 1}])
    check("segment by crease: the one-piece cabinet gives its body, two doors and drawer front", r["ok"] and r["steps"][0]["parts"] == 4, r["steps"][0])
    fused()
    r = run(None, out_dir, [{"op": "segment", "by": "crease", "min_faces": 1}, {"op": "animate", "preset": "open", "seconds": 2}, {"op": "preview", "frame": "mid", "px": 384}])
    st = {s["op"]: s for s in r["steps"]}
    check("segment by crease names the fronts by shape (Door L, Door R, Drawer), so the one-piece cabinet opens with nothing told",
          r["ok"] and sorted(st["segment"]["fronts_named"]) == ["Door L", "Door R", "Drawer"] and sorted(st["animate"]["moving"]) == ["Door L", "Door R", "Drawer"], st.get("segment") or r["steps"])
    if r["ok"]:
        os.replace(st["preview"]["png"], os.path.join(out_dir, "crease_open.png"))
    fused()
    r = run(None, out_dir, [{"op": "cut", "name": "Door L", "box_mm": [-399, -221, 19, -1, -200.5, 681]},
                            {"op": "animate", "preset": "open", "seconds": 2}, {"op": "export", "formats": ["glb", "3mf"], "name": "fused"}, {"op": "preview", "frame": "mid", "px": 384}])
    st = {s["op"]: s for s in r["steps"]}
    d = bpy.data.objects.get("Door L")
    bpy.context.scene.frame_set(1)
    dl, dh = bounds([d]) if d else (Vector(), Vector())
    check("cut: a door cut out of the one-piece cabinet by its box (396 x 20 x 660 mm), then opened", r["ok"] and st["animate"]["moving"] == ["Door L"] and
          all(abs(x - y) < 1.5 for x, y in zip([(dh[i] - dl[i]) * 1000 for i in range(3)], [396, 20, 660])), (st.get("cut") or r["steps"], [(dh[i] - dl[i]) * 1000 for i in range(3)]))
    if r["ok"]:
        back = read_3mf(st["export"]["files"]["3mf"]["path"])
        check("3mf: read back - millimetres, 2 named parts, the cabinet's 800 x 420 x 900 mm", back["unit"] == "millimeter" and back["items"] == 2 and "Door L" in back["names"]
              and all(abs(x - y) < 1 for x, y in zip(back["size_mm"], [800, 420, 900])) and back["triangles"] > 20, back)
    else:
        check("3mf: read back", False, r["steps"][-1])
    r = run(None, out_dir, [{"op": "cut", "name": "x", "box_mm": [5000, 5000, 5000, 6000, 6000, 6000]}])
    check("cut outside the model is refused with the reason", not r["ok"] and "nothing of the model" in r["steps"][0]["error"], r["steps"][0])

    build_cabinet()  # repaint: the lower half of the body's left side in brass, and the drawer by name in dark green
    r = run(None, out_dir, [{"op": "paint", "box_mm": [-401, -201, -1, -399, 201, 450], "colour": [0.8, 0.6, 0.2], "metallic": 1.0, "roughness": 0.3, "finish": "Brass"},
                            {"op": "paint", "part": "Drawer", "colour": [0.1, 0.3, 0.2], "finish": "Green lacquer"}, {"op": "export", "formats": ["glb"], "name": "painted"}])
    if r["ok"]:
        body = bpy.data.objects["Body"]
        slots = [m.name for m in body.data.materials]
        brass = [pl for pl in body.data.polygons if body.data.materials[pl.material_index].name == "Brass"]
        area = sum(pl.area for pl in brass)
        clear_scene(); bpy.ops.import_scene.gltf(filepath=r["steps"][2]["files"]["glb"]["path"])
        back = sorted({m.name.split(".")[0] for o in meshes() for m in o.data.materials if m})
        check("paint: a box of the body's side repainted in brass (0.4 x 0.45 m, cut on a clean line), the drawer by name; both finishes survive the GLB",
              "Brass" in slots and abs(area - 0.4 * 0.45) < 2e-3 and "Brass" in back and "Green lacquer" in back, (slots, round(area, 4), back))
    else:
        check("paint", False, r["steps"][-1])
    r = run(None, out_dir, [{"op": "paint", "part": "Nothing here", "colour": [1, 0, 0]}])
    check("paint on a part that does not exist is refused with the reason", not r["ok"] and "no part matches" in r["steps"][0]["error"], r["steps"][0])

    # a blocky figure in a T pose, one watertight mesh: rigged from its proportions, waving
    clear_scene()
    def blk(x0, y0, z0, x1, y1, z1):
        bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)); o = bpy.context.active_object
        o.scale = (x1 - x0, y1 - y0, z1 - z0); apply_transforms([o]); return o
    parts = [blk(-.18, -.1, .85, .18, .1, 1.45), blk(-.11, -.11, 1.45, .11, .11, 1.75), blk(-.8, -.06, 1.3, -.18, .06, 1.42), blk(.18, -.06, 1.3, .8, .06, 1.42),
             blk(-.17, -.08, 0, -.03, .08, .85), blk(.03, -.08, 0, .17, .08, .85)]
    select_only(parts); bpy.ops.object.join(); fig = bpy.context.active_object; fig.name = "Figure"
    m = fig.modifiers.new("v", "REMESH"); m.mode, m.voxel_size = "VOXEL", 0.03; bpy.ops.object.modifier_apply(modifier=m.name)
    rest_lo, rest_hi = deformed_bounds()
    r = run(None, out_dir, [{"op": "rig", "animate": "wave", "seconds": 2}, {"op": "export", "formats": ["glb", "fbx"], "name": "figure"}, {"op": "preview", "frame": 13, "px": 384}])
    st = {s["op"]: s for s in r["steps"]}
    if r["ok"]:
        bpy.context.scene.frame_set(13); lo2, hi2 = deformed_bounds(); bpy.context.scene.frame_set(1); lo1, hi1 = deformed_bounds()
        check("rig: 12 bones bound to the figure; at rest nothing moves, waving the right hand rises above the head", st["rig"]["bones"] == 12 and
              abs(hi1.z - rest_hi.z) < 0.01 and hi2.z > rest_hi.z + 0.15 and lo2.x > rest_lo.x + 0.1, (st["rig"], round(hi2.z - rest_hi.z, 3)))
        clear_scene(); bpy.ops.import_scene.gltf(filepath=st["export"]["files"]["glb"]["path"])
        arm = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
        skinned = [o for o in meshes() if any(md.type == "ARMATURE" for md in o.modifiers)]
        check("rig glb round trip: the skeleton, the skinned mesh and the clip come back", len(arm) == 1 and len(skinned) == 1 and bool(bpy.data.actions), f"{len(arm)} armatures, {len(skinned)} skinned, {len(bpy.data.actions)} actions")
    else:
        check("rig", False, r["steps"][-1])
    for clip, frame in (("walk", 13), ("idle", 13)):
        clear_scene()
        parts = [blk(-.18, -.1, .85, .18, .1, 1.45), blk(-.11, -.11, 1.45, .11, .11, 1.75), blk(-.8, -.06, 1.3, -.18, .06, 1.42), blk(.18, -.06, 1.3, .8, .06, 1.42),
                 blk(-.17, -.08, 0, -.03, .08, .85), blk(.03, -.08, 0, .17, .08, .85)]
        select_only(parts); bpy.ops.object.join(); fig = bpy.context.active_object
        m = fig.modifiers.new("v", "REMESH"); m.mode, m.voxel_size = "VOXEL", 0.03; bpy.ops.object.modifier_apply(modifier=m.name)
        r0lo, r0hi = deformed_bounds()
        r = run(None, out_dir, [{"op": "rig", "animate": clip, "seconds": 2}, {"op": "preview", "frame": frame, "px": 384}])
        if r["ok"]:
            os.replace(r["steps"][1]["png"], os.path.join(out_dir, f"rig_{clip}.png"))
            bpy.context.scene.frame_set(frame); l2, h2 = deformed_bounds()
            grow = (h2.y - l2.y) - (r0hi.y - r0lo.y)
            want = grow > 0.25 if clip == "walk" else 0.0005 < abs(h2.x - r0hi.x) + abs(l2.x - r0lo.x) + abs(grow) < 0.2
            check(f"rig {clip}: " + ("the legs stride front and back (the figure's depth grows)" if clip == "walk" else "a small sway, nothing flung about"), want, round(grow, 3))
        else:
            check(f"rig {clip}", False, r["steps"][-1])
    clear_scene(); bpy.ops.mesh.primitive_cube_add(); bpy.context.active_object.scale = (2, 2, 0.2); apply_transforms(meshes())
    r = run(None, out_dir, [{"op": "rig"}])
    check("rig on something that is not an upright figure is refused with the reason", not r["ok"] and "upright" in r["steps"][0]["error"], r["steps"][0])
    # a skin shattered at its texture seams (every face its own scrap) is welded back; a cabinet of touching boxes is not
    clear_scene(); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3); ball = bpy.context.active_object
    bm = bmesh.new(); bm.from_mesh(ball.data); bmesh.ops.split_edges(bm, edges=bm.edges); n0 = islands(bm); bm.to_mesh(ball.data); bm.free()
    gone = weld_seams(ball)
    bm = bmesh.new(); bm.from_mesh(ball.data); n1, open1 = islands(bm), sum(1 for e in bm.edges if len(e.link_faces) != 2); bm.free()
    build_cabinet(); kept = [weld_seams(o) for o in meshes()]
    check("load: a skin split at its texture seams is welded into one closed piece; a cabinet of separate parts is left alone",
          n0 == 320 and n1 == 1 and open1 == 0 and gone > 0 and not any(kept), (n0, n1, open1, gone, kept))
    # split by colour: a ball textured light above and dark below, one skin, becomes a light part and a dark part
    import numpy as np
    clear_scene(); bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16); ball = bpy.context.active_object
    tex = np.zeros((64, 64, 4), np.float32); tex[..., 3] = 1; tex[:32, :, :3] = (0.9, 0.86, 0.78); tex[32:, :, :3] = (0.25, 0.14, 0.08)
    tpath = os.path.join(out_dir, "two_tone.png"); write_image(tpath, tex)
    mat = bpy.data.materials.new("Skin"); mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage"); node.image = bpy.data.images.load(tpath)
    mat.node_tree.links.new(node.outputs["Color"], next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"])
    ball.data.materials.append(mat)
    r = run(None, out_dir, [{"op": "segment", "by": "colour"}]); st = r["steps"][0]
    zs = {o.name: (bounds([o])[0].z, bounds([o])[1].z) for o in meshes()} if r["ok"] else {}
    check("segment by colour: a two-tone textured ball becomes a light part above and a dark part below, about half each",
          r["ok"] and sorted(st["names"]) == ["Dark part", "Light part"] and zs["Light part"][0] > -0.15 and zs["Dark part"][1] < 0.15
          and all(0.35 < n / 480 < 0.65 for _, n in st["finishes"]), (st.get("names"), st.get("finishes"), zs) if r["ok"] else st)
    build_cabinet(); r = run(None, out_dir, [{"op": "segment", "by": "colour"}])
    check("segment by colour: a model with no texture is left as it was", r["ok"] and r["steps"][0]["finishes"] == [] and r["steps"][0]["parts"] == 4, r["steps"][0])
    # repair: a ball with a small hole and a torn scrap beside it becomes one closed piece; a wide opening is left
    clear_scene(); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3); ball = bpy.context.active_object
    bm = bmesh.new(); bm.from_mesh(ball.data); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[0], bm.faces[1]], context="FACES"); bm.to_mesh(ball.data); bm.free()
    bpy.ops.mesh.primitive_plane_add(size=0.05, location=(1.3, 0, 0)); select_only([ball, bpy.context.active_object])
    bpy.context.view_layer.objects.active = ball; bpy.ops.object.join()
    r = run(None, out_dir, [{"op": "repair"}]); st = r["steps"][0]
    check("repair: a small hole is filled and an open scrap dropped - one closed piece",
          r["ok"] and st["scraps_removed"] == 1 and st["holes_filled"] >= 1 and st["before"]["open_edges_percent"] > 0
          and st["after"] == {"open_edges_percent": 0.0, "pieces": 1}, st)
    clear_scene(); bpy.ops.mesh.primitive_cube_add(); box = bpy.context.active_object
    bm = bmesh.new(); bm.from_mesh(box.data); bm.faces.ensure_lookup_table(); bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=20, use_grid_fill=True)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().y < -0.99], context="FACES"); bm.to_mesh(box.data); bm.free()
    r = run(None, out_dir, [{"op": "repair"}]); st = r["steps"][0]
    check("repair: a wide opening (a box with no front) is the piece's shape and is left open",
          r["ok"] and st["holes_filled"] == 0 and st["after"]["open_edges_percent"] > 0 and st["after"]["pieces"] == 1, st)
    # match: a "photo" of the cabinet (its own render from 30 degrees) against the cabinet, then against changed ones
    import numpy as np
    build_cabinet()
    shot = render_view(30, 15, 400, out_dir)
    ref = os.path.join(out_dir, "ref_photo.png"); write_image(ref, shot)
    r = run(None, out_dir, [{"op": "match", "photo": ref}])
    m = r["steps"][0]
    check("match: the cabinet against its own picture - matches, 30 degree view found, no differences", r["ok"] and m["verdict"] == "matches" and m["outline_percent"] >= 97
          and m["view"] == {"yaw": 30, "elevation": 15, "camera_distance": None} and m["differences"] == [] and os.path.isfile(m["png"]), {k: v for k, v in m.items() if k != "limits"})
    ref2 = os.path.join(out_dir, "ref_photo_side.png"); write_image(ref2, render_view(120, 15, 400, out_dir))
    r = run(None, out_dir, [{"op": "match", "photos": [ref, {"photo": ref2}]}])
    m = r["steps"][0]
    check("match with two photos: both match, each finds its own side (30 and 120 degrees), two sides seen",
          r["ok"] and m["matches"] and [p["view"]["yaw"] for p in m["photos"]] == [30, 120] and m["sides_seen"] == 2
          and all(os.path.isfile(p["png"]) for p in m["photos"]) and m["photos"][0]["png"] != m["photos"][1]["png"],
          [(p["verdict"], p["view"], p["outline_percent"]) for p in m.get("photos", [])] if r["ok"] else m)
    refb = os.path.join(out_dir, "ref_photo_back.png"); write_image(refb, render_view(195, 15, 400, out_dir))
    r = run(None, out_dir, [{"op": "match", "photo": refb}, {"op": "match", "photo": refb, "front": True}])
    check("match, front only: a view from behind is found (195 degrees), and never tried when the photo is said to show the front",
          r["ok"] and r["steps"][0]["view"]["yaw"] == 195 and not 90 <= r["steps"][1]["view"]["yaw"] <= 270, [s_.get("view") for s_ in r["steps"]])
    r = run(None, out_dir, [{"op": "fit_photo", "photo": ref, "front": True}])  # two parts: the best view of each quarter turn is looked for
    check("fit_photo, front only: runs on a model of several parts (the quarter turns behind it have no view to offer)",
          r["ok"] and r["steps"][0]["view"] == {"yaw": 30, "elevation": 15, "camera_distance": None} and r["steps"][0]["removed"] == [], r["steps"][0] if r["ok"] else r)
    build_cabinet()
    bpy.data.objects.remove(bpy.data.objects["Drawer"]); bpy.data.objects["Body"].scale = (1, 1, 0.6); apply_transforms([bpy.data.objects["Body"]])
    r = run(None, out_dir, [{"op": "match", "photos": [ref, ref2]}])
    m = r["steps"][0]
    check("match with two photos on a changed model: the verdict is the worst photo's, not a match",
          r["ok"] and not m["matches"] and m["verdict"] == "does not match" and len(m["photos"]) == 2,
          [(p["verdict"], p["outline_percent"]) for p in m.get("photos", [])] if r["ok"] else m)
    r = run(None, out_dir, [{"op": "match", "photo": ref}])
    m = r["steps"][0]
    check("match: a cabinet without its drawer and with a short body - never 'matches'; the outline differences are named", r["ok"] and not m["matches"]
          and m["outline_percent"] < 92 and len(m["differences"]) >= 2, {k: v for k, v in m.items() if k != "limits"})
    build_cabinet()
    for nm in ("Door L", "Door R"):
        bpy.data.objects[nm].active_material.diffuse_color = (0.6, 0.05, 0.05, 1)
    # front: under a brighter light the plain back is as near to the photo as the red front, and only the caller knows which
    # side it is. The view found may still be one that hides the doors (colour counts double), so the outline is not asked for.
    r = run(None, out_dir, [{"op": "match", "photo": ref, "front": True}])
    m = r["steps"][0]
    check("match: the same shape with red doors - not a match, and a colour difference is named", r["ok"] and not m["matches"]
          and any("colour" in d or "darker" in d for d in m["differences"]), {k: v for k, v in m.items() if k != "limits"})
    build_cabinet()  # a photo taken by a near camera, not straight on: the camera is found, and the cabinet matches its own photo
    refp = os.path.join(out_dir, "ref_photo_camera.png"); write_image(refp, render_view(30, 20, 400, out_dir, 1.7))
    r = run(None, out_dir, [{"op": "match", "photo": refp, "png_name": "match_camera.png"}])
    m = r["steps"][0]
    check("match: a photo from a near camera (perspective, 20 degrees up) - the camera is found and the cabinet matches", r["ok"] and m["matches"]
          and m["outline_percent"] >= 95 and m["view"]["camera_distance"] and abs(m["view"]["yaw"] - 30) <= 5 and abs(m["view"]["elevation"] - 20) <= 5, {k: v for k, v in m.items() if k != "limits"})
    build_cabinet()  # colours only paler, as a brighter light would make them: that is the photo's light, and the texture is left alone
    for o in meshes():
        if o.active_material:
            c = o.active_material.diffuse_color; o.active_material.diffuse_color = (c[0] * 0.7, c[1] * 0.7, c[2] * 0.7, 1)
    r = run(None, out_dir, [{"op": "match", "photo": ref}, {"op": "fit_photo", "photo": ref}])
    check("match and fit_photo: a model a little darker than its photo is the photo's light - it matches, the light is reported, no colour is changed",
          r["ok"] and r["steps"][0]["matches"] and 1.25 < r["steps"][0]["light"]["brightness"] < 1.6 and r["steps"][1]["gain"] is None,
          [{k: v for k, v in s_.items() if k in ("verdict", "colour_off_percent", "light", "gain", "view")} for s_ in r["steps"]])
    build_cabinet()  # far darker than any light explains (a quarter): a difference, named, and corrected by fit_photo
    for o in meshes():
        if o.active_material:
            c = o.active_material.diffuse_color; o.active_material.diffuse_color = (c[0] * 0.25, c[1] * 0.25, c[2] * 0.25, 1)
    r = run(None, out_dir, [{"op": "match", "photo": ref}, {"op": "fit_photo", "photo": ref}])
    check("match and fit_photo: a model far darker than its photo is not the light - never 'matches', 'darker' is named, the colours are lifted",
          r["ok"] and not r["steps"][0]["matches"] and any("darker" in d for d in r["steps"][0]["differences"]) and r["steps"][1]["gain"] and min(r["steps"][1]["gain"]) > 1.2,
          [{k: v for k, v in s_.items() if k in ("verdict", "colour_off_percent", "light", "gain", "differences")} for s_ in r["steps"]])
    build_cabinet()  # a photo of its back, said to be the back: found there; said to be the left side: the back is never tried
    r = run(None, out_dir, [{"op": "match", "photo": refb, "side": "back"}, {"op": "match", "photo": refb, "side": "left"}])
    check("match, side given: the back photo is found at the back, and no view from behind is tried when it is said to show the left",
          r["ok"] and r["steps"][0]["view"]["yaw"] == 195 and 180 < r["steps"][1]["view"]["yaw"] < 360, [s_.get("view") for s_ in r["steps"]])
    build_cabinet()  # a stool the generator added beside the cabinet, and colours gone warm: fit_photo removes one, corrects the other
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.9, 0, 0.2)); st_ = bpy.context.active_object; st_.scale = (0.3, 0.3, 0.4); apply_transforms([st_]); st_.name = "Stool"
    for o in meshes():
        if o.active_material:
            c = o.active_material.diffuse_color; o.active_material.diffuse_color = (min(c[0] * 1.8, 1), c[1], c[2] * 0.45, 1)
    r = run(None, out_dir, [{"op": "match", "photo": ref, "png_name": "match_before.png"}, {"op": "fit_photo", "photo": ref}, {"op": "match", "photo": ref}])
    if r["ok"]:
        m0, ft, m1 = r["steps"]
        check("fit_photo: the stool the photo does not show is removed, the warm colour cast corrected; the check goes from failing to matching",
              not m0["matches"] and [x["part"] for x in ft["removed"]] == ["Stool"] and ft["gain"] and m1["verdict"] == "matches" and m1["outline_percent"] >= 95,
              ({k: m0[k] for k in ("verdict", "outline_percent", "colour_off_percent")}, ft["removed"], ft["gain"], {k: m1[k] for k in ("verdict", "outline_percent", "colour_off_percent", "differences")}))
    else:
        check("fit_photo", False, r["steps"][-1])
    build_cabinet()  # a photo whose edge cuts the piece: fitted on what the photo shows
    half = shot[:, :230].copy(); refc = os.path.join(out_dir, "ref_cut.png"); write_image(refc, half)
    r = run(None, out_dir, [{"op": "match", "photo": refc, "png_name": "match_cut.png"}])
    m = r["steps"][0]
    check("match: a photo that cuts the cabinet off at its edge is fitted on what it shows (outline 90 % or more), and says so", r["ok"] and m["cut_by_photo_edge"]
          and m["outline_percent"] >= 90 and 0 <= m["view"]["yaw"] <= 60, {k: v for k, v in m.items() if k != "limits"})
    build_cabinet()  # the same cabinet as an open shell (its back faces torn out): the outline still fits, the check says it is not solid
    for o in meshes():
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.y > 0.5], context="FACES"); bm.to_mesh(o.data); bm.free()
    r = run(None, out_dir, [{"op": "match", "photo": ref, "png_name": "match_shell.png"}])
    m = r["steps"][0]
    check("match: a cabinet with its back torn out fits the outline but is named an open shell, never 'matches'", r["ok"] and not m["matches"] and m["outline_percent"] >= 95
          and m["solid"]["open_edges_percent"] > 10 and any("shell" in d for d in m["differences"]), {k: v for k, v in m.items() if k != "limits"})
    noisy = np.random.default_rng(1).random((120, 120, 4)).astype(np.float32); noisy[..., 3] = 1
    busy = os.path.join(out_dir, "busy.png"); write_image(busy, noisy)
    r = run(None, out_dir, [{"op": "match", "photo": busy}])
    check("match: a photo with a busy background and no cut-out is not measured, and says why", r["ok"] and r["steps"][0]["verdict"] == "not measured" and "plain" in r["steps"][0]["why"], r["steps"][0])
    ok = all(c["ok"] for c in checks)
    return {"ok": ok, "passed": sum(c["ok"] for c in checks), "total": len(checks), "checks": checks}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if argv[:1] == ["--selftest"]:
        out = argv[1] if len(argv) > 1 else os.path.join(os.environ.get("TEMP", "."), "studio3d_selftest")
        res = selftest(out)
        with open(os.path.join(out, "selftest.json"), "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)
        for c in res["checks"]:
            print(("PASS " if c["ok"] else "FAIL ") + c["check"] + ("" if c["ok"] else f"  [{c['info']}]"))
        print(f"studio3d selftest: {res['passed']}/{res['total']}")
        sys.exit(0 if res["ok"] else 1)
    if len(argv) < 2 or "--ops" not in argv:
        print(__doc__); sys.exit(2)
    inp, out_dir = argv[0], argv[1]
    with open(argv[argv.index("--ops") + 1], encoding="utf-8") as fh:
        ops = json.load(fh)
    rep_path = argv[argv.index("--report") + 1] if "--report" in argv else os.path.join(out_dir, "report.json")
    try:
        rep = run(inp, out_dir, ops)
    except Exception as e:  # a bad input file: still a report, so the caller hears why
        rep = {"input": inp, "ok": False, "error": f"{type(e).__name__}: {e}", "steps": []}
    if not rep["ok"] and "error" not in rep:
        rep["error"] = next((s["error"] for s in rep["steps"] if not s.get("ok")), "failed")
    with open(rep_path + ".part", "w", encoding="utf-8") as fh:  # callers poll for the report: it appears whole or not at all
        json.dump(rep, fh, indent=1)
    os.replace(rep_path + ".part", rep_path)
    print(json.dumps({"ok": rep["ok"], "report": rep_path}))
    sys.exit(0 if rep["ok"] else 1)


if __name__ == "__main__":
    main()
