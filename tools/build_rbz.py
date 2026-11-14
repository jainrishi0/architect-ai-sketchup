"""Build the installable SketchUp extension (.rbz), and optionally install it into SketchUp 2026.

    py tools/build_rbz.py             -> dist/architect_ai-<version>.rbz
    py tools/build_rbz.py --install   -> also installs it (same as Extension Manager > Install Extension)
"""

import json
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "extension"
LOADER = EXT / "architect_ai.rb"
REQUIRED = {"architect_ai.rb", "architect_ai/main.rb", "architect_ai/ui/panel.html", "architect_ai/icons/panel.svg"}
PLUGINS = Path(os.environ.get("APPDATA", "")) / "SketchUp" / "SketchUp 2026" / "SketchUp" / "Plugins"


def build():
    version = re.search(r"VERSION = '([\d.]+)'", LOADER.read_text()).group(1)
    out = ROOT / "dist" / f"architect_ai-{version}.rbz"
    out.parent.mkdir(exist_ok=True)
    files = [LOADER] + sorted(p for p in (EXT / "architect_ai").rglob("*") if p.is_file())
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.relative_to(EXT).as_posix())
    with zipfile.ZipFile(out) as z:  # self-check: package is complete and readable
        names = set(z.namelist())
        assert REQUIRED <= names, f"missing from rbz: {REQUIRED - names}"
        assert z.testzip() is None
    print(f"built {out} ({len(names)} files, {out.stat().st_size // 1024} KB)")
    return out


def _ours(plugins):
    """True if an existing install is ARCHITECT AI's own (safe to replace)."""
    loader = plugins / "architect_ai.rb"
    return loader.exists() and "SketchupExtension.new('ARCHITECT AI'" in loader.read_text(errors="ignore")


SKETCHUP = Path(r"C:\Program Files\SketchUp\SketchUp 2026\SketchUp\SketchUp.exe")


def check_load(rbz, minutes=4):
    """Loads every file of the package in a separate, fresh SketchUp (tools/check_load.rb) BEFORE it is installed, so a
    syntax or load error can never reach the owner's SketchUp. Returns the failures ([] = clean). The owner's own SketchUp
    windows are not touched: only the SketchUp started here is closed. ARCHITECT_AI_SKIP_LOAD_CHECK=1 skips it (says so)."""
    import subprocess
    import tempfile
    import time

    if os.environ.get("ARCHITECT_AI_SKIP_LOAD_CHECK") == "1":
        print("WARNING: load check skipped (ARCHITECT_AI_SKIP_LOAD_CHECK=1)")
        return []
    if not SKETCHUP.exists():
        return [f"SketchUp not found at {SKETCHUP}: cannot check the package before installing"]
    stage = Path(tempfile.mkdtemp(prefix="aai_check_"))
    with zipfile.ZipFile(rbz) as z:
        z.extractall(stage)
    out = stage / "check.txt"
    env = dict(os.environ, ARCHITECT_AI_CHECK_DIR=str(stage / "architect_ai").replace("\\", "/"), ARCHITECT_AI_CHECK_OUT=str(out))
    for k in ("ARCHITECT_AI_PROCEDURAL_TEST", "ARCHITECT_AI_PROCEDURAL_QUIT", "ARCHITECT_AI_PROCEDURAL_ONLY", "ARCHITECT_AI_FLOW"):
        env.pop(k, None)  # a check, not a test run
    model = Path(os.environ.get("LOCALAPPDATA", "")) / "ArchitectAI" / "starter.skp"
    args = [str(SKETCHUP), "-RubyStartup", str(ROOT / "tools" / "check_load.rb")] + ([str(model)] if model.exists() else [])
    p = subprocess.Popen(args, env=env)
    t = time.time()
    try:
        while time.time() - t < minutes * 60:
            time.sleep(2)
            if out.exists() and out.read_text(encoding="utf-8", errors="replace").rstrip().endswith("done"):
                break
        else:
            return [f"the load check did not finish in {minutes} min (SketchUp may be waiting on a dialog)"]
    finally:  # only the SketchUp this check started, with the engine it launched (else that engine outlives it, serving old code)
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        p.kill()
    fails = [ln for ln in out.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip() and ln.strip() != "done"]
    shutil.rmtree(stage, ignore_errors=True)
    return fails


def install(rbz):
    if not PLUGINS.is_dir():
        sys.exit(f"SketchUp 2026 Plugins folder not found: {PLUGINS}")
    fails = check_load(rbz)
    if fails:
        sys.exit("NOT INSTALLED - the package does not load in SketchUp (the installed copy is unchanged):\n  " + "\n  ".join(fails))
    print("load check: every file loads in SketchUp")
    target_dir = PLUGINS / "architect_ai"
    if (PLUGINS / "architect_ai.rb").exists() or target_dir.exists():
        if not _ours(PLUGINS):
            sys.exit("Refusing to install: architect_ai files exist in Plugins but are not ARCHITECT AI's.")
        shutil.rmtree(target_dir, ignore_errors=True)  # upgrade: replace only our own folder
    with zipfile.ZipFile(rbz) as z:
        z.extractall(PLUGINS)
    print(f"installed into {PLUGINS}")
    write_engine_config()


def write_engine_config():
    """Tells the extension's engine supervisor where the engine and a console-less Python live."""
    # The project venv holds the CAD libraries (engine/requirements.txt); the system Python does not.
    pythonw = ROOT / "engine" / ".venv" / "Scripts" / "pythonw.exe"
    if not pythonw.exists():
        sys.exit(f"Project Python not found: {pythonw}\n"
                 "Create it: py -3.12 -m venv engine\\.venv ; engine\\.venv\\Scripts\\pip install -r engine\\requirements.txt")
    cfg_dir = Path(os.environ["LOCALAPPDATA"]) / "ArchitectAI"
    cfg_dir.mkdir(exist_ok=True)
    cfg = {"engine_dir": str(ROOT / "engine"), "pythonw": str(pythonw)}
    (cfg_dir / "config.json").write_text(json.dumps(cfg, indent=2))
    print(f"engine config written to {cfg_dir / 'config.json'}")


if __name__ == "__main__":
    package = build()
    if "--install" in sys.argv:
        install(package)
