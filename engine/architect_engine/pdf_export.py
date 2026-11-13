"""Roadmap: the drawing sheets (plan, ceiling plan, elevations, section, interior boards) as one multi-page PDF.

    export(sheets, out_pdf) -> {"pdf": path, "pages": n}
        sheets: [svg text, ...], one A3 landscape page each, in order.

No new dependency: the sheets go into one HTML page with a page break between them, and the installed Chrome or Edge
prints it headless (`--print-to-pdf`) with its own temporary profile, so the owner's browser is never touched.
"""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

BROWSERS = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]


class ExportError(Exception):
    pass


def _browser():
    for b in BROWSERS + [shutil.which("chrome") or "", shutil.which("msedge") or ""]:
        if b and os.path.exists(b):
            return b
    raise ExportError("no Chrome or Edge found to print the PDF")


def export(sheets, out_pdf, timeout=120):
    if not sheets:
        raise ExportError("no sheets to export")
    out = Path(out_pdf).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    pages = "".join(f'<div class="sheet">{re.sub(r"<\\?xml[^>]*>", "", s)}</div>' for s in sheets)
    html = ("<!doctype html><html><head><meta charset='utf-8'><style>"
            "@page { size: A3 landscape; margin: 8mm; } html, body { margin: 0; background: #fff; }"
            ".sheet { width: 100%; height: 100vh; page-break-after: always; display: flex; align-items: center; justify-content: center; }"
            ".sheet:last-child { page-break-after: auto; } .sheet svg { max-width: 100%; max-height: 100%; width: auto; height: auto; }"
            f"</style></head><body>{pages}</body></html>")
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "sheets.html"
        page.write_text(html, encoding="utf-8")
        cmd = [_browser(), "--headless=new", "--disable-gpu", "--no-first-run", "--no-pdf-header-footer",
               f"--user-data-dir={Path(tmp) / 'profile'}", f"--print-to-pdf={out}", page.as_uri()]
        try:
            subprocess.run(cmd, capture_output=True, timeout=timeout, check=False)
        except subprocess.TimeoutExpired as e:
            raise ExportError(f"the browser did not finish printing in {timeout} s") from e
    if not out.exists() or out.read_bytes()[:5] != b"%PDF-":
        raise ExportError("the browser wrote no PDF")
    data = out.read_bytes()
    n = len(re.findall(rb"/Type\s*/Page[^s]", data))
    return {"pdf": str(out), "pages": n}
