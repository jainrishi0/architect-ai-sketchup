# Furniture interaction system (design, not implemented)

## 1. Current state
- **What exists:** the F0–F3 generators (12 templates, approved) build the moving parts as nodes.
  - Hinged shutters: wardrobe, kitchen.
  - Drawers: dresser, bedside, TV unit, kitchen base.
  - The bed storage lid (base board + gas lifts).
- **Nothing moves.**
- **Structural gaps:**
  1. A drawer is several sibling nodes (front, sides, back, bottom, runners). It must become one "drawer" assembly
     (front + box + handle) with the runners split into fixed and moving members.
  2. A shutter and its handle are siblings. The handle must be a child of the shutter assembly. The hinge plates are
     split into the carcass-side plate (fixed) and the cup on the shutter side (moves).
  3. The bed lid is two base boards plus a cross batten. It must become one lid assembly; struts are shown open or
     closed.

These are re-groupings of existing geometry. **Sizes, positions and cutting lists do not change.** The F0–F3
inspection (224 checks) and the size-preservation test guard that.

## 2. Mechanisms by furniture type
| Furniture | Mechanisms |
|-----------|------------|
| Wardrobe | hinged shutters (0–95°, concealed-hinge axis 23 mm in from the edge), sliding shutters (2 tracks), drawers, pull-out trays, trouser racks (slide), adjustable shelves (position steps, not motion) |
| Kitchen base / wall | hinged shutters, tandem drawers (full extension), pull-out pantry / bottle units (vertical frames sliding out), lift-up (top hinge / parallel lift), corner units (phase 2: fixed set only) |
| Dresser, bedside, TV unit, study, filing | drawers (¾ or full extension by runner type), shutters |
| Bed | storage lid (head hinge, gas struts), bed drawers (slide) |
| Sideboard | hinged / sliding shutters |

## 3. Runner and hinge truth
Travel limits come from the hardware chosen in the spec:
- runner length and extension type;
- hinge opening angle: 95°, 110°, 165° families.

This is the same data the hardware schedule already prints. Hardware definitions are reusable components, one
definition per hardware model.

## 4. Validation
- **Every moving part, at every state, against:**
  - the carcass;
  - the neighbouring parts (e.g. two adjacent shutters opening together);
  - room walls and other furniture.
- **Built-in furniture in the room:** a drawer must open fully without hitting the bed. This adds a clearance rule to
  the layouts: drawer and shutter swing envelopes become keep-clear zones.

The interactive gate (QUALITY_ACCEPTANCE_CRITERIA.md) applies per type. Visual review comes before "professional-ready".
