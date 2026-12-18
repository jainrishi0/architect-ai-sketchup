---
name: rishicad-portfolio
description: Design portfolio delivery for owner sets - A3 landscape portfolio from CAD sheets (HTML to headless Chrome print, Aurelia-style CSS), inner drawing-area crop with no title block or sheet number, vector pass that keeps CAD PDF clips as vector, Canva-editable split (20 pages and 45 MB max per part), page order following Amara and Aurelia portfolios, readability floor, JPG and PDF delivery rules. Use when building a portfolio book, cropping sheets for presentation, making a Canva-editable PDF, or choosing portfolio page order.
---

# rishicad-portfolio

Full learnings: `references/LEARNINGS_portfolio_A3.md` (pipeline, traps, recipe). Earlier drawing-page method (title-block cut, redacted sheet numbers, JPG fallback) is superseded by the A3 pipeline.

## Owner rules
- Portfolio is not a print set: legends and few notes only; no sheet outline, no sheet number, no sheet notes, no title block.
- A3 landscape (420 x 297 mm). Every text and data visible without zooming.
- Order follows the owner's own portfolios: cover, contents, Brief and Client (introduction, client profile, user needs, brief, programme, ergonomics, concept and mood), drawings (site, plans, services, kitchen, fire, pond, furniture working drawings), sections and elevations, views last. Amara deck order (`rishicad-amara`) and Aurelia portfolio (`rishicad-aurelia`) are the models.
- Remove 3D views and renders that do not relate to the interiors; use images that relate to the plan design, matching the plan palette (sage, warm beige, terracotta, pond blue). Each photo used once; never a zoomed-in repeat.
- Large sections: split into one per page with a key plan showing the section cut lines (current cut bold). A large view may run across a two-page spread with readable text.
- Drawings are vector from the CAD plot, not raster ("via DWG so you don't have to raise DPI").
- Also deliver a Canva-editable file.
- Never send the full-sheet-with-title-block format.

## Readability and values
- Cap height at least 1.45 mm on the A3 print. Sheet text at 2.5 mm on A1 keeps 1.45 mm only at placement factor 0.6 or more.
- Pasting a whole A1 sheet on A3 gives text at 0.9 mm: always crop to plan, legend and views.
- Plan pages use one fixed model window (R185 walls 2394,-22720 to 42539,-47 mm with margins -1700/-450/+650/+1900) mapped through each sheet's _sheet.json window and scale, so all plans land at the same size and place.
- Front matter numbers come from the brief and the area sheet PDF text, never memory: 99 covers (brief 100), built-up 7,823 sq ft, BOH 19.6%, slab 25 ft, GRG 22/24 ft, pod rim 7'-6" crown 8'-0", pond 2'-0".

## Pipeline (VANA_PORTFOLIO\A3_portfolio)
- `extract.py`: `plan(key)` fixed-window crop; `legend(key)` grows a box from the word LEGEND/KEY; `views(key)` finds each drawing island (frame rows and columns removed, 13 mm gap); `sheet_pdf(key)` falls back to newest PDF with the same sheet number; records CLIP[png] = (pdf, rect) for the vector pass; transparent PNG background.
- `make_vana.py`: page parts (hdr, title, body, photo, table); `plan_spread` (plan page plus facing legend/notes); `packed_pages` (detail and section sheets packed at sheet scale, tries max_f, .88, .8, .7, keeps fewest pages that stay readable; wide views run across a spread); `keyplan`; ORDER list; contents from final numbering. Never import make_vana (top-level build runs).
- `style.css` (Cormorant Garamond titles, Manrope body) and fonts, img folder.
- `print.sh`: Chrome headless print (@page 420mm 297mm) -> `vector_pass.py` -> overview.jpg.
- `vector_pass.py`: finds marker "VXnnn" beside each drawing, removes the raster, places the source CAD PDF clip as a vector Form XObject (show_pdf_page). Strips hidden layers by cutting marked-content blocks whose OCG name starts G-ANNO or A-SCHED (OCG on/off does not survive show_pdf_page). Drops the sheet paper fill, recolours near-white and cream to page paper (min >= 222, spread <= 26).
- `canva_split.py`: split into at most 20 pages and under 45 MB per part for Canva PDF import; text stays editable.
- Photos: Unsplash free licence via images.unsplash.com/photo-<hash>?w=2400 (the download endpoint rate-limits); hashes read from the photo page HTML in the browser. Saved in `A:\AUTO CAD\projects\fine_dine_options\portfolio_inspiration`.

## Traps
- Sheet PDFs keep CAD layers as OCGs: fitz set_layer works for rasters, not show_pdf_page (strip marked content instead).
- SVG export of a sheet is 74 MB and ignores OCGs: do not use.
- Auto block detection merges tables with views through the frame: remove rows and columns with more than 45% ink first.
- Table filter: count thin full-width rules (5 px or less at 300 dpi) and low ink density; thick walls are not table rules (a naive filter lost the HVAC plan).
- Index-based view lists break when a sheet is rebuilt: filter by rules, not indices.
- Chats split section sheets into VP3-11C..11P: glob them, do not hard-code.

## QC and review
- Gate in code: minimum text factor per placed piece; print SMALL lines in build.log.
- Check the overview at 40 dpi each build, then pages at 60-90 dpi.
- One independent critic on 16 sample pages (interior-studio-ai portfolio-critic) was 4/10 first time; fixes: crop strips, cream boxes, duplicate details removed, contents gaps closed, stated deviations written (99 vs 100 covers, BOH 19.6%).
- Each photo used once (a crop of the same photo counts as the same photo unless a distinct zoomed area).

## Recipe
1. Copy A3_portfolio to the new project; set PLANBOX from the plan's wall extents.
2. Front matter from the brief and area table.
3. List plan sheets (plan_spread) and section sheets (packed or glob); legends auto.
4. Choose 12-16 inspiration photos matching the palette; one use each.
5. `python make_vana.py && bash print.sh`; read build.log SMALL lines and overview.jpg; fix; one critic pass; `canva_split.py`.
6. Deliver: PDF set, JPGs (about 1600-2400 px), Canva-editable parts. Send JPGs in batches for owner page approval.
