# Image quality and quality-vs-speed scores (Ayaneo 2, 15 W, 2026-11-28)

Kit `build/xkit` + HLX FSR 4 / HLX DLSS slots, 30-minute pass with `--save-pictures`; scores by `kit/score.py`.
Raw: results/2026-11-28-ayaneo/groundtruth (results-raw.txt, score.md, sheets/).

## Method

- **Ground truth:** the kit's synthetic scene evaluated analytically at the output size (`G` lines / `native-*.png`;
  `tools/native_ref.py` reproduces the kit's native frames bit for bit). Full FSR 4 is no longer the yardstick.
- **Alignment:** every upscaler's output sits 0.2-0.8 px off this pixel-quantised scene (full FSR 4 about -0.4, -0.3); an
  offset is invisible but costs ~10 SSIM points, so each frame is shifted back exactly (Fourier shift, measured by phase
  correlation within +-3 px) before scoring; the offset is reported.
- **Quality score:** SSIM x100 against the native frame (luma, Gaussian 11x11, sigma 1.5), worse of the still and moving
  scenes; PSNR after the same alignment alongside.
- **Trade-off score:** `value` = speedup over full FSR 4 x the share of full FSR 4's SSIM kept (1.00 = full FSR 4;
  2.00 = twice as fast at its quality). `pareto` marks options no other option beats on both time and SSIM.

## Results at 1920x1200 (the panel)

| preset | slot | ms | SSIM | value | pareto |
|---|---|---:|---:|---:|:---:|
| B | full FSR 4 | 14.98 | 92.1 | 1.00 | |
| B | lt15 (`4.1.2l-lossy-igpu-r2`) | 8.62 | 92.9 | 1.75 | * |
| B | HLX DLSS, DeepReuse 1:4 (+ fast) | 6.90 | 92.7 | 2.19 | * |
| B | FSR 3.1.5 | 5.91 | 91.6 | 2.52 | * |
| P | full FSR 4 | 15.02 | 90.5 | 1.00 | |
| P | lt15 | 8.44 | 90.9 | 1.79 | |
| P | HLX DLSS 1:4 (+ fast) | 6.64 | 91.9 | 2.30 | * |
| P | FSR 3.1.5 | 5.11 | 88.3 | 2.86 | * |
| UP | full FSR 4 | 14.84 | 86.1 | 1.00 | * |
| UP | lt15 | 9.27 | 85.8 | 1.59 | * |
| UP | HLX FSR 4 | 8.85 | 84.4 | 1.64 | * |
| UP | HLX DLSS, NetworkResolution fast | 4.20 | 74.9 | 3.07 | * |
| UP | HLX DLSS, full resolution | 8.01 | 61.3 | 1.32 | |
| UP | FSR 3.1.5 | 4.64 | 61.1 | 2.27 | |

1920x1080 and 1280x800 follow the same pattern (score.md). XeSS 2 (DP4a, `libxess` 2.0.2) is slower than lt15 at every
target with lower SSIM: dropped.

## Reading

- **Balanced / Performance:** every ML option lands within about 2 SSIM points of the native frame's best; HLX DLSS with
  DeepReuse 1:4 matches lt15's single-frame quality (P: slightly better) at 20-25% less time.
- **Ultra Performance:** a real quality split. Full FSR 4, lt15 and HLX FSR 4 keep the thin lines (SSIM 84-86); HLX DLSS
  `fast` loses them (75; visible in sheets/1920x1200_UP-*.png) at less than half lt15's time; full-resolution HLX DLSS
  and FSR 3.1 break them up (61).
- **Combined HLX DLSS settings:** `DeepReuse` acts only at B/P and `NetworkResolution` only at UP (HelixSR's docs), so
  `DeepReuse = 1:4` + `NetworkResolution = fast` in one helixsr.ini gives 1:4's B/P figures and fast's UP figures.

## Limits

- **Single frames only.** The score compares one output frame per scene with the truth. Temporal stability (shimmer,
  flicker, ghosting) is not measured; that is FSR 3.1's known weakness, so its B/P scores here overstate it. Next: a
  stability score from consecutive frames of the still scene (ideal: no change) and the moving scene (after motion
  compensation).
- **One synthetic scene** (thin lines over a fine checker): a good thin-feature stress test, not a game.
- 15 W timings drift between rounds (early rounds faster); medians of all rounds.
- The kit's own `G` lines (unaligned PSNR against native) disagree between the FidelityFX and NGX paths at Ultra
  Performance even where the pictures are byte-identical (router run: 23.8 vs 25.9 dB at 1200p UP), so one path passes
  the wrong scene time or scene to its native comparison [INFERENCE]. The saved PNGs agree (identical outputs, one native
  frame per target from the same phase table), and `kit/score.py` scores from the PNGs only, so the scores above are not
  affected; the `G` lines are not used until this is fixed.
