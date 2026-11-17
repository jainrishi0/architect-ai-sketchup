"""Shared paths for the photo-match AI tools (MoGe-2, SAM 2.1). Everything lives on A:, never C:."""
import os, subprocess, sys

ROOT = os.environ.get("ARCHITECT_AI_PHOTOMATCH", r"A:\AI_MODELS\photo_match")
VENV_PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
SRC = os.path.join(ROOT, "src")
WEIGHTS = os.path.join(ROOT, "weights")
MANIFEST = os.path.join(ROOT, "manifest.json")


for _p in (os.path.join(SRC, "MoGe"), os.path.join(SRC, "sam2")):  # source checkouts, not pip-installed (no CUDA ext / flex-gemm build)
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)


def env():
    """Environment that keeps every cache on A:."""
    e = dict(os.environ)
    e.update(HF_HOME=os.path.join(ROOT, "hf"), TORCH_HOME=os.path.join(ROOT, "torch"),
             TMP=os.path.join(ROOT, "tmp"), TEMP=os.path.join(ROOT, "tmp"), HF_HUB_OFFLINE="1",
             PYTHONPATH=os.pathsep.join([os.path.join(SRC, "MoGe"), os.path.join(SRC, "sam2")]))
    return e


def reexec_in_venv():
    """If not already running in the A: venv, run this same script there and exit with its code."""
    if os.path.normcase(os.path.abspath(sys.executable)) == os.path.normcase(VENV_PY):
        return
    if not os.path.exists(VENV_PY):
        sys.stdout.write('{"ok": false, "error": "venv missing: %s"}\n' % VENV_PY.replace("\\", "/"))
        sys.exit(1)
    sys.exit(subprocess.call([VENV_PY, os.path.abspath(sys.argv[0])] + sys.argv[1:], env=env()))
