"""AI12: the project pipeline: approval gate, delivery, partial regeneration, cancel / resume, failure and recovery."""

import json
import os
import tempfile
import unittest

from architect_engine import pipeline as PL

from tests.test_layout_solver import BRIEFS

WARDROBE = "a 1800 mm wide wardrobe with two drawers"


def status(st):
    return {k: v["status"] for k, v in st["tasks"].items()}


class Memory(unittest.TestCase):
    def test_the_engine_s_memory_is_measured_and_its_peak_holds(self):
        m0 = PL.memory_mb()
        if "rss_mb" not in m0:
            self.skipTest("no working-set counter on this platform")
        block = bytearray(64 * 2 ** 20)  # 64 MB, touched
        block[::4096] = b"x" * len(block[::4096])
        m1 = PL.memory_mb()
        self.assertGreater(m1["rss_mb"], m0["rss_mb"] + 50)  # the working set now; the peak is process-lifetime
        self.assertGreaterEqual(m1["peak_rss_mb"], m1["rss_mb"])
        del block
        self.assertGreaterEqual(PL.memory_mb()["peak_rss_mb"], m1["peak_rss_mb"])


class Pipeline(unittest.TestCase):
    def test_gate_delivery_and_partial_regeneration(self):
        f = tempfile.mkdtemp()
        st = PL.run(f, BRIEFS["2bhk"])
        s = status(st)
        self.assertEqual(s["approve"], "awaiting approval")
        self.assertTrue(st["tasks"]["approve"]["needs_approval"])
        self.assertTrue(all(s[t] == "blocked" for t in ("model", "interiors", "validate", "documents", "delivery")))
        st = PL.run(f, BRIEFS["2bhk"], approve="best", instructions="walnut feature wall in the living room", furniture=[WARDROBE])
        s = status(st)
        self.assertTrue(all(v in ("done", "reused") for v in s.values()), s)
        self.assertEqual((s["brief"], s["options"]), ("reused", "reused"))  # the gate's work is not redone
        if PL.memory_mb():  # AI14: memory per task where the platform reports it
            ran = [v for v in st["tasks"].values() if v["status"] == "done"]
            self.assertTrue(ran and all(v["peak_rss_mb"] > 0 and v["peak_rss_mb"] >= v.get("rss_mb", 0) for v in ran), ran)
        with open(os.path.join(f, "delivery", "manifest.json"), encoding="utf-8") as fh:
            m = json.load(fh)
        for k in ("brief", "approved_option", "design", "documents", "furniture", "assumptions", "outstanding_issues", "revision_history"):
            self.assertIn(k, m)
        self.assertIn("schedules.xlsx", m["documents"])
        self.assertIn("model.ifc", m["documents"])  # the model for other BIM tools
        self.assertTrue(any("feature wall" in a for a in m["instructions_applied"]))
        self.assertTrue(os.path.exists(os.path.join(f, "delivery", "documents", "plan_Apartment.dxf")) or
                        any(n.endswith(".dxf") for n in os.listdir(os.path.join(f, "delivery", "documents"))))
        # a new instruction: only the interiors and what follows them run again
        st = PL.run(f, BRIEFS["2bhk"], approve="best", instructions="sage walls in the bedroom", furniture=[WARDROBE])
        s = status(st)
        self.assertEqual([t for t in PL.ORDER if s[t] == "reused"], ["brief", "options", "approve", "model", "furniture"])
        self.assertEqual([t for t in PL.ORDER if s[t] == "done"], ["interiors", "validate", "documents", "delivery"])
        self.assertEqual(len(st["runs"]), 3)  # the revision history

    def test_cancel_resume_failure_and_recovery(self):
        f = tempfile.mkdtemp()
        calls = {"n": 0}

        def cancel_at_model():
            calls["n"] += 1
            return calls["n"] >= 4  # brief, options, approve run; asked before the model: stop
        st = PL.run(f, BRIEFS["2bhk"], approve="best", cancel=cancel_at_model)
        s = status(st)
        self.assertEqual(s["model"], "cancelled")
        self.assertEqual(s["approve"], "done")
        st = PL.run(f, BRIEFS["2bhk"], approve="best")  # resumed from pipeline.json
        s = status(st)
        self.assertEqual(s["approve"], "reused")
        self.assertEqual(s["delivery"], "done")
        bad = PL.run(tempfile.mkdtemp(), {"carpet_sqft": 900}, approve="best", retries=1)
        b = bad["tasks"]["brief"]
        self.assertEqual((b["status"], b["attempts"]), ("failed", 2))  # retried once, then failed with its reason
        self.assertIn("bhk", b["error"])
        self.assertTrue(all(status(bad)[t] == "blocked" for t in PL.ORDER[1:]))
        wrong = PL.run(tempfile.mkdtemp(), BRIEFS["2bhk"], approve="Z")
        self.assertIn("no option 'Z'", wrong["tasks"]["approve"]["error"])
        self.assertTrue(os.path.exists(os.path.join(f, "pipeline.json")))


if __name__ == "__main__":
    unittest.main()
