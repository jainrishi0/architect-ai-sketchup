# Design knowledge base in Architect AI

`engine/architect_engine/knowledge/` holds the design knowledge collected for the CAD/BIM generator, so Architect
AI's engine and models can read it locally:

| File | What it is |
|---|---|
| `rules.json` | The structured rule base (about 150 rules: id, topic, statement, value, unit, region, sources, status) |
| `docs/*.md` | The research notes: Scribd harvest log, drawing study, visual inspection of all 480 drawing-only documents, plan-type study, zoning, reference data, rule status, gap audit |
| `MANIFEST.json` | Source commit and sha256 of every file |
| `__init__.py` | The API below |

## Two copies, kept in step

The central copy lives in the CAD/BIM repository (`src/archcad/data/rules.json`, `docs/knowledge/`). It is copied
here by `python tools/sync_knowledge.py` in that repository; `--check` reports whether the two copies differ.
Files here are never edited by hand: change the central copy, then sync.

## Using it

Python:

```python
from architect_engine import knowledge as K
K.value("bed.side_min")          # 600
K.for_room("bathroom")           # every bathroom, plumbing, accessibility, ceiling and flooring rule
K.search("drain gradient")       # rules containing every word
K.search("", region="IN")        # Indian rules only
K.answer("what height for the switch board")   # ranked rules with sources + matching note lines
K.verify()                       # the copy matches its manifest
```

Engine job: `knowledge.query` with one of `{"question": ...}`, `{"id": ...}`, `{"room_type": ...}`,
`{"text": ..., "topic": ..., "region": ...}` or `{"verify": true}`.

Validation: rule `RUL-001` checks bedroom, kitchen and bathroom areas against `room.habitable_min`,
`room.kitchen_min` and `bath.area_min` read from the knowledge base (human review, planning guidance only).

## Limits

Values are planning guidance from secondary sources, not code compliance. Conflicting values are kept apart by
region (IN, INTL, GUIDE) and never averaged; `docs/GAP_AUDIT.md` lists the open conflicts and what is still
unverified against the BIS texts.
