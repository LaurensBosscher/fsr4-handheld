"""Decode CGVQD reference clips, crop to exact 3:2 geometry, build 1.5x inputs.

For every unique reference scene:
  work/ref/<scene>.rgb    raw RGB24, T x 1020 x 1020
  work/input/<scene>.rgba raw RGBA8, T x 680 x 680 (alpha 255)
  work/meta.json          scene metadata (fps, frames, source file)
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import av
import numpy as np

ROOT = Path(os.environ.get("CGVQM_WORKSPACE", Path.cwd()))
VIDS = ROOT / "download/cgvqd/cgvqd/vids"
DMOS = ROOT / "download/cgvqd/cgvqd/dmos.csv"
OUT_SIZE = 1020
SRC_SIZE = 680


def reduce_axis(a, numerator, denominator, axis):
    """Exact source-pixel overlap reduction (research/spatial/score_frames.py)."""
    a = np.moveaxis(a, axis, 0)
    blocks = a.reshape(-1, numerator, *a.shape[1:])
    left = numerator * np.arange(denominator)[:, None]
    start = denominator * np.arange(numerator)
    overlap = np.maximum(0, np.minimum(left + numerator, start + denominator) - np.maximum(left, start))
    kernel = overlap.astype(a.dtype) / numerator
    reduced = np.einsum("bi...,oi->bo...", blocks, kernel).reshape(-1, *a.shape[1:])
    return np.moveaxis(reduced, 0, axis)


def references():
    rows = list(csv.DictReader(open(DMOS)))
    by_scene = {}
    for r in rows:
        if r["distortion_level"] != "Ref":
            continue
        path = VIDS / r["dist_vid_path"]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        prev = by_scene.get(r["scene_name"])
        if prev is not None and prev["sha256"] != digest:
            raise SystemExit(f"scene {r['scene_name']} has two different references")
        by_scene.setdefault(r["scene_name"], {"path": path, "sha256": digest})
    return by_scene


def decode(path: Path):
    frames = []
    fps = None
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        fps = float(stream.average_rate)
        for frame in container.decode(stream):
            frames.append(frame.to_ndarray(format="rgb24"))
    return np.stack(frames), fps


def process(item):
    scene, info = item
    rgb, fps = decode(info["path"])
    t, h, w = rgb.shape[:3]
    if (h, w) != (1024, 1024):
        raise SystemExit(f"{scene}: unexpected extent {w}x{h}")
    y0, x0 = (h - OUT_SIZE) // 2, (w - OUT_SIZE) // 2
    ref = np.ascontiguousarray(rgb[:, y0:y0 + OUT_SIZE, x0:x0 + OUT_SIZE])
    LOW = 3
    HIGH = 2
    low = np.empty((t, SRC_SIZE, SRC_SIZE, 3), dtype=np.uint8)
    for i in range(t):
        low[i] = np.clip(np.rint(reduce_axis(reduce_axis(ref[i].astype(np.float32), LOW, HIGH, 0),
                                             LOW, HIGH, 1)), 0, 255).astype(np.uint8)
    (ROOT / "work/ref").mkdir(parents=True, exist_ok=True)
    (ROOT / "work/input").mkdir(parents=True, exist_ok=True)
    ref.tofile(ROOT / f"work/ref/{scene}.rgb")
    rgba = np.empty((t, SRC_SIZE, SRC_SIZE, 4), dtype=np.uint8)
    rgba[..., :3] = low
    rgba[..., 3] = 255
    rgba.tofile(ROOT / f"work/input/{scene}.rgba")
    return scene, {"fps": fps, "frames": t, "source": str(info["path"].name),
                   "sha256": info["sha256"]}


def main():
    refs = references()
    with ProcessPoolExecutor(max_workers=8) as pool:
        meta = dict(pool.map(process, sorted(refs.items())))
    (ROOT / "work/meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True))
    for scene, m in sorted(meta.items()):
        print(f"{scene:12s} {m['frames']:3d} frames {m['fps']:.0f} fps")


if __name__ == "__main__":
    main()
