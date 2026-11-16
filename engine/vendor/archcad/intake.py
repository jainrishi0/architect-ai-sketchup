"""The brief interview: every question a designer asks before drawing, asked only where the answer is still missing.

A project starts from a one-line description, a file of answers, or nothing. `missing()` lists the questions still
open (those that apply to the building type), `ask()` puts them to a person in a terminal, and `to_brief()` turns the
answers into the generator's brief through the same parser the one-line description uses (`describe`), so an
interview and a sentence give the same drawings.

The building questions (type, plot, facing, floors, rooms, extras, vastu, access, luxury, ceiling, city) shape the
plans and every drawing made from them. The preference questions (style, budget, flooring, kitchen shape, wardrobe
shutters, false ceiling, air conditioning, services, references) are recorded in the brief and printed in its notes
for the designer; the generator does not yet change its drawings by them (said in the note itself).

Answers files are plain `key=value` lines (lists comma separated), so AutoCAD's ARCHAI command can write one."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from archcad.describe import EXTRAS, describe, parse_rules

TYPES = ("house", "apartment", "office", "hotel", "restaurant", "shop")
CITIES = ("bengaluru", "mumbai", "delhi", "chennai", "hyderabad", "pune", "kolkata", "ahmedabad", "other")


@dataclass(frozen=True)
class Question:
    key: str
    prompt: str
    kind: str  # "choice", "multi", "number", "yesno", "text"
    choices: tuple[str, ...] = ()
    default: str = ""
    when: Callable[[dict[str, str]], bool] = lambda a: True  # noqa: E731
    shapes_drawings: bool = True  # False: recorded for the designer, not yet used by the generator


def _house(a: dict[str, str]) -> bool:
    return a.get("type", "house") == "house"


def _is(*types: str) -> Callable[[dict[str, str]], bool]:
    return lambda a: a.get("type", "house") in types


QUESTIONS: tuple[Question, ...] = (
    Question("type", "Building type", "choice", TYPES, "house"),
    Question("name", "Project name", "text", (), "New Project"),
    Question("city", "City (for its bye-laws)", "choice", CITIES, "bengaluru"),
    # the plot
    Question("plot_width", "Plot frontage (along the road)", "number", (), "", _is("house", "apartment")),
    Question("plot_depth", "Plot depth (away from the road)", "number", (), "", _is("house", "apartment")),
    Question("unit", "Plot sizes in", "choice", ("ft", "m"), "ft", _is("house", "apartment")),
    Question("facing", "Side the road and entrance face", "choice", ("N", "E", "S", "W"), "E", _is("house", "apartment")),
    # the house
    Question("floors", "Floors (1 = single storey, 2 = duplex)", "choice", ("1", "2"), "1", _house),
    Question("bhk", "Bedrooms (0 = studio)", "number", (), "2", _is("house", "apartment")),
    Question("extras", "Extra rooms", "multi", tuple(EXTRAS), "", _house),
    Question("vastu", "Plan to vastu", "yesno", (), "no", _house),
    Question("accessible", "Elders or wheelchair users in the family", "yesno", (), "no", _house),
    Question("luxury", "Luxury house or villa (wider passages, security cabin)", "yesno", (), "no", _house),
    Question("ceiling_mm", "Floor-to-ceiling height in mm (blank = standard)", "number", (), "", _house),
    # other building types
    Question("storeys", "Floors in the block including the stilt", "number", (), "5", _is("apartment")),
    Question("flats", "Flats per floor", "number", (), "2", _is("apartment")),
    Question("stilt", "Stilt parking on the ground floor", "yesno", (), "yes", _is("apartment")),
    Question("people", "People to seat", "number", (), "40", _is("office")),
    Question("rooms", "Guest rooms", "number", (), "40", _is("hotel")),
    Question("seats", "Covers (seats)", "number", (), "60", _is("restaurant")),
    Question("area", "Shop floor area in m2", "number", (), "100", _is("shop")),
    # preferences: recorded for the designer
    Question("style", "Interior style", "choice", ("modern", "contemporary", "minimal", "classic", "traditional indian"), "contemporary",
             shapes_drawings=False),
    Question("budget", "Budget tier", "choice", ("economy", "standard", "premium", "luxury"), "standard", shapes_drawings=False),
    Question("flooring", "Main flooring", "choice", ("vitrified tile", "marble", "granite", "wooden"), "vitrified tile", shapes_drawings=False),
    Question("kitchen", "Kitchen counter shape", "choice", ("auto", "L", "U", "parallel", "straight"), "auto", _is("house", "apartment"),
             shapes_drawings=False),
    Question("wardrobe", "Wardrobe shutters", "choice", ("hinged", "sliding"), "hinged", _is("house", "apartment", "hotel"),
             shapes_drawings=False),
    Question("false_ceiling", "False ceiling in", "choice", ("living and bedrooms", "all rooms", "wet areas only", "none"),
             "living and bedrooms", shapes_drawings=False),
    Question("ac_rooms", "Air-conditioned rooms", "multi", ("living", "bedrooms", "all", "none"), "bedrooms", shapes_drawings=False),
    Question("services", "Services to provide for", "multi", ("solar water", "solar power", "overhead tank", "sump", "inverter", "cctv",
                                                           "ev charging"), "overhead tank,sump", shapes_drawings=False),
    Question("references", "Reference images or plans (file paths, comma separated)", "text", (), "", shapes_drawings=False),
)
BY_KEY = {q.key: q for q in QUESTIONS}


def prefill(text: str) -> dict[str, str]:
    """Answers a one-line description already gives (the rules parser only: exact for what it sees)."""
    if not text.strip():
        return {}
    t = text.lower()
    out: dict[str, str] = {}
    for typ, words in (("apartment", ("apartment", "flats per floor", "stilt")), ("office", ("office", "workspace", "coworking")),
                       ("hotel", ("hotel",)), ("restaurant", ("restaurant", "cafe")), ("shop", ("shop", "showroom", "boutique"))):
        if any(w in t for w in words):
            out["type"] = typ
            break
    else:
        if any(w in t for w in ("bhk", "house", "villa", "bungalow", "duplex", "studio", "bedroom")):
            out["type"] = "house"
    r = parse_rules(text)
    if r.get("plot_width"):
        out |= {"plot_width": f"{r['plot_width']:g}", "plot_depth": f"{r['plot_depth']:g}", "unit": r.get("unit") or "ft"}
    if r.get("facing"):
        out["facing"] = r["facing"]
    if "bhk" in t or "studio" in t or "bedroom" in t:
        out["bhk"] = str(r["bhk"])
    if r.get("floors", 1) > 1:
        out["floors"] = str(r["floors"])
    for k in ("vastu", "accessible", "luxury"):
        if r.get(k):
            out[k] = "yes"
    if r.get("extras"):
        out["extras"] = ",".join(r["extras"])
    from archcad.city_rules import detect
    city = detect(text)
    if city:
        out["city"] = city
    return out


def missing(answers: dict[str, str]) -> list[Question]:
    """The questions still open for this building type, in interview order."""
    return [q for q in QUESTIONS if q.key not in answers and q.when(answers)]


def check(q: Question, value: str) -> str:
    """The answer in its stored form, or ValueError with what is expected."""
    v = value.strip()
    if v == "":
        if q.default == "" and q.kind == "number" and q.key in ("plot_width", "plot_depth"):
            raise ValueError("a number is needed")
        return q.default
    if q.kind == "number":
        n = float(v)
        if n < 0:
            raise ValueError("must not be negative")
        return f"{n:g}"
    if q.kind == "yesno":
        if v.lower() not in ("y", "yes", "n", "no"):
            raise ValueError("answer yes or no")
        return "yes" if v.lower().startswith("y") else "no"
    if q.kind == "choice":
        m = [c for c in q.choices if c.lower() == v.lower()] or [c for c in q.choices if c.lower().startswith(v.lower())]
        if len(m) != 1:
            raise ValueError("choose one of: " + ", ".join(q.choices))
        return m[0]
    if q.kind == "multi":
        items = [x.strip().lower() for x in v.split(",") if x.strip()]
        bad = [x for x in items if x not in [c.lower() for c in q.choices]]
        if bad:
            raise ValueError("not in the list: " + ", ".join(bad) + "; choose from " + ", ".join(q.choices))
        return ",".join(items)
    return v


def ask(answers: dict[str, str], read: Callable[[str], str] = input, write: Callable[[str], None] = print) -> dict[str, str]:
    """Put every open question to a person, re-asking until the answer is valid; returns the completed answers."""
    out = dict(answers)
    while True:
        open_ = missing(out)
        if not open_:
            return out
        q = open_[0]
        opts = f" [{'/'.join(q.choices)}]" if q.kind in ("choice", "multi") else " [yes/no]" if q.kind == "yesno" else ""
        hint = f" (Enter = {q.default})" if q.default else ""
        while True:
            try:
                out[q.key] = check(q, read(f"{q.prompt}{opts}{hint}: "))
                break
            except ValueError as e:
                write(f"  {e}")


def read_answers(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            k = k.strip()
            if k in BY_KEY:
                out[k] = check(BY_KEY[k], v)
            elif k == "description":  # the one-line description, its answers taken as given
                out = prefill(v) | out
    return out


def _text(a: dict[str, str]) -> str:
    """The one-line description the answers amount to (what `describe` reads)."""
    city = "" if a.get("city", "other") == "other" else f" in {a['city']}"
    typ = a.get("type", "house")
    if typ == "apartment":
        n = int(float(a.get("storeys", "5")))
        stilt = a.get("stilt", "yes") == "yes"
        head = f"stilt + {n - 1}" if stilt else f"g + {n - 1}"
        return f"{head} apartment block {a.get('flats', '2')} flats per floor {a.get('bhk', '2')}bhk{city}"
    if typ == "office":
        return f"office for {a.get('people', '40')} people{city}"
    if typ == "hotel":
        return f"hotel with {a.get('rooms', '40')} rooms{city}"
    if typ == "restaurant":
        return f"restaurant with {a.get('seats', '60')} seats{city}"
    if typ == "shop":
        return f"retail shop of {a.get('area', '100')} m2{city}"
    bhk = int(float(a.get("bhk", "2")))
    words = ["studio" if bhk == 0 else f"{bhk}bhk"]
    if a.get("plot_width") and a.get("plot_depth"):
        unit = "feet" if a.get("unit", "ft") == "ft" else "m"
        words.append(f"on a {a['plot_width']} by {a['plot_depth']} {unit} plot")
    if a.get("facing"):
        words.append({"N": "north", "E": "east", "S": "south", "W": "west"}[a["facing"]] + " facing")
    if a.get("floors") == "2":
        words.append("duplex")
    words += [e for e in a.get("extras", "").split(",") if e]
    if a.get("vastu") == "yes":
        words.append("vastu")
    if a.get("accessible") == "yes":
        words.append("wheelchair accessible")
    if a.get("luxury") == "yes":
        words.append("luxury villa")
    return " ".join(words) + city


def to_brief(a: dict[str, str]) -> dict[str, Any]:
    """The generator's brief from the answers: the plan through `describe`, then the project's name, ceiling height and the
    recorded preferences."""
    brief, _, _ = describe(_text(a), use_llm=False)
    name = a.get("name") or brief.get("name") or "New Project"
    brief["name"] = name
    if "commercial" in brief:
        brief["commercial"]["name"] = name
    if a.get("ceiling_mm"):
        ceil = float(a["ceiling_mm"])
        if not 2400 <= ceil <= 4500:
            raise ValueError("ceiling height must be 2400-4500 mm")
        brief["ceiling_mm"] = ceil
        brief["storey_height_mm"] = max(float(brief.get("storey_height_mm", 3000)), ceil + 250)
    prefs = {q.key: a[q.key] for q in QUESTIONS if not q.shapes_drawings and a.get(q.key)}
    brief["preferences"] = prefs
    brief["intake"] = {"answers": a, "description": _text(a)}
    if prefs:
        brief.setdefault("notes", []).append(
            "CLIENT PREFERENCES (for the designer; the generated drawings do not yet follow them): "
            + "; ".join(f"{BY_KEY[k].prompt.lower()}: {v.replace(',', ', ')}" for k, v in prefs.items()) + ".")
    return brief


def questions_lisp(qs: list[Question]) -> str:
    """The open questions as an AutoLISP list (what ARCHAI loads): ((key prompt kind (choices) default) ...)."""
    def s(x: str) -> str:
        return '"' + x.replace("\\", "\\\\").replace('"', '\\"') + '"'
    rows = [f"({s(q.key)} {s(q.prompt)} {s(q.kind)} ({' '.join(s(c) for c in q.choices)}) {s(q.default)})" for q in qs]
    return "(setq archai-questions '(\n  " + "\n  ".join(rows) + "\n))\n"
