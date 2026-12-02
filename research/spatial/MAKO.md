# MAKO integration: Cross12 and Cross12 + SMAA

The [MAKO draft PR #131](https://github.com/eugeniosegala/MAKO/pull/131) is the production port, not a rerun of the standalone RDNA2 shader harness. Pin the [fork's integration commit](https://github.com/LaurensBosscher/MAKO/commit/1a3c619689c1118732c0377e60bb30d225da09e8). The two selections use folded phase-paired Cross12 at exactly 1.5× in SDR 8-bit, with no separate sharpening. The SMAA variant adds input-resolution SMAA 1× High, uses RGBA8 scratch buffers, and selects compact work where compute ballot operations are supported. The standalone benchmark's SMAA graph used a packed RG8 edge target. Timing from one graph is not interchangeable with timing from the other.

## Ayaneo 2 evidence

Bazzite, Radeon 680M (RADV Rembrandt), Mesa 26.3.1, Gamescope 3.17, Decky Loader 3.3.1. The originally tested native-only ZIP contained both 64-bit and 32-bit layers; the active installed binaries matched the archive. The GPU measurements below were taken on battery; no TDP is claimed. Each timestamp comprises one full graph invocation including the private output copy, not game rendering or display presentation. MAKO Scaler can have a faster direct back buffer path that was not enabled for this comparison.

| Output | MAKO Scaler median GPU ms | Cross12 | Cross12 + SMAA |
|---|---:|---:|---:|
| 1920×1080 | 0.835520 | 0.579160 | 0.878720 |
| 1920×1200 | 0.968420 | 0.583800 | 0.970540 |

[Timing summaries (median/p95)](../../results/spatial/mako-integration/timings.csv) · [procedural crowd quality metrics and thresholds](../../results/spatial/mako-integration/quality.csv) · [original PPM and test package hashes](../../results/spatial/mako-integration/artifacts.sha256). The [research release](https://github.com/LaurensBosscher/fsr4-handheld/releases/tag/spatial-research-2026-12-02) also contains the source and reference PPMs regenerated from the pinned renderer, verified byte-for-byte against the Ayaneo run. The individual 48 timestamp samples and original GPU-generated PPMs were not recovered from the device for this archive. The GPU outputs can be regenerated but need not match across drivers. Both variants passed; the input and reference were identical between variants, and the reconstructed files differed.

Installed Wayland `vkcube` exercised 1280×800 → 1920×1200 in Gamescope, including a live Cross12 → Cross12 + SMAA switch without restarting the client. Both passed independent startup, BGRA8 profiling, and the isolated copy-based frame-generation handoff. The ordinary XCB fixture requested 1920×1200 from the layer despite its window-size flag; it is **not** a successful 800p scaling test. Games, 32-bit presentation, full frame generation, the physical Decky picker, and Flatpak were not qualified. Renderer CTest (101), Decky backend (632), frontend (618), TypeScript, and protected-input checks passed in the package build.

## Reproduce the offscreen timings and quality test

Build `mako-cli` from the pinned fork's `engine/` following the [source-build guide](https://github.com/LaurensBosscher/MAKO/blob/1a3c619689c1118732c0377e60bb30d225da09e8/engine/docs/BUILDING-FROM-SOURCE.md) with `MAKO_BUILD_CLI=ON`. These two commands need no game, Lossless Scaling DLL, or frame-generation model. In Bash, disable ambient layers so only the benchmark does work:

```sh
set -o pipefail
export DISABLE_MAKO=1 DISABLE_MAKO_SPATIAL_SCALING=1 DISABLE_VKBASALT=1
gpu='AMD Radeon Graphics (RADV REMBRANDT)' # replace with the local Vulkan device name
for h in 1080 1200; do
  for method in mako cross12 cross12-smaa; do
    mako-cli spatial-profile -g "$gpu" -m "$method" -w 1920 -h "$h" \
      -f 1.5 -s 0 --no-fp16 -W 500 -n 48 | tee "timing-$method-$h.log"
  done
done
for method in cross12 cross12-smaa; do
  mako-cli spatial-quality-regression -g "$gpu" -m "$method" -w 1920 -h 1200 \
    -f 1.5 -s 0.5 -t 0.5 -c crowd --no-fp16 -o "quality-$method" | tee "quality-$method.log"
done
```

The CLI emits `sample-us:` with all timing samples. Quality output directories must not exist before running. For the copy-handoff probe add `-x` to `spatial-profile`; for the BGRA8 probe add `-p bgra8`. For negative controls on **both** Cross12 methods, replace `-f 1.5` by `-f 1.25`, add `-p scrgb`, or replace the output size by `-w 1280 -h 800`. Each strict CLI probe should exit nonzero and report `fell back to mako: Cross12 requires exact 3:2 SDR RGBA8`; the latter size is not an exact 3:2 pair after source alignment. This is deliberate fallback reporting, not a crash.

## Reproduce the Gamescope presentation smoke

In a Gamescope session, use an isolated `conf.toml` and the installed fork's private Renderer manifest directory. Do not overwrite a user's Decky profiles. `mako-run` may set `MAKO_CONFIG` to the normal config; use the private layer directly for an isolated test. Substitute the actual local display/socket values:

```toml
version = 2

[global]
allow_fp16 = false

[[profile]]
name = "Cross12 WSI smoke"
active_in = ["vkcube"]
frame_generation_provisioned = false
frame_generation_enabled = false
scaling_enabled = true
scaling_method = "cross12"
scaling_factor = 1.5
scaling_supersampling = false
```

```sh
DISPLAY=:0 WAYLAND_DISPLAY=gamescope-0 GAMESCOPE_WAYLAND_DISPLAY=gamescope-0 \
  VK_IMPLICIT_LAYER_PATH="$HOME/.local/share/mako-render/vulkan/implicit_layer.d" \
  ENABLE_MAKO=1 DISABLE_MAKO=0 DISABLE_GAMESCOPE_WSI=1 DISABLE_VKBASALT=1 \
  DISABLE_MAKO_SPATIAL_SCALING=1 MAKO_PRESENT_DIAGNOSTICS=1 MAKO_CONFIG="$PWD/conf.toml" \
  vkcube --wsi wayland --width 1280 --height 800 --c 600 > wsi.log 2>&1
```

Once the log contains `source=1280x800; presentation=1920x1200` and `requested_method=cross12; active_method=cross12`, atomically replace the file with the same config containing `scaling_method = "cross12-smaa"`. Look for `spatial scaling model changed live: requested_method=cross12-smaa; active_method=cross12-smaa` and check the client continues presenting. Start separately with each method to cover startup as well as a live switch.
