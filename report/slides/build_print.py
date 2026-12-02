#!/usr/bin/env python3
"""Render the deck's content.json into slides_print.html (and optionally the PDF).

The open-slide deck (slides/amidst-q1q5/index.tsx) reads the same content.json and assets/deck.css,
so the two renderings share every sentence and style. Figures are copied from report/figures/ into
the slide's assets/ folder first; edit them there only through report/figures/build_figures.py.
Workbench screenshots (assets/shot_*.jpg) are written by report/poster/build_screenshots.py.

    python3 report/slides/build_print.py          # sync figures, write slides_print.html
    python3 report/slides/build_print.py --pdf    # also export the PDF with headless Chrome
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path
from typing import Any

SLIDES_DIR = Path(__file__).resolve().parent
FIGURES_DIR = SLIDES_DIR.parent / "figures"
DECK_DIR = SLIDES_DIR / "slides" / "amidst-q1q5"
ASSETS_DIR = DECK_DIR / "assets"
PRINT_HTML = SLIDES_DIR / "slides_print.html"
PRINT_PDF = SLIDES_DIR / "amidst_q1q5_slides.pdf"
MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def load_content() -> dict[str, Any]:
    return json.loads((DECK_DIR / "content.json").read_text(encoding="utf-8"))


def figure_names(content: dict[str, Any]) -> list[str]:
    return [page["figure"] for page in content["pages"] if page.get("figure")]


def sync_assets(content: dict[str, Any], assets_dir: Path = ASSETS_DIR) -> None:
    assets_dir.mkdir(parents=True, exist_ok=True)
    for name in figure_names(content):
        shutil.copyfile(FIGURES_DIR / name, assets_dir / name)


def _image(name: str, page: dict[str, Any]) -> str:
    return f'<img src="slides/{DECK_DIR.name}/assets/{escape(name)}" alt="{escape(page.get("alt", ""))}">'


def _figure(page: dict[str, Any]) -> str:
    return _image(page["figure"], page)


def _list(items: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{escape(item)}</li>" for item in items) + "</ul>"


def _emphasised(text: str) -> str:
    """``**text**`` marks the key points of a narrative paragraph."""
    parts = text.split("**")
    return "".join(f"<strong>{escape(part)}</strong>" if index % 2 else escape(part) for index, part in enumerate(parts))


def render_body(page: dict[str, Any]) -> str:
    layout = page["layout"]
    callout = f'<div class="am-callout">{escape(page.get("callout", ""))}</div>'
    if layout == "cover":
        return f'<div class="am-question">{escape(page["question"])}</div>'
    if layout == "cards":
        cards = "".join(
            f'<div class="am-card am-tone-{c["tone"]}"><h3>{escape(c["heading"])}</h3><p>{escape(c["body"])}</p></div>'
            for c in page["cards"]
        )
        return f'<div class="am-cards">{cards}</div>{callout}'
    if layout == "figure":
        caption = f'<div class="am-caption">{escape(page["caption"])}</div>' if page.get("caption") else ""
        kind = "am-figure am-captioned" if caption else "am-figure"
        return f'<div class="{kind}">{_figure(page)}{caption}</div>'
    if layout == "design":
        return f'<div class="am-design">{_figure(page)}{_list(page["bullets"])}</div>'
    if layout == "table":
        rows = "".join(f"<tr><th>{escape(name)}</th><td>{escape(meaning)}</td></tr>" for name, meaning in page["rows"])
        return f'<table class="am-table"><tbody>{rows}</tbody></table>{callout}'
    if layout == "stats":
        stats = "".join(
            f'<div class="am-stat am-tone-{s["tone"]}"><div class="am-value">{escape(s["value"])}</div>'
            f'<div class="am-label">{escape(s["label"])}</div><div class="am-detail">{escape(s["detail"])}</div></div>'
            for s in page["stats"]
        )
        return f'<div class="am-grid">{stats}</div>'
    if layout in ("scene", "screenshot"):
        kind = "am-scene" if layout == "scene" else "am-shot"
        caption = f'<div class="am-caption">{escape(page["caption"])}</div>' if page.get("caption") else ""
        return f'<div class="{kind}">{_image(page["screenshot"], page)}{caption}{_list(page["bullets"])}</div>'
    if layout == "steps":
        steps = "".join(
            f'<div class="am-step"><div class="am-step-number">{number}</div><h3>{escape(s["heading"])}</h3>'
            f'<p>{escape(s["body"])}</p></div>'
            for number, s in enumerate(page["steps"], start=1)
        )
        return f'<div class="am-steps">{steps}</div>{callout}'
    if layout == "narrative":
        paragraphs = "".join(f"<p>{_emphasised(text)}</p>" for text in page["paragraphs"])
        return f'<div class="am-narrative">{paragraphs}</div>'
    raise ValueError(f"UNKNOWN_LAYOUT:{layout}")


def render_html(content: dict[str, Any]) -> str:
    total = len(content["pages"])
    sections = []
    for number, page in enumerate(content["pages"], start=1):
        cover = page["layout"] == "cover"
        sections.append(
            f'<section class="am-page{" am-cover" if cover else ""}">\n'
            f'<div class="am-kicker">{escape(page["kicker"])}</div>\n'
            f'<h1 class="am-title">{escape(page["title"])}</h1>\n'
            + (f'<div class="am-subtitle">{escape(page["subtitle"])}</div>\n' if cover else "")
            + f'<div class="am-body">{render_body(page)}</div>\n'
            + (f'<div class="am-meta">{escape(page["meta"])}</div>\n' if cover else "")
            + f'<div class="am-foot"><span>{escape(content["footer"])}</span><span>{number} / {total}</span></div>\n'
            "</section>"
        )
    return (
        "<!doctype html>\n"
        "<!-- Generated by report/slides/build_print.py from content.json. Do not edit by hand. -->\n"
        '<html lang="zh-Hant">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{escape(content['title'])}</title>\n"
        f'<link rel="stylesheet" href="slides/{DECK_DIR.name}/assets/deck.css">\n'
        "<style>\n@page { size: 1920px 1080px; margin: 0; }\n"
        "html, body { margin: 0; padding: 0; -webkit-print-color-adjust: exact; print-color-adjust: exact; }\n"
        ".am-page { break-after: page; }\n</style>\n</head>\n<body>\n" + "\n".join(sections) + "\n</body>\n</html>\n"
    )


def find_chrome() -> str:
    for candidate in (os.environ.get("CHROME"), MAC_CHROME, shutil.which("google-chrome"), shutil.which("chromium"),
                      shutil.which("chrome")):
        if candidate and Path(candidate).exists():
            return candidate
    raise FileNotFoundError("Chrome not found; set the CHROME environment variable to the browser executable.")


def export_pdf(source: Path, target: Path) -> None:
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run(
            [find_chrome(), "--headless=new", "--disable-gpu", f"--user-data-dir={profile}", "--allow-file-access-from-files",
             "--no-pdf-header-footer", "--virtual-time-budget=5000", f"--print-to-pdf={target}", source.as_uri()],
            check=True, capture_output=True, timeout=180,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pdf", action="store_true", help="also export the PDF with headless Chrome")
    mode.add_argument("--sync-assets-only", action="store_true", help="sync SVGs for open-slide")
    args = parser.parse_args(argv)
    content = load_content()
    sync_assets(content, ASSETS_DIR)
    if args.sync_assets_only:
        return 0
    PRINT_HTML.write_text(render_html(content), encoding="utf-8", newline="\n")
    print(f"wrote {PRINT_HTML.name} ({len(content['pages'])} slides)")
    if args.pdf:
        export_pdf(PRINT_HTML, PRINT_PDF)
        print(f"wrote {PRINT_PDF.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
