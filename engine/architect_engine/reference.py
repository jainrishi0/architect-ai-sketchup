"""Stage 2: a reference photo turned into design decisions, deterministically and without an AI model.

The extension decodes the image with SketchUp's own Sketchup::ImageRep (any format SketchUp reads, no extra library)
and sends a pixel sample. Here:
1. palette: deterministic k-means in CIELAB (same image -> same palette), colours with their share of the image;
2. concepts ranked by how close their wall / floor colours are to the palette;
3. for each palette colour, the nearest wall finish and the nearest floor finish.

What this does NOT do: read the room's layout, furniture, dimensions or geometry from the photo. A picture's colours
say nothing reliable about sizes; the model's geometry stays exactly as built from the drawing.
"""

import numpy as np

from .concepts import CONCEPTS
from .furniture.finishes import FINISHES



def _used(field):
    """Finishes the concepts use for walls / floors: real wall and floor materials, not furniture woods or fabrics."""
    out = set()
    for c in CONCEPTS.values():
        for rt in c["room_types"].values():
            v = rt[field]
            out |= {v["lower"], v["upper"]} if isinstance(v, dict) else {v}
    return sorted(out)


WALLS, FLOORS = _used("walls"), _used("floor")
MAX_PIXELS = 20000


def lab(rgb):
    """sRGB 0-255 (N x 3) -> CIELAB (D65)."""
    c = np.asarray(rgb, dtype=float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]).T
    xyz /= np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], axis=1)


def palette(pixels, k=5, iterations=20):
    """Dominant colours: [{rgb, share}] largest first. Deterministic: seeds are lightness quantiles, no randomness."""
    if not 1 <= k <= 8:
        raise ValueError("colours: 1 to 8")
    px = np.asarray(pixels, dtype=float).reshape(-1, 3)
    if len(px) == 0 or px.min() < 0 or px.max() > 255:
        raise ValueError("pixels must be a non-empty list of [r, g, b] values 0-255")
    if len(px) > MAX_PIXELS:
        px = px[np.linspace(0, len(px) - 1, MAX_PIXELS).astype(int)]
    L = lab(px)
    U, counts = np.unique(px, axis=0, return_counts=True)
    LU = lab(U)
    k = min(k, len(U))
    # greedy k-means++ seeding, no randomness: the commonest colour, then each time the colour that is far from every
    # seed AND frequent (distance^2 x pixel count), so a small but distinct colour still gets its own cluster
    seeds = [int(np.argmax(counts))]
    for _ in range(k - 1):
        d2 = ((LU[:, None, :] - LU[seeds][None]) ** 2).sum(-1).min(1)
        seeds.append(int(np.argmax(d2 * counts)))
    centres = LU[seeds]
    for _ in range(iterations):
        nearest = np.argmin(((L[:, None, :] - centres[None]) ** 2).sum(-1), axis=1)
        new = np.array([L[nearest == i].mean(0) if (nearest == i).any() else centres[i] for i in range(k)])
        if np.allclose(new, centres):
            break
        centres = new
    out = []
    for i in range(k):
        members = nearest == i
        if members.any():
            out.append({"rgb": [int(round(v)) for v in px[members].mean(0)], "share": round(float(members.mean()), 3)})
    return sorted(out, key=lambda c: -c["share"])


def _colour(fid):
    f = fid["upper"] if isinstance(fid, dict) else fid  # split wall: the upper finish is what a photo mostly shows
    return FINISHES[f]["color"]


def _nearest(rgb, ids):
    d = ((lab([FINISHES[f]["color"] for f in ids]) - lab([rgb])) ** 2).sum(1)
    return ids[int(np.argmin(d))]


def match(pixels, k=5):
    pal = palette(pixels, k)
    P = lab([c["rgb"] for c in pal])
    share = np.array([c["share"] for c in pal])
    ranked = []
    for cid, c in CONCEPTS.items():
        main = c["room_types"]["living"]
        cols = [_colour(main["walls"]), _colour(main["floor"]), _colour(c["room_types"]["bedroom"]["walls"])]
        # each concept colour finds its closest palette colour; large palette colours count more
        d = ((lab(cols)[:, None, :] - P[None]) ** 2).sum(-1) ** 0.5 / (0.5 + share[None])
        ranked.append({"concept": cid, "name": c["name"], "distance": round(float(d.min(1).mean()), 1)})
    ranked.sort(key=lambda r: r["distance"])
    return {"palette": [{**c, "wall_finish": _nearest(c["rgb"], WALLS), "floor_finish": _nearest(c["rgb"], FLOORS)} for c in pal],
            "concepts": ranked, "best": ranked[0]["concept"],
            "limits": "Colours only: the photo's layout, furniture and dimensions are not read; the model geometry is unchanged."}
