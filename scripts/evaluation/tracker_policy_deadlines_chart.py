"""Render paired deadline lines from aggregate results only, without external fonts or libraries."""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
from xml.etree import ElementTree

LIMITS = (0.2, 1, 2, 3, 5, 10, 30)
MODES = ("live", "pause")
COLORS = {"live": "#006e60", "pause": "#ac4715"}
INK = "#123650"
MUTED = "#49637a"
PANELS = (
    ("recall_pct", "召回率", "%"),
    ("wrong_lock_pct", "鎖定錯誤率", "%"),
    ("false_alarm_pct", "誤報率", "%"),
    ("iou50_pct", "IoU ≥ 0.50 命中率", "%"),
    ("switch_n", "相符換鏡（共 32 次）", ""),
    ("reacquire_n", "成功重取（共 53 次）", ""),
    ("applied", "片內送達並採納（筆）", ""),
    ("expired", "超過時限（筆）", ""),
    ("missing", "缺少相符回答（筆）", ""),
    ("paired_switch_p50", "配對換鏡 p50（秒）", ""),
    ("paired_switch_p95", "配對換鏡 p95（秒）", ""),
    ("added_s", "額外停等總計（秒）", ""),
)


def axis(values, integer=False):
    lo, hi = min(values), max(values)
    for step in (
        0.1,
        0.2,
        0.25,
        0.5,
        1,
        2,
        3,
        4,
        5,
        10,
        15,
        20,
        25,
        30,
        40,
        50,
        75,
        100,
        150,
        200,
        250,
        300,
        400,
        500,
        750,
        1000,
    ):
        if integer and step < 1:
            continue
        bottom = max(0, math.floor((lo + hi) / 2 / step - 1.5) * step)
        if bottom <= lo and hi <= bottom + 4 * step:
            return bottom, step
    raise ValueError("Values outside chart range")


def render(rows):
    data = {(r["mode"], float(r["limit_s"])): r for r in rows}
    if len(rows) != 14 or set(data) != {(m, d) for m in MODES for d in LIMITS}:
        raise ValueError("An observation is required for every mode and deadline")
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="1450" '
        'viewBox="0 0 1500 1450" role="img" aria-labelledby="title desc">',
        '<title id="title">即時回溯和非即時停等在七個時限下的追蹤效果</title>',
        '<desc id="desc">同一批影片比較正確追蹤、錯鎖、誤報、框定位、'
        "換鏡、重取、回答覆蓋與等待。每條線連接同一模式的七項時限設定。</desc>",
        '<rect width="1500" height="1450" fill="white"/>',
        '<g font-family="Arial, PingFang TC, Microsoft JhengHei, Noto Sans CJK TC, sans-serif">',
    ]

    def text(x, y, value, size=20, color=INK, weight=400, align="start"):
        out.append(
            f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{color}" '
            f'font-weight="{weight}" text-anchor="{align}">{value}</text>'
        )

    def line(mode, points):
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        style = 'stroke-dasharray="8 5"' if mode == "pause" else ""
        out.append(
            f'<polyline points="{pts}" fill="none" stroke="{COLORS[mode]}" '
            f'stroke-width="3.8" stroke-linejoin="round" {style}/>'
        )

    def marker(mode, x, y):
        if mode == "live":
            out.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7.3" stroke="{COLORS[mode]}" '
                f'stroke-width="3.4" fill="white"/>'
            )
        else:
            out.append(
                f'<rect x="{x - 4.5:.1f}" y="{y - 4.5:.1f}" width="9" '
                f'height="9" fill="{COLORS[mode]}"/>'
            )

    text(40, 55, "即時回溯和非即時停等，哪種時限更合適？", 37, INK, 700)
    text(1460, 53, "同樣本探索", 23, COLORS["live"], 700, "end")
    text(
        42,
        99,
        "Qwen2.5-VL 7B  ·  優先沿用現用鏡頭  ·  28 段影片  ·  7,058 格  ·  每秒 5 格",
        23,
        MUTED,
    )
    for mode, x, title in (("live", 45, "即時回溯"), ("pause", 275, "非即時停等")):
        line(mode, [(x, 144), (x + 63, 144)])
        marker(mode, x + 31, 144)
        text(x + 80, 152, title, 23, COLORS[mode], 700)
    text(1460, 151, "橫軸為時限（秒），各測試值等距排列。", 21, MUTED, 400, "end")
    for i, (field, title, suffix) in enumerate(PANELS):
        x = 35 + 490 * (i % 3)
        y = 211 + 290 * (i // 3)
        text(x + 3, y, title, 24, INK, 700)
        values = {m: [float(data[m, d][field]) for d in LIMITS] for m in MODES}
        bottom, step = axis(values["live"] + values["pause"], not suffix and "秒" not in title)

        def yy(number, origin=y, base=bottom, unit=step):
            return origin + 213 - (number - base) / unit * 43

        for k in range(5):
            number = bottom + k * step
            position = yy(number)
            text(x + 67, position + 6, f"{number:g}{suffix}", 17, MUTED, 400, "end")
            out.append(
                f'<path d="M{x + 78} {position:.1f}h367" stroke="#d7e2e8" stroke-width="1.5"/>'
            )
        xx = [x + 90 + j * 57 for j in range(7)]
        for pos, d in zip(xx, LIMITS, strict=True):
            text(pos, y + 251, f"{d:g}", 19, MUTED, 400, "middle")
        for mode in MODES:
            line(mode, [(a, yy(b)) for a, b in zip(xx, values[mode], strict=True)])
        for mode in MODES:
            for a, b in zip(xx, values[mode], strict=True):
                marker(mode, a, yy(b))
    text(
        40,
        1380,
        "配對換鏡只計入同一時限下兩種模式都成功的事件，從交接開始計到換鏡顯示，含期間停等。",
        22,
        MUTED,
    )
    text(
        40,
        1420,
        "停等按同格最慢回答或時限計算，缺答時直接採用本機結果。"
        "3、5、10、30 秒各組在同模式下的軌跡相同。",
        22,
        MUTED,
    )
    out.append("</g></svg>")
    svg = "\n".join(out) + "\n"
    ElementTree.fromstring(svg)
    return svg


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.summary.open(encoding="utf-8") as f:
        svg = render(list(csv.DictReader(f)))
    with args.output.open("x", encoding="utf-8") as f:
        f.write(svg)
