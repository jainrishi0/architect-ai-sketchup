# SketchUp 2026 API and plugin ecosystem (research, 2026-11-05; nothing installed)

Verification legend:
- **V**: confirmed on the vendor's or official page;
- **R**: reported by a third party or a forum, so verify before relying on it;
- **?**: not found.

Prices are indicative and must be checked with the vendor.

## 1. Native SketchUp 2026 capabilities we rely on (Ruby API)
| Need | Native API | Status |
|------|-----------|--------|
| Geometry, components, reuse | `Entities`, `ComponentDefinition` / `Instance`, `Geom::PolygonMesh`, `add_faces_from_mesh` | V (in use) |
| One-step undo | `Model#start_operation` / `commit_operation` | V (in use) |
| Motion | `Group` / `ComponentInstance#transformation=` (2026: a non-invertible transform raises `ArgumentError`) | V |
| Animation | `Sketchup::Animation` interface via `View#animation=`, `nextFrame` | V |
| Interaction | `UI.add_context_menu_handler`, Ruby `Tool` classes, `UI::HtmlDialog` (2026.1 adds `#hide`) | V |
| Scenes and tag visibility | `Pages`; in 2026 `Pages#add` auto-renames duplicates and scene operations are undoable | V / R |
| Section planes | `Entities#add_section_plane`, active section plane accessors (2026) | V / R |
| PBR materials | `Sketchup::Material` PBR metallic-roughness section (2025.0+) | V (exact normal-map setter name to verify) |
| IFC export | unified IFC exporter with options (2026) | R |
| glTF / USD | glTF export reported native; USD import / export reported in a forum | R (test before use) |
| Dynamic Components | `dynamic_attributes` + the Interact tool; no documented Ruby call to fire `onClick` | R (forum) |

## 2. Third-party extensions
| Name | Developer | Purpose | Licence / price | SU 2026 | Windows | Automation from our code | Class |
|------|-----------|---------|-----------------|---------|---------|--------------------------|-------|
| Profile Builder 4 | Mind.Sight.Studios | parametric profile / assembly paths | commercial; ~US$119 (reseller, R) | V (vendor says all plugins are SU2026-compatible) | V | none documented (?) | optional user tool; **our** profile extrusion covers the need |
| Medeek Wall / Truss / Foundation | Medeek Design | parametric framed walls, trusses, foundations (US timber framing focus) | subscription; Truss ~US$50/yr (V, 2025 docs) | Wall: V (SketchUcation listing) | V | ? | research-only (US light-frame methods do not match Indian RCC / masonry) |
| Fredo6 RoundCorner, Curviloft, FredoCorner | Fredo6 | fillets, lofts, corners | paid since 2022, 30-day trial; needs LibFredo6 + the SketchUcation licence tool | R | V | ? | optional user tool; **we** add bevels in the engine (V4) |
| Artisan 2 | Dale Martens | subdivision / organic modelling | subscription ~£75 / yr (reseller, R) | ? | V | ? | research-only (upholstery shapes) |
| Solid Inspector² | ThomThom | find and fix non-solid geometry | free (historically; R), GitHub source | ? | V | ? | optional user tool; our own solid gate already exists |
| Skalp | Skalp | live section fills and hatches | commercial ~US$79 (R) | ? | V | ? | optional user tool for drawings |
| OpenCutList | L'Air du Bois (Boris Beaulant) | cut lists, nesting, labels | open source, free (R; licence file to check) | ? | V | ? | optional user tool; **our** cutting list stays authoritative |
| Eneroth extensions | Christina Eneroth (now on the SketchUp extensibility team) | many small tools | mixed free / paid (R) | ? | V | ? | research-only |
| Skatter | Lindalë | scattering (plants, rocks) | commercial (2016: €99; current ?) | ? | V | ? | optional user tool |
| Transmutr | Lindalë | asset conversion / optimisation | commercial (Artist vs Studio licence) | outputs SU8 files (V vendor) | V | ? | research-only |
| V-Ray | Chaos | photoreal rendering | paid subscription (R) | R (conflicting) | V | V-Ray SketchUp scene API (to verify) | optional renderer adapter |
| Enscape | Chaos | real-time rendering | paid subscription (R) | R | V | none found | optional, manual |
| D5 Render + LiveSync | D5 | real-time rendering | free tier + Pro (terms R) | V (2020.1–2026) | V | none found | optional user tool |
| Twinmotion + Datasmith | Epic Games | real-time rendering | free under revenue threshold (2023, R) | V (Datasmith 5.6.1) | V | none found | optional user tool |
| SimLab glTF exporter | SimLab | glTF / GLB export | commercial | V (vendor: SU 8–2026) | V | ? | unnecessary if native glTF export is confirmed |

**Policy:**
- ARCHITECT AI depends on **no** third-party extension.
- It implements its own profiles, bevels, cut lists, solids gate and drawings.
- The ecosystem is "works alongside", never "requires".
- No cracked or redistributed commercial software, ever.

Sources:
- [Ruby API release notes](https://ruby.sketchup.com/file.ReleaseNotes.html)
- [SketchUp 2026.0 (Digital Production)](https://digitalproduction.com/2025/10/10/sketchup-2026-0/)
- [Sketchup::Material](https://ruby.sketchup.com/Sketchup/Material.html)
- [Sketchup::Animation](https://ruby.sketchup.com/Sketchup/Animation.html)
- [DC onClick from Ruby (SketchUcation)](https://community.sketchucation.com/topic/121571/ruby-to-trigger-dc-onclick-function)
- [Animating a door in SketchUp (forum)](https://forums.sketchup.com/t/animating-a-door-opening-smoothly-not-possible-in-sketchup/15282)
- [Profile Builder supported versions](https://support.mindsightstudios.com/hc/en-us/articles/360017712353-Profile-Builder-supported-SketchUp-versions)
- [Profile Builder 4 (reseller)](https://www.yotathai.com/sketchup/profile-builder-4)
- [Medeek Truss](https://design.medeek.com/resources/medeektrussplugin.html)
- [Medeek Wall (SketchUcation)](https://sketchucation.com/plugin/2081-medeek_wall_plugin)
- [More Fredo6 plugins becoming paid](https://forums.sketchup.com/t/more-fredo6-plugins-becoming-paid-extensions/191090)
- [Artisan 2 (reseller)](https://www.cadsoftwaredirect.com/quickview/product/quickview/id/20344/)
- [Solid Inspector (GitHub)](https://www.github.com/thomthom/solid-inspector)
- [SketchUp pricing 2026 (Skalp figure)](https://www.myarchitectai.com/blog/sketchup-pricing)
- [OpenCutList (Open Collective)](https://opencollective.com/lairdubois-opencutlist-sketchup-extension)
- [Eneroth extensions (SketchUp blog)](https://blog.sketchup.com/article/under-hood-extension-ecosystem-christina-eneroth)
- [Skatter launch](https://cgpress.org/archives/skatter-for-sketchup-is-out.html)
- [Lindalë](https://resources.ronenbekerman.com/item/lindale)
- [V-Ray pricing 2026](https://www.myarchitectai.com/blog/vray-pricing)
- [Enscape pricing 2026](https://www.renderahouse.com/blog/enscape-pricing)
- [D5 for SketchUp](https://www.d5render.com/?p=1234)
- [Datasmith 5.6.1](https://forums.unrealengine.com/t/datasmith-5-6-1-plugins-are-now-live/2676599)
- [Twinmotion free (2023)](https://forums.sketchup.com/t/twinmotion-becomes-free-once-more/269808)
- [SimLab glTF exporter](https://www.simlab-soft.com/3d-plugins/GLTF_Exporter_For_Sketchup-main.aspx)
- [USDZ in SketchUp 2026 (forum)](https://forums.sketchup.com/t/usdz-visuals-and-workflows/341307)
