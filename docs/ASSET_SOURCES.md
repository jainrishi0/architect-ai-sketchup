# External asset sources: policy (2026-11-09)

The user asked to use these sources and to download from them automatically where it suits a design. Each source is
checked for licence and safety before anything is fetched. Nothing has been downloaded or installed by this review.

| Source | What | Licence (checked 2026-11-09) | Automatic use |
|--------|------|------------------------------|---------------|
| **ambientCG** (ambientcg.com) | PBR materials, HDRIs | **CC0 1.0** for all assets, including the downloads and the previews ([licence](https://docs.ambientcg.com/license)); public API v2, no key ([API docs](https://docs.ambientcg.com/api/v2/full_json/)) | **Allowed**. Same rules as the Poly Haven textures already in use: pinned asset ids, MD5 or size checks, a size cap, CC0 recorded per file, 1K / 2K maps only. Planned as the asset-library milestone. |
| **Poly Haven HDRIs** (polyhaven.com) | lighting environments | **CC0** ([licence](https://polyhaven.com/license), [FAQ](https://polyhaven.com/faq)); the API at api.polyhaven.com has separate terms | **Allowed** for the photoreal stage (Q11). The renderer itself (Blender) still needs approval to install. |
| **WallDeco.am** | bas-relief and wall-panel models | free brand downloads through zeelproject.com, metered by daily credits and an account ([example](https://zeelproject.com/56118-monroe-b-107.html)); **no licence terms stated** | **Not automatic.** Each model needs an account and a licence check. Instead, panel generators (fluted, ribbed, relief, upholstered) are built in, extending the existing slatted panel. |
| **SketchUcation** plugin store | SketchUp extensions | per plugin; the store needs an account and its own installer | **Never automatic.** A plugin is code running inside SketchUp, so each needs the user's explicit approval (name, developer, licence, what it changes). No paid or cracked plugins. |
| **sketchup.cgtips.org** | free blocks | no terms found; a SketchUp forum user reports that it re-hosts others' models ([thread](https://forums.sketchup.com/t/illustration-question-regarding-sketchup-and-3dwarehouse/94911.md)) | **Not used.** The licence is unclear. Preferred instead: the project's own generators, then 3D Warehouse (Trimble General Model License, [terms](https://embed-3dwarehouse-classic.sketchup.com/tos/)), fetched only by the user. |

## Rules for any automatic download
1. **Licences**: CC0, or another licence explicitly allowing commercial use and redistribution in project files. The licence is recorded per file.
2. **Sources**: only from the source's official domain or API. **File types**: images (PNG, JPG, EXR), never executables or scripts.
3. **Checks**: a size cap per file (default 20 MB) and per session (default 200 MB), and a checksum recorded on first download.
4. **Storage**: a git-ignored cache folder, never committed. A model that uses an asset records the asset's source and licence.
