"""Compare FSR 1, Phase and Cross12 with fixed and edge-matched RCAS."""
import argparse
import csv
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw

from spatial.fused import reduced
from spatial.learned import LUMA, gpu_weights
from spatial.offline_trials import CORNERS, NEIGHBORS, TITLE


FIXED = 0.1
SWEEP = (FIXED, 0.5, 1.0, 2.0, 4.0, 8.0)
MODES = ('fsr1', 'phase', 'cross12')
CROP = (384, 216)
PAD = 8  # input rows; multiple of two preserves phase across packed frames
FPS = 24

POST_SWEEPS = {
    'rcas': (*SWEEP[:2], 0.69, *SWEEP[2:]),
    'directional': (0., 0.5, 1., 2., 4.),
    'nvsharpen': (0., 0.25, 0.5, 0.75, 1.),
}
POST_UNITS = {'rcas': 'RCAS stops', 'directional': 'luma gain', 'nvsharpen': 'NVIDIA slider'}

def save_csv(path, columns, rows):
    with path.open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)


def luminance(rgb):
    return np.asarray(rgb, dtype=np.float32) @ LUMA


def gradients(y):
    return np.hypot(y[..., 1:, 1:] - y[..., 1:, :-1], y[..., 1:, 1:] - y[..., :-1, 1:])


class EdgeMeasure:
    def __init__(self, ref):
        y = luminance(ref)[..., 8:-8, 8:-8]
        self.reference = gradients(y)
        self.mask = self.reference >= max(3, np.quantile(self.reference, 0.90))
        self.mean = self.reference[self.mask].mean()
        if not np.isfinite(self.mean):
            raise ValueError('reference has no usable edges')

    def score(self, image):
        grad = gradients(luminance(image)[..., 8:-8, 8:-8])
        selected = grad[self.mask]
        return float(selected.mean()/self.mean), float(np.sqrt(np.mean((selected-self.reference[self.mask])**2)))


def decode(args, scene, offset, count):
    file, seconds, w, h = TITLE[scene]
    cw, ch = CROP
    raw = subprocess.check_output([
        args.ffmpeg, '-v', 'error', '-ss', str(float(seconds)+offset), '-i', args.clips/file,
        '-vf', f'scale={w}:{h}:flags=area,crop={cw}:{ch},fps={FPS}',
        '-frames:v', str(count), '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1',
    ])
    if len(raw) != count*cw*ch*3:
        raise ValueError(f'{scene}: expected {count} decoded frames, got {len(raw)//(cw*ch*3)}')
    return np.frombuffer(raw, np.uint8).reshape(count,ch,cw,3)


def pack(frames):
    # Guard rows supply each shader the same edge samples as independent frames.
    low = np.stack([reduced(rgb,3,2) for rgb in frames])
    low = np.pad(low, ((0,0),(PAD,PAD),(0,0),(0,0)), mode='edge')
    return low.reshape(-1,low.shape[2],3)


def unpack(image, count):
    guard = PAD*3//2
    return image.reshape(count,CROP[1]+2*guard,CROP[0],3)[:,guard:-guard]


class Render:
    def __init__(self, args, tmp):
        self.args = args
        self.raw = tmp/'input.rgba'
        self.out = tmp/'output.rgba'
        source = Path(__file__).with_name('scale.comp').resolve()
        self.exe = args.bench.resolve()
        self.env = os.environ.copy()
        if args.windows:
            keys = ('SPATIAL_RCAS_STOPS','SPATIAL_POST_STRENGTH','SPATIAL_POST_TILE')
            self.env['WSLENV'] = ':'.join(filter(None, (self.env.get('WSLENV'), *keys)))
        phase = ('LEARNED', 'PHASE_ONLY', 'EXACT_PHASE')
        modules = {'rcas': ('RCAS',), 'phase': phase}
        if args.nis_headers:
            modules.update(directional=('RCAS_LUMA','RCAS_DIRECTIONAL'), nvsharpen=())
        else:
            modules.update(easu=('EASU',), cross12=(*phase,'CROSS12'))
        self.modules = {}
        for name, defines in modules.items():
            path = tmp/f'{name}.spv'
            shader_source = source.with_name('nvsharpen.comp') if name == 'nvsharpen' else source
            include = [f'-I{args.nis_headers}'] if name == 'nvsharpen' else []
            subprocess.run(['glslangValidator','-V','--target-env','vulkan1.2',f'-I{args.headers}',
                            *include,*[f'-D{x}=1' for x in defines],shader_source,'-o',path],
                           check=True,stdout=subprocess.DEVNULL)
            subprocess.run(['spirv-val','--target-env','vulkan1.2',path],check=True)
            self.modules[name] = self.path(path)
        base = gpu_weights(np.load(args.weights),'phase').astype('<f4')
        self.weights = {}
        for name in MODES[1:]:
            if name not in self.modules:
                continue
            path = tmp/f'{name}.f32'
            if name == 'cross12':
                base[:,NEIGHBORS] += base[:,CORNERS]
                base[:,CORNERS] = 0
            base.tofile(path)
            self.weights[name] = self.path(path)
        self.input_path, self.output_path = self.path(self.raw), self.path(self.out)

    def path(self, path):
        if self.args.windows:
            return subprocess.check_output(['wslpath','-wa',path],text=True).strip()
        return str(path)

    def input(self, low):
        self.w, self.h = low.size
        self.raw.write_bytes(low.convert('RGBA').tobytes())

    def run(self, mode, stops):
        w, h = self.w*3//2, self.h*3//2
        scaler = 'phase' if mode in POST_SWEEPS else mode
        shaders = ([self.modules['easu']] if scaler == 'fsr1' else
                   [self.modules[scaler],'--phase-weights',self.weights[scaler]])
        post = mode if mode in POST_SWEEPS else 'rcas'
        env = {**self.env, 'SPATIAL_RCAS_STOPS': str(stops if post == 'rcas' else FIXED),
               'SPATIAL_POST_TILE': '32' if post == 'nvsharpen' else '16'}
        if post != 'rcas':
            env['SPATIAL_POST_STRENGTH'] = str(stops)
        timing = subprocess.check_output([self.exe,self.input_path,self.output_path,str(self.w),str(self.h),
                                          str(w),str(h),*shaders,self.modules[post]],env=env,text=True).strip()
        return np.fromfile(self.out,np.uint8).reshape(h,w,4)[...,:3], timing


def calibrate(args, render, sweeps):
    frames = np.concatenate([decode(args, scene, -1, 3) for scene in TITLE])
    edges = EdgeMeasure(frames)
    render.input(Image.fromarray(pack(frames)))
    curves = {}
    samples = []
    for mode, sweep in sweeps.items():
        contrasts = []
        for stops in sweep:
            image,_ = render.run(mode,stops)
            contrast,_ = edges.score(unpack(image,len(frames)))
            contrasts.append(contrast)
            samples.append((mode,stops,contrast))
        curves[mode] = contrasts
    save_csv(args.output/'calibration.csv', ('method','strength','edge_contrast_ratio'), samples)
    if args.nis_headers:
        lower = max(min(curve) for curve in curves.values())
        upper = min(max(curve) for curve in curves.values())
        if lower > upper:
            raise ValueError(f'no common edge contrast range: {lower:.4f} > {upper:.4f}')
        target = np.clip(curves['rcas'][sweeps['rcas'].index(0.69)],lower,upper)
    else:
        target = min(curve[0] for curve in curves.values())
    matched = {}
    for mode, curve in curves.items():
        values = sweeps[mode]
        if mode in ('directional','nvsharpen'):
            ordered = np.maximum.accumulate(curve)
        else:
            ordered = np.minimum.accumulate(curve)[::-1]
            values = values[::-1]
        if target == curve[0]:
            matched[mode] = values[-1] if mode not in ('directional','nvsharpen') else values[0]
        else:
            matched[mode] = round(float(np.interp(target,ordered,values)),3)
    return target, matched


def comparison_video(ffmpeg, path, observed, ref, stops):
    w,h = CROP
    caption = 25
    canvas = Image.new('RGB',(w*4,h+caption+1))
    draw = ImageDraw.Draw(canvas)
    for i,mode in enumerate((*observed,'reference')):
        unit = POST_UNITS.get(mode,'RCAS stops')
        label = f'{mode.upper()} | {stops[mode]:.3g} {unit}' if mode in stops else 'REFERENCE'
        draw.text((i*w+7,5),label,fill='white')
    cmd = [ffmpeg,'-y','-v','error','-f','rawvideo','-pix_fmt','rgb24',
           '-s',f'{canvas.width}x{canvas.height}','-r',str(FPS),'-i','pipe:0',
           '-c:v','libx264','-crf','12','-pix_fmt','yuv420p','-movflags','+faststart',path]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i,image in enumerate(ref):
            for j, mode in enumerate(observed):
                canvas.paste(Image.fromarray(observed[mode][i]),(j*w,caption))
            canvas.paste(Image.fromarray(image),(w*3,caption))
            proc.stdin.write(canvas.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise subprocess.CalledProcessError(proc.returncode,cmd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('clips','weights','headers','bench'):
        parser.add_argument(key,type=Path)
    parser.add_argument('--ffmpeg',default='ffmpeg')
    parser.add_argument('--images',type=Path,default=Path('output'),help='directory holding the exact inputs and references')
    parser.add_argument('--output',type=Path,help='output directory (default depends on the comparison)')
    parser.add_argument('--windows',action='store_true',help='run the native Windows benchmark from WSL')
    parser.add_argument('--nis-headers',type=Path,help='compare sharpeners on Phase using NVIDIA NIS_Scaler.h')
    args = parser.parse_args()
    if args.output is None:
        args.output = Path('output/nvsharpen-ab' if args.nis_headers else 'output/sharpen-ab')
    args.output.mkdir(parents=True,exist_ok=True)
    still_rows, motion_rows = [], []
    with tempfile.TemporaryDirectory() as tmp:
        render = Render(args,Path(tmp))
        sweeps = POST_SWEEPS if args.nis_headers else dict.fromkeys(MODES,SWEEP)
        target, matched = calibrate(args,render,sweeps)
        print('Calibration target:',target,'matched settings:',matched,flush=True)
        conditions = {'edge-matched':matched}
        if not args.nis_headers:
            conditions = {'fixed-4of5':dict.fromkeys(MODES,FIXED), **conditions}
        for scene in TITLE:
            with Image.open(args.images/'reference'/f'{scene}.png') as img:
                ref = np.array(img)
            edges = EdgeMeasure(ref)
            stills = {}
            with Image.open(args.images/'input'/f'{scene}.png') as low:
                render.input(low)
            for condition, stops in conditions.items():
                for mode,value in stops.items():
                    key = mode,value
                    if key not in stills:
                        stills[key] = render.run(*key)
                    image,timing = stills[key]
                    folder = args.output/condition/mode
                    folder.mkdir(parents=True,exist_ok=True)
                    Image.fromarray(image).save(folder/f'{scene}.png')
                    rmse = float(np.sqrt(np.mean((image-ref.astype(np.float32))**2)))
                    still_rows.append((scene,condition,mode,value,rmse,*edges.score(image),timing))
            ref = decode(args,scene,0.25,36)
            edges = EdgeMeasure(ref)
            truth = luminance(ref)[:,8:-8,8:-8]
            render.input(Image.fromarray(pack(ref)))
            video = {}
            for condition, stops in conditions.items():
                observed = {}
                for mode,value in stops.items():
                    key = mode,value
                    if key not in video:
                        image,_ = render.run(*key)
                        video[key] = unpack(image,len(ref))
                    image = observed[mode] = video[key]
                    error = luminance(image)[:,8:-8,8:-8] - truth
                    delta = float(np.sqrt(np.mean(np.diff(error,axis=0)**2)))
                    motion_rows.append((scene,condition,mode,value,*edges.score(image),delta))
                comparison_video(args.ffmpeg,args.output/condition/f'{scene}.mp4',observed,ref,stops)
            print('Rendered',scene,flush=True)
    save_csv(args.output/'stills.csv', ('scene','condition','method','strength','rgb_rmse',
                                     'edge_contrast_ratio','edge_gradient_rmse','vulkan_timing'), still_rows)
    save_csv(args.output/'motion.csv', ('scene','condition','method','strength','edge_contrast_ratio',
                                      'edge_gradient_rmse','frame_delta_error_rms'), motion_rows)


if __name__ == '__main__':
    main()
