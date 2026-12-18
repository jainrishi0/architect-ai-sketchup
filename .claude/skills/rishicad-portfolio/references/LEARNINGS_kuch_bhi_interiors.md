# Learnings: the session asked for "Kuch Bhi interiors"

This session (local_3c8ea30f side chat, "auto cad automation" family) did **not** work on Kuch Bhi interiors. It built the **Aurelia Studios Entry Garden landscape portfolio**: a 51-page A3 PDF, photoreal render passes in ChatGPT and Gemini, and the editable Canva version. The facts below are about that work. For Kuch Bhi interiors, see the memories kuch-bhi-master-bedroom-finalized, kuch-bhi-wardrobe-walls-finalized and kuch-bhi-kitchen-dining-p3.

## 1) Owner rules
- Header on every page: "Landscape Design | by Rishi Jain | Faculty: Mrs Hemangini Ma'am · Sem 5". Due 15 Dec 2026.
- "never change other things when told something to change completely focus on the things need to be changed rest lock them"
- Never write "terrace". Use "seating court" or "seating deck".
- Pool: "ITS A 50TH FLLOR IN MUMBAI WITH WORLI SEAALINK VIEW". Put that in the pool prompts and captions.
- "DONT REPEAT ZONING". Show the full office plan at 80% transparency under the garden plans.
- "Remove same looking or repating photos". Delete extra text and white backgrounds. Each section on its own sheet. A3 must be readable.
- Renders: "TELL TO JUST RENDER THEM NOT CHNAGE ANYTHING". Same objects, positions, sizes and camera. Only realism changes.
- ChatGPT and Gemini are approved, including their Download buttons. Never sign in for the owner. Paid tools (Higgsfield, Runway, Kling) need a yes first.
- Lighting: foot, step, pillar, water-lip and wall lights, each named with its wattage. Small fittings are 5 W. The owner deleted 5 circled path lights.
- The owner works by phone over Remote Control and circles screenshots. Keep replies short, share files with SendUserFile, and share the PDF before anything else.
- Supplied CAD, DWG and PDF files are read-only sources. Outputs go on A: only.

## 2) Values and standards
- Page: A3 landscape, 1191 x 842 pt, 51 pages. Full PDF is about 124 MB. The share copy is the full PDF rasterised at 120 dpi, JPEG q80, about 16.7 MB.
- Print copies of the AI renders: upscale 3x with LANCZOS, then UnsharpMask(1.2, 55, 2), saved in `print4x\`.
- Gemini clean-up: blur-fill the sparkle watermark, then crop 3% off the right and bottom.
- Canva import limits:
  - `file_upload` in Claude in Chrome takes at most 10 MB per call, and only from allowed folders (not A:). Copy to the scratchpad first.
  - Parts were kept under 9.3 MB and 15 pages each.
- Material board M01-M14 (p41). M02 "sandstone" is an assumption. The M10 door crop shows clear mullioned glass, while the spec says fluted.

## 3) Code map
Root: `A:\AUTO CAD\projects\aurelia_garden\PORTFOLIO_FINAL_2026-12-15\`
- `_build\make_html_v2.py`: writes `_build\portfolio.html` (with `style.css` and `img\`).
  - Pair pages use `AI_ultrareal_2026-12-15\print4x\gpt_6x_*.png`.
  - The AIMAP dict maps views to AI renders.
  - Backups: `make_html_v2_before_boards.py`, `make_html_v2_pre_pass3.py`.
- `_build\print_v2.sh`: headless Chrome `--print-to-pdf --no-pdf-header-footer`, writes `Aurelia_Entry_Garden_Portfolio_v2.pdf`, then renders `previews_v2\page_NN.png` at 110 dpi.
- `_build\make_share.py` / `print_share.sh`: make the rasterised share PDF.
- `_build\img\boards\`: tx_*.jpg, sw_*.jpg, palettes.json, crop_info.json (mood board p6, material board p41).
- `_build\img\divider03.jpg` is gpt_60_hero_dusk. The original is `divider03_pre_gemini.jpg`.
- Renders: `A:\SKETCHUP\projects\aurelia_garden\AI_ultrareal_2026-12-15\`. gpt_60 and gpt_62..66 passed. gpt_61 (landscape day) was rejected and is unused.
- Canva copy: `CANVA_IMPORT\`.
  - `_small.pdf`: images recompressed, text still vector.
  - `Aurelia_Portfolio_partN_pA-B.pdf`: 7 parts.
- Final Canva design: canva.com/design/DAHeEO882Os/edit, titled "Aurelia Entry Garden Portfolio (51 pages)". Parts 2-7 are in Canva Trash.

## 4) Traps and fixes
- ChatGPT failed all 28 attempts on 7 views: it rebuilds the scene. Gemini passed 6 of 7. Use Gemini first.
- Gemini landscape-day (a6) zoomed in, changed the paving and moved the bench. It was rejected and the owner's render was kept. Always do a side-by-side.
- Material board v1 had the wrong gate, bench and door images, plus flat chips and an unreadable #414c25 label. Fixed with real render crops, and text colour chosen by background luminance.
- The rasterised share PDF imports into Canva as pictures only, so it is not editable. Import the vector PDF.
- Recompressing PDF images with pymupdf:
  - Never replace images that have an SMask or alpha channel. Doing so turned 23 pages black or garbled.
  - Skip `x[1]!=0` and `pix.alpha`, and recompress only plain RGB images: thumbnail 2200 px, JPEG q78.
  - Check every page by diffing renders at 20 dpi against the original.
- Canva Create, then Upload, then file-input. The file-input ref only appears about 2-4 s after clicking "Upload", and the ref changes every time, so run find again each time. After an upload, Canva opens the new design itself. Wait about 20 s, then read the design URL from the tab title.
- Canva screenshots time out on the first load. Navigate to /projects or the /edit URL, then wait.
- A second Chrome tab can have a different viewport (1512x805 instead of 1456x825), so coordinate clicks miss. Use `find` refs for "Grid view" and "Select all".
- `computer wait` accepts at most 10 s per action.
- fastsh `ls` does not support `--time-style`. Use PowerShell Get-ChildItem for timestamps.

## 5) QC lessons
- After any image swap, diff each page against the original at low dpi and flag any page with mean diff above 3.
- Render PASS rule: the same objects, positions, sizes, camera and surfaces. Sky, light and small leaf or rock detail may differ. Each check gets a side-by-side, and a failure goes to `_rejected\`.
- The Canva merge was checked in grid view: 51 pages in PDF order, ending with the swimming pool, specs and notes pages.
- Check the share PDF timestamp against the full PDF before sending.

## 6) One-pass recipe: portfolio PDF to an editable Canva design
1. Recompress the vector PDF without touching alpha images, and verify with a page diff (see §4).
2. Split greedily into parts under 9.3 MB and 15 pages or fewer. Copy them to the scratchpad.
3. For each part in Chrome:
   1. Go to canva.com/projects.
   2. Click the "Create a design" ref, then the "Upload" ref.
   3. Wait 3 s, run find "file-input", then call `file_upload`.
   4. Wait 20 s and note the design URL.
4. Merge:
   1. Open the source design and click Grid view, then Select all, then Ctrl+C.
   2. In the master tab (part 1, grid view), click the last page and press Ctrl+V.
   3. Wait 10 s, scroll, and check the page count. Repeat for each part.
5. Rename the master. Move the parts to Trash only after the owner says yes. Close the tabs.
6. Send the owner the edit link. Only they can open it; sharing is through Canva's Share button.
