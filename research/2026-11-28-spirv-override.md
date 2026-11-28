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

## Next

Port the per-frame-cost techniques (DeckyUpscaler's prepass/postpass rewrites, research/2026-11-28-decky-spirv.md) into
these modules, class 1 (800p, 1080p) and class 2 (1200p), and time them with `VKD3D_SHADER_OVERRIDE` on the kit's `--run`.
