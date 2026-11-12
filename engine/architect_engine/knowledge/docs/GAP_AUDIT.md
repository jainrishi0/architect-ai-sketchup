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

Sixth pass: multi-storey malls ("G+2 shopping mall with 12 shops per floor") and hotels ("5 storey hotel with 80
rooms", "G+3 hotel with 12 rooms per floor"). Mall floors stack on one footprint; upper floors use 6 m2 per person
(fewer public toilets, rooms sized by the ground floor); exit passages become stacked stairs discharging to the street.
Hotels: the ground floor is laid on the guest floors' grid (lifts, stairs, corridor stack) with entrance lobby,
reception, lounge, public toilets by Table 9, banquet hall and restaurant with kitchens; guest rooms numbered 101,
201 ... by floor; floors of 12 rooms or fewer have one guest lift; a guest floor keeps its class size, a store takes any
spare length. Fixes found on recheck: toilet layouts now face the room's real door; dining halls between 4.5 and 9 m
deep get an aisle column line (6 m span limit); the cover sheet lists up to 102 drawings and further list sheets
(A-00A ...) carry the rest; the guestroom-size check infers the class when no programme is passed.

Owner review fixes (2026-11-12): lift shafts take a 1000 landing opening, not a swing door; stacked floor levels add
each floor's own height (3600 hotel ground, 3300 guest floors); the hotel lobby, reception and lounge open into each
other and the corridor; kitchens open to their halls, not the guest corridor; back office and luggage store open from
the lift lobby. Malls: shop units are shells with a 3000 shopfront opening (no racks); lobbies open 3600 wide to the
concourse; a service core with passenger and service lifts (multi-storey), public toilets 4.5 m deep on the concourse,
a service passage and corridor behind them, staff toilets, electrical and plant rooms off the corridor; every wall
on a half-bay grid. Commercial floor plans label the primary grid (lines with a column at both outer walls, no gap
over 6 m); core columns stand off-grid.

Owner review, second round (2026-11-12): public washrooms in hotels and malls are one suite: from the corridor or
concourse a 2200 toilet lobby runs deep and splits into men's and women's washrooms of the same size and an accessible
WC of 2200 x 2400 at its far end; washroom doors open only off the toilet lobby, set deep in it. Toilet fittings are
laid out in the door's own frame (cubicles opposite the door, basins on the door wall clear of the swing, overflow on
the end walls). Hotel ground floor: one lobby with the reception desk (1200 staff space, back office door behind it)
and lounge groups (sofa, table, two armchairs) clear of the entrance and the columns; a lift alcove off the corridor
with the luggage room behind it; no street doors on stairs, back office or luggage room; each hall one exit, each
kitchen one door to its hall and one service door. Malls: no service corridor; staff share the public washrooms (their
fittings counted in, NBC Part 9 Table 15); the electrical room behind the lifts opens from the store.

Owner review, third round (2026-11-12): hotels have three lifts on every floor. West of the core the staff lift opens
into the area behind it (housekeeping on guest floors; on the ground floor the back office, the area under it halved
into luggage room and back office, both opening off the lobby behind and beside the reception desk). The lift lobby
runs vertically from the corridor to the facade; the two guest lifts stand one behind the other on its east wall and
open into it. Banquet halls and restaurants have two doors on the corridor; a single-floor banquet for more than 150
adds one fire exit. Kitchen counters and the cooking line stop clear of the door swings; the hall door sits by the pass,
the service door at the far end. Cabin desks face the door from the far wall. Spare length beside the hotel core widens
the lift lobby instead of stretching a guestroom.

Fourth round (2026-11-12): restaurants and cafes take the same washroom suite as hotels and malls, entered from the
dining hall (waiting, entry and baby change by the entrance, hand-wash in view); the kitchen opens into the dishwash so
the back of house reaches the service door; halls of 150 seats and more get a second exit, 300 and more a goods-in door.
Furniture never stands in a door's swing in any commercial room: dining tables in a doorway are left out, other items
slide along their wall or are left out; kitchen, dishwash and hand-wash fittings go on the longest wall run clear of
doors, the cooking line becoming an island under the hood where store doors take the walls. Narrow hotel floors share
the depth equally between the two guest lift shafts.

Restaurant and cafe redesign (owner review, 2026-11-12): planned front of house to back of house with the guest,
food, dirty-plate and goods streams apart. The dining hall fills the street front, entered directly (restaurants:
host stand and cash at the door; cafes: counter service, an order and pick-up counter at the kitchen hatch with the
cash and a display beside it and the queue kept clear). A guest column beside the hall: waiting lounge, baby change
(100+ seats), an open hand-wash alcove (cafes: basins in the toilet lobby) and the washroom suite turned on its side,
its toilet lobby entered from the hall; washrooms no longer than 6 m (overflow WCs and basins turn along the end walls).
Behind the hall the kitchen (sized by area, 1.6:1, line on a clear wall or an island), the pass at a serving hatch,
the dishwash on the hall side for the dirty-plate return (cafes wash up at a pot-wash sink in the kitchen), stores
off the kitchen; a private dining room takes any extra band width in larger restaurants; back row: goods in (service
door) into the kitchen, office, linen, the staff room and its WC off goods in and never off the kitchen (food hygiene).
Tables are counted to the seats, window rows first, booths along a wide hall's window wall, a service station by the
pass. Halls of 150+ seats get a second exit, 250+ a fire exit by the washrooms. Known limit: cafes under about 25 seats
carry a full NBC washroom suite, so their halls run a little over the area-per-seat range.

Follow-up (2026-11-12): offices and shops use the same washroom suite (a toilet lobby off the open office or sales
floor to men's, women's and accessible); a small office keeps its server room in the front band. Hotel ground floors
get a staff WC (behind the guest lifts, or beside the banquet kitchen off the corridor where the floor is narrow).
Multi-storey malls: an up and a down escalator in the entrance and upper lobbies (shop bands 11.4 m deep for the run);
stairs on floors between the ground and the top are marked UP / DN.

Independent review round (2026-11-12): doors now carry a swing (in or out). Exterior doors of commercial buildings
and accessible WC doors open outward (escape direction; the accessible WC's turning circle stays clear). Restaurants
of 40 seats and more get a second dining-hall exit at the far end. Shops put the sales floor on the street with a
glazed shopfront either side of an 1800 entrance, the cash and wrap counter beside it, and side-wall shelving; shops
with up to 6 staff use one staff WC and an accessible (unisex) WC instead of a full washroom suite. Mall shopfronts
open the whole bay less 300 nibs; concourse end exits are 1800; the street door of a multi-storey mall stands clear of
the escalators. The preferred-span check (3.0-4.5 m) applies to houses only; commercial frames are judged by the 6 m
limit. Not done: separate fire-rated stair enclosures, banquet service doors, accessible hotel guestrooms.

Owner reference plans (2026-11-12, docs/knowledge/drawing-reviews/batch_17_owner_reference_plans.md): measured
against them, generated flats are 1.5-2 times the reference carpet areas, run passages of 7-12.5 m across the plan
(references: one short passage under about 2 m serving the bedrooms and toilets), give a 1BHK an oversized bath
(about 9 m2 against 1.7-3.3 m2), and add dressing rooms the references never have. A trial flat programme with the
reference sizes (combined living / dining, toilets about 3 m2, a dry utility) fitted a 2BHK well (83 m2 gross, toilets
1.6 x 2.1 and 1.6 x 1.75) but made 1BHK kitchens too narrow and 3BHK bedrooms open through each other, so it was not
kept. Next: a compact-flat typology in the layout engine (living / dining across the front, a short bedroom lobby,
wet rooms clustered on one duct) and a multi-flat floor with flats mirrored about a stair and lift core.

Apartment floors (2026-11-12): "apartment floor with 2 / 4 flats per floor" builds 2BHK flats mirrored about a lift,
electrical room, lift lobby and stair (each flat door opens off the lobby into a foyer; toilets beside the core; kitchen
and utility on the outer wall; bedrooms at the back). Four flats: a second pair back to back, its own lift and stair,
the stairs joined by a link, and an open-to-sky court between the pairs; windows (and AC ledges) may open onto a court.
Bedroom-count rules (dining table size, attached baths) count per flat. Not yet: six flats, 1BHK / 3BHK flats, a stilt
or entrance ground floor, stacked floors.

Apartment towers, owner review (2026-11-12): four- and six-flat floors share one lift lobby (four lifts at the core's
middle, a fire stair each side of the lobby spine, ducts only: meters stay on the ground floor). The flats' wet rooms
line the open-to-sky courts, which serve as their duct: living, dining and kitchen (utility beside it) across the
front; bedroom 2 beside a wash area and the common bath; the master suite deepest at the outer corner, entered as
bedroom, then the walk-in through one door, then the bath off the far end of the walk-in.


## Tower floor review points closed (2026-11-12)

- Foyer privacy: the flat door enters facing the foyer's solid wall; the 900 archway to the passage sits off its line of sight, so no bedroom door is seen from the entrance.
- Lift lobby spine widened to 3.2 m.
- Court windows staggered: north-facing windows at one end of their wall, south-facing at the other, so flats across a court do not look straight into each other.
- Furniture rules (all plans): a bed head avoids a wall shared with a bath; a TV wall avoids a stair, lift or duct wall.

## Apartment and hotel completion pass (2026-11-12)

Apartments ("N flats per floor", "1bhk/2bhk/3bhk", "G+n", "stilt", "stilt + n"):
- 1BHK (6.6 x 9.6 m frame, about 59 m2 net) and 3BHK (13.8 x 9.6 m, about 124 m2 net) flats on the same core as the 2BHK. Wet rooms on the courts, bedrooms on the front or outer walls, master deepest with walk-in then bath.
- Two flats a floor of 1 or 3 BHK: one stair between two lifts behind the lobby. Above 15 m: a stair each side of two lifts.
- Courts widen with height (about H/5, never under 3.6 m).
- Ground floor of a block: main entrance door to the lobby. "Stilt": each flat footprint becomes parking with 2.5 x 5 m car bays straight off the front drive; mid-block rows get two-wheeler stands. Stilt columns stand between bays; lining them up with the floors above is left to the structural engineer (stated in the programme).
- Briefs outside the plans (4 BHK, 3 or 5 flats) are drawn at the nearest size and say so in the report warnings.
- Checks: the privacy sightlines now run per flat from each flat's own door. The attached-bath rule runs per flat, for every flat's master bedroom.

Hotels:
- Stairs enclosed: self-closing fire doors from the corridor, opening into the stair. Ground-floor stairs have their own doors straight outside.
- Banquet hall and restaurant doors 1800 double, opening out. Each hall also has a direct exit through its outer wall. Kitchen service door to the hall 1500 (in/out pair).
- One accessible guestroom per floor next to the lifts: 2400-wide bath, 1000 doors.

Open: the core stays 8 m wide (four lifts and a 3.2 m spine); the lift lobby, fire lift and stair pressurisation are for the fire consultant.

## Review rounds with two AI reviewers (2026-11-12)

Four scoring rounds: an architect lens and a drafting/code lens. Scores went from 3-6.5/10 to 7-8.5/10.
- Flats:
  - master larger than bedroom 2;
  - passage 1.2 m clear;
  - closed kitchen with a door;
  - open utility alcove;
  - bath doors open out;
  - walk-in wardrobe on one long wall, its doors at the far ends;
  - basin in the wash area;
  - court-side bedroom windows become high frosted vents when the room has an outer window;
  - 3BHK: bedroom 2 has its own bath, wider dining;
  - fire stairs are flights plus landings (4.4 m), with doors opening into the stair on upper floors.
- Stilt carries the typical floor's exact frame (no transfer). Car bays sit between the columns; stairs discharge to the open stilt; the report gives the parking count and any shortfall.
- Hotel:
  - guest-floor columns that land on ground walls come down; the rest sit on deep beams (span/8, at most 7.5 m) on the party-wall lines, so the halls stay clear;
  - banquet rounds of 8;
  - corridor 1.8 m;
  - accessible room;
  - stairs enclosed with exits outside.
- Drawing:
  - landscape when it fills better;
  - Indian short names in small rooms (M.TOI, C.TOI, DRS, WASH, UTIL, STR);
  - double-leaf doors at 1500 and over;
  - lift cars;
  - stair names on the landing;
  - furniture tags only where they fit;
  - storey names in the title block.
- Still open (reviewers' list):
  - room names sometimes over beds;
  - some kitchens have the hob on a partition;
  - hotel south-row entries too tight for a wardrobe;
  - stilt holds 8 bays for 12 flats (warned);
  - hotel ground still a basic lobby (no restaurant unless asked).

## Review rounds 5-17 (2026-11-13)

Scores from two AI reviewers went from 7-8.5/10 to these final ones:
- Architect: 2BHK 9, 3BHK 9, floor over stilt 9, hotel guest floor 9; stilt 8.5, hotel ground 8.5.
- Drafting reviewer: 2BHK 9, floor over stilt 9; the rest 8-8.5.

Changes in these rounds:
- Label placer:
  - places the exact text it prints;
  - furniture blocks count as solid and columns as obstacles;
  - falls back to the name without the flat letter, then to short Indian forms;
  - small lobbies full of fittings go untagged;
  - one lift-lobby label;
  - stair name on the far wall and the UP/DN note by the flight.
- Doors and fittings:
  - doors hang at the nearer corner;
  - the stair near-landing is as deep as the door leaf;
  - wardrobes keep 300 mm clear of door leaves.
- Hotel structure:
  - every guest-floor column stands on a ground column or a transfer beam (span/8 deep, at most 9 m), with a frame check for unsupported columns above;
  - halls keep columns only at their ends.
- Hotel rooms:
  - all beds head the same way (none head to head);
  - a wardrobe in every room;
  - desk/TV in every room;
  - fire doors on the lift lobby;
  - the main door clear of columns;
  - the accessible WC has a grab rail, the basin out of the turning space and a drawn 1500 circle;
  - a dishwash beside the pot wash.
- Stilt: 8 bays between the carried columns plus a tandem pair in each court (12 for 12 flats); 3 two-wheeler stands per block; a 7 m rear drive.

Still open:
- Stilt: no disabled bay, wheel stops or drawn drive aisle.
- Hotel kitchen: no cold room.
- Hotel stairs: the shaft is longer than the flights.
- Hotel: 42 rooms for 40 asked (reported).
