# Rendering and material pipeline (design, not implemented)

## 1. Current state
- **Materials:** 49 flat-colour finishes (`furniture/finishes.py`); `Builder.material` sets colour and alpha only. No
  textures, UVs, PBR maps or texture scale.
- **"Renders":** viewport `write_image` captures with the default style. No sun, shadows or lights; review cameras only.
- **Lighting:** fitting geometry with emitter faces, but no light objects for any renderer.

## 2. Material system
**Material record:**
- `id`, `name`, `category`;
- `base_color`, or a texture with physical size (mm per tile);
- `roughness`, `metallic`, `normal` / `bump` map, `transparency` / `ior` for glass;
- `source` + `licence` + `attribution`;
- `exact` / `approximation` flag.

**SketchUp 2025+ native PBR:**
- `Sketchup::Material` has a "PBR Metallic Roughness Workflow" section (metallic factor / texture, AO texture, normal
  enable flags) added in 2025.0 / 2025.0.2.
- **To verify against the 2026 reference:** the exact setter names, especially for normal maps. Use them where
  present, and fall back to colour + texture otherwise.

**UV mapping:** set per face from the part's local axes.
- Wood grain runs along the part's long axis, using the grain direction we already know.
- Stone and tiles are placed in world scale.
- Fabric is mapped box-style on cushions.
- Implemented with `Face#position_material` (native).

**Texture sources:** none downloaded without your approval.

| Source | Licence | Note |
|--------|---------|------|
| Poly Haven | CC0 (confirmed on its FAQ) | |
| ambientCG | reported CC0 by third parties | verify on its own page |
| Procedurally generated textures (wood, terrazzo, fabric weave) | ours | generated locally with NumPy-free code or with Pillow, **if you approve Pillow** |

**Per-surface assignment:** every part already has its own material. D1 added face finishes (paint and flooring on
one face). The pipeline extends this to "material per role per face" where needed (e.g. edge band vs board face).

## 3. Presentation pipeline
1. **Presentation cameras.**
   - Named scenes: eye level 1.2–1.6 m; two-point perspective (camera target at eye height, or vertical correction);
     50–35 mm equivalent FOV; curated per room type (bed wall, window wall, entrance view, detail views).
   - Plan, RCP and elevation scenes come from the drawings module.
2. **Viewport preview style:** no profile edges, shadows on, sun set for the location and date, background colour.
   Always labelled "viewport preview".
3. **Renderer adapters.** Each adapter converts our materials, light-fitting emitters and cameras into that renderer's
   objects.
   - Photometric values are never invented: lights default to "to be specified", with an explicit preview intensity
     labelled as such.
   - A real render is claimed only after a test render passes the visual gate.

## 4. Renderer options (researched 2026-11-05; nothing installed)
| Renderer | SketchUp 2026 | Cost | Integration route | Verification status |
|----------|---------------|------|-------------------|---------------------|
| **Blender Cycles** | via glTF / GLB export (reported native in modern SketchUp, menu to verify) or our own exporter | free, open source | engine writes the glTF + a Blender Python script (lights, cameras, materials) and renders headless on the RTX 3080 Ti | best fully automatable free path; needs your approval to install Blender (~400 MB) |
| **D5 Render** | LiveSync lists SketchUp 2020.1–2026 (official site) | free tier; limits (watermark / resolution) reported inconsistently | D5 LiveSync plugin (user-installed) | to verify: free-tier limits, any scripting API (none found) |
| **Twinmotion** | Datasmith exporter 5.6.1 lists SketchUp 2026 | free under a revenue threshold per a 2023 notice; current terms to verify | Datasmith export | no automation API found for SketchUp |
| **V-Ray** | Chaos page not found in this search; a reseller claims support only up to SketchUp 2025 | paid (Solo ~US$540 / yr per a 2026 blog; verify) | V-Ray has a Ruby-accessible scene API for SketchUp (to verify for 2026) | optional for users who own it |
| **Enscape** | third-party 2026 guide says SketchUp 2024–2026 are supported | paid (~US$575+/yr, sources conflict) | no public API found | optional, manual |

**Recommendation:**
- Make **Blender Cycles the reference renderer** (free, scriptable, GPU). It needs your approval to install.
- Keep **D5 / Twinmotion as optional user tools**, with export guidance.
- Treat **V-Ray / Enscape as "works if you own it"**, never required.

## 5. Acceptance
For every material category:
- a material preview sphere / swatch render;
- a scale check (a 600 × 600 tile reads as 600 × 600);
- grain direction correct;
- glass transparent with reflection (renderer);
- emitters produce light only in the renderer, not in the viewport.

The visual gate (QUALITY_ACCEPTANCE_CRITERIA.md) applies.

Sources:
- [Sketchup::Material (PBR section)](https://ruby.sketchup.com/Sketchup/Material.html)
- [SketchUp 2025.0 release notes](https://prod-aws-help.sketchup.com/release-notes/sketchup-desktop-20250)
- [SketchUp 2025.0.2](https://prod-aws-help.sketchup.com/node/3898)
- [Poly Haven FAQ](https://docs.polyhaven.com/en/faq)
- [Free PBR textures guide (ambientCG)](https://app.cinevva.com/guides/free-textures-hdris-materials)
- [D5 for SketchUp](https://www.d5render.com/?p=1234)
- [D5 forum, SketchUp 2026 LiveSync](https://forum.d5render.com/t/sketchup-2026-livesync-update/64538)
- [Datasmith 5.6.1 plugins](https://forums.unrealengine.com/t/datasmith-5-6-1-plugins-are-now-live/2676599)
- [Twinmotion becomes free (2023)](https://forums.sketchup.com/t/twinmotion-becomes-free-once-more/269808)
- [V-Ray pricing 2026 (blog)](https://www.myarchitectai.com/blog/vray-pricing)
- [Enscape pricing 2026 (blog)](https://www.renderahouse.com/blog/enscape-pricing)
- [SketchUp to render (glTF)](https://www.renderahouse.com/blog/sketchup-to-render)
