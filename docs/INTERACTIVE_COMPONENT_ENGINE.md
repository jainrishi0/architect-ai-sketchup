# Interactive component engine (design, not implemented)

**Current state (38e57aa):** **nothing moves.**
- Doors, windows, shutters and drawers are static geometry.
- What exists and helps:
  - every moving part is already its own component or child node;
  - hinge and pivot positions are known in the generators (e.g. `openings.door` pivot `(x0 + fw, face)`);
  - sliding sashes sit on known tracks;
  - drawer runner travel is known (`casework._drawer`, `box_d`).
- **Gap:** casework drawers are flat sibling nodes (front, sides, back, bottom, runners), not one drawer assembly, so they cannot move as one.

## 1. Options studied
| Option | How | Verdict |
|--------|-----|---------|
| A. SketchUp Dynamic Components (`dynamic_attributes`, Interact tool, `onClick` ANIMATE) | write DC attributes so the native Interact tool opens a door | **research spike only.** The DC attribute format is not part of the documented Ruby API. Forum threads show no supported Ruby call to fire `onClick`, so it cannot be tested reliably from Ruby. It could be an optional *export* later, not the core |
| B. Scene-based animation (`Pages#add_frame_change_observer`) | open state stored in scenes | wrong tool: states are not scenes |
| **C. ARCHITECT AI motion system (recommended)** | engine emits a motion definition per moving assembly; Ruby applies transformations; optional animation through the documented `Sketchup::Animation` interface (`View#animation=`, `nextFrame`) | fully testable, undoable, saved in the .skp, independent of DC internals |

## 2. Motion definition (engine → model)
Every moving assembly becomes **one component instance** (the moving part plus everything that moves with it: shutter
+ handle + hinge leaves on the shutter side). Its `motion` attribute (JSON) holds:

```
{ "type": "rotate" | "slide" | "tilt" | "fold" | "lift",
  "axis_origin": [x, y, z],  "axis": [dx, dy, dz],       # in the parent's coordinates
  "range": [min, max], "unit": "deg" | "mm", "closed": 0,
  "state": 0,                                            # current value (persists in the .skp)
  "base": [16 floats],                                   # closed transformation, the reset target
  "group": "W1-sashes",                                  # assemblies that share a track
  "linked": [...], "sequence": [...],                    # bi-fold / folding: child panel follows parent by a rule
  "clearance": "swing" | "travel" }
```

Rules:
- the transformation is always recomputed from `base`, never accumulated, so there is no drift after 1000 cycles;
- `state` and `range` are validated;
- "closed" restores `base` exactly.

## 3. Mechanisms (what each component really does)
| Component | Mechanism |
|-----------|-----------|
| Hinged door / shutter / casement | rotate about the hinge line; range 0–90° (doors to the stopper angle, e.g. 100°) |
| Sliding door / sash | slide along the track vector; range = overlap travel; tracks in one group must not pass through each other |
| Pocket door | slide into a wall cavity (needs a cavity wall in the wall engine) |
| Bi-fold / folding | panel 1 rotates about the jamb, panel 2 counter-rotates about the shared hinge; the hinge point follows panel 1 (linked chain) |
| Pivot door / window | rotate about an off-edge pivot axis |
| Tilt-and-turn | two motion channels: tilt (bottom-hinge axis) **or** turn (side axis), mutually exclusive |
| Awning / hopper | rotate about the top / bottom axis, limited by stays |
| Double-hung | vertical slides with sash interlock limits |
| Drawer / tandem / pull-out | slide normal to the front, range = runner extension (full or ¾); the drawer box, front and handle are one assembly |
| Lift-up shutter | rotate about the top axis (hinge-lift) or lift + rotate (parallel lift, two-stage) |
| Bed storage lid | rotate about the head-end hinge; gas struts follow (strut length recomputed per state, or shown closed / open only) |
| Corner kitchen mechanisms | phase 2: fixed set of known mechanisms only |

## 4. Interaction (SketchUp side)
- **Context menu** (`UI.add_context_menu_handler`) on any instance with `motion`: Open / Close / Open to… / Reverse swing / Reset all.
- **Panel controls:** a slider per selected assembly (0–100 %), plus "Open all in room" and "Close all".
- **Optional "Operate" tool** (a Ruby `Tool`): click a part to toggle it. Animation uses `View#animation=` with a `nextFrame` class: one active animation per view, as the API requires.
- **Undo:** every state change is one `start_operation` step ("Open W1 sash 2"), and animation frames are not undo steps. Reverse swing rebuilds the assembly (mirror) as one step.
- **Save / reopen:** state lives in attributes, so it survives. On load, the transformation is verified against `base` + `state`.

## 5. Collision and clearance
- Before a move, the engine and Ruby check the swept volume of the moving assembly against the room's other parts at 5 steps between the current and target state.
- Swept volume is approximated by the assembly's oriented box at each step, then confirmed with the exact mesh test already used in `furniture_review.overlap`.
- On a clash, the move stops at the last free state and reports what it hit ("Wardrobe shutter S1-1 stops at 72°: hits Bedside table"). Moves are never forced through geometry.
- Layout rules reuse the same swing and travel envelopes (door / window keep-clear zones already exist).

## 6. Tests (interactive gate)
Per assembly type, in SketchUp:
- initial state = closed;
- open fully; partial (35 %); close;
- 50 open/close cycles, then the transformation equals `base` to 1e-6;
- a collision stops at the right state;
- undo restores the previous state;
- save → reopen → state kept;
- reset;
- the parent component is edited or replaced (regenerate) and its motion data is kept.

Engine tests cover axis and range math, linked folding chains and swept-volume clash detection.

## 7. Native vs custom
- **Native SketchUp:** transformations, attributes, undo operations, context menus, tools, `Animation`.
- **ARCHITECT AI custom:** motion definitions, mechanisms, limits, collision, state management, UI.

DC Interact compatibility is not provided, and would be a separate optional export after a research spike.
