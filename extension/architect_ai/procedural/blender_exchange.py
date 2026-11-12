"""Blender half of the procedural engine's exchange round trip (exchange.rb runs it in the background).

    blender -b --factory-startup -P blender_exchange.py -- <in.obj|in.fbx> <out.glb> <result.json> [metres per OBJ unit]

Imports the file SketchUp wrote, measures the scene (world bounding size in mm, meshes, materials, names), writes a
GLB with Blender's glTF exporter, then re-imports that GLB into an empty scene and measures again.
"""

import json
import sys

import bpy
from mathutils import Vector


def measure():
    pts = [o.matrix_world @ Vector(c) for o in bpy.context.scene.objects if o.type == "MESH" for c in o.bound_box]
    if not pts:
        return {"meshes": 0}
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    scale = bpy.context.scene.unit_settings.scale_length * 1000.0  # Blender units -> mm
    return {"meshes": sum(o.type == "MESH" for o in bpy.context.scene.objects),
            "materials": len({s.material.name for o in bpy.context.scene.objects if o.type == "MESH" for s in o.material_slots if s.material}),
            "size_mm": [round((hi[i] - lo[i]) * scale, 1) for i in range(3)],  # x, y, z: orientation counts
            "names": sorted({o.name.split(".")[0] for o in bpy.context.scene.objects})[:400]}


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def main(src, glb, out, scale="1.0"):
    res = {"ok": False, "blender": bpy.app.version_string}
    try:
        clear()
        if src.lower().endswith(".obj"):  # OBJ has no units: scale = metres per file unit
            # SketchUp writes OBJ Z-up; Blender's importer assumes Y-up unless told (the room came in on its back)
            bpy.ops.wm.obj_import(filepath=src, global_scale=float(scale), use_split_objects=True, use_split_groups=True,
                                  up_axis="Z", forward_axis="Y")
        else:
            bpy.ops.import_scene.fbx(filepath=src)
        res["source"] = measure()
        bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB")
        clear()
        bpy.ops.import_scene.gltf(filepath=glb)
        res["glb"] = measure()
        res["ok"] = True
    except Exception as e:  # reported to SketchUp, never raised there
        res["error"] = f"{type(e).__name__}: {e}"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    main(*a[:4])
