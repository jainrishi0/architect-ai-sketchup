"""Pure-torch stand-in for the two nvdiffrast calls o_voxel.postprocess.to_glb needs (rasterize + interpolate, UV space).
Why: nvdiffrast (and nvdiffrec) are under the NVIDIA Source Code License (1-Way Commercial): research/evaluation use only
for everyone but NVIDIA. This file is original MIT-style code; it implements only what to_glb uses:
  rasterize(ctx, pos[1,V,4], tri[F,3], resolution=[H,W]) -> (rast[1,H,W,4]=(u,v,z=0,tri_id+1), None)
  interpolate(attr[1,V,C], rast, tri) -> ([1,H,W,C], None)
Conventions match nvdiffrast: clip x,y in [-1,1] -> pixel (x+1)/2*W, row 0 = y=-1; centre sampling; vertex weights
(1-u-v, u, v) for tri vertices (0,1,2). Both windings are rasterised. Overlapping triangles: arbitrary winner (UV atlas has none).
shortcut: no anti-aliasing / gradients / perspective-correct z; fine for UV-space texel lookup, not for a general renderer."""
import sys, types
import torch


class RasterizeCudaContext:
    def __init__(self, device=None):
        self.device = device


def rasterize(ctx, pos, tri, resolution, grad_db=False, max_cand=6_000_000):
    H, W = int(resolution[0]), int(resolution[1])
    p, tri = pos[0].float(), tri.long()
    dev = p.device
    x = (p[:, 0] / p[:, 3] * 0.5 + 0.5) * W
    y = (p[:, 1] / p[:, 3] * 0.5 + 0.5) * H
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    xa, ya, xb, yb, xc, yc = x[a], y[a], x[b], y[b], x[c], y[c]
    d1x, d1y, d2x, d2y = xb - xa, yb - ya, xc - xa, yc - ya
    area = d1x * d2y - d1y * d2x
    ix0 = torch.ceil(torch.minimum(torch.minimum(xa, xb), xc) - 0.5).clamp(0, W - 1).long()
    ix1 = torch.floor(torch.maximum(torch.maximum(xa, xb), xc) - 0.5).clamp(0, W - 1).long()
    iy0 = torch.ceil(torch.minimum(torch.minimum(ya, yb), yc) - 0.5).clamp(0, H - 1).long()
    iy1 = torch.floor(torch.maximum(torch.maximum(ya, yb), yc) - 0.5).clamp(0, H - 1).long()
    nx, ny = ix1 - ix0 + 1, iy1 - iy0 + 1
    ok = (area.abs() > 1e-12) & (nx > 0) & (ny > 0) & torch.isfinite(area)
    dim = torch.maximum(nx, ny)
    out = torch.zeros(H * W, 4, device=dev)
    lo, K = 0, 1
    while lo < max(H, W):
        sel = torch.nonzero(ok & (dim > lo) & (dim <= K)).squeeze(1)
        step = max(1, max_cand // (K * K))
        ar = torch.arange(K, device=dev)
        for s in range(0, sel.numel(), step):
            f = sel[s:s + step]
            px = ix0[f][:, None, None] + ar[None, None, :]          # F,1,K
            py = iy0[f][:, None, None] + ar[None, :, None]          # F,K,1
            cx, cy = px + 0.5 - xa[f][:, None, None], py + 0.5 - ya[f][:, None, None]
            inv = 1.0 / area[f][:, None, None]
            u = (cx * d2y[f][:, None, None] - cy * d2x[f][:, None, None]) * inv
            v = (d1x[f][:, None, None] * cy - d1y[f][:, None, None] * cx) * inv
            eps = 1e-6
            m = (u >= -eps) & (v >= -eps) & (u + v <= 1 + eps) & (px <= ix1[f][:, None, None]) & (py <= iy1[f][:, None, None])
            fi = f[:, None, None].expand_as(u)[m]
            idx = (py.expand_as(u) * W + px.expand_as(u))[m]
            out[idx] = torch.stack([u[m], v[m], torch.zeros_like(u[m]), (fi + 1).float()], 1)
        lo, K = K, K * 2
    return out.view(1, H, W, 4), None


def interpolate(attr, rast, tri, rast_db=None, diff_attrs=None):
    t = rast[0, ..., 3].long()
    m = t > 0
    verts = tri.long()[(t - 1).clamp(min=0)]                       # H,W,3
    A = attr[0][verts]                                             # H,W,3,C
    u, v = rast[0, ..., 0:1], rast[0, ..., 1:2]
    o = (1 - u - v) * A[..., 0, :] + u * A[..., 1, :] + v * A[..., 2, :]
    return (o * m[..., None])[None], None


def install():
    """Register as `nvdiffrast.torch` ONLY if the real package is absent."""
    try:
        import nvdiffrast.torch  # noqa: F401
        return False
    except ImportError:
        pass
    pkg, mod = types.ModuleType("nvdiffrast"), types.ModuleType("nvdiffrast.torch")
    for n in ("RasterizeCudaContext", "rasterize", "interpolate"):
        setattr(mod, n, globals()[n])
    pkg.torch = mod
    sys.modules["nvdiffrast"], sys.modules["nvdiffrast.torch"] = pkg, mod
    return True


def selftest(device="cpu"):
    """One triangle covering the lower-left half of a 4x4 target, plus its mirrored winding; checks coverage and interpolation."""
    pos = torch.tensor([[[-1, -1, 0, 1], [1, -1, 0, 1], [-1, 1, 0, 1]]], dtype=torch.float32, device=device)
    for tri in ([[0, 1, 2]], [[0, 2, 1]]):
        tri = torch.tensor(tri, dtype=torch.int32, device=device)
        r, _ = rasterize(None, pos, tri, [4, 4])
        cov = (r[0, ..., 3] > 0).sum().item()
        assert cov == 10, cov                                      # centres with x+y<=4 (incl. 4 on the diagonal)
        a = torch.tensor([[[0.0], [1.0], [2.0]]], device=device)   # attr = vertex index
        o, _ = interpolate(a, r, tri)
        assert abs(o[0, 0, 0, 0].item() - 0.375) < 1e-5, o[0, 0, 0, 0]  # u=v=1/8 -> 0.125*1 + 0.125*2
    return {"covered": cov}


if __name__ == "__main__":
    print(selftest("cuda" if torch.cuda.is_available() else "cpu"))
