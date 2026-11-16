"""Materials library: ONE list for rooms and furniture (colour-based; textures arrive in Phase 7).
The furniture finishes module owns it; this module serves it to the panel and the room tools."""

from .furniture.finishes import FINISHES

LIBRARY = list(FINISHES.values())
BY_ID = FINISHES


def list_materials():
    return {"materials": LIBRARY}


def audit():
    """AI10: what a renderer needs from every finish, and what is missing. Returns {finishes, gaps, summary}:
    base colour, roughness, metallic, transparency for glass, an emitter flag for light sources, and for textured
    finishes the real-world tile size, the maps (colour, normal, roughness), grain direction and the source / licence."""
    rows, gaps = [], []
    for fid, m in sorted(BY_ID.items()):
        tex = m.get("texture")
        row = {"id": fid, "category": m.get("category"), "colour": m.get("color"), "roughness": m.get("roughness"),
               "metallic": m.get("metallic"), "alpha": m.get("alpha"),
               "emitter": "Emitter" in m.get("name", ""), "textured": bool(tex)}
        if tex:
            maps = sorted((tex.get("maps") or {}).keys())
            row.update(tile_mm=tex.get("tile_mm"), grain=tex.get("grain"), maps=maps, source=tex.get("source"), license=tex.get("license"),
                       available=tex.get("available"))
            if tex.get("available") and not any(k.startswith("nor") for k in maps):
                gaps.append(f"{fid}: no normal map")
            if not tex.get("license"):
                gaps.append(f"{fid}: texture without a licence record")
        if m.get("roughness") is None or m.get("metallic") is None:
            gaps.append(f"{fid}: no PBR roughness / metallic")
        if m.get("category") == "Glass" and (m.get("metallic") or 0) < 0.9 and not (m.get("alpha") or 1) < 1:  # a mirror (metallic glass) is opaque
            gaps.append(f"{fid}: glass without transparency")
        if not (isinstance(m.get("color"), list) and len(m["color"]) == 3):
            gaps.append(f"{fid}: no base colour")
        rows.append(row)
    return {"finishes": rows, "gaps": gaps,
            "summary": {"finishes": len(rows), "textured": sum(r["textured"] for r in rows), "gaps": len(gaps),
                        "note": "displacement and reflectivity / IOR are left to the renderer's defaults (not stored)"}}
