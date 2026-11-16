# Synaps: access and terms check (Phase 2 gate)

**Checked:** 2026-11-09, in a normal browser session. No login was attempted
and no automation was run.

## Access

| URL | What is accessible | Evidence |
|---|---|---|
| `https://my.synaps.app` | Nothing without an account; it redirects to `/login?redirectTo=%2F` (Google or email sign-in) | Observed redirect |
| `https://synaps.app` | Public marketing page | Page text, read 2026-11-09 |
| `https://synaps.app/terms/` | Terms of Service (26.5k characters) | Page text, read 2026-11-09 |

## What the public page claims (marketing, not verified)

- Generates editable floor plans, sections, elevations, site plans and 3D
  models, all connected in one canvas.
- Takes a sketch, an uploaded plan or a text prompt as input.
- Exports IFC, DWG, DXF and PDF.
- "Vecy-2": a proprietary floor-plan generation model. The page claims
  best-in-class geometric validity, coherence and spatial reasoning.
- Native hatches, materials and blocks; snapping windows into walls;
  multi-user drawing in the browser; a cloud application with nothing to
  install.

## Terms of Service clauses that govern this investigation

Quoted from `https://synaps.app/terms/`. You agree that you will not:

> - access the Services by automated means, such as bots, scrapers or scripts, except through features we provide for that purpose;
> - copy, decompile, reverse engineer or attempt to extract the source code or models of the Services, except where the law expressly allows it;
> - use the Services, Output or Synaps Materials to build a competing product or to train AI models;

Also:

> We may limit or suspend use that is automated, abusive, that resells access, or that harms the Services for others.

The terms are governed by Austrian law, with jurisdiction in the courts of
Vienna.

## Consequence for the planned phases

| Planned activity | Status under the terms |
|---|---|
| Playwright-driven exploration of my.synaps.app | **Not permitted.** This is automated access by scripts. |
| REA or DevTools analysis of Synaps JavaScript bundles to extract implementation | **Not permitted.** The terms forbid reverse engineering and source or model extraction. |
| Lighthouse audit of the logged-in app | **Not permitted.** It is automated access. A one-off audit of the public marketing page has no CAD value. |
| Using observations of Synaps to build features in a competing drawing generator | **Not permitted.** The terms forbid using the Service or its output to build a competing product. |
| Reading Synaps's public marketing pages and docs as a user | Permitted, but they contain no implementation detail. |

The account owner's consent does not override these terms. They bind the
account owner too.

## Lawful sources for the same engineering knowledge

The capabilities Synaps advertises are documented independently in open
specifications and open-source projects:

| Capability | Lawful source |
|---|---|
| Views derived from one model | Already implemented here (`building.py`) |
| Parametric constraints | FreeCAD's PlaneGCS (LGPL) and SolveSpace (GPL) solvers; the published geometric-constraint literature |
| Floor-plan generation | Public research datasets and papers (RPLAN, MSD, House-GAN, Graph2Plan) |
| Hatches, blocks, materials | The DXF reference (Autodesk, public) and the IFC4 specification (buildingSMART) |
| IFC, DWG, DXF and PDF export | Already implemented and verified in this project |
