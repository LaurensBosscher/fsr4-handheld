#!/usr/bin/env python3
"""Evaluate FSR 1 sharpening and cubic reconstruction on identical low-resolution inputs."""
import argparse
import csv
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from kit.fsr1 import easu, rcas
from kit.score import ssim
from spatial.score_frames import reduce_axis


def axis_taps(src, dst):
    p = (np.arange(dst, dtype=np.float32) + 0.5) * (src / dst) - 0.5
    base = np.floor(p)
    t = p - base
    t2, t3 = t * t, t * t * t
    weights = (-0.5 * t + t2 - 0.5 * t3, 1 - 2.5 * t2 + 1.5 * t3,
               0.5 * t + 2 * t2 - 1.5 * t3, -0.5 * t2 + 0.5 * t3)
    indices = np.clip(base.astype(np.intp)[:, None] + [-1, 0, 1, 2], 0, src - 1)
    return indices, weights


def cubic(src, size, extent=0.125):
    """Catmull–Rom, plus the same result with limited local overshoot.

    Bound uses the four central samples, extended by `extent` times their range.
    Constant regions remain constant. The bound is applied independently in RGB.
    """
    oh, ow = size
    h, w = src.shape[:2]
    xi, xw = axis_taps(w, ow)
    yi, yw = axis_taps(h, oh)
    horizontal = sum(src[:, xi[:, i]] * weight[None, :, None] for i, weight in enumerate(xw))
    raw = sum(horizontal[yi[:, i]] * weight[:, None, None] for i, weight in enumerate(yw))
    a, b = src[:, xi[:, 1]], src[:, xi[:, 2]]
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    lo = np.minimum(lo[yi[:, 1]], lo[yi[:, 2]])
    hi = np.maximum(hi[yi[:, 1]], hi[yi[:, 2]])
    margin = (hi - lo) * extent
    return raw, np.clip(raw, lo - margin, hi + margin)


def to_u8(a):
    return np.rint(np.clip(a, 0, 1) * 255).astype(np.uint8)


def compare(path, ratios):
    with Image.open(path) as im:
        ref = np.asarray(im.convert('RGB'))
    coeff = np.array([0.2126, 0.7152, 0.0722]) / 255
    for n, d in ratios:
        h, w = (v // n * n for v in ref.shape[:2])
        # Crop at most two edge pixels to preserve exact 3:2 or 2:1 alignment.
        rgb = ref[:h, :w]
        truth = rgb @ coeff
        low = np.rint(reduce_axis(reduce_axis(rgb.astype(np.float32), n, d, 0), n, d, 1)).astype(np.uint8)
        img = Image.fromarray(low)
        src = low.astype(np.float32) / 255
        e = to_u8(easu(src, (h, w)))
        raw, bounded = cubic(src, (h, w))
        variants = [
            ('lanczos', np.asarray(img.resize((w, h), Image.Resampling.LANCZOS))),
            ('cubic', to_u8(raw)), ('bounded-cubic', to_u8(bounded)), ('easu', e),
        ]
        variants.extend((f'rcas-{s:g}', to_u8(rcas(e / 255., s))) for s in (0.1, 1, 2, 3))
        for name, output in variants:
            luma = output @ coeff
            delta = (truth - luma)[8:-8, 8:-8]
            mse = np.mean(delta * delta)
            psnr = -10 * np.log10(mse) if mse else np.inf
            yield n / d, name, f'{psnr:.4f}', f'{ssim(truth, luma):.6f}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frames', nargs='+', type=Path)
    parser.add_argument('--scale', choices=['1.5', '2'], action='append')
    args = parser.parse_args()
    ratios = {'1.5': (3, 2), '2': (2, 1)}
    writer = csv.writer(sys.stdout)
    writer.writerow(('frame', 'scale', 'method', 'psnr', 'ssim'))
    for path in args.frames:
        for row in compare(path, [ratios[s] for s in (args.scale or ratios)]):
            writer.writerow((path, *row))


if __name__ == '__main__':
    main()
