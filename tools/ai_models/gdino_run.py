"""Grounding DINO tiny (IDEA-Research, Apache-2.0) text-prompted boxes, then SAM 2.1 masks for each box. usage:
  gdino_run.py --in photo.jpg --prompt "white sheet . mirror reflection . lamp shade" --out-dir DIR
               [--box-threshold 0.3] [--text-threshold 0.25] [--max-per-label 4] [--device auto|cuda|cpu]
  gdino_run.py --selftest                                  (no GPU / no weights)
Writes DIR/<label>_<n>.png (0/255 masks, same format as sam_run), DIR/boxes.json, DIR/overlay.png, DIR/prompts.json
and prints one JSON object (last stdout line). Masks come from sam_run.py (run as a child process), one box prompt each."""
import argparse, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import emit, pick_device
import _photomatch as PM

MODEL = "IDEA-Research/grounding-dino-tiny"


def parse_phrases(text):
    """'White sheet . mirror reflection.' -> ['white sheet', 'mirror reflection'] (lower case, de-duplicated, order kept)."""
    out = []
    for p in re.split(r"\s*\.\s*", text.strip().lower()):
        p = re.sub(r"\s+", " ", p).strip()
        if p and p not in out:
            out.append(p)
    if not out:
        raise ValueError("no phrases in prompt")
    return out


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_") or "x"


def match_phrase(label, phrases):
    """Map a returned label (may be a partial / merged phrase) to the requested phrase it belongs to, else None."""
    label = label.strip().lower()
    if label in phrases:
        return label
    hits = [p for p in phrases if label and (label in p or p in label)]
    return max(hits, key=len) if hits else None


def dets_to_prompts(dets, phrases, max_per_label=4, min_px=4):
    """dets: [{label, score, box [x0,y0,x1,y1]}] -> SAM prompt list, best score first, <= max_per_label per phrase, unique names."""
    count, out = {}, []
    for d in sorted(dets, key=lambda d: -d["score"]):
        ph = match_phrase(d["label"], phrases)
        x0, y0, x1, y1 = d["box"]
        if ph is None or x1 - x0 < min_px or y1 - y0 < min_px or count.get(ph, 0) >= max_per_label:
            continue
        count[ph] = count.get(ph, 0) + 1
        out.append({"name": f"{slug(ph)}_{count[ph]}", "box": [float(v) for v in d["box"]], "label": ph, "score": float(d["score"])})
    return out


def selftest():
    ph = parse_phrases("White sheet . mirror reflection. . lamp  shade . white sheet")
    assert ph == ["white sheet", "mirror reflection", "lamp shade"], ph
    assert match_phrase("sheet", ph) == "white sheet" and match_phrase("zebra", ph) is None
    dets = [{"label": "white sheet", "score": .4, "box": [0, 0, 50, 50]}, {"label": "white sheet", "score": .6, "box": [5, 5, 80, 90]},
            {"label": "lamp shade", "score": .3, "box": [1, 1, 2, 2]}, {"label": "mirror reflection", "score": .5, "box": [0, 0, 9, 9]}]
    pr = dets_to_prompts(dets, ph, max_per_label=1)
    assert [p["name"] for p in pr] == ["white_sheet_1", "mirror_reflection_1"] and pr[0]["score"] == .6, pr
    import sam_run
    assert len(sam_run.parse_prompts({"prompts": pr})) == 2   # output is valid sam_run input
    print("gdino_run selftest ok")


def detect(im, phrases, dev, box_thr, text_thr):
    import torch
    from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
    proc = AutoProcessor.from_pretrained(MODEL)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(MODEL).to(dev).eval()
    inp = proc(images=im, text=" . ".join(phrases) + " .", return_tensors="pt").to(dev)
    with torch.inference_mode():
        out = model(**inp)
    kw = dict(text_threshold=text_thr, target_sizes=[im.size[::-1]])
    try:
        r = proc.post_process_grounded_object_detection(out, inp.input_ids, threshold=box_thr, **kw)[0]
    except TypeError:   # older transformers call it box_threshold
        r = proc.post_process_grounded_object_detection(out, inp.input_ids, box_threshold=box_thr, **kw)[0]
    labels = r.get("text_labels") or r["labels"]
    return [{"label": str(l), "score": float(s), "box": [float(v) for v in b]} for l, s, b in zip(labels, r["scores"], r["boxes"])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp")
    ap.add_argument("--prompt")
    ap.add_argument("--out-dir")
    ap.add_argument("--box-threshold", type=float, default=0.3)
    ap.add_argument("--text-threshold", type=float, default=0.25)
    ap.add_argument("--max-per-label", type=int, default=4)
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not (a.inp and a.prompt and a.out_dir):
        ap.error("--in, --prompt and --out-dir are required")
    PM.reexec_in_venv()
    try:
        from PIL import Image
        t0 = time.time()
        phrases = parse_phrases(a.prompt)
        im = Image.open(a.inp).convert("RGB")
        dev = pick_device(a.device)
        dets = detect(im, phrases, dev, a.box_threshold, a.text_threshold)
        os.makedirs(a.out_dir, exist_ok=True)
        prompts = dets_to_prompts(dets, phrases, a.max_per_label)
        with open(os.path.join(a.out_dir, "boxes.json"), "w", encoding="utf-8") as f:
            json.dump({"phrases": phrases, "raw": dets, "kept": prompts}, f, indent=1)
        res = {"masks": [], "overlay": None}
        if prompts:
            pp = os.path.join(a.out_dir, "prompts.json")
            with open(pp, "w", encoding="utf-8") as f:
                json.dump({"prompts": prompts}, f)
            p = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "sam_run.py"), "--in", a.inp,
                                "--prompts", pp, "--out-dir", a.out_dir, "--device", a.device], capture_output=True, text=True, env=PM.env())
            res = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {"ok": False, "error": p.stderr[-400:]}
            if not res.get("ok"):
                raise RuntimeError("sam_run failed: " + str(res.get("error")))
            lab = {q["name"]: (q["label"], q["score"]) for q in prompts}
            for m in res["masks"]:
                m["label"], m["dino_score"] = lab[m["name"]]
        emit({"ok": True, "tool": "gdino", "model": MODEL, "device": dev, "size": list(im.size), "phrases": phrases,
              "found": {ph: sum(1 for q in prompts if q["label"] == ph) for ph in phrases}, "masks": res.get("masks", []),
              "overlay": res.get("overlay"), "seconds": round(time.time() - t0, 2)})
    except Exception as e:
        emit({"ok": False, "tool": "gdino", "error": f"{type(e).__name__}: {e}"}, 1)


if __name__ == "__main__":
    main()
