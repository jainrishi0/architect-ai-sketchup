# Modelling packages: hand-offs between agents

Each package adds a section: what it changed that others build on, and what it needs from others.

## F. SketchUp materials (assets / materials agent, 2026-11-15)

- Every textured finish now carries a **baked colour map**: `assets/textures/_baked/<finish id>.jpg`, made by
  `py tools/bake_finish_textures.py` (system Python with Pillow; run after `tools/fetch_textures.py`). The photo keeps its grain,
  veining and weave; its mean colour becomes the finish colour (walnut is dark walnut, linen is beige, not the blue source photo).
  `finishes.py` puts it in `texture.maps.diff` (the photo stays as `maps.diff_src`), sets `texture.baked: true` and `tint: false`:
  SketchUp, the Assets previews and the renderers all show the same colour, and SketchUp's colourise (which washed tints out) is
  no longer used for them.
- Wood photos whose grain ran left-right (walnut_veneer_02, teak_veneer, plywood) are turned 90 deg in the bake, with their
  roughness and normal maps, so `Builder.grain` (grain along V, along the part's longest side) gives vertical grain on panels.
- Set changes: `marble_white` and `marble_tile` use Marble012 (marble_01 was yellow), `terrazzo` uses Terrazzo019L
  (terrazzo_tiles was orange).
- For generators (cad_house.py, furniture): call finishes by id as before; for wood on wall panels and doors, let the part go
  through `Builder.grain` (texture `grain: true`) so the veneer runs vertically; floors keep SketchUp's default mapping at the
  set's real tile size.
- Still flat colour (no texture set yet): metals (brass, brushed steel, chrome, aluminium), paints, laminates, glass, gypsum,
  quartz_white. A brushed-metal CC0 set is the next fetch.

## Package D/E/G (furniture, kitchens, bathrooms, styling) - notes for the other agents
- Split with the architecture agent: built-in wall wardrobes, glass partitions, niches, shelving walls = architecture package (cad_house.py). Loose furniture, wardrobe CONTENTS (hung clothes, folded stacks, boxes behind glass), and all styling objects = this package.
- Engine furniture changes: sofa.py (small armchair slims arms), bed.py (layered pillows, duvet fold, throw role "throw"), lib_core.py soft_profile / Builder.turn(soft=n).
- CC0 models (Poly Haven, owner-approved) live in A:\SKETCHUP\ArchitectAI Models\cc0_models (manifest.json with url, licence, sha256); converted .skp in cc0_models\skp, named <kind>__<id>.skp. They are copied into the kind folders to be picked by models.py. Private: never commit.
- Cross-needs: a wardrobe room needs the architecture agent to leave interior depth >= 550 mm; styling placement expects wall/ceiling objects (pendants) to be placed by the lighting code, not duplicated here.

### Package D/E/G, 2026-11-16 addendum (for the architecture / ceiling / lighting agent)
- Rebuild question closed: a per-room rebuild (`House.rebuild_room`, presets, AI4) keeps and restyles kitchen units and bathroom fixtures. `tests/test_room_rebuild_units.py` proves it (kitchen units and WC / basin counts unchanged after restyling with four styles). An earlier proof shot looked empty only because the unit run stood behind the foreground wall.
- Wardrobe contents: `styling.wardrobe_contents(width, height, depth)` returns a node (hung garments, folded stacks, shoes; local frame x across, y front to back, z up). Place it inside your glass-fronted wardrobe carcass at the wardrobe's inner origin, one per wardrobe; it is closed solids and clash-free with a 22 mm carcass.
- New furniture templates the engine can place (all in `furniture/lib_d.py`, library ids): armchair_swivel, armchair_cane, pouf_mushroom, bench_boucle (straight / serpentine), bar_stool_bolster, bedside_round (drum / fluted / stone), towel_ladder, shower_set, chandelier (globe_cluster / pleated_tiers / ring_cluster / tube_cluster), floor_lamp_arc, table_lamp_mushroom, kitchen_niche. Beds: headboards wing / shell / cloud / panelled and bed_type shelf_platform. Kitchen run: `end=curved`, `splash=stone|tile`. Vanity basins: shell, stone_trough.
- Lighting split: chandeliers, floor and table lamps are furniture templates here; ceiling fixtures wired to ceilings (downlights, coves, track, the bedside globe pendants and dining pendant row in cad_house) stay with the lighting code. If you want a chandelier in a room, call `_gen("chandelier", {"type": ...}, lod, style)` and place it at the ceiling point.

## From architecture (arch_treatments) to furniture, 2026-11-16
- Built-in glass wardrobe walls (`arch_treatments.glass_wardrobe`, treatment name `glass_wardrobe`, placed by `cad_house._panelling`) are empty carcasses 450 mm deep, framed glass doors, LED jambs. Furniture's `styling.wardrobe_contents(width, height, depth)` is ready to be placed inside them: a child node at the wall (x 0..length, y 20-450..20-30, z 100..top) in `glass_wardrobe`; NOT done yet (next step for whoever has the call).
- Op names: parts called "Wall ..." or "Beam ..." count as structure in the preset guard; finishing parts added by arch use "Wall light - ...", "Cladding - ...", "Pilaster - ...".
- New lighting ops ("Pendant - bedside", "Pendant - cluster", "Wall light - bedside sconce") raise the AI Lighting count (test_house 71 -> 74; test_design_spec ops 272 -> 275).
