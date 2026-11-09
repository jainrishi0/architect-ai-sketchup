# openPlan3D

**Identity:** `laanlabs/openPlan3D` (MIT, 281 stars, SvelteKit + Three.js, pushed 2026-10-23). `github.com/OpenPlan3D` does not exist, and the other search results are forks: `jorgejtonon/openplan3d`, `Adasko1912/plandom`, `Fox9zr/mila-planogram`.

**Data model** (`src/lib/models/types.ts`):

| Object | Fields |
|--------|--------|
| **Wall** | `start`, `end`, `thickness`, `height` (optional `startHeight` / `endHeight`), `curvePoint` (quadratic), interior / exterior colour and texture |
| **Room** | `walls[]` (wall ids), `area`, `roomType`, `floorTexture`, `floorOpening` |
| **Door** | `wallId`, `position` (0-1 along the wall), `width`, `height`, `type` (`single`, `double`, `sliding`, `french`, `pocket`, `bifold`, `opening`, `garage`), `swingDirection`, `flipSide` |
| **Window** | `wallId`, `position`, `width`, `height`, `sillHeight`, `type` (`standard`, `fixed`, `casement`, `sliding`, `bay`) |
| **Floor** | `level`, `elevation` (cm), `slabThickness`, plus walls, rooms, doors, windows, furniture, stairs, columns, measurements, annotations |

**Room detection** (`src/lib/utils/roomDetection.ts`): it splits walls at T-junctions and intersections, builds a planar edge graph, and finds the closed faces. Function names: `splitWallsAtJunctions`, `detectRooms`, `resolveRooms`, `shoelace`, `polygonFromEdges`.

**Exports:**
- `dxf-writer` dependency: DXF of the plan, furniture and symbols;
- `jspdf`: PDF;
- `three-gpu-pathtracer`: path-traced preview;
- an import for Apple RoomPlan (LiDAR).

**Opportunity:**
- Its JSON plan format (documented in `docs/skills/openplan3d-plan-authoring/SKILL.md`) is a candidate interchange format for I1, beside the Coohom-style schema.
- Openings positioned relative to their wall (`wallId` + `position`) are more robust to edits than absolute quads. Our openings are absolute quads today.
- Reusing code requires keeping the MIT notice.
