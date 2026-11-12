# Model library: real furniture and decor models

The owner compared the model with 13 reference drawings (2026-11-10) and found it "way too basic". The main cause: every sofa, bed, chair, lamp and plant was built by code from simple shapes, while the references use detailed designer models. The model library closes that gap: a house build places a real `.skp` model wherever one fits a planned piece.

## Where the models go

```
A:\SKETCHUP\ArchitectAI Models\        (the Sand Box drive; Documents\ArchitectAI Models when there is no A:)
  sofa\  armchair\  bed\  bed_single\  bedside\  coffee_table\  side_table\  console\
  dining_table\  dining_chair\  desk\  office_chair\  tv_unit\  bench\
  vase\  plant\  books\  floor_lamp\  table_lamp\  decor\
  pendant\  rug\  art\  mirror\
```

SketchUp creates the folders (with a README) the first time the extension runs. `sources.csv` in the folder lists every model's title, author and source. The Design tab shows how many models are ready and opens the folder. Set `ARCHITECT_AI_MODELS` to use another folder.

## Checking models before they are used

```
powershell -File tools/selftest_sketchup.ps1 -Runs 1 -Models
```

This opens every model in SketchUp, measures it, counts its faces and saves a picture from the front to `tmp/model_check/`. Problems are then fixed in `library.json` in the library folder:

```json
{ "bed/some_bed.skp": { "rot": 270 },
  "sofa/bad_sofa.skp": { "skip": true } }
```

- `rot`: the turn (anticlockwise seen from above) that makes a model drawn sideways face the front.
- `skip`: leaves out a file with a problem, such as wrong units, a backdrop plane or 3D text inside it.

The first check (2026-11-10) skipped 4 of 21 files and turned 2.

## Repaired, not discarded (the owner's rule, 2026-11-10)

A wanted model that is the wrong size, or carries extras, is rebuilt to the required size and used. It is not dropped.

- **Wrong units:** the engine checks each model against the ergonomic size range for its kind (`models.ERGO`). A model off by a unit factor is rescaled, and a 1650 mm sofa drawn 100× too big is put back to size. A model off by less than 5× is not a unit error: it carries extras, so it is never stretched to fit.
- **Shape:** a "TV unit" as deep as it is long, or "art" a metre deep, is a scene rather than the piece, so it is left out.
- **Extras:** while indexing, SketchUp removes people and scale figures and paper-thin backdrop sheets far bigger than the piece, and saves a cleaned copy in `_cleaned\<kind>\`. The original stays untouched.
  - The most detailed item, the piece itself, is never removed.
  - Bolder automatic stripping was tried. It removed real parts (bed legs, drawer fronts), so it was withdrawn: anything more needs a hand rebuild.

**Left out on 2026-11-10, with reasons** (12 of 54):

- Pavone chair and wood-frame lounge chair: no unit factor gives a chair.
- Galileo lamp: a panel inside its only group.
- Two drum side tables: a 3D brand logo.
- Slatted console, TV media unit, gallery art, round mirror: whole room scenes around the piece.
- Low TV console: carries a TV and a figure.
- Mid-century desk: sold as a set with its own chair.

These need a hand rebuild in SketchUp: delete the extras, save, and they are used on the next build.

## What a model must be

- **One piece per file,** at real size, standing on its floor.
- **Facing the front:** in SketchUp's Front view you see its front (a sofa's seat, a bed's foot).
- **A file you may use.** Models keep their own licences and stay on this computer: the folder is outside the repository and nothing in it is pushed anywhere.

## How a model is chosen

1. SketchUp measures each file once (width × depth × height) and caches the sizes in `index.json`.
2. The index goes to the engine with every house build.
3. For each planned piece the engine (`engine/architect_engine/models.py`) picks a model of that kind:
   - **Sofas, chairs, bedsides** are fitted by footprint. The model is scaled uniformly, by 0.85 to 1.2 at most, to the planned width (within 12 %), and its depth must stay within 125 % of the planned depth.
   - **Beds** are matched by length; a wide headboard may pass behind the bedside tables.
   - **Dining tables, consoles, desks** stretch to the planned length and depth, each by 0.7 to 1.5.
   - **Coffee and side tables** keep their shape and shrink to stay inside the planned slot.
   - **Plants** keep their real size.
   - **Other decor** (vases, lamps, books) is fitted by height.
   - **Weight limit:** a model over 120,000 faces is left out, and a house stops adding models at 1.5 million faces.
   - Equal fits rotate, so a room does not repeat one vase.
4. The builder places the file, centred on the planned footprint. If no model fits, or a file cannot be loaded, the built-in generated piece is used.

The generated piece stays in the build data either way, so clearances, rugs, views and schedules keep working, and builds without a library are unchanged.

## What to collect first

The pieces that carry a room, in the style of the references (low, modern, some curves):

| Folder | Models | Planned sizes they should be near (width × depth, mm) |
|---|---|---|
| `sofa` | 3-seat modern sofa; a curved or bouclé sofa; a 2-seat | 2200–2400 × 900–1000; 1600–1800 × 900 |
| `armchair` | lounge chair; accent chair; swivel tub chair | 750–900 × 750–900 |
| `bed` | king bed with made-up bedding; queen bed with bedding | 2000 × 2200; 1800 × 2150 (with headboard) |
| `bedside` | drum bedside; drawer bedside | 450–550 × 400–500 |
| `coffee_table` | block or drum coffee table; a nested pair | 1000–1400 × 600–800 |
| `side_table` | pedestal side table | 400–550 round or square |
| `console` | slim console | 1200–1800 × 350–450 |
| `dining_table` | 6-seat and 8–10-seat tables | 1800 × 900; 2400–3000 × 1000–1100 |
| `dining_chair` | upholstered dining chair | 450–550 × 500–600 |
| `desk`, `office_chair` | writing desk; task chair | 1400 × 650; 600 × 600 |
| `floor_lamp`, `table_lamp` | arc or tripod floor lamp; ceramic table lamp | height 1500–1800; 450–650 |
| `plant` | fiddle-leaf fig, olive tree, palm in a planter | height 1200–2000 |
| `vase`, `books`, `decor` | vases with branches, book stacks, bowls, sculptures | height 150–500 |

**Sources**

- **3D Warehouse** (free with a Trimble account): the same community models most SketchUp interior designers use. Download each as a SketchUp file.
- **Purchased model packs** the owner holds a licence for.
- **Poly Haven** (CC0, no account): good vases, books, a few lamps and tables, potted plants. Its furniture is realistic but mostly vintage or generic, not designer-modern.
- **Sketchfab** and **BlenderKit** free models need the owner's own account; they come as glTF / FBX / Blender files and must be saved as `.skp` first.

The shared "Pixel Studio - Interior Bundle" drive holds no 3D models: it has 2D CAD blocks (DWG), document templates, moodboards, 1000+ design-idea images, Lumion presets and a course. Its licence allows personal and client use and forbids sharing or uploading the files.

## Picking and adding models: the Library tab

The panel's **Library** tab lists the models of a kind with their indexed sizes.
- **Place selected model** hands one to SketchUp's place tool, already turned by its library turn.
- **3D Warehouse** asks SketchUp to open its own 3D Warehouse window, where you are signed in. If the window does not open, use Window > 3D Warehouse. Insert a model, select it, then choose **Add the selected component**.
- **FurniMesh free library** opens the FurniMesh page for the kind in your browser. Its library is free for commercial use without attribution; `.skp` downloads need a free FurniMesh account. Download the file into `A:\SKETCHUP`, then choose **Add a downloaded .skp...**: the file is copied into the kind's folder and the original stays where it was.
- **Turn to face the front** stores a quarter turn in `library.json` for a model that faces another way.
- An unreadable `library.json` is never overwritten.

Nothing is downloaded or scraped by the extension: every model comes from your own account and keeps its own licence. Paid libraries such as Focused 3D Library are not used.

## Limits

- Wardrobes, kitchens, vanities, sanitaryware, doors and windows stay generated: they are built to the plan's exact sizes.
- A model in the wrong units is rescaled only by a unit factor (cm, m, inches) that brings it into its kind's ergonomic range; a model no factor repairs (a 2 mm or 80 m "sofa") is left out.
- The built-in Cycles render reads the generated pieces, not the library models. Render the saved `.skp` in D5, Enscape, V-Ray or Lumion to see the library models.
