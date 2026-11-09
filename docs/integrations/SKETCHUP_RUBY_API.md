# SketchUp Ruby API: how ARCHITECT AI uses it

Target: SketchUp 2026 (26.1.189), Ruby 3.2.2p53.

| Concern | API used | Where |
|---------|----------|-------|
| Undo-safe changes | `Model#start_operation` / `commit_operation` / `abort_operation`, via `Builder.operation` (abort on error) | `builder.rb` |
| Structure | `Entities#add_group`, `ComponentDefinitions#add`, `Entities#add_instance`, `make_unique` | `builder.rb`, `motion.rb` |
| Tags | `Layers#add`, tag folders | `builder.rb` |
| Attributes | `set_attribute` / `get_attribute`: `architect_ai` dictionary, `ladb_opencutlist`, motion records | everywhere |
| Materials | `Materials#add`, `texture=`, SketchUp 2025+ PBR (`roughness_texture`, `normal_texture`, `metallic_factor`) | `builder.rb` |
| Views | `Camera`, `View#write_image`, `Pages#add`, section planes | `selftest.rb`, `package.rb`, `house.rb` |
| Import / export | `Model#import` (DWG / DXF), `Model#export` (OBJ) | `actions.rb`, `render_export.rb` |
| UI | `UI::HtmlDialog`, menus, toolbar, context menu, `UI.start_timer` | `panel.rb`, `main.rb`, `motion.rb`, `mcp.rb` |
| Images | `Sketchup::ImageRep` (pixel sampling) | `house.rb`, `package.rb` |

**Not yet used:**
- `Entities#add_dimension_linear` and `add_text`: dimensions and annotations (DR1);
- the LayOut API (`Layout::Document`) for sheets (DR2);
- observers: model change tracking for the validation engine;
- `Sketchup::Tool` for interactive placement.
