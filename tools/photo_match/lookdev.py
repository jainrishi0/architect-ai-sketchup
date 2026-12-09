"""Headless look-dev for the office match (Blender only, no SketchUp).
Run:  blender -b --factory-startup -P lookdev.py -- cfg.json
cfg: {obj, lights (the link's light list, mm), eye_mm, fov, out, samples, exposure, view, ambient, world [r,g,b],
      frame [w,h], materials {substring: {"roughness":, "colour": [r,g,b] 0-1 sRGB, "emission":}}}
Same conventions as procedural/blender_link_server.py (OBJ in inches, vertical fov, lights in mm).
"""
import bpy, json, math, sys
from mathutils import Vector

cfg = json.load(open(sys.argv[sys.argv.index("--") + 1]))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=cfg["obj"], global_scale=0.0254, up_axis="Z", forward_axis="Y",
                      use_split_objects=True, use_split_groups=True)
lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
for m in bpy.data.materials:
    p = m.node_tree and next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None)
    if p is None or p.inputs["Base Color"].is_linked:
        continue
    r, g, b, al = p.inputs["Base Color"].default_value
    p.inputs["Base Color"].default_value = (lin(r), lin(g), lin(b), al)
    for key, over in (cfg.get("materials") or {}).items():
        if key.lower() in m.name.lower():
            if "roughness" in over:
                p.inputs["Roughness"].default_value = float(over["roughness"])
            if "colour" in over:
                p.inputs["Base Color"].default_value = tuple(lin(c) for c in over["colour"]) + (1.0,)
            if "emission" in over:
                p.inputs["Emission Strength"].default_value = float(over["emission"])

# per-object overrides: {"objects": {"<object name substring>": {"colour": [r,g,b] sRGB, "roughness": x, "emission": s, "emission_colour": [r,g,b]}}}
# applied to a private copy of the object's material, so shared materials are not changed for other objects
for key, over in (cfg.get("objects") or {}).items():
    for o in bpy.data.objects:
        if o.type != "MESH" or key.lower() not in o.name.lower() or not o.data.materials:
            continue
        if over.get("hide"):  # drop the object from the render (e.g. a flat sky plane that blocks the window view)
            o.hide_render = True
            continue
        m = o.data.materials[0].copy()
        o.data.materials[0] = m
        p = next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None)
        if p is None:
            continue
        if over.get("image"):  # swap the texture image in place (same node, same UV)
            for nd in m.node_tree.nodes:
                if nd.type == "TEX_IMAGE":
                    nd.image = bpy.data.images.load(over["image"], check_existing=True)
        if over.get("flat") and p.inputs["Base Color"].is_linked:
            for lk in list(m.node_tree.links):
                if lk.to_socket == p.inputs["Base Color"]:
                    m.node_tree.links.remove(lk)  # drop the texture so a plain colour shows (no speckle)
        if "colour" in over:
            p.inputs["Base Color"].default_value = tuple(lin(c) for c in over["colour"]) + (1.0,)
        if "roughness" in over:
            p.inputs["Roughness"].default_value = float(over["roughness"])
        if "emission" in over:
            p.inputs["Emission Strength"].default_value = float(over["emission"])
            p.inputs["Emission Color"].default_value = tuple(lin(c) for c in over.get("emission_colour", over.get("colour", [1, 1, 1]))) + (1.0,)
def kelvin_rgb(k):
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    return tuple(max(0.0, min(1.0, c / 255.0)) for c in (r, g, b))

sc = bpy.context.scene
sc.world = bpy.data.worlds.new("LookdevWorld")
sc.world.use_nodes = True
bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = tuple(cfg.get("world", [0.0, 0.0, 0.0])) + (1.0,)
bg.inputs[1].default_value = float(cfg.get("ambient", 0.05))
if cfg.get("env_image"):  # equirect view seen through the window (direction -X sits at u 0.5)
    env = sc.world.node_tree.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(cfg["env_image"], check_existing=True)
    sc.world.node_tree.links.new(env.outputs["Color"], bg.inputs[0])
for i, l in enumerate(cfg["lights"]):
    kind = l["kind"].upper()
    d = bpy.data.lights.new(f"Look {i + 1}", kind)
    d.energy = float(l["watts"])
    d.color = kelvin_rgb(float(l.get("kelvin", 3000)))
    if kind == "SPOT":
        d.spot_size = math.radians(float(l.get("beam_deg", 60)))
        d.spot_blend = 0.4
    if kind == "AREA":
        d.shape = "RECTANGLE"
        d.size, d.size_y = (v / 1000.0 for v in l.get("size_mm", [1000, 1000]))
    else:
        d.shadow_soft_size = float(l.get("radius_mm", 40)) / 1000.0
    o = bpy.data.objects.new(f"Look {i + 1}", d)
    o.visible_camera = False  # a light panel must not show as a white sheet through the window
    o.location = Vector(l["location_mm"]) / 1000.0
    o.rotation_euler = Vector(l.get("direction", [0, 0, -1])).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(o)

eye = Vector(cfg["eye_mm"]) / 1000.0
cam = bpy.data.objects.new("Look Camera", bpy.data.cameras.new("Look Camera"))
sc.collection.objects.link(cam)
cam.location = eye
cam.rotation_euler = (math.radians(90), 0, 0)  # looks along +Y with Z up (a level camera; to_track_quat has no up for a horizontal view)
cam.data.sensor_fit = "VERTICAL"
cam.data.angle = math.radians(float(cfg["fov"]))
sc.camera = cam

w, h = cfg["frame"]
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = int(cfg.get("samples", 24))
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = int(w), int(h)
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = cfg["out"]
sc.view_settings.exposure = float(cfg.get("exposure", 0.0))
sc.view_settings.view_transform = cfg.get("view", "Standard")
sc.view_settings.look = cfg.get("look", "None")
bpy.ops.render.render(write_still=True)
print("LOOKDEV_DONE", cfg["out"])
