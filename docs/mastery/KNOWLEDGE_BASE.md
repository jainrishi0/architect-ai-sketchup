# Knowledge base: professional standards in use

These are facts the engine uses, or will use. Each entry gives its source and how sure we are of it:
- **verified**: from a primary source (manufacturer or code text);
- **secondary**: consistent across several secondary sources;
- **practice**: common Indian trade practice, to be confirmed per project.

Codes and guidelines are design aids, not compliance. Local bye-laws govern.

## Space standards (India)

| Item | Value | Status |
|------|-------|--------|
| Habitable room minimum | 9.5 m², width 2.4 m, clear height 2.75 m | secondary: NBC 2016 Part 3 cl. 12.3.1 as summarised by [infralens](https://infralens.in/knowledge/nbc-2016-part-3-development-control). State bye-laws can differ (one quoted 6.0 m²) |
| Kitchen minimum | 5.0 m², width 1.8 m | secondary: same source |
| Bathroom minimum | 1.8 m², width 1.2 m | secondary: same source, and [studiomatrx](https://www.studiomatrx.org/guides/bathroom-building-regulations-india) |
| Doors | main 900 to 1000 mm, rooms 750 to 900 mm, toilets 700 to 750 mm, height 2100 mm | practice (see `standards/india.json`) |

## Zoning and adjacency (planning logic)

| Zone | Rooms |
|------|-------|
| Public | entrance, foyer, living, guest toilet |
| Semi-private | dining, family lounge, kitchen front |
| Private | bedrooms, attached baths, dressing, study |
| Service | kitchen work zone, utility, store, servant / staircase core, shafts |

Adjacency and circulation rules:
- The entrance opens to public space, never straight into a bedroom.
- The kitchen is next to dining, with a service route to utility.
- Each bedroom reaches its bath without crossing the living room.
- No toilet opens straight into the kitchen or dining room.
- Circulation is 900 mm minimum, 1000 to 1200 mm preferred.

These are design aids, enforced as QA warnings (loop L2).

## Kitchen (NKBA planning guidelines; Indian practice for heights)

| Item | Value | Status |
|------|-------|--------|
| Work aisle | 42 in (1070 mm) for one cook, 48 in (1220 mm) for two; walkway 36 in (915 mm) | secondary: [NKBA guidelines](https://kb.nkba.org/uploads/2022/05/Kitchen-Planning-Guidelines.pdf), [inspectapedia](https://inspectapedia.com/BestPractices/Kitchen_Design_Principles.php) |
| Sink landing | 24 in (610 mm) one side, 18 in (460 mm) the other | secondary |
| Cooktop landing | about 12 to 15 in (300 to 380 mm) each side | secondary, **not confirmed** against the NKBA text |
| Work triangle | total 26 ft (7.9 m) or less; each leg 4 to 9 ft (1.2 to 2.7 m) | secondary; a guideline, not a code |
| Counter and cabinets | counter 850 mm, base cabinets 600 mm deep, wall cabinets 350 mm deep, plinth 100 mm | practice (`standards/india.json`) |

## False ceilings: GI framing (British Gypsum / Gyproc MF system)

| Item | Value | Status |
|------|-------|--------|
| Primary channels (MF7) | 1200 mm centres maximum | verified: [British Gypsum White Book, GypCeiling MF](https://www.british-gypsum.com/documents/white-book/british-gypsum-wb-gypceiling-mf.pdf) |
| Suspension | 1200 mm centres | verified: same |
| Ceiling sections (MF5) | 450 mm centres maximum | verified: [corridor detail](https://www.british-gypsum.com/documents/white-book/british-gypsum-wb-gypceiling-corridor.pdf) |
| Board | 12.5 mm gypsum board (Indian market 12.5 mm) | practice |
| Perimeter | perimeter channel on the wall; access panel at every serviceable fitting | practice |

## Lighting design

- **Lux targets:** in the engine (`LUX`); planned by the lumen method.
- **Layers:** ambient (downlights or cove), task (under-cabinet, reading), accent (art, niche, slat wall), decorative (pendants, lamps).
- **Colour:**
  - homes 2700 to 3000 K;
  - task light in kitchens 3000 to 4000 K;
  - never mix colour temperatures within one layer.

## Interior photography and archviz composition

| Item | Value | Status |
|------|-------|--------|
| Level camera | verticals vertical, two-point perspective, never tilt | secondary, agreed by all sources: [Hasselblad](https://store-na.hasselblad.com/pages/architecture-photography), [photoephemeris](https://photoephemeris.com/en-GB/articles/architectural-photography-part-3-fixing-converging-verticals) |
| Lens | 24 mm full-frame equivalent typical; 16 to 35 mm range; under 16 mm distorts | secondary: [diyphotography](https://www.diyphotography.net/wide-angle-lens-distortion-fix/), [Institute of Photography](https://www.institute-of-photography.com/guide-architectural-photography/) |
| Camera height | 1.2 to 1.5 m, chest height; lower for furniture-led shots | secondary (sources differ) |
| Position | back the camera away rather than widen the lens; corner shots; cross light, not flat light | secondary |

## Sources not yet studied (next loops)

- SketchUp official help: Solid Tools, Outliner, Tags, Scenes, Section Planes, LayOut.
- YQArch workflow: plugin documentation.
- Blender Cycles manual: light paths, exposure, AgX.
- Poly Haven texture scale data.
