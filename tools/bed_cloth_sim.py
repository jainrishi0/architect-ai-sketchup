"""Real cloth for the platform bed (bedroom 39): drops a coverlet sheet and the throw onto the bed collision mesh in windowless Blender.
usage: blender -b -P tools/bed_cloth_sim.py -- OUT_DIR [json-overrides]   -> OUT_DIR/duvet_raw.npz, throw_raw.npz (verts in mm, bed-local frame, tris)
Then tools/bed_cloth_bake.py decimates (Open3D) into engine/architect_engine/assets/bed_cloth/*.npz that platform_bed loads."""
import bpy, bmesh, sys, json, math, numpy as np
argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
P = dict(mw=1850.0, ml=1900.0, fm_x=180.0, fm_y=220.0, fm_yb=53.9, ft=213.0, mt=418.4, mer=65.7, tw=691.0, tl=2121.4, rx=0.623, ry=420.6, rang=-11.3,
         ce0=0.622, ce1=0.311, dd=200.0, cx1=1.0, hb_y0=127.4,
         cov_h=70.0, cov_shrink=0.0, cov_pin=0.0, cov_x_extra=1.0, thr_h=60.0, thr_shrink=0.0, frames=90, quality=10, cov_mass=0.25, thr_mass=0.35,
         cov_bend=0.8, thr_bend=2.0, cov_res=24.0, thr_res=24.0,
         cov_full=1, cov_round=240.0, cov_foot=200.0, cov_fold_amp=14.0, cov_fold_wl=170.0, thr_comp=1.16, thr_pleat_amp=12.0, thr_pleat_wl=92.0, thr_over=260.0, cov_dist=4.0, cov_selfd=3.0, thr_dist=4.0, smooth_hem=1)
if len(argv) > 1:
    P.update(json.loads(argv[1]))
K = 0.001
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, int(P["frames"])


def mk(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(c * K for c in v) for v in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


def box(name, x0, y0, z0, x1, y1, z1, bevel=0.0):
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    ob = mk(name, v, f)
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(ob.data); bm.free()
    if bevel:
        m = ob.modifiers.new("b", "BEVEL")
        m.width = bevel * K
        m.segments = 4
        m.limit_method = "NONE"
    return ob


def collide(ob, thick=0.003):
    ob.modifiers.new("col", "COLLISION")
    c = ob.collision
    c.thickness_outer = thick
    c.thickness_inner = 0.002
    c.use_culling = False
    c.damping = 0.5
    c.cloth_friction = float(P.get('fric', 80.0))


mw, ml, fx, fy = P["mw"], P["ml"], P["fm_x"], P["fm_y"]
BW, BD = mw + 2 * fx, ml + fy + P["fm_yb"]
ft, mt = P["ft"], P["mt"]
for ob in (box("tray", 0, 0, 0, BW, BD, ft, 60), box("mat", fx, fy, ft - 60, fx + mw, fy + ml, mt, P["mer"] * 0.9), box("head", -300, BD + 20, 0, BW + 300, BD + 140, 1190)):
    collide(ob)
collide(box("floor", -3000, -3000, -60, 6000, 6000, 0))


def sheet(name, x0, x1, y0, y1, z, res, inside=None):
    nx, ny = int((x1 - x0) / res), int((y1 - y0) / res)
    bm = bmesh.new()
    vs = [[bm.verts.new(((x0 + (x1 - x0) * i / nx) * K, (y0 + (y1 - y0) * j / ny) * K, z * K)) for j in range(ny + 1)] for i in range(nx + 1)]
    for i in range(nx):
        for j in range(ny):
            cx_, cy_ = x0 + (x1 - x0) * (i + .5) / nx, y0 + (y1 - y0) * (j + .5) / ny
            if inside is None or inside(cx_, cy_):
                bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


def rr_ray(dx, dy, a, b, R):
    """distance from the centre to the rounded rectangle (half sizes a, b, corner radius R) along unit direction (dx, dy)"""
    t = min(a / abs(dx) if abs(dx) > 1e-9 else 1e9, b / abs(dy) if abs(dy) > 1e-9 else 1e9)
    hx, hy = abs(t * dx), abs(t * dy)
    if hx > a - R and hy > b - R:
        cx_, cy_ = a - R, b - R
        dc = abs(dx) * cx_ + abs(dy) * cy_
        t = dc + math.sqrt(max(dc * dc - cx_ * cx_ - cy_ * cy_ + R * R, 0.0))
    return t


def sheet_rr(name, x0, x1, y0, y1, z, res, R):
    """a full rectangular grid pulled onto a rounded rectangle along rays from its centre: a smooth hem, not the stair-stepped edge a cell mask leaves"""
    nx, ny = int((x1 - x0) / res), int((y1 - y0) / res)
    cx0, cy0, a, b = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    bm = bmesh.new()
    vs = []
    for i in range(nx + 1):
        row = []
        for j in range(ny + 1):
            px, py = x0 + (x1 - x0) * i / nx - cx0, y0 + (y1 - y0) * j / ny - cy0
            r = math.hypot(px, py)
            if r > 1e-6:
                k = rr_ray(px / r, py / r, a, b, R) / rr_ray(px / r, py / r, a, b, 0.0)
                px, py = px * k, py * k
            row.append(bm.verts.new(((cx0 + px) * K, (cy0 + py) * K, z * K)))
        vs.append(row)
    for i in range(nx):
        for j in range(ny):
            bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


def cloth(ob, mass, bend, shrink, pin_fn=None, dist=None, selfd=None):
    m = ob.modifiers.new("cloth", "CLOTH")
    s = m.settings
    s.quality = int(P["quality"])
    s.mass = mass
    s.bending_stiffness = bend
    s.tension_stiffness = 15
    s.compression_stiffness = 15
    s.shear_stiffness = 15
    s.shrink_min = shrink
    s.air_damping = 1.0
    m.collision_settings.use_collision = True
    m.collision_settings.distance_min = (dist if dist is not None else 4.0) * K
    m.collision_settings.collision_quality = 4
    m.collision_settings.use_self_collision = bool(P.get("selfcol", 1))
    m.collision_settings.self_distance_min = (selfd if selfd is not None else 3.0) * K
    if pin_fn:
        vg = ob.vertex_groups.new(name="pin")
        for v in ob.data.vertices:
            w = pin_fn(v.co.x / K, v.co.y / K)
            if w > 0:
                vg.add([v.index], w, "REPLACE")
        s.vertex_group_mass = "pin"
        s.pin_stiffness = 1.0
    sc.frame_set(1)


def baked(ob):
    for i in range(1, sc.frame_end + 1):  # the cloth cache must be stepped frame by frame
        sc.frame_set(i)
        bpy.context.view_layer.update()
        if P.get("dbg"):
            e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            zs = [q.co.z / K for q in e.vertices]; xs = [q.co.x / K for q in e.vertices]; print("DBG", ob.name, i, round(min(zs)), round(max(zs)), "x", round(min(xs)), round(max(xs)), flush=True)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    v = np.array([(p.co.x / K, p.co.y / K, p.co.z / K) for p in me.vertices], np.float32)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    f = np.array([[l.vert.index for l in t.loops] for t in bm.faces], np.int32)
    bm.free()
    ev.to_mesh_clear()
    return v, f


def freeze(ob):
    v, f = baked(ob)
    ob.modifiers.remove(ob.modifiers["cloth"])
    ob.data.clear_geometry()
    ob.data.from_pydata([tuple(c * K for c in p) for p in v], [], f.tolist())
    ob.data.update()
    if not P.get("nofreezecol"):
        collide(ob)
    return v, f


X0, Y0 = fx, fy
xa, xb, ya, yb = X0 - 6.0, X0 + mw * P["cx1"] + 6.0, Y0 - 6.0, Y0 + ml - 20.0
DD = P["dd"]


def y_edge(x):
    return Y0 + ml * (P["ce0"] - P["ce1"] * (x - X0) / mw) + 55 * math.sin(x / 75 + 0.4) + 28 * math.sin(x / 33 + 1.7)


ex = P["cov_x_extra"]
if P["cov_full"]:  # round 8: the duvet covers the whole mattress and hangs over the foot and both sides (no tan block showing at the foot)
    X1, X2, Y1, Y2, RR = xa - DD * ex, xb + DD * ex, ya - P["cov_foot"], yb, P["cov_round"]

    def rounded(x, y):  # corners cut to a radius: a square sheet's corners bunch into the torn flaps seen in round 7
        cx_, cy_ = min(max(x, X1 + RR), X2 - RR), min(max(y, Y1 + RR), Y2 - RR)
        return (x - cx_) ** 2 + (y - cy_) ** 2 <= RR * RR
    ob = sheet_rr("duvet", X1, X2, Y1, Y2, mt + P["cov_h"], P["cov_res"], RR) if P["smooth_hem"] else sheet("duvet", X1, X2, Y1, Y2, mt + P["cov_h"], P["cov_res"], rounded)
    for v in ob.data.vertices:  # soft long rolls along the bed (1-D seed, not 2-D bumps: those baked into bubbles) + a slow sag
        x, y = v.co.x / K, v.co.y / K
        v.co.z += (P["cov_fold_amp"] * math.sin(x / P["cov_fold_wl"] * math.pi + 0.3 * math.sin(y / 400)) + 0.5 * P["cov_fold_amp"] * math.sin(x / (0.43 * P["cov_fold_wl"]) + 1.1 + y / 900)) * K
else:
    ob = sheet("duvet", xa - DD * ex, xb + DD * ex, ya, yb, mt + P["cov_h"], P["cov_res"], lambda x, y: y > y_edge(x) - 40)
    for v in ob.data.vertices:  # wavy start so the cloth buckles into folds
        x, y = v.co.x / K, v.co.y / K
        v.co.z += (22 * math.sin(x / 210 + y / 330) + 14 * math.sin(x / 95 - y / 150 + 1.1)) * K
cloth(ob, P["cov_mass"], P["cov_bend"], P["cov_shrink"], (lambda x, y: P["cov_pin"] if y > yb - 60 and xa < x < xb else 0.0) if P["cov_pin"] > 0 else None, P["cov_dist"], P["cov_selfd"])
dv, df = freeze(ob) if P["cov_full"] else (None, None)  # the duvet settles first, then the throw falls onto the finished duvet
if not P["cov_full"]:
    collide(ob)  # the throw rests on the coverlet while both fall
tw, tl = P["tw"], P["tl"]
cx, cy = X0 + mw * P["rx"], Y0 + P["ry"]
ang = math.radians(P["rang"])
c, s = math.cos(ang), math.sin(ang)
TC = P["thr_comp"] if P["cov_full"] else 1.0  # the throw starts gathered into parallel pleats: the longer cloth is squeezed into the same span, so the folds are real slack
tl0 = tl * TC
t = sheet("throw", 0, tl0, 0, tw, 0, P["thr_res"])
for v in t.data.vertices:
    u, w = v.co.x / K, v.co.y / K
    taper = 0.7 + 0.3 * min(1.0, min(u, tl0 - u) / 450.0)
    w2 = tw / 2 + (w - tw / 2) * taper
    uu = (u - tl0 / 2) / TC  # plan position, compressed
    x, y = cx + uu * c - (w2 - tw / 2) * s, cy + uu * s + (w2 - tw / 2) * c
    z = mt + P["thr_h"] + (P["thr_pleat_amp"] * math.sin(u / P["thr_pleat_wl"] * 2 * math.pi) if P["cov_full"] else 0) + 9 * math.sin(w / 130 * math.pi) + 10 * math.sin(u / 420)
    v.co = (x * K, y * K, z * K)
cloth(t, P["thr_mass"], P["thr_bend"], P["thr_shrink"], None, P["thr_dist"], P["cov_selfd"])
if dv is None:
    dv, df = baked(ob)
tv, tf = baked(t)
np.savez(OUT + "/duvet_raw.npz", verts=dv, faces=df)
np.savez(OUT + "/throw_raw.npz", verts=tv, faces=tf)
print("DONE", len(dv), len(df), len(tv), len(tf))
