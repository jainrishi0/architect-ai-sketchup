# Quality assurance boundaries

The `archcad.validation` module performs conservative run-directory checks:

- verifies that each manifest output path stays inside its run directory;
- checks output presence, recorded byte size, and SHA-256;
- compares manifest `kind` values with the required benchmark deliverable IDs;
- inspects the recorded validation status for contradictions.

These checks establish inventory integrity and deliverable bookkeeping only. The separate `archcad.dxf` parser checks the emitted ASCII DXF R12 subset and reports `independent-structural-parse`; it does not render or reopen a drawing in AutoCAD, validate DWG/IFC, assess code compliance, or establish construction readiness. A DXF passing this structural parser is not an AutoCAD application reopen.

The current benchmark lists expected deliverables in `benchmark/two-bedroom-apartment/apartment.json`. An exporter should record one output per deliverable kind where feasible, include validation evidence in the manifest, and use `partial` until application-level reopen and semantic checks pass. Only actual checks should be recorded; do not promote a run to `passed` because output files were written.

Run the standard suite from the repository root:

```powershell
$env:PYTHONPATH = 'src'
python -m unittest discover -s tests -v
```

Or run the full DXF MVP flow in PowerShell with `.\run.ps1` (tests, generation, independent parse of all 17 DXFs). AutoCAD GUI/Core Console are not invoked by the launcher.
