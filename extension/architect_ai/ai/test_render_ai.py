"""Render AI tests: critique -> parameter mapping, image-statistics fallback, edge-compare gate, camera planner and walkthrough path.
No model, no GPU, no network and no key is needed (the vision model is replaced by fixed answers).
    py -B -m unittest discover -s extension/architect_ai/ai -p "test_render_ai.py"
"""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import render_ai as R  # noqa: E402


def room_picture(h=360, w=640, wall=(0.55, 0.52, 0.48), window=0.97, floor=(0.30, 0.26, 0.22), shift=0, win_w=130):
    """A drawn interior: wall, floor, a window and a door, a table: strong straight edges like a render."""
    a = np.zeros((h, w, 3), np.float32)
    a[:] = wall
    a[int(h * 0.7):] = floor
    a[int(h * 0.15):int(h * 0.55), 90 + shift:90 + shift + win_w] = window  # window
    a[int(h * 0.2):int(h * 0.7), 440:520] = (0.25, 0.18, 0.12)  # door
    a[int(h * 0.62):int(h * 0.72), 200:380] = (0.4, 0.3, 0.2)  # table top
    a[int(h * 0.72):int(h * 0.9), 215:230] = (0.4, 0.3, 0.2)
    a[int(h * 0.72):int(h * 0.9), 350:365] = (0.4, 0.3, 0.2)
    return np.clip(a, 0, 1)


class Stats(unittest.TestCase):
    def test_dark_picture_is_called_dark_with_no_model(self):
        s = R.stats(room_picture() * 0.3)
        v = R.fallback_verdicts(s)
        self.assertIn(v['exposure'], ('too_dark', 'slightly_dark'))
        self.assertLess(s['median'], 0.25)

    def test_bright_and_clipped_windows(self):
        a = room_picture(wall=(0.9, 0.9, 0.9), window=1.0, win_w=300)
        s = R.stats(a)
        v = R.fallback_verdicts(s)
        self.assertEqual(v['windows'], 'blown')
        self.assertIn(v['exposure'], ('slightly_bright', 'too_bright'))
        self.assertGreater(s['clipped_high'], 0.04)

    def test_warm_cast(self):
        a = room_picture(wall=(0.8, 0.5, 0.3), floor=(0.5, 0.3, 0.2))
        self.assertIn(R.fallback_verdicts(R.stats(a))['white_balance'], ('too_warm', 'slightly_warm'))
        self.assertIn(R.fallback_verdicts(R.stats(room_picture(wall=(0.4, 0.5, 0.8), floor=(0.2, 0.3, 0.5))))['white_balance'], ('too_cool', 'slightly_cool'))

    def test_noise_and_texture_measured(self):
        rng = np.random.default_rng(1)
        clean = room_picture()
        noisy = np.clip(clean + rng.normal(0, 0.06, clean.shape).astype(np.float32), 0, 1)
        self.assertGreater(R.stats(noisy)['noise'], R.stats(clean)['noise'] * 3)
        self.assertEqual(R.fallback_verdicts(R.stats(noisy))['noise'], 'heavy')

    def test_converging_verticals_measured(self):
        h, w = 360, 640
        a = np.full((h, w, 3), 0.8, np.float32)
        y, x = np.mgrid[0:h, 0:w]
        for x0, lean in ((120, +0.12), (520, -0.12)):  # left edge leans right toward the top, right edge leans left: converging
            xe = x0 + (h - y) * lean
            a[np.abs(x - xe) < 3] = 0.1
        self.assertEqual(R.fallback_verdicts(R.stats(a))['verticals'], 'converging')
        b = np.full((h, w, 3), 0.8, np.float32)
        b[:, 118:124] = 0.1
        b[:, 518:524] = 0.1
        self.assertEqual(R.fallback_verdicts(R.stats(b))['verticals'], 'ok')

    def test_score_orders_pictures(self):
        good = R.stats_score(R.stats(room_picture() * 0.85 + 0.05))
        dark = R.stats_score(R.stats(room_picture() * 0.2))
        self.assertGreater(good, dark)


class Verdicts(unittest.TestCase):
    def good(self, **kw):
        v = {'exposure': 'ok', 'white_balance': 'ok', 'windows': 'ok', 'dark_corners': 'none', 'noise': 'none', 'materials': 'ok', 'composition': 'good', 'verticals': 'ok', 'overall': 8}
        v.update(kw)
        return v

    def test_clean_accepts_rubric_words_and_rejects_the_rest(self):
        self.assertEqual(R.clean_verdicts(self.good(exposure='Too Dark'))['exposure'], 'too_dark')
        for bad in ({**self.good(), 'exposure': 'dim'}, {**self.good(), 'overall': 'high'}, {k: v for k, v in self.good().items() if k != 'windows'}, 'text', None):
            with self.assertRaises(ValueError):
                R.clean_verdicts(bad)

    def test_model_claim_against_the_numbers_is_overridden(self):
        s = R.stats(room_picture(wall=(0.7, 0.7, 0.7)) * 1.0)
        model = R.clean_verdicts(self.good(exposure='too_dark', windows='blown'))
        v, over = R.reconcile(model, s)
        self.assertNotEqual(v['exposure'], 'too_dark')
        self.assertTrue(over)
        self.assertEqual(R.reconcile(None, s)[0]['notes'], 'from image statistics')

    def test_model_agreeing_is_kept(self):
        s = R.stats(room_picture() * 0.4)
        model = R.clean_verdicts(self.good(exposure='too_dark', materials='flat', composition='too_close'))
        v, over = R.reconcile(model, s)
        self.assertEqual(v['materials'], 'flat')
        self.assertEqual(v['composition'], 'too_close')


class Mapping(unittest.TestCase):
    def setUp(self):
        self.s = R.stats(room_picture() * 0.3)

    def verd(self, **kw):
        v = {'exposure': 'ok', 'white_balance': 'ok', 'windows': 'ok', 'dark_corners': 'none', 'noise': 'none', 'materials': 'ok', 'composition': 'good', 'verticals': 'ok', 'overall': 6}
        v.update(kw)
        return v

    def test_too_dark_raises_exposure_by_the_measured_stops(self):
        p, ch = R.apply_findings(R.default_params(), self.verd(exposure='too_dark'), self.s)
        self.assertGreater(p['exposure'], 0.4)
        self.assertLessEqual(p['exposure'], 1.5)
        self.assertEqual(ch[0]['param'], 'exposure')

    def test_steps_shrink_each_round(self):
        s = {**self.s, 'median': 0.3}
        a, _ = R.apply_findings(R.default_params(), self.verd(exposure='slightly_dark'), s, 1)
        b, _ = R.apply_findings(R.default_params(), self.verd(exposure='slightly_dark'), s, 3)
        self.assertGreater(a['exposure'], b['exposure'] > 0 and b['exposure'])

    def test_every_value_stays_inside_its_limit(self):
        p = R.default_params()
        for rnd in range(1, 12):
            p, _ = R.apply_findings(p, self.verd(exposure='too_dark', white_balance='too_warm', windows='blown', dark_corners='heavy', noise='heavy', composition='too_close', materials='flat'),
                                    {**self.s, 'cast_rb': 2.5}, rnd, native_lighting=True)
        for k, (lo, hi) in R.LIMITS.items():
            if p.get(k) is not None:
                self.assertTrue(lo <= p[k] <= hi, (k, p[k]))

    def test_white_balance_cool_down_a_warm_picture(self):
        p, ch = R.apply_findings(R.default_params(), self.verd(white_balance='too_warm'), {**self.s, 'cast_rb': 1.7})
        self.assertLess(p['white_balance_k'], 6500)
        p2, _ = R.apply_findings(R.default_params(), self.verd(white_balance='too_cool'), {**self.s, 'cast_rb': 0.7})
        self.assertGreater(p2['white_balance_k'], 6500)

    def test_blown_windows_native_and_proxy(self):
        n, _ = R.apply_findings(R.default_params(), self.verd(windows='blown'), self.s, native_lighting=True)
        self.assertLess(n['sun_strength'], 1.0)
        pr, ch = R.apply_findings(R.default_params(), self.verd(windows='blown'), self.s, native_lighting=False)
        self.assertEqual(pr['sun_strength'], 1.0)
        self.assertLess(pr['contrast'], 0)
        self.assertIn('not exposed', ' '.join(c['why'] for c in ch))

    def test_dark_corners_noise_composition_verticals(self):
        p, _ = R.apply_findings(R.default_params(24), self.verd(dark_corners='heavy', noise='heavy', composition='too_close', verticals='converging'), self.s, native_lighting=True)
        self.assertGreater(p['interior_gain'], 1.2)
        self.assertEqual(p['samples'], 48)
        self.assertGreater(p['back_off_mm'], 0)
        self.assertLess(p['focal_mm'], 22)
        self.assertTrue(p['two_point'])

    def test_render_settings_shape(self):
        p, _ = R.apply_findings(R.default_params(), self.verd(exposure='too_dark', white_balance='too_warm', verticals='tilted'), {**self.s, 'cast_rb': 1.7})
        st = R.to_render_settings(p)
        self.assertEqual(set(st['post']) - {'bloom'}, {'exposure', 'contrast', 'denoise', 'white_balance_k'})
        self.assertTrue(st['camera']['two_point'])
        self.assertEqual(st['lighting'], {})
        self.assertIn('sun_strength', R.to_render_settings(p, True)['lighting'])

    def test_loop_converges_on_a_measured_picture(self):
        """The mapping applied to the picture's own numbers moves an under-exposed picture toward the target median."""
        a = room_picture() * 0.3
        p = R.default_params()
        last = abs(math.log2(R.stats(a)['median'] / 0.42))
        for rnd in (1, 2, 3):
            s = R.stats(a)
            v = R.fallback_verdicts(s)
            p, _ = R.apply_findings(p, v, s, rnd)
            a = np.clip(room_picture() * 0.3 * 2 ** p['exposure'], 0, 1)  # what a renderer's exposure does, to first order
            now = abs(math.log2(R.stats(a)['median'] / 0.42))
            self.assertLess(now, last + 1e-6)
            last = now
        self.assertLess(last, 0.5)


class Gate(unittest.TestCase):
    def test_same_picture_passes(self):
        a = room_picture()
        g = R.edge_gate(a, a)
        self.assertTrue(g['passed'])
        self.assertGreater(g['ssim'], 0.99)

    def test_blur_noise_and_grade_pass(self):
        a = room_picture()
        rng = np.random.default_rng(3)
        b = np.clip(R.box_blur(a, 1) * 1.08 + rng.normal(0, 0.01, a.shape).astype(np.float32), 0, 1)
        self.assertTrue(R.edge_gate(a, b)['passed'], R.edge_gate(a, b))

    def test_enlargement_passes(self):
        from PIL import Image
        a = room_picture()
        big = np.asarray(Image.fromarray((a * 255).astype('uint8')).resize((1280, 720), Image.LANCZOS), dtype=np.float32) / 255
        self.assertTrue(R.edge_gate(a, big)['passed'])

    def test_moved_window_is_rejected(self):
        g = R.edge_gate(room_picture(), room_picture(shift=200))
        self.assertFalse(g['passed'])
        self.assertTrue(g['reasons'])

    def test_removed_and_resized_objects_are_rejected(self):
        a = room_picture()
        b = a.copy()
        b[:, 440:520] = b[0, 0]  # the door is gone
        b[int(360 * .62):int(360 * .9), 200:380] = b[0, 0]  # and the table
        self.assertFalse(R.edge_gate(a, b)['passed'])
        c = room_picture(win_w=260)  # window doubled in width
        self.assertFalse(R.edge_gate(a, c)['passed'])

    def test_unrelated_picture_is_rejected(self):
        rng = np.random.default_rng(5)
        self.assertFalse(R.edge_gate(room_picture(), rng.random((360, 640, 3)).astype(np.float32))['passed'])


def rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


L_SHAPE = [[4000, 4000], [8000, 4000], [8000, 8000], [6000, 8000], [6000, 6000], [4000, 6000]]


class Cameras(unittest.TestCase):
    def test_hero_is_a_corner_looking_at_the_window_wall(self):
        room = {'id': 'r1', 'name': 'Living', 'outline': rect(0, 0, 5000, 4000), 'z': 0, 'doors': [[0, 2000]], 'windows': [[5000, 2000], [5000, 2800]]}
        c = R.plan_room_cameras(room)
        h = c['hero']
        self.assertTrue(R.pip(h['eye'][:2], room['outline']))
        self.assertGreaterEqual(R.edge_dist(h['eye'][:2], room['outline']), 420)
        self.assertTrue(1200 <= h['eye'][2] <= 1500)
        self.assertTrue(18 <= h['focal_mm'] <= 24)
        self.assertTrue(h['two_point'])
        self.assertGreaterEqual(h['windows_in_view'], 1)
        self.assertEqual(h['doors_in_view'], 0)
        self.assertEqual(h['target'][2], h['eye'][2])  # level: verticals stay vertical

    def test_pano_is_the_open_middle_at_1400(self):
        c = R.plan_room_cameras({'id': 'r', 'outline': rect(0, 0, 6000, 4000), 'z': 3000})
        self.assertEqual(c['pano']['eye'][2], 4400)
        self.assertLess(abs(c['pano']['eye'][1] - 2000), 150)
        self.assertGreaterEqual(c['pano']['clearance_mm'], 1900)

    def test_second_corner_differs_and_l_shaped_room_works(self):
        c = R.plan_room_cameras({'id': 'r', 'name': 'L', 'outline': L_SHAPE, 'z': 0, 'windows': [[8000, 5000]]})
        self.assertTrue(c['corner'])
        d = abs((c['corner']['yaw_deg'] - c['hero']['yaw_deg'] + 180) % 360 - 180)
        self.assertGreaterEqual(d, 70)
        for cam in (c['hero'], c['corner']):
            self.assertTrue(R.pip(cam['eye'][:2], L_SHAPE))

    def test_narrow_room_gets_the_widest_lens(self):
        self.assertEqual(R.plan_room_cameras({'id': 'b', 'outline': rect(0, 0, 3000, 2400), 'z': 0})['hero']['focal_mm'], 18.0)


class Plan(unittest.TestCase):
    def test_doors_and_windows_are_assigned_to_the_rooms_they_sit_on(self):
        rooms = [{'id': 'A', 'outline': rect(0, 0, 4000, 4000), 'z': 0}, {'id': 'B', 'outline': rect(4300, 0, 8000, 4000), 'z': 0}]
        out = R.plan_cameras({'rooms': rooms, 'doors': [[4150, 2000]], 'windows': [[0, 2000, 1000], [8000, 1000, 1000], [4000, 4000, 9000]]})
        self.assertEqual(len(out['rooms']), 2)
        self.assertNotIn('walk', out)
        self.assertGreaterEqual(out['rooms'][0]['hero']['windows_in_view'] + out['rooms'][1]['hero']['windows_in_view'], 1)


ROOMS = [{'id': 'A', 'outline': rect(0, 0, 4000, 4000), 'z': 0}, {'id': 'B', 'outline': rect(4000, 0, 8000, 4000), 'z': 0}, {'id': 'C', 'outline': L_SHAPE, 'z': 0}]
ROUTE = {'points': [[2000, 2000, 1600], [4000, 2000, 1600], [6000, 2000, 1600], [7000, 4000, 1600], [7000, 7000, 1600]], 'doors': [1, 3]}


class Walk(unittest.TestCase):
    def setUp(self):
        self.w = R.plan_walk(ROOMS, ROUTE, speed_mm_s=1100.0)

    def test_no_collisions(self):
        self.assertTrue(self.w['checks']['collision_free'], self.w['notes'])
        self.assertTrue(self.w['checks']['keyframes_collision_free'], self.w['notes'])
        rooms = [{**r, '_poly': r['outline']} for r in ROOMS]
        fr = R.door_frames(rooms, [[4000, 2000], [7000, 4000]])
        for p in self.w['points']:
            self.assertTrue(R.valid_point(p, rooms, fr, 200), p)

    def test_crosses_each_door_square_on(self):
        pts = self.w['points']
        i = min(range(len(pts)), key=lambda k: math.hypot(pts[k][0] - 4000, pts[k][1] - 2000))
        a, b = pts[max(i - 3, 0)], pts[min(i + 3, len(pts) - 1)]
        self.assertLess(abs(b[1] - a[1]), 120)  # straight through the wall opening (the wall runs along y)
        self.assertGreater(b[0] - a[0], 400)

    def test_smooth_headings(self):
        pts = self.w['points']
        turns = []
        for p, q, r in zip(pts, pts[1:], pts[2:]):
            a1, a2 = math.atan2(q[1] - p[1], q[0] - p[0]), math.atan2(r[1] - q[1], r[0] - q[0])
            turns.append(abs((a2 - a1 + math.pi) % (2 * math.pi) - math.pi))
        self.assertLess(max(math.degrees(t) for t in turns), 25)  # at most 25 degrees per 100 mm step: no sharp corner
        self.assertGreater(self.w['smoothing'], 0)

    def test_constant_speed(self):
        eyes, _ = R.walk_frames(self.w, 24)
        steps = [math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(eyes, eyes[1:])]
        mean = sum(steps) / len(steps)
        self.assertLess(max(abs(s - mean) for s in steps) / mean, 0.06)
        self.assertLess(abs(mean * 24 - 1100.0) / 1100.0, 0.06)

    def test_keyframes_look_ahead_without_snapping(self):
        k = self.w['keyframes']
        yaws = [math.atan2(c['target'][1] - c['eye'][1], c['target'][0] - c['eye'][0]) for c in k]
        for a, b in zip(yaws, yaws[1:]):
            self.assertLess(abs((b - a + math.pi) % (2 * math.pi) - math.pi), math.radians(25))
        self.assertTrue(all(abs(c['eye'][2] - 1500) < 1 for c in k))

    def test_reroutes_around_a_wall_corner(self):
        rooms = [{**r, '_poly': r['outline']} for r in ROOMS]
        a, b = [4300, 5500], [7000, 7500]
        self.assertFalse(R.seg_ok(a, b, rooms, []))
        alt = R.reroute(a, b, rooms, [])
        self.assertTrue(alt and len(alt) >= 3)
        self.assertTrue(all(R.seg_ok(p, q, rooms, []) for p, q in zip(alt, alt[1:])))

    def test_catmull_is_the_same_curve_as_render_studio(self):
        # RenderStudio.catmull through 3 points with per=24 gives 2*24+1 points and keeps its ends
        c = R.catmull([[0, 0], [1000, 0], [2000, 500]])
        self.assertEqual(len(c), 49)
        self.assertEqual(c[0], [0.0, 0.0])
        self.assertEqual(c[-1], [2000, 500])


class Pipeline(unittest.TestCase):
    """The enhance pipeline with fake model CLIs (one softens, one moves the window, one enlarges 2x): gates, labels, originals."""
    def setUp(self):
        import tempfile
        from PIL import Image
        self.d = tempfile.mkdtemp()
        self.src = os.path.join(self.d, 'render.png')
        Image.fromarray((room_picture(720, 1280) * 255).astype('uint8')).save(self.src)
        self.models = os.path.join(self.d, 'models')
        os.makedirs(self.models)
        self.tool = os.path.join(self.d, 'tool.py')
        with open(self.tool, 'w') as f:
            f.write("import sys\n"
                    "from PIL import Image, ImageFilter, ImageChops\n"
                    "mode, src, dst, scale = sys.argv[1:5]\n"
                    "im = Image.open(src).convert('RGB')\n"
                    "if mode == 'soft':\n    im = im.filter(ImageFilter.GaussianBlur(0.6))\n"
                    "if mode == 'move':\n    im = ImageChops.offset(im, 90, 0)\n"
                    "if mode == 'up':\n    im = im.resize((round(im.size[0] * float(scale)), round(im.size[1] * float(scale))), Image.LANCZOS)\n"
                    "im.save(dst)\n")
        R.MODELS_DIR = self.models
        R.gpu_lock.path = os.path.join(self.d, 'gpu.lock')

    def write(self, enh):
        import json
        py, tool = sys.executable, self.tool
        with open(os.path.join(self.models, 'manifest.json'), 'w') as f:
            json.dump({'models': [
                {'id': 'sdxl-controlnet-realism', 'kind': 'enhancer', 'cli': [py, tool, enh, '{input}', '{output}', '{scale}']},
                {'id': 'realesrgan-x4', 'kind': 'upscaler', 'cli': [py, tool, 'up', '{input}', '{output}', '{scale}']},
                {'id': 'depth-small', 'kind': 'depth', 'installed': False, 'cli': [py, tool, 'soft', '{input}', '{output}', '1']}]}, f)

    def test_no_manifest_means_not_available_not_a_crash(self):
        c = R.caps()
        self.assertFalse(c['local_enhancer']['available'])
        self.assertIn('not available', c['local_enhancer']['reason'])
        self.assertEqual(R.manifest(), {})

    def test_manifest_detection_skips_uninstalled(self):
        self.write('soft')
        self.assertEqual(sorted(R.manifest()), ['enhancer', 'upscaler'])

    def test_good_enhancer_then_upscale_saves_both_and_labels(self):
        import json
        self.write('soft')
        before = open(self.src, 'rb').read()
        r = R.enhance({'image': self.src, 'scale': 2.0, 'stages': ['enhance', 'upscale']})
        self.assertTrue(r['ok'], r)
        self.assertEqual(open(self.src, 'rb').read(), before)  # the original is untouched
        self.assertTrue(os.path.isfile(r['output']) and r['output'] != self.src)
        self.assertEqual(r['label'], 'AI-upscaled')
        self.assertFalse(r['native_render'])
        side = json.load(open(os.path.splitext(r['output'])[0] + '.enhance.json'))
        self.assertEqual(side['original'], self.src)
        self.assertEqual(side['enhanced_size'], [2560, 1440])
        self.assertEqual([x['stage'] for x in r['steps']], ['enhance', 'upscale'])
        self.assertFalse([f for f in os.listdir(self.d) if '_ai_s' in f])  # the stage files are gone

    def test_enhancer_that_moves_geometry_is_rejected_and_nothing_is_saved(self):
        self.write('move')
        r = R.enhance({'image': self.src, 'stages': ['enhance']})
        self.assertFalse(r['ok'])
        self.assertTrue(r['tried'][0]['rejected'])
        self.assertFalse([f for f in os.listdir(self.d) if f.endswith('_ai.png')])

    def test_cloud_needs_a_key_and_consent_and_hybrid_prefers_local(self):
        self.write('soft')
        r = R.enhance({'image': self.src, 'mode': 'cloud'})
        self.assertFalse(r['ok'])
        self.assertIn('not available', r['error'])
        h = R.enhance({'image': self.src, 'mode': 'hybrid', 'stages': ['enhance']})
        self.assertTrue(h['ok'])
        self.assertEqual(h['provider'], 'local')

    def test_default_chain_is_upscale_only_and_enhance_is_opt_in(self):
        self.write('move')  # an enhancer that would be rejected: never called by default
        r = R.enhance({'image': self.src})
        self.assertTrue(r['ok'], r)
        self.assertEqual([x['stage'] for x in r['steps']], ['upscale'])

    def test_installer_manifest_without_cli_gets_the_tool_clis(self):
        import json
        tools = os.path.join(self.d, 'tools')
        os.makedirs(tools)
        open(os.path.join(tools, 'enhance.py'), 'w').close()
        os.environ['ARCHITECT_AI_TOOLS'] = tools
        try:
            with open(os.path.join(self.models, 'manifest.json'), 'w') as f:
                json.dump({'python': sys.executable, 'models': [{'name': 'realesrgan-x4plus', 'role': 'upscaler', 'installed': True}, {'name': 'depth-anything-v2-small', 'role': 'depth', 'installed': True},
                                                                  {'name': 'sdxl-base-1.0-fp16', 'role': 'enhancer', 'installed': True}, {'name': 'x', 'role': 'depth', 'installed': False}]}, f)
            m = R.manifest()
        finally:
            del os.environ['ARCHITECT_AI_TOOLS']
        self.assertEqual(sorted(m), ['depth', 'edges', 'enhancer', 'upscaler'])
        self.assertTrue(m['enhancer']['cli'][1].endswith('enhance.py'))
        self.assertIn('{depth}', m['enhancer']['cli'])
        self.assertEqual(m['upscaler']['cli'][-1], '{scale2}')

    def test_gpu_busy_exit_is_retried_not_forced(self):
        tool = os.path.join(self.d, 'busy.py')
        with open(tool, 'w') as f:
            f.write("import sys, os\nflag = sys.argv[1] + '.n'\nn = int(open(flag).read()) if os.path.exists(flag) else 0\nopen(flag, 'w').write(str(n + 1))\n"
                    "if n < 1:\n    print('{\"ok\": false, \"error\": \"gpu_busy\"}')\n    sys.exit(2)\nopen(sys.argv[2], 'w').write('x')\nprint('{\"ok\": true}')\n")
        import time
        real = time.sleep
        time.sleep = lambda s: None
        try:
            r = R.run_cli({'cli': [sys.executable, tool, os.path.join(self.d, 'cnt'), '{output}']}, self.src, os.path.join(self.d, 'o.bin'))
        finally:
            time.sleep = real
        self.assertTrue(r['ok'], r)
        self.assertEqual(open(os.path.join(self.d, 'cnt.n')).read(), '2')

    def test_output_may_not_be_the_original(self):
        with self.assertRaises(ValueError):
            R.enhance({'image': self.src, 'output': self.src})

    def test_region_merge_puts_back_the_painted_out_block(self):
        from PIL import Image
        a = room_picture(720, 1280)
        b = a.copy()
        b[100:400, 80:230] = b[0, 0]  # the window is painted out in the AI result
        dst, out = os.path.join(self.d, 'b.png'), os.path.join(self.d, 'm.png')
        Image.fromarray((b * 255).astype('uint8')).save(dst)
        rm = R.region_merge(self.src, dst, out)
        self.assertGreater(rm['kept_render'], 0)
        m = np.asarray(Image.open(out), dtype=np.float32) / 255
        self.assertGreater(float(m[150:350, 100:210].mean()), 0.8)  # the window is back


class Story(unittest.TestCase):
    def test_film_without_a_walk_still_fills_its_duration(self):
        rooms = [{'id': 'A', 'name': 'Living', 'type': 'living', 'outline': rect(0, 0, 4000, 4000), 'z': 0}]
        p = R.plan_story({'text': '6 second tour: aerial, living, end sunset', 'rooms': rooms, 'legs': [], 'use_model': False})
        self.assertEqual([x['kind'] for x in p['segments']], ['aerial', 'static'])
        self.assertAlmostEqual(p['planned_s'], 6.0, delta=0.2)

    TEXT = '90-second walkthrough, start aerial, entrance, living, kitchen, master bedroom, terrace, end sunset'

    def test_keywords(self):
        s = R.parse_story(self.TEXT)
        self.assertEqual(s['shots'], ['aerial', 'entrance', 'living', 'kitchen', 'master', 'terrace'])
        self.assertEqual(s['duration_s'], 90.0)
        self.assertEqual(s['end_lighting'], 'golden_hour')
        self.assertEqual(R.parse_story('a 2 minute tour of the kitchen')['duration_s'], 120.0)

    def test_plan_has_cameras_path_duration_speed_transitions(self):
        rooms = [{'id': 'A', 'name': 'Living', 'type': 'living', 'outline': rect(0, 0, 4000, 4000), 'z': 0}, {'id': 'B', 'name': 'Kitchen', 'type': 'kitchen', 'outline': rect(4000, 0, 8000, 4000), 'z': 0},
                 {'id': 'C', 'name': 'Master Bedroom', 'type': 'bedroom', 'outline': L_SHAPE, 'z': 0}, {'id': 'T', 'name': 'Terrace', 'type': 'terrace', 'outline': rect(0, 0, 4000, 4000), 'z': 3200}]
        legs = [[[2000, 2000], [4000, 2000], [6000, 2000]], [[6000, 2000], [7000, 4000], [7000, 5000]]]
        p = R.plan_story({'text': self.TEXT, 'rooms': rooms, 'legs': legs, 'entry_room': 'A', 'use_model': False, 'bounds_mm': [[0, 0, 0], [8000, 8000, 6400]]})
        self.assertEqual([x['kind'] for x in p['segments']], ['aerial', 'interior', 'static'])
        interior = p['segments'][1]
        self.assertEqual(interior['rooms'], ['A', 'B', 'C'])
        self.assertTrue(interior['checks']['collision_free'])
        self.assertAlmostEqual(p['planned_s'], 90.0, delta=1.0)
        self.assertEqual([x['transition_in'] for x in p['segments']], ['cut', 'dissolve', 'dissolve'])
        self.assertEqual(p['segments'][-1]['lighting'], 'golden_hour')
        self.assertEqual(p['segments'][0]['lighting'], 'day')
        self.assertTrue(p['speed_m_s'] < 0.5 and any('very slow' in n for n in p['notes']))  # a 7 m route in a 90 s film: the director says so
        self.assertEqual(p['status'], 'proposed')
        self.assertEqual(p['frames'], round(p['planned_s'] * 24))


if __name__ == '__main__':
    unittest.main()
