"""Plot paired spatial quality/time data and print the README table."""
import argparse
from collections import defaultdict
import csv
from pathlib import Path
from statistics import mean, median

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
LABEL = {
    'fsr1': 'FSR 1 + RCAS',
    'vanilla': 'Cross12 + RCAS',
    'directional': 'Cross12 + directional luma',
    'smaa-before': 'SMAA → Cross12 → RCAS',
    'smaa-guided': 'SMAA → Cross12 (RCAS inactive)',
    'smaa-after-scale': 'Cross12 → SMAA → RCAS',
    'smaa-last': 'Cross12 → RCAS → SMAA',
    'mako-fp32': 'MAKO FP32',
    'mako-fp16': 'MAKO FP16',
}


def points(path):
    groups = defaultdict(dict)
    with path.open(newline='') as source:
        for row in csv.DictReader(source):
            frame = int(row['frame'])
            group = groups[row['dataset'], row['variant']]
            if frame in group:
                raise ValueError(f'duplicate sample: {row}')
            group[frame] = row
    expected = {(dataset, mode) for dataset in ('controlled', 'openarena') for mode in LABEL}
    if groups.keys() != expected or len({tuple(sorted(g)) for g in groups.values()}) != 1:
        raise ValueError('expected the same frame indices for every mode and dataset')
    for mode in LABEL:
        controlled = groups['controlled', mode].values()
        gameplay = groups['openarena', mode].values()
        yield (mode, median(float(r['gpu_ms']) for r in controlled),
               mean(float(r['rgb_rmse']) for r in controlled),
               mean(float(r['frame_delta_error_rms']) for r in controlled if r['frame_delta_error_rms']),
               median(float(r['gpu_ms']) for r in gameplay))


def frontier(rows):
    result = set()
    best_time, best_error = float('inf'), float('inf')
    for mode, time, error, *_ in sorted(rows, key=lambda r: (r[1], r[2])):
        if error < best_error or (time, error) == (best_time, best_error):
            result.add(mode)
            best_time, best_error = time, error
    return result


def plot(rows, front, path):
    fig, ax = plt.subplots(figsize=(9.5, 5.0), layout='constrained')
    indices = {mode: i for i, mode in enumerate(LABEL, 1)}
    for mode, time, error, *_ in rows:
        color = '#00744c' if mode in front else '#475569'
        ax.scatter(time, error, s=145, c=color, edgecolors='white', linewidths=1,
                   zorder=3, marker='o' if mode in front else 's')
        ax.annotate(str(indices[mode]), (time, error), color='white', weight='bold',
                    ha='center', va='center', fontsize=8, zorder=4)
    line = sorted((time, error) for mode, time, error, *_ in rows if mode in front)
    ax.plot(*zip(*line), color='#00744c', linestyle='--', linewidth=1.5, label='Pareto frontier', zorder=2)
    ax.set(title='Spatial upscaling: picture error vs. GPU time', xlabel='GPU time (ms/frame, lower is better)',
           ylabel='RGB reconstruction error (RMSE, lower is better)')
    ax.grid(alpha=.2)
    ax.legend(loc='upper right', frameon=False)
    ax.margins(x=.09, y=.12)
    ax.text(.99, .02, 'Radeon 8060S · 1280×800 → 1920×1200 · controlled AA-off render',
            transform=ax.transAxes, ha='right', va='bottom', fontsize=8, color='#475569')
    fig.savefig(path, dpi=150, facecolor='white')
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=ROOT / 'results/spatial/paired.csv')
    parser.add_argument('--plot', type=Path, default=ROOT / 'docs/img/spatial-pareto.png')
    args = parser.parse_args()
    rows = list(points(args.results))
    front = frontier(rows)
    plot(rows, front, args.plot)
    print('| # | Pipeline | Controlled GPU ms ↓ | RGB RMSE ↓ | Motion error ↓ | OpenArena GPU ms ↓ | Pareto |')
    print('|---:|---|---:|---:|---:|---:|:---:|')
    for i, (mode, gpu, quality, motion, arena) in enumerate(rows, 1):
        print(f'| {i} | {LABEL[mode]} | {gpu:.3f} | {quality:.2f} | {motion:.2f} | {arena:.3f} | {"Yes" if mode in front else "—"} |')


if __name__ == '__main__':
    main()
