# Spatial benchmark verification

Single entry point: `research/spatial/benchmarks/run.sh` (runnable from the repo root
with no arguments).

It verifies two things and logs everything under
`results/spatial/benchmarks/<run-id>/`:

1. **Quality** — runs the production `mako-cli spatial-quality-regression` for all
   five exact Cross12 ratios (`1.5`, `2`, `4:3` = `1.3333333`, `1.25`, `1.2`) with
   `cross12` and `cross12-smaa` (defaults) and verifies every case prints `PASS`.
   If the CGVQM workspace is available it also checks `score.py --validate-only`,
   reference-vs-reference sanity against `results/spatial/cgvqm/sanity.txt`,
   cached `scores.csv` regeneration, and `analyze.py` report regeneration against
   `results/spatial/cgvqm/analysis.md`.
2. **Performance** — copies a fresh CLI binary to the Radeon 680M device over SSH,
   then runs an interleaved paired `spatial-profile` protocol with warm-up and
   multiple repeats for `cross12`, `cross12-smaa`, `mako-fp32`, and `mako-fp16`.
   It covers all exact-ratio/applicable combinations of five ratios and
   `1200p` (primary), `1080p`, `1440p`, and `4K`; parses median GPU µs into CSV
   and writes per-ratio medians and paired Cross12-vs-MAKO comparisons.

## Usage

```sh
# Standard verification: Ayaneo 2 over SSH, fresh binary copy, all checks
research/spatial/benchmarks/run.sh

# Full 14-scene CGVQM rescoring replay (documented 1-2 h CPU run)
research/spatial/benchmarks/run.sh --full-cgvqm

# Help
research/spatial/benchmarks/run.sh --help
```

`run.sh` exits nonzero on any CLI error, unexpected fallback, failed quality
case, failed profile invocation, SSH transport failure, or CGVQM failure. Logs
and `summary.md` are written even when a run fails.

## Environment overrides

All overrides are environment variables; no arguments are needed for the default
run.

| Variable | Default | Meaning |
|---|---|---|
| `MAKO_CLI` | `~/dev/MAKO/engine/build/local/mako-cli/mako-cli` | Local fresh CLI binary (copied to device for SSH runs; used directly for local mode) |
| `BENCH_DEVICE_HOST` | `lbosscher@192.168.1.112` | SSH target; set to `local` to run on the current host instead |
| `BENCH_REMOTE_BIN` | `mako-spatial-verify/mako-cli` | Remote path (relative to remote `$HOME`, or absolute) for the fresh binary copy |
| `BENCH_OUTPUT_DIR` | `results/spatial/benchmarks` | Output root; relative paths resolve from repo root |
| `BENCH_RUN_ID` | UTC timestamp `YYYYMMDDTHHMMSSZ` | Run directory name; must not already exist |
| `BENCH_RATIOS` | `1.5 2 1.3333333 1.25 1.2` | Space/comma-separated exact ratios (numbers or `3:2`, `2:1`, `4:3`, `5:4`, `6:5`) |
| `BENCH_SIZES` | `1200p 1080p 1440p 4K` | Output resolutions; aliases `1200p=1920x1200`, `1080p=1920x1080`, `1440p=2560x1440`, `4K=3840x2160`, or explicit `WxH` |
| `BENCH_METHODS` | `cross12 cross12-smaa mako-fp32 mako-fp16` | Profile method specs |
| `BENCH_REPEATS` | `3` | Paired repeats per ratio/resolution cell |
| `BENCH_SAMPLES` | `48` | Timestamp samples per profile invocation (`-n`) |
| `BENCH_WARMUP_MS` | `500` | Warm-up milliseconds per invocation (`-W`) |
| `BENCH_WARMUP_ITERS` | `12` | Warm-up iterations per batch (`-u`) |
| `BENCH_PREWARM` | `1` | Run one discarded pre-warm profile before repeats |
| `BENCH_SHARPNESS` | `0` | Sharpness passed to `spatial-profile` (`-s`) |
| `BENCH_GPU` | unset | Optional `-g` device-name selector (unset lets CLI auto-select AMD) |
| `BENCH_QUALITY_METHODS` | `cross12 cross12-smaa` | Methods for `spatial-quality-regression` |
| `BENCH_QUALITY_WIDTH` / `BENCH_QUALITY_HEIGHT` | `1920` / `1200` | Quality presentation extent (must be exact for every selected ratio) |
| `BENCH_QUALITY_SHARPNESS` | `0.5` | Quality sharpness (`-s`); Cross12 ignores it |
| `BENCH_SCENE` / `BENCH_SCENE_TIME` | `crowd` / `0.5` | Quality scene (`-c`/`-t`) |
| `BENCH_CGVQM` | `auto` | `auto`, `0` (disable), or `1` (require workspace) |
| `BENCH_CGVQM_WORKSPACE` | `$CGVQM_WORKSPACE` or `~/dev/cgvqm-eval` if present | CGVQM evaluation workspace |
| `BENCH_CGVQM_PYTHON` | `<workspace>/.venv/bin/python`, else `python3` | Python interpreter for CGVQM scripts |
| `BENCH_CGVQM_SCENE` | unset | Optional one-scene forced rescoring (`score.py --scenes <scene> --force`) |
| `BENCH_CGVQM_WORKERS` / `THREADS` / `BATCH` | `8` / `4` / `4` | Full-rescoring concurrency settings |
| `BENCH_CGVQM_TOLERANCE` | `0.1` | Numeric tolerance for bounded/full CGVQM row diffs |
| `BENCH_SSH_PORT` / `BENCH_SSH_OPTS` | unset | Optional SSH port / extra options |

The CGVQM workspace layout is documented in
[`../cgvqm/README.md`](../cgvqm/README.md). Full rescoring is **not** run by
default; the default checks the validation/sanity/cached-score/report path and
records `full-14-scene-rescoring: SKIP`. The `--full-cgvqm` option runs
`score.py --force` over all 14 cached scenes (1–2 hours on CPU) and diffs the
regenerated score table. Screenshot RMSE rerendering is not part of the default
run and requires evaluation binaries that still expose the stream hook.

## Exact ratio / resolution geometry

`spatial-quality-regression` and `spatial-profile` require an exact `p/(p-1)`
ratio whose presentation extent is divisible by `p`:
`1.5=3/2`, `2=2/1`, `4:3`, `1.25=5/4`, `1.2=6/5`.
At `1920x1200` and `1920x1080`, all five ratios are exact. At `2560x1440`,
only `2`, `4:3`, and `1.25` are exact (width 2560 is not divisible by 3 or 6).
At `3840x2160`, all five are exact. Skipped non-applicable pairs are recorded
in `profile/skipped.txt`.

## Output layout

```text
results/spatial/benchmarks/<run-id>/
  run.log                     # tee of all console output
  summary.md                  # human-readable PASS/FAIL summary and tables
  meta.json / environment.txt # run config, timestamps, CLI hashes, device/provenance
  exit_code.txt / error.txt   # failure status (error.txt only on failure)
  logs/commands.log           # every command with timestamps, duration, exit code, log path
  logs/device-info.log        # SSH/local device probe (host, OS, DRM, power supply)
  quality/quality.csv         # parsed quality results and metrics
  quality/logs/*.log          # raw CLI output per ratio/method
  profile/timings.csv         # parsed per-invocation median GPU us and sample stats
  profile/timing-summary.csv  # median/min/max across repeats per cell/method
  profile/ratio-summary.csv   # primary resolution ratio medians
  profile/paired.csv          # per-repeat Cross12-vs-MAKO and other pairs
  profile/paired-summary.csv  # aggregated paired deltas/ratios
  profile/plan.json           # cells, skipped pairs, methods/repeats plan
  profile/skipped.txt         # non-applicable ratio/resolution pairs
  profile/logs/*.log          # raw CLI output per profile invocation
  cgvqm/checks.csv            # CGVQM check statuses and details
  cgvqm/logs/*.log            # raw validate/sanity/score/analyze logs
```

The CGVQM checks use a transient isolated workspace under
`cgvqm/workspace/` (symlinks to the source workspace, so the source is never
mutated) and remove it after the checks finish; logs and check results remain.
Failure paths keep the workspace for inspection.

## Local / Lavapipe override and device state

Set `BENCH_DEVICE_HOST=local` to run the same protocol on the current host. For a
CPU Lavapipe run, also set `MAKO_CLI` to a Lavapipe-capable build and
`VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json`. The production build in
`~/dev/MAKO` requires Vulkan external-memory extensions and rejects Lavapipe with
`vkCreateDevice() failed (error -7)`; the evaluation checkout
`~/checkouts/cgvqm-cross12/engine/build/mako-cli/mako-cli` accepts Lavapipe and
can be used for local protocol/parser validation, but local Lavapipe numbers are
CPU timings and **must not** be reported as Radeon 680M performance. The summary
labels local runs explicitly.

For a normal SSH run, the script verifies reachability, copies `MAKO_CLI` fresh,
checks the remote SHA-256 matches the local binary, and runs the device probe. A
failed SSH connection fails the run with the probe/setup logs preserved.

## Typical runtime

- Standard SSH verification: roughly 4–8 minutes depending on link/device speed
  (72 profile invocations per repeat with 500 ms warm-up each, plus 10 quality
  invocations and ~35 s of CGVQM validation/sanity/analyze checks; measured
  3 min 49 s on the Ayaneo 2 run in `results/spatial/benchmarks/20261218T200159Z`).
- Local reduced parser/protocol smoke (e.g. `BENCH_REPEATS=1 BENCH_SAMPLES=2
  BENCH_WARMUP_ITERS=1 BENCH_WARMUP_MS=0 BENCH_RATIOS=1.5 BENCH_SIZES=1200p`):
  seconds to ~1 minute on Lavapipe.
- `--full-cgvqm`: add 1–2 hours on CPU for 14-scene scoring.
