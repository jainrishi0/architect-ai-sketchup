r"""AI Studio runtime check: builds the package, then runs tools/studio_runtime_check.rb in a separate SketchUp on the hidden
desktop (the owner's SketchUp windows are never touched; only the SketchUp started here is closed). Prints the PASS / FAIL lines.
    engine\.venv\Scripts\python tools/studio_runtime_check.py [--minutes 20]
Uses the real local GPU for one fast concept job and a chained video; jobs, presets and outputs go to a temp folder."""
import os, shutil, subprocess, sys, tempfile, time, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_rbz as B  # noqa: E402


def main(minutes=20):
    rbz = B.build()
    docs = Path(os.environ.get("USERPROFILE", "")) / "Documents" / "ArchitectAI Renders"
    before = sorted(str(p) for p in docs.rglob("*")) if docs.exists() else []
    stage = Path(tempfile.mkdtemp(prefix="aai_studio_"))
    with zipfile.ZipFile(rbz) as z:
        z.extractall(stage)
    out = stage / "result.txt"
    env = dict(os.environ, ARCHITECT_AI_CHECK_DIR=str(stage / "architect_ai").replace("\\", "/"), ARCHITECT_AI_CHECK_OUT=str(out),
               ARCHITECT_AI_TEST_OUTDIR=str(stage / "work").replace("\\", "/"))
    for k in ("ARCHITECT_AI_PROCEDURAL_TEST", "ARCHITECT_AI_PROCEDURAL_QUIT", "ARCHITECT_AI_PROCEDURAL_ONLY", "ARCHITECT_AI_FLOW", "ARCHITECT_AI_SELFTEST"):
        env.pop(k, None)
    model = Path(os.environ.get("LOCALAPPDATA", "")) / "ArchitectAI" / "starter.skp"
    args = [str(B.SKETCHUP), "-RubyStartup", str(HERE / "studio_runtime_check.rb")] + ([str(model)] if model.exists() else [])
    pid = B._start_hidden(args, env) if os.environ.get("AAI_VISIBLE") != "1" else None
    if pid is None:
        sys.exit("could not start SketchUp on the hidden desktop: not run (the owner's screen is never used for this check)")
    t = time.time()
    try:
        while time.time() - t < minutes * 60:
            time.sleep(3)
            if out.exists() and out.read_text(encoding="utf-8", errors="replace").rstrip().endswith("done"):
                break
        else:
            print(f"TIMEOUT after {minutes} min; last progress:")
            print(out.read_text(encoding="utf-8", errors="replace") if out.exists() else "(no progress written: SketchUp never ran the check)")
    finally:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    text = out.read_text(encoding="utf-8", errors="replace") if out.exists() else "no result file"
    added = sorted(set(str(p) for p in docs.rglob("*")) - set(before)) if docs.exists() else []
    text = text.rstrip()[:-len("done")].rstrip() if text.rstrip().endswith("done") else text
    text += ("\nPASS the owner's Documents\\ArchitectAI Renders gained nothing" if not added
             else f"\nFAIL the check wrote into the owner's Documents: {added[:5]}") + "\ndone"
    print(text)
    shutil.rmtree(stage, ignore_errors=True)
    return 0 if text.rstrip().endswith("done") and "FAIL" not in text else 1


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 20))
