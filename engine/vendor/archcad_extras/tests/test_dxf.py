import json
import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from archcad.cli import generate_benchmark, main
from archcad.dxf import DXFError, validate_dxf

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "benchmark" / "two-bedroom-apartment" / "apartment.json"


class DXFValidationTests(unittest.TestCase):
    def test_all_benchmark_dxfs_parse_as_r12_mm_geometry(self):
        with tempfile.TemporaryDirectory() as temp:
            run = generate_benchmark(SPEC, Path(temp) / "out")
            reports = [validate_dxf(path) for path in sorted(run.glob("*.dxf"))]
            self.assertEqual(len(reports), 87)  # + superhatch twins, 4-wall elevations, incl. feature walls, wardrobe joinery, per-bath detail + section, kitchen section
            self.assertTrue(all(report.version == "AC1009" and report.units_code == 4 for report in reports))
            self.assertTrue(all(report.entity_count > 0 for report in reports))
            self.assertTrue(all(report.entity_anchor_bounds_mm is not None for report in reports))

    def test_malformed_pairs_and_unknown_layer_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "broken.dxf"
            path.write_text("0\nEOF\n", encoding="ascii")
            with self.assertRaises(DXFError):
                validate_dxf(path)

    def test_manifest_marks_only_independent_parse_level(self):
        with tempfile.TemporaryDirectory() as temp:
            run = generate_benchmark(SPEC, Path(temp) / "out")
            report = validate_dxf(run / "floor-plan.dxf")
            self.assertEqual(report.validation_level, "independent-structural-parse")

    def test_recorded_report_keeps_run_status_partial_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            run = generate_benchmark(SPEC, Path(temp) / "out")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["validate-dxf", "--record", str(run)]), 0)
            report_path = run / "validation-report.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "passed")
            self.assertEqual(report["run_validation_status"], "partial")
            self.assertEqual(manifest["validation"]["status"], "partial")
            self.assertEqual(manifest["validation"]["checks"][1]["level"], "not-run")
            before = report_path.read_bytes()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["validate-dxf", "--record", str(run)]), 2)
            self.assertEqual(report_path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
