"""Background job manager: queued work with progress, cancellation and bounded history."""

import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor

MAX_FINISHED = 200  # finished jobs kept for polling; oldest dropped first


class Cancelled(Exception):
    pass


class Job:
    def __init__(self, kind, params):
        self.id = uuid.uuid4().hex
        self.kind = kind
        self.params = params
        self.status = "queued"
        self.progress = 0.0
        self.message = ""
        self.result = None
        self.error = None
        self.created = time.time()
        self._cancel = threading.Event()

    def report(self, progress, message=""):
        """Called by handlers; raises Cancelled when the client asked to stop."""
        if self._cancel.is_set():
            raise Cancelled()
        self.progress = max(self.progress, min(float(progress), 1.0))
        self.message = message

    @property
    def finished(self):
        return self.status in ("done", "failed", "cancelled")

    def snapshot(self):
        return {"id": self.id, "kind": self.kind, "status": self.status, "progress": round(self.progress, 3),
                "message": self.message, "result": self.result, "error": self.error}


class JobManager:
    def __init__(self, kinds, workers=2):
        self.kinds = kinds
        self._jobs = {}
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="job")

    def submit(self, kind, params):
        if kind not in self.kinds:
            raise ValueError(f"unknown job kind: {kind}")
        if not isinstance(params, dict):
            raise ValueError("params must be a JSON object")
        job = Job(kind, params)
        with self._lock:
            self._jobs[job.id] = job
            self._prune()
        self._pool.submit(self._run, job)
        return job

    def get(self, job_id):
        with self._lock:
            return self._jobs.get(job_id)

    def cancel(self, job_id):
        job = self.get(job_id)
        if job and not job.finished:
            job._cancel.set()
            if job.status == "queued":
                job.status = "cancelled"
        return job

    def counts(self):
        with self._lock:
            jobs = list(self._jobs.values())
        return {s: sum(j.status == s for j in jobs) for s in ("queued", "running")}

    def _run(self, job):
        if job._cancel.is_set():
            job.status = "cancelled"
            return
        job.status = "running"
        try:
            job.result = self.kinds[job.kind](job.params, job)
            job.progress = 1.0
            job.status = "done"
        except Cancelled:
            job.status = "cancelled"
        except ValueError as e:  # invalid input: message is for the user
            job.error = str(e)
            job.status = "failed"
        except Exception as e:  # bug: keep the engine alive, report it
            traceback.print_exc()
            job.error = f"internal engine error: {e.__class__.__name__}: {e}"
            job.status = "failed"

    def _prune(self):
        done = [j for j in self._jobs.values() if j.finished]
        for j in sorted(done, key=lambda j: j.created)[:max(0, len(done) - MAX_FINISHED)]:
            del self._jobs[j.id]
