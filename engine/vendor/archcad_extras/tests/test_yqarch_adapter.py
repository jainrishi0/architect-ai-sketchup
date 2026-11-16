import tempfile
import unittest
from pathlib import Path
from archcad.adapters.yqarch import compatibility_for, discover_yqarch, health_report

class YQArchDiscoveryTests(unittest.TestCase):
    def test_discovers_markers_without_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "YQArch"
            system = root / "sys"
            system.mkdir(parents=True)
            (system / "yqarch.vlx").write_bytes(b"not executed")
            (system / "yqarch.dll").write_bytes(b"not loaded")
            (root / "readme.txt").write_text("YQArch 6.7.4c\nAutoCAD 2024", encoding="utf-8")
            found = discover_yqarch([root])
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0].version_hints, ("6.7.4c",))
            self.assertEqual(found[0].autocad_support_hints, (2024,))
            self.assertFalse(found[0].execution_enabled)
            self.assertEqual(compatibility_for(found[0], 2025), "outside-documented-range")

    def test_missing_root_reports_not_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = health_report([Path(tmp) / "absent"], autocad_year=2025)
            self.assertEqual(result["status"], "not-found")
            self.assertFalse(result["execution_enabled"])

    def test_root_marker_is_discovered(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "yqarch.vlx").touch()
            found = discover_yqarch([root])
            self.assertEqual(found[0].system_directory, str(root.resolve()))
            self.assertEqual(found[0].compatibility, "unverified")

if __name__ == "__main__":
    unittest.main()
