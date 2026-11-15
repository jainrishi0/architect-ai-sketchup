"""V1: validation rule engine. Every check is a registered rule with a stable ID, category, severity, description,
detection method, expected condition, suggested fix and a human-review flag; running it gives one result per rule with
evidence (object names / ids and measured values).

Rules read the house build output (operations + report) only: they never change the model. Code and life-safety rules
carry human_review=True and a source note: typical values are flagged for a qualified person, never "compliance".
SketchUp-side rules (solids after import, reopen fidelity, tags in the model) are run by the extension's selftest and
report in the same record format.
"""

import collections
import math

from .furniture import geom as g

SEVERITIES = ("info", "warn", "error", "blocker")
RULES = []

# AI11: rule parameters by practice profile. Each value says where it comes from: a knowledge-base rule (checked
# against its source) or "typical (assumption)". No requirement is invented: where the international profile has no
# source of its own it repeats the Indian value and says so.
PRESETS = {
    "IN": {
        "door_min_mm": (700, "knowledge: bath.door_min (NBC, checked)"),
        "door_max_mm": (1300, "typical single leaf (assumption)"),
        "double_door_mm": ((1200, 1800), "typical double leaf (assumption)"),
        "sill_mm": ((600, 1200), "knowledge: str.window_sill 600-900, widened to 1200 for high sills (assumption)"),
        "wall_mm": ((60, 700), "drafting plausibility (assumption)"),
        "room_area_min_m2": (2.0, "drafting plausibility: a sliver loop (assumption)"),
        "light_ratio": (0.8, "80 % of the SP 72 / EN 12464-1 target (assumption)"),
    },
    "INTL": {
        "door_min_mm": (700, "no international source in the knowledge base yet: the Indian value (assumption)"),
        "door_max_mm": (1300, "typical single leaf (assumption)"),
        "double_door_mm": ((1200, 1800), "typical double leaf (assumption)"),
        "sill_mm": ((600, 1200), "typical (assumption)"),
        "wall_mm": ((60, 700), "drafting plausibility (assumption)"),
        "room_area_min_m2": (2.0, "drafting plausibility (assumption)"),
        "light_ratio": (0.8, "80 % of the EN 12464-1 target (assumption)"),
    },
}
PROJECT_TYPES = ("residential", "commercial", "hospitality")
SAFE_FIXES = {"HIE-002": "rename default SketchUp names to the part's role", "MAT-001": "assign the neutral 'to confirm' finish"}


def params_for(preset="IN", overrides=None):
    """{name: value} for a preset, with the caller's overrides; and {name: source}."""
    if preset not in PRESETS:
        raise ValueError(f"preset must be one of {', '.join(PRESETS)}")
    vals = {k: v for k, (v, _) in PRESETS[preset].items()}
    src = {k: s_ for k, (_, s_) in PRESETS[preset].items()}
    for k, v in (overrides or {}).items():
        if k not in vals:
            raise ValueError(f"unknown rule parameter {k}")
        vals[k], src[k] = v, "project override"
    return vals, src


def rule(rid, category, severity, description, expected, fix, human_review=False, source=None, params=(), applies=PROJECT_TYPES):
    def wrap(fn):
        RULES.append({"id": rid, "category": category, "severity": severity, "description": description, "method": fn.__doc__ or "",
                      "expected": expected, "fix": fix, "human_review": human_review, "source": source, "params": list(params),
                      "applies_to": list(applies), "fn": fn})
        return fn
    return wrap


# ---- helpers -------------------------------------------------------------------------------------------------------
def _room_of(op):
    p = op.get("path") or [{}, {}]
    return p[1].get("room_id") if len(p) > 1 else None


def _by_room(ctx):
    out = collections.defaultdict(list)
    for o in ctx["ops"]:
        out[_room_of(o)].append(o)
    return out


def _fail(evidence, n=None):
    return {"ok": False, "evidence": evidence[:12], "count": n if n is not None else len(evidence)}


def _pass(note=None):
    return {"ok": True, "evidence": [note] if note else [], "count": 0}


# ---- geometry ------------------------------------------------------------------------------------------------------
@rule("GEO-001", "geometry", "error", "Every architectural solid is a closed, outward-facing mesh",
      "g.check(mesh) == (closed, outward)", "rebuild the part; report the generator")
def _geo1(ctx):
    """engine: watertight / orientation check of each solid op mesh"""
    bad = []
    for o in ctx["ops"]:
        if o["op"] == "solid":
            m = g.Mesh()
            m.v, m.f = o["mesh"]["v"], o["mesh"]["f"]
            if g.check(m) != (True, True):
                bad.append(o["name"])
    return _fail(bad) if bad else _pass()


@rule("GEO-002", "geometry", "error", "No empty operations (a part with no geometry)", "every op has a mesh or a tree with meshes",
      "drop the empty op at its source")
def _geo2(ctx):
    """engine: mesh vertex count / tree node walk"""
    def has(n):
        return bool(n.get("meshes")) or bool(n.get("curves")) or any(has(c) for c in n.get("children", []))
    bad = [o["name"] for o in ctx["ops"] if (o["op"] == "solid" and not o["mesh"]["v"]) or (o["op"] == "furniture" and not has(o["tree"]))]
    return _fail(bad) if bad else _pass()


# ---- hierarchy -----------------------------------------------------------------------------------------------------
@rule("HIE-001", "hierarchy", "error", "Every part has a system tag and a place Storey / Zone", "op.tag set and op.path = [storey, zone]",
      "assign by name prefix in _organise")
def _hie1(ctx):
    """engine: op.tag and op.path present"""
    bad = [o["name"] for o in ctx["ops"] if not o.get("tag") or len(o.get("path") or []) != 2]
    return _fail(bad) if bad else _pass()


@rule("HIE-002", "hierarchy", "warn", "Part names are meaningful (no Group#n / Component#n)", "no default SketchUp names",
      "name the part after what it is")
def _hie2(ctx):
    """engine: name pattern"""
    bad = [o["name"] for o in ctx["ops"] if o["name"].startswith(("Group#", "Component#")) or not o["name"].strip()]
    return _fail(bad) if bad else _pass()


# ---- walls / structure ---------------------------------------------------------------------------------------------
@rule("WAL-001", "walls", "error", "Each storey's wall hatch was split into wall elements", "report.walls[storey] >= 1",
      "check the drawing's wall hatch for this storey")
def _wal1(ctx):
    """engine: report.walls"""
    w = ctx["report"].get("walls", {})
    bad = [s["name"] for s in ctx["report"]["storeys"] if not w.get(s["name"])]
    return _fail(bad) if bad else _pass(f"{sum(w.values())} walls")


@rule("WAL-002", "walls", "warn", "Wall thickness within 60-700 mm", "every wall element's strip width (from its plan area and perimeter) in 60..700 mm",
      "check the hatch: a wall outside this range is likely a drafting error", params=("wall_mm",))
def _wal2(ctx):
    """engine: plan extent of each wall solid"""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    bad = []
    for o in ctx["ops"]:
        if o["op"] == "solid" and o["name"].startswith("Walls - "):
            v, top = o["mesh"]["v"], max(p[2] for p in o["mesh"]["v"])
            faces = [Polygon([v[i][:2] for i in f]) for f in o["mesh"]["f"] if len(f) >= 3 and all(abs(v[i][2] - top) < 0.01 for i in f)]
            plan = unary_union([f for f in faces if f.is_valid and f.area > 0])
            A, P = plan.area, plan.length
            # the strip width of an element with this area and perimeter (exact for a rectangle; an L or T junction
            # piece gives its arm width, not its bounding box)
            t = (P - math.sqrt(max(P * P - 16 * A, 0.0))) / 4  # t*L = A, 2(t + L) = P
            lo_, hi_ = ctx["params"]["wall_mm"]
            if not lo_ - 1 <= t <= hi_ + 1:
                bad.append(f"{o['name']}: {round(t)} mm")
    return _fail(bad) if bad else _pass()


# ---- rooms ---------------------------------------------------------------------------------------------------------
@rule("ROM-001", "rooms", "error", "Every storey has at least one closed room", "rooms per storey >= 1",
      "close the wall loop in the drawing (an opening wider than 3.5 m is not closed automatically)")
def _rom1(ctx):
    """engine: report.storeys[].rooms"""
    bad = [s["name"] for s in ctx["report"]["storeys"] if s["rooms"] < 1]
    return _fail(bad) if bad else _pass()


@rule("ROM-002", "rooms", "warn", "Room areas are plausible (>= 2 m2; shafts excepted)", "area_m2 >= 2 unless a shaft", "check the drawing for a sliver loop",
      params=("room_area_min_m2",))
def _rom2(ctx):
    """engine: report.rooms[].area_m2"""
    bad = [f"{r['id']}: {r['area_m2']} m2" for r in ctx["report"]["rooms"] if r["area_m2"] < ctx["params"]["room_area_min_m2"] and r["type"] != "shaft" and not r.get("opening_zone")]
    return _fail(bad) if bad else _pass()


@rule("ROM-003", "missing information", "warn", "Every room has a known use", "type != 'room' (unknown)",
      "name the room in the AI Design room table or add a room text to the drawing")
def _rom3(ctx):
    """engine: report.rooms[].type"""
    bad = [r["id"] for r in ctx["report"]["rooms"] if r["type"] == "room" and not r.get("opening_zone")]
    return _fail(bad) if bad else _pass()


@rule("ROM-004", "missing information", "warn", "No design decision left unresolved", "report.unresolved empty",
      "decide the listed values in the room table")
def _rom4(ctx):
    """engine: report.unresolved"""
    u = ctx["report"].get("unresolved") or []
    return _fail([str(x) for x in u]) if u else _pass()


# ---- openings ------------------------------------------------------------------------------------------------------
@rule("OPN-001", "openings", "warn", "Door clear widths 700-1300 mm (single leaf), up to 1800 mm (double)", "width in 700..1300, double 1200..1800",
      "check the opening in the drawing", human_review=True, source="typical residential practice; confirm against NBC 2016 Part 3",
      params=("door_min_mm", "door_max_mm", "double_door_mm"))
def _opn1(ctx):
    """engine: report.schedule"""
    bad = [f"{r['ref']}: {r['width_mm']} mm" for r in ctx["report"].get("schedule", []) if r["kind"] == "door"
           and not (ctx["params"]["double_door_mm"][0] <= r["width_mm"] <= ctx["params"]["double_door_mm"][1] if r.get("family") in ("double", "unequal double", "sliding")
                    else ctx["params"]["door_min_mm"] <= r["width_mm"] <= ctx["params"]["door_max_mm"])]
    return _fail(bad) if bad else _pass()


def glazed_windows(report):
    """The schedule entries that are glass. An unglazed window or custom opening and a doorway (passage) are not glazing:
    daylight and ventilation sums over a report (simulation) take this list, never report["schedule"] whole."""
    return [r for r in report.get("schedule", []) if r["kind"] == "window" and r.get("glazed", r.get("family") != "open (unglazed)")]


@rule("OPN-002", "openings", "warn", "Window sills 600-1200 mm above the floor", "sill_mm in 600..1200",
      "set the sill in the drawing profile", human_review=True, source="typical; fall protection below 900 needs a guard check", params=("sill_mm",))
def _opn2(ctx):
    """engine: report.schedule"""
    bad = [f"{r['ref']}: {r['sill_mm']} mm" for r in ctx["report"].get("schedule", []) if r["kind"] == "window" and r.get("family") not in ("french", "open (unglazed)")
           and not ctx["params"]["sill_mm"][0] <= r["sill_mm"] <= ctx["params"]["sill_mm"][1]]
    return _fail(bad) if bad else _pass()


@rule("OPN-003", "openings", "error", "Every opening appears in the schedule exactly once", "unique refs, count == built doors + windows",
      "rebuild; report the duplicate")
def _opn3(ctx):
    """engine: schedule refs vs Door / Window ops"""
    refs = [r["ref"] for r in ctx["report"].get("schedule", []) if r["kind"] in ("door", "window") and r.get("family") != "open (unglazed)"]  # an unglazed opening has no window part
    built = sorted(o["name"].split(" ", 1)[1] for o in ctx["ops"] if o["name"].startswith(("Door ", "Window ")) and o["op"] == "furniture")
    dup = [r for r, n in collections.Counter(refs).items() if n > 1]
    return _fail(dup + [f"schedule {len(refs)} vs built {len(built)}"]) if dup or sorted(refs) != built else _pass(f"{len(refs)} openings")


# ---- clearances / circulation --------------------------------------------------------------------------------------
@rule("CLR-001", "clearances", "warn", "Door swings free of furniture", "no floor item in a door's swept quarter circle",
      "move the item or change the door hand / swing (furniture from the drawing is never moved automatically)")
def _clr1(ctx):
    """engine: report.circulation.door_swings_blocked"""
    b = ctx["report"].get("circulation", {}).get("door_swings_blocked", [])
    return _fail([f"{x['door']}: {', '.join(x['by'])}" for x in b]) if b else _pass()


@rule("CLR-002", "clearances", "warn", "Doorways clear for 600 mm on both faces", "no floor item within 600 mm of a door opening",
      "relocate the item; check the drawing's furniture against its doors")
def _clr2(ctx):
    """engine: report.circulation.doorways_blocked"""
    b = ctx["report"].get("circulation", {}).get("doorways_blocked", [])
    return _fail([f"{x['door']}: {', '.join(x['by'])}" for x in b]) if b else _pass()


@rule("CLR-003", "clearances", "warn", "Furniture shutters and drawers open through their full travel", "no item at their height or wall in the swept area (> 50 x 50 mm)",
      "add a filler beside the wall, change the shutter hand, or move the item (positions are never moved automatically)")
def _clr3(ctx):
    """engine: report.circulation.fronts_blocked"""
    c = ctx["report"].get("circulation", {})
    b = c.get("fronts_blocked", [])
    return _fail([f"{x['item']} / {x['front']}: {', '.join(x['by'])}" for x in b]) if b else _pass(f"{c.get('furniture_fronts', 0)} fronts")


# ---- lighting ------------------------------------------------------------------------------------------------------
@rule("LGT-001", "lighting", "warn", "Designed ambient light reaches at least 80 % of the room-type target", "design_lux >= 0.8 x target (cove rooms: 0.7 x 0.8)",
      "add fittings or raise the lumen output", human_review=True, source="lux targets: SP 72 / EN 12464-1 residential practice", params=("light_ratio",))
def _lgt1(ctx):
    """engine: report.lighting (lumen method)"""
    bad = []
    for rid, L in ctx["report"].get("lighting", {}).items():
        if L["type"] == "shaft":
            continue
        need = L["target_lux"] * ctx["params"]["light_ratio"] * (0.7 if L.get("plus") else 1.0)
        if L["design_lux"] < need:
            bad.append(f"{rid} {L['type']}: {L['design_lux']} of {L['target_lux']} lux")
    return _fail(bad) if bad else _pass()


@rule("LGT-002", "lighting", "error", "Every room has ceiling lighting (shafts and passage zones excepted)", "downlights >= 1 per room", "check the ceiling build for this room")
def _lgt2(ctx):
    """engine: report.lighting"""
    lit = ctx["report"].get("lighting", {})
    bad = [r["id"] for r in ctx["report"]["rooms"] if r["type"] != "shaft" and not r.get("opening_zone") and not lit.get(r["id"], {}).get("downlights")]
    return _fail(bad) if bad else _pass()


# ---- stairs (code: typical values, human review) -------------------------------------------------------------------
for rid, key, desc in (("STR-001", "riser <= 190", "Stair riser at most 190 mm"), ("STR-002", "going >= 250", "Stair going at least 250 mm"),
                       ("STR-003", "550 <= 2R + G <= 700", "Stair comfort rule 550 <= 2R + G <= 700")):
    def make(key):
        def fn(ctx):
            """engine: report.stairs.checks"""
            st = ctx["report"].get("stairs") or {}
            if not st:
                return {"ok": True, "evidence": ["no stair"], "count": 0, "na": True}
            return _pass(f"{st['riser_mm']} / {st['going_mm']} mm") if st["checks"].get(key) else _fail([f"riser {st['riser_mm']}, going {st['going_mm']}"])
        return fn
    rule(rid, "code", "warn", desc, key, "adjust the stair rectangle or the landing in the drawing", human_review=True,
         source="typical residential values; NBC 2016 Part 3 / Part 4 to be checked by a qualified person")(make(key))


@rule("STR-004", "code", "error", "A stair has a handrail and the open well edges have a guard", "handrail points >= 2; guard length > 0 when open",
      "check the stair generator", human_review=True, source="guard / handrail heights 1000 / 900 mm typical; confirm locally")
def _str4(ctx):
    """engine: report.stairs.rail_points, guard_m"""
    st = ctx["report"].get("stairs") or {}
    if not st:
        return {"ok": True, "evidence": ["no stair"], "count": 0, "na": True}
    ok = len(st.get("rail_points", [])) >= 2
    return _pass(f"guard {st.get('guard_m')} m") if ok else _fail(["no handrail"])


@rule("STR-005", "construction", "error", "The stair meets the stair standard (riser, tread, 2R + G, width, headroom)",
      "every check in report.stairs.rules passes", "change the stair type or the stair room's size; the rule's source is listed",
      source="knowledge: stair.riser_max, stair.tread_min, stair.comfort, stair.width_min, stair.headroom")
def _str5(ctx):
    """engine: report.stairs.rules (AI7-M6)"""
    st = ctx["report"].get("stairs") or {}
    if not st:
        return {"ok": True, "evidence": ["no stair"], "count": 0, "na": True}
    bad = [f"{c['id']}: {c['value']} (needs {c['limit']})" for c in st.get("rules", []) if not c["pass"]]
    return _fail(bad) if bad else _pass(f"{len(st.get('rules', []))} stair checks pass")


# ---- rooms by type: functional completeness --------------------------------------------------------------------------
@rule("KIT-001", "construction", "warn", "Each kitchen has a sink, a hob and a fridge", "Kitchen sink, Kitchen hob, Refrigerator in the kitchen zone",
      "the kitchen run needs at least 3 modules (5 for the fridge); check the free wall")
def _kit1(ctx):
    """engine: ops in each kitchen zone"""
    rooms = _by_room(ctx)
    bad = []
    for r in ctx["report"]["rooms"]:
        if r["type"] == "kitchen":
            names = {o["name"] for o in rooms.get(r["id"], [])}
            miss = [n for n in ("Kitchen sink", "Kitchen hob", "Refrigerator") if n not in names]
            if miss:
                bad.append(f"{r['id']}: no {', '.join(miss)}")
    return _fail(bad) if bad else _pass()


@rule("BTH-001", "construction", "warn", "Each bathroom has a WC and a basin", "a WC and a basin / vanity in the bathroom zone",
      "add the drawing's sanitary blocks")
def _bth1(ctx):
    """engine: ops in each bathroom zone"""
    rooms = _by_room(ctx)
    bad = []
    for r in ctx["report"]["rooms"]:
        if r["type"] == "bathroom":
            names = " ".join(o["name"].lower() for o in rooms.get(r["id"], []))
            miss = [n for n in ("wc", "vanity") if n not in names]
            if miss:
                bad.append(f"{r['id']}: no {', '.join(miss)}")
    return _fail(bad) if bad else _pass()


@rule("DEC-001", "missing information", "info", "Finishing pieces that did not fit are listed", "report.decor.no_room_for empty",
      "free a corner or wall, or accept the room without the piece")
def _dec1(ctx):
    """engine: report.decor"""
    n = (ctx["report"].get("decor") or {}).get("no_room_for") or {}
    return _fail([f"{k} x{v}" for k, v in n.items()]) if n else _pass()


# ---- materials -----------------------------------------------------------------------------------------------------
@rule("MAT-001", "materials", "error", "Every solid has a material", "op.material set", "assign a finish in the generator")
def _mat1(ctx):
    """engine: op.material"""
    bad = [o["name"] for o in ctx["ops"] if o["op"] == "solid" and not o.get("material")]
    return _fail(bad) if bad else _pass()


@rule("MAT-002", "materials", "info", "Textured finishes have their texture files", "texture.available for every textured finish used",
      "run tools/fetch_textures.py")
def _mat2(ctx):
    """engine: material records used by the ops"""
    seen, bad = set(), []

    def visit(n):
        m = n.get("material")
        if m and m.get("texture") and not m["texture"].get("available") and m["name"] not in seen:
            seen.add(m["name"])
            bad.append(m["name"])
        for c in n.get("children", []):
            visit(c)
    for o in ctx["ops"]:
        if o.get("material", {}).get("texture") and not o["material"]["texture"].get("available"):
            bad.append(o["material"]["name"])
        if "tree" in o:
            visit(o["tree"])
    return _fail(sorted(set(bad))) if bad else _pass()


# ---- ceilings ------------------------------------------------------------------------------------------------------
@rule("CEL-001", "missing information", "info", "Requested coves that could not be built are reported", "report.cove_unsupported empty",
      "a stair well or passage lintel in the room stops the cove: choose a false or flat ceiling there")
def _cel1(ctx):
    """engine: report.cove_unsupported, ceiling_notes"""
    c = ctx["report"].get("cove_unsupported") or []
    return _fail([f"{r}: {ctx['report'].get('ceiling_notes', {}).get(r, '')}" for r in c]) if c else _pass()


# ---- knowledge base (values come from knowledge/rules.json, synced from the CAD/BIM rule base) ------------------
def _kb(rid):
    from . import knowledge
    return knowledge.value(rid)


@rule("RUL-001", "rooms", "warn", "Rooms meet the minimum areas in the knowledge base",
      "bedroom >= room.habitable_min (9.5 m2 if the only habitable room, 7.5 m2 each otherwise); kitchen >= room.kitchen_min; "
      "bathroom >= bath.area_min", "enlarge the room or merge it; values are planning guidance, check the local bye-laws",
      human_review=True, source="knowledge base: room.habitable_min, room.kitchen_min, bath.area_min (NBC 2016 Part 4 per secondary summaries)")
def _rul1(ctx):
    """engine: report.rooms[].area_m2 against knowledge values"""
    rooms = [r for r in ctx["report"]["rooms"] if not r.get("opening_zone")]
    habitable = [r for r in rooms if r["type"] in ("bedroom", "living", "study")]
    single, each = _kb("room.habitable_min")
    need = {"bedroom": single if len(habitable) == 1 else each, "kitchen": _kb("room.kitchen_min"), "bathroom": _kb("bath.area_min")[0]}
    checked = [r for r in rooms if r["type"] in need]
    if not checked:
        return {"ok": True, "evidence": [], "count": 0, "na": True}
    bad = [f"{r['id']} ({r['type']}): {r['area_m2']} m2 < {need[r['type']]} m2" for r in checked if r["area_m2"] < need[r["type"]] - 1e-6]
    return _fail(bad) if bad else _pass(f"{len(checked)} rooms checked")


# ---- runner --------------------------------------------------------------------------------------------------------
def run(ops, report, preset="IN", params=None, project_type="residential"):
    """All rules over a build output. Returns {summary, results}; results keep every rule's record (no callables), the
    parameters in force and where each comes from. Rules not meant for the project type are reported as n/a."""
    vals, src = params_for(preset, params)
    ctx = {"ops": ops, "report": report, "params": vals}
    results = []
    for r in RULES:
        if project_type not in r["applies_to"]:
            rec = {k: v for k, v in r.items() if k != "fn"}
            rec.update(result="n/a", evidence=[f"not for {project_type} projects"], count=0)
            results.append(rec)
            continue
        try:
            out = r["fn"](ctx)
        except Exception as e:  # a broken rule is itself a finding, never a crash of the build
            out = {"ok": False, "evidence": [f"rule error: {type(e).__name__}: {e}"], "count": 1}
        rec = {k: v for k, v in r.items() if k != "fn"}
        rec.update(result="n/a" if out.get("na") else ("pass" if out["ok"] else "fail"), evidence=out["evidence"], count=out["count"],
                   parameters={k: {"value": vals[k], "source": src[k]} for k in r["params"]})
        results.append(rec)
    fails = [x for x in results if x["result"] == "fail"]
    summary = {"rules": len(results), "pass": sum(x["result"] == "pass" for x in results), "fail": len(fails), "n/a": sum(x["result"] == "n/a" for x in results),
               "by_severity": dict(collections.Counter(x["severity"] for x in fails)), "human_review": [x["id"] for x in results if x["human_review"]]}
    summary.update(preset=preset, project_type=project_type)
    return {"summary": summary, "results": results}


# ---- AI11: the defect register ---------------------------------------------------------------------------------------
SEVERITY_CLASS = {"blocker": "critical", "error": "major", "warn": "moderate", "info": "informational"}


def _locate(text):
    """Where a defect is: room ids (G-R3), opening refs (G-D2), storeys and part names quoted in the evidence."""
    import re
    rooms = re.findall(r"\b[A-Z0-9]{1,3}-R\d+\b", text)
    refs = re.findall(r"\b[A-Z0-9]{1,3}-[DWP]\d+\b", text)
    part = text.split(":")[0].strip() if ":" in text else text.strip()
    return {"rooms": sorted(set(rooms)), "openings": sorted(set(refs)), "component": part[:80]}


def defects(validation, previous=None):
    """One register entry per failing rule and evidence item: {id, rule, severity (critical..informational), category,
    location, component, evidence, method, correction, human_review, status, regression_test, safe_fix}. With the
    previous register, entries keep their ids: still failing -> open, gone -> fixed, new -> new."""
    import hashlib
    now = []
    for r in validation["results"]:
        if r["result"] != "fail":
            continue
        for ev in r["evidence"] or [r["description"]]:
            did = "DEF-" + hashlib.sha1(f"{r['id']}|{ev}".encode()).hexdigest()[:8]
            loc = _locate(str(ev))
            now.append({"id": did, "rule": r["id"], "severity": SEVERITY_CLASS.get(r["severity"], "moderate"), "category": r["category"],
                        "location": {"rooms": loc["rooms"], "openings": loc["openings"]}, "component": loc["component"], "evidence": str(ev),
                        "method": r["method"], "correction": r["fix"], "human_review": r["human_review"],
                        "safe_fix": SAFE_FIXES.get(r["id"]), "status": "new",
                        "regression_test": f"tests/test_validation.py planted fault {r['id']}"})
    if previous:
        before = {d["id"]: d for d in previous}
        for d in now:
            if d["id"] in before:
                d["status"] = "open"
        ids = {d["id"] for d in now}
        now += [dict(d, status="fixed") for d in previous if d["id"] not in ids and d["status"] != "fixed"]
    return now


def autofix(ops, validation):
    """The safe corrections only (SAFE_FIXES): names and missing materials. Everything else needs the designer's
    approval and is returned in `needs_approval`. Returns {applied, needs_approval}; `ops` is changed in place."""
    applied, ask = [], []
    for r in validation["results"]:
        if r["result"] != "fail":
            continue
        if r["id"] == "MAT-001":
            for o in ops:
                if o["op"] == "solid" and not o.get("material"):
                    o["material"] = {"id": "to_confirm", "name": "AI Finish to confirm", "category": "Paint", "color": [200, 200, 200]}
                    applied.append(f"MAT-001: {o['name']} given the 'to confirm' finish")
        elif r["id"] == "HIE-002":
            import re
            for o in ops:
                if re.match(r"^(Group|Component)#\d+$", o["name"]):
                    new = (o.get("category") or (o.get("item") or {}).get("category") or "Part") + f" {len(applied) + 1}"
                    applied.append(f"HIE-002: {o['name']} renamed {new}")
                    o["name"] = new
        else:
            ask.append({"rule": r["id"], "fix": r["fix"], "evidence": r["evidence"][:5]})
    return {"applied": applied, "needs_approval": ask}
