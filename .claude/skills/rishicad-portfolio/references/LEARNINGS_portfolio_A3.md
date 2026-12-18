# LEARNINGS: A3 design portfolio from a CAD sheet set (VANA, 2026-12-18)

## 1. Owner rules (owner's words where known)
- Portfolio is not a print set: "in portfolio plans their legends and few notes that's it, no sheet outline, no sheet number, no sheet notes".
- A3 landscape print, "each text and each data visible" without zooming.
- Order follows the owner's own portfolios (Amara: Downloads\AAMARA.pdf; Aurelia: A:\AUTO CAD\projects\aurelia_garden\PORTFOLIO_FINAL_2026-12-15): cover, contents, Brief & Client (introduction, client profile, user needs, brief, programme, ergonomics, concept & mood), drawings (site, plans, services, kitchen, fire, pond, furniture working drawings), then sections & elevations, views last.
- "remove 3d views", "never repeat image or use zoomed in image", "dont use these images at all (renders), use something which makes a relation with interiors", "images should be aesthetic and match with my plan design".
- "split those main big section into each separate page with the plan and section line small" (key plan with cut lines).
- Large views: "whole view with key plan but readable texts" (=> run across a two-page spread, not tiles).
- "every page in style of my plan" (plan palette: sage, warm beige, terracotta, pond blue) and a cover "like Amara and Aurelia".
- "via dwg so you don't have to raise dpi" => drawings as vector from the CAD plot, not raster.
- Final deliverable also as a Canva-editable file.
- Never send the same full-sheet-with-title-block format as the portfolio.

## 2. Values / standards
- Page: A3 landscape 420 x 297 mm, HTML -> headless Chrome print (@page size 420mm 297mm), Aurelia CSS (Cormorant Garamond titles, Manrope body).
- Readability floor: cap height >= 1.45 mm on the A3 print (font pt / 2.83 x 0.72 x placement factor). Sheet text at 2.5 mm on A1 keeps >= 1.45 mm only at placement factor >= 0.6.
- Plan pages: one fixed model window (R185 walls 2394,-22720 .. 42539,-47 mm, margins -1700/-450/+650/+1900) mapped through each sheet's _sheet.json window and S, so every plan lands at the same size and place (line-up).
- Figures: 99 covers (brief 100), built-up 7,823 sq ft, BOH 19.6 %, slab 25 ft, GRG 22/24 ft, pod rim 7'-6" crown 8'-0", pond 2'-0".

## 3. Code map (VANA_PORTFOLIO\A3_portfolio)
- extract.py: plan(key) fixed-window crop; legend(key) grows a box from the word LEGEND/KEY; views(key) finds each drawing island on a sheet (frame rows/cols removed, 13 mm gap), drops islands inside bigger ones; sheet_pdf(key) falls back to newest PDF with the same sheet number (chats rename files). _render records CLIP[png] = (pdf, rect) for the vector pass; PNG background made transparent.
- make_vana.py: page parts (hdr, title, body, photo, table), plan_spread (plan page + facing legend/notes page), packed_pages (detail/section sheets packed at sheet scale; tries max_f, .88, .8, .7 and keeps the fewest pages that stay readable; views wider than one page run across a spread with left half on an even page), keyplan (section cut lines on the plan, current one bold), ORDER list sorts pages, contents built from final numbering.
- print.sh: Chrome print -> vector_pass.py -> overview.jpg.
- vector_pass.py: finds marker text "VXnnn" next to each drawing, removes the raster, show_pdf_page() the source CAD PDF clip as a vector Form XObject. Strips hidden layers by cutting "/OC /ocN BDC ... EMC" blocks whose OCG name starts G-ANNO or A-SCHED (OCG on/off does NOT survive show_pdf_page), drops the sheet paper fill stream, recolours white masks to the page paper.
- canva_split.py: split into <= 20 pages, < 45 MB parts for Canva PDF import (text stays editable).
- Inspiration photos: Unsplash free licence, fetched via images.unsplash.com/photo-<hash>?w=2400 (the /download endpoint rate-limits, 429); hashes read from the photo page HTML in the browser. Saved to A:\AUTO CAD\projects\fine_dine_options\portfolio_inspiration.

## 4. Traps and fixes
- Pasting a whole A1 sheet on A3 = text at 0.9 mm: always crop plan / legend / views.
- Sheet PDFs keep CAD layers as OCGs: fitz set_layer works for rasters, but not for show_pdf_page (strip the marked content instead).
- SVG export of a sheet is 74 MB and ignores OCGs: don't.
- Auto block detection merges tables with views through the frame line: remove rows/cols with > 45 % ink first.
- Table filter: count THIN full-width rules (<= 5 px at 300 dpi) and low ink density; thick walls are not table rules (the HVAC plan was lost to a naive filter).
- Keep lists by view index break when a sheet is rebuilt: filter by rules, not indices.
- Re-importing make_vana runs the whole build (top-level script): never `import make_vana`.
- Section sheets were split by the chats into VP3-11C..11P; glob them instead of hard-coding.
- Recolour by "white -> paper" misses cream sheet fills: make near-white/cream transparent (min >= 222, spread <= 26).

## 5. QC / review
- Gate in code: min text x factor per placed piece; print SMALL lines.
- Check the overview at 40 dpi every build, then 60-90 dpi pages; independent critic (interior-studio-ai:portfolio-critic) on 16 sample pages: first score 4/10; fixes: crop strips, cream boxes, duplicate details, contents gaps, stated deviations (99 vs 100 covers, BOH 19.6 %).
- Image register: each photo used once (crops of the same photo count as different only if a distinct zoomed area).

## 6. One-pass recipe
1. Copy A3_portfolio (extract.py, make_vana.py, style.css, print.sh, vector_pass.py, canva_split.py, fonts, img) to the new project; set PLANBOX from the new plan's wall extents.
2. Write front matter from the brief + area table (read numbers from the area sheet PDF text, never memory).
3. List plan sheets (plan_spread) and detail/section sheets (packed / glob), legends auto.
4. Pick 12-16 inspiration photos matching the plan palette; one use each.
5. python make_vana.py && bash print.sh; read work/build.log SMALL lines and overview.jpg; fix; critic once; canva_split.py.
