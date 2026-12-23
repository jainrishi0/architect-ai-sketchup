"""LazyModels (trellis2_run.py): one TRELLIS.2 model in memory at a time. No GPU and no weights: trellis2.models and torch
are faked.
    python -m unittest tools/ai_models/test_trellis_lazy.py"""
import contextlib, gc, os, sys, tempfile, types, unittest, weakref
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trellis2_run as t


class Model:
    def __init__(self, path):
        self.path, self.dev, self.evaled = path, "cpu", False

    def eval(self):
        self.evaled = True
        return self

    def to(self, dev):
        self.dev = dev
        return self


class LazyModelsTest(unittest.TestCase):
    def setUp(self):
        self.loads, self.forked, self.before_load = [], [], None
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, "ckpts"))
        for n in ("a", "b", "flow"):
            open(os.path.join(self.root, "ckpts", n + ".safetensors"), "w").close()

        def from_pretrained(path):
            if self.before_load:
                self.before_load()
            self.loads.append((path, bool(self.forked) and self.forked[-1] == "in"))
            return Model(path)

        @contextlib.contextmanager
        def fork_rng(devices=None):
            self.forked.append("in")
            yield
            self.forked.append("out")
        pkg, mod, torch = types.ModuleType("trellis2"), types.ModuleType("trellis2.models"), types.ModuleType("torch")
        mod.from_pretrained, pkg.models, torch.random = from_pretrained, mod, types.SimpleNamespace(fork_rng=fork_rng)
        patch = mock.patch.dict(sys.modules, {"trellis2": pkg, "trellis2.models": mod, "torch": torch})
        patch.start()
        self.addCleanup(patch.stop)

    def path(self, n):
        return f"{self.root}/ckpts/{n}"

    def test_one_model_at_a_time(self):
        m = t.LazyModels({"a": "ckpts/a", "b": "ckpts/b"}, self.root)
        self.assertEqual(self.loads, [])                                  # nothing read yet
        self.assertTrue("a" in m and "b" in m and "c" not in m)           # the pipeline's own asserts still pass
        a = m["a"]
        self.assertTrue(a.evaled and a.dev == "cpu" and m["a"] is a)
        self.assertEqual(self.loads, [(self.path("a"), True)])            # asked twice, read once, its random draws kept apart
        gone = weakref.ref(a)
        del a

        def freed():  # the point of the class: the first model is out of memory before the second is read
            gc.collect()
            self.assertIsNone(gone(), "the first model was still in memory when the second load began")
        self.before_load = freed
        self.assertEqual(m["b"].path, self.path("b"))
        self.assertEqual(set(dict.keys(m)), {"b"})
        self.before_load = None
        m["a"]
        self.assertEqual(len(self.loads), 3)                              # asked for again later (a cascade's shape decoder): read again

    def test_wrap_device_and_a_path_that_is_not_under_the_root(self):
        m = t.LazyModels({"flow_model": "ckpts/flow", "dec": "../other/dec"}, self.root)
        m.device = "cuda"
        m.wrap = lambda k, model: ("wrapped", model) if "flow" in k else model
        w = m["flow_model"]
        self.assertEqual((w[0], w[1].dev), ("wrapped", "cuda"))
        self.assertEqual(m["dec"].path, "../other/dec")                   # no file there: the name goes on as written
        m.wrap = None
        self.assertIsInstance(m["dec"], Model)

    def test_a_load_that_fails_says_why(self):
        def boom():
            raise MemoryError("not enough memory")
        self.before_load = boom
        with self.assertRaises(MemoryError):                              # not swallowed and retried under another name
            t.LazyModels({"a": "ckpts/a"}, self.root)["a"]


if __name__ == "__main__":
    unittest.main()
