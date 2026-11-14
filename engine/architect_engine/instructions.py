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
                 "indian": "modern_indian", "contemporary": "warm_contemporary", "minimalist": "minimalist_calm", "minimal": "minimalist_calm",
                 "traditional": "traditional_indian", "biophilic": "biophilic_green", "mediterranean": "mediterranean_sun",
                 "transitional": "transitional_classic", "deco": "art_deco_neoclassical", "neoclassical": "classic_elegance"}
WALL_POOL = sorted(set(WALLS) | {f for f, m in FINISHES.items() if m["category"] in ("Paint", "Plaster", "Wallpaper", "Masonry")})
FEATURE_POOL = sorted(set(WALL_POOL) | {f for f, m in FINISHES.items() if m["category"] in ("Wood", "Stone", "Tile")})  # AI7-M5: one wall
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


FOLLOW = {"it", "there", "them", "those", "these", "that", "same", "too", "again"}  # AI4b: "make it darker", "same in the bedrooms"
EDIT_FIELDS = ("floor", "walls", "ceiling", "skirting", "style", "panels")
HISTORY_MAX = 8


def _targets(clause, rooms, previous=()):
    """('room', id) / ('type', type) pairs named in the clause; [] = whole house. A clause naming no room but pointing
    back ("it", "there", "that room") means the previous turn's rooms."""
    low = " " + " ".join(_words(clause)) + " "
    out = [("room", r["id"]) for r in rooms if r["id"].lower().replace("-", " ") in low.replace("-", " ") or
           " " + " ".join(_words(r.get("name") or "")) + " " in low and r.get("name")]
    if out:
        return out
    out = [("type", t) for t in DS.ROOM_TYPES if f" {t} " in low]
    return out or (list(previous) if FOLLOW & set(low.split()) else [])


def _history(history, rooms):
    """The conversation so far (oldest first, as `turn` returned it), cleaned: it comes back from the SketchUp model,
    so only known targets and fields survive."""
    ids = {r["id"] for r in rooms}
    out = []
    for h in (history if isinstance(history, list) else [])[-HISTORY_MAX:]:
        if not isinstance(h, dict):
            continue
        tg = [(k, v) for k, v in (tuple(t) for t in h.get("targets") or [] if isinstance(t, (list, tuple)) and len(t) == 2)
              if (k == "type" and v in DS.ROOM_TYPES) or (k == "room" and v in ids)]
        ed = [{"field": e["field"], "value": e.get("value")} for e in h.get("edits") or []
              if isinstance(e, dict) and e.get("field") in EDIT_FIELDS]
        out.append({"said": str(h.get("said", ""))[:300], "targets": tg, "edits": ed,
                    "applied": [str(a)[:160] for a in h.get("applied") or []][:10]})
    return out


def _entry(d, t):
    return copy.deepcopy(d["rooms"].get(t[1], {}) if t[0] == "room" else d["room_types"].get(t[1], {}))


def _set(design, target, field, value):
    kind, key = target
    if kind == "room":
        r = design["rooms"].setdefault(key, {})
        r[field] = copy.deepcopy(value)
        r.setdefault("sources", {})[field] = "user"
    else:
        design["room_types"][key][field] = copy.deepcopy(value)


def apply(text, design=None, rooms=(), ai=False, history=None):
    """Returns {design, applied, not_understood, turn}. `rooms`: the build report's rooms ({id, name, type}). With `ai`,
    the clauses fixed phrasing cannot read go to the local model (llm.interpret, AI4); its edits pass the same
    validation. `history`: earlier `turn`s of this conversation (AI4b), so "make it darker" or "the same in the
    bedrooms" refer back; the caller keeps the turns and sends them again."""
    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        raise ValueError("instruction: 1 to 2000 characters of text")
    d = DS.complete(design)
    hist = _history(history, rooms)
    last = hist[-1] if hist else {"targets": [], "edits": []}
    applied, unknown, used, edits = [], [], [], []
    for clause in [c.strip() for c in re.split(r"[.;\n]|,| then | also ", text) if c.strip()]:
        words = _words(clause)
        targets = _targets(clause, rooms, last["targets"])
        everywhere = [("type", t) for t in DRY]
        did = []
        if "same" in words and last["edits"] and targets and not set(targets) <= set(last["targets"]):
            for e in last["edits"]:  # "the same in the bedrooms": the last turn's edits on these rooms
                trial = copy.deepcopy(d)
                for t in targets:
                    _set(trial, t, e["field"], e["value"])
                try:
                    DS.validate({k: v for k, v in trial.items() if k != "concept"})
                except ValueError:
                    continue
                d = trial
                edits.append(e)
                did.append(f"{', '.join(t[1] for t in targets)}: {e['field']} as before")
            if did:
                used += [t for t in targets if t not in used]
                applied.extend(did)
                continue
        t0 = (targets or everywhere)[0]
        before = _entry(d, t0)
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
            # AI7-M1: a feature over the ceiling ("slatted ceiling", "exposed beams", "layered ceiling", "baffle ceiling")
            feat = ("slats" if {"slat", "slatted", "batten"} & set(words) else "beams" if {"beam", "beamed"} & set(words) else
                    "baffles" if "baffle" in words else "layered" if {"layered", "stepped", "tray"} & set(words) else
                    "grid" if {"grid", "tiled", "armstrong"} & set(words) else
                    "metal" if {"metal", "aluminium", "aluminum"} & set(words) else
                    "vault" if {"vault", "vaulted", "barrel", "curved"} & set(words) else None)
            if feat and ("ceiling" in words or feat == "beams"):
                ceiling = dict(ceiling or ({"type": "false", "drop_mm": 120} if feat in ("slats", "layered") else {"type": "flat"}), feature=feat)
                wood = next((f for f in ("walnut", "teak", "oak", "rosewood") if f in words), None)
                if wood and feat != "layered":
                    ceiling["feature_finish"] = wood
            if ceiling:
                for t in targets or everywhere:
                    _set(d, t, "ceiling", ceiling)
                did.append(f"{', '.join(t[1] for t in targets) or 'dry rooms'}: {ceiling['type']} ceiling" + (f" with {ceiling['feature']}" if ceiling.get('feature') else ""))
            pat = "chevron" if "chevron" in words else "herringbone" if "herringbone" in words else None  # AI7-M2 / M4
            if pat:
                for t in targets or everywhere:
                    _set(d, t, "floor_pattern", pat)
                did.append(f"{', '.join(t[1] for t in targets) or 'dry rooms'}: {pat} floor")
            if "border" in words and ({"floor", "flooring", "parquet", "band", "inlay"} & set(words) or pat):  # AI7-M4
                bw = next((int(x) for x in words if x.isdigit() and 100 <= int(x) <= 600), 200)
                bfin = next((f for f in ("walnut", "oak", "teak") if f in words), None)
                for t in targets or everywhere:
                    _set(d, t, "floor_border", {"width_mm": bw, "finish": bfin})
                did.append(f"{', '.join(t[1] for t in targets) or 'dry rooms'}: {bw} mm floor border" + (f" in {bfin}" if bfin else ""))
            if "skirting" in words:
                on = not ({"no", "without", "remove"} & set(words))
                for t in targets or everywhere:
                    _set(d, t, "skirting", on)
                did.append(f"{', '.join(t[1] for t in targets) or 'dry rooms'}: skirting {'on' if on else 'off'}")
            if {"dado", "picture"} & set(words) and "rail" in clause.lower():  # AI7-M5
                rv = {k: not ({"no", "without", "remove"} & set(words)) for k in ("dado", "picture") if k in words}
                for t in targets or everywhere:
                    _set(d, t, "rails", {**(_entry(d, t).get("rails") or {}), **rv})
                did.append(f"{', '.join(t[1] for t in targets) or 'dry rooms'}: " + ", ".join(f"{k} rail {'on' if v else 'off'}" for k, v in rv.items()))
            side = next((s_[0].upper() for s_ in ("north", "south", "east", "west") if s_ in words), None)
            accent = {"accent", "feature"} & set(words) or (side and "wall" in words)
            feat_f = _finish(words, FEATURE_POOL, single_ok=True) if accent else None
            if feat_f:  # AI7-M5 (CI-010): "a walnut feature wall", "paint the north wall sage": one wall, not the room
                for t in targets or everywhere:
                    _set(d, t, "wall_feature", {"side": side or "longest", "finish": feat_f})
                did.append(f"{', '.join(t[1] for t in targets) or 'dry rooms'}: {(side + ' wall') if side else 'feature wall'} {FINISHES[feat_f]['name'][3:]}")
            floorish = {"floor", "flooring"} & set(_words(clause.replace("floors", "floor")))
            wallish = ({"wall", "paint", "wallpaper"} & set(words)) and not feat_f
            for field, pool, hint in (("floor", FLOOR_POOL, floorish), ("walls", WALL_POOL, wallish)):
                if field == "walls" and feat_f:
                    continue
                f = _finish(words, pool, single_ok=bool(hint))
                other = _finish(words, WALL_POOL if field == "floor" else FLOOR_POOL)
                if f and (hint or (not floorish and not wallish and not other)):
                    for t in targets or everywhere:
                        _set(d, t, field, f)
                    did.append(f"{', '.join(t[1] for t in targets) or 'dry rooms'}: {field} {FINISHES[f]['name'][3:]}")
        if did:
            used += [t for t in (targets or everywhere) if t not in used]
            after = _entry(d, t0)  # what this clause set, for a later "the same in ..."
            edits += [{"field": f, "value": after[f]} for f in EDIT_FIELDS if f in after and after[f] != before.get(f)]
        (applied.extend(did) if did else unknown.append(clause))
    DS.validate({k: v for k, v in d.items() if k != "concept"} | ({"concept": d["concept"]} if d.get("concept") else {}))
    out = {"design": d, "applied": applied, "not_understood": unknown}
    if ai and unknown:
        from . import llm
        r = llm.interpret(unknown, d, rooms, history=hist, previous=last["targets"])
        out.update(design=r["design"], applied=applied + r["applied"], ai={"model": r["model"], "rejected": r["rejected"]},
                   not_understood=[c for c in unknown if not any(c[:80] in a for a in r["applied"])])
        for e in r.get("edits", []):
            kind, _, key = e["target"].partition(":")
            if kind in ("room", "type") and (kind, key) not in used:
                used.append((kind, key))
            if e["field"] in EDIT_FIELDS:
                edits.append({"field": e["field"], "value": e["value"]})
    out["turn"] = {"said": text[:300], "targets": [list(t) for t in used], "edits": edits[:12], "applied": out["applied"][:10]}
    return out
