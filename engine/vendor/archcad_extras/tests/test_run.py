import json
from pathlib import Path
import tempfile
import unittest

from archcad.run import create_run, record_output


class RunManifestTests(unittest.TestCase):
    def test_run_hashes_input_and_records_internal_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "brief.json"
            source.write_text("{}", encoding="utf-8")
            run = create_run(root / "runs", "My test project", [source])
            output = run / "plan.dxf"
            output.write_bytes(b"DXF")
            record = record_output(run, output, "dxf")
            manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["inputs"][0]["size_bytes"], 2)
            self.assertEqual(manifest["outputs"][0], record)
            self.assertEqual(manifest["validation"]["status"], "not-run")

    def test_refuses_output_outside_run(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            run = create_run(root / "runs", "test")
            outside = root / "outside.txt"
            outside.write_text("x", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "inside its run directory"):
                record_output(run, outside, "text")


if __name__ == "__main__":
    unittest.main()
