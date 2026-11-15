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


def gpu_status(threshold_pct=30, samples=5, gap=0.6):
    """GPU util (max of several samples) / memory / compute processes, so callers avoid fighting a renderer."""
    import subprocess, time
    try:
        q = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.strip().split(",")
        p = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name", "--format=csv,noheader"],
                           capture_output=True, text=True, timeout=10).stdout.strip().splitlines()
        util, used, total = int(q[1]), int(q[2]), int(q[3])
        for _ in range(samples - 1):
            time.sleep(gap)
            util = max(util, int(subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                                                capture_output=True, text=True, timeout=10).stdout.strip()))
        return {"name": q[0].strip(), "util_pct": util, "mem_used_mb": used, "mem_total_mb": total,
                "procs": p, "free": util < threshold_pct}
    except Exception as e:
        return {"error": str(e), "free": True}
