# Spatial scaling verification run `20261219T141731Z`

- **Overall: PASS** (exit code 0)
- **Scope: SSH device run on `lbosscher@192.168.1.112`**
- Started: 2026-12-19T14:17:31Z
- Ended: 2026-12-19T14:30:09Z
- Duration: 822.6 s
- Repo commit: `09508a385b986fb95a7bc5a9342fd3011bd84b18`
- MAKO CLI: `/home/laurensarendbosscher/dev/MAKO/engine/build/local/mako-cli/mako-cli`
  - local SHA-256: `7a9f9e9b762985c324b33ec6bd7b331c7fda1dabb812f8ba9004de0b7966d117`
  - MAKO source commit: `36df1dc7e019c2dd19379981013661308a078f0a`
  - remote copied path: `mako-spatial-verify/mako-cli` (fresh copy verified SHA-256 `7a9f9e9b762985c324b33ec6bd7b331c7fda1dabb812f8ba9004de0b7966d117`)

## Environment and logs

- Master run log: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261219T141731Z/run.log`
- Commands and exit codes: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261219T141731Z/logs/commands.log`
- Environment details: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261219T141731Z/environment.txt`
- Device probe: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261219T141731Z/logs/device-info.log`
- Raw quality logs: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261219T141731Z/quality/logs`
- Raw profile logs: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261219T141731Z/profile/logs`
- CGVQM logs: `/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks/20261219T141731Z/cgvqm/logs`

```text
run_id=20261219T141731Z
started_utc=2026-12-19T14:17:31Z
repo=/home/laurensarendbosscher/dev/fsr4-handheld
repo_git_commit=09508a385b986fb95a7bc5a9342fd3011bd84b18
hostname=SVX-LTP-004
uname=uname_result(system='Linux', node='SVX-LTP-004', release='6.18.58.1-microsoft-standard-WSL2', version='#1 SMP PREEMPT_DYNAMIC Tue Oct 27 00:24:11 UTC 2026', machine='x86_64')
python=3.14.8 (main, Oct 14 2026, 01:04:34) [Clang 23.1.3 ]
device_host=lbosscher@192.168.1.112
execution_mode=ssh
mako_cli=/home/laurensarendbosscher/dev/MAKO/engine/build/local/mako-cli/mako-cli
mako_cli_sha256=7a9f9e9b762985c324b33ec6bd7b331c7fda1dabb812f8ba9004de0b7966d117
mako_cli_mtime_utc=2026-12-19T14:17:25Z
remote_bin=mako-spatial-verify/mako-cli
remote_sha256=7a9f9e9b762985c324b33ec6bd7b331c7fda1dabb812f8ba9004de0b7966d117
vk_icd_filenames=
bench_output_dir=/home/laurensarendbosscher/dev/fsr4-handheld/results/spatial/benchmarks
bench_ratios=1.5 2 1.3333333 1.25 1.2
bench_sizes=1200p 1080p 1440p 4K
bench_methods=cross12 cross12-fp16 cross12-smaa cross12-smaa-fp16 cross12-sharp cross12-sharp-fp16 cross12-sharp-smaa cross12-sharp-smaa-fp16 mako-fp32 mako-fp16 mako-s08-fp32 mako-s08-fp16
bench_quality_methods=cross12 cross12-fp16 cross12-smaa cross12-smaa-fp16
bench_repeats=3
bench_samples=48
bench_warmup_ms=500
bench_warmup_iters=12
bench_sharpness=0
bench_sharp_level=0.2
bench_mako_sharp_level=0.8
bench_quality_width=1920
bench_quality_height=1200
bench_quality_sharpness_levels=0 0.2 0.8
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

| Ratio | Method | Sharpness | Extent | Result | Mean abs err | Focus err | Severe focus frac | Fine-detail err | Log |
| --- | --- | ---: | --- | --- | ---: | ---: | ---: | ---: | --- |
| 1.5 | cross12 | 0 | 1280x800 -> 1920x1200 | **PASS** | 0.00435 | 0.01125 | 0.00858 | 0.01169 | `quality/logs/1.5-cross12-s0.log` |
| 1.5 | cross12 | 0.2 | 1280x800 -> 1920x1200 | **PASS** | 0.00390 | 0.01022 | 0.00869 | 0.01067 | `quality/logs/1.5-cross12-s0.2.log` |
| 1.5 | cross12 | 0.8 | 1280x800 -> 1920x1200 | **PASS** | 0.00386 | 0.01040 | 0.00886 | 0.01090 | `quality/logs/1.5-cross12-s0.8.log` |
| 1.5 | cross12-fp16 | 0 | 1280x800 -> 1920x1200 | **PASS** | 0.00436 | 0.01126 | 0.00858 | 0.01170 | `quality/logs/1.5-cross12-fp16-s0.log` |
| 1.5 | cross12-fp16 | 0.2 | 1280x800 -> 1920x1200 | **PASS** | 0.00391 | 0.01022 | 0.00869 | 0.01067 | `quality/logs/1.5-cross12-fp16-s0.2.log` |
| 1.5 | cross12-fp16 | 0.8 | 1280x800 -> 1920x1200 | **PASS** | 0.00387 | 0.01040 | 0.00886 | 0.01089 | `quality/logs/1.5-cross12-fp16-s0.8.log` |
| 1.5 | cross12-smaa | 0 | 1280x800 -> 1920x1200 | **PASS** | 0.00443 | 0.01118 | 0.00701 | 0.01161 | `quality/logs/1.5-cross12-smaa-s0.log` |
| 1.5 | cross12-smaa | 0.2 | 1280x800 -> 1920x1200 | **PASS** | 0.00406 | 0.01036 | 0.00716 | 0.01081 | `quality/logs/1.5-cross12-smaa-s0.2.log` |
| 1.5 | cross12-smaa | 0.8 | 1280x800 -> 1920x1200 | **PASS** | 0.00404 | 0.01055 | 0.00749 | 0.01104 | `quality/logs/1.5-cross12-smaa-s0.8.log` |
| 1.5 | cross12-smaa-fp16 | 0 | 1280x800 -> 1920x1200 | **PASS** | 0.00443 | 0.01118 | 0.00701 | 0.01161 | `quality/logs/1.5-cross12-smaa-fp16-s0.log` |
| 1.5 | cross12-smaa-fp16 | 0.2 | 1280x800 -> 1920x1200 | **PASS** | 0.00406 | 0.01036 | 0.00716 | 0.01081 | `quality/logs/1.5-cross12-smaa-fp16-s0.2.log` |
| 1.5 | cross12-smaa-fp16 | 0.8 | 1280x800 -> 1920x1200 | **PASS** | 0.00405 | 0.01055 | 0.00748 | 0.01103 | `quality/logs/1.5-cross12-smaa-fp16-s0.8.log` |
| 2 | cross12 | 0 | 960x600 -> 1920x1200 | **PASS** | 0.00576 | 0.01445 | 0.01093 | 0.01539 | `quality/logs/2-cross12-s0.log` |
| 2 | cross12 | 0.2 | 960x600 -> 1920x1200 | **PASS** | 0.00534 | 0.01346 | 0.01577 | 0.01439 | `quality/logs/2-cross12-s0.2.log` |
| 2 | cross12 | 0.8 | 960x600 -> 1920x1200 | **PASS** | 0.00533 | 0.01368 | 0.01702 | 0.01467 | `quality/logs/2-cross12-s0.8.log` |
| 2 | cross12-fp16 | 0 | 960x600 -> 1920x1200 | **PASS** | 0.00576 | 0.01445 | 0.01093 | 0.01539 | `quality/logs/2-cross12-fp16-s0.log` |
| 2 | cross12-fp16 | 0.2 | 960x600 -> 1920x1200 | **PASS** | 0.00534 | 0.01346 | 0.01577 | 0.01439 | `quality/logs/2-cross12-fp16-s0.2.log` |
| 2 | cross12-fp16 | 0.8 | 960x600 -> 1920x1200 | **PASS** | 0.00533 | 0.01368 | 0.01702 | 0.01467 | `quality/logs/2-cross12-fp16-s0.8.log` |
| 2 | cross12-smaa | 0 | 960x600 -> 1920x1200 | **PASS** | 0.00576 | 0.01426 | 0.01018 | 0.01519 | `quality/logs/2-cross12-smaa-s0.log` |
| 2 | cross12-smaa | 0.2 | 960x600 -> 1920x1200 | **PASS** | 0.00546 | 0.01357 | 0.01140 | 0.01451 | `quality/logs/2-cross12-smaa-s0.2.log` |
| 2 | cross12-smaa | 0.8 | 960x600 -> 1920x1200 | **PASS** | 0.00546 | 0.01373 | 0.01253 | 0.01470 | `quality/logs/2-cross12-smaa-s0.8.log` |
| 2 | cross12-smaa-fp16 | 0 | 960x600 -> 1920x1200 | **PASS** | 0.00576 | 0.01426 | 0.01018 | 0.01519 | `quality/logs/2-cross12-smaa-fp16-s0.log` |
| 2 | cross12-smaa-fp16 | 0.2 | 960x600 -> 1920x1200 | **PASS** | 0.00546 | 0.01357 | 0.01140 | 0.01451 | `quality/logs/2-cross12-smaa-fp16-s0.2.log` |
| 2 | cross12-smaa-fp16 | 0.8 | 960x600 -> 1920x1200 | **PASS** | 0.00546 | 0.01373 | 0.01253 | 0.01470 | `quality/logs/2-cross12-smaa-fp16-s0.8.log` |
| 4:3 | cross12 | 0 | 1440x900 -> 1920x1200 | **PASS** | 0.00444 | 0.01096 | 0.00901 | 0.01130 | `quality/logs/4-3-cross12-s0.log` |
| 4:3 | cross12 | 0.2 | 1440x900 -> 1920x1200 | **PASS** | 0.00395 | 0.00992 | 0.00918 | 0.01028 | `quality/logs/4-3-cross12-s0.2.log` |
| 4:3 | cross12 | 0.8 | 1440x900 -> 1920x1200 | **PASS** | 0.00414 | 0.01048 | 0.00992 | 0.01088 | `quality/logs/4-3-cross12-s0.8.log` |
| 4:3 | cross12-fp16 | 0 | 1440x900 -> 1920x1200 | **PASS** | 0.00444 | 0.01096 | 0.00901 | 0.01130 | `quality/logs/4-3-cross12-fp16-s0.log` |
| 4:3 | cross12-fp16 | 0.2 | 1440x900 -> 1920x1200 | **PASS** | 0.00395 | 0.00992 | 0.00918 | 0.01028 | `quality/logs/4-3-cross12-fp16-s0.2.log` |
| 4:3 | cross12-fp16 | 0.8 | 1440x900 -> 1920x1200 | **PASS** | 0.00414 | 0.01048 | 0.00992 | 0.01088 | `quality/logs/4-3-cross12-fp16-s0.8.log` |
| 4:3 | cross12-smaa | 0 | 1440x900 -> 1920x1200 | **PASS** | 0.00445 | 0.01077 | 0.00748 | 0.01107 | `quality/logs/4-3-cross12-smaa-s0.log` |
| 4:3 | cross12-smaa | 0.2 | 1440x900 -> 1920x1200 | **PASS** | 0.00405 | 0.00998 | 0.00768 | 0.01031 | `quality/logs/4-3-cross12-smaa-s0.2.log` |
| 4:3 | cross12-smaa | 0.8 | 1440x900 -> 1920x1200 | **PASS** | 0.00419 | 0.01049 | 0.00839 | 0.01086 | `quality/logs/4-3-cross12-smaa-s0.8.log` |
| 4:3 | cross12-smaa-fp16 | 0 | 1440x900 -> 1920x1200 | **PASS** | 0.00445 | 0.01077 | 0.00748 | 0.01107 | `quality/logs/4-3-cross12-smaa-fp16-s0.log` |
| 4:3 | cross12-smaa-fp16 | 0.2 | 1440x900 -> 1920x1200 | **PASS** | 0.00405 | 0.00998 | 0.00768 | 0.01031 | `quality/logs/4-3-cross12-smaa-fp16-s0.2.log` |
| 4:3 | cross12-smaa-fp16 | 0.8 | 1440x900 -> 1920x1200 | **PASS** | 0.00419 | 0.01049 | 0.00839 | 0.01086 | `quality/logs/4-3-cross12-smaa-fp16-s0.8.log` |
| 1.25 | cross12 | 0 | 1536x960 -> 1920x1200 | **PASS** | 0.00421 | 0.00855 | 0.00690 | 0.00866 | `quality/logs/1.25-cross12-s0.log` |
| 1.25 | cross12 | 0.2 | 1536x960 -> 1920x1200 | **PASS** | 0.00377 | 0.00756 | 0.00758 | 0.00764 | `quality/logs/1.25-cross12-s0.2.log` |
| 1.25 | cross12 | 0.8 | 1536x960 -> 1920x1200 | **PASS** | 0.00406 | 0.00843 | 0.00888 | 0.00850 | `quality/logs/1.25-cross12-s0.8.log` |
| 1.25 | cross12-fp16 | 0 | 1536x960 -> 1920x1200 | **PASS** | 0.00421 | 0.00855 | 0.00690 | 0.00866 | `quality/logs/1.25-cross12-fp16-s0.log` |
| 1.25 | cross12-fp16 | 0.2 | 1536x960 -> 1920x1200 | **PASS** | 0.00377 | 0.00756 | 0.00758 | 0.00764 | `quality/logs/1.25-cross12-fp16-s0.2.log` |
| 1.25 | cross12-fp16 | 0.8 | 1536x960 -> 1920x1200 | **PASS** | 0.00406 | 0.00843 | 0.00888 | 0.00850 | `quality/logs/1.25-cross12-fp16-s0.8.log` |
| 1.25 | cross12-smaa | 0 | 1536x960 -> 1920x1200 | **PASS** | 0.00421 | 0.00844 | 0.00586 | 0.00854 | `quality/logs/1.25-cross12-smaa-s0.log` |
| 1.25 | cross12-smaa | 0.2 | 1536x960 -> 1920x1200 | **PASS** | 0.00384 | 0.00767 | 0.00631 | 0.00776 | `quality/logs/1.25-cross12-smaa-s0.2.log` |
| 1.25 | cross12-smaa | 0.8 | 1536x960 -> 1920x1200 | **PASS** | 0.00405 | 0.00837 | 0.00691 | 0.00845 | `quality/logs/1.25-cross12-smaa-s0.8.log` |
| 1.25 | cross12-smaa-fp16 | 0 | 1536x960 -> 1920x1200 | **PASS** | 0.00421 | 0.00844 | 0.00586 | 0.00854 | `quality/logs/1.25-cross12-smaa-fp16-s0.log` |
| 1.25 | cross12-smaa-fp16 | 0.2 | 1536x960 -> 1920x1200 | **PASS** | 0.00384 | 0.00767 | 0.00631 | 0.00776 | `quality/logs/1.25-cross12-smaa-fp16-s0.2.log` |
| 1.25 | cross12-smaa-fp16 | 0.8 | 1536x960 -> 1920x1200 | **PASS** | 0.00405 | 0.00837 | 0.00691 | 0.00845 | `quality/logs/1.25-cross12-smaa-fp16-s0.8.log` |
| 1.2 | cross12 | 0 | 1600x1000 -> 1920x1200 | **PASS** | 0.00336 | 0.00842 | 0.00592 | 0.00866 | `quality/logs/1.2-cross12-s0.log` |
| 1.2 | cross12 | 0.2 | 1600x1000 -> 1920x1200 | **PASS** | 0.00296 | 0.00743 | 0.00621 | 0.00769 | `quality/logs/1.2-cross12-s0.2.log` |
| 1.2 | cross12 | 0.8 | 1600x1000 -> 1920x1200 | **PASS** | 0.00335 | 0.00810 | 0.00676 | 0.00844 | `quality/logs/1.2-cross12-s0.8.log` |
| 1.2 | cross12-fp16 | 0 | 1600x1000 -> 1920x1200 | **PASS** | 0.00336 | 0.00842 | 0.00592 | 0.00866 | `quality/logs/1.2-cross12-fp16-s0.log` |
| 1.2 | cross12-fp16 | 0.2 | 1600x1000 -> 1920x1200 | **PASS** | 0.00296 | 0.00743 | 0.00621 | 0.00769 | `quality/logs/1.2-cross12-fp16-s0.2.log` |
| 1.2 | cross12-fp16 | 0.8 | 1600x1000 -> 1920x1200 | **PASS** | 0.00335 | 0.00810 | 0.00676 | 0.00844 | `quality/logs/1.2-cross12-fp16-s0.8.log` |
| 1.2 | cross12-smaa | 0 | 1600x1000 -> 1920x1200 | **PASS** | 0.00332 | 0.00820 | 0.00487 | 0.00844 | `quality/logs/1.2-cross12-smaa-s0.log` |
| 1.2 | cross12-smaa | 0.2 | 1600x1000 -> 1920x1200 | **PASS** | 0.00301 | 0.00745 | 0.00499 | 0.00770 | `quality/logs/1.2-cross12-smaa-s0.2.log` |
| 1.2 | cross12-smaa | 0.8 | 1600x1000 -> 1920x1200 | **PASS** | 0.00330 | 0.00798 | 0.00524 | 0.00830 | `quality/logs/1.2-cross12-smaa-s0.8.log` |
| 1.2 | cross12-smaa-fp16 | 0 | 1600x1000 -> 1920x1200 | **PASS** | 0.00332 | 0.00820 | 0.00487 | 0.00844 | `quality/logs/1.2-cross12-smaa-fp16-s0.log` |
| 1.2 | cross12-smaa-fp16 | 0.2 | 1600x1000 -> 1920x1200 | **PASS** | 0.00301 | 0.00745 | 0.00499 | 0.00770 | `quality/logs/1.2-cross12-smaa-fp16-s0.2.log` |
| 1.2 | cross12-smaa-fp16 | 0.8 | 1600x1000 -> 1920x1200 | **PASS** | 0.00330 | 0.00798 | 0.00524 | 0.00830 | `quality/logs/1.2-cross12-smaa-fp16-s0.8.log` |

All quality cases PASS.

## Performance: `spatial-profile`

Protocol: interleaved paired repeats (`BENCH_REPEATS=3`), base sharpness `0`, Cross12 sharpened methods `0.2`, MAKO default-sharpness methods `0.8`, `-u 12 -W 500 -n 48`; methods cycled in rotated order within each cell and cell order rotated per repeat. Default path is copy-private-output (no direct presentation output), offscreen graph timing only.

- Invocations: 648; failures: 0; GPU: AMD Radeon Graphics (RADV REMBRANDT); transport: copy-private-output

### Ratio medians at primary `1200p` output

| Ratio | Factor | Output | Method | Sharpness | Repeats | Median GPU µs | Min µs | Max µs |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1.5 | 1.5 | 1920x1200 | cross12 | 0 | 3 | **649.600** | 598.660 | 676.300 |
| 1.5 | 1.5 | 1920x1200 | cross12-fp16 | 0 | 3 | **599.020** | 586.760 | 626.280 |
| 1.5 | 1.5 | 1920x1200 | cross12-smaa | 0 | 3 | **1038.680** | 985.400 | 1049.840 |
| 1.5 | 1.5 | 1920x1200 | cross12-smaa-fp16 | 0 | 3 | **978.060** | 952.800 | 989.440 |
| 1.5 | 1.5 | 1920x1200 | cross12-sharp | 0.2 | 3 | **786.360** | 730.280 | 801.680 |
| 1.5 | 1.5 | 1920x1200 | cross12-sharp-fp16 | 0.2 | 3 | **725.700** | 603.600 | 726.540 |
| 1.5 | 1.5 | 1920x1200 | cross12-sharp-smaa | 0.2 | 3 | **1162.700** | 1054.960 | 1175.780 |
| 1.5 | 1.5 | 1920x1200 | cross12-sharp-smaa-fp16 | 0.2 | 3 | **1063.800** | 1034.520 | 1115.420 |
| 1.5 | 1.5 | 1920x1200 | mako-fp32 | 0 | 3 | **1003.620** | 965.660 | 1021.280 |
| 1.5 | 1.5 | 1920x1200 | mako-fp16 | 0 | 3 | **913.080** | 906.180 | 918.020 |
| 1.5 | 1.5 | 1920x1200 | mako-s08-fp32 | 0.8 | 3 | **1007.380** | 986.720 | 1016.660 |
| 1.5 | 1.5 | 1920x1200 | mako-s08-fp16 | 0.8 | 3 | **909.780** | 873.560 | 930.020 |
| 2 | 2 | 1920x1200 | cross12 | 0 | 3 | **539.820** | 509.920 | 543.240 |
| 2 | 2 | 1920x1200 | cross12-fp16 | 0 | 3 | **539.020** | 510.900 | 541.460 |
| 2 | 2 | 1920x1200 | cross12-smaa | 0 | 3 | **756.120** | 704.900 | 760.740 |
| 2 | 2 | 1920x1200 | cross12-smaa-fp16 | 0 | 3 | **749.120** | 719.980 | 758.880 |
| 2 | 2 | 1920x1200 | cross12-sharp | 0.2 | 3 | **577.040** | 539.080 | 585.040 |
| 2 | 2 | 1920x1200 | cross12-sharp-fp16 | 0.2 | 3 | **580.360** | 550.380 | 595.800 |
| 2 | 2 | 1920x1200 | cross12-sharp-smaa | 0.2 | 3 | **784.300** | 739.240 | 798.860 |
| 2 | 2 | 1920x1200 | cross12-sharp-smaa-fp16 | 0.2 | 3 | **789.960** | 741.340 | 791.060 |
| 2 | 2 | 1920x1200 | mako-fp32 | 0 | 3 | **948.940** | 919.840 | 956.760 |
| 2 | 2 | 1920x1200 | mako-fp16 | 0 | 3 | **851.420** | 809.420 | 851.700 |
| 2 | 2 | 1920x1200 | mako-s08-fp32 | 0.8 | 3 | **956.300** | 898.560 | 983.480 |
| 2 | 2 | 1920x1200 | mako-s08-fp16 | 0.8 | 3 | **849.060** | 814.880 | 860.020 |
| 4:3 | 1.3333333 | 1920x1200 | cross12 | 0 | 3 | **682.180** | 651.740 | 682.240 |
| 4:3 | 1.3333333 | 1920x1200 | cross12-fp16 | 0 | 3 | **682.720** | 616.240 | 683.180 |
| 4:3 | 1.3333333 | 1920x1200 | cross12-smaa | 0 | 3 | **1191.900** | 1174.440 | 1194.280 |
| 4:3 | 1.3333333 | 1920x1200 | cross12-smaa-fp16 | 0 | 3 | **1187.400** | 1119.320 | 1194.680 |
| 4:3 | 1.3333333 | 1920x1200 | cross12-sharp | 0.2 | 3 | **767.040** | 725.960 | 772.820 |
| 4:3 | 1.3333333 | 1920x1200 | cross12-sharp-fp16 | 0.2 | 3 | **757.980** | 698.100 | 774.240 |
| 4:3 | 1.3333333 | 1920x1200 | cross12-sharp-smaa | 0.2 | 3 | **1182.380** | 1172.860 | 1188.540 |
| 4:3 | 1.3333333 | 1920x1200 | cross12-sharp-smaa-fp16 | 0.2 | 3 | **1210.960** | 1192.600 | 1225.780 |
| 4:3 | 1.3333333 | 1920x1200 | mako-fp32 | 0 | 3 | **999.200** | 978.240 | 1006.500 |
| 4:3 | 1.3333333 | 1920x1200 | mako-fp16 | 0 | 3 | **911.040** | 902.660 | 911.880 |
| 4:3 | 1.3333333 | 1920x1200 | mako-s08-fp32 | 0.8 | 3 | **1000.020** | 973.900 | 1014.100 |
| 4:3 | 1.3333333 | 1920x1200 | mako-s08-fp16 | 0.8 | 3 | **897.660** | 885.960 | 910.100 |
| 1.25 | 1.25 | 1920x1200 | cross12 | 0 | 3 | **687.660** | 650.180 | 716.560 |
| 1.25 | 1.25 | 1920x1200 | cross12-fp16 | 0 | 3 | **695.340** | 686.880 | 719.760 |
| 1.25 | 1.25 | 1920x1200 | cross12-smaa | 0 | 3 | **1188.180** | 1179.460 | 1197.480 |
| 1.25 | 1.25 | 1920x1200 | cross12-smaa-fp16 | 0 | 3 | **1181.940** | 1179.420 | 1183.720 |
| 1.25 | 1.25 | 1920x1200 | cross12-sharp | 0.2 | 3 | **789.420** | 760.380 | 799.500 |
| 1.25 | 1.25 | 1920x1200 | cross12-sharp-fp16 | 0.2 | 3 | **793.420** | 770.720 | 833.320 |
| 1.25 | 1.25 | 1920x1200 | cross12-sharp-smaa | 0.2 | 3 | **1183.960** | 1174.820 | 1220.240 |
| 1.25 | 1.25 | 1920x1200 | cross12-sharp-smaa-fp16 | 0.2 | 3 | **1206.820** | 1195.960 | 1256.020 |
| 1.25 | 1.25 | 1920x1200 | mako-fp32 | 0 | 3 | **1048.680** | 1018.400 | 1053.700 |
| 1.25 | 1.25 | 1920x1200 | mako-fp16 | 0 | 3 | **924.840** | 916.940 | 977.660 |
| 1.25 | 1.25 | 1920x1200 | mako-s08-fp32 | 0.8 | 3 | **1057.280** | 1010.240 | 1061.100 |
| 1.25 | 1.25 | 1920x1200 | mako-s08-fp16 | 0.8 | 3 | **929.300** | 897.440 | 938.460 |
| 1.2 | 1.2 | 1920x1200 | cross12 | 0 | 3 | **724.340** | 688.020 | 725.560 |
| 1.2 | 1.2 | 1920x1200 | cross12-fp16 | 0 | 3 | **714.580** | 685.860 | 725.600 |
| 1.2 | 1.2 | 1920x1200 | cross12-smaa | 0 | 3 | **1242.180** | 1191.760 | 1249.820 |
| 1.2 | 1.2 | 1920x1200 | cross12-smaa-fp16 | 0 | 3 | **1241.060** | 1238.920 | 1249.360 |
| 1.2 | 1.2 | 1920x1200 | cross12-sharp | 0.2 | 3 | **797.000** | 772.020 | 802.480 |
| 1.2 | 1.2 | 1920x1200 | cross12-sharp-fp16 | 0.2 | 3 | **791.180** | 764.800 | 801.740 |
| 1.2 | 1.2 | 1920x1200 | cross12-sharp-smaa | 0.2 | 3 | **1282.580** | 1277.040 | 1292.580 |
| 1.2 | 1.2 | 1920x1200 | cross12-sharp-smaa-fp16 | 0.2 | 3 | **1273.340** | 1263.860 | 1282.840 |
| 1.2 | 1.2 | 1920x1200 | mako-fp32 | 0 | 3 | **1053.200** | 1029.700 | 1054.300 |
| 1.2 | 1.2 | 1920x1200 | mako-fp16 | 0 | 3 | **943.380** | 855.000 | 943.740 |
| 1.2 | 1.2 | 1920x1200 | mako-s08-fp32 | 0.8 | 3 | **1060.880** | 1030.320 | 1070.120 |
| 1.2 | 1.2 | 1920x1200 | mako-s08-fp16 | 0.8 | 3 | **930.420** | 918.820 | 954.080 |

### All exact ratio/resolution medians

| Ratio | Output | Source -> Output | cross12 (s=0) µs | cross12-fp16 (s=0) µs | cross12-smaa (s=0) µs | cross12-smaa-fp16 (s=0) µs | cross12-sharp (s=0.2) µs | cross12-sharp-fp16 (s=0.2) µs | cross12-sharp-smaa (s=0.2) µs | cross12-sharp-smaa-fp16 (s=0.2) µs | mako-fp32 (s=0) µs | mako-fp16 (s=0) µs | mako-s08-fp32 (s=0.8) µs | mako-s08-fp16 (s=0.8) µs |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.5 | 1200p | 1280x800 -> 1920x1200 | 649.600 | 599.020 | 1038.680 | 978.060 | 786.360 | 725.700 | 1162.700 | 1063.800 | 1003.620 | 913.080 | 1007.380 | 909.780 |
| 1.5 | 1080p | 1280x720 -> 1920x1080 | 601.020 | 579.800 | 913.080 | 910.280 | 611.760 | 596.200 | 996.500 | 962.740 | 917.400 | 810.960 | 899.540 | 806.440 |
| 1.5 | 4K | 2560x1440 -> 3840x2160 | 2377.460 | 2141.440 | 3570.020 | 3385.060 | 2541.860 | 2376.400 | 3743.560 | 3571.600 | 3515.240 | 2986.620 | 3506.060 | 2992.160 |
| 2 | 1200p | 960x600 -> 1920x1200 | 539.820 | 539.020 | 756.120 | 749.120 | 577.040 | 580.360 | 784.300 | 789.960 | 948.940 | 851.420 | 956.300 | 849.060 |
| 2 | 1080p | 960x540 -> 1920x1080 | 493.360 | 483.380 | 682.660 | 675.660 | 514.760 | 508.600 | 698.380 | 701.280 | 853.240 | 769.840 | 857.120 | 775.520 |
| 2 | 1440p | 1280x720 -> 2560x1440 | 859.520 | 860.200 | 1201.200 | 1189.060 | 897.520 | 900.320 | 1207.140 | 1214.040 | 1500.140 | 1209.500 | 1496.400 | 1174.240 |
| 2 | 4K | 1920x1080 -> 3840x2160 | 1857.640 | 1877.400 | 2601.320 | 2608.380 | 1971.000 | 1972.440 | 2681.880 | 2677.340 | 3294.620 | 2862.800 | 3289.400 | 2853.820 |
| 4:3 | 1200p | 1440x900 -> 1920x1200 | 682.180 | 682.720 | 1191.900 | 1187.400 | 767.040 | 757.980 | 1182.380 | 1210.960 | 999.200 | 911.040 | 1000.020 | 897.660 |
| 4:3 | 1080p | 1440x810 -> 1920x1080 | 604.020 | 610.500 | 1014.780 | 1027.480 | 694.840 | 700.800 | 1107.820 | 1091.040 | 916.080 | 813.000 | 913.200 | 822.000 |
| 4:3 | 1440p | 1920x1080 -> 2560x1440 | 1095.120 | 1090.620 | 1818.900 | 1813.200 | 1205.920 | 1211.660 | 1910.340 | 1898.300 | 1583.980 | 1184.600 | 1572.920 | 1181.600 |
| 4:3 | 4K | 2880x1620 -> 3840x2160 | 2396.300 | 2395.220 | 3930.120 | 3937.100 | 2558.000 | 2575.620 | 4129.700 | 4150.260 | 3572.180 | 3040.040 | 3542.460 | 3034.920 |
| 1.25 | 1200p | 1536x960 -> 1920x1200 | 687.660 | 695.340 | 1188.180 | 1181.940 | 789.420 | 793.420 | 1183.960 | 1206.820 | 1048.680 | 924.840 | 1057.280 | 929.300 |
| 1.25 | 1080p | 1536x864 -> 1920x1080 | 597.220 | 604.260 | 1111.680 | 1135.960 | 724.540 | 701.860 | 1191.400 | 1203.120 | 935.020 | 845.800 | 951.940 | 842.720 |
| 1.25 | 1440p | 2048x1152 -> 2560x1440 | 1138.820 | 1123.780 | 1910.640 | 1917.560 | 1211.560 | 1231.060 | 2013.940 | 2025.220 | 1627.120 | 1406.100 | 1651.880 | 1385.540 |
| 1.25 | 4K | 3072x1728 -> 3840x2160 | 2398.020 | 2390.900 | 4231.060 | 4230.160 | 2604.780 | 2618.260 | 4431.360 | 4433.980 | 3605.180 | 3162.100 | 3586.880 | 3120.420 |
| 1.2 | 1200p | 1600x1000 -> 1920x1200 | 724.340 | 714.580 | 1242.180 | 1241.060 | 797.000 | 791.180 | 1282.580 | 1273.340 | 1053.200 | 943.380 | 1060.880 | 930.420 |
| 1.2 | 1080p | 1600x900 -> 1920x1080 | 595.040 | 588.280 | 1197.540 | 1193.820 | 716.300 | 692.500 | 1179.460 | 1192.220 | 942.220 | 853.420 | 944.040 | 853.160 |
| 1.2 | 4K | 3200x1800 -> 3840x2160 | 2403.780 | 2410.000 | 4446.160 | 4481.480 | 2662.060 | 2643.020 | 4697.220 | 4654.460 | 3592.940 | 3227.300 | 3582.080 | 3180.080 |

### Paired comparisons at primary `1200p` output

| Ratio | Left | Right | Left µs | Right µs | Left−Right µs | Left/Right |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 1.5 | cross12 | mako-fp32 | 649.600 | 1003.620 | -367.000 | 0.6361 [0.6199, 0.6739] |
| 1.5 | cross12 | mako-fp16 | 649.600 | 913.080 | -263.480 | 0.7114 [0.6521, 0.7463] |
| 1.5 | cross12-fp16 | mako-fp32 | 599.020 | 1003.620 | -377.340 | 0.6203 [0.5745, 0.6240] |
| 1.5 | cross12-fp16 | mako-fp16 | 599.020 | 913.080 | -319.000 | 0.6525 [0.6426, 0.6911] |
| 1.5 | cross12-smaa | cross12 | 1038.680 | 649.600 | 386.740 | 1.5990 [1.5523, 1.6460] |
| 1.5 | cross12-smaa | mako-fp32 | 1038.680 | 1003.620 | 19.740 | 1.0204 [1.0170, 1.0461] |
| 1.5 | cross12-smaa | mako-fp16 | 1038.680 | 913.080 | 125.600 | 1.1376 [1.0734, 1.1585] |
| 1.5 | cross12-smaa-fp16 | cross12-fp16 | 978.060 | 599.020 | 363.160 | 1.5906 [1.5799, 1.6669] |
| 1.5 | cross12-smaa-fp16 | mako-fp32 | 978.060 | 1003.620 | -14.180 | 0.9859 [0.9577, 0.9867] |
| 1.5 | cross12-smaa-fp16 | mako-fp16 | 978.060 | 913.080 | 64.980 | 1.0712 [1.0379, 1.0919] |
| 1.5 | cross12-sharp | cross12 | 786.360 | 649.600 | 131.620 | 1.2105 [1.1854, 1.2199] |
| 1.5 | cross12-sharp | mako-s08-fp16 | 786.360 | 909.780 | -143.280 | 0.8455 [0.8360, 0.8812] |
| 1.5 | cross12-sharp-fp16 | cross12-fp16 | 725.700 | 599.020 | 100.260 | 1.1601 [1.0076, 1.2368] |
| 1.5 | cross12-sharp-fp16 | mako-s08-fp16 | 725.700 | 909.780 | -204.320 | 0.7803 [0.6910, 0.7986] |
| 1.5 | cross12-sharp-smaa | cross12-smaa | 1162.700 | 1038.680 | 124.020 | 1.1194 [1.0706, 1.1200] |
| 1.5 | cross12-sharp-smaa-fp16 | cross12-smaa-fp16 | 1063.800 | 978.060 | 85.740 | 1.0877 [1.0858, 1.1273] |
| 1.5 | mako-fp32 | mako-fp16 | 1003.620 | 913.080 | 97.440 | 1.1075 [1.0519, 1.1185] |
| 1.5 | mako-s08-fp32 | mako-fp32 | 1007.380 | 1003.620 | 13.040 | 1.0130 [0.9864, 1.0218] |
| 1.5 | mako-s08-fp16 | mako-fp16 | 909.780 | 913.080 | 3.600 | 1.0040 [0.9516, 1.0186] |
| 2 | cross12 | mako-fp32 | 539.820 | 948.940 | -409.920 | 0.5642 [0.5544, 0.5725] |
| 2 | cross12 | mako-fp16 | 539.820 | 851.420 | -308.180 | 0.6338 [0.6300, 0.6380] |
| 2 | cross12-fp16 | mako-fp32 | 539.020 | 948.940 | -408.940 | 0.5634 [0.5554, 0.5706] |
| 2 | cross12-fp16 | mako-fp16 | 539.020 | 851.420 | -309.960 | 0.6329 [0.6312, 0.6359] |
| 2 | cross12-smaa | cross12 | 756.120 | 539.820 | 216.300 | 1.4004 [1.3824, 1.4007] |
| 2 | cross12-smaa | mako-fp32 | 756.120 | 948.940 | -200.640 | 0.7903 [0.7663, 0.8017] |
| 2 | cross12-smaa | mako-fp16 | 756.120 | 851.420 | -95.580 | 0.8878 [0.8709, 0.8935] |
| 2 | cross12-smaa-fp16 | cross12-fp16 | 749.120 | 539.020 | 209.080 | 1.4079 [1.3835, 1.4092] |
| 2 | cross12-smaa-fp16 | mako-fp32 | 749.120 | 948.940 | -199.820 | 0.7894 [0.7827, 0.7932] |
| 2 | cross12-smaa-fp16 | mako-fp16 | 749.120 | 851.420 | -92.820 | 0.8895 [0.8798, 0.8910] |
| 2 | cross12-sharp | cross12 | 577.040 | 539.820 | 33.800 | 1.0622 [1.0572, 1.0838] |
| 2 | cross12-sharp | mako-s08-fp16 | 577.040 | 849.060 | -274.980 | 0.6796 [0.6615, 0.6803] |
| 2 | cross12-sharp-fp16 | cross12-fp16 | 580.360 | 539.020 | 41.340 | 1.0773 [1.0767, 1.1004] |
| 2 | cross12-sharp-fp16 | mako-s08-fp16 | 580.360 | 849.060 | -264.500 | 0.6754 [0.6748, 0.7017] |
| 2 | cross12-sharp-smaa | cross12-smaa | 784.300 | 756.120 | 34.340 | 1.0487 [1.0310, 1.0565] |
| 2 | cross12-sharp-smaa-fp16 | cross12-smaa-fp16 | 789.960 | 749.120 | 31.080 | 1.0410 [1.0297, 1.0560] |
| 2 | mako-fp32 | mako-fp16 | 948.940 | 851.420 | 105.060 | 1.1234 [1.1145, 1.1364] |
| 2 | mako-s08-fp32 | mako-fp32 | 956.300 | 948.940 | -0.460 | 0.9995 [0.9769, 1.0364] |
| 2 | mako-s08-fp16 | mako-fp16 | 849.060 | 851.420 | 5.460 | 1.0067 [0.9972, 1.0098] |
| 4:3 | cross12 | mako-fp32 | 682.180 | 999.200 | -324.320 | 0.6778 [0.6662, 0.6828] |
| 4:3 | cross12 | mako-fp16 | 682.180 | 911.040 | -229.640 | 0.7482 [0.7220, 0.7488] |
| 4:3 | cross12-fp16 | mako-fp32 | 682.720 | 999.200 | -323.780 | 0.6783 [0.6299, 0.6837] |
| 4:3 | cross12-fp16 | mako-fp16 | 682.720 | 911.040 | -228.700 | 0.7492 [0.6827, 0.7494] |
| 4:3 | cross12-smaa | cross12 | 1191.900 | 682.180 | 512.100 | 1.7507 [1.7470, 1.8020] |
| 4:3 | cross12-smaa | mako-fp32 | 1191.900 | 999.200 | 192.700 | 1.1929 [1.1866, 1.2006] |
| 4:3 | cross12-smaa | mako-fp16 | 1191.900 | 911.040 | 280.020 | 1.3071 [1.3011, 1.3109] |
| 4:3 | cross12-smaa-fp16 | cross12-fp16 | 1187.400 | 682.720 | 504.220 | 1.7499 [1.7380, 1.8164] |
| 4:3 | cross12-smaa-fp16 | mako-fp32 | 1187.400 | 999.200 | 188.180 | 1.1870 [1.1442, 1.1884] |
| 4:3 | cross12-smaa-fp16 | mako-fp16 | 1187.400 | 911.040 | 275.520 | 1.3021 [1.2400, 1.3113] |
| 4:3 | cross12-sharp | cross12 | 767.040 | 682.180 | 84.800 | 1.1243 [1.1139, 1.1329] |
| 4:3 | cross12-sharp | mako-s08-fp16 | 767.040 | 897.660 | -137.280 | 0.8492 [0.8194, 0.8545] |
| 4:3 | cross12-sharp-fp16 | cross12-fp16 | 757.980 | 682.720 | 81.860 | 1.1328 [1.1095, 1.1341] |
| 4:3 | cross12-sharp-fp16 | mako-s08-fp16 | 757.980 | 897.660 | -139.680 | 0.8444 [0.7880, 0.8507] |
| 4:3 | cross12-sharp-smaa | cross12-smaa | 1182.380 | 1191.900 | -5.740 | 0.9952 [0.9920, 0.9987] |
| 4:3 | cross12-sharp-smaa-fp16 | cross12-smaa-fp16 | 1210.960 | 1187.400 | 16.280 | 1.0136 [1.0044, 1.0951] |
| 4:3 | mako-fp32 | mako-fp16 | 999.200 | 911.040 | 87.320 | 1.0958 [1.0837, 1.1048] |
| 4:3 | mako-s08-fp32 | mako-fp32 | 1000.020 | 999.200 | 0.820 | 1.0008 [0.9956, 1.0076] |
| 4:3 | mako-s08-fp16 | mako-fp16 | 897.660 | 911.040 | -14.220 | 0.9844 [0.9815, 0.9990] |
| 1.25 | cross12 | mako-fp32 | 687.660 | 1048.680 | -361.020 | 0.6557 [0.6384, 0.6800] |
| 1.25 | cross12 | mako-fp16 | 687.660 | 924.840 | -261.100 | 0.7329 [0.7091, 0.7435] |
| 1.25 | cross12-fp16 | mako-fp32 | 695.340 | 1048.680 | -331.520 | 0.6745 [0.6599, 0.6863] |
| 1.25 | cross12-fp16 | mako-fp16 | 695.340 | 924.840 | -230.060 | 0.7491 [0.7112, 0.7783] |
| 1.25 | cross12-smaa | cross12 | 1188.180 | 687.660 | 491.800 | 1.7152 [1.6582, 1.8418] |
| 1.25 | cross12-smaa | mako-fp32 | 1188.180 | 1048.680 | 134.480 | 1.1276 [1.1247, 1.1758] |
| 1.25 | cross12-smaa | mako-fp16 | 1188.180 | 924.840 | 254.620 | 1.2753 [1.2153, 1.3060] |
| 1.25 | cross12-smaa-fp16 | cross12-fp16 | 1181.940 | 695.340 | 486.600 | 1.6998 [1.6446, 1.7171] |
| 1.25 | cross12-smaa-fp16 | mako-fp32 | 1181.940 | 1048.680 | 135.040 | 1.1288 [1.1217, 1.1581] |
| 1.25 | cross12-smaa-fp16 | mako-fp16 | 1181.940 | 924.840 | 258.880 | 1.2799 [1.2089, 1.2863] |
| 1.25 | cross12-sharp | cross12 | 789.420 | 687.660 | 110.200 | 1.1626 [1.1017, 1.1695] |
| 1.25 | cross12-sharp | mako-s08-fp16 | 789.420 | 929.300 | -138.960 | 0.8495 [0.8473, 0.8519] |
| 1.25 | cross12-sharp-fp16 | cross12-fp16 | 793.420 | 695.340 | 98.080 | 1.1411 [1.1221, 1.1578] |
| 1.25 | cross12-sharp-fp16 | mako-s08-fp16 | 793.420 | 929.300 | -126.720 | 0.8588 [0.8538, 0.8880] |
| 1.25 | cross12-sharp-smaa | cross12-smaa | 1183.960 | 1188.180 | 4.500 | 1.0038 [0.9811, 1.0270] |
| 1.25 | cross12-sharp-smaa-fp16 | cross12-smaa-fp16 | 1206.820 | 1181.940 | 23.100 | 1.0195 [1.0140, 1.0627] |
| 1.25 | mako-fp32 | mako-fp16 | 1048.680 | 924.840 | 101.460 | 1.1107 [1.0778, 1.1339] |
| 1.25 | mako-s08-fp32 | mako-fp32 | 1057.280 | 1048.680 | 7.400 | 1.0070 [0.9920, 1.0082] |
| 1.25 | mako-s08-fp16 | mako-fp16 | 929.300 | 924.840 | -19.500 | 0.9787 [0.9505, 1.0147] |
| 1.2 | cross12 | mako-fp32 | 724.340 | 1053.200 | -329.960 | 0.6870 [0.6682, 0.6889] |
| 1.2 | cross12 | mako-fp16 | 724.340 | 943.380 | -218.180 | 0.7688 [0.7678, 0.8047] |
| 1.2 | cross12-fp16 | mako-fp32 | 714.580 | 1053.200 | -338.620 | 0.6785 [0.6661, 0.6882] |
| 1.2 | cross12-fp16 | mako-fp16 | 714.580 | 943.380 | -217.780 | 0.7691 [0.7572, 0.8022] |
| 1.2 | cross12-smaa | cross12 | 1242.180 | 724.340 | 516.620 | 1.7255 [1.7120, 1.7322] |
| 1.2 | cross12-smaa | mako-fp32 | 1242.180 | 1053.200 | 188.980 | 1.1794 [1.1574, 1.1855] |
| 1.2 | cross12-smaa | mako-fp16 | 1242.180 | 943.380 | 306.440 | 1.3248 [1.3162, 1.3939] |
| 1.2 | cross12-smaa-fp16 | cross12-fp16 | 1241.060 | 714.580 | 524.340 | 1.7338 [1.7104, 1.8216] |
| 1.2 | cross12-smaa-fp16 | mako-fp32 | 1241.060 | 1053.200 | 186.760 | 1.1771 [1.1763, 1.2133] |
| 1.2 | cross12-smaa-fp16 | mako-fp16 | 1241.060 | 943.380 | 297.680 | 1.3155 [1.3128, 1.4612] |
| 1.2 | cross12-sharp | cross12 | 797.000 | 724.340 | 76.920 | 1.1060 [1.1003, 1.1221] |
| 1.2 | cross12-sharp | mako-s08-fp16 | 797.000 | 930.420 | -146.800 | 0.8411 [0.8402, 0.8566] |
| 1.2 | cross12-sharp-fp16 | cross12-fp16 | 791.180 | 714.580 | 78.940 | 1.1151 [1.0904, 1.1220] |
| 1.2 | cross12-sharp-fp16 | mako-s08-fp16 | 791.180 | 930.420 | -152.340 | 0.8403 [0.8324, 0.8503] |
| 1.2 | cross12-sharp-smaa | cross12-smaa | 1282.580 | 1242.180 | 42.760 | 1.0342 [1.0325, 1.0716] |
| 1.2 | cross12-sharp-smaa-fp16 | cross12-smaa-fp16 | 1273.340 | 1241.060 | 34.420 | 1.0278 [1.0116, 1.0337] |
| 1.2 | mako-fp32 | mako-fp16 | 1053.200 | 943.380 | 110.920 | 1.1176 [1.1160, 1.2043] |
| 1.2 | mako-s08-fp32 | mako-fp32 | 1060.880 | 1053.200 | 6.580 | 1.0062 [1.0006, 1.0161] |
| 1.2 | mako-s08-fp16 | mako-fp16 | 930.420 | 943.380 | 10.340 | 1.0110 [0.9863, 1.0746] |

Full tables: `profile/timings.csv` (per invocation), `profile/timing-summary.csv`, `profile/paired.csv`, `profile/paired-summary.csv`, `profile/ratio-summary.csv`.

Ratio/resolution pairs skipped because they are not exact ratios:
- skipped 1.5 at 1440p (2560x1440): 2560x1440 not divisible by 3 for exact 1.5 ratio
- skipped 1.2 at 1440p (2560x1440): 2560x1440 not divisible by 6 for exact 1.2 ratio

## CGVQM / report reproducibility

| Check | Status | Detail | Log |
| --- | --- | --- | --- |
| cgvqm-workspace | **PASS** | workspace=/home/laurensarendbosscher/dev/cgvqm-eval; python=/home/laurensarendbosscher/dev/cgvqm-eval/.venv/bin/python |  |
| committed-tables-structure | **PASS** | 14 scenes x 7 variants = 98 complete score rows; 40 screenshot rows; 2 sanity lines |  |
| committed-sharpness-structure | **PASS** | 14-scene RGB sweep with 11 levels; 4-scene CGVQM sharpness sweep at 0/0.1/0.2/0.4/0.8 |  |
| score.py --validate-only | **PASS** | matches CGVQM.feature_diff | `cgvqm/logs/score-validate-only.log` |
| reference-vs-reference sanity | **PASS** | generated sanity matches results/spatial/cgvqm/sanity.txt | `cgvqm/logs/ref-vs-ref.log` |
| cached scores.csv regeneration | **PASS** | exit=0; 98 rows; max numeric abs diff 0 (tol 0) | `cgvqm/logs/score-cached-regenerate.log` |
| full-14-scene-rescoring | **SKIP** | NOT RUN by default; use --full-cgvqm for the 1-2 hour 14-scene CPU replay |  |
| analyze.py report | **PASS** | analysis.md byte-identical to committed results/spatial/cgvqm/analysis.md | `cgvqm/logs/analyze.log` |
| bounded-scene-rescoring | **SKIP** | NOT RUN; set BENCH_CGVQM_SCENE=<scene> for one forced scene (minutes on CPU) |  |
| sharpness-cgvqm | **SKIP** | NOT RUN; use --sharpness-cgvqm for the ~10-20 minute CPU replay of the exact 1.5x sharpness model |  |

## What was tested vs not tested

- **Tested on device:** fresh production CLI copy, quality across selected exact ratios/methods, and interleaved paired offscreen GPU profile timings.
- **Performance scope:** offscreen copy-private-output graph invocation only; no game rendering, frame generation, direct presentation path, or display presentation. GPU clock/thermal state is not controlled; battery/power probe in `logs/device-info.log` records the observed state.
- **CGVQM:** `score.py --validate-only`, reference-vs-reference sanity, cached `scores.csv` regeneration, and `analyze.py` report diff were checked. **Full 14-scene rescoring was NOT run** (use `--full-cgvqm`; documented 1–2 hour CPU replay).
- **Sharpness CGVQM:** committed sharpness result structure was checked. The exact 1.5x RGB sweep and 4-scene CGVQM replay were NOT run (use `--sharpness-cgvqm`; ~10–20 min CPU).
- **CGVQM bounded one-scene and screenshot RMSE reruns:** not run unless explicitly requested (`BENCH_CGVQM_SCENE` / `--full-cgvqm`); screenshot reruns also require stream-hook binaries.
- **Ayaneo 2 device verification:** RUN

