"""A per-room rebuild (preset / AI4 / house_rebuild_room) must keep and restyle the room's units: the kitchen run with its
fit-out and the bathroom fixtures. The rebuild selects the room's operations from a whole-house build, so a room whose
styled build lost its cabinets would come back empty."""

import collections
import unittest

from architect_engine import cad_house as C
from house_fixture import dump, profile


def room_names(result, rid):
    return [o.get("name", "") for o in result["operations"]
            if o.get("path") and len(o["path"]) > 1 and o["path"][1].get("room_id") == rid]


class RoomRebuildKeepsUnits(unittest.TestCase):
    def test_kitchen_and_bathroom_keep_their_units_when_restyled(self):
        base = C.build(dump(), profile(), 2)
        kitchen, bath = "G-R2", "F-R2"
        n0 = collections.Counter(n.split(" ")[0] for n in room_names(base, kitchen))
        self.assertGreaterEqual(n0["Kitchen"], 6, n0)
        self.assertGreaterEqual(sum(1 for n in room_names(base, bath) if n.startswith(("WC", "Basin", "Shower"))), 2)
        for style in ("contemporary", "japandi", "industrial", "neoclassical"):
            design = {"rooms": {kitchen: {"style": style}, bath: {"style": style}}}
            r = C.build(dump(), profile(), 2, design=design)
            kn = collections.Counter(n.split(" ")[0] for n in room_names(r, kitchen))
            self.assertEqual(kn["Kitchen"], n0["Kitchen"], (style, kn, n0))
            self.assertGreaterEqual(sum(1 for n in room_names(r, bath) if n.startswith(("WC", "Basin"))), 2, style)


if __name__ == "__main__":
    unittest.main()
