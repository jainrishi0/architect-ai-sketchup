"""Read-only YQArch discovery; this adapter never loads or executes YQArch code."""
from __future__ import annotations
from dataclasses import asdict, dataclass
from pathlib import Path
import os
import re
from typing import Iterable

YQARCH_MARKERS = ("yqarch.vlx", "yqarch.dll")
SUPPORT_FILES = ("readme.txt", "readme.md", "version.txt", "setup.ini", "install.ini")

@dataclass(frozen=True, slots=True)
class YQArchInstallation:
    root: str
    system_directory: str
    marker_files: tuple[str, ...]
    version_hints: tuple[str, ...]
    autocad_support_hints: tuple[int, ...]
    compatibility: str
    execution_enabled: bool = False

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

def default_search_roots() -> tuple[Path, ...]:
    """Likely locations only; no registry reads or writes are performed."""
    candidates = [Path(r"C:\yqarch"), Path(r"C:\Program Files\YQArch")]
    for env_name in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(env_name)
        if base:
            candidates.extend((Path(base) / "YQArch", Path(base) / "Autodesk" / "ApplicationPlugins" / "YQArch.bundle"))
    return tuple(candidates)

def _text_hints(root: Path) -> tuple[tuple[str, ...], tuple[int, ...]]:
    versions: set[str] = set()
    support: set[int] = set()
    try:
        for file in root.rglob("*"):
            if not file.is_file() or file.suffix.lower() not in {".txt", ".md", ".ini", ".xml"}:
                continue
            if file.name.lower() not in SUPPORT_FILES and "yqarch" not in file.name.lower():
                continue
            try:
                content = file.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            versions.update(re.findall(r"(?i)\bYQArch\s*(?:version\s*)?([0-9]+(?:\.[0-9]+){1,3}[a-z]?)\b", content))
            for match in re.findall(r"(?i)(?:AutoCAD|CAD)\s*(?:20)?(\d{2})\b", content):
                year = int(match)
                if year < 100:
                    support.add(2000 + year)
                elif 2000 <= year <= 2099:
                    support.add(year)
    except OSError:
        pass
    return tuple(sorted(versions)), tuple(sorted(support))

def _system_dirs(root: Path) -> Iterable[Path]:
    yield root
    try:
        for child in root.iterdir():
            if child.is_dir() and child.name.lower() in {"sys", "system", "support"}:
                yield child
    except OSError:
        return

def discover_yqarch(search_roots: Iterable[str | Path] | None = None) -> list[YQArchInstallation]:
    """Find installations by known marker filenames, without invoking them."""
    roots = [Path(item) for item in search_roots] if search_roots is not None else list(default_search_roots())
    results: list[YQArchInstallation] = []
    seen: set[str] = set()
    for root in roots:
        if not root.exists() or not root.is_dir():
            continue
        for system_dir in _system_dirs(root):
            try:
                markers = tuple(sorted(name for name in YQARCH_MARKERS if (system_dir / name).is_file()))
            except OSError:
                continue
            if not markers:
                continue
            canonical = str(system_dir.resolve()).casefold()
            if canonical in seen:
                continue
            seen.add(canonical)
            versions, support = _text_hints(root)
            results.append(YQArchInstallation(str(root.resolve()), str(system_dir.resolve()), markers, versions, support, "unverified"))
    return sorted(results, key=lambda item: item.system_directory.casefold())

def compatibility_for(installation: YQArchInstallation, autocad_year: int) -> str:
    """Return advisory status; documentation claims are not live compatibility tests."""
    if autocad_year in installation.autocad_support_hints:
        return "documented-support-only"
    if installation.autocad_support_hints and autocad_year > max(installation.autocad_support_hints):
        return "outside-documented-range"
    return "unverified"

def health_report(search_roots: Iterable[str | Path] | None = None, autocad_year: int | None = None) -> dict[str, object]:
    installations = discover_yqarch(search_roots)
    records = []
    for installation in installations:
        record = installation.to_dict()
        if autocad_year is not None:
            record["requested_autocad_year"] = autocad_year
            record["compatibility"] = compatibility_for(installation, autocad_year)
        records.append(record)
    return {"adapter": "yqarch-read-only", "status": "found" if records else "not-found", "installations": records,
            "execution_enabled": False,
            "notes": ["Discovery reads marker names and documentation/configuration files only.",
                      "No registry, AutoCAD profile, support path, or YQArch binary is modified or executed.",
                      "Compatibility is advisory; live validation must use a disposable profile and copied drawing."]}


