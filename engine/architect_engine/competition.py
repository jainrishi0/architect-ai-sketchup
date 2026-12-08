"""Directive v2, Parts 9-12: a design competition over one room programme, run end to end on real plans.

    run(prog, rounds=2, weights=None) -> {"studios", "rounds", "jury", "synthesis", "final", "not_scored"}
    report_md(result) -> the same as a readable record (every score with its reasoning)

What each stage is, and what it is not (nothing here is claimed beyond what it measures):

1. **Proposals (Part 9).** A studio is one genuinely different plan (planner._differs) from planner.alternatives: an
   arrangement's best or one of its runners-up. Each is drawn in full (rooms, doors, windows, furniture, grid) by
   planner.draw and measured by planner._measure, so a proposal is a real Plan, not text. The plans all come from one planner search (one
   arrangement each, or a runner-up of one), so "studios" are proposals, not separate agents; no proposal is made from
   another's. Each keeps its own versions (`versions`), never overwritten by another studio.
2. **Critique (Part 10).** Each studio reviews two others when there are three or more; with two, each reviews the
   only other one and the result says so (below the directive's two). A criticism comes from measurement only: the
   target's failed code checks (plan_review.review_option), its unexplained advisory misses, its room-size findings
   (plan_quality), and comparisons where the target is measurably worse than the reviewer's own plan. Each states
   issue, affects, reason, severity, constraint, improvement and how to verify it.
3. **Rebuttal.** A fixed rule, not a debate: a rule miss is measured, so it is accepted; a comparison is defended
   when the author's value is still inside its gate (named), accepted otherwise.
4. **Revision.** The author may swap in one of its own runner-up variants (same arrangement, its own branch) when the
   same reviewers would raise fewer accepted points against it (weighted high 3, medium 2, low 1), it passes the
   jury gates whenever the current plan does, and it still differs from every other studio. Otherwise the reason is
   recorded. Up to `rounds` rounds; it stops early when no studio revises.
5. **Jury (Part 11).** Fifteen named critics. A critic scores only what the plan lets it measure; the rest say
   "not scored" with the reason (aesthetics, originality, materials and the visual juror need renders and a material
   specification, which a plan proposal does not carry). The weights of unscored categories are not given to the
   others silently: the used weights are reported. Mandatory gates (code compliance, dimensional consistency,
   structural span, the planner's own gates) reject a proposal whatever its score; the jury may reject every one.
6. **Synthesis (Part 12).** One compatible combination is tried: the winner's room tree (its zoning) drawn at the
   runner-up's footprint proportion (when the two differ). It is drawn, measured and judged by the same jury.
   Part 12's other compatibility checks (services, structure past the span gate, materials, lighting, budget, design
   language) are not made: the result lists them under `not_checked`. It is adopted only if it passes every gate and scores higher than the
   winner; otherwise the winner stands and the reason is recorded.
"""

import math

from . import material_spec as MS
from . import plan_review as R
from . import planner as N

DEFAULT_WEIGHTS = {"aesthetics": 20, "space planning": 20, "circulation / ergonomics": 15, "feasibility": 15,
                   "materials / lighting": 10, "originality": 10, "brief": 10}
MAX_STUDIOS = 5
SEVERITY = {"high": 3, "medium": 2, "low": 1}  # weight of an accepted point in a revision
SYNTH_NOT_CHECKED = ("services routing and shafts beyond the plan checks", "structure beyond the span gate", "materials",
                     "lighting design", "budget", "design language")  # Part 12 compatibility checks a plan cannot carry yet
CIRC_GATE = 15.0  # % of carpet (plan_review.CIRC_GOOD)
SPAN_GOOD, SPAN_MAX = 5000, 6500  # mm: a span over 6.5 m is a planner gate failure
CARPET_TOL = 0.10


# ---- measurement -----------------------------------------------------------------------------------------------------------

def _evaluate(prog, rep, plan):
    option = {"plan": plan, "entry": "FOY", "floors": [{"name": "Apartment", "entry": "FOY", "plan": plan}]}
    if rep.get("upper") is not None:
        option["floors"].append({"name": "First", "entry": "STR", "plan": rep["upper"]})
    return {"rep": rep, "plan": plan, "review": R.review_option(option, prog), "checks": plan.checks("FOY")}


def _ratio(ev, *words):
    """Share of the plan's checks whose name holds any of `words` that pass, and the names that fail."""
    sel = [(n, ok) for n, ok, _ in ev["checks"] if any(w in n for w in words)]
    if not sel:
        return None, []
    return sum(ok for _, ok in sel) / len(sel), [n for n, ok in sel if not ok]


def _from_ratio(ev, words, what):
    r, bad = _ratio(ev, *words)
    if r is None:
        return None, f"no {what} check applies to this plan"
    return round(10 * r, 1), (f"all {what} checks pass" if not bad else f"fails: {'; '.join(bad)}")


def _compactness(plan):
    area = plan.W * plan.D
    return (2 * (plan.W + plan.D)) ** 2 / (16 * area) if area else None  # 1.0 = square: least wall per m2 of floor


def _in_range(rep):
    a, b = (int(x) for x in rep["quality"]["rooms_in_range"].split("/"))
    return a, b


PALETTE_NAMES = list(MS.PALETTES)  # studio i proposes palette i: the proposals differ in material too

# ---- the jury: 15 critics (Part 11) ----------------------------------------------------------------------------------------

def _c_interior(ev):  # the furnishing the planner could not fit; the furniture checks themselves are the joinery critic's
    notes = ev["rep"].get("notes") or []
    return max(0.0, 10.0 - 2 * len(notes)), ("every room furnished clear of its openings" if not notes else "; ".join(notes))


def _c_architecture(ev):
    m = ev["rep"]["spans"]["max_mm"]
    s = 10 if m <= SPAN_GOOD else max(0.0, 10 - 10 * (m - SPAN_GOOD) / (8000 - SPAN_GOOD))
    return round(s, 1), f"largest structural span {m} mm on {ev['rep']['spans']['columns']} columns (good to {SPAN_GOOD}, gate {SPAN_MAX})"


def _c_space(ev):
    a, b = _in_range(ev["rep"])
    return round(10 * a / b, 1) if b else None, f"{a}/{b} rooms inside the market size and proportion range (plan_quality)"


def _c_circulation(ev):
    c = ev["rep"]["circulation_pct"]
    s = 10 if c <= CIRC_GATE else max(0.0, 10 - (c - CIRC_GATE))
    return round(s, 1), f"circulation {c} % of carpet (good to {CIRC_GATE} %)"


def _c_construction(ev):
    rv = ev["review"]
    if not rv["code_total"]:
        return None, "no code check applies"
    return round(10 * rv["code_passed"] / rv["code_total"], 1), f"{rv['code_passed']}/{rv['code_total']} code checks pass"


def _c_sustainability(ev):
    k = _compactness(ev["plan"])
    if k is None:
        return None, "the footprint has no area"
    return round(max(0.0, 10 - 10 * (k - 1)), 1), f"footprint compactness {k:.2f} (1.00 = square, least outer wall per m2)"


def _c_brief(ev):
    r = ev["rep"]["quality"]["carpet_ratio"]
    if r is None:
        return None, "the brief gives no carpet area"
    d = abs(r - 1)
    s = 10 if d <= CARPET_TOL else max(0.0, 10 - 10 * (d - CARPET_TOL) / 0.3)
    return round(s, 1), f"carpet {ev['rep']['carpet_m2']} m2 is {r:.2f} x the brief (good within {CARPET_TOL:.0%})"


def _unscored(why):
    return lambda ev: (None, why)


VISUAL = "needs renders and elevations: a plan proposal carries none yet"
CRITICS = [  # (critic, category, scorer)
    ("chief design critic", "aesthetics", _unscored(VISUAL)),
    ("visual quality critic", "aesthetics", _unscored(VISUAL)),
    ("senior interior designer", "space planning", _c_interior),
    ("space planning critic", "space planning", _c_space),
    ("principal architect", "feasibility", _c_architecture),
    ("construction feasibility critic", "feasibility", _c_construction),
    ("sustainability critic", "feasibility", _c_sustainability),
    ("circulation critic", "circulation / ergonomics", _c_circulation),
    ("ergonomics critic", "circulation / ergonomics", lambda ev: _from_ratio(ev, ("width", "clear", "proportion"), "width, clearance and proportion")),
    ("accessibility critic", "circulation / ergonomics", lambda ev: _from_ratio(ev, ("door", "passage", "reachable"), "door, passage and reach")),
    ("furniture / joinery critic", "space planning", lambda ev: _from_ratio(ev, ("furniture", "beds", "sanitary"), "furniture and fixture")),
    ("lighting critic", "materials / lighting", lambda ev: _from_ratio(ev, ("daylight", "window", "ventilation"), "daylight, window and ventilation")),
    ("materials critic", "materials / lighting", lambda ev: MS.score(ev.get("materials"), ev["plan"])),
    ("exhibition critic", "originality", _unscored("not applicable: a dwelling programme has no exhibition brief")),
    ("brief compliance critic", "brief", _c_brief),
]


def gates(ev):
    """Mandatory gates (Part 11): any failure rejects the proposal whatever its score."""
    names = {n: ok for n, ok, _ in ev["checks"]}
    dim = [n for n in ("rooms do not overlap", "rooms tile the footprint (no left-over space)") if n in names]
    return {"compliance: every code check passes": not ev["review"]["code_failed"],
            "dimensional accuracy: rooms do not overlap and tile the footprint": len(dim) == 2 and all(names[n] for n in dim),
            f"feasibility: no span over {SPAN_MAX} mm": ev["rep"]["spans"]["max_mm"] <= SPAN_MAX,
            "safety and planning: the planner's own gates pass": bool(ev["rep"]["gates_passed"])}


def judge(ev, weights=None):
    weights = dict(weights or DEFAULT_WEIGHTS)
    critics = []
    for name, cat, fn in CRITICS:
        s, why = fn(ev)
        critics.append({"critic": name, "category": cat, "score": s, "reason": why})
    cats = {}
    for c in critics:
        if c["score"] is not None:
            cats.setdefault(c["category"], []).append(c["score"])
    used = {k: w for k, w in weights.items() if k in cats and w}
    total = sum(used.values())
    score = round(sum(w * sum(cats[k]) / len(cats[k]) for k, w in used.items()) / total, 2) if total else 0.0
    g = gates(ev)
    return {"score": score, "coverage_pct": round(100 * total / sum(weights.values())) if sum(weights.values()) else 0, "critics": critics, "gates": g, "passes_gates": all(g.values()),
            "weights_used": {k: round(100 * w / total, 1) for k, w in used.items()},
            "not_scored": sorted(set(weights) - set(used))}


# ---- proposals, critique, rebuttal, revision (Parts 9-10) ----------------------------------------------------------------

def _pool(prog, per):
    out = []
    for rep, p in N.alternatives(prog, per=per):
        out.append((rep, p))
        out += list(rep.get("_more", []))
    return out


def _studios(pool, n):
    chosen = []
    for rep, p in sorted(pool, key=lambda t: (not t[0]["gates_passed"], t[0]["score"])):
        if len(chosen) < n and all(N._differs(p, c[1]) for c in chosen):
            chosen.append((rep, p))
    return chosen


def _criticise(reviewer, target):
    """What `reviewer` (a studio dict) raises against `target`, from measurement only."""
    t, rv = target["ev"], target["ev"]["review"]
    me = reviewer["ev"]["rep"]
    tag = f"studio {target['id']} plan v{len(target['versions'])}"
    out = []
    for c in rv["code_failed"]:
        out.append({"issue": c["name"], "affects": tag, "reason": c["detail"] or "the check fails", "severity": "high",
                    "constraint": c.get("id") or "plan check", "improvement": "redraw so the check passes",
                    "verify": f"re-run Plan.checks: '{c['name']}' passes", "kind": "rule"})
    for a in rv["advisory"]:
        if not a["ok"] and not a["explained"]:
            out.append({"issue": a["name"], "affects": tag, "reason": a.get("why") or a["detail"], "severity": "medium",
                        "constraint": a.get("rule") or a["id"], "improvement": a.get("fix") or "edit the plan",
                        "verify": f"advisory check '{a['name']}' passes or carries a stated reason", "kind": "rule"})
    for f in t["rep"]["quality"]["findings"][:3]:
        out.append({"issue": f.get("detail", str(f)), "affects": tag, "reason": "outside the market range of 825 builder plans",
                    "severity": "low", "constraint": "plan_quality medians", "improvement": "resize the room towards the median",
                    "verify": "plan_quality.measure: the room is in range", "kind": "rule"})
    ct = t["rep"]["circulation_pct"]
    if ct > me["circulation_pct"] + 1:
        out.append({"issue": f"circulation {ct} % against {me['circulation_pct']} % in studio {reviewer['id']}'s plan",
                    "affects": tag, "reason": "floor spent on passages is floor not lived in", "severity": "medium",
                    "constraint": f"circulation <= {CIRC_GATE} % (plan_review.CIRC_GOOD)", "improvement": "shorten the lobby or open the foyer to the living",
                    "verify": "planner._measure circulation_pct", "kind": "compare", "metric": "circulation", "value": ct})
    st, sm = t["rep"]["spans"]["max_mm"], me["spans"]["max_mm"]
    if st > sm + 500:
        out.append({"issue": f"largest span {st} mm against {sm} mm in studio {reviewer['id']}'s plan", "affects": tag,
                    "reason": "longer spans mean deeper beams and more steel", "severity": "low",
                    "constraint": f"span <= {SPAN_GOOD} mm good, {SPAN_MAX} mm gate", "improvement": "add a column line or re-proportion the bay",
                    "verify": "planner._spans max_mm", "kind": "compare", "metric": "span", "value": st})
    return out


def _rebut(item):
    if item["kind"] == "rule":
        return {"response": "accepted", "response_reason": "a measured rule miss: accepted as stated"}
    if item["metric"] == "circulation" and item["value"] <= CIRC_GATE:
        return {"response": "defended", "response_reason": f"{item['value']} % is inside the {CIRC_GATE} % gate"}
    if item["metric"] == "span" and item["value"] <= SPAN_GOOD:
        return {"response": "defended", "response_reason": f"{item['value']} mm is inside the {SPAN_GOOD} mm good span"}
    gate = f"{CIRC_GATE} % gate" if item["metric"] == "circulation" else f"{SPAN_GOOD} mm good span"
    return {"response": "accepted", "response_reason": f"re-measured: above the {gate}"}


def _open_points(studio, reviewers):
    """The accepted points the studio's reviewers raise against it (rebuttal applied): what a revision must reduce."""
    return sum(SEVERITY[it["severity"]] for r in reviewers for it in _criticise(r, studio) if _rebut(it)["response"] == "accepted")


def _revise(studio, reviewers, others, prog, spare, cache):
    """Swap in an own runner-up (same arrangement; never another studio's plan) when the same reviewers would raise fewer
    accepted points against it, it keeps the planner's gates, and it still differs from every other studio's plan."""
    cur = _open_points(studio, reviewers)
    if not cur:
        return "nothing accepted to revise"
    best = None
    for t in spare:
        rep, p = t
        if rep["arrangement"] != studio["arrangement"] or rep["gates_passed"] < studio["ev"]["rep"]["gates_passed"]:
            continue
        if not all(N._differs(p, o["ev"]["plan"]) for o in others):
            continue
        ev = cache.get(id(t)) or cache.setdefault(id(t), _evaluate(prog, rep, p))
        if all(gates(studio["ev"]).values()) and not all(gates(ev).values()):
            continue  # never trade a plan the jury would accept for one it rejects
        n = _open_points(dict(studio, ev=ev), reviewers)
        if n < cur and (best is None or n < best[0]):
            best = (n, ev, t)
    if not best:
        return f"no own variant clears more of the {cur} weighted accepted point(s) than it opens"
    n, ev, t = best
    spare[:] = [x for x in spare if x is not t]
    studio["versions"].append({"variant": t[0].get("variant"), "score": t[0]["score"]})
    studio["ev"] = ev
    return f"revised to variant '{t[0].get('variant')}': accepted points {cur} -> {n}"


# ---- synthesis (Part 12) ---------------------------------------------------------------------------------------------------

def _synthesise(prog, win, other, weights):
    """The winner's zoning (room tree) drawn at the other studio's footprint proportion."""
    spec = N._spec(prog)
    tree = win["ev"]["rep"].get("tree")
    if tree is None:
        return None, "the winner's room tree is not available"
    aspect = other["ev"]["plan"].W / other["ev"]["plan"].D
    try:
        geom = N._geometry(spec, tree, aspect)
        p, notes = N.draw(spec, tree, geom, name=prog.get("name") or "Plan")
        rep = N._measure(p, spec, tree, notes, win["arrangement"])
    except (N.Unsupported, N.Refuse, ValueError) as e:
        return None, f"the combination cannot be drawn: {e}"
    ev = _evaluate(prog, rep, p)
    return ev, f"studio {win['id']}'s zoning at studio {other['id']}'s proportion ({aspect:.2f})"


def _public(ev):
    rep = ev["rep"]
    return {"footprint_mm": rep["footprint_mm"], "carpet_m2": rep["carpet_m2"], "circulation_pct": rep["circulation_pct"],
            "max_span_mm": rep["spans"]["max_mm"], "review": ev["review"]["headline"], "rooms_in_range": rep["quality"]["rooms_in_range"]}


def run(prog, rounds=2, weights=None, per=None, max_studios=MAX_STUDIOS, style=None):
    """style: one plain sentence ("warmer, oak, brighter"); every studio then uses the palette and light level it asks for."""
    asked = MS.from_words(style) if style else None
    pool = _pool(prog, per or N.PER)
    picked = _studios(pool, max_studios)
    if not picked:
        raise N.Unsupported("no arrangement produced a plan to enter")
    spare = [t for t in pool if not any(t is c for c in picked)]
    cache = {}
    studios = []
    for i, (rep, p) in enumerate(picked):
        sid = "ABCDEFGH"[i]
        studios.append({"id": sid, "arrangement": rep["arrangement"], "concept": N.ARRANGEMENTS[rep["arrangement"]],
                        "versions": [{"variant": rep.get("variant"), "score": rep["score"]}], "ev": _evaluate(prog, rep, p)})
    log = []
    n = len(studios)
    k = min(2, n - 1)
    for rnd in range(1, rounds + 1):
        crit = []
        for i, s in enumerate(studios):
            for j in range(1, k + 1):
                t = studios[(i + j) % n]
                for item in _criticise(s, t):
                    crit.append({"by": s["id"], "to": t["id"], **item, **_rebut(item)})
        revisions = {}
        for i, s in enumerate(studios):
            reviewers = [studios[(i - j) % n] for j in range(1, k + 1)]
            others = [o for o in studios if o is not s]
            revisions[s["id"]] = _revise(s, reviewers, others, prog, spare, cache)
        log.append({"round": rnd, "critique": crit, "revision": revisions})
        if not any(v.startswith("revised") for v in revisions.values()):
            break
    for i, s in enumerate(studios):
        s["palette"] = asked[0] if asked else PALETTE_NAMES[i % len(PALETTE_NAMES)]
        s["ev"]["materials"] = MS.propose(s["ev"]["plan"], s["palette"])
        s["materials"] = s["ev"]["materials"]
        s["lighting"] = MS.lighting(s["ev"]["plan"], asked[1] if asked else None)
        s["floor_m2"] = MS.quantities(s["materials"], s["ev"]["plan"])
        s["jury"] = judge(s["ev"], weights)
    ok = sorted((s for s in studios if s["jury"]["passes_gates"]), key=lambda s: -s["jury"]["score"])
    ranking = [{"studio": s["id"], "score": s["jury"]["score"], "passes_gates": s["jury"]["passes_gates"],
                "failed_gates": [g for g, v in s["jury"]["gates"].items() if not v]}
               for s in ok + [s for s in studios if not s["jury"]["passes_gates"]]]
    synth = {"not_checked": SYNTH_NOT_CHECKED, "tried": False, "adopted": False, "reason": "fewer than two proposals passed the gates: nothing compatible to combine"}
    final = {"studio": ok[0]["id"], "source": "winner", "score": ok[0]["jury"]["score"], "coverage_pct": ok[0]["jury"]["coverage_pct"], "plan": ok[0]["ev"]["plan"], **_public(ok[0]["ev"])} if ok else None
    if len(ok) >= 2:
        win = ok[0]
        other = ok[1]
        if abs(other["ev"]["plan"].W / other["ev"]["plan"].D - win["ev"]["plan"].W / win["ev"]["plan"].D) < 0.05:
            synth["reason"] = "the runner-up has the winner's proportion: nothing different to borrow"
        else:
            ev, what = _synthesise(prog, win, other, weights)
            synth.update(tried=True, what=what)
            if ev is not None:
                ev["materials"] = MS.propose(ev["plan"], win["palette"])
            if ev is None:
                synth["reason"] = what
            else:
                j = judge(ev, weights)
                synth.update(jury=j, measured=_public(ev))
                if j["passes_gates"] and j["score"] > win["jury"]["score"]:
                    synth.update(adopted=True, reason=f"passes every gate and scores {j['score']} against the winner's {win['jury']['score']}")
                    final = {"studio": f"{win['id']}+{other['id']}", "source": "synthesis", "score": j["score"], "coverage_pct": j["coverage_pct"], "plan": ev["plan"], **_public(ev)}
                else:
                    why = "fails " + "; ".join(g for g, v in j["gates"].items() if not v) if not j["passes_gates"] else f"scores {j['score']}, not above the winner's {win['jury']['score']}"
                    synth["reason"] = f"not adopted: {why}"
    kinds = {s["arrangement"] for s in studios}
    notes = []
    if k < 2:
        notes.append(f"only {n} studio(s): each reviews {k} other(s), below the directive's two")
    note = (f"every studio entered the same arrangement ({next(iter(kinds))}): the other arrangements found no plan meeting "
            "the hard planning rules, so the proposals differ in proportion and room placement, not in zoning") if n > 1 and len(kinds) == 1 else None
    if note:
        notes.append(note)
    if asked:
        notes.append(f"style asked: palette {asked[0]}, light {asked[1] or 'normal'} (matched: {', '.join(asked[2]) or 'nothing: default palette'})")
    return {"notes": notes, "studios": [{k: v for k, v in s.items() if k != "ev"} | {"measured": _public(s["ev"])} for s in studios],
            "rounds": log, "jury": {"ranking": ranking, "rejected_all": not ok,
                                    "weights_requested": dict(weights or DEFAULT_WEIGHTS)},
            "synthesis": synth, "final": final,
            "not_scored": sorted({c["critic"] + ": " + c["reason"] for s in studios for c in s["jury"]["critics"] if c["score"] is None})}


def report_md(res):
    L = ["# Design competition record", ""] + [f"Note: {x}" for x in res["notes"]] + [""]
    for s in res["studios"]:
        m = s["measured"]
        L += [f"## Studio {s['id']}: {s['arrangement']}", s["concept"], "",
              f"- versions: {len(s['versions'])} ({', '.join(str(v['variant']) for v in s['versions'])})",
              f"- {m['footprint_mm'][0]} x {m['footprint_mm'][1]} mm, carpet {m['carpet_m2']} m2, circulation {m['circulation_pct']} %, span {m['max_span_mm']} mm",
              f"- review: {m['review']}", f"- materials: {s['palette']} palette; {sum(v['downlights'] for v in s['lighting'].values())} downlights by the lumen method", f"- jury: {s['jury']['score']}/10 on {s['jury']['coverage_pct']} % of the weights, gates {'pass' if s['jury']['passes_gates'] else 'FAIL'}", ""]
        for c in s["jury"]["critics"]:
            L.append(f"  - {c['critic']} ({c['category']}): {'not scored' if c['score'] is None else c['score']} - {c['reason']}")
        L.append("")
    for r in res["rounds"]:
        L += [f"## Round {r['round']}", ""]
        for c in r["critique"]:
            L.append(f"- {c['by']} -> {c['to']} [{c['severity']}] {c['issue']} | {c['constraint']} | fix: {c['improvement']} | verify: {c['verify']} | why: {c['reason']} | {c['response']}: {c['response_reason']}")
        L += [""] + [f"- revision {k}: {v}" for k, v in r["revision"].items()] + [""]
    L += ["## Jury ranking", ""] + [f"{n + 1}. studio {r['studio']}: {r['score']}" + ("" if r["passes_gates"] else f" REJECTED ({'; '.join(r['failed_gates'])})")
                                    for n, r in enumerate(res["jury"]["ranking"])]
    sy = res["synthesis"]
    L += ["", "## Synthesis", f"- {sy.get('what', 'not tried')}: {sy['reason']}", "", "## Final"]
    f = res["final"]
    L.append(f"- {f['source']} {f['studio']}: {f['score']}/10 (scored on {f['coverage_pct']} % of the weights)" if f else "- the jury rejected every proposal")
    L += ["", "## Not scored", *[f"- {x}" for x in res["not_scored"]]]
    return "\n".join(L) + "\n"
