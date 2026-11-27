# Hand-over: "AutoCAD MCP workspace (CAD project)" branch chat (merged 2026-11-17)

The branch chat (session `local_206ee5b7`, started from the main "auto cad automation" chat on 2026-11-14) is closed.
Its work lives in this repository on `codex/dwg-export-mvp`; everything below continues in the main chat.

## Committed
- Last commit from the branch: `99c19b2` "THE OTHER SIDE: P02-R1 open glazed multi-level dining peninsula + review fixes"
  (already an ancestor of the main line). Before it: sunken-lounge balustrade and section bubbles fixed.
- West wing redrawn as one open, multi-level dining area closed by glass (AC), no walled pods. All sheets reopened in
  AutoCAD with matching entity counts, plotted and read; 82 tests passed at that commit.

## Open (owner's last word: "Not at all good")
Branch's own diagnosis against the owner's board:
1. Reads like a hall / canteen: straight rectangular rooms instead of the board's organic curved dining terraces under
   a floating canopy.
2. Seating crude: rigid table grids with gaps; the board has curved banquettes, booths, seating following the platforms.
3. Bar shrank to an 8-stool stub; the board's long curved bar is a signature piece.
4. Courtyard a plain ellipse; the board has an organic water body wrapping the tree, planting into the dining.
5. Capacity 85 against the ~115-130 (about 125) the owner accepted.

Proposed next step (not yet approved by the owner): redraw Peninsula A from the owner's section - curved flowing
terrace edges, curved booths / banquettes per level, glazing following the curves, long curved bar facing the
courtyard with the kitchen pass and doors at the bar's ends, organic courtyard outline, target ~120 covers.
The branch asked the owner whether that is the problem or something else (drawing look, layout, zoning) - unanswered.

## Not the branch's to clean up
Uncommitted edits in `src/archcad/` (ceiling_design.py, drawing.py, feature_walls.py, interiors.py), their tests,
`src/archcad/wardrobe_kit.py`, `scripts/wardrobe_kit_demo.py`, `tests/test_wardrobe_kit.py` are an earlier backlog
from failed agents - left untouched unless the owner asks.
