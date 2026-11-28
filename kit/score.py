#!/usr/bin/env python3
"""score.py <kit folder> [--ref SLOT] [--sheet SLOT,SLOT,...] [--out DIR]

Image-quality and quality-vs-speed scores per handheld target, from a kit run made with --save-pictures:
<kit>/results-raw.txt (or runs/base/results-raw.txt) and <kit>/pictures/<target>/<slot>-<still|moving>.png plus
native-<still|moving>.png (the scene rendered natively at the output size).

Per target and slot:
  ms         median upscaler time (R lines)
  SSIM       structural similarity to the native frame, luma, Gaussian 11x11 window (sigma 1.5), worse of still and
             moving, x100 (100 = identical to the native frame), after aligning the slot's frame to the native one:
             a constant sub-pixel offset (FSR 4 sits ~0.4 px off this pixel-quantised scene) is invisible but costs SSIM,
             so the offset is measured by phase correlation (within +-3 px) and removed by an exact Fourier shift of the
             slot's frame (no filtering of the native frame)
  shift      that offset on the still scene, px (dx,dy)
  PSNR       dB against the native frame after the same alignment (luma, 8 px border left out), worse scene
  speedup    the reference slot's ms / this slot's ms (reference: full FSR 4, the kit's 0-amd-fsr4 slot)
  kept       SSIM / the reference's SSIM: the share of full FSR 4's picture quality kept (can exceed 1)
  value      speedup x kept: quality-adjusted speed (1.00 = full FSR 4; 2.00 = twice as fast at its quality)
  pareto     * when no other slot is both at least as fast and at least as close to the native frame (and better in one)

--sheet writes side-by-side crops (the same detail-rich region from each slot, 2x nearest-neighbour) to
<out>/<target>-<scene>.png, native first, then the given slots. Needs numpy, scipy and Pillow.
"""
import collections
import os
import statistics
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

ORDER = [f"{s} {m}" for s in ("1280x800", "1920x1080", "1920x1200") for m in ("B", "P", "UP")]
SCENES = ("still", "moving")


def safe(s):
    return "".join(c if c.isalnum() or c in "-." else "_" for c in s)


def find(folder, name):
    """folder/name, matched case-insensitively (the kit writes to NTFS, which may change the case of names)."""
    if os.path.isdir(folder):
        for n in os.listdir(folder):
            if n.lower() == name.lower():
                return os.path.join(folder, n)
    return os.path.join(folder, name)


def luma(path):
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255.0
    return a @ np.array([0.2126, 0.7152, 0.0722])


def offset(x, y, reach=3):
    """(dy, dx) with y shifted by it best matching x: phase-correlation peak within +-reach px, parabolic sub-pixel fit."""
    fx, fy = np.fft.fft2(x - x.mean()), np.fft.fft2(y - y.mean())
    c = fx * np.conj(fy)
    r = np.fft.ifft2(c / (np.abs(c) + 1e-12)).real
    h, w = r.shape
    best = max(((r[dy % h, dx % w], dy, dx) for dy in range(-reach, reach + 1) for dx in range(-reach, reach + 1)))
    _, dy, dx = best
    sub = lambda m, c0, p: 0.5 * (m - p) / (m - 2 * c0 + p) if (m - 2 * c0 + p) != 0 else 0.0
    fy_ = sub(r[(dy - 1) % h, dx % w], r[dy % h, dx % w], r[(dy + 1) % h, dx % w])
    fx_ = sub(r[dy % h, (dx - 1) % w], r[dy % h, dx % w], r[dy % h, (dx + 1) % w])
    return dy + fy_, dx + fx_


def shifted(y, dy, dx):
    """y moved by (dy, dx) px with an exact (band-limited) Fourier shift."""
    ky = np.fft.fftfreq(y.shape[0])[:, None]
    kx = np.fft.fftfreq(y.shape[1])[None, :]
    return np.fft.ifft2(np.fft.fft2(y) * np.exp(-2j * np.pi * (ky * dy + kx * dx))).real


def ssim(x, y):
    c1, c2 = 0.01 ** 2, 0.03 ** 2
    f = lambda a: gaussian_filter(a, 1.5, truncate=3.5)
    mx, my = f(x), f(y)
    vx, vy, cxy = f(x * x) - mx * mx, f(y * y) - my * my, f(x * y) - mx * my
    m = ((2 * mx * my + c1) * (2 * cxy + c2)) / ((mx * mx + my * my + c1) * (vx + vy + c2))
    return float(m[5:-5, 5:-5].mean())


def read_raw(kit):
    path = next(p for p in (os.path.join(kit, "results-raw.txt"), os.path.join(kit, "runs", "base", "results-raw.txt"))
                if os.path.exists(p))
    times, slots = collections.defaultdict(list), []
    for line in open(path, encoding="utf-8", errors="replace"):
        f = line.rstrip("\n").split("|")
        if f[0] == "R" and len(f) > 11:
            try:
                ms = float(f[7])
            except ValueError:
                continue
            times[(f[3], f[1])].append(ms)
            if f[1] not in slots:
                slots.append(f[1])
    return times, slots


def crop_box(native, w=256, h=160):
    """The w x h window with the most edge energy in the native frame (the same box for every slot)."""
    g = np.abs(np.diff(native, axis=0))[:, :-1] + np.abs(np.diff(native, axis=1))[:-1, :]
    best, box = -1.0, (0, 0)
    for y in range(0, g.shape[0] - h, h // 2):
        for x in range(0, g.shape[1] - w, w // 2):
            e = g[y:y + h, x:x + w].sum()
            if e > best:
                best, box = e, (x, y)
    return box[0], box[1], box[0] + w, box[1] + h


def sheet(pdir, tgt, scene, slots, out, labels):
    nat = find(pdir, f"native-{scene}.png")
    if not os.path.exists(nat):
        return None
    box = crop_box(luma(nat))
    tiles = [("native", nat)] + [(labels.get(s, s), find(pdir, f"{safe(s)}-{scene}.png")) for s in slots]
    tiles = [(n, p) for n, p in tiles if os.path.exists(p)]
    w, h = (box[2] - box[0]) * 2, (box[3] - box[1]) * 2
    img = Image.new("RGB", (len(tiles) * (w + 6), h + 22), (32, 32, 32))
    d = ImageDraw.Draw(img)
    for i, (name, p) in enumerate(tiles):
        img.paste(Image.open(p).convert("RGB").crop(box).resize((w, h), Image.NEAREST), (i * (w + 6), 22))
        d.text((i * (w + 6) + 4, 4), name, fill=(240, 240, 240))
    os.makedirs(out, exist_ok=True)
    dst = os.path.join(out, f"{safe(tgt)}-{scene}.png")
    img.save(dst, optimize=True)
    return dst


def main():
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        sys.exit(__doc__)
    kit, ref, sheet_slots, out = args[0], "0-amd-fsr4", None, None
    if "--ref" in args:
        ref = args[args.index("--ref") + 1]
    if "--sheet" in args:
        sheet_slots = args[args.index("--sheet") + 1].split(",")
    out = args[args.index("--out") + 1] if "--out" in args else os.path.join(kit, "sheets")
    times, slots = read_raw(kit)
    pics = os.path.join(kit, "pictures")

    print("| target | slot | ms | SSIM | shift px | PSNR dB | speedup | kept | value | pareto |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|:---:|")
    for tgt in ORDER:
        pdir = find(pics, safe(tgt))
        rows = []
        for s in slots:
            v = times.get((tgt, s))
            if not v:
                continue
            q, p, sh = [], [], None
            for sc in SCENES:
                a, b = find(pdir, f"native-{sc}.png"), find(pdir, f"{safe(s)}-{sc}.png")
                if os.path.exists(a) and os.path.exists(b):
                    x, y = luma(a), luma(b)
                    dy, dx = offset(x, y)
                    ya = shifted(y, dy, dx)
                    q.append(ssim(x, ya))
                    mse = float(((x - ya)[8:-8, 8:-8] ** 2).mean())
                    p.append(10 * np.log10(1 / mse) if mse > 0 else 99.0)
                    if sc == "still":
                        sh = f"{dx:+.2f},{dy:+.2f}"
            rows.append([s, statistics.median(v), min(q) * 100 if q else None, min(p) if p else None, sh])
        base = next((r for r in rows if r[0] == ref), None)
        for r in rows:
            sp = base[1] / r[1] if base else None
            kept = r[2] / base[2] if base and base[2] and r[2] is not None else None
            r += [sp, kept, sp * kept if sp and kept else None]
        for r in rows:
            r.append(r[2] is not None and not any(
                o is not r and o[2] is not None and o[1] <= r[1] and o[2] >= r[2] and (o[1] < r[1] or o[2] > r[2])
                for o in rows))
        fmt = lambda x, f: "-" if x is None else f % x
        for s, ms, q, db, sh, sp, kept, val, par in rows:
            print(f"| {tgt} | {s} | {ms:.2f} | {fmt(q, '%.1f')} | {sh or '-'} | {fmt(db, '%.1f')} | {fmt(sp, '%.2fx')} | "
                  f"{fmt(kept, '%.3f')} | {fmt(val, '%.2f')} | {'*' if par else ''} |")
        if sheet_slots:
            for sc in SCENES:
                sheet(pdir, tgt, sc, sheet_slots, out, {"0-amd-fsr4": "FSR 4 full", "lite-lossy": "lt15"})


if __name__ == "__main__":
    main()
