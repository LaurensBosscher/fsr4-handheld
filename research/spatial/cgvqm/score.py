"""Score MAKO 5.8 vs Cross12 outputs on CGVQD clips with CGVQM-2 and CGVQM-5.

Implements the run_cgvqm patch loop (IntelLabs/CGVQM cgvqm.py) directly on raw
Frame arrays so no lossy video re-encode enters the measurement. Reference
activations are computed once per patch and reused across variants; arithmetic
is identical to CGVQM.feature_diff (checked by validate_alignment()).
"""
from __future__ import annotations

import argparse
import csv
import json
import multiprocessing
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as Fn

ROOT = Path(os.environ.get("CGVQM_WORKSPACE", Path.cwd()))
sys.path.insert(0, os.environ.get("CGVQM_VENDOR", str(ROOT / "vendor/CGVQM")))
from utils import resnet18  # noqa: E402
from utils.utils import preprocess  # noqa: E402
from cgvqm import CGVQM, CGVQM_TYPE  # noqa: E402

W = H = 1020
VARIANTS = ["bilinear", "mako", "mako+smaa", "mako-s08", "mako-s08+smaa", "cross12", "cross12+smaa"]
METRICS = {"cgvqm-2": (CGVQM_TYPE.CGVQM_2, 3), "cgvqm-5": (CGVQM_TYPE.CGVQM_5, 6)}


def load_model(kind):
    cgvqm_type, num_layers = METRICS[kind]
    model = resnet18.r3d_18(weights=resnet18.R3D_18_Weights.DEFAULT)
    model.__class__ = CGVQM
    weights = ROOT / "vendor/CGVQM/weights" / f"{kind}.pickle"
    model.init_weights(str(weights), num_layers=num_layers)
    model.eval()
    return model


def levels_of(model, x):
    """Forward x=(N,C,T,H,W) through the CGVQM prefix, matching feature_diff."""
    out = [x]
    if model.num_layers == 1:
        return out
    h = model.stem(x)
    out.append(h)
    if model.num_layers == 2:
        return out
    h = model.layer1(h)
    out.append(h)
    if model.num_layers == 3:
        return out
    h = model.layer2(h)
    out.append(h)
    if model.num_layers == 4:
        return out
    h = model.layer3(h)
    out.append(h)
    if model.num_layers == 5:
        return out
    h = model.layer4(h)
    out.append(h)
    return out


def level_diff(a, b, w, normalize_channel, shape):
    eps = 1e-10
    if normalize_channel:
        a = a / (a.pow(2).sum(dim=1, keepdim=True).sqrt() + eps)
        b = b / (b.pow(2).sum(dim=1, keepdim=True).sqrt() + eps)
    sq = (a - b).pow(2)
    diff = (w * sq.mean([2, 3, 4], keepdim=True)).sum(dim=(1, 2, 3, 4))
    emap = (w * sq).sum(1, keepdim=True)
    emap = Fn.interpolate(emap, size=shape, mode="trilinear")
    return diff, emap


def score_patch(model, ref_levels, dist, shape, weights, alpha):
    """Return per-batch quality error and error maps for distorted batch dist."""
    dlevels = levels_of(model, dist)
    N = dist.shape[0]
    diff = torch.zeros(N)
    emap = torch.zeros(N, 1, *shape)
    for i, (a, b) in enumerate(zip(dlevels, ref_levels)):
        d, em = level_diff(b, a, weights[i], i > 0, shape)
        diff += d
        emap += em
    return alpha * diff, alpha * emap


def validate_alignment():
    """Our cached-reference arithmetic must equal CGVQM.feature_diff exactly."""
    torch.manual_seed(0)
    for kind in METRICS:
        model = load_model(kind)
        weights = torch.split(model.feature_weights.abs(), model.chns, dim=1)
        x = torch.randn(1, 3, 6, 32, 32)
        y = torch.randn(1, 3, 6, 32, 32)
        with torch.no_grad():
            q_ref, em_ref = model.feature_diff(x, y)
            rl = levels_of(model, x)
            q, em = score_patch(model, rl, y, x.shape[2:], weights, model.alpha)
        assert torch.allclose(q_ref, q[0], rtol=1e-5, atol=1e-6), (kind, q_ref.item(), q[0].item())
        assert torch.allclose(em_ref, em[0], rtol=1e-5, atol=1e-6), (kind, (em_ref - em[0]).abs().max().item())
        print(f"alignment {kind}: feature_diff={q_ref.item():.6f} cached={q[0].item():.6f}")


def score_video(model, ref_np, dists_np, fps, batch=7):
    """Mirror run_cgvqm loop: 4x4 patches, clip=min(fps,30), returns q stats + emap.

    ref_np/dists_np are (T,H,W,3) uint8 arrays; each patch is preprocessed on
    entry, which is bit-identical to preprocessing the whole clip first.
    """
    T, h, w, _ = ref_np.shape
    patch_scale = 4
    ps = (h // patch_scale, w // patch_scale)
    clip_size = int(min(fps, 30))
    assert h % ps[0] == 0 and w % ps[1] == 0 and T % clip_size == 0
    weights = torch.split(model.feature_weights.abs(), model.chns, dim=1)
    alpha = model.alpha
    n = len(dists_np)
    patch_errors = [[] for _ in range(n)]
    emap_sum = [torch.zeros(h, w) for _ in range(n)]
    with torch.no_grad():
        for i in range(0, T, clip_size):
            for y in range(0, h, ps[0]):
                for x in range(0, w, ps[1]):
                    rframes = ref_np[i:i + clip_size, y:y + ps[0], x:x + ps[1]]
                    rs = preprocess_clip(rframes).unsqueeze(0)
                    rl = levels_of(model, rs)
                    shape = rs.shape[2:]
                    for start in range(0, n, batch):
                        chunk = dists_np[start:start + batch]
                        d = torch.stack([preprocess_clip(
                            v[i:i + clip_size, y:y + ps[0], x:x + ps[1]]) for v in chunk])
                        q, em = score_patch(model, rl, d, shape, weights, alpha)
                        for k in range(len(chunk)):
                            patch_errors[start + k].append(q[k])
                            emap_sum[start + k][y:y + ps[0], x:x + ps[1]] += em[k, 0].sum(0)
    out = []
    for k in range(n):
        errs = torch.stack(patch_errors[k])
        out.append({
            "q_mean": float(100 - errs.mean()),
            "q_max": float(100 - errs.max()),
            "emap_mean_t": emap_sum[k] / T,
        })
    return out


def preprocess_clip(frames: np.ndarray) -> torch.Tensor:
    """frames: (T,H,W,3) uint8 -> (T,3,H,W) normalized float32 (utils.preprocess)."""
    tchw = torch.from_numpy(np.ascontiguousarray(frames.transpose(0, 3, 1, 2)))
    return preprocess(tchw)


def load_scene(scene, meta, frames):
    m = meta[scene]
    ref = np.fromfile(ROOT / f"work/ref/{scene}.rgb", np.uint8,
                      count=frames * H * W * 3).reshape(frames, H, W, 3)
    dists = {}
    for v in VARIANTS:
        raw = np.fromfile(ROOT / f"work/out/{v}/{scene}.rgba", np.uint8,
                          count=frames * H * W * 4).reshape(frames, H, W, 4)
        dists[v] = raw[:, :, :, :3]
    return ref, dists, m


def rmse_rows(scene, ref, dists):
    rows = []
    for v in VARIANTS:
        d = dists[v].astype(np.float32)
        r = ref.astype(np.float32)
        err = (d - r) ** 2
        rows.append({
            "scene": scene, "variant": v,
            "rgb_rmse": float(np.sqrt(err.mean())),
            "frame_rmse_mean": float(np.sqrt(err.mean(axis=(1, 2, 3))).mean()),
        })
    return rows


FIELDS = ["scene", "variant", "rgb_rmse", "frame_rmse_mean",
          "cgvqm-2", "cgvqm-2-max", "cgvqm-5", "cgvqm-5-max"]


def write_partial(scene, rows):
    for r in rows:
        for f in FIELDS:
            r.setdefault(f, "")
    partial = ROOT / f"results/rows/{scene}.csv"
    partial.parent.mkdir(parents=True, exist_ok=True)
    tmp = partial.with_suffix(".tmp")
    with open(tmp, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(partial)


def metric_done(rows, kind):
    return all(str(r.get(kind, "")).strip() != "" and str(r.get(kind + "-max", "")).strip() != ""
               for r in rows)


def partial_complete(scene):
    partial = ROOT / f"results/rows/{scene}.csv"
    if not partial.exists():
        return False
    rows = list(csv.DictReader(open(partial)))
    return (len(rows) == len(VARIANTS) and metric_done(rows, "cgvqm-2")
            and metric_done(rows, "cgvqm-5"))


def process_scene(args):
    scene, batch, frames, threads = args
    torch.set_num_threads(threads)
    meta = json.loads((ROOT / "work/meta.json").read_text())
    t0 = time.time()
    partial = ROOT / f"results/rows/{scene}.csv"
    old = list(csv.DictReader(open(partial))) if partial.exists() else None
    if old and len(old) == len(VARIANTS) and all(str(r.get("rgb_rmse", "")).strip() for r in old):
        rows = old
    else:
        rows = None
    ref_np, dist_np, m = load_scene(scene, meta, frames)
    if rows is None:
        rows = rmse_rows(scene, ref_np, dist_np)
    dists = [dist_np[v] for v in VARIANTS]
    del dist_np
    for kind in METRICS:
        if metric_done(rows, kind):
            continue
        model = load_model(kind)
        t1 = time.time()
        res = score_video(model, ref_np, dists, m["fps"], batch=batch)
        print(f"{scene} {kind}: {time.time() - t1:.0f}s", flush=True)
        np.savez_compressed(ROOT / f"results/emap-{kind}-{scene}.npz",
                            **{v: r["emap_mean_t"].numpy().astype(np.float32) for v, r in zip(VARIANTS, res)})
        for v, r in zip(VARIANTS, res):
            rows_by_v = next(x for x in rows if x["variant"] == v)
            rows_by_v[kind] = r["q_mean"]
            rows_by_v[kind + "-max"] = r["q_max"]
        write_partial(scene, rows)
        del model
    print(f"{scene}: total {time.time() - t0:.0f}s", flush=True)
    write_partial(scene, rows)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenes", nargs="*")
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--batch", type=int, default=7)
    ap.add_argument("--frames", type=int, default=30)
    ap.add_argument("--validate-only", action="store_true")
    args = ap.parse_args()
    if args.validate_only:
        validate_alignment()
        return
    meta = json.loads((ROOT / "work/meta.json").read_text())
    scenes = args.scenes or sorted(meta)
    pending = []
    for s in scenes:
        if partial_complete(s) and not args.force:
            continue
        pending.append(s)
    tasks = [(s, args.batch, args.frames, args.threads) for s in pending]
    if args.workers <= 1:
        for task in tasks:
            process_scene(task)
    elif tasks:
        with ProcessPoolExecutor(max_workers=args.workers,
                                 mp_context=multiprocessing.get_context("spawn")) as pool:
            list(pool.map(process_scene, tasks))
    all_rows = []
    for s in scenes:
        partial = ROOT / f"results/rows/{s}.csv"
        if partial.exists():
            all_rows.extend(csv.DictReader(open(partial)))
    out = ROOT / "results/scores.csv"
    with open(out, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(all_rows)
    print("wrote", out, len(all_rows), "rows")


if __name__ == "__main__":
    main()
