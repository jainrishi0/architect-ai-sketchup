# Windows compatibility discovery

`archcad.windows.discover_windows_environment()` performs read-only path discovery for AutoCAD 2025/2026, Blender and the current Python executable. It checks standard Program Files locations and Blender on `PATH`. It does not inspect the registry, start any executable, change PATH, or modify application settings/files.

AutoCAD Architecture is intentionally reported only as *binary evidence*: AEC DBX modules such as `AecArchBase.dbx` can be present without confirming that the Architecture toolset is installed, licensed, or usable. YQArch is audited separately by `archcad.adapters.yqarch`; finding files does not prove compatibility or that they are loaded.

Pass `program_files`, `path_env`, and `python_executable` to make discovery deterministic in tests or nonstandard deployments. Paths with spaces are handled using `pathlib`. Missing applications return an explicit `ToolCheck(found=False)`; they are not installed automatically.

The host audit for this project found AutoCAD 2025 and Blender 5.2.3 under Program Files, with Python 3.12.10. It did not find AutoCAD 2026. Architecture toolset availability and YQArch compatibility with AutoCAD 2025 remain unconfirmed. See [environment audit](environment-audit.md).
