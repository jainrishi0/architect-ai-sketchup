r"""Drawings runtime check: runs tools/drawings_runtime_check.rb in a separate SketchUp on the hidden desktop (the owner's
SketchUp windows are never touched; only the SketchUp started here is closed), on the extension as it is in this folder (no
build, no install). The Ruby side builds a small house of known sizes and runs every drawing and schedule action on it.
Then every file it wrote is opened again here by an independent reader: SVG by an XML parser, DXF by ezdxf with its audit,
PNG by Pillow, PDF by its header. Prints the PASS / FAIL lines; exit code 1 on any FAIL.
    python tools/drawings_runtime_check.py [--minutes 25] [--keep] [--only REGEX]
--only runs just the checks whose name matches (for example --only present_board).
--keep leaves the work folder (drawings and check_house.skp) and prints where it is."""
import os, shutil, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_rbz as B  # noqa: E402


def reopen(work):
    """Every drawing file under work opened by a reader that is not the code that wrote it. Returns PASS / FAIL lines."""
    bad, n = [], {"svg": 0, "dxf": 0, "png": 0, "pdf": 0, "pptx": 0}
    try:
        import ezdxf
    except ImportError:
        ezdxf = None
    try:
        from PIL import Image
    except ImportError:
        Image = None
    for p in sorted(work.rglob("*")):
        ext = p.suffix.lower().lstrip(".")
        try:
            if ext == "svg":
                root = ET.parse(p).getroot()
                if not root.tag.endswith("svg") or len(list(root.iter())) < 12:
                    bad.append(f"{p.name}: an svg with almost nothing in it")
            elif ext == "dxf" and ezdxf:
                doc = ezdxf.readfile(p)
                errors = doc.audit().errors
                ents = len(doc.modelspace())
                if errors or ents < 5:
                    bad.append(f"{p.name}: {len(errors)} audit error(s), {ents} entities")
            elif ext == "png" and Image:
                with Image.open(p) as im:
                    im.verify()
            elif ext == "pptx":
                import zipfile
                with zipfile.ZipFile(p) as z:
                    bad_part = z.testzip()
                    names = z.namelist()
                if bad_part or "ppt/presentation.xml" not in names or names[0] != "[Content_Types].xml":
                    bad.append(f"{p.name}: a broken package ({bad_part or 'parts missing'})")
                py = os.environ.get("ARCHITECT_AI_PPTX_PYTHON")  # python-pptx is no project dependency: a scratch venv
                if py and os.path.isfile(py):
                    r = subprocess.run([py, "-c", "import sys; from pptx import Presentation; print(len(Presentation(sys.argv[1]).slides))", str(p)],
                                       capture_output=True, text=True)
                    if r.returncode or not r.stdout.strip().isdigit():
                        bad.append(f"{p.name}: python-pptx cannot open it: {(r.stderr or r.stdout)[-160:]}")
            elif ext == "pdf":
                if not p.read_bytes().startswith(b"%PDF"):
                    bad.append(f"{p.name}: not a pdf")
            else:
                continue
            n[ext] += 1
        except Exception as e:  # a reader's own error is the finding
            bad.append(f"{p.name}: {type(e).__name__}: {str(e)[:160]}")
    lines = []
    if ezdxf is None:
        lines.append("FAIL ezdxf is not installed: the DXF files were not reopened")
    if Image is None:
        lines.append("FAIL Pillow is not installed: the PNG files were not reopened")
    what = ", ".join(f"{v} {k.upper()}" for k, v in n.items())
    lines.append(f"PASS every file reopens in an independent reader ({what})" if not bad and sum(n.values())
                 else f"FAIL files that do not reopen cleanly ({what}): {bad[:8]}")
    return lines


def main(minutes=25, keep=False, only=""):
    stage = Path(tempfile.mkdtemp(prefix="aai_drawings_"))
    out, work = stage / "result.txt", stage / "work"
    env = dict(os.environ, ARCHITECT_AI_CHECK_DIR=str(HERE.parent / "extension" / "architect_ai").replace("\\", "/"), ARCHITECT_AI_CHECK_OUT=str(out),
               ARCHITECT_AI_TEST_OUTDIR=str(work).replace("\\", "/"), ARCHITECT_AI_CHECK_ONLY=only)
    for k in ("ARCHITECT_AI_PROCEDURAL_TEST", "ARCHITECT_AI_PROCEDURAL_QUIT", "ARCHITECT_AI_PROCEDURAL_ONLY", "ARCHITECT_AI_FLOW", "ARCHITECT_AI_SELFTEST"):
        env.pop(k, None)
    model = Path(os.environ.get("LOCALAPPDATA", "")) / "ArchitectAI" / "starter.skp"
    args = [str(B.SKETCHUP), "-RubyStartup", str(HERE / "drawings_runtime_check.rb")] + ([str(model)] if model.exists() else [])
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
    finally:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    text = out.read_text(encoding="utf-8", errors="replace").rstrip() if out.exists() else "FAIL no result file: SketchUp never ran the check"
    finished = text.endswith("done")
    lines = (text[:-len("done")].rstrip() if finished else text).splitlines()
    if not finished:
        lines.append("FAIL the check did not finish")
    if work.exists():
        lines += reopen(work)
    print("\n".join(lines))
    fails = sum(1 for line in lines if line.startswith("FAIL"))
    print(f"{sum(1 for line in lines if line.startswith('PASS'))} passed, {fails} failed, {round(time.time() - t)} s")
    if keep:
        print(f"kept: {stage}")
    else:
        shutil.rmtree(stage, ignore_errors=True)
    return 1 if fails or not finished else 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 25, "--keep" in sys.argv,
                  sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else ""))
