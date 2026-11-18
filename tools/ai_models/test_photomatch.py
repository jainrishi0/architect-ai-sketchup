"""CPU/no-weights self-check of moge_run.py, sam_run.py, gdino_run.py (argument parsing, json shapes, room-box fit) plus the Open3D mesh tools and
the Mitsuba inverse-light fit, which run in the photo_match venv on A: (skipped with a note when that venv is missing)."""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import moge_run, sam_run, gdino_run
import _photomatch as PM

moge_run.selftest()
sam_run.selftest()
gdino_run.selftest()
r = moge_run.fit_room_box(np.full((4, 4, 3), np.nan), np.zeros((4, 4), bool))
assert set(r) >= {"floor", "ceiling", "walls", "camera_height_m", "ceiling_height_m"} and r["floor"] is None
here = os.path.dirname(os.path.abspath(__file__))
for script in (os.path.join(here, "mesh_tools.py"), os.path.join(here, "..", "photo_match", "inverse_light.py")):
    if not os.path.exists(PM.VENV_PY):
        print("SKIPPED (venv missing):", os.path.basename(script))
        continue
    p = subprocess.run([PM.VENV_PY, script, "--selftest"], capture_output=True, text=True, env=PM.env(), timeout=300)
    assert p.returncode == 0 and "selftest ok" in p.stdout, (script, p.stdout[-300:], p.stderr[-300:])
    print(p.stdout.strip().splitlines()[-1])
print("ok")
