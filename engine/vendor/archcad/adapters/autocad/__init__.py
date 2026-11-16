"""Safe, read-only AutoCAD discovery and serialized MCP request planning."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import shutil
import threading
from typing import Any, Callable


@dataclass(frozen=True, slots=True)
class AutoCADInstallation:
    version: str
    executable: Path | None
    core_console: Path | None
    architecture_modules: tuple[str, ...] = ()

    @property
    def found(self) -> bool:
        return self.executable is not None and self.executable.is_file()


@dataclass(frozen=True, slots=True)
class HealthReport:
    platform: str
    installations: tuple[AutoCADInstallation, ...]
    yqarch_root: Path | None
    mcp_configured: bool = False
    live_connection_tested: bool = False

    @property
    def ok(self) -> bool:
        return any(item.found for item in self.installations)


def _existing_file(path: Path) -> Path | None:
    return path if path.is_file() else None


def discover_autocad(
    *,
    program_files: Path | None = None,
    program_files_x86: Path | None = None,
    path_env: str | None = None,
) -> HealthReport:
    """Find common Autodesk install locations without launching AutoCAD or editing config."""
    pf = program_files or Path(os.environ.get("ProgramW6432", r"C:\Program Files"))
    pf86 = program_files_x86 or Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
    path_value = os.environ.get("PATH", "") if path_env is None else path_env
    path_dirs = [Path(segment.strip('"')) for segment in path_value.split(os.pathsep) if segment]
    found: list[AutoCADInstallation] = []
    for version in ("2025", "2026"):
        root = pf / f"Autodesk/AutoCAD {version}"
        acad = _existing_file(root / "acad.exe")
        core = _existing_file(root / "accoreconsole.exe")
        if acad is None:
            for directory in path_dirs:
                candidate = _existing_file(directory / "acad.exe")
                if candidate:
                    acad = candidate
                    break
        modules: list[str] = []
        for module in ("AecArchBase.dbx", "AecBase.dbx", "AecbModeler.dbx"):
            if _existing_file(root / module):
                modules.append(module)
        if acad or core or modules:
            found.append(AutoCADInstallation(version, acad, core, tuple(modules)))
    yqarch = Path(r"C:\yqarch\YQArch\sys")
    yqarch_root = yqarch if yqarch.is_dir() else None
    if not found:
        # 32-bit Program Files is searched only for discovery, never mutated.
        candidate = pf86 / "Autodesk" / "AutoCAD 2025" / "acad.exe"
        if candidate.is_file():
            found.append(AutoCADInstallation("2025", candidate, _existing_file(candidate.with_name("accoreconsole.exe"))))
    return HealthReport(os.name, tuple(found), yqarch_root)


@dataclass(frozen=True, slots=True)
class MCPRequest:
    """An idempotent request envelope; transport implementation is intentionally separate."""

    request_id: str
    action: str
    drawing_path: Path
    payload: dict[str, Any]
    dry_run: bool = True

    def validate(self, project_root: Path, *, allow_live_write: bool = False) -> None:
        if not self.request_id.strip():
            raise ValueError("request_id is required for deduplication")
        if not self.action.strip():
            raise ValueError("action is required")
        root = project_root.resolve()
        target = self.drawing_path.resolve()
        try:
            target.relative_to(root)
        except ValueError as exc:
            raise ValueError("drawing_path must remain inside the project root") from exc
        if target.suffix.lower() not in {".dxf", ".dwg"}:
            raise ValueError("drawing_path must end in .dxf or .dwg")
        if not self.dry_run and not allow_live_write:
            raise PermissionError("live drawing writes require explicit approval")
        if not self.dry_run and target.suffix.lower() == ".dwg":
            raise ValueError("direct DWG mutation is disabled; use a copied drawing and a verified exporter")


class SerializedMCPDispatcher:
    """Serializes future MCP calls and ensures a request ID is executed at most once per process."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._results: dict[str, Any] = {}

    def dispatch(self, request: MCPRequest, project_root: Path, transport: Callable[[MCPRequest], Any], *, allow_live_write: bool = False) -> Any:
        request.validate(project_root, allow_live_write=allow_live_write)
        with self._lock:
            if request.request_id in self._results:
                return self._results[request.request_id]
            result = transport(request)
            self._results[request.request_id] = result
            return result


def inspect_dxf(path: Path) -> dict[str, Any]:
    """Perform shallow DXF sanity checks without opening or modifying the file."""
    path = path.resolve(strict=True)
    if not path.is_file() or path.suffix.lower() != ".dxf":
        raise ValueError("expected an existing .dxf file")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        first = stream.read(256)
        digest.update(first)
        while block := stream.read(1024 * 1024):
            digest.update(block)
    text = first.decode("ascii", errors="ignore").lstrip("\ufeff\r\n \t")
    if not text.startswith("0"):
        raise ValueError("file does not begin with a DXF group code")
    return {"path": str(path), "size_bytes": path.stat().st_size, "sha256": digest.hexdigest(), "header_prefix_valid": True, "independent_reopen": False}


def executable_on_path(name: str) -> str | None:
    """Return an executable path for diagnostics only; never invoke it."""
    return shutil.which(name)
