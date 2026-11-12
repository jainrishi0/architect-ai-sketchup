"""AI13: health checks for the dashboard and the setup check. Each check: {check, ok, detail, fix}. Nothing is
installed, downloaded or changed: a missing piece is reported with what the owner can do about it.

    run(data_dir=None) -> {checks, ok, summary}
"""

import importlib
import os
import platform
import shutil
import sys


def _check(name, ok, detail, fix=""):
    return {"check": name, "ok": bool(ok), "detail": detail, "fix": "" if ok else fix}


def run(data_dir=None):
    data_dir = data_dir or os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "ArchitectAI")
    out = []
    v = sys.version_info
    out.append(_check("Python", (v.major, v.minor) >= (3, 11), f"{platform.python_version()} ({sys.executable})",
                      "the engine needs Python 3.11 or newer"))
    for mod in ("shapely", "numpy", "ezdxf"):
        try:
            m = importlib.import_module(mod)
            out.append(_check(f"Package {mod}", True, getattr(m, "__version__", "installed")))
        except ImportError:
            out.append(_check(f"Package {mod}", False, "missing", f"the engine's environment lacks {mod} (needs approval to install)"))
    from . import llm, vision
    s = llm.status()
    out.append(_check("Local AI (Ollama)", s.get("available"), f"models: {', '.join(s.get('models', [])[:6]) or 'none'}" if s.get("available") else
                      (s.get("note") or "not reachable"), "start Ollama; the AI features that need it say so, the rest work without it"))
    vs = vision.status()
    out.append(_check("Vision model", vs.get("model"), vs.get("model") or vs.get("note", "none"),
                      "reference photos need a local vision model (installing one needs the owner's approval)"))
    from .furniture.finishes import FINISHES
    tex = [m for m in FINISHES.values() if m.get("texture")]
    have = sum(1 for m in tex if m["texture"].get("available"))
    out.append(_check("Material textures", have == len(tex), f"{have} of {len(tex)} texture sets on disk", "run tools/fetch_textures.py (downloads: owner's approval)"))
    try:
        free = shutil.disk_usage(data_dir if os.path.isdir(data_dir) else os.path.expanduser("~")).free / 1e9
        out.append(_check("Disk space", free > 5, f"{free:.0f} GB free", "free some disk space: builds, renders and backups need room"))
    except OSError as e:
        out.append(_check("Disk space", False, str(e), "check the data folder"))
    log = os.path.join(data_dir, "load_error.log")
    if os.path.exists(log):
        with open(log, encoding="utf-8", errors="replace") as f:
            tail = f.read()[-300:]
        out.append(_check("Extension loaded cleanly", False, tail.strip().splitlines()[-1] if tail.strip() else "empty log",
                          "a Ruby file failed to load: reinstall the extension (tools/build_rbz.py --install) and restart SketchUp"))
    else:
        out.append(_check("Extension loaded cleanly", True, "no load errors recorded"))
    ok = all(c["ok"] for c in out if c["check"] not in ("Vision model", "Local AI (Ollama)"))  # AI is optional
    return {"checks": out, "ok": ok, "summary": f"{sum(c['ok'] for c in out)} of {len(out)} checks pass"}
