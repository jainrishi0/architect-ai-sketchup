"""Copy the knowledge base (rule base + docs/knowledge notes) into Architect AI and write its MANIFEST.json.

    python tools/sync_knowledge.py [--target <architect_engine/knowledge dir>] [--check]

--check compares without writing and exits 1 if the two copies differ. The central copy is this repository;
Architect AI only ever receives files (never edited there).
"""
import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT = pathlib.Path(r"C:\Users\RISHI JAIN\Videos\raw & rested\architect-ai-sketchup\engine\architect_engine\knowledge")


def sources():
    yield ROOT / "src/archcad/data/rules.json", "rules.json"
    for p in sorted((ROOT / "docs/knowledge").glob("*.md")):
        yield p, f"docs/{p.name}"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=pathlib.Path, default=DEFAULT)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    files = {rel: digest(src) for src, rel in sources()}
    if a.check:
        bad = [rel for rel, d in files.items() if not (a.target / rel).is_file() or digest(a.target / rel) != d]
        print(json.dumps({"in_sync": not bad, "differ": bad}, indent=1))
        return 1 if bad else 0
    (a.target / "docs").mkdir(parents=True, exist_ok=True)
    try:  # only notes this sync placed before may be removed; notes written in Architect AI itself stay
        before = set(json.loads((a.target / "MANIFEST.json").read_text(encoding="utf-8")).get("files", {}))
    except (OSError, ValueError):
        before = set()
    for src, rel in sources():
        shutil.copyfile(src, a.target / rel)
    for old in (a.target / "docs").glob("*.md"):  # a note removed centrally is removed here too
        if f"docs/{old.name}" not in files and f"docs/{old.name}" in before:
            old.unlink()
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    (a.target / "MANIFEST.json").write_text(json.dumps({"source": "architectural-cad-bim-automation", "source_commit": commit,
                                                       "files": files}, indent=1), encoding="utf-8")
    print(f"synced {len(files)} files from {commit}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
