# Continuous improvement register (AI14)

Every known weakness is listed here with its evidence and what would fix it. An item is closed only with a regression test or a recorded visual check. It was started on 2026-11-11, at the end of AI5.

**Severity:** critical, major, moderate, minor, informational.

**Open**

**CI-001: Drafted floor plans judged "totally wrong" by the owner**

- **Module:** AI4 (`layout_solver`)
- **Severity:** critical
- **Evidence:** The owner's review (2026-11-11). Every draft uses one fixed arrangement; areas overshoot the brief (152.7 m² against 130.1 m²); room proportions are odd (a 3.4 x 9.1 m bedroom in a 1BHK).
- **Proposed fix:** Rework the solver against the Scribd knowledge base and real Indian plan typologies, after AI5, as the owner asked.
- **Progress (2026-11-12):**
  - **Phase 1:** root causes in `docs/CI001_ROOT_CAUSES.md`.
  - **Phase 2 (in progress, `docs/CI001_PHASE2.md`):** `planner.py` encodes the owner's reference plans (`knowledge/docs/OWNER_REFERENCE_PLANS.md`). 1BHK, 2BHK and 3BHK pass every rule check and gate, with carpet within 10 % of the brief and circulation of 6-11 %. A first random-search attempt was rejected by the owner and by a critic agent.
  - **Still open:**
    - 3BHK study, premium 3BHK and 4BHK now draw on the new planner and pass every gate (CI001_PHASE2 milestones 4-6; 4BHK in two bedroom wings, reviewed 9/10 and 8/10 by two AI critics after five rounds); 4BHK large draws but fails the furniture and span gates; houses and multi-storey programmes fall back (labelled) to the old solver;
    - living and dining absorb slack, with no balcony yet;
    - only one arrangement passes;
    - the utility can lack ventilation;
    - no SketchUp model has been built or reviewed;
    - the owner has not accepted the plans.
- **Status:** open (partial)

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

**CI-011: Plan with a stair cannot be turned after drafting**

- **Module:** AI4
- **Severity:** minor
- **Evidence:** `op_face` refuses it.
- **Proposed fix:** Re-place the stair profile on a turn.
- **Status:** open

**CI-013: Owner judges the un-rendered look not yet premium**

- **Module:** visual
- **Severity:** major
- **Evidence:** The owner's reviews of 2026-11-10.
- **Proposed fix:** AI7 / AI10 detailing, real materials, model library.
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

**CI-018: Dado and picture rails butt-joint at corners; outside corners show a small notch**

- **Module:** AI7-M5
- **Severity:** minor
- **Evidence:** Rails start 32 mm past a corner so they never overlap; at an outside corner of an L-shaped room the corner square is left open.
- **Proposed fix:** Mitre the rail ends from the corner bisector.
- **Status:** open

**CI-C07 (was CI-010): Wall scope set the whole room's finish**

- **Fixed by:** `wall_feature` (AI7-M5).
- **Test:** `test_ai7.WallsII`.

**CI-C08 (was CI-014): Plain open passages notched their cross walls**

- **Fixed by:** a cross-wall-aware trim for every passage (AI7-M5).
- **Test:** `test_ai7.WallsII.test_open_passages_stop_at_cross_wall_faces`.

**CI-C09 (was CI-012): Stair drawn only between the ground and first floors**

- **Fixed by:** one stair per storey pair (AI7-M6).
- **Test:** `test_ai7.Stairs.test_one_stair_per_storey_pair`.

**CI-C10: No headroom on the U stair's half landing (found in AI7-M6)**

- **Severity:** major
- **Fixed by:** the well opens over the whole stair.
- **Test:** `test_ai7.Stairs.test_u_stair_landing_has_headroom_and_types_change_by_plan_edit`, rule STR-005.

**CI-019: Spiral, curved, floating and cantilevered stairs, and ramps, are not built**

- **Module:** AI7 stairs
- **Severity:** moderate
- **Proposed fix:** Add these families to `stairs.py`, with the same checks.
- **Status:** open

**CI-C11 (was CI-006): Piece sheet had no exploded view and no joinery**

- **Fixed by:** `joinery.joints` and `joinery.exploded` (AI8-M2).
- **Test:** `test_ai8.Joinery`.

**CI-020: `engine.log` mixes the output of more than one engine process**

- **Module:** extension (`engine.rb`)
- **Severity:** minor
- **Evidence:** On 2026-11-12 the log began with the current engine's banner followed by fragments of old tracebacks. More than one engine process appends to the same file (the orphaned listener on 8765 and the test engine on 8775).
- **Proposed fix:** One log per engine process (pid in the file name), the newest five kept.
- **Status:** open

**CI-021: A long test run is broken when the laptop sleeps**

- **Module:** tooling
- **Severity:** moderate
- **Evidence:** The engine suite took 11,756 s instead of about 600 s. Two benchmark tasks took 1957 s and 5192 s and ran in about 10 s on a re-run. The SketchUp flow lost its result.
- **Proposed fix:** Keep the machine awake during test runs (an approval-free power request, `SetThreadExecutionState`, from the test runner). Until then, re-run anything that ran across a sleep.
- **Status:** open

**CI-C12: Pipeline state not saved when Windows held the file (found by the AI12 benchmark)**

- **Fixed by:** a retrying replace, then an in-place write.
- **Test:** the benchmark delivered 8 of 8 projects (`PIPELINE_RUNS.md`).

**CI-C13: Empty floor and ceiling parts in a room wholly inside the stair well (AI7-M6 regression, found by AI11)**

- **Fixed by:** dropping empty finishes and reporting `open_to_stair_well`.
- **Test:** `test_ai11` (GEO-002 clean on the duplex).
