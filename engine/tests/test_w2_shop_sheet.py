"""W2 shop sheet: wardrobe 1800 and 2400 headless -> sheet, QC passes, part rows == schedule.py rows, DXF reads back."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ezdxf  # noqa: E402

from architect_engine.furniture import catalog, shop_sheet as SS  # noqa: E402

OUT = "A:/SKETCHUP/ArchitectAI_exports/shop_sheets"


def check(width):
    res = catalog.generate("wardrobe", {"width": width})
    r = SS.shop_sheet(SS.from_generated(res), OUT)
    assert r["qc"]["pass"], r["qc"]
    assert r["qc"]["cadkit"]["issues"] == [] and not r["qc"]["view_overlaps"] and not r["qc"]["out_of_border"]
    assert r["png"] and os.path.getsize(r["png"]) > 50000 and r["pdf"], r
    got = [(x["part"], x["material"], x["thickness_mm"], x["length_mm"], x["width_mm"], x["qty"]) for x in r["rows"]]
    want = [(x["part"], x["material"], x["thickness_mm"], x["length_mm"], x["width_mm"], x["qty"]) for x in res["schedule"]["cutting_list"]]
    assert got == want, (got, want)
    doc = ezdxf.readfile(r["dxf"])
    assert len(doc.modelspace()) > 500 and "A-SECT-HIDN" in doc.layers
    texts = " ".join(e.dxf.text for e in doc.modelspace() if e.dxftype() == "TEXT")
    for word in ("FRONT ELEVATION", "SECTION A-A", "CARCASS EXPLODED", "SECTION B-B", "JOINT AND BACK PANEL", "FITTING NOTES", "PART SCHEDULE", "HARDWARE SCHEDULE", "SH-01"):
        assert word in texts, word
    print(width, r["sheet"], f"1:{r['scale']}", r["png"])
    return r


def check_input_shape():
    """the dict Ruby sends: boxes in mm, no tree, no cut_list"""
    data = {"piece": {"name": "Shelf", "template": "bookcase", "material": "Oak", "W": 800, "D": 300, "H": 900},
            "parts": [{"name": "Side L", "kind": "side", "board": "Oak 18", "t": 18, "len": 900, "wid": 300, "band": "L1", "grain": "L", "box": [[0, 0, 0], [18, 300, 900]]},
                      {"name": "Side R", "kind": "side", "board": "Oak 18", "t": 18, "len": 900, "wid": 300, "band": "L1", "grain": "L", "box": [[782, 0, 0], [800, 300, 900]]},
                      {"name": "Top", "kind": "top", "board": "Oak 18", "t": 18, "len": 764, "wid": 300, "band": "L1", "grain": "L", "box": [[18, 0, 882], [782, 300, 900]]},
                      {"name": "Bottom", "kind": "bottom", "board": "Oak 18", "t": 18, "len": 764, "wid": 300, "band": "L1", "grain": "L", "box": [[18, 0, 0], [782, 300, 18]]},
                      {"name": "Shelf", "kind": "shelf_adj", "board": "Oak 18", "t": 18, "len": 764, "wid": 280, "band": "L1", "grain": "L", "box": [[18, 10, 440], [782, 290, 458]]}],
            "hardware": [{"item": "Shelf pin", "qty": 4}]}
    r = SS.shop_sheet(json.loads(json.dumps(data)), OUT, name="test_bookcase")
    assert r["qc"]["pass"], r["qc"]
    assert [x["qty"] for x in r["rows"]] == [1, 1, 1, 1, 1] or sum(x["qty"] for x in r["rows"]) == 5
    print("bookcase", r["sheet"], r["png"])


def check_frame_doors():
    """shaker / glass leaves are assembled from their frame parts: 4 leaves, cups found, hinge notes written."""
    from architect_engine.furniture import catalog
    for ds in ("shaker", "glass"):
        d = SS.from_generated(catalog.generate("wardrobe", {"width": 1800, "door_style": ds}))
        _pc, parts, _hw, fits = SS._norm(json.loads(json.dumps(d)))
        leaves = SS._doors(parts)
        assert len(leaves) == 4 and all(abs(p.hi[0] - p.lo[0] - 447) < 2 for p in leaves), [(p.name, p.hi[0] - p.lo[0]) for p in leaves]
        assert any(f.type == "cup_hinge" for f in fits)


if __name__ == "__main__":
    check_frame_doors()
    for w in (1800, 2400):
        check(w)
    check_input_shape()
    print("ok")
