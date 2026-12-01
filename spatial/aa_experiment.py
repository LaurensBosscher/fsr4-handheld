"""Compare SMAA ordering and AA-guided sharpening with Cross12 (Vulkan SDR)."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np
from PIL import Image

from spatial.learned import gpu_weights
from spatial.offline_trials import CORNERS, NEIGHBORS
from spatial.sharpen_ab import save_csv

AA = ('edge', 'weights', 'blend')
MODES = {
    'vanilla': ('scale', 'post'),
    'directional': ('scale', 'directional'),
    'smaa-before': (*AA, 'scale', 'post'),
    'smaa-guided': (*AA, 'scale', 'postmask'),
    'smaa-after-scale': ('scale', *AA, 'post'),
    'smaa-last': ('scale', 'post', *AA),
}


def lut(header, w, h, channels, destination):
    array = header.read_text().split('{', 1)[1].split('}', 1)[0]
    data = bytes(int(value, 16) for value in re.findall(r'0x[0-9a-fA-F]{2}', array))
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., :channels] = np.frombuffer(data, np.uint8).reshape(h, w, channels)
    rgba.tofile(destination)


def raster(w, h, frame, samples):
    """Render geometry directly on each sample grid, without resizing a reference."""
    yy, xx = np.ogrid[:h, :w]
    out = np.zeros((h, w, 3), np.float32)
    for sy in samples:
        for sx in samples:
            x = (xx + sx) / w * 384 + frame * 0.31
            y = (yy + sy) / h * 240
            base = np.where(y < 130, 48 + y * 0.42, 107 - (y - 130) * 0.40)
            pixel = np.broadcast_to(base[..., None], out.shape).copy()
            panel = (y > 28 + x * 0.31) & (y < 85 + x * 0.43) & (x > 20) & (x < 290)
            brick = (np.floor((x + 7 * (np.floor(y / 7) % 2)) / 14) + np.floor(y / 7)) % 2 == 0
            pixel[panel & brick] = (139, 89, 62)
            pixel[panel & ~brick] = (129, 83, 57)
            fence = (((x + y * 0.58) % 16 < 1.35) | ((x - y * 0.58) % 16 < 1.35)) & (y > 127) & (y < 211)
            pixel[fence] = (187, 182, 158)
            wire = (abs(y - 16 - x * 0.12) < 0.48) | (abs(y - 47 + x * 0.07) < 0.54)
            pixel[wire] = (26, 27, 31)
            out += pixel
    return np.rint(out / len(samples)**2).astype(np.uint8)


def render_sequence(bench, output, frames, reference=None):
    history = {}
    rows = []
    root = output / 'frames'
    for idx, low in enumerate(frames):
        w, h = low.shape[1] * 3 // 2, low.shape[0] * 3 // 2
        ref = reference(w, h, idx) if reference else None
        for mode, stages in {'input': None, **({'reference': None} if reference else {}), **MODES}.items():
            folder = root / mode
            folder.mkdir(parents=True, exist_ok=True)
            if stages is None:
                rgb = low if mode == 'input' else ref
            else:
                rgb, ms = bench.render(low, stages)
                spatial = delta = ''
                if ref is not None:
                    error = rgb.astype(np.float32) - ref
                    spatial = float(np.sqrt(np.mean(error**2)))
                    if mode in history:
                        delta = float(np.sqrt(np.mean((error - history[mode])**2)))
                    history[mode] = error
                rows.append((idx, mode, w, h, ms, spatial, delta))
            Image.fromarray(rgb).save(folder / f'{idx:03}.png')
        print(f'Rendered frame {idx} ({w}x{h})', flush=True)
    save_csv(output / 'results.csv', ('frame', 'variant', 'width', 'height', 'gpu_ms', 'rgb_rmse', 'frame_delta_error_rms'), rows)


def clip_frames(ffmpeg, clip, width, height, count, start):
    raw = subprocess.check_output([ffmpeg, '-v', 'error', '-ss', str(start), '-i', clip,
                                  '-frames:v', str(count), '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1'])
    if len(raw) != width * height * 3 * count:
        raise ValueError('Unexpected clip dimensions or frame count')
    return np.frombuffer(raw, np.uint8).reshape(count, height, width, 3)


class Bench:
    def __init__(self, args, tmp):
        self.args, self.tmp = args, tmp
        self.source = tmp / 'input.rgba'
        self.target = tmp / 'output.rgba'
        self.env = os.environ.copy()
        self.env.update(SPATIAL_RCAS_STOPS='0.777', SPATIAL_POST_STRENGTH='0.558')
        if args.windows:
            self.env['WSLENV'] = ':'.join(filter(None, (self.env.get('WSLENV'), 'SPATIAL_RCAS_STOPS', 'SPATIAL_POST_STRENGTH')))
        phase = gpu_weights(np.load(args.weights), 'phase').astype('<f4')
        phase[:, NEIGHBORS] += phase[:, CORNERS]
        phase[:, CORNERS] = 0
        phase.tofile(tmp / 'phase.f32')
        lut(args.smaa / 'Textures/AreaTex.h', 160, 560, 2, tmp / 'area.rgba')
        lut(args.smaa / 'Textures/SearchTex.h', 64, 16, 1, tmp / 'search.rgba')
        self.assets = [self.path(tmp / name) for name in ('phase.f32', 'area.rgba', 'search.rgba')]
        self.modules = self.compile()
        self.paths = self.path(self.source), self.path(self.target)

    def path(self, path):
        return subprocess.check_output(['wslpath', '-wa', path], text=True).strip() if self.args.windows else str(path)

    def compile(self):
        directory = Path(__file__).resolve().parent
        # SMAA.hlsl is HLSL-compatible GLSL, but its three edge detectors use
        # `discard`, which the compute stage cannot contain. Returning zero
        # edges is equivalent because the edge pass overwrites its whole target.
        upstream = (self.args.smaa / 'SMAA.hlsl').read_bytes()
        blend_weights = b'a.wz = SMAASample(blendTex, texcoord).xz; // Bottom / Left'
        if upstream.count(b'discard;') != 3 or upstream.count(blend_weights) != 1:
            raise ValueError('unexpected SMAA.hlsl revision')
        hook = b'\n#ifdef SMAA_BLEND_GUIDANCE\n    smaaActivity = max(max(a.x,a.y),max(a.z,a.w));\n#endif'
        upstream = upstream.replace(b'discard;', b'return float2(0.0);').replace(
            blend_weights, blend_weights + hook)
        (self.tmp / 'SMAA.hlsl').write_bytes(upstream)
        definitions = {
            'scale': ('scale.comp', ('LEARNED', 'PHASE_ONLY', 'EXACT_PHASE', 'CROSS12')),
            'post': ('scale.comp', ('RCAS',)),
            'directional': ('scale.comp', ('RCAS_LUMA', 'RCAS_DIRECTIONAL')),
            **{mode: ('smaa_experiment.comp', (define,)) for mode, define in
               zip((*AA, 'postmask'), ('SMAA_EDGE', 'SMAA_WEIGHTS', 'SMAA_BLEND', 'SMAA_POSTMASK'), strict=True)},
        }
        modules = {}
        for mode, (source, defines) in definitions.items():
            modules[mode] = self.compile_module(mode, directory / source, defines)
        return modules

    def compile_module(self, name, source, defines=()):
        target = self.tmp / f'{name}.spv'
        subprocess.run(['glslangValidator', '-V', '--target-env', 'vulkan1.2', f'-I{self.tmp}',
                        f'-I{self.args.headers}', f'-I{self.args.smaa}',
                        *[f'-D{x}' if '=' in x else f'-D{x}=1' for x in defines], source, '-o', target],
                       check=True, stdout=subprocess.DEVNULL)
        subprocess.run(['spirv-val', '--target-env', 'vulkan1.2', target], check=True)
        return self.path(target)

    def run_chain(self, low, stages, settings=None):
        """Stages are (role, SPIR-V path) pairs."""
        h, w = low.shape[:2]
        if w % 2 or h % 2:
            raise ValueError('1.5x input dimensions must be even')
        ow, oh = w * 3 // 2, h * 3 // 2
        self.source.write_bytes(Image.fromarray(low).convert('RGBA').tobytes())
        shaders = [f'{role}={shader}' for role, shader in stages]
        env = self.env
        if settings:
            env = env | settings
            if self.args.windows:
                env['WSLENV'] = ':'.join(filter(None, (env.get('WSLENV'), *settings)))
        log = subprocess.check_output([self.args.bench, *self.paths, str(w), str(h), str(ow), str(oh),
                                       *self.assets, *shaders], text=True, env=env)
        ms = float(log.split(' ms median', 1)[0].rsplit(' ', 1)[1])
        return np.fromfile(self.target, np.uint8).reshape(oh, ow, 4)[..., :3], ms

    def render(self, low, stages):
        return self.run_chain(low, [('post' if name == 'directional' else name, self.modules[name])
                                    for name in stages])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('weights', 'headers', 'smaa', 'bench', 'output'):
        parser.add_argument(name, type=lambda value: Path(value).resolve())
    parser.add_argument('--windows', action='store_true')
    parser.add_argument('--frames', type=int, default=8)
    parser.add_argument('--clip', type=Path)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    parser.add_argument('--start', type=float, default=0)
    parser.add_argument('--size', nargs=2, type=int, default=(384, 240), metavar=('WIDTH', 'HEIGHT'))
    args = parser.parse_args()
    w, h = args.size
    if args.frames < 1 or min(w, h) < 2 or w % 2 or h % 2:
        parser.error('positive frame count and positive even input dimensions required')
    if args.clip is None:
        frames = (raster(w, h, idx, (0.5,)) for idx in range(args.frames))
        reference = lambda ow, oh, idx: raster(ow, oh, idx, (0.125, 0.375, 0.625, 0.875))
    else:
        frames = clip_frames(args.ffmpeg, args.clip, w, h, args.frames, args.start)
        reference = None
    with tempfile.TemporaryDirectory() as tmp:
        render_sequence(Bench(args, Path(tmp)), args.output, frames, reference)


if __name__ == '__main__':
    main()
