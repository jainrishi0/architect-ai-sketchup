"""Semantic room parse of a photo: OneFormer ADE20K Swin-L (MIT), the NATIVE transformers class. trust_remote_code is never used.
usage: room_parse.py IMAGE --out-dir DIR [--device auto|cuda|cpu]   |   room_parse.py selftest
Writes DIR/masks/<group>.png (255 = group), DIR/labels.png (uint8 ADE20K class id per pixel), DIR/room_parse.json; last stdout line is that JSON:
{"ok","size":[w,h],"groups":{"wall":{"area":0.31,"mask":"masks/wall.png"},...},"classes":{"bed":0.12,...},"seconds"}  (area = fraction of the picture).
Groups feed Room Maker's automatic zone reading: wall floor ceiling window curtain door bed lamp light cabinet sofa chair table art mirror rug plant shelf pillow.
Weights: A:/AI_MODELS/room_parse/hf (HF_HOME is set there; offline once downloaded). Run it with the ai_models venv python (torch 2.6 cu124, transformers 5.23).
Optional: callers treat a missing tool / non-zero exit as no parse and keep their own zone reading."""
import argparse, json, os, sys, time

ROOT = os.environ.get("ARCHITECT_AI_ROOMPARSE", r"A:\AI_MODELS\room_parse")
MODEL = "shi-labs/oneformer_ade20k_swin_large"
os.environ.setdefault("HF_HOME", os.path.join(ROOT, "hf"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
# group -> ADE20K class names (first comma-separated token of the label), matched exactly
GROUPS = {
    "wall": ["wall"], "floor": ["floor"], "ceiling": ["ceiling"], "window": ["windowpane", "window"],
    "curtain": ["curtain", "blind", "shade"], "door": ["door", "double door"], "bed": ["bed"], "lamp": ["lamp", "floor lamp", "table lamp"],
    "light": ["light", "chandelier", "sconce", "pendant"], "cabinet": ["cabinet", "wardrobe", "chest of drawers", "buffet", "kitchen island", "bookcase"],
    "sofa": ["sofa", "ottoman", "bench"], "chair": ["chair", "armchair", "swivel chair", "stool"], "table": ["table", "desk", "coffee table", "countertop"],
    "art": ["painting", "poster"], "mirror": ["mirror"], "rug": ["rug", "carpet"], "plant": ["plant", "flower", "pot"], "shelf": ["shelf"],
    "pillow": ["pillow", "cushion", "blanket"],
}


def short(name):
    return name.split(",")[0].strip().lower()


def group_masks(seg, id2label):
    """seg HxW int ids -> {group: bool mask}. Pure numpy, no model."""
    import numpy as np
    by = {}
    for i, n in id2label.items():
        by.setdefault(short(n), []).append(int(i))
    out = {}
    for g, names in GROUPS.items():
        ids = [i for n in names for i in by.get(n, [])]
        if ids:
            out[g] = np.isin(seg, ids)
    return out


def parse(image_path, out_dir, device="auto"):
    import numpy as np, torch
    from PIL import Image
    from transformers import OneFormerForUniversalSegmentation, OneFormerProcessor
    t0 = time.time()
    dev = ("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else device
    proc = OneFormerProcessor.from_pretrained(MODEL)
    model = OneFormerForUniversalSegmentation.from_pretrained(MODEL).to(dev).eval()
    im = Image.open(image_path).convert("RGB")
    inp = proc(images=im, task_inputs=["semantic"], return_tensors="pt").to(dev)
    with torch.inference_mode():
        out = model(**inp)
    seg = proc.post_process_semantic_segmentation(out, target_sizes=[im.size[::-1]])[0].cpu().numpy().astype(np.uint8)
    id2label = {int(k): v for k, v in model.config.id2label.items()}
    os.makedirs(os.path.join(out_dir, "masks"), exist_ok=True)
    Image.fromarray(seg).save(os.path.join(out_dir, "labels.png"))
    groups = {}
    for g, m in group_masks(seg, id2label).items():
        if m.any():
            rel = f"masks/{g}.png"
            Image.fromarray((m * 255).astype(np.uint8)).save(os.path.join(out_dir, rel))
            groups[g] = {"area": round(float(m.mean()), 4), "mask": rel}
    classes = {short(id2label[int(i)]): round(float((seg == i).mean()), 4) for i in np.unique(seg)}
    res = {"ok": True, "size": list(im.size), "groups": groups, "classes": dict(sorted(classes.items(), key=lambda kv: -kv[1])), "seconds": round(time.time() - t0, 1)}
    json.dump(res, open(os.path.join(out_dir, "room_parse.json"), "w"), indent=1)
    return res


def selftest():
    import tempfile
    import numpy as np
    from PIL import Image
    seg = np.array([[0, 3], [5, 5]])  # ADE ids: 0 wall, 3 floor, 5 ceiling
    gm = group_masks(seg, {0: "wall", 3: "floor, flooring", 5: "ceiling"})
    assert gm["wall"].sum() == 1 and gm["floor"].sum() == 1 and gm["ceiling"].sum() == 2
    os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
    d = tempfile.mkdtemp(dir=os.path.join(ROOT, "tmp"))
    a = np.zeros((320, 480, 3), np.uint8)
    a[:160] = (225, 220, 210); a[160:] = (140, 100, 70); a[:, :60] = (200, 200, 205)  # wall over floor, side wall
    Image.fromarray(a).save(os.path.join(d, "t.png"))
    r = parse(os.path.join(d, "t.png"), d)
    assert r["ok"] and r["size"] == [480, 320] and os.path.exists(os.path.join(d, "labels.png")) and sum(r["classes"].values()) > 0.99, r
    print("room_parse selftest ok", {k: v["area"] for k, v in r["groups"].items()})


if __name__ == "__main__":
    if sys.argv[1:2] == ["selftest"]:
        selftest()
    else:
        ap = argparse.ArgumentParser(); ap.add_argument("image"); ap.add_argument("--out-dir", required=True); ap.add_argument("--device", default="auto")
        a = ap.parse_args()
        try:
            r = parse(a.image, a.out_dir, a.device)
        except Exception as e:
            r = {"ok": False, "error": str(e)[:300]}
        print(json.dumps(r)); sys.exit(0 if r["ok"] else 1)
