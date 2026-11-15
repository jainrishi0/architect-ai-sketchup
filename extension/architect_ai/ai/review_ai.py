"""ARCHITECT AI cross-check: every connected AI reviews the same plan or design and must approve it.

    python review_ai.py request.json result.json

request: {"subject": "plan" | "design", "facts": "<what is to be reviewed, as text>", "kinds": ["local", "gemini", ...] (optional)}
result:  {"reviews": [{"reviewer", "model", "score" 0-10, "approve", "findings": [{"severity", "where", "problem", "fix"}], "error"}],
          "score": the lowest score, "approved": every reviewer that answered approves and scores >= PASS, "asked", "answered"}

Reviewers: the local AI (Ollama; a second installed local model of another family too, for a second local opinion) and every
cloud AI the owner connected under AI connections (ai_providers.json or its environment key). Nothing is sent to a cloud AI
the owner did not connect, and only the facts given here are sent: no file paths, no names, no keys. A reviewer that fails
is listed with its error and counts as not approving, so a missing answer never reads as approval.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import command_ai as C  # noqa: E402

PASS = 9
SYSTEM = {
    "plan": ("You are a senior residential architect reviewing a drafted floor plan (India, NBC practice). Judge only what the facts show: "
             "room sizes and proportions, adjacency and zoning (public / private / service), circulation, privacy of bedrooms and baths, "
             "kitchen-dining link, wet areas and plumbing stacking, doors and windows, daylight, furniture fit, stairs, structure spans."),
    "design": ("You are a senior interior designer reviewing a room-by-room interior design. Judge only what the facts show: finishes that work "
               "together, colour and material balance, ceiling and lighting suited to each room, consistency of the design language across rooms, "
               "practicality (wet rooms, kitchens), and anything asked for that the design does not deliver."),
}
FORM = ('Answer only with JSON: {"score": <0-10, 10 = nothing to fix>, "approve": <true only if you would sign it off as it is>, '
        '"findings": [{"severity": "high" | "medium" | "low", "where": "<room or element>", "problem": "<what is wrong, with the number>", '
        '"fix": "<the change that fixes it>", "rule": "<the id of a rule from a RULES list in the facts that this rests on, else empty>"}]}. '
        'List at most 8 findings, most serious first. Do not invent facts that are not given. A finding with no rule id is advisory only.')


def reviewers(kinds=None, one_local=False):
    """[(label, provider request)] to ask: local first, a second local family if installed, then each connected cloud AI."""
    out = []
    for kind in kinds or list(C.DEFAULTS):
        try:
            p = C.provider_settings({"kind": kind})
        except ValueError:
            continue  # not connected: never asked
        if kind == "local":
            try:
                first = C.local_model(p["base_url"])
            except RuntimeError as e:
                out.append(("Local AI", {"kind": "local"}, str(e)))
                continue
            out.append((f"Local AI ({first})", {"kind": "local", "model": first}, None))
            second = None if one_local else _second_local(p["base_url"], first)
            if second:
                out.append((f"Local AI ({second})", {"kind": "local", "model": second}, None))
        else:
            out.append(({"openai": "OpenAI-compatible", "gemini": "Google Gemini", "anthropic": "Anthropic Claude"}[kind], {"kind": kind}, None))
    return out


def _second_local(base, first):
    import urllib.request
    try:
        with urllib.request.urlopen(base.rstrip("/") + "/api/tags", timeout=10) as r:
            names = [m["name"] for m in json.loads(r.read()).get("models", [])]
    except (OSError, ValueError):
        return None
    text = [n for n in names if "embed" not in n and not any(v in n for v in ("vl", "vision", "llava")) and n != first]
    fam = first.split(":")[0]
    return next((n for n in text if not n.startswith(fam)), text[0] if text else None)  # another family first, else another size


def _ask(p, system, user):
    """One answer. The local model is asked here, not through command_ai.chat: with thinking off and room for the findings
    (a qwen3 model spent command_ai's 1500 tokens on thinking and returned no JSON, measured 2026-11-14)."""
    if p["kind"] != "local":
        return C.chat(p, system, user)
    r = C.post(p["base_url"].rstrip("/") + "/api/chat",
               {"model": p["model"], "stream": False, "think": False, "format": "json",
                "options": {"temperature": 0, "seed": 7, "num_predict": 3000, "num_ctx": 8192},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}, {}, timeout=600)
    return r["message"]["content"]


def clean(raw):
    """A reviewer's answer as {score, approve, findings}; raises ValueError when it is not that."""
    if not isinstance(raw, dict) or not isinstance(raw.get("score"), (int, float)) or isinstance(raw.get("score"), bool):
        raise ValueError("no score in the answer")
    score = max(0.0, min(10.0, float(raw["score"])))
    finds = []
    for f in raw.get("findings") or []:
        if isinstance(f, dict) and isinstance(f.get("problem"), str) and f["problem"].strip():
            finds.append({"severity": f.get("severity") if f.get("severity") in ("high", "medium", "low") else "medium",
                          "where": str(f.get("where") or "")[:80], "problem": f["problem"][:300], "fix": str(f.get("fix") or "")[:300],
                          "rule": str(f.get("rule") or "")[:60]})
    approve = raw.get("approve") is True and score >= PASS and not any(f["severity"] == "high" for f in finds)
    return {"score": round(score, 1), "approve": approve, "findings": finds[:8]}


def review(req):
    subject = req.get("subject") if req.get("subject") in SYSTEM else "plan"
    facts = str(req.get("facts") or "").strip()
    if not facts:
        raise ValueError("facts: what is to be reviewed, as text")
    out = []
    for label, prov, err in reviewers(req.get("kinds"), req.get("one_local") is True):
        row = {"reviewer": label, "model": prov.get("model")}
        try:
            if err:
                raise RuntimeError(err)
            p = C.provider_settings(prov)
            answer = _ask(p, SYSTEM[subject] + " " + FORM, facts[:24000])
            row.update(clean(C.salvage(answer)), model=p.get("model"))
        except Exception as e:  # noqa: BLE001 - a reviewer that fails is reported, and does not approve
            row.update(score=None, approve=False, findings=[], error=f"{type(e).__name__}: {str(e)[:300]}")
        out.append(row)
    scored = [r["score"] for r in out if r["score"] is not None]
    return {"subject": subject, "reviews": out, "asked": len(out), "answered": len(scored), "score": min(scored) if scored else None,
            "approved": bool(scored) and len(scored) == len(out) and all(r["approve"] for r in out), "pass_mark": PASS}


def main(argv=None):
    argv = argv or sys.argv[1:]
    with open(argv[0], encoding="utf-8") as f:
        req = json.load(f)
    try:
        res = review(req)
    except Exception as e:  # noqa: BLE001
        res = {"error": f"{type(e).__name__}: {e}"}
    C.write(argv[1], res)


if __name__ == "__main__":
    main()
