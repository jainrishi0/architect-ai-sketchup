# Integrated AI Interior Design & Architectural Generation: audit and plan (2026-11-07)

**Status: audit and plan only.**
- No application code was changed for this stage.
- Nothing was installed or downloaded: no Ollama, no models, no plugins, no packages.

**Baseline**: tags `q0-complete` and `q1-complete` (commit 0fa69ab). Q2-Q10 are paused until you choose.

**Labels used below**:
- **V**: verified in this repository, by running the code or its tests.
- **R**: reported by a vendor or source, not verified here; check it before relying on it.
- **P**: proposal.

---

## 1. Current architecture and interior design capabilities (V)

There are two pipelines today. They do not share their room logic.

| Pipeline | Entry | What it builds | Limits |
|----------|-------|----------------|--------|
| **Room pipeline**: `building.py` (`RoomSpec` -> operations), `architecture.py`, `detailing.py`, `presets.py` | panel **Architecture** tab (Build room, Upgrade, Demo) | one **rectangular** room: layered walls (core + plaster + finish), reveal returns, flush door, 3 window types, lintels, chajjas, RCC frame (visual), skirting, cornice, flat or cove false ceiling with GI framing, downlights, switches and junction boxes | rectangles only, walls on four sides, one room at a time |
| **House pipeline**: `cad_house.py` | **test harness only** (`tools/house_from_plan.py` + `selftest_sketchup.ps1 -House`), **not in the panel** | whole multi-storey house from a DWG / DXF imported by SketchUp: walls from the hatch, openings, doors and windows, slabs, stair, floor and wall finishes, coves, downlights, furniture from plan blocks, kitchen run, styling, Q1 hierarchy and tags | single-solid walls per storey, no structure, box stair, cove only in 4-vertex rooms, 328 open clashes (`docs/PRO_PROGRESS.md`) |

**Furniture engine F0-F3** (`furniture/`, V): `catalog.generate()` is the single entry point. It covers:
- 15+ templates: bed, sofa straight / L, armchair, dining table / chair, desk, office chair, coffee table, bookcase, wardrobe, dresser, bedside, TV unit, kitchen base / wall;
- fixtures: WC, vanity, lamps, plant, decor;
- 7 construction **styles** (`styles.py`): modern, contemporary, scandinavian, japandi, industrial, mid_century, neoclassical;
- an **India standards preset** (`standards/india.json`: boards, casework, wardrobe, kitchen, sofa, dining, beds, architecture), with provenance tracked per value (`spec.py`);
- 3 variations per item, a cutting-list schedule, and the F0-F3 inspection (224 checks, 0 failed).

**Interiors** (`interior.py`, V): fixed layouts for 5 room types (bedroom, living, office, dining, kitchen), checked against keep-clear zones. A5 styling (`styling.py`) adds a rug and curtains.

**Materials** (V): 60 finishes, 37 textured. They come from Poly Haven CC0 textures, fetched and MD5-checked by `tools/fetch_textures.py`, and use SketchUp 2025+ PBR materials.

**Platform** (V):
- local HTTP/JSON engine (`server.py`) with an input-validation boundary (`validate.py`);
- background jobs with progress and cancel (`jobs.py` / `jobs.rb`), and an engine supervisor with restart;
- unit system (`units.rb`);
- one-step undo with rollback on any error (`Builder.apply`);
- BOQ and furniture schedule with a quantity basis, CSV export;
- 4 drawing scenes, presentation views, 4K viewport export.

**CAD** (V):
- DXF inventory, quality report, compare and SVG preview (`cad_*.py`, not exposed in the panel);
- native DWG/DXF import with a unit check (panel);
- SketchUp-side intake dump (`selftest.rb intake_dump`) feeding `cad_house`.

## 2. Existing AI Design functionality (V)

- The **AI Design** tab is a static notice: "Not available yet... needs a local AI model". It has one permanently disabled button.
- There is **no AI code anywhere**: no model client, no prompt, no design-spec schema, no conversation state.
- Missing:
  - brief intake;
  - a project or room inventory UI;
  - a design-spec format;
  - a conversational loop;
  - alternatives and approvals;
  - image analysis;
  - a model manager.

## 3. Room generation and furniture integration (V)

- **Room pipeline**: `building.build(RoomSpec)` is a clean, reusable, data-driven entry point. It is the right pattern: one spec, deterministic operations, tested.
- **House pipeline**: `cad_house.build(dump, profile)` already calls the real furniture generators through `_gen()`. It also uses `openings.door / window`, `detailing.downlight / pendant`, `styling` and the fixtures. It does **not** use `architecture.py` layers, `detailing.py` skirting / cornice / ceiling / framing, or `building.py`.
- **Are the 00e8909 wall finishes and cove ceilings reusable and AI-controllable? No, not yet.**
  - They live inside `cad_house.build`, not in the room pipeline.
  - The palette is a module constant: `PALETTE` maps room type to finish.
  - The cove is fixed: `COVE_W = 420`, `COVE_DROP = 220`, living / dining / bedroom only, 4-vertex rooms only.
  - Floor finishes are a fixed room-type map.
  - Nothing takes a per-room design decision as input. An AI could only change them by editing code.
  - **Making these decisions data (a per-room design spec) is the first integration task.**
- **Room identity**: the type comes from the plan's furniture blocks. Rooms without blocks stay `Room n`. The real house has `Room 1..4`.

## 4. What is already reusable (V)

| Reusable as is | For |
|----------------|-----|
| `catalog.generate(template, params, style, variant, lod)` with provenance | every furniture decision the AI makes |
| `styles.py` construction rules + `india.json` preset with overrides | style and standards as data |
| `openings.door / window` trees | door and window families (Q5 extends them) |
| `detailing.ceiling / framing / downlight / pendant / profile_light` | ceilings and lighting (rectangle-only today) |
| `Builder.apply` (validated op list, one undo step, rollback), Q1 `path` / tags | **the controlled geometry interface**: the AI never sends Ruby, only operations the Builder already validates |
| `validate.py` trust boundary, `jobs.py` progress / cancel | AI requests and long generations |
| `test_house` + SketchUp `-House` (signature, reopen, hierarchy, visibility), clash ratchet | the integrated acceptance test |
| BOQ / schedule with a quantity basis (modelled / estimate) | verified / calculated / estimated labels |

## 5. What needs improvement (V)

1. **One pipeline.** The house pipeline must reuse the room pipeline's layered walls, reveals, trims and ceilings: roadmap Q2, Q4, Q7.
2. **Design decisions as data.** A `DesignSpec` per project and per room must replace `PALETTE`, `COVE_*`, the floor map and the fixed layouts.
3. **Polygon rooms.** Ceilings, coves and layouts need room outlines of any shape, with obstructions (beams, columns, stair well): Q7.
4. **Room inventory and types.** Rooms need editable type, name and use, and a typing confidence. The "unknown" case must be asked about, not guessed.
5. **Panel access to the house pipeline.** Today it runs only from the test harness.
6. **Element provenance.** Every element needs one of: existing condition, user-required, recommendation, AI-inferred or unresolved. Today only furniture values carry provenance.
7. **Partial regeneration.** "Change the bedroom palette" must rebuild only that room's affected parts. The Q1 hierarchy (House / Storey / Zone) makes this possible, but no code does it yet.
8. **Open defects.** 319 clash defects and the visual defects in `PRO_PROGRESS.md` are still open (Q2-Q9).

## 6. Proposed AI architecture (P)

```
 Panel (HtmlDialog) ── conversation, brief, inventory, alternatives, approvals
        │  JSON over the existing bridge
 Engine (Python, local)
   ├─ Brief extractor ──────── text / PDF / images  ──► ProjectBrief (JSON, schema-validated)
   ├─ Plan interpreter ─────── DWG/DXF (deterministic, cad_house) ► RoomInventory
   │                           raster / PDF plan (VLM, assisted)  ► draft inventory for user confirmation
   ├─ Design planner (LLM) ─── brief + inventory + standards + style rules ► DesignSpec (per room, validated)
   ├─ Rule checker (deterministic) ─ clearances, door swings, circulation, clashes, standards ► issues
   ├─ Generator (deterministic) ─ DesignSpec ► operations (building / cad_house / catalog)
   └─ Model manager ────────── one model loaded at a time, VRAM budget, capability flags
        │  operations (existing validated op list)
 Builder (Ruby) ── one undo step per approved change, tagged hierarchy
```

**Rules:**
- **The LLM only writes data.** It produces a `ProjectBrief`, `DesignSpec` and `ChangeRequest` (JSON Schema). The engine validates them against enums and ranges, the standards and the inventory, then generates geometry deterministically. It never writes Ruby and never writes operations directly.
- **Every value carries its source**: `existing`, `user`, `recommended`, `inferred` or `unresolved`. Any `unresolved` value blocks generation of the affected element until you answer.
- **Locked layers.** Approved architecture (walls, openings, levels) is read-only to the planner. A change to it is a `ChangeRequest` that needs your explicit approval.
- **Change requests are diffs.** A request is a patch on the `DesignSpec`, mapped to the zones it touches. Only those zones regenerate (Q1 `path`). Each approved version is kept and can be restored.
- **No model needed** for: the CAD plan inventory, rule checks, generation, schedules, BOQ, renders, form-based design (style, palette and finish pickers) and preset-driven concepts. A model is needed only for: free-text briefs and requests, image understanding, raster-plan reading, and written design rationale.

## 7. Recommended local models for the RTX 3080 Ti Laptop (16 GB VRAM, 32 GB RAM) (R, verify before any download)

Sizes are approximate 4-bit (Q4_K_M) downloads.

| Role | Recommendation | Approx. size | Licence (R) | Why |
|------|----------------|-------------:|-------------|-----|
| Runtime | **Ollama** (or `llama.cpp` server) | ~0.5 GB app | MIT | local, offline, JSON-schema structured output; one model loaded at a time |
| Reasoning + structured JSON | **Qwen3 14B** (fallback Qwen3 8B) | ~9 GB (~5 GB) | Apache-2.0 | good instruction-following and JSON at a size that fits 16 GB with context room |
| Vision (references, furniture photos, raster plans) | **Qwen2.5-VL 7B** (alternative Gemma 3 12B) | ~6 GB (~8 GB) | Apache-2.0 (Gemma: Gemma terms) | reads images and layouts; a text model must never be used for images |
| Optional search over the asset library | nomic-embed-text | ~0.3 GB | Apache-2.0 | similarity search for materials and furniture |

- **Smallest practical setup**: Ollama + Qwen3 8B (text only), about 5.5 GB. Vision can be added later as a separate approval, about 6 GB.
- **VRAM policy**: the model manager loads one model and unloads it on idle or on switch (`keep_alive`). Text and vision are never resident together on 16 GB.
- **Not recommended**:
  - image-to-3D mesh models: heavy, often restrictive licences, and their meshes would bypass our editable generators;
  - cloud or paid APIs.
- **Furniture from photos**: the vision model extracts structured parameters (type, proportions, parts, materials). The existing generators build the geometry from them. Any dimension you supply overrides the estimate.
- **Approval list before any install**: name, source URL, licence, download size, disk size, VRAM, and what it enables. Nothing is installed until you approve it.

## 8. Proposed user interface: AI Design workspace (P)

These panels replace the static notice:
1. **Project** (brief): written brief, uploads (plan, references, materials), budget, style, palette, and the extracted brief with sources and open questions.
2. **Rooms** (inventory): every room with type, size, area, openings and constraints. Unknowns are highlighted, and you can edit or confirm each room.
3. **Assistant** (conversation): it explains what it is doing. Every proposed change is shown as a diff card: Apply, Edit or Reject.
4. **Concepts** (alternatives): 2-3 meaningfully different options, each with a viewport preview and a short rationale. You can approve one, ask for changes or reject all.
5. **Review**: warnings, clearances and unresolved assumptions. Generation is blocked while blocking issues are open.
6. **History**: approved versions, restore, and before / after previews.
7. **Models**: installed and available models with size, licence and capability. Install and remove happen only on your click.

The same visual system as the restyled panel (this sweep) carries through.

## 9. Room-by-room design workflow (P)

For the whole house or one room:
1. Confirm the inventory.
2. Choose the design language for the house: style rules, palette and material family.
3. For each room, the planner fills a `RoomDesign`:
   - zones and layout, from catalog items with positions and clearances;
   - walls, per face: paint, microcement, stone, panelling, fluted, wainscot or wallpaper, with feature walls;
   - ceiling: flat, perimeter drop, cove (polygon offset), multi-level or linear, kept clear of beams, ducts and the stair well;
   - lighting layers: ambient, task, accent and decorative, placed from the layout and ceiling, with groups and circuits labelled as **design intent, not electrical engineering**;
   - flooring, with borders and inlays;
   - joinery: wardrobes, TV units, kitchen, vanity, shoe and display units.
4. Rule check: clearances, swings, circulation of at least 900 mm, chair pull-out, clashes.
5. Present for review, then approve and generate.

Style languages (P):
- the 7 existing construction styles extend to modern Indian, luxury, traditional Indian, Indo-western, biophilic, Mediterranean and Art Deco;
- each style becomes a rule set for forms, proportions, materials, textures, lighting and wall treatments, not a colour preset;
- standards stay configurable: India preset, project overrides, per-item overrides.

## 10. Image-based design workflow (P)

1. Upload the image and give any known dimensions or materials.
2. The VLM returns a structured description: object type, visible components, proportions and visible materials. It marks each item **visible** or **inferred**. Hidden construction is marked unknown and is never claimed.
3. The engine maps it to a catalog template and parameters. Your dimensions are authoritative.
4. Questions are asked for missing essentials, for example depth or construction.
5. The asset library is searched first. External approved sources are used only with your approval.
6. The generator builds the editable component, with technical views and a component schedule.
7. Visual comparison: the reference beside a viewport render.

## 11. Plugin and external tool research (R; nothing installed)

The detailed tables are in `docs/SKETCHUP_PLUGIN_ECOSYSTEM.md` and `docs/PRO_QUALITY_AUDIT.md` section 2. Summary by area:

| Area | Candidates (developer) | Free / paid (R) | Automation from our code | Assessment |
|------|------------------------|-----------------|--------------------------|------------|
| Architecture / BIM | native IFC export (Trimble); Medeek Wall (Medeek) | native / paid | IFC: native API; Medeek: none documented | use native IFC for exchange; Medeek is US timber framing |
| Doors / windows | FlexTools (FlexTools) | subscription | Dynamic Components, UI-driven | not needed: our own families (Q5) |
| Furniture / joinery | OpenCutList (L'air du Bois) | free, GPLv3 | reads model attributes | **worth considering** as an optional cut-list companion |
| Parametric modelling | Profile Builder 4 (Mind.Sight.Studios); Dynamic / Live Components (native) | paid / native | none documented / limited | our sweeps cover profiles |
| Materials | Poly Haven (CC0, in use), ambientCG (CC0) | free | file downloads | already integrated with checksums |
| Lighting / rendering | Blender Cycles (Blender Foundation), D5 / Twinmotion (free tiers), V-Ray / Enscape | free / free tiers / paid | Blender: Python scripting | **Blender** for labelled photoreal (needs approval, ~400 MB) |
| CAD interoperability | native DWG / DXF importer (in use); ODA File Converter (ODA) | native / free with registration | CLI | ODA only if DWG reading outside SketchUp is needed (approval) |
| Documentation | LayOut (Trimble, bundled with Pro) | included | LayOut Ruby API | Q10 sheets via scenes + LayOut |
| Quantity surveying | our BOQ / schedule; OpenCutList | free | ours: full | keep our BOQ primary |

Security and maintenance:
- install only from the Extension Warehouse or the vendor's site; never cracked software;
- review any hooks or permissions before installing;
- prefer the native API, so SketchUp updates cannot break a third-party dependency.

## 12. Integrated end-to-end testing strategy (P)

The automated chain uses the **synthetic two-storey house** (public, in the repo) and the **private sample house** (local only, never pushed):

| Step | Automated check |
|------|-----------------|
| 1 Import and interpret | inventory: rooms, openings, levels against fixture expectations |
| 2-4 Model + brief + inventory | `ProjectBrief` / `RoomInventory` schema-valid; unknowns listed, none silently filled |
| 5 Concept | `DesignSpec` schema-valid, every value with a source; locked architecture unchanged (hash) |
| 6-10 Finishes, ceilings, lighting, furniture, materials | every wall face covered by its finish; every ceiling fits its outline (polygon coverage within ±5 mm); lights inside ceilings and clear of framing; furniture from `catalog.generate` (0 placeholder boxes); materials resolve |
| 11 Dimensions and clearances | clearances, swings, circulation ≥ 900 mm, chair pull-out; clash ratchet must not rise |
| 12 Editable model | SketchUp `-House`: hierarchy, tags, signature, save / reopen identical, visibility |
| 13 Schedules / BOQ | each line has a basis (modelled / calculated / estimated / unresolved); totals reproducible |
| 14 Renders | room and whole-house renders saved, plus a **visual review checklist** (recognisable furniture, correct openings, ceilings fit, no floating or overlapping objects) |

Change requests and model calls:
- **Change-request tests**: "change the bedroom palette" may alter only that zone's signature rows; everything else stays identical.
- **Model calls** use recorded fixtures: stored responses, so the tests run deterministically without a GPU. A separate opt-in live test runs only when a model is installed.

## 13. Development milestones and dependencies (P)

| # | Milestone | Needs model? | Depends | Acceptance |
|---|-----------|--------------|---------|------------|
| **AI0** | `DesignSpec` / `ProjectBrief` / `RoomInventory` schemas + validator; `cad_house` decisions (palette, floors, coves, layout choices) read from the spec, with defaults equal to today's output | no | Q1 | output hash identical with the default spec; a spec change alters only the targeted zones |
| **AI1** | House pipeline in the panel: import, inventory, confirm rooms, build; partial regeneration by zone | no | AI0 | panel builds the synthetic house; regenerate one room leaves the other signatures identical |
| **AI2** | Unify geometry with the room pipeline: Q2 layered walls, Q4 trims, Q7 polygon ceilings (cove for L and irregular rooms, obstructions) | no | AI0 | roadmap Q2 / Q4 / Q7 criteria; clash defects for those systems at 0 |
| **AI3** | Form-based design studio: style, palette, finishes, per-room choices, 2-3 rule-based alternatives, approve / reject, history | no | AI1 | alternatives differ in layout or finish, not colour only; approved versions restorable |
| **AI4** | Model manager + local LLM (text): brief extraction, conversational change requests to spec diffs | **yes: Ollama + Qwen3 8B/14B (approved 2026-11-10; AI4a done: `llm.py`; AI4b done: conversation history, brief → room programme `programme.py`; AI4c done: programme → drafted plan `layout_solver.py`; see PRO_PROGRESS)** | AI3 | recorded-fixture tests; invalid model output rejected by the validator |
| **AI5** | Vision: reference images to structured parameters to generator; raster-plan assist | **yes: Qwen2.5-VL 7B (installed; AI5a done: `vision.py`, room and furniture photos; see PRO_PROGRESS)** | AI4 | visible / inferred labels; user dimensions authoritative |
| **AI6** | Integrated acceptance demo (section 12) + documentation set (schedules, RCP, plans; roadmap Q10) | optional | AI2-AI5 | all 14 steps automated + visual review |

Roadmap Q3 (structure), Q5 (door / window families), Q6 (motion), Q8 (stairs) and Q9 (furniture fit) slot in beside AI2 and AI3. They need no model.

## 14. Risks, limitations and unresolved decisions

**Risks**
- *LLM reliability*: models invent dimensions. Mitigation: schema validation, source labels, locked architecture, deterministic generation.
- *Vision limits*: proportions from a photo are estimates, and hidden construction is unknowable. These are labelled, never claimed.
- *Raster and PDF plans*: VLM reading of drawings is not survey-accurate. The output is a draft that needs your confirmation; DWG / DXF stays the reliable path.
- *16 GB VRAM*: one model at a time, so switching between text and vision costs seconds of reload.
- *Scope*: the brief is very large. Each milestone must end in a tested, usable result.
- *Open quality debt*: 319 clash defects. AI design on top of defective geometry would look wrong, so AI2 must land before the polished concepts.

**Limitations**
- Lighting circuits are design intent, not electrical engineering.
- Structure stays visual, not structural design.
- Quantities are estimates unless they are modelled.

**Decisions needed from you**
1. Next stage order: AI0 + AI1 first (no model needed), or resume Q2-Q10 first.
2. Whether to approve a model setup later: text only (~5.5 GB) or text + vision (~12 GB).
3. Whether to open Blender (Q11) for labelled photoreal renders.
4. A realistic test plan: is the private house acceptable as the local-only demo plan, or will you provide a 3-bedroom apartment DWG?

## Recommendation

**Start with AI0, then AI1. Neither needs a model or any install.**
- AI0 turns the existing finishes, coves and furniture decisions into a validated per-room `DesignSpec`. With the default spec the output is hash-identical, so it is provably safe.
- AI1 then puts the house pipeline in the panel, with room confirmation and per-room regeneration.

This gives the "central design brain" a real, tested control surface over the generators we already trust.

**Then run AI2** (the Q2 / Q4 / Q7 geometry quality) **before any model is installed.** Install a model only once there is something worth steering: Ollama + Qwen3 8B first, and vision afterwards, each with its own approval.
