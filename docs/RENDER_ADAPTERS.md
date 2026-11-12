# Renderer adapters (AI10.4)

Checked on the owner's machine on 2026-11-12. Nothing was installed, downloaded or licensed for this. Every line says how it was verified. "Not tested" means exactly that.

**What ARCHITECT AI produces for every renderer**

Real SketchUp materials:

- PBR roughness and metallic on every finish;
- colour, normal and roughness maps at real-world tile size on the 51 textured finishes, with their source and licence;
- transparency on glass;
- "LED Emitter" materials on light sources.

`materials.audit()` reports 0 gaps (`tests/test_ai10.py`).

Scenes, from the action `house_scenes`:

- the composed eye-level room views (corner shots, level camera, 55 degree field);
- one axonometric per storey, in parallel projection;
- a walkthrough: one scene per doorway, looking into the next room.

Any renderer that reads SketchUp scenes and materials gets all of this.

| Renderer | Installed version (verified) | Automation route | Licence | Status in ARCHITECT AI | Limits |
|---|---|---|---|---|---|
| **Blender / Cycles** | Blender 5.2 (`C:\Program Files\Blender Foundation\Blender 5.2`) | `render_export.rb` writes the model as OBJ plus `<base>.render.json` (PBR records, cameras). `tools/blender_cycles.py` renders it headless and adds real lights: a sun and sky, a spot under every downlight diffuser, a bulb under every lamp shade, and portal area lights at windows. LED strips are emissive. | GPL (Blender), Apache 2.0 (Cycles) | **Tested:** the Photoreal render button (P3, Q11) | Library models are not exported (CI-004). Track and wall lights are emissive geometry, not aimed lamps. |
| **Enscape** | 4.16 (installer in `A:\Software`). Plugin host DLLs for SketchUp 2024, 2025 and 2026 in `C:\Program Files\Enscape`. Loaders in `C:\ProgramData\SketchUp\SketchUp 2026\SketchUp\Plugins\enscape.rb`. | Enscape reads the open SketchUp model live: materials, scenes, lights. No public automation API was found in the install. The route is to open Enscape on the model ARCHITECT AI built and use its "AI - " scenes. | Commercial (Chaos licence) | **Not tested** from ARCHITECT AI: no API to drive, and a licence session is needed | Our "LED Emitter" materials become emissive in Enscape only if Enscape's own material settings are applied (to verify). |
| **V-Ray for SketchUp** | 7.40.00, May 27 2026 (`C:\Program Files\Chaos\V-Ray\V-Ray for SketchUp\extension\extension.json`) | A documented Ruby API ships with it: `extension\documentation\file.V-Ray for SketchUp Ruby API.html`. A future adapter could set V-Ray lights on our fittings and render our scenes from Ruby. | Commercial (Chaos licence) | **Not tested.** The adapter is not written. Its loader for SketchUp 2026 was not found in ProgramData (to verify in the Extension Manager). | Needs the owner's licence session to test. |
| **D5 Render** | Not installed | No public API (checked 2026-11-09). The official route is the D5 LiveSync plugin, which reads the SketchUp model. `RenderExport.d5_readiness` checks the materials and scenes LiveSync reads. | Commercial / free tier | Readiness check only | D5 itself is not installed. |
| **Twinmotion** | Not installed | Datasmith Direct Link for SketchUp (Epic's documented route; not checked here) | Epic licence | **Not tested** | Not installed. |

**Labelling.** Images from SketchUp (the presentation package, the review pictures, and `house_scenes`, whose result message says so) are **viewport previews**. Only the Cycles route produces photoreal renders, and its files say so. Nothing renamed or upscaled is presented as a render.

**Next adapter (needs the owner):** V-Ray, through its Ruby API. Turn each fitting into a V-Ray light (a spot for downlights, a sphere for pendants, a mesh light for LED strips) and render the "AI - " scenes. This needs a licensed V-Ray session to test.
