# The router's NGX backend: HLX DLSS behind the FSR 4 API

2026-11-28. What was added to the hybrid router, how each FidelityFX field is translated to NVIDIA's NGX API, what cannot be
translated, what is inferred rather than verified, and how to run the rkit on the Ayaneo 2.

## 1. What was added

- `router/src/hybrid_core.[ch]`: a `[backends]` value may start with `ngx:`:
  `hlxd-r14 = ngx:fsr4-hybrid\hlxd-r14`. The rest of the value is the folder (same rules as before: relative to the router
  DLL's folder, no quotes, no leading `..`). The parsed backend carries `kind` (`HYB_BACKEND_FFX` or `HYB_BACKEND_NGX`);
  the prefix is stripped from `folder`. An empty folder after `ngx:` is refused. Covered in `test_core.c`.
- `router/src/ngx_backend.[ch]`: loads `helixsr.dll` from the folder, initializes NGX on the FFX create descriptor's
  `ID3D12Device`, and translates each FFX dispatch. It also answers the FSR helper queries for an NGX route.
- `router/src/fsr4_hybrid.c`: routes to an NGX backend go through `ngx_dispatch` instead of `ffxFunctions`; destroy releases
  the NGX feature/parameters; `ffxConfigure` and helper dispatches are handled; `scripts/build.sh` compiles the new file.
- `router/fsr4_hybrid.ini`: documents the `ngx:` syntax (current routes unchanged).
- `build/rkit/`: the hybrid-only kit (section 6).

The game still calls the FidelityFX API. A route to an NGX backend is chosen exactly like any other route, and the existing
"new backend starts a fresh history" rule (`d->reset = true` on a switch) applies.

## 2. The translation

### 2.1 Feature creation (first dispatch of a target)

The FFX create descriptor (`ffxCreateContextDescUpscale` + `ffxCreateBackendDX12Desc`) is kept per router context. The DLSS
feature is created at the **first dispatch**, because NGX's `CreateFeature` needs a command list and a dispatch is the first
call that has one. Sizes come from that dispatch (`renderSize`, `upscaleSize`; `maxRenderSize`/`maxUpscaleSize` are the
fallback when a field is zero). The feature is re-created, with `Reset = 1`, when either size changes (`HelixSR` also has an
internal "made again" path for a larger render size, but explicit sizes are what the feature's parameters report).

| FFX | NGX parameter | Value |
|---|---|---|
| `renderSize` (or `maxRenderSize`) | `Width`, `Height` (U) | render size of the first dispatch |
| `upscaleSize` (or `maxUpscaleSize`) | `OutWidth`, `OutHeight` (U) | output size of the first dispatch |
| `DLSS.Render.Subrect.Dimensions.Width/Height` | (U) | render size |
| ratio `OutWidth / Width` | `PerfQualityValue` (I) | >2.5 → 3 UltraPerformance; >1.85 → 0 MaxPerf; >1.6 → 1 Balanced; >1.4 → 2 MaxQuality; >1.1 → 4 UltraQuality; else 5 DLAA (OptiScaler's FSR→DLSS thresholds) |
| — | `CreationNodeMask`, `VisibilityNodeMask` (U) | 1, 1 (as the timing kit) |

`DLSS.Feature.Create.Flags` (I) from `ffxCreateContextDescUpscale.flags`:

| FFX create flag | DLSS flag | Notes |
|---|---|---|
| `FFX_UPSCALE_ENABLE_HIGH_DYNAMIC_RANGE` | `0x01` IsHDR | |
| not `FFX_UPSCALE_ENABLE_DISPLAY_RESOLUTION_MOTION_VECTORS` | `0x02` MVLowRes | DLSS's default is render-resolution MVs; the bit means the MV texture is render-res |
| `FFX_UPSCALE_ENABLE_MOTION_VECTORS_JITTER_CANCELLATION` | `0x04` MVJittered | |
| `FFX_UPSCALE_ENABLE_DEPTH_INVERTED` | `0x08` DepthInverted | |
| `FFX_UPSCALE_ENABLE_AUTO_EXPOSURE` | `0x40` AutoExposure | |
| `FFX_UPSCALE_ENABLE_DEPTH_INFINITE` | — | DLSS has no infinite-far-plane flag; the depth values are used as given |
| `FFX_UPSCALE_ENABLE_NON_LINEAR_COLORSPACE` | — | DLSS has no flag; HelixSR has its own LDR/exposure handling (`helixsr.ini`) |
| `FFX_UPSCALE_ENABLE_DYNAMIC_RESOLUTION` | — | no DLSS flag; our feature is re-created on a size change |
| `FFX_UPSCALE_ENABLE_DEBUG_CHECKING` | — | FSR-only validation flag |

### 2.2 Per dispatch

| FFX `ffxDispatchDescUpscale` | NGX parameter | Conversion |
|---|---|---|
| `color`, `depth`, `motionVectors`, `output` | `Color`, `Depth`, `MotionVectors`, `Output` (resource) | `FfxApiResource.resource` is the `ID3D12Resource*` |
| `exposure` | `ExposureTexture` (resource) | only when non-null. FSR's exposure is a 1x1 R32_FLOAT; DLSS takes the same |
| `reactive` | `DLSS.Input.Bias.Current.Color.Mask` (resource) | only when non-null; FSR's reactive alpha is DLSS's bias-current-color mask (OptiScaler does the same) |
| `transparencyAndComposition` | `FSR.transparencyAndComposition` (resource) | only when non-null. HelixSR accepts this FSR-named key; NVIDIA NGX has no T&C input |
| `jitterOffset` | `Jitter.Offset.X`, `Jitter.Offset.Y` (F) | unchanged: both APIs take render-pixel jitter, same sign (section 4) |
| `motionVectorScale` | `MV.Scale.X`, `MV.Scale.Y` (F) | unchanged (0 → 1, NGX must never see 0) |
| `reset` (or a switch/re-create) | `Reset` (I) | 1/0 |
| `preExposure` | `DLSS.Pre.Exposure` (F) | >0 as given, 0 → 1 |
| — | `DLSS.Exposure.Scale` (F) | 1.0 (OptiScaler and the kit set 1.0) |
| `frameTimeDelta` | `FrameTimeDeltaInMsec` (F) | ms as given; <=0 → 16.7 (60 fps) |
| `enableSharpening`, `sharpness` | `Sharpness` (F) | `sharpness` when enabled (clamped 0..1), else 0. HelixSR's own `[Sharpening] Sharpener` decides whether it sharpens |
| `cameraNear/Far/Fov`, `viewSpaceToMetersFactor`, `flags` | — | no NGX equivalent |

### 2.3 Resource states and barriers

- FSR: "DirectX 12 applications should transition every input resource to `D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE`
  before calling `ffxDispatchDescUpscale`" (GPUOpen FSR manual). The kit passes `FFX_API_RESOURCE_STATE_COMMON`.
- DLSS: inputs must be in `D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE`, output in
  `D3D12_RESOURCE_STATE_UNORDERED_ACCESS`; DLSS does not transition the application's resources for it (DLSS Programming
  Guide §3.4).
- Translation: `FfxApiResource.state` is mapped to D3D12 states (`UNORDERED_ACCESS`, `COMPUTE_READ`→NON_PIXEL,
  `PIXEL_READ`, `COPY_*`, `RENDER_TARGET`, `INDIRECT_ARGUMENT`; `COMMON`/`PRESENT`/0 → COMMON). If the state is exactly the
  required one, or COMMON (D3D12 promotes COMMON on use), no barrier is recorded. Otherwise one transition is recorded
  before `EvaluateFeature` and its reverse afterwards, so the game's resource is left in the state its descriptor named. In
  the normal FSR game path (inputs NON_PIXEL, output UAV) this adds no barriers at all.
- The kit's own NGX path transitions COMMON→NON_PIXEL and output→UAV once before its loop; it can, because it never needs the
  old states back. We must restore them, which is why the barrier is per frame only for unexpectedly-stated resources.

### 2.4 The FFX API's own queries

An NGX route has no FSR context to ask, so the router computes the FSR answers (`ngx_query`):

| Query | Answer |
|---|---|
| `GETUPSCALERATIOFROMQUALITYMODE` | 1.0 / 1.5 / 1.7 / 2.0 / 3.0 for NativeAA, Quality, Balanced, Performance, UltraPerformance |
| `GETRENDERRESOLUTIONFROMQUALITYMODE` | `ceil(display / ratio)` per dimension |
| `GETJITTERPHASECOUNT` | `(int)(8 * (displayWidth/renderWidth)^2)`: 18 at 1.5x, 23 at 1.7x, 32 at 2x, 72 at 3x (the FSR table) |
| `GETJITTEROFFSET` | FSR's Halton[2,3]: `halton(index+1, 2) - 0.5`, `halton(index+1, 3) - 0.5` |
| `UPSCALE_GPU_MEMORY_USAGE` | 0/0: HelixSR's allocations are not the FSR context's |
| `GET_PROVIDER_VERSION` | id `"HXNG"`, name `"HLX DLSS (ngx)"` |
| `GET_VERSIONS` | unchanged: the router still reports `HYB4` / `4.1.2-hybrid` |

`ffxConfigure` on an NGX context is logged once and ignored (NGX has no FSR constant overrides). A
`GENERATEREACTIVEMASK` dispatch is sent to the first FidelityFX backend that can create a context; if the table has none, it
returns an error once and logs it. HelixSR has no reactive-mask generator.

### 2.5 History and destroy

- Route change: the router already sets `d->reset = true`; the NGX feature was created for the previous target and is
  re-created when the new target's sizes differ (or kept when they match, with `Reset = 1`).
- Size change within a target: feature re-created, `Reset = 1`.
- A create/evaluate failure marks the backend failed for that router context; the frame falls back to the first FidelityFX
  backend that can run, and the log says why.
- `ffxDestroyContext`: `ngx_target_free` releases the feature (`NVSDK_NGX_D3D12_ReleaseFeature`) and the parameter object
  (`DestroyParameters`). NGX itself is not shut down (the host or OptiScaler may be using it).

## 3. What NGX cannot express

- Infinite far plane (`FFX_UPSCALE_ENABLE_DEPTH_INFINITE`), non-linear colorspace, FSR's debug checking, and the dynamic
  resolution hint have no DLSS create flag.
- FSR's `ffxConfigure` key/values (velocity factor, reactiveness scale, shading-change scale, accumulation) have no NGX
  equivalent and are dropped.
- FSR's reactive-mask generation pass has no NGX equivalent (the input masks themselves are supported).
- FSR's GPU-memory query is answered 0; FSR's provider version is answered with the NGX name.
- FSR's output sharpening (RCAS) is not DLSS's; `Sharpness` is passed, but HelixSR's `helixsr.ini [Sharpening]` is what
  actually configures its sharpener. With `Sharpener = off` (the default and the rkit's setting) there is no sharpening.

## 4. Uncertainties (all `[INFERENCE]` unless marked verified)

- **Jitter and motion vectors**: passed unchanged. Verified from both manuals that FSR and DLSS use the same convention
  (motion towards the previous frame, render pixels with low-res MVs, jitter in render pixels at the render target), and
  from OptiScaler's working FSR2→DLSS bridge (`inputs/FSR2_Dx11.cpp`: `jitterOffset`/`motionVectorScale` → NGX params
  unchanged) and its DLSS→FFX bridge (`upscalers/ffx/FFXFeature_Dx12.cpp`: unchanged). No Y flip, no scale factor.
- **PerfQualityValue**: the timing kit's native HLX DLSS slot always passes `1` (Balanced) and sets the render size
  explicitly. Our mapping follows the ratio (OptiScaler's thresholds), so the hybrid slot's Performance targets pass
  `MaxPerf (0)`. If HelixSR selects a network from `PerfQualityValue`, the hybrid P numbers may differ slightly from the
  HLX DLSS slot's P numbers; if it selects from the explicit sizes, they match. First thing to check in a run.
- **Create + Evaluate on one unsubmitted command list**: the kit submits after `CreateFeature`. We record both on the
  dispatch's list, which preserves order but does not submit in between (we do not own the queue). If HelixSR needs the
  create work submitted first, the first frame fails and the router falls back with a log line. The kit's own DLL has no
  fence wait after create, so this is unlikely to matter.
- **NGX init**: `NVSDK_NGX_D3D12_Init_Ext(0x48454C49 "HELI", temp path, device, 0x15, NULL)`, the kit's exact call. If the
  host (OptiScaler) already initialized HelixSR, a second Init may fail; we log the code and still try the parameter object.
  NGX is never shut down.
- **Parameter object layout**: the MSVC/Itanium vtable order is probed by setting and reading back `Width` (the kit probes
  with its own `HelixSR.Kit.Check` key; HelixSR keeps any parameter it is given, as that kit shows). A HelixSR build that
  rejects arbitrary parameter names before feature creation would fail the probe.
- **HelixSR-specific keys**: `FSR.transparencyAndComposition` is taken from the strings in HelixSR 3.4.1
  (`strings helixsr.dll`), because standard NGX has no T&C input. `ExposureTexture` and
  `DLSS.Input.Bias.Current.Color.Mask` are standard NGX names and are in HelixSR's parameter table too.
- **Barriers**: COMMON is left to D3D12's implicit promotion (the kit's FSR path keeps everything COMMON, so the hybrid
  run's inputs are COMMON). A future HelixSR that requires explicit NON_PIXEL even from COMMON would show debug-layer
  complaints; add COMMON to the transition test if needed.
- **Sharpness**: HelixSR lists `Sharpness` but ships `[Sharpening] Sharpener = off`; whether the per-eval value alone
  enables its sharpener is not verified. The rkit leaves it off.
- **helixsr.ini location**: HelixSR reads its settings next to its DLL; the router loads the DLL by full path from
  `fsr4-hybrid\hlxd-r14\`, so that folder's `helixsr.ini` (and the log) are the ones used.

Sources: DLSS Programming Guide 310.6 (`doc/DLSS_Programming_Guide_Release.pdf` in NVIDIA/DLSS), GPUOpen "AMD FidelityFX
Super Resolution 3.1.6" manual, `nvsdk_ngx_defs.h` parameter names, OptiScaler master (`inputs/FSR2_Dx11.cpp`,
`upscalers/ffx/FFXFeature_Dx12.cpp`), HelixSR 3.4.1's timing kit `windows/helixsr.inc` (`RunNgx`), and the FFX headers in
`build/timing-kit/third_party/ffx`.

## 5. Build and test

```
scripts/build.sh          # native test_core, router DLL, timing kit
```
`test_core` passed on 2026-11-28 with the new `ngx:` cases (kind, folder, routes, empty folder, `..`, quotes). The router DLL
exports the same five `ffx*` entry points.

## 6. The rkit (hybrid slot, HLX DLSS at B/P, lite-lossy at UP)

`build/rkit/`:

```
helixsr-timing.exe, win10-helper.exe     build/timing-kit/out
amd_fidelityfx_loader_dx12.dll           .cache/dl
run-ayaneo.sh, run-proton.sh, pick.py, compare.py, README.md
fsr4_hybrid.ini                          the routes below (also in dlls/hybrid/)
dlls/0-amd-fsr4/                         full-exact (the picture reference)
dlls/lite-lossy/                         the lt15 FSR 4 backend
dlls/hybrid/                             the router DLL + fsr4_hybrid.ini
fsr4-hybrid/lite-lossy/                  the router's lite-lossy backend
fsr4-hybrid/hlxd-r14/helixsr.ini         [Upscaling] DeepReuse = 1:4
fsr4-hybrid/hlxd-r14/helixsr.dll         <-- YOU COPY THIS (not in the rkit)
```

The router finds its backends relative to its own DLL: the kit copies `dlls/hybrid/amd_fidelityfx_upscaler_dx12.dll` into
the kit root for the hybrid run, so the router's folder is the kit root and it loads
`<kit>\fsr4-hybrid\hlxd-r14\helixsr.dll`. **helixsr.dll must go to `fsr4-hybrid/hlxd-r14/helixsr.dll`**, from
`~/HelixSR/v3.4.1/HelixSR/helixsr.dll` on the device (the 3.4.1 release; the rkit's ini is already next to it).

Routes in the rkit: 800/1080/1200 at **B and P → `hlxd-r14`** (NGX, HLX DLSS), at **UP → `lite-lossy`**; `default =
lite-lossy`.

### Device steps

1. Copy the folder: `tar cf - -C build/rkit . | ssh lbosscher@192.168.1.115 'mkdir -p ~/rkit && tar xf - -C ~/rkit'`.
2. On the device: `cp ~/HelixSR/v3.4.1/HelixSR/helixsr.dll ~/rkit/fsr4-hybrid/hlxd-r14/`.
3. AC power, nothing else running. Hybrid slot only (one base pass; `0-amd-fsr4` stays for pictures):
   `cd ~/rkit && mv dlls/lite-lossy /tmp/ && PASSES=base MINUTES=20 bash run-ayaneo.sh`
   (or `bash run-ayaneo.sh` for all three passes with both timed slots).
4. Check `fsr4_hybrid.log` in the kit root after the run:
   - `backend hlxd-r14: ...\fsr4-hybrid\hlxd-r14\helixsr.dll (NGX)`
   - `NGX feature 1130x706 -> 1920x1200, DLSS flags 0x43` (1200p Balanced; the kit's create flags are HDR | AutoExposure,
     so the DLSS flags are 0x1|0x2|0x40 = 0x43)
   - `route 1920x1200 <- 1130x706 (class 2, mode 0): hlxd-r14`
   - at UP: `route ...: lite-lossy`
   - no `NGX create feature`/`NGX evaluate` failures; a failure would show the fallback `... could not run the frame here`.
5. The summary's hybrid rows should then show HLX DLSS's `R|hybrid|HLX DLSS|...` figures at B/P and lite-lossy's at UP, and
   the `X|hybrid|hybrid|...` lines carry the route log. Pictures: the hybrid B/P rows should sit near the HLX DLSS slot's
   distance from `0-amd-fsr4`, UP near lite-lossy's.
6. If B/P rows fall back to lite-lossy: `fsr4_hybrid.log` says whether helixsr.dll was missing, the NGX feature failed, or
   an input was missing. `helixsr.log` next to the DLL (or in `fsr4-hybrid/hlxd-r14/`) has HelixSR's own reason.
