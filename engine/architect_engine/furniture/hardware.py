"""W1: fittings data (standards/hardware.json), shared with Procedural::Manufacturing (Ruby), and the joint rule.

    HW                       the parsed hardware.json (hinges, slides, cams, dowels, shelf pins, handles, prices)
    joint_fittings(length)   -> (cams, dowels) for one carcass butt joint whose contact is `length` mm long
    price(item)              -> indicative unit price of a fitting (None when not listed)
"""

import json
import math
from pathlib import Path

HW = json.loads((Path(__file__).parent / "standards" / "hardware.json").read_text(encoding="utf-8"))


def joint_fittings(length):
    """The one rule for cams and dowels (Ruby's Manufacturing.joint_fittings is the same): a cam pair at least, one more cam
    per 400 mm of joint; dowels between the cams, only when the joint is longer than 300 mm."""
    c, d = HW["cams"]["minifix"], HW["dowels"]["wood"]
    cams = max(c["min_per_joint"], math.ceil(length / c["pitch_mm"]))
    dowels = max(1, cams - 1) if length > d["joint_min_length_mm"] else 0
    return cams, dowels


def _fittings():
    for group in HW.values():
        if isinstance(group, dict):
            for rec in group.values():
                for r in ([rec] if "item" in rec else [x for x in rec.values() if isinstance(x, dict)]) if isinstance(rec, dict) else []:
                    if "item" in r and "unit_price" in r:
                        yield r["item"].split("{")[0].strip(" ,)"), r["unit_price"]


PRICES = dict(_fittings())


def price(item):
    """Indicative unit price: the fitting whose catalogue name the item starts with (a 'Handle (bar, 599 mm)' is a bar handle)."""
    return next((p for name, p in PRICES.items() if item.startswith(name)), None)
