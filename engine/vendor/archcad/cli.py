"""CLI for deterministic, dependency-free synthetic benchmark generation."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
from dataclasses import asdict
from uuid import uuid4
import zlib

from archcad.building import load_building
from archcad.design_check import check_accessibility, check_building, check_sheets, search_dimensions, summarise
from archcad.vastu import check_vastu
from archcad.boq import boq
from archcad.native import expected as native_counts, script as native_script
import csv
from archcad.plotcheck import png_ink_fraction
from archcad.drawing import DISCLAIMER, build_sheets, save_dxf, save_svg
from archcad.dxf import DXFError, validate_dxf


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="archcad", description="Architectural CAD/BIM automation")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("health", help="Run read-only environment checks")
    bench = subparsers.add_parser("benchmark", help="Generate the synthetic apartment benchmark")
    bench.add_argument("--spec", required=True, type=Path, help="Benchmark JSON input")
    bench.add_argument("--out", required=True, type=Path, help="Output root; a new run folder is created inside")
    inspect = subparsers.add_parser("validate-dxf", help="Independently parse one DXF or every DXF in a folder")
    inspect.add_argument("path", type=Path, help="DXF file or directory containing DXF files")
    inspect.add_argument("--record", action="store_true", help="Save report and update manifest in a generated run folder")
    inspect.add_argument("--summary", action="store_true", help="Print a concise result instead of each entity inventory")
    png = subparsers.add_parser("check-png", help="Measure ink coverage of a plotted PNG preview (fails blank plots)")
    png.add_argument("path", type=Path)
    png.add_argument("--min-ink", type=float, default=0.002, help="Minimum fraction of inked pixels")
    ifc = subparsers.add_parser("export-ifc", help="Export the run's model to IFC4 with IfcOpenShell and validate it")
    ifc.add_argument("run", type=Path, help="Generated run folder")
    ifc.add_argument("--spec", required=True, type=Path, help="Benchmark JSON the run was generated from")
    lay = subparsers.add_parser("layout", help="Generate a plan spec from a room programme (brief JSON)")
    lay.add_argument("--brief", required=True, type=Path)
    lay.add_argument("--out", required=True, type=Path, help="Spec JSON to write (refuses to overwrite)")
    dims = subparsers.add_parser("dims", help="Search the dimension database (min / standard / comfortable / premium / accessible)")
    dims.add_argument("term", help="e.g. door or bed")
    desc = subparsers.add_parser("describe", help="Turn a plain-English description into a layout brief (local LLM via Ollama, rules fallback)")
    desc.add_argument("text", help='e.g. "3BHK on a 40 by 60 feet plot, east facing, vastu, with a pooja room"')
    desc.add_argument("--out", required=True, type=Path, help="Brief JSON to write (refuses to overwrite)")
    desc.add_argument("--no-llm", action="store_true", help="Use the rules parser only")
    edit = subparsers.add_parser("edit", help="Dimension-driven edit of a plan spec through the constraint solver")
    edit.add_argument("--spec", required=True, type=Path)
    edit.add_argument("--set", dest="edits", action="append", required=True, help="e.g. 'Living.width_mm=5400' or 'Passage.depth_mm=1500@N'")
    edit.add_argument("--out", required=True, type=Path, help="Spec JSON to write (refuses to overwrite)")
    intake = subparsers.add_parser("intake", help="The brief interview: asks every question still open and writes the brief")
    intake.add_argument("--text", default="", help="A one-line description to start from (its answers are not asked again)")
    intake.add_argument("--answers", type=Path, help="key=value answers file to start from")
    intake.add_argument("--out", type=Path, help="Brief JSON to write (refuses to overwrite)")
    intake.add_argument("--defaults", action="store_true", help="Answer every open question with its default, ask nothing")
    intake.add_argument("--questions-lsp", type=Path, help="Write the open questions as AutoLISP for ARCHAI and stop")
    make = subparsers.add_parser("make", help="Interview answers to the full drawing set in one step (brief, plan, sheets)")
    make.add_argument("--text", default="")
    make.add_argument("--answers", type=Path)
    make.add_argument("--out", required=True, type=Path, help="Output root; a new run folder is created inside")
    make.add_argument("--sheets-lsp", type=Path, help="Write the sheets (name, DXF, scale) as AutoLISP for ARCHAI")
    return parser


def _write_new(path: Path, value: object) -> None:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    _atomic_json_write(path, value)


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _atomic_json_write(path: Path, payload: dict) -> None:
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def generate_benchmark(spec_path: Path, output_root: Path) -> Path:
    """Generate new DXF and SVG artifacts; never replace an existing run or file."""
    spec_path = spec_path.resolve(strict=True)
    if not spec_path.is_file():
        raise ValueError(f"Spec is not a file: {spec_path}")
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    sheets = build_sheets(spec)
    project_name = spec.get("project", {}).get("name", "two-bedroom-apartment")
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", project_name).strip("-._") or "project"
    output_root = output_root.resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    while True:
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        run_dir = output_root / f"{slug}-{run_id}"
        staging_dir = output_root / f".{slug}-{run_id}.partial"
        if run_dir.exists() or staging_dir.exists():
            continue
        try:
            staging_dir.mkdir(exist_ok=False)
            break
        except FileExistsError:
            continue
    try:
        records = []
        native_expected = {}
        for sheet in sheets:
            # AutoLISP the DWG export runs to rebuild dimensions, hatches and tags as native objects
            (staging_dir / f"{sheet.name}.native.lsp").write_text(native_script(sheet), encoding="ascii", errors="replace")
            native_expected[sheet.name] = native_counts(sheet)
            dxf_path = staging_dir / f"{sheet.name}.dxf"
            svg_path = staging_dir / f"{sheet.name}.svg"
            save_dxf(sheet, dxf_path)
            save_svg(sheet, svg_path)
            for path, kind in ((dxf_path, "dxf-r12"), (svg_path, "svg")):
                records.append({"path": path.name, "kind": kind, "size_bytes": path.stat().st_size, "sha256": _hash(path)})
        manifest = {
            "schema_version": 1,
            "project": project_name,
            "run_id": run_dir.name,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "source_spec": {"path": spec_path.name, "sha256": _hash(spec_path)},
            "status": "generated-unverified",
            "disclaimer": DISCLAIMER,
            "sheets": [sheet.name for sheet in sheets],
            "sheet_scales": {sheet.name: sheet.scale for sheet in sheets},
            "sheet_frames": {sheet.name: [round(v, 3) for v in (sheet.frame.x0, sheet.frame.y0, sheet.frame.x1, sheet.frame.y1)] for sheet in sheets},
            "outputs": records,
            "validation": {"status": "not-run", "checks": ["synthetic geometry generation only; no CAD/BIM application reopen was performed"]},
            "not_generated": ["native DWG", "IFC4 model", "PDF", "code-compliant construction details"],
        }
        # Advisory design/drafting checks against data/standards.json (never a compliance claim).
        levels = spec.get("levels") or [spec]
        multi = len(levels) > 1
        site = spec.get("site") or {}
        findings = []
        for level in levels:
            b = load_building(level)
            found = check_building(b) + (check_vastu(b, float(site.get("north_deg", 0))) if site.get("vastu") else [])
            found += check_accessibility(b) if (site.get("accessible") or level.get("site", {}).get("accessible")) else []
            label = level["storeys"][0].get("name", "")
            findings += [f | {"subject": f"{label}: {f['subject']}"} for f in found] if multi else found
        findings += check_sheets(sheets)
        manifest["design_check"] = {"report": "design-check.json", "advisory": True, **summarise(findings)}
        (staging_dir / "design-check.json").write_text(json.dumps({"advisory": True, "findings": findings}, indent=2) + "\n", encoding="utf-8")
        with (staging_dir / "boq.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["ref", "item", "unit", "qty", "rate", "amount", "basis"])
            for level in levels:
                label = level["storeys"][0].get("name", "") if multi else ""
                w.writerows([f"{label} {r['ref']}".strip(), r["item"], r["unit"], r["qty"], "", "", r["basis"]] for r in boq(load_building(level)))
        (staging_dir / "native.json").write_text(json.dumps({"schema_version": 1, "sheets": native_expected}, indent=2) + "\n", encoding="utf-8")
        (staging_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        (staging_dir / "run.log").write_text(f"Generated {len(records)} drawing files. {DISCLAIMER}\n", encoding="utf-8")
        staging_dir.rename(run_dir)  # publish a complete run atomically on the same volume
        return run_dir
    except Exception:
        # This path was created by this invocation and is always a child of output_root.
        resolved_stage = staging_dir.resolve()
        if resolved_stage.parent == output_root and staging_dir.exists():
            shutil.rmtree(staging_dir)
        raise


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "health":
        print("Core ready. AutoCAD/BIM writes are disabled; use benchmark for offline synthetic DXF/SVG generation.")
        return 0
    if args.command == "check-png":
        try:
            result = png_ink_fraction(args.path)
        except (OSError, ValueError, zlib.error) as exc:
            print(json.dumps({"passed": False, "error": str(exc)}))
            return 1
        result["passed"] = result["ink_fraction"] >= args.min_ink
        print(json.dumps(result))
        return 0 if result["passed"] else 1
    if args.command == "benchmark":
        try:
            run_dir = generate_benchmark(args.spec, args.out)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"archcad: {exc}", file=sys.stderr)
            return 2
        print(f"Created new run: {run_dir}")
        print(f"Generated: {', '.join(json.loads((run_dir / 'manifest.json').read_text(encoding='utf-8'))['sheets'])}")
        print("Generated DXF + SVG sheets (synthetic benchmark). DWG, PDF and IFC are produced and verified by the later run.ps1 steps.")
        dc = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))["design_check"]
        print(f"Design check (advisory, data/standards.json): {dc['passed']}/{dc['checked']} pass")
        for line in dc["failures"]:
            print(f"  ADVISORY {line}")
        return 0
    if args.command == "validate-dxf":
        source = args.path.resolve(strict=True)
        candidates = sorted(source.glob("*.dxf")) if source.is_dir() else [source]
        if not candidates:
            print(json.dumps({"status":"failed", "error":"No .dxf files found"}, indent=2))
            return 2
        results = []
        for candidate in candidates:
            try:
                results.append({"passed": True, **asdict(validate_dxf(candidate))})
            except (OSError, DXFError, ValueError) as exc:
                results.append({"passed": False, "path": str(candidate), "error": str(exc),
                                "validation_level": "independent-structural-parse"})
        passed = all(item["passed"] for item in results)
        report = {"status": "passed" if passed else "failed",
                  "validation_level": "independent-structural-parse",
                  "run_validation_status": "partial" if passed else "failed",
                  "autocad_reopen": False, "files_checked": len(results), "results": results}
        if args.record:
            if not source.is_dir() or not (source / "manifest.json").is_file():
                print(json.dumps({"status": "failed", "error": "--record requires a generated run folder with manifest.json"}, indent=2))
                return 2
            report_path = source / "validation-report.json"
            manifest_path = source / "manifest.json"
            if report_path.exists():
                print(json.dumps({"status": "failed", "error": f"Refusing to overwrite existing report: {report_path}"}, indent=2))
                return 2
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                if not isinstance(manifest, dict) or not isinstance(manifest.get("validation"), dict):
                    raise ValueError("Run manifest validation section is missing or malformed")
                manifest["validation"] = {
                    "status": "partial" if passed else "failed",
                    "checks": [
                        {"name": "independent-dxf-parse", "passed": passed,
                         "level": "independent-structural-parse", "files_checked": len(results)},
                        {"name": "autocad-gui-reopen-all", "passed": False,
                         "level": "not-run", "detail": "This parser does not open AutoCAD."},
                    ],
                }
                _atomic_json_write(report_path, report)
                _atomic_json_write(manifest_path, manifest)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                print(json.dumps({"status": "failed", "error": str(exc)}, indent=2))
                return 2
        if args.summary:
            failed = [item for item in results if not item["passed"]]
            print(f"Independent DXF parse {report['status']}: {sum(item['passed'] for item in results)}/{len(results)} files; AutoCAD reopen not run.")
            for item in failed:
                print(f"FAILED {item['path']}: {item['error']}")
            if args.record and report["status"] == "passed":
                print(f"Recorded partial validation in {source / 'validation-report.json'}")
        else:
            print(json.dumps(report, indent=2))
        return 0 if report["status"] == "passed" else 1
    if args.command == "dims":
        found = search_dimensions(args.term)
        for item in found:
            print(item["item"] + ": " + ", ".join(f"{k} {v}" for k, v in item.items() if k not in ("item", "basis")) + f"  [{item['basis']}]")
        if not found:
            print("No match. Items: " + "; ".join(i["item"] for i in search_dimensions("")))
        return 0 if found else 1
    if args.command == "describe":
        from archcad.describe import describe
        brief, intent, source = describe(args.text, use_llm=not args.no_llm)
        try:
            _write_new(args.out, brief)
        except OSError as exc:
            print(f"archcad describe: {exc}", file=sys.stderr)
            return 1
        print(f"Read by {source}: {json.dumps(intent)}")
        for note in brief.get("notes", []):
            print("Note:", note)
        print(f"Wrote {args.out}")
        return 0
    if args.command in ("intake", "make"):
        from archcad import intake as ik
        from archcad.layout import BriefError, generate_spec

        try:
            answers = ik.prefill(args.text) | (ik.read_answers(args.answers) if args.answers else {})
            if args.command == "intake" and args.questions_lsp:
                open_ = ik.missing(answers)
                if "type" not in answers:  # which questions apply depends on the type: it is asked first, alone
                    open_ = [ik.BY_KEY["type"]]
                args.questions_lsp.write_text(ik.questions_lisp(open_), encoding="utf-8")
                print(f"{len(open_)} open question(s) written to {args.questions_lsp}")
                return 0
            if args.command == "make" or args.defaults:
                answers |= {q.key: q.default for q in ik.missing(answers)}
            else:
                answers = ik.ask(answers)
            brief = ik.to_brief(answers)
            if args.command == "intake":
                if not args.out:
                    print(json.dumps(brief, indent=2))
                    return 0
                _write_new(args.out, brief)
                print(f"Wrote {args.out}: {brief['intake']['description']}")
                return 0
            out_root = args.out.resolve()
            out_root.mkdir(parents=True, exist_ok=True)
            spec, report = generate_spec(brief)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            brief_path, spec_path = out_root / f"brief-{stamp}.json", out_root / f"spec-{stamp}.json"
            _write_new(brief_path, brief)
            _write_new(spec_path, spec)
            run_dir = generate_benchmark(spec_path, out_root)
            manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
            if args.sheets_lsp:
                def q(x: str) -> str:
                    return '"' + x.replace("\\", "/").replace('"', "") + '"'
                rows = [f"({q(n)} {q(str(run_dir / (n + '.dxf')))} {manifest['sheet_scales'][n]} "
                        + " ".join(f"{v:.3f}" for v in manifest["sheet_frames"][n]) + ")" for n in manifest["sheets"]]
                lsp = "(setq archai-run " + q(str(run_dir)) + ")" + chr(10) + "(setq archai-sheets (quote (" + chr(10) + "  " + (chr(10) + "  ").join(rows) + chr(10) + ")))" + chr(10)
                args.sheets_lsp.write_text(lsp, encoding="utf-8")
        except (BriefError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            print(f"archcad {args.command}: {exc}", file=sys.stderr)
            return 1
        print(f"Brief: {brief_path}")
        print(f"Plan: {spec_path}")
        print(f"Created new run: {run_dir}")
        print(f"{len(manifest['sheets'])} sheets")
        return 0
    if args.command in ("layout", "edit"):
        from archcad.layout import BriefError, generate_spec
        from archcad.parametric import EditError, apply_edits

        try:
            if args.command == "layout":
                spec, report = generate_spec(json.loads(args.brief.read_text(encoding="utf-8")))
            else:
                spec, report = apply_edits(json.loads(args.spec.read_text(encoding="utf-8")), args.edits)
            _write_new(args.out, spec)
            _write_new(args.out.with_suffix(".report.json"), report)
        except (BriefError, EditError, OSError, ValueError, KeyError) as exc:
            print(f"archcad {args.command}: {exc}", file=sys.stderr)
            return 1
        if args.command == "layout":
            levels = spec.get("levels") or [spec]
            print(f"Plan {report['footprint_mm'][0]:.0f} x {report['footprint_mm'][1]:.0f} mm, {len(levels)} level(s), "
                  f"{sum(len(lv['rooms']) for lv in levels)} rooms, {sum(len(lv['openings']) for lv in levels)} openings "
                  f"(ordering {report['ordering']}); warnings: {report['warnings'] or 'none'}")
        else:
            print(f"Edited {', '.join(report['changed_rooms']) or 'nothing'}; moved openings: {', '.join(report['moved_openings']) or 'none'}")
        print(f"Wrote {args.out}")
        return 0
    if args.command == "export-ifc":
        from archcad.ifc_export import IfcUnavailable, export_ifc, validate_ifc

        run_dir = args.run.resolve(strict=True)
        manifest_path = run_dir / "manifest.json"
        if not manifest_path.is_file():
            print("archcad: export-ifc needs a generated run folder with manifest.json", file=sys.stderr)
            return 2
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        ifc_path, report_path = run_dir / "model.ifc", run_dir / "ifc-validation.json"
        if ifc_path.exists() or report_path.exists():
            print(f"archcad: refusing to overwrite {ifc_path.name} or {report_path.name}", file=sys.stderr)
            return 2
        try:
            built = export_ifc(spec, ifc_path)
            report = validate_ifc(ifc_path, spec)
        except IfcUnavailable as exc:
            print(f"IFC skipped: {exc}")
            return 3
        report = {"validation_level": "ifcopenshell-reopen-schema-relations-geometry", "exported": built, **report}
        _atomic_json_write(report_path, report)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest.setdefault("outputs", []).append(
            {"path": ifc_path.name, "kind": "ifc4", "size_bytes": ifc_path.stat().st_size, "sha256": _hash(ifc_path)})
        manifest["validation"]["checks"].append({
            "name": "ifc4-export", "passed": report["passed"], "level": report["validation_level"],
            "detail": f"{report['counts']}; geometry tessellated for {report['geometry_ok']} elements; wall volume {report['wall_volume_m3']} m3"})
        _atomic_json_write(manifest_path, manifest)
        print(f"IFC4 {'passed' if report['passed'] else 'FAILED'}: {report['counts']}")
        for problem in report["problems"]:
            print(f"  {problem}")
        return 0 if report["passed"] else 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
