# Integrated demonstration room (2026-11-05)

**Architecture → Build demo room** builds one master bedroom with every working generator together, as ONE undo
step. It is the integrated visual test the brief asks for (§12, "Mandatory integrated visual test"). That list
arrived cut off after "Ceiling", so it is covered up to that point.

The furniture plan is fixed for this room. It is a demonstration and regression test of the integration, not a
layout generator. "Furnish selected room" refuses the demo room, because it would ignore the partition.

## Contents (5000 × 6000 mm, 230 mm walls, 3000 mm to the slab soffit)
| Requirement (brief §12) | In the demo room |
|-------------------------|------------------|
| Floor | 100 mm slab with oak flooring finish |
| Multiple wall types | brick masonry (south, east, west); AAC block masonry (north); 100 mm gypsum partition on studs (studs not modelled) separating a dressing area. All are closed solids cut by their openings |
| At least one properly constructed door | D1 flush door, west wall: frame (2 jambs + head), 35 mm shutter on 3 hinges, lever handles both faces; lock and stopper listed (not modelled) |
| Multiple different window types | W1 aluminium 2-track sliding (east); W2 timber double casement (south); W3 fixed high window, sill 1500 (north, dressing area). Each has a granite sill |
| Columns, beams, lintels | 4 RCC corner columns, 4 beams, a lintel over each of the 4 openings |
| Chajja or sunshade | over each window (3) |
| Ceiling | 12.5 mm gypsum false ceiling at 2700 mm (GI suspension framing not modelled), plus a 125 mm RCC roof slab on the frame |
| Furniture (F0–F3, real construction) | queen bed against the partition with 2 bedside tables; wall-hung TV unit opposite; armchair by the east window. In the dressing area: wardrobe and dresser |

Everything RCC is marked "visual representation; not structural design".

**Furniture checks, made in the engine:**
- inside the room;
- not in the partition;
- clear of the door swing and the window zones (low furniture under a window sill is allowed);
- 600 mm walkways, with the bed and bedside tables allowed to touch.

No item had to be skipped.

## Verification
| Run | Result |
|-----|--------|
| Engine unit tests | **49/49**. New demo test: no warnings; every solid closed and outward; the 3 wall types; ceiling, slab, partition and chajjas present; 4 opening types; the 7 furniture pieces; nothing inside the partition |
| SketchUp self-test | **67/67**. New checks: `demo_room` (all elements present; the 3 wall categories; 4 opening types; the 7 furniture items as built furniture; every part group and all 228 door, window and furniture parts are SketchUp solids); `demo_refuses_refurnish`; `demo_room_one_undo` (one Ctrl+Z removes the whole demo room) |
| SketchUp review run | 25/25. Renders in `docs/review/demo/`: exterior from the south-east and north-west (slab on), plan, interior three-quarter view, eye-level view from the south-west corner. For the plan and interior shots the slab, false ceiling and near sides are hidden, for those shots only |
| Furniture inspection | unchanged: 224 checks, 0 failed, 1 N/A |

## What the demo shows is still missing
- **Walls:** one thickness for all perimeter walls. The partition is a straight wall with no door of its own; the
  dressing area is reached through the 1140 mm gap at its east end.
- **Wall finishes:** inside and outside wall faces share one material (no plaster or paint build-up per face).
- **Not modelled yet:** lighting, electrical points, skirting, cornice, cove lighting, and a ceiling with features.
- **Doors and windows:** the door swing arc and the threshold are not drawn.
- **Placeholders:** none in this room. Desk, office chair, bookcase and coffee table remain placeholders elsewhere.
- **The rest of §12:** the remainder of the brief's demo-room list did not arrive.
