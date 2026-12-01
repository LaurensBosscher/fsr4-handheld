# Spatial upscaling on handheld GPUs

The goal is a practical FSR 1 alternative for the Ayaneo 2 and similar devices: a color-only scaler for games with their own AA, and an optional spatial AA preset for older games without it. The experiments below use the laptop's **Radeon 8060S**. They are not performance claims for the Ayaneo's Radeon 680M.

## Quality vs. performance · 800p → 1200p

![Scatter plot of reconstruction error versus GPU time, with the Pareto frontier marked](../../docs/img/spatial-pareto.png)

The numbered points correspond to the table below. **Lower is better on both axes.** A point is on the measured Pareto frontier if no other pipeline is at least as good on both axes and strictly better on one. The dashed line connects measured options; it does not imply intermediate presets. Very close times may change order on a repeat run.

### Detailed results

| # | Pipeline | Controlled GPU ms ↓ | RGB RMSE ↓ | Motion error ↓ | OpenArena GPU ms ↓ | Pareto |
|---:|---|---:|---:|---:|---:|:---:|
| 1 | FSR 1 + RCAS | 0.339 | 4.81 | 6.81 | 0.334 | — |
| 2 | Cross12 + RCAS | 0.337 | 5.89 | 8.72 | 0.341 | — |
| 3 | Cross12 + directional luma | 0.337 | 5.74 | 8.55 | 0.356 | — |
| 4 | SMAA → Cross12 → RCAS | 0.545 | 3.95 | 5.66 | 0.530 | Yes |
| 5 | SMAA → Cross12 (RCAS inactive) | 0.554 | 3.15 | 4.49 | 0.546 | Yes |
| 6 | Cross12 → SMAA → RCAS | 0.796 | 5.03 | 7.25 | 0.758 | — |
| 7 | Cross12 → RCAS → SMAA | 0.801 | 4.92 | 7.22 | 0.691 | — |
| 8 | MAKO FP32 | 0.191 | 4.36 | 5.84 | 0.194 | — |
| 9 | MAKO FP16 | 0.164 | 4.36 | 5.84 | 0.161 | Yes |

**Method.** Each controlled input frame is independently rendered at 1280×800 with one sample per pixel, including slanted geometry, thin wires, a moving fence and low-contrast texture. The reference uses the same geometry rendered at 1920×1200 with 16 samples per pixel. The chart pairs mean per-frame RGB RMSE (8-bit code values) with the median of per-frame GPU medians on those same inputs. Motion error is the RMS error in the frame-to-frame RGB change, averaged over consecutive pairs; it is not used to determine the frontier. Each per-frame GPU median uses 32 Vulkan timestamp samples after eight warm-ups, including inter-pass barriers and excluding uploads, readback, game rendering, and presentation. The OpenArena column uses a separate native 1280×800 AA-off demo capture; it has no aligned reference and its timings do not enter the frontier.

**Settings.** Stock FSR 1 uses EASU + RCAS at 0.10 stops. Cross12 uses 0.777 RCAS stops or 0.558 directional-luma gain. SMAA is upstream SMAA 1x High with luma edge detection. In the guided variant, blend weights attenuate RCAS where SMAA treated an edge. [MAKO at `2e7208a`](https://github.com/eugeniosegala/MAKO/blob/2e7208a6e9f21f1c842683441d822228980a24f5/engine/mako-render/src/shaders/spatial_scaling.comp) is a separate comparator, with its original 8×8 workgroup and fused cubic reconstruction, anti-ringing and sharpening. Only resource bindings and parameter plumbing were adapted. Its GPL-3.0-or-later shader source is not included here.

- **MAKO FP16 is the speed leader.** It took about half the GPU time of Cross12 + RCAS and scored better on this controlled scene. FP32 produced nearly identical errors and ran slower. MAKO could not match Cross12's edge contrast on the reserved gameplay crop even at maximum sharpening: both modes reached about 87% of the target. This is not an equal-sharpness win or evidence that MAKO wins on the 40 screenshots.
- **SMAA is best before scaling in this test.** The pre-scale variant without active sharpening had the lowest pixel and motion error. Both output-resolution placements lost to pre-scale SMAA.

**Correction:** the historical `smaa-guided` rows did dispatch the guided pass, but the harness left its RCAS strength at zero. The old output was within one 8-bit code value of running without any post-pass. Point 5 still includes that redundant dispatch in its timings. See the corrected Ayaneo experiment below for active guided RCAS.

## Held-out screenshot reconstruction

These are **separate** results on 40 public screenshots, eight per title. Area-downsampled inputs were rebuilt at 1.5×, with an outer border excluded from scoring to reduce HUD and watermark influence. The reference was 1920×1080 except for Deus Ex (1278×720 after alignment); Borderlands source images were reduced from 4K to make the 1080p references. No MAKO or SMAA results are inferred from this set.

| Title | Bilinear | FSR 1 + RCAS | Phase + lighter RCAS | Cross12 + lighter RCAS |
|---|---:|---:|---:|---:|
| Borderlands GOTY Enhanced | 6.76 | 6.33 | 5.59 | 5.58 |
| Cloudpunk | 7.87 | 6.99 | 6.41 | 6.41 |
| Cyberpunk 2077 | 5.90 | 5.31 | 4.65 | 4.67 |
| Deus Ex: Human Revolution – Director's Cut | 6.97 | 6.37 | 5.63 | 5.66 |
| Mafia III: Definitive Edition | 4.02 | 4.15 | 3.32 | 3.35 |
| **Mean RGB RMSE ↓** | **6.30** | **5.83** | **5.12** | **5.13** |

Phase is a bounded cubic reconstruction with a learned subpixel-phase luma residual. Cross12 drops four corner taps and folds their weights into neighbors. Both improved on FSR 1 by about **12%** in mean RGB RMSE with lighter RCAS; both did worse at the same strong RCAS setting (6.46 and 6.55). The same gain is not an equal-sharpness comparison: FSR 1 + RCAS reached 86% of reference edge contrast on average, while Phase and Cross12 with that gain reached about 100%. The lighter settings came from earlier clips and were not tuned on the screenshots. Downsampling a screenshot tests reconstruction, not how a game renders at native low resolution, and cannot test recovery of details already lost to TAA.

## Sharpening and AA candidates

On a separate three-clip benchmark using Phase and matched edge contrast, bounded directional luma reduced frame-delta error vs. RCAS on all three clips; it looked softer on some scenes. NVIDIA NVSharpen also reduced frame-delta error, but only narrowly beat directional luma on one clip. Median 1200p pipeline times across three runs were **0.296 / 0.313 / 0.356 ms** for RCAS / directional / NVSharpen on the 8060S. These times are not directly comparable to the paired chart above.

For the Ayaneo, test **Vanilla (Cross12 + adjustable light RCAS)** with existing in-game AA, and
**input-resolution SMAA → Cross12 with sharpening off by default** for AA-off titles. No SMAA preset was deployed to Gamescope in these experiments.

## iMMERSE-inspired SMAA scheduling

iMMERSE packs detected edge pixels into fewer GPU waves before the blend-weight search. We tested the
same scheduling idea on upstream SMAA without dropping sparsely populated tiles. An explicit no-edge
check and a subgroup-ballot workgroup compactor both produced pixel-identical RGB outputs against the
reference schedule on 11 test frames, including flat images, isolated edges, partial tiles, dense
diagonals, and gameplay.

| 800p → 1200p historical pipeline, 8060S | Reference GPU ms ↓ | Skip non-edge pixels | Compact edge work |
|---|---:|---:|---:|
| OpenArena AA-off | 0.469 | 0.439 | 0.470 |
| Controlled scene | 0.431 | 0.465 | 0.421 |
| Dense diagonals | 0.534 | 0.529 | 0.495 |

These are medians of three GPU runs per scene from a separate scheduling test. Compaction cut about
7% on dense diagonals but did not help OpenArena; the simple skip helped OpenArena but regressed the
controlled scene. Neither replaces the reference schedule yet. Next, measure packed edge buffers and
the same schedules on the 680M. See the [raw data](../../results/spatial/smaa-sparse.csv) and
[benchmark runner](../../spatial/smaa_sparse_ab.py).

## Corrected guided sharpening on the Ayaneo 2

The fixed benchmark passes the configured RCAS strength to the guided stage. We compared the original
three-read mask with a one-read alternative: write the maximum of the four blend weights into the AA
image's otherwise unused alpha while blending RGB, then sample that alpha for sharpening. This adds
no pass. Taking the maximum before interpolation can increase attenuation near crossing edges.

| 680M, battery, 800p → 1200p | Controlled GPU ms ↓ | OpenArena GPU ms ↓ | RGB RMSE ↓ | Motion error ↓ |
|---|---:|---:|---:|---:|
| SMAA → Cross12, sharpening off | 1.011 | 0.973 | 3.177 | 4.506 |
| SMAA → Cross12 → RCAS | 1.182 | 1.230 | 3.941 | 5.650 |
| SMAA → Cross12 → guided RCAS, three reads | 1.292 | 1.274 | 3.889 | 5.575 |
| SMAA → Cross12 → guided RCAS, one read | 1.301 | 1.263 | 3.887 | 5.573 |

All four used the same packed edge buffer and compacted weights stage. We measured 12 synthetic motion
frames and three native AA-off OpenArena frames with three alternating runs per input and variant.
The one-read variant changed RGB by at most three code values and gave no consistent timing win.
Active guidance marginally improved on plain RCAS, but **turning sharpening off was both faster and
better at reconstructing this AA-off scene**, including the moving wires and fence. This does not
preclude adjustable sharpening for games whose existing AA looks soft.
[Summary and regional errors](../../results/spatial/ayaneo-guidance.csv) ·
[Per-run timings](../../results/spatial/ayaneo-guidance-timings.tsv).

## Data and credit

- [Paired per-frame data](../../results/spatial/paired.csv) · [MAKO calibration](../../results/spatial/calibration.csv) · [40-screenshot summary](../../results/spatial/screenshot-summary.csv). Regenerate the plot and table with `python tools/spatial_pareto.py` (Matplotlib).
- Sharpening: [motion scores](../../results/spatial/sharpen-motion.csv) · [1200p GPU timings](../../results/spatial/sharpen-timing-1200p.csv).
- [Upstream SMAA](https://github.com/iryoku/smaa/tree/71c806a838bdd7d517df19192a20f0c61b3ca29d) supplies the published SMAA 1x algorithm and lookup tables. OpenArena uses the bundled `demo088-test1` replay, OpenGL 1 with multisampling and FXAA disabled.
- Pascal Gilcher’s [iMMERSE](https://github.com/martymcmodding/iMMERSE) SMAA and local-contrast sharpening shaders inspired the experiments. Pascal granted permission to benchmark and experiment with the shaders and to use ideas and snippets in experiments, not to incorporate the full shader source. [HQAA](https://github.com/lordbean-git/HQAA) inspired using AA blend weights to attenuate sharpening. The iMMERSE and HQAA shaders themselves were not timed in the paired run.

### Rerun the paired benchmark

Build the [Vulkan timestamp harness](../../spatial/aa_bench.cpp) with a C++20 compiler and Vulkan headers and loader, then run:

```sh
c++ -std=c++20 -O2 spatial/aa_bench.cpp -lvulkan -o aa_bench
python -m spatial.mako_ab results/spatial/learned-1.5.npy GAMESCOPE_SHADER_DIR \
  SMAA_UPSTREAM_DIR ./aa_bench PINNED_MAKO_SHADER OPENARENA_AA_OFF.mkv output/mako-ab
```

Use the linked upstream revisions, a Gamescope shader directory containing `ffx_a.h` and `ffx_fsr1.h`,
FFmpeg, NumPy, Pillow, `glslangValidator`, and `spirv-val`. The bundled `.npy` is the fitted 1.5× Phase
table used in the run; the harness folds the corner taps for Cross12. The OpenArena clip must already be
1280×800; the runner does not resize it. The reported runs use native Windows Vulkan from WSL (`--windows`).

This command uses the corrected guided strength; the historical chart uses the committed CSV, not a
rerun. For the one-read experiment, build the blend shader with `SMAA_BLEND` + `SMAA_BLEND_GUIDANCE`
and the post shader with `SMAA_POSTMASK` + `SMAA_POSTMASK_GUIDANCE`, using the runner's prepared SMAA
include. Run that pair with `SPATIAL_SMAA_GUIDANCE_ALPHA=1` and `SPATIAL_RCAS_STOPS=0.777`.
