"""Compare SMAA blend-weight scheduling without changing AA quality."""
import argparse
from pathlib import Path
import tempfile

import numpy as np

from spatial.aa_experiment import Bench, clip_frames, raster
from spatial.sharpen_ab import save_csv


def patterns():
    # Partial tiles, including an isolated edge crossing a dispatch boundary.
    flat = np.full((34, 38, 3), 24, np.uint8)
    sparse = flat.copy()
    sparse[3:31, 14:18] = 202
    y, x = np.ogrid[:800, :1280]
    grid = np.where(((x + y) // 3) % 2, 200, 37).astype(np.uint8)
    dense = np.repeat(grid[..., None], 3, axis=2)
    return flat, sparse, dense


def run(args, tmp):
    bench = Bench(args, tmp)
    module = bench.modules
    source = Path(__file__).with_name('smaa_experiment.comp').resolve()
    shaders = {'reference': module['weights']}
    for name, define in (('skip', 'SMAA_WEIGHTS_SKIP'), ('compact', 'SMAA_WEIGHTS_COMPACT')):
        shaders[name] = bench.compile_module(name, source, ('SMAA_WEIGHTS', define))
    clip = clip_frames(args.ffmpeg, args.clip, 1280, 800, 3, 0)
    flat, sparse, dense = patterns()
    scenes = {'flat-partial-tiles': (flat,), 'isolated-edges-partial-tiles': (sparse,),
              'dense-diagonals': (dense,) * 3, 'openarena': clip,
              'controlled': tuple(raster(1280, 800, i, (0.5,)) for i in range(3))}
    rows = []
    modes = tuple(shaders)
    for scene, frames in scenes.items():
        for frame, image in enumerate(frames):
            baseline = None
            # Guided sharpening also consumes the weights, independent of blending.
            offset = frame % len(modes)
            for name in modes[offset:] + modes[:offset]:
                stages = [('edge', module['edge']), ('weights', shaders[name]), ('blend', module['blend']),
                          ('scale', module['scale']), ('postmask', module['postmask'])]
                result, ms = bench.run_chain(image, stages)
                if baseline is None:
                    baseline = result
                elif not np.array_equal(baseline, result):
                    raise RuntimeError(f'{scene} frame {frame}: {name} changed output')
                rows.append((scene, frame, name, image.shape[1], image.shape[0], ms))
        print(f'{scene}: {len(frames)} frames identical', flush=True)
    save_csv(args.output, ('scene', 'frame', 'variant', 'input_width', 'input_height', 'gpu_ms'), rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('weights', 'headers', 'smaa', 'bench', 'clip', 'output'):
        parser.add_argument(name, type=lambda value: Path(value).resolve())
    parser.add_argument('--windows', action='store_true')
    parser.add_argument('--ffmpeg', default='ffmpeg')
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        run(args, Path(tmp))


if __name__ == '__main__':
    main()
