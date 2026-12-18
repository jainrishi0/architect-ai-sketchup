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
- Script rewrite of sheets_d.py (python open/write) is BLOCKED by auto-mode classifier -> use Edit tool per change.
- Inserting a trailing comment mid-line in Edit swallowed the next dict keys (KeyError 'water'). Keep comments on own line.
- Other chats changed shared values mid-run (sheets_c CEILINGS C1/C3, slab 25'): grep sheets_c before each round.
- Fix-list numbers can mix datum and AFFL (5'-6" headroom was wrong); recompute from pod FFL.
- 25' slab made views ~10 mm taller -> rows overlapped titles below (11B QC 6.8). Use break bands, keep row pitch.
- Mask hatch from hbreak hides anything drawn before it in the band: call hbreak after geometry, before notes.
- Cross-session SendMessage: use the session TITLE as `to`, not the local_ id.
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
3. Batch ALL edits (Edit tool, re-read region first); callouts <= 4 words, specs to register.
4. Dry run -> fix exceptions -> one full build in background.
5. Read QC line; open preview; fix struck/overlap in one batch; rebuild once.
6. Save JPGs, update handover, one short report (QC, AUDIT, scores, owner items, values that no longer work).
