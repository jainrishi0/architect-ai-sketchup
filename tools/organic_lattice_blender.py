"""Runs INSIDE Blender, windowless: Cycles proof of the organic lattice pendant at the fitted camera, lit by real emissive
warm (2700 K) surfaces and lights inside the outlets and along the hole walls. usage:
  blender -b --factory-startup --python tools/organic_lattice_blender.py -- PKG.json CLAY.png OUT.png [samples]
Same scene conventions as tools/blender_cycles.py (metres, z up); no photo is used, only the package of the model."""
import json
import math
import sys

import bpy
import mathutils

argv = sys.argv[sys.argv.index("--") + 1:]
PKG, CLAY, OUT = argv[0], argv[1], argv[2]
SAMPLES = int(argv[3]) if len(argv) > 3 else 96
d = json.load(open(PKG, encoding="utf-8"))
M = 0.001

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def mesh_obj(name, verts, faces, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x * M, y * M, z * M) for x, y, z in verts], [], [tuple(f) for f in faces])
    me.update()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return ob


def principled(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def set_in(node, name, value):
    if name in node.inputs:
        node.inputs[name].default_value = value


def clay_mat():
    m = bpy.data.materials.new("Terracotta clay")
    m.use_nodes = True
    bsdf = principled(m)
    nt = m.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(CLAY)
    tex.projection = "BOX"
    tex.projection_blend = 0.25
    co = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / 0.3,) * 3
    nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(tex.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    set_in(bsdf, "Roughness", 0.92)
    return m


def emit_mat(name, rgb, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = principled(m)
    set_in(bsdf, "Base Color", (*rgb, 1))
    set_in(bsdf, "Emission Color", (*rgb, 1))
    set_in(bsdf, "Emission Strength", strength)
    return m


def plain(name, rgb, rough=0.9, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = principled(m)
    set_in(b, "Base Color", (*rgb, 1))
    set_in(b, "Roughness", rough)
    set_in(b, "Metallic", metal)
    return m


WARM = (1.0, 0.66, 0.34)  # about 2700 K
body = mesh_obj("Chandelier", d["verts"], d["faces"])
body.data.materials.append(clay_mat())
for i, l in enumerate(d.get("liners", [])):
    o = mesh_obj("Glow liner %d" % i, l["verts"], l["faces"])
    o.data.materials.append(emit_mat("Glow liner", WARM, 9.0))
for i, c in enumerate(d["discs"]):
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=c["r"] * M, fill_type="NGON", location=(c["x"] * M, c["y"] * M, c["z"] * M))
    o = bpy.context.active_object
    o.name = "Diffuser %d" % i
    o.data.materials.append(emit_mat("Diffuser", (1.0, 0.8, 0.52), 18.0))
    # a warm point light just below each diffuser lights the hollow and the bell lip
    L = bpy.data.lights.new("Outlet light %d" % i, "POINT")
    L.color = WARM
    L.energy = 12.0
    L.shadow_soft_size = 0.03
    lo = bpy.data.objects.new(L.name, L)
    lo.location = (c["x"] * M, c["y"] * M, (c["z"] + 25) * M)
    scene.collection.objects.link(lo)
for i, h in enumerate(d.get("hole_lights", [])):
    L = bpy.data.lights.new("Hole light %d" % i, "POINT")
    L.color = WARM
    L.energy = 7.0
    L.shadow_soft_size = 0.05
    lo = bpy.data.objects.new(L.name, L)
    lo.location = (h[0] * M, h[1] * M, h[2] * M)
    scene.collection.objects.link(lo)
bronze = plain("Bronze", (0.25, 0.15, 0.08), 0.35, 1.0)
for r in d["rods"]:
    for z, h, rad in ((r["z0"] - 5, 14, 14), (r["z0"] + 9, r["z1"] - 14 - (r["z0"] + 9), 3), (r["z1"] - 14, 14, 45)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=rad * M, depth=h * M, location=(r["x"] * M, r["y"] * M, (z + h / 2) * M))
        bpy.context.active_object.data.materials.append(bronze)
# a soft warm fill from the camera side, like the room light that lifts the clay in the photo
KL = bpy.data.lights.new("Fill", "AREA")
KL.color = (1.0, 0.72, 0.45)
KL.energy = 28.0
KL.size = 2.5
ko = bpy.data.objects.new("Fill", KL)
ko.location = (d["eye"][0] * M, d["eye"][1] * M + 0.4, d["eye"][2] * M + 0.5)
ko.rotation_euler = (math.radians(95), 0, 0)
scene.collection.objects.link(ko)
# plaster wall behind (the photo's wall is a warm grey-brown), dark room otherwise
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 1.9, 0.6), rotation=(math.pi / 2, 0, 0))
wall = bpy.context.active_object
wall.scale = (9, 5, 1)
wall.data.materials.append(plain("Plaster", (0.24, 0.17, 0.12), 1.0))
world = bpy.data.worlds.new("W")
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.018, 0.014, 0.011, 1)
bg.inputs["Strength"].default_value = 1.0
scene.world = world

# camera = the fitted one
eye = mathutils.Vector([v * M for v in d["eye"]])
tgt = mathutils.Vector([v * M for v in d["target"]])
cam = bpy.data.cameras.new("Fitted")
cam.sensor_width = 36.0
cam.sensor_fit = "HORIZONTAL"
cam.lens = d["w"] / 2 / math.tan(math.radians(d["hfov"]) / 2) / d["w"] * 36.0
co = bpy.data.objects.new("Fitted", cam)
co.location = eye
co.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(co)
scene.camera = co

scene.render.engine = "CYCLES"
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = d["w"], d["h"], 100
scene.render.filepath = OUT
scene.render.image_settings.file_format = "PNG"
cy = scene.cycles
cy.samples = SAMPLES
cy.use_denoising = True
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            if any(dv.type == kind for dv in prefs.devices):
                for dv in prefs.devices:
                    dv.use = dv.type == kind
                cy.device = "GPU"
                break
        except Exception:
            continue
except Exception:
    pass
try:
    scene.view_settings.view_transform = "Standard"
except TypeError:
    pass
scene.view_settings.exposure = 0.95
bpy.ops.render.render(write_still=True)
print("rendered", OUT)
