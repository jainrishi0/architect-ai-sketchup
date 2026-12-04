"""Shared paths/helpers for ArchitectAI local AI model CLIs. All models live on A:, never C:."""
import json, os, sys

ROOT = os.environ.get("ARCHITECT_AI_MODELS", r"A:\SKETCHUP\ArchitectAI Models\ai_models")
WEIGHTS = os.path.join(ROOT, "weights")
HF = os.path.join(ROOT, "hf")
MANIFEST = os.path.join(ROOT, "manifest.json")
VENV_PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")


def emit(obj, code=0):
    """Print exactly one JSON object as the last stdout line and exit."""
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()
    sys.exit(code)


def pick_device(req):
    import torch
    if req in (None, "auto"):
        return "cuda" if torch.cuda.is_available() else "cpu"
    if req == "cuda" and not torch.cuda.is_available():
        return "cpu"  # CPU fallback
    return req


LOCK = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "ArchitectAI", "gpu.lock")  # one GPU job at a time


def take_gpu_lock(force=False):
    """Take the shared GPU lock (same file and rules as ai_render.py). Returns True, or False when another live job holds it.
    A lock whose process is gone, or older than 30 min, is stale and taken over."""
    import time
    os.makedirs(os.path.dirname(LOCK), exist_ok=True)
    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return True
    except FileExistsError:
        try:
            held = open(LOCK).read().strip()
        except OSError:
            held = ""
        if not held and time.time() - os.path.getmtime(LOCK) < 5:
            return False  # just created; its owner is still writing its pid
        try:  # never os.kill(pid, 0): on Windows that terminates it
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(held or 0))
            stale = not h
            if h:
                ctypes.windll.kernel32.CloseHandle(h)
        except (OSError, ValueError, AttributeError):
            stale = False
        if time.time() - os.path.getmtime(LOCK) < 1800 and not force and not stale:
            return False
        tmp = f"{LOCK}.{os.getpid()}.tmp"  # take over by replace, then confirm: of two takers only the last writer wins
        with open(tmp, "w") as f:
            f.write(str(os.getpid()))
        os.replace(tmp, LOCK)
        time.sleep(0.3)
        try:
            return open(LOCK).read().strip() == str(os.getpid())
        except OSError:
            return False


def release_gpu_lock():
    try:
        if open(LOCK).read().strip() == str(os.getpid()):
            os.remove(LOCK)
    except OSError:
        pass


def write_status(path, **kv):
    """Atomic status.json for the SketchUp job poller."""
    import time
    if path:
        kv["time"] = time.strftime("%H:%M:%S")
        with open(path + ".tmp", "w", encoding="utf8") as f:
            json.dump(kv, f)
        os.replace(path + ".tmp", path)


def load_job(ap, argv, tool):
    """Parse argv; --job JSON fills the options not given on the command line (keys = option names, dashes or underscores,
    'in' for --in). Job values go through argparse too, so choices and types are checked the same way. A bad option
    answers {"ok": false} with exit 1 (argparse's own exit 2 would read as "GPU busy")."""
    ap.allow_abbrev = False
    ap.error = lambda msg: emit({"ok": False, "tool": tool, "error": msg}, 1)
    a = ap.parse_args(argv)
    if not a.job:
        return a
    by_dest = {act.dest: act for act in ap._actions if act.option_strings}
    extra = []
    for k, v in json.load(open(a.job, encoding="utf8")).items():
        act = by_dest.get({"in": "inp"}.get(k, k).replace("-", "_"))
        if act is None or v is None or act.dest == "job":
            continue
        if act.nargs == 0:  # a flag
            extra += [act.option_strings[0]] if v else []
            continue
        extra.append(f"{act.option_strings[0]}={','.join(map(str, v)) if isinstance(v, list) else v}")
    return ap.parse_args(extra + argv)  # the command line comes last, so it wins


STEP_LIMIT_S = 25.0  # one SDXL step takes 0.3 - 3 s on a 16 GB card; far slower means VRAM spilled into system RAM


class Spilled(RuntimeError):
    pass


def step_guard(limit=None):
    """callback_on_step_end that stops a run whose steps crawl (graphics memory overflowed into shared system memory).
    limit: seconds a step may take (default STEP_LIMIT_S; layer-by-layer offload is slow by design and passes a larger one)."""
    import time
    last = [time.time()]

    def cb(pipe, i, t, kw):
        now = time.time()
        if i > 0 and now - last[0] > (limit or STEP_LIMIT_S):
            raise Spilled(f"a step took {now - last[0]:.0f} s: graphics memory ran out and spilled into system memory. Close other "
                          "GPU apps (SketchUp windows, renderers) or use a smaller frame, then try again")
        last[0] = now
        try:
            os.utime(LOCK)  # the lock stays fresh through a long job (others treat a lock older than 30 min as stale)
        except OSError:
            pass
        return kw
    return cb


def gpu_status(threshold_pct=30, samples=5, gap=0.6):
    """GPU util (max of several samples) / memory / compute processes, so callers avoid fighting a renderer."""
    import subprocess, time
    nw = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # from pythonw a console tool would flash a window
    try:
        q = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10, creationflags=nw).stdout.strip().split(",")
        p = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name", "--format=csv,noheader"],
                           capture_output=True, text=True, timeout=10, creationflags=nw).stdout.strip().splitlines()
        util, used, total = int(q[1]), int(q[2]), int(q[3])
        for _ in range(samples - 1):
            time.sleep(gap)
            util = max(util, int(subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                                                capture_output=True, text=True, timeout=10, creationflags=nw).stdout.strip()))
        return {"name": q[0].strip(), "util_pct": util, "mem_used_mb": used, "mem_total_mb": total,
                "procs": p, "free": util < threshold_pct}
    except Exception as e:
        return {"error": str(e), "free": True}
