"""W2 part 1: door styles (overlay / inset / shaker / glass / sliding) as real boards, the library's spec + generator + licence record and
its rebuild, and the indicative prices the costing reads. Plain asserts: cd engine && PYTHONPATH=. python tests/test_w2_doors_costing.py"""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from architect_engine.furniture import GENERATOR_VERSION, catalog as C, parts as P  # noqa: E402
from architect_engine.furniture.parts import walk  # noqa: E402

STD = Path(P.__file__).parent / "standards"
INDIA = json.loads((STD / "india.json").read_text(encoding="utf-8"))
HW = json.loads((STD / "hardware.json").read_text(encoding="utf-8"))
DS = INDIA["casework"]["door_styles"]
GAP, T, PZ = INDIA["casework"]["shutter_gap_mm"], INDIA["boards"]["carcass_mm"], INDIA["casework"]["plinth_mm"]
# one 600 mm section, one leaf: the numbers below are easy to check by hand
ONE = {"width": 600, "height": 2100, "depth": 600, "sections": [{"type": "hanging", "shutters": 1}]}


def box(n, origin):
    vs = [v for m in n["meshes"] for v in m["v"]]
    return ([min(v[i] for v in vs) + origin[i] for i in range(3)], [max(v[i] for v in vs) + origin[i] for i in range(3)])


def named(tree, text):
    return [(n, o) for n, o in walk(tree) if n["meshes"] and text in n["name"]]


def kinds(tree):
    return Counter(n["part"]["kind"] for n, _ in walk(tree) if n.get("part"))


def gen(style=None, **over):
    p = {**ONE, **over}
    if style:
        p["door_style"] = style
    return C.generate("wardrobe", p)


def close(a, b, tol=0.01):
    assert abs(a - b) <= tol, f"{a} != {b}"


def test_overlay_unchanged():
    r0, r1 = gen(), gen("overlay")
    assert r0["schedule"] == r1["schedule"] and r0["tree"] == r1["tree"]
    assert "door_style" not in r0["spec"]["params"]  # an overlay spec records nothing new
    k = kinds(r0["tree"])
    assert k["shutter"] == 1 and not any(x in k for x in ("shutter_stile", "shutter_rail", "shutter_panel", "glass"))
    leaf, o = [(n, o) for n, o in walk(r0["tree"]) if n.get("part", {}).get("kind") == "shutter"][0]
    lo, hi = box(leaf, o)
    close(hi[0] - lo[0], 600 - GAP)
    close(hi[2] - lo[2], 2100 - PZ - GAP)
    wr = C.generate("wardrobe", {})  # all defaults, against the file saved before W2 when it is there
    gold = Path(__file__).parent / "fixtures" / "w2_overlay_schedule.sha1"  # the hash of the schedule before W2
    sha = hashlib.sha1(json.dumps(wr["schedule"], sort_keys=True, default=str).encode()).hexdigest()
    if gold.exists():
        assert sha == gold.read_text().strip(), "an overlay wardrobe schedule moved"
    else:
        print("   (no fixtures/w2_overlay_schedule.sha1; schedule sha1 =", sha, ")")


def test_inset():
    r = gen("inset")
    k = kinds(r["tree"])
    assert k["shutter"] == 1 and "shutter_stile" not in k
    sides = {n["name"]: box(n, o) for n, o in walk(r["tree"]) if n.get("part", {}).get("kind") == "side"}
    left, right = sides["Side - left"], sides["Side - right"]
    leaf = [box(n, o) for n, o in walk(r["tree"]) if n.get("part", {}).get("kind") == "shutter"][0]
    rv = DS["inset_reveal_mm"]
    close(leaf[0][0] - left[1][0], rv)  # reveal to the left side
    close(right[0][0] - leaf[1][0], rv)  # and the right
    close(leaf[0][1], left[0][1])  # leaf front is flush with the carcass front (y = 0): it sits in the opening
    top = [box(n, o) for n, o in walk(r["tree"]) if n.get("part", {}).get("kind") == "top"][0]
    bottom = [box(n, o) for n, o in walk(r["tree"]) if n.get("part", {}).get("kind") == "bottom"][0]
    close(top[0][2] - leaf[1][2], rv)
    close(leaf[0][2] - bottom[1][2], rv)
    cups = [n for n, _ in walk(r["tree"]) if (n.get("hw") or {}).get("type") == "cup_hinge"]
    assert len(cups) >= 2, "an inset leaf keeps its cup hinges"
    # two leaves in one 1000 mm section: leaves + 3 reveals = the opening
    r2 = gen("inset", width=1000, sections=[{"type": "hanging", "shutters": 2}])
    ls = sorted((box(n, o) for n, o in walk(r2["tree"]) if n.get("part", {}).get("kind") == "shutter"), key=lambda b: b[0][0])
    assert len(ls) == 2
    close(sum(b[1][0] - b[0][0] for b in ls) + 3 * rv, 1000 - 2 * T)


def test_shaker():
    r = gen("shaker")
    k = kinds(r["tree"])
    assert (k["shutter_stile"], k["shutter_rail"], k["shutter_panel"], k["shutter"]) == (2, 2, 1, 0), k
    S, gd, pt = DS["frame_w_mm"], DS["groove_depth_mm"], DS["panel_t_mm"]
    stiles = [box(n, o) for n, o in walk(r["tree"]) if n.get("part", {}).get("kind") == "shutter_stile"]
    rails = [box(n, o) for n, o in walk(r["tree"]) if n.get("part", {}).get("kind") == "shutter_rail"]
    pn = [(n, box(n, o)) for n, o in walk(r["tree"]) if n.get("part", {}).get("kind") == "shutter_panel"][0]
    leaf_w, leaf_h = 600 - GAP, 2100 - PZ - GAP
    xs = [b[0][0] for b in stiles + rails] + [b[1][0] for b in stiles + rails]
    zs = [b[0][2] for b in stiles + rails] + [b[1][2] for b in stiles + rails]
    close(max(xs) - min(xs), leaf_w)  # stiles + rails cover the leaf exactly
    close(max(zs) - min(zs), leaf_h)
    for b in stiles:
        close(b[1][0] - b[0][0], S)
        close(b[1][2] - b[0][2], leaf_h)
    for b in rails:
        close(b[1][0] - b[0][0], leaf_w - 2 * S)
        close(b[1][2] - b[0][2], S)
    sl, sr = sorted(stiles, key=lambda b: b[0][0])
    rb, rt = sorted(rails, key=lambda b: b[0][2])
    close(sr[0][0] - sl[1][0], leaf_w - 2 * S)  # the gap between the stiles = the rails' length
    close(rt[0][2] - rb[1][2], leaf_h - 2 * S)  # the opening between the rails
    pb = pn[1]
    close(pb[1][0] - pb[0][0], leaf_w - 2 * S + 2 * gd)  # visible opening + the groove on each side
    close(pb[1][2] - pb[0][2], leaf_h - 2 * S + 2 * gd)
    close(pb[1][1] - pb[0][1], pt)
    assert pb[0][1] > stiles[0][0][1] + 1, "the panel is recessed from the frame front"
    rec = pn[0]["part"]
    assert rec["kind"] == "shutter_panel" and rec["band"] == "" and rec["t"] == pt
    # the cups are on the hinge stile (n == 1: hinge on the left)
    cups = [(n, o) for n, o in walk(r["tree"]) if (n.get("hw") or {}).get("type") == "cup_hinge"]
    assert len(cups) >= 2
    for n, o in cups:
        cx, cz = o[0], o[2]
        assert sl[0][0] <= cx <= sl[1][0] and sl[0][2] <= cz <= sl[1][2], "cup centre must sit in the hinge stile"
    carriers = [n["name"] for n, _ in walk(r["tree"]) if any("Concealed hinge" in b.get("item", "") for b in n.get("bom", [])) and n.get("part")]
    assert carriers == ["S1 shutter 1 stile L"], carriers


def test_glass():
    r = gen("glass")
    k = kinds(r["tree"])
    assert (k["shutter_stile"], k["shutter_rail"], k["glass"], k["shutter_panel"]) == (2, 2, 1, 0), k
    pane = [n for n, _ in walk(r["tree"]) if n.get("part", {}).get("kind") == "glass"][0]
    rec = pane["part"]
    assert rec["band"] == "" and rec["band_t"] == {} and "glass" in rec["board"].lower() and rec["t"] == DS["glass_t_mm"]
    line = pane["bom"][0]
    assert line["edge_band_visible_m"] == 0 and line["edge_band_hidden_m"] == 0
    clips = [n for n, _ in walk(r["tree"]) if (n.get("hw") or {}).get("type") == "glass_clip"]
    assert len(clips) == HW["glass"]["clip"]["per_pane"] == 4
    S, gd = DS["glass_frame_w_mm"], DS["groove_depth_mm"]
    close(rec["len"], 2100 - PZ - GAP - 2 * S + 2 * gd, 0.1)
    close(rec["wid"], 600 - GAP - 2 * S + 2 * gd, 0.1)
    assert "glass" in json.dumps(r["schedule"]).lower()


def test_sliding():
    r = gen("sliding", width=1800, sections=[{"type": "hanging"}])
    leaves = sorted(((n, box(n, o)) for n, o in walk(r["tree"]) if n.get("part", {}).get("kind") == "shutter"), key=lambda x: x[1][0][0])
    assert len(leaves) >= 2
    ov = DS["slide_overlap_mm"]
    for (a, ba), (b, bb) in zip(leaves, leaves[1:]):
        close(ba[1][0] - bb[0][0], ov)  # neighbours overlap by 30 mm
        assert abs(ba[0][1] - bb[0][1]) > 1, "neighbouring leaves run on different tracks"
    close(leaves[-1][1][1][0] - leaves[0][1][0][0], 1800 - GAP)
    assert not [n for n, _ in walk(r["tree"]) if (n.get("hw") or {}).get("type") == "cup_hinge"], "sliding doors have no hinges"
    assert not any("hinge" in b.get("item", "").lower() for n, _ in walk(r["tree"]) for b in n.get("bom", []))
    movers = [n for n, _ in walk(r["tree"]) if n["name"].endswith("(opening)")]
    assert movers and all(m["motion"]["type"] == "slide" for m in movers)
    tracks = [n for n, _ in walk(r["tree"]) if (n.get("hw") or {}).get("type") == "track"]
    assert tracks and sum(t["hw"]["leaves"] for t in tracks) == len(leaves)
    assert len(tracks[0]["meshes"]) == 2, "top and bottom track"
    assert "track" in json.dumps(r["schedule"]).lower() and "roller" in json.dumps(r["schedule"]).lower()
    assert r["size_mm"][0] == 1800


def test_door_style_rules():
    try:
        gen("louvre")
        raise AssertionError("an unknown door_style must raise")
    except ValueError as e:
        assert "door_style" in str(e)
    d = C.generate("dresser", {"door_style": "shaker"})  # drawers only: the style does not apply
    assert not {"shutter_stile", "shutter_panel"} & set(kinds(d["tree"]))
    assert all(x in P.KINDS for x in ("shutter_stile", "shutter_rail", "shutter_panel", "glass"))
    assert any(f[0] == "door_style" for f in C.FIELDS["wardrobe"])
    # bookcase and kitchen cabinets take the style too
    for t in ("kitchen_base", "kitchen_wall", "bookcase"):
        for ds in ("inset", "shaker", "glass", "sliding"):
            C.generate(t, {"door_style": ds})


def test_library_roundtrip():
    for t, p in [("wardrobe", {**ONE, "width": 1200, "sections": [{"type": "hanging", "shutters": 2}, {"type": "shelves"}], "door_style": "shaker"}),
                 ("wardrobe", {"door_style": "inset"}), ("kitchen_base", {"width": 800}), ("bed", {}), ("sofa_straight", {})]:
        r = C.generate(t, p, 2, "modern" if t == "bed" else None)
        rec = json.loads(json.dumps(C.library_record(r)))  # through JSON, as a sidecar file
        assert rec["licence"] == "own-generated" and rec["generator"] == t and rec["generator_version"] == GENERATOR_VERSION
        assert rec["spec"]["params"] and rec["created"]
        r2 = C.rebuild(rec)
        assert "note" not in r2
        names = lambda x: [(n["name"], (n.get("part") or {}).get("kind"), (n.get("part") or {}).get("len"), (n.get("part") or {}).get("wid"),
                            (n.get("part") or {}).get("t"), tuple(n["at"])) for n, _ in walk(x["tree"])]
        assert names(r) == names(r2), f"{t}: the rebuilt part list differs"
        assert r["schedule"] == r2["schedule"] and r["size_mm"] == r2["size_mm"] and r["parts"] == r2["parts"]
    rec["generator_version"] = "0.1"
    assert "may differ" in C.rebuild(rec)["note"]


def test_prices_and_hardware_keys():
    pr = INDIA["prices"]
    assert pr["price_basis"] == "indicative" and pr["currency"] == "INR" and "INDICATIVE" in pr["note"]
    assert pr["sheets"][-1]["match"] == "" and set(pr["banding_per_m"]) == {"0.8", "2.0"} and "5" in pr["glass_per_sqm"]
    assert "labour_pct" in pr
    assert HW["sliding"]["track"]["unit_price"] > 0 and HW["sliding"]["roller"]["unit_price"] > 0 and HW["glass"]["clip"]["unit_price"] > 0
    # every sheet the standard boards use has a price row
    r = C.generate("wardrobe", {})
    for line in (b for n, _ in walk(r["tree"]) for b in n["bom"] if b.get("type") == "board"):
        assert any(row["match"] in line["material"] and row.get("t_mm", line["thickness_mm"]) == line["thickness_mm"] for row in pr["sheets"])


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(f"{len(tests)} tests passed")
