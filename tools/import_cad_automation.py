"""Bring the CAD/BIM automation repo into ARCHITECT AI: knowledge, data files and a vendored read-only archcad snapshot.

    python tools/import_cad_automation.py [--source <cad repo>] [--check]

Read-only on the source (git is only queried). Writes:
  engine/architect_engine/knowledge/        rules.json + docs/*.md (the CAD repo's own sync), MANIFEST.json (all files below too)
      data/standards.json city_rules.json block_catalog.json   the CAD repo's data files (block catalogue = picks and sizes only)
      drawing_reviews/*.md                                      docs/knowledge/drawing-reviews
      cad_docs/**                                               the CAD repo's other docs (architecture, cad-mastery, ...) and README/AGENTS
  engine/vendor/archcad/                    the python package, read-only snapshot (+ VENDOR.md with sha256 per file)
  engine/vendor/archcad_extras/             scripts, tests, benchmark, tools, project *.py (no drawings)
Never copied: A:\\AUTO CAD block library / drawings, project outputs, DWG/DXF/PDF/PNG files, .venv, graphify-out.
Files uncommitted in the source are copied as they are and listed under "uncommitted_in_source" in MANIFEST.json and VENDOR.md.
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
DEFAULT_SRC = pathlib.Path(r"C:\Users\RISHI JAIN\Documents\Codex\architectural-cad-bim-automation")
KNOW = REPO / "engine/architect_engine/knowledge"
VENDOR = REPO / "engine/vendor"
SKIP_DIRS = {"__pycache__", ".git", ".venv", ".venv-ifc", "graphify-out", "outputs", "work", ".pytest_cache"}
TEXT_EXT = {".md", ".json", ".txt", ".py", ".toml", ".ps1", ".csv"}
EXTRA_DOCS_SKIP = {"knowledge"}  # docs/knowledge is handled by the sync


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git(src, *a):
    return subprocess.run(["git", *a], cwd=src, capture_output=True, text=True).stdout


def uncommitted(src):
    """Set of repo-relative posix paths modified or untracked in the source working tree (untracked dirs expanded)."""
    out = set()
    for line in git(src, "status", "--porcelain", "-uall").splitlines():
        out.add(line[3:].strip().strip('"').replace("\\", "/"))
    return out


def walk(base, exts=None):
    for p in sorted(base.rglob("*")):
        if p.is_file() and not (set(p.relative_to(base).parts[:-1]) & SKIP_DIRS) and (exts is None or p.suffix.lower() in exts):
            yield p


def copy(src_file, dst_file):
    dst_file.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src_file, dst_file)


def knowledge(src, unc):
    files = {}
    flags = []
    plan = [(src / "src/archcad/data/rules.json", "rules.json")]
    plan += [(p, f"docs/{p.name}") for p in sorted((src / "docs/knowledge").glob("*.md"))]
    for n in ("standards.json", "city_rules.json", "block_catalog.json"):
        plan.append((src / "src/archcad/data" / n, f"data/{n}"))
    for p in walk(src / "docs/knowledge/drawing-reviews", {".md"}):
        plan.append((p, f"drawing_reviews/{p.name}"))
    for p in walk(src / "docs", {".md", ".json", ".txt"}):
        rel = p.relative_to(src / "docs")
        if rel.parts[0] not in EXTRA_DOCS_SKIP:
            plan.append((p, "cad_docs/" + rel.as_posix()))
    for n in ("README.md", "AGENTS.md"):
        if (src / n).is_file():
            plan.append((src / n, f"cad_docs/{n}"))
    for s, rel in plan:
        copy(s, KNOW / rel)
        files[rel] = sha(s)
        if s.relative_to(src).as_posix() in unc:
            flags.append(rel)
    return files, flags


def vendor(src, unc):
    pkg = VENDOR / "archcad"
    if pkg.exists():
        shutil.rmtree(pkg)
    rows = []
    for p in walk(src / "src/archcad"):
        rel = p.relative_to(src / "src/archcad").as_posix()
        copy(p, pkg / rel)
        rows.append(("archcad/" + rel, sha(p), p.relative_to(src).as_posix() in unc))
    ex = VENDOR / "archcad_extras"
    if ex.exists():
        shutil.rmtree(ex)
    for sub in ("scripts", "tests", "benchmark", "tools"):
        for p in walk(src / sub, TEXT_EXT):
            rel = f"{sub}/{p.relative_to(src / sub).as_posix()}"
            copy(p, ex / rel)
            rows.append(("archcad_extras/" + rel, sha(p), p.relative_to(src).as_posix() in unc))
    for p in walk(src / "projects", {".py", ".md", ".json", ".txt"}):
        if p.stat().st_size < 400_000:
            rel = "projects/" + p.relative_to(src / "projects").as_posix()
            copy(p, ex / rel)
            rows.append(("archcad_extras/" + rel, sha(p), p.relative_to(src).as_posix() in unc))
    for n in ("pyproject.toml", "config.example.json"):
        if (src / n).is_file():
            copy(src / n, ex / n)
            rows.append(("archcad_extras/" + n, sha(src / n), n in unc))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=pathlib.Path, default=DEFAULT_SRC)
    a = ap.parse_args(argv)
    src = a.source
    commit = git(src, "rev-parse", "HEAD").strip()
    short = git(src, "rev-parse", "--short", "HEAD").strip()
    unc = uncommitted(src)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    files, flags = knowledge(src, unc)
    sys.path.insert(0, str(HERE))
    import build_cad_rules  # rule records from data/standards.json, loaded by knowledge.rules() after rules.json
    build_cad_rules.main()
    files["rules_cad_standards.json"] = sha(KNOW / "rules_cad_standards.json")
    (KNOW / "MANIFEST.json").write_text(json.dumps({
        "source": "architectural-cad-bim-automation", "source_commit": short, "imported": now,
        "files": files, "uncommitted_in_source": flags,
        "note": "Written by tools/import_cad_automation.py (superset of the CAD repo's tools/sync_knowledge.py). "
                "rules_cad_standards.json is generated from data/standards.json by tools/build_cad_rules.py."},
        indent=1), encoding="utf-8")
    rows = vendor(src, unc)
    lines = ["# Vendored archcad snapshot (read-only)", "",
             "Do not edit. Refresh with `python tools/import_cad_automation.py`.", "",
             f"- Source: `{src}`", f"- Source commit: `{commit}` plus uncommitted changes as of {now}",
             f"- Files: {len(rows)} ({sum(1 for r in rows if r[2])} uncommitted in source, marked `*`)",
             "- Import: put `engine/vendor` on `sys.path`, then `import archcad` (zero third-party dependencies, Python 3.12).",
             "- Private files stay on the owner's drive and are found by path (see docs/CAD_AUTOMATION_IMPORT.md).", "",
             "| sha256 | file |", "|---|---|"]
    lines += [f"| {h[:16]} | {rel}{' *' if u else ''} |" for rel, h, u in rows]
    (VENDOR / "VENDOR.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"knowledge: {len(files)} files ({len(flags)} uncommitted in source); vendor: {len(rows)} files; source {short}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
