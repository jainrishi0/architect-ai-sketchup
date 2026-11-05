"""Materials library: ONE list for rooms and furniture (colour-based; textures arrive in Phase 7).
The furniture finishes module owns it; this module serves it to the panel and the room tools."""

from .furniture.finishes import FINISHES

LIBRARY = list(FINISHES.values())
BY_ID = FINISHES


def list_materials():
    return {"materials": LIBRARY}
