# India building bye-laws: knowledge base for the planner

Merged from two research passes (A: Mumbai, Delhi, Bengaluru, Chennai; B: Hyderabad, Kolkata, Pune, Ahmedabad and the national baseline), cross-checked against ChatGPT and Gemini answers. Machine-readable subset: `src/archcad/data/city_rules.json`.

## Read this first

- These are planning values for automated drafts. Confirm every figure with the local authority (current gazette, latest amendment, zone, road and plot facts) before any drawing goes in for approval.
- Each section names the edition that was read. Amendments after that edition were not applied unless said so.
- Confidence: high = read in the primary rule text; medium = official secondary, draft text, garbled extraction, or a derived number; low = aggregator, blog, press or unverified. Only high and medium go into `city_rules.json`.
- Editions actually read:
  - Delhi: UBBL 2016 DDA compendium to 12 Feb 2020; FAR and coverage from MPD-2021 only via a DDA handbook excerpt.
  - Chennai: TNCDBR 2019 base Gazette text (2020, 2022, 2024 amendments not read).
  - Bengaluru: RMP 2015 Zoning Regulations (the in-force plan), read from a published copy, not verified against the official text (IndiaCode and OpenCity were unreachable). The 2025 and 2026 amendments are known from press only. The DRAFT RMP 2031 text is kept for reference only.
  - Mumbai: DCPR 2034 sanctioned English text (MCGM portal, notified 8 May 2018), read 2026-11-13. Later amendments not read.
  - Hyderabad: G.O.Ms.168 of 2012 original text. The March 2026 changes (G.O.Ms.95) come from press only.
  - Kolkata: KMC Building Rules 2009 consolidated copy (2025 Table 3 notification not read).
  - Pune: Maharashtra UDCPR, Dec 2020 sanctioned text (later amendments not read).
  - Ahmedabad: Gujarat CGDCR 2017 Parts II and III (D1 category). Later amendments only partly read.
  - National: TCPO Model Building Bye-Laws 2016 read; NBC 2016 itself is a paid BIS text and was NOT opened. NBC values here are restated through UDCPR or MBBL.
- ChatGPT and Gemini answers are cross-checks only. They are not sources and nothing was promoted on their word.
- Plot band assumed in the research: about 500 to 2,000 m2, road 12 to 18 m, residential apartments (hotel notes are marginal).

Source shorthand in tables: P = primary text read; Sec = official-looking secondary or draft; Agg = aggregator, blog or press.

---

## National baseline (MBBL 2016 / NBC 2016)

| Item | Value | Clause/Table | Source | Confidence |
|---|---|---|---|---|
| High-rise threshold | Above 4 storeys and/or above 15 m; 17.5 m where stilt parking. NBC fire parts also use 15 m (restated via UDCPR) | MBBL cl. 1, 5.1, 4.28 | P (MBBL) | high |
| Stilt | Low-rise 15 m plus 2.5 m for stilt; podium may continue stilt with 3 m setback from plot line | MBBL cl. 4.28, 5.3 | P | medium |
| Stairs: width | Residential 1.0 m; residential hotel 1.5 m; assembly and hospital 2.0 m. Tread 0.25 m, riser 0.19 m, 15 risers per flight | MBBL Table 5.1, 5.4.3 | P | high |
| Stairs: number | MBBL fixes no count; extra stairs follow travel distance (residential 30 m, or 22.5 m for construction types 3-4; +50% if sprinklered) | MBBL 5.4.3, 5.4.5, Table 5.2 | P | medium |
| Lifts | No count in MBBL. States use 15 m (Maharashtra), 12.5 m (Kolkata), 10 m (Gujarat) as the first lift | state texts | P | high (as state values) |
| Fire lift | At least 1.4 m2, 545 kg (8 persons), reaches top within a minute, separate power | MBBL 11.9.2 | P | high |
| Refuge | Above 24 m: 15 m2 or 0.3 m2 per person for two floors; first above 24 m, next above 39 m, then every 15 m (via UDCPR). A blog gives different spacing | UDCPR 9.29.6 (NBC restatement) | P/Agg | medium |
| Fire tender access | Approach road at least 9 m (18 m for multi-storey group housing); 6 m hard open space all round for 45 t engine; gate 6 m, arch 5 m high; 9 m turning radius. All-round space 3 m at 10 m height, 5 m at 15 m, 6 m at 18 m, 7 m at 21 m, 8 m at 24 m, 10 m at 30 m, 16 m at 55 m and above | MBBL 5.1.2, 5.2, Table 4.4 | P | high |
| Parking | Defers to local master plan; benchmark 1.67 to 2 ECS per 100 m2 for some uses. NBC Part 3 figures unconfirmed | MBBL 3.6 | P / Agg | medium (MBBL), low (NBC) |
| Car bay, aisle, ramp | No national value in MBBL | n/a | n/a | unverified |
| Basement | Clear height 2.4 m; ceiling 0.9 to 1.2 m above ground; ventilation 2.5% of floor | MBBL basement clause | P | high |
| Room sizes | Habitable 9.5 m2, width 2.4 m (single room); two rooms 9.5 + 7.5 m2, width 2.1 m. Height 2.75 m (2.4 m under beams or air-conditioned). Kitchen 5.0 m2, width 1.8 m (4.5 m2 with store; 7.5 m2 if dining). Bath 1.8 m2 x 1.2 m; WC 1.1 m2 x 0.9 m; combined 2.8 m2; bath/WC height 2.1 m | MBBL 4.3-4.5 | P | high |
| FSI/FAR, coverage, balcony, open space | Not set nationally (local master plan) | n/a | n/a | unverified |

Pan-India patterns seen across the primary texts (not national law): stilt min 2.4 to 2.5 m; car bay 2.5 x 5.0 m (Gujarat 5.5); ramp 1:8 (Maharashtra, Telangana), 1:7 (Gujarat), 1:6 (Kolkata); fire-engine margin 6 m; visitor parking 5% to 10%.

---

## Mumbai (DCPR 2034, MCGM): sanctioned text read 2026-11-13

Source: the sanctioned DCPR 2034 on the MCGM portal (Chief Engineer (Development Plan), Sanctioned DP2034), notified 8 May 2018, English text layer extracted from the PDF. Later amendments and corrigenda were not read. Redevelopment schemes under reg. 33 have their own parking and margins.

| Item | Value | Clause/Table | Source | Confidence |
|---|---|---|---|---|
| High-rise threshold | More than 32 m above the average surrounding ground. A technical committee reviews buildings above 120 m | reg. 2(75); committee clause not numbered here | P | high |
| Stairs: width | Residential general 1.5 m up to 70 m, 2.0 m above 70 m; row house or duplex internal stair 0.9 m (max 1.2 m). Hotels 1.5 / 2.0 m. Max 12 risers per flight; riser 17.5 cm; tread 25 cm | reg. 37(15), Table 16 | P | high |
| Stairs: number | High-rise residential up to 70 m needs an additional stair, unless travel distance is within reg. 47(3) and no floor exceeds 500 m2. Above 70 m: two enclosed stairs of at least 2.0 m. Two stairs end at ground, as far apart as possible | reg. 47(5)(A) | P | high |
| Corridor | Common corridor widths as stairs (Table 16) | reg. 37(13) | P | high |
| Doors | 0.9 m (bath, WC, store 0.7 m); height 2.0 m | reg. 37(14) | P | high |
| Rooms | Table 14 sets no minimum area for a habitable room; least width 2.4 m; kitchen width 1.8 m (2.1 m in one-room-kitchen flats); multipurpose room 12.5 m2 | reg. 37, Table 14 | P | high |
| Ceiling | Habitable 2.75 m, bath/WC 2.2 m, air-conditioned 2.4 m, measured floor to lowest point of ceiling; max 4.2 m (beyond counts 50% extra FSI); hotels and assembly 3.6 m | reg. 37, Table 15 | P | high |
| Parking floors | Upper parking floors at most 2.4 m below beam soffit; reached by ramp or at least two car lifts up to 200 cars | reg. 37(30) | P | high |
| Car bay | 2.5 x 5.5 m (up to half may be 2.3 x 4.5 m); scooter 3 m2 (least side 1.2 m); transport vehicle 3.75 x 7.5 m | reg. 44(1)(ii) | P | high |
| Parking: count | Per flat by carpet: to 45 m2 1 per 4 flats (or 1 each at the owner's option); 45-60 m2 1 per 2; 60-90 m2 1; above 90 m2 2. Visitors 25%, at least one. A fraction above a half rounds up | reg. 44(2), Table 21 | P | high |
| Refuge | Buildings above 32 m: first at 24 m or the first habitable floor, whichever is higher, then every 7th habitable floor; 4% of the floor area it serves; FSI-free | reg. 48(8) | P | high |
| Podium | Plots of 1,000 m2 or more; podium with ramp up to 32 m total height | reg. 37(31) | P | high |
| FSI/FAR | Zonal (basic) FSI: Island City 1.33, suburbs 1.0. Permissible total by road width (basic + premium + TDR): Island City under 9 m 1.33; 9-12 m 2.0; 12-18 m 2.4; 18-27 m 2.7; 27 m+ 3.0. Suburbs under 9 m 1.0; 9-12 m 2.0; 12-18 m 2.2; 18-27 m 2.4; 27 m+ 2.5. Fungible compensatory area extra (reg. 31(3), not read) | reg. 30, Table 12 | P | high |
| Side and rear margins | Up to 32 m: 3.6 m minimum (residential; 4.5 m commercial), and H/5 on plots up to 1,000 m2 or under 20 m average width or depth, H/4 on larger plots. 32-70 m: H/5 or H/4, at least 6 m, at most 12 m. Above 70 m to 120 m: larger values (up to 16-20 m) in the same table, partly garbled in the text layer | reg. 41(2), Table A | P | high (to 70 m), medium (above) |
| Layout open space | 15% for 1,001-2,500 m2, 20% for 2,501-10,000 m2, 25% above; at least 125 m2; in one place where possible; redevelopment schemes may go to 10% | reg. 27(1) | P | high |

---

## Delhi (UBBL 2016, DDA compendium to 12 Feb 2020, with MPD-2021)

| Item | Value | Clause/Table | Source | Confidence |
|---|---|---|---|---|
| FSI/FAR | Group housing FAR 200 on plots of at least 3,000 m2. UBBL itself defers FAR, coverage and setbacks to MPD/Zonal Plan, so not by road width. Plotted residential: max height 15 m, 17.5 m with stilt, not high-rise | cl. 7.13.1; MPD-2021 via DDA handbook | P / Sec | medium (200); high (cross-reference) |
| Ground coverage | Group housing 33.3%. Plotted table (Annexure VI) not extracted | MPD-2021, DDA handbook | Sec | medium |
| Setbacks | Deferred to MPD/Zonal Plan; high-rise gets enhanced open spaces (values not extracted); up to 40% of setback may be sunk for basement light if fire access stays | cl. 7.13.1, 7.13.3, 7.13.5 | P | high (cross-reference), values unverified |
| High-rise threshold | 15 m and above; Delhi Fire Service clearance; lift mandatory at 15 m; approach road 18 m ROW (7.5 m in redevelopment/village) | cl. 8.0, 7.28, 8.2a | P | high |
| Stilt | Min 2.4 m (beam soffit), max 2.7 m (slab soffit). Plotted: non-habitable stilt under 2.4 m for parking outside FAR but counts to height. Group-housing exclusion not separately confirmed | cl. 7.15.1; plotted cl. vii | P | high (heights); medium (FAR-free) |
| Parking: ECS rule | Group housing 2.0 ECS per 100 m2 built-up. ECS area: open 23 m2, basement 32, stilt 28, podium 28, roof 28, stacked 16, multilevel ramp 30 | MPD-2021; cl. 8.3b-c | Sec / P | medium (2.0), high (areas) |
| Parking: visitor | Not found | n/a | n/a | unverified |
| Car bay and aisle | Not found | n/a | n/a | unverified |
| Ramp slope | 1:10 cars, 1:12 on curves. Width 7.2 m two-way, 4.0 m one-way. Car lift may replace ramp on plots under 3,000 m2 with fire approval | cl. 8.4.7 | P | high |
| Stairs: number, width | Clear width 1.5 m group housing and hotels, 2.0 m assembly/institutional; tread 0.3 m, riser max 0.15 m, 15 risers per flight. Two staircases at 15 m. Corridor 1.5 m single-loaded, 1.8 m double-loaded | cl. 8.4.3 Table 8.1, 7.10.2, 7.11.2 | P | high |
| Lift and fire lift | Lift from 15 m. Fire lift one per 1,200 m2 floor area | cl. 7.28, 9.3.4c | P | high |
| Refuge | Above 24 m: 15 m2 or 0.3 m2 per person, two floors; first above 24 m, then every 15 m above 39 m | cl. 9.3.6 | P | high |
| Fire tender access | Hard surface all round for 45 t: 6 m wide, 9 m radius up to 40 m height; 9 m wide, 12 m radius above 40 m. Gate 6.0 m, arch 5.0 m high | cl. 8.2b-c | P | high |
| Rooms, kitchen, WC, ceiling | Table 7.1 garbled: habitable about 9.5 m2 (flats above 50 m2), about 7.5 m2 (flats up to 50 m2 and second room); width 2.1/2.4 m; height 2.75 m. Kitchen/bath/WC cell mapping unclear. Basement 2.4 m | cl. 7.1.3 Table 7.1, 7.4.1 | P | medium |
| Balcony | Group housing: up to 2.0 m wide FAR-free if fire movement is not blocked. Plotted: up to 1.5 m, wrap-around up to 40% of open area. Double-height terrace about 10 m2, depth 3 m, FAR-free | cl. 7.2.4.1 | P | high |
| Open space | Not in UBBL for group housing (MPD) | n/a | n/a | unverified |

---

## Bengaluru (RMP 2015 Zoning Regulations, published copy): read 2026-11-13

Source: BDA Revised Master Plan 2015, Zoning of Land Use and Regulations (G.O. UDD 540 BEM AA SE 2004, 22 June 2007), read from a published copy because the IndiaCode original and OpenCity both returned gateway errors. The 2025 amendment regulations and the BBMP Building Bye-laws were not read. The generator uses these values (medium confidence). A GPT cross-check (2026-11-13) agreed on stairs, bays and parking, and pointed to the 2025 and 2026 amendments, which press reports confirm in outline.

| Item | Value | Clause/Table | Source | Confidence |
|---|---|---|---|---|
| High-rise threshold | 2007 text: 24 m or more above average ground. Later amendments (press only): 15 m or G+4 (2014), then 21 m or more (Gazette 17 Oct 2026). The generator uses 21 m | definitions, item 25; amendments | P (copy) / Agg | medium |
| Stairs: width | Residential dwellings 1.2 m; row housing (2 storeys) 0.75 m; hotels 1.5 m; educational above 24 m 2.0 m | 9.2, Table 24 | P (copy) | medium |
| Stairs: number | High-rise and special buildings: at least two enclosed stairs, one opening to the outside or an open place of safety. Travel distance 22.5 m residential | 9.2 | P (copy) | medium |
| Stilt | 2007 text: at most 2.4 m, counted in building height; open on all sides; FAR-free. The Aug 2025 amendment raised it (reports differ: 3 m floor to floor and excluded from height, or 4.5 m); no cap applied until the gazette is read | 8.1(a); 2025 amendment | P (copy) / Agg | medium (2007), unverified (2025) |
| Parking in setbacks | Not allowed; if provided, 3.0 m kept free from the building (G+3) or 6.0 m (G+4 and above) | 8.1(b)(ii) | P (copy) | medium |
| Car bay | 2.5 x 5.5 m; lorry 3.5 x 7.5 m | Table 23 | P (copy) | medium |
| Parking: count | Multi-dwelling units by floor area per flat: under 50 m2 1 car per 2 flats; 50-150 m2 1 car; 1 more per 150 m2 when the part exceeds half. Visitors 10% | Table 23 item 13 | P (copy) | medium |
| Earthquake design | G+4 or 15 m and above: NBC and IS 1893 | 9.3 | P (copy) | medium |

## Bengaluru (DRAFT RMP 2031 zoning text, not in force; kept for reference)

Do not use these as RMP 2015 values. Check against the in-force RMP 2015 / current bye-laws before use.

| Item | Value | Clause/Table | Source | Confidence |
|---|---|---|---|---|
| FSI/FAR | Total FAR rises with road width between 1.50 and 2.70 (highest on roads of 30.5 m and up); cell mapping garbled, so no single number taken. Apartments only on sites above 360 m2 (Zone A) or 500 m2 (Zone B) with road at least 12.5 m; road under 9.5 m caps height at 9.5 m or stilt+2 | Draft cl. 5.3, Table 6 | Sec | medium (range), value unmapped |
| Ground coverage | About 75% to 120 m2, 70% to 360, 65% to 750, 60% to 2,000, 50% to 4,000, 40% above (Zone A) | Draft Table 6 | Sec | medium |
| Setbacks | By road (front): about 1.0 m (6 m road), 2.0 (9), 3.5 (12), 4.0 (15), 6.0 (18 m+). By height, plots over 360 m2: up to 15 m 4.0 m all round; 15-18 m 6; 18-21 7; 21-24 8; 24-27 9; 27-30 10; 30-36 11; 36-42 12; 42-48 13; 48-54 14; 54-60 15; above 60 m 16 | Draft Tables 1, 2 | Sec | medium |
| High-rise threshold | 15 m is a break in the setback table; formal definition not read | Draft Table 2 | Sec | low |
| Stilt | FAR-exempt only if open on all sides (enclosed part counts); clear height max 2.7 m; counts to building height | Draft cl. xiii | Sec | medium |
| Parking: ECS rule | 1 car per 2 flats under 50 m2; 1 per flat 50-120 m2; one extra per 120 m2 beyond. Hotels: 1 car per 4 rooms or 50 m2, whichever less; star hotels 1 per 2 rooms plus 1 per 50 m2 non-room | Draft Table 4 | Sec | medium |
| Parking: visitor | 10% | Draft Table 4 | Sec | medium |
| Car bay and aisle | Bay 2.75 x 5.5 m. Drive on setback parking 3.5 m (6 m high-rise). Aisle not read | Draft Table 4, cl. xiv | Sec | medium (bay); aisle unverified |
| Ramp slope | Not read | n/a | n/a | unverified |
| Stairs, lift, fire lift, refuge, fire tender | Not read (live in the bye-laws) | n/a | n/a | unverified |
| Rooms, kitchen, WC, ceiling, balcony | Not read | n/a | n/a | unverified |
| Open space | Sites above 2,000 m2: 10% open/play area (min 200 m2, width 10 m); sites of 10,000 m2+: also 5% civic amenities | Draft cl. 5.3 (v) | Sec | medium |

---

## Chennai (TNCDBR 2019, base Gazette text, G.O. Ms. No. 18, 4 Feb 2019)

| Item | Value | Clause/Table | Source | Confidence |
|---|---|---|---|---|
| FSI/FAR | Normal 2.0 up to 18.30 m. Premium (Rule 49): +30% of normal on roads 9-12 m, +40% on 12-18 m, +50% on 18 m+, charged at 50% of guideline value (40% for high-rise). High-rise normal 2.0 / 2.5 / 3.25 on 12 / 15 / 18 m roads. Max 3.0 for non-high-rise on 18 m+ road is derived | Rules 35, 39(2)-(3), 49 | P | high (base); medium (derived max) |
| Ground coverage | High-rise max 50%. Non-high-rise not read | Rule 39 table | P | high (high-rise) |
| Setbacks | Non-high-rise (over 16 units, up to 18.3 m): front 3.0 m (road 9-18 m), 4.5 (18-30.5), 6.0 (over 30.5); side/rear 1.0 m to 7 m height, 1.5 to 12 m, 2.5 to 16 m, 3.0 to 18.3 m; gap between blocks 3 m (to 12 m) or 6 m (to 18.3 m). High-rise: 7 m all round to 30 m, then +1 m per 6 m extra, cap 20 m. Public buildings and star hotels at least 6 m | Rule 35(1)(b), Rule 39(3) | P | high |
| High-rise threshold | Above 18.30 m (later amendment reportedly 19.5 m, not read). Needs NBC 2016 compliance, fire NOC, standby generator | Rules 35, 39(10)-(11) | P / Agg | high (base); low (amendment) |
| Stilt | Parking stilt must stay unenclosed or it counts in FSI; stilt floor and its stair/lift rooms excluded from FSI and coverage. Height not found | Rules 29(2),(5), 35(10) | P | high |
| Parking: ECS rule | Up to 25 m2 none; 25-50 m2 one 2-wheeler; 50-75 m2 one car per 2 flats plus 2-wheeler per flat; above 75 m2 one car per 75 m2 floor area. Starred hotels over 50 rooms: 1 car per 4 rooms + 1 per 100 m2 non-room + 2-wheeler per 50 m2 | Annexure IV Part I | P | high |
| Parking: visitor | +10% when more than 6 flats | Annexure IV Part I | P | high |
| Car bay, aisle | Bay not found. Internal access way 7.2 m clear, within 50 m of every block, open to sky | Rules 35(1)(9), 39(6) | P | high (access way); bay unverified |
| Ramp slope | Not found. Basement top at most 1.2 m above ground, headroom 2.4 m | Rule 39(8) | P | high (basement); ramp unverified |
| Stairs, lift, refuge | Width and refuge not set; NBC 2016 applies. Corridor min 1.0 m residential, 1.5 m hotels | Rules 42, 39(10) | P | high |
| Fire tender access | 7.2 m internal way; fire NOC for high-rise; basement slab under circulation designed for fire vehicle load | Rule 39(6),(8)(d),(11) | P | high |
| Rooms, kitchen, WC, ceiling | Habitable 7.5 m2, width 2.4 m, height 2.75 m (2.5 m under duct). Kitchen 5.0 m2 width 1.8 m (4.5 m2 with store; 7.5 m2 width 2.1 m if dining), 2.75 m. Bath 1.4 m2 x 1.0 m; WC 1.0 m2 x 0.9 m; combined 2.4 m2 x 1.2 m; height 2.1 m | Rule 52(5)-(7) | P | high |
| Balcony | Sunshade up to 0.6 m in setbacks (non-high-rise); high-rise setbacks free of sunshade/balcony. Balcony FSI exemption not found | Rules 28, 39(4) | P | high (setback); FSI unverified |
| Open space | None up to 3,000 m2. 3,000-10,000 m2: 10% of area above first 3,000 m2 or payment of guideline value (min 100 m2, width 10 m). Above 10,000 m2: 10%, no payment | Rule 41 | P | high |

---

## Hyderabad (G.O.Ms.168 of 2012, AP Building Rules 2012 as retained by Telangana)

| Item | Value | Clause/Table | Source | Confidence |
|---|---|---|---|---|
| FSI/FAR | No FSI table in the 2012 text; envelope comes from setbacks and height caps. TDR is the add-on (rule 17). 2026 TDR changes from press only | Rule 17 | P / Agg | high (no FSI in text); low (2026) |
| Ground coverage | Not stated as a percentage; whatever fits inside setbacks | n/a | P | medium |
| Setbacks | Non-high-rise (below 18 m incl. stilt): front by road 3 m (to 12 m), 4 (12-18), 5 (18-24), 6 (24-30), 7.5 (above 30). Sides by plot size and height, e.g. 1,000-1,500 m2: 3.5 / 4.0 / 5.0 m. High-rise (Table IV): up to 21 m road 12 m and 7 m all round; 21-24 m 8; 24-27 9; 27-30 10; 30-35 11; 35-40 12; 40-45 13; 45-50 14; 50-55 16 | Rule 5 Table III, rule 7 Table IV | P | medium-high (Table III column alignment garbled); high (Table IV) |
| High-rise threshold | 18 m or more (2012). Press says 21 m from March 2026. Extras: min plot 2,000 m2, fire NOC, extra fire-escape stair and lift, 2 m green strip | Rule 7, 15(b) | P / Agg | high (2012); medium (2026) |
| Stilt | Stilt floor for parking excluded from permissible height; min 2.5 m (4.5 m for mechanical lift parking); 25 m2 for watchman room and 2 WCs. FSI-free is n/a (no FSI) | Rule 5(c), 13(c) | P | high |
| Parking: ECS rule | No per-flat ECS. Parking area as % of built-up: GHMC apartments 30%, other HMDA 20%; hotels GHMC 40% | Rule 13 Table-V | P | medium (column mapping inferred) |
| Parking: visitor | Min 10% of Table-V parking; may sit in side/rear setbacks wider than 6 m | Rule 13(c)(xii) | P | high |
| Car bay, aisle | Bay not stated. Driveway min 4.5 m. Stilt pillars keep 3.6 m clear where setback under 4.6 m | Rule 13(c) | P | high (aisle) |
| Ramp slope | 1 in 8; two ramps min 3.6 m or one min 5.4 m; not in mandatory setbacks. Multi-level parking only on plots of 750 m2+ | Rule 13(c) | P | high |
| Stairs, lift, fire lift, refuge | Defers to NBC (2005 in the text). High-rise needs an extra fire-escape stair and lift | Rule 15 | P | high (defers); numbers unverified |
| Fire tender access | 7 m kept for fire vehicles at side/rear ramps; 7 m service road on 30 m+ roads. Road widths: 9 m (up to 5 floors), 12 m (high-rise to 24 m), 18 m (24-30 m), 24 m (above 30 m) | Rule 13(c), Table II | P | high |
| Rooms, kitchen, WC, ceiling | Not stated; defers to NBC | Rule 15(a)(vi) | P | high (defers) |
| Balcony | Non-high-rise: no balcony into mandatory setbacks, chajja 0.6 m only. High-rise: balcony up to 2 m from 6 m height upward | Rules 6, 7(a)(xiv) | P | high |
| Open space | High-rise: 10% of site as organised open space (min 3 m wide, pockets 50 m2). Group housing 100+ units: 3% of built-up for amenities | Rule 7 | P | high |

---

## Kolkata (KMC Building Rules 2009, consolidated)

| Item | Value | Clause/Table | Source | Confidence |
|---|---|---|---|---|
| FSI/FAR | One value by average road width (residential): 2.4-3.5 m 1.25; 3.5-7 m 1.75; 7-9 m 2.00; 9-15 m 2.25; 15-20 m 2.50; 20-24 m 2.75; above 24 m 3.00. Bonuses (not combinable): green +10%; mass housing etc. +15%; near metro +15 to 20%; heritage up to +0.5. Hotel column lower by 0.25 (not confirmed which column) | Rule 69 Table 3, 69A | P | high (apartments); low-medium (hotel) |
| Ground coverage | 60% to 200 m2, 50% from 500 m2 (interpolated), 45% above 5,000 m2; +10% or +15% for parking/services on 3,000+ m2. Hotel (business/assembly) 40% | Rule 70 Table 4 | P | high |
| Setbacks | By height, residential (front/side/side/rear): to 7 m 1.2/1.2/1.2/2.0; to 10 m 1.2/1.2/1.2/3.0; to 12.5 m 1.2/1.2/1.5/3.0; to 15.5 m 2.0/1.5/2.5/4.0; to 20 m 3.5/4.0/4.0/5.0; to 25.5 m 5/5/5/6.5; to 40 m 6/6.5/6.5/8.5; to 60 m 8/8/8/10. Block gap 7 m if both above 15.5 m | Rules 62, 66 | P | high |
| Height limit | By access width: 5-7 m road 12.5 m; 7-9 m 20 m; 9-12 m 40 m; 12-15 m 60 m; above 15 m none | Rule 74 Table 5 | P | high |
| High-rise threshold | Fire provisions from 15.5 m. Two stairs above 20 m. Lifts: one above 12.5 m, two above 20 m with 1,000 m2 floor | Rules 110, 123-126, 129 | P | high |
| Stilt | No stilt-specific rule; ground/basement parking excluded from FAR within per-car caps (25 m2 ground, 35-40 m2 elsewhere). Car space headroom 2.2 m | Rules 69, 77, 105 | P | medium |
| Parking: ECS rule | Per flat floor area: under 50 m2 none for first 5 then 1 per 6; 50-75 m2 none for first 3 then 1 per 4; 75-100 m2 1 per 2; 100 m2+ 1 per 100 m2. Star hotels 1 per 2 rooms; others 1 per 4 | Rule 78 Table 6 | P | high |
| Parking: visitor | None in the rules | n/a | P | high (absent) |
| Car bay and aisle | Bay 2.5 x 5 m (12.5 m2). Driveway 4.0 m (5 m trucks) | Rules 77, 80 | P | high |
| Ramp slope | Basement ramp min 4.0 m, 1 in 6; one ramp if basement under 1,000 m2, two above. Basement height min 2.1 m | Rules 80, 118 | P | high |
| Stairs: number, width | Residential width 1.0-1.2 m to 10 m; 1.35 m for 10-15.5 m; 1.25 m (with 2 stairs) from 15.5 m. Count: 1 to about 12.5 m, 2 above 15.5 m, mandatory above 20 m. Travel distance 22.5 m. Table garbled | Rules 125-127 Table 8A | P | medium |
| Lift, fire lift, refuge | Lift thresholds above. No refuge or fire-lift spec; defers to NBC and WB Fire Services Act | Rules 128-129 | P | high (defers) |
| Fire tender access | Clear drive on open space 4 m (to 15.5 m), 5 m (to 25.5 m), 6 m (above); porch/canopy must leave movement; internal roads min 4 m | Rules 68, 80, 81, 118 | P | high |
| Rooms, kitchen, WC, ceiling | Habitable 6 m2, width 2.4 m, height 2.9 m. Kitchen 4.5 m2, width 1.5 m, height 2.5 m (9.5 m2 if eating). Bath 1.8 m2 x 1.2 m; WC 1.2 m2 x 1.0 m; combined 2.6 m2; bath height 2.1 m | Rules 106-109 | P | high |
| Balcony | No separate rule. Chajja, cornice, fins up to 0.6 m at 2.5 m+ above ground; porch up to 15 m2 | Rule 68 | P | medium |
| Open space | No recreation percentage found. Courtyard min side 30% of height or 3 m | Rules 67, 144 | P | medium |

---

## Pune (Maharashtra UDCPR 2020, sanctioned Dec 2020 text)

| Item | Value | Clause/Table | Source | Confidence |
|---|---|---|---|---|
| FSI/FAR | Outside congested area (Table 6G): road under 9 m 1.10 only; 9-12 m 2.00 total; 12-15 m 2.25; 15-24 m 2.50; 24-30 m 2.75; 30 m+ 3.00 (basic 1.10 + premium 0.50 + TDR). Congested (6A): below 9 m 1.50; 9-18 m 2.60; 18-30 m 2.80; 30 m+ 3.00. Ancillary FSI extra: up to 60% of FSI granted (80% non-residential) | Tables 6G, 6A; 6.1.1 | P | high |
| Ground coverage | No percentage cap found for apartments | UDCPR | P | medium |
| Setbacks | Table 6-D (outside congested): road 30 m+, plot 450 m2+: front 6.0 m (class A/B/C corporations) or 4.5, side/rear 3.0 m up to 15 m height; 15-30 m road rows only roughly read. Taller: side/rear H/5, cap 12 m. Parking floor up to 6 m excluded from height | Tables 6B, 6C, 6-D; 6.2.3 | P | medium (6-D rows); high (6.2.3) |
| High-rise threshold | "Special building" above 24 m: 6 m hard margins all round for 45 t engine, 12 m main street, gate 6 m / 4.5 m headroom, two stairs, 2 lifts, refuge, fire NOC. Lift from 15 m | 1.3, 3.3.9, 9.28.7 | P | high |
| Stilt | Stilt/podium/basement/upper parking excluded from FSI. Min 2.4 m under beam; stack parking up to 4.5 m; floors up to 6 m not counted in height | 6.8(ii), 8.1.1 | P | high |
| Parking: ECS rule | Carpet per flat: 150 m2+ 2 cars; 80-150 m2 1 car; 40-80 m2 1 car per 2 flats; 30-40 m2 1 car per 2 flats; under 30 m2 none; plus scooters. Pune city factor 1.00. Hotels 1 car per 5 rooms | Tables 8B, 8C | P | high |
| Parking: visitor | Extra 5% | Table 8B | P | high |
| Car bay and aisle | Car 2.5 x 5 m (up to half 2.3 x 4.5 m); scooter 1.0 x 2.0 m; drive 3.0 m cars | 8.1.1 | P | high |
| Ramp slope | Two ramps of 3 m at no steeper than 1:8, or one of 6 m. Basement min 2.4 m under beam | 8.1.1, 9.12 | P | high |
| Stairs: number, width | One stair; special buildings two (one fire escape). Width 1.00 m to 15 m, 1.20 m to 24 m, 1.50 m above; hotel 1.50 m. Travel distance 22.5 m residential | Tables 9D, 9G | P | high |
| Lift, fire lift, refuge | Lift above 15 m, two above 24 m. Fire lift from 15 m (8-person). Refuge above 24 m: 15 m2 or 0.3 m2 per person, two floors; first above 24 m, then above 39 m and every 15 m | 9.27, 9.29.6-9.29.9 | P | high |
| Fire tender access | 6 m hard margins all round for special buildings; gate 6 m clear, 4.5 m headroom | 3.3.9, 9.12, 9.30 | P | high |
| Rooms, kitchen, WC, ceiling | Room area/width left to owner. Height 2.75 m (2.4 m air-conditioned; 3.0 m 3-star+ hotels). Bath 1.0 x 1.2 m; WC 0.9 x 0.9 m; combined 1.5 m2; height 2.1 m | 9.2-9.4, Table 9A | P | high |
| Balcony | 1-2 m wide; open balconies count in FSI measurement in this edition; margin rules at 24 m+ (6 m / 4.5 m). Chajja 0.75 m | 9.14, 6.6, 6.7 | P | high (this edition) |
| Open space | 10% recreational open space for developments of 0.4 ha (4,000 m2) or more; none for smaller plots | 3.4 | P | high |

---

## Ahmedabad (Gujarat CGDCR 2017, D1 category)

| Item | Value | Clause/Table | Source | Confidence |
|---|---|---|---|---|
| FSI/FAR | Zone R1: free 1.8 + chargeable 0.9 (40% of jantri) = 2.7. R2: 1.2 + 0.6 = 1.8. Gamtal/core: 2.0. Corridor bands (Surat shows 3.6 to 4.0) and a 5.4 tall-building cap are secondary only | Part II Table 6.5 | P / Agg | high (base zones); low-medium (corridor) |
| Ground coverage | No overall percentage for apartments; governed by margins | Part II | P | medium |
| Setbacks | Road-side by road width: to 9 m 2.5; 9-15 3.0; 15-18 4.5; 18-30 6.0; 30-45 7.5; 45 m+ 9.0; special buildings 12.0. Rear/side by height: to 16.5 m 3.0; to 25 m 4.0 (3.0 for plots to 750 m2); to 45 m 6.0; above 8.0. Between buildings 4.5 / 6 / 9 / 12 m | Tables 6.24-6.26, 6.25 | P | high |
| Height by road | Under 9 m 10 m; 9-12 m 16.5 m; 12-18 m 30 m; 18-36 m 45 m (70 m in high-density); 36 m+ 70 m | Table 6.23 | P | high |
| High-rise threshold | Fire lift and special rules above 25 m; tall-building chapter above 100 m. "Special building" definition (Part I) not read | Part II, III | P | medium |
| Stilt (hollow plinth) | Clear height min 3.0 m, max 3.5 m. Parking excluded from FSI. Up to 16.5 m2 services allowed | Part III 13.1.5; Part II 6.3.2 | P | high |
| Parking: ECS rule | Apartments: parking area equals 20% of utilised FSI; at least 50% must be cars; stacked counted 1.5x. Hospitality 30% / 40% / 50% by plot size | Part II Table 6.44 | P | high |
| Parking: visitor | 10% of required (half at ground level); hospitality 20% | Table 6.44 | P | high |
| Car bay and aisle | Bay 2.5 x 5.5 m. Aisle 3.0 m single-sided, 5.5 m double-sided. Clear height 2.6 m | Part III 13.1.14, 13.2 | P | high |
| Ramp slope | 1:7; width 3.0 m, 4.5 m level platform each end. Basement to 750 m2 one 3.0 m ramp; above, one 6.0 m or two 3.25 m | Part III 13.1.14 | P | high |
| Stairs: number, width | Dwelling-3: to 12 m 1.2 m; 12-25 m 1.5 m; above 25 m 2.0 m. Two 1.5 m stairs may replace one 2.0 m. Count not fixed. Travel distance 30 m | Part III 13.1.13 Table 13.2 | P | medium (table garbled) |
| Lift, fire lift | One lift above 10 m or per 30 dwellings; two above 25 m; one fire lift above 25 m | Part III 13.12 | P | high |
| Refuge | Not in Part II/III; follows Gujarat Fire Regulations 2016 / NBC | Part III | n/a | unverified |
| Fire tender access | 4.5 m clear strip around ramps/ground parking; porch 4.5 m; special-building margin 12 m; internal approach roads widen with length (9 m residential at 150-450 m) | Part II 6.7, 6.17 Table 6.46 | P | medium |
| Rooms, kitchen, WC, ceiling | No minimum room, kitchen or WC area found. Habitable ceiling 2.9 m; service spaces 2.1 m; sloping roof 2.2 m | Part III 13.1.5-13.1.9 | P | high (heights); areas unverified |
| Balcony | Sun-breakers/weather sheds up to 0.6 m in margins at 2.4 m height. General apartment balcony rule not found | Part II 6.7 | P | medium |
| Open space | Common plot 10% for units 2,000 m2+ (8% gamtal/core); smaller units with buildings above 25 m: 10% or 200 m2, whichever more. Min 200 m2, no side under 10 m | Part II 6.17.5 Table 6.49 | P | high |

---

## Cross-check with ChatGPT and Gemini

Method: GPT and Gemini answers were assumed for a 1,000-2,000 m2 plot on 12-18 m road. Where I say "primary", it means the research read the rule text. "Both AIs agree, no primary" means the agreement is not evidence; the value stays at its research confidence and is not promoted.

### Disagreements

| City / item | Research value | GPT value | Gemini value | Backed by primary text |
|---|---|---|---|---|
| Delhi: stilt height | min 2.4 m (beam), max 2.7 m (slab) | Not given | Max 2.4 m | Research (UBBL cl. 7.15.1). Gemini wrong as max |
| Delhi: stilt FSI-free | Yes for plotted (medium); group housing unconfirmed | Yes | Yes | Research (plotted); both agree |
| Delhi: room size | About 9.5 m2 (flats above 50 m2) / 7.5 m2 (small flats), width 2.1/2.4, height 2.75 (medium, garbled) | Not sure | 9.5 m2 / 2.4 m / 2.75 m | Research partly; Gemini matches only the larger-flat row |
| Delhi: bay | Not found | Not sure | 2.5 x 5.0 m | Neither; Gemini unverified |
| Delhi: setbacks | Deferred to MPD; values not extracted | Not sure | Front 6 m; side/rear H/3 max 16 m | None; Gemini unverified |
| Delhi: ECS areas for Ahmedabad | n/a (Delhi UBBL 8.3b-c gives open 23, basement 32, stilt 28, podium 28, stacked 16, multilevel 30 m2) | Assigns the same ECS areas (32/28/23/30/16) to Ahmedabad CGDCR | Not given | Research. GPT misattributes Delhi UBBL numbers to Ahmedabad |
| Delhi: group housing for 1,000-2,000 m2 | FAR 200 needs plots of 3,000 m2+ | "Not applicable to this plot size" | Base FAR 200 | Research and GPT agree; Gemini ignores the plot-size condition |
| Mumbai: FSI | Base about 1.33 / 1.00 (low); premium by road | 1.00 suburbs, 2.20 permissible, 2.97 with fungible; island 1.33 / 1.70 / 2.30 | Base 1.0, max up to 2.7 | Not yet extracted from the DCPR text; still low |
| Mumbai: high-rise 32 m | Above 32 m (low) | Above 32 m | > 32 m | SUPERSEDED 2026-11-13: DCPR 2034 primary text now read; see the Mumbai section |
| Mumbai: setback | H/4, min 3.6 m on large plots (low) | H/5 min 3.6 (smaller plot) or H/4 (larger) | H/4, min 3.6 m | Not yet extracted from the DCPR text; still low |
| Mumbai: car bay | 2.5 x 5.5 m (blog) | Not sure | 2.5 x 5.5 m | SUPERSEDED 2026-11-13: DCPR 2034 primary text now read; see the Mumbai section |
| Mumbai: stilt, stairs, room | Unverified | Not sure | Stilt 2.4 m FSI-free; stairs 1.5 m (2 if above 24 m); room 9.5 m2 / 2.4 / 2.75 | SUPERSEDED 2026-11-13: DCPR 2034 primary text now read; see the Mumbai section |
| Bengaluru: ground coverage | 65% to 750 m2, 60% to 2,000 m2, 50% to 4,000 m2 (draft 2031, medium) | 65% up to 1,000 m2; 60% for 1,000-2,000 m2 (cites RMP 2015) | 50% | Research read a draft only. GPT bands differ (1,000 vs 750 m2); Gemini 50% matches the draft's 2,000-4,000 m2 band, not this plot band. No in-force text read |
| Bengaluru: FAR | Range 1.50-2.70 by road; cell mapping garbled | 2.25 as a road-band; max not sure | Base 2.25 (15 m road); max not sure | None confirmed. GPT and Gemini agree on 2.25 but no primary text was read; not promoted |
| Bengaluru: high-rise | 15 m break in setback table (low) | Not sure | > 15 m | SUPERSEDED 2026-11-13: RMP 2015 text now read (with 2025/2026 amendments from press); see the Bengaluru section |
| Bengaluru: car bay | 2.75 x 5.5 m (draft) | Not sure | 2.5 x 5.5 m | SUPERSEDED 2026-11-13: RMP 2015 text now read (with 2025/2026 amendments from press); see the Bengaluru section |
| Bengaluru: room | Not read | 8 m2 for small-plot category (BBMP 2003 rule 20.1), 2.4 m, 2.75 m | 9.5 m2 / 2.4 / 2.75 | None read for these. GPT cites 2003 bye-laws; 8 m2 vs 9.5 m2 conflict unresolved |
| Bengaluru: stilt height | Max 2.7 m (draft) | Not sure | Max 2.4 m | SUPERSEDED 2026-11-13: RMP 2015 text now read (with 2025/2026 amendments from press); see the Bengaluru section |
| Bengaluru: high-rise road/site | Not read | 12 m road, 21 m site width (BBMP 2003) | Not given | None read; stays unverified |
| Chennai: FSI | Base 2.0 (high); premium +30/40/50% by road | Not sure | Base 2.0; max "premium applicable" | Research (Rules 35, 49). Gemini base matches |
| Chennai: setbacks | Front 3.0 m (road 9-18 m); side/rear 1.0-3.0 m by height | Front 3 m; sides about 2 m | Front 3-5 m; side/rear min 3 m | Research. Gemini side min 3 m is wrong for low heights |
| Chennai: stilt | FSI-free if unenclosed; height not found | Not sure | Max 3.0 m, FSI-free | Research for FSI condition; Gemini height unverified |
| Chennai: ECS | Above 75 m2: 1 car per 75 m2 floor; 50-75 m2: 1 car per 2 flats | Annexure IV, apartment slabs not sure | 1 ECS per flat if above 75 m2 | Research (Annexure IV). Gemini differs |
| Chennai: bay, aisle | Bay not found; access way 7.2 m | Not sure | 2.5 x 5.0 m; aisle 4.5-6 m | None for Gemini; unverified |
| Chennai: stairs | Not set; NBC applies | Not sure | Min 1, width 1.5 m | Research. Gemini unverified |
| Chennai: room | 7.5 m2 / 2.4 m / 2.75 m, Rule 52(5)-(7) | 7.5 m2 / 2.4 m / 2.75 m, cites Rule 42(5) | 9.5 m2 / 2.4 / 2.75 | Research and GPT agree on values; clause number differs (52 vs 42). Gemini 9.5 m2 wrong for Chennai |
| Chennai: fire access | 7.2 m internal way (high) | Not sure | 7.2 m for above 18.3 m | Research; Gemini agrees |
| Hyderabad: FSI | None in text | Not sure | "No strict FSI limits" | Research; Gemini agrees |
| Hyderabad: setbacks | Front 3-7.5 m by road (4 m for 12-18 m); sides by plot size and height | Depends on Table III | Front min 6 m; side/rear min 5 m (to 15 m) | Research. Gemini too high for the band |
| Hyderabad: stilt | Min 2.5 m | Not given | Max 2.75 m | Research is a minimum; Gemini unverified |
| Hyderabad: parking | 30% of built-up area (GHMC apartments), 20% other | Table V | 20-30% of plot area | Research. Gemini applies the % to plot area, not built-up area |
| Hyderabad: bay | Not stated | Not sure | 2.5 x 5.0 m | Neither; Gemini unverified |
| Hyderabad: rooms, stairs | Defer to NBC | Not sure | 9.5 m2 / 2.4 / 2.75; stairs 1.5 m | Research. Gemini unverified |
| Hyderabad: high-rise | 18 m (2012); 21 m (2026 press) | 18 m | 18 m | Research (2012). All agree |
| Hyderabad: fire access | 7 m | Not given | 7 m | Research; Gemini agrees |
| Kolkata: FAR | 2.25 (9-15 m), 2.50 (15-20 m), 3.0 above 24 m | 2.25 and 2.50 as above | Base about 2.0-2.25; max not sure | Research and GPT agree (rule 69). Gemini range loose |
| Kolkata: coverage | 50% from 500 m2 | 50% above 500 m2 | 50% | Research, GPT, Gemini all agree |
| Kolkata: setbacks | By height: 15.5-20 m front 3.5, sides 4.0, rear 5.0 | Front 4, sides 1.5 / 4, rear 4-6 | Front 2.0, sides/rear 4 / 5 | Research (rule 62). GPT and Gemini are only roughly in range |
| Kolkata: high-rise | 15.5 m for fire provisions | Not sure | 15.5 m | Research; Gemini agrees |
| Kolkata: stairs | 1.35 m (10-15.5 m), 1.25 m from 15.5 m (medium) | Not sure | Min 1 / 1.35 m | Research partly; Gemini matches one band |
| Kolkata: ECS | Rule 78 Table 6, slabs by floor area | Table 6 slabs | 1 ECS per 100 m2 built-up | Research (applies only for flats 100 m2+) |
| Kolkata: bay | 2.5 x 5.0 m; aisle 4.0 m | 2.5 x 5.0 m; 4.0 m | 2.5 x 5.0 m | Research, GPT, Gemini agree |
| Kolkata: room | 6 m2 / 2.4 / 2.9 m | 6 m2 / 2.4 / 2.9 m | 9.5 m2 / 2.4 / 2.75 | Research and GPT agree. Gemini wrong |
| Kolkata: stilt | No stilt rule | Not sure | Max 2.4 m, FSI-free | Research; Gemini unverified |
| Pune: FSI | Base 1.10; total 2.00-3.00 by road (Table 6G) | 1.10 base; 2.25 on 12-15 m; 2.50 on 15-18 m | Base 1.1; max "1.4+" | Research (Table 6G). GPT matches; Gemini max wrong |
| Pune: ECS | Carpet-based slabs (Tables 8B, 8C) | Not sure | 1 ECS per flat above 60 m2 | Research. Gemini differs |
| Pune: stilt | Min 2.4 m; FSI-free | Not sure | Max 2.4 m, FSI-free | Research. Gemini shows the minimum as a max |
| Pune: stairs | 1.0 / 1.2 / 1.5 m by height | Same | 1.5 m | Research and GPT agree |
| Pune: room | Area left to owner; height 2.75 m | Owner convenience; 2.75 m | 9.5 m2 / 2.4 / 2.75 | Research and GPT agree. Gemini wrong |
| Pune: high-rise | Special building above 24 m | Not sure | > 24 m | Research; Gemini agrees |
| Pune: bay | 2.5 x 5.0 m | Not sure | 2.5 x 5.0 m | Research; Gemini agrees |
| Ahmedabad: FSI | R1 1.8 + 0.9 = 2.7; R2 1.8 | Not sure | 1.2-2.7 base; up to 4.0 max | Research for 2.7 base zones. Gemini 4.0 is a corridor value seen only in a Surat table (low) |
| Ahmedabad: bay | 2.5 x 5.5 m | Not sure | 2.5 x 5.0 m | Research (Part III 13.1.14) |
| Ahmedabad: parking | 20% of utilised FSI; stilt/basement ECS areas not stated | "2 ECS/100 m2 group housing" plus Delhi UBBL ECS areas (32, 28, 23, 30, 16 m2) | 20% of FSI area | Research. Gemini agrees; GPT misattributes |
| Ahmedabad: stairs | 1.2 / 1.5 / 2.0 m by height | Not sure | 1.5 m | Research |
| Ahmedabad: fire access | 4.5 m strip; 12 m special-building margin | Not sure | 6 m | Research (medium) |
| Ahmedabad: stilt | 3.0-3.5 m clear, FSI-free | Not sure | Not sure; FSI-free yes | Research; Gemini FSI-free agrees |
| Ahmedabad: high-rise | 25 m (medium) | Not sure | > 25 m | Research; Gemini agrees |
| Ahmedabad: room | No minimum area; ceiling 2.9 m | Not sure | 9.5 m2 / 2.4 / 2.75 | Research. Gemini wrong on ceiling and unverified on area |

### Both AIs agree with each other, no primary text read (not promoted)

- Mumbai: high-rise above 32 m; side margin min 3.6 m; suburb base FSI 1.0; Island City 1.33. These also match low-confidence blog values. Stay low. (Superseded 2026-11-13 for the high-rise line: DCPR 2034 reg. 2(75) read.)
- Bengaluru: 2.25 as the FAR for the 15 m road band. In the draft the FAR table was garbled and the in-force RMP 2015 was not read. Stay unverified. (2026-11-13: RMP 2015 text read for parking, stairs, stilt and high-rise; its FAR table not yet extracted.)
- Gemini's generic 9.5 m2 / 2.4 m / 2.75 m row repeats for nearly every city; it matches only the national MBBL value, Delhi's larger-flat row and nothing else.

### General judgement

- GPT is more careful (many "Not sure") and matched the research on Kolkata, Chennai rooms, Pune FSI and stairs. Its errors: Ahmedabad ECS areas borrowed from Delhi; Bengaluru bands from an unverified source.
- Gemini gives a near-uniform grid (2.5 x 5.0 m bays, 9.5 m2 rooms, 1.5 m stairs, 6 m fire access) that looks like national defaults rather than city values. Where it conflicts with a primary text, the primary text wins.

### Second check of the values the generator applies (2026-11-13)

ChatGPT was asked to agree, disagree or say "not sure" for each value the generator now applies. Gemini declined the request twice in that conversation, so it gave no second check.

- Agreed, with clauses:
  - Kolkata 2.9 m habitable height (Rule 106).
  - Ahmedabad 2.9 m (Part III 13.1.7). This is measured between finished floor levels, so it limits the floor-to-floor height, not the clear height. The research notes say the same, and the generator now treats it that way. The hollow plinth 3.0 to 3.5 m is measured from the ground to the floor above, and is treated the same way.
  - Ahmedabad 2.5 x 5.5 m bay (13.2.2).
  - Delhi stilt 2.7 m maximum at the slab soffit, with 2.4 m minimum at the beam soffit (7.15.1).
  - Delhi high-rise from 15 m.
  - Delhi group-housing stair 1.5 m (7.11.1(a)).
  - Pune parking slabs, 5% visitors and 1.5 m stair (Table 8B; Table 9G).
  - Chennai high-rise "exceeding 18.30 m".
  - Chennai one car per 75 m2, with visitors only above six flats.
  - Hyderabad 30% of built-up area in GHMC (Rule 13(a) Table V).
- Disputed:
  - Pune "special building above 24 m". The regulation defines a special building by a list of categories, so 24 m is kept only as a working line, at medium confidence.
- Not sure:
  - The Ahmedabad 2.0 m stair above 25 m.
  - Bengaluru values from the published RMP 2015 copy (the official file was unreachable; 2025 amendments not read).
  - Kolkata Table 6. A 2025 proposed amendment may replace it, so it is lowered to medium confidence.

---

## Gaps

- Mumbai: front setbacks, fungible FSI (reg. 31(3)), and amendments after 2018.
- Bengaluru: the 2025 amendment to the RMP 2015 regulations, and BBMP Bye-laws (lifts, refuge, fire driveway, rooms, balconies, ramp).
- Delhi: MPD-2021 text itself for group housing and hotel FAR/coverage; Table 7.1 cell mapping; plotted setback values; visitor parking; bay and aisle; open space.
- Chennai: 2020 to 2024 amendments (the 19.5 m threshold); car bay, ramp slope, stilt height; balcony FSI treatment; non-high-rise coverage.
- Hyderabad: any Telangana amendment 2013 to 2025; text of G.O.Ms.95 (2026) and the 21 m threshold; current Table-V; FSI practice; ground coverage; bay size.
- Kolkata: Table 8A stair rows (garbled); 2025 Table 3 notification status; hotel FAR column; recreation percentage; refuge and fire lift (defer to NBC and WB Fire Rules).
- Pune: Table 6-D rows for 15-30 m roads (garbled); ground coverage; hotel FSI (Chapter 7 Table 7A); amendments after Dec 2020 (including balcony FSI treatment); congested-area boundary.
- Ahmedabad: corridor FSI beyond 2.7 and any cap; definition of "special building"; refuge; minimum room areas (may not exist); 2023 Parking Policy; amendments after 2019; balcony allowance.
- National: NBC 2016 Parts 3 and 4 not opened (paid BIS text): residential and hotel travel distances, refuge spacing, fire-lift thresholds, high-rise stair widths. MBBL fire parts still cite NBC 2005.
- Hotels: hotel-specific FSI, coverage, parking and fire rules are thin or missing in most cities; the generator should keep separate residential and hotel profiles.
- Cross-city: no ChatGPT or Gemini value was verified against a primary text that the research could not already read itself.
