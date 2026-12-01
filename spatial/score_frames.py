#!/usr/bin/env python3
"""Score matched spatial outputs against a native SDR PNG; no alignment or rescaling of outputs."""
import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image

from kit.fsr1 import upscale_uint8
from kit.score import ssim

RATIOS = {'1.25': (5, 4), '1.5': (3, 2), '2': (2, 1)}


def reduce_axis(a, numerator, denominator, axis):
    # Exact source-pixel overlap. Each aligned numerator block yields denominator samples.
    a = np.moveaxis(a, axis, 0)
    blocks = a.reshape(-1, numerator, *a.shape[1:])
    left = numerator*np.arange(denominator)[:, None]
    start = denominator*np.arange(numerator)
    overlap = np.maximum(0, np.minimum(left+numerator, start+denominator)-np.maximum(left, start))
    kernel = overlap.astype(a.dtype) / numerator
    reduced = np.einsum('bi...,oi->bo...', blocks, kernel).reshape(-1, *a.shape[1:])
    return np.moveaxis(reduced, 0, axis)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('native', type=Path)
    parser.add_argument('--scale', choices=RATIOS, default='1.5')
    parser.add_argument('--input-rgba', type=Path, help='save the reduced input for ls1.exe')
    parser.add_argument('--output', nargs=2, metavar=('LABEL', 'RGBA_FILE'), action='append', default=[])
    parser.add_argument('--sharpness', type=float, default=0.1, help='FSR 1 RCAS stops')
    args = parser.parse_args()
    native = np.asarray(Image.open(args.native).convert('RGB'))
    h, w = native.shape[:2]
    n, d = RATIOS[args.scale]
    if w % n or h % n or min(h, w) <= 16:
        parser.error(f'native dimensions must be divisible by {n} and greater than 16')
    low = reduce_axis(reduce_axis(native.astype(np.float32), n, d, 0), n, d, 1)
    low = Image.fromarray(np.rint(low).astype(np.uint8))
    if args.input_rgba:
        args.input_rgba.write_bytes(low.convert('RGBA').tobytes())
        print(f'input: {low.width}x{low.height}; output: {w}x{h}')
    coeff = np.array([0.2126, 0.7152, 0.0722]) / 255
    ref = native @ coeff

    def score(label, output):
        luma = output @ coeff
        mse = np.mean((ref[8:-8, 8:-8] - luma[8:-8, 8:-8]) ** 2)
        psnr = -10 * math.log10(mse) if mse else math.inf
        print(f'{label:16s} {psnr:8.3f} {ssim(ref, luma):8.5f}')

    print(f'{"Scaler":16s} {"PSNR":>8s} {"SSIM":>8s}')
    for method in (Image.Resampling.BILINEAR, Image.Resampling.BICUBIC, Image.Resampling.LANCZOS):
        score(method.name.lower(), np.asarray(low.resize((w, h), method)))
    score('FSR 1', upscale_uint8(np.asarray(low), (h, w), sharpness=args.sharpness))
    for label, filename in args.output:
        data = np.fromfile(filename, dtype=np.uint8)
        if data.size != h * w * 4:
            parser.error(f'{filename}: expected {h * w * 4} bytes of RGBA8 data')
        score(label, data.reshape(h, w, 4)[..., :3])


if __name__ == '__main__':
    main()
