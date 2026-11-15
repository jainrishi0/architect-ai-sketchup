# Coohom gap analysis vs ARCHITECT AI

Written 2026-11-15. Method: the owner's signed-in Coohom account (plan shown as **BASIC / Free Version**, watermarked), read-only; Coohom public help pages; five YouTube tutorials read in full or in part (transcript plus the video itself opened at timestamps, one frame per step). Nothing was saved, exported, rendered or bought. Facts are marked **[seen]** (account or video frame), **[help]** (help-centre page), **[search]** (only a web-search snippet, page not re-read) or **[inferred]**.

Account side effect to know about: opening `https://www.coohom.com/pub/tool/bim/cloud` makes Coohom itself create an "Untitled" project each time it loads (two "Untitled" projects now sit in Recent projects, 8-9 min old at the time of reading). They are empty and can be deleted by the owner. Opening an existing project card from the workbench redirected to the pricing page (upsell gate on BASIC), so an existing design file could not be opened; the render dialogs, material editor and properties panel were read from the tutorial videos instead. The render page could not be opened in the empty project (the Render button did nothing without a scene).

## 1. Sources

Account (read 2026-11-15): `https://www.coohom.com/pub/tool/bim/cloud`, `https://www.coohom.com/pub/saas/workbench`.

Help centre: `https://www.coohom.com/helpcenter/how-to-upload-import-cad-floor-plan-files` (CAD import), `https://www.coohom.com/helpcenter/article/how-to-export-download-floor-plan` (floor plan drawings), `https://www.coohom.com/helpcenter/3FO4K4WK54EJ` (2023/6/15 update, construction drawing), `https://www.coohom.com/helpcenter/what-can-i-export-download`, `https://www.coohom.com/helpcenter/how-to-export-my-project` [search].

YouTube (dates from the page's `publishDate`; "recent" rule: 6 months, fallback 12; all 5 are inside 12 months, 4 are inside 6):

| # | Video | URL | Uploaded | Length | Channel |
|---|---|---|---|---|---|
| V1 | Generate Roaming Videos, Improver's Lesson 10 | https://www.youtube.com/watch?v=V0cGZW7lsDc | 2026-09-04 | 4:46 | Coohom School (official) |
| V2 | Create Interactive 720 VR Tour, Improver's Lesson 9 | https://www.youtube.com/watch?v=aZHOb_VwQWU | 2026-09-01 | 6:41 | Coohom School (official) |
| V3 | Design a Full House in 10 Minutes (house / exterior / garden / 4K render) | https://www.youtube.com/watch?v=K-EQdqzb5Uc | 2026-06-27 | 9:37 | Coohom (official) |
| V4 | Coohom Full Tutorial for Beginners 2026 (Step by step) | https://www.youtube.com/watch?v=03M6YuDjytQ | 2026-07-05 | 22:28 | Toolysto (third party, affiliate; auto-captions with errors) |
| V5 | Get High-Quality Renders, Beginner's Lesson 6 | https://www.youtube.com/watch?v=Q9ADavGCHs0 | 2026-01-14 | 5:14 | Coohom School (official). About 10 months old: used because no official render-settings lesson is newer. |

V1, V2, V3, V5: full transcript read. V4: transcript skimmed in full (every 5th segment of 174) and the render section (18:56 to end) read in full; the beginner narration in between is generic. Not used for lack of time: "Coohom AI Instant" (Bk0VnAewWs8, 2 months, 1:06), "Draw a Multi-floor Floor Plan" (dTI5EHUcEog, 2 months), kitchen design (90WPSJ5bnpo, third party, 2 months), "How to Use Loft Tool in Material & Component" (wpV7ho8LkDM, 5 months). These are the next to read for the material-editor and AI sections.

## 2. Coohom feature map by module

### 2.1 Shell [seen]

- Left rail (7): Floor plan, Models, Drawings, Advanced tool, AI, Inspiration library, Resource manager.
- Top bar: File, Save, Undo, Redo, Clear, Toolkit, Render, Gallery, "Live render (Beta)" switch with credits "Top up", Share, Help, "Search for help".
- File menu: New, Save (Ctrl+S), Save as (Ctrl+Shift+S), Restore historical versions.
- Clear menu: All, Decoration, Dimension, Marking >, Annotation, Furniture, Parametric ceiling, Finishes, Custom furniture >, Reference line.
- Render menu: Live render, Classic render.
- Toolkit: Material brush (M), Reference line (I), Measure (Z), Dimension, Annotation, Array >; group "Floor plan": Flip >, Align multi-floor units >, Household detection tools, Check hardware abnormalities.
- Canvas: 2D / 3D switch, floor selector (1F ...), eye (visibility), lock, zoom 100 %, fit, "Edit" and "Split area" (top centre of the 2D canvas), "AI Layout" (1 Free Trial badge).
- Right panel tabs: 3D | Rooms | Drawing; Floor properties: New upper floor, New lower floor, Current floor, Interior area, Room height (default 9'2"), Slab thickness (default 0'5"), Opacity of Wall and Floor (0 to 100 %, linked).
- Workbench (`/pub/saas/workbench`): Create new project = Interior Design, Kitchen & Closet Design, House Design, AIHOM (Beta); Upload floor plan, Create blank project, AI layout; left nav Home, Projects, AI tools (AI Image, AI Modeler, AI Layout), Models, Academy, Community, Settings, Refer & Earn. Recent-project cards carry a "V5.0" tag.
- Second product inside the same tool: **Coohom Architect** (exterior / "New house project", V3): Build / Decorate / Material / Library tabs, "To Interior" switch.

### 2.2 Floor plan module [seen; V3, V4]

- Import floor plan: "Import 2D drawing" (CAD, PDF, PNG, JPG [help]). DWG limit 5 MB, DXF 10 MB, millimetres, one plan per file [search]. Multi-drawing CAD with floor matching, per-floor name and height, "Align multi-floor units" (align with upper / lower) [help].
- Draw room: Straight wall (B), Rectangle wall (F), Arc wall (H), External area. Live length input (V4: 2330 x 1230 mm), room gets "Unnamed 33.97 m2" label, walls auto-square.
- Doors and windows: Door, Window, Bay window, Opening. A door dropped on a wall cuts its hole automatically (V4 5:19).
- Add structures: Column, Beam, Staircase, Flue, Floor opening, Partition wall, Bay window sill, Niche.
- Canvas tools: Edit, Split area (V3-adjacent lesson "How to Split the Floor Plan Area"), Merge / Align wall tools (lesson titles only), multi-floor (new upper / lower floor, basement, copy from floor).
- **Space Planner** (exterior module, V3 0:41): a palette of room blocks dragged on a canvas, edges resized, blocks snap to share walls; "Generate 3D plan" turns the blocks into walls, slab, roof, railing in one click. Palette: Entrance (Porch, Entrance door); Activity space (Living room, Dining room, Kitchen, Study); Living space (Bedroom, Bathroom, Cloak-room); Transportation (Entrance, Aisle, Floor hole dipping, Single run staircase, Double run staircase); Outdoor (Balcony, Terrace, Garage). Wall thickness button, shortcut panel (multi-select, box select, delete, copy, cancel).
- AI Layout (canvas) and AI layout (workbench): generate a layout from the plan. Not run (credit use). Trial count shown: "1 Free Trial".

### 2.3 Models module (catalogue) [seen]

Search by keyword and by image (camera icon). Personal: AI modeler, Favorites, Uploads, Recently used. Explore: Popular, Brands, Recommend. Catalog (full tree in section 3). Filters: sort, Color, Style (per category, e.g. Modern / Industrial / Farmhouse), funnel (more filters), "All types (N)" third-level type dropdown, paging (105 pages on the default list). Behaviours (V4): objects snap to floor and wall, wall objects slide up and down the wall, drag arrows to stretch, hold Alt to place objects sequentially, objects can be copied as arrays, "Create your AI model" when a search has no results. V3: swap icon replaces a door or window by a recommended one in one click; grouped lawn tiles copied as a set.

### 2.4 Drawings module [seen + help]

Left panel has three entries: **Construction**, **Floor plan**, **Custom furniture drawings**.

- Floor plan drawings [help]: choose a template (hover shows colour schemes); wall shadows and furniture shadows (both on by default); shadow direction (wheel or typed angle); background colour; show/hide design info; editable Project name and Project area; Text and Picture boxes; Annotation mode: Auto-annotation (fills missing dimensions), Dimension (e.g. Aligned), Attribute (click furniture or room to print its data), Text, Leader, Symbol, Clear; "Adjust the size" tool sets the plan size and scale; export **Image or PDF**, for Elite plan only [help].
- Construction drawings [help 2023/6/15, search]: supported views are floor plan view, ceiling plan view, elevation view and wall positioning view; annotation leader repositioning; hard decoration material table (list); custom spliced drawings; small-room filter (rooms under 1.6 m2 hide room info), area and perimeter as symbols (enterprise implementation setting); PDF standard with ctb printing; elevation annotations follow ceiling height. Export formats **CAD, PDF, JPG, Mix** (Mix = CAD + JPG + PDF together) [search]. "Coohom currently does not support exporting the whole model" [help]. Enterprise quotation lists export as DOCX, XLSX, PDF [help].
- Custom furniture drawings: not opened. [inferred] drawings of the custom furniture built in Advanced tool (Closet, Kitchen & Bath).
- Section drawings: no help page or video found that says Coohom generates sections. Treat as **not offered** until seen.

### 2.5 Advanced tool [seen]

Material & Component; Kitchen & Bath (Alt+4); Closet (Alt+5); Doors & Windows (Alt+6); Custom modeling (New). Inside not opened. V4 shows "Edit paving" (Free Paving / Tile Paving, Straight line, Rectangle, Measure, Guides; border categories All / Wavy line / Waistline, "Border Tile", "Chair rail molding") used to add skirting and trims to a wall or floor. Lesson title: Loft tool in Material & Component.

### 2.6 AI [seen]

AI panel holds one tile: **AI Image Generator**. Workbench: AI Image, AI Modeler (image or text to 3D model, "Create your AI model"), AI Layout, "AIHOM (Beta)" project type; "AI Instant" (video title: customer needs to complete home design). AI Room Simulation (Beta) toggle in exterior render. None run (credits).

### 2.7 Inspiration library [seen]

Public library / Personal tabs, search, 29 style chips: Unlimited, New Chinese style, Modern simplicity, Light luxury, Minimalist, Cream-colored style, Rustic style, European style, Nordic style, Simple European style, Hong Kong style, Industrial style, Postmodern, Mix-and-Match, Pastoral style, Japanese style, Mediterranean style, American style, Simple American style, Southeast Asian style, Chinese style, Italian style, New classics, French style, Wabi-sabi style, Vintage style, European retro, Hotel style. Sort, Space filter, More. 155 pages of whole-house and single-room designs (labels: Dining room, whole room-kitchen, Rest room, Children's room, washroom, living room, Whole house, bedroom, balcony, multi-function room), each marked "Gratis" (free to apply). Personal tab for the owner's own.

### 2.8 Resource manager [seen]

Grid/list toggle, filter, "Choose" bottom bar with lock, hide, delete: a list of every object and material in the scene. Empty in a blank project.

### 2.9 Material editing and object properties [seen in V3, V4, V5]

- Material panel: Public library / Enterprise Library / Mine; sort "Lastest"; Colour filter; funnel; "3D" preview toggle; PBR badge on physically based materials. Click a face to apply; Ctrl (Windows) / Cmd = apply to the whole surface; exterior pop-up "Apply to other External facades: All / Same material / Cancel"; Select, Same material, Material brush, Adjust seam tools. Interior apply to all four walls at once (V4 9:22). Texture scale adjust (V4 8:08).
- Material properties (exterior panel, V3 2:42): material name and brand, Direction, Lateral offset, Longitudinal offset, rotation and scale fields.
- Render-time material adjust [search 3FO4K4WK54EJ]: "Material Effect Adjustment" with Advanced Brightness, VR colour, hue, saturation, Reflection, Reflection Glossiness, Fresnel.
- Object properties (V3 4:30, door): Replace (G), Replace material, Elevation (base level, level offset in mm), Size (width 7033, height 2200, depth 240 mm), toolbar for flip, copy, hide, lock, delete.
- V5 3:43: material drag-and-drop onto furniture inside the real-time render editor updates the preview live.

### 2.10 Render module (see section 5 for the full list)

## 3. Catalogue tree and materials tree [seen, harvested from the live Models tree 2026-11-15]

Level 1 (16 groups) and level 2 (every leaf). Level 3 ("All types" dropdown) is given where it was read.

**Construction** (13): Doors [Interior doors, Sliding doors, Exterior doors, Door frames, Folding doors, Open doors]; Windows [Floor to ceiling, Standard windows, Sliding windows, Bay windows, Sash windows, Styled windows]; Feature walls [Wall paneling, Accent walls]; Stairs; Decorative ceilings [Suspended ceilings, Parametric ceilings, Ceiling paneling]; Platforms; Dividers; Railings; Columns&Beams; Modeling [Baseboard, Crown molding, Decorative carving]; Roofs; Building; Exterior.

**Finishes = the materials tree** (12): Paint Palette; Tiles [Wall tiles, Marble tiles, Ceramic tiles, Floor tiles, Mid century modern tiles, Antique tiles, Glazed tiles, Polished tiles, Mosaic, Hexagonal brick tiles, Sintered slab, Microcrystalline stone]; Stone [Marble, Terrazzo, Granite, Artificial stone, Cultured stone]; Flooring [Parquet flooring, laminated wood flooring, Wooden flooring, Chevron flooring, Straight flooring, Others, Wood plastic flooring, Herringbone flooring, Cork flooring]; Wooden [seen in V4: All, Log, Wood Veneer, Bamboo Vine, Wood Grain, Pure Color Wood, Painted Wood, Hightlight Wood, Matte Wood, Mixed Oil Wood Grain]; Wallpaper [Wall cloth, Wallpaper, Wall Murals, Integrated wallboard]; Carpet; Others; Concrete; Coating; Tile setting pattern [Single tiles, Double tiles, Multiple tiles]; Floor laying pattern. Filters on materials: sort, Colour, funnel, 3D preview, PBR badge. Exterior material chips (V3): All, stone, paint, culture stone, timber, concrete, marble, granite, brick, cladding, metallic; exterior groups Wall, Roof, Pavement, Door&Window, Stair&Handrail, Decoration, Emissive material; interior groups Wall, Floor, Ceiling, Door&Window, Staircase, Handrail.

**Living room** (9): Sofas [L-shaped sofas, Fixed sofa set, Three-seater sofas, Single sofas, Loveseats, Booth seating, Bean bags, Chaise Lounges, Sofa beds]; Tables [Coffee tables, Side tables, Console tables, Tea tables]; Storage [Shelves, Wall cabinets, TV & Media furniture, Wine cabinets, Partition cabinets, Display cabinets]; Chairs and Benches [Ottomans & stools, Armchairs, Recliners, Functional sofas]; Electronics & Entertainments [TV, Audio and video equipment]; Screens; Fireplaces; Sectional sofa set; Sectional TV stand set.

**Bedroom** (8): Beds; Bed benches; Storage; Dressing tables & stools; Mirrors; Mattresses; Sectional bedroom set; Sectional dressing table set.

**Dining room** (7): Tables; Chairs and Benches; Storage; Bars & Counters; Kitchen supplies; Food; Sectional dining set.

**Kitchen** (6): Cabinets set; Kitchen lslands (sic); Appliances [Refrigerators, Ranges & Cooktops, Ventilation, Integrated cookers, Food processors, Coffee makers, Dishwashers, Other appliances, Ovens, Steamers, Microwaves, Sterilizers, Water heaters, Rice cookers, Integrated sinks]; Kitchenware & Kitchen tools [Pots & Pans, Cutlery & Cutting boards, Spice jars]; Kitchen sinks; Fixtures & Hardware [Kitchen hardware & accessories, Wall-mounted rails, Cabinet hardware, Kitchen tools].

**Bathroom** (10): Bathtubs & Showers [Shower enclosures, Bathtubs, Shower heads, Floor drains]; Sinks & Vanities [Vanities, Sinks, Faucets]; Toilets [Toilets, Bidet & Bidet sprayers, Squat toilets, Urinals]; Bathroom product [Cleaning product, Makeup, Bathroom cleaning, Bath mats, Tissue and small sundries]; Towel holders & Dryers [Towel bars, Heated towel racks, Clothes drying racks, Bathroom racks]; Accessories; Washers; Mirrorses (sic); Appliances; Steam rooms.

**Baby and kid** (4): Children's furniture; Children's bedroom furniture [Kid's beds, Bunk beds]; Baby furniture [Beds & Cribs, Junior chairs]; Toys.

**Home office** (5): Desks & Chairs [Desks, Chairs, Fixed desk set]; Storage [Shelves, Bookshelves, Bookcases, Magazine racks]; Electronics & Entertainments; Office Supplies; Sectional desk set.

**Entertainment room** (5): Electronics & Entertainment; Musical Instruments; Art supplies; Fitness equipment; Sports.

**Hallway** (4): Entry cabinets; Shoes storage; Hooks & hangers; Stools & benches.

**Outdoor** (7): Outdoor furniture; Pools; Outdoor activities; Outdoor lighting; Pergolas & Gazebos; Outdoors facilties (sic); Garage.

**Home décor** (14): Wall décor; Plants and flowers; Table décor & Decorative accessories; Mirrors; Home textiles; Room dividers; People & Animals; Home fragrance & Candles; Clothing [Clothes, Shoes, Handbags & Luggages, Jewelry, Hats / Helmets, Scarves / Gloves, Models]; Vases & Decorating bowls; Storage boxes & Organization bins; Holiday décor; 3D text [Metal letters, luminous letters, Industrial style letters, Marble letters, Single-color balloon letters, Pink and orange letters, Green plants letters, Colorful balloons letters, Animal letters, Numbers]; Others.

**Lighting** (9): Pendants & Chandeliers; Wall lights; Flush mounts; Downlights; Floor lamps; LED track lights; Table lamps; Spotlights; Outdoor lights.

**Electronics** (3): Appliances; Electronics; Switches & Outlets.

**Commercial design** (14): Office; Shopping; Dining Space; Entertainment; Exhibition; Educational; Salon; Public Transport; Wedding; Library; Game & Play Area; Medical Care; Factory; Fire Equipment [Safety protection facilities, Fire-Fighting facilities].

Limit of this harvest: level 3 was read only where the harvest script found a stable "All types" dropdown; many leaves above show no level-3 list because none was captured, not because none exists [inferred]. A harvest artefact (stale repeated lists for several bathroom, bedroom, dining leaves) was discarded.

Exterior library (V3, Coohom Architect): Architect [Door (chips: All, interior door, entrance door, sliding door, folding door, doorway&frame, garage door, courtyard door), Window, Handrail, Column, Stair, Wall lamp, Canopy, Grille, House model, Shutter & Vent, Chimney, Solar panel]; Garden & ... [Landscape fixture, Plants, Waterscape, Landscape Architecture, Pavement, Outdoor Furniture, Courtyard, Sport Facilities, People & Pets]; Transport... [Vehicle, Security Facilities, Supporting Facilities].

## 4. Gap table vs ARCHITECT AI

"Now" is read from `render_studio.rb`, `floorplan.rb` (TOOLS), `assets.rb`, `docs/PANEL_ACTIONS_*.md`, `docs/HANDOVER_COOHOM_SCREENS.md`, `procedural/drawings.rb`, `engine/architect_engine/{sheets,elevations,pdf_export,ifc_export}.py`. Not re-run in SketchUp for this report. "Local free" = can it be built here with no paid service. Priority 1 = highest.

| Feature | Coohom | ARCHITECT AI now | Gap | Local and free? | Pri |
|---|---|---|---|---|---|
| Render types | Perspective (photo), 360 walkthrough, Top view, Video, Video templates, 720 VR tour | `TYPES = photo panorama video walkthrough top tour` (render_studio.rb); backend only, panel screen not built | Backend matches; screen and video templates missing | yes (Cycles / Eevee / V-Ray) | 2 |
| Photo resolution tiers | 1K SD 1024x576, 2K HD 1920x1080, 4K UHD 3840x2160, 8K UHD 7680x4320 (24 h) | RES 720p..18K, banded Cycles | We exceed it; names and presets differ | yes | 5 |
| Panorama resolution | 2K to 32K (2K 2000x1000, 4K, 8K 8000x4000, 12K 12000x6000, 16K and 32K "24hrs") | panorama through Cycles, 2:1 | Max 18K vs 32K; no browser viewer | partly (32K RAM) | 4 |
| Aspect ratios | 16:9, 9:16, 4:3, 3:4, 1:1 | 16:9, 4:3, 1:1, 9:16, 2:1 | 3:4 missing | yes | 6 |
| Ambient light presets | Fast (New), Realistic, Equilibrium; Indoor Daytime / Nighttime / Realistic Outdoor; Ultra-Fast Daytime / Nighttime | LIGHTING day, golden_hour, dusk, night, overcast, site_sun | Fewer "recommended" preset thumbnails; no Fast/Equilibrium engine modes | yes | 4 |
| Real-time lighting editor | Light placement (area, circular, omni, spot, glow strip, IES: Fill Light 1, Spotlight 1-9, Downlight 1-2), 15-light budget, Environment (rotation 234, outdoor 6.9, ambient 2.0, tone Cold/Nature/Warm, reflection 5.0), Sunshine (colour temp 6000 K, softness, height 55), Material tab, split-screen preview | `vray_lights.rb` places lights at export; no interactive editor, no IES set | Large | partly (V-Ray / Cycles lights yes; live preview = Eevee viewport) | 3 |
| Camera settings | Orbit / Walk, 2-point, FOV 63-75 (Human..Wide), height 0-2800 mm, pitch, "Correct vertical lines", clipping 100 mm, Smart views by room, User views (Save angle Ctrl+D), WASD + Q/E | camera source current/scene/room/custom, eye 1600 mm, fov, focal, two_point (render_studio.rb) | Smart views per room exist as `room_cameras`; no Save-angle UI, no clipping, no Walk mode | yes | 3 |
| Post / beautify | Filters (No filters, Iris wind, Japanese, Movie, oil painting, Industrial wind, Clear, Warm yellow, Romantic purple, Modern grey) + Brightness, Contrast, Saturation, Hue, Level, Temperature | post: exposure, white balance, contrast, bloom, denoise | No filter presets; no saturation/hue/level | yes (ffmpeg / PIL) | 5 |
| Video: camera path | Straight / Curved (3rd point) / Vertical lens clips, Angle of view, Horizontal, Pitch, Focus lens (height 0-2800), Clipping (10-1617.8 cm), speed x0.25 / 0.5 / 1 / 1.5 / 2 + custom, per-clip and all preview, up to 30 s total | walkthrough over a path through rooms; camera path through scenes; FPS 24-60; no clip editor | Path editor UI and focus lens missing | yes | 2 |
| Video render output | Resolutions 480P (682x384), 720P, 1080P, "Ultimate 1080P" (24 hrs); tokens/coupons; kept 30 days | FPS [24,25,30,50,60], durations by scenes, to 8K | No tiered presets; ours is wider | yes | 6 |
| 720 VR tour | Light (multi-floor, fast) and Smart (smoother, no multi-floor, dimension lines + unit switch); max 50 panoramas, start point; editor: Beautify, hotspots (name, style, scene), music, expiry, password, share as Poster / QR / Link | `tour` type: up to 50 panos, 8192x4096 texture, music key (TOUR_MAX = 50) | Hotspot / filter / share editor and viewer page missing | partly (local HTML viewer yes; public hosted link no) | 3 |
| Render gallery | Gallery: all renders, Large View, Download | results folder + JSON sidecar | No gallery screen | yes | 4 |
| Cloud queue | cloud GPU, credits ("Top up") | local queue, one job at a time | n/a by design | yes (local) | 9 |
| Floor plan tools | Straight / Rect / Arc wall, External area, Door, Window, Bay, Opening, Column, Beam, Staircase, Flue, Floor opening, Partition, Bay sill, Niche, Edit, Split area | TOOLS: all except Arc wall, Floor opening, Bay sill, Niche (refused with reason); corner window not built; plus Move wall, Chamfer corner | 4 refused tools; panel screen not built; `floorplan.rb` not registered at hand-over | yes (curved walls and floor opening need engine work) | 2 |
| Import CAD / image plan | DWG (5 MB), DXF (10 MB), PDF, PNG, JPG; multi-drawing, floor matching | CAD intake (`cad_intake`, `cad_house.py`, `cad_inventory.py`) | Image/PDF plan tracing missing [inferred] | partly (vision + OCR local) | 5 |
| Space Planner (block planner to 3D) | Room blocks (see 2.2), snap, one-click Generate 3D | Plan from a written brief (planner.py, layout_solver.py) | No visual block planner | yes | 4 |
| Multi-floor | Add upper / lower / basement / copy floor; Align multi-floor units | floor_add, floor_set, stairs | Basement and copy-floor to confirm | yes | 6 |
| Catalogue size | about 1,000,000 models, 16 room groups | Local library + Cosmos / identic / Drive sources, `assets.rb` categories | Scale; licensing | no for size (licence); yes for structure | 5 |
| Catalogue structure | 16 groups, about 190 leaves (section 3), type level 3, Style and Colour filters | ROOMS 8, FURNITURE_CATS 16 (see section 7) | Many Coohom rooms and categories absent | yes | 1 |
| Image search | camera icon in model search | none [inferred] | Missing | yes (CLIP local) | 6 |
| Material library | Finishes tree 12 groups, PBR badge, 3D preview, Colour filter, Mine / Enterprise | MATERIAL_CATS 12; scanned library cloths; Architextures / AmbientCG | Group names differ (Flooring patterns, Carpet, Coating, Tile setting / Floor laying pattern, Paint Palette missing) | yes | 1 |
| Apply material | one click, Ctrl = whole surface, brush, same material, adjust seam, all external facades, texture offset / rotate / scale | `inspector.rb`: material replace, adjust (angle, offset, scale); never run in SketchUp | Material brush / same-material / seam tools missing | yes | 2 |
| Tile / floor laying patterns | Tile setting pattern (Single, Double, Multiple tiles), Floor laying pattern, Edit paving (Free / Tile paving, borders, waistline, chair rail) | none found [inferred] | Missing | yes | 3 |
| Auto skirting / crown | Modeling: Baseboard, Crown molding, Decorative carving; baseboard auto on floor change | engine details / ceilings (`details.py`, `ceilings.py`) | Library items and one-click apply to confirm | yes | 4 |
| Object properties | name, size, elevation, replace, flip, copy, hide, lock | `inspector.rb` (object record, resize, floor height, rotation, lock) | Screen not built; never run | yes | 2 |
| Resource manager | object list with lock / hide / delete | none found | Missing | yes | 5 |
| Inspiration library | 29 styles, 155 pages of designs, Personal tab | 35 built-in room presets (`presets.py`, owner images), mood boards (`room_refs.rb`) | Fewer styles; no style chips like Wabi-sabi, Hotel, Hong Kong | yes | 3 |
| Floor plan drawing sheet | templates + colour schemes, shadows, annotation set, export Image / PDF | `sheets.py` interior elevation sheets, `drawings.rb` plan + elevations + sections + LayOut A3, PDF | We exceed in sections; no template / colour-scheme picker, no auto-annotation panel | yes | 4 |
| Construction drawings | floor plan, ceiling plan, elevation, wall positioning views; hard-decoration material table; export CAD / PDF / JPG / Mix | plan at 1200, elevations, sections, dimension chains, markers, LayOut sheets, PDF; DXF [inferred from CAD export code, not verified] | Ceiling plan view, wall positioning view, material schedule sheet, Mix export to confirm | yes | 2 |
| Custom furniture drawings | separate drawing set | `furniture/schedule.py` schedule; FurniMaker | Shop drawings of custom joinery missing [inferred] | partly | 5 |
| BOQ / quotation | Enterprise quotation (DOCX, XLSX, PDF) | `boq.py`, `documents.py boq` | Check formats DOCX / XLSX | yes | 6 |
| AI Layout | one-click layout (credits) | planner / layout solver with rules | Comparable engine; no UI | yes | 4 |
| AI Image Generator | text / image to rendering image | none in panel; FurniMaker photo to SKP exists | Image generator missing | partly (needs local Stable Diffusion GPU) | 7 |
| AI Modeler | image / text to 3D model | FurniMaker (TripoSR local GPU) | Comparable | yes | 8 |
| House / exterior design | Coohom Architect: roof, slab, overhang, facade materials, garden library, exterior render scenes (Naturalistic, Japanese, Modern, Western, Natural landscape, Blank), Day / Dusk / Night, sun direction / height / brightness / temperature | `facade.py`, `roofs.py`, `site.py`; render `site_sun` | Scenes library and garden items missing | partly | 4 |
| Measure / reference line / array | Toolkit: Measure (Z), Reference line (I), Dimension, Annotation, Array | SketchUp native tools | Wrap as panel actions | yes | 7 |
| Version history | Restore historical versions | SketchUp / git only | Missing | yes (autosave copies) | 8 |
| Walk mode in 3D | W, S, A, D keys | SketchUp walk tool | Parity natively | yes | 9 |

## 5. Render: exactly what Coohom offers (for mirroring)

Source: V1, V2, V3, V5 frames and transcripts. Values are as shown on screen.

**View types (top tabs):** Perspective view | 360 walkthrough | Top view | Video | Video templates. Exterior page: Photo | Panorama | Video, with an Architectural / Interior switch (V3 7:25). Project page tabs: 360 walkthrough | Top view & Perspective view | Video | Floor plan | 720 VR tour, buttons Render roaming video, Render video templates, Enter tool (V2).

**Aspect ratios:** 16:9, 9:16, 4:3, 3:4, 1:1.

**Photo resolutions (V5 1:37):** 1K SD 1024x576; 2K HD 1920x1080; 4K UHD 3840x2160; 8K UHD 7680x4320 labelled "24hrs", counter "Left 30" (free allowance). Chain icon on 1K-4K [inferred: locked or credit-priced]. Tip from both V3 and V5: preview at 1K, final at 4K or 8K. V3 exterior also shows a 1K option and 4K / 8K final.

**360 walkthrough / panorama resolutions (V2 0:50, 1:25):** 2K 2000x1000; 3K 3000x1500; 4K 4000x2000; 8K 8000x4000; 12K 12000x6000 (Left 999); 16K (24hrs, Left 50); 32K (24hrs, Left 15). Tip: preview in 2K, final higher.

**Video resolutions (V1 3:51):** 480P 682x384 (Left 994); 720P 1280x720 (Left 198); 1080P 1920x1080 (Left 100); Ultimate 1080P "24hrs" (Left 100). Checkout dialog: video token or coupon ("Fast video rendering coupon", 480P), "saved for 30 days upon completion, download in time", buttons Previous / To render. Total camera-clip duration to stay within **30 seconds** (V1 3:23). fps: **not stated** in any source read; the dialogs shown do not list a frame rate. Do not assume a number.

**Ambient lights (all render types):** engine tabs Fast (New) | Realistic | Equilibrium (the label reads "Equilibr..."). Realistic presets: Indoor Daytime (3.1), Indoor Nighttime, Realistic Outdoor; Fast presets: Ultra-Fast Daytime, Ultra-Fast Nighttime. Under presets: Brightness settings, Effect settings. Then **Custom lighting | Real-time lighting (Beta)**, "+ Add to Customize". Then Environment (public library, "select a suitable environment", Generate).

**Real-time light editor (V5 2:57, 3:28):** title "Real-time lights - <name> 17/15"; left tabs Light, Environment, Material. Basic lights: Rectangular area light, Circular area light, Omni light, Spotlight; Glow (strip); IES: Fill Light 1, Spotlight 1 to 9, Downlight 1 and 2 and more. Top bar: Save, Reset template, Undo, Redo, Clear, Material brush, Small window preview (split-screen on a second display). Right tabs Environment | Camera | Effect. Location parameters: horizontal rotation (dial, 234 shown), Outdoor brightness (6.9), Ambient brightness (2.0), Tone Cold | Nature | Warm, Ambient light reflection (5.0). Sunshine parameter: status switch, Colour temp slider Sunrise to Midsun to Moon (6000 K), Shadow softness (1.00), sun height (55), "apply to every room", position and angle dials. Render and Gallery buttons top right.

**Exterior render settings (V3 7:25):** Scene (Change dialog: Building type residents / public building; Scene style Naturalistic, Japanese, Modern, Western, Natural landscape, Blank; tagged presets such as "Modern Chinese Style", "House with front yard-New", courtyard houses), Scene scaling; Advanced: IndoorLights switch, Glass effect Default | Transparent | Reflected, AI Room Simulation (Beta); Ambient Light Day | Dusk | Night; Sun direction (60), Sun height (60), Brightness (25), Temperature (3440).

**Camera settings (V3 8:36, V5 1:54, V2):** Camera mode Orbit | Walk; 2-Point switch; FOV (63 exterior, 75 interior; scale Human, Standard, Wide); camera height (5468 exterior; 1100 and 1300 mm interior, range 0 to 2800 mm); pitch angle dropdown; "Correct vertical lines" checkbox; Clipping 100 mm; Recommended views. Interior: User views (Save angle, Ctrl+D) | Smart views (auto per room: Living room, The master, Children's, Bedroom, Bathroom, "Living & Dining Room"). Keys: W forward, S back, A left, D right, Q up, E down. Camera box in the viewport shows the frame.

**Video camera path (V1):** Edit Camera Path; lens types Straight (drag a line), Curved (3rd point sets curvature), Vertical (place a camera); clips listed on the left join in order; per clip: Movement direction + Reverse, Angle of View (Eye to Wide, x1, 47), Horizontal (0-360), Pitch (-90 to 90), Start / End point heights (lock icon), Focus lens with focus height (0-2800 mm, 1300 shown), Clipping (10 to 1617.8 cm, 10.0), Speed x0.25 | x0.5 | x1 | x1.5 | x2 | Customize speed. Aspect ratio dropdown, Preview the clip, Preview All, Undo / Redo, How to Guide, Complete.

**720 VR tour (V2):** Light 720 VR Tour (faster, multi-floor, better browser support, Walkthrough Editor, can be edited twice) vs Smart 720 VR Tour (smoother room transitions, no multi-floor, dimension lines with unit switch). Select up to 50 panoramas, set a start point, Generate. Editor: Beautify (filters + Brightness, Contrast, Saturation, Hue, Level, Temperature), Hotspots (move, edit name / style / linked scene, New Hotspot), Music Settings, share (long-term or temporary, Set Expiration Time, panorama encryption password, title and description, Poster | QR code | Link), Save, Preview, Compare.

**Output handling:** result goes to Gallery (top right) with Large View and Download; V5 4:42. Free plan: watermark "COOHOM BASIC - Free Version"; paid-only items include Pro, Elite, Enterprise, Top up credits.

## 6. Tutorial-by-tutorial log

Features and values below were seen on screen. Items not in the account walkthrough are marked **NEW**.

### V1 Generate Roaming Videos (2026-09-04, 4:46)
- 0:21 Render Settings in the left sidebar. 0:29 Video tab, Edit Camera Path. 0:35 frame: Straight Lens / Curved Lens / Vertical Lens, hint "Create a lens on the upper left corner to start making a video"; Aspect Ratio 16:9; Preview the clip 00:00.00/00:00.00. **NEW** the whole path editor.
- 1:40 frame: Straight Lens clip 00:32.54, Camera lens: Movement Direction, Reverse; Angle of View (Eye..Wide, 47); Horizontal 0; Pitch 0; Start / End Point settings. 2:36 frame: Focus height 1300 mm, horizontal angle 269, pitch -3; Clipping Distance 10.0 cm (range to 1617.8); Speed x0.25 x0.5 x1 x1.5 x2, Customize Speed 150.
- 3:51 frame: Images/Videos panel with Aspect ratios and 480P / 720P / 1080P / Ultimate 1080P, Ambient lights Fast / Realistic / Equilibrium, Custom lighting / Real-time lighting (Beta), Brightness settings, Effect settings, Render video button. 4:04 frame: Checkout (token and coupon, 30-day storage).

### V2 Create Interactive 720 VR Tour (2026-09-01, 6:41)
- 0:50 frame: 360 resolutions list 2K to 32K; Fast presets; Camera properties (0, 1300 mm, 2800 mm); User views / Smart views with Living room, The master, Children's, Bedroom, Bathroom; bottom bar "Real-time rendering", "Generate", "Preview". **NEW** 360 resolutions.
- 2:20 frame: project page with 720 VR tour tab, Light / Smart toggle, "Generate Light 720 VR Tour". **NEW**.
- 4:03 frame: Walkthrough Editor, Filter (new) tile list and Adjust the parameters (Brightness 0.00, Contrast, Saturation, Hue, Level, Temperature). 5:37 frame: share, Poster | QR code | Link, panorama encryption off, long-term / temporary tabs. **NEW**.

### V3 Design a Full House in 10 Minutes (2026-06-27, 9:37; chapters 0:20 Floor plan, 2:07 Exterior, 5:07 Garden, 7:13 Render)
- 0:23 New project, open "new house project". 0:47 frame: Space planner palette and Generate 3D plan. **NEW**.
- 1:15 floor add menu (add floor, add basement, copy from floor 1). 1:58 frame: exterior build tools (Roof, Slab, Window, Ceiling, Overhang, Beam, Opening), 1F / 2F at 3000 mm, "To 2D", "terrain". **NEW**.
- 2:40 frame: Material tab, exterior groups, brick and stone swatches, Apply to other External facades All / Same material / Cancel, Select / Same material / Material brush / Adjust seam. 4:32 frame: Library > Architect > Door with sliding / garage door chips, swap sign, properties: Elevation, Size. 7:50 frame: Select scene dialog. 8:40 frame: render panel Photo | Panorama | Video. **NEW** scene dialog, glass effect, AI Room Simulation, Ambient Light Day / Dusk / Night with sun sliders.

### V4 Coohom Full Tutorial for Beginners 2026 (Toolysto, 2026-07-05, 22:28)
- 3:20 draw room rectangle: live dimension 2330 / 1230 mm. 7:35 Wood material list with sub-chips (see section 3), PBR badge. 10:00 Edit paving (Free Paving / Tile Paving, Straight line, Rectangle, Measure, Guides, Wavy line, Waistline, Border Tile, Chair rail molding). **NEW**. 11:40 catalogue search "rug", "Create your AI model", Style and Colour filters, "Hold Alt to place objects sequentially". 17:20 wall opacity dot to hide walls. 19:15 Render studio: camera box, FOV slider, camera height ("chest height"), warm daylight template, sunlight direction dial, Gallery. 20:15 frame: Render settings with scene thumbnails, "Old version" link, Lighting daytime / Night, "Live render (Beta)" switch.

### V5 Get High-Quality Renders (2026-01-14, 5:14)
- 1:37 frame: photo resolutions 1K SD 1024x576 to 8K UHD 7680x4320. 2:10 frame: Camera properties with 1100 mm, "Correct vertical lines", FOV 75 Human / Standard / Wide, Clipping 100 mm, Smart views "Living & Dining Room". 3:38 frame: Real-time light editor (details in section 5). **NEW** the light list and the sunshine parameters.

## 7. Missing furniture rooms and categories vs `assets.rb`

`ROOMS = living bedroom kitchen dining bathroom study outdoor any`. `FURNITURE_CATS = sofa, chair, bed, table, wardrobe, storage, kitchen, appliance, sanitary, plumbing fixture, light, decor, plant, rug, curtain, unsorted`. `MATERIAL_CATS = wood stone tile paint glass metal fabric laminate plaster wallpaper concrete other`. `TREATMENT_CATS = feature wall, panelling, partition, ceiling`.

**Rooms Coohom has that ROOMS lacks:** Baby and kid (kids room, nursery), Entertainment room (media, music, game, gym), Hallway (foyer, entry, shoe storage), Commercial design (14 types), and separate Construction and Finishes groups. Coohom treats balcony, terrace, garage, porch, cloak-room (walk-in wardrobe), aisle and staircase as plan blocks (Space Planner), not catalogue rooms. [inferred for the Indian brief] we additionally need: pooja / mandir, utility or wash area (Coohom has Washers under Bathroom), store room, servant room, drawing room, guest room, home theatre.

**Furniture / object categories Coohom has that FURNITURE_CATS lacks (as first-class categories):**
- Living: Screens, Fireplaces, Electronics (TV, audio), Sectional sofa set, Sectional TV stand set, Partition cabinets, Wine cabinets, Display cabinets, Ottomans and stools, Recliners, Booth seating, Bean bags, Chaise lounges, Sofa beds.
- Bedroom: Bed benches, Mattresses, Dressing tables and stools, Mirrors, Sectional bedroom set, Sectional dressing table set.
- Dining: Bars and Counters, Kitchen supplies, Food, Sectional dining set.
- Kitchen: Cabinets set, Kitchen islands, Kitchenware (pots, pans, cutlery, spice jars), Kitchen sinks as own group, Fixtures and Hardware, 15 appliance types (refrigerators, ranges and cooktops, ventilation, integrated cookers, food processors, coffee makers, dishwashers, ovens, steamers, microwaves, sterilizers, water heaters, rice cookers, integrated sinks).
- Bathroom: Bathtubs and Showers, Sinks and Vanities, Toilets (incl. bidet, squat, urinal), Bathroom product (mats, cleaning), Towel holders and Dryers, Accessories, Washers, Mirrors, Steam rooms.
- Baby and kid: Children's furniture, Kid's and bunk beds, Baby furniture (beds and cribs, junior chairs), Toys.
- Home office: Desks and Chairs, Bookshelves and Bookcases, Magazine racks, Office Supplies, Sectional desk set.
- Entertainment: Musical Instruments, Art supplies, Fitness equipment, Sports.
- Hallway: Entry cabinets, Shoes storage, Hooks and hangers, Stools and benches.
- Outdoor: Outdoor furniture, Pools, Outdoor activities, Outdoor lighting, Pergolas and Gazebos, Garage.
- Decor: Wall decor, Table decor and accessories, Home textiles, Room dividers, People and Animals, Home fragrance and Candles, Clothing, Vases and bowls, Storage boxes, Holiday decor, 3D text.
- Lighting split: Pendants and Chandeliers, Wall lights, Flush mounts, Downlights, Floor lamps, LED track lights, Table lamps, Spotlights, Outdoor lights (ours: one `light` category).
- Electronics: Appliances, Electronics, Switches and Outlets.
- Construction items as library objects: Doors (6 types), Windows (6 types), Feature walls, Stairs, Decorative ceilings (suspended, parametric, paneling), Platforms, Dividers, Railings, Columns and Beams, Modeling (baseboard, crown molding, carving), Roofs, Building, Exterior.

**Material categories Coohom has that MATERIAL_CATS lacks:** Paint Palette (as palette, ours `paint`), Flooring (parquet, laminated, wooden, chevron, straight, wood plastic, herringbone, cork), Carpet, Coating, Tile setting pattern, Floor laying pattern, Tiles sub-types (marble tiles, ceramic, mid century, antique, glazed, polished, mosaic, hexagonal, sintered slab, microcrystalline), Stone sub-types (marble, terrazzo, granite, artificial, cultured), Wallpaper sub-types (wall cloth, murals, integrated wallboard), Wood sub-types (log, veneer, bamboo, grain, pure colour, painted, highlight, matte, mixed oil grain), exterior groups (Roof, Pavement, Emissive). Ours has `glass`, `metal`, `fabric`, `plaster`, `laminate` which Coohom does not list as groups.

**Treatments:** TREATMENT_CATS (feature wall, panelling, partition, ceiling) vs Coohom Feature walls (paneling, accent walls), Decorative ceilings (suspended, parametric, paneling), Platforms, Dividers, Modeling (baseboard, crown molding, decorative carving). Missing: platform / podium, divider, parametric ceiling, baseboard and crown molding as treatments, carving.

**KEYWORDS gaps:** no patterns for fireplace, screen, ottoman handled (yes), bar counter / bar stool, mattress, dressing / vanity stool, bookcase handled, bench handled, kid / cot / crib / toy, treadmill / gym / piano / guitar, shoe rack handled, hook / hanger, coat rack, pool, pergola, gazebo, vehicle, switch / socket, towel warmer, bathtub handled, squat toilet, urinal handled, steamer, oven handled, dishwasher handled, blender / kettle / toaster / coffee, pots / pans / cutlery, food, clothing / shoes / bag, balloon / letter. [inferred from reading the regex list; not run]

## 8. Prioritised build list (top 25)

Priority order = value to the owner's workflow (photo-matched rooms, plans, drawings, render) and effort. All local and free unless noted.

1. **Catalogue vocabulary mirror.** Extend `ROOMS` with kids, entertainment, hallway, pooja, utility, balcony, terrace, commercial; extend `FURNITURE_CATS` with the leaf names of section 3 (store the Coohom tree as `catalog_tree.json`, level 1 / 2 / 3). Spec: JSON tree + `Assets.tree` action + panel filter chips; migration maps old cats to new.
2. **Keyword table v2.** Add the missing KEYWORDS (section 7) with room and category so owner files sort right; unit test each pattern.
3. **Materials tree mirror.** Add Flooring (8 patterns), Carpet, Coating, Tile setting pattern, Floor laying pattern, Tiles / Stone / Wallpaper / Wood sub-types and PBR flag to `MATERIAL_CATS` and the material browser; "3D preview" toggle = render thumb on a sphere / plane (ThumbRender exists).
4. **Render screen.** Panel page that drives `render_studio.rb`: tabs Perspective | 360 | Top | Video | Templates; aspect row (add 3:4); resolution tiers named 1K SD / 2K HD / 4K UHD / 8K UHD and 2K-32K for panorama; ambient presets; Gallery list from the result folder.
5. **Video camera-path editor.** Straight / Curved / Vertical lens clips on the plan, per-clip AOV, horizontal, pitch, start/end heights, focus lens, clipping, speed (x0.25 to x2 + custom), preview clip / all, 30 s guide. Backend: extend `camera_path` over scenes to clip list.
6. **Real-time light editor (v1).** Light list (rect area, circular area, omni, spot, glow strip, IES set Downlight 1-2 / Spotlight 1-9 / Fill) with budget counter; environment (rotation, outdoor / ambient brightness, tone cold / nature / warm, reflection); sun (colour temp, softness, height); live preview in Eevee viewport; save as named lighting project; builds on `vray_lights.rb`.
7. **Smart views and Save angle.** One camera per room from `room_cameras`, grouped by room; Save angle (Ctrl+D) writes a SketchUp scene; add clipping and "correct vertical lines" (two_point exists).
8. **720 VR tour viewer.** Local HTML viewer (Pannellum-style, MIT) with hotspots (name, style, linked scene), filter and parameter sliders, music, poster / QR / link export, expiry date and password; no hosting.
9. **Floor plan screen** for the existing `plan_tools` (register `floorplan.rb`, then panel groups Draw room / Doors and windows / Add structures with the Coohom names and shortcuts B, F, H).
10. **Close the 4 refused plan tools:** arc wall, floor opening (double height), niche, corner window. Engine changes in `plan_edit.py` and `openings.py`.
11. **Space Planner.** Drag blocks (palette in 2.2) with snapping, dimension labels, then "Generate 3D plan" = engine plan from rectangles (`rect_plan.py`, `layout_solver.py`).
12. **Image / PDF plan tracing** (PNG, JPG, PDF to walls, doors, windows) with the local vision module; show the trace over the canvas for confirmation.
13. **Drawings screen.** Three tiles: Construction, Floor plan, Custom furniture. Floor plan sheet: templates with colour schemes, wall and furniture shadow toggles, shadow direction, background, text / picture boxes, Auto-annotation, Dimension, Attribute, Leader, Symbol, Clear, size / scale; export PNG and PDF.
14. **Construction drawing set.** Add ceiling plan view, wall positioning view and a hard-decoration material schedule sheet to `drawings.rb`; export DXF, PDF, JPG and "Mix" (all three).
15. **Custom furniture shop drawings.** Plan, front, side, section and cut list for FurniMaker and joinery items, from `furniture/schedule.py`.
16. **Material tools.** Material brush (M), same-material select, adjust seam, apply-to-whole-surface modifier, apply to all external facades; texture offset / rotation / scale already in `inspector.rb`; run its SketchUp test.
17. **Tile / floor laying patterns and Edit paving.** Pattern generator (single / double / multiple tile, herringbone, chevron, straight), borders and waistline, chair-rail and baseboard trims placed from room perimeter.
18. **Object properties and Resource manager screens** on `inspector.rb`: name, size, elevation, rotation, replace (G), flip, lock, hide; scene list with lock / hide / delete.
19. **Inspiration library v2.** Add the 29 style chips (Wabi-sabi, Hotel, Hong Kong, Cream-colored, Light luxury, Mix-and-Match, New classics, European retro ...), Space filter, paging, Personal tab; map the 35 built-in presets to them.
20. **Post filters.** Ten look presets (No filter, Japanese, Movie, Oil painting, Industrial, Clear, Warm yellow, Romantic purple, Modern grey, Iris wind) plus Brightness, Contrast, Saturation, Hue, Level, Temperature sliders via ffmpeg / PIL on any render.
21. **Exterior scenes and garden library.** Building type and scene style filters (Naturalistic, Japanese, Modern, Western, Natural landscape, Blank), Day / Dusk / Night with sun sliders, lawn / tree / pavement items; links to `facade.py`, `roofs.py`, `site.py`.
22. **Model search by image and style / colour filters** (CLIP local; Style per category, Colour families already in `COLOURS`).
23. **Door / window swap.** One-click replace of a door or window with a recommended alternative of the same opening (same size), using `UNIVERSAL_DOOR_WINDOW_SYSTEM.md`.
24. **Version history.** Autosaved `.skp` snapshots with "Restore historical version" list (save on each build; keep last N).
25. **AI image generator (optional).** Text / photo to concept image through a local Stable Diffusion install on the owner's GPU; keep off by default. AI layout and AI modeler already covered by planner and FurniMaker.

## 9. Not verified / left for the next pass

- Any design opened inside Coohom: the BASIC plan blocked opening a saved project. Properties panel, material-replacement editor internals, Kitchen & Bath, Closet, Custom modeling and the three Drawings generators were not opened (empty project; drawings could create content).
- Level-3 type lists for many catalogue leaves; full count of items per category; colour and style filter value lists per category (only "Modern, Industrial, Farmhouse" seen for one).
- Video frame rate, durations per tier, and credit prices: not stated in any source read.
- Free versus paid status of each resolution: only inferred from the chain icon.
- Section drawings: no source says Coohom generates them.
- Help-centre pages marked [search] were read as search snippets only.
