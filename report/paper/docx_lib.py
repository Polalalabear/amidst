"""Small python-docx helpers for the thesis layout (fonts, styles, sections, fields, captions, tables)."""
from __future__ import annotations

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

EA_FONT = "標楷體"
LATIN_FONT = "Times New Roman"
TEXT_WIDTH_CM = 21.0 - 2 * 3.17


def set_fonts(rpr_owner, size=None, bold=None):
    """Set eastAsia + ascii/hAnsi/cs fonts on a style or run (removes theme fonts)."""
    el = rpr_owner.element if hasattr(rpr_owner, "element") else rpr_owner._element
    rpr = el.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for att in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(att)) is not None:
            del rfonts.attrib[qn(att)]
    rfonts.set(qn("w:ascii"), LATIN_FONT)
    rfonts.set(qn("w:hAnsi"), LATIN_FONT)
    rfonts.set(qn("w:cs"), LATIN_FONT)
    rfonts.set(qn("w:eastAsia"), EA_FONT)
    font = rpr_owner.font
    if size is not None:
        font.size = Pt(size)
    if bold is not None:
        font.bold = bold


def new_document() -> Document:
    doc = Document()
    st = doc.styles
    normal = st["Normal"]
    set_fonts(normal, 12)
    pf = normal.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.line_spacing_rule = WD_LINE_SPACING.AT_LEAST
    pf.line_spacing = Pt(16)
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.first_line_indent = Pt(24)
    # East-Asian language tag so Word applies the CJK font to Chinese text.
    rpr = normal.element.get_or_add_rPr()
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "en-US")
    lang.set(qn("w:eastAsia"), "zh-TW")
    rpr.append(lang)

    specs = {"Heading 1": (16, WD_ALIGN_PARAGRAPH.CENTER, 12, 12),
             "Heading 2": (14, WD_ALIGN_PARAGRAPH.LEFT, 12, 6),
             "Heading 3": (12, WD_ALIGN_PARAGRAPH.LEFT, 12, 6)}
    for name, (size, align, before, after) in specs.items():
        s = st[name]
        set_fonts(s, size, True)
        s.font.italic = False
        s.font.color.rgb = None
        s.font.color.theme_color = None
        color = s.element.rPr.find(qn("w:color"))
        if color is not None:
            s.element.rPr.remove(color)
        f = s.paragraph_format
        f.alignment = align
        f.space_before = Pt(before)
        f.space_after = Pt(after)
        f.keep_with_next = True
        f.first_line_indent = Pt(0)
        if name == "Heading 1":
            f.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        else:
            f.line_spacing_rule = WD_LINE_SPACING.AT_LEAST
            f.line_spacing = Pt(16)

    s = st.add_style("前置標題", WD_STYLE_TYPE.PARAGRAPH)
    s.base_style = normal
    set_fonts(s, 16, True)
    f = s.paragraph_format
    f.alignment = WD_ALIGN_PARAGRAPH.CENTER
    f.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    f.space_before = f.space_after = Pt(12)
    f.first_line_indent = Pt(0)
    f.keep_with_next = True

    for name, align in (("圖名", WD_ALIGN_PARAGRAPH.CENTER), ("表名", WD_ALIGN_PARAGRAPH.LEFT)):
        s = st.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        s.base_style = normal
        set_fonts(s, 12)
        s.paragraph_format.alignment = align
        s.paragraph_format.first_line_indent = Pt(0)
        s.paragraph_format.space_before = Pt(6)
        s.paragraph_format.space_after = Pt(6)
        s.paragraph_format.keep_with_next = name == "表名"
    for name, size, align in (("表格內文", 10.5, WD_ALIGN_PARAGRAPH.LEFT), ("參考文獻", 12, WD_ALIGN_PARAGRAPH.LEFT),
                              ("置中", 12, WD_ALIGN_PARAGRAPH.CENTER), ("公式", 12, WD_ALIGN_PARAGRAPH.LEFT)):
        s = st.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        s.base_style = normal
        set_fonts(s, size)
        s.paragraph_format.alignment = align
        s.paragraph_format.first_line_indent = Pt(0)
        if name == "表格內文":
            s.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        if name == "參考文獻":
            s.paragraph_format.left_indent = Cm(0.9)
            s.paragraph_format.first_line_indent = Cm(-0.9)
            s.paragraph_format.space_after = Pt(4)
    for i in (1, 2, 3):
        try:
            s = st[f"TOC {i}"]
        except KeyError:
            s = st.add_style(f"TOC {i}", WD_STYLE_TYPE.PARAGRAPH)
            s.base_style = normal
        set_fonts(s, 12)
        s.paragraph_format.first_line_indent = Pt(0)
        s.paragraph_format.left_indent = Pt(12 * (i - 1))

    sec = doc.sections[0]
    page_setup(sec)
    settings = doc.settings.element
    upd = OxmlElement("w:updateFields")
    upd.set(qn("w:val"), "true")
    settings.append(upd)
    return doc


def page_setup(sec):
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.top_margin = sec.bottom_margin = Cm(2.54)
    sec.left_margin = sec.right_margin = Cm(3.17)
    sec.header_distance = Cm(1.5)
    sec.footer_distance = Cm(1.75)


def add_field(paragraph, instr: str, placeholder: str = ""):
    def fld(kind):
        r = paragraph.add_run()
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), kind)
        if kind == "begin":
            el.set(qn("w:dirty"), "true")
        r._r.append(el)
        return r
    fld("begin")
    r = paragraph.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    r._r.append(it)
    fld("separate")
    paragraph.add_run(placeholder)
    fld("end")


def page_number_format(sec, fmt: str, start: int | None):
    sect = sec._sectPr
    pg = sect.find(qn("w:pgNumType"))
    if pg is None:
        pg = OxmlElement("w:pgNumType")
        sect.append(pg)
    pg.set(qn("w:fmt"), fmt)
    if start is not None:
        pg.set(qn("w:start"), str(start))
    elif pg.get(qn("w:start")) is not None:
        del pg.attrib[qn("w:start")]


def new_section(doc, *, header_text: str | None, page_fmt: str | None, start: int | None, footer=True):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    page_setup(sec)
    sec.header.is_linked_to_previous = False
    hp = sec.header.paragraphs[0]
    for r in list(hp.runs):
        r._r.getparent().remove(r._r)
    hp.style = doc.styles["置中"]
    if header_text:
        run = hp.add_run(header_text)
        set_fonts(run, 10)
        bottom_border(hp)
    sec.footer.is_linked_to_previous = False
    fp = sec.footer.paragraphs[0]
    for r in list(fp.runs):
        r._r.getparent().remove(r._r)
    fp.style = doc.styles["置中"]
    if footer:
        add_field(fp, "PAGE", "1")
    if page_fmt:
        page_number_format(sec, page_fmt, start)
    else:
        # add_section copies the previous sectPr; keep the format but continue the numbering.
        pg = sec._sectPr.find(qn("w:pgNumType"))
        if pg is not None and pg.get(qn("w:start")) is not None:
            del pg.attrib[qn("w:start")]
    return sec


def bottom_border(p):
    ppr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    for k, v in (("w:val", "single"), ("w:sz", "4"), ("w:space", "1"), ("w:color", "000000")):
        b.set(qn(k), v)
    bdr.append(b)
    ppr.append(bdr)


def para(doc, text="", style=None, *, bold=None, size=None, align=None, indent=True, highlight=False,
         space_before=None, space_after=None):
    p = doc.add_paragraph(style=style)
    if align is not None:
        p.paragraph_format.alignment = align
    if not indent:
        p.paragraph_format.first_line_indent = Pt(0)
    if space_before is not None:
        p.paragraph_format.space_before = Pt(space_before)
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    if text:
        add_rich(p, text, bold=bold, size=size, highlight=highlight)
    return p


def add_rich(p, text: str, *, bold=None, size=None, highlight=False):
    """Add text; segments wrapped in ** are bold, segments wrapped in 【待填…】 are highlighted."""
    import re
    parts = re.split(r"(\*\*[^*]+\*\*|【待填[^】]*】)", text)
    for part in parts:
        if not part:
            continue
        b, hl, t = bold, highlight, part
        if part.startswith("**") and part.endswith("**"):
            b, t = True, part[2:-2]
        if part.startswith("【待填"):
            b, hl = True, True
        r = p.add_run(t)
        set_fonts(r, size, b)
        if hl:
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return p


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def equation(doc, expr: str, number: int):
    p = doc.add_paragraph(style="公式")
    ts = p.paragraph_format.tab_stops
    ts.add_tab_stop(Cm(TEXT_WIDTH_CM / 2), WD_TAB_ALIGNMENT.CENTER)
    ts.add_tab_stop(Cm(TEXT_WIDTH_CM), WD_TAB_ALIGNMENT.RIGHT)
    r = p.add_run(f"\t{expr}\t({number})")
    set_fonts(r, 12)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    return p


def repeat_header(row):
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trpr.append(el)


def cant_split(row):
    trpr = row._tr.get_or_add_trPr()
    trpr.append(OxmlElement("w:cantSplit"))


def table(doc, header: list[str], rows: list[list], widths_cm: list[float] | None = None, size=10.5):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = doc.styles["Table Grid"]
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0]
    repeat_header(hdr)
    for i, h in enumerate(header):
        c = hdr.cells[i]
        c.paragraphs[0].style = doc.styles["表格內文"]
        add_rich(c.paragraphs[0], str(h), bold=True, size=size)
    for r in rows:
        cells = t.add_row()
        cant_split(cells)
        for i, v in enumerate(r):
            c = cells.cells[i]
            c.paragraphs[0].style = doc.styles["表格內文"]
            add_rich(c.paragraphs[0], "" if v is None else str(v), size=size)
    if widths_cm:
        for row in t.rows:
            for i, w in enumerate(widths_cm):
                row.cells[i].width = Cm(w)
    doc.add_paragraph(style="表格內文")
    return t
