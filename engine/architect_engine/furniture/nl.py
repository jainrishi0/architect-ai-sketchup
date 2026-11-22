"""W4: natural-language kernel commands for Studio furniture.

apply(spec_or_params, template, text) -> {params, changes: [...], unknown: [...], notes: [...]}

Reads phrases such as "make it 2400 wide", "depth 600", "7'-10\" high", "2 more shelves", "add 3 drawers", "4 shutters",
"shaker doors", "walnut finish", "white laminate carcass", "no plinth", "loft on top" and turns them into the params the
generators take. Every number is checked against the generator's own limits (read from its spec.number(lo=, hi=) calls, so
this never drifts from casework.py / table.py ...): out of range -> clamped, with a note. Nothing is built here: the caller
feeds `params` to furniture.generate (the Studio update path).

Reuses piece_edits (unit table + the millimetre conversion + handle words) and finishes.FINISHES (finish ids and names).
"""

import functools
import inspect
import re

from .. import piece_edits as PE
from .catalog import FIELDS, ROLES, TEMPLATES
from .finishes import FINISHES

DOOR_STYLES = ["overlay", "inset", "shaker", "glass", "sliding"]  # set as `door_style`; the generator side is added elsewhere
WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
         "eleven": 11, "twelve": 12}
NUMW = r"(\d+|" + "|".join(sorted(WORDS, key=len, reverse=True)) + r")"
NUM, UNIT = PE.NUM, PE.UNIT
AXIS = {"wide": "width", "width": "width", "long": "length", "length": "length", "deep": "depth", "depth": "depth", "high": "height",
        "tall": "height", "height": "height"}
SIGN = PE.SIGN  # wider -> (width, +1) ...
VERBS = {"increase": 1, "raise": 1, "extend": 1, "lengthen": 1, "widen": 1, "reduce": -1, "decrease": -1, "lower": -1, "shorten": -1,
         "cut": -1}
CASEWORK = {"wardrobe", "bedside", "dresser", "tv_unit", "kitchen_base", "kitchen_wall", "bookcase"}
# casework params the generators read through the section list or that are placeholders for generator work in progress
GEN_RANGES = {"shutters": (1, 6), "shelves": (0, 12), "drawers": (0, 8)}  # per section
ALIASES = {"white": "laminate_white", "grey": "laminate_grey", "gray": "laminate_grey", "oak": "oak", "walnut": "walnut", "teak": "teak",
           "rosewood": "rosewood", "charcoal": "charcoal_paint", "black": "charcoal_paint", "navy": "navy_paint", "sage": "sage_paint",
           "cream": "cream_paint", "terracotta": "terracotta_paint", "brass": "brass", "chrome": "chrome", "leather": "leather_tan",
           "marble": "marble_white", "granite": "granite_black", "quartz": "quartz_white", "beige": "fabric_beige", "boucle": "fabric_boucle",
           "velvet": "fabric_green", "plywood": "ply_raw", "ply": "ply_raw"}
ROLE_WORDS = [("hardware", r"\b(handles?|hardware|knobs?|pulls?)\b"), ("carcass", r"\b(carcass|carcase|inside|interior|body|box)\b"),
              ("counter", r"\b(counter\w*|worktop|work top)\b"), ("legs", r"\blegs?\b"), ("headboard", r"\bheadboard\b"),
              ("fabric", r"\b(fabric|upholster\w*|cover|cloth)\b"), ("top", r"\b(top|tabletop)\b"), ("frame", r"\bframe\b"),
              ("shutter", r"\b(shutters?|doors?|fronts?|outside|outer|facade)\b")]
FILLER = re.compile(r"^(please|can you|could you|make it|make|set|change|it|the|a|to|and|then|also|now|just|with|in|on)?\s*$")


def _tokens(s):
    return re.findall(r"[a-z0-9]+", s.lower())


@functools.lru_cache(maxsize=None)
def _source(template):
    return inspect.getsource(TEMPLATES[template][2])


@functools.lru_cache(maxsize=None)
def _limits(template):
    """{key: (lo, hi)} for the numbers the generator reads, from its own spec.number(...) lines; {key: None} for other keys."""
    out = {}
    for line in _source(template).splitlines():
        for m in re.finditer(r"spec\.(number|choice|get)\(\s*[\"'](\w+)[\"']", line):
            lo = re.search(r"\blo=(-?\d+(?:\.\d+)?)", line)
            hi = re.search(r"\bhi=(-?\d+(?:\.\d+)?)", line)
            out[m.group(2)] = (float(lo.group(1)) if lo else 1.0, float(hi.group(1)) if hi else 20000.0) if m.group(1) == "number" else None
    for key, _, kind, _ in FIELDS.get(template, ()):
        if key not in out:
            out[key] = (1.0, 20000.0) if kind in ("length", "int") else None
    return out


def _generator_reads(template, key):
    """Does the generator (or the shared casework code) read this key yet? (door_style / plinth / loft arrive from other work)"""
    from . import casework
    return key in _source(template) or any(f'"{key}"' in inspect.getsource(f) for f in (casework.cabinet, casework._door_style))


@functools.lru_cache(maxsize=None)
def _defaults(template):
    from .catalog import generate
    try:
        p = generate(template, {}, lod=1)["spec"]["params"]
        return {k: v.get("value") for k, v in p.items() if isinstance(v, dict)}
    except Exception:  # noqa: BLE001  a template that cannot build with defaults just has no default to offer
        return {}


def _field(template, key):
    return next((f for f in FIELDS.get(template, ()) if f[0] == key), None)


def _ftin(text):
    """6'-4", 6 ft 4 in, 6' 4" -> millimetres written as plain 'N mm' so the unit regexes below see one number."""
    def conv(m):
        ft, inch = float(m.group(1)), float(m.group(2) or 0)
        return f"{round((ft * 12 + inch) * 25.4)} mm"
    t = re.sub(r"(\d+(?:\.\d+)?)\s*(?:'|ft|feet|foot)\s*-?\s*(?:(\d+(?:\.\d+)?)\s*(?:\"|in\b|inch(?:es)?))?", conv, text)
    return re.sub(r"(\d+(?:\.\d+)?)\s*(?:\"|inch(?:es)?\b)", lambda m: f"{round(float(m.group(1)) * 25.4)} mm", t)


def _to_mm(num, unit, notes):
    v = float(num)
    if unit:
        return PE._mm(v, unit)
    if v <= 10:
        notes.append(f"{num} has no unit: read as metres")
        return v * 1000
    if v < 150:
        notes.append(f"{num} has no unit: read as centimetres")
        return v * 10
    return v


def _count(tok):
    return int(tok) if tok.isdigit() else WORDS[tok]


class _Ctx:
    def __init__(self, base, template, spec):
        self.template, self.base, self.spec = template, dict(base), spec
        self.params = dict(base)
        self.changes, self.notes, self.unknown, self.pending = [], [], [], []
        self.limits = _limits(template)

    def current(self, key):
        """The value now: what the user set, else what the spec resolved, else the generator's standard."""
        if key in self.params:
            return self.params[key]
        if self.spec and key in (self.spec.get("params") or {}):
            return self.spec["params"][key].get("value")
        return _defaults(self.template).get(key)

    def put(self, key, value, why, note=None):
        old = self.current(key)
        self.params[key] = value
        row = {"key": key, "from": old, "to": value, "why": why}
        if note:
            row["note"] = note
        self.changes.append(row)
        if key in ("door_style", "plinth", "loft") and not _generator_reads(self.template, key):
            if key not in self.pending:
                self.pending.append(key)

    def length(self, key, mm, why):
        lim = self.limits.get(key)
        if key not in self.limits:
            self.unknown.append(f"{why} ({self.template} has no '{key}')")
            return False
        lo, hi = lim or (1.0, 20000.0)
        v, note = mm, None
        if not lo <= mm <= hi:
            v = min(max(mm, lo), hi)
            note = f"{round(mm)} mm is outside {round(lo)} to {round(hi)} mm for a {self.template}: clamped to {round(v)}"
            self.notes.append(note)
        self.put(key, int(round(v)), why, note)
        return True

    def integer(self, key, n, why):
        lim = self.limits.get(key)
        if key not in self.limits:
            return False
        lo, hi = lim or (0.0, 99.0)
        v, note = int(n), None
        if not lo <= n <= hi:
            v = int(min(max(n, lo), hi))
            note = f"{n} is outside {int(lo)} to {int(hi)} for {key}: clamped to {v}"
            self.notes.append(note)
        self.put(key, v, why, note)
        return True

    def choice(self, key, value, why):
        f = _field(self.template, key)
        if f and f[3] and value not in f[3]:
            self.unknown.append(f"{why}: {self.template} offers {key} = {', '.join(f[3])}")
            return False
        if f is None and key not in self.limits and key not in ("door_style",):
            return False
        self.put(key, value, why)
        return True


# ---- section edits (wardrobe-like casework keeps its inside as a list of sections) ----------------------------------------
def _sections(c):
    s = c.params.get("sections")
    if s is None and c.spec and "width" not in c.params:  # the stored piece's own sections, while its width is unchanged
        s = ((c.spec.get("params") or {}).get("sections") or {}).get("value")
    if isinstance(s, list) and s:
        return [dict(x) for x in s]
    w = c.current("width") or 1800
    n = max(1, round(float(w) / 900))
    return [{"type": "hanging_drawers", "drawers": 2} if i % 2 == 0 else {"type": "shelves"} for i in range(n)]


def _clampn(c, kind, n, why):
    lo, hi = GEN_RANGES[kind]
    if not lo <= n <= hi:
        v = min(max(n, lo), hi)
        c.notes.append(f"{n} {kind} per section is outside {lo} to {hi}: clamped to {v}")
        return v
    return n


def _set_shutters(c, total, why):
    secs = _sections(c)
    if total < len(secs):
        secs = secs[:total]
        c.notes.append(f"{total} shutters: the unit is cut to {total} section(s), one shutter each")
    base, extra = divmod(total, len(secs))
    for i, s in enumerate(secs):
        s["shutters"] = _clampn(c, "shutters", base + (1 if i < extra else 0), why)
    c.put("sections", secs, why)


def _drawers(c, n, relative, why):
    t = c.template
    if t in ("dresser",):
        cols = int(c.current("columns") or 1)
        rows = int(c.current("drawers_per_column") or 3)
        rows = rows + (-(-n // cols) if relative else 0) if relative else max(1, round(n / cols))
        return c.integer("drawers_per_column", rows, why)
    if t == "kitchen_base":
        cur = int(c.current("drawers") or 0)
        return c.integer("drawers", cur + n if relative else n, why)
    if t in ("wardrobe", "bookcase", "bedside", "tv_unit"):
        if t != "wardrobe":
            c.unknown.append(f"{why} ({t} drawer layout is fixed by its generator)")
            return False
        secs = _sections(c)
        hit = [s for s in secs if s.get("type") in ("hanging_drawers", "drawers")]
        if not hit:
            secs[-1] = {"type": "hanging_drawers", "drawers": 0}
            hit = [secs[-1]]
        if relative:
            hit[0]["drawers"] = _clampn(c, "drawers", int(hit[0].get("drawers") or 0) + n, why)
        else:
            left = n
            for i, s in enumerate(hit):
                give = left if i == len(hit) - 1 else min(left, int(s.get("drawers") or 2))
                s["drawers"], left = _clampn(c, "drawers", give, why), left - give
        c.put("sections", secs, why)
        return True
    return False


def _shelves(c, n, relative, why):
    t = c.template
    if t not in ("wardrobe",):
        c.unknown.append(f"{why} ({t} shelf count is automatic from its height in this generator; change the height)")
        return False
    secs = _sections(c)
    hit = [s for s in secs if s.get("type") == "shelves"]
    if not hit:
        secs[-1] = {"type": "shelves"}
        hit = [secs[-1]]
        c.notes.append("no shelf section existed: the last section became a shelf section")
    for s in hit:
        cur = s.get("shelves")
        if cur is None:  # automatic count: about one shelf per 380 mm of the inside height
            cur = max(1, int(((c.current("height") or 2100) - 136) // 380))
            c.notes.append(f"shelf count was automatic (about {cur}): estimated from the height")
        s["shelves"] = _clampn(c, "shelves", cur + n if relative else n, why)
    c.put("sections", secs, why)
    return True


# ---- finishes ---------------------------------------------------------------------------------------------------------------
FABRIC_ALIASES = {"grey": "fabric_grey", "gray": "fabric_grey", "beige": "fabric_beige", "green": "fabric_green", "charcoal": "fabric_charcoal",
                  "cream": "fabric_boucle", "brown": "leather_tan", "tan": "leather_tan", "white": "bedding_white", "sand": "bedding_sand"}


def match_finish(clause, fabric=False):
    """Best finish id named in the clause, or None. Whole names / ids beat single colour words; fabric=True reads a bare colour as a cloth."""
    toks = set(_tokens(clause))
    best, score = None, 0
    for fid, f in FINISHES.items():
        name = re.sub(r"\(.*?\)", "", f["name"][3:]).lower()
        nt = _tokens(name)
        s = 0
        if nt and set(nt) <= toks:
            s = 10 * len(nt)
        if fid.replace("_", " ") in clause.lower():
            s = max(s, 10 * len(_tokens(fid)) + 1)
        if s > score:
            best, score = fid, s
    if best is None:
        for w in _tokens(clause):
            if fabric and w in FABRIC_ALIASES:
                return FABRIC_ALIASES[w]
            if w in ALIASES:
                return ALIASES[w]
    return best


def _role(c, clause, fid):
    """(role, explicit): the role a finish phrase is for. Words in the clause decide; else the template's main surface."""
    roles = ROLES.get(c.template, [])
    for role, pat in ROLE_WORDS:
        if role in roles and re.search(pat, clause):
            return role, True
    for role in ("shutter", "top", "fabric", "frame", "carcass"):
        if role in roles:
            return role, False
    return (roles[0] if roles else None), False


# ---- the clause reader ------------------------------------------------------------------------------------------------------
def _clauses(text):
    t = _ftin(text.lower().replace("×", " x "))
    t = re.sub(r"(?<=\d)\s*[x*]\s*(?=\d)", " x ", t)
    parts = re.split(r"[;,\n]+|\bthen\b|\band also\b|\balso\b|\band\b|\bwith\b", t)
    return [p.strip(" .") for p in parts if p.strip(" .")]


def _dims(c, cl):
    """Sizes in one clause. True when something was read."""
    hit = False
    wkey = "width" if "width" in c.limits or "length" not in c.limits else "length"

    def key(axis):
        return wkey if axis in ("width", "length") else axis

    m = re.search(NUM + r"\s*" + UNIT + r"?\s*x\s*" + NUM + r"\s*" + UNIT + r"?(?:\s*x\s*" + NUM + r"\s*" + UNIT + r"?)?", cl)
    if m:  # W x D (x H)
        g = m.groups()
        for k, num, un in ((wkey, g[0], g[1] or g[3]), ("depth", g[2], g[3]), ("height", g[4], g[5] or g[3])):
            if num is not None and c.length(k, _to_mm(num, un, c.notes), f"{k} {num}"):
                hit = True
        return hit
    for m in re.finditer(r"(?:\bby\s+)?" + NUM + r"\s*" + UNIT + r"?\s*(?:more\s+|extra\s+)?(" + "|".join(SIGN) + r")\b", cl):
        axis, sign = SIGN[m.group(3)]
        ak = key(axis)
        cur = c.current(ak)
        if cur is None or ak not in c.limits:
            c.unknown.append(m.group(0))
            continue
        c.length(ak, float(cur) + sign * _to_mm(m.group(1), m.group(2) or "mm", c.notes), f"{m.group(3)} by {m.group(1)}")
        hit = True
    if hit:
        return True
    for m in re.finditer(r"\b(" + "|".join(SIGN) + r")\s+by\s+" + NUM + r"\s*" + UNIT + r"?", cl):
        axis, sign = SIGN[m.group(1)]
        ak = key(axis)
        cur = c.current(ak)
        if cur is None or ak not in c.limits:
            c.unknown.append(m.group(0))
            continue
        c.length(ak, float(cur) + sign * _to_mm(m.group(2), m.group(3) or "mm", c.notes), m.group(0))
        hit = True
    for m in re.finditer(r"\b(" + "|".join(VERBS) + r")\s+(?:the\s+)?(width|height|depth|length)\s+by\s+" + NUM + r"\s*" + UNIT + r"?", cl):
        ak = key(AXIS[m.group(2)])
        cur = c.current(ak)
        if cur is None or ak not in c.limits:
            c.unknown.append(m.group(0))
            continue
        c.length(ak, float(cur) + VERBS[m.group(1)] * _to_mm(m.group(3), m.group(4) or "mm", c.notes), m.group(0))
        hit = True
    if hit:
        return True
    for m in re.finditer(NUM + r"\s*" + UNIT + r"?\s*(wide|long|deep|high|tall)\b", cl):
        if c.length(key(AXIS[m.group(3)]), _to_mm(m.group(1), m.group(2), c.notes), m.group(0)):
            hit = True
    for m in re.finditer(r"\b(width|length|depth|height)\s*(?:of|to|=|:|at|is)?\s*" + NUM + r"\s*" + UNIT + r"?", cl):
        if c.length(key(AXIS[m.group(1)]), _to_mm(m.group(2), m.group(3), c.notes), m.group(0)):
            hit = True
    return hit


def _counts(c, cl):
    hit = False
    for m in re.finditer(r"\b(?:add\s+|with\s+|needs?\s+|want\s+)?" + NUMW + r"\s+(more|extra|additional|less|fewer)?\s*(shelf|shelves|drawers?|shutters?|doors?)\b", cl):
        n, rel, what = _count(m.group(1)), m.group(2), m.group(3)
        relative = rel is not None or bool(re.search(r"\badd\s+" + re.escape(m.group(1)) + r"\b", cl))
        if rel in ("less", "fewer"):
            n = -n
        if what.startswith(("door", "shutter")) and re.search(r"\b(sliding|glass|shaker|inset|overlay)\s+(doors?|shutters?)\b", cl) and m.group(1) in ("a", "an"):
            continue  # "a sliding door": a style, not a count
        if what.startswith("shel"):
            ok = _shelves(c, n, relative, m.group(0))
        elif what.startswith("drawer"):
            ok = _drawers(c, n, relative, m.group(0))
        else:
            if c.template == "wardrobe":
                ok = True
                secs = _sections(c)
                per = max(1, -(-int((c.current("width") or 1800) / len(secs)) // 600))  # the generator: ceil(span / 600)
                tot = sum(int(s.get("shutters") or per) for s in secs)
                _set_shutters(c, tot + n if relative else n, m.group(0))
            elif c.template == "kitchen_base":
                ok = c.integer("drawers", 0, m.group(0) + " (shutter base: 0 drawers)")
            else:
                c.unknown.append(f"{m.group(0)} (shutter count is automatic for a {c.template})")
                ok = False
        hit = hit or ok
    m = re.search(r"\b(\d+|" + "|".join(WORDS) + r")\s*[- ]?(?:seater|seat)s?\b", cl)
    if m and any(f[0] == "seats" for f in FIELDS.get(c.template, ())):
        hit = c.integer("seats", _count(m.group(1)), m.group(0)) or hit
    m = re.search(r"\b" + NUMW + r"\s*(columns?|bays?)\b", cl)
    if m and "columns" in c.limits:
        hit = c.integer("columns", _count(m.group(1)), m.group(0)) or hit
    return hit


def _styles(c, cl):
    hit = False
    for st in ("shaker", "sliding", "glass", "inset", "overlay", "flush"):
        if re.search(r"\b" + st + r"\b", cl) and (st != "glass" or re.search(r"glass\s+(doors?|shutters?|fronts?)|glazed", cl)) \
                and (st != "sliding" or re.search(r"sliding\s+(doors?|shutters?|wardrobe)|slider", cl) or c.template in CASEWORK):
            if c.template in CASEWORK:
                c.put("door_style", "overlay" if st == "flush" else st, f"{st} doors")
                hit = True
            else:
                c.unknown.append(f"{st} doors (a {c.template} has no doors)")
            break
    if PE.HANDLE_NONE.search(cl):
        hit = c.choice("handle_style", "none", "no handles") or hit
    else:
        m = PE.HANDLE.search(cl)
        if m:
            hit = c.choice("handle_style", m.group(1), m.group(0)) or hit
    if re.search(r"\b(no|without|remove|drop)\s+(?:the\s+|a\s+)?plinth\b|\bplinth[- ]?less\b", cl):
        c.put("plinth", False, "no plinth")
        hit = True
    elif re.search(r"\b(with|add|include|keep)\s+(?:a\s+|the\s+)?plinth\b", cl):
        c.put("plinth", True, "with plinth")
        hit = True
    if re.search(r"\b(no|without|remove)\s+(?:a\s+|the\s+)?loft\b", cl):
        c.put("loft", False, "no loft")
        hit = True
    elif re.search(r"\bloft\b", cl):
        c.put("loft", True, "loft on top")
        hit = True
    if c.template == "tv_unit":
        if re.search(r"\b(floating|wall[- ]mounted|wall hung)\b", cl):
            hit = c.choice("floating", True, "floating") or hit
        elif re.search(r"\b(floor[- ]standing|on the floor|with legs)\b", cl):
            hit = c.choice("floating", False, "floor standing") or hit
    if c.template == "bed":
        m = re.search(r"\b(single|double|queen|king)\b", cl)
        if m:
            hit = c.choice("size", m.group(1), m.group(0)) or hit
    return hit


def _finish(c, cl):
    role, explicit = _role(c, cl, None)
    fid = match_finish(cl, fabric=role in ("fabric", "mattress", "bedding"))
    if not fid:
        return False
    if not re.search(r"\b(finish|laminate|colou?r|veneer|paint|polish|material|stain|texture|shutters?|doors?|carcass|top|legs?|fabric|handles?|made|in|of|use)\b", cl) \
            and not re.fullmatch(r"\W*[a-z ]{3,24}\W*", cl):
        return False
    if re.search(NUM, cl) and not re.search(r"\b(finish|laminate|veneer|paint)\b", cl):
        return False
    cat = FINISHES[fid]["category"]
    if not explicit:  # a metal or stone named without a role belongs to the hardware / the counter
        roles = ROLES.get(c.template, [])
        if cat == "Metal" and "hardware" in roles:
            role = "hardware"
        elif cat == "Stone" and "counter" in roles:
            role = "counter"
    if not role:
        c.unknown.append(f"{cl} (no finish role on a {c.template})")
        return False
    c.put(f"material_{role}", fid, f"{FINISHES[fid]['name'][3:]} on {role}")
    return True


def apply(spec_or_params, template=None, text=""):
    """Apply a natural-language command to a piece. `spec_or_params`: a stored spec ({template, params: {key: {value, source}}})
    or a plain params dict. Returns {template, params (user values after the command: feed to furniture.generate), changes,
    unknown (phrases not understood), notes (clamps, assumptions), pending_generator (keys the generator does not read yet)}."""
    spec = spec_or_params if isinstance(spec_or_params, dict) and isinstance(spec_or_params.get("params"), dict) and "template" in spec_or_params else None
    template = template or (spec or {}).get("template")
    if template not in TEMPLATES:
        raise ValueError(f"unknown furniture template {template!r}")
    if spec:
        base = {k: p["value"] for k, p in spec["params"].items() if isinstance(p, dict) and p.get("source") == "user"}
    else:
        base = dict(spec_or_params or {})
    c = _Ctx(base, template, spec)
    for cl in _clauses(text or ""):
        n0 = len(c.changes)
        ok = False
        for fn in (_dims, _counts, _styles, _finish):
            ok = bool(fn(c, cl)) or ok
        if not ok and len(c.changes) == n0 and not FILLER.match(cl) and not any(cl in u for u in c.unknown):
            c.unknown.append(cl)
    return {"template": template, "params": c.params, "changes": c.changes, "unknown": c.unknown, "notes": c.notes,
            "pending_generator": c.pending}
