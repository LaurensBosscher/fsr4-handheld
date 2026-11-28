#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# hist1_dxil.py < postpass.ll > out.ll
#
# NOT bit-exact. DeckyUpscaler's "one bilinear history fetch instead of 9" in the DXIL form of
# the lossy postpass's changed-content sample test: the 3x3 history window (nine textureLoad.f16
# of the history texture, SB_SAMPLE in skipblend.py) becomes the single fetch at its centre. The
# history is read at integer output coordinates (TextureLoad has no filter and this shader binds
# no sampler; a bilinear fetch at a texel centre returns that texel), so one textureLoad is the
# DXIL equivalent of the one filtered fetch. The window's running min/max collapse to that one
# value: mn = mx = the centre sample. The nearest-new-sample value (vh/vl) and every other rule
# are left as they are.
#
# What it changes, per 2x2 pixel path in the postpass (four paths per shader):
#   nine  %ss.<k>.<j>f loads plus their coordinate clamps, min/max chains   ->   one load
# The tool fails unless it finds exactly nine samples (j = 0..8) in every path and the centre
# (j = 4) is the (0, 0) offset, so a set that no longer has this code is reported, not guessed at.
import re
import sys

L = sys.stdin.read().split('\n')
defs = {}
for n, l in enumerate(L):
    m = re.match(r'\s*(%[\w.]+) = ', l)
    if m:
        defs[m[1]] = (n, l)

paths = {}
pat = re.compile(r'%ss\.(\d+)\.(\d+)(x0|y0|x|y|f|h[0-2]|v[0-2]|n[0-2]|m[0-2])$')
for name in defs:
    m = pat.match(name)
    if m:
        paths.setdefault(int(m[1]), set()).add(int(m[2]))
if not paths:
    sys.exit('hist1_dxil: no nine-sample history path in this shader')
for k, js in sorted(paths.items()):
    if js != set(range(9)):
        sys.exit(f'hist1_dxil: path {k} has samples {sorted(js)}, expected 9 (j = 0..8)')
    x0 = defs.get(f'%ss.{k}.4x0')
    y0 = defs.get(f'%ss.{k}.4y0')
    if not x0 or not y0 or not re.search(r'= add i32 %[\w.]+, 0$', x0[1]) or not re.search(r'= add i32 %[\w.]+, 0$', y0[1]):
        sys.exit(f'hist1_dxil: path {k}: sample 4 is not the (0, 0) offset')

drop = set()
for k in range(len(paths)):
    for j in range(9):
        if j == 4:
            for c in range(3):
                for fld in ('n', 'm'):
                    drop.add(defs[f'%ss.{k}.4{fld}{c}'][0])
        else:
            for fld in ('x0', 'y0', 'x', 'y', 'f', 'h0', 'h1', 'h2', 'v0', 'v1', 'v2',
                        'n0', 'n1', 'n2', 'm0', 'm1', 'm2'):
                name = f'%ss.{k}.{j}{fld}'
                if name in defs:
                    drop.add(defs[name][0])

ren = {}
for k in range(len(paths)):
    for c in range(3):
        ren[f'%ss.{k}.8n{c}'] = f'%ss.{k}.4v{c}'
        ren[f'%ss.{k}.8m{c}'] = f'%ss.{k}.4v{c}'

tok = re.compile(r'%[\w.]+')
out = []
for n, l in enumerate(L):
    if n in drop:
        continue
    out.append(tok.sub(lambda m: ren.get(m.group(0), m.group(0)), l))

text = '\n'.join(out)
for k in range(len(paths)):
    for j in range(9):
        if j != 4 and re.search(rf'%ss\.{k}\.{j}[A-Za-z]', text):
            sys.exit(f'hist1_dxil: path {k}: a reference to sample {j} survived')
sys.stderr.write(f'hist1_dxil: {len(paths)} paths, {8 * len(paths)} history fetches removed, '
                 f'{len(paths)} left (the centre sample)\n')
sys.stdout.write(text)
