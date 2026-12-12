"""Generate the two-threshold #948 briefing figure from the aggregate JSON."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use('Agg')

import matplotlib.pyplot as plt


ARM_LABELS = {
    'local': 'Re-ID only',
    'local_dt': 'Re-ID + DT',
    'openai': 'Re-ID + OpenAI',
    'openai_dt': 'Re-ID + OpenAI + DT',
}
COLORS = ('#65758B', '#1C7A87', '#6757A0', '#146748')
INK = '#14253F'


def draw_panel(ax, table, metric, limit, show_labels):
    for y, (arm, color) in enumerate(zip(ARM_LABELS, COLORS)):
        point = table[arm]['metrics_pct'][metric]
        low, high = table[arm]['ci95_pct'][metric]
        ax.hlines(y, low, high, color=color, linewidth=2.5, zorder=2)
        ax.scatter(point, y, color=color, s=55, zorder=3)
        ax.text(high + 1.1, y, f'{point:.1f}%', color=INK, va='center', fontsize=10, weight='bold')
    ax.set_xlim(0, limit)
    ax.set_ylim(3.6, -0.6)
    ax.set_yticks(range(len(ARM_LABELS)), list(ARM_LABELS.values()) if show_labels else [])
    ax.set_axisbelow(True)
    ax.grid(axis='x', color='#E4E9F0')
    ax.tick_params(axis='both', labelcolor=INK, length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)


def render(report, stem):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'svg.hashsalt': 'tracker-agent-dt',
                         'figure.facecolor': '#FFFFFF', 'axes.facecolor': '#F7F9FC'})
    fig, axes = plt.subplots(2, 2, figsize=(13, 7.25))
    fig.subplots_adjust(left=0.19, right=0.97, bottom=0.16, top=0.78, hspace=0.53, wspace=0.16)
    for row, tau in enumerate(('0.2', '0.5')):
        table = report['cells'][tau]
        draw_panel(axes[row, 0], table, 'follow_pct', 108, True)
        draw_panel(axes[row, 1], table, 'all_wrong_lock_pct', 30, False)
        axes[row, 0].set_title(f'Display threshold τ = {tau}', loc='left', color=INK, weight='bold', pad=12)
        axes[row, 0].set_xticks(range(0, 101, 20))
        axes[row, 1].set_xticks(range(0, 26, 5))
        axes[row, 0].set_xlabel('Correct follow / visible time (%)', color=INK)
        axes[row, 1].set_xlabel('Wrong lock / all time (%)', color=INK)

    fig.text(0.045, 0.935, 'What do OpenAI replies and the Digital Twin each change?',
             size=21, color=INK, weight='bold')
    fig.text(0.045, 0.887, 'Same tracker, OSNet-AIN scores, candidate questions and recorded OpenAI reply timings',
             size=12, color='#405570')
    refs = report['historical_references']
    ref_line = '    •    '.join(
        f"{'Baseline' if label == 'B1' else label}: {data['metrics_pct']['follow_pct']:.1f}% follow, "
        f"{data['metrics_pct']['all_wrong_lock_pct']:.1f}% wrong lock" for label, data in refs.items())
    fig.text(0.045, 0.087, f'Historical references   {ref_line}', size=10, color=INK)
    fig.text(0.045, 0.049, '28 synthetic segments  •  16 families  •  95% family bootstrap intervals  •  No new API calls',
             size=9.5, color='#405570')
    stem.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(stem.with_suffix('.png'), dpi=180, metadata={'Software': 'Matplotlib'})
    svg = stem.with_suffix('.svg')
    fig.savefig(svg, metadata={'Date': None})
    plt.close(fig)
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines()) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('summary', type=Path)
    parser.add_argument('output_stem', type=Path)
    args = parser.parse_args()
    render(json.loads(args.summary.read_bytes()), args.output_stem)


if __name__ == '__main__':
    main()
