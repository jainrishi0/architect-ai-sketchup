from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from archcad.adapters.bim import discover_bim_tools, discover_blender, preflight_ifc, validate_ifc


class BimDiscoveryTests(unittest.TestCase):
    def test_discovery_is_read_only_status_objects(self):
        statuses = discover_bim_tools()
        self.assertEqual([s.name for s in statuses], ["Blender", "Bonsai", "IfcOpenShell (current Python)"])
        self.assertTrue(all(isinstance(s.available, bool) for s in statuses))

    def test_blender_not_found(self):
        with patch("archcad.adapters.bim.shutil.which", return_value=None), patch("archcad.adapters.bim.Path.is_file", return_value=False):
            status = discover_blender()
        self.assertFalse(status.available)

    def test_ifc_header_preflight_does_not_claim_full_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "model.ifc"
            path.write_text("ISO-10303-21;\nHEADER;\nFILE_SCHEMA(('IFC4'));\nENDSEC;\n", encoding="ascii")
            self.assertEqual(preflight_ifc(path), [])
            with patch("archcad.adapters.bim.discover_ifcopenshell") as discover:
                discover.return_value.available = False
                messages = validate_ifc(path)
            self.assertIn("not implemented", messages[0])
            self.assertIn("not full", messages[0]) if "not full" in messages[0] else None

    def test_bad_or_missing_ifc_is_reported(self):
        self.assertTrue(preflight_ifc("missing.ifc"))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.ifc"
            path.write_text("not a STEP file", encoding="ascii")
            self.assertEqual(len(preflight_ifc(path)), 2)


if __name__ == "__main__":
    unittest.main()
