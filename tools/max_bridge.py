"""SketchUp -> 3ds Max bridge (ARCHITECT AI). See docs/MAX_BRIDGE.md.

    python tools/max_bridge.py export  <model.skp> [--name N] [--formats fbx] [--camera NAME] [--launch-max] [--keep-max]
    python tools/max_bridge.py import  <exchange/NAME/bridge.json>            # Max side only (SketchUp step done)
    python tools/max_bridge.py selftest                                       # no SketchUp / Max needed
    python tools/max_bridge.py selftest --live                                # + needs Max running with the TCP listener

Flow: copy of the .skp -> hidden SketchUp (tools/max_bridge_export.rb via run_wait.ps1) -> FBX + textures +
<name>.bridge.json in A:\\3DSMAX\\exchange\\<name>\\ -> hardened 3dsmax-mcp client imports the FBX, rebuilds each material
as a Physical Material (base colour/texture, roughness, metal, glass, emissive, normal map), places a camera from
the model's measured/photo scene, and saves <name>.max. All Max calls go through the token-protected loopback
bridge; no execute_maxscript tool is used (fixed, reviewed snippets only).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

EXCHANGE = Path(r"A:\3DSMAX\exchange")
MCP_DIR = Path(r"A:\3DSMAX\mcp\3dsmax-mcp")
MAX_EXE = Path(r"C:\Program Files\Autodesk\3ds Max 2027\3dsmax.exe")
RUN_WAIT = Path(r"A:\SKETCHUP\FurniMaker\review\run_wait.ps1")
EXPORT_RB = Path(__file__).resolve().parent / "max_bridge_export.rb"
START_TCP = Path(r"A:\3DSMAX\mcp\start_tcp.ms")
CAMERA_HINTS = re.compile(r"measur|photo|match|ref", re.I)
PORT = int(os.environ.get("MAX_MCP_PORT", "47731"))


def fwd(p) -> str:
    return str(p).replace("\\", "/")


def ms_str(s: str) -> str:
    """MaxScript string literal (forward slashes expected in paths)."""
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def safe_name(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", s)


def hfov_from(rec: dict, aspect: float) -> float:
    """Max Targetcamera.fov is horizontal; SketchUp's can be vertical (fov_is_height)."""
    f = float(rec["fov"])
    if rec.get("fov_is_height"):
        return math.degrees(2 * math.atan(math.tan(math.radians(f) / 2) * aspect))
    return f


def camera_from_photo_match(path: Path) -> dict:
    """tools/photo_match camera.json: eye/target in mm (z up), vfov = true vertical fov, w/h in px."""
    c = json.loads(Path(path).read_text(encoding="utf-8"))
    return {"name": "photo_match", "eye": [v / 1000 for v in c["eye"]], "target": [v / 1000 for v in c["target"]],
            "fov": c["vfov"], "fov_is_height": True, "perspective": True, "aspect": c["w"] / c["h"]}


def pick_camera(cams: list[dict], want: str | None) -> dict:
    if want:
        for c in cams:
            if c["name"].lower() == want.lower():
                return c
        raise KeyError(f"camera {want!r} not in {[c['name'] for c in cams]}")
    for c in cams:
        if c["name"] != "current_view" and CAMERA_HINTS.search(c["name"]):
            return c
    return cams[0]


def bounds_match(v: list[float], su: dict, tol: float = 0.01) -> bool:
    """v = [minx,miny,minz,maxx,maxy,maxz] metres in Max; su = SketchUp bounds_m. Compares extents and corners."""
    want = list(su["min"]) + list(su["max"])
    scale = max(abs(x) for x in want) or 1.0
    return all(abs(a - b) <= tol * scale for a, b in zip(v, want))


LM_PER_W = 22.0  # same constants as extension/architect_ai/vray_lights.rb (the light rig's watts are LED watts x 4)
SHARE = {"SPOT": 1.0, "POINT": 3, "Backlight strip": 5.7}


FIT_SCALE = 1  # vray_lights.rb: all the fittings' lights together


def load_fit(path: str | Path | None = None) -> dict:
    """Optional per-class fit, same file and format as vray_lights.rb / render_studio_blender.py:
    { "lights": { "strip": {"gain": 1.3, "kelvin": 2800}, "spot": {...}, "point": {...}, "area": {...} } }.
    Read from `path` or env ARCHITECT_AI_LIGHT_FIT; none means gain 1 (the rig's own values)."""
    path = path or os.environ.get("ARCHITECT_AI_LIGHT_FIT") or ""
    try:
        if path and Path(path).is_file():
            return json.loads(Path(path).read_text(encoding="utf-8")).get("lights") or {}
    except (OSError, ValueError):
        pass
    return {}


def fit_for(fit: dict, l: dict) -> tuple[float, float]:
    f = fit.get("strip" if l.get("fitting") == "Backlight strip" else str(l.get("kind", "")).lower()) or {}
    gain = min(4.0, max(0.25, float(f.get("gain") or 1.0)))  # vray_lights.rb clamps the gain to 0.25-4
    return gain, float(f.get("kelvin") or l.get("kelvin") or 3000)


def light_lumens(l: dict, fit: dict | None = None) -> float:
    gain, _ = fit_for(fit or {}, l)
    return float(l.get("watts") or 0) * LM_PER_W * SHARE.get(l.get("fitting"), SHARE.get(l.get("kind"), 1.0)) * FIT_SCALE * gain


def light_basis(direction) -> tuple[list[float], list[float], list[float]]:
    """x, y, z axes for a Max free light that shines along `direction` (a free light shines along its local -Z)."""
    d = [float(v) for v in (direction or [0, 0, -1])]
    n = math.sqrt(sum(v * v for v in d)) or 1.0
    z = [-v / n for v in d]
    h = [0.0, 1.0, 0.0] if abs(z[2]) > 0.99 else [0.0, 0.0, 1.0]
    x = [h[1] * z[2] - h[2] * z[1], h[2] * z[0] - h[0] * z[2], h[0] * z[1] - h[1] * z[0]]
    xn = math.sqrt(sum(v * v for v in x)) or 1.0
    x = [v / xn for v in x]
    y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]
    return x, y, z


def light_script(l: dict, index: int, fit: dict | None = None) -> str | None:
    """Photometric free light for one ARCHITECT AI light-rig record (None for daylight windows)."""
    if str(l.get("fitting", "")).startswith("Window"):
        return None  # daylight comes from Max's own sun/sky, as in vray_lights.rb
    kind = l.get("kind")
    mm = 1 / 25.4  # Max units here are inches (the import keeps SketchUp's numbers)
    pos = [v * mm for v in l["location_mm"]]
    x, y, z = light_basis(l.get("direction"))
    _, kel = fit_for(fit or {}, l)
    name = ms_str(f"AAI_{kind or 'LIGHT'}_{index}_{safe_name(str(l.get('fitting', '')))}")
    if kind == "SPOT":
        cls, shape = "Free_Light", "distribution = 1; L.hotspot = %.3f; L.falloff = %.3f" % (
            max(1.0, float(l.get("beam_deg") or 40) * 0.6), max(2.0, float(l.get("beam_deg") or 40)))
    elif kind == "POINT":
        cls, shape = "Free_Sphere", "light_Radius = %.4f" % (float(l.get("radius_mm") or 30) * mm)
    else:
        sz = l.get("size_mm") or [300, 300]
        cls, shape = "Free_Area", "light_length = %.4f; L.light_Width = %.4f" % (sz[0] * mm, sz[1] * mm)
    v = lambda a: "[" + ",".join(f"{t:.6f}" for t in a) + "]"
    return (f"(local L = {cls} name:{name}; L.{shape}; L.intensityType = 0; L.intensity = {light_lumens(l, fit):.2f}; "
            f"L.useKelvin = true; L.kelvin = {kel:.0f}; L.castShadows = true; "
            f"L.transform = (matrix3 {v(x)} {v(y)} {v(z)} {v(pos)}); L.name)")


def material_class(rec: dict) -> str:
    n = rec["name"].lower()
    if rec.get("emitter") or rec.get("emission"):
        return "emissive"
    if rec["alpha"] < 0.995:  # only real transparency; a name alone never makes a surface invisible
        return "glass"
    if (rec.get("metallic") or 0) >= 0.5 or re.search(r"brass|steel|chrome|gold|bronze|metal|alumin|mirror", n):
        return "metal"
    return "opaque"


def material_args(rec: dict) -> str:
    """One MaxScript call to AAI_mat for a bridge.json material record."""
    r, g, b = rec["color"]
    tex = rec.get("texture") or ""
    cls = material_class(rec)
    rough = rec.get("roughness")
    metal = rec.get("metallic")
    if cls == "glass" and rough is None:
        rough = 0.03
    if rough is None:
        rough = 0.05 if cls == "glass" else (0.35 if cls == "metal" else 0.6)
    if metal is None:
        metal = 1.0 if cls == "metal" else 0.0
    return ("AAI_mat {name} {nm} (color {r} {g} {b}) {a} {tex} {rough} {metal} {rmap} {nmap} {cls}".format(
        name=ms_str(rec["name"]), nm=ms_str(safe_name(rec["name"])), r=r, g=g, b=b, a=rec["alpha"],
        tex=ms_str(fwd(tex)), rough=rough, metal=metal, rmap=ms_str(fwd(rec.get("roughness_map") or "")),
        nmap=ms_str(fwd(rec.get("normal_map") or "")), cls=ms_str(cls)))


MS_HELPERS = r'''
global AAI_allMats = #()
global AAI_stats = #(0, 0, 0)
global AAI_unmatched = #()
fn AAI_collect = (
    AAI_allMats = #()
    for c in material.classes do (try (for m in (getClassInstances c) do append AAI_allMats m) catch ())
)
fn AAI_norm s = (local t = ""; local lc = toLower s; for i = 1 to lc.count do (if (findString "abcdefghijklmnopqrstuvwxyz0123456789" lc[i]) != undefined then t += lc[i]); t)
fn AAI_bm f gamma:undefined = (local t = BitmapTexture fileName:f; if gamma != undefined do (try (t.bitmap.gamma = gamma) catch ()); t)
fn AAI_mat nm safe col alpha tex rough metal rmap nmap cls = (
    local key = AAI_norm nm
    local olds = for m in AAI_allMats where (classOf m != PhysicalMaterial or m.name != nm) and (AAI_norm m.name) == key collect m
    if olds.count == 0 do (AAI_stats[2] += 1; append AAI_unmatched nm; return false)
    local nw = PhysicalMaterial name:nm
    nw.base_color = col
    nw.roughness = rough
    nw.metalness = metal
    if tex != "" and (doesFileExist tex) then (nw.base_color_map = AAI_bm tex; nw.base_color_map_on = true; nw.base_color = (color 255 255 255))
    if rmap != "" and (doesFileExist rmap) do (nw.roughness_map = AAI_bm rmap gamma:1.0; nw.roughness_map_on = true)
    if nmap != "" and (doesFileExist nmap) do (nw.bump_map = Normal_Bump normal_map:(AAI_bm nmap gamma:1.0); nw.bump_map_on = true)
    if cls == "glass" do (nw.transparency = (if alpha < 0.995 then (1.0 - alpha) else 1.0); nw.trans_ior = 1.52; nw.thin_walled = false)
    if cls == "emissive" do (nw.emission = 1.0; nw.emit_color = col; nw.emit_luminance = 1500.0)
    for o in olds do (try (replaceInstances o nw) catch (AAI_stats[3] += 1))
    AAI_stats[1] += 1
    true
)
'''


class Max:
    """Thin wrapper over the hardened maxmcp client (loopback TCP + token)."""

    def __init__(self):
        os.environ.setdefault("MAX_MCP_TOKEN_FILE", r"A:\3DSMAX\mcp\token.txt")
        os.environ.setdefault("MAX_MCP_PORT", str(PORT))
        sys.path.insert(0, str(MCP_DIR))
        from maxmcp.max_client import MaxClient  # noqa: WPS433 (path set above)
        self.client = MaxClient(timeout=300.0)

    def run(self, script: str, timeout: float | None = None) -> str:
        r = self.client.send_command(script, cmd_type="maxscript", timeout=timeout)
        if not r.get("success", True):
            raise RuntimeError(r.get("error") or str(r))
        return str(r.get("result", ""))

    def ping(self) -> dict:
        return json.loads(self.client.send_command("", cmd_type="ping")["result"])


def max_listening() -> bool:
    try:
        socket.create_connection(("127.0.0.1", PORT), 1).close()
        return True
    except OSError:
        return False


def launch_max(wait_s: int = 240) -> subprocess.Popen:
    """Start 3ds Max 2027 minimized with the TCP listener; the caller closes only this process."""
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 7  # SW_SHOWMINNOACTIVE
    p = subprocess.Popen([str(MAX_EXE), "-q", "-silent", "-U", "MAXScript", str(START_TCP)], startupinfo=si)
    t0 = time.time()
    while time.time() - t0 < wait_s:
        if max_listening():
            return p
        time.sleep(3)
    p.terminate()
    raise TimeoutError("3ds Max did not open its TCP listener")


def export_from_sketchup(skp: Path, name: str, formats: list[str], minutes: int = 8) -> Path:
    out = EXCHANGE / name
    src = out / "src"
    src.mkdir(parents=True, exist_ok=True)
    copy = src / f"{name}.skp"
    shutil.copy2(skp, copy)  # the original is never opened
    done = out / "export_done.json"
    done.unlink(missing_ok=True)
    (EXCHANGE / "_job.json").write_text(json.dumps({"name": name, "out_dir": fwd(out), "formats": formats}), encoding="utf-8")
    cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(RUN_WAIT), "-script", str(EXPORT_RB),
           "-done", str(done), "-model", str(copy), "-minutes", str(minutes)]
    subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=minutes * 60 + 120)
    if not done.exists():
        raise RuntimeError("SketchUp export wrote no export_done.json")
    res = json.loads(done.read_text(encoding="utf-8"))
    if res.get("status") != "saved":
        raise RuntimeError(f"SketchUp export failed: {res}")
    return out / f"{name}.bridge.json"


def import_into_max(bridge_json: Path, camera: str | None = None, mx: Max | None = None, preview: bool = False,
                    camera_json: Path | None = None, light_fit: Path | None = None) -> dict:
    mx = mx or Max()
    data = json.loads(Path(bridge_json).read_text(encoding="utf-8"))
    out = Path(bridge_json).parent
    name = Path(bridge_json).name.replace(".bridge.json", "")
    fmt = next((f for f in ("fbx", "glb") if data["formats"].get(f, {}).get("ok")), None)
    if not fmt:
        raise RuntimeError("bridge.json lists no successful geometry export")
    report: dict = {"name": name, "format": fmt, "max": mx.ping().get("maxVersion"), "expected": data.get("stats", {})}
    mx.run('resetMaxFile #noPrompt; units.DisplayType = #Metric; units.MetricType = #Meters; "ok"')
    mx.run(MS_HELPERS)
    geo = fwd(out / f"{name}.{fmt}")
    BB = ('(local lo = [1e9,1e9,1e9]; local hi = [-1e9,-1e9,-1e9]; for o in geometry do (lo.x = amin lo.x o.min.x; lo.y = amin lo.y o.min.y; lo.z = amin lo.z o.min.z;'
          ' hi.x = amax hi.x o.max.x; hi.y = amax hi.y o.max.y; hi.z = amax hi.z o.max.z); local k = units.decodeValue "1.0m";'
          ' (lo.x/k) as string + "," + (lo.y/k) as string + "," + (lo.z/k) as string + "," + (hi.x/k) as string + "," + (hi.y/k) as string + "," + (hi.z/k) as string)')
    su_b = data.get("bounds_m")
    tried = []
    # SketchUp writes Z-up numbers in model units (inches) and labels them Y-up / cm, so the importer's own unit and
    # axis conversions must be switched off. Verified against SketchUp's bounds; other combinations are tried if not.
    for scale_conv, up in ((False, "#Y"), (True, "#Y"), (False, "#Z"), (True, "#Z")):
        if fmt == "fbx":
            pre = (f'FBXImporterSetParam "Mode" #create; FBXImporterSetParam "ScaleConversion" {str(scale_conv).lower()}; FBXImporterSetParam "UpAxis" {up};'
                   ' FBXImporterSetParam "SmoothingGroups" true; FBXImporterSetParam "Cameras" false; FBXImporterSetParam "Lights" false; ')
        else:
            pre = ""
        mx.run("resetMaxFile #noPrompt; " + pre +
               "(local ok = importFile " + ms_str(geo) + " #noPrompt; (ok as string))", timeout=600)
        v = [float(x) for x in mx.run(BB).split(",")]
        tried.append({"scale_conversion": scale_conv, "up_axis": up, "bounds_m": v})
        if su_b is None or bounds_match(v, su_b):
            break
    report["import"] = {"tried": tried, "objects": mx.run("(objects.count as string)")}
    report["bounds_match"] = bool(su_b) and bounds_match(v, su_b)
    mats = data["materials"]
    mx.run("AAI_collect(); AAI_stats = #(0,0,0); AAI_unmatched = #(); (AAI_allMats.count as string)")
    for i in range(0, len(mats), 15):
        mx.run("(" + "\n".join(material_args(m) for m in mats[i:i + 15]) + "\n)")
    report["materials"] = {"sketchup": len(mats), "rebuilt_as_physical": 0}
    st = mx.run("(AAI_stats[1] as string) + \",\" + (AAI_stats[2] as string) + \",\" + (AAI_stats[3] as string)").split(",")
    report["materials"].update(rebuilt_as_physical=int(st[0]), no_match_in_max=int(st[1]), replace_errors=int(st[2]))
    unm = mx.run('(local s = ""; for n in AAI_unmatched do s += n + "|"; s)').split("|")[:-1]
    used = {m["name"]: m.get("use_count") for m in mats}
    hid = {m["name"]: m.get("hidden_use_count") for m in mats}
    report["materials"]["unmatched_but_placed_in_sketchup"] = [n for n in unm if (used.get(n) or 0) > 0]
    report["materials"]["unmatched_only_hidden_or_unplaced"] = [n for n in unm if not (used.get(n) or 0) > 0 and (hid.get(n) or 0) > 0]
    report["materials"]["unmatched_unplaced_definitions_only"] = len([n for n in unm if not (used.get(n) or 0) > 0 and not (hid.get(n) or 0) > 0])
    left = mx.run('(AAI_collect(); local s = ""; for m in AAI_allMats where (classOf m != PhysicalMaterial and classOf m != Multimaterial) do s += (classOf m as string) + ":" + m.name + "|"; s)')
    report["materials"]["left_non_physical"] = left.split("|")[:-1]
    holders = mx.run('(local s = ""; for o in geometry where (o.material != undefined and classOf o.material != PhysicalMaterial and classOf o.material != Multimaterial) do (s += o.name + "<" + (if o.parent != undefined then o.parent.name else "-") + ":" + o.material.name + "|"; if s.count > 600 do exit); s)')
    report["materials"]["left_non_physical_holders_sample"] = holders.split("|")[:8]
    # scene facts
    report["max_bounds_m"] = {"min": v[:3], "max": v[3:]}
    report["su_bounds_m"] = su_b
    counts = mx.run("((geometry.count as string) + \",\" + (sceneMaterials.count as string) + \",\" + ((for o in geometry where o.material == undefined collect o).count as string))").split(",")
    report["max_objects"] = {"geometry": int(counts[0]), "scene_materials": int(counts[1]), "geometry_without_material": int(counts[2])}
    # camera
    cam = camera_from_photo_match(camera_json) if camera_json else pick_camera(data["cameras"], camera)
    aspect = cam.get("aspect") or 16 / 9
    e, t = cam["eye"], cam["target"]
    k = 'units.decodeValue "1.0m"'
    camscript = (f"(local k = {k}; local c = Targetcamera name:{ms_str('SU_' + safe_name(cam['name']))} pos:([{e[0]},{e[1]},{e[2]}]*k) "
                 f"target:(Targetobject pos:([{t[0]},{t[1]},{t[2]}]*k)) fov:{hfov_from(cam, aspect):.4f}; "
                 "viewport.setCamera c; renderWidth = 1920; renderHeight = " + str(int(round(1920 / aspect))) + "; c.name)")
    report["camera"] = {"used": cam["name"], "result": mx.run(camscript), "hfov_deg": round(hfov_from(cam, aspect), 3)}
    lights = data.get("lights")
    fit = load_fit(light_fit)
    if isinstance(lights, list):
        made, skipped = [], 0
        for i, l in enumerate(lights, 1):
            sc = light_script(l, i, fit)
            if sc is None:
                skipped += 1
                continue
            made.append(mx.run(sc))
        sample = mx.run('(local s = ""; for L in lights where (matchPattern L.name pattern:"AAI_*") do (s += L.name + "=" + (classOf L as string) + ",lm=" + (L.intensity as string) + ",K=" + (L.kelvin as string) + "|"; if s.count > 700 do exit); s)')
        report["lights"] = {"fit_file": bool(fit), "fit_scale": FIT_SCALE, "sketchup_rig": len(lights), "created": len(made), "daylight_windows_skipped": skipped,
                            "by_kind": {k: sum(1 for l in lights if l.get("kind") == k and not str(l.get("fitting", "")).startswith("Window")) for k in sorted({str(l.get("kind")) for l in lights})},
                            "readback_in_max": sample.split("|")[:6]}
    else:
        report["lights"] = {"error": str((lights or {}).get("error", "no lights in bridge.json"))}
    if preview:
        png = out / f"{name}.max_view.png"
        try:
            report["preview"] = mx.run(
                f"(local c = getNodeByName {ms_str('SU_' + safe_name(cam['name']))}; render camera:c outputwidth:960 outputheight:540 "
                f"outputfile:{ms_str(fwd(png))} vfb:false quiet:true; doesFileExist {ms_str(fwd(png))})", timeout=900)
        except Exception as exc:  # a failed preview never fails the transfer
            report["preview"] = f"failed: {exc}"[:200]
    save = out / f"{name}.max"
    report["saved"] = mx.run(f"saveMaxFile {ms_str(fwd(save))} quiet:true") == "true" and save.exists()
    report["max_file"] = str(save)
    (out / "bridge_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def export_and_import(skp: Path, name: str | None, formats: list[str], camera: str | None, launch: bool, keep: bool, preview: bool = False,
                      camera_json: Path | None = None, light_fit: Path | None = None) -> dict:
    name = safe_name(name or skp.stem)
    bj = export_from_sketchup(skp, name, formats)
    proc = None
    try:
        if not max_listening():
            if not launch:
                raise ConnectionError("3ds Max is not listening; start it or pass --launch-max")
            proc = launch_max()
        return import_into_max(bj, camera, preview=preview, camera_json=camera_json, light_fit=light_fit)
    finally:
        if proc is not None and not keep:
            proc.terminate()  # only the Max this run started


# ------------------------------------------------------------------ selftest
def selftest(live: bool = False) -> int:
    fails = 0

    def check(label, cond):
        nonlocal fails
        print(("PASS " if cond else "FAIL ") + label)
        fails += 0 if cond else 1

    rec = {"name": "Oak Wood 01", "color": [120, 80, 40], "alpha": 1.0, "texture": r"A:\x\oak.jpg", "roughness": 0.4, "metallic": 0.0}
    check("material args carry name, forward-slash texture and roughness",
          'AAI_mat "Oak Wood 01" "Oak_Wood_01"' in material_args(rec) and "A:/x/oak.jpg" in material_args(rec) and " 0.4 " in material_args(rec))
    check("glass from alpha", material_class({"name": "x", "alpha": 0.3}) == "glass")
    check("opaque window frame stays opaque", material_class({"name": "Window frame", "alpha": 1.0}) == "opaque")
    check("mirror is metal, not glass", material_class({"name": "Mirror", "alpha": 1.0}) == "metal")
    check("metal from factor", material_class({"name": "x", "alpha": 1.0, "metallic": 1.0}) == "metal")
    check("emissive from LED name", material_class({"name": "LED Emitter 3", "alpha": 1.0, "emitter": True}) == "emissive")
    check("vertical fov converted to horizontal", abs(hfov_from({"fov": 40, "fov_is_height": True}, 16 / 9) - 65.8) < 0.3)
    check("horizontal fov kept", hfov_from({"fov": 60, "fov_is_height": False}, 1.5) == 60)
    cams = [{"name": "current_view"}, {"name": "Living"}, {"name": "Photo match"}]
    check("camera picks the photo/measured scene", pick_camera(cams, None)["name"] == "Photo match")
    check("camera falls back to current view", pick_camera(cams[:2], None)["name"] == "current_view")
    su = {"min": [-0.15, -0.15, -0.1], "max": [5.85, 6.31, 3.28]}
    check("bounds_match accepts identity", bounds_match([-0.15, -0.15, -0.1, 5.85, 6.31, 3.28], su))
    check("bounds_match rejects the 2.54x/axis-swapped import", not bounds_match([-0.059, -1.29, -0.059, 2.30, 0.039, 2.48], su))
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        cj = Path(td) / "camera.json"
        cj.write_text(json.dumps({"eye": [1000, 2000, 1500], "target": [0, 0, 1500], "vfov": 50, "w": 1080, "h": 1350}))
        pm = camera_from_photo_match(cj)
    check("photo_match camera.json: mm to m, vertical fov, aspect", pm["eye"] == [1.0, 2.0, 1.5] and pm["fov_is_height"] and abs(pm["aspect"] - 0.8) < 1e-9)
    lr = {"kind": "SPOT", "fitting": "Downlight", "watts": 10, "kelvin": 2700, "beam_deg": 40, "location_mm": [2540, 0, 2540], "direction": [0, 0, -1]}
    sc = light_script(lr, 1)
    check("spot light script: Free_Light, 220 lm, 2700 K, position in inches", "Free_Light" in sc and "intensity = 220.00" in sc and "kelvin = 2700" in sc and "[100.000000,0.000000,100.000000]" in sc)
    bx, by, bz = light_basis([0, 0, -1])
    check("downlight basis points -Z down", bz == [0.0, 0.0, 1.0] or bz == [-0.0, -0.0, 1.0])
    check("daylight window skipped", light_script({"kind": "AREA", "fitting": "Window 1", "location_mm": [0, 0, 0]}, 2) is None)
    check("backlight strip gets 5.7x share", abs(light_lumens({"watts": 1, "fitting": "Backlight strip", "kind": "AREA"}) - 125.4) < 1e-6)
    check("fit gain scales lumens and is clamped to 0.25-4", abs(light_lumens(lr, {"spot": {"gain": 2}}) - 440) < 1e-6 and abs(light_lumens(lr, {"spot": {"gain": 99}}) - 880) < 1e-6)
    check("fit kelvin overrides the rig's", fit_for({"spot": {"kelvin": 2800}}, lr)[1] == 2800)
    check("strip fit key used for Backlight strip", fit_for({"strip": {"gain": 3}}, {"fitting": "Backlight strip", "kind": "AREA"})[0] == 3)
    check("ms_str escapes", ms_str('a"b\\c') == '"a\\"b\\\\c"')
    check("write guard: exchange path allowed, C: refused", _guard_ok())
    if live:
        mx = Max()
        p = mx.ping()
        check("live ping (token + loopback)", p.get("pong") is True and p.get("safeMode") is True)
        mx.run(MS_HELPERS)
        mx.run('(resetMaxFile #noPrompt; local b = Box length:1000 width:1000 height:1000 name:"mb"; b.material = StandardMaterial name:"Oak Wood 01"; "ok")')
        mx.run("AAI_collect(); AAI_stats = #(0,0,0); " + material_args(rec))
        res = mx.run('(classOf $mb.material as string) + "|" + $mb.material.name + "|" + ($mb.material.roughness as string)')
        check("live: Standard material replaced by Physical, name and roughness kept", res == "PhysicalMaterial|Oak Wood 01|0.4")
        mx.run('resetMaxFile #noPrompt; "ok"')
    print("SELFTEST", "OK" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


def _guard_ok() -> bool:
    sys.path.insert(0, str(MCP_DIR))
    try:
        from maxmcp import security
        return security.is_allowed_write_path(str(EXCHANGE / "x" / "y.max")) and not security.is_allowed_write_path(r"C:\Users\Public\y.max")
    except Exception:
        return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("skp", type=Path)
    e.add_argument("--name")
    e.add_argument("--formats", default="fbx")
    e.add_argument("--camera")
    e.add_argument("--camera-json", type=Path)
    e.add_argument("--light-fit", type=Path, help="ARCHITECT_AI_LIGHT_FIT-style json (gain/kelvin per strip|spot|point|area)")
    e.add_argument("--launch-max", action="store_true")
    e.add_argument("--keep-max", action="store_true")
    e.add_argument("--preview", action="store_true")
    i = sub.add_parser("import")
    i.add_argument("bridge_json", type=Path)
    i.add_argument("--camera")
    i.add_argument("--camera-json", type=Path, help="tools/photo_match camera.json (mm, vfov); wins over scenes")
    i.add_argument("--light-fit", type=Path)
    i.add_argument("--preview", action="store_true", help="render a 960x540 check image (Arnold) next to the .max")
    s = sub.add_parser("selftest")
    s.add_argument("--live", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "selftest":
        return selftest(a.live)
    if a.cmd == "import":
        print(json.dumps(import_into_max(a.bridge_json, a.camera, preview=a.preview, camera_json=a.camera_json, light_fit=a.light_fit), indent=2))
        return 0
    print(json.dumps(export_and_import(a.skp, a.name, a.formats.split(","), a.camera, a.launch_max, a.keep_max, a.preview, a.camera_json, a.light_fit), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
