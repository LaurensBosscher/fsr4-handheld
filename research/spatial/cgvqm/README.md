# Reproducing the CGVQD / CGVQM benchmark

The findings are in [`../CGVQM.md`](../CGVQM.md). This directory holds the scripts
and the expected workspace layout. The committed result tables are in
[`../../../results/spatial/cgvqm`](../../../results/spatial/cgvqm).

## Workspace

The scripts use `CGVQM_WORKSPACE` (default: current directory) as their root:

```text
$CGVQM_WORKSPACE/
  download/cgvqd/cgvqd/{dmos.csv,vids/...}   # IntelLabs/CGVQM CGVQD v0.1.0 release
  vendor/CGVQM/                              # IntelLabs/CGVQM clone + weights
  work/                                      # generated frames and renders
  results/                                   # generated tables and error maps
```

`vendor/CGVQM` is a clone of <https://github.com/IntelLabs/CGVQM> at `c4f1222`
with the released `cgvqm-2.pickle` and `cgvqm-5.pickle` weights in
`vendor/CGVQM/weights/`. The dataset is the `cgvqd_v0.1.0` release asset
(`cgvqd.zip.001` + `cgvqd.zip.002`, concatenated and unpacked under
`download/cgvqd/`).

Python 3.12 was used with `torch`, `torchvision` (CPU), `numpy`, `scipy`, `av`,
`pillow`, and `pandas` (plus `matplotlib` for figures). The score run used
`torch 2.16.0+cpu` / `torchvision 0.29.2+cpu`.

## Shader binaries

Both comparison binaries are production MAKO builds with an evaluation-only
stream hook in `mako-cli/src/tools/quality.cpp`:

- `MAKO58_CLI`: upstream `render-v5.8.0` (`spatial_scaling.comp` SHA-256
  `2e4068f6…`), built with `MAKO_BUILD_CLI=ON`.
- `CROSS12_CLI`: fork head `fc46ec17` (`cross12.comp`, SMAA), also built as
  `mako-cli`.

The CLI runs `spatial-quality-regression -w 1020 -h 1020 -f 1.5 -c crowd
--no-fp16` with `MAKO_SPATIAL_STREAM_IN` / `MAKO_SPATIAL_STREAM_OUT` pointing at
raw RGBA8 input/output files. The only other evaluation changes were making
Vulkan external-fd extensions optional and defaulting external-fd interop off
in the throwaway checkouts so Lavapipe can create the device. No shader was
changed.

Environment overrides:

| Variable | Default |
|---|---|
| `CGVQM_WORKSPACE` | current directory |
| `MAKO58_CLI` | `~/checkouts/cgvqm-mako58/engine/build/mako-cli/mako-cli` |
| `CROSS12_CLI` | `~/checkouts/cgvqm-cross12/engine/build/mako-cli/mako-cli` |
| `VK_ICD_FILENAMES` | `/usr/share/vulkan/icd.d/lvp_icd.json` |
| `CGVQM_VENDOR` | `$CGVQM_WORKSPACE/vendor/CGVQM` |
| `CGVQM_SCREENSHOTS` | `~/dev/fsr4-handheld/.cache/ls1/screenshots/public` |

## Commands

```sh
export CGVQM_WORKSPACE=~/dev/cgvqm-eval
export MAKO58_CLI=~/checkouts/cgvqm-mako58/engine/build/mako-cli/mako-cli
export CROSS12_CLI=~/checkouts/cgvqm-cross12/engine/build/mako-cli/mako-cli

python research/spatial/cgvqm/prepare.py
python research/spatial/cgvqm/render.py
OMP_NUM_THREADS=4 python research/spatial/cgvqm/score.py \
  --workers 8 --threads 4 --batch 4 --frames 30
python research/spatial/cgvqm/analyze.py
python research/spatial/cgvqm/screenshot_rmse.py
```

`score.py` is resumable at scene/metric granularity: it writes
`results/rows/<scene>.csv` after each metric and skips completed scenes. On the
CPU-only host used here, expect roughly 1–2 hours for the full 14-scene run;
memory-limited systems should use fewer workers. `score.py --validate-only`
checks cached-reference arithmetic against `CGVQM.feature_diff` without scoring
clips. The reference-vs-reference sanity result is in
`results/spatial/cgvqm/sanity.txt`.

 ## Sharpness reproduction

The fused Cross12 sharpening model used for the sharpness study is in
`sharp_sweep.py` (exact NumPy replica of the production 1.5× kernel) and
`score_sharpness.py` (CGVQM-2 / CGVQM-5 on selected scenes). The exact table
used by the frozen results is committed as `phase-1.5.npy`; a workspace
`tables/phase-1.5.npy` takes precedence.

```sh
export CGVQM_WORKSPACE=~/dev/cgvqm-eval
# 14-scene RGB RMSE sweep, levels 0..1 (default 5 frames/scene)
python research/spatial/cgvqm/sharp_sweep.py --frames 5 \
  --out results/spatial/cgvqm/sharpness-rmse.json
# CGVQM sharpness validation subset (Bistro, Bridge, Clothes, Street; 30 frames)
python research/spatial/cgvqm/score_sharpness.py --frames 30 \
  --levels 0 0.1 0.2 0.4 0.8 \
  --out results/spatial/cgvqm/sharpness-cgvqm.json
```

The committed results are `results/spatial/cgvqm/sharpness-rmse.json` and
`results/spatial/cgvqm/sharpness-cgvqm.json`. `research/spatial/benchmarks/run.sh`
checks their structure by default and replays both with `--sharpness-cgvqm`.

## Results

- `results/spatial/cgvqm/scores.csv`: 14 scenes × 7 variants with RMSE,
  CGVQM-2 and CGVQM-5 mean/max. These baseline ML scores were rendered from PR
  #131's original `fc46ec17` Cross12 table; the shipped branch uses the refit
  table and its sharpness results are in `sharpness-*.json`.
- `results/spatial/cgvqm/screenshot-rmse.csv`: 40-screenshot RMSE cross-check.
- `results/spatial/cgvqm/analysis.md`: generated per-scene tables and CIs.
- `results/spatial/cgvqm/report.md` equivalent is maintained as
  [`../CGVQM.md`](../CGVQM.md).
- Figures: regenerate with
  `python research/spatial/cgvqm/make_figures.py`;
  they write to `docs/img/cgvqm-aggregate.png` and `docs/img/cgvqm-per-scene.png`.

Error maps (mean over time, float32, one `.npz` per metric and scene) were kept
out of git because each is about 25 MB; they are written to
`$CGVQM_WORKSPACE/results/emap-<metric>-<scene>.npz` by `score.py`.
