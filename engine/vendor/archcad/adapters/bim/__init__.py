"""Read-only discovery and capability reporting for optional Blender/BIM tools.

This adapter intentionally does not start Blender or execute embedded Python.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ToolStatus:
    name: str
    available: bool
    executable: str | None = None
    version: str | None = None
    detail: str = ""


def _existing_executable(candidates: list[Path]) -> Path | None:
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def discover_blender() -> ToolStatus:
    """Find Blender without launching it; PATH and standard Windows locations only."""
    candidates: list[Path] = []
    on_path = shutil.which("blender")
    if on_path:
        candidates.append(Path(on_path))
    program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    candidates.extend((program_files / "Blender Foundation").glob("Blender*"))
    executable = _existing_executable([p if p.name.lower() == "blender.exe" else p / "blender.exe" for p in candidates])
    if not executable:
        return ToolStatus("Blender", False, detail="Not found on PATH or in the standard Program Files location.")
    return ToolStatus("Blender", True, str(executable), detail="Found; version not queried because discovery never launches Blender.")


def discover_ifcopenshell() -> ToolStatus:
    """Report whether the current Python can import IfcOpenShell."""
    try:
        spec = importlib.util.find_spec("ifcopenshell")
    except (ImportError, ValueError):
        spec = None
    if spec is None:
        return ToolStatus("IfcOpenShell (current Python)", False, detail="Optional dependency is not importable; no installation was attempted.")
    return ToolStatus("IfcOpenShell (current Python)", True, detail=f"Import location: {spec.origin or 'namespace package'}; version not executed.")


def discover_bonsai() -> ToolStatus:
    """Conservative filesystem discovery for Bonsai's Blender add-on package."""
    roots: list[Path] = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        blender_root = Path(appdata) / "Blender Foundation" / "Blender"
        if blender_root.is_dir():
            roots.extend(blender_root.glob("*/extensions/*/bonsai"))
            roots.extend(blender_root.glob("*/scripts/addons/bonsai"))
    for root in roots:
        if root.is_dir():
            return ToolStatus("Bonsai", True, detail=f"Package directory found: {root}; not loaded or executed.")
    return ToolStatus("Bonsai", False, detail="Not found in standard per-user Blender extension/add-on directories; other install locations may exist.")


def discover_bim_tools() -> tuple[ToolStatus, ...]:
    """Return read-only capability observations for the optional BIM toolchain."""
    return discover_blender(), discover_bonsai(), discover_ifcopenshell()


def preflight_ifc(path: str | Path) -> list[str]:
    """Check file readability and IFC STEP header only; this is not schema validation."""
    candidate = Path(path)
    errors: list[str] = []
    if not candidate.is_file():
        return [f"IFC file does not exist: {candidate}"]
    try:
        with candidate.open("rb") as stream:
            prefix = stream.read(4096)
    except OSError as exc:
        return [f"Could not read IFC file: {exc}"]
    if not prefix.lstrip().startswith(b"ISO-10303-21;"):
        errors.append("Missing ISO-10303-21; STEP header (preflight only).")
    if b"FILE_SCHEMA" not in prefix:
        errors.append("Missing FILE_SCHEMA in the first 4096 bytes (preflight only).")
    return errors


def validate_ifc(path: str | Path) -> list[str]:
    """Placeholder contract: report why independent IFC validation cannot run."""
    errors = preflight_ifc(path)
    if errors:
        return errors
    tool = discover_ifcopenshell()
    return ["IFC preflight passed, but full schema/model validation is not implemented. Install no tools automatically; configure an approved IfcOpenShell/Bonsai validator before claiming IFC validity."] if not tool.available else ["IFC preflight passed. IfcOpenShell is importable, but full schema/model validation is not implemented by this adapter."]
