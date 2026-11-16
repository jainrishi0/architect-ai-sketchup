"""Manifest and generated-file inventory checks (not CAD/IFC semantic validation)."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True, slots=True)
class ValidationReport:
    status: str
    checks: tuple[Check, ...]

    @property
    def passed(self) -> bool:
        return self.status == "passed"


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_inventory(run_dir: str | Path, manifest: dict[str, Any]) -> tuple[Check, ...]:
    """Check recorded paths, size and SHA-256; presence is not format validity."""
    root = Path(run_dir).resolve(strict=True)
    outputs = manifest.get("outputs")
    if not isinstance(outputs, list):
        return (Check("output-inventory", False, "manifest outputs must be a list"),)
    checks: list[Check] = []
    seen: set[str] = set()
    issues: list[str] = []
    for index, record in enumerate(outputs):
        if not isinstance(record, dict):
            issues.append(f"output #{index + 1} is not an object")
            continue
        rel = record.get("path")
        if not isinstance(rel, str) or not rel.strip():
            issues.append(f"output #{index + 1} has no relative path")
            continue
        candidate = (root / rel).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            issues.append(f"output path escapes run directory: {rel}")
            continue
        canonical = candidate.relative_to(root).as_posix().casefold()
        if canonical in seen:
            issues.append(f"duplicate output path: {rel}")
            continue
        seen.add(canonical)
        if not candidate.is_file():
            issues.append(f"recorded output is missing or not a file: {rel}")
            continue
        expected_size = record.get("size_bytes")
        if not isinstance(expected_size, int) or expected_size != candidate.stat().st_size:
            issues.append(f"size mismatch for {rel}")
        expected_hash = record.get("sha256")
        if not isinstance(expected_hash, str) or expected_hash.lower() != _hash_file(candidate):
            issues.append(f"SHA-256 mismatch for {rel}")
    checks.append(Check("output-inventory", not issues,
                        "All recorded files match their size/hash." if not issues else "; ".join(issues)))
    return tuple(checks)


def validate_deliverable_coverage(expected: Iterable[str], manifest: dict[str, Any]) -> Check:
    """Check required sheet IDs and their DXF/SVG records, not drawing semantics."""
    required = {str(item) for item in expected}
    sheets = manifest.get("sheets", [])
    actual_sheets = {item for item in sheets if isinstance(item, str)} if isinstance(sheets, list) else set()
    records = manifest.get("outputs", [])
    kinds_by_sheet: dict[str, set[str]] = {}
    for record in records:
        if isinstance(record, dict) and isinstance(record.get("kind"), str):
            path = record.get("path")
            if isinstance(path, str):
                kinds_by_sheet.setdefault(Path(path).stem, set()).add(record["kind"])
    missing = sorted(required - actual_sheets)
    missing_files = sorted(sheet for sheet in required & actual_sheets if not {"dxf-r12", "svg"}.issubset(kinds_by_sheet.get(sheet, set())))
    details = []
    if missing:
        details.append("missing sheet declarations: " + ", ".join(missing))
    if missing_files:
        details.append("sheets missing DXF/SVG records: " + ", ".join(missing_files))
    if not details:
        details.append("Every expected sheet is declared with DXF and SVG records; drawing content was not inspected.")
    return Check("deliverable-coverage", not missing and not missing_files, "; ".join(details))

def validate_manifest_status(manifest: dict[str, Any]) -> Check:
    """Ensure manifest status does not overstate absent checks."""
    validation = manifest.get("validation")
    if not isinstance(validation, dict):
        return Check("manifest-status", False, "manifest validation section is missing or malformed")
    status = validation.get("status")
    checks = validation.get("checks")
    if status not in {"not-run", "passed", "failed", "partial"}:
        return Check("manifest-status", False, f"unsupported validation status: {status!r}")
    if not isinstance(checks, list):
        return Check("manifest-status", False, "validation checks must be a list")
    if status == "passed" and not checks:
        return Check("manifest-status", False, "status cannot be passed with no recorded checks")
    failed_entries = [item for item in checks if isinstance(item, dict) and item.get("passed") is False]
    if status == "passed" and failed_entries:
        return Check("manifest-status", False, "status is passed but one or more recorded checks failed")
    return Check("manifest-status", True, f"Recorded status is {status!r}; this does not establish CAD/IFC validity.")


def validate_run(run_dir: str | Path, expected_deliverables: Iterable[str]) -> ValidationReport:
    """Produce a conservative overall report from a run's existing manifest."""
    root = Path(run_dir).resolve(strict=True)
    path = root / "manifest.json"
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return ValidationReport("failed", (Check("manifest-readable", False, str(exc)),))
    if not isinstance(manifest, dict):
        return ValidationReport("failed", (Check("manifest-readable", False, "manifest root must be an object"),))
    checks = list(validate_inventory(root, manifest))
    checks.append(validate_deliverable_coverage(expected_deliverables, manifest))
    checks.append(validate_manifest_status(manifest))
    status = "passed" if all(check.passed for check in checks) else "failed"
    return ValidationReport(status, tuple(checks))
