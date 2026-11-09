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

from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
base, samples, width, height = args[0], int(args[1]), int(args[2]), int(args[3])
only = {a for a in args[4:] if not a.startswith("--")}  # camera names; --night is a mode flag
# Q11 calibration (checked against the brightness report of the test house renders)
SKY_STRENGTH, SUN_ENERGY, DOWNLIGHT_W, BULB_W, EXPOSURE_BIAS, EXTERIOR_EXPOSURE = 0.06, 3.5, 9.0, 30.0, 0.3, -0.6
HDRI_STRENGTH, HDRI_ROT = 0.8, math.radians(70)  # the CC0 sky's sun turned to the east-south-east
LED_3000K = (1.0, 0.84, 0.66)
# L5 daytime rule (Poliigon, docs/mastery/REVIEWS.md): in daylight views the ceiling lights are off; cove LEDs only glow
# and lamps stay warm and low, so the light reads as daylight with a lived-in accent, not an office at noon
DAYTIME = "--night" not in sys.argv
LED_STRENGTH, DOWNLIGHT_SCALE, BULB_SCALE = (1.5, 0.3, 0.5) if DAYTIME else (6.0, 1.0, 1.0)  # day: downlights a soft
# 30 % fill (rooms lit from a window behind the camera went murky and noisy with them off), never the main light
METER_TARGET, METER_GAIN, METER_RANGE = 0.40, 1.3, (-2.0, 2.5)  # L1: median display grey per view, stops per log2 step
WHITE = (1.0, 0.93, 0.85)  # 3500 K: warm-neutral, reads white on the walls (the review asked for whiter rooms)
ASSETS = Path(__file__).resolve().parents[1] / "assets" / "render"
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
bpy.ops.wm.obj_import(filepath=spec["obj"], forward_axis="Y", up_axis="Z", global_scale=scale, use_split_groups=True)  # SketchUp: Z up; one object per part

ours = [o for o in scene.objects if "architect_ai" in o.name.lower()]
if ours:
    for o in [o for o in scene.objects if o.type == "MESH" and o not in ours]:
        bpy.data.objects.remove(o)
norm = lambda s: re.sub(r"[^0-9a-z]+", "_", s.lower()).strip("_")
records = {norm(k): v for k, v in spec["materials"].items()}
matched, unmatched = 0, []
glassy, emissive = {}, {}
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
        # L4: scanned roughness maps run near 0 in places (a mirror floor). Remap into the finish's real range: no
        # sealed timber, stone or fabric is glossier than satin (0.35), and the finish's own value is the top
        rng = nt.nodes.new("ShaderNodeMapRange")
        rng.inputs["To Min"].default_value = 0.35
        rng.inputs["To Max"].default_value = min(1.0, max(0.7, float(rec.get("roughness", 0.7))))
        nt.links.new(rough.outputs["Color"], rng.inputs["Value"])
        nt.links.new(rng.outputs["Result"], bsdf.inputs["Roughness"])
        nor = nt.nodes.new("ShaderNodeTexImage")
        nor.image = bpy.data.images.load(maps["nor_gl"], check_existing=True)
        nor.image.colorspace_settings.is_data = True
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(nor.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        if src:
            nt.links.new(src, rough.inputs["Vector"])
            nt.links.new(src, nor.inputs["Vector"])
    if tex.get("tint") and uv is not None and uv.outputs["Color"].is_linked:  # SketchUp tints this texture to the finish colour
        img = uv.image
        px = np.array(img.pixels[:]).reshape(-1, img.channels)[::97, :3] if img and img.channels >= 3 else None
        mean = float((px @ np.array([0.2126, 0.7152, 0.0722])).mean()) if px is not None and len(px) else 0.5
        col = [(c / 255) ** 2.2 for c in rec["color"][:3]]  # sRGB to linear
        want = 0.2126 * col[0] + 0.7152 * col[1] + 0.0722 * col[2]
        hs = nt.nodes.new("ShaderNodeHueSaturation")  # keep the texture's pattern, at the finish's brightness
        hs.inputs["Value"].default_value = max(0.4, min(3.0, want / max(mean, 1e-3)))
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "COLOR"  # hue and saturation from the finish colour, value from the texture
        mix.inputs[0].default_value = 1.0
        nt.links.new(uv.outputs["Color"], hs.inputs["Color"])
        nt.links.new(hs.outputs["Color"], mix.inputs[6])
        mix.inputs[7].default_value = (*col, 1)
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    alpha = rec.get("alpha")
    if alpha is not None and alpha < 0.6:  # glass: transmissive, not cut-out
        bsdf.inputs["Transmission Weight"].default_value = 1.0
        bsdf.inputs["Roughness"].default_value = 0.02
        bsdf.inputs["Alpha"].default_value = 1.0
    if rec.get("emitter"):  # LED strips / downlight diffusers (downlights also get a real spot below). L5: 3000 K, as
        bsdf.inputs["Emission Color"].default_value = (*LED_3000K, 1)  # homes are lit; a gentle diffuser glow, so a cove
        bsdf.inputs["Emission Strength"].default_value = LED_STRENGTH  # a wash, not a hard white line
    # L3, measured on 22 Poly Haven CC0 models (docs/mastery/REVIEWS.md): no real piece has a razor edge. Case goods are
    # rounded 2-4 mm, upholstery 35-100 mm. A render-time bevel gives every edge its highlight at no geometry cost:
    # 3 mm on hard finishes, 6 mm on fabric, none on glass or emitters
    if not (alpha is not None and alpha < 0.6) and not rec.get("emitter"):
        bev = nt.nodes.new("ShaderNodeBevel")
        bev.samples = 6
        bev.inputs["Radius"].default_value = 0.006 if re.search(r"fabric|linen|velvet|boucle|wool|leather|upholst|cushion", mat.name, re.I) else 0.003
        if bsdf.inputs["Normal"].is_linked:  # keep the normal map: the bevel works on top of it
            nt.links.new(bsdf.inputs["Normal"].links[0].from_socket, bev.inputs["Normal"])
        nt.links.new(bev.outputs["Normal"], bsdf.inputs["Normal"])
    glassy[mat.name] = alpha is not None and alpha < 0.6
    emissive[mat.name] = bool(rec.get("emitter"))

# ground: lawn (and a 1.5 m paving apron round the house), textured with the CC0 sets when they are downloaded
low = min((o.matrix_world @ Vector(c)).z for o in scene.objects if o.type == "MESH" for c in o.bound_box)


def ground_mat(name, colour, tex, tile_m, hue=(0.5, 1.0, 1.0)):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*colour, 1)
    bsdf.inputs["Roughness"].default_value = 0.9
    files = {k: ASSETS / f"{tex}_{k}_1k.jpg" for k in ("diff", "rough", "nor_gl")}
    if all(f.exists() for f in files.values()):
        co = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / tile_m, 1 / tile_m, 1 / tile_m)
        nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
        for k, f in files.items():
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(str(f), check_existing=True)
            nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
            if k == "diff":
                hs = nt.nodes.new("ShaderNodeHueSaturation")  # a kept lawn, not summer-dry grass (no shift for paving)
                hs.inputs["Hue"].default_value, hs.inputs["Saturation"].default_value, hs.inputs["Value"].default_value = hue
                nt.links.new(t.outputs["Color"], hs.inputs["Color"])
                nt.links.new(hs.outputs["Color"], bsdf.inputs["Base Color"])
            elif k == "rough":
                t.image.colorspace_settings.is_data = True
                nt.links.new(t.outputs["Color"], bsdf.inputs["Roughness"])
            else:
                t.image.colorspace_settings.is_data = True
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nt.links.new(t.outputs["Color"], nm.inputs["Color"])
                nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


meshes0 = [o for o in scene.objects if o.type == "MESH"]
xs = [(o.matrix_world @ Vector(c)) for o in meshes0 for c in o.bound_box]
hx0, hx1 = min(v.x for v in xs), max(v.x for v in xs)
hy0, hy1 = min(v.y for v in xs), max(v.y for v in xs)
bpy.ops.mesh.primitive_plane_add(size=400, location=((hx0 + hx1) / 2, (hy0 + hy1) / 2, low - 0.02))
bpy.context.active_object.data.materials.append(ground_mat("Lawn", (0.30, 0.36, 0.22), "leafy_grass", 2.0, (0.57, 1.25, 0.85)))
bpy.ops.mesh.primitive_plane_add(size=1, location=((hx0 + hx1) / 2, (hy0 + hy1) / 2, low - 0.005))
apron = bpy.context.active_object
apron.scale = (hx1 - hx0 + 3.0, hy1 - hy0 + 3.0, 1)
apron.data.materials.append(ground_mat("Paving", (0.55, 0.53, 0.50), "patterned_concrete_pavers_03", 2.0))

# Q11 daylight: a physical sky (multiple scattering) and a sun lamp at the same direction, late morning
SUN_ELEV, SUN_ROT = math.radians(35), math.radians(115)  # east-south-east: grazing light on the south face shows depth
world = bpy.data.worlds.new("Sky")
scene.world = world
world.use_nodes = True
wn = world.node_tree
bg = next(n for n in wn.nodes if n.type == "BACKGROUND")
sky = wn.nodes.new("ShaderNodeTexSky")
types = [i.identifier for i in bpy.types.ShaderNodeTexSky.bl_rna.properties["sky_type"].enum_items]
sky.sky_type = next(t for t in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "HOSEK_WILKIE", "PREETHAM") if t in types)
if hasattr(sky, "sun_disc"):
    sky.sun_disc = False  # the sun is the lamp below: one sun, sampled well
for k, v in (("sun_elevation", SUN_ELEV), ("sun_rotation", SUN_ROT)):
    if hasattr(sky, k):
        setattr(sky, k, v)
if hasattr(sky, "sun_direction"):
    sky.sun_direction = (math.cos(SUN_ELEV) * math.sin(SUN_ROT), math.cos(SUN_ELEV) * math.cos(SUN_ROT), math.sin(SUN_ELEV))
hdri = ASSETS / "kloofendal_48d_partly_cloudy_puresky_2k.hdr"
if hdri.exists():
    env = wn.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(hdri), check_existing=True)
    mp = wn.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, HDRI_ROT)
    wn.links.new(wn.nodes.new("ShaderNodeTexCoord").outputs["Generated"], mp.inputs["Vector"])
    wn.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    wn.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = HDRI_STRENGTH
else:
    wn.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = SKY_STRENGTH
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = SUN_ENERGY
sun.data.angle = math.radians(0.6)
sun.data.color = (1.0, 0.95, 0.88)
sun.rotation_euler = (math.pi / 2 - SUN_ELEV, 0, math.pi - SUN_ROT)  # the lamp's -Z travels away from the sky's sun
if not hdri.exists():  # the HDRI carries its own sun
    scene.collection.objects.link(sun)

# Q11 artificial light, from the model: a spot under each downlight diffuser, a warm bulb under each lamp shade;
# window glass gets a light portal so the sky reaches the rooms with little noise
def _bb(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


# L4 (docs/mastery/AUDIT): the stylised plants (spheres) and flat-colour canvases read as placeholders in every room.
# Plants: each SketchUp plant (planter + foliage, grouped by its instance name) is replaced at render time by a CC0
# Poly Haven plant scaled to the same height and footprint centre; the SketchUp model keeps its own light-weight plant.
plant_srcs = []
for mid in ("potted_plant_01", "potted_plant_02", "potted_plant_04"):
    g = next(iter((ASSETS / mid).glob("*.gltf")), None) if (ASSETS / mid).exists() else None
    if g:
        before = set(scene.objects)
        bpy.ops.import_scene.gltf(filepath=str(g))
        new = [o for o in scene.objects if o not in before]
        for o in new:
            o.hide_render = True  # sources only; instances below are copies
        plant_srcs.append([o for o in new if o.type == "MESH"])
groups = {}
for o in [o for o in scene.objects if o.type == "MESH" and re.match(r"\S+ (Foliage|Planter)\d* ", o.name)]:
    toks = o.name.split()
    groups.setdefault(" ".join(toks[2:5]), []).append(o)
n_plants = 0
for k, (key, objs) in enumerate(sorted(groups.items())):
    if not plant_srcs:
        break
    lo, hi = _bb(objs)
    src = plant_srcs[k % len(plant_srcs)]
    slo, shi = _bb(src)
    s_ = (hi.z - lo.z) / max(shi.z - slo.z, 1e-3)
    for o in src:
        c = o.copy()
        c.hide_render = False
        scene.collection.objects.link(c)
        c.matrix_world = o.matrix_world.copy()
        c.scale *= s_
        c.location = (o.matrix_world.translation - Vector(((slo.x + shi.x) / 2, (slo.y + shi.y) / 2, slo.z))) * s_ \
            + Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    for o in objs:
        o.hide_render = True
    n_plants += 1

# Art: every canvas becomes a colour-field painting in the house's palette (its own finish colour leads), with soft
# brushed edges and a linen weave: an original abstract, generated here, nothing copied
n_art = 0
for k, o in enumerate([o for o in scene.objects if o.type == "MESH" and re.match(r"\S+ Canvas\d* ", o.name)]):
    lead = next((m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value[:3] for m in o.data.materials
                 if m and m.use_nodes and m.node_tree.nodes.get("Principled BSDF")), (0.6, 0.4, 0.2))
    m = bpy.data.materials.new(f"Art colour field {k}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.85
    tc, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    noise = nt.nodes.new("ShaderNodeTexNoise")  # brush wobble on the field edges
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 6.0, 8.0
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(mp.outputs["Vector"], sep.inputs["Vector"])
    wob = nt.nodes.new("ShaderNodeMath")
    wob.operation = "MULTIPLY_ADD"
    nt.links.new(noise.outputs["Fac"], wob.inputs[0])
    wob.inputs[1].default_value, wob.inputs[2].default_value = 0.12, -0.06
    pos = nt.nodes.new("ShaderNodeMath")
    pos.operation = "ADD"
    nt.links.new(sep.outputs["Z"], pos.inputs[0])
    nt.links.new(wob.outputs[0], pos.inputs[1])
    ramp = nt.nodes.new("ShaderNodeValToRGB")  # three fields: deep tone, the finish colour, a pale band
    ramp.color_ramp.interpolation = "EASE"
    deep = [c * 0.35 for c in lead]
    pale = [min(1.0, c * 0.6 + 0.45) for c in lead]
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (*deep, 1)
    els[1].position, els[1].color = 0.36, (*deep, 1)
    for pos_, col in ((0.42, lead), (0.70, lead), (0.76, pale)):
        e = els.new(pos_)
        e.color = (*col, 1)
    nt.links.new(pos.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    weave = nt.nodes.new("ShaderNodeTexWave")  # linen canvas weave as a fine bump
    weave.inputs["Scale"].default_value = 180.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    nt.links.new(tc.outputs["Generated"], weave.inputs["Vector"])
    nt.links.new(weave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    o.data.materials.clear()
    o.data.materials.append(m)
    n_art += 1


def bbox(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])

meshes = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]  # swapped-out plants and plant sources excluded
lo_all = Vector([min(bbox(o)[0][i] for o in meshes) for i in range(3)])
hi_all = Vector([max(bbox(o)[1][i] for o in meshes) for i in range(3)])
centre = (lo_all + hi_all) / 2
walls_ = [o for o in meshes if "walls" in o.name.lower()]
lo_walls = Vector([min(bbox(o)[0][i] for o in walls_) for i in range(3)]) if walls_ else lo_all
n_spot = n_bulb = n_portal = 0
for o in meshes:
    mats = [m.name for m in o.data.materials if m]
    lo, hi = bbox(o)
    size = hi - lo
    if mats and all(emissive.get(m) for m in mats) and max(size.x, size.y) < 0.3:  # a downlight diffuser
        L = bpy.data.objects.new("Downlight", bpy.data.lights.new("Downlight", "SPOT"))
        L.data.energy, L.data.spot_size, L.data.spot_blend = DOWNLIGHT_W * DOWNLIGHT_SCALE, math.radians(100), 0.6
        L.data.color, L.data.shadow_soft_size = WHITE, 0.03
        L.location = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z - 0.01)  # points down (-Z) by default
        scene.collection.objects.link(L)
        n_spot += 1
    elif "shade" in o.name.lower() and max(size.x, size.y) < 0.8:  # pendant / lamp shade: a warm bulb just under it
        L = bpy.data.objects.new("Bulb", bpy.data.lights.new("Bulb", "POINT"))
        L.data.energy, L.data.color, L.data.shadow_soft_size = BULB_W * BULB_SCALE, (1.0, 0.78, 0.55), 0.04
        L.location = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z - 0.04)
        scene.collection.objects.link(L)
        n_bulb += 1
    if mats and any(glassy.get(m) for m in mats) and min(size.x, size.y) < 0.12 and size.z > 0.4:  # a window pane
        L = bpy.data.objects.new("Portal", bpy.data.lights.new("Portal", "AREA"))
        L.data.shape = "RECTANGLE"
        thin_x = size.x < size.y
        L.data.size, L.data.size_y = (size.y if thin_x else size.x), size.z
        c = (lo + hi) / 2
        inward = Vector((1 if centre.x > c.x else -1, 0, 0)) if thin_x else Vector((0, 1 if centre.y > c.y else -1, 0))
        L.location = c
        L.rotation_euler = inward.to_track_quat("-Z", "Z").to_euler()  # the area light faces -Z: into the room
        try:
            L.data.cycles.is_portal = True
        except AttributeError:
            pass
        scene.collection.objects.link(L)
        n_portal += 1

try:
    scene.render.engine = "CYCLES"
except TypeError as e:
    raise SystemExit(f"Cycles not available: {e}")
scene.cycles.samples = samples
scene.cycles.use_denoising = True
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.03
device = "CPU"
try:  # a GPU when the machine has one (OptiX, CUDA, HIP, oneAPI or Metal), else the CPU
    cprefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            cprefs.compute_device_type = kind
        except TypeError:
            continue
        cprefs.get_devices()
        gpus = [d for d in cprefs.devices if d.type == kind]
        if gpus:
            for d in cprefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            device = kind
            break
except (KeyError, AttributeError):
    pass
scene.cycles.sample_clamp_indirect = 8.0  # fireflies from small bright emitters
scene.cycles.blur_glossy = 1.0
scene.cycles.caustics_reflective = scene.cycles.caustics_refractive = False
scene.cycles.max_bounces = 8
scene.render.resolution_x, scene.render.resolution_y = width, height
for vt in ("AgX", "Filmic"):  # the enum is filled at run time: assign and fall back
    try:
        scene.view_settings.view_transform = vt
        break
    except TypeError:
        continue
scene.view_settings.exposure = 0.0
for lk in ("AgX - Medium High Contrast", "Medium High Contrast"):
    try:
        scene.view_settings.look = lk
        break
    except TypeError:
        continue

report = {"materials_matched": matched, "materials_unmatched": unmatched, "renders": [],
          "device": device,
          "replaced": {"plants": n_plants, "art": n_art},
          "lights": {"downlight_spots": n_spot, "lamp_bulbs": n_bulb, "window_portals": n_portal, "sky": "HDRI " + hdri.name if hdri.exists() else sky.sky_type},
          "debug": {"world": scene.world.name, "world_links": [(l.from_node.type, l.to_node.type) for l in scene.world.node_tree.links],
                    "lights": sorted({o.data.type for o in scene.objects if o.type == "LIGHT"}),
                    "sun": [o.data.energy for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN"],
                    "outside": sorted({o.name[:60] for o in meshes if (bbox(o)[0] + bbox(o)[1]).x / 2 < lo_walls.x - 0.5 or (bbox(o)[0] + bbox(o)[1]).y / 2 < lo_walls.y - 0.5})[:10],
                    "engine": scene.render.engine, "view": scene.view_settings.view_transform, "look": scene.view_settings.look}}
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
    # interiors carry their own +stops from SketchUp; exteriors in full sun are pulled down so white walls keep shading
    scene.view_settings.exposure = float(c.get("exposure", 0)) + (EXPOSURE_BIAS if c.get("exposure") else EXTERIOR_EXPOSURE)
    # L1 metering, as a photographer meters each room: a quarter-size preview, then the exposure that puts the
    # frame's median brightness on a mid grey (clamped, so a dark night view stays a night view)
    step, med = 0.0, None
    for _ in range(2):  # two passes: the tone curve is not linear, so one log step under- or overshoots
        scene.render.resolution_percentage, scene.cycles.samples = 25, 24
        scene.render.filepath = f"{base}.meter_{c['name']}.png"
        bpy.ops.render.render(write_still=True)
        mimg = bpy.data.images.load(scene.render.filepath)
        m_ = float(np.median(np.array(mimg.pixels[:]).reshape(-1, 4)[:, :3] @ np.array([0.2126, 0.7152, 0.0722])))
        bpy.data.images.remove(mimg)
        Path(scene.render.filepath).unlink(missing_ok=True)
        med = m_ if med is None else med
        d_ = max(METER_RANGE[0] - step, min(METER_RANGE[1] - step, METER_GAIN * math.log2(METER_TARGET / max(m_, 1e-3))))
        scene.view_settings.exposure += d_
        step += d_
        if abs(d_) < 0.1:
            break
    scene.render.resolution_percentage, scene.cycles.samples = 100, samples
    out = f"{base}.cycles_{c['name']}.png"
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(out)
    px = np.array(img.pixels[:]).reshape(-1, 4)[:, :3]
    lum = px @ np.array([0.2126, 0.7152, 0.0722])
    report["renders"].append({"camera": c["name"], "file": out, "metered_stops": round(step, 2), "preview_median": round(med, 3),
                              "mean": round(float(lum.mean()), 3),
                              "spread": round(float(lum.std()), 3), "clipped": round(float((lum > 0.99).mean()), 3)})
    bpy.data.images.remove(img)

json.dump(report, open(base + ".cycles_report.json", "w", encoding="utf-8"), indent=1)
