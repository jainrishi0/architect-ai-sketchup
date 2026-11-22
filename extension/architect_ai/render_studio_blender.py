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
USER_POST = dict(POST)  # what the caller asked for (the preset fills in the rest)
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
        lin_ = lambda v: np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)  # (kel() is display-encoded; the grade works on linear light)
        m = lin_(kel(6500.0)) / lin_(kel(float(POST["white_balance_k"])))  # a lamp of k kelvin is made neutral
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
    vig = float(POST.get("vignette", 0.0))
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
        if vig > 0:  # a soft darkening toward the corners (a lens, a photograph): the middle keeps its light
            yy = (np.arange(y, y + c.shape[0], dtype=np.float32) / H - 0.5)[:, None] * 2.0
            xx = (np.arange(W, dtype=np.float32) / W - 0.5)[None, :] * 2.0
            r2 = np.clip((xx * xx * 0.55 + yy * yy * 0.9) - 0.12, 0, 1)
            c = (c.astype(np.float32) * (1.0 - vig * r2 * r2 ** 0.5)[..., None] + 0.5).astype(np.uint8)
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
    if os.path.abspath(job["output"]) == os.path.abspath(job["input"]):  # the picture handed in is kept (never overwritten): the graded one replaces it, the original stays beside it
        keep = os.path.splitext(job["input"])[0] + "_original.png"
        if not os.path.exists(keep):
            import shutil
            shutil.copyfile(job["input"], keep)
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
_MIRROR = _re.compile(r"mirror|warm.?bronze.?glass", _re.I)
_STONE = _re.compile(r"marble|granite|quartz|terrazzo|porcelain|tile|polished|travertine|slate|countertop|worktop", _re.I)
_WOODFLOOR = _re.compile(r"parquet|herringbone|laminate|oak|walnut|teak|rosewood|veneer", _re.I)
_PAINTED = _re.compile(r"paint|microcement|plaster|gypsum", _re.I)
_BRONZE = _re.compile(r"bronze|smoked.*mirror|mirror.*smoked|antique.*mirror", _re.I)
_METAL = _re.compile(r"brass|gold|bronze|steel|chrome|aluminium|aluminum|copper|nickel|metal|iron|black_?frame|profile", _re.I)
_LACQUER = _re.compile(r"lacquer|gloss", _re.I)
_VELVET = _re.compile(r"velvet|plush", _re.I)
_BOUCLE = _re.compile(r"boucle|terry|shearling|textured_?fabric|knit", _re.I)
_SMOKED = _re.compile(r"smoked|tinted|bronze.*glass|grey.*glass|black.*glass|dark.*glass|glass.*(smoke|tint|bronze|dark|black)", _re.I)
_WOODMAT = _re.compile(r"wood|timber|oak|walnut|teak|ply|veneer|plank|parquet|slat", _re.I)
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
        if glassy:  # glass is made per object by glass_pass()
            continue
        if _MIRROR.search(nm):
            _set(b, "Metallic", 1.0)
            _set(b, "Roughness", 0.03)
            # a true mirror (metal 1, almost no roughness): the owner's left wall reflects the room. Warm bronze tint ~0.85/0.78/0.70; the smoked one darker
            _set(b, "Base Color", ((0.55, 0.48, 0.42, 1) if _re.search(r"smoked", nm, _re.I) else (0.85, 0.78, 0.70, 1)) if _BRONZE.search(nm) else (0.92, 0.93, 0.94, 1))
            done["mirror"] += 1
            continue
        if _METAL.search(nm) and not _FABRIC.search(nm) and not any(x.type == "TEX_IMAGE" for x in nt.nodes):  # a real metal: reflective, a little brushed
            _set(b, "Metallic", 1.0)
            if not b.inputs["Roughness"].is_linked:
                _set(b, "Roughness", 0.22)
            done["metal"] = done.get("metal", 0) + 1
        if _LACQUER.search(nm) and not nm.startswith("swirlmatt") and not _FABRIC.search(nm) and _set(b, "Coat Weight", 0.12):  # lacquered panel: a subtle sheen that catches the wash lights
            _set(b, "Coat Roughness", 0.3)
            done["lacquer"] = done.get("lacquer", 0) + 1
        if _STONE.search(nm) and not _FABRIC.search(nm):  # polished stone and tile: a clear coat that mirrors the window and the lamps
            if _set(b, "Coat Weight", 0.55):
                _set(b, "Coat Roughness", 0.06)
                done["coat"] = done.get("coat", 0) + 1
        elif _WOODFLOOR.search(nm) and not _FABRIC.search(nm):  # lacquered timber: a satin coat
            if _set(b, "Coat Weight", 0.14):  # satin, not a mirror: a floor reflects the lamps softly
                _set(b, "Coat Roughness", 0.34)
            rb_ = b.inputs["Roughness"]  # a timber floor is matt to satin, never a mirror
            if not rb_.is_linked:
                rb_.default_value = max(float(rb_.default_value), 0.5)
            else:
                mxr = nt.nodes.new("ShaderNodeMath")
                mxr.operation = "MAXIMUM"
                mxr.inputs[1].default_value = 0.5
                src_ = rb_.links[0].from_socket
                nt.links.new(src_, mxr.inputs[0])
                nt.links.new(mxr.outputs[0], rb_)
            _set(b, "Specular IOR Level", 0.35)
            done["coat"] = done.get("coat", 0) + 1
        if _FABRIC.search(nm) and not _re.search(r"jacket|shirt|knit|dress|shoes|hair|nails|pearls|watch|laptop", nm, _re.I):
            # the library roughness map of a velour or a wool can be near zero: a throw then renders as black chrome. Cloth is never below 0.7.
            _set(b, "Specular IOR Level", 0.06)  # cloth has no hard specular streaks: its light is the soft sheen
            _set(b, "Coat Weight", 0.0)
            rb_ = b.inputs["Roughness"]
            if rb_.is_linked:
                mxr = nt.nodes.new("ShaderNodeMath")
                mxr.operation = "MAXIMUM"
                mxr.inputs[1].default_value = 0.88 if _VELVET.search(nm) else 0.7
                src_ = rb_.links[0].from_socket
                nt.links.new(src_, mxr.inputs[0])
                nt.links.new(mxr.outputs[0], rb_)
            else:
                rb_.default_value = max(float(rb_.default_value), 0.88 if _VELVET.search(nm) else 0.7)
        if _FABRIC.search(nm):  # cloth: a soft sheen at the grazing edges
            if _set(b, "Sheen Weight", 0.55):
                _set(b, "Sheen Roughness", 0.45)
                _set(b, "Sheen Tint", (0.95, 0.95, 0.95, 1))
                done["sheen"] += 1
            if _VELVET.search(nm):  # velvet: a strong, wide sheen that brightens at the edges and in the folds
                _set(b, "Sheen Weight", 0.22 if _re.search(r"throw|runner", nm, _re.I) else 0.55)  # soft, wide falloff (a hard sheen read as glossy streaks); the dark throw keeps a light sheen: at 0.9 its mean read L55 against the photo's L23 (v5)
                _set(b, "Sheen Roughness", 0.55)
                _set(b, "Sheen Tint", (1.0, 0.96, 0.9, 1))
                _set(b, "Roughness", 0.78)
            elif _re.search(r"linen", nm, _re.I) and any(x.type == "TEX_IMAGE" for x in nt.nodes):  # linen / oak-linen pillar: the vertical grain as relief
                tx5 = next(x for x in nt.nodes if x.type == "TEX_IMAGE")
                bp5 = nt.nodes.new("ShaderNodeBump")
                bp5.inputs["Strength"].default_value, bp5.inputs["Distance"].default_value = 0.9, 0.004
                nt.links.new(tx5.outputs["Color"], bp5.inputs["Height"])
                if not b.inputs["Normal"].is_linked:
                    nt.links.new(bp5.outputs["Normal"], b.inputs["Normal"])
                done["linen"] = done.get("linen", 0) + 1
            elif any(x.type == "TEX_IMAGE" for x in nt.nodes) and not b.inputs["Normal"].is_linked and not _re.search(r"velvet", nm, _re.I):  # woven cloth: the weave as relief
                tx6 = next(x for x in nt.nodes if x.type == "TEX_IMAGE")
                bp6 = nt.nodes.new("ShaderNodeBump")
                bp6.inputs["Strength"].default_value, bp6.inputs["Distance"].default_value = 0.8, 0.003
                nt.links.new(tx6.outputs["Color"], bp6.inputs["Height"])
                nt.links.new(bp6.outputs["Normal"], b.inputs["Normal"])
                done["weave"] = done.get("weave", 0) + 1
            elif _BOUCLE.search(nm) and any(x.type == "TEX_IMAGE" for x in nt.nodes):  # boucle with a picture: the loops stand out as relief
                _set(b, "Roughness", 0.92)
                tx_ = next(x for x in nt.nodes if x.type == "TEX_IMAGE")
                bp4 = nt.nodes.new("ShaderNodeBump")
                bp4.inputs["Strength"].default_value, bp4.inputs["Distance"].default_value = 1.2, 0.006
                nt.links.new(tx_.outputs["Color"], bp4.inputs["Height"])
                if not b.inputs["Normal"].is_linked:
                    nt.links.new(bp4.outputs["Normal"], b.inputs["Normal"])
                done["boucle"] = done.get("boucle", 0) + 1
            elif _BOUCLE.search(nm) and not any(x.type == "TEX_IMAGE" for x in nt.nodes):  # boucle: curly loops, a matt cloth with a fine relief
                _set(b, "Roughness", 0.92)
                ns2 = nt.nodes.new("ShaderNodeTexNoise")
                ns2.inputs["Scale"].default_value, ns2.inputs["Detail"].default_value = 260.0, 3.0
                co2 = nt.nodes.new("ShaderNodeTexCoord")
                nt.links.new(co2.outputs["Object"], ns2.inputs["Vector"])
                bp2 = nt.nodes.new("ShaderNodeBump")
                bp2.inputs["Strength"].default_value, bp2.inputs["Distance"].default_value = 0.8, 0.004
                nt.links.new(ns2.outputs["Fac"], bp2.inputs["Height"])
                if not b.inputs["Normal"].is_linked:
                    nt.links.new(bp2.outputs["Normal"], b.inputs["Normal"])
                done["boucle"] = done.get("boucle", 0) + 1
        elif _WOODMAT.search(nm) and not any(x.type == "TEX_IMAGE" for x in nt.nodes):  # a timber with no picture: grain lines in colour and relief
            co3 = nt.nodes.new("ShaderNodeTexCoord")
            mp3 = nt.nodes.new("ShaderNodeMapping")
            mp3.inputs["Scale"].default_value = (2.0, 90.0, 2.0)
            nt.links.new(co3.outputs["Object"], mp3.inputs["Vector"])
            ns3 = nt.nodes.new("ShaderNodeTexNoise")
            ns3.inputs["Scale"].default_value, ns3.inputs["Detail"].default_value, ns3.inputs["Distortion"].default_value = 6.0, 8.0, 0.6
            nt.links.new(mp3.outputs["Vector"], ns3.inputs["Vector"])
            if not b.inputs["Base Color"].is_linked:
                base3 = list(b.inputs["Base Color"].default_value)
                mx3 = nt.nodes.new("ShaderNodeMix")
                mx3.data_type, mx3.blend_type = "RGBA", "MULTIPLY"
                mx3.inputs[0].default_value = 0.55
                mx3.inputs[6].default_value = base3
                rp3 = nt.nodes.new("ShaderNodeMapRange")
                rp3.inputs["To Min"].default_value, rp3.inputs["To Max"].default_value = 0.72, 1.12
                nt.links.new(ns3.outputs["Fac"], rp3.inputs["Value"])
                cm3 = nt.nodes.new("ShaderNodeCombineColor")
                for k3 in ("Red", "Green", "Blue"):
                    nt.links.new(rp3.outputs["Result"], cm3.inputs[k3])
                nt.links.new(cm3.outputs["Color"], mx3.inputs[7])
                nt.links.new(mx3.outputs[2], b.inputs["Base Color"])
            bp3 = nt.nodes.new("ShaderNodeBump")
            bp3.inputs["Strength"].default_value, bp3.inputs["Distance"].default_value = 0.25, 0.0015
            nt.links.new(ns3.outputs["Fac"], bp3.inputs["Height"])
            if not b.inputs["Normal"].is_linked:
                nt.links.new(bp3.outputs["Normal"], b.inputs["Normal"])
            done["grain"] = done.get("grain", 0) + 1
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


def texture_pass():
    """A finish whose library texture set exists on disk but whose SketchUp material carries no picture (the OBJ then has only its colour,
    so a parquet floor rendered as one flat beige): the set's colour / roughness / relief maps are laid in world space, box projected, at the
    set's real tile size, with a slow brightness drift so a large surface is never one repeating tile."""
    n = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.users == 0:
            continue
        rec = records.get(norm(_re.sub(r"\.\d{3}$", "", mat.name)))
        tex = (rec or {}).get("texture") or {}
        maps = tex.get("maps") if tex.get("available") else None
        nt = mat.node_tree
        if not maps or any(x.type == "TEX_IMAGE" for x in nt.nodes):
            continue
        b = _principled(nt)
        if b is None or not os.path.isfile(maps.get("diff", "")):
            continue
        tile = float((tex.get("tile_mm") or [1000.0])[0]) / 1000.0
        if _re.search(r"parquet|herringbone", mat.name, _re.I):
            tile = min(tile, 1.2)  # a chevron floor reads as planks 60-90 mm wide
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0 / tile,) * 3
        nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])

        def img(path, data):
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(path, check_existing=True)
            t.image.colorspace_settings.is_data = data
            t.projection, t.projection_blend = "BOX", 0.2
            t.interpolation = "Smart" if hasattr(t, "interpolation") else t.interpolation
            nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
            return t
        d = img(maps["diff"], False)
        ns = nt.nodes.new("ShaderNodeTexNoise")  # slow drift of brightness across a big surface
        ns.inputs["Scale"].default_value, ns.inputs["Detail"].default_value = 0.35, 3.0
        nt.links.new(geo.outputs["Position"], ns.inputs["Vector"])
        drift = nt.nodes.new("ShaderNodeMapRange")
        drift.inputs["To Min"].default_value, drift.inputs["To Max"].default_value = 0.88, 1.10
        nt.links.new(ns.outputs["Fac"], drift.inputs["Value"])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        nt.links.new(d.outputs["Color"], mx.inputs[6])
        nt.links.new(drift.outputs["Result"], mx.inputs[7])
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        if os.path.isfile(maps.get("rough", "")):
            r = img(maps["rough"], True)
            rng = nt.nodes.new("ShaderNodeMapRange")
            base_r = float(rec.get("roughness", 0.6))
            rng.inputs["To Min"].default_value, rng.inputs["To Max"].default_value = 0.28, min(1.0, max(0.55, base_r))
            nt.links.new(r.outputs["Color"], rng.inputs["Value"])
            nt.links.new(rng.outputs["Result"], b.inputs["Roughness"])
        bump = nt.nodes.new("ShaderNodeBump")  # relief from the colour picture (tangent-space normal maps need UVs; a box projection has none)
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.35, 0.003
        nt.links.new(d.outputs["Color"], bump.inputs["Height"])
        bev = next((x for x in nt.nodes if x.type == "BEVEL"), None)
        if bev is not None:
            nt.links.new(bump.outputs["Normal"], bev.inputs["Normal"])
        else:
            nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
        n += 1
    return n


# A dark red-brown parquet record reads as a dark red floor; the owner's rooms have narrow greige-brown oak planks. The library's plank scan
# (assets/textures/wood_floor, 9 boards per 1.75 m tile = ~195 mm boards, with its roughness and normal maps) replaces that colour picture,
# desaturated and tinted to a mid greige-brown, satin-matt. Not applied when the scan is missing.
_PLANK_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(job["cycles_script"]))), "assets", "textures", "wood_floor")
_DARK_PARQUET = _re.compile(r"dark.?parquet|parquet_dark", _re.I)


def plank_floor_pass():
    diff = os.path.join(_PLANK_DIR, "wood_floor_diff_1k.jpg")
    if not os.path.isfile(diff):
        return 0
    n = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.users == 0 or not _DARK_PARQUET.search(mat.name):
            continue
        nt = mat.node_tree
        b = _principled(nt)
        if b is None:
            continue
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0 / 1.75,) * 3
        nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])

        def img(path, data):
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(path, check_existing=True)
            t.image.colorspace_settings.is_data = data
            t.projection, t.projection_blend = "BOX", 0.0
            nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
            return t
        d = img(diff, False)
        hs = nt.nodes.new("ShaderNodeHueSaturation")  # the scan is a saturated brown: greige-brown, a little lighter
        hs.inputs["Saturation"].default_value, hs.inputs["Value"].default_value = 0.5, 1.0
        nt.links.new(d.outputs["Color"], hs.inputs["Color"])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        mx.inputs[7].default_value = (1.6, 1.38, 1.14, 1.0)  # >1: the plank scan is dark; the grade lifts it to the room's greige-brown
        nt.links.new(hs.outputs["Color"], mx.inputs[6])
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        rp = os.path.join(_PLANK_DIR, "wood_floor_rough_1k.jpg")
        if os.path.isfile(rp):
            r = img(rp, True)
            rng = nt.nodes.new("ShaderNodeMapRange")
            rng.inputs["To Min"].default_value, rng.inputs["To Max"].default_value = 0.42, 0.7
            nt.links.new(r.outputs["Color"], rng.inputs["Value"])
            nt.links.new(rng.outputs["Result"], b.inputs["Roughness"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.4, 0.003
        nt.links.new(d.outputs["Color"], bump.inputs["Height"])
        for l in list(b.inputs["Normal"].links):
            nt.links.remove(l)
        bev = next((x for x in nt.nodes if x.type == "BEVEL"), None)
        if bev is not None:
            nt.links.new(bump.outputs["Normal"], bev.inputs["Normal"])
        else:
            nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
        n += 1
    return n


def tint_normalise():
    """A tinted picture finish (rug, velvet, linen, boucle) multiplies the library photo by the finish colour. The photos are dark (the wool
    herringbone averages ~0.4), so every such finish came out far darker and greyer than its record colour: a flat grey rug, a black throw.
    The picture's mean brightness is divided out, so the finish colour is the colour and the picture only adds the weave."""
    n = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.users == 0:
            continue
        rec = records.get(norm(_re.sub(r"(\.\d{3}|\d+_)$", "", mat.name)))
        tex = (rec or {}).get("texture") or {}
        if not tex.get("tint"):
            continue
        nt = mat.node_tree
        b = _principled(nt)
        tx = next((x for x in nt.nodes if x.type == "TEX_IMAGE" and x.image and not x.image.colorspace_settings.is_data), None)
        if b is None or tx is None or not b.inputs["Base Color"].is_linked:
            continue
        key = tx.image.name
        if key not in _MEAN_CACHE:
            im = tx.image
            w_, h_ = im.size
            buf = np.empty(w_ * h_ * 4, dtype=np.float32)
            im.pixels.foreach_get(buf)
            px = buf.reshape(-1, 4)[:: max(1, (w_ * h_) // 40000), :3]
            _MEAN_CACHE[key] = tuple(float(px[:, c].mean()) for c in range(3))  # per channel: a library picture is rarely neutral (cotton jersey is cool), and a shared gain kept its blue
        mr, mg, mb = (max(0.05, v) for v in _MEAN_CACHE[key])
        lum = 0.2126 * mr + 0.7152 * mg + 0.0722 * mb
        gains = tuple(min(3.0, lum / v / max(lum, 0.05)) for v in (mr, mg, mb))  # each channel to the picture's own grey: the picture only adds the weave, the finish is the colour
        if max(gains) < 1.1 and min(gains) > 0.9:
            continue
        gain = None
        src = b.inputs["Base Color"].links[0].from_socket
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        mx.inputs[7].default_value = (*gains, 1.0)
        nt.links.new(src, mx.inputs[6])
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        n += 1
    return n


_MEAN_CACHE = {}


# Albedo grading toward the sampled tones of the owner's picture (measured as mean RGB of the same regions in the render and in the
# reference, SPEC_v2): the lacquer / greige wall field is a warm greige, not cream white; the throw is darker. (name regex, sRGB multiplier)
_TONES = [(_re.compile(r"boucle|stone.?bench|teddy", _re.I), (0.62, 0.62, 0.62)),  # oat boucle, mid oat-grey when lit (the photo bench ~150,140,128): the library tint untouched (never a lever for a zone mean)
          (_re.compile(r"gypsum|warm.?white.?paint|^ai.?white.?paint", _re.I), (0.90, 0.89, 0.88)),
          (_re.compile(r"wardrobe.?back|dark.?smoked.?oak", _re.I), (0.60, 0.60, 0.66)),
          (_re.compile(r"pale.?greige", _re.I), (1.25, 1.15, 1.05)), (_re.compile(r"greige.?velvet", _re.I), (0.82, 0.78, 0.72)), (_re.compile(r"(beige|cream).?lacquer", _re.I), (0.58, 0.55, 0.52)),
          (_re.compile(r"charcoal.?velvet.?throw|throw", _re.I), (0.50, 0.50, 0.52)),
          (_re.compile(r"jacquard", _re.I), (1.0, 1.0, 1.0)),
          (_re.compile(r"duvet|percale|sheet", _re.I), (1.45, 1.42, 1.38)),
          (_re.compile(r"travertine", _re.I), (0.6, 0.58, 0.55)),
          (_re.compile(r"travesseiro|pillow", _re.I), (1.0, 1.0, 1.0)),
          (_re.compile(r"rug|loop.?pile", _re.I), (1.45, 1.35, 1.2))]


def tone_pass():
    n = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.users == 0:
            continue
        f = next((t for rx, t in _TONES if rx.search(mat.name)), None)
        rec = records.get(norm(_re.sub(r"(\.\d{3}|\d+_)$", "", mat.name))) if f else None
        if ((rec or {}).get("texture") or {}).get("tint"):  # a tinted scan carries its measured finish colour (tint_normalise makes it the albedo): no second grade on top
            continue
        b = _principled(mat.node_tree) if f else None
        if b is None:
            continue
        lin = tuple(v ** 2.2 for v in f)
        nt = mat.node_tree
        bc = b.inputs["Base Color"]
        if bc.is_linked:
            src = bc.links[0].from_socket
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
            mx.inputs[0].default_value = 1.0
            mx.inputs[7].default_value = (*lin, 1.0)
            nt.links.new(src, mx.inputs[6])
            nt.links.new(mx.outputs[2], bc)
        else:
            c = list(bc.default_value)
            bc.default_value = (c[0] * lin[0], c[1] * lin[1], c[2] * lin[2], c[3])
        n += 1
    return n


_RUG = _re.compile(r"rug|carpet", _re.I)


def rug_pass():
    """A loop-pile wool rug: a fine two-tone tweed speckle in the colour, a high-frequency loop relief, and a low wavy embossed line
    (not stripes). Object coordinates, so the pile has a real scale."""
    n = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.users == 0 or not _RUG.search(mat.name):
            continue
        nt = mat.node_tree
        b = _principled(nt)
        if b is None:
            continue
        co = nt.nodes.new("ShaderNodeTexCoord")
        fine = nt.nodes.new("ShaderNodeTexNoise")  # the loops: ~3 mm
        fine.inputs["Scale"].default_value, fine.inputs["Detail"].default_value, fine.inputs["Roughness"].default_value = 90.0, 6.0, 0.7
        nt.links.new(co.outputs["Object"], fine.inputs["Vector"])
        vor = nt.nodes.new("ShaderNodeTexVoronoi")  # the tweed flecks
        vor.inputs["Scale"].default_value = 70.0
        nt.links.new(co.outputs["Object"], vor.inputs["Vector"])
        wav = nt.nodes.new("ShaderNodeTexWave")  # slow wavy embossed lines
        wav.wave_type, wav.bands_direction = "BANDS", "Y"
        wav.inputs["Scale"].default_value, wav.inputs["Distortion"].default_value, wav.inputs["Detail"].default_value = 3.0, 6.0, 1.0
        nt.links.new(co.outputs["Object"], wav.inputs["Vector"])
        mix_h = nt.nodes.new("ShaderNodeMath")
        mix_h.operation = "MULTIPLY_ADD"
        mix_h.inputs[1].default_value, mix_h.inputs[2].default_value = 0.5, 0.0
        nt.links.new(fine.outputs["Fac"], mix_h.inputs[0])
        add_w = nt.nodes.new("ShaderNodeMath")
        add_w.operation = "MULTIPLY_ADD"
        add_w.inputs[1].default_value = 0.9
        nt.links.new(wav.outputs["Fac"], add_w.inputs[0])
        nt.links.new(mix_h.outputs["Value"], add_w.inputs[2])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 1.0, 0.012
        nt.links.new(add_w.outputs["Value"], bump.inputs["Height"])
        for l in list(b.inputs["Normal"].links):
            nt.links.remove(l)
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
        if not b.inputs["Base Color"].is_linked:  # two-tone flecks around the finish colour
            c = list(b.inputs["Base Color"].default_value)
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
            mx.inputs[0].default_value = 0.55
            mx.inputs[6].default_value = c
            rp = nt.nodes.new("ShaderNodeMapRange")
            rp.inputs["To Min"].default_value, rp.inputs["To Max"].default_value = 1.0, 1.35
            nt.links.new(vor.outputs["Distance"], rp.inputs["Value"])
            cm = nt.nodes.new("ShaderNodeCombineColor")
            for k in ("Red", "Green", "Blue"):
                nt.links.new(rp.outputs["Result"], cm.inputs[k])
            nt.links.new(cm.outputs["Color"], mx.inputs[7])
            nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        n += 1
    return n


_SWIRL = _re.compile(r"swirl", _re.I)


def swirl_pass():
    """The feature wall's swirl is crisp black ribbons on a cream field, matt, like the photo. The ribbons carried the shared black GLOSS
    finish (coat 0.4): they mirrored the room and read as a grey relief. Copies of the two finishes are made for the swirl objects only,
    so the black gloss glass panel and the lacquer panels elsewhere keep their shine."""
    n = 0
    cache = {}
    for o in scene.objects:
        if o.type != "MESH" or not any(_SWIRL.search(x) for x in (o.name, o.parent.name if o.parent else "")):
            continue
        for sl in o.material_slots:
            m = sl.material
            if m is None or not m.use_nodes:
                continue
            kind = "ribbon" if _re.search(r"black", m.name, _re.I) else "field" if _re.search(r"lacquer|paint|cream", m.name, _re.I) else None
            if kind is None:
                continue
            if m.name not in cache:
                c = m.copy()
                c.name = "swirlmatt_" + m.name
                b = _principled(c.node_tree)
                if b is not None:
                    _set(b, "Coat Weight", 0.0)
                    if not b.inputs["Roughness"].is_linked:
                        b.inputs["Roughness"].default_value = 0.62 if kind == "ribbon" else 0.7
                    _set(b, "Specular IOR Level", 0.15)
                    if kind == "ribbon":
                        _set(b, "Base Color", (0.012, 0.011, 0.01, 1.0))
                    elif not b.inputs["Base Color"].is_linked:
                        _set(b, "Base Color", (0.80, 0.74, 0.62, 1.0))  # the cream of the photo's swirl field (not the greige panel tone)
                cache[m.name] = c
            sl.material = cache[m.name]
            n += 1
    return n


def mirror_fix_pass():
    """The wall team's mirror finishes arrive as "Warm Bronze Glass 1..6" (alpha 0.3, metallic 1): the exporter makes them transmissive glass,
    so the left wall showed the garden through it. They are mirrors: no transmission, opaque, metal 1, almost no roughness, warm bronze tint."""
    n = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.users == 0 or not _re.search(r"warm.?bronze.?glass|smoked.?bronze.?glass|^ai.?mirror|mirror.?bronze", mat.name, _re.I) or _re.search(r"champagne|light|lit", mat.name, _re.I):
            continue
        nt = mat.node_tree
        b = _principled(nt)
        if b is None:
            continue
        for k in ("Transmission Weight", "Alpha"):
            if k in b.inputs:
                for l in list(b.inputs[k].links):
                    nt.links.remove(l)
                b.inputs[k].default_value = 0.0 if k == "Transmission Weight" else 1.0
        _set(b, "Metallic", 1.0)
        _set(b, "Roughness", 0.03)
        _set(b, "Base Color", (0.62, 0.52, 0.42, 1.0) if _re.search(r"smoked", mat.name, _re.I) else (0.85, 0.78, 0.70, 1.0))  # the strip beside the AC: mid-bronze, reflecting the pendant
        try:
            mat.blend_method = "OPAQUE"
        except (AttributeError, TypeError):
            pass
        n += 1
    return n


MIRRORS_FIXED = mirror_fix_pass()
_HIDDEN_REFL = []
for _o in scene.objects:  # the wall team's viewport-only mirror reflections (a mirrored copy of the room): the render has real mirrors
    if _re.search(r"mirror.?reflection", _o.name, _re.I) or (_o.parent is not None and _re.search(r"mirror.?reflection", _o.parent.name, _re.I)):
        _o.hide_render = True
        _o.hide_viewport = True
        _HIDDEN_REFL.append(_o.name)
_QUILT = _re.compile(r"duvet|coverlet|percale|jacquard|travesseiro|pillow|quilt", _re.I)


def quilt_pass():
    """A quilted coverlet and pillows: a diamond lattice of soft puffs (two crossed sine waves, object space, ~9 cm cells) as relief on the
    cloth, on top of the library weave. Real geometry keeps its folds; the quilting only shades them."""
    n = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.users == 0 or not _QUILT.search(mat.name):
            continue
        nt = mat.node_tree
        b = _principled(nt)
        if b is None:
            continue
        co = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(45.0))
        mp.inputs["Scale"].default_value = (1.0 / 0.09,) * 3
        nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
        sp = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(mp.outputs["Vector"], sp.inputs["Vector"])
        sx = nt.nodes.new("ShaderNodeMath")
        sx.operation = "SINE"
        nt.links.new(sp.outputs["X"], sx.inputs[0])
        sy = nt.nodes.new("ShaderNodeMath")
        sy.operation = "SINE"
        nt.links.new(sp.outputs["Y"], sy.inputs[0])
        mu = nt.nodes.new("ShaderNodeMath")
        mu.operation = "MULTIPLY"
        nt.links.new(sx.outputs["Value"], mu.inputs[0])
        nt.links.new(sy.outputs["Value"], mu.inputs[1])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 0.9, 0.006
        nt.links.new(mu.outputs["Value"], bp.inputs["Height"])
        nrm = b.inputs["Normal"]
        if nrm.is_linked:  # chain after the weave bump
            bp.inputs["Normal"].default_value = bp.inputs["Normal"].default_value
            nt.links.new(nrm.links[0].from_socket, bp.inputs["Normal"])
        nt.links.new(bp.outputs["Normal"], nrm)
        n += 1
    return n


FINAL = bool(job.get("final_quality")) or (W * H >= 20_000_000)


def final_detail_pass():
    """The library maps are 1K (one picture per ~0.3-1.8 m): at 8K-18K a single texel covers several pixels and every finish goes soft.
    Final quality: cubic filtering on every picture, and a fine procedural micro-relief (object space, ~1 mm) added to the normal of every
    picture finish, so grain, weave and pores stay readable where the map runs out. Glass, mirrors and emitters are left alone."""
    n = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.users == 0:
            continue
        nt = mat.node_tree
        b = _principled(nt)
        imgs = [x for x in nt.nodes if x.type == "TEX_IMAGE"]
        if b is None or not imgs:
            continue
        for t in imgs:
            try:
                t.interpolation = "Cubic"
            except (AttributeError, TypeError):
                pass
        try:
            if b.inputs["Transmission Weight"].default_value > 0.5 or b.inputs["Metallic"].default_value > 0.9 or b.inputs["Emission Strength"].default_value > 0.0:
                continue
        except KeyError:
            pass
        co = nt.nodes.new("ShaderNodeTexCoord")
        fine = nt.nodes.new("ShaderNodeTexNoise")
        grain = 1500.0 if _re.search(r"fabric|linen|velvet|boucle|wool|cloth|jersey|jacquard|percale|duvet|rug|knit", mat.name, _re.I) else 700.0
        fine.inputs["Scale"].default_value, fine.inputs["Detail"].default_value, fine.inputs["Roughness"].default_value = grain, 8.0, 0.62
        nt.links.new(co.outputs["Object"], fine.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 0.35, 0.0006
        nt.links.new(fine.outputs["Fac"], bp.inputs["Height"])
        nrm = b.inputs["Normal"]
        if nrm.is_linked:
            nt.links.new(nrm.links[0].from_socket, bp.inputs["Normal"])
        nt.links.new(bp.outputs["Normal"], nrm)
        n += 1
    return n


FINAL_DETAIL = final_detail_pass() if FINAL else 0


TEX_LAID = texture_pass()
PLANK_FLOORS = plank_floor_pass()
TINT_NORM = tint_normalise()
TONED = tone_pass()
RUGS = rug_pass()
SWIRL = swirl_pass()
QUILTED = quilt_pass()
MAT_UPGRADES = upgrade_materials()

# Round 9: bed fabrics get the REAL height of their scan (the CC0 normal map integrated to a height picture by tools/photo_match/lift_maps.py: bump_<finish>.jpg,
# same tiling as the lift map) in place of the colour picture as the bump source. Same UV vector as the diffuse picture. No file: nothing changes.
_BUMP_DIR = next((d for d in (os.environ.get("ARCHITECT_AI_BUMP_DIR", ""),
                              os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(os.environ.get("ARCHITECT_AI_DEV_DIR") or job["cycles_script"]))), "engine", "architect_engine", "assets", "bed_cloth"),
                              os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(job["cycles_script"])))), "engine", "architect_engine", "assets", "bed_cloth"))
                  if d and os.path.isdir(d)), None)
_BUMP_OF = [(r"skirt", "duvet_skirt"), (r"coverlet|duvet", "duvet_white"), (r"throw", "throw_charcoal"), (r"deep.?greige", "velvet_deep"), (r"back.?pad", "velvet_back"), (r"tray", "velvet_cream"),
            (r"greige.?velvet", "velvet_greige"), (r"mattress", "mattress_cover"), (r"bolster", "bolster_greige"), (r"jacquard.*right|right.*jacquard", "pillow_greige_r"),
            (r"jacquard", "pillow_greige"), (r"bench.?pad", "bench_pad"), (r"boucle", "boucle_oat")]


def fabric_height_pass():
    n = 0
    if not _BUMP_DIR:
        return 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.users == 0:
            continue
        fid = next((f for rx, f in _BUMP_OF if _re.search(rx, mat.name, _re.I)), None)
        p = os.path.join(_BUMP_DIR, f"bump_{fid}.jpg") if fid else None
        if not p or not os.path.isfile(p):
            continue
        nt = mat.node_tree
        b = _principled(nt)
        tx = next((x for x in nt.nodes if x.type == "TEX_IMAGE" and x.image and not x.image.colorspace_settings.is_data), None)
        if b is None or tx is None:
            continue
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(p, check_existing=True)
        t.image.colorspace_settings.is_data = True
        if tx.inputs["Vector"].is_linked:
            nt.links.new(tx.inputs["Vector"].links[0].from_socket, t.inputs["Vector"])
        bn = b.inputs["Normal"].links[0].from_node if b.inputs["Normal"].is_linked else None
        while bn is not None and bn.type != "BUMP":
            bn = bn.inputs["Normal"].links[0].from_node if bn.inputs.get("Normal") is not None and bn.inputs["Normal"].is_linked else None
        if bn is None:
            bn = nt.nodes.new("ShaderNodeBump")
            bn.inputs["Strength"].default_value, bn.inputs["Distance"].default_value = 0.8, 0.003
            nt.links.new(bn.outputs["Normal"], b.inputs["Normal"])
        nt.links.new(t.outputs["Color"], bn.inputs["Height"])
        bn.inputs["Distance"].default_value = float(os.environ.get("AAI_BUMP_DIST", "0.012"))  # the height maps are normalised to +-3 sigma: a real relief of a few mm
        n += 1
    return n


FAB_HEIGHT = fabric_height_pass()

# ---- optional light/material fit (tools/photo_match/inverse_light.py, Mitsuba 3): ARCHITECT_AI_LIGHT_FIT or lighting.fit_file --------
# {"lights": {tag: {"gain": g, "kelvin": K}}, "materials": {name: {"rgb": [r,g,b] (ignored when the colour is a picture), "mult": [r,g,b] (gain, works on pictures), "roughness": r, "match": regex}}}; tags are the rig's own
# (dl, strip, globe, sconce, shade, pend, fill) or a lamp kind (spot, point, area). No file, no change.
FIT = {}
try:
    _fp = os.environ.get("ARCHITECT_AI_LIGHT_FIT") or LIGHT.get("fit_file")
    if _fp and os.path.isfile(_fp):
        FIT = json.load(open(_fp, encoding="utf-8"))
except (OSError, ValueError):
    FIT = {}


def fit_light(cls, kelvin, strength=1.0):
    """(kelvin, strength) of a light of this class after the fit (the gain is held to 0.25-4 so a rough fit cannot wreck a rig)."""
    f = (FIT.get("lights") or {}).get(cls)
    if not f:
        return kelvin, strength
    return float(f.get("kelvin") or kelvin), strength * min(4.0, max(0.25, float(f.get("gain", 1.0))))


def apply_fit_materials():
    n = 0
    for name, v in (FIT.get("materials") or {}).items():
        rx = _re.compile(v.get("match") or _re.escape(name), _re.I)
        for mat in bpy.data.materials:
            b = _principled(mat.node_tree) if mat.use_nodes else None
            if b is None or not rx.search(mat.name):
                continue
            if v.get("rgb"):
                _set(b, "Base Color", (*[float(c) for c in v["rgb"]], 1))
            if v.get("mult"):  # a gain on the finish: its picture (a linked colour) is multiplied, a plain colour is scaled
                m = [float(c) for c in v["mult"]]
                if max(m) / max(min(m), 1e-3) > 2.5:  # a stale fit (round-11 velvet [0.81, 2.08, 2.18]) turned a brown velvet teal: a grade never shifts hue that far, keep the grey part only
                    g_ = (m[0] * m[1] * m[2]) ** (1 / 3)
                    m = [g_] * 3
                inp = b.inputs["Base Color"]
                if inp.is_linked:
                    src = inp.links[0].from_socket
                    mx = mat.node_tree.nodes.new("ShaderNodeMix")
                    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
                    mx.inputs[0].default_value = 1.0
                    mx.inputs[7].default_value = (*m, 1.0)
                    mat.node_tree.links.new(src, mx.inputs[6])
                    mat.node_tree.links.new(mx.outputs[2], inp)
                else:
                    _set(b, "Base Color", tuple(c * k for c, k in zip(list(inp.default_value)[:3], m)) + (1.0,))
            if v.get("roughness") is not None:
                _set(b, "Roughness", float(v["roughness"]))
            n += 1
    return n


FIT_MATERIALS = apply_fit_materials() if FIT else 0

# ---- glass: per object, a thin sheet (pane, table top, curtain) or a solid ---------------------------------------------------
_SHEER = _re.compile(r"sheer|voile|curtain", _re.I)
LIGHTING_DAYLIGHT = LIGHT["mode"] in ("day", "site_sun", "overcast", "golden_hour")
# a window-view filter: what a camera ray sees through a pane (the garden, the sky) is held down by this many stops, so the
# view stays in the picture and does not burn out against a room lit to the exposure of its own walls (light rays are not touched)
WINDOW_ND = {"day": 0.70, "site_sun": 0.70, "overcast": 0.60, "golden_hour": 0.30, "dusk": 0.55, "warm_evening": 0.55, "night": 1.0}.get(LIGHT["mode"], 0.25)
WINDOW_ND = float(LIGHT.get("window_nd", WINDOW_ND))


def _closed_mesh(o):
    import bmesh
    bm = bmesh.new()
    try:
        bm.from_mesh(o.data)
        return all(len(e.link_faces) == 2 for e in bm.edges)
    finally:
        bm.free()


def _camera_ray_mix(nt, fac_value):
    """A node that is 1 for everything but camera rays, fac_value for camera rays."""
    lp = nt.nodes.new("ShaderNodeLightPath")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.0, 1.0
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1.0, fac_value
    nt.links.new(lp.outputs["Is Camera Ray"], mr.inputs["Value"])
    return mr.outputs["Result"]


def _thin_glass(mat, tint_amount=0.35, nd=1.0):
    """A sheet of glass: clear to light (shadow rays too, so the sun reaches the room), a Fresnel reflection, a faint tint."""
    nt = mat.node_tree
    b = _principled(nt)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    col = list(b.inputs["Base Color"].default_value)[:3]
    tint = [1.0 - tint_amount + tint_amount * c for c in col]
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    gl = _new_glossy(nt)
    gl.inputs["Roughness"].default_value = 0.01
    gl.inputs["Color"].default_value = (1, 1, 1, 1)
    mx = nt.nodes.new("ShaderNodeMixShader")
    # Schlick on |I . N|: a sheet whose face points the wrong way (SketchUp's OBJ often does) must still reflect 4 % head on, not
    # behave as the inside of glass (the Fresnel node then returns total reflection and the pane renders as a black mirror)
    gm = nt.nodes.new("ShaderNodeNewGeometry")
    dt = nt.nodes.new("ShaderNodeVectorMath")
    dt.operation = "DOT_PRODUCT"
    nt.links.new(gm.outputs["Incoming"], dt.inputs[0])
    nt.links.new(gm.outputs["Normal"], dt.inputs[1])
    ab = nt.nodes.new("ShaderNodeMath")
    ab.operation = "ABSOLUTE"
    nt.links.new(dt.outputs["Value"], ab.inputs[0])
    om = nt.nodes.new("ShaderNodeMath")
    om.operation = "SUBTRACT"
    om.inputs[0].default_value = 1.0
    nt.links.new(ab.outputs[0], om.inputs[1])
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 5.0
    nt.links.new(om.outputs[0], pw.inputs[0])
    sc_ = nt.nodes.new("ShaderNodeMath")
    sc_.operation = "MULTIPLY_ADD"
    sc_.inputs[1].default_value, sc_.inputs[2].default_value = 0.96, 0.04
    nt.links.new(pw.outputs[0], sc_.inputs[0])
    fr = type("F", (), {"outputs": {"Fac": sc_.outputs[0]}})()
    if nd < 1.0:  # the window-view filter, on camera rays only
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        mul.inputs[0].default_value = 1.0
        mul.inputs[6].default_value = (*tint, 1)
        g = nt.nodes.new("ShaderNodeCombineColor")
        f = _camera_ray_mix(nt, nd)
        for k in ("Red", "Green", "Blue"):
            nt.links.new(f, g.inputs[k])
        nt.links.new(g.outputs["Color"], mul.inputs[7])
        nt.links.new(mul.outputs[2], tr.inputs["Color"])
    else:
        tr.inputs["Color"].default_value = (*tint, 1)
    nt.links.new(fr.outputs["Fac"], mx.inputs[0])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[1])
    nt.links.new(gl.outputs["BSDF"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])


def _sheer(mat):
    """A sheer curtain: light goes through it and is scattered (a soft glow, a soft shadow), the rest of it is cloth."""
    nt = mat.node_tree
    b = _principled(nt)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    col = list(b.inputs["Base Color"].default_value)[:3]
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tl = nt.nodes.new("ShaderNodeBsdfTranslucent")
    tl.inputs["Color"].default_value = (*[min(1.0, c * 0.9) for c in col], 1)
    df = nt.nodes.new("ShaderNodeBsdfDiffuse")
    df.inputs["Color"].default_value = (*[min(1.0, c * 0.9) for c in col], 1)
    if WINDOW_ND < 1.0:  # what is seen of the daylight behind a sheer is held down like the window view
        g2 = nt.nodes.new("ShaderNodeCombineColor")
        f2 = _camera_ray_mix(nt, 1.2 * WINDOW_ND)
        for k in ("Red", "Green", "Blue"):
            nt.links.new(f2, g2.inputs[k])
        nt.links.new(g2.outputs["Color"], tr.inputs["Color"])
        m_ = nt.nodes.new("ShaderNodeMix")
        m_.data_type, m_.blend_type = "RGBA", "MULTIPLY"
        m_.inputs[0].default_value = 1.0
        m_.inputs[6].default_value = (*[min(1.0, c * 0.9) for c in col], 1)
        nt.links.new(g2.outputs["Color"], m_.inputs[7])
        nt.links.new(m_.outputs[2], tl.inputs["Color"])
    m1 = nt.nodes.new("ShaderNodeMixShader")
    m1.inputs[0].default_value = 0.5
    nt.links.new(tl.outputs["BSDF"], m1.inputs[1])
    nt.links.new(df.outputs["BSDF"], m1.inputs[2])
    m2 = nt.nodes.new("ShaderNodeMixShader")
    m2.inputs[0].default_value = 0.34  # how much of the curtain is cloth (the rest is see-through: the garden shows through a sheer)
    ls = nt.nodes.new("ShaderNodeLightPath")  # a shadow ray sees a thinner cloth: the sun comes through and lies on the floor as a patch
    sh = nt.nodes.new("ShaderNodeMapRange")
    sh.inputs["To Min"].default_value, sh.inputs["To Max"].default_value = 0.55, 0.10
    nt.links.new(ls.outputs["Is Shadow Ray"], sh.inputs["Value"])
    nt.links.new(sh.outputs["Result"], m2.inputs[0])
    nt.links.new(tr.outputs["BSDF"], m2.inputs[1])
    nt.links.new(m1.outputs["Shader"], m2.inputs[2])
    nt.links.new(m2.outputs["Shader"], out.inputs["Surface"])


def glass_pass():
    done = {"thin": 0, "solid": 0, "sheer": 0}
    cache = {}
    for o in list(scene.objects):
        if o.type != "MESH":
            continue
        d = o.dimensions
        thin = min(d.x, d.y, d.z) < 0.06
        closed = None
        for sl in o.material_slots:
            m = sl.material
            if m is None or not m.use_nodes:
                continue
            b = _principled(m.node_tree)
            if b is None:
                continue
            try:
                tw = b.inputs["Transmission Weight"].default_value
            except KeyError:
                continue
            if tw <= 0.5:
                continue
            kind = "sheer" if _SHEER.search(m.name) else "thin" if thin else "solid"
            if kind == "solid":
                if closed is None:
                    closed = _closed_mesh(o)
                if not closed:  # an open shell cannot refract: a sheet
                    kind = "thin"
            key = (m.name, kind)
            if key not in cache:
                mm = m.copy()
                mm.name = f"{m.name}.{kind}"
                if kind == "thin":
                    _thin_glass(mm, tint_amount=0.48 if _SMOKED.search(m.name) else 0.35, nd=WINDOW_ND if min(d.x, d.y) < 0.06 and d.z > 0.5 else 1.0)  # a vertical pane is a window; a table top is not
                elif kind == "sheer":
                    _sheer(mm)
                else:
                    bb = _principled(mm.node_tree)
                    _set(bb, "IOR", 1.5)
                    _set(bb, "Roughness", 0.0)
                    _set(bb, "Transmission Weight", 1.0)
                    _set(bb, "Alpha", 1.0)
                    col = list(bb.inputs["Base Color"].default_value)[:3]
                    _set(bb, "Base Color", (*[0.8 + 0.2 * c for c in col], 1))
                cache[key] = mm
            sl.material = cache[key]
            done[kind] += 1
    return done


GLASS = glass_pass()
MAT_UPGRADES.update({"glass_" + k: v for k, v in GLASS.items()})

# ---- lighting presets ---------------------------------------------------------------------------------------------
# Units: the sun lamp is the real sun scaled down (strength S W/m2 stands for S * 24 W/m2); lamps are in lumens and made
# consistent with it (point watts = lumens * pi / 683 / 24; an emitting surface: strength = lumens / 683 / 24 / area).
SCALE = 1.0 / 24.0
SUN_BASE, SKY_BASE = 6.0, 1.0
SUN_MULT = float(LIGHT.get("sun_strength", 2.0))  # a clear key light: crisp sun patches, deeper shadows
SKY_MULT = float(LIGHT.get("sky_strength", 0.7))
GAIN = float(LIGHT.get("interior_gain", 1.0))
MODE = LIGHT["mode"]
LAMPS_ON = (MODE in ("night", "dusk", "golden_hour", "warm_evening")) or bool(LIGHT.get("lamps"))
if "lamps" in LIGHT and not LIGHT["lamps"]:
    LAMPS_ON = False
LIGHT_COUNT = {"downlight": 0, "pendant": 0, "strip": 0, "lamp": 0, "sconce": 0, "portal": 0, "extra": 0}


def lm_to_w(lm):
    return lm * math.pi / 683.0 * SCALE


def lm_to_strength(lm, area):
    return lm / 683.0 * SCALE / (math.pi * max(area, 1e-4))


def lamp_rgb(k):
    c = np.clip(kel(float(k)), 0.01, 1.0) ** 2.2  # sRGB-ish to linear
    return tuple(float(v) for v in c / c.max())


def studio_hdri(name):
    """A CC0 studio-light panorama that ships inside Blender's own install (datafiles/studiolights/world): nothing is downloaded."""
    p = os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "studiolights", "world", name + ".exr")
    if os.path.isfile(p):
        return p
    # else a curated Poly Haven (CC0) HDRI from the owner's library (tools/polyhaven_library.py), e.g. name "lythwood_lounge"
    import glob
    lib = os.environ.get("ARCHITECT_AI_MODELS_DIR", r"A:\SKETCHUP\ArchitectAI Models")
    hits = sorted(glob.glob(os.path.join(lib, "_materials", "polyhaven", "hdri", glob.escape(name) + "_*.hdr")))
    return hits[-1] if hits else None


def env_node(nt, name, rot_deg=0.0):
    """An environment texture node (rotated about Z) with the named studio light, or None."""
    p = studio_hdri(name)
    if not p:
        return None
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(p, check_existing=True)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(rot_deg))
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    return env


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


def set_world(elev_deg, rot_deg, sky_strength, sun_energy, sun_colour, flat=None):
    """Replace the sky and the sun lamp. flat: a plain RGB world (overcast)."""
    w = bpy.data.worlds.new("StudioSky")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bgn = next(n for n in nt.nodes if n.type == "BACKGROUND")
    if flat is None:
        sky = sky_node(nt, math.radians(elev_deg), math.radians(rot_deg))
        for k, v in (("air_density", 0.8), ("aerosol_density", 1.6), ("ozone_density", 1.0)):
            if hasattr(sky, k):
                setattr(sky, k, v)
        # camera rays see the sky as it is; the light the sky throws into the room is a little less blue (a bounced, hazy sky)
        hs = nt.nodes.new("ShaderNodeHueSaturation")
        hs.inputs["Saturation"].default_value = 0.40
        nt.links.new(sky.outputs["Color"], hs.inputs["Color"])
        lpw = nt.nodes.new("ShaderNodeLightPath")
        mxc = nt.nodes.new("ShaderNodeMix")
        mxc.data_type = "RGBA"
        nt.links.new(lpw.outputs["Is Camera Ray"], mxc.inputs[0])
        nt.links.new(hs.outputs["Color"], mxc.inputs[6])
        view_env = None if LIGHT.get("plain_view") else env_node(nt, "forest", float(LIGHT.get("view_rot", 200.0)))  # a window shows a real garden: trees, sky, light
        if view_env is not None:
            vg = nt.nodes.new("ShaderNodeMix")
            vg.data_type, vg.blend_type = "RGBA", "MULTIPLY"
            vg.inputs[0].default_value = 1.0
            vg.inputs[7].default_value = (*(float(LIGHT.get("view_gain", 0.55)),) * 3, 1)
            nt.links.new(view_env.outputs["Color"], vg.inputs[6])
            nt.links.new(vg.outputs[2], mxc.inputs[7])
            VIEW_ENV[0] = True
        else:
            nt.links.new(sky.outputs["Color"], mxc.inputs[7])
        nt.links.new(mxc.outputs[2], bgn.inputs["Color"])
    else:
        bgn.inputs["Color"].default_value = (*flat, 1)
    bgn.inputs["Strength"].default_value = sky_strength * SKY_MULT
    for o in [o for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN"]:
        bpy.data.objects.remove(o)
    if sun_energy > 0:
        el, ro = math.radians(elev_deg), math.radians(rot_deg)
        s = bpy.data.objects.new("StudioSun", bpy.data.lights.new("StudioSun", "SUN"))
        s.data.energy, s.data.angle, s.data.color = sun_energy * SUN_MULT, math.radians(0.55), sun_colour
        s.rotation_euler = (math.pi / 2 - el, 0, math.pi - ro)
        scene.collection.objects.link(s)


VIEW_ENV = [False]
SUN_AIM = None
SUN_FREE = []
NIGHT_VIEW = None  # the background node's camera-ray strength at night, set once the exposure is known


def night_world():
    """A night: the lamps do the lighting. Camera rays see a dark blue sky (so a window is not a black hole), every other ray a
    faint cool ambient, so the sky does not light the room."""
    w = bpy.data.worlds.new("StudioNight")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")  # horizon glow to zenith
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.5, (0.050, 0.080, 0.160, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.95, (0.006, 0.012, 0.045, 1)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    view = nt.nodes.new("ShaderNodeBackground")
    nenv = None if LIGHT.get("plain_view") else env_node(nt, "night", float(LIGHT.get("view_rot", 200.0)))
    if nenv is not None:  # a dark blue sky with the lights of the neighbourhood at the horizon
        nt.links.new(nenv.outputs["Color"], view.inputs["Color"])
        VIEW_ENV[0] = True
    else:
        nt.links.new(ramp.outputs["Color"], view.inputs["Color"])
    amb = nt.nodes.new("ShaderNodeBackground")
    amb.inputs["Color"].default_value = (0.35, 0.50, 1.0, 1)
    amb.inputs["Strength"].default_value = 0.0002 * SKY_MULT
    lp = nt.nodes.new("ShaderNodeLightPath")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0])
    nt.links.new(amb.outputs["Background"], mx.inputs[1])
    nt.links.new(view.outputs["Background"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    view.inputs["Strength"].default_value = 0.004
    for o in [o for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN"]:
        bpy.data.objects.remove(o)
    return view


# a colour grade and a meter target per preset, applied unless the caller asked for its own
def _unblocked(dg, pts, d):
    """Fraction of the points from which a ray along d leaves the house (panes of glass and curtains do not count as blockers)."""
    free = 0
    for p in pts:
        o = Vector(p)
        ok = True
        for _ in range(6):
            hit, loc, _n, _i, ob, _m = scene.ray_cast(dg, o, d)
            if not hit:
                break
            if ob is not None and (_re.search(r"glass|curtain|sheer|tree|backdrop", ob.name, _re.I) or ob.hide_render):
                o = loc + d * 0.01
                continue
            ok = False
            break
        free += ok
    return free / max(len(pts), 1)


def _patch_visible(dg, pts, d, eye, fwd3, vfov_):
    """How much of the sunlight that comes through the window lands where the camera looks (inside its view)."""
    hf = math.atan(math.tan(math.radians(vfov_) / 2) * W / H)
    vis = n = 0
    for p in pts:
        hit, loc, _n, _i, ob, _m = scene.ray_cast(dg, p + (-d) * 0.0, -d)  # into the room
        o = p
        for _ in range(5):
            hit, loc, _n, _i, ob, _m = scene.ray_cast(dg, o, -d)
            if hit and ob is not None and _re.search(r"glass|curtain|sheer", ob.name, _re.I):
                o = loc - d * 0.01
                continue
            break
        if not hit:
            continue
        n += 1
        v = loc - eye
        if v.length < 0.2:
            continue
        # angles in the camera's own frame
        up = Vector((0, 0, 1))
        right = fwd3.cross(up).normalized()
        upc = right.cross(fwd3).normalized()
        z_ = v.dot(fwd3)
        if z_ <= 0.1:
            continue
        if abs(math.atan2(v.dot(right), z_)) < hf and abs(math.atan2(v.dot(upc), z_)) < math.radians(vfov_) / 2:
            vis += 1
    return vis / max(n, 1)


def aim_sun(default=(115.0, 40.0)):
    """The sun for a day preset, put where it comes in through a window of the room the camera is in and lies on the floor and
    the walls as patches: windows near the camera and in front of it, then the (azimuth, elevation) nearest to straight in
    through the window that no wall, slab or parapet outside blocks."""
    fr = job.get("frames")
    cams_ = job.get("cameras") or [{}]
    c0 = fr[len(fr) // 2] if fr else cams_[0]
    if not c0.get("eye"):
        return default
    eye, tgt = Vector(c0["eye"]), Vector(c0["target"])
    fwd = Vector((tgt.x - eye.x, tgt.y - eye.y, 0)).normalized()
    fwd3 = (tgt - eye).normalized()
    vfov_ = float(cams_[0].get("fov") or 40.0)
    wins = []
    for o in scene.objects:
        if o.type == "LIGHT" and o.name.startswith("Portal") and o.data.type == "AREA":
            d = Vector((o.location.x - eye.x, o.location.y - eye.y, 0))
            dist = d.length
            if dist > 9.5 or dist < 0.3:
                continue
            sc = o.data.size * o.data.size_y / (1.0 + dist) * (0.4 + max(0.0, fwd.dot(d.normalized())) + 0.5 * abs(fwd.cross(d.normalized()).z))
            wins.append((sc, o))
    if not wins:
        return default
    wins.sort(key=lambda t: -t[0])
    dg = bpy.context.evaluated_depsgraph_get()
    best, bs = default, -1.0
    for _sc, o in wins[:3]:
        out = (o.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
        az0 = math.degrees(math.atan2(out.x, out.y))
        pts = [o.matrix_world @ Vector((u * o.data.size / 2, v * o.data.size_y / 2, 0.0)) + out * 0.08 for u in (-0.7, 0.0, 0.7) for v in (-0.7, 0.0, 0.7)]
        for da in (-45, -35, -28, -20, -12, 0, 12, 20, 28, 35, 45):
            for el in (30, 36, 42, 48, 55):
                az = az0 + da
                r = math.radians
                d = Vector((math.cos(r(el)) * math.sin(r(az)), math.cos(r(el)) * math.cos(r(az)), math.sin(r(el))))
                if d.dot(out) <= 0.15:
                    continue
                fr_ = _unblocked(dg, pts, d)
                if fr_ < 0.3:
                    continue
                vis = _patch_visible(dg, pts, d, eye, fwd3, vfov_)
                score = fr_ * (0.4 + 1.6 * vis) * (1.0 + 0.3 * (abs(da) >= 12) - 0.012 * abs(el - 40) - 0.004 * abs(da)) * (0.5 + 0.5 * math.sin(r(el)))
                if score > bs:
                    best, bs = (az % 360.0, float(el)), score
                    SUN_FREE.append(round(fr_, 2))
        if bs > 0.45:
            break
    return best


PRESET = {  # meter (median display grey), white balance (kelvin of a lamp made neutral), contrast, bloom
    "day": (0.50, 7600.0, 0.14, 0.10), "site_sun": (0.50, 7600.0, 0.14, 0.10), "overcast": (0.50, 5600.0, 0.03, 0.06),
    "golden_hour": (0.40, 7800.0, 0.10, 0.18), "warm_evening": (0.50, 3000.0, 0.45, 0.22), "dusk": (0.38, 4600.0, 0.12, 0.28), "night": (0.40, 4300.0, 0.20, 0.40),
}
METER, _WB, _CON, _BLOOM = PRESET.get(MODE, PRESET["day"])
METER = float(LIGHT.get("meter", METER))
_WB = float(LIGHT.get("wb", _WB))  # tuning aid: white balance override
if "vignette" not in POST:
    POST["vignette"] = {"night": 0.45, "dusk": 0.35, "golden_hour": 0.25, "warm_evening": 0.14}.get(MODE, 0.12)
METER_PCT = {"night": 82, "dusk": 70, "golden_hour": 60, "warm_evening": 55}.get(MODE, 50)  # a night room is metered on its lit parts, not its dark corners
if _WB and not POST.get("white_balance_k"):
    POST["white_balance_k"] = _WB
if "contrast" not in POST:
    POST["contrast"] = _CON
if "bloom" not in POST:
    POST["bloom"] = _BLOOM
GRADE_K = None

if MODE == "site_sun" or LIGHT.get("sun_elevation") is not None or LIGHT.get("sun_azimuth") is not None:
    el = float(LIGHT.get("sun_elevation", 40.0))
    ro = float(LIGHT.get("sun_azimuth", 115.0))
    if el > 3:
        set_world(el, ro, SKY_BASE * 1.0, SUN_BASE * 1.5 * min(1.0, 0.25 + math.sin(math.radians(el)) * 0.9), (1.0, 0.95, 0.88))
    elif el > -4:  # dawn / dusk
        set_world(el, ro, 0.25, 0, (1, 1, 1))
        WINDOW_ND = 0.55
    else:
        NIGHT_VIEW = night_world()
elif MODE == "day":
    _az, _el = (LIGHT["azimuth"], LIGHT.get("elevation", 42.0)) if LIGHT.get("azimuth") is not None else aim_sun()
    SUN_AIM = (round(_az, 1), round(_el, 1))
    set_world(_el, _az, SKY_BASE * 1.0, SUN_BASE * 1.5, (1.0, 0.95, 0.88))  # (a high-key day: the sky fills the shadows)
elif MODE == "golden_hour":
    set_world(7.0, LIGHT.get("azimuth", 250.0), 0.8, SUN_BASE * 0.35, (1.0, 0.62, 0.34))
elif MODE == "dusk":
    set_world(-2.5, LIGHT.get("azimuth", 250.0), 0.35, 0, (1, 1, 1))
elif MODE == "warm_evening":  # lamps and coves do the lighting; a soft evening sky only comes through the sheers
    set_world(-1.5, LIGHT.get("azimuth", 250.0), float(LIGHT.get("evening_sky", 0.06)), 0, (1, 1, 1))
elif MODE == "night":
    NIGHT_VIEW = night_world()
elif MODE == "overcast":
    set_world(40.0, 0, 0.55, 0, (1, 1, 1), flat=(0.62, 0.66, 0.72))


# ---- the room's fixtures as real emitters --------------------------------------------------------------------------------------
def _bbox(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


def _area(o):
    s = o.matrix_world.median_scale
    return sum(p.area for p in o.data.polygons) * s * s


def _emit_material(o, kelvin, strength, tag):
    """The object's emitter material copied with this emission (warm by kelvin); the original stays for the others."""
    kelvin, strength = fit_light(tag, kelvin, strength)
    col = lamp_rgb(kelvin)
    for i, sl in enumerate(o.material_slots):
        m = sl.material
        if m is None or not m.use_nodes:
            continue
        key = (m.name, round(strength, 3), kelvin)
        if key not in _EMIT_CACHE:
            mm = m.copy()
            mm.name = f"{m.name}.{tag}"
            b = _principled(mm.node_tree)
            if b is not None:
                _set(b, "Emission Color", (*col, 1))
                _set(b, "Emission Strength", strength)
                _set(b, "Base Color", (0.9, 0.88, 0.8, 1))
            _EMIT_CACHE[key] = mm
        sl.material = _EMIT_CACHE[key]


_EMIT_CACHE = {}
_NEW_LIGHTS = []


def _lamp(kind, loc, lm, kelvin, name, direction=None, cone_deg=None, radius=0.04, size=None):
    """kind: SPOT (cone_deg, direction), POINT, AREA (size = (x, y), direction)."""
    L = bpy.data.objects.new(name, bpy.data.lights.new(name, kind))
    d = L.data
    kelvin, lm = fit_light(kind.lower(), kelvin, lm)
    d.color = lamp_rgb(kelvin)
    if kind == "SPOT":
        omega = 2 * math.pi * (1 - math.cos(math.radians(cone_deg) / 2))
        d.energy = lm_to_w(lm * 4 * math.pi / omega) * GAIN
        d.spot_size, d.spot_blend, d.shadow_soft_size = math.radians(cone_deg), 0.55, radius
    elif kind == "POINT":
        d.energy, d.shadow_soft_size = lm_to_w(lm) * GAIN, radius
    else:
        d.shape = "RECTANGLE"
        d.size, d.size_y = size
        d.energy = lm_to_w(lm) * GAIN  # a Lambertian rectangle (spread 180): the same lumens
        d.spread = math.radians(180)
    L.location = loc
    if direction is not None:
        L.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(L)
    _NEW_LIGHTS.append(L)
    return L


_TOK = lambda pat: _re.compile(r"(?<![a-z0-9])(" + pat + r")(?![a-z0-9])", _re.I)
_RX_GLOBE = _TOK(r"globe|opal|opal_globe|glow_ball|orb")
_RX_PENDANT = _TOK(r"pendant|chandelier|hanging_light|hanging_lamp|loop_pendant|linear_pendant|light_bar|bar_light|linear_light")
_RX_STRIP = _TOK(r"led|led_strip|led_profile|cove|cove_light|strip_light|backlight|under_cabinet_led|under_cabinet_light|light_strip|profile_light|shelf_led|shelf_light|wall_wash|wallwash|uplight|light_slot|light_gap|shadow_gap_light|niche_light")
_RX_LAMP = _TOK(r"table_lamp|floor_lamp|lamp|reading_light|desk_lamp|bedside_lamp")
_RX_SCONCE = _TOK(r"sconce|wall_light|wall_lamp|wall_washer|picture_light")
_RX_SKIP = _re.compile(r"rod|cable|canopy|stem|wire|chain|base_|socket|switch|plug|glass_top|post", _re.I)


def build_fixtures():
    for o in [o for o in scene.objects if o.type == "LIGHT" and o.data.type in ("SPOT", "POINT") and o.name.split(".")[0] in ("Downlight", "Bulb")]:
        bpy.data.objects.remove(o)  # the set-up's rough stand-ins
    meshes = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    emitter_names = {m for m, v in emissive.items() if v}
    taken = []  # (kind, location) already given a light: a fixture is lit once
    pend = []
    for o in meshes:
        mats = [m.name for m in o.data.materials if m]
        lo, hi = _bbox(o)
        size = hi - lo
        centre = (lo + hi) / 2
        nm = o.name
        all_em = bool(mats) and all(m.split(".")[0] in emitter_names or emissive.get(m) for m in mats)
        if all_em and max(size.x, size.y) < 0.3 and size.z < 0.12:  # a downlight diffuser: a spot cone + the glowing face
            if LAMPS_ON:
                _lamp("SPOT", (centre.x, centre.y, lo.z - 0.012), 600 * 0.6, 3300, "Downlight", (0, 0, -1), 62, 0.03)
                _emit_material(o, 3300, lm_to_strength(600 * 0.4, max(size.x * size.y * 0.78, 1e-3)) * 0.5 + 6.0, "dl")
            else:
                _emit_material(o, 3000, 0.0, "dl_off")
            LIGHT_COUNT["downlight"] += 1
            taken.append(("downlight", centre))
        elif all_em and max(size.x, size.y, size.z) >= 0.3:  # a strip (cove, under-cabinet, backlight): the surface itself emits
            length = max(size.x, size.y, size.z)
            lm = 1200.0 * length
            _emit_material(o, 3300 if _re.search(r"bar|pendant|loop", nm, _re.I) else 1900, lm_to_strength(lm, _area(o)) * GAIN if LAMPS_ON else 0.0, "strip")  # pendant bars stay white; every wash and display LED is a warm 2700 K amber in the picture
            LIGHT_COUNT["strip"] += 1
            taken.append(("strip", centre))
        elif _RX_GLOBE.search(nm) and not _RX_SKIP.search(nm) and max(size.x, size.y, size.z) < 0.5:  # an opal globe: it glows itself and lights its surroundings
            if LAMPS_ON:
                _lamp("POINT", (centre.x, centre.y, centre.z), 250, 2700, "Globe", radius=max(0.03, 0.4 * max(size.x, size.y)))
                _emit_material(o, 1800, min(4.0, lm_to_strength(250 * 0.4, max(_area(o), 1e-3))), "globe")  # warm amber globes
            LIGHT_COUNT["pendant"] += 1
            taken.append(("pendant", centre))
        elif _RX_PENDANT.search(nm) and not _RX_SKIP.search(nm) and max(size.x, size.y) < 1.5:
            pend.append((o, lo, hi))
        elif _RX_STRIP.search(nm) and not _RX_SKIP.search(nm) and not all_em and max(size.x, size.y, size.z) >= 0.3 and sorted([size.x, size.y, size.z])[1] <= 0.25:  # a line, not a ceiling or panel that merely carries the word cove
            length = max(size.x, size.y, size.z)
            if LAMPS_ON:
                _emit_material(o, 1900, lm_to_strength(60.0 * length, _area(o)) * GAIN, "strip")
            LIGHT_COUNT["strip"] += 1
            taken.append(("strip", centre))
        elif _RX_SCONCE.search(nm) and not _RX_SKIP.search(nm) and max(size.x, size.y, size.z) < 0.8:
            if LAMPS_ON:
                _lamp("POINT", (centre.x, centre.y, centre.z), 300, 2700, "Sconce", radius=0.04)
                _emit_material(o, 2700, lm_to_strength(300 * 0.3, _area(o)), "sconce")
            LIGHT_COUNT["sconce"] += 1
            taken.append(("sconce", centre))
        elif (_RX_LAMP.search(nm) or ("shade" in nm.lower() and "pendant" not in nm.lower())) and not _RX_SKIP.search(nm) and max(size.x, size.y) < 0.8 and size.z < 1.0:
            if LAMPS_ON:
                _lamp("POINT", (centre.x, centre.y, centre.z), 600, 2700, "Lamp", radius=0.05)
                _emit_material(o, 1900, lm_to_strength(600 * 0.35, _area(o)), "shade")
            LIGHT_COUNT["lamp"] += 1
            taken.append(("lamp", centre))
    # pendants: the pieces of one fitting (drum, cap, rod) stand within 0.3 m of each other in plan; the light is under the drum
    pend.sort(key=lambda t: -(t[2].x - t[1].x) * (t[2].y - t[1].y))
    groups = []
    for o, lo, hi in pend:
        c = (lo + hi) / 2
        for g in groups:
            if (g["c"].x - c.x) ** 2 + (g["c"].y - c.y) ** 2 < 0.3 ** 2:
                g["lo"].z = min(g["lo"].z, lo.z)
                break
        else:
            groups.append({"c": c, "lo": lo.copy(), "w": max(hi.x - lo.x, hi.y - lo.y), "o": o})
    for g in groups:
        if g["w"] < 0.08:
            continue
        LIGHT_COUNT["pendant"] += 1
        if not LAMPS_ON:
            continue
        r = min(0.45 * g["w"], 0.3)
        z = g["lo"].z
        _lamp("POINT", (g["c"].x, g["c"].y, z - 0.03), 800 * 0.5, 2700, "Pendant", radius=0.05)
        if _re.search(r"loop|rod|bar|linear|cable", g["o"].name, _re.I) or g["w"] > 0.9:
            # rods, loops and light bars carry their own emissive bars: a drum's glowing shade / diffuser disc here made a 0.6 m white
            # oval on the ceiling (the disc sat at the lowest point of a rod group) and made matt black rods glow
            continue
        _emit_material(g["o"], 2700, lm_to_strength(800 * 0.3, _area(g["o"])), "pend")  # the shade glows
        # a glowing diffuser disc under the drum (what the camera sees and what lights the table)
        me = bpy.data.meshes.new("PendantDisc")
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=True, radius=r, segments=32, matrix=__import__("mathutils").Matrix.Translation((g["c"].x, g["c"].y, z - 0.004)) @ __import__("mathutils").Matrix.Rotation(math.pi, 4, "X"))
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("PendantDisc", me)
        mt = bpy.data.materials.new("PendantGlow")
        mt.use_nodes = True
        b = _principled(mt.node_tree)
        _set(b, "Emission Color", (*lamp_rgb(2700), 1))
        _set(b, "Emission Strength", lm_to_strength(800 * 0.5, math.pi * r * r) * GAIN)
        _set(b, "Base Color", (0.9, 0.85, 0.7, 1))
        me.materials.append(mt)
        scene.collection.objects.link(ob)
        ob.visible_shadow = False
    return LIGHT_COUNT


def _glow_bar(loc, sz, kelvin, lm):
    """A thin emissive bar (the LED profile) at loc; sz = (x, y) metres: the long side is the run."""
    import bmesh
    from mathutils import Matrix
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(loc) @ Matrix.Diagonal((sz[0], sz[1], 0.012, 1.0)))
    me = bpy.data.meshes.new("GlowBar")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("GlowBar", me)
    mt = bpy.data.materials.new("GlowBarMat")
    mt.use_nodes = True
    b = _principled(mt.node_tree)
    _set(b, "Base Color", (0.9, 0.85, 0.75, 1))
    _set(b, "Emission Color", (*lamp_rgb(kelvin), 1))
    _set(b, "Emission Strength", min(60.0, lm_to_strength(lm * 0.5, max(sz[0] * sz[1], 1e-4)) * GAIN))
    me.materials.append(mt)
    scene.collection.objects.link(ob)
    ob.visible_shadow = False


# fixtures the SketchUp side listed by type (Procedural light rig: its own names), when none was found by name
def add_rig_fixtures():
    n = 0
    for f in job.get("fixtures") or []:
        if not LAMPS_ON or str(f.get("fitting", "")).startswith("Window"):
            continue
        loc = Vector([v / 1000.0 for v in f["location_mm"]])
        if any((loc - c).length < 0.45 for _k, c in TAKEN_ALL):
            continue
        fit = str(f.get("fitting", ""))
        k = f.get("kelvin") or 2900
        if f["kind"] == "SPOT":
            _lamp("SPOT", loc, 600, k, "RigDownlight", (0, 0, -1), float(f.get("beam_deg", 80)), 0.03)
        elif f["kind"] == "POINT":
            _lamp("POINT", loc, 800 if "Pendant" in fit else 600 if "lamp" in fit.lower() else 150, k, "RigPoint", radius=max(0.02, float(f.get("radius_mm", 50)) / 1000))
        else:
            sz = [max(0.02, s / 1000.0) for s in f.get("size_mm", [20, 400])]
            length = max(sz)
            _lamp("AREA", loc, 1200 * length, k, "RigStrip", f.get("direction") or (0, 0, -1), size=(sz[0], sz[1]))
            _glow_bar(loc, sz, k, 1200 * length)  # the strip itself is seen as a hot line, not just its light
        n += 1
    return n


TAKEN_ALL = []
_GARMENT = _re.compile(r"shirt|jacket|knit|garment|hanger|folded|trouser|coat|towel", _re.I)


def wardrobe_fill():
    """Shelf LEDs are thin strips: a hung shirt or a folded stack in the middle of a smoked-glass wardrobe stays dark behind the glass.
    A soft warm 2700 K area light above the garments (not seen by the camera) lights them, so they read through the glass."""
    if not LAMPS_ON:
        return 0
    pts = []
    for o in scene.objects:
        if o.type == "MESH" and _GARMENT.search(o.name):
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    if len(pts) < 8:
        return 0
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    sx, sy = max(0.3, hi.x - lo.x), max(0.3, hi.y - lo.y)
    L = _lamp("AREA", ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z + 0.12), 60, 2700, "WardrobeFill", direction=(0, 0, -1), size=(sx, sy))
    L.visible_camera = False
    L.visible_glossy = False  # not seen as a white soft box in a mirror or a glass panel
    return 1


def room_fill():
    """The cove and lamp lights do not reach a bed, a rug and a floor several metres from them: those rendered near black (a third of the
    photo's brightness) while the ceiling was right. One large, soft, warm 2700 K panel just under the ceiling, over the middle of the
    room (not seen by the camera, no hard shadows), stands in for the room's many soft sources."""
    if not LAMPS_ON:
        return 0
    pts = []
    for o in scene.objects:
        if o.type == "MESH" and 1.0 < o.dimensions.length < 12.0 and not o.name.startswith(("PendantDisc", "GlowBar", "Backdrop")):
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    if len(pts) < 8:
        return 0
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    sx, sy = min(3.5, max(1.5, 0.55 * (hi.x - lo.x))), min(3.5, max(1.5, 0.55 * (hi.y - lo.y)))
    L = _lamp("AREA", ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z + 2.5), ROOM_FILL_LM, 3250, "RoomFill", direction=(0, 0, -1), size=(sx, sy))
    L.visible_camera = False
    L.visible_glossy = False  # not seen as a white soft box in a mirror or a glass panel
    return 1


ROOM_FILL_LM = float(LIGHT.get("room_fill_lm", 520000.0))


FIX = build_fixtures()


def add_fit_lights():
    """Round 8 light lever (photo match): fit file {"bed_light": {"at": [x, y, z] mm, "dir": [..], "size_mm": [sx, sy], "lm": lumens, "kelvin": K}} adds one soft rectangle light over the
    bed, so a dim bed zone is lifted by light, not by brightening the finishes (the colour fit then stays honest). Same key in vray_lights.rb."""
    for i, b in enumerate(FIT.get("bed_lights") or ([FIT["bed_light"]] if FIT.get("bed_light") else [])):
        sx, sy = (float(v) / 1000.0 for v in b.get("size_mm", [1600, 1600]))
        _lamp("AREA", tuple(float(v) / 1000.0 for v in b["at"]), float(b["lm"]), float(b.get("kelvin", 3000)), f"FitBedLight{i}", direction=b.get("dir", [0, 0, -1]), size=(sx, sy))


add_fit_lights()
ROOM_FILL = room_fill()
WARDROBE_FILL = wardrobe_fill()
for _o in scene.objects:
    if _o.type == "LIGHT" and _o.name.startswith(("Downlight", "Sconce", "Lamp", "Pendant")):
        TAKEN_ALL.append((_o.name, _o.location.copy()))
FIX["rig"] = add_rig_fixtures()
n_spot, n_bulb = FIX["downlight"], FIX["lamp"] + FIX["pendant"]
if not LAMPS_ON:  # lamps off: the diffusers stay dark (no emission from the set-up's LED material)
    for _m in bpy.data.materials:
        if _m.use_nodes and emissive.get(_m.name.split(".")[0]) or emissive.get(_m.name):
            _b = _principled(_m.node_tree)
            if _b is not None:
                _set(_b, "Emission Strength", 0.0)


# ---- the view from a window: a ring of garden trees and a hedge on the plot's edge (one mesh; nothing is downloaded) -------------------
def backdrop():
    import bmesh
    from mathutils import Matrix
    rng = np.random.RandomState(11)
    cx, cy = (hx0 + hx1) / 2, (hy0 + hy1) / 2
    r0 = max(hx1 - hx0, hy1 - hy0) / 2 + 11.0
    bm_t, bm_f, bm_h = bmesh.new(), bmesh.new(), bmesh.new()
    n = 0
    for k in range(46):
        a = 2 * math.pi * (k + rng.uniform(-0.35, 0.35)) / 46
        d = r0 + rng.uniform(0, 14) + (6 if rng.rand() < 0.4 else 0)
        x, y = cx + d * math.cos(a) * 1.15, cy + d * math.sin(a)
        h = rng.uniform(5.0, 9.5)
        bmesh.ops.create_cone(bm_t, cap_ends=True, segments=7, radius1=0.16, radius2=0.1, depth=h * 0.55, matrix=Matrix.Translation((x, y, low + h * 0.27)))
        for _ in range(5):
            rr = rng.uniform(1.8, 3.0) * (h / 7.0)
            m = Matrix.Translation((x + rng.uniform(-1.3, 1.3), y + rng.uniform(-1.3, 1.3), low + h * 0.62 + rng.uniform(-0.4, 1.8)))
            bmesh.ops.create_icosphere(bm_f, subdivisions=3, radius=rr, matrix=m)
        n += 1
    # a clipped hedge along the near edge, 1.4 m high
    for k in range(40):
        a = 2 * math.pi * k / 40
        x, y = cx + (r0 - 5.0) * math.cos(a) * 1.15, cy + (r0 - 5.0) * math.sin(a)
        bmesh.ops.create_icosphere(bm_h, subdivisions=2, radius=1.4, matrix=Matrix.Translation((x, y, low + 0.7)) @ Matrix.Diagonal((1.6, 1.6, 0.8, 1.0)))
    for bm_, nm_, col, rough in ((bm_t, "Trunks", (0.12, 0.08, 0.05), 0.9), (bm_f, "Foliage", (0.07, 0.16, 0.05), 0.8), (bm_h, "Hedge", (0.06, 0.15, 0.05), 0.8)):
        me = bpy.data.meshes.new(nm_)
        bm_.to_mesh(me)
        bm_.free()
        for p in me.polygons:
            p.use_smooth = nm_ != "Trunks"
        ob = bpy.data.objects.new("backdrop " + nm_, me)
        mt = bpy.data.materials.new(nm_)
        mt.use_nodes = True
        b = _principled(mt.node_tree)
        _set(b, "Roughness", rough)
        if nm_ != "Trunks":  # leaf colour varies: a noise through a dark-to-light green ramp
            co = mt.node_tree.nodes.new("ShaderNodeTexCoord")
            ns = mt.node_tree.nodes.new("ShaderNodeTexNoise")
            ns.inputs["Scale"].default_value, ns.inputs["Detail"].default_value = 2.2, 6.0
            rp = mt.node_tree.nodes.new("ShaderNodeValToRGB")
            rp.color_ramp.elements[0].color = (0.025, 0.07, 0.02, 1)
            rp.color_ramp.elements[1].color = (0.16, 0.30, 0.07, 1)
            mt.node_tree.links.new(co.outputs["Object"], ns.inputs["Vector"])
            mt.node_tree.links.new(ns.outputs["Fac"], rp.inputs["Fac"])
            mt.node_tree.links.new(rp.outputs["Color"], b.inputs["Base Color"])
        else:
            _set(b, "Base Color", (*col, 1))
        me.materials.append(mt)
        scene.collection.objects.link(ob)
        ob.visible_shadow = False  # the garden never shades the house (the sun patches are the point)
    return n


def ceiling_cap():
    """A room modelled without a ceiling shows the sky (and lights the room blue). When the camera stands inside the walls and nothing is above it,
    a flat warm-white ceiling is laid at the top of the walls for the picture only (the SketchUp model is not touched)."""
    cams = job.get("cameras") or []
    if not cams or job.get("type") in ("top", "panorama") or not LAMPS_ON:
        return 0
    import bmesh
    from mathutils import Matrix
    eye = Vector(cams[0]["eye"])
    walls = [o for o in scene.objects if o.type == "MESH" and not o.hide_render and _re.search(r"(^|[^a-z])walls?([^a-z]|$)", o.name, _re.I)]
    if not walls:
        return 0
    los, his = zip(*[_bbox(o) for o in walls])
    lo = Vector([min(v[i] for v in los) for i in range(3)])
    hi = Vector([max(v[i] for v in his) for i in range(3)])
    if not (lo.x < eye.x < hi.x and lo.y < eye.y < hi.y) and job.get("auto_interior"):
        eye = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, 1.3))  # the composed view stands inside the walls: probe the room centre
    if not (lo.x < eye.x < hi.x and lo.y < eye.y < hi.y) or hi.z < eye.z + 0.8:
        return 0
    dg_ = bpy.context.evaluated_depsgraph_get()  # a real ceiling exists when a big flat piece (not a rose or a rod) is hit overhead: nothing is added
    foot = (hi.x - lo.x) * (hi.y - lo.y)
    for fx_ in (0.2, 0.4, 0.6, 0.8):
        for fy_ in (0.2, 0.4, 0.6, 0.8):
            ok_, _l, _n, _i, ob_, _m = scene.ray_cast(dg_, Vector((lo.x + fx_ * (hi.x - lo.x), lo.y + fy_ * (hi.y - lo.y), 1.3)), Vector((0, 0, 1)))
            if ok_ and ob_ is not None:
                a_, b__ = _bbox(ob_)
                if (b__.x - a_.x) * (b__.y - a_.y) > 0.4 * foot and b__.z - a_.z < 0.6:
                    return 0
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z - 0.01)) @ Matrix.Diagonal((hi.x - lo.x, hi.y - lo.y, 0.02, 1.0)))
    me = bpy.data.meshes.new("CeilingCap")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("CeilingCap", me)
    mt = bpy.data.materials.new("CeilingCapMat")
    mt.use_nodes = True
    b_ = _principled(mt.node_tree)
    _set(b_, "Base Color", (0.88, 0.86, 0.82, 1))
    _set(b_, "Roughness", 0.9)
    me.materials.append(mt)
    scene.collection.objects.link(ob)
    return 1


CEILING_CAP = ceiling_cap()

BACKDROP = 0 if (job.get("type") == "top" or job.get("no_backdrop") or VIEW_ENV[0]) else backdrop()  # (the panorama already has the trees)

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
    if bool(job.get("final_quality")) or W * H >= 20_000_000:  # final quality: at least 256 samples (a clean base for the denoiser at 8K and up)
        job["samples"] = max(int(job["samples"]), int(job.get("final_samples") or 256))
    scene.cycles.samples = int(job["samples"])
    scene.cycles.use_denoising = bool(POST.get("denoise", True))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.008 if (bool(job.get("final_quality")) or W * H >= 20_000_000) else (0.02 if job["samples"] >= 128 else 0.04)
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
if LIGHT.get("view_transform"):
    scene.view_settings.view_transform = LIGHT["view_transform"]
if LIGHT.get("look"):
    scene.view_settings.look = LIGHT["look"]
print("VIEW", scene.view_settings.view_transform, "|", scene.view_settings.look,
      [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["look"].enum_items])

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


WARM_EVENING_PIN = None  # (a fixed number could not follow a changed model: see meter_clay)
CLAY_TARGET = 0.30
CLAY_OFFSET = 0.7  # calibrated on the reference bedroom: clay stops + offset = the exposure that gave the owner-approved material tones


def meter_clay(target_grey):
    """Meters the LIGHTS and the room, not the materials: every material is swapped for one mid-grey clay during the metering previews, so
    grading a finish darker or lighter no longer changes the exposure (auto metering re-brightened every grade). Returns the stops."""
    base = scene.view_settings.exposure
    clay = bpy.data.materials.new("_clay_meter")
    clay.use_nodes = True
    b = next((n for n in clay.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is not None:
        _set(b, "Base Color", (0.5, 0.5, 0.5, 1.0))
        _set(b, "Roughness", 0.8)
    scene.view_layers[0].material_override = clay
    try:
        step = meter(target_grey)
    finally:
        scene.view_layers[0].material_override = None
    scene.view_settings.exposure = base + step
    return step


def meter(target_grey):
    """A photographer's metering: quarter-size previews, then the exposure that puts the median on a mid grey. A night room needs
    many stops more than a day room (the lamps are 1/1000 of the sun), so the range is wide and the steps repeat."""
    step = 0.0
    saved = (scene.render.resolution_percentage, getattr(scene.cycles, "samples", 0))
    lo_r, hi_r = -6.0, 13.0
    for _ in range(2 if FAST else 4):
        scene.render.resolution_percentage = 25
        if engine == "CYCLES":
            scene.cycles.samples = 24
        p = f"{job['base']}.studio_meter.png"
        scene.render.filepath = p
        scene.render.use_border = False
        bpy.ops.render.render(write_still=True)
        g = read_png(p).astype(np.float32) / 255.0
        os.remove(p)
        m = float(np.percentile(g @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32), METER_PCT))
        d = max(lo_r - step, min(hi_r - step, 1.4 * math.log2(target_grey / max(m, 1e-3))))
        if abs(m - target_grey) < 0.025 and abs(d) < 0.25:
            break
        scene.view_settings.exposure += d
        step += d
    scene.render.resolution_percentage = saved[0]
    if engine == "CYCLES":
        scene.cycles.samples = saved[1]
    return step


def set_night_view():
    """Night: what a window shows is set against the exposure the room was metered to (the sky must not light the room)."""
    if NIGHT_VIEW is not None:
        NIGHT_VIEW.inputs["Strength"].default_value = 0.5 * SKY_MULT / (2.0 ** scene.view_settings.exposure)


# ---- tiles: a picture too big for one buffer is rendered in overlapping tiles and stitched with a feathered blend ----------------
def vram_free_mb():
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        return float(r.stdout.strip().splitlines()[0])
    except Exception:
        return 8000.0


def plan_tiles():
    """(rows, cols, pad, tile_mp). A tile is sized by the memory left on the card: the scene itself (about 3 GB with the
    textures) stays resident, the rest is render buffers, denoise guides and the denoiser (about 250 MB per megapixel)."""
    px = W * H
    free = vram_free_mb()
    budget = float(job.get("tile_mp") or max(4.0, min(40.0, (free - 3000.0) / 250.0))) * 1e6
    if engine != "CYCLES" and not job.get("tile_mp"):
        budget = 60e6
    n = max(int(job.get("bands", 1)) if not job.get("tile_mp") else 1, math.ceil(px / budget))
    if n <= 1:
        return 1, 1, 0, budget / 1e6
    cols = max(1, min(n, int(round(math.sqrt(n * W / H)))))
    rows = math.ceil(n / cols)
    return rows, cols, int(job.get("tile_pad", 64)), budget / 1e6


def unique_path(p):
    """Never overwrite: an existing file keeps its name, the new one gets _2, _3 ..."""
    if not os.path.exists(p) or job.get("overwrite"):
        return p
    stem, ext = os.path.splitext(p)
    k = 2
    while os.path.exists(f"{stem}_{k}{ext}"):
        k += 1
    return f"{stem}_{k}{ext}"


def _save_render_as(path, fmt, depth, mode="RGBA", codec="ZIP", multilayer=False):
    img = bpy.data.images.get("Render Result")
    if img is None:
        return False
    st = scene.render.image_settings
    old = (getattr(st, "media_type", None), st.file_format, st.color_depth, st.color_mode)
    try:
        if hasattr(st, "media_type"):  # Blender 5: a multilayer EXR is a media type, not a file format
            st.media_type = "MULTI_LAYER_IMAGE" if multilayer else "IMAGE"
        st.file_format, st.color_depth, st.color_mode = fmt, depth, mode
        try:
            st.exr_codec = codec
        except (AttributeError, TypeError):
            pass
        os.makedirs(os.path.dirname(path), exist_ok=True)
        img.save_render(path, scene=scene)
        return True
    except Exception as e:  # noqa: BLE001
        result.setdefault("extra_errors", []).append(f"{os.path.basename(path)}: {e}")
        return False
    finally:
        if old[0] is not None:
            st.media_type = old[0]
        st.file_format, st.color_depth, st.color_mode = old[1:]


PASSES = [p for p in (job.get("passes") or [])]
EXTRA_FILES = []
OUT_STEM = os.path.splitext(job["output"])[0]


result = {}
PASS_NODE = None
PASS_SOCKETS = {"depth": ["Depth"], "normal": ["Normal"], "object_index": ["Object Index", "IndexOB"], "material_index": ["Material Index", "IndexMA"],
                "denoise_albedo": ["Denoising Albedo"], "denoise_normal": ["Denoising Normal"]}


def setup_passes():
    """Passes on request: a compositor File Output (multilayer EXR) beside the picture. The picture itself still comes from Composite."""
    global PASS_NODE
    if not PASSES or engine != "CYCLES":
        return
    vl = scene.view_layers[0]
    if "depth" in PASSES:
        vl.use_pass_z = True
    if "normal" in PASSES:
        vl.use_pass_normal = True
    if "object_index" in PASSES:
        vl.use_pass_object_index = True
        for i, o in enumerate(scene.objects):
            o.pass_index = i + 1
    if "material_index" in PASSES:
        vl.use_pass_material_index = True
        for i, m in enumerate(bpy.data.materials):
            m.pass_index = i + 1
    if "denoise_albedo" in PASSES or "denoise_normal" in PASSES:
        vl.cycles.denoising_store_passes = True
    ng = bpy.data.node_groups.new("StudioPasses", "CompositorNodeTree")
    scene.compositing_node_group = ng
    rl = ng.nodes.new("CompositorNodeRLayers")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")  # (Blender 5: the group's output is the picture)
    comp = ng.nodes.new("NodeGroupOutput")
    ng.links.new(rl.outputs["Image"], comp.inputs[0])
    fo = ng.nodes.new("CompositorNodeOutputFile")
    fo.format.media_type = "MULTI_LAYER_IMAGE"
    fo.format.file_format = "OPEN_EXR_MULTILAYER"
    fo.format.color_depth = "16"
    linked = []
    for p in PASSES:
        for nm in PASS_SOCKETS.get(p, []):
            if nm in rl.outputs:
                fo.file_output_items.new("RGBA", p)
                ng.links.new(rl.outputs[nm], fo.inputs[p])
                linked.append(p)
                break
    result["passes_linked"] = linked
    PASS_NODE = fo


def pass_target(tag):
    if PASS_NODE is None:
        return
    d = f"{OUT_STEM}_passes"
    os.makedirs(d, exist_ok=True)
    PASS_NODE.directory = d
    PASS_NODE.file_name = (tag + "_") if tag else "passes_"


def collect_passes():
    if PASS_NODE is None:
        return
    d = f"{OUT_STEM}_passes"
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            EXTRA_FILES.append(os.path.join(d, fn))


def save_extras(tag):
    """After a render: the linear EXR intermediate, beside the picture (the passes are written by the compositor during the render)."""
    if job.get("exr"):
        p = f"{OUT_STEM}_exr/{tag}.exr" if tag else f"{OUT_STEM}.exr"
        if _save_render_as(p, "OPEN_EXR", "16"):
            EXTRA_FILES.append(p)


def seam_check(img, xs, ys):
    """How much a tile seam shows: the change across the seam line against the change one row (column) either side of it, the
    worst seam of the picture. About 1 is no seam; the picture's own edges and fine detail move it little (they are on both sides)."""
    L = lambda a: a[..., :3].astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    worst, n = 0.0, 0
    for y in ys[1:-1]:
        if 8 < y < H - 8:
            band = L(img[y - 6:y + 6:1, ::max(1, W // 4096)])
            d = np.abs(np.diff(band, axis=0)).mean(axis=1)  # change between consecutive rows, 11 values; the seam is index 5
            ref = (d[:4].sum() + d[7:].sum()) / 7.0
            worst, n = max(worst, float(d[5] / max(ref, 1e-3))), n + 1
    for x in xs[1:-1]:
        if 8 < x < W - 8:
            band = L(img[::max(1, H // 4096), x - 6:x + 6])
            d = np.abs(np.diff(band, axis=1)).mean(axis=0)
            ref = (d[:4].sum() + d[7:].sum()) / 7.0
            worst, n = max(worst, float(d[5] / max(ref, 1e-3))), n + 1
    return round(worst, 2), n


def render_region(tag):
    """A test crop of a big picture: only the pixels of job["region"] = [x0, y0, x1, y1] (full-size frame) are rendered, in tiles that fit the
    card, and returned in a frame of zeros the size of the picture (so post and size checks stay as they are); the writer crops it."""
    x0, y0, x1, y1 = (int(v) for v in job["region"])
    out = np.zeros((H, W, 3), dtype=np.uint8)
    tile = int(job.get("region_tile") or 4096)
    tmp = f"{job['base']}.studio_{tag}_reg.png"
    t0 = time.time()
    for ty in range(y0, y1, tile):
        for tx in range(x0, x1, tile):
            ex1, ey1 = min(tx + tile, x1), min(ty + tile, y1)
            ex0, ey0 = max(0, tx - 48), max(0, ty - 48)
            ex1p, ey1p = min(W, ex1 + 48), min(H, ey1 + 48)
            scene.render.use_border, scene.render.use_crop_to_border = True, True
            scene.render.border_min_x, scene.render.border_max_x = ex0 / W, ex1p / W
            scene.render.border_min_y, scene.render.border_max_y = (H - ey1p) / H, (H - ey0) / H
            scene.render.filepath = tmp
            progress("rendering", 0, 1)
            bpy.ops.render.render(write_still=True)
            b = read_png(tmp)
            h_, w_ = min(b.shape[0], ey1p - ey0), min(b.shape[1], ex1p - ex0)
            cx0, cy0 = tx - ex0, ty - ey0
            ww, hh = min(ex1 - tx, w_ - cx0), min(ey1 - ty, h_ - cy0)
            out[ty:ty + hh, tx:tx + ww] = b[cy0:cy0 + hh, cx0:cx0 + ww]
            del b
    scene.render.use_border = False
    if os.path.exists(tmp):
        os.remove(tmp)
    result["tiles"] = {"region": [x0, y0, x1, y1], "tile": tile, "seconds": round(time.time() - t0, 1), "vram_free_mb": round(vram_free_mb())}
    return out


def render_tiles(tag):
    if job.get("region"):
        return render_region(tag)
    rows, cols, pad, tile_mp = plan_tiles()
    xs = [W * c // cols for c in range(cols + 1)]
    ys = [H * r // rows for r in range(rows + 1)]
    out = np.zeros((H, W, 3), dtype=np.uint8)
    tmp = f"{job['base']}.studio_{tag}.png"
    f = pad // 2
    total = rows * cols
    t0 = time.time()
    for r in range(rows):
        for c in range(cols):
            i = r * cols + c
            x0, x1, y0, y1 = xs[c], xs[c + 1], ys[r], ys[r + 1]
            ex0, ex1, ey0, ey1 = max(0, x0 - pad), min(W, x1 + pad), max(0, y0 - pad), min(H, y1 + pad)
            if total > 1:
                scene.render.use_border, scene.render.use_crop_to_border = True, True
                scene.render.border_min_x, scene.render.border_max_x = ex0 / W, ex1 / W
                scene.render.border_min_y, scene.render.border_max_y = (H - ey1) / H, (H - ey0) / H
            else:
                scene.render.use_border = False
            scene.render.filepath = tmp
            pass_target(f"tile_r{r}_c{c}" if total > 1 else "")
            progress("rendering", i, total, band=i + 1, bands=total, tile=[r, c], tile_mp=round(tile_mp, 1))
            bpy.ops.render.render(write_still=True)
            b = read_png(tmp)
            eh, ew = ey1 - ey0, ex1 - ex0
            if b.shape[0] != eh or b.shape[1] != ew:  # the border rounds to a pixel more or less
                if abs(b.shape[0] - eh) <= 3 and abs(b.shape[1] - ew) <= 3:
                    b = b[:eh, :ew]
                    if b.shape[0] < eh:
                        b = np.concatenate([b, np.repeat(b[-1:], eh - b.shape[0], axis=0)])
                    if b.shape[1] < ew:
                        b = np.concatenate([b, np.repeat(b[:, -1:], ew - b.shape[1], axis=1)], axis=1)
                else:
                    raise SystemExit(f"tile {r},{c} came out {b.shape[1]}x{b.shape[0]}, wanted {ew}x{eh}")
            save_extras(f"tile_r{r}_c{c}" if total > 1 else "")
            px0, px1 = (x0 - f if c > 0 else 0), (min(W, x1 + f) if c < cols - 1 else W)
            py0, py1 = (y0 - f if r > 0 else 0), (min(H, y1 + f) if r < rows - 1 else H)
            src = b[py0 - ey0:py1 - ey0, px0 - ex0:px1 - ex0]
            if (c > 0 or r > 0) and total > 1:
                w = np.ones((py1 - py0, px1 - px0), dtype=np.float32)
                if c > 0:
                    w *= np.clip((np.arange(px0, px1, dtype=np.float32) - (x0 - f)) / max(2 * f, 1), 0, 1)[None, :]
                if r > 0:
                    w *= np.clip((np.arange(py0, py1, dtype=np.float32) - (y0 - f)) / max(2 * f, 1), 0, 1)[:, None]
                for y in range(0, src.shape[0], 512):  # row blocks: a 40 MP tile is never converted whole
                    hb = min(512, src.shape[0] - y)
                    dst = out[py0 + y:py0 + y + hb, px0:px1].astype(np.float32)
                    ww = w[y:y + hb, :, None]
                    out[py0 + y:py0 + y + hb, px0:px1] = (dst * (1 - ww) + src[y:y + hb].astype(np.float32) * ww + 0.5).astype(np.uint8)
            else:
                out[py0:py1, px0:px1] = src
            del b, src
    scene.render.use_border = False
    if os.path.exists(tmp):
        os.remove(tmp)
    result["tiles"] = {"rows": rows, "cols": cols, "pad": pad, "tile_mp": round(tile_mp, 1), "vram_free_mb": round(vram_free_mb()), "seconds": round(time.time() - t0, 1)}
    if total > 1:
        worst, n = seam_check(out, xs, ys)
        result["tiles"]["seam_ratio"], result["tiles"]["seams"] = worst, n
        result["tiles"]["seam_ok"] = worst < 1.6
    return out


render_bands = lambda tag, bands: render_tiles(tag)  # (the name the older code used)


# ---- fast cycles (frame sequences): fewer bounces, persistent data, no bevel nodes -------------------------------------------------
FAST = engine == "CYCLES" and (bool(job.get("fast")) or (job["type"] in ("video", "walkthrough") and int(job["samples"]) <= 32))


def strip_bevel():
    n = 0
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        nt = m.node_tree
        for b in [x for x in nt.nodes if x.type == "BEVEL"]:
            src = b.inputs["Normal"].links[0].from_socket if b.inputs["Normal"].is_linked else None
            for lk in list(b.outputs["Normal"].links):
                to = lk.to_socket
                nt.links.remove(lk)
                if src is not None:
                    nt.links.new(src, to)
            nt.nodes.remove(b)
            n += 1
    return n


if FAST:
    sc = scene.cycles
    for _k, _v in (("max_bounces", 6), ("diffuse_bounces", 3), ("glossy_bounces", 3), ("transmission_bounces", 6), ("transparent_max_bounces", 10),
                   ("adaptive_threshold", 0.07), ("denoising_prefilter", "FAST"), ("sample_clamp_indirect", 6.0), ("denoising_quality", "BALANCED")):
        try:
            setattr(sc, _k, _v)
        except (AttributeError, TypeError):
            pass
    scene.render.use_persistent_data = True
    scene.render.image_settings.compression = 5
    result_fast_bevel = strip_bevel()
    POST["bloom"] = 0 if POST.get("bloom_fast") is None else POST["bloom_fast"]  # a frame sequence skips the bloom pass
    if not USER_POST.get("contrast"):
        POST["contrast"] = 0  # (the preset S curve is a per-frame pass; a fast frame skips it unless asked)
setup_passes()


# ---- the camera path: [{eye, target, fov | lens, t}] resampled to the frame rate ---------------------------------------------------
def vfov_of(f, default_v):
    """Vertical field of view in degrees from a path point: fov (horizontal, degrees) or lens (mm on a 36 mm wide film)."""
    if f.get("lens"):
        h = 2 * math.atan(18.0 / float(f["lens"]))
    elif f.get("fov"):
        h = math.radians(float(f["fov"]))
    else:
        return default_v
    return math.degrees(2 * math.atan(math.tan(h / 2) * H / W))


def resample_path(frames):
    """Keyframes with a time t (seconds) become one point per frame at job fps over job duration_s; plain frame lists pass through."""
    fps, dur = job.get("fps"), job.get("duration_s")
    if not (fps and dur and len(frames) >= 2 and all("t" in f for f in frames)):
        return frames
    kf = sorted(frames, key=lambda f: f["t"])
    n = max(2, int(round(fps * dur)))
    t0, t1 = kf[0]["t"], kf[-1]["t"]
    out = []
    for i in range(n):
        t = t0 + (t1 - t0) * i / (n - 1)
        j = max(0, min(len(kf) - 2, next((k for k in range(len(kf) - 1) if kf[k]["t"] <= t <= kf[k + 1]["t"]), len(kf) - 2)))
        a, b = kf[j], kf[j + 1]
        u = 0.0 if b["t"] == a["t"] else min(1.0, max(0.0, (t - a["t"]) / (b["t"] - a["t"])))
        lerp = lambda p, q: [p[k] + (q[k] - p[k]) * u for k in range(3)]
        d = {"eye": lerp(a["eye"], b["eye"]), "target": lerp(a["target"], b["target"]), "t": t}
        for k in ("fov", "lens"):
            if k in a and k in b:
                d[k] = a[k] + (b[k] - a[k]) * u
        out.append(d)
    return out


def paused():
    ctl = job.get("control")
    if not ctl or not os.path.exists(ctl):
        return False
    try:
        return open(ctl, encoding="utf-8").read().strip().lower().startswith("pause")
    except OSError:
        return False


# ---- the job ------------------------------------------------------------------------------------------------------------
cams = job["cameras"]
bands = int(job.get("bands", 1))
result.update({"device": device, "engine": scene.render.engine, "engine_name": "ARCHITECT AI Render", "materials": MAT_UPGRADES, "textures_laid": TEX_LAID, "plank_floors": PLANK_FLOORS, "hidden_reflections": _HIDDEN_REFL[:12], "n_hidden_reflections": len(_HIDDEN_REFL), "mirrors_fixed": MIRRORS_FIXED, "final_quality": FINAL, "final_detail": FINAL_DETAIL, "toned": TONED, "quilted": QUILTED, "room_fill": ROOM_FILL, "room_fill_lm": ROOM_FILL_LM, "scale": SCALE, "gain": GAIN, "swirl": SWIRL, "tint_norm": TINT_NORM, "fab_height": FAB_HEIGHT, "fab_dir": str(_BUMP_DIR), "fab_names": [m.name for m in bpy.data.materials if m.users and any(t.type == "TEX_IMAGE" for t in m.node_tree.nodes)][:40] if False else [(m.name, [t.image.name for t in m.node_tree.nodes if t.type == "TEX_IMAGE" and t.image]) for m in bpy.data.materials if m.users and m.use_nodes and _re.search(r"bolster|coverlet|throw|velvet", m.name, _re.I)], "wardrobe_fill": WARDROBE_FILL, "rugs": RUGS, "plank_dir": _PLANK_DIR, "samples": job["samples"], "bands": bands,
          "lights": {"spots": n_spot, "bulbs": n_bulb, "portals": n_portal, "fixtures": FIX, "lamps_on": LAMPS_ON, "ceiling_cap": CEILING_CAP}, "sun_aim": SUN_AIM, "window_nd": WINDOW_ND, "fast": FAST,
          "backdrop_trees": BACKDROP, "passes": PASSES})
def pick_hero(hero, aspect):
    """The first planned view that passes a ray test on the real geometry: a 12 x 8 grid of rays from the eye; reject when more than 15 % hit
    something nearer than 1.2 m, when the hero piece is cut by the frame or covers under 10 % of it, or when floor / ceiling do not both show."""
    dg = bpy.context.evaluated_depsgraph_get()
    scored = []
    cands_ = list(hero["candidates"])
    sec_pts = []  # the room's other big pieces that make the picture (a wardrobe wall): a view that shows one is preferred
    if hero.get("boxes"):
        for o_ in scene.objects:
            if o_.type == "MESH" and not o_.hide_render and _re.search(r"wardrobe", o_.name, _re.I):
                a_, b_ = _bbox(o_)
                if (b_.x - a_.x) * (b_.y - a_.y) * (b_.z - a_.z) > 0.8:
                    sec_pts.append((a_ + b_) / 2)
    if hero.get("boxes"):  # a ring of eye-level views around the hero piece (the planner's own often stand along one wall): the ray test keeps those inside the room
        bx = hero["boxes"][0]
        cx_, cy_ = (bx["lo"][0] + bx["hi"][0]) / 2000.0, (bx["lo"][1] + bx["hi"][1]) / 2000.0
        for hf_ in ((62.0, 76.0) if aspect < 1.0 else (74.0, 90.0)):
          for rr in (3.0, 3.8, 4.6):
            for k_ in range(24):
                an = math.radians(k_ * 15.0)
                ex, ey = cx_ + rr * math.cos(an), cy_ + rr * math.sin(an)
                yw = math.degrees(math.atan2(cy_ - ey, cx_ - ex))
                cands_.append({"eye": [round(ex * 1000), round(ey * 1000), 1300], "target": [round(cx_ * 1000), round(cy_ * 1000), 1100], "focal_mm": round(18.0 / math.tan(math.radians(hf_) / 2), 1),
                               "hfov": hf_, "yaw_deg": round(yw, 2), "pitch_deg": -2.0, "two_point": True})
    for c in cands_:
        eye = Vector([v / 1000.0 for v in c["eye"]])
        yaw, pitch, hf = math.radians(c["yaw_deg"]), math.radians(c["pitch_deg"]), math.radians(c["hfov"])
        vf = 2 * math.atan(math.tan(hf / 2) / aspect)
        fwd, right = Vector((math.cos(yaw), math.sin(yaw), 0)), Vector((math.sin(yaw), -math.cos(yaw), 0))
        near = top_ok = bot_ok = 0
        for iy in range(8):
            for ix in range(12):
                u, v = (ix + 0.5) / 6.0 - 1.0, 1.0 - (iy + 0.5) / 4.0
                d = (fwd + right * (u * math.tan(hf / 2)) + Vector((0, 0, 1)) * (v * math.tan(vf / 2) + math.tan(pitch))).normalized()
                ok, loc, nrm, _i, _o, _m = scene.ray_cast(dg, eye, d, distance=60.0)
                dist = (loc - eye).length if ok else 60.0
                near += dist < 1.2
                if iy == 0 and ok and nrm.z < -0.5:
                    top_ok += 1
                if iy == 7 and ok and nrm.z > 0.5:
                    bot_ok += 1
        nf = near / 96.0
        cover, cut = 0.0, False
        for b in hero.get("boxes") or []:
            lo, hi = [x / 1000.0 for x in b["lo"]], [x / 1000.0 for x in b["hi"]]
            pr = []
            for x in (lo[0], hi[0]):
                for y in (lo[1], hi[1]):
                    r_ = Vector((x - eye.x, y - eye.y, hi[2] - eye.z))
                    f_ = r_.dot(fwd)
                    if f_ < 0.08:
                        cut = True
                        continue
                    pr.append((r_.dot(right) / f_ / math.tan(hf / 2), (r_.z / f_ - math.tan(pitch)) / math.tan(vf / 2)))
            if pr:
                if any(abs(q[0]) > 0.97 or abs(q[1]) > 0.97 for q in pr):
                    cut = True
                cover = max(cover, (max(q[0] for q in pr) - min(q[0] for q in pr)) * 0.5 * (max(abs(q[1]) for q in pr) + 0.25) * 0.5)
        ang_, dist_h = 40.0, 0.0
        if hero.get("boxes"):  # the angle between the view and the hero's long axis (a bed seen three-quarter, about 40 degrees) and the distance to it
            b0 = hero["boxes"][0]
            dx_, dy_ = (b0["hi"][0] - b0["lo"][0]), (b0["hi"][1] - b0["lo"][1])
            ax_ = Vector((1, 0, 0)) if dx_ >= dy_ else Vector((0, 1, 0))
            ang_ = math.degrees(math.acos(min(1.0, abs(fwd.dot(ax_)))))
            dist_h = math.hypot((b0["lo"][0] + b0["hi"][0]) / 2000.0 - eye.x, (b0["lo"][1] + b0["hi"][1]) / 2000.0 - eye.y)
        sec_in = 0
        for sp_ in sec_pts[:1]:
            r2_ = sp_ - eye
            f2_ = r2_.dot(fwd)
            if f2_ > 0.3 and abs(r2_.dot(right) / f2_ / math.tan(hf / 2)) < 0.9:
                sec_in = 1
        passed = nf <= 0.15 and not cut and (cover >= 0.10 or not hero.get("boxes")) and top_ok >= 3 and bot_ok >= 3
        scored.append((passed, -(nf * 3.0 + (1.0 if cut else 0.0) + (0.0 if top_ok >= 3 and bot_ok >= 3 else 0.5)), c, {"near": round(nf, 2), "cut": cut, "cover": round(cover, 2), "ang": round(ang_, 1), "sec": sec_in, "dist": round(dist_h, 2), "ceil_rays": top_ok, "floor_rays": bot_ok}))
        if passed and hero.get("boxes") is None:
            return c, scored[-1][3], True, len(scored)
    ok_ = [t for t in scored if t[0]]
    if ok_:  # of the views that pass, the one that shows the hero piece biggest and whole (a bed about half the frame width), not just the first
        top = max(ok_, key=lambda t: min(t[3]["cover"], 0.18) - 0.5 * t[3]["near"] - 0.35 * abs(t[3]["ang"] - 40.0) / 90.0 - 0.10 * max(0.0, 4.2 - t[3]["dist"]) - 0.05 * max(0.0, t[3]["dist"] - 5.2) + 0.12 * t[3]["sec"])
        return top[2], top[3], True, len(scored)
    best = max(scored, key=lambda t: t[1])
    return best[2], best[3], False, len(scored)


def auto_hero():
    """No room records (a model that is not an AI house): the room is the walls' footprint, the hero piece the bed (else the largest soft piece);
    candidate views stand 0.35 m inside each corner and edge middle, eye 1.3 m, looking at the hero; pick_hero ray-tests them on the real geometry."""
    walls = [o for o in scene.objects if o.type == "MESH" and not o.hide_render and _re.search(r"(^|[^a-z])walls?([^a-z]|$)", o.name, _re.I)]
    if not walls:
        return None
    los, his = zip(*[_bbox(o) for o in walls])
    lo = Vector([min(v[i] for v in los) for i in range(3)])
    hi = Vector([max(v[i] for v in his) for i in range(3)])
    pieces = []
    for o in scene.objects:
        if o.type != "MESH" or o.hide_render:
            continue
        a, b = _bbox(o)
        if lo.x - 0.2 < a.x and b.x < hi.x + 0.2 and lo.y - 0.2 < a.y and b.y < hi.y + 0.2 and b.z < 2.0 and (b.x - a.x) * (b.y - a.y) > 0.25:
            pieces.append((o, a, b))
    bed = [t for t in pieces if _re.search(r"(^|[^a-z])bed([^a-z]|$)|bed_", t[0].name, _re.I) and (t[2].x - t[1].x) * (t[2].y - t[1].y) > 1.2]
    hero = bed or [t for t in pieces if _re.search(r"sofa|couch|dining|table", t[0].name, _re.I)]
    if not hero:
        return None
    ha = Vector([min(t[1][i] for t in hero) for i in range(3)])
    hb = Vector([max(t[2][i] for t in hero) for i in range(3)])
    centre = (ha + hb) / 2
    inset = 0.35
    pts = []
    xs, ys = (lo.x + inset, (lo.x + hi.x) / 2, hi.x - inset), (lo.y + inset, (lo.y + hi.y) / 2, hi.y - inset)
    for x in xs:
        for y in ys:
            if (x, y) == (xs[1], ys[1]):
                continue
            pts.append((x, y))
    cands = []
    for x, y in pts:
        d = math.hypot(centre.x - x, centre.y - y)
        if d < 2.2 or d > 7.5:
            continue
        yaw = math.degrees(math.atan2(centre.y - y, centre.x - x))
        corner = (x in (xs[0], xs[2])) and (y in (ys[0], ys[2]))
        for hf in (60.0, 70.0):
            cands.append((abs(d - 3.8) + (0.0 if corner else 0.8) + (0.0 if hf == 60.0 else 0.2), {
                "eye": [round(x * 1000), round(y * 1000), 1300], "target": [round(centre.x * 1000), round(centre.y * 1000), 1100], "focal_mm": round(18.0 / math.tan(math.radians(hf) / 2), 1),
                "hfov": hf, "yaw_deg": round(yaw, 2), "pitch_deg": 0.0, "two_point": True}))
    if not cands:
        return None
    cands.sort(key=lambda t: t[0])
    return {"candidates": [c for _s, c in cands], "boxes": [{"lo": [round(v * 1000) for v in ha], "hi": [round(v * 1000) for v in hb]}]}


if job.get("auto_interior") and not job.get("hero") and job["type"] == "photo":
    _ci = Vector(cams[0]["eye"])
    _walls = [o for o in scene.objects if o.type == "MESH" and _re.search(r"(^|[^a-z])walls?([^a-z]|$)", o.name, _re.I)]
    _inside = False
    if _walls:
        _bs = [_bbox(o) for o in _walls]
        _inside = min(a.x for a, b in _bs) < _ci.x < max(b.x for a, b in _bs) and min(a.y for a, b in _bs) < _ci.y < max(b.y for a, b in _bs) and _ci.z < max(b.z for a, b in _bs)
    if not _inside:  # the SketchUp view is outside the room (an aerial view): compose a view inside it
        job["hero"] = auto_hero()
        result["auto_interior"] = bool(job["hero"])

HERO_PICK = None
if job.get("hero") and job.get("hero", {}).get("candidates") and job["type"] == "photo":
    _hc, _hinfo, _hok, _hn = pick_hero(job["hero"], float(W) / float(H))
    _vf = 2 * math.atan(math.tan(math.radians(_hc["hfov"]) / 2) / (float(W) / float(H)))
    cams[0].update({"eye": [v / 1000.0 for v in _hc["eye"]], "target": [v / 1000.0 for v in _hc["target"]], "fov": math.degrees(_vf)})
    job["two_point"] = True
    HERO_PICK = {"passed": _hok, "tried": _hn, "view": {k: _hc[k] for k in ("eye", "target", "focal_mm", "yaw_deg", "pitch_deg")}, **_hinfo}
    result["hero_pick"] = HERO_PICK
cam = make_camera(cams[0])
two = bool(job.get("two_point"))

def wb_in_view():
    """White balance as the view transform's curve white level: no post pass, so a frame costs the render alone."""
    if not POST.get("white_balance_k"):
        return False
    lin_ = lambda v: np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    m = lin_(kel(6500.0)) / lin_(kel(float(POST["white_balance_k"])))
    m = m / (0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2])
    vs = scene.view_settings
    vs.use_curve_mapping = True
    vs.curve_mapping.white_level = (1.0 / m[0], 1.0 / m[1], 1.0 / m[2])
    vs.curve_mapping.update()
    return True


if job["type"] in ("video", "walkthrough"):
    frames = resample_path(job["frames"])  # [{eye, target, fov?, lens?}] metres
    os.makedirs(job["frames_dir"], exist_ok=True)
    mid = frames[len(frames) // 2]
    aim(cam, mid["eye"], mid["target"], two)
    n = len(frames)
    marker = os.path.join(job["frames_dir"], "frames_done.txt")
    done_n = 0
    if job.get("resume") and os.path.exists(marker):
        try:
            done_n = int(open(marker).read().strip())
        except ValueError:
            done_n = 0
        while done_n > 0 and not os.path.exists(os.path.join(job["frames_dir"], f"frame_{done_n:05d}.png")):
            done_n -= 1  # a frame the marker names is gone: start again from the last one that is there
    progress("metering", 0, 1)
    fixed = LIGHT.get("exposure_fixed")
    resumed_exposure = LIGHT.get("exposure_resume") is not None
    if resumed_exposure:
        scene.view_settings.exposure = float(LIGHT["exposure_resume"])  # resume: the total the first run metered (post exposure included)
        step = float(LIGHT["exposure_resume"])
    elif not fixed:
        step = meter(METER)
    else:
        step = 0.0
    if not resumed_exposure:
        scene.view_settings.exposure += float(POST.get("exposure", 0.0))
    set_night_view()
    result["metered_stops"] = round(step, 2)
    result["exposure_total"] = round(scene.view_settings.exposure, 3)
    in_view = FAST and wb_in_view()  # fast frames: the white balance rides the view transform
    need_post = bool(POST.get("contrast")) or bool(POST.get("bloom")) or (bool(POST.get("white_balance_k")) and not in_view)
    result["post_flags"] = {"in_view": in_view, "need_post": need_post, "post": {k: POST.get(k) for k in ("white_balance_k", "contrast", "bloom")}}
    if in_view:
        POST["white_balance_k"] = 0  # (already in the render)
    default_v = float(cams[0]["fov"])
    sh = cam.data.sensor_height
    for i, f in enumerate(frames):  # the whole path as camera keyframes: one animation render keeps the scene loaded between frames
        aim(cam, f["eye"], f["target"], two)
        cam.data.lens = sh / (2.0 * math.tan(math.radians(vfov_of(f, default_v)) / 2.0))
        cam.keyframe_insert("location", frame=i + 1)
        cam.keyframe_insert("rotation_euler", frame=i + 1)
        cam.data.keyframe_insert("lens", frame=i + 1)
    scene.render.filepath = os.path.join(job["frames_dir"], "frame_#####")
    scene.render.use_file_extension = True
    chunk = max(6, int(job.get("fps") or 24))
    t_chunks, t_post = [], []
    i0 = done_n
    while i0 < n:
        if paused():
            result.update({"paused": True, "frames_done": i0, "frames": n, "exposure_total": round(scene.view_settings.exposure, 3)})
            json.dump(result, open(job["result"], "w", encoding="utf-8"), indent=1)
            progress("paused", i0, n, frame=i0, frames=n)
            sys.exit(0)
        i1 = min(n, i0 + chunk)
        scene.frame_start, scene.frame_end = i0 + 1, i1
        progress("rendering", i0, n, frame=i0 + 1, frames=n)
        t1 = time.time()
        bpy.ops.render.render(animation=True)
        t_chunks.append((time.time() - t1) / (i1 - i0))
        if need_post:  # the same post as a still, frame by frame
            t2 = time.time()
            for k in range(i0, i1):
                p = os.path.join(job["frames_dir"], f"frame_{k + 1:05d}.png")
                im = read_png(p)
                post(im)
                write_png(p + ".part", im)
                os.replace(p + ".part", p)
            t_post.append((time.time() - t2) / (i1 - i0))
        with open(marker + ".tmp", "w") as mf:
            mf.write(str(i1))
        os.replace(marker + ".tmp", marker)  # a finished frame is one that is graded and listed here
        i0 = i1
    result["frame_seconds"] = {"count": n - done_n, "mean": round(sum(t_chunks) / max(len(t_chunks), 1), 2), "post_mean": round(sum(t_post) / max(len(t_post), 1), 2), "chunk": chunk}
    result["frames_resumed_from"] = done_n
    progress("encoding", n, n)
    ff = job.get("ffmpeg")
    if ff:
        outv = unique_path(job["output"])
        cmd = [ff, "-y", "-loglevel", "error", "-framerate", str(job["fps"]), "-i", os.path.join(job["frames_dir"], "frame_%05d.png"),
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium", "-movflags", "+faststart", outv]
        r = subprocess.run(cmd, capture_output=True, text=True)
        result["ffmpeg_rc"] = r.returncode
        result["output"] = outv
        if r.returncode:
            result["ffmpeg_error"] = r.stderr[-400:]
    last = read_png(os.path.join(job["frames_dir"], f"frame_{n:05d}.png"))
    write_thumb(job["thumb"], last)
    result["frames"] = n
else:
    c = cams[0]
    aim(cam, c["eye"], c["target"], two, level=bool(c.get("level")))
    dof_on(cam, c["eye"], c["target"])
    if wb_in_view():  # the white balance rides the view transform: a glowing diffuser goes white, not cyan, and the post pass has less to do
        POST["white_balance_k"] = 0
    progress("metering", 0, 1)
    _pin = LIGHT.get("exposure_fixed")
    if _pin is not None:
        scene.view_settings.exposure += float(_pin)
        step = float(_pin)
    elif MODE == "warm_evening" and not LIGHT.get("auto_meter"):
        step = meter_clay(CLAY_TARGET)  # stable under material grading
        result["clay_stops"] = round(step, 3)
        scene.view_settings.exposure += CLAY_OFFSET
        step += CLAY_OFFSET
        _pin = step
    else:
        step = meter(METER)
    set_night_view()
    if NIGHT_VIEW is not None and _pin is None:
        step += meter(METER)
        set_night_view()
    scene.view_settings.exposure += float(POST.get("exposure", 0.0))
    result["metered_stops"] = round(step, 2)
    if job.get("debug_mats"):  # tuning aid: principled values of the materials whose name matches the regex
        rx_ = _re.compile(job["debug_mats"], _re.I)
        for m_ in bpy.data.materials:
            b_ = _principled(m_.node_tree) if m_.use_nodes and rx_.search(m_.name) else None
            if b_ is not None:
                print("DBGM", m_.name, {k_: (round(float(b_.inputs[k_].default_value), 2) if not b_.inputs[k_].is_linked and hasattr(b_.inputs[k_].default_value, "real") else "linked" if b_.inputs[k_].is_linked else "col") for k_ in ("Metallic", "Roughness", "Coat Weight", "Sheen Weight", "Specular IOR Level", "Transmission Weight") if k_ in b_.inputs}, "users", m_.users)
    if job.get("debug_screen"):  # tuning aid: which objects (and lights) project into a screen rectangle [x0, y0, x1, y1] (0..1, y down)
        from bpy_extras.object_utils import world_to_camera_view as _w2c
        x0_, y0_, x1_, y1_ = job["debug_screen"]
        for o_ in scene.objects:
            if o_.type == "LIGHT":
                d_ = o_.data
                vc_ = getattr(o_, "visible_camera", None)
                sc0_ = _w2c(scene, scene.camera, o_.matrix_world.translation)
                print("DBGL", o_.name, d_.type, getattr(d_, "shape", ""), round(getattr(d_, "size", 0), 2), round(getattr(d_, "size_y", 0), 2), "radius", round(getattr(d_, "shadow_soft_size", 0), 3), "W", round(d_.energy), "cam", vc_, "scr", round(sc0_.x, 2), round(1 - sc0_.y, 2))
        for o_ in scene.objects:
            if o_.type not in ("MESH", "LIGHT"):
                continue
            pts_ = [o_.matrix_world @ Vector(c_) for c_ in o_.bound_box] if o_.type == "MESH" else [o_.matrix_world.translation]
            sc_ = [_w2c(scene, scene.camera, p_) for p_ in pts_]
            cx_ = sum(q.x for q in sc_) / len(sc_)
            cy_ = 1.0 - sum(q.y for q in sc_) / len(sc_)
            if x0_ <= cx_ <= x1_ and y0_ <= cy_ <= y1_ and sc_[0].z > 0:
                print("DBG", o_.type, o_.name, [m_.name for m_ in getattr(o_.data, "materials", [])][:3], "emit" if o_.type == "MESH" and any(any(n.type == "EMISSION" for n in m_.node_tree.nodes) for m_ in o_.data.materials if m_ and m_.use_nodes) else "", round(cx_, 2), round(cy_, 2),
                      ("W=%.0f" % o_.data.energy) if o_.type == "LIGHT" else "")
    img = render_tiles("still")
    progress("post", 0, 1)
    result["post_s"] = post(img)
    if job.get("region"):
        rx0, ry0, rx1, ry1 = (int(v) for v in job["region"])
        img = np.ascontiguousarray(img[ry0:ry1, rx0:rx1])
        H, W = img.shape[0], img.shape[1]
    outp = unique_path(job["output"])
    write_png(outp, img)
    result["output"] = outp
    write_thumb(job["thumb"], img)
    if job.get("jpeg"):
        jm = bpy.data.images.new("full", W, H, alpha=False)
        rgba = np.ones((H, W, 4), dtype=np.float32)
        rgba[..., :3] = img[::-1].astype(np.float32) / 255.0
        jm.colorspace_settings.name = "Non-Color"
        jm.pixels.foreach_set(rgba.reshape(-1))
        jm.file_format = "JPEG"
        scene.render.image_settings.quality = 88
        jm.filepath_raw = unique_path(job["jpeg"])
        jm.save()
        bpy.data.images.remove(jm)
    m = img[::max(1, H // 540), ::max(1, W // 960)].astype(np.float32) / 255.0
    lum = m @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    result["mean"], result["spread"], result["clipped"] = round(float(lum.mean()), 3), round(float(lum.std()), 3), round(float((lum > 0.99).mean()), 3)
    collect_passes()
    result["extra_files"] = EXTRA_FILES

result["seconds"] = round(time.time() - T0, 1)
json.dump(result, open(job["result"], "w", encoding="utf-8"), indent=1)
progress("done", 1, 1)
