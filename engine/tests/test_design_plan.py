"""AI4 NL design, stages 2-4 together: five acceptance requests as recorded model answers -> validated plans, plus a live
test that runs only when Ollama answers on this computer. The plan changes data only; structure is never an edit."""

import copy
import json
import os
import unittest
from unittest import mock

from architect_engine import concepts as C
from architect_engine import design_plan as P
from architect_engine import design_spec as DS
from architect_engine import llm, server

ROOMS = [{"id": "G-R1", "name": "Master bedroom", "type": "bedroom"}, {"id": "G-R2", "name": "Bedroom 2", "type": "bedroom"},
         {"id": "G-R3", "name": "Bedroom 3", "type": "bedroom"}, {"id": "G-R4", "name": "Living room", "type": "living"},
         {"id": "G-R5", "name": "Kitchen", "type": "kitchen"}, {"id": "G-R6", "name": "Bathroom", "type": "bathroom"}]

# What the model answered (recorded / hand-written in the schema's shape) for each acceptance request.
BASE = {"expressible": True, "scope": [], "style": None, "concept": None, "mood": [], "variation": "none", "asks": [], "avoid": [], "unclear": []}
ACCEPT = {
    "Make all bedrooms warm and minimalistic": dict(BASE, scope=["type:bedroom"], mood=["warm", "minimalistic"]),
    "Give the master bedroom a luxurious contemporary design": dict(BASE, scope=["room:G-R1"], style="contemporary", mood=["luxurious", "contemporary"]),
    "Use natural oak flooring throughout the house": dict(BASE, scope=["house"], asks=[{"area": "floor", "phrase": "natural oak", "action": "set"}]),
    "Make the living room more elegant without changing its layout": dict(BASE, scope=["type:living"], mood=["elegant"], avoid=["changing the layout"]),
    "Give each bedroom a different colour palette while maintaining a consistent overall design language":
        dict(BASE, scope=["type:bedroom"], style="contemporary", variation="per_room_palette", mood=["consistent"]),
}


def fake(answer):
    def post(path, body, timeout=0):
        if path == "/api/version":
            return {"version": "0.40.15"}
        if path == "/api/tags":
            return {"models": [{"name": "qwen3:14b"}]}
        return {"message": {"content": json.dumps(answer)}}
    return post


def run(text, design=None):
    with mock.patch.object(llm, "_post", fake(ACCEPT[text])):
        return P.job({"text": text, "design": design, "rooms": ROOMS})


def eff(plan, rid, kind):
    return DS.room(DS.complete(plan["design"]), rid, kind)


class Acceptance(unittest.TestCase):
    def check_plan(self, out):
        plan = out["plan"]
        self.assertFalse(out["applied"])
        DS.validate(plan["design"])  # the resulting design is valid
        self.assertEqual(plan["rejected"], [])
        self.assertTrue(plan["edits"])
        self.assertEqual({e["field"] for e in plan["edits"]} - set(DS.FIELDS) - {"concept"}, set())  # only design-spec fields: no structure
        return plan

    def test_1_all_bedrooms_warm_and_minimalistic(self):
        plan = self.check_plan(run("Make all bedrooms warm and minimalistic"))
        self.assertIn("minimalist_calm", plan["notes"][0])  # the specific mood beats "warm"
        want = C.CONCEPTS["minimalist_calm"]["room_types"]["bedroom"]
        for r in ROOMS[:3]:
            e = eff(plan, r["id"], "bedroom")
            self.assertEqual((e["walls"], e["floor"]), (want["walls"], want["floor"]))
        self.assertEqual([x["id"] for x in plan["before_after"]], ["G-R1", "G-R2", "G-R3"])  # living, kitchen, bath untouched
        self.assertEqual(eff(plan, "G-R4", "living"), eff({"design": DS.complete(None)}, "G-R4", "living"))

    def test_2_master_bedroom_luxurious_contemporary(self):
        plan = self.check_plan(run("Give the master bedroom a luxurious contemporary design"))
        want = C.CONCEPTS["modern_luxury"]["room_types"]["bedroom"]
        e = eff(plan, "G-R1", "bedroom")
        self.assertEqual((e["walls"], e["floor"], e["style"], e["panels"]), (want["walls"], want["floor"], "contemporary", C.CONCEPTS["modern_luxury"].get("panels", {}).get("bedroom")))
        self.assertEqual([x["id"] for x in plan["before_after"]], ["G-R1"])  # only the master bedroom
        self.assertEqual(plan["design"]["rooms"]["G-R1"]["sources"]["walls"], "user")

    def test_3_natural_oak_floor_throughout(self):
        plan = self.check_plan(run("Use natural oak flooring throughout the house"))
        for r in ROOMS:
            e = eff(plan, r["id"], r["type"])
            if r["type"] in P.DRY:
                self.assertEqual(e["floor"], "oak_floor", r["id"])
            else:  # wet rooms keep their tile / stone
                self.assertNotEqual(e["floor"], "oak_floor", r["id"])
        self.assertEqual(plan["edits"][0]["target"], "house")
        self.assertIn("natural oak", plan["edits"][0]["why"])

    def test_4_living_room_more_elegant_layout_untouched(self):
        plan = self.check_plan(run("Make the living room more elegant without changing its layout"))
        want = C.CONCEPTS["classic_elegance"]["room_types"]["living"]
        e = eff(plan, "G-R4", "living")
        self.assertEqual((e["walls"], e["floor"]), (want["walls"], want["floor"]))
        self.assertEqual([x["id"] for x in plan["before_after"]], ["G-R4"])
        self.assertIn("structure and layout untouched", plan["summary"])
        self.assertEqual(plan["unsupported"], [])

    def test_5_each_bedroom_a_different_palette_one_language(self):
        plan = self.check_plan(run("Give each bedroom a different colour palette while maintaining a consistent overall design language"))
        es = [eff(plan, r["id"], "bedroom") for r in ROOMS[:3]]
        self.assertEqual(len({e["walls"] for e in es}), 3)  # three different palettes
        self.assertEqual({e["style"] for e in es}, {"contemporary"})  # one style
        self.assertEqual(len({e["floor"] for e in es}), 1)  # one floor, one ceiling, one skirting
        self.assertEqual(len({json.dumps(e["ceiling"]) for e in es}), 1)
        self.assertEqual(len({json.dumps(e["skirting"]) for e in es}), 1)
        self.assertEqual(plan["questions"], [])


class Plan(unittest.TestCase):
    def mk(self, **kw):
        return dict(BASE, scope=["type:living"], **kw)

    def test_input_design_is_not_changed(self):
        d = DS.complete(None)
        before = copy.deepcopy(d)
        P.make_plan(self.mk(asks=[{"area": "floor", "phrase": "dark parquet", "action": "set"}]), d, ROOMS)
        self.assertEqual(d, before)

    def test_all_design_spec_fields_are_reachable(self):
        asks = [("floor", "walnut"), ("floor_pattern", "herringbone"), ("walls", "sage"), ("feature_wall", "north walnut"), ("ceiling", "cove"),
                ("panels", "wainscot"), ("skirting", "tall"), ("rails", "dado and picture rail"), ("lighting", "pendant and track")]
        plan = P.make_plan(self.mk(style="japandi", asks=[{"area": a, "phrase": p, "action": "set"} for a, p in asks]), None, ROOMS)
        self.assertEqual(plan["rejected"], [])
        fields = {e["field"] for e in plan["edits"]}
        self.assertEqual(fields, {"style", "floor", "floor_pattern", "walls", "wall_feature", "ceiling", "panels", "skirting", "rails", "lighting"})
        e = eff(plan, "G-R4", "living")
        self.assertEqual((e["wall_feature"], e["rails"], e["lighting"]), ({"side": "N", "finish": "walnut_panel"}, {"dado": True, "picture": True}, {"pendants": True, "track": True}))
        self.assertEqual(e["floor_pattern"], "herringbone")

    def test_ceiling_feature_and_border_free_fields(self):
        plan = P.make_plan(self.mk(asks=[{"area": "ceiling_feature", "phrase": "walnut slatted ceiling", "action": "set"}]), None, ROOMS)
        self.assertEqual(plan["rejected"], [])
        c = eff(plan, "G-R4", "living")["ceiling"]
        self.assertEqual((c["feature"], c["feature_finish"], c["type"]), ("slats", "walnut", "false"))

    def test_unknown_material_is_reported_not_guessed(self):
        plan = P.make_plan(self.mk(asks=[{"area": "floor", "phrase": "rattan", "action": "set"}]), None, ROOMS)
        self.assertEqual(plan["edits"], [])
        self.assertEqual(plan["unresolved"][0]["phrase"], "rattan")
        self.assertTrue(plan["questions"])

    def test_mood_only_wall_asks_a_question_with_candidates(self):
        plan = P.make_plan(self.mk(asks=[{"area": "walls", "phrase": "warm", "action": "set"}]), None, ROOMS)
        self.assertEqual(plan["edits"], [])
        self.assertEqual(len(plan["unresolved"][0]["candidates"]), 3)
        self.assertIn("Options", plan["questions"][0])

    def test_warm_light_is_planned_and_a_piano_is_reported(self):
        plan = P.make_plan(self.mk(asks=[{"area": "lighting", "phrase": "warm light", "action": "set"}, {"area": "furniture", "phrase": "a grand piano", "action": "add"}]), None, ROOMS)
        self.assertEqual([(e["field"], e["value"]) for e in plan["edits"]], [("light", {"kelvin": 2700})])
        self.assertEqual(plan["unsupported"][0]["area"], "furniture")
        self.assertIn("no piece named that the plan knows", plan["unsupported"][0]["reason"])

    def test_validator_rejection_is_listed_and_design_unchanged(self):
        bad = dict(BASE, scope=["room:ZZZ"], asks=[{"area": "floor", "phrase": "natural oak", "action": "set"}])  # not an id like G-R1
        plan = P.make_plan(bad, None, ROOMS)
        self.assertEqual((plan["edits"], len(plan["rejected"])), ([], 1))
        self.assertIn("not like G-R1", plan["rejected"][0]["reason"])
        self.assertEqual(plan["design"], DS.complete(None))

    def test_no_scope_and_not_expressible_ask_questions(self):
        self.assertIn("Which rooms", P.make_plan(dict(BASE, asks=[{"area": "floor", "phrase": "oak", "action": "set"}]), None, ROOMS)["questions"][0])
        plan = P.make_plan(dict(BASE, expressible=False, unclear=["move the wall?"]), None, ROOMS)
        self.assertEqual(plan["edits"], [])
        self.assertEqual(len(plan["questions"]), 2)

    def test_palette_needs_two_rooms_and_a_language(self):
        one = P.make_plan(dict(BASE, scope=["room:G-R1"], style="modern", variation="per_room_palette"), None, ROOMS)
        self.assertTrue(any("at least two" in q for q in one["questions"]))
        nolang = P.make_plan(dict(BASE, scope=["type:bedroom"], variation="per_room_palette"), None, ROOMS)
        self.assertTrue(any("design language" in q for q in nolang["questions"]))
        self.assertEqual(len({eff(nolang, r["id"], "bedroom")["walls"] for r in ROOMS[:3]}), 3)

    def test_existing_user_decision_kept_by_concept_on_house(self):
        d = DS.complete({"rooms": {"G-R1": {"floor": "parquet_dark", "sources": {"floor": "user"}}}})
        plan = P.make_plan(dict(BASE, scope=["house"], concept="japandi_calm"), d, ROOMS)
        self.assertEqual(plan["design"]["rooms"]["G-R1"]["floor"], "parquet_dark")
        self.assertEqual(plan["design"]["concept"], "japandi_calm")


class Job(unittest.TestCase):
    def test_registered_and_changes_nothing(self):
        self.assertIn("design.plan", server.KINDS)
        out = server.KINDS["design.plan"]({"text": "x", "intent": ACCEPT["Use natural oak flooring throughout the house"], "rooms": ROOMS}, mock.Mock())
        self.assertEqual(set(out), {"intent", "plan", "before_after", "model", "warnings", "applied"})
        self.assertFalse(out["applied"])
        self.assertEqual(out["before_after"][0]["changes"]["floor"], {"before": "parquet_oak", "after": "oak_floor"})

    def test_bad_intent_and_bad_design_are_refused(self):
        with self.assertRaises(ValueError):
            P.job({"intent": dict(BASE, scope=["room:NOPE-9"], asks=[{"area": "floor", "phrase": "oak", "action": "set"}]), "rooms": ROOMS})
        with self.assertRaises(ValueError):
            P.job({"intent": BASE, "rooms": ROOMS, "design": {"bogus": 1}})

    def test_plan_is_json_serialisable(self):
        for text in ACCEPT:
            json.dumps(run(text))


def _live_model():
    try:
        return llm.status().get("model")
    except Exception:
        return None


B = {"expressible": True, "scope": [], "style": None, "concept": None, "mood": [], "variation": "none", "asks": [], "avoid": [], "unclear": []}


class Words(unittest.TestCase):
    def test_without_changing_the_floor_keeps_it(self):
        p = P.make_plan(dict(B, scope=["house"], mood=["luxurious"], avoid=["changing the floor"]), None, ROOMS)
        self.assertEqual(p["rejected"], [])
        self.assertTrue(p["edits"])
        self.assertFalse([e for e in p["edits"] if e["field"] in ("floor", "floor_pattern", "floor_border")])
        for r in p["before_after"]:
            self.assertNotIn("floor", r["changes"])
        self.assertTrue(any("kept as built" in n for n in p["notes"]))

    def test_darker_walls_from_each_rooms_own_finish(self):
        d = DS.complete(None)
        d["rooms"]["G-R1"] = {"walls": "white_paint", "sources": {"walls": "user"}}
        p = P.make_plan(dict(B, scope=["room:G-R1"], asks=[{"area": "walls", "phrase": "a bit darker", "action": "set"}]), d, ROOMS)
        self.assertEqual([(e["target"], e["field"], e["value"]) for e in p["edits"]], [("room:G-R1", "walls", "greige_paint_pale")])  # the nearest step darker (AI4 paint shades)

    def test_relative_never_jumps_category(self):
        d = DS.complete(None)
        d["rooms"]["G-R1"] = {"walls": "paint_warm_white", "sources": {"walls": "user"}}
        p = P.make_plan(dict(B, scope=["room:G-R1"], asks=[{"area": "walls", "phrase": "cooler", "action": "set"}]), d, ROOMS)
        self.assertEqual(p["edits"], [])
        self.assertTrue(any("no walls finish of the same kind" in q for q in p["questions"]))

    def test_darker_oak_is_a_material_not_a_step(self):
        p = P.make_plan(dict(B, scope=["room:G-R1"], asks=[{"area": "floor", "phrase": "dark oak", "action": "set"}]), None, ROOMS)
        self.assertEqual(p["edits"][0]["value"], "parquet_dark")

    def test_floor_border(self):
        p = P.make_plan(dict(B, scope=["type:living"], asks=[{"area": "floor_border", "phrase": "250 mm walnut border", "action": "add"}]), None, ROOMS)
        self.assertEqual(p["rejected"], [])
        v = p["edits"][0]["value"]
        self.assertEqual(v["width_mm"], 250)
        self.assertIn(v["finish"], ("walnut_panel", "parquet_dark"))
        DS.validate(p["design"])


class RoomLevel(unittest.TestCase):
    def plan(self, scope, *asks, materials=()):
        return P.make_plan(dict(B, scope=scope, asks=[{"area": ar, "phrase": ph, "action": ac} for ar, ph, ac in asks]), None, ROOMS, materials)

    def test_warm_dim_light_per_room(self):
        p = self.plan(["type:bedroom"], ("lighting", "warm dim light", "set"))
        self.assertEqual(p["rejected"], [])
        self.assertEqual({e["target"] for e in p["edits"]}, {"room:G-R1", "room:G-R2", "room:G-R3"})  # room types never carry it
        self.assertEqual(DS.room(p["design"], "G-R1", "bedroom")["light"], {"kelvin": 2700, "level": "dim"})
        self.assertEqual(P.make_plan(dict(B, scope=["room:G-R4"], asks=[{"area": "lighting", "phrase": "3500K lights", "action": "set"}]), None, ROOMS)["edits"][0]["value"], {"kelvin": 3500})

    def test_remove_and_add_pieces_merge(self):
        p = self.plan(["room:G-R4"], ("furniture", "the coffee table", "remove"), ("decor", "a plant", "add"), ("decor", "some artwork", "add"))
        self.assertEqual(p["rejected"], [])
        self.assertEqual(DS.room(p["design"], "G-R4", "living")["furniture"], {"remove": ["coffee table"], "add": ["plant", "art"]})

    def test_adding_a_sofa_is_planned_and_its_look_is_said_not_faked(self):
        p = self.plan(["room:G-R4"], ("furniture", "a leather sofa", "add"))
        self.assertEqual([(e["field"], e["value"]) for e in p["edits"]], [("furniture", {"add": ["sofa"]})])
        self.assertTrue(any("leather" in q and "not applied" in q for q in p["questions"]), p["questions"])

    def test_model_material_by_name(self):
        mats = ["Architextures Oak Herringbone 01", "AmbientCG Travertine 004", "white_paint"]
        p = self.plan(["room:G-R4"], ("floor", "the Architextures oak herringbone", "set"), materials=mats)
        self.assertEqual(DS.room(p["design"], "G-R4", "living")["materials"], {"floor": "Architextures Oak Herringbone 01"})
        p = self.plan(["room:G-R4"], ("floor", "natural oak", "set"), materials=mats)  # plain words: the library finish, not the model's
        self.assertEqual(p["edits"][0]["value"], "oak_floor")

    def test_validator_refuses_bad_room_values(self):
        for bad in ({"light": {"kelvin": 9000}}, {"light": {"level": "blinding"}}, {"furniture": {"add": ["piano"]}}, {"furniture": {"use": {"sofa": "/etc/x.skp"}}},
                    {"furniture": {"use": {"sofa": "sofa/../../x.skp"}}}, {"furniture": {"use": {"wardrobe": "wardrobe/a.skp"}}}, {"materials": {"ceiling": "x"}}):
            with self.assertRaises(ValueError):
                DS.validate({"rooms": {"G-R1": bad}})


class LiveFindings(unittest.TestCase):
    """What qwen3:14b answered in SketchUp on 2026-11-14, as recorded intents: each was planned wrongly before the fix."""

    def test_warm_dim_light_is_light_not_a_concept(self):
        p = P.make_plan(dict(B, scope=["room:G-R4"], mood=["warm"], asks=[{"area": "lighting", "phrase": "dim light", "action": "set"}]), None, ROOMS)
        self.assertEqual([(e["field"], e["value"]) for e in p["edits"]], [("light", {"kelvin": 2700, "level": "dim"})])

    def test_darker_study_walls_take_the_deep_shade(self):
        d = DS.complete(None)
        d["rooms"]["G-R4"] = {"walls": "sage_paint", "sources": {"walls": "user"}}
        p = P.make_plan(dict(B, scope=["room:G-R4"], mood=["darker"], asks=[{"area": "walls", "phrase": "darker", "action": "set"}]), d, ROOMS)
        self.assertEqual([e["value"] for e in p["edits"]], ["sage_paint_deep"])

    def test_options_request_the_model_called_inexpressible(self):
        out = P.job({"text": "Give me 3 options for the master bedroom", "rooms": ROOMS,
                     "intent": dict(B, expressible=False, scope=["room:G-R1"], unclear=["What are the options?"])})
        self.assertEqual(len(out["plan"]["options"]), 3)
        self.assertIn("read as a request for design options", out["warnings"])


class ReviewFindings(unittest.TestCase):
    def test_options_for_moving_a_wall_stay_a_layout_request(self):
        out = P.job({"text": "Give me 3 options for moving the kitchen wall", "rooms": ROOMS,
                     "intent": dict(B, expressible=False, scope=["room:G-R5"])})
        self.assertEqual(out["plan"]["options"], [])
        self.assertEqual(out["plan"]["edits"], [])

    def test_two_pieces_named_is_a_question(self):
        p = P.make_plan(dict(B, scope=["room:G-R4"], asks=[{"area": "furniture", "phrase": "the rug near the dining table", "action": "remove"}]), None, ROOMS)
        self.assertEqual(p["edits"], [])
        self.assertTrue(any("rug and dining table" in q or "dining table and rug" in q for q in p["questions"]), p["questions"])
        p = P.make_plan(dict(B, scope=["room:G-R4"], asks=[{"area": "furniture", "phrase": "the armchair", "action": "remove"}]), None, ROOMS)
        self.assertEqual(p["edits"][0]["value"], {"remove": ["armchair"]})  # 'chair' inside 'armchair' is not a second piece


class Options(unittest.TestCase):
    INTENT = {"expressible": True, "scope": ["room:G-R1"], "style": None, "concept": None, "mood": ["luxurious"], "variation": "none",
              "asks": [{"area": "floor", "phrase": "natural oak", "action": "set"}], "avoid": [], "unclear": []}

    def test_words_ask_for_options(self):
        self.assertEqual(P.wants_options("give me 3 options for the master bedroom"), 3)
        self.assertEqual(P.wants_options("show me two ideas for the living room"), 2)
        self.assertEqual(P.wants_options("some alternatives please"), 3)
        self.assertEqual(P.wants_options("make all bedrooms warm"), 0)

    def test_three_different_options_for_one_room(self):
        out = P.job({"text": "give me 3 options for the master bedroom, natural oak floor", "rooms": ROOMS, "intent": self.INTENT})
        opts = out["plan"]["options"]
        self.assertEqual(len(opts), 3)
        self.assertEqual(len({o["concept"] for o in opts} | {"modern_luxury"}), 4)  # each its own concept, none the main one
        for o in opts:
            DS.validate(o["design"])
            self.assertEqual(o["rejected"], [])
            self.assertEqual([r["id"] for r in o["before_after"]], ["G-R1"])  # only the room asked about
            self.assertEqual(DS.room(DS.complete(o["design"]), "G-R1", "bedroom")["floor"], "oak_floor")  # the words' own ask kept
        shown = [P._shown(o) for o in [out["plan"]] + opts]
        for i in range(len(shown)):
            for j in range(i):
                self.assertGreaterEqual(len(set(shown[i].items()) ^ set(shown[j].items())), 4)

    def test_no_options_unless_asked(self):
        out = P.job({"text": "luxurious master bedroom", "rooms": ROOMS, "intent": self.INTENT})
        self.assertEqual(out["plan"]["options"], [])


@unittest.skipUnless(_live_model(), "Ollama is not running on 127.0.0.1:11434 with a qwen3 model")
class Live(unittest.TestCase):
    def test_five_requests_with_the_real_model(self):
        results = {}
        for text in ACCEPT:
            out = P.job({"text": text, "rooms": ROOMS})
            plan = out["plan"]
            DS.validate(plan["design"])  # whatever the model said, the plan is a valid design
            results[text] = {"intent": out["intent"], "model": out["model"], "warnings": out["warnings"], "edits": len(plan["edits"]),
                             "rejected": plan["rejected"], "questions": plan["questions"], "unresolved": plan["unresolved"],
                             "rooms_changed": [x["id"] for x in plan["before_after"]], "summary": plan["summary"],
                             "before_after": plan["before_after"]}
        path = os.environ.get("ARCHITECT_AI_LIVE_OUT")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=1)
        self.assertEqual(len(results), 5)



LIB = [{"id": "skp:sofa/grey_velvet_sofa.skp", "type": "furniture", "name": "Grey Velvet Sofa", "kind": "sofa"},
       {"id": "skp:sofa/tan_leather_sofa.skp", "type": "furniture", "name": "Tan Leather Sofa", "kind": "sofa"},
       {"id": "skp:armchair/blue_chair.skp", "type": "furniture", "name": "Blue Armchair", "kind": "armchair"},
       {"id": "mat:abc", "type": "material", "name": "White Marble Carrara", "kind": None}]


class MainPieces(unittest.TestCase):
    """AI4 can add, swap and remove main furniture, and use the owner's own library (plan stage: data only)."""

    def plan(self, scope, *asks, library=LIB, design=None, rooms=ROOMS):
        return P.make_plan(dict(B, scope=scope, asks=[{"area": ar, "phrase": ph, "action": ac} for ar, ph, ac in asks]), design, rooms, (), library)

    def furn(self, p, rid):
        return DS.room(p["design"], rid, "x").get("furniture")

    def test_add_a_wardrobe_to_the_master_bedroom(self):
        p = self.plan(["room:G-R1"], ("furniture", "a wardrobe", "add"))
        self.assertEqual(p["rejected"], [])
        self.assertEqual(self.furn(p, "G-R1"), {"add": ["wardrobe"]})
        DS.validate(p["design"])

    def test_every_main_piece_is_addable_and_validated(self):
        anyroom = ROOMS + [{"id": "G-R9", "name": "Spare room", "type": "room"}]  # type "room" takes every main piece
        for piece in DS.MAIN_ADD:
            p = self.plan(["room:G-R9"], ("furniture", f"a {piece}", "add"), rooms=anyroom)
            self.assertIn(piece, (self.furn(p, "G-R9") or {}).get("add", []), (piece, p["unsupported"], p["rejected"]))
        for said, piece in (("a couch", "sofa"), ("a nightstand", "bedside"), ("a shoe rack", "shoe rack"), ("a dressing table", "dressing table"), ("a cupboard", "wardrobe")):
            self.assertEqual(self.furn(self.plan(["room:G-R9"], ("furniture", said, "add"), rooms=anyroom), "G-R9")["add"], [piece])

    def test_swap_is_a_remove_and_an_add(self):
        p = self.plan(["room:G-R4"], ("furniture", "sofa", "remove"), ("furniture", "armchair", "add"))
        self.assertEqual(self.furn(p, "G-R4"), {"remove": ["sofa"], "add": ["armchair"]})
        p = self.plan(["room:G-R4"], ("furniture", "armchair", "add"), ("furniture", "sofa", "remove"), design=p["design"])  # a later turn: both stay
        self.assertEqual(self.furn(p, "G-R4"), {"remove": ["sofa"], "add": ["armchair"]})

    def test_a_piece_that_does_not_belong_is_refused_with_the_reason(self):
        p = self.plan(["room:G-R6"], ("furniture", "a bed", "add"))
        self.assertEqual(p["edits"], [])
        self.assertIn("bathroom", p["rejected"][0]["reason"])
        p = self.plan(["type:bedroom", "room:G-R6"], ("furniture", "a wardrobe", "add"))  # the bedrooms take it, the bathroom does not
        self.assertEqual({e["target"] for e in p["edits"]}, {"room:G-R1", "room:G-R2", "room:G-R3"})
        self.assertIn("bathroom", p["rejected"][0]["reason"])

    def test_the_added_pieces_look_is_never_faked(self):
        p = self.plan(["room:G-R4"], ("furniture", "a leather sofa", "add"), library=())
        self.assertEqual(self.furn(p, "G-R4"), {"add": ["sofa"]})
        self.assertTrue(any("leather" in q and "not applied" in q for q in p["questions"]), p["questions"])

    def test_use_my_own_sofa_by_its_words(self):
        p = self.plan(["room:G-R4"], ("furniture", "grey sofa", "set"))
        self.assertEqual(self.furn(p, "G-R4"), {"use": {"sofa": "sofa/grey_velvet_sofa.skp"}})
        self.assertEqual(p["questions"], [])
        p = self.plan(["room:G-R4"], ("furniture", "tan leather sofa", "set"))
        self.assertEqual(self.furn(p, "G-R4"), {"use": {"sofa": "sofa/tan_leather_sofa.skp"}})
        DS.validate(p["design"])

    def test_use_my_sofa_with_two_to_choose_from_asks(self):
        p = self.plan(["room:G-R4"], ("furniture", "my sofa", "set"))
        self.assertEqual(p["edits"], [])
        self.assertIn("Grey Velvet Sofa", p["questions"][0])
        self.assertIn("Tan Leather Sofa", p["questions"][0])
        p = self.plan(["room:G-R4"], ("furniture", "my armchair", "set"))  # one armchair: that one
        self.assertEqual(self.furn(p, "G-R4"), {"use": {"armchair": "armchair/blue_chair.skp"}})

    def test_use_my_model_when_there_is_none(self):
        p = self.plan(["room:G-R4"], ("furniture", "my desk", "set"))
        self.assertEqual(p["edits"], [])
        self.assertIn("no desk model", p["questions"][0])

    def test_add_my_own_sofa_adds_it_and_names_the_model(self):
        p = self.plan(["room:G-R4"], ("furniture", "my grey sofa", "add"))
        self.assertEqual(self.furn(p, "G-R4"), {"use": {"sofa": "sofa/grey_velvet_sofa.skp"}, "add": ["sofa"]})

    def test_a_model_named_by_its_own_words(self):
        p = self.plan(["room:G-R4"], ("furniture", "the blue armchair", "set"))
        self.assertEqual(self.furn(p, "G-R4"), {"use": {"armchair": "armchair/blue_chair.skp"}})

    def test_removing_a_piece_drops_its_model(self):
        p = self.plan(["room:G-R4"], ("furniture", "grey sofa", "set"))
        p = self.plan(["room:G-R4"], ("furniture", "sofa", "remove"), design=p["design"])
        self.assertEqual(self.furn(p, "G-R4"), {"remove": ["sofa"]})

    def test_my_marble_is_the_owners_library_material(self):
        p = self.plan(["type:kitchen"], ("floor", "my marble", "set"))
        self.assertEqual(DS.room(p["design"], "G-R5", "kitchen")["materials"], {"floor": "White Marble Carrara"})
        p = self.plan(["room:G-R5"], ("floor", "natural oak", "set"))  # plain words still mean the engine's own finish
        self.assertEqual(p["edits"][0]["value"], "oak_floor")

    def test_unsupported_is_still_listed(self):
        p = self.plan(["room:G-R4"], ("furniture", "a piano", "add"), ("furniture", "the lounge chair", "set"))
        self.assertEqual(p["edits"], [])
        self.assertTrue(p["unsupported"])
        p = self.plan(["room:G-R4"], ("furniture", "the sofa", "set"))  # restyling an existing piece is not built: said, not guessed
        self.assertIn("cannot be restyled", p["unsupported"][0]["reason"])

    def test_the_library_crosses_the_job_boundary_as_names_only(self):
        bad = [{"id": "skp:../../x.skp", "name": "Evil", "kind": "sofa"}, {"id": "skp:sofa/a.skp", "name": "A" * 200, "kind": "sofa"},
               {"id": "skp:sofa/ok.skp", "name": "Ok Sofa", "kind": "sofa", "path": "C:/secret.skp"}, {"id": "skp:nokind.skp", "name": "No Kind"},
               {"id": "file:x", "name": "X"}, "junk", {"id": "mat:m", "name": "Mat", "kind": None}]
        got = P._library(bad)
        self.assertEqual([i["id"] for i in got], ["skp:sofa/ok.skp", "mat:m"])
        self.assertEqual(set(got[0]), {"id", "type", "name", "kind"})  # nothing else is carried

    def test_job_reads_the_library_into_the_prompt_and_the_plan(self):
        seen = []
        post = fake({"expressible": True, "scope": ["room:G-R4"], "style": None, "concept": None, "mood": [], "variation": "none",
                     "asks": [{"area": "furniture", "phrase": "grey sofa", "action": "set"}], "avoid": [], "unclear": []})

        def spy(path, body, timeout=0):
            seen.append(body)
            return post(path, body, timeout)
        with mock.patch.object(llm, "_post", spy):
            out = P.job({"text": "use my grey sofa in the living room", "rooms": ROOMS, "library": LIB})
        system = [b for b in seen if isinstance(b, dict) and b.get("messages")][0]["messages"][0]["content"]
        self.assertIn("Grey Velvet Sofa", system)
        self.assertIn("White Marble Carrara", system)
        self.assertNotIn("grey_velvet_sofa.skp", system)  # names, never paths or contents
        self.assertEqual(out["plan"]["edits"][0]["value"], {"use": {"sofa": "sofa/grey_velvet_sofa.skp"}})


if __name__ == "__main__":
    unittest.main()
