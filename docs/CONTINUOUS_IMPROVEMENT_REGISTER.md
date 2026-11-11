# Continuous improvement register (AI14)

Every known weakness is listed here with its evidence and what would fix it. An item is closed only with a regression test or a recorded visual check. It was started on 2026-11-11, at the end of AI5.

**Severity:** critical, major, moderate, minor, informational.

**Open**

**CI-001: Drafted floor plans judged "totally wrong" by the owner**

- **Module:** AI4 (`layout_solver`)
- **Severity:** critical
- **Evidence:** The owner's review (2026-11-11). Every draft uses one fixed arrangement; areas overshoot the brief (152.7 m² against 130.1 m²); room proportions are odd (a 3.4 x 9.1 m bedroom in a 1BHK).
- **Proposed fix:** Rework the solver against the Scribd knowledge base and real Indian plan typologies, after AI5, as the owner asked.
- **Status:** open

**CI-002: Carpet area overshoots the brief**

- **Module:** AI4 (`layout_solver`)
- **Severity:** major
- **Evidence:** `ai_draft_plan` flow step reports 152.7 m² against 130.1 m².
- **Proposed fix:** Size the footprint from the target area and choose a compact parti for small homes.
- **Status:** open

**CI-003: 12 library models excluded (room scenes, logos, sets)**

- **Module:** model library
- **Severity:** moderate
- **Evidence:** See `MODEL_LIBRARY.md`.
- **Proposed fix:** Rebuild them by hand in SketchUp, or get the owner's 3D Warehouse login for better ones.
- **Status:** open

**CI-004: The built-in Cycles render does not show library models**

- **Module:** render
- **Severity:** moderate
- **Evidence:** `PRO_PROGRESS` P3.
- **Proposed fix:** Export library model meshes with the OBJ (AI10).
- **Status:** open

**CI-006: Piece sheet has no exploded view, no joinery**

- **Module:** AI5 / AI8
- **Severity:** moderate
- **Evidence:** `ai5_piece_sheet` writes 4 scenes and a parts CSV only.
- **Proposed fix:** Exploded scene and joinery from generator data (AI8 / AI9).
- **Status:** open

**CI-007: No standalone Ruby; syntax errors only show in SketchUp**

- **Module:** tooling
- **Severity:** major
- **Evidence:** Two runs were lost to load errors. `load_error.log` was added.
- **Proposed fix:** Ask the owner before installing a Ruby (approval needed), or keep the load-error log check.
- **Status:** mitigated

**CI-008: Engine port 8765 held by an orphaned listener**

- **Module:** bridge
- **Severity:** moderate
- **Evidence:** "AI engine not reachable" in the SketchUp run of 2026-11-11.
- **Proposed fix:** `ARCHITECT_AI_PORT` override (done). Next: automatic fallback to a free port with discovery.
- **Status:** mitigated

**CI-009: Furniture placement and layout are not read from photos**

- **Module:** AI5
- **Severity:** moderate
- **Evidence:** A design limit.
- **Proposed fix:** Layout reading with a vision model, validated against plan checks.
- **Status:** open

**CI-010: Wall scope sets the whole room's wall finish, not one wall's**

- **Module:** AI5 / design spec
- **Severity:** moderate
- **Evidence:** A design limit.
- **Proposed fix:** A per-wall finish field in the design spec (AI6 / AI7).
- **Status:** open

**CI-011: Plan with a stair cannot be turned after drafting**

- **Module:** AI4
- **Severity:** minor
- **Evidence:** `op_face` refuses it.
- **Proposed fix:** Re-place the stair profile on a turn.
- **Status:** open

**CI-012: Stair drawn only between the ground and first floors**

- **Module:** builder
- **Severity:** moderate
- **Evidence:** A Q8 limit.
- **Proposed fix:** One stair per storey pair (AI7).
- **Status:** open

**CI-013: Owner judges the un-rendered look not yet premium**

- **Module:** visual
- **Severity:** major
- **Evidence:** The owner's reviews of 2026-11-10.
- **Proposed fix:** AI7 / AI10 detailing, real materials, model library.
- **Status:** open

**CI-014: A plain open passage cuts into its cross walls**

- **Module:** builder (`rect_plan.to_coohom`, `coohom_plan.to_build`)
- **Severity:** minor
- **Evidence:** Passages run on the wall centreline, so the hole is cut 75 mm (115 mm at an outer wall) into each cross wall. Partitions were fixed in AI7-M3; plain passages keep the old width.
- **Proposed fix:** The same trim for every passage, then re-baseline the passage widths in the tests (AI7-M5).
- **Status:** open

**CI-015: Fluted glass is drawn as translucent glass, without ribs**

- **Module:** AI7-M3 partitions
- **Severity:** minor
- **Evidence:** The visual review of `partition_G-P4_*`.
- **Proposed fix:** Rib geometry on one face, or a ribbed texture in AI10.
- **Status:** open

**CI-017: A floor border band on an angled or curved bay is not mitred piece by piece**

- **Module:** AI7-M4 floors
- **Severity:** minor
- **Evidence:** `floors.border` pairs each wall corner with the nearest inner corner; a faceted bay can pair them wrongly. The cover stays exact (each piece is clipped to the band).
- **Proposed fix:** Offset each wall segment and intersect neighbouring offsets.
- **Status:** open

**Closed**

**CI-C01: 12.8 m² store larger than the kitchen**

- **Module:** AI4
- **Fixed by:** A spare width of 3 m or more becomes a daylit flexible room, and a store over 9 m² becomes one too.
- **Test:** `test_layout_solver` (all briefs pass the checks).

**CI-C02: Bath fixtures overlapping**

- **Module:** AI4
- **Fixed by:** A "sanitary fixtures do not overlap" check, and the basins re-placed.
- **Test:** The new check, run on every brief.

**CI-C03: Chevron, border band and herringbone round the stair well**

- **Module:** AI7-M4
- **Fixed by:** `floors.chevron`, `floors.border`, holes in `floors.lay`.
- **Test:** `test_ai7.FloorsII`, flow `ai7_floor_patterns`.

**CI-C04: Open passages showed the bare slab**

- **Module:** builder
- **Fixed by:** a floor across every open passage (the rooms' finish, or a granite saddle where two finishes meet).
- **Test:** `test_ai7.FloorsII` (every passage floored).

**CI-C05 (was CI-016, major): Room choices followed the wrong room after a plan edit**

- **Module:** builder / design spec
- **Fixed by:** room anchors and `room_remap`.
- **Test:** `test_ai7.RoomAnchors`, flow `ai7_partition_build`.

**CI-C06: A partition in a passage on a continuing wall merged two rooms (M3 defect)**

- **Module:** AI7-M3 (`rect_plan.to_coohom`)
- **Fixed by:** trimming only at real cross walls.
- **Test:** `test_ai7.Partitions.test_plan_edit_photo_and_builder` (room count unchanged; fails on 27a7c07).
