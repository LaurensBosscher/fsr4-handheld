# Spatial scaling verification run `20261218T200159Z`

- **Overall: PASS** (exit code 0)
- **Scope: SSH device run on `lbosscher@192.168.1.112`**
- Started: 2026-12-18T20:01:59Z
- Ended: 2026-12-18T20:05:49Z
- Duration: 229.4 s
- Repo commit: `70ca5bb4b922b97ba7c8518e750984fcb6724478`
- MAKO CLI: `/home/laurensarendbosscher/dev/MAKO/engine/build/local/mako-cli/mako-cli`
  - local SHA-256: `d7b22f4e3470ef7a88ea4c9239f027ef92c5f1f4fb6dc6c13e3e67b271299dfa`
  - MAKO source commit: `64f3930887f253ab0852e928f8bdab7754277529`
  - remote copied path: `mako-spatial-verify/mako-cli` (fresh copy verified SHA-256 `d7b22f4e3470ef7a88ea4c9239f027ef92c5f1f4fb6dc6c13e3e67b271299dfa`)

## Environment and logs

- Master run log: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261218T200159Z/run.log`
- Commands and exit codes: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261218T200159Z/logs/commands.log`
- Environment details: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261218T200159Z/environment.txt`
- Device probe: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261218T200159Z/logs/device-info.log`
- Raw quality logs: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261218T200159Z/quality/logs`
- Raw profile logs: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261218T200159Z/profile/logs`
- CGVQM logs: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261218T200159Z/cgvqm/logs`

```text
run_id=20261218T200159Z
started_utc=2026-12-18T20:01:59Z
repo=/home/laurensarendbosscher/dev/fsr4-handheld
repo_git_commit=70ca5bb4b922b97ba7c8518e750984fcb6724478
hostname=SVX-LTP-004
uname=uname_result(system='Linux', node='SVX-LTP-004', release='6.18.58.1-microsoft-standard-WSL2', version='#1 SMP PREEMPT_DYNAMIC Tue Oct 27 00:24:11 UTC 2026', machine='x86_64')
python=3.14.8 (main, Oct 14 2026, 01:04:34) [Clang 23.1.3 ]
device_host=lbosscher@192.168.1.112
execution_mode=ssh
mako_cli=/home/laurensarendbosscher/dev/MAKO/engine/build/local/mako-cli/mako-cli
mako_cli_sha256=d7b22f4e3470ef7a88ea4c9239f027ef92c5f1f4fb6dc6c13e3e67b271299dfa
mako_cli_mtime_utc=2026-12-18T19:30:25Z
remote_bin=mako-spatial-verify/mako-cli
remote_sha256=d7b22f4e3470ef7a88ea4c9239f027ef92c5f1f4fb6dc6c13e3e67b271299dfa
vk_icd_filenames=
bench_output_dir=/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks
bench_ratios=1.5 2 1.3333333 1.25 1.2
bench_sizes=1200p 1080p 1440p 4K
bench_methods=cross12 cross12-smaa mako-fp32 mako-fp16
bench_quality_methods=cross12 cross12-smaa
bench_repeats=3
bench_samples=48
bench_warmup_ms=500
bench_warmup_iters=12
bench_sharpness=0
bench_quality_width=1920
bench_quality_height=1200
bench_quality_sharpness=0.5
bench_scene=crowd
bench_scene_time=0.5
bench_gpu=
bench_prewarm=True
bench_cgvqm_mode=auto
bench_cgvqm_workspace=/home/laurensarendbosscher/dev/cgvqm-eval
bench_cgvqm_python=/home/laurensarendbosscher/dev/cgvqm-eval/.venv/bin/python
bench_cgvqm_scene=
full_cgvqm_requested=False
```

## Quality: production `spatial-quality-regression`

| Ratio | Method | Extent | Result | Mean abs err | Focus err | Severe focus frac | Fine-detail err | Log |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| 1.5 | cross12 | 1280x800 -> 1920x1200 | **PASS** | 0.00435 | 0.01125 | 0.00858 | 0.01169 | `quality/logs/1.5-cross12.log` |
| 1.5 | cross12-smaa | 1280x800 -> 1920x1200 | **PASS** | 0.00443 | 0.01118 | 0.00701 | 0.01161 | `quality/logs/1.5-cross12-smaa.log` |
| 2 | cross12 | 960x600 -> 1920x1200 | **PASS** | 0.00576 | 0.01445 | 0.01093 | 0.01539 | `quality/logs/2-cross12.log` |
| 2 | cross12-smaa | 960x600 -> 1920x1200 | **PASS** | 0.00576 | 0.01426 | 0.01018 | 0.01519 | `quality/logs/2-cross12-smaa.log` |
| 4:3 | cross12 | 1440x900 -> 1920x1200 | **PASS** | 0.00444 | 0.01096 | 0.00901 | 0.01130 | `quality/logs/4-3-cross12.log` |
| 4:3 | cross12-smaa | 1440x900 -> 1920x1200 | **PASS** | 0.00445 | 0.01077 | 0.00748 | 0.01107 | `quality/logs/4-3-cross12-smaa.log` |
| 1.25 | cross12 | 1536x960 -> 1920x1200 | **PASS** | 0.00421 | 0.00855 | 0.00690 | 0.00866 | `quality/logs/1.25-cross12.log` |
| 1.25 | cross12-smaa | 1536x960 -> 1920x1200 | **PASS** | 0.00421 | 0.00844 | 0.00586 | 0.00854 | `quality/logs/1.25-cross12-smaa.log` |
| 1.2 | cross12 | 1600x1000 -> 1920x1200 | **PASS** | 0.00336 | 0.00842 | 0.00592 | 0.00866 | `quality/logs/1.2-cross12.log` |
| 1.2 | cross12-smaa | 1600x1000 -> 1920x1200 | **PASS** | 0.00332 | 0.00820 | 0.00487 | 0.00844 | `quality/logs/1.2-cross12-smaa.log` |

All quality cases PASS.

## Performance: `spatial-profile`

Protocol: interleaved paired repeats (`BENCH_REPEATS=3`), `-s 0`, `-u 12 -W 500 -n 48`; methods cycled in rotated order within each cell and cell order rotated per repeat. Default path is copy-private-output (no direct presentation output), offscreen graph timing only.

- Invocations: 216; failures: 0; GPU: AMD Radeon Graphics (RADV REMBRANDT); transport: copy-private-output

### Ratio medians at primary `1200p` output

| Ratio | Factor | Output | Method | Repeats | Median GPU µs | Min µs | Max µs |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: |
| 1.5 | 1.5 | 1920x1200 | cross12 | 3 | **597.620** | 536.240 | 599.840 |
| 1.5 | 1.5 | 1920x1200 | cross12-smaa | 3 | **933.020** | 920.340 | 936.380 |
| 1.5 | 1.5 | 1920x1200 | mako-fp32 | 3 | **852.440** | 851.620 | 871.280 |
| 1.5 | 1.5 | 1920x1200 | mako-fp16 | 3 | **774.920** | 763.860 | 780.040 |
| 2 | 2 | 1920x1200 | cross12 | 3 | **479.600** | 478.920 | 480.440 |
| 2 | 2 | 1920x1200 | cross12-smaa | 3 | **675.620** | 673.980 | 678.260 |
| 2 | 2 | 1920x1200 | mako-fp32 | 3 | **802.260** | 798.880 | 807.620 |
| 2 | 2 | 1920x1200 | mako-fp16 | 3 | **726.900** | 598.860 | 734.340 |
| 4:3 | 1.3333333 | 1920x1200 | cross12 | 3 | **598.180** | 594.640 | 604.960 |
| 4:3 | 1.3333333 | 1920x1200 | cross12-smaa | 3 | **1060.060** | 1056.760 | 1065.200 |
| 4:3 | 1.3333333 | 1920x1200 | mako-fp32 | 3 | **871.600** | 843.960 | 871.600 |
| 4:3 | 1.3333333 | 1920x1200 | mako-fp16 | 3 | **778.600** | 778.500 | 781.380 |
| 1.25 | 1.25 | 1920x1200 | cross12 | 3 | **591.220** | 588.020 | 594.280 |
| 1.25 | 1.25 | 1920x1200 | cross12-smaa | 3 | **1191.320** | 1191.100 | 1202.260 |
| 1.25 | 1.25 | 1920x1200 | mako-fp32 | 3 | **902.160** | 896.900 | 903.020 |
| 1.25 | 1.25 | 1920x1200 | mako-fp16 | 3 | **803.500** | 796.420 | 803.960 |
| 1.2 | 1.2 | 1920x1200 | cross12 | 3 | **604.800** | 598.460 | 611.000 |
| 1.2 | 1.2 | 1920x1200 | cross12-smaa | 3 | **1182.800** | 1180.880 | 1196.640 |
| 1.2 | 1.2 | 1920x1200 | mako-fp32 | 3 | **884.420** | 878.640 | 910.940 |
| 1.2 | 1.2 | 1920x1200 | mako-fp16 | 3 | **808.960** | 795.040 | 814.260 |

### All exact ratio/resolution medians

| Ratio | Output | Source -> Output | cross12 µs | cross12-smaa µs | mako-fp32 µs | mako-fp16 µs |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 1.5 | 1200p | 1280x800 -> 1920x1200 | 597.620 | 933.020 | 852.440 | 774.920 |
| 1.5 | 1080p | 1280x720 -> 1920x1080 | 515.320 | 820.200 | 785.280 | 674.820 |
| 1.5 | 4K | 2560x1440 -> 3840x2160 | 1998.720 | 3262.220 | 2983.460 | 2578.420 |
| 2 | 1200p | 960x600 -> 1920x1200 | 479.600 | 675.620 | 802.260 | 726.900 |
| 2 | 1080p | 960x540 -> 1920x1080 | 421.160 | 597.680 | 736.520 | 592.000 |
| 2 | 1440p | 1280x720 -> 2560x1440 | 763.160 | 1081.740 | 1232.980 | 1181.720 |
| 2 | 4K | 1920x1080 -> 3840x2160 | 1693.180 | 2391.680 | 2788.540 | 2415.660 |
| 4:3 | 1200p | 1440x900 -> 1920x1200 | 598.180 | 1060.060 | 871.600 | 778.600 |
| 4:3 | 1080p | 1440x810 -> 1920x1080 | 533.700 | 974.220 | 791.900 | 720.260 |
| 4:3 | 1440p | 1920x1080 -> 2560x1440 | 969.540 | 1678.560 | 1156.700 | 1241.040 |
| 4:3 | 4K | 2880x1620 -> 3840x2160 | 2138.620 | 3778.660 | 2997.000 | 2661.020 |
| 1.25 | 1200p | 1536x960 -> 1920x1200 | 591.220 | 1191.320 | 902.160 | 803.500 |
| 1.25 | 1080p | 1536x864 -> 1920x1080 | 579.940 | 1028.980 | 805.120 | 720.800 |
| 1.25 | 1440p | 2048x1152 -> 2560x1440 | 1000.560 | 1805.920 | 1206.820 | 1206.020 |
| 1.25 | 4K | 3072x1728 -> 3840x2160 | 2200.760 | 4100.600 | 3075.460 | 2708.420 |
| 1.2 | 1200p | 1600x1000 -> 1920x1200 | 604.800 | 1182.800 | 884.420 | 808.960 |
| 1.2 | 1080p | 1600x900 -> 1920x1080 | 595.920 | 1090.000 | 819.220 | 733.720 |
| 1.2 | 4K | 3200x1800 -> 3840x2160 | 2347.820 | 4386.660 | 3098.980 | 2750.380 |

### Paired comparisons at primary `1200p` output

| Ratio | Left | Right | Left µs | Right µs | Left−Right µs | Left/Right |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 1.5 | cross12 | mako-fp32 | 597.620 | 852.440 | -271.440 | 0.6885 [0.6291, 0.7017] |
| 1.5 | cross12 | mako-fp16 | 597.620 | 774.920 | -180.200 | 0.7690 [0.7020, 0.7712] |
| 1.5 | cross12-smaa | cross12 | 933.020 | 597.620 | 338.760 | 1.5668 [1.5554, 1.7163] |
| 1.5 | cross12-smaa | mako-fp32 | 933.020 | 852.440 | 67.900 | 1.0797 [1.0709, 1.0995] |
| 1.5 | cross12-smaa | mako-fp16 | 933.020 | 774.920 | 156.480 | 1.2049 [1.1961, 1.2084] |
| 1.5 | mako-fp32 | mako-fp16 | 852.440 | 774.920 | 88.580 | 1.1160 [1.0990, 1.1170] |
| 2 | cross12 | mako-fp32 | 479.600 | 802.260 | -322.660 | 0.5978 [0.5949, 0.5995] |
| 2 | cross12 | mako-fp16 | 479.600 | 726.900 | -247.300 | 0.6598 [0.6542, 0.7997] |
| 2 | cross12-smaa | cross12 | 675.620 | 479.600 | 196.020 | 1.4087 [1.4028, 1.4162] |
| 2 | cross12-smaa | mako-fp32 | 675.620 | 802.260 | -126.640 | 0.8421 [0.8345, 0.8490] |
| 2 | cross12-smaa | mako-fp16 | 675.620 | 726.900 | -51.280 | 0.9295 [0.9178, 1.1326] |
| 2 | mako-fp32 | mako-fp16 | 802.260 | 726.900 | 75.360 | 1.1037 [1.0998, 1.3340] |
| 4:3 | cross12 | mako-fp32 | 598.180 | 871.600 | -273.420 | 0.6863 [0.6822, 0.7168] |
| 4:3 | cross12 | mako-fp16 | 598.180 | 778.600 | -183.200 | 0.7655 [0.7638, 0.7770] |
| 4:3 | cross12-smaa | cross12 | 1060.060 | 598.180 | 465.420 | 1.7807 [1.7468, 1.7827] |
| 4:3 | cross12-smaa | mako-fp32 | 1060.060 | 871.600 | 193.600 | 1.2221 [1.2162, 1.2521] |
| 4:3 | cross12-smaa | mako-fp16 | 1060.060 | 778.600 | 281.560 | 1.3617 [1.3573, 1.3632] |
| 4:3 | mako-fp32 | mako-fp16 | 871.600 | 778.600 | 90.220 | 1.1155 [1.0839, 1.1196] |
| 1.25 | cross12 | mako-fp32 | 591.220 | 902.160 | -311.800 | 0.6547 [0.6518, 0.6626] |
| 1.25 | cross12 | mako-fp16 | 591.220 | 803.500 | -209.220 | 0.7396 [0.7314, 0.7423] |
| 1.25 | cross12-smaa | cross12 | 1191.320 | 591.220 | 600.100 | 2.0150 [2.0043, 2.0446] |
| 1.25 | cross12-smaa | mako-fp32 | 1191.320 | 902.160 | 294.200 | 1.3280 [1.3193, 1.3326] |
| 1.25 | cross12-smaa | mako-fp16 | 1191.320 | 803.500 | 394.900 | 1.4954 [1.4824, 1.4958] |
| 1.25 | mako-fp32 | mako-fp16 | 902.160 | 803.500 | 98.200 | 1.1221 [1.1162, 1.1338] |
| 1.2 | cross12 | mako-fp32 | 604.800 | 884.420 | -279.620 | 0.6838 [0.6570, 0.6954] |
| 1.2 | cross12 | mako-fp16 | 604.800 | 808.960 | -209.460 | 0.7428 [0.7398, 0.7685] |
| 1.2 | cross12-smaa | cross12 | 1182.800 | 604.800 | 576.080 | 1.9525 [1.9358, 1.9995] |
| 1.2 | cross12-smaa | mako-fp32 | 1182.800 | 884.420 | 296.460 | 1.3352 [1.3136, 1.3462] |
| 1.2 | cross12-smaa | mako-fp16 | 1182.800 | 808.960 | 387.680 | 1.4792 [1.4502, 1.4877] |
| 1.2 | mako-fp32 | mako-fp16 | 884.420 | 808.960 | 83.600 | 1.1052 [1.0862, 1.1261] |

Full tables: `profile/timings.csv` (per invocation), `profile/timing-summary.csv`, `profile/paired.csv`, `profile/paired-summary.csv`, `profile/ratio-summary.csv`.

Ratio/resolution pairs skipped because they are not exact ratios:
- skipped 1.5 at 1440p (2560x1440): 2560x1440 not divisible by 3 for exact 1.5 ratio
- skipped 1.2 at 1440p (2560x1440): 2560x1440 not divisible by 6 for exact 1.2 ratio

## CGVQM / report reproducibility

| Check | Status | Detail | Log |
| --- | --- | --- | --- |
| cgvqm-workspace | **PASS** | workspace=/home/laurensarendbosscher/dev/cgvqm-eval; python=/home/laurensarendbosscher/dev/cgvqm-eval/.venv/bin/python |  |
| committed-tables-structure | **PASS** | 14 scenes x 7 variants = 98 complete score rows; 40 screenshot rows; 2 sanity lines |  |
| score.py --validate-only | **PASS** | matches CGVQM.feature_diff | `cgvqm/logs/score-validate-only.log` |
| reference-vs-reference sanity | **PASS** | generated sanity matches results/spatial/cgvqm/sanity.txt | `cgvqm/logs/ref-vs-ref.log` |
| cached scores.csv regeneration | **PASS** | exit=0; 98 rows; max numeric abs diff 0 (tol 0) | `cgvqm/logs/score-cached-regenerate.log` |
| full-14-scene-rescoring | **SKIP** | NOT RUN by default; use --full-cgvqm for the 1-2 hour 14-scene CPU replay |  |
| analyze.py report | **PASS** | analysis.md byte-identical to committed results/spatial/cgvqm/analysis.md | `cgvqm/logs/analyze.log` |
| bounded-scene-rescoring | **SKIP** | NOT RUN; set BENCH_CGVQM_SCENE=<scene> for one forced scene (minutes on CPU) |  |

## What was tested vs not tested

- **Tested on device:** fresh production CLI copy, quality across selected exact ratios/methods, and interleaved paired offscreen GPU profile timings.
- **Performance scope:** offscreen copy-private-output graph invocation only; no game rendering, frame generation, direct presentation path, or display presentation. GPU clock/thermal state is not controlled; battery/power probe in `logs/device-info.log` records the observed state.
- **CGVQM:** `score.py --validate-only`, reference-vs-reference sanity, cached `scores.csv` regeneration, and `analyze.py` report diff were checked. **Full 14-scene rescoring was NOT run** (use `--full-cgvqm`; documented 1–2 hour CPU replay).
- **CGVQM bounded one-scene and screenshot RMSE reruns:** not run unless explicitly requested (`BENCH_CGVQM_SCENE` / `--full-cgvqm`); screenshot reruns also require stream-hook binaries.
- **Ayaneo 2 device verification:** RUN

