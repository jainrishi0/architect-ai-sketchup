"""A presentation board of chosen AI Studio results: A3 landscape pages (PNG, 150 dpi) and one PDF of them all.

CPU only (PIL), no model. Pictures come from job.json "pictures": [{"path": ..., "caption": ...}] (in order); every picture
is fitted whole into its cell (never cropped or stretched) and captioned. Pages carry the project title and a footer that
says the pictures are AI-generated and not to scale.

  python board.py --job job.json      (job.json: pictures, title, subtitle, per_page 1|2|4, out_dir, status, name)
"""
import argparse, json, os, sys, time

from _common import emit, load_job, write_status

DPI = 150
PAGE = (round(420 / 25.4 * DPI), round(297 / 25.4 * DPI))  # A3 landscape: 2480 x 1754 px
MARGIN, HEAD, FOOT, CAP, GAP = 90, 150, 90, 56, 50
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
MAX_PICTURES = 24
INK, GREY = (34, 34, 34), (120, 120, 120)


def font(size, bold=False):
    from PIL import ImageFont
    for name in (("segoeuib.ttf", "arialbd.ttf") if bold else ("segoeui.ttf", "arial.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def cells(n):
    """the picture cells of one page with n pictures: (x, y, w, h) in px, the caption under each"""
    cols, rows = {1: (1, 1), 2: (2, 1), 3: (2, 2), 4: (2, 2)}[n]
    w = (PAGE[0] - 2 * MARGIN - (cols - 1) * GAP) // cols
    h = (PAGE[1] - HEAD - FOOT - rows * CAP - (rows - 1) * GAP) // rows
    return [(MARGIN + c * (w + GAP), HEAD + r * (h + CAP + GAP), w, h) for r in range(rows) for c in range(cols)][:n]


def fit(size, box):
    """the largest size of the same proportion inside box"""
    s = min(box[0] / size[0], box[1] / size[1])
    return max(1, round(size[0] * s)), max(1, round(size[1] * s))


def clip(draw, text, f, width):
    """text cut with an ellipsis to fit width px"""
    if draw.textlength(text, font=f) <= width:
        return text
    while text and draw.textlength(text + "…", font=f) > width:
        text = text[:-1]
    return text + "…"


def page(pics, title, subtitle, no, total):
    from PIL import Image, ImageDraw
    pg = Image.new("RGB", PAGE, "white")
    d = ImageDraw.Draw(pg)
    head = font(46, True)
    d.text((MARGIN, 50), clip(d, title.upper(), head, PAGE[0] - 2 * MARGIN), font=head, fill=INK)
    if subtitle:
        sub = font(26)
        d.text((MARGIN, 108), clip(d, subtitle, sub, PAGE[0] - 2 * MARGIN), font=sub, fill=GREY)
    for (x, y, w, h), p in zip(cells(len(pics)), pics):
        with Image.open(p["path"]) as im:
            im.draft("RGB", fit(im.size, (w, h)))  # a JPEG decodes at a smaller scale; an 8K PNG is read once
            im = im.convert("RGB")
            tw, th = fit(im.size, (w, h))
            im = im.resize((tw, th), Image.LANCZOS)
        ox, oy = x + (w - tw) // 2, y + (h - th) // 2
        pg.paste(im, (ox, oy))
        d.rectangle([ox - 1, oy - 1, ox + tw, oy + th], outline=(210, 210, 210), width=1)
        cap = font(24)
        d.text((ox, oy + th + 14), clip(d, p.get("caption") or os.path.basename(p["path"]), cap, tw), font=cap, fill=INK)
    small = font(20)
    d.line([MARGIN, PAGE[1] - FOOT + 10, PAGE[0] - MARGIN, PAGE[1] - FOOT + 10], fill=(200, 200, 200), width=2)
    d.text((MARGIN, PAGE[1] - FOOT + 26), f"ARCHITECT AI  ·  AI Studio  ·  {time.strftime('%d %b %Y')}  ·  AI-generated pictures, not to scale",
           font=small, fill=GREY)
    t = f"{no} / {total}"
    d.text((PAGE[0] - MARGIN - d.textlength(t, font=small), PAGE[1] - FOOT + 26), t, font=small, fill=GREY)
    return pg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job"); ap.add_argument("--out-dir"); ap.add_argument("--status")
    ap.add_argument("--title", default="Design views"); ap.add_argument("--subtitle", default="")
    ap.add_argument("--per-page", "--per_page", type=int, default=2, choices=[1, 2, 4])
    ap.add_argument("--name", default="board")
    a = load_job(ap, sys.argv[1:], "board")
    st, t0 = a.status, time.time()
    try:
        pics = json.load(open(a.job, encoding="utf8")).get("pictures") if a.job else None
        if not isinstance(pics, list) or not pics:
            raise ValueError("pictures: choose at least one result")
        if len(pics) > MAX_PICTURES:
            raise ValueError(f"at most {MAX_PICTURES} pictures on one board")
        for p in pics:
            if not isinstance(p, dict) or not os.path.isfile(str(p.get("path"))) or not str(p["path"]).lower().endswith(IMAGE_EXT):
                raise ValueError(f"not a picture file: {p.get('path') if isinstance(p, dict) else p}")
        if not a.out_dir:
            raise ValueError("--out-dir is needed")
        os.makedirs(a.out_dir, exist_ok=True)
        groups = [pics[i:i + a.per_page] for i in range(0, len(pics), a.per_page)]
        outs = []
        pdf = os.path.join(a.out_dir, f"{a.name}.pdf")
        for i, g in enumerate(groups, 1):
            write_status(st, stage="board", progress=(i - 1) / len(groups), message=f"Page {i} of {len(groups)}")
            pg = page(g, str(a.title)[:80], str(a.subtitle)[:160], i, len(groups))
            path = os.path.join(a.out_dir, f"{a.name}_p{i}.png")
            pg.save(path, dpi=(DPI, DPI))
            pg.save(pdf, resolution=DPI, append=i > 1)  # one page in memory at a time: each is added to the PDF as it is made
            outs.append({"path": path, "size": list(pg.size)})
            pg.close()
        out = {"ok": True, "tool": "board", "outputs": outs, "pdf": pdf, "pages": len(outs), "pictures": len(pics),
               "paper": "A3 landscape", "dpi": DPI, "seconds_total": round(time.time() - t0, 1)}
        write_status(st, stage="done", progress=1.0, message="Done", result=out)
        emit(out)
    except Exception as e:  # noqa: BLE001 - every failure answers as JSON for the window
        err = {"ok": False, "tool": "board", "error": f"{type(e).__name__}: {e}"}
        write_status(st, stage="failed", progress=1.0, message=err["error"], result=err)
        emit(err, 1)


if __name__ == "__main__":
    main()
