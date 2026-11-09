# OpenCutList

**Identity:** `lairdubois/lairdubois-opencutlist-sketchup-extension`, GPL-3.0, release v7.1.0. The repository named in the brief, `openscopeproject/OpenCutList`, **does not exist** (GitHub API: Not Found).

**Integration:**
- **Data only.** Materials carry the `ladb_opencutlist` dictionary: `type` 1 solid wood / 2 sheet good / 5 hardware, `std_thicknesses`, `grained`, `description`.
- Values a user sets in OpenCutList are never overwritten.
- Furniture is real component definitions, so OpenCutList can list the parts.
- Verified in SketchUp: `house_opencutlist`.

**Next (E2):**
- material-specific thickness lists for plywood, MDF, HDF and particle board;
- edge-band materials (`type` 4);
- a read-back test of OpenCutList's own part list. This needs OpenCutList installed, which requires owner approval.
