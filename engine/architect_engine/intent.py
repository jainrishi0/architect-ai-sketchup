"""AI4 natural-language design, stage 2: a request in words -> a design intent, read by the local model (Ollama).

    read_intent(text, rooms, design=None, history=(), model=None) -> {intent, model, attempts, warnings}
    clean(raw, rooms) -> (intent, problems)

The model never edits anything. It fills a JSON schema whose targets, areas, styles and concepts are enums of what the
engine knows; finishes and furniture are named in short phrases that assets.py resolves later. The answer is checked
here; if it is not JSON or breaks the schema it gets ONE repair round (its own answer plus the problems are sent back).
After that, what is still wrong is dropped and listed in `warnings`, never repaired by guessing.

Differences from llm._chat (which is not changed): an explicit context size (num_ctx), a configurable timeout, the
model chosen once per request, and the repair round. Only Ollama on this computer is called (llm._base).

    ARCHITECT_AI_OLLAMA_TIMEOUT  seconds per model call (default 180)
    ARCHITECT_AI_NUM_CTX         context tokens (default 8192)
"""

import json
import os
import re

from . import assets, llm
from . import concepts as C
from . import design_spec as DS
from .furniture.styles import STYLES

TIMEOUT_DEFAULT = 180
NUM_CTX_DEFAULT = 8192
ACTIONS = ("set", "add", "remove")
VARIATIONS = ("none", "per_room_palette")


def _env_int(name, default):
    v = os.environ.get(name, "")
    return int(v) if v.isdigit() and int(v) > 0 else default


def schema(rooms):
    targets = ["house"] + [f"type:{t}" for t in DS.ROOM_TYPES] + [f"room:{r['id']}" for r in rooms]
    text = {"type": "array", "items": {"type": "string"}}
    return {"type": "object", "required": ["expressible", "scope", "asks", "mood", "unclear"], "properties": {
        "expressible": {"type": "boolean"},
        "scope": {"type": "array", "items": {"type": "string", "enum": targets}},
        "style": {"type": ["string", "null"], "enum": sorted(STYLES) + [None]},
        "concept": {"type": ["string", "null"], "enum": list(C.CONCEPTS) + [None]},
        "mood": text,
        "variation": {"type": "string", "enum": list(VARIATIONS)},
        "asks": {"type": "array", "items": {"type": "object", "required": ["area", "phrase", "action"], "properties": {
            "area": {"type": "string", "enum": list(assets.AREAS)}, "phrase": {"type": "string"},
            "action": {"type": "string", "enum": list(ACTIONS)}}}},
        "avoid": text, "unclear": text}}


def system_prompt(rooms, design=None, history=()):
    lines = "\n".join(f"- room:{r['id']} = {r.get('name') or r['type']} ({r['type']})" for r in rooms) or "- (no rooms named)"
    s = (
        "You read an interior designer's request for a house and fill a JSON form. Answer only with JSON.\n"
        "scope: who the request is for. 'house' = the whole house or 'throughout'; 'type:<room type>' for every room of a type "
        "('all bedrooms' = type:bedroom, 'the living room' = type:living when there is one); 'room:<id>' for one named room "
        "('the master bedroom' = its id below). Never list a room the request does not mention.\n"
        "style: the furniture style the words name or imply, else null. Styles: " + ", ".join(sorted(STYLES)) + ".\n"
        "concept: a whole design language when the request names one ('minimalistic', 'luxurious', 'elegant', 'japandi'), else null. Concepts: "
        + ", ".join(C.CONCEPTS) + ".\n"
        "mood: the mood words used (warm, calm, luxurious). variation: per_room_palette when the rooms must each get a DIFFERENT colour palette "
        "while keeping one style; otherwise none.\n"
        "asks: one entry per concrete thing asked: area is one of " + ", ".join(assets.AREAS) + "; phrase is the words naming it "
        "('natural oak', 'sage green', 'cove', 'herringbone'); action is set, add or remove. floor/walls/feature_wall name a finish; "
        "ceiling is cove, false or flat; ceiling_feature is slats, beams, baffles, layered, grid, metal or vault; panels, skirting, rails, "
        "lighting, furniture and decor are what they say; use furniture or decor only for a named piece (sofa, rug, art), never for a mood or style word. "
        "Do not invent asks the request does not make.\n"
        "expressible: false only when the request is not about finishes, ceilings, lighting, style or furniture (moving walls, prices...). "
        "A request not to change the layout is not a layout change: it is expressible, and layout stays as built.\n"
        "unclear: short questions for anything ambiguous. avoid: things the request says not to do.\n"
        "Examples:\n"
        "'oak floors in all bedrooms' -> scope [type:bedroom], asks [{floor, oak, set}].\n"
        "'make the house japandi' -> scope [house], concept japandi_calm, style japandi, asks [].\n"
        "Rooms in this house:\n" + lines)
    said = "".join(f"- said: {h.get('said', '')}\n  applied: {'; '.join(h.get('applied') or []) or 'nothing'}\n" for h in list(history or [])[-4:])
    if said:
        s += "\nEarlier in this conversation (oldest first):\n" + said + "'it', 'there', 'that room' mean the rooms of the last turn."
    if design and design.get("style"):
        s += f"\nThe house's current furniture style is {design['style']}."
    return s


def clean(raw, rooms):
    """(intent, problems): `raw` checked against the engine's vocabulary; invalid items are dropped and named in problems."""
    problems = []
    if not isinstance(raw, dict):
        return None, ["the answer is not a JSON object"]
    ids = {r["id"] for r in rooms}
    scope = []
    for t in raw.get("scope") or []:
        kind, _, key = str(t).partition(":")
        if t == "house" or (kind == "type" and key in DS.ROOM_TYPES) or (kind == "room" and key in ids):
            if t not in scope:
                scope.append(t)
        else:
            problems.append(f"scope {t!r} is not house, type:<room type> or room:<id from the list>")
    style = raw.get("style")
    if style is not None and style not in STYLES:
        problems.append(f"style {style!r} is not one of {', '.join(sorted(STYLES))}")
        style = None
    concept = raw.get("concept")
    if concept is not None and concept not in C.CONCEPTS:
        problems.append(f"concept {concept!r} is not one of {', '.join(C.CONCEPTS)}")
        concept = None
    var = raw.get("variation") or "none"
    if var not in VARIATIONS:
        problems.append(f"variation {var!r} is not none or per_room_palette")
        var = "none"
    asks = []
    for a in raw.get("asks") or []:
        if not isinstance(a, dict) or a.get("area") not in assets.AREAS or not isinstance(a.get("phrase"), str):
            problems.append(f"ask {a!r}: area must be one of {', '.join(assets.AREAS)} and phrase a string")
            continue
        act = a.get("action") if a.get("action") in ACTIONS else "set"
        asks.append({"area": a["area"], "phrase": a["phrase"][:120], "action": act})

    def strs(k):
        return [str(x)[:200] for x in (raw.get(k) or []) if isinstance(x, str)][:20]
    intent = {"expressible": raw.get("expressible") is not False, "scope": scope, "style": style, "concept": concept, "mood": strs("mood"),
              "variation": var, "asks": asks, "avoid": strs("avoid"), "unclear": strs("unclear")}
    if intent["expressible"] and not scope and (asks or concept or style):
        problems.append("a request with asks, a concept or a style needs a scope (house, type:<room type> or room:<id>)")
    return intent, problems


def _chat(model, messages, rooms):
    r = llm._post("/api/chat", {"model": model, "stream": False, "think": False, "format": schema(rooms),
                                "options": {"temperature": 0, "seed": 7, "num_ctx": _env_int("ARCHITECT_AI_NUM_CTX", NUM_CTX_DEFAULT)},
                                "messages": messages}, timeout=_env_int("ARCHITECT_AI_OLLAMA_TIMEOUT", TIMEOUT_DEFAULT))
    return (r.get("message") or {}).get("content", "")


def read_intent(text, rooms, design=None, history=(), model=None):
    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        raise ValueError("request: 1 to 2000 characters of text")
    rooms = [r for r in rooms or [] if isinstance(r, dict) and isinstance(r.get("id"), str)]
    if not model:
        model = llm.status().get("model")  # once per request
    if not model:
        raise RuntimeError("no local model: start Ollama and install qwen3:8b or qwen3:14b")
    messages = [{"role": "system", "content": system_prompt(rooms, design, history)}, {"role": "user", "content": "Request: " + text.strip()}]
    last, problems = None, []
    for attempt in (1, 2):
        answer = _chat(model, messages, rooms)
        intent = None
        try:
            raw = json.loads(answer)
        except ValueError:
            raw, problems = None, [f"the answer was not JSON: {answer[:120]!r}"]
        else:
            intent, problems = clean(raw, rooms)
        if intent and intent["variation"] == "per_room_palette" and not re.search(r"\b(different|differ\w*|each|every|varied|distinct|unique|separate)\b", text.lower()):
            intent["variation"] = "none"  # the model added it; the words never asked for rooms to differ
            problems = problems + ["variation per_room_palette ignored: the request does not ask for rooms to differ"]
            if len(problems) == 1:
                return {"intent": intent, "model": model, "attempts": attempt, "warnings": problems}
        if not problems:
            return {"intent": intent, "model": model, "attempts": attempt, "warnings": []}
        if raw is not None:
            last = intent
        if attempt == 1:
            messages += [{"role": "assistant", "content": answer},
                         {"role": "user", "content": "Your answer had these problems:\n- " + "\n- ".join(problems) + "\nAnswer again, fixing them."}]
    if last is None:
        raise ValueError("the model did not answer in JSON twice: " + problems[0])
    return {"intent": last, "model": model, "attempts": 2, "warnings": problems}
