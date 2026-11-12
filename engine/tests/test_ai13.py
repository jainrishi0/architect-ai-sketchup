"""AI13: health checks report what is present and what is missing (with a fix), and never fail on optional AI."""

import builtins
import os
import tempfile
import unittest
from unittest import mock

from architect_engine import health


class Health(unittest.TestCase):
    def test_every_check_has_a_name_a_result_and_a_detail(self):
        r = health.run(tempfile.mkdtemp())
        names = [c["check"] for c in r["checks"]]
        for n in ("Python", "Package shapely", "Package ezdxf", "Local AI (Ollama)", "Vision model", "Material textures", "Disk space",
                  "Extension loaded cleanly"):
            self.assertIn(n, names)
        self.assertTrue(all(set(c) == {"check", "ok", "detail", "fix"} for c in r["checks"]))
        self.assertTrue(all(c["fix"] for c in r["checks"] if not c["ok"]))

    def test_a_load_error_and_a_missing_package_are_reported_with_a_fix(self):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "load_error.log"), "w", encoding="utf-8") as f:
            f.write("house.rb: SyntaxError: unexpected end\n")
        real = __import__

        def fake(name, *a, **k):
            if name == "ezdxf":
                raise ImportError("no ezdxf")
            return real(name, *a, **k)
        with mock.patch("importlib.import_module", side_effect=lambda n: fake(n) if n == "ezdxf" else real(n, fromlist=["x"])):
            r = health.run(d)
        by = {c["check"]: c for c in r["checks"]}
        self.assertFalse(by["Extension loaded cleanly"]["ok"])
        self.assertIn("SyntaxError", by["Extension loaded cleanly"]["detail"])
        self.assertFalse(by["Package ezdxf"]["ok"])
        self.assertIn("approval", by["Package ezdxf"]["fix"])  # never installed silently
        self.assertFalse(r["ok"])

    def test_the_local_ai_being_down_is_not_a_failure_of_the_whole(self):
        with mock.patch("architect_engine.llm.status", return_value={"available": False, "note": "Ollama is not running", "models": []}), \
                mock.patch("architect_engine.vision.status", return_value={"available": False, "model": None, "note": "no model"}):
            r = health.run(tempfile.mkdtemp())
        by = {c["check"]: c for c in r["checks"]}
        self.assertFalse(by["Local AI (Ollama)"]["ok"])
        self.assertTrue(r["ok"])  # the engine still works without the optional AI


if __name__ == "__main__":
    unittest.main()
