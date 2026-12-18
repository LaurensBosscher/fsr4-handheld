"""Generate the CGVQM report figures from results/spatial/cgvqm/scores.csv."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO = Path(__file__).resolve().parents[3]
DEFAULT_SCORES = REPO / "results/spatial/cgvqm/scores.csv"
DEFAULT_OUT = REPO / "docs/img"

LABELS = {
    "bilinear": "Bilinear",
    "mako": "MAKO 5.8, sharp 0",
    "mako+smaa": "MAKO + SMAA, sharp 0",
    "mako-s08": "MAKO 5.8, sharp 0.8 (default)",
    "mako-s08+smaa": "MAKO + SMAA, sharp 0.8",
    "cross12": "Cross12, sharp 0",
    "cross12+smaa": "Cross12 + SMAA",
}
ORDER = ["bilinear", "mako", "mako+smaa", "mako-s08", "mako-s08+smaa", "cross12", "cross12+smaa"]
CROSS = "#d55e00"
MAKO = "#0072b2"
NEUTRAL = "#8a8a8a"


def load(path: Path):
    rows = list(csv.DictReader(open(path)))
    for r in rows:
        for k in ("rgb_rmse", "cgvqm-2", "cgvqm-2-max", "cgvqm-5", "cgvqm-5-max"):
            r[k] = float(r[k])
    scenes = sorted({r["scene"] for r in rows})
    by = {(r["scene"], r["variant"]): r for r in rows}
    return rows, scenes, by


def aggregate(rows, scenes, by, out_dir: Path):
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.8), sharey=True)
    labels = [LABELS[v] for v in ORDER]
    y = np.arange(len(ORDER))
    colors = [NEUTRAL if v == "bilinear" else CROSS if v.startswith("cross12") else MAKO for v in ORDER]

    panels = [
        ("rgb_rmse", "RGB RMSE (lower is better)", "{:.3f}"),
        ("cgvqm-2", "CGVQM-2 mean (higher is better)", "{:.2f}"),
        ("cgvqm-5", "CGVQM-5 mean (higher is better)", "{:.2f}"),
    ]
    for ax, (metric, title, fmt) in zip(axes, panels):
        vals = np.array([np.mean([by[(s, v)][metric] for s in scenes]) for v in ORDER])
        ax.barh(y, vals, color=colors, height=0.68)
        for yi, val in zip(y, vals):
            ax.text(val + (vals.max() * 0.012), yi, fmt.format(val), va="center", fontsize=9)
        ax.set_title(title, fontsize=11)
        ax.set_yticks(y)
        ax.set_yticklabels(labels)
        lo, hi = vals.min(), vals.max()
        ax.set_xlim(0, hi * 1.16)
        ax.grid(axis="x", alpha=0.25, linewidth=0.8)
        ax.set_axisbelow(True)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
    axes[0].invert_yaxis()
    fig.suptitle("CGVQD: 14 reference scenes, 680² → 1020² exact 1.5×, 30 frames/scene",
                 fontsize=12)
    fig.tight_layout()
    path = out_dir / "cgvqm-aggregate.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    print("wrote", path)


def per_scene(scenes, by, out_dir: Path):
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 7.0), sharey=True)
    y = np.arange(len(scenes))
    for ax, metric, title, fmt in [
        (axes[0], "rgb_rmse", "RGB RMSE, MAKO sharp 0 → Cross12 (lower is better)", "{:.2f}"),
        (axes[1], "cgvqm-5", "CGVQM-5 mean, MAKO sharp 0 → Cross12 (higher is better)", "{:.1f}"),
    ]:
        mako = np.array([by[(s, "mako")][metric] for s in scenes])
        cross = np.array([by[(s, "cross12")][metric] for s in scenes])
        for yi, a, b in zip(y, mako, cross):
            ax.plot([a, b], [yi, yi], color="#cccccc", linewidth=2, zorder=1)
        ax.scatter(mako, y, color=MAKO, s=34, label="MAKO 5.8, sharp 0", zorder=3)
        ax.scatter(cross, y, color=CROSS, s=34, label="Cross12, sharp 0", zorder=3)
        ax.set_title(title, fontsize=11)
        ax.set_yticks(y)
        ax.set_yticklabels(scenes)
        ax.grid(axis="x", alpha=0.25, linewidth=0.8)
        ax.set_axisbelow(True)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        if metric == "rgb_rmse":
            ax.invert_xaxis() if False else None
        ax.legend(loc="lower right" if metric == "cgvqm-5" else "upper right", fontsize=8.5)
    axes[0].invert_yaxis()
    fig.suptitle("Cross12 is better on every CGVQD scene (14/14; 95% CI excludes zero for both metrics)",
                 fontsize=12)
    fig.tight_layout()
    path = out_dir / "cgvqm-per-scene.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    print("wrote", path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", type=Path, default=DEFAULT_SCORES)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    rows, scenes, by = load(args.scores)
    aggregate(rows, scenes, by, args.out_dir)
    per_scene(scenes, by, args.out_dir)


if __name__ == "__main__":
    main()
