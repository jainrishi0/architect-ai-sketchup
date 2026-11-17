"""TRELLIS.2 (Microsoft, MIT) image [+ mask] -> textured GLB/OBJ, headless, local GPU. usage:
  trellis2_run.py --in photo.png [--mask mask.png] --out-dir DIR [--name item] [--format glb|obj|both]
                  [--low-vram] [--pipeline-type 512|1024|1024_cascade] [--texture-size 2048] [--decimate 300000] [--seed 42]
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


def generate(a, im):
    import torch
    from trellis2.pipelines import Trellis2ImageTo3DPipeline
    import o_voxel
    T = {}
    t0 = time.time()
    write_local_config()
    pipe = Trellis2ImageTo3DPipeline.from_pretrained(MODEL, CFG)
    pipe.low_vram = bool(a.low_vram) or pipe.low_vram
    pipe.cuda()
    T["load_s"] = round(time.time() - t0, 1)
    torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    ptype = a.pipeline_type or ("512" if a.low_vram else "1024_cascade")
    mesh = pipe.run(im, seed=a.seed, pipeline_type=ptype)[0]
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
    T["pipeline_type"], T["texture_size"] = ptype, tex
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
    ap.add_argument("--out-dir")
    ap.add_argument("--name", default="model")
    ap.add_argument("--format", default="glb", choices=["glb", "obj", "both"])
    ap.add_argument("--low-vram", action="store_true")
    ap.add_argument("--pipeline-type", choices=["512", "1024", "1024_cascade", "1536_cascade"])
    ap.add_argument("--texture-size", type=int)
    ap.add_argument("--decimate", type=int, default=300000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--no-gpu-run", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest(a.no_gpu_run)
        return
    if not a.inp or not a.out_dir:
        ap.error("--in and --out-dir are required")
    reexec_in_venv()
    try:
        miss = dino_missing()
        if miss:
            emit({"ok": False, "tool": "trellis2", "error": f"DINOv3 missing {miss} in {DINO}; accept terms at {DINO_URL} and download them"}, 2)
        setup_paths()
        glb, T = generate(a, load_input(a.inp, a.mask))
        files = export(glb, a.out_dir, a.name, a.format)
        emit({"ok": True, "tool": "trellis2", "files": files, "vertices": int(len(glb.vertices)), "faces": int(len(glb.faces)), **T})
    except Exception as e:
        emit({"ok": False, "tool": "trellis2", "error": f"{type(e).__name__}: {e}"}, 1)


if __name__ == "__main__":
    main()
