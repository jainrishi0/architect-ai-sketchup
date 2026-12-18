# LEARNINGS: ARCHITECT AI setup (SketchUp extension), FurniMaker, tooling
Written 2026-12-18 from the main ARCHITECT AI chat. Facts only.

## 1. Owner rules
- Match images 100% in real 3D: every form, depth, proportion, material, light. Never project/paste the photo onto the model. Read first with design-reader, spec line by line, compare from same viewpoint, say plainly what differs.
- Work until it matches, then report once. "Change this" = change exactly that, nothing else (memory: change-only-what-asked).
- Check own work several times; get an independent review (reviewer subagent, GPT/Gemini if signed in in browser; never sign in for owner). Score honestly; never claim 10/10 unmeasured.
- Push rule (2026-12-10): push every commit that passed independent review + tests + live check and has nothing known broken. Push to the existing remote branch. Never force-push.
- Commits: no attribution lines. Stage explicit paths only. Never stage room_generator.rb, cosmos.rb, .mcp.json, graphify-out/, engine/ACAD5a5750.tmp, engine/plot.log.
- No pop-up windows: owner uses the PC. Hidden desktop only (A:\SKETCHUP\FurniMaker\review\run_wait.ps1), minimized SketchUp, windowless Blender, no agent polling loops. Never close the owner's own SketchUp windows.
- Downloads go to A: only (A:\SKETCHUP, A:\AUTO CAD, A:\TOOLS, A:\AI_MODELS), never C:. Free assets approved without asking; no sign-in/EULA/paid.
- Never print or ask for API keys. Ask only what cannot be worked out.
- Owner DWG/PDF originals are read-only.
- The "auto cad automation" session owns office photo-match files: office_room.rb, room_generator.rb, photo_match.rb, blender_link*, lib_e.py, curved/, bake_curved.py, textures/, office spec. Do not touch.
- Model: main work on Sonnet 5.5, Opus 5.5 as advisor (settings advisorModel claude-opus-5-5; do not change).
- Spec-kit for feature-sized work (specify init --here --integration claude --script ps --non-interactive if no .specify).
- New always-on tools only after checking their hooks and saying whether they cost tokens every session.
- Owner phrasing to expect: "still not correct", "better still few things missing" = fix the named spots, do not ask for a re-spec.
- Backlog named by owner: LayOut output, texture brush, generation from several photos, AI part splitting, box-drawing tool for the remover in the panel.

## 2. Environment, versions, values
- Repo: C:\Users\RISHI JAIN\Videos\raw & rested\architect-ai-sketchup, branch interior-design-expert-kb.
- Windows 11, shell tools: Git Bash + PowerShell. Node v26.13.0. SketchUp 2026. Claude Code plugin cache under C:\Users\RISHI JAIN\.claude\plugins\cache.
- Pythons: C:\Users\RISHI JAIN\AppData\Local\Programs\Python\Python311 and Python312. `python`/`python3` on PATH may resolve to the Microsoft Store stub (WindowsApps) that prints "Python was not found".
- Engine venv: engine/.venv. FurniMaker venv: A:/SKETCHUP/FurniMaker/venv (torch, SAM, rembg). TRELLIS.2 venv: A:/AI_MODELS/trellis2/.venv. BiRefNet weights: A:/AI_MODELS/trellis2/weights/birefnet. transformers pinned 4.x.
- TokenEconomizer v0.1.0 (microsoft/TokenEconomizer): cloned A:\TOOLS\TokenEconomizer; marketplace add "A:/TOOLS/TokenEconomizer"; `claude plugin install tokeneconomizer@tokeneconomizer --scope user`. Config: microskills=off toolprune=auto loopguard=nudge repomap=off mode=auto. State: C:\Users\RISHI JAIN\.tokeneconomizer\repos\... Hooks (SessionStart, UserPromptSubmit, PostToolUse, PostToolUseFailure, Stop, SessionEnd) all call scripts/te-hook, which fails open with no Python.
- Background-remover pipeline: BiRefNet two-scale (768+1024) max-join; contrast boost on plain backdrops only; fallbacks SAM, rembg, border cut; tidy_alpha; owner-drawn include boxes; add polygons.
- Bench test inputs: A:/SKETCHUP/FurniMaker/test/bench/bench_crop.png (880x300); full photo bedroom_ref.jpg (735x774). Temp/bir/*_m.png are MASKS, not photos.
- Final bench call (output Temp/bir13): --include 0.66 0.15 0.82 0.9 --include 0.14 0.45 0.22 0.92 --add 0.208 0.653 0.673 0.653 0.673 0.670 0.208 0.670 --add 0.549 0.85 0.673 0.85 0.673 1.0 0.640 1.0 0.515 0.89
- Commits this chat: d72fa3a (include box = bounding rectangle), 22d4f58 (add polygons). Pushed, installed in SketchUp 2026. Last full live check 48/48 (before image-to-CAD and remover work).
- Ruby/Python files are LF in the touched set; other files mix CRLF and LF.

## 3. Code map and how to run
- extension/architect_ai/furnimaker/furnimaker_cutout.py: CLI `PICTURE OUT.json [--out-dir] [--crop x0 y0 x1 y1] [--include x0 y0 x1 y1]* [--add x1 y1 x2 y2 x3 y3 ...]*`. Functions: remove_background(photo,out_dir,crop,include,add), include_hull (fills bounding rectangle of the subject pixels inside the box; name kept), add_polygons (ImageDraw.polygon on fractions *(w-1),(h-1), np.maximum; ValueError if <6 values, odd count, or outside 0-1).
- extension/architect_ai/furnimaker.rb: FurniMaker.start_job; include_args; add_args (max 8 polygons, 6-32 numeric values each, 0-1).
- extension/architect_ai/actions.rb: image_remove_background action ends with include_args + add_args.
- extension/architect_ai/commander.rb: catalogue entry + schema ('add' array of arrays of numbers).
- extension/architect_ai/furnimaker/test_cutout_cli.py: tests 4d (rectangle fill), 4e (add_polygons). Run with the FurniMaker venv python.
- engine/architect_engine/image_to_cad.py, engine/tests/test_image_to_cad.py: image-to-CAD v1.
- Tests/checks: `ruby -c` on the three .rb files; test_cutout_cli.py; live check `py -3.12 tools/drawings_runtime_check.py` on a hidden desktop.
- Install: `python tools/build_rbz.py --install` (load-checks the extension in SketchUp).
- Graph: graphify-out/graph.json exists; run `graphify query "<q>"` before grep; `graphify update .` after code edits.

## 4. Traps that cost time, and fixes
- Include box with no kept pixels does nothing (rail and mesh tray invisible): use --add polygon.
- Convex hull include made diagonal, hull-shaped tables and curved legs: switched to bounding rectangle, add a second box for the second leg.
- Re-running on a mask file gives white-on-black garbage: always use the real photo crop.
- PermissionError writing a .py mid-patch: transient lock; use idempotent patch with retries (5).
- Patch scripts must keep each file's line endings (CRLF vs LF).
- SendUserFile in parallel with a Bash call is rejected ("another call in this response was changed"): send it alone.
- Git push prints "update_ref failed for refs/remotes/origin/..." cosmetically; confirm with `git ls-remote`.
- impeccable hook flags 26 old issues in ui/panel.html; predate the work; leave.
- No apostrophes in single-quoted Ruby edited via sed (memory: never-ship-unloadable-extension).
- Hook failures seen in a CLI session started in C:\Windows\System32:
  - "SyntaxError: missing ) after argument list": ECC plugin hooks use `node -e` with `.replace(/\\\\\\\\/g,'/')`; backslashes collapse in some shells. Fixed in cache by replacing with `.split(String.fromCharCode(92)).join('/')` (27 hooks, C:\Users\RISHI JAIN\.claude\plugins\cache\ecc\ecc\2.2.3\hooks\hooks.json; backup *.bak-hookfix). A plugin update overwrites it.
  - "Python was not found": bare `python` in settings.json statusLine (context-monitor.py) and interior-studio-ai hooks.json (auto_context.py). Changed both to the full Python312 path (backups *.bak-hookfix). Memory note python3-store-stub covers python3 (a python3.exe copy in Python311).
- Starting `claude` in System32 makes TokenEconomizer learn "System32" as the repo: start in the project folder. The folder-trust prompt cannot be answered by an agent.
- TokenEconomizer hooks start only in a NEW session; run `/tokeneconomizer:toolprune refresh-catalog` once per machine and after Claude Code updates (not yet run).

## 5. QC lessons
- Checked by eye on the bench: legs, metal table, rail and tray present. Still imperfect: tray outline is a rough triangle (own estimate); dark area above the rail between the legs empty (owner not yet asked/answered); possible thin carpet strip right of the right leg.
- Include boxes and add polygons are hand-drawn per photo; mirror and metal panels are not auto-detected. Say so; do not claim generic.
- Not done: independent review of the include/add changes; live hidden-SketchUp rerun after the two-scale, include and add changes.
- Owner reports mistakes in the picture: ask for the spot or fix the named items, then show the cut-out next to the photo.
- Hook-fix check: ECC Stop command extracted and run under bash exit 0; all three edited JSON files parse; Python312 runs. Not re-run in a fresh CLI session.

## 6. One-pass recipe
1. Graphify query; read only located lines. Spec-kit only for feature-sized work.
2. Edit with line endings preserved; stage explicit paths.
3. Run: ruby -c on .rb, test_cutout_cli.py (FurniMaker venv), then `python tools/build_rbz.py --install`, then live check on hidden desktop.
4. Cut-out job: photo crop in, view result vs photo; add --include boxes for parts nothing detected touches (panels, legs to floor), --add polygons for thin rails or mesh nothing was kept of.
5. Independent reviewer on the diff, fix, rescore. Push only if review + tests + live check pass.
6. Report once: measured result, what still differs.
7. Environment hygiene: use full Python path in any hook/command; start Claude in the project folder; after plugin updates re-check hooks.json for the two hook fixes.
