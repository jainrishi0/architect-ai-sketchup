# Knowledge gap audit and conflict register (Phase 3)

Date: 2026-11-11. Inputs: `SCRIBD_HARVEST_LOG.md`, `SCRIBD_DRAWING_STUDY.md`, `SCRIBD_VISUAL_INSPECTION.md`
(all 480 drawing-only documents), `RULE_STATUS.md` (149 rules), and a web cross-check of the open conflicts.

Planning guidance only, not code compliance. Every value below is tagged by region and source. Conflicting
values are **kept apart by region, never averaged**. Code clauses quoted here come from secondary summaries
(infralens.in, studiomatrx.org, testbook.com); the BIS texts (NBC 2016, IS 732, IS 1742, Harmonised Guidelines
2021) were not available to read in full, so every such value is marked "verify against the standard".

## 1. Conflicts and how the generator treats them

| Topic | Values found (source) | Region split | Generator default (rule id) | Why |
|---|---|---|---|---|
| Switch board height | 915 (894923941); 1200-1370 Indian sets (888002124, 637472843); IS 732 summary 1.3 m; 1200-1400 Philippine sets; Europe 900 | IN vs INTL | 1200-1350, schedule uses 1350 (`elec.switch_height`, changed from 1070-1200) | IS 732 summary and most Indian working sets sit in this band; 915 is an outlier |
| Shower floor drop | 19, 20, 30, 50, 100 (Scribd sets); Indian guides 25-40; UK wet rooms 30-50, above 50 a trip hazard | IN / INTL / GUIDE | 50 (`bath.floor_steps`); full range in `bath.shower_drop_range` | 50 is the upper safe value in both Indian and UK guidance |
| Bathroom threshold drop | 12, one tile, 25; balcony baths 15-25 | IN | 25 dry area (`bath.floor_steps`); range in `bath.threshold_drop` | 25 keeps water in; 12 sets rely on a door-bar |
| Building drain gradient | 100 dia 1 in 57, 150 dia 1 in 100 (IS 1742 per summaries; some say 1 in 60); Philippine sets 2 percent | IN vs INTL | reference only (`plumb.drain_gradient`) | Pipe sizing and slopes are the plumbing engineer's work |
| Refuge floors | 0.3 m2 per occupant, min 15 m2, first at 24 m; interval "every 15 m" vs "every 7th floor" | IN | reference only (`fire.refuge`) | Interval unresolved; NBC Part 4 text must be read |
| Habitable room minimum | 9.5 m2 single / 7.5 m2 each (NBC Part 4 per summaries); one regional text 3 x 3 m (815883500) | IN vs INTL | checked as advice (`room.habitable_min`) | Advice, not a failure, until the clause is verified |
| Kitchen minimum | 5.0 m2 (NBC Part 4 per summaries) | IN | checked as advice (`room.kitchen_min`) | as above |
| Room height | 2750, 2400 air-conditioned (NBC Part 4 per summaries) | IN | reference (`room.height_min`) | Generator's storey and ceiling are user inputs |
| Accessible toilet | 1500 turning circle, door 900 (800 retrofit) | IN | reference (`access.toilet`) | Compartment size and grab-bar heights not confirmed |
| Fixture-unit methods | IS 1172 units differ from UPC/IPC | IN vs INTL-US | not mixed | Never combine IS and US sizing methods |

## 2. New capability added in this phase

- `light.two_fans` (generated): a fan room longer than 5000 gets two fans, one on the centre of each half
  (`archcad.mep.fan_points`). The RCP, the switch board schedule ("2 x FAN + REGULATOR", module count) and the
  electrical load all use the same points. Source: 883442772, 889096937.
- `room.habitable_min` and `room.kitchen_min` are measured on every residential building and reported as advice.
- `elec.switch_height` moved to 1200-1350 with its sources.
- Twelve research rules added as reference (searchable, region-tagged, sourced): `bath.shower_drop_range`,
  `bath.threshold_drop`, `plumb.drain_gradient`, `room.height_min`, `fire.refuge`, `access.toilet`,
  `elec.point_heights`, `toilet.public_cubicle`, `wardrobe.loft_zones`, `kitchen.band_heights`, `rest.area_ratios`,
  `draft.qa_checklist`.

## 3. Remaining gaps (honest list)

| Gap | Status | What closes it |
|---|---|---|
| BIS primary texts (NBC 2016 Parts 3, 4, 8, 9; IS 732; IS 1742; IS 1172; Harmonised Guidelines 2021) | Only secondary summaries read | Owner supplies or approves purchase of the texts; then verify every "per summaries" value |
| Plumbing handbook vol. 4 (914302909) | Front matter only rendered | Legitimate copy |
| 57 reference rules not yet applied | Searchable only | Phase 4 engine applies them where geometry exists (point heights, cubicle sizes, kitchen bands, loft zones) |
| Hotel, resort, office, restaurant standards | Programme ratios and room sizes logged; not enforced | Phase 4 commercial modules |
| HVAC sizing | cfm/ton and room tags are rules of thumb; sizing is load-calculation work | Out of scope; keep as reference |
| Structure | Column/footing schedules seen are project-specific, not design data | Out of scope; engineer |
| International vs Indian conflicts | Kept by region | Region flag in the brief (Phase 4) selects the set |

## 4. Sources used in the web cross-check

- infralens.in: IS 732 summary; IS 1742 Part 1-3 summaries; NBC 2016 refuge area; habitable room minimum.
- studiomatrx.org: wet/dry bathroom zoning, balcony bathrooms, building drainage, accessible bathrooms.
- testbook.com: minimum gradient for 100/150 dia building drains.
- houseyog.com: switchboard height chart (practice, not code).
- divyangjan.depwd.gov.in: Harmonised Guidelines 2021 (front matter only).
