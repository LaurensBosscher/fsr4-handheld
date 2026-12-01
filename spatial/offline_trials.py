"""Build and render isolated spatial A/B experiments into output/."""
import argparse
import csv
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image

from spatial.experiment import cubic
from spatial.fused import reduced
from spatial.learned import LUMA, blocks, gpu_weights


# Clip, timestamp, and comparison grid. Never enlarge the source reference.
TITLE = {
    'openarena': ('OpenArena_0.8.8_gameplay.webm', '30', 960, 540),
    'veloren': ('Gameplay_Veloren_2023.02.09_-_16.21.21.06.webm', '5', 1920, 1080),
    'oxenfree': ('oxenfree/source.mp4', '12', 1920, 1200),
}
VARIANTS = {'baseline': (), 'paired-render': (), 'selective-detail': ('SELECTIVE_DETAIL',),
            'chroma-detail': ('CHROMA_DETAIL',), 'one-pixel': ('ONE_PIXEL',),
            'tile-reuse': ('REUSE_TILE',), 'cross12': ('CROSS12',)}
CORNERS = [0, 3, 12, 15]
NEIGHBORS = [1, 2, 13, 14]


def scene(w, h, tick, aa):
    # Evaluate the same perspective scene on independent raster grids.
    y, x = np.ogrid[:h, :w]
    rgb = np.zeros((h, w, 3), np.float32)
    for sx, sy in aa:
        u = (x+sx)/w + tick*0.019
        v = (y+sy)/h
        z = 0.22/np.maximum(v-0.38, 0.03)
        grid = ((np.floor(12*(u-0.5)*z)+np.floor(4*z)) % 2)
        wall = ((np.floor(u*16 + v*2) % 2) == 0) & (v > 0.19) & (v < 0.74-0.4*(u % 0.25))
        bar = ((u*13+v*.75) % 1 < 0.032) & (v > 0.34) & (v < 0.78)
        stripe = ((u*16-v*12) % 1 < 0.065) & (v > 0.64)
        c = np.where(v > .38, 0.25+0.20*grid, 0.32+0.4*v)
        pixel = np.broadcast_to(c[..., None], rgb.shape).copy()
        pixel[wall] = (0.61, 0.32, 0.19)
        pixel[stripe] = (0.32, 0.54, 0.85)
        pixel[bar] = (0.15, 0.22, 0.28)
        rgb += pixel
    return np.rint(rgb*(255/len(aa))).astype(np.uint8)


def train():
    gram = np.repeat((0.25*np.eye(16))[None], 9, axis=0)
    rhs = np.zeros((9, 16))
    for tick in range(12):
        hi = scene(300, 180, tick, [(x,y) for x in (.125,.375,.625,.875) for y in (.125,.375,.625,.875)])
        lo = scene(200, 120, tick, [(.25,.25),(.75,.75)]).astype(np.float32)/255
        _, base = cubic(lo, hi.shape[:2])
        target = (hi.astype(np.float32)/255-base) @ LUMA
        for ys, taps, groups, _ in blocks(lo, hi.shape[:2], 3):
            for p in range(9):
                keep = groups == p*9
                x = taps[keep].astype(np.float64)
                y = target[ys][keep].clip(-.05,.05)
                gram[p] += x.T @ x
                rhs[p] += x.T @ y
    return np.linalg.solve(gram,rhs[...,None])[...,0].astype('<f4')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('clips','weights','headers','bench'):
        p.add_argument(name, type=Path)
    p.add_argument('--output', type=Path, default=Path('output'))
    p.add_argument('--ffmpeg', default='ffmpeg', help='decoder for the original source footage')
    p.add_argument('--software', action='store_true')
    args=p.parse_args()
    source=Path(__file__).with_name('scale.comp').resolve()
    env=dict(os.environ)
    if args.software:
        env['SPATIAL_ALLOW_CPU']='1'
    args.output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        baseline=gpu_weights(np.load(args.weights),'phase').astype('<f4')
        weights={'paired-render':train()}
        # Isolate the footprint change: fold omitted weights into their substituted taps.
        cross=baseline.copy()
        cross[:,NEIGHBORS]+=cross[:,CORNERS]
        cross[:,CORNERS]=0
        weights['cross12']=cross
        shaders={}
        for name, defines in VARIANTS.items():
            spv=tmp/f'{name}.spv'
            subprocess.run(['glslangValidator','-V','--target-env','vulkan1.2',f'-I{args.headers}',
                            '-DLEARNED=1','-DPHASE_ONLY=1','-DEXACT_PHASE=1',
                            *[f'-D{x}=1' for x in defines],source,'-o',spv],check=True,stdout=subprocess.DEVNULL)
            subprocess.run(['spirv-val','--target-env','vulkan1.2',spv],check=True)
            table=tmp/f'{name}.f32'
            weights.get(name,baseline).tofile(table)
            shaders[name]=(spv,table)
            (args.output/name).mkdir(exist_ok=True)
        inputs, references, bilinear = (args.output/name for name in ('input', 'reference', 'bilinear'))
        for folder in (inputs, references, bilinear):
            folder.mkdir(exist_ok=True)
        report=[]
        for title, (filename, seconds, w, h) in TITLE.items():
            frame = subprocess.check_output([
                args.ffmpeg, '-v', 'error', '-ss', seconds, '-i', args.clips/filename,
                '-frames:v', '1', '-vf', f'scale={w}:{h}:flags=area',
                '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1',
            ])
            if len(frame) != w*h*3:
                raise ValueError(f'{filename}: expected a {w}×{h} frame at {seconds}s, got {len(frame)} bytes')
            rgb = np.frombuffer(frame, np.uint8).reshape(h,w,3)
            low = Image.fromarray(reduced(rgb,3,2))
            low.save(inputs/f'{title}.png')
            linear = low.resize((w,h), Image.Resampling.BILINEAR)
            linear.save(bilinear/f'{title}.png')
            input_size, output_size = f'{low.width}x{low.height}', f'{w}x{h}'
            infile=tmp/'frame.rgba'
            infile.write_bytes(low.convert('RGBA').tobytes())
            ref=rgb.astype(np.float32)
            Image.fromarray(rgb).save(references/f'{title}.png')
            score = lambda image: float(np.sqrt(np.mean((image-ref)**2)))
            report.append((title,input_size,output_size,'bilinear','',score(np.asarray(linear))))
            for name,(spv,table) in shaders.items():
                outfile=tmp/'scaled.rgba'
                log=subprocess.check_output([args.bench.resolve(),infile,outfile,str(low.width),str(low.height),
                                             str(w),str(h),spv,'--phase-weights',table],env=env,text=True).strip()
                print(title,name,log,flush=True)
                out=np.fromfile(outfile,np.uint8).reshape(h,w,4)[...,:3]
                Image.fromarray(out).save(args.output/name/f'{title}.png')
                report.append((title,input_size,output_size,name,log,score(out)))
                if name == 'baseline':
                    control = out
                elif name in ('one-pixel','tile-reuse'):
                    worst = np.abs(out.astype(np.int16)-control).max()
                    if worst>1:
                        raise RuntimeError(f'{title}: {name} differs from baseline by {worst}')
        with (args.output/'results.csv').open('w',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(('frame','input_size','output_size','experiment','vulkan_timing','rgb_rmse_vs_reference'))
            writer.writerows(report)


if __name__=='__main__':
    main()
