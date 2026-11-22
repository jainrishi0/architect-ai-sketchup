"""W5: terrain from contours (TIN, slope, cut / fill) and site massing (envelope, FAR, coverage, height).
Run: cd engine && PYTHONPATH=. python tests/test_w5_site.py   (plain asserts; needs numpy + scipy)"""

import math
import sys
import traceback

from architect_engine import site_massing as M
from architect_engine import site_terrain as T

R, H, N = 10000.0, 3000.0, 72


def cone(step=100.0, apex=True):
    """Concentric circular contours of a cone, radius R at z 0, height H: volume pi R^2 H / 3 = 314.16 m3."""
    cs = []
    for k in range(int(H / step)):
        z = k * step
        r = R * (1 - z / H)
        off = (k % 2) * math.pi / N  # rings staggered by half a step: no collinear points
        cs.append({"z": z, "closed": True, "points": [[r * math.cos(2 * math.pi * i / N + off), r * math.sin(2 * math.pi * i / N + off)] for i in range(N)]})
    if apex:
        cs.append({"z": H, "points": [[0, 0]]})
    return cs


def pad(r, n=90):
    return [[r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)] for i in range(n)]


def test_cone_volume_and_slope():
    v_cone = math.pi * R * R * H / 3
    res = T.terrain(cone(), max_spacing_mm=2000, pad=pad(R + 500), level=0)
    cf = res["cut_fill"]
    assert abs(cf["cut_mm3"] / v_cone - 1) < 0.03, cf  # surface above the pad level 0 = the whole hill
    assert cf["fill_mm3"] < 1e-3 * v_cone, cf
    assert res["z_min"] == 0 and res["z_max"] == H
    true_slope = math.degrees(math.atan(H / R))
    assert abs(res["slope_deg_mean"] - true_slope) < 0.5 and abs(res["slope_deg_max"] - true_slope) < 1.0, (res["slope_deg_mean"], true_slope)
    assert res["flat_triangles"] == 0
    # plan area of the TIN ~ the base disc; surface area ~ the cone's lateral area
    assert abs(res["plan_area_mm2"] / (math.pi * R * R) - 1) < 0.01
    lateral = math.pi * R * math.hypot(R, H)
    assert abs(res["surface_area_mm2"] / lateral - 1) < 0.01


def test_cone_cut_and_fill_at_mid_level():
    lv = 1500.0
    res = T.terrain(cone(), pad=pad(R + 500), level=lv)
    cf = res["cut_fill"]
    top = math.pi * 5000 ** 2 * 1500 / 3  # the cone above 1500 mm
    below = math.pi * R * R * lv - (math.pi * R * R * H / 3 - top)  # the disc up to 1500 minus the hill under 1500
    assert abs(cf["cut_mm3"] / top - 1) < 0.03, (cf["cut_mm3"], top)
    assert abs(cf["fill_mm3"] / below - 1) < 0.03, (cf["fill_mm3"], below)
    assert abs(cf["net_mm3"] - (cf["cut_mm3"] - cf["fill_mm3"])) < 1e-3
    # the balanced level (cut == fill) is the mean height under the pad: V / A
    bal = T.terrain(cone(), pad=pad(R - 1))  # a pad just inside the foot: covered everywhere
    assert abs(bal["cut_fill"]["cut_mm3"] - bal["cut_fill"]["fill_mm3"]) < 0.02 * bal["cut_fill"]["cut_mm3"], bal["cut_fill"]
    assert abs(bal["cut_fill"]["level_mm"] - H / 3) < 0.03 * H / 3, bal["cut_fill"]["level_mm"]
    assert bal["cut_fill"]["uncovered_mm2"] < 0.01 * bal["cut_fill"]["pad_area_mm2"]


def test_pad_outside_and_concave_pad():
    # a pad away from the hill sees only the flat foot of the mesh: no cut, no fill at level 0
    res = T.terrain(cone(), pad=[[30000, 0], [32000, 0], [32000, 2000], [30000, 2000]], level=0)
    assert res["cut_fill"]["cut_mm3"] == 0 and res["cut_fill"]["uncovered_mm2"] > 0
    # an L-shaped pad: cut equals the cut of its two rectangles (ear clipping is exact)
    sq = [[-9000, -9000], [9000, -9000], [9000, 0], [0, 0], [0, 9000], [-9000, 9000]]
    a = T.terrain(cone(), pad=sq, level=0)["cut_fill"]["cut_mm3"]
    r1 = T.terrain(cone(), pad=[[-9000, -9000], [9000, -9000], [9000, 0], [-9000, 0]], level=0)["cut_fill"]["cut_mm3"]
    r2 = T.terrain(cone(), pad=[[-9000, 0], [0, 0], [0, 9000], [-9000, 9000]], level=0)["cut_fill"]["cut_mm3"]
    assert abs(a - (r1 + r2)) < 1e-6 * a, (a, r1, r2)


def test_boundary_clips_and_mesh_is_up_facing():
    b = [[-5000, -5000], [5000, -5000], [5000, 5000], [-5000, 5000]]
    res = T.terrain(cone(), boundary=b, max_spacing_mm=1000)
    vs, tr = res["vertices"], res["triangles"]
    assert abs(res["plan_area_mm2"] - 1e8) < 0.01 * 1e8, res["plan_area_mm2"]
    assert all(min(abs(v[0]), abs(v[1])) <= 5000 + 1e-6 and max(abs(v[0]), abs(v[1])) <= 5000 + 1e-6 for v in vs)
    for t in tr:
        a, bb, c = vs[t[0]], vs[t[1]], vs[t[2]]
        assert (bb[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (bb[1] - a[1]) > 0  # counter-clockwise from above: normal up
    assert all(0 <= i < len(vs) for t in tr for i in t) and len(res["slope_deg"]) == len(tr)


def test_sloping_plane_and_flat_fix():
    # contours of a plane: z = 0.1 x (slope 5.71 deg), three parallel lines
    cs = [{"z": 100.0 * k, "points": [[1000.0 * k, 0], [1000.0 * k, 4000]]} for k in range(0, 6)]
    res = T.terrain(cs, max_spacing_mm=500)
    assert abs(res["slope_deg_mean"] - math.degrees(math.atan(0.1))) < 0.05, res["slope_deg_mean"]
    assert res["flat_triangles"] == 0
    # two same-height contours with a lower one outside and higher inside (a ridge saddle): flat triangles between them get a midline point
    cs = [{"z": 0.0, "points": [[0, 0], [6000, 0]]}, {"z": 100.0, "points": [[0, 2000], [6000, 2000]]},
          {"z": 100.0, "points": [[0, 4000], [6000, 4000]]}, {"z": 200.0, "points": [[0, 6000], [6000, 6000]]}]
    res = T.terrain(cs, max_spacing_mm=2000)
    assert res["vertex_count"] > 4 * 4 and res["triangle_count"] > 0
    # heights are interpolated, not invented outside the contour range
    assert res["z_min"] >= 0 and res["z_max"] <= 200


def test_terrain_errors():
    for bad in (None, [], [{"z": 0, "points": [[0, 0], [1, 1]]}], [{"points": [[0, 0], [1, 1], [2, 0]]}],
                [{"z": 0, "points": [[0, 0], [1000, 0], [2000, 0]]}]):
        try:
            T.terrain(bad)
            raise AssertionError(f"expected ValueError for {bad}")
        except ValueError:
            pass


# ---- massing ----------------------------------------------------------------------------------------------------------------
PLOT = [[0, 0], [20000, 0], [20000, 30000], [0, 30000]]  # 20 m x 30 m = 600 m2
SB = {"front": 3000, "side": 1500, "rear": 3000}


def m2(x):
    return x / 1e6


def test_massing_hand_computed():
    r = M.massing(PLOT, SB, far=1.8, coverage_pct=60, height_limit_mm=10500, floor_height_mm=3000)
    # envelope 17 m x 24 m = 408 m2; coverage cap 60 % of 600 = 360 m2 binds; FAR 1.8 x 600 = 1080 m2 = 3 floors of 360; 10.5 m / 3 m = 3 floors
    assert r["envelope"] == [[1500, 3000], [18500, 3000], [18500, 27000], [1500, 27000]], r["envelope"]
    assert abs(m2(r["plot_area_mm2"]) - 600) < 1e-6 and abs(m2(r["envelope_area_mm2"]) - 408) < 1e-6
    assert abs(m2(r["footprint_area_mm2"]) - 360) < 1e-6 and r["floors"] == 3
    assert abs(r["far_achieved"] - 1.8) < 1e-9 and abs(r["coverage_achieved_pct"] - 60) < 1e-6
    assert set(r["binding"]) == {"coverage", "far", "height"}, r["binding"]
    assert r["height_mm"] == 9000 and [b["z0_mm"] for b in r["blocks"]] == [0, 3000, 6000]
    assert all(abs(m2(b["area_mm2"]) - 360) < 1e-6 for b in r["blocks"])


def test_massing_far_gives_partial_top_floor():
    r = M.massing(PLOT, SB, far=2.0, coverage_pct=60)  # 1200 m2 = 3 x 360 + 120
    assert r["floors"] == 4 and abs(m2(r["blocks"][3]["area_mm2"]) - 120) < 1e-6 and r["blocks"][3]["partial"], r["blocks"][3]
    assert abs(r["far_achieved"] - 2.0) < 1e-9 and r["binding"] == ["coverage", "far"], r["binding"]
    assert M.massing(PLOT, SB, far=2.0, coverage_pct=60, partial_top=False)["floors"] == 3


def test_massing_height_binds_with_warning():
    r = M.massing(PLOT, SB, far=3.0, coverage_pct=60, height_limit_mm=7000, floor_height_mm=3000)  # 2 floors under 7 m
    assert r["floors"] == 2 and "height" in r["binding"] and "far" not in r["binding"], r["binding"]
    assert abs(r["far_achieved"] - 1.2) < 1e-9 and any("height" in w and "FAR" in w for w in r["warnings"]), r["warnings"]


def test_massing_uniform_setback_and_no_coverage():
    r = M.massing(PLOT, 2000, far=1.0)  # envelope 16 x 26 = 416; FAR 1.0 = 600 m2: 1 floor of 416 + a partial 184
    assert abs(m2(r["envelope_area_mm2"]) - 416) < 1e-6 and r["floors"] == 2 and abs(m2(r["blocks"][1]["area_mm2"]) - 184) < 1e-6, r
    assert r["binding"][0] == "setbacks" or "far" in r["binding"]


def test_massing_front_edge_roles_and_reversed_plot():
    r = M.massing(PLOT, SB, far=1.0, front_edge=1)  # the east edge is the front: 3 m there, 3 m on the west (rear), 1.5 m north / south
    assert r["edge_roles"] == ["side", "front", "side", "rear"], r["edge_roles"]
    assert r["envelope"] and abs(m2(r["envelope_area_mm2"]) - (20 - 6) * (30 - 3)) < 1e-6
    rev = M.massing(PLOT[::-1], SB, far=1.0, front_edge=1)  # clockwise input: edge 1 of the reversed list is the west edge, now the front
    assert abs(m2(rev["envelope_area_mm2"]) - (20 - 6) * (30 - 3)) < 1e-6


def test_massing_triangle_plot_and_errors():
    tri = [[0, 0], [30000, 0], [0, 20000]]
    r = M.massing(tri, 1000, far=1.0)
    assert 0 < r["envelope_area_mm2"] < 3e8 and r["floors"] >= 1
    for kw in ({"setbacks": 20000}, {"floor_height_mm": 0}, {"height_limit_mm": 2000}):
        try:
            M.massing(PLOT, **{"setbacks": SB, "far": 1.0, **kw})
            raise AssertionError(f"expected ValueError for {kw}")
        except ValueError:
            pass


def test_massing_concave_plot():
    L = [[0, 0], [20000, 0], [20000, 10000], [10000, 10000], [10000, 20000], [0, 20000]]  # 300 m2
    r = M.massing(L, 1000, far=1.0)
    assert abs(m2(r["plot_area_mm2"]) - 300) < 1e-6 and r["warnings"], r["warnings"]
    assert 200 < m2(r["envelope_area_mm2"]) < 300  # true mitred inset 224 m2; strips leave 225


def test_server_routes():
    from architect_engine import server
    assert "/v1/site/terrain" in server.DIRECT and "/v1/site/massing" in server.DIRECT
    r = server.DIRECT["/v1/site/massing"]({"plot": PLOT, "setbacks": SB, "far": 1.8, "coverage_pct": 60, "height_limit_mm": 10500})
    assert r["floors"] == 3
    r = server.DIRECT["/v1/site/terrain"]({"contours": cone(), "pad": pad(R + 500), "level": 0})
    assert r["cut_fill"]["cut_m3"] > 300


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok  ", name)
            except Exception:  # noqa: BLE001
                failed += 1
                print("FAIL", name)
                traceback.print_exc()
    print("FAILED" if failed else "all passed", failed)
    sys.exit(1 if failed else 0)
