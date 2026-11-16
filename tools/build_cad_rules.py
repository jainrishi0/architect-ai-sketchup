"""Turn the CAD repo's data/standards.json (copied to engine/architect_engine/knowledge/data) into rule records in the same
format as rules.json, so the engine and copilot can look the numbers up with their source. Writes
engine/architect_engine/knowledge/rules_cad_standards.json. Every value is copied from standards.json, none invented; the
source is the section's own `source`/`sources` field plus the standards.json path.

    python tools/build_cad_rules.py
"""
import json
import pathlib
import re

K = pathlib.Path(__file__).resolve().parents[1] / "engine/architect_engine/knowledge"
SKIP = {"source", "sources", "confidence", "type", "note", "basis", "scope", "method", "system", "board_material", "label",
        "module_note", "lux_confidence", "factors_confidence", "schema_version"}
# section path -> (topic, region, docs that discuss it)
SECTIONS = {
    "profiles.IN-NBC-2016": ("space", "IN", "docs/INDIA_BYELAWS.md"),
    "fire": ("fire", "IN", "docs/INDIA_BYELAWS.md"),
    "lighting": ("lighting", "IN", "docs/DESIGN_AND_DRAFTING_STANDARDS.md"),
    "false_ceiling": ("ceiling", "GUIDE", "docs/CEILING_PARTITION_BRIEF.md"),
    "joinery": ("furniture", "GUIDE", "docs/WARDROBE_REFERENCES.md"),
    "accessibility_IN": ("accessibility", "IN", "docs/INDIA_BYELAWS.md"),
    "ergonomics.kitchen": ("kitchen", "INTL-US", "docs/KITCHEN_REFERENCES.md"),
    "ergonomics.dining": ("dining", "INTL-US", "docs/CEILING_DINING_REFERENCES.md"),
    "ergonomics.accessibility_example_us_ada": ("accessibility", "INTL-US", "docs/DESIGN_AND_DRAFTING_STANDARDS.md"),
    "interiors.kitchen": ("kitchen", "IN", "docs/KITCHEN_REFERENCES.md"),
    "interiors.bathroom": ("bathroom", "IN", "docs/BATH_REFERENCES.md"),
    "interiors.finishes": ("flooring", "IN", "docs/BATH_REFERENCES.md"),
    "bathrooms": ("bathroom", "IN", "docs/BATH_REFERENCES.md"),
    "structure": ("structure", "IN", "docs/STRUCTURAL_GRID.md"),
    "services": ("plumbing", "IN", "docs/CONSTRUCTION_BRIEF.md"),
    "mep.electrical_IN": ("electrical", "IN", "docs/CONSTRUCTION_BRIEF.md"),
    "drafting": ("drafting", "INTL", "docs/DESIGN_AND_DRAFTING_STANDARDS.md"),
    "zoning": ("space", "GUIDE", "docs/ZONING_AND_SPACE_PLANNING.md"),
}
UNITS = (("_mm2", "mm2"), ("_mm", "mm"), ("_m2", "m2"), ("_m", "m"), ("_pct", "%"), ("_a", "A"), ("_w", "W"), ("_ma", "mA"), ("_ach", "ach"),
         ("_lux", "lux"), ("_lm", "lm"), ("_deg", "deg"))
DIM_TOPIC = (("bed", "bedroom"), ("wardrobe", "furniture"), ("kitchen", "kitchen"), ("door", "circulation"), ("corridor", "circulation"),
             ("stair", "circulation"), ("ramp", "accessibility"), ("turning", "accessibility"), ("floor-to-ceiling", "space"),
             ("dining", "dining"), ("wc", "bathroom"), ("basin", "bathroom"))


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", str(s).lower()).strip("_")


def unit_of(key):
    k = str(key).lower()
    for suf, u in UNITS:
        if k.endswith(suf):
            return u
    return ""


def leaves(node, path):
    """Yield (path list, value) for numeric leaves and short numeric lists; descend dicts."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in SKIP:
                continue
            yield from leaves(v, path + [k])
    elif isinstance(node, bool) or node is None:
        return
    elif isinstance(node, (int, float)):
        yield path, node
    elif isinstance(node, list) and node and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in node) and len(node) <= 6:
        yield path, node
    elif isinstance(node, str) and re.fullmatch(r"\d+(\.\d+)?\s*[x:]\s*\d+(\.\d+)?", node.strip()):
        yield path, node


def get(root, dotted):
    node = root
    for p in dotted.split("."):
        node = node[p]
    return node


def srcs(node, section, dotted):
    out = []
    for key in ("sources", "source"):
        v = section.get(key) if isinstance(section, dict) else None
        if isinstance(v, str):
            out.append(v)
        elif isinstance(v, list):
            out += [x if isinstance(x, str) else (x.get("url") or x.get("ref") or "") for x in v]
    return [s[:200] for s in out if s][:4] or []


def main():
    std = json.loads((K / "data/standards.json").read_text(encoding="utf-8"))
    rules, seen = [], set()

    def add(rid, topic, statement, value, unit, region, sources, status, doc, where):
        if rid in seen:
            return
        seen.add(rid)
        rules.append({"id": rid, "topic": topic, "statement": statement, "value": value, "unit": unit, "region": region,
                      "sources": sources + [f"standards.json:{where}", doc], "status": status})

    for dotted, (topic, region, doc) in SECTIONS.items():
        section = get(std, dotted)
        parent = get(std, dotted.rsplit(".", 1)[0]) if "." in dotted else std
        sources = srcs(section, section, dotted) or srcs(parent, parent, dotted)
        for path, val in leaves(section, []):
            u = unit_of(path[-1]) or ("mm" if "mm" in "".join(path) else "")
            rid = "std." + slug(dotted) + "." + ".".join(slug(p) for p in path)
            what = dotted.replace(".", " / ") + " / " + " / ".join(str(p).replace("_", " ") for p in path)
            add(rid, topic, what, val, u, region, sources, "reference", doc, dotted + "." + ".".join(path))
    for it in std["dimensions"]["items"]:
        topic = next((t for k, t in DIM_TOPIC if k in it["item"].lower()), "space")
        for tier in ("min", "standard", "comfortable", "premium", "accessible", "max"):
            if tier in it:
                v = it[tier]
                m = re.fullmatch(r"(\d+(?:\.\d+)?)", str(v))
                add(f"std.dim.{slug(it['item'])}.{tier}", topic, f"{it['item']} ({tier}); basis: {it['basis']}",
                    float(v) if m and "." in str(v) else int(v) if m else v, "mm" if m or "x" in str(v) else "", "GUIDE" if "recommendation" in it["basis"] else "IN",
                    ["standards.json:dimensions.items"], "reference", "docs/MASTER_DIMENSIONS.md",
                    f"dimensions.items[{it['item']}].{tier}")
    city = json.loads((K / "data/city_rules.json").read_text(encoding="utf-8"))["cities"]
    for key, cv in city.items():  # bye-law values per city, each with its clause
        for name, v in cv["values"].items():
            if isinstance(v["value"], (int, float)):
                add(f"std.city.{key}.{name}", "architecture", f"{cv['name']}: {name.replace('_', ' ')}", v["value"], unit_of(name), "IN",
                    [cv["rule"][:160], v["clause"][:160]], "reference", "docs/INDIA_BYELAWS.md", f"cities.{key}.values.{name}")
    out = {"note": "Generated by tools/build_cad_rules.py from data/standards.json (CAD repo). Same record format as rules.json. "
                   "Planning guidance from secondary sources, not code compliance; see each record's sources.", "rules": rules}
    (K / "rules_cad_standards.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(len(rules), "rules")


if __name__ == "__main__":
    main()
