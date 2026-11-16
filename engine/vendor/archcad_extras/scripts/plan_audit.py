"""Plan audit: generate a corpus of briefs (houses, flats, offices, restaurants, hotels) and count the
design-check failures by rule, so a planning change can be judged on many plans at once, not one.

usage: python scripts/plan_audit.py [--detail]   (PYTHONPATH=src)
"""
from __future__ import annotations

import collections
import sys

from archcad.building import load_building
from archcad.commercial import from_text
from archcad.describe import describe
from archcad.design_check import check_building
from archcad.layout import BriefError, generate_project, generate_spec

HOUSES = [
    "1bhk 25x40 ft", "2bhk 30x40 ft", "2bhk 30x50 ft north facing", "2bhk with pooja 30x45 ft east facing",
    "3bhk 30x50 ft", "3bhk 40x60 ft", "3bhk 40x60 ft vastu east facing", "3bhk with pooja and study 40x60 ft",
    "3bhk 35x70 ft west facing", "3bhk with maid room 50x70 ft", "3bhk with utility and store 40x50 ft",
    "4bhk 50x80 ft", "4bhk with pooja 60x90 ft east facing", "4bhk luxury villa with servant room and pooja 60x90 ft",
    "5bhk luxury bungalow with servant room 70x100 ft", "studio 20x30 ft", "2bhk duplex 25x40 ft",
    "3bhk duplex 30x50 ft", "4bhk duplex with pooja 40x60 ft", "3bhk wheelchair accessible 40x60 ft",
    "2bhk 20x60 ft", "3bhk 60x40 ft south facing", "4bhk 45x60 ft",
]
COMMERCIAL = [
    "office for 12 people", "office for 40 people with 3 cabins", "office for 100 people", "cafe with 30 seats",
    "80 seat restaurant", "150 seat restaurant", "hotel floor with 20 rooms", "economy hotel with 30 rooms",
    "luxury hotel with 16 rooms",
]


def audit(detail: bool = False) -> collections.Counter:
    rules: collections.Counter = collections.Counter()
    for text in HOUSES + COMMERCIAL:
        try:
            if text in COMMERCIAL:
                specs = [from_text(text)[0]]
            else:
                brief, _, _ = describe(text, use_llm=False)
                spec, _ = generate_project(brief) if brief.get("levels") else generate_spec(brief)
                specs = spec["levels"] if spec.get("levels") else [spec]
        except (BriefError, ValueError) as exc:
            rules["GENERATION FAILED"] += 1
            print(f"{text}: generation failed: {exc}")
            continue
        fails = []
        for s in specs:
            fails += [f for f in check_building(load_building(s)) if f["status"] == "fail" and "preferred" not in f["rule"]]  # preferred span is advisory
        for f in fails:
            rules[f["rule"]] += 1
        if detail:
            print(f"{text}: {len(fails)} fails", [(f["subject"], f["rule"][:50]) for f in fails])
    return rules


if __name__ == "__main__":
    counts = audit("--detail" in sys.argv)
    print(f"TOTAL {sum(counts.values())} fails over {len(HOUSES) + len(COMMERCIAL)} briefs")
    for rule, n in counts.most_common():
        print(f"{n:4d}  {rule}")
