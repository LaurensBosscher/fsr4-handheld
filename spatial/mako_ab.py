"""Benchmark pinned external MAKO against FSR 1, Cross12 and SMAA variants."""
import argparse
import hashlib
from pathlib import Path
import re
import tempfile

import numpy as np
from PIL import Image

from spatial.aa_experiment import Bench, MODES, clip_frames, raster
from spatial.sharpen_ab import EdgeMeasure, save_csv

MAKO_SHA256 = '2e4068f63bdc4ce90799015a45d090b68f6b101b9d8a624b978f994f11361720'
MAKO = ('mako-fp32', 'mako-fp16')
SAMPLES = (0.125, 0.375, 0.625, 0.875)


def mako_adapter(source, target):
    """Adapt only the bindings and parameters; keep the upstream 8×8 kernel."""
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MAKO_SHA256:
        raise ValueError('MAKO shader does not match the pinned upstream revision')
    text = re.sub(
        r'layout\(set = 0, binding = 0, std140\).*?binding = 32\) uniform texture2D sourceTexture;',
        'layout(binding = 0) uniform sampler2D sourceTexture;\n'
        'layout(push_constant) uniform Constants { uvec4 con[4]; } pc;',
        raw.decode(), count=1, flags=re.S,
    )
    text = text.replace('sampler2D(sourceTexture, sourceSampler)', 'sourceTexture')
    text = text.replace('binding = 48', 'binding = 1')
    text = text.replace('parameters.sizes.xy', 'vec2(textureSize(sourceTexture, 0))')
    text = text.replace('parameters.sizes.zw', 'vec2(imageSize(outputImage))')
    text = text.replace('parameters.tuning.x', 'uintBitsToFloat(pc.con[3].w)')
    target.write_text(text)


class Experiment:
    def __init__(self, args, tmp):
        self.bench = Bench(args, tmp)
        self.easu = self.bench.compile_module('easu', Path(__file__).with_name('scale.comp').resolve(), ('EASU',))
        source = tmp / 'mako.comp'
        mako_adapter(args.mako, source)
        self.mako = {mode: self.bench.compile_module(mode, source, defines)
                     for mode, defines in zip(MAKO, ((), ('MAKO_SCALING_FP16',)), strict=True)}

    def run(self, low, mode, strength=None):
        if mode in self.mako:
            return self.bench.run_chain(low, [('scale', self.mako[mode])],
                                        {'SPATIAL_SCALE_TILE': '8', 'SPATIAL_SCALE_STRENGTH': str(strength)})
        if mode == 'fsr1':
            return self.bench.run_chain(low, [('scale', self.easu), ('post', self.bench.modules['post'])],
                                        {'SPATIAL_RCAS_STOPS': '0.1', 'SPATIAL_SCALE_EASU': '1'})
        return self.bench.render(low, MODES[mode])

    def calibrate(self, clip, output):
        # Use a reserved gameplay crop; target strong-edge contrast of Cross12 + RCAS.
        low = clip[0, 256:496, 448:832]
        baseline, _ = self.run(low, 'vanilla')
        edges = EdgeMeasure(baseline)
        sweep = (0., .25, .5, .75, 1.)
        rows, gains = [], {}
        for mode in MAKO:
            contrast = lambda gain: edges.score(self.run(low, mode, gain)[0])[0]
            ratios = [contrast(gain) for gain in sweep]
            rows.extend((mode, gain, ratio, False) for gain, ratio in zip(sweep, ratios, strict=True))
            candidates = [(abs(ratio-1), gain, ratio) for gain, ratio in zip(sweep, ratios, strict=True)]
            for lo, hi, a, b in zip(sweep[:-1], sweep[1:], ratios[:-1], ratios[1:], strict=True):
                if a != b and min(a, b) <= 1 <= max(a, b):
                    gain = round(lo + (hi - lo) * (1 - a) / (b - a), 4)
                    ratio = contrast(gain)
                    candidates.append((abs(ratio-1), gain, ratio))
            _, gain, ratio = min(candidates)
            rows.append((mode, gain, ratio, True))
            gains[mode] = gain
            print(f'{mode}: strength {gain:.4f}, edge contrast vs Cross12 {ratio:.4f}', flush=True)
        save_csv(output / 'calibration.csv', ('variant', 'strength', 'contrast_vs_cross12', 'selected'), rows)
        return gains

    def evaluate(self, gains, clip, count, output):
        modes = tuple(['fsr1', *MODES, *MAKO])
        rows, previous = [], {}
        for dataset in ('controlled', 'openarena'):
            for frame in range(count):
                if dataset == 'controlled':
                    low = raster(1280, 800, frame, (0.5,))
                    ref = raster(1920, 1200, frame, SAMPLES)
                    edges = EdgeMeasure(ref)
                else:
                    low = clip[1 + frame]
                    ref = None
                # Rotate the mode order so a mode does not always run cold or last.
                offset = (frame + (dataset == 'openarena') * count) % len(modes)
                for mode in modes[offset:] + modes[:offset]:
                    image, ms = self.run(low, mode, gains.get(mode))
                    rmse = motion = contrast = ''
                    if ref is not None:
                        error = image.astype(np.float32) - ref
                        rmse = float(np.sqrt(np.mean(error**2)))
                        contrast = edges.score(image)[0]
                        if mode in previous:
                            motion = float(np.sqrt(np.mean((error - previous[mode])**2)))
                        previous[mode] = error
                    rows.append((dataset, frame, mode, ms, rmse, motion, contrast))
                    if frame < 3:
                        folder = output / 'frames' / dataset / mode
                        folder.mkdir(parents=True, exist_ok=True)
                        Image.fromarray(image).save(folder / f'{frame:03}.png')
                print(f'{dataset} {frame + 1}/{count}', flush=True)
        save_csv(output / 'paired.csv', ('dataset', 'frame', 'variant', 'gpu_ms', 'rgb_rmse',
                                         'frame_delta_error_rms', 'edge_contrast_ratio'), rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('weights', 'headers', 'smaa', 'bench', 'mako', 'clip', 'output'):
        parser.add_argument(name, type=lambda value: Path(value).resolve())
    parser.add_argument('--windows', action='store_true')
    parser.add_argument('--ffmpeg', default='ffmpeg')
    parser.add_argument('--frames', type=int, default=6)
    args = parser.parse_args()
    if args.frames < 2:
        parser.error('at least two frames are required to measure motion error')
    clip = clip_frames(args.ffmpeg, args.clip, 1280, 800, args.frames + 1, 0)
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        experiment = Experiment(args, Path(tmp))
        experiment.evaluate(experiment.calibrate(clip, args.output), clip, args.frames, args.output)


if __name__ == '__main__':
    main()
