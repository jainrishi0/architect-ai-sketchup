# YQArch adapter: discovery only

The audited machine has YQArch files under `C:\yqarch\YQArch\sys` (`yqarch.vlx`, `yqarch.dll`, CUIX and drawing libraries). Local metadata identifies YQArch 2.22 and local documentation identifies 6.7.4c (2023-07-24), so those version strings may describe different artifacts. The guide documents support through AutoCAD 2024. The user has AutoCAD 2025. When the synthetic floor-plan DXF was opened in the existing AutoCAD session, AutoCAD automatically loaded YQArch startup/LISP files. No YQArch command was exercised; functional compatibility remains unverified.

This adapter performs read-only marker discovery and reports advisory documentation hints. It **never loads the VLX/DLL, changes AutoCAD profiles or support paths, invokes AutoCAD, or writes to the existing YQArch tree**. Execution is deliberately disabled pending isolated compatibility validation on a copied profile and synthetic drawing.

```python
from archcad.adapters.yqarch import health_report
print(health_report(autocad_year=2025))
```

Pass `search_roots=[...]` to limit discovery to known directories. Search uses known filenames and reads only text-like documentation/configuration files. It does not access the Windows registry. A report of `outside-documented-range` means the requested year exceeds the latest year mentioned in readable local docs; it is not proof of failure. `documented-support-only` is not proof that the installed binary works.

The proprietary `xstaar/autocad-mcp` bridge is not included: it is license-gated, requests external authorization/activation, and has not been approved. This module does not copy its code or provide an activation workflow.
