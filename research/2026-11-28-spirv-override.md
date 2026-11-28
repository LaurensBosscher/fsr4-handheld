# SPIR-V overrides for lt15 under vkd3d-proton (Ayaneo 2, 2026-11-28)

Games call FSR 4 through the DX12 DLL; under Proton, vkd3d-proton translates each DXIL shader to SPIR-V. With
`VKD3D_SHADER_OVERRIDE=<dir>`, vkd3d-proton uses `<dir>/<hash>.spv` in place of its own translation of the shader with that
hash (vkd3d-proton README, "VKD3D_SHADER_OVERRIDE"; the overrides project started out shipping SPIR-V this way:
third_party/overrides/docs/linux.md). This route keeps lt15's DLL (its frame skipping and code patches) and lets us replace
the hot shaders with hand-tuned SPIR-V, for every size class, without the DXIL->SPIR-V translation (the overrides project
measured the postpass at 0.67 ms translated vs 0.60 ms hand-written SPIR-V at 4K).

## Dump

Kit on the Ayaneo, lt15 (`dlls\lite-lossy`), the nine handheld targets once:

```
VKD3D_SHADER_DUMP_PATH='Z:/home/lbosscher/.cache/fsr4-dump-lt15' ./run-proton.sh <kit> --run lite-lossy dump-raw.txt quick handheld
```

26 shaders (each `<hash>.dxil` + `<hash>.spv`, plus 7 root signatures), kept in `.cache/spv/lt15-dump` (AMD-derived code:
not in git). The hash is vkd3d-proton's hash of the DXIL the DLL hands it, so it changes whenever a DLL variant changes
that shader: SPIR-V overrides are made against one DLL.

| Pass | Shaders (hash prefix) | DXIL / SPIR-V bytes |
|---|---|---|
| prepass | 10e44bb0, de624273 | 85 880 / 169 196 |
| pass1 | 33afe23b, 42f1c2e1, a6a834bd, ff86c76d | ~46 000 / 138 692-140 612 |
| pass2 | 57b9288d, a7fc8d7b, a2aa8f94, b805fe59 | 70 364-73 444 / 205 444-210 244 |
| pass3 | 1cdf881c, 454fc9d0, 9503c044, e79a4d11 | ~22 600 / 81 828-82 180 |
| postpass | 3d144852 (class 2, B/P), 870ce77a, a4beb78f, e8683193 | ~340 000 / ~602 000 |
| small helpers (border / clear / copy) | 1166ef0f, 43c4752f, 45665998, 542dcc87, 996136f0, a67bd560, a93776f3, b2297ef9 | 2 000-15 000 |

The postpass is by far the largest shader (600 KB of SPIR-V): lt15's frame-skip rules live there.

## Identity and positive control

| Run | Pictures vs plain lt15 | Upscaler time |
|---|---|---|
| override dir = vkd3d's own 26 `.spv` | identical on all 18 (9 targets x still/moving) | within the spread of three plain runs |
| `3d144852.spv` replaced by `870ce77a.spv` (another postpass version) | changed on exactly 4: 1920x1200 B and P, still and moving; the other 14 identical | - |

So the override path is live in Proton Experimental's vkd3d-proton on this device, and `3d144852` is the class-2 (1200p)
Balanced/Performance postpass, as the size-class analysis predicts (1920x1200 is class 2; Ultra Performance has its own
postpass versions).

## Per-pass cost (empty-pass overrides, 15 W)

Each pass group replaced by SPIR-V with an empty `main` (all declarations kept, `spirv-val` clean;
`.cache/spv/null/<group>`), two cycles of `--run lite-lossy quick handheld` with plain runs around them; the time saved
is the pass's cost. Raw: results/2026-11-28-ayaneo/null-pass. Approximate: an empty pass also changes what the others do
(an empty prepass upsets the skip decisions, so the sums exceed the totals by up to 1.5 ms at Ultra Performance).

| target | lt15 ms | prepass | pass1 | pass2 | pass3 | postpass | helpers |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1280x800 B | 3.59 | 0.84 | 0.34 | 0.08 | 0.27 | 2.10 | 0.32 |
| 1280x800 P | 3.52 | 0.75 | 0.37 | 0.20 | 0.21 | 1.99 | 0.45 |
| 1280x800 UP | 3.85 | 1.08 | 0.54 | 0.17 | 0.24 | 1.62 | 0.36 |
| 1920x1080 B | 7.69 | 2.14 | 1.01 | 0.47 | 0.68 | 3.50 | 0.64 |
| 1920x1080 P | 7.46 | 1.78 | 0.89 | 0.21 | 0.48 | 3.41 | 0.64 |
| 1920x1080 UP | 8.37 | 2.63 | 1.66 | 0.55 | 0.83 | 3.45 | 0.72 |
| 1920x1200 B | 8.46 | 2.13 | 1.02 | 0.26 | 0.86 | 3.59 | 0.54 |
| 1920x1200 P | 8.37 | 1.99 | 1.16 | 0.24 | 1.02 | 3.80 | 0.54 |
| 1920x1200 UP | 9.26 | 2.97 | 1.83 | 0.54 | 0.94 | 3.76 | 0.75 |

The postpass is the largest single cost: about 55% of the frame at 800p and 45% at 1080p/1200p. Then the prepass (about
25%), the three network passes together (15-25%) and the small helper dispatches (7-10%). At Ultra Performance the
prepass and network costs rise by 0.5-0.8 ms: the model runs on two frames in three there (the `upskip` variant's target).

## What RADV makes of it (`RADV_DEBUG=shaderstats`, caches off)

Raw: results/2026-11-28-ayaneo/opt-stats/console-stats.txt (601 compiles, 49 distinct). Pass names inferred from count
and shape (4 postpass versions etc.):

| Shader | Versions | Code | VGPRs | LDS | Waves/SIMD |
|---|---:|---:|---:|---:|---:|
| postpass | 4 | **88 KB** | 128 | 27 KB | 8 |
| prepass / pass2 | 4 | 17-21 KB | 48-80 | 0 | 12-20 |
| pass1 | 4 | 16-17 KB | **168** | 2 KB | **6** |

No spills anywhere. The postpass is fully unrolled (1 loop, 5 808 `OpSDot` + 7 580 `OpIAdd` per thread in vkd3d's
SPIR-V, against Decky's postpass: 24 loops, 428 `OpSDot`, subgroup shuffles): it carries the network's last layer with
the weights inlined, and its 88 KB of code is nearly three times RDNA2's 32 KB instruction cache per WGP. pass1 is held at
6 waves by 168 VGPRs.

## `spirv-opt -O` on vkd3d's SPIR-V

All 26 modules through `spirv-opt -O` (valid), two alternating cycles against plain lt15: no speed change (within
+-2%), and every picture changes (deterministically: both cycles give the same new hashes), so it reassociates or folds
something vkd3d kept exact. Dropped.

## Next

1. **Re-roll the postpass** (the 45-55% pass): its last network layer as a loop over the weights held in a constant array
   (RADV places shader constant data next to the code and reads it with scalar loads, so the weights stay uniform per
   wave: Decky's "weights per wave in scalar registers"), keeping lt15's skip rules as they are. Goal: code well under
   32 KB, picture identical to lt15. Class 2 by substituting the class literals (research/2026-11-28-decky-spirv.md §5).
2. **pass1 register pressure** (168 VGPRs, 6 waves).
3. Decky's prepass layout (q4b: 64-lane groups over 8x4 blocks) on lt15's prepass.

Time each with `VKD3D_SHADER_OVERRIDE` on the kit's `--run`; identical pictures expected for 1 and 2.
