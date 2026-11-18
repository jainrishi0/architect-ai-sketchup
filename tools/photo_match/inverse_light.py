"""Inverse lighting with Mitsuba 3 (BSD-3, differentiable): fit per-light emission strength + colour temperature and per-material
base colour + roughness so a render of a (proxy) scene matches the photo's mean colour in every zone.

usage:  inverse_light.py spec.json out_fit.json        (run it with A:\\AI_MODELS\\photo_match\\.venv\\Scripts\\python.exe)
        inverse_light.py --selftest                    (synthetic box room, known light recovered; needs mitsuba + a CUDA variant)

spec.json (metres, Z up):
 {"room": {"size": [W, D, H]},                          floor, ceiling, wall_x0/x1/y0/y1 are the box's six shapes (rectangles)
  "blocks": [{"name": "bed", "min": [x,y,z], "max": [x,y,z]}],       optional boxes (furniture proxies)
  "materials": {"floor": {"rgb": [.5,.4,.3], "roughness": .4, "match": "oak|floor"}, ...},  initial value per shape name (default grey 0.5 / 0.5);
            optional "albedo": [r,g,b 0-1] (measured by tools/ai_models/intrinsics.py --zones) pins the base colour, so the light fit cannot trade colour for brightness;
            "match" = regex of the real material names the fit applies to in Blender (default: the shape name)
  "lights": [{"name": "strip" (one of CLASSES below), "pos": [x,y,z], "size": [sx,sy], "dir": [0,0,-1], "kelvin": 3000, "power": 1.0}],
  "camera": {"eye": [..], "target": [..], "fov_y_deg": 60, "width": 120, "height": 150, "rows": 1.0},   (SketchUp SKP_CAM -> L.py; rows = share of
            the frame the photo covers, 1349/1590 for bedroom 39)
  "photo": "photo.png",                                  optional; resized to the camera size; zone targets = its mean in each mask
  "zones": {"floor": {"shapes": ["floor"], "mask": "floor.png" (optional, 0/255 at the photo size), "target": [r,g,b 0-255] (optional)}},
  "fit": {"lights": ["strip"], "materials": ["floor", "ceiling"], "roughness": false, "iters": 120, "spp": 16, "lr": 0.08}}
A zone's target is "target", else the photo's mean inside "mask". A zone without "mask" covers its shapes' pixels in the render.
Output fit JSON, read by render_studio_blender.py (tags) and vray_lights.rb (classes) when ARCHITECT_AI_LIGHT_FIT points at it:
 {"version": 1, "lights": {"strip": {"gain": 1.8, "kelvin": 2750}}, "materials": {"floor": {"rgb": [..], "roughness": .4}},
  "fit": {"loss_before": .., "loss_after": .., "zones": {"floor": {"dL_before": .., "dL_after": ..}}}}
gain is the light's strength relative to the others (geometric mean 1; the renderers multiply their own value by it), "exposure" the common
factor against the spec's "power" (not applied: Blender meters and V-Ray exposes on their own); kelvin is absolute."""
import json, math, os, sys, zlib
import numpy as np


def _kel(k):   # same Tanner Helland fit the Blender and V-Ray hooks use -> linear rgb, max 1
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    c = np.clip(np.array([r, g, b]) / 255.0, 0.01, 1.0) ** 2.2
    return c / c.max()


# log(rgb) is almost linear in mired (1e6/K): c0 + c1*mired, so colour temperature is a smooth differentiable parameter
_K = np.linspace(1800, 9000, 60)
_M = 1e6 / _K
_LOG = np.log(np.array([_kel(k) for k in _K]))
_A = np.stack([np.ones_like(_M), _M], 1)
_COEF = np.linalg.lstsq(_A, _LOG, rcond=None)[0]   # (2, 3)


# Light names the renderer hooks consume: V-Ray by class (strip, spot, point, area); Blender by rig tag (dl strip globe sconce shade pend) or lamp kind.
CLASSES = {"strip", "spot", "point", "area", "dl", "globe", "sconce", "shade", "pend"}


def kelvin_rgb(k):
    return np.exp(_COEF[0] + _COEF[1] * 1e6 / k)


def srgb_to_lin(v):
    v = np.asarray(v, float) / 255.0
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def lightness255(lin):   # linear rgb -> sRGB luminance-ish 0-255 (Rec.709 weights on the sRGB-encoded value)
    lin = np.clip(np.asarray(lin, float), 0, 1)
    s = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    return float(255 * (s @ np.array([0.2126, 0.7152, 0.0722])))


def build_dict(spec, mi):
    T = mi.ScalarTransform4f
    W, D, H = spec["room"]["size"]
    mats = spec.get("materials", {})

    def bsdf(name):   # (Mitsuba merges shapes whose BSDF parameters are identical into one anonymous object: a tiny per-shape offset keeps them named)
        m = mats.get(name, {})
        eps = 1e-5 * (zlib.crc32(name.encode()) % 1000)
        return {"type": "twosided", "id": name + "_mat", "bsdf": {"type": "principled", "base_color": {"type": "rgb", "value": m.get("rgb", [.5, .5, .5])},
                                                                "roughness": float(m.get("roughness", .5)) + eps}}
    sh = {}
    rect = lambda n, c, rot, sc: sh.__setitem__(n, {"type": "rectangle", "to_world": T.translate(c) @ rot @ T.scale(sc), "bsdf": bsdf(n)})
    rect("floor", [W / 2, D / 2, 0], T.rotate([0, 0, 1], 0), [W / 2, D / 2, 1])
    rect("ceiling", [W / 2, D / 2, H], T.rotate([1, 0, 0], 180), [W / 2, D / 2, 1])
    rect("wall_y0", [W / 2, 0, H / 2], T.rotate([1, 0, 0], -90), [W / 2, H / 2, 1])
    rect("wall_y1", [W / 2, D, H / 2], T.rotate([1, 0, 0], 90), [W / 2, H / 2, 1])
    rect("wall_x0", [0, D / 2, H / 2], T.rotate([0, 1, 0], 90), [H / 2, D / 2, 1])
    rect("wall_x1", [W, D / 2, H / 2], T.rotate([0, 1, 0], -90), [H / 2, D / 2, 1])
    for b in spec.get("blocks", []):
        lo, hi = np.array(b["min"], float), np.array(b["max"], float)
        sh[b["name"]] = {"type": "cube", "to_world": T.translate(((lo + hi) / 2).tolist()) @ T.scale(((hi - lo) / 2).tolist()), "bsdf": bsdf(b["name"])}
    for l in spec["lights"]:
        d = np.array(l.get("dir", [0, 0, -1]), float)
        up = [0, 1, 0] if abs(d[2]) > .9 else [0, 0, 1]
        p = np.array(l["pos"], float)
        rad = float(l.get("power", 1.0)) * kelvin_rgb(float(l.get("kelvin", 3000)))
        sx, sy = l.get("size", [.3, .3])
        sh["light_" + l["name"]] = {"type": "rectangle", "to_world": T.look_at(p.tolist(), (p + d).tolist(), up) @ T.scale([sx / 2, sy / 2, 1]),
                                    "emitter": {"type": "area", "radiance": {"type": "rgb", "value": rad.tolist()}}}
    c = spec["camera"]
    sens = {"type": "perspective", "fov": float(c["fov_y_deg"]), "fov_axis": "y", "to_world": T.look_at(c["eye"], c["target"], c.get("up", [0, 0, 1])),
            "film": {"type": "hdrfilm", "width": int(c["width"]), "height": int(c["height"]), "rfilter": {"type": "box"}, "pixel_format": "rgb"},
            "sampler": {"type": "independent", "sample_count": 16}}
    return {"type": "scene", "integrator": {"type": "prb", "max_depth": 5}, "sensor": sens, **sh}


def _fit_img(path, mode, spec):
    """Picture/mask file -> array at the render size. camera 'rows' (0-1) is the share of the render's rows the picture covers (a photo
    cropped from a taller camera frame); the rest is padded black / False."""
    from PIL import Image
    W, H = spec["camera"]["width"], spec["camera"]["height"]
    h = max(1, int(round(H * float(spec["camera"].get("rows", 1.0)))))
    a = np.asarray(Image.open(path).convert(mode).resize((W, h), Image.NEAREST if mode == "L" else Image.LANCZOS), float)
    return np.pad(a, [(0, H - h)] + [(0, 0)] * (a.ndim - 1))


def zone_masks(spec, mi):
    """(H, W) bool mask per zone: the zone's 'mask' png and/or the pixels of its 'shapes' (found by rendering them as white
    emitters in an otherwise black scene); both given = their intersection."""
    base = build_dict(spec, mi)
    out = {}
    for z, v in spec["zones"].items():
        m = None
        if v.get("mask"):
            m = _fit_img(v["mask"], "L", spec) > 127
        if v.get("shapes"):
            d = {k: x for k, x in base.items() if not k.startswith("light_")}
            for k, x in d.items():
                if isinstance(x, dict) and "bsdf" in x:
                    x = dict(x, bsdf={"type": "diffuse", "reflectance": {"type": "rgb", "value": [0, 0, 0]}})
                    if k in v["shapes"]:
                        x["emitter"] = {"type": "area", "radiance": {"type": "rgb", "value": [1, 1, 1]}}
                    d[k] = x
            d["integrator"] = {"type": "path", "max_depth": 1}
            sm = np.array(mi.render(mi.load_dict(d), spp=4))[..., 0] > 0.5
            m = sm if m is None else m & sm
        if m is None:
            raise ValueError(f"zone '{z}': give 'mask' and/or 'shapes'")
        if m.sum() < 4:
            raise ValueError(f"zone '{z}' covers {int(m.sum())} pixels")
        out[z] = m
    return out


def zone_targets(spec, masks):
    """linear rgb target per zone."""
    ph = _fit_img(spec["photo"], "RGB", spec) if spec.get("photo") else None
    t = {}
    for z, v in spec["zones"].items():
        if v.get("target") is not None:
            t[z] = srgb_to_lin(v["target"])
        elif ph is not None:
            t[z] = srgb_to_lin(ph[masks[z]].mean(0))
        else:
            raise ValueError(f"zone '{z}': give 'target' or a spec-level 'photo'")
    return t


def fit(spec, verbose=False):
    import mitsuba as mi
    for v in ("cuda_ad_rgb", "llvm_ad_rgb"):
        if v in mi.variants():
            try:
                mi.set_variant(v)
                break
            except Exception:
                continue
    else:
        raise RuntimeError("no differentiable Mitsuba variant (cuda_ad_rgb / llvm_ad_rgb) available")
    import drjit as dr
    spec = json.loads(json.dumps(spec))
    fp = spec.setdefault("fit", {})
    names_l = fp.get("lights", [l["name"] for l in spec["lights"]])
    names_m = fp.get("materials", [])
    bad = [n for n in names_l if n not in CLASSES]
    if bad and not fp.get("allow_unknown"):   # a fit the renderers cannot read is worse than none
        raise ValueError(f"light name(s) {bad} are not renderer classes {sorted(CLASSES)} (fit.allow_unknown to override)")
    scene = mi.load_dict(build_dict(spec, mi))
    masks = zone_masks(spec, mi)
    targets = zone_targets(spec, masks)
    params = mi.traverse(scene)
    key = lambda sid, tail: next(k for k in params.keys() if k.startswith(sid + ".") and k.endswith(tail))
    L0 = {l["name"]: l for l in spec["lights"]}
    opt = mi.ad.Adam(lr=float(fp.get("lr", 0.06)))
    for n in names_l:
        opt["ls_" + n] = mi.Float(0.0)   # log of the strength relative to the spec's power
        opt["ti_" + n] = mi.Float(0.0)   # colour shift in units of 150 mired
    for n in names_m:
        m = spec.get("materials", {}).get(n, {})
        for i, ch in enumerate("rgb"):
            opt[f"{ch}_{n}"] = mi.Float(float(np.log(np.clip(m.get("rgb", [.5] * 3)[i], 1e-3, 1) / (1 - np.clip(m.get("rgb", [.5] * 3)[i], 1e-3, .999)))))  # logit
        if fp.get("roughness"):   # zone MEAN colours barely see roughness: off unless asked (needs masks with highlights)
            opt["ro_" + n] = mi.Float(float(m.get("roughness", .5)))
    Wd, Hd = spec["camera"]["width"], spec["camera"]["height"]
    zsel = {}
    for z, mk in masks.items():
        sel = [np.zeros((Hd, Wd, 3), np.float32) for _ in range(3)]
        for c in range(3):
            sel[c][mk, c] = 1.0 / mk.sum()
        zsel[z] = [mi.TensorXf(s) for s in sel]
    tgt = {z: np.clip(v, 1e-4, None) for z, v in targets.items()}

    def apply():
        for n in names_l:
            mir = dr.clip(1e6 / float(L0[n].get("kelvin", 3000)) + 150.0 * opt["ti_" + n], 1e6 / 9000, 1e6 / 1800)
            base = float(L0[n].get("power", 1.0))
            rgb = mi.Color3f(*[dr.exp(float(_COEF[0][c]) + float(_COEF[1][c]) * mir) * dr.exp(opt["ls_" + n]) * base for c in range(3)])
            params[key("light_" + n, "radiance.value")] = rgb
        for n in names_m:
            params[key(n, "base_color.value")] = mi.Color3f(*[dr.rcp(1 + dr.exp(-opt[f"{ch}_{n}"])) for ch in "rgb"])
            if "ro_" + n in opt:
                params[key(n, "roughness.value")] = dr.clip(opt["ro_" + n], 0.03, 1.0)
        params.update()

    def loss_of(img):
        tot = mi.Float(0.0)
        for z, sel in zsel.items():
            for c in range(3):
                mean = dr.sum(img * sel[c], axis=None)   # per-channel zone mean (selector holds 1/npix on channel c)
                tot += dr.square(dr.sqrt(dr.maximum(mean, 1e-4)) - float(np.sqrt(tgt[z][c])))   # gamma-ish space: dark zones count too
        # priors: with a few zone means, albedo and light trade off freely (a bluish ceiling that makes the fit exact): keep materials near the spec's
        # colour and the lights' colour near their start, so strength and a plausible shift take the error first
        lam = float(fp.get("prior", 0.05))
        for n in names_m:
            mat = spec.get("materials", {}).get(n, {})
            m0, lam_m = mat.get("albedo"), lam * float(fp.get("albedo_weight", 10.0))   # "albedo" [r,g,b 0-1] from tools/ai_models/intrinsics.py: a measured albedo pins colour, so light takes the brightness
            if m0 is None:
                m0, lam_m = mat.get("rgb", [.5] * 3), lam
            for i, ch in enumerate("rgb"):
                tot += lam_m * dr.square(dr.rcp(1 + dr.exp(-opt[f"{ch}_{n}"])) - float(m0[i]))
        for n in names_l:
            tot += lam * 0.2 * dr.square(opt["ti_" + n])
        return tot

    def zone_dL():
        img = np.array(mi.render(scene, params, spp=int(fp.get("spp", 16)) * 2, seed=999))
        return {z: lightness255(img[masks[z]].mean(0)) - lightness255(targets[z]) for z in masks}, img

    apply()
    dl0, _ = zone_dL()
    l0 = None
    iters = int(fp.get("iters", 60))
    for it in range(iters):
        apply()
        img = mi.render(scene, params, spp=int(fp.get("spp", 16)), seed=it, spp_grad=int(fp.get("spp", 16)))
        loss = loss_of(img)
        if l0 is None:
            l0 = float(loss.numpy()[0]) if hasattr(loss, "numpy") else float(loss)
        dr.backward(loss)
        opt.step()
        if verbose and it % 10 == 0:
            print(it, float(loss.numpy()[0]) if hasattr(loss, "numpy") else float(loss), flush=True)
    apply()
    dl1, _ = zone_dL()
    out = {"version": 1, "lights": {}, "materials": {}, "fit": {"iters": iters, "loss_before": l0, "zones": {}}}
    raw = {n: float(np.exp(opt["ls_" + n].numpy()[0])) for n in names_l}
    gm = float(np.exp(np.mean(np.log(list(raw.values())))))   # overall strength is the renderer's exposure: only the BALANCE between lights transfers
    out["exposure"] = gm
    for n in names_l:
        out["lights"][n] = {"gain": raw[n] / gm, "kelvin": float(1e6 / np.clip(1e6 / float(L0[n].get("kelvin", 3000)) + 150.0 * opt["ti_" + n].numpy()[0], 1e6 / 9000, 1e6 / 1800))}
    for n in names_m:
        out["materials"][n] = {**({"match": spec["materials"][n]["match"]} if spec.get("materials", {}).get(n, {}).get("match") else {}), "rgb": [float(1 / (1 + np.exp(-opt[f"{ch}_{n}"].numpy()[0]))) for ch in "rgb"], "roughness": float(np.clip(opt["ro_" + n].numpy()[0], .03, 1)) if "ro_" + n in opt else float(spec.get("materials", {}).get(n, {}).get("roughness", .5))}
    out["fit"]["zones"] = {z: {"dL_before": round(dl0[z], 2), "dL_after": round(dl1[z], 2)} for z in masks}
    img = mi.render(scene, params, spp=32, seed=7)
    out["fit"]["loss_after"] = float(loss_of(img).numpy()[0]) if hasattr(loss_of(img), "numpy") else float(loss_of(img))
    return out


def _synthetic_spec(power, kelvin, with_mats=False):
    return {"room": {"size": [4, 5, 2.8]}, "blocks": [{"name": "bed", "min": [1.2, 2.5, 0], "max": [2.8, 4.5, 0.5]}],
            "materials": {"floor": {"rgb": [.6, .45, .3], "roughness": .6}, "ceiling": {"rgb": [.85] * 3}, "wall_y1": {"rgb": [.7, .68, .62]},
                          "wall_x0": {"rgb": [.7, .68, .62]}, "wall_x1": {"rgb": [.7, .68, .62]}, "wall_y0": {"rgb": [.7, .68, .62]}, "bed": {"rgb": [.55, .25, .25]}},
            "lights": [{"name": "strip", "pos": [2, 2.5, 2.75], "size": [1.5, .3], "dir": [0, 0, -1], "kelvin": kelvin, "power": power}],
            "camera": {"eye": [2, 0.4, 1.4], "target": [2, 5, 1.0], "fov_y_deg": 60, "width": 64, "height": 64},
            "zones": {"floor": {"shapes": ["floor"]}, "ceiling": {"shapes": ["ceiling"]}, "back": {"shapes": ["wall_y1"]}, "bed": {"shapes": ["bed"]}},
            "fit": {"lights": ["strip"], "materials": [], "prior": 0, "iters": 120, "spp": 24, "lr": 0.08}}


def selftest():
    """Truth room: strip light power 6.0 at 2700 K. Start the fit from power 2.0 at 4500 K; the 'photo' is the truth render's zone means."""
    import mitsuba as mi
    for v in ("cuda_ad_rgb", "llvm_ad_rgb"):
        if v in mi.variants():
            try:
                mi.set_variant(v); break
            except Exception:
                continue
    else:
        raise RuntimeError("no differentiable Mitsuba variant")
    truth = _synthetic_spec(6.0, 2700)
    sc = mi.load_dict(build_dict(truth, mi))
    masks = zone_masks(truth, mi)
    img = np.array(mi.render(sc, spp=128, seed=3))
    start = _synthetic_spec(2.0, 4500)
    for z, mk in masks.items():
        lin = img[mk].mean(0)
        start["zones"][z]["target"] = (255 * np.where(lin <= .0031308, lin * 12.92, 1.055 * np.clip(lin, 1e-6, 1) ** (1 / 2.4) - .055)).tolist()
    r = fit(start)
    g, k = r["exposure"] * r["lights"]["strip"]["gain"] * 2.0, r["lights"]["strip"]["kelvin"]
    print("recovered power %.2f (truth 6.0) kelvin %.0f (truth 2700)" % (g, k), r["fit"]["zones"])
    assert abs(g - 6.0) / 6.0 < 0.15, g
    assert abs(k - 2700) < 350, k
    assert set(r["lights"]) <= CLASSES
    assert r["fit"]["loss_after"] < r["fit"]["loss_before"] * 0.1
    print("inverse_light selftest ok")


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--selftest":
        selftest()
        return
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    out = fit(spec, verbose=True)
    json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), indent=1)
    print(json.dumps(out["fit"], indent=1))


if __name__ == "__main__":
    main()
