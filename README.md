# fsr4-handheld

Research: the fastest upscaler with a good-enough picture for the Ayaneo 2 (Radeon 680M, RDNA2, Bazzite + Proton) at
1280x800, 1920x1080 and 1920x1200, presets Balanced, Performance and Ultra Performance. Any upscaler qualifies (FSR 4,
DLSS through HelixSR, ...); the work so far starts from the overrides project's frame-skipping FSR 4.1.2 Lite build
`4.1.2l-lossy-igpu-r2` (lt15).

## Findings so far (2026-11-28, Ayaneo 2 at 15 W unless noted)

| Finding | Where |
|---|---|
| lt15 wins Balanced and Performance at every size; HLX FSR 4 wins Ultra Performance at 1080p/1200p; full FSR 4 is 1.6-1.8x slower; `RADV_PERFTEST=cswave32` is 2-7% slower | `router/fsr4_hybrid.ini`, results/2026-11-28-ayaneo |
| 1920x1200 uses FSR 4's middle size class (with 1440p/4K), 800p/1080p the small one; DeckyUpscaler only rewrote the small one | research/2026-11-28-decky-on-lt15.md |
| `VKD3D_SHADER_OVERRIDE` replaces vkd3d-proton's SPIR-V per shader on the device (identity and positive control verified) | research/2026-11-28-spirv-override.md |
| Per frame: postpass ~45-55%, prepass ~25%, network passes 15-25%, helpers 7-10%; the postpass is 88 KB of unrolled code (RDNA2 instruction cache: 32 KB) | research/2026-11-28-spirv-override.md |
| DXIL variants: rounding halves up and a single history read give nothing; making Ultra Performance alternate saves 9% at 1200p UP only | research/2026-11-28-dxil-variants.md |
| Decky's shader packs decoded; class-1/class-2 modules differ only in literals; its pack keys and DX12 loader are not public | research/2026-11-28-decky-spirv.md |

## Layout

```
router/src/        the hybrid upscaler: an amd_fidelityfx_upscaler_dx12.dll that routes each target to a backend DLL
router/fsr4_hybrid.ini   its routes
kit/               what goes into the kit next to the timing program: run-ayaneo.sh, run-proton.sh, pick.py, compare.py, README.md
timing-kit/handheld.patch   HelixSR's timing kit (a01c031) + --handheld (the nine targets), warm-up and router hooks
scripts/           bootstrap.sh (toolchain, sources, backend DLLs), build.sh, prepare.sh (assembles build/kit)
results/           raw kit output per run (results-raw.txt), named <date>-<device>/<pass>
research/          notes and findings
third_party/, .cache/, build/   not in git: clones, downloads, toolchain, build output
```

## Build the kit

```
scripts/bootstrap.sh                 # once
scripts/build.sh                     # router test + router DLL + timing kit
scripts/prepare.sh                   # build/kit with every backend timed
scripts/prepare.sh lite-lossy hlx    # only these timed (plus the router); full-exact is the picture reference
```

Then copy `build/kit` to the device (`tar cf - -C build/kit . | ssh ... 'tar xf - -C <dir>'`) and run `run-ayaneo.sh` there;
see `kit/README.md`. The Ayaneo's Games drive is NTFS: the Proton prefix defaults to `~/.cache/fsr4-hybrid-pfx`.

## Provenance

The sources were rebuilt on 2026-11-28 from the 2026-11-23 session log after `/tmp` was wiped; rebuilt with the same
toolchain, the router DLL and both kit programs equal the 2026-11-23 binaries except for the PE build timestamps.

## License

GPL-2.0-or-later (`LICENSE`). `tools/repatch.py` and `timing-kit/handheld.patch` are derived from GPL-2.0 code: the
[fsr4-shader-performance-overrides](https://github.com/zgauthier2000/fsr4-shader-performance-overrides) tools and
[HelixSR](https://github.com/lonewolf0622/HelixSR)'s timing kit. No AMD binaries or shader code are in the repository:
`scripts/bootstrap.sh` downloads them, and recovered or dumped shaders stay in the ignored `.cache/`.
