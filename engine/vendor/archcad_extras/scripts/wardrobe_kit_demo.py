"""Write the wardrobe drawing kit (DXF + SVG + PNG) to outputs/wardrobe-kit/<preset>/.

usage: python scripts/wardrobe_kit_demo.py [width_mm] [preset ...] [--no-png]"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from archcad import drawing as D  # noqa: E402
from archcad.dxf import validate_dxf  # noqa: E402
from archcad.wardrobe_kit import wardrobe_sheets  # noqa: E402

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def main(argv: list[str]) -> None:
    png = "--no-png" not in argv
    args = [a for a in argv if not a.startswith("--")]
    width = float(args[0]) if args and args[0].replace(".", "").isdigit() else 2700.0
    presets = [a for a in args if not a.replace(".", "").isdigit()] or ["symmetrical", "dresser"]
    for preset in presets:
        out = ROOT / "outputs" / "wardrobe-kit" / f"{width:.0f}-{preset}"
        out.mkdir(parents=True, exist_ok=True)
        for sh in wardrobe_sheets(width, preset=preset):
            d, v, p = out / f"{sh.name}.dxf", out / f"{sh.name}.svg", out / f"{sh.name}.png"
            D.save_dxf(sh, d)
            D.save_svg(sh, v)
            rep = validate_dxf(d)
            print(f"{preset}/{sh.name}: 1:{sh.scale} {rep.entity_count} entities, {len(rep.layers)} layers")
            if png and Path(EDGE).exists():
                subprocess.run([EDGE, "--headless", "--disable-gpu", "--window-size=2400,1700", f"--screenshot={p}", v.resolve().as_uri()],
                               check=False, capture_output=True, timeout=120)


if __name__ == "__main__":
    main(sys.argv[1:])
