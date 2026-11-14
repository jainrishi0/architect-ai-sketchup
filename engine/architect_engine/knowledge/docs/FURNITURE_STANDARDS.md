# Furniture and space standards for Indian homes (mm)

Purpose: defaults for the CAD plan generator. Replaces the unreadable Time-Saver Standards tables.
All sizes mm, W x D x H (W = along the long/front face, D = depth into the room, H = height).
Region: IN = Indian practice, INTL = international (IKEA/Neufert/NKBA style). Confidence: H high (sources agree), M medium (typical trade values, minor spread), L low (single source or inferred; verify).
Honesty note: only NBC and wardrobe values were re-checked online in this pass (secondary sites); the rest are consolidated trade/Neufert-style values from memory. Items marked L or "verify" need a source check before being called compliant.
Clear zone = free floor needed around the piece in addition to its footprint.

## 1. Beds

### 1.1 Mattress sizes
| Name | IN (W x L) | INTL (W x L) | Conf |
|---|---|---|---|
| Single | 900 x 1900 / 900 x 2000 (3 x 6.25 ft; 3 x 6.5 ft) | UK 900 x 1900; US twin 970 x 1900; IKEA 900 x 2000 | H |
| Three-quarter (small double) | 1070 x 1900 / 1100 x 2000 (3.5 x 6.25 ft) | UK small double 1200 x 1900 | M |
| Double | 1370 x 1900 / 1350 x 1900-2000 (4.5 x 6.25 ft) | UK double 1350 x 1900; US full 1370 x 1900; IKEA 1400 x 2000 | H |
| Queen | 1520-1530 x 1900-2000 (5 ft x 6.25-6.5 ft); common order 1525 x 2000 | US queen 1520 x 2030; UK king 1500 x 2000; IKEA 1600 x 2000; AU queen 1530 x 2030 | H |
| King | 1800-1830 x 1900-2000 (6 ft x 6.25-6.5 ft); common 1830 x 2000 | US king 1930 x 2030; UK super king 1800 x 2000; IKEA 1800/2000 x 2000 | H |
| Super king / California king | rare in IN: 1830 x 2130 or 2000 x 2000 | US Cal king 1830 x 2130; 2000 x 2000 EU | M |

Conflict kept: Indian mattress length is 1900 (6 ft 3 in) in older stock and 2000 (6 ft 6 in) in modern stock. Generator default king 1830 x 2060 and queen 1525 x 2060 are frame-ish or mattress+margin values, not mattress sizes; see 1.2.

### 1.2 Bed frame overall (mattress + allowance)
| Item | Typical | Min | Max | Conf |
|---|---|---|---|---|
| Frame width over mattress | +75 to +150 (box storage bed +100 to +150; platform with side rails +75) | +50 | +200 (upholstered wide-wing) | M |
| Frame length over mattress | +75 to +150 headboard thickness + footboard | +50 (no headboard overhang) | +250 (storage bed with foot bench) | M |
| Example king (1830 x 2000 mattress) | 1980-2000 x 2150-2200 | 1900 x 2050 | 2100 x 2300 | M |
| Example queen (1525 x 2000) | 1675-1700 x 2150-2200 | 1600 x 2050 | 1800 x 2300 | M |
| Example double (1370 x 1900) | 1500-1520 x 2050 | 1450 x 2000 | 1650 x 2200 | M |
| Example single (900 x 2000) | 1000-1050 x 2100-2150 | 950 x 2050 | 1100 x 2200 | M |
| Bed frame height (top of mattress) | 450-550 floor to mattress top; storage bed 500-600 | 350 (low platform) | 700 | M |
| Headboard height above floor | 900-1100 (typical 1000-1100); 1200-1500 tall upholstered; wall panel behind up to 1800-2400 | 750 | 1500 (frame-type), full wall 2700 | M |
| Headboard thickness | 50-100 (upholstered 80-150) | 30 | 200 | M |
| Mattress thickness | 150-200 (foam), 200-300 (pillow top) | 100 | 300 | H |

### 1.3 Side tables / bedside units
| Item | Typical | Min | Max | Conf |
|---|---|---|---|---|
| Bedside table | 400-500 x 350-450 x 500-600 (top level with or 50 below mattress top) | 300 x 300 x 400 | 600 x 450 x 700 | M |
| Floating bedside | 400-450 x 300-350 x 250-300 | 300 | 600 | M |
| Generator default 450 wide | acceptable; INTL norm 400-600 | | | M |
Clear zone in front of a bedside table: 450-600 (door/drawer pull-out).

### 1.4 Bed clearances
| Zone | Min | Comfortable | Note | Conf |
|---|---|---|---|---|
| Each side (where access needed) | 600 | 750-900 | 600 is the min to get in/out; 750 comfortable; wheelchair 900+ | H |
| Foot of bed (passage) | 750 | 900 (to 1000) | 900 to pass; 1200 if a wardrobe door opens at the foot | M |
| One side against wall | 0 allowed in small rooms (kids/guest only) | | master bed should keep both sides | M |
| Bed to wardrobe door (hinged) | 900 | 1000-1100 | see 2 | M |
| Bed to window/AC unit | 150 | | head not directly under AC blow | M |
Generator default 600 each side is the min, not the typical; use 750 for master, 600 for secondary.

## 2. Wardrobes

| Item | Typical | Min | Max | Region | Conf |
|---|---|---|---|---|---|
| Hinged body depth | 550-600 (24 in is the common quote) | 450-500 (shallow/hanging sideways) | 650 | IN | M |
| Sliding body depth | 600-650 (hinged value plus about 50 for the track; one trade guide quotes 26 in) | 550 | 700 | IN | M |
| Conflict | Some guides quote hinged 600 and sliding 600 equal; others 24 in hinged vs 28 in sliding. Keep 600 hinged, 650 sliding as defaults | | | IN | M |
| Hanging space depth needed inside | 500-550 clear for hangers | 450 | | INTL | H |
| Overall height (no loft) | 2100 (7 ft); to ceiling 2400-2700 | 1800 | 2700 | IN | H |
| Loft height | 450-600 (typical 500-600) over a 2100 carcass; loft depth 450-600 (shallower than body allowed) | 350 | 700 | IN | M |
| Total with loft | 2100 + 500-600 = 2600-2700 (matches a 2750-3000 ceiling minus false-ceiling) | | | IN | M |
| Hinged shutter width | 450-600 each (typical 500-550) | 300 | 650 (larger sags) | IN | M |
| Sliding shutter width | 600-1000 each (2-door unit about 1800-2100 wide; 3-door 2400-2700) | 600 | 1200 | IN | M |
| Unit width | 2-door 900-1200; 3-door 1350-1800; 4-door 1800-2400; single shutter 450-600 | 450 | wall to wall up to 3600+ | IN | M |
| Hanging rail height (full-length) | 1700-1800 | | | INTL | M |
| Double hang rail heights | upper 1700, lower 900-1000 | | | INTL | M |
| Drawer (inside) | 150-250 high | | | INTL | M |
| Clear zone in front, hinged | 900 (shutter swing about 500-600 plus standing) | 750 | 1100 | IN | H |
| Clear zone in front, sliding | 600-750 (no swing) | 600 | 900 | IN | H |

### Walk-in closet
| Layout | Min interior | Typical | Conf |
|---|---|---|---|
| Single-wall (one row) | 1000 wide x 2000 long min | 1200 x 2400-3000 | M |
| Two parallel rows | 1500 min (500-550 hang depth x2 plus 600 aisle) | 1800-2100 wide x 2400+ long (aisle 800-900) | H |
| L-shaped | 1500 x 1500 | 2100 x 2400 | M |
| U-shaped | 2100 x 2400 | 2400 x 3000 | M |
| Island (aisle both sides) | 3000 x 3000 | | L |
Aisle min 750; comfortable 900-1000; dresser/island adds 600-900 depth plus 900 aisle each side.

## 3. Dressers, desks, bookshelves, TV units

| Item | Typical W x D x H | Min | Max | Region | Conf |
|---|---|---|---|---|---|
| Dresser / dressing table | 900-1200 x 400-450 x 750-800 (desk height) | 600 x 350 x 740 | 1500 x 500 x 800 | IN | M |
| Dressing mirror | 600-900 wide, 900-1200 high; or full-length 450-600 x 1500-1800 | | | IN | M |
| Dresser stool | 400 x 400 x 450 | | | INTL | M |
| Dresser clear zone | 900 in front (seat pulled out + sit) | 750 | 1000 | INTL | M |
| Chest of drawers | 800-1200 x 450-500 x 800-1100 | 600 x 400 | 1500 x 550 | INTL | M |
| Study desk | 1200 x 600 x 750 (typical IN; generator default 1220 x 610 = 4 ft x 2 ft, fine as a min) | 900 x 500 | 1800 x 800 | IN | M |
| Desk comfortable | 1400-1500 x 700 x 740-760 | | | INTL | H |
| Desk height | 720-760 (adult), kids 600-700 | | | INTL | H |
| Executive/L desk | 1500-1800 x 700-800 plus return 1000-1200 x 500 | | | INTL | M |
| Desk chair | 450-600 x 450-600 x 800-1100 (seat 420-480) | | | INTL | H |
| Chair clear zone behind desk | 900 (pull-out 600-700 plus passing) | 750 | 1000 | INTL | H |
| Bookshelf | 600-900 x 250-350 x 1800-2100 (single shelf 300 deep; large books 350-400) | 600 x 200 | 1200 x 450 | IN/INTL | M |
| Bookshelf clear zone | 750-900 | 600 | | INTL | M |
| Shelf spacing | 250-350 clear for books; 350-400 for large | | | INTL | M |

### TV unit and viewing
| TV size (diag.) | TV body W x H | TV unit length (min / typical) | Viewing distance | Conf |
|---|---|---|---|---|
| 32 in | 720 x 430 | 1200 / 1500 | 1500-2400 | M |
| 43 in | 960 x 560 | 1500 / 1800 | 2000-2700 | M |
| 50 in | 1120 x 650 | 1800 / 2100 | 2300-3200 | M |
| 55 in | 1230 x 710 | 1800 / 2100-2400 | 2500-3500 | M |
| 65 in | 1450 x 830 | 2100 / 2400-2700 | 2800-4000 | M |
| 75 in | 1670 x 960 | 2400 / 2700-3000 | 3200-4500 | M |
Rule: unit length at least TV width + 300-600 (150-300 each side); wall-panel TV up to 2700-3600 with side storage.
Viewing distance rule of thumb: 1.2-2.0 x screen diagonal for 4K; 1.5-2.5 x for HD. Eye height at 1000-1200 above floor seated, TV centre about 1000-1150 from floor.
TV unit depth: 350-450 (low unit), 300 (floating), 450-500 for deep with storage; height 400-500 low, 1800-2400 including wall panel. Region IN, conf M. Bed-facing TV: bottom at 900-1100 from floor (wall mount), conf M.

## 4. Living

| Item | Typical W x D x H | Min | Max | Seat height | Conf |
|---|---|---|---|---|---|
| 1-seater sofa / armchair | 850-950 x 850-950 x 800-900 | 750 x 800 | 1000 x 1000 | 400-450 | M |
| 2-seater | 1400-1600 x 850-950 x 800-900 | 1200 x 800 | 1800 x 1000 | 400-450 | M |
| 3-seater | 1800-2200 x 850-950 x 800-900 | 1650 x 800 | 2400 x 1000 | 400-450 | H |
| 4-seater / large | 2400-2700 x 900-1000 | 2300 | 3000 | | M |
| L-shaped (sofa + chaise) | 2400-3000 x 1500-1700 (chaise arm 1500-1700 deep) | 2100 x 1400 | 3300 x 1800 | | M |
| Sectional / U-shaped | 3000-3600 x 2400-3000 | 2700 x 2100 | 4200 x 3300 | | L |
| Corner sofa piece | 900-1000 square | | | | L |
| Armchair | 750-900 x 800-900 x 800-900 | 650 x 700 | 1000 x 1000 | | M |
| Recliner (closed / open) | 800-950 x 900-1000 closed; open depth 1500-1700 | 750 x 850 | 1000 x 1100 | | M |
| Ottoman / pouf | 400-600 sq or round x 400-450; large 800-1000 x 450 | 350 | 1200 | | M |
| Coffee table | 900-1200 x 500-700 x 400-450 (round dia 700-900) | 600 x 400 | 1500 x 800 | | H |
| Centre table height | 350-450 (about seat height minus 50) | | | | H |
| Side / end table | 400-550 sq or dia x 450-600 | 350 | 700 | | M |
| Console behind sofa | 1200-1800 x 300-400 x 750-850 | | | | M |

Distances (kept as quoted; conflicts shown):
| Rule | Value | Conf |
|---|---|---|
| Sofa to coffee table | 400-450 (INTL guides 350-500) | H |
| Coffee table to TV unit | 1800-3000 viewing, see section 3 | M |
| Circulation path behind seating | 750-900 min, 1000-1200 comfortable | M |
| Walkway between sofa and wall opposite | 900 | M |
| Sofa edge to sofa edge (facing) | 2400-3000 conversation | M |
| Conversation group diameter | 2400-3000 (up to 3600 for large rooms; Neufert-style max for easy talk about 3000) | M |
| Armchair to sofa, L-group | 1200-1800 | L |
| Legs-stretch zone beyond coffee table | 450 | M |
| Living room clear in front of main door | 1000 | M |

## 5. Dining

| Seats | Rectangular table (W x D) | Round | Square | H | Conf |
|---|---|---|---|---|---|
| 2 | 700-900 x 600-700 | dia 600-800 | 700-800 | 740-760 | H |
| 4 | 1000-1200 x 700-900 (IN 1200 x 750 typical) | dia 900-1050 | 900 x 900 | 740-760 | H |
| 6 | 1500-1800 x 800-900 (IN typical 1500-1650 x 900; generator default 1800 x 900 is the upper end) | dia 1200-1350 | 1200-1300 sq (6 tight) | 740-760 | H |
| 8 | 2000-2400 x 900-1000 | dia 1500-1800 | 1500 sq (tight) | 740-760 | M |
| 10 | 2400-3000 x 1000-1100 | dia 1800-2000 | | 740-760 | L |
Per-person width at table: 550-600 min, 600-650 comfortable. Table end seat adds 350-400 overhang.

| Item | Value | Conf |
|---|---|---|
| Dining chair | 400-500 W x 400-500 D x 800-900 H, seat 440-460 | H |
| Bench for 2-3 | 1000-1500 x 350-400 | M |
| Tabletop thickness / leg zone | knee clearance 600-650 under | M |
| Table edge to wall, min (chair pulled, seated) | 760 | H |
| Table edge to wall, person passes behind seated diner | 900-1100 (NKBA: 900 min to 1050 to pass) | H |
| Table edge to wall with sideboard/crockery behind | 1200 (sideboard open: 1200-1400) | M |
| Table to table (between tables) | 1200 | L |
| Crockery unit / sideboard | 900-1800 x 350-450 x 800-900 (low); tall unit 600-1200 x 350-400 x 1800-2100 | M |
| Crockery unit with bar/wash counter | to 2400 wide | L |
| Table clear area total | rectangle plus 760-1100 each side | M |
Generator note: 6-seat dining room clear envelope with default: table plus 1000 each side = about 3800 x 2900 minimum.

## 6. Foyer and service pieces

| Item | Typical W x D x H | Min | Max | Conf |
|---|---|---|---|---|
| Foyer shoe rack (closed) | 900-1200 x 300-400 x 900-1200 (tall cabinet 1800-2100) | 600 x 250 | 1500 x 450 | M |
| Foyer bench | 900-1200 x 350-400 x 450 | 600 | 1500 | M |
| Foyer console | 900-1200 x 300-350 x 750-850 | 600 x 250 | 1500 x 400 | M |
| Foyer min area | 1200 x 1200 (door swing plus person); 1500 x 1500 comfortable | | | M |
| Pooja unit (wall-mounted) | 600-900 x 300-400 x 900-1200 (idol shelf at 1000-1200 from floor, above knee) | 450 x 300 | 1200 x 450 | M |
| Pooja unit (floor standing) | 600-900 x 400-500 x 1500-1800 | | | M |
| Pooja room | 1200 x 1200 min; 1500 x 1800 typical; 1800 x 2100 with seating | 900 x 1200 | | L (traditional, no code) |
| Pooja clear zone | 900-1000 standing / 600 sitting space | | | L |
| Washing machine (front load, 6-8 kg) | 600 x 550-600 x 850 (+50-75 for hoses behind) | | | H |
| Washing machine (top load) | 540-600 x 560-640 x 900-1000 | | | H |
| Washing-machine niche | 700-750 W x 650 D x 900-1000 H (+ top-load lid 1100-1200 free) | | | M |
| Fridge single door (190-250 L) | 550-600 x 600-650 x 1100-1500 | | | H |
| Fridge double door (250-400 L) | 600-700 x 650-700 x 1500-1800 | | | H |
| Fridge side-by-side (550-700 L) | 900-920 x 700-760 x 1750-1800 | | | H |
| Fridge door clear zone | 900-1000 (plus 100 each side vent) | | | M |
| Dishwasher (IN 12-14 place) | 600 x 600 x 850 | | 450 narrow x 600 x 850 | H (INTL same) |
| Microwave (20-30 L) | 450-520 x 350-400 x 260-300 | | | H |
| Built-in oven | 595 x 550-570 x 595 (niche 600 x 550 x 600) | | | H |
| Gas hob / cooktop | 600-750 (4 burner 600-750 x 500) | | 900 for 5 burner | H |
| Utility sink | 600-900 x 500-600 x 850 counter; bowl 450-600 | 450 x 450 | 1200 x 600 | M |
| Utility/wash area | 1200 x 1500 min | | | L |
| Kitchen counter | height 850-900 (IN trend 800-860), depth 550-600; hob counter and sink triangle | | | H |
| Kitchen wall unit | depth 300-350, bottom at 1400-1500 from floor | | | H |
| Kitchen aisle between counters | 1000 min; 1200 comfortable | | | H |

## 7. Kids rooms and guest rooms

| Item | Typical | Min | Max | Conf |
|---|---|---|---|---|
| Kids single bed | 900 x 1900-2000 mattress | 800 x 1800 | | M |
| Bunk bed | mattress 900 x 1900-2000; overall 1000-1050 x 2050-2150 x 1600-1800 (clear between bunks 750-900; top bunk guardrail 160+ above mattress) | 950 x 2000 x 1500 | 1100 x 2200 x 1900 | M |
| Ceiling clearance over top bunk | 900 min above top mattress | 750 | | M |
| Study desk, kids | 900-1200 x 500-600 x 600-720 | 800 x 450 | 1500 x 650 | M |
| Kids chair | seat 350-420 | | | M |
| Kids wardrobe | 900-1500 wide x 500-550 deep, hang rail 1200-1400 | | | M |
| Kids room area | 9.5 m2 min; 10-12 m2 with study, 12-14 with two beds | NBC 9.5 (7.5 if a second room is 9.5) | | M |
| Guest room min | 3000 x 3000 (9 m2): queen 1525 x 2000, side clearance 600 both sides, wardrobe 600 deep sliding | 2700 x 3200 with double bed | | M |
| Guest room typical | 3000 x 3300 to 3300 x 3600 | | | M |
| Guest bed set | queen or double; single sofa-cum-bed alternative | | | M |

## 8. Room minimum and typical sizes

### 8.1 India NBC 2016 (Part 3 development control; Part 4 repeats some items). Official text was not retrievable; secondary sites disagree in places. Verify against BIS before citing.
| Item | NBC value | Conf |
|---|---|---|
| Habitable room, single room | 9.5 m2 min, 2.4 m min width | M |
| Habitable rooms, two or more | one room 9.5 m2, others 7.5 m2; width 2.4 m (2.1 m for the second room is quoted by some sources) | M/L |
| Kitchen | 5.0 m2 min, 1.8 m min width; 4.5 m2 when a separate store room exists (Part 4 cl. 5.4.3 vs Part 3 5.0 conflict) | M |
| Bathroom (separate) | 1.8 m2, 1.2 m width | M |
| WC (separate) | 1.1 m2 (some sources 1.2), 0.9 m width | M |
| Combined bath + WC | 2.8 m2, 1.2 m width | M |
| Habitable ceiling height | 2.75 m min (2.4 m allowed with air-conditioned rooms) | M |
| Kitchen ceiling height | 2.75 m | M |
| Bath/WC ceiling | 2.2 m | M |
| Pantry/store | 3.0 m2 or more | L |
| Window area | min 1/6th of floor area (habitable), ventilation 1/10th of floor area | M |
| Main door | 1000-1050 W x 2100 H typical | M |
| Internal door | 900 W x 2100 H (bedroom); bath 750 x 2100; accessible 900+ | M |

### 8.2 Typical Indian sizes (conf M, trade ranges; ft converted to mm at 304.8)
| Room | 1BHK | 2BHK | 3BHK | 4BHK |
|---|---|---|---|---|
| Master bedroom | 10x12 ft = 3050 x 3650 (min 9x11 = 2750 x 3350) | 11x13 = 3350 x 3950 (min 10x12) | 12x14 = 3650 x 4250 (to 13x15 = 3950 x 4550) | 13x15 to 14x16 = 3950 x 4550 to 4250 x 4900 |
| Bedroom 2 | | 10x11 = 3050 x 3350 (min 9.5x10) | 10x12 = 3050 x 3650 | 11x12 = 3350 x 3650 |
| Bedroom 3 | | | 10x11 = 3050 x 3350 (min 9x10) | 10x12 = 3050 x 3650 |
| Bedroom 4 / guest | | | | 10x11 = 3050 x 3350 |
| Living | 10x14 = 3050 x 4250 (min 3000 x 3600) | 11x15 = 3350 x 4550 | 12x16 = 3650 x 4900 (to 14x18) | 14x18 = 4250 x 5500 (to 16x20) |
| Dining (separate or combined) | combined with living | 8x10 = 2450 x 3050 (or combined) | 10x10 = 3050 x 3050 | 10x12 = 3050 x 3650 |
| Kitchen | 7x9 = 2150 x 2750 (min 5 m2) | 8x10 = 2450 x 3050 | 9x11 = 2750 x 3350 | 10x12 = 3050 x 3650 |
| Master bath | 5x7 = 1500 x 2150 | 5x8 = 1500 x 2450 | 6x9 = 1800 x 2750 | 7x10 = 2150 x 3050 |
| Common bath | 4x7 = 1200 x 2150 | 5x7 | 5x7 | 5x8 |
| Toilet (WC only) | 3x5 = 900 x 1500 min; 4x5 = 1200 x 1500 typical | same | same | same |
| Wardrobe zone in master | 1800-2400 wide | 2100-2700 | 2400-3000 | 3000-3600 + walk-in |
| Balcony | 3x8 = 900 x 2450 | 4x10 = 1200 x 3050 | 5x12 = 1500 x 3650 | 5x14 |
| Foyer / entrance | 4x4 = 1200 x 1200 | 4x5 | 5x6 = 1500 x 1800 | 6x8 |
| Pooja | | 3x3 niche | 4x4 = 1200 x 1200 | 5x5 = 1500 x 1500 |
| Total carpet area | 35-50 m2 | 60-85 m2 | 90-130 m2 | 140-200 m2 |
Owner memory note: past owner reference flats were judged too large; the sizes above are for builder-standard plans and should be treated as upper typical for the owner's drawings. Conf L for the 4BHK column.

## 9. Circulation

| Item | Value | Conf |
|---|---|---|
| Passage in a room, one person | 750-900 | H |
| Corridor/passage between rooms | 900 min, 1000-1200 comfortable | H |
| Two people passing | 1200-1500 | H |
| Accessible corridor (wheelchair) | 1200 min (NBC accessibility 1500 preferred); passing space 1800 | M |
| Wheelchair turning circle | 1500 diameter (1500 x 1500 clear square); 1200 minimum for 90 deg turn | H |
| Door clear opening | 800-900 min; wheelchair 900 min (NBC accessibility 900) | M |
| Door swing clearance | swing radius = leaf width (e.g. 900 x 900 arc); keep arc free of furniture; 100-150 between furniture and open leaf | H |
| Pull side clear next to latch | 300-450 for wheelchair approach | M |
| Staircase width (residential) | 1000 for apartments (NBC Part 4); individual houses 900 allowed in several states (some sources 750 for row housing) - verify per state byelaws | L |
| Stair rise (riser) | 150-190 max 190 (NBC residential 190; ideal 150-175) | H |
| Stair tread | 250 min (NBC residential 250; ideal 270-300) | H |
| Stair formula | 2R + T = 600-640 | M |
| Headroom | 2200 min over stairs (NBC 2200) | M |
| Landing | width = stair width; 1000 min depth | M |
| Handrail | 900-1000 high; balustrade 1000-1200 in terrace/balcony; NBC 1100 for upper floors in some provisions | M |
| Max risers per flight | 12-15 without landing | M |
| Balcony railing | 1000-1100 (NBC 1100 for multi-storey) | M |
| Counter/work aisle | 1000-1200 | H |
| Furniture-to-furniture | 450-600 gap sufficient for sidestepping | M |

## 10. Placement rules (Indian design and Vastu)

| Rule | Detail | Basis |
|---|---|---|
| Bed not visible from the door | Don't place the bed in a straight line from the entrance; offset or screen | Vastu / feng-shui; common IN trade practice |
| Head not under a window | Headboard on a solid wall; windows at sides | Design comfort; common trade practice |
| Head not under a beam | Avoid beam directly over bed or over the head | Vastu |
| No mirror facing the bed | Mirror/dresser glass not reflecting bed; cover or relocate | Vastu |
| Head direction | South (best) or east; West acceptable; avoid north | Vastu |
| Master bedroom location | South-west corner; children's rooms west/north-west; guest room north-west | Vastu |
| Bed not under the toilet wall | Avoid bed head against bath wall (plumbing wall) | Trade practice |
| Wardrobe | On south or west wall; doors open to the north/east | Vastu |
| Pooja | North-east corner; idols facing east or west; not under stairs or next to toilet | Vastu |
| TV in bedroom | Not facing bed head; or in a closed unit | Vastu / trade |
| Dining | West or south-east; table rectangular or square (not round) per some traditions | Vastu (varies) |
| Kitchen | South-east; cook facing east | Vastu |
| Study desk | Facing east or north; back to solid wall | Vastu |
Status: placement rules are guidelines; weight them as soft constraints, not code. Confidence M (consistent across Indian design sites; no authoritative text).

## 11. Summary of conflicts kept side by side
- Wardrobe depth: 550 / 600 hinged vs 600 / 650 sliding; Asian Paints-style guide 24-28 in sliding, 20-24 in hinged.
- Loft depth/height: 450 deep (one guide) vs 600 (about 2 ft, others).
- NBC kitchen: 5.0 m2 (Part 3) vs 4.5 m2 with store (Part 4).
- NBC WC: 1.1 vs 1.2 m2.
- Mattress length: 1900 vs 2000; king INTL 1930 vs IN 1830.
- Stairs width: 1000 apartment vs 900 / 750 individual or row house.

## 12. Sources (consulted or consistent with)
Web check this pass:
- infralens.in NBC 2016 Part 3 summary pages and thumb-rule pages (https://infralens.in/code/NBC-2016-Part-3-2016)
- theconstructor.org standard dimensional building components (secondary)
- Scribd NBC extracts (secondary, unverified)
- Asian Paints Beautiful Homes standard wardrobe dimensions; HomeLane wardrobe design ideas; Nilkamal Homes wardrobe guide; Wakefit wardrobes; Durian, Spacewood, Bonito, Materialdepot, AK Interiors, Interior Company wardrobe guides.
Background knowledge (not re-fetched this pass):
- National Building Code of India 2016 (BIS), Parts 3, 4, 8
- Neufert Architects' Data; Metric Handbook; Time-Saver Standards for Interior Design (content not read; replaced)
- IKEA product dimensions (bed, wardrobe, PAX); NKBA planning guidelines (dining, kitchen clearances)
- Livspace, HomeLane, DesignCafe, Studio Matrx, houseyog published guides (typical Indian trade sizes)
- Accessibility: NBC 2016 Part 3 Annex / Harmonised guidelines India 2021 (turning circle 1500)
Gaps to verify before claiming compliance: exact NBC clauses for room widths, stair widths by occupancy, and handrail height.

## Verification pass (coordinator, 2026-11-14): web-checked values

The first pass above rests mostly on trade knowledge, as its own L/M marks say. These values were checked against
published Indian sources:

| Item | Checked value | Sources | Generator |
|---|---|---|---|
| Queen mattress (IN) | 60 x 78 in = 1525 x 1980 (some brands 60 x 75 / 60 x 80) | Sealy India, Wakefit, King Koil, Studio Matrx | queen 1525 x 2060 incl. headboard: OK |
| King mattress (IN) | 72 x 72 in (1830 x 1830) "standard"; 72 x 78 (1830 x 1980) common; brands differ | Sealy India, King Koil, Kurlon, The Sleep Company | king 1830 x 2060 incl. headboard: OK (72 x 78 + headboard) |
| 6-seat dining | 1500-1800 x 900 (some 900-1000 wide); round 1200-1350 dia | Wakefit, Studio Matrx, Nilkamal, WoodenStreet, Asian Paints | 1800 x 900: top of the range |
| Dining clearances | 900 chair pull-out; 1050 to walk behind a seated diner; 1150-1200 serving side; 760 to a wall with no traffic | Studio Matrx, WoodenStreet, Asian Paints | rule base dining.chair_wall_min 760, passage_behind 915, serve_behind 1050: OK |
| Wardrobe depth | 600 usual (hangers); 600-650 sliding; 400-550 compact | DesignCafe, Asian Paints, Spacewood, Studio Matrx | 600: OK |
| Hinged wardrobe front | at least the shutter width (450-600); 750-900 (30-36 in) comfortable; sliding needs no swing | Studio Matrx, Asian Paints | rule base 750 minimum: OK |
| NBC habitable room | 9.5 m² single room (7.5 m² where two rooms); width 2.4 m in many bye-laws (not found in NBC itself) | InfraLens NBC 2016 summary, local tables | rule base: as recorded |
| NBC kitchen / bath | kitchen 5.0 m², 1.8 wide (some tables 4.5); bath 1.8 m², 1.2 wide | InfraLens NBC 2016 summary | rule base: as recorded |

Summary: the generator's bed, wardrobe and dining sizes, and its dining clearances (rules.json), all sit inside the
published Indian ranges. The official NBC 2016 text was not reachable; the clause numbers
above follow a secondary site that is itself inconsistent.

Sources: kurlon.com mattress-dimensions guide; wakefit.co Indian mattress and dining-table guides; kingkoil.in FAQs;
sealy.in size chart; studiomatrx.org bed, dining and wardrobe guides; nilkamalfurniture.com; woodenstreet.com dining
guides; beautifulhomes.asianpaints.com dining-table and wardrobe guides; designcafe.com wardrobe dimensions;
spacewood.in; infralens.in NBC 2016 Part 3 and thumb rules.
