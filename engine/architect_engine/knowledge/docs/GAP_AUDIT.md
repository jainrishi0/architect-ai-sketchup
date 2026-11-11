# Knowledge gap audit and conflict register (Phase 3)

Date: 2026-11-11. Inputs: `SCRIBD_HARVEST_LOG.md`, `SCRIBD_DRAWING_STUDY.md`, `SCRIBD_VISUAL_INSPECTION.md`
(all 480 drawing-only documents), `RULE_STATUS.md` (149 rules), and a web cross-check of the open conflicts.

Planning guidance only, not code compliance. Every value below is tagged by region and source. Conflicting
values are **kept apart by region, never averaged**. The Indian code values below were checked on 2026-11-11
against the texts themselves: NBC 2016 Vol 1 and 2, IS 732:1989, IS 1742:1983, IS 1172:1993 (Public.Resource.Org
copies on archive.org) and the Harmonised Guidelines 2021 (divyangjan.depwd.gov.in). See "Primary-text check" below.

## 1. Conflicts and how the generator treats them

| Topic | Values found (source) | Region split | Generator default (rule id) | Why |
|---|---|---|---|---|
| Switch board height | 915 (894923941); 1200-1370 Indian sets (888002124, 637472843); IS 732 has no switch-height clause (the 1.3 m summary is wrong); NBC Part 8 cl. 7.2.3 800-1100 in public buildings; Harmonised Guidelines control switches 1200; 1200-1400 Philippine sets; Europe 900 | IN vs INTL | 1200-1350, schedule uses 1350 (`elec.switch_height`, changed from 1070-1200) | Working practice, no BIS clause; most Indian working sets sit in this band; 915 is an outlier |
| Shower floor drop | 19, 20, 30, 50, 100 (Scribd sets); Indian guides 25-40; UK wet rooms 30-50, above 50 a trip hazard | IN / INTL / GUIDE | 50 (`bath.floor_steps`); full range in `bath.shower_drop_range` | 50 is the upper safe value in both Indian and UK guidance |
| Bathroom threshold drop | 12, one tile, 25; balcony baths 15-25 | IN | 25 dry area (`bath.floor_steps`); range in `bath.threshold_drop` | 25 keeps water in; 12 sets rely on a door-bar |
| Building drain gradient | 100 dia 1 in 57, 150 dia 1 in 100 (IS 1742 cl. 4.6.1.2, confirmed; the 1 in 60 summaries are wrong); Philippine sets 2 percent | IN vs INTL | reference only (`plumb.drain_gradient`) | Pipe sizing and slopes are the plumbing engineer's work |
| Refuge floors | 0.3 m2 per occupant, min 15 m2, first at 24 m; interval "every 15 m" vs "every 7th floor" (summaries) | IN | reference only (`fire.refuge`) | Settled by NBC 2016 Part 4 Annex E: about every 15 m above 24 m |
| Habitable room minimum | 9.5 m2 single / 7.5 m2 each (NBC 2016 Part 3 cl. 12.2.2, confirmed; widths 2.4 / 2.1); one regional text 3 x 3 m (815883500) | IN vs INTL | checked as advice (`room.habitable_min`) | Advice, not a failure, the generator does not yet size rooms to it |
| Kitchen minimum | 5.0 m2 (NBC 2016 Part 3 cl. 12.3.2, confirmed; 4.5 with store, 7.5 kitchen-dining) | IN | checked as advice (`room.kitchen_min`) | as above |
| Room height | 2750, 2400 air-conditioned (NBC 2016 Part 3 cl. 12.2.1, confirmed) | IN | reference (`room.height_min`) | Generator's storey and ceiling are user inputs |
| Accessible toilet | 1500 turning circle, door 900 (800 retrofit) | IN | reference (`access.toilet`) | Confirmed against HG 2021 Table 4.1 |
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
| BIS primary texts | Read 2026-11-11 (see below) | Fixture tables for buildings other than offices (Part 9 Tables 2-15) kept in the texts, not yet rules |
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

## Primary-text check (2026-11-11)

Texts downloaded to `A:\AUTO CAD\standards` (outside the repos). Facts are restated in own words with clauses.

| Rule | Summary claim | Primary text says | Result |
|---|---|---|---|
| `room.habitable_min` | 9.5 / 7.5 m2, "NBC Part 4 cl. 5.4" | NBC Part 3 cl. 12.2.2: 9.5 m2 width 2.4 if only one; else 9.5 + 7.5 m2 width 2.1 | value right, clause wrong; widths added |
| `room.kitchen_min` | 5.0 m2, "Part 4" | Part 3 cl. 12.3.2: 5.0 m2 width 1.8; 4.5 with store; kitchen-dining 7.5 width 2.1 | value right; variants added |
| `bath.area_min` | 1.8 m2, powder room 1.3 | Part 3 cl. 12.4.2: bath 1.8 (w 1.2), WC 1.1 (w 0.9), combined 2.8 (w 1.2) | powder 1.3 replaced by WC 1.1; combined 2.8 stored |
| `room.height_min` | 2750 / 2400 AC, "Part 4" | Part 3 cl. 12.2.1, 12.3.1, 12.4.1: 2.75; 2.4 under beam and in AC rooms; bath/WC 2.1 | right; clause and bath height added |
| `fire.refuge` | 0.3 m2/person, min 15 m2, interval disputed | Part 4 Annex E (E-2 d): at 24 m then about every 15 m; +0.9 m2 per 200 for wheelchairs; balcony apartments exempt to 60 m, then every 30 m | dispute settled |
| `plumb.drain_gradient` | 1 in 57 / 1 in 100 | IS 1742 cl. 4.6.1.2 table to 300 dia; floor velocity 0.61 m/s | confirmed; table extended |
| `elec.switch_height` | IS 732 gives 1.3 m | IS 732:1989 has no such clause; NBC Part 8 cl. 7.2.3: 800-1100 in public buildings; HG 2021: 1200 | generator 1200-1350 kept as practice, labelled so |
| `access.toilet` | 1500 circle, door 900 | HG 2021 Table 4.1: room sizes, WC 450-480, grab bars 800, transfer 900 x 1200 | confirmed; detail added |

New reference rules from the texts: `elec.socket_heights`, `elec.socket_schedule`, `elec.geyser_switch`, `room.loft`,
`bath.ventilation`. Still from practice or Scribd sets only (no code clause): point heights, kitchen bands, wardrobe
zones, fan rule, shower drops.

Second pass (same day): `toilet.office_counts` (NBC Part 9 Sec 2 Table 1 = IS 1172 Table 2; the office generator and
its WC check now read it), `san.dwelling_min`, `water.demand` (IS 1172 Table 1) and `room.width_min` (Part 3 widths,
checked as advice on bedrooms, kitchens, baths and WCs). `room.habitable_min` now asks 9.5 m2 of the largest bedroom
and 7.5 m2 of the others. The six test briefs (1-4 BHK) meet every NBC area and width.

Third pass: office and restaurant toilets are now sized and drawn to the counts (WCs, basins, urinals) from NBC Part 9
Sec 2 Table 1 and Table 10 (`toilet.restaurant_counts`); cafes get men's and women's toilets as Table 10 asks. Hotel
guest floors have only en-suite baths, so no public-toilet table applies there; there is no shop generator yet.

Fourth pass: offices under 20 people now get men's and women's toilets too. New shop generator ("shop of 120 sqm",
"retail shop 250 sqm with 10 staff", "showroom of 2000 sqft"): entry with cash counter, customer desk, sales floor with
gondolas on a 2100 grid, store with a service door, staff room and staff toilets by the office scale (NBC Part 9
Table 15 Note 1, `toilet.shop_counts`); an accessible WC from 150 m2. Mall public-toilet counts are stored, not used
(no mall generator). `check_building` now confirms every counted fixture is drawn for any commercial building.

Fifth pass: mall generator ("shopping mall with 12 shops"): concourse, shop shells of 5.7 m bays either side, public
toilets by Table 15 for shoppers at 3 m2 per person (NBC Part 4 Table 3, `fire.occupant_load`), staff toilets by the
staff scale (`toilet.staff_scale`), exit passages every three shops, stairs at both ends; assumed sprinklered (Part 4
Table 7, mercantile over 500 m2), so 45 m travel. Hotel lobby floor ("hotel lobby with 200 seat banquet"): reception,
lounge, back office, public toilets by Table 9 (`toilet.hotel_public_counts`), banquet hall with kitchen and store,
exits from the hall and the lobby. Travel limits for shops and malls follow Part 4 Table 5 (mercantile 30 m, +50 percent
sprinklered). Spans: shop bays stay within the 6 m maximum; the 4.5 m "preferred" span is the residential preference
and stays advice for commercial floors.
