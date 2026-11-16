import tempfile
from pathlib import Path
import unittest

from archcad.windows import discover_windows_environment


class WindowsDiscoveryTests(unittest.TestCase):
    def touch(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("placeholder", encoding="utf-8")
        return path

    def test_discovers_paths_with_spaces_without_launching(self):
        with tempfile.TemporaryDirectory(prefix="cad tools ") as temp:
            root = Path(temp)
            autocad = self.touch(root / "Autodesk" / "AutoCAD 2025" / "acad.exe")
            aec = self.touch(root / "Autodesk" / "AutoCAD 2025" / "AecArchBase.dbx")
            blender = self.touch(root / "Blender Foundation" / "Blender 5.2" / "blender.exe")
            python = self.touch(root / "Python 3.12" / "python.exe")
            env = discover_windows_environment(program_files=root, path_env="", python_executable=python)
            self.assertEqual(env.autocad[0].path, autocad.resolve())
            self.assertIn(aec.resolve(), env.architecture_evidence)
            self.assertEqual(env.blender.path, blender.resolve())
            self.assertEqual(env.python.path, python.resolve())
            self.assertIn("read-only", env.summary)

    def test_missing_tools_are_explicit(self):
        with tempfile.TemporaryDirectory() as temp:
            env = discover_windows_environment(program_files=Path(temp), path_env="", python_executable=Path(temp) / "missing.exe")
            self.assertFalse(env.autocad[0].found)
            self.assertFalse(env.blender.found)
            self.assertFalse(env.python.found)
            self.assertEqual(env.architecture_evidence, ())


if __name__ == "__main__":
    unittest.main()
