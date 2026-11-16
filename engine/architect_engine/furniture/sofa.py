"""Sofas: straight (1-4 seats, i.e. armchair to 4-seater) and L-shaped, built as real upholstery components:
legs, upholstered base frame, arms, back frame, seat cushions, back cushions. Front faces -y."""

from . import parts as P
from .finishes import resolve

ARMS = ("track", "rounded", "none")


def _section(spec, name, width, depth, arms, std, lod, mats, at=(0, 0, 0), rot=0.0, seats=None):
    s = std["sofa"]
    seat_h = spec.number("seat_height", "sofa.seat_height_mm")
    back_h = spec.number("back_height", "sofa.back_height_mm")
    arm_h = spec.number("arm_height", "sofa.arm_height_mm", lo=0)
    leg_h = spec.number("leg_height", "sofa.leg_height_mm", lo=0, hi=400)
    cush_h = spec.number("seat_cushion", "sofa.seat_cushion_mm", lo=60, hi=300)
    arm = spec.choice("arm_style", ARMS, design="track")
    arm_w = spec.number("arm_width", design=160 if arm == "track" else 220, lo=60, hi=400) if arm != "none" else 0
    leg_style = spec.choice("leg_style", P.LEG_STYLES, design="tapered_round")
    back_t = spec.number("back_thickness", design=180, lo=100, hi=350)
    r = spec.number("corner_radius", design=45 if arm == "track" else 80, lo=0, hi=150)  # measured: upholstery 35-100 mm (REVIEWS F)
    n_arms = {"both": 2, "left": 1, "right": 1, "none": 0}[arms] if arm != "none" else 0
    if n_arms and width - n_arms * arm_w < 400:  # a small armchair: slim the arms instead of refusing it
        arm_w = max(40, (width - 400) / n_arms)
    inner = width - n_arms * arm_w
    if inner < 250:
        raise ValueError(f"{name}: width too small for its arms (inner seat width {inner:.0f} mm)")
    n = seats or max(1, round(inner / s["seat_width_per_person_mm"]))
    x0 = arm_w if arms in ("both", "left") and arm != "none" else 0
    base_top = seat_h - cush_h
    kids = []

    # legs (one shared definition); 6 for long sofas, else 4
    if leg_style != "none" and leg_h > 0:
        xs = [60, width - 60] + ([width / 2] if width > 1800 else [])
        for x in xs:
            for y in (60, depth - 60):
                kids.append(P.leg(leg_style, leg_h, 55, (x, y, 0), lod, mats["legs"]))
        spec.assume("Leg fixing: threaded insert into frame rail (typical; confirm)")
    base_z = leg_h if leg_style != "none" else 0
    kids.append(P.upholstered("Seat base", inner, depth - back_t, base_top - base_z, min(r, 45), lod, mats["fabric"],
                              (x0, 0, base_z)))
    kids.append(P.upholstered("Back frame", inner, back_t, back_h - base_z, min(r, 60), lod, mats["fabric"],
                              (x0, depth - back_t, base_z)))
    for side, ax in (("left", 0), ("right", width - arm_w)):
        if arm != "none" and arms in ("both", side):
            kids.append(P.upholstered(f"Arm - {side}", arm_w, depth, arm_h - base_z, r if arm == "track" else arm_w * 0.45,
                                      lod, mats["fabric"], (ax, 0, base_z),
                                      rz=None if arm == "track" else arm_w * 0.4, role="arm"))
    cw = inner / n
    seat_d = depth - back_t - 30
    back_cush_h = back_h - seat_h - 30
    for i in range(n):
        kids.append(P.cushion(f"Seat cushion {i + 1}", cw - 8, seat_d, cush_h, 50, lod, mats["fabric"],
                              (x0 + i * cw + 4, 15, base_top), rz=55, role="seat cushion", welt=True))
        kids.append(P.cushion(f"Back cushion {i + 1}", cw - 8, 190, back_cush_h, 80, lod, mats["fabric"],
                              (x0 + i * cw + 4, depth - back_t - 175, seat_h + 5), rz=85, tilt=-8, role="back cushion", welt=True))
    spec.assume("Frame: kiln-dried hardwood and plywood with sinuous springs or webbing (not specified; confirm)")
    spec.assume("Foam densities: seat 32-40, back 23-28 (typical; confirm)")
    return P.node(name, children=kids, at=at, rot=rot, role="sofa section")


def straight(spec, std, lod):
    s = std["sofa"]
    seats = int(spec.number("seats", design=3, lo=1, hi=6))
    arm = spec.get("arm_style", design="track")
    arm_w_default = 0 if arm == "none" else (160 if arm == "track" else 220)
    width = spec.number("width", design=seats * s["seat_width_per_person_mm"] + 2 * arm_w_default, lo=500, hi=6000)
    depth = spec.number("depth", "sofa.depth_mm", lo=500, hi=1500)
    mats = {"fabric": resolve(spec, "fabric", "fabric_beige"), "legs": resolve(spec, "legs", "walnut")}
    name = "Armchair" if seats == 1 else f"{seats}-seat sofa"
    sec = _section(spec, name, width, depth, "both", std, lod, mats, seats=seats)
    return P.node(name, children=[sec], role="sofa"), (width, depth)


def l_shape(spec, std, lod):
    width = spec.number("width", design=2700, lo=1500, hi=6000, note="overall width along the back")
    ret = spec.number("return_length", design=1700, lo=1200, hi=4000, note="overall length of the return (front to back)")
    depth = spec.number("depth", "sofa.depth_mm", lo=600, hi=1300)
    mats = {"fabric": resolve(spec, "fabric", "fabric_beige"), "legs": resolve(spec, "legs", "walnut")}
    main = _section(spec, "Main section", width - depth, depth, "left", std, lod, mats, at=(0, ret - depth, 0))
    # the return is a section rotated -90 degrees: its back on the right (x = width), its arm at the front (y = 0)
    side = _section(spec, "Return section", ret, depth, "right", std, lod, mats, at=(width - depth, ret, 0), rot=-90.0)
    # inside corner: the two backs meet here, so the backrest continues without a gap
    v = lambda k: spec.params[k]["value"]  # noqa: E731
    base_z = v("leg_height") if v("leg_style") != "none" else 0
    corner = P.upholstered("Corner back", depth - v("back_thickness"), v("back_thickness"), v("back_height") - base_z,
                           min(v("corner_radius"), 40), lod, mats["fabric"], (width - depth, ret - v("back_thickness"), base_z),
                           role="back frame")
    return P.node("L-shaped sofa", children=[main, side, corner], role="sofa"), (width, ret)


def _sector(cx, cy, r_out, r_in, a0, a1, seg):
    """An annular sector in plan (x, y): the outer arc a0 -> a1, back along the inner arc."""
    from .geom import arc_points
    return arc_points(cx, cy, r_out, a0, a1, seg) + arc_points(cx, cy, r_in, a1, a0, seg)


def curved(spec, std, lod):
    """A curved sofa (AI5: built from a photo of one, not substituted by a straight one): seat base, back band, seat
    and back cushions as sectors of rings around a centre in front of the sofa, so it hugs a coffee table; optional
    rounded end arms; legs along the arc. width = the chord across the back; radius = the back's radius."""
    import math

    from . import geom as g
    s = std["sofa"]
    seats = int(spec.number("seats", design=3, lo=2, hi=6))
    width = spec.number("width", design=seats * s["seat_width_per_person_mm"] + 200, lo=1400, hi=5000)
    depth = spec.number("depth", "sofa.depth_mm", lo=700, hi=1300)
    radius = spec.number("radius", design=max(width * 0.85, width / 2 + 100), lo=width / 2 + 50, hi=20000,
                         note="radius of the back: smaller is more curved")
    seat_h = spec.number("seat_height", "sofa.seat_height_mm")
    back_h = spec.number("back_height", "sofa.back_height_mm")
    leg_h = spec.number("leg_height", "sofa.leg_height_mm", lo=0, hi=400)
    cush_h = spec.number("seat_cushion", "sofa.seat_cushion_mm", lo=60, hi=300)
    arm = spec.choice("arm_style", ARMS, design="rounded")
    leg_style = spec.choice("leg_style", P.LEG_STYLES, design="none")
    back_t = spec.number("back_thickness", design=200, lo=120, hi=350)
    mats = {"fabric": resolve(spec, "fabric", "fabric_boucle"), "legs": resolve(spec, "legs", "walnut")}
    half = math.degrees(math.asin(min(1.0, width / 2 / radius)))  # half the arc's angle
    sag = radius - math.sqrt(max(radius ** 2 - (width / 2) ** 2, 0))
    cx, cy = width / 2, depth - radius  # the centre sits in front of the sofa: the back bows away from the room
    seg = {0: 8, 1: 12, 2: 20, 3: 32}.get(lod, 20)
    a0, a1 = 90 - half, 90 + half
    base_z = leg_h if leg_style != "none" else 0
    base_top = seat_h - cush_h
    kids = []
    arm_a = math.degrees(240 / radius) if arm != "none" else 0  # arm width as an angle at the back

    def band(name, r_out, r_in, b0, b1, z0, z1, role, n=seg):
        m = g.translate(g.extrude(_sector(cx, cy, r_out, r_in, b0, b1, max(2, n)), z1 - z0, "XY"), 0, 0, z0)
        return P.node(name, [(m, True)], role=role, material=mats["fabric"],
                      bom=[{"type": "fabric", "part": name, "area_m2": round(g.area(m) / 1e6 * 1.25, 3), "basis": "estimate"}])
    r_out, r_back_in, r_front = radius, radius - back_t, radius - depth
    kids.append(band("Seat base", r_back_in, r_front, a0, a1, base_z, base_top, "upholstered frame"))
    kids.append(band("Back frame", r_out, r_back_in, a0, a1, base_z, back_h, "back frame"))
    if arm != "none":
        for nm, b0, b1 in (("Arm - left", a1 - arm_a, a1), ("Arm - right", a0, a0 + arm_a)):
            kids.append(band(nm, r_back_in, r_front, b0, b1, base_z, seat_h + 160, "arm", 10))
    inner0, inner1 = a0 + arm_a, a1 - arm_a
    step = (inner1 - inner0) / seats
    gap = math.degrees(8 / radius)
    for i in range(seats):
        b0, b1 = inner0 + i * step + gap, inner0 + (i + 1) * step - gap
        if lod >= 2:  # soft tailored cushions (piped, rounded) set tangent to the arc, not extruded sectors
            am = math.radians((b0 + b1) / 2)
            half = math.radians((b1 - b0) / 2)

            def soft(name, r_hi, r_lo, z0, z1, rz_, tilt, role):
                rm = (r_hi + r_lo) / 2
                w_, d_ = max(100.0, 2 * (r_lo + 0.25 * (r_hi - r_lo)) * math.sin(half) - 6), r_hi - r_lo
                rot = math.degrees(am) - 90.0
                c, s_ = math.cos(math.radians(rot)), math.sin(math.radians(rot))
                cx_, cy_ = cx + rm * math.cos(am), cy + rm * math.sin(am)
                org = (cx_ - (c * w_ / 2 - s_ * d_ / 2), cy_ - (s_ * w_ / 2 + c * d_ / 2), z0)
                n_ = P.cushion(name, w_, d_, z1 - z0, min(55.0, w_ / 2 - 1, d_ / 2 - 1), lod, mats["fabric"], org, rz=rz_, tilt=tilt, role=role, welt=True)
                n_["rot"] = rot
                return n_
            kids.append(soft(f"Seat cushion {i + 1}", r_back_in - 20, r_front + 15, base_top, seat_h, 45, 0.0, "seat cushion"))
            kids.append(soft(f"Back cushion {i + 1}", r_back_in, r_back_in - 170, seat_h + 5, back_h - 30, 70, -6.0, "back cushion"))
        else:
            kids.append(band(f"Seat cushion {i + 1}", r_back_in - 20, r_front + 15, b0, b1, base_top, seat_h, "seat cushion", 14))
            kids.append(band(f"Back cushion {i + 1}", r_back_in, r_back_in - 170, b0, b1, seat_h + 5, back_h - 30, "back cushion", 14))
    if leg_style != "none" and leg_h > 0:
        for a in [a0 + 3, (a0 + a1) / 2, a1 - 3]:
            for rr in (r_out - 80, r_front + 80):
                x, y = cx + rr * math.cos(math.radians(a)), cy + rr * math.sin(math.radians(a))
                kids.append(P.leg(leg_style, leg_h, 55, (x, y, 0), lod, mats["legs"]))
    spec.assume("Curved frame: laminated plywood formers on a hardwood base, sinuous springs (typical; confirm)")
    spec.assume("Foam densities: seat 32-40, back 23-28 (typical; confirm)")
    name = f"Curved {seats}-seat sofa"
    # footprint: across the chord, and from the front tips of the arc to the back's apex
    tip_y = cy + r_front * math.sin(math.radians(a0))
    return P.node(name, children=[P.node(name, children=kids, at=(0, -tip_y, 0), role="sofa section")], role="sofa"), \
        (width, cy + r_out - tip_y)
