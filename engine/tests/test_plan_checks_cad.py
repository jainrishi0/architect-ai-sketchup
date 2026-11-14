"""The plan-quality checks ported from the CAD automation project (rect_plan.Plan._cad_checks): each passes on a good
hand-built plan and fails on the plan with that one fault. Run: python -m unittest tests.test_plan_checks_cad"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from architect_engine.rect_plan import ADVISORY, Plan  # noqa: E402

SIGHT = "toilet doors: none in sight of the front door or the middle of the living or dining room"
MASTER_BIG = "master bedroom is the largest bedroom"
LIVING_BIG = "living room no smaller than the master bedroom"
PROPORTION = "room proportions: living, dining, bedroom <= 1.75, study <= 1.8, kitchen <= 2.0 (long / short side)"
BATH_PROP = "bath proportions <= 1.8 (<= 2.2 for a linear bath >= 1500 mm wide)"
KITCHEN_W = "kitchen working width >= 2100 mm"
ATTACHED = "master bedroom has an attached bath"
COMMON = "a common toilet opens from the circulation (2+ bedrooms), not only through a bedroom"
SERVICE = "kitchen and service rooms not reached only through a private room"
CLUSTER = "wet rooms cluster: bath clusters <= ceil(baths / 2) + 1"
NEW = (SIGHT, MASTER_BIG, LIVING_BIG, PROPORTION, BATH_PROP, KITCHEN_W, ATTACHED, COMMON, SERVICE, CLUSTER)
HARD = (KITCHEN_W, ATTACHED, SERVICE)


def good():
    """A two-bedroom flat: foyer, living, dining, kitchen on the front; a lobby behind them with the common toilet at its
    end (round the corner from the way in), the master bedroom with its own bath, and bedroom 2."""
    rooms = {"FOY": ("Foyer", "hall", "public", 0, 0, 2000, 4500), "LIV": ("Living room", "living", "public", 2000, 0, 7000, 4500),
             "DIN": ("Dining", "dining", "public", 7000, 0, 10000, 4500), "KIT": ("Kitchen", "kitchen", "service", 10000, 0, 12500, 4500),
             "LOB": ("Bedroom lobby", "hall", "semi-private", 2000, 4500, 12500, 6000),
             "CB": ("Common toilet", "bathroom", "semi-private", 0, 4500, 2000, 7000),
             "BAM": ("Master bedroom bath", "bathroom", "private", 0, 7000, 2000, 10000),
             "BRM": ("Master bedroom", "bedroom", "private", 2000, 6000, 6500, 10000),
             "BR2": ("Bedroom 2", "bedroom", "private", 6500, 6000, 10500, 10000)}
    doors = [("D-ENT", "OUT", "FOY", 0, 1500, 1000), ("D-BRM", "LOB", "BRM", 5500, 6000, 900), ("D-BR2", "LOB", "BR2", 8000, 6000, 900),
             ("D-CB", "LOB", "CB", 2000, 5250, 750), ("D-BAM", "BRM", "BAM", 2000, 8500, 750), ("D-KIT", "DIN", "KIT", 10000, 2000, 900)]
    passages = [("FOY", "LIV", 2000, 500, 2000, 2000), ("LIV", "DIN", 7000, 1000, 7000, 3000), ("LIV", "LOB", 5000, 4500, 6500, 4500)]
    return Plan("good", 12500, 10000, rooms, doors, passages, [])


def res(p):
    return {n: (ok, d) for n, ok, d in p.checks("FOY")}


def swap_door(p, did, new):
    p.doors = [new if d[0] == did else d for d in p.doors]


class CadChecks(unittest.TestCase):
    def fails(self, p, name, *in_detail):
        ok, detail = res(p)[name]
        self.assertFalse(ok, f"{name}: {detail}")
        for word in in_detail:
            self.assertIn(word, detail)

    def test_good_plan_passes_every_ported_check(self):
        r = res(good())
        self.assertEqual([n for n in NEW if n not in r], [])  # every ported check is run and keeps its name
        self.assertEqual([f"{n}: {r[n][1]}" for n in NEW if not r[n][0]], [])

    def test_advisory_set_names_real_checks_and_leaves_the_rest_hard(self):
        r = res(good())
        self.assertEqual(sorted(ADVISORY - set(r)), [])
        self.assertEqual([n for n in HARD if n in ADVISORY], [])
        self.assertEqual(ADVISORY - set(NEW), set())  # only ported checks are advisory: no older rule was weakened

    def test_an_advisory_miss_is_listed_but_is_not_a_failure(self):
        p = good()
        p.rooms["BR2"] = ("Bedroom 2", "bedroom", "private", 6500, 6000, 12500, 10000)  # larger than the master
        checks = p.checks("FOY")
        self.assertIn((MASTER_BIG, False), [(n, ok) for n, ok, _ in checks])
        self.assertNotIn(MASTER_BIG, Plan.failing(checks))
        p = good()
        swap_door(p, "D-BAM", ("D-BAM", "CB", "BAM", 1000, 7000, 750))  # a hard one stays a failure
        self.assertIn(ATTACHED, Plan.failing(p.checks("FOY")))

    def test_sees_is_stopped_by_walls_and_closed_doors_not_by_open_ways(self):
        p = good()
        self.assertTrue(p.sees((1000, 2000), (4500, 1500)))  # foyer to living, through the open way
        self.assertFalse(p.sees((1000, 4000), (4500, 4000)))  # the same wall, beside the open way
        self.assertFalse(p.sees((5500, 2000), (5500, 8000)))  # living to the master bedroom: its door is closed
        self.assertTrue(p.sees((5500, 5200), (5500, 6000), [p.doors[1]]))  # the door looked at is itself an opening

    def test_toilet_door_in_line_with_the_front_door(self):
        p = good()
        swap_door(p, "D-CB", ("D-CB", "FOY", "CB", 1000, 4500, 750))
        self.fails(p, SIGHT, "D-CB", "the front door")

    def test_bath_opening_into_the_dining_room(self):
        p = good()
        p.rooms["DIN"] = ("Dining", "dining", "public", 7000, 0, 10000, 3000)
        p.rooms["PWD"] = ("Powder room", "bathroom", "semi-private", 7000, 3000, 10000, 4500)
        p.doors.append(("D-PWD", "DIN", "PWD", 8500, 3000, 750))
        self.fails(p, SIGHT, "D-PWD", "Dining")
        self.fails(p, "no bathroom opens to living, dining or kitchen")  # the older rule still catches it
        self.fails(p, BATH_PROP, "Powder room")  # 2850 x 1350 clear: over 1.8 and too narrow for a linear bath

    def test_toilet_door_seen_from_the_living_room_through_the_way_in(self):
        p = good()
        p.passages[2] = ("LIV", "LOB", 2200, 4500, 3700, 4500)  # the lobby's way in moved in front of the toilet door
        self.fails(p, SIGHT, "D-CB", "Living room")

    def test_size_order(self):
        p = good()
        p.rooms["BR2"] = ("Bedroom 2", "bedroom", "private", 6500, 6000, 12500, 10000)
        self.fails(p, MASTER_BIG, "Bedroom 2")
        p = good()
        p.rooms["BRM"] = ("Master bedroom", "bedroom", "private", 2000, 6000, 6500, 12500)
        self.fails(p, LIVING_BIG, "Master bedroom")

    def test_proportions_and_kitchen_width(self):
        p = good()
        p.rooms["LIV"] = ("Living room", "living", "public", 2000, 0, 7000, 2700)
        self.fails(p, PROPORTION, "Living room")
        p = good()
        p.rooms["KIT"] = ("Kitchen", "kitchen", "service", 10000, 0, 12000, 4500)  # 1850 clear: NBC's 1800 passes, 2100 does not
        self.fails(p, KITCHEN_W, "1850")
        self.fails(p, PROPORTION, "Kitchen")
        self.assertTrue(res(p)["size Kitchen"][0])
        p = good()
        p.rooms["BAM"] = ("Master bedroom bath", "bathroom", "private", 0, 6200, 2000, 10000)  # 1810 wide: linear, 2.2 allowed
        self.assertTrue(res(p)[BATH_PROP][0], res(p)[BATH_PROP][1])
        p.rooms["BAM"] = ("Master bedroom bath", "bathroom", "private", 0, 5500, 2000, 10000)
        self.fails(p, BATH_PROP, "Master bedroom bath")

    def test_master_bath_attached_also_through_its_dressing(self):
        p = good()
        swap_door(p, "D-BAM", ("D-BAM", "CB", "BAM", 1000, 7000, 750))  # entered from the common toilet, not the bedroom
        self.fails(p, ATTACHED, "none")
        p = good()
        p.rooms["DRM"] = ("Master bedroom dressing", "wardrobe", "private", 0, 7000, 2000, 8500)
        p.rooms["BAM"] = ("Master bedroom bath", "bathroom", "private", 0, 8500, 2000, 10000)
        p.passages.append(("BRM", "DRM", 2000, 7200, 2000, 8300))
        swap_door(p, "D-BAM", ("D-BAM", "DRM", "BAM", 1000, 8500, 750))
        self.assertTrue(res(p)[ATTACHED][0], res(p)[ATTACHED][1])

    def test_common_toilet_only_through_a_bedroom(self):
        p = good()
        swap_door(p, "D-CB", ("D-CB", "BRM", "CB", 2000, 6500, 750))
        self.fails(p, COMMON, "none")

    def test_service_room_behind_a_bedroom(self):
        p = good()
        p.rooms["UTL"] = ("Utility", "utility", "service", 10500, 6000, 12500, 10000)
        p.doors.append(("D-UTL", "BR2", "UTL", 10500, 8000, 800))
        self.fails(p, SERVICE, "Utility")

    def test_wet_clusters(self):
        rooms = {"FOY": ("Foyer", "hall", "public", 0, 0, 2000, 2000)}
        rooms |= {f"B{i}": (f"Bath {i}", "bathroom", "private", 3000 * i, 4000, 3000 * i + 1800, 6400) for i in range(1, 5)}
        self.fails(Plan("apart", 14000, 7000, rooms, [], [], []), CLUSTER, "4 clusters for 4 baths (<= 3)")
        rooms["B2"] = ("Bath 2", "bathroom", "private", 4800, 4000, 6600, 6400)  # back to back with bath 1
        ok, d = res(Plan("paired", 14000, 7000, rooms, [], [], []))[CLUSTER]
        self.assertTrue(ok, d)


if __name__ == "__main__":
    unittest.main()
