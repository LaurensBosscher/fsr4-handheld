# DeckyUpscaler v0.2.1's SPIR-V packs: contents, techniques, and what a 1200p port takes

Scope: `.cache/dl/ovrkit/fsr4-timing-kit-linux/deckyupscaler/` — `fsr4_shaders.bin`, `fsr4_shaders_dot2.bin`,
`amd_fidelityfx_upscaler_vk.dll` (AMD FSR SDK 2.4.0, FSR 4.1.2 **Lite**, Vulkan), and the `du*` measuring packs from the
same kit. New tool: `tools/duspack.py` (list / unpack / pack, round trip byte-identical on both shipped packs). Scratch
work (AMD modules, disassembly, class-2 candidates) is in `.cache/decky/`, not in git.

All SPIR-V facts below were read from the binaries with SPIRV-Tools 2025.1 (`.cache/tools/root/usr/bin`) and, for
`OpFDot2MixAcc32VALVE`, 2026.4 (`.cache/tools/spirv-2026.4/bin`); module statistics come from a small parser in
`.cache/decky/spvparse.py` (entry point, `LocalSize`, descriptors, literal constants, opcode histogram).

---

## 1. Pack format and tool

```
u8[8]  "DUSPACK1"
u32    module count                      13 (fsr4_shaders.bin), 7 (fsr4_shaders_dot2.bin)
per module:
  u8[8]  key                             the AMD module the entry replaces (see §3)
  u32    size in 32-bit words            not bytes
  u32[]  SPIR-V module
```

`tools/duspack.py`:

```
tools/duspack.py list   <pack.bin>
tools/duspack.py unpack <pack.bin> <dir>     # <key>.spv per module + pack.order
tools/duspack.py pack   <dir> <pack.bin>     # reads pack.order; byte-identical to the input
```

Verified: unpacking and repacking both shipped packs reproduces the originals byte for byte (`cmp` clean). `pack.order`
exists because the container's order is not sorted by key, and byte identity needs the original order.

Shipped pack sizes (bytes, not words):

| key | bytes | pack |
|---|---|---|
| `72b5c322ea64071d` | 71 780 | both (dot2: 60 116) |
| `e023d90527635d1e` | 103 312 | main |
| `5a14261f2cdf4235` | 115 336 | main |
| `7d1995584c24ec5a` | 65 636 | both (dot2: 53 972) |
| `429d09563f2929a7` | 71 780 | both (dot2: 60 116) |
| `d3b29b8b1ac754ab` | 71 404 | both (dot2: 59 740) |
| `d7a49067ca57e2c3` | 49 592 | main only |
| `93ac688ccb4692c9` | 71 404 | both (dot2: 59 740) |
| `824b0ac354be09dc` | 86 560 | main only |
| `50abd99d0e57f4e1` | 114 280 | main only |
| `928677189c0fe4e3` | 65 260 | both (dot2: 53 596) |
| `44f5911b89cbdee6` | 107 512 | main only |
| `0000000000000000` | 240 | both — an empty 60-word module (no entry point); a terminator/placeholder, not a shader |

---

## 2. AMD stores its Vulkan shaders as `FXZF` + zlib, not as raw SPIR-V

The VK DLL contains **no SPIR-V magic** anywhere: 34 MB of `.rdata` (0x11c600..0x21b7a00) is compressed blobs. Format,
found by following the pointer table at the end of `.rdata`:

```
u8[4]  "FXZF"
u32    uncompressed size
u8[]   zlib stream (0x78da), decompresses to a SPIR-V module whose size equals the u32
```

Extraction: 1 778 modules, all valid SPIR-V 1.5 from `Google spiregg` (DXC's SPIR-V backend), plus four glslang/`main`
modules and 380 `CS` modules from the SDK's other shaders. A scratch scanner (`FXZF` magic, zlib, size check) is in
`.cache/decky/extract.py`; the modules themselves live in `.cache/decky/amd/` (gitignored, AMD-derived).

Inventory by entry point (`OpEntryPoint` name; every FSR shader uses the pass name as its entry point):

| entry point | modules | `LocalSize` observed | class literals present |
|---|---|---|---|
| `fsr4_model_v07_fp8_no_scale_prepass` | 630 | 256×1, 64×1, 32×1 | 15392 / 30752 / 61472 |
| `..._pass1` … `..._pass12` | 15–21 each | 64×1, 64×2, 32×1 (pass11 also 8×4) | per class |
| `..._passN_post` (N=0..12) | 15–27 each | 32×1 | per class |
| `fsr4_model_v07_fp8_no_scale_postpass` | 336 | 256×1 and 32×1 | per class |
| `fsr_rcas_pass` | 5 | 64×1 | — (RCAS has no tensors) |
| `main` (auto-exposure SPD) | 4 | 8×8, 256×1 | — |
| `CS` (SDK helpers) | 380 | 8×8, 64×1, 256×1 | — |

The three size classes are visible only as literal constants: 15392 / 30752 / 61472 (and 962 / 1922 / 3842), exactly the
row-byte figures in `research/2026-11-28-decky-on-lt15.md`. Every pass exists 5–7 times per class: the DLL carries all
quality presets and both model variants, so a Decky module replaces *one* of those variants, not "the pass".

---

## 3. Matching Decky's modules to AMD's

The key is 8 bytes and appears **nowhere** in the DLL (checked as bytes in both endiannesses for all 13 keys), and it is
not the module's own hash for the algorithms we tried in the time available. The keys are only meaningful to Decky's
loader [INFERENCE: it decompresses each `FXZF` blob and hashes something — module, compressed bytes, or name — before
lookup]. So the mapping below is **structural**: entry point + `LocalSize` + the resource set (OpName, descriptor set,
binding) of the module's interface, plus the literal constants.

Every Decky module carries AMD's Vulkan interface unchanged: `DescriptorSet 0` with AMD's binding numbers (`ScratchBuffer`
141, `InitializerBuffer` 21, `r_input_color` 3, …), a `Uniform` push-constant-like block at binding 256
(`MLSR_Optimized_Constants`, `CsTensorSizes`, `AutoExposureSPDConstants`), and the AMD pass name as entry point. That is
what makes the match unambiguous even where the body is a total rewrite.

| key | entry point → AMD pass | class | AMD variants with this interface | Decky `LocalSize` | bytes | technique fingerprint |
|---|---|---|---|---|---|---|
| `72b5c322ea64071d` | `prepass` | 1 | 210 per class; 180 share the 64×1 shape group | 64×1 | 71 780 | q4b + dot2 + csan2 + pdead |
| `429d09563f2929a7` | `prepass` | 1 | same | 64×1 | 71 780 | as above, different prepass variant (fp16/fp32 mix) |
| `7d1995584c24ec5a` | `prepass` | 1 | same | 64×1 | 65 636 | as above, smaller variant (11 descriptors) |
| `93ac688ccb4692c9` | `prepass` | 1 | same | 64×1 | 71 404 | as above |
| `d3b29b8b1ac754ab` | `prepass` | 1 | same | 64×1 | 71 404 | as above |
| `928677189c0fe4e3` | `prepass` | 1 | same | 64×1 | 65 260 | as above |
| `44f5911b89cbdee6` | `pass1` | 1 | 6 class-1 variants at 64×2 | 64×2 | 107 512 | ring + tstore + pdead (+ dot2-free) |
| `e023d90527635d1e` | `pass2` | 1 | 18 class-1-ish variants at 64×1 | 64×1 | 103 312 | ring + pdead; **no** class literal at all |
| `824b0ac354be09dc` | `pass3` | 1 | 18 at 64×1 | 64×1 | 86 560 | ring + pdead |
| `5a14261f2cdf4235` | `postpass` | 1 | 288 at 256×1 | 256×1 | 115 336 | tstore + recloop + csan2 + pdead |
| `50abd99d0e57f4e1` | `postpass` | 1 | 288 at 256×1 | 256×1 | 114 280 | as above, 10-descriptor variant |
| `d7a49067ca57e2c3` | `main` (auto-exposure SPD) | — | 1 (`006a6c00`, 28 924 B, 256×1) | 256×1 | 49 592 | Decky's own GLSL 460 rewrite (glslang generator), not derived from the AMD module |
| `0000000000000000` | — | — | — | — | 240 | empty placeholder |

Two things this table settles that the prose docs only imply:

* **Only three network passes are replaced**: pass1, pass2, pass3. Passes 4–12 keep AMD's SPIR-V. (The pack has no
  pass11 entry, so `recloop` cannot be a pass-11 change here; the du11 pack shows it acts in the **postpass**.)
* **The six prepass entries are six different AMD prepass variants** (different descriptor counts 10/11/12 and different
  feature sets), i.e. the loader must cover every variant the DLL might dispatch, not one prepass.

---

## 4. What changed, per technique — from the `du*` packs

The kit's measuring packs are full packs built from Decky's generators with one option or shader group removed, so the
difference between a shipped module and the same key in a `du` pack is that technique, on identical source. Mapping
(the kit README lists the folders in order): `du1` exact, `du2` pmix, `du3` rhu, `du4` pfm, `du5` nodot2, `du6`
prepass-only, `du7` network-only, `du8` postpass-only; `du10` notstore, `du11` norecloop, `du12` noq4b, `du13` noring,
`du14` nocsan2, `du15` nopdead, `du16` noentry, `du17` base (no options), `du18` prepass, `du19` network, `du20`
postpass. The mapping is confirmed by content: `du5` is byte-identical to `fsr4_shaders.bin`, `du18`/`du19`/`du20`
contain only the prepass / the three network passes / the two postpasses.

Measured on the shipped module vs the same key with the option removed (opcode counts from the disassembly;
`lds` = number of `Workgroup` variables, `loops` = `OpLoopMerge`, `nfunc` = `OpFunction`):

| technique | module(s) | evidence (shipped → without) |
|---|---|---|
| **q4b** | the six prepass modules | `du12`: `LocalSize 64×1 → 256×1`, functions 4 → 2, loops 6 → 2, `OpLoad` 1035 → 829, `OpStore` 459 → 344, 17 945 → 14 726 words. So q4b **is** the prepass re-laid-out as 64-lane groups with 8×4 pixel blocks over a 4 KB `Workgroup` array (`%gRec`, `[256 x v4uint]`), replacing AMD's 256-thread, one-thread-per-cell prepass. Without q4b the rewrite keeps Decky's other prepass work but on AMD's 256-thread shape. |
| **dot2** | the six prepass modules only (`fsr4_shaders_dot2.bin`) | Every module: `OpFConvert` −192, `OpAccessChain` −192, `OpLoad` −144, `OpExtInst` −96, `OpStore` −48, and **+48 `OpFDot2MixAcc32VALVE`** (opcode 6916, capability `DotProductFloat16AccFloat32VALVE`). That is 48 two-term fp16 dot products with fp32 accumulate replacing a 4-instruction load/convert/fma/store sequence each; no literal constants change. Needs Valve's `SPV_VALVE_dot_product_float16_acc_float32` — a Steam Deck (Valve driver) feature, not generic Vulkan. |
| **csan2** | prepass + postpass (both postpass variants) | `du14`: one `OpFunction` fewer in the prepass (4 → 3) and in the postpass (5 → 4), with the call sites inlined; load/store counts barely move (prepass 913 → 908 loads, 397 → 393 stores). The removed function is the colour sanitise helper (`gSan(vf4;` in Decky's GLSL naming), which the readers now do inline. |
| **tstore** | the two postpass modules | `du10`: 28 834 → 28 080 words, `OpLoad` 1319 → 1276, `OpStore` 394 → 357, loops 24 → 23, functions 5 → 4. So tstore is a **loop-and-store restructure of the postpass output** (a phased store over a workgroup tile), not a single instruction change; removing it drops one loop and one function. |
| **recloop** | the two postpass modules | `du11`: +580 words, `OpLoad` 1319 → 1352, `OpStore` 394 → 414 — the *reverse* of tstore. recloop turns a variable-trip store loop into a constant-trip one (constant bounds let the compiler unroll/pipeline); removing it re-introduces the variable loop and more address arithmetic. It costs code size, saves time. |
| **ring** | prepass, pass2 (and likely pass1/pass3) | `du13`: prepass loops 6 → 4 and functions 4 → 2; pass2 loops 36 → 34 and functions 5 → 3; 17 945 → 14 946 words in the prepass. Ring folds the border work that AMD does in 13 extra small dispatches into loops in the main passes; without it those loops disappear (the borders come back as separate dispatches). |
| **pdead** | all rewritten modules | `du15`: very small deltas (a handful of `OpLoad`/`OpStore`, e.g. postpass 1319 → 1323 loads, 394 → 389 stores) — dead-code elimination only; the packs were already generated with almost no dead code. |
| **entry** | not visible in module contents | `du16`: the six prepass, three network and two postpass modules are rebuilt (11 changed), and `LocalSize`/histograms are those of the shipped set. `entry` is a **dispatch/DLL** change (fewer border dispatches), not a shader change; the shader bytes differ only because the generator re-emits them. |
| **pmix / pfm** | all rewritten modules | `du2` (pmix): prepass 17 945 → 17 958 words, everything else equal — a precision-mix constant change. `du4` (pfm): prepass −593 words, pass2/pass3 slightly larger — a different fp16/fp32 product mix. Both are the `du1`-style "exact" rewrites with a different arithmetic policy; they are not needed to understand the shipped set. |
| **rhu** | prepass only in this build | `du3`: the six prepass modules shrink by 6–8 KB (71 780 → 65 440), nothing else changes. Whatever rhu does (round-half-up on the prepass's fp8 quantisation here), it costs ~9 % of the prepass code size. |
| **`du7`/`du19` (network only)** | pass1/pass2/pass3 | show that the three network modules alone carry the "network changes" figure — consistent with only pass1–3 being replaced. |

Workgroup/geometry summary for the shipped modules: prepass **64×1** (vs AMD 256×1), pass1 **64×2** (AMD also 64×2),
pass2 **64×1**, pass3 **64×1**, postpass **256×1** (AMD also has 256×1 and 32×1 variants), main **256×1** (AMD 8×8/256×1).
Only the prepass uses workgroup memory in the shipped set (`1` `Workgroup` variable, `[256 x v4uint]` = 4 KB); pass2 and
pass3 have none; pass1 and the postpass have `[N x v4uint]`-style LDS with one barrier. No module uses subgroup shuffle
beyond the single `OpGroupNonUniform`/`gl_SubgroupSize` read in the prepass, and none uses `OpUDot`/`OpSDot` (except the
VALVE dot2 op in the dot2 pack).

---

## 5. Class 1 vs class 2 inside AMD's DLL — the 1200p port

The DLL contains, for every pass, three modules that are **instruction-for-instruction identical and differ only in a
handful of 32-bit literal constants**. Comparing the nearest class-1/class-2 pair of the same pass (same entry, same
`LocalSize`, same resource names):

| pass | size (B) cls1 / cls2 | histogram difference | constants only in class 1 | constants only in class 2 |
|---|---|---|---|---|
| prepass | 51 024 / 51 024 | 0 | 15392, 8342464 | 30752, 33273664 |
| pass1 | 80 500 / 80 500 | 0 | 540, 960, 15392, 8342464, 16684928 | 2160, 3840, 61472, 132902464, 265804928 |
| pass3 | 30 820 / 30 820 | 0 | 540, 960, 15392, 8342464, 16684928 | 2160, 3840, 61472, 132902464, 265804928 |
| postpass | 71 708 / 71 708 | 0 | 15392, 8342464, 16684928 | 30752, 33273664, 66547328 |

Decoded (this is the whole class difference):

| meaning | class 1 | class 2 | relation |
|---|---|---|---|
| level-1 row stride in bytes (962 / 1922 / 3842 px × 16 B) | 15 392 | 30 752 | ×2 |
| level-1 row stride × 542 rows (540 + 2 border) | 8 342 464 | 33 273 664 | 30 752 × 1082 (1080 + 2) |
| that × 2 (two tensors, or ping-pong) | 16 684 928 | 66 547 328 | ×2 of the row |
| quarter-res-ish counts / bounds | 540, 960 | 2160, 3840 | ×4 (2×2 area) |
| largest row stride present | 15 392 / 30 752 | 30 752 / 61 472 | class 2 also carries class-3's 61 472 as a maximum, hence values like 132 902 464 = 61 472 × 2162 and 265 804 928 = 2× that |

So for 1920×1200 the DLL runs the **class-2** modules, whose level-1 tensor is 960×600 but whose row stride constant is
1922 px (2× what 1200p needs), while 1280×800 and 1920×1080 run class 1 with 962 px [the class rule is the one already
established in `research/2026-11-28-decky-on-lt15.md` §3]. That is the mechanism behind the +3 % per-pixel cost at 1200p.

### Does a constant transplant port Decky's modules?

Decky's modules carry the same literals, so the substitution is mechanical:

| module | class-1 literals found | substitutions needed |
|---|---|---|
| six prepass modules | 15 392 only | 1 (15 392 → 30 752) |
| pass2 | 16 684 928 only | 1 |
| pass1, pass3 | 15 392, 540, 960, 8 342 464, 16 684 928 | 5 |
| both postpass modules | 15 392, 8 342 464, 16 684 928 | 3 |
| main (auto-exposure) | none | 0 — size-independent |

Applying exactly the class-2 values to all literal `OpConstant` operands and validating with `spirv-val --target-env
vulkan1.3` gives **12/12 valid modules**; they are in `.cache/decky/class2/<key>.spv`. Nothing else changes: same
`LocalSize`, same descriptors, same instruction stream.

Judgement per module:

* **prepass (all six)**: the transplant is the most trustworthy of the set. Only the row-byte constant is hard-coded; the
  block grid is computed from `gl_WorkGroupID` and the push-constant dimensions, so at 1200p it sees the same 960×600
  level-1 grid AMD's class-2 prepass sees, with the class-2 stride. The 8×4 block shape is size-independent. Risk: if any
  of the six variants uses a hard-coded 540/960 bound that the literal scan missed (it would have to be encoded as a
  composite constant), it would clip the bottom 60 rows — check on device with a 1200p picture diff.
* **pass1 / pass3**: 5 substitutions, including the ×4 area counts and the derived strides. These are bounds/stride
  values only; the network arithmetic does not depend on them. Valid, plausible, but the ×4 counts are the ones to
  double-check against AMD's class-2 module (they are `540·4`, `960·4`, not `1080`, `1920` — a naive "use the level-1
  dims" port would be wrong).
* **pass2**: carries a single class-derived constant (16 684 928 = class-1 row bytes × 542 × 2) and nothing else, so one
  substitution covers it — the narrowest class coupling of the twelve. Expect it to work unchanged for 1200p; its AMD
  class-1/class-2 counterparts likewise differ only by that constant.
* **postpass (both)**: mechanically valid; the postpass reads its output size from the constant buffer, and the three
  transplanted constants are scratch strides. This is the module where 1200p already uses AMD's class-2 version
  (`3d144852` in `.cache/spv/lt15-dump`, see `research/2026-11-28-spirv-override.md`), so a Decky postpass port has a
  direct A/B target.
* **main (auto-exposure)**: no port needed; it is size-independent (SPD mip chain driven by the push-constant block).

What a transplant does **not** do:

1. It gives a valid module, not a correct picture. Nothing here was run on a GPU; the only checks are `spirv-val` and
   structural comparison. A 1200p picture diff against AMD's class-2 module (or against lt15's `3d144852` path) is the
   next step.
2. It does not change **dispatch**: AMD's DLL already dispatches class-2 grids at 1200p, so Decky's class-2 modules see
   the class-2 group counts. That is what makes the port plausible at all; a port that also changed the grid would need
   the DLL's dispatch code patched, which is outside the shader-pack route.
3. It inherits the 1922-px stride waste. A *real* 1200p win would use 962-px rows (a custom class between 1 and 2), which
   means patching AMD's buffer layout/class selection in the DLL, not editing shaders.

---

## 6. Reusing Decky's modules as `VKD3D_SHADER_OVERRIDE` for lt15

The two sides do not share an interface at all:

| | Decky / AMD Vulkan DLL | vkd3d-proton translation of lt15's DXIL (`.cache/spv/lt15-dump/10e44bb0*.spv`) |
|---|---|---|
| entry point | AMD pass name (`fsr4_model_v07_fp8_no_scale_prepass`, …) | `main` |
| descriptor sets | one set, 0, bindings 0…141 (`ScratchBuffer` 141, `InitializerBuffer` 21, textures 3/6/…, `rw_*` images) | set 1, bindings 0…18 (per-register-space table) and set 100 (DescriptorHeapSize); a `%registers` storage buffer carries the descriptor heap |
| constants | `Uniform` block at binding 256 (`MLSR_Optimized_Constants`, `CsTensorSizes`, `AutoExposureSPDConstants`) | vkd3d's own cbuffer/root-constant lowering at set 1 bindings, plus its `%registers` buffer |
| `LocalSize` | prepass 64×1 | 256×1 (vkd3d follows the DXIL `[numthreads]`) |
| identity | module hash (8-byte key) chosen by Decky's loader | vkd3d's hash of the **DXIL** the DLL hands it (`<hash>.spv`), which changes with every DLL variant |

Consequences for a `VKD3D_SHADER_OVERRIDE` route:

* **Not a drop-in.** A Decky `.spv` must be re-bound: every `OpVariable`'s `DescriptorSet`/`Binding` remapped to
  vkd3d's layout (set 1 bindings, `%registers` heap addressing instead of direct image/sampler variables), the
  push-constant block replaced by vkd3d's cbuffer/root-constant form, and the entry point renamed to `main`. vkd3d also
  expects its own `gl_` built-ins and its `%registers`/`DescriptorHeapSize` variables to exist and be used for every
  descriptor access. That is a translation layer over Decky's SPIR-V, not a patch.
* **Class coverage is free on the vkd3d side** — lt15's DLL contains all three classes and vkd3d dumps them separately
  (`3d144852` = the class-2 postpass that 1200p runs). So the override route already has a 1200p key; what it lacks is
  Decky's code for that class.
* **dot2 travels if the driver has the extension — and RADV here does.** `OpFDot2MixAcc32VALVE` needs
  `DotProductFloat16AccFloat32VALVE`; vkd3d-proton's own SPIR-V for lt15, dumped on the Ayaneo (`.cache/spv/lt15-dump`),
  declares exactly that capability, so the Mesa RADV build on this device accepts it. The dot2 prepass is therefore
  usable on the Ayaneo as well; the only question is whether RADV's implementation is faster there, which needs a run.
* **q4b could travel** in principle: the 64-lane/8×4 prepass is plain SPIR-V. But it would have to be re-expressed
  against vkd3d's prepass interface (256-thread DXIL `[numthreads]`), i.e. re-derived from vkd3d's dumped prepass SPIR-V
  using Decky's block mapping, not copied.
* **Practical judgement:** porting the *techniques* (q4b block layout, tstore/recloop store phases, csan2 inlining,
  pdead) onto the SPIR-V that `research/2026-11-28-spirv-override.md` already dumps is the realistic route; lifting
  Decky's modules across the Vulkan/DX12 ABI boundary is a rewrite of every interface in the module for a payoff that is
  already measured (Decky's 6 % same-picture gain at 1080p) and that the overrides project's own rewrites already chase.

---

## 7. Reproduction

```
# pack round trip
tools/duspack.py list .cache/dl/ovrkit/fsr4-timing-kit-linux/deckyupscaler/fsr4_shaders.bin
tools/duspack.py unpack …/fsr4_shaders.bin .cache/decky/p && tools/duspack.py pack .cache/decky/p out.bin && cmp …

# AMD modules out of the VK DLL (FXZF + zlib)
python3 .cache/decky/extract.py          # writes .cache/decky/amd/*.spv
python3 .cache/decky/inv.py              # entry-name / size / LocalSize inventory

# class-1 -> class-2 constant transplant + validation
python3 .cache/decky/transplant.py       # writes .cache/decky/class2/*.spv, spirv-val each

# technique attribution
python3 .cache/decky/an4.py              # shipped vs every du pack, per module
```

Caveats: everything here is static analysis. No GPU or Windows runs were made; "valid" means `spirv-val` only. The
du-pack→technique mapping is inferred from content (sizes, LocalSize, opcode counts) cross-checked against the kit
README's folder order; `entry` and `pdead` show almost no shader-level signal because they are dispatch/DCE changes.

---

## 8. The pack key: not reproducible from these materials (2026-11-28 follow-up)

The 8-byte key cannot be recomputed here, so a class-2 pack cannot be keyed for Decky's loader. This is a dead end for
the pack route, not for the class-2 transplants (§5), and it is recorded so nobody repeats the search.

**Where the loader is not.** The statement in §3 that keys are "only meaningful to Decky's loader" is all that can be
said: the loader is not in anything we have.

* The AMD VK DLL (`deckyupscaler/amd_fidelityfx_upscaler_vk.dll`, the same file every `duN/` symlink points at) imports
  `vulkan-1.dll` and the CRT only — no `CreateFile*`, `ReadFile`, `GetModuleFileName*`, `fopen`, so it cannot open a
  pack, and it contains no `DUSPACK1`/`fsr4_shaders` bytes or UTF-16 strings.
* The kit program does not either: `fsr4time.exe` and `win10-helper.exe` (2026-11-14 kit) contain no `DUSPACK`,
  `fsr4_shaders`, `du-shipped`, `du-e-` or `du-x-` strings in UTF-8 or UTF-16, no pack key bytes, and no hash constants
  (xxHash/FNV/Murmur/CityHash/SipHash primes all absent from `.text`).
* The public source in this checkout has no pack loader either: `third_party/overrides` at HEAD 2026-11-24
  (`timing-kit/VERSION` 2026-10-15) has no `DUSPACK`/`fsr4_shaders` reference and no Decky slot code in
  `timing-kit/windows/{vkrun.c,vkrun.h,hook.inc,fsr4time.c}` (grepped, case-insensitive, whole tree).
* The most consistent explanation is that the loader travels with the kit's test/DLL pack (the Windows kit's
  `dlls.pack.zst`, not present in this Linux kit and not one we will decrypt) or in DeckyUpscaler's private component.
  Either way it is not available to us.

**What the key is not.** Over all 1 778 decompressed AMD modules, over their `FXZF` blobs and over the zlib streams, none
of these reproduces any of the 13 keys (either byte order, keys compared as stored and reversed):

| family | variants tried |
|---|---|
| xxHash | XXH64 (seeds 0, 1, 0xc70f6907, 0x9e3779b185ebca87, 0x12345678), XXH3-64 (same seeds), XXH3-128 high/low, XXH32 |
| FNV | FNV-1a and FNV-1, over bytes and over u32 words |
| Murmur | MurmurHash64A, seeds 0, 1, 0xc70f6907 (libstdc++ `_Hash_bytes`) |
| CRC/checksum | CRC64-XZ, CRC32 and Adler-32 as either key half, module size as either half |
| byte hashes | SHA-256, SHA-1, MD5, BLAKE2b, BLAKE2s: first/last 8 bytes, both orders |
| other 64-bit | CityHash64 (`CityHash64`, with seed, two-seed forms), SipHash-1-3 and -2-4 (raw and Rust `DefaultHasher` length-prefixed form) |
| input variants | whole module, module without its 20-byte SPIR-V header, module with debug instructions stripped, `FXZF` blob, zlib stream |

The keys are also absent from the 4.1.1 DX12 DLL, so they are not AMD's cross-backend shader ids that we could lift.
[INFERENCE] The key is either a content hash from a function outside this list, or an id AMD's DLL computes at load
time; in both cases a class-2 key can only be obtained by running Decky's loader, which we cannot.

**Consequence.** `build/du/c2/fsr4_shaders.bin` (shipped class-1 entries plus the 12 class-2 transplants under the keys of
AMD's class-2 originals) was **not built**: a pack with any other keys would be silently ignored by the loader, and
guessing keys would produce an artifact that looks runnable and is not. The transferable result is §5 — the class-2
modules are constant-for-constant copies of the class-1 ones, so the 12 transplants in `.cache/decky/class2/` are ready
for whatever carries them (a pack keyed with the loader's function, or a DLL/override path outside this repo), and the
`spirv-val` result stands.

