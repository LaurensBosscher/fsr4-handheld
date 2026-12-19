# CGVQM benchmark: MAKO 5.8 vs. PR #131 Cross12

## Summary

On Intel's CGVQD video corpus, **Cross12 beats MAKO 5.8 on both CGVQM and RGB RMSE**,
on every one of the 14 reference scenes (14/0/0 for all paired comparisons). CGVQM-5,
the variant Intel documents as better correlated with human ratings, places Cross12
**+6.1 points** above MAKO Scaler with sharpening off and no SMAA, and **+6.2 points**
with SMAA on both. With MAKO's shipped sharpness 0.8, Cross12 is still **+3.3 points**
ahead (+3.2 with SMAA on both).

This contrasts with the earlier PR #131 measurement of "+30% RGB RMSE for Cross12,
narrowing to +5.8% with SMAA on both". With the same production binaries, the CGVQD
corpus gives Cross12 **10.8% lower** RGB RMSE than MAKO sharp 0, and the 40-screenshot
set gives **9.1% lower** RMSE. The earlier direction is not reproduced by these runs.

![Aggregate CGVQD scores](../../docs/img/cgvqm-aggregate.png)

![Per-scene paired scores](../../docs/img/cgvqm-per-scene.png)

## What was tested

- **Corpus:** CGVQD v0.1.0 (`IntelLabs/cgvqm` release `cgvqd_v0.1.0`), 14 unique
  reference scenes (Bistro, Bridge, Clothes, Dock, House, Infiltrator, Jungle1,
  Jungle2, Market, Meerkat, Mushroom, Park, Street, ZeroDay), 1024×1024, 30 fps
  (Infiltrator and Meerkat 60 fps). These are computer-graphics rendered clips
  created to cover rendering artifacts, not captured videogame gameplay. Only the
  dataset's clean `Ref` videos were used as references; its distorted variants were
  not used as references.
- **Geometry:** centred crop to 1020×1020 (divisible by 3 and 4); exact 3:2 box
  reduction (`reduce_axis`, float32, rounded to 8-bit) to 680×680 input; upscale to
  1020×1020 and compare against the full cropped reference.
- **Frames:** first 30 frames per scene, one native CGVQM temporal clip
  (`clip_size = min(fps, 30)`). Full 3 s clips were not scored; one 90-frame scene
  exceeded 20 minutes on a single CPU process.
- **Scalers:** embedded production SPIR-V, run through
  `mako-cli spatial-quality-regression` with an evaluation-only frame-stream hook
  around `SpatialScaler`:
  - upstream MAKO `render-v5.8.0` (`spatial_scaling.comp` SHA-256 `2e4068f6…`, the
    pinned comparator used in earlier experiments);
  - PR #131 head `fc46ec17` (`cross12.comp` and the SMAA passes).
  - Variants: `mako` (sharp 0), `mako+smaa` (SMAA 1×, sharp 0), `mako-s08` (shipped
    default 0.8), `mako-s08+smaa`, `cross12` (sharp 0; the archived `fc46ec17`
    build ignores sharpness and is bit-identical at `-s 0` and `-s 0.8`),
    `cross12+smaa`, and a bilinear anchor.
  - FP32, `--no-fp16`, Lavapipe (CPU): this Linux host has no Vulkan device for its
    8060S. The embedded SPIR-V is the production code; pixel output only, no timing
    conclusions are drawn from this run.

## Metric and validation

CGVQM (`IntelLabs/CGVQM`, commit `c4f1222`) is a full-reference **video** quality
metric. It compares 3D-CNN features at multiple depths between reference and test
video; CGVQM-2 uses fewer network layers and is faster, while CGVQM-5 is slower and
has stronger correlation with human ratings in Intel's demo. Quality is reported as
`100 - patch_error`, pooled over the `run_cgvqm` patch grid (4×4 patches of 255²,
clip 30; replicate padding was not needed), with both mean and max pooling (higher
is better; 100 = reference).

Validation performed:

- `score.py --validate-only` matches `CGVQM.feature_diff` to float precision for
  both CGVQM-2 and CGVQM-5 (`results/spatial/cgvqm/sanity.txt`).
- Reference-vs-reference gives exactly 100.0 with a zero error map for both variants.
- Bilinear is the worst variant on CGVQM-2 and CGVQM-5 mean in 14/14 scenes.
- All 14 scenes × 7 variants are present for both metrics (98 rows in
  [`scores.csv`](../../results/spatial/cgvqm/scores.csv)).

## Aggregate results (mean over 14 scenes)

| Variant | RGB RMSE | vs. MAKO s0 | CGVQM-2 mean | CGVQM-2 max | CGVQM-5 mean | CGVQM-5 max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bilinear (anchor) | 6.380 | +20.3% | 89.19 | 82.11 | 74.92 | 59.63 |
| MAKO 5.8, sharp 0 | 5.304 | 0.0% | 91.33 | 85.27 | 83.47 | 72.68 |
| MAKO 5.8 + SMAA, sharp 0 | 5.943 | +12.1% | 90.28 | 83.45 | 81.52 | 67.70 |
| MAKO 5.8, sharp 0.8 (default) | 5.266 | −0.7% | 91.45 | 86.11 | 86.30 | 77.12 |
| MAKO 5.8 + SMAA, sharp 0.8 | 5.815 | +9.6% | 90.51 | 84.40 | 84.56 | 72.68 |
| **Cross12, sharp 0** | **4.729** | **−10.8%** | **93.17** | **88.49** | **89.59** | **82.44** |
| **Cross12 + SMAA** | **5.369** | **+1.2%** | **92.17** | **86.68** | **87.75** | **77.57** |

## Paired comparisons (Cross12 minus MAKO on the same scene)

| Comparison | Metric | Mean delta | 95% bootstrap CI | Cross12 better/tie/worse | Sign-test p |
| --- | --- | ---: | ---: | :---: | ---: |
| Cross12 vs. MAKO s0 | RGB RMSE | −10.8% pooled, −11.7% mean | [−14.2, −9.6]% | 14/0/0 | 0.0001 |
| | CGVQM-2 mean | +1.85 pts | [+1.31, +2.46] | 14/0/0 | 0.0001 |
| | CGVQM-2 max | +3.22 pts | [+2.43, +4.27] | 14/0/0 | 0.0001 |
| | CGVQM-5 mean | **+6.12 pts** | [+5.19, +6.93] | 14/0/0 | 0.0001 |
| | CGVQM-5 max | +9.76 pts | [+8.20, +11.37] | 14/0/0 | 0.0001 |
| Cross12+SMAA vs. MAKO+SMAA s0 | RGB RMSE | −9.7% pooled, −10.2% mean | [−12.2, −8.6]% | 14/0/0 | 0.0001 |
| | CGVQM-2 mean | +1.89 pts | [+1.33, +2.53] | 14/0/0 | 0.0001 |
| | CGVQM-5 mean | **+6.24 pts** | [+5.31, +7.06] | 14/0/0 | 0.0001 |
| | CGVQM-5 max | +9.87 pts | [+8.04, +11.73] | 14/0/0 | 0.0001 |
| Cross12 vs. MAKO default s0.8 | RGB RMSE | −10.2% | [−16.0, −8.7]% | 14/0/0 | 0.0001 |
| | CGVQM-2 mean | +1.72 pts | [+1.47, +2.02] | 14/0/0 | 0.0001 |
| | CGVQM-5 mean | +3.30 pts | [+2.34, +4.72] | 14/0/0 | 0.0001 |
| Cross12+SMAA vs. MAKO default s0.8+SMAA | RGB RMSE | −7.7% | [−11.5, −6.7]% | 14/0/0 | 0.0001 |
| | CGVQM-5 mean | +3.19 pts | [+2.25, +4.60] | 14/0/0 | 0.0001 |

- CGVQM-5 mean makes Cross12 the best variant in **14/14** scenes; the second-best
  variant is Cross12+SMAA except in Street and ZeroDay, where MAKO default 0.8 is
  second.
- SMAA lowers full-reference scores for both scalers: MAKO+SMAA vs. MAKO s0 gives
  RMSE +12.9%, CGVQM-5 −1.96; Cross12+SMAA vs. Cross12 gives RMSE +14.9%,
  CGVQM-5 −1.84. Pre-scale SMAA blurs edges relative to the sharp reference; a
  full-reference metric registers that blur and does not measure how much it helps
  perceived aliasing in motion.
- Metric agreement over all 14×7 rows: RMSE vs. CGVQM-5 Spearman ρ = −0.689
  (p = 4×10⁻¹⁵), RMSE vs. CGVQM-2 ρ = −0.906, CGVQM-2 vs. CGVQM-5 ρ = 0.749.

## Performance context (from [`MAKO.md`](MAKO.md))

Separate Ayaneo 2 integration timings (Radeon 680M, private-output copy path, full
graph invocation, battery) in
[`timings.csv`](../../results/spatial/mako-integration/timings.csv):

| Output | MAKO Scaler median GPU ms | Cross12 | Cross12 + SMAA |
| --- | ---: | ---: | ---: |
| 1920×1080 | 0.836 | **0.579** | 0.879 |
| 1920×1200 | 0.968 | **0.584** | 0.971 |

Cross12 without SMAA is about 31% cheaper at 1080p and 40% cheaper at 1200p on this
path; Cross12+SMAA is essentially at parity at 1200p and slightly slower at 1080p.
MAKO Scaler's direct back-buffer write path was not enabled for that comparison.
These timings were not measured in the CGVQM CPU run.

Current reproducible benchmark medians from the latest Ayaneo 2 run
[`20261219T141731Z`](../../results/spatial/benchmarks/20261219T141731Z) at
1920×1200: unsharpened Cross12 1.5× **0.599 ms** vs MAKO FP16 **0.913 ms**
(−34.4%), and sharpened Cross12 at `s=0.2` **0.726 ms** vs MAKO default
`s=0.8` **0.910 ms** (−20.2%). All five ratios and exact targets are in
[`benchmarks/README.md`](benchmarks/README.md#latest-verified-run).

## 40-screenshot RMSE cross-check

[`screenshot_rmse.py`](cgvqm/screenshot_rmse.py) replays the same 40 held-out
screenshots with the same binaries, 1.5× geometry and border-masked RMSE:

| Variant | Mean RMSE |
| --- | ---: |
| MAKO s0 | 5.356 |
| MAKO s0.8 | 5.260 |
| MAKO+SMAA s0 | 5.955 |
| Cross12 | 4.867 |
| Cross12+SMAA | 5.459 |

Cross12 is 9.1% lower RMSE than MAKO s0 (5.7% lower than MAKO default s0.8);
Cross12+SMAA is 8.3% lower than MAKO+SMAA.

## Sharpness sweep (current 1.5× table)

The archived baseline table above was rendered from PR #131's original
`fc46ec17` Cross12 table; the optimized branch ships a CGVQD-refit table. The
current exact 1.5× kernel model (`cgvqm/sharp_sweep.py`, committed table in
`cgvqm/phase-1.5.npy`) gives the following 14-scene RGB RMSE sweep (5 frames per
scene) and 4-scene CGVQM validation (Bistro, Bridge, Clothes, Street; 30 frames):

| Sharpness | Full CGVQD RGB RMSE | 4-scene RGB RMSE | CGVQM-2 ↑ | CGVQM-5 ↑ |
|---:|---:|---:|---:|---:|
| 0 | 4.6453 | 4.0470 | 93.855 | 88.925 |
| 0.1 | **4.6022** | **4.0249** | **93.870** | 89.180 |
| 0.2 | 4.6142 | 4.0476 | 93.838 | **89.259** |
| 0.4 | 4.6724 | 4.1375 | 93.713 | **89.262** |
| 0.8 | 4.8867 | 4.4395 | 93.267 | 88.754 |

Full data: [`sharpness-rmse.json`](../../results/spatial/cgvqm/sharpness-rmse.json)
and [`sharpness-cgvqm.json`](../../results/spatial/cgvqm/sharpness-cgvqm.json).
`research/spatial/benchmarks/run.sh --sharpness-cgvqm` replays both.

On-device sharpening cost at 1920×1200 from the latest verified run
[`20261219T141731Z`](../../results/spatial/benchmarks/20261219T141731Z)
(3-repeat paired medians; production precision: FP16 at 1.5×, FP32 elsewhere):

| Ratio | Sharpness 0 | Sharpness 0.2 | Cost |
|---|---:|---:|---:|
| 1.5× | 599.0 µs | 725.7 µs | +21.1% |
| 2× | 539.0 µs | 580.4 µs | +7.7% |
| 4:3 | 682.7 µs | 758.0 µs | +11.0% |
| 1.25× | 695.3 µs | 793.4 µs | +14.1% |
| 1.2× | 714.6 µs | 791.2 µs | +10.7% |

Any nonzero sharpness uses the same sharpened kernel branch. On clean CGVQD
content, `0.2` is the best CGVQM-5 candidate; treat sharpening as an optional
refinement for soft/TAA-smeared sources.

## Limitations

- CGVQD references are H.264-compressed 1024² rendered CG clips, not the 40 Steam
  screenshots and not captured game footage.
- Lavapipe CPU FP32, not RADV on the 8060S; same SPIR-V, but driver rounding
  differences are possible. No timing conclusions are drawn from this run.
- One 30-frame CGVQM clip per scene; full 3 s clips were not scored.
- CGVQM is full-reference: it rewards fidelity to the reference and penalizes
  smoothing/overshoot; it is not a substitute for a subjective pairwise study of
  aliasing in motion.
- No FSR1/LS1 comparator was run in this pass.
- The archived `scores.csv` baseline table was rendered from PR #131's original
  `fc46ec17` Cross12 table; the optimized branch ships the CGVQD-refit table and
  uses it in the sharpness sweep above. `--full-cgvqm` replays the archived
  baseline path; `--sharpness-cgvqm` checks the current-table sharpness model.
- Cross12 requires exact `p/(p-1)` SDR RGBA8 geometry (2×, 3:2, 4:3, 5:4, 6:5);
  other geometry or HDR formats fall back to MAKO Scaler.

## Reproduce

See [`cgvqm/README.md`](cgvqm/README.md) for the full setup, data download,
binary requirements and commands. Raw rows are in
[`scores.csv`](../../results/spatial/cgvqm/scores.csv) and
[`screenshot-rmse.csv`](../../results/spatial/cgvqm/screenshot-rmse.csv); the
complete per-scene tables are in
[`analysis.md`](../../results/spatial/cgvqm/analysis.md).
