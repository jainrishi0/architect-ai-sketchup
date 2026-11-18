"""Mesh clean-up with Open3D (MIT): quadric decimation to N faces, floater removal, smoothing, uniform re-clustering. usage:
  mesh_tools.py IN.npz OUT.npz [--faces N] [--floaters FRAC] [--smooth ITERS] [--cluster VOXEL]     (npz: verts (n,3), faces (m,3))
  mesh_tools.py --selftest
As a library: `process(v, f, faces=, floaters=, smooth=, cluster=)` -> (v, f). Open3D lives in the photo_match venv on A:; callers that
run in another Python get it through a child process (`process_in_venv`, same arguments). Order: floaters, cluster, decimate, smooth.
Open3D has no isotropic remesher: `cluster` (vertex clustering) evens the triangle size on a voxel grid, which is the nearest it offers."""
import argparse, json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import _photomatch as PM


def _o3d():
    import open3d as o3d
    return o3d


def _to_o3d(v, f):
    o3d = _o3d()
    m = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(np.asarray(v, np.float64)), o3d.utility.Vector3iVector(np.asarray(f, np.int32)))
    return m


def _from_o3d(m):
    return np.asarray(m.vertices, np.float32), np.asarray(m.triangles, np.int32)


def remove_floaters(m, frac=0.02):
    """Drop connected pieces with fewer than `frac` of the largest piece's triangles (frac 0.02: crumbs and floating blobs)."""
    cl, n, _ = m.cluster_connected_triangles()
    cl, n = np.asarray(cl), np.asarray(n)
    if len(n) > 1:
        m.remove_triangles_by_mask(n[cl] < frac * n.max())
        m.remove_unreferenced_vertices()
    return m


def process(v, f, faces=None, floaters=0.02, smooth=0, cluster=None):
    """Clean a triangle mesh. faces: target triangle count (quadric decimation, only when the mesh has more); floaters: piece threshold
    (None/0 off); smooth: Taubin iterations (shape-keeping); cluster: voxel size in mesh units for a uniform re-cluster. Returns (verts, faces)."""
    m = _to_o3d(v, f)
    m.remove_degenerate_triangles()
    m.remove_duplicated_vertices()
    m.remove_duplicated_triangles()
    m.remove_unreferenced_vertices()
    if floaters:
        remove_floaters(m, floaters)
    if cluster:
        m = m.simplify_vertex_clustering(float(cluster))
    if faces and len(m.triangles) > faces:
        m = m.simplify_quadric_decimation(target_number_of_triangles=int(faces))
        m.remove_degenerate_triangles()
        m.remove_unreferenced_vertices()
    if smooth:
        m = m.filter_smooth_taubin(number_of_iterations=int(smooth))
    return _from_o3d(m)


def process_in_venv(v, f, **kw):
    """`process` through the photo_match venv's Python (where Open3D is installed), for callers without Open3D."""
    if not os.path.exists(PM.VENV_PY):
        raise RuntimeError("photo_match venv missing: " + PM.VENV_PY)
    with tempfile.TemporaryDirectory(dir=os.path.join(PM.ROOT, "tmp") if os.path.isdir(os.path.join(PM.ROOT, "tmp")) else None) as d:
        a, b = os.path.join(d, "in.npz"), os.path.join(d, "out.npz")
        np.savez(a, verts=np.asarray(v, np.float32), faces=np.asarray(f, np.int32))
        args = [PM.VENV_PY, os.path.abspath(__file__), a, b]
        for k, flag in (("faces", "--faces"), ("floaters", "--floaters"), ("smooth", "--smooth"), ("cluster", "--cluster")):
            if kw.get(k):
                args += [flag, str(kw[k])]
        r = subprocess.run(args, capture_output=True, text=True, env=PM.env())
        if r.returncode:
            raise RuntimeError("mesh_tools failed: " + (r.stderr or r.stdout)[-400:])
        with np.load(b) as z:   # (closed before the temp dir goes: Windows cannot delete an open file)
            return z["verts"].copy(), z["faces"].copy()


def available():
    try:
        _o3d()
        return True
    except Exception:
        return False


def selftest():
    if not available():
        PM.reexec_in_venv()   # re-runs this script in the venv and exits; falls through only if already there
        print("mesh_tools selftest SKIPPED: open3d not importable")
        return
    o3d = _o3d()
    s = o3d.geometry.TriangleMesh.create_sphere(radius=1.0, resolution=60)
    v, f = np.asarray(s.vertices), np.asarray(s.triangles)
    rng = np.random.default_rng(1)
    v = v + rng.normal(0, 0.004, v.shape)                                   # noisy skin
    fl = o3d.geometry.TriangleMesh.create_box(0.1, 0.1, 0.1)                  # a floating crumb
    v2 = np.vstack([v, np.asarray(fl.vertices) + [3, 0, 0]])
    f2 = np.vstack([f, np.asarray(fl.triangles) + len(v)])
    ov, of = process(v2, f2, faces=1000, floaters=0.02, smooth=5)
    assert len(of) <= 1000 and len(of) > 800, len(of)
    assert ov[:, 0].max() < 1.2, "floater not removed"                        # the crumb sat at x = 3
    r = np.linalg.norm(ov, axis=1)
    assert abs(r.mean() - 1.0) < 0.02 and r.std() < 0.02, (r.mean(), r.std())  # still a unit sphere
    cv, cf = process(v, f, cluster=0.12, floaters=0)
    assert 0 < len(cf) < len(f)
    pv, pf = process_in_venv(v2, f2, faces=1000, floaters=0.02) if os.path.normcase(sys.executable) != os.path.normcase(PM.VENV_PY) else (ov, of)
    assert len(pf) <= 1000
    print("mesh_tools selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--faces", type=int)
    ap.add_argument("--floaters", type=float, default=0.02)
    ap.add_argument("--smooth", type=int, default=0)
    ap.add_argument("--cluster", type=float)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not (a.inp and a.out):
        ap.error("IN.npz and OUT.npz are required")
    z = np.load(a.inp)
    v, f = process(z["verts"], z["faces"], faces=a.faces, floaters=a.floaters, smooth=a.smooth, cluster=a.cluster)
    np.savez(a.out, verts=v, faces=f)
    sys.stdout.write(json.dumps({"ok": True, "verts": len(v), "faces": len(f)}) + "\n")


if __name__ == "__main__":
    main()
