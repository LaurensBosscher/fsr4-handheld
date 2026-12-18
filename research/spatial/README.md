# Spatial upscaling on handheld GPUs

The goal is a practical FSR 1 alternative for the Ayaneo 2 and similar devices: a color-only scaler for games with their own AA, and an optional spatial AA preset for older games without it. See the [latest 680M frontier](#ayaneo-2-frontier-after-rdna2-tuning); the earlier laptop benchmark below is a separate Radeon 8060S run.

- [CGVQM benchmark](CGVQM.md): Intel's CGVQD video corpus and CGVQM metric comparing MAKO 5.8 and PR #131 Cross12 on every scene; scripts in [`cgvqm/`](cgvqm/), tables in [`results/spatial/cgvqm`](../../results/spatial/cgvqm).
- [Experiment and code ledger](ITERATIONS.md): decisions, failed candidates, source revisions, and result tables; see also the [early Ayaneo harnesses](historical/README.md).
- [Dataset and reproduction guide](DATASETS.md): inputs, source links, settings, splits, and availability.
- [Exact synthetic benchmark fixtures](../../results/spatial/fixtures/rdna) and [MAKO Decky integration evidence](MAKO.md).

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

## Ayaneo 2 frontier after RDNA2 tuning

**Horizontal phase reuse moved the quality end of the frontier from 1.007 to 0.754 ms without
changing any RGB pixel on the 12 controlled frames.** MAKO FP16 remains the fastest option.
The optimized no-sharpen SMAA path also beats the LS1 Performance (setting 0) point on both
plotted axes in this test. That comparison is not a claim about perceptual sharpness or every game.

![Ayaneo 2 controlled reconstruction quality versus GPU time, before and after phase reuse](../../docs/img/ayaneo-rdna-pareto.png)

| # | Pipeline | Controlled GPU ms ↓ | RGB RMSE ↓ | Motion error ↓ | OpenArena GPU ms ↓ | OpenArena p95 ↓ | Frontier |
|---:|---|---:|---:|---:|---:|---:|:---:|
| 1 | FSR 1 + RCAS | 0.991 | 4.811 | 6.803 | 1.048 | 1.172 | — |
| 2 | MAKO FP16 | 0.582 | 4.358 | 5.836 | 0.655 | 0.849 | Yes |
| 3 | LS1 Performance (setting 0) | 0.926 | 4.097 | 5.573 | 0.920 | 1.064 | — |
| 4 | Cross12 + RCAS | 0.931 | 5.895 | 8.727 | 0.965 | 1.209 | — |
| 5 | SMAA → Cross12, sharpening off | 1.007 | 3.177 | 4.506 | 0.970 | 1.207 | — |
| 6 | SMAA → Cross12 → RCAS | 1.209 | 3.941 | 5.650 | 1.202 | 1.471 | — |
| 7 | SMAA → Cross12 → guided RCAS | 1.365 | 3.889 | 5.575 | 1.333 | 1.553 | — |
| 8 | SMAA → folded phase-paired Cross12 | 0.754 | 3.177 | 4.506 | 0.720 | 0.834 | Yes |
| 9 | SMAA → phase-paired Cross12 → RCAS | 1.111 | 3.941 | 5.650 | 1.030 | 1.268 | — |
| 10 | SMAA → phase-paired Cross12 → guided RCAS | 1.174 | 3.889 | 5.575 | 1.171 | 1.326 | — |

These are 1280×800 → 1920×1200 native Vulkan benchmarks on the 680M, on battery with GPU power
management set to `auto`. LS1 uses the installed Lossless Scaling shader via D3D11/Proton/DXVK;
capture and presentation are excluded. Each mode used the same 12 controlled and three OpenArena
input frames, with three launches per frame. Each launch has eight warm-ups and 32 timed samples.
The time columns aggregate per-launch medians (or p95s) first across repeats and then across frames.
Quality is scored on the controlled reference only. The OpenArena timing block resumed after an
interrupted Proton run; the incomplete block is excluded.

### What changed

- **Reuse, not fewer effective taps.** At exact 1.5×, shade adjacent triplets with shared source
  loads, luma and bounds. The third pixel also reuses most of the pair's footprint. Fold the outer
  rows to their two real taps. Both sharpened variants were also pixel-identical on the controlled
  frames. The OpenArena differences were at most one RGB code value with sharpening off, and two
  with plain or guided RCAS.
- **Fusion and search tuning did not justify a change.** The separate instrumented OpenArena
  profiles put the baseline scale interval at about 0.582 ms and the pair-only interval at 0.388 ms.
  Fusing the SMAA blend into a 24×24 Cross12 LDS tile was slower end to end. Wave32/wave64,
  smaller weight groups and shorter orthogonal searches did not consistently speed up the
  pipeline. Shortening search also changed some OpenArena pixels by up to 34 code values.

### With a game rendering

The same GPU processed the replay inputs while OpenArena rendered `oa_dm3` in a separate headless
Gamescope session with the `radeonsi` Rembrandt renderer. This is contention testing, not the
game's own frame time; each replay frame and mode was run six times.

| SMAA path | Baseline GPU ms ↓ | Phase reuse GPU ms ↓ | Baseline p95 ↓ | Phase reuse p95 ↓ |
|---|---:|---:|---:|---:|
| Sharpening off | 0.977 | 0.723 | 1.099 | 0.836 |
| Plain RCAS | 1.184 | 1.047 | 1.474 | 1.201 |
| Guided RCAS | 1.268 | 1.198 | 1.498 | 1.269 |

[Screening summary](../../results/spatial/ayaneo-rdna/screen.csv) ·
[Pass profiles](../../results/spatial/ayaneo-rdna/stages.csv) ·
[Confirmation summary](../../results/spatial/ayaneo-rdna/confirm.csv) ·
[Live-load summary](../../results/spatial/ayaneo-rdna/live-load.csv).
Per-frame scores, timing runs and boundary checks are in the same results directory.
The phase-paired kernel is a benchmark candidate; no Gamescope preset was changed.

## Data and credit

- [Paired per-frame data](../../results/spatial/paired.csv) · [MAKO calibration](../../results/spatial/calibration.csv) · [40-screenshot summary](../../results/spatial/screenshot-summary.csv). Regenerate the plot and table with `python tools/spatial_pareto.py` (Matplotlib).
- Sharpening: [motion scores](../../results/spatial/sharpen-motion.csv) · [1200p GPU timings](../../results/spatial/sharpen-timing-1200p.csv).
- Cross12 is a project implementation, not a port of LS1 or FSR 1. Phase borrows learned subpixel filters from [RAISR](https://arxiv.org/abs/1606.01299); Cross12 borrows the outline of [EASU's 12-tap footprint](https://github.com/GPUOpen-Effects/FidelityFX-FSR/blob/master/ffx-fsr/ffx_fsr1.h), not its filter. LS1 inspired reconstructing luma detail on top of conventional color reconstruction; its code and weights were not used in either method.
- [SMAA: Enhanced Subpixel Morphological Antialiasing (Jimenez et al., Eurographics 2012)](https://www.iryoku.com/smaa/downloads/SMAA-Enhanced-Subpixel-Morphological-Antialiasing.pdf). [Reference SMAA at `71c806a`](https://github.com/iryoku/smaa/tree/71c806a838bdd7d517df19192a20f0c61b3ca29d) supplies the SMAA 1× algorithm and lookup tables.
- Pascal Gilcher’s [iMMERSE](https://github.com/martymcmodding/iMMERSE) SMAA and local-contrast sharpening shaders inspired the experiments. License permits benchmarkings and experiments with the shaders and to use ideas and snippets in experiments, not to incorporate the full shader source. [HQAA](https://github.com/lordbean-git/HQAA) inspired using AA blend weights to attenuate sharpening. The iMMERSE and HQAA shaders themselves were not timed in the paired run.
- Third-party gameplay images and videos are cited rather than mirrored. Original synthetic fixtures and numerical measurements are published here. LS1 results require a lawful local Lossless Scaling installation; no DLL or extracted code is shipped.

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

### Rerun the Ayaneo sweep

Prepare the pinned shader modules and input frames on a workstation, then copy the generated kit,
the native `aa-bench-rdna` build, and `spatial/rdna_ab.py` to the Ayaneo. For the LS1 control, build
[`spatial/ls1.cpp`](../../spatial/ls1.cpp) as `ls1.exe` with LLVM-MinGW (`-std=c++20 -O2 -static -ld3d11`)
and use the installed Lossless Scaling build with SHA-256
`626b196d799606cd4250b7b29e04228692ab70cf56a5d1bbb56d748c8219f0eb`. No Lossless Scaling binaries are included.

```sh
# Workstation
python -m spatial.rdna_ab prepare results/spatial/learned-1.5.npy GAMESCOPE_SHADER_DIR \
  SMAA_UPSTREAM_DIR PINNED_MAKO_SHADER OPENARENA_AA_OFF.mkv KIT
c++ -std=c++20 -O2 spatial/aa_bench.cpp -lvulkan -o KIT/aa-bench-rdna

# Ayaneo, after copying the kit and runner
python3 rdna_ab.py run KIT RESULTS --images

# Workstation, after copying RESULTS back
python -m spatial.rdna_ab score RESULTS --images
python -m tools.spatial_rdna_frontier results/spatial/ayaneo-rdna/confirm.csv docs/img/ayaneo-rdna-pareto.png
```

Use `--modes` for the finalist subset, `--profile` in a separate run for stage timings, or
[`run-openarena-load.sh`](../../spatial/run-openarena-load.sh) to run a benchmark with a separate
OpenArena instance rendering. The fixture requires the bundled 0.8.8 demo captured natively at 1280×800
without AA; it is not included.

To run only the original synthetic scenes, omit `OPENARENA_AA_OFF.mkv` before `KIT` in `prepare`
and use `run … --scenes controlled partial aligned --modes off pair-fold --images`. This path requires
neither gameplay footage nor Lossless Scaling. The [fixture archive](../../results/spatial/fixtures/rdna)
lets you verify that the kit contains the exact controlled and boundary input pixels.
