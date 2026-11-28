#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# upskip_dxil.py < prepass.ll > out.ll
#
# NOT bit-exact. Removes the Ultra Performance extra-run rule from the frame-skip prepass
# (research/frame-skip/frameskip_dxil.py FS_UP=-0.1666667, docs/frame-pacing.md "When frames do
# not alternate"): a would-be-skipped frame whose jitter y is below -1/6 runs the model all the
# same, so Ultra Performance runs it on about two frames in three. With this tool the prepass
# skips by the jitter's sign alone, in every preset, i.e. plain alternation like Balanced and
# Performance (the rule only ever fired when the render is under half the output size anyway).
#
# The change:  %fs.upor = or i1 %fs.big, %fs.upok   ->   %fs.upor = or i1 %fs.big, true
# so %fs.k1 = %fs.neg && true. The now-unused jitter-y compares are left in place; the driver
# removes them.
import re
import sys

L = sys.stdin.read().split('\n')
hits = [n for n, l in enumerate(L) if re.match(r'\s*%fs\.upor = or i1 %fs\.big, %fs\.upok\s*$', l)]
if len(hits) != 1:
    sys.exit(f'upskip_dxil: expected one Ultra Performance extra-run rule, found {len(hits)}')
L[hits[0]] = '  %fs.upor = or i1 %fs.big, true'
sys.stderr.write('upskip_dxil: Ultra Performance extra-run rule removed\n')
sys.stdout.write('\n'.join(L))
