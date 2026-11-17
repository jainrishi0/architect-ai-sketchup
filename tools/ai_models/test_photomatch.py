"""CPU/no-weights self-check of moge_run.py and sam_run.py (argument parsing, json shapes, room-box fit)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import moge_run, sam_run

moge_run.selftest()
sam_run.selftest()
r = moge_run.fit_room_box(np.full((4, 4, 3), np.nan), np.zeros((4, 4), bool))
assert set(r) >= {"floor", "ceiling", "walls", "camera_height_m", "ceiling_height_m"} and r["floor"] is None
print("ok")
