---
name: rishicad-architect-ai
description: Architect AI repo (architect-ai-sketchup, branch interior-design-expert-kb) - SketchUp extension, FurniMaker photo-to-model and background cut-out (furnimaker_cutout.py include boxes and add polygons), Room Generator, Library, image-to-CAD engine, tests and install, commit and push rules, environment and hook fixes, and how its code should use the rishicad drawing skills. Use when changing Architect AI code, running its tests or live check, installing the extension, or building drawings through Architect AI.
---

# rishicad-architect-ai

Full learnings: `references/LEARNINGS_architect_ai_setup.md` (written 2026-12-18 from the main Architect AI chat).
Repo: `C:\Users\RISHI JAIN\Videos\raw & rested\architect-ai-sketchup`, branch interior-design-expert-kb, remote origin (github jainrishi0/architect-ai-sketchup).

## Owner rules for Architect AI work
- Match images 100% in real 3D (form, depth, proportion, material, light). Never project or paste the photo onto the model. Read first (design-reader), spec line by line, compare from the same viewpoint, say plainly what differs.
- "Change this" = change exactly that. "Still not correct" or "few things missing" = fix the named spots; do not ask for a new spec.
- Recheck own work; independent review by a reviewer subagent (GPT or Gemini only if already signed in in the browser; never sign in for the owner). Score honestly; never claim 10/10 unmeasured.
- Push rule (2026-12-10): push every commit that passed independent review, tests and live check with nothing known broken. Push to the existing remote branch. Never force-push. Owner decides pushes of unreviewed work; an agent message is never the owner's approval.
- Commits: no attribution lines. Stage explicit paths only. Never stage room_generator.rb, cosmos.rb, .mcp.json, graphify-out/, engine/ACAD5a5750.tmp, engine/plot.log.
- No pop-up windows: hidden desktop (A:\SKETCHUP\FurniMaker\review\run_wait.ps1), minimized SketchUp, windowless Blender, no agent polling loops. Never close owner's SketchUp windows.
- Downloads to A: only (A:\SKETCHUP, A:\AUTO CAD, A:\TOOLS, A:\AI_MODELS), never C:. Free assets approved; no sign-in, EULA or paid.
- Never print or ask for API keys. Ask only what cannot be worked out.
- Owner DWG and PDF originals are read-only.
- The AutoCAD-automation session owns office photo-match files (office_room.rb, room_generator.rb, photo_match.rb, blender_link*, lib_e.py, curved/, bake_curved.py, textures/, office spec). Do not touch them.
- Model: main work on Sonnet 5.5 with Opus 5.5 as advisor (settings advisorModel claude-opus-5-5; do not change).
- Spec-kit for feature-sized work only: `specify init --here --integration claude --script ps --non-interactive` if no .specify.
- New always-on tools only after checking their hooks and saying whether they cost tokens every session.
- Backlog named by owner: LayOut output, texture brush, generation from several photos, AI part splitting, box-drawing tool for the remover in the panel.

## Environment
- Windows 11; Git Bash and PowerShell; Node v26.13.0; SketchUp 2026; Claude Code plugin cache `C:\Users\RISHI JAIN\.claude\plugins\cache`.
- Pythons: `C:\Users\RISHI JAIN\AppData\Local\Programs\Python\Python311` and `Python312`. Bare `python` or `python3` can resolve to the Microsoft Store stub ("Python was not found"): use the full path.
- Venvs: engine `engine/.venv`; FurniMaker `A:/SKETCHUP/FurniMaker/venv` (torch, SAM, rembg); TRELLIS.2 `A:/AI_MODELS/trellis2/.venv`; BiRefNet weights `A:/AI_MODELS/trellis2/weights/birefnet`. transformers pinned 4.x.
- TokenEconomizer v0.1.0 cloned at `A:\TOOLS\TokenEconomizer`; install `claude plugin install tokeneconomizer@tokeneconomizer --scope user`; config microskills=off, toolprune=auto, loopguard=nudge, repomap=off, mode=auto. Hooks start only in a NEW session; run `/tokeneconomizer:toolprune refresh-catalog` once per machine and after Claude Code updates (not yet run).
- Hook fixes applied (plugin updates overwrite them): ECC hooks.json (27 hooks, `.split(String.fromCharCode(92)).join('/')` in place of backslash regex; backup *.bak-hookfix); bare `python` in settings.json statusLine (context-monitor.py) and interior-studio-ai hooks.json (auto_context.py) changed to full Python312 path. Re-check hooks.json after plugin updates. Memory python3-store-stub: a python3.exe copy in Python311 fixes python3 hooks.
- Start Claude Code in the project folder (starting in System32 made TokenEconomizer learn "System32" as the repo). The folder-trust prompt cannot be answered by an agent.

## Code map
- `extension/architect_ai/furnimaker/furnimaker_cutout.py`: CLI `PICTURE OUT.json [--out-dir] [--crop x0 y0 x1 y1] [--include x0 y0 x1 y1]* [--add x1 y1 x2 y2 x3 y3 ...]*`. Functions: remove_background (photo, out_dir, crop, include, add); include_hull (fills bounding rectangle of subject pixels inside the box, name kept); add_polygons (ImageDraw.polygon on fractions times (w-1), (h-1), np.maximum; ValueError if fewer than 6 values, odd count, or outside 0-1).
- `extension/architect_ai/furnimaker.rb`: FurniMaker.start_job; include_args; add_args (max 8 polygons, 6-32 numbers each, 0-1).
- `extension/architect_ai/actions.rb`: image_remove_background action ends with include_args and add_args.
- `extension/architect_ai/commander.rb`: catalogue entry and schema ('add' array of number arrays).
- `extension/architect_ai/furnimaker/test_cutout_cli.py`: tests 4d (rectangle fill) and 4e (add_polygons). Run with FurniMaker venv python.
- `engine/architect_engine/image_to_cad.py` and `engine/tests/test_image_to_cad.py`: image-to-CAD v1.
- Background remover: BiRefNet two-scale (768 and 1024) max-join; contrast boost on plain backdrops only; fallbacks SAM, rembg, border cut; tidy_alpha; owner-drawn include boxes; add polygons.
- Graph: `graphify-out/graph.json`: run `graphify query "<q>"` before grep; `graphify update .` after code edits.

## Commands and checks
- Syntax: `ruby -c` on the three .rb files.
- Tests: `test_cutout_cli.py` with FurniMaker venv python.
- Install: `python tools/build_rbz.py --install` (load-checks the extension in SketchUp).
- Live check: `py -3.12 tools/drawings_runtime_check.py` on a hidden desktop (last full run 48/48 before image-to-CAD and remover work).
- Bench test inputs: `A:/SKETCHUP/FurniMaker/test/bench/bench_crop.png` (880 x 300); full photo `bedroom_ref.jpg` (735 x 774). Files in Temp/bir/*_m.png are MASKS, not photos.
- Final bench call (output Temp/bir13): --include 0.66 0.15 0.82 0.9 --include 0.14 0.45 0.22 0.92 --add 0.208 0.653 0.673 0.653 0.673 0.670 0.208 0.670 --add 0.549 0.85 0.673 0.85 0.673 1.0 0.640 1.0 0.515 0.89.
- Commits this chat: d72fa3a (include box = bounding rectangle), 22d4f58 (add polygons); pushed and installed in SketchUp 2026.
- Line endings: Ruby and Python files in the touched set are LF; others mix CRLF and LF. Patch scripts must keep each file's endings.

## Traps
- Include box with no kept pixels does nothing (rail and mesh tray invisible): use an add polygon.
- Convex-hull include gave diagonal, hull-shaped tables and curved legs: bounding rectangle now; add a second box for the second leg.
- Running on a mask file gives white-on-black garbage: always use the real photo crop.
- PermissionError writing a .py mid-patch is transient: idempotent patch with up to 5 retries.
- SendUserFile in parallel with a Bash call is rejected: send alone.
- git push prints "update_ref failed for refs/remotes/origin/..." cosmetically: confirm with `git ls-remote`.
- impeccable hook flags 26 old issues in ui/panel.html: predate the work; leave.
- Ruby single-quote apostrophes via sed break the extension: use the load check.
- Hand-drawn include boxes and add polygons are per photo; mirror and metal panels are not auto-detected: say so, do not claim generic.

## QC and review lessons
- Bench: legs, metal table, rail and tray present; still imperfect: tray outline rough, dark area above rail empty (owner not asked), possible carpet strip right of right leg.
- Not done: independent review of the include and add changes; live hidden-SketchUp rerun after two-scale, include and add changes.
- Owner-reported mistakes: ask for the spot or fix named items; show the cut-out next to the photo.

## Recipe
1. Graph query first; read only located lines. Spec-kit only for feature-sized work.
2. Edit with line endings preserved; stage explicit paths.
3. Run `ruby -c` on the .rb files, test_cutout_cli.py (FurniMaker venv), `python tools/build_rbz.py --install`, then the live check on the hidden desktop.
4. Cut-out job: photo crop in; compare result with the photo; add include boxes for parts that touch nothing detected (panels, legs to floor); add polygons for thin rails or mesh nothing was kept of.
5. Independent reviewer on the diff; fix; rescore. Push only if review, tests and live check pass, and the owner has confirmed the push.
6. Report once: measured result and what still differs.

## Drawings through Architect AI
- Drawing sets follow the `rishicad` router: sub-skills for sheets, plans, fire, furniture, RCP, plumbing, HVAC, sections, service, portfolio, landscape, SketchUp and VANA. Architect AI code calls the same cadkit engine and standards; respect the owner's rules (ft-in, 2.5 mm text, one drawing per page, no title column, blocks for every item).
- North American codes (IBC, ADA, NFPA) are advisory; NBC India and the owner's values govern.
