"""Score fused Cross12 sharpness levels with CGVQM-2 and CGVQM-5."""
from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch

ROOT = Path(os.environ.get("CGVQM_WORKSPACE", Path.cwd()))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import score as sc  # noqa: E402
import sharp_sweep as sw  # noqa: E402

LEVELS = [0.0, 0.1, 0.2, 0.4, 0.8]


def process_scene(args):
    scene, frames, levels, threads = args
    torch.set_num_threads(threads)
    meta = json.loads((ROOT / "work/meta.json").read_text())
    src, ref = sw.load_frames(scene, frames)
    n = src.shape[0]
    dists = []
    for lv in levels:
        frames_out = np.empty((n, sw.N_OUT, sw.N_OUT, 3), dtype=np.uint8)
        for i in range(n):
            frames_out[i] = sw.render_frame(src[i], lv)
        dists.append(frames_out)
    row = {"scene": scene, "levels": levels, "variants": []}
    for lv, d in zip(levels, dists):
        row["variants"].append({
            "level": lv,
            "rgb_rmse": float(np.sqrt(np.mean((d.astype(np.float32) - ref.astype(np.float32)) ** 2))),
        })
    for kind in ("cgvqm-2", "cgvqm-5"):
        model = sc.load_model(kind)
        t0 = time.time()
        res = sc.score_video(model, ref, dists, meta[scene]["fps"], batch=4)
        print(f"{scene} {kind}: {time.time() - t0:.0f}s", flush=True)
        for out, r in zip(row["variants"], res):
            out[kind] = r["q_mean"]
            out[kind + "-max"] = r["q_max"]
        del model
    print(json.dumps(row), flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenes", nargs="*", default=["Bistro", "Bridge", "Clothes", "Street"])
    ap.add_argument("--frames", type=int, default=30)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--levels", nargs="*", type=float, default=LEVELS)
    ap.add_argument("--out", default=str(ROOT / "results/sharpness-cgvqm.json"))
    args = ap.parse_args()
    tasks = [(s, args.frames, args.levels, args.threads) for s in args.scenes]
    rows = []
    if args.workers <= 1:
        for task in tasks:
            rows.append(process_scene(task))
    else:
        with ProcessPoolExecutor(max_workers=args.workers,
                                 mp_context=multiprocessing.get_context("spawn")) as pool:
            rows = list(pool.map(process_scene, tasks))
    Path(args.out).write_text(json.dumps(rows, indent=2))
    for lv in args.levels:
        vals = [next(v for v in r["variants"] if v["level"] == lv) for r in rows]
        print(f"mean lv={lv}: rmse={np.mean([v['rgb_rmse'] for v in vals]):.4f} "
              f"cgvqm2={np.mean([v['cgvqm-2'] for v in vals]):.3f} "
              f"cgvqm5={np.mean([v['cgvqm-5'] for v in vals]):.3f}", flush=True)


if __name__ == "__main__":
    main()
