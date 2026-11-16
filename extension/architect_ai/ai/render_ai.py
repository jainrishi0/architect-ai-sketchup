"""ARCHITECT AI render AI layer: art director, camera planner, walkthrough path, image enhancers. Local, free, no keys read aloud.
    python render_ai.py <command> request.json result.json
commands: caps | critique | plan | path | enhance
Pure parts (tested in test_render_ai.py, no model and no GPU needed):
  stats / fallback_verdicts / reconcile / apply_findings / to_render_settings   the art director's maths
  plan_room_cameras / plan_walk                                                 the camera planner and the walkthrough path
  edge_map / edge_gate                                                          the geometry gate for every enhancer
Real 3D rule: nothing here projects or pastes an image onto the model. An enhancer works on the output picture only and is
rejected when its edges (the geometry) no longer match the render it started from.
"""
import base64
import heapq
import importlib.util
import io
import json
import math
import os
import sys
import re as _re
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# ---------------------------------------------------------------------------------------------------------------------------
# 1. art director
# ---------------------------------------------------------------------------------------------------------------------------
# What the vision model must answer: every field is one word from a fixed list (so the mapping to render parameters is exact).
RUBRIC = {
    'exposure': ['too_dark', 'slightly_dark', 'ok', 'slightly_bright', 'too_bright'],
    'white_balance': ['too_warm', 'slightly_warm', 'ok', 'slightly_cool', 'too_cool'],
    'windows': ['blown', 'ok', 'dim'],
    'dark_corners': ['none', 'some', 'heavy'],
    'noise': ['none', 'some', 'heavy'],
    'materials': ['flat', 'ok', 'rich'],
    'composition': ['good', 'too_close', 'too_far', 'empty', 'cluttered'],
    'verticals': ['ok', 'converging', 'tilted'],
}
ASK = ('You are a senior interior visualiser judging a draft render of a room. Judge ONLY the picture. Answer with JSON only, each field one of the '
       'listed words: ' + json.dumps(RUBRIC) + '. Also "overall": a number 0-10 (10 = ready to show a client) and "notes": one short sentence. '
       'Meaning: windows=blown when the window area is pure white with no view; dark_corners=heavy when corners or the far wall are almost black; '
       'materials=flat when surfaces look like plain colour with no texture or reflection; verticals=converging when walls lean in toward the top.')

LIMITS = {'exposure': (-3.0, 3.0), 'white_balance_k': (4000.0, 9000.0), 'contrast': (-0.5, 0.5), 'bloom': (0.0, 0.6), 'sun_strength': (0.3, 1.6),
          'sky_strength': (0.5, 1.6), 'interior_gain': (0.6, 2.5), 'focal_mm': (16.0, 35.0), 'eye_height_mm': (1100.0, 1700.0),
          'back_off_mm': (0.0, 1500.0), 'samples': (4, 4096)}


def clamp(v, key):
    lo, hi = LIMITS[key]
    return max(lo, min(hi, v))


def default_params(samples=24):
    return {'exposure': 0.0, 'white_balance_k': None, 'contrast': 0.0, 'bloom': 0.0, 'sun_strength': 1.0, 'sky_strength': 1.0, 'interior_gain': 1.0,
            'focal_mm': None, 'eye_height_mm': None, 'back_off_mm': 0.0, 'two_point': False, 'dof': None, 'samples': samples, 'denoise': True}


def load_image(path, long_side=1024):
    """A float array (h, w, 3) in 0..1, the picture shrunk so its long side is at most `long_side`."""
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert('RGB')
    if long_side and max(im.size) > long_side:
        k = long_side / max(im.size)
        im = im.resize((max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k))), Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def luma(a):
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def box_blur(a, r):
    """Mean over a (2r+1) window, edges repeated (integral image, any dtype float)."""
    import numpy as np
    if r <= 0:
        return a
    p = np.pad(a, [(r + 1, r), (r + 1, r)] + [(0, 0)] * (a.ndim - 2), mode='edge')
    c = p.cumsum(0).cumsum(1)
    n = 2 * r + 1
    s = c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]
    return s / float(n * n)


def tilt_degrees(y):
    """(left, right) mean lean (degrees from vertical, + = top leans right) of the near-vertical edges in the left and right thirds."""
    import numpy as np
    gy, gx = np.gradient(box_blur(y, 1))
    mag = np.hypot(gx, gy)
    thr = max(0.04, float(np.percentile(mag, 94)))
    h, w = y.shape
    out = []
    for lo, hi in ((0, w // 3), (2 * w // 3, w)):
        m = mag[:, lo:hi]
        # an edge's direction is perpendicular to the gradient; lean = atan(-gy/gx) for a nearly horizontal gradient
        ang = np.degrees(np.arctan2(-gy[:, lo:hi], gx[:, lo:hi] + 1e-9))
        ang = np.where(ang > 90, ang - 180, np.where(ang < -90, ang + 180, ang))
        sel = (m > thr) & (np.abs(ang) < 15)
        out.append(float((ang[sel] * m[sel]).sum() / max(m[sel].sum(), 1e-9)) if sel.sum() > 40 else 0.0)
    return out[0], out[1]


def stats(a):
    """Measured picture statistics from a float rgb array."""
    import numpy as np
    y = luma(a)
    h, w = y.shape
    mid = (y > 0.12) & (y < 0.88)
    rb = float(a[..., 0][mid].mean() / max(a[..., 2][mid].mean(), 1e-4)) if mid.sum() > 100 else 1.0
    lap = y[1:-1, 1:-1] * 4 - y[:-2, 1:-1] - y[2:, 1:-1] - y[1:-1, :-2] - y[1:-1, 2:]
    flat = box_blur(np.abs(lap), 2) < np.percentile(box_blur(np.abs(lap), 2), 35)  # the calmest third of the picture: noise shows there
    noise = float(np.abs(lap)[flat].mean() * 0.8) if flat.any() else 0.0
    hf = np.abs(y - box_blur(y, 2))  # fine detail (texture) energy
    tex = float(hf[mid].mean()) if mid.sum() > 100 else float(hf.mean())
    cy, cx = h // 5, w // 5
    corners = [y[:cy, :cx].mean(), y[:cy, -cx:].mean(), y[-cy:, :cx].mean(), y[-cy:, -cx:].mean()]
    lt, rt = tilt_degrees(y)
    sat = a.max(-1) - a.min(-1)
    return {'median': float(np.median(y)), 'mean': float(y.mean()), 'p1': float(np.percentile(y, 1)), 'p99': float(np.percentile(y, 99)),
            'clipped_high': float((y > 0.985).mean()), 'clipped_low': float((y < 0.02).mean()), 'cast_rb': rb, 'contrast': float(np.percentile(y, 95) - np.percentile(y, 5)),
            'noise': noise, 'texture': tex, 'darkest_corner': float(min(corners)), 'corners_vs_mean': float(np.mean(corners) / max(y.mean(), 1e-4)),
            'saturation': float(sat.mean()), 'tilt_left': lt, 'tilt_right': rt, 'width': w, 'height': h}


def stats_score(s):
    """0-10 from the numbers alone: a median near 0.42, little clipping, a gentle warm cast, calm noise, some texture."""
    sc = 10.0
    sc -= min(4.0, abs(math.log2(max(s['median'], 0.01) / 0.42)) * 3.0)
    sc -= min(2.5, max(0.0, s['clipped_high'] - 0.01) * 50)
    sc -= min(1.5, max(0.0, s['clipped_low'] - 0.02) * 30)
    sc -= min(1.5, abs(math.log(max(s['cast_rb'], 0.05) / 1.1)) * 3)
    sc -= min(1.0, max(0.0, s['noise'] - 0.012) * 40)
    sc -= min(1.0, max(0.0, 0.012 - s['texture']) * 60)
    return round(max(0.0, sc), 2)


def fallback_verdicts(s):
    """The rubric answered from the numbers alone (used when the model gives no usable answer, and to check the model)."""
    m = s['median']
    exposure = 'too_dark' if m < 0.22 else 'slightly_dark' if m < 0.32 else 'too_bright' if m > 0.68 else 'slightly_bright' if m > 0.56 else 'ok'
    rb = s['cast_rb']
    wb = 'too_warm' if rb > 1.5 else 'slightly_warm' if rb > 1.28 else 'too_cool' if rb < 0.78 else 'slightly_cool' if rb < 0.92 else 'ok'
    windows = 'blown' if s['clipped_high'] > 0.04 else 'ok'
    dark = 'heavy' if s['corners_vs_mean'] < 0.35 or s['darkest_corner'] < 0.04 else 'some' if s['corners_vs_mean'] < 0.6 else 'none'
    noise = 'heavy' if s['noise'] > 0.03 else 'some' if s['noise'] > 0.018 else 'none'
    mats = 'flat' if s['texture'] < 0.006 else 'rich' if s['texture'] > 0.03 else 'ok'
    lt, rt = s['tilt_left'], s['tilt_right']
    ver = 'converging' if (rt - lt) > 3.0 else 'tilted' if abs(lt + rt) / 2 > 2.5 and lt * rt > 0 else 'ok'
    return {'exposure': exposure, 'white_balance': wb, 'windows': windows, 'dark_corners': dark, 'noise': noise, 'materials': mats,
            'composition': 'good', 'verticals': ver, 'overall': stats_score(s), 'notes': 'from image statistics'}


def clean_verdicts(raw):
    """The model's answer as rubric words, or ValueError when it is not usable (a missing or foreign word, no overall)."""
    if not isinstance(raw, dict):
        raise ValueError('not an object')
    out = {}
    for k, words in RUBRIC.items():
        v = str(raw.get(k, '')).strip().lower().replace(' ', '_').replace('-', '_')
        if v not in words:
            raise ValueError(f'{k}: {raw.get(k)!r} is not one of {words}')
        out[k] = v
    o = raw.get('overall')
    if isinstance(o, bool) or not isinstance(o, (int, float)):
        raise ValueError('no overall score')
    out['overall'] = max(0.0, min(10.0, float(o)))
    out['notes'] = str(raw.get('notes') or '')[:200]
    return out


ORDER = {'exposure': RUBRIC['exposure'], 'white_balance': RUBRIC['white_balance'], 'dark_corners': RUBRIC['dark_corners']}


def reconcile(model, s):
    """Model verdicts checked against the numbers. A claim the picture's statistics flatly contradict is replaced by the measured
    word (the numbers are the authority on exposure, cast, clipping, noise); the qualitative ones (materials, composition, verticals
    unless measured) stay the model's. Returns (verdicts, overrides[]); with no model: the measured verdicts."""
    meas = fallback_verdicts(s)
    if model is None:
        return meas, []
    v, over = dict(model), []
    far = lambda k: abs(ORDER[k].index(v[k]) - ORDER[k].index(meas[k])) >= 2  # noqa: E731
    for k in ('exposure', 'white_balance'):
        if far(k):
            over.append(f'{k}: model said {v[k]}, the picture measures {meas[k]}')
            v[k] = meas[k]
    if v['windows'] == 'blown' and s['clipped_high'] < 0.005:
        over.append('windows: model said blown, almost nothing is clipped')
        v['windows'] = 'ok'
    if v['windows'] != 'blown' and s['clipped_high'] > 0.08:
        over.append('windows: more than 8 % of the picture is clipped white')
        v['windows'] = 'blown'
    if v['noise'] == 'none' and meas['noise'] == 'heavy':
        over.append('noise: measured heavy')
        v['noise'] = 'heavy'
    if v['dark_corners'] == 'none' and meas['dark_corners'] == 'heavy':
        over.append('dark_corners: measured heavy')
        v['dark_corners'] = 'heavy'
    if v['verticals'] == 'ok' and meas['verticals'] != 'ok':
        over.append(f'verticals: measured {meas["verticals"]}')
        v['verticals'] = meas['verticals']
    v['overall'] = round(0.5 * model['overall'] + 0.5 * meas['overall'], 2)  # one rank for "keep the best": the model's eye and the numbers
    return v, over


def kelvin_for_cast(rb, current=None):
    """White-balance lamp k that pulls a red/blue ratio toward 1.1 (a gentle warm interior). Lower k cools, higher k warms."""
    d = math.log(max(rb, 0.05) / 1.1)
    k = (current or 6500.0) * math.exp(-0.9 * d)
    return clamp(k, 'white_balance_k')


def apply_findings(params, verdicts, s, rnd=1, native_lighting=False):
    """Next round's parameters from the verdicts and the measured statistics: (params, changes[{param, from, to, why}]).
    Steps shrink each round (damping) so the loop settles instead of swinging."""
    p = dict(params)
    damp = 0.75 ** (rnd - 1)
    changes = []

    def set_(key, val, why):
        old = p.get(key)
        if isinstance(val, float):
            val = round(val, 3)
        if key in LIMITS and val is not None:
            val = clamp(val, key)
        if val != old:
            p[key] = val
            changes.append({'param': key, 'from': old, 'to': val, 'why': why})

    ev = verdicts['exposure']
    if ev != 'ok':  # measured: the stops that put the median on 0.42, three quarters of the way, damped
        need = math.log2(0.42 / max(s['median'], 0.01))
        step = max(-1.5, min(1.5, need * 0.8)) * damp
        if abs(step) < 0.12:
            step = (0.2 if ev in ('too_dark', 'slightly_dark') else -0.2) * damp
        set_('exposure', p['exposure'] + step, f'exposure {ev} (median {s["median"]:.2f}, target 0.42)')
    if verdicts['white_balance'] != 'ok':
        cur = p['white_balance_k'] or 6500.0
        tgt = kelvin_for_cast(s['cast_rb'], p['white_balance_k'])
        set_('white_balance_k', cur + (tgt - cur) * (1.0 if rnd == 1 else 0.8), f'white balance {verdicts["white_balance"]} (red/blue {s["cast_rb"]:.2f})')
    if verdicts['windows'] == 'blown':
        if native_lighting:
            set_('sun_strength', p['sun_strength'] * (1 - 0.3 * damp), 'windows blown: less sun')
            set_('sky_strength', p['sky_strength'] * (1 - 0.15 * damp), 'windows blown: less sky')
        else:
            set_('contrast', p['contrast'] - 0.12 * damp, 'windows blown: flatter highlights (sun and sky strength are not exposed by the renderer yet)')
        set_('bloom', max(0.0, (p['bloom'] or 0.0) - 0.05), 'windows blown: less glow')
    elif verdicts['windows'] == 'dim':
        set_('sun_strength', p['sun_strength'] * (1 + 0.25 * damp), 'windows dim: more sun') if native_lighting else None
    if verdicts['dark_corners'] == 'heavy' or (verdicts['dark_corners'] == 'some' and verdicts['exposure'] in ('ok', 'slightly_bright', 'too_bright')):
        g = 0.45 if verdicts['dark_corners'] == 'heavy' else 0.25
        if native_lighting:
            set_('interior_gain', p['interior_gain'] * (1 + g * damp), 'dark corners: more interior light')
        else:
            set_('contrast', p['contrast'] - 0.1 * damp, 'dark corners: lifted shadows (interior light strength is not exposed by the renderer yet)')
            set_('exposure', p['exposure'] + 0.2 * damp, 'dark corners: brighter overall')
    if verdicts['noise'] != 'none':
        set_('samples', int(p['samples'] * (2 if verdicts['noise'] == 'heavy' else 1.5)), f'noise {verdicts["noise"]}: more samples')
        p['denoise'] = True
    if verdicts['materials'] == 'flat':
        set_('contrast', p['contrast'] + 0.12 * damp, 'materials look flat: more local contrast (the material look itself is the renderer\'s)')
        set_('bloom', min(0.25, (p['bloom'] or 0.0) + 0.04), 'materials look flat: a little glow on speculars')
    c = verdicts['composition']
    if c == 'too_close':
        set_('back_off_mm', p['back_off_mm'] + 500 * damp, 'too close: step back')
        set_('focal_mm', (p['focal_mm'] or 22.0) - 2.0, 'too close: wider lens')
    elif c == 'too_far':
        set_('focal_mm', (p['focal_mm'] or 22.0) + 3.0, 'too far: longer lens')
    elif c == 'empty' and p['dof'] is None:
        set_('dof', 5.6, 'empty foreground: shallow depth of field for depth')
    if verdicts['verticals'] != 'ok' and not p['two_point']:
        p['two_point'] = True
        changes.append({'param': 'two_point', 'from': False, 'to': True, 'why': f'verticals {verdicts["verticals"]}: two-point perspective'})
    return p, changes


def to_render_settings(p, native_lighting=False):
    """Render settings (render_start `settings` pieces) from the parameter state: {post, lighting, camera, samples}.
    sun / sky / interior strength go into settings.lighting for when the renderer reads them; until then (native_lighting false)
    apply_findings has already put their effect into exposure / contrast."""
    post = {'exposure': round(p['exposure'], 3), 'contrast': round(p['contrast'], 3), 'denoise': bool(p['denoise'])}
    if p.get('white_balance_k'):
        post['white_balance_k'] = round(p['white_balance_k'])
    if p.get('bloom'):
        post['bloom'] = round(p['bloom'], 3)
    light = {}
    if native_lighting:
        light = {'sun_strength': round(p['sun_strength'], 3), 'sky_strength': round(p['sky_strength'], 3), 'interior_gain': round(p['interior_gain'], 3)}
    cam = {}
    for k in ('focal_mm', 'eye_height_mm', 'dof'):
        if p.get(k):
            cam[k] = p[k]
    if p.get('two_point'):
        cam['two_point'] = True
    return {'post': post, 'lighting': light, 'camera': cam, 'back_off_mm': p.get('back_off_mm') or 0.0, 'samples': int(p['samples'])}


def vision_model(base='http://localhost:11434'):
    """The installed vision model, best first."""
    with urllib.request.urlopen(base.rstrip('/') + '/api/tags', timeout=10) as r:
        names = [m['name'] for m in json.loads(r.read()).get('models', [])]
    for want in ('qwen3-vl:8b-instruct', 'qwen3-vl', 'qwen2.5vl', 'llava', 'minicpm-v', 'gemma3'):
        hit = next((n for n in names if n.startswith(want)), None)
        if hit:
            return hit
    raise RuntimeError('no vision model in Ollama (qwen3-vl or qwen2.5vl)')


def ask_model(path, base='http://localhost:11434', model=None, timeout=240):
    """The vision model's rubric answer for one picture (verdict words); raises when Ollama is down or the answer is unusable."""
    import command_ai as C
    from PIL import Image
    model = model or vision_model(base)
    im = Image.open(path).convert('RGB')
    k = 896 / max(im.size)
    if k < 1:
        im = im.resize((round(im.size[0] * k), round(im.size[1] * k)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=88)
    r = C.post(base.rstrip('/') + '/api/chat',
               {'model': model, 'stream': False, 'think': False, 'format': 'json', 'options': {'temperature': 0, 'seed': 7, 'num_predict': 500, 'num_ctx': 8192},
                'messages': [{'role': 'user', 'content': ASK, 'images': [base64.b64encode(buf.getvalue()).decode()]}]}, {}, timeout=timeout)
    return clean_verdicts(C.salvage(r['message']['content'])), model


def critique(req):
    """request {image, params?, round?, native_lighting?, use_model?} -> {verdicts, stats, score, model, overrides, source, next_params, changes}."""
    a = load_image(req['image'])
    s = stats(a)
    model, name, err = None, None, None
    if req.get('use_model', True):
        try:
            model, name = ask_model(req['image'], req.get('base_url') or 'http://localhost:11434', req.get('model'))
        except Exception as e:  # noqa: BLE001 - any failure falls back to the numbers, and says so
            err = f'{type(e).__name__}: {str(e)[:200]}'
    v, over = reconcile(model, s)
    params = req.get('params') or default_params()
    nxt, changes = apply_findings(params, v, s, int(req.get('round') or 1), bool(req.get('native_lighting')))
    return {'verdicts': v, 'stats': s, 'stats_score': stats_score(s), 'score': v['overall'], 'model': name, 'model_error': err, 'overrides': over,
            'source': 'model+statistics' if model else 'statistics', 'next_params': nxt, 'changes': changes, 'settings': to_render_settings(nxt, bool(req.get('native_lighting')))}


# ---------------------------------------------------------------------------------------------------------------------------
# 2. camera planner and walkthrough path (plan view maths in mm; rooms are outline polygons [[x, y], ...])
# ---------------------------------------------------------------------------------------------------------------------------
def pip(p, poly):
    inside = False
    for i in range(len(poly)):
        a, b = poly[i], poly[i - 1]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            inside = not inside
    return inside


def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def edge_dist(p, poly):
    return min(seg_dist(p, poly[i - 1], poly[i]) for i in range(len(poly)))


def centroid(poly):
    a = cx = cy = 0.0
    for i in range(len(poly)):
        x0, y0, x1, y1 = poly[i - 1][0], poly[i - 1][1], poly[i][0], poly[i][1]
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    if abs(a) < 1e-9:
        return [sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)]
    return [cx / (3 * a), cy / (3 * a)]


def pole(poly, step=100.0):
    """The point farthest from every wall (the room's open middle), by a grid search; also the clearance there."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    best, bd = centroid(poly), -1.0
    x = min(xs)
    while x <= max(xs):
        y = min(ys)
        while y <= max(ys):
            if pip((x, y), poly):
                d = edge_dist((x, y), poly)
                if d > bd:
                    best, bd = [x, y], d
            y += step
        x += step
    return best, bd


def ray_depth(p, ang, poly, far=30000.0):
    dx, dy = math.cos(ang), math.sin(ang)
    best = far
    for i in range(len(poly)):
        a, b = poly[i - 1], poly[i]
        ex, ey = b[0] - a[0], b[1] - a[1]
        den = dx * ey - dy * ex
        if abs(den) < 1e-12:
            continue
        t = ((a[0] - p[0]) * ey - (a[1] - p[1]) * ex) / den
        u = ((a[0] - p[0]) * dy - (a[1] - p[1]) * dx) / den
        if t > 1e-6 and -1e-9 <= u <= 1 + 1e-9:
            best = min(best, t)
    return best


def hfov_for(focal_mm):
    return math.degrees(2 * math.atan(18.0 / focal_mm))


def view_score(eye, aim, poly, windows, doors, focal):
    """Score one view: deep, windows in view, no wall right in front of the lens, no door in the face."""
    yaw = math.atan2(aim[1] - eye[1], aim[0] - eye[0])
    half = math.radians(hfov_for(focal)) / 2
    depths = [ray_depth(eye, yaw + half * (i / 10.0 - 1.0) * 1.0, poly) for i in range(21)]
    mean_d, min_d = sum(depths) / len(depths), min(depths)

    def seen(pt, slack=0.92):
        b = math.atan2(pt[1] - eye[1], pt[0] - eye[0]) - yaw
        b = (b + math.pi) % (2 * math.pi) - math.pi
        return abs(b) < half * slack
    wn = sum(1 for w in windows if seen(w))
    dn = sum(1 for d in doors if seen(d))
    near_door = any(math.hypot(d[0] - eye[0], d[1] - eye[1]) < 900 for d in doors)
    score = min(mean_d / 1000.0, 7.0) + 0.7 * min(min_d / 1000.0, 2.0) + (2.0 + 0.6 * min(wn, 3) if wn else 0.0) - 1.2 * dn - (2.0 if near_door else 0.0)
    return score, {'mean_depth_mm': round(mean_d), 'min_depth_mm': round(min_d), 'windows_in_view': wn, 'doors_in_view': dn, 'yaw_deg': round(math.degrees(yaw), 1)}


def corner_eyes(poly, clearance=420.0, inset=600.0):
    """Eye candidates: each convex corner pulled in along its bisector, kept `clearance` from every wall."""
    c = centroid(poly)
    out = []
    n = len(poly)
    for i in range(n):
        v, a, b = poly[i], poly[i - 1], poly[(i + 1) % n]
        ua = [(a[0] - v[0]), (a[1] - v[1])]
        ub = [(b[0] - v[0]), (b[1] - v[1])]
        la, lb = math.hypot(*ua) or 1.0, math.hypot(*ub) or 1.0
        bis = [ua[0] / la + ub[0] / lb, ua[1] / la + ub[1] / lb]
        lb2 = math.hypot(*bis)
        if lb2 < 1e-6:
            continue
        bis = [bis[0] / lb2, bis[1] / lb2]
        for d in (inset, inset * 1.6, inset * 2.4):
            e = [v[0] + bis[0] * d, v[1] + bis[1] * d]
            if pip(e, poly) and edge_dist(e, poly) >= clearance:
                out.append(e)
                break
    return out or [c]


# -- furniture-aware hero view -----------------------------------------------------------------------------------------------
# A composed interior photograph: stand near a corner, look across the room (not at the nearest wall), wide lens, eye ~1.3 m, verticals
# straight (two-point: the camera is level and the frame is shifted), the hero piece whole in frame, floor + two walls + ceiling in view,
# nothing closer than 0.6 m in the middle of the frame and never inside or against furniture. room['furniture'] = [{name, min [x,y,z], max [x,y,z]} mm].
HERO_RX = {
    'living': r'sofa|couch|tv|television|coffee|lounge', 'drawing': r'sofa|couch|tv|coffee|lounge',
    'bed': r'\bbed\b|bed_|bedstead|headboard|mattress', 'master': r'\bbed\b|bed_|headboard',
    'dining': r'dining[ _]?table|dining', 'kitchen': r'kitchen|base[ _]cabinet|counter|hob|sink|island',
}
HERO_PRIMARY = {'living': r'sofa|couch', 'drawing': r'sofa|couch', 'dining': r'table'}
MIN_FIRST_HIT = 600.0  # mm: the nearest surface in the middle of the frame
EYE_H = 1300.0
SIDE_REACH = 9000.0


def _rx(room):
    key = (str(room.get('type') or '') + ' ' + str(room.get('name') or '')).lower()
    for k, v in HERO_RX.items():
        if k in key:
            return _re.compile(v, _re.I)
    return None


def _boxes(room):
    out = []
    for f in room.get('furniture') or []:
        lo, hi = f['min'], f['max']
        if hi[0] - lo[0] < 60 or hi[1] - lo[1] < 60 or hi[2] - lo[2] < 150:  # (a rug is not an obstacle)
            continue
        out.append({'name': str(f.get('name') or ''), 'lo': [float(v) for v in lo], 'hi': [float(v) for v in hi]})
    return out


def _ray_box(o, d, b):
    """Distance along ray (o, d) in plan to the rectangle b (slab test), or None."""
    t0, t1 = 0.0, 1e18
    for k in (0, 1):
        if abs(d[k]) < 1e-12:
            if o[k] < b['lo'][k] or o[k] > b['hi'][k]:
                return None
            continue
        a, c = (b['lo'][k] - o[k]) / d[k], (b['hi'][k] - o[k]) / d[k]
        if a > c:
            a, c = c, a
        t0, t1 = max(t0, a), min(t1, c)
        if t0 > t1:
            return None
    return t0 if t0 > 1e-6 else None


def _first_hit(o, ang, poly, blockers):
    d = (math.cos(ang), math.sin(ang))
    best = ray_depth(o, ang, poly)
    wall = best
    for b in blockers:
        t = _ray_box(o, d, b)
        if t is not None and t < best:
            best = t
    return best, wall


def _project(eye, yaw, pitch, hfov, vfov, pt):
    """pt (x, y, z) mm -> (x_n, y_n) in -1..1 for a two-point camera (level, frame shifted by pitch), or None behind the lens."""
    rx, ry, rz = pt[0] - eye[0], pt[1] - eye[1], pt[2] - eye[2]
    fx, fy = math.cos(yaw), math.sin(yaw)
    fwd = rx * fx + ry * fy
    if fwd < 80:
        return None
    right = rx * fy - ry * fx
    return (right / fwd / math.tan(hfov / 2), (rz / fwd - math.tan(pitch)) / math.tan(vfov / 2))


def _corners(b):
    """The points that must be in frame: the top face of the piece (its feet may leave the frame at the near edge, as in a photograph)."""
    return [(x, y, b['hi'][2]) for x in (b['lo'][0], b['hi'][0]) for y in (b['lo'][1], b['hi'][1])]


def hero_d(e, b):
    dx = max(b['lo'][0] - e[0], 0.0, e[0] - b['hi'][0])
    dy = max(b['lo'][1] - e[1], 0.0, e[1] - b['hi'][1])
    return math.hypot(dx, dy)


def plan_hero(room, aspect=16 / 9, floor_z=0.0, ceil_h=3000.0):
    """The best camera for a room: {eye, target, focal_mm, hfov, vfov, pitch_deg, yaw_deg, score, notes}. None when nothing fits."""
    poly = [list(map(float, p[:2])) for p in room['outline']]
    boxes = _boxes(room)
    rx = _rx(room)
    hero = [b for b in boxes if rx and rx.search(b['name']) and (b['hi'][2] - b['lo'][2]) > 250] or [b for b in boxes if (b['hi'][0] - b['lo'][0]) * (b['hi'][1] - b['lo'][1]) > 400000 and (b['hi'][2] - b['lo'][2]) > 400]
    tall = [b for b in boxes if b['hi'][2] - floor_z > EYE_H - 100]
    prim_rx = _re.compile(HERO_PRIMARY.get(next((k for k in HERO_PRIMARY if k in (str(room.get('type') or '') + ' ' + str(room.get('name') or '')).lower()), ''), r'.'), _re.I)
    prim = [bool(prim_rx.search(b['name'])) for b in hero] or [True]
    if not any(prim):
        prim = [True] * len(hero)
    doors = [list(map(float, d[:2])) for d in room.get('doors') or []]
    wins = [list(map(float, w[:2])) for w in room.get('windows') or []]
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    cen = centroid(poly) if pip(centroid(poly), poly) else pole(poly)[0]
    span = min(max(xs) - min(xs), max(ys) - min(ys))
    hc = None
    if hero:
        hc = [sum((b['lo'][0] + b['hi'][0]) / 2 for b in hero) / len(hero), sum((b['lo'][1] + b['hi'][1]) / 2 for b in hero) / len(hero)]
    step = 150.0
    cands = []
    x = min(xs) + 200
    while x <= max(xs) - 200:
        y = min(ys) + 200
        while y <= max(ys) - 200:
            e = (x, y)
            if pip(e, poly) and edge_dist(e, poly) >= 200 and not any(b['lo'][0] - 350 <= x <= b['hi'][0] + 350 and b['lo'][1] - 350 <= y <= b['hi'][1] + 350 and b['lo'][2] < EYE_H + 200 for b in boxes):
                cands.append(e)
            y += step
        x += step
    pool = []
    for e in cands:
        # a corner view: close to two walls that meet (the nearest wall edge and the farthest-away direction), so the room opens in front
        dists = sorted(seg_dist(e, poly[i - 1], poly[i]) for i in range(len(poly)))
        corner_pen = max(0.0, dists[1] - 1500.0) / 1000.0  # far from the second-nearest wall: not a corner
        for fm in ((16.0, 18.0, 20.0) if span < 4600 else (18.0, 20.0, 24.0)):
            hf = 2 * math.atan(18.0 / fm)
            vf = 2 * math.atan(math.tan(hf / 2) / aspect)
            aim_pt = hc or cen
            base_deg = math.degrees(math.atan2(aim_pt[1] - e[1], aim_pt[0] - e[0]))
            for off in range(-72, 73, 6):  # looking toward the hero (or the room's middle), not at the nearest wall
                yd = (base_deg + off) % 360.0
                yaw = math.radians(yd)
                # nothing closer than MIN_FIRST_HIT in the middle 70 % of the frame; side walls at the edges
                mids, depths = [], []
                bad = False
                for i in range(15):
                    a = yaw + hf / 2 * (i / 7.0 - 1.0)
                    h, w = _first_hit(e, a, poly, tall)
                    depths.append((h, w))
                    if (3 <= i <= 11 and h < MIN_FIRST_HIT) or (h < w - 1.0 and h < 1100.0):  # a piece of furniture right in front of the lens
                        bad = True
                        break
                if bad:
                    continue
                walls = [d[1] for d in depths]
                if min(walls[0], walls[-1]) < 200:
                    continue
                mean_w = sum(walls) / len(walls)
                if mean_w < 2500:
                    continue
                # both side walls in view: the leftmost and rightmost rays hit walls within reach and not the same wall plane
                side = 0.0
                if walls[0] < SIDE_REACH and walls[-1] < SIDE_REACH:
                    side = 1.0
                far = max(walls)
                # pitch (two-point): floor at the nearest hero base ... ceiling at the median far wall
                near = max(min(d[0] for d in depths[3:12]), 900.0)
                top = math.atan2(floor_z + ceil_h - (floor_z + EYE_H), min(mean_w, 6000.0))
                bot = -math.atan2(EYE_H, min(max(near, 1800.0), 3500.0))
                pitch = max(math.radians(-12), min(math.radians(10), (top + bot) / 2))
                # hero whole in frame
                ins = []
                for b in hero:
                    pr = [_project((e[0], e[1], floor_z + EYE_H), yaw, pitch, hf, vf, c) for c in _corners(b)]
                    ins.append(-0.5 if any(q is None for q in pr) else sum(1 for q in pr if abs(q[0]) <= 0.94 and abs(q[1]) <= 0.94) / 4.0)
                # the primary piece (the sofa, the bed, the table) whole; the others (the TV unit, a coffee table) count in the average
                hs = (0.25 * sum(ins) / len(ins) + 0.75 * min(v for v, pr_ in zip(ins, prim) if pr_)) if hero else 0.6
                if hero and min(hero_d(e, b) for b, pr_ in zip(hero, prim) if pr_) < 1100:
                    hs -= 0.6  # right against the hero piece
                # the hero box near the middle of the frame, large enough
                cover = 0.0
                if hero:
                    pr = [_project((e[0], e[1], floor_z + EYE_H), yaw, pitch, hf, vf, c) for b in hero for c in _corners(b)]
                    pr = [q for q in pr if q]
                    if pr:
                        wd = max(q[0] for q in pr) - min(q[0] for q in pr)
                        cover = min(wd / 1.2, 1.0)
                # windows and doors
                def seen(pt, slack=0.9):
                    bb = math.atan2(pt[1] - e[1], pt[0] - e[0]) - yaw
                    bb = (bb + math.pi) % (2 * math.pi) - math.pi
                    return abs(bb) < hf / 2 * slack
                wn = sum(1 for w in wins if seen(w) and math.hypot(w[0] - e[0], w[1] - e[1]) > 700)
                dn = sum(1 for d in doors if seen(d))
                near_door = any(math.hypot(d[0] - e[0], d[1] - e[1]) < 1100 for d in doors)
                toward = 0.0
                if hc:
                    bb = math.atan2(hc[1] - e[1], hc[0] - e[0]) - yaw
                    bb = (bb + math.pi) % (2 * math.pi) - math.pi
                    toward = max(0.0, 1.0 - abs(bb) / (hf / 2))
                    dh = math.hypot(hc[0] - e[0], hc[1] - e[1])
                else:
                    dh = mean_w
                sc = (3.0 * hs + 1.0 * cover + 1.6 * side + 0.8 * min(mean_w / 5000.0, 1.4) + 1.2 * toward + (0.5 + 0.5 * min(wn, 2) if wn else 0.0)
                      - 0.5 * dn - (1.5 if near_door else 0.0) - 0.9 * corner_pen - (0.6 if fm == 24.0 else 0.0) - (0.25 if fm <= 18.0 and span > 4200 else 0.0) - (0.35 if fm == 16.0 else 0.0)
                      - (1.2 if dh < 1600 else 0.0))
                pool.append((sc, e, yaw, pitch, fm, hf, vf, {'hero_in_frame': round(hs, 2), 'side_walls': side, 'windows_in_view': wn, 'doors_in_view': dn, 'mean_wall_mm': round(mean_w)}))
                if len(pool) > 4000:
                    pool.sort(key=lambda t: -t[0])
                    del pool[1500:]
    if not pool:
        return None
    pool.sort(key=lambda t: -t[0])

    def pack(t):
        sc, e, yaw, pitch, fm, hf, vf, info = t
        L = 1000.0
        return {'eye': [round(e[0]), round(e[1]), round(floor_z + EYE_H)], 'target': [round(e[0] + L * math.cos(yaw)), round(e[1] + L * math.sin(yaw)), round(floor_z + EYE_H + L * math.tan(pitch))],
                'focal_mm': fm, 'hfov': round(math.degrees(hf), 1), 'vfov': round(math.degrees(vf), 1), 'pitch_deg': round(math.degrees(pitch), 1),
                'yaw_deg': round(math.degrees(yaw) % 360.0, 1), 'two_point': True, 'score': round(sc, 2), **info}
    picked = []
    for t in pool:  # distinct views: another eye 0.5 m away or another direction 20 degrees off
        if all(math.hypot(t[1][0] - q[1][0], t[1][1] - q[1][1]) > 500 or abs((math.degrees(t[2] - q[2]) + 180) % 360 - 180) > 20 for q in picked):
            picked.append(t)
        if len(picked) >= 30:
            break
    out = pack(picked[0])
    out['candidates'] = [pack(t) for t in picked]  # the renderer ray-tests these against the real geometry and takes the first that passes
    out['hero_boxes'] = [{'lo': b['lo'], 'hi': b['hi']} for b, pr_ in zip(hero, prim) if pr_]
    return out



def plan_room_cameras(room):
    """room {id, name, type, outline, z (floor, mm), doors: [[x, y]], windows: [[x, y]]} ->
    {id, name, hero, corner, pano, notes}: hero / corner = {eye [x,y,z], target [x,y,z], focal_mm, hfov, two_point, name, score, ...}."""
    poly = [list(map(float, p[:2])) for p in room['outline']]
    z = float(room.get('z') or 0.0)
    doors = [list(map(float, d[:2])) for d in room.get('doors') or []]
    wins = [list(map(float, w[:2])) for w in room.get('windows') or []]
    cen = centroid(poly) if pip(centroid(poly), poly) else pole(poly)[0]
    mid, clear = pole(poly)
    hero_view = plan_hero(room, floor_z=z) if room.get('furniture') is not None else None
    eyes = corner_eyes(poly)
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    span = min(max(xs) - min(xs), max(ys) - min(ys))
    focal = 18.0 if span < 3200 else 20.0 if span < 4300 else 22.0 if span < 6000 else 24.0
    wmean = [sum(w[0] for w in wins) / len(wins), sum(w[1] for w in wins) / len(wins)] if wins else None
    best = []
    for e in eyes:
        aims = [cen, mid] + ([wmean] if wmean else []) + [[(cen[0] * 2 + w[0]) / 3, (cen[1] * 2 + w[1]) / 3] for w in wins[:3]]
        for aim in aims:
            sc, info = view_score(e, aim, poly, wins, doors, focal)
            best.append((sc, e, aim, info))
    best.sort(key=lambda t: -t[0])

    def cam(t, name, h):
        sc, e, aim, info = t
        dz = 0.0  # two-point: level view, verticals stay vertical
        return {'name': name, 'eye': [round(e[0]), round(e[1]), round(z + h)], 'target': [round(aim[0]), round(aim[1]), round(z + h + dz)], 'focal_mm': focal,
                'hfov': round(hfov_for(focal), 1), 'two_point': True, 'score': round(sc, 2), **info}
    label = room.get('name') or room.get('type') or room.get('id')
    hero = cam(best[0], f'AI {label} hero', 1300.0)
    if hero_view:  # furniture-aware: the hero piece whole, nothing in the lens, verticals straight
        hero = {'name': f'AI {label} hero', **hero_view}
    second = next((t for t in best[1:] if abs((t[3]['yaw_deg'] - best[0][3]['yaw_deg'] + 180) % 360 - 180) >= 70 and math.hypot(t[1][0] - best[0][1][0], t[1][1] - best[0][1][1]) > 800), None)
    corner = cam(second, f'AI {label} corner', 1350.0) if second else None
    notes = [] if wins else ['no window found: the hero view is the deepest corner view']
    return {'id': room.get('id'), 'name': label, 'hero': hero, 'corner': corner,
            'pano': {'name': f'AI {label} pano', 'eye': [round(mid[0]), round(mid[1]), round(z + 1400.0)], 'clearance_mm': round(clear)}, 'notes': notes}


def assign(rooms, pts, key, reach=700.0, floor_to_ceiling=3200.0):
    """Give each room the doors / windows (points [x, y, z?]) that sit on its walls (within `reach` mm of the outline, on its storey)."""
    for r in rooms:
        poly = [list(map(float, p[:2])) for p in r['outline']]
        z = float(r.get('z') or 0.0)
        mine = []
        for q in pts or []:
            if len(q) > 2 and not (z - 300 <= float(q[2]) <= z + floor_to_ceiling):
                continue
            if edge_dist(q[:2], poly) <= reach:
                mine.append([float(q[0]), float(q[1])])
        r[key] = (r.get(key) or []) + mine
    return rooms


def plan_cameras(req):
    """request {rooms: [{id, name, outline, z, doors?, windows?}], doors?: [[x, y, z?]], windows?: [[x, y, z?]], route?: {points, doors}, ...walk args}."""
    rs = [dict(r) for r in req['rooms'] if len(r.get('outline') or []) >= 3]
    assign(rs, req.get('doors'), 'doors')
    assign(rs, req.get('windows'), 'windows')
    out = {'rooms': [plan_room_cameras(r) for r in rs]}
    if req.get('route'):
        z0 = min(float(r.get('z') or 0.0) for r in rs) if rs else 0.0
        walk_rooms = [r for r in rs if abs(float(r.get('z') or 0.0) - z0) < 1.0]  # the route is on the lowest storey
        out['walk'] = plan_walk(walk_rooms, req['route'], **{k: req[k] for k in ('speed_mm_s', 'fps', 'eye_mm', 'key_mm') if k in req})
    return out


# -- walkthrough ----------------------------------------------------------------------------------------------------------
DOOR_HALF = 450.0      # half a door leaf: the corridor the path may use through a wall
CLEAR = 280.0          # the camera stays this far from every wall inside a room


def door_frames(rooms, doors):
    """For each door point: the wall edge nearest it -> (point, tangent, normal) so the path can cross it square on."""
    out = []
    edges = [(poly[i - 1], poly[i]) for poly in (r['_poly'] for r in rooms) for i in range(len(poly))]
    for d in doors:
        a, b = min(edges, key=lambda e: seg_dist(d, e[0], e[1]))
        t = [b[0] - a[0], b[1] - a[1]]
        l = math.hypot(*t) or 1.0
        t = [t[0] / l, t[1] / l]
        out.append({'p': d, 't': t, 'n': [-t[1], t[0]]})
    return out


def valid_point(p, rooms, frames, clear=CLEAR):
    for r in rooms:
        if pip(p, r['_poly']) and edge_dist(p, r['_poly']) >= clear:
            return True
    for f in frames:  # in a doorway: between the leaf sides, within a wall's thickness of the door line
        dx, dy = p[0] - f['p'][0], p[1] - f['p'][1]
        if abs(dx * f['n'][0] + dy * f['n'][1]) <= 700 and abs(dx * f['t'][0] + dy * f['t'][1]) <= DOOR_HALF - 120:
            return True
    return False


def seg_ok(a, b, rooms, frames, step=60.0):
    n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / step))
    return all(valid_point([a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n], rooms, frames) for i in range(n + 1))


def reroute(a, b, rooms, frames):
    """a -> b around a corner: shortest path over the room corners pulled inward (visibility graph), or None."""
    nodes = [a, b]
    for r in rooms:
        poly = r['_poly']
        c = centroid(poly)
        for v in poly:
            d = math.hypot(c[0] - v[0], c[1] - v[1]) or 1.0
            for off in (CLEAR + 80, CLEAR + 350):
                q = [v[0] + (c[0] - v[0]) / d * off, v[1] + (c[1] - v[1]) / d * off]
                if valid_point(q, rooms, frames):
                    nodes.append(q)
                    break
    dist = {0: 0.0}
    prev = {}
    pq = [(0.0, 0)]
    while pq:
        dd, i = heapq.heappop(pq)
        if i == 1:
            break
        if dd > dist.get(i, 1e18):
            continue
        for j in range(len(nodes)):
            if j != i and seg_ok(nodes[i], nodes[j], rooms, frames):
                nd = dd + math.hypot(nodes[i][0] - nodes[j][0], nodes[i][1] - nodes[j][1])
                if nd < dist.get(j, 1e18):
                    dist[j], prev[j] = nd, i
                    heapq.heappush(pq, (nd, j))
    if 1 not in prev:
        return None
    seq, k = [1], 1
    while k in prev:
        k = prev[k]
        seq.append(k)
    return [nodes[i] for i in reversed(seq)]


def chaikin(pts, times):
    for _ in range(times):
        n = [pts[0]]
        for p, q in zip(pts, pts[1:]):
            n += [[p[0] * .75 + q[0] * .25, p[1] * .75 + q[1] * .25], [p[0] * .25 + q[0] * .75, p[1] * .25 + q[1] * .75]]
        n.append(pts[-1])
        pts = n
    return pts


def resample(pts, step):
    """Points every `step` mm along the polyline (the last point kept)."""
    out = [pts[0]]
    acc = 0.0
    for p, q in zip(pts, pts[1:]):
        seg = math.hypot(q[0] - p[0], q[1] - p[1])
        while acc + step <= seg + 1e-9:
            acc += step
            t = acc / seg
            out.append([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t])
        acc -= seg
    if math.hypot(out[-1][0] - pts[-1][0], out[-1][1] - pts[-1][1]) > step * 0.3:
        out.append(list(pts[-1]))
    return out


def path_length(pts):
    return sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(pts, pts[1:]))


def catmull(pts, per=24):
    """Exactly the curve RenderStudio.catmull makes through saved scenes (so the keyframes can be checked before they are used)."""
    if len(pts) < 3:
        return list(pts)
    out = []
    p = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(p) - 2):
        for s in range(per):
            t = s / per
            out.append([0.5 * ((2 * p[i][k]) + (-p[i - 1][k] + p[i + 1][k]) * t + (2 * p[i - 1][k] - 5 * p[i][k] + 4 * p[i + 1][k] - p[i + 2][k]) * t * t +
                              (-p[i - 1][k] + 3 * p[i][k] - 3 * p[i + 1][k] + p[i + 2][k]) * t ** 3) for k in range(len(p[i]))])
    out.append(list(pts[-1]))
    return out


def plan_walk(rooms_in, route, speed_mm_s=1100.0, fps=24, eye_mm=1500.0, key_mm=900.0):
    """rooms_in: [{id, outline, z}], route {points: [[x, y, z?], ...] (room centres and door points in order), doors: [indexes into points]} ->
    {points (dense, 100 mm), length_m, duration_s, keyframes [{eye, target}], checks {...}}. The path crosses every door square on, never
    leaves the rooms (kept CLEAR from the walls), is smoothed as much as the walls allow, and is walked at a constant speed."""
    rooms = [{**r, '_poly': [list(map(float, p[:2])) for p in r['outline']]} for r in rooms_in if len(r.get('outline') or []) >= 3]
    pts = [[float(p[0]), float(p[1])] for p in route['points']]
    doors = [pts[i] for i in route.get('doors', []) if i < len(pts)]
    frames = door_frames(rooms, doors)
    fr_of = {i: f for i, f in zip(route.get('doors', []), frames)}
    # square approach through each door: before-point, door, after-point (sides chosen by travel direction)
    seq = []
    for i, p in enumerate(pts):
        f = fr_of.get(i)
        if f and 0 < i < len(pts) - 1:
            travel = [pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]]
            s = 1.0 if travel[0] * f['n'][0] + travel[1] * f['n'][1] >= 0 else -1.0
            seq += [[p[0] - f['n'][0] * 500 * s, p[1] - f['n'][1] * 500 * s], list(p), [p[0] + f['n'][0] * 500 * s, p[1] + f['n'][1] * 500 * s]]
        else:
            seq.append(list(p))
    notes = []
    full = [seq[0]]
    for a, b in zip(seq, seq[1:]):
        if seg_ok(a, b, rooms, frames):
            full.append(b)
        else:
            alt = reroute(a, b, rooms, frames)
            if alt:
                full += alt[1:]
                notes.append(f'rerouted around a corner near {round(a[0])},{round(a[1])}')
            else:
                full.append(b)
                notes.append(f'no clear way from {round(a[0])},{round(a[1])} to {round(b[0])},{round(b[1])}')
    chosen, smooth_used = full, 0
    for times in (3, 2, 1):
        sm = chaikin(full, times)
        if all(seg_ok(p, q, rooms, frames, 40.0) for p, q in zip(sm, sm[1:])):
            chosen, smooth_used = sm, times
            break
    dense = resample(chosen, 100.0)
    length = path_length(dense)
    dur = length / speed_mm_s
    # keyframes for the scene-driven video: eye on the path, target looking ahead along it with a turn rate limit
    def keyframes(step):
        ks = resample(dense, step)
        eyes = [[p[0], p[1], eye_mm] for p in ks]
        yaw_prev = None
        out = []
        dt = step / speed_mm_s
        for i, e in enumerate(eyes):
            j = i + 1
            while j < len(eyes) - 1 and math.hypot(eyes[j][0] - e[0], eyes[j][1] - e[1]) < 2200:
                j += 1
            if j == i:
                j = i
            want = math.atan2(eyes[min(j, len(eyes) - 1)][1] - e[1], eyes[min(j, len(eyes) - 1)][0] - e[0]) if j > i else (yaw_prev if yaw_prev is not None else 0.0)
            if yaw_prev is None:
                yaw = want
            else:
                dy = (want - yaw_prev + math.pi) % (2 * math.pi) - math.pi
                lim = math.radians(30.0) * dt
                yaw = yaw_prev + max(-lim, min(lim, dy * 0.5))
            yaw_prev = yaw
            out.append({'eye': [round(e[0]), round(e[1]), round(e[2])], 'target': [round(e[0] + math.cos(yaw) * 2500), round(e[1] + math.sin(yaw) * 2500), round(e[2] - 130)]})
        return out
    key = keyframes(key_mm)
    for step in (key_mm, key_mm * 0.7, key_mm * 0.5, key_mm * 0.35):  # denser keyframes until the Catmull curve through them stays clear of the walls
        key = keyframes(step)
        curve = catmull([k['eye'][:2] for k in key])
        if all(seg_ok(p, q, rooms, frames, 40.0) for p, q in zip(curve, curve[1:])):
            break
    else:
        notes.append('the keyframe curve touches a wall within clearance even at the densest spacing')
    curve = catmull([k['eye'][:2] for k in key])
    return {'points': [[round(p[0]), round(p[1])] for p in dense], 'length_m': round(length / 1000.0, 2), 'duration_s': round(dur, 1), 'speed_mm_s': speed_mm_s,
            'keyframes': key, 'smoothing': smooth_used, 'eye_mm': eye_mm, 'notes': notes,
            'checks': {'collision_free': all(valid_point(p, rooms, frames, CLEAR - 60) for p in dense),
                       'keyframes_collision_free': all(seg_ok(p, q, rooms, frames, 40.0) for p, q in zip(curve, curve[1:]))}}


def walk_frames(plan, fps=24):
    """Per-frame eye positions at a constant speed (a half second ease in and out): [[x, y], ...]. Used by the tests."""
    dense = plan['points']
    sp = plan['speed_mm_s']
    total = path_length(dense)
    n = max(2, int(round(total / sp * fps)))
    ease = fps * 0.5
    # distance covered by frame i: constant speed with a smooth start and stop
    def dist(i):
        t = i / (n - 1.0)
        return total * t
    out = []
    cum = [0.0]
    for p, q in zip(dense, dense[1:]):
        cum.append(cum[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    j = 1
    for i in range(n):
        s = dist(i)
        while j < len(cum) - 1 and cum[j] < s:
            j += 1
        t = (s - cum[j - 1]) / max(cum[j] - cum[j - 1], 1e-9)
        out.append([dense[j - 1][0] + (dense[j][0] - dense[j - 1][0]) * t, dense[j - 1][1] + (dense[j][1] - dense[j - 1][1]) * t])
    return out, ease


# ---------------------------------------------------------------------------------------------------------------------------
# 3. the geometry gate: SSIM of Canny-style edge maps
# ---------------------------------------------------------------------------------------------------------------------------
def edge_map(a, long_side=1024):
    """Binary edge map (h, w) from an rgb float array: blur, Sobel, thin by non-maximum suppression, hysteresis. The picture is
    shrunk to `long_side` first so a render and its 4x enlargement are compared on the same grid."""
    import numpy as np
    from PIL import Image
    h, w = a.shape[:2]
    if max(h, w) != long_side:
        k = long_side / max(h, w)
        a = np.asarray(Image.fromarray((a * 255).astype('uint8')).resize((max(8, round(w * k)), max(8, round(h * k))), Image.LANCZOS), dtype=np.float32) / 255.0
    y = box_blur(box_blur(luma(a), 1), 1)
    gy, gx = np.gradient(y)
    mag = np.hypot(gx, gy)
    ang = (np.degrees(np.arctan2(gy, gx)) + 180) % 180
    q = np.zeros(mag.shape, dtype=np.int8)
    q[(ang >= 22.5) & (ang < 67.5)] = 1
    q[(ang >= 67.5) & (ang < 112.5)] = 2
    q[(ang >= 112.5) & (ang < 157.5)] = 3
    p = np.pad(mag, 1)
    n0, n1 = p[1:-1, 2:], p[1:-1, :-2]
    n2, n3 = p[2:, 1:-1], p[:-2, 1:-1]
    d1a, d1b = p[2:, 2:], p[:-2, :-2]
    d2a, d2b = p[2:, :-2], p[:-2, 2:]
    keep = ((q == 0) & (mag >= n0) & (mag >= n1)) | ((q == 1) & (mag >= d1a) & (mag >= d1b)) | ((q == 2) & (mag >= n2) & (mag >= n3)) | ((q == 3) & (mag >= d2a) & (mag >= d2b))
    thin = np.where(keep, mag, 0)
    hi = max(float(np.percentile(mag, 92)), 0.03)
    strong, weak = thin > hi, thin > hi * 0.4
    try:
        from scipy import ndimage
        lab, n = ndimage.label(weak, structure=np.ones((3, 3)))
        ok = np.zeros(n + 1, dtype=bool)
        ok[np.unique(lab[strong])] = True
        ok[0] = False
        return ok[lab]
    except ImportError:
        e = strong.copy()
        for _ in range(6):
            pe = np.pad(e, 1)
            grow = pe[:-2, 1:-1] | pe[2:, 1:-1] | pe[1:-1, :-2] | pe[1:-1, 2:]
            e = e | (grow & weak)
        return e


def ssim(a, b, r=3):
    """Mean structural similarity of two equal-size float maps (box window)."""
    import numpy as np
    c1, c2 = 0.01 ** 2, 0.03 ** 2
    ma, mb = box_blur(a, r), box_blur(b, r)
    va, vb = box_blur(a * a, r) - ma * ma, box_blur(b * b, r) - mb * mb
    cov = box_blur(a * b, r) - ma * mb
    s = ((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2))
    return float(np.mean(s))


def edge_gate(src, dst, min_ssim=0.55, min_recall=0.80, min_precision=0.80, tol=3):
    """Did `dst` keep the geometry of `src`? Both are paths or float arrays. Edge maps of both (same grid) are compared:
    ssim of the edge maps softened by `tol` px, and the share of the render's edges still found within `tol` px in the result.
    {'passed', 'ssim', 'recall', 'precision', 'reasons'}"""
    import numpy as np
    a = load_image(src, 0) if isinstance(src, str) else src
    b = load_image(dst, 0) if isinstance(dst, str) else dst
    ea, eb = edge_map(a), edge_map(b)
    fa, fb = ea.astype(np.float32), eb.astype(np.float32)
    def blocks(m, k=8):  # edge density per 8x8 block: the picture's edge layout
        h, w = (m.shape[0] // k) * k, (m.shape[1] // k) * k
        return m[:h, :w].reshape(h // k, k, w // k, k).mean((1, 3)) * 4
    s = ssim(np.clip(blocks(fa), 0, 1), np.clip(blocks(fb), 0, 1), 2)
    na = np.clip(box_blur(fa, tol) * 20, 0, 1) > 0.5  # a map thickened by tol px
    nb = np.clip(box_blur(fb, tol) * 20, 0, 1) > 0.5
    recall = float((ea & nb).sum() / max(ea.sum(), 1))
    precision = float((eb & na).sum() / max(eb.sum(), 1))
    reasons = []
    if s < min_ssim:
        reasons.append(f'edge ssim {s:.2f} is below {min_ssim}')
    if precision < min_precision:
        reasons.append(f'{1 - precision:.0%} of the new picture is edges the render did not have (allowed {1 - min_precision:.0%})')
    if recall < min_recall:
        reasons.append(f'only {recall:.0%} of the render\'s edges are still there (needs {min_recall:.0%})')
    return {'passed': not reasons, 'ssim': round(s, 3), 'recall': round(recall, 3), 'precision': round(precision, 3), 'reasons': reasons}


# ---------------------------------------------------------------------------------------------------------------------------
# 4. enhancers (adapters: each says "not available" and what it needs, never half-runs)
# ---------------------------------------------------------------------------------------------------------------------------
ESRGAN = os.path.join(os.environ.get('ARCHITECT_AI_FURNIMAKER', r'A:\SKETCHUP\FurniMaker'), 'upscale', 'weights', 'RealESRGAN_x4plus.pth')
KEEP_GEOMETRY = ('Edit this interior render for photographic realism only: cleaner materials, natural light and soft shadow, no noise. '
                 'Keep every wall, window, door, ceiling line, furniture item, its position, shape, size, proportion and the camera view EXACTLY as in the picture. '
                 'Do not add, remove, move or restyle anything.')


def openai_key():
    """The OpenAI key if one is configured (AI connections file or OPENAI_API_KEY): returned to the caller, never printed or logged."""
    import command_ai as C
    try:
        p = C.provider_settings({'kind': 'openai'})
        return p.get('key'), p
    except ValueError:
        return None, None


def esrgan_enhance(src, dst, scale=2.0, blend=0.75, tile=192, pad=16):
    """Tiled Real-ESRGAN x4 (weights on disk), then resized to `scale` times the source and blended with a plain Lanczos enlargement
    (`blend` of the network) so it invents less. {'ok', 'size', 'device', 'seconds'}."""
    import time
    import numpy as np
    import torch
    from PIL import Image
    if not os.path.isfile(ESRGAN):
        return {'ok': False, 'error': 'not available: needs owner approval for the Real-ESRGAN x4plus weights'}
    spec = importlib.util.spec_from_file_location('arch_upscale', os.path.join(HERE, '..', 'furnimaker', 'upscale.py'))
    up = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(up)
    t0 = time.time()
    im = Image.open(src).convert('RGB')
    w, h = im.size
    state = torch.load(ESRGAN, map_location='cpu', weights_only=True)
    net = up.network()
    net.load_state_dict(state.get('params_ema') or state.get('params') or state, strict=True)
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    net.eval().to(dev)
    half = dev == 'cuda'
    if half:
        net.half()
    x = torch.from_numpy(np.asarray(im, dtype=np.float32) / 255).permute(2, 0, 1).unsqueeze(0)
    out = torch.zeros(1, 3, h * 4, w * 4)
    with torch.no_grad():
        for ty in range(0, h, tile):
            for tx in range(0, w, tile):
                y0, y1, x0, x1 = max(ty - pad, 0), min(ty + tile + pad, h), max(tx - pad, 0), min(tx + tile + pad, w)
                t = x[:, :, y0:y1, x0:x1].to(dev)
                r = net(t.half() if half else t).float().clamp(0, 1).cpu()
                oy, ox = (ty - y0) * 4, (tx - x0) * 4
                hh, ww = min(tile, h - ty) * 4, min(tile, w - tx) * 4
                out[:, :, ty * 4:ty * 4 + hh, tx * 4:tx * 4 + ww] = r[:, :, oy:oy + hh, ox:ox + ww]
    big = Image.fromarray((out[0].permute(1, 2, 0).numpy() * 255).round().astype('uint8'))
    tw, th = round(w * scale), round(h * scale)
    big = big.resize((tw, th), Image.LANCZOS)
    plain = im.resize((tw, th), Image.LANCZOS)
    mix = Image.blend(plain, big, blend)
    mix.save(dst)
    return {'ok': True, 'size': [tw, th], 'device': dev, 'seconds': round(time.time() - t0, 1), 'network_share': blend}


def multipart(fields, files):
    b = '----architectai' + os.urandom(8).hex()
    body = b''
    for k, v in fields.items():
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for k, (name, data, ctype) in files.items():
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{name}"\r\nContent-Type: {ctype}\r\n\r\n'.encode() + data + b'\r\n'
    return body + f'--{b}--\r\n'.encode(), f'multipart/form-data; boundary={b}'


def gpt_enhance(src, dst, prompt=KEEP_GEOMETRY):
    """OpenAI image edit of the render picture only (nothing else is sent). Needs a configured key; otherwise 'not available'."""
    from PIL import Image
    key, p = openai_key()
    if not key:
        return {'ok': False, 'error': caps()['gpt_image_edit']['reason']}
    im = Image.open(src).convert('RGB')
    k = 1536 / max(im.size)
    sent = im.resize((round(im.size[0] * k), round(im.size[1] * k)), Image.LANCZOS) if k < 1 else im
    buf = io.BytesIO()
    sent.save(buf, 'PNG')
    body, ctype = multipart({'model': 'gpt-image-1', 'prompt': prompt, 'n': '1'}, {'image': ('render.png', buf.getvalue(), 'image/png')})
    base = (p.get('base_url') or 'https://api.openai.com/v1').rstrip('/')
    req = urllib.request.Request(base + '/images/edits', body, {'Content-Type': ctype, 'Authorization': f'Bearer {key}'})
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read())
    raw = base64.b64decode(d['data'][0]['b64_json'])
    out = Image.open(io.BytesIO(raw)).convert('RGB').resize(im.size, Image.LANCZOS)
    out.save(dst)
    return {'ok': True, 'size': list(out.size), 'model': 'gpt-image-1'}


# --- local model manifest (written by the model installer: A:\SKETCHUP\ArchitectAI Models\ai_models\manifest.json, CLIs in docs/LOCAL_AI_MODELS.md) ---
MODELS_DIR = os.environ.get('ARCHITECT_AI_MODELS', r'A:\SKETCHUP\ArchitectAI Models\ai_models')
KINDS = {'upscaler': ('esrgan', 'upscal'), 'enhancer': ('sdxl', 'controlnet', 'enhanc', 'realism'), 'depth': ('depth',)}
GEMINI_IMAGE = 'gemini-2.5-flash-image'


def tools_dir():
    """The model CLIs (upscale.py, enhance.py, vision.py): ARCHITECT_AI_TOOLS, the repo's tools/ai_models, or beside the engine the extension is configured for."""
    cands = [os.environ.get('ARCHITECT_AI_TOOLS'), os.path.join(HERE, '..', '..', '..', 'tools', 'ai_models')]
    try:
        with open(os.path.join(os.environ.get('LOCALAPPDATA') or '', 'ArchitectAI', 'config.json'), encoding='utf-8') as f:
            cands.append(os.path.join(os.path.dirname(json.load(f)['engine_dir']), 'tools', 'ai_models'))
    except (OSError, ValueError, KeyError):
        pass
    return next((os.path.abspath(c) for c in cands if c and os.path.isfile(os.path.join(c, 'enhance.py'))), None)


def role_cli(role, py, tools):
    """The CLI line of an installer model by role (docs/LOCAL_AI_MODELS.md). {scale2} is 2 or 4."""
    t = lambda n: os.path.join(tools, n)  # noqa: E731
    return {'upscaler': [py, t('upscale.py'), '--in', '{input}', '--out', '{output}', '--scale', '{scale2}'],
            'depth': [py, t('vision.py'), 'depth', '--in', '{input}', '--out', '{output}'],
            'edges': [py, t('vision.py'), 'edges', '--in', '{input}', '--out', '{output}'],
            'enhancer': [py, t('enhance.py'), '--in', '{input}', '--out', '{output}', '--depth', '{depth}', '--edges', '{edges}', '--strength', '{strength}']}.get(role)


def manifest():
    """{'upscaler': entry, 'enhancer': entry, 'depth': entry} for what the manifest lists as installed; {} when there is no manifest.
    The installer's manifest has no CLI field: entries are found by `role` (upscaler / depth / enhancer) and their CLIs built from tools/ai_models
    with the manifest's own python. An entry may carry its own `cli` (a list, or a string with {input} {output} {scale} {depth} {prompt}) which wins.
    An entry that says installed / available false is skipped."""
    try:
        with open(os.path.join(MODELS_DIR, 'manifest.json'), encoding='utf-8') as f:
            top = json.load(f)
    except (OSError, ValueError):
        return {}
    m = top.get('models', top) if isinstance(top, dict) else top
    py = top.get('python') if isinstance(top, dict) else None
    py = py if py and os.path.isfile(py) else None
    tools = tools_dir()
    rows = []
    for k, v in (m.items() if isinstance(m, dict) else enumerate(m)):
        if isinstance(v, dict):
            rows.append({'id': str(v.get('id') or v.get('name') or k), **v})
    out = {}
    for r in rows:
        if r.get('installed') is False or r.get('available') is False or str(r.get('status', '')).lower() in ('missing', 'failed', 'not_installed'):
            continue
        text = ' '.join(str(r.get(x, '')) for x in ('id', 'kind', 'type', 'role', 'name')).lower()
        for kind, keys in KINDS.items():
            if kind in out or not any(k in text for k in keys):
                continue
            cli = r.get('cli') or (role_cli(kind, py, tools) if py and tools else None)
            if cli:
                out[kind] = {**r, 'cli': cli}
            break
    if out and py and tools:
        out.setdefault('edges', {'id': 'canny-opencv', 'cli': role_cli('edges', py, tools)})
    return out


class gpu_lock:
    """One big GPU model at a time, across processes: a lock file (stale after 30 min). Waits up to `wait` seconds."""
    path = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'ArchitectAI', 'gpu.lock')

    def __init__(self, wait=900):
        self.wait = wait

    def __enter__(self):
        import time
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        t0 = time.time()
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return self
            except FileExistsError:
                if time.time() - os.path.getmtime(self.path) > 1800:
                    os.remove(self.path)
                elif time.time() - t0 > self.wait:
                    raise RuntimeError('the GPU is busy with another model (waited %d s)' % self.wait)
                else:
                    time.sleep(2)

    def __exit__(self, *a):
        try:
            os.remove(self.path)
        except OSError:
            pass


def ollama_resident(base='http://127.0.0.1:11434'):
    """True when Ollama has a model loaded in memory (then the enhancer runs with --lowvram)."""
    try:
        with urllib.request.urlopen(base + '/api/ps', timeout=3) as r:
            return bool(json.loads(r.read()).get('models'))
    except Exception:  # noqa: BLE001
        return False


def last_json(text):
    for line in reversed((text or '').strip().splitlines()):
        line = line.strip()
        if line.startswith('{'):
            try:
                return json.loads(line)
            except ValueError:
                continue
    return {}


def run_cli(entry, src, dst, scale=2.0, depth=None, edges=None, strength=0.3, prompt=KEEP_GEOMETRY, timeout=1800, busy_wait=600):
    """Call a model's CLI as a subprocess, under the GPU lock. Exit 2 (the tool saw the GPU busy) is retried every 20 s up to `busy_wait`
    seconds and never forced. A placeholder whose value is empty is dropped with its option. {'ok', 'error'?, 'tool': last JSON line}."""
    import shlex
    import subprocess
    import time
    cli = entry['cli']
    cli = cli if isinstance(cli, list) else shlex.split(cli, posix=False)
    sub = {'input': src, 'output': dst, 'scale': str(scale), 'scale2': '2' if scale <= 2.0 else '4', 'depth': depth or '', 'edges': edges or '', 'strength': str(strength), 'prompt': prompt}
    cmd = []
    for c in map(str, cli):
        cmd.append(c.format(**sub) if '{' in c else c)
    keep = []
    for i, c in enumerate(cmd):
        if c == '' or (i + 1 < len(cmd) and cmd[i + 1] == '' and c.startswith('-')):
            continue
        keep.append(c)
    cmd = keep
    if entry.get('role') == 'enhancer' and ollama_resident():
        cmd.append('--lowvram')
    t0 = time.time()
    with gpu_lock():
        while True:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=entry.get('cwd') or None)
            if r.returncode == 2 and time.time() - t0 < busy_wait:
                time.sleep(20)
                continue
            break
    info = last_json(r.stdout)
    if r.returncode != 0 or not os.path.isfile(dst):
        why = 'the GPU stayed busy (another render or model); try again when it is free' if r.returncode == 2 else (info.get('error') or (r.stderr or r.stdout)[-300:])
        return {'ok': False, 'error': f'{os.path.basename(cmd[1] if len(cmd) > 1 else cmd[0])} exited {r.returncode}: {why}', 'tool': info}
    return {'ok': True, 'tool': info}


def gemini_key():
    import command_ai as C
    try:
        return C.provider_settings({'kind': 'gemini'}).get('key')
    except ValueError:
        return None


def caps(_req=None):
    import command_ai as C
    out = {'vision_model': None, 'ollama': False, 'local_models': []}
    try:
        base = C.DEFAULTS['local']['base_url']
        with urllib.request.urlopen(base + '/api/tags', timeout=5) as r:
            out['local_models'] = [m['name'] for m in json.loads(r.read()).get('models', [])]
        out['ollama'] = True
        out['vision_model'] = vision_model(base)
    except Exception as e:  # noqa: BLE001
        out['ollama_error'] = f'{type(e).__name__}'
    mf = manifest()
    torch_ok = importlib.util.find_spec('torch') is not None
    mpath = os.path.join(MODELS_DIR, 'manifest.json')
    out['manifest'] = {'path': mpath, 'found': os.path.isfile(mpath), 'models': {k: v['id'] for k, v in mf.items()}}
    out['local_enhancer'] = ({'available': True, 'model': mf['enhancer']['id'], 'via': 'manifest CLI'} if 'enhancer' in mf else
                             {'available': False, 'reason': 'not available: the SDXL + ControlNet realism enhancer is not in the model manifest yet (docs/LOCAL_AI_MODELS.md)'})
    if 'upscaler' in mf:
        out['local_upscaler'] = {'available': True, 'model': mf['upscaler']['id'], 'via': 'manifest CLI'}
    elif os.path.isfile(ESRGAN) and torch_ok:
        out['local_upscaler'] = {'available': True, 'model': 'Real-ESRGAN x4plus', 'via': 'built-in (FurniMaker weights)', 'weights': ESRGAN}
    else:
        out['local_upscaler'] = {'available': False, 'reason': 'not available: no upscaler in the model manifest and no Real-ESRGAN weights'}
    out['depth'] = {'available': 'depth' in mf, 'model': mf['depth']['id'] if 'depth' in mf else None}
    key, _ = openai_key()
    out['gpt_image_edit'] = ({'available': True, 'model': 'gpt-image-1', 'needs': 'consent: true on each call'} if key else
                             {'available': False, 'reason': 'not available: needs owner approval for an OpenAI key (AI connections)'})
    out['gemini_image_edit'] = ({'available': True, 'model': GEMINI_IMAGE, 'needs': 'consent: true on each call'} if gemini_key() else
                                {'available': False, 'reason': 'not available: needs owner approval for a Gemini key (AI connections)'})
    out['provider_modes'] = {'local': 'local models only (default)', 'hybrid': 'local first; a cloud model only with consent: true and only if local did not produce a passing result',
                             'cloud': 'cloud quality: Gemini or OpenAI, only with a key and consent: true; only the render picture is sent'}
    out['edge_gate'] = {'min_ssim': 0.55, 'min_recall': 0.80, 'min_precision': 0.80}
    return out


def gemini_enhance(src, dst, prompt=KEEP_GEOMETRY):
    """Gemini image edit of the render picture only (needs a configured key)."""
    import command_ai as C
    from PIL import Image
    p = C.provider_settings({'kind': 'gemini'})
    im = Image.open(src).convert('RGB')
    k = 1536 / max(im.size)
    sent = im.resize((round(im.size[0] * k), round(im.size[1] * k)), Image.LANCZOS) if k < 1 else im
    buf = io.BytesIO()
    sent.save(buf, 'PNG')
    r = C.post(f'{p["base_url"].rstrip("/")}/models/{GEMINI_IMAGE}:generateContent',
               {'contents': [{'parts': [{'text': prompt}, {'inline_data': {'mime_type': 'image/png', 'data': base64.b64encode(buf.getvalue()).decode()}}]}],
                'generationConfig': {'responseModalities': ['IMAGE']}}, {'x-goog-api-key': p['key']}, timeout=300)
    for part in r['candidates'][0]['content']['parts']:
        d = part.get('inline_data') or part.get('inlineData')
        if d:
            Image.open(io.BytesIO(base64.b64decode(d['data']))).convert('RGB').resize(im.size, Image.LANCZOS).save(dst)
            return {'ok': True, 'size': list(im.size), 'model': GEMINI_IMAGE}
    return {'ok': False, 'error': 'Gemini returned no picture'}


def region_merge(src, dst, out, block=48, max_bad=0.40):
    """Region-aware protection: the render and the AI result are compared block by block (edge layout); a block whose edges moved keeps
    the render's pixels (enlarged), the others take the result. Writes the merged picture to `out`; returns {blocks, kept_render, fraction, too_much}."""
    import numpy as np
    from PIL import Image, ImageFilter
    a = Image.open(src).convert('RGB')
    b = Image.open(dst).convert('RGB')
    W, H = b.size
    af = np.asarray(a.resize((W, H), Image.LANCZOS), dtype=np.float32) / 255
    bf = np.asarray(b, dtype=np.float32) / 255
    ea, eb = edge_map(af, 1024), edge_map(bf, 1024)
    k = max(4, round(block * ea.shape[1] / W))
    ta, tb = np.clip(box_blur(ea.astype(np.float32), 3) * 20, 0, 1) > 0.5, np.clip(box_blur(eb.astype(np.float32), 3) * 20, 0, 1) > 0.5
    la = luma(np.asarray(Image.fromarray((af * 255).astype('uint8')).resize((ea.shape[1], ea.shape[0]), Image.BILINEAR), dtype=np.float32) / 255)
    lb = luma(np.asarray(Image.fromarray((bf * 255).astype('uint8')).resize((ea.shape[1], ea.shape[0]), Image.BILINEAR), dtype=np.float32) / 255)
    bad = np.zeros(((ea.shape[0] + k - 1) // k, (ea.shape[1] + k - 1) // k), dtype=bool)
    active = 0
    for by in range(bad.shape[0]):
        for bx in range(bad.shape[1]):
            sl = (slice(by * k, (by + 1) * k), slice(bx * k, (bx + 1) * k))
            ra, rb = ea[sl].sum(), eb[sl].sum()
            lum = abs(float(la[sl].mean()) - float(lb[sl].mean()))  # a flat area whose brightness changed a lot is a changed object too
            if ra < 6 and rb < 6:
                if lum > 0.3:
                    bad[by, bx] = True
                    active += 1
                continue
            active += 1
            rec = (ea[sl] & tb[sl]).sum() / max(ra, 1)
            pre = (eb[sl] & ta[sl]).sum() / max(rb, 1)
            bad[by, bx] = (ra >= 6 and rec < 0.6) or (rb >= 6 and pre < 0.5) or lum > 0.3
    m = Image.fromarray((bad * 255).astype('uint8')).resize((W, H), Image.NEAREST).filter(ImageFilter.GaussianBlur(max(2, block // 6)))
    mm = np.asarray(m, dtype=np.float32)[..., None] / 255
    Image.fromarray(((bf * (1 - mm) + af * mm) * 255).round().astype('uint8')).save(out)
    return {'blocks': int(bad.size), 'kept_render': int(bad.sum()), 'active_blocks': active, 'fraction': round(float(bad.sum() / max(active, 1)), 3), 'too_much': bool(bad.sum() / max(active, 1) > max_bad)}


def enhance(req):
    """The pipeline for one finished render picture (the renderer already made the PBR picture and denoised it with OIDN):
        1. a realism enhancer: the local manifest model (SDXL + ControlNet, with a depth map when a depth model is listed), or, in hybrid / cloud
           mode and only with consent: true, GPT / Gemini image edit. Architecture, furniture, openings and the camera are protected: blocks whose
           edges moved are put back from the render (region_merge), and the whole result must pass the geometry gate against the original
        2. a controlled upscale (manifest upscaler, else the built-in Real-ESRGAN) blended with a plain enlargement, then the gate again
    request {image, mode: local (default) | hybrid | cloud, consent, scale (default 2), blend, stages (default [upscale]; enhance: true or stages with 'enhance' adds the realism enhancer), strength (enhancer, default 0.3), output}
    The original is never touched: the result has its own name and a .enhance.json label (AI-enhanced / AI-upscaled, native_render false).
    A result that fails a gate is deleted and reported; the original stays."""
    from PIL import Image
    src = req['image']
    mode = {'auto': 'local', 'gpt': 'cloud', 'gemini': 'cloud'}.get(req.get('mode') or 'local', req.get('mode') or 'local')
    if mode not in ('local', 'hybrid', 'cloud'):
        raise ValueError('mode: local, hybrid or cloud')
    native = list(Image.open(src).size)
    scale = float(req.get('scale') or 2.0)
    stages = req.get('stages') or (['enhance', 'upscale'] if req.get('enhance') is True or mode == 'cloud' else ['upscale'])  # the enhancer flattens texture a little: opt in
    stem, ext = os.path.splitext(src)
    ext = ext or '.png'
    final = req.get('output') or f'{stem}_ai{ext}'
    if os.path.abspath(final) == os.path.abspath(src):
        raise ValueError('the enhanced picture needs its own file name: the original is never overwritten')
    c, mf = caps(), manifest()
    tried, steps, tmp, cur = [], [], [], src

    def reject(stage, why, **extra):
        tried.append({'stage': stage, 'ok': False, 'rejected': True, 'error': why, **extra})

    if 'enhance' in stages:
        order = {'local': ['local'], 'hybrid': ['local', 'gpt', 'gemini'], 'cloud': ['gpt', 'gemini']}[mode]
        got = False
        for m in order:
            if m in ('gpt', 'gemini'):
                info = c['gpt_image_edit' if m == 'gpt' else 'gemini_image_edit']
                if not info['available']:
                    tried.append({'stage': 'enhance', 'mode': m, 'ok': False, 'error': info['reason']})
                    continue
                if req.get('consent') is not True:
                    tried.append({'stage': 'enhance', 'mode': m, 'ok': False, 'error': f'not sent: the owner has not consented (consent: true) to send this picture to {m}'})
                    continue
            elif 'enhancer' not in mf:
                tried.append({'stage': 'enhance', 'mode': 'local', 'ok': False, 'error': c['local_enhancer']['reason']})
                continue
            out = f'{stem}_ai_s1_{m}{ext}'
            tmp.append(out)
            try:
                if m == 'local':
                    dep = edg = None
                    if 'depth' in mf:
                        dep = f'{stem}_ai_depth.png'
                        tmp.append(dep)
                        dep = dep if run_cli(mf['depth'], src, dep)['ok'] else None
                    if 'edges' in mf:
                        edg = f'{stem}_ai_edges.png'
                        tmp.append(edg)
                        edg = edg if run_cli(mf['edges'], src, edg)['ok'] else None
                    res = run_cli(mf['enhancer'], src, out, scale=1, depth=dep, edges=edg, strength=float(req.get('strength') or 0.3))
                else:
                    with gpu_lock():
                        res = (gpt_enhance if m == 'gpt' else gemini_enhance)(src, out)
            except Exception as e:  # noqa: BLE001
                res = {'ok': False, 'error': f'{type(e).__name__}: {str(e)[:200]}'}
            if not res.get('ok'):
                tried.append({'stage': 'enhance', 'mode': m, **res})
                continue
            merged = f'{stem}_ai_s1m_{m}{ext}'
            tmp.append(merged)
            rm = region_merge(src, out, merged)
            if rm['too_much']:
                reject('enhance', f'rejected: {rm["fraction"]:.0%} of the picture moved its geometry', mode=m, regions=rm)
                continue
            g = edge_gate(src, merged)
            if not g['passed']:
                reject('enhance', 'rejected: the geometry changed (' + '; '.join(g['reasons']) + ')', mode=m, gate=g)
                continue
            cur = merged
            steps.append({'stage': 'enhance', 'mode': m, 'model': mf['enhancer']['id'] if m == 'local' else m, 'regions': rm, 'gate': g})
            got = True
            break
        if not got and mode == 'cloud':
            return {'ok': False, 'error': tried[-1]['error'] if tried else 'no cloud enhancer', 'tried': tried, 'original': src}
    if 'upscale' in stages and scale > 1.0:
        info = c['local_upscaler']
        if not info['available']:
            tried.append({'stage': 'upscale', 'mode': 'local', 'ok': False, 'error': info['reason']})
        else:
            out = f'{stem}_ai_s2{ext}'
            tmp.append(out)
            size = (round(native[0] * scale), round(native[1] * scale))
            try:
                if 'upscaler' in mf:
                    res = run_cli(mf['upscaler'], cur, out, scale=scale)
                    if res['ok'] and Image.open(out).size != size:
                        Image.open(out).convert('RGB').resize(size, Image.LANCZOS).save(out)
                else:
                    with gpu_lock():
                        res = esrgan_enhance(cur, out, scale, float(req.get('blend') or 0.75))
            except Exception as e:  # noqa: BLE001
                res = {'ok': False, 'error': f'{type(e).__name__}: {str(e)[:200]}'}
            if not res.get('ok'):
                tried.append({'stage': 'upscale', **res})
            else:
                g = edge_gate(src, out)
                if g['passed']:
                    cur = out
                    steps.append({'stage': 'upscale', 'model': info['model'], 'scale': scale, 'gate': g})
                else:
                    reject('upscale', 'rejected: the geometry changed (' + '; '.join(g['reasons']) + ')', gate=g)
    if cur == src:
        for t in tmp:
            if os.path.isfile(t):
                os.remove(t)
        return {'ok': False, 'error': tried[-1]['error'] if tried else 'nothing to do', 'tried': tried, 'original': src}
    os.replace(cur, final)
    for t in tmp:
        if os.path.isfile(t):
            os.remove(t)
    size = list(Image.open(final).size)
    provider = 'local' if all(s.get('mode', 'local') == 'local' for s in steps) else 'cloud'
    side = {'kind': 'architectai_enhanced', 'original': src, 'enhanced': final, 'original_size': native, 'enhanced_size': size, 'native_render': False,
            'label': 'AI-upscaled' if size != native else 'AI-enhanced', 'provider': provider, 'steps': steps}
    with open(os.path.splitext(final)[0] + '.enhance.json', 'w', encoding='utf-8') as f:
        json.dump(side, f, indent=1)
    return {'ok': True, 'mode': mode, 'output': final, 'original': src, 'label': side['label'], 'native_render': False, 'provider': provider, 'steps': steps, 'tried': tried, 'gate': steps[-1]['gate']}


# ---------------------------------------------------------------------------------------------------------------------------
# 5. AI camera director: a sentence -> a storyboard (shots, camera path, duration, speed, transitions) to approve before rendering
# ---------------------------------------------------------------------------------------------------------------------------
import re as _re

SHOT_WORDS = [('aerial', r'aerial|drone|bird|exterior|facade|elevation|from above|overview'), ('entrance', r'entrance|entry|foyer|arrival|front door|gate|porch'),
              ('living', r'living|lounge|drawing|hall'), ('dining', r'dining'), ('kitchen', r'kitchen|pantry'),
              ('master', r'master'), ('bedroom', r'bed ?room|bedroom|kids|guest'), ('bath', r'bath|toilet|washroom|powder'),
              ('terrace', r'terrace|balcony|roof|deck|garden|patio|sit.?out|sunset view'), ('pooja', r'pooja|puja|prayer|temple'), ('study', r'study|office|library')]
LIGHT_WORDS = [('golden_hour', r'sunset|golden|sunrise|evening'), ('dusk', r'dusk|twilight'), ('night', r'night'), ('overcast', r'overcast|cloudy'), ('day', r'daylight|midday|morning|sunny')]
ROOM_KIND = {'living': ('living', 'lounge', 'hall', 'drawing'), 'dining': ('dining',), 'kitchen': ('kitchen',), 'master': ('master',), 'bedroom': ('bedroom', 'bed'),
             'bath': ('bath', 'toilet', 'wc'), 'terrace': ('terrace', 'balcony', 'roof', 'deck'), 'pooja': ('pooja', 'puja'), 'study': ('study', 'office')}


def parse_story(text):
    """Keyword reading of a storyboard sentence (the fallback when the local text model is off or answers badly):
    {duration_s, shots: [kind...] in the order said, end_lighting, start_lighting}."""
    t = text.lower()
    m = _re.search(r'(\d+(?:\.\d+)?)\s*-?\s*(second|sec|s\b|minute|min)', t)
    dur = float(m.group(1)) * (60.0 if m and m.group(2).startswith('min') else 1.0) if m else 60.0
    hits = []
    for kind, rx in SHOT_WORDS:
        for mm in _re.finditer(rx, t):
            hits.append((mm.start(), kind))
    hits.sort()
    shots = []
    for _pos, k in hits:
        if k == 'bedroom' and shots and shots[-1] == 'master':
            continue  # "master bedroom" is one shot
        if k == 'master' and False:
            continue
        if not shots or shots[-1] != k:
            shots.append(k)
    light = None
    for name, rx in LIGHT_WORDS:
        if _re.search(rx, t):
            light = name
            break
    return {'duration_s': max(5.0, min(dur, 600.0)), 'shots': shots, 'end_lighting': light, 'source': 'keywords'}


def story_from_model(text, base='http://localhost:11434', timeout=90):
    """The same reading by the local text model (qwen3 / qwen2.5): JSON {duration_s, shots, end_lighting}; any failure raises."""
    import command_ai as C
    model = C.local_model(base)
    kinds = [k for k, _ in SHOT_WORDS]
    system = ('You turn an architectural walkthrough request into a shot list. Answer only JSON: {"duration_s": number, "shots": [one of ' + json.dumps(kinds) +
              ' in the order said], "end_lighting": one of ["day","golden_hour","dusk","night","overcast"] or null}. "master bedroom" is "master". Sunset = golden_hour.')
    r = C.post(base.rstrip('/') + '/api/chat', {'model': model, 'stream': False, 'think': False, 'format': 'json', 'options': {'temperature': 0, 'seed': 7, 'num_predict': 400},
                                                'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': text}]}, {}, timeout=timeout)
    d = C.salvage(r['message']['content'])
    shots = [s for s in d.get('shots', []) if s in kinds]
    if not shots or not isinstance(d.get('duration_s'), (int, float)):
        raise ValueError('unusable answer')
    lt = d.get('end_lighting')
    return {'duration_s': max(5.0, min(float(d['duration_s']), 600.0)), 'shots': shots, 'end_lighting': lt if lt in ('day', 'golden_hour', 'dusk', 'night', 'overcast') else None,
            'source': f'model {model}'}


def pick_room(kind, rooms):
    """The room a shot kind means: by type or name; master = the largest bedroom named master else the largest bedroom."""
    def has(r, words):
        s = f'{r.get("type", "")} {r.get("name", "")}'.lower()
        return any(w in s for w in words)
    def area(r):
        return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r['outline'], r['outline'][1:] + r['outline'][:1]))) / 2
    if kind == 'master':
        c = [r for r in rooms if has(r, ('master',))] or sorted([r for r in rooms if has(r, ('bedroom', 'bed'))], key=area, reverse=True)
        return c[0] if c else None
    c = [r for r in rooms if has(r, ROOM_KIND.get(kind, (kind,)))]
    if kind == 'bedroom':
        c = [r for r in c if not has(r, ('master',))] or c
    return c[0] if c else None


def room_graph(rooms, legs):
    """{room id: {other room id: door point}} from the house's door legs [[a, d, b], ...] (a and b are points in the rooms either side)."""
    polys = {r['id']: [list(map(float, p[:2])) for p in r['outline']] for r in rooms}
    def of(pt):
        return next((i for i, p in polys.items() if pip(pt[:2], p)), None)
    g = {}
    for a, d, b in legs:
        ra, rb = of(a), of(b)
        if ra and rb and ra != rb:
            g.setdefault(ra, {})[rb] = d
            g.setdefault(rb, {})[ra] = d
    return g


def rooms_path(g, a, b):
    """Shortest list of room ids from a to b through doors (breadth first), or None."""
    if a == b:
        return [a]
    prev, q = {a: None}, [a]
    while q:
        x = q.pop(0)
        for y in g.get(x, {}):
            if y not in prev:
                prev[y] = x
                if y == b:
                    out = [b]
                    while prev[out[-1]] is not None:
                        out.append(prev[out[-1]])
                    return out[::-1]
                q.append(y)
    return None


def plan_story(req):
    """request {text, rooms: [{id, name, type, outline, z}], legs: [[a, d, b], ...], entry_room?, bounds_mm: [[x0,y0,z0],[x1,y1,z1]], fps, eye_mm, use_model}
    -> {title, requested_s, planned_s, fps, shots[{kind, room, seconds, note}], segments[{kind, seconds, rooms, keyframes, lighting, transition_in}], speed_m_s, notes}
    Nothing is rendered or created: it is the plan the owner approves."""
    text = req['text']
    notes = []
    s = None
    if req.get('use_model', True):
        try:
            s = story_from_model(text)
        except Exception as e:  # noqa: BLE001
            notes.append(f'text model not used ({type(e).__name__}): keyword reading')
    kw = parse_story(text)
    s = s or kw
    if kw['duration_s'] != 60.0 or 'duration' in text.lower() or 'second' in text.lower():
        s['duration_s'] = kw['duration_s']  # a number the owner typed beats the model's reading
    if not s['shots']:
        s['shots'] = ['aerial', 'entrance', 'living', 'kitchen', 'master', 'terrace']
        notes.append('no places named: a default tour (aerial, entrance, living, kitchen, master bedroom, terrace)')
    if s['end_lighting'] is None:
        s['end_lighting'] = kw['end_lighting']
    rooms = [r for r in req['rooms'] if len(r.get('outline') or []) >= 3]
    fps = int(req.get('fps') or 24)
    eye = float(req.get('eye_mm') or 1500.0)
    z0 = min(float(r.get('z') or 0) for r in rooms) if rooms else 0.0
    ground = [r for r in rooms if abs(float(r.get('z') or 0) - z0) < 1.0]
    g = room_graph(ground, req.get('legs') or [])
    entry = req.get('entry_room') or (ground[0]['id'] if ground else None)
    # shots -> segments
    shots, segs = [], []
    walk_rooms = []  # consecutive ground-floor rooms
    def flush():
        if len(walk_rooms) == 1:  # one room alone is a push-in, not a walk (a film needs two camera positions)
            segs.append({'kind': 'static', 'rooms': list(walk_rooms)})
        elif walk_rooms:
            segs.append({'kind': 'interior', 'rooms': list(walk_rooms)})
        walk_rooms.clear()
    for k in s['shots']:
        if k == 'aerial':
            flush()
            segs.append({'kind': 'aerial'})
            shots.append({'kind': k, 'room': None})
            continue
        r = ground_entry(ground, entry) if k == 'entrance' else pick_room(k, rooms)
        if r is None:
            notes.append(f'no room found for "{k}": skipped')
            continue
        shots.append({'kind': k, 'room': r['id'], 'name': r.get('name') or r.get('type')})
        if abs(float(r.get('z') or 0) - z0) < 1.0:
            if not walk_rooms or walk_rooms[-1] != r['id']:
                walk_rooms.append(r['id'])
        else:
            flush()
            segs.append({'kind': 'static', 'rooms': [r['id']], 'upper': True})
    flush()
    if not segs:
        raise ValueError('nothing to film: ' + '; '.join(notes))
    # time: aerial 12 %, static 8 % each, the rest walks the interior at the path's own length
    total = s['duration_s']
    for sg in segs:
        sg['seconds'] = round(total * (0.12 if sg['kind'] == 'aerial' else 0.08), 1) if sg['kind'] != 'interior' else None
    fixed = sum(sg['seconds'] or 0 for sg in segs)
    ints = [sg for sg in segs if sg['kind'] == 'interior']
    for sg in ints:
        path = []
        ids = sg['rooms']
        chain = []
        for a, b in zip(ids, ids[1:]):
            part = rooms_path(g, a, b)
            if part is None:
                notes.append(f'no door route from {a} to {b}: the shots are filmed as separate cuts')
                part = [a, b]
            chain += part if not chain else part[1:]
        chain = chain or ids
        by = {r['id']: r for r in rooms}
        pts, doors = [], []
        for i, rid in enumerate(chain):
            c = pole([list(map(float, p[:2])) for p in by[rid]['outline']])[0]
            if i:
                d = g.get(chain[i - 1], {}).get(rid)
                if d is not None:
                    doors.append(len(pts))
                    pts.append([d[0], d[1]])
            pts.append([c[0], c[1]])
        sg['route'] = {'points': pts, 'doors': doors}
        sg['chain'] = chain
    if not ints:  # no walk to fill the time: the aerial and the push-ins share the whole film
        wts = [1.5 if sg['kind'] == 'aerial' else 1.0 for sg in segs]
        for sg, w in zip(segs, wts):
            sg['seconds'] = round(total * w / sum(wts), 1)
    interior_total = max(total - fixed, 5.0 * len(ints)) if ints else 0
    lengths = []
    for sg in ints:
        w = plan_walk(ground, sg['route'], speed_mm_s=1100.0, eye_mm=eye)
        sg['_walk'] = w
        lengths.append(w['length_m'])
    for sg, ln in zip(ints, lengths):
        sg['seconds'] = round(interior_total * ln / max(sum(lengths), 0.1), 1)
    out_segments = []
    speed = None
    for i, sg in enumerate(segs):
        o = {'kind': sg['kind'], 'seconds': sg['seconds'], 'rooms': sg.get('chain') or sg.get('rooms') or [], 'transition_in': 'cut' if i == 0 else 'dissolve'}
        if sg['kind'] == 'interior':
            w = sg['_walk']
            sp = w['length_m'] / max(sg['seconds'], 1.0)
            speed = sp if speed is None else min(speed, sp)
            if sp > 1.6:
                notes.append(f'interior walk is {sp:.1f} m/s: fast; ask for a longer film or fewer rooms')
            if sp < 0.5:
                notes.append(f'interior walk is {sp:.1f} m/s: very slow; a shorter film would feel natural')
            o.update({'length_m': w['length_m'], 'speed_m_s': round(sp, 2), 'keyframes': w['keyframes'], 'checks': w['checks'], 'smoothing': w['smoothing'], 'notes': w['notes']})
        elif sg['kind'] == 'aerial':
            b = req.get('bounds_mm') or [[0, 0, 0], [10000, 10000, 3000]]
            c = [(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, (b[0][2] + b[1][2]) / 2]
            d = math.hypot(b[1][0] - b[0][0], b[1][1] - b[0][1])
            o['keyframes'] = [{'eye': [round(c[0] - d * .95), round(c[1] - d * .95), round(b[1][2] + d * .9)], 'target': [round(c[0]), round(c[1]), round(c[2])]},
                              {'eye': [round(c[0] - d * .55), round(c[1] - d * .8), round(b[1][2] + d * .45)], 'target': [round(c[0]), round(c[1]), round(c[2])]},
                              {'eye': [round(c[0] + d * .1), round(c[1] - d * .75), round(b[1][2] + d * .22)], 'target': [round(c[0]), round(c[1]), round(c[2] + 300)]}]
            o['note'] = 'high start, descending arc toward the entrance side (outside the walls)'
        else:
            r = next(x for x in rooms if x['id'] == sg['rooms'][0])
            cam = plan_room_cameras({**r, 'doors': [], 'windows': []})['hero']
            e, t = cam['eye'], cam['target']
            l = math.hypot(t[0] - e[0], t[1] - e[1]) or 1.0
            e2 = [round(e[0] + (t[0] - e[0]) / l * 1100), round(e[1] + (t[1] - e[1]) / l * 1100), e[2]]
            o['keyframes'] = [{'eye': e, 'target': t}, {'eye': e2, 'target': t}]
            o['note'] = 'slow push-in from the corner view'
        o['lighting'] = s['end_lighting'] if (i == len(segs) - 1 and s['end_lighting']) else 'day'
        out_segments.append(o)
    planned = round(sum(x['seconds'] for x in out_segments), 1)
    return {'title': text[:80], 'requested_s': total, 'planned_s': planned, 'fps': fps, 'frames': round(planned * fps), 'shots': shots, 'segments': out_segments,
            'speed_m_s': round(speed, 2) if speed else None, 'end_lighting': s['end_lighting'], 'reading': s['source'], 'notes': notes, 'status': 'proposed'}


def ground_entry(ground, entry):
    return next((r for r in ground if r['id'] == entry), ground[0] if ground else None)


def main(argv=None):
    argv = argv or sys.argv[1:]
    cmd, rf, of = argv[0], argv[1], argv[2]
    try:
        with open(rf, encoding='utf-8') as f:
            req = json.load(f)
        res = {'caps': caps, 'critique': critique, 'plan': plan_cameras, 'enhance': enhance, 'story': plan_story,
               'stats': lambda r: stats(load_image(r['image']))}[cmd](req)
        res = {'ok': True, **res} if isinstance(res, dict) and 'ok' not in res else res
    except Exception as e:  # noqa: BLE001
        res = {'ok': False, 'error': f'{type(e).__name__}: {e}'}
    tmp = of + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(res, f)
    os.replace(tmp, of)


if __name__ == '__main__':
    main()
