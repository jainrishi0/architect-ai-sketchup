# RISHICAD KNOWLEDGE (portable, self-contained)

Generated 2026-12-18 from the rishicad skill set. Skills: rishicad, rishicad-amara, rishicad-architect-ai, rishicad-aurelia, rishicad-fire-life-safety, rishicad-furniture-flooring, rishicad-furniture-working-drawings, rishicad-hemmerle, rishicad-hvac-kitchen, rishicad-landscape, rishicad-plans-area-zoning, rishicad-plumbing-water, rishicad-portfolio, rishicad-rcp-lighting-electrical, rishicad-residential-interiors, rishicad-sections-iso, rishicad-service-workflow, rishicad-sheet-pipeline, rishicad-sketchup-3d, rishicad-vana. Start with rishicad (router).

## SKILL: rishicad

# rishicad - router and owner rules

Start here for any owner CAD set. Pick the sub-skill below, then follow its recipe.
Detail lives in each sub-skill's `references/` folder (the full learnings files). Read a reference only for the lines you need.

## Sub-skills (what to use for what)

| Need | Skill |
|---|---|
| Build, combine, crop, zip and send sheets; AutoCAD run rules; messaging | rishicad-sheet-pipeline |
| Area schedule, dimension chains, zoning, adjacency, flows | rishicad-plans-area-zoning |
| Fire, exit, travel distance, occupancy, extinguishers | rishicad-fire-life-safety |
| Furniture plan, clearances, flooring and finish details | rishicad-furniture-flooring |
| Furniture working drawings (joinery, gas springs, bracket stress) | rishicad-furniture-working-drawings |
| Reflected ceiling, lighting, lux, electrical, DB, raceway | rishicad-rcp-lighting-electrical |
| Plumbing colours, falls, traps, pond | rishicad-plumbing-water |
| HVAC (VRV, FCU, ducts), kitchen equipment | rishicad-hvac-kitchen |
| Section pages, sectional elevations, isometric | rishicad-sections-iso |
| Service route analysis, waiter/guest flow sheets | rishicad-service-workflow |
| Portfolio A3 and Canva split, JPG/PDF delivery | rishicad-portfolio |
| SketchUp / 3D model from owner plans and photos (general method) | rishicad-sketchup-3d |
| Hemmerle exhibition stall (v1-v15, 72 in aisles, render settings) | rishicad-hemmerle |
| Garden, pool, pond, fountain, waterfall sets (sections, levels, services, planting) | rishicad-landscape |
| Architect AI repo: FurniMaker, cut-out, extension install, push rules | rishicad-architect-ai |
| VANA restaurant (all fixed values, sheet list, open items) | rishicad-vana |
| Aurelia garden and portfolio conventions | rishicad-aurelia |
| Amara presentation conventions | rishicad-amara |
| Kuch Bhi / 3BHK residential interiors and locked sheets | rishicad-residential-interiors |
| Low-level CAD engine (cadkit API, blocks, QC) | cad-drafting (existing skill; do not duplicate) |

## Owner rules (apply to every set)

1. Technically correct first. The reference look (Aurelia / owner PDFs) sets detail level; it never excuses skipped engineering. Every value and code check must be right.
2. Save tokens, work fast. One build per sheet. Edit only the sheets a change touches. No review rounds unless asked. Batch edits.
3. Heights (VANA values; confirm per project): slab soffit 25'-0" AFFL; GRG vault +22'-0" at walls, +24'-0" at tree; cove bulkhead 4'-6" x 2'-0", underside +8'-0"; pod canopy rim 7'-6", crown 8'-0" above pod floor, flagged "verify vs NBC Part 3 (authority)".
4. Pods: renumber to the isometric (P1->1, P6->2, P2->3, P3->4, P5->5, P4->6) everywhere.
5. Human figure: a 6'-0" owner figure in every section, elevation and isometric (solid-filled casual_people blocks).
6. One drawing per page. Legends list only symbols drawn on that page. At most about 5 one-line notes per page. No paragraphs, no commentary tables, no % charts.
7. Plans fill the page. Whole-site plans at 1:60 (1:50 does not fit A1 width of 811 mm). Text minimum 2.5 mm on the plot; legend swatches at least 8 x 5 mm; view titles 5 mm.
8. No title column, no sheet number, no revision block on sheets. Border only, layout centred (frame shifted TB_SHIFT = 41 mm). Portfolio pages show the inner drawing area only.
9. Units: ft-in in text (with mm or m in brackets where stated), mm for construction build-ups. Area written "SQ FT".
10. Walls: 230 mm external, 150 mm internal (115 fallback on tight plots). Keep walls, doors and windows fixed; never add pocket doors to fix a plan.
11. Every CAD item is a block (no loose rects or circles). Curves are true arcs, bulges or splines, never chords. DWG must stay editable (no image-as-hatch, no pictures in DWG).
12. Doors swing inward; the open leaf rests flat on a wall. Vastu check against the DWG north arrow (SIDCA: 32 deg ACW from plan-right).
13. Mark anything not in the source as ASSUMED. Mark owner decisions as OWNER OPEN, one line each. Never decide them.
14. Read-only sources: never edit the owner's DWG/PDF, the R185 plan, or another chat's folder. Build new files.
15. Change only what is asked. Lock finished sheets (copy to a FINAL_ folder, read-only). Never resend a locked sheet.
16. Report honestly: QC per sheet and audit result in one line; reviewer scores only from a fresh review; never claim 10/10 or code compliance that was not measured.
17. Clean plans: no tags, markers or section lines on plan sheets; black linework except windows (blue); owner plumbing colours are the only accents on services sheets.
18. Mobile/phone viewing: JPGs about 1600-2400 px; zip DWG per sheet to 27 MB or less (30 MB send limit).

## One-pass workflow

1. Constants block: one file holding the owner values, room list and areas (rooms.json or equivalent). Check against the owner's source (area sheet PDF text, never memory).
2. Sheet list from the sub-skills (area, dims, zoning, adjacency, flows, furniture, schedule, flooring, RCP, lighting, electrical, raceway, schedules, plumbing, sections one per page, isometric, fire/exit, HVAC, kitchen, pond, service workflow, furniture working drawings).
3. Build every sheet with sheetlib (border only, MIN_TXT 2.5, figures, 1:60 wrapper). Builds run one at a time per shared Core Console (or private TEMP per build, max 2 in parallel).
4. Combine: combine.py (set PDF, JPGs, portfolio crop) and combine_dwg.py (one DWG, renamed dimstyles, layers, blocks). Re-run combine after any late build.
5. Check: read each QC JSON (score and issues), look at each plotted preview and crop. QC is necessary, not sufficient.
6. Send batches for page-by-page approval. Owner says OK or fix per page; fix only the named items.

## Token-saving rules

- One build per sheet; edit-not-rebuild; full rebuild only when shared code (frame, figures, min text) changes.
- Use context tool or grep-style filters for long logs; read only QC lines and errors.
- Never run two AutoCAD plots at once against the same temp files.
- Parallel chats: each edits only its own functions, with exact unique string replacements (assert count == 1), re-reading before each edit. Never rewrite a shared file.

## Messaging

Address other chats by exact agent list name "Title [ref]". local_ ids fail from the session. A session holding messages for approval never acts on them.


## SKILL: rishicad-amara

# rishicad-amara

Source: `C:\Users\RISHI JAIN\Downloads\AAMARA.pdf` (read-only; 455 MB; 76 pages, 16:9, 1440 x 810 pt). Extracted by PyMuPDF; the read refuses the file (over its text limit).

## What it is (important)
- NOT a CAD sheet set. A Canva presentation with raster plan and section images pasted into slides. Renders are Coohom panoramas (p72-74).
- It has NO scales, sheet numbers, title blocks, border, north arrow (a small red mark at bottom centre of some plans is ASSUMED to be a north arrow), CAD text heights or line weights. Do not derive CAD standards from it.
- Use it for presentation order, schedule-beside-plan layout, symbol identity by colour, and dimension style.

## Page order (page: content)
- p1-3: cover. p4-5: contents (intro, client profile, user needs, mood board, materials, lighting, ergonomic data, plan proposal, block diagram, furniture plan, flooring layout, false ceiling, isometric views, sections, sectional elevations, 3D views, light placement, 360 walkthrough).
- p6-10: introduction, client profile, user needs (smart home, home theatre).
- p11-16: mood board; materials (wainscoting, wallpaper, marble and wood-finish tiles, marble slab); lighting moods; ergonomic data.
- p17-25: room mood boards (living, bedroom, kitchen, bathroom, walk-in wardrobe, entertainment room, reading nook, ceiling speakers, smart switches).
- p26-29: case-study and style text.
- p30: PLAN PROPOSAL: furnished-area list per room (ft2) and unfurnished black-line plan with dims.
- p31: BLOCK DIAGRAM: colour-zoned room blocks, no dims.
- p32: FURNITURE PLAN: line plan with furniture beside a coloured render plan with dims and room areas.
- p33: FLOORING LAYOUT: grid-line tile plan beside colour plan; tile schedule at right.
- p34: FALSE CEILING: hatched ceiling plan (grey zones) with schedule at right.
- p35: LIGHT PLACEMENTS: reflected ceiling plan with light symbols; lighting schedule at right (8 types).
- p36-38: isometric views (living room, bedroom, kitchen), thin line art, cube-corner walls, no dims.
- p39-40: SECTIONS: elevation-type sections (living side with shower, wardrobe, recliner, herringbone wall, sofa; bedroom, dining and kitchen with pendant, chandelier, fan). Chained dims with same overall span on both.
- p41: sectional elevations title (photos only).
- p42-70: room sets of renders and photos. p71-74: 360 walkthrough links. p75-76: thank you and contact (details not repeated here).

## Conventions visible in the deck
- Plans: room walls solid dark fills, heavier external walls; door swings thin arcs; windows and openings blue lines; room labels centred with area below ("Area: 60.03 ft2").
- Furniture: thin black line-art furniture; red door-swing arcs on p32 look like a highlight, not a standard.
- Block diagram: flat tinted purple blocks, sans-serif caps labels.
- Flooring: tile grid lines on grey plan; tile sizes in mm: GVT 600 x 1200, GVT 600 x 600, GVT matte 200 x 1200. Schedule columns: SR NO, TILE COLOUR (swatch), TYPE, SIZE IN MM.
- False ceiling: dark grey fill for drop 16 in; diagonal hatch for second level (6 in); lattice hatch for third zone (16 in). Schedule columns: SR NO, swatch, TYPE (gypsum), LEVEL FOR ROOF in inches (meaning of "level for roof" ASSUMED).
- Lighting symbols by colour (legend is the schedule table beside the plan: SR NO, SYMBOL, NO OF LIGHTS / TYPE, LIGHT, WATTS, COLOUR): red filled dot = downlight 16 W neutral white; purple filled dot = COB 8 W neutral and COB 3 W warm; dashed pink line = cove 120 LED/m warm; double blue line = linear magnetic strip 6 W neutral; green rectangle = chandelier 120 W warm; green filled dot = hanging light 12 W warm; pink double dash = profile light 12 W/m neutral; dashed grey = ceiling soffit boundaries. Light counts per type: 18, 4, 6, 5, 4, 1, 2, 5.
- Sections: dark line-art elevations; walls with light stipple; teal or blue dimension strings and height chains on left and bottom; lights in orange (p40); shower glass hatched blue (p39).
- Renders: photoreal, with white dimension text overlaid on some.
- Dimension style: feet and inches, decimal inches to 3 places on exported plans (a converted-drawing sign, ASSUMED).
- Titles: 30 pt Playfair Bold on plan slides; 128.8 pt on section slides; tables 10 pt CanvaSans.

## How to use it
- Portfolio and presentation order for a client book: Brief and Client, mood and materials, lighting, ergonomics, plan proposal, block diagram, furniture, flooring, ceiling, light placement with schedule beside plan, isometrics, sections, renders, walkthrough. Use with `rishicad-portfolio`.
- Do not claim Amara drawings contain CAD conventions. Work CAD sheets to the VANA and Aurelia standards.
- Gaps: no DWG or DXF, no layers, no sheet numbers, no scales; no electrical beyond lights (no DB, raceway, switches, plumbing, drainage, HVAC); no section cut symbols; p42-70 renders and p11-29 mood text not studied in detail.


## SKILL: rishicad-architect-ai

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
- file send in parallel with a Bash call is rejected: send alone.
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

### rishicad-architect-ai/references/LEARNINGS_architect_ai_setup.md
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
- file send in parallel with a Bash call is rejected ("another call in this response was changed"): send it alone.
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


## SKILL: rishicad-aurelia

# rishicad-aurelia

"Aurelia method" = the owner's level of detail. It sets the look and detail level; it never excuses skipped engineering.

## Where things are
- Reference PDFs: `A:\AUTO CAD\projects\aurelia_ref\pdf1\model.pdf` (ws1 model) and `aurelia_ref\pdf2\model.pdf` (ws2 model). Each is ONE A1 landscape page (841 x 594 mm) that is a composite strip of model-space frames, not a sheet set.
- Reference analysis: `aurelia_ref\analysis\AURELIA_DRAWING_METHOD.md`; layer summaries `layers_ws1.json`, `layers_ws2.json`.
- `A:\AUTO CAD\projects\hvac_studio\ref_aurelia_workspace\` holds src.dwg/src.dxf, crop PNG/PKL, run.scr and log.txt (the AutoCAD run failed: "bad argument type: VLA-OBJECT nil"). It is NOT the PDF folder.
- Aurelia garden (our generated output, NOT the reference): `A:\AUTO CAD\projects\aurelia_garden\` (LG-01, LG-02, LG-02A generators, previews, PORTFOLIO_FINAL_2026-12-15).
- Aurelia 3D garden: see `rishicad-sketchup-3d` (landscape method).

## Reference structure (by frame; ASSUMED names from visual read)
- pdf1 (ws1, 9 frames): R1-1 shell walls and columns only; R1-2 same with red structural grid; R1-3 walls with uppercase room names (FEMALE, MALE, PANTRY CHILL, DIRECTION, PRODUCTION, POST PRODUCTION, INFORMAL MEETING AREA, STUDIO, CONFERENCE, RECEPTION AND WAITING, SCREENING ROOM) and ft-in overall dims (70', 68'-3", 104'-2", 75'-9", 22', 30'-5", 37'-5"); R1-4 red dimension chains and room boxes; R1-5 furniture plan; R1-6 RCP grey tile grid with column dots; R1-7..9 furniture and layout variants.
- pdf2 (ws2, 10 frames F01-F10): F01 shell; F02 walls and partitions with openings; F03 furniture and door swings; F04 as F03 with thicker walls and purple outlines; F05 purple/blue zig-zag over the plan (candidate raceway); F06 full plan with stipple (dotted) zone fills, black thick walls, purple zone outlines, grey hatch on atrium stair and planter, red column dots (flooring); F07 blue circle grid over glazed pod with red dots (candidate RCP/lighting); F08 red lines radiating to one point (candidate looping to DB); F09 heavy red looping curves across the plan (candidate lighting looping); F10 purple and blue outlines, sparse fills (candidate services overlay; plumbing not clearly identified).
- Labels such as "F05 RACEWAY" or "F08 LOOPING TO DB" appear only in indexed prior notes, not in the PDFs: unverified.

## Conventions by system (what the reference supports)
- Lighting: EL-LIGHTING is the only services layer with hatches (430 entities in ws2). Fittings are solid hatches in ACI 5, 18, 251 and true colour 6513766. Zone dots use DOTS hatch ACI 251. Downlights on a regular grid (red dots); blue circles for feature or grid lights (meaning from colour only: ASSUMED).
- Looping (lighting and DB): red overlay on the same base plan. F08 fan-in to one point = home runs to a board (ASSUMED). F09 curved runs = switch-to-fitting (ASSUMED). Curves are splines or arcs, not chords.
- Electrical DB: no DB block or layer named; F08 fan-in is the only evidence (ASSUMED).
- Raceway: F05 zig-zag (ASSUMED). No raceway layer name in layers JSON.
- Plumbing: no plumbing layer in the reference. Purple and blue outlines are candidates (ASSUMED). LG-01 generator uses P-SAN, P-CW, P-PIPE, P-EQPM (`aurelia_garden\lg01_garden.py` lines 278-306).
- Flooring: stipple DOTS hatch per zone (F06); grey hatch on atrium stair and planter; purple outlines mark lounge, deck and wet areas.
- Walls: layer "Wall" (ACI 18; 278 LINE in ws2, 122 in ws1). Recommended 0.18 mm weight is a recommendation, not a reference fact.
- Line weights (raw DXF codes): 35 (0.35 mm) on base-geometry splines and arcs (true colour 9672088); 9 on Edges; 5 on ACI 7 lines; 18 on walls; -3 ByLayer.
- Text: ws1 has one text at 18 mm; ws2 has no text after explode. No body text height is stated.
- Scales: none stated in the reference.
- Layout: no title block, revision table, north arrow or notes column in the reference.
- Watermarks in the reference: layers linecad.com (9,470 entities) and freecads.com (120): purge before sharing. PDF_Geometry is an imported underlay, not owner drawing.
- Reference has no legend. Symbols are colour and shape only.

## Owner standards for Aurelia-type sheets
- Clean plans: no tags, markers or section lines; black except windows; feet and inches.
- Clean section aesthetic (owner FF-01 edit 2026-11-24): no level column, no background, no fittings; bold cut; one notes column; two dimension chains.
- Standards in cadkit (`standards.py`): line weights cut 0.50, cut_light 0.35, profile 0.35, medium 0.25, beyond 0.18, far 0.13, hatch 0.09, text 0.18, dim 0.13, leader 0.13, border 0.70, title 0.35. Text: note 2.5 mm, small 1.8, subtitle 3.5, title 5.0, sheet number 10.0 (ISO 3098). Hatch scales paper-factor based.

## Generated garden sheets (our output; not the reference)
- LG-01 Layout and Sections: A0; plan 1:25; sections A-A and B-B 1:50; details D1-D3 1:10; ft-in; levels from garden FGL. Entities: TEXT 407, MTEXT 31, DIMENSION 50, HATCH 190, CIRCLE 147. QC 10, audit 0/0. Legend at `lg01_garden.py` line 789; table titles 2.6 mm. 7 lighting symbols L1-L7.
- LG-02 Concept 2 Waterfall: A0; plan and elevation 1:25; section C-C 1:20. Plant symbols are AutoCAD blocks PLANT-TREE/PALM/FERN/BROADLEAF/GRASS (cadkit plantsym.py); owner said stick symbols looked cheap. CLEAN=True hides services, lights, catch pits and valve chamber on the plan; schedules kept, titled "ON MEP LAYOUT".
- LG-02A Waterfall Pond Section: ISO A1; section 1:12; details 1:10. QC 10, audit 0/0.
- Owner comments: LG-01 first reviewer score 5.5 (fixes: ft-in dims, service strip, tree sizes, light symbols, clean sections); later rounds plateaued at 8.0. LG-02: "so many mistakes" on first draft; P2 "except waterfall change everything"; P3 asked for 9/10 checked by two AIs; P4 "no vibe, feels weird"; P5 clean sheet; P6 owner finalised ("keep as is"); P9 owner changed arecas to 4'-5" and V1 wall to 15'-0". North elevation heights confirmed (15'-0" total, door 8'-0", CEO window head 8'-0", sill 1'-6"). LG-02A: reviewer 9/10 after 5 rounds (2026-11-27); later strict fresh reviewers 5 to 6.5 (2026-11-28); owner "fix all 4".
- Owner said sofa and chairs in the garden are extra: remove.

## Recipe
1. Name the Aurelia frame or sheet the task matches (reference frames above). Mark frame meanings ASSUMED unless a source states them.
2. For a new Aurelia-level sheet: clean plan rules; legend of drawn symbols only; ft-in; 2.5 mm text; one drawing per page.
3. Before a skill or sheet is based on the reference, do the pass-2 check (per-frame layer and lineweight counts) and read frame crops at full resolution. Not yet done.

### rishicad-aurelia/references/references
# Learnings: the session asked for "Kuch Bhi interiors"

This session (local_3c8ea30f side chat, "auto cad automation" family) did **not** work on Kuch Bhi interiors. It built the **Aurelia Studios Entry Garden landscape portfolio**: a 51-page A3 PDF, photoreal render passes in ChatGPT and Gemini, and the editable Canva version. The facts below are about that work. For Kuch Bhi interiors, see the memories kuch-bhi-master-bedroom-finalized, kuch-bhi-wardrobe-walls-finalized and kuch-bhi-kitchen-dining-p3.

## 1) Owner rules
- Header on every page: "Landscape Design | by Rishi Jain | Faculty: Mrs Hemangini Ma'am · Sem 5". Due 15 Dec 2026.
- "never change other things when told something to change completely focus on the things need to be changed rest lock them"
- Never write "terrace". Use "seating court" or "seating deck".
- Pool: "ITS A 50TH FLLOR IN MUMBAI WITH WORLI SEAALINK VIEW". Put that in the pool prompts and captions.
- "DONT REPEAT ZONING". Show the full office plan at 80% transparency under the garden plans.
- "Remove same looking or repating photos". Delete extra text and white backgrounds. Each section on its own sheet. A3 must be readable.
- Renders: "TELL TO JUST RENDER THEM NOT CHNAGE ANYTHING". Same objects, positions, sizes and camera. Only realism changes.
- ChatGPT and Gemini are approved, including their Download buttons. Never sign in for the owner. Paid tools (Higgsfield, Runway, Kling) need a yes first.
- Lighting: foot, step, pillar, water-lip and wall lights, each named with its wattage. Small fittings are 5 W. The owner deleted 5 circled path lights.
- The owner works by phone over Remote Control and circles screenshots. Keep replies short, share files with file send, and share the PDF before anything else.
- Supplied CAD, DWG and PDF files are read-only sources. Outputs go on A: only.

## 2) Values and standards
- Page: A3 landscape, 1191 x 842 pt, 51 pages. Full PDF is about 124 MB. The share copy is the full PDF rasterised at 120 dpi, JPEG q80, about 16.7 MB.
- Print copies of the AI renders: upscale 3x with LANCZOS, then UnsharpMask(1.2, 55, 2), saved in `print4x\`.
- Gemini clean-up: blur-fill the sparkle watermark, then crop 3% off the right and bottom.
- Canva import limits:
  - `file_upload` in Claude in Chrome takes at most 10 MB per call, and only from allowed folders (not A:). Copy to the scratchpad first.
  - Parts were kept under 9.3 MB and 15 pages each.
- Material board M01-M14 (p41). M02 "sandstone" is an assumption. The M10 door crop shows clear mullioned glass, while the spec says fluted.

## 3) Code map
Root: `A:\AUTO CAD\projects\aurelia_garden\PORTFOLIO_FINAL_2026-12-15\`
- `_build\make_html_v2.py`: writes `_build\portfolio.html` (with `style.css` and `img\`).
  - Pair pages use `AI_ultrareal_2026-12-15\print4x\gpt_6x_*.png`.
  - The AIMAP dict maps views to AI renders.
  - Backups: `make_html_v2_before_boards.py`, `make_html_v2_pre_pass3.py`.
- `_build\print_v2.sh`: headless Chrome `--print-to-pdf --no-pdf-header-footer`, writes `Aurelia_Entry_Garden_Portfolio_v2.pdf`, then renders `previews_v2\page_NN.png` at 110 dpi.
- `_build\make_share.py` / `print_share.sh`: make the rasterised share PDF.
- `_build\img\boards\`: tx_*.jpg, sw_*.jpg, palettes.json, crop_info.json (mood board p6, material board p41).
- `_build\img\divider03.jpg` is gpt_60_hero_dusk. The original is `divider03_pre_gemini.jpg`.
- Renders: `A:\SKETCHUP\projects\aurelia_garden\AI_ultrareal_2026-12-15\`. gpt_60 and gpt_62..66 passed. gpt_61 (landscape day) was rejected and is unused.
- Canva copy: `CANVA_IMPORT\`.
  - `_small.pdf`: images recompressed, text still vector.
  - `Aurelia_Portfolio_partN_pA-B.pdf`: 7 parts.
- Final Canva design: canva.com/design/DAHeEO882Os/edit, titled "Aurelia Entry Garden Portfolio (51 pages)". Parts 2-7 are in Canva Trash.

## 4) Traps and fixes
- ChatGPT failed all 28 attempts on 7 views: it rebuilds the scene. Gemini passed 6 of 7. Use Gemini first.
- Gemini landscape-day (a6) zoomed in, changed the paving and moved the bench. It was rejected and the owner's render was kept. Always do a side-by-side.
- Material board v1 had the wrong gate, bench and door images, plus flat chips and an unreadable #414c25 label. Fixed with real render crops, and text colour chosen by background luminance.
- The rasterised share PDF imports into Canva as pictures only, so it is not editable. Import the vector PDF.
- Recompressing PDF images with pymupdf:
  - Never replace images that have an SMask or alpha channel. Doing so turned 23 pages black or garbled.
  - Skip `x[1]!=0` and `pix.alpha`, and recompress only plain RGB images: thumbnail 2200 px, JPEG q78.
  - Check every page by diffing renders at 20 dpi against the original.
- Canva Create, then Upload, then file-input. The file-input ref only appears about 2-4 s after clicking "Upload", and the ref changes every time, so run find again each time. After an upload, Canva opens the new design itself. Wait about 20 s, then read the design URL from the tab title.
- Canva screenshots time out on the first load. Navigate to /projects or the /edit URL, then wait.
- A second Chrome tab can have a different viewport (1512x805 instead of 1456x825), so coordinate clicks miss. Use `find` refs for "Grid view" and "Select all".
- `computer wait` accepts at most 10 s per action.
- fastsh `ls` does not support `--time-style`. Use PowerShell Get-ChildItem for timestamps.

## 5) QC lessons
- After any image swap, diff each page against the original at low dpi and flag any page with mean diff above 3.
- Render PASS rule: the same objects, positions, sizes, camera and surfaces. Sky, light and small leaf or rock detail may differ. Each check gets a side-by-side, and a failure goes to `_rejected\`.
- The Canva merge was checked in grid view: 51 pages in PDF order, ending with the swimming pool, specs and notes pages.
- Check the share PDF timestamp against the full PDF before sending.

## 6) One-pass recipe: portfolio PDF to an editable Canva design
1. Recompress the vector PDF without touching alpha images, and verify with a page diff (see §4).
2. Split greedily into parts under 9.3 MB and 15 pages or fewer. Copy them to the scratchpad.
3. For each part in Chrome:
   1. Go to canva.com/projects.
   2. Click the "Create a design" ref, then the "Upload" ref.
   3. Wait 3 s, run find "file-input", then call `file_upload`.
   4. Wait 20 s and note the design URL.
4. Merge:
   1. Open the source design and click Grid view, then Select all, then Ctrl+C.
   2. In the master tab (part 1, grid view), click the last page and press Ctrl+V.
   3. Wait 10 s, scroll, and check the page count. Repeat for each part.
5. Rename the master. Move the parts to Trash only after the owner says yes. Close the tabs.
6. Send the owner the edit link. Only they can open it; sharing is through Canva's Share button.


## SKILL: rishicad-fire-life-safety

# rishicad-fire-life-safety

Full learnings: `references/LEARNINGS_fire_area_dims.md` (NBC values, VP3-12 results, traps, QC lessons).

## Rules
- Plan is frozen. Never move structure, walls or doors. Code failures whose cure needs a plan change are drawn as FAIL* with the proposed cure in a table; the cure is never drawn.
- Owner-open: D15 width, bridge and gardener gate widths, pond barrier, pond depth (3'-3" on VP3-02/06 vs 2'-0" on VP3-14), step-free route, covers 99 vs 100, north arrow, hood height.
- Mark design-practice numbers as "design practice" or ASSUMED, never as NBC. Reviewers caught citations of NBC for owner values.
- Units: `3'-0" (914)` form; metres to 2 decimals.

## NBC 2016 Part 4 values used (verified from PDF)
- Occupancy: restaurant = Group D, assembly, sub-division D-4 (under 300 persons). Not "Group A". Single storey, under 10 m.
- Table 7 row for D-1 to D-5, under 10 m, 300 persons or less: extinguisher R; first-aid hose reel R; down-comer R; MOEFA R; wet riser NR; yard hydrant NR; automatic detection NR; terrace tank 20,000 L; pump 450 L/min; sprinkler R, but Note 4 limits it to basements over 200 m2 (none here; CFO to confirm).
- Table 1 is fire-resistance ratings: do not cite it for occupancy.
- Table 3: dining 1.80 m2/person. Kitchen has no row: BOH 10 m2/person, ASSUMED.
- Table 4: 6.5 mm per person, rounded up.
- Table 5: travel distance 30 m (98'-5").
- 4.4.2.4.1: exit door 1000 mm minimum; assembly exit door 2000 mm.
- 6.2.2: a room over 45 persons needs two doorways.
- 3.4.7: emergency light on within 5 s, lasting 90 min; no point more than 30 m from an exit sign (3.4.7.4).
- 4.7.3 / 4.7.4: LPG manifold detached and ventilated, away from intakes, exhausts and windows. Annex G covers hood suppression.
- Design practice (not NBC): exit separation at least half the plate diagonal; extinguisher within 15 m (ASSUMED); AP area 0.5 m2/person (ASSUMED); LPG cage 3 m or more from exits (ASSUMED; PESO / IS 6044 to confirm).
- Clear width = leaf width minus 50 mm (stops and hinge side, ASSUMED). Check door capacity on clear width.

## Loads and results (VANA R185)
- FOH 161 (area basis) + BOH 15 = 176 design load. Interim with hall capped at 45 persons: 166. Event case (walkway loaded, +93): 269, still D-4.
- Groups: D03 115; D15 46; BOH split D01 3 / D05 4 / D02 8.
- Assembly points: AP-1 = 115 + 7 = 122; AP-2 = 46 + 8 = 54; interim AP-1* 158 + AP-2* 8 = 166. AP-3 (pods 5-6, 15 persons) is part of the D15 group.
- Travel: FOH worst 72'-3" (22.01 m) to D15, then to open ground via gate 100'-6" (30.63 m) = FAIL*. BOH worst 33'-5" (10.19 m). D15 to gate 28'-3". Assisted route pods 1-4 to D03 116'-10" (35.61 m) = FAIL*. Hose reach 21.4 m.
- Fail items: D15 and gate; bridge; guest exits and hall (one compliant exit; hall capped at 45); D15 group discharge; D15 route length (cure: release gate in east boundary to AP-3); D02 garbage exit 915 (cure by schedule: 3'-5" leaf, no plan change); assisted route; pond edge; covers (OWNER OPEN).
- North arrow points plan-RIGHT: plan-left = south (road side, AP-1); plan-top = west (service lane, LPG, DG); plan-right = north (garden, D15, AP-2).

## Drawing rules (VP3-12)
- Red only on FAIL tags, leaders and table cells. Routes charcoal dashed. Assembly points olive. Palette muted.
- Walk routing: grid Dijkstra with the pond excluded and bridge and decks walkable; worst paths heavy with start dot; route tree dashed; arrows at exits.
- Emergency lights and exit signs read from the VP3-07 DXF (S07-EML, S07-EXIT inside PLAN_BOX only). Counts change when VP3-07 is rebuilt: re-read, do not hard-code.
- Labels: `_S12Kit.tag` rejects spots on wall pochE, planting, drawn routes, labels and walls. Clamp h = max(h, MIN_TXT) wherever label boxes are sized.
- Legend in 4 columns at 5.5 mm pitch; tables through `_s12_table` at MIN_TXT in the band.
- Zero-length A-FURN / A-EQPM lines: delete right after K.base.
- Every new layer needs K.layer(d, name, 7, lw), including leader and IDEN layers.
- sheetlib STYLE makes F- layers red: override per sheet by wrapping apply_style; never edit sheetlib.

## Recipe
1. Read the coordinator brief and shared values (covers from VP3-05; doors from VP3-02; pond from VP3-14; lighting from VP3-07; FCU and hood from VP3-13).
2. Build VP3-12 with 1:60 wrapper (`K.S, K.X0, K.Y0 = 60, 394, -32500`): base; delete degenerate lines; declare layers; exits from door blocks with VP3-02 widths; walk grid and paths; devices; LPG, separation, tank, DG, APs; FAIL tags; legend; tables; labels last.
3. Run `run.py 12` (3-7 min). Read QC line `VP3-xx QC n {...} | AUDIT [..] | DWG True PDF True`.
4. Reviews: a fire consultant reviewer (NBC Part 4), a restaurant reviewer, and a drafting reviewer, each on the PNG. Scores plateau near 8.3-9.3 until owner decisions (D15, bridge, pond, covers) close. Report that honestly.

### rishicad-fire-life-safety/references/LEARNINGS_fire_area_dims.md
# Learnings: VP3-01 area, VP3-02 / 02A dimensions, VP3-12 fire + exit (VANA Plan 3, R185)

Written 18 Dec 2026 by the VP3-12 fire chat. Facts only.

## 1. Owner rules and preferences

### Plan is frozen
- Never move structure, walls or doors. Never touch `sheetlib.py`, `rooms.json`, `make_r185.py` or the R185 DXF (R184 is read-only too).
- Code fails whose cure needs a plan change are drawn as FAIL* with the proposed cure in a table. The cure is never drawn.
- **D15** garden exit is 1000 against 2000 required. It stays as drawn by owner decision.
- **Bridge** is 3'-0" (914) and the **gardener gate D17** is 2'-11" (900), against 1000. Both stay.

### Owner-open items
Show each as one OWNER OPEN line. Never decide them:
- D15, bridge and gate widths;
- pond barrier;
- pond depth (3'-3" on VP3-02/06, 2'-0" on VP3-14);
- step-free route to the pods;
- covers 99 (VP3-05) against the owner's minimum of 100;
- the north arrow;
- hood height.

### Units and marking
- Units are ft-in with mm or metres in brackets, e.g. `3'-0" (914)` and `100'-6" (30.63 M)`.
  - Metres to 2 decimals, so the ft-in and metric figures agree.
  - Area unit is "SQ FT", written that way everywhere (not "SF").
- Every CAD item is a block (symbols, APs, LPG cage, DG, arrows, dots).
- Anything not in the R185 DXF is marked ASSUMED.

### Palette and style
- Muted portfolio palette: cream, limestone, lime plaster, timber, bronze, olive, charcoal. No bright saturated colour.
- On VP3-12:
  - red only on FAIL tags, FAIL leaders and FAIL table cells (not on table titles);
  - routes charcoal dashed;
  - assembly points olive.
- The owner's words: "remove unnecessary write-ups, I want less write-up, legends only few important things".
  - At most about 5 short notes per page.
  - Legend rows only for symbols on that page.
  - Tables cut to essentials. On VP3-12: exit doors, exit width by group, fail items.
- The owner's words (R4): "fix legends of every page and enlarge layout, remove unnecessary legend". The plan should be 65-70 % of the drawing area, with one legend per page.
- The owner's words (R6): "enlarge plans more as well as legends and all ... in print I can't read it".
  - Text is at least 2.5 mm on the A1 plot (`sheetlib.MIN_TXT`).
  - Whole-site plans are at 1:60.
- Technically correct, not just styled: every value, calculation and code reference must be right.
- Work lean: one build per round, reviewers only after a clean build, short reports.

### Cross-sheet sources of truth (coordinator, 18 Dec)
| Item | Source |
|---|---|
| Covers | VP3-05 (99) |
| Doors and widths | VP3-02 (D02 915, gate D17 900) |
| Pond | VP3-14 |
| Lighting and emergency lights | VP3-07 |
| FCU and hood | VP3-13 |

- Pod map: P1->1, P6->2, P2->3, P3->4, P5->5, P4->6.
- **DB split:**
  - KDB = kitchen and BOH lighting, plus BOH emergency lights.
  - LDB = restaurant lighting.
  - Emergency lights are self-contained 3 h, not DG-fed. The DG + ATS feeds only the FACP and the fire pump.

## 2. Values and standards

### NBC 2016 Part 4
Verified from the PDF; the copy is in this session's tool-results folder (web fetch-...dy6zbp.pdf).
- **Occupancy:** a restaurant is Group D, assembly, sub-division D-4 (< 300 persons). It is not "Group A". The building is single storey, under 10 m.
- **Table 7** row "D-1 to D-5, < 10 m, <= 300 P":

  | Item | Requirement |
  |---|---|
  | Extinguisher | R |
  | First-aid hose reel | R |
  | Down-comer | R |
  | MOEFA | R |
  | Wet riser | NR |
  | Yard hydrant | NR |
  | Automatic detection | NR |
  | Terrace tank | 20 000 L |
  | Pump | 450 L/min |
  | Sprinkler | R, but Note 4 = only in a basement over 200 m2. No basement here, so not required (CFO to confirm). |

- Table 1 is fire-resistance ratings. Do not cite it for occupancy.
- **Owner values:**
  - Table 3: dining 1.80 m2/p. Table 3 has no kitchen row, so BOH uses 10 m2/p, labelled ASSUMED.
  - Table 4: 6.5 mm/p, rounded up.
  - Table 5: travel <= 30 m = 98'-5".
  - 4.4.2.4.1: exit door >= 1000; assembly exit door >= 2000.
  - 6.2.2: a room over 45 persons needs 2 doorways.
- **3.4.7:** emergency light on within 5 s, lasting 90 min; no point more than 30 m from an exit sign (3.4.7.4).
- **4.7.3 / 4.7.4:** LPG manifold detached and ventilated, away from intakes, exhausts and windows. Annex G covers kitchen hood suppression.
- **Design practice, not NBC:**
  - exit separation >= 1/2 plate diagonal;
  - extinguisher <= 15 m (ASSUMED);
  - AP area 0.5 m2/p (ASSUMED);
  - LPG cage >= 3 m from exits (ASSUMED; PESO / IS 6044 to confirm).

### Clear width
Clear width = leaf - 50 (stops and hinge side, ASSUMED). Door minimums and capacity are checked on the clear width.

### VP3-12 results (R185)
- **Loads:** FOH 161 (area basis) + BOH 15 = 176 design load.
  - Interim, hall capped at 45 P (6.2.2): 166.
  - Event case: walkway loaded, +93 = 269 P, still D-4.
  - Groups: D03 115, D15 46, BOH split D01 3 / D05 4 / D02 8.
- **Assembly points:**
  - AP-1 = 115 + 7 = 122.
  - AP-2 = 46 + 8 = 54.
  - Interim: AP-1* 158 + AP-2* 8 = 166.
  - AP-3? = pods 5-6 (15), part of the D15 group, not extra.
- **Travel:**
  - FOH worst 72'-3" (22.01 M) to D15; on to open ground via the gate 100'-6" (30.63 M) = FAIL*.
  - BOH worst 33'-5" (10.19 M).
  - D15 to the gate 28'-3".
  - Assisted route, pods 1-4 to D03: 116'-10" (35.61 M) = FAIL*.
  - Hose reach 21.4 m.
- **Fail items:**
  - D15 + gate*;
  - bridge*;
  - guest exits + hall* (one compliant exit, hall capped at 45);
  - D15 group discharge*;
  - D15 route length* (cure: a release gate in the east boundary to an AP-3);
  - D02 garbage exit 915 (cure by schedule: a 3'-5" (1050) leaf, no plan change);
  - assisted route*;
  - pond edge*;
  - covers (OWNER OPEN).
- **North arrow:** it points plan-RIGHT. So plan-left = SOUTH (road side, AP-1), plan-top = WEST (service lane, LPG, DG), plan-right = NORTH (garden, D15, AP-2).

### Scales and placement
Frame: border only (title column removed in R6), drawing area about 811 x 574 mm on A1, frame drawn TB_SHIFT = 41 mm left of X0.

| Sheet | Scale | Wrapper (`K.S, K.X0, K.Y0`) |
|---|---|---|
| VP3-01 | 1:60 | 60, 394, -33417 (as VP3-06) |
| VP3-02 | 1:60 | 60, 146, -30400 (fits its dimension chains: model x -694..44574, y -25350..4400) |
| VP3-12 | 1:60 | 60, 394, -32500 (annotation above the plan up to y about +2000) |
| VP3-02A | 1:35 plan + 1:400 key | unchanged |

1:50 does not fit A1.

## 3. Code map
Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets`.

**Build:** `A:/AUTO CAD/cadkit/.venv/Scripts/python.exe run.py 12` (also 01, 02, 02A).
- Run it in the background; one sheet takes 3-7 min.
- The output line is `VP3-xx QC n {...} | AUDIT [..] | DWG True PDF True`.
- Outputs go to `VP3-xx/` (dxf, dwg, pdf, `_preview.png`, crops, `_QC.json`).
- The JPG goes to `C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`. Use PIL thumbnail to 2400 px, quality 92.

**`sheetlib.py` (read-only):** `sheet`, `configure`, `P`, `t` / `tp`, `table`, `para`, `tag`, `clear_spot`, `obstacles`, `leader_spot`, `base`, `blocks`, `finish`, `apply_style` (STYLE palette), `MIN_TXT = 2.5`, `PLAN_BOX`, `TB_SHIFT`.

**`sheets.py`:**
- `s01()`: zone fills, room tags, Table A (`_s01_table`) and the envelope reconciliation bar.
- `room_label()` is shared by many sheets; it now sizes its box at `MIN_TXT`.

**`sheets_b.py`:**
- `s02()`: dimension chains, grid, door / glazing / FFL tags (`_s02_tag`, `_s02_level`, `_s02_label_near`), and the door schedule in 3 columns. The room-size table was dropped at 1:60.
- `s02a()`: kitchen + BOH at 1:35, with a key plan.

**`sheets_d.py`, VP3-12 code:**
- Module helpers: `S12_*` constants, `_s12_w` / `_s12_ft` (ft-in plus mm / M), `_s12_pod_seats`, `_s12_blocks`.
- `_s12_skip` stands in for a dropped table.
- `_s12_table` wraps cells inside their column at `MIN_TXT`.
- `class _S12Kit` proxies sheetlib with a width-aware `tag()`. A label spot is rejected if it lies on wall poché, on planting or on a drawn route, or if its leader crosses labels, devices, walls, columns or routes.
- **`s12()` routing:**
  - walk-grid Dijkstra, with the pond excluded and the bridge and decks walkable;
  - nodes near curved walls and loose furniture are removed;
  - `dist_g` = guest routing to D03 / D15; `dist_a` = staff exits only.
- **`s12()` drawing:**
  - worst paths heavy (0.70) with a start dot; the route tree at 0.30 dashed; arrows at the exits;
  - emergency lights and exit signs read from the VP3-07 DXF (`S07-EML` / `S07-EXIT` inside `PLAN_BOX` only);
  - devices placed by `sym(free=True)`, nudged off routes and walls;
  - also extinguishers, detectors, FACP, MCPs, sounders, hose reels, hood nozzles, LPG cage + SOV + MV, BOH / FOH separation, fire tank (dotted), DG, AP-1 / 2 / 3, FAIL tags.
- **Layout:** local `configure` wrapper for 1:60; legend in 4 columns in the band; tables in the band.
- **Finish:** `K.finish(d, "VP3-12", "FIRE_EXIT_PLAN")`, with `apply_style` wrapped so that F-EGRS layers print charcoal and F-EGRS-AP prints olive; restored in `finally`.
- **Dead functions:** `_pod_seats`, `_s12_r6`, `_s12_b1` are old s12 versions. Nothing calls them; they are safe to delete.
- **Notes:** this chat's round history is in `side-session-notes/local_90329079.../VP3-12_round7_status.md`.

## 4. Traps (cost time) and fixes
- **CRLF files.** `sheets*.py` are CRLF. Multi-line `str.replace` patches fail silently or assert. Normalise with `.replace("\r\n","\n")` and write back with `newline="\r\n"`.
- **Shared files.** Other chats edit `sheets_b`, `sheets_c` and `sheets_d` at the same time.
  - Patch by exact-string replace inside your own function's slice, asserting `count == 1`.
  - Re-read before each patch and never rewrite the file.
  - Two lines identical across functions (e.g. `hs = 1.8 if T is None else 0.9`) give count 2.
- **Text height.** `MIN_TXT` raises printed text to 2.5, but code that sizes search boxes with `h=1.8` places labels too small. That produces struck or overlapping labels and hexagon tags whose text spills over the outline.
  - Fix: `h = max(h, K.MIN_TXT)` wherever a label box is computed.
  - Line spacing too: `1.8 * 1.45 * K.S` becomes 2.5.
- **`clear_spot`** ignores HATCH and the sheet's own drawn routes. Planting and routes must be checked separately (`d._s12_plant`, `d._s12_rr`).
- **`K.tag` fallback.** It used to fall back to the anchor when no spot was clear, putting the label on its own line. Keep a last-resort clear spot instead.
  - The Pod 3 seat label is still flagged (QC 9.7); the cause was not found.
- **Colour.** sheetlib STYLE makes every F- layer red (`F-EGRS` red 0.50). Override per sheet by wrapping `apply_style`; never edit sheetlib.
- **Degenerate lines.** Two zero-length A-FURN / A-EQPM lines in R185 trip QC. Delete zero-length LINEs right after `K.base`.
- **Layer lineweight.** Every new layer needs `K.layer(d, name, 7, lw)`, including leader / IDEN layers and layers that only a key-plan copy uses (02A: `A-ANNO-GRID`, `A-ANNO-ENLG`).
- **VP3-07 legend samples.** VP3-07's model space holds legend samples (EM, EXIT) outside the plan. Filter by `PLAN_BOX`, or they land in your tables.
  - The counts change when VP3-07 is rebuilt (42/6, then 43/7, then 42/6).
- **Compass words.** They were wrong for rounds; the R185 north is plan-right.
- **Covers.** 100 vs 99: use VP3-05 (99). D02 955 was the block box including the frame; the VP3-02 schedule leaf is 915.
- **Peer messaging.** `message` to a `local_` id fails in this app ("session messaging not available"). Results reach the coordinator through the wrap-up and the closing message instead.
- **Old outputs.** A renamed finish file name leaves an old `_preview.png` behind (VP3-01 `AREA_DISTRIBUTION` vs `AREA_PLAN`). Pick the newest file, not the first glob match.

## 5. QC and review lessons
- **QC weights** (`cadkit/qc.py`):

  | Check | Weight |
  |---|---|
  | text-overlap | 1.0 |
  | text-outside-frame | 1.0 |
  | text-over-outline | 0.5 |
  | text-struck-by-line | 0.3 |
  | layer-without-lineweight | about 0.2 |
  | zero-length | about 0.6 |

  - text-over-outline checks closed `A-ANNO-SYMB` / `P-EQPM` / `L-ROCK` polylines (tag hexagons).
  - Table overflow past the frame shows as text-outside-frame. Wrap cells, cut rows, or move the table.
- **Reviewers (3, in parallel, on the plotted PNG plus crops):** a fire consultant (general-purpose, NBC Part 4), restaurant-architect, and opus-reviewer for drafting.
  - Fresh reviewers each round re-score from scratch, so scores fall (9.3 to 7.5) when the prompt is stricter. Compare like with like.
  - The fire reviewer catches attribution: never cite NBC for an ASSUMED or owner value; say "design practice".
  - The drafting reviewer catches labels on planting, long leaders, unexplained symbols (R185 round columns were the "black discs"; they are now in the legend), and line hierarchy.
  - The restaurant reviewer asks for the LPG / staff route, D21 release, and an interim marshal point.
- **Plateau.** Wording and placement items plateau around 8.3-9.3. Reaching 9.5 needs the owner decisions (D15, bridge, pond, covers), not more rounds.

## 6. One-pass recipe
1. Read this file plus the coordinator's latest round brief. Take shared values from their source sheets (section 1). Use VP3-07's DXF for EM and EXIT.
2. Use a 1:60 configure wrapper with the placement values above. Plan only in the top area; one band at paper y 10..135 for the legend and tables.
3. **VP3-12 order of work:**
   1. base;
   2. delete degenerate lines;
   3. declare every layer;
   4. EXITS from door blocks, using the VP3-02 widths (`S12_DOOR`) and clear width = leaf - 50;
   5. walk grid + Dijkstra, then worst paths and the route tree;
   6. devices;
   7. LPG, separation, tank, DG, APs;
   8. FAIL tags;
   9. legend in 4 columns at 5.5 mm pitch;
   10. tables: exit doors (-15, 70), exit width (162, 70), fail items (358, 126), all through `_s12_table` at `MIN_TXT`;
   11. labels last (`later` + `later_g`) through `_S12Kit.tag`.
4. **VP3-01:** zone fills + room tags at `MIN_TXT`. Table A at (560, 146); the bar at bx0 20, byy 92; north at (722, 190); scalebar at (330, 162, scale=60).
5. **VP3-02:**
   - chains + grid + tags (`_s02_tag` and the others at `MIN_TXT`);
   - door schedule in 3 columns at x 120 + 192·i, y 80, widths [14, 16, 96, 60];
   - view title (-15, 76), scalebar (-15, 56), north (20, 28), legend one line at (120, 14).
6. **VP3-02A:** keep 1:35. Declare `A-ANNO-GRID` and `A-ANNO-ENLG`.
7. **Check and export:**
   - One build per sheet; read the QC line, then look at the preview.
   - Fix overlaps with position or size changes only; values stay unchanged.
   - PDF text must contain the sheet number.
   - Export the JPG; write a one-line status in the notes.


## SKILL: rishicad-furniture-flooring

# rishicad-furniture-flooring

Full learnings: `references/LEARNINGS_furniture_flooring_fwd.md` (seating, finishes, FWD-V sheets, code map, traps).

## Owner rules
- CAD style, not diagrams. Never plain circles or rectangles. Real profiles: bullnose cushions, tapered or raked legs, plinths with toe recesses, kick plates, caps, piping, channels. "Never every use circle rectangle only."
- Dimension everything: every item on VP3-05 gets L x W along its own axes; aisles dimensioned.
- Overlaps are blunders. Inspect every plotted PNG, not only the QC score.
- Clearances: seat front to table edge 10"-12", uniform at every seat, knee zone under table. Pod kerb and banquette ring are fixed: get clearance by shrinking tables.
- Pod canopy: rim U/S 7'-6", crown 8'-0" above pod floor; pendant bottom 2'-6" above table; note "verify headroom vs NBC Part 3 (authority), OWNER OPEN".
- Covers counted 1 per cushion, chair or stool; host-stand chair is staff seating. 99 covers (owner min 100 OPEN).
- Aisles at least 3'-0" (house rule, ASSUMED); residual at least 1'-6" where a loose chair faces.
- Human 6'-0" figures in sections, elevations, isometrics; not in 1:2 to 1:10 build-ups.

## Values
- R185 block scale 1.15 on every pod and booth INSERT.
- Pods P1-P6 (VANA-POD-n), block-local radii: seat front 720, back 1251, rail 1327; model radii seat front 828, back shell 1439, rail 1526; table model r 654 reduced to r 571.5 (3'-9" dia); span 276 deg; P5 has 9 cushions.
- Booths B2-B4 (VANA-BOOTH-n): seat front model 741; table about 4'-0" reduced to 3'-2" (965 dia); span about 176 deg; 5 cushions plus 3 loose chairs. Booth B1 as pod radii, table 3'-9".
- Clearance rule in code: `_S05_CLEAR = 254` (10"); `_s05_new_rt(rf) = round(2*(rf-254)/25.4)*25.4/2` (table diameter to whole inch).
- Item sizes: VANA-CHAIR 562 x 580; VANA-BARSTOOL 472 x 480 (base 470 dia); HOST-STAND 1829 x 762; SERVER-STATION 1219 x 457 (2 nos).
- Assumed heights: seat +470 chair / +460 banquette; table +762; banquette back +865; chair top rail +845; bar stool seat +760, short back top +1015, footring +300; host stand top +1050, staff shelf +900; server station top +900, upstand +1000.
- B3 and B4 shifted 150 mm east (SHIFT_X) so B2-B3 clears 3'-0" (OWNER OPEN).

## Finishes
- Micro-concrete with PU throughout (owner); bar engineered oak to the curve; decks and bridge FSC teak 140 x 21; pond bed pebble in resin.
- Codes: F1 FOH MC; F2 oak; F3 wet MC R12/R11; F4 deck; F5 cold room; F6 pond bed.
- Finish zone 63 mm (2+6+2+53); wet rooms 103 (slab recessed 40).
- Slip: BOH R12, WCs R11, FOH PTV >= 36.
- Gullies: one per bay of 5 m x 5 m or less, falls 1:100.

## Scales
- Whole-site plans 1:60 (VP3-05, 06): `K.S, K.X0, K.Y0 = 60, 394, -33417`.
- 05A: pod and booth part plans 1:20, bar 1:50, minis 1:30. 06A: D1-D8 at 1:5; D5 pond edge at 1:5.
- FWD: V01/V02 1:5 (detail 1:2); V03 booth 1:15 (detail 1:5, iso 1:15); V04 pod 1:25 (detail 1:5, iso 1:30); V05 host stand 1:10 (iso 1:12); V06 server station 1:10 (iso 1:8). Height checks at 1:25.

## Code map (VANA)
- `sheets_b.py` s05 ("plan" = VP3-05, "parts" = 05A): helpers `_s05_seatgeo`, `_s05_retable`, `_s05_part`, `_s05_mini`, `_s05a_local_box`, `_S05_TAGS`. `_s05_retable(d)` edits the table circle radius inside the sheet's own copy of pod and booth blocks (R185 untouched); call before K.finish.
- `sheets_c.py` s06 (plan) and `_s06_detail_page` (06A): `_s06_details`, `_s06_pond_edge`, `_s06_tag`, FINISHES list.
- FWD engine: `furniture_wd\vs_geom.py` (solids, painter's algorithm, slice_x), `vs_items.py` (chair, stool, banquette, table, booth, pod, host_stand, server_station), `vs_sheet.py` build(cfg), `gen_chair/stool/booth/pod/host/server.py`. Shared `fwd_common.py` in `A:\AUTO CAD\projects\furniture_working_drawings`.
- FWD build: `python gen_X.py` (5 s DXF); `python prev.py <dxf> <png> <dpi>` quick preview; `python qc_all.py chair stool booth pod host server` for AutoCAD pipeline. Take `furniture_working_drawings\.build.lock` (mkdir) first.
- Build 05: `run.py 05` (8-10 min). Use `bash scratchpad/rb.sh 05` retry wrapper if other chats break the import.

## Traps
- Hidden-line by piece depth gave see-through parts; use face-level culling with plane-depth comparison.
- Cushion crown loop twisted: resample from a fixed start point east of the centroid.
- Spline overshoot on long straight runs: split runs where a segment is over 3x median; spline only when the run bends over 3 deg.
- GEOS TopologyException on unions: `make_valid(...).buffer(0)` fallback.
- Canopy in plan hid seating: mark part "overhead" and draw dashed.
- Slow builds: `_s05_freeze` / `_s06_freeze` cache own_obstacles once.
- AR-SAND dots do not plot: use custom USER stipple.
- Text growth to 2.5 mm: widen table columns, increase leader pitch, size tag boxes from real text height.
- Shared sheets_b/c are edited concurrently: exact replacements only.

## Recipe
1. Check owner values (clearance 10", canopy 7'-6"/8'-0", 2.5 mm text, no title column).
2. VP3-05: 1:60 wrapper; K.base for structure and furniture (grey); shift B3/B4; L x W dims for every item; furniture tags then cover tags; one schedule (2 columns, 2.5 mm); aisle table; `_s05_retable(d)`; K.finish.
3. VP3-05A: pod P5, booth B2 at 1:20 with clearance dims; bar 1:50; minis 1:30; finish schedule; retable.
4. VP3-06: finish fills, brass edges, joints, skirting, gullies; band with finish schedule, one legend, thresholds table; north at (740, 62).
5. VP3-06A: D1-D4 at 165 mm pitch, D6-D8 at x 42/235/450, all 1:5; D5 pond edge at (145, 235); build-up schedule at (520, 250).
6. FWD per item: model in vs_items with real profiles, gen cfg from an existing gen file, `gen_X.py`, `prev.py`, `qc_all.py X`, fix overlaps, export JPG.
7. Report one line per sheet: scale and QC.

### rishicad-furniture-flooring/references/LEARNINGS_furniture_flooring_fwd.md
# Learnings: VP3-05/05A furniture, VP3-06/06A flooring, FWD-V01..V06 furniture working drawings

Facts only. State at 18 Dec 2026. Source plan: VANA_PLAN3_v3_CAD_R185.dxf (read-only).

## 1. Owner rules and preferences

### Drawing style
- **CAD style, not diagrams.** Owner: "these are not right i want them in cad style detailed with proper trims and proper detailing nd marking and measuremeents".
  - Never draw furniture as plain circles or rectangles. Owner: "never every use circle rectangle only".
  - Use real profiles: bullnose cushions, tapered or raked legs, plinths with toe recesses, kick plates, caps, piping, channels.
- **Dimension everything.** Owner: "add each and every dmensions and all and that furniture area length width etc".
  - Every item on VP3-05 gets L x W along its own axes.
- **Overlaps are blunders.** Owner: "few lines are overlapped and not properly placed few blunders are there fix those".
  - Inspect every plotted PNG before sending, not only the QC score.
- **Less write-up.** Owner: "remove unnecessary write-ups, I want less write-up, legends only few important things".
  - At most about 5 short notes per page.
  - No explanatory paragraphs.
  - Legend rows only for symbols actually drawn.
- **Large and readable.** Owner: "fix furniture legend and enlarge plan".
  - Then: "enlarge plans more as well as legends and all ... in print I can't read it".
  - So: one clean legend, plans that fill the page, all text at least 2.5 mm.
- **Title column deleted on every page.** Border only, frame shifted 41 mm left so layouts sit centred, portfolio header on top.
- **Human figures:** a 6'-0" figure in every section, elevation and height check.
  - Use the owner's casual_people figures, solid-filled, via `sheetlib.human`.
  - Not in 1:2 to 1:10 build-ups.
- **Change only what is asked.** One-request edits stay local.
- **Units:** ft-in in text, mm for build-up thicknesses, dims shown as `mm [ft-in]` on the FWD sheets.
- **Flag assumptions:** anything not in the DXF is marked ASSUMED; owner decisions still pending are marked OWNER OPEN, one line each.

### Seating
- **Clearances.** Owner: "these clearances are not enough".
  - Seat front to table edge must be 10"-12" and uniform at every seat, knee zone under the table.
  - Pod kerb and banquette ring are fixed; get the clearance by shrinking the tables.
- **Bar stool:** owner asked for a "short backrest".
- **Pod canopy (final owner value):** rim U/S 7'-6", crown 8'-0" above the pod floor.
  - Pendant bottom 2'-6" above the table.
  - Earlier values (8'-0", 7'-0"/8'-0", datum based) were all superseded.
  - Keep the note "verify headroom vs NBC Part 3 (authority), OWNER OPEN".

## 2. Values and standards

### Blocks and furniture
- **R185 block scale:** every pod and booth INSERT has scale 1.15.
- **Pods P1-P6** (`VANA-POD-n`), block-local radii:
  - seat front 720, seat back 1251, rail 1327;
  - model radii: seat front 828, back shell 1439, rail 1526;
  - table: model r 654 (4'-3") reduced to r 571.5 (3'-9" dia);
  - span 276 deg; P5 has 9 cushions.
- **Booths B2-B4** (`VANA-BOOTH-n`):
  - seat front model 741;
  - table about 4'-0" reduced to 3'-2" (965 dia);
  - span about 176 deg, 5 cushions + 3 loose chairs.
- **Booth B1:** same radii as a pod; table 3'-9".
- **Clearance rule in code:** `_S05_CLEAR = 254` (10").
  - `_s05_new_rt(rf) = round(2*(rf-254)/25.4)*25.4/2`, i.e. table diameter to the whole inch.
- **Covers:**
  - 99 counted as 1 per cushion / chair / stool. The host-stand chair is staff seating, not a cover.
  - Comfort count at 2'-0" (610) of table edge per banquette cover: 70 before the table change, 64 after.
- **Item sizes (from blocks):**
  - VANA-CHAIR 562 x 580;
  - VANA-BARSTOOL 472 x 480 (base 470 dia);
  - HOST-STAND 1829 x 762;
  - SERVER-STATION 1219 x 457 (2 nos).
- **Assumed heights:**
  - seat +470 (chair) / +460 (banquette);
  - table +762;
  - banquette back +865, chair top rail +845;
  - bar stool seat +760, short back top +1015, footring C/L +300;
  - host stand top +1050, staff shelf +900;
  - server station top +900, upstand +1000.
- **B3 + B4 shift:** shown 150 mm east on VP3-05 so B2-B3 clears 3'-0" (`SHIFT_X`), OWNER OPEN.
- **Aisles:** tucked >= 3'-0" (house rule, ASSUMED); seated residual >= 1'-6" where a loose chair faces.

### Flooring
- **Finishes:**
  - micro-concrete + PU throughout (owner);
  - bar engineered oak to the curve;
  - decks and bridge FSC teak 140 x 21;
  - pond bed pebble in resin.
- **Finish codes:** F1 FOH MC, F2 oak, F3 wet MC R12/R11, F4 deck, F5 cold room, F6 pond bed.
- **Finish zone:** 63 mm (2+6+2+53); wet rooms 103 (slab recessed 40).
- **Slip ratings:** BOH R12, WCs R11, FOH PTV >= 36.
- **Levels (VP3-11A):**
  - foyer/lounge +/-0;
  - bar/hall/BOH/WC +0'-6";
  - walkway +1'-0";
  - pods +1'-6" to +2'-6" (P5 +2'-6" datum);
  - bridge/decks +2'-0";
  - pond coping +1'-6", water +1'-3", bed -0'-9" (2'-0" deep).
- **Gullies:** one per bay of 5 m x 5 m or less, falls 1:100.

### Scales
- **Whole-site plans (05, 06):** 1:60. This is the largest that fits A1 once the title column is gone; 1:50 is 830 mm wide.
  - Placement: `K.S, K.X0, K.Y0 = 60, 394, -33417`.
- **05A:** pod and booth part plans 1:20, bar 1:50, minis 1:30.
- **06A:** D1-D8 at 1:5; D5 pond edge 1:5.
- **FWD sheets:**
  - V01/V02: 1:5, detail 1:2.
  - V03 booth: 1:15, detail 1:5, iso 1:15.
  - V04 pod: 1:25, detail 1:5, iso 1:30.
  - V05 host stand: 1:10, iso 1:12.
  - V06 server station: 1:10, iso 1:8.
  - Height checks at 1:25.

## 3. Code map

### VP3 sheets
- **Folder:** `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`.
- **Shared library:** `sheetlib.py` (K). Do not edit.
  - `sheet()`, `base()`, `enlarge()`, `leader_spot()`, `clear_spot()`, `table()`, `para()`, `human()`, `north()`, `scalebar()`, `finish()`.
- **`sheets_b.py`** (shared file; edit only your own functions):
  - `s05(page)`: "plan" = VP3-05, "parts" = VP3-05A via `_s05_parts`.
  - Helpers: `_s05_seatgeo`, `_s05_new_rt`, `_s05_retable`, `_s05_part`, `_s05_mini`, `_s05a_local_box`, `_s05_adim`, `_s05_freeze`, `_s05_avoid`, `_S05_TAGS`.
  - SHEETS keys: `"05"`, `"05A"`.
- **`sheets_c.py`:**
  - `s06(page)`: plan = VP3-06; else `_s06_detail_page` = VP3-06A.
  - Helpers: `_s06_details` (D1-D4, D6-D8), `_s06_pond_edge(d, px, py, sc)` (D5), `_s06_profile`, `_s06_leaders`, `_s06_tag`, FINISHES list.
  - SHEETS keys: `"06"`, `"06A"`.
- **Local 1:60 placement:** a wrapper replaces `K.configure` around `K.sheet()`, then restores it (pattern in `s05` and `s06`).
- **`_s05_retable(d)`:**
  - Edits the table CIRCLE radius inside the *sheet's* imported pod/booth blocks (the R185 source stays untouched).
  - Pulls booth loose chairs radially in by the same delta, in msp and in "VS-*" enlarge blocks.
  - Call it before `K.finish`.
- **Build one VP3 sheet:** `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 05`.
  - Or the retry wrapper `bash scratchpad/rb.sh 05` (retries while other chats break the run.py import).
  - Each build takes about 8-10 min (AutoCAD Core Console plot).
  - Output: `VP3-05/VP3-05_FURNITURE_SEATING{.dxf,.dwg,.pdf,_preview.png}`.

### FWD furniture working drawings
- **Folder:** `plan3_sheets\furniture_wd\`.
- **`vs_geom.py`, the 3D-to-2D engine:**
  - Solids: `box`, `taper` (raked prism), `slab` (outline extruded with rounded top/bottom edges + crown), `revolve` (r-z profile swept in sectors), `tube_ring`, `bar`, `loft`.
  - `part(name, pieces, mat, layer, hidden, feats, cut)`.
  - `render(v, parts, view)`: face-level painter's algorithm.
    - Every front-facing face is projected.
    - It is hidden only by faces that overlap it AND are nearer at the overlap point (plane depth `_plane` / `_dep_at`).
    - It draws the visible outline per part, crease edges (> 30 deg), feature lines (seams, channels, inlays; `("radial", cx, cy, nz)` normals for curves) and dashed hidden lines when `hidden=True` or `("plan",)`.
  - `slice_x(parts, x0)`: section cut polygons (polygonize, voids removed).
  - Views: plan, front, side, iso (30 deg). Curves are drawn as SPLINE, straight runs as polylines.
- **`vs_items.py`, the 3D models:**
  - `chair()`, `stool()` (with short backrest K1/K2), `banquette(rf, rb, rr, a0, a1, z0, n_cov)`, `table(rt)`, `booth()`, `pod()` (+ `_canopy_profile`, kerb, posts, pendant), `host_stand()`, `server_station()`.
- **`vs_sheet.py`, the sheet builder `build(cfg)`:**
  - `frame_clean` (border only, -41 mm, header);
  - top row of views + optional `pos`;
  - iso, detail (section in a window) and `fig` height check with `sheetlib.human`;
  - `annotate(d, views, cfg)`;
  - part key table and a custom legend (only materials cut);
  - human inserts moved to the end of modelspace.
  - Monkeypatches `Drawing._t` to a 2.5 mm minimum and sets the KIT dimstyle `dimtxt` to 2.5.
- **`gen_chair.py`, `gen_stool.py`, `gen_booth.py`, `gen_pod.py`, `gen_host.py`, `gen_server.py`:**
  - Each holds a cfg (code, scales, positions, titles, part-key rows, notes) plus `annotate()` (dimension chains, level marks, section marks, tags, callouts).
- **Shared helpers:** `fwd_common.py` in `A:\AUTO CAD\projects\furniture_working_drawings` (Drawing, block, table, swatch_fn) and the cadkit View (hchain, vchain, level, title, label/place_labels, callout).
- **Build:**
  - `python gen_X.py` writes the DXF in about 5 s.
  - `python prev.py <dxf> <png> <dpi>` gives a fast matplotlib preview for layout iterations.
  - `python qc_all.py [chair stool booth pod host server]` runs the AutoCAD pipeline (QC, audit, DWG, true-scale PDF, preview).
  - Take the build lock `A:/AUTO CAD/projects/furniture_working_drawings/.build.lock` (mkdir) first.
- **JPGs:** PIL thumbnail at 2400 px to `C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`.

## 4. Traps and fixes

### Shared files and builds
- **Shared files:** other chats edit `sheets_b` and `sheets_c` concurrently, and line numbers shift between reads.
  - Edit by exact-string replace with a count == 1 assert.
  - Re-read before each edit; never rewrite the file.
- **`run.py` import breaks** while another chat is mid-edit: retry wrapper (`rb.sh`).
- **Slow builds** (> 15 min) because `sheetlib.own_obstacles` rebuilt per entity: `_s05_freeze` / `_s06_freeze`.
- **Parallel AutoCAD plots** collide on shared Core Console temp files: one build at a time (lock).
- **`cadkit.build`** expects `_sheet.json` beside the generator; for subfolder outputs use `qc_all.py` (calls `pipeline.finish` on the saved DXF).

### Rendering engine
- **Hidden-line by piece depth** gave see-through or missing faces on revolved and stacked parts (stool seat, base). Fix: face-level culling + plane-depth comparison at the overlap point.
- **Cushion crown loop twisted** and drew diagonals: resample loops from a fixed start point due east of the centroid, and build the crown loop by scaling the top loop.
- **Spline overshoot** on long straight runs: split runs where a segment is longer than 3x the median, and use a spline only when the run actually bends (> 3 deg total).
- **GEOS TopologyException on unions:** `make_valid(...).buffer(0)` fallback (`_safe_union`).
- **Hollow canopy cut as solid:** drop polygonize faces that sit inside another face's hole.
- **Canopy in plan hid the seating:** mark the part `"overhead"`; draw it dashed only.
- **Booth "OPENING" chord dimension** crossed the table: only for pods (span > 200).

### Sheet layout
- **AR-SAND dots don't plot** in the 06 legend/plan: use a custom USER stipple and coarse strokes.
- **Text growth to 2.5 mm** caused overlaps everywhere. Fixes:
  - widen table columns (fwd_common asserts "cell too wide");
  - increase leader pitch (06A: 3.6 to 4.6 mm);
  - widen detail spacing (06A: 118 to 165 mm);
  - size tag boxes from the real text height (05 F-tags).
- **Tags struck by later lines:** place furniture tags before cover tags.
  - Add gully, joint and skirting layers to the `_s06_tag` obstacle list.
  - Drop the name in rooms where gullies leave no clean spot (VEG PREP, WASH-UP).
- **Frame shift:** paper coordinates in sheetlib stay relative to the unshifted X0; the frame is drawn 41 mm left. Check the right edge (~790 mm in P coords) and the north arrow / `text-outside-frame`.
- **R185 source:** never edit it. Table resizes are done on the sheet's copy of the blocks.

## 5. QC and review lessons
- **QC 10 is necessary, not sufficient.** View the plotted preview and zoom crops: QC missed see-through isometrics, spline wiggles, a wrong detail number (callout "2" for detail 6) and stray wedges.
- **Common QC codes and quick fixes:**
  - `text-struck-by-line`: move the label or add the layer to the avoid list;
  - `text-overlap`: widen or move the table;
  - `text-outside-frame`: move it inside about 790 mm.
- **Reviewer scores before R2** (no reviewers after): VP3-05 8.5/8.5/8.0, VP3-06 8.5/9.5/8.9. Since then the owner gives direct marks; act on them literally.
- **Report format:** short, one line per sheet with scale + QC; no fake scores.

## 6. One-pass recipe

1. **Read inputs.** Read the R185 blocks (`_s05_seatgeo`, `_s05a_local_box`) for sizes and levels from VP3-11A. Decide on the owner values above (clearance 10", canopy 7'-6"/8'-0", 2.5 mm text, no title column).
2. **VP3-05.**
   - 1:60 wrapper.
   - Run `K.base` for structure, equipment, furniture and landscape (grey).
   - Shift B3/B4.
   - Give every item an L x W dim, plus aisle dims.
   - Place furniture tags, then cover tags.
   - Add one furniture schedule (2 columns, 2.5 mm), a 2-line cover total and the aisle-check table.
   - Call `_s05_retable(d)`, then `K.finish`.
3. **VP3-05A.**
   - `_s05_part` (pod P5, booth B2, 1:20) with a clearance dim at every seat and the table diameter.
   - Bar at 1:50, minis at 1:30 with L/W dims.
   - Finish schedule and seating-standards table at 2.5 mm.
   - Call `_s05_retable`.
4. **VP3-06.**
   - 1:60 wrapper.
   - Finish fills and patterns, brass edges, joints, skirting, gullies.
   - `_s06_tag` with the obstacle layers.
   - In the bottom band: finish schedule, one legend (swatches + symbols) and the thresholds table. North at (740, 62).
5. **VP3-06A.**
   - D1-D4 at 165 mm pitch, D6-D8 at x 42/235/450, all at 1:5.
   - D5 pond edge at 1:5 at (145, 235).
   - Build-up schedule at (520, 250).
6. **FWD sheets.**
   - Model the item in `vs_items` with real profiles.
   - Write a `gen_*.py` cfg, using an existing gen file as a template: top views + pos, iso, detail window, fig, part key, annotate.
   - Run `python gen_X.py`, then `prev.py` to check layout, then `qc_all.py X`. Fix overlaps, then export the JPG.
7. **Finish.** One build per sheet. Check the plot visually. Report one line per sheet.


## SKILL: rishicad-furniture-working-drawings

# rishicad-furniture-working-drawings

Full learnings: `references/LEARNINGS_furniture_working_drawings_4pc.md`. The 4-piece set was PAUSED 17 Dec 2026; the coffee table CT-01 learnings file (when it arrives) is folded into this skill's references.

## Status and resume
- Last independent scores: TV 8.6, WR 8.3, CT 8.2, BD 7.3. The 9.5 target was NOT reached.
- On "resume": check bed_model.py imports (restore bed_model_pre_R44.py if broken); then BD resize to Wakefit 8 in 72 x 78 in (1829 x 1981 x 203 mm, about 42 kg) with spring re-solve; CT R44 items; TV R44 items; WR 02K socket leader. Rebuild, review, re-run pack.py, then send.

## Owner rules
- "Fix all, score at least 9.5, aim 10." Work autonomously; share only when target met or the time box ends, with honest scores.
- Coffee table is the priority deliverable. Joinery must physically fit: clearances, glue vs dry joints, wood movement, assembly order.
- Keep as drawn when locked. Change only what is asked.
- Mattress for bed: Wakefit memory foam 6'6" x 6' first, then 72 x 78 in 8-inch version.
- Global rules: true arcs, every item a block, DWG editable, black linework, no overlaps, critical check before sharing, never claim an unmeasured score.

## Model-first method (one source of truth)
- `<x>_model.py` holds ALL dimensions, hardware, joint list (glue/dry, clearance, fixing), assembly steps and engineering asserts. Shared text strings live here too (SPRING_TXT pattern).
- Asserts that gate the build:
  - Bed: gas spring SPRING_N 675, F1 540 N; closed ratio 0.882; hold-open 1.267; lid balance band 34-48 kg; struts STRUT_X 115 (band 104-126); max stress over opening sweep: S19 44.6 MPa, S14 56.6 MPa; welds 35.7 and 32.7 MPa. Ball stud M8: confirm side-load rating with supplier. Geometric clash asserts between moving parts (the _segd crossing test was missing once).
  - Coffee table: tip load 79 kg at back-right corner; `assert TIP_GATE_OK`. Marking CT tongues dry dropped tip load to 49 kg: re-run asserts after every model edit. DRY_JOINTS = {("LB-B","SL-L")}. K1 glued in B1 and left rail housing; K2 glued in B2, dry in back-rail housing with one 4x40 screw through slot into R1b, "snug not tight". K tongues 15.0 proud (gauge block). Mortises 70.5x20.2x15.5 (K1), 80.5x20.2x15.5 (K2). Mitre Domino 5x30x19 flat at z 330/352. Leg to rail: face glue plus 2 screws 4x50, counterbore 10x10, teak plug 10. Domino 8x40 = 25/20; 10x50 = 25/28. Leg insert 12x16.
  - Wardrobe: HDHMR 850; loft clearance 244/262; F2 1194/1794; mirror WH34 350x1600; WH40 cleat, WH41 shim, WH42 biscuit, WH43 groove; finishes WN-01 walnut (tall), BWP-01 loft.
  - TV wall: setout scale 12.5; C2 housed and screwed, C2A glued; TH4 nylon anchors; AV riser 1170; VESA 400.
- `<x>_draw.py`: one function per part or view and title block, fwd_common helpers only.
- One `gen.py` per sheet: views with place(), titles with ptitle(), tables built from the model (quantities computed, never typed), notes in panel(), snap_leaders().

## Engine and build
- cadkit at `A:\AUTO CAD\cadkit`. Helpers `fwd_common.py`: ftin, dual, block, rect, rrect4, table (real columns), swatch_fn, frame_info, place, ptitle, iso_pt, snap_leaders (max 6 mm, min 0.4 mm), out_path.
- Text minimums: tables 2.0 mm, notes 2.5 mm (TEXT_MIN).
- Sheets: Bed 01A GA, 01B, 01C, 01D, 01F, 01G (brackets det 14, S18 det 15). Wardrobe 02A..02K (no 02I; int_sheet.py for 02H/02J). TV wall 03A, 03B, 03C, 03E. Coffee table 04A..04E.
- Build one sheet in foreground: `cd "A:/AUTO CAD/projects/furniture_working_drawings" && "C:/Program Files/Git/bin/sh.exe" build.sh 04_coffee_table/FWD-04A`. Pass: `QC 10 {} | AUDIT [0, 0] | DWG True PDF True`.
- Lint: `"A:/AUTO CAD/cadkit/.venv/Scripts/python" fwd_lint.py 04_coffee_table/FWD-04A`. Pass: `LINT TOTAL 0` (off-frame, leader-in-air, empty view).
- build.sh serialises on `.build.lock` (Core Console shares kit_plot.scr). Never run builds in parallel. Retry on PermissionError or DWG False (up to 5 times, 30-40 s sleep). Hung accoreconsole: kill own PIDs only.
- Before editing, back up as `*_pre_R<n>.py`; restore from it if an agent was killed mid-edit.
- Packaging: pack.py copies FWD DWG/PDF into FINAL_<code>/ and merges <code>_FULL_SET.pdf. Re-run after any rebuild; FINAL folders go stale silently.

## Review (QC is not a drawing score)
- Render with PyMuPDF (cadkit venv `import fitz`): full sheet at 110 dpi plus 4 quarters at 200 dpi; look at every quarter.
- Check: view-on-view overlap; dimension text on the wrong span; crowded chains; leaders to wrong part; wrong values; joinery that cannot be assembled; same value differing between sheets (for example det 12 Y291 vs A-A 290; 29 vs 29.5); detail scale mislabelled (2:1 drawn, 1:1 stated); schedule quantity not equal to drawn count; hardware without fixing spec; missing assembly steps; empty bottom band; duplicate leader dot.
- Independent review: one read-only opus-reviewer per set with renders and model files, not your conclusions. Each fresh review finds new real issues; scores move 0.3-0.8 per round. Plan 3+ rounds per set to reach 9+.
- Agents run out of context at about 270-350k tokens: one sheet or small item list per agent.
- Honest per-set score from the latest fresh review only.

## Traps
- Agents flip-flop on text (K1/K2 glue wording changed across 3 rounds): fix the wording once in the model and quote it.
- Wardrobe split-chain helper put dimension text on wrong spans: reverted; do not reuse int_sheet_R42_split.py.
- "cell too wide": shorten the text. Labels pushed off frame: move into ptitle subtitle.
- Python format traps: f-strings or % formatting inside quoted labels; tuples must match % specifiers.
- Air leaders: retarget to a real edge, do not just shorten.
- Small dimensions overprinting at coarse scale: write x ranges into labels (BD 01B det 6 at 1:4).
- Details at 1:2 broke QC: revert to 1:3.
- Editing shared bed_draw.py leaves other sheets broken (AttributeError after constants removed): rebuild all sheets using it.

## Recipe (from scratch)
1. Owner brief and references; fix key inputs (mattress size and weight, wall, loads) as constants in the model.
2. Model: dimensions, hardware, joints, assembly, asserts (tip load, spring band, stress over full sweep, clash).
3. Draw module with true arcs, blocks, black linework, TEXT_MIN.
4. gen.py per sheet; tables from model; leaders snapped.
5. Build each sheet in sequence with retry; lint; target QC 10 / AUDIT [0,0] / LINT 0.
6. Render quarters; self-check overlaps, dimension spans, leader targets, cross-sheet values, assemblability.
7. Opus reviewer per set; fix one file per small agent (backup first); repeat to 9.5 or time box.
8. pack.py; send the coffee table first with honest scores and what is still open.

### rishicad-furniture-working-drawings/references/LEARNINGS_ct01_coffee_table.md
# LEARNINGS: CT-01 coffee table shop drawings (FWD-04A..E)
Written by the parent furniture session from the CT-01 files, reviews (REVIEW_R4..R15, R26_DECISIONS.md) and my own fix rounds.
Folder: `A:\AUTO CAD\projects\furniture_working_drawings\04_coffee_table`.
Status on 17 Dec 2026: PAUSED. Last fresh score 8.2/10. The R44 items are partial (backups `*_pre_R44.py`).

## 1) Owner rules
- "REACH AND TARGET IS 10 OUT OF 10 AND THEN SHARE ALL 4 SPECAILLY COFFEE TABLE": CT is the lead deliverable; send it first.
- "coffe table i feell is wrong it has joinery to fit": every joint must physically go together. That means:
  - the clearances are stated;
  - glue vs dry is stated;
  - the assembly order is buildable;
  - wood movement is allowed for.
- Build from the photo (`ref/04_coffee_table.jpg`): match the L-plank supports, thick slabs and glass top. Do not redesign them.
- Never write "OWNER TO CONFIRM", "DRAFTING ASSUMPTION" or "SIZES ASSUMED" on a sheet. Use sensible defaults and list the defaults in the report (R26).
- Global rules apply: blocks, true arcs, black linework, editable DWG, no overlaps, honest scores.

## 2) Values and standards (ct_model.py: single source)
- **Frame:** L x W x H = 1200 x 700 x 380.
  - 4 MITRED teak rails, 40 wide x 60 deep (RW, RD).
  - The front and end supports project 40 beyond the frame.
- **Glass G1:** 10 toughened (GT), on silicone pads 2 (PAD).
  - Rebate 17 wide x 12 deep: REB_W 17, REB_D = GT + PAD.
  - GAP 2 all round, so the glass bears 15 on the ledge. Glass top flush with the rail top.
- **Levels:**
  - rail underside 320;
  - ledge 368;
  - glass underside 370;
  - Z_CLEAR = 2 (board top below the glass, NO pad on the boards).
- **Supports:** each is an L-plank = outer LEG (40 x 70, floor to 375) + inner BOARD (40 thick, 240 long, z 168..368).
  - The board is notched over the rail: notch 40.3 wide (NOTCH_CLR 0.3) x 48.
  - The rail is not cut. The rail bears on the notch floor; glue the notch floor and sides.
- **Slabs:**
  - S1 front-right: x 910..1195, y -40..495. S1_GAP 5 to the end leg, for cross-grain movement.
  - S2 left: full depth, 360 x 700.
  - Both 75 finished. Rough 90: 2 layers of 45 rough, boards ≤100 wide, rings alternated, PVA D3.
- **Blocks B1/B2** (from the photo): 200 x 90 and 190 x 90.
  - B1 to S2: 2 Dominos per foot, glued.
  - B2 to S2: DRY slots (S2_SLOT 10 x 30), so S2 can move.
- **Loose tongues:**
  - K1 29.5 x 20 x 70: 15 in the rail housing + 14.5 in the block mortise.
  - K2 29.5 x 20 x 80.
  - Mortise depth 15.5 (MORT_D). Housing 0.2 over height and 2.5 over length. Back housing 88 long for the 80 tongue.
  - K1 glued in B1 and in the left rail housing R2b.
  - K2 glued in B2, dry in the back rail housing, plus 1 pan-head screw 4x40 + washer up through the K2_SLOT 5 x 13 into R1b, "SNUG NOT TIGHT" (CH10).
  - K set 15.0 proud using a gauge block.
- **Dominos (DF500):**
  - Mitre: 2 x 5x30x19, laid flat, centres z 330/352 (7.5 to the rail underside, 17 between, 13.5 to the ledge). Plan wall ≥9 asserted.
  - Board to leg: rows at z 200/290.
  - Leg to S1: centre z 47.5.
  - Depths: 8x40 = 25/20, 10x50 = 25/28.
- **Leg to rail:** face glue + 2 screws 4x50, counterbore 10x10 + teak plug 10 (CH8/CH9).
- **Glides (12):** felt leveller Ø30, M8 x 15 stem, 0-5 adjust, in an M8 hammer-in insert 13 x 15. Leg end-grain insert Ø12x16, wall ≥8-9.
- **Engineering gates (asserts):**
  - every joint touches;
  - every part is tension-tied (JOINED_T == JOINED);
  - tip ≥60 kg (now 79 kg at back-right);
  - rail about 8 MPa; glass about 19 MPa.
- **Tolerances and finish:**
  - "GENERAL TOLERANCE: JOINERY ±0.5, OVERALL SIZES ±1, UNLESS NOTED"; diagonal ±1.
  - Finish: Osmo Polyx-Oil 3032 clear satin, 2 coats. Pads go on after oiling.
- **Title block:** REV B FOR CONSTRUCTION + "SITE-MEASURE BEFORE CUTTING". Tables ≥2.0 mm text, notes ≥2.5 mm.

## 3) Code map and build
- `ct_model.py`:
  - constants;
  - PARTS (+ PART_BOX), RAIL_FOOT (mitred footprints), NOTCH, GRAIN per part;
  - JOINTS, DRY_JOINTS, TENSION_JOINTS, `_reach` connectivity;
  - GLIDES_BY;
  - the tip calculation (`_TIP_M`, TIP_GATE_OK / TIP_GATE_TEXT);
  - CUT rows and assembly-step text (steps 8, 9a, 9b).
- `ct_draw.py`: part drawing, iso, and a CT-only title block hook (pattern from wr_draw.py: a Drawing.frame monkeypatch scoped to FWD-04).
- The sheet masters: the part key lives only on 04A and the cut list only on 04D; 04C and 04E refer to them.

| Sheet | Contents |
|---|---|
| 04A | GA: plan, front and end elevations, sections A-A / B-B, iso, part key, checks |
| 04B | Joinery details: glass/rebate det 3, leg/board det 4, tongue/housing det 6, det 9 leg-S1, det 12 |
| 04C | Exploded assembly + det 17 / 17A (K mortises) |
| 04D | Cut list (grain length = L) + hardware schedule |
| 04E | Joint schedule, assembly steps, det 21 leg-rail, det 25 Domino |

- Build: `cd "A:/AUTO CAD/projects/furniture_working_drawings" && "C:/Program Files/Git/bin/sh.exe" build.sh 04_coffee_table/FWD-04A`, then `fwd_lint.py 04_coffee_table/FWD-04A`.
  Pass = `QC 10 {} | AUDIT [0, 0] | DWG True PDF True` and `LINT TOTAL 0`.

## 4) Traps that cost time
- **Agents changed engineering silently.** Marking the K tongues dry dropped the tip from 79 to 49 kg. Re-run the model after each edit; `assert TIP_GATE_OK` is now in place.
- **K1/K2 glue wording flip-flopped** over 3 rounds across 04B/C/D/E. Final:
  - K1 "GLUED IN B1 + LEFT RAIL HOUSING";
  - K2 "GLUED IN B2; SCREW 4x40 IN SLOT TO RAIL".
  - Keep one model string and reuse it everywhere.
- **Assembly order was unbuildable** (R8): the frame was set before the tongues. Working order:
  1. L-planks Domino'd to S1.
  2. K1/K2 glued into the block mortises.
  3. Blocks Domino'd to S2.
  4. Frame lowered LAST onto the notches + tongues.
  5. K2 screw from below.
- **Contradictory pad text:** "on pads" vs "no pad". Boards sit 2 below the glass with NO pad; pads are only on the rail ledge and block tops.
- "GLASS 4 MM UNDER REBATE" was read as "drop 4". Write "4 SMALLER THAN OPENING (2 EACH SIDE); TOP FLUSH".
- **Cut list:**
  - L must be the grain length (S1 535 x 290, not 290 x 535);
  - tongue T is computed from the model, not typed (K was wrong at 15 vs 30).
- `1/L^3` renders as "1/L": `^` is an MText control code. Write "L CUBED" or escape it.
- **Floating labels:** labels pushed off the frame or into the air in 04E det 21 / 04C det 17 were moved into the view's ptitle subtitle.
- **Exploded view (04C):**
  - explode along the assembly axes;
  - explode glued sub-assemblies (S1 + T1 + T3) as one unit;
  - draw the glass if G1 is ballooned;
  - fill the empty lower half.
- **A-A dims:** "10" and "20" overlapped. The B cut line ran through the "70" dim. Extension lines ran through the block and read as edges. Keep cut lines at the view ends only and dims outside the frame.

## 5) QC and review lessons
- **Scores by round:** R7 7.0 (capped by B2 glue), R8 7.0 (capped by assembly order), R9 8.0, R31 8.1, latest 8.2.
  - Caps come from buildability, not drafting. Fix the joinery logic before polishing.
- **Recurring reviewer finds:**
  - the same value differs between views (det 12 Y291 vs A-A 290; 29 vs 29.5);
  - unhatched cut parts (rails, K1 end grain);
  - leaders ending mid-solid or in the air;
  - no detail for a joint the tip check relies on (leg-S1 Dominos);
  - butt rails drawn where the frame is mitred;
  - a fill colour not in the legend.
- **Open at pause (R44):**
  - det 25 B2 Domino width direction;
  - 29 vs 29.5 text;
  - det 17 "15.5" in the title;
  - det 14 chain reading 61 (should be 7.5/13.5);
  - K2 slot position/driver note;
  - draw det 17A K2.
- A joinery fit audit (owner request) found zero-clearance housings and slab cross-grain restraint. Fixes:
  - housing +0.2/+2.5;
  - notch +0.3;
  - S1_GAP 5;
  - B2 dry slots.

## 6) One-pass recipe
1. Read the photo zone by zone. Fix the sizes in ct_model.py.
2. Choose joints for buildability first. Write JOINTS, DRY_JOINTS, clearances, assembly order and asserts before any drawing:
   - all joints touch;
   - tension-tied;
   - tip ≥60 kg;
   - mitre and insert walls;
   - glass and rail stress.
3. Put every shared phrase in the model (glue/dry per part, glide, finish, tolerance, glass text). The sheets only quote it.
4. Draw 04A..E from the model. The cut list and schedules are computed. The part key lives on 04A only, the cut list on 04D only.
5. Build in sequence, lint, then render with fitz (110 dpi + 200 dpi quarters). Check:
   - every value across views;
   - leaders;
   - hatches;
   - that the exploded view follows the assembly order.
6. Get an opus-reviewer score. Fix MUST items (caps first). Rebuild. Run pack.py to refresh FINAL_CT-01 + the FULL_SET pdf. Send first, with an honest score.

### rishicad-furniture-working-drawings/references/LEARNINGS_furniture_working_drawings_4pc.md
# LEARNINGS: furniture working drawings, 4 pieces (BD-01 bed, WR-01 wardrobe, TV-01 TV wall, CT-01 coffee table)
Source chat: furniture sets side session (parent local_3c8ea30f). Project: `A:\AUTO CAD\projects\furniture_working_drawings`.
State on 17 Dec 2026: PAUSED by the owner. Latest independent scores: TV 8.6, WR 8.3, CT 8.2, BD 7.3. The 9.5 target was NOT reached.

## 1) Owner rules
- "MANY MANY THINGS ARE WRONG FIX THOSE". The owner reads every sheet. Small drafting faults count.
- "FIX AL 4 FURNITURE MAKE THEM SCORE ATLEAST 9.5 OUT OF 10 AIM IS 10 ... DO EVERYTHING AUTONOMUSLY SHARED ONLYY AFTER YOU ACHIEVE GOAL". Work without asking and share only when the target is met. Report honest scores.
- "REACH AND TARGET IS 10 OUT OF 10 AND THEN SHARE ALL 4 SPECAILLY COFFEE TABLE". The coffee table is the priority deliverable.
- "max i can give you 60 min for all to score 9-9.5". Time boxes are real: deliver at the deadline with honest scores, even when below target.
- "coffe table i feell is wrong it has joinery to fit". Joinery must physically fit: clearances, glue vs dry joints, wood movement, assembly order.
- Mattress: "WAKEFIT MEMORY FOAM 6,6 INCHES BY 6 FEET". Then: "resize the whole bed to fit a 72 x 78 in, 8-inch Wakefit mattress."
- "Keep as drawn". When the owner locks something, do not redesign it.
- "PAUSE" means stop all agents at once. "WHEN I SAY RESUME FROM HERE" means save a resume memory and the notes.
- Global rules applied to these sets:
  - curves are true arcs;
  - every item is a block;
  - the DWG stays editable;
  - black linework;
  - no overlaps or extra lines;
  - change only what was asked;
  - do a critical check before sharing;
  - never claim an unmeasured score.

## 2) Values and standards
- Units are mm, with ft-in given in dual dimensions (fwd_common.ftin, fwd_common.dual). Workshop: Indian joinery shop.
- Minimum text height: table 2.0 mm, notes 2.5 mm (fwd_common.TEXT_MIN). Leaders: dot at the target, landing within 1.0 mm of ink on their own part.
- Title block status, all sheets: owner sign-off. The wardrobe was REV C FOR CONSTRUCTION, and its 02G list is REV E.
- **Bed BD-01** (bed_model.py, hydraulic lift-up box bed):
  - Old mattress: M_KG 25, MH 152. New target: Wakefit 8 in, 72x78 in = 1829 x 1981 x 203 mm, about 42 kg. The resize was NOT finished.
  - Gas spring: SPRING_N 675, F1 540 N. Closed ratio 0.882; hold-open 1.267. Lid balance band: about 34-48 kg mattress.
  - Struts: STRUT_X 115 (spring band 104-126). STRUT_A (1667, 85), STRUT_B (930, 319). Slats at pitch 70, gap 7.
  - Brackets: S19 angle (horizontal leg 10 thk) and S14 plate (z 287-327), each with 2 vertical edge welds.
  - Stress is taken as the maximum over the opening sweep: S19 44.6 MPa, S14 56.6 MPa; welds 35.7 and 32.7 MPa.
  - Ball stud M8: confirm its side-load rating with the supplier.
- **Coffee table CT-01** (ct_model.py):
  - Tip load is 79 kg at the BACK-RIGHT corner. `assert TIP_GATE_OK` gates the build.
  - DRY_JOINTS = {("LB-B","SL-L")}. K1 is glued in B1 and in the left rail housing R2b (29.5x20x70). K2 is glued in B2, dry in the back-rail housing (88 long), with 1 screw 4x40 pan head + washer up through the K2_SLOT 5x13 slot into R1b, "snug not tight".
  - K tongues are set 15.0 proud with a gauge block. Mortises 70.5x20.2x15.5 (K1) and 80.5x20.2x15.5 (K2).
  - Mitre Domino 5x30x19, laid flat, at z 330/352. Leg to rail: face glue + 2 screws 4x50, counterbore 10x10 + teak plug 10.
  - DF500 Domino depths: 8x40 = 25/20, 10x50 = 25/28. Leg insert Ø12x16, wall 9.
  - S1_GAP 5; SLAB_ROUGH_T 90; CUT_AA_Y 291; hardware CH8/CH9/CH10.
- **Wardrobe WR-01** (wr_model.py):
  - HDHMR 850. Loft clearance LOFT_CLR_LO/HI 244/262. F2_A/F2_B 1194/1794.
  - Mirror WH34 350x1600. WH40 angle cleat, WH41 shim, WH42 biscuit, WH43 groove. DB1 driver box.
  - Finishes: WN-01 walnut on M2 tall; BWP-01 for the loft. Placeholder quantities are accepted as defaults.
- **TV wall TV-01** (tv_model.py):
  - SETOUT_SCALE 12.5. C2 is "HOUSED + SCREWED; C2A GLUED".
  - Battens to brick: TH4 nylon anchor + screw. N1/T7 battens butt, with 2 screws through the batten.
  - AV riser 1170, chased up x 1850 (leg 3). VESA 400.

## 3) Code map and build
- Engine: cadkit (`A:\AUTO CAD\cadkit`, own venv). Shared helpers: `fwd_common.py`
  - drawing helpers: ftin, dual, block, rect, rrect, rrect4, hrect, rot, text;
  - panel(notes), table(rows -> real columns), swatch_fn;
  - frame_info, place(view at scale + paper xy), ptitle(view title bubble);
  - iso_pt/iso_boxes (isometric), texture, mirror_y, out_path;
  - snap_leaders(max 6 mm, min 0.4 mm).
- Per set: `<x>_model.py` (all dimensions, hardware, engineering asserts: ONE source of truth), `<x>_draw.py` (part drawing functions + title block), and `FWD-0XY/gen.py` (one per sheet).
- Wardrobe also has `int_sheet.py`, the shared interior-elevation helper for 02H/02J.
- Sheets:
  - Bed: 01A GA, 01B, 01C, 01D, 01F, 01G (brackets det 14, S18 det 15).
  - Wardrobe: 02A..02K (no 02I).
  - TV wall: 03A, 03B, 03C, 03E.
  - Coffee table: 04A..04E.
- Build ONE sheet in the foreground (Bash timeout 600000):
  `cd "A:/AUTO CAD/projects/furniture_working_drawings" && "C:/Program Files/Git/bin/sh.exe" build.sh 04_coffee_table/FWD-04A`
  Pass when it prints: `QC 10 {} | AUDIT [0, 0] | DWG True PDF True`.
- Lint: `"A:/AUTO CAD/cadkit/.venv/Scripts/python" fwd_lint.py 04_coffee_table/FWD-04A`. Pass = `LINT TOTAL 0`. It checks off-frame, leader-in-air and empty-view, which cadkit QC misses.
- Packaging: scratchpad `pack.py` copies the FWD-* DWG/PDF files into `FINAL_<code>/` and merges `<code>_FULL_SET.pdf`. Re-run it after any rebuild; the FINAL folders go stale silently.
- Before editing, back up as `*_pre_R<n>.py`. Many are already in each set folder; restore from them when an agent is killed mid-edit.

## 4) Traps that cost time
- **build.sh serialises on `.build.lock`** because Core Console shares C:\...\Temp\kit_plot.scr. Parallel builds once plotted FWD-02C into 04A.
  - Never run builds in parallel.
  - Never delete the lock unless it is truly stale.
  - A hung accoreconsole holds the lock: taskkill only your OWN PIDs.
- **Transient failures:** a `PermissionError` on kit_plot.scr, or `DWG False`, is transient. Use a retry loop: up to 5 tries, sleep 30-40 s.
- **Locked PDF:** a `PermissionError` on the sheet PDF (e.g. FWD-01A_bed_GA.pdf) means the PDF is open in a viewer. Close it or skip that sheet.
- **Agent context:** agents run out of context at about 270-350k tokens. Give one sheet or a small item list per agent.
  - The context-mode hook swallows Bash output: use context tool for anything long.
- **Agents flip-flop on text.** K1/K2 glue wording changed across 3 rounds. Fix the wording ONCE in the model as a shared string (SPRING_TXT pattern) and quote it on the sheets.
- **Engineering "fixes" by agents can break gates.** Marking the CT tongues dry dropped the tip load to 49 kg. Re-run model asserts after every model edit.
- **Wardrobe split-chain helper:** it put dimension text on the wrong spans. It was reverted to int_sheet_pre_R39 (02H 7.5 and 02J 7.0 with the split version). Kept as int_sheet_R42_split.py; do not reuse it.
- **Text that will not fit:**
  - a "cell too wide" table error means shorten the text (S17 "STUD ON S19 (01G)", HW1 "GAS SPRING F1 %d N");
  - labels pushed off the frame should move into the view's ptitle subtitle (CT det 21, det 17);
  - small dimensions overprinting at a coarse scale: write the x ranges into the labels instead (BD 01B det 6 at 1:4).
- **Python format traps in gen.py:**
  - f-strings or %-format inside quoted labels cause syntax errors (01G line 31);
  - a tuple must match the %-specifiers (01G line 61).
- **Air leaders:** retarget the leader to a real edge (WR 02D: `H2.label((-T, -300), ...)`). Do not just shorten it.
- **Gas spring side view:** the bed_model `_segd` had no crossing test, so a spring crossing link 1 was missed. Add geometric clash asserts.

## 5) QC and review lessons
- QC 10 + lint 0 is NOT a drawing score. QC misses:
  - view-on-view overlap;
  - dimension text on the wrong span;
  - crowded chains;
  - leaders to the wrong part;
  - wrong values;
  - joinery that cannot be assembled.
- Always render the PDF with pymupdf (cadkit venv, `import fitz`): full sheet at 110 dpi plus 4 quarters at 200 dpi into the scratchpad. Look at every quarter.
- Independent review: read-only `opus-reviewer` agents, one per set, given the renders and model files, not your conclusions.
  - Each fresh review finds NEW real issues, and scores moved only about 0.3-0.8 per round.
  - Plan 3+ rounds per set to reach 9+.
- Recurring reviewer findings:
  - the same value differs between sheets (e.g. det 12 Y291 vs A-A 290; 29 vs 29.5);
  - a detail scale is mislabeled (2:1 drawn, 1:1 stated);
  - schedule quantity ≠ drawn count;
  - hardware has no fixing spec;
  - assembly steps are missing;
  - an empty bottom on a sheet (02G);
  - a duplicate leader dot.
- A joinery fit audit (owner request) found zero-clearance joints and wood-movement errors. Give each joint glue/dry, clearance, and the fixing order.
- Score honestly, per set, from the latest fresh review only.

## 6) One-pass recipe (from scratch)
1. Read the owner brief and any reference images. Fix the key inputs first: mattress size and weight, room wall, loads. Write them in `<x>_model.py` as constants.
2. Put ALL dimensions, hardware schedule, joint list (glue/dry, clearance, fixing), assembly steps and engineering checks in the model, with asserts:
   - tip load;
   - spring balance band;
   - bracket and weld stress over the full sweep;
   - geometric clash between moving parts.
   - Shared text strings live in the model too.
3. `<x>_draw.py`: one function per part/view and a title block, using fwd_common helpers only (blocks, true arcs, black, TEXT_MIN).
4. One gen.py per sheet:
   - views with `place()` and titles with `ptitle()`;
   - one `place_labels` per view;
   - tables built from the model (quantities computed, never typed);
   - notes in `panel()`;
   - `snap_leaders()`.
5. Build each sheet in sequence with the retry loop, then lint. Fix to `QC 10 / AUDIT [0,0] / LINT 0`.
6. Render with fitz (110 dpi + 200 dpi quarters). Self-check for:
   - overlaps;
   - dimension spans;
   - leader targets;
   - cross-sheet value consistency;
   - joinery that can be assembled.
7. Send one opus-reviewer per set, with small fix agents per sheet (one file each, with a backup first). Repeat until 9.5 or the time box.
8. Run pack.py to refresh FINAL_<code>/ and the FULL_SET pdf. file send with the coffee table first, giving honest scores and what is still open.


## SKILL: rishicad-hemmerle

# rishicad-hemmerle

Sources (read-only): `A:\SKETCHUP\Hemmerle_Exhibition\` (hemmerle_build_v1..v15.rb, hemmerle_run_v15.rb, hemmerle_enscape_v14/15.rb, hemmerle_vray_*.rb, hemmerle_render_v10.rb, ENSCAPE_LIGHTS steps, result JSON, notes). v15 is the final build. Full research (method, settings, traps): `references/HEMMERLE_LANDSCAPE_SOURCES.md` (Hemmerle sections 1-3).
Memory: exhibition-aisles-6ft.md; owner-likeness-figure-limits.md. The `hemmerle` chat set (claude-mem search for "Hemmerle") was not available in this session.

## Owner rules
- The owner's drawn layout is the design. Keep every console, shape, count and arrangement exactly. Never delete or reshape displays to gain space.
- Every walking path and console-to-console gap is at least 72 in (6 ft). If it does not fit, grow the room, never change the centre. (v2 met 72 in by deleting an inner vitrine ring; rejected.)
- Report a measured aisle table with the build.
- Plan references: owner plan 3e351680 (v3), elevations 7118b2fa, plan 922d2d8f (v7 onward: security locker room, VIP pantry-bar lounge, ellipse craft table, aimed lighting).
- Room v15: 45'-0" x 72'-0", ceiling 10'-0" (W=540, D=864, CH=120 in).
- Layers (16 tags): Facade, Wall Left, Wall Right, Wall Back, Rooms, Floor, Lattice, Lattice Right, Vitrines, Plinths, Central, Furniture, Ceiling, Lighting, Planters, Graphics.
- Materials: real scanned library (Poly Haven CC0 under `_materials/polyhaven`, baked tints). Jewels: claw-set gems, cut stones; owner rejected slender mounts (v9) and cream marble drum (v11 render).
- Owner-figure (likeness 3D) work was stopped by the owner on 2026-12-05 after about 24 hours. Final kept file: `A:\SKETCHUP\Hemmerle_Exhibition\owner_figure\img3d_v17\Owner_Figure_v17.skp` (build_v17.ps1). Do not restart it without new inputs.

## Version history (what each fixed)
- v1: one-run generator, 25 x 40 x 10 ft, inches, origin front-left outer corner, entry Y=0.
- v2: 72 in circulation rule (rejected: reshaped the centre).
- v3: owner plan and elevations reproduced; room enlarged so every gap is 72 in or more.
- v4: plan lattice restored; lit cases.
- v5: richer collection, cut gems, risers, engraved plaques.
- v6: set stones; left-wall heritage; free plinths and screens; darker palette.
- v7: owner plan 922d2d8f (security locker room, VIP pantry-bar lounge, ellipse craft table).
- v8: jewellery display scale, contrast and light.
- v9: fixes from Gemini review 4.2/10: slender mounts, claw-set gems, glare strips.
- v10: fixes from Gemini review 4.6/10: dark velvet, seamless malachite, smoked walnut.
- v11: LIGHTS layer, lighting-plan sheet, scene data for Blender and V-Ray.
- v12: cones; V-Ray tint fix (tinted textures written with tint; cream-marble drum was the bug); LED strips and coves as self-illuminated V-Ray materials with GI.
- v13: same material and glow fixes as v12 (header copied; other changes ASSUMED).
- v14: best-effort Enscape data; V-Ray lights saved in model.
- v15: room 45 x 72 ft; V-Ray lights as components on two tags; V-Ray auto exposure on; ARCHITECT AI render hook stands down on this model; baked textures (`textures_v15/index.json`).

## Build method (v15)
- Module HemmerleV15; constants block lines 11-52 (paths, radii, INNER/OUTER vitrine arcs, PLINTHS, SCREENS, DESK, CRAFT, MIN_AISLE = 72.0, TAGS).
- `run(done)`: erase, tags, one start_operation; each step through `stage(name)` logs ok or FAILED and continues. Order: materials, components, shell, lattices, vitrines, plinths, central, furniture, rooms, planters, graphics, headers, layers, lighting, ceiling, hero jewellery, commit, views, closeups, lighting plan, LIGHTS view, scene data, slab probe.
- Helpers: grp, place (instance with transform), defn (softens curves), hood_box and hood_ring (glass as 0.4 in walls).
- Launch hidden via run_wait.ps1; hemmerle_run_v15.rb uses UI.start_timer(8) and writes errors to JSON with no dialog.
- Checks in result JSON (verified): min aisle 72.5 in ("Rooms front wall <-> Lattice - Right Wall (behind plinths 1, 4)"), gate MIN_AISLE = 72.0, key all_aisles_ge_72 (build_result_v15.json:982-985). Back-room clearance: minimum 6.7 in (door leaf clear of furniture), knee 18.4 in; entries have no pass/fail field, only clear_in.
- Ring check ok false: CONFIRMED check bug, not geometry. Only failing clause is pierce == 1; pierces_other_disc = 0. Rings are concentric and level (design says "no tilted interlock"). Other clauses pass: surface clearance 9.26 in (>= 1.0), lowest 96.8 in (>= 84), extent 33.2 in (<= RC 72), top 105.2 in (< CH+SLAB 126). Source: build_result_v15.json:2189-2202; hemmerle_build_v15.rb:559-575, 521. Stale: the compliance row is hard-coded 'PASS' (rb:3495) and a comment still says "interlocking rings" (rb:1981).
- Labels stale: build_result_v15.json says "v10 - Gemini v9 fixes on v9"; rb title says "Installation v14". The build is v15 (file names and outputs).
- Enscape: CONFIRMED data written, NOT rendered. v15_enscape_result.json: saved; 18 LightRectangle, 18 LightSpot, 2 LightOmni, 5 self-illuminated materials. Steps say Enscape cannot run without its window and licence (ENSCAPE_LIGHTS_v15_steps.txt:18-19).
- V-Ray proofs ran (CONFIRMED): render_v15_central_elevC_vray.png (1,920,320 B, 2026-12-04 22:28) and render_v15_central_elevC_NIGHT_vray.png (1,797,834 B, 22:40). Caveat: lights_in_renderer empty and definitions_known_to_vray = 0 in v15_vray_result.json and v15_vray_lights_result.json: the lights may not be in the renderer. Check the PNG before claiming lit results.
- Owner figure file CONFIRMED: owner_figure\img3d_v17\Owner_Figure_v17.skp, 99,301,309 B, 2026-12-06 12:05.
- Walkthrough CONFIRMED: walkthrough_v15\hemmerle_v15_walkthrough.mp4, 68,811,366 B, 2026-12-10 14:59; also _A_piano.mp4 (74.4 MB) and _B_color_violet.mp4; per-scene clips in walkthrough_v15\clips\. Duration not checked (ffprobe would settle it).
- Cameras CONFIRMED in code: fov = min(fov, 53) for interior shots and fov = 16 for detail (hemmerle_build_v15.rb:749, 756-762). The 24 mm and 85 mm names are comments only (2*atan(12/24) = 53.1 deg; 2*atan(12/85) = 16.0 deg).
- Never overwrite earlier .skp; each version a new file name.
- Headers are stale copy-paste (trust code).

## Render settings
- V-Ray: auto_exposure = 1; spot colour temperature 2900 K; interior false so saved camera and exposure apply; proof 1600 x 900 (about 12 min); denoiser on; progressive threshold 0.004. Sun off on the renderer only (never disable /SunLight in the model; SketchUp freezes). Save VFB with apply_color_corrections true.
- Blender Cycles (hemmerle_render_v10.rb): 240 samples, 1600 x 900, view Standard; spots 4.5x watts for beams of 16 deg or less at 3500 K; 12 deg beams on jewels.
- Enscape: light data written into the model (see above); NOT rendered (needs its window and licence). Glow materials get emissive 400 general, 800 signs, 150 exit and biometric. Fallback: spot 16 deg about 2000 cd; downlights 400-800 lm.
- Architect default renderer is ARCHITECT AI Render (Cycles); Hemmerle used V-Ray and Blender.

## Traps
- Deleting elements to fix an aisle was rejected: grow the room.
- Plain save_vfb_image gives linear output: use colour corrections.
- Colour-tinted textures lost their tint in the V-Ray exporter (v11): fixed in v12.
- Disabling /SunLight freezes SketchUp.
- Ruby: no apostrophes inside single-quoted strings; ship only after load check.
- (The faces 0 counter bug is in the Aurelia verify script, not Hemmerle: it counts top-level faces only; see rishicad-landscape.)

## Recipe for a change
1. Check owner decision and the 72 in rule; read the affected version code.
2. Make a new version file (vNN+1) from the latest build; keep old .skp.
3. Run build; read result JSON aisle table, clearances and `ok` flags; fix failures by growing space.
4. Render V-Ray proof from saved camera; compare with the owner's reference; list what differs.
5. Report: measured aisle table, check results, what still differs, owner items.

### rishicad-hemmerle/references/HEMMERLE_LANDSCAPE_SOURCES.md
# Source report: Hemmerle and landscape SketchUp work (read-only research, 2026-12-18)

Paths are the owner's source files. Nothing in them was edited.

## Hemmerle version history (`A:\SKETCHUP\Hemmerle_Exhibition\hemmerle_build_vN.rb`)
- v1: one-run generator, 25 ft x 40 ft x 10 ft, inches, origin front-left outer corner, entry on Y=0.
- v2: owner rule every circulation path 72 in clear. Later rejected: it deleted a vitrine ring and reshaped the centre.
- v3: owner plan 3e351680 and elevations 7118b2fa reproduced as drawn; room enlarged so every gap is at least 72 in.
- v4: plan lattice restored; lit cases.
- v5: richer collection; cut gems; risers; engraved plaques.
- v6: set stones; left-wall heritage; free plinths and screens; darker palette.
- v7: owner plan 922d2d8f: security locker room, VIP pantry-bar lounge, ellipse craft table, aimed lighting.
- v8: jewellery display scale, contrast and light.
- v9: fixes from a Gemini review scoring 4.2/10 (slender mounts, claw-set gems, glare strips).
- v10: fixes from a Gemini review scoring 4.6/10 (dark velvet, seamless malachite, smoked walnut).
- v11: LIGHTS layer; lighting-plan sheet; scene data for Blender and V-Ray (`hemmerle_vray_v11.rb`).
- v12: cones (`hemmerle_v12_cones.rb`). V-Ray fix: colour-tinted textures written with tint (the drum rendered cream marble in v11). LED strips and coves become self-illuminated V-Ray materials with GI.
- v13: same material and glow fixes as v12 (header copied; other changes ASSUMED).
- v14: best-effort Enscape data (`hemmerle_enscape_v14.rb`); V-Ray lights saved in the model.
- v15: room 45 ft x 72 ft, ceiling 10 ft (W=540, D=864, CH=120 in, line 17). V-Ray lights saved as components on two tags; V-Ray camera auto exposure on; the ARCHITECT AI render hook stands down on this model; baked textures via `textures_v15/index.json`.
- Trap: headers are copy-pasted and stale (v15 header says v14; v15 Enscape header repeats v14; `build_result_v15.json` says "v10"). Trust code. Many .skb backups are 0 bytes; only v12, v14 and v15 have content.

## Hemmerle build method (v15)
- Module `HemmerleV15` (line 8). Constants lines 11-52: output and library paths; room and ring radii; INNER/OUTER vitrine arcs; PLINTHS; SCREENS; DESK; CRAFT; MIN_AISLE = 72.0; TAGS (16 layers).
- Units inches; origin front-left outer corner; X across, Y deep, entry Y=0.
- `run(done)` (line 1228): erase entities and pages; create tags; one start_operation. Each step through `stage(name)` (line 59) logs ok or FAILED and continues. Order: materials, components, shell, lattices, vitrines, plinths, central, furniture, rooms, planters, graphics, category headers, luxury and v6 to v15 layers, lighting, ceiling, hero jewellery, commit, look, views, closeups, lighting plan, LIGHTS view, scene data, slab probe. Writes `Hemmerle_Exhibition_v15.skp` and result JSON.
- Helpers: `grp(name, tag, parent)` (line 254); `place(d, x, y, z, tag, rot)` (line 279); `defn` (line 266); `hood_box` and `hood_ring` (lines 299-318) build glass as 0.4 in walls.
- Re-run clears and rebuilds; new file name per version; earlier .skp kept.
- Launch: `hemmerle_run_v15.rb` calls `UI.start_timer(8)`, loads and runs the build, writes errors to JSON with no dialog; launched hidden via `run_wait.ps1`.
- Result checks: `aisles_between_visitor_elements` (minimum shown 72.5 in), `back_room_clearances` (need 36 in), `rings`. One ring check is `ok: false` (tube ring clearance, about line 2201), unexplained: open.
- Cameras: interior 24 mm, vertical FOV at most 53 deg (`shoot`, line 749); details 85 mm macro at 16 deg (line 756).

## Render settings
- V-Ray: lights from the model; `/SettingsCamera` auto_exposure = 1 (`hemmerle_vray_lights_v15.rb` about line 213); spot SPOT_K = 2900 (build_v15 line 2827); interior false so saved camera and exposure apply (`hemmerle_vray_proof_v15.rb` line 37); proof 1600 x 900, about 12 min; denoiser on, progressive_threshold 0.004 (`hemmerle_vray_fix_v15.rb` line 90). Sun switched off on the renderer only, because disabling /SunLight in the model freezes SketchUp.
- Blender Cycles (`hemmerle_render_v10.rb`): 240 samples, 1600 x 900, view "Standard", per-view exposure; spots 4.5x watts for beams of 16 deg or less, 3500 K; 12 deg beams on jewels (lines 51-61).
- Enscape (`hemmerle_enscape_v15.rb`, `ENSCAPE_LIGHTS_v15_steps.txt`): UNVERIFIED as to what Enscape displays; Enscape has no script API and cannot run headless. The values are set in code (`hemmerle_enscape_v15.rb` lines 50-52): glow materials (LED, Cove, glow, Sign Gold, Exit, Biometric, lamp shade) get emissive 400 general, 800 signs, 150 exit and biometric. Light data: spot, point or rectangle with luminosity from lumens. Manual fallback: spot 16 deg about 2,000 cd; downlights 400-800 lm.
- Aurelia (`projects\aurelia_garden\PLAN.md`, `scene\build_scene.py`): Blender Cycles GPU (OptiX); 2560 px; 512 spp; AgX Medium High Contrast; warm late-afternoon sun SSW 38 deg; day and dusk cameras; 2700 K.
- Infinity (`projects\infinity_pool_terrace\PLAN.md`): photo viewpoint, 24 mm, eye 1.6 m, soffit downlights 3000 K. No render yet.
- Owner memory: default renderer ARCHITECT AI Render (Cycles) (`memory\built-in-renderer.md`).

## Materials and assets
- Real scanned materials only; cloth from the texture library via `finish(..., set:)`, tinted to photo; folds in geometry; cloth on curved or creased mesh via `Procedural::Furniture.lay_cloth!`; checked in SketchUp, V-Ray, Blender (`memory\real-materials-every-renderer.md`).
- Hemmerle material library: `ArchitectAI Models/_materials/polyhaven` (Poly Haven, CC0) with baked tints (build_v15 lines 13-14).
- Library models: `Documents\ArchitectAI Models\<kind>\` (`memory\model-library.md`). Wrong-sized or flawed models rebuilt and used (`memory\fix-not-discard-models.md`).
- Source order: Chaos Cosmos, FurniMesh, 3D Warehouse; materials Architextures or AmbientCG (CC0); identic.ai last (`memory\asset-sources.md`). Owner 2026-11-17: Enscape, V-Ray and Cosmos libraries may be used without asking; never sign in or accept EULAs for the owner.
- Forbidden: placeholder blocks as furniture (`memory\no-placeholder-blocks.md`); photo projected onto geometry (`memory\match-photo-100-percent.md`).
- Aurelia plants missing from free sources (checked 2026-12-08): areca, rhapis, plumeria, heliconia, philodendron, alocasia, iris, water lily. Never substitute silently (`projects\aurelia_garden\PLAN.md`).
- `garden_dl\`: Wikimedia Commons reference images; licences in `garden_dl\options\credits.txt` (CC0, CC BY, CC BY-SA). Attribution required if used.

## Landscape method
Aurelia garden (`projects\aurelia_garden\PLAN.md`, `garden_geom.json`, LG-02 rev P9):
- Units mm; origin garden inner SW corner; x east, y north, z up from garden FGL. Garden 45'-3" x 29'-5" clear (13787 x 8966 mm).
- Owner-confirmed 2026-12-08 (`_meta.north_facade_owner_confirmed`): north wall 15'-0"; door 8'-0" above its floor; CEO window head on 8'-0" line; sill 1'-6". Landing FFL +152 mm; pond water -75 mm; pond depth 457 mm; rock top 1676 mm; main fall lips 1372/965/533/203 mm.
- East screening wall 15'-0": ASSUMED.
- Pipeline: CAD in `A:\AUTO CAD\projects\aurelia_garden\` (cadkit) -> `garden_geom.json` -> `scene\build_scene.py` (Blender) -> `skp\build_aurelia_skp.rb` via run_wait -> `Aurelia_Garden_vN.skp`. Approved exterior: pass 9 (`memory\aurelia-garden-lg01.md`, 2026-12-10).
- SketchUp groups in v9: BUILDING, CEO_OFFICE, BEDS, LIGHTS, KOTA, FEATURE_PLANTS, WALLS, LAWN, WATER, ROCKS, SOIL, V1, PLANTS, PEBBLES, PLANT_POINTS (`skp_verify.json`).
- Photoreal AI audit 2026-12-15 (`AI_ultrareal_2026-12-15\audit_2026-12-15.md`): hero, fall, bench, top and door views failed; geometry changed. Rule: same objects, positions and framing.

Infinity pool terrace (`projects\infinity_pool_terrace\PLAN.md`): sizes per the owner (2026-11-22): pool 9'-0" x 52'-0" x 4'-0" deep; deck 17'-0"; terrace 29'-4" x 56'-8". Three open sides with catch gutters and 1100 mm frameless glass. Vertical garden at near end only. Score gate 9.5.

## Traps and fixes
- Stale headers and result labels (above).
- Plain save_vfb_image writes linear output: use apply_color_corrections true (`memory\vray-ruby-api.md`, commit 671c324).
- Disabling /SunLight freezes SketchUp.
- V-Ray exporter ignored SketchUp tint: fixed in v12.
- Aisle fix by deleting elements rejected: grow the room (`memory\exhibition-aisles-6ft.md`).
- `skp_verify_v9.json` faces 0 while groups exist: settled, not a model fault. The verify script (aurelia_garden `skp/verify_aurelia_skp.rb`, line 7) counts Faces only in top-level `m.entities`; all geometry sits inside groups and component definitions. Count faces recursively to check geometry.
- Anchored reviewer stalls at one score: use a fresh reviewer (`memory\aurelia-garden-lg01.md`).
- Sliver faces: 778 invisible faces skipped in v5 (PLAN.md pass 5).
- Ruby apostrophe inside single quotes; ship only after load check (`memory\never-ship-unloadable-extension.md`).
- Copy the model to a new name each SketchUp launch; killed SketchUp leaves a lock (`memory\photo-match-method.md`).

## One-pass recipe (summary)
Inputs and assumptions marked; read first (`memory\analyse-image-first.md`); constants block; stage-wrapped build order; tags and names; verify (aisles 72 in, clearances ok, six orbit views, IoU at least 0.85, photo score at least 9 target 9.5 via `tools\photo_match\score.py`, fresh reviewer); render (V-Ray or Cycles with colour correction); outputs (named .skp with .skb, build_result JSON with ok flags, PNGs, light JSON, log, notes).

## Source files used
- `A:\SKETCHUP\Hemmerle_Exhibition\hemmerle_build_v1.rb` .. `v15.rb` (headers; v15 lines 8-67, 226-320, 1228-1270); `hemmerle_run_v15.rb`; `hemmerle_enscape_v14.rb`, `v15.rb`; `hemmerle_vray_lights_v15.rb`, `proof_v15.rb`, `fix_v15.rb`, `hemmerle_vray_v12.rb`, `v11.rb`; `hemmerle_render_v10.rb`; `ENSCAPE_LIGHTS_v14/v15_steps.txt`; `build_result_v15.json`, `v15_vray_result.json`, `v15_enscape_result.json`, `hemmerle_v15_log.txt`.
- `A:\SKETCHUP\projects\aurelia_garden\PLAN.md`, `garden_geom.json`, `skp_verify.json`, `AI_ultrareal_2026-12-15\audit_2026-12-15.md`.
- `A:\SKETCHUP\projects\infinity_pool_terrace\PLAN.md`; `A:\SKETCHUP\garden_dl\options\credits.txt`.
- Owner memory: exhibition-aisles-6ft, infinity-pool-terrace-project, aurelia-garden-lg01, photo-match-method, real-materials-every-renderer, built-in-renderer, model-library, asset-sources, vray-ruby-api, match-photo-100-percent, analyse-image-first, exact-same-standing-order, never-ship-unloadable-extension.
- Not read in full: Hemmerle `scene_v15\`, `jewels_v15\`, `textures_v15`; Aurelia `scene\build_scene.py` and `ref\`.


## SKILL: rishicad-hvac-kitchen

# rishicad-hvac-kitchen

Full learnings: `references/LEARNINGS_kitchen_hvac_A202.md`. Owner memory: hvac-reference-hul (HUL rules: 1 TR per 100 sq ft, 1 collar = 1.5 TR, FCUs over washrooms, legend) and hvac-studio-project.

## Owner rules (quoted where known)
- Kitchen: "no ducting in kitchen". Kitchen, veg prep, wash-up, stores, WCs and garbage are not air-conditioned. WCs have no supply, only exhaust fans EF-1..5. KU-2 and KU-3 removed; dry store, receiving and corridor only ventilated; KU-1 is a wall split for staff dining.
- Kitchen split into two pages: 13A plan with every dimension, each room's use, L x W and area; 13B equipment with each item's use, appliance, L x W x H, services, station, the cook-line section and a key plan.
- Never move equipment or walls. An aisle that fails is OWNER OPEN, never fixed by moving things.
- HVAC: "do it in professional way". Duct goes one side only. Trunk steps down 4 in after every 2 outlets. FCUs placed straight, aligned to walls, not too big. Hidden linear grilles; no visible diffusers.
- No duct or slot over the central tree opening.
- Pods: floor tower AC behind each pod (TA-1..6, 2 TR each).
- Supply from the ceiling edge: FCUs and ducts sit in the 3'-0" plenum above the GRG edge; slot supply in the GRG edge (ADPI: cove sidewall throw failed, so supply moved to GRG edge).
- VRV: 3-4 units, not many small outdoor units; two VRVs on the lower WC roofs; pair each indoor unit with nearest VRV to cut copper.
- Earlier: outdoor units outside glazing, red grills removed.

## Load rules
- Cooling: 1.5 TR per 100 sq ft x 1.20 buffer = 1.8 TR per 100 sq ft (Jaipur), applied once (S13_RATE).
- Collars = room load / 1.5 TR. Unit TR = load + outside air. About 400 CFM per TR. Fresh air about 15% of supply.
- Supply slots: n = min(6, max(2, ceil(cfm / length / 70))); 50-70 CFM per ft per slot. Throw L' = L + (H - 9) = 32 ft. ADPI cap per zone: cap_sf = 1.5*32/0.19*L/304.8/400*0.85/(S13_RATE/100); cells over cap reassigned.
- Return: bar slot in cove soffit at +8'-0", sized at 500 FPM net of pods (pods buffered 457 mm); bars capped at 18"; extra to a low grille. FCU-3 needs 2,620 CFM (7.5 sq ft grille).
- Ceilings: slab +25'-0"; GRG +22'-0" walls, +24'-0" tree; plenum 3'-0" edge, 1'-0" at tree; sealed rooflight over tree; cove bulkhead 4'-6" x 2'-0", underside +8'-0".
- Ducts: main 20" in plenum stepping 4" every 2 outlets.

## VRV and totals (VANA)
| Unit | Position (mm) | Location | Load |
|---|---|---|---|
| VRV-1 | (4980, -5760) | staff WC roof | 27 TR / 34 HP |
| VRV-2 | (25950, -4850) | guest WC roof | 25 TR / 32 HP |
| VRV-3 | (23700, -21700) | outside S glazing | 35 TR / 44 HP |
| VRV-4 | (41300, -16800) | outside E glazing | 31 TR / 39 HP |
- Total: 8 FCU + 6 TA + 1 KU = 103.1 TR load; 118 unit TR; 47,200 CFM.
- Pairing: Manhattan distance. VRV schematic table on 13 (NTS).
- Open: WC roof structure under VRV-1 and VRV-2.

## Kitchen (VANA)
- Hood H-01 22'-5" x 5'-10", underside +6'-6", 9,000 CFM canopy. MAU-01 front make-up. KEF-01 exhausts through 3 rear spigots to KE-1 riser.
- Aisle minimum 3'-6" (cook line 4'-0"). K14-K04 at 2'-9" = FAIL, OWNER OPEN; no space for combi oven.
- SS dado to 7'-0"; work top 2'-10".
- Pod floors and pond as in the plumbing and RCP skills.

## Scales
- VP3-13: HVAC 1:60; GRG edge 1:50; VRV schematic NTS. 13A at 1:30. 13B key plan 1:30, cook line 1:20.
- 11F and 11G 1:40 (11G details 1:20). 11H 1:25 (details 1:20).

## Code map (VANA)
- `sheets_d.py` (shared; edit only s13*, _s13*, s13a, s13b): data `S13_FCU`, `S13_FCU_PTS`, `S13_TRUNKS`, `S13_SLOT`, `S13_POD`, `S13_COLS`, `S13_VRV`, `S13_SERVES`, `S13_NOAC`, `S13_NOCOOL`, `S13_HOOD`, `S13_KE*`, `S13_MUA`, `S13_EF`, `S13_ROOF`; flags `S13_GRG_SUPPLY=True`, `S13_POD_RIM=False`, `S13_COVE=True`.
- Functions: `_s13_calc()` (zones, loads, CFM, slots, return), `_s13_pair_vrv()`, `_s13_cu` (dashed copper), `_s13_chase`, `_s13_draw`, `_s13_lab` (label placer avoiding d._s13_boxes), `_s13_cove_section`, `_s13_vrv_schematic`. `s13()`, `s13a()`, `s13b()`; `S13A_*` data for 13A/13B rooms, uses, stations.
- `sheets_g2.py` (sections): execs A202 source text from `def zone_text` to `if ONLY in` with string replacements (RIBS SPRING to GRG AT WALL; POD 3 label), rescales details by S/20; `_page()` draws 6'-0" figures; sheets s11f (SECTION_CC, 1:40), s11g (SECTION_EE, 1:40, bridge details), s11h (SECTION_FF, 1:25). Wrap SK.Sec.text once to h >= 2.5.
- Build: `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 13 13A 13B 11F 11G 11H` (background). JPG: PyMuPDF `fitz.open(pdf)[0].get_pixmap(dpi=150)`.

## Traps
- Shared sheets_d.py: re-read before each edit; exact replacements with assert count == 1; never line-number sed; never rewrite.
- Heredoc quoting: `\\"` in raw strings breaks heredoc edits; do replacement on a slice in Python.
- DXF block-lift for sections failed (DIMENSIONs did not import). Always exec the source method as sheets_g2 does.
- One build at a time (MemoryError killed one).
- Pod slots removed: FCU-3 and FCU-8 overloaded; fixed with tower ACs plus zone cap.
- Supply and return together short-circuited: return moved low to the cove soffit.
- At MIN_TXT 2.5, tables drafted at 1.8 mm overflowed: widen columns about 1.35x and row_h 4.7; drop columns with no information (LOCATION).
- Scale bar tick text is always struck by its own lines at 2.5 mm: omit it and state scale in the title.
- 13B keeps one duplicate entity (unknown source; not text).

## Recipe
1. Read the skill, the coordinator brief, and the S13_* data. Change only data for owner-value changes.
2. Edit constants with exact-string patches (assert count == 1).
3. Run run.py 13 13A 13B 11F 11G 11H in background, one call.
4. Grep log for QC and `^    ('`. Fix each finding by shortening text, moving an anchor, or widening a column. Never shrink text below 2.5 mm.
5. Render previews at 50 dpi and check by eye; export JPGs at 150 dpi.
6. One line per sheet (scale, QC, AUDIT) plus open owner items.

### rishicad-hvac-kitchen/references/LEARNINGS_kitchen_hvac_A202.md
# LEARNINGS: kitchen, HVAC and A-202 section pages (VP3-13 / 13A / 13B / 11F / 11G / 11H)
VANA pure-veg fine-dining restaurant, C-Scheme Jaipur, plan R185. Status 2026-12-18 (R6): QC 10 on five sheets, 9.9 on 13B; AUDIT 0 on all.

## 1. Owner rules and preferences (owner's words in quotes)
### Kitchen
- "NO DUCTING IN KITCHEN". "REMOVE AIR CONDITIONING FROM KITCHEN". The kitchen, veg prep, wash-up, stores, WCs and garbage are not air-conditioned (S13_NOAC, S13_NOCOOL).
- WCs: "NONE IN WASHROOM", so no supply there, only exhaust fans EF-1..5.
- KU-2 and KU-3 removed ("remove ku 2 and ku 3 from kitchen"). The dry store, receiving and corridor are only ventilated. KU-1 is a wall split for staff dining.
- Split the kitchen out: "make 2 seperate page add each and every dmensions ... micro otg oven tandoor etc ... length width etc".
  - 13A is the plan: every dimension, plus each room's use, L x W and area.
  - 13B is the equipment: each item's use, appliances, L x W x H, services and station, plus the cook-line section and a key plan.
- "realign drawing and content on pages, remove extra non necessary content": less write-up, few legends, plans enlarged.
- Never move equipment or walls. An aisle that fails is reported as OWNER OPEN, never fixed by moving things.
### HVAC
- "DO IT IN PROFESSIONAL WAY NOT MY WAY". "DUCT GOES ONE SIDE ONLY". "After every 2 outlets it gets shrunk by 4 inches" (stepped reducing trunk).
- "ISNT FCU LOOKING TOO BIG"; "PLACE FCU STRAIGHT" (aligned to walls). FCUs went from 6 to 8 ("Split to 8 units").
- Central tree opening: "THIS CAN NOT BE MADE AS WE HAVE CENTRAL OPENING OF TREE". No duct or slot over the tree.
- "I WANT HIDDEN LINEAR GRILLS". No visible diffusers.
- Pods: "remove pod slots", then "Tower ACs behind pods". Each pod gets a floor tower AC (TA-1..6, 2 TR each).
- Heights: "25 ft (GRG 22/24 ft)". "Supply from ceiling edge": FCUs and ducts sit in the 3'-0" plenum above the GRG edge, with slot supply in the GRG edge.
- Outdoor units: "add 3-4 vrv instead of this much outdoor units". Place "the 2 vrv above guest washroom and staff washroom as that roof is lower".
- Pairing: "attach the closest ones to closest vrv as it'll reduce the cost of copper piping".
- Asked for "more clear image and brief which connects where", which led to the VRV schematic table on 13.
- Earlier: "Turn and shift outdoor unit outside the glass glazing and remove those red grills".
### General (all sheets)
- ft-in units, every item a block, anything not in the source marked ASSUMED.
- Change only what is asked. Report scores honestly. Minimal monochrome.
- R6: "enlarge the plans and all text, legends and tables so they read in print without zooming".

## 2. Values and standards used
### Load
- Cooling 1.5 TR/100 sq ft x 1.20 buffer = S13_RATE 1.8 TR/100 sq ft (Jaipur), applied once.
- Collars = room load / 1.5 TR (owner's HUL sheet: 1 collar = 1.5 TR). UNIT TR = load + outside air.
- CFM about 400/TR. Fresh air about 15% of supply.
### Supply slots
- n_slots = min(6, max(2, ceil(cfm / length / 70))), so 50-70 CFM/ft per slot. Size 2-6 slot.
- Throw L' = L + (H - 9) = 32 ft. ADPI cap per zone: cap_sf = 1.5*32/0.19*L/304.8/400*0.85/(S13_RATE/100).
  - Cells over the cap are reassigned to the next slot that has spare throw.
- Pods are excluded from FCU zones (PODS_). Their load goes to the tower ACs.
### Return
- Bar slot in the cove soffit at +8'-0", sized at 500 FPM over the cove length net of the pods (pods buffered 457 mm).
- Bars are capped at 18"; any extra goes to a "+G" low grille. FCU-3 needs 2,620 CFM, a 7.5 sq ft grille. FCU-8 bar is 17".
- RA riser chase sits on the room face of the nearest column (_s13_chase).
### Ceiling and plenum
- Slab soffit +25'-0". GRG +22'-0" at the walls, +24'-0" at the tree.
- Plenum 3'-0" at the edge, 1'-0" at the tree. Sealed rooflight over the tree.
- Cove bulkhead 4'-6" W x 2'-0" D; underside +8'-0", top +10'-0"; stops 1'-6" short of each pod rim.
- Ducts: main 20" in the plenum, stepping down 4" every 2 outlets.
### VRV (Manhattan-distance pairing)
| Unit | Position (mm) | Location | Load |
|---|---|---|---|
| VRV-1 | (4980, -5760) | staff WC roof | 27 TR / 34 HP |
| VRV-2 | (25950, -4850) | guest WC roof | 25 TR / 32 HP |
| VRV-3 | (23700, -21700) | outside the S glazing | 35 TR / 44 HP |
| VRV-4 | (41300, -16800) | outside the E glazing | 31 TR / 39 HP |
- Total 8 FCU + 6 TA + 1 KU = 103.1 TR load, 118 unit TR, 47,200 CFM.
### Kitchen
- Hood H-01 is 22'-5" x 5'-10", underside +6'-6", with a 9,000 CFM canopy. MAU-01 is front make-up; KEF-01 exhausts through 3 rear spigots to the KE-1 riser.
- Aisle minimum 3'-6" (cook line 4'-0"). K14-K04 is 2'-9": FAIL, OWNER OPEN. No space for a combi oven.
- SS dado to 7'-0". Work top 2'-10".
### Pods, pond, levels
- Pod floors: P1/P2 +1'-6", P3 +2'-0", P4-P6 +2'-6". Canopy rim 7'-6", crown 8'-0" above each pod floor.
- Pond 2'-0" deep (bed -0'-9", water +1'-3"), 150 x 50 limestone coping. Hall FFL +0'-6", walkway +1'-0".
### Scales (R6)
| Sheet | Scale |
|---|---|
| VP3-13 | HVAC 1:60, GRG edge 1:50, VRV schematic NTS |
| VP3-13A | 1:30 |
| VP3-13B | key plan 1:30, cook line 1:20 |
| VP3-11F, 11G | 1:40 (11G details 1:20) |
| VP3-11H | 1:25 (details 1:20) |

## 3. Code map
### Folders and build
- Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`.
- Build: `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 13 13A 13B 11F 11G 11H`. Output goes to `<code>/<code>_<NAME>.{dxf,dwg,pdf}` plus `_QC.json`.
- JPG export: `fitz.open(pdf)[0].get_pixmap(dpi=150).save(jpg, jpg_quality=90)` into `Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`.
- sheetlib (read-only):
  - `K.sheet(num, drawing, scale_txt, notes, status, scale=)`, `K.Mini(px, py, scale)`, `P()`.
  - `tp`, `table(d, x, y, title, headers, rows, widths, aligns, h, row_h, bold_last)`, `para`.
  - `K.finish`, `K.human(d, x, y, k, label)`, `K.north`, `K.scalebar`.
  - R6: TB_SHIFT=41 (no title column), drawing area about 811 x 574 mm, MIN_TXT 2.5 enforced.
### sheets_d.py (shared file; edit only s13*, _s13*, s13a, s13b)
- Data:
  - `S13_FCU` (tag, rooms, position, duct), `S13_FCU_PTS`, `S13_TRUNKS`, `S13_SLOT`, `S13_POD`, `S13_COLS`.
  - `S13_VRV`, `S13_SERVES`, `S13_WHERE`, `S13_SHORT`, `S13_NOAC`, `S13_NOCOOL`.
  - `S13_HOOD`, `S13_KE*`, `S13_MUA`, `S13_EF`, `S13_ROOF`.
  - Flags: `S13_GRG_SUPPLY=True`, `S13_POD_RIM=False`, `S13_COVE=True`.
- Functions:
  - `_s13_calc()` builds zones (nearest slot, pods excluded, ADPI cap) and calculates loads, CFM, slots and the return.
  - `_s13_pair_vrv()`, `_s13_vrv_tr`, `_s13_cu` (dashed copper), `_s13_chase`.
  - `_s13_blocks`, `_s13_draw(d, tf, kk, clip, labs, key)`.
  - `_s13_lab(..., h=2.5, reach=13)` is the label placer; it avoids `d._s13_boxes`.
  - `_s13_cove_section(d, ytop, yt_, ox_)` (GRG edge detail), `_s13_vrv_schematic(d, C, xs, y0)`.
- What each sheet draws:
  - `s13()`: plan via `K.Mini(-10, 568, 60)`, AC schedule `table(d, -20, 138, ...)` with 11 columns and the LOCATION column dropped (rows `r_[:2]+r_[3:]`), legend at x 672-691 (rows 7 mm apart), notes `para(d, -20, 60)`, cove section `(yn_, 527, ox_=680)`, `K.north(725, 385)`.
  - `s13a()`: 1:30 plan, `ox, oy = P(15, 566)`, `_s13a_chains` (68 chain dims), `_s13a_aisles` (6 aisles), room labels (rooms under 60 sq ft show area only), room schedule `table(0, 245)`, checks `para(290, 245)`.
  - `s13b()`: equipment `table(-20, 566)` with widths [16, 66, 110, 58, 52, 46] and row_h 4.7; key plan `P(15, 372)` with `_s13a_flow`; `_s13a_cookline(d, 395, 400, kx=600, ky=545)` (1:20, human figure, aisle dimension).
  - Data for 13A/13B: `S13A_USE`, `S13A_H`, `S13A_RUSE`, `S13A_ALL`, `S13A_STATIONS`, `S13A_ROOMS`, `S13A_HOT`.
### sheets_g2.py (mine)
- Executes the source `plan3_sections_R185\A202_sections_R185.py` (read-only) from `def zone_text` up to `if ONLY in`, after string replacements:
  - "RIBS SPRING" becomes "GRG AT WALL"; the POD 3 label moves; RCC slab, GRG and rooflight texts are updated.
  - Source details are rescaled with `x0 * (S / 20.0)` so they stay at 1:20.
- Patched constants:
  - `SK.ROOF/SOFF`, `V.VAULT`.
  - `V.SPR` = hall + 6706.
  - `V.CAB_LIP/FAS/DOME` = 2286 / 75 / 77.
  - `R.CAP_*`.
- R6: `SK.Sec.text` is wrapped once (`_g2min`) to give `max(h, 2.5)`.
- `_page(code, title, sc, main, pos, figures, details, fname)` draws 6'-0" human figures and a legend (rcc, timber, stone_cut, water, membrane); the 4 NOTES go in the title block.
- Sheets:

| Function | View | Scale | Position | Details | Output name |
|---|---|---|---|---|---|
| s11f | section_C | 40 | (71, 360) | none | SECTION_CC |
| s11g | section_E | 40 | (30, 352) | bridge (70, 158), bridge_cross (492, 158) | SECTION_EE |
| s11h | section_F | 25 | (-10, 375) | ramp_cross (61, 122), entry (430, 150) | SECTION_FF |

- `run.py` picks up the sheets_g* files automatically.

## 4. Traps that cost time, and their fixes
- **Shared sheets_d.py:** other chats edit it at the same time. Re-read before every edit, use exact-string replacements (Python `assert s.count(a)==1`), never line-number sed, never rewrite the whole file.
- **Heredoc quoting:** `\\"` inside raw strings breaks heredoc edits. Do the replacement on a slice in Python instead.
- **DXF block-lift for sections failed:** DIMENSIONs did not import, and the coordinator rejected "note only" owner values. Always use the exec-the-source method (as sheets_g1 does).
- **Memory:** run one build at a time. A MemoryError once killed a build; run long builds in the background.
- **message:** a call batched with other calls can be blocked by the auto-mode classifier. Send it alone.
- **Old background tasks:** a stale background build/sed can keep running across a context summary. Stop it, then rebuild.
- **Pod slots removed:** FCU-3 and FCU-8 slots were then overloaded. Fixed with the tower ACs plus the zone cap.
- **ADPI:** cove sidewall throw failed ADPI, so the owner moved supply to the GRG edge.
- **Short circuit:** supply and return together caused short-circuiting, so the return went low (+8'-0" cove soffit).
- **Ventilation rows:** many ventilation table rows pushed the notes off the frame. Compress them or drop the table.
- **R6 (MIN_TXT 2.5):** every old table at 1.8 mm overflowed. Widen the columns about 1.35x and set row_h 4.7. Drop columns that carry no information (LOCATION).
- **Scale bar:** at 2.5 mm the tick text is always struck by its own lines. Omit it and state the scale in the title.
- **Struck labels:** long labels in small rooms get struck. Shorten them (area only below 60 sq ft); don't move geometry.

## 5. QC and review lessons
- **QC JSON:** `<code>/<code>_<NAME>_QC.json`; the log lines start with `    ('`. Score 10 = no findings.
- **Fix order:** text-overlap, then struck-by-line, then outside-frame. Duplicate-entities costs 0.1 each.
- **13B duplicate:** one duplicate entity is left on 13B. It is not text; the source is unknown (probably the key plan block plus an overlay).
- **Look at the drawing:** a passing QC can still crowd the page. Render the PDF at 45-55 dpi, look, then fix the layout.
- **Placement:** put tables, legends and notes in reserved boxes (`d._s13_boxes`) so the plan labels avoid them.
- **Honest scores:** report open owner items (K14-K04 aisle, combi oven, WC roof structure under VRV-1/2) and never hide them.

## 6. One-pass recipe (minutes)
1. Read this file, the latest owner brief in the coordinator notes folder, and the `S13_*` data block. Change only data for owner value changes.
2. Edit the constants or dicts with an exact-string Python patch (assert count == 1).
3. Run `run.py 13 13A 13B 11F 11G 11H` in the background, one call.
4. Grep the log for `QC` and `^    ('`. Fix each finding by shortening text, moving a block's anchor, or widening a column. Never shrink text below 2.5 mm.
5. Render previews at 50 dpi and check the layout by eye.
6. Export the JPGs at 150 dpi.
7. Report one line per sheet (scale, QC, AUDIT) with the open owner items.


## SKILL: rishicad-landscape

# rishicad-landscape

Full research (every project, level, build-up, service value, planting list, score and open item, with file and line): `references/LANDSCAPE_SOURCE_REPORT.md`. Read only the section you need.
Owner clean-section rules: `rishicad-sections-iso`. Aurelia set conventions: `rishicad-aurelia`. Landscape 3D: `rishicad-sketchup-3d`.

## Projects (status at 2026-12-18)
| Project | Folder | Sheet | Status |
|---|---|---|---|
| LG-01 Aurelia garden layout and sections | `A:\AUTO CAD\projects\aurelia_garden\` (lg01_garden.py) | A0, plan 1:25, sections 1:50, details 1:10 | QC 10; reviewer plateau 8.0 |
| LG-02 waterfall concept (FINAL) | same (lg02_waterfall_garden.py) | A0, plan and elevation 1:25, section C-C 1:20 | owner final 2026-12-08 |
| LG-02A waterfall pond section | same (lg02a_waterfall_section.py) | A1 ISO, section 1:12, details 1:10 | not issued; fresh reviewers 5-6.5 |
| Infinity pool terrace | `A:\AUTO CAD\projects\infinity_pool_terrace\` (FINAL_SET; options; superseded) | A-01 at 1:96, A-05 at 1:24 | 10-AI avg 7.8; 8.5 not reached |
| FF-01 feature fountain, dual bowl | `A:\AUTO CAD\projects\feature_fountain_dual_bowl\` (ff01_section_plan.py) | A2, section 1:25, plan 1:50 | QC 10; reviews 7.5 |
| FS-01 v2 natural waterfall | `A:\AUTO CAD\projects\waterfall_FS-01_v2\` (fs01_waterfall_v2.py) | A1 at 1:20, details 1:5 and 1:10 | reviewer 7.4; not for construction |
| FS-02 landscape fountain S-S | `A:\AUTO CAD\projects\fountain_sections\` (fs02_landscape_fountain_exact.py) | A2 1:10 (traced from owner image) | QC 10 |
| Acrylic light-box ceiling (not water) | `A:\AUTO CAD\projects\acrylic_lightbox_ceiling` | room 14 x 16 ft, 2 ft grid | see memory |

## Owner rules
- Feet-inches for owner work (FS-01 and FS-02 are metric; convert or flag).
- Clean section: bold cut; RCC and stone hatch; earth stipple; pale-blue water; one red or brown membrane line; blue dashed falling water; clean arc jets; one notes column with level leaders; two dim chains; lots of white. Remove background, level columns, valve symbols, planters in the middle, plan and legend on one page.
- Black lines on plans except windows. No keynote numbers or grid bubbles on the infinity A-01 (confirm latest instruction: an earlier draft used 22 keynotes).
- Plants: real sizes from the schedule; never substitute silently (unsourced plants flagged). Aurelia plant symbols are AutoCAD blocks (plantsym), not sticks.
- Client decisions stay OPEN, one line each (see Open items).
- Score gates: sections and plans QC 10 with audit 0/0 plus human review; 3D match 9.5.

## Levels (datum and key values)
- LG garden: FGL +/-0 (garden), building FFL +0'-6" (ASSUMED), terrace +0'-1", gate -0'-4", street -0'-6" (confirm), pond water -75 mm.
- LG-02 falls: main lips +4'-6" (1372), +3'-2" (965), +1'-9" (533), +0'-8" (203); weirs 450, 750, 520, 1150 mm; south lips +2'-0" (610) and +0'-9" (230). Pond 1'-6" deep, 2'-0" at plunge; shelf 9 in at -1'-0".
- LG-02A section (mm, FGL 0): WL -75; pond screed top -685; RCC top -710; RCC bottom -860; PCC bottom -960; sump invert -725; chamber floor -900.
- FF-01 (FWL 0): basin floor -2'-6"; pit floor -4'-0"; coping top +0'-6"; BOWL-01 rim +6'-0" (spray +7'-0", R 4'-0"); BOWL-02 rim +4'-0" (spray +5'-0", R 2'-6"); screen top +8'-6".
- Infinity: pool 9'-0" x 52'-0" x 4'-0" deep; water about flush with deck; catch-basin WL -2'-4" (superseded detail); outer catch wall -1'-2"; glass top +2'-0"; soffit +10'-0" (open).
- FS-01 v2: metres; WL -50 mm; drops +0.50, +1.00, +1.50 m; "DO NOT SCALE".

## Build-ups (mm)
- FF-01 basin: RCC walls 203; RCC slab 203; PCC 1:4:8 102; membrane 5 with 25 protection screed; coping 20 on wall; pump pits 3'x2'x2' with 152 RCC walls (generator; memory note says 2'x1'6" pit: use generator); bowls 152; dish 60; two-coat cementitious in dishes. Column footing 559 in generator (memory 1'-0": verify).
- LG-02A waterfall: RCC M20; wall 150 with T10 @150 both faces; 40 cover; PVC waterstop at kicker; PCC 1:4:8 about 100; screed 25; mortar 18 and 20; stone cladding 30 (pond face 205 total); sandstone ledges 50-100 on 20 mortar with SS dowels @300; granite boulder on lowest lip; two-coat polymer cementitious waterproofing turned up under coping; puddle flange at sleeves; coping box 40; lift-off sandstone lid 40.
- Infinity: 1.5 mm PVC membrane and crystalline coat; deck-side wall mosaic, 3 in brick, tanking, 8 in RCC; deck slab 9 in over 17'-0"; canopy 17'-10" cantilever, 10'-0" backspan; granite coping joints @ 2'-0"; movement joints not yet set.
- FS-01 and FS-02: membrane red line; HDPE grey walls; foam bed; brown mortar; stone coping; no thickness table beyond REPORT stone schedule.

## Services (pump, overflow, drain, make-up)
- FF-01: P1 18,000 LPH at 6 m (bowl 8 ft dia); P2 12,000 LPH at 5 m (bowl 5 ft dia); submersible in pits; valves and union in pit; 40 uPVC discharge in column; 80 sleeve; overflow 50 standpipe sets FWL; drain 50 at 1:50 to chamber; make-up 15 float valve; chamber 2 ft sq, 230 brick.
- LG-02: P1 16,000 LPH at 3 m to MAIN falls; P2 11,000 LPH at 2 m to SOUTH; overflow 75; skimmer 75; drain 50 to storm; make-up 15 CPVC. LG-02A: overflow tee 75 after ball valve; drain 50 from sump at -2'-5"; NRV and balancing valve at pump outlet. Pump power conflict: 130 W (note) vs 400 W (memory): recheck the curve.
- LG-01: storm 100 uPVC at 1:100; gullies; IC 450 x 450 at gate.
- FS-01 v2: supply 50 dia at 3 l/s gives only about 250 mm spill at 12 l/s per m; wider spill needs 75-90 dia and about 2.5 m head.
- Infinity: gravity drain to balance tank; metered balancing valve 2.2 m3/h; fail-closed valve; 4 in edge header and suctions (140 gpm); true overflow about 170 gpm (one 4 in outlet marginal); edge loop about 32 m3/h untreated vs 8.8 m3/h through filter. Flow: tank, edge pump, filtration pump, multiport filter, heat pump, UV, dosing (pH, ORP), IP65 panel. Make-up not found (ASSUMED none).
- Pond safety: optional SS grille 50 (LG-02A) or 150 (FF-01) below water: client decision.

## Planting and stone
- LG-01: plumeria rubra 2 (10-12 ft); dypsis lutescens 2; bambusa ventricosa at 2'-2" c/c; heliconia psittacorum at 2'-0"; philodendron xanadu at 1'-6"; murraya hedge; wedelia plugs at 300; vertical garden ferns (8 ft); lawn selection grass; FRP planter 18 in.
- LG-02: plumeria obtusa 12 ft and rubra white 10 ft; areca, rhapis excelsa, heliconia (4'-5" / 6'-8"); vertical garden 15'-0"; nephrolepis; philodendron selloum, alocasia; ficus pumila; cyperus papyrus, iris, nymphaea (shelf pots); philodendron xanadu, alocasia, calathea at 2'-0"; iris and pennisetum 'Little Bunny' (pond band); ophiopogon and dichondra (joints); ophiopogon japonicus 'Nana' lawn carpet (no mowing).
- Stone: LG-01 6 ft granite walk, 10 x 5 ft landing, WPC terrace, granite kerb 100 x 200. LG-02: dark Kota slabs (two slab sizes in one file: resolve); 2 ft Kota strip at north wall; terrace flamed Kota with 150 lip; sandstone ledges and granite boulders (LG-02A).
- Unsourced: Aurelia plants missing from free sources (areca, rhapis, plumeria, heliconia, philodendron, alocasia, iris, water lily per the 3D note): never substitute silently.

## Open items (OWNER OPEN, one line each)
LG-01: ramp 1:12 at 6 in door step; SS grille below water; boundary wall height; FFL +0'-6"; gate elevation; shrub spacing; LG-01 not yet updated to owner north-wall values (sill 1'-6", head 8'-0") or V1 15 ft.
LG-02A: named pump and curve; structural design (rebar, anchors); scale 1:12 is non-standard.
Infinity: +2'-0" pool-edge glass (authority approval); canopy depth and hold-down; deck-to-pool joint; movement joints; tank levels; vertical-garden panel product, pots per panel, head restraint, anchors and loads.
FS-01 v2: falls plan and elevation; spill widths; stone type and sizes; planting; groundwater; overflow discharge; power and RCD; make-up and drain-down.
Aurelia exterior (3D): chhajja consoles read as wedges; backdrop trees heavy; stone contrast; lawn, bench, boundary wall, creeper.

## Traps
- Stale docstrings and labels (LG-02A header lips): trust code and notes.
- Metric and feet-inches mix (FS-01): convert or flag.
- Reviewers misread the LG-02A pond as having two walls, and 4'-6" as weir width: brief them that it is ONE RCC wall and 4'-6" is fall depth.
- An anchored reviewer plateaued at 8.5 for 8 rounds; a fresh reviewer found the real engineering errors. Use a fresh reviewer each round.
- Plant symbols as sticks were called cheap by the owner: use plantsym blocks.
- Clean-section rule not yet applied to LG-02A and FS-01 (level column, beyond layers).
- Infinity keynote conflict (22 keynotes vs no keynote numbers): confirm.

## One-pass recipe (water-feature sheet set)
1. Read owner values and memory; confirm datum (FGL or FWL) and FFL. Mark assumed values ASSUMED.
2. Take the site from the owner DWG; one generator per sheet; build with `python -m cadkit.build <gen.py>` from `A:\AUTO CAD\cadkit` (feet-inches).
3. Layers: A-SECT-*, L-WATR-*, L-ROCK-*, L-PLNT, L-LINR, P-PIPE, P-EQPM, E-*, A-ANNO-*, G-ANNO-*. Scales: plan 1:25; sections 1:20 to 1:50; details 1:10.
4. Section in clean FF-01 style with the build-up schedule (RCC, PCC, membrane, screed, cladding, coping, ledges); rebar and joints as notes for the engineer.
5. Services: pump with NRV and balancing valve; overflow at WL; drain via valve to chamber; make-up 15; storm 100 at 1:100. Check pump curve against weir flow.
6. Planting: plantsym blocks; schedule with tag, plant, size, where, qty; mark sourcing unknown.
7. QC: 10 and audit 0/0; inspect crops; fix text, leaders, overlaps.
8. Fresh reviewer per round; stop at plateau; report scores honestly with owner items. 3D: photo gate 9.5 and top-view checks.

### rishicad-landscape/references/LANDSCAPE_SOURCE_REPORT.md
# Landscape and water-feature source report (read-only research, 2026-12-18)

Facts cite the source file. ASSUMED = not verified in source. Owner values first.

## 1. Projects
- Aurelia LG-01 (concept 1, FF-01 placed). Folder `A:\AUTO CAD\projects\aurelia_garden\`. Generator `lg01_garden.py`. Garden 45'-3" x 29'-5" clear (line 32). Plan 1:25, sections 1:50, details 1:10, A0. Status: reviewer plateau about 8.0 after r8 (memory aurelia-garden-lg01). Outputs `LG-01_Aurelia_Garden_Layout_Sections.dwg/.pdf/.dxf`, `_QC.json` (QC 10, audit 0/0). No PLAN.md in folder.
- Aurelia LG-02 (concept 2, waterfall and pond, FINAL). Generator `lg02_waterfall_garden.py`. Owner final 2026-12-08; P6 "keep as is". Outputs `LG-02_Aurelia_Garden_Concept2_Waterfall.dwg/.pdf/_QC.json` (QC 10, audit 0/0). Plant and materials board in `_review` / `board\LG-02_Planting_Materials_Board.png`.
- Aurelia LG-02A (waterfall and pond section C-C with details). Generator `lg02a_waterfall_section.py`. A1 ISO sheet, section 1:12, details 1:10. QC 10, audit 0/0. Not issued: reviewer 6.5 at latest fresh round (2026-11-28).
- Infinity pool terrace. CAD `A:\AUTO CAD\projects\infinity_pool_terrace\`: FINAL_SET (G-00, A-01, A-03..A-12 per REVIEW_10_AI.md), options (OPT-1..4), superseded, ref. Plan `A:\SKETCHUP\projects\infinity_pool_terrace\PLAN.md` (no .skp yet). Status: 10-AI average 7.8 at round 8, peak 8.15 round 6; 8.5 minimum NOT reached. SketchUp model not started.
- Feature fountain FF-01. `A:\AUTO CAD\projects\feature_fountain_dual_bowl\`. Generator `ff01_section_plan.py`. Sheet A2, section 1:25, plan 1:50. QC 10, audit 0 (memory). Reviews P1 6 / 6.5; P5-P8 about 7.5 (memory feature-fountain-ff01). Owner's cleaned edit 2026-11-24 is the target look.
- Waterfall FS-01 v2 (natural rock, cadkit engine). `A:\AUTO CAD\projects\waterfall_FS-01_v2\`. Generator `fs01_waterfall_v2.py`. A1 at true 1:20; details 1:5 and 1:10 (REPORT.md). QC 10, audit 0/0. Final reviewer 7.4/10 at round 10. Title status "FOR REVIEW / NOT FOR CONSTRUCTION".
- Fountain sections (other FS sheets): `A:\AUTO CAD\projects\fountain_sections\`: section_A_natural_waterfall.py (FS-01 OPT-A, 1:20); section_A_cascade_wall_fountain.py (rain-curtain wall, 1:20); section_B_concrete_wheel_fountain.py (FS-02 B-B, inches, 1:8 on A3); fs02_landscape_fountain_exact.py (FS-02 S-S, 1:10 A2, traced from owner reference image; QC 10). Blender scripts and renders in `blender\` (fs01_model.py, fs02_model.py).
- Acrylic light-box ceiling (not water): memory acrylic-lightbox-ceiling; folder `A:\AUTO CAD\projects\acrylic_lightbox_ceiling`; room 14'-0" x 16'-0", field 12'-0" x 14'-0", 2'-0" grid.

## 2. Sections
Convention (owner, memory clean-section-aesthetic, 2026-11-24). Keep: bold cut, RCC hatch, stone or GFRC hatch, earth stipple, pale-blue water, one continuous red or brown membrane line, blue dashed falling water, jets as clean arcs, one notes column with level leaders, two horizontal dim chains, lots of white. Remove: background beyond the cut, level columns, valve and fitting symbols, planters in the middle, plan and legend on the same page.
Compliance: FF-01 follows it. LG-02A still has a left LEVELS column (lg02a lines 516-528) and A-SECT-BYND beyond elements. FS-01 v2 has a beyond layer (A-SECT-BYND, A-SECT-FAR). Not yet clean.

Build-up layers (mm unless noted):
- FF-01 basin (ff01_section_plan.py lines 35-40, 251-300): RCC walls 203; RCC slab 203; PCC 1:4:8, 102; waterproof membrane 5 with 25 protection screed (WP=30); stone coping top +0'-6" (Z_CTOP 152), 20 thick on wall; pump pits 3'-0" x 2'-0" x 2'-0" deep, walls 152 RCC (lines 223-259; pit floor -4'-0"). Column footing: 2'-9" sq (FOOT_H 420 half); FOOT_T 559 in code (about 1'-10") vs memory note 1'-0" (CONFLICT: use generator, verify). Bowls 152 thick (BT). Dish 60 deep. Two-coat cementitious coat in dishes. Rebar note "BARS, TIES, STARTERS AND SCREEN" to engineer (line 75); no bar sizes in CAD.
- LG-02A waterfall (lg02a_waterfall_section.py lines 39-48, 55-62): RCC M20; wall 150 with indicative T10 @150 both faces; 40 cover; PVC waterstop at kicker; PCC 1:4:8 (Z_PCC -960 to RCC bottom -860, about 100); screed 25; mortar layers 18 and 20; stone cladding 30 (CL=205 total pond-side face = 150+25+30); sandstone ledges 50-100 on 20 mortar, SS dowels @300 (note line 541); granite boulder on lowest lip; waterproofing two coats polymer-modified cementitious, turned up under coping; puddle flange at sleeves; bitumen coat and drain board on earth face; stone coping box 40 (line 137); lift-off sandstone lid 40 over header box (line 163). Pond has ONE RCC wall; 4'-6" is fall depth, not weir width.
- FS-01 v2 and FS-02: liner membrane (red), HDPE walls grey with stated thickness, foam bed, brown mortar, stone coping; no thickness table beyond REPORT.md stone schedule.
- Infinity (memory infinity-pool-terrace-project; REVIEW_10_AI.md): 1.5 mm PVC membrane with crystalline coat (A-05); deck-side wall mosaic, 3 in brick, tanking, 8 in RCC; deck slab 9 in spanning 17'-0"; canopy cantilever 17'-10", backspan 10'-0"; outer catch-basin wall -1'-2"; 6 in basin upstand; granite coping joints @ 2'-0"; mosaic tile and PCC to slope (pool-section-references). Owner refs want bars drawn with "Y12 @ 150" notes and waterstops at joints; movement joints not yet set.

Generators: run `python -m cadkit.build <generator.py>` from `A:\AUTO CAD\cadkit` (runs generator, QC, AutoCAD and crops; exits 1 on issue).

## 3. Plans
- Units: feet-inches for owner work (FF-01, LG-01 "ALL DIMENSIONS IN FEET-INCHES"; infinity PLAN.md). FS-01 and FS-02 are metric (mm, levels in m); FS-02 wheel in inches.
- Scales: LG-01 plan 1:25, sections 1:50, details 1:10, A0. LG-02 plan and elevation 1:25, section C-C 1:20. LG-02A section 1:12 (non-standard; 1:10 needs relayout). FF-01 section 1:25, plan 1:50, A2. FS-01 v2 1:20 A1. Infinity A-01 at 1/8 in = 1'-0" (1:96); A-05 at 1:24.
- Text: LG-01 schedule text h=1.8 mm; LG-02A titles 2.4 mm, level labels 2.2 mm; cadkit uses ISO 3098 sizes (note 2.5, small 1.8).
- Layers used: L-HARD, L-PLNT, L-PLNT-PATT, L-GRND-PATT, L-ROCK, L-ROCK-CUT, L-ROCK-DETL, L-ROCK-PATT, L-WATR-SURF, L-WATR-PATT, L-WATR-FALL, L-WATR-STRK, L-LINR (red, lineweight 0.35), L-LINR-UNDR (hidden); A-SECT-PROF, A-SECT-PATT, A-SECT-CUT, A-SECT-BYND, A-SECT-FAR, A-SECT-HIDN; A-ANNO-TEXT, -DIMS, -LDR, -LEVL, -SYMB, -CNTR; P-PIPE, P-CW, P-SAN, P-EQPM, E-LITE, E-POWR; G-ANNO-BORD, G-ANNO-TTLB, G-ANNO-TTLB-THIN.
- Plant symbols: LG-02 uses AutoCAD blocks from `cadkit/plantsym.py` (PLANT-TREE, PALM, FERN, BROADLEAF, GRASS-0..2; `plantsym.insert(view, kind, c, r, seed)`), because the owner called stick symbols "cheap". FF-01 uses blocks PLANT-ELEV-n and PLANT-PLAN-k (ff01 lines 105-190). Infinity plants in muted sage RGB (74,138,70).
- Owner plan rules: black lines except windows (memory clean-plans-ftin-black). Infinity A-01: no keynote numbers, grid bubbles, service symbols or arrows; room names plain text; loungers face the pool. CONFLICT: PLAN.md has 22 keynotes and a legend in the redraft and a later "no keynote numbers" correction: confirm the latest instruction.

## 4. Levels
- Datum: LG projects FGL +/-0'-0" (lg01 line ~89; lg02 notes line 153). FF-01 datum FWL +/-0'-0" (ff01 INFO line 61). Infinity: no stated datum; "T.O. DECK" used (ASSUMED datum deck or water flush).
- LG-01 / LG-02: building FFL +0'-6" (ASSUMED, lg01 FFL=150 line 38). Gate -0'-4" (lg02 ~252). Street -0'-6" (CONFIRM). Terrace +0'-1" (lg02 line 90; lg01 line 307). Deck label "+0'-6"" (lg01 line 308) conflicts with terrace +0'-1": check. Pond water WL -0'-3" (lg02 WL=-75; lg02a WL, FGL = -75, 0).
- CEO window (north wall): sill +3'-6", head +7'-6" ASSUMED in lg01 line 584. Owner (2026-12-08) confirmed sill 1'-6", head 8'-0", elevation 15'-0". Script NOT updated.
- LG-02 falls: main lips +4'-6" (1372), +3'-2" (965), +1'-9" (533), +0'-8" (203); weirs 450 / 750 / 520 / 1150 mm; south lips +2'-0" (610, weir 1000) and +0'-9" (230, weir 1500) (lg02 MAIN/SOUTH dicts lines 51-52). Rock tops +5'-6" / +4'-3" / +3'-2" (line 53). Pond 1'-6" deep, 2'-0" at plunge (PD, PD_PLUNGE line 50); shelf 9 in water at -1'-0" (lg02a note line 61).
- LG-02A section levels (FGL 0, mm): WL -75; pond screed top -685; RCC top -710; RCC bottom -860; PCC bottom -960; sump invert -725 (drain centre -705); chamber floor -900; lip tops 203 / 533 / 965 / 1372 (lg02a lines 39-45, 156-158). The docstring at line 5 quotes older lips (+0'-9"/+2'-0"/+3'-3"/+4'-6"): stale.
- FF-01 (FWL 0): basin floor -2'-6"; pit floor -4'-0"; coping top +0'-6"; BOWL-01 rim +6'-0", spray +7'-0", R 4'-0"; BOWL-02 rim +4'-0", spray +5'-0", R 2'-6"; screen top +8'-6"; overflow standpipe sets FWL; drain 50 from pit floors at 1:50; make-up 15 valved in chamber (ff01 lines 33-70, 567).
- Infinity: pool 9'-0" x 52'-0" x 4'-0" deep (PLAN.md); water about flush with deck; catch-basin WL -2'-4" (superseded A-05 detail SVG); outer catch-basin wall -1'-2"; frameless low-iron glass top +2'-0" (memory); soffit +10'-0" at wall head (REVIEW A-11/A-12 open).
- FS-01 v2: levels in metres; WL -50 mm; "DO NOT SCALE" (fs01 lines 30, 130-141). Drops +0.50 / +1.00 / +1.50 m (REPORT.md, from approved P2).

## 5. Water details
- FF-01 bowls: P1 18,000 LPH at 6 m, 8'-0" dia bowl; P2 12,000 LPH at 5 m, 5'-0" dia (ff01 COLS, notes lines 66-67). Submersible pumps in pits; valves and union in pit; 40 uPVC discharge into column; 80 sleeve (lines 66-70). Overflow 50 standpipe at FWL; drain 50 from pit at 1:50 to chamber; make-up 15 float valve; chamber 2'-0" sq, 230 brick (lines 43-44, 421-470).
- LG-02 pumps: P1 16,000 LPH at 3 m to MAIN falls; P2 11,000 LPH at 2 m to SOUTH. Duty 16 m3/h at 3.0 m TDH; 75 return (lg02a note line 57).
- Pump power CONFLICT: lg02a note ~130 W hydraulic vs memory ~400 W. Recheck pump curve.
- Overflow, drain, make-up: LG-02 overflow 75; skimmer 75; drain 50 to storm (WROWS line 868); make-up 15 CPVC (line 760). LG-01 drain via FF-01 valve; storm 100 uPVC at 1:100; gullies; IC 450 x 450 at gate (lg01 lines 98, 752).
- LG-02A: overflow tee 75 after ball valve; drain 50 from 150 x 40 sump at invert -2'-5" (memory); NRV and balancing valve at pump outlet (lg02a line 495).
- FS-01 v2: supply 50 dia at about 3 l/s and 2 m/s carries only about 250 mm spill at 12 l/s per m; wider spill needs 75-90 dia and about 2.5 m head (fs01 notes 139-141; REPORT.md note 7). Hold point.
- Infinity system: main drains gravity to balance tank; metered balancing valve 2.2 m3/h; fail-closed valve; edge header and suctions 4 in (140 gpm stated); true overflow about 170 gpm, one 4 in outlet marginal; edge loop about 32 m3/h untreated vs 8.8 m3/h through filter (REVIEW_10_AI.md). Flow order: tank, edge pump, filtration pump, multiport filter, heat pump, UV, dosing (pH, ORP), IP65 panel (memory, A-08). Make-up not found (ASSUMED none).
- Pond edge: LG-02A boulder edge and planted shelf 9 in deep; safety shelf 1'-6" wide; optional SS grille 50 below WL (lg02a note 61); FF-01 SS grille option 150 below water (lg01 line 99, client decision B).

## 6. Planting and hardscape
- LG-01 plant schedule (lg01 PLANTS lines 719-729): Plumeria rubra 10'-12" HT, 6-8 in girth, 2 nos (T1-T2); Dypsis lutescens 8'-0" clump (P); Bambusa ventricosa 10'-0" at 2'-2" C/C (B); Heliconia psittacorum 3'-0" at 2'-0" (S1); Philodendron xanadu 2'-0" at 1'-6" (S2); Murraya exotica hedge (S3); Wedelia trilobata plugs at 300 (G1); V1 vertical garden ferns and peperomia 8 ft high (line 727); lawn selection grass sods on 150 soil (LW); FRP planter 18 in dia (POT).
- LG-02 final plant schedule (lg02 PLANTS lines 852-864): T1 Plumeria obtusa 12 ft HT, 8 ft spread; T2 Plumeria rubra white 10 ft, 7 ft spread; A2 areca, rhapis excelsa, heliconia 4'-5" / 6'-8" (east bed and bench clump); V1 vertical garden 15'-0" (lines 856, 494); F1 Nephrolepis; F2 Philodendron selloum, Alocasia; F3 Ficus pumila; A1 Cyperus papyrus, iris, nymphaea (shelf pots); S1 Philodendron xanadu, Alocasia, Calathea 2'-3" at 2'-0"; S2 Iris and Pennisetum 'Little Bunny' (pond band); G1 Ophiopogon and Dichondra (joints); LW Ophiopogon japonicus 'Nana' carpet (no mowing). LG-01 lawn and LG-02 lawn differ.
- LG-02A plants: same list as LG-02, with shelf plants.
- Stone and paving: LG-01 6'-0" granite walk, 10 x 5 ft landing, WPC terrace (lg01 lines 41-44); granite kerb 100 x 200 at beds (D2); PCC haunch at lawn (D1). LG-02: dark Kota stone; line 168 says 4'-6" x 2'-6" Kota slabs on gate-door axis and line 169 says 4 Kota slabs 2'-7" x 1'-6" in a straight row (CONFLICT in one file). 2'-0" Kota strip at north wall (P6). Terrace flamed Kota, 150 lip. Sandstone ledges and granite boulders (LG-02A).
- Unsourced: plant availability and sizes not recorded (ASSUMED); stone sizes "final pieces selected on site" (lg02a line 60). Infinity vertical-garden panel product and pots per panel open (REVIEW A-11/A-14).

## 7. 3D and render links
- Infinity: PLAN.md gate SketchUp matched to photo, score at least 9.5, day and night renders. No .skp yet. NOT STARTED.
- Aurelia: memory says `A:\SKETCHUP\projects\aurelia_garden\` holds Aurelia_Garden_v9.skp (pass 9 exterior, 2026-12-10); owner wants ultra-realistic model and renders (2026-12-08). Details in rishicad-sketchup-3d.
- Render references: Gemini top-view renders of landscape plans approved by owner (LG-02 P4 lg02_approved_render.png, `_review\`); Gemini eye-level renders drift from plan (memory). Use Gemini or ChatGPT for top-view checks; owner drives eye-level in Gemini.
- FS-01 and FS-02: Blender scripts fs01_model.py, fs02_model.py and PNG renders in fountain_sections\blender\. Gate not recorded (UNVERIFIED): checked `A:\AUTO CAD\projects\fountain_sections\` on 18 Dec. FS-02 has a `_QC.json`; FS-01 has none, only PNG renders (`FS01_persp.png`, `FS01_section.png`). No source answers the FS-01 Blender gate.
- FF-01: no 3D model recorded.
- garden_dl (`A:\SKETCHUP\garden_dl\`): reference photos g01..g12 and rambagh.jpg; credits in options\credits.txt. Licences: g01 CC0; g02 CC BY 4.0; g03 CC BY 2.0; g04-g07 CC BY-SA 4.0 (Ooty botanical garden); g08 CC BY-SA 3.0; g09-g10 CC BY-SA 4.0 (Pilikula); g11 CC BY 4.0 (Cooch Behar Palace lawn); g12 CC BY 4.0 (Chambal Garden Kota). Attribution needed if used; share-alike applies to BY-SA.

## 8. Owner comments, scores, open items
- FF-01: owner asked 10/10 "in one go"; P5-P8 reviewers 7.5, 7.6, 7.5, 7.5. Open: D1-D5 details, bowl stem thinner, plants in basin corners.
- LG-01: owner removed sofa and chairs. Reviewer P1 5.5, then r1-r8 6.5 to 8.0 (plateau). Client decisions (lg01 line 99): (A) 1:12 ramp at 6 in door step; (B) SS safety grille 150 below water; (C) boundary wall 9 in x 7'-0" (ASSUMED); (D) FFL +0'-6" (ASSUMED). Also gate elevation, shrub spacing, plant and light pricing, title block client fields.
- LG-02: owner 2026-12-08 final; P9: medium arecas, V1 15'-0". Reviews P3: ChatGPT 8.9, Gemini 9.5, opus 7.5; P4: 9.2 / 9.6 / 8.0. QC 10.
- LG-02A: owner asked at least 9/10 (memory). Reviewer 8.5 with stepped RCC face visible; later fresh strict construction-section reviewers 5, 6, 6, 6.5 (2026-11-28). Open: named pump and curve, structural design (rebar, anchors), scale 1:12.
- Infinity: 10-AI set average 7.8 (round 8); 8.5 not reached. Owner items: +2'-0" pool-edge glass needs authority approval; canopy depth and hold-down; deck slab to pool joint; movement joints; tank levels; vertical-garden panel product, pots per panel, wall head restraint, anchors and loads (REVIEW_10_AI.md).
- FS-01 v2: reviewer 7.4 at round 10. Owner input needed: falls plan and elevation, spill widths, stone type and sizes, planting, groundwater, overflow discharge, power and RCD, make-up and drain-down (REPORT.md).

## 9. Traps and fixes
1. Stale docstrings: lg02a line 5 lips differ from code L=[203,533,965,1372]. Trust code and notes.
2. FF-01 footing and pit size: memory P2/P3 says 2'-0" sq x 1'-6" pit and 1'-0" footing; generator (P4 on) uses pit 3'x2'x2' and footing 559. Use generator; verify.
3. Pump power 130 W vs 400 W: recheck.
4. LG-01 not updated after owner: CEO window sill 3'-6" / head 7'-6" (lg01 line 584); V1 vertical garden 8 ft (line 727) while LG-02 is 15 ft.
5. LG-02 notes conflict on Kota slab sizes (lines 168-169).
6. Metric vs owner feet-inches: FS-01 v2 and FS-02 are metric; owner rule is feet-inches. Convert or flag.
7. Clean-section rule not applied: LG-02A keeps a level column and beyond layers; FS-01 keeps beyond layers and five detail boxes.
8. Scale history: FS-01 A2 at 1:20 printed 1:28 (old); now A1 at 1:20 (approved 21 Nov). LG-02A 1:12 non-standard.
9. Reviewers misread: LG-02A pond has ONE RCC wall; 4'-6" is fall depth. Brief reviewers.
10. Anchored reviewer plateaus at 8.5; a fresh reviewer found the real engineering errors. Use a fresh reviewer each round.
11. Infinity SketchUp gate not started (requires 9.5).
12. Infinity A-01 keynote conflict: confirm latest owner instruction.
13. FS-01 and FS-02 water-wall status: not for construction until owner gives spill widths.

## 10. One-pass recipe for a landscape water-feature sheet set
1. Read owner values and memory note; confirm datum (FGL or FWL) and FFL.
2. Take site from owner DWG (LG 45'-3" x 29'-5"); mark assumed items ASSUMED.
3. One generator per sheet; build via `cadkit.build` from `A:\AUTO CAD\cadkit` in feet-inches.
4. Layers: A-SECT-*, L-WATR-*, L-ROCK-*, L-PLNT, P-PIPE, P-EQPM, E-*, A-ANNO-*, G-ANNO-*. Scales: plan 1:25, sections 1:20 to 1:50, details 1:10.
5. Clean FF-01 section style: bold cut; RCC, PCC, screed, membrane (one red line), coping, stone; water pale blue; blue dashed falling water; one notes column; two dim chains; no background, no level column.
6. Build-up schedule: RCC walls and slab, PCC, two-coat membrane, screed 25, cladding, coping, bowls and ledges; rebar and joints to engineer as notes.
7. Services: pump in pit or plinth with NRV and balancing valve; overflow 50-75 at WL; drain 50 via valve to chamber; make-up 15; storm 100 at 1:100; power conduit 25. Check pump curve and flow per weir (16,000 LPH example).
8. Plants: plantsym blocks; schedule TAG / PLANT / SIZE / WHERE / QTY; mark sourcing unknown.
9. QC: cadkit.build gives QC 10 and AUDIT 0/0; inspect crops; fix text, leaders and overlaps.
10. Review: fresh reviewer each round, briefed with context; stop at plateau; list owner items. Top-view render check in Gemini or ChatGPT; 3D gate 9.5.

## 11. Source files
- `A:\AUTO CAD\projects\aurelia_garden\`: lg01_garden.py; lg02_waterfall_garden.py; lg02a_waterfall_section.py; LG-01/LG-02/LG-02A _QC.json; _sheet.json; board\ and _review\.
- `A:\SKETCHUP\projects\infinity_pool_terrace\PLAN.md`; ref\.
- `A:\AUTO CAD\projects\infinity_pool_terrace\`: FINAL_SET\REVIEW_10_AI.md; superseded\A-05-detail-vanishing-edge.svg; *_R2018_AUDIT.json (A-05 scale 1:24); options\.
- `A:\AUTO CAD\projects\feature_fountain_dual_bowl\`: ff01_section_plan.py; _sheet.json; FF-01_Feature_Fountain_Section_Plan_QC.json.
- `A:\AUTO CAD\projects\waterfall_FS-01_v2\`: REPORT.md; fs01_waterfall_v2.py; _layers.md; FS-01_Natural_Waterfall_v2_QC.json; _sheet.json.
- `A:\AUTO CAD\projects\fountain_sections\`: section_A_natural_waterfall.py; section_A_cascade_wall_fountain.py; section_B_concrete_wheel_fountain.py; fs02_landscape_fountain_exact.py; FS-02 _QC.json; blender\ (fs01_model.py, fs02_model.py).
- `A:\SKETCHUP\garden_dl\`: options\credits.txt; s.json; g01-g12.jpg (names only).
- Memory folder: aurelia-garden-lg01, infinity-pool-terrace-project, feature-fountain-ff01, pool-section-references, clean-section-aesthetic, acrylic-lightbox-ceiling; MEMORY index cites clean-plans-ftin-black (not opened).
- Not read: infinity generators in repo `work/pool_terrace/`; Aurelia SketchUp scene; cadkit source.


## SKILL: rishicad-plans-area-zoning

# rishicad-plans-area-zoning

Full learnings: `references/LEARNINGS_zoning_adjacency.md` (zoning, adjacency, flows, walk section). Area and dimension traps are also in `../rishicad-fire-life-safety/references/LEARNINGS_fire_area_dims.md` (VP3-01/02 section).

## Owner rules
- Palette: muted portfolio palette. No bright red, blue or purple fills. Guests bronze, sand, limestone; pods deeper bronze; pond and WC water-grey; BOH timber; service soft charcoal; staff olive. Code: `_S03_ZONES` in sheets_b.py.
- Less write-up: at most 4-5 one-line notes per page; one legend per page showing only drawn symbols.
- Marked deletions are final: VP3-03A privacy gradient removed; floor-levels table = FFL + space only; VP3-04 bubble plan only plus checks and key; VP3-04A 1:30 bridge-lanes view deleted.
- Flows must show: guests to P4-P6 over the timber bridge ramp; waiters food-out and dirty-return over the bridge in both directions. Flows sit on the furnished grey underlay (furniture, planting, pond, bridge), never bare walls.
- Technically correct: every value, calc and code check re-checked against VP3-01 (area), VP3-05 (covers), VP3-14 (pond), VP3-02 (doors), VP3-07 (ceilings).
- OWNER OPEN (show, never decide): D15 width; D11 trolley ramp and shared pass lobby (health authority); step-free entry, pod route, accessible WC route; bridge width 3'-0" plus pond barrier; 99 vs 100 covers; pod headroom.

## Area values (VANA R185)
- 31 rooms, built-up 7,823 SQ FT = 726.7 m2 (7,822.54 sq ft x 0.092903; verified in sheets.py Table A from rooms.json).

## Area and dimension rules (VP3-01, VP3-02; learnings folded 18 Dec)
Full text: `references/LEARNINGS_area_dims_01_02.md`.
- Units ft-in; areas SQ FT plus m2. Everything is a block. Anything not in the DXF is marked ASSUMED ("A").
- Walls, doors, windows, levels stay exactly as R185 (NOTHING MOVED). Sheet chats never edit rooms.py, make_r185.py, sheetlib.py or R185 DXF.
- Totals (rooms.json): gross 7,822.54, floor 7,491.82, walls + columns 330.72, garden 542.24, envelope 8,364.78, slivers 0.56. Asserted: rooms + slivers = floor; floor + walls = gross; gross + garden = envelope.
- Headline split: enclosed rooms 4,678 (29 rooms); water + landscape 2,813 (pond 1,013 + walkway/decks/planting 1,800); walls + columns 331; gross 7,823; garden 542; envelope 8,365.
- One cover basis only: 99 (pods 46, hall 37, bar 12, walkway 4). Never mix 99 and 100.
- Sizes = polygon bounding box (W x D >= area). Clear face-to-face sizes belong in dimension strings only. Guard asserts this in s02.
- One W-E chain tied to grid A 5640, B 12005, C 21631, D 28751, E 39707 (mm); overall 131'-9". Keep only one overall. N-S overall 68'-8" (R184 note 68'-4": confirm).
- Doors: 24 R185 door blocks, tags D01-D25, D09 unused. 17 from R185 text, 7 proposed (A): D17-D19, D22-D25. D08 cold-room opening 698 (2'-3"); panel 1515.
- Percentages `%.1f%%`; rows rounded, totals from unrounded values (say so in the note).
- OWNER OPEN, shown never decided: D15 width, 99 vs 100 covers, BOH 19.6% vs brief 20-27%, pond edge barrier, step-free pod route, bridge/gate width, bar low section, pod headroom, north arrow, hood height.
- Traps: `level or HALL` treats 0 as falsy (use explicit None); own_obstacles rebuilds per text (snapshot the tree, restore after); cross-chat shared files: re-read before Edit and grep-verify after; ft-in rounding can differ from overall by 1 inch (note it).
- Reviewer punishments: W x D smaller than area; door count not matching tags; three overalls; unexplained bare numbers; owner items stated as decided; colour off palette.
- Pod 113 SQ FT each (zone 6 x 113 = 678); pond 1,013; kitchen plus stores (B1 + B2) 1,013.
- BOH = B1 + B2 + S1 + T1 = 1,536 measured (room rows round to 1,537; say so in a note).
- Dining (F2 + F3) 2,284-2,286. Covers 99 (VP3-05): 23.1 SQ FT = 2.14 m2 per cover against NBC 1.80 m2/person (owner target 100 is OWNER OPEN).
- Rounding: room SQ FT rounded as VP3-01; zone and category SQ FT = sum of rows shown; m2 and % converted per row (sums within +/- 0.1). Do not use largest-remainder rounding (reviewers rejected it).

## Levels (datum +/-0 = foyer FFL; AFFL = above hall floor +0'-6")
- Road -1'-6"; foyer +/-0; hall, bar, WCs and BOH +0'-6"; walkway +1'-0"; P1, P2 +1'-6"; P3, bridge, decks +2'-0"; P4, P5, P6 +2'-6".
- Pond: water +1'-3", bed -0'-9" (2'-0" deep), coping +1'-6".
- Riser: 6" (152 mm) exceeds NBC 2016 Part 4 assembly-stair limit of 150 mm: set 150 mm when levels are fixed.
- Section values per owner 18-Dec: roof soffit 25'-0" AFFL; GRG vault +22'-0" at walls, +24'-0" at tree; cove underside +8'-0", top +10'-0"; hood underside +6'-6".

## Doors and measured distances (R185 tags)
- D03 is the only guest entry. D15 garden exit (1000 against 2000 needed; OWNER OPEN). D11 pass lobby to walkway, 2 x 2'-3" pair: west leaf OUT (food), east leaf IN (dirty).
- D21 3'-0" slider kitchen to bar; D20 guest WC; D01 staff; D05 goods 5'-0" double; D02 garbage; D04 wash-up to garbage; D07, D08, D16 stores; D12, D13 staff change.
- Distances: D11 to hall 19'-5"; D11 to bar 2'-11"; D11 to D20 18'-0"; garbage to nearest guest floor 17'-11"; D02 to D03 69'-8"; D05 to kitchen 18'-10"; D01 to D03 28'-8". Farthest pod from D11 = P4 at 54'-11" straight line, 3 risers.

## Adjacency
- 17 spaces, 136 pairs, 44 with a criterion: result 38 met, 6 partly, 0 not met.
- Avoid-pair rule: 10'-0" or more apart = met; shared wall under 300 mm = partly. Desirable via one space = met.
- Checks table must list every "partly" pair (a reviewer caught missing ones).

## Pod numbering (VANA)
- P1->1, P6->2, P2->3, P3->4, P5->5, P4->6. Renumber on whole tokens with a two-step mapping (temp names first), not regex (P1 matches inside P10).

## Code map (VANA)
- Folder `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`.
- `sheets_b.py` (shared): `_S03_ZONES`, `_S03_CATS`, `_S03_CONTROL`, `_S04_SPACES`, `_S04_LINKS`, `_S04_CRIT`, `_S04_FLOWS`, `_S04_POD_ROUTE`, `_S04_OPEN`; helpers `_s03_areas`, `_s03_table`, `_s03_doors`, `_s04_far`, `_s03_sheet60`, `_s03_titles`. Sheets `s03`, `s03a`, `s03b`, `s04`, `s04b`. Keys 03, 03A, 03B, 04, 04A.
- Build: `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 03 03A 03B 04 04A` (background, 2-4 min per sheet).
- `sheets_g4.py`: A-204 walk section as s11m (N-N' 1:40) and s11n (W-W' 1:60). Exec the A204 source text with owner values patched; never import it.
- Area and dims sheets: `sheets.py` s01 (zones, Table A), `sheets_b.py` s02 (chains, door schedule in 3 columns) and s02a (kitchen at 1:35).

## One-pass recipe
1. Freeze plan DXF, rooms JSON and owner values in one constants block.
2. Sheet 03 zoning: zone fills from `_S03_ZONES`, dashed zone edges, labels via clear_spot; band = zone schedule with swatches.
3. Sheet 03A levels: level fills, K.tag level labels; band = level diagram plus floor-levels table.
4. Sheet 03B FOH/BOH: guest and BOH fills, timber boundary, door tags; band = doors table plus legend.
5. Sheet 04 bubbles: grey structural base, ring bubbles (outer 26% filled), link lines; band = checks table plus key.
6. Sheet 04A flows: furnished grey underlay, `_S04_FLOWS` polylines with mid-arrows, 2A rule table, pod table, D11 1:20 detail, flow key, OWNER OPEN list.
7. One build, grep QC, check previews, export JPGs. Report one line per sheet with scale and QC.

### rishicad-plans-area-zoning/references/LEARNINGS_area_dims_01_02.md
# LEARNINGS — VP3-01 Area Distribution + VP3-02 Dimensioned Plan (VANA, R185)

Session: area-dims side chat, 17–18 Dec 2026. Source: final plan R185 DXF + rooms.json. Facts only.

## 1. Owner rules (and coordinator rules passed down)

- Units are feet-inches. Areas are given in SQ FT plus M2. Everything is a block. Anything not in the DXF is marked "ASSUMED" (shown as "A" on the sheet).
- Walls, doors, windows and levels stay exactly as R185: "NOTHING MOVED". R185 DXF, rooms.py, make_r185.py and sheetlib.py are read-only for sheet chats.
- Palette: muted portfolio palette, approved by the owner 17 Dec: cream, limestone, lime plaster, timber, bronze accent, olive, charcoal. No bright or saturated colour. Round-2 scores for 01–06 still carried a penalty from the old "monochrome" brief.
- Owner (via coordinator, 18 Dec): "not just aurelia method it should be technically correct also and make sure now every chat have to save token and work fast". In practice: batch edits, one rebuild per round, no repeated reads, short reports, and reviewers only after a clean build.
- Do not decide owner items; show each as **OWNER OPEN** on the sheet:
  - D15 width (1000 leaf vs NBC Part 4 assembly exit ≥ 2000)
  - 99 vs 100 covers
  - BOH 19.6% vs the brief's 20–27%
  - pond edge barrier
  - step-free pod route
  - bridge/gate width, bar low section, pod headroom, north arrow, hood height
- Source of truth per value:
  - covers: VP3-05 count (99)
  - doors and widths: VP3-02
  - pond levels and depth: VP3-14 (water +1'-3", coping +1'-6", bed/pebble top -0'-9" A, 2'-0" deep)
  - ceilings and lighting: VP3-07
  - FCU and hood: VP3-13
- Pod numbering map, used on the services sheets: P1→1, P6→2, P2→3, P3→4, P5→5, P4→6. VP3-02's pod key carries it as a "SET No." column.
- Brief values:
  - Building area: brief 5,760 sf approx.; R184 title block 7,924; R185 measured gross 7,823.
  - Covers: ≥ 100. BOH: 20–27% ("compact kitchen", memory says 27%).
- Every height is tagged AFFL or datum. Datum: FFL ±0'-0" = foyer finished floor.
- Edit only your own functions (`s01`, `_s01_*`, `s02`, `_s02_*`, `_S02*`). Use small exact Edit replacements and never rewrite a whole file; other chats edit s03–s05 in sheets_b.py at the same time.

## 2. Values and standards used

**Area method (VP3-01)**
- Room polygons come from rooms.json: 31 rooms, each with name, zone, ffl, sf, m2, poly and centre.
- Totals: gross 7822.54, floor (net) 7491.82, walls + columns 330.72, garden 542.24, envelope 8364.78, slivers 0.56 sf.
- Reconciliation is asserted in code:
  - rooms + slivers = floor
  - floor + walls = gross
  - gross + garden = envelope
  - garden polygon area = GARDEN
- Built-up means inside the outer wall faces and the curtain wall. Garden means inside the boundary wall but outside the curtain wall.
- Pods use the kerb circle (113.4 sf each, 680 total). The pond uses the water-edge boundary including the island and bridge (1,013 sf). VP3-03 shows 114 and 1,014; round from the same unrounded numbers.
- Headline split, added in round 2:

  | Area | sf |
  |---|---|
  | Enclosed rooms (29 = 31 minus pond and walkway) | 4,678 |
  | Water + landscape (pond 1,013 + walkway/decks/planting 1,800) | 2,813 |
  | Walls + columns | 331 |
  | Slivers | 0.6 |
  | **Gross** | **7,823** |
  | Garden | 542 |
  | **Envelope** | **8,365** |

- BOH = all 14 kitchen and staff spaces = 1,536 sf = 19.6% of built-up. This is below the brief band, so it is OWNER OPEN.
- Covers: 99 (pods 46, hall 37, bar 12, walkway 4). Pods by tag: P1 8, P2 8, P3 8, P4 7, P5 9, P6 6. All parsed from the VP3-05 DXF "COVERS BY ZONE" table.
- Use one cover basis only (99); never mix per-99 and per-100.
- NBC Part 4 dining factor 1.80 m²/person (advisory): seating area 212.4 m² / 1.8 = 118 persons vs 95 seated covers.
- Percentages are formatted `%.1f%%` everywhere. Rows are rounded, and totals come from the unrounded measure (say so in the table note).

**Dimensioning (VP3-02)**
- Grid X: A 5640, B 12005, C 21631, D 28751, E 39707. Grid Y: 1 -2140, 2 -7690, 3 -15258, 4 -20699 (mm, R185 coordinates).
- W–E: one closed chain tied to the grid. Points: BOH west face 2394, west facade 4357, grids A–E, east column face 40273, east boundary wall 42539. Overall 131'-9". Keep only this one overall; round 2 flagged three different overalls.
- N–S overall: BOH north face to south wall, 20917 = 68'-8". R184 note says 68'-4": confirm.
- Service corridor wall faces measure 1480 = 4'-10" clear; the R184 note says 5'-0". Foyer: 4562→7436.
- Room size W x D must be ≥ area: use the bounding box of the same polygon as the area. The old "clear face-to-face" sizes (`_S02_FACE`) came out smaller than the polygon area for 12 rooms, because polygons include door recesses and wall bands. Clear sizes belong in the dimension strings, not the size column. An assert guards this in `s02`.
- Doors: 24 R185 door blocks, tags D01–D25 with D09 unused. 17 tags come from R185 text; 7 are proposed (A): D17–D19 and D22–D25. Pairing is greedy nearest-centre within 1800 mm. VANA-DOOR-002+003 merge into D11.
- D08 cold room: block is a panel plus track. Opening is 698 (2'-3"); the sliding panel is 1515.
- Glazing W01–W10 and CW1/CW2 are measured on A-GLAZ; W09 has 2 panes. Curved curtain-wall lengths are taken along the middle ellipse.
- Pods are 12'-0" diameter kerbs. Setting-out uses the VANA-POD-KERB insert points from grid A/1.
- ft-in values round to the nearest inch, so a chain can differ from its overall by 1" (note this on the sheet).

## 3. Code map

- Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`
- `sheets.py` → `s01()` plus helpers:
  - `_S01_RGB`, `_S01_SHORT`, `_S01_BRIEF_COVERS`
  - `_s01_covers()`: VP3-05 DXF parse
  - `_s01_table()`: middle-aligned rows (vals, bold, swatch_rgb). The swatch fills column 0, so give it an empty KEY column.
  - `_s01_gauge()`, `_s01_rect`, `_s01_ln`
- `s01` views:
  1. Area plan: zone fills, dashed bronze A-AREA-BNDY lines where an edge is not wall-bounded, tags.
  2. Tables A (every space) + B (by zone).
  3. Reconciliation bar.
  4. Headline areas + circled-number key + Table D (levels) + Table E (brief vs drawing).
  5. Bar chart + Table F (covers) + Table G (functional roll-up).
  6. Gauges (BOH, NBC) + Table H (one basis) + Table C (statement).
- `sheets_b.py` → `s02()` plus helpers:
  - Tables: `_S02_DOOR` (block → nominal/type), `_S02_GLAZ`, `_S02_BETWEEN` (explicit tag → location), `_S02_FACE` (no longer used for sizes), `_S02_EQ` (equipment names)
  - Functions: `_s02_doors()`, `_s02_arc()`, `_s02_tag()`, `_s02_label_near()`, `_s02_level()` (S02-LVL block on A-ANNO-SYMB), `_s02_equip()` (labels R185 kitchen equipment on the 1:50 view), `_S02Col` (uses `sheets._s01_table`)
  - 1:50 BOH view via `K.enlarge(d, "VS-BOH-50", reg=(2300,-7700,23700,1100), 50, 30, 262, ...)`; `T()` maps source coordinates to paper.
- sheetlib (`K`) used: `sheet`, `base`, `clear_spot`, `leader_spot`, `own_obstacles`/`_own_hit`, `room_geom`, `src_inserts`, `obstacles`, `enlarge`, `finish`, `north`, `scalebar`, `mix`, `PAPER`.
- **Python:** use `A:\AUTO CAD\cadkit\.venv\Scripts\python.exe` with `PYTHONPATH=A:/AUTO CAD/cadkit`. It has fitz, shapely and ezdxf. The system Python 3.11 has no shapely; 3.12 has shapely but no fitz.
- Full build (QC, AutoCAD audit, DWG, PDF, preview, 6 crops), run from the plan3_sheets folder:
  - `python -c "import sheets; sheets.s01()"`
  - `python -c "import sheets_b; sheets_b.s02()"`
- Draft build: scratchpad `draft.py 01|02` monkeypatches `cadkit.pipeline.finish` to run QC only, then `rend.py` renders `*_ez.png` (4800 px) with crops. Run both drafts in parallel (`&` plus `wait`).
- Delivery: JPG max 2400 px from `*_preview.png` to `C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`, then file send.

## 4. Traps that cost time, and their fixes

- **Slow builds (15–30 min, hangs):** `own_obstacles` rebuilds after every msp addition. Fix: snapshot `_tree, _geoms = K.own_obstacles(d)`, set `K._own_hit = lambda d_, b: any(_geoms[i].intersects(b) for i in _tree.query(b))` during label placement, then restore it. Also use an adaptive `clear_spot` step: `max(50, min_dim/25)`.
- **Plot cross-talk:** a shared accoreconsole `kit_plot.scr` once put VP3-05 content into VP3-01's PDF. Always open the preview and confirm it shows the right sheet. Kill only an accoreconsole whose /i path is your own DXF, and only after it has hung more than 5 min.
- **Wrong interpreter:** the default python/py has no shapely or cadkit. See section 3.
- **Tool output truncation:** context-mode hooks truncate large Read/Bash output. Read with offset/limit, or write the output to a scratch file and read that.
- **Concurrent edits:** sheets_b.py import broke while another chat edited s05/ZONES. Wait and retry; never revert their changes.
- **Pie chart:** labels went off-frame, and the chart duplicated Table B. It was removed in round 2. Keep one chart (the bar chart).
- **Bold serif text striking table rules:** use middle-aligned text (`_s01_table`), and reuse it for VP3-02 via `_S02Col`.
- **Padded-only tag search:** many rooms fell back to bare numbers. Try padded first, then unpadded, then a narrower wrap, then a leader, and only then a circled number. List every circled-number room in a key table, or the reviewer calls the number unexplained.
- **Size vs area:** a guard on `_s02_clear` silently reverted the WC sizes; the advisor caught it. In the end, sizes come from polygon bounds (see section 2).
- **Unreliable door "between" heuristics:** probing either side of the block failed. Use the explicit `_S02_BETWEEN` table.
- **Level symbol struck its own text:** block entities on layer 0 count as obstacles. Put them on A-ANNO-SYMB, reserve "MMMM " ahead of the text, and start the text at lx + 3.9S.
- **Grid bubble struck by planting:** search the bubble position with a box the size of the text clear of LAND, and add a paper fill under the bubble.
- **Long labels in a small search area:** the 4-line pond label had no clear spot, so QC reported it as struck. Cut it to 2 lines and put the detail in the notes and schedules.
- **Text below 2 mm (QC "text-too-small"):** equipment labels drawn at 1.5 mm in the 1:50 view failed. The search height in source units is half the paper height (0.9 for 1.8 mm).
- **Long table cell vs column width:** QC reports "text-overlap" with the next cell. Shorten the text; do not widen the column into the next table.
- **Stale cross-sheet values:** rooms.json was renumbered at 17:14, so P2 is "+1'-6\" (ASSUMED)" but the R185 text reads "POD 2 +1'-6\"". s03 still hard-codes "P6 +1'-6\" ASSUMED". Read pod values from rooms.json; never hard-code them.

## 5. QC and review lessons

- **Final QC (18 Dec, round-2 fixes):**
  - VP3-01: 9.7, AUDIT [0, 0], DWG + PDF written
  - VP3-02: 9.6, AUDIT [0, 0], DWG + PDF written
  - The only items left are R185 source lines (zero-length A-FURN/A-EQPM, one duplicate). They cannot be fixed without editing the source.
- QC 9.5+ is a technical check only. Reviewer scores are separate:

  | Sheet | Self-run R1 | R2 | R3 | R4 | Coordinator R2 |
  |---|---|---|---|---|---|
  | VP3-01 | 6.0/8.6/7.0 | 7.5/9.3/7.5 | 8.0/9.4/8.0 | 8.3/9.7/8.3 | 6.0/6.5/5.5 |
  | VP3-02 | 7.0/6.5/6.0 | 6.5/6.0/6.5 | — | — | 6.0/5.0/5.5 |

  Not re-reviewed after the round-2 fixes.
- What reviewers punish most:
  - An internal contradiction: W x D smaller than the area; a door header count that does not match the tags; three overalls; a note that contradicts the plan labels; mixed cover bases.
  - Duplicated content (a pie plus a table plus a bar showing the same thing).
  - Unexplained bare numbers.
  - Owner items stated as decided.
  - Colour off the palette.
- Reviewers read the plotted PDF; the ezdxf render can differ. Judge drafts on `*_ez.png`, but check the final AutoCAD preview before delivering.
- Three lenses for these sheets: interior or restaurant architect; area specialist (01) or code/egress (02); opus-reviewer for drafting. Give reviewers the plot, not your conclusions.
- Still open for 9.5:
  - **VP3-01:** garden fill vs dotted strips; table lettering order (C last); view subtitles consistent.
  - **VP3-02:** opening chains on every wall; more 1:50 chains; hold clouds; W10 tag inside pod P3; label crowding at garbage/D04.
  - **Not in R185:** MEP, door heads, fire ratings, ramps.

## 6. One-pass recipe

1. Read the brief and fix list, the R185 values (rooms.json totals, VP3-05 covers, VP3-14 pond levels) and the OWNER OPEN list. Do not re-derive values another sheet owns.
2. Use the cadkit venv Python. Check `sheets_b` imports (another chat may be mid-edit).
3. Batch all edits in one go, as small exact Edit replacements in your own functions only. Rules while editing:
   - Every derived number has an assert: reconciliation sums, W x D ≥ area, door count = tags.
   - One cover basis (99). One W–E chain tied to the grid with one overall.
   - Sizes = polygon bounds; clear sizes = dimension strings.
   - Door schedule: count, tag range, D09 unused, R185 vs proposed (A).
   - OWNER OPEN tags on D15, covers, BOH %, pond barrier, pod steps.
   - Palette = portfolio hues only.
   - Tables have a KEY column when they carry a swatch. Plan labels ≤ 2 lines. Text ≥ 1.8 mm.
4. Draft both sheets in parallel (draft.py, QC only, then render). Fix every QC item that is not from R185 source. One more draft at most.
5. Run the full AutoCAD build (sequential, about 3–10 min each). Confirm QC ≥ 9.5, AUDIT [0, 0], DWG/PDF True, and that the preview shows the right sheet.
6. Save the JPGs (2400 px) to the portfolio folder and send them. Run three reviewers only now, on the clean plot. Fix, rebuild once, and report the scores honestly.
7. Report in a few lines: QC, AUDIT, what changed, scores (or "not re-run").

### rishicad-plans-area-zoning/references/LEARNINGS_zoning_adjacency.md
# Learnings: zoning, adjacency + flows, walk section (VP3-03 / 03A / 03B / 04 / 04A / 11M / 11N)

Chat: "VP3-03/04" (17-18 Dec 2026). Facts only.

## 1. Owner rules and preferences
- Palette: muted portfolio palette (owner 17-Dec, after "ZONING PLAN LOOK OFF"). No bright red, blue or purple fills. Owner approved it with "Looks right".
  - Guests: bronze, sand and limestone. Pods: deeper bronze. Pond and WC: water-grey.
  - BOH: timber. Service: soft charcoal. Staff: olive.
  - Code: `_S03_ZONES` in sheets_b.py.
- "Remove unnecessary write-ups, I want less write-up, legends only few important things."
  - At most 4-5 one-line notes per page.
  - One legend per page, showing only symbols that are drawn on it.
  - No explanatory paragraphs.
- "Divide both drawing on 2 separate pages with proper detailing": one main drawing per page; the second page is the same code + A/B.
- "Fix legends of every page and enlarge layout, remove unnecessary legend": drop commentary tables, % charts and duplicate summaries.
- "Enlarge plans more as well as legends and all ... in print I can't read it" (R6):
  - Text 2.5 mm minimum; legend swatches at least 8 x 5 mm.
  - Whole-site plans at 1:60. The title column is gone.
- Marked deletions on VP3-03:
  - "In 3rd image delete the plan". This was then corrected to: move FOH/BOH doors to its own sheet (VP3-03B), not delete.
- Marked deletions on VP3-03A: "delete this and make the chart shorter and smaller and enlarge plan".
  - Privacy gradient removed; floor-levels table = FFL + space only, one line each.
- Marked deletions on VP3-04 ("remove these"): adjacency matrix, schematic diagram, and the notes in the title column. Bubble plan only, plus checks + key.
- Marked deletions on VP3-04A ("delete this"): the 1:30 bridge-lanes view.
- Owner: "missing guest workflow via bridge" and "waiters can also go through the bridge ramp". Flows must show:
  - guests to P4-P6 over the timber bridge ramp;
  - waiters food-out + dirty-return over the bridge, in both directions.
- Owner: "this look incomplete or unprofessional". The flows plan needs the furnished R185 underlay (furniture, planting, pond, bridge) in grey, not bare walls.
- "Technically correct also, not just Aurelia method." Every value, calc and code check must be right.
- Work lean: batch edits, one build per round, short reports.
- Never decide owner items. Show them as OWNER OPEN, one line each:
  - D15 width;
  - D11 trolley ramp + shared pass lobby (health authority);
  - step-free entry, pod route and accessible-WC route;
  - bridge width 3'-0" + pond barrier;
  - 99 vs 100 covers;
  - pod headroom.
- Pod numbering is the R185 tags, POD 1..6 (rooms.json renumbered 17-Dec 17:14). Map, once: P1->1, P6->2, P2->3, P3->4, P5->5, P4->6.

## 2. Values and standards
- Areas: R185 rooms.json, 31 rooms. Built-up 7,823 SQ FT = 726.8 M2.
  - Pod 113 each; pod zone 6 x 113 = 678.
  - Pond 1,013. Kitchen + stores (B1 + B2) 1,013.
  - BOH = B1 + B2 + S1 + T1, measured 1,536 (the room rows round to 1,537; say so in a note).
  - Dining (F2 + F3) 2,284-2,286. Per cover: 99 covers, 23.1 SQ FT = 2.14 M2, against NBC 1.80 M2/p.
- Rounding:
  - Room SQ FT is rounded as VP3-01.
  - Zone and category SQ FT = sum of the room rows shown.
  - M2 and % are converted per row (sums within +/- 0.1).
  - The earlier largest-remainder method was rejected by the reviewers (113 shown as 10.6 and 10.5 m2).
- Levels (datum +/-0 = foyer FFL; AFFL = above the hall floor +0'-6"):
  - road -1'-6"; foyer +/-0;
  - hall, bar, WCs and BOH +0'-6"; walkway +1'-0";
  - P1, P2 +1'-6"; P3, bridge, decks +2'-0"; P4, P5, P6 +2'-6";
  - pond water +1'-3", bed -0'-9" (2'-0" deep), coping +1'-6" (VP3-14).
  - Riser 6" = 152 mm is over the NBC 2016 Part 4 assembly-stair limit of 150 mm: set 150 mm when the levels are fixed.
- Section values (owner 18-Dec):
  - Roof soffit 25'-0" AFFL.
  - GRG vault +22'-0" AFFL at the walls, +24'-0" at the tree.
  - Cove bulkhead underside +8'-0", top +10'-0".
  - Pod canopy rim 7'-6", crown 8'-0" above the pod floor. Note: "verify 7'-6" clear vs NBC Part 3".
  - Hood underside +6'-6".
- Doors (R185 tags):
  - D03 is the only guest entry. D15 is the garden exit; NBC assembly exit >= 6'-7" (2000 mm) is OWNER OPEN.
  - D11 is the pass lobby -> walkway pair of leaves, 2 x 2'-3" (from the R185 blocks). Rule 2A: west leaf OUT (food), east leaf IN (dirty).
  - D21 is a 3'-0" slider, kitchen -> bar. D20 is the guest WC.
  - D01 staff, D05 goods 5'-0" double, D02 garbage, D04 wash-up -> garbage.
  - D07, D08, D16 are stores off the corridor; D12, D13 staff change.
- Measured distances:
  - D11 -> hall 19'-5"; D11 -> bar 2'-11"; D11 -> D20 18'-0".
  - Garbage -> nearest guest floor 17'-11"; D02 -> D03 69'-8"; D05 -> kitchen 18'-10"; D01 -> D03 28'-8".
  - Farthest pod from D11 = P4, 54'-11" straight line (not P3), 3 risers.
- Adjacency matrix (17 spaces, 136 pairs, 44 with a criterion): 38 met, 6 partly, 0 not met.
  - Avoid-pair rule: >= 10'-0" apart = met; shared wall < 300 = partly.
  - Desirable via one space = met.
- Scales:
  - R6: whole-site plans 1:60 (50 does not fit: 830 mm wide).
  - Sections: N-N' 1:40, W-W' 1:60. D11 detail 1:20.

## 3. Code map
- Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`.
- Build: `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 03 03A 03B 04 04A 11M 11N`. Run it in the background; about 2-4 min per sheet.
- sheets_b.py (shared with other chats; my functions only):
  - Data:
    - `_S03_ZONES` (10 zones: key, label, full label, tint, category, rooms). `_S03_CATS`, `_S03_ZONE_OF`, `LEVELS` (shared with sheets_d), `LEVEL_RGB`, `_PODS`.
    - `_S03_CONTROL` (door, offset, from>to, role). `_S04_SPACES` (17 bubbles at real positions). `_S04_LINKS` (R185 doors/openings). `_S04_CRIT` (2 required, 1 desirable, -1 avoid).
    - `_S04_FLOWS` (8 flows: name, rgb, linetype, runs, text; the bridge runs for guests, waiters out + dirty return). `_S04_POD_ROUTE`, `_S04_OPEN` (7 owner-open lines).
  - Helpers:
    - `_s03_areas`, `_s03_sum`, `_s03_row`, `_s03_table` (bold rows, returns bottom + row tops), `_s03_swatch`.
    - `_s03_doors()` (tag -> door centre; D11 = pair midpoint). `_s04_far()` (farthest pod from D11). `_s04_status`, `_s04_link`, `_s04_arrow`, `_s04_data()`, `_s04_open()`.
    - `_s03_sheet60()` (K.sheet with 1:60 config: S, X0, Y0 = 60, 394, -33417). `_s03_titles()` (title P(25,168), scalebar (300,170), north (712,120)).
  - Sheets:
    - `s03` = VP3-03: zoning plan + zone schedule/legend.
    - `s03a` = VP3-03A: level zoning + level diagram + floor-levels table.
    - `s03b` = VP3-03B: FOH/BOH separation + control doors table.
    - `s04` = VP3-04: bubble plan + adjacency checks + bubble key.
    - `s04b` = VP3-04A: operational flows on the furnished plan + 2A rule + pod service + D11 1:20 + flow key + owner open.
    - `_s04_prev` (old combined sheet) is kept for reference.
  - `SHEETS` keys: 03, 03A, 03B, 04, 04A.
- sheets_g4.py (mine): A-204 walk section as `s11m` (N-N') and `s11n` (W-W').
  - It reads `plan3_sections_R185/A204_walk_R185.py` as TEXT: it slices from "# ---- chainage" to "section_N(150, 635)", applies exact string replacements, and execs the result in a namespace with this sheet's `d`.
  - Owner values are patched in: sec_kit.ROOF, vana_parts.ROOF, VAULT, CAB_LIP, CAB_DOME.
  - `d._t` is wrapped to enforce MIN_TXT.
  - Placement: pass px + SL.X0 / SL.S, py + SL.Y0 / SL.S. Figures: `SL.human(d, *v.X((u, z)), k=sheetS / viewS)`.
- sheetlib.py (the coordinator's; do not edit):
  - `sheet()`, `finish()` (QC + AutoCAD audit + DWG + PDF + crops), `Mini` (key plans), `base_block`, `clear_spot`, `tag`, `obstacles`, `human`.
  - MIN_TXT = 2.5. TB_SHIFT = 41 (no title column).
- Outputs: `VP3-xx/VP3-xx_TITLE.{dxf,dwg,pdf,_preview.png,_r0c0..r1c2.png,_QC.json}`.
  - JPG copy (2400 px) to `C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`. Superseded JPGs go to `_superseded/`.

## 4. Traps and fixes
- Other chats edit sheets_b/c/d concurrently. Rules:
  - Re-read just before each Edit, and make only exact unique replacements.
  - Never sed-replace a line that also exists in another chat's function: the `K.north(d, 700, 40)` / scalebar lines are shared with s05.
  - Before each build, loop `py_compile` until all of sheets*.py compile; another chat's mid-edit gives a transient SyntaxError.
- Shared AutoCAD Core Console queue:
  - An empty or locked PDF ("EmptyFileError", "PermissionError ... .tmp.pdf") means another plot or a viewer holds the file. Delete *.tmp.pdf and rebuild that one sheet.
  - A hung accoreconsole holding your DXF: kill it by PID.
- A long heredoc + Python patch in Bash can hang the shell (2-min timeout). Write the patch file with Write, then run it.
- Bash `&` parallel launches are blocked. Use `run_in_background`, or a single `run.py` with several keys.
- Label placement:
  - The box size used for the clear-spot search must match the real text height (MIN_TXT 2.5, not 2.0). Otherwise you get struck labels.
  - Use obstacles = STRUCT | FURN | A-FURN-SEAT | L-WATR-EDGE | A-FLOR-PATH plus the flow-line buffers.
- Text enlarged to 2.5 mm creates new clashes in source-generated sections:
  - Drop non-essential source labels (GARDEN GLASS, EAST GARDEN DOOR, RAMP STARTS, deck tag).
  - Merge "POD n" + "FLOOR x" into one label.
- Removing one tuple from a loop literal can leave `((a, b, c))`, which is not a tuple: keep the trailing comma.
- `K.tag` / `clear_spot` take MODEL layers; `tp()` takes PAPER coordinates; `t()` takes MODEL coordinates. Both use h in paper mm.
- At sheet scale 75 or 60, P() changes with the config: always place via P(), never hard-coded model numbers.
- Keep the source folder plan3_sections_R185 read-only: never import A204 as a module (its top level saves a DXF there).

## 5. QC and review lessons
- The QC score (struck / overlap / outside-frame) is technical only; reviewer scores are separate. Report both honestly.
  - Reached: R2 restaurant/interior/opus 8.5/8.3/8.8 (03) and 8.0/7.8/8.4 (04). Never 9.5.
- Reviewers caught real errors:
  - Pod 114 vs 113, pond 1,014 vs 1,013.
  - BOH term inconsistent with VP3-01.
  - Covers 100 vs 99.
  - Farthest pod P3 vs P4.
  - Matrix "partly" pairs missing from the checks table.
  - Staff/foyer: matrix vs table contradiction.
  - 726.7 vs 726.8 m2.
  - Arithmetic of the zone subtotals.
- Always re-check against VP3-01 (area source), VP3-05 (covers), VP3-14 (pond), VP3-02 (doors) and VP3-07 (ceilings).
- Look at the plotted PNG myself after every build: crops plus the full sheet. Fix empty zones and clashes before sending.
- The north-arrow "N" side comes from the R185 block (sheetlib); do not redraw it.

## 6. One-pass recipe (all seven sheets)
1. Read rooms.json and the R185 DXF via sheetlib. Confirm the shared values above against VP3-01/05/14/02/07.
2. In sheets_b.py create each sheet with `_s03_sheet60(code, drawing, "PLAN 1:60 @ A1", status="FOR REVIEW - OWNER ITEMS OPEN\nNOT FOR CONSTRUCTION", scale=75, notes=[<= 5 one-liners])`, then `_s03_titles()`. Put every table and legend in the bottom band: top y 158, x 25..790.
   - 03: zone fills (`_S03_ZONES`) + dashed zone edges + category outlines + labels via clear_spot; band = zone schedule (zone rows, walls, total) with swatches as the legend.
   - 03A: LEVELS fills (stepped tints) + deck fill + K.tag level labels; band = level diagram (x 30, base 100, segment 60, kz 1.7) + floor-levels table at x 470.
   - 03B: guest/BOH fills + timber boundary + red door dots + K.tag door tags; band = doors table (x 25) + legend (x 400).
   - 04: grey STRUCT base + ring bubbles (fill only the outer 26%) + required/desirable/partly link lines + garbage separation; band = checks table (x 25) + bubble key (x 400).
   - 04A: furnished grey underlay (STRUCT | FURN | EDGES | LAND) + `_S04_FLOWS` polylines with mid-arrows + door/room labels via clear-spot (2.6 mm boxes); band = 2A table + pod table + owner open (x 25), D11 1:20 detail (x0 400), flow key (x 590).
3. sheets_g4.py: exec the A-204 functions with the owner values patched, N at view 40 (pW0 62, z0 219) and W at view 60 (X0 at 109, z0 249), + figures + a 4-row legend at PANEL_X.
4. Build once: `run.py 03 03A 03B 04 04A 11M 11N`. Fix any struck label in a single pass. Export the JPGs and send them.


## SKILL: rishicad-plumbing-water

# rishicad-plumbing-water

Full learnings: `references/LEARNINGS_plumbing_pond.md`. Related owner memory: owner-plumbing-convention (WC stubs go to outside stacks; Aurelia ws2 F3 colours).

## Owner rules
- Colours (from Aurelia ws2 F3 drawing): BLUE cold water, RED hot water, PURPLE soil pipe, GREEN waste pipe; kitchen waste is a third system, drawn orange. "Purple pipe only from WC and urinals."
- Soil, washroom waste and kitchen waste never mix above ground; they join only in MH / IC / GT. Washroom waste differs from kitchen waste. Kitchen: dish-washing and food-making waste pipes separate, each with its own inlet to GT-1.
- Accessible soil line separate from male and female soil lines; may run through the wall chase.
- Nahani traps: at every WC, basin and urinal. Double vanity basin shares one nahani. First place nahani under the basins. WC and shower nahani in the corner of the space. Urinal traps below the urinal. Never inside a wall: a trap is always on the floor.
- Trap-to-trap chaining (owner asked max 3 inlets, one outlet): drawn as each trap outlet joining by a WYE on the next trap's outlet pipe, max 3 per group. Never trap into trap (one trap per fixture, IS 1742 / NBC Part 9).
- Washbasin and women's washroom waste connect to the women's washroom gully trap.
- Water supply: hot and cold come separate from roof outside the building and travel through the wall. One CW + HW down-take pair per zone: DT-1 guest WCs, DT-2 BOH, DT-3 kitchen. Staff washroom soil and waste stacks sit beside the zone's down-takes on the same outside face.
- Nothing may block the ramp (a float valve in the ramp path was rejected).
- Pond: boundary seamlessly flowing, not breaking at every point; edge wraps the water arm between the two south pods in a U; border thin; coping 150 mm.

## Values (ASSUMED unless R185 says otherwise)
- Pipe sizes: CW/HW down-takes 25; fixture drops 15; soil 100 (WC 100; urinal branch 50); basin branch 40 (uPVC/PP, no bottle trap); shower 50; nahani outlet 100 x 75; washroom waste collectors 75; kitchen waste 75-100 (PP-HT); vents 75, terminating 600 above roof; site sewer 150.
- Falls: 1:40 for 50-100 mm pipes; 1:80 for 150 sewer. Invert at each run head -450 below FFL; IL = head - L/40. GT-1 out = in - 75. Wet floors fall 1:100 to nahani.
- Traps: 18 nahani + 3 kitchen gullies = 21. Water seal 50 min. Waterproofing up 150 at walls, 1800 in showers.
- Water: mains to UG sump 10,000 L; transfer pumps 1 working + 1 standby; OHT 5,000 L with float cut-off. HW from roof solar or heat-pump store. Wash-up HW = DT-3; geyser K10 dropped (one source).
- Chambers: MH-1 (1200,-8250), IC-1 (1200,-7870) west of BOH; MH-2 (19000,900); MH-3 (26200,-1100); GT-1 1000 L (16500,900); IC-3 (25600,-1100). Pond drainage to new MH-4 (civil); MH-3 too high.
- Stacks (model mm): SVP-1 (26050,-1650), SVP-3 (26350,-1650), SVP-4 (23800,-1800), WP-1 (25600,-1450), SVP-2 (4030,-7750), WP-2 (2803,-7750), KP-1 (16500,150). DT pairs CW/HW: G (28150,-1700)/(28400,-1700); B (3400,-7750)/(3700,-7750); K (18200,150)/(18500,150).
- Materials: CW/HW CPVC SDR 11 (HW insulated 13); soil uPVC SWR Type B; waste Type A; kitchen PP-HT; site sewer uPVC SN8 / RCC NP2.
- Colours: soil (150,72,160); waste (78,170,72); kitchen waste (204,112,36); pond drainage brown (150,98,58).
- Pond: water +1'-3", coping +1'-6", bed -0'-9" (pebble top), depth 2'-0" (610); VP3-14 is the level source. WF-01 lip +2'-9", step +2'-0"; island cap +2'-0". Edge build-up: 150 RCC upstand with cast 75 x 150 channel, 25 open slot, SS 316 lip, 150 x 50 limestone coping. Shell RCC M30 to IS 3370, 250 raft.
- Balance tank 1.8 x 0.9 m plan x 1.5 m deep (ASSUMED). Make-up CW 15 float valve ~0.3 L/s; air gap 30 (2 x bore, NBC Part 9). Pump 11 L/s; 2 sand filters 900 dia; UV 40 m3/h.
- Pond depth conflict to resolve: VP3-02/06 show 3'-3" bed, VP3-14 shows 2'-0". Pond depth is OWNER OPEN.

## Scales
- VP3-10 plan 1:60 via configure wrapper S=60, X0=394, Y0=-31780 (sewer route kept). VP3-10A views 1:20, D1 1:10.
- VP3-14 plan 1:30. VP3-14A sections S1/S2 1:20, S3/S4 1:25, details D1/D2 1:5, D3/D5 1:10, D4/D6 1:25. 1:10 sections do not fit (about 925 mm needed vs 811).

## Code map (VANA)
- `sheets_c.py` (shared): `FIXT_TYPE`, `MH`, `S10_OBS`, `_s10_tag`, `_s10_enlarge(d, reg, key, at, src, sc)`, blocks VS-NT, VS-CO, VS-TUN, VS-AAV, VS-GT, VS-VENT, `S10A_VIEWS`, `S10A_TAGS`, `_s10_d1`, `_s10a`, `S10_NOTES`, `s10()` (builds VP3-10 and 10A). `_s10_schematic` no longer called.
- `sheets_e.py` (owned by pond chat): `_smooth` (Gaussian ring smoothing, sigma 2.5), `_spl` (closed C1 SPLINE), `_pond_raw` (R185 room unioned with L-WATR-EDGE arm), `plan()`, `plan_text()`, sections `s1_edge`, `s2_cascade`, `s3_island`, `s4_tank`, details `d1_slot`..`d6_sump`, `SPEC`, `PEN`, `ELEC`, `legend()`, `S14_NOTES`; `s14()` plan (global PA, R) and `s14a()` sections and details.
- Build: `cd plan3_sheets && python -c "import sheets_c; sheets_c.s10()"` and `python -c "import sheets_e; sheets_e.s14(); sheets_e.s14a()"` (background; s10 about 4-5 min).
- Export JPG: PIL thumbnail (2400, 2400), quality 92.

## Traps
- Pond room polygon has about 3,900 vertices in 1 mm steps: mitred buffer breaks at every point. Smooth first, buffer with join_style=1, draw as SPLINE. Overall dims use raw R185 bounds, not smoothed.
- `_s10_enlarge` copies only LINE, LWPOLYLINE, INSERT: redraw stack and DT circles on 10A.
- Name clash between helper `s10_out` and dict `s10_out`: renamed `s10_setoj`.
- S10_DT local to s10 gave NameError in _s10a: pass static coordinates.
- Python splice edits: assert count == 1; use unique end marker; delete a whole notes list if removing it (dangling `])`).
- Text at 2.5 mm needs tag h=2.5, spreading with text_width + 4, wider columns, short cells ("uPVC / PP").
- North arrow text overflows past about x 760: place at x <= 705.
- PA and R are module globals in sheets_e: set them inside s14 with `global PA, R`.
- QC 9.5 is the floor on VP3-10 (2 zero-length lines and 1 duplicate come from the R185 base).
- Layer lineweight: K.layer for L-WATR and L-WATR-EDGE on 14A.

## Recipe
1. Check the owner colour and trap rules above; do not edit the R185 DXF.
2. VP3-10: keep s10 routing (nahani rules, wye chaining, collectors, stacks, chambers, invert rows). Bottom band at y 132: fixtures, runs, stacks, materials, notes. Right column x 708: legend and BOH riser. Title (665,118), scale bar (668,92), north (700,45).
3. VP3-10A from the same call: views at 1:20, points table each, D1 at 1:10 at (2,90), legend (665,560), notes (665,440).
4. VP3-14 at scale 30: plan and plan_text; legend (535,575); penetrations (630,575) with D6 below; notes (535,392); spec table (-20,112); title (595,172); north (705,60).
5. VP3-14A at 50: S1 (77,463), S2 (329,463), S3 (612,456) with human figures; D1-D5 row near y 300; S4 (8,150); levels table (300,160); notes (520,160).
6. Build, read QC JSON, fix overlaps, look at preview, export JPGs, one-line report per sheet.

### rishicad-plumbing-water/references/LEARNINGS_plumbing_pond.md
# Learnings: VP3-10 / 10A plumbing + VP3-14 / 14A pond (VANA Plan 3 R185), 18 Dec 2026

## 1. Owner rules and preferences
- Colours (owner, from his Aurelia ws2 F3 plumbing drawing): "BLUE COLD WATER RED HOTWATER PURPLE SOIL PIPE GREEN WASTE PIPE". Kitchen waste is a third system, drawn orange.
- "WASTE PIPE ARE SEPERATE SOIL PIPE SEPERATE AND COLD AND HOT". Soil, washroom waste and kitchen waste never mix above ground. They join only in MH / IC / GT.
- "Purple pipe only from wc and urinals".
- "WASHRROM WASTE PIPES WILL BE DIFFERENT FROM KITCHEN BOTH WILL BE DIFFREMT".
- "IN KITCHEN SEPEARTE DISH WASHING AND FOOD MAKING PIPELINES SEPERATE WASTE PIPE". Two pipes, each with its own inlet to GT-1.
- "SEPERATE MALE FEMALE AND ACCESSIBLE SOIL PIPE LINE". Accessible soil may run through the wall chase.
- Nahani trap rules:
  - At every WC, every basin and each urinal.
  - "DOUBLE VANITY BASIN SHARE NAHANI TRAP".
  - "1st place nahani trap under the basins".
  - "WC AND SHOWER NAHANI TRAP ARE IN CORNER OF VERY SPACE".
  - Urinal traps go below the urinal.
  - "YOU CAT GIVE WASTE PIPE NAHANI TRAP INSIDE WALL": a trap is always on the floor, never in a wall.
  - Owner asked for trap-to-trap chaining with "MAXIMUM 3 INLETS ... ONE OUTLET". For code compliance (one trap per fixture, NBC Part 9 / IS 1742) this is drawn as each trap outlet joining by a WYE on the next trap's outlet pipe, max 3 per group. Never trap into trap.
- "CONNECT COMMON WASHBASIN AND WOMEN WASHROOM WASTE PIPE TO WOMEN WASHROOM GULLY TRAP".
- Water supply:
  - "Hot and cold water supply will also come separate from roof outside building and travel through wall".
  - One CW + HW down-take pair per zone: DT-1 guest WCs, DT-2 BOH, DT-3 kitchen.
  - "STAFF WASHROOM SOIL AND WASTE PIPE WIL ALSO EXIST WHERE BLUE AND RED WATER SUPPY IS THERE": stacks sit beside the zone's down-takes on the same outside face.
- Nothing may block the ramp. Owner asked "WHY 1 FLOAT VALVE COMING IN THE WAY OF RAMOP".
- Pond:
  - "make the pond boundraris seamlessly flowy not like this breaking on every point".
  - The edge wraps the water arm between the two south pods in a U (owner's red sketch).
  - "make the border thin". Coping narrowed to 150 (owner: "Narrow to 150").
- Sheets (round orders R3–R6):
  - Split two-drawing sheets onto two pages (xx / xxA).
  - Less write-up: max ~5 short notes per page.
  - One legend per page, listing only the symbols used.
  - Drop non-essential tables.
  - Enlarge the drawings; text ≥ 2.5 mm.
  - A 6'-0" figure in every section.
  - Monochrome portfolio palette; plumbing colours are the only accents.
- General: ft-in units; everything a block; mark ASSUMED / OWNER OPEN. R185 DXF is read-only.

## 2. Values and standards used (all ASSUMED unless R185)
- Pipe sizes:
  - CW/HW down-takes 25, fixture drops 15.
  - Soil 100 (WC 100, urinal 50 branch).
  - Branches: basin 40 (uPVC/PP, no bottle trap), shower 50.
  - Nahani 100 x 75 outlet; washroom waste collectors 75.
  - Kitchen waste 75-100 (PP-HT).
  - Vents 75, terminating 600 above the roof. Site sewer 150.
- Falls and inverts:
  - Falls 1:40 for 50-100 mm pipes, 1:80 for the 150 sewer.
  - Invert at each run head -450 below FFL; IL = head - L/40.
  - GT-1 out = in - 75.
  - The drainage-runs table is computed in s10 (inv_rows).
- Traps: 18 nahani + 3 kitchen gullies (KG) = 21. Water seal 50 min (IS 1742). Wet floors fall 1:100 to the nahani. Waterproofing up 150 at walls, 1800 in showers.
- Water:
  - Mains -> UG sump 10,000 L -> transfer pumps 1W + 1S -> OHT 5,000 L (float cut-off).
  - HW from a roof solar / heat-pump store.
  - Wash-up HW = DT-3; VP3-09 geyser K10 to be dropped (one source).
- Chambers:
  - MH-1 (1200,-8250) and IC-1 (1200,-7870) west of the BOH block.
  - MH-2 (19000,900), MH-3 (26200,-1100), GT-1 1000 L (16500,900), IC-3 (25600,-1100).
  - Pond drainage goes to new MH-4 (civil); MH-3 is too high.
- Stacks (model mm):
  - SVP-1 (26050,-1650), SVP-3 (26350,-1650), SVP-4 (23800,-1800), WP-1 (25600,-1450).
  - SVP-2 (4030,-7750), WP-2 (2803,-7750), KP-1 (16500,150).
  - DT pairs (CW, HW): G (28150,-1700)/(28400,-1700); B (3400,-7750)/(3700,-7750); K (18200,150)/(18500,150).
- Materials: CW/HW CPVC SDR 11 (HW insulated 13); soil uPVC SWR Type B; waste Type A; kitchen PP-HT; site sewer uPVC SN8 / RCC NP2.
- Colours: SOIL_RGB (150,72,160), WASTE_RGB (78,170,72), KWASTE_RGB (204,112,36). Pond drainage is brown (150,98,58).
- Pond levels and geometry:
  - Water +1'-3" and coping +1'-6" (R185 NOTE). Bed -0'-9" (pebble top). Depth 2'-0" (610). VP3-14 is the source for pond levels.
  - WF-01 lip +2'-9", step +2'-0". Island cap +2'-0".
  - Edge build-up: 150 RCC upstand with a cast 75 W x 150 channel, 25 open slot, SS 316 lip angle, 150 x 50 limestone coping. Shell RCC M30 to IS 3370, 250 raft.
  - Balance tank 1.8 x 0.9 m plan (R185) x 1.5 m deep (ASSUMED).
  - Make-up CW 15 float valve ~0.3 L/s, ~1.1 m³/day; air gap 30 (≥ 2 x bore, NBC Part 9).
  - Pump 11 L/s; 2 sand filters 900 dia; UV 40 m³/h. WF-01 sheet 9 mm at 17 head, 6 L/s.
- Scales (R6):
  - VP3-10 plan 1:60, via a configure wrapper: S=60, X0=394, Y0=-31780 (sewer route kept on the sheet).
  - VP3-10A views 1:20, D1 1:10.
  - VP3-14 plan 1:30 (R crop (18800,-21950,35000,-8300), PA (-20,122)).
  - VP3-14A sections S1/S2 1:20, S3/S4 1:25, details D1/D2 1:5, D3/D5 1:10, D4/D6 1:25. 1:10 sections do not fit: about 925 mm needed vs 811 available.

## 3. Code map
- Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets`. Python: `A:/AUTO CAD/cadkit/.venv/Scripts/python.exe`. The system python has no ezdxf.
- `sheets_c.py` (shared file):
  - `FIXT_TYPE`, `MH`, `S10_OBS`.
  - `_s10_tag`: clear-spot label plus leader.
  - `_s10_enlarge(d, reg, key, at, src=None, sc=50)`: copies the P- network from the src msp into a block, scaled. const_width x sc/50.
  - `_s10_blocks`: blocks VS-NT, VS-CO, VS-TUN, VS-AAV, VS-GT, VS-VENT.
  - `_s10_schematic`: no longer called.
  - `S10A_VIEWS`, `S10A_TAGS`, `_s10_d1(d, px, py, sc)`: nahani detail.
  - `_s10a(src, fix, rgb)`: builds VP3-10A.
  - `S10_NOTES`.
  - `s10()`: builds VP3-10, then calls `_s10a`, so one call gives both pages. SHEETS "10" and "10A" both map to s10.
- `sheets_e.py` (VP3-14 only, owned):
  - `_smooth(poly, sigma=2.5)`: Gaussian ring smoothing, max drift about 190 mm.
  - `_spl`: closed C1 SPLINE via ezdxf `global_bspline_interpolation`.
  - `_pond_raw()`: R185 room outline unioned with the L-WATR-EDGE arm hatch between the pods.
  - `_pond()`, `plan()`, `plan_text()`.
  - Section and detail functions: `s1_edge`, `s2_cascade`, `s3_island`, `s4_tank`, `d1_slot`..`d6_sump`. All use `Sec(d, px, py, scale)`.
  - Data: `SPEC`, `PEN`, `ELEC`, `legend()`, `S14_NOTES`.
  - `s14()` builds the plan page (scale 30, global PA/R). `s14a()` builds sections and details (scale 50).
- Build (run in the background; s10 takes about 4-5 min including the AutoCAD pass):
  - `cd plan3_sheets && python -c "import sheets_c; sheets_c.s10()"`
  - `python -c "import sheets_e; sheets_e.s14(); sheets_e.s14a()"`
  - Output goes to the VP3-xx/ folders: DXF, DWG, PDF, `*_QC.json`, `*_preview.png`.
- JPG export: PIL, thumbnail (2400,2400), quality 92, to `C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`.
- What each sheet draws:
  - VP3-10: plan with CW/HW/soil/waste/kwaste, NT/KG, stacks, MH/IC/GT, sewer to the outfall. Fixtures table, drainage runs (inverts), stacks table, materials, notes, legend, BOH riser.
  - VP3-10A: guest WC block, BOH change + WC and wash-up enlarged 1:20, each with a points table. D1 nahani trap section, legend, notes.
  - VP3-14: pond plan (smooth spline edge, 150 coping band, slot, CJ, bays B1-B6, OL/RI/UW, cuts S1-S3, tank). Legend, penetrations, D6 sump, notes, spec schedule.
  - VP3-14A: S1-S4 with 6'-0" figures (K.human, k = 50/section scale), D1-D5, levels table, notes.
- sheetlib (do not edit): `K.sheet`, `K.finish`, `table` (min text MIN_TXT = 2.5), `para`, `tp`, `t`, `K.human`, `K.north`, `K.scalebar`, `K.base`, `K.base_block`, `K.src_inserts`, `K.clear_spot`. The title column has been removed (R6), so notes must be drawn on the sheet itself.

## 4. Traps that cost time
- A name clash between a helper `s10_out` and the dict `s10_out`. Fixed by renaming the helper to `s10_setoj`.
- `S10_DT` is local to s10 and gave a NameError in `_s10a`. Pass static coordinates instead (`S10A_TAGS`).
- Python splice and replace edits:
  - Always assert count == 1.
  - Do not compute offsets before another edit changes the string.
  - Use a unique end marker (`r_ = K.finish(d, "VP3-10"`). `return r_` occurs earlier inside s10 helpers.
- Removing a K.sheet notes list leaves a dangling `])`. Delete the whole list.
- `notes=notes=...` from a regex splice is a syntax error. Always run `import` after an edit.
- Other chats edit sheets_c.py at the same time. Re-read before each edit, use small exact edits, never rewrite the file.
- `_s10_enlarge` copies only LINE, LWPOLYLINE and INSERT. Stack and DT circles must be redrawn on 10A.
- R185 pond room polygon has about 3,900 vertices in 1 mm steps, so a mitred buffer breaks at every point. Smooth first, buffer with join_style=1, then draw as SPLINE. Overall dims must use the raw R185 bounds, not the smoothed ones.
- Text bumped to 2.5 mm needs:
  - `_s10_tag` h=2.5;
  - tag spreading with `text_width(..., 2.5 * K.S) + 4`;
  - wider table columns;
  - shortened table cells, e.g. "uPVC / PP", and "NAHANI FLOOR TRAP" via `.split(" (")[0]`.
- After R6, K.RIGHT_X and TITLE_Y no longer match the frame. Use explicit paper x: right column at 708 for 1:60, 665 for 10A, 535-630 for 14. North arrow text overflows past about x 760, so place the north arrow at x ≤ 705.
- With scale changes PA/R are module globals in sheets_e. Set them inside s14 (`global PA, R`).

## 5. QC and review lessons
- QC 9.5 on VP3-10 is the floor: 2 zero-length lines + 1 duplicate come from the R185 base import and cannot be fixed in the sheet.
- Typical QC hits:
  - text-overlap (table columns, tag rows);
  - text-struck-by-line (labels on pipe runs; move the `near` point);
  - leader-through-text;
  - text-outside-frame (title / north near the right edge);
  - layer-without-lineweight (set K.layer for L-WATR / L-WATR-EDGE on 14A).
- Always look at a downscaled preview (about 1100-1400 px) after each build; QC alone misses crowded tags.
- Earlier reviewer rounds flagged double trapping, missing sizes, stacks away from down-takes, the bar fixtures HOLD, RWP scope, pond depth and level consistency (VP3-02/06 still need -0'-9" bed) and the tank PD-14 dimensions.

## 6. One-pass recipe
1. Check memory `owner-plumbing-convention.md` and this file. Do not edit the R185 DXF.
2. VP3-10:
   - Keep the s10 routing as is: nahani placement rules, wye chaining, collectors, stacks, chambers, invert rows.
   - Sheet via the 1:60 configure wrapper.
   - Bottom band at y 132: fixtures (0), runs (212), stacks (405), materials (555), notes (405,60).
   - Right column x 708: legend (filtered by used INSERT names / line layers), BOH riser. Title at (665,118), scalebar (668,92), north (700,45).
3. VP3-10A comes from the same call:
   - Views from `S10A_VIEWS` at 1:20, points table each, tags spread above or below the frame, overall dims.
   - D1 at 1:10 at (2,90). Legend at (665,560), notes at (665,440).
4. VP3-14 at scale 30:
   - plan() then plan_text().
   - Legend at (535,575); penetrations at (630,575), with D6 below it; notes at (535,392).
   - Spec table at (-20,112); title at (595,172); north at (705,60).
5. VP3-14A at scale 50:
   - S1 (77,463), S2 (329,463), S3 (612,456), each with K.human.
   - D1-D5 on row y≈300 (titles at 250); S4 at (8,150).
   - Levels table (300,160), notes (520,160).
6. Build once per module in the background. Read `*_QC.json`, fix overlaps, look at the preview, export JPGs and send them. Report scale + QC per sheet in one line.


## SKILL: rishicad-portfolio

# rishicad-portfolio

Full learnings: `references/LEARNINGS_portfolio_A3.md` (pipeline, traps, recipe). Earlier drawing-page method (title-block cut, redacted sheet numbers, JPG fallback) is superseded by the A3 pipeline.

## Owner rules
- Portfolio is not a print set: legends and few notes only; no sheet outline, no sheet number, no sheet notes, no title block.
- A3 landscape (420 x 297 mm). Every text and data visible without zooming.
- Order follows the owner's own portfolios: cover, contents, Brief and Client (introduction, client profile, user needs, brief, programme, ergonomics, concept and mood), drawings (site, plans, services, kitchen, fire, pond, furniture working drawings), sections and elevations, views last. Amara deck order (`rishicad-amara`) and Aurelia portfolio (`rishicad-aurelia`) are the models.
- Remove 3D views and renders that do not relate to the interiors; use images that relate to the plan design, matching the plan palette (sage, warm beige, terracotta, pond blue). Each photo used once; never a zoomed-in repeat.
- Large sections: split into one per page with a key plan showing the section cut lines (current cut bold). A large view may run across a two-page spread with readable text.
- Drawings are vector from the CAD plot, not raster ("via DWG so you don't have to raise DPI").
- Also deliver a Canva-editable file.
- Never send the full-sheet-with-title-block format.

## Readability and values
- Cap height at least 1.45 mm on the A3 print. Sheet text at 2.5 mm on A1 keeps 1.45 mm only at placement factor 0.6 or more.
- Pasting a whole A1 sheet on A3 gives text at 0.9 mm: always crop to plan, legend and views.
- Plan pages use one fixed model window (R185 walls 2394,-22720 to 42539,-47 mm with margins -1700/-450/+650/+1900) mapped through each sheet's _sheet.json window and scale, so all plans land at the same size and place.
- Front matter numbers come from the brief and the area sheet PDF text, never memory: 99 covers (brief 100), built-up 7,823 sq ft, BOH 19.6%, slab 25 ft, GRG 22/24 ft, pod rim 7'-6" crown 8'-0", pond 2'-0".

## Pipeline (VANA_PORTFOLIO\A3_portfolio)
- `extract.py`: `plan(key)` fixed-window crop; `legend(key)` grows a box from the word LEGEND/KEY; `views(key)` finds each drawing island (frame rows and columns removed, 13 mm gap); `sheet_pdf(key)` falls back to newest PDF with the same sheet number; records CLIP[png] = (pdf, rect) for the vector pass; transparent PNG background.
- `make_vana.py`: page parts (hdr, title, body, photo, table); `plan_spread` (plan page plus facing legend/notes); `packed_pages` (detail and section sheets packed at sheet scale, tries max_f, .88, .8, .7, keeps fewest pages that stay readable; wide views run across a spread); `keyplan`; ORDER list; contents from final numbering. Never import make_vana (top-level build runs).
- `style.css` (Cormorant Garamond titles, Manrope body) and fonts, img folder.
- `print.sh`: Chrome headless print (@page 420mm 297mm) -> `vector_pass.py` -> overview.jpg.
- `vector_pass.py`: finds marker "VXnnn" beside each drawing, removes the raster, places the source CAD PDF clip as a vector Form XObject (show_pdf_page). Strips hidden layers by cutting marked-content blocks whose OCG name starts G-ANNO or A-SCHED (OCG on/off does not survive show_pdf_page). Drops the sheet paper fill, recolours near-white and cream to page paper (min >= 222, spread <= 26).
- `canva_split.py`: split into at most 20 pages and under 45 MB per part for Canva PDF import; text stays editable.
- Photos: Unsplash free licence via images.unsplash.com/photo-<hash>?w=2400 (the download endpoint rate-limits); hashes read from the photo page HTML in the browser. Saved in `A:\AUTO CAD\projects\fine_dine_options\portfolio_inspiration`.

## Traps
- Sheet PDFs keep CAD layers as OCGs: fitz set_layer works for rasters, not show_pdf_page (strip marked content instead).
- SVG export of a sheet is 74 MB and ignores OCGs: do not use.
- Auto block detection merges tables with views through the frame: remove rows and columns with more than 45% ink first.
- Table filter: count thin full-width rules (5 px or less at 300 dpi) and low ink density; thick walls are not table rules (a naive filter lost the HVAC plan).
- Index-based view lists break when a sheet is rebuilt: filter by rules, not indices.
- Chats split section sheets into VP3-11C..11P: glob them, do not hard-code.

## QC and review
- Gate in code: minimum text factor per placed piece; print SMALL lines in build.log.
- Check the overview at 40 dpi each build, then pages at 60-90 dpi.
- One independent critic on 16 sample pages (interior-studio-ai portfolio-critic) was 4/10 first time; fixes: crop strips, cream boxes, duplicate details removed, contents gaps closed, stated deviations written (99 vs 100 covers, BOH 19.6%).
- Each photo used once (a crop of the same photo counts as the same photo unless a distinct zoomed area).

## Recipe
1. Copy A3_portfolio to the new project; set PLANBOX from the plan's wall extents.
2. Front matter from the brief and area table.
3. List plan sheets (plan_spread) and section sheets (packed or glob); legends auto.
4. Choose 12-16 inspiration photos matching the palette; one use each.
5. `python make_vana.py && bash print.sh`; read build.log SMALL lines and overview.jpg; fix; one critic pass; `canva_split.py`.
6. Deliver: PDF set, JPGs (about 1600-2400 px), Canva-editable parts. Send JPGs in batches for owner page approval.

### rishicad-portfolio/references/LEARNINGS_kuch_bhi_interiors.md
# Learnings: the session asked for "Kuch Bhi interiors"

This session (local_3c8ea30f side chat, "auto cad automation" family) did **not** work on Kuch Bhi interiors. It built the **Aurelia Studios Entry Garden landscape portfolio**: a 51-page A3 PDF, photoreal render passes in ChatGPT and Gemini, and the editable Canva version. The facts below are about that work. For Kuch Bhi interiors, see the memories kuch-bhi-master-bedroom-finalized, kuch-bhi-wardrobe-walls-finalized and kuch-bhi-kitchen-dining-p3.

## 1) Owner rules
- Header on every page: "Landscape Design | by Rishi Jain | Faculty: Mrs Hemangini Ma'am · Sem 5". Due 15 Dec 2026.
- "never change other things when told something to change completely focus on the things need to be changed rest lock them"
- Never write "terrace". Use "seating court" or "seating deck".
- Pool: "ITS A 50TH FLLOR IN MUMBAI WITH WORLI SEAALINK VIEW". Put that in the pool prompts and captions.
- "DONT REPEAT ZONING". Show the full office plan at 80% transparency under the garden plans.
- "Remove same looking or repating photos". Delete extra text and white backgrounds. Each section on its own sheet. A3 must be readable.
- Renders: "TELL TO JUST RENDER THEM NOT CHNAGE ANYTHING". Same objects, positions, sizes and camera. Only realism changes.
- ChatGPT and Gemini are approved, including their Download buttons. Never sign in for the owner. Paid tools (Higgsfield, Runway, Kling) need a yes first.
- Lighting: foot, step, pillar, water-lip and wall lights, each named with its wattage. Small fittings are 5 W. The owner deleted 5 circled path lights.
- The owner works by phone over Remote Control and circles screenshots. Keep replies short, share files with file send, and share the PDF before anything else.
- Supplied CAD, DWG and PDF files are read-only sources. Outputs go on A: only.

## 2) Values and standards
- Page: A3 landscape, 1191 x 842 pt, 51 pages. Full PDF is about 124 MB. The share copy is the full PDF rasterised at 120 dpi, JPEG q80, about 16.7 MB.
- Print copies of the AI renders: upscale 3x with LANCZOS, then UnsharpMask(1.2, 55, 2), saved in `print4x\`.
- Gemini clean-up: blur-fill the sparkle watermark, then crop 3% off the right and bottom.
- Canva import limits:
  - `file_upload` in Claude in Chrome takes at most 10 MB per call, and only from allowed folders (not A:). Copy to the scratchpad first.
  - Parts were kept under 9.3 MB and 15 pages each.
- Material board M01-M14 (p41). M02 "sandstone" is an assumption. The M10 door crop shows clear mullioned glass, while the spec says fluted.

## 3) Code map
Root: `A:\AUTO CAD\projects\aurelia_garden\PORTFOLIO_FINAL_2026-12-15\`
- `_build\make_html_v2.py`: writes `_build\portfolio.html` (with `style.css` and `img\`).
  - Pair pages use `AI_ultrareal_2026-12-15\print4x\gpt_6x_*.png`.
  - The AIMAP dict maps views to AI renders.
  - Backups: `make_html_v2_before_boards.py`, `make_html_v2_pre_pass3.py`.
- `_build\print_v2.sh`: headless Chrome `--print-to-pdf --no-pdf-header-footer`, writes `Aurelia_Entry_Garden_Portfolio_v2.pdf`, then renders `previews_v2\page_NN.png` at 110 dpi.
- `_build\make_share.py` / `print_share.sh`: make the rasterised share PDF.
- `_build\img\boards\`: tx_*.jpg, sw_*.jpg, palettes.json, crop_info.json (mood board p6, material board p41).
- `_build\img\divider03.jpg` is gpt_60_hero_dusk. The original is `divider03_pre_gemini.jpg`.
- Renders: `A:\SKETCHUP\projects\aurelia_garden\AI_ultrareal_2026-12-15\`. gpt_60 and gpt_62..66 passed. gpt_61 (landscape day) was rejected and is unused.
- Canva copy: `CANVA_IMPORT\`.
  - `_small.pdf`: images recompressed, text still vector.
  - `Aurelia_Portfolio_partN_pA-B.pdf`: 7 parts.
- Final Canva design: canva.com/design/DAHeEO882Os/edit, titled "Aurelia Entry Garden Portfolio (51 pages)". Parts 2-7 are in Canva Trash.

## 4) Traps and fixes
- ChatGPT failed all 28 attempts on 7 views: it rebuilds the scene. Gemini passed 6 of 7. Use Gemini first.
- Gemini landscape-day (a6) zoomed in, changed the paving and moved the bench. It was rejected and the owner's render was kept. Always do a side-by-side.
- Material board v1 had the wrong gate, bench and door images, plus flat chips and an unreadable #414c25 label. Fixed with real render crops, and text colour chosen by background luminance.
- The rasterised share PDF imports into Canva as pictures only, so it is not editable. Import the vector PDF.
- Recompressing PDF images with pymupdf:
  - Never replace images that have an SMask or alpha channel. Doing so turned 23 pages black or garbled.
  - Skip `x[1]!=0` and `pix.alpha`, and recompress only plain RGB images: thumbnail 2200 px, JPEG q78.
  - Check every page by diffing renders at 20 dpi against the original.
- Canva Create, then Upload, then file-input. The file-input ref only appears about 2-4 s after clicking "Upload", and the ref changes every time, so run find again each time. After an upload, Canva opens the new design itself. Wait about 20 s, then read the design URL from the tab title.
- Canva screenshots time out on the first load. Navigate to /projects or the /edit URL, then wait.
- A second Chrome tab can have a different viewport (1512x805 instead of 1456x825), so coordinate clicks miss. Use `find` refs for "Grid view" and "Select all".
- `computer wait` accepts at most 10 s per action.
- fastsh `ls` does not support `--time-style`. Use PowerShell Get-ChildItem for timestamps.

## 5) QC lessons
- After any image swap, diff each page against the original at low dpi and flag any page with mean diff above 3.
- Render PASS rule: the same objects, positions, sizes, camera and surfaces. Sky, light and small leaf or rock detail may differ. Each check gets a side-by-side, and a failure goes to `_rejected\`.
- The Canva merge was checked in grid view: 51 pages in PDF order, ending with the swimming pool, specs and notes pages.
- Check the share PDF timestamp against the full PDF before sending.

## 6) One-pass recipe: portfolio PDF to an editable Canva design
1. Recompress the vector PDF without touching alpha images, and verify with a page diff (see §4).
2. Split greedily into parts under 9.3 MB and 15 pages or fewer. Copy them to the scratchpad.
3. For each part in Chrome:
   1. Go to canva.com/projects.
   2. Click the "Create a design" ref, then the "Upload" ref.
   3. Wait 3 s, run find "file-input", then call `file_upload`.
   4. Wait 20 s and note the design URL.
4. Merge:
   1. Open the source design and click Grid view, then Select all, then Ctrl+C.
   2. In the master tab (part 1, grid view), click the last page and press Ctrl+V.
   3. Wait 10 s, scroll, and check the page count. Repeat for each part.
5. Rename the master. Move the parts to Trash only after the owner says yes. Close the tabs.
6. Send the owner the edit link. Only they can open it; sharing is through Canva's Share button.

### rishicad-portfolio/references/LEARNINGS_portfolio_A3.md
# LEARNINGS: A3 design portfolio from a CAD sheet set (VANA, 2026-12-18)

## 1. Owner rules (owner's words where known)
- Portfolio is not a print set: "in portfolio plans their legends and few notes that's it, no sheet outline, no sheet number, no sheet notes".
- A3 landscape print, "each text and each data visible" without zooming.
- Order follows the owner's own portfolios (Amara: Downloads\AAMARA.pdf; Aurelia: A:\AUTO CAD\projects\aurelia_garden\PORTFOLIO_FINAL_2026-12-15): cover, contents, Brief & Client (introduction, client profile, user needs, brief, programme, ergonomics, concept & mood), drawings (site, plans, services, kitchen, fire, pond, furniture working drawings), then sections & elevations, views last.
- "remove 3d views", "never repeat image or use zoomed in image", "dont use these images at all (renders), use something which makes a relation with interiors", "images should be aesthetic and match with my plan design".
- "split those main big section into each separate page with the plan and section line small" (key plan with cut lines).
- Large views: "whole view with key plan but readable texts" (=> run across a two-page spread, not tiles).
- "every page in style of my plan" (plan palette: sage, warm beige, terracotta, pond blue) and a cover "like Amara and Aurelia".
- "via dwg so you don't have to raise dpi" => drawings as vector from the CAD plot, not raster.
- Final deliverable also as a Canva-editable file.
- Never send the same full-sheet-with-title-block format as the portfolio.

## 2. Values / standards
- Page: A3 landscape 420 x 297 mm, HTML -> headless Chrome print (@page size 420mm 297mm), Aurelia CSS (Cormorant Garamond titles, Manrope body).
- Readability floor: cap height >= 1.45 mm on the A3 print (font pt / 2.83 x 0.72 x placement factor). Sheet text at 2.5 mm on A1 keeps >= 1.45 mm only at placement factor >= 0.6.
- Plan pages: one fixed model window (R185 walls 2394,-22720 .. 42539,-47 mm, margins -1700/-450/+650/+1900) mapped through each sheet's _sheet.json window and S, so every plan lands at the same size and place (line-up).
- Figures: 99 covers (brief 100), built-up 7,823 sq ft, BOH 19.6 %, slab 25 ft, GRG 22/24 ft, pod rim 7'-6" crown 8'-0", pond 2'-0".

## 3. Code map (VANA_PORTFOLIO\A3_portfolio)
- extract.py: plan(key) fixed-window crop; legend(key) grows a box from the word LEGEND/KEY; views(key) finds each drawing island on a sheet (frame rows/cols removed, 13 mm gap), drops islands inside bigger ones; sheet_pdf(key) falls back to newest PDF with the same sheet number (chats rename files). _render records CLIP[png] = (pdf, rect) for the vector pass; PNG background made transparent.
- make_vana.py: page parts (hdr, title, body, photo, table), plan_spread (plan page + facing legend/notes page), packed_pages (detail/section sheets packed at sheet scale; tries max_f, .88, .8, .7 and keeps the fewest pages that stay readable; views wider than one page run across a spread with left half on an even page), keyplan (section cut lines on the plan, current one bold), ORDER list sorts pages, contents built from final numbering.
- print.sh: Chrome print -> vector_pass.py -> overview.jpg.
- vector_pass.py: finds marker text "VXnnn" next to each drawing, removes the raster, show_pdf_page() the source CAD PDF clip as a vector Form XObject. Strips hidden layers by cutting "/OC /ocN BDC ... EMC" blocks whose OCG name starts G-ANNO or A-SCHED (OCG on/off does NOT survive show_pdf_page), drops the sheet paper fill stream, recolours white masks to the page paper.
- canva_split.py: split into <= 20 pages, < 45 MB parts for Canva PDF import (text stays editable).
- Inspiration photos: Unsplash free licence, fetched via images.unsplash.com/photo-<hash>?w=2400 (the /download endpoint rate-limits, 429); hashes read from the photo page HTML in the browser. Saved to A:\AUTO CAD\projects\fine_dine_options\portfolio_inspiration.

## 4. Traps and fixes
- Pasting a whole A1 sheet on A3 = text at 0.9 mm: always crop plan / legend / views.
- Sheet PDFs keep CAD layers as OCGs: fitz set_layer works for rasters, but not for show_pdf_page (strip the marked content instead).
- SVG export of a sheet is 74 MB and ignores OCGs: don't.
- Auto block detection merges tables with views through the frame line: remove rows/cols with > 45 % ink first.
- Table filter: count THIN full-width rules (<= 5 px at 300 dpi) and low ink density; thick walls are not table rules (the HVAC plan was lost to a naive filter).
- Keep lists by view index break when a sheet is rebuilt: filter by rules, not indices.
- Re-importing make_vana runs the whole build (top-level script): never `import make_vana`.
- Section sheets were split by the chats into VP3-11C..11P; glob them instead of hard-coding.
- Recolour by "white -> paper" misses cream sheet fills: make near-white/cream transparent (min >= 222, spread <= 26).

## 5. QC / review
- Gate in code: min text x factor per placed piece; print SMALL lines.
- Check the overview at 40 dpi every build, then 60-90 dpi pages; independent critic (interior-studio-ai:portfolio-critic) on 16 sample pages: first score 4/10; fixes: crop strips, cream boxes, duplicate details, contents gaps, stated deviations (99 vs 100 covers, BOH 19.6 %).
- Image register: each photo used once (crops of the same photo count as different only if a distinct zoomed area).

## 6. One-pass recipe
1. Copy A3_portfolio (extract.py, make_vana.py, style.css, print.sh, vector_pass.py, canva_split.py, fonts, img) to the new project; set PLANBOX from the new plan's wall extents.
2. Write front matter from the brief + area table (read numbers from the area sheet PDF text, never memory).
3. List plan sheets (plan_spread) and detail/section sheets (packed / glob), legends auto.
4. Pick 12-16 inspiration photos matching the plan palette; one use each.
5. python make_vana.py && bash print.sh; read work/build.log SMALL lines and overview.jpg; fix; critic once; canva_split.py.


## SKILL: rishicad-rcp-lighting-electrical

# rishicad-rcp-lighting-electrical

Full learnings: `references/LEARNINGS_rcp_sections_A201.md` (RCP, ceilings, 07A details, 11C-11E) and `references/LEARNINGS_lighting_electrical_iso.md` (08, 08A, 09, 09B, 09A, 11P).

## Owner rules
- Downlights follow the furniture below, in rows or rhythm, no dark spots. "Fix light as per lux according to size and height of space."
- Pendants only over pod tables. Hall, bar and booth tables get cordless table lamps (TL), not downlights or pendants. No downlight over a table. No fitting on a label, a path or a bridge; labels never sit on lights.
- Walkway lights follow the path curve (offset curves). Deck lights and tree/plant uplights required. Emergency lights separate, at exits and routes.
- Skylight SK-1 is the tree hole buffered by 900 mm.
- Cove carries lighting and return air only.
- Pods: three layers (ambient rim cove 10 W/m; direct 3 pinholes; task pendant). Booths: 2 x 10 W 36-deg flush downlights in the C1-B bulkhead over the bench. Pods: 3 pinholes not 6 downlights.
- RCP shows ceiling-mounted items only. HVAC goes on VP3-13.
- Labels on booths and pods: "flush trimless in GRG".
- DB split: KDB = kitchen and BOH lighting, BOH emergency, kitchen power, BOH sockets, EF fans; LDB = restaurant lighting; FDB = restaurant power; MDB = incomer, IT, fire alarm, HW back-up. Emergency lights self-contained 3 h, not DG-fed; DG plus ATS feeds only the FACP and fire pump.
- Open owner items: DALI vs MCB-only control; fire pump feeder; 7'-6" headroom with authority; WC roof under VRV.

## Heights and ceilings (VANA)
- Slab soffit 25'-0" AFFL. GRG vault +22'-0" at walls, +24'-0" at tree. Plenum 3'-0" at edge, 1'-0" at tree.
- Cove C1-B: 4'-6" W x 2'-0" D, underside +8'-0", top +10'-0"; stops 1'-6" short of each pod.
- Pod floors P1/P2 +1'-6", P3 +2'-0", P4-P6 +2'-6". Canopy rim 7'-6", crown 8'-0" above pod floor. Pendant bottom 2'-6" above table.
- Mounting heights: C1 7000 mm, C2 3050, C3 2390; UF for C1 0.40; MF 0.8.
- Ceiling codes: C1 GRG vault; C2 flat GRG with cove +10'-0"; C3 pod dome; C4 open (kitchen); C5 MR GRG +9'-0"; C5-IP PUF panel (cold room, freezer); C6 MR GRG +8'-6" (washrooms); C7 gypsum +9'-0"; SK-1 rooflight; C1-B bulkhead.

## Fittings and lux
| Code | Fitting | Load |
|---|---|---|
| DLV | vault downlight | 30 W, 3000 lm, 30 deg |
| DL | soffit or flush downlight | 10 W, 900 lm, 60 deg (36 deg booth only) |
| PD | pendant | 8 W, 600 lm, 90 deg |
| PNL | 600 x 600 panel | 3600 lm, 110 deg |
| VP | vapour-proof linear | 2000 lm, 110 deg |
| TL | cordless table lamp | 200 lm, not circuited |
| MIR | mirror light | 800 lm |
| PH | pinhole | 5 W, 400 lm, 18-36 deg |
- Cove loads: COVE 12 W/m, UP 14 W/m, POD 10 W/m, STRIP 6 W/m.
- Lux targets (ASSUMED): foyer and lounge 100; bar 150; dining 100; walkway 75; kitchen 460-500.
- Dark check: share of walkable floor below half target. Achieved: hall 0.1%, bar 1.8%, walkway 2.1%, foyer 0%, lounge 0%.
- Count every DLV on the walkable floor plus soffit DLs (walkway check must include soffit DLs at soffit height, not C1).
- Circuits: max 10 points and 800 W per circuit, even split. DECK + STEP one group; handrail sub 3.
- Totals: 224 ceiling fittings; LDB 32 circuits; KDB 9 lighting circuits; 5962 W lighting.

## Electrical values (VANA)
- Maximum demand 146 kW. Incomer 320 A, 3.5C 300 mm2 Al.
- VRV: 4 units, 118 TR total: VRV-1 27 TR staff WC roof (4980,-5760); VRV-2 25 TR guest WC roof (25950,-4850); VRV-3 35 TR south glazing (23700,-21700); VRV-4 31 TR east glazing (41300,-16800). Each 1 TR = 1 kW; IDU 5 kW; riser 9 m added to voltage-drop length; roof units IP65 isolator.
- Voltage drop limits: 5% power, 3% lighting.
- Protection: RCBO 30 mA on BOH, WC and landscape circuits; emergency MCBs locked ON; pond pump IP68 16 A RCBO; SELV transformer in pump pit.
- MDB own-ways imbalance 3.0 / 1.5 / 0.7 kW (one 3 kW HW heater); overall within 4%.
- Raceway: floor raceway 4" x 2" with 1" screed over lid; ceiling tray 12" x 2" for sub-mains.
- Mounting: WC socket 3'-11" AFFL, IP44; bar point 1'-6" under counter; floor box flush, lid inlaid; Wi-Fi AP on ceiling with PoE, or rib soffit IP65 near pond.

## Scales
- VP3-07 1:60 (`K.S, K.X0, K.Y0 = 60, 394, -33417`). 07A details 1:50 / 1:10 / 1:2 / 1:20. 11C and 11D 1:60; 11E 1:50.
- 08, 08A, 09, 09B, 09A on the 1:60 wrapper with `_s60_sheet` and `_s60_titles` (north at 712,60).
- 11P isometric at 1:50 (picked from 50/60/75/100/125 to fit 800 x 525 mm).

## Code map (VANA)
- `sheets_c.py`: s07 wraps configure for 1:60; `_s07_lights`, `_s07_points` (placement registry, GAP 150), `_s07_cove`, `_s07_sky`, `_s07_steps` (cache), `_s07_tag` (keep_out), `CEILINGS`, `OBS_07`, `S07_*`, fittings S07_FIT, S07_BEAM, S07_MH.
- sheets_c s08 (lighting plan, schedule, MCB groups, `_s08_vault_check`), s08a (home runs, circuit list, KDB/LDB), s09 (plan with SLD; "sched" = 09B with DB schedule and phase balance), s09a (raceway and power plan, pod section). Helpers `_s09_circuits`, `_s09_schedule`, `_balance`, `_feeder`, `_prot`, `_tpn`, `_kw`, `_s09a_vd`, `_s09a_pod`. Later definitions override earlier ones.
- `sheets_g5.py`: `s11p()` runs A205 isometric in-process with V.CAB_LIP 2286, CAB_FAS 152; imports owner DXF; `_keep`, `_unstrike`, `_DROP`.
- `sheets_g1.py`: 11C, 11D, 11E from A201 read-only source via `_ns()` text patches (ROOF, VAULT, CAB_LIP etc. set in-process; hood 2000 patched to 1981).
- Build: `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 07 07A 11C 11D 11E` (07 about 9 min: background). `run.py 08 08A 09 09B 09A`. Isometric: `python -c "import sheets_g5 as G; G.s11p()"`.
- Private TEMP per build: `mkdir kt_<key>` first; max 2 in parallel.

## Traps
- VP3-07 legend sample fittings (for example a 7th pendant at x 45525) get counted: filter by PLAN_BOX. A FLOOR_G+1500 filter dropped 8 uplights.
- Dark map used 36 deg for every DL: use 60 deg general, 36 deg booth only.
- `tag()` tested collisions at h 1.8 while t() draws at least MIN_TXT: clamp h = max(h, K.MIN_TXT).
- Labels on dense lines (ramp, deck, boardwalk) have no free spot: drop them; levels go on sections.
- Isometric: `M.transform(...)[:2]` raises TypeError; use .x/.y. Masks hid text: re-append texts on top. Figures landed on roof or water: use path or terrace points.
- Two zero-length LINEs in R185 base (A-FURN 19425,-8775; A-EQPM 12371,-9774): `_s60_nozero(d)` before K.finish.
- Removing a tuple from a loop literal can leave `((a, b, c))`: keep trailing comma.
- `K.tag` and `clear_spot` take MODEL layers; `tp()` takes PAPER coordinates; `t()` takes MODEL coordinates.
- Pod canopy change relayed then cancelled: confirm cancellations before editing.
- Freezer C5-IP tag struck: skip tags in C5-IP rooms under 4 m2.
- PermissionError on os.replace of PDF: wait 45 s and rerun.

## Recipe
1. Check owner values in sections above against the A-201 source (pond depth, coping, hood height).
2. VP3-07: 1:60 wrap; base; SK-1 after base; lights via `_s07_lights` rules; registry; tags with keep_out; band: ceiling schedule (25,156), lighting lumen schedule (364,156), 2-column legend (598); own title, scale bar, north.
3. 07A details: D2 spring cove and GRG edge 1:50 with figure; D3 cove; D4 pod rim with 3 light layers; D5 flush light 1:2; D6 SK-1 kerb 1:20; D7 GRG edge supply slot 1:20.
4. 08 lighting plan with schedule; 08A home runs; 09 SLD and boards; 09B DB schedule with phase balance and VRV feeders; 09A raceway with tables and pod section; 11P isometric.
5. Build once, grep QC, read previews, fix flags once, export JPGs (09B and 11P by hand with PIL), report one line per sheet and ask combine to include 09B.

### rishicad-rcp-lighting-electrical/references/LEARNINGS_lighting_electrical_iso.md
# LEARNINGS: VANA Plan 3 (R185) lighting, electrical, raceway, isometric

Sheets: VP3-08 lighting layout, VP3-08A looping to light, VP3-09 looping to DB, VP3-09B DB schedule (new in R6),
VP3-09A raceway + power points, VP3-11P isometric. Session date 2026-12-18. Facts only.

## 1) Owner rules and preferences

### Lighting
- VP3-07 RCP is the lighting source of truth. 08, 08A and 09 read the built VP3-07 DXF; they never re-place fittings.
- Booths: "only 1 light on the seating" was rejected. Fix: 2 × 10 W 36° flush downlights per booth, in the C1-B
  bulkhead soffit over the bench. 6 total.
- Pods: "why only 1 down light in pod". The single off-centre downlight was replaced by a ring of 3 × 5 W pinholes
  (type PH, block S07-PH) at r 1000 mm. "Not 6 downlight in pods": 3, not 6.
- Pods use three layers: "should have ambient direct and task light". Ambient = rim cove (10 W/m). Direct = 3
  pinholes. Task = pendant, its bottom 2'-6" above the table.
- Pod height: "total height of pods should remain between 7 to 8 feet". "Its a private space": keep it intimate.
  Used: rim 7'-6", crown 8'-0" above each pod floor. The bulkhead stops 1'-6" short of each pod rim.
- "All light are flushed in GRG like pop lights". Labels say flush trimless in GRG.
- "Few dark areas are there fix and arrange few lights in line or rhythm so the ceiling looks good". Done in VP3-07
  (the RCP chat); the dark check now passes.
- "Fix walkway". The walkway lux check must count the soffit DLs as well as the vault DLs.

### Electrical
- "Separate DB for kitchen and restaurant".
  - KDB = kitchen + BOH lighting, BOH emergency, kitchen power, BOH sockets, EF fans.
  - LDB = restaurant lighting.
  - FDB = restaurant power.
  - MDB = incomer + IT / fire alarm / HW back-up.
- HVAC: 4 VRV systems, 118 TR total.
  - VRV-1 27 TR, staff WC roof (4980,-5760).
  - VRV-2 25 TR, guest WC roof (25950,-4850).
  - VRV-3 35 TR, south glazing (23700,-21700).
  - VRV-4 31 TR, east glazing (41300,-16800).
  - Roof units: IP65 isolator, +9 m riser added to the voltage-drop length.

### Sheet look (owner + coordinator)
- "Less write-up, legends only few important things". At most 5 short notes per page. A legend shows only the
  symbols on the page. No commentary tables.
- R6: "enlarge plans more as well as legends and all ... can't read it".
  - Plans at 1:60. MIN text 2.5 mm everywhere, view titles 5 mm, legend text 2.5–3 mm.
  - Essential tables only. Never shrink text to make a table fit: drop the table and say so.
- Units ft-in. Every item a block. Curves are arcs. Mark anything not derivable as ASSUMED.
- Mobile viewing: send JPGs around 1600 px, plus a zoomed crop of the plan, not full-size previews.

## 2) Values and standards

### Lighting
| Code | Fitting | Load |
|---|---|---|
| DLV | vault downlight | 30 W, 3000 lm, 30° beam, mounted S07_MH['C1'] = 7.0 m |
| DL | soffit downlight | 10 W, 900 lm, 60° at 2.44 m (36° only for booth DLs) |
| PH | pinhole | 5 W, 400 lm, 18°, 2.39 m |
| PD | pendant | 8 W |
| PNL | LED panel 600×600 | |
| VP | vapour-proof | |
| MIR | mirror light | |
| TL | table lamp, cordless | 0 W, not circuited |
| LANT | lantern | |
| UPL | uplight | |
| UW | underwater spot, 12 V SELV | |
| DECK | deck marker | |
| STEP | step light | |
| EML | emergency light | |
| EXIT | exit sign | |

- Cove loads (COVE07 classes): COVE 12 W/m, UP 14 W/m, POD 10 W/m, STRIP 6 W/m.
- Circuits: at most 10 points and 800 W per circuit, even split. DECK + STEP are one group; handrail is sub 3.
- Totals: 224 ceiling fittings, matching the VP3-07 DXF. LDB 32 circuits, KDB 9 lighting circuits, 5962 W lighting.
- Dark check (direct light on walkable floor; share of floor below half the target):

| Area | Below half target |
|---|---|
| Hall | 0.1 % |
| Bar | 1.8 % |
| Walkway | 2.1 % |
| Foyer | 0 % |
| Lounge | 0 % |

### Electrical
- Maximum demand 146 kW. Incomer 320 A, 3.5C 300 sq mm Al.
- VRV_KW_TR = 1.0, IDU_KW = 5.0, HVAC_TR = 118, VRV_RISE = 9.0 m.
- Voltage-drop limits: 5 % power, 3 % lighting.
- Protection: RCBO 30 mA on BOH, WC and landscape circuits. Emergency MCBs locked ON. Pond pump IP68, 16 A RCBO.
  SELV transformer in the pump pit.
- MDB own-ways imbalance 3.0 / 1.5 / 0.7 kW (one 3 kW HW heater). Overall balanced, within 4 %.
- Raceway: floor raceway 4"×2" with ≥ 1" screed over the lid. Ceiling tray 12"×2" for sub-mains.
- Mounting: WC socket 3'-11" AFFL, IP44. Bar point under the counter at 1'-6". Floor box flush, lid inlaid.
- Wi-Fi AP: on the ceiling with PoE; on the rib soffit at IP65 near the pond.

### Scales
- R6 plan scale 1:60: K.S, K.X0, K.Y0 = 60, 394, -33417.
  - PLAN_BOX (1500,-23000,43000,1600) maps to paper x 18..710, y 174..584.
  - Free bottom band: py 14..160, px -16..788.
  - Free right strip: x 716..788 (used for legends).
- Isometric VP3-11P comes out at 1:50 (picked from 50/60/75/100/125 to fit W 800 × H 525 mm).

## 3) Code map
- `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\sheets_c.py` (shared file; edit only own functions, with
  small exact edits). Later `def`s override earlier ones: the live functions are the last definitions.
  - `_s08_src()` reads the VP3-07 DXF and filters by `box(*K.PLAN_BOX)`, which drops the legend samples.
  - `_s09_circuits()` groups fittings into circuits and balances phases per DB with `_balance`.
  - `_s09_schedule()` builds the rows and asserts the phase table against them.
  - `_s08_vault_check()` gives direct lux from DLV plus soffit DL and returns the table bottom.
  - `_feeder`, `_prot`, `_tpn`, `_kw` size feeders.
  - `_s09a_vd` returns vmax and sets `d._vd_bottom`. `_s09a_pod` draws the pod raceway section.
  - R6 helpers:
    - `_s60_sheet(code, title, notes)`: 1:60 sheet.
    - `_s60_titles(d, num, name)`: view title 5 mm, scalebar, north at (712,60).
    - `_S60Flow`: band flow; `.put(w, draw->bottom)`, `.new_col()`, `.low`.
    - `_s60_legend(d, x, py, items, title)`: legend in the right strip.
    - `_s60_nozero(d)`: removes zero-length LINEs.
  - Sheet functions:
    - `s08`: lighting plan, schedule, MCB groups, vault check.
    - `s08a`: home runs, circuit list, KDB/LDB board.
    - `s09(page="plan")`: VP3-09 plan with SLD, boards table and max demand.
    - `s09("sched")`: VP3-09B with DB schedule, phase balance, sub-main voltage drop, VRV feeders.
    - `s09a`: raceway and power plan, with floor box / socket / bar / VD / AP / mounting tables and the pod section.
  - SHEETS keys: "08", "08A", "09", "09B", "09A".
- `sheets_g5.py`: `s11p()`, the VP3-11P isometric.
  - Runs `A205_isometric_R185.py` in-process with `V.CAB_LIP, V.CAB_FAS = 2286, 152`.
  - Imports `VP3-11P/_a205_owner.dxf` with the ezdxf Importer, then applies a Matrix44 transform.
  - `_keep()` drops G-* layers, A-ANNO-SYMB, the old titles, north and two struck labels.
  - `_unstrike()` moves struck labels using the cadkit `qc.obstacles`, `qc._text_box` and `qc.CORE`.
  - The second pass drops labels the QC still flags (`_DROP`).
  - `K.human()` adds 6'-0" figures on the terrace, the path and pod 1.
- Build one sheet with a private TEMP:
  `export TMP="$S\kt_09" TEMP="$S\kt_09"; .venv/Scripts/python.exe -u $S/runc.py 09` (runc imports sheets_c only).
  - For the isometric: `python -c "import sheets_g5 as G; G.s11p()"`.
  - Each build takes 1.5–5 min. Run at most 2 in parallel.
- Outputs: `<code>/<code>_<NAME>.dxf/.dwg/.pdf/_preview.png/_QC.json`.
  JPGs go to `C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185` (PIL, 2400 px, q90).
- Read-only: sheetlib.py, run.py, combine*.py, rooms.py, make_r185.py, the plan3_sections_R185 folder and the R185 DXF.

## 4) Traps and fixes
- VP3-07 legend sample fittings (for example a 7th pendant at x 45525) got counted. Filter by the PLAN_BOX.
  A FLOOR_G+1500 filter dropped 8 uplights.
- Parallel builds raised MemoryError and corrupted kit_plot.scr. Fix: a private TEMP per build, 2 at a time.
- A TEMP dir that does not exist → AutoCAD accoreconsole hangs 600 s (TimeoutExpired). Fix: `mkdir kt_<key>` first.
- An edit made while a build runs gets half-applied. Stop the build (task stop + kill runc.py) and rebuild.
- The DB split left a table placed before its rows existed (UnboundLocalError `vrows`). Define the rows first.
- The dark map used 36° for every DL. Use the VP3-07 spec: 60° general, 36° booth only.
- The vault check first counted in-room DLV only and included planting beds. Count every DLV on the walkable floor,
  plus the soffit DLs.
- `tag()` tested collisions at h 1.8 while t() draws at least MIN_TXT. Clamp `h = max(h, K.MIN_TXT)` in tag.
- A flow restarted from `fl.y` overlapped a longer column. Use `fl.low` (the lowest bottom of any block).
- Isometric:
  - `M.transform(...)[:2]` raises TypeError; use `.x/.y`.
  - Track entities by an id() set, not by slicing msp.
  - Masks hid text: re-append the texts so they draw on top.
  - Figures landed on the roof or in water: use path / terrace / pod points and buffer out the pond.
  - An empty hall polygon raised GEOSException.
  - Turned labels: QC tests axis-aligned boxes; laying the labels flat did not clear them.
  - Only a placer that uses the QC's own obstacles and text box works; hand-made boxes kept failing.
  - Labels sitting on dense lines (ramp, deck, boardwalk) have no free spot. They are dropped; the levels are on the
    sections.
- Two zero-length LINEs sit in the shared R185 base (A-FURN at 19425,-8775 and A-EQPM at 12371,-9774). They cost
  QC 0.2–0.4 on every plan. `_s60_nozero(d)` before `K.finish`.
- The north arrow at 760,30 fell outside the frame. Use 712,60.

## 5) QC and review lessons
- The `K.finish` QC score must be 10 and the AUDIT [0, 0]. Read the issues in `_QC.json`, not only the score.
  - text-struck-by-line: weight 0.3 each.
  - text-overlap and text-outside-frame: weight 1.0 each.
- Check every preview PNG yourself. Tables that fill half a page get bigger text (VP3-09B uses 3.5 mm, row 7.4).
- Reviewer scores (R3, before the later fixes): MEP 6.5–7, interior architect 6.5–7, drafting 6.5–7. Their flags:
  - booth and pod under-lighting (fixed);
  - DALI scenes vs MCB-only control (owner decision still open);
  - emergency count to match VP3-12;
  - bar CW and drain on VP3-10;
  - fire pump feeder (owner decision still open).
- Report honestly. List dropped tables and labels: R6 dropped the 09A generic floor-box section and 5 isometric
  level/ramp labels.

## 6) One-pass recipe
1. Make sure VP3-07 is built; it is the fitting source.
2. Use `_s60_sheet` and `_s60_titles` for every plan sheet. Put band tables through `_S60Flow` at 2.5 mm text,
   row 5.2. Put the legend in the right strip with `_s60_legend(d, 716, 580, ...)` using short labels.
   Call `_s60_nozero(d)` before `K.finish`.
3. Make `mkdir kt_08 kt_08A kt_09 kt_09B kt_09A kt_11p`. Build in pairs in the background.
   Grep `QC|Traceback|text-` in each log.
4. Fix the flags: move the struck tag or table, or drop the non-essential one. Rebuild only the failing sheet.
5. Check the previews. Export JPGs to plan3_sheets_R185 (09B and 11P by hand with PIL). Send ~1600 px copies.
6. Report one line per sheet with its scale and QC. Ask the coordinator to add "09B" to the combine.py ORDER.

### rishicad-rcp-lighting-electrical/references/LEARNINGS_rcp_sections_A201.md
# LEARNINGS: VP3-07 RCP, VP3-07A ceiling details, VP3-11C/D/E A-201 section pages (VANA Plan 3, R185)

Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`. Source plan R185 (read-only). Status 18-12-2026: VP3-07 QC 9.8
(only the R185 A-FURN zero-length line), 07A, 11C, 11D, 11E QC 10, AUDIT 0 on all.

## 1) Owner rules and preferences

- "MANY THINGS ARE WRONG REMOVE HVAC FROM THESE MAKE IT MORE CLEAN AND AESTHETIC": RCP shows only ceiling-mounted items.
  HVAC is drawn on VP3-13; the RCP keeps only the ceiling-side parts (supply slot, return slot, return chases, access panels AP-11..18).
- "FIX DOWNLIGHT PLACEMENTS, TABLE LIGHTS AND COVE LIGHT ACCORDING TO FURNITURE BELOW". "FIX LIGHT ALSO AS PER LUX ACCORDING TO
  SIZE AND HEIGHT OF SPACE". Lights follow the furniture, lux is checked by the lumen method, and spaces must not be dark.
- "PENDANT OVER TABLE ONLY POSSIBLE ON PODS; YOU CAN ADD RECHARGEABLE OR BATTERY OPERATED LAMPS": hall, bar and booth tables get
  cordless table lamps (TL), not downlights or pendants. "TABLE LAMPS HAS LIGHT ON IT": no downlight over any table.
- "WHY ON BRIDGE YOU PLACED PENDANT OVER LABEL": no fitting on a label, a path or a bridge. Labels never sit on lights.
- "MANY LIGHTS OVERLAP EVEN TABLE LAMP": placement registry with footprints and a 150 mm gap.
- "These lights will be in curve like the floor": walkway lights follow the path's curve (offset curves).
- Deck lights and tree/plant uplights are required. Emergency lights are separate fittings, placed at exits and routes.
- "ADD THAT ROOF GLASS GLAZING ABOVE TREE AND LITTLE SURROUNDING": SK-1 skylight is the tree hole buffered by 900 mm (Ø20'-6").
- "25 ft floor to slab". GRG vault: +22'-0" at the walls, +24'-0" at the tree. Pods: rim 7'-6", crown 8'-0" above the pod floor.
- "Yes, ceiling-only": the cove carries lighting and return air only.
- R3: details split off to VP3-07A; human figure in sections and details.
- R4 "enlarge, ONE legend with only the symbols used, remove unnecessary tables, text >= 2.5 mm".
- R5 sections: "each on separate page with the aesthetics of portfolio like all other plans"; "add 6 feet human figures in every
  section, elevation and isometric"; "less write-up, legends only few important things".
- R6: "enlarge plans more as well as legends and all ... I have to zoom in, or in print I can't read it".
- General (memory): ft-in units, blocks always, ASSUMED where not in the DXF, never move structure, change only what is asked.

## 2) Values and standards

- Levels: datum 0'-0" = foyer FFL; hall FFL +0'-6"; AFFL = above the hall floor.
- Slab soffit +25'-0" AFFL. GRG C1 vault: +22'-0" AFFL at the walls, +24'-0" at the tree. Plenum 3'-0" at the edge, 1'-0" at the tree.
- C1-B cove bulkhead: 4'-6" W x 2'-0" D, underside +8'-0", top +10'-0". Stops 1'-6" short of each pod.
  It carries the LED cove and the return-air slot (return plenum).
- Pod floors: P1/P2 +1'-6", P3 +2'-0", P4-P6 +2'-6" datum. C3 pod canopy: rim 7'-6", crown 8'-0" above the pod floor.
  Note on every sheet: "verify 7'-6" clear vs NBC Part 3 (authority)" (OWNER OPEN).
- Pendants only over pod tables, bottom 2'-6" above the table. Hood underside +6'-6" above kitchen FFL.
- Pond 2'-0" deep (bed -0'-9", water +1'-3"); 150 x 50 limestone coping, top +1'-6".
- Ceilings (CEILINGS in sheets_c):
  - C1 GRG vault; C2 flat GRG with cove +10'-0"; C3 pod dome.
  - C4 open (kitchen); C5 MR GRG +9'-0"; C5-IP PUF panel (cold room, freezer).
  - C6 MR GRG +8'-6" (washrooms); C7 gypsum +9'-0".
  - SK-1 rooflight; C1-B bulkhead.
- Fittings (S07_FIT): lumens, with beam angle in brackets (S07_BEAM).

  | Code | Fitting | Lumens |
  |---|---|---|
  | DLV | vault downlight 30 W, 30° | 3000 |
  | DL | flush downlight 10 W, 60° | 900 |
  | PD | pendant, 90° | 600 |
  | PNL | 600 x 600 panel, 110° | 3600 |
  | VP | vapour-proof linear, 110° | 2000 |
  | TL | cordless table lamp | 200 |
  | MIR | mirror light | 800 |
  | PH | pinhole 5 W, 36° | 400 |

- Mounting heights (S07_MH): C1 7000, C2 3050, C3 2390 mm. UF for C1 0.40; MF 0.8.
- Lux targets (ASSUMED): foyer and lounge 100, bar 150, dining 100, walkway 75, kitchen 460-500.
- Scales:
  - VP3-07: 1:60 (R6; via configure wrapper K.S, K.X0, K.Y0 = 60, 394, -33417, same as VP3-06).
  - VP3-07A: details 1:50 / 1:10 / 1:2 / 1:20.
  - 11C and 11D: 1:60. 11E: 1:50 (1:50 does not fit the 41 m sections; B-B' is shorter).
- Text: MIN_TXT 2.5 mm (central in sheetlib); view titles 5 mm; legend text 2.5-3 mm, swatches >= 8 x 5 mm.

## 3) Code map

- `sheets_c.py`, own code only:
  - `s07` → `_s07_sheet` (K.sheet) → `_s07_body`. s07 wraps K.configure for 1:60.
  - `s07a`, `_s07_detail`, `_s07_details`.
  - Helpers: `_s07_lights`, `_s07_points` (placement registry), `_s07_cove`, `_s07_sky`, `_s07_steps` (cached in `_S07_CACHE`),
    `_s07_tag`, `_s07_fill`, `_s07_direct`, `_s07_keep`.
  - Data: `CEILINGS`, `AP_ROOMS`, `OBS_07`, `S07_*`. Registered in `SHEETS` as "07", "07A".
- VP3-07 draws, top to bottom:
  - The RCP: zones, ribs, pods, cove band, SK-1, all fittings and detectors, and AP tags.
  - Tags: room tags (code + height), C3 tags inside the glass, C1 / C1-B / SK-1 tags.
  - Bottom band:
    - ceiling schedule at (25,156);
    - lighting (lumen-method) schedule at (364,156);
    - legend at LX 598 in 2 columns (pitch 92, rows 7.8, wrap at yy<50);
    - title at P(25,168); scale bar (300,170); north (648,36).
- VP3-07A, 6 details:
  - D2: C1 spring cove + GRG edge, 1:50, human figure.
  - D3: C2 cove. D4: C3 pod rim, 3 light layers. D5: flush light, 1:2.
  - D6: SK-1 kerb, 1:20. D7: GRG edge supply slot, 1:20.
- `sheets_g1.py` (own file):
  - Builds 11C/11D/11E from `plan3_sections_R185/A201_sections_R185.py` (READ-ONLY).
  - `_ns()` reads the source as text, slices from `def zone_text` to `CUTS = [`, string-patches it, and execs it into a namespace
    bound to the sheetlib drawing.
  - Patches applied:
    - view scale `, 50)` → `, VS)`;
    - SCALE text; owner labels;
    - hood `HALL + 2000` → `HALL + 1981`;
    - "INDIAN RANGE" → "RANGE"; the boundary-wall label shortened.
  - Module constants set in-process only:
    - `SK.ROOF/V.ROOF = HALL+7620+SLAB`;
    - `V.VAULT = HALL+6706`;
    - `V.CAB_LIP, CAB_FAS, CAB_DOME = 2286, 75, 77`;
    - `R.CAP_OVER, CAP_LO, WALL_TOP = 0, CAP_HI-50, CAP_HI-50`.
  - Overrides `zone_text` (name + level only) and wraps `SK.Sec.text`: h >= 2.5; on a collision shift down 1.4 h twice, else drop.
  - `_page(code, title, fn, paper_x, paper_y, figures, vs)`:
    - K.sheet(scale=75) with the view at scale vs;
    - figures: `K.human(d, *v.X((x,lvl)), k=75/vs, label=False)`;
    - a one-row legend (rock, water, cut line, beyond) at (430,168) plus 2 key notes.
  - Placements: A (28,250), D (-1,250), B (95,245, vs=50).
- Build:
  - `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 07 07A 11C 11D 11E` from plan3_sheets.
  - VP3-07 takes ~9 min, so run it in the background. The others take 1-2 min.
  - Outputs: folder VP3-xx/ with DWG, PDF, preview PNG and QC.json.
  - JPG: thumbnail 2400 px to `C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`.

## 4) Traps and fixes

- **Skylight under the pond fill**: draw it after K.base.
- **Heavy glass hatch**: removed.
- **Labels on circles, lights, paths**:
  - add E-LITE-*, A-CEIL-ZONE, A-FLOR-PATH, A-DECK*, L-WATR-EDGE and STRUCT to OBS_07;
  - give `_s07_tag` a keep_out shape (pod ∪ c1_out for C3 tags, the room for AP tags);
  - retry wider (1.6x, 2.4x) before the leader fallback.
- **Self-intersecting zone rings (QC 4.9)**: clean the C1 band shapes into valid rings.
- **Bar under-lit after the rhythm grids**: add the (1800,900) twin-row option (9 DLV, 207 lx).
- **Walkway dark under the bulkhead**:
  - soffit DL line at 1800 on the band centre-line, plus DLV beside the pods (6.8% → 0.2% below half target);
  - in the luxmap checker, soffit DLs must use the soffit height, not C1.
- **`_s07_steps` slow**: cache it.
- **Pod canopy-slot change was relayed, then cancelled**: confirm cancellations before editing.
- **Concurrent editing of sheets_c.py by other chats**:
  - re-read before each edit and use exact small replacements;
  - Python replace scripts must assert the count == 1;
  - never rewrite the file.
- **R6 1:60**:
  - `finish_titles()` is shared and hardcodes 1:75 / TITLE_Y, so the title lands inside the plan. Draw your own view title,
    scale bar and north.
  - Stacked tables overflowed the frame: put them side by side.
  - North-arrow text sat outside the frame: move it inside.
- **Small freezer C5-IP tag struck even though clear_spot said ok**: skip the tag for C5-IP rooms smaller than 4 m².
- **PermissionError on os.replace of the PDF**: another process (combine or viewer) holds it. Wait about 45 s and rerun.
- **Sections**:
  - text colliding at 1:75: wrap Sec.text with the collision shift;
  - zone descriptions overlapping: names + levels only;
  - figure label "6'-0"" struck: use label=False.
- **Sections, more**:
  - the right-hand level tags fell outside the frame at 1:60 (D-D' is mirrored, so its tags reach further): shift the view left;
  - a leader ran through a long label: shorten the label ("GRG VAULT +22'-0" WALLS, +24'-0" TREE").
- **Source strings in A-201 hold \" escapes**:
  - build the replacements with `Q = '\\"'` concatenation;
  - the hood value 2000 = 6'-6.7", so patch it to 1981.
- **The source coping is 250 x 40**: patch it via the r185_pond module globals (functions read them at call time).

## 5) QC and review lessons

- The QC flags to watch: text-struck-by-line, text-overlap, text-outside-frame, leader-through-text, self-intersecting outline.
  The zero-length line in R185 A-FURN is in the source drawing, so leave it.
- A preview at about 1400-1600 px shows the layout. Crop the bottom 38% to check the bottom band.
- Reviews: round 1 scored interior 6.5, lighting 7, Opus 7. After the dark-area and rhythm fixes, round 2 scored 7.5 / 8 / 8.
  Lighting reviewers hit dark spots, over-lit tables and pendants off pods.
- Verify tag positions numerically, e.g. that all C3 tags have y > -20967, i.e. inside the glass.
- Report QC honestly in one line per sheet, with the remaining items named.

## 6) One-pass recipe

1. Read the owner values in §2 and check every owner value against the source.
   Check the A-201 source for pond depth, coping and hood height.
2. VP3-07:
   - wrap configure for 1:60;
   - base plan, then SK-1 after the base;
   - lights via `_s07_lights` (rules in §1);
   - `_s07_points` registry (GAP 150, columns fixed);
   - tags with keep_out;
   - bottom band: ceiling schedule (25,156) | lighting (364,156) | legend 2 columns (598);
   - own title, scale bar and north at the positions in §3.
3. VP3-07A: `_s07_details` layout; notes h 2.5; human figure in D2.
4. 11C/D/E:
   - sheets_g1 `_ns` + `_page` as in §3: patch constants and labels in-process;
   - zone_text names only; text wrapper;
   - figures on the hall, deck and pod floors;
   - A and D at 1:60, B at 1:50; place by §3 coordinates.
5. Build:
   - `run.py 07` in the background, then `run.py 07A 11C 11D 11E`;
   - read QC from the log (`grep -A8 " QC "`) and look at the preview;
   - fix the flagged items once;
   - save the JPGs; report.


## SKILL: rishicad-residential-interiors

# rishicad-residential-interiors

Sources (read-only): owner memory files `kuch-bhi-master-bedroom-finalized`, `kuch-bhi-wardrobe-walls-finalized`, `kuch-bhi-kitchen-dining-p3`, `3bhk-interior-project`, `furniture-sets-resume-point`; project folder `A:\AUTO CAD\projects\kuch_bhi_plan\` (read-only except its own generators). The Kuch Bhi folder's clean_elev generators are the build source.

## Locked sheets (do not redo or resend)
- Master bedroom P2-5 (bed wall and north window view), P2-6 (walk-in wardrobe wall), P2-7 (arch wall): FINAL 2026-12-14. Copies: `clean_elev\out\`. Section A-A' is the same bedroom and is not redone.
- Wardrobe walls P2-2 (Bed 1) and P2-4 (Bed 2): locked 2026-12-14. Copies: `clean_elev\FINAL_wardrobe_walls_2026-12-14\` (read-only, with source_scripts). P2-2 centre wardrobe = 2 shutters of 2'-0" with centre line, glass hatch, one handle pair. P2-4 top storage reaches F.C. 10'-0"; all lofts same height.
- Kitchen-dining P3a/P3b: finished 2026-12-14. Copies: `FINAL_kitchen_dining_2026-12-14\`. Not compared to the owner's originals (never supplied). P3a: hood behind 2 dashed shutters; laundry niche (2 washers, 4 shutters); owner portrait in dining frame; wall lines floor-to-F.C. in 60% grey. P3b: F.C. line added; dining set moved 12 in off the door.
- Rule: change only what is asked (see rishicad rule 15). Restore locked copies if a rebuild breaks them.

## Kuch Bhi values
- FFL 0; F.C. +10'-0"; soffit +12'-0"; slab top +12'-6". Pelmet 2'-0" (8'-0" to 10'-0").
- Window 10'-1" wide, 1'-0" clear each side, sill 1'-6" (3'-0" ASSUMED on P2-6/7), head 7'-6".
- Plot 1:25 on A2 for P2 elevations; originals 1:50 on A0/A1.
- Shutters every 1'-3" wide (rounded to whole inches; dims in ft-in).
- Art Deco theme for Kuch Bhi interiors. Clean, minimal, professional. No invented extra measurements (mark unknowns ASSUMED, or leave them out).
- RCC beam, column and slab: light grey solid fill with closed outline (hand-drawn triangle hatch and sparse hatch were rejected). Walls: brick hatch ANSI31 plus outline. Window glass blue. Font Arial everywhere.
- Walls 230 external / 150 internal. Blocks for every item. Curves as true arcs. DWG editable. Doors swing inward.
- Furniture: bed as seamless upholstered box like the owner photo (no beading, grooves, skirt or gaps). Bed base from a model file (bed_model.py), not hardcoded sizes.
- Open points the owner never settled: bed set overlaps the column on P2-5; window sill and head heights assumed (3'-0" / 7'-6").

## Build (cadkit)
- Engine `A:\AUTO CAD\cadkit` (venv Scripts\python). `python -m cadkit.build <gen.py>`; audit `python -m cadkit.audit <dxf>`.
- Kuch Bhi generators: `clean_elev\clean_elev.py` (P2-5); `clean_gen.py` for others: `python -I clean_gen.py P2-6 P2-7`; plotted through AutoCAD; output in `out\`.
- Furniture sets: `A:\AUTO CAD\projects\furniture_working_drawings` (see `rishicad-furniture-working-drawings`).
- Serialise AutoCAD plots (one build at a time). Editing a shared helper (bed_draw.py) requires rebuilding every sheet that uses it.
- Details at 1:2 broke QC: use 1:3.
- A size tied to bay width widened the curtain when the bed moved: use fixed numbers.
- Generators once re-sent the finished bedroom (SEC-A): check the locked list first.

## Quality bar
- QC 10 and audit [0,0] plus leader check only mean no overlaps. Independent score stayed 6-7/10 until cross-sheet consistency was fixed: model-driven numbers, dimension chains that close, no hidden-line show-through.
- Check against the owner's own sections and elevations before drawing; render-only checks missed errors.
- Invented items (sofa, sconces) must go or be labelled "Proposal"; auto-generated dimension chains must close.
- Lock finished sheets read-only with a copy of the scripts.

## 3BHK Blender interior (`C:\Users\RISHI JAIN\Videos\raw & rested\3bhk-interior\`)
- Live Blender 5.2 via blender MCP; BlenderKit installed and logged in.
- Floor plan, walls, openings and dimensions are FIXED; ask before any change.
- Never overwrite earlier versions (3bhk_pro, v02, v03...). Each milestone = new `renders/3bhk_vNN.blend`. Never delete assets: archive to an excluded collection.
- Work room by room. A room must pass functional and visual QC (clearances, door swings, intersections, renders, self-critique) before the next room.
- No BlenderKit furniture and no box furniture for finished pieces: bespoke modelled (dining "Reed" set in v04).
- WALL_PROGRAMME.md governs ALL remaining phases: whole-apartment wall design, reusable wall_lib.py, technical build-ups, wet-area waterproofing, per-room deliverables (render, elevation, close-up, lighting detail, dimensioned schedule).
- Stage 1 (v06 kitchen and utility) must be fully rendered, fresh-process verified, hashes checked and reported before Stage 2 (a separate second house, Modern Contemporary x Neo-Classical, in its own folder SECOND_HOUSE_MODERN_NEOCLASSICAL/). Never mix the projects.
- Washer-dryer: large front-load with real drying, steam, heater (candidate LG FHD1508STB; design used 645 x 940 x 770). Never shrink appliances below maker dimensions. Never label a failed clearance as passed.
- QC lesson (v06): check door and drawer swing zones, corner units and appliance door arcs, not only overlaps.
- Run one GPU render at a time (concurrent renders crashed Blender).

## Furniture resume point (paused 17 Dec 2026)
- On "resume": check bed_model.py imports (restore bed_model_pre_R44.py if broken); then BD resize to Wakefit 8 in 72 x 78 in (1829 x 1981 x 203 mm, about 42 kg) with spring re-solve; CT R44 items; TV R44 items; WR 02K socket leader. Rebuild, review, re-run pack.py, then send.
- Last scores: TV 8.6, WR 8.3, CT 8.2, BD 7.3.
- Resume notes: side-session `furniture_R31_status.md` (folder local_3c8ea30f...), if still present.

## Recipe
1. Check the locked list. If a sheet is locked, do not touch it unless the owner names it.
2. Read the owner's latest instruction for the sheet; change only that.
3. Build with cadkit, one at a time; check QC, look at the preview, cross-check values against the owner's sections.
4. Lock the result read-only with a copy of the scripts; update the memory note.


## SKILL: rishicad-sections-iso

# rishicad-sections-iso

## VP3-11 sections and room elevations (learnings folded 18 Dec)
Full text: `references/LEARNINGS_sections_11A_11B.md`. VP3-11A is superseded by pages VP3-11C to 11P; VP3-11B is still live.
- Section style (owner FF-01 / Mira Road): solid bold cut, designed wall beyond, ONE notes column, callouts of 4 words or less, horizontal dim chains. No level column, no earth hatch, no footings.
- Spec text goes to the assumption register (one register, on 11A; 11B cites it).
- Datum: +/-0'-0" = foyer FFL; hall FFL +0'-6"; AFFL = above that room's FFL. RCC slab soffit 25'-0" AFFL hall (+25'-6" datum), one slab for FOH + BOH.
- GRG hangs 3'-0" below soffit at the C1 border, 1'-0" at the tree rim (datum +22'-6" / +24'-6"); rise follows sine of dp/(dp+dt).
- C1-B cove bulkhead 4'-6" W x 2'-0" D, underside 8'-0" AFFL hall, top 10'-6" datum. Bulkhead stops 1'-6" short of every pod.
- Pod canopy: rim 7'-6" and crown 8'-0" above EACH pod's own floor. Pendants only over the 6 pod tables; hall booths and C1 tables get cordless table lamps.
- Pods: P1/P2 +1'-6", P3 +2'-0", P4-P6 +2'-6" (rooms.json). Map blocks by containment.
- Hood underside 6'-6" AFFL kitchen (cut by S2 at x=16500).
- Pond: water +1'-3", bed -0'-9" (2'-0" deep), coping +1'-6" limestone 150x50 on 150 upstand. WF-01 lip +2'-9", two 9" steps DOWN to water (not risers).
- Every section/elevation carries a 6'-0" human figure. Dims in ft-in for levels/rooms; mm for members (GRG 25, ribs 100x150, slab 150).
- OWNER OPEN, never decide: pond with no barrier, 6" foyer-hall step plus 3-riser entry, no step-free route, no low bar section, north arrow (R185 plan-right vs brief plan-up: name views by grid).
- Traps: s13 rebinds global HALL (use S11_HALL); `level or HALL` drops 0 (use None check); 25' slab moved views 10 mm taller (keep row pitch, break bands); hbreak masks drawings made before it (call after geometry).
- Do not touch sheetlib.py, rooms.json, make_r185.py, DXFs, sheets_c.py (VP3-07 owns ceilings).

Sources of truth: the owner's own sections and elevations first (MIRA ROAD sectional-elevation style), then the generators. Full learnings: `references/LEARNINGS_missing_drawings_set.md` (R185 sections A201-A205 and plot/civil/proposed pages). Section pages as built for VANA are in `../rishicad-rcp-lighting-electrical` (11C-11E), `../rishicad-hvac-kitchen` (11F-11H), `../rishicad-service-workflow` (11J-11L, 11B) and `../rishicad-rcp-lighting-electrical` (11P isometric).

## Owner rules
- One drawing per page. Each section on a separate page with portfolio aesthetics, like the other plans.
- Clean FF-01 style (owner edit 2026-11-24): no level column, no background, no fittings; bold cut; one notes column; two dimension chains. Solid cut, no visible hidden edges through furniture.
- Sectional elevations ("sections" in owner words) = solid cut, designed wall beyond, short callouts; no earth or footings unless asked.
- 6'-0" human figure in every section, elevation and isometric; not in 1:2 to 1:10 build-ups.
- Less write-up: at most 4 short notes; legends show only symbols used.
- Sections match the plan: add glazing, a few plants, columns in every section; arch on every glazing, single arch pillar to pillar.
- Water and glass must use different colours (WATER_RGB 178,210,234; GLASS_RGB 229,238,233).
- Section depth should not exceed the plan's depth ("match section a little with the plan").
- Trees and doors in sections match the plan (east door, central tree); add the same to the isometric.
- Pod numbering follows the isometric everywhere.
- Owner heights (VANA, 18 Dec): slab soffit +25'-0"; GRG +22'-0" walls, +24'-0" tree; cove underside +8'-0"; pod canopy rim 7'-6", crown 8'-0" above pod floor (note: verify vs NBC Part 3); pond 2'-0".
- Units ft-in; mark anything not in the source ASSUMED.

## Method (generators are read-only)
- Never edit or import the source generator (its top level writes a DXF into the source folder). Read its text, slice the relevant function range, apply exact string replacements (assert count == 1), and exec the result in a namespace bound to the sheet drawing.
- Set owner constants in-process before exec (SK.ROOF, SOFF, V.VAULT, V.SPR, V.CAB_LIP/FAS/DOME, R.CAP_*; kit values read at exec time).
- Wrap the section text function so text is at least 2.5 mm; on collision shift down, else drop. Names and levels only in zone text.
- Place the captured views with px + X0/S, py + Y0/S (sheet origin differs from the source origin).
- Figures: K.human at v.X((u, level)) with k = sheet scale / view scale; label=False where mullions are dense; add note "FIGURES ARE 6'-0" TALL".
- Scale: pick the largest scale whose view fits about 800 x 560 mm (1:40 for long sections, 1:50 for 41 m sections, 1:60 for plan-like, 1:10 for door and stair details). 1:50 cannot fit the 41 m sections on A1.
- DXF block-lift from sections failed (DIMENSIONs did not import): always exec the source.

## Traps
- Text colliding at 1:75: shift or drop; zone descriptions overlapped: names and levels only.
- Level tags at 1:60 fell outside the frame on mirrored sections: shift the view left.
- A long leader through text: shorten the label.
- Source strings hold \" escapes: build replacements with a Q = '\\"' concatenation.
- Source coping is 250 x 40: patch via the module globals (functions read them at call time).
- Hood value 2000 = 6'-6.7": patch to 1981 to match owner 6'-6".
- Pond and isometric figures: place on path, terrace or pod points, buffered out of water.
- Missing or wrong: plumbing layer names do not exist in the Aurelia reference (see rishicad-aurelia).

## Isometric
- 11P runs A205 in-process, imports the owner DXF with ezdxf Importer, applies Matrix44, drops G-* layers, old titles, north and struck labels; second pass drops labels QC still flags. Figures at terrace, path and pod 1.
- Labels on dense lines (ramp, deck, boardwalk) have no free spot: drop them; levels are on the sections.

## Recipe
1. Confirm the owner's section and elevation source for the view; list the owner heights.
2. Choose scale per page to fit 800 x 560 mm; one drawing per page.
3. Exec the source generator with patches; place views and figures; add legend of drawn symbols and at most 4 notes.
4. Build with run.py, grep QC, check preview crops (bottom 38% for the band), fix struck labels, export JPG.
5. Compare with the owner's own sections for orientation and heights before sending.

### rishicad-sections-iso/references/LEARNINGS_missing_drawings_set.md
# LEARNINGS: VANA Plan 3 missing drawings (R185 plan, A-201..A-205 sections, plot/civil/proposed, drawing pages)

## 1. Owner rules (owner's words where known)
- R184 is read-only; all edits go to R185 (plan3_sheets\VANA_PLAN3_v3_CAD_R185.dxf, built by make_r185.py). Never move walls, doors, windows or levels.
- ft-in dimensions, CAD blocks only, mark ASSUMED where unsure, minimal professional look.
- Pods: "pods has many broken lines ... not proper trimmed"; "pods and furniture should look clean"; canopy "2 layers still that isn't trimmed" -> one clean canopy; "slim the post of pods"; "table post is seen in the table top, that's wrong"; "sofa is not closed".
- Renumber pods to follow the isometric (old->new 1->1, 6->2, 2->3, 3->4, 5->5, 4->6) on plan, VP3 sheets and sections.
- Sections: "add glazing windows and few plants", "don't forget columns", "different shade of colour for water and glazing", "arch on every glazing", "arch pillar to pillar single arch like reference", "match section a little with the plan, not as deep as plan".
- Plot plan: "remove all the civil work, just external boundaries with exterior tree, inner boundary tree and central tree"; boundary "straight like the civil plan"; then 3 plans: 01 PLOT, 02 CIVIL, 03 PROPOSED, each "with measurements" and an area schedule (sq ft internal, kitchen, external).
- "Even civil plan will have external trees and internal big trees and other boundary trees like plot plan".
- "Fix the tree in sections and add east door"; "add same tree and east door in isometric".
- Portfolio pages: no side part, border, sheet number ("as you have seen in my work").
- Final heights (owner, 18 Dec): slab soffit +25'-0", GRG +22'-0" walls / +24'-0" tree, cove bulkhead U/S +8'-0", pod canopy rim 7'-6" crown 8'-0" above pod floor, pond 2'-0", 6'-0" human figure in every section and the isometric.

## 2. Values and standards
- Section kit colours: WATER_RGB (178,210,234), GLASS_RGB (229,238,233); water and glass must differ.
- Section look = owner's clean FF-01 style (cadkit skill "CLEAN SECTIONS"): solid cut, no level columns, one notes column, two dim chains.
- Paper for drawing pages (245,240,228); Garamond titles.
- R185 wall extents (model mm): 2394,-22720 .. 42539,-47.

## 3. Code map
- plan3_sheets\make_r185.py: builds R185 from R184 (step 21 = pod renumber).
- plan3_sheets\rooms.py (room polygons/areas), plan_dims.py (dimension chains), render_plot_civil.py (01 PLOT / 02 CIVIL PNG via matplotlib; savefig dpi=90 -> pass a PDF name for vector), render_r185.py (proposed plan render).
- plan3_sections_R185\: A201..A205 generators (A201_sections_R185.py, A202_sections_R185.py, A203_sections_R185.py, A204_walk_R185.py, A205 isometric), vana_parts.py (pods, furniture, trees), sec_kit.py (Sec class: depth-keyed hidden-line masks, tree2() tree block, water/glass fills).
- Build: `PYTHONPATH="A:/AUTO CAD/cadkit" "A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" -m cadkit.build <gen.py> crops...` with a private TEMP/TMP (scratchpad) per chat.
- The section sheets were later re-cut into VP3-11C..11P by the sheet chats (sheets_g1..g4.py), reading the A20x generators read-only.
- VANA_PORTFOLIO\drawing_pages\build_pages.py: early portfolio pages (title-block column cut, sheet-number spans redacted, JPG fallback). Superseded by A3_portfolio (see LEARNINGS_portfolio_A3.md).

## 4. Traps and fixes
- cadkit plot: shared kit_plot.scr -> PermissionError when chats plot together: set a private TEMP/TMP.
- PYTHONPATH must include A:/AUTO CAD/cadkit or the build cannot import cadkit.
- Hidden-line sections: banquettes leaked lines through gaps -> mask with a convex-hull solid().
- Level tags struck by lines: place tags after geometry, with leaders, and re-run QC.
- Pod renumber by regex hit partial matches ("P1" inside "P10"/tags): renumber via a mapping on whole tokens, two-step (to temp names, then final).
- Plot outline from tree hulls looked wavy: owner wanted an explicit straight polygon.
- A sheet PDF can be empty while its chat rebuilds: fall back to the last exported JPG.

## 5. QC / review lessons
- Look at every plotted crop; a QC 10 does not mean the drawing is right (owner judged pods, trees, glazing visually).
- Owner rejects multi-layer / untrimmed geometry immediately: trim overlapping lines, close outlines, no visible hidden edges.
- Keep one value per element on every sheet (heights, pod numbers, pond depth); after any owner change, push it to plan, sections, isometric and services the same day.

## 6. One-pass recipe
1. Copy R184 -> R185 with make_r185.py steps (renumber, clean pods, slim posts) and run cadkit QC.
2. Generate sections from one shared parts module (vana_parts + sec_kit) with the owner's final heights as constants at the top; figures 6'-0"; water/glass colours distinct; single arch pillar to pillar on glazing; columns in every section.
3. Plot / civil / proposed: one renderer, three keep-sets, straight boundary, trees on all three, area schedule + dimensions; save as PDF (vector).
4. Build each with cadkit.build, inspect crops, fix, then hand the sheets to the portfolio pipeline.

### rishicad-sections-iso/references/LEARNINGS_sections_11A_11B.md
# LEARNINGS - VP3-11A sections + VP3-11B room elevations (VANA Plan 3, R185)
Chat: "VP3-11A/11B to 9.5". 18 Dec 2026. 11A now superseded by VP3-11C..11P; 11B still live.

## 1. Owner rules
- Section style (owner FF-01 / Mira Road): solid bold cut (solid poche, incl. GRG), designed wall beyond,
  ONE notes column, short callouts, horizontal dim chains. "no level columns", "no earth hatch", no footings.
- Callouts <= 4 words; spec text goes to the assumption register (one register, on 11A; 11B only cites it).
- "false ceiling as 3 feet near boader and 1 feet near tree" / "hight from ceiling to false ceiling grg":
  GRG hangs 3'-0" below RCC slab soffit at the C1 border, 1'-0" below at the tree rim, rising between.
- Floor to RCC slab 25'-0" (owner 18 Dec, single slab).
- "all pod 7 feeet from their internal flooring" then "all pods 7'6 inches": C3 rim 7'-6" above EACH pod's own
  floor; coordinator added crown 8'-0" (6" rise; "whole pod within 7-8 ft of its floor").
- Pendants ONLY over the 6 pod tables; hall booths + C1 tables get cordless table lamps; booths 2 DL in bulkhead soffit.
- Bulkhead stops 1'-6" short of every pod.
- Every section/elevation: a 6'-0" figure (sheetlib.human).
- "technically correct, not only styled like Aurelia"; "save token and work fast": batch edits, one build per round.
- Never redesign owner items; flag them OWNER OPEN: pond with no barrier, 6" foyer-hall step + 3-riser entry, no
  step-free route, no low bar section, north arrow (R185 arrow = plan-right vs brief plan-up -> views named by GRID).
- Units ft-in for levels/rooms; mm for members (GRG 25, ribs 100x150, slab 150, coping). Anything not in R185 = ASSUMED (register).
- Never touch sheetlib.py, rooms.json, make_r185.py, DXFs, sheets_c.py (VP3-07 owns ceilings). Edit own funcs only.

## 2. Values (one datum: +/-0'-0" = foyer FFL; hall FFL +0'-6"; AFFL = above that room's FFL)
| Item | Value |
|---|---|
| RCC slab soffit | 25'-0" AFFL hall = +25'-6" datum (FOH + BOH one slab) |
| C1 GRG at border / tree rim | +22'-6" / +24'-6" datum (22'-0" / 24'-0" AFFL); plenum 3'-0" / 1'-0" (tree zone: ribs+hangers only, no services) |
| C1 rise curve | sine of dp/(dp+dt) (dist to C1 border / tree hole) - ASSUMED A2 |
| C1-B cove bulkhead | 4'-6" W x 2'-0" D, U/S 8'-0" AFFL hall (+8'-6"), top +10'-6"; hangs ~12' below GRG on rods |
| Glazing head | +10'-6" (A3) - sits behind bulkhead (open item) |
| C2 foyer/lounge | 10'-0" AFFL, cove +6"; C5 9'-0"; C6 8'-6"; C7 cloak gypsum 9'-0"; C4 kitchen open to slab |
| Pods (rooms.json) | P1/P2 +1'-6", P3 +2'-0", P4-P6 +2'-6"; R185 block P2 = POD P3, block P6 = POD P2 (map by containment) |
| C3 pod dome | rim 7'-6" / crown 8'-0" AFFL pod (datum P1/P2 +9'-0"/+9'-6", P3 +9'-6"/+10'-0", P4-6 +10'-0"/+10'-6") |
| Hood U/S | 6'-6" AFFL kitchen (R184 via VP3-07); hood is cut by S2 (x=16500), not S1 |
| Pond | water +1'-3", bed -0'-9" (2'-0" deep, VP3-14), coping +1'-6" limestone 150x50 on 150 upstand, 25 overflow slot |
| WF-01 | lip +2'-9", steps 9"+9" DOWN to water (+2'-0" lower step) - reviewers misread as risers from walkway |
| Walkway / decks / entry | +1'-0" / +2'-0" / road -1'-6", 3R @ 6" |
| Grid overall | S2/S4 68'-8", S3 62'-8" (real: R185 envelope steps in) |
| Headroom rule used | NBC Part 3 2.2 m min; pods 7'-6" -> "verify vs NBC Part 3 (authority)" |
- Cuts 11A: S1 E-W y=-12000 (look grid 1); S2 x=16500, S3 x=31500, S4 x=8900 (look grid A). 11B X-X at tree x, y -7000..-21400.
- 11B views: 1 hall grid-4 wall (glazed per R185 A-GLAZ), 2 cloakroom, 3 bar back bar, 4 foyer, 5 pod P2 + curved CW,
  6 pod P3 from walkway, 7 kitchen pass, 8 pond X-X (1:75), 9 bar section (1:30).

## 3. Code map (A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\sheets_d.py)
- Constants top: IN, LV, ROOM_LV, _s11_ft (parse ft-in text), _s11_lv (signed level), C_AFFL (from sheets_c CEILINGS,
  C3 overridden locally), S11_HALL (s13 REBINDS global HALL to a room name!), H dict (roof, slab, water, pond_bed,
  coping, lip, door, dome, hood, glaz, bulk, bulk_w, bulk_d, spring, crown), S11_HOOD_CUT, S11_FOH, ENVELOPE, RG.
- vault_z(x, y): C1 underside (cached zone + tree hole in _C1Z). _s11_pods(), _s11_check() (asserts values; fails build on drift),
  _s11_headroom() (pods within bulkhead band).
- Sec(px, py, scale, u0, brk=None): (u,z)->paper; brk=(z0,z1) compresses empty band to 300; .hbreak(d,u0,u1) masks + zigzag.
  S11_BRK (12'-6",22') sections; S11_EBRK (11',22'-3") elevations.
- solid(d, pts, layer, colour, outline) (outline="tone" = heavy line in fill colour); level_at(x,y); _s11_z(p).
- section(d, S_, a, b) -> (notes, length): floor profile, pond/wet, walls, infill note, entry steps, glazing, doors,
  roof + FOH/BOH step upstand, facade beam, C1 GRG + ribs/hangers/rim/end walls, bulkhead (skips near pods),
  flat ceilings, pods + 7'-6" dim, hood/duct/fan, furniture, table lamps, tree outline, level tags (one per level,
  clear of grid columns), human figure.
- notes_column(d, S_, notes, col_u) - one column, height order, 3.4 mm pitch. _s11_vchain, _s11_grid_chain, _s11_break,
  _s11_tone/TONE, _s11_band, _s11_glaz, _s11_open_items(), _s11_register() (A1-A13).
- pond_detail (Det 1 1:25), cascade_detail (Det 2), s11a(), elev_frame(), _s11_vault_face(), _s11_bar_section(), s11b().
- Build: cd plan3_sheets; "A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 11A 11B (background, ~5 min).
  Output VP3-11A/, VP3-11B/ (dxf, dwg, pdf, preview + 6 crops, QC json). Portfolio JPG: thumbnail 2400 of _preview.png
  -> C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\.
- Dry run (no plot, ~1 min): monkeypatch sheets_d.K.finish to save DXF only, wrap section() to print notes; catches
  asserts/exceptions before the 5-min build.

## 4. Traps
- Global HALL rebound by s13 -> TypeError str. Use S11_HALL and rebind locally (lv, HALL = _s11_lv, S11_HALL).
- `level or HALL` treats 0 (foyer) as falsy -> ceilings 6" high. Use explicit None check (_s11_z).
- File shared with HVAC/fire chats: re-Read before Edit; edits sometimes silently lost -> grep-verify after.
- Script rewrite of sheets_d.py (python open/write) is BLOCKED by auto-mode classifier -> use edit per change.
- Inserting a trailing comment mid-line in Edit swallowed the next dict keys (KeyError 'water'). Keep comments on own line.
- Other chats changed shared values mid-run (sheets_c CEILINGS C1/C3, slab 25'): grep sheets_c before each round.
- Fix-list numbers can mix datum and AFFL (5'-6" headroom was wrong); recompute from pod FFL.
- 25' slab made views ~10 mm taller -> rows overlapped titles below (11B QC 6.8). Use break bands, keep row pitch.
- Mask hatch from hbreak hides anything drawn before it in the band: call hbreak after geometry, before notes.
- Cross-session message: use the session TITLE as `to`, not the local_ id.
- Machine low on page file once (hook panic) - not a code fault.

## 5. QC + review lessons
- cadkit QC: text-struck-by-line (level tags on column-beyond lines, notes over key plan), text-overlap (long register
  rows > column width ~150 chars at 152 mm), text-outside-frame, zero-length lines, unweighted layers (K.layer with weight).
- Shorter callouts fixed most leader crossings; do not rewrite notes_column.
- Reviewers (interior-architect, opus-reviewer, restaurant-architect) in parallel on preview + crops; only after clean QC.
- Score history: R1 7.0/6.5/7.0 -> R5 9.3/8.9/9.2 (11A); R2 (new owner rules) 8.0/8.0/8.0 11A, 7.5/7.8/7.5 11B. Never 9.5.
- Reject reviewer items that contradict owner rules (vertical dim chains on elevations, ceiling over open kitchen) or misread
  (WF-01 risers); say so in the report.
- Recurring asks: bulkhead labels with datum AND AFFL, station names in titles, dims on fail items, cross-refs to details,
  grid names, egress/duct route (other sheets).

## 6. One-pass recipe
1. Read fix list + owner decisions; grep sheets_c CEILINGS + any owner values in sheets_c/e (slab, pods, pond) first.
2. Put every value in H / C_AFFL with an assert in _s11_check (datum vs AFFL explicit).
3. Batch ALL edits (edit, re-read region first); callouts <= 4 words, specs to register.
4. Dry run -> fix exceptions -> one full build in background.
5. Read QC line; open preview; fix struck/overlap in one batch; rebuild once.
6. Save JPGs, update handover, one short report (QC, AUDIT, scores, owner items, values that no longer work).


## SKILL: rishicad-service-workflow

# rishicad-service-workflow

## Section-sheet learnings (folded 18 Dec)
Full text: `references/LEARNINGS_sections_11A_11B.md`. VP3-11A is superseded by VP3-11C to 11P (use the sections-iso rules for the page set).
- Callouts 4 words or less; spec text to the assumption register; one notes column; horizontal dim chains; no earth hatch, no footings.
- Values: slab soffit 25'-0" AFFL hall; GRG +22'-0" at walls, +24'-0" at tree (datum +22'-6"/+24'-6"); cove 8'-0" to 10'-0"; hood underside 6'-6" AFFL; pods 7'-6" rim, 8'-0" crown above each pod floor.
- Anything not in R185 is ASSUMED and listed in the register. Units ft-in for levels; mm for members.
- Build the section cut with a dry run (no plot, about 1 min) before the 5-minute full build; check asserts first.
- Traps: shared kit values set before exec; re-read the file before Edit (other chats edit the same file); keep per-view notes off the key plan.

Full learnings: `references/LEARNINGS_service_sections_A203.md`.

## Owner rules
- "Make it clean and professional." Route clutter was the main complaint.
- One consistent route style: either all straight (octilinear) or all flowing. Never mixed (Chaikin-smoothed pieces beside sharp polylines were rejected).
- Each route family is one continuous line with branches: no parallel duplicate runs, no gaps at joints, no arrowheads at junctions.
- Technically correct, not just styled: real calculations (D11 throughput, bridge queue, wash-up), stated thresholds, pass/fail tests.
- Less write-up: about 5 notes per page; legend rows only for drawn symbols; key tables only.
- Split: VP3-15 = route plan; VP3-15A = key plan at 1:100 with W tags plus service-runs, guest/BOH-runs, D11, staffing, bridge and wash-up tables.
- Never decide owner items: bridge width and pod access; 99 vs 100 covers; guard rails at stair landings; D15 width.
- Sections: each on a separate page in portfolio look; 6'-0" human figures in every section, elevation and isometric; a one-row legend.

## Numbers (ASSUMED rates unless noted)
- Datum: foyer +/-0; hall +0'-6" (152 mm); walkway +1'-0"; decks +2'-0"; pods +1'-6" to +2'-6"; road -1'-6"; AFFL above hall floor.
- Owner R5 section values: roof soffit 25'-0" AFFL; GRG +22'-0" walls, +24'-0" tree; cove underside +8'-0"; pod canopy rim 7'-6", crown 8'-0"; pond 2'-0" deep (bed -0'-9", water +1'-3"); hood underside +6'-6".
- Covers 99 (VP3-05); owner minimum 100 OWNER OPEN.
- R185 key points (model mm): pass pick-up (22350,-5450); drop shelf (22300,-2900); D11 double door (22608,-8073); D21 slide (18025..18925,-7419); SS-1 (24349,-7738); SS-2 (34616,-17633); D03 entry (4357,-10711); D01 (2575,-3903); D05 (8539,-276); D02 (22742,-91); D04 (21714,-1263); garbage room (22700,-1100); host stand (6084,-13722); bar stools (12964,-12647) to (20559,-9399).
- ASSUMED: SS-3 (11400,-16550); BP bar pick-up (21300,-9500); D11 leaf rule (west out, east in); external stair stubs; collection point.
- Operating rates (ASSUMED): loaded walk 1.0 m/s; peak 60 covers/h; 4 courses; 3 plates per tray; double-acting leaf 12 passes/min; wash-up 1.5 plates per course, 16 plates or 25 glasses per rack; hood dishwasher 40 racks/h.
- Results: D11 22% busy at peak, 33% at 1.5x; bridge 36 ft long, 11 s crossing, 110 crossings/h, 34% busy, 2 s mean wait (threshold 30% flagged CHECK); wash-up 68%; longest food run 71 ft (W6); dirty return 79 ft; every run <= 85 ft (26 m).
- Staffing: waiters 1 : 16.5 covers (6 waiters); runners 1 : 3 waiters; bar 1 : 50 covers.
- Scales: VP3-15 1:60; 15A key 1:100; 11J 1:40; 11K and 11L 1:10; 11B elevations 1:50, X-X 1:75.

## Code map (VANA)
- `sheets_f.py` (own): `walk_grid()` (FLOOR minus pond, minus pod rings, minus FURN/EQPM/FIXT buffered 180, minus A-WALL/A-ARCH buffered 60; 250 mm grid). `Router.tree / raw / path` (Dijkstra; octilinear path). `Router.trunk(src, lists, toward, lead)` (spine plus branches; branches start where they leave the parent; points within 600 mm skipped). `_octi()`. `compute()` cached by `_data()` (about 2 min). `_draw_family`, `_arrow`, `_station`, `_conflict`, `_tag`. `s15()`, `s15a()`; SHEETS {"15","15A"}.
- `sheets_g3.py`: VP3-11J/11K/11L. `_source()` sets owner values on kit (sec_kit ROOF/SOFF, vana_parts ROOF/SOFF/RIBC/VAULT) then reads A203 read-only, splits head and body, replaces page code, notes, scale, 2.0 to 2.5 mm text. `_page()` exec's head and body with injected d, S, CODE, B, P; captures views by wrapping d.view; places J at 1:40 and K/L at 1:10; adds K.human figures (k = 50/view scale).
- `sheets_d.py` s11b helpers: section cut, level-marker tags (four candidates vs own obstacles built once), grid bubbles.
- Build: `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" -u run.py 15 15A 11J 11K 11L 11B` (background). Check `import sheets_f` and `import sheets_g3` after any edit.

## Traps
- `sheetlib.own_obstacles` rebuilds per text (minutes per tag). Build once, then patch `K.own_obstacles = lambda d_, _o=_own: _o` and restore before finish. It excludes HATCH and ANNO/G- layers, so outline anything labels must avoid (arrowheads, key-plan blocks).
- QC measures bold serif (Garamond) wider than clear_spot: search with padded text ("  " + text + "  ") and draw the real text there (`_tag`).
- MIN_TXT silently enlarges 1.8 mm text while the placer still sizes at 1.8: pass 2.5 to every placer call.
- Shared Core Console temp can mix jobs: one VP3-15 PDF/DWG came back with another project's sheet (FWD-02J). After every build check the PDF text contains the sheet code; re-plot the saved DXF with pipeline.finish if needed.
- Core Console timeout (600 s) after the DXF is saved: DWG/PDF may be stale; re-run only the plot step.
- Linemerge trunk pieces split at junctions, so per-piece smoothing mixes straight and curved runs. Use spine-plus-branches with octilinear legs.
- Routes cut through curved walls because room union ignores wall linework: add A-WALL/A-ARCH lines buffered 60 to obstacles; keep 2'-4" doors open.
- Source exec: set kit values before exec; `__file__` must be provided; from sec_kit imports bind at exec time.
- sheetlib supports 1:100 and 1:75 natively; use 1:60 with the local configure wrapper and restore K.configure afterwards.
- The frame shifts left by TB_SHIFT 41 mm (page x = P-x + 41); keep text inside P-x of about 789.
- Zero-length A-EQPM and A-FURN lines in source cap QC at 9.6: accepted; they are not yours.

## Recipe
1. Read the brief and owner values; check numbers against the sources (covers VP3-05, areas VP3-01).
2. VP3-15: edit only constants (`GUEST_T`, waiter targets, STY/RGB, rates in s15a, station tuples, CONFLICTS, BOH_LABELS). To rebuild on a new plan: key points from a DXF probe; Router grid; trunk per family from ONE source each; draw; stations and triangles; own-obstacle cache once; 2.5 mm tags; tables; legend of drawn symbols; K.finish.
3. VP3-15A: key plan 1:100, tables through the band; compute throughput with stated thresholds.
4. A-203 sections: copy the sheets_g3 pattern; set owner values on the kit before exec; pick the largest scale fitting about 800 x 560 mm; figures at v.X((u, level)); add "FIGURES ARE 6'-0" TALL" note.
5. Build all in one background run; grep QC; check PDF text for sheet code; read preview crop; export JPGs; fix struck labels in one batch; rebuild once; report per sheet.

### rishicad-service-workflow/references/LEARNINGS_sections_11A_11B.md
# LEARNINGS - VP3-11A sections + VP3-11B room elevations (VANA Plan 3, R185)
Chat: "VP3-11A/11B to 9.5". 18 Dec 2026. 11A now superseded by VP3-11C..11P; 11B still live.

## 1. Owner rules
- Section style (owner FF-01 / Mira Road): solid bold cut (solid poche, incl. GRG), designed wall beyond,
  ONE notes column, short callouts, horizontal dim chains. "no level columns", "no earth hatch", no footings.
- Callouts <= 4 words; spec text goes to the assumption register (one register, on 11A; 11B only cites it).
- "false ceiling as 3 feet near boader and 1 feet near tree" / "hight from ceiling to false ceiling grg":
  GRG hangs 3'-0" below RCC slab soffit at the C1 border, 1'-0" below at the tree rim, rising between.
- Floor to RCC slab 25'-0" (owner 18 Dec, single slab).
- "all pod 7 feeet from their internal flooring" then "all pods 7'6 inches": C3 rim 7'-6" above EACH pod's own
  floor; coordinator added crown 8'-0" (6" rise; "whole pod within 7-8 ft of its floor").
- Pendants ONLY over the 6 pod tables; hall booths + C1 tables get cordless table lamps; booths 2 DL in bulkhead soffit.
- Bulkhead stops 1'-6" short of every pod.
- Every section/elevation: a 6'-0" figure (sheetlib.human).
- "technically correct, not only styled like Aurelia"; "save token and work fast": batch edits, one build per round.
- Never redesign owner items; flag them OWNER OPEN: pond with no barrier, 6" foyer-hall step + 3-riser entry, no
  step-free route, no low bar section, north arrow (R185 arrow = plan-right vs brief plan-up -> views named by GRID).
- Units ft-in for levels/rooms; mm for members (GRG 25, ribs 100x150, slab 150, coping). Anything not in R185 = ASSUMED (register).
- Never touch sheetlib.py, rooms.json, make_r185.py, DXFs, sheets_c.py (VP3-07 owns ceilings). Edit own funcs only.

## 2. Values (one datum: +/-0'-0" = foyer FFL; hall FFL +0'-6"; AFFL = above that room's FFL)
| Item | Value |
|---|---|
| RCC slab soffit | 25'-0" AFFL hall = +25'-6" datum (FOH + BOH one slab) |
| C1 GRG at border / tree rim | +22'-6" / +24'-6" datum (22'-0" / 24'-0" AFFL); plenum 3'-0" / 1'-0" (tree zone: ribs+hangers only, no services) |
| C1 rise curve | sine of dp/(dp+dt) (dist to C1 border / tree hole) - ASSUMED A2 |
| C1-B cove bulkhead | 4'-6" W x 2'-0" D, U/S 8'-0" AFFL hall (+8'-6"), top +10'-6"; hangs ~12' below GRG on rods |
| Glazing head | +10'-6" (A3) - sits behind bulkhead (open item) |
| C2 foyer/lounge | 10'-0" AFFL, cove +6"; C5 9'-0"; C6 8'-6"; C7 cloak gypsum 9'-0"; C4 kitchen open to slab |
| Pods (rooms.json) | P1/P2 +1'-6", P3 +2'-0", P4-P6 +2'-6"; R185 block P2 = POD P3, block P6 = POD P2 (map by containment) |
| C3 pod dome | rim 7'-6" / crown 8'-0" AFFL pod (datum P1/P2 +9'-0"/+9'-6", P3 +9'-6"/+10'-0", P4-6 +10'-0"/+10'-6") |
| Hood U/S | 6'-6" AFFL kitchen (R184 via VP3-07); hood is cut by S2 (x=16500), not S1 |
| Pond | water +1'-3", bed -0'-9" (2'-0" deep, VP3-14), coping +1'-6" limestone 150x50 on 150 upstand, 25 overflow slot |
| WF-01 | lip +2'-9", steps 9"+9" DOWN to water (+2'-0" lower step) - reviewers misread as risers from walkway |
| Walkway / decks / entry | +1'-0" / +2'-0" / road -1'-6", 3R @ 6" |
| Grid overall | S2/S4 68'-8", S3 62'-8" (real: R185 envelope steps in) |
| Headroom rule used | NBC Part 3 2.2 m min; pods 7'-6" -> "verify vs NBC Part 3 (authority)" |
- Cuts 11A: S1 E-W y=-12000 (look grid 1); S2 x=16500, S3 x=31500, S4 x=8900 (look grid A). 11B X-X at tree x, y -7000..-21400.
- 11B views: 1 hall grid-4 wall (glazed per R185 A-GLAZ), 2 cloakroom, 3 bar back bar, 4 foyer, 5 pod P2 + curved CW,
  6 pod P3 from walkway, 7 kitchen pass, 8 pond X-X (1:75), 9 bar section (1:30).

## 3. Code map (A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\sheets_d.py)
- Constants top: IN, LV, ROOM_LV, _s11_ft (parse ft-in text), _s11_lv (signed level), C_AFFL (from sheets_c CEILINGS,
  C3 overridden locally), S11_HALL (s13 REBINDS global HALL to a room name!), H dict (roof, slab, water, pond_bed,
  coping, lip, door, dome, hood, glaz, bulk, bulk_w, bulk_d, spring, crown), S11_HOOD_CUT, S11_FOH, ENVELOPE, RG.
- vault_z(x, y): C1 underside (cached zone + tree hole in _C1Z). _s11_pods(), _s11_check() (asserts values; fails build on drift),
  _s11_headroom() (pods within bulkhead band).
- Sec(px, py, scale, u0, brk=None): (u,z)->paper; brk=(z0,z1) compresses empty band to 300; .hbreak(d,u0,u1) masks + zigzag.
  S11_BRK (12'-6",22') sections; S11_EBRK (11',22'-3") elevations.
- solid(d, pts, layer, colour, outline) (outline="tone" = heavy line in fill colour); level_at(x,y); _s11_z(p).
- section(d, S_, a, b) -> (notes, length): floor profile, pond/wet, walls, infill note, entry steps, glazing, doors,
  roof + FOH/BOH step upstand, facade beam, C1 GRG + ribs/hangers/rim/end walls, bulkhead (skips near pods),
  flat ceilings, pods + 7'-6" dim, hood/duct/fan, furniture, table lamps, tree outline, level tags (one per level,
  clear of grid columns), human figure.
- notes_column(d, S_, notes, col_u) - one column, height order, 3.4 mm pitch. _s11_vchain, _s11_grid_chain, _s11_break,
  _s11_tone/TONE, _s11_band, _s11_glaz, _s11_open_items(), _s11_register() (A1-A13).
- pond_detail (Det 1 1:25), cascade_detail (Det 2), s11a(), elev_frame(), _s11_vault_face(), _s11_bar_section(), s11b().
- Build: cd plan3_sheets; "A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 11A 11B (background, ~5 min).
  Output VP3-11A/, VP3-11B/ (dxf, dwg, pdf, preview + 6 crops, QC json). Portfolio JPG: thumbnail 2400 of _preview.png
  -> C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\.
- Dry run (no plot, ~1 min): monkeypatch sheets_d.K.finish to save DXF only, wrap section() to print notes; catches
  asserts/exceptions before the 5-min build.

## 4. Traps
- Global HALL rebound by s13 -> TypeError str. Use S11_HALL and rebind locally (lv, HALL = _s11_lv, S11_HALL).
- `level or HALL` treats 0 (foyer) as falsy -> ceilings 6" high. Use explicit None check (_s11_z).
- File shared with HVAC/fire chats: re-Read before Edit; edits sometimes silently lost -> grep-verify after.
- Script rewrite of sheets_d.py (python open/write) is BLOCKED by auto-mode classifier -> use edit per change.
- Inserting a trailing comment mid-line in Edit swallowed the next dict keys (KeyError 'water'). Keep comments on own line.
- Other chats changed shared values mid-run (sheets_c CEILINGS C1/C3, slab 25'): grep sheets_c before each round.
- Fix-list numbers can mix datum and AFFL (5'-6" headroom was wrong); recompute from pod FFL.
- 25' slab made views ~10 mm taller -> rows overlapped titles below (11B QC 6.8). Use break bands, keep row pitch.
- Mask hatch from hbreak hides anything drawn before it in the band: call hbreak after geometry, before notes.
- Cross-session message: use the session TITLE as `to`, not the local_ id.
- Machine low on page file once (hook panic) - not a code fault.

## 5. QC + review lessons
- cadkit QC: text-struck-by-line (level tags on column-beyond lines, notes over key plan), text-overlap (long register
  rows > column width ~150 chars at 152 mm), text-outside-frame, zero-length lines, unweighted layers (K.layer with weight).
- Shorter callouts fixed most leader crossings; do not rewrite notes_column.
- Reviewers (interior-architect, opus-reviewer, restaurant-architect) in parallel on preview + crops; only after clean QC.
- Score history: R1 7.0/6.5/7.0 -> R5 9.3/8.9/9.2 (11A); R2 (new owner rules) 8.0/8.0/8.0 11A, 7.5/7.8/7.5 11B. Never 9.5.
- Reject reviewer items that contradict owner rules (vertical dim chains on elevations, ceiling over open kitchen) or misread
  (WF-01 risers); say so in the report.
- Recurring asks: bulkhead labels with datum AND AFFL, station names in titles, dims on fail items, cross-refs to details,
  grid names, egress/duct route (other sheets).

## 6. One-pass recipe
1. Read fix list + owner decisions; grep sheets_c CEILINGS + any owner values in sheets_c/e (slab, pods, pond) first.
2. Put every value in H / C_AFFL with an assert in _s11_check (datum vs AFFL explicit).
3. Batch ALL edits (edit, re-read region first); callouts <= 4 words, specs to register.
4. Dry run -> fix exceptions -> one full build in background.
5. Read QC line; open preview; fix struck/overlap in one batch; rebuild once.
6. Save JPGs, update handover, one short report (QC, AUDIT, scores, owner items, values that no longer work).

### rishicad-service-workflow/references/LEARNINGS_service_sections_A203.md
# Learnings: service workflow (VP3-15 / 15A), VP3-11B, A-203 sections (VP3-11J / 11K / 11L)

Chat: VP3-15 [4e8f60]. Dates: 17-18 Dec 2026. Facts only.

## 1. Owner rules and preferences

These came through the coordinator, mostly quoted.

- "make it clean and professional". Route clutter was the main complaint.
- "make either all straight line or flowy": routes must have ONE consistent style, never mixed (Chaikin-smoothed pieces next to sharp polylines were rejected).
- "make lines seamless and single with branches and all". Each route family is one continuous line with branches:
  - no parallel duplicate runs;
  - no gaps at joints;
  - no arrowheads at junctions.
- "not just aurelia method it should be technically correct also and make sure now every chat have to save token and work fast". This means:
  - real calculations (D11 throughput, bridge queue, wash-up);
  - one build per round, batched edits, short reports.
- "remove unnecessary write-ups, I want less write-up, legends only few important things". So:
  - at most about 5 notes per page;
  - legend rows only for symbols that are drawn;
  - key tables only.
- "fix legends of every page and enlarge layout, remove unnecessary legend": one legend per page, symbol | name, at least 2.5 mm text.
- "enlarge plans more as well as legends and all ... in print I can't read it". So:
  - whole-site plan at 1:60;
  - all text at least 2.5 mm;
  - view titles 5 mm.
- Sections, elevations and isometrics: "each on separate page with the aesthetics of portfolio"; "add 6 feet human figures in every section, elevation and isometric".
- Split rule: VP3-15 = the route plan; VP3-15A = the route, staffing, bridge, D11 and wash-up tables (owner order, 18 Dec).
- Never decide owner items; mark them OWNER OPEN:
  - bridge width (3'-0") and pod access;
  - 99 vs 100 covers (VP3-05 counts 99; owner minimum is 100);
  - guard rails at the stair landings;
  - D15 width.
- Never move structure or redesign the plan. Anything not in the DXF is marked ASSUMED.

## 2. Values and standards used

- Datum ±0 = foyer FFL; hall +0'-6" (152 mm); walkway +1'-0"; decks +2'-0"; pods +1'-6" to +2'-6"; road -1'-6". AFFL = above the hall floor.
- Owner R5 values (applied on 11J):
  - roof slab soffit 25'-0" AFFL (slab top = 152 + 7620 + 150 = 7922 mm datum);
  - GRG vault +22'-0" AFFL at the walls, rising to +24'-0" at the tree rim;
  - cove bulkhead 4'-6" W x 2'-0" D, underside +8'-0" AFFL;
  - pod canopy rim 7'-6" / crown 8'-0" above the pod floor;
  - pond 2'-0" deep (bed -0'-9", water +1'-3");
  - hood underside +6'-6".
- Covers: 99 per VP3-05; owner minimum 100 = OWNER OPEN.
- R185 key points (model mm):
  - pass pick-up (22350, -5450); drop shelf (22300, -2900); D11 double door at (22608, -8073);
  - D21 slide (18025..18925, -7419); SS-1 (24349, -7738); SS-2 (34616, -17633); D03 entry (4357, -10711);
  - D01 (2575, -3903); D05 (8539, -276); D02 (22742, -91); D04 (21714, -1263); garbage room (22700, -1100);
  - host stand (6084, -13722); bar stools from (12964, -12647) to (20559, -9399).
- Pods P1-P6: these R185 numbers are kept. Set numbering map: P1=1, P6=2, P2=3, P3=4, P5=5, P4=6. Pod seats come from `sheets_b.seat_count("VANA-POD-n")`.
- ASSUMED: SS-3 (11400, -16550); BP bar pick-up (21300, -9500); D11 leaf rule (west leaf out, east leaf in); external stair stubs; collection point.
- Operating rates (ASSUMED):
  - loaded walk 1.0 m/s; peak 60 covers/h; 4 courses; 3 plates per tray;
  - double-acting leaf 12 passes/min;
  - wash-up: 1.5 plates per course, 16 plates or 25 glasses per rack, hood dishwasher 40 racks/h.
- Results:
  - D11: 22% at peak, 33% at 1.5x;
  - bridge: 36' long, 11 s crossing, 110 crossings/h, 34% busy, 2 s mean wait (CHECK, threshold 30%);
  - wash-up: 68%;
  - longest food run 71' (W6), dirty return 79'; test: every run <= 85' (26 m).
- Staffing ratios: waiters 1 : 16.5 covers (6 waiters), runners 1 : 3 waiters, bar 1 : 50 covers.
- Scales: VP3-15 1:60; VP3-15A key plan 1:100; VP3-11J 1:40; VP3-11K and 11L 1:10; VP3-11B elevations 1:50, X-X 1:75.

## 3. Code map

- Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`.
  - Build: `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" -u run.py 15 15A 11J 11K 11L 11B`.
  - `run.py` imports `sheets_f` and `sheets_g1..g5` automatically; `combine.py` auto-discovers the VP3-xx[A] folders. Do not edit either.
- `sheets_f.py` (mine): VP3-15 `s15`, VP3-15A `s15a`, `SHEETS = {"15", "15A"}`.
  - `walk_grid()`: FLOOR minus the pond (bridge and deck kept), minus pod rings, minus FURN/EQPM/FIXT linework buffered 180, minus A-WALL/A-ARCH lines buffered 60. 250 mm grid.
  - `Router.tree / raw / path`: Dijkstra from one source. `path()` returns an octilinear simplified line.
  - `Router.trunk(src, lists, toward, lead)`: one spine (longest path) plus branches. Each branch starts where it really leaves its parent (points within 600 mm of the drawn line are skipped) and is snapped onto the drawn line with `nearest_points`. `_octi()` turns every leg into 0/45/90 runs that stay on the floor.
  - `compute()`: per-path lengths for the tables (`out`) plus trunk drawing (`tr`). It is cached by `_data()`, so 15 and 15A share one route computation (about 2 min).
  - `_draw_family`: one polyline per spine or branch, a mid arrow when longer than 6 m, an end arrow on away-flows. Returns (BAR, GARBAGE) branches get no arrow where they merge.
  - `_arrow` draws a hatch plus an outline lwpolyline, so the label placer sees arrowheads.
  - Station symbol: `_station`; conflict triangle: `_conflict`; padded label placer: `_tag`.
  - VP3-15 draws: guest (G1-G6), waiter (W1-W7), dirty (lobby to drop, bar glass via D21 only), bar back-up, staff, goods, garbage; SS-1/2/3, BP; C1-C3 triangles; D11 keep-clear arc; pod and BOH labels.
    - Bottom band: crossing check (computed on the drawn routes), conflict zones, stations table.
    - Right strip: legend.
  - VP3-15A draws: a 1:100 key plan of the waiter trunks with W tags (fills removed from the key block); service-runs and guest/BOH-runs tables; D11 throughput, staffing, bridge + wash-up tables.
- `sheets_g3.py` (mine): VP3-11J / 11K / 11L.
  - `_source()` sets the owner values on the source kit (sec_kit ROOF/SOFF, vana_parts ROOF/SOFF/RIBC/VAULT). It then reads `A203_sections_R185.py` (read-only), splits it into head (imports) and body (`def zone_text` up to `if ONLY`), and does text replacements: page code, notes, view scale, 2.0 mm to 2.5 mm text.
  - `_page()` makes a sheetlib sheet (S=50), runs `SK.layers`, then exec(head) and exec(body) with d, S, CODE, B and P injected. It captures the views by wrapping `d.view` and calls `section_J` or `door_stair` with px + X0/S, py + Y0/S, because the source assumes the sheet origin is at (0,0). Then it adds `K.human` figures at `v.X((u, level))` (k = 50/view scale), `d.legend`, and `K.finish`.
  - Placement:
    - J: `section_J(51+ox, 222+oy)` at 1:40.
    - K and L: `door_stair(key, 474+ox, 260+oy, ...)` at 1:10, figures k=5.
- `sheets_d.py` (shared; `s11b` and helpers):
  - `section()` cuts the plan.
  - Level-marker tags: placed at four candidates (right or left, below or above), checked against `K.own_obstacles` built once per call.
  - `_s11_grid_chain` bubbles: radius 2.2*S with 2.5 mm text.
  - Elevation key labels: label "2" placed at `M(6300, -14600)`.
- Source (read-only): `A:\AUTO CAD\projects\fine_dine_options\plan3_sections_R185\` A20x generators, `sec_kit.py`, `vana_parts.py`, `vana_kit.py`, and DXF/PDF outputs.

## 4. Traps that cost time, and their fixes

- The `sheetlib.own_obstacles` rebuild runs after every new text (minutes per tag). Fix: build it once, then patch `K.own_obstacles = lambda d_, _o=_own: _o` and restore before `finish`. It excludes HATCH and `*ANNO*`/`G-*` layers, so outline anything labels must avoid (arrowheads, key-plan blocks on a non-ANNO layer).
- QC measures bold serif (Garamond) text wider than `clear_spot` does, so labels were placed and then struck. Fix: search with a padded text (`"  " + text + "  "`) and draw the real text there (`_tag`).
- `MIN_TXT = 2.5` in sheetlib silently enlarges text drawn at 1.8, while the placer still sizes the box at 1.8. Fix: pass 2.5 to every placer call.
- The shared AutoCAD Core Console temp script can cross-contaminate jobs: one VP3-15 PDF/DWG came back containing another project's sheet (FWD-02J). Fix: after every build, check that the PDF page text contains the sheet code. Re-plot with `pipeline.finish(dxf, "A1")` plus the cream tint and rasterise if needed.
- A Core Console timeout (600 s) under a busy queue raised an exception after the DXF was saved; the DWG/PDF can be stale. Fix: re-run the plot step only on the saved DXF.
- Another chat's half-edited `sheets_c.py` (SyntaxError) breaks `run.py` for everyone. Fix: `py_compile` all sheets, wait, retry. Never leave your own file un-importable: run `import sheets_f` after every edit.
- Linemerge trunk pieces split at every junction, so per-piece Chaikin smoothing gives mixed straight and curved runs. Fix: the spine-plus-branches decomposition and octilinear legs.
- Branches from the same Dijkstra tree still run parallel to the spine for a stretch. Fix: drop leading branch points within 600 mm of the drawn line.
- Routes cut through the curved cloakroom wall, because FLOOR (room union) does not remove wall linework. Fix: add A-WALL/A-ARCH lines (buffer 60) to the obstacles, keeping 2'-4" doors open.
- `sed` with nested quotes and `\"` breaks easily. Use a small Python replace script with `assert s.count(a) == 1`.
- In `exec` of the source A-203 code, `__file__` must be provided, and the module-level `from sec_kit import ROOF...` binds at exec time, so set the kit values before exec.
- The sheetlib layout supports only 1:100 and 1:75. Use 1:60 with the local configure wrapper (as VP3-06): `K.S, K.X0, K.Y0 = 60, 394, -33417`. Restore `K.configure` afterwards.
- The frame moved left by `TB_SHIFT = 41` (title column removed): page x = P-x + 41. Keep text inside P-x of about 789.

## 5. QC and review lessons

- The "text-struck-by-line" check is the main QC killer; aim for 0. The zero-length lines in source furniture (A-EQPM, A-FURN) cap QC at 9.6. That is accepted; they are not mine.
- Reviewers' recurring asks:
  - computed pass/fail tests with stated thresholds;
  - peak-hour or throughput checks;
  - a numbered guest sequence;
  - conflict zones marked on the plan;
  - drinks and dirty routes;
  - staffing ratios;
  - ft-in units first;
  - no metric in notes;
  - a legend matching the drawn symbols;
  - no empty zones.
- Score history:
  - build 1 (17 Dec): restaurant 7.0, hospitality 6.5, drafting 6.5;
  - after the clean rebuild: 7.5 / 7.5 / 8.3;
  - after the round-2 fixes: 8.0 / 7.5 / 8.2.
  - No reviewers after the R4-R6 rounds.
- Report honestly: QC per page, AUDIT, what is left and why.

## 6. One-pass recipe

1. Read the coordinator brief and the owner values. Check that `import sheets_f` / `sheets_g3` works.
2. VP3-15 / 15A: the code exists. To change behaviour, edit only the constants:
   - `GUEST_T`, `WAITER` targets, `STY` / `RGB`, rates in `s15a`;
   - the station tuples;
   - `CONFLICTS`, `BOH_LABELS`.
3. To rebuild from scratch on a new plan:
   - (a) set the key points from a DXF probe (door blocks, equipment, server stations);
   - (b) `Router()` grid;
   - (c) `trunk()` per family from ONE source each;
   - (d) draw, then stations and triangles, then build the own-obstacles cache once, then `_tag` labels at 2.5 mm;
   - (e) tables;
   - (f) a legend of drawn symbols only;
   - (g) `K.finish`.
4. Section pages from a read-only generator: copy the `sheets_g3` pattern (exec head and body with the injected d; set the owner values on the kit before exec; pick the largest scale that fits about 800 x 560 mm; human figures at `v.X((u, level))` with k = sheet S / view scale; label=False where mullions are dense, and add a "FIGURES ARE 6'-0\" TALL" note).
5. Build everything in ONE background run, then:
   - grep QC;
   - check the PDF text for the sheet code;
   - Read the preview and a crop;
   - export the JPG (max 2400 px) to `VANA_PORTFOLIO/plan3_sheets_R185/<CODE>_<TITLE>.jpg`;
   - delete stale JPGs you made.
6. Fix struck labels in one batch, rebuild once, report one line per sheet.


## SKILL: rishicad-sheet-pipeline

# rishicad-sheet-pipeline

Scope: the mechanics of building and delivering sheets. Design rules live in `rishicad` and the discipline skills.
Full learnings: `references/LEARNINGS_coordinator_set.md` (pipeline, traps, one-pass recipe) and `references/LEARNINGS_autocad_automation.md` (furniture/bed pipeline, locked sheets).

## Locations and tools
- Project folder (VANA Plan 3): `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`.
- Python with ezdxf and cadkit: `A:/AUTO CAD/cadkit/.venv/Scripts/python.exe` (system Python has no ezdxf).
- Engine: `A:\AUTO CAD\cadkit` (run `python -m cadkit.build <gen.py>`; audit `python -m cadkit.audit <dxf>`). Needs `PYTHONPATH="A:/AUTO CAD/cadkit"`.
- Shared library `sheetlib.py`: read-only. Key API: `configure(scale)` (100 and 75 native), `sheet()` (border only, frame at X0 - TB_SHIFT*S), `t`, `tp`, `table`, `para` (all enforce MIN_TXT = 2.5), `tag`, `clear_spot`, `obstacles`, `leader_spot`, `base`, `human(d, x, y, k, label)`, `north`, `scalebar`, `finish()` (QC + AutoCAD audit + DWG + true-scale PDF + crops + cream tint).
- 1:60 placement is a local wrapper: `K.S, K.X0, K.Y0 = 60, 394, -33417` (VP3-06 values); restore `K.configure` afterwards. Use P() for paper coordinates; never hard-code model numbers at non-75 scales.
- `run.py <keys>` builds sheets. Keys come from `sheets.py`, `sheets_b`..`sheets_f`, `sheets_g1`..`g5` (auto-imported).
- `combine.py`: auto order of VP3-xx folders; `SUPERSEDED` set; appends FWD sheets; writes set PDF, per-sheet JPGs, portfolio PDF cropped to inner area.
- `combine_dwg.py`: one DWG, one layout per sheet plus ALL-SHEETS (about 9 min). Renames clashing linetypes, layers, blocks and dimstyles per sheet.

## Build recipe
1. Start every sheet from sheetlib.sheet (border only, 2.5 mm minimum text, figures). Plans at 1:60 on A1; details at the largest standard scale that fits (1:50, 1:20, 1:10, 1:5, 1:2).
2. Put tables, legends and notes in reserved boxes; band y 10-160 mm, right strip x 716-788 mm for legends.
3. Run one build: `run.py <key>` in the background (one sheet 2-10 min depending on AutoCAD plot queue).
4. Read the log: `grep -A8 " QC "` and `QC|Traceback|text-`. Read `<code>/<code>_<NAME>_QC.json` at `['qc']['score_technical']` and its issue list.
5. Look at the preview PNG and zoom crops yourself. QC 10 does not mean the drawing is right.
6. Fix flagged items once (move the label, widen a column, drop a non-essential label) and rebuild only that sheet.
7. Combine, then export JPGs (PIL thumbnail 2400 px, quality 90-92) to `Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`.

## QC weights and codes
- text-overlap 1.0, text-outside-frame 1.0, text-over-outline 0.5, text-struck-by-line 0.3, leader-through-text, self-intersecting outline, layer-without-lineweight (about 0.2), zero-length (about 0.6), duplicate entity (about 0.1).
- Zero-length LINEs in the R185 base (A-FURN near 19425,-8775; A-EQPM near 12371,-9774): delete with `_s60_nozero(d)` (or equivalent) before `K.finish`. They cap QC at about 9.5-9.8; accepted.
- Struck labels: the box used for clear-spot search must match the real text height. Use h = max(h, K.MIN_TXT) everywhere. Garamond bold text measures wider than clear_spot; pad the search string.

## Traps (each cost hours)
- Locked DWG or a ghost accoreconsole: `finish()` retries forever. Rename the output or kill only your own PIDs. Make the TEMP dir first (`mkdir kt_<key>`), or accoreconsole hangs 600 s.
- Parallel plots share kit_plot.scr and Core Console temp files. Use a private TEMP per build (max 2 at a time), or a lock file (build.lock) so one plot runs at once. MemoryError and corrupt .scr came from too many at once.
- Shared files (sheets_b, sheets_c, sheets_d) are edited by several chats. Re-read before each edit, exact unique replacement with count == 1, never rewrite. Check `py_compile` of all sheets*.py before a build; a half-edited file breaks run.py for everyone.
- An edit made during a build gets half-applied: stop the build (task stop + kill your runc.py) and rebuild.
- Combine run too early picks up old PDFs. Compare mtimes and re-run combine after the last build.
- A PermissionError on a PDF or *.tmp.pdf means a viewer or another plot holds it: delete *.tmp.pdf, wait about 45 s, rebuild that one sheet.
- Empty PDFs: fall back to the last exported JPG; never send an empty sheet.
- Sheet sources (R185 DXF, plan3_sections_R185 A20x generators) are read-only: exec them with patches in-process; never import A204 as a module (its top level writes a DXF into the source folder).
- Scale limits: whole-site plan fits A1 only to 1:60. 1:50 needs A0 (owner open choice).
- Send limits: file send 30 MB for phone/web. Combined DWG was 65 MB: send per-sheet DWG zips of 27 MB or less.
- Messaging other chats: message needs the exact agent list name "Title [ref]". local_ ids fail. A chat holding messages for approval never acts on them.
- Bash `&` background launches are blocked; use run_in_background or one run.py with several keys. Long heredoc patches can hang the shell: write the patch file with Write, then run it.

## AutoCAD automation (furniture and interior sets)
- Source DWG/PDF stay read-only. New files go in new folders; never write into another chat's folder.
- Generate from a model file: every size in one model (for example bed_model.py); never hard-code sizes that another edit moves; tie sizes to fixed numbers.
- Builds serialise on a mkdir lock (`.build.lock`). Hung accoreconsole: kill only your own PID.
- Transient PermissionError on kit_plot.scr or DWG False: retry up to 5 times with 30-40 s sleep.
- A helper change (shared bed_draw.py) makes other sheets stale: rebuild every sheet that uses it.
- Lock finished sheets: copy scripts and outputs read-only into FINAL_<code>.
- Independent score stayed 6-7/10 until cross-sheet consistency was fixed. QC 10 plus audit [0,0] means no overlaps only.

## Messaging and delegation
- Give a chat one sheet or a small list of items. Agents run out of context at about 270-350k tokens.
- Use context tool for long outputs; print only the answer.

### rishicad-sheet-pipeline/references/LEARNINGS_autocad_automation.md
# LEARNINGS: AutoCAD automation (coordinator chat; facts relayed from side sessions, second-hand)

## 1) Owner rules
- Supplied DWG/PDF = read-only source. Build new files/folders; never write into another chat's folder.
- "never change other things when told something to change ... rest lock them until told always" (one change = only that; tie sizes to fixed numbers, not to a value another edit moves).
- Finished sheets get locked: Kuch Bhi master bedroom P2-5/P2-6/P2-7 = FINAL (clean_elev/FINAL_master_bedroom_2026-12-14, read-only). Do not resend.
- Clean, minimal, professional; Art Deco theme for Kuch Bhi interiors; no invented extra measurements ("extra unknown measurements").
- Dimensions in feet-inches, rounded to whole inches; every shutter 1'-3".
- RCC beam/column/slab = light grey solid fill with closed outline (hand-drawn triangle hatch rejected). Walls = brick hatch ANSI31 + outline. Window glass blue. Font Arial everywhere.
- Walls 230 ext / 150 int; blocks for every item; curves as true arcs; DWG editable; doors swing inward.
- Furniture sheets: base on a model (bed_model.py), not hardcoded sizes; aim >=9.5/10 independent score; never claim a score not measured.
- Bed look = seamless upholstered box like the owner photo: no beading, grooves, skirt, gaps.

## 2) Values / standards
- Kuch Bhi: FFL 0, F.C. +10'-0", soffit +12'-0", slab top +12'-6". Pelmet 2'-0" (8'-0" to 10'-0"). Window 10'-1" wide, 1'-0" clear each side, sill 1'-6" (3'-0" assumed on P2-6/7), head 7'-6".
- Plot 1:25 on A2 for P2 elevations; originals are 1:50 A0/A1.
- cadkit: ISO 128 line hierarchy; ISO 3098 text (2.5 notes, min 1.8).

## 3) Code map
- cadkit: A:\AUTO CAD\cadkit (venv Scripts\python). Run `python -m cadkit.build <gen.py>`; audit `python -m cadkit.audit <dxf>`.
- Furniture: A:\AUTO CAD\projects\furniture_working_drawings (bed_model.py, fwd_common.py, fwd_lint.py, build.sh). Run `sh build.sh 01_bed/FWD-01A`; build.sh uses a mkdir lock, so builds run one at a time.
- Kuch Bhi elevations: A:\AUTO CAD\projects\kuch_bhi_plan\clean_elev (clean_elev.py = P2-5; clean_gen.py = other sheets, `python -I clean_gen.py P2-6 P2-7`; plotted via AutoCAD; output in out\).

## 4) Traps
- Parallel builds overwrote each other's PDFs/PNGs (Core Console plot shares temp files): serialize builds.
- Details at 1:2 broke QC: revert to 1:3.
- Editing a shared helper (bed_draw.py) leaves other sheets stale/broken (AttributeError BEAD_H after constants removed): rebuild every sheet after a helper change.
- A size tied to bay width widened the curtain when the bed shifted: use fixed numbers.
- AR-CONC hatch reads sparse on a 6" strip; owner rejected hand-drawn and sparse hatch: use solid light grey.
- Generators ran on sheets the owner had not settled (SEC-A resent the finished bedroom): check the locked list first.

## 5) QC / review
- QC 10 + audit [0,0] + leader check only means no overlaps; independent score stayed 6-7/10 until cross-sheet consistency was fixed (model-driven numbers, dimension chains closing, no hidden-line show-through).
- Auto-generated dimension chains and invented items (sofa, sconces) must go or be labelled "Proposal".
- Check against the owner's own sections/elevations before drawing; render-only checks missed errors.

## 6) One-pass recipe
1. Read owner sources and the locked list. 2. List what must not change. 3. Keep every size in one model file. 4. Generate with cadkit, one build at a time. 5. Plot via AutoCAD and view PNG crops. 6. Run QC, audit, lint. 7. Independent review; fix; report an honest score. 8. Lock finished sheets read-only with a copy of the scripts.

### rishicad-sheet-pipeline/references/LEARNINGS_coordinator_set.md
# Coordinator learnings: VANA Plan 3 sheet set (R185), 17–18 Dec 2026

## Owner rules for a drawing set, in the order they came; all still in force

1. **Technically correct first.** Aurelia method = the look and level of detail of the owner's Aurelia PDF. It is not an excuse to skip engineering.
2. **Save tokens, work fast.** No reviewer rounds unless asked. One build per sheet. Edit only the affected sheets.
3. **Heights:**
   - Slab soffit 25'-0" AFFL.
   - GRG false ceiling 3 ft below the slab at the border and 1 ft below near the tree, i.e. +22'-0" / +24'-0" AFFL.
   - Cove: 4'-6" W x 2'-0" D, underside +8'-0".
4. **Pods:** rim 7'-6" and crown 8'-0" above each pod floor. Add the note "verify 7'-6" vs NBC Part 3 (authority)".
5. **HVAC:**
   - Supply air from the GRG edge.
   - 3–4 VRV units, each nearest its indoor units; VRV-1 and VRV-2 on the WC roofs.
   - A separate DB for the kitchen and for the restaurant (KDB / LDB).
6. **Lighting:**
   - Downlights in rows/rhythm, no dark spots.
   - Pod light in 3 layers.
   - Booth downlights.
   - Pendants only over pod tables; hall and booth tables get cordless table lamps.
7. **A 6'-0" human figure in every section, elevation and isometric.** Since 18 Dec: the owner's `casual_people.dwg` figures, solid-filled (`sheetlib.human`).
8. **One drawing per page.** Less write-up. Legends show only the symbols used. Give the combined PDF and the combined DWG of each set.
9. **Plans fill the page.** Delete matrices, schematics and notes the owner marks. Clearances must be real (aisle 10"+ between tables was not enough; furniture sheets were re-planned).
10. **Portfolio = the inner drawing area only.** No border, page number or lines (vector cropbox in `combine.py`).
11. **No title column on any sheet.** No project, scale, notes, revisions or number. Border only, layout centred.
12. **Readable without zoom:**
    - Text at least 2.5 mm on the plot.
    - Whole-site plans at 1:60. The largest scale that fits A1 after the title column was removed: 1:50 = 830 mm, which does not fit the 811 mm width.
    - Legends 2.5–3 mm with swatches of at least 8x5 mm.
13. **Page-by-page approval.** Send batches of JPGs. The owner says OK or fix per page.
14. **Edit, don't rebuild.** Rebuild only the sheets a change touches. A full rebuild only when the change is in shared code (frame, figures, minimum text).
15. **Never decide owner items.** Mark them OWNER OPEN.
    - Open now: D15 width, bridge/gate width, pond barrier, step-free route, 99 vs 100 covers, north arrow, receiving aisle 2'-9", combi oven, DALI vs MCB, roof slab check, WC roof under VRV, 7'-6" headroom with the authority.

## Pipeline (plan3_sheets)

- **Python:** `A:/AUTO CAD/cadkit/.venv/Scripts/python.exe`.
- **Build:** `run.py <keys>` builds sheets.
  - Keys come from `sheets.py`, `sheets_b`, `sheets_c`, `sheets_d`, `sheets_e`, `sheets_f`, and `sheets_g1`–`g5` (auto-imported).
- **QC:** `<code>/<code>_<TITLE>_QC.json`, read `['qc']['score_technical']`.
- **Shared library: `sheetlib.py`.**
  - `configure(scale)` supports 100 and 75. 1:60 placement is a local wrapper: `K.S, K.X0, K.Y0 = 60, 394, -33417` (VP3-06).
  - `sheet()` calls `_frame_clean`: border only, frame at `X0 - TB_SHIFT*S`, `TB_SHIFT = 41`.
  - `t`, `table` and `para` enforce `MIN_TXT = 2.5`.
  - `human(d, x, y, k, label)` cycles 8 owner figures from `A:/AUTO CAD/blocks/library/people/casual_people.dxf` (`PEOPLE_PICK`), scaled to 1829 mm, with a solid hatch under the line detail.
  - `finish()` moves the figure inserts last (draw order), saves, runs `pipeline.finish` (QC, AutoCAD audit, DWG, true-scale PDF, crops) and tints the PDF cream.
- **Sections:** read-only sources are `plan3_sections_R185/A20x_*.py`. The g-files exec that code with the owner constants patched in-process, and never write to the source folder.
- **`combine.py`:**
  - Auto order of `VP3-xx` folders. `SUPERSEDED = {VP3-05B, VP3-11A}`.
  - The FWD sheets (`furniture_wd/FWD-Vxx`) are appended.
  - Writes the set PDF, the per-sheet JPGs (`VANA_PORTFOLIO/plan3_sheets_R185`) and the portfolio PDF cropped to the inner area.
- **`combine_dwg.py`:**
  - Merges all sheet DXFs into one DWG with one layout per sheet plus ALL-SHEETS, about 9 min.
  - Renames clashing linetypes, layers, blocks and **dimstyles** per sheet.
  - The dimstyle fix (18 Dec): a dimstyle named KIT at 1:75 overwrote the 1:15 furniture dims, so the dims came out 5x too big.

## Traps that cost hours

- **Locked DWG builds hang.** A ghost accoreconsole holding a DWG makes `finish()` retry forever. Rename the output title, or kill only your own processes.
- **Parallel builds.** Several `run.py` processes can run in parallel; the per-process `.scr` in `cadkit.output._run` allows it. Five groups rebuilt 43 sheets in about 15 min.
- **Messaging.** `message` must use the exact agent list name `"Title [ref]"`. `local_` ids fail from this session. A session that "holds messages for approval" never acts on them.
- **Shared files.** `sheets_b`, `sheets_c` and `sheets_d` are edited by several chats at once. Use small exact edits only, re-read before each edit, and never rewrite a whole file.
- **Combine runs too early.** If combine runs before a chat finishes, it picks up old PDFs. Compare file mtimes and re-run combine.
- **Large files.** file send has a 30 MB limit for phone/web. The combined DWG is 65 MB, so send per-sheet DWG zips of 27 MB or less.
- **Scale limits.** The whole site (about 41.5 x 24.6 m plan box) fits A1 only up to 1:60. Owner's open choice: A0 at 1:50.
- **QC is not a design score.** Always look at the plotted preview. Zero-length lines and duplicate entities from the R185 import cost 0.1–0.4 but do not show.

## One-pass recipe for a new restaurant / interior set

1. Freeze the plan DXF (`make_rNNN.py`), the rooms JSON and the owner values (heights, levels, covers) in one constants block.
2. Sheet list: area, dims, kitchen enlarged, zoning, levels, FOH/BOH, adjacency, flows, furniture, furniture schedule, flooring and details, RCP and details, lighting and lux, electrical, raceway, schedules, plumbing and wet areas, sections (one per page), isometric, fire/exit, HVAC, kitchen equipment, pond/water, service workflow, furniture working drawings.
3. Start every sheet from `sheetlib.sheet(...)` (border only, 2.5 mm minimum text, owner figures). Plans at 1:60 on A1. Details at the largest standard scale that fits.
4. Split the sheets across parallel chats by generator file, with one brief per round in the notes folder. Each chat does one build per sheet and reports QC on one line.
5. Run `combine.py`, then `combine_dwg.py`. Send batches for owner approval.


## SKILL: rishicad-sketchup-3d

# rishicad-sketchup-3d

Source-of-truth report (read-only research, all paths and facts): `references/HEMMERLE_LANDSCAPE_SOURCES.md`.
Scope: Hemmerle exhibition (`A:\SKETCHUP\Hemmerle_Exhibition\`), landscape (`A:\SKETCHUP\projects\aurelia_garden\`, `infinity_pool_terrace\`, `A:\SKETCHUP\garden_dl\`). VANA SketchUp notes are in `rishicad-vana`.

## Owner rules (apply to every model)
- Read first: zone-by-zone spec with sizes from known objects, before any geometry. Check what is absent as well as present (analyse-image-first).
- Every element real: real scanned materials from the texture library (Poly Haven CC0 under `ArchitectAI Models/_materials/polyhaven`), folds in geometry, cloth on curved or creased meshes via `Procedural::Furniture.lay_cloth!`. Each material checked in SketchUp, V-Ray and Blender.
- No placeholder blocks as furniture. Each item needs a real generator. A wrong-sized or flawed model is rebuilt and used, not discarded.
- Never project or paste the photo onto geometry. Photo is for measuring and comparing only.
- Exact same standing order: same objects, positions and framing as the owner's reference; only materials and light may change. AI photoreal images drifted from geometry on 2026-12-15 (rock layout, pond shape, ground cover changed): reject any image that changes geometry.
- Exhibition circulation: every circulation path 72 in (6'-0") clear. Fix a short aisle by growing the room, never by deleting elements (deleting a vitrine ring was rejected).
- Exhibition room v15: 45'-0" x 72'-0", ceiling 10'-0" (owner plan 922d2d8f).
- Infinity pool: pool 9'-0" x 52'-0" x 4'-0" deep; deck 17'-0"; terrace 29'-4" x 56'-8"; three open pool sides with catch gutters and 1100 mm frameless glass; vertical garden only at the near end. SketchUp match gate 9.5.
- Aurelia garden: north wall 15'-0", door 8'-0" above floor, CEO window head on 8'-0" line, sill 1'-6" (owner confirmed 2026-12-08). East wall 15'-0" ASSUMED. Garden 45'-3" x 29'-5" clear. One dark Kota stone; path slabs 4'-6" x 2'-6" with 4 in planted joints; lawn dwarf mondo; 2700 K; no bollards. Approved exterior: pass 9.
- Aurelia plants missing from free sources (checked 2026-12-08): areca, rhapis, plumeria, heliconia, philodendron, alocasia, iris, water lily. Never substitute silently.
- Downloads: approved to `A:\` only; no sign-in, EULA or paid items. Source order for assets: Chaos Cosmos, then FurniMesh, then 3D Warehouse; materials Architextures or AmbientCG (CC0); identic.ai last.
- Default renderer is ARCHITECT AI Render (Cycles). V-Ray and Blender were used for Hemmerle; prove quality with images.

## Hemmerle method (v15 pattern)
- Module with a constants block: output and library paths; room and ring radii; vitrine arcs; PLINTHS, SCREENS, DESK, CRAFT; `MIN_AISLE = 72.0`; `TAGS` (Facade, Wall Left, Wall Right, Wall Back, Rooms, Floor, Lattice, Lattice Right, Vitrines, Plinths, Central, Furniture, Ceiling, Lighting, Planters, Graphics).
- Units inches. Origin front-left outer corner; X across, Y deep, entry on Y=0.
- `run(done)`: clears entities and pages, creates tags, one `start_operation`. Each step through `stage(name)` logs ok or FAILED and continues. Order: materials, components, shell, lattices, vitrines, plinths, central, furniture, rooms, planters, graphics, category headers, layers, lighting, ceiling, hero pieces, commit, then views, closeups, lighting plan, scene data, slab probe.
- Helpers: `grp(name, tag, parent)` names group and sets layer; `place(d, x, y, z, tag, rot)` instances a definition with transform; `defn` builds a definition and softens curves; `hood_box` and `hood_ring` build glass as 0.4 in walls.
- Every run clears and rebuilds; each version gets a new file name; earlier .skp kept (for example `_pre_vrayfix`).
- Launch: a runner script calls `UI.start_timer(8)`, loads the build, runs it, writes errors to JSON with no dialog; launch hidden through run_wait.ps1.
- Result JSON checks: `aisles_between_visitor_elements` (minimum shown 72.5 in), `back_room_clearances` (need 36 in), `rings`. The `rings` ok:false is a CONFIRMED check bug (only the pierce == 1 clause fails; rings are concentric, 0 crossings expected). Compliance row is hard-coded PASS (hemmerle_build_v15.rb:3495).
- Cameras: interior 24 mm lens, vertical FOV at most 53 deg; detail 85 mm macro at 16 deg.
- Trap: headers are copy-pasted and stale (v15 header says v14; build_result_v15.json says "v10"). Trust the code.

## Render settings
- V-Ray (Hemmerle v15): lights come from the model; `/SettingsCamera` auto_exposure = 1; spot colour temperature 2900 K; render with interior false so saved camera and exposure apply; proof 1600 x 900; denoiser on; progressive threshold 0.004. Sun off on the renderer only, never disable /SunLight in the model (freezes SketchUp).
- Save VFB with `apply_color_corrections: true` (plain save_vfb_image gives linear, washed output).
- V-Ray exporter ignores SketchUp tint for textures: colour-tinted textures must be written with their tint (fixed in v12).
- Blender Cycles (Hemmerle): 240 samples, 1600 x 900; spots 4.5x watts for beams of 16 deg or less at 3500 K; 12 deg jewel beams.
- Aurelia Cycles (GPU OptiX): 2560 px, 512 spp, AgX Medium High Contrast, warm late-afternoon sun from SSW 38 deg, 2700 K.
- Enscape: cannot run headless; glowing materials (LED, Cove, glow, sign, exit) get emissive strength (400 general, 800 signs, 150 exit and biometric). Data written as spot, point or rectangle with lumens. Data written but not rendered (Enscape needs its window and licence).
- Infinity: photo viewpoint, 24 mm, eye 1.6 m, soffit downlights 3000 K. No render yet.

## Traps
- Disabling /SunLight in model freezes SketchUp.
- Ruby: no apostrophes inside single-quoted strings; ship only after the load check (`never-ship-unloadable-extension`).
- Copy the model to a new name each run; a killed SketchUp leaves a lock.
- `skp_verify_v9.json` faces 0 is a CONFIRMED counter bug: the script counts top-level faces only (top level holds 16 groups; build reports 457,041 faces).
- Sliver faces: 778 faces skipped in v5, all invisible (Aurelia PLAN pass 5).
- Reviewers misread the pond as having two walls and 4'-6" as weir width: brief them with context. An anchored reviewer stalls at the same score: use a fresh reviewer.
- Rhapis clump and T2 trunk blocked the door view (Aurelia pass 3).
- Infinity review rounds cost about 1.6M tokens each: remaining blockers are engineer and owner items.

## Recipe for a new model
1. Inputs: owner plan or DWG, elevations, target photo or approved render, owner dimensions. Mark assumed values ASSUMED.
2. Read first: zone-by-zone spec with sizes; list what is absent.
3. Constants block (inches for Hemmerle style; mm with SW origin for garden style): room, ceiling, levels, MIN_AISLE 72 in, ring radii.
4. Build order with `stage` wrap: materials, definitions, shell, fixed elements, furniture, rooms, graphics, lighting, ceiling, hero pieces, commit, views.
5. Tags and names: one tag per element group; name every group; never overwrite an earlier .skp.
6. Verify: aisle table 72 in or more; rings and clearances ok; six orbit views for jewels and falls; per-part IoU at least 0.85 at the photo camera; photo score gate at least 9 (target 9.5) via `tools\photo_match\score.py`; render compared with the photo from the same viewpoint line by line; fresh reviewer.
7. Render: V-Ray with colour correction and auto exposure; Cycles 240-512 spp; Enscape data as an extra (not rendered).
8. Outputs: `Name_vN.skp` with .skb; `build_result_vN.json` with per-check ok flags; render PNGs; light-scene JSON; log; short notes file.

### rishicad-sketchup-3d/references/HEMMERLE_LANDSCAPE_SOURCES.md
# Source report: Hemmerle and landscape SketchUp work (read-only research, 2026-12-18)

Paths are the owner's source files. Nothing in them was edited.

## Hemmerle version history (`A:\SKETCHUP\Hemmerle_Exhibition\hemmerle_build_vN.rb`)
- v1: one-run generator, 25 ft x 40 ft x 10 ft, inches, origin front-left outer corner, entry on Y=0.
- v2: owner rule every circulation path 72 in clear. Later rejected: it deleted a vitrine ring and reshaped the centre.
- v3: owner plan 3e351680 and elevations 7118b2fa reproduced as drawn; room enlarged so every gap is at least 72 in.
- v4: plan lattice restored; lit cases.
- v5: richer collection; cut gems; risers; engraved plaques.
- v6: set stones; left-wall heritage; free plinths and screens; darker palette.
- v7: owner plan 922d2d8f: security locker room, VIP pantry-bar lounge, ellipse craft table, aimed lighting.
- v8: jewellery display scale, contrast and light.
- v9: fixes from a Gemini review scoring 4.2/10 (slender mounts, claw-set gems, glare strips).
- v10: fixes from a Gemini review scoring 4.6/10 (dark velvet, seamless malachite, smoked walnut).
- v11: LIGHTS layer; lighting-plan sheet; scene data for Blender and V-Ray (`hemmerle_vray_v11.rb`).
- v12: cones (`hemmerle_v12_cones.rb`). V-Ray fix: colour-tinted textures written with tint (the drum rendered cream marble in v11). LED strips and coves become self-illuminated V-Ray materials with GI.
- v13: same material and glow fixes as v12 (header copied; other changes ASSUMED).
- v14: best-effort Enscape data (`hemmerle_enscape_v14.rb`); V-Ray lights saved in the model.
- v15: room 45 ft x 72 ft, ceiling 10 ft (W=540, D=864, CH=120 in, line 17). V-Ray lights saved as components on two tags; V-Ray camera auto exposure on; the ARCHITECT AI render hook stands down on this model; baked textures via `textures_v15/index.json`.
- Trap: headers are copy-pasted and stale (v15 header says v14; v15 Enscape header repeats v14; `build_result_v15.json` says "v10"). Trust code. Many .skb backups are 0 bytes; only v12, v14 and v15 have content.

## Hemmerle build method (v15)
- Module `HemmerleV15` (line 8). Constants lines 11-52: output and library paths; room and ring radii; INNER/OUTER vitrine arcs; PLINTHS; SCREENS; DESK; CRAFT; MIN_AISLE = 72.0; TAGS (16 layers).
- Units inches; origin front-left outer corner; X across, Y deep, entry Y=0.
- `run(done)` (line 1228): erase entities and pages; create tags; one start_operation. Each step through `stage(name)` (line 59) logs ok or FAILED and continues. Order: materials, components, shell, lattices, vitrines, plinths, central, furniture, rooms, planters, graphics, category headers, luxury and v6 to v15 layers, lighting, ceiling, hero jewellery, commit, look, views, closeups, lighting plan, LIGHTS view, scene data, slab probe. Writes `Hemmerle_Exhibition_v15.skp` and result JSON.
- Helpers: `grp(name, tag, parent)` (line 254); `place(d, x, y, z, tag, rot)` (line 279); `defn` (line 266); `hood_box` and `hood_ring` (lines 299-318) build glass as 0.4 in walls.
- Re-run clears and rebuilds; new file name per version; earlier .skp kept.
- Launch: `hemmerle_run_v15.rb` calls `UI.start_timer(8)`, loads and runs the build, writes errors to JSON with no dialog; launched hidden via `run_wait.ps1`.
- Result checks: `aisles_between_visitor_elements` (minimum shown 72.5 in), `back_room_clearances` (need 36 in), `rings`. One ring check is `ok: false` (tube ring clearance, about line 2201), unexplained: open.
- Cameras: interior 24 mm, vertical FOV at most 53 deg (`shoot`, line 749); details 85 mm macro at 16 deg (line 756).

## Render settings
- V-Ray: lights from the model; `/SettingsCamera` auto_exposure = 1 (`hemmerle_vray_lights_v15.rb` about line 213); spot SPOT_K = 2900 (build_v15 line 2827); interior false so saved camera and exposure apply (`hemmerle_vray_proof_v15.rb` line 37); proof 1600 x 900, about 12 min; denoiser on, progressive_threshold 0.004 (`hemmerle_vray_fix_v15.rb` line 90). Sun switched off on the renderer only, because disabling /SunLight in the model freezes SketchUp.
- Blender Cycles (`hemmerle_render_v10.rb`): 240 samples, 1600 x 900, view "Standard", per-view exposure; spots 4.5x watts for beams of 16 deg or less, 3500 K; 12 deg beams on jewels (lines 51-61).
- Enscape (`hemmerle_enscape_v15.rb`, `ENSCAPE_LIGHTS_v15_steps.txt`): CONFIRMED data written (18 rectangle, 18 spot, 2 omni lights; 5 self-illuminated materials) but NOT rendered; the steps say Enscape needs its window and licence. Glow materials (LED, Cove, glow, Sign Gold, Exit, Biometric, lamp shade): emissive 400 general, 800 signs, 150 exit and biometric. Light data: spot, point or rectangle with luminosity from lumens. Manual fallback: spot 16 deg about 2,000 cd; downlights 400-800 lm.
- Aurelia (`projects\aurelia_garden\PLAN.md`, `scene\build_scene.py`): Blender Cycles GPU (OptiX); 2560 px; 512 spp; AgX Medium High Contrast; warm late-afternoon sun SSW 38 deg; day and dusk cameras; 2700 K.
- Infinity (`projects\infinity_pool_terrace\PLAN.md`): photo viewpoint, 24 mm, eye 1.6 m, soffit downlights 3000 K. No render yet.
- Owner memory: default renderer ARCHITECT AI Render (Cycles) (`memory\built-in-renderer.md`).

## Materials and assets
- Real scanned materials only; cloth from the texture library via `finish(..., set:)`, tinted to photo; folds in geometry; cloth on curved or creased mesh via `Procedural::Furniture.lay_cloth!`; checked in SketchUp, V-Ray, Blender (`memory\real-materials-every-renderer.md`).
- Hemmerle material library: `ArchitectAI Models/_materials/polyhaven` (Poly Haven, CC0) with baked tints (build_v15 lines 13-14).
- Library models: `Documents\ArchitectAI Models\<kind>\` (`memory\model-library.md`). Wrong-sized or flawed models rebuilt and used (`memory\fix-not-discard-models.md`).
- Source order: Chaos Cosmos, FurniMesh, 3D Warehouse; materials Architextures or AmbientCG (CC0); identic.ai last (`memory\asset-sources.md`). Owner 2026-11-17: Enscape, V-Ray and Cosmos libraries may be used without asking; never sign in or accept EULAs for the owner.
- Forbidden: placeholder blocks as furniture (`memory\no-placeholder-blocks.md`); photo projected onto geometry (`memory\match-photo-100-percent.md`).
- Aurelia plants missing from free sources (checked 2026-12-08): areca, rhapis, plumeria, heliconia, philodendron, alocasia, iris, water lily. Never substitute silently (`projects\aurelia_garden\PLAN.md`).
- `garden_dl\`: Wikimedia Commons reference images; licences in `garden_dl\options\credits.txt` (CC0, CC BY, CC BY-SA). Attribution required if used.

## Landscape method
Aurelia garden (`projects\aurelia_garden\PLAN.md`, `garden_geom.json`, LG-02 rev P9):
- Units mm; origin garden inner SW corner; x east, y north, z up from garden FGL. Garden 45'-3" x 29'-5" clear (13787 x 8966 mm).
- Owner-confirmed 2026-12-08 (`_meta.north_facade_owner_confirmed`): north wall 15'-0"; door 8'-0" above its floor; CEO window head on 8'-0" line; sill 1'-6". Landing FFL +152 mm; pond water -75 mm; pond depth 457 mm; rock top 1676 mm; main fall lips 1372/965/533/203 mm.
- East screening wall 15'-0": ASSUMED.
- Pipeline: CAD in `A:\AUTO CAD\projects\aurelia_garden\` (cadkit) -> `garden_geom.json` -> `scene\build_scene.py` (Blender) -> `skp\build_aurelia_skp.rb` via run_wait -> `Aurelia_Garden_vN.skp`. Approved exterior: pass 9 (`memory\aurelia-garden-lg01.md`, 2026-12-10).
- SketchUp groups in v9: BUILDING, CEO_OFFICE, BEDS, LIGHTS, KOTA, FEATURE_PLANTS, WALLS, LAWN, WATER, ROCKS, SOIL, V1, PLANTS, PEBBLES, PLANT_POINTS (`skp_verify.json`).
- Photoreal AI audit 2026-12-15 (`AI_ultrareal_2026-12-15\audit_2026-12-15.md`): hero, fall, bench, top and door views failed; geometry changed. Rule: same objects, positions and framing.

Infinity pool terrace (`projects\infinity_pool_terrace\PLAN.md`): sizes per the owner (2026-11-22): pool 9'-0" x 52'-0" x 4'-0" deep; deck 17'-0"; terrace 29'-4" x 56'-8". Three open sides with catch gutters and 1100 mm frameless glass. Vertical garden at near end only. Score gate 9.5.

## Traps and fixes
- Stale headers and result labels (above).
- Plain save_vfb_image writes linear output: use apply_color_corrections true (`memory\vray-ruby-api.md`, commit 671c324).
- Disabling /SunLight freezes SketchUp.
- V-Ray exporter ignored SketchUp tint: fixed in v12.
- Aisle fix by deleting elements rejected: grow the room (`memory\exhibition-aisles-6ft.md`).
- `skp_verify_v9.json` faces 0 while groups exist: settled, not a model fault. The verify script (aurelia_garden `skp/verify_aurelia_skp.rb`, line 7) counts Faces only in top-level `m.entities`; all geometry sits inside groups and component definitions. Count faces recursively to check geometry.
- Anchored reviewer stalls at one score: use a fresh reviewer (`memory\aurelia-garden-lg01.md`).
- Sliver faces: 778 invisible faces skipped in v5 (PLAN.md pass 5).
- Ruby apostrophe inside single quotes; ship only after load check (`memory\never-ship-unloadable-extension.md`).
- Copy the model to a new name each SketchUp launch; killed SketchUp leaves a lock (`memory\photo-match-method.md`).

## One-pass recipe (summary)
Inputs and assumptions marked; read first (`memory\analyse-image-first.md`); constants block; stage-wrapped build order; tags and names; verify (aisles 72 in, clearances ok, six orbit views, IoU at least 0.85, photo score at least 9 target 9.5 via `tools\photo_match\score.py`, fresh reviewer); render (V-Ray or Cycles with colour correction); outputs (named .skp with .skb, build_result JSON with ok flags, PNGs, light JSON, log, notes).

## Source files used
- `A:\SKETCHUP\Hemmerle_Exhibition\hemmerle_build_v1.rb` .. `v15.rb` (headers; v15 lines 8-67, 226-320, 1228-1270); `hemmerle_run_v15.rb`; `hemmerle_enscape_v14.rb`, `v15.rb`; `hemmerle_vray_lights_v15.rb`, `proof_v15.rb`, `fix_v15.rb`, `hemmerle_vray_v12.rb`, `v11.rb`; `hemmerle_render_v10.rb`; `ENSCAPE_LIGHTS_v14/v15_steps.txt`; `build_result_v15.json`, `v15_vray_result.json`, `v15_enscape_result.json`, `hemmerle_v15_log.txt`.
- `A:\SKETCHUP\projects\aurelia_garden\PLAN.md`, `garden_geom.json`, `skp_verify.json`, `AI_ultrareal_2026-12-15\audit_2026-12-15.md`.
- `A:\SKETCHUP\projects\infinity_pool_terrace\PLAN.md`; `A:\SKETCHUP\garden_dl\options\credits.txt`.
- Owner memory: exhibition-aisles-6ft, infinity-pool-terrace-project, aurelia-garden-lg01, photo-match-method, real-materials-every-renderer, built-in-renderer, model-library, asset-sources, vray-ruby-api, match-photo-100-percent, analyse-image-first, exact-same-standing-order, never-ship-unloadable-extension.
- Not read in full: Hemmerle `scene_v15\`, `jewels_v15\`, `textures_v15`; Aurelia `scene\build_scene.py` and `ref\`.


## SKILL: rishicad-vana

# rishicad-vana

Project folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`. Plan source: `VANA_PLAN3_v3_CAD_R185.dxf` (read-only; built by make_r185.py from R184). Portfolio: `Videos\raw & rested\VANA_PORTFOLIO\`. Plan 3 SketchUp: `A:\SKETCHUP\projects\vana_plan3\`.

## Frozen (never change)
- Walls, doors, windows, levels, structure. R184 and R185 DXF read-only. Code failures needing a plan change are drawn as FAIL* with the cure in a table; the cure is not drawn.
- Covers reference: 99 (VP3-05). Owner minimum 100: OWNER OPEN.

## Owner-open items (one line each, never decide)
D15 width (1000 vs 2000 needed); bridge 3'-0" and gardener gate D17 2'-11" (vs 1000); pond barrier; pond depth (3'-3" on VP3-02/06 vs 2'-0" on VP3-14); step-free route to pods; 99 vs 100 covers; north arrow; hood height; pod headroom 7'-6" vs NBC Part 3 (authority); D11 trolley ramp and shared pass lobby (health authority); DALI scenes vs MCB-only control; fire pump feeder; combi oven and K14-K04 aisle 2'-9"; receiving aisle 2'-9".

## Owner values (source of truth)
- Pod map (final): P1->1, P6->2, P2->3, P3->4, P5->5, P4->6. Set by isometric; applied to plan, VP3 sheets and sections.
- Heights: slab soffit 25'-0" AFFL; GRG +22'-0" walls, +24'-0" tree; cove underside +8'-0", top +10'-0" (4'-6" W x 2'-0" D); pod canopy rim 7'-6", crown 8'-0" above pod floor; hood underside +6'-6"; pond 2'-0" deep (bed -0'-9", water +1'-3", coping 150 x 50 limestone, top +1'-6").
- Levels: foyer +/-0; hall, bar, WCs, BOH +0'-6"; walkway +1'-0"; P1/P2 +1'-6"; P3, bridge, decks +2'-0"; P4-P6 +2'-6"; road -1'-6".
- Brief and size: The brief started at 5,760 sq ft; the owner enlarged it; R185 governs.
- Table A (R185, computed in sheets.py from rooms.json, checked 18 Dec): envelope 8,365 sq ft (777.1 m2); gross BUA 7,823 (726.7 m2); net 7,492; walls + columns 331; open garden 542 (outside the curtain wall, not built-up). Covers 99 (owner minimum 100 is OWNER OPEN).
- Zones (sq ft, R185): dining hall 1,048; pods 680 (6 x about 113); bar, lounge, foyer and cloak 1,127; pond, island and bridge 1,013; guest WC 287; kitchen + BOH 1,536 (19.6% of gross, below the brief's 20-27% band: OWNER OPEN); walkway, decks and planting 1,800. Sum with walls and garden reconciles to gross and envelope. Full detail: `references/VANA_PLAN_DESIGN.md`.
- Materials: micro-concrete with PU throughout; bar engineered oak; decks and bridge FSC teak 140 x 21; pond bed pebble in resin; slip R12 BOH, R11 WCs, PTV 36 FOH.
- Palette: muted portfolio (sage/olive, bronze, sand, limestone, timber, water-grey, charcoal). No bright red, blue or purple fills. Plumbing colours are the only accents.
- Renumbering and naming: pods P1..P6 as above; doors D01 staff, D02 garbage, D03 only guest entry, D04 wash-up to garbage, D05 goods 5'-0" double, D07/D08/D16 stores, D11 pass lobby pair 2 x 2'-3" (west leaf OUT, east leaf IN), D12/D13 staff change, D15 garden exit, D20 guest WC, D21 3'-0" slider kitchen to bar.
- Fire: occupancy Group D-4; design load 176 (FOH 161 + BOH 15); interim hall cap 45 persons (166); assembly points AP-1 122, AP-2 54.

## Sheet list and status (R185 sheet set)
| Sheet | Content | Owner skill |
|---|---|---|
| VP3-01 | Area distribution, Table A, envelope bar | plans-area-zoning |
| VP3-02, 02A | Dimensions, doors, schedule; kitchen 1:35 | plans-area-zoning |
| VP3-03, 03A, 03B | Zoning, level zoning, FOH/BOH | plans-area-zoning |
| VP3-04, 04A | Adjacency bubbles; operational flows | plans-area-zoning |
| VP3-05, 05A | Furniture and seating; parts | furniture-flooring |
| VP3-06, 06A | Flooring and finish details | furniture-flooring |
| FWD-V01..V06 | Furniture working drawings (pod, booth, host, server) | furniture-flooring |
| VP3-07, 07A | RCP and ceiling details | rcp-lighting-electrical |
| VP3-08, 08A | Lighting and looping | rcp-lighting-electrical |
| VP3-09, 09B, 09A | DB looping, DB schedule, raceway | rcp-lighting-electrical |
| VP3-10, 10A | Plumbing and nahani detail | plumbing-water |
| VP3-11A..11P | Section pages (A-201, A-202, A-203, A-204 walk, A-205 iso) | sections-iso |
| VP3-12 | Fire and exit plan | fire-life-safety |
| VP3-13, 13A, 13B | HVAC, kitchen plan, equipment | hvac-kitchen |
| VP3-14, 14A | Pond plan and sections | plumbing-water |
| VP3-15, 15A | Service workflow and key plan | service-workflow |
Superseded (do not combine): VP3-05B, VP3-11A (set in combine.py SUPERSEDED). Note: VP3-11A is the level source for 05/07 values.

## Build and combine
- Python: `A:/AUTO CAD/cadkit/.venv/Scripts/python.exe`. Build: `run.py <keys>` from plan3_sheets; keys from sheets.py, sheets_b..f, sheets_g1..g5.
- Combine: `combine.py` (set PDF, JPGs, portfolio PDF) then `combine_dwg.py` (one DWG, about 9 min; send per-sheet zips of 27 MB or less).
- Each build takes 1-10 min; one plot at a time; private TEMP dir per parallel build (max 2).

## SketchUp VANA model (`A:\SKETCHUP\projects\vana_plan3\`)
- Owner: vault = curved dense walnut fans; picture's warm mood first; single storey; bridge, boardwalk and ramp are step-free timber slopes over water; dark = cut only (concept v2 ribbed plaster vaults).
- Pipeline and lessons: see `references/LEARNINGS_sketchup_3d_model.md` (VANA SketchUp model learnings, the only VANA SketchUp source). Do not use the Hemmerle or landscape method for the VANA model except the general rules in `rishicad-sketchup-3d`.

## Portfolio
- A3 portfolio pipeline and Canva split: `rishicad-portfolio`. Section pages and drawing-page history: `rishicad-sections-iso`.

## Recipe for any VANA change
1. Check the frozen list and owner-open list; if the change touches a frozen item, stop and ask.
2. Find the sheet in the table above; edit only its owner skill's functions (shared files: exact edits).
3. Push the owner value to every sheet that carries it the same day (plan, sections, isometric, services, portfolio).
4. Rebuild only affected sheets; combine; check previews; report one line per sheet with QC and open items.

### rishicad-vana/references/LEARNINGS_sketchup_3d_model.md
# LEARNINGS: VANA Plan 3 hall 3D model (Blender, then SketchUp)

Session: "VANA Plan 3: full ultra-realistic SketchUp model". Project folder: A:/SKETCHUP/projects/vana_newref.
Goal: build the hall to match the owner's reference image ref/owner_ref.png (1672x941), on the structure of plan R185.
Status at time of writing: paused. Waiting on the owner for (a) the interior trumpet column positions and (b) the vault height at the walls (6.0 m or 22'-0").

## 1) Owner rules

- Structure source is R185 only: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\VANA_PLAN3_v3_CAD_R185.dxf` (read-only). Owner: "dont go with 184".
- Owner's numbered order:
  1. Take each column from layer A-COLS (position, count, size) and put a ceiling fan on each one.
  2. Take each window and glazing bay exactly as drawn. "Don't invent or move any."
  3. Take the wall lines, bar curve, pond and oculus from the plan.
  4. Use the reference image only for the look: folds, petals, light, colour.
  5. List any difference between the image and the plan, and ask. "Never change structure."
  6. Three independent judges must score 9/10 or more before export.
- Scope: "JUST BUILD CEILING WINDOWS AND WALLS JUST AND LIGHTING AND ALSO FEELS". No furniture, bar, pods or tree in that task.
- Columns: "DO WHAT IS BEST FOR THE INTERIOS". Round posts: "DO BEST FOR WHICH CEILING AND I NTERIOR LOOKS GOOD".
- Oculus goes over the pond tree.
- Owner's feedback on rounds: "STILL NOT AT ALL SAME", "RUBBBISH", "still same rubbish".
  Root cause: R185 has perimeter columns only, while the image has trumpet columns inside the hall.
- Owner chose "Add 4-5 interior trumpets". Because this changes structure, the owner approves the positions.
  - v1 and v2 were both rejected ("Change positions", "every", "Change again").
- Use the Paperclip repo for the task ("INSTALL AND USE", "patch and use").
- Standing rules:
  - No open flame and no visible LED strip emitters; hidden lights are OK.
  - Never move walls, windows or doors.
  - Never sign in or buy anything. No Higgsfield credits.
  - Don't touch the owner's open Blender; use my own headless Blender.
  - Don't open PNGs in viewer apps.
  - The vana_plan3 originals, plan3_sheets and plan3_sections are read-only for this session.
- Credits to keep: Tree by Node_Art; Grapxly "Velvet Chair"; Line Zero Studio "Modern Leather coffee stool"; the author of "Luxury Modern Couch - Grey".

## 2) Values and standards

- Plan extract: plan_r185.json, in metres (DXF mm x 0.001), made with ezdxf 1.4.5 (`py -I`).
- Hall columns: 14 VANA-COLUMN inserts, 462 mm square.
  - x = 4.47 / 12.0 / 21.63 / 28.75 / 35.5 / 40.0
  - y = -2.18 / -7.69 / -15.26 / -20.7
  - Exclude the 3 VANA-COLUMN-BOH columns (kitchen).
- Round A-COLS posts: 3 at 362 mm diameter, at (36.659,-12.869), (36.659,-14.683) and (37.182,-19.26).
- Tree: TREE = (29.56,-12.18); bbox 27.84-31.29 x -14.10..-10.26.
- Pond: bbox 19.31-29.81 x -20.21..-13.02.
- Bar: A-FURN splines, x 12-21.3, y -7.6..-11.6.
- East curtain wall: ellipse centres (35.5,-7.685) and (35.5,-15.258).
- Heights decided by the drawings coordinator:
  - Roof slab soffit 25'-0".
  - GRG vault +22'-0" at the walls and +24'-0" at the tree, with a sealed glazed rooflight.
  - Cove bulkhead U/S +8'-0", top +10'-0", 4'-6" wide, stopping 1'-6" short of each pod.
  - Pod canopy rim 7'-6" and crown 8'-0" above each pod floor.
  - Pendants only over the 6 pod tables, 2'-6" above the table.
  - Pond 2'-0" deep, 150 mm coping.
  - Owner earlier said "6.0 m at walls". This conflicts with +22'-0" and is still open.
- Model heights now in the code are too high: Z0 3.6, ZMAX 11.5, oculus Z_OC 9.6, OA 4.6, OB 3.6. Clamp them to the decided heights.
- Trumpet bell: zb = z0 + a*ln(1+(r-rn)/c) + b*(r-rn), with a 0.95, c 0.35, b 0.33.
- Bell ribs: 11 teeth on hall columns and 9 on round posts. Rib depth 0.55 / 0.42. Twist alternates; TWM 0.75.
- Petal profile: `saw` uses (1-t)**2.2 for a shingle-petal shape.
- Brass inlay crest curves: radius 0.016, colour (0.85,0.62,0.32).
- Ceiling surface: smooth-min heightfield of all bells. Grid (3.5,41.5,-22.0,-1.0,0.06), clipped to the HALL polygon.
- Oculus: glazed dome on a rim-fitted plane plus 0.35 m rise. Mullions are curves with bevel 0.03. The collar is on the right only: w = 0.35+1.2*side**4.
- Materials:
  - Solid walls: dark (0.035,0.024,0.016), later warm cream.
  - Floor: (0.10,0.095,0.09), roughness 0.10-0.12.
  - World: dusk blue.
- Lights:
  - 6 spots per column at a 55 deg cone; CT_UP 3600 (plan test) / PC_UP 2200 (full scene).
  - 4 hidden AREA washes (VN_P86_WASH 350).
  - Exposure VN_P86_EXP 0.45. Vault is light-linked.
- Comparison camera, in plan coordinates:
  - PC_CX 14.21, PC_CY -14.57
  - PC_LX 29.56, PC_LY -11.45
  - tilt 6, lens 15
- Full scene: plan to scene uses yaw 11.5 deg, with the plan tree mapped onto scene TREE_XY (0.72,15.52).

## 3) Code map

- `scene/ceil_test.py`: base ceiling kit. Contains COLS, saw, fan_pt, build_inlay, collar, glazing dome, mullions and spots.
- `scene/plan_ceil.py`: builds the plan-driven hall.
  - Imports ceil_test as ct.
  - Contains HALL polygon, inside and snap.
  - COLS = 14 + 3 round.
  - build_ceiling clips fans to the hall with bmesh.
  - build_envelope places glazing panes on A-GLAZ runs, mullions, and solid walls elsewhere.
  - Also lights(), camera().
  - Main renders renders/pc_<PC_ROUND>.png.
  - Env knobs: PC_NT, PC_DEP, PC_FOR, PC_UP, PC_DOME, PC_DOME_R.
- `scene/render_pc.sh <n> [VAR=value ...]`: runs headless Blender on plan_ceil.py. Writes renders/pc_<n>.png and the side-by-side renders/pc_cmp_<n>.jpg (model above, reference below).
- `scene/p86_nr_plan.py`: full scene. It:
  - removes the old shell and builds a PLAN_R185 collection;
  - applies the transform through matrix_basis;
  - moves forest trees outside the glazing;
  - with VN_SHELL_ONLY=1 (the default), hides everything that is not plan or forest.
- `scene/p85_nr_ceiling2.py`: earlier ceiling plus the ct_inlay light-link exclusion.
- `scene/p83_nr_ceil_view.py`: VN_CEIL_ONLY now defaults to 0.
- Backups: scene/backup_plan_ceil_v1.py, backup_plan_ceil_r11.py, backup_ceil_test_v1/r12/r16.py.
- Export to SketchUp: skp/export_ceiling.py, then build_ceiling.rb, run via run_wait.ps1.
- Scratchpad tools:
  - trump_plan.py plots trumpet proposals over the plan (edit its NEW dict and output name).
  - ring.py finds clear spots at least 2.19 m from deck, pond, furniture and walls.
  - Free areas exist only west of the tree (22-25, -9..-11.3) and east of it (34-37.6, -7.7..-16.3).
- Paperclip (npm paperclipai v2026.1214.0):
  - Installed at A:/TOOLS/paperclip-npm; data at A:/TOOLS/paperclip-home/data; Node 24 at A:/TOOLS/node24.
  - Company "VANA Studio": 55a7097b-f396-4ccb-97ad-0e015ae496a4.
  - Agent "Ceiling Builder": c033fefc-d8b7-4c95-8641-48deeeac161e. claude_local adapter, sonnet-5-5, effort medium, 60 turns. Currently paused.
  - Issue VAN-1: bfb6e53a-c599-4c68-8cb4-2a4e2fe78816. A comment on the issue triggers an issue-bound run.
  - Brief: PAPERCLIP_CEILING_BRIEF.md.
  - Start the server:
    `PATH="<claude-code bin>:/a/TOOLS/node24:$PATH" /a/TOOLS/paperclip-npm/paperclipai.cmd run --data-dir A:/TOOLS/paperclip-home/data`
    It serves on localhost:3100.

## 4) Traps and fixes

- Blender: matrix_world is stale right after you set ob.location. Use `T @ ob.matrix_basis`. Getting this wrong collapsed the lights and made rounds 61-64 render dark.
- Forest trees landed inside the hall. Relocate any tree inside or near the glazing runs to outside.
- Paperclip, building from source on Windows failed: CRLF patches, tsx missing, migration mismatch. Fix: use `npm install -g paperclipai --prefix A:/TOOLS/paperclip-npm`.
- Paperclip "No config found": run `paperclipai up --data-dir ... --company-name ...` once, then use `run`.
- Paperclip agent test failed:
  - Node 24 can't spawn .cmd without a shell, and the probe path and runtime path didn't match.
  - Fix part 1: patch adapter-claude-local/dist/server/test.js to normalise slashes, case and the .cmd/.exe suffix (backup is test.js.orig).
  - Fix part 2: set command = the native claude.exe and put its folder first on PATH.
- The agent couldn't run env-prefixed Blender commands under allowedTools. Fix: the render_pc.sh wrapper, with VAR=value arguments placed after the round number, plus the allow rule `Bash(bash scene/render_pc.sh:*)`.
- A heartbeat resumed a stale agent session. Fix: reset-session, then comment on the issue.
- Never taskkill all blender.exe. That was denied, and the owner's own Blender is live. Stop only processes you started.

## 5) QC and review lessons

- Judges scored round 60: geometry 6, form 6.5, light 6.
- Paperclip agent self-score at round 12: ceiling 6.5, glazing 5, walls 5.5, lighting 6.5, feel 6.5.
- Rounds 13-16 changed little.
- Tuning lights and materials cannot fix a structural mismatch. The image's interior trumpets are missing from R185, so no amount of tuning reached the look. Raise this before round 1.
- Always compare from the same camera with a side-by-side image (pc_cmp_<n>.jpg), and score each zone with numbers.
- An answer with no detail (for example "Change again") needs a typed reply from the owner. Offer concrete choices, a plan image, or coordinates instead of guessing again.

## 6) One-pass recipe

1. Extract R185 to plan_r185.json with ezdxf (columns, round posts, glazing, walls, tree, pond, furniture). Never edit the DXF.
2. Compare the reference image with the plan before modelling. List the structural differences (interior trumpets, heights) and get the owner's decisions, including trumpet positions, in one message.
3. Set the heights from the coordinator's values: vault walls, vault at the tree, slab, cove, pods.
4. Set COLS in plan_ceil.py: the 14 hall columns, 3 round posts, and the approved interior trumpets (bigger flares).
5. Run `bash scene/render_pc.sh 1`, then check pc_cmp_1.jpg zone by zone. Adjust only one thing per round.
6. Run p86_nr_plan.py for the full-scene check (light links, forest outside, exposure 0.45).
7. Get three independent judges to 9/10 or more, then export with skp/export_ceiling.py and build_ceiling.rb.

### rishicad-vana/references/VANA_PLAN_DESIGN.md
# VANA plan design: brief, evolution, owner decisions, values (research 2026-12-18)

The brief started at 5,760 sq ft (96 ft x 60 ft shell). The owner enlarged the space and size of VANA. R185 governs. Use the R185 Table A figures below, not the brief.

Path shorthand: MEM = memory folder `C:\Users\RISHI JAIN\.claude\projects\C--Users-RISHI-JAIN-Videos-raw---rested\memory\`; OPT = `A:\AUTO CAD\projects\fine_dine_options\`; RES = `A:\AUTO CAD\projects\fine_dine_restaurant\`.

## 1. Brief
- Brief A (Plans 1 and 2, 25 Nov to 1 Dec): shell 96'-0" x 60'-0" clear = 5,760 sq ft; street south, lane west, garden north and east (RES DESIGN_BASIS.md; OPT RUBRIC_v3.md). Pure veg: no meat or fish prep (MEM fine-dine-restaurant-project). Language: "Sculptural Organic Contemporary x Biophilic". Menu (27 Nov): 70% contemporary Indian, 10% each Italian, Mexican, Chinese. Owner rules: at least 100 seated (later "about 94 accepted"); compact kitchen, BOH 27% then 25-28%.
- Brief B (Plan 3, from 2 Dec): traced from the owner's two Gemini concept plans (OPT plan3_ref). Owner: "keep the layout exactly the same; only the look must match the reference". Site: Jaipur, C-Scheme.
- Look: concept v2 eye-level picture governs: cream plaster vaults on walnut ribs, single storey, "only ground floor, no upper gallery" (MEM vana-concept-v2-vault). Owner 11 Dec: "build around our original design"; a new biophilic / Art Deco scheme was rejected.
- Size: the owner pushed the space and size. Final Plan 3 is about 7,800 sq ft gross, not 5,760.

## 2. Plan evolution
Plans 1 and 2 (OPT, 26 Nov to 6 Dec):
- 26 Nov: P2 "Still not good plan". Partis A (courtyard ring) and B (stream), both 101 covers (OPT README). A6 BOH 20% rejected; A8 at 26%.
- 27 Nov: plans frozen per round; P2.13 smaller pond, 113 covers; P2.15 no private dining room (PDR), one guest door; P2.16 fire-only exit; P2.19 pods on an arc. Critic medians plateau 7.3-7.8.
- 28 Nov: P2.55 frozen at 94 covers, median 8.4 (FROZEN.md). P2.57/58 at 87 covers scored lower. Issue sets A-101..A-105 and A-111..A-115; scores 9.0+ after rounds 8-12 for some critics.
- 1 Dec: owner chose Plan 2. Plan 1 dropped. P2.55b: pods on 3 stone platforms, finishes A-108, water A-109.

Plan 3 (OPT plan3_v2, plan3_cad, plan3_sheets, plan3_sections):
- 2 Dec: v2 then v3 traced from the concept raster, 5,750 sq ft basis. Identical-trace DXF rejected ("not exact same"). R4 "looks close now" accepted; R19 accepted. Pixel-metric rounds R10-R38 plateaued near 8.5.
- 3 Dec: R41 kept BOH and WC changes. R42 scaled S=1.25 to 8,957 sq ft; owner chose R43, scale 1.15 = 7,581 sq ft, PDR 8 seats. "Resize all to real size; may grow the space; don't change the layout."
- 4 Dec: R45A chosen (no pond walk). R49 timber boardwalk, route rides pods. R51 rock falls accepted. R56 levels. R60 WC basins in rooms.
- 5 Dec: R68 washroom final ("rest is fine"). R73-R74 north wall pushed out 6 ft. R75 copy-Plan-2 topology rejected. R80 owner option 3E-5 for change rooms. R87 north = sheet right (Vastu). R100 owner removed D15, kept one guest exit D03.
- 6-8 Dec: R101-R151 owner-marked fixes (glazing, columns on grid, boundary wall 9 in x 5'-0" at R143-R148, palms R151). R152-R184: washroom and grid rounds; R165 curved north glass removed and mirrored; R168 four external stairs; R180 answers (entry ramp removed, D03 opens inward, 6 in steps); R184 D03 moved to facade line x 4357.
- 9-10 Dec: P6 roof 25 ft; cabanas; PDR added back to section ("you missed that private dining part"); P11 island retaining wall.
- 10-11 Dec: interior concept rejected ("I hate these interiors").
- 14 Dec: v12/v13 rounds; ribs to floor and arches approved (v13i).
- 17 Dec: R185 derived from R184 (plan3_sheets, make_r185.py). Owner markups on VP3-02, 21 items: south wall glazed column to column; north bay D-E glazed; curved curtain walls as quarter ellipses; new north boundary wall; gardener gate 3'-0" in it; east strip +1'-0", boundary out 305 mm; south strip 5'-0" clear; straight glazing restyled; PDR converted to dining pod P6. Items 12-21: P6 kerb; group moved 300 E / 520 N; 900 sliding door kitchen-bar; NE waterfall removed; rock bed smaller; WF-01 3'-0" two-drop cascade; brimming pond; curved foyer sofa; pods renumbered.
- 17-18 Dec: VP3 set of 14 A1 sheets; review 7.8/10 after 3 rounds.

## 3. Owner decisions (dated)
- 25 Nov: pure veg; kitchen 35% too big, BOH to 27%; at least 100 seated; Sculptural Organic x Biophilic.
- 26 Nov: "Still not good plan"; "make this layout 10/10".
- 27 Nov: "I want pods, exactly the same as the image"; "never remove pods". Smaller pond with 100+ covers chosen over roomier 90. "NO private dining room" (later reversed on 9 Dec). One guest door; fire-only alarmed exit. Pods on an arc. Target 9.5, else at least 9. About 94 covers accepted.
- 28 Nov: Plan 2 frozen at P2.55. "Widen the doors."
- 1 Dec: Plan 2 chosen.
- 2 Dec: copy the owner's concept plans exactly; "keep the layout exactly the same".
- 3 Dec: "resize all to real size; may grow; don't change the layout". Scale 1.15 chosen.
- 4 Dec: R45A chosen (no pond walk). No viewing bay over the water. R51 "looks good".
- 5 Dec: washroom R68 "rest is fine". Plan 2 BOH copy then rejected topology.
- 6 Dec: one guest exit D03 kept despite the NBC 30 m / 6.2.2 flag; D15 removed.
- 8 Dec: "only ground floor, no upper gallery". Main building 20 ft, kitchen 10 ft, boundary wall 9 in x 5 ft. R180: entry ramp removed; D03 inward; D02 outward mirrored.
- 9 Dec: main building 25 ft (was 20 ft); glass flush with roof, no kerb. Pond 2 ft deep ("read drop as water depth"). Roof oval 22'-8" x 17'-5". Isometric must be TRUE isometric. Bridge studs under rails; deck clear of water. "Three stone falls", all stone.
- 10 Dec: refine the existing model; do not recreate everything.
- 11 Dec: interiors rejected; the original design picture governs.
- 14 Dec: "do what is best for the space, don't change the plan". Ribs to floor approved.
- 17 Dec: R185 markups (above). "Too colourful; I want everything minimal and professional." Floor micro-concrete PU everywhere; bar area wood to the curve.
- 18 Dec: no title column on any VP3 or FWD sheet. Human figures from casual_people. "Not just Aurelia method; technically correct also." GRG 3 ft below roof at border, 1 ft near tree; roof slab underside 25 ft.

## 4. Values (R185, governing)
Table A (VP3-01; rooms.json, asserted in sheets.py):
| Measure | Value |
|---|---|
| Gross built-up | 7,822.5 sq ft (726.7 m2) (rooms.json gross_sf 7822.54) |
| Net floor | 7,491.8 sq ft |
| Walls + columns | 330.7 sq ft (331) |
| Open garden outside the curtain wall (not built-up) | 542.2 sq ft |
| Envelope inside boundary wall | 8,364.8 sq ft (777.1 m2) |
| Covers | 99 (VP3-05); owner minimum 100 is OWNER OPEN |
| R185 wall extents | about 40 x 26 m |
Zones (sq ft): dining hall 1,048.1; pods P1-P6 about 680 (113 each); bar, lounge, foyer and cloak 1,127 (bar 557.6, foyer+entrance 268.6, lounge 220.6); pond, tree island and bridge 1,013.3; guest WCs 287.1; kitchen and BOH 1,535.6 (19.6% of gross; 20.5% of floor); walkway, decks and planting 1,800.
Kitchen detail: main kitchen 641.1; wash-up 90.8; veg prep 93.9; cold room 66.6; freezer 36.7; dry store 84.1; receiving 48.9; service corridor 108.0.
Note: R184 figures were 7,763 built-up and 8,302 with garden; R185 supersedes.

Levels (datum +/-0 = foyer FFL): road -1'-6"; foyer and cloakroom +/-0; bar, hall, booths, kitchen and BOH +0'-6"; walkway +1'-0"; ramp +1'-0" to +2'-0"; landing +1'-6"; bridge and boardwalk +2'-0"; pods P2 +2'-0"; P3-P5 +2'-6"; P1 +1'-6"; P4 and P6 +2'-6" (R185 rooms.json). PDR floor +1'-6" ASSUMED.
Heights: main building 25'-0" (from 9 Dec); GRG +22'-0" at border, +24'-0" at tree; cove underside +8'-0", top +10'-0"; hood underside +6'-6"; pod canopy rim 7'-6", crown 8'-0" above pod floor; roof slab soffit 25'-0". Earlier (superseded): hall ceiling +16'-0", bar canopy +10'-0", kitchen 10'-0" (kitchen height still 10 ft in notes), boundary wall 9 in x 5'-0".
Pond: 2'-0" deep (bed -0'-9" in later sheets; pond floor -1'-0" earlier ASSUMED); water +1'-3" brimming (ASSUMED); coping honed limestone 250 at +1'-6" (R185 line 640; sheets use 150 x 50 per 14A). WF-01 3'-0" two-drop cascade, top lip +2'-9".
Structure grid (R143/R184): x: A 5640, B 12005, C 21631, D 28751, E 39707 mm; rows y: 1 -2140, 2 -7690, 3 -15258, 4 -20699 mm.
Doors and corridors: D03 main entry at facade x 4357, opens inward, 388 mm out. D02 garbage outward. D15 garden exit: leaf 1000 vs assembly 2000 required (OWNER OPEN). Service corridor 4'-7" (R184) and 5'-0" (R74). Guest women's aisle 4'-0".
Vault: cream plaster on walnut ribs from wall piers; ribs fan out; crown rim S-curve; oval tree opening 22'-8" x 17'-5" flush with roof.
NBC: dining 1.80 m2 per person; assembly exit 2000 mm; doorway 1000 mm min; room over 45 persons needs two doorways; travel 30 m. Restaurant WC (Table 10): guest men 1 per 50, women 2 per 50, urinal 1 per 50. R60 passes at 100 covers, fails at 125.
Covers: R184 98 + 6 lounge; VP3 99. Plan 2 P2.55: 94.

## 5. Open items and changes
- Covers 99 vs owner 100: open.
- D15 second guest exit: removed 6 Dec, re-proposed 8 Dec; VP3 shows OWNER OPEN, 1000 leaf vs 2000 NBC.
- Brief 5,750 vs Plan 3 about 7,800 sq ft: owner grew the scheme; R185 governs.
- Bridge "UP 3R @ 6" label on R184: needs owner go-ahead.
- Pond depth and water level: 1'-6" vs 2'-0"; brimming +1'-3" ASSUMED.
- Private dining: no PDR (27 Nov) reversed 9 Dec, converted to dining pod P6 on 17 Dec.
- Second men's WC and cleaner's sink: NBC Table 10 notes.
- Text height 2.0 vs reviewer 2.5 (now 2.5 in sheets).
- VP3 score 7.8/10 after 3 rounds; 9.5 gate.
- 3D concept 8.2 vs 9.5 target; ceiling and rib work continues.

## 6. Concept notes
- Vault and ribbed plaster: cream plaster vaults on walnut ribs from wall piers, fanned; dense continuous walnut fans; ribs to floor; arches must not stop at door height (niches 4.0-4.7 m, lintel HALL+3.80 m).
- Bridge: timber; one slope; hall +0'-6" to deck +2'-0"; studs under rail posts; deck clear of water; slope 1 in 7.7; not drawn as a black slab.
- Boardwalk: raised teak deck above water; bronze rails both sides; true-radius U.
- Ramp: no steps; step-free timber slopes over water (title of concept).
- Water: pond with island tree; falls are stone, not spill lips; pond edges smooth single lines; boulders single natural stones.
- Palette (portfolio): paper (244,237,221); limestone (201,181,154); lime plaster (250,244,230); dark timber (60,44,31); aged bronze (166,125,73); olive (62,74,52); charcoal (38,40,37); Garamond titles. Zoning: guest bronze, sand and limestone; pond water-grey; BOH timber; service soft charcoal; staff olive.
- Render style: navy #21293a sheet; `_pzhi.py`; 600 dpi (MEM vana-plan-render-style). Owner rejected white paper and cleanhi.
- Drawing rules: what is in front is whole; behind is trimmed; solid dark = cut only; nothing drawn through anything else.

## 7. Traps and fixes
- Pixel-metric rounds made dotted, broken lines; owner banned them. Judge by crops.
- No dotted or speckled hatches; ANSI31/37 scale 10-25 mm in model.
- Removing a feature: re-lay the surface it sat in as one piece.
- Never drop filled leaf masses the owner liked.
- Owner rejects by mark-up: ask for a mark-up rather than guess.
- Library DXF polylines need colour and linetype or AutoCAD audit finds 516 errors.
- merge_walls dropped wall faces: do not use.
- Never run wall lines through a column. No door swing into the WC lobby.
- 3D: a lamp seen through water renders a white disc; glass blocks shadow rays.
- A rotated two-vertex bulge ring plots as a chord (P6 kerb in make_r185).
- Sections: pieces under 3 mm dropped; a dimension name longer than its segment overlaps ticks.
- "Isometric" is true 30 degrees; ghost blocking objects, never substitute projection.
- Reviewer critics drift generous when resumed: use fresh critics with the rubric; noise plus or minus 0.3-0.5.
- Build with the cadkit venv; the system Python lost PyMuPDF.
- Plot all sheets with one command; do not run a generator in the folder meanwhile.

## 8. Sources
- MEM: vana-concept-v2-vault, vana-plan3-3d-model, vana-plan3-missing-sheets, vana-flooring-and-sheet-style, vana-plan-render-style, fine-dine-restaurant-project, nbc-part4-key-values.
- OPT root: README.md, RUBRIC_v3.md, FROZEN_P2.55\FROZEN.md, _review\SET*\BRIEF.md (4 of 17 read). plan3_sheets: README.md, rooms.json, make_r185.py, rooms.py, sheets.py (Table A). plan3_sections\NOTES.md (lines 1-135 read). plan3_cad\_r143..._r184.py headers.
- RES: DESIGN_BASIS.md.
- Not read in full: 13 review briefs, RUBRIC.md, RUBRIC_v2.md, most of NOTES.md P9-P15, plan3_v2\build3.py.
- Note: make_r184.py does not exist; R184 is a DXF in plan3_cad.



## Status 18 Dec 2026 (late)
The owner approved the whole VANA R185 Plan 3 set ("everything goes"): 48 sheets, plans at 1:60, text 2.5 mm and up, no title column, solid people figures. The set is locked; change it only when asked.


# rishicad-sunpath-climate



# rishicad-sunpath-climate

Full learnings, including the NOAA code, Jaipur values with sources, code map and traps, are in `references/LEARNINGS_sunpath_climate.md`. Read it before you build.

## Owner rules
- Use the final plan, not the zoning plan. That means the full DXF with every layer, plus the tree belt outside the boundary. No zone fills.
- Orientation comes from the owner's word. VANA: "entry is on the SOUTH side", with entry D03 at plan-left. So true N = plan +x, S = -x, E = -y and W = +y.
- Write the settled north on every sheet. Do not use `K.north()`: it prints "CONFIRM ON SITE SURVEY". Insert the arrow block and write your own text instead.
- Plan strip names are plan-relative ('NORTH STRIP' = true WEST at VANA). Say so on the sheet.
- Every sheet carries a short "HOW TO READ" note.
- Climate charts show the normals and the current year ("add 2026 reports").
- Never invent a number. Each value is either computed or cited, and anything not in the plan is marked ASSUMED.
- These sheets are new ones only. Never change the approved set (VANA VP3-01..15A is locked).

## Sheet set (VANA codes)
| Code | Content |
|---|---|
| 16 | Stereographic sun path over the final plan, true north, hour lines, Jun / Mar-Sep / Dec arcs |
| 16A | Shadow matrix: Jun 21, Mar 21 and Dec 21 at 09, 12, 15 and 17 h, plus penetration through the entry, glazing and roof oval |
| 16B | Climate: monthly max/min temperature, rain and RH (normals + current year), EPW wind roses by season, design conditions, sources |
| 16C | Sunlit floor plan, solar kWh/m2 per face with hot hours, one shading detail per bad face, at most 6 recommendations |

Generator: `plan3_sheets\sheets_h.py`, registered in `run.py` next to `sheets_g1`..`g5`. Build with `run.py 16 16A 16B 16C`.

## Method
- **Solar position:** NOAA spreadsheet equations in IST decimal hours (code in the reference). Remember that 12:00 IST in Jaipur is 25–35 min before solar noon.
- **Shadow height** = soffit + slab + parapet (VANA: 25'-0" + 6" + 3'-0" ASSUMED = 8.84 m).
- **Overhang depth:** D = h / tan(minimum vertical shadow angle) over the months to be shaded.
- **Louvres:** depth d = spacing / tan(cut-off angle).
- **Low west sun:** an overhang would need about 1.7 h, so use angled fins or a jaali.
- **Winter check:** always confirm the winter sun share that gets through (the sun you want in Dec).

## VANA Jaipur results (26.9 N, 75.8 E)
- **Noon altitude:** Jun 86.5°, Mar 63.4°, Dec 39.7°.
- **Solar per face (kWh/m2·yr, hours ≥35 °C in brackets):**
  - N 499 (138)
  - E 1,069 (187)
  - S 1,274 (200)
  - W 1,001 (321)
  - roof 1,951 (567)
- **Hottest face:** the WEST pod glazing and the NW corner, on hot Apr–Jun afternoons. The roof gets 1.5 x the worst wall, so roof insulation matters most.
- **South entry overhang:** 1,225 mm (4'-0") for 8'-0" glass. Full shade 10–14 h from Mar to Sep; at Dec noon 59% of the glass is in sun.
- **East curtain wall:** louvres 250 deep at 150 c/c, 1'-0" off the glass, cut-off 33.5°.
- **West pod glazing:** fins 600 deep at 300, turned 45° to SW. Full shade 15:00–17:30, Apr–Aug.
- **Evaporative cooling:** summer W/NW wind blows across the pond to the pods. That cools them while RH is about 30% (Apr–Jun). Don't use misting in the monsoon (RH 69–77%).

## One-pass recipe (any site)
1. Read the plan DXF. Find the entry, foyer and road, then set north from the owner's word. Write `to_sun()` and assert two bearings.
2. Set LAT, LON and TZ. Fetch the EPW (climate.onebuilding.org, nearest WMO station, latest TMYx), the national normals (IMD / NOAA), and the current year (ERA5, labelled as model data).
3. Set the constants: roof and parapet height (ASSUMED if not given), glazing runs with outward normals, roof openings, and the footprint.
4. Draw sheets A–D as in the table above. Then shading: overhang / louvre / fin per face, plus the winter check.
5. Build with a private TEMP and one plot queue. Aim for QC 10 / AUDIT 0. Look at every preview, export JPGs, and combine into a NEW DWG name.

Related: rishicad-sheet-pipeline (build and combine), rishicad-vana (project values), rishicad-hvac-kitchen (loads).


## Reference: sun path learnings

# LEARNINGS - sun path, shadow, climate + facade shading study (VANA R185, Jaipur) - 18 Dec 2026

Sheets VP3-16, 16A, 16B, 16C (new, add-on to the locked VP3-01..15A set). Generator `plan3_sheets\sheets_h.py`.
All four: QC 10, AUDIT [0,0]. JPGs 5960 x 4210 in `VANA_PORTFOLIO\plan3_sheets_R185\`.

## 1) Owner rules

- Owner 18-12: "entry is on the SOUTH side". On R185 the entry D03, foyer and road steps are on the PLAN-LEFT edge
  (x ~ 3,700-4,600; text "UP 3R ROAD -1'-6""). So true SOUTH = plan -x, true NORTH = plan +x (plan right),
  EAST = plan -y (bottom), WEST = plan +y (top).
- This equals the R185 north arrow block `VANA-NORTH-ARROW` (its "N" text sits at +x of the block, rotation 0).
  The old "north arrow" OWNER OPEN item is now closed. Write it on every sheet: "TRUE NORTH (R185 ARROW) / OWNER
  18 DEC 2026: ENTRY D03 FACES SOUTH / R185 NORTH OPEN ITEM - CLOSED". Do not call `K.north()`: it prints
  "CONFIRM ON SITE SURVEY". Insert the block and write your own text (`north_settled()`).
- R185 strip names are plan-relative: 'NORTH STRIP' (top) = true WEST, '5'-0" SOUTH STRIP' (bottom) = true EAST,
  'EAST GARDEN' (right) = true NORTH. Say so on the sheet. Never reuse VP3-03's "PLAN-SOUTH" words.
- Owner: "use the final plan, not the zoning plan". The base is the R185 DXF with all layers (walls, furniture,
  landscape, pond) plus the neem + ashoka tree belt outside the boundary, as VP3-00 shows. No zone fills.
- New sheets only. Do not edit sheetlib.py, combine*.py or other sheets. Register in run.py with one exact
  replace: `"sheets_g5")` -> `"sheets_g5", "sheets_h")`.
- Owner 18-12 (after first look): the sun path and sun penetration sheets must look professional and carry a
  short "HOW TO READ" note. Add an east glass facade shading detail like the south entry one.
- Owner 18-12: "Add 2026 reports" on the climate charts (temperature, rain, humidity).
- Don't invent numbers. Every value is computed or cited; anything not in R185 is written ASSUMED.

## 2) Method

NOAA solar position (spreadsheet equations), IST decimal hour, no dependency:

```python
LAT, LON, TZ = 26.91, 75.80, 5.5
def sunpos(m, dd, hr, YEAR=2026):
    y, mm = (YEAR - 1, m + 12) if m <= 2 else (YEAR, m)
    A = y // 100
    jd = int(365.25*(y+4716)) + int(30.6001*(mm+1)) + dd + 2 - A + A//4 - 1524.5 + (hr - TZ)/24
    T = (jd - 2451545)/36525
    L0 = (280.46646 + T*(36000.76983 + T*0.0003032)) % 360
    M = 357.52911 + T*(35999.05029 - 0.0001537*T)
    e = 0.016708634 - T*(0.000042037 + 0.0000001267*T)
    r = math.radians
    C = (math.sin(r(M))*(1.914602 - T*(0.004817 + 0.000014*T)) + math.sin(r(2*M))*(0.019993 - 0.000101*T)
         + math.sin(r(3*M))*0.000289)
    om = 125.04 - 1934.136*T
    lam = L0 + C - 0.00569 - 0.00478*math.sin(r(om))
    eps = 23 + (26 + (21.448 - T*(46.815 + T*(0.00059 - T*0.001813)))/60)/60 + 0.00256*math.cos(r(om))
    dec = math.degrees(math.asin(math.sin(r(eps))*math.sin(r(lam))))
    yv = math.tan(r(eps/2))**2
    eot = 4*math.degrees(yv*math.sin(2*r(L0)) - 2*e*math.sin(r(M)) + 4*e*yv*math.sin(r(M))*math.cos(2*r(L0))
                         - 0.5*yv*yv*math.sin(4*r(L0)) - 1.25*e*e*math.sin(2*r(M)))
    ha = r(((hr*60 + eot + 4*LON - 60*TZ) % 1440)/4 - 180)
    la, de = r(LAT), r(dec)
    cz = max(-1, min(1, math.sin(la)*math.sin(de) + math.cos(la)*math.cos(de)*math.cos(ha)))
    az = (math.degrees(math.atan2(math.sin(ha), math.cos(ha)*math.sin(la) - math.tan(de)*math.cos(la))) + 180) % 360
    return 90 - math.degrees(math.acos(cz)), az      # altitude, azimuth (true, clockwise from N)
```

- Self-check: `assert abs(sunpos(6,21,12.476)[0] - 86.5) < 0.3` (June noon alt = 90 - lat + 23.44).
- Plan vector towards the sun: `to_sun(A) = (cos A, -sin A)` when N = plan +x. Assert `to_sun(90)` points to -y
  and `to_sun(180)` to -x. A sign error here flips every finding.
- Stereographic sun path: r = R * tan((90 - alt)/2); point = centre + r * to_sun(A). The edge is the horizon and
  the centre is the zenith. Paths for JUN 21, MAR 21 (= SEP 21) and DEC 21, sampled sunrise to sunset (alt
  -0.833 crossing). Hour lines (IST) join each hour from DEC 21 to JUN 21, every 6 days. Dots at 09/12/15/17.
- Shadow of the roofed building on flat ground: L = H / tan(alt); vector v = -to_sun(A) * L.
  Shadow = union(footprint, footprint + v, every edge's swept quadrilateral). Do NOT use a convex hull: the plan
  is L/U-shaped. Then `.buffer(0)` (GEOS TopologyException otherwise), minus the footprint, clipped to the cell.
- Footprint = union of rooms.json room polygons (no GARDEN) .buffer(240, mitre).buffer(-10), simplify(40).
  Gives 7,993 sq ft against Table A gross 7,823 (+2 %, acceptable).
- Sun patch through vertical glass: run a-b, outward normal n; lit only if to_sun . n > 0. Patch = quad
  a, b, b + d, a + d with d = -to_sun * h_glass / tan(alt). Clip to footprint.buffer(-230).
- Roof oval patch: oval (semi-axes 3450 x 2650 at TREE_XY 29562,-12180) projected down from the roof top
  AND from the soffit; the lit floor is the intersection of the two.
- Overhang depth: VSA = atan(tan alt / cos(A - face_az)); D = h / tan(VSA). Size it for the worst VSA over the
  dates and hours to shade.
- Horizontal louvres (spacing s, depth d): shaded share = min(1, d * tan(VSA) / s).
- Vertical fins at a bearing (west face): shaded share = |d * (ft - fn*ut/un)| / s, in wall-tangent / normal
  components (`fin_shade()`).
- Facade solar: EPW DNI * max(0, cos(alt) cos(A - n)) + DHI/2 + 0.2 * GHI/2 per face; roof DNI sin(alt) + DHI.
  EPW hours are hour-ending, so take the sun position at h - 0.5. Report per season, year, and hours with DB >= 35 C.

## 3) Jaipur values used (sources on sheet VP3-16B)

- Site 26.91 N, 75.80 E, IST +5:30. EPW station 423480 at 26.82 N 75.82 E, 385 m.
- IMD normals 1991-2020, Jaipur (Sanganer) stn 42348. Values read from the Wikipedia 'Jaipur' weather box that
  cites IMD Pune CDSP. Get the raw wikitext with `curl ...index.php?title=Jaipur&action=raw`; the HTML WebFetch
  returned nothing.
  - Max C: 22.5 26.1 32.0 37.6 41.1 39.7 34.8 32.7 34.2 34.1 29.6 25.1
  - Min C: 8.4 12.0 17.4 22.8 27.1 27.9 26.2 24.9 24.0 20.1 14.4 9.9
  - Rain mm: 5.9 10.2 4.4 7.1 12.2 61.9 190.5 203.4 79.6 19.4 1.9 3.8 (year 600.3)
  - Rain days: 0.6 0.9 0.7 0.9 1.3 4.2 9.8 9.4 4.8 1.2 0.2 0.3 (34.3)
- RH and wind: climate.onebuilding.org `IND_RJ_Jaipur.Intl.AP.423480_TMYx.2009-2023.zip`, saved in
  `plan3_sheets\_climate_src\`.
  - RH 24 h mean: 58 50 41 29 29 44 73 77 69 51 48 57 %
  - Wind by season (% of hours):
    - Summer: W 21, NW 20, E 18; calm 14 %, 3.0 m/s
    - Monsoon: W 34, NW 19, E 18; calm 6 %, 3.3 m/s
    - Post-monsoon: E 15, W 14; calm 28 %
    - Winter: E 23, N 12, NW 12; calm 27 %, 2.2 m/s
- Design (ASHRAE 2021 via .stat): cooling 0.4 % 42.4 DB / 20.8 MCWB (May); evaporation 28.3 WB / 31.4 MCDB;
  heating 99.6 % 7.4 C; daily range 11.8 K; wind 4.2 m/s from 290; ASHRAE zone 1B, Koppen BSh.
- 2026: ERA5 reanalysis via the Open-Meteo archive
  (`archive-api.open-meteo.com/v1/archive?latitude=26.91&longitude=75.80&start_date=2026-01-01&end_date=2026-12-17&daily=...`),
  1 Jan - 17 Dec. Rain 472 mm (79 % of normal), hottest May (mean max 39.4). Model values: checked against
  Meteostat stn 42348 for Jan-Feb (max about 1 C low, rain within 5 %). Label it as model data, not a station reading.

## 4) Code map (sheets_h.py)

- Sun and site: `sunpos`, `to_sun`, `rise_set_noon`, `footprint`, `shadow`, `final_block`, `put_block`, `tgeom`.
- `final_block` patches `K._inside` so the L-PLNT tree belt outside PLAN_BOX comes in.
- Drawing helpers: `ring` (circle as a 2-bulge polyline, not a loose circle), `dot` / `arrow` / fin = blocks
  VP3-SUN-DOT / VP3-ARROWHEAD / VP3-FIN, `north_settled`, `own_scalebar` (K.scalebar does only 30 ft at >= 1:75),
  `titles`, `finish` (drops zero-length lines).
- Climate data: `epw`, `epw_rh`, `wind_roses`, `face_irradiance`, `y2026`, constants IMD_*.
- Shading: `vsa`, `south_overhang`, `east_louvres`, `fin_shade`, `west_fins`.
- Sheets:
  - `s16` VP3-16: sun path over the final plan at 1:125 (centre = building centre, R 248 mm), sun tables,
    legend, HOW TO READ.
  - `s16a` VP3-16A: 3 x 4 shadow plans at 1:400 (dates x 09/12/15/17), one plan block inserted 12 times.
  - `s16b` VP3-16B: temperature (IMD bars + 2026 ticks and rows), rain (normal vs 2026 grouped), RH (EPW vs
    2026), 4 wind roses, design table, sources.
  - `s16c` VP3-16C: sun penetration plan 1:100; side column = how-to-read, solar table, legend,
    recommendations, north. Three equal panels: south overhang section 1:25, east louvre section 1:25,
    west fins plan 1:10.
- Build: from plan3_sheets, `TEMP=kt_16 PYTHONPATH="A:/AUTO CAD/cadkit"
  "A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 16 16A 16B 16C`. Run `mkdir kt_16` first.
- JPG export: fitz page at 180 dpi -> 5960 x 4210, quality 90. Do NOT run combine.py: it rewrites the approved
  set PDF.
- Combined DWG: run combine_dwg.py in-process with NAME / OUT / DWG overridden to
  `..._COMBINED_WITH_SUN_STUDY`, so the approved COMBINED.dwg is kept. It picks up the VP3-16* folders by itself.

## 5) Findings (VANA)

- Sun: Jun 21 noon alt 86.5 (sun south); Mar 63.4; Dec 39.7. Sunrise / sunset IST: Jun 05:33 / 19:23,
  Mar 06:29 / 18:38, Dec 07:11 / 17:38. 12:00 IST is 25-35 min before solar noon.
- Shadow H 29'-0" (8.84 m) = soffit 25'-0" + 6" slab + 3'-0" parapet (ASSUMED). Dec noon shadow 10.8 m falls on
  the true-north "EAST GARDEN"; Dec 17:00 shadow 75.6 m.
- Solar per face, kWh/m2 a year (hours with air >= 35 C in brackets):
  - N 499 (138)
  - E hall curtain 1,069 (187)
  - S entry 1,274 (200)
  - W pod glazing 1,001 (321)
  - Roof 1,951 (567)
- HOTTEST FACE = WEST pod glazing plus the curved NW corner: most sun while the air is hot (Apr-Jun afternoons).
  South gets the most over the year, but that is winter sun and wanted. The roof is 1.5 x the worst wall.
- South entry overhang: D = 0.50 x glass height = 1,225 mm (4'-0") for 8'-0" glass. Full shade 10:00-14:00,
  Mar 21 - Sep 21. Dec 21 noon: 59 % of the glass in sun.
- East hall curtain wall: horizontal louvres 250 deep @ 150 c/c, 1'-0" off the glass. Cut-off 33.5 deg =
  Mar 21 09:00. Full shade from 09:00, Mar-Sep; Dec 21 09:00: 22 % of the glass in sun. A plain overhang would need
  1.5 h. Profile angle at 09:00: Jun 43, Mar 33, Dec 25 deg.
- West pod glazing: Jun 17:00 VSA 31 deg, HSA 13 deg, so an overhang would need 1.7 h and straight fins fail.
  Fins 600 deep @ 300 turned 45 deg to SW give full shade 15:00-17:30, Apr-Aug, and admit winter SW sun
  (Dec 15:00: 25 % shaded). Alternative: a stone jaali.
- Pods are downwind of the summer W / NW wind over the pond: evaporative gain while RH is ~30 % (Apr-Jun);
  no misting in the monsoon (RH 69-77 %).

## 6) Traps

- The parent brief said "entry on the plan's south edge". The entry is on plan-LEFT. Read D03 / foyer / road text
  in the DXF before setting north.
- Never write a new data folder named `VP3-xx...` inside plan3_sheets: combine.py and combine_dwg.py
  auto-collect `VP3-\d\d[A-Z]?` folders. Use `_climate_src`.
- Shapely: shadow unions gave "TopologyException: side location conflict". Use `.buffer(0)` on the union, the
  difference and the footprint.
- QC text-struck-by-line on the sun path: hour labels on the line end, rings and facade tags over the plan.
  Fix: label beyond the line end (4.5 / 7 / 10 mm), test a 5.2 x 3.2 box against every hour line and path and the
  building rectangle, otherwise skip (midday hours stay unlabelled over the plan). Ring labels only outside the
  plan. No facade tags on 16.
- text-outside-frame: the right edge of the draw area is paper x 790. north_settled text runs about 80 mm right
  of px - 14, so px <= 700.
- Low sun: Dec 17:00 (alt 6.7) through the west glass gave a 20 m patch across the pods. Leave out sun below 15 deg
  (the boundary wall and tree belt cut it) and say so.
- The 18-30 C "comfort band" was not sourced, so it was removed. Don't draw any reference band without a source.
- Rainy-day labels inside short bars overlapped: put the data rows (2026, rain days) under the month labels.
- EPW precipitation is a typical year, not a normal (June 24 vs 62 mm). Use IMD for rain and temperature, EPW only
  for RH, wind and design conditions.
- The Meteostat bulk 2026 file stops at the end of March. GHCN-D via the NCEI API returned an empty file for
  IN019180800. ERA5 via Open-Meteo covers to about 5 days ago.
- The 16A sheet PDF is 24 MB (12 plan inserts). Send the JPG or DWG, not the PDF. Send limit 30 MB.
- The portfolio session (make_vana.py) needs the vector_pass.py file-size fix (512 MB) before it can add the
  pages: four `sheet_page()` keys VP3-16_SUN_PATH, VP3-16A_SHADOW_STUDY, VP3-16B_CLIMATE,
  VP3-16C_FACADE_SHADING plus ORDER, before Open Decisions.

## 7) One-pass recipe for any site

1. Read the plan DXF: find the entry door, foyer and road text, then set N in plan terms with the owner's word.
   Write `to_sun()` for that north and assert two bearings.
2. Set LAT, LON, TZ. Get the EPW (climate.onebuilding.org, nearest WMO, TMYx latest) into `_climate_src`. Get the
   national normals (IMD / NOAA) from a cited table. Get the current year from the ERA5 archive (label it as model data).
3. Constants: roof / parapet height (mark ASSUMED), glazing runs with outward normals, roof openings, footprint
   from rooms.
4. Sheets, each with a HOW TO READ note and a settled north:
   - A: sun path over the final plan
   - B: 3 x 4 shadow matrix
   - C: climate charts, normal + current year + EPW RH and wind roses + design conditions + sources
   - D: sunlit floor plan + solar per face table + one shading detail per bad face + max 6 recommendations
5. Shading: overhang D = h / tan(min VSA) for the months to shade; louvres d = s / tan(cut-off); west / low-sun
   faces need angled fins or a screen. Check that the winter sun share is left in.
6. Build with a private TEMP, one plot queue. Aim for QC 10 / AUDIT 0. Look at every preview. Export JPGs from
   each PDF. Combine into a NEW DWG name. Never overwrite the approved set.
