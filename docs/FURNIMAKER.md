# FurniMaker: a furniture photo to a SketchUp model

**Extensions > ARCHITECT AI > FurniMaker** (also on the toolbar). Choose a photo, say what the piece is and give its real size, in any unit (5' 3", 63 in, 1600 mm, 160 cm, or a bare number in the project's unit). FurniMaker makes a SketchUp model and places it. **Change its size** then takes a new width, depth and height; **Save to the model library** puts it under its kind, so every house build can use it.

It is a clean-room take on the photo-to-SketchUp loop of FurniMesh and SUAPP AIM. The study is in `replica/recon.md` and `replica/features.csv`, made from public pages only. Everything runs on this computer: no photo or model leaves it.

## Three routes

| Route | How | Best for | Result |
|---|---|---|---|
| Clean parts from the photo's design (design) | the local vision model (qwen2.5vl) chooses the style from fixed options; the photo's pixels give each part's colour; the procedural engine builds the piece from named parts | benches, side tables | a clean model like a library one: crisp parts, crowned upholstery, tinted textures (velvet, linen, boucle, leather, walnut, marble), PBR metal and glass, exact size; the choices and colours can be changed and rebuilt |
| Shape from the photo (mesh) | TripoSR (MIT) on the local GPU, from one photo | sofas, armchairs, chairs, lamps, decor | one smoothed surface, its material regions (usually 2-4), 10 000 / 25 000 / 60 000 faces |
| Built from parts (parametric) | the local vision model reads the photo; Furniture Studio builds real construction | tables, cabinets, desks, beds | editable parts and joinery at exact sizes |

**Automatic** picks the design route for the kinds that have a design (bench, side table), the mesh route for seating, lamps and decor, and the parametric route for the rest.

**A room photo:** drag a box round the piece on the photo; only the box is read (all routes). A click keeps the box; **Whole photo** clears it.

### The design route

1. **Style.** The vision model answers multiple-choice questions for the kind. It can only pick listed options; anything else falls back to the first option, with a note.
   - Bench: arms (rolled scroll, square, bolster, none), set in or at the ends, base (slab legs, four legs, metal frame, plinth), sides (two-tone or upholstered all round), upholstery (velvet, linen, boucle, leather), frame material (smooth lacquer, wood with visible grain, metal, leather), metal trim.
   - Side table: style (C table, pedestal, four legs, block), square or round, top (smoked glass, clear glass, marble, wood, metal), frame, trim, and what stands on it (nothing, or decanters and glasses).
   - A near-black frame read as wood is built as black lacquer, with a note: wood grain cannot show on it, and the small model calls any dark frame wood.
2. **Colours.** The model names each part's colour family from a fixed list; the photo's own pixels give the shade. The pixels are clustered in Lab, the cluster nearest the family wins, and its median colour is used. A dim photo is lifted a little (up to x1.15) and its haze countered (chroma x1.1). Nothing darker than a real dark finish (Lab L 14).
3. **Build.** `Procedural::Furniture.bench` / `occasional_table` build the piece at the confirmed size from named parts:
   - a bench: one upholstered body lofted front to back through its side outline, so every edge (front, back, ends, underside) rolls over on a bullnose and the seat and arm tops crown 9 mm. Two-tone: the front and back faces and everything below the rolled seat edge take the frame material, the upholstery stays on top, as on a two-tone upholstered bench. The scroll arm is a round roll whose inner side sweeps down into the seat on a long concave curve and its outer side on a short one, every arc tangent to the next (no undercut); a roll set high above the seat stands on a neck. Slab legs under the rolls, flush with the faces. The metal line is inlaid in the faces: a rail along their foot, a post up each leg's outer edge and on up the roll's end;
   - a C table: three thin panels meeting edge to edge (a top, one upright at the front, a base plate that slides under the seat), no frame bars; a 10 mm lip of the frame material makes the top a tray. Smoked glass read as a neutral colour (its reflections) is built as bronze smoke;
   - a decanter set, when the photo shows one: a round and a cut octagonal decanter in hollow crystal with whisky in and faceted stoppers, a coupe and a tumbler, standing on the tray (tops 380 mm and up);
   - every outline is checked for folds before building, every part is a closed solid.
4. **Edit.** The choices and colours come back to the window as menus and colour pickers. **Rebuild with these** builds again without reading the photo; a wrong choice, colour or size is refused and the last good design is kept. The copies already placed are replaced by the rebuild (one undo).
5. **Size.** **Change its size** takes a new width, depth and height in any unit. A design is rebuilt at the new size, its arms, legs and rolls re-proportioned, never stretched; a mesh is stretched to it. Copies already placed change with it.

### The mesh route

1. **Background.** Kept as is when the photo is already cut out (transparent PNG). With a box drawn on the photo, or a busy background, SAM 2.1 (local, `tools/ai_models/sam_run.py` in its own venv on A:; the box is the prompt, a centre point when there is no box) cuts the piece out. A plain-background photo, or SAM missing, uses `border_cutout` (the piece told from the photo's own border: plain background removed where it touches the border, a busy one split by a random walker). A local rembg model (u2net etc. in `u2net\`) is used only if its file is already there. Nothing is ever downloaded (rembg's default, bria-rmbg, 1 GB, used to start downloading by itself on the first ordinary photo and the run hung for 20 minutes). The result's stats say which cut-out was used (`cut_out`: photo, sam, border, or the model's name).
2. **Shape.** When TRELLIS.2 is installed (`tools/ai_models/trellis2_run.py`, its own venv on A:, DINOv3 weights in place) it makes a **textured** model from the photo, with the cut-out as its mask (512 pipeline, low VRAM, about 6 to 7 minutes; the window says so): the model comes into SketchUp as one material carrying the texture image, each triangle on its own UVs. Otherwise (or if TRELLIS.2 fails, or `FURNIMAKER_BACKEND=triposr`), TripoSR turns the photo into a coloured mesh in about 20 s on the RTX 3080 Ti (then steps 3 and 4 below apply). The result stats say which: `backend`.
3. **Clean-up.**
   - Loose crumbs are dropped.
   - The piece is turned to face the front. Its backrest or headboard goes to the rear; a piece without one has its footprint squared to the axes.
   - Its surface is Taubin-smoothed (the network's ripple goes, the size stays).
   - It is reduced to the face budget.
   - Colours become material regions: clustered in Lab with lightness at half weight (light and shade change lightness more than hue); near clusters merge; labels are smoothed over neighbours; islands under 1.5 % join their neighbour; a patch enclosed by one region and of nearly its hue (glare, shadow) joins it.
4. **Size.** It is scaled to the width, depth and height you confirm (a photo has no scale).
5. **SketchUp.** SketchUp builds it as one component with soft, smooth edges, standing on the floor, front to -Y.

## Setup (done 2026-11-13, approved by the owner)

`A:\SKETCHUP\FurniMaker\` holds:
- `TripoSR\`: the source, MIT;
- `venv\`: Python 3.12, PyTorch 2.6 with CUDA 12.4, transformers 4.46 (TripoSR's weights need 4.x), rembg, trimesh, PyMCubes, fast-simplification;
- `hf\`: the TripoSR weights, about 1.7 GB, from Hugging Face `stabilityai/TripoSR`;
- `u2net\`: rembg's model (not installed on 2026-11-17: see Background above);
- `jobs\`: one folder per run, with its log;
- `test\`: three CC0 photos from Poly Haven, for the self-test.

`torchmcubes` (a CUDA build) is replaced by a PyMCubes shim in `extension/architect_ai/furnimaker/furnimaker_mesh.py`.

Set `ARCHITECT_AI_FURNIMAKER` to use another folder.

## Room Generator

**Extensions > ARCHITECT AI > Room Generator**, or step 13 of the panel. A photo of a whole room becomes that room in SketchUp, furnished to the plan the photo shows. Everything runs on this computer.

1. **Read.** The local vision model (`furnimaker/room_design.py`, qwen2.5vl) lists every piece it sees as a kind from a fixed list (bed, bench, side table, bedside, lamps, pendant, rug, sofa, armchair, tables, chairs, desk, wardrobe, decor...), with its place in the room (left or right of the main piece, at its foot, on the ceiling, against a wall...) and its box in the photo. It names the finishes: the floor (herringbone or plank wood, marble, tile, carpet, concrete), the walls, the feature wall behind the bed or sofa, and the rug's shape. The photo's pixels give every colour, as in FurniMaker.
2. **Plan.** The pieces are laid out by role round the main piece (bed, sofa, dining table or desk), in the size you give (any unit; the back wall where the photo's is) or inside the room you select. A bedroom, for example: the bed centred on the back wall in front of the feature wall, a bedside each side with its lamp, the bench at the foot, the C table beside it, the round rug under the foot, the pendants above.
3. **Build.** Floor and walls in the photo's finishes (a new room only), the feature wall, and each piece from the engine's own generators: the bed, bedsides, lamps, floor lamp, rug, pendants, sofa, armchairs, coffee and dining tables, chairs; the bench and side tables through FurniMaker's design route, read from their boxes in the photo. A kind with no generator comes from the model library (step 6) when it holds one, else it is listed as not built: nothing is stood in for. One undo.
4. **Edit.** The list comes back as a table: keep or drop a piece, change its kind or its place, and rebuild; the rebuild replaces the room.

Limits: the small vision model's boxes are approximate and it can miss pieces (in the test photo it first called the pendants "lighting"); the plan follows roles, not the photo's exact positions; a piece's style is read in detail only for benches and side tables (the rest use the generators' own designs, in the photo's colours).

### In a space of the project (added 2026-11-13)

The window's **A space of this project** list holds every room of the open ARCHITECT AI house (its rooms with an outline: "Bedroom 3 - Ground (G-R4, 14.2 m², builds as bedroom)"). Pick one, give the photo, Generate: the room is built **inside that space**.

- **Where:** the largest rectangle inside the room's outline (an L-shaped room uses its bigger leg), 20 mm in from the walls, at the room's own floor level (found straight down through the house to its "Floor finish - <storey>" surface) and clear height (to the ceiling above it).
- **Facing:** the back wall (the bed's head, the kitchen's run) is set across from the room's door, else on its longest wall; or chosen by hand (north, east, south, west).
- **In its type:** the space's type wins over the photo's reading. A kitchen is built as a kitchen, by the casework engine in the photo's layout (straight or L; U, galley and island built as an L, noted), with the photo's unit, worktop and splashback colours; a room too small drops the tall unit, then the fridge space, then the L. A bathroom gets its shower in the corner, a bathtub on the right wall, the vanity, the WC (400 clear each side of its centre) and the washer along the walls, 600 kept clear at the door; a utility room the same way. Bedrooms, living and dining rooms, studies, dressing rooms, pooja rooms, foyers, balconies and home theatres are laid out round their main piece, the rest along the side walls; wardrobes, TV units, consoles, bookshelves, shoe cabinets and mandir units are built as joinery by the casework engine when the model library has none, a desk as a table.
- **The house's own pieces** in that space (its furniture and styling; a kitchen's joinery; a bathroom's fittings) are moved to the hidden tag "AI Replaced by Room Generator", never deleted: show the tag to bring them back.
- Bedrooms read a **platform bed** (no headboard, a wide upholstered plinth) when the photo shows one; the **feature wall** takes the colour measured above the bed and its width from its box in the photo, floor to ceiling; the floor colour is measured at the photo's foot and the walls at its sides; pendants are deep domes, two never touching.

Limits: the house is taken as moved, not turned (turn the room by hand for a turned house); a kitchen's hood ducts out through its back wall (noted: check it is an outside wall); the kitchen reading has been tried on a kitchen render (layout, colours and fridge right, a tall unit missed), the bathroom reading only with a written one; neither yet with a real photo.

### Design Reader (added 2026-11-13)

**Extensions > ARCHITECT AI > Design Reader**, or the **Design Reader…** button in FurniMaker and the Room Generator. The owner's rule: a model made from a photo copies it exactly, so the photo is studied before anything is built and the model is checked against it afterwards.

1. **Read every detail.** The photo is cut into overlapping zones (a room: ceiling, back wall, each side, floor, centre; a piece of furniture: whole and four quarters) and each is read at full resolution for every distinct element. Each element is then cut out and read close up: its parts, form, edges, proportions, material, finish, pattern, how it is fixed, the light it gives; its colour is measured from its own pixels. The result is a specification in the window and a spec sheet (Markdown, one tick-box per element) to build from.
2. **Check the model.** With the camera where the photo's stood, the current SketchUp view is compared with the photo zone by zone: the differences a client would notice (missing, extra, wrong shape, size, position, colour, material, lighting) and two measured scores (colour, edge structure). The match is the lowest score of any zone; it is called a match only at 90 % with no differences listed.

**Who reads:** the best vision model on this computer (qwen3-vl 8B instruct when installed, else qwen2.5vl), or a cloud vision AI (Anthropic, Gemini, OpenAI-compatible) as soon as its key is saved under AI connections: the photo is then sent to that service and it bills your account.

Limits, plainly: on the owner's bedroom photo the small qwen2.5vl 7B listed 40 elements in 7 minutes but repeated names, called every edge "fully rounded" and got materials wrong. **qwen3-vl 8B instruct** (installed 2026-11-13; its plain tag is a thinking build that gives no answer here) reads far better in 9 minutes: the mural as "a multi-panel textile screen with a bamboo and bird motif, folded in an accordion", the linear pendant "suspended by thin wires", the ceiling's "two long, narrow, parallel slits angled diagonally", the bedside as "a low platform with a shallow recessed basin", the branches in their vase. It still repeats an element seen from two zones, rates most edges the same and misses the fluted columns' count: a good assistant's reading, not yet a professional's. The cloud route is written but untested (no key set). The reading does not yet drive the generators by itself: the Room Generator still builds from its own reading (which now includes the mural, panels, niches, ceiling and lamp style), and elements it has no builder for are listed, not built. The check needs the same camera as the photo; a different view scores low for position alone.

### Room Generator: the architecture, and a design check (added 2026-11-13)

- **Architecture read and built:** the feature wall as panels (curved like a folding screen when the photo shows it, their count from the folds in the pixels) carrying **the photo's own mural** (its crop above the bed, trimmed to the mural's colour, mapped across the whole wall); fluted column groups beside it; flat side walls with a long shallow lit niche and a shelf ledge; a ceiling cove and slot lights; a platform bed with its boucle plinth carried out to the sides and polished bronze troughs for bedsides; a glass column lamp on the bedside; a linear pendant on wires. The architecture is asked in its own question and the lamp from its own crop (one long question lost the boxes).
- **Design check before building:** the plan is measured against the room and each failure answered: a walkway under 600 beside the bed (a 1500 bed instead), under 750 to walk past the bench (left out), a pendant under 2100 away from the bed (raised), a piece outside the room (left out); wall pieces keep clear of a door near their wall. Every change is told to the owner.
- **Still not matching the owner's bedroom photo** (see `A:\SKETCHUP\FurniMaker\review\design_read\bedroom_spec_claude.md`, the line-by-line specification and the open differences): the dropped ceiling band, the mural's width and four panels, the column groups (the local model answers "no"), the domes' tilt, the linear pendant, the bedding and the rug size.

### Real 3D only (the owner's rule, 2026-11-13)

What is built from an image must be the same as the image **in the real 3D model**: every form, depth, line, material and light, until the owner asks for a change. A photo is never projected or pasted onto the model to look like a match; that was tried on 2026-11-13 (it measured 98.9 % from the photo's viewpoint and smeared from every other) and the owner rejected it, so it was removed. The photo may be used to read from, to measure from and to compare against, and for a surface that is itself a picture (a mural's artwork).

### One command, the same room again: the saved specification (added 2026-11-13)

A file `<photo name>.spec.json` beside a photo is that photo's **specification**: the reading (pieces, places, finishes, architecture, colours, the room's size) after a person or a stronger reader has checked it against the photo. When it is there, **Generate** (or the command line: "build the room from this photo") uses it as it stands, with no new reading: the same photo gives the same room at once, in a room of the specification's own size.

- **Writing one:** generate once, correct what the reader got wrong (the list in the window, or the keys below), and save the reading as the spec; or have Claude write it with the `design-reader` skill. Keys the builders read: `room_type`, `room_size` [w, d, h mm], `items` [{kind, role, box, colour, design {…}, colours {…}}], and `finishes`: `floor`, `walls`, `feature_wall`, `back_wall` (curved panels like a folding screen), `feature_panels`, `feature_share` (of the back wall's width), `feature_image` (the mural's own artwork), `feature_image_from`, `pilasters`, `side_niches`, `niche_decor`, `ceiling` (dropped band / cove / slot lights), `pendants` (tilted pair at the ceiling), `floor_lamp` (glass column with a globe), `linear_light`, `vase_style`, `bed` (no headboard, low platform), `rug_shape` (round; "round with a lobe" adds a smaller round out to the front right, one outline), `rug_size`, `rug_pile`, `backlight` (a lit strip behind a curved screen at each outer edge: only behind it), `pendant_size`, `corner_radius`, `floor_scale` (the floor pattern larger or smaller), and the colours `floor_colour`, `wall_colour`, `ceiling_colour`, `feature_colour`, `rug_colour`, `bedding_colour`. A bed item may carry `size` [mattress width, length]; a bench's `design` may carry `arm_inset` (how far in its rolls stand, as a share of its length).
- **The owner's bedroom:** `A:\SKETCHUP\FurniMaker\test\bench\bedroom_ref.spec.json` (with `bedroom_ref.mural.jpg`). Proved end to end in SketchUp: the Room Generator's own action with only the photo built the 5600 x 6500 x 3000 room with every element of the specification, nothing left out.

### The owner's bedroom, measured (2026-11-13, evening)

Sizes taken from the photo through its camera (eye 1400 high, 40 degrees, 1800 in front of the room) and built into the generators:

- **Bed:** a 2000 mattress on a boucle platform 2584 wide and 80 longer than the mattress, 250 high; two soft square pillows a side (830 wide, 310 over the mattress); the duvet down the mattress's sides to the platform, its top turned back.
- **Bedsides:** from the bed outward a plinth (380), the bronze trough (660) and a plinth (100) to the side wall, all 700 deep and 250 high. The trough is a dark mirror-polished top with a bowl of bronze hanging under it.
- **Ceiling:** one flat plane at 2700 (read again at 4x: there is no dropped band - the curve that looked like a band's edge is the ceiling meeting the curved wall); one small unlit downlight each side, 380 from the back wall; two dark slots 1115 and 1250 from the left wall, stopping 1300 short of the back wall.
- **Domes:** two half spheres 570 across, turned 28 degrees apart, touching each other and the ceiling (no stem), in front of the bench.
- **Bar light:** two bars 860 long, 120 apart, the lower 760 over the floor, a small lamp head under the upper bar's end nearest the bed.
- **Glass lamp:** a clear cone 640 high (276 across at its foot) with three wires up inside, a black collar, a smoky globe 266 across.
- **Bench:** 2100 long; its rolls and legs 15 % in from the ends; one rail from leg to leg.
- **Rug:** 4100 across with a lobe 2150 across out to the front right, one outline; its edge plain.
- **Backlight (the owner's addition, not in the photo):** a warm LED strip up the back of the screen near each outer edge, **only behind it**: it lights the wall behind the screen, so a line of glow shows in the gap at each edge and the wall's face in front stays unlit.
- **Lights the owner had removed:** the two outer downlights of the ceiling band are fittings without light (no pool on the corner walls), and the bar light over the bedside throws none (its small lamp head shows).

### The room by its own lights: V-Ray (added 2026-11-13)

`vray_lights.rb` uses V-Ray for SketchUp's own Ruby API. When V-Ray renders (its own buttons, or **Extensions > ARCHITECT AI > V-Ray: Render This View by the Room's Lights**), the fittings the generators name become V-Ray lights as the model is exported: recessed downlights (spots), LED strips and backlight strips (rectangles), pendant shades and lamp globes (spheres), in lumens. Nothing is added to the model. The glows drawn for SketchUp's own view (a spot's pool, the backlight's halo) are made clear in the render, because the real lights throw them.

- **The menu command** renders the current view as a room by its own lamps: no sun; three soft lights with no fall-off (from above the camera, a mostly downward one from under the ceiling, a shadowless one from the floor up for the ceiling); the camera balanced for the lamps (2800 K); less colour carried between surfaces (GI saturation 0.45); the denoiser on; automatic exposure. The picture is saved beside the model (`<model>_vray.png`).
- **Tuned by measurement against the owner's bedroom photo:** `review/measure.py` takes the mean colour of 17 zones (ceiling, walls, mural, bedding, rug, floor, niche) in the photo and in the render. Saved linear (the error above) the first render differed by 37.5 of 255 on average and the best tuning reached 13.0; saved correctly, the constants as they stand give 15.7 (13.0 without one zone that lies on a shadowed part of the photo), with true colours. They are a look, not photometry.
- **A piece's `shift`** [across, toward the back wall] in a reading moves a C table, bench, vase, lamp, bar light or pendant a little from where the plan puts it.
- **Saved as shown:** the picture is saved with V-Ray's display correction baked in (`save_vfb_image(path, apply_color_corrections: true)`). Saved without it the file is linear: every colour's contrast and saturation about squared (a dusty pink bench read coral, warm lamps orange). Every render before 14 November was saved that way, and the lights had been tuned against that error; they were retuned after.
- **SketchUp's own view** of a generated room gets what SketchUp itself can show (`RoomGenerator.light_view`): ambient occlusion, and an environment for reflections (the extension's own image of a soft-lit room, `textures/soft_room.hdr`) so polished metal and glass mirror something. SketchUp does not compute lamp light.
- **Real cloth, in every renderer:** a generated room's bedding is the texture library's scanned cloths in the photo's colour (linen for duvet and pillows, a knit for the turned-back band), laid across each piece as one cloth (`Furniture.lay_cloth!`: left to itself SketchUp places an image on every small face separately and a creased pillow shows it in splinters). A bench's `design` may ask `upholstery: velvet` (library), `suede` (the extension's own neutral nap) or `plain`.
- **Blender too:** **Extensions > ARCHITECT AI > Blender: Render This View by the Room's Lights** (`BlenderLink.picture`) sends the model to Blender with its images (OBJ with texture maps), wires each material's relief and roughness images beside its colour image, makes the same fittings into lights, adds soft daylight-white lights under the ceiling along the view, clears the painted glows, and renders in Cycles. The picture is saved beside the model (`<model>_blender.png`). SketchUp waits while Blender renders (about 80 s for 1100 x 1158 here).
- **A sharper mural:** `furnimaker/upscale.py` enlarges a small crop four times with Real-ESRGAN on this computer, when its weights are installed (`<FurniMaker home>/upscale/weights/RealESRGAN_x4plus.pth`, 64 MB, BSD 3-Clause, downloaded on 14 November with the owner's approval; checksum checked against the release). The Room Generator's reader uses it for a mural it crops. Its fine detail is the network's invention from the crop, not more of the original artwork.
- **Limits:** needs V-Ray for SketchUp (7.x here) with its licence. V-Ray's sun is put out in the renderer at export; changing it through V-Ray's scene from Ruby froze SketchUp on this machine. A render started from V-Ray's own buttons gets the fittings' lights but keeps the owner's sun, sky and exposure.

### Better models and textures: the asset sources (added 2026-11-14)

The owner's choice of sources better than 3D Warehouse, built into the panel's Library step, the Room Generator and FurniMaker ("Better models and textures"), and offered to any AI that plans with ARCHITECT AI: the Command bar's local model, Claude or another AI through the MCP bridge, using `models_library` (sources plus advice), `models_source` and `models_add`.

- **Chaos Cosmos** (free with V-Ray: 30,000+ render-ready, correctly scaled models with their own materials). It opens in V-Ray's own Cosmos window by V-Ray's own command (`Models.command('Chaos Cosmos')`), signed in with the owner's Chaos account. V-Ray's Cosmos link can fetch packages only by their id, and searching happens in its window, so a model is placed by hand from there.
- **Architextures (ARTX)**: seamless textures whose size, pattern and colour can be adjusted, through its SketchUp extension if installed, else its site. **AmbientCG**: free CC0 PBR textures.
- **identic.ai**: a model from one photo; it does not come at real size, so set its size first. FurniMaker builds a piece at its real size and is tried first.
- **Using them:** select a placed model and click "Add the selected model to the library": the Room Generator then uses it for that kind. A material from a source, named in a room's reading as `floor_material`, `wall_material` or `feature_material`, is used for that surface.
- **The advice** (`Models::ADVICE`): Cosmos first for anything rendered, then FurniMesh, then 3D Warehouse; Architextures or AmbientCG for materials; FurniMaker for a piece from a photo.

### Island kitchens (added 2026-11-14)

A kitchen read as an island is built as the run along the back wall plus a free-standing island before it (`RoomGenerator.island_plan`). The island has walnut drawer units facing the run, a stone top with waterfall ends and an overhang on the room side, and bar stools. It is placed with 1050 clear to the run and 900 in front, in 600 bays from 1200 to 3000 long. A room too small for that gets the L, and the owner is told. Its doors and drawers open by click, as all casework does (Dynamic Components).

### Render and compare with the photo (added 2026-11-14)

Step 4 in the Room Generator and in FurniMaker. **Render and compare** renders the model with its own lights (V-Ray or Blender) and measures the picture against the photo. The Room Generator renders from the scene "Photo's viewpoint", which every generated room now gets; FurniMaker renders the current view against the photo or the box drawn on it. It shows the photo beside the render, and a light map: red where the render is brighter, blue where it is darker. It also reports the difference, contrast, saturation and warmth, with advice in words (`photo_match.rb`, `furnimaker/photo_match.py`). It measures light and colour, never shape, and changes nothing. The whole method is in `docs/PHOTO_MATCH.md`.

### "Change this or that"

After a room is generated, a change touches only what is named and the room is rebuilt in place: in words on the command line ("make the rug 3 m", "leave out the bench", "bedding a darker grey"), or the action `room_generator_change` (`finishes` {key: value}, `drop` [kinds], `set` [{kind, colour}]). Proved: rug 4200 to 3000 and back, one room in the model throughout, everything else as it was.

### The room is read before a design goes into it

For a space of the project the room is analysed first and told to the owner: its doors, its **windows** (and which walls they are in), its **beams**, its floor level and clear height. The back wall is then a wall with neither a door nor a window, across from the door when there is one; pieces along a side wall go past a window, never across it, and keep clear of a door's swing. **Nothing of the structure is ever changed**: no wall, window, door or beam is moved, resized or removed (the house's own loose furniture in the space is only moved to a hidden tag).

### Organic lattice: the terracotta chandelier (added 2026-11-18, rebuilt as a true 3D lattice 2026-11-19)

A porous, rounded clay pendant with bell outlets, built as real 3D from a photo that has been read, never mapped onto the model.

1. **Read** (design-reader): SAM 2.1 mask of the fitting (`tools/ai_models/sam_run.py`), MoGe-2 metric depth (`tools/ai_models/moge_run.py`), rim ellipse of every outlet and the rod positions, written to `SPEC.md` first.
2. **One command:** `bash tools/organic_lattice_run.sh <WORKDIR>` (WORKDIR holds `ref.png`, `sam/chandelier.png`, `moge/moge.npz`). It runs, in order: `tools/organic_lattice_build.py` (package), `tools/organic_lattice_skp.rb` (hidden SketchUp: component, fitted shot, six orbit views plus a 3/4 from below), `tools/organic_lattice_blender.py` (windowless Cycles, emissive 2700 K), `tools/organic_lattice_measure.py`, `tools/organic_lattice_sbs.py`, then the 2.4 m long variant.
3. **The model** (`engine/architect_engine/organic_lattice.py`): a branch graph as dense medial balls (each as large as the mask allows there, capped at 110 mm, centre one radius behind the MoGe front surface), so every branch is a round tube, holes are tunnels with visible walls, and branches seen at another depth stay at that depth. Flared bells with a narrow neck, a thick rounded lip (torus) and a deep hollow are smooth-unioned into the body. An opening removes slivers; marching cubes (<= 120k faces, the voxel grows to fit) and Taubin smoothing give the mesh.
4. **Glow:** only separate smooth revolved liners inside the outlets and the recessed diffuser discs (never a per-triangle threshold; nothing glows on the outer surface). Hole walls are lit by real lights in the Blender proof only.
5. **Suspension:** a fixing cap on the body, a 6 mm rod, a round canopy; all four rods end at one ceiling height.
6. **Honest limits:** one photo shows only the front. The back and the thickness of branches are inferred (tube radius from the mask width), not seen. The outlet rim check and the silhouette are partly by construction (the outlets are placed on the measured ellipses). Default size is MoGe's metric scale (about 1.74 m long); `terracotta_chandelier_2400.skp` is the 2.4 m variant. Test: `python -m unittest tests.test_organic_lattice` in `engine/`.

**Alternatives tried, 2026-11-19 (not shipped).** (a) An explicit hand-authored branch graph with a fit loop (round 4): open from every side but a tangle of noodles with a swollen centre and a front that no longer read like the photo. (b) TRELLIS.2 image-to-3D (`tools/ai_models/trellis2_run.py` on the SAM cut-out, seeds 42, 7, 123): elegant tapered branches with real tunnels from every side, but its own proportions and holes; aligned rigidly to the fitted camera the silhouette IoU is only 0.64-0.72 and no hole matches, and an image-plane demons warp toward the mask shredded the form into slabs. Code: `engine/architect_engine/organic_trellis.py`, `tools/organic_trellis_build.py` (env `OL_GLB`, `OL_NOFLOW=1`). The ball-tube lattice above stays the default because it matches the photo (silhouette 0.95, 5 of 6 holes >= 0.85).

### The command line

The panel's **Command** bar (above every step) and the Room Generator window's prompt line take plain words: "make bedroom 3 from this photo, then the kitchen from the second photo, then quantities". The AI turns them into steps from ARCHITECT AI's own list of actions (the same list the MCP bridge offers), shows them, and runs them in order when you click Run, or at once with **Autonomous** ticked. It stops at the first step that fails.

- **AI:** the local model on this computer (Ollama) by default. **AI connections** adds OpenAI-compatible servers (OpenAI, OpenRouter, Groq, Together, LM Studio, vLLM), Gemini or Anthropic, used only when you pick one and give its key; they use the internet and bill your account. Keys are kept in `%LOCALAPPDATA%\ArchitectAI\ai_providers.json` (or read from `OPENAI_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`) and never shown again.
- **Safe by design:** only listed actions run (no code is ever run from an AI's answer), at most 8 steps at once, and a step can use only photos you attached ("@photo1"), never a path the AI wrote.
- **Limits:** keys sit in plain text in that file, readable by programs running as your Windows user (like the MCP bridge's token); Autonomous runs model-changing steps without asking (each is one undo); the file-argument guard checks argument names (any path must be an attached photo).
- **From a terminal:** `py extension/architect_ai/ai/command_ai.py --ask "..."` plans the steps (planning only; SketchUp runs them). Any MCP client (Claude Desktop, other assistants) can drive the same actions through **Extensions > ARCHITECT AI > MCP Bridge**.

## Tested (procedural self-test `furnimaker_checks`)

**Design route** (`furnimaker_design_checks`), on the owner's room photo (kept on A:, never in Git):
- 163 bench and side-table variants (every arms, position, base, sides and trim combination, extreme sizes, every table with a decanter set where its top holds one, a round top keeping the set within its disc) build to their size from closed parts;
- the bench at the foot of the bed is read as scroll arms set in, slab legs, two-tone sides, a smooth (not wood-grain) black frame and a rose upholstery; the table as a smoked-glass C table with decanters on it (about 5 s each);
- built at 1900 x 460 x 560 mm (6' 2 3/4" x 1' 6 1/8" x 1' 10") and 450 x 450 x 500 mm to 0.5 mm, centred: one upholstered body with its faces and underside in the frame lacquer (over 250 faces), velvet textured and tinted, the frame untextured lacquer, the glass a C of three panels;
- the owner's edits rebuild (square arms, four legs, a blue); bad choices, colours, parts, sizes, edits and crop boxes are refused (6 + 4);
- the scene is saved for review (and the check fails if the file is held open elsewhere);
- a Cycles render through the Blender link: `A:\SKETCHUP\ProceduralEngine\blender_link\furnimaker_design_render.png`.

**Mesh route:**

The CC0 test photo `modern_arm_chair_01.png`, made into a 700 x 800 x 850 mm armchair in SketchUp, checked on:
- size to 1 mm;
- about 20 000 faces (from 85 000);
- 100 % soft edges;
- 2 to 5 material regions (the armchair: dark fabric and its wood frame, the backrest glare merged);
- facing the front: the backrest is in the rear quarter (rear top 786 mm against front top 534 mm);
- saved to the library and indexed at its size;
- a non-photo or an out-of-range size refused.

The run takes about 18 s on the GPU.

## Reviews (2026-11-13)

**Code review (second agent):** 8 findings, all fixed:
- a failed build now always answers the dialog;
- a process that stops without a result is reported at once;
- the photo and size are checked for both routes;
- normals are oriented by signed volume, also on meshes with holes;
- collapsed triangles are skipped;
- the preview path is URL-encoded;
- the undo operation stays safe;
- the model is checked when the job finishes.

**Gemini 6.8 / 10.** Next round, in its order:
1. a baked texture atlas instead of vertex colours (xatlas);
2. a stronger local shape model: TRELLIS (MIT), or Hunyuan3D-2 (its licence excludes the EU, UK and South Korea);
3. quad remeshing (QuadriFlow, MIT);
4. part segmentation into nested components (SAM 2);
5. a mesh and parametric hybrid;
6. multi-view generation (Zero123++);
7. flat surfaces and hard edges for tabletops and panels;
8. materials matched to a library (CLIP against ambientCG / Poly Haven).

**Design route, 2026-11-13** (the bench and C table from the owner's bedroom photo):
- **Second-agent code review:** 7 findings, all fixed:
  - k-means crashed on photos with few colours;
  - a failed rebuild kept a bad size;
  - low or tall benches could fold their arms (now sized to fit, checked, refused when they cannot);
  - a round C table's upright floated;
  - phone photos were cropped unrotated (EXIF);
  - cut-outs' hidden pixels skewed the colours;
  - malformed crops and edits are now refused.
- **Visual scores** against the photo (independent reviewer agents; GPT and Gemini unreachable, below):
  - first build: bench 6 and 4.5 / 10, table 5 and 3.5 / 10;
  - after the fixes (the arm redrawn as the photo's rolled hump, a slimmer seat, wider legs under the humps, bronze trim, darker translucent glass): bench 6.5 / 10, table 5.5 / 10, the mesh armchair 5.5 / 10.
  - Still missing for 10: bevels and soft edges on the panels, leather or velvet grain and a matte finish, a true open C table with a tray top and mirror glass, decanters; on the mesh route, clean part boundaries and flat wooden arms.
- GPT and Gemini could not be asked: their signed-out modes do not accept images, and FurniMaker never signs in.
- The vision model read the photo's bronze trim lines as black; the picture shows them switched to bronze in the editor.

**Design route, second round, 2026-11-13** (the owner compared the first build with the photo and asked for it to be made exactly):
- **What changed:** the bench is now one upholstered body rolled over on every edge, two-tone (black faces and underside, rose on top) instead of wood-grain cheeks round a tray of upholstery; its ends are rounded; the scroll arm is a round roll on a short neck with small fillets, measured from the photo (about 5 % of the length in radius, lifted 0.8 of its radius); the frame reads as smooth black lacquer; the bronze line is inlaid, a rail along the foot of each face and a post up each leg's outer edge and on up the roll's end; the C table is three thin smoked-glass panels with a tray lip, no frame bars; a decanter set when the photo shows one; sizes in any unit, and **Change its size** after making.
- **Checked against the photo at its own angle** (`A:\SKETCHUP\FurniMaker\review\compare_front_v4.jpg`) and rendered in Enscape 4.16 and V-Ray 7.40 (`enscape_bench_v4.png`, `vray_bench_v4.png`, same folder; V-Ray at its default settings).
- **Code review (second agent):** 9 findings, all fixed: a size shown rounded to the project's precision and sent back changed the piece by a few mm (the size is now sent only when edited); the copies' swap and the mesh resize could leave an undo operation open; a decanter set could hang off a round top; the set raised the piece's height unseen (it is now one 'Styling' group, said in the reply); a failed resize disabled Place and Save; a moved photo blocked a resize; a locked copy or an open edit stopped the swap; a resize reset unapplied edits; no unit hint.
- **Visual scores, independent reviewer agents** (GPT and Gemini unreachable, as above): first build bench 5, table 3; third build 6.5 and 4.5; fourth build 6.5 and 5. The reviewers disagree with the photo on some points (a closed base under the bench, arms at the very ends, 3 cm legs, a table top below the seat); those were checked against the photo and not followed.
- **Not 10 yet:** the glass is a tinted transparent material, not a true mirror (SketchUp has none; Enscape and V-Ray read it as glass); the velvet has no sheen in SketchUp itself; the review scene has no bed behind the bench, and V-Ray runs at its default lighting.

## Limits

- One photo gives a guess of the hidden back. A plain background and a front three-quarter view work best.
- Glare in the photo comes through as lighter patches; the colours are flat materials, not a texture.
- The mesh is a surface, not construction: for joinery, cut lists and exact edges, use the parametric route or Furniture Studio.
- The design route covers benches and side tables so far; other kinds use the mesh or parametric route. Its style is a choice among the builder's options, so a piece unlike any of them comes out as the nearest one.
- A small vision model misreads fine details (thin trim lines, exact colour families): the editor is the fix.
- The quality is TripoSR's. It is not FurniMesh's or SUAPP's trained models, which are proprietary.
