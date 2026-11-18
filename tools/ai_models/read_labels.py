"""OCR room names and dimension text from a plan image to JSON: Florence-2-base (MIT), the NATIVE transformers class on the converted
checkpoint florence-community/Florence-2-base. trust_remote_code is never used (no code is fetched from the model repo).
usage: read_labels.py IMAGE [--out labels.json] [--tile 1024] [--device auto|cuda|cpu]     |     read_labels.py selftest
Big plans are cut into overlapping tiles (the model reads at 768 px), the boxes are put back in full-image pixels and de-duplicated.
Output (last stdout line): {"ok", "size":[w,h], "rooms":[{"text","box"}], "dimensions":[{"text","box"}], "other":[...], "seconds"}.
box = [x0, y0, x1, y1] in image pixels. Weights: A:\\AI_MODELS\\florence2\\hf (HF_HOME is set there; offline once downloaded)."""
import argparse, json, os, re, sys, time

ROOT = os.environ.get("ARCHITECT_AI_FLORENCE", r"A:\AI_MODELS\florence2")
MODEL = "florence-community/Florence-2-base"
os.environ.setdefault("HF_HOME", os.path.join(ROOT, "hf"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
DIM = re.compile(r"""^[\d\s.,'"x×*/\-–mMcCfFtT]*\d[\d\s.,'"x×*/\-–mMcCfFtT]*$""")  # digits with feet/inch/metre/x marks only


def kind(text):
    t = text.strip()
    if DIM.match(t) and any(c.isdigit() for c in t):
        return "dimensions"
    if sum(c.isalpha() for c in t) >= 3:
        return "rooms"  # a word of 3+ letters: BEDROOM, KITCHEN, M. BATH
    return "other"


def load(device):
    import torch
    from transformers import AutoProcessor, Florence2ForConditionalGeneration
    dev = ("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else device
    dt = torch.float16 if dev == "cuda" else torch.float32
    proc = AutoProcessor.from_pretrained(MODEL)
    model = Florence2ForConditionalGeneration.from_pretrained(MODEL, dtype=dt).to(dev).eval()
    return proc, model, dev, dt


def ocr_tile(proc, model, dev, dt, im):
    import torch
    task = "<OCR_WITH_REGION>"
    inp = proc(text=task, images=im, return_tensors="pt").to(dev, dt)
    with torch.inference_mode():
        ids = model.generate(**inp, max_new_tokens=1024, num_beams=3, do_sample=False)
    raw = proc.batch_decode(ids, skip_special_tokens=False)[0]
    r = proc.post_process_generation(raw, task=task, image_size=im.size)[task]
    out = []
    for q, lab in zip(r["quad_boxes"], r["labels"]):
        lab = lab.replace("</s>", "").replace("<s>", "").strip()
        if lab:
            xs, ys = q[0::2], q[1::2]
            out.append((lab, [min(xs), min(ys), max(xs), max(ys)]))
    return out


def read_labels(path, tile=1024, device="auto"):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(path).convert("RGB")
    W, H = im.size
    proc, model, dev, dt = load(device)
    step = max(tile - tile // 8, 1)  # 1/8 overlap
    xs = list(range(0, max(W - tile, 0) + 1, step)) or [0]
    ys = list(range(0, max(H - tile, 0) + 1, step)) or [0]
    if xs[-1] + tile < W:
        xs.append(W - tile)
    if ys[-1] + tile < H:
        ys.append(H - tile)
    found = []
    for y in ys:
        for x in xs:
            for lab, b in ocr_tile(proc, model, dev, dt, im.crop((x, y, min(x + tile, W), min(y + tile, H)))):
                found.append((lab, [round(b[0] + x), round(b[1] + y), round(b[2] + x), round(b[3] + y)]))
    res = {"rooms": [], "dimensions": [], "other": []}
    for lab, b in found:  # the same text seen in two tiles: keep one
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if any(d["text"] == lab and abs((d["box"][0] + d["box"][2]) / 2 - cx) < 40 and abs((d["box"][1] + d["box"][3]) / 2 - cy) < 40 for k in res.values() for d in k):
            continue
        res[kind(lab)].append({"text": lab, "box": b})
    return {"ok": True, "tool": "read_labels", "model": MODEL, "device": dev, "size": [W, H], "tiles": len(xs) * len(ys), **res}


def selftest():
    import tempfile
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 44)
    im = Image.new("RGB", (1100, 700), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([40, 40, 1060, 660], outline="black", width=6)
    d.text((120, 120), "BEDROOM", fill="black", font=f)
    d.text((120, 190), "3600 x 4200", fill="black", font=f)
    d.text((620, 420), "KITCHEN", fill="black", font=f)
    d.text((620, 490), "12'-6\" x 10'-0\"", fill="black", font=f)
    p = os.path.join(tempfile.mkdtemp(dir=ROOT), "plan.png")
    im.save(p)
    r = read_labels(p)
    names = " ".join(x["text"].upper() for x in r["rooms"])
    dims = " ".join(x["text"] for x in r["dimensions"])
    print(json.dumps({k: r[k] for k in ("rooms", "dimensions", "other")}))
    assert "BEDROOM" in names and "KITCHEN" in names, names
    assert "3600" in dims and "4200" in dims, dims
    os.remove(p)
    os.rmdir(os.path.dirname(p))
    print("PASS")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--out")
    ap.add_argument("--tile", type=int, default=1024)
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    a = ap.parse_args()
    if a.image == "selftest":
        sys.exit(selftest())
    t0 = time.time()
    try:
        r = read_labels(a.image, a.tile, a.device)
        r["seconds"] = round(time.time() - t0, 1)
    except Exception as e:
        print(json.dumps({"ok": False, "tool": "read_labels", "error": f"{type(e).__name__}: {e}"}))
        sys.exit(1)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        json.dump(r, open(a.out, "w"), indent=1)
    print(json.dumps(r))


if __name__ == "__main__":
    main()
