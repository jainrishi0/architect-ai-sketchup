# Self-expanding Design, Furniture & Material Library — architecture (permanent requirement; not implemented)

Goal: an ever-growing, organised, searchable ecosystem of furniture, materials, boards, hardware and architectural
resources, expanded automatically every day under a fixed safe-update policy — without filling the computer or
slowing SketchUp.

## 0. What "millions" honestly means
| Kind | How it scales | Stored as |
|------|---------------|-----------|
| **Recipes** (parametric generators: "straight sofa", "hinged wardrobe") | tens → hundreds, grown by development | code + JSON schema |
| **Designs** (a recipe + a named set of choices: style, construction, proportions) | thousands → hundreds of thousands, generated and curated | small JSON record + thumbnail |
| **Configurations** (any size / finish / option combination of a design) | millions+, produced on demand | never stored; computed when needed |
| **Assets** (textures, licensed models, product data) | thousands, from approved sources | content-addressed files, cached on demand |

The library statistics always show these four numbers separately, so growth is never overstated.

## 1. Storage and database
- **SQLite** (Python standard library, no service to install) with **FTS5** full-text search; millions of rows are
  routine for it. One database file, e.g. `A:\ArchitectAI\library\library.db` (A: has 563 GB free).
- Tables: `item` (id, kind, category path, name, style, dims, tags, status, source_id, licence_id, version),
  `item_version` (append-only history), `material` (properties, colour, finish, application, size, maker),
  `board` (type, grade, thicknesses, sheet sizes, properties), `hardware` (maker, model, specs, availability date),
  `source`, `licence`, `asset` (sha256, mime, bytes, path, cached_at), `favourite`, `collection`,
  `update_run` (start, end, status, counts, log path), `quarantine`.
- **Category tree** as materialised paths: `Furniture/Living/Sofas/Straight/Contemporary/Fabric` — fast prefix
  filters, any depth, every category gets the same treatment.
- **Assets** in a content-addressed store `library/assets/ab/cdef….webp` (sha256 = identity → automatic
  de-duplication, never downloads the same file twice). Thumbnails 256 px WebP (~20 KB); full textures and models
  only on demand, with an LRU cache and a size limit you set (Download & storage manager).
- **Backups:** nightly SQLite online backup (keep 14 days + monthly); asset store is append-only.
- Indexes on category path, style, kind, dims, maker; FTS over name, tags, description, maker, material.

## 2. Content sources and the safe-update policy

| Tier | Examples | Automatic? |
|------|----------|-----------|
| A. Local procedural generation | new designs from recipes × styles × constructions, validated geometry | **Yes, daily**, no network |
| B. Allow-listed free sources with an API and per-asset licence data | Poly Haven (CC0), ambientCG (CC0) | **Yes, daily**, quarantined first |
| C. Your supplier catalogues / price lists (CSV, Excel, PDF tables you drop in a folder) | hardware, boards, laminates, tiles | **Yes**, parsed when files appear |
| D. Any other website or manufacturer | — | **No**: needs your one-time approval of the source; then it joins tier B/C |

Policy (enforced in code, not just documented):
- Only HTTPS hosts on the allow-list; per-source rate limits; robots.txt and terms respected; no scraping of sources
  whose terms forbid it.
- No paid APIs, subscriptions or new dependencies — the updater refuses to run a source flagged as costing money.
- Every new item enters **quarantine**: licence check (only CC0 / CC-BY with attribution recorded, or your own
  catalogues), file-type and size validation, image/geometry checks, duplicate check (sha256 + perceptual hash for
  images, parameter fingerprint for designs), category assignment. Passing items are **published** as a new
  library release; failing items stay quarantined with the reason.
- **Approved assets are never silently replaced**: updates create a new version; the previous one stays usable and
  restorable.
- You are asked only when something exceeds the policy: a new source, a cost, a new install, or a security risk.

## 3. Daily updater (long-running, recoverable)
- Runs as `engine\.venv\Scripts\pythonw -m architect_engine.library.update`, scheduled by **Windows Task Scheduler**
  (user level, daily at a time you choose, "run if missed"). Creating that task is a one-time system change — it
  needs your approval once; afterwards no daily questions.
- Each run is a **journal of steps** in `update_run` (discover → download → validate → classify → publish); every
  step is idempotent and checkpointed, so a crash or power cut resumes where it stopped.
- Lock file prevents two runs at once; per-run time and download budgets; network failures back off and retry next
  day; repeated failures mark a source *degraded* (not deleted).
- Discontinued products / broken links: marked `discontinued` / `unavailable` with the date; history kept.
- **Rollback:** each publish is a release id; "restore release N" re-activates earlier versions (history tables are
  append-only).
- Logs: `library/logs/update-YYYY-MM-DD.log` + a summary row; failures shown in the panel and in the library health
  report. It will not run "forever without maintenance": sources change, so the health report says exactly what
  stopped working and since when.

## 4. Validation (before anything is usable)
- Procedural designs: the existing engine checks (closed solids, face budget per LOD, dimension and ergonomic rules,
  provenance, schedule) plus thumbnail render; designs failing proportion rules are discarded.
- Textures: format, resolution, tileability check, colour statistics, licence metadata present.
- 3D models (only from approved sources): size limit, polygon budget, unit/scale sanity, opened in a sandboxed
  converter, never executed.
- Product data: required fields, unit normalisation (mm), maker + model uniqueness, source date.

## 5. Security
Downloads go to a quarantine folder outside SketchUp's paths; nothing downloaded is ever executed; archives are
unpacked with path-traversal protection and type allow-lists; no credentials stored; the updater has no access to
your projects; all network use is listed in the log.

## 6. Performance
SketchUp never sees the library directly: the engine answers search queries (FTS + indexes, paged, <100 ms on
millions of rows) and returns thumbnails; only the item you insert is generated or downloaded, and repeated parts
reuse component definitions. Thumbnails are generated in the background; nothing heavy runs while you model.

## 7. User experience (panel "Library")
Category tree navigation; search by name, style, dimensions, material, maker; filters and side-by-side comparison;
favourites and personal collections; recently added; new designs and materials; source + licence on every item;
download & storage manager (cache size, clear, pin); daily update history; library statistics (recipes / designs /
configurations / assets, by category and source).

## 8. Scope of the library (same pipeline for every domain)
Furniture (all categories); materials & finishes (woods, veneers, laminates, acrylic/PU/lacquer/duco, stones,
tiles, glass, metals, concrete/microcement, wallpaper, paints, fabrics, leathers, rugs, flooring, outdoor);
boards & panels (MDF, HDHMR, HDF, particle board, plywood grades BWP/BWR/MR, commercial/marine, solid & engineered
wood, veneers, laminates, edge bands, acoustic/fluted/CNC/perforated/3D panels, cladding, ceilings, aluminium
profiles, glass partitions, insulation); hardware (hinges, runners, handles, sliding systems, wardrobe/kitchen
accessories, connectors, legs, lighting profiles); architecture resources (doors, windows, lighting, sanitaryware,
appliances, accessories, ceilings, flooring, wall treatments, landscape, mouldings, joinery assemblies).

## 9. Phases (after the furniture F0–F3 review; each needs your go-ahead)
| L | Content | Needs approval for |
|---|---------|-------------------|
| L1 | SQLite schema, category tree, local search API, library panel (browse/search/favourites), import of the current 12 recipes + 14 finishes + India board/hardware presets | — |
| L2 | Procedural design generator + validation + thumbnails; local daily run (manual trigger first) | — |
| L3 | Quarantine/publish/rollback, update journal, health report | — |
| L4 | Windows scheduled task for daily runs | creating the scheduled task (once) |
| L5 | Tier-B sources: Poly Haven / ambientCG textures | network use + storage budget |
| L6 | Tier-C: your supplier catalogue import | your files |
| L7 | More recipes and domains (doors, windows, lighting, sanitaryware, …) | — |
