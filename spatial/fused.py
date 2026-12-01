#!/usr/bin/env python3
"""Fit luma-only phase filters with separate blur and motion training ablations."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from spatial.experiment import cubic
from spatial.learned import LUMA, blocks
from spatial.score_frames import RATIOS, reduce_axis


def reduced(rgb, phase, denominator, soft=False):
    low = np.rint(reduce_axis(reduce_axis(rgb.astype(np.float32), phase, denominator, 0),
                              phase, denominator, 1)).astype(np.uint8)
    if soft:
        low = np.asarray(Image.fromarray(low).filter(ImageFilter.GaussianBlur(0.65)))
    return low


def samples(rgb, phase, denominator, fused):
    h, w = (d // phase * phase for d in rgb.shape[:2])
    rgb = rgb[:h, :w]
    ref = (rgb.astype(np.float32) / 255) @ LUMA
    if fused:
        # Ask for modest mid-frequency contrast, but don't reward a strong halo.
        p = np.pad(ref, 1, mode='edge')
        cross = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) * 0.25
        ref += np.clip((ref - cross) * 0.22, -0.012, 0.012)
    # Clip the target to the range the fused shader can actually emit.
    for soft in (False, True) if fused else (False,):
        lo = reduced(rgb, phase, denominator, soft).astype(np.float32) / 255
        _, base = cubic(lo, (h, w))
        target = ref - base @ LUMA
        rows = []
        # Sampling stride must be coprime to the number of phases.
        stride = 4 if phase == 3 else 3
        yy, xx = np.mgrid[8:h-8:stride, 8:w-8:stride]
        for ys, taps, _, _ in blocks(lo, (h, w), phase):
            sel = (yy[:, 0] >= ys.start) & (yy[:, 0] < ys.stop)
            y, x = yy[sel], xx[sel]
            t = taps[y-ys.start, x]
            r = target[y, x]
            if fused:
                by = ((2*y+1)*denominator-phase)//(2*phase)
                bx = ((2*x+1)*denominator-phase)//(2*phase)
                anchor = lo[by, bx] @ LUMA
                center = t[..., [5, 6, 9, 10]] + anchor[..., None]
                low, high = center.min(axis=-1), center.max(axis=-1)
                margin = np.minimum(0.025, (high-low) * 0.125)
                r = np.clip(ref[y, x], low-margin, high+margin) - (base[y, x] @ LUMA)
            rows.append(np.column_stack(((y % phase * phase + x % phase).ravel(),
                                         t.reshape(-1, 16), np.clip(r.ravel(), -0.05, 0.05))))
        yield np.concatenate(rows).astype(np.float64)


def fit(frames, phase, denominator, fused):
    gram = np.repeat((0.25*np.eye(16))[None], phase**2, axis=0)
    rhs = np.zeros((phase**2,16))
    prev = None

    def add(rows, scale, groups):
        for i in range(phase**2):
            m = rows[groups == i]
            x = m[:, :16]
            gram[i] += scale*(x.T @ x)
            rhs[i] += scale*(x.T @ m[:, 16])

    for rgb in frames:
        batch = list(samples(rgb, phase, denominator, fused))
        for j, data in enumerate(batch):
            groups = data[:, 0].astype(np.intp)
            rows = data[:, 1:]
            add(rows, 0.6 if j else 1.0, groups)
            if fused and prev is not None:
                # Fit changes in reconstruction error, not changes in output itself.
                add(rows-prev[j][:, 1:], 0.35, groups)
        prev = batch
    return np.linalg.solve(gram, rhs[..., None])[..., 0].astype('<f4')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('clip', type=Path, help='consecutive RGB24 training frames')
    parser.add_argument('--size', nargs=2, type=int, required=True, metavar=('W', 'H'))
    parser.add_argument('--scale', choices=RATIOS, required=True)
    parser.add_argument('--fused', action='store_true')
    parser.add_argument('--output', type=Path, required=True, help='raw little-endian phase weights')
    args = parser.parse_args()
    w, h = args.size
    phase, denominator = RATIOS[args.scale]
    if min(w, h) < 32:
        parser.error('training dimensions must be at least 32 pixels')
    frames = np.memmap(args.clip, dtype=np.uint8, mode='r').reshape(-1, h, w, 3)
    if len(frames) < 2:
        parser.error('need consecutive frames for training')
    fit(frames, phase, denominator, args.fused).tofile(args.output)


if __name__ == '__main__':
    main()
