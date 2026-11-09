# Renderer capability matrix (2026-11-09)

| Renderer | Installed | Official SketchUp integration | Automation API we can call | Status here |
|----------|-----------|-------------------------------|----------------------------|-------------|
| Blender Cycles (own pipeline) | yes, 5.2.3 | none needed: we export OBJ + PBR + cameras | yes (headless Blender Python) | **integrated**: physical sky / CC0 HDRI, portals, model lights, OptiX GPU, image checks |
| V-Ray **for Blender** | yes, 7.40 | n/a: Blender add-on | Blender Python | not used yet. It could render our export, but needs a Chaos licence |
| V-Ray for SketchUp | **no** | vendor plugin | not verified (vendor docs not machine-readable at fetch time) | cannot be tested |
| Enscape | **no** | vendor plugin | not verified | cannot be tested |
| D5 Render | **no** | LiveSync plugin (studied earlier) | none public found | D5-readiness check (PBR, real-size textures, scenes): passes |
| Twinmotion | **no** | Datasmith / Direct Link | not verified | cannot be tested |
| Lumion | **no** | LiveSync | not verified | cannot be tested |
| Thea | **no** | vendor plugin | not verified (site unreachable) | cannot be tested |

**Rule:** ARCHITECT AI never claims to control a renderer that only offers manual interaction. For an uninstalled renderer, the D5 readiness of materials, scenes and tags is the most we can prepare and test.
