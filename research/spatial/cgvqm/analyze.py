"""Summarise CGVQM / RMSE benchmark results into markdown tables."""
from __future__ import annotations

import csv
import os
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(os.environ.get("CGVQM_WORKSPACE", Path.cwd()))
VARIANTS = ["bilinear", "mako", "mako+smaa", "mako-s08", "mako-s08+smaa", "cross12", "cross12+smaa"]
LABEL = {
    "bilinear": "Bilinear (anchor)",
    "mako": "MAKO 5.8, sharp 0",
    "mako+smaa": "MAKO 5.8 + SMAA, sharp 0",
    "mako-s08": "MAKO 5.8, sharp 0.8 (default)",
    "mako-s08+smaa": "MAKO 5.8 + SMAA, sharp 0.8 (default)",
    "cross12": "Cross12, sharp 0",
    "cross12+smaa": "Cross12 + SMAA",
}
PAIRS = [
    ("mako", "cross12", "sharpen off, no AA (main comparison)"),
    ("mako+smaa", "cross12+smaa", "sharpen off, SMAA on both"),
    ("mako-s08", "cross12", "MAKO default sharp 0.8 vs Cross12"),
    ("mako-s08+smaa", "cross12+smaa", "MAKO default sharp 0.8 + SMAA vs Cross12 + SMAA"),
]
METRICS = [("rgb_rmse", "RGB RMSE (code values, lower better)"),
           ("cgvqm-2", "CGVQM-2 mean-pool (higher better)"),
           ("cgvqm-2-max", "CGVQM-2 max-pool (higher better)"),
           ("cgvqm-5", "CGVQM-5 mean-pool (higher better)"),
           ("cgvqm-5-max", "CGVQM-5 max-pool (higher better)")]


def load():
    rows = list(csv.DictReader(open(ROOT / "results/scores.csv")))
    for r in rows:
        for k in ("rgb_rmse", "frame_rmse_mean", "cgvqm-2", "cgvqm-2-max", "cgvqm-5", "cgvqm-5-max"):
            r[k] = float(r[k])
    scenes = sorted({r["scene"] for r in rows})
    return rows, scenes


def table(header, rows):
    out = ["| " + " | ".join(header) + " |",
           "| " + " | ".join("---" for _ in header) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def bootstrap_ci(values, n=10000, seed=0):
    values = np.asarray(values, float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(values), size=(n, len(values)))
    means = values[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def main():
    rows, scenes = load()
    by = {(r["scene"], r["variant"]): r for r in rows}
    lines = []
    lines.append(f"## Corpus\n\n{len(scenes)} CGVQD reference scenes, "
                 f"{sum(by[(s, 'mako')].get('frames', 0) for s in scenes) if False else ''}"
                 f"scenes: {', '.join(scenes)}\n")

    # Per-variant aggregate table
    lines.append("## Aggregate by variant\n")
    header = ["Variant", "RGB RMSE", "RMSE vs MAKO s0 %", "CGVQM-2 mean", "CGVQM-2 max",
              "CGVQM-5 mean", "CGVQM-5 max"]
    trs = []
    base_rmse = np.mean([by[(s, "mako")]["rgb_rmse"] for s in scenes])
    for v in VARIANTS:
        vals = [by[(s, v)] for s in scenes]
        rmse = np.mean([r["rgb_rmse"] for r in vals])
        trs.append([
            LABEL[v], f"{rmse:.3f}", f"{(rmse / base_rmse - 1) * 100:+.1f}%",
            f"{np.mean([r['cgvqm-2'] for r in vals]):.2f}",
            f"{np.mean([r['cgvqm-2-max'] for r in vals]):.2f}",
            f"{np.mean([r['cgvqm-5'] for r in vals]):.2f}",
            f"{np.mean([r['cgvqm-5-max'] for r in vals]):.2f}",
        ])
    lines.append(table(header, trs))

    # Pairwise comparisons
    lines.append("\n## Paired comparisons (Cross12 minus MAKO on the same scene)\n")
    for a, b, label in PAIRS:
        lines.append(f"### {label}: {LABEL[b]} vs {LABEL[a]}\n")
        prows = []
        for metric, mlabel in METRICS:
            va = np.array([by[(s, a)][metric] for s in scenes])
            vb = np.array([by[(s, b)][metric] for s in scenes])
            if metric == "rgb_rmse":
                ratio = vb / va
                delta = (ratio - 1) * 100
                lo, hi = bootstrap_ci(delta)
                wins = int((vb < va).sum()); ties = int((vb == va).sum()); losses = int((vb > va).sum())
                # sign test, two-sided
                p = stats.binomtest(wins, wins + losses, 0.5).pvalue if wins + losses else 1.0
                prows.append([mlabel, f"{(np.mean(vb) / np.mean(va) - 1) * 100:+.1f}% (pooled)",
                              f"{delta.mean():+.1f}%", f"[{lo:+.1f}, {hi:+.1f}]",
                              f"{wins}/{ties}/{losses}", f"{p:.4f}"])
            else:
                delta = vb - va
                lo, hi = bootstrap_ci(delta)
                wins = int((vb > va).sum()); ties = int((vb == va).sum()); losses = int((vb < va).sum())
                p = stats.binomtest(wins, wins + losses, 0.5).pvalue if wins + losses else 1.0
                prows.append([mlabel, f"{delta.mean():+.2f} pts",
                              f"{np.median(delta):+.2f} pts (median)", f"[{lo:+.2f}, {hi:+.2f}]",
                              f"{wins}/{ties}/{losses}", f"{p:.4f}"])
        lines.append(table(["Metric", "Mean delta", "Median", "95% bootstrap CI",
                            "Cross12 better/tie/worse", "Sign-test p"], prows))

    # Rank correlation
    lines.append("\n## Metric agreement across all scene x variant rows\n")
    pairs = [("rgb_rmse", "cgvqm-2"), ("rgb_rmse", "cgvqm-5"),
             ("cgvqm-2", "cgvqm-5"), ("cgvqm-2", "cgvqm-2-max"), ("cgvqm-5", "cgvqm-5-max")]
    rrows = []
    for x, y in pairs:
        xs = np.array([r[x] for r in rows]); ys = np.array([r[y] for r in rows])
        rho, p = stats.spearmanr(xs, ys)
        rrows.append([f"{x} vs {y}", f"{rho:.3f}", f"{p:.2e}"])
    lines.append(table(["Pair", "Spearman rho", "p"], rrows))

    # Per-scene table for main CGVQM metrics and RMSE
    lines.append("\n## Per-scene results\n")
    for metric, title in [("rgb_rmse", "RGB RMSE"), ("cgvqm-2", "CGVQM-2 mean"), ("cgvqm-5", "CGVQM-5 mean")]:
        lines.append(f"### {title}\n")
        head = ["Scene"] + [LABEL[v] for v in VARIANTS]
        srows = []
        for s in scenes:
            srows.append([s] + [f"{by[(s, v)][metric]:.2f}" for v in VARIANTS])
        lines.append(table(head, srows))

    # Ranking per scene (which variant wins)
    lines.append("\n### Per-scene winner by CGVQM-5 mean\n")
    wrows = []
    for s in scenes:
        order = sorted(VARIANTS, key=lambda v: -by[(s, v)]["cgvqm-5"])
        wrows.append([s, LABEL[order[0]], LABEL[order[1]], LABEL[order[-1]]])
    lines.append(table(["Scene", "Best", "Second", "Worst"], wrows))

    text = "\n".join(lines) + "\n"
    (ROOT / "results/analysis.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
