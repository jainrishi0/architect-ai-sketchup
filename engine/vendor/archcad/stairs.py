"""Dog-leg stair design from the floor-to-floor height.

Risers: the fewest equal risers not over the NBC maximum. Tread: the larger of
the NBC minimum and the comfort rule 2R + T = 630 mm (Blondel's formula,
common practice). Two flights side by side with a half landing at the far end;
the core also keeps a landing at the near (corridor) end.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from archcad.design_check import standards


@dataclass(frozen=True)
class Stair:
    risers: int
    riser: float          # mm
    tread: float          # mm (going)
    flights: tuple[int, int]
    flight_width: float   # mm
    run: float            # longest flight's horizontal length, mm
    landing: float        # mm
    core_w: float         # stair core, mm (across the two flights)
    core_l: float         # mm (along the flights, both landings included)


def design(floor_to_floor: float, flight_width: float | None = None) -> Stair:
    rules = standards()["profiles"]["IN-NBC-2016"]["stairs"]
    width = flight_width or standards()["fire"]["stair_min_width_mm"]["dwelling"]
    n = math.ceil(floor_to_floor / rules["riser_max_mm"])
    riser = floor_to_floor / n
    tread = max(rules["tread_min_mm"], math.ceil((630 - 2 * riser) / 5) * 5)
    f1 = math.ceil(n / 2)
    f2 = n - f1
    run = (f1 - 1) * tread  # treads = risers - 1 per flight; the landing takes the last step
    landing = max(width, 1000.0)
    return Stair(n, riser, tread, (f1, f2), width, run, landing, 2 * width + 100, run + 2 * landing)
