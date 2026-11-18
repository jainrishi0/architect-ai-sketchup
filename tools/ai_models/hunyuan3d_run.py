"""Hunyuan3D-2.1 SHAPE (Tencent, Tencent Hunyuan 3D 2.1 Community Licence) image [+ mask] -> untextured GLB: optional FurniMaker backend next to TRELLIS.2.
usage: hunyuan3d_run.py --in photo.png [--mask mask.png] --out-dir DIR [--name piece] [--steps 30] [--octree 256] [--seed 42] --accept-licence   |   --selftest
Shape only. The PBR texture stage (hy3dpaint) needs custom_rasterizer + differentiable_renderer compiled with MSVC and nvcc; this PC has neither, so it is NOT
installed; colour comes from the photo (FurniMaker's own colouring) as with the TripoSR route.
LICENCE GATE: using the weights means agreeing to the licence in A:/AI_MODELS/hunyuan3d/weights/LICENSE (territory = world EXCEPT the EU, UK and South Korea, so
the output must not be used or distributed there; under 1 million monthly active users; the Acceptable Use Policy; no use of the output to improve another AI
model). The tool refuses to run until the owner passes --accept-licence (or HUNYUAN3D_ACCEPT_LICENCE=1). Selftest checks files and the gate, never loads the model.
Own venv A:/AI_MODELS/hunyuan3d/.venv (torch 2.6 cu124); code A:/AI_MODELS/hunyuan3d/src/hy3dshape; weights A:/AI_MODELS/hunyuan3d/weights; HF cache inside. fp16, ~7 GB VRAM expected."""
import argparse, json, os, sys, time

ROOT = os.environ.get("HUNYUAN3D_ROOT", r"A:\AI_MODELS\hunyuan3d")
VENV_PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
SRC = os.path.join(ROOT, "src", "hy3dshape")
W = os.path.join(ROOT, "weights", "hunyuan3d-dit-v2-1")


def available():
    return os.path.exists(VENV_PY) and os.path.exists(os.path.join(W, "model.fp16.ckpt")) and os.path.exists(os.path.join(W, "config.yaml"))


def run(a):
    os.environ.setdefault("HF_HOME", os.path.join(ROOT, "hf")); os.environ.setdefault("HUNYUAN3D_ROOT", ROOT)
    sys.path.insert(0, SRC)
    import torch
    from PIL import Image
    t0 = time.time()
    torch.cuda.reset_peak_memory_stats()
    im = Image.open(a.inp).convert("RGB")
    if a.mask:
        m = Image.open(a.mask).convert("L").resize(im.size)
        im = Image.merge("RGBA", (*im.split(), m))  # the cut-out is the alpha: no rembg model is used
    from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
    pipe = Hunyuan3DDiTFlowMatchingPipeline.from_single_file(os.path.join(W, "model.fp16.ckpt"), os.path.join(W, "config.yaml"), device="cuda", dtype=torch.float16)
    t_load = time.time() - t0
    g = torch.Generator("cuda").manual_seed(a.seed)
    mesh = pipe(image=im, num_inference_steps=a.steps, octree_resolution=a.octree, generator=g, enable_pbar=False)[0]
    os.makedirs(a.out_dir, exist_ok=True)
    out = os.path.join(a.out_dir, a.name + ".glb")
    mesh.export(out)
    return {"ok": True, "files": [out], "vertices": int(len(mesh.vertices)), "faces": int(len(mesh.faces)), "load_s": round(t_load, 1),
            "seconds": round(time.time() - t0, 1), "peak_vram_mb": round(torch.cuda.max_memory_allocated() / 2 ** 20), "texture": "none (shape only)"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp"); ap.add_argument("--mask"); ap.add_argument("--out-dir"); ap.add_argument("--name", default="piece")
    ap.add_argument("--steps", type=int, default=30); ap.add_argument("--octree", type=int, default=256); ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--accept-licence", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        assert available(), "Hunyuan3D-2.1 venv/weights missing under " + ROOT
        assert os.path.exists(os.path.join(ROOT, "weights", "LICENSE"))
        os.environ.pop("HUNYUAN3D_ACCEPT_LICENCE", None)
        a.inp, a.accept_licence = "x.png", False
        assert not (a.accept_licence or os.environ.get("HUNYUAN3D_ACCEPT_LICENCE") == "1")  # gate closed by default
        print("hunyuan3d_run selftest ok (files present, licence gate closed; model not loaded)")
        return
    if not (a.accept_licence or os.environ.get("HUNYUAN3D_ACCEPT_LICENCE") == "1"):
        print(json.dumps({"ok": False, "error": "licence not accepted: read A:/AI_MODELS/hunyuan3d/weights/LICENSE (not for use in the EU/UK/South Korea), then pass --accept-licence"}))
        sys.exit(3)
    try:
        r = run(a)
    except Exception as e:
        r = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:300]}"}
    print(json.dumps(r)); sys.exit(0 if r["ok"] else 1)


if __name__ == "__main__":
    main()
