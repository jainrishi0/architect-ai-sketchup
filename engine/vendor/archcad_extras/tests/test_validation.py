import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from archcad.validation import validate_deliverable_coverage, validate_inventory, validate_manifest_status, validate_run


def output_record(path: Path, kind: str) -> dict:
    data = path.read_bytes()
    return {"path": path.name, "kind": kind, "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


class ValidationTests(unittest.TestCase):
    def test_inventory_checks_size_hash_and_confines_path(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "plan.dxf"
            out.write_bytes(b"sample")
            manifest = {"outputs": [output_record(out, "floor-plan")]}
            self.assertTrue(validate_inventory(root, manifest)[0].passed)
            manifest["outputs"][0]["size_bytes"] += 1
            self.assertFalse(validate_inventory(root, manifest)[0].passed)
            manifest["outputs"] = [{"path": "../outside", "kind": "floor-plan"}]
            self.assertIn("escapes", validate_inventory(root, manifest)[0].detail)

    def test_coverage_reports_missing_but_extra_does_not_fail(self):
        manifest = {"sheets": ["floor-plan", "schedule"], "outputs": [{"path": "floor-plan.dxf", "kind": "dxf-r12"}, {"path": "floor-plan.svg", "kind": "svg"}, {"path": "schedule.dxf", "kind": "dxf-r12"}, {"path": "schedule.svg", "kind": "svg"}]}
        report = validate_deliverable_coverage(["floor-plan", "sections"], manifest)
        self.assertFalse(report.passed)
        self.assertIn("sections", report.detail)

    def test_passed_status_requires_recorded_checks(self):
        self.assertFalse(validate_manifest_status({"validation": {"status": "passed", "checks": []}}).passed)
        self.assertTrue(validate_manifest_status({"validation": {"status": "not-run", "checks": []}}).passed)

    def test_validate_run_is_conservative_and_flags_coverage(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            file = root / "plan.svg"
            file.write_text("<svg/>", encoding="utf-8")
            manifest = {"outputs": [output_record(file, "floor-plan")], "validation": {"status": "not-run", "checks": []}}
            (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            result = validate_run(root, ["floor-plan", "ifc4-model"])
            self.assertEqual(result.status, "failed")
            self.assertIn("ifc4-model", result.checks[1].detail)


if __name__ == "__main__":
    unittest.main()
