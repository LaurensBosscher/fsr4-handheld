#!/usr/bin/env python3
"""panel_score.py <kit folder> [--filter bilinear|lanczos|fsr1] [--panel WxH]
                  [--sharpness STOPS] [--half]

Panel comparison from a kit run made with `--panel 1920x1200 --panel-targets --save-pictures`.
For every target/slot: scale the saved output PNG to the panel with gamescope's default filter
(bilinear), lanczos, or `fsr1` (gamescope's --filter fsr: EASU then RCAS, see kit/fsr1.py),
align it to the panel-size native truth by phase correlation + Fourier shift, and score SSIM
(luma, Gaussian 11x11 sigma 1.5, worse of still/moving), exactly as kit/score.py does. 800p
targets use panel-native-*.png from `tools/native_ref.py --panel` (generated here if absent).
The no-upscaler baseline is the 1280x800 native frame scaled to the panel the same way.

--sharpness is RCAS's sharpness in stops (default 0.1: GAMESCOPE_FSR_SHARPNESS=1, the value
measured on the Ayaneo 2; gamescope's own default is 2 = 0.2 stops, main.cpp:319). --half runs
the FP16 EASU (cs_easu_fp16.comp), which gamescope selects on GPUs with shaderFloat16.
Frames already at panel size are left untouched: gamescope runs no FSR at 1:1
(steamcompmgr.cpp:3382-3384).

Cost model: total_ms = game_ms_native1200 * render_px/panel_px + upscaler_ms for game_ms 10/20/30.
"""
import collections
import os
import statistics
import subprocess
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fsr1  # noqa: E402  (kit/fsr1.py, the FSR 1 port)

TARGETS = ["1280x800 Q", "1280x800 B", "1280x800 P", "1280x800 UP",
           "1440x900 Q", "1440x900 B", "1440x900 P", "1440x900 UP",
           "1680x1050 Q", "1680x1050 B", "1680x1050 P", "1680x1050 UP",
           "1920x1200 Q", "1920x1200 B", "1920x1200 P", "1920x1200 UP",
           "1280x800 native"]
SCENES = ("still", "moving")
FILTERS = {"bilinear": Image.BILINEAR, "lanczos": Image.LANCZOS}


def scale_to_panel(img, panel, filt, sharpness=0.1, half=False):
    """Scale a saved output to the panel the way gamescope would.

    fsr1: EASU + RCAS (kit/fsr1.py).  Frames already at panel size are returned unchanged: with
    no scaling gamescope does not use FSR at all (steamcompmgr.cpp:3382-3384).
    """
    if img.size == panel:
        return img
    if filt == "fsr1":
        return Image.fromarray(fsr1.upscale_uint8(np.asarray(img.convert("RGB")), (panel[1], panel[0]),
                                                  sharpness=sharpness, half=half))
    return img.resize(panel, FILTERS[filt])


def safe(s):
    return "".join(c if c.isalnum() or c in "-." else "_" for c in s)


def find(folder, name):
    if os.path.isdir(folder):
        for n in os.listdir(folder):
            if n.lower() == name.lower():
                return os.path.join(folder, n)
    return os.path.join(folder, name)


def luma_array(rgb):
    a = np.asarray(rgb, dtype=np.float64) / 255.0
    return a @ np.array([0.2126, 0.7152, 0.0722])


def luma(path):
    return luma_array(Image.open(path).convert("RGB"))


def offset(x, y, reach=3):
    fx, fy = np.fft.fft2(x - x.mean()), np.fft.fft2(y - y.mean())
    c = fx * np.conj(fy)
    r = np.fft.ifft2(c / (np.abs(c) + 1e-12)).real
    h, w = r.shape
    best = max((r[dy % h, dx % w], dy, dx) for dy in range(-reach, reach + 1) for dx in range(-reach, reach + 1))
    _, dy, dx = best
    sub = lambda m, c0, p: 0.5 * (m - p) / (m - 2 * c0 + p) if (m - 2 * c0 + p) != 0 else 0.0
    fy_ = sub(r[(dy - 1) % h, dx % w], r[dy % h, dx % w], r[(dy + 1) % h, dx % w])
    fx_ = sub(r[dy % h, (dx - 1) % w], r[dy % h, dx % w], r[dy % h, (dx + 1) % w])
    return dy + fy_, dx + fx_


def shifted(y, dy, dx):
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
    times, render, slots = collections.defaultdict(list), {}, []
    for line in open(path, encoding="utf-8", errors="replace"):
        f = line.rstrip("\n").split("|")
        if f[0] == "R" and len(f) > 11:
            try:
                ms = float(f[7])
            except ValueError:
                continue
            times[(f[3], f[1])].append(ms)
            render[(f[3], f[1])] = f[4]
            if f[1] not in slots:
                slots.append(f[1])
    return times, render, slots


def px_size(a):
    w, h = a.split("x")
    return int(w) * int(h)


def ensure_panel_native(kit, panel, tool):
    need = False
    for name in TARGETS:
        d = find(os.path.join(kit, "pictures"), safe(name))
        if os.path.isdir(d) and name.startswith("1280x800"):
            if not os.path.exists(find(d, "panel-native-still.png")):
                need = True
    if need:
        cmd = [sys.executable, tool, kit, "--panel", f"{panel[0]}x{panel[1]}"]
        print("running", " ".join(cmd), file=sys.stderr)
        subprocess.run(cmd, check=True)


def main():
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        sys.exit(__doc__)
    kit = args.pop(0)
    filt = "bilinear"
    panel = (1920, 1200)
    sharpness = 0.1
    half = False
    tool = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "native_ref.py")
    while args:
        a = args.pop(0)
        if a == "--filter":
            filt = args.pop(0).lower()
        elif a == "--sharpness":
            sharpness = float(args.pop(0))
        elif a == "--half":
            half = True
        elif a == "--panel":
            w, h = args.pop(0).lower().split("x")
            panel = (int(w), int(h))
        elif a == "--native-ref":
            tool = args.pop(0)
        else:
            sys.exit(f"unknown option {a}\n{__doc__}")
    if filt not in FILTERS and filt != "fsr1":
        sys.exit(f"--filter must be one of {list(FILTERS) + ['fsr1']}")
    ensure_panel_native(kit, panel, tool)
    times, render, slots = read_raw(kit)
    pics = os.path.join(kit, "pictures")
    panel_px = panel[0] * panel[1]
    rows = []
    for tgt in TARGETS:
        pdir = find(pics, safe(tgt))
        if not os.path.isdir(pdir):
            continue
        out_w, out_h = map(int, tgt.split()[0].split("x"))
        for slot in slots:
            v = times.get((tgt, slot))
            if not v:
                continue
            q = []
            rw, rh = map(int, render[(tgt, slot)].split("x"))
            for sc in SCENES:
                nat = find(pdir, "panel-native-%s.png" % sc if out_h != panel[1] else "native-%s.png" % sc)
                cand = find(pdir, f"{safe(slot)}-{sc}.png")
                if not (os.path.exists(nat) and os.path.exists(cand)):
                    q = []
                    break
                x = luma(nat)
                img = scale_to_panel(Image.open(cand).convert("RGB"), panel, filt, sharpness, half)
                y = luma_array(img)
                dy, dx = offset(x, y)
                q.append(ssim(x, shifted(y, dy, dx)))
            if q:
                rows.append([tgt, slot, f"{rw}x{rh}", rw * rh / panel_px, statistics.median(v), min(q) * 100])
    # no-upscaler baseline: point-sampled 1280x800 native, scaled to the panel
    base_dir = find(pics, safe("1280x800 B"))
    if os.path.isdir(base_dir):
        q = []
        for sc in SCENES:
            nat = find(base_dir, "native-%s.png" % sc)
            if not os.path.exists(nat):
                q = []
                break
            img = scale_to_panel(Image.open(nat).convert("RGB"), panel, filt, sharpness, half)
            x = luma(find(base_dir, "panel-native-%s.png" % sc))
            y = luma_array(img)
            dy, dx = offset(x, y)
            q.append(ssim(x, shifted(y, dy, dx)))
        if q:
            rows.append(["1280x800 native", "no upscaler", "1280x800", 1280 * 800 / panel_px, 0.0, min(q) * 100])
    if not rows:
        sys.exit("no target/slot rows with pictures (run with --panel-targets --save-pictures)")
    # Pareto over (upscaler ms, SSIM): no other row is at least as fast and at least as close.
    for r in rows:
        r.append(not any(o is not r and o[4] <= r[4] and o[5] >= r[5] and (o[4] < r[4] or o[5] > r[5]) for o in rows))
    print(f"| target | slot | render | render/panel | upscaler ms | SSIM | total ms (10/20/30) | pareto |")
    print("|---|---|---|---:|---:|---:|---:|:---:|")
    for tgt, slot, rend, frac, ms, q, par in rows:
        totals = "/".join(f"{g * frac + ms:.1f}" for g in (10, 20, 30))
        print(f"| {tgt} | {slot} | {rend} | {frac:.2f} | {ms:.2f} | {q:.1f} | {totals} | {'*' if par else ''} |")
    if filt == "fsr1":
        filt = f"fsr1 (RCAS {sharpness:g} stops, {'FP16' if half else 'FP32'} EASU)"
    print("\nSSIM is x100 against the panel native truth after sub-pixel alignment; higher is better. "
          f"Filter: {filt}. total_ms = game_ms_1200 * render/panel + upscaler_ms.")


if __name__ == "__main__":
    main()
