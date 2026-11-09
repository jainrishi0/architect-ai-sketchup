# Mastery roadmap: from the audit to studio-standard output

**Ground rule.** The assistant does not keep skills between sessions. What lasts is what is written into this project:
- standards as data;
- details as generators;
- judgement as QA rules that reject amateur results;
- a render pipeline checked against references.

Each loop below ends in renders and passing tests, never in a claim. A loop is "done" only when its renders show no fault from `AUDIT_*.md` that the loop targets.

## Loops

| # | Loop | Practice project | Done when |
|---|------|------------------|-----------|
| L1 | **Camera and exposure.** Corner shots with the back to a wall, an open frame across the whole field of view, 1.2 m eye, 24 mm equivalent lens, level verticals, per-view metered exposure, curtains open to daylight, no curtains in kitchens or bathrooms | owner's house, every room view | no doorway frames, no near-wall halves, no under or over-exposed views |
| L2 | **Space planning.** Zoning (public, semi-private, private, service), adjacency check, room programmes (bed size from the room, bedside pairs, sofa and TV axis, rug rules, circulation of 900 mm or more), feature wall centred on the bed or sofa | master bedroom, then living | a bedroom reads as a designed bedroom; the layout rules are in QA |
| L3 | **Detail finish.** Bevelled edges, worktop edge 40 mm visible, shadow gaps, real hob, sink, hood and appliances, handles by family | kitchen | close-up passes a side-by-side with catalogue photos |
| L4 | **Materials.** Real-world texture scale, roughness ranges per material, variation, CC0 artwork images | all rooms | no mirror floors, no wrong-scale fabric |
| L5 | **Lighting design.** Layers (ambient, task, accent, decorative), diffused LED profiles, 2700 to 3000 K warm against daylight, IES-like spot falloff | living, bedroom at dusk | evening renders read as designed light |
| L6 | **Ceilings and MEP.** GI framing (primary channels at 1200 mm, sections at 450 mm, suspension at 1200 mm, checked against the manufacturer), switch and socket points by room type, plumbing points, AC indoor units and drain | whole house | RCP and electrical layouts generated and checked |
| L7 | **Exterior.** Facade articulation, reveals, entrance, boundary, landscape, golden-hour sun | house exterior | street-view render passes the audit |
| L8 | **Drawings.** Dimensioned plans, sections and elevations, construction details | whole house | drawing set in LayOut |

## How each loop runs

1. **Research** the topic from primary sources; uncertain figures are flagged, not guessed.
2. **Encode** the result as data, a generator, or a QA rule.
3. **Render** the practice project.
4. **Critique** the render against the audit, write the faults down, and fix them.
5. **Test.** Engine and SketchUp suites, then commit.

Sources used so far are listed in `KNOWLEDGE_BASE.md`.
