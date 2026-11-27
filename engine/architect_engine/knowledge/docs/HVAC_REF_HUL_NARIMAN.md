# HVAC reference: HUL corporate office, Nariman Point (owner's reference sheet, page 1)

Source: owner upload, student portfolio sheet "Proposed air conditioning ducting layout for corporate office of
Hindustan Unilever Limited at Nariman Point", L.S. Raheja School of Interior Design, SYGPT. A1 (841 x 594), scale 1:50.
Copy + high-res crops: `A:\AUTO CAD\references\hvac_hul\` (p1_full.png, z_*.png, p1_text.txt). Not committed (third-party).

## System
- Concealed ducted system: **2 Fan Coil Units (Carrier), 15 TR and 16.5 TR = 31.5 TR**, feeding 11 rooms.
- FCU positions: one above the common washrooms (by the north sanitation duct), one above the MD's washroom (by the
  south sanitation duct). Both sit over wet areas, close to the shafts, so the condensate drain is short and service
  noise stays out of work rooms. A **trap door** (dotted line in the legend) in the washroom ceiling gives FCU access.
- **Ring trunk duct** in the corridor ceiling around the central open-plan core (workstations + cubicles); short
  branches run from the ring into each room. Trunk is wide and steps down as branches leave; all turns are radiused
  elbows or 45 deg splits, never sharp tees.
- Server room: **2 x high-wall split AC, Daikin, 1.5 TR each** (redundancy, runs 24 h, kept off the central system).
  Legend product: Daikin Standard series 1 ton 5-star inverter split; IDU 895 x 325 x 375, ODU 825 x 400 x 620 mm.
  ODUs on the outside wall beside the sanitation duct; copper pipe (orange) and drain pipe (blue) run along the wall.
- Record room: **no AC, ceiling fan only (Havells)**.

## Sizing rules written on the sheet
- **1 TR covers about 100 sq ft.**
- **1 collar (supply outlet) supplies 1.5 TR**: every room is given a multiple of 1.5 TR.

## Schedule (area, tonnage, type, brand)
| # | Area | sq ft | TR | Type | Brand | sq ft/TR | collars |
|---|---|---|---|---|---|---|---|
| 1 | Reception + waiting | 332 | 4.5 | Ductable | Carrier | 74 | 3 |
| 2 | Meeting room | 113 | 1.5 | Ductable | Carrier | 75 | 1 |
| 3 | Cubicles + discussion | 277 | 3 | Ductable | Carrier | 92 | 2 |
| 4 | Breakout zone | 270 | 3 | Ductable | Carrier | 90 | 2 |
| 5 | Pantry | 142 | 1.5 | Ductable | Carrier | 95 | 1 |
| 6 | General manager's cabin | 270 | 3 | Ductable | Carrier | 90 | 2 |
| 7 | Workstations | 484 | 6 | Ductable | Carrier | 81 | 4 |
| 8 | Conference room | 241 | 3 | Ductable | Carrier | 80 | 2 |
| 9 | Managing director's cabin | 353 | 3 | Ductable | Carrier | 118 | 2 |
| 10 | Personal assistant | 123 | 1.5 | Ductable | Carrier | 82 | 1 |
| 11 | VIP lounge | 129 | 1.5 | Ductable | Carrier | 86 | 1 |
| 12 | Server room | 142 | 1.5 x 2 | High-wall split | Daikin | - | - |
| 13 | Record room | 125 | - | Fan | Havells | - | - |

Check: ducted area 2,734 sq ft -> 31.5 TR -> 87 sq ft/TR on average (tighter than the 100 sq ft rule because each room
rounds up to whole 1.5 TR collars, and dense rooms - reception, meeting, conference, workstations - get more).
Sum 31.5 TR = 15 + 16.5 TR FCUs exactly.

## Drawing conventions (legend)
- Duct: solid light-blue fill, drawn to width in plan.
- Supply air: blue double arrow pointing into the room; return air: red double arrow pointing out.
- Linear grilles: green line along the room edge / partition (supply and return slots).
- Outdoor unit: pink hatched box; FCU: orange hatched box labelled FCU; high-wall split: rectangle with slot lines;
  fan: circle with three blades.
- Copper pipe orange line, drain pipe blue line, trap door dotted line.
- Every room carries name + area (sq ft); schedule table with symbol column; two notes (1 TR / 100 sq ft, 1 collar =
  1.5 TR); product box for FCU and split; title strip with scale 1:50.

## Placement habits worth copying
- Supply grille and return grille in the same room sit on opposite sides (supply toward the occupied side, return near
  the door / corridor), so air sweeps the room.
- Each cabin gets its own branch (individual control); open plan gets several outlets along its long side.
- Ducts cross the partitions only over doors / corridor zones, avoiding beams; trunk runs where the corridor ceiling
  can drop (false ceiling), rooms keep higher ceilings.
- Wet-area FCUs + shaft-side ODUs keep all water (condensate, drains) out of the dry office.
