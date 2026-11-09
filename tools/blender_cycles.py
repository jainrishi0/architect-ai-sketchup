"""Runs INSIDE Blender (started by tools/render_cycles.py): the ARCHITECT AI hand-off rendered with Cycles.

    blender -b --factory-startup --python tools/blender_cycles.py -- <base> <samples> <width> <height> [camera ...]

Reads <base>.render.json (written by extension/architect_ai/render_export.rb): the OBJ SketchUp exported, the PBR record
of every material (roughness, metallic, normal / roughness maps, glass alpha, LED emitters) and the cameras.
Writes <base>.cycles_<camera>.png and <base>.cycles_report.json (per image: mean and spread of brightness, so a black
or blown-out render fails the check). Geometry comes only from the SketchUp model: nothing is generated or guessed.
"""

import json
import math
import re
import sys

import bpy
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
base, samples, width, height = args[0], int(args[1]), int(args[2]), int(args[3])
only = set(args[4:])
spec = json.load(open(base + ".render.json", encoding="utf-8"))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
# SketchUp 2026 writes the OBJ in its own unit whatever the export option says; its header names it ("File units = inches")
with open(spec["obj"], encoding="utf-8", errors="replace") as f:
    head = "".join(f.readline() for _ in range(6)).lower()
unit = re.search(r"file units = (\w+)", head)
scale = {"inches": 0.0254, "feet": 0.3048, "millimeters": 0.001, "centimeters": 0.01, "meters": 1.0}.get(unit and unit.group(1))
if scale is None:
    raise SystemExit(f"unknown OBJ unit in header: {head!r}")
bpy.ops.wm.obj_import(filepath=spec["obj"], forward_axis="Y", up_axis="Z", global_scale=scale)  # SketchUp: Z up

norm = lambda s: re.sub(r"[^0-9a-z]+", "_", s.lower()).strip("_")
records = {norm(k): v for k, v in spec["materials"].items()}
matched, unmatched = 0, []
for mat in bpy.data.materials:
    rec = records.get(norm(re.sub(r"\.\d{3}$", "", mat.name)))
    if rec is None:
        unmatched.append(mat.name)
        continue
    matched += 1
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = float(rec.get("roughness", 0.5))
    bsdf.inputs["Metallic"].default_value = float(rec.get("metallic", 0))
    if not any(n.type == "TEX_IMAGE" for n in nt.nodes):  # untextured: the finish colour (MTL colours are not trusted)
        bsdf.inputs["Base Color"].default_value = [c / 255 for c in rec["color"][:3]] + [1]
    tex = rec.get("texture") or {}
    maps = tex.get("maps") if tex.get("available") else None
    uv = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    if maps and uv:  # the OBJ's UVs already carry the real tile size, so extra maps share the diffuse map's mapping
        src = uv.inputs["Vector"].links[0].from_socket if uv.inputs["Vector"].is_linked else None
        rough = nt.nodes.new("ShaderNodeTexImage")
        rough.image = bpy.data.images.load(maps["rough"], check_existing=True)
        rough.image.colorspace_settings.is_data = True
        nt.links.new(rough.outputs["Color"], bsdf.inputs["Roughness"])
        nor = nt.nodes.new("ShaderNodeTexImage")
        nor.image = bpy.data.images.load(maps["nor_gl"], check_existing=True)
        nor.image.colorspace_settings.is_data = True
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(nor.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        if src:
            nt.links.new(src, rough.inputs["Vector"])
            nt.links.new(src, nor.inputs["Vector"])
    alpha = rec.get("alpha")
    if alpha is not None and alpha < 0.6:  # glass: transmissive, not cut-out
        bsdf.inputs["Transmission Weight"].default_value = 1.0
        bsdf.inputs["Roughness"].default_value = 0.02
        bsdf.inputs["Alpha"].default_value = 1.0
    if rec.get("emitter"):  # LED strips / downlight diffusers: warm white light
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.86, 0.68, 1)
        bsdf.inputs["Emission Strength"].default_value = 25.0

# ground: a large matt plane under the lowest geometry, so the house does not float
low = min((o.matrix_world @ Vector(c)).z for o in scene.objects if o.type == "MESH" for c in o.bound_box)
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, low - 0.01))
ground = bpy.data.materials.new("Ground")
ground.use_nodes = True
gb = next(n for n in ground.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
gb.inputs["Base Color"].default_value = (0.32, 0.36, 0.26, 1)
gb.inputs["Roughness"].default_value = 0.9
bpy.context.active_object.data.materials.append(ground)

# daylight: sun + bright sky; interiors also get their LED emitters
world = bpy.data.worlds.new("Sky")
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.70, 0.80, 1.0, 1)
bg.inputs["Strength"].default_value = 1.2
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 4.0
sun.data.angle = math.radians(2)
sun.rotation_euler = (math.radians(50), 0, math.radians(35))
scene.collection.objects.link(sun)

try:
    scene.render.engine = "CYCLES"
except TypeError as e:
    raise SystemExit(f"Cycles not available: {e}")
scene.cycles.samples = samples
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = width, height
scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
scene.view_settings.exposure = 0.0

report = {"materials_matched": matched, "materials_unmatched": unmatched, "renders": []}
for c in spec["cameras"]:
    if only and c["name"] not in only:
        continue
    cam = bpy.data.objects.new(c["name"], bpy.data.cameras.new(c["name"]))
    scene.collection.objects.link(cam)
    eye, target = Vector(c["eye"]), Vector(c["target"])
    cam.location = eye
    cam.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle_y = math.radians(c["fov"])
    cam.data.clip_start = 0.05
    scene.camera = cam
    scene.view_settings.exposure = float(c.get("exposure", 0))
    out = f"{base}.cycles_{c['name']}.png"
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(out)
    px = np.array(img.pixels[:]).reshape(-1, 4)[:, :3]
    lum = px @ np.array([0.2126, 0.7152, 0.0722])
    report["renders"].append({"camera": c["name"], "file": out, "mean": round(float(lum.mean()), 3),
                              "spread": round(float(lum.std()), 3), "clipped": round(float((lum > 0.99).mean()), 3)})
    bpy.data.images.remove(img)

json.dump(report, open(base + ".cycles_report.json", "w", encoding="utf-8"), indent=1)
