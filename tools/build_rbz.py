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


def install(rbz):
    if not PLUGINS.is_dir():
        sys.exit(f"SketchUp 2026 Plugins folder not found: {PLUGINS}")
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
