# REPLICA research (2026-11-22)

Legend: [V] verified by reading a file or page this session. [I] inferred.

## 1. replica-skill Claude Code plugin  [V]

Path: `C:\Users\RISHI JAIN\.claude\plugins\cache\replica-skill\replica-skill\1.0.0\`. Author Jake Schincariol, MIT, v1.0.0. Installed 2026-11-11 (folder date).

### What it is
Eleven markdown skills (SKILL.md prompts) plus six standard-library Python helpers. It is NOT code that clones apps. It is a staged method for an LLM to rebuild an app's features, clean-room, for web/mobile SaaS. It has no SketchUp, CAD, or geometry awareness. [V: README, plugin.json, file list]

### Workflow
`recon -> architect -> design -> build -> backend -> test -> diff -> entrepreneur -> brand -> launch -> deploy`. Each skill reads what the previous wrote in `replica/` of the project.

| Skill | Does | Output |
|---|---|---|
| replica-recon | Scope (app, platform, slice), sources table with URLs, screen inventory S01.., flows F01.., components, inferred data model with confidence, feature matrix, "cannot clone" list, size S/M/L/XL | `replica/recon.md`, `features.csv`, `screens/` |
| replica-architect | Stack (default Next.js/Postgres/Stripe), SQL schema, API per flow, risk list, build order (vertical slice first) | `architecture.md`, schema.sql |
| replica-design | Measure colours/type/spacing into tokens; component specs; own assets/fonts; `contrast.py` WCAG check | `tokens.json`, specs |
| replica-build | Shell, vertical slice, screen by screen; per-screen done checklist; build log | code, `build-log.md` |
| replica-backend | Auth, DB access rules, Stripe, email, jobs, official APIs only, user supplies keys | `backend.md` |
| replica-test | Test plan from flows, Playwright specs, click-through, bug reports by severity | plan, bug reports |
| replica-diff | `parity.py` weighted feature score; `imgdiff.py` edge-map screenshot diff ignoring colour | report, "shippable" verdict |
| replica-entrepreneur | `reviews.py`: ranked user complaints from reviews, quotes must carry a link | fix plan, angle |
| replica-brand | Name/palette/logo brief; `sweep.py` finds original's name/colours left in code | sweep result |
| replica-launch | Landing page, pricing, store listing lint (`listing.py`) | listing.json |
| replica-deploy | Preflight gate, prod services, DNS, monitoring, mobile builds | live app |

### Rules baked in [V]
Public sources and own account only; no scraping, no bundle/binary/private API reading; no copying code, assets, copy, logos; always rebrand; user creates all accounts and keys; no invented quotes.

### Limits [V unless marked]
- Prompts only: quality depends on the model; no automation of any tool. Python tools never touch the network.
- Web/mobile SaaS oriented. Backend/deploy/launch/entrepreneur/brand steps are irrelevant to a SketchUp extension. [I]
- Does not decompile or read plugin code: a Ruby plugin's behaviour can only be studied from docs, listings, videos and the owner's own use. Reading an installed .rbz source is not covered by the skill's rules and would need its own licence check. [I]
- Honest sizing, no "perfect clone" promise.

### Actual use here [V]
One run: `architect-ai-sketchup\replica\recon.md` (7.2 KB) and `features.csv` (2.6 KB), dated 2026-11-13, studying FurniMesh and SUAPP AIM from public pages. Defined the FurniMaker slice (photo -> .skp -> library). Later stages were not run (no architecture.md, design, diff files in `replica\`). [V: dir listing]

### How ARCHITECT AI can use it [I]
- Useful: recon (feature matrix, sources, "cannot clone" list), architect step 4/5 (risks, build order), diff `parity.py` (weighted must/should/could score on `features.csv`, fits the owner's score gates), test (test plan from flows), brand sweep.py (check nothing of a studied product's name leaked into the extension).
- Not useful: backend, deploy, launch, entrepreneur, design tokens (SketchUp panel is HTML dialogs; only if panel is rebuilt).
- Recommended: run recon, then parity.py as a feature tracker for each reference plugin (Coohom parity mandate). Keep clean-room rule: study behaviour, write fresh Ruby.

## 2. SketchUp extensions named Replica/Replicator or similar  [searched]

Method: web search (public pages only, nothing downloaded). Could not browse the Extension Warehouse or the SketchUcation store directly with the search tool, so absence is NOT proven.
- "Replica" extension: no result on SketchUcation or Extension Warehouse. [V: search returned none]
- "Replicator" extension: no result. [V]
- Nearest copy/repeat tools found (from search summaries and one fetched thread):
  - Memory Copy (xformclone.rb), by "Adam" [V thread]: repeats the net move/rotate of one copy to the next by typing `Nx` in the VCB. Components only, applies the combined transform, not step replay. Free.
  - Repeat Copy (Chris Fullmer) [search summary]: click-to-copy tool, paid.
  - LSS Matrix [search summary]: advanced copy of groups/components; developers say development has stopped.
  - 1001 Bit Tools [search summary]: commercial bundle with linear, polar, rectangular arrays.
  - SketchTalk (community): text-command layer over Ruby API, not a recorder. [search summary]
- Macro recorders: none found. A forum thread says native tools are compiled code, not Ruby, so GUI actions cannot be converted to scripts reliably; observers fire after the fact. [search summary, forum thread not fetched]
- Conclusion: the owner's "Replica plugin" most likely means the replica-skill plugin (installed, used once). If a SketchUp plugin was meant, ask for the exact name or link.

## 3. Can a reusable-operations / template / macro system recreate other plugins' functions?  [V from Ruby API docs]

Facts [V: ruby.sketchup.com Model, ModelObserver pages]:
- `model.start_operation(name, disable_ui=false, next_transparent=false, transparent=false)`. Docs recommend `disable_ui=true`. `next_transparent` is deprecated. `transparent=true` appends to the previous operation (one undo step). Raises RuntimeError inside `Entities#build`.
- Operations are sequential, not nestable; starting a new one while one is open implicitly closes the first. Use one operation per user action; wrap in `begin/rescue` with `abort_operation`. Never abort a transparent operation (aborts the one it chains to).
- `commit_operation` / `abort_operation` return Boolean.
- ModelObserver: `onTransactionStart/Commit/Empty/Abort/Undo/Redo`. Since SU2016 these are queued and fire at commit, not live. No API to query whether a transaction is open. Handlers should only report/debug; editing the model inside them can crash or corrupt. Handle both Commit and Empty to catch all.
- `Sketchup.send_action('editUndo:')` triggers undo.

Implications [I]:
- A true recorder of the owner's GUI actions is not feasible: native tools are not Ruby, and observers give only post-hoc, coarse events (names of operations, not parameters). Memory Copy's approach (diff two results into one transform) shows what is achievable: infer a transform from before/after state.
- A template system IS feasible and better suited: a declarative recipe (JSON/Ruby hash of steps: create, transform, array, material, naming) executed by one interpreter inside a single `start_operation`/`commit_operation`, with `abort_operation` on error. That is the same pattern as FurniMaker/Room Generator "one command gives the output". Recipes would be written from reading a reference plugin's documented behaviour (clean-room), not by capturing its code.
- Logging: a model observer plus own tool wrappers could write an operation log (operation name, entities added via EntitiesObserver/`entities.to_a` diff) as a debugging aid for authoring recipes. Treat as dev tool only.
- Suggested design [I]: `recipes/*.json` + `Recipe.run(model, params)`; each recipe = one undo step; parameters validated at boundary; tests load recipe, run in SketchUp via hidden queue, assert counts/bounds; pair with `parity.py` features.csv to track which reference-plugin features are done.

## Open items
- Confirm what "Replica plugin" the owner meant.
- Direct Extension Warehouse / SketchUcation store search not done (tooling returned web results only).
- Forum thread on recording and Repeat Copy / LSS Matrix details are from search summaries, not fetched pages.
- Sources: ruby.sketchup.com/Sketchup/Model.html, ruby.sketchup.com/Sketchup/ModelObserver.html, community.sketchucation.com/post/1521893, forums.sketchup.com/t/is-there-a-way-to-record-what-you-do-in-sketchup-as-ruby-script/18632.
