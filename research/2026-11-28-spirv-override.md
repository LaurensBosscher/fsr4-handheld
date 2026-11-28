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

## Next

Port the per-frame-cost techniques (DeckyUpscaler's prepass/postpass rewrites, research/2026-11-28-decky-spirv.md) into
these modules, class 1 (800p, 1080p) and class 2 (1200p), and time them with `VKD3D_SHADER_OVERRIDE` on the kit's `--run`.
