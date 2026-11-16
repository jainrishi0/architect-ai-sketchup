# Windows environment audit

Read-only discovery performed 2026-11-07. No applications, drawings, support paths, or registries were changed.

| Component | Evidence | Status |
|---|---|---|
| AutoCAD | `C:\Program Files\Autodesk\AutoCAD 2025`; installed product `AutoCAD 2025 - English`, build `25.0.58.0`; `acad.exe` and `accoreconsole.exe` present | Installed. AutoCAD 2026 not found. |
| AutoCAD Architecture | AEC binaries including `AecArchBase.dbx`, `AecBase.dbx`, electrical/HVAC/plumbing DBX modules are present. Installed product list has no separate Architecture toolset entry. | Toolset availability unconfirmed; binaries alone do not prove the full vertical is installed. |
| YQArch | `C:\yqarch\YQArch\sys` contains `yqarch.vlx`, `yqarch.dll`, CUIX and DWG libraries; setup metadata reports YQArch 2.22; local docs identify YQArch 6.7.4c (2023-07-24), support through AutoCAD 2024. | Preserved. AutoCAD 2025 automatically loaded YQArch startup/LISP files while opening the synthetic floor-plan DXF; no YQArch command was tested and functional compatibility remains unverified. |
| Blender | `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe`, file version 5.2 | Blender 5.2.3 LTS installed; Bonsai/IfcOpenShell not yet confirmed. |
| Python | Python 3.12.10 | Installed. |
| Node/npm | Node v26.13.0, npm 11.20.0 | Installed. |
| Git | Git 2.56.0.windows.4 | Installed. |
| Workspace | `C:\Users\RISHI JAIN\Documents\Codex` was not a Git repository and contained only dated Codex folders. | New project created under this root; no existing project was touched. |

## Compatibility cautions

- YQArch's local support guide lists AutoCAD only through 2024; test only in a copied profile/drawing and never alter the existing install while compatibility is unknown.
- U-C4N's published live checks were on AutoCAD 2026, not specifically 2025.
- Bonsai skills repo tested Blender 5.1/Bonsai 0.8.5; Blender 5.2.3 meets its stated Blender floor but requires an actual Bonsai smoke test.
- Registry enumeration for the YQArch load entry was denied by the environment; no YQArch files were found in Autodesk's standard ApplicationPlugins folders. File presence in `C:\yqarch` is confirmed by the independent audit.

## Update 2026-11-09 (read-only)

| Component | Evidence | Status |
|---|---|---|
| Autodesk | `C:\Program Files\Autodesk`: AutoCAD 2023, AutoCAD 2025 (`acad.exe` / `accoreconsole.exe` 25.0.58), 3ds Max 2023 and 2026, Civil 3D 2023 Object Enabler, Personal Accelerator for Revit | No Revit application found, only the accelerator. |
| AutoCAD plug-in bundles | `C:\ProgramData\Autodesk\ApplicationPlugins`: 3ds Max bundles and AcPerfMon only; `%APPDATA%`: Save to Web and Mobile | YQArch is not a bundle; it loads from `C:\yqarch` through startup LISP. |
| YQArch | `C:\yqarch\YQArch\sys`, 46.9 MB: `yqarch.vlx` (2.18 MB), `yqarch.dll`, `gyqarch.dll` (GstarCAD build), CUIX/MNU menus, 261 DWG blocks, 220 slides, 23 hatch patterns, 4 user profiles (`user1`, `user2`, `userCCD`, `userHBA`), help `yqhelp.chm` | **477 commands in 22 categories** inventoried from `shortcut_6.7.4c.yqs`. See [`cad-mastery/yqarch`](cad-mastery/yqarch/README.md). None was run. |
| Python libraries (system) | shapely and numpy present; ezdxf, matplotlib and pytest absent | The core stays standard-library-only. |
| SketchUp, Blender | `C:\Program Files\SketchUp`, `C:\Program Files\Blender Foundation` | Used by sibling projects. |
