# Kit ground truth: native reference (G lines) and picture export (2026-11-28)

Follow-up to `2026-11-28-kit-xess-fsr31.md`. P lines compare every slot with `0-amd-fsr4` (full FSR 4); that is a within-family
reference, not truth. The kit now also compares each slot's last frame with its own synthetic scene rendered natively at the
output size, and can export the compared frames as PNG.

## What the kit actually feeds and fingerprints

For a target `ow x oh`, render size `rw x rh`, scale `sx = rw/ow`, `sy = rh/oh`, and jitter phase `p` (frame index modulo the
target's phase count), the input color for render pixel `(x,y)` is:

```
World((x + 0.5 - jx[p]) / sx - 0.5 + vx*p,
      (y + 0.5 - jy[p]) / sy - 0.5 + vy*p)
```

with `(vx,vy)` = `(0,0)` for the still scene and `(12,6)` output pixels/frame for the moving one, `jx/jy` the Halton jitter in
`[-0.5,0.5]` render pixels. The kit fingerprints the frame after `WARM + TIMED = 240` frames, i.e. frame index 239, phase
`p = 239 % phases` (`phases` = 16 / 32 / 72 for B / P / UP on `--handheld`). The scene repeats every `phases` frames because
the camera shift is `vx*p`, not `vx*frame`; choosing `p = 239 % phases` is therefore exact, not an approximation.

With `sx = 1` (output-sized render) and zero jitter, the input samples `World(x, y)`; the camera pan adds `vx*p`. A correct
upscaler's output at output pixel `(X,Y)` should therefore show:

```
native(X,Y) = World(X + vx*p, Y + vy*p)
```

The kit's convention has integer pixel positions, not half-integer centres (the `-0.5` after the `/sx` in the input formula is
what removes the half-pixel offset). The native reference is generated exactly with that formula at `ow x oh`; no depth,
motion or jitter is needed because it is the ideal image, not another upscaler input.

Why output-size native is sound rather than supersampled: `World` is an analytic, band-limited-ish procedural function (soft
gradients, 2-pixel lines, 6-pixel texture cells), so it can be evaluated at any resolution. Rendering it directly at the
output size is the ground truth for that target; supersampling the native image would only add anti-aliasing that the upscalers
are not asked to reproduce, and would move the reference away from the scene the inputs describe. (If the generator were
sample-limited or had features below an output pixel, supersampling at 2x/4x and box-filtering would be the nearest sound
alternative; that is not the case here.)

## G lines

`CompareNative` is called from `HashOutput` with the same mapped frame the P lines use. It renders the native image with the
same `World`/half-float/display-LUT path (`Half` then the same 2.2-gamma 8-bit LUT), then reports:

```
G|<slot>|<version>|<target>|<still|moving>|<dB vs native, -1 = identical>|<share of values more than 1 of 255 off>|<largest difference>
```

Exactly the P line without its `<reference>` field, as required by `kit/table.py`. dB is `10*log10(255^2 / MSE)` over the
three 8-bit channels; `-1` means bit-identical at display precision. It is emitted for every successful run of every slot type
(FidelityFX, HLX DLSS, XeSS). The summary puts it after the fingerprint, e.g.
`[native 31.2 dB, 7.41% of values more than 1 of 255 off, largest 39]`.

Line ordering is P/G before R, as before; `Collect` now buffers the per-slot G lines and attaches them after the R rows are
read (the plain `G|<gpu>` line is still recognised by having no further `|`).

## Picture export

`--save-pictures` at the top level (or `KIT_SAVE_PICTURES=1` in a slot's `kit-env.txt`) makes the child write the compared
frame after `HashOutput`:

```
pictures/<target>/<slot>-<still|moving>.png
pictures/<target>/native-<still|moving>.png     once per target
```

Target and slot names are sanitised: characters outside `[A-Za-z0-9._-]` become `_`, so `1920x1200 B` is
`pictures/1920x1200_B/`. PNGs are 8-bit RGB, full output size, written with miniz's zlib stream (IHDR/IDAT/IEND, filter 0);
a 1920x1200 frame is roughly 1-5 MB depending on content, so four slots x nine targets x two scenes plus 18 native frames is
a few hundred MB. The native file is written once and skipped if it already exists; slot files are overwritten by later runs.

## Verification and limits

- Patch regenerated; `scripts/bootstrap.sh` + `scripts/build.sh` build both exes on this host.
- `build/xkit` rebuilt with the new exes and slots `0-amd-fsr4`, `lite-lossy`, `fsr31`, `xess`.
- No device run and no GPU render here: the G dB values, XeSS output and PNG contents are unverified on hardware
  [INFERENCE]. The native formula is derived from the input generator, not measured against a renderer.
- XeSS/FSR 3.1/HLX DLSS legitimately differ from FSR 4; a G line lower than the P line means the slot is farther from the
  scene than from FSR 4, not that the P measurement is wrong. Both are reported.
- `World` values are in `[0,1]`; the display LUT clamps above 1, so HDR highlights that an upscaler might create are clipped
  the same way in native and output comparisons.
- The native frame is the converged/current-frame truth; a temporal upscaler's last frame may still carry history. That is the
  intended measurement (what the screen would show at that frame), not a per-frame convergence test.

## Device command

```
tar cf - -C build/xkit . | ssh lbosscher@192.168.1.115 'rm -rf ~/xkit && mkdir -p ~/xkit && tar xf - -C ~/xkit'
ssh -t lbosscher@192.168.1.115 'cd ~/xkit && PASSES="base" MINUTES=40 bash run-ayaneo.sh --save-pictures'
```

Without `--save-pictures` the G lines are still produced; the flag only adds the PNGs.

## Alignment investigation (2026-11-28, device PNGs)

The device run showed the native frame about 0.4 px left/up of full FSR 4. The analytic derivation from the kit's own
generator does **not** give 0.4:

- Input texel `x` stores `World((x+0.5-jx)/sx - 0.5 + vx*p)`, i.e. render texel centre `x+0.5` is scene coordinate
  `(x+0.5)/sx - 0.5`.
- FSR maps output pixel centre `X+0.5` to render centre `(X+0.5)*sx`; substituting gives scene `X + vx*p` (jitter removed by
  the upscaler). So the analytic native is exactly `World(X + vx*p, Y + vy*p)`, which is what the kit already emits.
- The moving scene's phase is current-frame `p = 239 % phases`; `p-1` would move it by a whole 12/6 px, so the phase and
  motion-vector sign are right.

Why measurement says 0.4: `World()` quantises its texture and lines to integer coordinates (`(uint32_t)(wx/6)`,
`(uint32_t)wx % 24`, ...). A point sample at a fractional coordinate therefore snaps features by 0 or 1 whole pixel; there is
no coordinate `X+d` that moves the quantised image by 0.4 px. Measured on `/tmp/xk` with `skimage.registration.phase_cross_correlation`
(upsample 100, 192-px period unwrapped), see `tools/native_ref.py`:

| native | still dx,dy | still SSIM | moving dx,dy | moving SSIM |
|---|---|---|---|---|
| current `World(X,Y)` | -0.34, -0.34 | 0.825 | -0.49, -0.32 | 0.819 |
| `World(X+0.5,Y+0.5)` (pixel-centre candidate) | -0.62, -0.61 | 0.642 | -0.73, -0.57 | 0.628 |
| `World(X-0.5,Y-0.5)` | +0.38, +0.33 | 0.832 | +0.27, +0.41 | 0.855 |
| bilinear `X-0.4` (forbidden calibration) | ~+0.12, +0.08 | (blurred) | ~+0.05, +0.15 | (blurred) |

`tools/native_ref.py <kit folder>` is a faithful stdlib-only port of `World`/`Half`/LUT, using one 192x192 tile. On the device
PNGs it reproduces the kit's `native-still.png` and `native-moving.png` **bit for bit** (mean abs difference 0, max 0) for
1280x800 B. It takes `--shift DX,DY` for experiments and `--out`/`--only`; default is the current analytic convention.

Conclusion `[INFERENCE]`: the 0.4 px is FSR 4's filter/quantisation bias against this pixel-quantised synthetic scene, not a
native pixel-centre or motion-phase error. Getting the phase residual under 0.1 requires either (a) bilinear/area resampling
of native (blurs the truth and makes FSR 4 the reference again, rejected), or (b) making `World()` continuous and regenerating
*all* inputs and outputs (invalidates the current device data). Neither is a safe scoring-time fix. Recommendation: keep the
analytic native, report the 0.4 px as a known FSR 4 bias, or make `World()` continuous in a future kit and rerun every slot.
