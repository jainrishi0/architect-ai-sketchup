# Model gaps found while tuning ARCHITECT AI Render (round 4, 2BHK scene)

What the render translator cannot invent (real 3D rule). Found on the furnished 2BHK exported from SketchUp.

## Missing or too plain in the model
- Ceilings: flat paint plus a thin cornice. No cove tray, no cove LED strip (only the kitchen under-cabinet strips exist), no drop or raft ceiling, no lit panels. The owner references (07, 57, 58) are built on glowing coves.
- Lamps: no bedside lamps, table or floor lamps, sconces. Only downlights (43) and 3 dining pendants. Night scenes have no warm pools.
- Curtains: no rail in the living room, sheers are flat sheets; windows are plain sliding frames (no arched or glazed-bar frames as in reference 06).
- Walls: no wall panels, niches, fluted or veneer panels, murals, mouldings or picture rails (references 06, 07, 08).
- Kitchen: one straight counter only, no wall cabinets, island or appliances in detail. The kitchen is a 2.6 m box.
- Furniture: sofa is a plain box-with-cushions in grey, no boucle or velvet geometry, no quilting or folds on the bed except the library bed; no coffee-table styling beyond books and a vase; no rug fringe or pile.
- Floors: herringbone parquet floor carries no picture in SketchUp (colour only); the translator now lays the library texture itself, but real plank geometry or a bevelled edge would help.
- Doors and openings: opening between living and dining is a bare hole (no frame or arch).
- Greenery, books, art in niches, mirrors: almost none.

## Translator facts the modelling agents need
- A material shows a real picture only when the SketchUp material carries a texture (OBJ map_Kd) or the library set exists on disk; names must keep the `AI_` library names.
- Light fittings must be named Downlight / Pendant / Sconce / Lamp / Cove and use the LED emitter material to become real lights.
- Keep ceiling at one level; furniture groups on tags AI Furniture / Decor / Joinery / Soft furnishings / Sanitary (the camera planner reads them).

## Not yet judged against the 59 owner references
Side-by-side comparisons (reference vs ours) were not produced in this round; see the report.

## Bedroom 39 round (Warm evening preset): what the render now detects and what the model must provide
Name fittings so they become real lights (tokens split by space, underscore or dash; case does not matter):
- Line lights (a thin bar, longest side >= 0.3 m, second side <= 0.25 m): `LED`, `LED strip`, `LED profile`, `cove`, `shelf LED`, `shelf light`, `wall wash`, `uplight`, `light slot`, `niche light`, `backlight`. A big panel that merely contains the word cove (for example a cove ceiling) is NOT turned into an emitter.
- Opal globes: `globe`, `opal`, `orb` (under 0.5 m): a point light plus a glowing material per globe, so a hanging string of five gives five glows.
- Pendants / linear bars: `pendant`, `chandelier`, `linear pendant`, `loop pendant`, `light bar`, `linear light`. Rods, cables and canopies are skipped by name (`rod`, `cable`, `canopy`, `stem`, `wire`).
- Wall and table fittings: `sconce`, `wall light`, `wall lamp`, `picture light`, `table lamp`, `floor lamp`, `bedside lamp`; the shade must be a separate mesh named `... shade`.
- Downlights: any small (< 0.3 m) disc using the LED emitter material becomes a soft spot cone.
Material names that now map to real finishes: `velvet`, `boucle`, `bronze mirror` / `smoked mirror`, `smoked glass` / `tinted glass` / `dark glass`, `brass` / `bronze` / `steel` / `black metal`, timber without a picture (grain is added). Name the material, not only the object.
Still missing for the reference (39): wardrobe contents on shelves with LEDs under each shelf, loop pendant geometry, swirl feature panel, mirrored left wall, visible ceiling coves; the render can only light what is modelled.
Bedroom39.skp (r5) findings: (1) no ceiling plane: the room showed the sky and lit blue; the renderer now lays a render-only warm-white ceiling at the top of the walls when the camera is inside and nothing is above it (result.json lights.ceiling_cap) - please model a real ceiling. (2) the model has no room records, so the Render page has no room camera for it ("current view" was outside the house). (3) wardrobe contents (clothes, folded stacks) are not modelled, so the smoked glass shows only dark shelves; bedding, bench and rug carry no weave or fold geometry.
