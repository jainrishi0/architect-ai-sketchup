"""Hub plan for a 3BHK house, laid out as three column stacks sized from the usual Indian room sizes in feet
(docs/knowledge/drawing-reviews batches 04-16). Front (road, entrance) at y0; widths across the front, depths back.

    column A (13')        column B (11')                  column C (11')
    Master 13x14          master bath | bath 2   (8')      Bedroom 2 11x14
                          master dress | dress 2 (11')     store (bed 2)
    Bedroom 3 13x12       Lobby 11x6 (the only lobby)      common bath (opens off the lobby)
                          Dining 11x10                     Kitchen 11x11
    Living 13x15          Foyer 11x7 (front door)          pooja | utility

- the foyer opens to the living room and the dining room; the kitchen opens off the dining room, with the utility
  in front of it on the outer wall;
- one small lobby behind the dining room serves all three bedrooms and the common bath; the master and bedroom 2
  are entered through their walk-in dressing rooms, with the baths beyond them, back to back on one stack;
- the dining room is smaller than the kitchen and every bedroom; the living room is the largest room;
- the house is as big as the rooms need; on a tight plot the sizes shrink by up to 15 %, else ValueError.
Other programmes raise ValueError and the band typologies are used.
"""
from __future__ import annotations

import math

from typing import Any

from archcad.building import Rect

FT = 304.8
GRID = 50.0


def _snap(v: float) -> float:
    return round(v / GRID) * GRID


def hub_tiles(rooms: list[dict[str, Any]], frame: Rect, mirrored: bool) -> tuple[dict[str, Rect], dict[str, str], str, tuple[float, float]]:
    """Tiles in the canonical frame. Returns (tiles, extra occupancies, root room (the foyer), (width, depth))."""
    tiles, extra, root, (w, h) = _hub_tiles(rooms, frame, mirrored)
    # the 50 mm snapping of each room can overshoot the frame (the buildable area) by a few mm: take it off the widest column / deepest row
    ow, oh = max(0.0, w - frame.w), max(0.0, h - frame.h)
    if ow:
        tiles = _squeeze(tiles, frame.x0, ow, "x")
    if oh:
        tiles = _squeeze(tiles, frame.y0, oh, "y")
    return tiles, extra, root, (w - ow, h - oh)


def _squeeze(tiles: dict[str, Rect], origin: float, cut: float, axis: str) -> dict[str, Rect]:
    """Shorten the widest span between neighbouring tile edges along one axis by `cut`; every edge past it moves in."""
    lo, hi = (lambda t: t.x0, lambda t: t.x1) if axis == "x" else (lambda t: t.y0, lambda t: t.y1)
    edges = sorted({origin} | {e for t in tiles.values() for e in (lo(t), hi(t))})
    a, b = max(zip(edges, edges[1:]), key=lambda p: p[1] - p[0])
    g = lambda e: e if e <= a else e - cut if e >= b else a + (e - a) * (b - a - cut) / (b - a)  # noqa: E731
    if axis == "x":
        return {n: Rect(g(t.x0), t.y0, g(t.x1), t.y1) for n, t in tiles.items()}
    return {n: Rect(t.x0, g(t.y0), t.x1, g(t.y1)) for n, t in tiles.items()}


def _hub_tiles(rooms: list[dict[str, Any]], frame: Rect, mirrored: bool) -> tuple[dict[str, Rect], dict[str, str], str, tuple[float, float]]:
    beds = sum(r["occupancy"] == "sleeping" for r in rooms)
    if beds not in (2, 3, 4):
        raise ValueError("the hub plan covers 2, 3 and 4 bedroom houses")
    try:
        return {2: _hub2, 3: _hub3, 4: _hub4}[beds](rooms, frame, mirrored)
    except ValueError:
        narrow = {3: _narrow3}.get(beds)
        if narrow is None:
            raise
        return narrow(rooms, frame, mirrored)


def _scale(frame: Rect, width_ft: float, depth_ft: float, kmin: float = 0.85) -> float:
    k = min(1.0, frame.w / FT / width_ft, frame.h / FT / depth_ft)
    if k < kmin:
        raise ValueError("plot too small for the hub plan")
    return k


def _depth_k(frame: Rect, depth_ft: float, k: float) -> float:
    """The scale along the depth. A plot too narrow for the plan's columns shrinks every room across; where the plot
    is deep enough, the rooms take that area back in depth (up to the plan's full area), instead of leaving the back of
    the buildable area empty."""
    return k if k >= 1.0 else max(k, min(frame.h / FT / depth_ft, 1.0 / k))


def _hub3(rooms: list[dict[str, Any]], frame: Rect, mirrored: bool) -> tuple[dict[str, Rect], dict[str, str], str, tuple[float, float]]:
    """3BHK, feet (front, the road and the entrance, at the bottom):

        Master 14.5x11 + walk-in dress 14.5x5 behind   | master bath 9x6  | Bedroom 2 10.5x11 + bath | dress behind
        Bedroom 3 14.5x9                                | common bath 9x6  |
                                                        | Lobby 9x9        | Utility 10.5x4
        Living 14.5x13                                  | Dining 9x10      | Kitchen 10.5x10
                                                        | Foyer 9x6        | Kitchen 10.5x10.5 (front corner)

    Only the living room, the foyer and an open sit-out meet the entrance front. Every bedroom opens straight off the one
    lobby (no entry lobbies); each suite runs bedroom, dressing, bath; the three baths form one wet cluster.
    """
    r = _roles(rooms, 3)
    master = r["master"]
    bed2, bed3 = r["others"][:2]
    mbath = r["bath_of"].get(master)
    bath2 = r["bath_of"].get(bed2) or (r["common"].pop(0) if len(r["common"]) > 1 else None)
    cbath = r["bath_of"].get(bed3) or (r["common"].pop(0) if r["common"] else None) or r["powder"]
    if not (mbath and cbath) or r["common"]:
        raise ValueError("the 3BHK hub plan needs a master bath and one common bath")
    study = next((n for n, o in r["occ"].items() if o == "study"), None)
    wA, wB, wC, depth = 14.5, 9.0, 10.5, 38.0
    k = _scale(frame, wA + wB + wC, depth)
    f = lambda v: _snap(v * FT * k)  # noqa: E731
    ky = _depth_k(frame, depth, k)
    fy = lambda v: _snap(v * FT * ky)  # noqa: E731
    WA, WB, WC, H = f(wA), f(wB), f(wC), fy(depth)
    if WB < 2600:  # the dining room keeps 2.4 m clear between 150 mm walls (tiles snap to the 100 mm grid): the widest column gives the width up
        WA, WB = WA - (2600 - WB), 2600.0
    x0, y0 = frame.x0, frame.y0
    xA, xB, xC = (x0 + WC + WB, x0 + WC, x0) if mirrored else (x0, x0 + WA, x0 + WA + WB)
    y = lambda v: y0 + fy(v)  # noqa: E731
    R = lambda x, w, a, b: Rect(x, a, x + w, b)  # noqa: E731
    foyer = r["foyer"] or "Foyer"
    t: dict[str, Rect] = {"Lobby": R(xB, WB, y(17), y(27))}  # first in the dict: bedroom doors prefer it
    extra: dict[str, str] = {"Lobby": "circulation"}
    if not r["foyer"]:
        extra[foyer] = "foyer"
    # column A: living, bedroom 3, the master with its walk-in dressing room behind it
    t[r["living"]] = R(xA, WA, y0, y(13))
    t[bed3] = R(xA, WA, y(13), y(22))
    t[master] = R(xA, WA, y(22), y(33))
    t[f"Dress {master}"] = R(xA, WA, y(33), y0 + H)
    extra[f"Dress {master}"] = "dress"
    # column B: foyer, dining, the lobby, the common bath and the master bath behind it (back to back)
    t[foyer] = R(xB, WB, y0, y(6))
    if study and r["pooja"]:  # the study takes the sit-out corner: the pooja room between the foyer and the study
        t[foyer], t[r["pooja"]] = _slice(t[foyer], f(4), not mirrored)  # study side: the foyer stays open to the living room
    t[r["dining"]] = R(xB, WB, y(6), y(17))  # a 7 ft wall shared with the living room: a wide open-plan opening
    t[cbath] = R(xB, WB, y(27), y(32.5))
    t[mbath] = R(xB, WB, y(32.5), y0 + H)  # opens from the master's dressing room
    # column C. No sit-out: the kitchen stands on the front corner (windows to the front and the side, its door off the
    # dining room), the store (or pooja room) and the utility behind it, then bedroom 2 with its dressing area and bath.
    # (A study, when asked for, takes the front corner instead: a home office visitors reach from the foyer.)
    if study:
        t[study] = R(xC, WC, y0, y(8))
        t[r["kitchen"]] = R(xC, WC, y(8), y(17))
        service = [n for n in (r["utility"], r["store"]) if n] or ["Utility"]
        if service == ["Utility"]:
            extra["Utility"] = "utility"
        for kk, n in enumerate(service):
            t[n] = Rect(xC + kk * WC / len(service), y(17), xC + (kk + 1) * WC / len(service), y(21))
        if bath2:  # the bath behind the bedroom, beside the master bath (one stack); the wardrobe stands in the bedroom
            t[bed2] = R(xC, WC, y(21), y(32))
            t[bath2] = R(xC, WC, y(32), y0 + H)
        else:
            t[bed2] = R(xC, WC, y(21), y0 + H)
    else:
        if not bath2:
            raise ValueError("the 3BHK hub plan needs a bath for bedroom 2")
        t[r["kitchen"]] = R(xC, WC, y0, y(10.5))
        outer, inner = _slice(R(xC, WC, y(10.5), y(15)), f(5), mirrored)  # inner: beside the dining room
        t[r["pooja"] or r["store"] or "Store"] = inner
        if not (r["pooja"] or r["store"]):
            extra["Store"] = "store"
        back = [n for n in (r["utility"], r["store"] if r["pooja"] else None) if n] or ["Utility"]
        if "Utility" in back and not r["utility"]:
            extra["Utility"] = "utility"
        for kk, n in enumerate(back):
            t[n] = Rect(outer.x0 + kk * outer.w / len(back), outer.y0, outer.x0 + (kk + 1) * outer.w / len(back), outer.y1)
        t[bed2] = R(xC, WC, y(15), y(27))
        t[f"Dress {bed2}"] = R(xC, WC, y(27), y(32))  # bedroom, dressing, bath: one suite, like the master's
        extra[f"Dress {bed2}"] = "dress"
        t[bath2] = R(xC, WC, y(32), y0 + H)
    _check_all_placed(r, t)
    return t, extra, foyer, (WA + WB + WC, H)


def _roles(rooms: list[dict[str, Any]], n_beds: int) -> dict[str, Any]:
    """Who is who in the programme: day rooms, bedrooms (master first), their baths, the common / powder baths."""
    occ = {r["name"]: r["occupancy"] for r in rooms}
    att = {r["name"]: r.get("attached_to") for r in rooms}
    area = {r["name"]: r["area"] for r in rooms}
    first = lambda o: next((r["name"] for r in rooms if r["occupancy"] == o), None)  # noqa: E731
    beds = [r["name"] for r in rooms if r["occupancy"] == "sleeping"]
    if not (first("living") and first("dining") and first("kitchen")) or len(beds) != n_beds:
        raise ValueError(f"the hub plan needs living, dining, kitchen and {n_beds} bedrooms")
    master = next((b for b in beds if "master" in b.lower()), max(beds, key=area.get))
    others = sorted(b for b in beds if b != master)
    bath_of = {att[n]: n for n in occ if att[n] and occ[n] in ("bathroom", "toilet")}
    common = sorted((n for n in occ if occ[n] in ("bathroom", "toilet") and not att[n]), key=lambda n: -area[n])
    powder = next((n for n in common if occ[n] == "toilet" or "powder" in n.lower()), None)
    common = [n for n in common if n != powder]
    if master not in bath_of and common:
        bath_of[master] = common.pop(0)
    return {"occ": occ, "area": area, "living": first("living"), "dining": first("dining"), "kitchen": first("kitchen"),
            "foyer": first("foyer"), "pooja": first("pooja"), "utility": first("utility"), "store": first("store"),
            "master": master, "others": others, "bath_of": bath_of, "common": common, "powder": powder}


def _check_all_placed(r: dict[str, Any], t: dict[str, Rect]) -> None:
    left = [n for n in r["occ"] if n not in t]
    if left:
        raise ValueError(f"hub plan has no place for {', '.join(left)}")


def _slice(cell: Rect, w: float, at_right: bool) -> tuple[Rect, Rect]:
    """(main, slice): a slice of width w off the cell's right or left side."""
    if at_right:
        return Rect(cell.x0, cell.y0, cell.x1 - w, cell.y1), Rect(cell.x1 - w, cell.y0, cell.x1, cell.y1)
    return Rect(cell.x0 + w, cell.y0, cell.x1, cell.y1), Rect(cell.x0, cell.y0, cell.x0 + w, cell.y1)


def _hub2(rooms: list[dict[str, Any]], frame: Rect, mirrored: bool) -> tuple[dict[str, Rect], dict[str, str], str, tuple[float, float]]:
    """2BHK on a narrow plot, feet (front, the road and the entrance, at the bottom):

        Master 13.5x11.5                Bedroom 2 12.5x11.5
        master bath 9x5.5 | Lobby 9x5.5 (half in each column) | common bath 8x5.5
        Dining 13.5x8.5                 Kitchen 12.5x8.5
        Living 19.5x12                            | utility (or pooja) 6.5x6
                                                  | Foyer 6.5x6

    Public, then family, then private, front to back. No sit-out: the living room takes the front, with the foyer on
    the corner beside it; the dining room and the kitchen are side by side behind; an open archway leads from the
    dining room to the one lobby, and both bedrooms and the common bath open off it.
    """
    r = _roles(rooms, 2)
    master, bed2 = r["master"], r["others"][0]
    mbath = r["bath_of"].get(master)
    cbath = r["bath_of"].get(bed2) or (r["common"].pop(0) if r["common"] else None)
    if not (mbath and cbath) or r["common"]:
        raise ValueError("the 2BHK hub plan needs a master bath and one common bath")
    asked = [n for n in (r["pooja"], r["utility"], r["store"]) if n]
    if len(asked) > 1:
        raise ValueError("the 2BHK hub plan holds one of pooja room, utility and store")
    wA, wC, depth = 13.5, 12.5, 37.5
    k = _scale(frame, wA + wC, depth)
    P, f, fy = _placer(frame, k, wA + wC, mirrored, _depth_k(frame, depth, k))
    half = 4.5  # the lobby takes this much of each column, either side of the middle wall
    wF = 6.5    # the foyer and the room behind it, on the corner
    foyer = r["foyer"] or "Foyer"
    t: dict[str, Rect] = {"Lobby": P(wA - half, 2 * half, 20.5, 26)}  # first in the dict: bedroom doors prefer it
    extra: dict[str, str] = {"Lobby": "circulation"}
    if not r["foyer"]:
        extra[foyer] = "foyer"
    t[r["living"]] = P(0, wA + wC - wF, 0, 12)
    t[foyer] = P(wA + wC - wF, wF, 0, 6)
    cell = asked[0] if asked else "Utility"  # behind the foyer: the pooja room (off the living room), else the utility
    if not asked:
        extra[cell] = "utility"
    t[cell] = P(wA + wC - wF, wF, 6, 12)
    t[r["dining"]] = P(0, wA, 12, 20.5)
    t[r["kitchen"]] = P(wA, wC, 12, 20.5)
    t[mbath] = P(0, wA - half, 20.5, 26)
    t[master] = P(0, wA, 26, depth)
    t[cbath] = P(wA + half, wC - half, 20.5, 26)
    t[bed2] = P(wA, wC, 26, depth)
    _check_all_placed(r, t)
    return t, extra, foyer, (f(wA + wC), fy(depth))


def _hub4(rooms: list[dict[str, Any]], frame: Rect, mirrored: bool) -> tuple[dict[str, Rect], dict[str, str], str, tuple[float, float]]:
    """4BHK, feet (front, the road and the entrance, at the bottom):

        Master 14.5x13 | bath / dress (outer)        | Bedroom 2 14x13 | bath / dress (outer)
        (the master and bedroom 2 run half way under the hub, so each opens off the end of the lobby)
        bath 3 (outer) | powder      | Lobby 9.5x12.5 | Bedroom 4 15x9.5
        Bedroom 3 16x10              |                | utility (outer) | bath 4
        Living 16x13.5               | Dining 9.5x11  | Kitchen 15x9
                                     | Foyer 9.5x6    | Kitchen 15x10 (front corner)

    Only the living room, the foyer and an open sit-out meet the entrance front. Every bedroom opens straight off the
    one lobby and has an outside wall; each has its own bath; the powder room opens off the lobby, back to back with
    bath 3 and the master bath (one stack); the kitchen and the utility are on the outer wall.
    """
    r = _roles(rooms, 4)
    master = r["master"]
    bed2, bed3, bed4 = r["others"][:3]
    mbath = r["bath_of"].get(master)
    bath2, bath3, bath4 = (r["bath_of"].get(b) or (r["common"].pop(0) if r["common"] else None) for b in (bed2, bed3, bed4))
    if not (mbath and bath2 and bath3 and bath4) or r["common"]:
        raise ValueError("the 4BHK hub plan needs a bath for every bedroom")
    if any(o == "study" for o in r["occ"].values()):
        raise ValueError("the 4BHK hub plan has no study")
    # the side columns narrow (16 to 14.5, 15 to 13.5) on a narrower plot before the sizes scale
    s = min(1.0, max(0.0, (frame.w / FT - 37.5) / 3.0))
    # a plot 43 ft wide or more gets a dining room for eight (10'6" x 13') and a lobby 2' shorter
    big = frame.w / FT >= 43.5
    wA, wB, wC, depth = 14.5 + 1.5 * s, 10.5 if big else 9.5, 13.5 + 1.5 * s, 42.5
    d_end = 19.0 if big else 17.0
    d_start = 5.75 if big else 6.0  # the big dining room is 13.25 ft deep: the 8-seat table needs 3.76 m clear between 150 mm walls
    k = _scale(frame, wA + wB + wC, depth, kmin=0.93)  # the 6' bath rows leave no room to shrink further
    f = lambda v: _snap(v * FT * k)  # noqa: E731
    ky = _depth_k(frame, depth, k)
    fy = lambda v: _snap(v * FT * ky)  # noqa: E731
    WA, WB, WC, H = f(wA), f(wB), f(wC), fy(depth)
    x0, y0 = frame.x0, frame.y0
    xA, xB, xC = (x0 + WC + WB, x0 + WC, x0) if mirrored else (x0, x0 + WA, x0 + WA + WB)
    y = lambda v: y0 + fy(v)  # noqa: E731
    R = lambda x, w, a, b: Rect(x, a, x + w, b)  # noqa: E731
    a_in, c_in = not mirrored, mirrored  # _slice side facing the hub for column A / column C
    foyer = r["foyer"] or "Foyer"
    t: dict[str, Rect] = {"Lobby": R(xB, WB, y(d_end), y(29.5))}  # first in the dict: bedroom doors prefer it
    extra: dict[str, str] = {"Lobby": "circulation"}
    if not r["foyer"]:
        extra[foyer] = "foyer"
    # column A: living, bedroom 3, then bath 3 (outer wall) with the powder room beside the lobby
    t[r["living"]] = R(xA, WA, y0, y(13.5))
    t[bed3] = R(xA, WA, y(13.5), y(23.5))
    row = R(xA, WA, y(23.5), y(29.5))
    if r["powder"]:
        row, t[r["powder"]] = _slice(row, f(5), a_in)
    t[bath3] = row
    # column B: foyer, dining, the lobby
    t[foyer] = R(xB, WB, y0, y(d_start))
    t[r["dining"]] = R(xB, WB, y(d_start), y(d_end))
    # column C. No sit-out: the kitchen on the front corner; the store (or pooja room) beside the dining room and the
    # utility on the outer wall behind it; then bedroom 4's bath and dressing area; bedroom 4
    t[r["kitchen"]] = R(xC, WC, y0, y(10))
    outer, inner = _slice(R(xC, WC, y(10), y(14.5)), f(7), c_in)
    t[r["pooja"] or r["store"] or "Store"] = inner
    if not (r["pooja"] or r["store"]):
        extra["Store"] = "store"
    back = [n for n in (r["utility"], r["store"] if r["pooja"] else None) if n] or ["Utility"]
    if "Utility" in back and not r["utility"]:
        extra["Utility"] = "utility"
    for kk, n in enumerate(back):
        t[n] = Rect(outer.x0 + kk * outer.w / len(back), outer.y0, outer.x0 + (kk + 1) * outer.w / len(back), outer.y1)
    main, sl = _slice(R(xC, WC, y(14.5), y(20)), WC - f(6), c_in)
    t[bath4], t[f"Dress {bed4}"] = sl, main  # bedroom 4, its dressing area, then the bath
    extra[f"Dress {bed4}"] = "dress"
    t[bed4] = R(xC, WC, y(20), y(29.5))
    # rear row: the master and bedroom 2 each run half way under the hub, so both open off the end of the lobby;
    # each has its bath (front) and walk-in dressing room (rear) in a slice on the outer wall
    half = _snap(WB / 2)
    mx0, mx1 = (xB + WB - half, xA + WA) if mirrored else (xA, xB + half)
    bx0, bx1 = (xC, xB + WB - half) if mirrored else (xB + half, xC + WC)
    for bed, bath, cell, at_right in ((master, mbath, Rect(mx0, y(29.5), mx1, y0 + H), mirrored),
                                      (bed2, bath2, Rect(bx0, y(29.5), bx1, y0 + H), not mirrored)):
        main, sl = _slice(cell, f(6.5), at_right)
        t[bed] = main
        t[f"Dress {bed}"] = Rect(sl.x0, sl.y0, sl.x1, y(34.5))  # bedroom, dressing, then the bath beyond it
        t[bath] = Rect(sl.x0, y(34.5), sl.x1, sl.y1)
        extra[f"Dress {bed}"] = "dress"
    _check_all_placed(r, t)
    return t, extra, foyer, (WA + WB + WC, H)


def _placer(frame: Rect, k: float, width_ft: float, mirrored: bool, ky: float | None = None):
    """Rect builder in feet from the front-left corner (x across, y back), mirrored left-right when asked; `ky` scales
    the depth when it differs from the width's scale (_depth_k)."""
    f = lambda v: _snap(v * FT * k)  # noqa: E731
    fy = lambda v: _snap(v * FT * (ky or k))  # noqa: E731
    W = f(width_ft)

    def P(x: float, w: float, a: float, b: float) -> Rect:
        x0, x1 = f(x), f(x + w)
        if mirrored:
            x0, x1 = W - x1, W - x0
        return Rect(frame.x0 + x0, frame.y0 + fy(a), frame.x0 + x1, frame.y0 + fy(b))
    return P, f, fy


def _narrow3(rooms: list[dict[str, Any]], frame: Rect, mirrored: bool) -> tuple[dict[str, Rect], dict[str, str], str, tuple[float, float]]:
    """3BHK on a narrow plot (30 ft wide): a central passage, feet (front at the bottom):

        Master 13.5x12           | master bath | bath 2
        Bedroom 3 13.5x10        | Lobby 4     | Bedroom 2 10x12.5
        Dining 13.5x9          |  (passage)  | common bath 10x5.5
                                 |             | utility 10x4
        Living 13.5x13           | Kitchen 14x9.5
                                 | Foyer 6x6 | pooja / sit-out

    The front door opens into the foyer, the foyer into the living room; the kitchen and the passage open off the
    dining room; the three bedrooms and the common bath open off the one passage; the master bath and bath 2 sit back
    to back at the rear.
    """
    r = _roles(rooms, 3)
    master = r["master"]
    bed2, bed3 = r["others"][:2]
    mbath = r["bath_of"].get(master)
    bath2 = r["bath_of"].get(bed2) or (r["common"].pop(0) if len(r["common"]) > 1 else None)
    cbath = r["bath_of"].get(bed3) or (r["common"].pop(0) if r["common"] else None) or r["powder"]
    if not (mbath and bath2 and cbath) or r["common"] or any(o == "study" for o in r["occ"].values()):
        raise ValueError("the narrow 3BHK plan needs a master bath, bath 2 and a common bath")
    sw = min(1.0, max(0.0, (frame.w / FT - 25.0) / 2.5))  # 25 to 27.5 ft wide: the columns narrow, then scale
    wA, wL, wC, depth = 11.5 + 1.5 * sw, 4.25 - 0.25 * sw, 9.0 + 1.5 * sw, 44.0  # 230 mm walls take 60 mm more than 200 and 150 mm walls leave a 4 ft lobby under 1 m clear: the lobby grows, the master column gives up 0.5 ft
    k = _scale(frame, wA + wL + wC, depth, kmin=0.93)
    P, f, fy = _placer(frame, k, wA + wL + wC, mirrored, _depth_k(frame, depth, k))
    dd = 9.0 if sw < 0.2 else 8.75  # the dining depth, feet (the narrowest plots lose the most to the wall thickness)
    xL, xC = wA, wA + wL
    foyer = r["foyer"] or "Foyer"
    t: dict[str, Rect] = {"Lobby": P(xL, wL, 16.5, 37.5)}
    extra: dict[str, str] = {"Lobby": "circulation"}
    if not r["foyer"]:
        extra[foyer] = "foyer"
    t[r["living"]] = P(0, wA, 0, 12.5)
    t[r["dining"]] = P(0, wA, 12.5, 12.5 + dd)  # 4 ft of wall shared with the kitchen: room for its door; 9 ft (8.75 on a wider plot) keeps 2.4 m clear between 150 mm walls
    t[bed3] = P(0, wA, 12.5 + dd, 32)
    t[master] = P(0, wA, 32, depth)  # the master is the largest bedroom, the living room larger still
    t[foyer] = P(xL, 6, 0, 6)
    # no sit-out: the corner beside the foyer is the pooja room (door off the foyer) or a store off the kitchen
    corner = r["pooja"] or r["store"] or "Store"
    if corner == "Store" and not r["store"]:
        extra["Store"] = "store"
    t[corner] = P(xL + 6, wL + wC - 6, 0, 6)
    t[r["kitchen"]] = P(xL, wL + wC, 6, 16.5)
    service = [n for n in (r["utility"], r["store"] if r["pooja"] else None) if n] or ["Utility"]
    if "Utility" in service and not r["utility"]:
        extra["Utility"] = "utility"
    for kk, n in enumerate(service):
        t[n] = P(xC + kk * wC / len(service), wC / len(service), 16.5, 20.5)  # 4 ft: 0.9 m clear between 150 mm walls
    t[cbath] = P(xC, wC, 20.5, 26.25)  # 5.75 ft: the bath stays within the 1.8 ratio between 150 mm walls
    t[bed2] = P(xC, wC, 26.25, 37.5)
    t[mbath] = P(xL, 7, 37.5, depth)
    t[bath2] = P(xL + 7, wL + wC - 7, 37.5, depth)
    _check_all_placed(r, t)
    return t, extra, foyer, (f(wA + wL + wC), fy(depth))


def duplex_tiles(levels: list[list[dict[str, Any]]], frame: Rect, mirrored: bool, stair_w: float, stair_l: float
                 ) -> tuple[list[tuple[dict[str, Rect], dict[str, str], str]], tuple[float, float]]:
    """G+1 3BHK on a narrow plot (30 ft wide), feet (front at the bottom). The stair core keeps its own size.

        ground                                         first floor
        Bedroom 2 13.5x10      | bath 2 | utility       Master bath | dress     | Terrace (over the kitchen)
        Dining 13.5x9          | Kitchen 13.5x9        Master 13.5x12.5        |
                               | store  | Stair        Bedroom 3 13.5x12.5     | Lobby  | Stair
                               | pooja  |              (front, over the living)| (over the store and pooja)
        Living 13.5x14         | Foyer 13.5x6.5                                | Common bath (over the foyer)

    The front door opens into the foyer; the stair rises from the foyer and lands on the upstairs lobby beside it;
    every upstairs room opens off that lobby.
    """
    if len(levels) != 2:
        raise ValueError("the duplex plan has two floors")
    g, u = (_roles_any(lv) for lv in levels)
    gb = [n for n, o in g["occ"].items() if o == "sleeping"]
    ub = [n for n, o in u["occ"].items() if o == "sleeping"]
    if len(gb) != 1 or len(ub) != 2 or not (g["living"] and g["dining"] and g["kitchen"]):
        raise ValueError("the duplex plan has living, dining, kitchen and one bedroom below, two bedrooms above")
    known = {"living", "dining", "kitchen", "foyer", "pooja", "utility", "store", "sleeping", "bathroom", "toilet"}
    if any(o not in known for lv in (g, u) for o in lv["occ"].values()) or any(
            o == "toilet" for o in g["occ"].values()):
        raise ValueError("the duplex plan has no study, servant room or powder room")
    gbath = [n for n, o in g["occ"].items() if o in ("bathroom", "toilet")]
    ubath = [n for n, o in u["occ"].items() if o in ("bathroom", "toilet")]
    master = next((b for b in ub if "master" in b.lower()), max(ub, key=u["area"].get))
    bed3 = next(b for b in ub if b != master)
    mbath = next((n for n in ubath if u["att"].get(n) == master), None)
    cbath = next((n for n in ubath if n != mbath), None)
    if len(gbath) != 1 or not (mbath and cbath) or len(ubath) != 2:
        raise ValueError("the duplex plan needs one bath below and a master bath and a common bath above")
    sw, sl = math.ceil(stair_w / FT * 2) / 2, math.ceil(stair_l / FT * 2) / 2  # the stair core, feet
    # the rooms column and the strip narrow (13.5 to 12.5, 6.5 to 6) to fit the plot before anything scales
    spare = frame.w / FT - sw - 20.0
    wA, wS, depth = 12.5 + min(1.0, max(0.0, spare - 0.5)), 6.0 + min(0.5, max(0.0, spare - 1.5)), 33.0
    width = wA + wS + sw
    k = _scale(frame, width, depth, kmin=0.95)
    if k * sw * FT < stair_w or k * sl * FT < stair_l:  # the stair never shrinks
        k = min(1.0, max(stair_w / (sw * FT), stair_l / (sl * FT)))
        if k * width * FT > frame.w + 1 or k * depth * FT > frame.h + 1:
            raise ValueError("plot too small for the duplex plan")
    P, f, _ = _placer(frame, k, width, mirrored)  # (the duplex keeps one scale: its stair sets it)
    y1 = 6.5 + sl  # the stair core and the strip beside it end here
    xS, xT = wA, wA + wS  # the strip (the lobby upstairs) and the stair
    stair = P(xT, sw, 6.5, y1)

    # ground floor
    t: dict[str, Rect] = {}
    ex: dict[str, str] = {"Stair": "stair"}
    foyer = g["foyer"] or "Foyer"
    if not g["foyer"]:
        ex[foyer] = "foyer"
    t[foyer] = P(xS, wS + sw, 0, 6.5)
    t["Stair"] = stair
    t[g["living"]] = P(0, wA, 0, 14)
    t[g["dining"]] = P(0, wA, 14, 23)
    t[gb[0]] = P(0, wA, 23, depth)
    store = g["store"] or "Store"
    if not g["store"]:
        ex[store] = "store"
    if g["pooja"]:
        t[g["pooja"]] = P(xS, wS, 6.5, 11.5)
        t[store] = P(xS, wS, 11.5, y1)
    else:
        t[store] = P(xS, wS, 6.5, y1)
    t[g["kitchen"]] = P(xS, wS + sw, y1, y1 + 9)
    t[gbath[0]] = P(xS, 7.5, y1 + 9, depth)
    util = g["utility"] or "Utility"
    if not g["utility"]:
        ex[util] = "utility"
    t[util] = P(xS + 7.5, wS + sw - 7.5, y1 + 9, depth)
    _check_all_placed(g, t)
    ground = (t, ex, foyer)

    # first floor
    t2: dict[str, Rect] = {"Lobby": P(xS, wS, 6.5, y1), "Stair": stair}
    ex2: dict[str, str] = {"Lobby": "circulation", "Stair": "stair"}
    t2[cbath] = P(xS, wS + sw, 0, 6.5)
    t2[bed3] = P(0, wA, 0, 12.5)
    t2[master] = P(0, wA, 12.5, 25)
    t2[mbath] = P(0, 7, 25, depth)  # the master bath on the outer wall, the walk-in dressing room beside it
    t2[f"Dress {master}"] = P(7, wA - 7, 25, depth)
    ex2[f"Dress {master}"] = "dress"
    t2["Terrace"] = P(xS, wS + sw, y1, depth)  # an open terrace over the kitchen, off the lobby
    ex2["Terrace"] = "terrace"
    _check_all_placed(u, t2)
    return [ground, (t2, ex2, "Lobby")], (f(width), f(depth))


def _roles_any(rooms: list[dict[str, Any]]) -> dict[str, Any]:
    occ = {r["name"]: r["occupancy"] for r in rooms}
    first = lambda o: next((r["name"] for r in rooms if r["occupancy"] == o), None)  # noqa: E731
    return {"occ": occ, "att": {r["name"]: r.get("attached_to") for r in rooms}, "area": {r["name"]: r["area"] for r in rooms},
            "living": first("living"), "dining": first("dining"), "kitchen": first("kitchen"), "foyer": first("foyer"),
            "pooja": first("pooja"), "utility": first("utility"), "store": first("store")}
