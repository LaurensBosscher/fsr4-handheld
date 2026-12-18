"""Reproduce the PR's 40-screenshot RGB RMSE comparison with the same MAKO 5.8
and PR Cross12 production binaries used for the CGVQD benchmark."""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(os.environ.get("CGVQM_WORKSPACE", Path.cwd()))
SHOTS = Path(os.environ.get("CGVQM_SCREENSHOTS",
                            Path.home() / "dev/fsr4-handheld/.cache/ls1/screenshots/public"))
MAKO58 = Path(os.environ.get("MAKO58_CLI",
                             Path.home() / "checkouts/cgvqm-mako58/engine/build/mako-cli/mako-cli"))
CROSS12 = Path(os.environ.get("CROSS12_CLI",
                              Path.home() / "checkouts/cgvqm-cross12/engine/build/mako-cli/mako-cli"))
LVP = os.environ.get("VK_ICD_FILENAMES", "/usr/share/vulkan/icd.d/lvp_icd.json")

VARIANTS = {
    "mako": (MAKO58, ["-m", "mako", "-s", "0"]),
    "mako+smaa": (MAKO58, ["-m", "mako", "--anti-aliasing", "-s", "0"]),
    "mako-s08": (MAKO58, ["-m", "mako", "-s", "0.8"]),
    "mako-s08+smaa": (MAKO58, ["-m", "mako", "--anti-aliasing", "-s", "0.8"]),
    "cross12": (CROSS12, ["-m", "cross12", "-s", "0"]),
    "cross12+smaa": (CROSS12, ["-m", "cross12-smaa", "-s", "0"]),
}


def reduce_axis(a, numerator, denominator, axis):
    a = np.moveaxis(a, axis, 0)
    blocks = a.reshape(-1, numerator, *a.shape[1:])
    left = numerator * np.arange(denominator)[:, None]
    start = denominator * np.arange(numerator)
    overlap = np.maximum(0, np.minimum(left + numerator, start + denominator) - np.maximum(left, start))
    kernel = overlap.astype(a.dtype) / numerator
    reduced = np.einsum("bi...,oi->bo...", blocks, kernel).reshape(-1, *a.shape[1:])
    return np.moveaxis(reduced, 0, axis)


def render(binary, args, low_rgb):
    h, w = low_rgb.shape[:2]
    ow, oh = w * 3 // 2, h * 3 // 2
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "in.rgba"
        dst = Path(tmp) / "out.rgba"
        rgba = np.empty((h, w, 4), np.uint8)
        rgba[..., :3] = low_rgb
        rgba[..., 3] = 255
        rgba.tofile(src)
        env = os.environ.copy()
        env.update({"VK_ICD_FILENAMES": LVP, "LP_NUM_THREADS": "4",
                    "MAKO_SPATIAL_STREAM_IN": str(src),
                    "MAKO_SPATIAL_STREAM_OUT": str(dst)})
        subprocess.run([str(binary), "spatial-quality-regression", "-w", str(ow), "-h", str(oh),
                        "-f", "1.5", "-c", "crowd", "--no-fp16", *args],
                       env=env, check=True, capture_output=True, text=True)
        out = np.fromfile(dst, np.uint8).reshape(oh, ow, 4)
        return out[..., :3]


def main():
    paths = sorted(SHOTS.glob("*/*.jpg"))
    assert len(paths) == 40, len(paths)
    rows = []
    for i, path in enumerate(paths):
        with Image.open(path) as im:
            ref = im.convert("RGB")
        if ref.size == (3840, 2160):
            ref = ref.resize((1920, 1080), Image.Resampling.BOX)
        w, h = ref.width // 3 * 3, ref.height // 3 * 3
        ref = ref.crop((0, 0, w, h))
        ref_a = np.asarray(ref)
        low = np.clip(np.rint(reduce_axis(reduce_axis(ref_a.astype(np.float32), 3, 2, 0), 3, 2, 1)),
                      0, 255).astype(np.uint8)
        sy, sx = h // 12, w // 12
        region = np.s_[sy:-sy, sx:-sx]
        center = ref_a[region].astype(np.float32)
        row = {"title": path.parent.name, "file": path.name}
        for name, (binary, args) in VARIANTS.items():
            out = render(binary, args, low)
            row[name] = float(np.sqrt(np.mean((out[region].astype(np.float32) - center) ** 2)))
        rows.append(row)
        print(i + 1, path.name, " ".join(f"{k}={row[k]:.3f}" for k in VARIANTS), flush=True)
    fields = ["title", "file", *VARIANTS]
    out = ROOT / "results/screenshot-rmse.csv"
    with open(out, "w", newline="") as fh:
        import csv
        wtr = csv.DictWriter(fh, fieldnames=fields)
        wtr.writeheader()
        wtr.writerows(rows)
    print("\nmeans:")
    for k in VARIANTS:
        print(f"{k:14s} {np.mean([r[k] for r in rows]):.3f}")
    base = np.mean([r["mako"] for r in rows])
    for k in VARIANTS:
        print(f"{k:14s} vs mako s0: {(np.mean([r[k] for r in rows]) / base - 1) * 100:+.1f}%")


if __name__ == "__main__":
    main()
