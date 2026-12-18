"""Render every CGVQD scene with production MAKO 5.8 and PR #131 Cross12 shaders.

Both binaries are built from ovnfs checkouts whose mako-cli has an evaluation-only
MAKO_SPATIAL_STREAM_IN/OUT frame-stream hook around the production SpatialScaler.
MAKO variants run render-v5.8.0; Cross12 variants run fork head fc46ec17.
Lavapipe (CPU) executes the same embedded SPIR-V; only pixel output is used.
"""
from __future__ import annotations

import json
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(os.environ.get("CGVQM_WORKSPACE", Path.cwd()))
MAKO58 = Path(os.environ.get("MAKO58_CLI",
                             Path.home() / "checkouts/cgvqm-mako58/engine/build/mako-cli/mako-cli"))
CROSS12 = Path(os.environ.get("CROSS12_CLI",
                              Path.home() / "checkouts/cgvqm-cross12/engine/build/mako-cli/mako-cli"))
LVP = os.environ.get("VK_ICD_FILENAMES", "/usr/share/vulkan/icd.d/lvp_icd.json")
BASE_ARGS = ["spatial-quality-regression", "-w", "1020", "-h", "1020",
             "-f", "1.5", "-c", "crowd", "--no-fp16"]


def variants():
    """name -> (binary, extra CLI args); bilinear is handled in Python."""
    return {
        "bilinear": None,
        "mako": (MAKO58, ["-m", "mako", "-s", "0"]),
        "mako+smaa": (MAKO58, ["-m", "mako", "--anti-aliasing", "-s", "0"]),
        "mako-s08": (MAKO58, ["-m", "mako", "-s", "0.8"]),
        "mako-s08+smaa": (MAKO58, ["-m", "mako", "--anti-aliasing", "-s", "0.8"]),
        "cross12": (CROSS12, ["-m", "cross12", "-s", "0"]),
        "cross12+smaa": (CROSS12, ["-m", "cross12-smaa", "-s", "0"]),
    }


def load_meta():
    return json.loads((ROOT / "work/meta.json").read_text())


def render_bilinear(scene: str, frames: int):
    low = np.fromfile(ROOT / f"work/input/{scene}.rgba", np.uint8).reshape(frames, 680, 680, 4)
    out = np.empty((frames, 1020, 1020, 4), dtype=np.uint8)
    for i in range(frames):
        img = Image.fromarray(low[i, :, :, :3]).resize((1020, 1020), Image.Resampling.BILINEAR)
        arr = np.asarray(img)
        out[i, :, :, :3] = arr
        out[i, :, :, 3] = 255
    out.tofile(ROOT / f"work/out/bilinear/{scene}.rgba")


def render_one(task):
    variant, scene, binary, args, frames = task
    outdir = ROOT / "work/out" / variant
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / f"{scene}.rgba"
    if variant == "bilinear":
        render_bilinear(scene, frames)
        return variant, scene, "ok"
    env = os.environ.copy()
    env.update({
        "VK_ICD_FILENAMES": LVP,
        "LP_NUM_THREADS": "4",
        "MAKO_SPATIAL_STREAM_IN": str(ROOT / f"work/input/{scene}.rgba"),
        "MAKO_SPATIAL_STREAM_OUT": str(target),
    })
    proc = subprocess.run([str(binary), *BASE_ARGS, *args], env=env,
                          capture_output=True, text=True)
    if proc.returncode != 0:
        return variant, scene, f"FAIL {proc.returncode}: {proc.stderr.strip()[-300:]}"
    info = proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else ""
    return variant, scene, info


def main():
    meta = load_meta()
    tasks = []
    for variant, spec in variants().items():
        for scene, m in sorted(meta.items()):
            binary, args = (None, None) if spec is None else spec
            tasks.append((variant, scene, binary, args, m["frames"]))
    failures = []
    with ProcessPoolExecutor(max_workers=8) as pool:
        for variant, scene, status in pool.map(render_one, tasks):
            if not status.startswith("stream:") and not status.startswith("ok"):
                failures.append((variant, scene, status))
                print(f"{variant:14s} {scene:12s} {status}", flush=True)
    for variant in variants():
        for scene, m in sorted(meta.items()):
            path = ROOT / f"work/out/{variant}/{scene}.rgba"
            expected = m["frames"] * 1020 * 1020 * 4
            if not path.exists() or path.stat().st_size != expected:
                failures.append((variant, scene, f"bad size {path.stat().st_size if path.exists() else 'missing'} != {expected}"))
    print("rendered", len(tasks), "outputs; failures:", len(failures))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
