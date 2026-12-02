"""Prepare, run and score the paired Ayaneo 2 spatial optimization experiments."""
import argparse
import csv
import gzip
import os
from pathlib import Path
import re
import shutil
from statistics import mean, median
import subprocess
from typing import NamedTuple


class Mode(NamedTuple):
    stages: tuple
    settings: dict


def aa(weights='weights-compact', scale='scale', *, post=None, layout='', tile=16, wave=None):
    stages = ['edge=edge-rg8.spv', f'weights={weights}.spv']
    if layout != 'fused':
        stages.append('blend=blend.spv')
    stages.append(f'scale={scale}.spv')
    if post == 'plain':
        stages.append('post=post.spv')
    elif post == 'guided':
        stages.append('postmask=postmask.spv')
    settings = {'SPATIAL_SMAA_RG8': '1', 'SPATIAL_SCALE_LAYOUT': layout, 'SPATIAL_WEIGHT_TILE': str(tile)}
    if wave:
        settings['SPATIAL_WEIGHT_WAVE'] = str(wave)
    return Mode(tuple(stages), settings)


CONTROL = ('fsr1', 'mako', 'ls1', 'cross12', 'off', 'plain', 'guided')
SCREEN = (*CONTROL, 'fold', 'pair', 'pair-fold', 'fused', 'skip', 'wave32', 'wave64',
          'compact8-wave32', 'compact8-wave64', 'skip8-wave32', 'short')
MODES = {
    'fsr1': Mode(('scale=easu.spv', 'post=post.spv'), {'SPATIAL_SCALE_EASU': '1', 'SPATIAL_RCAS_STOPS': '0.1'}),
    'mako': Mode(('scale=mako-fp16.spv',), {'SPATIAL_SCALE_TILE': '8', 'SPATIAL_SCALE_STRENGTH': '1'}),
    'ls1': Mode((), {}),
    'cross12': Mode(('scale=scale.spv', 'post=post.spv'), {}),
    'off': aa(),
    'plain': aa(post='plain'),
    'guided': aa(post='guided'),
    'fold': aa(scale='scale-fold'),
    'pair': aa(scale='scale-pair', layout='pair'),
    'pair-fold': aa(scale='scale-pair-fold', layout='pair'),
    'fused': aa(scale='scale-fused', layout='fused'),
    'skip': aa('weights-skip'),
    'wave32': aa(wave=32),
    'wave64': aa(wave=64),
    'compact8-wave32': aa('weights-compact8', tile=8, wave=32),
    'compact8-wave64': aa('weights-compact8', tile=8, wave=64),
    'skip8-wave32': aa('weights-skip8', tile=8, wave=32),
    'short': aa('weights-short'),
    'pair-fold-plain': aa(scale='scale-pair-fold', layout='pair', post='plain'),
    'pair-fold-guided': aa(scale='scale-pair-fold', layout='pair', post='guided'),
}
SOURCES = {'controlled': (1280, 800, 12), 'openarena': (1280, 800, 3),
           'partial': (38, 34, 1), 'aligned': (16, 16, 1)}
TIME_LINE = re.compile(r' (\d+(?:\.\d+)?) ms median \([\d.]+ min, (\d+(?:\.\d+)?) p95\)')


def prepare(args):
    from types import SimpleNamespace

    import numpy as np
    from PIL import Image

    from spatial.mako_ab import Experiment, clip_frames, raster

    args.kit.mkdir(parents=True, exist_ok=True)
    setup = SimpleNamespace(bench=args.kit / 'aa-bench-rdna', headers=args.headers,
                            weights=args.weights, smaa=args.smaa, mako=args.mako,
                            windows=False)
    bench = Experiment(setup, args.kit).bench
    directory = Path(__file__).resolve().parent
    base = ('LEARNED', 'PHASE_ONLY', 'EXACT_PHASE', 'CROSS12')
    for name, defines in {
        'scale-fold': ('CROSS12_FOLDED',),
        'scale-pair': ('CROSS12_PAIR', 'FIXED_PHASE=3'),
        'scale-pair-fold': ('CROSS12_PAIR', 'CROSS12_FOLDED', 'FIXED_PHASE=3'),
        'scale-fused': ('SMAA_FUSED_BLEND', 'FIXED_PHASE=3'),
    }.items():
        # FIXED_PHASE is a numeric specialization rather than a boolean define.
        bench.compile_module(name, directory / 'scale.comp', (*base, *defines))
    for name, defines in {
        'edge-rg8': ('SMAA_EDGE', 'SMAA_EDGE_RG8'),
        'weights-compact': ('SMAA_WEIGHTS', 'SMAA_WEIGHTS_COMPACT'),
        'weights-compact8': ('SMAA_WEIGHTS', 'SMAA_WEIGHTS_COMPACT', 'SMAA_WEIGHT_TILE=8'),
        'weights-skip': ('SMAA_WEIGHTS', 'SMAA_WEIGHTS_SKIP'),
        'weights-skip8': ('SMAA_WEIGHTS', 'SMAA_WEIGHTS_SKIP', 'SMAA_WEIGHT_TILE=8'),
        'weights-short': ('SMAA_WEIGHTS', 'SMAA_WEIGHTS_COMPACT', 'SMAA_SHORT_ORTHO'),
    }.items():
        bench.compile_module(name, directory / 'smaa_experiment.comp', defines)
    clip = (clip_frames(args.ffmpeg, args.clip, 1280, 800, 4, 0)[1:]
            if args.clip is not None else None)
    for scene, (width, height, count) in SOURCES.items():
        if scene == 'openarena' and clip is None:
            continue
        for frame in range(count):
            if scene == 'controlled':
                image = raster(width, height, frame, (.5,))
            elif scene == 'openarena':
                image = clip[frame]
            else:
                y, x = np.ogrid[:height, :width]
                mask = (abs(y * 3 - x * 2) < 3) | ((x == width - 1) & (y > height // 2))
                image = np.where(mask[..., None], (200, 173, 45), (28, 34, 92)).astype(np.uint8)
            (args.kit / f'{scene}-{frame}.rgba').write_bytes(Image.fromarray(image).convert('RGBA').tobytes())


def execute(kit, mode, source, destination, w, h, profile):
    spec = MODES[mode]
    ow, oh = 3*w//2, 3*h//2
    env = os.environ | {'SPATIAL_RCAS_STOPS': '0.777', **spec.settings}
    if mode == 'ls1':
        steam = Path.home() / '.steam/steam'
        common = steam / 'steamapps/common'
        prefix = kit / 'proton-prefix'
        prefix.mkdir(exist_ok=True)
        env.update(STEAM_COMPAT_CLIENT_INSTALL_PATH=str(steam), STEAM_COMPAT_DATA_PATH=str(prefix),
                   SteamAppId='0', SteamGameId='0', WINEDEBUG='-all', DISPLAY=':0')
        dll = common / 'Lossless Scaling/Lossless.dll'
        process = subprocess.run([common / 'Proton - Experimental/proton', 'run', kit / 'ls1.exe',
                                  f'Z:{dll}', f'Z:{source}', f'Z:{destination}', str(w), str(h), str(ow), str(oh),
                                  '0', 'performance', '--timing'], env=env, cwd=kit,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if process.returncode:
            raise RuntimeError(f'LS1 failed on {source.name} ({process.returncode}): {process.stdout.strip()}')
        sidecar = Path(str(destination) + '.timing.txt')
        log = sidecar.read_text().splitlines()
        sidecar.unlink()
    else:
        env['SPATIAL_PROFILE'] = '1' if profile else '0'
        log = subprocess.check_output([kit/'aa-bench-rdna', source, destination, str(w), str(h), str(ow), str(oh),
                                       kit/'phase.f32', kit/'area.rgba', kit/'search.rgba', *spec.stages],
                                      env=env, cwd=kit, text=True).splitlines()
        if 'RADV REMBRANDT' not in log[0]:
            raise RuntimeError(f'expected RADV Rembrandt, got: {log[0]}')
    if destination.stat().st_size != ow * oh * 4:
        raise RuntimeError(f'incomplete output from {mode}')
    timing = TIME_LINE.search(log[0])
    if timing is None:
        raise RuntimeError(f'invalid timing: {log[0]}')
    return (*map(float, timing.groups()), log[1:])


def run(args):
    args.output.mkdir(parents=True, exist_ok=True)
    child = args.output / 'render.rgba'
    with (args.output/'timings.csv').open('w', newline='') as log, (args.output/'stages.csv').open('w', newline='') as stages:
        writer, passes = csv.writer(log), csv.writer(stages)
        writer.writerow(('scene', 'frame', 'variant', 'run', 'gpu_ms', 'p95_ms'))
        passes.writerow(('scene', 'frame', 'variant', 'stage', 'gpu_ms', 'p95_ms'))
        for scene in args.scenes:
            w, h, count = SOURCES[scene]
            for frame in range(count if args.frames is None else min(count, args.frames)):
                source = args.kit / f'{scene}-{frame}.rgba'
                for rep in range(args.repeats):
                    offset = (frame + rep * 3) % len(args.modes)
                    for mode in args.modes[offset:] + args.modes[:offset]:
                        gpu, p95, profile = execute(args.kit, mode, source, child, w, h, args.profile)
                        writer.writerow((scene, frame, mode, rep, gpu, p95))
                        for stage in profile:
                            passes.writerow((scene, frame, mode, *stage.split('\t')))
                        if args.images and rep == args.repeats - 1:
                            target = args.output / f'{scene}-{frame}-{mode}.rgba.gz'
                            with child.open('rb') as rendered, gzip.open(target, 'wb', compresslevel=1) as packed:
                                shutil.copyfileobj(rendered, packed)
                log.flush()
                print(f'Measured {scene} frame {frame}', flush=True)
    child.unlink()


def score(args):
    from collections import defaultdict
    import numpy as np

    from spatial.mako_ab import SAMPLES, raster

    groups = defaultdict(dict)
    with (args.output/'timings.csv').open() as f:
        for row in csv.DictReader(f):
            key = (row['scene'], int(row['frame']), row['variant'])
            run_id = int(row['run'])
            if run_id in groups[key]:
                raise ValueError(f'duplicate sample for {key}')
            groups[key][run_id] = float(row['gpu_ms']), float(row['p95_ms'])
    if not groups or len({tuple(sorted(v)) for v in groups.values()}) != 1:
        raise ValueError('missing or uneven frame repeats')
    def image(scene, frame, mode):
        w, h, _ = SOURCES[scene]
        path = args.output / f'{scene}-{frame}-{mode}.rgba.gz'
        with gzip.open(path, 'rb') as f:
            return np.frombuffer(f.read(), np.uint8).reshape(h*3//2, w*3//2, 4)[..., :3]
    columns = ('scene', 'frame', 'variant', 'gpu_ms', 'p95_ms', 'rgb_rmse', 'motion_rmse',
               'wire_rmse', 'fence_rmse', 'max_delta_vs_off')
    previous, reports = {}, defaultdict(list)
    for scene, frame in sorted({(scene, frame) for scene, frame, _ in groups}):
        ref = raster(1920, 1200, frame, SAMPLES) if scene == 'controlled' and args.images else None
        baseline = image(scene, frame, 'off').astype(np.int16) if args.images and (scene, frame, 'off') in groups else None
        for mode in MODES:
            key = scene, frame, mode
            if key not in groups:
                continue
            med, p95 = map(median, zip(*groups[key].values(), strict=True))
            rmse = motion = wire = fence = max_delta = ''
            if args.images:
                rgb = image(*key)
                if baseline is not None:
                    max_delta = int(np.max(np.abs(rgb.astype(np.int16) - baseline)))
                if ref is not None:
                    def rms(x):
                        return float(np.sqrt(np.mean(np.square(x, dtype=np.float32))))
                    err = np.subtract(rgb, ref, dtype=np.int16)
                    rmse, wire, fence = rms(err), rms(err[50:420]), rms(err[635:1060])
                    if mode in previous:
                        motion = rms(err-previous[mode])
                    previous[mode] = err
            reports[scene, mode].append((*key, med, p95, rmse, motion, wire, fence, max_delta))
    with (args.output/'frames.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(row for group in reports.values() for row in group)
    with (args.output/'summary.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(('scene', 'variant', *columns[3:]))
        for key, rows in reports.items():
            values = [[r[i] for r in rows if r[i] != ''] for i in range(3, len(columns))]
            writer.writerow((*key, *((stat(v) if v else '') for stat,v in zip((median, median, mean, mean, mean, mean, max), values, strict=True))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    path = lambda value: Path(value).resolve()
    prep = commands.add_parser('prepare')
    for name in ('weights', 'headers', 'smaa', 'mako'):
        prep.add_argument(name, type=path)
    prep.add_argument('clip', type=path, nargs='?',
                      help='optional 1280x800 OpenArena capture; omit for synthetic-only tests')
    prep.add_argument('kit', type=path)
    prep.add_argument('--ffmpeg', default='ffmpeg')
    bench = commands.add_parser('run')
    bench.add_argument('kit', type=path)
    bench.add_argument('output', type=path)
    bench.add_argument('--modes', nargs='+', choices=MODES, default=SCREEN)
    bench.add_argument('--scenes', nargs='+', choices=SOURCES, default=('controlled', 'openarena'))
    bench.add_argument('--repeats', type=int, default=3)
    bench.add_argument('--frames', type=int)
    bench.add_argument('--profile', action='store_true')
    assess = commands.add_parser('score')
    assess.add_argument('output', type=path)
    for subcommand in (bench, assess):
        subcommand.add_argument('--images', action='store_true')
    args = parser.parse_args()
    if args.command == 'run' and (args.repeats < 1 or (args.frames is not None and args.frames < 1)):
        parser.error('frames and repeats must be positive')
    {'prepare': prepare, 'run': run, 'score': score}[args.command](args)


if __name__ == '__main__':
    main()
