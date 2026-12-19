"""Offline replica of the production 1.5x Cross12 shader for sharpness sweeps.

Validated against the stored CGVQD Cross12 outputs before use.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(os.environ.get("CGVQM_WORKSPACE", Path.cwd()))
REPO_CGVQM = Path(__file__).resolve().parent
H_IN = 680
N_OUT = 1020


def cubic_at(t: np.ndarray) -> np.ndarray:
    frac = t - np.floor(t)
    t2 = frac * frac
    t3 = t2 * frac
    return np.stack([
        -0.5 * frac + t2 - 0.5 * t3,
        1.0 - 2.5 * t2 + 1.5 * t3,
        0.5 * frac + 2.0 * t2 - 1.5 * t3,
        -0.5 * t2 + 0.5 * t3,
    ], axis=-1)


def phase_frac(p: int, s: int) -> float:
    t = (s + 0.5) * (p - 1) / p - 0.5
    return float(t - np.floor(t))


def load_table() -> np.ndarray:
    # (phaseY, phaseX, row, col). The workspace copy wins; the committed copy is
    # the exact table used by the frozen CGVQM sharpness results.
    workspace_table = ROOT / "tables/phase-1.5.npy"
    table_path = workspace_table if workspace_table.exists() else REPO_CGVQM / "phase-1.5.npy"
    return np.load(table_path).reshape(3, 3, 4, 4)


def build_geometry():
    x = np.arange(N_OUT, dtype=np.int64)
    # A/B/C phases per output x; x=3k-1 -> A phase2, 3k -> B phase0, 3k+1 -> C phase1
    rem = x % 3
    phase_x = np.where(rem == 2, 2, np.where(rem == 0, 0, 1)).astype(np.int64)
    # inner source start base_x: A/B use bx-1 with bx=2k-1 where k=(x+1)//3 or x//3
    k = np.where(rem == 2, (x + 1) // 3, np.where(rem == 0, x // 3, (x - 1) // 3))
    bx = 2 * k - 1
    base_x = np.where(rem == 1, bx, bx - 1)
    # base_x for A/B = bx-1; C = bx
    wx = cubic_at((phase_x + 0.5) * 2 / 3 - 0.5)
    wx_pair = np.stack([wx[:, 0] + wx[:, 1], wx[:, 2] + wx[:, 3]], axis=-1)

    y = np.arange(N_OUT, dtype=np.int64)
    phase_y = (y % 3).astype(np.int64)
    cell_y = y // 3
    by = y - cell_y - 1
    wy = cubic_at((phase_y + 0.5) * 2 / 3 - 0.5)
    luma = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    tx = np.array([phase_frac(3, i) for i in range(3)], dtype=np.float32)
    ty = np.array([phase_frac(3, i) for i in range(3)], dtype=np.float32)
    return dict(base_x=base_x, wx=wx, wx_pair=wx_pair, phase_x=phase_x,
                by=by, wy=wy, phase_y=phase_y, luma=luma, tx=tx, ty=ty)


GEOM = build_geometry()
TABLE = load_table()


def clip_idx(a: np.ndarray) -> np.ndarray:
    return np.clip(a, 0, H_IN - 1)


def render_frame(src: np.ndarray, sharpness_input: float) -> np.ndarray:
    """src uint8 (680,680,3) -> uint8 (1020,1020,3)."""
    g = GEOM
    s = shared = float(sharpness_input) * 0.625
    srcf = src.astype(np.float32) / 255.0
    lum = srcf @ g["luma"].astype(np.float32)

    by = g["by"]
    bx = g["base_x"]
    phase_y = g["phase_y"][:, None]
    phase_x = g["phase_x"][None, :]
    tx = g["tx"][g["phase_x"]][None, :]
    ty = g["ty"][g["phase_y"]][:, None]

    # source rows per output y (clamped)
    rows = [clip_idx(by + srow) for srow in (-1, 0, 1, 2)]
    # gather RGB and luma windows
    Ys = []
    row_rgb = []
    wx = g["wx"][None, :, :]
    wx_pair = g["wx_pair"][None, :, :]
    for idx, iy in enumerate(rows):
        rgb_rows = srcf[iy]
        lum_rows = lum[iy]
        if idx in (0, 3):
            # outer rows: folded two middle taps at base_x+1, base_x+2
            ix0 = clip_idx(bx + 1)
            ix1 = clip_idx(bx + 2)
            rgb = rgb_rows[:, ix0, :] * wx_pair[:, :, 0, None] + rgb_rows[:, ix1, :] * wx_pair[:, :, 1, None]
            l0 = lum_rows[:, ix0]
            l1 = lum_rows[:, ix1]
            vec = np.zeros((N_OUT, N_OUT, 4), dtype=np.float32)
            vec[:, :, 1] = l0
            vec[:, :, 2] = l1
            Ys.append(vec)
        else:
            rgb = np.zeros((N_OUT, N_OUT, 3), dtype=np.float32)
            vec = np.zeros((N_OUT, N_OUT, 4), dtype=np.float32)
            for c in range(4):
                ix = clip_idx(bx + c)
                rgb += rgb_rows[:, ix, :] * wx[:, :, c, None]
                vec[:, :, c] = lum_rows[:, ix]
            Ys.append(vec)
        row_rgb.append(rgb)

    # base = sum_s wy[y,s] * row_rgb_s
    base = np.zeros((N_OUT, N_OUT, 3), dtype=np.float32)
    for i in range(4):
        base += row_rgb[i] * g["wy"][:, i][:, None, None]

    y0, y1, y2, y3 = Ys
    center = y1[:, :, 1]

    # detail from folded phase table
    W = TABLE[phase_y[:, :, None], phase_x[:, :, None]] if False else None
    # advanced indexing table: shape (1020,1020,4,4)
    W = TABLE[phase_y, phase_x]
    detail = np.zeros((N_OUT, N_OUT), dtype=np.float32)
    for srow, ys in enumerate((y0, y1, y2, y3)):
        diff = ys - center[:, :, None]
        detail += np.sum(diff * W[:, :, srow, :], axis=-1)

    # separable discrete Laplacian
    d11 = y1[:, :, 1] - 0.25 * (y0[:, :, 1] + y2[:, :, 1] + y1[:, :, 0] + y1[:, :, 2])
    d12 = y1[:, :, 2] - 0.25 * (y0[:, :, 2] + y2[:, :, 2] + y1[:, :, 1] + y1[:, :, 3])
    d21 = y2[:, :, 1] - 0.25 * (y1[:, :, 1] + y3[:, :, 1] + y2[:, :, 0] + y2[:, :, 2])
    d22 = y2[:, :, 2] - 0.25 * (y1[:, :, 2] + y3[:, :, 2] + y2[:, :, 1] + y2[:, :, 3])
    lap = (1.0 - ty) * ((1.0 - tx) * d11 + tx * d12) + ty * ((1.0 - tx) * d21 + tx * d22)

    # central 2x2 source box (rows by, by+1; cols base_x+1, base_x+2)
    r1 = rows[1]
    r2 = rows[2]
    c1 = clip_idx(bx + 1)
    c2 = clip_idx(bx + 2)
    p11 = srcf[r1[:, None], c1[None, :], :]
    p12 = srcf[r1[:, None], c2[None, :], :]
    p21 = srcf[r2[:, None], c1[None, :], :]
    p22 = srcf[r2[:, None], c2[None, :], :]
    lo = np.minimum(np.minimum(p11, p12), np.minimum(p21, p22))
    hi = np.maximum(np.maximum(p11, p12), np.maximum(p21, p22))
    margin = (hi - lo) * 0.125
    base_value = np.clip(base, lo - margin, hi + margin)
    if s > 0.0:
        rgb = base_value + np.clip((detail + s * lap)[:, :, None], -0.10, 0.10)
        halo = margin + 0.02
        rgb = np.clip(rgb, lo - halo, hi + halo)
    else:
        rgb = base_value + np.clip(detail[:, :, None], -0.05, 0.05)
    out = np.rint(np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8)
    return out


def load_frames(scene: str, frames: int) -> tuple[np.ndarray, np.ndarray]:
    meta = json.loads((ROOT / "work/meta.json").read_text())
    n = min(frames, meta[scene]["frames"])
    src = np.fromfile(ROOT / f"work/input/{scene}.rgba", np.uint8,
                      count=n * H_IN * H_IN * 4).reshape(n, H_IN, H_IN, 4)[:, :, :, :3]
    ref = np.fromfile(ROOT / f"work/ref/{scene}.rgb", np.uint8,
                      count=n * N_OUT * N_OUT * 3).reshape(n, N_OUT, N_OUT, 3)
    return src, ref


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenes", nargs="*", default=None)
    ap.add_argument("--frames", type=int, default=5)
    ap.add_argument("--levels", nargs="*", type=float,
                    default=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    meta = json.loads((ROOT / "work/meta.json").read_text())
    scenes = args.scenes or sorted(meta)
    rows = []
    for scene in scenes:
        src, ref = load_frames(scene, args.frames)
        if args.validate:
            # compare model sharp 0 against stored old cross12 output if frames match
            n = src.shape[0]
            old = np.fromfile(ROOT / f"work/out/cross12/{scene}.rgba", np.uint8,
                              count=n * N_OUT * N_OUT * 4).reshape(n, N_OUT, N_OUT, 4)[:, :, :, :3]
            pred = np.stack([render_frame(src[i], 0.0) for i in range(n)])
            diff = np.abs(pred.astype(np.int16) - old.astype(np.int16))
            print(f"{scene}: model-vs-old max={diff.max()} mean={diff.mean():.4f} rmse(old)={np.sqrt(np.mean((old.astype(np.float32)-ref)**2)):.4f} rmse(model)={np.sqrt(np.mean((pred.astype(np.float32)-ref)**2)):.4f}", flush=True)
        else:
            vals = {}
            for lv in args.levels:
                errs = []
                for i in range(src.shape[0]):
                    out = render_frame(src[i], lv)
                    errs.append(np.mean((out.astype(np.float32) - ref[i].astype(np.float32)) ** 2))
                vals[lv] = float(np.sqrt(np.mean(errs)))
            rows.append({"scene": scene, "rmse": vals})
            print(scene, " ".join(f"{k:.1f}:{v:.4f}" for k, v in vals.items()), flush=True)
    if rows:
        # aggregate mean RMSE over scenes
        aggs = {}
        for lv in args.levels:
            aggs[lv] = float(np.mean([r["rmse"][lv] for r in rows]))
        print("mean", " ".join(f"{k:.1f}:{v:.4f}" for k, v in aggs.items()))
        if args.out:
            Path(args.out).write_text(json.dumps({"rows": rows, "mean": aggs}, indent=2))


if __name__ == "__main__":
    main()
