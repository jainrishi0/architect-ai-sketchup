"""AI Studio tools without the GPU: the Ruby lists match the Python ones (the window groups preset chips by their order),
prompts refuse unknown presets, and the video warp starts at the picture and moves monotonically.
    python -m unittest tools/ai_models/test_studio.py"""
import os, re, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concept, still_video  # noqa: E402

RB = open(os.path.join(HERE, "..", "..", "extension", "architect_ai", "ai_studio.rb"), encoding="utf8").read()


def rb_words(const):
    return re.search(const + r" = %w\[(.*?)\]", RB, re.S).group(1).split()


class Studio(unittest.TestCase):
    def test_ruby_lists_match_python(self):
        groups = re.findall(r"'(\w+)' => %w\[(.*?)\]", re.search(r"PRESET_GROUPS = \{(.*?)\}\.freeze", RB, re.S).group(1), re.S)
        self.assertEqual([(c, p) for c, ps in groups for p in ps.split()], [(v[0], k) for k, v in concept.PRESETS.items()])
        self.assertEqual(rb_words("MOVES"), list(still_video.MOVES))
        self.assertEqual(sorted(rb_words("ASPECTS")), sorted(concept.ASPECTS))
        self.assertEqual(rb_words("MODES"), list(concept.MODES))
        self.assertEqual(rb_words("DISCIPLINES"), list(concept.DISCIPLINES))

    def test_prompt(self):
        p = concept.build_prompt("a library", ["golden", "aerial"], "architecture")
        self.assertIn("a library", p)
        self.assertIn("photorealistic", p)  # no style chosen: photo style added
        self.assertNotIn("photorealistic", concept.build_prompt("x", ["watercolour"], "interior"))
        with self.assertRaises(ValueError):
            concept.build_prompt("x", ["not_a_preset"], "architecture")

    def test_warp_moves_smoothly(self):
        import numpy as np
        rng = np.random.default_rng(1)
        rgb = rng.uniform(0, 255, (90, 160, 3)).astype(np.float32)
        near = np.tile(np.linspace(0, 1, 160, dtype=np.float32), (90, 1))
        for move in still_video.MOVES.values():
            diffs = [float(abs(still_video.warp(rgb, near, t, move, 1.0) - still_video.warp(rgb, near, 0, move, 1.0)).mean()) for t in (0, .25, .5, .75, 1)]
            self.assertEqual(diffs[0], 0.0)
            self.assertTrue(diffs[-1] > 1.0, (move, diffs))

    def test_video_never_samples_outside_the_picture(self):
        import numpy as np
        near = np.tile(np.linspace(0, 1, 160, dtype=np.float32), (90, 1))
        for name, move in still_video.MOVES.items():
            for amount in (1.0, 2.0):
                z = still_video.clip_zoom([near, near[::-1]], move, amount)
                for t in (0, .5, 1):
                    u, v, cx, cy = still_video.offsets(near, t, move, amount)
                    sx, sy = u / z + cx, v / z + cy
                    self.assertTrue(sx.min() >= 0 and sx.max() <= 159 and sy.min() >= 0 and sy.max() <= 89, (name, amount, t))

    def test_bad_job_value_is_a_clear_error(self):
        import json, subprocess, tempfile
        with tempfile.TemporaryDirectory() as d:
            job = os.path.join(d, "job.json")
            json.dump({"brief": "x", "mode": "turbo", "out_dir": d}, open(job, "w"))
            r = subprocess.run([sys.executable, os.path.join(HERE, "concept.py"), "--job", job], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)  # not 2: that means GPU busy
            self.assertIn("invalid choice", json.loads(r.stdout.strip().splitlines()[-1])["error"])


    def test_edit_keeps_every_unpainted_pixel(self):
        import numpy as np
        from PIL import Image
        rng = np.random.default_rng(2)
        orig = Image.fromarray(rng.integers(0, 255, (120, 200, 3), dtype=np.uint8))
        gen = Image.fromarray(np.full((96, 160, 3), 7, np.uint8))  # a different size, like the SDXL work size
        mask = Image.new("L", (200, 120), 0)
        mask.paste(255, (80, 40, 120, 80))
        out = np.asarray(concept.paste_back(orig, gen, mask, feather=4))
        far = np.ones((120, 200), bool)
        far[20:100, 60:140] = False  # the painted box and its soft edge (dilate 4 + blur 4: under 20 px)
        self.assertTrue((out[far] == np.asarray(orig)[far]).all())
        self.assertTrue((out[50:70, 90:110] == 7).all())

    def test_extend_canvas(self):
        from PIL import Image
        img = Image.new("RGB", (160, 90), (200, 10, 10))
        canvas, hole, box = concept.extend_canvas(img, "21:9")
        self.assertEqual(canvas.size[1], 90)
        self.assertAlmostEqual(canvas.size[0] / 90, 21 / 9, delta=0.02)
        self.assertEqual(canvas.crop(box).tobytes(), img.tobytes())
        self.assertEqual(hole.getpixel((0, 45)), 255)
        self.assertEqual(hole.getpixel((box[0] + 5, 45)), 0)
        canvas, _, box = concept.extend_canvas(img, "4:3")  # taller: extends top and bottom
        self.assertEqual((canvas.size[0], canvas.size[1]), (160, 120))
        with self.assertRaises(ValueError):
            concept.extend_canvas(img, "16:9")  # already that frame

    def test_fit_mp_keeps_proportion(self):
        w, h = concept.fit_mp(3000, 1000)
        self.assertEqual((w % 8, h % 8), (0, 0))
        self.assertAlmostEqual(w / h, 3, delta=0.05)
        self.assertLess(abs(w * h - 1.05e6) / 1.05e6, 0.03)

    def test_weather_moves_and_is_repeatable(self):
        import numpy as np
        fr = np.full((270, 480, 3), 100, np.float32)
        near = np.tile(np.linspace(0, 1, 480, dtype=np.float32), (270, 1))
        for kinds in (["rain"], ["snow"], ["fog"], ["rain", "snow", "fog"]):
            w1, w2 = still_video.Weather(kinds, 480, 270, 24, 1.0, 3), still_video.Weather(kinds, 480, 270, 24, 1.0, 3)
            a0, a1 = w1.apply(fr.copy(), near, 0), w1.apply(fr.copy(), near, 12)
            self.assertTrue(np.array_equal(a0, w2.apply(fr.copy(), near, 0)), kinds)  # same seed, same frame
            self.assertGreater(float(abs(a0 - fr).mean()), 0.2, kinds)  # it draws something
            if kinds != ["fog"]:
                self.assertGreater(float(abs(a0 - a1).mean()), 0.1, kinds)  # and it moves

    def test_bad_effect_and_op_are_clear_errors(self):
        import json, subprocess, tempfile
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, os.path.join(HERE, "still_video.py"), "--in", os.path.join(d, "x.png"), "--out-dir", d,
                                "--effects", "lava"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            r = subprocess.run([sys.executable, os.path.join(HERE, "concept.py"), "--op", "fill", "--brief", "x", "--out-dir", d,
                                "--init", os.path.join(d, "none.png")], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("--init", json.loads(r.stdout.strip().splitlines()[-1])["error"])

    def test_video_command_end_to_end_cpu(self):  # SketchUp-style depth given: no GPU, the whole command with weather and an end picture
        import json, subprocess, tempfile
        import numpy as np
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            rng = np.random.default_rng(4)
            Image.fromarray(rng.integers(0, 255, (180, 320, 3), dtype=np.uint8)).save(os.path.join(d, "a.png"))
            Image.fromarray(rng.integers(0, 255, (180, 320, 3), dtype=np.uint8)).save(os.path.join(d, "b.png"))
            Image.fromarray(np.tile(np.linspace(255, 0, 180, dtype=np.uint8)[:, None], (1, 320))).save(os.path.join(d, "d.png"))
            job = os.path.join(d, "job.json")
            json.dump({"in": os.path.join(d, "a.png"), "depth": os.path.join(d, "d.png"), "end": os.path.join(d, "b.png"), "end-depth": os.path.join(d, "d.png"),
                       "move": "orbit_left", "seconds": 1, "fps": 24, "effects": "rain,snow,fog", "out_dir": d, "status": os.path.join(d, "s.json")}, open(job, "w"))
            r = subprocess.run([sys.executable, os.path.join(HERE, "still_video.py"), "--job", job], capture_output=True, text=True, timeout=300)
            out = json.loads(r.stdout.strip().splitlines()[-1])
            self.assertTrue(out["ok"], out.get("error"))
            self.assertEqual(out["frames"], 24)
            self.assertEqual(out["effects"], ["rain", "snow", "fog"])
            self.assertEqual(out["depth_source"], ["sketchup", "sketchup"])
            self.assertGreater(os.path.getsize(out["outputs"][0]["path"]), 1000)
            self.assertEqual(json.load(open(os.path.join(d, "s.json")))["stage"], "done")

    def test_step_guard_stops_a_crawling_run(self):
        import _common as C
        cb = C.step_guard(limit=0.05)
        self.assertEqual(cb(None, 0, 0, {"a": 1}), {"a": 1})  # step 0 includes warm-up: never judged
        cb(None, 1, 0, {})
        import time
        time.sleep(0.08)
        with self.assertRaises(C.Spilled):
            cb(None, 2, 0, {})

    def test_upscale_needs_a_size_and_a_picture(self):
        import json, subprocess, tempfile
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, os.path.join(HERE, "concept.py"), "--op", "upscale", "--init", os.path.join(d, "x.png"), "--out-dir", d],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("--init", json.loads(r.stdout.strip().splitlines()[-1])["error"])
            from PIL import Image
            Image.new("RGB", (64, 32)).save(os.path.join(d, "x.png"))
            r = subprocess.run([sys.executable, os.path.join(HERE, "concept.py"), "--op", "upscale", "--init", os.path.join(d, "x.png"), "--out-dir", d],
                               capture_output=True, text=True)
            self.assertIn("upscale needs --hd", json.loads(r.stdout.strip().splitlines()[-1])["error"])

    def test_video_with_sound(self):
        import json, shutil, subprocess, tempfile, wave
        import numpy as np
        from PIL import Image
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("ffmpeg / ffprobe not on PATH")
        with tempfile.TemporaryDirectory() as d:
            Image.fromarray(np.random.default_rng(5).integers(0, 255, (180, 320, 3), dtype=np.uint8)).save(os.path.join(d, "a.png"))
            Image.fromarray(np.tile(np.linspace(255, 0, 180, dtype=np.uint8)[:, None], (1, 320))).save(os.path.join(d, "d.png"))
            snd = os.path.join(d, "tone.wav")
            with wave.open(snd, "wb") as w:  # 0.6 s of a 440 Hz tone: shorter than the clip, so silence pads it
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
                w.writeframes((np.sin(np.arange(int(22050 * 0.6)) * 2 * np.pi * 440 / 22050) * 8000).astype("<i2").tobytes())
            r = subprocess.run([sys.executable, os.path.join(HERE, "still_video.py"), "--in", os.path.join(d, "a.png"), "--depth", os.path.join(d, "d.png"),
                                "--seconds", "2", "--audio", snd, "--out-dir", d], capture_output=True, text=True, timeout=300)
            out = json.loads(r.stdout.strip().splitlines()[-1])
            self.assertTrue(out["ok"], out.get("error"))
            self.assertEqual(out["audio"], "tone.wav")
            probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name:format=duration", "-of", "json",
                                    out["outputs"][0]["path"]], capture_output=True, text=True)
            info = json.loads(probe.stdout)
            kinds = {x["codec_type"]: x["codec_name"] for x in info["streams"]}
            self.assertEqual(kinds.get("audio"), "aac")
            self.assertEqual(kinds.get("video"), "h264")
            self.assertAlmostEqual(float(info["format"]["duration"]), 2.0, delta=0.15)
            r = subprocess.run([sys.executable, os.path.join(HERE, "still_video.py"), "--in", os.path.join(d, "a.png"), "--depth", os.path.join(d, "d.png"),
                                "--seconds", "1", "--audio", os.path.join(d, "a.png"), "--out-dir", d], capture_output=True, text=True, timeout=300)
            self.assertIn("sound file", json.loads(r.stdout.strip().splitlines()[-1])["error"])

    def test_size_choice_never_drops_what_was_asked(self):
        self.assertEqual(concept.pick_hd("8k", "best"), "8k")
        self.assertEqual(concept.pick_hd("none", "best"), "2k")
        self.assertEqual(concept.pick_hd("4k", "fast"), "4k")
        self.assertEqual(concept.pick_hd("none", "balanced"), "none")

    def test_upscale_refuses_a_picture_too_small(self):
        from PIL import Image
        with self.assertRaises(ValueError):
            concept.upscale_to(Image.new("RGB", (100, 50)), 7680)  # 7 doublings needed, 4 allowed: refused before any GPU work

    def test_bad_sound_is_refused_before_rendering(self):
        import json, subprocess, tempfile, time
        import numpy as np
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            Image.fromarray(np.zeros((180, 320, 3), np.uint8)).save(os.path.join(d, "a.png"))
            Image.fromarray(np.zeros((180, 320), np.uint8)).save(os.path.join(d, "d.png"))
            t0 = time.time()
            r = subprocess.run([sys.executable, os.path.join(HERE, "still_video.py"), "--in", os.path.join(d, "a.png"), "--depth", os.path.join(d, "d.png"),
                                "--seconds", "20", "--audio", os.path.join(d, "none.mp3"), "--out-dir", d], capture_output=True, text=True, timeout=120)
            self.assertIn("sound file", json.loads(r.stdout.strip().splitlines()[-1])["error"])
            self.assertFalse([f for f in os.listdir(d) if f.endswith(".mp4")])  # no frames were rendered for nothing

    def test_ruby_edit_lists_match_python(self):
        self.assertEqual(rb_words("OPS"), ["text", "image", "fill", "extend", "remove", "upscale", "tile"])
        self.assertIn('choices=["text", "image", "fill", "extend", "remove", "upscale", "tile"]', open(os.path.join(HERE, "concept.py"), encoding="utf8").read())

    def test_board_limit_matches_ruby(self):
        import board
        self.assertEqual(int(re.search(r"MAX_BOARD = (\d+)", RB).group(1)), board.MAX_PICTURES)

    def test_seam_ratio_tells_a_tile_from_a_picture_that_does_not_tile(self):
        import numpy as np
        from PIL import Image
        yy, xx = np.mgrid[0:256, 0:256]
        wave = 128 + 60 * np.sin(2 * np.pi * xx / 64) + 40 * np.cos(2 * np.pi * yy / 32)  # whole periods: wraps round exactly
        tile = Image.fromarray(np.stack([wave] * 3, -1).astype(np.uint8))
        ramp = Image.fromarray(np.stack([xx * 0.9 + yy * 0.1] * 3, -1).astype(np.uint8))  # dark left edge, light right edge
        self.assertLess(concept.seam_ratio(tile), 1.5)
        self.assertGreater(concept.seam_ratio(ramp), 20)

    def test_make_circular_wraps_every_padded_convolution(self):
        import torch
        net = torch.nn.Sequential(torch.nn.Conv2d(3, 4, 3, padding=1), torch.nn.Conv2d(4, 4, 1), torch.nn.Conv2d(4, 3, 3, padding=1))
        self.assertEqual(concept.make_circular(net), 2)  # the 1x1 conv has no padding and stays as it is
        self.assertEqual([m.padding_mode for m in net], ["circular", "zeros", "circular"])
        x = torch.rand(1, 3, 16, 16)
        with torch.no_grad():  # a wrapping net commutes with a wrap-round shift: no edge exists
            self.assertTrue(torch.allclose(net(torch.roll(x, 5, dims=3)), torch.roll(net(x), 5, dims=3), atol=1e-5))

    def test_board_end_to_end_cpu(self):
        import json, subprocess, tempfile
        from PIL import Image
        with tempfile.TemporaryDirectory(prefix="board with spaces ") as d:
            pics = []
            for i, size in enumerate([(1344, 768), (768, 1344), (7680, 4389)]):  # wide, tall, 8K
                p = os.path.join(d, f"r{i}.png")
                Image.new("RGB", size, (40 * i, 120, 200)).save(p)
                pics.append({"path": p, "caption": f"result {i} " + "long words " * 30})
            job = os.path.join(d, "job.json")
            json.dump({"pictures": pics, "title": "Test house", "per_page": 2, "out_dir": os.path.join(d, "out"),
                       "status": os.path.join(d, "status.json")}, open(job, "w"))
            r = subprocess.run([sys.executable, os.path.join(HERE, "board.py"), "--job", job], capture_output=True, text=True)
            out = json.loads(r.stdout.strip().splitlines()[-1])
            self.assertEqual(r.returncode, 0, out)
            self.assertEqual(out["pages"], 2)
            self.assertTrue(os.path.getsize(out["pdf"]) > 1000)
            from PIL import PdfParser
            pdf = PdfParser.PdfParser(out["pdf"])  # an independent reader: both pages made it into the one PDF
            try:
                self.assertEqual(len(pdf.pages), 2)
            finally:
                pdf.close()
            with Image.open(out["outputs"][1]["path"]) as pg:
                self.assertEqual(pg.size, (2480, 1754))  # A3 landscape at 150 dpi
                px = pg.convert("RGB").load()
                self.assertEqual(px[1240, 877], (80, 120, 200))  # the 8K picture fills the middle of page 2 in its own colour
                self.assertEqual(px[20, 20], (255, 255, 255))  # the margin stays white
            self.assertEqual(json.load(open(os.path.join(d, "status.json")))["stage"], "done")
            json.dump({"pictures": [{"path": os.path.join(d, "job.json")}], "out_dir": d}, open(job, "w"))  # not a picture
            r = subprocess.run([sys.executable, os.path.join(HERE, "board.py"), "--job", job], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("not a picture file", r.stdout)
        import concept
        self.assertEqual(rb_words("HD"), ["none"] + list(concept.LONG_SIDE))
        self.assertEqual(rb_words("EFFECTS"), list(still_video.EFFECTS))


if __name__ == "__main__":
    unittest.main()
