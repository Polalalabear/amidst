"""Reader-facing figures shared by the poster, the slides and the paper.

Everything is drawn on a millimetre canvas with font sizes in points, so a figure placed at its
authored width prints at exactly those sizes. Text carries no internal work codes. Numbers come
only from ``hard_case_summary_input.json`` and, for the vision-patrol rows, from
``report/data/e8_vega_results.json``.

``Canvas.violations()`` reports text that leaves its box or collides with other text; the tests
fail on any violation when the reference CJK font is installed.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

MM_PER_INCH = 25.4
EXPORT_DPI = 254  # 10 px per millimetre
REFERENCE_FONT = "PingFang TC"
FONT_CANDIDATES = (
    REFERENCE_FONT,
    "Noto Sans CJK TC",
    "Noto Sans TC",
    "Microsoft JhengHei",
    "Heiti TC",
    "Arial Unicode MS",
    "DejaVu Sans",
)

INK = "#0b0b0b"
INK2 = "#33322f"
MUTED = "#62615c"
LINE = "#c9c8c1"
SURFACE = "#ffffff"
# Categorical slots validated with the data-viz palette checker (light surface); identity is also in the labels.
FAMILY = {"rule": "#2a78d6", "api": "#eb6834", "laya": "#1baf7a", "qwen": "#eda100", "vega": "#c94f7c", "neutral": "#8a8983"}
TINT = {"rule": "#eaf2fc", "api": "#fdeee7", "laya": "#e6f6ef", "qwen": "#fdf3d9", "vega": "#fbedf2", "neutral": "#f4f3ee", "gt": "#fbecea"}
GT_EDGE = "#b3261e"
LAYER_FILL = "#eef2f7"  # low-saturation grey-blue layer frames of the architecture figure
LAYER_EDGE = "#b9c6d6"
LAYER_INNER = 28.0  # x where layer content starts (right of the vertical name tag)

SUMMARY_SCHEMA = "hard_case_summary_v1"
VEGA_SCHEMA = "report.e8_vega_results.v1"
# (group key in the result file, colour family, reader label); the rule arm is sampled at the same time points
VEGA_ARMS = (
    ("B1_same_time", "rule", "規則基準（同時間點）"),
    ("VEGA", "vega", "Laya Vega 看圖選框（本機）"),
)
# E8b (#834): same 3 segments, packs, question and scorer as Vega r2; only the picture-reading model changes.
# The 1 Hz replay is read from ``e8b.groups.<G>.p2.model_1hz``; wrong-person seconds = wrong person only + wrong camera.
E8B_ARMS = (
    ("QWEN7B", "qwen", "Qwen2.5-VL 7B 看圖選框（本機，假設即時）"),
    ("OAI", "api", "OpenAI 看圖選框（雲端，假設即時）"),
)
VEGA_METRICS = ("follow_rate", "wrong_person_s", "wrong_camera_s", "lost_s")
ARM_KEYS = ("id", "family", "label", "follow_rate", "wrong_person_s", "wrong_camera_s", "lost_s")

POSTER_STRETCH = 1.115  # vertical spread of the two poster diagrams so the left column is filled

FIGURE_STEMS = (
    "fig9_system_architecture",
    "fig9_system_architecture_wide",
    "fig10_decision_flow",
    "fig10_decision_flow_wide",
    "fig11_scenario_types",
    "fig12_hard_case_summary",
    "fig12_hard_case_summary_wide",
)


def installed_fonts() -> list[str]:
    available = {f.name for f in font_manager.fontManager.ttflist}
    return [name for name in FONT_CANDIDATES if name in available] or ["DejaVu Sans"]


EDGE_PAD = 1.0  # millimetres around the authored area so outer strokes are not clipped


def _rc() -> dict[str, Any]:
    return {
        "font.family": installed_fonts()[:1],
        "svg.fonttype": "path",  # glyph outlines: the SVG renders the same without the font installed
        "svg.hashsalt": "amidst-report",
        "axes.unicode_minus": False,
    }


def line_height(size: float) -> float:
    return size * MM_PER_INCH / 72 * 1.36


class Canvas:
    """Millimetre drawing surface with y pointing down.

    ``stretch`` spreads the layout vertically (positions and shapes, not font sizes) to fill a taller slot.
    """

    def __init__(self, width: float, height: float, stretch: float = 1.0) -> None:
        self.width, self.height = width, height
        full = ((width + 2 * EDGE_PAD) / MM_PER_INCH, (height + 2 * EDGE_PAD) * stretch / MM_PER_INCH)
        self.fig = plt.figure(figsize=full, dpi=100)
        self.ax = self.fig.add_axes((0, 0, 1, 1))
        self.ax.set_xlim(-EDGE_PAD, width + EDGE_PAD)
        self.ax.set_ylim(height + EDGE_PAD, -EDGE_PAD)
        self.ax.set_axis_off()
        self.texts: list[tuple[Any, tuple[float, float, float, float] | None]] = []

    @property
    def strings(self) -> list[str]:
        return [t.get_text() for t, _ in self.texts]

    def text(self, x, y, s, size, *, color=INK, weight=400, ha="left", va="center", bounds=None, z=6, rotation=0, linespacing=1.2):
        artist = self.ax.text(x, y, s, fontsize=size, color=color, fontweight=weight, ha=ha, va=va, zorder=z,
                              rotation=rotation, rotation_mode="anchor", linespacing=linespacing)
        self.texts.append((artist, bounds))
        return artist

    def stack(self, x, y_center, lines, *, ha="center", bounds=None) -> None:
        """Vertically centred block of ``(text, size, colour, weight)`` lines."""
        heights = [line_height(line[1]) for line in lines]
        y = y_center - sum(heights) / 2
        for (text, size, color, weight), h in zip(lines, heights):
            self.text(x, y + h / 2, text, size, color=color, weight=weight, ha=ha, bounds=bounds)
            y += h

    def box(self, x, y, w, h, *, fill=SURFACE, edge=LINE, lw=1.6, radius=3.5, dashed=False, z=1):
        self.ax.add_patch(
            FancyBboxPatch(
                (x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}", facecolor=fill, edgecolor=edge,
                linewidth=lw, linestyle=(0, (5, 3)) if dashed else "-", zorder=z,
            )
        )
        return (x, y, x + w, y + h)

    def node(self, x, y, w, h, lines, *, family="neutral", fill=None, edge=None, lw=1.8, dashed=False):
        bounds = self.box(x, y, w, h, fill=fill or TINT[family], edge=edge or FAMILY[family], lw=lw, dashed=dashed)
        self.stack(x + w / 2, y + h / 2, lines, bounds=bounds)
        return bounds

    def layer(self, y, h, label, *, edge=LAYER_EDGE, fill=LAYER_FILL, dashed=False, color=INK2):
        """Full-width layer frame with a vertical name tag on its left; returns the x where its content starts."""
        self.box(0, y, self.width, h, fill=fill, edge=edge, lw=1.8, radius=4.5, dashed=dashed, z=0)
        self.text(11.5, y + h / 2, "\n".join(label), 21, color=color, weight=600, ha="center",
                  bounds=(0, y, 23, y + h), linespacing=1.0)  # characters stacked upright, reading top to bottom
        self.ax.plot([23, 23], [y + 6, y + h - 6], color=edge, linewidth=1.2, zorder=1)
        return LAYER_INNER

    def diamond(self, cx, cy, w, h, lines, *, family="rule"):
        self.ax.add_patch(
            Polygon([(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy)], closed=True,
                    facecolor=SURFACE, edgecolor=FAMILY[family], linewidth=2.2, zorder=1)
        )
        self.stack(cx, cy, lines, bounds=(cx - w * 0.38, cy - h * 0.36, cx + w * 0.38, cy + h * 0.36))

    def arrow(self, points, *, color=INK2, lw=1.8, dashed=False, head=3.4) -> None:
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        self.ax.plot(xs, ys, color=color, linewidth=lw, linestyle=(0, (4, 3)) if dashed else "-", zorder=3,
                     solid_capstyle="butt")
        if not head:
            return
        (x0, y0), (x1, y1) = points[-2], points[-1]
        length = math.hypot(x1 - x0, y1 - y0) or 1.0
        dx, dy = (x1 - x0) / length, (y1 - y0) / length
        bx, by = x1 - dx * head, y1 - dy * head
        self.ax.add_patch(
            Polygon([(x1, y1), (bx - dy * head * 0.55, by + dx * head * 0.55), (bx + dy * head * 0.55, by - dx * head * 0.55)],
                    closed=True, facecolor=color, edgecolor="none", zorder=4)
        )

    def violations(self, tolerance: float = 0.6) -> list[str]:
        """Text outside its box or the canvas, and pairs of texts that overlap (all in millimetres)."""
        self.fig.canvas.draw()
        renderer = self.fig.canvas.get_renderer()
        to_data = self.ax.transData.inverted()
        extents = []
        problems = []
        for artist, bounds in self.texts:
            window = artist.get_window_extent(renderer)
            (x0, y0), (x1, y1) = to_data.transform([(window.x0, window.y0), (window.x1, window.y1)])
            left, right, top, bottom = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
            label = artist.get_text()
            limit = bounds or (0, 0, self.width, self.height)
            over = max(limit[0] - left, right - limit[2])
            over_y = max(limit[1] - top, bottom - limit[3])
            if over > tolerance or over_y > tolerance + 0.8:
                problems.append(f"outside box by {over:.1f}x{over_y:.1f} mm: {label}")
            extents.append((left, top, right, bottom, label))
        for i, a in enumerate(extents):
            for b in extents[i + 1:]:
                ox = min(a[2], b[2]) - max(a[0], b[0])
                oy = min(a[3], b[3]) - max(a[1], b[1])
                if ox > tolerance and oy > tolerance + 0.8:
                    problems.append(f"overlap {ox:.1f}x{oy:.1f} mm: {a[4]!r} / {b[4]!r}")
        return problems

    def save(self, out_dir: Path, stem: str) -> list[Path]:
        paths = []
        svg = out_dir / f"{stem}.svg"
        self.fig.savefig(svg, format="svg", metadata={"Date": None})
        cleaned = "\n".join(line.rstrip() for line in svg.read_text(encoding="utf-8").splitlines()) + "\n"
        svg.write_text(cleaned, encoding="utf-8", newline="\n")
        paths.append(svg)
        for suffix, options in (("png", {}), ("jpg", {"pil_kwargs": {"quality": 92}})):
            path = out_dir / f"{stem}.{suffix}"
            self.fig.savefig(path, format=suffix, dpi=EXPORT_DPI, **options)
            paths.append(path)
        plt.close(self.fig)
        return paths


def L(text: str, size: float, color: str = INK, weight: int = 400) -> tuple[str, float, str, int]:
    return (text, size, color, weight)


# --------------------------------------------------------------------------------------------- architecture
def _decision_cards(c: Canvas, cards, positions, title_size, body_size, vega_state: str) -> None:
    for (family, title, lines), (x, y, w, h) in zip(cards, positions):
        content = [L(title, title_size, INK, 600)] + [L(t.format(vega=vega_state), body_size, INK2, weight)
                                                      for t, weight in lines]
        c.node(x, y, w, h, content, family=family, lw=2.4, dashed=False)


DECISION_CARDS = (
    ("rule", "規則基準", [("Python 追蹤器", 400), ("位置連續＋換鏡規則", 400), ("不呼叫模型", 400)]),
    ("api", "API Agent", [("OpenAI API", 600), ("gpt-6.1-terra", 400), ("看圖＋場景資訊", 400)]),
    ("qwen", "Qwen 系列", [("本機 VLM", 600), ("Qwen2.5-VL 3B／7B", 400), ("雲端 GPU 推論", 400)]),
    ("laya", "Laya", [("文字版：ModernBERT", 600), ("影像版：Vega", 600), ("{vega}", 400)]),
)


POSTER_CARDS = (
    ("rule", "規則基準", [("Python 追蹤器", 400)]),
    ("api", "API Agent", [("gpt-6.1-terra", 400)]),
    ("qwen", "Qwen 系列", [("Qwen2.5-VL 3B／7B", 400)]),
    ("laya", "Laya", [("文字版＋影像版 Vega", 400)]),
)


def architecture(layout: str = "poster", vega_state: str = "（實驗中）") -> Canvas:
    if layout == "poster":
        # Poster: five layers (data / perception / decision / presentation+evidence / evaluation), each in a tinted frame
        # with a vertical name tag; the four decision boxes keep their model-family colours.
        c = Canvas(375, 376, POSTER_STRETCH)
        x0, inner = LAYER_INNER, 375 - LAYER_INNER - 4
        gap = 14.0
        y = 0.0

        def mid(yy, hh):
            return yy + hh / 2

        h1, h2, h3, h4, h5 = 50.0, 60.0, 88.0, 58.0, 64.0
        c.layer(y, h1, "資料層")
        c.node(x0, y + 7, inner, h1 - 14, [L("合成場景：8 台固定鏡頭", 30, INK, 600), L("Blender・Three.js・每秒 5 格", 22, INK2)])
        y1 = y + h1
        y += h1 + gap
        c.arrow([(200, y1), (200, y)], head=3)
        c.layer(y, h2, "感知層")
        half = (inner - 8) / 2
        c.node(x0, y + 8, half, h2 - 16, [L("RT-DETR 人物偵測", 29, INK, 600), L("每台鏡頭、每一格框人", 22, INK2)])
        c.node(x0 + half + 8, y + 8, half, h2 - 16, [L("外觀與位置", 29, INK, 600), L("衣著顏色・地面位置", 22, INK2)])
        c.arrow([(x0 + half, y + h2 / 2), (x0 + half + 8, y + h2 / 2)], head=2.6)
        y1 = y + h2
        y += h2 + gap
        c.arrow([(200, y1), (200, y)], head=3)
        c.layer(y, h3, "決策層")
        c.text(x0, y + 9, "由誰選人、換鏡", 23, color=INK2, weight=600, bounds=(x0, y, 375, y + 18))
        card_gap = 4.0
        card_w = (inner - 3 * card_gap) / 4
        cards_y = y + 19
        _decision_cards(c, POSTER_CARDS, [(x0 + i * (card_w + card_gap), cards_y, card_w, h3 - 26) for i in range(4)], 28, 21,
                        vega_state)
        y1 = y + h3
        y += h3 + gap
        c.arrow([(200, y1), (200, y)], head=3)
        c.layer(y, h4, "呈現與證據層")
        c.node(x0, y + 8, half, h4 - 16, [L("切換鏡頭與顯示", 27, INK, 600), L("Workbench 網頁・2D／3D", 20, INK2)])
        c.node(x0 + half + 8, y + 8, half, h4 - 16, [L("證據紀錄", 27, INK, 600), L("時間・鏡頭・影格雜湊", 20, INK2)])
        c.arrow([(x0 + half, y + h4 / 2), (x0 + half + 8, y + h4 / 2)], head=2.6)
        c.arrow([(200, y + h4), (200, y + h4 + gap)], color=GT_EDGE, dashed=True, head=0)  # dashed: the inference side cannot read it
        y += h4 + gap
        c.layer(y, h5, "評估層", edge=GT_EDGE, fill="#fbf1f0", dashed=True, color=GT_EDGE)
        ew = (inner - 2 * 12) / 3
        for i, (title, sub, color) in enumerate((("Ground Truth", "軌跡・可見性", GT_EDGE), ("固定版評分器", "Python", GT_EDGE),
                                                  ("跟對時間比例", "錯人・錯鏡・失聯秒", GT_EDGE))):
            ex = x0 + i * (ew + 12)
            c.node(ex, y + 14, ew, h5 - 22, [L(title, 23 if i else 24, GT_EDGE, 600), L(sub, 19, INK2 if i < 2 else GT_EDGE, 400)],
                   fill=TINT["gt"], edge=GT_EDGE)
            if i:
                c.arrow([(ex - 12, y + 17 + (h5 - 22) / 2), (ex, y + 17 + (h5 - 22) / 2)], color=GT_EDGE, head=2.6)
        return c
    c = Canvas(400, 186)
    c.node(0, 14, 66, 125, [L("合成場景", 21, INK, 600), L("8 台固定鏡頭", 15, INK2), L("Blender 資產", 15, INK2),
                            L("Three.js", 15, INK2), L("WebGL 重播", 15, INK2), L("每秒 5 格", 15, INK2)])
    c.node(73, 14, 79, 58, [L("RT-DETR", 20, INK, 600), L("人物偵測", 16, INK2), L("PyTorch", 16, INK2)])
    c.node(73, 81, 79, 58, [L("外觀與位置", 19, INK, 600), L("HSV 衣著顏色", 15, INK2), L("地面投影・連通圖", 14.5, INK2)])
    c.arrow([(66, 43), (73, 43)], head=3)
    c.arrow([(112.5, 72), (112.5, 81)], head=3)
    c.text(238, 6, "決策層：由誰選人、換鏡", 16, weight=600, ha="center")
    c.arrow([(152, 110), (160, 110)], head=3)
    c.box(160, 13, 156, 128, fill=SURFACE, edge=LINE, lw=1.4)
    _decision_cards(c, DECISION_CARDS, [(163, 16, 73.5, 60), (239.5, 16, 73.5, 60), (163, 79, 73.5, 59), (239.5, 79, 73.5, 59)],
                    17.5, 13, vega_state)
    c.node(324, 14, 76, 58, [L("切換與顯示", 19, INK, 600), L("Workbench 網頁", 14.5, INK2), L("2D／3D 畫面", 14.5, INK2)])
    c.node(324, 81, 76, 58, [L("證據紀錄", 19, INK, 600), L("時間・鏡頭・版本", 14.5, INK2), L("影格 SHA-256", 14.5, INK2)])
    c.arrow([(316, 43), (324, 43)], head=3)
    c.arrow([(316, 110), (324, 110)], head=3)
    c.arrow([(0, 150), (400, 150)], color=GT_EDGE, lw=2, dashed=True, head=0)
    c.stack(17, 170.5, [L("評分端", 15, GT_EDGE, 600), L("（隔離）", 15, GT_EDGE, 600)])
    c.node(40, 156, 138, 29, [L("Ground Truth：軌跡・可見性", 16, GT_EDGE, 600)], fill=TINT["gt"], edge=GT_EDGE)
    c.node(188, 156, 78, 29, [L("固定版評分器", 16, GT_EDGE, 600)], fill=TINT["gt"], edge=GT_EDGE)
    c.node(276, 156, 124, 29, [L("跟對率・錯人／錯鏡／失聯秒", 14.5, GT_EDGE, 600)], fill=TINT["gt"], edge=GT_EDGE)
    c.arrow([(178, 170.5), (188, 170.5)], color=GT_EDGE, head=3)
    c.arrow([(266, 170.5), (276, 170.5)], color=GT_EDGE, head=3)
    return c


# --------------------------------------------------------------------------------------------- decision flow
def decision_flow(layout: str = "poster", vega_state: str = "（實驗中）") -> Canvas:
    # Rule parameters: 4 m gate, 2 ticks (0.4 s) before switching, 15 ticks (3 s) before LOST.
    if layout == "poster":
        c = Canvas(375, 392, POSTER_STRETCH)

        def main(y, h, lines):
            c.node(118, y, 146, h, lines, family="rule")

        main(1, 30, [L("每 0.2 秒讀入 8 台鏡頭", 25.1, INK, 600)])
        main(40, 30, [L("RT-DETR 框出畫面中的人", 25.1, INK, 600)])
        main(80, 44, [L("只留紅色衣著的框", 26.2, INK, 600), L("腳點投影成地面位置", 20.5, INK2)])
        c.diamond(191, 164, 150, 62, [L("上一位置 4 m 內", 23.9, INK, 600), L("有候選嗎？", 23.9, INK, 600)])
        main(211, 43, [L("選最近的一個", 26.2, INK, 600), L("更新目標位置", 20.5, INK2)])
        c.diamond(191, 294, 150, 62, [L("目前鏡頭 0.4 秒", 23.9, INK, 600), L("沒看到目標？", 23.9, INK, 600)])
        main(333, 22, [L("是：換到框最高的鏡頭", 22.8, INK, 600)])
        c.node(118, 364, 146, 27, [L("顯示：鏡頭＋人物框", 25.1, SURFACE, 600)], fill=FAMILY["rule"], edge=FAMILY["rule"])
        for y0, y1 in ((31, 40), (70, 80), (124, 133), (195, 211), (254, 263), (325, 333), (355, 364)):
            c.arrow([(191, y0), (191, y1)], head=3)
        c.text(196, 203, "是", 21.7, color=FAMILY["rule"], weight=600)
        c.arrow([(266, 294), (270, 294), (270, 377.5), (264, 377.5)])
        c.text(256, 321, "否", 21.7, color=FAMILY["rule"], weight=600, ha="center")
        # lost branch
        c.node(0, 80, 104, 44, [L("起點：全場只有", 21.1, INK, 600), L("一個紅衣位置時鎖定", 18.8, INK2)], dashed=True)
        c.arrow([(104, 102), (118, 102)], dashed=True, head=3)
        c.arrow([(116, 164), (104, 164)])
        c.text(110, 154, "否", 21.7, color=FAMILY["rule"], weight=600, ha="center")
        c.node(0, 142, 104, 44, [L("開始計算", 23.9, INK, 600), L("看不到的時間", 23.9, INK, 600)], family="rule")
        c.arrow([(52, 186), (52, 206)])
        c.node(0, 207, 104, 48, [L("超過 3 秒", 23.9, INK, 600), L("判定「失聯」", 23.9, INK, 600)], family="rule")
        c.arrow([(52, 255), (52, 276)])
        c.node(0, 277, 104, 60, [L("接回", 26.2, INK, 600), L("紅衣候選回到 4 m 內", 18.8, INK2),
                                 L("就切到那台鏡頭", 18.8, INK2)], family="rule")
        c.arrow([(52, 337), (52, 377.5), (118, 377.5)])
        # model intervention points
        c.node(278, 1, 97, 100, [L("④ Laya Vega", 22.8, INK, 600), L(vega_state, 20.7, INK2), L("拿同一批人物框，", 18.2, INK2),
                                 L("看參考圖與各鏡頭", 18.2, INK2), L("自己選，取代規則", 18.2, INK2)], family="vega", dashed=True)
        c.arrow([(278, 75), (193, 75)], color=FAMILY["vega"], dashed=True, head=3)
        c.node(278, 112, 97, 80, [L("① Agent 覆核", 22.8, INK, 600), L("附掛在規則上：", 18.2, INK2),
                                  L("失聯、多人靠近或", 18.2, INK2), L("每 4 秒看圖改選", 18.2, INK2)], family="api")
        c.arrow([(278, 164), (266, 164)], color=FAMILY["api"], head=3)
        c.node(278, 197, 97, 80, [L("② 模型接手", 22.8, INK, 600), L("API Agent 或 Laya", 18.2, INK2),
                                  L("每 2 秒或失聯時選框；", 17.7, INK2), L("太遲接不上就作廢", 18.2, INK2)], family="api")
        c.arrow([(278, 232), (264, 232)], color=FAMILY["api"], head=3)
        c.node(278, 283, 97, 80, [L("③ 本機模型建議", 21.7, INK, 600), L("失聯、換鏡或多人", 18.2, INK2),
                                  L("靠近時由 Laya 或", 18.2, INK2), L("Qwen 建議並改寫", 18.2, INK2)], family="laya")
        c.arrow([(278, 344), (264, 344)], color=FAMILY["laya"], head=3)
        return c
    c = Canvas(400, 186)
    y, h = 60, 40

    def step(x, w, lines):
        c.node(x, y, w, h, lines, family="rule")

    step(0, 49, [L("每 0.2 秒", 16, INK, 600), L("8 台鏡頭", 16, INK, 600)])
    step(55, 53, [L("RT-DETR", 16, INK, 600), L("框出人物", 16, INK, 600)])
    step(114, 54, [L("紅色衣著", 16, INK, 600), L("投影地面", 16, INK, 600)])
    c.diamond(204, 80, 60, 48, [L("4 m 內", 15, INK, 600), L("有候選？", 15, INK, 600)])
    step(242, 48, [L("選最近者", 16, INK, 600), L("更新位置", 16, INK, 600)])
    c.diamond(325, 80, 58, 48, [L("鏡頭 0.4 s", 13.5, INK, 600), L("沒看到？", 13.5, INK, 600)])
    c.node(362, y, 38, h, [L("顯示", 17, SURFACE, 600), L("鏡頭＋框", 12, SURFACE)], fill=FAMILY["rule"], edge=FAMILY["rule"])
    for x0, x1 in ((49, 55), (108, 114), (168, 174), (234, 242), (290, 296), (354, 362)):
        c.arrow([(x0, 80), (x1, 80)], head=2.8)
    c.text(238, 72.5, "是", 14, color=FAMILY["rule"], weight=600, ha="center")
    c.text(358, 72.5, "否", 14, color=FAMILY["rule"], weight=600, ha="center")
    c.node(286, 114, 76, 24, [L("換到框最高的鏡頭", 14, INK, 600)], family="rule")
    c.arrow([(325, 104), (325, 114)], head=2.8)
    c.text(329, 109, "是", 14, color=FAMILY["rule"], weight=600)
    c.arrow([(362, 126), (374, 126), (374, 100)], head=2.8)
    c.node(171, 117, 66, 31, [L("開始計算", 14.5, INK, 600), L("看不到的時間", 14.5, INK, 600)], family="rule")
    c.arrow([(204, 104), (204, 117)], head=2.8)
    c.text(209, 110.5, "否", 14, color=FAMILY["rule"], weight=600)
    c.node(171, 155, 66, 31, [L("超過 3 秒", 14.5, INK, 600), L("判定「失聯」", 14.5, INK, 600)], family="rule")
    c.arrow([(204, 148), (204, 155)], head=2.8)
    c.node(247, 152, 104, 34, [L("接回：候選回到 4 m 內", 13.5, INK, 600), L("就切到那台鏡頭", 13.5, INK, 600)],
           family="rule")
    c.arrow([(237, 170.5), (247, 170.5)], head=2.8)
    c.arrow([(351, 170.5), (390, 170.5), (390, 100)], head=2.8)
    c.node(55, 117, 105, 34, [L("起點：全場只有一個", 13.5, INK, 600), L("紅衣位置時鎖定", 13.5, INK, 600)], dashed=True)
    c.arrow([(141, 117), (141, 100)], dashed=True, head=2.8)
    c.node(0, 1, 104, 44, [L(f"④ Laya Vega{vega_state}", 13.5, INK, 600), L("看參考圖與各鏡頭，", 12.5, INK2),
                           L("自己選框，取代規則", 12.5, INK2)], family="vega", dashed=True)
    c.arrow([(104, 40), (111, 46), (111, 68), (114, 68)], color=FAMILY["vega"], dashed=True, head=2.8)
    c.node(118, 1, 90, 44, [L("① Agent 覆核", 14.5, INK, 600), L("附掛規則：失聯、", 12.5, INK2),
                            L("多人靠近、每 4 秒", 12.5, INK2)], family="api")
    c.arrow([(190, 45), (195, 63)], color=FAMILY["api"], head=2.8)
    c.node(214, 1, 90, 44, [L("② 模型接手", 14.5, INK, 600), L("API Agent 或 Laya：", 12.5, INK2),
                            L("每 2 秒或失聯時選框", 12, INK2)], family="api")
    c.arrow([(266, 45), (266, 60)], color=FAMILY["api"], head=2.8)
    c.node(310, 1, 90, 44, [L("③ 本機模型建議", 14.5, INK, 600), L("Laya／Qwen 在交接", 12.5, INK2),
                            L("時刻建議並改寫", 12.5, INK2)], family="laya")
    c.arrow([(331, 45), (329, 60)], color=FAMILY["laya"], head=2.8)
    return c


# --------------------------------------------------------------------------------------------- scenario types
def _camera(c: Canvas, x: float, y: float, flip: bool = False) -> None:
    c.ax.add_patch(Rectangle((x - 4.2, y - 2.8), 6.4, 5.6, facecolor=INK2, edgecolor="none", zorder=4))
    tip = x - 4.2 if flip else x + 2.2
    far = tip - 3.4 if flip else tip + 3.4
    c.ax.add_patch(Polygon([(tip, y), (far, y - 2.8), (far, y + 2.8)], closed=True, facecolor=INK2, edgecolor="none", zorder=4))


def _person(c: Canvas, x: float, y: float, color: str = "#d03b3b", filled: bool = True) -> None:
    c.ax.add_patch(Circle((x, y), 3.3, facecolor=color if filled else SURFACE, edgecolor=color, linewidth=1.8, zorder=5))


def scenario_types(scenarios: list[dict[str, Any]]) -> Canvas:
    c = Canvas(375, 100)
    width = 90.0
    for index, item in enumerate(scenarios):
        x = index * (width + 5.0)
        c.box(x, 0.6, width, 98.8, fill=SURFACE, edge=LINE, lw=1.4)
        c.text(x + width / 2, 9.5, item["label"], 19, weight=600, ha="center", bounds=(x, 0, x + width, 20))
        c.text(x + width / 2, 20.5, f"{item['segments']} 段", 15, color=FAMILY["rule"], weight=600, ha="center",
               bounds=(x, 14, x + width, 28))
        c.text(x + width / 2, 90.5, item["challenge"], 15.5, color=INK2, ha="center", bounds=(x, 82, x + width, 99))
        kind = item["id"]
        if kind == "similar_clothing":
            c.arrow([(x + 14, 36), (x + 74, 74)], color="#d03b3b", dashed=True, head=3)
            c.arrow([(x + 14, 74), (x + 74, 36)], color="#7d1f1f", dashed=True, head=3)
            _person(c, x + 14, 36)
            _person(c, x + 14, 74, "#7d1f1f")
            c.text(x + 62, 55, "誰是誰？", 15, color=INK, weight=600, ha="center", bounds=(x, 48, x + width, 62))
        elif kind == "long_blind_gap":
            c.ax.add_patch(Rectangle((x + 30, 33), 30, 38, facecolor="#dedcd4", edgecolor="none", zorder=2))
            c.text(x + 45, 42, "盲區", 15, color=INK, weight=600, ha="center", bounds=(x + 30, 35, x + 60, 50))
            c.arrow([(x + 11, 58), (x + 30, 58)], color="#d03b3b", head=0)
            c.arrow([(x + 30, 58), (x + 60, 58)], color="#d03b3b", dashed=True, head=0)
            c.arrow([(x + 60, 58), (x + 78, 58)], color="#d03b3b", head=3)
            _person(c, x + 11, 58)
        elif kind == "exit_branches":
            c.arrow([(x + 12, 55), (x + 40, 55)], color="#d03b3b", head=0)
            c.arrow([(x + 40, 55), (x + 66, 36)], color="#d03b3b", dashed=True, head=3)
            c.arrow([(x + 40, 55), (x + 66, 74)], color="#d03b3b", dashed=True, head=3)
            _person(c, x + 12, 55)
            _camera(c, x + 76, 35, flip=True)
            _camera(c, x + 76, 75, flip=True)
            c.text(x + 58, 55, "哪一台？", 15, color=INK, weight=600, ha="center", bounds=(x + 40, 48, x + width, 62))
        elif kind == "occlusion_exit":
            c.ax.add_patch(Rectangle((x + 34, 33), 6, 20, facecolor="#8a8983", edgecolor="none", zorder=4))
            c.arrow([(x + 12, 43), (x + 66, 43)], color="#d03b3b", head=3)
            _person(c, x + 12, 43)
            c.text(x + 56, 34.5, "擋住後回來", 14, color=INK, ha="center", bounds=(x + 40, 29, x + width, 41))
            c.ax.add_patch(Rectangle((x + 69, 59), 3, 18, facecolor=INK2, edgecolor="none", zorder=2))
            c.arrow([(x + 12, 68), (x + 82, 68)], color="#d03b3b", dashed=True, head=3)
            _person(c, x + 12, 68, filled=False)
            c.text(x + 44, 77, "走出場景", 14, color=INK, ha="center", bounds=(x + 24, 71, x + 66, 83))
        else:
            raise ValueError(f"UNKNOWN_SCENARIO:{kind}")
    return c


# --------------------------------------------------------------------------------------------- summary chart
def validate_summary(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict) or data.get("schema") != SUMMARY_SCHEMA:
        raise ValueError(f"summary input must use schema {SUMMARY_SCHEMA!r}")
    for key in ("sources", "scenarios", "datasets", "vega", "insight_numbers"):
        if key not in data:
            raise ValueError(f"summary input is missing {key!r}")
    source_ids = {s["id"] for s in data["sources"]}
    for dataset in data["datasets"]:
        for arm in dataset["arms"]:
            _validate_arm(arm)
            if arm.get("source") not in source_ids:
                raise ValueError(f"arm {arm['id']!r} cites unknown source {arm.get('source')!r}")
    if sum(s["segments"] for s in data["scenarios"]) != data["datasets"][0]["segments"]:
        raise ValueError("scenario segment counts do not add up to the first dataset")
    return data


def _validate_arm(arm: Any) -> None:
    missing = [k for k in ARM_KEYS if k not in arm]
    if missing:
        raise ValueError(f"result arm is missing {', '.join(missing)}")
    if arm["family"] not in FAMILY:
        raise ValueError(f"unknown family {arm['family']!r}")
    for key in ("follow_rate", "wrong_person_s", "lost_s", "wrong_camera_s"):
        value = arm[key]
        if value is None and key == "wrong_camera_s":
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise ValueError(f"{arm['id']}.{key} must be a non-negative number")
    if arm["follow_rate"] > 1:
        raise ValueError(f"{arm['id']}.follow_rate must be a fraction in [0, 1]")


def load_vega(path: Path | None) -> dict[str, Any] | None:
    """Chart block built from the vision-patrol result file, or None while it is pending.

    Only the committed ``report.e8_vega_results.v1`` layout is read; a malformed file is an error,
    never 'pending'. Top-level groups must agree with the run named by ``final_run``.
    """
    if path is None or not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != VEGA_SCHEMA:
        raise ValueError(f"{path.name}: schema must be {VEGA_SCHEMA!r}")
    if data.get("status") == "PENDING":
        return None
    if data.get("status") != "COMPLETE":
        raise ValueError(f"{path.name}: status must be COMPLETE or PENDING")
    try:
        segments = list(data["segments"])
        final = data[data["final_run"]]
        visible_s = float(final["groups"]["VEGA"]["visible_s"])
        arms = []
        for key, family, label in VEGA_ARMS:
            group = data["groups"][key]
            arm = {"id": key, "family": family, "label": label, **{m: group[m] for m in VEGA_METRICS}}
            _validate_arm(arm)
            if arm["wrong_camera_s"] is not None and arm["wrong_camera_s"] > arm["wrong_person_s"]:
                raise ValueError(f"{path.name}: {key} wrong-camera seconds exceed wrong-person seconds")
            if any(final["groups"][key][m] != group[m] for m in VEGA_METRICS):
                raise ValueError(f"{path.name}: {key} differs between the top level and the final run")
            arms.append(arm)
        rule_1hz = data["groups"]["B1_same_time"]
        for key, family, label in E8B_ARMS if "e8b" in data else ():
            p2 = data["e8b"]["groups"][key]["p2"]
            b1 = p2["b1_1hz"]
            if (b1["follow_rate"], b1["wrong_person_only_s"] + b1["wrong_camera_s"], b1["wrong_camera_s"], b1["lost_s"]) != (
                    rule_1hz["follow_rate"], rule_1hz["wrong_person_s"], rule_1hz["wrong_camera_s"], rule_1hz["lost_s"]):
                raise ValueError(f"{path.name}: e8b {key} rule baseline differs from B1_same_time")
            m = p2["model_1hz"]
            arm = {"id": key, "family": family, "label": label, "follow_rate": m["follow_rate"],
                   "wrong_person_s": m["wrong_person_only_s"] + m["wrong_camera_s"], "wrong_camera_s": m["wrong_camera_s"],
                   "lost_s": m["lost_s"]}
            _validate_arm(arm)
            arms.append(arm)
        stopped = data["stop_rule"] == "STOP"
    except (KeyError, TypeError) as error:
        raise ValueError(f"{path.name}: missing or malformed field {error}") from error
    if not segments:
        raise ValueError(f"{path.name}: segments is empty")
    return {
        "title": f"視覺輪巡：看圖模型自己選框（其中 {len(segments)} 段）",
        "note": (f"每秒判斷一次、可見時間 {visible_s:.0f} 秒；Vega 棄答時沿用上一個框；Qwen、OpenAI 為離線評分，假設答案即時送達"
                 if "e8b" in data else f"每秒判斷一次、可見時間 {visible_s:.0f} 秒；棄答時沿用上一個框"),
        "state_text": "（測試後停止）" if stopped else "（已測試）",
        "arms": arms,
    }


METRICS = (
    ("follow_rate", "跟對率", "越高越好 ↑"),
    ("wrong_person_s", "錯人秒", "越低越好 ↓"),
    ("wrong_camera_s", "其中錯鏡秒", "越低越好 ↓"),
    ("lost_s", "失聯秒", "越低越好 ↓"),
)
SECONDS_AXIS_MAX = 600.0


def _bar(c: Canvas, x: float, y: float, length: float, thickness: float, color: str) -> None:
    """Bar with a square baseline and a rounded data end."""
    if length <= 0:
        return
    radius = min(1.1, length / 2, thickness / 2)
    c.ax.add_patch(FancyBboxPatch((x, y - thickness / 2), length, thickness, boxstyle=f"round,pad=0,rounding_size={radius}",
                                  facecolor=color, edgecolor="none", zorder=3))
    c.ax.add_patch(Rectangle((x, y - thickness / 2), min(length, radius * 1.5), thickness, facecolor=color,
                             edgecolor="none", zorder=3))


POSTER_TITLES = {  # chart block titles (experiment one / two / three)
    "hard16": "實驗一：模型主導選框（16 段劇本）",
    "fair28": "實驗二：規則為主＋模型交接建議（28 段，探索性）",
    "vision": "實驗三：看圖模型自己選框（3 段）",
}
POSTER_LABELS = {  # chart row names, keyed by (block, arm id)
    ("hard16", "api_attached"): "API Agent＋規則（離線）",
    ("hard16", "api_offline"): "API Agent 主導（離線）",
    ("hard16", "api_simlive"): "API Agent 主導（模擬即時）",
    ("hard16", "laya_a"): "Laya A（文字輸入，即時）",
    ("hard16", "laya_b"): "Laya B（文字輸入，即時）",
    ("fair28", "laya_a"): "規則＋Laya A 建議",
    ("fair28", "laya_b"): "規則＋Laya B 建議",
    ("fair28", "qwen3b"): "規則＋Qwen2.5-VL 3B 建議（文字輸入）",
    ("fair28", "qwen7b"): "規則＋Qwen2.5-VL 7B 建議（文字輸入）",
    ("vision", "VEGA"): "Laya Vega（看圖，自己選框）",
    ("vision", "QWEN7B"): "Qwen2.5-VL 7B（看圖，自己選框）",
    ("vision", "OAI"): "雲端模型（看圖，自己選框）",
}
HYPOTHETICAL = {"QWEN7B", "OAI"}  # scored offline with answers assumed to arrive instantly: drawn as hollow dots
HIGHLIGHT = ("hard16", "api_attached")  # the approach closest to its rule baseline


def rule_gap_chart(data: dict[str, Any], vega: dict[str, Any] | None) -> Canvas:
    """Poster chart: follow-time share of every approach against the rule baseline on the same scripts."""
    blocks = list(data["datasets"]) + ([vega] if vega else [])
    rows = sum(len(b["arms"]) - 1 for b in blocks)
    legend_h, axis_h, head_h, row_h = 27.0, 10.5, 15.0, 14.0
    height = legend_h + axis_h + head_h * len(blocks) + row_h * rows + (0 if vega else head_h + row_h) + 1.5
    c = Canvas(375.0, height)
    x0, x1 = 172.0, 312.0

    def at(value: float) -> float:
        return x0 + value * (x1 - x0)

    def end_of(artist) -> float:
        c.fig.canvas.draw()
        return c.ax.transData.inverted().transform((artist.get_window_extent().x1, 0))[0]

    c.ax.add_patch(Circle((3.5, 5.0), 2.6, facecolor=FAMILY["neutral"], edgecolor="none", zorder=4))
    pos = end_of(c.text(8.5, 5.0, "跟對時間比例（目標可見時，%）", 18.5, color=INK2)) + 6.0
    c.ax.add_patch(Rectangle((pos, 1.4), 2.2, 7.2, facecolor=FAMILY["rule"], edgecolor="none", zorder=4))
    pos = end_of(c.text(pos + 5.0, 5.0, "規則基準（同批劇本）", 18.5, color=INK2)) + 6.0
    c.ax.add_patch(Circle((pos + 2.6, 5.0), 2.6, facecolor=SURFACE, edgecolor=FAMILY["neutral"], linewidth=1.8, zorder=4))
    c.text(pos + 7.5, 5.0, "空心點＝實驗三假設即時送達、不計延遲", 18.5, color=INK2)
    c.text(375.0, 19.0, "與基準差（百分點）", 18.5, color=INK2, ha="right")
    c.text(0.0, 19, "模型系列：", 18.5, color=INK2)
    legend_x = 38.0
    for family, name in (("api", "API Agent／雲端模型"), ("laya", "Laya"), ("qwen", "Qwen2.5-VL"), ("vega", "Laya Vega")):
        c.ax.add_patch(Circle((legend_x + 2.6, 19), 2.6, facecolor=FAMILY[family], edgecolor="none", zorder=4))
        artist = c.text(legend_x + 7.5, 19, name, 18.5, color=INK2)
        c.fig.canvas.draw()
        legend_x = c.ax.transData.inverted().transform((artist.get_window_extent().x1, 0))[0] + 9.0
    top = legend_h + axis_h
    for tick in (0.0, 0.25, 0.5, 0.75, 1.0):
        c.arrow([(at(tick), top), (at(tick), height - 1)], color="#e4e3dd", lw=1.0, head=0)
        c.text(at(tick), legend_h + axis_h / 2, f"{tick:.0%}", 16, color=MUTED, ha="center")
    y = top
    for index, block in enumerate(blocks):
        key = block.get("id") if index < len(data["datasets"]) else "vision"
        rule = next(a for a in block["arms"] if a["family"] == "rule")
        c.ax.add_patch(Rectangle((0, y + 1.4), 375.0, head_h - 2.2, facecolor=TINT["neutral"], edgecolor="none", zorder=3))
        head = c.text(2.5, y + head_h / 2 + 0.3, POSTER_TITLES[key] + "｜規則", 19, bounds=(0, y, 375, y + head_h + 1))
        c.fig.canvas.draw()
        end = c.ax.transData.inverted().transform((head.get_window_extent().x1, 0))[0]
        c.text(end + 3.0, y + head_h / 2 + 0.3, f"{rule['follow_rate']:.1%}", 19, color=FAMILY["rule"], weight=600,
               bounds=(0, y, 375, y + head_h + 1))
        y += head_h
        for arm in block["arms"]:
            if arm is rule:
                continue
            cy = y + row_h / 2
            marked = (key, arm["id"]) == HIGHLIGHT
            xa, xr = at(arm["follow_rate"]), at(rule["follow_rate"])
            c.text(2.5, cy, POSTER_LABELS.get((key, arm["id"]), arm["label"]), 19, bounds=(0, y - 1, x0 - 16, y + row_h + 1))
            c.arrow([(xa, cy), (xr, cy)], color="#a9a8a1", lw=2.4, head=0)
            c.ax.add_patch(Rectangle((xr - 1.1, cy - 4.1), 2.2, 8.2, facecolor=FAMILY["rule"], edgecolor="none", zorder=5))
            if arm["id"] in HYPOTHETICAL:
                c.ax.add_patch(Circle((xa, cy), 2.9, facecolor=SURFACE, edgecolor=FAMILY[arm["family"]], linewidth=2.2, zorder=6))
            else:
                c.ax.add_patch(Circle((xa, cy), 3.1, facecolor=FAMILY[arm["family"]], edgecolor=SURFACE, linewidth=1.2, zorder=6))
            weight = 600 if marked else 400
            if xa > xr:  # above the rule: label on the right of the dot, clear of the connector
                c.text(xa + 5.0, cy, f"{arm['follow_rate'] * 100:.1f}%", 18, ha="left", weight=weight,
                       bounds=(x0 - 16, y - 1, x1 + 6, y + row_h + 1))
            else:
                c.text(xa - 5.0, cy, f"{arm['follow_rate'] * 100:.1f}%", 18, ha="right", weight=weight,
                       bounds=(x0 - 16, y - 1, x1, y + row_h + 1))
                if marked:
                    c.text(xa - 25.0, cy, "最接近基準", 16, color=MUTED, ha="right", bounds=(x0 - 16, y - 1, x1, y + row_h + 1))
            gap = (arm["follow_rate"] - rule["follow_rate"]) * 100
            c.text(375.0, cy, f"{gap:+.1f}".replace("-", "−"), 20.5, ha="right", weight=weight,
                   bounds=(x1 + 6, y - 1, 375.5, y + row_h + 1))
            y += row_h
    if not vega:
        pending = data["vega"]
        c.text(2.5, y + head_h / 2, pending["label"], 19)
        c.text(x0, y + head_h + row_h / 2, pending["pending_text"], 19, color=MUTED)
    return c


def summary_chart(data: dict[str, Any], vega: dict[str, Any] | None) -> Canvas:
    """Slide chart: four metrics for every group."""
    width, height = 400.0, 188.0
    c = Canvas(width, height)
    label_w, panel_gap = 112.0, 3.0
    panel_w = (width - label_w - panel_gap * 4) / 4
    size = {"head": 13.5, "sub": 10.5, "block": 13, "note": 10.5, "label": 12, "value": 11.5}
    head_h, block_h, gap_h, pending_h, value_room = 13.0, 10.0, 2.0, 12.0, 17.0
    panel_x = [label_w + panel_gap + i * (panel_w + panel_gap) for i in range(4)]
    for x, (_, title, direction) in zip(panel_x, METRICS):
        c.stack(x + panel_w / 2, head_h / 2, [L(title, size["head"], INK, 600), L(direction, size["sub"], MUTED)],
                bounds=(x, -0.5, x + panel_w, head_h + 0.5))

    blocks = list(data["datasets"]) + ([vega] if vega else [])
    rows = sum(len(b["arms"]) for b in blocks)
    fixed = head_h + len(blocks) * block_h + len(data["datasets"]) * gap_h + (0 if vega else block_h + pending_h)
    row_h = min((height - fixed - 1.0) / rows, 13.0)
    bar_h = row_h * 0.56
    y = head_h
    for block in blocks:
        c.arrow([(0, y + 1.2), (width, y + 1.2)], color=LINE, lw=1.2, head=0)
        title = c.text(0, y + 6.0, block["title"], size["block"], weight=600)
        c.fig.canvas.draw()
        right = c.ax.transData.inverted().transform((title.get_window_extent().x1, 0))[0]
        c.text(right + 5, y + 6.0, block["note"], size["note"], color=MUTED)
        y += block_h
        for arm in block["arms"]:
            cy = y + row_h / 2
            if arm["family"] == "rule":
                c.ax.add_patch(Rectangle((0, y + 0.3), width, row_h - 0.6, facecolor=TINT["rule"], edgecolor="none", zorder=0))
            c.ax.add_patch(Rectangle((1.0, cy - bar_h / 2), 3.2, bar_h, facecolor=FAMILY[arm["family"]], edgecolor="none", zorder=3))
            c.text(7.0, cy, arm["label"], size["label"], weight=600 if arm["family"] == "rule" else 400,
                   bounds=(5, y - 1, label_w + 2, y + row_h + 1))
            for x, (key, _, _) in zip(panel_x, METRICS):
                c.arrow([(x, y + 0.6), (x, y + row_h - 0.6)], color=LINE, lw=1.0, head=0)
                value = arm[key]
                if value is None:
                    c.text(x + 2.0, cy, "未取得", size["value"] - 1.5, color=MUTED)
                    continue
                if key == "follow_rate":
                    length = value * (panel_w - value_room)
                    shown = f"{value * 100:.1f}%"
                else:
                    length = value / SECONDS_AXIS_MAX * (panel_w - value_room)
                    shown = f"{value:.1f}"
                _bar(c, x, cy, length, bar_h, FAMILY[arm["family"]])
                c.text(x + length + 1.4, cy, shown, size["value"], weight=600 if arm["family"] == "rule" else 400,
                       bounds=(x, y - 1, x + panel_w + 1, y + row_h + 1))
            y += row_h
        y += gap_h
    if not vega:
        pending = data["vega"]
        c.arrow([(0, y + 1.2), (width, y + 1.2)], color=LINE, lw=1.2, head=0)
        c.text(0, y + block_h / 2 + 1.0, pending["label"], size["block"], weight=600)
        y += block_h
        bounds = (label_w + panel_gap, y, width - 0.5, y + pending_h - 1)
        c.ax.add_patch(Rectangle((bounds[0], bounds[1]), bounds[2] - bounds[0], bounds[3] - bounds[1], facecolor=TINT["vega"],
                                 edgecolor=FAMILY["vega"], hatch="//", linewidth=0.0, alpha=0.45, zorder=1))
        c.box(bounds[0], bounds[1], bounds[2] - bounds[0], bounds[3] - bounds[1], fill="none", edge=FAMILY["vega"],
              lw=1.4, radius=1.5, dashed=True, z=2)
        cy = y + (pending_h - 1) / 2
        c.ax.add_patch(Rectangle((1.0, cy - bar_h / 2), 3.2, bar_h, facecolor=FAMILY["vega"], edgecolor="none", zorder=3))
        c.text(7.0, cy, "看圖自主選框", size["label"], bounds=(5, y - 1, label_w + 2, y + pending_h))
        c.text((bounds[0] + bounds[2]) / 2, cy, pending["pending_text"], size["block"] - 1, weight=600, ha="center",
               bounds=bounds)
    return c


# --------------------------------------------------------------------------------------------- entry points
def build_canvases(data: dict[str, Any], vega: dict[str, Any] | None) -> dict[str, Canvas]:
    state = vega["state_text"] if vega else "（實驗中）"
    return {
        "fig9_system_architecture": architecture("poster", state),
        "fig9_system_architecture_wide": architecture("wide", state),
        "fig10_decision_flow": decision_flow("poster", state),
        "fig10_decision_flow_wide": decision_flow("wide", state),
        "fig11_scenario_types": scenario_types(data["scenarios"]),
        "fig12_hard_case_summary": rule_gap_chart(data, vega),
        "fig12_hard_case_summary_wide": summary_chart(data, vega),
    }


def build_all(summary_path: Path, out_dir: Path, vega_path: Path | None) -> tuple[list[Path], dict[str, Any]]:
    data = validate_summary(json.loads(summary_path.read_text(encoding="utf-8")))
    vega = load_vega(vega_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    problems: dict[str, list[str]] = {}
    with matplotlib.rc_context(_rc()):
        for stem, canvas in build_canvases(data, vega).items():
            found = canvas.violations()
            if found:
                problems[stem] = found
            paths.extend(canvas.save(out_dir, stem))
    meta = {"vega_status": "AVAILABLE" if vega else "PENDING", "layout_problems": problems,
            "reference_font_installed": REFERENCE_FONT in installed_fonts()}
    return paths, meta
