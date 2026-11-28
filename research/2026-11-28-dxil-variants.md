# DXIL-level lt15 variants — `rhu`, `hist1`, `upskip`, `rhu+hist1`

Base: the released `4.1.2l-lossy-igpu-r2-cyboman` (`lt15`) and its recovered replacement set
`.cache/lt15/set` (198 DXIL containers, `dll/recover_set.py`). Everything here is a shader-level rewrite of that set,
repatched onto the released DLL with `tools/repatch.py --name 4.1.2l-ayn-<variant>` (lt15's own `.text` patches are kept).
Build: `scripts/build_variants.sh`; outputs in `build/variants/<name>/` (gitignored).

## Toolchain and round trip

`tools/dxil/env.sh` builds `build/dxil/dxilasm` (`third_party/overrides/windows/tools/dxilasm.cpp`) against
`.cache/dl/dxc/lib/libdxcompiler.so`; `tools/dxil/dxil.sh disasm|asm` wraps `dxc -dumpbin` and the assembler.
An unchanged shader round-trips byte for byte (e.g. `5b67737e…`, 117460 bytes, same container hash), and every produced
shader was read back with `dxc -dumpbin` after assembly; the assembler also runs DXC's validator (`dxilasm.cpp:24-46`).

## What lt15's set actually contains (needed to read the variant counts)

* 90 prepass, 48 postpass, 60 model-pass replacements (12 pass names × 3 output-size classes × 2 model weights where used).
* **Only passes 1, 2 and 4 are real.** The other 42 model-pass replacements (passes 3, 5–9, 10, 11 and 12, all six pass-11
  versions included) are 1944-byte containers whose body is `define void @main() { ret void }` — lt15 stubs them out
  because the Lite network does not use them. They contain no `ashr i32` at all.
* **Frame skip covers output-size classes 1 and 2 only.** 60 prepass and 32 postpass replacements carry the skip mark
  (`0x5A17C0DE` / `0x0A110E57` = 1511506142 / 168889943) and the skipblend code; the 30 class-3 (61472) prepass and the
  16 class-3 postpass replacements do not (class-3 postpasses: 5 `textureLoad.f16`, ~60 KB, no `%sb.`/`%ss.` code).
  Class row bytes stay 15392 / 30752 / 61472 (`research/2026-11-28-decky-on-lt15.md` §3); 1280×800 and 1920×1080 use
  class 1, 1920×1200 uses class 2, so every target size is covered by all variants.
* Model-pass classes were identified from the level-1 row stride in the IR, e.g. pass 2: class 1 `7712 → 15392`,
  class 2 `15392 → 30752`, class 3 `30752 → 61472` (bounds 479×269 / 959×539 / 1919×1079).

## `rhu` — rounding halves up in the Lite network

`third_party/overrides/research/lossy/wround_dxil.py` applied to every model-pass replacement it matches:
**18 shaders of 60**, i.e. all six versions (3 classes × 2 weights) of passes 1, 2 and 4:

| Pass | Shaders | Roundings per shader | Roundings total |
|---|---|---|---|
| pass 1 | 6 | 24 | 144 |
| pass 2 | 6 | 32 | 192 |
| pass 4 | 6 | 20 | 120 |
| **total** | **18** | | **456** (152 per size class) |

The tool did not match the other 42 model-pass files because lt15 replaced them with empty shaders (above); there is no
rounding in them to change, at any size class or model weight. That is the complete reason — not a different IR shape.

Exact change (pass 1, class 2, one of 24):

```llvm
; before: halves to the even neighbour
  %mt2.1.n = add i32 %mt2.1.a, %1929      ; x + (h-1), h = 32
  %mt2.1.e = and i32 %mt2.1.q, 1          ; (x >> 6) & 1
  %mt2.1.h = add i32 %mt2.1.n, 31
  %mt2.1.g = add i32 %mt2.1.h, %mt2.1.e
; after: halves up
  %mt2.1.g = add i32 %mt2.1.n, 32
```

The unused parity chain is left in place; the driver removes it (`wround_dxil.py:1-10`).

Expected: −0.6/−0.3/−0.5% on RX 6800 XT, −0.2/−0.1/−0.3% on RX 6900 XT, −0.2/+0.0/−0.1% on 780M at 1080p/1440p/4K,
picture "no measurable change" on four clips (`third_party/overrides/docs/deckyupscaler.md:166`); tested there as lt83/lt85,
not in any release (`timing-kit/windows/README.txt:216-219`).

## `hist1` — one history fetch instead of the postpass's nine

`tools/dxil/hist1_dxil.py`, applied to **32 postpass shaders** (classes 1 and 2 × 2 model weights × 8 exposure/colour-space
setups; `docs/variants.md:28-40`). Each has four pixel paths (`mp.C00/C10/C01/C11`); each path read the history texture
(`%6`, `Texture2D<half,3>`) at the eight neighbours plus the centre:

```llvm
  %ss.0.0x0 = add i32 %2132, -1                       ; 3x3 window, j = 0..8
  %ss.0.0f  = call %dx.types.ResRet.f16 @dx.op.textureLoad.f16(i32 66, %dx.types.Handle %6, …)
  %ss.0.1n0 = call float @dx.op.binary.f32(i32 36, float %ss.0.0v0, float %ss.0.1v0)   ; running FMIN
  %ss.0.1m0 = call float @dx.op.binary.f32(i32 35, float %ss.0.0v0, float %ss.0.1v0)   ; running FMAX
  …
  %ss.0.8n0 / %ss.0.8m0                               ; the 3x3 min / max the sample test uses
```

After the rewrite only the centre fetch (`%ss.0.4f`, offset 0,0) remains and `%ss.0.8n{0,1,2}` / `%ss.0.8m{0,1,2}` are
aliases of its three values: **8 fetches removed per path, 32 per shader** (131 → 99 `textureLoad.f16`). The nearest
new sample (`%ss.*.svh*`, from the shared colour taps) and every other skipblend rule are untouched. This is the
`SB_SAMPLE` range of `skipblend_dxil.py:297-399`: "the nearest new sample lies outside the range of the 3×3 history pixels
around the pixel by more than SB_SAMPLE × range + SB_SAMPLEABS".

Why one fetch is the "bilinear" fetch here: the history is read at integer output coordinates and D3D12 `textureLoad`
is unfiltered; the postpass binds no sampler (only `createHandle` i8 0/1/2 — SRV/UAV/CBV), so a hardware-filtered fetch
cannot be expressed without changing AMD's descriptor table. A bilinear fetch at a texel centre returns that texel, so
the single centre `textureLoad` is exactly what Decky's linear sampler returns at this coordinate [INFERENCE on
Decky's coordinate; the integer coordinate and the missing sampler are facts in the IR]. The 16 class-3 postpasses have
no nine-sample code (they are not the skip form), so nothing was replaced there.

Expected: −2.4/−2.5/−1.0% (RX 6800 XT), −2.1/−1.6/+0.3% (RX 6900 XT), −1.8/−2.1/−1.7% (780M); picture 0.2–2.6 dB
further/softer (`docs/deckyupscaler.md:167`, lt84/lt85). Note the rewrite turns the range gate into a point comparison
(|nearest new sample − history centre| > 0.05), so the direction of the picture change is not guaranteed to equal
lt84's; it must be checked on the device against lt15's baseline.

## `upskip` — Ultra Performance skips like Balanced/Performance

The rule lives in shader code, in the frame-skip prepass (`research/frame-skip/frameskip_dxil.py`, `FS_UP=-0.1666667`,
`docs/frame-pacing.md:150-160`):

```llvm
  %fs.upj  = extractvalue %dx.types.CBufRet.i32 %fs.c1, 3   ; jitter y bits
  %fs.upg  = icmp ugt i32 %fs.upm, 1042983597               ; |y| > 1/6
  %fs.uplt = and i1 %fs.ups, %fs.upg                        ; y < -1/6
  %fs.upok = xor i1 %fs.uplt, true
  %fs.upor = or i1 %fs.big, %fs.upok                        ; big: render >= half the output width
  %fs.k1   = and i1 %fs.neg, %fs.upor
```

`tools/dxil/upskip_dxil.py` changes the one line to `%fs.upor = or i1 %fs.big, true`, so `%fs.k1 = %fs.neg`: skip by
the jitter's sign alone, in every preset (identical to B/P, where `big` was already true). **60 prepass shaders** changed
(classes 1 and 2); the 30 class-3 prepasses carry no skip code. No DLL `.text` patch is needed — the rule is shader code,
not AMD's dispatch logic.

Expected: UP runs the model on about two frames in three instead of every other one (`docs/frame-pacing.md:156-157`,
`docs/exact-vs-lossy.md:49,326`); plain alternation removes one model run in six, ≈0.4 ms at 1080p if a run is ≈2.6 ms
[INFERENCE, `research/2026-11-28-decky-on-lt15.md` §3/§4]. It gives up the thin-vertical-line protection the extra runs
were added for (`research/frame-skip/README.md:2145-2172`) and is UP-only in effect, not in code.

## `rhu-hist1` — the two shader rewrites together

18 + 32 = **50 shaders** changed (all model passes and all skip-form postpasses). The tools touch disjoint shader sets.

## Build and checks

```
scripts/build_variants.sh              # all four; or: scripts/build_variants.sh hist1
```

Per variant the script copies `.cache/lt15/set`, rewrites the matching shaders, assembles each with dxilasm, runs
`tools/repatch.py --name 4.1.2l-ayn-<name>`, then `dll/recover_set.py` on the result and diffs the recovered set against
lt15's: **exactly the intended shaders may differ** (the script fails otherwise; `build/variants/<name>/work/set.diff`).
Names: `4.1.2l-ayn-rhu`, `4.1.2l-ayn-hist1`, `4.1.2l-ayn-upskip`, `4.1.2l-ayn-rhu-hist1` (≤29 characters, checked).
`build/variants/<name>/manifest.txt` has the per-category counts.

## Infeasible / not attempted

* A single hardware-filtered (bilinear) history fetch: needs a sampler in the postpass's descriptor table, which AMD's
  DLL does not bind; the centre `textureLoad` at the integer coordinate is the equivalent (see `hist1`).
* A UP-*only* prepass variant would need two DLLs or a dispatch change: the same prepass serves all presets and decides
  by render size (`%fs.big`). The change is a no-op for B/P, so one variant suffices.
* The speed and picture expectations above are the overrides project's measurements; this repo's own Ayaneo figures are
  in the results section below.

## Results on the Ayaneo 2 (2026-11-28, 15 W, 20-minute pass, medians of 12 runs)

Kit `build/vkit`: lt15 in the reference slot (`0-amd-fsr4`), so the picture figures are distances **from lt15**, not from
full FSR 4. Raw: results/2026-11-28-ayaneo/variants-15w-raw.txt.

| target | lt15 | hist1 | rhu | rhu-hist1 | upskip |
|---|---:|---:|---:|---:|---:|
| 1280x800 B | 3.638 | 3.595 | 3.589 | 3.562 | 3.618 |
| 1280x800 P | 3.487 | 3.510 | 3.498 | 3.463 | 3.488 |
| 1280x800 UP | 3.890 | 3.858 | 3.777 | 3.836 | 3.777 |
| 1920x1080 B | 7.742 | 7.716 | 7.705 | 7.627 | 7.681 |
| 1920x1080 P | 7.570 | 7.608 | 7.515 | 7.395 | 7.606 |
| 1920x1080 UP | 8.406 | 8.418 | 8.288 | 8.325 | 8.376 |
| 1920x1200 B | 8.818 | 8.729 | 8.764 | 8.714 | 8.796 |
| 1920x1200 P | 8.517 | 8.538 | 8.495 | 8.571 | 8.602 |
| 1920x1200 UP | 9.403 | 9.348 | 9.393 | 9.341 | **8.549** |

Picture distance from lt15 (dB, still / moving): `rhu` 60-62 / 42-51 everywhere (barely visible); `hist1` 29-36 / 30-36
(a large change: lt15 itself is ~37 dB from full FSR 4); `upskip` identical to lt15 at every target except 1920x1200 UP
(55.6 / 32.9).

- `rhu` and `hist1`: no gain beyond the run-to-run spread (about +-2% at 15 W). `hist1` is not Decky's change: a centre
  read collapses the 3x3 range the skip test compares against, so it changes the picture a lot for nothing. Both dropped.
- `upskip`: the extra-run rule only fires at 1920x1200 UP (the `%fs.big` render-size test; 640x360 and 428x268 renders
  do not pass it), so only that target changes: 9% faster, with a visible change in motion. Whether that is acceptable
  needs a run against full FSR 4 (and against hlx, the current 1200-UP route).
