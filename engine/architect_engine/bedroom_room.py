"""Room level of the "Beige glass-wardrobe bedroom" recipe (owner reference 39): turns the bed, the bedsides and the space around
them into the recipe (platform bed, bust block, drum bedside with lamp, ribbed rug, oval bench, loop pendant, opal globe string).
cad_house._panelling calls `apply_room` once per room whose design says panels = "beige_glass_bedroom"; the bed wall itself is
the treatment registered by bedroom_suite. Nothing here moves a wall, window, door, beam or column: the pieces are replaced in
place, and anything that does not fit the room is skipped and reported."""

import math

from . import bedroom_furn as BF
from .furniture import parts as P
from . import bedroom_suite as BS  # registers the treatment

RECIPE = BS.RECIPE


# Measured on the reference photo (tools/photo_match: level shifted-lens camera from the photo's own vanishing points, MoGe-2 metric depth for the
# scale, SAM 2.1 masks for the fit). Positions are in the bed's own frame, mm from its origin (the foot-left corner of the frame; x across the bed
# toward the window side, y toward the bed wall).
PIECE_AT = {"bust": (-834.0, 2337.0), "drum": (2588.4, 1918.6), "bench": (775.0, -700.0), "pendant": (1089.0, 450.0)}
BENCH_YAW = 0.0
GLOBES = ((-510.0, 2347.0, (1981, 1791, 1602)), (-763.0, 2347.0, (1337, 1138)))  # two strings in front of the black glass: (x, y, globe centres above the floor)
GLOBE_R = 90.0
RUG = (-285.0, -703.0, 2837.5, 1734.5)  # the rug's rectangle (x0, y0, x1, y1): 0.36 m past the bed frame on the wardrobe side, 0.74 m on the window side, 0.7 m past the foot


def _local_to_world(origin, rot_deg, lx, ly):
    c, s = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    return (origin[0] + lx * c - ly * s, origin[1] + lx * s + ly * c)


def fit_rect(poly, centre, back, w, d_front, d_back, margin=70.0, steps=24):
    """Largest rectangle (width across, d_front toward the room, d_back toward the bed wall) around `centre`, shrunk until it sits
    inside the shapely polygon `poly` with `margin`. back = unit vector toward the bed wall. Returns (w, d_front, d_back) or None."""
    from shapely.geometry import Polygon as SP
    inner = poly.buffer(-margin)
    side = (-back[1], back[0])
    for k in range(steps + 1):
        f = 1 - k * 0.5 / steps
        ww, df, db = w * f, d_front * f, d_back
        pts = [(centre[0] + side[0] * sx * ww / 2 - back[0] * sy, centre[1] + side[1] * sx * ww / 2 - back[1] * sy)
               for sx, sy in ((-1, df), (1, df), (1, -db), (-1, -db))]
        if inner.contains(SP(pts)):
            return ww, df, db
    return None


def _foot(op, tree_bounds):
    """Plan footprint (shapely polygon) of a furniture op."""
    from shapely.geometry import Polygon as SP
    lo, hi = tree_bounds(op["tree"])
    c, s = math.cos(math.radians(op["rot"])), math.sin(math.radians(op["rot"]))
    return SP([(x * c - y * s + op["at"][0], x * s + y * c + op["at"][1]) for x, y in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]).buffer(0)


def _centre(op, tree_bounds):
    lo, hi = tree_bounds(op["tree"])
    c, s = math.cos(math.radians(op["rot"])), math.sin(math.radians(op["rot"]))
    mx, my = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    return (op["at"][0] + mx * c - my * s, op["at"][1] + mx * s + my * c), (lo, hi)


def furr_for(face, a, nn):
    """How far the bed-wall panels stand in front of the structural wall: BS.FURR, or 0 when the room (depth from the wall line `a` along `nn`, the
    way into the room) is too shallow to give it up (the wardrobe then stands flush in front of the wall)."""
    return BS.furring_for(max((x - a[0]) * nn[0] + (y - a[1]) * nn[1] for x, y in face))


def apply_room(ops, zone, floor_z, bed_op, side_ops, wardrobe_dir, back, poly, ceil_top, place, lod=2, ceiling_drop=0.0, furr=None):
    """ops: the house op list (appended to). bed_op / side_ops: the furniture ops of the room's bed and bedsides (replaced in
    place). wardrobe_dir: unit vector along the bed wall toward the wardrobe end (the bedside on that side becomes the bust
    block, the other the drum bedside with the lamp). back: unit vector from the bed to its wall. poly: shapely room polygon.
    ceil_top: z of the ceiling the pendants hang from. place(tree, centre, back, z) is cad_house.place. Returns notes (what was
    skipped or fitted)."""
    from shapely.geometry import Point as Pt
    from .furniture.catalog import tree_bounds
    notes = []
    if bed_op is None:
        return ["no bed in the room: only the wall of the recipe was built"]
    centre, (lo, hi) = _centre(bed_op, tree_bounds)
    ew, ed = hi[0] - lo[0], hi[1] - lo[1]
    fu = furr or 0.0  # finish_room passes the furring decided for the room
    tree = BF.platform_bed(BF.BED["mw"], BF.BED["ml"], lod)  # always the measured bed: every other piece is placed from its frame
    nlo0, nhi0 = tree_bounds(tree)
    # the old bed's back stood on the structural wall; the new bed's back stands on the panel plane (fu in front of it), whatever its depth is
    shift = ed / 2 - fu - (nhi0[1] - nlo0[1]) / 2
    centre = (centre[0] + back[0] * shift, centre[1] + back[1] * shift)
    nb = place(tree, centre, back, floor_z + 16)  # the bed stands on the rug
    # the bed's FRAME, not its wider back pad, is centred on the plan bed's axis (photo: the frame's middle is the beige field's middle)
    tlo, thi = tree_bounds(next(n for n, _ in P.walk(tree) if n["name"] == "Bed tray"))
    nb["at"] = [round(v, 2) for v in (*_local_to_world(nb["at"], nb["rot"], (nlo0[0] + nhi0[0]) / 2 - (tlo[0] + thi[0]) / 2, 0.0), nb["at"][2])]
    if not poly.buffer(30).contains(_foot({"tree": tree, "at": nb["at"], "rot": nb["rot"]}, tree_bounds)):
        return ["the bed of the recipe (2.2 m frame, 2.9 m headboard) does not fit this room: the bed and bedsides of the plan are kept"]
    bed_op.update({k: nb[k] for k in ("tree", "name", "at", "rot")})
    bed_op["name"] = "Platform bed"
    nlo, nhi = tree_bounds(tree)
    bw_, bd_ = nhi[0] - nlo[0], nhi[1] - nlo[1]
    side = (-back[1], back[0])
    over = max(0.0, (bw_ - ew) / 2)
    bust_at = None
    for op in side_ops:
        wc, (lo2, hi2) = _centre(op, tree_bounds)
        wc = (wc[0] - back[0] * fu, wc[1] - back[1] * fu)
        sgn = 1 if (wc[0] - centre[0]) * side[0] + (wc[1] - centre[1]) * side[1] > 0 else -1
        toward = (side[0] * sgn) * wardrobe_dir[0] + (side[1] * sgn) * wardrobe_dir[1] > 0
        tr = BF.bust_block(lod) if toward else BF.bedside_drum(BF.DRUM["r"], BF.DRUM["h"], lod)  # the measured drum, not the plan bedside's width
        tb = tree_bounds(tr)
        half = (tb[1][0] - tb[0][0]) / 2
        along = (wc[0] - centre[0]) * side[0] + (wc[1] - centre[1]) * side[1]
        # the drum hugs the tray (width mw + 300), 30 clear of its edge (photo: drum and lamp right beside the bed); the bust pad on the wardrobe side
        # touches the back pad's edge instead (photo: the pad wraps behind the bedsides, the bust pad stands against its left end)
        off = (bw_ / 2 + half + 20) if toward else ((BF.BED["mw"] + 300) / 2 + half + 30)
        nc = (wc[0] + side[0] * (sgn * off - along), wc[1] + side[1] * (sgn * off - along))
        if not poly.buffer(-60).contains(Pt(nc)):
            nc = wc
        no = place(tr, nc, back, floor_z)
        pa = _local_to_world(nb["at"], nb["rot"], *PIECE_AT["bust" if toward else "drum"])
        if poly.buffer(-60).contains(Pt(pa)):
            no["at"] = [round(pa[0], 2), round(pa[1], 2), no["at"][2]]
            nc = pa
        op.update({k: no[k] for k in ("tree", "name", "at", "rot")})
        op["name"] = "Bedside - bust block" if toward else "Bedside - round drum with lamp"
        if toward:
            bust_at = nc
    top = ceil_top - ceiling_drop
    here = lambda lx, ly: _local_to_world(nb["at"], nb["rot"], lx, ly)  # noqa: E731  a measured bed-frame position in the plan
    rx0, ry0, rx1, ry1 = RUG
    rc = here((rx0 + rx1) / 2, (ry0 + ry1) / 2)
    half = (ry1 - ry0) / 2
    fr = None
    for db_ in (half, half - 200, half - 400, half - 600):  # the rug runs past the foot and under the bench; the back edge gives way first
        fr = fit_rect(poly, rc, back, rx1 - rx0, half, db_, steps=10)
        if fr and fr[1] >= half - 300:
            break
    if fr:
        ww, df, db = fr
        rug = BF.rug_ribbed(ww, df + db, lod)
        mid = (rc[0] + back[0] * (db - df) / 2, rc[1] + back[1] * (db - df) / 2)  # centre of [rc - df toward the room, rc + db toward the wall]
        op = place(rug, mid, back, floor_z + 1)
        ops.append({**op, "name": "Rug - ribbed oat", "tag": "AI Soft furnishings", "_zone": zone,
                    "item": {"type": "part", "category": "Soft furnishings - rug", "kind": "rug"}})
        if (round(ww), round(df + db)) != (round(rx1 - rx0), round(ry1 - ry0)):
            notes.append(f"rug fitted to the room: {round(ww)} x {round(df + db)} mm")
    else:
        notes.append("rug skipped: room too tight")
    bench = BF.bench_oval(lod, 3000, 3000)  # its size is the measured one (BF.BENCH)
    pb = here(*PIECE_AT["bench"])
    blo, bhi = tree_bounds(bench)
    bc = _local_to_world(pb, nb["rot"] + BENCH_YAW, (blo[0] + bhi[0]) / 2, (blo[1] + bhi[1]) / 2)
    if poly.buffer(-300).contains(Pt(bc)):
        ops.append({"op": "furniture", "tree": bench, "name": "Bench - oval boucle", "at": [round(pb[0], 2), round(pb[1], 2), floor_z + 1],
                    "rot": round(nb["rot"] + BENCH_YAW, 2), "tag": "AI Furniture", "_zone": zone,
                    "item": {"type": "furniture", "template": "bench_boucle", "status": "fixture"}})
    else:
        notes.append("bench skipped: no room at the foot of the bed")
    pc = here(*PIECE_AT["pendant"])  # the middle of the pendant's four ceiling points
    if not poly.buffer(-300).contains(Pt(pc)):
        pc = centre
    ops.append({"op": "furniture", "tree": BF.loop_pendant(1000.0, 0, lod), "name": "Pendant - loop", "at": [round(pc[0], 1), round(pc[1], 1), round(top, 1)],
                "rot": round(nb["rot"], 1), "tag": "AI Lighting & Electrical", "_zone": zone,
                "item": {"type": "item", "category": "Lighting - pendant", "kind": "lighting"}})
    if bust_at:
        for gx, gy, hs in GLOBES:  # two cords of opal globes in front of the black glass, beside the bust pad
            gp = here(gx, gy)
            if not poly.buffer(-40).contains(Pt(gp)):
                continue
            cs = tuple(max(120.0, top - (floor_z + h)) for h in hs)
            ops.append({"op": "furniture", "tree": BF.globe_string(cs, GLOBE_R), "name": "Pendant - opal globe string",
                        "at": [round(gp[0], 1), round(gp[1], 1), round(top, 1)], "rot": 0,
                        "tag": "AI Lighting & Electrical", "_zone": zone, "item": {"type": "item", "category": "Lighting - pendant", "kind": "lighting"}})
    return notes


def keepouts(openings, quads, a, u, t0, nn, face):
    """Doors, windows and passages of a room as keep-out rectangles (x0, x1, d0, d1) in the bed wall's frame (x along the wall from t0, d in front of
    it): the opening grown by 150 mm, and a door by its own width on both sides (its leaf swings inside that square). Only those that touch the room."""
    from shapely.geometry import Polygon as SP
    room = SP(face).buffer(300)
    out = []
    for o, q in zip(openings, quads):
        pg = SP(q).buffer(o["width"] if o.get("kind") == "door" else 150.0, join_style=2)
        if not pg.intersects(room):
            continue
        xs = [((x - a[0]) * u[0] + (y - a[1]) * u[1]) - t0 for x, y in pg.exterior.coords]
        ds = [((x - a[0]) * nn[0] + (y - a[1]) * nn[1]) for x, y in pg.exterior.coords]
        out.append((min(xs), max(xs), min(ds), max(ds)))
    return out


def wall_kw(rbeds, a, u, t0, nn=None, over=190.0, face=None, openings=None, quads=None, notes=None):
    """Keyword arguments for the bed wall generator: where the bed (with its wider headboard) stands along the feature span."""
    best = None
    for foot in rbeds:
        ts = [((x - a[0]) * u[0] + (y - a[1]) * u[1]) - t0 for x, y in foot.exterior.coords]
        if best is None or (max(ts) - min(ts)) > (best[1] - best[0]):
            best = (min(ts), max(ts))
    kw = {} if best is None else {"bed_x0": best[0] - over, "bed_x1": best[1] + over}
    if face is not None and nn is not None:
        kw["furr"] = furr_for(face, a, nn)
        if openings:  # the return, pillar and ceiling step never stand on a door, window or swing
            kw["keepout"] = keepouts(openings, quads, a, u, t0, nn, face)
            kw["notes"] = notes
    return kw


_CLUTTER = ("Table lamp", "Books", "Bowl", "Wall light - bedside", "Pendant - bedside", "Vase")


REFLECTION_TAG = "AI Mirror reflections"  # hide this tag in renders: the real (PBR) mirror reflects there
_SKIP_REFLECT = ("Mirror", "Floor finish", "Wall finish", "Ceiling", "Cove", "False ceiling", "Skirting", "Cornice", "Plinth", "Track light")


REFLECTION_FACE_CAP = 8000  # a reflection is a picture of the room, not the room: SketchUp hangs with 50k extra faces behind translucent glass


def reflection_op(ops, zone, q, nm, cap=REFLECTION_FACE_CAP):
    """A mirror image of everything in the room (furniture, feature wall, rug, lights) across the mirror plane through point q with unit normal nm
    (pointing into the room), baked into world-space meshes (faces reversed so they stay outward), on its own tag. It is kept light: detailed meshes
    are thinned by vertex clustering and, while the total is over `cap` faces, the heaviest groups become bounding-box proxies. The copy lies behind
    the mirror, so it is only visible through translucent glass over an open back (mirror_bronze_* alpha). Returns an op or None."""
    from .furniture import geom as g
    from .furniture.catalog import world_meshes
    groups = {}
    for o in ops:
        if o.get("_zone") != zone or not o.get("tree") or o["name"].startswith(_SKIP_REFLECT) or o.get("tag") == REFLECTION_TAG:
            continue
        c, s_ = math.cos(math.radians(o.get("rot") or 0)), math.sin(math.radians(o.get("rot") or 0))
        at = o["at"]
        for node, vs, fs in world_meshes(o["tree"]):
            pts = []
            for v in vs:
                x, y, z = v[0] * c - v[1] * s_ + at[0], v[0] * s_ + v[1] * c + at[1], v[2] + at[2]
                d = (x - q[0]) * nm[0] + (y - q[1]) * nm[1]
                pts.append((x - 2 * d * nm[0], y - 2 * d * nm[1], z))
            key = (node["name"], json_key(node.get("material")))
            grp = groups.setdefault(key, [node.get("material"), []])
            grp[1].append((pts, fs))

    def build(pairs, snap):
        m = g.Mesh()
        for pts, fs in pairs:
            q_ = [tuple(round(c_ / snap) * snap for c_ in p) for p in pts] if snap else pts
            for f in fs:
                m.poly([q_[i] for i in reversed(f)])
        return m

    def proxy(pairs):
        xs = [p[0] for pts, _ in pairs for p in pts]; ys = [p[1] for pts, _ in pairs for p in pts]; zs = [p[2] for pts, _ in pairs for p in pts]
        m = g.Mesh()
        m.v, m.f = [], []
        bx = g.box(min(xs), min(ys), min(zs), max(xs) + 0.5, max(ys) + 0.5, max(zs) + 0.5)
        return bx

    built = {}
    for key, (mat, pairs) in groups.items():
        n = sum(len(fs) for _, fs in pairs)
        built[key] = [mat, build(pairs, 60.0 if n > 600 else 0.0), pairs]
    total = sum(len(v[1].f) for v in built.values())
    for key in sorted(built, key=lambda k: -len(built[k][1].f)):
        if total <= cap:
            break
        mat, m, pairs = built[key]
        if len(m.f) > 12:
            px = proxy(pairs)
            total += len(px.f) - len(m.f)
            built[key][1] = px
    kids = [P.node(name, [(m, False)], material=mat, role="reflection") for (name, _k), (mat, m, _p) in built.items() if m.f]
    if not kids:
        return None
    return {"op": "furniture", "tree": P.node("Mirror reflection", [], children=kids, role="reflection"), "name": "Mirror reflection", "at": [0, 0, 0], "rot": 0,
            "tag": REFLECTION_TAG, "_zone": zone, "item": {"type": "part", "category": "Mirror reflection", "kind": "finish"}}


def json_key(x):
    import json
    return json.dumps(x, sort_keys=True, default=str)


def finish_room(ops, zone, floor_z, H, feature, todo, face, dec, place, lod, tree_bounds, build, wall_notes=None):
    """Called by cad_house._panelling after the bed wall of a recipe room is placed. Replaces the bed and bedsides, adds rug, bench,
    loop pendant and globe string, clears the small items the plan put on the old bedsides, and puts the full-height wall mirror on
    the free span at the wardrobe end. feature / todo: (a, u, nn, t0, t1, score) spans. Returns the notes for the report."""
    from shapely.geometry import Polygon as SP
    a, u, nn, t0, t1, _s = feature
    back = (-nn[0], -nn[1])
    zp = SP([(a[0] + u[0] * t0, a[1] + u[1] * t0), (a[0] + u[0] * t1, a[1] + u[1] * t1),
             (a[0] + u[0] * t1 + nn[0] * 700, a[1] + u[1] * t1 + nn[1] * 700), (a[0] + u[0] * t0 + nn[0] * 700, a[1] + u[1] * t0 + nn[1] * 700)])
    ops[:] = [o for o in ops if not (o.get("_zone") == zone and o["name"].startswith(("Potted plant", "Wall art")) and o.get("tree") and zp.intersects(_foot(o, tree_bounds)))]
    mine = [o for o in ops if o.get("_zone") == zone and o.get("op") == "furniture" and o.get("tree")]
    bed = next((o for o in mine if (o["tree"].get("role") or "") == "bed" and "bedside" not in o["name"].lower()), None)
    sides = [o for o in mine if "bedside" in o["name"].lower() and not o["name"].startswith(("Pendant", "Wall light"))]
    drop = 0.0  # this recipe's ceiling is flat (cad_house forces it): the pendants and the downlight trims sit on the slab face
    fu = furr_for(face, a, nn)
    notes = list(wall_notes or []) + BR_apply(ops, zone, floor_z, bed, sides, (-u[0], -u[1]), back, SP(face).buffer(0), floor_z + H, place, lod, drop, fu)
    near = _centre(bed, tree_bounds)[0] if bed else None
    gone = [o for o in ops if o.get("_zone") == zone and o["name"].startswith(("Rug ", "Track light")) and not o["name"].startswith("Rug - ribbed")]
    if gone:  # the plan's own rug and the feature wall's track light: the recipe brings its own rug, and the wall is washed by its LED reveals
        ops[:] = [o for o in ops if not any(o is g for g in gone)]
        notes.append(f"replaced {len(gone)} plan rug / track light item(s)")
    if near:
        import math as _m
        keep = [o for o in ops if not (o.get("_zone") == zone and o["name"].startswith(_CLUTTER) and _m.dist(o["at"][:2], near) < 2200)]
        if len(keep) != len(ops):
            notes.append(f"removed {len(ops) - len(keep)} small items the plan had put on the old bedsides")
            ops[:] = keep
    perp = [x for x in todo if x is not feature and abs(x[1][0] * u[0] + x[1][1] * u[1]) < 0.3 and x[4] - x[3] >= 1200]
    def side_of(x):  # where the side wall stands along the bed wall's direction: smallest = the wardrobe end (left when facing the wall)
        return (x[0][0] - a[0]) * u[0] + (x[0][1] - a[1]) * u[1]
    perp.sort(key=side_of)

    def put_on(span, t_a, t_b, tree, name, tag, item):
        am, um, nm = span[0], span[1], span[2]
        lo_, hi_ = tree_bounds(tree)
        off = max(10.0, (hi_[1] - lo_[1]) / 2 - 4.5)
        tm = (t_a + t_b) / 2
        centre = (am[0] + um[0] * tm + nm[0] * off, am[1] + um[1] * tm + nm[1] * off)
        op = place(tree, centre, (-nm[0], -nm[1]), floor_z)
        op["at"][2] = floor_z
        op.update({"name": name, "tag": tag, "_zone": zone, "item": item})
        ops.append(op)

    wall_op = next((o for o in ops if o.get("_zone") == zone and o["name"].startswith("Feature wall")), None)
    has_w = bool(wall_op) and any(n["name"] == "Glass wardrobe with contents" for n, _ in P.walk(wall_op["tree"]))
    has_p = bool(wall_op) and any(n["name"] == "Fabric pillar" for n, _ in P.walk(wall_op["tree"]))
    used_span = None
    # the glass wardrobe is the return wing at the left end of the bed wall (bedroom_suite.bed_wall), never a separate side-wall piece
    if not has_w and not any("wardrobe return not built" in n_ for n_ in notes):
        notes.append('glass wardrobe not built: the bed wall is too short for the black glass and the wardrobe return beside the bed')
    mirror_sp = perp[0] if len(perp) >= 2 else None  # with two free side walls the mirror takes the wardrobe-end one (left, as in the reference)
    used_span = None
    mirrors = [x for x in perp if x is not used_span]
    mirror_plane = None
    if mirrors:
        sp = mirror_sp or mirrors[0]
        m0, m1 = sp[3], sp[4]
        if has_p and side_of(sp) < (t0 + t1) / 2:  # the wardrobe return and its pillar stand at this end: the mirror stops at the pillar
            keep = BS.WARD["pillar_near"] + BS.WARD["pillar_w"]
            dn = sp[1][0] * nn[0] + sp[1][1] * nn[1]  # how fast walking the span leaves the bed wall
            d0 = (sp[0][0] - a[0]) * nn[0] + (sp[0][1] - a[1]) * nn[1]
            if dn > 0.5:
                m0 = max(m0, (keep - d0) / dn)
            elif dn < -0.5:
                m1 = min(m1, (keep - d0) / dn)
        Lm = max(m1 - m0, 300.0)  # the side wall up to the pillar, floor to ceiling
        put_on(sp, (m0 + m1) / 2 - Lm / 2, (m0 + m1) / 2 + Lm / 2, build("wall_mirror", Lm, H, lod), "Mirror - full height", "AI Decor",
               {"type": "part", "category": "Finish - full-height wall mirror", "kind": "finish"})
        qa = ((sp[0][0] + sp[1][0] * ((m0 + m1) / 2) + sp[2][0] * 14.0), (sp[0][1] + sp[1][1] * ((m0 + m1) / 2) + sp[2][1] * 14.0))
        mirror_plane = (qa, sp[2])
    else:
        notes.append("wall mirror skipped: no free perpendicular wall of 1.2 m")
    top = floor_z + H - drop
    from . import arch_treatments as AT  # paired recessed downlights at both ends of the bed wall, as in the reference
    from .furniture.catalog import tree_bounds as _tb  # noqa: F401
    from shapely.geometry import Point as _Pt
    depth = max((x - a[0]) * nn[0] + (y - a[1]) * nn[1] for x, y in face)
    # two pairs of white-bezel downlights as in the photo: one over the wardrobe-side middle of the room, one nearer the bed wall on the window side
    for fr_t, fr_d in ((0.295, 0.48), (0.806, 0.112)):  # measured: 2.95 m and 0.69 m from the bed wall
        for k in (0, 1):
            tt, dd = t0 + fr_t * (t1 - t0) + (k - 0.5) * 120.0, fr_d * depth
            p = (a[0] + u[0] * tt + nn[0] * dd, a[1] + u[1] * tt + nn[1] * dd)
            if SP(face).buffer(0).buffer(-250).contains(_Pt(p)):
                ops.append({"op": "furniture", "tree": AT.recessed_downlight(lod, 90), "name": "Downlight - recessed pair", "at": [round(p[0], 1), round(p[1], 1), round(top, 1)],
                            "rot": 0, "tag": "AI Lighting & Electrical", "_zone": zone, "item": {"type": "part", "category": "Lighting", "kind": "lighting"}})
    if mirror_plane:  # the mirror shows the room: a mirrored copy behind the glass, on its own tag (default visible only where the back is open, see notes)
        refl = reflection_op(ops, zone, *mirror_plane)
        if refl:
            ops.append(refl)
            notes.append("mirror reflection copy built on tag 'AI Mirror reflections' (visible through the translucent glass only where nothing opaque stands behind the mirror)")
    return notes


BR_apply = apply_room
