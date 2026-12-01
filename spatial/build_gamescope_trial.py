#!/usr/bin/env python3
"""Package phase-only trials for the known Ayaneo Gamescope 3.17.0 build."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess

import numpy as np

from spatial.learned import gpu_weights

# SDR NIS, FP32 and FP16 respectively. Leave the scRGB NIS shaders alone.
BUILD = '1fff5be2906f6aa5fdddfc82fa5ce062452cd12bd9540b4aaa3dd9ceeb0090c4'
NIS = (
    '8542fcfde57b19ca18be9e452daa0dbb749bb726dd3c4a681cb7fdbaae815f5e',
    '8752caff1f8d7292a91163e41e3e8b0946fdd82b6b0595d6bb4bd448b09b9cd1',
)
EASU = (
    '0f4460fe5e57a76cda20e3ada78489c2f70deab8f006bb1a255798bcdf6b8257',
    'fc1bfa65175bcaea1406d180c1df33c333809e6a5ba52663db3ccbfe5e72f109',
)
# Stock quad-dispatch RCAS composite used on AMD RDNA 2.
RCAS = 'f70590834c8e3ce22d954b24c786502316d88da6bc9d302ec991c5fb4681b803'


def rcas_source(stock, variant):
    if variant == 'denoise':
        anchor = '#include "ffx_fsr1.h"'
        replacement = '#define FSR_RCAS_DENOISE 1\n' + anchor
    else:
        anchor = 'FsrRcasF(outputValue.r, outputValue.g, outputValue.b, rcasPos, u_c1.xxxx);'
        replacement = (
            'if (get_layer_colorspace(0) == colorspace_sRGB || '
            'get_layer_colorspace(0) == colorspace_linear)\n'
            '                outputValue = spatialLumaSharpen(s_samplers[0], ivec2(rcasPos), '
            'ivec2(layer0Extent)-1, uintBitsToFloat(u_c1));\n'
            '            else\n'
            '                ' + anchor
        )
        define = '#define RCAS_DIRECTIONAL 1\n' if variant == 'directional' else ''
        include = '#include "ffx_fsr1.h"'
        stock = stock.replace(include, include + '\n' + define + '#include "rcas_luma.glsl"', 1)
    if stock.count(anchor) != 1:
        raise ValueError('expected the Gamescope 3.17.0 RCAS composite source')
    return stock.replace(anchor, replacement, 1)


def raw_weights(path, period):
    table = np.fromfile(path, dtype='<f4')
    if table.size != period**2*16 or not np.isfinite(table).all():
        raise ValueError(f'invalid {period}-phase table: {path}')
    return table.reshape(-1, 16)


def write_weights(folder, tables):
    folder.mkdir(parents=True, exist_ok=True)
    rows = np.concatenate(tables).reshape(-1, 4)
    (folder / 'phase-weights.glsl').write_text(
        f'const vec4 weights[{len(rows)}]=vec4[{len(rows)}](\n' +
        ',\n'.join('vec4(' + ','.join(f'{x:.9e}' for x in row) + ')' for row in rows) + '\n);\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gamescope', type=Path, help='copy of /usr/bin/gamescope from the device')
    parser.add_argument('weights_2x', type=Path)
    parser.add_argument('weights_1_5x', type=Path)
    parser.add_argument('gamescope_shaders', type=Path,
                        help='Gamescope 3.17.0 src/shaders directory (including FidelityFX headers)')
    parser.add_argument('output', type=Path)
    parser.add_argument('--weights-1-25', type=Path, required=True, help='raw 1.25x phase table')
    parser.add_argument('--fused-weights', nargs=3, type=Path, required=True,
                        metavar=('2X', '1.5X', '1.25X'), help='raw fused phase tables')
    parser.add_argument('--glslang', default='glslangValidator')
    parser.add_argument('--spirv-val', default='spirv-val')
    args = parser.parse_args()
    if hashlib.sha256(args.gamescope.read_bytes()).hexdigest() != BUILD:
        parser.error('unrecognized Gamescope build: the shader override requires a matching binary')
    src = Path(__file__).resolve().parent
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    tables = []
    stock_rcas = (args.gamescope_shaders / 'cs_composite_rcas.comp').read_text()
    for period, path in ((2, args.weights_2x), (3, args.weights_1_5x)):
        table = np.load(path)
        if table.shape != (2, period**2*9, 16) or not np.isfinite(table).all():
            parser.error(f'invalid {period}-phase table: {path}')
        tables.append(gpu_weights(table, 'phase'))
    try:
        tables.append(raw_weights(args.weights_1_25, 5))
        fused = [raw_weights(path, period) for path, period in zip(args.fused_weights, (2, 3, 5))]
    except ValueError as error:
        parser.error(str(error))
    write_weights(out, tables)
    write_weights(out / 'replace-fused', fused)

    def compile_override(directory, digest, source, *defines, weight_dir=out):
        directory.mkdir(parents=True, exist_ok=True)
        module = directory / f'0x{digest}.comp'
        subprocess.run([args.glslang, '-V', '--target-env', 'vulkan1.2',
                        f'-I{args.gamescope_shaders}', f'-I{src}', f'-I{weight_dir}',
                        *defines, str(source), '-o', str(module)], check=True)
        validation = ['--scalar-block-layout'] if digest == RCAS else []
        subprocess.run([args.spirv_val, '--target-env', 'vulkan1.2', *validation, str(module)], check=True)
        return module

    phase = ('-DLEARNED=1', '-DPHASE_ONLY=1')
    module = compile_override(out / 'replace', NIS[0], src / 'scale.comp', *phase, '-DGAMESCOPE_NIS=1')
    shutil.copyfile(module, module.with_name(f'0x{NIS[1]}.comp'))
    fused_dir = out / 'replace-fused'
    module = compile_override(fused_dir, NIS[0], src / 'scale.comp',
                              *phase, '-DGAMESCOPE_NIS=1', '-DFUSED_DETAIL=1', weight_dir=fused_dir)
    shutil.copyfile(module, module.with_name(f'0x{NIS[1]}.comp'))
    for digest, flavor in zip(EASU, (('-DEASU_FP32=1',), ())):
        compile_override(out / 'replace-sharp', digest, src / 'scale.comp',
                         *phase, '-DGAMESCOPE_FSR=1', '-DEASU=1', *flavor)
    for variant in ('denoise', 'luma', 'directional'):
        source = out / f'rcas-{variant}.comp'
        source.write_text(rcas_source(stock_rcas, variant))
        target = out / f'replace-{variant}'
        compile_override(target, RCAS, source)
        for digest in EASU:
            name = f'0x{digest}.comp'
            shutil.copyfile(out / 'replace-sharp' / name, target / name)
    # A user-local copy does not inherit the system binary's file capabilities.
    shutil.copyfile(args.gamescope, out / 'gamescope')
    (out / 'gamescope').chmod(0o755)
    (out / 'gamescope.sha256').write_text(f'{BUILD}  gamescope\n')
    shutil.copyfile(src / 'gamescope-ab.sh', out / 'gamescope-ab.sh')
    (out / 'gamescope-ab.sh').chmod(0o755)


if __name__ == '__main__':
    main()
