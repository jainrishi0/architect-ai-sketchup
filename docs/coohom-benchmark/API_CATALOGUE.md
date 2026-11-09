# Coohom public API catalogue (documented groups, 2026-11-09)

Base URL (OpenAPI 3.1 `servers`): `https://www.coohom.com/api/saas/openapi`. Authentication: an API key scheme with `appkey`, `sign` and `timestamp` query parameters, plus `appuid` (the partner's user id) on the floor-plan import.

| Group | Documented operations |
|-------|-----------------------|
| Basic | Single Sign On, Redirect |
| Coohom Open API | project list, information, copy, deletion, renaming |
| Floor Plan | Import Floor Plan To Coohom (`/floorplan/import/for/partner`) |
| Bill of Material | BOM initialization (gives a listing id), state, synchronization, furniture detail, finishes detail, total detail |
| Rendering | rendering list, deletion |
| Product | brands, favourites, tags, replaceable materials, search, currency, price; update or delete products; categories |
| Construction Drawings | generate (`/design/{designId}/cd`, asynchronous) and obtain (same path, gives the resource links) |
| 3D Model Viewer (KooViewer) | quick start, requirements, API, modelling requirements, SDK-iframe access, openAPI, demo |
| Data Services | data statistics, dashboard data |
| Easy Design | information, JS SDK (iframe communication) |
| Advanced | assign role to user |
| Enterprise Floor Plan Library | search / add / delete / edit floor plans, closure time |
| Coohom Drawing Process | Alibaba Cloud STS key, create drawing tasks asynchronously, get drawing task status |
