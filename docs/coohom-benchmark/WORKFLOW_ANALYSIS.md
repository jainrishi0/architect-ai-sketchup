# Workflow analysis: what the benchmark implies for ARCHITECT AI

1. **Structured plan first.** Coohom imports a plan as walls, holes and room seed points, then derives the rooms. ARCHITECT AI derives walls from a hatch union and rooms from the closed loops. A documented plan JSON (I1) would let PDFs, images and hand edits feed the same builder.
2. **Drawings are a typed set.** One request can produce many drawing types. ARCHITECT AI should define the same kind of catalogue: wall plan, layout, RCP, ceiling dimensions, lighting, switch / power, elevations, cabinet and wardrobe drawings. Each type is produced from model geometry by the drawing engine (DR1, DR2, M1).
3. **BOM is split into furniture and finishes, and kept in sync.** Our BOQ needs the finishes half: areas per finish per room (B1). Rows must stay traceable to object ids.
4. **Asynchronous jobs with queue feedback.** We already have engine jobs with progress and cancel; the long drawing and render tasks should use them.
