# Every owner command of 14-15 Nov 2026: status

Source: the owner's messages in the ARCHITECT AI chat and the "auto cad automation" chat (14 Nov 12:00 to 15 Nov 01:30).
Local backup of the state tested before the current wave: `refs/backup/coohom-tested` (80a9c2d; flow 73/73, AI4 23/23, engine 441 OK).

## Done and tested
| Command | Where |
| --- | --- |
| Merge and close the branch chats, one chat | done 14 Nov |
| API keys / other AIs for cross-check and approval | ai_review, AI connections; tested in SketchUp 5/5 |
| Verify cross-check in SketchUp, suite after walkway fix | done |
| Panel to match the owner's reference image; weather, mic, date, Full / Half | built; opened in SketchUp: 6 screens, 0 JS errors |
| No cheap placeholder art in the hero | removed |
| Room references + mood boards, dropdown per analysed room, many photos | backend tested in SketchUp; screen built |
| Own materials / furniture in a library, room-wise, sanitary / fixtures / plumbing, feature walls / panelling / partitions, colour sorting, filters | assets.rb 26/26 in SketchUp; screen built |
| Coohom material editor, object size in real time | inspector 22/22 in SketchUp; screen built |
| Preset rooms applied to the owner's layout | presets tested in SketchUp; screen built |
| Floor plan: heights, slab, ceiling, areas, doors / windows, opacity | tested in SketchUp; screen built |
| AI4 interior design engine | 23/23 in SketchUp |

## Running now (15 Nov morning)
| Command | Status |
| --- | --- |
| Nothing "Soon": copilot runs any command (what / how / what to follow); Generate / Modify / Optimise / Comply | agent building |
| Apartment Generator, Restaurant / Commercial, AR/VR usable or removed | same agent |
| UI not clumsy, no repeated things, sorting everywhere | same agent |
| Properties opens on selecting furniture: proportions, flip, rotate, align, replace, hide, delete | backend agent + UI |
| All floor plan tools real (column, beam, niche, openings, sliding, french, flue, floor opening, corner windows, stair, new floor, walls) | agent building |
| AI4 notice: solve the limit (add / swap main furniture, own library) then remove it | agent building |
| Materials and furniture shown as 3D / rendered previews like Coohom | agent building |
| Study Coohom in the owner account + YouTube tutorials (<= 6 / 12 months, whole videos) | agent researching -> docs/COOHOM_GAP_ANALYSIS.md |
| Render page: photo, 360 panorama, video, walkthrough, 720p..16K/18K, fps | backend agent |
| Site & climate page: location + floor -> surroundings, sun path, climate, rain, wind | backend agent |

## Finished backends waiting for registration (main.rb / actions.rb are with the copilot agent)
- Site & climate: `site.rb` (+ engine site.py, 24 tests, live Mumbai call ok). Register: main.rb add `site` after `studio`; actions.rb PUBLIC `site_lookup site_last site_sun site_apply_sun site_open_map`. Not yet run in SketchUp. Doc: docs/PANEL_ACTIONS_SITE.md.

- Properties on selection: inspector.rb object toolbar, ~60 checks 0 FAIL in SketchUp (inspector_test2.rb). Register: actions.rb PUBLIC + mutating list and mcp.rb `object_flip object_rotate object_align object_duplicate object_replace object_visibility object_delete`; main.rb AppObserver onNewModel / onOpenModel and when_model_ready call `Inspector.watch(model)` before `Panel.model_changed`; panel.rb on_ready `Inspector.push_selected`.

- Floor plan structures: 18 of 21 tools build end to end (column, beam, door / window / custom openings, sliding, unequal double, door frame, French window, flue, straight wall, rectangular room + earlier ones); engine 66 + related tests pass; SketchUp: 8 new tools built on a drafted 2BHK (pf_test.rb). Follow-up (after reset, resume agent aec05b5ad21505a72): niche as a built-out furring niche, staircase / new floor through a re-draft with the same brief (confirm first), draw new columns / beams / flues in plan.svg, unglazed openings out of the daylight count; arc wall, L / U corner windows, floor opening, bay sill: remove the tiles (no "Soon").

- Coohom gap analysis: docs/COOHOM_GAP_ANALYSIS.md (account is BASIC: saved designs open only to the pricing page; 5 videos 2026-01..09). Top gaps to build: full catalogue vocabulary (16 groups, ~190 leaves: kids, entertainment, hallway, commercial...); materials tree (floor patterns, carpet, coating, tile setting / floor laying patterns, PBR flag); render screen; real-time light editor; video camera-path editor; 720 VR tour; Space Planner; drawings: ceiling plan, wall positioning view, material schedule sheet, sheet templates + annotation panel; material brush, seam tool, tile paving. Side effect: loading the tool URL made Coohom create 2 empty "Untitled" projects in the owner account (owner may delete them; not touched by us).

- Building layers: layers.rb, 14/14 steps in SketchUp (2BHK). Register: main.rb `layers` after `house`; actions.rb PUBLIC + mcp.rb `layers_list layers_isolate layers_toggle layers_show_all layers_select layers_regenerate`. Landscape layer untested (no site parts).

- Copilot + Home forms + workspace: done (tested in SketchUp: Generate, Modify, Comply + Fix, new actions by words, questions back); catalogue now 123 actions incl. object_*, site_*, layers_* (registered 15 Nov 08:xx, selftest clean, 10 panel screens 0 JS errors in SketchUp). Follow-ups: Apartment Generator plot_ft makes the engine fail (`site.plan` missing) -> engine fix; Restaurant / Commercial only approximated with home room types (28/31 checks) -> real commercial program; repeated help paragraphs and the From Idea / Design Variations overlap still to clean; context chip, slim strip, live step progress untested in SketchUp.
- 3D previews: Blender Cycles boards + spheres for materials (~2 s each), SketchUp studio renders for furniture (~2 s), 12 treatments. Good. Fix: furniture framing crops (armchair, floor lamp), niche / flat ceiling previews weak; templates (tpl:) and fixtures (fix:) have no preview yet.

- AI4 furniture: add / swap / remove main furniture + owner library by name, 10/10 SketchUp steps (wardrobe add, owner sofa swap, bedside remove, bed-in-bathroom refused); notice replaced. Follow-ups: restyle / resize an existing piece by words; per-room rebuild (house_rebuild_room skips QA gate + history); one unidentified failure in a scratch full-suite run: the final full suite must show it.

- Render backend: render_studio.rb registered + installed. Engines: V-Ray (loaded), Blender 5.2 Cycles / Eevee on RTX 3080 Ti, ffmpeg, viewport. Tested: viewport photo 6 s (looks like a grab: edges on), V-Ray 1080p 255 s (real, slightly dim / grainy), Cycles panorama 4096 161 s (real), Cycles walkthrough 5 s 720p 15 min (mp4 ok), tour 3 panoramas 134 s (viewer never run in a browser), re-render bigger ok. Follow-ups: viewport tier edges off; V-Ray exposure / denoise; run 16K / 18K band join, top view, Eevee, two-point, post, non-day lighting; open the tour viewer in the browser; estimates; render screen UI.

- Furniture library: 71 parametric templates (was 17), 3759 items (was 357), 35 tests OK; wired into assets.rb with new rooms kids, hallway, prayer, entertainment (+ Home office label) and the panel tree; installed (load check ok). Not yet looked at in SketchUp (previews for tpl: items still missing).

## Next wave (queued)
1. Interior-design-first local AI (architecture as support), knowledge base + web lookup when needed, used by copilot and AI4.
2. AI sections / elevations of a clicked space (Coohom drawings).
3. Library bigger than Coohom; add every Coohom room / category we miss (Baby and kid, Home office, Entertainment room, Hallway, Outdoor, Home decor, Lighting, Electronics, Commercial, Prayer room; Construction: doors, windows, stairs, decorative ceilings, platforms, dividers, railings, columns and beams, roofs).
4. UI screens for the render page and the site page.
5. Build the top items of the Coohom gap analysis.
6. Plans 10/10: run every drafted option through the cross-check automatically; ground local reviewers in real rule numbers; advisory checks; 1BHK fallback.
7. Restyle FurniMaker / Room Generator / Design Reader windows to the new look.
8. Full test in SketchUp, independent review, fix, commit, push.

## Added 15 Nov from the owner's ChatGPT screenshots ("create those things")
1. Adaptive workspace: hide navigation / panels while modelling, model view takes almost the whole screen; distraction-free mode; expandable viewport; customisable panel arrangement.
2. Interactive building layers: click roof, walls, structure, furniture, lighting, landscape to isolate, edit and regenerate that layer.
3. Contextual AI: the copilot understands the selected room, object, material or drawing without long prompts.
4. Drawing intelligence: live plans, elevations, sections, joinery details, dimensions and schedules from the 3D model.
5. Material intelligence: real PBR previews, texture controls, mapping, replacement, finish schedules.
6. Live simulation: sun path, daylight, shadows, ventilation, areas, building-rule validation.
Visual refinements: silver-white monochrome logo and wordmark incl. selected states; glass panels a little more transparent with subtle edge highlights and less blur; workspace control (above).
Status: 3 and the visual refinements + adaptive workspace UI sent to the copilot / UI agent; 5 partly done (editor, replacement; PBR previews with the preview agent; finish schedule queued); 2, 4, 6 queued in the next wave (6 builds on the site backend + floor_info + house_qa).

## Held for the owner
- Material / furniture pack downloads and new Ollama model pulls (standing rule: approval first).
- CAD data pull into ARCHITECT AI: paused by the owner ("I'm adding more data in the cad automation").
- DWG export: needs ODA File Converter installed by the owner.
- Ceiling 16x15 set (CAD chat, outputs/ceiling-16x15, d17b1fa): first version; that chat lists rough items (scales, label lines over the cove, empty detail sheets) and no independent review yet.
