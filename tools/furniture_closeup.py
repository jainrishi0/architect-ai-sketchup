"""Studio close-up of one Furniture Studio piece, for judging detail (mastery loop L3).

    engine\\.venv\\Scripts\\python tools/furniture_closeup.py sofa_straight [out_dir] [--param key=value ...]

Generates the piece with the engine, writes an OBJ (one group per part, coloured by its finish), and renders it in
Blender Cycles from a 3/4 view and a low close-up with soft studio light and the render-time bevel. Output:
<out_dir>/<template>.closeup_{a,b}.png (default out_dir: tmp/closeups).
"""

import glob
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
from architect_engine.furniture import catalog as C  # noqa: E402
from architect_engine.furniture.catalog import _matrix  # noqa: E402

BLENDER = r"""
import bpy, json, math, sys
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
obj, info, out = a[0], json.load(open(a[1])), a[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=obj, forward_axis="Y", up_axis="Z", global_scale=0.001, use_split_groups=True)
sc = bpy.context.scene
for o in sc.objects:
    if o.type != "MESH":
        continue
    col = info["colours"].get(o.name.split(".")[0], [180, 170, 160])
    m = bpy.data.materials.new(o.name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = [c / 255 for c in col] + [1]
    b.inputs["Roughness"].default_value = 0.7
    bev = m.node_tree.nodes.new("ShaderNodeBevel")
    bev.inputs["Radius"].default_value = 0.003
    m.node_tree.links.new(bev.outputs["Normal"], b.inputs["Normal"])
    o.data.materials.clear(); o.data.materials.append(m)
    for p in o.data.polygons:
        p.use_smooth = True
ms = [o for o in sc.objects if o.type == "MESH"]
pts = [o.matrix_world @ Vector(c) for o in ms for c in o.bound_box]
lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
c, size = (lo + hi) / 2, max(hi - lo)
bpy.ops.mesh.primitive_plane_add(size=size * 8, location=(c.x, c.y, lo.z))
fl = bpy.data.materials.new("floor"); fl.use_nodes = True
fl.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.55, 0.52, 0.48, 1)
sc.objects[-1].data.materials.append(fl)
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.9, 0.92, 1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
for loc, e in (((2.5, -3, 3.5), 900), ((-3.5, -1.5, 2), 300)):
    L = bpy.data.objects.new("L", bpy.data.lights.new("L", "AREA")); L.data.energy, L.data.size = e * size * size, 2.5 * size
    L.location = c + Vector(loc) * size; L.rotation_euler = (c - L.location).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(L)
sc.render.engine = "CYCLES"; sc.cycles.samples = 96; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1200, 800
for tag, off, lens in (("a", Vector((0.9, -1.25, 0.55)), 50), ("b", Vector((0.35, -0.75, 0.12)), 70)):
    cam = bpy.data.objects.new("cam" + tag, bpy.data.cameras.new("cam" + tag)); sc.collection.objects.link(cam)
    cam.data.lens = lens; cam.location = c + off * size * 1.3
    look = c if tag == "a" else Vector((hi.x - size * 0.15, lo.y, lo.z + (hi.z - lo.z) * 0.45))
    cam.rotation_euler = (look - cam.location).to_track_quat("-Z", "Y").to_euler(); sc.camera = cam
    sc.render.filepath = out.replace("@", tag); bpy.ops.render.render(write_still=True)
"""


def write_obj(tree, path):
    lines, colours, nv = [], {}, 0

    def walk(n, parent, mat):
        nonlocal nv
        r, t = _matrix(n)
        if parent:
            pr, pt = parent
            r = [[sum(pr[i][k] * r[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
            t = [sum(pr[i][k] * t[k] for k in range(3)) + pt[i] for i in range(3)]
        mat = n.get("material") or mat
        for k, m in enumerate(n["meshes"]):
            g = f"p{len(colours)}"
            colours[g] = (mat or {}).get("color", [180, 170, 160])[:3] if isinstance(mat, dict) else [180, 170, 160]
            lines.append(f"g {g}")
            for v in m["v"]:
                w = [sum(r[i][j] * v[j] for j in range(3)) + t[i] for i in range(3)]
                lines.append("v %.3f %.3f %.3f" % tuple(w))
            for f in m["f"]:
                lines.append("f " + " ".join(str(nv + i + 1) for i in f))
            nv += len(m["v"])
        for ch in n["children"]:
            walk(ch, (r, t), mat)
    walk(tree, None, None)
    Path(path).write_text("\n".join(lines), encoding="utf-8")
    return colours


def main():
    template = sys.argv[1]
    rest = sys.argv[2:]
    out = Path(rest[0]) if rest and not rest[0].startswith("--") else ROOT / "tmp" / "closeups"
    params = {a.split("=")[0]: float(a.split("=")[1]) if a.split("=")[1].replace(".", "").isdigit() else a.split("=")[1]
              for a in rest if "=" in a}
    out.mkdir(parents=True, exist_ok=True)
    res = C.generate(template, params, lod=2)
    obj = out / f"{template}.obj"
    colours = write_obj(res["tree"], obj)
    info = out / f"{template}.json"
    info.write_text(json.dumps({"colours": colours}), encoding="utf-8")
    script = out / "_closeup_blender.py"
    script.write_text(BLENDER, encoding="utf-8")
    exe = sorted(glob.glob(r"C:\Program Files\Blender Foundation\Blender *\blender.exe"))[-1]
    p = subprocess.run([exe, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(script), "--",
                        str(obj), str(info), str(out / f"{template}.closeup_@.png")], capture_output=True, text=True)
    if p.returncode:
        print(p.stdout[-2000:], p.stderr[-2000:])
        raise SystemExit(f"Blender failed ({p.returncode})")
    print(f"{res['name']}: {res['size_mm']} mm, {res['faces']} faces -> {out / (template + '.closeup_a.png')}")


if __name__ == "__main__":
    main()
