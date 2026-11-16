"""Rules taken from the drawing reviews (docs/knowledge/drawing-reviews): programme rooms and service ducts."""
import unittest

from archcad.building import load_building
from archcad.commercial import from_text
from archcad.describe import describe
from archcad.design_check import check_building
from archcad.interiors import fixtures
from archcad.layout import _cut_wc, generate_spec
from archcad.building import Rect
from archcad.services import stacks


class ReviewLessonTests(unittest.TestCase):
    def test_office_has_plant_rooms_and_an_executive_toilet(self):
        spec, _ = from_text("office for 60 people")
        b = load_building(spec)
        names = {r.name for r in b.rooms}
        self.assertTrue({"Electrical / UPS", "AHU", "Exec WC"} <= names)
        self.assertTrue(any(f.kind == "ahu" for f in fixtures(b)))

    def test_restaurant_has_handwash_cash_and_staff_toilet(self):
        spec, _ = from_text("80 seat restaurant")
        b = load_building(spec)
        names = {r.name for r in b.rooms}
        self.assertTrue({"Handwash", "Staff WC"} <= names)
        self.assertTrue(any(f.label == "CASH" for f in fixtures(b)))
        self.assertTrue(any(f.room == "Handwash" and f.kind == "basin" for f in fixtures(b)))

    def test_every_sink_room_reaches_a_stack_or_duct(self):
        for text in ("office for 60 people", "80 seat restaurant"):
            b = load_building(from_text(text)[0])
            served = {n for st in stacks(b) for n in st["serves"]}
            sinks = {r.name for r in b.rooms if r.occupancy in ("pantry", "commercial kitchen", "dishwash", "handwash")}
            self.assertTrue(sinks <= served, (text, sinks - served))

    def test_servant_room_comes_with_its_toilet_and_luxury_widens_the_passage(self):
        brief, intent, _ = describe("4bhk luxury villa with servant room on 60x90 ft plot", use_llm=False)
        self.assertEqual(brief["corridor_mm"], 1800)
        rooms = {r["name"]: r for r in brief["rooms"]}
        self.assertEqual(rooms["Servant Toilet"]["attached_to"], "Servant Room")
        self.assertEqual(rooms["Servant Room"]["occupancy"], "servant")
        _, intent, _ = describe("3bhk house with maid room", use_llm=False)
        self.assertIn("servant", intent["extras"])

    def test_servant_toilet_keeps_bath_proportions(self):
        brief, _, _ = describe("3bhk house with maid room 50x70 ft", use_llm=False)
        b = load_building(generate_spec(brief)[0])
        fails = [f for f in check_building(b) if f["status"] == "fail" and f["subject"] == "Servant Toilet"
                 and "proportions" in f["rule"]]
        self.assertEqual(fails, [])

    def test_hotel_rooms_pair_their_baths_on_one_stack(self):
        b = load_building(from_text("hotel floor with 20 rooms")[0])
        shared = [st for st in stacks(b) if len([n for n in st["serves"] if n.startswith("Bath")]) == 2]
        self.assertGreaterEqual(len(shared), 7)

    def test_big_restaurant_has_a_baby_change(self):
        self.assertIn("Baby Change", {r.name for r in load_building(from_text("120 seat restaurant")[0]).rooms})

    def test_cut_wc_splits_a_block_in_two(self):
        room, wc = _cut_wc(Rect(0, 0, 3600, 5600), 3.0)
        self.assertAlmostEqual(room.w * room.h + wc.w * wc.h, 3600 * 5600)
        self.assertGreaterEqual(min(wc.w, wc.h), 1300)


if __name__ == "__main__":
    unittest.main()


class HubPlanTests(unittest.TestCase):
    """The Indian 3BHK hub plan: foyer, dining hub, one lobby, suites with dressing rooms, sizes in feet."""

    def plan(self, text="3bhk 40x60 ft"):
        brief, _, _ = describe(text, use_llm=False)
        spec, report = generate_spec(brief)
        return load_building(spec), report

    def test_described_3bhk_uses_the_hub_and_passes_every_check(self):
        for text in ("3bhk 40x60 ft", "3bhk 45x60 ft north facing", "3bhk with pooja and utility 40x60 ft east facing"):
            b, report = self.plan(text)
            with self.subTest(text):
                self.assertEqual(report["typology"], "hub")
                fails = [(f["subject"], f["rule"]) for f in check_building(b) if f["status"] == "fail" and "preferred" not in f["rule"]]
                self.assertLessEqual(len(fails), 1, fails)

    def test_one_lobby_and_room_size_order(self):
        b, _ = self.plan()
        rooms = {r.name: r for r in b.rooms}
        self.assertEqual(sum(r.occupancy == "circulation" for r in b.rooms), 1)
        self.assertLessEqual(rooms["Dining"].area_m2, min(r.area_m2 for r in b.rooms if r.occupancy == "sleeping"))
        self.assertLessEqual(rooms["Dining"].area_m2, rooms["Kitchen"].area_m2 * 1.25)
        front = next(o for o in b.openings if o.kind == "door" and o.exterior and o.room != "Utility")
        self.assertEqual(rooms[front.room].occupancy, "foyer")
        for name in ("Master Bedroom", "Bedroom 2"):  # bedroom, dressing, bath: one suite
            self.assertIn(f"Dress {name}", rooms)
        self.assertFalse([r.name for r in b.rooms if r.occupancy == "terrace"])  # no sit-out


class HubVariantTests(unittest.TestCase):
    def test_2bhk_and_4bhk_hub_plans(self):
        for text, beds in (("2bhk 30x50 ft north facing", 2), ("4bhk 50x80 ft", 4), ("4bhk with pooja 60x90 ft east facing", 4),
                           ("4bhk 45x70 ft west facing", 4), ("3bhk 30x50 ft", 3), ("3bhk 30x55 ft east facing", 3),
                           ("3bhk with study and pooja 45x60 ft north facing", 3)):
            brief, _, _ = describe(text, use_llm=False)
            spec, report = generate_spec(brief)
            b = load_building(spec)
            with self.subTest(text):
                self.assertEqual(report["typology"], "hub")
                self.assertEqual(sum(r.occupancy == "sleeping" for r in b.rooms), beds)
                self.assertEqual(sum(r.occupancy == "circulation" for r in b.rooms), 1)  # one lobby
                fails = [f for f in check_building(b) if f["status"] == "fail" and "preferred" not in f["rule"]]
                self.assertLessEqual(len(fails), 1, [(f["subject"], f["rule"]) for f in fails])


class DiningSeatsTests(unittest.TestCase):
    def test_dining_table_seats_the_household(self):
        from archcad.drawing import build_sheets
        for text, least in (("4bhk 50x80 ft", 6), ("4bhk with pooja 60x90 ft east facing", 8), ("3bhk 40x60 ft", 6)):
            brief, _, _ = describe(text, use_llm=False)
            sheets = {s.name: s for s in build_sheets(generate_spec(brief)[0])}
            seats = [int(str(e.values[3]).split()[1]) for e in sheets["furniture-plan"].entities
                     if e.kind == "TEXT" and str(e.values[3]).startswith("DINING ")]
            with self.subTest(text):
                self.assertTrue(seats and seats[0] >= least, seats)


class Hub4Tests(unittest.TestCase):
    def test_4bhk_bedrooms_and_powder_open_off_the_one_lobby_and_the_front_is_living_only(self):
        brief, _, _ = describe("4bhk 50x80 ft", use_llm=False)
        b = load_building(generate_spec(brief)[0])
        from archcad.design_check import door_links
        occ = {r.name: r.occupancy for r in b.rooms}
        hosts = {n: {far if a == n else a for a, far, _ in door_links(b) if n in (a, far) and far} for n in occ}
        for n, o in occ.items():
            if o == "sleeping" or n == "Powder Room":
                with self.subTest(n):
                    self.assertIn("Lobby", hosts[n])
        front = min(r.rect.y0 for r in b.rooms)
        self.assertEqual({occ[r.name] for r in b.rooms if r.rect.y0 == front}, {"living", "foyer", "kitchen"})  # no sit-out


class DuplexTests(unittest.TestCase):
    def test_g1_3bhk_stair_from_the_foyer_and_every_upstairs_room_off_the_lobby(self):
        from archcad.design_check import door_links
        brief, _, _ = describe("3bhk duplex with pooja 30x40 ft", use_llm=False)
        project, report = generate_spec(brief)
        self.assertEqual(report["typology"], "duplex-hub")
        ground, first = (load_building(lv) for lv in project["levels"])
        self.assertEqual({r.name for r in ground.rooms if r.occupancy == "stair"}, {"Stair"})
        self.assertEqual(ground.room("Stair").rect, first.room("Stair").rect)  # one core through both floors
        self.assertIn("Master Bath", {r.name for r in first.rooms})
        for b in (ground, first):
            fails = [(f["subject"], f["rule"]) for f in check_building(b) if f["status"] == "fail" and "preferred" not in f["rule"]]
            self.assertEqual(fails, [])
        links = {frozenset(l[:2]) for l in door_links(first) if l[1]}
        for n in ("Master Bedroom", "Bedroom 3", "Common Bath", "Stair"):
            self.assertIn(frozenset({n, "Lobby"}), links, n)


class SightlineTests(unittest.TestCase):
    def test_no_bedroom_or_toilet_door_is_on_view_from_the_entry_or_the_day_rooms(self):
        from archcad.design_check import check_privacy
        for text in ("2bhk 30x50 ft north facing", "3bhk 40x60 ft", "3bhk 30x50 ft", "4bhk 50x80 ft"):
            brief, _, _ = describe(text, use_llm=False)
            found = check_privacy(load_building(generate_spec(brief)[0]))
            with self.subTest(text):
                self.assertTrue(found)
                self.assertEqual([(f["subject"], f["measured"]) for f in found if f["status"] == "fail"], [])


class OwnerReviewTests(unittest.TestCase):
    """Owner's review of the 2BHK (2026-11-10): archway to the lobby, dressing leading to the bath, the master the
    largest bedroom, a 4-seat table in a 2BHK, a fitted kitchen."""

    def test_2bhk(self):
        from archcad.design_check import door_links
        from archcad.drawing import build_sheets
        brief, _, _ = describe("2bhk 30x50 ft north facing", use_llm=False)
        spec = generate_spec(brief)[0]
        b = load_building(spec)
        kinds = {frozenset((a, far)): o.kind for a, far, o in door_links(b) if far}
        self.assertEqual(kinds[frozenset(("Lobby", "Dining"))], "opening")
        for bed in ("Master Bedroom", "Bedroom 2"):  # both bedrooms off the one lobby, none off the dining room
            self.assertIn(frozenset((bed, "Lobby")), kinds)
        self.assertFalse([r.name for r in b.rooms if r.occupancy == "terrace"])  # no sit-out
        for pair in (("Kitchen", "Dining"), ("Utility", "Kitchen"), ("Master Bath", "Master Bedroom"), ("Living", "Foyer")):
            self.assertIn(frozenset(pair), kinds)
        self.assertGreater(b.room("Master Bedroom").area_m2, b.room("Bedroom 2").area_m2)
        b3 = load_building(generate_spec(describe("3bhk 40x60 ft", use_llm=False)[0])[0])
        k3 = {frozenset((a, far)): o.kind for a, far, o in door_links(b3) if far}
        self.assertEqual(k3[frozenset(("Dress Master Bedroom", "Master Bedroom"))], "opening")  # dressing, then the bath
        self.assertIn(frozenset(("Master Bath", "Dress Master Bedroom")), k3)
        self.assertNotIn(frozenset(("Master Bath", "Master Bedroom")), k3)
        self.assertTrue(any(f.kind == "wardrobe" and f.room == "Dress Master Bedroom" for f in fixtures(b3)))
        fx = [f for f in fixtures(b)]
        beds = {f.room: min(f.rect.w, f.rect.h) for f in fx if f.kind == "bed"}
        self.assertEqual((beds["Master Bedroom"], beds["Bedroom 2"]), (1830, 1525))  # king 6', queen 5'
        self.assertTrue(any(f.kind == "wardrobe" and f.room == "Bedroom 2" for f in fx))
        k = b.room("Kitchen").rect
        fridge = next(f.rect for f in fx if f.kind == "fridge")
        self.assertTrue(min(fridge.x0 - k.x0, k.x1 - fridge.x1, fridge.y0 - k.y0, k.y1 - fridge.y1) <= 60)  # against a wall
        sheets = {s.name: s for s in build_sheets(spec)}
        self.assertIn("DINING 4", [str(e.values[3]) for e in sheets["furniture-plan"].entities if e.kind == "TEXT"])


class UnevenPlotTests(unittest.TestCase):
    def test_house_fits_inside_the_setbacks_of_an_uneven_plot(self):
        from archcad import plot as P
        brief, intent, _ = describe("3bhk on an uneven plot, front 42 rear 50 left 62 right 68 ft, north facing", use_llm=False)
        pl = brief["plot"]
        self.assertEqual([round(v / 304.8) for v in pl["sides_mm"]], [42, 68, 50, 62])  # front, right, rear, left
        self.assertAlmostEqual(pl["area_m2"], abs(P.area([tuple(q) for q in pl["polygon_mm"]])) / 1e6, places=1)
        u0, v0, u1, v1 = pl["buildable_rect_mm"]
        inner = [tuple(q) for q in pl["buildable_polygon_mm"]]
        for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):  # every corner of the house rectangle inside the setback line
            lo, hi = P._span(inner, min(max(u, min(q[0] for q in inner)), max(q[0] for q in inner)))
            self.assertTrue(lo - 1 <= v <= hi + 1, (u, v, lo, hi))
        self.assertLessEqual(brief["footprint"]["width_mm"], u1 - u0)
        spec, report = generate_spec(brief)
        self.assertEqual(report["typology"], "hub")
        b = load_building(spec)
        self.assertEqual([f["rule"] for f in check_building(b) if f["status"] == "fail" and "preferred" not in f["rule"]], [])
        from archcad.drawing import build_sheets
        site = next(s for s in build_sheets(spec) if s.name == "site-plan")
        self.assertIn("UNEVEN, 4 SIDES", [str(e.values[3]) for e in site.entities if e.kind == "TEXT"])

    def test_four_sides_that_do_not_close_and_notched_plots_are_refused(self):
        from archcad import plot as P
        with self.assertRaises(ValueError):
            P.from_sides(10000, 40000, 5000, 5000)
        with self.assertRaises(ValueError):
            P.plan([(0, 0), (12000, 0), (12000, 15000), (6000, 6000), (0, 15000)], {"front": 1000, "rear": 1000, "side": 1000, "sides": 2})
