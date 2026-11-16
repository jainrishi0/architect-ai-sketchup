"""IFC tests. Where this Python lacks IfcOpenShell they run in the project's .venv-ifc instead (never skipped); with no
.venv-ifc they fail and say how to make it."""
import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest

from archcad.building import load_building

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "benchmark" / "two-bedroom-apartment" / "apartment.json").read_text(encoding="utf-8"))

try:
    import ifcopenshell  # noqa: F401
    HAVE_IFC = True
except ImportError:
    HAVE_IFC = False


class WallDecompositionTests(unittest.TestCase):
    def test_wall_rects_tile_the_wall_region_exactly(self):
        b = load_building(SPEC)
        rects = b.wall_rects()
        for i, a in enumerate(rects):
            for c in rects[i + 1:]:
                self.assertFalse(a.overlaps(c), f"{a} overlaps {c}")
        walls = sum(r.w * r.h for r in rects)
        rooms = sum(r.rect.w * r.rect.h for r in b.rooms)
        self.assertAlmostEqual(walls + rooms, b.footprint.w * b.footprint.h)

    def test_every_opening_has_one_host_wall(self):
        b = load_building(SPEC)
        for o in b.openings:
            with self.subTest(opening=o.name):
                self.assertTrue(b.host_wall(o).contains(o.rect))


VENV_IFC = ROOT / ".venv-ifc" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


class IfcExportTests(unittest.TestCase):
    def test_export_reopens_validates_and_cuts_every_opening(self):
        if not HAVE_IFC:  # this Python has no IfcOpenShell: the same test, run in the IFC environment
            self.assertTrue(VENV_IFC.exists(), "IfcOpenShell missing: run scripts/install_ifc.ps1 to create .venv-ifc")
            run = subprocess.run([str(VENV_IFC), "-m", "unittest", "-v", "tests.test_ifc.IfcExportTests"], cwd=ROOT,
                                 env=dict(os.environ, PYTHONPATH=str(ROOT / "src")), capture_output=True, text=True, timeout=600)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn(" ... ok", run.stderr, run.stderr)  # it ran there, not skipped
            return
        from archcad.ifc_export import export_ifc, validate_ifc

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "folder with spaces" / "model.ifc"
            export_ifc(SPEC, path)
            report = validate_ifc(path, SPEC)
        self.assertTrue(report["passed"], report["problems"])
        self.assertEqual(report["counts"]["IfcSpace"], 8)
        self.assertEqual(report["counts"]["IfcDoor"] + report["counts"]["IfcWindow"], 16)
        self.assertAlmostEqual(report["wall_volume_m3"], report["expected_wall_volume_m3"], places=2)


if __name__ == "__main__":
    unittest.main()
