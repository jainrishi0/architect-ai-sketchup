"""Local HTTP/JSON engine that the SketchUp extension talks to. Run: py -m architect_engine.server"""

import json
import os
import socket
import sys
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import PROTOCOL, VERSION, architecture, boq, demo, interior, materials
from .jobs import JobManager

HOST = "127.0.0.1"  # local only: the engine is never reachable from the network
PORT = int(os.environ["ARCHITECT_AI_PORT"]) if os.environ.get("ARCHITECT_AI_PORT", "").isdigit() else 8765  # loopback only
MAX_BODY = 5_000_000
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}
STARTED = time.time()

# Phase 1 direct routes (kept for compatibility); each takes a validated JSON object.
DIRECT = {
    "/v1/architecture/room": architecture.room_operations,
    "/v1/furniture/item": interior.item,
    "/v1/interior/layout": interior.layout,
    "/v1/boq": boq.boq,
}


def _knowledge(params, job):
    """Design knowledge: a question, a rule id, a room type's rules, a topic/region search, or the sync check."""
    from . import knowledge as K
    if params.get("id"):
        return {"rule": K.rule(str(params["id"]))}
    if params.get("room_type"):
        return {"room_type": params["room_type"], "rules": K.for_room(str(params["room_type"]))}
    if params.get("question"):
        return K.answer(str(params["question"]), int(params.get("limit", 5)))
    if params.get("verify"):
        return K.verify()
    return {"rules": K.search(str(params.get("text", "")), params.get("topic"), params.get("region"))}


def _gallery():
    """Q5 review: every door / window family in its own wall stub (no input)."""
    from . import openings as O
    from .furniture.spec import load_standards
    return {"operations": O.gallery(load_standards("india")[0]["architecture"])}


def _direct(fn):
    return lambda params, job: fn(params)


def _slow(params, job):
    """Test-only job: sleeps in steps, reporting progress; lets tests exercise progress and cancel."""
    steps = min(max(int(params.get("steps", 10)), 1), 200)
    step_s = min(max(float(params.get("step_s", 0.2)), 0.0), 2.0)
    for i in range(steps):
        job.report(i / steps, f"step {i + 1} of {steps}")
        time.sleep(step_s)
    job.report(1.0, "finished")
    return {"steps": steps}


def _room(data):
    from .building import room_job  # imported on first use

    return room_job(data)


def _cad_inventory(params, job):
    from . import cad_inventory  # imported on first use: keeps engine start-up fast

    return cad_inventory.inventory(params.get("path", ""), job.report)


def _furniture(params, job):
    from .furniture.catalog import generate  # imported on first use

    job.report(0.1, "designing")
    return generate(params.get("template"), params.get("params"), params.get("lod", 2), params.get("style"),
                    params.get("standards", "india"), params.get("overrides"))


def _shop_sheet(params, job):
    """W2: per-piece shop drawing sheet. params: {data | template + params, out_dir, name?, sheet_no?} -> {dxf, dwg, pdf, png, sheet, scale, rows, qc}"""
    from .furniture.shop_sheet import shop_sheet

    job.report(0.1, "drawing the shop sheet")
    data = params.get("data") or {"template": params.get("template"), "params": params.get("params")}
    out = params.get("out_dir")
    if not out:
        raise ValueError("out_dir is required")
    return shop_sheet(data, out, params.get("name"), params.get("sheet_no", "SH-01"))


def _furniture_brief(params, job):
    """AI8: furniture from a text brief: the read brief, questions, assumptions and up to three built alternatives,
    each with its schedule, joinery and an exploded view."""
    from .furniture import brief, joinery

    job.report(0.1, "reading the brief")
    out = brief.design(str(params.get("text") or ""), params.get("standards", "india"))
    for a in out["alternatives"]:
        a["joinery"] = joinery.joints(a["tree"])
        a["exploded"] = joinery.exploded(a["tree"])
    return out


def _documents(params, job):
    """AI9: schedules, BOQ and drawings for a house, from its plan and design (the same deterministic build)."""
    import json as _json

    from . import cad_house, documents

    job.report(0.1, "rebuilding the model data")
    with open(params["dump_path"], encoding="utf-8") as f1, open(params["profile_path"], encoding="utf-8") as f2:
        out = cad_house.build(_json.load(f1), _json.load(f2), design=params.get("design"))
    job.report(0.6, "writing schedules, BOQ and plans")
    return documents.export(out, params["out_dir"], params.get("wastage"), ifc=bool(params.get("ifc")))


def _pipeline(params, job):
    """AI12: the project pipeline from a structured brief to the delivery package (resumable in params['folder'])."""
    from . import pipeline

    job.report(0.05, "running the project pipeline")
    st = pipeline.run(params["folder"], params["brief"], approve=params.get("approve"), design=params.get("design"),
                      furniture=params.get("furniture") or (), instructions=params.get("instructions"),
                      cancel=job._cancel.is_set, preset=params.get("preset", "IN"))
    return {"tasks": st["tasks"], "folder": params["folder"]}


def _furniture_catalog():
    from .furniture.catalog import catalog

    return catalog()


def _furniture_rebuild(params, job):
    """W2: a saved library item's record (params['record']: spec, generator, generator_version, licence) rebuilt into the same piece."""
    from .furniture.catalog import rebuild

    job.report(0.1, "rebuilding from the saved spec")
    return rebuild(params["record"])


def _furniture_variations(params, job):
    from .furniture.catalog import variations

    job.report(0.1, "designing variations")
    return {"variations": variations(params.get("template"), params.get("params"), params.get("lod", 2), params.get("style"),
                                     int(params.get("count", 3)))}


def _w4_nl(d):
    """W4: a typed command on a Studio piece -> the new params, what changed, what was not understood."""
    from .furniture import nl

    return nl.apply(d.get("spec") or d.get("params") or {}, d.get("template"), str(d.get("text") or ""))


def _w4_fit(d):
    """W4: clearance / ergonomic checks of pieces in a room, or (place=true) a wall position for one piece."""
    from .furniture import fit

    if not isinstance(d.get("room"), dict):
        raise ValueError("room is required: {polygon, doors, windows}")
    if d.get("place"):
        return fit.place(d["room"], d["place"], d.get("wall"), d.get("pieces") or ())
    return fit.check(d["room"], d.get("pieces") or [])


def _w4_reading(d):
    """W4: a vision reading of a casework piece -> template, parameters and the sizes still needed."""
    from .furniture import from_reading

    if not isinstance(d.get("reading"), dict):
        raise ValueError("reading is required: the dict the vision step returned")
    return from_reading.from_reading(d["reading"], d.get("palette"), d.get("dims"))


def _w5_terrain(d):
    from . import site_terrain

    return site_terrain.terrain(d.get("contours"), d.get("boundary"), d.get("max_spacing_mm", 2000), d.get("pad"), d.get("level"))


def _w5_massing(d):
    from . import site_massing

    return site_massing.massing(d.get("plot"), d.get("setbacks"), d.get("far"), d.get("coverage_pct"), d.get("height_limit_mm"),
                                d.get("floor_height_mm", 3000), d.get("front_edge", 0), d.get("max_floors"), d.get("partial_top", True))


DIRECT.update({"/v1/furniture2/nl": _w4_nl, "/v1/furniture2/fit": _w4_fit, "/v1/furniture2/from_reading": _w4_reading,
               "/v1/site/terrain": _w5_terrain, "/v1/site/massing": _w5_massing})


def _house(params, job):
    from . import cad_house  # imported on first use

    return cad_house.job(params, job.report)


def _competition(params, job):
    """Directive v2 Parts 9-12 on a brief: studios, critique, jury, synthesis; JSON-safe (plans dropped) plus the record."""
    from . import competition, programme

    brief = params.get("brief")
    if not isinstance(brief, dict):
        raise ValueError("competition needs 'brief': an object such as {\"bhk\": 2, \"carpet_sqft\": 1000}")
    style = params.get("style")
    if style is not None and not isinstance(style, str):
        raise ValueError("'style' must be a sentence")
    rounds = min(max(int(params.get("rounds", 2)), 1), 3)
    res = competition.run(programme.from_brief(brief), rounds=rounds, style=style)
    md = competition.report_md(res)
    if res["final"]:
        res["final"] = {k: v for k, v in res["final"].items() if k != "plan"}
    return res | {"report_md": md}


def _design(action):
    def run(params, job):
        from . import concepts  # imported on first use

        if action == "concepts":
            return {"concepts": concepts.catalog()}
        if action == "apply":
            return {"design": concepts.apply(params.get("concept"), params.get("design"))}
        if action == "reference":  # pixels sampled by SketchUp's ImageRep from the user's photo
            from . import reference
            return reference.match(params.get("pixels") or [], int(params.get("colours", 5)))
        if action == "instruct":
            from . import instructions
            rooms = [r for r in params.get("rooms") or [] if isinstance(r, dict) and isinstance(r.get("id"), str)]
            return instructions.apply(params.get("text"), params.get("design"), rooms, ai=params.get("ai") is True,
                                      history=params.get("history"))
        if action == "ai_status":  # AI4: the local model (Ollama on this computer)
            from . import llm
            return llm.status()
        if action == "brief":
            from . import llm
            from . import programme
            r = llm.extract_brief(params.get("text"))
            return r | {"programme": programme.from_brief(r["brief"])}
        if action == "plan":  # AI4c: a brief (or the client's words, read by the local model) -> a drafted plan on disk
            from . import llm, planner  # the planner: up to 3 options that pass its gates (it falls back to layout_solver itself)
            out_dir = params.get("out_dir")
            if not isinstance(out_dir, str) or not out_dir:
                raise ValueError("out_dir: the folder for the drafted plan")
            brief = params.get("brief")
            read = None
            if not isinstance(brief, dict):
                read = llm.extract_brief(params.get("text"))
                brief = read["brief"]
            from . import plan_review  # CI-002: every option reviewed (rules + AI cross-check), ranked; a smaller plan when it cannot fit
            return plan_review.draft(brief, out_dir, ai=params.get("review") is not False, report=job.report) | {"brief": brief, "model": read and read["model"]}
        if action == "plan_edit":  # AI4-1 / AI4-6: a drafted plan edited by instruction -> the next version on disk

            from . import plan_edit
            folder = params.get("folder")
            if not isinstance(folder, str) or not os.path.isfile(os.path.join(folder, "plan.json")):
                raise ValueError("folder: a drafted plan's folder (with plan.json)")
            ops = params.get("ops")  # the floor-plan screen's tools: operations as data instead of words
            if ops is not None and not (isinstance(ops, list) and ops and all(isinstance(o, dict) and isinstance(o.get("op"), str) for o in ops)):
                raise ValueError("ops: a list of operations, each {op: ...}")
            if ops is not None and (len(ops) > 20 or any(o["op"] not in plan_edit.SCREEN_OPS for o in ops)):
                raise ValueError(f"ops: at most 20, each one of {', '.join(sorted(plan_edit.SCREEN_OPS))}")
            return plan_edit.run(folder, params.get("text") or "", ai=params.get("ai") is True, selected=params.get("selected"),
                                 floor=params.get("floor") or 0, ops=ops)
        if action == "vision":  # AI5: a reference image read by the local vision model -> design edits or a furniture spec
            from . import reference, vision
            kind = params.get("kind", "room")
            r = vision.read(params.get("image_path"), kind)
            pal = reference.palette(params["pixels"]) if params.get("pixels") else None
            if kind == "furniture":
                return r | {"spec": vision.furniture_spec(r["reading"], pal), "palette": pal}
            return r | vision.room_design(r["reading"], params.get("design"), params.get("target", "house"), pal) | {"palette": pal}
        if action == "design_refs":  # AI5: references -> alternatives A / B / C for the selected room (or its walls)

            from . import ai_design as A
            from . import reference
            room = params.get("room") or {}
            if not isinstance(room, dict) or not isinstance(room.get("id"), str):
                raise ValueError("room: the selected room {id, type, area_m2, height_mm}")
            scope = params.get("scope") if params.get("scope") in ("room", "wall") else "room"
            if isinstance(params.get("reading"), dict):  # a restyle of the composed reading (the assistant)
                readings = [A.restyle(params["reading"], params.get("edit") or {})]
                pals, rl, model = [params.get("palette")], {0: set(A.ALL)}, None
            else:
                images = params.get("images") or []
                if not isinstance(images, list) or not 1 <= len(images) <= 8 or not all(isinstance(i, str) and os.path.isfile(i) for i in images):
                    raise ValueError("images: 1 to 8 reference image files")
                reads = [A.cached_read(i, "room") for i in images]
                readings = [r["reading"] for r in reads]
                px = params.get("pixels") or []
                pals = [reference.palette(px[i]) if i < len(px) and px[i] else None for i in range(len(images))]
                rl = A.roles(params.get("text") or "", len(readings))
                given = params.get("roles") if isinstance(params.get("roles"), dict) else {}
                for k, v in given.items():  # roles ticked per image in the panel win over the words
                    if str(k).isdigit() and 0 <= int(k) < len(readings) and isinstance(v, list):
                        rl[int(k)] = {x for x in v if x in A.ALL}
                model = next((r.get("model") for r in reads if r.get("model")), None)
            alts, comp = A.alternatives(readings, rl, pals, room, params.get("design"), scope)
            rejected = [r.get("changes") for r in params.get("rejected") or [] if isinstance(r, dict) and r.get("room") == room["id"]]
            for a_ in alts:  # AI6-M5: an option the owner rejected for this room is not proposed again
                if a_["changes"] and a_["changes"] in rejected:
                    a_["rejected_before"] = True
                    a_["why"] = ["you rejected this option for this room before"] + a_["why"]
            out = {"alternatives": alts, "composition": comp, "readings": readings, "roles": {str(i): sorted(v) for i, v in rl.items()},
                   "model": model, "scope": scope, "images": A.analyse(readings, pals)} | A.questions(comp, room, readings)
            folder, pt = params.get("plan_folder"), params.get("point")
            if isinstance(folder, str) and os.path.isfile(os.path.join(folder, "plan.json")) and isinstance(pt, list) and len(pt) == 2:
                from . import plan_edit as PE
                from .rect_plan import Plan
                b = PE.load(folder)
                fl = b["floors"][min(int(params.get("floor") or 0), len(b["floors"]) - 1)]
                ox, oy = fl.get("origin") or (0, 0)
                plan = Plan.from_dict(fl["plan"])
                prid = PE.room_of(plan, pt[0] - ox, pt[1] - oy)
                if prid:
                    present = [f[0] for f in plan.furniture if PE.room_of(plan, *PE.centre(f)) == prid]
                    out["plan_room"] = prid
                    out["missing_pieces"] = A.missing_pieces(comp["reading"], present)
            return out
        if action == "project":  # AI6: the project record, its relations, and what a change reaches
            from . import plan_edit as PE
            from . import project as PR
            folder = params.get("plan_folder")
            bundle = PE.load(folder) if isinstance(folder, str) and os.path.isfile(os.path.join(folder, "plan.json")) else None
            rec = PR.build(params.get("house") or {}, bundle)
            out = {"record": rec, "summary": PR.summary(rec), "recommendations": PR.recommendations(rec, bundle), "coherence": PR.coherence(rec)}
            if isinstance(params.get("changed"), list):
                out["impact"] = PR.impact(rec, [str(x) for x in params["changed"]])
            return out
        if action == "budget":  # AI6-M4: quantities from the plan, money only from the owner's rates, tier comparison
            from . import budget as BU
            from . import plan_edit as PE
            folder = params.get("plan_folder")
            if not (isinstance(folder, str) and os.path.isfile(os.path.join(folder, "plan.json"))):
                raise ValueError("budget: a drafted plan (plan_folder) is needed for quantities")
            bundle = PE.load(folder)
            rates_path = params.get("rates_path")
            if isinstance(rates_path, str) and rates_path:
                BU.rates_template(rates_path)
            rates = BU.load_rates(rates_path) if rates_path else None
            design = params.get("design")
            if params.get("tier"):
                design = BU.apply_tier(design, params["tier"])
            q = BU.quantities(bundle, design)
            out = {"quantities": q, "estimate": BU.estimate(q, rates), "rates_path": rates_path, "design": design if params.get("tier") else None}
            if isinstance(params.get("compare"), list) and len(params["compare"]) == 2:
                out["compare"] = BU.compare(bundle, params.get("design"), [str(t) for t in params["compare"]], rates)
            return out
        if action == "assistant":  # AI5: the AI Design mini assistant: the next step for one message
            from . import ai_design as A
            ctx = params.get("context") or {}
            r = A.assistant(ctx, params.get("message") or "")
            last = ctx.get("last") or {}
            if r["action"] == "explain":
                r["lines"] = A.explain(last["composition"], last["alternatives"]) if last.get("composition") else ["design from references first"]
            elif r["action"] == "suggest":
                r["lines"] = A.suggest(ctx.get("reading") or {}, ctx.get("room") or {})
            elif r["action"] == "consistency":
                r["findings"] = A.consistency(ctx.get("design"), ctx.get("rooms"), ctx.get("memory"))
                r["lines"] = [f"{f['finding']}: {f['fix']}" for f in r["findings"]] or ["the rooms of each type agree; approved designs are intact"]
            return r
        if action == "furniture_ref":  # AI5: a furniture photo -> a generator spec and the sizes still to confirm
            from . import ai_design as A
            from . import reference
            r = A.cached_read(params.get("image_path"), "furniture")
            pal = reference.palette(params["pixels"]) if params.get("pixels") else None
            dims = params.get("dims") if isinstance(params.get("dims"), dict) else {}
            return A.furniture(r["reading"], pal, dims) | {"reading": r["reading"], "model": r.get("model")}
        if action == "vision_status":
            from . import vision
            return vision.status()
        if action == "programme":  # AI4b: a brief (read by ai.brief or typed as a form) -> the room programme, no model
            from . import programme
            return programme.from_brief(params.get("brief"))
        room = params.get("room") or {}
        if not isinstance(room, dict) or not isinstance(room.get("id"), str) or not isinstance(room.get("type"), str):
            raise ValueError("room: {id, type} from the room inventory")
        return {"alternatives": concepts.room_alternatives(params.get("design"), room["id"], room["type"], int(params.get("count", 3)))}
    return run


KINDS = {
    "house.build": _house,
    "design.competition": _competition,
    "design.concepts": _design("concepts"),
    "design.concept": _design("apply"),
    "design.alternatives": _design("alternatives"),
    "design.reference": _design("reference"),
    "design.instruct": _design("instruct"),
    "ai.status": _design("ai_status"),
    "ai.brief": _design("brief"),
    "ai.programme": _design("programme"),
    "ai.vision": _design("vision"),
    "ai.vision_status": _design("vision_status"),
    "ai.plan": _design("plan"),
    "ai.plan_edit": _design("plan_edit"),
    "ai.design": _design("design_refs"),
    "ai.project": _design("project"),
    "ai.budget": _design("budget"),
    "ai.assistant": _design("assistant"),
    "ai.furniture_ref": _design("furniture_ref"),
    "design.plan": lambda params, job: __import__("architect_engine.design_plan", fromlist=["job"]).job(params, job.report),  # AI4 NL: plan only
    "furniture.generate": _furniture,
    "furniture.brief": _furniture_brief,
    "furniture2.shop_sheet": _shop_sheet,
    "documents.export": _documents,
    "project.pipeline": _pipeline,
    "system.health": _direct(lambda d: __import__("architect_engine.health", fromlist=["run"]).run()),
    "furniture.variations": _furniture_variations,
    "furniture.nl": _direct(_w4_nl), "furniture.fit": _direct(_w4_fit), "furniture.from_reading": _direct(_w4_reading),  # W4 (also direct POST routes)
    "site.terrain": _direct(_w5_terrain), "site.massing": _direct(_w5_massing),  # W5 (also direct POST routes)
    "furniture.rebuild": _furniture_rebuild,
    "cad.inventory": _cad_inventory,
    "cad.from_image": lambda params, job: __import__("architect_engine.image_to_cad", fromlist=["job"]).job(params, job.report),  # image to CAD
    "knowledge.query": _knowledge,
    "interior.review": _direct(lambda d: __import__("architect_engine.interior_review", fromlist=["review_room"]).review_room(d)),  # archtmpl ceiling / lighting / millwork checks
    "architecture.room": _direct(lambda d: _room(d)),
    "openings.gallery": _direct(lambda d: _gallery()),
    "architecture.demo": _direct(demo.demo_room),
    "interior.layout": _direct(interior.layout),
    "furniture.item": _direct(interior.item),
    "boq": _direct(boq.boq),
    "site.lookup": lambda params, job: __import__("architect_engine.site", fromlist=["job"]).job(params, job.report),  # Site and climate page
    "site.sun": _direct(lambda d: __import__("architect_engine.site", fromlist=["sun_job"]).sun_job(d)),
    "site.search": _direct(lambda d: __import__("architect_engine.site", fromlist=["search_job"]).search_job(d)),  # address search on the Site page
    "climate.sheets": lambda params, job: __import__("architect_engine.climate_sheets", fromlist=["job"]).job(params, job.report),  # climate and environment sheets
    "climate.spec": _direct(lambda d: __import__("architect_engine.climate_sheets", fromlist=["spec_job"]).spec_job(d)),  # words -> sheet options
}
for _k, _fn in (("cad.wardrobe_sheets", "wardrobe_sheets"), ("cad.halo_ceiling", "halo_ceiling"), ("cad.feature_wall_sheets", "feature_wall_sheets"),
                ("cad.interior_sheets", "interior_sheets"), ("cad.plan_audit", "plan_audit"), ("cad.block_library", "block_library_status")):
    KINDS[_k] = (lambda fn: lambda params, job: __import__("architect_engine.cad_jobs", fromlist=["job"]).job(fn, params, job.report))(_fn)  # CAD drawing tools
if os.environ.get("ARCHITECT_ENGINE_TEST") == "1":
    KINDS["test.slow"] = _slow

JOBS = JobManager(KINDS)


def _health():
    # owner: token set by whoever started this engine (the SketchUp supervisor), so it can recognise its own
    return {"status": "ok", "engine": "architect-ai", "version": VERSION, "pid": os.getpid(),
            "owner": os.environ.get("ARCHITECT_ENGINE_OWNER"),
            "uptime_s": round(time.time() - STARTED, 1), "jobs": JOBS.counts()}


GET_ROUTES = {
    "/health": _health,
    "/v1/materials": materials.list_materials,
    "/v1/furniture/catalog": interior.catalog,
    "/v1/furniture2/catalog": _furniture_catalog,
}


class Handler(BaseHTTPRequestHandler):
    def log_request(self, code="-", size="-"):
        # Polling makes success lines pure noise; keep only errors in the log.
        if isinstance(code, int) and code >= 400:
            super().log_request(code, size)

    def _send(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _host_ok(self):
        # Blocks DNS-rebinding: a web page cannot reach us under a foreign host name.
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        if host not in ALLOWED_HOSTS:
            self._send(403, {"error": "forbidden host"})
            return False
        return True

    def _job_reply(self, job, status=200):
        if job is None:
            return self._send(404, {"error": "job not found"})
        self._send(status, {"protocol": PROTOCOL, "job": job.snapshot()})

    def _safely(self, fn):
        try:
            fn()
        except Exception as e:  # never answer with an HTML page or drop the connection
            traceback.print_exc()
            self._send(500, {"error": f"internal engine error: {e.__class__.__name__}: {e}"})

    def do_GET(self):
        if self._host_ok():
            self._safely(self._get)

    def do_POST(self):
        if self._host_ok():
            self._safely(self._post)

    def _get(self):
        parts = self.path.strip("/").split("/")
        if len(parts) == 3 and parts[:2] == ["v1", "jobs"]:
            return self._job_reply(JOBS.get(parts[2]))
        handler = GET_ROUTES.get(self.path)
        if handler is None:
            return self._send(404, {"error": "not found"})
        self._send(200, {"protocol": PROTOCOL, **handler()})

    def _post(self):
        parts = self.path.strip("/").split("/")
        is_cancel = len(parts) == 4 and parts[:2] == ["v1", "jobs"] and parts[3] == "cancel"
        if self.path not in DIRECT and self.path != "/v1/jobs" and not is_cancel:
            return self._send(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                raise ValueError("request body too large")
            body = self.rfile.read(length)  # read before any reply: Windows resets the socket on unread data
            # Requiring JSON forces a CORS preflight, which we never grant, so browsers cannot post here.
            if self.headers.get_content_type() != "application/json":
                return self._send(415, {"error": "Content-Type must be application/json"})
            data = json.loads(body or b"{}")
            if not isinstance(data, dict):
                raise ValueError("request body must be a JSON object")
            if is_cancel:
                return self._job_reply(JOBS.cancel(parts[2]))
            if self.path == "/v1/jobs":
                return self._job_reply(JOBS.submit(data.get("kind"), data.get("params", {})), 202)
            self._send(200, {"protocol": PROTOCOL, **DIRECT[self.path](data)})
        except ValueError as e:  # includes json.JSONDecodeError
            self._send(400, {"error": str(e)})


class EngineServer(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR lets a second engine bind the same port beside a running one, and requests
    # then reach either. Exclusive binding makes a second engine fail fast, so only one ever serves.
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def make_server(port=PORT):
    return EngineServer((HOST, port), Handler)


def main():
    # Started with pythonw (no console) and no redirect, these are None and logging would crash.
    sys.stdout = sys.stdout or open(os.devnull, "w")
    sys.stderr = sys.stderr or open(os.devnull, "w")
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    server = make_server(port)
    print(f"ARCHITECT AI engine {VERSION} (pid {os.getpid()}) listening on http://{HOST}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
