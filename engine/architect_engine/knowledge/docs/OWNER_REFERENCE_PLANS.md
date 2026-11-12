# Owner's reference plans: what a correct plan looks like (2026-11-12)

The owner shared plans they judge correct, as the benchmark for every generated plan, and will share more. Sizes vary from plan to plan, so these are **patterns, not fixed dimensions**: the generator takes sizes from the brief and the programme.

- **Batch 1 (9 plans):** studied in full in `architectural-cad-bim-automation/docs/knowledge/drawing-reviews/batch_17_owner_reference_plans.md`, which has rules R1-R9 and ten general rules.
- **Batch 2 (20 plans, several repeated from batch 1):** summarised below in my own words. The drawings themselves stay outside Git.

## A. Homes (what the planner uses now)

### Flats

1. **The front door lands in the living-dining room or a small entrance zone beside it**, never in a bedroom passage. The living-dining room is one space: a rectangle, or an L round the kitchen.
2. **One short passage** (3 ft to 5 ft wide, short) leads off the living-dining room to the bedrooms and toilets. It is out of the front door's line of sight, often round a corner.
3. **Toilets cluster.** They sit between the bedrooms or between bedroom and passage, back to back, around a duct, shaft or open-to-sky slot on an outer wall. A common toilet opens off the passage; attached toilets open off their bedrooms. Toilets are about 1.35-1.5 x 2.0-2.45 m; separate WC and bath cells of about 1.05 x 1.65 m each are also used.
4. **Bedrooms take the corners**, with two outer walls where possible. Each has a wardrobe wall, or a dress zone paired with the toilet, between the bedroom and the passage.
5. **The kitchen** is beside the dining end, near the entrance, on an outer wall. A utility, dry area or service slab sits beside it outside.
6. **A balcony opens off the living room**, and sometimes off a bedroom.
7. **Multi-flat floors** are mirrored about a shared core: stair, lift and a 6 ft passage. Each flat's door opens off the core.

### Independent houses on narrow, deep plots (8.75 x 23.5 m, 24 x 45 ft, 43 ft 9 in x 80 ft, 60 x 40 ft)

8. **The front setback** holds parking, a lawn or a garden, and a sit-out or verandah at the entrance.
9. **The sequence from the road:** sit-out, then entrance lobby or foyer, then the drawing room (front), then a central TV lounge or family hall with dining, then the kitchen with its store and utility (rear or side), then the bedrooms.
10. **A side passage, 3 ft 6 in to 5 ft wide,** runs along one side of the house to the bedrooms. Dress and bath pairs sit between each bedroom and the passage.
11. **Open-to-sky slots** (about 3 ft x 5 ft 6 in, or a 2 ft 6 in strip) along the side walls light and ventilate the internal baths, lounge and kitchen. Deep plots have an open court at the rear.
12. **The stair** is next to the entrance lobby or in the centre (the duplex), with the lounge or dining beside it. The upper floor repeats the bedrooms round a lounge hall, with a terrace at the front.
13. **Ground-floor bedroom.** A ground-floor bedroom with its bath sits at the front (narrow plots), or there is a study room with a pooja and wash basin beside the kitchen.
14. **On a corner plot** (two roads), the living hall and car porch face both roads, and the kitchen and dining sit at the back.

### Villas and row houses

15. **The column grid** is about 3.6-4.9 m in houses and 7.6-8.9 m in villa rows.
16. **Each bedroom on the upper floor** has a walk-in closet and a bath. The family lounge has a double-height void over it.

## B. Other building types (for later typologies; not used by the planner yet)

- **Offices:**
  - a central core (lifts, stair, toilets);
  - open workstations along the glazed perimeter;
  - cabins and meeting rooms at the corners or by the core;
  - pantry and server room by the core.
- **Hotels:**
  - double-loaded guest corridors;
  - cores at the bends of an L- or S-shaped block;
  - rooms in 3.6-4 m bays with the bath on the corridor side;
  - a suite has a living room plus a bedroom, with a split bath (WC cell, shower, vanity);
  - balconies on the outer face.
- **Restaurants:**
  - the dining hall on the street front, with the counter at the entrance;
  - the kitchen, grilling area and pantry at the rear;
  - male and female toilets and shower rooms in one band beside the stair;
  - a pump or electrical room in a corner.
- **Malls and mixed use:**
  - shops along every road front and round an atrium with escalators;
  - a driveway round the building;
  - deep ground floors split by a central corridor;
  - godowns behind the shops;
  - flats above, mirrored about the stair core.

## C. Checks the generated plans must pass (from both batches)

| Pattern | How it is checked in the engine |
|---|---|
| Door lands in the living-dining room or an entrance zone; no direct view of a bedroom door or the lobby | `Plan.checks`: "no room opens off the foyer", "front door: no direct view..." |
| Bedrooms off one short passage, never straight off living, dining or kitchen | `Plan.checks` "bedrooms reached without crossing the kitchen..."; the planner keeps circulation at or under 15 % |
| Toilets clustered and ventilated | "every wet room pairs with another or has its own shaft"; "ventilation: every bath without a window has its own shaft" |
| Bedrooms with an outer wall, every habitable room lit | planner hard rule (outer wall); "daylight: glazing >= 1/10 of the floor" |
| Room sizes and proportions in the market range | `plan_quality.measure` against the 825-flat medians |

## D. Gaps the batches show (planner to-do)

- **Balconies:** none are generated off the living room yet.
- **Open-to-sky ducts:** internal baths get a 400 mm shaft, not an open-to-sky slot.
- **Houses:** none of the house sequence (setback, sit-out, foyer, drawing room, lounge, kitchen, side passage to bedrooms) is drawn yet. The planner covers flats only.
- **Multi-flat floors** mirrored about a stair and lift core are not drawn.
- **Kitchen shape:** an L-shaped living-dining round the kitchen is not possible with rectangles only.
