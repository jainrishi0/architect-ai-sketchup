"""Photo-match score out of 10, and the owner's gate: target 9.5, minimum 9.

Input JSON (from the measured loop in docs/PHOTO_MATCH.md):
  {"parts": {"bed frame": 0.72, ...},          # silhouette IoU per part at the photo's camera
   "zones": {"bed": -25, "ceiling": -17, ...}} # render minus photo mean lightness (0-255) per zone, optional

Part score: IoU 0.95 -> 10, 0.905 -> 9, 0.50 -> 0 (linear, clamped).
Light score: |dL| 0 -> 10, 5 -> 9, 50 -> 0.
Overall = 0.7 * mean part score + 0.3 * mean light score (geometry only when no zones).
Pass needs overall >= 9 AND no part below 8 (one bad piece fails the room).

Usage: py tools/photo_match/score.py metrics.json
"""
import json, sys

TARGET, MINIMUM, PART_FLOOR = 9.5, 9.0, 8.0


def part_score(iou):
    return max(0.0, min(10.0, (iou - 0.5) / 0.045))


def light_score(dl):
    return max(0.0, min(10.0, 10.0 - abs(dl) / 5.0))


def score(m):
    parts = {k: part_score(v) for k, v in m["parts"].items()}
    geo = sum(parts.values()) / len(parts)
    zones = {k: light_score(v) for k, v in (m.get("zones") or {}).items()}
    light = sum(zones.values()) / len(zones) if zones else None
    overall = geo if light is None else 0.7 * geo + 0.3 * light
    weak = sorted((v, k) for k, v in parts.items() if v < PART_FLOOR)
    weak_zones = sorted((v, k) for k, v in zones.items() if v < MINIMUM)
    ok = overall >= MINIMUM and not weak
    return {"overall": round(overall, 2), "geometry": round(geo, 2),
            "light": None if light is None else round(light, 2),
            "verdict": "PASS" if ok else "FAIL", "target_met": overall >= TARGET and ok,
            "fix_first": [f"{k} {v:.1f}" for v, k in weak] + [f"light:{k} {v:.1f}" for v, k in weak_zones]}


if __name__ == "__main__":
    print(json.dumps(score(json.load(open(sys.argv[1], encoding="utf-8"))), indent=1))
