"""FurniMaker mesh route: one furniture photo -> a light, coloured mesh at real size, as JSON for SketchUp.

Runs in its own environment on A: (PyTorch + TripoSR, MIT; approved by the owner 2026-11-13), started by the
ARCHITECT AI extension as a separate process, so SketchUp never blocks. The stages follow what the public FurniMesh pages
describe for a SketchUp model (replica/recon.md): background removal, single-image 3D, then a light mesh with smooth
surfaces at a known scale. Everything runs on this computer; nothing is uploaded.

    python furnimaker_mesh.py PHOTO OUT.json --size W D H --faces 25000 [--colours 6] [--crop X0 Y0 X1 Y1] [--tsr A:/SKETCHUP/FurniMaker/TripoSR]

OUT.json: {"ok", "verts": [[x, y, z] mm], "faces": [[i, j, k]], "face_mat": [m], "mats": [[r, g, b]], "stats": {...}}.
SketchUp axes: z up, the piece's front toward -y (the photo's camera side), standing on z = 0, centred on x and y.
"""
import argparse
import json
import os
import re
import sys
import time
import types

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))) # the shared colour helpers (furnimaker_design)


def shim_marching_cubes():
    """TripoSR imports torchmcubes (a CUDA build); PyMCubes gives the same surface from a prebuilt wheel. torchmcubes
    returns vertices in (z, y, x) index order and TripoSR swaps them back, so the shim returns that order too."""
    import mcubes
    import torch

    def marching_cubes(vol, thresh):
        v, f = mcubes.marching_cubes(vol.detach().cpu().numpy(), float(thresh))
        return torch.from_numpy(np.ascontiguousarray(v[:, [2, 1, 0]]).astype(np.float32)), torch.from_numpy(f.astype(np.int64))

    sys.modules['torchmcubes'] = types.SimpleNamespace(marching_cubes=marching_cubes)


def local_cutout_model():
    """The name of a background-removal model already on this computer (U2NET_HOME), or None. rembg's own default
    (bria-rmbg, 1 GB) downloads itself on first use: it never may here (the owner approves every download), so a
    model is used only when its file is already there."""
    homes = [os.path.expanduser(h) for h in (os.environ.get('U2NET_HOME'), os.environ.get('REMBG_HOME'), '~/.rembg', '~/.u2net') if h]
    for name in ('u2net', 'isnet-general-use', 'u2netp', 'silueta', 'bria-rmbg', 'birefnet-general'):
        for home in homes:
            if any(os.path.isfile(f) for f in (os.path.join(home, name + '.onnx'), os.path.join(home, 'models', name, name + '.onnx'))):
                return name
    return None


def border_is_plain(rgb):
    """True when the photo's border is mostly one colour (a studio shot): the border cut is then as good as any."""
    from PIL import Image
    from skimage import color
    scale = min(1.0, 160 / max(rgb.size))
    lab = color.rgb2lab(np.asarray(rgb.resize((max(16, round(rgb.width * scale)), max(16, round(rgb.height * scale))), Image.LANCZOS), dtype=np.float64) / 255.0)
    h, w = lab.shape[:2]
    m = max(2, round(0.04 * min(h, w)))
    ring = np.zeros((h, w), bool)
    ring[:m] = ring[-m:] = True
    ring[:, :m] = ring[:, -m:] = True
    return bool(np.mean(np.linalg.norm(lab - np.median(lab[ring], axis=0), axis=2)[ring] < 14) > 0.55)


def border_cutout(rgb):
    """No cut-out model on this computer: the piece is what differs from the photo's own border. A plain background
    (a studio shot, a white sheet) is removed where it touches the border; a busy one (a box drawn in a room photo) is
    split by a random walker seeded with the border (background) and the box's middle (the piece). RGB image -> RGBA."""
    from PIL import Image, ImageFilter
    from scipy import ndimage as ndi
    from skimage import color, filters, segmentation

    scale = min(1.0, 320 / max(rgb.size))
    small = rgb.resize((max(16, round(rgb.width * scale)), max(16, round(rgb.height * scale))), Image.LANCZOS)
    lab = color.rgb2lab(np.asarray(small, dtype=np.float64) / 255.0)
    h, w = lab.shape[:2]
    m = max(2, round(0.04 * min(h, w)))
    ring = np.zeros((h, w), bool)
    ring[:m] = ring[-m:] = True
    ring[:, :m] = ring[:, -m:] = True
    dist = np.linalg.norm(lab - np.median(lab[ring], axis=0), axis=2)
    if np.mean(dist[ring] < 14) > 0.55: # plain background (the piece may touch the border: legs, an edge)
        fg = dist > float(np.clip(filters.threshold_otsu(dist), 10, 28))
        lbl, _ = ndi.label(~fg)
        edge = np.unique(np.concatenate([lbl[0], lbl[-1], lbl[:, 0], lbl[:, -1]]))
        fg = ~np.isin(lbl, edge[edge > 0]) # not background = the piece (holes inside it included)
    else:
        mid = np.zeros((h, w), bool)
        mid[int(0.3 * h):int(0.7 * h), int(0.3 * w):int(0.7 * w)] = True
        d_mid = np.linalg.norm(lab - np.median(lab[mid], axis=0), axis=2) # a border pixel like the middle is the piece cut by the box
        seeds = np.zeros((h, w), np.int32)
        seeds[ring & (d_mid > 25)] = 1
        seeds[mid & (d_mid < 25)] = 2
        fg = segmentation.random_walker(lab, seeds, beta=130, mode='cg_j', channel_axis=-1) == 2
    fg = ndi.binary_fill_holes(ndi.binary_opening(fg, iterations=1))
    lbl, n = ndi.label(fg)
    if n > 1:
        fg = lbl == (1 + int(np.argmax(ndi.sum(fg, lbl, range(1, n + 1)))))
    share = float(fg.mean())
    if not 0.03 < share < 0.97:
        raise ValueError('the piece could not be told from its background (no cut-out model is installed): draw the box tighter round it, '
                         'or use a photo on a plain background')
    alpha = Image.fromarray((fg * 255).astype(np.uint8)).resize(rgb.size, Image.BILINEAR).filter(ImageFilter.GaussianBlur(max(1.0, 1.2 / scale)))
    out = rgb.convert('RGBA')
    out.putalpha(alpha)
    return out


def sam_script():
    """tools/ai_models/sam_run.py (SAM 2.1 in its own venv on A:): ARCHITECT_AI_TOOLS, the repo's tools/ai_models, or None."""
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.environ.get('ARCHITECT_AI_TOOLS'), os.path.join(here, '..', '..', '..', 'tools', 'ai_models')):
        f = d and os.path.join(d, 'sam_run.py')
        if f and os.path.isfile(f):
            return os.path.abspath(f)
    return None


def sam_cutout(rgb, boxed):
    """SAM 2.1 mask of the piece: the whole (already cropped) photo is the drawn box, inset 3 %; with no box, a point in
    the middle (label 1) inside a 6 % inset box. RGB -> RGBA, or raises when SAM is missing or fails."""
    import subprocess
    import tempfile
    from PIL import Image, ImageFilter
    script = sam_script()
    if not script:
        raise RuntimeError('sam_run.py not found')
    w, h = rgb.size
    k = 0.03 if boxed else 0.06
    pr = {'name': 'piece', 'box': [k * w, k * h, (1 - k) * w, (1 - k) * h]}
    if not boxed:
        pr['points'] = [[w / 2, h / 2, 1]]
    with tempfile.TemporaryDirectory(prefix='fm_sam_') as d:
        src, pj = os.path.join(d, 'in.png'), os.path.join(d, 'p.json')
        rgb.save(src)
        with open(pj, 'w', encoding='utf-8') as f:
            json.dump({'prompts': [pr]}, f)
        flags = 0x08000000 if os.name == 'nt' else 0
        py = os.path.join(os.path.dirname(sys.executable), 'python.exe')  # pythonw has no stdout for the tool's JSON answer
        r = subprocess.run([py if os.path.isfile(py) else sys.executable, script, '--in', src, '--prompts', pj, '--out-dir', d], capture_output=True, text=True,
                           timeout=300, creationflags=flags)
        last = (r.stdout.strip().splitlines() or ['{}'])[-1]
        try:
            res = json.loads(last)
        except ValueError:
            res = {}
        if not res.get('ok'):
            raise RuntimeError(res.get('error') or f'sam failed (exit {r.returncode}): {(r.stderr or r.stdout)[-300:]}')
        m = Image.open(res['masks'][0]['mask']).convert('L')
        m.load()
    share = float(np.asarray(m).mean() / 255)
    if not 0.03 < share < 0.97:
        raise RuntimeError(f'sam mask {share:.2f} of the photo')
    out = rgb.convert('RGBA')
    out.putalpha(m.filter(ImageFilter.GaussianBlur(1.0)))
    return out


def cut_out(rgb, boxed=False):
    """The piece without its background: SAM when it is there (checked against the border cut on a plain backdrop), else a
    local rembg model, else border_cutout. Returns (RGBA, how)."""
    plain = not boxed and border_is_plain(rgb)
    try:
        sam = sam_cutout(rgb, boxed)
        if not plain:  # a drawn box or a busy background: SAM's answer stands
            return sam, 'sam'
        # a plain backdrop: the border cut loses a pale piece on a pale backdrop (a cream chair on light grey kept only
        # its dark legs and its shadow), SAM can take one part for the piece. The one that kept clearly more wins.
        try:
            border = border_cutout(rgb)
        except ValueError:
            return sam, 'sam'
        share = lambda im: float((np.asarray(im)[..., 3] > 127).mean())
        return (sam, 'sam') if share(sam) >= 0.5 * share(border) else (border, 'border')
    except Exception as e:
        print(f'SAM unavailable ({type(e).__name__}: {e}); using the next cut-out')
    name = local_cutout_model()
    if name:
        try:
            import rembg
            from tsr.utils import remove_background
            return remove_background(rgb, rembg.new_session(name)), name
        except Exception as e:  # a broken onnxruntime must not stop the run: the border cut still works
            print(f'rembg {name} unusable ({type(e).__name__}: {e}); using the border cut')
    return border_cutout(rgb), 'border'


def inpaint_occluder(src, occluder):
    """Optional: LaMa (tools/ai_models/inpaint.py) paints out whatever crosses the piece (occluder: white = remove, the photo's size) so the
    cut-out sees the piece whole. Missing tool or any failure: the photo as it is (the previous behaviour)."""
    try:
        import tempfile
        from PIL import Image
        sam = sam_script()
        if not sam:
            return src
        sys.path.insert(0, os.path.dirname(sam))
        from inpaint import inpaint_or_none
        mk = occluder.convert('L') if hasattr(occluder, 'convert') else Image.open(occluder).convert('L')
        if mk.size != src.size:
            mk = mk.resize(src.size)
        with tempfile.TemporaryDirectory() as d:
            i, m, o = (os.path.join(d, n) for n in ('i.png', 'm.png', 'o.png'))
            src.convert('RGB').save(i); mk.save(m)
            done = inpaint_or_none(i, m, o)
            return Image.open(done).convert('RGB').copy() if done else src
    except Exception as e:
        print(f'occluder removal skipped ({type(e).__name__}: {e})')
        return src


def occluder_mask(size, boxes, mask_path=None):
    """What stands in front of the piece, as one mask the photo's size (white = paint out): the boxes the owner marked
    (fractions x0 y0 x1 y1 of the whole photo, each grown a little so the thing's edge goes too) and an optional mask file."""
    from PIL import Image, ImageChops, ImageDraw
    w, h = size
    mk = Image.new('L', size, 0)
    dr = ImageDraw.Draw(mk)
    for x0, y0, x1, y1 in boxes or []:
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            raise ValueError(f'occluder box {[x0, y0, x1, y1]}: fractions 0-1, left < right, top < bottom')
        g = 0.01 * max(w, h)
        dr.rectangle((x0 * w - g, y0 * h - g, x1 * w + g, y1 * h + g), fill=255)
    if mask_path:
        mk = ImageChops.lighter(mk, Image.open(mask_path).convert('L').resize(size))
    return mk


def prepare_image(photo, crop=None, occluder=None):
    """The piece's photo ready for either backend: exif-turned, cut to the drawn box (crop: fractions x0 y0 x1 y1), its
    background off. Returns (RGBA image, how it was cut out)."""
    from PIL import Image, ImageOps
    src = ImageOps.exif_transpose(Image.open(photo)) # as the owner sees it (a phone photo's orientation)
    if isinstance(occluder, dict): # boxes the owner marked, and/or a mask file
        occluder = occluder_mask(src.size, occluder.get('boxes'), occluder.get('mask')) if occluder.get('boxes') or occluder.get('mask') else None
    if occluder: # on the whole photo, before the box is cut: the mask has the photo's size
        src = inpaint_occluder(src, occluder)
    if crop:
        x0, y0, x1, y1 = crop
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            raise ValueError(f'crop {crop}: fractions 0-1, left < right, top < bottom')
        src = src.crop((round(x0 * src.width), round(y0 * src.height), round(x1 * src.width), round(y1 * src.height)))
    if src.mode in ('RGBA', 'LA') and src.getextrema()[-1][0] < 250: # already cut out: keep its own transparency
        return src.convert('RGBA'), 'photo'
    return cut_out(src.convert('RGB'), boxed=bool(crop))


def photo_to_mesh(img, tsr_dir, resolution=256, foreground=0.85):
    """TripoSR: the cut-out piece scaled to fill the frame on grey, one image to a coloured mesh (trimesh)."""
    sys.path.insert(0, tsr_dir)
    shim_marching_cubes()
    import torch
    from PIL import Image
    from tsr.system import TSR
    from tsr.utils import resize_foreground

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    model = TSR.from_pretrained('stabilityai/TripoSR', config_name='config.yaml', weight_name='model.ckpt')
    model.renderer.set_chunk_size(8192)
    model.to(device)
    img = resize_foreground(img, foreground)
    arr = np.asarray(img).astype(np.float32) / 255.0
    arr = arr[:, :, :3] * arr[:, :, 3:4] + (1 - arr[:, :, 3:4]) * 0.5
    with torch.no_grad():
        codes = model([Image.fromarray((arr * 255.0).astype(np.uint8))], device=device)
        mesh = model.extract_mesh(codes, True, resolution=resolution)[0]
    return mesh, device


def trellis_script():
    """tools/ai_models/trellis2_run.py when TRELLIS.2 is fully installed (its venv, weights and the DINOv3 files), else None."""
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.environ.get('TRELLIS2_ROOT', 'A:/AI_MODELS/trellis2')
    need = [os.path.join(root, '.venv', 'Scripts', 'python.exe'), os.path.join(root, 'weights', 'trellis2-4b'),
            os.path.join(root, 'weights', 'dinov3', 'dinov3-vitl16-pretrain-lvd1689m', 'model.safetensors')]
    if not all(os.path.exists(f) for f in need):
        return None
    for d in (os.environ.get('ARCHITECT_AI_TOOLS'), os.path.join(here, '..', '..', '..', 'tools', 'ai_models')):
        f = d and os.path.join(d, 'trellis2_run.py')
        if f and os.path.isfile(f):
            return os.path.abspath(f)
    return None


TRELLIS_GB = 18  # memory TRELLIS.2 takes at its peak: 18.3 GB measured on a two-photo 512 make; the cascade types take more


class Plain(RuntimeError):
    """A reason TRELLIS.2 gave no model, worded for the panel. Any other error stays in the job's log."""


def memory_left_gb():
    """What Windows can still hand out (RAM plus page file), in GB; None where that cannot be read."""
    if os.name != 'nt':
        return None
    import ctypes

    class MS(ctypes.Structure):
        _fields_ = [('n', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ('tp', 'ap', 'tpf', 'apf', 'tv', 'av', 'aev')]
    m = MS()
    m.n = ctypes.sizeof(MS)
    return m.apf / 2**30 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) else None


def trellis_mesh(img, job, faces, pipeline=None, low_vram=True, texture=2048, seed=42, views=None, t_end=None, size=None):
    """TRELLIS.2 (local, own venv on A:; about 6 to 7 minutes): the cut-out piece as a textured mesh. The cut-out is the
    mask. views: more photos of the same piece, cut out, by side ({'back'|'left'|'right': RGBA}); the front photo alone
    leaves the generator to guess the other sides. t_end: the clock time by which the whole script must have answered (the
    extension stops waiting then); the generator and the fit share what is left. size: the piece's real W x D x H, whose
    proportions the generator then aims at. Returns (trimesh mesh with UVs, texture PNG
    path, the tool's answer)."""
    import subprocess
    import trimesh
    script = trellis_script()
    if not script:
        raise RuntimeError('TRELLIS.2 is not installed')
    d = os.path.join(job, 'trellis')
    os.makedirs(d, exist_ok=True)
    src, mask = os.path.join(d, 'in.png'), os.path.join(d, 'mask.png')
    img.convert('RGB').save(src)
    img.getchannel('A').save(mask)
    py = os.path.join(os.path.dirname(sys.executable), 'python.exe')  # pythonw has no stdout for the tool's JSON answer
    cmd = [py if os.path.isfile(py) else sys.executable, script, '--in', src, '--mask', mask, '--out-dir', d, '--name', 'piece', '--format', 'glb',
           '--decimate', str(int(faces)), '--texture-size', str(texture), '--seed', str(int(seed))]
    if low_vram:
        cmd.append('--low-vram')
    if pipeline:
        cmd += ['--pipeline-type', pipeline]
    if size:
        cmd += ['--size', *(str(float(x)) for x in size)]
    sides = {}
    for side, im in (views or {}).items():
        vs, vm = sides[side] = os.path.join(d, f'view_{side}.png'), os.path.join(d, f'view_{side}_mask.png')
        im.convert('RGB').save(vs)
        im.getchannel('A').save(vm)
        cmd += ['--view', side, vs, vm]
    flags = 0x08000000 if os.name == 'nt' else 0
    limit = 1100 + 550 * len(views or {})  # under the extension's own wait (1200 s + 600 a photo), so this one answers first
    t_stop = t_end - 200 - 40 * len(sides) if t_end else time.time() + limit  # 200 s kept for the fit (40 more a photo checked), or for TripoSR when this fails
    t_run = time.time()
    for attempt in (1, 2):
        left = memory_left_gb()
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace',
                             creationflags=flags)  # utf-8: the tool's progress bars are not cp1252
        try:
            so, se = p.communicate(timeout=max(60, t_stop - time.time()))
        except subprocess.TimeoutExpired:
            # the tool restarts itself in its own environment: the whole tree goes, or the model stays on the GPU
            if os.name == 'nt':
                subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True, creationflags=flags)
            else:
                p.kill()
            p.communicate()
            raise Plain(f'It gave no result in {round((time.time() - t_run) / 60)} minutes.')
        try:
            res = json.loads((so.strip().splitlines() or ['{}'])[-1])
        except ValueError:
            res = {}
        if res or attempt == 2 or t_stop - time.time() < 0.6 * limit:  # a second try only with time for a whole run
            break
        # no answer at all: its model loading died (seen about one start in three on this computer); once more
        print(f'TRELLIS.2 stopped without an answer (exit {p.returncode}); starting it once more', flush=True)
    # no answer and little memory (Windows ends the load with an access violation in torch_cpu.dll and no error text), or
    # the tool's own memory error
    died = not res and 'Traceback' not in (se or '') and left is not None and left < TRELLIS_GB
    if 'CUDA out of memory' in str(res.get('error')):
        raise Plain('The graphics card ran out of memory. Close other programs that use it (renders, other AI tools), then make it again.')
    if died or re.search('not enough memory|paging file|MemoryError|Unable to allocate|bad allocation', str(res.get('error')), re.I):
        print(f'TRELLIS.2 ran out of memory (exit {p.returncode}, {left} GB left before it started): {res.get("error") or (se or "")[-300:]}', flush=True)
        raise Plain(f'The PC was short of memory: {int(left or 0)} GB was left and TRELLIS.2 needs at least {TRELLIS_GB} GB. Close other programs, then make it again.'
                    if died else 'The PC ran out of memory. Close other programs, then make it again.')
    if not res.get('ok'):
        raise RuntimeError(res.get('error') or f'TRELLIS.2 failed (exit {p.returncode}): {(se or so)[-300:]}')
    mesh, tex = load_textured(res['files'][0])
    if mesh is None:
        raise RuntimeError('TRELLIS.2 gave no texture')
    # toward the photo by what it shows (studio3d.py in Blender): the generator's ground plate, pieces the photo's cut-out
    # does not show, colours off from the photo's. Kept as the generator made it when that cannot run, and said so.
    res['fit'] = {'done': False}
    try:
        fitted, note = studio3d_fit(res['files'][0], src, mask, d, timeout=max(30, min(900, t_end - time.time() - 20)) if t_end else 900, sides=sides)
        if fitted:
            m2, t2 = load_textured(fitted)
            if m2 is not None and len(m2.faces) >= 0.3 * len(mesh.faces):
                mesh, tex, res['fit'] = m2, t2, dict(note, done=True)
            else:
                res['fit']['why'] = 'the fitted model lost its texture or most of its faces: kept as generated'
        else:
            res['fit']['why'] = note
    except Exception as e:
        res['fit']['why'] = f'{type(e).__name__}: {e}'
    print(f"fit to photo: {res['fit']}", flush=True)
    tpath = os.path.join(d, 'texture.png')
    tex.convert('RGB').save(tpath)
    res['gloss'] = gloss(mesh, d)
    return mesh, tpath, res


def gloss(mesh, d):
    """The generator's own roughness and metal as grey images in d, for the SketchUp material's sheen:
    {'roughness': path, 'roughness_factor': 0..1, 'metallic': path or None, 'metallic_factor': 0..1}, or {} when the mesh
    has none. glTF keeps roughness in the green channel of one texture and metallic in the blue, on the colour texture's
    UVs, each times its factor. Without it a leather cushion is as dull as the wood beside it. The metal map goes only
    when something in it is metal, and as a map: one share for the whole piece would tint its wood with its steel."""
    mat = getattr(mesh.visual, 'material', None)
    mr = getattr(mat, 'metallicRoughnessTexture', None)
    if mr is None:
        return {}
    g, b = mr.convert('RGB').split()[1:]
    factor = lambda k: float(v) if (v := getattr(mat, k, None)) is not None else 1.0
    out = {'roughness': os.path.join(d, 'roughness.png'), 'roughness_factor': factor('roughnessFactor'), 'metallic': None, 'metallic_factor': factor('metallicFactor')}
    g.save(out['roughness'])
    if out['metallic_factor'] > 0 and np.asarray(b).max() > 12:
        out['metallic'] = os.path.join(d, 'metallic.png')
        b.save(out['metallic'])
    return out


def load_textured(path):
    """The largest mesh of a GLB with its UVs and base-colour texture: (mesh, PIL image), or (None, None) without them."""
    import trimesh
    scene = trimesh.load(path)
    geoms = list(scene.geometry.values()) if hasattr(scene, 'geometry') else [scene]
    mesh = max(geoms, key=lambda g: len(g.faces))
    tex = getattr(getattr(mesh.visual, 'material', None), 'baseColorTexture', None)
    if tex is None or getattr(mesh.visual, 'uv', None) is None:
        return None, None
    return mesh, tex


def studio3d_fit(glb, photo, mask, d, timeout=900, sides=None):
    """studio3d.py (beside trellis2_run.py) in a background Blender: parts split, ground plate off, fitted to the photo,
    joined again, written as piece_fit.glb. sides: the other photos the model was made from ({side: (photo, mask)}), each
    checked against the fitted model as well. Returns (path, what it did) or (None, why not)."""
    import glob
    import subprocess
    script = os.path.join(os.path.dirname(trellis_script() or ''), 'studio3d.py')
    blender = os.environ.get('ARCHITECT_AI_BLENDER') or (sorted(glob.glob(r'C:\Program Files\Blender Foundation\Blender *\blender.exe')) or [None])[-1]
    if not os.path.isfile(script) or not blender or not os.path.isfile(blender):
        return None, 'Blender or studio3d.py not found'
    out = os.path.join(d, 'fit')
    os.makedirs(out, exist_ok=True)
    ops = [{'op': 'repair'}, {'op': 'segment', 'by': 'loose', 'min_faces': 200}, {'op': 'normalize', 'size_mm': None},
           # front: the model was made from this photo, so the photo shows its front (a chair fits as well from behind)
           {'op': 'match', 'photo': photo, 'mask': mask, 'front': True, 'png_name': 'match_before.png'},
           {'op': 'fit_photo', 'photo': photo, 'mask': mask, 'front': True}, {'op': 'match', 'photo': photo, 'mask': mask, 'front': True},
           {'op': 'join'}, {'op': 'export', 'formats': ['glb'], 'name': 'piece_fit'},
           # the other photos last, each from its own side: a check only, after the model is written, so it cannot cost the fit
           *[{'op': 'match', 'photo': p_, 'mask': m_, 'side': k, 'png_name': f'match_{k}.png'} for k, (p_, m_) in (sides or {}).items()]]
    ops_file, report = os.path.join(out, 'ops.json'), os.path.join(out, 'report.json')
    with open(ops_file, 'w', encoding='utf-8') as fh:
        json.dump(ops, fh)
    subprocess.run([blender, '-b', '--factory-startup', '-P', script, '--', glb, out, '--ops', ops_file, '--report', report],
                   capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=0x08000000 if os.name == 'nt' else 0)
    if not os.path.isfile(report):
        return None, 'Blender wrote no report'
    with open(report, encoding='utf-8') as fh:
        rep = json.load(fh)
    st = {}
    for s_ in rep['steps']:
        if s_.get('ok'):
            st.setdefault(s_['op'], []).append(s_)
    if not st.get('export') or len(st.get('match', [])) < 2:  # a side photo's check that failed is left out, the fit stands
        return None, rep.get('error') or 'failed'
    fit, seg, m = st['fit_photo'][0], st['segment'][0], st['match']
    path = st['export'][0]['files']['glb']['path']
    return path, {'ground_removed': seg.get('ground_plates_removed', 0), 'parts_not_in_photo_removed': len(fit.get('removed', [])),
                  'colour_gain': fit.get('gain'), 'match_before': {k: m[0].get(k) for k in ('verdict', 'outline_percent', 'colour_off_percent')},
                  'match': {k: m[1].get(k) for k in ('verdict', 'outline_percent', 'colour_off_percent', 'differences', 'solid', 'view', 'light')}, 'match_png': m[1].get('png'),
                  'sides': {k: {x: s_.get(x) for x in ('verdict', 'outline_percent', 'colour_off_percent', 'view')} for k in (sides or {}) for s_ in m[2:] if str(s_.get('png')).endswith(f'match_{k}.png')}}


TRELLIS_TURN = 0.0  # radians about z that puts TRELLIS.2's camera side at -y (measured on a test GLB)


def trellis_to_sketchup(mesh, size):
    """A TRELLIS.2 GLB mesh (y up) -> SketchUp's frame (z up, front toward -y, standing on z = 0, centred) at W x D x H mm,
    keeping its UVs. The same facing rule as to_sketchup."""
    import trimesh
    mesh = mesh.copy()
    mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))  # y up -> z up
    mesh.apply_transform(trimesh.transformations.rotation_matrix(TRELLIS_TURN, [0, 0, 1]))
    mesh.apply_transform(trimesh.transformations.rotation_matrix(facing_turn(mesh.vertices), [0, 0, 1]))
    lo, hi = mesh.vertices.min(axis=0), mesh.vertices.max(axis=0)
    ext = np.maximum(hi - lo, 1e-9)
    s = np.array(size, dtype=np.float64) / ext
    v = (mesh.vertices - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]) * s
    return v, mesh.faces, np.asarray(mesh.visual.uv), {'scale': s.round(2).tolist(), 'raw_extent': ext.round(4).tolist()}


def open3d_decimate(mesh, faces):
    """Optional: Open3D's quadric decimation (+ floater removal) instead of trimesh's, only when FURNIMAKER_OPEN3D=1 and open3d imports in
    this environment (it is in the photo_match venv on A:, tools/ai_models/mesh_tools.py). Returns None otherwise, and the caller keeps trimesh."""
    if os.environ.get('FURNIMAKER_OPEN3D') != '1':
        return None
    try:
        import open3d as o3d
        import trimesh
        m = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(np.asarray(mesh.vertices, np.float64)), o3d.utility.Vector3iVector(np.asarray(mesh.faces, np.int32)))
        cl, n, _ = m.cluster_connected_triangles()
        cl, n = np.asarray(cl), np.asarray(n)
        m.remove_triangles_by_mask(n[cl] < 0.02 * n.max())
        m.remove_unreferenced_vertices()
        m = m.simplify_quadric_decimation(target_number_of_triangles=int(faces))
        return trimesh.Trimesh(np.asarray(m.vertices), np.asarray(m.triangles), process=False)
    except Exception:
        return None


def to_sketchup(mesh, size, faces, colours):
    """The raw mesh -> SketchUp's frame at the confirmed size: the largest connected piece kept, outward normals, z up and
    front toward -y, reduced to `faces` triangles, colours as `colours` materials, scaled to W x D x H mm."""
    import trimesh
    from scipy.spatial import cKDTree

    parts = mesh.split(only_watertight=False)
    if len(parts) > 1: # loose crumbs from the marching cubes: keep the pieces that matter (>= 2 % of the faces)
        big = [p for p in parts if len(p.faces) >= 0.02 * len(mesh.faces)]
        mesh = trimesh.util.concatenate(big or [max(parts, key=lambda p: len(p.faces))])
    # TripoSR's frame: z is up and the photo's camera sits on +x (measured 2026-11-13: an armchair's backrest came out
    # on -x); turning -90 about z puts the camera side at -y, SketchUp's front
    mesh.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [0, 0, 1]))
    # a three-quarter photo leaves the piece turned in the camera's frame: square its footprint to the axes (the
    # smallest bounding rectangle of the plan), keeping the turn under 45 degrees so the side nearest the camera is the front
    mesh.apply_transform(trimesh.transformations.rotation_matrix(facing_turn(mesh.vertices), [0, 0, 1]))
    if signed_volume(mesh) < 0: # outward normals, also on a mesh with holes
        mesh.invert()
    # the network's surface carries a fine ripple (its sampling grid): Taubin smoothing evens it without shrinking the piece
    trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=-0.53, iterations=12)
    src_v, src_c = mesh.vertices.copy(), np.asarray(mesh.visual.vertex_colors)[:, :3].astype(np.float64)
    if len(mesh.faces) > faces:
        mesh = open3d_decimate(mesh, faces) or mesh.simplify_quadric_decimation(face_count=int(faces))
    # colours: each kept vertex takes its nearest original vertex's colour; faces then become a few material regions
    near = cKDTree(src_v).query(mesh.vertices)[1]
    fc = src_c[near][mesh.faces].mean(axis=1)
    mats, labels = material_regions(mesh, fc, colours)
    lo, hi = mesh.vertices.min(axis=0), mesh.vertices.max(axis=0)
    ext = np.maximum(hi - lo, 1e-9)
    w, d, h = size
    s = np.array([w, d, h], dtype=np.float64) / ext
    v = (mesh.vertices - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]) * s
    return v, mesh.faces, labels, mats, {'scale': s.round(2).tolist(), 'raw_extent': ext.round(4).tolist()}


def signed_volume(mesh):
    """The signed volume of the triangles about their centroid: positive when the faces wind outward. Unlike
    trimesh's volume it needs no watertight mesh."""
    v = mesh.vertices - mesh.vertices.mean(axis=0)
    a, b, c = v[mesh.faces[:, 0]], v[mesh.faces[:, 1]], v[mesh.faces[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0)


def footprint_angle(xy):
    """The turn (radians, in [-pi/4, pi/4)) of the smallest-area rectangle round the plan points: rotating by minus it
    squares the footprint to the axes."""
    from scipy.spatial import ConvexHull
    h = xy[ConvexHull(xy).vertices]
    best = (np.inf, 0.0)
    for a, b in zip(h, np.roll(h, -1, axis=0)):
        ang = np.arctan2(b[1] - a[1], b[0] - a[0])
        ang = (ang + np.pi / 4) % (np.pi / 2) - np.pi / 4
        c, s = np.cos(-ang), np.sin(-ang)
        r = xy @ np.array([[c, s], [-s, c]])
        area = np.ptp(r[:, 0]) * np.ptp(r[:, 1])
        if area < best[0]:
            best = (area, ang)
    return best[1]


def facing_turn(v):
    """The turn (radians) about z that faces the piece front toward -y. A piece with a high back (a chair's or sofa's
    backrest, a bed's headboard): the plan centre of its top 20 % (above arms) lies off the middle, so that direction becomes the rear
    (+y). A piece without one (a table, a cabinet): its footprint is squared to the axes, the camera side kept as front."""
    lo, hi = v.min(axis=0), v.max(axis=0)
    top = v[v[:, 2] > lo[2] + 0.8 * (hi[2] - lo[2])]
    off = top[:, :2].mean(axis=0) - v[:, :2].mean(axis=0)
    if np.linalg.norm(off) > 0.08 * np.ptp(v[:, :2], axis=0).max():
        return np.pi / 2 - np.arctan2(off[1], off[0])
    return -footprint_angle(v[:, :2])


def smooth_labels(mesh, labels, k, rounds=8):
    """Face colours by majority of each face and its neighbours, a few rounds: speckle from photo glare and texture
    noise merges into whole areas (leather, wood) instead of a patchwork."""
    adj = mesh.face_adjacency
    for _ in range(rounds):
        votes = np.zeros((len(labels), k))
        np.add.at(votes, (np.arange(len(labels)), labels), 1.5) # a face keeps a little extra weight on its own colour
        np.add.at(votes, (adj[:, 0], labels[adj[:, 1]]), 1)
        np.add.at(votes, (adj[:, 1], labels[adj[:, 0]]), 1)
        labels = votes.argmax(1)
    return labels.tolist()


def material_regions(mesh, face_rgb, k, merge=12.0, island=0.015):
    """Face colours -> a few whole material regions, as a modeller paints parts (wood, fabric, metal), not as the photo's
    light and shade fall. Clusters in Lab with lightness counted at half (shading changes lightness far more than hue);
    clusters closer than `merge` merge; labels are smoothed over neighbours; any region under `island` of the area is
    absorbed by the neighbour it shares most edges with. Each material: its region's median hue at the lit side.
    Returns (rgb per material, label per face)."""
    import scipy.sparse as sp
    from scipy.sparse.csgraph import connected_components

    from furnimaker_design import clusters, to_lab, to_rgb
    lab = to_lab(face_rgb)
    w = lab * [0.5, 1.0, 1.0]
    centres, labels = clusters(w, min(k, len(w)))
    while len(centres) > 1: # merge the closest pair of materials while they are near one colour
        d = np.linalg.norm(centres[:, None] - centres[None], axis=-1) + np.eye(len(centres)) * 1e9
        i, j = np.unravel_index(np.argmin(d), d.shape)
        if d[i, j] > merge:
            break
        labels[labels == j] = i
        labels[labels > j] -= 1
        centres = np.array([w[labels == c].mean(0) for c in range(len(centres) - 1)])
    labels = np.asarray(smooth_labels(mesh, np.asarray(labels), len(centres), rounds=12))
    area = mesh.area_faces
    adj = mesh.face_adjacency
    for _ in range(4): # small islands join their neighbour
        same = adj[labels[adj[:, 0]] == labels[adj[:, 1]]]
        g = sp.coo_matrix((np.ones(len(same)), (same[:, 0], same[:, 1])), shape=(len(labels), len(labels)))
        n, comp = connected_components(g, directed=False)
        size = np.bincount(comp, weights=area, minlength=n) / area.sum()
        small = size < island
        if not small[comp].any():
            break
        cross = adj[comp[adj[:, 0]] != comp[adj[:, 1]]]
        votes = {}
        for a, b in np.vstack([cross, cross[:, ::-1]]):
            if small[comp[a]]:
                votes.setdefault(comp[a], {}).setdefault(labels[b], 0)
                votes[comp[a]][labels[b]] += 1
        for c, v in votes.items():
            labels[comp == c] = max(v, key=v.get)
    # a glare or shadow patch: a region enclosed by one other region, under 15 % of the area and of nearly its hue
    # (Lab a, b within 12) is that region's light and shade, not a part of its own (a wood frame round dark fabric stays)
    for _ in range(3):
        same = adj[labels[adj[:, 0]] == labels[adj[:, 1]]]
        g = sp.coo_matrix((np.ones(len(same)), (same[:, 0], same[:, 1])), shape=(len(labels), len(labels)))
        n, comp = connected_components(g, directed=False)
        size = np.bincount(comp, weights=area, minlength=n) / area.sum()
        cross = adj[comp[adj[:, 0]] != comp[adj[:, 1]]]
        around = {}
        for a, b in np.vstack([cross, cross[:, ::-1]]):
            around.setdefault(comp[a], set()).add(labels[b])
        merged = False
        for c, nb in around.items():
            if len(nb) != 1 or size[c] >= 0.15:
                continue
            (o,) = nb
            here, there = lab[comp == c], lab[labels == o]
            if np.hypot(*(np.median(here[:, 1:], axis=0) - np.median(there[:, 1:], axis=0))) < 12:
                labels[comp == c] = o
                merged = True
        if not merged:
            break
    used = np.unique(labels)
    labels = np.searchsorted(used, labels)
    mats = []
    for m in range(len(used)):
        px = lab[labels == m]
        mats.append(to_rgb([[np.percentile(px[:, 0], 65), np.median(px[:, 1]), np.median(px[:, 2])]])[0].tolist())
    return mats, labels.tolist()


def kmeans(x, k, iters=20, seed=1):
    """Plain k-means on colours (no scikit-learn): k centres, each face's centre index."""
    k = max(1, min(k, len(x)))
    rng = np.random.default_rng(seed)
    c = x[rng.choice(len(x), k, replace=False)]
    for _ in range(iters):
        lab = ((x[:, None, :] - c[None, :, :]) ** 2).sum(-1).argmin(1)
        new = np.array([x[lab == i].mean(0) if (lab == i).any() else c[i] for i in range(k)])
        if np.allclose(new, c):
            break
        c = new
    return c.clip(0, 255).round().astype(int).tolist(), lab.tolist()


def main(argv=None):
    for name in ('stdout', 'stderr'): # pythonw has no console: libraries that print progress must not fail
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, 'w', encoding='utf-8'))
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('photo')
    ap.add_argument('out')
    ap.add_argument('--size', type=float, nargs=3, required=True, metavar=('W', 'D', 'H'))
    ap.add_argument('--faces', type=int, default=25000)
    ap.add_argument('--colours', type=int, default=5)
    ap.add_argument('--seed', type=int, default=42, help='seed of the generator: another seed is another try at the same photo')
    ap.add_argument('--resolution', type=int, default=256)
    ap.add_argument('--crop', type=float, nargs=4, metavar=('X0', 'Y0', 'X1', 'Y1'))
    ap.add_argument('--occluder-box', type=float, nargs=4, action='append', metavar=('X0', 'Y0', 'X1', 'Y1'),
                    help='something in front of the piece, as a box in fractions of the whole photo; painted out first (repeatable)')
    ap.add_argument('--occluder', help='mask PNG (white = remove) of something crossing the piece; LaMa paints it out first (optional)')
    ap.add_argument('--view', nargs=2, action='append', metavar=('SIDE', 'PHOTO'),
                    help='another photo of the same piece, seen from its back, left or right (the main photo is its front)')
    ap.add_argument('--backend', choices=['auto', 'trellis', 'triposr'], default=os.environ.get('FURNIMAKER_BACKEND', 'auto'))
    ap.add_argument('--pipeline', choices=['512', '1024', '1024_cascade'], help='TRELLIS.2 pipeline (default 512 in low-VRAM mode)')
    ap.add_argument('--tsr', default=os.environ.get('FURNIMAKER_TSR', 'A:/SKETCHUP/FurniMaker/TripoSR'))
    a = ap.parse_args(argv)
    t0 = time.time()
    why = None
    try:
        if not all(50 <= x <= 4000 for x in a.size): # a furniture or decor piece, in mm
            raise ValueError(f'size {a.size} mm is not a furniture size (50-4000 each way)')
        if not 1000 <= a.faces <= 200000:
            raise ValueError('faces must be 1000-200000')
        img, how = prepare_image(a.photo, a.crop, {'boxes': a.occluder_box, 'mask': a.occluder})
        views = {}
        for side, photo in a.view or []:  # more photos of the same piece: each cut out the same way, whole picture
            if side not in ('back', 'left', 'right') or side in views:
                raise ValueError(f'--view {side}: back, left or right, each once')
            views[side] = prepare_image(photo)[0]
        job = os.path.dirname(os.path.abspath(a.out))
        out = None
        if a.backend in ('auto', 'trellis') and trellis_script():
            try:
                print(f'TRELLIS.2: about {"6 to 7" if not views else f"{7 + 3 * len(views)} to {9 + 4 * len(views)}"} minutes ({a.pipeline or "512, low VRAM"}'
                      f'{", " + str(1 + len(views)) + " photos" if views else ""})', flush=True)
                mesh, tex, res = trellis_mesh(img, job, a.faces, a.pipeline, low_vram=True, seed=a.seed, views=views, t_end=t0 + 1150 + 600 * len(views), size=a.size)  # always: without it the 1024 settings want over 21 GB and fail on a 16 GB card
                v, f, uv, st = trellis_to_sketchup(mesh, a.size)
                out = {'ok': True, 'verts': np.round(v, 2).tolist(), 'faces': f.tolist(), 'uv': np.round(uv, 5).tolist(), 'texture': tex,
                       'gloss': res.get('gloss') or {},
                       'face_mat': [0] * len(f), 'mats': [],
                       'stats': dict(st, raw_faces=len(f), faces=len(f), verts=len(v), device='cuda', cut_out=how, backend='trellis2', fit=res.get('fit'), views=['front', *views],
                                     trellis={k: res[k] for k in res if k.endswith('_s') or k in ('peak_vram_mb', 'pipeline_type', 'texture_size', 'drafts')},
                                     seconds=round(time.time() - t0, 1))}
            except Exception as e:
                if a.backend == 'trellis':
                    raise
                why = str(e) if isinstance(e, Plain) else "It stopped with an error, kept in the job's log."
                print(f'TRELLIS.2 failed ({type(e).__name__}: {e}); using TripoSR', flush=True)
        if out is None:
            if views:
                print('The extra photos are used by TRELLIS.2 only: this model is from the front photo alone', flush=True)
            mesh, device = photo_to_mesh(img, a.tsr, a.resolution)
            raw = len(mesh.faces)
            v, f, lab, mats, st = to_sketchup(mesh, a.size, a.faces, a.colours)
            out = {'ok': True, 'verts': np.round(v, 2).tolist(), 'faces': f.tolist(), 'face_mat': lab, 'mats': mats,
                   'stats': dict(st, raw_faces=raw, faces=len(f), verts=len(v), device=device, cut_out=how, backend='triposr', views=['front'], ignored_views=list(views), **({'trellis_why': why} if why else {}),
                                 seconds=round(time.time() - t0, 1))}
    except Exception as e: # the extension shows the reason
        out = {'ok': False, 'error': f'{type(e).__name__}: {e}' + (f' TRELLIS.2 did not finish either. {why}' if why else ''), 'stats': {'seconds': round(time.time() - t0, 1)}}
    tmp = a.out + '.part'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(out, fh)
    os.replace(tmp, a.out) # the extension sees the file only when it is complete
    return 0 if out['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
