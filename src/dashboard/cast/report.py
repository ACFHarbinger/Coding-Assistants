"""Build the standalone HTML explorer: one file, data and scripts inline, nothing fetched at view time."""
from __future__ import annotations

import json
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"


def render(result: dict) -> str:
    html = (ASSETS / "report.html").read_text(encoding="utf-8")
    data = json.dumps(result, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    parts = {"/*CSS*/": (ASSETS / "report.css").read_text(encoding="utf-8"),
             "/*JS*/": "\n".join((ASSETS / name).read_text(encoding="utf-8") for name in ("charts.js", "explore.js", "app.js")),
             "/*DATA*/": data}
    for mark, text in parts.items():
        html = html.replace(mark, text)
    return html
