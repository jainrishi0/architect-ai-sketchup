"""AI0: design decisions are data. The default specification reproduces the house exactly; a room-level change alters
only that room; invalid specifications are rejected naming the bad value; unresolved decisions are never guessed."""

import copy
import hashlib
import json
import unittest

from architect_engine import cad_house as H
from architect_engine import design_spec as D
from house_fixture import dump, profile


def _ops(design=None):
    return H.build(dump(), profile(), design=design)


def _zones(out):
    """operations grouped by zone, as hashes (zone = storey / room)."""
    z = {}
    for o in out["operations"]:
        key = "/".join(p["name"] for p in o["path"])
        z.setdefault(key, []).append(json.dumps(o, sort_keys=True))
    return {k: hashlib.sha256("".join(sorted(v)).encode()).hexdigest() for k, v in z.items()}


class DesignSpecTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = _ops()
        cls.zones = _zones(cls.base)

    def test_default_spec_is_the_pre_ai0_house(self):
        explicit = _ops(copy.deepcopy(D.DEFAULT))
        h = lambda o: hashlib.sha256(json.dumps(o["operations"], sort_keys=True).encode()).hexdigest()  # noqa: E731
        self.assertEqual(h(explicit), h(self.base))
        # pre-AI0 output (commit 0fa69ab, synthetic house): same op count, the same 6 floor finishes and 3 coves
        self.assertEqual(len(self.base["operations"]), 200)
        self.assertEqual(sum(o["name"].startswith("Cove ceiling") for o in self.base["operations"]), 3)

    def test_room_inventory(self):
        rooms = self.base["report"]["rooms"]
        self.assertEqual([r["id"] for r in rooms], ["G-R1", "G-R2", "G-R3", "F-R1", "F-R2", "F-R3"])
        by = {r["id"]: r for r in rooms}
        for r in rooms:
            self.assertGreater(r["area_m2"], 10)
            self.assertIn(r["type_source"], ("plan furniture", "drawing profile", "unknown", "design"))
        self.assertEqual({r["type"] for r in rooms}, {"living", "kitchen", "dining", "study", "bedroom", "bathroom"})
        kitchen = next(r for r in rooms if r["type"] == "kitchen")
        self.assertEqual(kitchen["type_source"], "drawing profile")  # no kitchen blocks: typed by the profile
        self.assertEqual(by[next(r["id"] for r in rooms if r["type"] == "bedroom")]["type_source"], "plan furniture")

    def test_one_room_change_touches_only_that_room(self):
        bed = next(r for r in self.base["report"]["rooms"] if r["type"] == "bedroom")
        out = _ops({"rooms": {bed["id"]: {"walls": "sage_paint", "floor": "terrazzo", "ceiling": {"type": "flat"}, "sources": {"walls": "user"}}}})
        changed = {k for k, v in _zones(out).items() if self.zones.get(k) != v}
        self.assertEqual(changed, {"First floor/Bedroom"})
        names = [o["name"] for o in out["operations"] if o["path"][1]["name"] == "Bedroom"]
        self.assertNotIn("Cove ceiling - First bedroom", names)
        lining = next(o for o in out["operations"] if o["name"] == "Wall finish - First bedroom")
        mats = {n["material"]["id"] for n in lining["tree"]["children"]}
        self.assertEqual(mats, {"sage_paint"})

    def test_room_type_and_name_override(self):
        study = next(r for r in self.base["report"]["rooms"] if r["type"] == "study")
        out = _ops({"rooms": {study["id"]: {"type": "bedroom", "name": "Guest bedroom"}}})
        zones = {o["path"][1]["name"] for o in out["operations"] if o["path"][0]["name"] == "First floor"}
        self.assertIn("Guest bedroom", zones)
        r = next(r for r in out["report"]["rooms"] if r["id"] == study["id"])
        self.assertEqual((r["type"], r["type_source"], r["name"]), ("bedroom", "design", "Guest bedroom"))

    def test_unresolved_is_left_out_and_reported(self):
        liv = next(r for r in self.base["report"]["rooms"] if r["type"] == "living")
        out = _ops({"rooms": {liv["id"]: {"sources": {"walls": "unresolved", "ceiling": "unresolved"}}}})
        names = [o["name"] for o in out["operations"]]
        self.assertNotIn("Wall finish - Ground living", names)
        self.assertNotIn("Cove ceiling - Ground living", names)
        self.assertIn({"room": liv["id"], "decision": "walls"}, out["report"]["unresolved"])
        self.assertIn({"room": liv["id"], "decision": "ceiling"}, out["report"]["unresolved"])

    def test_style_reaches_the_furniture_generators(self):
        out = _ops({"style": "japandi"})
        sofa = next(o for o in out["operations"] if o.get("item", {}).get("template") == "sofa_straight")
        self.assertEqual(sofa["item"]["spec"]["style"], "japandi")
        base_sofa = next(o for o in self.base["operations"] if o.get("item", {}).get("template") == "sofa_straight")
        self.assertNotEqual(json.dumps(sofa["tree"], sort_keys=True), json.dumps(base_sofa["tree"], sort_keys=True))  # real construction change

    def test_invalid_specs_are_rejected(self):
        bad = [({"colour": "red"}, "unknown keys"), ({"style": "baroque"}, "style"), ({"rooms": {"bedroom": {}}}, "room id"),
               ({"rooms": {"G-R1": {"floor": "gold_leaf"}}}, "unknown finish"), ({"rooms": {"G-R1": {"ceiling": {"type": "cove", "width_mm": 50}}}}, "width_mm"),
               ({"rooms": {"G-R1": {"sources": {"floor": "guess"}}}}, "sources"), ({"room_types": {"ballroom": {}}}, "room type"),
               ({"rooms": {"G-R1": {"walls": {"lower": "marble_tile"}}}}, "walls"), ({"rooms": {"G-R1": {"skirting": "yes"}}}, "skirting")]
        for spec, words in bad:
            with self.assertRaises(ValueError) as e:
                D.validate(spec)
            self.assertIn(words, str(e.exception), spec)

    def test_cove_needs_a_rectangle_until_ai2(self):
        """Polygon coves arrive in AI2 (Q7): a cove asked for a non-rectangular room is reported, not faked."""
        self.assertIn("cove_unsupported", self.base["report"])


if __name__ == "__main__":
    unittest.main()
