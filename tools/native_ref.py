#!/usr/bin/env python3
"""native_ref.py <kit folder>: render the timing kit's synthetic native reference offline.

For every pictures/<target>/ folder (case-insensitive; NTFS turns 1920x1200_B into
1920x1200_b), write native-still.png and native-moving.png at that output size. The
scene is the kit's own World() (fsr4time.c), sampled at the coordinates the kit's
input generator gives each output pixel centre, with the frame-239 jitter/motion
phase: p = (WARM + TIMED - 1) % phases.

World() is periodic with period 192 in both axes and the camera shift is whole
pixels, so one 192x192 tile is enough per scene. The display conversion is the
kit's: float -> truncated half -> 2.2-gamma 8-bit LUT.

Options:
  --shift DX,DY   add this scene-coordinate offset (default 0,0); for testing the
                  pixel-centre convention. Values are in output pixels.
  --out DIR       write the PNGs under DIR/<target>/ instead of beside the kit.
  --only NAME     one target folder only (case-insensitive).
  --panel WxH     render the panel-size truth instead, with world coordinates
                  scaled by panelH/outH (same field of view), to
                  panel-native-<scene>.png.

No numpy needed. The PNG stream is zlib (stdlib), filter 0, 8-bit RGB; it matches
the kit's miniz PNG writer.
"""
import os
import re
import struct
import sys
import zlib

WARM, TIMED = 40, 200
PERIOD = 192
PHASES = {"b": 16, "p": 32, "up": 72, "q": 18}
TARGET = re.compile(r"(\d+)x(\d+)[_-](b|p|up|q)$", re.I)


def u32(x):
    return x & 0xFFFFFFFF


def world(wx, wy):
    """The kit's World(): returns (r,g,b) floats in [0,1]."""
    wx -= 192.0 * int(wx / 192.0)
    if wx < 0:
        wx += 192.0
    wy -= 192.0 * int(wy / 192.0)
    if wy < 0:
        wy += 192.0
    cx = int(wx / 6.0)
    cy = int(wy / 6.0)
    h = u32(cx * 0x9E3779B1 ^ cy * 0x85EBCA77)
    h ^= h >> 15
    h = u32(h * 0x2C1B3C6D)
    h ^= h >> 12
    n = float(h & 255) / 255.0
    g, v = wx / 192.0, wy / 192.0
    tri = 2 * g if g < 0.5 else 2 - 2 * g
    trv = 2 * v if v < 0.5 else 2 - 2 * v
    line = (int(wx) % 24) < 2 or (int(wx + wy) % 32) < 2
    r = 0.15 + 0.5 * tri + 0.12 * n
    gr = 0.12 + 0.45 * trv + 0.10 * n
    b = 0.2 + 0.3 * (1 - tri) + 0.15 * n
    if line:
        r, gr, b = 0.9, 0.85, 0.7
    return r, gr, b


def half_bits(f):
    """The kit's Half(): truncating float32 -> half, no rounding."""
    x = struct.unpack("<I", struct.pack("<f", f))[0]
    sign = (x >> 16) & 0x8000
    exp = ((x >> 23) & 0xFF) - 127 + 15
    if exp <= 0:
        return sign
    return sign | (exp << 10) | ((x >> 13) & 0x3FF)


def half_to_float(h):
    e = (h >> 10) & 31
    m = h & 1023
    if e == 0:
        v = (float(m) / 1024.0) / 16384.0
    elif e == 31:
        v = 0.0
    else:
        v = (1.0 + float(m) / 1024.0) * ((1 << (e - 15)) if e >= 15 else 1.0 / (1 << (15 - e)))
    return -v if (h & 0x8000) else v


LUT = []
for _h in range(65536):
    _v = half_to_float(_h)
    if not (_v > 0):
        _v = 0.0
    if _v > 1:
        _v = 1.0
    LUT.append(int(255.0 * (_v ** (1.0 / 2.2)) + 0.5))


def tile(shift_x, shift_y):
    rows = []
    for y in range(PERIOD):
        row = bytearray(PERIOD * 3)
        for x in range(PERIOD):
            r, g, b = world(x + shift_x, y + shift_y)
            i = x * 3
            row[i] = LUT[half_bits(r)]
            row[i + 1] = LUT[half_bits(g)]
            row[i + 2] = LUT[half_bits(b)]
        rows.append(bytes(row))
    return rows


def render(ow, oh, shift_x, shift_y, scene):
    rows = tile(shift_x, shift_y)
    out = bytearray()
    for y in range(oh):
        src = rows[y % PERIOD]
        reps = (ow + PERIOD - 1) // PERIOD
        out.append(0)  # PNG filter 0
        out += (src * reps)[: ow * 3]
    return bytes(out)


def png(path, ow, oh, raw):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", ow, oh, 8, 2, 0, 0, 0)
    blob = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(blob)


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    kit = args.pop(0)
    shift_x = shift_y = 0.0
    out_root = None
    only = None
    panel = None
    while args:
        a = args.pop(0)
        if a == "--shift":
            sx, sy = args.pop(0).split(",")
            shift_x, shift_y = float(sx), float(sy)
        elif a == "--out":
            out_root = args.pop(0)
        elif a == "--only":
            only = args.pop(0).lower()
        elif a == "--panel":
            pw, ph = args.pop(0).lower().split("x")
            panel = (int(pw), int(ph))
        else:
            sys.exit(f"unknown option {a}\n{__doc__}")
    pics = os.path.join(kit, "pictures")
    if not os.path.isdir(pics):
        sys.exit(f"no pictures/ in {kit}")
    found = 0
    for name in sorted(os.listdir(pics)):
        d = os.path.join(pics, name)
        m = TARGET.match(name)
        if not os.path.isdir(d) or not m:
            print(f"skip {name}: not a target folder")
            continue
        key = name.lower()
        if only and key != only:
            continue
        ow, oh, tag = int(m.group(1)), int(m.group(2)), m.group(3).lower()
        phases = PHASES[tag]
        p = (WARM + TIMED - 1) % phases
        target_out = os.path.join(out_root, name) if out_root else d
        os.makedirs(target_out, exist_ok=True)
        rw, rh = (panel if panel else (ow, oh))
        px = (panel[0] / ow) if panel else 1.0
        py = (panel[1] / oh) if panel else 1.0
        for scene, label in ((0, "still"), (1, "moving")):
            # camera shift is vx*p/vy*p in panel pixels; p is folded into the tile coordinates here
            sx = (shift_x + (12 * p if scene else 0)) * px
            sy = (shift_y + (6 * p if scene else 0)) * py
            raw = render(rw, rh, sx, sy, scene)
            path = os.path.join(target_out, f"panel-native-{label}.png" if panel else f"native-{label}.png")
            png(path, rw, rh, raw)
            print(f"{name} {label}: {rw}x{rh}, phase {p}, shift {sx:g},{sy:g} -> {path}")
        found += 1
    if not found:
        sys.exit("no target folders matched")


if __name__ == "__main__":
    main()
