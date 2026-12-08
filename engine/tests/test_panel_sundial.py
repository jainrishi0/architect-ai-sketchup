"""The panel's glass sun dial (panel.js sunAt / sunDay) agrees with the engine's solar_position.

Runs the panel's own functions in Node; skipped when Node is not installed.
"""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from architect_engine.site import solar_position

PANEL = Path(__file__).resolve().parents[2] / "extension" / "architect_ai" / "ui" / "panel.js"
CASES = [(22.72, 75.86, "2026-12-07T06:30:00"), (22.72, 75.86, "2026-06-21T03:00:00"),
         (51.5, -0.12, "2026-03-20T12:00:00"), (-33.9, 151.2, "2026-01-10T23:00:00"), (64.1, -21.9, "2026-12-21T13:00:00")]

NODE = r"""
const src = require("fs").readFileSync(process.argv[1], "utf8");
const a = src.indexOf("function sunAt("), b = src.indexOf("function sunDay("), c = src.indexOf("\n}\n", b) + 3;
const { sunAt, sunDay } = new Function(src.slice(a, c) + ";return { sunAt, sunDay };")();
const cases = JSON.parse(process.argv[2]);
const out = cases.map(([lat, lon, iso]) => sunAt(new Date(iso + "Z"), lat, lon));
const day = sunDay(new Date(2026, 11, 7, 12), 22.72, 75.86);
const syd = sunDay(new Date("2026-12-07T06:00:00Z"), -33.87, 151.21, 11), h = (t) => ((t.getTime() / 3600000 + 11) % 24 + 24) % 24;
console.log(JSON.stringify({ out, rise: !!day.rise, set: !!day.set, path: day.path.length, after: day.set > day.rise, syd: [h(syd.rise), h(syd.set)] }));
"""


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class PanelSundial(unittest.TestCase):
    def test_matches_engine(self):
        src = PANEL.read_text(encoding="utf-8").replace("\r\n", "\n")
        # a unique .js name outside the tests package, so discovery never imports it and parallel runs do not collide
        fd, name = tempfile.mkstemp(suffix=".js", prefix="sundial_")
        os.close(fd)
        tmp = Path(name)
        tmp.write_bytes(src.encode("utf-8"))  # LF only: the Node slice ends at a newline, closing brace, newline
        try:
            r = subprocess.run(["node", "-e", NODE, str(tmp), json.dumps(CASES)], capture_output=True, text=True,
                               encoding="utf-8", timeout=60)
        finally:
            tmp.unlink(missing_ok=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        for (lat, lon, iso), js in zip(CASES, got["out"]):
            alt, az = solar_position(lat, lon, datetime.fromisoformat(iso).replace(tzinfo=timezone.utc))
            self.assertAlmostEqual(js["alt"], alt, delta=0.5, msg=f"altitude {lat},{lon} {iso}")
            self.assertAlmostEqual((js["az"] - az + 180) % 360 - 180, 0, delta=0.5, msg=f"bearing {lat},{lon} {iso}")
        self.assertTrue(got["rise"] and got["set"] and got["after"])
        self.assertGreater(got["path"], 30)  # a day path of ten-minute steps
        rise, sset = got["syd"]  # Sydney in summer, in its own clock (UTC+11): about 05:40 and 20:05
        self.assertTrue(5 <= rise <= 6.5 and 19.5 <= sset <= 20.5, got["syd"])


if __name__ == "__main__":
    unittest.main()
