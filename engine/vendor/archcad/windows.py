"""Read-only host platform discovery; never launches or configures applications."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import sys


@dataclass(frozen=True, slots=True)
class ToolCheck:
    name: str
    found: bool
    path: Path | None
    detail: str


@dataclass(frozen=True, slots=True)
class WindowsEnvironment:
    platform: str
    autocad: tuple[ToolCheck, ...]
    architecture_evidence: tuple[Path, ...]
    blender: ToolCheck
    python: ToolCheck

    @property
    def summary(self) -> str:
        checks = (*self.autocad, self.blender, self.python)
        return f"{sum(check.found for check in checks)}/{len(checks)} requested checks found; discovery is read-only."


def _file_check(name: str, candidate: Path | None, detail_missing: str) -> ToolCheck:
    if candidate is not None:
        try:
            resolved = candidate.expanduser().resolve(strict=True)
        except (OSError, RuntimeError):
            resolved = None
        if resolved is not None and resolved.is_file():
            return ToolCheck(name, True, resolved, "Executable file found; it was not launched.")
    return ToolCheck(name, False, None, detail_missing)


def discover_windows_environment(
    *,
    program_files: Path | None = None,
    path_env: str | None = None,
    python_executable: Path | None = None,
) -> WindowsEnvironment:
    """Discover common Windows installs by file existence only."""
    pf = program_files or Path(os.environ.get("ProgramW6432", r"C:\Program Files"))
    search_path = os.environ.get("PATH", "") if path_env is None else path_env
    path_dirs = [Path(p.strip().strip('"')) for p in search_path.split(os.pathsep) if p.strip()]

    autocad_checks: list[ToolCheck] = []
    architecture_paths: list[Path] = []
    for version in ("2025", "2026"):
        root = pf / "Autodesk" / f"AutoCAD {version}"
        autocad_checks.append(_file_check(f"AutoCAD {version}", root / "acad.exe", "Not found in standard Program Files location."))
        for filename in ("AecArchBase.dbx", "AecBase.dbx"):
            candidate = root / filename
            if candidate.is_file():
                architecture_paths.append(candidate.resolve())

    blender_candidates: list[Path] = []
    located = shutil.which("blender", path=search_path)
    if located:
        blender_candidates.append(Path(located))
    foundation = pf / "Blender Foundation"
    if foundation.is_dir():
        blender_candidates.extend(sorted(foundation.glob("Blender*/blender.exe")))
    blender = next((check for candidate in blender_candidates
                    if (check := _file_check("Blender", candidate, "Not found." )).found),
                   ToolCheck("Blender", False, None, "Not found on PATH or in standard Program Files location."))

    py_candidate = python_executable or Path(sys.executable)
    if not py_candidate.is_absolute():
        py_candidate = next((directory / py_candidate for directory in path_dirs
                             if (directory / py_candidate).is_file()), py_candidate)
    python = _file_check("Python", py_candidate, "Current Python executable was not found on disk.")
    return WindowsEnvironment(os.name, tuple(autocad_checks), tuple(architecture_paths), blender, python)
