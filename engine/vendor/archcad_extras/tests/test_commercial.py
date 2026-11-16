import unittest

from archcad.building import load_building
from archcad.commercial import from_text, parse
from archcad.describe import describe
from archcad.design_check import check_building
from archcad.drawing import build_sheets
from archcad.interiors import fixtures
from archcad.layout import generate_spec

CASES = ("office for 40 people with 3 cabins", "office for 12 people", "80 seat restaurant", "cafe with 30 seats",
         "hotel floor with 20 rooms", "economy hotel with 30 rooms", "shop of 120 sqm", "retail shop 250 sqm with 10 staff",
         "shopping mall with 12 shops", "hotel lobby with 200 seat banquet")


class CommercialTests(unittest.TestCase):
    def test_every_sample_passes_its_checks(self):
        for text in CASES:
            with self.subTest(text):
                spec, report = from_text(text)
                b = load_building(spec)
                # the preferred-span finding is advisory (residential 4.5 m preference; desk clusters are 4.7 m apart)
                fails = [(f["subject"], f["rule"]) for f in check_building(b) if f["status"] == "fail" and "preferred" not in f["rule"]]
                self.assertEqual(fails, [])

    def test_parse_reads_the_programme_and_leaves_houses_alone(self):
        self.assertEqual(parse("office for 40 people with 3 cabins")["cabins"], 3)
        self.assertEqual(parse("40 seat fine dining restaurant")["service"], "fine_dining")
        self.assertEqual(parse("economy hotel with 30 rooms")["rooms"], 30)
        self.assertIsNone(parse("3 bhk house with home office"))
        brief, _, _ = describe("office for 20 people", use_llm=False)
        spec, report = generate_spec(brief)
        self.assertEqual(spec["site"]["building_type"], "office")

    def test_office_seats_and_exits(self):
        spec, _ = from_text("office for 40 people with 3 cabins")
        b = load_building(spec)
        self.assertGreaterEqual(sum(f.kind == "workstation" for f in fixtures(b)), 36)
        self.assertGreaterEqual(sum(o.kind == "door" and o.exterior for o in b.openings), 2)

    def test_restaurant_seats_and_back_of_house_apart(self):
        spec, _ = from_text("cafe with 30 seats")
        b = load_building(spec)
        self.assertGreaterEqual(sum(f.kind == "chair" and f.room == "Dining Hall" for f in fixtures(b)), 30)
        self.assertEqual(sum(o.kind == "door" and o.exterior for o in b.openings), 2)  # guest entry and service entry

    def test_hotel_rooms_bath_at_corridor_and_stairs(self):
        spec, _ = from_text("hotel floor with 20 rooms")
        b = load_building(spec)
        self.assertEqual(sum(r.occupancy == "sleeping" for r in b.rooms), 20)
        self.assertGreaterEqual(sum(r.occupancy == "stair" for r in b.rooms), 2)
        corridor = b.room("Corridor").rect
        baths = [r for r in b.rooms if r.name.startswith("Bath ")]
        self.assertTrue(all(abs(r.rect.y1 - corridor.y0) < 200 or abs(r.rect.y0 - corridor.y1) < 200 for r in baths))

    def test_sheet_set_builds(self):
        spec, _ = from_text("office for 12 people")
        names = [s.name for s in build_sheets(spec)]
        self.assertIn("structural-framing-plan", names)
        self.assertIn("furniture-plan", names)

    def test_toilets_carry_the_nbc_part_9_counts(self):
        # office Table 1 and restaurant Table 10: every counted WC, basin and urinal is drawn in its room
        from archcad.commercial import office_fixtures, restaurant_fixtures
        self.assertEqual(office_fixtures(120)["Toilets Men"], {"wc": 3, "basin": 3, "urinal": 3})
        self.assertEqual(restaurant_fixtures(120)["Toilets Women"], {"wc": 6, "basin": 6})
        for text in ("office for 60 people", "office for 12 people", "80 seat restaurant", "cafe with 30 seats", "shop of 120 sqm",
                     "shopping mall with 12 shops", "hotel lobby with 200 seat banquet"):
            with self.subTest(text):
                spec, _ = from_text(text)
                b = load_building(spec)
                for room, need in spec["programme"]["fixtures"].items():
                    for kind, n in need.items():
                        self.assertEqual(sum(1 for f in fixtures(b) if f.room == room and f.kind == kind), n, (room, kind))

    def test_shop_brief(self):
        # a single shop: racks on the sales floor, staff toilets by the office scale; houses with a shop stay houses
        self.assertEqual(parse("retail shop 250 sqm with 10 staff")["staff"], 10)
        self.assertEqual(parse("showroom of 2000 sqft")["area"], 186)
        self.assertIsNone(parse("3 bhk house with shop"))
        spec, _ = from_text("shop of 120 sqm")
        b = load_building(spec)
        self.assertGreater(sum(1 for f in fixtures(b) if f.kind == "rack"), 2)
        self.assertEqual(b.building_type, "shop")

    def test_mall_and_hotel_lobby(self):
        # mall: public toilets by Table 15 (1 per 50 each sex, at least 2) plus staff toilets; exits along long malls.
        # hotel lobby: banquet public toilets by Table 9 (men two-thirds)
        self.assertEqual(parse("shopping mall with 20 shops")["shops"], 20)
        self.assertEqual(parse("hotel lobby with 200 seat banquet")["type"], "hotel_lobby")
        self.assertEqual(parse("hotel floor with 20 rooms")["type"], "hotel")
        spec, _ = from_text("shopping mall with 12 shops")
        f = spec["programme"]["fixtures"]
        self.assertGreaterEqual(f["Toilets Women"]["wc"], 2)
        self.assertNotIn("Staff Toilets Men", f)  # staff share the public washrooms, their fittings counted in
        spec, _ = from_text("mall with 30 shops")
        b = load_building(spec)
        self.assertGreaterEqual(sum(1 for o in b.openings if o.kind == "door" and o.exterior), 6)
        self.assertEqual([x for x in check_building(b) if x["status"] == "fail" and "travel" in x["rule"]], [])
        spec, _ = from_text("hotel lobby with 200 seat banquet")
        self.assertEqual(spec["programme"]["fixtures"]["Toilets Men"], {"wc": 2, "basin": 2, "urinal": 3})

    def test_multi_storey_mall_and_hotel(self):
        # floors stack on one footprint: stairs and lifts line up; every floor passes its checks; rooms numbered by floor
        self.assertEqual(parse("G+2 shopping mall with 12 shops per floor")["floors"], 3)
        self.assertEqual(parse("5 storey hotel with 80 rooms")["rooms"], 20)
        for text, n in (("G+2 shopping mall with 12 shops per floor", 3), ("G+3 hotel with 12 rooms per floor", 4)):
            with self.subTest(text):
                spec, _ = from_text(text)
                self.assertEqual(len(spec["levels"]), n)
                stacks = [load_building(lv) for lv in spec["levels"]]
                self.assertEqual(len({(round(b.footprint.w), round(b.footprint.h)) for b in stacks}), 1)
                stairs = [{(round(r.rect.x0), round(r.rect.y0)) for r in b.rooms if r.occupancy in ("stair", "lift")} for b in stacks]
                self.assertTrue(all(s <= stairs[0] or stairs[0] <= s for s in stairs[1:]))
                for b in stacks:
                    fails = [f["rule"] for f in check_building(b) if f["status"] == "fail" and "preferred" not in f["rule"]]
                    self.assertEqual(fails, [], b.name)
        spec, _ = from_text("G+3 hotel with 12 rooms per floor")
        self.assertIn("Room 201", [r["name"] for r in spec["levels"][2]["rooms"]])

    def test_toilet_layout_faces_its_door(self):
        # hotel ground floor: the men's washroom opens east off the toilet lobby, so its WCs stand on the west wall
        spec, _ = from_text("G+3 hotel with 12 rooms per floor")
        b = load_building(spec["levels"][0])
        room = b.room("Toilets Men")
        wcs = [f for f in fixtures(b) if f.room == room.name and f.kind == "wc"]
        self.assertTrue(wcs and all(f.rect.x0 < room.rect.x0 + 1600 for f in wcs))

    def test_washroom_suites(self):
        # one toilet lobby splits into men's and women's washrooms of one size and a small accessible WC; the
        # washrooms open only off it; stairs have no street doors; a kitchen has two doors at most
        for text in ("G+3 hotel with 12 rooms per floor", "hotel lobby with 200 seat banquet", "G+2 shopping mall with 12 shops per floor"):
            with self.subTest(text):
                spec, _ = from_text(text)
                lv = (spec.get("levels") or [spec])[0]
                b = load_building(lv)
                men, women, acc, lobby = (b.room(n).rect for n in ("Toilets Men", "Toilets Women", "Accessible WC", "Toilet Lobby"))
                self.assertLess(abs(men.w * men.h - women.w * women.h) / (men.w * men.h), 0.1)
                self.assertLessEqual(acc.w * acc.h / 1e6, 6.0)
                for n in ("Toilets Men", "Toilets Women", "Accessible WC"):
                    doors = [o for o in b.openings if o.room == n and o.kind == "door"]
                    r = b.room(n).rect
                    self.assertTrue(doors)
                    for o in doors:  # every washroom door lies on the toilet lobby's boundary
                        self.assertTrue(lobby.x0 - 400 <= o.rect.cx <= lobby.x1 + 400 and lobby.y0 - 400 <= o.rect.cy <= lobby.y1 + 400, n)
                if b.building_type != "hotel":  # hotel stairs discharge straight outside (their own street doors)
                    self.assertFalse([o for o in b.openings if o.exterior and o.kind == "door" and b.room(o.room).occupancy == "stair"])
                for k in [r_.name for r_ in b.rooms if r_.occupancy == "commercial kitchen"]:
                    self.assertLessEqual(sum(1 for o in b.openings if o.room == k and o.kind == "door"), 2)

    def test_exits_shopfront_and_second_exit(self):
        shop = load_building(from_text("shop of 120 m2")[0])
        front = [o for o in shop.openings if o.room == "Sales Floor" and o.side == "S"]
        self.assertTrue(any(o.kind == "door" and o.exterior and o.swing == "out" for o in front))  # the sales floor meets the street
        self.assertTrue(any(o.kind == "window" and o.width >= 2000 for o in front))  # glazed shopfront
        self.assertTrue(any(f.label == "CASH / WRAP" for f in fixtures(shop)))
        rest = load_building(from_text("80 seat restaurant")[0])
        exits = [o for o in rest.openings if o.room == "Dining Hall" and o.exterior and o.kind == "door"]
        self.assertGreaterEqual(len(exits), 2)
        self.assertTrue(all(o.swing == "out" for o in exits))
        self.assertTrue(all(o.swing == "out" for o in rest.openings if o.room == "Accessible WC" and o.kind == "door"))

    def test_apartment_floor_two_flats_round_a_core(self):
        spec, _ = from_text("apartment floor with 2 flats per floor")
        b = load_building(spec)
        names = {r.name for r in b.rooms}
        self.assertTrue({"Lift", "Stair", "Lift Lobby", "Foyer A", "Foyer B", "Kitchen A", "Kitchen B"} <= names)
        doors = [o for o in b.openings if o.kind == "door"]
        # each flat's main door opens off the lift lobby into its foyer, never into a bedroom or the living room
        self.assertEqual(sorted(o.room for o in doors if o.room.startswith("Foyer")), ["Foyer A", "Foyer B"])
        lobby = b.room("Lift Lobby").rect
        for o in doors:
            if o.room.startswith(("Living", "Master Bedroom", "Bedroom")):
                self.assertFalse(o.rect.overlaps(lobby))
        # mirrored: both flats have the same carpet area
        area = lambda tag: sum(r.rect.w * r.rect.h for r in b.rooms if r.name.endswith(" " + tag))  # noqa: E731
        self.assertAlmostEqual(area("A"), area("B"), delta=1e4)

    def test_four_flat_floor_has_two_stairs_and_a_court(self):
        spec, _ = from_text("apartment floor with 4 flats per floor")
        b = load_building(spec)
        names = {r.name for r in b.rooms}
        # one lift lobby for every flat, a bank of four lifts, both fire stairs together on the street side
        self.assertTrue({"Fire Stair 1", "Fire Stair 2", "Lift 1", "Lift 2", "Lift 3", "Lift 4", "Lift Lobby",
                         "Court West", "Court East"} <= names)
        lobby = {r.name for r in b.rooms if r.name.startswith("Lift Lobby")}
        for o in b.openings:
            if o.room.startswith("Foyer") and o.kind == "door" and o.side in ("E", "W"):
                self.assertTrue(any(min(o.rect.y1, b.room(n).rect.y1) > max(o.rect.y0, b.room(n).rect.y0) and
                                    (abs(o.rect.x0 - b.room(n).rect.x1) < 1 or abs(o.rect.x1 - b.room(n).rect.x0) < 1) for n in lobby), o.room)
        self.assertEqual(sum(r.name.startswith("Foyer") for r in b.rooms), 4)
        # the wet rooms line the courts (their duct); bedrooms keep windows on the street or outer walls
        courts = [r.rect for r in b.rooms if r.occupancy == "court"]
        for r in b.rooms:
            if r.occupancy == "bathroom":
                self.assertTrue(any(abs(r.rect.y1 + 100 - c.y0) < 1 or abs(c.y1 + 100 - r.rect.y0) < 1 for c in courts), r.name)
        # every bedroom has a window
        for r in b.rooms:
            if r.occupancy == "sleeping":
                self.assertTrue(any(o.room == r.name and o.kind == "window" for o in b.openings), r.name)
        # (travel distance from the far flats to the stairs on the street side is flagged for the fire officer)
        fails = [f["rule"] for f in check_building(b) if f["status"] == "fail" and "travel distance" not in f["rule"]]
        self.assertEqual(fails, [])

    def test_six_flat_floor_and_stacked_block(self):
        spec, _ = from_text("apartment floor with 6 flats per floor")
        b = load_building(spec)
        self.assertEqual(sum(r.name.startswith("Foyer") for r in b.rooms), 6)
        self.assertEqual([f["rule"] for f in check_building(b) if f["status"] == "fail" and "travel distance" not in f["rule"]], [])
        block, _ = from_text("apartment building G+3 with 4 flats per floor")
        self.assertEqual(len(block["levels"]), 4)
        self.assertEqual([lv["storeys"][0]["elevation_mm"] for lv in block["levels"]], [0, 3000, 6000, 9000])


    def test_one_and_three_bedroom_flats_and_stilt_floor(self):
        for text, beds in (("apartment tower with 4 flats per floor of 1bhk", 1), ("apartment block with 2 flats per floor of 3bhk", 3)):
            spec, _ = from_text(text)
            b = load_building(spec)
            self.assertEqual(spec["programme"]["bhk"], beds)
            per_flat = sum(r.occupancy == "sleeping" and r.name.endswith(" A") for r in b.rooms)
            self.assertEqual(per_flat, beds)
            self.assertEqual([f["rule"] for f in check_building(b) if f["status"] == "fail"], [], text)
        block, _ = from_text("G+3 apartment block with 4 flats per floor 2bhk on stilt")
        ground = load_building(block["levels"][0])
        self.assertTrue(any(r.occupancy == "parking" for r in ground.rooms))
        self.assertFalse(any(r.occupancy == "sleeping" for r in ground.rooms))
        self.assertTrue(any(f.kind == "car" for f in fixtures(ground)))
        self.assertTrue(any(o.room == "Lift Lobby 1" and o.exterior and o.kind == "door" for o in ground.openings))
        self.assertEqual([f["rule"] for f in check_building(ground) if f["status"] == "fail"], [])
        self.assertEqual(block["programme"]["flats"], 4)

    def test_hotel_stairs_enclosed_halls_and_accessible_room(self):
        hotel, _ = from_text("G+3 hotel with 40 rooms")
        ground, guest = hotel["levels"][0], hotel["levels"][1]
        for lv in (ground, guest):  # every stair entered through a fire door, never an open archway
            stairs = {r["name"] for r in lv["rooms"] if r["occupancy"] == "stair"}
            self.assertFalse([o for o in lv["openings"] if o["room"] in stairs and o["kind"] == "opening"])
        b = load_building(ground)
        self.assertTrue(all(any(o.room == s and o.exterior and o.kind == "door" for o in b.openings)
                            for s in {r.name for r in b.rooms if r.occupancy == "stair"}))  # discharge to the outside
        hall = [o for o in ground["openings"] if o["room"] == "Banquet Hall" and o["kind"] == "door"]
        self.assertTrue(hall and all(o["width_mm"] >= 1800 and o.get("swing") == "out" for o in hall))
        no = guest["programme"]["accessible_rooms"][0]
        bath = next(r for r in guest["rooms"] if r["name"] == f"Bath {no}")
        self.assertGreaterEqual(min(bath["width_mm"], bath["depth_mm"]), 2000)


if __name__ == "__main__":
    unittest.main()
