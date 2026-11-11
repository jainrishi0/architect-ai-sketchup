# Room sizes in real Indian builder flats

Collected 2026-11-09.

**Sample:**
- 825 published unit plans from 356 new projects in 12 cities: Pune, Bengaluru, Mumbai, Thane, Navi Mumbai, Hyderabad, Chennai, Gurgaon, Noida, Delhi, Ahmedabad and Kolkata.
- 117 of those units publish every room with its dimensions, about 2,100 rooms in all.
- Source: the structured data (schema.org FloorPlan) on each project's Squareyards floor-plan page, for example [Belvalkar Parikshit](https://www.squareyards.com/pune-residential-property/belvalkar-parikshit/339388/project/floor-plans).
- Room sizes are the developers' published carpet dimensions.
- Only these statistics are kept here; the raw scrape was not added to the project.

**Notation:**
- "Short × long" gives medians in metres.
- p10 is the 10th percentile and p90 the 90th, in m².

## Unit size and baths

| BHK | Units | Carpet, median (range), sq ft | Baths, median |
|---|---|---|---|
| 1 | 10 | 577 (380–912) | 2 |
| 2 | 44 | 802 (503–2,270) | 2 |
| 3 | 45 | 1,266 (822–3,082) | 3 |
| 4 | 17 | 2,635 (1,580–5,689) | 4 |

## Rooms

| Room | 2BHK short × long, area (p10–p90) | 3BHK | 4BHK |
|---|---|---|---|
| Living | 3.20 × 5.22, 16.6 m² (11.2–23.2) | 3.38 × 5.90, 20.7 m² | 4.05 × 6.00, 28.9 m² |
| Dining (when separate) | 2.46 × 3.73, 9.2 m² | 3.12 × 3.70, 11.4 m² | 3.46 × 4.61, 15.0 m² |
| Kitchen | 2.29 × 3.01, 7.1 m² (5.5–8.3) | 2.49 × 3.33, 8.4 m² (6.6–12.0) | 2.90 × 4.02, 11.4 m² |
| Bedroom | 3.05 × 3.65, 11.1 m² (8.9–14.7) | 3.29 × 3.84, 12.5 m² (8.6–16.6) | 3.35 × 3.96, 13.5 m² |
| Bath | 1.42 × 2.29, 3.2 m² (2.6–4.3), ratio 1.66 | 1.52 × 2.44, 3.7 m² (2.6–4.7), ratio 1.60 | 1.62 × 2.60, 4.2 m² (3.0–5.9), ratio 1.59 |
| Balcony | 1.50 × 3.08, 4.3 m² | 1.52 × 3.35, 4.8 m² | 1.74 × 4.38, 8.2 m² |
| Dry balcony (washing) | 0.92 × 1.80, 1.7 m² | 1.06 × 2.26, 2.4 m² | 1.98 × 2.00, 4.0 m² |
| Utility | 1.08 × 1.77, 2.3 m² | 1.37 × 2.30, 3.5 m² | 1.51 × 2.74, 4.5 m² |
| Foyer | 1.30 × 1.85, 2.5 m² | 1.50 × 2.38, 3.6 m² | 1.51 × 2.31, 4.4 m² |
| Pooja | 1.25 × 2.08, 2.7 m² | 1.29 × 1.94, 2.5 m² | 0.92 × 1.53, 1.4 m² |
| Dress / walk-in | 1.65 × 2.75, 4.5 m² | 1.67 × 2.50, 4.3 m² | 1.70 × 2.15, 3.8 m² |
| Staff room | | 2.00 × 2.24 (1 unit) | 1.83 × 2.45, 4.6 m² |
| Powder room | | | 1.49 × 1.71, 2.5 m² |

1BHK (only 10 units): living 3.21 × 4.87 (14.9 m²), kitchen 1.96 × 2.75 (5.8 m²), bedroom 3.05 × 3.35 (10.5 m²), bath 1.37 × 2.12 (2.7 m²).

## What this changes in the generator

- **Bath ratio:** real baths run up to a short side of about 1.2–1.3 m (p10) and a median ratio of about 1.6. Linear baths reach about 1:2.3 (see DRAWING_REVIEWS H1). The 1.8 cap should become about 2.0, with a 1.2 m minimum short side.
- **Bath modules:**
  - common, 1.5 × 2.4, matches the 3BHK median;
  - attached, 1.8 × 2.4, is above the market median (1.5–1.6 × 2.4–2.6), so it is a comfortable size rather than a typical one;
  - master, 2.1 × 3.0, is luxury sized.
- **Count rule confirmed:** baths ≈ BHK for 2 to 4 BHK. 1BHK flats often have 2 baths (median, small sample).
- **Missing room types:**
  - dry balcony at the kitchen (about 0.9–1.1 × 1.8–2.3);
  - entry foyer (1.3–1.5 × 1.9–2.4);
  - balconies off the living room and bedrooms;
  - walk-in wardrobe (about 1.7 × 2.2–2.75);
  - staff room (about 1.8 × 2.4) in 4BHKs.
- Bedroom, kitchen and living targets already sit within these ranges.
