"""Runs INSIDE Blender (started by render_studio.rb): one Render Studio job (photo, panorama, top, video frames).

    blender -b --factory-startup --python-exit-code 1 --python render_studio_blender.py -- <job.json>

The scene (materials, lights from the model's fittings, plants, art, ground, sky) is built by tools/blender_cycles.py,
whose set-up half is run here as is (nothing is copied); this file then sets the lighting preset, the camera(s), renders
in bands when the picture is too big for one buffer, applies the post (white balance, contrast, bloom) and writes the
result plus <job>.progress.json (stage, frame, band, eta) for the SketchUp side. Result: job["result"] (JSON).
"""

import json
import math
import os
import subprocess
import sys
import time
import zlib
import struct

import numpy as np

JOB_PATH = sys.argv[sys.argv.index("--") + 1]
job = json.load(open(JOB_PATH, encoding="utf-8"))
T0 = time.time()
W, H = int(job["width"]), int(job["height"])
LIGHT = job["lighting"]
POST = job.get("post") or {}
NIGHT = bool(LIGHT.get("night"))


def progress(stage, done=0, total=1, **extra):
    el = time.time() - T0
    eta = el / done * (total - done) if done else None
    d = {"stage": stage, "done": done, "total": total, "elapsed_s": round(el, 1), "eta_s": None if eta is None else round(eta, 1)}
    d.update(extra)
    tmp = job["progress"] + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, job["progress"])


progress("loading", 0, 1)

import bpy  # noqa: E402

def read_png(path):
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = "Non-Color"  # the file's own bytes, no conversion
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    a = a.reshape(h, w, 4)[::-1, :, :3]  # Blender stores bottom row first
    return (a * 255.0 + 0.5).clip(0, 255).astype(np.uint8)


# ---- post (pointwise parts as look-up tables, bloom from a downsampled highlight map) ------------------------------
def kel(k):
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    return np.clip(np.array([r, g, b]) / 255.0, 0.01, 1.0)


AUTO_STOPS = 0.0


def auto_level(img, target=0.40):
    """Stops that put the median grey of a picture from another engine (V-Ray comes out a little dim) on the target, clamped."""
    m = img[::max(1, img.shape[0] // 540), ::max(1, img.shape[1] // 960)].astype(np.float32) / 255.0
    med = float(np.median(m @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)))
    lin = lambda v: ((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92
    return max(-0.5, min(1.5, math.log2(lin(target) / max(lin(max(med, 0.01)), 1e-4)))), med


def post_lut():
    x = np.arange(256, dtype=np.float64) / 255.0
    lin = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    luts = []
    mult = np.ones(3)
    if POST.get("white_balance_k"):
        m = kel(6500.0) / kel(float(POST["white_balance_k"]))  # a lamp of k kelvin is made neutral
        mult = m / (0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2])
    stops = (float(POST.get("exposure") or 0.0) if job.get("post_only") else 0.0) + AUTO_STOPS
    if stops:
        mult = mult * 2.0 ** stops  # a picture from another engine: the stops (asked for, and metered) are applied here
    con = float(POST.get("contrast", 0.0))  # -1 .. 1, an S-curve about mid grey
    for ch in range(3):
        v = np.clip(lin * mult[ch], 0, 1)
        s = np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(v, 1 / 2.4) - 0.055)
        if con:
            k = 1.0 + 3.0 * abs(con)
            sig = 1 / (1 + np.exp(-k * (s - 0.5) * 2))
            lo, hi = 1 / (1 + np.exp(k)), 1 / (1 + np.exp(-k))
            sig = (sig - lo) / (hi - lo)
            s = s * (1 - abs(con)) + (sig if con > 0 else 2 * s - sig) * abs(con)
        luts.append(np.clip(s * 255 + 0.5, 0, 255).astype(np.uint8))
    return luts


def box_blur(a, r):
    for ax in (0, 1):
        c = np.cumsum(np.pad(a, [(r, r) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge"), axis=ax, dtype=np.float64)
        n = 2 * r + 1
        a = (np.take(c, range(n - 1, c.shape[ax]), axis=ax) - np.concatenate([np.zeros_like(np.take(c, [0], axis=ax)), np.take(c, range(0, c.shape[ax] - n), axis=ax)], axis=ax)) / n
    return a


def post(img):
    t = time.time()
    luts = post_lut() if (POST.get("white_balance_k") or POST.get("contrast") or AUTO_STOPS or (job.get("post_only") and POST.get("exposure"))) else None
    bloom = float(POST.get("bloom", 0.0))
    bmap = None
    if bloom > 0:
        k = max(1, int(math.ceil(math.sqrt(W * H / 1.0e6))))
        hh, ww = (H // k) * k, (W // k) * k
        small = img[:hh, :ww].reshape(hh // k, k, ww // k, k, 3).mean(axis=(1, 3), dtype=np.float32) / 255.0
        lum = small @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
        hi = np.clip((lum - 0.72) / 0.28, 0, 1)[..., None] * small
        r = max(2, int(0.012 * ww // k * k / k))
        bmap = sum(box_blur(hi, r * m) for m in (1, 2, 3)) / 3.0 * bloom * 1.6
    step = 512
    for y in range(0, H, step):
        c = img[y:y + step]
        if luts:
            c = np.stack([luts[i][c[..., i]] for i in range(3)], axis=-1)
        if bmap is not None:
            ys = np.clip((np.arange(y, y + c.shape[0]) // k), 0, bmap.shape[0] - 1)
            xs = np.clip((np.arange(W) // k), 0, bmap.shape[1] - 1)
            b = bmap[ys][:, xs]
            a = c.astype(np.float32) / 255.0
            c = ((1 - (1 - a) * (1 - np.clip(b, 0, 1))) * 255 + 0.5).astype(np.uint8)
        img[y:y + step] = c
    return round(time.time() - t, 1)


def write_png(path, img):
    """A PNG written row block by row block (a 168 MP picture is never copied whole)."""
    h, w, _ = img.shape
    with open(path, "wb") as f:
        def chunk(tag, data):
            f.write(struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
        f.write(b"\x89PNG\r\n\x1a\n")
        chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        comp = zlib.compressobj(3)
        for y in range(0, h, 256):
            blk = img[y:y + 256]
            rows = np.zeros((blk.shape[0], w * 3 + 1), dtype=np.uint8)
            rows[:, 1:] = blk.reshape(blk.shape[0], w * 3)
            z = comp.compress(rows.tobytes())
            if z:
                chunk(b"IDAT", z)
        chunk(b"IDAT", comp.flush())
        chunk(b"IEND", b"")


def write_thumb(path, img):
    k = max(1, int(max(img.shape[0], img.shape[1]) // 480))
    hh, ww = (img.shape[0] // k) * k, (img.shape[1] // k) * k
    s = img[:hh, :ww].reshape(hh // k, k, ww // k, k, 3).mean(axis=(1, 3)).astype(np.uint8)
    im = bpy.data.images.new("thumb", s.shape[1], s.shape[0], alpha=False)
    rgba = np.ones((s.shape[0], s.shape[1], 4), dtype=np.float32)
    rgba[..., :3] = (s[::-1].astype(np.float32) / 255.0)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(rgba.reshape(-1))
    im.file_format = "JPEG"
    im.filepath_raw = path
    im.save()
    bpy.data.images.remove(im)
    return path



# ---- post only: a picture another engine made (V-Ray, the viewport) gets the same post ---------------------------------
if job.get("post_only"):
    img = read_png(job["input"])
    H, W = img.shape[:2]
    result_extra = {}
    if job.get("auto_level"):
        AUTO_STOPS, med0 = auto_level(img, float(job["auto_level"]))
        result_extra = {"auto_stops": round(AUTO_STOPS, 2), "median_before": round(med0, 3)}
    post(img)
    write_png(job["output"], img)
    write_thumb(job["thumb"], img)
    json.dump({"seconds": round(time.time() - T0, 1), **result_extra}, open(job["result"], "w", encoding="utf-8"))
    progress("done", 1, 1)
    sys.exit(0)


# ---- the scene: the existing Cycles set-up half, run in this namespace --------------------------------------------
src = open(job["cycles_script"], encoding="utf-8").read()
cut = src.index('report = {"materials_matched"')
sys.argv = [sys.argv[0], "--", job["base"], str(job["samples"]), str(W), str(H)] + (["--night"] if NIGHT else [])
globals()["__file__"] = job["cycles_script"]
exec(compile(src[:cut], job["cycles_script"], "exec"), globals())

from mathutils import Vector  # noqa: E402

# ---- top view: hide what covers the rooms ---------------------------------------------------------------------------
import re  # noqa: E402

if job.get("hide_regex"):
    rx = re.compile(job["hide_regex"], re.I)
    for o in scene.objects:
        if o.type == "MESH" and rx.search(o.name):
            o.hide_render = True

# ---- ARCHITECT AI Render: material upgrades on top of the finish records --------------------------------------------------
# (the base PBR - colour/roughness/normal maps, tile scale, tint, bevel, glass, emitters - is built by tools/blender_cycles.py)
import re as _re  # noqa: E402

_FABRIC = _re.compile(r"fabric|linen|velvet|boucle|wool|leather|upholst|cushion|curtain|drape|sofa|throw|carpet|rug", _re.I)
_MIRROR = _re.compile(r"mirror", _re.I)
_GRAINY = _re.compile(r"wood|timber|oak|walnut|teak|ply|laminate|marble|granite|stone|quartz|travertine|slate|tile|concrete|terrazzo", _re.I)


def _new_glossy(nt):
    for kind in ("ShaderNodeBsdfGlossy", "ShaderNodeBsdfAnisotropic"):
        try:
            return nt.nodes.new(kind)
        except RuntimeError:
            continue
    raise RuntimeError("no glossy node")


def _principled(nt):
    return next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)


def _set(node, name, value):
    try:
        node.inputs[name].default_value = value
        return True
    except (KeyError, TypeError):
        return False


def upgrade_materials():
    thick = {}
    for o in scene.objects:
        if o.type == "MESH":
            d = o.dimensions
            for sl in o.material_slots:
                if sl.material:
                    thick[sl.material.name] = min(thick.get(sl.material.name, 1e9), min(d.x, d.y, d.z))
    done = {"thin_glass": 0, "glass": 0, "mirror": 0, "sheen": 0, "rough_var": 0}
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.users == 0:
            continue
        nt = mat.node_tree
        b = _principled(nt)
        if b is None:
            continue
        nm = mat.name
        glassy = False
        try:
            glassy = b.inputs["Transmission Weight"].default_value > 0.5
        except KeyError:
            pass
        if glassy:
            if thick.get(nm, 1.0) < 0.06:  # a window pane: thin glass (no refraction, a Fresnel reflection), clean light through it
                out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
                if out is not None:
                    fr = nt.nodes.new("ShaderNodeFresnel")
                    fr.inputs["IOR"].default_value = 1.45
                    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
                    gl = _new_glossy(nt)
                    gl.inputs["Roughness"].default_value = 0.0
                    mx = nt.nodes.new("ShaderNodeMixShader")
                    nt.links.new(fr.outputs["Fac"], mx.inputs[0])
                    nt.links.new(tr.outputs["BSDF"], mx.inputs[1])
                    nt.links.new(gl.outputs["BSDF"], mx.inputs[2])
                    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
                    done["thin_glass"] += 1
            else:  # a glass object: real index of refraction
                _set(b, "IOR", 1.5)
                done["glass"] += 1
            continue
        if _MIRROR.search(nm):
            _set(b, "Metallic", 1.0)
            _set(b, "Roughness", 0.012)
            _set(b, "Base Color", (0.92, 0.93, 0.94, 1))
            done["mirror"] += 1
            continue
        if _FABRIC.search(nm):  # cloth: a soft sheen at the grazing edges
            if _set(b, "Sheen Weight", 0.55):
                _set(b, "Sheen Roughness", 0.45)
                _set(b, "Sheen Tint", (0.95, 0.95, 0.95, 1))
                done["sheen"] += 1
        elif _GRAINY.search(nm) and not b.inputs["Roughness"].is_linked:  # no roughness map: a little variation, so a floor is not one gloss
            base_r = float(b.inputs["Roughness"].default_value)
            ns = nt.nodes.new("ShaderNodeTexNoise")
            ns.inputs["Scale"].default_value = 5.0
            ns.inputs["Detail"].default_value = 6.0
            co = nt.nodes.new("ShaderNodeTexCoord")
            nt.links.new(co.outputs["Object"], ns.inputs["Vector"])
            rng = nt.nodes.new("ShaderNodeMapRange")
            rng.inputs["To Min"].default_value = max(0.05, base_r * 0.8)
            rng.inputs["To Max"].default_value = min(1.0, base_r * 1.25 + 0.03)
            nt.links.new(ns.outputs["Fac"], rng.inputs["Value"])
            nt.links.new(rng.outputs["Result"], b.inputs["Roughness"])
            done["rough_var"] += 1
    return done


MAT_UPGRADES = upgrade_materials()

# ---- lighting presets ---------------------------------------------------------------------------------------------
def sky_node(nt, elev, rot):
    sky = nt.nodes.new("ShaderNodeTexSky")
    types = [i.identifier for i in bpy.types.ShaderNodeTexSky.bl_rna.properties["sky_type"].enum_items]
    sky.sky_type = next(t for t in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "HOSEK_WILKIE", "PREETHAM") if t in types)
    if hasattr(sky, "sun_disc"):
        sky.sun_disc = False
    for k, v in (("sun_elevation", elev), ("sun_rotation", rot)):
        if hasattr(sky, k):
            setattr(sky, k, v)
    return sky


def set_world(elev_deg, rot_deg, strength, sun_energy, sun_colour, flat=None):
    """Replace the sky and the sun lamp. flat: a plain RGB world (overcast, night)."""
    w = bpy.data.worlds.new("StudioSky")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bgn = next(n for n in nt.nodes if n.type == "BACKGROUND")
    if flat is None:
        sky = sky_node(nt, math.radians(elev_deg), math.radians(rot_deg))
        nt.links.new(sky.outputs["Color"], bgn.inputs["Color"])
    else:
        bgn.inputs["Color"].default_value = (*flat, 1)
    bgn.inputs["Strength"].default_value = strength
    for o in [o for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN"]:
        bpy.data.objects.remove(o)
    if sun_energy > 0:
        el, ro = math.radians(elev_deg), math.radians(rot_deg)
        s = bpy.data.objects.new("StudioSun", bpy.data.lights.new("StudioSun", "SUN"))
        s.data.energy, s.data.angle, s.data.color = sun_energy, math.radians(0.6), sun_colour
        s.rotation_euler = (math.pi / 2 - el, 0, math.pi - ro)
        scene.collection.objects.link(s)


MODE = LIGHT["mode"]
# the median grey each preset is metered to (night dark, dusk and golden low, overcast flat), and a colour grade for the sky-less interior
METER = {"day": 0.40, "site_sun": 0.40, "golden_hour": 0.35, "overcast": 0.38, "dusk": 0.28, "night": 0.18}.get(MODE, 0.40)
GRADE_K = {"golden_hour": 8200.0, "dusk": 7600.0, "overcast": 5400.0}.get(MODE)  # a lamp of k kelvin is made neutral: high k warms, low k cools
if GRADE_K and not POST.get("white_balance_k"):
    POST["white_balance_k"] = GRADE_K
if MODE == "site_sun" or LIGHT.get("sun_elevation") is not None or LIGHT.get("sun_azimuth") is not None:
    el = LIGHT.get("sun_elevation", 40.0)
    ro = LIGHT.get("sun_azimuth", 115.0)
    if el > 0:
        set_world(el, ro, 0.5, 3.5, (1.0, 0.95, 0.88))
    else:
        set_world(el, ro, 0.15, 0, (1, 1, 1))
elif MODE == "golden_hour":
    set_world(7.0, LIGHT.get("azimuth", 250.0), 0.45, 5.0, (1.0, 0.62, 0.34))
elif MODE == "dusk":
    set_world(-2.0, LIGHT.get("azimuth", 250.0), 0.22, 0, (1, 1, 1))
elif MODE == "night":
    set_world(-30.0, 0, 0.012, 0, (1, 1, 1), flat=(0.035, 0.05, 0.10))
elif MODE == "overcast":
    set_world(40.0, 0, 0.9, 0, (1, 1, 1), flat=(0.62, 0.66, 0.72))
# "day" keeps the calibrated HDRI sky of the Cycles set-up

# ---- engine and quality ---------------------------------------------------------------------------------------------
engine = job["engine"]  # CYCLES | EEVEE
if engine == "EEVEE":
    for ident in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = ident
            break
        except TypeError:
            continue
    else:
        raise SystemExit("EEVEE not available in this Blender")
    try:
        scene.eevee.taa_render_samples = int(job["samples"])
        scene.eevee.use_raytracing = True
    except (AttributeError, TypeError):
        pass
else:
    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(job["samples"])
    scene.cycles.use_denoising = bool(POST.get("denoise", True))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02 if job["samples"] >= 128 else 0.04
    # interiors: light tree for many lamps, OIDN (on the GPU where the build has it) with albedo and normal guides, more bounces
    for _k, _v in (("denoiser", "OPENIMAGEDENOISE"), ("denoising_use_gpu", True), ("denoising_prefilter", "ACCURATE"),
                   ("denoising_input_passes", "RGB_ALBEDO_NORMAL"), ("use_light_tree", True), ("max_bounces", 12), ("diffuse_bounces", 6),
                   ("glossy_bounces", 6), ("transmission_bounces", 12), ("transparent_max_bounces", 16), ("volume_bounces", 0)):
        try:
            setattr(scene.cycles, _k, _v)
        except (AttributeError, TypeError):
            pass
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.color_depth = "8"
scene.render.film_transparent = False
scene.view_settings.exposure = 0.0

# ---- cameras ----------------------------------------------------------------------------------------------------------
def make_camera(c):
    cam = bpy.data.objects.new("StudioCam", bpy.data.cameras.new("StudioCam"))
    scene.collection.objects.link(cam)
    cam.data.clip_start, cam.data.clip_end = 0.05, 500
    cam.data.sensor_fit = "VERTICAL"
    if c.get("ortho_height_m"):
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = c["ortho_height_m"]
        cam.data.clip_start, cam.data.clip_end = -200, 500
    elif job["type"] == "panorama":
        cam.data.type = "PANO"
        holder = cam.data if hasattr(cam.data, "panorama_type") else cam.data.cycles
        holder.panorama_type = "EQUIRECTANGULAR"
        for k, v in (("latitude_min", -math.pi / 2), ("latitude_max", math.pi / 2), ("longitude_min", -math.pi), ("longitude_max", math.pi)):
            if hasattr(holder, k):
                setattr(holder, k, v)
    else:
        cam.data.angle_y = math.radians(c["fov"])
    scene.camera = cam
    return cam


def dof_on(cam, eye, target):
    """Optional depth of field (job dof: true or an f-stop): focus on the camera target."""
    f = job.get("dof")
    if not f or cam.data.type != "PERSP":
        return
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = float(f) if not isinstance(f, bool) else 4.0
    cam.data.dof.focus_distance = max(0.3, (Vector(target) - Vector(eye)).length)


def aim(cam, eye, target, two_point=False, level=False):
    eye, target = Vector(eye), Vector(target)
    if level or job["type"] == "panorama":
        target = Vector((target.x, target.y, eye.z))
    cam.location = eye
    d = target - eye
    if d.length > 0 and abs(d.z) > 0.9999 * d.length:  # straight down / up: the image's up is world +Y
        cam.rotation_euler = (0, 0, 0) if d.z < 0 else (math.pi, 0, 0)
    elif two_point and not cam.data.type == "ORTHO" and d.length > 1e-6:
        pitch = math.atan2(d.z, math.hypot(d.x, d.y))
        cam.rotation_euler = (Vector((target.x, target.y, eye.z)) - eye).to_track_quat("-Z", "Y").to_euler()
        cam.data.shift_y = math.tan(pitch) / (2 * math.tan(cam.data.angle_y / 2))
    else:
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


# ---- rendering one still, in bands when it is too big for one buffer ---------------------------------------------------
def render_bands(tag, bands):
    out = np.zeros((H, W, 3), dtype=np.uint8)
    tmp = f"{job['base']}.studio_{tag}.png"
    for i in range(bands):
        y0, y1 = H * i // bands, H * (i + 1) // bands
        pad = 24 if bands > 1 else 0  # each band is rendered a little taller and trimmed: the denoiser leaves a faint line at a border
        r0, r1 = max(0, y0 - pad), min(H, y1 + pad)
        if bands > 1:
            scene.render.use_border, scene.render.use_crop_to_border = True, True
            scene.render.border_min_x, scene.render.border_max_x = 0.0, 1.0
            scene.render.border_min_y, scene.render.border_max_y = (H - r1) / H, (H - r0) / H
        else:
            scene.render.use_border = False
        scene.render.filepath = tmp
        progress("rendering", i, bands, band=i + 1, bands=bands)
        bpy.ops.render.render(write_still=True)
        b = read_png(tmp)
        if b.shape[1] == W and abs(b.shape[0] - (r1 - r0)) <= 2 and b.shape[0] != r1 - r0:  # the border rounds to a pixel more or less
            b = b[:r1 - r0] if b.shape[0] > r1 - r0 else np.concatenate([b, np.repeat(b[-1:], r1 - r0 - b.shape[0], axis=0)])
        if b.shape[:2] != (r1 - r0, W):
            raise SystemExit(f"band {i + 1}/{bands} came out {b.shape[1]}x{b.shape[0]}, wanted {W}x{r1 - r0}")
        out[y0:y1] = b[y0 - r0:y0 - r0 + (y1 - y0)]
    scene.render.use_border = False
    if os.path.exists(tmp):
        os.remove(tmp)
    return out


def meter(target_grey):
    """A photographer's metering: quarter-size previews, then the exposure that puts the median on a mid grey."""
    step = 0.0
    saved = (scene.render.resolution_percentage, getattr(scene.cycles, "samples", 0))
    for _ in range(2):
        scene.render.resolution_percentage = 25
        if engine == "CYCLES":
            scene.cycles.samples = 24
        p = f"{job['base']}.studio_meter.png"
        scene.render.filepath = p
        scene.render.use_border = False
        bpy.ops.render.render(write_still=True)
        g = read_png(p).astype(np.float32) / 255.0
        os.remove(p)
        m = float(np.median(g @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)))
        d = max(-2.0 - step, min(4.5 - step, 1.3 * math.log2(target_grey / max(m, 1e-3))))
        scene.view_settings.exposure += d
        step += d
        if abs(d) < 0.1:
            break
    scene.render.resolution_percentage = saved[0]
    if engine == "CYCLES":
        scene.cycles.samples = saved[1]
    return step


# ---- the job ------------------------------------------------------------------------------------------------------------
cams = job["cameras"]
bands = int(job.get("bands", 1))
result = {"device": device, "engine": scene.render.engine, "engine_name": "ARCHITECT AI Render", "materials": MAT_UPGRADES, "samples": job["samples"], "bands": bands, "lights": {"spots": n_spot, "bulbs": n_bulb, "portals": n_portal}}
cam = make_camera(cams[0])
two = bool(job.get("two_point"))

if job["type"] in ("video", "walkthrough"):
    frames = job["frames"]  # [{eye, target}] metres
    os.makedirs(job["frames_dir"], exist_ok=True)
    mid = frames[len(frames) // 2]
    aim(cam, mid["eye"], mid["target"], two)
    progress("metering", 0, 1)
    step = meter(METER) if not LIGHT.get("exposure_fixed") else 0.0
    scene.view_settings.exposure += float(POST.get("exposure", 0.0))
    result["metered_stops"] = round(step, 2)
    n = len(frames)
    for i, f in enumerate(frames):
        aim(cam, f["eye"], f["target"], two)
        out = os.path.join(job["frames_dir"], f"frame_{i + 1:05d}.png")
        scene.render.filepath = out
        progress("rendering", i, n, frame=i + 1, frames=n)
        bpy.ops.render.render(write_still=True)
    if POST.get("white_balance_k") or POST.get("contrast") or POST.get("bloom"):
        for i in range(n):  # the same post as a still, frame by frame
            p = os.path.join(job["frames_dir"], f"frame_{i + 1:05d}.png")
            im = read_png(p)
            post(im)
            write_png(p, im)
    progress("encoding", n, n)
    ff = job.get("ffmpeg")
    if ff:
        cmd = [ff, "-y", "-loglevel", "error", "-framerate", str(job["fps"]), "-i", os.path.join(job["frames_dir"], "frame_%05d.png"),
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium", "-movflags", "+faststart", job["output"]]
        r = subprocess.run(cmd, capture_output=True, text=True)
        result["ffmpeg_rc"] = r.returncode
        if r.returncode:
            result["ffmpeg_error"] = r.stderr[-400:]
    last = read_png(os.path.join(job["frames_dir"], f"frame_{n:05d}.png"))
    write_thumb(job["thumb"], last)
    result["frames"] = n
else:
    c = cams[0]
    aim(cam, c["eye"], c["target"], two, level=bool(c.get("level")))
    dof_on(cam, c["eye"], c["target"])
    progress("metering", 0, 1)
    step = meter(METER)
    scene.view_settings.exposure += float(POST.get("exposure", 0.0))
    result["metered_stops"] = round(step, 2)
    img = render_bands("still", bands)
    progress("post", 0, 1)
    result["post_s"] = post(img)
    write_png(job["output"], img)
    write_thumb(job["thumb"], img)
    if job.get("jpeg"):
        jm = bpy.data.images.new("full", W, H, alpha=False)
        rgba = np.ones((H, W, 4), dtype=np.float32)
        rgba[..., :3] = img[::-1].astype(np.float32) / 255.0
        jm.colorspace_settings.name = "Non-Color"
        jm.pixels.foreach_set(rgba.reshape(-1))
        jm.file_format = "JPEG"
        scene.render.image_settings.quality = 88
        jm.filepath_raw = job["jpeg"]
        jm.save()
        bpy.data.images.remove(jm)
    m = img[::max(1, H // 540), ::max(1, W // 960)].astype(np.float32) / 255.0
    lum = m @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    result["mean"], result["spread"], result["clipped"] = round(float(lum.mean()), 3), round(float(lum.std()), 3), round(float((lum > 0.99).mean()), 3)

result["seconds"] = round(time.time() - T0, 1)
json.dump(result, open(job["result"], "w", encoding="utf-8"), indent=1)
progress("done", 1, 1)
