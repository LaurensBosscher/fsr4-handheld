#!/usr/bin/env python3
"""charts.py: the README's charts from the committed results, into docs/img/.

  quality-vs-time.png   per handheld target: SSIM against the native frame vs upscaler time, Pareto front marked
  time-per-target.png   upscaler time per target and upscaler
  lt15-passes.png       lt15's per-pass cost (empty-pass SPIR-V overrides)
  panel-tradeoff.png    on the 1920x1200 panel: SSIM vs total GPU time per frame for a game taking 20 ms at native 1200p
  hlxd-sweep.png        HLX DLSS at 800p/900p/1050p/1200p x Q/B/P/UP, scaled to the panel with gamescope's FSR 1: SSIM vs
                        total GPU time per frame (game at 20 ms native 1200p)

Inputs: results/2026-11-28-ayaneo/groundtruth/score.md (kit/score.py's table), results/2026-11-28-ayaneo/null-pass/raw-*.txt
and results/2026-11-28-ayaneo/panel/score-bilinear.md (kit/panel_score.py's table).
Needs matplotlib (the repo's tools venv: .cache/tools/venv/bin/python tools/charts.py).
"""
import collections
import glob
import os
import statistics

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RES = os.path.join(R, "results", "2026-11-28-ayaneo")
OUT = os.path.join(R, "docs", "img")
SIZES = ("1280x800", "1920x1080", "1920x1200")
PRESETS = (("B", "Balanced"), ("P", "Performance"), ("UP", "Ultra Performance"))
LABEL = {
    "0-amd-fsr4": "FSR 4 (full)",
    "lite-lossy": "FSR 4 Lite lt15",
    "hlx": "HLX FSR 4",
    "hlxd-fast": "HLX DLSS 1:4 + fast UP",
    "hlxd-r14": "HLX DLSS 1:4 (full-res UP)",
    "fsr31": "FSR 3.1",
    "xess": "XeSS 2 (DP4a)",
}
COLOR = {
    "0-amd-fsr4": "#444444", "lite-lossy": "#d62728", "hlx": "#ff7f0e", "hlxd-fast": "#1f77b4",
    "hlxd-r14": "#9ecae1", "fsr31": "#2ca02c", "xess": "#9467bd",
}


def read_scores():
    rows = collections.defaultdict(dict)
    for line in open(os.path.join(RES, "groundtruth", "score.md"), encoding="utf-8"):
        f = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(f) < 10 or f[0] in ("target", "") or f[0].startswith("---"):
            continue
        try:
            rows[f[0]][f[1]] = (float(f[2]), float(f[3]), f[9] == "*")
        except ValueError:
            continue
    return rows


def quality_vs_time(rows):
    fig, axes = plt.subplots(3, 3, figsize=(15, 12.5))
    for i, size in enumerate(SIZES):
        for j, (p, pname) in enumerate(PRESETS):
            ax = axes[i][j]
            pts = rows.get(f"{size} {p}", {})
            front = sorted((ms, q) for s, (ms, q, par) in pts.items() if par)
            if front:
                ax.step([x for x, _ in front], [y for _, y in front], where="post", color="#bbbbbb", lw=1, zorder=1)
            for s, (ms, q, par) in pts.items():
                ax.scatter(ms, q, s=70 if par else 35, color=COLOR.get(s, "k"), edgecolor="k" if par else "none",
                           zorder=3, label=LABEL.get(s, s))
            ax.set_title(f"{size} {pname}", fontsize=11)
            ax.set_xlabel("upscaler time, ms (15 W)")
            ax.set_ylabel("SSIM vs native x100")
            ax.grid(alpha=0.3)
            ax.set_xlim(left=0)
    h, l = axes[0][0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, fontsize=10, frameon=False)
    fig.suptitle("Image quality vs upscaler time, Ayaneo 2 (Radeon 680M) at 15 W - up and left is better; outlined = Pareto front",
                 fontsize=13)
    fig.tight_layout(rect=(0, 0.05, 1, 0.97))
    fig.savefig(os.path.join(OUT, "quality-vs-time.png"), dpi=90)
    plt.close(fig)


def time_per_target(rows):
    slots = [s for s in LABEL if any(s in rows.get(t, {}) for t in rows)]
    targets = [f"{s} {p}" for s in SIZES for p, _ in PRESETS]
    fig, ax = plt.subplots(figsize=(15, 5.5))
    w = 0.8 / len(slots)
    for k, s in enumerate(slots):
        xs = [i + (k - (len(slots) - 1) / 2) * w for i in range(len(targets))]
        ys = [rows.get(t, {}).get(s, (0, 0, 0))[0] for t in targets]
        ax.bar(xs, ys, w, color=COLOR[s], label=LABEL[s])
    ax.set_xticks(range(len(targets)))
    ax.set_xticklabels([t.replace("1280x800", "800p").replace("1920x1080", "1080p").replace("1920x1200", "1200p")
                        for t in targets])
    ax.set_ylabel("upscaler time, ms per frame (15 W)")
    ax.axhline(16.7, color="#999999", lw=0.8, ls="--")
    ax.text(len(targets) - 0.5, 16.9, "a whole 60 fps frame", ha="right", fontsize=9, color="#666666")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(ncol=4, fontsize=9, frameon=False, loc="upper left")
    ax.set_title("Upscaler time per frame on the Ayaneo 2 at 15 W (lower is better)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "time-per-target.png"), dpi=90)
    plt.close(fig)


def lt15_passes():
    t = collections.defaultdict(list)
    for f in glob.glob(os.path.join(RES, "null-pass", "raw-*-*.txt")):
        g = os.path.basename(f)[:-4].split("-", 2)[2]
        for line in open(f, encoding="utf-8", errors="replace"):
            p = line.split("|")
            if p[0] == "R" and len(p) > 8:
                t[(g, p[3])].append(float(p[7]))
    # (label, the dump's group name, colour); the Lite network's passes are named pass1-3 in the shader dump
    groups = (("postpass", "postpass", "#d62728"), ("prepass", "prepass", "#1f77b4"),
              ("network pass 1", "pass1", "#ff7f0e"), ("network pass 2", "pass2", "#ffbb78"),
              ("network pass 3", "pass3", "#fdd0a2"), ("helpers", "helpers", "#7f7f7f"))
    targets = [f"{s} {p}" for s in SIZES for p, _ in PRESETS]
    fig, ax = plt.subplots(figsize=(12, 5))
    for i, tg in enumerate(targets):
        base = statistics.median(t[("base", tg)])
        cost = {g: max(0.0, base - statistics.median(t[(g, tg)])) for _, g, _ in groups}
        scale = base / sum(cost.values())      # the empty-pass savings overlap a little: scaled to the frame
        bottom = 0.0
        for label, g, c in groups:
            v = cost[g] * scale
            ax.bar(i, v, 0.7, bottom=bottom, color=c, label=label if i == 0 else None)
            bottom += v
    ax.set_xticks(range(len(targets)))
    ax.set_xticklabels([t.replace("1280x800", "800p").replace("1920x1080", "1080p").replace("1920x1200", "1200p")
                        for t in targets])
    ax.set_ylabel("ms per frame (15 W)")
    ax.set_title("Where lt15's time goes, per pass (each pass emptied in turn through SPIR-V overrides)")
    ax.legend(ncol=6, fontsize=9, frameon=False, loc="upper left")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "lt15-passes.png"), dpi=90)
    plt.close(fig)


def panel_tradeoff(game_ms=20.0):
    pts = []
    for line in open(os.path.join(RES, "panel", "score-bilinear.md"), encoding="utf-8"):
        f = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(f) < 8 or f[0] in ("target", "") or f[0].startswith("---") or f[1] == "0-amd-fsr4" or f[1] == "hlxd-full":
            continue
        try:
            frac, ms, q = float(f[3]), float(f[4]), float(f[5])
        except ValueError:
            continue
        out, preset = f[0].split(" ", 1)
        name = {"hlxd": "HLX DLSS", "lite-lossy": "lt15", "no upscaler": "no upscaler"}.get(f[1], f[1])
        label = f"{'1200p' if out == '1920x1200' else '800p'} {preset} {name}"
        pts.append((game_ms * frac + ms, q, label, out == "1920x1200", f[1]))
    fig, ax = plt.subplots(figsize=(12, 7))
    for cost, q, label, native, slot in pts:
        color = {"hlxd": "#1f77b4", "lite-lossy": "#d62728"}.get(slot, "#2ca02c")
        ax.scatter(cost, q, s=70, color=color, marker="o" if native else "s", edgecolor="k", zorder=3)
        ax.annotate(label, (cost, q), textcoords="offset points", xytext=(5, 4), fontsize=8)
    front, best = [], -1.0
    for cost, q, *_ in sorted(pts):
        if q > best:
            front.append((cost, q))
            best = q
    ax.step([c for c, _ in front], [q for _, q in front], where="post", color="#999999", lw=1, zorder=1)
    ax.set_xlabel(f"total GPU time per frame, ms (game at {game_ms:.0f} ms native 1200p, scaled by render pixels, + upscaler)")
    ax.set_ylabel("SSIM on the 1920x1200 panel x100 (800p scaled with bilinear, as gamescope)")
    ax.set_title("Where to render on the Ayaneo 2's panel: circles = upscaled to 1200p, squares = 800p scaled by gamescope")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "panel-tradeoff.png"), dpi=90)
    plt.close(fig)


def hlxd_sweep(game_ms=20.0):
    """The resolution x preset sweep of HLX DLSS (results/.../sweep/score-fsr1.md, kit/panel_score.py --filter fsr1)."""
    path = os.path.join(RES, "sweep", "score-fsr1.md")
    pts = []
    for line in open(path, encoding="utf-8"):
        f = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(f) < 8 or f[0] in ("target", "") or f[0].startswith("---"):
            continue
        out, preset = f[0].split(" ", 1)
        if f[1] not in ("hlxd", "hlxd-full") or (f[1] == "hlxd-full" and preset != "UP"):
            continue
        try:
            frac, ms, q = float(f[3]), float(f[4]), float(f[5])
        except ValueError:
            continue
        pts.append((game_ms * frac + ms, q, out, preset + (" full" if f[1] == "hlxd-full" else ""), ms))
    colors = {"1280x800": "#d62728", "1440x900": "#ff7f0e", "1680x1050": "#2ca02c", "1920x1200": "#1f77b4"}
    markers = {"Q": "^", "B": "o", "P": "s", "UP": "v", "UP full": "x"}
    fig, ax = plt.subplots(figsize=(12, 7))
    for cost, q, out, preset, ms in pts:
        ax.scatter(cost, q, s=70, color=colors[out], marker=markers[preset], edgecolor="k" if preset != "UP full" else None,
                   zorder=3)
        ax.annotate(f"{out.split('x')[1]}p {preset}", (cost, q), textcoords="offset points", xytext=(5, 3), fontsize=8)
    front, best = [], -1.0
    for cost, q, *_ in sorted(pts):
        if q > best:
            front.append((cost, q))
            best = q
    ax.step([c for c, _ in front], [q for _, q in front], where="post", color="#999999", lw=1, zorder=1)
    for out, c in colors.items():
        ax.scatter([], [], color=c, label=out)
    ax.legend(title="output (scaled to 1920x1200 by gamescope FSR 1, sharpness 0.1)", fontsize=9, loc="lower right")
    ax.set_xlabel(f"total GPU time per frame, ms (game at {game_ms:.0f} ms native 1200p, scaled by render pixels, + HLX DLSS)")
    ax.set_ylabel("SSIM on the 1920x1200 panel x100 (worse of still and moving)")
    ax.set_title("HLX DLSS (DeepReuse 1:4, NetworkResolution fast) by output size and preset on the Ayaneo 2's panel")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "hlxd-sweep.png"), dpi=90)
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = read_scores()
    quality_vs_time(rows)
    time_per_target(rows)
    lt15_passes()
    panel_tradeoff()
    if os.path.exists(os.path.join(RES, "sweep", "score-fsr1.md")):
        hlxd_sweep()
    print("wrote", ", ".join(sorted(os.listdir(OUT))))


if __name__ == "__main__":
    main()
