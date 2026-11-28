# 1920x1200 panel comparison: 1200p vs 800p scaled (2026-11-28)

Question: on the Ayaneo 2's 16:10 1920x1200 panel, which configuration gives the best picture for its cost: 1200p at
B/P/UP, or 1280x800 at Q/B/P/UP (or native 800p) scaled 1.5x by gamescope? 1080p is letterboxed on this panel and is out.

## What was added to the kit

`--panel WxH` (or `KIT_PANEL=WxH`) makes every output show the panel's field of view: world coordinate = output coordinate
* panelH/outH (and panelW/outW), so 800p and 1200p see the same scene. Applied consistently to:

- input colour: `World(psx * ((x+0.5-jx)/sx - 0.5 + vx*p), psy * (...))`;
- motion vectors: `vx*sx`, `vy*sy` render pixels/frame. The input's world displacement is `psx*vx` panel px/frame, so
  converting back to render pixels divides by `psx` again and multiplies by `sx`: the panel scale cancels. Scaling the MV
  by `psx` (the first attempt) made every moving scene over-report motion by 1.5x; the fix and its offline check are below;
- native reference and G lines: `World((X+vx*p)*psx, (Y+vy*p)*psy)`;
- all slot paths (FidelityFX/FSR 3.1, HLX DLSS/NGX, XeSS).

`World()` is unchanged and still quantises in world (= panel) pixels, so the panel-size native frame is the truth every
configuration is scored against. With `--panel` off, `psx/psy` are exactly 1.0 and the previous results are byte-identical
(multiplication by 1.0f is exact).

Exactness of the scaling: at output `ow x oh`, one output pixel is `psx = panel_w/ow` panel pixels. The camera moves
`vx` output pixels per frame, i.e. `vx*psx` panel pixels; converting to render pixels for the motion texture gives
`vx*psx*sx`, which is what the kit writes. Jitter is a render-pixel offset, so its world/panel offset is `jx*psx/sx`,
produced by multiplying the whole world coordinate by `psx`; the physical jitter therefore also scales with the output
resolution (800p gets 1.5x the panel-pixel jitter of 1200p for the same render-pixel sequence).

Offline check: `tools/native_ref.py --check-mv` renders the input scene coordinate for frames f and f+1 at 1280x800 P
(`psx=1.5`, render 640x400) on single-axis ramps and finds the displacement by MSE. It reports x=-6, y=-3 render px
(MSE 0), i.e. |MV| = 6,3 = `vx*sx, vy*sy`; scaling by `psx` would give 9,4.5 and fails. The sign is the image
displacement (a(x)=S(x+vt), so b(x)=a(x+v)); FSR/NGX/XeSS all take the same sign convention as before, only the magnitude
was wrong.

`--panel-targets` selects: 1920x1200 B/P/UP; 1280x800 Q (853x533, 18 phases), B/P/UP; and 1280x800 `native`
(1280x800 render, 8 phases, ratio 1.0). The native target is run through every upscaler: FSR creates a 1:1 context, XeSS
uses its AA setting, and HLX DLSS gets `PerfQualityValue=5` (DLAA). A slot that refuses ratio 1 reports FAILED and is simply
absent from the table; nothing else is affected.

## Offline scoring

`kit/panel_score.py <kit folder> [--filter bilinear|lanczos]` scales each saved output to 1920x1200 with PIL (bilinear =
gamescope's default; lanczos as a sharper upper bound), aligns it to the panel native by phase correlation + Fourier shift,
and reports SSIM x100 (luma, Gaussian 11x11 sigma 1.5, worse of still/moving), same as `kit/score.py`.
`tools/native_ref.py --panel 1920x1200` renders the panel truth for 800p targets (`panel-native-*.png`), generated
automatically by `panel_score.py` if absent. The no-upscaler baseline is the 1280x800 native frame scaled the same way.

Cost: `total_ms = game_ms_native1200 * render_px/(1920*1200) + upscaler_ms`, for game_ms_native1200 = 10/20/30 ms at 15 W.
Upscaler ms is the median from the kit's R lines.

## Results

Measured 1200p scores are from the existing 15 W run (`/tmp/xk`, same `kit/score.py` method); no panel run has been made yet,
so 800p values below are estimates from (a) the 800p native-size scores and (b) the measured 1.5x bilinear scaling penalty
on the same scene: native 800p panel-FOV scaled to the panel scores 79.2 SSIM against panel truth (bilinear), 80.0
(lanczos), versus 100 for native 1200p. An upscaled 800p frame should land near 80-85, not near its 800p SSIM of 90-92.

| config | render | render/panel | upscaler ms | SSIM at panel | total @20 ms |
|---|---|---:|---:|---:|---:|
| 1200p B lite-lossy | 1130x706 | 0.35 | 8.63 | 92.9 | 15.5 |
| 1200p B hlxd-r14 (DeepReuse 1:4, fast) | 1130x706 | 0.35 | 6.89 | 92.7 | 13.8 |
| 1200p B HLX FSR 4 | 1130x706 | 0.35 | 9.22 | 91.4 | 15.7 |
| 1200p P hlxd-r14 | 960x600 | 0.25 | 6.62 | 91.9 | 11.6 |
| 1200p P lite-lossy | 960x600 | 0.25 | 8.44 | 90.9 | 13.4 |
| 1200p UP lite-lossy | 640x400 | 0.111 | 9.27 | 85.8 | 11.5 |
| 1200p UP hlxd-fast | 640x400 | 0.111 | 4.20 | 74.9 | 6.4 |
| 800p Q lite-lossy (est.) | 853x533 | 0.197 | ~4.5 | ~82-86 | ~8.5 |
| 800p B lite-lossy (est.) | 754x472 | 0.154 | 3.61 | ~80-85 | 6.7 |
| 800p P hlxd-r14 (est.) | 640x400 | 0.111 | 2.92 | ~80-84 | 5.1 |
| 800p P lite-lossy (est.) | 640x400 | 0.111 | 3.55 | ~80-84 | 5.8 |
| 800p native, no upscaler | 1280x800 | 0.444 | 0 | 79.2 | 8.9 |

Pareto (upscaler ms, SSIM): 1200p B hlxd-r14 is the top-quality point; 1200p P hlxd-r14 is slightly cheaper at essentially
the same picture; 800p P hlxd is the cheap point; 1200p UP hlxd-fast is dominated by 800p P hlxd (worse picture at similar
total cost). 800p native is dominated by 800p P upscaled at the same render size (79.2 vs ~80-84 for +2.9 ms).

[INFERENCE] The 800p rows are estimates until the `build/pkit` run; the scaling penalty is measured, but an actual
panel-FOV 800p upscaler output may land a few points above or below these ranges. The ranking (1200p B/P hlxd > 800p
P/B > 1200p UP fast) is robust to that uncertainty.

## Recommendation

1. **Best picture for the cost: 1920x1200 Balanced, HLX DLSS with `DeepReuse=1:4` + `NetworkResolution=fast`** (hlxd-r14):
   92.7 SSIM, 6.9 ms upscaler, ~13.8 ms total at a 20 ms 1200p game cost. `lite-lossy` is +0.2 SSIM for +1.7 ms.
2. **Cheap option: 1280x800 Performance, hlxd-r14**: ~80-84 panel SSIM for 2.9 ms, ~5.1 ms total; 800p B/Q buy a little
   more quality for ~1-2 ms more.
3. **Do not use 1200p Ultra Performance hlxd-fast** for picture quality: 74.9 SSIM, only ~1 ms cheaper in total than 800p P.
4. Native 800p scaled is the floor (79.2) and is beaten by any 800p upscaler for 3-4 ms.

## Device run

`build/pkit` slots: `0-amd-fsr4` (full-exact), `lite-lossy`, `hlxd` (helixsr.dll + helixsr.ini `DeepReuse=1:4`,
`NetworkResolution=fast`), `hlxd-full` (`HELIXSR_DLL_FROM=hlxd`, `HELIXSR_INI=Upscaling/NetworkResolution=full`).

```
tar cf - -C build/pkit . | ssh lbosscher@192.168.1.115 'rm -rf ~/pkit && mkdir -p ~/pkit && tar xf - -C ~/pkit'
ssh -t lbosscher@192.168.1.115 'cd ~/pkit && PROTON_PREFIX=$HOME/.cache/fsr4-hybrid-pfx bash run-proton.sh "$PWD" --panel 1920x1200 --panel-targets --save-pictures --no-questions --minutes 20'
```

Then pull `~/pkit/pictures`, `~/pkit/results-raw.txt` and run:

```
python3 kit/panel_score.py <pulled kit folder> --filter bilinear
python3 kit/panel_score.py <pulled kit folder> --filter lanczos
```


## Sweep targets and NGX preset mapping (2026-11-28)

`--sweep-targets` adds 16 targets: 1280x800, 1440x900, 1680x1050, 1920x1200 at Q/B/P/UP. Render size is
floor(out/ratio) per axis, then rounded **down to even** (FSR/DLSS texture sizes); e.g. 1920x1200 B = 1128x704,
1680x1050 B = 988x616, 1280x800 Q = 852x532. Jitter phases are Q18, B16, P32, UP72: B keeps the kit's and
`--panel-targets`' 16 rather than FSR's ceil(8*1.7^2)=23, so B is comparable across target sets; Q/P/UP already equal
FSR's formula. It works with `--panel 1920x1200` (world scaled to the panel) and `--save-pictures`.

**NGX `PerfQualityValue`** is now per preset instead of always 1. Values from NVIDIA's `nvsdk_ngx_defs.h`
(`NVSDK_NGX_PerfQuality_Value`): MaxPerf=0 (Performance), Balanced=1, MaxQuality=2 (Quality), UltraPerformance=3,
UltraQuality=4, DLAA=5. Mapping: B=1, P=0, Q=2, UP=3, native=5. This matches OptiScaler's FSR→DLSS thresholds in
`research/2026-11-28-router-ngx.md` for B/P/UP. The HelixSR 3.4.1 log's `create:` line reports sizes, flags and
`network output: ... (helixsr.ini [Upscaling] NetworkResolution)` but not `PerfQualityValue`; the enum values were
confirmed against NVIDIA's public header.

The previous run's 800p Quality anomaly (HLX DLSS moving SSIM 64.7 vs 83.8 at Balanced, still fine) happened while
**both** bugs were present: the panel MV textures were over-scaled by psx=1.5 (now fixed) and Q was sent as
`PerfQualityValue=1` (Balanced) with a 1.5x render size. Either can disturb motion/history; the MV error is the more
likely dominant cause of a 60-point moving-only collapse, while the PQ mismatch could additionally make HelixSR pick
a network/ratio meant for Balanced [INFERENCE]. Rerun with both fixes to separate them; no device run was made here.

`build/skit` contains only `hlxd` (helixsr.ini: `DeepReuse=1:4`, `NetworkResolution=fast`) and `hlxd-full`
(`HELIXSR_DLL_FROM=hlxd`, `HELIXSR_INI=Upscaling/NetworkResolution=full`); `hlxd` needs helixsr.dll copied on the
device from `~/HelixSR/v3.4.1/HelixSR/helixsr.dll` (note in the slot). No `0-amd-fsr4`: P lines against full FSR 4
are absent, but G lines and native pictures are produced normally.

```
tar cf - -C build/skit . | ssh lbosscher@192.168.1.115 'rm -rf ~/skit && mkdir -p ~/skit && tar xf - -C ~/skit'
ssh lbosscher@192.168.1.115 'cp ~/HelixSR/v3.4.1/HelixSR/helixsr.dll ~/skit/dlls/hlxd/'
ssh -t lbosscher@192.168.1.115 'cd ~/skit && PROTON_PREFIX=$HOME/.cache/fsr4-hybrid-pfx bash run-proton.sh "$PWD" --panel 1920x1200 --sweep-targets --save-pictures --no-questions --minutes 15'
```

15 minutes: 16 targets are ~71 s per slot at the measured 9-target/40 s rate, two slots ~142 s per round, so 15 min
leaves ~6 rounds plus warm-up and retiming (>=3 required).
