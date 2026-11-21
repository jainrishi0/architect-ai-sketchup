"""Photo-match score out of 10, and the owner's gate: target 9.5, minimum 9.

Input JSON (from the measured loop in docs/PHOTO_MATCH.md):
  {"parts": {"bed frame": 0.72, ...},          # silhouette IoU per part at the photo's camera
   "zones": {"bed": -25, "ceiling": -17, ...}} # render minus photo mean lightness (0-255) per zone, optional

Part score: IoU 0.95 -> 10, 0.905 -> 9, 0.50 -> 0 (linear, clamped).
Light score: |dL| 0 -> 10, 5 -> 9, 50 -> 0.
Overall = 0.7 * mean part score + 0.3 * mean light score (geometry only when no zones).
Colour (optional, "colors": {part: dE2000 of mean CIELAB inside the photo mask, render vs photo}):
colour score = clamp(10 - dE/2) (dE 2 -> 9, 20 -> 0). When colours are given:
overall = 0.6 * geometry + 0.2 * light + 0.2 * colour (0.8 / 0.2 when there are no zones).
Texture (optional, "texture": {part: sim 0..1} from tools/photo_match/texture.py: high-pass contrast and fold-direction histogram inside the mask):
texture score = clamp(10 * (sim - 0.5) / 0.4) (sim 0.9 -> 10, 0.86 -> 9, 0.5 -> 0). Weights with texture:
geometry 0.5, light 0.2, colour 0.15, texture 0.15 (0.6 / 0.2 / - / 0.2 without colours).
Without "colors" and "texture" the formulas above are unchanged, so old metrics score the same.
Pass needs overall >= 9 AND no part below 8 AND no colour or texture part below 8 (fix_first lists "colour:<part>", "texture:<part>").

Usage: py tools/photo_match/score.py metrics.json
"""
import json, sys

TARGET, MINIMUM, PART_FLOOR = 9.5, 9.0, 8.0


def part_score(iou):
    return max(0.0, min(10.0, (iou - 0.5) / 0.045))


def light_score(dl):
    return max(0.0, min(10.0, 10.0 - abs(dl) / 5.0))


def colour_score(de):
    return max(0.0, min(10.0, 10.0 - de / 2.0))


def texture_score(sim):
    return max(0.0, min(10.0, 10.0 * (sim - 0.5) / 0.4))


def score(m):
    parts = {k: part_score(v) for k, v in m["parts"].items()}
    geo = sum(parts.values()) / len(parts)
    zones = {k: light_score(v) for k, v in (m.get("zones") or {}).items()}
    light = sum(zones.values()) / len(zones) if zones else None
    cols = {k: colour_score(v) for k, v in (m.get("colors") or {}).items()}
    col = sum(cols.values()) / len(cols) if cols else None
    overall = geo if light is None else 0.7 * geo + 0.3 * light
    if col is not None:
        overall = 0.8 * geo + 0.2 * col if light is None else 0.6 * geo + 0.2 * light + 0.2 * col
    tex = {k: texture_score(v) for k, v in (m.get("texture") or {}).items()}
    tx = sum(tex.values()) / len(tex) if tex else None
    if tx is not None:
        overall = (0.5 * geo + 0.2 * (light or geo) + 0.15 * col + 0.15 * tx) if col is not None else 0.6 * geo + 0.2 * (light or geo) + 0.2 * tx
    weak_tex = sorted((v, k) for k, v in tex.items() if v < PART_FLOOR)
    weak_cols = sorted((v, k) for k, v in cols.items() if v < PART_FLOOR)
    weak = sorted((v, k) for k, v in parts.items() if v < PART_FLOOR)
    weak_zones = sorted((v, k) for k, v in zones.items() if v < MINIMUM)
    ok = overall >= MINIMUM and not weak and not weak_cols and not weak_tex
    return {"overall": round(overall, 2), "geometry": round(geo, 2),
            "light": None if light is None else round(light, 2),
            **({"colour": round(col, 2)} if col is not None else {}), **({"texture": round(tx, 2)} if tx is not None else {}),
            "verdict": "PASS" if ok else "FAIL", "target_met": overall >= TARGET and ok,
            "fix_first": [f"{k} {v:.1f}" for v, k in weak] + [f"light:{k} {v:.1f}" for v, k in weak_zones]
                          + [f"colour:{k} {v:.1f}" for v, k in weak_cols] + [f"texture:{k} {v:.1f}" for v, k in weak_tex]}


if __name__ == "__main__":
    print(json.dumps(score(json.load(open(sys.argv[1], encoding="utf-8"))), indent=1))
