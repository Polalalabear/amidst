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
DEFAULT_DECK = "amidst-q1q5"
# Set by select_deck(); the default deck keeps its original output names.
DECK_DIR = SLIDES_DIR / "slides" / DEFAULT_DECK
ASSETS_DIR = DECK_DIR / "assets"
PRINT_HTML = SLIDES_DIR / "slides_print.html"
PRINT_PDF = SLIDES_DIR / "amidst_q1q5_slides.pdf"
MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def select_deck(name: str) -> None:
    """Point the module at slides/<name>/; the default deck keeps slides_print.html and amidst_q1q5_slides.pdf."""
    global DECK_DIR, ASSETS_DIR, PRINT_HTML, PRINT_PDF
    if name == DEFAULT_DECK:
        return
    DECK_DIR = SLIDES_DIR / "slides" / name
    if not (DECK_DIR / "content.json").exists():
        raise SystemExit(f"UNKNOWN_DECK:{name}")
    ASSETS_DIR = DECK_DIR / "assets"
    slug = name.replace("-", "_")
    PRINT_HTML = SLIDES_DIR / f"slides_print_{slug}.html"
    PRINT_PDF = SLIDES_DIR / f"{slug}_slides.pdf"


def load_content() -> dict[str, Any]:
    return json.loads((DECK_DIR / "content.json").read_text(encoding="utf-8"))


def figure_names(content: dict[str, Any]) -> list[str]:
    return [page["figure"] for page in content["pages"] if page.get("figure")]


def sync_assets(content: dict[str, Any], target: Path | None = None) -> None:
    dest = target if target is not None else ASSETS_DIR
    dest.mkdir(parents=True, exist_ok=True)
    for name in figure_names(content):
        shutil.copyfile(FIGURES_DIR / name, dest / name)
    # Workbench screenshots are written once into the default deck's assets/ (report/poster/build_screenshots.py);
    # other decks reuse them.
    default_assets = SLIDES_DIR / "slides" / DEFAULT_DECK / "assets"
    if dest != default_assets:
        for page in content["pages"]:
            shot = page.get("screenshot")
            if shot and not (dest / shot).exists() and (default_assets / shot).exists():
                shutil.copyfile(default_assets / shot, dest / shot)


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
    callout = f'<div class="am-callout">{escape(page["callout"])}</div>' if page.get("callout") else ""
    if layout == "cover":
        return f'<div class="am-question">{escape(page["question"])}</div>'
    if layout == "divider":
        sub = f'<div class="am-question">{escape(page["question"])}</div>' if page.get("question") else ""
        return sub
    if layout == "cards":
        cards = "".join(
            f'<div class="am-card am-tone-{c["tone"]}"><h3>{escape(c["heading"])}</h3>'
            + (_list(c["body"]) if isinstance(c["body"], list) else f'<p>{escape(c["body"])}</p>')
            + "</div>"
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
        return f'<div class="am-grid">{stats}</div>{callout}'
    if layout in ("scene", "screenshot"):
        kind = "am-scene" if layout == "scene" else "am-shot"
        caption = f'<div class="am-caption">{escape(page["caption"])}</div>' if page.get("caption") else ""
        return f'<div class="{kind}">{_image(page["screenshot"], page)}{caption}{_list(page["bullets"])}</div>'
    if layout == "steps":
        steps = "".join(
            f'<div class="am-step"><div class="am-step-number">{escape(s.get("label", str(number)))}</div><h3>{escape(s["heading"])}</h3>'
            f'<p>{escape(s["body"])}</p></div>'
            for number, s in enumerate(page["steps"], start=1)
        )
        return f'<div class="am-steps">{steps}</div>{callout}'
    if layout == "matrix":
        head = "".join(f"<th>{escape(c)}</th>" for c in page["columns"])
        plain = len(page["rows"][0]) == 3
        rows = "".join(
            f'<tr><th>{escape(r[0])}</th><td>{escape(r[1])}</td>'
            + (f'<td>{escape(r[2])}</td>' if plain else f'<td><span class="am-tag am-tone-{escape(r[3])}">{escape(r[2])}</span></td>')
            + "</tr>"
            for r in page["rows"]
        )
        return f'<table class="am-matrix{" am-plain" if plain else ""}"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>'
    if layout == "result":
        findings = "".join(f"<li>{escape(f)}</li>" for f in page["findings"])
        stats = "".join(
            f'<div class="am-mini am-tone-{s["tone"]}"><div class="am-mini-value">{escape(s["value"])}</div>'
            f'<div class="am-mini-label">{escape(s["label"])}</div><div class="am-mini-detail">{escape(s["detail"])}</div></div>'
            for s in page["stats"]
        )
        return (f'<div class="am-result"><div class="am-headline">{escape(page["headline"])}</div>'
                f'<ul class="am-findings">{findings}</ul><div class="am-data-title">實際數據</div>'
                f'<div class="am-minis">{stats}</div></div>')
    if layout == "qa":
        items = "".join(
            f'<div class="am-qa am-tone-{i["tone"]}"><div class="am-q">{escape(i["q"])}</div><div class="am-a">{escape(i["a"])}</div></div>'
            for i in page["items"]
        )
        return f'<div class="am-qas">{items}</div>'
    if layout == "video":
        slot = (
            f'<div class="am-video-slot"><div class="am-play">▶</div><div class="am-video-name">{escape(page["video_label"])}</div>'
            f'<div class="am-video-hint">{escape(page["video_hint"])}</div></div>'
        )
        fields = "".join(
            f'<div class="am-field"><div class="am-field-key">{escape(k)}</div><div class="am-field-value">{escape(v)}</div></div>'
            for k, v in page["fields"]
        )
        return f'<div class="am-video">{slot}<div class="am-fields">{fields}</div></div>'
    if layout == "narrative":
        paragraphs = "".join(f"<p>{_emphasised(text)}</p>" for text in page["paragraphs"])
        return f'<div class="am-narrative">{paragraphs}</div>'
    raise ValueError(f"UNKNOWN_LAYOUT:{layout}")


def render_html(content: dict[str, Any]) -> str:
    pages = content["pages"]
    main_total = sum(1 for p in pages if not p.get("appendix"))
    sections = []
    main_idx = 0
    app_idx = 0
    for page in pages:
        if page.get("appendix"):
            app_idx += 1
            page_label = f"附錄 A{app_idx}"
        else:
            main_idx += 1
            page_label = f"{main_idx} / {main_total}"
        cover = page["layout"] in ("cover", "divider")
        sections.append(
            f'<section class="am-page{" am-cover" if cover else ""}">\n'
            f'<div class="am-kicker">{escape(page["kicker"])}</div>\n'
            f'<h1 class="am-title">{escape(page["title"])}</h1>\n'
            + (f'<div class="am-subtitle">{escape(page["subtitle"])}</div>\n' if page.get("subtitle") else "")
            + f'<div class="am-body">{render_body(page)}</div>\n'
            + (f'<div class="am-meta">{escape(page["meta"])}</div>\n' if page.get("meta") else "")
            + f'<div class="am-foot"><span>{escape(content["footer"])}</span><span>{page_label}</span></div>\n'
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
    parser.add_argument("--deck", default=DEFAULT_DECK, help="slides/<deck>/ to render (default: %(default)s)")
    parser.add_argument("--pdf", action="store_true", help="also export the PDF with headless Chrome")
    args = parser.parse_args(argv)
    if args.deck == "amidst-oral":
        parser.error("For oral v18.1 use oral/editor.html and oral/print.html. See docs/operations/ORAL_PRESENTATION.md.")
    select_deck(args.deck)
    content = load_content()
    sync_assets(content)
    PRINT_HTML.write_text(render_html(content), encoding="utf-8", newline="\n")
    print(f"wrote {PRINT_HTML.name} ({len(content['pages'])} slides)")
    if args.pdf:
        export_pdf(PRINT_HTML, PRINT_PDF)
        print(f"wrote {PRINT_PDF.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
