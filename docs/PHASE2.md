# Phase 2 — Reliable bridge: jobs, cancellation, progress, engine health

## Problems in Phase 1
- Every engine call is a single request; a slow call (CAD analysis, AI, rendering in later phases) would hold
  the panel with no progress and no way to cancel.
- Nobody owns the engine process: the launcher starts it hidden, and if it crashes nothing restarts it.
- Unexpected engine exceptions return an HTML 500 page, shown to the user as "engine not reachable".
- A result arriving after the user switched models would be built into the wrong model.

## Design

```
Panel (JS)  ──action──►  Actions (Ruby)  ──Jobs.run(kind, params)──►  Engine /v1/jobs  ──► JobManager
   ▲  progress %, Cancel       │                    polls every 0.25 s       │        thread pool (2 workers)
   └──── Panel.job_update ◄────┘◄──── done(ok, result) on SketchUp's main thread      cooperative cancel
                                        └─► Builder.apply: one undo step, rollback on error
Engine supervisor (Ruby): health check every 5 s → online / starting / offline / failed
   → starts the engine if it is not running, restarts it after a crash (max 3 tries), stops it on quit
     only if it started it. Writes engine output to %LOCALAPPDATA%\ArchitectAI\engine.log.
```

Engine
- `POST /v1/jobs {kind, params}` → `202 {job}`; `GET /v1/jobs/<id>`; `POST /v1/jobs/<id>/cancel`.
- Job: `id, kind, status (queued|running|done|failed|cancelled), progress 0–1, message, result, error`.
- Kinds: `architecture.room`, `interior.layout`, `furniture.item`, `boq` (same validated handlers as Phase 1).
  `test.slow` exists only when `ARCHITECT_ENGINE_TEST=1` (used to test progress and cancel).
- Handlers call `job.report(progress, message)`; it raises `Cancelled` when cancel was requested.
- `/health` adds `pid`, `uptime_s`, running/queued job counts. Unexpected errors return JSON 500.
- Phase 1 direct routes stay (compatibility).

Extension
- `Jobs` client: never blocks (HTTP + timers), tolerates 3 failed polls (engine restart), 10 min limit,
  cancel discards the result locally even if the engine already finished.
- Results are applied only if the same model is still active and the target room still exists.
- Geometry stays one `start_operation … commit_operation` per action; any error aborts it.
- Panel footer: job label, % bar, message, Cancel; engine state pill (online / starting / offline / failed).
- Not in Phase 2: splitting a single geometry apply across timer ticks (an operation left open across
  ticks is unsafe if the user edits meanwhile). Current builds are small; revisit with Phase 5 geometry.

## Tests (must pass inside SketchUp 2026, two fresh launches)
All 19 Phase 1 checks, plus:
1. Supervisor started the engine itself (runner stops any running engine first).
2. Slow job reports increasing progress while SketchUp timers keep ticking (UI not frozen).
3. Cancel: job ends as cancelled on the engine, no geometry added.
4. Crash recovery: engine process killed → supervisor restarts it → new pid online.
5. Deleted target: furnishing a room that was erased during the job is refused, model unchanged.
(Model-switch discard is not tested in SketchUp: switching models mid-test would raise a save prompt.)
Engine unit tests: job lifecycle, validation failure, cancel, unknown kind, JSON 500, health fields.
