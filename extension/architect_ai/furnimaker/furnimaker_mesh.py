"""FurniMaker mesh route: one furniture photo -> a light, coloured mesh at real size, as JSON for SketchUp.

Runs in its own environment on A: (PyTorch + TripoSR, MIT; approved by the owner 2026-11-13), started by the
ARCHITECT AI extension as a separate process, so SketchUp never blocks. The stages follow what the public FurniMesh pages
describe for a SketchUp model (replica/recon.md): background removal, single-image 3D, then a light mesh with smooth
surfaces at a known scale. Everything runs on this computer; nothing is uploaded.

    python furnimaker_mesh.py PHOTO OUT.json --size W D H --faces 25000 [--colours 6] [--crop X0 Y0 X1 Y1] [--tsr A:/SKETCHUP/FurniMaker/TripoSR]

OUT.json: {"ok", "verts": [[x, y, z] mm], "faces": [[i, j, k]], "face_mat": [m], "mats": [[r, g, b]], "stats": {...}}.
SketchUp axes: z up, the piece's front toward -y (the photo's camera side), standing on z = 0, centred on x and y.
"""
import argparse
import json
import os
import sys
import time
import types

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))) # the shared colour helpers (furnimaker_design)


def shim_marching_cubes():
    """TripoSR imports torchmcubes (a CUDA build); PyMCubes gives the same surface from a prebuilt wheel. torchmcubes
    returns vertices in (z, y, x) index order and TripoSR swaps them back, so the shim returns that order too."""
    import mcubes
    import torch

    def marching_cubes(vol, thresh):
        v, f = mcubes.marching_cubes(vol.detach().cpu().numpy(), float(thresh))
        return torch.from_numpy(np.ascontiguousarray(v[:, [2, 1, 0]]).astype(np.float32)), torch.from_numpy(f.astype(np.int64))

    sys.modules['torchmcubes'] = types.SimpleNamespace(marching_cubes=marching_cubes)


def photo_to_mesh(photo, tsr_dir, resolution=256, foreground=0.85, crop=None):
    """TripoSR: the piece's box cut from the photo (crop: fractions x0 y0 x1 y1), background off, the piece scaled to
    fill the frame on grey, one image to a coloured mesh (trimesh)."""
    sys.path.insert(0, tsr_dir)
    shim_marching_cubes()
    import rembg
    import torch
    from PIL import Image
    from tsr.system import TSR
    from tsr.utils import remove_background, resize_foreground

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    model = TSR.from_pretrained('stabilityai/TripoSR', config_name='config.yaml', weight_name='model.ckpt')
    model.renderer.set_chunk_size(8192)
    model.to(device)
    from PIL import ImageOps
    src = ImageOps.exif_transpose(Image.open(photo)) # as the owner sees it (a phone photo's orientation)
    if crop:
        x0, y0, x1, y1 = crop
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            raise ValueError(f'crop {crop}: fractions 0-1, left < right, top < bottom')
        src = src.crop((round(x0 * src.width), round(y0 * src.height), round(x1 * src.width), round(y1 * src.height)))
    if src.mode in ('RGBA', 'LA') and src.getextrema()[-1][0] < 250: # already cut out: keep its own transparency
        img = src.convert('RGBA')
    else:
        img = remove_background(src.convert('RGB'), rembg.new_session())
    img = resize_foreground(img, foreground)
    arr = np.asarray(img).astype(np.float32) / 255.0
    arr = arr[:, :, :3] * arr[:, :, 3:4] + (1 - arr[:, :, 3:4]) * 0.5
    with torch.no_grad():
        codes = model([Image.fromarray((arr * 255.0).astype(np.uint8))], device=device)
        mesh = model.extract_mesh(codes, True, resolution=resolution)[0]
    return mesh, device


def to_sketchup(mesh, size, faces, colours):
    """The raw mesh -> SketchUp's frame at the confirmed size: the largest connected piece kept, outward normals, z up and
    front toward -y, reduced to `faces` triangles, colours as `colours` materials, scaled to W x D x H mm."""
    import trimesh
    from scipy.spatial import cKDTree

    parts = mesh.split(only_watertight=False)
    if len(parts) > 1: # loose crumbs from the marching cubes: keep the pieces that matter (>= 2 % of the faces)
        big = [p for p in parts if len(p.faces) >= 0.02 * len(mesh.faces)]
        mesh = trimesh.util.concatenate(big or [max(parts, key=lambda p: len(p.faces))])
    # TripoSR's frame: z is up and the photo's camera sits on +x (measured 2026-11-13: an armchair's backrest came out
    # on -x); turning -90 about z puts the camera side at -y, SketchUp's front
    mesh.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [0, 0, 1]))
    # a three-quarter photo leaves the piece turned in the camera's frame: square its footprint to the axes (the
    # smallest bounding rectangle of the plan), keeping the turn under 45 degrees so the side nearest the camera is the front
    mesh.apply_transform(trimesh.transformations.rotation_matrix(facing_turn(mesh.vertices), [0, 0, 1]))
    if signed_volume(mesh) < 0: # outward normals, also on a mesh with holes
        mesh.invert()
    # the network's surface carries a fine ripple (its sampling grid): Taubin smoothing evens it without shrinking the piece
    trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=-0.53, iterations=12)
    src_v, src_c = mesh.vertices.copy(), np.asarray(mesh.visual.vertex_colors)[:, :3].astype(np.float64)
    if len(mesh.faces) > faces:
        mesh = mesh.simplify_quadric_decimation(face_count=int(faces))
    # colours: each kept vertex takes its nearest original vertex's colour; faces then become a few material regions
    near = cKDTree(src_v).query(mesh.vertices)[1]
    fc = src_c[near][mesh.faces].mean(axis=1)
    mats, labels = material_regions(mesh, fc, colours)
    lo, hi = mesh.vertices.min(axis=0), mesh.vertices.max(axis=0)
    ext = np.maximum(hi - lo, 1e-9)
    w, d, h = size
    s = np.array([w, d, h], dtype=np.float64) / ext
    v = (mesh.vertices - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]) * s
    return v, mesh.faces, labels, mats, {'scale': s.round(2).tolist(), 'raw_extent': ext.round(4).tolist()}


def signed_volume(mesh):
    """The signed volume of the triangles about their centroid: positive when the faces wind outward. Unlike
    trimesh's volume it needs no watertight mesh."""
    v = mesh.vertices - mesh.vertices.mean(axis=0)
    a, b, c = v[mesh.faces[:, 0]], v[mesh.faces[:, 1]], v[mesh.faces[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0)


def footprint_angle(xy):
    """The turn (radians, in [-pi/4, pi/4)) of the smallest-area rectangle round the plan points: rotating by minus it
    squares the footprint to the axes."""
    from scipy.spatial import ConvexHull
    h = xy[ConvexHull(xy).vertices]
    best = (np.inf, 0.0)
    for a, b in zip(h, np.roll(h, -1, axis=0)):
        ang = np.arctan2(b[1] - a[1], b[0] - a[0])
        ang = (ang + np.pi / 4) % (np.pi / 2) - np.pi / 4
        c, s = np.cos(-ang), np.sin(-ang)
        r = xy @ np.array([[c, s], [-s, c]])
        area = np.ptp(r[:, 0]) * np.ptp(r[:, 1])
        if area < best[0]:
            best = (area, ang)
    return best[1]


def facing_turn(v):
    """The turn (radians) about z that faces the piece front toward -y. A piece with a high back (a chair's or sofa's
    backrest, a bed's headboard): the plan centre of its top 20 % (above arms) lies off the middle, so that direction becomes the rear
    (+y). A piece without one (a table, a cabinet): its footprint is squared to the axes, the camera side kept as front."""
    lo, hi = v.min(axis=0), v.max(axis=0)
    top = v[v[:, 2] > lo[2] + 0.8 * (hi[2] - lo[2])]
    off = top[:, :2].mean(axis=0) - v[:, :2].mean(axis=0)
    if np.linalg.norm(off) > 0.08 * np.ptp(v[:, :2], axis=0).max():
        return np.pi / 2 - np.arctan2(off[1], off[0])
    return -footprint_angle(v[:, :2])


def smooth_labels(mesh, labels, k, rounds=8):
    """Face colours by majority of each face and its neighbours, a few rounds: speckle from photo glare and texture
    noise merges into whole areas (leather, wood) instead of a patchwork."""
    adj = mesh.face_adjacency
    for _ in range(rounds):
        votes = np.zeros((len(labels), k))
        np.add.at(votes, (np.arange(len(labels)), labels), 1.5) # a face keeps a little extra weight on its own colour
        np.add.at(votes, (adj[:, 0], labels[adj[:, 1]]), 1)
        np.add.at(votes, (adj[:, 1], labels[adj[:, 0]]), 1)
        labels = votes.argmax(1)
    return labels.tolist()


def material_regions(mesh, face_rgb, k, merge=12.0, island=0.015):
    """Face colours -> a few whole material regions, as a modeller paints parts (wood, fabric, metal), not as the photo's
    light and shade fall. Clusters in Lab with lightness counted at half (shading changes lightness far more than hue);
    clusters closer than `merge` merge; labels are smoothed over neighbours; any region under `island` of the area is
    absorbed by the neighbour it shares most edges with. Each material: its region's median hue at the lit side.
    Returns (rgb per material, label per face)."""
    import scipy.sparse as sp
    from scipy.sparse.csgraph import connected_components

    from furnimaker_design import clusters, to_lab, to_rgb
    lab = to_lab(face_rgb)
    w = lab * [0.5, 1.0, 1.0]
    centres, labels = clusters(w, min(k, len(w)))
    while len(centres) > 1: # merge the closest pair of materials while they are near one colour
        d = np.linalg.norm(centres[:, None] - centres[None], axis=-1) + np.eye(len(centres)) * 1e9
        i, j = np.unravel_index(np.argmin(d), d.shape)
        if d[i, j] > merge:
            break
        labels[labels == j] = i
        labels[labels > j] -= 1
        centres = np.array([w[labels == c].mean(0) for c in range(len(centres) - 1)])
    labels = np.asarray(smooth_labels(mesh, np.asarray(labels), len(centres), rounds=12))
    area = mesh.area_faces
    adj = mesh.face_adjacency
    for _ in range(4): # small islands join their neighbour
        same = adj[labels[adj[:, 0]] == labels[adj[:, 1]]]
        g = sp.coo_matrix((np.ones(len(same)), (same[:, 0], same[:, 1])), shape=(len(labels), len(labels)))
        n, comp = connected_components(g, directed=False)
        size = np.bincount(comp, weights=area, minlength=n) / area.sum()
        small = size < island
        if not small[comp].any():
            break
        cross = adj[comp[adj[:, 0]] != comp[adj[:, 1]]]
        votes = {}
        for a, b in np.vstack([cross, cross[:, ::-1]]):
            if small[comp[a]]:
                votes.setdefault(comp[a], {}).setdefault(labels[b], 0)
                votes[comp[a]][labels[b]] += 1
        for c, v in votes.items():
            labels[comp == c] = max(v, key=v.get)
    # a glare or shadow patch: a region enclosed by one other region, under 15 % of the area and of nearly its hue
    # (Lab a, b within 12) is that region's light and shade, not a part of its own (a wood frame round dark fabric stays)
    for _ in range(3):
        same = adj[labels[adj[:, 0]] == labels[adj[:, 1]]]
        g = sp.coo_matrix((np.ones(len(same)), (same[:, 0], same[:, 1])), shape=(len(labels), len(labels)))
        n, comp = connected_components(g, directed=False)
        size = np.bincount(comp, weights=area, minlength=n) / area.sum()
        cross = adj[comp[adj[:, 0]] != comp[adj[:, 1]]]
        around = {}
        for a, b in np.vstack([cross, cross[:, ::-1]]):
            around.setdefault(comp[a], set()).add(labels[b])
        merged = False
        for c, nb in around.items():
            if len(nb) != 1 or size[c] >= 0.15:
                continue
            (o,) = nb
            here, there = lab[comp == c], lab[labels == o]
            if np.hypot(*(np.median(here[:, 1:], axis=0) - np.median(there[:, 1:], axis=0))) < 12:
                labels[comp == c] = o
                merged = True
        if not merged:
            break
    used = np.unique(labels)
    labels = np.searchsorted(used, labels)
    mats = []
    for m in range(len(used)):
        px = lab[labels == m]
        mats.append(to_rgb([[np.percentile(px[:, 0], 65), np.median(px[:, 1]), np.median(px[:, 2])]])[0].tolist())
    return mats, labels.tolist()


def kmeans(x, k, iters=20, seed=1):
    """Plain k-means on colours (no scikit-learn): k centres, each face's centre index."""
    k = max(1, min(k, len(x)))
    rng = np.random.default_rng(seed)
    c = x[rng.choice(len(x), k, replace=False)]
    for _ in range(iters):
        lab = ((x[:, None, :] - c[None, :, :]) ** 2).sum(-1).argmin(1)
        new = np.array([x[lab == i].mean(0) if (lab == i).any() else c[i] for i in range(k)])
        if np.allclose(new, c):
            break
        c = new
    return c.clip(0, 255).round().astype(int).tolist(), lab.tolist()


def main(argv=None):
    for name in ('stdout', 'stderr'): # pythonw has no console: libraries that print progress must not fail
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, 'w', encoding='utf-8'))
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('photo')
    ap.add_argument('out')
    ap.add_argument('--size', type=float, nargs=3, required=True, metavar=('W', 'D', 'H'))
    ap.add_argument('--faces', type=int, default=25000)
    ap.add_argument('--colours', type=int, default=5)
    ap.add_argument('--resolution', type=int, default=256)
    ap.add_argument('--crop', type=float, nargs=4, metavar=('X0', 'Y0', 'X1', 'Y1'))
    ap.add_argument('--tsr', default=os.environ.get('FURNIMAKER_TSR', 'A:/SKETCHUP/FurniMaker/TripoSR'))
    a = ap.parse_args(argv)
    t0 = time.time()
    try:
        if not all(50 <= x <= 4000 for x in a.size): # a furniture or decor piece, in mm
            raise ValueError(f'size {a.size} mm is not a furniture size (50-4000 each way)')
        if not 1000 <= a.faces <= 200000:
            raise ValueError('faces must be 1000-200000')
        mesh, device = photo_to_mesh(a.photo, a.tsr, a.resolution, crop=a.crop)
        raw = len(mesh.faces)
        v, f, lab, mats, st = to_sketchup(mesh, a.size, a.faces, a.colours)
        out = {'ok': True, 'verts': np.round(v, 2).tolist(), 'faces': f.tolist(), 'face_mat': lab, 'mats': mats,
               'stats': dict(st, raw_faces=raw, faces=len(f), verts=len(v), device=device, seconds=round(time.time() - t0, 1))}
    except Exception as e: # the extension shows the reason
        out = {'ok': False, 'error': f'{type(e).__name__}: {e}', 'stats': {'seconds': round(time.time() - t0, 1)}}
    tmp = a.out + '.part'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(out, fh)
    os.replace(tmp, a.out) # the extension sees the file only when it is complete
    return 0 if out['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
