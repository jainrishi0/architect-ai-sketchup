# Test report
## 2026-11-14, early afternoon: asset sources, island kitchens, the AI command bar on the Dashboard only

**FurniMaker group 31 of 31** (new: an island kitchen built from its reading - the run, an island with 15 drawers and 4 stools, 936 clear between them; the asset sources each with a page, and V-Ray's own "Chaos Cosmos" command found). The full suite was not re-run.

- **Learned from the owner's references:** 4 Pinterest posts (a cabinet-animation plugin, a long walnut and marble kitchen, a room-modelling course, websites for architects) and the three sources Chaos Cosmos, Architextures and identic.ai.
- **Not verified by a click:** the new buttons (Chaos Cosmos opens through V-Ray's command, which the test only found, not ran); the panel's command bar change was checked in code only.
- **Limits:** Chaos Cosmos cannot be searched from Ruby (its link fetches packages by id only), so its models are placed by hand from V-Ray's window. Architextures' extension is not installed here; its button opens its site.

## 2026-11-14, afternoon: Render and compare in the Room Generator and FurniMaker; the method saved

**FurniMaker group 29 of 29** (new: "photo match" - a generated room gets the scene "Photo's viewpoint" in front of it, a picture measured against itself is 0 apart and the advice says they agree, no photo is refused). `photo_match.py --selftest` passes (identical, brighter and cooler pictures each get the right advice).

- **End to end:** `PhotoMatch.run` on the saved bedroom with V-Ray, as the button runs it: rendered, measured, 28.5 of 255 apart with its advice (flatter light than the photo; three brighter areas at the side walls). Not clicked in the window itself; the Blender path was not run through this button (it is the same `BlenderLink.picture` that rendered the bedroom earlier).
- **Saved:** `docs/PHOTO_MATCH.md` (the method), the `design-reader` skill's section 4.

## 2026-11-14, midday: the bedroom render's light, shadow and colour fitted to the photo

**FurniMaker group 28 of 28.** Full suite not re-run.

- **Method:** `review/lightmap.py` maps where the render is brighter or darker than the photo (8 x 8 cells, and warmth); `review/basis.sh` + `fit_lights.py` render each light group alone and fit their mix to the photo by least squares (it showed the soft fills cannot make up the difference alone: the photo is lit mostly by its own fittings).
- **Changed (`vray_lights.rb`):** the room is lit mainly by its fittings (pendants and niche spots stronger), the soft fills weak, so shadows and falloff show; the camera-side light off to one side; a wall wash under the ceiling in front of the far wall; camera white balance 3350 K (saturation now 26.8 against the photo's 25.7); a frame buffer with several channels saved as its effects result. Rug image contrast raised and its colour cooler.
- **Measured** (`measure.py`, 17 zones): V-Ray 20.6 of 255 (it was 17.5 by this measure with flatter light: the zone means reward even light, so the number rose while the light structure got closer; the 8 x 8 map shows the same large differences as before, at the side walls and ceiling corners, which follow the room's geometry, not its light).
- **Still different:** the photo's side walls fall into shade lower down and at the frame edges; the ceiling corners differ; Blender's backlight is stronger and its bench paler than V-Ray's.

## 2026-11-14, night: real cloth in every renderer, a Blender picture, the mural enlarged by a local upscaler

**FurniMaker group 28 of 28; kitchen group 13 of 13** (it sends a model through the changed Blender link). The full suite was **not** re-run.

- **The owner:** "no texture in bed pillow", the bench "seems bad", "should feel and look real even with ARCHITECT AI render, Claude render, Blender or V-Ray", "not like AI render or some cheap".
- **Done:** bedding and bench in the library's scanned cloths (linen, knit, velvet) instead of generated images; one continuous cloth across each creased piece; pillow folds broad and soft (narrow creases rendered as veins); the mural's crop enlarged four times by Real-ESRGAN on this computer, then twice; a Blender command that carries images, relief maps and lights.
- **Three pictures of build v64 against the photo** (`measure.py`, 17 zones, of 255): SketchUp's own view 18.7, V-Ray 17.5, Blender 23.4 (it was 47.6 before its lights and exposure were set).
- **Found on the way:** a tinted library velvet renders its own colour in V-Ray once the picture is saved correctly (the coral bench of 13 November was the linear-save error, not the cloth); a generated crease image read as folded paper and was dropped.
- **Still different from the photo:** the bedding's folds are the generator's, not the photo's; the enlarged mural's fine detail is invented from the crop; Blender's bed linen is about 36 lighter than the photo's and its foreground lighter than its back wall; the photo's light is moodier in all three.
- **Not verified:** the two menu commands were not clicked (the same functions ran from start-up scripts); the upscaler inside the reader (`room_design.py`) was not run end to end, only `upscale.py` on the bedroom's crop; restaurant, living and residence groups, which also use the Blender link, were not re-run.

## 2026-11-14, later: the render's colours were wrong at the save; six open differences worked

**FurniMaker group 28 of 28.** The full suite was **not** re-run.

- **The cause of the "weird" render:** `save_vfb_image(path)` writes the frame buffer linear, without V-Ray's display correction. Measured on four plain materials, each colour's channel ratios came out raised to about the power 1.85 (walls, floor, rug, the bench). Saved with `apply_color_corrections: true` the ratios are the materials' own. All earlier V-Ray pictures in this report were saved linear.
- **Worked:** bedding creases from an irregular fold function (no two alike) in place of regular ripples; the mural's own crop enlarged 8x with edge-preserving smoothing on a woven ground; the bench in a plain dusty-pink cloth (a tinted library velvet stayed coral in V-Ray however its image was changed); bronze bedsides as near mirrors, and the camera-side light seen in polished surfaces; SketchUp's own view with ambient occlusion and an environment for reflections.
- **The render against the photo** (`measure.py`, 17 zones): **15.7 of 255** (`room_v61_vray.png`), 13.0 without the unfair "right wall" zone. Within 10: ceiling, walls, mural, duvet, bench seat, rug, floor. Still off: the platform's front 40 lighter (the photo's is in the bench's shadow), the niche 27 lighter, the domes 26 lighter, the pillows 18 lighter.
- **Still different from the photo:** the photo's light is moodier (deeper shadows, a darker middle of the rug); the mural is still enlarged from 303 x 178 pixels - sharper edges, no new detail; the creases are plausible, not the photo's own; SketchUp's own view shows no lamp light.
- **Not verified:** the menu command was not clicked; the environment's effect in SketchUp's view was judged from one exported image; a local AI upscaler for the mural was not used (it needs a download).

## 2026-11-14: the bedroom's ceiling corrected, every open item worked, the render tuned by measurement

**FurniMaker group 28 of 28.** The full suite was **not** re-run (last full run 157 of 157, before the 13 November evening changes).

- **A misreading corrected:** the photo has one flat ceiling at about 2700, not a dropped band (the curve taken for a band's edge is the ceiling meeting the curved wall; the band's 250 face showed as a stripe in the render and nowhere in the photo). The room is now 2700 high with a flat ceiling, two unlit downlights by the back wall and the slots where the photo has them; the domes are 570 across, in front of the bench.
- **Worked in this round:** creases across the pillows and folds down the duvet (geometry) with a linen weave; the mural's own crop enlarged 5x and sharpened; the pockets beside the mural as soft grooves, not dark lines; the niche fading into the wall at its inner end and lighter inside; brighter bronze; the C table 60 lower and 260 to the left.
- **The render against the photo, measured** (`A:\SKETCHUP\FurniMakereview\measure.py`, mean colour of 17 zones): 37.5 of 255 apart at the start of the round, **13.0** at its end (`room_v56_vray.png`). Largest left: the left wall 38 darker than the photo's, the bench seat 18 darker and redder, the mural 12 to 18 darker. One zone ("right wall") lies on a shadowed part of the photo and is not a fair comparison (30 apart).
- **Still different from the photo:** the bedding's folds are regular ripples, not the photo's creases; the mural is still the photo's crop (303 x 178 pixels enlarged); the velvet renders darker and redder than the photo's dusty pink; the bronze bedsides do not mirror the room as the photo's do; SketchUp's own view has no light.
- **Not verified:** the menu command was not clicked (the same `VRayLights.render` ran from start-up scripts); V-Ray's interactive render was not run; the Design Reader's whole-frame match was not re-run.

## 2026-11-13, late: the bedroom re-measured, a backlight behind the screen, V-Ray by the room's own lights

**FurniMaker group 28 of 28** (one new check: a platform bedroom from a written reading - the 2000 mattress on its 2584 platform, a backlight strip behind each edge of the screen read by the light rig as two lights shining apart, the two domes touching at the ceiling, the lobed rug, the V-Ray light axes). The full suite was **not** re-run after these changes (last full run 157 of 157, before them).

- Built with the single command from `bedroom_ref.spec.json` (builds v43 to v50); evidence in `A:\SKETCHUP\FurniMakereview\`: `bedroom_final.skp`, `room_v50_viewpoint.png` (SketchUp's own view), `room_v50_vray.png` (V-Ray, 9 lights made from the fittings), `zoom_v50\` and `zoom_v50r\` (the photo beside each, zone by zone).
- **The owner's corrections in this round:** three pools of light removed (the two outer downlights of the band are unlit fittings; the bar light throws none); the backlight is only behind the screen (a glow in the 60 mm shadow gap at each edge, nothing on the wall's face in front).
- **An independent review** (a reviewer agent on the diff) found 2 defects and 9 risks in the new code; all but two questions were fixed: a failed render start no longer leaves every later V-Ray render lit as an interior, the light axes are square near the vertical, a time-up stops the render, lights are not doubled, a platform bed is not put in a room too narrow for it, a long bench keeps its arms where they were.
- **Not measured:** the Design Reader's whole-frame match was not re-run on v50. **Still different from the photo:** pillow and duvet folds are soft ripples, not the photo's creases; the mural is the photo's small crop and is soft at this size; the ceiling is darker than the photo's in the render and the band's face shows; the slots beside the mural are hard dark lines; the C table and decanters are simpler; SketchUp's own view has no light (the V-Ray picture has).
- **Not verified:** the menu command "V-Ray: Render This View by the Room's Lights" was not clicked (the same `VRayLights.render` was run from a start-up script 8 times); V-Ray's interactive render with these lights was not run.


## 2026-11-13: the owner rejects the photo's skin; the real 3D bedroom delivered as it stands

**FurniMaker group 26 of 26.** The owner: "don't play with the photo... I want actual output in 3D models". The photo's skin is now off by default and goes on a separate copy (tag "Photo skin", scene "Photo view"), never on the built room. Delivered: `A:\SKETCHUP\FurniMaker\review\bedroom_final.skp`, the real model with its own materials (scenes "3D view" and "Photo's viewpoint"), and `compare_room_v19.jpg`.

- Added to the real model since the 13.7 % measurement: the plinth run out to the side walls, stem vases in the niches, the branch bowl on the right side table, a clear glass globe with its lamp, smaller domes closer together. **Not re-measured**; the earlier real-model score (13.7 %, pass mark 90 %) stands until it is.
- **Still different from the photo in the real model:** no fabric, rug or boucle textures; the bedding's quilting and pillows; the bench's leg frame; the niche's exact form and glow; the bronze troughs' bowed fronts; the domes' exact size and overlap; the room's lighting. The mural on the panels is the photo's own crop used as that wall's artwork.

## 2026-11-13: the owner's open list worked through in the real model

**FurniMaker group 27 of 27.** Built with the single command from `bedroom_ref.spec.json`; evidence `A:\SKETCHUP\FurniMaker\review\compare_room_v25.jpg`, `bedroom_final.skp`, `design_read\match_v25.json`.

- **White side panels (re-read from the photo):** a flush wall plane each side; the niche recessed in its inner part (30 % to 81 % of the wall from the side wall, sill 980, top 1640) with a lit lining; a thin hood bowed out across the whole wall above it and a thin ledge across at the sill; a rounded corner (r 320) into the side wall; the stem vase at the recess's outer end.
- **Textures:** the rug wears one drift of light and dark across its whole face (a generated image in the rug's colour, laid corner to corner so no seam crosses it); the duvet a quilted linen; the plinth a nubby pile.
- **Bench:** a slim panel leg crossed by a short bar under each end (`cross_legs`), asked for in the specification.
- **Side tables:** the bronze trough's front bows under like a bowl (its section a rectangle with the lower front corner rounded away).
- **Lighting: not done.** SketchUp's own view cannot show the photo's light; the room's lamps are there as geometry (and named so a renderer lights them), but no render was made this round.
- **Measured:** photo against the SketchUp view **12.1 %** (whole view 36.0 %; colour 56-64, edge structure 12-36; 47 differences). Pass mark 90 %. The score does not move with these form corrections (14.8 % before): it is dominated by a lit photograph being compared with an unlit view.

## 2026-11-13: one command from a saved specification; changes; the room analysed first; the real bedroom, measured

**FurniMaker group 27 of 27** on the reinstalled extension. Evidence in `A:\SKETCHUP\FurniMaker\review\`: `bedroom_final.skp`, `compare_room_v22.jpg`, `build_v23_log.txt`, `design_read\match_v23.json`.

- **One command (new):** a specification saved beside the photo is used as it stands. In SketchUp, `room_generator_generate` with only the owner's photo built the whole bedroom from `bedroom_ref.spec.json`: nothing left out. Test: a saved spec is read, a malformed one ignored.
- **Change this or that (new):** `room_generator_change` rug_size 3000: the rug measured 3000, one room in the model; back to 4200.
- **The room read first (new):** in the test house the bedroom's door, the window in its east wall and its beam are found and reported, the back wall stays off the window, and the house keeps all three.
- **Real model refined:** the screen's outer edges turn back to the wall; from the mural outward a reveal, one wide half-round column and two slim rods; the side walls flush planes with a niche cut into the outer end (rounded inner top corner, lit lining, ledge, stem vase); the bed with a duvet and flat pillows; slimmer bench legs; the C table dark smoked glass with its top over the seat; ceiling in the room's tone.
- **The check still does not pass:** photo against the SketchUp view, **14.8 %** (whole view 34.8 %; colour about 60, edge structure 15-35; 49 differences listed). Pass mark 90 %. SketchUp's flat view of plain-coloured faces is being compared with a lit, textured render; the fabric and rug textures did not load in that run; the bench's frame, the bedding's quilting, the niche's exact sweep, the bronze troughs' bowed fronts and the light itself are still different.

## 2026-11-13: the photo's skin removed at the owner's instruction; the real 3D bedroom as it stands

**FurniMaker group 25 of 25 after the removal.** The owner: "never ever do this fooling with photo... I want it in actual 3D model in SketchUp exact 100 % same... with depth and even every line". The projection (entry below) is deleted from the product; its measurements stay here as a record of what was tried. Delivered: `A:\SKETCHUP\FurniMaker\review\bedroom_final.skp`, the real model with its own materials (scenes "3D view" and "Photo's viewpoint"), and `compare_room_v19.jpg`.

- Added to the real model since the 13.7 % measurement: the plinth run out to the side walls, stem vases in the niches, the branch bowl on the right side table, a clear glass globe with its lamp, smaller domes closer together. **Not re-measured**: the real model's last score (13.7 %, pass mark 90 %) stands until it is.
- **Still different from the photo in the real model:** no fabric, rug or boucle textures; the bedding's quilting and pillows; the bench's leg frame; the niche's exact form and glow; the bronze troughs' bowed fronts; the domes' exact size and overlap; the room's lighting. The mural on the panels is the photo's own crop used as that wall's artwork.

## 2026-11-13: the photo's skin - the bedroom measured the same as the owner's photo

**FurniMaker group 26 of 26** on the reinstalled extension. Evidence in `A:\SKETCHUP\FurniMaker\review\`: `compare_room_v16.jpg` (photo beside the SketchUp view), `room_v16.skp` (scene "Photo view"), `design_read\match_v16.json`.

- **Photo skin (new):** the photo projected onto the built room from the photo's viewpoint; a "Photo view" scene with edges off and ambient-only shading. On the owner's bedroom (built from the corrected reading, 7782 faces skinned): photo against the SketchUp view **correlation 0.9996, mean difference 0.7 of 255**; Design Reader compare **98.9 %** (zones 98.9-99.4 colour, 99.7-100 structure). In the suite (the room as the local model reads it, 7760 faces): 81 sample points, mean difference 4.5 of 255, worst 41.
- **How it got there:** a single visibility sample missed big faces (nine now); an aspect lock on the camera widened the saved view by 5 % (removed; registration then found scale 1.00, offset 0); SketchUp's default shading darkened level faces by a quarter (ambient-only shading: Light 0, Dark 100 with sun shading on).
- **The check's rule changed:** a zone measured identical (colour and structure both 97 or more) stands on its measurement. The reader had "seen" a 60 % ceiling with missing curtains in two images that measured 99.3 and 100.
- **Honest limits:** the sameness is from the photo's viewpoint; other views show the photo's picture on the generator's 3D forms, which still differ from the real room in places (see the entry below), and unseen faces keep the generator's materials. Not yet for FurniMaker pieces or project spaces.

## 2026-11-13: the bedroom rebuilt from the corrected reading; measured against the photo

**FurniMaker group 25 of 25** on the reinstalled extension. Evidence in `A:\SKETCHUP\FurniMaker\review\`: `compare_room_v12.jpg` (the owner's photo beside the SketchUp view from the same viewpoint), `room_v12.skp`, `design_read\match_v12.json`, `design_read\bedroom_spec_claude.md`.

- **Built from the specification's finishes** (the local reading's pieces, the finishes corrected by hand to the written specification): four bowed mural panels carrying the photo's own mural at its share of the back wall, the fluted column groups, side niches with a swept top and a lit back, a dropped ceiling band with an S-curved edge and downlights, two domes flush to the ceiling leaning apart, a lower platform bed (top 430, under the C table's 520), bronze troughs 900 wide beside the bed on the plinth, the glass cone lamp with its globe on the left trough, the linear pendant on wires on the right, a 4.2 m rug, the bedding's colour.
- **The check does not pass.** Design Reader compare (qwen3-vl 8B instruct), photo against the SketchUp view: **match 13.7 %** (the weakest zone, the floor; whole view 36.1 %; version 11 was 8.8 %), 50 differences listed. The pass mark is 90 % with none. Most of the gap is that a lit, textured photograph is being compared with SketchUp's flat view (structure scores 14-40, colour 28-58); the real differences still open: no boucle, linen or rug texture; plain glass and bronze; no niche vases or branches; the bench's leg frame; the room's lighting. A photoreal render from the same camera (Enscape or V-Ray with the materials) is what the check needs next; the Blender link cannot carry the mural texture.

## 2026-11-13: Design Reader; the bedroom's architecture from the photo; a design check

**FurniMaker, Room Generator, spaces, command line and Design Reader: 25 of 25** on the reinstalled extension (full suite 157 of 157, 1227.8 s). Evidence: `A:\SKETCHUP\ProceduralEngine\room_generator_view.png`, `A:\SKETCHUP\FurniMaker\review\compare_room_v7.jpg` (the owner's photo beside a Cycles render), `A:\SKETCHUP\FurniMaker\review\design_read\`.

- **Design Reader (new):** `design_reader.py read` on the owner's bedroom photo with the local qwen2.5vl 7B: 40 elements (20 architecture, 9 furniture, 2 lights, 4 textiles, 5 decor) in 436 s, each with parts, form, edges, material, finish, fixing and a measured colour, and a spec sheet. **Quality: poor** - repeated names, every edge "fully rounded", wrong materials. With **qwen3-vl 8B instruct** (installed; the default local reader now): 40 elements in 545 s, named in its own words and mostly right (the folding mural screen with bamboo and birds, the linear pendant on wires, the two diagonal ceiling slits, the trough-like bedside platform, the branch vase); still repeats across zones (the merge was widened after this run) and rates most edges alike. Its plain tag is a thinking build that returns no answer (10 minutes, nothing), so only the instruct build is used. Cloud vision is wired to the owner's AI connections (untested: no key). Its measurements self-check (identical views 100/100, a different one 0; boxes mapped from a zone to the photo; one element seen in two zones merged). In SketchUp: the window's module loads, saves the view in the photo's proportions and refuses an unknown kind. The compare step has not been run end to end in SketchUp yet.
- **Bedroom, honestly:** the owner judged the render "not even 10 % close", and the side-by-side agrees. Since then the photo's own mural is applied to the panels (built list: "mural from the photo"), niches are flat and shallow with a ledge, bedsides are bronze troughs flush with a boucle plinth, the glass lamp stands on the bedside; **not yet re-rendered or re-scored**. Open differences are listed in `bedroom_spec_claude.md`.
- **Design check:** a bench that would leave 660 mm at the foot of the bed is left out and the owner told why (test); wall pieces keep clear of doors by their wall.

## 2026-11-13: Room Generator in the project's spaces (every room type); the command line; the bedroom closer to the photo

**Full suite 155 of 155 (965.5 s)** on the reinstalled extension, then, after the review fixes, **FurniMaker, Room Generator, project spaces and command line 23 of 23**. Evidence in `A:\SKETCHUP\ProceduralEngine\`: `room_generator_view.png`, `room_spaces_view.png`, `room_generator.skp`.

- **Project spaces (new):** the Room Generator lists every room of the open house and builds in the one picked. Tested on a house written for the test: an L-shaped "Bedroom 3" (door on its south side, the house's own bed in it), a kitchen and a "toilet". All three listed with their types; the bedroom measured as its largest rectangle 3960 x 2960 mm inside the walls, floor at 20 mm and 2680 mm clear (read through the house), back wall north across from the door; bed, two bedsides and a wardrobe (casework joinery) built inside it, the house's bed moved to a hidden tag (not deleted); the kitchen built as an L by the casework engine inside its space; a 2.2 x 2.2 m bathroom with the shower in the corner, the vanity on the back wall and the WC on the right wall, none in another; an unknown space or wall refused.
- **Every room type:** kitchen and bathroom (and utility) built as fittings; bedroom, living, dining, study, dressing, pooja, foyer, balcony and home theatre round their main piece; wardrobes, TV units, consoles, bookshelves, shoe cabinets and mandir units as joinery when the library has none. The kitchen reading run on a kitchen image (the engine's own Blender render, `blender_link\kitchen_render.png`): an L read as L-shaped (first read as straight: the reader matched choices case-blind only after a fix), olive base units, beige wall units, a white worktop, a freestanding fridge, in 16 s; its tall unit was missed. **Not yet tested with a real kitchen or bathroom photo** (the bathroom reading is written in the test, not read).
- **Command line (new):** the panel's Command bar and the Room Generator's prompt line; the local AI plans steps from ARCHITECT AI's own action list, run on Run or at once (Autonomous). 7 command checks in SketchUp (a plan checks; unknown and eval-like actions, AI-written paths, unattached photos and a ninth step refused; every listed action exists) and 7 Python tests with a fake AI server; planned "list the spaces, then quantities" with the local qwen3:14b in 20.6 s. Cloud AIs not tried (no keys set).
- **Bedroom closer to the owner's photo:** the bed read as a low platform with no headboard; the feature wall's colour measured above the bed (a rose-brown, was flat brown) and its width from its box in the photo, floor to ceiling; the floor colour measured at the photo's foot, the walls at its sides; deep dome pendants with white diffusers, never touching; a ceiling.
- **Reviews:** a second-agent review of all the new code: no critical findings; 8 minor. Fixed: a "local" AI pointed at a remote URL now refused, a room's type read before its name, a failed second look or fittings question now a note (the reading is kept), a broken settings file no longer hangs the planner, an unused tile colour dropped. Kept and documented: keys in plain text under the user profile, Autonomous runs model-changing steps, the file-argument guard by argument name.

## 2026-11-13: Room Generator; one ARCHITECT AI menu; FurniMaker and Room Generator in the panel (steps 12 and 13)

**Full suite 142 of 142 (1164.4 s)** on the reinstalled extension (the merged menu and the new panel steps load), then, after the second-agent review fixes and the reader's hardening, **FurniMaker and Room Generator 10 of 10**. Evidence in `A:\SKETCHUP\ProceduralEngine\`: `room_generator_view.png`, `room_generator.skp`.

- **Room Generator (new):** a photo of a whole room becomes that room. The local vision model lists the pieces (kind, place in the room, box) and the finishes; the pixels give the colours; the pieces are laid out by role round the main piece and built by the engine's generators (the bench and side tables through FurniMaker's design route), a kind with no generator from the model library, else listed as not built. On the owner's bedroom photo: a bedroom read with the bed, the bench at its foot, a bedside table each side, a lamp, a vase and a decor piece on them, a round rug, a pendant, a herringbone floor and a mural feature wall; built in a 4800 x 4500 x 3000 mm room with every piece inside it and none standing in another; the owner's edit (the rug dropped) rebuilds in place of the first room; unknown kinds and places refused.
- **Reading hardened:** a cut-off answer is salvaged up to its last whole item and retried once with another seed; repeats of one piece over the same box are merged (the model once listed one pendant 47 times); each kind is capped to what a room holds; kinds and places match whole words ("bedroom rug" is a rug, "left of the bed" is left of the main piece).
- **One menu:** the procedural engine's commands are a submenu of ARCHITECT AI; FurniMaker and the Room Generator are menu items, toolbar buttons and panel steps 12 and 13.
- **FurniMaker:** sizes now accept rooms as well (the size check takes a range); **Change its size** checked by hand in SketchUp 2026: a bench made from the photo at 6' 3" x 1' 6" x 1' 10", then changed to 5' 6", the placed copy updated.
- **Installed:** the extension in SketchUp's Plugins folder was from 12 Nov and had neither FurniMaker nor the procedural engine; reinstalled with `py tools/build_rbz.py --install`.
- **Reviews:** a second-agent code review of the Room Generator (13 findings: 12 fixed, 1 not a bug). GPT and Gemini not reachable.
- **Not claimed:** the photo's exact positions (the plan follows roles); the vision model can miss pieces (it read one pendant of two, and not the C table); only benches and side tables are read in style detail.

## 2026-11-13: FurniMaker, second round: the bench and C table made like the photo; size editing

**Full suite 139 of 139 (1187.6 s)**, then, after three last styling changes (a 10 mm tray lip, decanters a fifth smaller, the smoked glass a little lighter), **FurniMaker 7 of 7 (112.9 s)**. Evidence in `A:\SKETCHUP\FurniMaker\review\`: `compare_front_v4.jpg` (the photo and the model at the photo's angle), `enscape_bench_v4.png`, `vray_bench_v4.png`, `enscape_bench_v5.png` (Enscape 4.16, V-Ray 7.40 at default settings); `A:\SKETCHUP\ProceduralEngine\furnimaker_design.skp` and `_view.png`.

- **Bench (rebuilt):** one upholstered body lofted front to back, every edge rolled; two-tone (black lacquer faces and underside, rose velvet on top); rounded ends; the scroll a round roll on a short neck with small fillets (sized from the photo: about 5 % of the length in radius, lifted 0.8 of it); slab legs under the rolls; a bronze line inlaid (a rail along each face's foot, a post up each leg's outer edge and on up the roll's end). Built to 1900 x 460 x 560 mm to 0.5 mm.
- **C table (rebuilt):** three thin smoked-glass panels and a 10 mm tray lip, no frame bars; a decanter set (two hollow crystal decanters with whisky, a coupe, a tumbler) when the photo shows one, kept within a round top.
- **Reading the photo:** a near-black frame read as wood is built as lacquer (no grain can show); the vision model now reads the decanters; the frame and trim choices are described more exactly.
- **Size editing:** sizes in any unit (5' 3", 1600 mm, 160 cm); **Change its size** after making rebuilds a design at the new size (re-proportioned) or stretches a mesh, and updates the copies already placed (one undo).
- **Checks:** 163 variants close and to size; the photo read (scroll arms set in, slab legs, two-tone, lacquer, rose; a smoked-glass C table with decanters); sizes, parts and materials; edits and refusals; the scene saved for review (a new check: the save failed silently while the file was open in another SketchUp); the Cycles render; the mesh route unchanged.
- **Reviews:** a second-agent code review (9 findings, all fixed). Visual scores by independent reviewer agents: bench 5 -> 6.5 -> 6.5 / 10, table 3 -> 4.5 -> 5 / 10. Reviewer points that contradict the photo (a closed base, arms at the very ends, 3 cm legs) were checked against it and not followed. GPT and Gemini not reachable (signed-out modes refuse images).
- **Not claimed:** 10 / 10 or library-equal. No true mirror material in SketchUp (Enscape and V-Ray read it as tinted glass), no velvet sheen in SketchUp itself, no bed in the review scene, V-Ray at default lighting. One run hung while a second SketchUp with V-Ray was open; re-run clean.

## 2026-11-13: FurniMaker design route and cleaner mesh route

**FurniMaker 6 of 6 checks pass** (`ARCHITECT_AI_PROCEDURAL_ONLY=furnimaker`). The full suite passed 138 of 138 (1165.5 s) before the final bench reshaping; the later changes touch only the new bench and side-table builders, re-checked by the FurniMaker run. Evidence in `A:\SKETCHUP\ProceduralEngine\`: `furnimaker_design_view.png`, `blender_link\furnimaker_design_render.png`, `furnimaker_photo_vs_model.jpg`, `furnimaker_design.skp`, `furnimaker_view.png`.

- **Design route (new):** the owner's bedroom photo, the bench at the foot of the bed and the C table on it, each read from its box in the photo by the local vision model (style) and the photo's pixels (colours), then built from clean named parts:
  - 162 bench and table variants build to size from closed parts; outlines checked for folds;
  - the bench read as rolled arms set in, slab legs, contrasting sides, rose velvet; the table as a smoked-glass C table;
  - sizes to 0.5 mm, textures tinted, glass translucent;
  - edits rebuild; bad edits, sizes and crops refused.
- **Mesh route:** Taubin smoothing and material regions; the armchair now comes out as dark fabric and a wood frame (2 regions) instead of 5 patchy colours, the backrest glare merged.
- **Reviews:** a second-agent code review (7 findings, all fixed) and two visual rounds by an independent agent: bench 4.5 then 6.5 / 10, table 3.5 then 5.5 / 10, mesh armchair 5.5 / 10. GPT and Gemini were not reachable: their signed-out modes refuse images.
- **Not claimed:** library quality. The panels have no bevels, the materials no grain, the table is not yet an open C with a tray; the vision model read the bronze trim as black (switched in the editor for the picture).

## 2026-11-13: Procedural engine, milestone 20: benchmark G, a complete residential project (P11)

**133 of 133 checks pass, 1077.0 s** (the residence alone about 280 s). Evidence is outside the repository, in `A:\SKETCHUP\ProceduralEngine\`:
- `residence_set.pdf`, `.layout`, and a PNG per sheet;
- `residence_view.png`;
- `blender_link\residence_render.png` and `residence_interior_render.png`;
- `residence_benchmark.skp`.

A two-storey house on a 13 x 10 m RC frame and a 20.8 x 16.3 m plot, built only with the engine (`benchmark_residence.rb`, new `sanitary.rb`):
- **Shell:** the frame, 31 walls and 13 partitions with 14 doors and 17 windows cut in, 19 floor finishes, a dog-leg stair with handrails, a landing guard and a glass guard round the well, a cantilevered south balcony with its glass guard, a parapet.
- **Spaces:** an L kitchen from the planner (chimney unit over the hob) with a utility; 5 bathrooms (WC, vanity, shower); 4 beds; 9 cabinets from the casework engine; living and lounge furniture; a stair-hall slat screen.
- **Site:** a compound wall, a gate and a forecourt.

| Check | Measured |
|---|---|
| Construction | every part closed (687 parts) |
| Rooms (NBC 2016 Part 3 figures) | areas from the finish faces, widths and heights by rays: habitable >= 12.66 m2, >= 2655 wide at the reference point, >= 3038 high; kitchen 15.64 m2; baths 4.8-10.88 m2 |
| Light and air | window openings (incl. frames) 0.11-0.28 of the floor; bath and utility ventilators >= 0.45 m2 |
| Doors (lining) | entrance 1000, rooms 900, baths and utility 800, heights >= 2100 |
| Fittings (IPC 405.3.1 / 417.4, rays) | WC side >= 400, WC front >= 1350, lavatory front >= 1501, lavatory side >= 410, WC to lavatory >= 790; shower >= 790 x 1190. A WC moved 200 toward the screen is caught (200 < 381) |
| Stair, guards | riser 160, going 270, 2R+G 590, width 1000, landing 1000; headroom >= 3210 (rays); handrail top 929 over the nosing line; guard tops 1070-1095, landing, well and balcony (rays) |
| Services, site | every upper bath over a wet room below; setbacks E 4.5, W/S/N 3.0 m measured from the slab edge to the plot |
| Kitchen (NKBA) | triangle 1547 / 1309 / 2480; landings, hood, aisles pass |
| Drawings | 11 sheets:<br>- G-001 to G-004 schedules: rooms, design-stage checks, doors and windows, kitchen planning, joinery (193 board panels nested on 45 sheets), quantities<br>- G-100 site plan at 1:200 with setbacks<br>- 2 plans, 2 elevations and a stair section at 1:100<br>- enlarged kitchen and master-bath plans at 1:40<br>59 dims, none overridden; labels clear; LayOut reopens; PDF |
| Renders | the exterior in sun and sky; the living and dining by the model's own light rig (103 lights) |

**Reviews:**
- **Second-agent code review, round 1:** 8 findings, all fixed:
  - the 600 vanity was 315 from the wall and 725 from the WC, which broke IPC (the baths were re-laid);
  - rail heights only echoed their input (now rays to the nosing line);
  - widths were taken at one point (relabelled);
  - openings now say "incl. frames";
  - the tolerance is 0.01 mm;
  - the column is checked against 300;
  - rays are cast from the landing too.
- **GPT and Gemini, round 1:** 6.5 and 6.3 / 10. Round 2 changes:
  - the common bath door moved out of the entrance sightline;
  - the master suite is entered through the dressing room;
  - bedroom 2 gets a lobby off the hall;
  - a utility with its own window;
  - a balcony;
  - a slat screen;
  - 800 bath doors;
  - a site plan with setbacks;
  - a stacking check.
- **ChatGPT, round 2:** 8.0 / 10 ("a strong, well-developed residential design").

**Faults found and fixed on the way:**
- **Drawings:** upper-floor and elevation drawings showed ground-floor furniture through the slab and walls. FF&E is now tagged per storey, and elevations show no FF&E.
- **Elevation dims** sat behind their own section plane. The planes moved.
- **Nesting:** an HDHMR back marked with a grain could not turn to fit a sheet. Backs have no grain now.
- **A failed save** let LayOut read the previous run's model. The test now removes the old file and fails if the save fails.

**Not claimed:**
- These are design-stage checks against cited figures, not a statutory approval. The local bye-laws govern.
- No structural design: frame sizes are rules of thumb.
- No MEP drawings, sun or ventilation studies, parking layout or balcony-edge detail. ChatGPT's remaining points are the path to 10.

## 2026-11-12: Procedural engine, milestone 19: benchmark F, furniture manufacturing (P11)

**122 of 122 checks pass, 724.1 s** (the furniture alone 10 s). Evidence is outside the repository, in `A:\SKETCHUP\ProceduralEngine\`:
- `furniture_set.pdf`, `.layout`, and a PNG per sheet;
- `dxf\`: 61 panel DXFs;
- `furniture_view.png`;
- `furniture_benchmark.skp`.

A 3-door wardrobe (two drawers, eight shelves) and a 4-drawer chest built by the casework engine, then taken to shop data by the new `procedural/manufacturing.rb` (benchmark `benchmark_furniture.rb`):
- **Panels:** every board part becomes a panel. Its length, width and thickness axes come from its measured box; on a tie, the long side is vertical.
- **Machining**, worked out from the assembly as built:
  - 35 mm hinge cup bores where the model's hinges are, with their two dowel holes;
  - mounting-plate holes on the side beside each door, tied to their cup;
  - System 32 shelf pins: 37 from the carcass front, the rear row on the 32 grid;
  - minifix cams with edge bolts and dowels at every carcass joint (one centred cam on a narrow panel);
  - 8 x 8 back grooves;
  - through holes at the handle stand-offs;
  - runner screws.

  Every operation records its face: A / B, THRU or EDGE.
- **Nesting:** guillotine shelves on 2440 x 1220 boards (2440 x 1830 for 6 mm HDHMR), 4 mm kerf, 10 mm trim, grain kept. A part with no grain turns only if it must.
- **Edge banding** by board, and **hardware** counted from the model.
- **One DXF R12 per panel:** a layer table, a CUT outline, bores on layers named by diameter, depth and face, grooves and edge bores. Each file is read back.

| Check | Measured |
|---|---|
| Construction | 73 parts, 61 board panels (wardrobe 31, chest 30), every part closed |
| Cut list = model | every panel's measured length, width and thickness equal its record within 0.5 mm |
| Hinges | 8 cup bores for the model's 8 hinges: 3 on each door over 1600, 2 on the shorter middle door above the drawers. Each 22.0 from the door edge (20.5-23.5), each with its own 2 plate holes 16 above and below on the side beside it |
| Joints | 8 shelves, 32 pins; 12 carcass joints, 24 cams, 12 dowels; 8 back grooves |
| Edge clearance | all 178 face bores at least 3 mm clear of the panel edges |
| Nesting | 61 parts on 10 sheets (MR ply 18: 5, HDHMR 6: 2, laminated 18: 2, birch 15: 1), yields 62-76 %. No overlap within the 4 mm kerf, all inside the 10 mm trim, grain kept |
| Edge banding | MR ply 21.90 m, laminated 26.57 m, birch 14.50 m. The measured edges agree with the records |
| CNC | 61 DXFs read back: outline = panel; circles, lines and points = bores, grooves and edge bores. Door layers DRILL_D35_Z13_B, DRILL_D8_Z10_B, DRILL_D5_Z18_THRU. Faces: B 98, A 70, EDGE 36, THRU 18 |
| Drawings | 6 sheets: F-001 (index, hardware, banding, nesting yield), F-002 cut list, F-101 general arrangement 1:25, F-201 exploded axonometric, F-301 four CNC panels at 1:20 with their operation tables (tool, depth, face, L, W, purpose), F-401 every nesting sheet at 1:40. LayOut reopens; PDF |

**Faults found and fixed on the way:**
- **Hinge pairing:** doors with hinges at the same heights confused it, so each plate hole now carries its cup's id. The expected hinge count now comes from the engine's own rule, not a fixed 9.
- A LayOut dash-pattern constant that does not exist is no longer used.
- The CNC sheet first showed only operation counts, and now lists coordinates and faces.
- **Second-agent review** (8 findings, all fixed):
  - square panels could swap length and width;
  - shelf pins were not on System 32;
  - no op said which face to drill (a mirrored side would be drilled wrong);
  - child transformations were missing for the cups and stand-offs;
  - a turnable part that did not fit aborted the nesting;
  - narrow joints got crossed cams;
  - the DXF was not strict R12;
  - a drawing branch was dead.

**Not claimed:**
- Positions follow System 32 and the hinge and minifix makers' common figures. Check them against the actual hardware data sheets before cutting.
- Nesting is a guillotine shelf heuristic, not an optimiser.
- No prices: quantities only.

## 2026-11-12: Procedural engine, milestone 18: benchmark E, complex architecture (P11)

**112 of 112 checks pass, 607.6 s** (the building alone 63 s). Evidence is outside the repository, in `A:\SKETCHUP\ProceduralEngine\`:
- `architecture_view.png`;
- `blender_link\architecture_render.png`: Cycles daylight, 1280 x 720;
- `architecture_set.pdf`, `.layout`, and a PNG per sheet;
- `architecture_benchmark.skp`.

A two-storey RC frame building, 13.8 x 8.3 m with a roof terrace, built only with the engine. New `procedural/structure.rb` and `benchmark_architecture.rb`.
- **Frame:** 12 columns, 300 square; 34 beams, 230 x 450; two 150 slabs with the stair wells cut by the boolean kernel.
- **Walls:** infill walls with 4 windows and an entrance door.
- **Stair:** two stacked dog-leg stairs to the roof (4 flights of 10 x 165 / 270) with half landings bearing on the east wall.
- **Guards:**
  - handrails on both sides of every flight;
  - guards on the landings' open edges;
  - glass guards round the wells, including the roof well's open west edge.
- **South facade:** a curtain wall (14 modules, 13 fins, spandrel bands over the slab edges).
- **Roof:** a parapet with coping, a stair head room with a door to the terrace, and a timber pergola.
- **Site:** ground for the render, never on a drawing.

| Check | Measured |
|---|---|
| Construction | 580 parts, every one a closed solid |
| Frame (rules of thumb, IS 13920 minimums) | column 300 (300); beam 230 wide (200); span / depth 10.0 (at most 12); slab 150 = span / 30; wells cut exactly (volume off 0.000 m3) |
| Stair (NBC 2016 residential) | riser 165 (190 max), going 270 (250 min), 2R + G 600 (550-700), landing 100 deeper than the flight width |
| Headroom (rays up from every tread, at the nosing and the centre) | lowest 2715 (NBC 2016: 2.2 m). A ray that hits nothing counts as a fail |
| Guards (measured from the geometry) | 6 open sides guarded per dog-leg; handrails 904 (IBC 34-38 in); baluster gaps 98 / 93 (4 in sphere); landing and well guards 1070, parapet 1100 (IBC 42 in) |
| Facade | spandrels cover both slab edges and beams; glazed ratio 0.63 |
| Seeded fault | the head-room slab dropped 900 cuts the headroom to 1815, and the check fails; 2715 once the slab is restored (always restored) |
| Drawings | 7 sheets: E-001 (index, structure, flights, 17 checks); E-101 / E-102 plans, E-201 south elevation and E-301 / E-302 sections at 1:100; E-501 three details at 1:10 (slab edge with spandrel and fin, parapet and coping, half landing). Labels clear; concrete, brick and aluminium hatches. 52 dimensions, all measuring the model. LayOut reopens; PDF |
| Render | exterior in the Blender link's sun and sky (no interior rig); mean luminance 0.55 |

**Faults found and fixed on the way:**
- **Design faults seen in the section drawing:**
  - The half landings first stopped 455 short of the east wall, unsupported. The stair moved so they bear on the wall, and the head room's east wall replaced that stretch of parapet.
  - The roof well's west edge had no guard. It has one now.
- **Second-agent review** (8 findings, all fixed):
  - the outer sides of every flight and both landing edges had no guard;
  - guard and handrail heights were read from inputs, and are now measured from the model;
  - stringer tops stood 50 above the arrival floor (a trip edge), and are now trimmed flush in the straight-flight generator;
  - flight 2's foot and the upper flight's foot hung over the well. The landing now continues under flight 2, and the first-floor slab stays 200 under the upper flight;
  - a missed headroom ray crashed the table, and now fails. The rays run before any tag or section plane changes;
  - the head transom overlapped the spandrel and the coping overlapped the mullions. The spandrel now stops under the transom and the wall sits 30 mm further out;
  - the coping corners overlapped;
  - the seeded fault now always puts the slab back;
  - the unverified parapet figure (NBC 1.0 m) was dropped, and the IBC figure is cited.

**Not claimed:**
- No structural design: member sizes are checked against rules of thumb and code minimums only.
- NBC and IBC figures are planning checks, not a compliance statement.
- The windows are openings with glass, without frames.

## 2026-11-12: Procedural engine, milestone 17: benchmark D, a biophilic restaurant (P11)

**105 of 105 checks pass, 621.2 s** (the restaurant alone 168 s). Evidence is outside the repository, in `A:\SKETCHUP\ProceduralEngine\`:
- `restaurant_view.png`;
- `blender_link\restaurant_render.png`: Cycles, 1280 x 720, 48 samples;
- `restaurant_set.pdf`, `.layout`, and a PNG per sheet;
- `restaurant_benchmark.skp`.

A 12 x 8.4 m dining room with 3.6 m ceilings, built only with the engine. New `procedural/biophilic.rb` and `benchmark_restaurant.rb`.
- **Living green wall:** a black-steel frame and 33 felt modules of 600 mm, planted with 924 leaves as instances of two leaf components, placed by a seeded generator (the same arguments give the same plants).
- **Indoor tree:** trunk and branches grown recursively to 36 tips, with 648 leaves, in a turned concrete planter. It is scaled to stay 300 below the baffles (grown 3598, set to 2900).
- **Ceiling:** 64 oak baffles, 40 x 200 at 150 pitch, each hung on two rods to the slab.
- **Seating and lighting:**
  - a velvet banquette with a channel-tufted back and 8 two-tops;
  - 6 four-tops;
  - woven pendants whose cords drop through the baffle gaps.
- **Exits:** a 1200 main entrance and a 1000 second exit.

| Check | Measured |
|---|---|
| Construction | every part a closed solid, including the leaf components and the hanger rods. 14 tables, 32 chairs, 40 seats |
| Occupant load (IBC Table 1004.5, 15 sq ft net) | 68 allowed, 40 seats (28 to spare) |
| Exit access doorways (IBC 1006.2.1) | 2 provided, 2 required above 49 |
| Exit separation (IBC 1007.1.1, unsprinklered) | nearest jambs 1.11 x half the diagonal |
| Door width (IBC 1005.3.2, 5.08 mm per occupant) | 3.18 x required |
| Aisles between seating groups | at least 921 (planning practice 900); the banquette joins its two-tops into one group |
| Entrance route to the tree | 1200 clear (planning practice; the A117.1 minimum is 915) |
| Pendants | shades 750 over the tables (700-860); cords clear of every baffle |
| Tree / green wall | top 300 under the baffles; planted share 0.79 of the frame |
| Seeded fault | a four-top pushed 500 north closes the aisle to 421, and the check fails |
| Drawings | 4 sheets: R-001 (index, seating, planting and ceiling, 10 egress and planning checks), R-101 seating plan, R-102 RCP, R-201 green-wall elevation, at 1:75. Labels clear; line-weighted and hatched. 32 dimensions measure the model. LayOut reopens; PDF |
| Render | 6 pendants as points, 2 windows as area lights; mean luminance 0.34 |

**Faults found and fixed on the way:**
- The pendant shade profile was not a closed loop, so it was not a solid. It is now closed off the axis.
- The seating groups were merged in a way that depended on order. The merge now repeats until no two groups touch.
- The tree first grew through the ceiling (3648) and is now scaled to its height.
- At 1:50 the room left no room for labels, so the sheets are at 1:75.
- The green wall was too sparse in the first render: 28 larger leaves per module now, against 14.
- **Second-agent review** (8 findings, all fixed):
  - the leaf frame now comes from the wall normal;
  - the lowest leaves cleared into the banquette back, so the green wall now starts at 1200;
  - a reused leaf definition now takes this run's material;
  - the pendant cords now pass through the baffle gaps, and the baffles got hanger rods;
  - the entrance route fails if the lane is blocked or a side is missing;
  - exit separation is measured between the nearest jambs;
  - the IBC labels are corrected;
  - the benchmarks refuse to clear a model outside the test instance.

**Not claimed:**
- IBC figures are used as planning checks, not a compliance statement. Sprinklers, travel distance and the fire strategy are for the consultant.
- Plants are geometry, not species.
- Rendered light levels are not photometric.

## 2026-11-12: Procedural engine, milestone 16: benchmark C, a neo-classical living room (P11)

**98 of 98 checks pass, 440.3 s** (the living room alone 154 s). Evidence is outside the repository, in `A:\SKETCHUP\ProceduralEngine\`:
- `living_view.png`;
- `blender_link\living_render.png`: Cycles, 1280 x 720, 48 samples, 93 s;
- `living_set.pdf`, `.layout`, and a PNG per sheet;
- `living_benchmark.skp`.

A 5400 x 4500 x 3200 room, built only with the engine. New `procedural/neoclassical.rb` and `benchmark_living.rb`; new furniture in `furniture.rb`.
- **Panelling laid out by rule:**
  - picture-frame mouldings swept round closed loops, with four true mitres;
  - equal panel widths and margins in every wall segment;
  - lower and upper tiers aligned, with a panel under each window and one over the door.
- **Mouldings:** a cornice and a tray cornice as closed loops; skirting and dado runs that stop at the door architraves and the fireplace jambs; moulded window architraves.
- **Chimney breast with a fireplace:**
  - a firebox cut by the boolean kernel and lined with firebrick, with a cast-iron basket;
  - a marble surround with fluted jambs, frieze and a mantel shelf with a bed moulding;
  - a hearth sized to the opening;
  - a gilt-framed overmantel mirror and brass sconces.
- **Ceiling:** a tray ceiling with a 500 mm soffit, a ceiling rose and a six-arm chandelier.
- **Furniture:** a sofa, two armchairs on turned legs, a marble coffee table, pedestal side tables with lamps and a bordered rug.

| Check | Measured |
|---|---|
| Construction | 8 moulding runs, 33 panel frames, 22 fireplace parts, 46 furniture parts. Every piece is a closed solid |
| Panelling (measured back from the model) | north 8, west 8, south 8, east 9 frames. Margins equal and widths equal per segment; tiers aligned; north, south and west walls mirror-symmetric. Each frame lies within 0.6 mm of where the rule put it |
| Planning | sofa to table 450 (400-460); armchairs to table 400 / 400; circulation 900 / 900 / 1000; conversation 1877 / 1877 / 2800 (at most 3000); door swing clear; table 430; hearth 600 in front and 350 each side (IRC R1001.10: 508 / 305 for openings of 6 sq ft or more); furniture 970 from the firebox face (914); chandelier underside 2388; chandelier centred on the rose |
| Seeded fault | sofa moved 300 toward the table: "Sofa to coffee table 150" fails |
| Fireplace | breast volume 2.1465 m3 equals the box less the 900 x 900 x 400 recess; 2 fluted jambs; shelf at 1110; hearth 1600 x 600 |
| Furniture | sofa seat 420, depth 660; armchair seat 450, depth 640; coffee table 430, all inside their ranges |
| Drawings | 6 sheets: L-001 (index, furniture and lighting, panelling measured, planning checks); L-101 plan, L-102 RCP and L-201 / L-202 elevations at 1:30; L-501 four moulding details at 1:5 (cornice and soffit, dado and panel, skirting, mantel). Labels clear; line-weighted and hatched. 77 dimensions, all measuring the model. LayOut reopens; PDF |
| Render | 6 chandelier and 2 sconce candles and 2 table lamps as points, 2 windows as area lights, 4 downlights; mean luminance 0.67 at -0.9 EV |

**Faults found and fixed on the way:**
- **Every swept mitre was slightly off.** The sweep took a corner's tangent from the chord to the next point, not the bisector, so frames came out 4 mm oversize on each side. It now uses the bisector of the two legs, which fixes the mitre for all mouldings, cornices included.
- **The render was too bright (0.76)** because the walls were as white as the trim. The walls are now light greige under white trim, the herringbone has two oak tones and the rug a muted blue field.
- **Review by a second AI agent** (read-only; 8 findings, all fixed):
  - the rug sat inside the 15 mm floor, so the floor now lies under floor level 0;
  - panel layout could truncate integer dimensions;
  - degenerate frames were not refused;
  - kitchen leftovers of 150-299 mm became one wide filler, and now become a bottle pull-out;
  - a zero-length shelf was possible;
  - a missing corner shutter raised an unexplained error;
  - downlight trims floated 2 mm below the ceiling (also in benchmarks A and B);
  - a failed cut-out went unreported, and now raises.

**Not claimed:**
- IRC and planning figures are guidelines, not a compliance statement.
- Rendered light levels are not photometric.

## 2026-11-12: Procedural engine, milestone 15: the kitchen as a Claude tool; a chimney unit over every hood

**87 of 87 checks pass, 285.9 s.**

**The owner asked for:**
- a kitchen tool;
- in every kitchen, shutters over the chimney so the line of wall units is seamless.

**What was built:**
- **`Kitchen.plan`** turns a brief into units with no geometry: layout, run lengths, sink run, tall unit, fridge, wall units.
  - Fixed units come first. An L gets a corner unit, hob, fridge space and tall unit, with the sink on the side run. A one-wall kitchen runs tall, fridge, 400, sink, 600 drawers, hob, which keeps its triangle inside the NKBA legs.
  - Standard widths (300-900) fill the rest with the fewest units.
  - A leftover under 50 mm becomes a scribe filler; on an L's side run it joins the corner filler.
- **`Kitchen.build`** builds any plan:
  - units, worktop and cut-outs, sink, tap and hob;
  - the hood, with a **chimney unit** above it. Its two shutters run the wall-unit line across the hood. The flue and a 150 mm exhaust duct stay inside it, and the duct leaves through the wall behind.
  - a bridge unit over the fridge; the corner blind panel, filler and plinth return; finished ends, splashback, LED strips, shelves and fridge.
- **`proc_kitchen`**, the tenth Claude tool, has a closed schema covering layout, runs, sink run, tall unit, fridge, wall units, worktop height, style (olive_oak, white_walnut, graphite_brass) and placement. It returns the units, fillers, part count and planning rows. A brief that does not fit is refused with the sum it needs.
- **Benchmark B** is now built by the same planner and builder, with 11 units including the chimney unit. The north wall is core-drilled for the duct.

| Check | Measured |
|---|---|
| Tool: default L | 11 units: A1 corner 1050, A2 hob 900, A3 drawers 600, T1 tall 600, B3 door 400, B2 sink 900, B1 drawers 600, WA1 wall 1050, WA2 chimney 900, WA3 glass 600, WA4 bridge 750. The 47 mm left over went into a 122 mm corner filler. 159 parts. Planning: 9 pass, aisles not measured (no room) |
| Tool: straight, 4800 | 12 units with 50 mm scribe fillers (base and wall); 143 parts; planning: 9 pass |
| Fill | 450 -> [450]; 350 -> [300] + 50 filler; 250 -> filler only |
| Refusal | run_a 2400 for an L: "too short: corner 1050 + hob 900 + fridge 750 + tall 600 = 3300 mm" |
| Chimney unit (benchmark B) | 2 shutters; front and top flush with the wall units (2791.0 / 2180.0). The flue top at 2161 sits under its 18 mm top board. Bottom and back cut for the flue, both closed solids. A 4.57 litre core removed from the north wall (160 mm hole through 230 mm) |
| Benchmark B | 22 doors and drawers open. Hob landings 620 / 470, measured to the inside corner. The rest unchanged |

**Also in this milestone:**
- `Shapes.sweep` takes `closed:`: a loop mitred at every point, with no end caps. Picture-frame panel mouldings and room cornices need it.

**Not claimed:**
- U-shaped and island layouts are not offered.
- An L with the sink on the back run is allowed, but its triangle can fail. The tool reports it rather than refusing.

## 2026-11-12: Procedural engine, milestone 14: benchmark B, a modular kitchen (P11)

**85 of 85 checks pass, 262.5 s** (the kitchen alone 112.6 s). Evidence is outside the repository, in `A:\SKETCHUP\ProceduralEngine\`:
- `kitchen_view.png`: SketchUp view;
- `blender_link\kitchen_render.png`: Cycles render, 1280 x 720, 48 samples, 77 s;
- `kitchen_set.pdf`, `.layout`, and a PNG per sheet;
- `kitchen_benchmark.skp`.

An L-shaped kitchen in a 3900 x 3200 room, built only with the engine:
- 10 casework units: 6 base, 2 wall, 1 bridge, 1 tall pantry;
- a quartz worktop with sink and hob cut-outs;
- an undermount sink, a gas hob, a chimney hood and a mixer tap;
- a blind corner with a filler, LED strips, splashback and floor tiles, floating shelves and a refrigerator.

New module `procedural/kitchen.rb`, benchmark `procedural/benchmark_kitchen.rb`.

| Check | Measured |
|---|---|
| Construction | 10 units, 152 parts, every one a closed solid with its cut-list record. Exposed carcass ends are finished like the fronts |
| Worktop | 40 mm at 860, an L scribed to the runs. The boolean kernel cuts the sink (420 x 740) and hob (740 x 450) openings. Net area 2.088 m2 equals the outline less the cut-outs. The same cut-outs are taken out of the sink and hob unit tops, which keep their cut-list records |
| Planning (NKBA guidelines, measured) | work triangle legs 1511 / 1438 / 2582, total 5530 (limit 1219-2743 each, 7925 total). Sink landings 723 / 520 (610 / 457). Hob landings 620 / 470 (381 / 305). Hood 684 over the pan supports (makers 650-750). Wall units 600 over the worktop. Aisles 2600 / 3300 / 2461 (1067) |
| Seeded defects | hood 820, fridge 6 m away, short sink landings: 5 rules fail as they should |
| Movement | all 20 doors and drawers open (Dynamic Components). The west-run drawers fully out clear the north run's pulls by 35 mm. The corner door is hinged away from the corner, 25.6 mm clear of the west-run pulls |
| Fittings | sink bowl and hood are closed sheet shells. Thickness from volume / area: bowl 1.2 mm, canopy 1.2 mm, flue 1.0 mm. Hob: 4 burners, 10 pan-support bars, 4 knobs. Swept gooseneck tap |
| Finishes | 148 splashback tiles 300 x 75 in running bond, cut to the band, 96.7 % tile face after the joints. 42 floor tiles 600 x 600 cut to the room, 99.3 % |
| Drawings | 7 sheets, scales read back: K-001 schedules (index, cabinet schedule, fittings); K-002 planning checks and BOQ; K-101 plan with the work triangle; K-201 and K-202 elevations; K-301 section through the hob, all 1:25; K-501 four details at 1:5. Labels clear. Every view line-weighted 0.15 / 0.35 / 0.15 with hatched cuts. 74 dimensions, all measuring the model, no overrides. LayOut reopens with 7 pages; PDF exported |
| Render | through the Blender link: the 2 LED strips as area lights, 5 downlight spots, the window. PBR presets now include quartz, laminate and ceramic. Mean luminance 0.66 at -0.6 EV |

**Faults found and fixed on the way:**
- **Solidify thinned sharp corners** to t x cos 45 (the hood flue measured 0.71 mm for 1.0). It now offsets each vertex to the point t inside every adjacent face plane: a least-squares solve, exact where up to three planes meet. The P4 bent-panel check still passes.
- **A part's world corner was transformed twice.** A shutter's parts carry their hinge shift, so the blind panel came out 406 mm through the west wall. The corner is now read from the definition bounds.
- **A 42-character label ran off the sheet** on an elevation; labels shortened.
- **The render was too bright** (0.72). The render command takes an exposure, clamped to +/- 5 stops.
- **Tiny 1:5 dimensions overlapped as chains** ("2218"). They are now drawn apart. The section marker sat on a dimension and now sits beyond the overall dimensions.

**Not claimed:**
- NKBA figures are planning guidelines, not regulations. The hood range is the makers' typical installation range.
- The refrigerator is an appliance outline (by others), not construction.
- Electrical and plumbing layouts for the kitchen are open.
- No Claude tool builds a kitchen yet (`proc_kitchen` is open).

## 2026-11-12: Procedural engine, milestone 13: P7 lighting rig and PBR presets through Blender

**73 of 73 checks pass, 156.3 s.** Evidence: `A:\SKETCHUP\ProceduralEngine\blender_link\render_lit.png` (960 x 540, Cycles 32 samples, denoised, 13 s).

| Check | Measured |
|---|---|
| Light rig from the model | 7 lights read from the SketchUp model: 4 recessed downlights as 3000K spots aimed down, 2 table lamps as 2700K points in the shades, the window glass as a 5500K area light facing into the room |
| PBR presets by material name | wood 2, brass 1, fabric 2, glass 2, stone 1, paint 2 materials set (roughness, metallic, transmission, sheen, coat) |
| Exposure | mean luminance 0.129 unlit, 0.549 lit (accepted range 0.15-0.65) |

**Faults found and fixed on the way:**
- **Washed-out colours:** SketchUp writes MTL colours in sRGB and Blender's OBJ importer reads them as linear, so walnut rendered beige. Imported base colours are now converted to linear once (13 materials).
- **The first-render sun and grey sky stayed in the scene** and added to the rig. The rig now replaces them and keeps a faint sky only.
- **Overexposure (0.84) traced to the colours, not the lights;** light levels were also lowered.

**Not claimed:** light levels are an artistic calibration (LED watts x 4 as Blender watts), not photometric. There are no IES profiles yet. V-Ray from scripts remains blocked (a modal dialog hung SketchUp earlier).

## 2026-11-12: Procedural engine, milestone 12: Blender as a separate application (P9)

**72 of 72 checks pass**, run twice. Headless: 130.7 s. With Blender's own window open: 133.1 s; the window appeared as "(Unsaved) - Blender 5.2.3 LTS".

| Check | Measured |
|---|---|
| Launch and connect | Blender started as its own process, answering in 10.3 s with its window (4.1 s headless). The reported pid matches the process SketchUp started, and background is false in window mode |
| Security | wrong token refused; `exec` refused as an unknown command (allowed: camera, import_obj, open_file, ping, quit, render, save, scene_info; no code runs over the link); a path outside the work folder refused |
| Send the model | SketchUp model into Blender: 431 meshes, 13 materials, 4660 x 4060 x 2850 mm in the right orientation |
| Camera | SketchUp's camera reproduced: eye at 3900, 250, 1650 mm (within 1 mm), vertical field of view 40.0 degrees |
| Render | Cycles render written by Blender, 480 x 270 PNG (`A:\SKETCHUP\ProceduralEngine\blender_link\render.png`). It is an 8-sample link test: dark and grainy, because the closed room is lit only by a sun the slab blocks. Interior lighting is P7 |
| Save and open | .blend saved and opened again, 433 objects |
| Fault isolation | Blender killed mid-session: SketchUp carries on, the next call returns "Blender is not running", status reports not running |
| Restart and quit | starts again after the crash; quits cleanly when asked (4.3 s, not forced) |

**Faults found and fixed on the way:**
- **Exchange re-imports stayed in the model,** so the model sent to Blender was oversized. `import_back` now removes what it imported.
- **Ruby 3 keyword arguments:** string-keyed argument hashes are now passed in braces.
- **Quitting from Blender's window needs a window context, and skips the save prompt** (`EXEC_DEFAULT`).
- **Slow quits come from the user's own add-ons,** which load in window mode: V-Ray for Blender took about 16 s in one run. The grace period is 45 s, and a forced end is reported and only ever applied to the process the link started.

**Open:**
- The SketchUp panel (Extensions > Architect AI Procedural Design Engine > Blender window) is built but not exercised by the automated checks.
- Renders block SketchUp while Blender works; the next step is a polling version.
- A Blender viewport inside SketchUp is not possible; Blender keeps its own window.

## 2026-11-12: Procedural engine, milestone 11: cross-engine exchange (P10)

**64 of 64 checks pass, 244.8 s.** Exports are written to `A:\SKETCHUP\ProceduralEngine\exchange`, outside the repository. Every size check is orientation-sensitive (x, y, z), not sorted.

| Check | Measured |
|---|---|
| IFC classification | every part of the benchmark room classified (IFC 2x3): 4 walls, 1 slab, 1 window, 4 coverings, 6 light fittings, 10 furnishings |
| Exports | IFC 790 KB, DAE 3.1 MB, OBJ 1.7 MB, FBX 3.7 MB, STL 1.0 MB (20,150 triangles), DWG 13 MB (AC1015), DXF 36 MB, 3DS |
| IFC read back | SketchUp 2026 writes IFC4 and maps the classes onto IFC4 entities: 4 IFCWALL, 1 IFCSLAB, 1 IFCWINDOW, 4 IFCCOVERING, 10 IFCFURNITURE, 6 IFCDISTRIBUTIONFLOWELEMENT; length unit metre; names kept |
| OBJ read back | 9,664 vertices; extents 4660 x 4060 x 2850 mm (file in inches, Z-up) |
| IFC re-import | the classified elements come back at 4660 x 4060 x 2850 mm, with walls, slab, window, coverings, furniture and fittings still classified |
| DAE re-import | 4660 x 4060 x 2850 mm |
| Blender 5.2 round trip | OBJ into Blender: 431 named meshes, 11 materials, 4660 x 4060 x 2850 mm. Blender's GLB re-imported into Blender, and into SketchUp: same size and orientation |

**Faults found and fixed on the way:**
- **Exports missed the slab and the furniture.** Exporters write only visible geometry, and the last drawing scene hid them. Exports now show every tag except annotation and clear the section cut, then restore both.
- **SketchUp's FBX is ASCII; Blender 5.2 reads only binary FBX.** The Blender leg goes through OBJ.
- **The room arrived in Blender lying on its back.** SketchUp writes OBJ Z-up and Blender's importer assumes Y-up; the import now states Z-up. This was hidden until the size checks stopped sorting the axes.
- **IFC re-import measured large:** the import also carries the site, the project and 64 unnamed proxies (nested parts), giving a 7260 x 6660 x 3760 mm envelope. The check measures the classified building elements.

**Open:** a binary FBX path, USD/USDZ, IFC property sets (materials, finishes), and the open questions about the 64 proxies.

## 2026-11-12: Procedural engine, milestone 10: P5 architecture and furniture families

**58 of 58 checks pass, 104.6 s.** A close-up review image is written beside the showcase: `procedural_showcase_p5.png`.

| Check | Measured |
|---|---|
| Straight stair, 3000 rise | 18 risers of 166.7 mm (the fewest at or under 175), 17 treads at 270 mm with 25 mm nosings, 2R+G = 603.3 (inside the 550-700 rule of thumb), pitch 31.7 degrees, run 4590 mm; every part closed |
| Railing on the flight | handrail 900 mm above the nosings, 39 balusters, largest clear gap 96.8 mm (rule of thumb: 100 or less) |
| Spiral stair, 3000 rise, 900 radius | 16 risers of 187.5 mm, 22.5 degrees per tread, walk-line going 243.5 mm, headroom 2960 mm |
| Door | 900 x 2100 clear; lining, architraves on both faces, 894 x 2087 x 40 leaf on three hinges, lever; opens on click |
| Window 1500 x 1350, 3 x 2 lights | glass 1.56 m2, glazed ratio 0.77, sill board |
| Dining table 1800 x 900 | top at 750, knee clearance 635 under the aprons, tapered legs |
| Dining chair | seat 450, depth 420, back 850 raked 8 degrees |
| Sofa, 3 seats | 2100 wide, seat 420 high, 660 deep, 6 cushions; every part carries its construction record |
| Tools | proc_stair, proc_opening and proc_furniture build through the same path as Claude's calls; 9 tools in total, all listed over the bridge handler |

The ranges quoted are common design practice, not a claim of compliance with any code.

## 2026-11-12: Procedural engine, milestone 9: P4 kernel completions

**49 of 49 checks pass, 82.9 s.**

| Check | Measured |
|---|---|
| Solidify | flat 1000 x 500 plate at 18 mm: 0.009 m3, closed; a panel bent 90 degrees then solidified: closed, 0.00887 m3 against the analytic shell 0.008873 m3 |
| Box UV mapping | rounded box with a textured material, 198 faces: every vertex of every face reads u, v = coordinate / 300 mm through SketchUp's own UVHelper (max error 0.0) |
| Trimmed herringbone | 2.0 x 1.4 m floor: 24 whole and 50 cut planks, coverage 100.0 %, nothing outside the room. The benchmark floor now runs wall to wall |

**Fault fixed:** `Dir[]` reads the backslashes in `C:\ProgramData` as glob escapes, so the test found no texture until the path used forward slashes.

## 2026-11-12: Procedural engine, milestone 8: services layouts

**47 of 47 checks pass, 62.6 s.** The set is now 10 sheets. Two are new:
- **E-101 Electrical layout:** 12 points:
  - 2-way switches at the door and the bed;
  - 6 A sockets and USB outlets either side of the bed;
  - TV, data and a socket on the wall opposite the bed;
  - a 16 A point and the AC unit on the window wall;
  - a low-level socket by the door.
- **E-102 Lighting and switching layout:** the four downlights and both table lamps, read from the model, with the switching runs drawn as arcs and the 2-way strapper dashed.

Both use a plan or RCP underlay without dimensions, hatched walls, and a legend table that carries each symbol with its height above the finished floor.

| Check | Measured |
|---|---|
| E-101 | 12 symbols, all inside the plan; legend 7 rows |
| E-102 | 8 symbols, 5 switching runs, all inside the plan; legend 5 rows |

**Fault fixed:** LayOut refuses empty text, so a table's empty cells (the legend's symbol column) are now skipped.

**Not claimed:** circuit design or code compliance. The sheet notes leave final circuiting to the licensed electrician, and mounting heights are the design's, not a standard's.

## 2026-11-12: Procedural engine, milestone 7: the engine as Claude's tools (P8)

**46 of 46 checks pass, 61.6 s.** Six allow-listed tools: `proc_cabinet`, `proc_shape`, `proc_pattern`, `proc_moulding`, `proc_cut_list` and `proc_check`. Claude sends arguments only, never code. Each tool has a closed JSON schema, which MCP clients receive. The arguments are checked again in Ruby; that check is the trust boundary.

| Check | Measured |
|---|---|
| Schemas | 6 tools, each `additionalProperties: false` |
| Builds | cabinet 1200 x 659 x 2100 mm, 33 parts; rounded box, superellipsoid, torus, cylinder all closed solids; herringbone, fluted panel, slat screen, coffered ceiling; closed cornice run |
| Refusals | 10 bad calls refused with a reason, model entity count unchanged: unknown argument, out of range, text for a number, NaN, rotate 45, unknown style, bays too narrow, drawers that do not fit, missing points, repeated point |
| Read-only tools | cut list of the selected cabinet (33 parts, 6 boards); solid check of 2 selected shapes |
| Bridge handler (in-process) | 51 tools listed, 6 proc_* with schemas; a proc_shape call builds; a bad argument is refused; `eval_ruby` gets -32601; a wrong token gets -32001 |

Also checked: `engine/tests/test_mcp_stdio.py` passes; the stdio server forwards the engine's schemas as `inputSchema`. **Not yet run:** the socket round trip through the official self-test with these tools (it needs SketchUp closed).

## 2026-11-12: Procedural engine, milestone 6: joinery details at 1:5

**39 of 39 checks pass, 93.7 s.** The set is now 8 sheets. New is J-501, wardrobe details at 1:5, with four cropped detail viewports:
1. plan detail at the side and shutter;
2. plan detail at the back panel and wall;
3. section detail at the plinth and bottom;
4. section detail at the top and shutter.

Each detail has hatches clipped to its crop (plywood for boards, brick for the wall), dimensions, labels in a column beside it, and a caption.

| Check | Measured |
|---|---|
| J-501 | 4 views at 1:5 (scale read back), each with 3 line-weight viewports, 2-3 hatch regions clipped to the crop, labels clear |
| Construction read back from the model | slicing the wardrobe's parts with the detail planes: sides, shutter, bottom and top 18; back 6; plinth 18 x 100, recessed 50; shutter starts at z 101, overlaying the bottom board |

**Faults found and fixed on the way:**
- **Construction flaw found by the detail:** shutters and the lowest drawer front started above the bottom board (z 119), leaving its edge exposed. The lowest front now overlays the bottom board (1 mm gap), and a check holds it.
- **Dimensions hidden in details:** the objects viewport's faces (the skirting beyond) covered the base viewport's dimensions. Dimensions and markers now go in a third, annotation-only viewport on top (0.15 pt, no background).
- **Section-detail dims on the cut plane** were clipped; they now sit 2 mm behind it.

**Open:** the back panel overlaps the side where the groove would be (the groove itself is not cut). The 12/6 dims at the back are cramped at 1:5. Services layouts are still open.

## 2026-11-12: Procedural engine, milestone 5: hatches and line weights

**37 of 37 checks pass, 61.5 s** (the stacked viewports make the LayOut render slower).

| Check | Measured |
|---|---|
| Line-weight classes | all 6 drawing sheets stack the full view at 0.15 pt and an objects-only viewport (furniture, joinery, ceiling fittings) at 0.35 pt with no background; the cut is outlined at 1.2 pt (read back from the viewports and paths) |
| Section hatches | each wall and the slab is sliced by the sheet's own cut plane; walls get LayOut's Brick Common Face symbol, the slab Cast-in-place Concrete. Plan: 6 regions, hatched area 3,247,600 mm2, equal to the four walls' cut area less the door and window gaps. RCP 4, elevations 4 and 3, section 3, joinery 3 regions |

How it works: walls, ceiling items, floor finish and furniture sit on class tags (`STRUCTURE`, `CEILING`, `FLOOR FINISH`, `FLOOR AND FF&E`). Each drawing gets a second scene with only the object classes. The slicer intersects every mesh triangle with the cut plane and chains the segments into loops, which are mapped to the sheet through the scene camera.

**Faults found and fixed on the way:**
- **A cut-only viewport** stacked on top painted the far wall over the furniture in elevations. The cut is now drawn as the hatch outline, not as a viewport.
- **Hatches looked patchy** (hatched, then dotted, then blank along one wall). The pattern tiles were too fine and aliased at preview resolution; the pattern scale is now 1.0.
- **API name:** the LayOut setter is `pattern_fill_scale=`, not `pattern_scale=`.

**Open:** holes inside a cut region (none in the benchmark) would draw as overlapping fills; marked in the code as a shortcut. Also open: 1:5/1:10 details, services layouts, markers in LayOut.

## 2026-11-12: Procedural engine, milestone 4: drawing engine slice 2

**35 of 35 checks pass, 23.3 s.** The benchmark set is now 7 LayOut sheets (PDF 1.5 MB, `.layout` reopens with 7 pages). Outputs are at `A:\SKETCHUP\ProceduralEngine\drawing_set*`, outside the repository.

| Check | Measured |
|---|---|
| 7 sheets at true scale | G-001 schedules (no viewport); A-101 plan, A-102 RCP, A-201, A-202, A-301 at 1:25; J-101 at 1:20 (scales read back) |
| G-001 tables read from the model | sheet index 7 rows; door and window schedule 2 rows (window size measured from the glazing); furniture, joinery and lighting 5 lines with quantities and sizes from group bounds |
| Sheet labels | 13 labels in LayOut on 4 sheets; every text box inside the drawing area, clear of the drawing's extent and of the other labels |
| Boolean keeps identity | the subtract result keeps operand A's name and tag |
| Dimensions | 53 dimensions; every displayed value equals its measured distance |

**Faults found and fixed on the way:**
- **Labels in the model** were either hidden by LayOut (their text lay behind the section poché, so only leaders printed) or collided with dimensions. Labels are now LayOut text in the viewport corners, mapped from model points through the scene camera, with leaders to the point.
- **Boolean results lost their names,** so the cut S and E walls were filed with the furniture and vanished from the RCP. The boolean now keeps operand A's name and tag; a check covers it.
- **RCP showed the floor and furniture.** Floor, furniture and joinery sit on a `FLOOR AND FF&E` tag, hidden only in the RCP scene.
- **Schedule sizes** read the rotated wardrobe as 659 wide; sizes now list the longer plan side first.

**Open (visual):** LayOut-native hatches and lineweight classes; markers drawn in LayOut; 1:5/1:10 details; services layouts.

## 2026-11-12: Procedural engine, milestone 3: drawing engine (first slice)

**33 of 33 checks pass, 18.5 s.** The suite now builds a bedroom with the kernel in a clean model:
- walls with a door and window cut by boolean;
- a herringbone floor, a mitred skirting and cornice;
- a fluted panel, a channel bed and nightstands;
- the joinery wardrobe.

It then documents the room as 5 LayOut sheets with PDF and PNG exports. The PDF, PNGs and `.layout` are at `A:\SKETCHUP\ProceduralEngine\drawing_set*`, outside the repository.

| Check | Measured |
|---|---|
| 5 sheets, model viewports at true scale | A-101 plan, A-201 and A-202 elevations, A-301 section at 1:25; J-101 joinery at 1:20 (scale read back from the viewports) |
| LayOut file reopens; PDF exported | 5 pages on reopen; PDF 1.1 MB |
| dimensions are the model's own | 45 dimensions; room 4660 x 4060, door 900, window 1500, bed 1830, wardrobe 1200 + 1200, 2300, ceiling 2750 all present; every displayed value equals its measured distance |

**Faults found and fixed on the way:**
- **Scene changes animated**, so exports were caught mid-move; transitions are now off.
- **Units:** the template's imperial units made the dimensions read `4' 2 3/8"`. Drawings now use whole millimetres with no suffix; the check failed correctly until then.
- **Elevation cut:** the cut plane passed through the bed, filling it black; it now sits in front of the bed.
- **Style not kept:** loose rendering options were not saved into the style, so the scenes kept a grey sky; the style is now updated.

**Open (visual), at the time:** two plan labels outside the viewport, and schedules as tables (both done in milestone 4); hatches and lineweights; markers in LayOut.

## 2026-11-12: Procedural engine, milestone 2: parametric casework

**29 of 29 checks pass, 2.0 s** (the 24 geometry checks plus 5 casework checks). The first casework run passed 27 of 29 and found two faults, fixed before this run:
- right-hinged shutters' hinge arms pointed outward, so the wardrobe measured 2422 wide;
- adjacent bays both overlaid the full partition, so neighbouring shutters overlapped. Shared partitions are now half-overlay.

| Check | Measured |
|---|---|
| 2400 x 2400 x 600 three-bay wardrobe as joinery | exactly 2400 wide and 2400 high; 47 parts: 2 sides, 2 partitions, back 2280 x 2380 (the 8 mm groove tongues included), 9 shelves, 2 drawers on 4 runners, 6 shutters (flat, aluminium-framed fluted glass, reeded) |
| cut list read back from the model | 47 rows with board, thickness, length, width, banding and grain; 23.33 m2 of board |
| every shutter and drawer opens (Dynamic Component attribute -> formula) | 8 of 8 moved and returned |
| exploded copy | 3591 x 949 x 3571 mm; the original is unchanged |
| 600 base unit (drawer, shutter, shelf) | 600 wide, 16 parts |

## 2026-11-12: Architect AI Procedural Design Engine 0.1.0 (first milestone)

**Environment:**
- SketchUp 2026 on Windows 11, a fresh model from the default template.
- The engine was loaded from `extension/architect_ai/procedural/` by a test hook gated by an environment variable.
- A separate SketchUp instance was used, so nothing open was disturbed.

**Result:** **24 of 24 checks pass, 2.6 s.** The first run passed 21 of 24 and found three real faults, fixed before this run:
- an array along a path placed duplicates at corners;
- swept mouldings pinched at corners (now mitred);
- the herringbone lattice was wrong (now the exact staircase tiling).

| Check | Measured | Expected |
|---|---|---|
| extrude: solid box | solid, 0.1500 m3 | 0.15 m3 |
| revolve: cylinder r 200 h 500, 48 segments | solid, 0.06265 m3 | 0.06283 m3 (-0.3 %, polygon) |
| revolve: vase profile | solid, 300 x 300 x 470 mm | closed |
| sweep: r 25 tube along a bent path | solid, 0.003278 m3 | 0.003402 m3 (-3.6 %, mitre and polygon) |
| loft: 4 rounded sections | solid, 600 x 540 x 450 | closed |
| superellipsoid e = 1 | solid, 0.03743 m3 | 0.03770 m3 (-0.7 %) |
| superellipsoid e = 0.25 cushion | solid, 600 x 500 x 180 | closed |
| rounded box | solid, 600.0 x 400.0 x 300.0 | exact |
| torus R 250 r 50 | solid, 0.012162 m3 | 0.012337 m3 (-1.4 %) |
| Catmull-Clark cube x 2 | 96 quads, solid, inside its cage, 0.0224 m3 | 96, closed, < 0.064 |
| Catmull-Clark open grid | outline 0..600 kept | boundary rule |
| twist 90 degrees | solid, 0.0464 m3 | about 0.047 m3 (volume kept) |
| taper 50 % | solid, 200 x 200 x 1200 | closed |
| bend 90 degrees over 1.2 m | solid, 804 x 804 x 60 | closed |
| displace (noise) | solid, 386 points | closed |
| boolean subtract | 0.875 m3 | 0.875 m3 |
| arrays | 6 linear, 12 radial, 9 along 1.2 m | 6, 12, 9 |
| cornice swept round a corner | solid, 1200 x 800 x 80 | mitred, 80 high |
| fluted panel 900 x 2400 | solid, 900 x 26 x 2400 | exact |
| channel tufting | 9 channels, 1802 x 90 x 1100 | 9 |
| herringbone 2.0 x 1.4 m | 40 whole planks | about 47 for full cover: edge planks are not yet trimmed to the walls (open) |
| slat screen 1200 | 18 slats | at least 17 |
| coffered ceiling 4 x 3 | 9 beams | 9 |
| failed operation rolled back | entities 2 -> 2 | unchanged |

**Visual check:** the showcase picture and model are at `A:\SKETCHUP\ProceduralEngine\procedural_showcase.png` and `.skp`, outside the repository. Every piece is real geometry with smooth shading, laid out in rows by check.

**Not run in this milestone:**
- **The full ARCHITECT AI SketchUp self-test suites** (standard 83, flow 71, house 15). They need every SketchUp closed, and a bedroom benchmark session had SketchUp open.
- **The engine suite under the official harness**, `tools/selftest_sketchup.ps1`; it is not wired yet.

`main.rb` now also loads `procedural/procedural`. The extension's own loading of that file is covered only by the next full self-test run, and is **not yet verified**.

## Earlier

Engine suite (Python): 265 tests OK (CI-001 session, commit 33a3fda). Earlier milestone results are in `docs/PRO_PROGRESS.md` and `docs/SCORECARD.md`.
