# HLX DLSS by output size and preset on the Ayaneo 2's panel (2026-11-28, 15 W)

Which output size and preset gives the best picture for its cost on the 1920x1200 panel, with HLX DLSS (HelixSR 3.4.1) as the
upscaler and gamescope scaling smaller outputs to the panel with FSR 1 at the device's sharpness setting.

## Method

- Kit: `--panel 1920x1200 --sweep-targets --save-pictures` (`build/skit`): outputs 1280x800, 1440x900, 1680x1050, 1920x1200
  (all 16:10) x Quality (1.5), Balanced (1.7), Performance (2.0), Ultra Performance (3.0); the scene shows the panel's field
  of view at every output size, so every output is scored against the same native 1920x1200 frame. DLSS PerfQualityValue
  per preset (MaxQuality / Balanced / MaxPerf / UltraPerformance).
- Slots: `hlxd` = `DeepReuse = 1:4`, `NetworkResolution = fast`; `hlxd-full` = same with `NetworkResolution = full`
  (differs only at UP); second run `hlxd-exact` = `DeepReuse = exact`.
- Scaling to the panel: `kit/fsr1.py`, a port of gamescope's FSR 1 (EASU, FP16 path as gamescope picks on this GPU, then
  RCAS at 0.1 stops = the device's `GAMESCOPE_FSR_SHARPNESS = 1`, Steam's slider at 4 of 5); 1920x1200 outputs are not
  processed (gamescope applies FSR only when scaling). Scores: SSIM x100 against the native panel frame after sub-pixel
  alignment, worse of still and moving (`kit/panel_score.py --filter fsr1 --sharpness 0.1 --half`).
- Cost: upscaler ms (median over ~7 rounds); total frame cost modelled as `game_ms_at_native_1200p x render pixels / panel
  pixels + upscaler ms`, shown for a game taking 20 ms at native 1200p.

Raw and tables: results/2026-11-28-ayaneo/sweep (`score-fsr1.md`, `results-raw.txt`, `exact-vs-1to4/`).

## Results (`DeepReuse 1:4`, `NetworkResolution fast`)

| output | Quality | Balanced | Performance | Ultra Performance |
|---|---|---|---|---|
| 1280x800 | 64.3 / 3.10 ms | 78.5 / 2.99 ms | 77.7 / 2.88 ms | 68.0 / 1.86 ms |
| 1440x900 | 78.4 / 3.98 ms | 86.1 / 3.98 ms | 83.2 / 3.90 ms | 69.7 / 2.33 ms |
| 1680x1050 | 75.4 / 5.43 ms | 88.2 / 5.45 ms | 86.7 / 5.33 ms | 78.4 / 3.29 ms |
| 1920x1200 | 77.4 / 6.92 ms | **92.6 / 6.81 ms** | **91.9 / 6.67 ms** | 74.9 / 4.19 ms |

(SSIM on the panel / HLX DLSS time.) `NetworkResolution = full` at UP: 66.5 / 68.9 / 50.4 / 61.3 at 3.6-7.9 ms: worse and
slower than `fast` at every size.

![HLX DLSS sweep](../docs/img/hlxd-sweep.png)

**Pareto front** (game at 20 ms at native 1200p; total ms / SSIM): 800p UP 2.8 / 68.0, 900p UP 3.6 / 69.7, 800p P 5.1 /
77.7, 1050p UP 5.0 / 78.4, 800p B 6.1 / 78.5, 900p P 6.7 / 83.2, 900p B 7.9 / 86.1, 1050p P 9.1 / 86.7, 1050p B 10.7 / 88.2,
**1200p P 11.7 / 91.9**, 1200p B 13.7 / 92.6.

- **The knee is 1920x1200 Performance**: the largest quality step on the front (+3.7 over 1050p B for +1 ms), and only
  +0.7 below 1200p Balanced for 2 ms less.
- **When the frame budget is tight, 1440x900 Balanced or Performance** (86.1 / 83.2) beat every 800p option and 1200p Ultra
  Performance, with gamescope's FSR 1 doing the last step.
- **1920x1200 Ultra Performance (`fast`) is dominated:** 800p Performance and 1050p Ultra Performance look better (77.7 /
  78.4 vs 74.9) for less total cost.
- **Quality is never on the front** (see below).

## `DeepReuse`: exact vs 1:4

Second run, both slots in the same pass; SSIM at each output's own size (no scaling), still / moving:

| output | preset | exact | 1:4 |
|---|---|---|---|
| 1280x800 | Q | 90.2 / 82.7 | 90.1 / **64.0** |
| 1440x900 | Q | 94.8 / 88.7 | 94.8 / **82.0** |
| 1680x1050 | Q | 94.1 / 91.7 | 94.3 / **77.5** |
| 1920x1200 | Q | 94.4 / 90.6 | 94.4 / **77.4** |
| 1920x1200 | B | 93.9 / 92.5 | 93.3 / 92.6 |
| 1920x1200 | P | 94.0 / 92.0 | 94.0 / 91.9 |
| 1680x1050 | B / P | 93.5 / 90.4, 92.2 / 89.0 | 93.4 / 90.1, 92.7 / 88.4 |
| 1440x900 | B / P | 94.4 / 90.2, 91.1 / 83.1 | 94.4 / 89.8, 94.2 / 83.7 |

HLX DLSS time, exact vs 1:4 (ms): 800p 3.79/3.05 (Q), 3.66/3.01 (B), 3.63/2.90 (P); 900p 4.83/3.98, 4.88/4.00, 4.79/3.93;
1050p 6.79/5.37, 6.73/5.48, 6.66/5.36; 1200p 8.26/6.93, 8.21/6.86, 8.13/6.74.

- `1:4` is 16-21% faster at every size and preset.
- At **Balanced and Performance** it keeps the picture (within ~0.5 SSIM in motion).
- At **Quality** it loses 7-19 points **in motion** at every size (still frames are unaffected): use `exact` with Quality,
  or Balanced. Even with `exact`, Quality scores below Balanced in motion here (e.g. 1200p 90.6 vs 92.5), so Balanced is
  the better pick on this panel.
- One outlier: `exact` at 1280x800 Performance scores 55.9 on the still scene (65.7 moving) in both rounds where `1:4`
  scores 89.2; cause unknown [INFERENCE: a HelixSR path specific to that size/preset].

## Limits

Single frames of one synthetic scene (thin lines over a fine checker), so temporal stability is not scored beyond the
moving scene's frame; one device at 15 W; the total-cost model assumes the game's cost scales with render pixels.
