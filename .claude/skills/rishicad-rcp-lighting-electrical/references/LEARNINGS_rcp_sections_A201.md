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
