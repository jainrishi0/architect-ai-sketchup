"""Launch ai_render.py with weights read through plain file reads. mmap page faults on the A: drive crash (access violation) under memory pressure."""
import os, runpy, sys, time
import safetensors.torch as st

_orig = st.load_file


def _load_file(path, device="cpu"):
    for i in range(5):  # RAM is shared with other apps: a failed read is usually gone a few seconds later
        try:
            with open(path, "rb") as f:
                data = f.read()
            out = st.load(data)
            return out if device == "cpu" else {k: v.to(device) for k, v in out.items()}
        except BaseException:  # MemoryError or a pyo3 panic
            data = None
            time.sleep(8)
    return _orig(path, device=device)


st.load_file = _load_file
if os.environ.get("AIR_SEQ"):  # little free VRAM: layer-by-layer offload (about 3 GB, slower)
    from diffusers import DiffusionPipeline
    DiffusionPipeline.enable_model_cpu_offload = lambda self, *a, **k: self.enable_sequential_cpu_offload()
here = os.path.dirname(os.path.abspath(__file__))
sys.argv[0] = os.path.join(here, "ai_render.py")
runpy.run_path(sys.argv[0], run_name="__main__")
