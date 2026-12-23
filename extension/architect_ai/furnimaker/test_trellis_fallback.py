"""Why TRELLIS.2 gave no model, as the panel is told it (furnimaker_mesh.trellis_mesh). The tool is a stand-in script: no GPU.
    A:\\SKETCHUP\\FurniMaker\\venv\\Scripts\\python.exe -m unittest extension/architect_ai/furnimaker/test_trellis_fallback.py"""
import os, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import furnimaker_mesh as fm
from PIL import Image


class TrellisFallbackTest(unittest.TestCase):
    def run_tool(self, body, left):
        d = tempfile.mkdtemp()
        script = os.path.join(d, 'tool.py')
        with open(script, 'w') as f:
            f.write(body)
        with mock.patch.object(fm, 'trellis_script', lambda: script), mock.patch.object(fm, 'memory_left_gb', lambda: left):
            return fm.trellis_mesh(Image.new('RGBA', (8, 8)), d, 100)

    def test_died_without_a_word_and_memory_was_short(self):
        with self.assertRaises(fm.Plain) as e:
            self.run_tool('import os\nos._exit(255)\n', 5.0)
        self.assertIn('short of memory: 5 GB was left', str(e.exception))

    def test_died_without_a_word_with_memory_to_spare(self):
        with self.assertRaises(RuntimeError) as e:
            self.run_tool('import os\nos._exit(255)\n', 60.0)
        self.assertNotIsInstance(e.exception, fm.Plain)

    def test_a_python_error_is_not_blamed_on_memory(self):
        with self.assertRaises(RuntimeError) as e:
            self.run_tool('raise ImportError("no module")\n', 5.0)
        self.assertNotIsInstance(e.exception, fm.Plain)

    def test_the_tools_own_memory_error(self):
        with self.assertRaises(fm.Plain) as e:
            self.run_tool('import json\nprint(json.dumps({"ok": False, "error": "RuntimeError: [enforce fail] DefaultCPUAllocator: not enough memory"}))\n', 60.0)
        self.assertEqual(str(e.exception), 'The PC ran out of memory. Close other programs, then make it again.')  # not "60 GB was left"

    def test_memory_errors_in_other_words(self):
        for text in ('MemoryError: ', '_ArrayMemoryError: Unable to allocate 1.2 GiB for an array', 'RuntimeError: bad allocation',
                     'OSError: The paging file is too small for this operation to complete'):
            with self.assertRaises(fm.Plain, msg=text) as e:
                self.run_tool(f'import json\nprint(json.dumps({{"ok": False, "error": {text!r}}}))\n', 60.0)
            self.assertIn('PC ran out of memory', str(e.exception))

    def test_the_graphics_card_is_not_the_pc(self):
        with self.assertRaises(fm.Plain) as e:
            self.run_tool('import json\nprint(json.dumps({"ok": False, "error": "OutOfMemoryError: CUDA out of memory. Tried to allocate 2 GiB"}))\n', 5.0)
        self.assertIn('graphics card', str(e.exception))

    def test_memory_left_is_not_rounded_up_to_the_need(self):
        with self.assertRaises(fm.Plain) as e:
            self.run_tool('import os\nos._exit(255)\n', 17.6)
        self.assertIn('17 GB was left', str(e.exception))

    def test_another_error_from_the_tool_keeps_its_text(self):
        with self.assertRaises(RuntimeError) as e:
            self.run_tool('import json\nprint(json.dumps({"ok": False, "error": "ValueError: bad view"}))\n', 5.0)
        self.assertNotIsInstance(e.exception, fm.Plain)
        self.assertIn('bad view', str(e.exception))


if __name__ == '__main__':
    unittest.main()
