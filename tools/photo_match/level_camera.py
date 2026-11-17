"""Camera of an interior photo from the photo itself, for renders shot with a LEVEL camera and a vertical lens shift (verticals parallel).

Why: a monocular model (MoGe-2) assumes the principal point in the middle of the picture and explains a shifted lens as a pitched camera; a hand
fit does worse. The two horizontal vanishing points of the room give the horizon row, the focal length and the yaw directly. Then every length
is ray-cast: floor contacts onto z = 0, wall features onto the wall plane; MoGe's metric depth only sets the scale and says which plane a thing is on.

  level_camera.py photo.png            -> prints {"f", "cx", "horizon", "yaw_deg", "vertical_tilt_deg_per_1000px", "vx", "vy", ...}
  level_camera.py --selftest

Use: cam = LevelCamera(f, cx, horizon, yaw_deg, eye);  cam.on_z(u, v, 0) / cam.on_y(u, v, y_wall) / cam.on_x(u, v, x_wall);  cam.proj(points)
Room frame: the wall the X family runs along is y = const, x to the right when facing it, z up. cam.as_photo_match(w) gives a photo_match.Camera
that renders a picture 2 * horizon rows tall: its top rows are the photo (crop the rest). SketchUp: same eye / target, fov = that vertical
fov, image size (w, 2 * horizon), then crop.
"""
import itertools
import json
import math
import sys

import numpy as np


class LevelCamera:
    def __init__(self, f, cx, horizon, yaw_deg, eye):
        t = math.radians(yaw_deg)  # view axis turned left of the +y wall normal by yaw
        self.f, self.cx, self.cy = float(f), float(cx), float(horizon)
        self.right, self.fwd, self.up = np.array([math.cos(t), math.sin(t), 0.0]), np.array([-math.sin(t), math.cos(t), 0.0]), np.array([0, 0, 1.0])
        self.eye = np.array(eye, float)

    def ray(self, u, v):
        return self.fwd + (u - self.cx) / self.f * self.right - (v - self.cy) / self.f * self.up

    def _hit(self, u, v, axis, value):
        d = self.ray(u, v)
        return self.eye + d * ((value - self.eye[axis]) / d[axis])

    def on_x(self, u, v, x):
        return self._hit(u, v, 0, x)

    def on_y(self, u, v, y):
        return self._hit(u, v, 1, y)

    def on_z(self, u, v, z=0.0):
        return self._hit(u, v, 2, z)

    def proj(self, p):
        p = np.asarray(p, float) - self.eye
        zc = p @ self.fwd
        return np.stack([self.cx + self.f * (p @ self.right) / zc, self.cy - self.f * (p @ self.up) / zc], -1)

    def as_photo_match(self, w):
        from photo_match import Camera
        return Camera(self.eye.tolist(), (self.eye + self.fwd * 1000).tolist(), math.degrees(2 * math.atan(self.cy / self.f)), w, int(round(2 * self.cy)))


def _vp(lines, mid, dirs, ln, idx, tol=0.6):
    """RANSAC vanishing point of the segments idx: best pair intersection by supporting length, then a length-weighted least-squares refit."""
    best = (0.0, None, None)
    for i, j in itertools.combinations(idx, 2):
        p = np.cross(lines[i], lines[j])
        if abs(p[2]) < 1e-9:
            continue
        v = p[:2] / p[2] - mid[idx]
        v /= np.linalg.norm(v, axis=1)[:, None]
        a = np.degrees(np.arcsin(np.clip(np.abs(dirs[idx, 0] * v[:, 1] - dirs[idx, 1] * v[:, 0]), 0, 1)))
        k = a < tol
        if ln[idx][k].sum() > best[0]:
            best = (ln[idx][k].sum(), p[:2] / p[2], idx[k])
    if best[2] is None:
        return None, np.array([], int)
    q = np.linalg.svd(lines[best[2]] * ln[best[2], None])[2][-1]
    return q[:2] / q[2], best[2]


def from_segments(L, w, min_len=60.0):
    """L: Nx4 segments (x0, y0, x1, y1) in photo px. Returns the camera numbers, or raises ValueError when the photo is not a level-camera shot."""
    L = np.asarray(L, float)
    ln = np.hypot(L[:, 2] - L[:, 0], L[:, 3] - L[:, 1])
    L, ln = L[ln > min_len], ln[ln > min_len]
    mid, dirs = (L[:, :2] + L[:, 2:]) / 2, (L[:, 2:] - L[:, :2]) / ln[:, None]
    lines = np.cross(np.c_[L[:, :2], np.ones(len(L))], np.c_[L[:, 2:], np.ones(len(L))])
    lines /= np.linalg.norm(lines[:, :2], axis=1)[:, None]
    off = np.degrees(np.arctan2(np.abs(dirs[:, 0]), np.abs(dirs[:, 1])))  # angle from the vertical
    vert = off < 3
    if vert.sum() < 8:
        raise ValueError("too few vertical edges")
    tilt = np.degrees(np.arctan(dirs[vert][:, 0] / dirs[vert][:, 1]))
    slope = float(np.polyfit(mid[vert][:, 0], tilt, 1, w=ln[vert])[0] * 1000)  # a pitched camera makes the verticals fan out across the picture
    if abs(slope) > 1.0:
        raise ValueError(f"verticals converge ({slope:.2f} deg per 1000 px): pitched camera, not a shifted lens")
    idx = np.flatnonzero(off > 30)
    v1, in1 = _vp(lines, mid, dirs, ln, idx)
    v2, in2 = _vp(lines, mid, dirs, ln, np.setdiff1d(idx, in1))
    if v1 is None or v2 is None or len(in2) < 5:
        raise ValueError("two horizontal vanishing points were not found")
    vx, vy = (v1, v2) if v1[0] < v2[0] else (v2, v1)
    cx = w / 2.0
    f2 = -(vx[0] - cx) * (vy[0] - cx)
    if f2 <= 0:
        raise ValueError("both vanishing points on one side of the picture")
    f = math.sqrt(f2)
    return {"f": round(f, 1), "cx": cx, "horizon": round(float((vx[1] + vy[1]) / 2), 1), "yaw_deg": round(math.degrees(math.atan((vy[0] - cx) / f)), 2),
            "vx": [round(float(c), 1) for c in vx], "vy": [round(float(c), 1) for c in vy], "segments": [int(len(in1)), int(len(in2))],
            "horizon_disagreement_px": round(float(abs(vx[1] - vy[1])), 1), "vertical_tilt_deg_per_1000px": round(slope, 3)}


def estimate(photo_path):
    import cv2
    img = cv2.imread(photo_path, 0)
    return from_segments(cv2.createLineSegmentDetector(0).detect(img)[0].reshape(-1, 4), img.shape[1])


def selftest():
    cam = LevelCamera(900.0, 540.0, 800.0, 40.0, (3000.0, 0.0, 1100.0))  # a box room: wall at y = 4000, side wall at x = 0, ceiling 3000
    segs = []
    for z in (0, 600, 1200, 2000, 2600, 3000):
        segs.append((*cam.proj((600, 4000, z)), *cam.proj((3200, 4000, z))))  # along the wall
        segs.append((*cam.proj((0, 1500, z)), *cam.proj((0, 3900, z))))  # into the wall
    for x in range(400, 3300, 300):
        segs.append((*cam.proj((x, 4000, 0)), *cam.proj((x, 4000, 3000))))  # verticals
    r = from_segments(segs, 1080)
    assert abs(r["f"] - 900) < 2 and abs(r["horizon"] - 800) < 1 and abs(r["yaw_deg"] - 40) < 0.2, r
    p = cam.on_z(*cam.proj((1234.0, 2345.0, 0.0)), 0.0)
    assert abs(p[0] - 1234) < 1e-6 and abs(p[1] - 2345) < 1e-6
    print("level_camera selftest ok", r["f"], r["horizon"], r["yaw_deg"])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        selftest()
    else:
        print(json.dumps(estimate(sys.argv[1])))
