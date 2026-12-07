#!/usr/bin/env python3
"""Render a deck's content.json into an editable PowerPoint file (for Canva, Keynote, PowerPoint).

Same text source and colours as build_print.py; every sentence is a real text box, cards and tables are
native shapes, so the file can be edited after import. Figures and workbench screenshots are pictures
(PNG from report/figures/ and JPEG from the default deck's assets). Speaker notes are written to the notes, and every slide has a fade transition.

    python3 report/slides/build_pptx.py --deck amidst-q1q5      # -> amidst_q1q5_slides.pptx

Needs python-pptx (pip install python-pptx); not part of the repository's runtime requirements.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

SLIDES_DIR = Path(__file__).resolve().parent
FIGURES_DIR = SLIDES_DIR.parent / "figures"
DEFAULT_DECK = "amidst-q1q5"
PX = 6350  # 1 canvas px (1920x1080 canvas) in EMU: the slide is 13.333 in = 1920 px
FONT = "Noto Sans TC"

INK, INK2, MUTED, LINE, NAVY = "0B0B0B", "33322F", "62615C", "D6D5CE", "10213F"
RULE, GROUND, WHITE, CALLOUT = "2A78D6", "F7F6F2", "FFFFFF", "EAF2FC"
TONES = {"rule": "2A78D6", "api": "EB6834", "laya": "1BAF7A", "qwen": "EDA100"}


def rgb(hex_: str) -> RGBColor:
    return RGBColor.from_string(hex_)


def px(value: float) -> Emu:
    return Emu(int(value * PX))


def width_units(text: str) -> float:
    """Rough text width in em: CJK and full-width punctuation are 1 em, other characters about 0.55 em."""
    return sum(1.0 if ord(c) > 0x2E80 else 0.55 for c in text)


def line_count(text: str, box_width: float, font_px: float) -> int:
    per_line = max(1.0, box_width / font_px)
    lines = 0
    for paragraph in text.split("\n"):
        used, count = 0.0, 1
        for char in paragraph:
            w = 1.0 if ord(char) > 0x2E80 else 0.55
            if used + w > per_line:
                count, used = count + 1, 0.0
            used += w
        lines += count
    return lines


class Canvas:
    def __init__(self, slide: Any, content: dict[str, Any], number: int, total: int, dark: bool = False):
        self.slide, self.content, self.dark = slide, content, dark
        bg = slide.background.fill
        bg.solid()
        bg.fore_color.rgb = rgb(NAVY if dark else GROUND)

    def text(self, x: float, y: float, w: float, h: float, text: str, size: float, color: str = INK, bold: bool = False,
             align: Any = PP_ALIGN.LEFT, anchor: Any = MSO_ANCHOR.TOP, line: float = 1.3, runs: list[tuple[str, bool]] | None = None):
        box = self.slide.shapes.add_textbox(px(x), px(y), px(w), px(h))
        frame = box.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = anchor
        para = frame.paragraphs[0]
        para.alignment = align
        para.line_spacing = line
        for piece, piece_bold in runs or [(text, bold)]:
            run = para.add_run()
            run.text = piece
            style(run, size, color, piece_bold)
        return box

    def rect(self, x: float, y: float, w: float, h: float, fill: str, line: str | None = None, radius: float = 0,
             shape: Any = None):
        kind = shape or (MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE)
        s = self.slide.shapes.add_shape(kind, px(x), px(y), px(w), px(h))
        if radius and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
            s.adjustments[0] = min(0.5, radius / min(w, h))
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
        if line:
            s.line.color.rgb = rgb(line)
            s.line.width = Pt(0.75)
        else:
            s.line.fill.background()
        s.shadow.inherit = False
        return s

    def bullets(self, x: float, y: float, w: float, items: list[str], size: float, color: str, dot: str, gap: float = 14,
                line: float = 1.55) -> float:
        """Draws a dot and a text box per item; returns the y after the last item."""
        for item in items:
            lines = line_count(item, w - 36, size)
            h = lines * size * line
            self.rect(x + 4, y + size * 0.52, 13, 13, dot, shape=MSO_SHAPE.OVAL)
            self.text(x + 36, y, w - 36, h, item, size, color, line=line)
            y += h + gap
        return y - gap


def style(run: Any, size_px: float, color: str, bold: bool) -> None:
    run.font.size = Pt(size_px * 0.5)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)
    run.font.name = FONT
    r_pr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        element = r_pr.find(qn(tag))
        if element is None:
            element = r_pr.makeelement(qn(tag), {})
            r_pr.append(element)
        element.set("typeface", FONT)


def chrome(c: Canvas, page: dict[str, Any], number: int, total: int, cover: bool) -> None:
    c.text(80, 56, 1700, 36, page["kicker"], 26, RULE, True)
    c.text(80, 90, 1760, 110 if cover else 72, page["title"], 80 if cover else 54, NAVY, True, line=1.1)
    c.rect(80, 1001, 1760, 1.5, LINE)
    c.text(80, 1013, 1200, 28, c.content["footer"], 19, MUTED)
    c.text(1500, 1013, 340, 28, f"{number} / {total}", 19, MUTED, align=PP_ALIGN.RIGHT)


def callout(c: Canvas, text: str, y: float, size: float = 33) -> float:
    h = line_count(text, 1700, size) * size * 1.5 + 44
    c.rect(80, y, 1760, h, CALLOUT, radius=12)
    c.text(110, y + 22, 1700, h - 44, text, size, INK, line=1.5)
    return h


def center_y(content_h: float, top: float = 165, bottom: float = 1001) -> float:
    return top + max(0.0, (bottom - top - content_h) / 2)


def render_cover(c: Canvas, page: dict[str, Any]) -> None:
    c.text(80, 205, 1700, 60, page["subtitle"], 36, INK2)
    c.rect(80, 450, 8, 160, RULE)
    c.text(118, 450, 1500, 160, page["question"], 44, INK, True, line=1.5)
    c.text(80, 905, 1760, 40, page["meta"], 28, MUTED)


def render_cards(c: Canvas, page: dict[str, Any]) -> None:
    cards, gap = page["cards"], 32
    w = (1760 - gap * (len(cards) - 1)) / len(cards)
    heights = []
    for card in cards:
        body = card["body"]
        items = body if isinstance(body, list) else [body]
        size = 32 if isinstance(body, list) else 34
        inner = sum(line_count(i, w - 72 - (36 if isinstance(body, list) else 0), size) * size * (1.55 if isinstance(body, list) else 1.7) + 14
                    for i in items)
        heights.append(inner + 34 + 42 * 1.2 + 22 + 40)
    h = max(420, max(heights))
    call_h = (line_count(page["callout"], 1700, 33) * 33 * 1.5 + 44 + 36) if page.get("callout") else 0
    y = center_y(h + call_h)
    for i, card in enumerate(cards):
        x = 80 + i * (w + gap)
        tone = TONES[card["tone"]]
        c.rect(x, y, w, h, WHITE, LINE, radius=16)
        c.rect(x + 16, y, w - 32, 10, tone)
        c.text(x + 36, y + 34, w - 72, 56, card["heading"], 42, INK, True)
        body = card["body"]
        if isinstance(body, list):
            c.bullets(x + 36, y + 34 + 42 * 1.2 + 22, w - 72, body, 32, INK2, tone)
        else:
            c.text(x + 36, y + 34 + 42 * 1.2 + 22, w - 72, h - 120, body, 34, INK2, line=1.7)
    if page.get("callout"):
        callout(c, page["callout"], y + h + 36)


def render_steps(c: Canvas, page: dict[str, Any]) -> None:
    steps, gap = page["steps"], 22
    w = (1760 - gap * (len(steps) - 1)) / len(steps)
    h = 420
    call_h = (line_count(page["callout"], 1700, 33) * 33 * 1.5 + 44 + 36) if page.get("callout") else 0
    y = center_y(h + call_h)
    for i, step in enumerate(steps):
        x = 80 + i * (w + gap)
        c.rect(x, y, w, h, WHITE, LINE, radius=16)
        c.rect(x + 16, y, w - 32, 10, RULE)
        circle = c.rect(x + 26, y + 34, 72, 72, RULE, shape=MSO_SHAPE.OVAL)
        frame = circle.text_frame
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        para = frame.paragraphs[0]
        para.alignment = PP_ALIGN.CENTER
        run = para.add_run()
        run.text = step.get("label", str(i + 1))
        style(run, 36, WHITE, True)
        c.text(x + 26, y + 130, w - 52, 56, step["heading"], 40, INK, True)
        c.text(x + 26, y + 200, w - 52, h - 220, step["body"], 31, INK2, line=1.65)
    if page.get("callout"):
        callout(c, page["callout"], y + h + 36)


def add_picture(c: Canvas, path: Path, x: float, y: float, max_w: float, max_h: float, center: bool = True, border: bool = True):
    from PIL import Image

    with Image.open(path) as image:
        iw, ih = image.size
    scale = min(max_w / iw, max_h / ih)
    w, h = iw * scale, ih * scale
    left = x + (max_w - w) / 2 if center else x
    if border:
        c.rect(left - 14, y - 10, w + 28, h + 20, WHITE, LINE, radius=14)
    pic = c.slide.shapes.add_picture(str(path), px(left), px(y), px(w), px(h))
    return left, w, h


def render_figure(c: Canvas, page: dict[str, Any], deck: Path) -> None:
    caption = page.get("caption")
    max_h = 640 if caption else 760
    name = Path(page["figure"]).with_suffix(".png").name
    h_total = max_h + (70 if caption else 0)
    y = center_y(h_total) + 10
    left, w, h = add_picture(c, FIGURES_DIR / name, 80, y, 1760, max_h)
    if caption:
        c.text(80, y + h + 28, 1760, 70, caption, 22, MUTED, align=PP_ALIGN.CENTER)


def render_screenshot(c: Canvas, page: dict[str, Any], deck: Path) -> None:
    shot = deck / "assets" / page["screenshot"]
    if not shot.exists():
        shot = SLIDES_DIR / "slides" / DEFAULT_DECK / "assets" / page["screenshot"]
    y = center_y(790)
    left, w, h = add_picture(c, shot, 80, y, 1210, 790, center=False, border=False)
    c.bullets(80 + w + 40, y + 20, 1840 - (80 + w + 40), page["bullets"], 31, INK2, RULE, gap=30, line=1.65)


def render_stats(c: Canvas, page: dict[str, Any]) -> None:
    stats, gap = page["stats"], 24
    w, h = (1760 - gap) / 2, 232
    call_h = (line_count(page["callout"], 1700, 32) * 32 * 1.5 + 44 + 26) if page.get("callout") else 0
    y = center_y(h * 2 + gap + call_h)
    for i, stat in enumerate(stats):
        x, yy = 80 + (i % 2) * (w + gap), y + (i // 2) * (h + gap)
        tone = TONES[stat["tone"]]
        c.rect(x, yy, w, h, WHITE, LINE, radius=16)
        c.rect(x, yy + 8, 12, h - 16, tone)
        c.text(x + 36, yy + 16, w - 60, 80, stat["value"], 62, NAVY, True, line=1.1)
        c.text(x + 36, yy + 96, w - 60, 40, stat["label"], 28, INK, True, line=1.25)
        c.text(x + 36, yy + 140, w - 60, 90, stat["detail"], 26, INK2, line=1.4)
    if page.get("callout"):
        callout(c, page["callout"], y + h * 2 + gap + 26, 32)


def render_matrix(c: Canvas, page: dict[str, Any]) -> None:
    rows, cols = page["rows"], page["columns"]
    plain = len(rows[0]) == 3
    widths = [340, 700, 720] if plain else [360, 1070, 330]
    row_h, head_h = (170 if plain else 112), 66
    y = center_y(head_h + row_h * len(rows))
    shape = c.slide.shapes.add_table(len(rows) + 1, len(cols), px(80), px(y), px(sum(widths)), px(head_h + row_h * len(rows)))
    table = shape.table
    tbl_pr = shape._element.graphic.graphicData.tbl.tblPr
    tbl_pr.set("firstRow", "0")
    tbl_pr.set("bandRow", "0")
    for i, width in enumerate(widths):
        table.columns[i].width = px(width)
    table.rows[0].height = px(head_h)
    for r in range(1, len(rows) + 1):
        table.rows[r].height = px(row_h)

    def fill_cell(cell: Any, text: str, size: float, color: str, bold: bool, bg: str, align: Any = PP_ALIGN.LEFT):
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(bg)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = cell.margin_right = px(24)
        frame = cell.text_frame
        frame.word_wrap = True
        para = frame.paragraphs[0]
        para.alignment = align
        run = para.add_run()
        run.text = text
        style(run, size, color, bold)

    for i, name in enumerate(cols):
        fill_cell(table.cell(0, i), name, 26, WHITE, True, NAVY, PP_ALIGN.CENTER if (i == 2 and not plain) else PP_ALIGN.LEFT)
    for r, row in enumerate(rows, start=1):
        fill_cell(table.cell(r, 0), row[0], 32 if plain else 29, NAVY, True, WHITE)
        fill_cell(table.cell(r, 1), row[1], 30 if plain else 27, INK2, False, WHITE)
        if plain:
            fill_cell(table.cell(r, 2), row[2], 30, INK2, False, WHITE)
        else:
            fill_cell(table.cell(r, 2), row[2], 25, WHITE, True, TONES[row[3]], PP_ALIGN.CENTER)


def render_video(c: Canvas, page: dict[str, Any]) -> None:
    y = center_y(585)
    slot = c.rect(80, y, 1040, 585, "0E1626", "4A6AA0", radius=16)
    slot.line.dash_style = 4  # dash
    slot.line.width = Pt(2)
    c.rect(520, y + 150, 150, 150, RULE, shape=MSO_SHAPE.OVAL)
    c.rect(570, y + 190, 60, 70, WHITE, shape=MSO_SHAPE.ISOSCELES_TRIANGLE).rotation = 90
    c.text(80, y + 340, 1040, 50, page["video_label"], 34, "CFE0F8", align=PP_ALIGN.CENTER)
    c.text(80, y + 400, 1040, 40, page["video_hint"], 24, "8FA6CC", align=PP_ALIGN.CENTER)
    fy = y - 10
    for key, value in page["fields"]:
        h = 22 * 1.3 + 4 + line_count(value, 580, 29) * 29 * 1.4 + 32
        c.rect(1164, fy, 676, h, WHITE, LINE, radius=12)
        c.rect(1164, fy + 6, 10, h - 12, RULE)
        c.text(1198, fy + 16, 620, 30, key, 23, MUTED)
        c.text(1198, fy + 16 + 22 * 1.3 + 4, 620, h - 50, value, 29, INK, line=1.4)
        fy += h + 18


def render_result(c: Canvas, page: dict[str, Any]) -> None:
    head_h = line_count(page["headline"], 1700, 48) * 48 * 1.4
    find_h = sum(line_count(f, 1700, 31) * 31 * 1.5 + 12 for f in page["findings"])
    stats = page["stats"]
    gap, w = 16, (1760 - 16 * 3) / 4
    mini_h = 232
    total = head_h + 26 + find_h + 26 + 40 + mini_h
    y = center_y(total)
    c.rect(80, y, 10, head_h, RULE)
    c.text(116, y, 1720, head_h, page["headline"], 48, NAVY, True, line=1.4)
    y += head_h + 26
    for f in page["findings"]:
        h = line_count(f, 1700, 31) * 31 * 1.5
        c.rect(86, y + 31 * 0.5, 14, 14, RULE, shape=MSO_SHAPE.OVAL)
        c.text(116, y, 1720, h, f, 31, INK, line=1.5)
        y += h + 12
    y += 26
    c.rect(80, y, 1760, 1.5, LINE)
    c.text(80, y + 12, 400, 30, "實際數據", 22, MUTED, True)
    y += 50
    for i, stat in enumerate(stats):
        x = 80 + i * (w + gap)
        tone = TONES[stat["tone"]]
        c.rect(x, y, w, mini_h, WHITE, LINE, radius=12)
        c.rect(x + 12, y, w - 24, 6, tone)
        c.text(x + 18, y + 16, w - 36, 44, stat["value"], 36, NAVY, True, line=1.1)
        c.text(x + 18, y + 64, w - 36, 60, stat["label"], 21, INK, True, line=1.3)
        c.text(x + 18, y + 128, w - 36, 100, stat["detail"], 20, INK2, line=1.4)


def render_qa(c: Canvas, page: dict[str, Any]) -> None:
    items, gap = page["items"], 20
    heights = [max(line_count(i["q"], 520, 36) * 36 * 1.4, line_count(i["a"], 1000, 31) * 31 * 1.55) + 44 for i in items]
    y = center_y(sum(heights) + gap * (len(items) - 1))
    for item, h in zip(items, heights):
        tone = TONES[item["tone"]]
        c.rect(80, y, 1760, h, WHITE, LINE, radius=14)
        c.rect(80, y + 8, 12, h - 16, tone)
        c.text(128, y, 520, h, item["q"], 36, NAVY, True, anchor=MSO_ANCHOR.MIDDLE, line=1.4)
        c.text(690, y, 1110, h, item["a"], 31, INK2, anchor=MSO_ANCHOR.MIDDLE, line=1.55)
        y += h + gap


def render_table(c: Canvas, page: dict[str, Any]) -> None:
    raise SystemExit("UNSUPPORTED_LAYOUT:table (not used by the oral deck)")


def add_transition(slide: Any) -> None:
    """Fade between slides (the open-slide deck uses a short fade-up; PowerPoint and Keynote keep this tag)."""
    from lxml import etree

    ns = "http://schemas.openxmlformats.org/presentationml/2006/main"
    element = etree.fromstring(f'<p:transition xmlns:p="{ns}" spd="med"><p:fade/></p:transition>')
    root = slide._element
    anchor = root.find(qn("p:clrMapOvr"))
    if anchor is None:
        anchor = root.find(qn("p:cSld"))
    anchor.addnext(element)


def build(deck: str) -> Path:
    deck_dir = SLIDES_DIR / "slides" / deck
    content = json.loads((deck_dir / "content.json").read_text(encoding="utf-8"))
    prs = Presentation()
    prs.slide_width, prs.slide_height = px(1920), px(1080)
    blank = prs.slide_layouts[6]
    pages = content["pages"]
    for number, page in enumerate(pages, start=1):
        slide = prs.slides.add_slide(blank)
        layout = page["layout"]
        cover = layout == "cover"
        c = Canvas(slide, content, number, len(pages))
        chrome(c, page, number, len(pages), cover)
        if cover:
            render_cover(c, page)
        elif layout == "cards":
            render_cards(c, page)
        elif layout == "steps":
            render_steps(c, page)
        elif layout == "figure":
            render_figure(c, page, deck_dir)
        elif layout == "screenshot":
            render_screenshot(c, page, deck_dir)
        elif layout == "stats":
            render_stats(c, page)
        elif layout == "matrix":
            render_matrix(c, page)
        elif layout == "video":
            render_video(c, page)
        elif layout == "result":
            render_result(c, page)
        elif layout == "qa":
            render_qa(c, page)
        else:
            render_table(c, page)
        slide.notes_slide.notes_text_frame.text = page["notes"]
        add_transition(slide)
    out = SLIDES_DIR / f"{deck.replace('-', '_')}_slides.pptx"
    prs.save(out)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--deck", default="amidst-q1q5")
    args = parser.parse_args(argv)
    if args.deck == "amidst-oral":
        parser.error("For oral v18.2 use oral/editor.html and oral/print.html. See docs/operations/ORAL_PRESENTATION.md.")
    print(f"wrote {build(args.deck).name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
