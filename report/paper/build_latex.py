#!/usr/bin/env python3
"""Build the LaTeX version of the written report (and its PDF) from the same content as the .docx.

    python report/paper/build_latex.py          # writes report/paper/latex/amidst_q1q5_report.tex
    python report/paper/build_latex.py --pdf    # also compiles it with latexmk -xelatex and copies the PDF next to it

The text, tables, figures, numbering and number sources come from build_paper.py: this script runs the same
content functions (build_paper.BODY) with a LaTeX writer in place of python-docx, so the two versions cannot
drift apart. Figures are referenced from report/paper/figures/ by relative path (no second copy).
Compiling needs XeLaTeX with ctex/xeCJK and the macOS fonts Songti TC, Heiti TC and Times New Roman; TeX
auxiliary files go to a temporary directory, so only the .tex and the .pdf are written into the repository.
The fields the author fills in by hand (cover and acknowledgements) are macros at the top of the .tex file.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build_paper as B  # noqa: E402

LATEX_DIR = HERE / "latex"
TEX = LATEX_DIR / "amidst_q1q5_report.tex"
PDF = LATEX_DIR / "amidst_q1q5_report.pdf"

# build_paper.FIELDS key -> (macro name, default shown in the PDF)
MACROS = {
    "school": ("SchoolName", r"\FieldBlank 大學"),
    "department": ("DepartmentName", r"\FieldBlank 學系"),
    "advisor": ("AdvisorName", r"\FieldBlank"),
    "student": ("StudentName", r"\FieldBlank"),
    "student_id": ("StudentID", r"\FieldBlank"),
    "date": ("ReportDate", r"中華民國\FieldBlank[3em]年\FieldBlank[2em]月"),
    "ack1": ("AckNameOne", r"\FieldBlank[5em]"),
    "ack2": ("AckNameTwo", r"\FieldBlank[5em]"),
    "ack3": ("AckNameThree", r"\FieldBlank[5em]"),
}
assert set(MACROS) == set(B.FIELDS), "every hand-filled field needs a macro"

FIELD_OPEN, FIELD_CLOSE = "\ue000", "\ue001"
SPECIAL = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_\allowbreak{}",
           "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "/": r"/\allowbreak{}"}
# Symbols that the text fonts lack; typeset them from the math font instead.
MATH_GLYPHS = {"‖": r"\ensuremath{\|}", "∈": r"\ensuremath{\in}", "−": r"\ensuremath{-}", "≤": r"\ensuremath{\le}",
               "≥": r"\ensuremath{\ge}", "≈": r"\ensuremath{\approx}", "→": r"\ensuremath{\rightarrow}"}
TOKEN = re.compile(r"(\*\*[^*]+\*\*|" + FIELD_OPEN + r"\w+" + FIELD_CLOSE + r"|\b[0-9a-f]{20,}\b)")
XREF_FIG_TAB = re.compile(r"(圖|表) (\d+)\.(\d+)")
XREF_EQ = re.compile(r"Eq\. \((\d+)\)")


def esc_plain(text: str) -> str:
    out = "".join(SPECIAL.get(ch) or MATH_GLYPHS.get(ch) or ch for ch in text)
    out = XREF_FIG_TAB.sub(lambda m: f"{m[1]}~\\ref{{{'fig' if m[1] == '圖' else 'tab'}:{m[2]}.{m[3]}}}", out)
    return XREF_EQ.sub(lambda m: f"Eq.~(\\ref{{eq:{m[1]}}})", out)


def tex(text) -> str:
    """Escape report text for LaTeX: **bold**, hand-filled fields, long hashes, figure/table/equation references."""
    text = "" if text is None else str(text)
    parts = []
    for part in TOKEN.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            parts.append(r"\textbf{" + tex(part[2:-2]) + "}")
        elif part.startswith(FIELD_OPEN):
            parts.append("\\" + MACROS[part[1:-1]][0] + "{}")
        elif re.fullmatch(r"[0-9a-f]{20,}", part):
            parts.append(r"\seqsplit{" + part + "}")
        else:
            parts.append(esc_plain(part))
    return "".join(parts)


PREAMBLE = r"""%% 由 report/paper/build_latex.py 自動產生，請勿手改正文；內容與 amidst_q1q5_report.docx 同源。
%% 重編：cd report/paper/latex && latexmk -xelatex amidst_q1q5_report.tex
%%       （或在專案根目錄執行 python report/paper/build_latex.py --pdf）
\documentclass[12pt,a4paper,openany,fontset=none,zihao=-4]{ctexrep}

%% ===== 使用者自填欄位：把大括號裡的 \FieldBlank 換成實際內容（例如 \newcommand{\SchoolName}{國立○○大學}） =====
\newcommand{\FieldBlank}[1][8em]{\underline{\hspace{#1}}}
@@MACROS@@
%% ================================================================================================

\usepackage{fontspec}
\setmainfont{Times New Roman}[Ligatures=TeXOff]  % quotes and dashes print exactly as in the .docx
\setCJKmainfont{Songti TC}[BoldFont=* Bold]
\setCJKsansfont{Heiti TC}
\setCJKmonofont{Heiti TC}
\usepackage[a4paper,top=2.54cm,bottom=2.54cm,left=3.17cm,right=3.17cm,headheight=15pt,headsep=0.8cm,footskip=1.2cm]{geometry}
\usepackage{amsmath}
\usepackage{graphicx}
\usepackage{array}
\usepackage{longtable}
\usepackage{seqsplit}
\usepackage{enumitem}
\usepackage[section]{placeins}
\usepackage{fancyhdr}
\usepackage{caption}
\usepackage[titles]{tocloft}
\usepackage[hidelinks,bookmarksnumbered]{hyperref}
\hypersetup{pdftitle={@@TITLE@@：@@SUBTITLE@@},pdfauthor={}}

\setcounter{secnumdepth}{2}
\setcounter{tocdepth}{2}
\counterwithout{equation}{chapter}
\renewcommand{\theequation}{\arabic{equation}}
\setlength{\parskip}{0pt}
\setlength{\tabcolsep}{3pt}
\setlength{\LTcapwidth}{\textwidth}
\renewcommand{\arraystretch}{1.15}

\ctexset{
  contentsname={目錄}, listfigurename={圖目錄}, listtablename={表目錄},
  figurename={圖}, tablename={表}, bibname={參考文獻}, appendixname={附錄},
  chapter={name={第,章}, number={\chinese{chapter}}, aftername={　}, format={\centering\bfseries\fontsize{16}{24}\selectfont},
           beforeskip={0pt}, afterskip={18pt}, pagestyle={fancy}, tocline={\CTEXifname{\CTEXthechapter　}{}#2}},
  section={aftername={　}, format={\raggedright\bfseries\fontsize{14}{20}\selectfont}, beforeskip={12pt}, afterskip={6pt}},
  subsection={aftername={　}, format={\raggedright\bfseries\fontsize{12}{18}\selectfont}, beforeskip={12pt}, afterskip={6pt}},
}
\renewcommand{\cftchapnumwidth}{0pt}
\renewcommand{\cftsecnumwidth}{3em}
\renewcommand{\cftsubsecnumwidth}{3.6em}
\renewcommand{\cftfigpresnum}{圖 }
\renewcommand{\cfttabpresnum}{表 }
\renewcommand{\cftfignumwidth}{4.5em}
\renewcommand{\cfttabnumwidth}{4.8em}

\DeclareCaptionLabelSeparator{fullspace}{　}
\captionsetup{labelsep=fullspace, font=normalsize, skip=6pt}
\captionsetup[figure]{justification=centering}
\captionsetup[table]{justification=raggedright, singlelinecheck=false, position=top}

\renewcommand{\chaptermark}[1]{}
\pagestyle{fancy}
\fancyhf{}
\fancyfoot[C]{\thepage}
\renewcommand{\headrulewidth}{0pt}
\newcommand{\frontstyle}{\fancyhf{}\fancyfoot[C]{\thepage}\renewcommand{\headrulewidth}{0pt}}
\newcommand{\bodystyle}{\fancyhf{}\fancyhead[C]{\fontsize{10}{12}\selectfont\leftmark}\fancyfoot[C]{\thepage}\renewcommand{\headrulewidth}{0.4pt}}
\newlist{dotlist}{itemize}{1}
\setlist[dotlist]{label=\textbullet, leftmargin=24pt, labelwidth=12pt, labelsep=0pt, align=left, itemsep=0pt, topsep=0pt, parsep=0pt, partopsep=0pt}

\begin{document}
\begin{titlepage}
\centering\linespread{1}\selectfont
\vspace*{48pt}
{\fontsize{20}{30}\selectfont \SchoolName\par}
\vspace{3pt}
{\fontsize{32}{44}\selectfont \DepartmentName\par}
\vspace{3pt}
{\fontsize{32}{44}\selectfont 專題研究報告\par}
\vspace{48pt}
{\fontsize{24}{36}\selectfont\bfseries @@TITLE@@\par}
\vspace{6pt}
{\fontsize{18}{27}\selectfont @@SUBTITLE@@\par}
\vspace{72pt}
{\fontsize{22}{32}\selectfont 指導教授：\AdvisorName\par}
\vspace{12pt}
{\fontsize{22}{32}\selectfont 學生：\StudentName\par}
\vspace{6pt}
{\fontsize{22}{32}\selectfont 學號：\StudentID\par}
\vfill
{\fontsize{16}{24}\selectfont \ReportDate\par}
\end{titlepage}
"""


class LatexPaper(B.Paper):
    """Same content and numbering as build_paper.Paper; writes LaTeX lines instead of a python-docx document."""

    def new_output(self):
        self.out: list[str] = []
        self.labels: dict[str, str] = {}  # label -> number the .docx shows; checked against the .aux after compiling
        self.in_body = False
        return None

    def w(self, *lines: str):
        self.out.extend(lines)

    def label(self, kind: str, number: str, shown: str | None = None) -> str:
        key = f"{kind}:{number}"
        self.labels[key] = shown or number
        return rf"\label{{{key}}}"

    # ---------------------------------------------------------------- output hooks used by the content functions
    def blank(self, field: str) -> str:
        super().blank(field)
        return FIELD_OPEN + field + FIELD_CLOSE

    def front_section(self):
        self.w(r"\clearpage", r"\pagenumbering{roman}", r"\frontstyle")

    def front_h1(self, text: str):
        self.w("", rf"\chapter*{{{tex(text)}}}", r"\phantomsection", rf"\addcontentsline{{toc}}{{chapter}}{{{tex(text)}}}")

    def page_break(self):
        self.w(r"\clearpage")

    def toc_pages(self):
        self.w(r"\clearpage", r"\tableofcontents", r"\clearpage", r"\listoffigures", r"\clearpage", r"\listoftables")

    def h1(self, text: str, numbered=True, header=None):
        if numbered:
            self.chapter += 1
            self.sec2 = 0
            self.fig_n = self.tab_n = 0
            mark = header or f"第{B.CN_NUM[self.chapter - 1]}章　{text}"
        else:
            mark = header or text
        if not self.in_body:
            self.in_body = True
            self.w(r"\clearpage", r"\pagenumbering{arabic}", r"\bodystyle")
        if numbered:
            self.w("", rf"\chapter{{{tex(text)}}}{self.label('chap', str(self.chapter), B.CN_NUM[self.chapter - 1])}")
        else:
            self.w("", rf"\chapter*{{{tex(text)}}}", r"\phantomsection",
                   rf"\addcontentsline{{toc}}{{chapter}}{{{tex(text)}}}")
        self.w(rf"\markboth{{{tex(mark)}}}{{{tex(mark)}}}")

    def h2(self, text):
        self.sec2 += 1
        self.sec3 = 0
        self.w("", rf"\section{{{tex(text)}}}{self.label('sec', f'{self.chapter}.{self.sec2}')}")

    def h3(self, text):
        self.sec3 += 1
        self.w("", rf"\subsection{{{tex(text)}}}{self.label('sec', f'{self.chapter}.{self.sec2}.{self.sec3}')}")

    def plain_heading(self, text: str, level: int):
        cmd, toc = {2: ("section", "section"), 3: ("subsection", "subsection")}[level]
        self.w("", rf"\{cmd}*{{{tex(text)}}}", r"\phantomsection", rf"\addcontentsline{{toc}}{{{toc}}}{{{tex(text)}}}")

    def p(self, text: str, style=None, indent=True, **_kw):
        body = tex(text)
        if style == "參考文獻":
            self.w("", r"\noindent\hangindent=0.9cm\hangafter=1 " + body + r"\par\vspace{4pt}")
        elif not indent:
            self.w("", r"\noindent " + body + r"\par")
        else:
            self.w("", body + r"\par")

    def bullets(self, items: list[str]):
        self.w("", r"\begin{dotlist}")
        self.w(*(r"\item " + tex(it) for it in items))
        self.w(r"\end{dotlist}")

    def fig(self, key: str, caption: str, width_cm=14.5):
        self.fig_n += 1
        number = f"{self.chapter}.{self.fig_n}"
        rel = Path(os.path.relpath(self.figs[key], LATEX_DIR)).as_posix()
        self.w("", r"\begin{figure}[htbp]", r"\centering", rf"\includegraphics[width={width_cm}cm]{{{rel}}}",
               rf"\caption{{{tex(caption)}}}{self.label('fig', number)}", r"\end{figure}")
        return f"圖 {number}"

    def tab(self, caption: str, header, rows, widths=None, size=10.5, source: str = ""):
        rows = [[B._disp(c) for c in r] for r in rows]
        self.tab_n += 1
        number = f"{self.chapter}.{self.tab_n}"
        self.longtable(header, rows, widths, size, caption=rf"\caption{{{tex(caption)}}}{self.label('tab', number)}")
        if source:
            self.table_sources.append((f"表 {number}", caption, source))
        return f"表 {number}"

    def raw_table(self, header, rows, widths=None, size=10.5):
        self.longtable(header, rows, widths, size)

    def longtable(self, header, rows, widths, size, caption=None):
        widths = widths or [14.6 / len(header)] * len(header)
        cols = "|" + "|".join(rf">{{\raggedright\arraybackslash}}p{{\dimexpr {w}cm-2\tabcolsep-0.4pt\relax}}"
                              for w in widths) + "|"
        head = " & ".join(r"\textbf{" + tex(h) + "}" for h in header) + r" \\ \hline"
        lead = rf"{{\fontsize{{{size}}}{{{round(size * 1.2, 1)}}}\linespread{{1}}\selectfont"
        self.w("", lead, rf"\begin{{longtable}}{{{cols}}}")
        if caption:
            self.w(caption + r" \\")
        self.w(r"\hline", head, r"\endfirsthead", r"\hline", head, r"\endhead")
        for r in rows:
            self.w(" & ".join(tex(c) for c in r) + r" \\ \hline")
        self.w(r"\end{longtable}}")

    def eq(self, expr: str) -> str:
        self.eq_n += 1
        self.w("", r"\begin{equation}", r"\parbox{0.85\textwidth}{\centering " + tex(expr) + "}" + self.label("eq", str(self.eq_n)),
               r"\end{equation}")
        return f"Eq. ({self.eq_n})"


def build() -> LatexPaper:
    P = LatexPaper()
    for part in B.BODY:
        part(P)
    macros = "\n".join(rf"\newcommand{{\{name}}}{{{default}}}  % {B.FIELDS[key]}" for key, (name, default) in MACROS.items())
    head = PREAMBLE.replace("@@MACROS@@", macros).replace("@@TITLE@@", tex(B.TITLE)).replace("@@SUBTITLE@@", tex(B.SUBTITLE))
    LATEX_DIR.mkdir(exist_ok=True)
    TEX.write_text(head + "\n".join(P.out) + "\n\\end{document}\n", encoding="utf-8")
    print(f"wrote {TEX.relative_to(B.ROOT)}; {len(P.used)} numbers cited; {len(P.refs)} references; "
          f"{sum(k.startswith('fig:') for k in P.labels)} figures; {sum(k.startswith('tab:') for k in P.labels)} tables")
    return P


def compile_pdf(P: LatexPaper) -> int:
    """latexmk -xelatex with auxiliary files outside the repository; fail on undefined references or missing glyphs."""
    with tempfile.TemporaryDirectory(prefix="amidst-latex-") as build_dir:
        cmd = ["latexmk", "-xelatex", "-interaction=nonstopmode", "-halt-on-error", "-file-line-error",
               f"-outdir={build_dir}", TEX.name]
        res = subprocess.run(cmd, cwd=LATEX_DIR, capture_output=True, text=True)
        log = (Path(build_dir) / "amidst_q1q5_report.log").read_text(encoding="utf-8", errors="replace")
        if res.returncode != 0:
            print(res.stdout[-4000:], res.stderr[-2000:], sep="\n")
            raise SystemExit("latexmk failed")
        problems = [ln for ln in log.splitlines()
                    if re.search(r"undefined|Missing character|multiply defined|Rerun to get", ln)]
        if problems:
            print("\n".join(dict.fromkeys(problems)))
            raise SystemExit("unresolved references or missing glyphs in the LaTeX log")
        aux = (Path(build_dir) / "amidst_q1q5_report.aux").read_text(encoding="utf-8", errors="replace")
        got = dict(re.findall(r"\\newlabel\{((?:fig|tab|eq|sec|chap):[^}]*)\}\{\{([^}]*)\}", aux))
        wrong = {k: (v, got.get(k)) for k, v in P.labels.items() if got.get(k) != v}
        if wrong:
            raise SystemExit(f"LaTeX numbering differs from the .docx numbering: {wrong}")
        pages = int(re.search(r"Output written on .*?\((\d+) pages?", log, re.S)[1])
        shutil.copyfile(Path(build_dir) / PDF.name, PDF)
    print(f"wrote {PDF.relative_to(B.ROOT)}; {pages} pages; {len(P.labels)} labels match the .docx numbering")
    return pages


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pdf", action="store_true", help="also compile the PDF with latexmk -xelatex")
    args = ap.parse_args()
    P = build()
    if args.pdf:
        compile_pdf(P)


if __name__ == "__main__":
    main()
