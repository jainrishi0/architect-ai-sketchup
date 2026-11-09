# Test results (latest run: 2026-11-09)

All runs were on this machine: SketchUp 2026 26.1.189, Ruby 3.2.2p53, Windows 11.

## Suites

| Suite | Command | Result |
|-------|---------|--------|
| Engine (Python) | `cd engine`, then `.venv\Scripts\python -m unittest discover -s tests` | **126/126** |
| SketchUp standard | `tools\selftest_sketchup.ps1 -Runs 1` | 83/83 |
| SketchUp house | `-House tmp\synthetic\house.house_ops.json` | 15/15 (adds the Check tab, Coohom export, and the house rebuilt from that Coohom JSON) |
| SketchUp flow | `-Flow tmp\synthetic\house` | 19/19 |
| One-click (the owner's real drawing) | `-OneClick tests\fixtures\real\house.dwg` | 5/5 |

The standard suite includes:
- `mcp_bridge`: security refusals;
- `opening_families`: 16 variants, 292 solid parts, and the 9-point motion check on 14 families;
- `operation_aborts`;
- `failed_build_rolls_back`.

## Validation engine (V1, 27 rules)

**Test house: 23 of 27 rules pass.** The 4 findings are real:

| Rule | Finding |
|------|---------|
| CLR-001 | the drawing's dining chair stands in the swing of door G-D1 |
| CLR-002 | the dining set and the vanity block doorways |
| DEC-001 | no room for the bathroom mirror |
| CEL-001 | no cove over the stair well |

**The owner's house (one-click): 18 of 27 rules pass.** Findings shown in the build message include:

| Rule | Finding |
|------|---------|
| WAL-002 | a 1110 mm wall element (W17); to investigate |
| ROM-002 / ROM-003 | a 1.23 m² space of unknown use |
| CLR-001 | a bench in the swing of door F-D4 |

`test_validation`: every rule is shown to pass on the clean house and to fail on a planted fault.

## Not tested (and why)

| Item | Reason |
|------|--------|
| V-Ray for SketchUp, Enscape, D5, Twinmotion, Lumion, Thea | not installed |
| LayOut automation | not built yet |
| OpenCutList read-back | OpenCutList not installed (it needs owner approval) |
| Large-model performance benchmark | not run yet; planned |
