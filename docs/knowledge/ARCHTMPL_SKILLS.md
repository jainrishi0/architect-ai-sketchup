# archtmpl skills inside ARCHITECT AI

23 skills and agents from the archtmpl registry (MIT licence, (c) archtmpl contributors) were distilled into ARCHITECT AI's own
knowledge so the product applies them, not only Claude in chat. The skills deliberately carry no code numbers; this work adds none.
Where a check needs a number it reads India values from `knowledge/rules.json` (`ceil.*`, `room.height_min`, `std.interiors_kitchen.*`,
`std.joinery.wardrobe.*`); otherwise the check is qualitative. Planning guidance, not code compliance.

Where it lives:

- KB chunks: `engine/architect_engine/interior_kb/data/archtmpl_skills.json`, 23 chunks, ids `at-<slug>`, source `archtmpl:<slug>, MIT`, region GUIDE.
  Retrieved by `interior_kb.kb.retrieve()` for the copilot and the AI4 reader. (`knowledge/` is a synced, hash-checked copy and is not edited.)
- Plan checks (advisory, never score-costing when explained): `plan_review.circulation_routes`, `plan_review.wet_room_extract`, called from `plan_review.advisory_checks`.
- Interior checks: `engine/architect_engine/interior_review.py` (`ceiling_check`, `lighting_layers`, `millwork_check`, `review_room`), job `interior.review` in `server.py`.
- Tests: `engine/tests/test_archtmpl.py`.

| Skill / agent | What ARCHITECT AI now does | Where |
|---|---|---|
| circulation-study | Guest and food route (living, dining, kitchen) must not cross a bedroom; no bedroom reached only through another bedroom; both are plan advisories with room names and a fix. The journey list (include waste, laundry, deliveries; trace both directions; count route dependencies) is KB guidance. | `plan_review.circulation_routes` (`adv:public-route`, `adv:bedroom-through-bedroom`); chunk `at-circulation-study` |
| adjacency-matrix | Existing kitchen-dining and toilet-kitchen/dining checks kept; KB now says every required/prohibited pair needs a reason (what travels). | `plan_review.advisory_checks` (existing `adv:kitchen-dining`, `adv:toilet-kitchen`); chunk `at-adjacency-matrix` |
| design-kitchen | Kitchen needs a window or shaft for extract; KB: sequence over triangle, extract before hob, panel load, bin in prep run. | `plan_review.wet_room_extract` (`adv:wet-room-extract`); chunk `at-design-kitchen` |
| design-bathroom | Bathroom needs a window or shaft for extract (alongside the existing wet-stack check); KB: plumbing wall first, door swing, waterproofing, level threshold. | `plan_review.wet_room_extract`; chunk `at-design-bathroom` |
| design-ceiling | Governing crossing (false ceiling, beam or duct) named, remaining height against `room.height_min`, duct needs drop plus `ceil.services_void`, beam deeper than the drop flagged. | `interior_review.ceiling_check`; chunk `at-design-ceiling` |
| design-millwork | Wall unit clearance over counter against `std.interiors_kitchen.wall_unit_gap_mm`; top above everyday reach (proxy: `std.joinery.wardrobe.rod_height_mm`) noted as loft storage; shutter swing into a neighbour or door flagged. | `interior_review.millwork_check`; chunk `at-design-millwork` |
| senior-lighting-consultant (agent) | Ambient, task and accent layers per room type; missing layer reported with a fix. Target lux stays in `std.lighting.target_lux.*`. Not wired into the renderer (render_studio is another team's). | `interior_review.lighting_layers`; chunk `at-senior-lighting-consultant` |
| design-interior | KB only: operation before palette, group by demand, money concentration, base building facts first. | chunk `at-design-interior` |
| interior-architect (agent) | KB only: the one or two risks most likely to bite; India NBC text, not US class names. | chunk `at-interior-architect` |
| residential-architect (agent) | KB only: programme against budget, plan against site, public/private/service, roof. | chunk `at-residential-architect` |
| daylight-study | KB only: plan-stage arithmetic printed per room, no illuminance from arithmetic; existing `plan:daylight` check unchanged. | chunk `at-daylight-study` |
| shadow-study | KB only: latitude/date/time zone, clock vs solar noon, India west-sun and chhajja notes. | chunk `at-shadow-study` |
| view-analysis | KB only: work every opening both ways, borrowed vs protected views, balcony overlooking. | chunk `at-view-analysis` |
| photo-reader | KB only: visible/inferred/assumed marking, never measure from a photo; complements the `design-reader` skill. | chunk `at-photo-reader` |
| sketch-reader | KB only: decided/loose/placeholder sort. | chunk `at-sketch-reader` |
| plan-review | KB only: diagram vs scaled drawing, door swings and level changes, implications not faults; existing scoring unchanged. | chunk `at-plan-review` |
| option-compare | KB only: sourced cells, parallel wording, dated rounds, no unweighted scores. | chunk `at-option-compare` |
| schedule-builder | KB only: columns first, never default a value, two-way reconcile. | chunk `at-schedule-builder` |
| drawing-standards-audit | KB only: sheet index and callouts both ways, report by field and frequency. | chunk `at-drawing-standards-audit` |
| space-program | KB only: sourced targets, show arithmetic, state gaps first. | chunk `at-space-program` |
| design-critic | KB only: six-axis reasons, three to five issues. | chunk `at-design-critic` |
| precedent-critique | KB only: lenses with citations, divergence is a question. | chunk `at-precedent-critique` |
| lessons-learned | KB only: verbatim entries, reuse tags, never delete. | chunk `at-lessons-learned` |

Not wired (and why): render lighting presets (render_studio* is off limits to this change), interior-review wiring into a live design
flow beyond the `interior.review` job (no existing interior review pipeline to extend safely), any numeric daylight or shadow criterion
(the skills require the owner's own code text).

Attribution: MIT licence, archtmpl registry. The distilled text is paraphrase for ARCHITECT AI's own retrieval and checks.
