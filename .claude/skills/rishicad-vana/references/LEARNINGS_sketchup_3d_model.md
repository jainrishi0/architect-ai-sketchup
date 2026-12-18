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
