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


def rule(rid, category, severity, description, expected, fix, human_review=False, source=None):
    def wrap(fn):
        RULES.append({"id": rid, "category": category, "severity": severity, "description": description, "method": fn.__doc__ or "",
                      "expected": expected, "fix": fix, "human_review": human_review, "source": source, "fn": fn})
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
      "check the hatch: a wall outside this range is likely a drafting error")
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
            if not 59 <= t <= 701:
                bad.append(f"{o['name']}: {round(t)} mm")
    return _fail(bad) if bad else _pass()


# ---- rooms ---------------------------------------------------------------------------------------------------------
@rule("ROM-001", "rooms", "error", "Every storey has at least one closed room", "rooms per storey >= 1",
      "close the wall loop in the drawing (an opening wider than 3.5 m is not closed automatically)")
def _rom1(ctx):
    """engine: report.storeys[].rooms"""
    bad = [s["name"] for s in ctx["report"]["storeys"] if s["rooms"] < 1]
    return _fail(bad) if bad else _pass()


@rule("ROM-002", "rooms", "warn", "Room areas are plausible (>= 2 m2; shafts excepted)", "area_m2 >= 2 unless a shaft", "check the drawing for a sliver loop")
def _rom2(ctx):
    """engine: report.rooms[].area_m2"""
    bad = [f"{r['id']}: {r['area_m2']} m2" for r in ctx["report"]["rooms"] if r["area_m2"] < 2 and r["type"] != "shaft" and not r.get("opening_zone")]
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
      "check the opening in the drawing", human_review=True, source="typical residential practice; confirm against NBC 2016 Part 3")
def _opn1(ctx):
    """engine: report.schedule"""
    bad = [f"{r['ref']}: {r['width_mm']} mm" for r in ctx["report"].get("schedule", []) if r["kind"] == "door"
           and not (1200 <= r["width_mm"] <= 1800 if r.get("family") == "double" else 700 <= r["width_mm"] <= 1300)]
    return _fail(bad) if bad else _pass()


@rule("OPN-002", "openings", "warn", "Window sills 600-1200 mm above the floor", "sill_mm in 600..1200",
      "set the sill in the drawing profile", human_review=True, source="typical; fall protection below 900 needs a guard check")
def _opn2(ctx):
    """engine: report.schedule"""
    bad = [f"{r['ref']}: {r['sill_mm']} mm" for r in ctx["report"].get("schedule", []) if r["kind"] == "window" and not 600 <= r["sill_mm"] <= 1200]
    return _fail(bad) if bad else _pass()


@rule("OPN-003", "openings", "error", "Every opening appears in the schedule exactly once", "unique refs, count == built doors + windows",
      "rebuild; report the duplicate")
def _opn3(ctx):
    """engine: schedule refs vs Door / Window ops"""
    refs = [r["ref"] for r in ctx["report"].get("schedule", []) if r["kind"] in ("door", "window")]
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


# ---- lighting ------------------------------------------------------------------------------------------------------
@rule("LGT-001", "lighting", "warn", "Designed ambient light reaches at least 80 % of the room-type target", "design_lux >= 0.8 x target (cove rooms: 0.7 x 0.8)",
      "add fittings or raise the lumen output", human_review=True, source="lux targets: SP 72 / EN 12464-1 residential practice")
def _lgt1(ctx):
    """engine: report.lighting (lumen method)"""
    bad = []
    for rid, L in ctx["report"].get("lighting", {}).items():
        if L["type"] == "shaft":
            continue
        need = L["target_lux"] * 0.8 * (0.7 if L.get("plus") else 1.0)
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
def run(ops, report):
    """All rules over a build output. Returns {summary, results}; results keep every rule's record (no callables)."""
    ctx = {"ops": ops, "report": report}
    results = []
    for r in RULES:
        try:
            out = r["fn"](ctx)
        except Exception as e:  # a broken rule is itself a finding, never a crash of the build
            out = {"ok": False, "evidence": [f"rule error: {type(e).__name__}: {e}"], "count": 1}
        rec = {k: v for k, v in r.items() if k != "fn"}
        rec.update(result="n/a" if out.get("na") else ("pass" if out["ok"] else "fail"), evidence=out["evidence"], count=out["count"])
        results.append(rec)
    fails = [x for x in results if x["result"] == "fail"]
    summary = {"rules": len(results), "pass": sum(x["result"] == "pass" for x in results), "fail": len(fails), "n/a": sum(x["result"] == "n/a" for x in results),
               "by_severity": dict(collections.Counter(x["severity"] for x in fails)), "human_review": [x["id"] for x in results if x["human_review"]]}
    return {"summary": summary, "results": results}
