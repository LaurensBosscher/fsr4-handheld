#!/usr/bin/env python3
"""Compare spatial filters on consecutive decoded RGB24 frames (no frame skipping)."""
import argparse
import csv
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from kit.fsr1 import fsr1
from kit.score import ssim
from spatial.experiment import cubic, to_u8
from spatial.learned import LUMA, predict
from spatial.score_frames import RATIOS, reduce_axis


def measure(path, width, height, phase, denominator, weights):
    shape = (height,width,3)
    if path.stat().st_size % (width*height*3):
        raise ValueError(f'{path}: size is not a whole number of {width}x{height} RGB24 frames')
    frames = np.memmap(path,mode='r',dtype=np.uint8).reshape(-1,*shape)
    if len(frames)<2:
        raise ValueError(f'{path}: need at least two consecutive frames')
    names = ('fsr-weak','lanczos','phase','hard','soft')
    prev, stats, deltas = {}, dict.fromkeys(names,0.), dict.fromkeys(names,0.)
    phases,routed = weights
    for rgb in frames:
        truth = rgb.astype(np.float32) @ (LUMA / 255)
        low = reduce_axis(reduce_axis(rgb.astype(np.float32),phase,denominator,0),phase,denominator,1)
        low = np.rint(low).astype(np.uint8)
        lo = low.astype(np.float32)/255
        _,base = cubic(lo,(height,width))
        outputs = [to_u8(fsr1(lo,(height,width),sharpness=1)),
                   np.asarray(Image.fromarray(low).resize((width,height),Image.Resampling.LANCZOS))]
        for table,prior in ((phases,None),(routed,None),(routed,phases)):
            dst = np.empty_like(rgb)
            for ys,data in predict(lo,base,phase,table,prior=prior):
                dst[ys] = to_u8(data)
            outputs.append(dst)
        for name, output in zip(names,outputs):
            luma = output.astype(np.float32) @ (LUMA/255)
            stats[name] += ssim(truth.astype(float),luma.astype(float))
            error = (luma-truth)[8:-8,8:-8]
            if name in prev:
                deltas[name] += float(np.mean((error-prev[name])**2))
            prev[name] = error
    for name in names:
        yield path.stem,len(frames),name,stats[name]/len(frames),255*np.sqrt(deltas[name]/(len(frames)-1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('clips',nargs='+',type=Path,help='RGB24 files with identical dimensions')
    parser.add_argument('--size',nargs=2,type=int,metavar=('W','H'),required=True)
    parser.add_argument('--scale',choices=RATIOS,required=True)
    parser.add_argument('--weights',type=Path,required=True,help='both learned tables (.npy)')
    args = parser.parse_args()
    w,h = args.size
    phase,den = RATIOS[args.scale]
    if min(w,h)<=16 or w%phase or h%phase:
        parser.error(f'dimensions must exceed 16 and be divisible by {phase}')
    weights = np.load(args.weights,allow_pickle=False)
    if weights.shape != (2,phase**2*9,16) or not np.isfinite(weights).all():
        parser.error('weights do not match scale')
    writer = csv.writer(sys.stdout)
    writer.writerow(('clip','frames','method','ssim','delta_rms_8bit'))
    for path in args.clips:
        writer.writerows(measure(path,w,h,phase,den,weights))


if __name__=='__main__':
    main()
