"""Plot the Ayaneo optimization frontier from a single paired confirmation run."""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from spatial.rdna_ab import CONTROL
from tools.spatial_pareto import frontier


LABELS = {
    'fsr1': 'FSR 1 + RCAS', 'mako': 'MAKO FP16', 'ls1': 'LS1 Performance (setting 0)',
    'cross12': 'Cross12 + RCAS', 'off': 'SMAA → Cross12, sharpening off',
    'plain': 'SMAA → Cross12 → RCAS', 'guided': 'SMAA → Cross12 → guided RCAS',
    'fold': 'SMAA → folded Cross12', 'pair': 'SMAA → phase-paired Cross12',
    'pair-fold': 'SMAA → folded phase-paired Cross12', 'fused': 'Fused SMAA blend + Cross12',
    'skip': 'SMAA direct edge skip → Cross12', 'wave32': 'SMAA wave32 → Cross12',
    'wave64': 'SMAA wave64 → Cross12', 'compact8-wave32': 'SMAA compact 8×8 wave32 → Cross12',
    'compact8-wave64': 'SMAA compact 8×8 wave64 → Cross12',
    'skip8-wave32': 'SMAA direct skip 8×8 wave32 → Cross12',
    'short': 'SMAA short orthogonal search → Cross12',
    'pair-fold-plain': 'SMAA → phase-paired Cross12 → RCAS',
    'pair-fold-guided': 'SMAA → phase-paired Cross12 → guided RCAS',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('summary', type=Path)
    parser.add_argument('plot', type=Path)
    args = parser.parse_args()
    with args.summary.open(newline='') as f:
        samples = {(r['scene'], r['variant']): r for r in csv.DictReader(f)}
    candidates = [mode for mode in LABELS if ('controlled', mode) in samples]
    points = []
    for mode in candidates:
        a, b = (samples[scene, mode] for scene in ('controlled', 'openarena'))
        points.append((mode, float(a['gpu_ms']), float(a['rgb_rmse']), float(a['motion_rmse']),
                       float(b['gpu_ms']), float(b['p95_ms'])))
    control = frontier(row for row in points if row[0] in CONTROL)
    current = frontier(points)
    fig, ax = plt.subplots(figsize=(9.5, 5.5), layout='constrained')
    for variants, color, style, name in ((control, '#64748b', ':', 'Baseline frontier'),
                                          (current, '#00744c', '--', 'With optimized variants')):
        line = sorted((time, error) for mode, time, error, *_ in points if mode in variants)
        ax.plot(*zip(*line), color=color, linestyle=style, label=name)
    for index, (mode, time, error, *_) in enumerate(points, 1):
        ax.scatter(time, error, s=36, zorder=3, c='#00744c' if mode in current else '#475569')
        ax.annotate(str(index), (time, error), xytext=(0, 8 if index % 2 else -9), textcoords='offset points',
                    ha='center', va='center', fontsize=8)
    ax.set(title='Ayaneo 2: spatial upscaling quality vs. GPU time',
           xlabel='Controlled render GPU time (ms/frame, lower is better)',
           ylabel='Controlled RGB reconstruction error (RMSE, lower is better)')
    ax.margins(x=.10, y=.14)
    ax.grid(alpha=.2)
    ax.legend(loc='upper right', frameon=False)
    ax.text(.99, .02, 'Radeon 680M · 1280×800 → 1920×1200 · battery', transform=ax.transAxes,
            ha='right', va='bottom', color='#475569', fontsize=8)
    fig.savefig(args.plot, dpi=150, facecolor='white')
    plt.close(fig)
    print('| # | Pipeline | Controlled GPU ms ↓ | RGB RMSE ↓ | Motion error ↓ | OpenArena GPU ms ↓ | OpenArena p95 ↓ | Frontier |')
    print('|---:|---|---:|---:|---:|---:|---:|:---:|')
    for i, (mode, t, e, motion, game, p95) in enumerate(points, 1):
        print(f'| {i} | {LABELS[mode]} | {t:.3f} | {e:.3f} | {motion:.3f} | {game:.3f} | {p95:.3f} | {"Yes" if mode in current else "—"} |')


if __name__ == '__main__':
    main()
