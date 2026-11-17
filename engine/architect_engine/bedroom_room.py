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


# Measured against the reference photo (tools/photo_match, fitted camera): origin of each piece in the bed's own frame (x along the bed width,
# y toward the wall), relative to the bed's origin; BED_NUDGE moves the bed itself from where the old centring put it.
BED_NUDGE = (98.8, 139.3)
PIECE_AT = {"bust": (-305.6, 2219.9), "drum": (2196.0, 1753.6), "bench": (18.8, -659.0)}
BENCH_YAW = 2.40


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
    mw = max(1400.0, min(1800.0, ew - 160))
    ml = max(1900.0, min(2100.0, ed - 250))
    tree = BF.platform_bed(mw, ml, lod)
    nlo0, nhi0 = tree_bounds(tree)
    # the old bed's back stood on the structural wall; the new bed's back stands on the panel plane (fu in front of it), whatever its depth is
    shift = ed / 2 - fu - (nhi0[1] - nlo0[1]) / 2
    centre = (centre[0] + back[0] * shift, centre[1] + back[1] * shift)
    nb = place(tree, centre, back, floor_z + 16)  # the bed stands on the rug
    nb["at"] = [round(v, 2) for v in (*_local_to_world(nb["at"], nb["rot"], *BED_NUDGE), nb["at"][2])]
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
        tr = BF.bust_block(lod) if toward else BF.bedside_drum(min(300, max(240, (hi2[0] - lo2[0]) / 2)), 540, lod)
        tb = tree_bounds(tr)
        half = (tb[1][0] - tb[0][0]) / 2
        along = (wc[0] - centre[0]) * side[0] + (wc[1] - centre[1]) * side[1]
        # the drum hugs the tray (width mw + 300), 30 clear of its edge (photo: drum and lamp right beside the bed); the bust pad on the wardrobe side
        # touches the back pad's edge instead (photo: the pad wraps behind the bedsides, the bust pad stands against its left end)
        off = (bw_ / 2 + half + 20) if toward else ((mw + 300) / 2 + half + 30)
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
    rc = (centre[0] - back[0] * 300, centre[1] - back[1] * 300)  # rug: 0.9 m beyond the bed on the room sides, shrunk to fit
    fr = None
    for db_ in (bd_ / 2 - 300, bd_ / 2 - 500, bd_ / 2 - 700, bd_ / 2 - 900):  # the photo's rug runs well past the foot and under the bench; the back edge gives way first
        fr = fit_rect(poly, rc, back, bw_ + 2000, bd_ / 2 + 300 + 1300, db_, steps=10)
        if fr and fr[1] >= bd_ / 2 + 300 + 1000:
            break
    if fr:
        ww, df, db = fr
        rug = BF.rug_ribbed(ww, df + db, lod)
        mid = (rc[0] + back[0] * (db - df) / 2, rc[1] + back[1] * (db - df) / 2)  # centre of [rc - df toward the room, rc + db toward the wall]
        op = place(rug, mid, back, floor_z + 1)
        ops.append({**op, "name": "Rug - ribbed oat", "tag": "AI Soft furnishings", "_zone": zone,
                    "item": {"type": "part", "category": "Soft furnishings - rug", "kind": "rug"}})
        if (ww, df) != (bw_ + 2000, bd_ / 2 + 1600):
            notes.append(f"rug fitted to the room: {round(ww)} mm wide")
    else:
        notes.append("rug skipped: room too tight")
    # the photo's bench touches the foot's line (gap about 100) and stands 400 toward the wardrobe side of the bed's centre line (measured on the fitted camera)
    bc = (centre[0] - back[0] * (bd_ / 2 + 100 + 280) + wardrobe_dir[0] * 400.0, centre[1] - back[1] * (bd_ / 2 + 100 + 280) + wardrobe_dir[1] * 400.0)
    if poly.buffer(-300).contains(Pt(bc)):
        op = place(BF.bench_oval(lod, min(1500.0, bw_ - 350), 560), bc, back, floor_z + 1)
        pb = _local_to_world(nb["at"], nb["rot"], *PIECE_AT["bench"])
        if poly.buffer(-300).contains(Pt(pb)):
            op["at"] = [round(pb[0], 2), round(pb[1], 2), op["at"][2]]
            op["rot"] = round(op["rot"] + BENCH_YAW, 2)
        ops.append({**op, "name": "Bench - oval boucle", "tag": "AI Furniture", "_zone": zone,
                    "item": {"type": "furniture", "template": "bench_boucle", "status": "fixture"}})
    else:
        notes.append("bench skipped: no room at the foot of the bed")
    # photo: the pendant's four ceiling points centre 470 toward the wardrobe side of the bed's axis and 0.31 of the bed depth in front of its middle (fitted camera)
    pc = (centre[0] - back[0] * bd_ * 0.31 + wardrobe_dir[0] * 470.0, centre[1] - back[1] * bd_ * 0.31 + wardrobe_dir[1] * 470.0)
    if not poly.buffer(-300).contains(Pt(pc)):
        pc = (centre[0] - back[0] * bd_ * 0.31, centre[1] - back[1] * bd_ * 0.31)
    lp = BF.loop_pendant(min(1000.0, bw_ - 200), 520, lod)  # photo: the long bar spans about half of the 1.8 m the generator defaults to, at this camera
    ops.append({"op": "furniture", "tree": lp, "name": "Pendant - loop", "at": [round(pc[0], 1), round(pc[1], 1), round(top, 1)],
                "rot": round(math.degrees(math.atan2(back[1], back[0])) - 90, 1), "tag": "AI Lighting & Electrical", "_zone": zone,
                "item": {"type": "item", "category": "Lighting - pendant", "kind": "lighting"}})
    if bust_at:
        # photo (fitted true-60 camera): the globes hang in front of the display glass, 60 beyond the back pad's wardrobe-side edge and 110 in front of the
        # panel plane, centres 1620 / 1489 / 1348 / 1149 / 1017 above the floor (the lowest about 1.0-1.1 m)
        cs = tuple(max(120.0, top - (floor_z + h)) for h in (1620, 1489, 1348, 1149, 1017))
        gx = centre[0] + wardrobe_dir[0] * (bw_ / 2 + 60.0) + back[0] * (bd_ / 2 - 110.0)
        gy = centre[1] + wardrobe_dir[1] * (bw_ / 2 + 60.0) + back[1] * (bd_ / 2 - 110.0)
        ops.append({"op": "furniture", "tree": BF.globe_string(cs), "name": "Pendant - opal globe string",
                    "at": [round(gx, 1), round(gy, 1), round(top, 1)], "rot": 0,
                    "tag": "AI Lighting & Electrical", "_zone": zone, "item": {"type": "item", "category": "Lighting - pendant", "kind": "lighting"}})
    return notes


def wall_kw(rbeds, a, u, t0, nn=None, over=190.0, face=None):
    """Keyword arguments for the bed wall generator: where the bed (with its wider headboard) stands along the feature span."""
    best = None
    for foot in rbeds:
        ts = [((x - a[0]) * u[0] + (y - a[1]) * u[1]) - t0 for x, y in foot.exterior.coords]
        if best is None or (max(ts) - min(ts)) > (best[1] - best[0]):
            best = (min(ts), max(ts))
    kw = {} if best is None else {"bed_x0": best[0] - over, "bed_x1": best[1] + over}
    if face is not None and nn is not None:
        kw["furr"] = furr_for(face, a, nn)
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


def finish_room(ops, zone, floor_z, H, feature, todo, face, dec, place, lod, tree_bounds, build):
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
    notes = BR_apply(ops, zone, floor_z, bed, sides, (-u[0], -u[1]), back, SP(face).buffer(0), floor_z + H, place, lod, drop, fu)
    if not fu:
        notes.append("wardrobe recess dropped: the room is too shallow to furr the bed wall out (the wardrobe stands flush in front of it)")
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
    used_span = None
    # no wardrobe on a side wall: the glass wardrobe lives in the recess at the left end of the bed wall (bedroom_suite.bed_wall)
    if not has_w:
        notes.append('glass wardrobe not built: the bed wall is too short for the recess beside the bed')
    mirror_sp = perp[0] if len(perp) >= 2 else None  # with two free side walls the mirror takes the wardrobe-end one (left, as in the reference)
    used_span = None
    mirrors = [x for x in perp if x is not used_span]
    mirror_plane = None
    if mirrors:
        sp = mirror_sp or mirrors[0]
        m0, m1 = sp[3], sp[4]
        Lm = m1 - m0  # the whole side wall, floor to ceiling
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
    for fr_t, fr_d in ((0.30, 0.46), (0.82, 0.28)):
        for k in (0, 1):
            tt, dd = t0 + fr_t * (t1 - t0) + k * 130.0, fr_d * depth - k * 55.0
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
