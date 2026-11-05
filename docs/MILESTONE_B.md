# Milestone B — universal room pipeline, Build Room presets, D1 limits, Upgrade room (2026-11-05)

Status: **approved 2026-11-05** (tag `milestone-b-approved`). Later milestones are not started.

Baseline preserved: `fe61734` (audit + roadmap; last commit before B). F0–F3 furniture, I1, A1 and the D1 demo are kept;
the only intended differences are the D1 fixes listed in §3 (each one has a test).

## 1. What B delivers
| Item | Where | Result |
|------|-------|--------|
| RoomSpec + one build pipeline | `engine/architect_engine/building.py` (`build`, `room_job`) | every room type (demo, finished, upgrade) is built by the same code |
| Presets | `presets.py`: `plain_shell`, `finished_room`, `demo_master_bedroom` | the demo is now a preset (parity with the D1 generator proven at d3a53f7; legacy generator removed in 13a24f8) |
| Build Room "Construction" | panel select: **Plain shell** (default, identical to A1) / **Finished room** | finished = plaster + paint, skirting, cornice, flat false ceiling at height − 300 mm, auto downlights, door switchboards |
| Furnish on finished rooms | `interior.layout` | furniture stands against the skirting, switch plates are kept clear, the room's finishes are not repainted |
| Upgrade room | Build tab: **Upgrade selected room to finished** (`Actions.upgrade_room`) | a plain room is rebuilt as a finished room in place (same position, size, openings); furniture from Furnish is kept and skirting / wall points stop at it; one Ctrl+Z restores the plain room |
| Backwards compatibility | plain preset = `architecture.room_operations` exactly (test); old rooms without B attributes still furnish | — |

## 2. Upgrade room — how it works and its limits
1. Everything in the room that is not an engine shell part (Furnish's `Interior - …` group, Insert furniture groups, the
   user's own groups and components) is kept. The plugin sends the bounds of each piece as `existing_furniture`.
   Loose lines or faces drawn inside the room cannot be carried over, so Upgrade refuses and asks to group them first.
2. The engine builds the finished room (`room_job`, preset `finished`) with those footprints, so skirting is cut at each
   piece and switch plates move or are skipped.
3. The new room is placed at the old room's transformation; the kept groups are copied into it; the old room is erased.
   All of this is one undo step.

Limits (stated, not hidden):
- The plain room's Furnish wall paint is replaced by the finished-room paint (the message says so).
- The room gets a new SketchUp identity (GUID); anything that referred to the old group by GUID must be re-selected.
- The finished preset uses one wall thickness (`wall_mm`); plain rooms always have one, so nothing is lost.
- The room must be in the context being edited (otherwise the action refuses with a message).

## 3. D1 limits fixed (06dd5ce)
| D1 limit | Fix | Test |
|----------|-----|------|
| No plaster returns in reveals | the masonry opening is wider/taller by the inside plaster; "Reveal plaster {id} left / right / head" solids with the inside paint; lintel raised to match | `D1LimitsTest`, `test_architecture` wall-layers (exact geometry) |
| Window sill not full depth | sill spans 30 mm outside to 30 mm inside the wall | `D1LimitsTest` |
| Paint counted above the false ceiling | paint quantity measured below the ceiling only; plaster keeps full height; schedule note states the unfinished area | `D1LimitsTest` |
| GI framing as solid bars | 0.8 mm sheet profiles: C (sections), C (channels), L (wall angles); hangers remain simple rods | `D1LimitsTest` (closed, hollow mesh) |
| Door swing symbols in every view | tag "AI Plan Symbols" hidden by default; shown only in the "AI Plan" scene | SketchUp `drawings` check |

## 4. Test results (actual)
- Engine: `engine\.venv\Scripts\python -m unittest discover -s tests` → **57/57 OK**.
- SketchUp 2026 fresh launch: `tools\selftest_sketchup.ps1 -Runs 1` → **77/77 checks passed**, including
  `finished_room`, `finished_room_furnish`, `finished_room_undo`, `upgrade_setup` (Furnish + Insert furniture),
  `upgrade_room` (all 8 kept groups present, same position, no skirting through furniture), `upgrade_refuses_finished`,
  `upgrade_one_undo`, `upgrade_cleanup`, `drawings` (swing tag per scene).
- Code review (ponytail-review) found that Upgrade dropped Insert-furniture groups; fixed and covered by `upgrade_room`.
- Review renders: see §5.

## 5. Review renders (`docs/review/B/`)
Made by `tools\selftest_sketchup.ps1 -Runs 1 -Review` (28/28 checks passed).

| Files | Shows |
|-------|-------|
| `finished_exterior_se`, `finished_plan`, `finished_interior`, `finished_eye_level` | Build Room → Finished room, unfurnished: 3 × 3 downlights, switchboard by D1, skirting, cornice, flat false ceiling |
| `upgraded_*` (same four views) | a furnished plain bedroom after Upgrade room: furniture unchanged, skirting stops at the wardrobe / desk / bedsides |
| `scene_plan`, `scene_iso` | drawing scenes of the upgraded room: door swing in AI Plan, no swing in AI Iso |
| `demo_*` (16 views) | the demo through the new pipeline: reveal plaster returns, full-depth sills, GI C / L profiles (`demo_ceiling_framing`, `demo_cove_detail`) |

Points for your review:
- Downlight bodies sit above the ceiling board and show in views from above with no slab (`scene_iso`); in the room
  they read correctly from below.
- The near walls are hidden in the cutaway views for the shot only (now including their reveal plaster).

Viewport renders only: no realistic lighting or photorealism is claimed. RCC frame remains visual only; no structural or
electrical engineering calculation is made.

## 6. Commits and rollback
| Commit | Step |
|--------|------|
| d3a53f7 | pipeline, presets, demo via preset, D1 parity test |
| c1f5302 | SketchUp checks for the finished preset |
| 13a24f8 | legacy demo generator removed |
| 06dd5ce | D1 limits fixed |
| 221feb2 | Upgrade room |
| (this commit, tag `milestone-b-review`) | Upgrade keeps every non-shell group; review renders; this report |

Rollback: the state before B is `fe61734`; undo the whole milestone with `git revert --no-commit fe61734..milestone-b-review`;
one step with `git revert <commit>`. Reinstall with `py tools/build_rbz.py --install`.
