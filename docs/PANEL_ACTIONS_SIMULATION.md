# Live simulation: panel actions
Backend for the "Simulation" page. Ruby: `extension/architect_ai/simulation.rb` (`module Simulation` + `module Actions`). No engine change: it reads the
house the model already holds (window schedule, room outlines, stored QA results, `Floorplan.info` areas) and the stored site lookup
(`Site.last`: location, wind rose, facade obstruction). The sun is SketchUp's own for the site. No network call is made by these actions;
run `site_lookup` first (see `PANEL_ACTIONS_SITE.md`). Every action is `(args, &done)` and calls `done.call(ok, text, data)` once; `ok = false` carries a plain sentence.

## Actions
| action | args | writes the model |
|---|---|---|
| `sim_report` | `north_angle` (deg, optional; else the model setting) | no (shadow settings are changed for the calculation and restored) |
| `sim_sun_set` | `date` `YYYY-MM-DD` (default 21 Jun), `time` `HH:MM` local (default 12:00), `north_angle`, `show_shadows` | yes: SketchUp shadow info (latitude, longitude, time zone, north angle, shadow time) |
| `sim_shadow_study` | `dates` `["YYYY-MM-DD"]` (default 21 Mar / 21 Jun / 21 Dec of this year), `hours` `[9,10,...]` or `from_h` / `to_h` / `step_h` (default 9..17 step 1), `mode` `images` (default) / `scenes` / `both`, `folder` (images; default `%TEMP%/ArchitectAI_shadow_study`), `width` (320..3840, default 1280), `north_angle` | `scenes` / `both`: adds scenes `SIM <date> <HH:MM>` (one undo step); images only: no (shadow time restored). Max 60 shots |

Failures (plain sentence, `ok = false`): no house, no site lookup stored, bad date, `step_h` 0, more than 60 shots.

## `sim_report` data
```
site:   {name, lat, lon, utc_offset_h, north_angle, obstruction_used, wind:{annual_from, annual_from_deg, monsoon_from, monsoon_from_deg, winter_from_deg, calm_pct} | null}
areas:  {carpet_m2, carpet_ft2, built_up_m2, built_up_ft2, storeys:[{name, carpet_m2, built_up_m2, rooms}]}          // Floorplan.info totals
rooms:  [{id, name, type, storey, area_m2, area_ft2,
          windows: [{ref, family, glazed, width_mm, height_mm, glazing_m2, openable_m2, compass_deg, orientation (N|E|S|W), orientation_16,
                     wind (windward|side|leeward|null), sun_hours:{"21 Mar"|"21 Jun"|"21 Dec": {open_sky_h, after_obstruction_h}}}],
          daylight: {applies (habitable room), rule, glazing_m2, glazing_to_floor (0..1), pass, score (0..100), grade (good|adequate|poor),
                     direct_sun_h:{date label: hours, all windows}, best_window_winter_h},
          ventilation: {applies, rule, openable_m2, openable_to_floor (0..1), pass, wall_orientations:[..], cross_ventilation,
                        shaft_adjacent (wet rooms), wind:{prevailing_from, prevailing_from_deg, roles:{windward,side,leeward counts}, through_flow (good|inlet only|outlet only|none)}}}]
house:  {daylight_mean_score, habitable_rooms, daylight_pass, glazing_m2, glazing_to_carpet, glazing_by_orientation_m2:{N,E,S,W}, cross_ventilated, sun_dates}
issues: [{scope (room id | "house"), room, id, status (fail|warn), message, fix, source, category?, human_review?}]   // simulation findings + the stored house QA failures merged
summary:{status (pass|warn|fail), fail, warn, pass, rooms}
excluded_openings: [{ref, storey, family, width_mm, counted_as_glazing:false, room_id}]   // unglazed openings, passages, exterior doors: never glazing
interior_windows_ignored: n
notes: [text]
```
Daylight score = 60 x min(ratio / 0.10, 1) + 15 x min((ratio - 0.10) / 0.05, 1) + 25 x min(best window winter sun hours / 2, 1).

### Rules used (planning guidance from the knowledge base, not code compliance)
| id | rule | source in the repo |
|---|---|---|
| SIM-DL-1 | glazing >= 1/10 of the floor of a habitable room (bedroom, living, dining, kitchen, study) | KB `kitchen.window` (ratio 0.1, IN); CI001 hard rule "1/10" and PRO_PROGRESS daylight line; NBC 2016 Part 8 as summarised there |
| SIM-VT-1 | openable area >= 1/20 of the floor of a habitable room | same summary; confirm locally |
| SIM-VT-2 | bath / WC: window or ventilator >= 0.3 m2, or a shaft beside it | KB `bath.ventilation` (0.3 m2) |
| SIM-VT-3 | cross ventilation: openings on two wall orientations (warn) | planning guidance |
| SIM-VT-4 | windows side-on to the prevailing wind (warn) | site wind rose |
| other ids | the house QA rule ids (`validation.py`, stored at build) merged as they are; `error`/`blocker` = fail, rest = warn | `validation.py` |

Glazing only counts for an exterior window with a window part. `open (unglazed)` openings, passages, door frames and doors are listed in `excluded_openings` and add nothing to glazing (an open exterior opening counts for ventilation only).

## `sim_sun_set` data
`site_apply_sun` result plus `{date, time, altitude_deg, compass_azimuth_deg, above_horizon}`.

## `sim_shadow_study` data
`{mode, folder, dates, hours, shots:[{date, time, sun_altitude_deg, sun_compass_deg, above_horizon, image?, scene?}]}`. Shots with `above_horizon: false` are night frames.

## Registration (done by the owner of those files)
- `main.rb` load list (line 6): add `simulation` after `site` and `floorplan` and before `actions` (it uses `Site`, `Floorplan`, `House` at call time only, so after `floorplan` is enough).
- `actions.rb` ~line 964 action name list: add `sim_report sim_sun_set sim_shadow_study`. `NEEDS_UNITS` (~line 934): add `sim_sun_set sim_shadow_study` (they change the model); `sim_report` needs none.
- `commander.rb` catalogue (name => [description, writes_model, schema]), next to `site_lookup`:
  - `'sim_report' => ['Live simulation of the built house for its site: daylight (glazing to floor, orientation, direct sun hours 21 Mar / 21 Jun / 21 Dec), ventilation (openable area, cross ventilation, prevailing wind), carpet and built-up areas, and the house QA rules merged into pass / warn / fail with fixes', false, o('north_angle' => n)]`
  - `'sim_sun_set' => ['Set SketchUp shadows to the site for a date and time (date YYYY-MM-DD, time HH:MM, north_angle)', true, o('date' => t, 'time' => t, 'north_angle' => n)]`
  - `'sim_shadow_study' => ['Hourly shadow study as images or scenes (dates, hours, mode images|scenes|both, folder, width)', true, o('mode' => t, 'folder' => t, 'width' => n)]`

## Known limits
Surrounding buildings enter only through the site lookup's per-facade obstruction (`lost_pct`), not as geometry; the house own overhangs, trees and balconies do not shade the windows in the hours estimate (the shadow images do show them). Openable shares per family are assumptions (casement 0.9, french 0.8, sliding 0.5). Rules are planning guidance: a qualified person confirms against the local bye-laws.
