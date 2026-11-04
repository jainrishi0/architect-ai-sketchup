"""Furniture specification with provenance: every value says where it came from.

Sources (strongest first): user (you typed it) > style (the chosen design language) > project (project
standards override) > standard (preset, e.g. India) > design (the generator's proportional rule) > assumed
(construction we cannot know; must be confirmed).
"""

import copy
import json
from pathlib import Path

STANDARDS_DIR = Path(__file__).parent / "standards"
SOURCES = ("user", "style", "project", "standard", "design", "assumed")


def load_standards(name="india", overrides=None):
    data = json.loads((STANDARDS_DIR / f"{name}.json").read_text(encoding="utf-8"))
    project = copy.deepcopy(data)
    for path, value in _flatten(overrides or {}):
        _set(project, path, value)
    return data, project, {p for p, _ in _flatten(overrides or {})}


def _flatten(d, prefix=()):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from _flatten(v, prefix + (k,))
        else:
            yield prefix + (k,), v


def _set(d, path, value):
    for k in path[:-1]:
        d = d.setdefault(k, {})
    d[path[-1]] = value


def _get(d, path):
    for k in path:
        d = d[int(k)] if isinstance(d, list) else d[k]  # "beds.sizes_mm.queen.0" -> first list item
    return d


class Spec:
    """Collects resolved parameters while a generator runs; `to_dict()` is stored on the SketchUp model."""

    def __init__(self, template, category, user=None, standards="india", overrides=None, style=None, lod=2, style_values=None):
        self.template, self.category, self.style, self.lod = template, category, style, int(lod)
        if self.lod not in (1, 2, 3):
            raise ValueError("lod must be 1, 2 or 3")
        self.user = dict(user or {})
        self.style_values = dict(style_values or {})  # design-language rules; below user, above presets
        self.base, self.std, self._overridden = load_standards(standards, overrides)
        self.standards_name = self.base["name"]
        self.params, self.assumptions = {}, []

    def get(self, key, standard=None, design=None, note=None):
        """User value if given, else the standard (dotted path into the preset), else a design rule value."""
        if key in self.user and self.user[key] is not None:
            return self._record(key, self.user[key], "user", note)
        if key in self.style_values:
            return self._record(key, self.style_values[key], "style", f"{self.style} style")
        if standard is not None:
            path = tuple(standard.split("."))
            src = "project" if path in self._overridden else "standard"
            return self._record(key, _get(self.std, path), src, note or standard)
        if design is not None:
            return self._record(key, design, "design", note)
        raise ValueError(f"{key} is required")

    def number(self, key, standard=None, design=None, lo=1, hi=20000, note=None):
        v = self.get(key, standard, design, note)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise ValueError(f"{key} must be a number between {lo} and {hi} mm (got {v!r})")
        self.params[key]["value"] = float(v)
        return float(v)

    def choice(self, key, options, standard=None, design=None):
        v = self.get(key, standard, design)
        if v not in options:
            raise ValueError(f"{key} must be one of: {', '.join(options)}")
        return v

    def assume(self, text):
        """Construction we cannot know from the request: printed on the spec sheet as an assumption."""
        if text not in self.assumptions:
            self.assumptions.append(text)

    def _record(self, key, value, source, note):
        self.params[key] = {"value": value, "source": source, **({"note": note} if note else {})}
        return value

    def to_dict(self):
        return {"template": self.template, "category": self.category, "style": self.style, "lod": self.lod,
                "standards": self.standards_name, "params": self.params, "assumptions": self.assumptions}
