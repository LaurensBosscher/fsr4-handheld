# fsr4-handheld

Research: the fastest upscaler with a good-enough picture for the **Ayaneo 2** (Radeon 680M, RDNA2, 12 CUs; Bazzite +
Proton) at **1280x800, 1920x1080 and 1920x1200** (its panel), presets Balanced, Performance and Ultra Performance. Any
upscaler qualifies: FSR 4 builds, DLSS through [HelixSR](https://github.com/lonewolf0622/HelixSR), XeSS, FSR 3.1. Every
figure here is measured on the device at **15 W** (SimpleDeckyTDP's handheld limit) unless noted.

**Spatial upscaling and SMAA:** [research, quality–performance plots, and results](research/spatial/README.md) for FSR 1,
Cross12, SMAA, and MAKO. See the [iteration ledger](research/spatial/ITERATIONS.md),
[test data and reproduction guide](research/spatial/DATASETS.md), and [MAKO integration notes](research/spatial/MAKO.md).

## Spatial Gamescope trial

For the packaged Ayaneo 2 trial (800p → 1200p by default), select a preset in the Steam launch options:
`~/fsr1plus/gamescope-test/gamescope-ab.sh phase-sharp %command%`. Keep any existing game wrapper before `%command%`.

- `phase`: no post-sharpening.
- `phase-fused`: experimental fused brightness reconstruction without a separate sharpening filter.
- `phase-sharp`: stock RCAS, equivalent to Steam Deck FSR sharpness **4/5**.
- `phase-sharp-denoise`: the same RCAS strength with AMD's optional noise suppression.
- `phase-sharp-luma`: bounded brightness-only sharpening for SDR; uses stock RCAS for HDR.
- `phase-sharp-directional`: luma sharpening that boosts coherent edges and backs off on ambiguous texture.
- `fsr`: stock FSR 1 control.
- `sgsr`: stock Gamescope Snapdragon Game Super Resolution 1 control.

Prefix `SPATIAL_INPUT=960p` and select 1536×960 in the game to try 960p → 1200p.

Package with `python -m spatial.build_gamescope_trial`, using the Gamescope 3.17.0 `src/shaders`
directory and the trial's original Gamescope binary. Generate the extra 1.25× and fused tables with
`python -m spatial.fused`; see each command's `--help`.

The spatial AA and sharpening experiments draw inspiration from Pascal Gilcher's
[iMMERSE](https://github.com/martymcmodding/iMMERSE) project, particularly its SMAA and local-contrast
sharpening shaders. Pascal granted permission to use the shaders in benchmarks and experiments and
to use ideas and snippets in experiments, not to incorporate the full shader source into this project.

## Where it stands (2026-11-28)

The best per-target choice so far, served to the game by this repo's **hybrid router** (below):

| Target | Upscaler | 1200p time | vs full FSR 4 | vs lt15 | Picture (SSIM vs native) |
|---|---|---:|---:|---:|---|
| Balanced, all sizes | HLX DLSS, `DeepReuse = 1:4` | 6.90 ms | 2.2x faster | -20% | same as lt15 (92.7 vs 92.9) |
| Performance, all sizes | HLX DLSS, `DeepReuse = 1:4` | 6.64 ms | 2.3x faster | -21% | slightly better than lt15 (91.9 vs 90.9) |
| Ultra Performance, all sizes | FSR 4 Lite lt15 *(detail)* or HLX DLSS `NetworkResolution = fast` *(speed)* | 9.27 / 4.20 ms | 1.6x / 3.5x | - / -55% | 85.8 / 74.9: `fast` loses thin lines |

Full FSR 4 takes ~15 ms per frame at 1200p on this chip: most of a 60 fps frame.

### Which resolution and preset on the panel

HLX DLSS (`DeepReuse = 1:4`, `NetworkResolution = fast`) at four 16:10 output sizes x four presets; outputs below 1200p are
scaled to the panel by gamescope's FSR 1 (sharpness slider 4 of 5) exactly as the device does (`kit/fsr1.py`), and every
result is scored against the same native 1920x1200 frame. Cost on the x axis: a game that takes 20 ms at native 1200p,
scaled by render pixels, plus HLX DLSS's time.

![HLX DLSS by output size and preset](docs/img/hlxd-sweep.png)

| Frame budget | Pick | SSIM on the panel | Total GPU ms (20 ms game) |
|---|---|---:|---:|
| Best picture | **1920x1200 Performance** (render 960x600) | 91.9 | 11.7 |
| Middle | 1680x1050 Balanced / Performance | 88.2 / 86.7 | 10.7 / 9.1 |
| Tight | **1440x900 Balanced / Performance** | 86.1 / 83.2 | 7.9 / 6.7 |
| Tightest | 1280x800 Performance or 1680x1050 Ultra Performance | 77.7 / 78.4 | 5.1 / 5.0 |

- **1920x1200 Performance is the knee:** the biggest quality step on the curve; Balanced adds only +0.7 for 2 ms more.
- **1920x1200 Ultra Performance with `fast` is not worth it:** 800p Performance and 1050p Ultra Performance look better
  for less (74.9 vs 77.7 / 78.4).
- **Avoid Quality with `DeepReuse 1:4`:** it loses 7-19 SSIM in motion at every size; `1:4` is fine at Balanced and
  Performance (within 0.5 of `exact`, 16-21% faster). Even with `exact`, Quality scored below Balanced in motion here.
- 1920x1080 is letterboxed on this 16:10 panel (no scaling), so it only matters docked.

Details: `research/2026-11-28-hlxd-sweep.md`; the same comparison with bilinear scaling and FSR 4 builds:
`research/2026-11-28-panel-comparison.md` (`docs/img/panel-tradeoff.png`).

### Upscaler time per frame

![Upscaler time per target](docs/img/time-per-target.png)

### Image quality against speed

SSIM against the scene rendered natively at the output size (x100; worse of a still and a moving scene), against
upscaler time. Up and left is better; outlined points are the Pareto front (nothing else is both faster and better).

![Quality vs time](docs/img/quality-vs-time.png)

### Side by side (moving scene, 2x zoom)

Left to right: native (ground truth), full FSR 4, FSR 4 Lite lt15, HLX DLSS (`DeepReuse 1:4` + `NetworkResolution fast`),
FSR 3.1.

**1920x1200 Balanced:** all five keep the lines.

![1200p Balanced](results/2026-11-28-ayaneo/groundtruth/sheets/1920x1200_B-moving.png)

**1920x1200 Performance**

![1200p Performance](results/2026-11-28-ayaneo/groundtruth/sheets/1920x1200_P-moving.png)

**1920x1200 Ultra Performance:** full FSR 4 and lt15 keep the thin lines; HLX DLSS `fast` loses most vertical ones;
FSR 3.1 breaks them into dots.

![1200p Ultra Performance](results/2026-11-28-ayaneo/groundtruth/sheets/1920x1200_UP-moving.png)

All 18 sheets (three sizes x three presets x still/moving): `results/2026-11-28-ayaneo/groundtruth/sheets/`.

### How the scores are made

- **Ground truth:** the timing kit's synthetic scene (thin lines over a fine checker) evaluated analytically at the output
  size; `tools/native_ref.py` reproduces the kit's native frames bit for bit.
- **Alignment:** every upscaler's output sits 0.2-0.8 px off this pixel-quantised scene; that is invisible but costs ~10
  SSIM points, so each frame is shifted back exactly (Fourier shift) before scoring, and the offset is reported.
- **Quality:** SSIM x100 against the native frame; PSNR after the same alignment alongside.
- **Trade-off ("value"):** speedup over full FSR 4 x the share of full FSR 4's SSIM kept (1.00 = full FSR 4).
- **Limits:** single frames only. Flicker, shimmer and ghosting over time are not scored yet; that is FSR 3.1's known
  weakness, so its Balanced/Performance scores here flatter it. One synthetic scene, not a game.

Full tables: `results/2026-11-28-ayaneo/groundtruth/score.md`; method and caveats: `research/2026-11-28-quality-scores.md`.
Rebuild the charts with `.cache/tools/venv/bin/python tools/charts.py`; the scores with `kit/score.py <kit folder>`.

## How the router works

The router is an `amd_fidelityfx_upscaler_dx12.dll` (`router/src`): a game, or OptiScaler / HelixSR Scaler, loads it as
FSR 4. It does no upscaling itself. For every frame it decides which **backend** upscales it and forwards the call there.

```mermaid
flowchart LR
    G[Game or OptiScaler<br/>FSR 4 API: ffxCreateContext / ffxDispatch] --> R[router<br/>amd_fidelityfx_upscaler_dx12.dll]
    I[fsr4_hybrid.ini<br/>routes per output class and preset] -.-> R
    R -->|FidelityFX backend| L[fsr4-hybrid/lite-lossy/<br/>amd_fidelityfx_upscaler_dx12.dll<br/>lt15, HLX FSR 4, full FSR 4, ...]
    R -->|NGX backend: FSR call translated to DLSS| D[fsr4-hybrid/hlxd-r14/<br/>helixsr.dll + helixsr.ini<br/>HLX DLSS]
```

1. **Create:** the game's `ffxCreateContext` only stores its descriptors (sizes, flags, the D3D12 device, an optional
   version override). No backend is loaded yet.
2. **Each dispatch:** the router works out the frame's **target**: the output size class from the output height
   (below 1000 lines: `800`; below 1160: `1080`; up to 1290: `1200`) and the preset from output width / render width
   (below 1.85: `B`, below 2.5: `P`, else `UP`; Quality counts as B). It looks the target up in `fsr4_hybrid.ini`'s
   `[routes]` (`1200-B = hlxd-r14`, ..., `default = ...`). The lookup is repeated only when the target can have changed.
3. **Backends load on first use:** a FidelityFX backend is another FSR DLL in its own folder; the router loads it and
   creates the real FSR context on it, passing the game's version choice through when that DLL offers it. An NGX backend
   (`name = ngx:<folder>`) is HelixSR's `helixsr.dll`: the router initialises NVIDIA's NGX API on the game's D3D12 device and
   translates each FSR dispatch into a DLSS evaluation (colour, depth, motion vectors, output, exposure, jitter, motion
   scale, reset, frame time, pre-exposure, sharpening; FSR's create flags become DLSS's HDR / low-res-MV / jittered-MV /
   inverted-depth / auto-exposure flags). HLX DLSS reads its own settings (`DeepReuse`, `NetworkResolution`) from the
   `helixsr.ini` next to it.
4. **Switching:** when the target changes (a new resolution or preset), the new backend starts with a fresh history
   (`reset`), since one upscaler cannot reuse another's. Queries the game makes (render size for a preset, jitter phase
   count, versions) are answered by the backend, or for NGX backends computed the way FSR does.
5. **Fallbacks:** a backend that cannot load or create on this device is skipped for that context and the next usable one
   runs; NGX has no reactive-mask pass, so that helper dispatch goes to a FidelityFX backend. Everything is logged to
   `fsr4_hybrid.log` next to the DLL (which backend each target got, and why).

```ini
[backends]
lite-lossy = fsr4-hybrid\lite-lossy
# an NGX backend: the folder holds helixsr.dll and its helixsr.ini (DeepReuse = 1:4)
hlxd-r14   = ngx:fsr4-hybrid\hlxd-r14

[routes]
800-B   = hlxd-r14
1080-P  = hlxd-r14
1200-UP = lite-lossy
default = hlxd-r14
```

**Verified on the device:** with every target routed to HLX DLSS through the router, all 18 output pictures are
byte-identical to HLX DLSS called directly, and the times match within run-to-run noise (1200p Balanced 6.82 vs 6.90 ms);
the router adds no measurable cost (`results/2026-11-28-ayaneo/router/`). `kit/pick.py` fills the routes from a timing run.

## Findings

| Finding | Where |
|---|---|
| HLX DLSS `DeepReuse 1:4` is 15-23% faster than lt15 at Balanced/Performance at every size with the same single-frame quality; `DeepReuse` acts only at B/P and `NetworkResolution` only at UP, so one helixsr.ini can carry both | research/2026-11-28-quality-scores.md |
| At Ultra Performance only full FSR 4, lt15 and HLX FSR 4 keep thin detail; HLX DLSS `fast` halves the time but loses it; full-resolution HLX DLSS and FSR 3.1 break it up | research/2026-11-28-quality-scores.md |
| XeSS 2 (DP4a) is slower than lt15 at every target with lower SSIM; `RADV_PERFTEST=cswave32` is 2-7% slower; wave64 does not help HLX DLSS | results/2026-11-28-ayaneo |
| lt15's frame: postpass ~45-55%, prepass ~25%, network 15-25%, helpers 7-10% (chart below) | research/2026-11-28-spirv-override.md |
| lt15's postpass is at the hardware floor: 5 808 int8 dot products per thread, already fused with their adds by RADV; its 88 KB of code exceeds RDNA2's 32 KB instruction cache but cannot shrink below ~46 KB | research/2026-11-28-postpass-reroll.md |
| `VKD3D_SHADER_OVERRIDE` replaces vkd3d-proton's SPIR-V per shader on the device (identity and positive control verified) | research/2026-11-28-spirv-override.md |
| DXIL variants of lt15: rounding halves up and a single history read give nothing; making Ultra Performance alternate saves 9% at 1200p UP only | research/2026-11-28-dxil-variants.md |
| 1920x1200 uses FSR 4's middle size class (with 1440p/4K), 800p/1080p the small one; DeckyUpscaler only rewrote the small one; its shader packs decode fine but their keys and DX12 loader are not public | research/2026-11-28-decky-on-lt15.md, research/2026-11-28-decky-spirv.md |

![lt15 per-pass cost](docs/img/lt15-passes.png)

## Layout

```
router/src/        the hybrid router (amd_fidelityfx_upscaler_dx12.dll): FidelityFX and NGX backends, routing core + tests
router/fsr4_hybrid.ini   its routes
kit/               files that go next to the timing program: run-ayaneo.sh, run-proton.sh, pick.py, compare.py, table.py, score.py
timing-kit/handheld.patch   HelixSR's timing kit (a01c031) + --handheld targets, XeSS and FSR 3.1 slots, native reference, PNG export
tools/             repatch.py (shader swaps in a patched DLL), dxil/, spirv/, duspack.py, native_ref.py, charts.py
scripts/           bootstrap.sh (toolchain, sources, downloads), build.sh, prepare.sh, build_variants.sh
results/           raw kit output and scores per run: <date>-<device>/...
research/          notes and findings, one file per question
docs/img/          README charts (tools/charts.py)
third_party/, .cache/, build/   not in git: clones, downloads, toolchain, build output
```

## Build and run

```
scripts/bootstrap.sh                 # once: toolchain, HelixSR kit + patch, overrides repo, backend DLLs, XeSS SDK
scripts/build.sh                     # router test + router DLL + timing kit
scripts/prepare.sh                   # build/kit with every backend timed
scripts/prepare.sh lite-lossy hlx    # only these timed (plus the router); full-exact is the picture reference
```

Copy `build/kit` to the device and run `run-ayaneo.sh` there (`--save-pictures` for the PNGs `kit/score.py` needs); see
`kit/README.md`. HLX DLSS needs the `helixsr.dll` built by HelixSR's own setup (the release zip's DLL has no network). The
Ayaneo's Games drive is NTFS: the Proton prefix defaults to `~/.cache/fsr4-hybrid-pfx`.

## Provenance

The router and kit sources were rebuilt on 2026-11-28 from the 2026-11-23 session log after `/tmp` was wiped; rebuilt with
the same toolchain, the router DLL and both kit programs equalled the 2026-11-23 binaries except for the PE timestamps.

## License

GPL-2.0-or-later (`LICENSE`). `tools/repatch.py` and `timing-kit/handheld.patch` are derived from GPL-2.0 code: the
[fsr4-shader-performance-overrides](https://github.com/zgauthier2000/fsr4-shader-performance-overrides) tools and
[HelixSR](https://github.com/lonewolf0622/HelixSR)'s timing kit. No AMD, NVIDIA-derived or Intel binaries or shader code are
in the repository: `scripts/bootstrap.sh` downloads what the build needs, and recovered or dumped shaders stay in the
ignored `.cache/`.
