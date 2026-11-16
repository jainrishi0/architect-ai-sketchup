import json
from pathlib import Path
import unittest

from archcad.building import load_building
from archcad.drawing import build_sheets, interior_rooms
from archcad.interiors import fixtures
from archcad.layout import generate_spec

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "benchmark" / "two-bedroom-apartment" / "apartment.json").read_text(encoding="utf-8"))
BRIEF = json.loads((ROOT / "benchmark" / "brief-3bhk.json").read_text(encoding="utf-8"))


def specs():
    return [("benchmark", SPEC), ("3bhk", generate_spec(BRIEF)[0])]


class FixtureModelTests(unittest.TestCase):
    def test_fixtures_sit_inside_their_rooms(self):
        for name, spec in specs():
            b = load_building(spec)
            rooms = {r.name: r.rect for r in b.rooms}
            for f in fixtures(b):
                r, q = rooms[f.room], f.rect
                with self.subTest(plan=name, fixture=f.label, room=f.room):
                    self.assertTrue(r.x0 <= q.x0 < q.x1 <= r.x1 and r.y0 <= q.y0 < q.y1 <= r.y1)
                    self.assertLess(f.z0, f.z1)

    def test_wall_units_skip_windows_on_their_wall(self):
        for name, spec in specs():
            b = load_building(spec)
            for f in fixtures(b):
                if f.kind != "wall-unit":
                    continue
                for o in b.openings:
                    if o.kind == "window" and o.room == f.room and o.side == "S":
                        a, c = o.along()
                        with self.subTest(plan=name, unit=f.label, window=o.name):
                            self.assertTrue(f.rect.x1 <= a or f.rect.x0 >= c)

    def test_every_kitchen_and_wet_room_gets_an_elevation_sheet(self):
        for name, spec in specs():
            b = load_building(spec)
            sheets = {s.name: s for s in build_sheets(spec)}
            expected = interior_rooms(b)
            self.assertTrue(expected)
            for r in expected:
                with self.subTest(plan=name, room=r.name):
                    self.assertTrue(any(n.startswith("interior-elevations-") and r.name.upper() in s.title for n, s in sheets.items()))

    def test_finish_schedule_lists_every_room_and_all_joinery(self):
        b = load_building(SPEC)
        sheet = next(s for s in build_sheets(SPEC) if s.name == "finish-schedule")
        text = " ".join(t for t in _texts(sheet))
        for r in b.rooms:
            self.assertIn(r.name, text)
        joinery = [f for f in fixtures(b) if f.joinery]
        self.assertIn(f"J{len(joinery):02d}", text)


def _texts(sheet):
    for e in sheet.entities:
        if e.kind == "TEXT":
            yield str(e.values[3])


class BedroomTests(unittest.TestCase):
    def test_bedroom_furniture_fits_without_collisions_door_swings_or_wardrobe_on_windows(self):
        from archcad.interiors import door_swings
        def overlap(a, c):
            return max(0.0, min(a.x1, c.x1) - max(a.x0, c.x0)) * max(0.0, min(a.y1, c.y1) - max(a.y0, c.y0))
        duplex = json.loads((ROOT / "benchmark" / "brief-duplex.json").read_text(encoding="utf-8"))
        all_specs = [s for _, s in specs()] + generate_spec(duplex)[0]["levels"]
        for spec in all_specs:
            b = load_building(spec)
            fx = fixtures(b)
            for room in (r for r in b.rooms if r.occupancy == "sleeping"):
                items = [f for f in fx if f.room == room.name]
                kinds = [f.kind for f in items]
                with self.subTest(room=room.name):
                    self.assertIn("bed", kinds)
                    self.assertIn("wardrobe", kinds)
                    for i, a in enumerate(items):
                        for c in items[i + 1:]:
                            self.assertEqual(overlap(a.rect, c.rect), 0, (a.kind, c.kind))
                        for sw in door_swings(b, room):
                            self.assertEqual(overlap(a.rect, sw), 0, a.kind)
                    ward = next(f for f in items if f.kind == "wardrobe")
                    for o in b.openings:
                        if o.kind == "window" and o.room == room.name and o.side == ward.backs_onto:
                            lo, hi = o.along()
                            span = (ward.rect.x0, ward.rect.x1) if o.side in ("N", "S") else (ward.rect.y0, ward.rect.y1)
                            self.assertFalse(lo < span[1] and span[0] < hi, "wardrobe in front of a window")


class BathroomTests(unittest.TestCase):
    def test_sanitaryware_does_not_overlap(self):
        def overlap(a, c):
            return max(0.0, min(a.x1, c.x1) - max(a.x0, c.x0)) * max(0.0, min(a.y1, c.y1) - max(a.y0, c.y0))
        allowed = {frozenset(("mirror", "basin")), frozenset(("cistern", "wc")),
                   frozenset(("vanity", "basin")), frozenset(("vanity", "mirror"))}  # the basin sits in its vanity, the mirror over it
        duplex = json.loads((ROOT / "benchmark" / "brief-duplex.json").read_text(encoding="utf-8"))
        for spec in [s for _, s in specs()] + generate_spec(duplex)[0]["levels"]:
            b = load_building(spec)
            fx = fixtures(b)
            for room in (r for r in b.rooms if r.occupancy in ("bathroom", "toilet")):
                items = [f for f in fx if f.room == room.name]
                for i, a in enumerate(items):
                    for c in items[i + 1:]:
                        if frozenset((a.kind, c.kind)) in allowed:
                            continue
                        with self.subTest(room=room.name, pair=(a.kind, c.kind)):
                            self.assertEqual(overlap(a.rect, c.rect), 0)


def sample_buildings():
    out = [(n, load_building(sp)) for n, sp in specs()]
    for n in ("brief-3bhk-vastu", "brief-duplex"):
        spec = generate_spec(json.loads((ROOT / "benchmark" / f"{n}.json").read_text(encoding="utf-8")))[0]
        out += [(f"{n}-{i}", load_building(lv)) for i, lv in enumerate(spec.get("levels", [spec]))]
    return out


class BedAndDiningTests(unittest.TestCase):
    def test_bed_head_never_on_a_window_wall_unless_noted(self):
        beds = 0
        for name, b in sample_buildings():
            for f in (f for f in fixtures(b) if f.kind == "bed"):
                beds += 1
                glazed = any(o.kind == "window" and o.room == f.room and o.side == f.backs_onto for o in b.openings)
                with self.subTest(plan=name, room=f.room):
                    self.assertTrue(not glazed or "window wall" in f.note, f.note)
        self.assertGreater(beds, 3)

    def test_dining_gets_crockery_unit_and_centred_chandelier(self):
        from archcad.drawing import _dining_pieces, _rcp
        from archcad.interiors import _door_openings
        seen = 0
        for name, b in sample_buildings():
            sheet = _rcp(b)
            for room in (r for r in b.rooms if r.occupancy == "dining"):
                pcs = _dining_pieces(b, room)
                tab = next(q for k, q in pcs if k == "DINING-TABLE")
                cro = [q for k, q in pcs if k == "CROCKERY"]
                with self.subTest(plan=name, room=room.name):
                    self.assertEqual(len(cro), 1)
                    q = cro[0]
                    self.assertAlmostEqual(min(q.w, q.h), 450, delta=2)
                    self.assertTrue(room.rect.x0 - 1 <= q.x0 and q.x1 <= room.rect.x1 + 1 and room.rect.y0 - 1 <= q.y0 and q.y1 <= room.rect.y1 + 1)
                    self.assertFalse(any(max(0, min(q.x1, d.x1) - max(q.x0, d.x0)) * max(0, min(q.y1, d.y1) - max(q.y0, d.y0)) > 0
                                         for d in _door_openings(b, room, 900)))
                    seen += 1
                    self.assertTrue(any(e.kind == "TEXT" and e.values[3] == "CHANDELIER" and abs(e.values[0] - tab.cx) < 1 for e in sheet.entities))
        self.assertGreater(seen, 1)
