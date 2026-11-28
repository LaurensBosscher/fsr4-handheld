# Ayaneo 2 hybrid FSR 4 kit (2026-11-23)

Nine targets, the ones that matter on the Ayaneo 2: **1920x1200** (its panel), **1920x1080** (docked) and **1280x800**, each at
**Balanced**, **Performance** and **Ultra Performance**. Every DLL in `dlls\` is timed on all nine, still and moving, and the
hybrid upscaler (`amd_fidelityfx_upscaler_dx12.dll`, a router) runs each target through the backend that wins there.

## What is in here

```
helixsr-timing.exe, win10-helper.exe   the timing kit, built from HelixSR's kit source with --handheld (nine targets)
amd_fidelityfx_loader_dx12.dll         the FFX loader the kit calls
dlls\<name>\amd_fidelityfx_upscaler_dx12.dll
                                       one folder per DLL the run times (the kit copies it in for that DLL's run):
                                       lite-lossy (4.1.2l-lossy, the lt15 line), lite-exact (4.1.2l-exact, AMD Lite's
                                       picture), full-lossy, 0-amd-fsr4 (full-exact: full FSR 4, in the kit's reference
                                       slot so every other DLL's picture is measured against it), hlx (HLX FSR 4 from
                                       HelixSR 3.4.1), hybrid (the router)
fsr4-hybrid\<name>\...                 the same DLLs as the router's backends
fsr4_hybrid.ini                        the router's routes: which backend runs which target
pick.py                                fills fsr4_hybrid.ini's routes from a run's results-raw.txt
run-ayaneo.sh                          runs it under Proton, in up to three passes
```

## Slot types

A folder in `dlls\` is one slot; the kit picks the run by the DLL it finds there. Each folder may have a `kit-env.txt`
(`NAME=VALUE` lines, set in that run's process only):

| Folder contains | Timed as |
|---|---|
| `amd_fidelityfx_upscaler_dx12.dll` | FidelityFX, through AMD's loader (the usual FSR 4 slot) |
| `amd_fidelityfx_upscaler_dx12.dll` + `kit-env.txt` with `KIT_FFX_VERSION=<substring>` | the same DLL, but the first version whose name contains the substring: `KIT_FFX_VERSION=3.1` times AMD's FSR 3.1.5 inside a 4.1.x DLL, and the results line shows `3.1.5` |
| `helixsr.dll` | HLX DLSS, through NGX (HelixSR's DLL) |
| `libxess.dll` | XeSS, through its D3D12 API; `kit-env.txt` may set `XESS_MODEL=KPSS`, `SPLAT`, `3`..`6` to pick the XeSS 2 network model |

XeSS slots use the same nine targets as the FidelityFX slots (XeSS's legacy 1.7x / 2.0x / 3.0x scale factors, render size set
per target) and the same picture fingerprint and distance lines. `scripts/prepare.sh xess` and `scripts/prepare.sh fsr31`
assemble those two slots; `libxess.dll` is Intel's, under Intel's license, and is not in the repository.

## Native reference and pictures

Every slot's last frame is also compared with the kit's own synthetic scene rendered at the output size, with the same frame
index and camera position, no jitter and no upscaling. Those lines are `G|<slot>|<version>|<target>|<still|moving>|<dB>|<share>|
<largest>` (the P line without a reference DLL; dB -1 = identical on screen). This is the fair cross-family number: FSR 3.1,
XeSS and HLX DLSS are not penalised for differing from FSR 4 where they are closer to the scene. The summary shows it after the
picture fingerprint.

`--save-pictures` (or `KIT_SAVE_PICTURES=1` in a slot's `kit-env.txt`) writes the compared 8-bit frames to
`pictures/<target>/<slot>-<still|moving>.png`, plus `native-<still|moving>.png` once per target. The target and slot names have
spaces and punctuation replaced by `_` (e.g. `pictures/1920x1200_B/lite-lossy-still.png`). Full-size PNGs are a few MB each;
with four slots and nine targets the folder is a few hundred MB.

## Target sets

`--sweep-targets` selects 16 targets: 1280x800, 1440x900, 1680x1050 and 1920x1200 at Q/B/P/UP. Render size is
floor(output/ratio) per axis rounded down to even; jitter phases are Q18/B16/P32/UP72 (B stays 16, as in
`--panel-targets`). It works with `--panel 1920x1200` and `--save-pictures`. HLX DLSS gets the matching NGX
`PerfQualityValue` per preset (Quality=2 MaxQuality, Balanced=1, Performance=0 MaxPerf, UP=3, native=5 DLAA).

## Panel comparison

`--panel WxH` (`KIT_PANEL=WxH`) scales the scene so every output shows the panel's field of view: world coordinates are
output coordinates times panelH/outH, and motion vectors scale by the same factor. `--panel-targets` selects 1920x1200
B/P/UP, 1280x800 Q/B/P/UP and 1280x800 `native` (ratio 1.0). Off, results are unchanged. `kit/panel_score.py <kit folder>
[--filter bilinear|lanczos]` scores the saved pictures scaled to the panel against the panel native truth, with the same
SSIM/alignment as `kit/score.py`; `tools/native_ref.py --panel 1920x1200` makes the panel truth for 800p targets.

## Run it

On the Ayaneo 2, AC power, nothing else running. Stop any tool that pins the power limit (the 30 W ryzenadj watchdog, or set
SimpleDeckyTDP to 15 W for the last pass), or the 15w pass measures 30 W:

```
cd <this folder>
bash run-ayaneo.sh                        # three passes of 40 minutes: base, wave32, 15w (asks for the sudo password once)
PASSES="base wave32" bash run-ayaneo.sh   # without the power pass; MINUTES=60 for longer passes
bash run-ayaneo.sh --save-pictures        # also pictures/<target>/<slot>-<scene>.png for eyeballing
```

| Pass | What changes |
|---|---|
| `base` | nothing: the machine as it is (~30 W) |
| `wave32` | `RADV_PERFTEST=cswave32`: RADV runs compute shaders 32 lanes wide instead of 64; small dispatches may fill the 12 CUs better |
| `15w` | `ryzenadj` STAPM/fast/slow limits at `LOW_W` (15) W, reapplied every 2 s, back to `RESTORE_W` (30) W after; the limits read back at the end are in `runs/15w/power.txt` |

Each pass leaves `runs/<pass>/`: `console.txt`, the summary `results-<date>.txt` and the per-run figures `results-raw.txt`. The
router's routes are in the summary's diagnostics (`hybrid|...|route 1920x1200 <- 1130x706 (class 2, mode 0): lite-lossy`).
Each pass does several rounds: on one round the figures of the same DLL spread by up to 30% from run to run.

## Fill the routes from the run

```
./pick.py runs/base/results-raw.txt fsr4_hybrid.ini            # the winners per target, printed
./pick.py runs/base/results-raw.txt fsr4_hybrid.ini --write    # and written into the ini
```

A backend only wins a target if its picture is good enough: its distance from full FSR 4 (dB, the worse of the still and moving
scenes) is at most `--margin` dB (default 4) below AMD Lite's own (`lite-exact`) at that target. Backends below that floor are
listed with their dB. Use the pass you will play at (`runs/15w/...` on battery).

pick.py also prints what playing at **1280x800 output** would save at 1080p and 1200p: the game renders and upscales to 800p
and gamescope scales that to the screen. That is a game setting, not a route; the picture is softer on the 7" panel.

Then `PASSES=base bash run-ayaneo.sh` again: the `hybrid` lines now show the picked backend per target, and the summary's
picture column says whether that backend's picture is the DLL's own (`= lite-lossy`) or differs.

## Use the hybrid in a game

The router is one `amd_fidelityfx_upscaler_dx12.dll` plus `fsr4_hybrid.ini` and `fsr4-hybrid\`. Either

- with HelixSR Scaler / OptiScaler: put it where "HLX FSR 4" sits (`OptiScaler\amd_fidelityfx_upscaler_dx12.dll`) and put AMD's
  own FSR DLL next to it as `amd_fidelityfx_upscaler_dx12.amd.dll` if want AMD's FSR in the list too; or
- in the game's folder in place of AMD's FSR 4 DLL (keep a copy of the old one), with `fsr4_hybrid.ini` and `fsr4-hybrid\` next to it.

The overlay shows the version as `4.1.2-hybrid`; `fsr4_hybrid.log` next to it records which backend each target went to.

## Caveats

- **DeckyUpscaler is not in here.** Its DX12 drop-in exists only inside the overrides kit's encrypted test pack ("for timing only"),
  so it cannot be shipped or decrypted. If DeckyUpscaler is installed on the Ayaneo, add its upscaler DLL as one more backend
  (`dlls\decky\` and `fsr4-hybrid\decky\`, then a line in the ini) and it takes part in tonight's run.
- **Picture comparison on a nondeterministic host.** Two copies of the same DLL already differ at 1200p on the test PC (the kit says
  "differs from those above" for a twin copy), so picture lines are only meaningful at the sizes where the host is stable. The
  timing columns are not affected.
- **One backend per target, picked before the frame.** The router reads the route at the first dispatch of a target; a resolution or
  preset change re-reads it and resets the new backend's history (no frame from the old backend is blended in).
- HLX FSR 4 is in the run as the Ultra Performance candidate; if its shaders are absent on the device it fails its runs and the
  summary lists why (nothing else is affected).
