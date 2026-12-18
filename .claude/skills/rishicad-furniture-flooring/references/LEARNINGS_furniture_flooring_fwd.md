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
