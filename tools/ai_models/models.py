"""Model manager for ArchitectAI local AI models.
  models.py status [--verify]   JSON: what is installed (size check; --verify re-hashes sha256) + GPU free?
  models.py scan                hash files, compare with Hugging Face published LFS sha256, rewrite manifest.json
Manifest: A:\\SKETCHUP\\ArchitectAI Models\\ai_models\\manifest.json"""
import hashlib, json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import ROOT, MANIFEST, VENV_PY, emit, gpu_status

SDXL_FILES = ["text_encoder/model.fp16.safetensors", "text_encoder_2/model.fp16.safetensors",
              "unet/diffusion_pytorch_model.fp16.safetensors", "vae/diffusion_pytorch_model.fp16.safetensors"]
# name, role, files (relative to ROOT), hf_repo (+ repo-relative file names) or None, licence, source, device, notes
REGISTRY = [
    dict(name="realesrgan-x4plus", role="upscaler", files=["weights/RealESRGAN_x4plus.pth"], hf=None,
         licence="BSD-3-Clause", source="https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth",
         device="cuda|cpu", required=False,
         notes="no published checksum; sha256 recorded from the official release download (identical to the copy already in FurniMaker). Run via tools/ai_models/upscale.py"),
    dict(name="depth-anything-v2-small", role="depth", files=["hf/Depth-Anything-V2-Small-hf/model.safetensors"],
         hf=("depth-anything/Depth-Anything-V2-Small-hf", ["model.safetensors"]), licence="Apache-2.0",
         source="https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf", device="cuda|cpu", required=False,
         notes="Small (24.8M params) is Apache-2.0; Base/Large/Giant are CC-BY-NC-4.0 (not commercial) and are NOT installed"),
    dict(name="sdxl-base-1.0-fp16", role="enhancer", files=["hf/stable-diffusion-xl-base-1.0/" + f for f in SDXL_FILES],
         hf=("stabilityai/stable-diffusion-xl-base-1.0", SDXL_FILES), licence="CreativeML OpenRAIL++-M",
         source="https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0", device="cuda", required=False,
         notes="ungated; fp16 variant files only (unet, 2 text encoders, vae); configs/tokenizers alongside"),
    dict(name="controlnet-canny-sdxl-1.0-fp16", role="enhancer-control",
         files=["hf/controlnet-canny-sdxl-1.0/diffusion_pytorch_model.fp16.safetensors"],
         hf=("diffusers/controlnet-canny-sdxl-1.0", ["diffusion_pytorch_model.fp16.safetensors"]),
         licence="CreativeML OpenRAIL++-M", source="https://huggingface.co/diffusers/controlnet-canny-sdxl-1.0",
         device="cuda", required=False, notes="ungated"),
    dict(name="controlnet-depth-sdxl-1.0-fp16", role="enhancer-control",
         files=["hf/controlnet-depth-sdxl-1.0/diffusion_pytorch_model.fp16.safetensors"],
         hf=("diffusers/controlnet-depth-sdxl-1.0", ["diffusion_pytorch_model.fp16.safetensors"]),
         licence="CreativeML OpenRAIL++-M", source="https://huggingface.co/diffusers/controlnet-depth-sdxl-1.0",
         device="cuda", required=False, notes="ungated"),
    # AI Render this view (ai_render.py); owner-approved downloads 2026-11-15
    dict(name="realvisxl-v5-fp16", role="ai-render-checkpoint", files=["hf/RealVisXL_V5.0/" + f for f in SDXL_FILES],
         hf=("SG161222/RealVisXL_V5.0", SDXL_FILES), licence="CreativeML OpenRAIL++-M",
         source="https://huggingface.co/SG161222/RealVisXL_V5.0", device="cuda", required=False,
         notes="photoreal SDXL fine-tune; ungated; fp16 diffusers files only"),
    dict(name="juggernaut-xl-v9-fp16", role="ai-render-checkpoint", files=["hf/Juggernaut-XL-v9/" + f for f in SDXL_FILES],
         hf=("RunDiffusion/Juggernaut-XL-v9", SDXL_FILES), licence="CreativeML OpenRAIL-M",
         source="https://huggingface.co/RunDiffusion/Juggernaut-XL-v9", device="cuda", required=False,
         notes="photoreal SDXL fine-tune; ungated; fp16 diffusers files only"),
    dict(name="controlnet-union-sdxl-promax", role="ai-render-control",
         files=["hf/controlnet-union-sdxl-1.0-promax/diffusion_pytorch_model.safetensors"],
         hf=("xinsir/controlnet-union-sdxl-1.0", ["diffusion_pytorch_model_promax.safetensors"]), licence="Apache-2.0",
         source="https://huggingface.co/xinsir/controlnet-union-sdxl-1.0", device="cuda", required=False,
         notes="promax weights + config_promax.json saved as the diffusers default names; depth / lineart / canny / segment in one model"),
    dict(name="ip-adapter-sdxl-vit-h", role="ai-render-style",
         files=["hf/IP-Adapter/sdxl_models/ip-adapter_sdxl_vit-h.safetensors", "hf/IP-Adapter/models/image_encoder/model.safetensors"],
         hf=("h94/IP-Adapter", ["sdxl_models/ip-adapter_sdxl_vit-h.safetensors", "models/image_encoder/model.safetensors"]),
         licence="Apache-2.0", source="https://huggingface.co/h94/IP-Adapter", device="cuda", required=False,
         notes="style reference (InstantStyle: style block only), image encoder OpenCLIP ViT-H"),
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def published_hashes(repo):
    with urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}?blobs=true", timeout=30) as r:
        d = json.load(r)
    return {s["rfilename"]: (s.get("lfs") or {}).get("sha256") for s in d["siblings"]}, d.get("gated")


def scan():
    out = []
    for e in REGISTRY:
        pub, gated = ({}, None)
        if e["hf"]:
            pub, gated = published_hashes(e["hf"][0])
        files = []
        for rel, i in zip(e["files"], range(len(e["files"]))):
            p = os.path.join(ROOT, rel.replace("/", os.sep))
            f = {"path": rel, "installed": os.path.isfile(p)}
            if f["installed"]:
                f["size_bytes"] = os.path.getsize(p)
                f["sha256"] = sha256(p)
                if e["hf"]:
                    f["published_sha256"] = pub.get(e["hf"][1][i])
                    f["verified"] = f["published_sha256"] == f["sha256"]
            files.append(f)
        inst = all(f["installed"] for f in files)
        out.append({"name": e["name"], "role": e["role"], "file": e["files"][0], "sha256": files[0].get("sha256"),
                    "size_bytes": sum(f.get("size_bytes", 0) for f in files), "licence": e["licence"],
                    "source": e["source"], "installed": inst, "device": e["device"], "gated": gated,
                    "notes": e["notes"], "files": files})
    m = {"generated": time.strftime("%Y-%m-%d %H:%M:%S"), "root": ROOT, "python": VENV_PY, "models": out}
    with open(MANIFEST, "w", encoding="utf8") as f:
        json.dump(m, f, indent=2)
    return m


def status(verify=False):
    if not os.path.isfile(MANIFEST):
        return {"ok": False, "error": "manifest.json missing; run: models.py scan", "gpu": gpu_status()}
    m = json.load(open(MANIFEST, encoding="utf8"))
    rows = []
    for e in m["models"]:
        ok, bad = True, []
        for f in e["files"]:
            p = os.path.join(ROOT, f["path"].replace("/", os.sep))
            if not os.path.isfile(p) or os.path.getsize(p) != f.get("size_bytes"):
                ok = False; bad.append(f["path"])
            elif verify and sha256(p) != f["sha256"]:
                ok = False; bad.append(f["path"] + " (sha256 mismatch)")
        rows.append({"name": e["name"], "role": e["role"], "installed": ok, "size_mb": round(e["size_bytes"] / 2**20, 1),
                     "licence": e["licence"], "device": e["device"], "problems": bad})
    gpu = gpu_status()
    return {"ok": True, "root": ROOT, "python": VENV_PY, "models": rows, "gpu": gpu, "gpu_free": gpu.get("free", True)}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    try:
        if cmd == "scan":
            m = scan(); emit({"ok": True, "manifest": MANIFEST, "models": [(x["name"], x["installed"]) for x in m["models"]]})
        emit(status(verify="--verify" in sys.argv))
    except Exception as ex:
        emit({"ok": False, "error": f"{type(ex).__name__}: {ex}"}, 1)
