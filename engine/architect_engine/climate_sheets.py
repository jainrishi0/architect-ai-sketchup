"""Climate and environmental analysis sheets: the build job (scene + site -> SVG / PNG / PDF / DXF in three versions) and the
options-from-words parser. Called by the engine server as `climate.sheets` and `climate.spec`; see docs/PANEL_ACTIONS_CLIMATE_SHEETS.md.

The three versions of every sheet share one drawing: `rendered` (colour, soft shadows, icons, presentation header), `cad` (black and white, line
weights per layer, hatching, dimensions, title block, DXF with layers) and `custom` (either look, changed by the options spec)."""

import copy
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

try:
    from . import climate_canvas as K
    from . import climate_data as D
    from . import climate_draw as W
    from . import climate_geom as G
    from . import climate_sheet_set as S
except ImportError:
    import climate_canvas as K
    import climate_data as D
    import climate_draw as W
    import climate_geom as G
    import climate_sheet_set as S

try:
    from . import climate_sheet_more as _MORE
except ImportError:  # pragma: no cover
    import climate_sheet_more as _MORE
ALL_SHEETS = {**S.SHEETS, **_MORE.SHEETS}  # the seven first sheets, then the five later ones
SHEET_IDS = list(ALL_SHEETS)
VERSIONS = ["rendered", "cad", "custom"]
STOREY_SHEETS = {"shadows", "ventilation", "daylight", "timeline"}  # drawn once for every storey; the other sheets are about the whole house
SHEET_TITLES = {"climate": "Site and climate data", "sunpath": "Sun path diagram", "shadows": "Shadow and sun-patch plans", "ventilation": "Ventilation and airflow",
                "daylight": "Daylight analysis", "section": "Sun section", "axon": "Axonometric with sun shadows"}
SHEET_TITLES.update(_MORE.TITLES)
BROWSERS = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]
ALLOWED_SCALES = [20, 25, 30, 40, 50, 60, 75, 80, 100, 125, 150, 200, 250, 300, 400, 500]
COLOR_WORDS = {"blue": "#1f7fd1", "red": "#d1301f", "green": "#2e9a4f", "orange": "#e8832a", "black": "#000000", "grey": "#666666", "gray": "#666666", "purple": "#7a3fb5",
               "yellow": "#e0b812", "cyan": "#13a8c4", "teal": "#13a8c4", "pink": "#d6458f", "brown": "#8a5a2b", "navy": "#1c3b7a"}
SHOW_KEYS = {"monsoon_wind", "interior_doors_open"}
COLOR_KEYS = set(K.RENDERED)


# ------------------------------------------------------------------ spec: validation, words
def sanitize_spec(raw):
    """A spec the drawing code can trust: unknown keys dropped, values clamped. Returns (spec, problems)."""
    out, bad = {}, []
    if not isinstance(raw, dict):
        return out, ["the options were not an object"]
    num = lambda v, lo, hi: max(lo, min(hi, float(v)))  # noqa: E731
    for key, v in raw.items():
        try:
            if key == "base" and v in ("cad", "rendered"):
                out[key] = v
            elif key == "paper" and (v in K.PAPERS or v is None):
                out[key] = v
            elif key == "orientation" and v in ("landscape", "portrait"):
                out[key] = v
            elif key == "scale" and (v is None or int(v) in ALLOWED_SCALES):
                out[key] = None if v is None else int(v)
            elif key == "line_weight":
                out[key] = num(v, 0.3, 3.0)
            elif key == "text_scale":
                out[key] = num(v, 0.6, 2.0)
            elif key == "labels":
                out[key] = bool(v)
            elif key == "colors" and isinstance(v, dict):
                out[key] = {a: b for a, b in v.items() if a in COLOR_KEYS and isinstance(b, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", b)}
            elif key == "dates" and isinstance(v, list):
                ds = []
                for d in v[:4]:
                    m = re.fullmatch(r"(?:\d{4}-)?(\d{1,2})-(\d{1,2})", str(d))
                    if m and 1 <= int(m.group(1)) <= 12 and 1 <= int(m.group(2)) <= 31:
                        ds.append(f"{int(m.group(1)):02d}-{int(m.group(2)):02d}")
                if ds:
                    out[key] = ds
            elif key == "hours" and isinstance(v, list):
                hs = sorted({int(h) for h in v if 5 <= int(h) <= 19})[:5]
                if hs:
                    out[key] = hs
            elif key == "wind_seasons" and isinstance(v, list):
                ss = [s for s in v if s in D.SEASONS][:4]
                if ss:
                    out[key] = ss
            elif key == "show" and isinstance(v, dict):
                out[key] = {a: bool(b) for a, b in v.items() if a in SHOW_KEYS}
            elif key == "airflow" and isinstance(v, dict):
                af = {}
                if isinstance(v.get("color"), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v["color"]):
                    af["color"] = v["color"]
                if v.get("width") is not None:
                    af["width"] = num(v["width"], 0.3, 4.0)
                if v.get("arrow") in ("filled", "open"):
                    af["arrow"] = v["arrow"]
                for b in ("show_stagnant", "show_pressure"):
                    if b in v:
                        af[b] = bool(v[b])
                out[key] = af
            elif key == "title_block" and isinstance(v, dict):
                out[key] = {a: str(b)[:80] for a, b in v.items() if a in ("project", "client", "drawn_by", "checked_by", "date", "revision", "sheet_prefix", "location") and b is not None}
            elif key == "overhang_mm":
                out[key] = num(v, 0, 1500)
            elif key == "df_levels" and isinstance(v, list) and len(v) == 4:
                lv = sorted(float(x) for x in v)
                out[key] = lv
            elif key == "axon" and isinstance(v, dict):
                out[key] = {"yaw": num(v.get("yaw", 35), 0, 360), "pitch": num(v.get("pitch", 28), 10, 60)}
            elif key in ("storey", "room"):
                out[key] = None if v in (None, "") else str(v)[:60]
            elif key == "show_icons":
                out[key] = bool(v)
            else:
                bad.append(f"ignored option {key!r}")
        except (TypeError, ValueError):
            bad.append(f"ignored option {key!r}: bad value")
    return out, bad


def rule_patch(prompt, current):
    """What the words ask for, by plain rules (works offline). Returns (patch, changes)."""
    t = prompt.lower()
    p, ch = {}, []
    m = re.search(r"\b(a[0-4])\b", t)
    if m:
        p["paper"] = m.group(1).upper()
        ch.append(f"paper {p['paper']}")
    if "landscape" in t or "portrait" in t:
        p["orientation"] = "portrait" if "portrait" in t else "landscape"
        ch.append(p["orientation"])
    colors = "|".join(COLOR_WORDS)
    m = re.search(rf"\b({colors})\b[^.,;]*?\b(?:air ?flow|air|wind|ventilation)?\s*arrows?\b", t) or re.search(rf"\b(?:air ?flow|air|wind)?\s*arrows?\b[^.,;]*?\b({colors})\b", t)
    if m:
        p.setdefault("airflow", {})["color"] = COLOR_WORDS[m.group(1)]
        ch.append(f"airflow arrows {m.group(1)}")
    if re.search(r"\b(thicker|bolder|heavier|wider)\b[^.,;]*\barrows?\b|\barrows?\b[^.,;]*\b(thicker|bolder|heavier|wider)\b", t):
        p.setdefault("airflow", {})["width"] = round(min(4.0, float((current.get("airflow") or {}).get("width") or 1.0) * 1.6), 2)
        ch.append("airflow arrows thicker")
    if re.search(r"\b(thinner|lighter|finer)\b[^.,;]*\barrows?\b", t):
        p.setdefault("airflow", {})["width"] = round(max(0.3, float((current.get("airflow") or {}).get("width") or 1.0) * 0.6), 2)
        ch.append("airflow arrows thinner")
    if re.search(r"\b(thicker|bolder|heavier)\b (?:line|lines|linework|line weights?)\b", t):
        p["line_weight"] = round(min(3.0, float(current.get("line_weight") or 1.0) * 1.4), 2)
        ch.append("heavier lines")
    if re.search(r"\b(thinner|finer|lighter) (?:line|lines|linework|line weights?)\b", t):
        p["line_weight"] = round(max(0.3, float(current.get("line_weight") or 1.0) * 0.7), 2)
        ch.append("finer lines")
    if re.search(r"monsoon wind|monsoon diagram|monsoon rose", t):
        p.setdefault("show", {})["monsoon_wind"] = True
        ch.append("monsoon wind diagram added")
    if re.search(r"\b(hide|remove|no)\b[^.,;]*\b(still|stagnant)\b", t):
        p.setdefault("airflow", {})["show_stagnant"] = False
        ch.append("still-air pockets hidden")
    if re.search(r"\b(hide|remove|no)\b[^.,;]*\b(pressure|cp)\b", t):
        p.setdefault("airflow", {})["show_pressure"] = False
        ch.append("pressure marks hidden")
    if re.search(r"\b(no|hide|remove) (?:the )?(labels|names|text)\b", t):
        p["labels"] = False
        ch.append("labels hidden")
    if re.search(r"\b(larger|bigger) (text|labels|font)\b", t):
        p["text_scale"] = round(min(2.0, float(current.get("text_scale") or 1.0) * 1.25), 2)
        ch.append("larger text")
    if re.search(r"\bscale (?:of )?1\s*[:/]\s*(\d+)|\b1\s*:\s*(\d+)\b", t):
        mm = re.search(r"1\s*[:/]\s*(\d+)", t)
        if mm and int(mm.group(1)) in ALLOWED_SCALES:
            p["scale"] = int(mm.group(1))
            ch.append(f"scale 1:{p['scale']}")
    if re.search(r"\b(rendered|colou?r|presentation) (style|version|look)\b|\bin colou?r\b", t):
        p["base"] = "rendered"
        ch.append("colour look")
    if re.search(r"\b(cad|autocad|black and white|line drawing)\b", t):
        p["base"] = "cad"
        ch.append("black-and-white look")
    months = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
    ds = []
    for mm in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2})\b", t):
        d, mo = (mm.group(1), mm.group(2)) if mm.group(1) else (mm.group(4), mm.group(3))
        ds.append(f"{months[mo]:02d}-{int(d):02d}")
    if ds:
        p["dates"] = ds[:4]
        ch.append("dates " + ", ".join(ds[:4]))
    mm = re.search(r"\b(?:hours?|times?|at)\s+((?:\d{1,2}(?::00)?\s*(?:,|and|&|\s)\s*)+\d{1,2})(?::00)?\s*(am|pm|h)?\b", t)
    if mm and not ds or (mm and re.search(r"\b(hours?|times?)\b", t)):
        hs = [int(x) for x in re.findall(r"\d{1,2}", mm.group(1) + " " + (mm.group(0).split()[-1] if mm.group(0).split()[-1].isdigit() else ""))]
        if mm.group(2) == "pm":
            hs = [h + 12 if h < 12 else h for h in hs]
        hs = [h for h in hs if 5 <= h <= 19]
        if hs:
            p["hours"] = sorted(set(hs))[:5]
            ch.append("hours " + ", ".join(map(str, p["hours"])))
    mm = re.search(r"(?:overhang|chajja|sunshade)s?\s+(?:of\s+)?(\d{2,4})\s*mm", t)
    if mm:
        p["overhang_mm"] = int(mm.group(1))
        ch.append(f"overhang {mm.group(1)} mm")
    mm = re.search(r"\b(?:project|title)\s*(?:name)?\s*(?:is|=|:)\s*([\w .\-]{2,40})", prompt, re.I)
    if mm:
        p.setdefault("title_block", {})["project"] = mm.group(1).strip()
        ch.append("project name")
    return p, ch


def _command_ai():
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.environ.get("ARCHITECT_AI_DIR") and os.path.join(os.environ["ARCHITECT_AI_DIR"], "ai"), os.path.join(here, "..", "..", "extension", "architect_ai", "ai"),
              os.path.join(here, "..", "extension", "architect_ai", "ai")):
        if d and os.path.isfile(os.path.join(d, "command_ai.py")):
            if d not in sys.path:
                sys.path.insert(0, d)
            import command_ai as C
            return C
    return None


SYSTEM = ("You change the options of climate drawing sheets. Reply with ONE JSON object holding only the options to change (a patch). Allowed keys: "
          "base (cad|rendered); paper (A0-A4); orientation (landscape|portrait); scale (20,25,50,75,100,125,150,200,250,300,400,500); line_weight (0.3-3, 1 = normal); "
          "text_scale (0.6-2); labels (true|false); colors (object of token -> #RRGGBB; tokens: sun, shadow, air, air_out, wall, glass, accent, rain, hot, cold, comfort, ground, room); "
          "dates (list of MM-DD, max 4); hours (list of 5-19, max 5); wind_seasons (list of Dec-Feb, Mar-May, Jun-Sep, Oct-Nov); "
          "show (object: monsoon_wind true|false, interior_doors_open true|false); "
          "airflow (object: color #RRGGBB, width 0.3-4 multiplier, arrow filled|open, show_stagnant, show_pressure); overhang_mm (0-1500); "
          "title_block (object: project, client, drawn_by, checked_by, date, revision, location); df_levels (4 ascending numbers, daylight factor %); storey; room (name of the room for the section). "
          "Examples: \"make the airflow arrows blue and thicker, add a monsoon wind diagram, A2 landscape\" -> "
          "{\"airflow\":{\"color\":\"#1f7fd1\",\"width\":1.6},\"show\":{\"monsoon_wind\":true},\"paper\":\"A2\",\"orientation\":\"landscape\"}. "
          "Only include what the user asked for. Never invent other keys. JSON only.")


def ai_patch(prompt, current, provider=None, model=None):
    """Ask the local model (Ollama, qwen3:14b when installed) for a patch. Returns (patch, model_name) or raises."""
    C = _command_ai()
    if C is None:
        raise RuntimeError("the AI helpers (command_ai.py) were not found")
    prov = {"kind": (provider or "local")}
    if model:
        prov["model"] = model
    p = C.provider_settings(prov)
    if p["kind"] == "local" and not model:
        base = p["base_url"].rstrip("/")
        try:
            import urllib.request
            with urllib.request.urlopen(base + "/api/tags", timeout=8) as r:
                names = [m["name"] for m in json.loads(r.read()).get("models", [])]
        except (OSError, ValueError) as e:
            raise RuntimeError(f"the local AI (Ollama) is not running at {base}") from e
        p["model"] = next((n for n in names if n.startswith("qwen3:14b")), None) or C.local_model(base)
    user = f"Current options: {json.dumps({k: v for k, v in current.items() if k in ('base', 'paper', 'orientation', 'scale', 'show', 'airflow', 'dates', 'hours')})}\nRequest: {prompt}"
    answer = C.chat(p, SYSTEM, user)
    return C.salvage(answer), p.get("model")


def spec_job(params):
    """Words -> options. params: prompt, spec (current), provider, model, no_ai. Returns {spec, patch, changes, via, notes}."""
    prompt = str(params.get("prompt") or "").strip()
    if not prompt:
        raise ValueError("write what to change")
    current, _ = sanitize_spec(params.get("spec") or {})
    rp, changes = rule_patch(prompt, current)
    patch = copy.deepcopy(rp)
    via, notes, model = "rules", [], None
    if not params.get("no_ai"):
        try:
            import concurrent.futures as _cf
            ex_ = _cf.ThreadPoolExecutor(max_workers=1)
            fut_ = ex_.submit(ai_patch, prompt, current, params.get("provider"), params.get("model"))
            ex_.shutdown(wait=False)
            try:
                ap, model = fut_.result(timeout=float(params.get("ai_timeout_s") or 45))
            except _cf.TimeoutError:
                raise RuntimeError("the AI took longer than 45 s; the rules read the words instead")
            ap, bad = sanitize_spec(ap)
            if ap:
                patch = K.merge(patch, ap)
                via = f"local AI {model} + rules" if (params.get("provider") in (None, "", "local")) else f"{params.get('provider')} AI + rules"
                changes = changes + [f"AI: {k}" for k in ap if k not in rp]
            notes += bad
        except Exception as e:  # noqa: BLE001 - no AI reachable: the rules still understood part of it
            notes.append(f"AI not used: {str(e)[:160]}")
    patch, bad = sanitize_spec(patch)
    notes += bad
    new = K.merge(current, patch)
    if not patch:
        notes.append("Nothing in the words matched an option: try e.g. 'airflow arrows blue and thicker', 'A2 landscape', 'add a monsoon wind diagram', 'dates 21 Jun and 21 Dec', 'scale 1:75'.")
    return {"spec": new, "patch": patch, "changes": sorted(set(changes)) or ["no change"], "via": via, "model": model, "notes": notes}


# ------------------------------------------------------------------ files
def _browser():
    for b in BROWSERS + [shutil.which("chrome") or "", shutil.which("msedge") or ""]:
        if b and os.path.isfile(b):
            return b
    return None


def _run_browser(args, out, timeout=150):
    b = _browser()
    if not b:
        return False
    prof = tempfile.mkdtemp(prefix="cl_profile_")
    if os.path.exists(out):
        os.remove(out)
    cmd = [b, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars", f"--user-data-dir={prof}"] + args
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t0 = time.time()
        while time.time() - t0 < timeout:
            if p.poll() is not None:
                break
            if os.path.isfile(out) and os.path.getsize(out) > 0 and time.time() - t0 > 2 and time.time() - os.path.getmtime(out) > 1.2:
                break
            time.sleep(0.3)
        if p.poll() is None:
            p.kill()
        try:
            p.wait(timeout=10)
        except Exception:  # noqa: BLE001
            pass
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    return os.path.isfile(out) and os.path.getsize(out) > 0


def _file_url(p):
    return "file:///" + os.path.abspath(p).replace("\\", "/").replace(" ", "%20")


def svg_to_pdf(svg_path, pdf_path, w_mm, h_mm):
    svg_path, pdf_path = os.path.abspath(svg_path), os.path.abspath(pdf_path)
    html = pdf_path[:-4] + ".print.html"
    with open(svg_path, encoding="utf-8") as f:
        body = re.sub(r"^<\?xml[^>]*>\s*", "", f.read())
    with open(html, "w", encoding="utf-8") as f:
        f.write(f'<!doctype html><html><head><meta charset="utf-8"><style>@page{{size:{w_mm}mm {h_mm}mm;margin:0}}html,body{{margin:0;padding:0}}svg{{display:block}}</style></head><body>{body}</body></html>')
    ok = _run_browser(["--no-pdf-header-footer", f"--print-to-pdf={pdf_path}", _file_url(html)], pdf_path)
    os.remove(html) if os.path.isfile(html) else None
    return ok


def svg_to_png(svg_path, png_path, w_mm, h_mm, max_px=3800):
    svg_path, png_path = os.path.abspath(svg_path), os.path.abspath(png_path)
    px_w = w_mm * 96 / 25.4
    scale = min(1.0, max_px / px_w)
    px = (round(px_w * scale), round(h_mm * 96 / 25.4 * scale))
    html = png_path[:-4] + ".shot.html"
    with open(svg_path, encoding="utf-8") as f:
        body = re.sub(r"^<\?xml[^>]*>\s*", "", f.read())
    body = re.sub(r'<svg ([^>]*?)width="[^"]*" height="[^"]*"', r"<svg \1", body, count=1)
    with open(html, "w", encoding="utf-8") as f:
        f.write(f'<!doctype html><html><head><meta charset="utf-8"><style>html,body{{margin:0;padding:0;background:#fff}}svg{{display:block;width:{px[0]}px;height:{px[1]}px}}</style></head><body>{body}</body></html>')
    ok = _run_browser([f"--screenshot={png_path}", f"--window-size={px[0]},{px[1]}", "--force-device-scale-factor=1", "--default-background-color=FFFFFFFF", _file_url(html)], png_path)
    os.remove(html) if os.path.isfile(html) else None
    return ok


# ------------------------------------------------------------------ the job
def _paper(spec, version):
    name = spec.get("paper") or "A1"
    w, h = K.PAPERS.get(name, K.PAPERS["A1"])
    if spec.get("orientation") == "portrait":
        w, h = h, w
    return name, (float(w), float(h))


def _storeys(scene, want):
    names = [s["name"] for s in scene.get("storeys") or []] or sorted({r.get("storey") for r in scene["rooms"]}, key=str)
    names = [n for n in names if any(r.get("storey") == n for r in scene["rooms"])]
    if not names:
        raise ValueError("the scene has no rooms")
    if want in (None, "", "first"):
        return names[:1]
    if want == "all":
        return names
    return [want] if want in names else names[:1]


def build(params, report=None):
    """params: scene, versions, sheets, spec, dir, storey, formats, no_network, render_images. Returns the written files per sheet and version."""
    rep = report or (lambda p, m="": None)
    scene = params["scene"]
    lat, lon = scene.get("lat"), scene.get("lon")
    if lat is None or lon is None:
        raise ValueError("the scene has no location: run a site lookup first")
    off = scene.get("utc_offset_h")
    if off is None:
        off = G.site.guess_offset(float(lat), float(lon))
    spec_in, problems = sanitize_spec(params.get("spec") or {})
    versions = [v for v in (params.get("versions") or ["cad"]) if v in VERSIONS]
    sheets = [s for s in (params.get("sheets") or SHEET_IDS) if s in ALL_SHEETS]
    formats = [f for f in (params.get("formats") or ["svg", "png", "pdf", "dxf"]) if f in ("svg", "png", "pdf", "dxf")]
    out_dir = params.get("dir") or os.path.join(tempfile.gettempdir(), "ArchitectAI", "climate_sheets")
    os.makedirs(out_dir, exist_ok=True)
    sd = scene.get("site")
    rep(0.05, "Climate details")
    storeys = _storeys(scene, params.get("storey") or spec_in.get("storey"))
    year = dt.date.today().year
    det = D.detail(sd, float(lat), float(lon), float(off), year=year, fetch=not params.get("no_network"), facing=((sd or {}).get("height") or {}).get("facing_deg"), obs=(sd or {}).get("obstruction"))
    built, warnings = [], list(problems)
    total = max(1, len(versions) * sum((len(storeys) if sid in STOREY_SHEETS else 1) for sid in sheets))
    done = 0
    import concurrent.futures as _cf
    pool = _cf.ThreadPoolExecutor(max_workers=3)
    jobs = []
    for storey in storeys:
        plan = G.Plan(scene, storey)
        for version in versions:
            spec = K.merge(K.DEFAULT_SPEC, spec_in)
            if version != "custom":
                spec = K.merge(spec, {"base": "rendered" if version == "rendered" else "cad"})
            paper_name, paper = _paper(spec, version)
            style = K.Style(version, spec)
            meta = {"name": scene.get("name"), "place": scene.get("place") or ((sd or {}).get("location") or {}).get("name"), "lat": float(lat), "lon": float(lon), "off": float(off), "year": year}
            vdir = os.path.join(out_dir, version)
            os.makedirs(vdir, exist_ok=True)
            for sid in sheets:
                if storey != storeys[0] and sid not in STOREY_SHEETS:
                    continue  # a whole-house sheet is drawn once, with the first storey
                meta["storey_label"] = storey if (len(storeys) > 1 and sid in STOREY_SHEETS) else None
                rep(0.1 + 0.8 * done / total, f"{SHEET_TITLES[sid]} ({version})")
                code, fn = ALL_SHEETS[sid]
                ctx = W.Ctx(plan, det, sd, style, spec, scene, paper, meta)
                ctx.render_images = params.get("render_images") or []
                t0 = time.time()
                try:
                    cv = fn(ctx)
                except Exception as e:  # noqa: BLE001 - one broken sheet must not lose the others
                    warnings.append(f"{sid} ({version}) not drawn: {type(e).__name__}: {str(e)[:200]}")
                    done += 1
                    continue
                base = os.path.join(vdir, f"CL-{code}_{sid}" + ("" if storey == storeys[0] else "_" + _slug(storey)))
                files = {}
                svg = cv.svg()
                with open(base + ".svg", "w", encoding="utf-8") as f:
                    f.write(svg)
                files["svg"] = base + ".svg"
                if "dxf" in formats and style.mode == "cad":
                    with open(base + ".dxf", "w", encoding="ascii", errors="replace") as f:
                        f.write(cv.dxf())
                    files["dxf"] = base + ".dxf"
                # the browser conversions run in other processes, three at a time, while the next sheet is being drawn here
                if "pdf" in formats:
                    jobs.append((files, "pdf", f"{sid} ({version}): PDF not written (no Chrome or Edge found)", pool.submit(svg_to_pdf, base + ".svg", base + ".pdf", int(paper[0]), int(paper[1]))))
                if "png" in formats:
                    jobs.append((files, "png", f"{sid} ({version}): PNG not written (no Chrome or Edge found)", pool.submit(svg_to_png, base + ".svg", base + ".png", paper[0], paper[1])))
                built.append({"sheet": sid, "title": SHEET_TITLES[sid] + (f" - {storey}" if meta.get("storey_label") else ""), "version": version, "storey": storey, "paper": paper_name, "sheet_no": ctx.sheet_no, "files": files,
                              "seconds": round(time.time() - t0, 1), "items": len(cv.items)})
                done += 1
    for n_, (files_, ext_, warn_, fut_) in enumerate(jobs):
        rep(0.9 + 0.09 * n_ / max(1, len(jobs)), f"Writing PNG and PDF files ({n_ + 1} of {len(jobs)})")
        try:
            ok_ = fut_.result()
        except Exception:  # noqa: BLE001
            ok_ = False
        if ok_:
            files_[ext_] = files_["svg"][:-3] + ext_
        else:
            warnings.append(warn_)
    pool.shutdown(wait=True)
    rep(0.99, "Done")
    return {"dir": out_dir, "built": built, "warnings": warnings + det.get("notes", []), "storeys": storeys, "spec_used": spec_in,
            "climate": {"mode": det.get("mode"), "hourly_source": (det.get("hourly") or {}).get("source"), "wind_source": next((v["source"] for v in (det.get("wind_seasons") or {}).values() if v), None)}}


def _slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", str(s)).strip("_") or "x"


def job(params, report):
    return build(params, report)


def spec_job_entry(params):
    return spec_job(params)


if __name__ == "__main__":  # python climate_sheets.py params.json result.json
    with open(sys.argv[1], encoding="utf-8") as f:
        prm = json.load(f)
    res = build(prm, lambda p, m="": print(f"{p:.2f} {m}", flush=True))
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, default=str)
