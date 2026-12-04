# Independent review of AI Studio (2026-12-03)

Reviewer: an `opus-reviewer` subagent (Claude Opus).
- It worked read-only and saw the code only, not the author's conclusions.
- It ran nothing; all runtime evidence comes from [test_report.md](test_report.md).
- GPT and Gemini were not used: no key or signed-in session was set up for this.

## Scores

| Round | Score | What drove it |
|---|---|---|
| 1 (first AI Studio build, earlier today) | 6.5 → 8.5 after fixes | queue deadlock, `open` path escape, hidden plan arguments, mirrored video borders |
| 2 (the full ecosystem build) | **6.5** | chained jobs hung when nothing polled; restored pids trusted; `_py`/`_sc` read back from a file; the test harness wrote into the owner's Documents; plus 12 medium/low items |
| 3 (after fixes) | **7.5** | a new regression: `init: view` refused by the Command bar check; a scene batch did not put back the owner's live view |
| 4 (after fixes) | **8.5** | nothing high or medium left |
| 5 (round 3 build: board, seamless material, compare, in-page confirm) | **6.5** | board accepted any picture path; a CPU board could wait behind or hold the GPU queue; hidden geometry not put back after a scene batch; a late plan reply could change what "Yes" ran; history registered copies; material names not cleaned |
| 6 (after fixes, fresh reviewer) | **7.5** | earlier fixes confirmed real; new: an AI-written plan could carry cloud `consent`; a batch could re-hide what the owner unhid in the current scene; `tasklist` on every pump tick while another app holds the GPU lock |
| 7 (after round-6 fixes) | **8.5** | all seven fixes confirmed, no new bug; `consent` then also removed from the planner's catalog so plans stop asking for it. Left: the documented lows below |
| 8 (last lows fixed, before install) | **9** | no new bug; the remaining cut of a board over 24 pictures and the silent consent removal were then also fixed (the board says how many it used, a plan step says consent was removed). Left: a day folder with thousands of jobs is read in full by history |
| 9 (round 4: site tools, railings / fences / road) | **5.5** | sloped runs that turn tilted the section sideways (parallel-transport sweep); no size cap; a post at every arc vertex; centre line broke on arcs; glass hit the rail on slopes; inside-out solids; plus 8 lows |
| 10 (site geometry rewritten) | **8** | H/M items confirmed fixed by running; left: the 15 degree corner test sat on SketchUp's 24-sided circle, a huge run was refused only after a slow build-up, a short stretch left an unglazed slot, corner piers turned diagonal |
| 11 (after those fixes) | **9** | all confirmed; left: 18-sided circles, panes bent across small kinks, 20 mm slivers. The first two were then fixed (corner at 22 degrees; glass gets a post at every kink over 1 degree) |
| 12 (round 5: construction detail on the site tools) | **8.5** | geometry sound; a 600 footing made the wall refuse U-shapes with short legs; negative quantities on a wall shorter than a pier; a tight glass arc silently turned to steel plates; a weak kerb test; newel tops beside the handrail; centre-line dash 1.25 mm into the crown |
| 13 (after those fixes) | **9** | all seven confirmed. Four lows left and then fixed (re-review not run): piers get 600 x 600 pads under a narrowed footing, the narrowing is noted in the facts, the glass warning no longer says "curve" on straight runs, a wall run under 700 mm is refused |
| 14 (round 6: gates) | **8.5** | gate logic confirmed (loop wrap, no double-counted posts, wall quantities, no regression); open: a sloped gap under a guard gate was not limited, `gate_at` measured from an end the owner cannot predict, two tests weaker than their names, plus five lows. All fixed, not re-reviewed |
| 15 (round 7: drawings of any model) | **6.5** | view math correct; ground on a selection, reversed floors and a weak level heuristic were wrong; the scenes changed the user's section display; the face limit came late |
| 16 (after those fixes) | **8** | all fixes confirmed; new: a huge site plane could hide floors, a false ceiling could become a level, the face limit was checked after simplify. All three fixed and tested (re-review not run). Open: hidden lines in the DXF, soft meshes, cut fills on loose geometry, NorthAngle |
| 17 (round 8: DXF hidden lines, curved meshes, north angle, loose cuts) | **6** | math and call sites correct; patch culling at the silhouette, unbounded patches, heavy soft keys, zero-length stubs, hidden facets removing outlines, stacked DXF duplicates. All fixed and tested (re-review not run). Open: hidden-line speed on very dense models |
| 18 (round 9: material hatches, elevation joints) | **6** | hatch system works and is tested; keyword misreads on common Indian names (Ground Floor, Bed 2, steel column, door shutter, glass wool), whole hatch rows lost at sill and lintel heights, pens below 0.13 mm, one DXF colour for all layers, creases of curved meshes missing from the DXF, slow concrete stipple. All fixed and tested; hatches then rebuilt on AutoCAD acadiso.pat patterns at the owner's request (re-review not run). Open: earth below ground, DPC/plinth/sill/lintel levels, leader notes, grid bubbles, scale bar, R12 hatch as loose LINEs |
| 19 (round 10: AutoCAD patterns, earth, notes, the section / elevation line tool) | **6** | patterns match acadiso.pat. Found: hatch thinning badly misjudged; name misreads (Block A, Ground level, bed, deck slab); the shape guess called plain boxes RCC; an elevation line outside the model was refused, and its letter was used up even when the drawing failed; earth lines ran through cuts in the DXF; no limit on surface joints; unnamed furniture was hatched as board; notes were placed on odd shapes and below the sheet; dots were spaced too wide; the tool used no inference and its arrows dropped out of view on zoom. All fixed and tested. Site scales to 1:10000 were added, and a "3000 THK" note on a wall cut along its length was corrected (re-review not run) |

## Round 2 findings and what was done

| Severity | Finding | Done |
|---|---|---|
| high | Chains hang when nothing polls (the pump never refreshed running jobs) | The pump reads every running job on each tick and keeps going while any job runs; `launch` starts it. The runtime check now only reads statuses and the real GPU chain still finishes (120-165 s) |
| medium | A restored `_pid` was trusted (it can be another process after a reboot) | A restored pid counts only as a python process (tasklist image check, at most every 30 s); Cancel never kills a non-python pid; 3-hour cap |
| medium | `_py` / `_sc` were saved and run from ai_jobs.json | They are recomputed from the install and never saved (tested) |
| medium | A short log lost the error text | The whole log is used when short |
| medium | A `gpu_busy` exit was final | Re-queued up to 3 times, with a back-off of 20 s × the retry number; the dead pid is dropped |
| medium | Race: done written just before exit was marked failed | `status.json` is read again before failing |
| medium | Day to night estimated the night depth | `end_depth` is the same SketchUp depth |
| medium | `folder` was not forwarded, so the harness wrote to Documents | Forwarded everywhere. **Four test folders were left in `Documents\ArchitectAI Renders\2026-12-03\ai_view_144443…144451` (not deleted: the owner decides)** |
| medium | The batch applied only the camera, not the scene | Each scene is selected, transitions are off, and the live view is snapshotted and put back (tags, style, rendering and shadow options, section plane, camera), all in one undo step (tested with a tag that a scene hides) |
| medium | The GPU lock went stale on long jobs | Touched at every SDXL step |
| medium | Restore ran only on first use | A startup timer, 15 s after load |
| low | `_after` accepted any keys | Only `in`, `end` and `style_ref`, and only existing jobs (tested); `_` keys are dropped from Command bar plans |
| low | `init` / `mask` paths not covered by the Command bar rule | Covered; listed enum choices (`init: view`) still allowed (tested) |
| low | Id collisions; failed launch reported ok; partial chains left queued; aliases; history ids; atomic save; hd on edits; TELEA speed; Variations prompt; presets guard; Agent tab following ids and chains; `require 'tmpdir'` | All fixed |
| low | `nvidia-smi` on the UI thread each pump tick | **Left**: AI Render already did this. Restored-pid checks are throttled to one every 30 s |

## Round 6 findings and what was done

| Severity | Finding | Done |
|---|---|---|
| medium | An AI-written plan could set `consent: true` with `engine: cloud`, so one Run click sent the view to a cloud service without the owner's own consent | `Commander.check` drops `consent` from every planned step (runtime check); `ai_render.py` already refuses cloud without it |
| medium | A batch re-selects the owner's scene, which re-applies that scene's hidden state, but the hidden state was saved only when a batch scene stored it | The owner's own scene is part of the test that decides to save hidden state |
| medium | `tasklist` ran on every pump tick while another app held the GPU lock; a failing `nvidia-smi` was retried on every call | The lock-owner check is cached 15 s per lock (pid and minute of its time); an `nvidia-smi` failure is cached too |
| low | `before` and `material_from` checked the folder, not the job's outputs | Both now need one of the job's own outputs, as the board does |
| low | One element that refused stopped the whole hidden-state restore | Each element has its own rescue |
| low | Board title and subtitle could run off the page | Clipped with an ellipsis to the printable width |
| low | The material kept the full local path of its tile | File name only |
| low | Compare was offered on seamless tiles (always words only) | Hidden on tiles |
| low | Board by ids / last n took one picture per job; all pages kept in memory until the PDF; `history` read every status.json; late replies after a window reload; axes, tag folders and group section planes not in the scene snapshot | All fixed before install (runtime check 34 / 34) |

## Round 9-11 findings (site tools) and what was done

| Severity | Finding | Done |
|---|---|---|
| high | A sloped run that turns tilted the section sideways; a closed sloped loop twisted | Site parts are built by `band`: every section plumb and level across, corners mitred in plan (tested: 0.0 crossfall and 0.0 wall lean on a 10 % L) |
| high | No size cap; one group per baluster | Cap of 20,000 pieces, estimated before anything is laid out (a 40 km run is refused in under 1 s); balusters merged into one group |
| medium | Turn check too strict (refused a 10 m / 6 m L for a 10.3 m road) | Checked by the reach of the mitre from both ends of each leg |
| medium | A post at every arc vertex; centre-line dashes broke on arcs and floated on slopes; glass hit the rail on slopes | Posts by distance between corners; dashes by distance along the whole run, following its curve and slope; panes follow the slope under the rail |
| medium | Site solids were inside-out | Faces flipped when the signed volume is negative (every part tested outward) |
| medium | Edges inside an open, moved and rotated group | SketchUp reports them in world coordinates and gives the new group the inverse edit transform, so the road lands on the edges (runtime check, measured in the group's own coordinates) |
| low | Corner test exactly on SketchUp's 24- and 18-sided circles; diagonal corner piers; unglazed short stretch; bent panes over small kinks; doubled first baluster on a loop; 2-point loop; quantities on plan length; materials outside the undo step; unclear vertical-edge message; O(n²) chaining | Corner at 22 degrees; piers square to the leaving leg; panes down to 20 mm; glass posts at every kink over 1 degree; loops need 3 points and wrap without a double; lengths and road areas on the slope (wall and glass faces stay plan length x height, which is their true area); materials made inside the operation; Set-based chaining |

## Remaining (all low, accepted and documented)

- **Site tools, round 5:** a footing narrowed for one short return stays narrow along the whole run (noted in `footing_note`); no gates, road junctions or curved glass; `Shapes.sweep` (used by mouldings, not the site tools) still builds inward-facing solids; the reviewer did not run SketchUp, the runtime check did.

- **Scene tab after a batch:** when no scene was selected before the batch, the tab stays on the last batch scene (SketchUp cannot unselect a tab). The view itself is put back, and the window says not to Update that scene.
- **Big models:** the hidden-state snapshot walks every element once per batch, only when a scene stores hidden geometry or objects.
- **Seen only in the hidden SketchUp, not by the owner's own eye:** the compare slider and the board ticks were not driven inside SketchUp's window (the mask brush, thumbnails and in-page confirm were).
- **Site tools:** the balustrade has no newel posts and ignores `spacing` (said in the tool description); the glass sits 50 mm under the top rail with no channel drawn; a pane can be as narrow as 20 mm; no gates or road junctions. `Shapes.sweep` (used by mouldings, not by the site tools) still builds inside-out solids; that predates this round.

## Round: drawing detail + MCP gateway (2026-12-04)

Reviewer: an independent read-only Opus subagent. It ran the unit suites and a scenario script against the real `levels_of` and `plan_cuts`. It did not run SketchUp or any live MCP child.

Before fixes: gateway **5/10**, model drawings **5/10**.

| Severity | Finding | Fix |
|---|---|---|
| high | Registry exclude lists did not stop code or deletes: autocad `call_tool`/`cad_batch` run any tool; 3ds Max `script_controller`/`tyflow_script`; Revit `operate_element` can Delete | Every third-party adapter now has an allow-list (`include`) of read tools. A test fails if a third-party entry has no allow-list or allows `*` |
| high | A site compound wall widened the footprint box, so the house floors were dropped | The footprint uses walls 2.4 m or taller when any exist (test: a 1.8 m wall round a 50 x 50 m site) |
| high | `hint` held every ancestor group, so a house in a group "Ceiling design" or a room "Master Bed Room" lost its floors | Only the face's own group name and tag (`near`) are tested; `bed` never matches "bed room"/"bedroom"; whole words only |
| med-high | A child that failed `initialize` was left running and reused | `start` stops it on failure (test with a child that never answers) |
| med-high | A malformed tool, a string error or any non-`AdapterError` ended the gateway; `-32700` replied with `id: null` | Each request is caught on its own and answered `-32603` with its id; nameless tools are skipped (test) |
| medium | A child's own request (ping, roots) was taken for a reply with the same id | Messages with `method` are answered (ping) or refused, never matched as replies (test) |
| medium | Restart race: the old reader's "adapter exited" could fail the new child | Each child has its own waiting table |
| medium | One slow call blocked ping and every other adapter; adapters started one timeout after another | Requests run in a pool of 8; adapters are listed side by side |
| medium | `uvx`/`npx.cmd` grandchildren were orphaned on Windows | `taskkill /T /F` ends the tree |
| medium | A site plane under an L plinth outranked the plinth; `set` lacked the floorless fallback | Of close surfaces seen from above the higher is the level; `set`, `plans` and the reported levels share `floor_levels` |
| low | Level index off by one; duplicate cut for a 750 mm selection; `${repo}`/`~` expanded in third-party configs; no `nextCursor`; owner path in the registry; tool check by pattern not by listed name | All fixed (ground counted once and reported; owner configs used as written; pages followed; `~/...` path; a call must name a tool the adapter listed) |

Remaining, not fixed:
- A partial upper floor under 25 % of the largest floor (a mezzanine) is still not a level. This is the existing rule that keeps beds and counters out.
- A slab sitting directly in a group named like "Ceiling design" is still not a level. Nested groups are fine.
- A boundary wall 2.4 m or taller still widens the box. A site tag would be exact.
- Child stderr is discarded, so diagnostics are hidden.

### Re-review (second independent reviewer, same day)

Scores after round 1 fixes: gateway **6/10**, model drawings **5/10**. All round-1 fixes were confirmed real. New defects, now fixed:

| Severity | Finding | Fix |
|---|---|---|
| high | A child that stops reading blocked writers forever (a lock held during the pipe write); the pool starved; shutdown hung | Each child has its own writer thread and queue: callers never block on a pipe, and their timeout fires (test with a child that stops reading and a 400 KB call) |
| high | A back-up ground slab was dropped when a sill or step sat within 1 m above it | Only bins large enough to be a level count as a floor above |
| high | A face-me tree, lamp post or neighbour 2.4 m+ tall widened the footprint | The footprint comes from the largest cluster of connected tall walls; furniture/decor/lighting are excluded (test with a tree 25 m away) |
| medium | An unhashable reply id killed the reader | Such ids are ignored (test) |
| medium | Shutdown waited for every in-flight call (up to 600 s each) | 10 s grace, then the adapters are stopped |
| medium | "Master Bed", "Bed 2", "Bed-Room 3" room groups lost their floors | Only bed furniture names (queen/king/double/single/bunk/day bed, bed frame, mattress) count |
| medium | A plinth 450 over the site gave two ground-floor plans | A level whose plan cut would pass the next level is planned once (`floor_levels`) |
| low | `taskkill` not found raised out of `stop()`; restart race on the waiting table; `level: 1.5` taken as 1; roof level planned above the model; the test only rejected a bare `*` | Full `System32` path with a fallback; one channel snapshot per request; non-integral levels refused; cuts over the top dropped; allow-list patterns must start with a letter |

Still open after round 2:
- A mezzanine under 25 % of the main floor is not a level.
- A slab sitting directly in a group named "Ceiling design" is not a level.
- A tall boundary wall with more wall area than the house still sets the footprint.
- Child stderr is discarded.
- Revit `ai_element_filter` and `query_stored_data` are assumed read-only; there is no source to confirm it.

### Third independent review (same day): gateway 7/10, level logic 7/10, M2 offline catalogue 7/10

All round-2 fixes were confirmed real. Of its new findings, these are fixed:
- A stop racing a start could respawn a child after shutdown. The new `close()` holds the start lock, and later starts are refused.
- If the log folder could not be written, the adapter would not start. It now falls back to DEVNULL.
- An offline tool list stayed cached after SketchUp opened. Every call now re-lists while the adapter is offline.
- A corrupt catalogue ended the stdio server. It now falls back to the honest error.
- A stale reused port blocked tools/list for 600 s. Listing now has its own 20 s timeout.
- The list of finished requests grew without limit. It is now pruned.
- A request registered after its child had died waited out its full timeout. It now fails at once.
- `wall_clusters` compared every pair of faces. It now uses 2 m grid cells: 20,000 faces take 1.66 s.

Open, accepted:
- The log size cap is checked only when a child starts, so one long run can exceed it (noted in the code).
- On a split-level house with floors at 0 and +900, only the upper floor is planned (+900 is less than the 1200 plan cut).
- The mezzanine, "Ceiling design" group and tall boundary wall items listed above.
- The Revit read tools are assumed read-only.

The fixes made after the third review have not been re-scored.
