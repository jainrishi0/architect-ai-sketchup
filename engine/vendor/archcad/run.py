"""Reproducible build-run folders and SHA-256 input manifests."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any


@dataclass(frozen=True, slots=True)
class InputRecord:
    path: str
    sha256: str
    size_bytes: int


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_run(output_root: Path, project_name: str, inputs: list[Path] | None = None) -> Path:
    """Create a unique run directory and initial manifest without touching source files."""
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", project_name.strip()).strip("-._") or "project"
    root = output_root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    run = root / f"{safe}-{stamp}"
    run.mkdir(exist_ok=False)
    records = []
    for item in inputs or []:
        source = item.resolve(strict=True)
        if not source.is_file():
            raise ValueError(f"Manifest input is not a file: {source}")
        records.append(asdict(InputRecord(source.name, sha256_file(source), source.stat().st_size)))
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "project": project_name,
        "run_id": run.name,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "inputs": records,
        "adapters": {},
        "outputs": [],
        "validation": {"status": "not-run", "checks": []},
    }
    (run / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (run / "run.log").write_text("", encoding="utf-8")
    return run


def record_output(run_dir: Path, output_path: Path, kind: str) -> dict[str, Any]:
    """Record a generated file only if it resides within this run directory."""
    run = run_dir.resolve(strict=True)
    output = output_path.resolve(strict=True)
    if not output.is_file() or not output.is_relative_to(run):
        raise ValueError("Generated output must be a file inside its run directory")
    manifest_path = run / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    record = {"path": output.relative_to(run).as_posix(), "kind": kind,
              "size_bytes": output.stat().st_size, "sha256": sha256_file(output)}
    manifest["outputs"].append(record)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return record
