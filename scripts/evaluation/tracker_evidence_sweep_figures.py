"""#884: figures of the evidence-channel sweep (one-dimensional axes, operating-range maps A / B / C). Every title and legend says
SIMULATED EVIDENCE CHANNEL, NOT MODEL CAPABILITY. Reads only ``summary.json`` and ``cells.json`` content (no GT)."""
from __future__ import annotations

from pathlib import Path

DISCLAIMER = '模擬證據通道，不是模型能力'
LABEL = {'auc': 'AUC', 'coverage': '覆蓋率', 'lat_p50_s': '延遲 p50（s）', 'lat_ratio': '延遲 p95／p50', 'ece': 'ECE', 'consistency': '順序一致率',
         'kappa': 'κ'}
B1_FOLLOW, C3_LINE, B1_ERR_S = 75.34, 73.34, 247.4
REF = (('N1', 42.20, '#888'), ('N3', 51.54, '#c06'), ('N3-oracle', 53.85, '#a60'), ('N3-oracle-full', 75.72, '#060'))


def _fonts(plt):
    from matplotlib import font_manager as fm
    have = {f.name for f in fm.fontManager.ttflist}
    for name in ('PingFang TC', 'PingFang HK', 'Heiti TC', 'Arial Unicode MS', 'Noto Sans CJK TC', 'Songti SC'):
        if name in have:
            plt.rcParams['font.sans-serif'] = [name] + plt.rcParams['font.sans-serif']
            break
    plt.rcParams['axes.unicode_minus'] = False


def make_figures(out: Path, summary: dict, cells: dict) -> list[str]:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    _fonts(plt)
    plt.rcParams['svg.hashsalt'] = 'evidence-sweep-884'          # fixed salt and no date: the SVG text is reproducible given the same matplotlib and fonts
    out.mkdir(parents=True, exist_ok=True)
    files = []

    def save(fig, name):
        for ext in ('png', 'svg'):
            fig.savefig(out / f'{name}.{ext}', dpi=150, bbox_inches='tight', metadata={'Date': None} if ext == 'svg' else {'Software': None})
            files.append(f'{name}.{ext}')
        plt.close(fig)

    # ---- one-dimensional axes, one figure per side
    for side, title in (('R0', '從 R0（N5／N3 實測設定）只改一個量'), ('S', '從 S（品質同 N5、覆蓋 1.0、延遲 0）只劣化一個量')):
        axes = [(k.split(':')[1], v) for k, v in summary['axes'].items() if k.startswith(side + ':')]
        fig, ax = plt.subplots(2, len(axes), figsize=(3.3 * len(axes), 6.4), squeeze=False)
        for j, (axis, doc) in enumerate(axes):
            pts = [p for p in doc['points'] if p['status'] == 'RUN']
            top, bot = ax[0][j], ax[1][j]
            xs = [p['value'] for p in pts]
            fr = [p['follow_rate'] * 100 for p in pts]
            ci = [cells[p['cell']]['intervals_family_bootstrap']['follow_rate'] for p in pts]
            er = [p['wrong_plus_false_lock_s'] for p in pts]
            eci = [cells[p['cell']]['intervals_family_bootstrap']['wrong_plus_false_lock_s'] for p in pts]
            top.fill_between(xs, [c[0] * 100 for c in ci], [c[1] * 100 for c in ci], color='#4c78a8', alpha=0.18, lw=0)
            top.plot(xs, fr, '-', color='#4c78a8', lw=1.4)
            bot.fill_between(xs, [c[0] for c in eci], [c[1] for c in eci], color='#e45756', alpha=0.18, lw=0)
            bot.plot(xs, er, '-', color='#e45756', lw=1.4)
            for p, f, e in zip(pts, fr, er):
                style = dict(marker='*', ms=13, color='#2a9d3a') if p['safe_feasible'] else \
                    dict(marker='o', ms=8, color='#2a9d3a') if p['feasible'] else dict(marker='o', ms=5, mfc='white', color='#555')
                top.plot([p['value']], [f], ls='', **style)
                bot.plot([p['value']], [e], ls='', **style)
            for p in doc['points']:
                if p['status'] != 'RUN':
                    top.axvline(p['value'], color='#999', ls=':', lw=1)
                    top.text(p['value'], 45, 'INFEASIBLE', rotation=90, va='bottom', ha='right', fontsize=7, color='#666')
            top.axhline(B1_FOLLOW, color='k', lw=1)
            top.axhline(C3_LINE, color='k', lw=0.8, ls=':')
            for name, v, c in REF:
                top.axhline(v, color=c, lw=0.8, ls='--')
            bot.axhline(B1_ERR_S, color='k', lw=1)
            top.set_title(LABEL.get(axis, axis), fontsize=10)
            top.set_ylim(30, 90)
            bot.set_ylim(0, max(400, max(eci_ for c in eci for eci_ in c if eci_ is not None) * 1.05))
            bot.set_xlabel(LABEL.get(axis, axis), fontsize=8)
            if j == 0:
                top.set_ylabel('跟對率 %（含 16 家族 95% 區間）')
                bot.set_ylabel('錯人＋盲區誤鎖（秒）')
        handles = [plt.Line2D([], [], color='k', lw=1, label=f'Baseline {B1_FOLLOW}%'), plt.Line2D([], [], color='k', lw=0.8, ls=':', label=f'C3 門檻 {C3_LINE}%')]
        handles += [plt.Line2D([], [], color=c, lw=0.8, ls='--', label=f'{n} {v}%（已發布）') for n, v, c in REF]
        handles += [plt.Line2D([], [], marker='*', ls='', color='#2a9d3a', ms=11, label='安全可行'), plt.Line2D([], [], marker='o', ls='', color='#2a9d3a', label='可行'),
                    plt.Line2D([], [], marker='o', ls='', mfc='white', color='#555', ms=5, label='未過')]
        fig.legend(handles=handles, loc='lower center', ncol=5, fontsize=8, frameon=False, bbox_to_anchor=(0.5, -0.04))
        fig.suptitle(f'{title}｜{DISCLAIMER}', fontsize=12)
        fig.tight_layout(rect=(0, 0.03, 1, 0.96))
        save(fig, f'one_d_{side}')

    # ---- maps
    for name, m in summary['maps'].items():
        xs, ys = m['x_values'], m['y_values']
        fig, ax = plt.subplots(figsize=(6.6, 5.4))
        vals = [[c['follow_rate'] * 100 if c else float('nan') for c in row] for row in m['cells']]
        im = ax.imshow(vals, origin='lower', cmap='viridis', vmin=40, vmax=80, aspect='auto')
        for i, row in enumerate(m['cells']):
            for j, c in enumerate(row):
                if c is None:
                    ax.add_patch(Rectangle((j - .5, i - .5), 1, 1, fill=False, hatch='///', ec='#999'))
                    continue
                ax.text(j, i, f"{c['follow_rate'] * 100:.1f}" + ('†' if c['below_N3_coverage_gate'] else ''), ha='center', va='center',
                        color='w' if c['follow_rate'] * 100 < 62 else 'k', fontsize=9)
                if c['feasible']:
                    ax.add_patch(Rectangle((j - .5, i - .5), 1, 1, fill=False, ec='#ff3b30', lw=3))
                if c['safe_feasible']:
                    ax.add_patch(Rectangle((j - .38, i - .38), .76, .76, fill=False, ec='#ff3b30', lw=1.5))
        ax.set_xticks(range(len(xs)), [str(x) for x in xs])
        ax.set_yticks(range(len(ys)), [str(y) for y in ys])
        ax.set_xlabel(LABEL.get(m['x'], m['x']))
        ax.set_ylabel(LABEL.get(m['y'], m['y']))
        fixed = '，'.join(f"{LABEL.get(k, k)}={v}" for k, v in m['fixed'].items())
        ax.set_title(f"地圖 {name}：跟對率 %（粗紅框＝可行，雙框＝安全可行，† 覆蓋<0.5，斜線＝INFEASIBLE）\n固定：{fixed}｜{DISCLAIMER}", fontsize=9)
        fig.colorbar(im, ax=ax, label=f'跟對率 %（Baseline {B1_FOLLOW}%）')
        save(fig, f'map_{name}')
    return files
