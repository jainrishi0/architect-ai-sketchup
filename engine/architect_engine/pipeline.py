"""AI12: the end-to-end project pipeline, one orchestrated task graph from the brief to the delivery package.

    run(folder, brief, approve=None, design=None, furniture=(), instructions=None, cancel=None, retries=1) -> state

Tasks (each: id, deps, status, inputs hash, outputs, validation, error, attempts, seconds, rss_mb, peak_rss_mb,
needs_approval; the memory figures are the engine process's working set after the task and its peak so far):
    brief -> options -> approve -> model -> interiors -> furniture -> validate -> documents -> delivery

- **Approval is a real gate.** Without `approve` (an option key, or "best"), the run stops at "approve" with the
  options compared, status "awaiting approval"; nothing after it runs.
- **Partial regeneration.** Each task's inputs are hashed; a finished task whose inputs did not change is reused, not
  rerun (a new design reruns interiors and everything after them, never the plan options).
- **Resume and recovery.** The state is written to <folder>/pipeline.json after every task; a run started again on the
  same folder continues from it. A failing task is retried `retries` times, then marked failed with its error; the
  tasks that depend on it are left "blocked".
- **Cancel.** `cancel()` is asked between tasks; a cancelled run stops cleanly and can be resumed.

Everything is local and deterministic: no AI-generated code is run, and the local model is used only where a step
already uses it (none here: the brief arrives structured).
"""

import hashlib
import json
import os
import shutil
import time

ORDER = ("brief", "options", "approve", "model", "interiors", "furniture", "validate", "documents", "delivery")
DEPS = {"brief": (), "options": ("brief",), "approve": ("options",), "model": ("approve",), "interiors": ("model",),
        "furniture": ("model",), "validate": ("interiors",), "documents": ("validate",), "delivery": ("documents", "furniture")}



def memory_mb():
    """AI14: the engine process's memory: {rss_mb, peak_rss_mb} (Windows working set via psapi; elsewhere ru_maxrss).
    {} where neither is available. Not VRAM: renders run in SketchUp or Blender, outside this process."""
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        c = PMC()
        c.cb = ctypes.sizeof(PMC)
        k32 = ctypes.WinDLL("kernel32")
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        gpmi = ctypes.WinDLL("psapi").GetProcessMemoryInfo
        gpmi.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        if gpmi(k32.GetCurrentProcess(), ctypes.byref(c), c.cb):
            return {"rss_mb": round(c.WorkingSetSize / 2 ** 20, 1), "peak_rss_mb": round(c.PeakWorkingSetSize / 2 ** 20, 1)}
    except (AttributeError, OSError):
        pass
    try:
        import resource
        import sys
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2 ** 20 if sys.platform == "darwin" else 1024)  # bytes on macOS, kB on Linux
        return {"peak_rss_mb": round(peak, 1)}
    except (ImportError, OSError):
        return {}

def _hash(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:12]


def _load(folder):
    p = os.path.join(folder, "pipeline.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {"tasks": {t: {"id": t, "deps": list(DEPS[t]), "status": "queued"} for t in ORDER}, "runs": []}


def _save(folder, st):
    tmp = os.path.join(folder, "pipeline.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=1, default=str)
    dst = os.path.join(folder, "pipeline.json")
    for k in range(8):  # never a half-written state file; Windows may hold the old one for a moment (indexer, antivirus)
        try:
            os.replace(tmp, dst)
            return
        except PermissionError:
            time.sleep(0.1 * (k + 1))
    with open(dst, "w", encoding="utf-8") as f:  # still held after ~3.6 s: write in place rather than lose the state
        json.dump(st, f, indent=1, default=str)
    os.remove(tmp)


def run(folder, brief, approve=None, design=None, furniture=(), instructions=None, cancel=None, retries=1, preset="IN"):
    from . import cad_house, documents, layout_solver, validation
    from .furniture import brief as FB
    from .furniture import joinery
    os.makedirs(folder, exist_ok=True)
    st = _load(folder)
    ctx = {}
    log = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "approve": approve, "events": []}

    def inputs(t):
        return {"brief": brief, "options": brief, "approve": [brief, approve], "model": [brief, approve],
                "interiors": [brief, approve, design, instructions], "furniture": list(furniture),
                "validate": [brief, approve, design, instructions, preset], "documents": [brief, approve, design, instructions, preset],
                "delivery": [brief, approve, design, instructions, list(furniture), preset]}[t]

    def build_out():
        if "out" not in ctx:
            o = st["tasks"]["approve"]["outputs"]
            with open(o["dump_path"]) as f1, open(o["profile_path"]) as f2:
                d = ctx.get("design") or st["tasks"]["interiors"].get("outputs", {}).get("design")
                ctx["out"] = cad_house.build(json.load(f1), json.load(f2), design=d)
        return ctx["out"]

    def do(t):
        T = st["tasks"][t]
        if t == "brief":
            for k in ("bhk",):
                if k not in brief:
                    raise ValueError(f"brief: {k} is required")
            return {"brief": brief}, "ok"
        if t == "options":
            # the old solver until the builder closes the new planner's open-plan rooms (a 3BHK built 8 of its 17 rooms)
            r = layout_solver.from_brief(brief, os.path.join(folder, "plans"))
            opts = r.get("options") or [dict(r, key="A")]
            rows = [{"key": o.get("key", "A"), "dump_path": o["dump_path"], "profile_path": o["profile_path"],
                     "checks": o.get("report", {}).get("checks_passed"), "of": o.get("report", {}).get("checks"),
                     "carpet_m2": o.get("report", {}).get("carpet_m2")} for o in opts]
            return {"options": rows}, f"{len(rows)} options"
        if t == "approve":
            opts = st["tasks"]["options"]["outputs"]["options"]
            if approve is None:
                T["needs_approval"] = True
                raise _Wait("choose an option (or 'best')")
            pick = (max(opts, key=lambda o: ((o["checks"] or 0) / max(o["of"] or 1, 1), -abs((o["carpet_m2"] or 0)))) if approve == "best"
                    else next((o for o in opts if o["key"] == approve), None))
            if pick is None:
                raise ValueError(f"no option {approve!r}; options: {', '.join(o['key'] for o in opts)}")
            T["needs_approval"] = False
            return dict(pick), f"option {pick['key']} approved"
        if t == "model":
            out = build_out()
            return {"parts": len(out["operations"]), "rooms": len(out["report"]["rooms"]), "storeys": len(out["storeys"])}, "built"
        if t == "interiors":
            from . import design_spec as DS
            from . import instructions as I
            d = DS.complete(design)
            done = []
            if instructions:
                rooms = [{"id": r["id"], "name": r.get("name"), "type": r["type"]} for r in build_out()["report"]["rooms"]]
                res = I.apply(instructions, d, rooms)
                d, done = res["design"], res["applied"]
                if res["not_understood"]:
                    T["validation"] = f"not understood: {res['not_understood']}"
            ctx["design"] = d
            ctx.pop("out", None)  # the model is rebuilt with the design
            out = build_out()
            return {"design": d, "applied": done, "parts": len(out["operations"])}, f"{len(done)} instructions applied"
        if t == "furniture":
            items = []
            for text in furniture:
                r = FB.design(text)
                a = r["alternatives"][0]
                items.append({"brief": text, "template": r["template"], "label": a["label"], "size_mm": a["size_mm"],
                              "questions": r["questions"], "assumptions": r["assumptions"], "cutting_list": a["schedule"]["cutting_list"],
                              "joinery": joinery.joints(a["tree"])["hardware"]})
            return {"items": items}, f"{len(items)} pieces"
        if t == "validate":
            out = build_out()
            v = validation.run(out["operations"], out["report"], preset=preset)
            return {"summary": v["summary"], "defects": len(validation.defects(v))}, f"{v['summary']['pass']} of {v['summary']['rules']} rules pass"
        if t == "documents":
            r = documents.export(build_out(), os.path.join(folder, "delivery", "documents"), ifc=True)
            bad = [c for c in r["checks"] if not c["ok"]]
            if bad:
                raise RuntimeError(f"export checks failed: {bad}")
            return {"files": sorted(r["files"]), "boq_rows": r["boq_rows"]}, f"{len(r['files'])} files checked"
        if t == "delivery":
            dl = os.path.join(folder, "delivery")
            os.makedirs(dl, exist_ok=True)
            pick = st["tasks"]["approve"]["outputs"]
            for k in ("dump_path", "profile_path"):
                shutil.copy(pick[k], os.path.join(dl, os.path.basename(pick[k])))
            with open(os.path.join(dl, "furniture.json"), "w", encoding="utf-8") as f:
                json.dump(st["tasks"]["furniture"]["outputs"], f, indent=1)
            with open(os.path.join(dl, "documents", "defects.json"), encoding="utf-8") as f:
                reg = json.load(f)["defects"]
            manifest = {"project": brief.get("name", "project"), "brief": brief, "approved_option": pick["key"],
                        "design": st["tasks"]["interiors"]["outputs"]["design"],
                        "instructions_applied": st["tasks"]["interiors"]["outputs"]["applied"],
                        "documents": st["tasks"]["documents"]["outputs"]["files"], "furniture": [i["label"] for i in st["tasks"]["furniture"]["outputs"]["items"]],
                        "assumptions": [a for i in st["tasks"]["furniture"]["outputs"]["items"] for a in i["assumptions"]] +
                                       ["structure is visual only, not a structural design", "quantities: see each BOQ line's basis"],
                        "outstanding_issues": [{"id": d["id"], "rule": d["rule"], "severity": d["severity"], "evidence": d["evidence"]}
                                               for d in reg if d["status"] != "fixed"],
                        "revision_history": st.get("runs", []),
                        "editable_model": "build the approved plan in SketchUp (ARCHITECT AI > Build plan) from the copied plan files; "
                                          "the SketchUp action project_pipeline does this and saves the .skp here"}
            with open(os.path.join(dl, "manifest.json"), "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=1, default=str)
            return {"folder": dl, "manifest": "manifest.json", "issues": len(manifest["outstanding_issues"])}, "delivery package written"
        raise ValueError(t)

    for t in ORDER:
        T = st["tasks"][t]
        h = _hash(inputs(t))
        blocked = [d for d in DEPS[t] if st["tasks"][d]["status"] not in ("done", "reused")]
        if blocked:
            T.update(status="blocked", error=f"waiting for {', '.join(blocked)}")
            continue
        if T.get("status") in ("done", "reused") and T.get("inputs") == h and _still_there(t, T, folder):
            T["status"] = "reused"
            log["events"].append(f"{t}: reused")
            continue
        if cancel and cancel():
            T["status"] = "cancelled"
            log["events"].append(f"{t}: cancelled")
            _save(folder, st)
            break
        T.update(status="running", inputs=h, error=None)
        t0 = time.time()
        for attempt in range(retries + 1):
            T["attempts"] = attempt + 1
            try:
                out, note = do(t)
                T.update(status="done", outputs=out, note=note, seconds=round(time.time() - t0, 2), **memory_mb())
                break
            except _Wait as w:
                T.update(status="awaiting approval", error=str(w), seconds=round(time.time() - t0, 2))
                break
            except Exception as e:  # recorded, retried, then failed: never a silent stop
                T.update(status="failed", error=f"{type(e).__name__}: {e}", seconds=round(time.time() - t0, 2))
        log["events"].append(f"{t}: {T['status']}")
        _save(folder, st)
        if T["status"] != "done":
            for later in ORDER[ORDER.index(t) + 1:]:
                st["tasks"][later].update(status="blocked", error=f"waiting for {t}")
            break
    log["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    st["runs"].append(log)
    _save(folder, st)
    return st


class _Wait(Exception):
    pass


def _still_there(t, T, folder):
    """A finished task is reused only if what it made is still on disk."""
    out = T.get("outputs") or {}
    if t == "options":
        return all(os.path.exists(o["dump_path"]) and os.path.exists(o["profile_path"]) for o in out.get("options", []))
    if t == "documents":
        return all(os.path.exists(os.path.join(folder, "delivery", "documents", f)) for f in out.get("files", []))
    if t == "delivery":
        return os.path.exists(os.path.join(folder, "delivery", "manifest.json"))
    return True
