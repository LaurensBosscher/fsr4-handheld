"""Replay the held-out 1.5× screenshot reconstruction and sharpening comparison."""
import argparse
from collections import defaultdict
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

from spatial.datasets import ROOT, check, rows
from spatial.sharpen_ab import EdgeMeasure, Render, reduced, save_csv

VARIANTS = {
    'bilinear': (None, None),
    'fsr1': ('fsr1', 0.1),
    'phase-fixed': ('phase', 0.1),
    'cross12-fixed': ('cross12', 0.1),
    'phase-matched': ('phase', 0.69),
    'cross12-matched': ('cross12', 0.777),
}
COLUMNS = ('title', 'screenshot', 'input', 'reference', 'variant', 'rcas_stops',
           'rgb_rmse', 'edge_contrast_ratio', 'edge_gradient_rmse')


def replay(path, variants, render):
    with Image.open(path) as image:
        ref = image.convert('RGB')
    if ref.size == (3840, 2160):
        ref = ref.resize((1920, 1080), Image.Resampling.BOX)
    w, h = ref.width // 3 * 3, ref.height // 3 * 3
    ref = ref.crop((0, 0, w, h))
    low = Image.fromarray(reduced(np.asarray(ref), 3, 2))
    if render is not None:
        render.input(low)
    sy, sx = h // 12, w // 12
    region = np.s_[sy:-sy, sx:-sx]
    center = np.asarray(ref)[region].astype(np.float32)
    edges = EdgeMeasure(center)
    for variant in variants:
        mode, stops = VARIANTS[variant]
        if mode is None:
            rgb = np.asarray(low.resize(ref.size, Image.Resampling.BILINEAR))
        else:
            rgb, _ = render.run(mode, stops)
        sample = rgb[region]
        yield (path.parent.name, path.name, f'{low.width}x{low.height}', f'{w}x{h}',
               variant, stops, float(np.sqrt(np.mean((sample - center)**2))),
               *edges.score(sample))


def main():
    entries = sorted(rows('screenshots.tsv'), key=lambda r: (r['title'], r['filename']))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--screenshots', type=Path, default=ROOT/'.cache/ls1/screenshots/public')
    parser.add_argument('--title', choices=sorted({r['title'] for r in entries}))
    parser.add_argument('--variants', nargs='+', choices=VARIANTS, default=tuple(VARIANTS))
    parser.add_argument('--bench', type=Path, help='native vk_bench, or vk_bench.exe with --windows')
    parser.add_argument('--headers', type=lambda p: Path(p).resolve(), help='Gamescope shader includes')
    parser.add_argument('--weights', type=Path, default=ROOT/'results/spatial/learned-1.5.npy')
    parser.add_argument('--windows', action='store_true')
    args = parser.parse_args()
    variants = tuple(dict.fromkeys(args.variants))
    needs_vulkan = any(mode != 'bilinear' for mode in variants)
    if needs_vulkan and (args.bench is None or args.headers is None):
        parser.error('--bench and --headers are required for Vulkan variants')
    paths = []
    for row in entries:
        if args.title is not None and row['title'] != args.title:
            continue
        path = args.screenshots / row['title'] / row['filename']
        valid, reason = check(path, int(row['bytes']), row['sha256'])
        if not valid:
            parser.error(f'{path}: {reason}; see spatial/datasets.py fetch screenshots')
        paths.append(path)

    results = []
    args.nis_headers = None
    with tempfile.TemporaryDirectory() as tmp:
        render = Render(args, Path(tmp)) if needs_vulkan else None
        for path in paths:
            results.extend(replay(path, variants, render))
    groups = defaultdict(list)
    for row in results:
        groups[row[0], row[4]].append(row[6:])
        groups['all', row[4]].append(row[6:])
    titles = [*sorted({row[0] for row in results}), 'all']
    summary = [(title, variant, len(group), *np.mean(group, axis=0))
               for title in titles for variant in variants
               if (group := groups[title, variant])]
    args.output.mkdir(parents=True, exist_ok=True)
    save_csv(args.output/'results.csv', COLUMNS, results)
    save_csv(args.output/'summary.csv', ('title', 'variant', 'count', *COLUMNS[6:]), summary)


if __name__ == '__main__':
    main()
