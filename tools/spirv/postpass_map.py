#!/usr/bin/env python3
"""Map the unrolled dot-product stages of a dumped vkd3d-proton shader, and read RADV ACO stats.

The postpass of lt15's DX12 DLL arrives at vkd3d-proton as DXIL; vkd3d dumps its own SPIR-V
translation (VKD3D_SHADER_DUMP_PATH) and the postpass there is a fully unrolled integer
network: thousands of `OpSDot ... PackedVectorFormat4x8Bit` with the weights inlined as
`OpConstant` literals. This tool reports what that section is made of, so a re-roll can be
generated from the dump instead of hand-edited.

Usage:
  tools/spirv/postpass_map.py map   <shader.spv> [--dis PATH/spirv-dis]
  tools/spirv/postpass_map.py runs  <shader.spv> [--dis PATH/spirv-dis]
  tools/spirv/postpass_map.py stats <console-stats.txt> [--min-code 40000]

`map`   module histogram, workgroup/LDS footprint, barrier and entry-point facts.
`runs`  maximal runs of OpSDot: dot count, distinct input words, distinct weights, the
        inferred (channels x words) shape and the first/last weight of the run.
`stats` every `*** SHADER STATS ***` block of a RADV_DEBUG=shaderstats console dump,
        largest first: code size, instruction/VALU/SALU counts, VGPRs, waves per SIMD.

Nothing AMD-derived is stored here: the input shader and console dump stay in .cache/.
"""

import argparse
import collections
import os
import re
import shutil
import subprocess
import sys

DEFAULT_DIS = ".cache/tools/spirv-2026.4/bin/spirv-dis"


def find_dis(explicit):
    for cand in (explicit, os.environ.get("SPIRV_DIS"), DEFAULT_DIS):
        if cand and os.path.exists(cand):
            return cand
    found = shutil.which("spirv-dis")
    if found:
        return found
    sys.exit("spirv-dis not found: pass --dis PATH or set SPIRV_DIS")


def parse(spv, dis):
    """[(line, result_id, opcode, operands)] from spirv-dis text."""
    text = subprocess.run([dis, spv], check=True, capture_output=True, text=True).stdout
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith(";"):
            continue
        m = re.match(r"(?:%(\w+) = )?Op(\w+)(.*)$", s)
        if m:
            out.append((s, m.group(1), m.group(2), m.group(3).strip()))
    return out


def cmd_map(instr, spv):
    ops = collections.Counter(i[2] for i in instr)
    print(f"# {spv}")
    print(f"instructions {len(instr)}  opcodes {len(ops)}")
    for k in ("SDot", "IAdd", "IMul", "Load", "Store", "ExtInst", "FMul", "FAdd",
              "ImageFetch", "ImageWrite", "ControlBarrier", "LoopMerge", "FunctionCall"):
        print(f"  Op{k:<16}{ops[k]:6d}")
    # entry point, workgroup size, and the LDS footprint of the Workgroup variables
    for s, rid, op, rest in instr:
        if op == "EntryPoint":
            print("entry:", s)
        elif op == "ExecutionMode" and "LocalSize" in rest:
            print("exec: ", s)
    types, consts = {}, {}
    for s, rid, op, rest in instr:
        if not rid:
            continue
        if op.startswith("Type"):
            types["%" + rid] = (op, rest.split())
        elif op in ("Constant", "SpecConstant"):
            consts["%" + rid] = rest.split()
    lds = 0
    for s, rid, op, rest in instr:
        if op != "Variable" or "Workgroup" not in rest.split()[1:2]:
            continue
        print("lds:  ", s)
        ty = types.get(rest.split()[0])
        arr = types.get(ty[1][1]) if ty and ty[0] == "TypePointer" else None
        if not arr or arr[0] != "TypeArray":
            continue
        cnt = consts.get(arr[1][1])
        elem = types.get(arr[1][0])
        esize = 4 if elem and elem[0] == "TypeFloat" else 0
        lds += int(cnt[1]) * esize if cnt else 0
    print("workgroup bytes:", lds)


def runs_of(instr):
    by = {}
    for s, rid, op, rest in instr:
        if rid:
            by["%" + rid] = (op, rest)
    runs, cur = [], []
    for idx, (s, rid, op, rest) in enumerate(instr):
        if op == "SDot":
            cur.append((idx, rid, rest))
        elif op == "IAdd" and cur:
            continue
        else:
            if cur:
                runs.append(cur)
                cur = []
    if cur:
        runs.append(cur)
    return by, runs


def cmd_runs(instr, spv):
    by, runs = runs_of(instr)
    print(f"# {spv}: {sum(len(r) for r in runs)} OpSDot in {len(runs)} runs")
    print("%-6s %5s %6s %6s %6s  %-12s %-12s" % ("line", "dots", "words", "wts", "ch x w", "first weight", "last weight"))
    for r in runs:
        words, wts = [], []
        for idx, rid, rest in r:
            t = rest.split()
            words.append(t[1])
            wts.append(t[2])
        nw, nwts = len(set(words)), len(set(wts))
        # rectangular run: channels = dots / words, words per channel = words
        shape = ""
        if nw and len(r) % nw == 0:
            shape = f"{len(r)//nw} x {nw}"
        w0 = wts[0].replace("%uint_", "")
        w1 = wts[-1].replace("%uint_", "")
        print("%-6s %5d %6d %6d %6s  %-12s %-12s" % (r[0][0], len(r), nw, nwts, shape, w0, w1))


def cmd_stats(path, min_code):
    txt = open(path, errors="replace").read()
    blocks = re.split(r"\*\*\* SHADER STATS \*\*\*", txt)[1:]
    rows = []
    for b in blocks:
        d = {}
        for key in ("Code size", "Instructions", "VGPRs", "SGPRs", "LDS size",
                    "Subgroups per SIMD", "VALU", "SALU", "VMEM", "SMEM",
                    "Spilled VGPRs", "Inverse Throughput"):
            m = re.search(re.escape(key) + r":\s*(\d+)", b)
            if m:
                d[key] = int(m.group(1))
        rows.append(d)
    big = [r for r in rows if r.get("Code size", 0) >= min_code]
    print(f"# {path}: {len(rows)} stat blocks, {len(big)} with code size >= {min_code}")
    hdr = ("Code size", "Instructions", "VALU", "SALU", "VGPRs", "LDS size", "Subgroups per SIMD")
    print("%9s %6s %6s %5s %5s %8s %5s" % hdr)
    for r in sorted(big, key=lambda r: -r.get("Code size", 0)):
        print("%9s %6s %6s %5s %5s %8s %5s" % tuple(r.get(k, "-") for k in hdr))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("map", "runs", "stats"))
    ap.add_argument("path")
    ap.add_argument("--dis", default=None)
    ap.add_argument("--min-code", type=int, default=40000)
    a = ap.parse_args()
    if a.cmd == "stats":
        cmd_stats(a.path, a.min_code)
        return
    instr = parse(a.path, find_dis(a.dis))
    (cmd_map if a.cmd == "map" else cmd_runs)(instr, a.path)


if __name__ == "__main__":
    main()
