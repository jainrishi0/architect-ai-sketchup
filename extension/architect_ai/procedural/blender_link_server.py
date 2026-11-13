"""Blender side of Architect AI's Blender window (P9). Started by blender_link.rb inside its own Blender process:

    blender [-b] [--factory-startup] -P blender_link_server.py      (env: ARCHITECT_AI_BLENDER_TOKEN, _PORT, _WORKDIR)

A small command server on 127.0.0.1: 4-byte big-endian length + JSON frames, the same framing as the ARCHITECT AI
MCP bridge. Only the commands below exist; there is no way to run code sent over the socket. File paths must lie
inside the link's work folder. In the Blender window (GUI) requests are queued by a listener thread and run on
Blender's main thread by a timer; in background mode the script serves in a loop until `quit`.
"""

import json
import math
import os
import queue
import socket
import struct
import threading
import time
import traceback

import bpy
from mathutils import Vector

TOKEN = os.environ.get("ARCHITECT_AI_BLENDER_TOKEN", "")
PORT = int(os.environ.get("ARCHITECT_AI_BLENDER_PORT", "9878"))
WORKDIR = os.path.realpath(os.environ.get("ARCHITECT_AI_BLENDER_WORKDIR", "."))
MAX_FRAME = 1 << 20
COMMANDS = {}
STOP = threading.Event()


def command(fn):
    COMMANDS[fn.__name__] = fn
    return fn


def inside(path):
    p = os.path.realpath(path)
    if not (p == WORKDIR or p.startswith(WORKDIR + os.sep)):
        raise PermissionError(f"path outside the link's work folder: {path}")
    return p


def measure():
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    size = [round((max(p[i] for p in pts) - min(p[i] for p in pts)) * 1000, 1) for i in range(3)] if pts else []
    return {"meshes": len(meshes), "size_mm": size, "materials": len(bpy.data.materials)}


@command
def ping(a):
    return {"blender": bpy.app.version_string, "background": bpy.app.background, "file": bpy.data.filepath,
            "objects": len(bpy.data.objects), "pid": os.getpid()}


@command
def import_obj(a):
    path = inside(a["path"])
    if a.get("replace", True):
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
    # SketchUp writes OBJ Z-up in inches (scale: metres per file unit)
    bpy.ops.wm.obj_import(filepath=path, global_scale=float(a.get("scale", 0.0254)), up_axis="Z", forward_axis="Y",
                          use_split_objects=True, use_split_groups=True)
    # SketchUp writes MTL colours in sRGB; Blender's importer takes them as linear, which washes every colour out
    # (walnut renders beige). Convert each imported base colour once.
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    fixed = 0
    for m in bpy.data.materials:
        p = m.node_tree and next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None)
        if p is None or m.get("architect_ai_linear") or p.inputs["Base Color"].is_linked:
            continue
        r, g, b, al = p.inputs["Base Color"].default_value
        p.inputs["Base Color"].default_value = (lin(r), lin(g), lin(b), al)
        m["architect_ai_linear"] = True
        fixed += 1
    return dict(measure(), colours_linearised=fixed)


@command
def camera(a):
    eye, target = Vector(a["eye_mm"]) / 1000.0, Vector(a["target_mm"]) / 1000.0
    cam = bpy.data.objects.get("ArchitectAI Camera")
    if cam is None:
        cam = bpy.data.objects.new("ArchitectAI Camera", bpy.data.cameras.new("ArchitectAI Camera"))
        bpy.context.scene.collection.objects.link(cam)
    cam.location = eye
    cam.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    cam.data.sensor_fit = "VERTICAL"  # SketchUp's field of view is vertical
    cam.data.angle = math.radians(float(a.get("fov", 35)))
    bpy.context.scene.camera = cam
    return {"location_mm": [round(v * 1000, 1) for v in cam.location], "fov": round(math.degrees(cam.data.angle), 3)}


def kelvin_rgb(k):
    """Approximate colour of a black body at k kelvin (Tanner Helland's fit), 0-1."""
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    return tuple(max(0.0, min(1.0, c / 255.0)) for c in (r, g, b))


@command
def lights(a):
    """Replace the link's lights: [{kind SPOT|POINT|AREA, location_mm, watts, kelvin, direction?, size_mm?, beam_deg?}]."""
    # the rig replaces any earlier link lights, including the first-render sun, and keeps only a faint sky
    for o in [o for o in bpy.data.objects if o.name.startswith(("ArchitectAI Light", "ArchitectAI Sun"))]:
        bpy.data.objects.remove(o, do_unlink=True)
    sc = bpy.context.scene
    sc.world = sc.world or bpy.data.worlds.new("ArchitectAI World")
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[1].default_value = float(a.get("ambient", 0.05))
    for i, l in enumerate(a["lights"]):
        kind = l["kind"].upper()
        if kind not in ("SPOT", "POINT", "AREA"):
            raise ValueError(f"light kind {kind}")
        d = bpy.data.lights.new(f"ArchitectAI Light {i + 1}", kind)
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
        o = bpy.data.objects.new(f"ArchitectAI Light {i + 1}", d)
        o.location = Vector(l["location_mm"]) / 1000.0
        o.rotation_euler = Vector(l.get("direction", [0, 0, -1])).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(o)
    return {"lights": len(a["lights"])}


PBR_INPUTS = {"roughness": "Roughness", "metallic": "Metallic", "transmission": "Transmission Weight", "sheen": "Sheen Weight",
              "coat": "Coat Weight", "ior": "IOR", "alpha": "Alpha"}


@command
def materials(a):
    """PBR presets by name: [[["oak", "walnut"], {"roughness": 0.45, ...}], ...]; keywords are plain text, not patterns."""
    hits = {}
    for words, values in a["presets"]:
        n = 0
        for m in bpy.data.materials:
            if not any(w.lower() in m.name.lower() for w in words):
                continue
            m.use_nodes = True
            p = next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None)
            if p is None:
                continue
            for k, v in values.items():
                if k in PBR_INPUTS and PBR_INPUTS[k] in p.inputs:
                    p.inputs[PBR_INPUTS[k]].default_value = float(v)
            n += 1
        hits[words[0]] = n
    # each material's relief (normal) and roughness images, wired beside its colour image (the same UVs)
    plain = lambda s: "".join(c for c in s.rsplit(".", 1)[0].lower() if c.isalnum()) if s.rsplit(".", 1)[-1].isdigit() else "".join(c for c in s.lower() if c.isalnum())
    by = {plain(m.name): m for m in bpy.data.materials}
    wired = 0
    for rec in a.get("maps", []):
        m = by.get(plain(rec.get("name", "")))
        if m is None or not m.use_nodes:
            continue
        nt = m.node_tree
        p = next((x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), None)
        if p is None or not p.inputs["Base Color"].is_linked:
            continue
        for key in ("normal", "rough"):
            if not rec.get(key):
                continue
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(inside(rec[key]), check_existing=True)
            t.image.colorspace_settings.name = "Non-Color"
            if key == "normal":
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nt.links.new(t.outputs["Color"], nm.inputs["Color"])
                nt.links.new(nm.outputs["Normal"], p.inputs["Normal"])
            else:
                nt.links.new(t.outputs["Color"], p.inputs["Roughness"])
        wired += 1
    return {"matched": hits, "relief": wired}


@command
def render(a):
    sc = bpy.context.scene
    if sc.camera is None:
        raise ValueError("no camera: send one with the camera command first")
    if not any(o.type == "LIGHT" for o in sc.objects):  # a sun and a soft sky, so a first render is never black
        sun = bpy.data.objects.new("ArchitectAI Sun", bpy.data.lights.new("ArchitectAI Sun", "SUN"))
        sun.data.energy = 3.0
        sun.rotation_euler = (math.radians(50), 0, math.radians(30))
        sc.collection.objects.link(sun)
        sc.world = sc.world or bpy.data.worlds.new("ArchitectAI World")
        sc.world.use_nodes = True
        bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs[0].default_value = (0.8, 0.82, 0.85, 1.0)
        bg.inputs[1].default_value = 0.8
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = int(a.get("samples", 16))
    sc.render.resolution_x, sc.render.resolution_y = int(a.get("width", 640)), int(a.get("height", 360))
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = inside(a["path"])
    sc.cycles.use_denoising = bool(a.get("denoise", True))
    sc.view_settings.exposure = max(-5.0, min(5.0, float(a.get("exposure", 0.0))))  # stops; clamped
    if a.get("view") in ("Standard", "Filmic", "AgX"):  # the display's tone curve: Standard keeps the materials' own colours
        try:
            sc.view_settings.view_transform = a["view"]
        except TypeError:
            pass
    t = time.time()
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(sc.render.filepath, check_existing=False)
    px = img.pixels[:]
    lum = [0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2] for i in range(0, len(px), 4 * 7)]
    bpy.data.images.remove(img)
    return {"path": sc.render.filepath, "seconds": round(time.time() - t, 2), "mean_luminance": round(sum(lum) / max(len(lum), 1), 4)}


@command
def save(a):
    bpy.ops.wm.save_as_mainfile(filepath=inside(a["path"]))
    return {"file": bpy.data.filepath}


@command
def open_file(a):
    bpy.ops.wm.open_mainfile(filepath=inside(a["path"]))
    return {"file": bpy.data.filepath, "objects": len(bpy.data.objects)}


@command
def scene_info(a):
    sc = bpy.context.scene
    return dict(measure(), camera=sc.camera.name if sc.camera else None, engine=sc.render.engine, objects=len(sc.objects))


def _quit_window():
    # a timer has no window context, and the plain operator asks to save first: give it a window, skip the prompt
    win = bpy.context.window_manager.windows[0]
    with bpy.context.temp_override(window=win, screen=win.screen):
        bpy.ops.wm.quit_blender("EXEC_DEFAULT")
    return None


@command
def quit(a):
    STOP.set()
    if not bpy.app.background:
        bpy.app.timers.register(_quit_window, first_interval=0.5)
    return {"quitting": True}


def run(req):
    """One request -> one reply dict; never raises."""
    if req.get("token") != TOKEN:
        return {"ok": False, "error": "invalid token"}
    fn = COMMANDS.get(req.get("command"))
    if fn is None:
        return {"ok": False, "error": f"unknown command: {req.get('command')} (allowed: {', '.join(sorted(COMMANDS))})"}
    try:
        return {"ok": True, "result": fn(req.get("args") or {})}
    except Exception as e:  # a failed command is reported, Blender keeps running
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-800:]}


def recv(c, n):
    data = b""
    while len(data) < n:
        chunk = c.recv(n - len(data))
        if not chunk:
            raise ConnectionError("closed")
        data += chunk
    return data


def read_request(c):
    n = struct.unpack(">I", recv(c, 4))[0]
    if n > MAX_FRAME:
        return None
    return json.loads(recv(c, n))


def reply(c, obj):
    data = json.dumps(obj).encode()
    c.sendall(struct.pack(">I", len(data)) + data)


def listen():
    srv = socket.create_server(("127.0.0.1", PORT))
    srv.settimeout(0.5)
    return srv


def serve_background():
    srv = listen()
    while not STOP.is_set():
        try:
            c, _ = srv.accept()
        except socket.timeout:
            continue
        with c:
            try:
                req = read_request(c)
                reply(c, run(req) if req is not None else {"ok": False, "error": "request too large"})
            except Exception as e:
                try:
                    reply(c, {"ok": False, "error": f"{type(e).__name__}: {e}"})
                except Exception:
                    pass
    srv.close()


JOBS = queue.Queue()


def serve_window():
    """GUI: a listener thread hands requests to Blender's main thread through a queue drained by a timer."""
    srv = listen()

    def listener():
        while not STOP.is_set():
            try:
                c, _ = srv.accept()
            except socket.timeout:
                continue
            try:
                req = read_request(c)
            except Exception:
                c.close()
                continue
            done = threading.Event()
            box = {}
            JOBS.put((req, box, done))
            done.wait(600)
            try:
                reply(c, box.get("reply", {"ok": False, "error": "timed out in Blender"}))
            finally:
                c.close()
        srv.close()

    def drain():
        while not JOBS.empty():
            req, box, done = JOBS.get()
            box["reply"] = run(req) if req is not None else {"ok": False, "error": "request too large"}
            done.set()
        return None if STOP.is_set() else 0.05

    threading.Thread(target=listener, daemon=True).start()
    bpy.app.timers.register(drain, persistent=True)


if bpy.app.background:
    serve_background()
else:
    serve_window()
