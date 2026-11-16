"""Write the HALO TIERS set (8 sheets: DXF + SVG + PNG) to outputs/ceiling-16x15/."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from archcad import drawing as D  # noqa: E402
from archcad.ceiling_design import halo_tiers_sheets  # noqa: E402
from archcad.dxf import validate_dxf  # noqa: E402

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def main(png: bool = True) -> None:
    out = ROOT / "outputs" / "ceiling-16x15"
    out.mkdir(parents=True, exist_ok=True)
    for sh in halo_tiers_sheets():
        d, v, p = out / f"{sh.name}.dxf", out / f"{sh.name}.svg", out / f"{sh.name}.png"
        D.save_dxf(sh, d)
        D.save_svg(sh, v)
        rep = validate_dxf(d)
        print(f"{sh.name}: 1:{sh.scale} {rep.entity_count} entities, {len(rep.layers)} layers")
        if png and Path(EDGE).exists():
            subprocess.run([EDGE, "--headless", "--disable-gpu", "--window-size=2400,1700", f"--screenshot={p}", v.resolve().as_uri()],
                           check=False, capture_output=True, timeout=120)


if __name__ == "__main__":
    main("--no-png" not in sys.argv)
