"""Optional local vision reader: Qwen2.5-VL-7B-Instruct (Apache-2.0) through Ollama (model tag qwen2.5vl:7b).
usage:
  vision_read.py read PHOTO [--out spec.md] [--kind room|furniture]        zone-by-zone specification DRAFT (design-reader format)
  vision_read.py compare PHOTO RENDER [--out diff.md]                      list of differences, photo vs render
  vision_read.py selftest
Needs the Ollama server (http://localhost:11434) and the model already pulled; otherwise prints {"ok": false, "error": ...} and exits 1.
It never pulls a model and never changes Ollama settings. A draft only: the owner's rule is still to check every line against the photo.
Prints one JSON object as the last stdout line (the draft text is in "text" and in --out)."""
import argparse, base64, io, json, os, sys, time, urllib.request

HOST = os.environ.get("ARCHITECT_AI_OLLAMA_URL", "http://localhost:11434")
MODEL = os.environ.get("ARCHITECT_AI_VISION_MODEL", "qwen2.5vl:7b")
MAXSIDE = 1024  # keeps the vision tokens (and the GPU time) bounded

# zone boxes (x0, y0, x1, y1 as fractions), the same as the design-reader skill
ZONES = {"room": {"ceiling": (0, 0, 1, .32), "back wall": (.12, .08, .88, .78), "left side": (0, .08, .42, .92),
                  "right side": (.58, .08, 1, .92), "floor": (0, .62, 1, 1), "centre": (.15, .35, .85, .97)},
         "furniture": {"whole": (0, 0, 1, 1), "top left": (0, 0, .55, .55), "top right": (.45, 0, 1, .55),
                       "bottom left": (0, .45, .55, 1), "bottom right": (.45, .45, 1, 1)}}
ASK = ("Zone '{z}' of a design photo, enlarged. Write terse specification lines, one per element, for: form and parts, edges (sharp/radius), "
       "proportions (estimate a size from a known object: door 2100 mm, bed 2000 mm long, seat 450 mm high), material and finish, colour, how it is fixed "
       "(floor, wall, recessed, hanging), light it gives and its colour temperature, position relative to neighbours. Also say what is ABSENT. "
       "No introduction, no guessing hidden sides: write 'not visible' instead.")
DIFF = ("Image 1 is the REFERENCE photo, image 2 is the RENDER of a model built to match it. List every difference as one line: "
        "'<element>: reference <x>, render <y>' covering shape, size, place, colour, material, light, camera. Most important first. "
        "If something matches, do not list it. End with a line 'Overall match: <0-100>%'.")


def _png_b64(im):
    from PIL import Image
    im = im.convert("RGB")
    if max(im.size) > MAXSIDE:
        k = MAXSIDE / max(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "PNG")
    return base64.b64encode(b.getvalue()).decode()


def chat(prompt, images, timeout=900):
    body = {"model": MODEL, "stream": False, "keep_alive": "2m", "options": {"temperature": 0.1, "num_ctx": 8192},
            "messages": [{"role": "user", "content": prompt, "images": images}]}
    req = urllib.request.Request(HOST + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)["message"]["content"].strip()


def available():
    """(True, None) or (False, reason). Reads the tag list only."""
    try:
        tags = json.load(urllib.request.urlopen(HOST + "/api/tags", timeout=5))
    except Exception as e:
        return False, f"Ollama not reachable at {HOST} ({type(e).__name__})"
    names = [m["name"] for m in tags.get("models", [])]
    return (True, None) if MODEL in names else (False, f"model {MODEL} not pulled (ollama pull {MODEL})")


def read_photo(path, kind="room"):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(path).convert("RGB")
    W, H = im.size
    out = [f"# Specification draft ({MODEL}) for {os.path.basename(path)}", "", "Draft only: check every line against the photo.", ""]
    for z, (a, b, c, d) in ZONES[kind].items():
        crop = im.crop((int(a * W), int(b * H), int(c * W), int(d * H)))
        out += [f"## {z}", chat(ASK.format(z=z), [_png_b64(crop)]), ""]
    return "\n".join(out)


def compare(photo, render):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    return chat(DIFF, [_png_b64(Image.open(photo)), _png_b64(Image.open(render))])


def selftest():
    from PIL import Image, ImageDraw
    ok, why = available()
    if not ok:
        print("SKIP:", why)
        return 0
    im = Image.new("RGB", (400, 300), (235, 230, 220))
    d = ImageDraw.Draw(im)
    d.rectangle([60, 120, 340, 260], fill=(200, 30, 30))
    d.rectangle([150, 40, 250, 110], fill=(30, 60, 200))
    txt = chat("Name the colour of the large rectangle and of the small rectangle. One short sentence.", [_png_b64(im)])
    print(txt)
    assert "red" in txt.lower() and "blue" in txt.lower(), txt
    print("PASS")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("read")
    r.add_argument("photo")
    r.add_argument("--out")
    r.add_argument("--kind", default="room", choices=list(ZONES))
    c = sub.add_parser("compare")
    c.add_argument("photo")
    c.add_argument("render")
    c.add_argument("--out")
    sub.add_parser("selftest")
    a = ap.parse_args()
    if a.cmd == "selftest":
        sys.exit(selftest())
    t0 = time.time()
    ok, why = available()
    if not ok:
        print(json.dumps({"ok": False, "tool": "vision_read", "error": why}))
        sys.exit(1)
    try:
        text = read_photo(a.photo, a.kind) if a.cmd == "read" else compare(a.photo, a.render)
    except Exception as e:
        print(json.dumps({"ok": False, "tool": "vision_read", "error": f"{type(e).__name__}: {e}"}))
        sys.exit(1)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        open(a.out, "w", encoding="utf-8").write(text)
    print(json.dumps({"ok": True, "tool": "vision_read", "model": MODEL, "mode": a.cmd, "out": a.out, "text": text, "seconds": round(time.time() - t0, 1)}))


if __name__ == "__main__":
    main()
