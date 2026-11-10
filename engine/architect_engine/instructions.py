"""Stage 2: plain-language design instructions -> design-specification edits. Rule-based: no AI model, deterministic.

    "make the house japandi"            -> the Japandi concept for the whole house
    "cove ceiling in the bedrooms"      -> room type bedroom: cove ceiling
    "dark parquet floor in G-R2"        -> that room: floor parquet_dark (marked as the user's decision)
    "no skirting in the kitchen; travertine walls in the ground bathroom"

Every clause is either applied (and listed in `applied`) or returned in `not_understood`; nothing is guessed. The
result is validated by design_spec, the same trust boundary as every other design change.
"""

import copy
import re

from . import concepts as C
from . import design_spec as DS
from .furniture.finishes import FINISHES
from .reference import FLOORS, WALLS

DRY = ("living", "dining", "hall", "landing", "study", "bedroom", "room")  # "everywhere" = not wet rooms or the garage
STOP = {"a", "an", "the", "in", "on", "to", "with", "use", "make", "and", "all", "every", "everywhere", "room", "rooms",
        "floor", "floors", "flooring", "wall", "walls", "ceiling", "ceilings", "please", "house", "whole", "for", "of", "it"}
CONCEPT_WORDS = {"japandi": "japandi_calm", "scandinavian": "scandinavian_light", "scandi": "scandinavian_light",
                 "industrial": "industrial_loft", "classic": "classic_elegance", "luxury": "modern_luxury",
                 "indian": "modern_indian", "contemporary": "warm_contemporary"}
WALL_POOL = sorted(set(WALLS) | {f for f, m in FINISHES.items() if m["category"] in ("Paint", "Plaster", "Wallpaper", "Masonry")})
FLOOR_POOL = sorted(set(FLOORS) | {f for f, m in FINISHES.items() if m["category"] in ("Tile", "Concrete")})


def _words(s):
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in re.findall(r"[a-z0-9]+", s.lower())]


def _finish(words, pool, single_ok=True):
    """Best finish in `pool` by shared name words; None unless at least one meaningful word matches (two when not
    `single_ok`: one adjective alone, "warm", "light", is a mood, not a material)."""
    want = set(words) - STOP
    best, score = None, 0
    for f in pool:
        name = set(_words(FINISHES[f]["name"][3:])) | set(_words(f.replace("_", " ")))
        s = len(want & name)
        if s > score:
            best, score = f, s
    return best if score >= (1 if single_ok else 2) else None


def _targets(clause, rooms):
    """('room', id) / ('type', type) pairs named in the clause; [] = whole house."""
    low = " " + " ".join(_words(clause)) + " "
    out = [("room", r["id"]) for r in rooms if r["id"].lower().replace("-", " ") in low.replace("-", " ") or
           " " + " ".join(_words(r.get("name") or "")) + " " in low and r.get("name")]
    if out:
        return out
    return [("type", t) for t in DS.ROOM_TYPES if f" {t} " in low]


def _set(design, target, field, value):
    kind, key = target
    if kind == "room":
        r = design["rooms"].setdefault(key, {})
        r[field] = copy.deepcopy(value)
        r.setdefault("sources", {})[field] = "user"
    else:
        design["room_types"][key][field] = copy.deepcopy(value)


def apply(text, design=None, rooms=(), ai=False):
    """Returns {design, applied, not_understood}. `rooms`: the build report's rooms ({id, name, type}). With `ai`, the
    clauses fixed phrasing cannot read go to the local model (llm.interpret, AI4); its edits pass the same validation."""
    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        raise ValueError("instruction: 1 to 2000 characters of text")
    d = DS.complete(design)
    applied, unknown = [], []
    for clause in [c.strip() for c in re.split(r"[.;\n]|,| then | also ", text) if c.strip()]:
        words = _words(clause)
        targets = _targets(clause, rooms)
        everywhere = [("type", t) for t in DRY]
        did = []
        concept = next((CONCEPT_WORDS[w] for w in words if w in CONCEPT_WORDS), None)
        if concept and not targets:
            d = DS.complete(C.apply(concept, d))
            did.append(f"whole house: {C.CONCEPTS[concept]['name']} concept")
        elif concept:
            for t in targets:
                kind = t[1] if t[0] == "type" else next((r["type"] for r in rooms if r["id"] == t[1]), "room")
                src = C.CONCEPTS[concept]["room_types"].get(kind, C.CONCEPTS[concept]["room_types"]["room"])
                for f in ("walls", "floor", "ceiling", "skirting"):
                    _set(d, t, f, src[f])
                did.append(f"{t[1]}: {C.CONCEPTS[concept]['name']} finishes")
        if not concept:
            ceiling = ({"type": "cove", "width_mm": 420, "drop_mm": 220} if "cove" in words else
                       {"type": "false", "drop_mm": 120} if "false" in words or "recessed" in words else
                       {"type": "flat"} if ("flat" in words or "plain" in words) and "ceiling" in words else None)
            if ceiling:
                for t in targets or everywhere:
                    _set(d, t, "ceiling", ceiling)
                did.append(f"{', '.join(t[1] for t in targets) or 'dry rooms'}: {ceiling['type']} ceiling")
            if "skirting" in words:
                on = not ({"no", "without", "remove"} & set(words))
                for t in targets or everywhere:
                    _set(d, t, "skirting", on)
                did.append(f"{', '.join(t[1] for t in targets) or 'dry rooms'}: skirting {'on' if on else 'off'}")
            floorish = {"floor", "flooring"} & set(_words(clause.replace("floors", "floor")))
            wallish = {"wall", "paint", "wallpaper"} & set(words)
            for field, pool, hint in (("floor", FLOOR_POOL, floorish), ("walls", WALL_POOL, wallish)):
                f = _finish(words, pool, single_ok=bool(hint))
                other = _finish(words, WALL_POOL if field == "floor" else FLOOR_POOL)
                if f and (hint or (not floorish and not wallish and not other)):
                    for t in targets or everywhere:
                        _set(d, t, field, f)
                    did.append(f"{', '.join(t[1] for t in targets) or 'dry rooms'}: {field} {FINISHES[f]['name'][3:]}")
        (applied.extend(did) if did else unknown.append(clause))
    DS.validate({k: v for k, v in d.items() if k != "concept"} | ({"concept": d["concept"]} if d.get("concept") else {}))
    out = {"design": d, "applied": applied, "not_understood": unknown}
    if ai and unknown:
        from . import llm
        r = llm.interpret(unknown, d, rooms)
        out.update(design=r["design"], applied=applied + r["applied"], ai={"model": r["model"], "rejected": r["rejected"]},
                   not_understood=[c for c in unknown if not any(c[:80] in a for a in r["applied"])])
    return out
