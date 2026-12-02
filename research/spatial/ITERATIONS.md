# Spatial experiment and code ledger

This ledger records the spatial-upscaling iterations behind the published 8060S and Ayaneo 2 results: what was tried, which source revision and flags produced it, which runner reproduces it, what failed, and what the numbers do not prove. It complements the [landing README](README.md), the [dataset guide](DATASETS.md), and the [MAKO integration notes](MAKO.md).

The new tables below were recovered from the local experiment directories (`output/`, `.cache/ls1/`) after the initial publication. They are numeric-only, path-sanitized copies; no screenshots, video, DLLs, extracted shaders, or private device paths are included. Tables already in git are linked rather than duplicated.

## Revision map

| Revision | Date | Change | Spatial evidence |
|---|---|---|---|
| `9703b20` | 2026-12-01 10:23 | `docs: publish spatial upscaling quality and GPU tradeoffs` | Initial 8060S paired benchmark, SMAA ordering/scheduling, sharpening, 40-screenshot summary, MAKO comparator |
| `50bf982` | 2026-12-01 10:59 | `fix: pass RCAS strength to guided SMAA benchmarks` | Corrected guided RCAS and Ayaneo guidance experiment |
| `a3955ec` | 2026-12-01 11:44 | `perf: reuse Cross12 phases on RDNA2 and publish Ayaneo frontier` | Phase-paired Cross12, SMAA fusion/scheduling screen, Ayaneo frontier |
| `6154f8c` | 2026-12-01 12:55 | `Update README.md` | iMMERSE credit wording only; no result changes |

The tables below are the durable, sanitized extract from the working data directories. `output/` and `.cache/` remain working data, not source.

## Newly published tables

| Table | Contents | Rows |
|---|---|---:|
| [early-heldout.csv](../../results/spatial/early-heldout.csv) | 7 held-out screenshots × 8 methods × 2 scales | 112 |
| [early-learned-1.5.csv](../../results/spatial/early-learned-1.5.csv) | 7 held-out screenshots × 8 phase/routed methods at 1.5× | 56 |
| [early-learned-2.csv](../../results/spatial/early-learned-2.csv) | Same at 2× | 56 |
| [early-tune.csv](../../results/spatial/early-tune.csv) | 4 tuning images × 8 methods at 1.5× | 32 |
| [early-motion.csv](../../results/spatial/early-motion.csv) | 16 clip/scale pairs × 5 methods, 24 frames each | 80 |
| [early-gpu-timings-680m.csv](../../results/spatial/early-gpu-timings-680m.csv) | Early 680M shader and LS1 timing lines, normalized | 111 |
| [early-8060s-trials.csv](../../results/spatial/early-8060s-trials.csv) | One-frame architecture trials on the 8060S | 27 |
| [early-8060s-timings-1200p.csv](../../results/spatial/early-8060s-timings-1200p.csv) | Early 8060S 1200p shader timings | 8 |
| [smaa-ordering-8060s.csv](../../results/spatial/smaa-ordering-8060s.csv) | Synthetic and OpenArena SMAA ordering | 144 |
| [sharpen-calibration.csv](../../results/spatial/sharpen-calibration.csv) | FSR1/Phase/Cross12 RCAS calibration | 18 |
| [sharpen-stills.csv](../../results/spatial/sharpen-stills.csv) | Phase/Cross12 stills at fixed and edge-matched settings | 18 |
| [sharpen-phase-motion.csv](../../results/spatial/sharpen-phase-motion.csv) | Phase/Cross12 motion table (distinct from the NVSharpen table) | 18 |
| [nvsharpen-calibration.csv](../../results/spatial/nvsharpen-calibration.csv) | RCAS/directional/NVSharpen calibration | 17 |
| [nvsharpen-stills.csv](../../results/spatial/nvsharpen-stills.csv) | RCAS/directional/NVSharpen stills | 9 |
| [screenshot-results.csv](../../results/spatial/screenshot-results.csv) | Full 40-screenshot per-frame reconstruction table | 240 |
| [ayaneo-first-sweep.csv](../../results/spatial/ayaneo-first-sweep.csv) | First 13-variant Ayaneo sweep summary | 13 |
| [ayaneo-first-sweep-frames.csv](../../results/spatial/ayaneo-first-sweep-frames.csv) | Per-frame sweep results | 78 |
| [ayaneo-first-sweep-timings.tsv](../../results/spatial/ayaneo-first-sweep-timings.tsv) | Normalized per-render timing lines | 78 |
| [ayaneo-smaa-scheduling.csv](../../results/spatial/ayaneo-smaa-scheduling.csv) | Ayaneo SMAA scheduling screen summary | 16 |
| [ayaneo-smaa-scheduling-timings.tsv](../../results/spatial/ayaneo-smaa-scheduling-timings.tsv) | Screening rounds | 288 |
| [ayaneo-smaa-scheduling-confirmation.tsv](../../results/spatial/ayaneo-smaa-scheduling-confirmation.tsv) | Finalist confirmation rounds | 96 |
| [ayaneo-smaa-plain-skip-confirmation.csv](../../results/spatial/ayaneo-smaa-plain-skip-confirmation.csv) | Plain/skip confirmation, header restored | 48 |
| [ayaneo-guided-one-vs-three.csv](../../results/spatial/ayaneo-guided-one-vs-three.csv) | One-read vs three-read guided mask differences | 15 |
| [ayaneo-run-conditions.csv](../../results/spatial/ayaneo-run-conditions.csv) | Sanitized battery/power/LS1 identity metadata | 13 |
| [screen-frames.csv](../../results/spatial/ayaneo-rdna/screen-frames.csv) | Ayaneo frontier screening per frame | 270 |
| [live-load-frames.csv](../../results/spatial/ayaneo-rdna/live-load-frames.csv) | OpenArena-contention per frame | 24 |
| [boundaries-runs.csv](../../results/spatial/ayaneo-rdna/boundaries-runs.csv) | Boundary-scene raw timing runs | 24 |
| [profile-runs.csv](../../results/spatial/ayaneo-rdna/profile-runs.csv) | Per-stage profile timing runs | 84 |

Already tracked: [paired.csv](../../results/spatial/paired.csv), [calibration.csv](../../results/spatial/calibration.csv), [screenshot-summary.csv](../../results/spatial/screenshot-summary.csv), [sharpen-motion.csv](../../results/spatial/sharpen-motion.csv), [sharpen-timing-1200p.csv](../../results/spatial/sharpen-timing-1200p.csv), [smaa-sparse.csv](../../results/spatial/smaa-sparse.csv), [ayaneo-guidance.csv](../../results/spatial/ayaneo-guidance.csv), [ayaneo-guidance-timings.tsv](../../results/spatial/ayaneo-guidance-timings.tsv), and the [Ayaneo RDNA frontier directory](../../results/spatial/ayaneo-rdna).

Naming note: the tracked `sharpen-motion.csv` is the **NVSharpen** motion table (`output/nvsharpen-ab/motion.csv`). The Phase/Cross12 motion table was not previously published; it is now `sharpen-phase-motion.csv`. `sharpen-timing-1200p.csv` is the matching NVSharpen timing table.

## Experiment chronology

### E0 · Early screenshot reconstruction and learned phase tables (2026-11-29)

**Question.** Does a learned luma residual over bounded cubic beat Lanczos, EASU, or RCAS on held-out game screenshots, and which residual cap is safe?

**Runner.** `spatial/experiment.py` for the classical baselines and `spatial/learned.py` for the phase/routed fit. Both reduce an RGB image by exact area overlap, reconstruct at 1.5× or 2×, and exclude an 8-pixel border. The learned table is the 1.5× `learned-1.5.npy` used by the GPU harness. The residual is an adaptation of RAISR-style learned subpixel filters, fitted here as a luma-only correction over bounded cubic. The luma-residual direction was motivated by LS1's observed behavior, not by its code or weights.

```sh
python -m spatial.experiment FRAMES --scale 1.5 --scale 2
python -m spatial.learned --scale 1.5 --train TRAIN --test TEST \
  --weights results/spatial/learned-1.5.npy
```

**Data.** Seven held-out Ayaneo Steam screenshots for scoring; one SuperTuxKart frame and one contact sheet for tuning. The images are not redistributed; `frame` labels are stable SHA-256 prefixes of the original basenames, so rows still join across the three tables.

**Outcome.** At 1.5×, `phase-0.1` reached mean SSIM 0.98870 / PSNR 41.43 dB, and `routed-0.1` 0.98906 / 40.53 dB, against Lanczos 0.98591 / 39.55 dB and bounded cubic 0.98499 / 38.91 dB. At 2×, `routed-0.1` led on SSIM (0.97867). Plain RCAS reduced SSIM at these strengths. The residual table became the Phase/Cross12 basis.

**Limit.** This is screenshot reconstruction, not native low-resolution game rendering; it says nothing about motion or TAA. Seven frames are enough for a design check, not a population estimate.

### E1 · Motion clips (2026-11-29)

**Question.** Does the learned residual also reduce frame-to-frame error, or does it shimmer?

**Runner.** `spatial/motion.py` on consecutive RGB24 frames, no frame skipping. It compares weak FSR1, Lanczos, phase-only, hard-routed, and soft-routed residuals. The utility is offline and read-only; it loads a numeric `.npy` with `allow_pickle=False` and checks that the clip size is a whole number of frames.

```sh
python -m spatial.motion CLIPS --size 1280 800 --scale 1.5 \
  --weights results/spatial/learned-1.5.npy
```

**Data.** Public gameplay captures at 24 frames per clip; source filenames are replaced by neutral `clip-*` labels. The footage is not redistributed.

**Outcome.** Across 16 clip/scale pairs, soft routing had the lowest mean frame-delta RMS (1.4827 8-bit code values) and the highest mean SSIM (0.93063), with phase-only at 1.5008 / 0.93018, hard routing 1.4931 / 0.93017, Lanczos 1.5880 / 0.91988, and weak FSR1 1.6823 / 0.92018. Differences between the learned routings are small; the clear win is over Lanczos/FSR1.

**Limit.** Twenty-four-frame chunks, offline reconstruction, and no game-native motion vectors. Frame-delta RMS is a temporal-consistency proxy, not a perceptual flicker score.

### E2 · Early 680M shader and LS1 timing (2026-11-29)

**Question.** Which reconstruction family is cheap enough on the Radeon 680M to justify a full pipeline?

**Runner.** Early `spatial/vk_bench.cpp` + `spatial/scale.comp` variants, and the installed LS1 control through Proton/DXVK. The raw timing lines are preserved in `early-gpu-timings-680m.csv` with GPU names stripped and median/min/p95 split into columns. Three rows have no case label and are marked `unlabeled`; they are the original harness's unlabelled overhead lines.

**Outcome.** Phase-only was about 0.73 ms at 1.5× and 0.70–0.79 ms at 2×, versus FSR1 at about 1.31 ms (1.5×) and 1.02–1.26 ms (2×). Soft routing cost about 0.95–1.14 ms. LS1 Performance was about 1.05–1.28 ms at 1080p/1200p; LS1 Full about 1.98–2.40 ms. These early numbers selected phase-only as the base; they are not the later paired harness.

**Limit.** Single-run medians with no mode rotation or repeat aggregation. Different shader revisions and driver state from the final `aa_bench.cpp` runs; treat as screening, not a frontier.

### E3 · 8060S architecture trials (2026-11-30)

**Question.** Can fewer taps, tile reuse, selective/chroma detail, or paired rendering cut cost without hurting the picture?

**Runner.** `spatial/offline_trials.py`, one frame per source, 8060S native Vulkan.

```sh
python -m spatial.offline_trials CLIPS WEIGHTS HEADERS BENCH --output output
```

**Data.** OpenArena 640×360 → 960×540, Veloren 1280×720 → 1920×1080, Oxenfree 1280×800 → 1920×1200.

**Outcome.** Cross12 was fastest at all three sizes (0.051 / 0.179 / 0.210 ms) and kept RMSE close to the baseline (2.17 / 3.92 / 0.83), far below FSR1 (3.45 / 4.77 / 1.54). `one-pixel` and `tile-reuse` were pixel-identical to the baseline within one code value but slower on Veloren/Oxenfree (0.234/0.268 and 0.314/0.314 ms). `paired-render` had worse RMSE (2.91 / 4.89 / 0.99); `selective-detail` and `chroma-detail` gave no consistent gain. Cross12 advanced; the rest were rejected. Cross12 borrows EASU's cornerless 12-tap footprint from FidelityFX FSR's `ffx_fsr1.h`, **not** the EASU filter: the four corner taps are dropped and their weights folded into neighbours, while the coefficients are fitted separately.

**Limit.** One frame per source, one 8060S, and a tiny 640×360 OpenArena input. The 1200p result is the relevant one for the Ayaneo.

### E4 · Early 8060S 1200p timing (2026-11-30)

**Question.** Does Cross12 stay faster at the actual 800p → 1200p size?

**Runner.** Early `spatial/vk_bench.cpp` driver; the timing text is preserved as `early-8060s-timings-1200p.csv`.

**Outcome.** Cross12 measured 0.198/0.208 ms, baseline 0.234/0.236 ms, one-pixel 0.264/0.264 ms, and tile-reuse 0.307/0.315 ms over two runs. Cross12 remained the base. This is superseded by the timestamped paired benchmark.

**Limit.** Two runs per variant, no repeats/rotation; only indicative.

### E5 · SMAA ordering on the 8060S (2026-12-01)

**Question.** Where should SMAA sit relative to scaling and sharpening?

**Runner.** `spatial/aa_experiment.py` compiles `SMAA_EDGE`, `SMAA_WEIGHTS`, `SMAA_BLEND`, and `SMAA_POSTMASK` and compares six orders. It uses `SPATIAL_RCAS_STOPS=0.777` and `SPATIAL_POST_STRENGTH=0.558`.

```sh
python -m spatial.aa_experiment WEIGHTS HEADERS SMAA BENCH OUTPUT \
  --frames 12 --size 384 240
python -m spatial.aa_experiment WEIGHTS HEADERS SMAA BENCH OUTPUT \
  --clip OPENARENA_AA_OFF.mkv --windows
```

**Outcome.** On the 384×240 synthetic scene, mean RGB RMSE was `smaa-guided` 6.13 < `smaa-before` 7.52 < `smaa-last` 8.92 < `smaa-after-scale` 9.10 < `vanilla` 10.31 ≈ `directional` 10.29. On OpenArena, median GPU time was `smaa-before` 0.452 ms, `smaa-guided` 0.507 ms, `smaa-last` 0.581 ms, `smaa-after-scale` 0.710 ms, versus `vanilla` 0.357 ms. Pre-scale SMAA is the only placement that improved quality at a plausible cost; both output-resolution placements lost.

**Correction.** The historical `smaa-guided` row did dispatch the guided pass, but the harness left RCAS strength at zero. Its output was within one 8-bit code value of no sharpening. `50bf982` fixed the strength plumbing; the historical row is retained for provenance and its timing still includes the redundant dispatch.

**Limit.** The synthetic scene is 384×240; OpenArena contributes 12 frames at 1280×800. These are single runs per frame, not the later repeated scheduling test.

### E6 · Sharpening candidates on the 8060S (2026-11-30 – 2026-12-01)

**Question.** Which sharpener gives edge contrast without adding motion error, and at what edge-matched setting?

**Runner.** `spatial/sharpen_ab.py` for FSR1/Phase/Cross12 and, with `--nis-headers`, the NVIDIA NIS 1.0.3 `NIS_Scaler.h` comparator. Calibration sweeps edge contrast on three clips; stills use one frame per clip; motion uses 36 decoded frames per clip at 24 fps.

```sh
python -m spatial.sharpen_ab CLIPS WEIGHTS HEADERS BENCH \
  --images output --output output/sharpen-ab
python -m spatial.sharpen_ab CLIPS WEIGHTS HEADERS BENCH \
  --nis-headers NIS_SDK --images output --output output/nvsharpen-ab
```

**Outcome.** Edge-matched settings were Phase 0.69 RCAS stops, Cross12 0.777, directional luma 0.558, and NVSharpen 0.167. On motion, directional reduced frame-delta RMS versus RCAS on all three clips: OpenArena 2.870 vs 3.369, Veloren 1.003 vs 1.071, Oxenfree 1.740 vs 2.152. NVSharpen was 3.221 / 0.993 / 1.931: it narrowly beat directional only on Veloren. Median 1200p pipeline times over three runs were 0.296 ms RCAS, 0.313 ms directional, and 0.356 ms NVSharpen. Directional looked softer on some scenes; it remained a candidate, not a default.

**Limit.** Three 384×216 gameplay crops, one still frame per clip, and SDR only. The NIS headers are external; the published table is numeric, not a redistributed SDK.

### E7 · Forty-screenshot reconstruction (2026-12-01)

**Question.** Does the Phase/Cross12 gain survive a larger, more varied screenshot set?

**Data and method.** Forty public screenshots, eight per title, area-downsampled to 1.5× with an outer border excluded. Borderlands sources were reduced from 4K; Deus Ex references are 1278×720. The full per-frame table is `screenshot-results.csv`; the grouped means are the tracked `screenshot-summary.csv`.

**Outcome.** Mean RGB RMSE: bilinear 6.30, FSR1 5.83, Phase + lighter RCAS 5.12, Cross12 + lighter RCAS 5.13. Both learned variants improved on FSR1 by about 12% at the lighter setting; at the same strong RCAS setting they were worse (6.46 and 6.55). FSR1 + RCAS reached 86% of reference edge contrast on average, while Phase/Cross12 with the lighter gain reached about 100%. The lighter settings came from earlier clips and were not tuned on these screenshots.

**Limit and reproduction.** This is screenshot reconstruction, not native low-resolution rendering, and cannot test detail already lost to TAA. The recovered runner is [`spatial/screenshot_ab.py`](../../spatial/screenshot_ab.py). It verifies each image against the size and SHA-256 in `research/spatial/data/screenshots.tsv` and writes `results.csv` and `summary.csv`:

```sh
python -m spatial.datasets fetch screenshots
python -m spatial.screenshot_ab output/screenshot-quality \
  --variants bilinear fsr1 phase-fixed cross12-fixed phase-matched cross12-matched \
  --bench BENCH --headers GAMESCOPE_SHADER_DIR
```

`bilinear` alone needs no Vulkan harness. A bilinear replay of all 40 images reproduces the published `screenshot-summary.csv` rows exactly; the Vulkan variants require the external harness. A byte-exact rerun needs the public images at the pinned hashes; the images themselves are not redistributed.

### E8 · MAKO comparator on the 8060S (2026-12-01, `9703b20`)

**Question.** How does the pinned external MAKO shader compare at the same 800p → 1200p size?

**Runner.** `spatial/mako_ab.py`, pinned shader SHA-256 `2e4068f63bdc4ce90799015a45d090b68f6b101b9d8a624b978f994f11361720`, upstream revision `2e7208a`. Only bindings and parameter plumbing are adapted; the 8×8 workgroup and fused reconstruction/anti-ringing/sharpening stay upstream.

**Outcome.** MAKO FP16 was the speed leader at 0.164 ms versus Cross12 + RCAS at 0.337 ms; FP32 was 0.191 ms with nearly identical errors. On the controlled scene MAKO scored 4.36 RGB RMSE versus Cross12 5.89, but it could not match Cross12's edge contrast on the reserved gameplay crop even at maximum sharpening (both modes about 87% of target). That is not an equal-sharpness win. The full tables are the tracked `paired.csv` and `calibration.csv`.

**Limit.** One 8060S, six frames per dataset, and a reserved crop used for calibration. MAKO is an external GPL-3.0-or-later comparator; its source is not included. See [MAKO.md](MAKO.md) for the separate Decky integration evidence.

### E9 · First broad Ayaneo sweep (2026-12-01 10:41)

**Question.** Which of the candidate pipelines and LS1 settings are worth confirming on the 680M?

**Runner.** Archived [`run.sh` and `score.py`](historical/README.md), predating `spatial/rdna_ab.py`. The runner rotates 13 variants over synthetic-0..2 and OpenArena-0..2, uses `SPATIAL_RCAS_STOPS=0.777`, `SPATIAL_POST_STRENGTH=0.558`, scale tile 16, FSR1 EASU at 0.1 stops, MAKO tile 8/strength 1, and LS1 through Proton Experimental at performance/full settings 0/2/4.

**Outcome.** MAKO FP16 0.590/0.711 ms (synthetic/OpenArena), LS1 Performance 0 0.881/0.959 ms, Cross12 0.975/0.935 ms, FSR1 1.223/1.128 ms, SMAA-guided 1.486/1.393 ms. Quality: SMAA-guided 3.145 RGB RMSE, LS1 Full 0 3.958, MAKO 4.352, Cross12 5.891. This selected finalists; it is not a frontier because each input ran once.

**Limit.** One rotation, three frames per dataset, no repeat aggregation. LS1 is a closed-source installed control, not a source dependency. Device conditions are in `ayaneo-run-conditions.csv`; no TDP is claimed.

### E10 · Ayaneo SMAA scheduling (2026-12-01 10:51)

**Question.** Do packed RG8 edges, direct edge skipping, subgroup compaction, or quad dispatch reduce SMAA cost without changing pixels?

**Runner.** Archived [`rdna-ab.sh`](historical/rdna-ab.sh), using `edge-rg8`, `weights-skip`, `weights-compact`, and `postmask-quad` modules. It compares plain and guided paths over reference/skip/compact/rg8/rg8-skip/rg8-compact (plus quad variants for guided), three rotated rounds, and enforces byte equality with `cmp` on every timed variant. `partial.rgba` is a smoke test only.

**Outcome.** Paired deltas were mixed. Plain `rg8-compact` measured −9.99% controlled / −2.70% OpenArena; plain `skip` −2.06% / −2.20%; plain `compact` +0.90% / +1.84%; guided `rg8-compact` −7.80% / −0.21%; guided `rg8` −1.02% / −1.40%; all quad variants regressed. Confirmation reran finalists: plain skip 1.18978/1.23762 ms versus reference 1.3314/1.32618 ms on synthetic frame 0; rg8-compact 1.17094/1.38672 ms versus reference 1.32146/1.31022 ms. The spread is comparable to the effect, so no scheduling change was adopted.

**Limit.** The exact intermediate executable is unavailable; the committed `rdna_ab.py` does not expose the exact `rg8`/`quad` screening combinations. The result is a screening record, not a reproducible finalist.

### E11 · Ayaneo guided sharpening and the strength bug (`50bf982`)

**Question.** Can a one-read mask replace the three-read guided mask, and does active guidance beat plain RCAS?

**Runner.** [`guidance-run.sh` and `guidance-score.py`](historical/README.md) accompany `spatial/aa_bench.cpp` and `spatial/smaa_experiment.comp`. `SPATIAL_SMAA_GUIDANCE_ALPHA=1` selects the one-read alpha mask, `SPATIAL_RCAS_STOPS=0.777`, and `SPATIAL_SMAA_RG8=1`. The scorer reports regional errors and pixel deltas.

**Outcome.** One-read versus three-read changed at most one code value on the 12 synthetic frames and at most three on OpenArena; the changed-pixel fraction was about 0.8% synthetic and 0.015% OpenArena. It gave no consistent timing win (1.301 vs 1.292 ms synthetic; 1.263 vs 1.274 ms OpenArena). Turning sharpening off was both faster and better on this AA-off scene: 1.011/0.973 ms and 3.177 RGB RMSE versus plain RCAS 1.182/1.230 ms and 3.941. The historical guided rows were corrected by `50bf982`.

**Limit.** Twelve synthetic motion frames and three OpenArena frames, three alternating runs per input/variant. The guidance mask is tuned for this scene; it is not a general sharpening recommendation.

### E12 · Ayaneo RDNA2 phase reuse frontier (`a3955ec`)

**Question.** Can Cross12 reuse horizontal phases at exact 1.5×, and can SMAA scheduling/fusion be made faster without changing pixels?

**Runner.** `spatial/rdna_ab.py` (`prepare`, `run`, `score`), `spatial/aa_bench.cpp`, `spatial/ls1.cpp` for the LS1 control, `spatial/run-openarena-load.sh` for contention, and `tools/spatial_rdna_frontier.py` for the table/plot.

```sh
python -m spatial.rdna_ab prepare WEIGHTS HEADERS SMAA MAKO [OPENARENA_AA_OFF.mkv] KIT
python -m spatial.rdna_ab run KIT RESULTS --images
python -m spatial.rdna_ab score RESULTS --images
python -m tools.spatial_rdna_frontier results/spatial/ayaneo-rdna/confirm.csv \
  docs/img/ayaneo-rdna-pareto.png
```

**Outcome.** Horizontal phase reuse was pixel-identical on the controlled frames and moved the quality end of the frontier from 1.007 to 0.754 ms. OpenArena fell from 0.970 to 0.720 ms. Sharpened pair-fold variants were 1.111/1.174 ms; fused blend 1.051 ms; skip 1.085 ms; wave32 1.048 ms; wave64 1.011 ms; compact8 variants 1.036–1.091 ms; short orthogonal search 1.007 ms but changed OpenArena pixels by up to 34 code values. Under OpenArena GPU contention, pair-fold measured 0.723 ms versus off 0.977 ms. Boundary scenes measured pair-fold 0.014 ms versus off 0.018 ms; the partial-tile p95 spread is larger than the difference. See the [result tables](../../results/spatial/ayaneo-rdna) for per-frame and per-run data.

**Limit.** Twelve controlled frames and three OpenArena frames, battery, GPU power management `auto`; no game-native frame time and no presentation cost. LS1 is an installed black-box control. The OpenArena capture is not included; a rerun needs a 1280×800 AA-off capture. The `confirm-openarena` block duplicates the openarena rows of `confirm/timings.csv` and its stage table is empty; it is not published as new evidence. The README's "interrupted Proton run" refers to that duplicate/incomplete block.

## Flags and shader defines

| Flag | Effect | Values used |
|---|---|---|
| `SPATIAL_RCAS_STOPS` | RCAS strength in stops | FSR1 0.1; Cross12/guided 0.777 |
| `SPATIAL_POST_STRENGTH` | Directional luma gain / post strength | 0.558 |
| `SPATIAL_POST_TILE` | Post-pass tile size | 16 RCAS; 32 NVSharpen |
| `SPATIAL_SCALE_EASU` | Force EASU constants for the scale stage | 1 for FSR1 |
| `SPATIAL_SCALE_TILE` | Scale workgroup tile | 8 MAKO; 16 Cross12/SMAA |
| `SPATIAL_SCALE_STRENGTH` | MAKO tuning strength in `con[3].w` | 1 |
| `SPATIAL_SCALE_LAYOUT` | Specialized 1.5× dispatch layout | `pair`, `fused` |
| `SPATIAL_WEIGHT_TILE` | SMAA weight-search tile | 8 or 16 |
| `SPATIAL_WEIGHT_WAVE` | SMAA weight-search wave size | 32 or 64 |
| `SPATIAL_PROFILE` | Emit per-stage profile lines | 1 in profile runs |
| `SPATIAL_SMAA_RG8` | Packed RG8 edge target | 1 in the RDNA2 runner |
| `SPATIAL_SMAA_GUIDANCE_ALPHA` | One-read alpha guidance mask | 1 |
| `SPATIAL_ALLOW_CPU` | Allow the software Vulkan device | 1 for offline trials |

Shader defines used by the runners: `LEARNED`, `PHASE_ONLY`, `EXACT_PHASE`, `CROSS12`, `CROSS12_PAIR`, `CROSS12_FOLDED`, `FIXED_PHASE`, `RCAS`, `RCAS_LUMA`, `RCAS_DIRECTIONAL`, `EASU`, `SMAA_EDGE`, `SMAA_EDGE_RG8`, `SMAA_WEIGHTS`, `SMAA_WEIGHTS_COMPACT`, `SMAA_WEIGHTS_SKIP`, `SMAA_SHORT_ORTHO`, `SMAA_BLEND`, `SMAA_BLEND_GUIDANCE`, `SMAA_POSTMASK`, `SMAA_POSTMASK_GUIDANCE`, `SMAA_FUSED_BLEND`, `MAKO_SCALING_FP16`, `SELECTIVE_DETAIL`, `CHROMA_DETAIL`, `ONE_PIXEL`, `REUSE_TILE`, `FUSED_DETAIL`, `GAMESCOPE_NIS`, `GAMESCOPE_FSR`.

`--windows` runs the native Windows Vulkan harness from WSL and adds the relevant environment keys to `WSLENV`. `--ffmpeg` selects the decoder. `--frames` limits decoded inputs. `--repeats` controls per-frame timing repeats; the final frontier used three.

## Failures, rejected candidates, and why

| Candidate | Result | Why it was rejected |
|---|---|---|
| One-pixel / tile-reuse | Pixel-identical to baseline within one code value; slower on Veloren/Oxenfree and at 1200p | No quality gain, no speed gain |
| Paired rendering | Worse RGB RMSE (2.91/4.89/0.99) | Extra reconstruction cost without a matching quality win |
| Selective / chroma detail | RMSE close to baseline, no consistent gain | Added complexity for noise-level differences |
| Post-scale SMAA (`smaa-after-scale`, `smaa-last`) | Higher synthetic RMSE (9.10/8.92) than pre-scale (7.52) | Scaling before AA loses edge information |
| Guided RCAS with zero strength | Historical row was within one code value of no sharpening | Harness bug, fixed in `50bf982`; do not use the old row as active guidance |
| Fused SMAA blend + Cross12 | 1.051 ms versus 0.754 ms pair-fold | LDS tile fusion was slower end to end |
| Wave32/wave64, compact8, skip8 | Inconsistent wins; some regressions | Effect within run-to-run spread |
| Short orthogonal search | 1.007 ms but changed OpenArena pixels by up to 34 code values | Not pixel-equivalent; not adopted |
| One-read guided mask | Max 1–3 code values difference; no consistent timing win | No measurable benefit over three reads |
| MAKO FP32 | Nearly identical errors to FP16, slower | No quality justification for the extra cost |
| LS1 Full | 1.98–2.40 ms at 1080p/1200p, much slower than Performance | Speed cost too high for the measured quality |
| `confirm-openarena` block | Duplicates openarena rows; stage table empty | Incomplete/duplicate; excluded |

## Reproduction notes

- **Paired 8060S benchmark.** `spatial/aa_bench.cpp`, `spatial/mako_ab.py`, pinned MAKO shader, upstream SMAA, FFmpeg, NumPy/Pillow, `glslangValidator`, `spirv-val`; run with `--windows` from WSL. The exact command is in the landing README.
- **Ayaneo frontier.** Prepare the kit on a workstation, copy it plus `aa-bench-rdna` and `rdna_ab.py` to the device, run `python3 rdna_ab.py run KIT RESULTS --images`, copy the results back, then `python -m spatial.rdna_ab score RESULTS --images`. Use `--scenes controlled partial aligned --modes off pair-fold --images` for a synthetic-only check that needs no gameplay footage or LS1. `run-openarena-load.sh` adds a separate OpenArena instance for contention; it needs a local OpenArena root and a 1280×800 AA-off capture.
- **SMAA scheduling.** `spatial/smaa_sparse_ab.py` reproduces the 8060S sparse scheduling table; the [historical Ayaneo scripts](historical/README.md) cover E9–E11.
- **Sharpening.** `spatial/sharpen_ab.py` writes calibration, stills, motion, and comparison videos. The video files are intentionally not published.
- **Screenshot reconstruction.** [`spatial/screenshot_ab.py`](../../spatial/screenshot_ab.py) replays the 40-image table from the pinned manifest: `python -m spatial.datasets fetch screenshots`, then `python -m spatial.screenshot_ab OUTPUT --variants ... --bench BENCH --headers GAMESCOPE_SHADER_DIR`. It verifies size/SHA-256 before scoring and writes `results.csv`/`summary.csv`. `bilinear` alone needs no Vulkan harness.
- **Plots.** `python tools/spatial_pareto.py` regenerates the 8060S Pareto chart and table; `python -m tools.spatial_rdna_frontier SUMMARY PLOT` regenerates the Ayaneo chart.

## Data hygiene and availability

- Removed all `/home/...` paths, Steam screenshot IDs, Proton prefixes, and install locations. `ayaneo-run-conditions.csv` keeps only battery/power state and the LS1 DLL SHA-256 as an identity check.
- Early screenshot labels are `shot-<12 hex>` derived from the original basenames. Early motion clips use neutral `clip-*` labels. The original images, clips, and source filenames are withheld because they are third-party media or device-session data.
- Project-generated synthetic inputs, references and GPU outputs are published. Gameplay screenshots and clips, DLLs, executables, SPIR-V binaries, and extracted shaders are not. LS1 is used only as an installed black-box control.
- The MAKO shader source is GPL-3.0-or-later and is not mirrored; `spatial/mako_ab.py` pins its SHA-256 and adapts bindings only. See [MAKO.md](MAKO.md).
- The OpenArena fixture is a locally captured 1280×800 AA-off clip and is not included. The bundled `demo088-test1` replay is the public source; the capture is reproducible from it.
- The new tables were checked structurally after generation: headers, row counts, key uniqueness, numeric timing fields, and absence of private-path tokens.

## Limits

- **Two different GPUs.** The 8060S and the Ayaneo 2's 680M are not directly comparable. The 8060S tables are a design/frontier exploration; the 680M tables are the device result.
- **Timing.** Final runs use per-frame medians over three launches with eight warm-ups and 32 timestamp samples. Early runs are single-pass. GPU clocks, battery state, and background load vary; p95 values are sensitive to outliers. No TDP is claimed for the Ayaneo runs.
- **Quality.** The controlled scene is synthetic; OpenArena contributes three frames; the screenshot set is 40 images. No HDR, no game-native low-resolution rendering, no TAA recovery test, and no perceptual metric. Motion error is frame-delta RMS, not a flicker/ghosting study.
- **Coverage.** SMAA is upstream 1× High only. MAKO and LS1 are external comparators, not integrated defaults. The Gamescope trial packaging is documented separately and was not revalidated here.
- **Reproducibility gaps.** The early Ayaneo runners are archived, but not every intermediate executable or input survived. The [dataset guide](DATASETS.md) identifies which historical inputs are downloadable, recapturable, or private. Exact final synthetic inputs are included; `spatial/screenshot_ab.py` verifies the 40 public screenshot hashes.
- **No full-suite claim.** The tables are measurements, not a claim that one pipeline wins every game. The landing README's recommendations remain scene- and AA-dependent.

## Credits and source citations

- **MAKO.** External comparator and integration target. The pinned standalone shader is [MAKO `spatial_scaling.comp` at `2e7208a`](https://github.com/eugeniosegala/MAKO/blob/2e7208a6e9f21f1c842683441d822228980a24f5/engine/mako-render/src/shaders/spatial_scaling.comp), GPL-3.0-or-later. The integration/Decky evidence is in [MAKO.md](MAKO.md); its source is not mirrored here.
- **SMAA.** Jimenez et al., *SMAA: Enhanced Subpixel Morphological Antialiasing*, Eurographics 2012, [paper](https://www.iryoku.com/smaa/downloads/SMAA-Enhanced-Subpixel-Morphological-Antialiasing.pdf). The reference implementation is pinned at [`71c806a`](https://github.com/iryoku/smaa/tree/71c806a838bdd7d517df19192a20f0c61b3ca29d); its lookup tables are used, not redistributed as art.
- **Phase / RAISR.** The learned subpixel-filter idea is inspired by Romano, Isidoro and Milanfar's [RAISR](https://arxiv.org/abs/1606.01299), adapted here as a 16-tap luma residual over bounded cubic. No RAISR code or weights are used.
- **Cross12 / FidelityFX FSR.** The 12-tap cornerless footprint is borrowed from EASU in [FidelityFX FSR `ffx_fsr1.h`](https://github.com/GPUOpen-Effects/FidelityFX-FSR/blob/master/ffx-fsr/ffx_fsr1.h), **not** the EASU filter. Cross12 drops the four corner taps and folds their weights into neighbours; its coefficients are fitted separately. The external FidelityFX headers are not mirrored.
- **iMMERSE.** Pascal Gilcher's [iMMERSE](https://github.com/martymcmodding/iMMERSE) inspired the SMAA scheduling and local-contrast sharpening experiments. Permission covers benchmarking and experimentation with the shaders and ideas/snippets, not incorporation of the full shader source. No iMMERSE shader is timed in the paired run.
- **HQAA.** [HQAA](https://github.com/lordbean-git/HQAA) inspired using AA blend weights to attenuate sharpening. It is a conceptual reference; its shader is not included.
- **NVIDIA Image Scaling.** The NVSharpen comparator uses NVIDIA Image Scaling SDK 1.0.3 `NIS_Scaler.h` at [`35e13ba`](https://github.com/NVIDIA/NVIDIA-Image-Scaling/commit/35e13ba316c98eeecf16f37eae70ce88019911f6). The SDK headers are external; only the numeric results are published.
- **FSR 1 / FidelityFX.** The FSR1 control uses the Gamescope/FidelityFX EASU + RCAS path; the external `ffx_a.h`/`ffx_fsr1.h` headers are not mirrored.
- **Lossless Scaling (LS1).** LS1 motivated the **luma-residual direction** conceptually; no LS1 code, weights, or extracted shader is used in Phase, Cross12, or the SMAA variants. Separately, the installed closed-source LS1 build is used only as a black-box control through Proton/DXVK at SHA-256 `626b196d799606cd4250b7b29e04228692ab70cf56a5d1bbb56d748c8219f0eb`. It is not the source of the spatial algorithm, and no LS1 code, DLL, or extracted shader is published. The only LS1-derived numbers are timing/quality measurements of that installed control.
- **OpenArena.** Open-source game used for the gameplay clip; the local 1280×800 AA-off capture is not included. The bundled `demo088-test1` replay is the public source.

## Helper scripts

- `spatial/motion.py` is an offline, read-only motion scorer from this research. It was syntax-checked, its module `--help` was exercised with the project venv, and it validates clip size and loads weights with `allow_pickle=False`. It is safe to run on local RGB24 clips and does not write outside stdout.
- `spatial/capture_frames.sh` is a device-only Gamescope capture helper from this research. It was syntax-checked; it derives `XDG_RUNTIME_DIR` from the current UID, honors `GAMESCOPE_WAYLAND_DISPLAY`/`OUT`, checks for `xprop`/`gamescopectl`, and writes only under `$out`. It does not delete anything except a just-captured duplicate frame; it needs a live Gamescope session to run.
- Both are self-contained research utilities with no third-party code. `motion.py` is safe offline; `capture_frames.sh` is safe but device-only.
