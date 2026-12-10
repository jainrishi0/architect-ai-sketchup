# Image to CAD (plan)
- Engine: `engine/architect_engine/image_to_cad.py` (numpy, scipy.ndimage, shapely, ezdxf; Pillow to read the image, imported
  inside the function and refused in words if missing). Steps: grey, Otsu threshold, ink as the minority, long horizontal and
  vertical runs by binary opening, thick runs unioned into wall polygons (shapely), thin runs as lines, the rest counted and
  boxed. y flipped to CAD up.
- Job `cad.from_image` in server.py; Ruby action `cad_from_image` (actions.rb PUBLIC, commander.rb catalogue); MCP list.
- Tests: engine/tests/test_image_to_cad.py (synthetic round trip, refusals, scale sources). Live: the action through the
  hidden SketchUp check is not needed (engine only); the owner's own image run is recorded in the doc.
- Docs: GAP_ANALYSIS row A, a short section in docs/PANEL_ACTIONS_DRAWINGS.md.
