# ARCHAI: the drawing set from inside AutoCAD

## In AutoCAD

1. Open a new drawing.
2. Load `scripts/autocad/archai.lsp` with **APPLOAD**. To have it every time, add it to the Startup Suite.
3. Type **ARCHAI**.
4. Describe the project in one line, for example:
   *3bhk on a 40 by 60 feet plot, east facing, with pooja.*
   You can also press Enter and answer everything.
5. Answer the questions it still needs. It never asks what the line already said. Enter takes the default shown in `<...>`. A bad answer is asked again, with what is expected.
6. It draws the full set and brings it into the drawing, one A3 layout per sheet. The sheets include:
   - cover and drawing lists;
   - site, floor, furniture and dimension plans;
   - sections, elevations and an isometric;
   - interior elevations;
   - headboard and TV walls;
   - wardrobe joinery;
   - toilet and stair details;
   - electrical, lighting, plumbing, HVAC and fire layouts;
   - schedules and the bill of quantities.

Each layout plots its sheet's frame at 1:1 on A3 through "DWG To PDF.pc3", landscape or portrait.

**ARCHAI-REBUILD** redraws a project from its saved answers file (`%TEMP%\archai\answers-*.txt`). Change an answer in that file first if you want a different result.

**Where things go:**
- **Generator:** found through the `ARCHAI_ROOT` environment variable, else this repository.
- **Answers and logs:** `%TEMP%\archai`.
- **Run files:** `outputs\archai\<project>-<time>`. Each run gets a new folder (DXF, SVG, BOQ, design check, brief and plan).

## The interview (`archcad intake`)

Start from a sentence or an answers file:

```
python -m archcad.cli intake --text "2bhk on a 30 by 50 feet plot north facing" --out brief.json
```

Add `--answers a.txt` to start from saved answers, or `--defaults` to ask nothing.

To produce the whole set in one step:

```
python -m archcad.cli make --answers a.txt --out outputs\archai
```

**Questions that shape the drawings:**
- building type;
- city (for its bye-laws);
- plot frontage, depth and units;
- road and entrance side;
- floors;
- bedrooms;
- extra rooms (pooja, study, utility, store, guest, powder, servant);
- vastu;
- elders or wheelchair use;
- luxury;
- ceiling height;
- for apartments: floors, flats per floor and stilt;
- for offices: people; for hotels: rooms; for restaurants: covers; for shops: floor area.

**Preferences, recorded but not yet followed:** style, budget, flooring, kitchen shape, wardrobe shutters, false ceiling, air-conditioned rooms, services and reference files. They go into the brief and into its notes for the designer. The note says plainly that the generated drawings do not yet follow them.

## Checked (2026-11-14)

- **AutoCAD 2025 run:** ARCHAI built a 3BHK house from an answers file. All 48 of 48 sheets were imported as layouts and the drawing saved at 1.5 MB.
- **Plot:** the Section 1-1 layout plotted to an A3 PDF at 1:50. The frame, title block and scale bar are correct.
- **Tests:** `tests/test_intake.py` covers prefill, type-dependent questions, re-asking, the brief, the AutoLISP format and the `make` sheet list.

## Not yet

- The dimensions, hatches and tags come in as plain geometry. The native AutoCAD dimension and hatch rebuild (`*.native.lsp`) runs only in the separate DWG export (`run.ps1 -AutoCAD`).
- The command runs in the current drawing, so start from a new one. If it runs twice, the second set of layouts is marked "(new)".
- The preferences above are not yet followed by the generator.
