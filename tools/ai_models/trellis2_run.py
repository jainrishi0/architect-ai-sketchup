"""TRELLIS.2 (Microsoft, MIT) image [+ mask] -> textured GLB/OBJ, headless, local GPU. usage:
  trellis2_run.py --in photo.png [--mask mask.png] --out-dir DIR [--name item] [--format glb|obj|both]
                  [--low-vram] [--pipeline-type 512|1024|1024_cascade] [--texture-size 2048] [--decimate 300000] [--seed 42]
                  [--size W D H]   the piece's real size: its rough model is drawn again until it has these proportions (nearest_draft)
  trellis2_run.py --selftest [--no-gpu-run]   (shim + imports + file-size check, TRELLIS2_FULL_HASH=1 adds sha256; runs one example if DINOv3 is in place)
Writes DIR/<name>.glb (PBR: base colour, metallic-roughness, PNG textures) and/or DIR/<name>.obj+.mtl+.png; prints one JSON
object as the last stdout line: ok, files, vertices, faces, seconds per stage, peak_vram_mb. Exit 2 = DINOv3 file missing.
Everything lives in A:\\AI_MODELS\\trellis2 (own venv, HF/Torch/TMP/pip caches inside). Mask: white = object (any size, resized).
Licences: weights MIT; DINOv3 = Meta DINOv3 License (commercial OK, owner downloads); background removal uses BiRefNet (MIT),
NOT briaai/RMBG-2.0 (CC BY-NC); nvdiffrast/nvdiffrec (non-commercial) are NOT installed, _uvraster.py replaces the UV bake calls."""
import argparse, hashlib, json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _common import emit

ROOT = os.environ.get("TRELLIS2_ROOT", r"A:\AI_MODELS\trellis2")
VENV_PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
W = os.path.join(ROOT, "weights")
MODEL = os.path.join(W, "trellis2-4b")
SS_DEC = os.path.join(W, "trellis-image-large", "ckpts", "ss_dec_conv3d_16l8_fp16")
DINO = os.environ.get("TRELLIS2_DINO_DIR", os.path.join(W, "dinov3", "dinov3-vitl16-pretrain-lvd1689m"))
BIREF = os.path.join(W, "birefnet")
CFG = "pipeline_local.json"
DINO_FILES = ["config.json", "model.safetensors", "preprocessor_config.json"]
DINO_URL = "https://huggingface.co/facebook/dinov3-vitl16-pretrain-lvd1689m"


def env():
    e = dict(os.environ)
    e.update(HF_HOME=os.path.join(ROOT, "hf"), HF_HUB_CACHE=os.path.join(ROOT, "hf", "hub"), TORCH_HOME=os.path.join(ROOT, "torch"),
             TMP=os.path.join(ROOT, "tmp"), TEMP=os.path.join(ROOT, "tmp"), PIP_CACHE_DIR=os.path.join(ROOT, "pip_cache"),
             HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_OFFLINE="1", PYTHONNOUSERSITE="1", OPENCV_IO_ENABLE_OPENEXR="1",
             ATTN_BACKEND="xformers", SPARSE_ATTN_BACKEND="xformers")  # sparse attn: xformers (BSD-3), no flash_attn on Windows
    return e


def reexec_in_venv():
    if os.path.normcase(os.path.abspath(sys.executable)) == os.path.normcase(VENV_PY):
        return
    if not os.path.exists(VENV_PY):
        emit({"ok": False, "tool": "trellis2", "error": "venv missing: " + VENV_PY}, 1)
    sys.exit(subprocess.call([VENV_PY, os.path.abspath(sys.argv[0])] + sys.argv[1:], env=env()))


def setup_paths():
    for k, v in env().items():
        if k.startswith(("HF_", "TORCH", "TMP", "TEMP", "PYTORCH", "OPENCV", "ATTN", "SPARSE")):
            os.environ[k] = v
    sys.path.insert(0, os.path.join(ROOT, "src", "official"))  # trellis2 package (microsoft/TRELLIS.2, MIT)
    import _uvraster
    _uvraster.install()  # only if real nvdiffrast is absent


def dino_missing():
    return [f for f in DINO_FILES if not os.path.isfile(os.path.join(DINO, f))]


def write_local_config():
    """Official pipeline.json with every model path pointed at local folders (no network, no RMBG-2.0)."""
    src = json.load(open(os.path.join(MODEL, "pipeline.json"), encoding="utf-8"))
    a = src["args"]
    a["models"]["sparse_structure_decoder"] = "../trellis-image-large/ckpts/ss_dec_conv3d_16l8_fp16"
    a["image_cond_model"]["args"]["model_name"] = DINO
    a["rembg_model"] = {"name": "BiRefNet", "args": {"model_name": BIREF}}
    json.dump(src, open(os.path.join(MODEL, CFG), "w", encoding="utf-8"), indent=2)


def load_input(inp, mask):
    from PIL import Image
    im = Image.open(inp).convert("RGB")
    if mask:
        m = Image.open(mask).convert("L").resize(im.size, Image.Resampling.LANCZOS)
        im.putalpha(m)
    elif Image.open(inp).mode == "RGBA":
        im = Image.open(inp)
    return im


SIDES = ("front", "back", "left", "right")


def view_weights(x_t, names, temp=2.0):
    """How much each named photo (front, back, left, right) steers each point of the model being sampled. One weight tensor
    per name, summing to 1. x_t is the dense structure grid (B, C, D, H, W): a soft split by the side of the object the point
    lies on. Or a sparse latent with .coords (N, 4), where the object's cells are known: a split by which photo sees the cell
    first, so the two faces of a thin part (a back rest: cushion in front, panel behind) each follow their own photo, which a
    split by position cannot do (the whole back rest lies in the back half)."""
    import torch
    if hasattr(x_t, "coords"):
        c = x_t.coords.long()
        r = int(c[:, 1:].max()) + 1

        def order(along, a, b):  # -1 (first cell met from the low side of the axis) .. +1 (first met from the high side), per cell
            line = (c[:, 0] * r + c[:, a]) * r + c[:, b]  # the cells on one line through the object, per batch item
            idx = torch.argsort(line * r + c[:, along])
            ls = line[idx]
            start = torch.ones_like(ls, dtype=torch.bool)
            start[1:] = ls[1:] != ls[:-1]
            first = torch.cummax(torch.where(start, torch.arange(len(ls), device=ls.device), torch.zeros_like(ls)), 0).values
            rank = torch.arange(len(ls), device=ls.device) - first
            size = torch.zeros_like(ls).scatter_add_(0, torch.cumsum(start.long(), 0) - 1, torch.ones_like(ls))[torch.cumsum(start.long(), 0) - 1]
            out = torch.empty(len(ls), device=ls.device)
            out[idx] = (2 * rank - size + 1).float() / size.float()
            return out

        x, y = order(1, 2, 3), order(2, 1, 3)
        temp, shape = temp * 2, (-1, 1)  # sharper: a cell is in front or it is not
    else:
        d, h = x_t.shape[2], x_t.shape[3]
        x = torch.linspace(-1, 1, d, device=x_t.device).view(1, 1, d, 1, 1).expand(1, 1, d, h, 1)
        y = torch.linspace(-1, 1, h, device=x_t.device).view(1, 1, 1, h, 1).expand(1, 1, d, h, 1)
        shape = (1, 1, d, h, 1)
    # TRELLIS.2's own frame (cells are x, y, z; the grid's dims the same): x across, y deep with the front at its low end,
    # z up. Seen from the front, the piece's right-hand side is at high x
    # Measured on real furniture (a wood and leather armchair, 2026-12-22): with these sides the back of a two-photo model
    # matches the real back (wood panel 0.87 against 0.65 from the front photo alone) and the model faces as a one-photo
    # model does. A toy chair built from boxes came out broken with them: it is not what the generator was trained on.
    side = {"front": -y, "back": y, "right": x, "left": -x}
    w = torch.softmax(torch.stack([side[k].reshape(-1) for k in names], 0) * temp, 0)
    return [w[i].reshape(shape).to(x_t.feats.dtype if hasattr(x_t, "feats") else x_t.dtype) for i in range(len(names))]


class MultiView:
    """A flow model that answers for several photos of one piece at once: asked with the front photo's features, it asks
    the real model once per photo and blends the answers by side (view_weights). Any other features (the empty ones of
    the guidance) pass straight through, so the samplers and their guidance work unchanged."""

    def __init__(self, model, conds, names, calls, temp=2.0):
        self.__dict__.update(model=model, conds=conds, names=names, calls=calls, temp=temp)

    def __getattr__(self, k):
        return getattr(self.__dict__["model"], k)

    def __getitem__(self, i):  # the pipeline reads flow_model[0].in_channels from anything that is not an nn.Module
        return self

    def __call__(self, x_t, t, cond, *a, **k):
        conds = self.conds.get(id(cond))
        if conds is None:
            return self.model(x_t, t, cond, *a, **k)
        self.calls[0] += 1
        acc = first = None
        for c, w in zip(conds, view_weights(x_t, self.names, self.temp)):
            p = self.model(x_t, t, c, *a, **k)
            first = p if first is None else first
            f = (p.feats if hasattr(p, "feats") else p) * w
            acc = f if acc is None else acc + f
        return first.replace(feats=acc) if hasattr(first, "feats") else acc


class LazyModels(dict):
    """pipe.models that reads each model from disk when a stage first asks for it and lets go of it when another is asked
    for. The pipeline loads all eight up front and keeps them in float32 on the CPU between stages: about 23 to 29 GB of
    memory, and with the PC's memory nearly full Windows ends that load (access violation in torch_cpu.dll, no error text).
    A cascade type still holds three at once (both shape flow models, then the shape decoder).
    wrap(name, model): what the stage gets in place of the model (run_multiview). device: where a loaded model goes when
    the pipeline does not move it itself (not low_vram)."""

    def __init__(self, paths, root):
        super().__init__()
        self.paths, self.root, self.wrap, self.device = paths, root, None, None
        self.keep = False  # True: a model asked for next joins the ones in memory (nearest_draft uses two in turn)

    def __contains__(self, k):
        return k in self.paths

    def __getitem__(self, k):
        if not dict.__contains__(self, k):
            import gc
            import torch
            from trellis2 import models
            if not self.keep:
                dict.clear(self)  # a stage still running keeps its own model alive; the rest goes
            gc.collect()
            local = f"{self.root}/{self.paths[k]}"
            # building a model draws its starting weights from the random generator pipe.run has just seeded: kept apart,
            # so a seed gives the same noise as when the models were built before the run
            with torch.random.fork_rng(devices=[]):
                m = models.from_pretrained(local if os.path.isfile(local + ".safetensors") else self.paths[k])
            dict.__setitem__(self, k, m.eval().to(self.device) if self.device else m.eval())
        m = dict.__getitem__(self, k)
        return self.wrap(k, m) if self.wrap else m


DRAFTS, DRAFT_S = 6, 150  # rough models drawn at most, and no new one this many seconds after the first


def off_size(coords, size):
    """How far a rough model (its occupied cells: x width, y depth, z height, 64 a side) is from the proportions of the
    size asked (W, D, H): (width error, depth error, the width error that is near enough), each against the height, in
    cells of the shorter of the two sides. That side reads about a cell too wide (its border cells are partly filled)."""
    if not len(coords):
        return 99.0, 99.0, 0.0  # an empty draft: never the nearest
    w, d, h = (float(v) for v in coords[:, 1:].max(0).values - coords[:, 1:].min(0).values + 1)

    def off(a, ratio):
        short, want = (a, h * ratio) if ratio <= 1 else (h, a / ratio)
        return abs(short - 1 - want), min(2.5, max(1.0, 0.05 * want))
    wide, near = off(w, size[0] / size[2])
    return wide, off(d, size[1] / size[2])[0], near


def nearest_draft(pipe, size, T):
    """pipe.sample_sparse_structure for a piece whose real size is known: the rough model is drawn again until its width
    against its height is the one asked for (at most DRAFTS times), and the nearest goes on to the detail stages. The piece
    is stretched to its real size in the end, and an armchair drawn 11 % too narrow came out with its seat 70 mm and its
    arms 93 mm too low. Measured on eight drafts of it against photos of its four sides: the width error goes with the fit
    (-0.93), the depth error does not, so depth only decides between equals. The first draft is the one drawn without
    this: a piece that comes out right is the same as before, in the same time."""
    import torch
    plain = pipe.sample_sparse_structure

    def sample(cond, resolution, *a, **k):
        tried, t0, first = [], time.time(), None
        pipe.models.keep = True
        try:
            while not tried or (tried[-1][0] > tried[-1][2] and len(tried) < DRAFTS and time.time() - first < DRAFT_S):
                c = plain(cond, 64, *a, **k)
                tried.append((*off_size(c, size), c))
                first = first or time.time()  # loading the model belongs to the first draft, not to the time for more
        finally:
            pipe.models.keep = False
        best = len(tried) - 1 if tried[-1][0] <= tried[-1][2] else min(range(len(tried)), key=lambda i: tried[i][0] + tried[i][1] / 4)
        T["drafts"] = {"drawn": len(tried), "used": best + 1, "cells_off": [round(x[0], 1) for x in tried], "seconds": round(time.time() - t0, 1)}
        c = tried[best][3]
        return torch.unique(torch.cat([c[:, :1], c[:, 1:] // (64 // resolution)], 1), dim=0)  # the pipeline's own pooling, on cells

    return sample


def run_multiview(pipe, images, seed, ptype):
    """pipe.run for several photos of one piece: images = {'front': image, 'back'|'left'|'right': image, ...}, front first.
    The pipeline runs as it is for the front photo; its flow models are wrapped (MultiView) for the run."""
    names = list(images)
    pre = {k: pipe.preprocess_image(im) for k, im in images.items()}
    conds, keep, calls, get = {}, [], [0], pipe.get_cond

    def get_cond(image, resolution, include_neg_cond=True):
        out = get(image, resolution, include_neg_cond)
        conds[id(out["cond"])] = [out["cond"]] + [get([pre[k]], resolution, False)["cond"] for k in names[1:]]
        keep.append(out["cond"])  # alive for the run: its id is the key
        return out

    try:
        pipe.get_cond = get_cond
        pipe.models.wrap = lambda k, m: MultiView(m, conds, names, calls) if "flow_model" in k else m
        mesh = pipe.run(pre["front"], seed=seed, pipeline_type=ptype, preprocess_image=False)[0]
    finally:
        pipe.models.wrap = None
        del pipe.get_cond
    if not calls[0]:
        raise RuntimeError("the extra photos were not used: the flow models never saw the front photo's features")
    return mesh


def generate(a, im):
    import torch
    from trellis2.pipelines import Trellis2ImageTo3DPipeline
    import o_voxel
    T = {}
    t0 = time.time()
    write_local_config()
    ptype = a.pipeline_type or ("512" if a.low_vram else "1024_cascade")
    names, Trellis2ImageTo3DPipeline.model_names_to_load = Trellis2ImageTo3DPipeline.model_names_to_load, []  # none up front: LazyModels
    try:
        pipe = Trellis2ImageTo3DPipeline.from_pretrained(MODEL, CFG)
    finally:
        Trellis2ImageTo3DPipeline.model_names_to_load = names
    pipe.low_vram = bool(a.low_vram) or pipe.low_vram
    pipe.models = LazyModels({k: v for k, v in pipe._pretrained_args["models"].items() if k in names}, MODEL)
    pipe.cuda()
    pipe.models.device = None if pipe.low_vram else pipe.device
    T["load_s"] = round(time.time() - t0, 1)
    torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    views = getattr(a, "views", None)
    if getattr(a, "size", None):
        pipe.sample_sparse_structure = nearest_draft(pipe, a.size, T)
    mesh = run_multiview(pipe, {"front": im, **views}, a.seed, ptype) if views else pipe.run(im, seed=a.seed, pipeline_type=ptype)[0]
    torch.cuda.synchronize()
    T["generate_s"] = round(time.time() - t0, 1)
    peak_gen = torch.cuda.max_memory_allocated() / 2**20
    t0 = time.time()
    tex = a.texture_size or 2048
    glb = o_voxel.postprocess.to_glb(
        vertices=mesh.vertices, faces=mesh.faces, attr_volume=mesh.attrs, coords=mesh.coords, attr_layout=mesh.layout,
        voxel_size=mesh.voxel_size, aabb=[[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]], decimation_target=a.decimate,
        texture_size=tex, remesh=True, remesh_band=1, remesh_project=0, verbose=False)
    torch.cuda.synchronize()
    T["bake_s"] = round(time.time() - t0, 1)
    T["peak_vram_mb"] = round(max(peak_gen, torch.cuda.max_memory_allocated() / 2**20))
    T["pipeline_type"], T["texture_size"], T["views"] = ptype, tex, ["front", *(views or {})]
    return glb, T


def export(glb, out_dir, name, fmt):
    os.makedirs(out_dir, exist_ok=True)
    files = []
    if fmt in ("glb", "both"):
        p = os.path.join(out_dir, name + ".glb")
        glb.export(p, extension_webp=False)
        files.append(p)
    if fmt in ("obj", "both"):
        p = os.path.join(out_dir, name + ".obj")
        glb.export(p)
        files.append(p)
    return files


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def selftest(no_gpu_run):
    reexec_in_venv()
    setup_paths()
    import torch
    r = {"ok": True, "tool": "trellis2", "checks": {}}
    import _uvraster
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    r["checks"]["uvraster"] = _uvraster.selftest(dev)
    for m in ("o_voxel", "cumesh", "flex_gemm", "trellis2"):
        __import__(m)
    r["checks"]["imports"] = "o_voxel cumesh flex_gemm trellis2 ok"
    r["checks"]["nvdiffrast_is_shim"] = "nvdiffrast" in sys.modules and getattr(sys.modules["nvdiffrast"], "__file__", None) is None
    man = json.load(open(os.path.join(ROOT, "manifest.json"), encoding="utf-8"))
    bad = []
    for f in man["files"]:
        p = os.path.join(ROOT, f["path"])
        if not os.path.isfile(p) or os.path.getsize(p) != f["bytes"] or (os.environ.get("TRELLIS2_FULL_HASH") and sha256(p) != f["sha256"]):
            bad.append(f["path"])
    r["checks"]["manifest_files_bad"] = bad
    # several photos of one piece: the weights of the sides sum to 1 and favour their own side; the wrapped model blends
    # by them and lets other features through untouched
    grid = torch.zeros(1, 2, 4, 4, 4)
    wf, wb = view_weights(grid, ["front", "back"])
    assert torch.allclose(wf + wb, torch.ones_like(wf)) and wf[0, 0, 0, 0, 0] > 0.9 and wb[0, 0, 0, -1, 0] > 0.9  # front: low y
    wl, wr = view_weights(grid, ["left", "right"])
    assert wr[0, 0, -1, 0, 0] > 0.9 and wl[0, 0, 0, 0, 0] > 0.9  # right: high x
    # a thin panel in the back half, 3 cells thick: its front layer follows the front photo, its back layer the back photo
    panel = argparse.Namespace(coords=torch.tensor([[0, xx, yy, zz] for yy in (2, 3, 4) for xx in range(4) for zz in range(4)]), feats=torch.zeros(48, 1))
    pf, pb = view_weights(panel, ["front", "back"])
    assert pf[:16].min() > 0.9 and pb[32:].min() > 0.9 and abs(float(pf[16:32].mean()) - 0.5) < 0.01
    arm = argparse.Namespace(coords=torch.tensor([[0, xx, yy, zz] for xx in (2, 3, 4) for yy in range(4) for zz in range(4)]), feats=torch.zeros(48, 1))
    pl, pr = view_weights(arm, ["left", "right"])  # the same panel turned: its low-x layer is the left side, its high-x layer the right
    assert pl[:16].min() > 0.9 and pr[32:].min() > 0.9
    # the rough model nearest the size asked: boxes of known width, 64 cells high, in place of the generator; 51.3 cells wide is right
    def box(w):
        occ = torch.zeros(1, 1, 64, 64, 64, dtype=torch.bool)
        occ[0, 0, 5:5 + w, 2:63, :] = True
        return occ
    for widths, used, drawn in (([50, 9, 9], 1, 1), ([46, 48, 48, 50, 9], 4, 4), ([46, 48, 44, 40, 30, 20, 50], 2, 6)):  # right at once, on the 4th, never
        turn, T = iter(widths), {}
        pipe = type("Pipe", (), {"models": type("Models", (), {"keep": False})(), "sample_sparse_structure": lambda self, cond, res, *a: torch.argwhere(box(next(turn)))[:, [0, 2, 3, 4]].int()})()
        got = nearest_draft(pipe, (802, 965, 1000), T)({}, 32)
        want = torch.argwhere(torch.nn.functional.max_pool3d(box(widths[used - 1]).float(), 2, 2, 0) > 0.5)[:, [0, 2, 3, 4]].int()  # as the pipeline pools it
        assert (T["drafts"]["used"], T["drafts"]["drawn"], pipe.models.keep) == (used, drawn, False) and got.dtype == want.dtype and torch.equal(got, want), T
    wide = torch.argwhere(torch.ones(1, 1, 64, 27, 25))[:, [0, 2, 3, 4]].int()  # a sofa: longer than high, measured on its height
    assert [round(v, 1) for v in off_size(wide, (2100, 900, 820))] == [1.0, 0.6, 1.2], off_size(wide, (2100, 900, 820))
    assert off_size(wide[:0], (1, 1, 1))[0] == 99.0  # an empty draft is refused, not an error
    fc, bc, other, calls = torch.ones(1), torch.ones(1) * 3, torch.ones(1) * 9, [0]
    mv = MultiView(lambda x, t, c, **k: torch.ones_like(x) * c, {id(fc): [fc, bc]}, ["front", "back"], calls)
    got = mv(grid, 0, fc)
    assert calls[0] == 1 and abs(float(got[0, 0, 0, 0, 0]) - 1) < 0.2 and abs(float(got[0, 0, 0, -1, 0]) - 3) < 0.2 and float(mv(grid, 0, other).mean()) == 9
    r["checks"]["multiview"] = "weights and blending ok"
    miss = dino_missing()
    r["checks"]["dinov3_missing"] = miss
    if bad:
        r["ok"] = False
    if miss:
        r.update(ok=False, action=f"Owner: accept terms at {DINO_URL} then download {', '.join(DINO_FILES)} into {DINO}")
        emit(r, 2)
    if not no_gpu_run and dev == "cuda":
        ex = [os.path.join(ROOT, "src", "official", "assets", "example_image", n) for n in sorted(os.listdir(os.path.join(ROOT, "src", "official", "assets", "example_image")))]
        from PIL import Image
        png = os.path.join(ROOT, "tmp", "selftest_in.png")
        Image.open(ex[0]).convert("RGB").save(png)
        out = os.path.join(ROOT, "out", "selftest")
        glb, T = generate(argparse.Namespace(low_vram=True, pipeline_type=None, texture_size=1024, decimate=100000, seed=1), load_input(png, None))
        r["checks"]["example_run"] = dict(T, files=export(glb, out, "selftest", "glb"))
    emit(r, 0 if r["ok"] else 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp")
    ap.add_argument("--mask")
    ap.add_argument("--view", nargs="+", action="append", metavar="SIDE IMAGE [MASK]",
                    help="another photo of the same piece: back, left or right, its picture and (optional) its mask; --in is the front")
    ap.add_argument("--out-dir")
    ap.add_argument("--name", default="model")
    ap.add_argument("--format", default="glb", choices=["glb", "obj", "both"])
    ap.add_argument("--low-vram", action="store_true")
    ap.add_argument("--pipeline-type", choices=["512", "1024", "1024_cascade", "1536_cascade"])
    ap.add_argument("--texture-size", type=int)
    ap.add_argument("--decimate", type=int, default=300000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--size", type=float, nargs=3, metavar=("W", "D", "H"), help="the piece's real width, depth and height, any unit")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--no-gpu-run", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest(a.no_gpu_run)
        return
    if not a.inp or not a.out_dir:
        ap.error("--in and --out-dir are required")
    if a.size and min(a.size) <= 0:
        ap.error("--size: width, depth and height above 0")
    reexec_in_venv()
    try:
        miss = dino_missing()
        if miss:
            emit({"ok": False, "tool": "trellis2", "error": f"DINOv3 missing {miss} in {DINO}; accept terms at {DINO_URL} and download them"}, 2)
        setup_paths()
        a.views = {}
        for v in a.view or []:
            if len(v) not in (2, 3) or v[0] not in SIDES[1:] or v[0] in a.views:
                raise ValueError(f"--view {' '.join(v)}: one of back, left, right (each once), a picture and an optional mask")
            a.views[v[0]] = load_input(v[1], v[2] if len(v) == 3 else None)
        glb, T = generate(a, load_input(a.inp, a.mask))
        files = export(glb, a.out_dir, a.name, a.format)
        emit({"ok": True, "tool": "trellis2", "files": files, "vertices": int(len(glb.vertices)), "faces": int(len(glb.faces)), **T})
    except Exception as e:
        emit({"ok": False, "tool": "trellis2", "error": f"{type(e).__name__}: {e}"}, 1)


if __name__ == "__main__":
    main()
