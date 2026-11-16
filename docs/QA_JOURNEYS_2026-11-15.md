# QA journeys through the real ARCHITECT AI panel, 2026-11-15

Method: a hidden SketchUp 2026 loads the repo extension; `A:\SKETCHUP\FurniMaker\review\qa_journey_lib.rb` drives the real
HtmlDialog (clicks the page's own buttons, fills its fields, waits on what the page shows), logs every `App.call` the page makes,
checks the model in Ruby, and dumps the page DOM; `qa_shoot.py` screenshots each dump with headless Chrome (the panel itself is
on a hidden desktop). House journeys open a copy of `qa_house.skp`, drafted through the page's own From Idea form
(`qa_house_fixture_test.rb`). Scripts, result JSONs and screenshots: `A:\SKETCHUP\FurniMaker\review\qa_*`, `qa_shots\<journey>\`.
`qa_pagecheck.sh` loads panel.html in headless Chrome and reports a script error (run after every panel.js edit).

Status at hand-back (usage limit): J1, J6, J8, J9, J11 run and read; J2 run once (before its fixes); J5 run to step 11 of 12
(stopped); J7 and J10 runs were spoiled (J7 ran while panel.js had my syntax error for 4 minutes; J10 waited on a stuck
spinner) and need a re-run; J3 and J4 written, not yet run. Fixes made after a run are NOT yet re-proven in SketchUp unless
marked "re-run ok".

| Journey | Step | Expected | Actual | Fixed? how |
|---|---|---|---|---|
| J1 | navigation | every screen reachable directly | Drawings, Render, Site, Catalog, Furnish, Materials, CAD, FurniMaker only behind the rail "..." / Home "More Tools" / status-bar "All tools" | Fixed, re-run ok (39/39): menu removed; rail lists all 18 screens; "Floor plan" duplicate renamed "CAD import" (tab "CAD & rooms") |
| J1 | sections folded | main things shown in the page | every tab showed only its first section open; copilot "Options" fold hid rules, history, autonomous | Fixed, re-run ok: all sections start open (new fold key, only the owner's own shut is remembered); Options fold removed, conversation open |
| J1 | weather chip | readable | the Layers button sat on top of the weather chip | Fixed, re-run ok: Layers dock moved to the bottom right of the model view |
| J1 | project chip | a project picker | only scrolled to an empty "Project" heading | Fixed, re-run ok: popup with recent projects, Open (new action `project_open`, recent .skp only), New project; refusal for a path not in the list proven |
| J1 | units dialog, Full / Half, Layout menu, card hide, reset, distraction-free, restore | work | all work | pass |
| J2 | From Idea on a new model | the brief form | Design tab showed only "Analyse plan" (the brief sat in the hidden studio until a house existed): no way from an idea to a house | Fixed, re-run ok (J1 j1_07d): brief first and always shown, From Idea focuses it; plain status, empty-brief message, failure text in the page |
| J2 | plan options | ranked, scored, reasons | score shown "10/100" for 10/10; reasons behind a closed "Why this score"; one option with no word why | Fixed, not re-run: score x/10, reasons open, "Why not more" from the planner's options_note |
| J2 | plot in the brief | "plot 30x40 ft" respected | the local AI dropped the plot: a 4BHK 2500 sq ft "fitted" a 15x20 ft plot | Fixed (engine `llm.read_plot`, unit-tested), not re-run in SketchUp. Consequence: 2BHK 900 sq ft on 30x40 ft now drafts 3 options all flagged "does not fit the buildable box" (planner's 3/1.5/1 m setbacks): honest, but see open items |
| J2 | progress, Cancel, two floors | shown / cancels / 2 storeys | pass (Cancelled shown, job row gone; 29 rooms on 2 storeys) | pass |
| J5 | context chip | selected room | "Bedroom 1" | pass |
| J5 | luxury panel, marble floor (Hinglish), cove ceiling | model changes | changed (design hash differs) | pass |
| J5 | "sofa thoda bada karo" | sofa bigger | planner made a preview-only step: Run said Done, nothing changed | Fixed (commander: a planned house_design step applies on Run), not re-run |
| J5 | "add study table near window" | table added or a question | preview with 0 edits reported Done | Fixed by the same change (now refuses "Nothing to change" with the question); planner still picks house_design, not a furniture action: open |
| J5 | "show section of this bedroom" | section drawn | refused: "direction must be a photo you attached" (file-argument rule matched "dir" in "direction") | Fixed (commander FILE_ARG whole name parts), not re-run |
| J5 | "render living room at night in 4k" | render step | render_start step, night, 2160p planned (not run: GPU, Render agent's area) | pass |
| J5 | "what lux for kitchen" | answer | 200 lux ambient + 300-500 task, rule cited | pass (test read the wrong field) |
| J5 | "make all bedrooms japandi" | plan | local AI gave no plan in 7 min (GPU at 93-100 % from another agent's render); page stuck on "Planning…" | Fixed: planning gives way after 2 min with a plain message and the direct route; the japandi run itself not proven |
| J5 | "add a window on the north wall of the living room" | window or reason | "Window has no variant single" | Fixed: refusal lists the variants; copilot catalogue now lists every tool's variants. Not re-run |
| J5 | check the house | QA runs | 18 of 30 rules pass, 7 findings | pass (model unchanged is right for a check) |
| J5 | drawings of the kitchen, Undo, history, attach, Generate / Modify / Optimise / Comply | | not reached (stopped) | attach photo now has "Remove photos" (it could never be removed) |
| J6 | floor card | heights, slab, areas correct and editable | match floor_info (3000 / 200 / 2780, 12 rooms, 81.0 m2) | pass |
| J6 | ceiling 2700, room height 3100, out-of-range 9000, opacity 40 and reset | applied / refused | all applied in the model; 9000 blocked by the field's limits | pass |
| J6 | tool tiles (16 + variants) | applied or a clear reason | beam, opening, wall move applied (plan.svg and model changed); staircase asks Confirm, Confirm redrafts on 2 floors; others refused with reasons. Every refusal printed the engine's raw op JSON and the reason twice; results were walls of part counts and cove notes | Fixed, not re-run: refusal reason once, op JSON hidden; result shows the change in plain words; "Confirm to do it: confirm = yes" -> "Nothing changes until you confirm"; variant-specific numbers (widen/resize width, move offset) asked as required |
| J6 | Edit > Undo | reverts | reverted | pass |
| J7 | Inspiration | cards, filter, preview, apply, wrong type, add, import, remove | run spoiled (panel.js broken by my edit for 4 min) | re-run needed (`qa_j7_test.rb`, cleans up its presets) |
| J8 | whole-model scenes, room picker, section, elevations, sheet + PDF, 3 sortable schedules, Open SVG / PDF | work | all work; Open buttons go through open_file (proven, UI.openURL recorded) | Fixed: `<a target=_blank>` replaced by open_file buttons |
| J8 | ceiling + floor plan | drawn, preview | drawn, "No preview" | Fixed, not re-run: previews show the drawing (svg/png) itself, not the SketchUp scene picture (the south elevation scene picture was empty) |
| J8 | floor plan after ceiling | drawn | "TypeError: reference to deleted SectionPlane" | Fixed (drawings_ai make_scenes never reactivates a deleted plane), not re-run |
| J8 | sheet | readable, a few MB | A1 sheet at 1:25, 8 drawings + 3 schedules, 3.52 MB SVG; looked at: correct | pass. drawings_test.rb 17/17 not re-run |
| J9 | Layers dock | list, hide, show, isolate, select, regenerate, show all | all work (show all keeps the empty landscape layer off: correct) | pass |
| J10 | Check, ring, BOQ, Dashboard, Flow, Concepts, status bar, AI keys, Materials, Catalog, Furnish | | first run stuck: the progress spinner never hid (the 3 s context poll is always pending) | Fixed (spinner counts only button runs); re-run needed |
| J10 | Design Concepts on an opened model | concepts shown | "appear after a house is built" although the model has one; the whole Design studio (concepts, design in your own words) hidden for any saved model | Fixed, not re-run: `DesignStudio.sync` reads floor_info on load / model change |
| J10 | Home concept card | something happens | only changed a hidden select | Fixed: opens the concept with its Apply button |
| J10 | AI keys (owner's priority) | one field: paste key, Save | form asked provider, model, base URL, key | Rebuilt: one password field; provider from the key's shape else tried in turn; one "list models" call proves it; best text model and image model picked; plain result; key never shown again; Remove per provider. `key_connect_test.py` 8/8 with a local stub (success, refusals, no key in any reply). SketchUp proof (J10 j10_30-35) written, not run |
| J11 | FurniMaker, Room Generator, Design Reader | open, dark, status, controls | all open, dark (rgb 4,6,11), status answered, Refresh works, no "Soon" | pass. hidden_spawn_test.rb not run |
| J3, J4 | Apartment / Commercial, From CAD (house.dwg) and Room Designer | | written (`qa_j3_test.rb`, `qa_j4_test.rb`), not run | open |

## Still open (next steps)
1. Re-run in this order: `sh A:/SKETCHUP/FurniMaker/review/qa_chain.sh 8901 j1:10 j2:45 j3:40 j4:30 j11:8` then, with
   `py key_stub_server.py 8899 3600` running, `qa_chain.sh 8910 j10:35:house j7:25:house j8:30:house j6:35:house j9:10:house j5:60:house`;
   then drawings_test.rb (expect 17/17) and hidden_spawn_test.rb (`qa_chain3.sh` has the commands). Check GPU first.
2. Planner: a 2BHK on a 30x40 ft plot does not fit with the assumed 3 / 1.5 / 1 m setbacks (small-plot setbacks needed);
   fit_candidates repeats candidates and MAX_RUNS=2 never reaches a smaller BHK. The staircase redraft gave 236.8 m2 for an 83.6 m2 brief.
3. Room names differ between screens for the same room (Floor plan "Master bedroom" vs Drawings / copilot "Bedroom 2").
4. Copilot picks house_design for "add study table near window" (no furniture-adding route chosen).
5. OpenRouter and Groq keys share the "openai" slot: pasting one replaces an OpenAI key. The saved image_model is not yet read by render_ai (Render agent's code).
6. Build / rebuild texts in the log are still long (part counts, cove notes); only the Floor plan result and copilot steps are shortened.
