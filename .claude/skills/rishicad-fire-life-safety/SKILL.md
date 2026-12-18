---
name: rishicad-fire-life-safety
description: Fire, exit and life-safety sheets for owner restaurant and assembly plans - NBC 2016 Part 4 values (Group D-4 restaurant, occupancy loads, exit widths, travel distance 30 m, assembly exit 2000 mm), assembly points, FAIL tagging, LPG and hood suppression, emergency lights and exit signs, extinguisher and hose reach (VANA VP3-12, VP3-01/02 area and dims). Use when computing occupant loads, exit capacity, travel distances, fire equipment placement or writing fire-exit sheets.
---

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
