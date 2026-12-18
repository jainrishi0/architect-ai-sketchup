---
name: rishicad-hvac-kitchen
description: HVAC and commercial kitchen sheets for owner restaurant plans - VRV layout and pairing, fan coil units, ducts and slot supply from the GRG edge, return via cove, load rules (1.5 TR per 100 sq ft with 1.2 buffer, 1 collar = 1.5 TR), no-AC zones, hood and make-up air, kitchen equipment schedule with aisle and clearance checks, cook-line section (VANA VP3-13, 13A, 13B, plus A-202 sections 11F-11H). Use when sizing or drawing HVAC, FCUs, VRV, ducts, kitchen equipment layouts or kitchen section pages.
---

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
