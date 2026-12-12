#!/usr/bin/env python3
"""E8 Vega run figures from a Mac score folder (#811). Reads only the scorer outputs (E8_VEGA_RESULTS.json and its CSVs);
no GT, no recomputation of metrics.

  python scripts/evaluation/e8_vega_figures.py --score local/evidence/e8-vega-20261129/score-r1 \
      --out local/evidence/e8-vega-20261129/figures-r1 --label r1 --validity 部分有效

Writes per figure an SVG (glyph outlines) and a PNG:
- fig_e8v_cases: per-case follow rate and wrong-camera seconds, Vega 1 Hz vs Baseline at the same samples (two panels, one axis each);
- fig_e8v_e3c2_timeline: E3-C2 at 1 Hz, the displayed box's class for Baseline and Vega plus Vega's reply status;
- fig_e8v_latency: warm pipeline segments (p50 bar, p95 tick) and the end-to-end total.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

FONT_CANDIDATES = ['Noto Sans CJK TC', 'Noto Sans TC', 'PingFang TC', 'Heiti TC', 'Arial Unicode MS', 'DejaVu Sans']
INK, INK2, GRID = '#1f1f1e', '#5f5e5a', '#e4e3de'
BASELINE, VEGA = '#2a78d6', '#c94f7c'                      # report families: rule blue, Vega magenta (poster_figures.FAMILY)
CLASS_COLOR = {'CORRECT': '#1baf7a', 'WRONG_CAMERA': '#eb6834', 'WRONG_PERSON': '#eda100', 'LOST': '#8a8983',
               'FALSE_LOCK': '#e87ba4', 'BLIND_OK': '#d9d8d2', 'BLIND_HOLD': '#d9d8d2', 'MISLOCALIZED': '#6d5bd0'}
CLASS_ZH = {'CORRECT': '跟對', 'WRONG_CAMERA': '錯鏡', 'WRONG_PERSON': '同鏡錯人', 'LOST': '失聯', 'FALSE_LOCK': '誤報',
            'BLIND_OK': '盲區正確無框', 'BLIND_HOLD': '盲區沿用', 'MISLOCALIZED': '位置偏'}
STATUS_COLOR = {'OK': '#2a78d6', 'NOT_VISIBLE': '#8a8983', 'ABSTAIN': '#f4f3ee', 'INVALID_ID': '#e34948', 'ERROR': '#e34948',
                'EXPIRED': '#e34948'}
STATUS_ZH = {'OK': '選框', 'NOT_VISIBLE': '回 NOT_VISIBLE', 'ABSTAIN': '棄答（沿用上一框）', 'INVALID_ID': '無效 ID', 'ERROR': '錯誤',
             'EXPIRED': '逾期'}
SEG_ZH = {'grab_s': '取幀', 'wait_cams_s': '等鏡', 'decode_s': '解碼', 'detect_s': 'RT-DETR 偵測', 'candidates_s': '候選',
          'mosaic_s': '拼圖＋題目', 'queue_s': '排隊', 'vega_s': 'Vega 呼叫', 'validate_s': '驗證', 'apply_s': '套用'}


def setup() -> None:
    have = {f.name for f in font_manager.fontManager.ttflist}
    plt.rcParams.update({'font.family': [n for n in FONT_CANDIDATES if n in have][:1] or ['DejaVu Sans'], 'svg.fonttype': 'path', 'svg.hashsalt': 'e8-vega',
                         'axes.edgecolor': GRID, 'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK2,
                         'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 10})


def save(fig, out: Path, stem: str) -> list[Path]:
    paths = [out / f'{stem}.svg', out / f'{stem}.png']
    fig.savefig(paths[0], bbox_inches='tight', metadata={'Date': None})     # fixed salt, no date: reruns give identical SVGs
    # matplotlib leaves trailing spaces in SVG path data; strip them so the committed files pass `git diff --check`
    paths[0].write_text('\n'.join(ln.rstrip() for ln in paths[0].read_text().splitlines()) + '\n')
    fig.savefig(paths[1], dpi=200, bbox_inches='tight')
    plt.close(fig)
    return paths


def foot(fig, text: str) -> None:
    fig.text(0.01, -0.02, text, fontsize=8, color=INK2, ha='left', va='top')


def fig_cases(res: dict, out: Path, note: str) -> list[Path]:
    cases = list(res['per_case'])
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.4))
    panels = (('follow_rate', '召回率（1 Hz，目標可見樣本）', lambda v: f'{v:.2f}'),
              ('wrong_camera_s', '錯鏡秒數（1 Hz，每樣本 1 s）', lambda v: f'{v:.0f}'))
    for ax, (key, title, fmt) in zip(axes, panels):
        y = range(len(cases))
        for k, (g, color, lab) in enumerate((('B1_1HZ', BASELINE, 'Baseline（同時點）'), ('VEGA_1HZ', VEGA, 'Vega'))):
            vals = [res['per_case'][c]['scores'][g][key] for c in cases]
            pos = [i + (k - 0.5) * 0.36 for i in y]
            ax.barh(pos, vals, height=0.32, color=color, label=lab, edgecolor='white', linewidth=2)
            for p, v in zip(pos, vals):
                ax.text(v, p, ' ' + fmt(v), va='center', fontsize=8.5, color=INK)
        ax.set_yticks(list(y), cases)
        ax.invert_yaxis()
        ax.set_title(title, fontsize=10.5, color=INK, loc='left')
        ax.grid(axis='x', color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        if key == 'follow_rate':
            ax.set_xlim(0, 1.15)
    axes[0].legend(frameon=False, loc='upper right', fontsize=9)
    fig.suptitle('E8 Vega 視覺輪巡：逐案結果', x=0.01, ha='left', fontsize=12, color=INK)
    foot(fig, note)
    fig.tight_layout()
    return save(fig, out, 'fig_e8v_cases')


def fig_timeline(rows: list[dict], out: Path, note: str) -> list[Path]:
    t = [float(r['t_s']) for r in rows]
    fig, ax = plt.subplots(figsize=(9.6, 2.6))
    tracks = (('Baseline（同時點）', 'b1_class', CLASS_COLOR), ('Vega 顯示', 'vega_class', CLASS_COLOR),
              ('Vega 回覆', 'vega_status', STATUS_COLOR))
    for i, (lab, key, cmap) in enumerate(tracks):
        for x, r in zip(t, rows):
            v = r[key]
            ax.add_patch(plt.Rectangle((x - 0.5, i - 0.36), 0.92, 0.72, facecolor=cmap.get(v, '#ffffff'),
                                       edgecolor=INK2 if key == 'vega_status' and v == 'ABSTAIN' else 'none', linewidth=0.5,
                                       hatch='///' if key == 'vega_status' and v == 'ABSTAIN' else None))
    ax.set_xlim(min(t) - 1, max(t) + 1)
    ax.set_ylim(len(tracks) - 0.5, -0.5)
    ax.set_yticks(range(len(tracks)), [x[0] for x in tracks])
    ax.set_xlabel('來源時間（s）')
    ax.spines['left'].set_visible(False)
    seen = [c for c in CLASS_COLOR if any(r['b1_class'] == c or r['vega_class'] == c for r in rows)]
    st = [s for s in STATUS_COLOR if any(r['vega_status'] == s for r in rows)]
    handles = [Patch(facecolor=CLASS_COLOR[c], label=CLASS_ZH[c]) for c in seen]
    handles += [Patch(facecolor=STATUS_COLOR[s], edgecolor=INK2 if s == 'ABSTAIN' else 'none',
                      hatch='///' if s == 'ABSTAIN' else None, label=STATUS_ZH[s]) for s in st]
    ax.legend(handles=handles, frameon=False, ncol=min(6, len(handles)), fontsize=8.5, loc='upper left', bbox_to_anchor=(0, -0.48))
    fig.suptitle('E3-C2 時間線（1 Hz）：顯示框分類與 Vega 回覆', x=0.01, ha='left', fontsize=12, color=INK)
    foot(fig, note)
    fig.tight_layout()
    return save(fig, out, 'fig_e8v_e3c2_timeline')


def fig_latency(res: dict, out: Path, note: str) -> list[Path]:
    seg = res['latency']['segments']
    keys = [k for k in SEG_ZH if k in seg and (seg[k]['p95'] or 0) >= 0.001]
    p50 = [seg[k]['p50'] for k in keys] + [seg['end_to_end_s']['p50']]
    p95 = [seg[k]['p95'] for k in keys] + [seg['end_to_end_s']['p95']]
    labels = [SEG_ZH[k] for k in keys] + ['端到端']
    fig, ax = plt.subplots(figsize=(8.4, 0.42 * len(labels) + 1.2))
    y = range(len(labels))
    colors = [VEGA if k == 'vega_s' else BASELINE for k in keys] + [INK2]
    ax.barh(list(y), p50, height=0.55, color=colors, edgecolor='white', linewidth=2)
    ax.scatter(p95, list(y), marker='|', s=260, color=INK, linewidths=2, zorder=3)
    for i, (a, b) in enumerate(zip(p50, p95)):
        ax.text(max(a, b) + 0.012, i, f'p50 {a:.3f} / p95 {b:.3f} s', va='center', fontsize=8.5, color=INK)
    ax.axvline(1.0, color='#e34948', linewidth=1, linestyle='--')
    ax.text(1.0, -0.7, ' 1 s 預算', color='#e34948', fontsize=8.5, va='bottom')
    ax.set_yticks(list(y), labels)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.25)
    ax.set_xlabel('秒（長條＝暖機 p50，黑線＝p95）')
    ax.grid(axis='x', color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    lat = res['latency']
    gpu = lat.get('gpu') or ((res.get('run_notes') or {}).get('hardware') or {}).get('gpu_name') or 'GPU UNKNOWN'
    fig.suptitle(f"管線延遲分解（{gpu}，暖機 {lat.get('n_warm')} 輪，同程序 RT-DETR＋Vega）",
                 x=0.01, ha='left', fontsize=12, color=INK)
    foot(fig, note)
    fig.tight_layout()
    return save(fig, out, 'fig_e8v_latency')


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--score', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--label', default='r1')
    ap.add_argument('--validity', default='UNKNOWN')
    a = ap.parse_args(argv)
    setup()
    res = json.loads((a.score / 'E8_VEGA_RESULTS.json').read_text())
    rows = list(csv.DictReader((a.score / 'e3c2_timeline_1hz.csv').open()))
    a.out.mkdir(parents=True, exist_ok=True)
    note = (f"Vega {a.label}（效度：{a.validity}）；run zip SHA-256 {res['inputs']['run_sha256'][:12]}…；"
            f"評分器 {res['scorer_sha256'][:12]}…；身分 UNCONFIRMED；GT 只在 Mac 事後評分。")
    paths = fig_cases(res, a.out, note) + fig_timeline(rows, a.out, note) + (fig_latency(res, a.out, note) if res.get('latency') else [])
    for p in paths:
        print(p)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
