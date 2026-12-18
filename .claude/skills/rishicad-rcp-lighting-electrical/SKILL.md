---
name: rishicad-rcp-lighting-electrical
description: Reflected ceiling plan, ceiling details, lighting layout with lumen-method lux checks, lighting looping to DB, distribution boards (KDB, LDB, FDB, MDB) and schedules, voltage drop, raceway and power points, and the isometric service view for owner restaurant or interior sets (VANA VP3-07, 07A, 08, 08A, 09, 09A, 09B, 11P, and A-201 section pages 11C-11E). Use when placing downlights, pendants, cove and table lamps, checking dark spots, sizing circuits or DBs, or drawing lighting and electrical sheets.
---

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
