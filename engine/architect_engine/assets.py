"""AI4 natural-language design, stage 4: asset resolution. Words -> the engine's own finishes, styles and concepts.

    resolve(area, phrase, room_type=None) -> {id, score, basis, candidates}            when the words name one asset
                                           -> {unresolved: True, candidates, reason}   when they do not
    resolve_style(words) / resolve_concept(words)   -> id or None
    mood_concept(words)                             -> a concept id for moods ("warm", "minimalistic", "elegant") or None
    palettes(n)                                     -> n distinct wall palettes for rooms that must differ

Rules: an asset is never returned outside the pool of its area (a floor is never a wall paint); words that match
nothing, or two things equally well, are reported with candidates and never guessed. Matching order: a synonym
entry, then name words shared with the finish, then colour distance (CIELAB) for a named colour. No AI model here.
"""

import re

from . import concepts as C
from .furniture.finishes import FINISHES
from .furniture.styles import STYLES

AREAS = ("floor", "floor_pattern", "floor_border", "walls", "feature_wall", "ceiling", "ceiling_feature", "panels", "skirting", "rails",
         "lighting", "furniture", "decor")

_NOT_SURFACE = {"rcc", "aac_block", "paint_ext_cream", "gypsum", "gi_steel", "brick_red"}  # structure / exterior, not interior finishes


def _pools():
    from .reference import FLOORS, WALLS  # imported late: reference builds its lists from the concepts
    walls = (set(WALLS) | {f for f, m in FINISHES.items() if m["category"] in ("Paint", "Plaster", "Wallpaper", "Masonry")}) - _NOT_SURFACE
    floors = (set(FLOORS) | {f for f, m in FINISHES.items() if m["category"] in ("Tile", "Concrete")}) - _NOT_SURFACE
    feature = walls | {f for f, m in FINISHES.items() if m["category"] in ("Wood", "Stone", "Tile")}
    return {"floor": sorted(floors), "walls": sorted(walls), "feature_wall": sorted(feature)}


POOLS = _pools()

STOP = {"a", "an", "the", "in", "on", "to", "with", "use", "make", "and", "all", "every", "everywhere", "room", "rooms", "floor",
        "floors", "flooring", "wall", "walls", "ceiling", "please", "house", "whole", "for", "of", "it", "finish", "colour", "color",
        "throughout", "paint", "painted", "feature", "accent"}
MOOD_ONLY = {"warm", "cool", "light", "dark", "soft", "natural", "modern", "elegant", "bright", "neutral", "calm", "plain", "pale"}

# phrase (all its words present) -> finish ids tried in order; only ids in the area's pool count
SYNONYMS = {
    "natural oak": ["oak_floor", "oak_plank_light", "parquet_oak"], "oak": ["oak_floor", "parquet_oak"],
    "oak floor": ["oak_floor"], "oak wood": ["oak_floor"], "light oak": ["oak_plank_light", "laminate_oak"],
    "pale oak": ["oak_plank_light"], "dark oak": ["parquet_dark"], "dark wood": ["parquet_dark"], "dark parquet": ["parquet_dark"],
    "parquet": ["parquet_oak"], "wood": ["oak_floor", "parquet_oak"], "timber": ["oak_floor", "parquet_oak"], "walnut": ["walnut_panel", "parquet_dark"],
    "marble": ["marble_beige", "marble_statuario"], "white marble": ["marble_statuario"], "beige marble": ["marble_beige"],
    "black marble": ["marble_black"], "stone": ["travertine", "sandstone"], "concrete": ["polished_concrete", "microcement"],
    "greige": ["warm_grey_paint"], "grey": ["warm_grey_paint"], "gray": ["warm_grey_paint"], "off white": ["paint_warm_white"],
    "warm white": ["paint_warm_white"], "white": ["white_paint", "paint_warm_white"], "cream": ["paint_warm_white"], "ivory": ["paint_warm_white"],
    "sage": ["sage_paint"], "green": ["sage_paint"], "navy": ["navy_paint"], "blue": ["navy_paint"], "linen": ["wallpaper_linen"],
    "limewash": ["limewash"], "lime wash": ["limewash"], "microcement": ["microcement"], "plaster": ["plaster", "limewash"],
    "terrazzo": ["terrazzo", "terrazzo_beige"], "tile": ["porcelain_beige", "porcelain_white"], "tiles": ["porcelain_beige", "porcelain_white"],
    "porcelain": ["porcelain_beige", "porcelain_white"], "travertine": ["travertine"], "carpet": ["rug_wool"], "rug": ["rug_wool"],
}
COLOURS = {"red": (150, 72, 52), "green": (163, 177, 150), "sage": (163, 177, 150), "blue": (44, 62, 92), "navy": (44, 62, 92),
           "grey": (196, 188, 178), "gray": (196, 188, 178), "beige": (214, 200, 178), "cream": (242, 238, 228), "white": (245, 244, 238),
           "black": (38, 38, 40), "brown": (104, 70, 46), "ochre": (200, 150, 60), "yellow": (222, 196, 120), "terracotta": (168, 88, 58)}
COLOUR_MAX_DE = 28.0  # CIELAB distance beyond which a colour word does not name any finish in the pool

STYLE_WORDS = {"contemporary": "contemporary", "modern": "modern", "minimalist": "modern", "minimalistic": "modern", "minimal": "modern",
               "industrial": "industrial", "japandi": "japandi", "scandinavian": "scandinavian", "scandi": "scandinavian",
               "neoclassical": "neoclassical", "classic": "neoclassical", "classical": "neoclassical", "midcentury": "mid_century", "mid-century": "mid_century"}
CONCEPT_WORDS = {"japandi": "japandi_calm", "scandinavian": "scandinavian_light", "scandi": "scandinavian_light", "industrial": "industrial_loft",
                 "classic": "classic_elegance", "luxury": "modern_luxury", "indian": "modern_indian", "contemporary": "warm_contemporary",
                 "minimalist": "minimalist_calm", "minimal": "minimalist_calm", "traditional": "traditional_indian", "biophilic": "biophilic_green",
                 "mediterranean": "mediterranean_sun", "transitional": "transitional_classic", "deco": "art_deco_neoclassical", "neoclassical": "classic_elegance"}
# mood word prefix -> concept; the first entry whose prefix matches a word wins (specific before general)
MOODS = (("minimal", "minimalist_calm"), ("luxur", "modern_luxury"), ("opulen", "modern_luxury"), ("elegan", "classic_elegance"),
         ("classic", "classic_elegance"), ("japandi", "japandi_calm"), ("calm", "japandi_calm"), ("zen", "japandi_calm"),
         ("biophil", "biophilic_green"), ("industrial", "industrial_loft"), ("warm", "warm_contemporary"), ("cosy", "warm_contemporary"),
         ("cozy", "warm_contemporary"), ("bright", "scandinavian_light"), ("airy", "scandinavian_light"))

# walls for rooms that must differ while the rest of the language stays shared (all in the engine's own wall pool)
PALETTES = ({"name": "sage green", "walls": "sage_paint"}, {"name": "warm grey", "walls": "warm_grey_paint"},
            {"name": "limewash", "walls": "limewash"}, {"name": "linen", "walls": "wallpaper_linen"},
            {"name": "warm white", "walls": "paint_warm_white"}, {"name": "navy", "walls": "navy_paint"})


def words(text):
    """Lower-case words with a plain plural removed."""
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in re.findall(r"[a-z0-9]+", str(text).lower())]


def _name_words(fid):
    return set(words(FINISHES[fid]["name"][3:])) | set(words(fid.replace("_", " ")))


def _de(a, b):
    import numpy as np
    from .reference import lab
    d = lab([list(a), list(b)])
    return float(np.linalg.norm(d[0] - d[1]))


def _rgb(fid):
    return FINISHES[fid]["color"][:3]


def _mood_candidates(ws, pool):
    """Candidates for a bare mood word, by lightness and warmth (CIELAB), so the user can pick one."""
    from .reference import lab
    scored = []
    for f in pool:
        L, a, b = lab([_rgb(f)])[0]
        key = (b if "warm" in ws else -b if "cool" in ws else 0) + (L if {"light", "pale", "bright"} & set(ws) else -L if "dark" in ws else 0)
        if {"neutral", "plain"} & set(ws):  # neutral = little colour: the least saturated, then the lightest
            key += -3 * float((a * a + b * b) ** 0.5) + 0.2 * L
        scored.append((-key, f))
    return [f for _, f in sorted(scored)[:3]]


def resolve(area, phrase, room_type=None):
    """The finish a phrase names for `area` (floor, walls, feature_wall). See the module docstring for the rules."""
    pool = POOLS.get(area)
    if pool is None:
        raise ValueError(f"area {area!r}: no finish pool (one of {', '.join(POOLS)})")
    ws = words(phrase)
    want = [w for w in ws if w not in STOP]
    if not want:
        return {"unresolved": True, "candidates": [], "reason": f"'{phrase}' names no material or colour"}
    # 1. synonyms, longest phrase first
    for key in sorted(SYNONYMS, key=lambda k: -len(k.split())):
        if set(words(key)) <= set(ws):
            hit = [f for f in SYNONYMS[key] if f in pool]
            if hit:
                return {"id": hit[0], "score": 1.0, "basis": f"synonym '{key}'", "candidates": hit[:3]}
    # 2. name words shared with the finish (a mood word alone is not a material)
    meaningful = [w for w in want if w not in MOOD_ONLY]
    scored = sorted(((len(set(meaningful) & _name_words(f)), f) for f in pool), reverse=True)
    if meaningful and scored and scored[0][0] >= 1:
        top = [f for s, f in scored if s == scored[0][0]]
        if len(top) == 1:
            return {"id": top[0], "score": 0.8, "basis": "name words " + ", ".join(sorted(set(meaningful) & _name_words(top[0]))), "candidates": top}
        return {"unresolved": True, "candidates": top[:3], "reason": f"'{phrase}' fits {len(top)} finishes equally"}
    # 3. a named colour -> nearest finish in the pool
    col = next((w for w in ws if w in COLOURS), None)
    if col:
        near = sorted((_de(COLOURS[col], _rgb(f)), f) for f in pool)
        if near[0][0] <= COLOUR_MAX_DE:
            return {"id": near[0][1], "score": round(1 - near[0][0] / 100, 2), "basis": f"colour '{col}' (distance {near[0][0]:.0f})", "candidates": [f for _, f in near[:3]]}
        return {"unresolved": True, "candidates": [f for _, f in near[:3]], "reason": f"no {area} finish is close to {col}"}
    if area == "walls":  # a mood for walls is a colour: offered as paints and plasters, not stone or tile
        pool = [f for f in pool if FINISHES[f].get("category") in ("Paint", "Plaster", "Wallpaper")] or pool
    return {"unresolved": True, "candidates": _mood_candidates(want, pool), "reason": f"'{phrase}' is a mood, not a material: pick one"}


def resolve_style(text):
    for w in re.findall(r"[a-z][a-z-]+", str(text).lower()):
        if w in STYLE_WORDS:
            return STYLE_WORDS[w]
    return None


def resolve_concept(text):
    for w in words(text):
        if w in CONCEPT_WORDS:
            return CONCEPT_WORDS[w]
    return None


def mood_concept(mood_words):
    ws = words(" ".join(mood_words) if not isinstance(mood_words, str) else mood_words)
    for prefix, concept in MOODS:
        if any(w.startswith(prefix) for w in ws):
            return concept
    return None


RELATIVE = {"darker": ("L", -1), "deeper": ("L", -1), "lighter": ("L", 1), "brighter": ("L", 1), "paler": ("L", 1),
            "warmer": ("b", 1), "cooler": ("b", -1), "colder": ("b", -1)}
RELATIVE_OFF_MAX = 12.0  # how far it may drift on the axes not asked about ("darker" grey may not turn sage)
RELATIVE_MIN = 6.0  # CIELAB units the finish must move in the asked direction to count as "darker", "warmer" ...


def relative_words(phrase):
    """[(axis, sign)] for the comparative words in a phrase ('a bit darker' -> [('L', -1)]); [] when there are none."""
    ws = re.findall(r"[a-z]+", str(phrase).lower())
    return [RELATIVE[w] for w in ws if w in RELATIVE]


def relative(area, current, phrase):
    """The finish of `area`'s pool one step from `current` the way the phrase says ('darker', 'warmer'): the same category
    (paint stays paint, wood stays wood), at least RELATIVE_MIN in that direction, and the nearest on the axes not asked
    about (weighted 3x: 'darker' keeps the hue). None if there is none: the caller asks instead of jumping category."""
    pool = POOLS.get(area) or []
    if current not in FINISHES or not relative_words(phrase):
        return None
    from .reference import lab
    L0, a0, b0 = lab([_rgb(current)])[0]
    cat = FINISHES[current].get("category")
    best = []
    for f in pool:
        if f == current or FINISHES[f].get("category") != cat:
            continue
        L, a, b = lab([_rgb(f)])[0]
        d = {"L": L - L0, "a": a - a0, "b": b - b0}
        asked = {ax for ax, _ in relative_words(phrase)}
        off = sum(d[ax] ** 2 for ax in d if ax not in asked) ** 0.5
        if off <= RELATIVE_OFF_MAX and all(d[ax] * s >= RELATIVE_MIN for ax, s in relative_words(phrase)):
            dist = sum((d[ax] ** 2) * (1 if ax in asked else 9) for ax in d) ** 0.5
            best.append((float(dist), f))
    return min(best)[1] if best else None


def palettes(n):
    """n wall palettes, all different while n <= len(PALETTES); beyond that they repeat (the caller says so)."""
    return [PALETTES[i % len(PALETTES)] for i in range(n)]


def known_style(s):
    return s in STYLES


def known_concept(c):
    return c in C.CONCEPTS
