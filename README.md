# fsr4-handheld

Research: a faster FSR 4.1.2 upscaler for the Ayaneo 2 (Radeon 680M, RDNA2, Bazzite + Proton) at 1280x800, 1920x1080 and
1920x1200, presets Balanced, Performance and Ultra Performance. Base: the overrides project's `4.1.2l-lossy-igpu-r2` (lt15).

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
