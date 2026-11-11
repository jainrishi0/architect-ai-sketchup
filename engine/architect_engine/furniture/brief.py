"""AI8-M1: custom furniture from a text brief.

    read(text)                     -> {template, params, layout, said, assumed, questions}
    design(text, std="india", n=3) -> {spec, questions, assumptions, alternatives: [{label, params, why, tree, schedule,
                                       joinery, size_mm, parts}], refused}

"Create a 2400 mm wide, 600 mm deep and 2700 mm high wardrobe with three shutters, two drawers, full-length hanging and
adjustable shelves" reads as a wardrobe 2400 x 600 x 2700 with three one-shutter sections: full-length hanging, short
hanging over two drawers, and adjustable shelves. What the brief does not say comes from the standards preset and is
listed as an assumption. A value that makes the piece unsound (a shutter wider than the preset's maximum) is asked
about, and an alternative that respects the limit is offered beside the literal one. Words are read with fixed rules
(no AI-generated code is ever run); the local model is not needed for this.
"""

import re

from .catalog import TEMPLATES, generate

NUM = {"one": 1, "single": 1, "two": 2, "double": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}
TEMPLATE_WORDS = [  # (pattern, template): the first that matches
    (r"\b(wardrobe|almirah|closet|cupboard)\b", "wardrobe"), (r"\b(book ?case|book ?shelf|bookshelves|shelving unit)\b", "bookcase"),
    (r"\b(tv unit|tv console|media unit|entertainment unit)\b", "tv_unit"), (r"\b(chest of drawers|dresser)\b", "dresser"),
    (r"\b(bedside|night ?stand|side table)\b", "bedside"), (r"\b(wall cabinet|wall unit|overhead)\b", "kitchen_wall"),
    (r"\b(base cabinet|kitchen base|base unit)\b", "kitchen_base"), (r"\b(dining table)\b", "dining_table"),
    (r"\b(dining chair|chair)\b", "dining_chair"), (r"\b(coffee table|centre table|center table)\b", "coffee_table"),
    (r"\b(desk|study table|work ?station)\b", "desk"), (r"\b(bed)\b", "bed"), (r"\b(sofa|couch|settee)\b", "sofa_straight")]


def _count(word):
    return NUM.get(word) if not word.isdigit() else int(word)


def _mm(num, unit):
    v = float(num)
    return round(v * {"mm": 1, "cm": 10, "m": 1000, "ft": 304.8, "feet": 304.8, "in": 25.4, "inch": 25.4, "inches": 25.4}.get(unit or "mm", 1))


def read(text):
    low = " " + re.sub(r"[,;]", " ", (text or "").lower()) + " "
    template = next((t for pat, t in TEMPLATE_WORDS if re.search(pat, low)), None)
    if template is None or template not in TEMPLATES:
        raise ValueError("no furniture piece named (a wardrobe, bookcase, TV unit, dresser, bed, sofa, table, desk ...)")
    params, said, assumed, questions = {}, [], [], []
    unit = r"(mm|cm|m|ft|feet|in|inch|inches)?"
    for key, words in (("width", r"wide|width|long|length"), ("depth", r"deep|depth"), ("height", r"high|height|tall")):
        m = re.search(rf"(\d+(?:\.\d+)?)\s*{unit}\s*(?:{words})\b", low) or re.search(rf"\b(?:{words})\s*(?:of\s*)?(\d+(?:\.\d+)?)\s*{unit}", low)
        if m:
            params[key] = _mm(m.group(1), m.group(2))
            said.append(f"{key} {params[key]} mm")
    m = re.search(rf"(\d+(?:\.\d+)?)\s*{unit}\s*x\s*(\d+(?:\.\d+)?)\s*{unit}\s*x\s*(\d+(?:\.\d+)?)\s*{unit}", low)
    if m and not params:  # W x D x H
        u = m.group(6) or m.group(2) or m.group(4)
        params.update(width=_mm(m.group(1), m.group(2) or u), depth=_mm(m.group(3), m.group(4) or u), height=_mm(m.group(5), u))
        said.append(f"size {params['width']} x {params['depth']} x {params['height']} mm")
    layout = {}
    if template == "wardrobe":
        w = r"(\d+|one|two|three|four|five|six|seven|eight|single|double)"
        m = re.search(rf"{w}\s+(?:hinged\s+)?(?:shutters?|doors?|leaf|leaves)\b", low)
        layout["shutters"] = _count(m.group(1)) if m else None
        m = re.search(rf"{w}\s+(?:internal\s+|external\s+)?drawers?\b", low)
        layout["drawers"] = _count(m.group(1)) if m else (1 if re.search(r"\bdrawer\b", low) else 0)
        layout["full_hanging"] = bool(re.search(r"\b(full[- ]length hanging|long hanging|full hanging)\b", low))
        layout["hanging"] = layout["full_hanging"] or bool(re.search(r"\bhanging\b", low))
        layout["shelves"] = bool(re.search(r"\bshel(f|ves)\b", low))
        layout["adjustable"] = bool(re.search(r"\badjustable\b", low))
        if layout["shutters"]:
            said.append(f"{layout['shutters']} shutters")
        if layout["drawers"]:
            said.append(f"{layout['drawers']} drawers")
    for key in ("width", "depth", "height"):
        if key not in params:
            assumed.append(f"{key}: the standard's value (not in the brief)")
    if template == "wardrobe" and "width" not in params:
        questions.append("How wide should the wardrobe be? (the wall it stands on decides it; 1800 mm is assumed)")
    m = re.search(r"\b(laminate|veneer|lacquer|acrylic|glass|walnut|oak|teak)\b", low)
    if m:
        params["finish_word"] = m.group(1)
        said.append(f"finish {m.group(1)}")
    else:
        assumed.append("shutter finish: the standard's laminate (not in the brief)")
    if template == "wardrobe" and not re.search(r"\b(handle|knob|profile|gola|push)\b", low):
        assumed.append("handles: bar handles (not in the brief)")
    return {"template": template, "params": params, "layout": layout, "said": said, "assumed": assumed, "questions": questions}


def _sections(layout, n):
    """n one-shutter sections from the brief's wish list, in a sensible order (long hanging at one end, drawers in the
    middle, shelves at the other end); with no wish list, the generator's default."""
    want = []
    if layout.get("full_hanging") or layout.get("hanging"):
        want.append({"type": "hanging"})
    if layout.get("drawers"):
        want.append({"type": "hanging_drawers", "drawers": layout["drawers"]} if layout.get("hanging") else {"type": "drawers", "drawers": layout["drawers"]})
    if layout.get("shelves"):
        want.append({"type": "shelves", "adjustable": layout.get("adjustable", False)})
    if not want:
        return None
    while len(want) < n:  # more shutters than wishes: the extra sections get shelves, then more hanging
        want.append({"type": "shelves", "adjustable": layout.get("adjustable", False)} if len(want) % 2 else {"type": "hanging"})
    if len(want) > n:  # fewer shutters than wishes: wishes share sections, each still one shutter wide
        want = want[:n]
    return want


def design(text, standards="india", n_alt=3):
    from .spec import load_standards
    r = read(text)
    t, params, layout = r["template"], dict(r["params"]), r["layout"]
    params.pop("finish_word", None)
    questions, assumptions = list(r["questions"]), list(r["assumed"])
    alts = []
    if t == "wardrobe":
        _, std, _ = load_standards(standards)
        smax = std["casework"]["shutter_max_width_mm"]
        W = params.get("width", 1800)
        t_mm = std["boards"]["carcass_mm"]
        n = layout.get("shutters") or max(1, round(W / 900)) * 2
        literal = (W - (n + 1) * t_mm) / n
        n_safe = max(n, -(-int(W - t_mm) // int(smax + t_mm)))
        plans = [(n, f"As briefed: {n} shutters of about {round(literal)} mm")]
        if literal > smax + 1:
            questions.append(f"{n} shutters across {W} mm are about {round(literal)} mm each, wider than the {smax} mm maximum the "
                             f"standard allows for a hinged shutter (they warp and strain the hinges). Keep {n}, or use {n_safe}?")
            plans.append((n_safe, f"{n_safe} shutters of about {round((W - (n_safe + 1) * t_mm) / n_safe)} mm (within the {smax} mm limit)"))
        plans.append((n, f"{n} shutters, mirrored layout"))
        for k, (count, label) in enumerate(plans[:n_alt]):
            secs = _sections(layout, count)
            if secs and k == len(plans[:n_alt]) - 1 and label.endswith("mirrored layout"):
                secs = secs[::-1]
            p = dict(params, sections=[dict(s_, shutters=1) for s_ in secs] if secs else None)
            if p["sections"] is None:
                p.pop("sections")
            alts.append((label, p))
    else:
        alts.append(("As briefed", params))
    out, refused = [], []
    for label, p in alts:
        try:
            g = generate(t, p, standards=standards)
        except (ValueError, RuntimeError) as e:
            refused.append({"label": label, "why": str(e)})
            continue
        out.append({"label": label, "params": p, "tree": g["tree"], "schedule": g["schedule"], "size_mm": g["size_mm"],
                    "parts": g["parts"], "spec": g["spec"]})
    return {"template": t, "said": r["said"], "questions": questions, "assumptions": assumptions, "alternatives": out, "refused": refused}
