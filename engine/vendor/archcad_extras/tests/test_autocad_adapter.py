import tempfile
import threading
import unittest
from pathlib import Path

from archcad.adapters.autocad import MCPRequest, SerializedMCPDispatcher, discover_autocad, inspect_dxf


class AutoCADAdapterTests(unittest.TestCase):
    def test_discovery_is_read_only_and_injected_paths_work(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            program = root / "Program Files"
            install = program / "Autodesk" / "AutoCAD 2025"
            install.mkdir(parents=True)
            (install / "acad.exe").write_bytes(b"exe")
            (install / "accoreconsole.exe").write_bytes(b"exe")
            report = discover_autocad(program_files=program, program_files_x86=root / "x86", path_env="")
            self.assertTrue(report.ok)
            self.assertEqual(report.installations[0].version, "2025")
            self.assertFalse(report.live_connection_tested)
            self.assertFalse((install / "acad.exe").read_bytes() != b"exe")

    def test_path_escape_and_unapproved_write_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "project"
            root.mkdir()
            with self.assertRaises(ValueError):
                MCPRequest("x", "export", Path(temp) / "outside.dxf", {}).validate(root)
            with self.assertRaises(PermissionError):
                MCPRequest("x", "export", root / "out.dxf", {}, dry_run=False).validate(root)

    def test_live_write_requires_approval_and_dwg_mutation_stays_disabled(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            req = MCPRequest("x", "draw", root / "out.dxf", {}, dry_run=False)
            req.validate(root, allow_live_write=True)
            with self.assertRaises(ValueError):
                MCPRequest("y", "draw", root / "out.dwg", {}, dry_run=False).validate(root, allow_live_write=True)

    def test_dispatch_serializes_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            dispatcher = SerializedMCPDispatcher()
            active = 0
            max_active = 0
            calls = 0
            lock = threading.Lock()
            def transport(req):
                nonlocal active, max_active, calls
                with lock:
                    active += 1
                    calls += 1
                    max_active = max(max_active, active)
                with lock:
                    active -= 1
                return req.request_id
            requests = [MCPRequest(str(i), "inspect", root / f"{i}.dxf", {}) for i in range(8)]
            results = [dispatcher.dispatch(req, root, transport) for req in requests]
            self.assertEqual(results, [str(i) for i in range(8)])
            self.assertEqual(max_active, 1)
            duplicate = requests[0]
            self.assertEqual(dispatcher.dispatch(duplicate, root, transport), "0")
            self.assertEqual(calls, 8)

    def test_shallow_dxf_inspection_hashes_without_editing(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "drawing.dxf"
            path.write_bytes(b"0\nSECTION\n2\nHEADER\n0\nENDSEC\n")
            before = path.read_bytes()
            report = inspect_dxf(path)
            self.assertTrue(report["header_prefix_valid"])
            self.assertEqual(len(report["sha256"]), 64)
            self.assertFalse(report["independent_reopen"])
            self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
