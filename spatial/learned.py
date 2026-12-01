#!/usr/bin/env python3
"""Fit 4x4 luma residual filters over bounded cubic, then score held-out images."""
import argparse
import csv
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from kit.score import ssim
from spatial.experiment import axis_taps, cubic, to_u8
from spatial.score_frames import RATIOS, reduce_axis

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
BUCKETS = 9
CAP = 0.05


def inputs(path, phase, denominator):
    with Image.open(path) as im:
        rgb = np.asarray(im.convert('RGB'))
    h, w = (v // phase * phase for v in rgb.shape[:2])
    rgb = rgb[:h, :w]
    lo = reduce_axis(reduce_axis(rgb.astype(np.float32), phase, denominator, 0), phase, denominator, 1)
    return rgb.astype(np.float32) / 255, np.rint(lo) / 255


def blocks(src, size, phase):
    """Yield 16 luma taps and the phase/direction/strength bucket for each output pixel."""
    h, w = size
    xi, _ = axis_taps(src.shape[1], w)
    yi, _ = axis_taps(src.shape[0], h)
    luma = src @ LUMA
    for y0 in range(0, h, 32):
        y1 = min(y0+32, h)
        taps = luma[yi[y0:y1, None, :, None], xi[None, :, None, :]].reshape(y1-y0, w, 16)
        a, b, c, d = (taps[..., i] for i in (5, 6, 9, 10))
        gx, gy = (b-a)+(d-c), (c-a)+(d-b)
        ax, ay = np.abs(gx), np.abs(gy)
        direction = np.where(ax > 2*ay, 0, np.where(ay > 2*ax, 1, np.where(gx*gy >= 0, 2, 3)))
        contrast = np.maximum(np.maximum(a,b),np.maximum(c,d)) - np.minimum(np.minimum(a,b),np.minimum(c,d))
        bucket = np.where(contrast < 0.015, 0, 1 + direction + 4*(contrast >= 0.09))
        group = ((np.arange(y0,y1)[:,None] % phase)*phase + np.arange(w)[None,:] % phase)*BUCKETS
        # Subtract the center before fitting: no learned DC shift, even on unseen flats.
        taps = taps - taps[..., 5, None]
        yield slice(y0,y1), taps, group, bucket


def fit(paths, phase, denominator):
    count = phase*phase*BUCKETS
    gram = np.zeros((count,16,16))
    target = np.zeros((count,16))
    for seed, path in enumerate(paths):
        hi, lo = inputs(path,phase,denominator)
        _, base = cubic(lo,hi.shape[:2])
        truth = (hi-base) @ LUMA
        rng = np.random.default_rng(seed)
        for ys, taps, groups, buckets in blocks(lo,hi.shape[:2],phase):
            # Bounded random sample so one 1080p screenshot cannot dominate training.
            select = rng.random(groups.shape) < min(1, 100000 / truth.size)
            ids = (groups+buckets)[select]
            x, y = taps[select].astype(np.float64), truth[ys][select].astype(np.float64)
            for group in np.unique(ids):
                mask = ids == group
                gx, gy = x[mask], y[mask]
                gram[group] += gx.T @ gx
                target[group] += gx.T @ gy
    eye = np.eye(16)
    weights = np.empty((2,count,16),dtype=np.float32)
    for i in range(0,count,BUCKETS):
        sl = slice(i,i+BUCKETS)
        prior = np.linalg.solve(gram[sl].sum(axis=0) + 0.25*eye,target[sl].sum(axis=0))
        weights[0,sl] = prior
        # Shrink each content bucket toward its phase-only prior when samples are sparse.
        weights[1,sl] = np.linalg.solve(gram[sl] + eye,(target[sl] + prior)[...,None])[...,0]
    return weights


def route_confidence(taps):
    a,b,c,d = (taps[..., i] for i in (5,6,9,10))
    ax,ay = np.abs((b-a)+(d-c)),np.abs((c-a)+(d-b))
    contrast = np.maximum(np.maximum(a,b),np.maximum(c,d))-np.minimum(np.minimum(a,b),np.minimum(c,d))
    direction = np.minimum(abs(ax-2*ay),abs(ay-2*ax))/np.maximum(ax+ay,1e-6)
    def smooth(x):
        t = np.clip(x,0,1)
        return t*t*(3-2*t)
    return smooth(direction/0.25)*smooth(abs(contrast-0.015)/0.015)*smooth(abs(contrast-0.09)/0.025)


def predict(lo, base, phase, weights, cap=CAP, *, prior=None):
    for ys, taps, ids, bucket in blocks(lo,base.shape[:2],phase):
        detail = np.einsum('ijk,ijk->ij',taps,weights[ids+bucket])
        if prior is not None:
            phase_detail = np.einsum('ijk,ijk->ij',taps,prior[ids])
            detail = phase_detail + (detail-phase_detail)*route_confidence(taps)
        yield ys, base[ys]+np.clip(detail,-cap,cap)[...,None]


def evaluate(path, phase, denominator, weights):
    hi, lo = inputs(path,phase,denominator)
    h,w = hi.shape[:2]
    _, base = cubic(lo,(h,w))
    truth = hi @ LUMA
    variants = [('bounded-cubic',to_u8(base)),
                ('lanczos',np.asarray(Image.fromarray(to_u8(lo)).resize((w,h),Image.Resampling.LANCZOS)))]
    for table, name in zip(weights,('phase','routed')):
        for cap in (0.025,CAP,0.1):
            dst = np.empty((h,w,3),dtype=np.uint8)
            for ys,rgb in predict(lo,base,phase,table,cap):
                dst[ys] = to_u8(rgb)
            variants.append((f'{name}-{cap:g}',dst))
    for name, rgb in variants:
        luma = rgb @ (LUMA / 255)
        err = (truth - luma)[8:-8,8:-8]
        mse = np.mean(err*err)
        yield name, f'{ssim(truth.astype(float),luma.astype(float)):.6f}', f'{-10*np.log10(mse) if mse else np.inf:.4f}'

def gpu_weights(table, variant):
    """Pack the table for the matching SPIR-V variant; keep phase priors contiguous."""
    phase, routed = table
    if variant == 'phase':
        return phase[::BUCKETS]
    if variant == 'soft':
        return np.concatenate((routed,phase[::BUCKETS]))
    return routed



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scale', choices=RATIOS, required=True)
    parser.add_argument('--train', nargs='+', type=Path, required=True)
    parser.add_argument('--test', nargs='+', type=Path, required=True)
    parser.add_argument('--weights', type=Path, required=True, help='write both phase and routed tables as float32 NumPy array')
    parser.add_argument('--gpu-weights', type=Path, help='write the routed table as raw little-endian floats for vk_bench')
    parser.add_argument('--gpu-variant', choices=('hard','phase','soft'), default='hard')
    args = parser.parse_args()
    if {p.resolve() for p in args.train} & {p.resolve() for p in args.test}:
        parser.error('training and test paths overlap')
    phase, denominator = RATIOS[args.scale]
    table = fit(args.train,phase,denominator)
    np.save(args.weights,table)
    if args.gpu_weights:
        gpu_weights(table,args.gpu_variant).astype('<f4', copy=False).tofile(args.gpu_weights)
    out = csv.writer(sys.stdout)
    out.writerow(('frame','scale','method','ssim','psnr'))
    for path in args.test:
        for result in evaluate(path,phase,denominator,table):
            out.writerow((path,args.scale,*result))


if __name__ == '__main__':
    main()
