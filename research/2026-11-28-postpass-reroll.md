# lt15 postpass re-roll: structure map, and what a re-roll can buy (2026-11-28)

Scope: lt15's postpass under vkd3d-proton (`4.1.2l-lossy-igpu-r2-cyboman`), i.e. the 4 modules
`870ce77a`, `a4beb78f`, `e8683193` (class 1: 800p/1080p) and `3d144852` (class 2: 1200p) in
`.cache/spv/lt15-dump/`, the 45-55 % pass of the frame. Goal: a SPIR-V override with byte-identical
pictures that is faster.

**Status.** §1-§4 are measured from the dump and from RADV's own stats; §5 is the rewrite design and
its cost model; **no re-rolled module was built or timed in this session** — §7 says exactly where that
work stopped. Nothing here is an override artefact: `.cache/reroll/override/` was not created, so the
picture-identity and timing rows of the acceptance are absent, not assumed.

## 1. Tool

`tools/spirv/postpass_map.py` (new, no AMD code inside; reads the device dump):

```
SPIRV_DIS=.cache/tools/spirv-2026.4/bin/spirv-dis tools/spirv/postpass_map.py map   <dump>/870ce77ada5ea5f1.spv
tools/spirv/postpass_map.py runs  <dump>/870ce77ada5ea5f1.spv      # the matmul stages
tools/spirv/postpass_map.py stats results/2026-11-28-ayaneo/opt-stats/console-stats.txt
```

## 2. The module

`spirv-dis` of `870ce77ada5ea5f1.spv` (also what `spirv-val` accepts unchanged):

| fact | value |
|---|---|
| SPIR-V | 1.6, `GLCompute main`, `LocalSize 256 1 1`, `DenormPreserve 16` |
| capabilities | Shader, Float16, StorageImageWriteWithoutFormat, DenormPreserve, VulkanMemoryModel, PhysicalStorageBufferAddresses, DotProductInput4x8BitPacked, DotProduct |
| instructions | 28 002, 75 opcodes: `OpSDot` 5 808, `OpIAdd` 7 580, `OpExtInst` 2 524, `OpStore` 1 416, `OpLoad` 1 144, `OpFMul` 891, `OpImageFetch` 148, `OpFAdd` 637, `OpSelect` 472, `OpBitwiseAnd` 490, `OpImageWrite` 12 |
| control flow | 1 loop, 1 barrier, 2 `OpFunctionCall` (`UMod`, `UDiv`), 234 basic blocks, 77 `OpBranchConditional` |
| interfaces | push constant `RootConstants` (v2uint + 2 uint); set 1 b3/b9/b17 sampler images; set 0 b11 x3 **aliased** SSBO (`%23/%27/%32`, runtime arrays of uint / v2uint / v4uint) = the scratch tensors; set 0 b1/b2/b6 `NonReadable` storage images (the 3 output images); set 103 b0 cbuffer of 7 `v4float` (the MLA constants); set 100 b2 `DescriptorHeapSize` |
| LDS | `%47 [2816 x float]` = 11 264 B + `%51 [3888 x float]` = 15 552 B = 26 816 B (ACO reports LDS size 27 648 B) |
| ACO | code 88 036 B, 12 560 instructions, VALU 11 238, SALU 663, VMEM 201, SMEM 15, 128 VGPR, 108 SGPR, 8 waves/SIMD, 0 spills (`results/2026-11-28-ayaneo/opt-stats/console-stats.txt`, reproducible with `tools/spirv/postpass_map.py stats`) |

Execution shape (block numbers from `runs`/CFG order):

* `%27126`-`%27128` + `%27351`: the **only loop**, `i = localInvocationID; i < (dx+3)*(dy+3); i += 256`,
  no dot products. It is the cooperative prefetch of the tone-mapping values: per item it fetches one
  texel of `%57`, computes `log2(1+0.0814*x)*`-style values and stores 3 floats into LDS `%51`
  (3 x 1 296 = 3 888) using `UMod`/`UDiv` to turn `i` into x,y. Cost: ~5 iterations of ~30 instructions.
* `OpControlBarrier 2 2 264` (Workgroup/Workgroup, `MakePointerAvailable|NonPrivatePointer`) once, after the loop.
* Everything else is **straight-line, once per workgroup, no loops** — a 32x32 output tile per workgroup,
  256 threads, 4 output pixels per thread.
* `%47` holds 3 floats per output pixel, written by the tail (`%27348`) and read to build the final
  `v4float` written by the 12 `OpImageWrite` (4 pixels x 3 images: `%53`, `%54` and one more) .
* Frame skip: at `%27138` the shader reads 4 scratch words, `OpBitwiseXor`s each with `0xA5A5A5A5` and
  requires all four non-zero before it computes; otherwise it stores the poison constants
  (`%27145`: 16 arbitrary int32s, `-271, -377, -234, -225, -1024, 514, 1062, …`) as the block's results. That is lt15's history-valid/skip
  rule; it is cheap (few instructions per pixel) and is **not** where the time goes.

## 3. The unrolled network: 4 isomorphic pixel blocks

`postpass_map.py runs` (first block shown; the module repeats it 4x):

| dots | words | distinct weights | shape | first weight |
|---:|---:|---:|---|---:|
| 64 | 4 | 64 | 16 ch x 4 w | 168558335 |
| 64 | 4 | 64 | 16 ch x 4 w | 4177329907 |
| … 9 such runs (one per 16-byte chunk along the row) … | | | | |
| 576 | 36 | 576 | 16 ch x 36 w | 168558335 |
| 128 | 4 | 128 | 32 ch x 4 w | 3438542389 |
| 128 | 8 | 128 | 16 ch x 8 w | 1579357662 |
| 12 x 1 | 1 | 1 | byte extract | 8192 / 2097152 / 536870912 |

* Every dot is `OpSDot %uint <word> <OpConstant uint> PackedVectorFormat4x8Bit` — **all 5 808 weights
  are inlined `OpConstant` literals**; there is no weight buffer, no UBO and no constant array in the
  module. Each channel is a 4-dot (16 int8 MAC) chain with the bias folded into the first `OpIAdd`,
  order `((bias + d0) + d1) + d2) + d3`, per 16-byte chunk; chunks are accumulated by walking a
  16-slot staging bank of function variables (stored and reloaded 16 at a time).
* Inputs come from scratch SSBO `%23` at `16684928 + y*15392 + (x<<4)` (dword index `/4`), 4 dwords per
  16-byte chunk. `15392 = 962*16` is the class-1 level-1 row stride, so an element is 16 int8.
* The 576-dot stage is a 3x3 window over that tensor; the four pixel blocks load the **same 36
  addresses** with a different pixel origin (verified: block 1 `15392*%1712 + (%1708<<4)`, block 2
  `15392*%1712 + (%1716<<4)`, y ∈ {y, y+1, y+2}, x offsets {0, 16, 32} B), and they carry the **same
  576 weights in the same order**. The only other differences are the staging/result variables.
* Between stages the int32 accumulator is requantised with `SMax/SMin(-128,127)`, shifted/`Or`-packed
  into 4 words (`ExtInst` 2 524, `BitwiseAnd` 490, `OpShiftRightArithmetic` 302), then the next stage
  dots those packed words. All float work (`FMul` 891, `FAdd` 637, `RoundEven`, `Log2`) sits in the
  3x3-input assembly and the output tail, never inside a dot chain.
* Per output pixel: **1 452 dots** (576 + 576 + 128 + 128 + 12 + 32); per thread: 5 808.

## 4. Where the time goes

* ACO turns the 28 002 SPIR-V instructions into **12 560**: the 1 416 `OpStore`/1 144 `OpLoad` staging
  round-trips and much of the address math disappear (mem2reg + CSE), so the staging bank is free.
* `OpSDot` on gfx1030 is `V_DOT4_I32_I8` (VOP3P, 8 B with literals): **5 808 dots ≈ 46 KB of the 88 KB
  code**, and they are the floor — the same 1 452 dots per pixel are required by the maths, in any
  ordering. VALU 11 238 = 5 808 dots + 5 430 other vector ops.
* Roofline at 800p: 1.024 M px x 1 452 = 1.49e9 `V_DOT4` lane-ops; 12 CU x 64 lanes x ~2.2 GHz =
  1.69e12 lane-ops/s -> **~0.88 ms of pure dot throughput against the 2.1 ms the pass costs**
  (null-postpass experiment, `research/2026-11-28-spirv-override.md`). So the pass is ALU-throughput
  bound, roughly 45 % dots / 40 % other VALU / the rest memory+fetch — not an I-cache victim that a
  loop alone can fix.

## 5. What a re-roll can and cannot buy

Integer `OpSDot` + `OpIAdd` are exact under any regrouping (modular int32), so a re-roll is free to
reorder; every float operation must keep its order (it does — no float work is inside the dot chains).


### 5a. Correction: "weights in a constant array" is not expressible here

SPIR-V has no dynamic index into `OpConstantComposite`: `OpAccessChain` needs a *pointer*, and a constant
is not memory; `OpCompositeExtract` takes literal indices only. So a weight table that a loop can index
must live in memory the module already has:

* `Private` storage (an initialised array + dynamic index) — ACO lowers that to scratch (`VMEM` per
  weight, per lane). 576 weights x 9 iterations of extra loads would cost more than the code it saves.
* `Workgroup` (LDS) — fills once per workgroup from constants (144 `v4uint` stores, or one thread storing
  576 words), then `ds_read_b128` per 4 weights: ~16 extra instructions per 64 dots (+12 %) for a 9x
  code reduction on that stage. The bytes are there (27 of 64 KB LDS used) but the fill itself is code.
* a `Uniform`/`StorageBuffer` descriptor — the only form ACO turns into *scalar* loads, and the one
  thing this module cannot add: vkd3d fixes the descriptor layout (set 0 b1/b2/b6, b11 x3, set 1 b3/b9/b17,
  set 100 b2, set 103 b0 = 7 `v4float` of the app's MLA constants, and the `RootConstants` push block).
  All of those are filled by the DLL.

Consequence: lever 3 below is only available as an LDS weight table (with a fill cost) or not at all; the
honest code-size lever is structural — the four isomorphic pixel blocks — and that one needs the shared
tail (`%27348`, which consumes all four pixels' 16 results) restructured to a per-pixel loop as well,
i.e. it is a whole-shader rewrite, not a peephole.


### 5b. The accumulate is already fused — confirmed from the ISA

Measured: ACO VALU 11 238 with 5 808 `v_dot4_i32_i8`. If none of the 5 808 chain adds
(`acc = IAdd(acc, SDot)`) were fused, ACO would need at least 5 808 + 5 808 = 11 616 VALU *before* a
single float op, shift, `SMax/SMin`, select or conversion — and the module has 891 `FMul` + 637 `FAdd` +
2 524 `ExtInst` + 745 shifts + 490 `And` + 472 `Select` + comparisons + conversions on top. 11 238 is
therefore only consistent with the chain adds being fused into `V_DOT4`'s destination accumulator
(`sdot_4x8_iadd` -> `v_dot4_i32_i8 vdst, ssrc, vsrc` where `vdst` is the running sum), leaving ~5 430
VALU for everything else. Consequences: (i) the pass is at the hardware floor for its dot maths —
5 808 `V_DOT4` per thread is the minimum for 1 452 dots/pixel x 4 pixels at 4 int8 MACs per instruction;
(ii) add-level rewrites inside the dot chains have nothing left to remove; (iii) the only remaining lever
is code size, and 5 808 dots x 8 B is ~46 KB of the 88 KB however they are grouped, so a *perfect*
re-roll still cannot put the hot path under RDNA2's 32 KB I-cache. Expect a small win at best, and take
it only if a measurement says so. **Confirmed on the device** (`RADV_DEBUG=shaders,nocache MESA_SHADER_CACHE_DISABLE=1`, one
`--run lite-lossy ... quick handheld`; ACO prints IR + scheduled form + encoded asm, 80 MB of console):
`grep -c " = v_dot4_i32_i8 " ` = 9 580, **`grep -cE " = v_dot4_i32_i8 .*, 0$"` = 0** — not one dot with a
literal zero accumulator — while 4 812 carry a register accumulator, and `v_add_nc_u32` appears only
6 081 times in the whole 80 MB (all 601 shaders). The run was cut at its `TMO=280` after 10 of the 18
R lines, so ~1.65 postpass modules were dumped, which is enough: the four modules are the same code.

Levers, in order of expected value:

1. **Dot+add fusion (biggest ALU lever, not expressible in SPIR-V).** Each channel is
   `acc = IAdd(acc, SDot(w, k))`, and `V_DOT4_I32_I8` in VOP3P form accumulates into its destination, so
   the add can be free. Whether ACO already fuses it decides the size of this lever: VALU 11 238 vs
   5 808 dots leaves only 5 430 for everything else, while the module has ~6 500 non-dot vector ops, so
   *some* fusion happens — how much is open (§7). If it is partial, the reward is up to 5 808 adds
   (~25 % of the instructions in the pass); SPIR-V's only accumulating form is `OpSDotAccSat`, whose
   saturation semantics ACO would have to emulate, so this is a driver question, not an override one.
2. **Merge the four pixel blocks into one loop over the 4 pixels.** They are isomorphic (§3): same
   weights, same 36 addresses + a fixed origin delta, same guards. This removes 3/4 of the literal-heavy
   code (the 4x(576+268) dots and their 5 808 literals) — the single largest code-size win available,
   and it keeps every dot in registers (the loop body is one pixel, no arrays, no dynamic indexing).
3. **Loop the chunk dimension inside a pixel** (9 iterations of `16 ch x 4 w`, or 9 for the 3x3 stage):
   weights from an `OpConstant` array indexed by the loop counter -> RADV/ACO reads them with
   `s_load_dwordx4` from shader constant data, uniform per wave. Cost: ~16 SALU loads per 64 dots
   against 0 for inline literals, i.e. a small instruction increase traded for 8-9x less code.
4. Code-size floor: with (2)+(3) the pass lands near 45-50 KB (the 46 KB of dot instructions is
   irreducible; a loop does not shrink the dots themselves unless it also shrinks their number, which
   the maths forbids). That is still above RDNA2's 32 KB instruction cache, so **the I-cache argument
   alone does not promise a win** — (2) and (3) must be measured, and the expected effect is modest
   unless §1 turns out to be unfused.
5. LDS layout and VGPR count: 128 VGPR already gives 8 waves/SIMD (the cap for a 256-thread workgroup
   with 128 VGPRs), so there is nothing to gain from fewer VGPRs; the 27 KB LDS does not limit
   occupancy at one workgroup/SIMD. `LocalSize` must stay 256x1: the DLL's dispatch is fixed and the
   shader's own prefetch loop assumes a 256-stride.

## 6. Reproduction (device)

The override path is already proven (`research/2026-11-28-spirv-override.md`: identity override gives
identical pictures, a swapped module changes exactly its targets). A re-rolled module is dropped in as
`<hash>.spv` next to vkd3d's own 25 others, and timed with the lock held:

```
cd $K && cp dlls/lite-lossy/amd_fidelityfx_upscaler_dx12.dll .
flock /tmp/fsr4-device.lock -c "DISPLAY=:0 PROTON_PREFIX=$HOME/.cache/fsr4-hybrid-pfx \
  VKD3D_SHADER_OVERRIDE='Z:<abs override dir>' TMO=280 ./run-proton.sh $K \
  --run lite-lossy <raw.txt> quick handheld"
rm -f amd_fidelityfx_upscaler_dx12.dll
```

**Trap that cost a run:** inside `flock -c '...'` the command is a fresh `sh -c`, so `$K` (a plain shell
variable) is empty there and `run-proton.sh` receives `--run` as its first argument (`cd: --: invalid
option`, exit 2). Either `export K` first or write the kit path out in full inside the quoted string:

```
flock -w 900 /tmp/fsr4-device.lock -c 'cd /run/media/lbosscher/Games/fsr4-hybrid-kit && \
  DISPLAY=:0 PROTON_PREFIX=/home/lbosscher/.cache/fsr4-hybrid-pfx RADV_DEBUG=shaders,nocache \
  MESA_SHADER_CACHE_DISABLE=1 ACO_DEBUG=perfinfo TMO=280 \
  ./run-proton.sh /run/media/lbosscher/Games/fsr4-hybrid-kit --run lite-lossy <raw.txt> quick handheld'
```

Result lines `R|lite-lossy|ver|<target>|<render>|still/moving|mean|median|...|<picture hash>`: field 8
median ms, field 12 picture hash (18 lines; all must match plain lt15). Interleave base/candidate
(`base cand base cand`) because 15 W drifts. Shader stats:
`RADV_DEBUG=shaderstats,nocache MESA_SHADER_CACHE_DISABLE=1` (stats land in `$K/console.txt`, smaller
`Code size`/`VALU` is the static check). Static gate for any generated module:
`spirv-val --target-env vulkan1.3`, then `postpass_map.py map` for the op counts; `map` also prints the LDS bytes (26 816 for this module).

Class 2 needs no separate design: `3d144852` has the same 5 808-dot structure and differs from the
class-1 module only in literals (row stride 30 752 vs 15 392 etc., `research/2026-11-28-decky-spirv.md`
§5), so a generator driven by the dump covers all four postpass modules; `spirv-val` on both classes is
the first check.

## 7. Where this stopped

* the analysis tool and the structure map above are done and reproducible;
* the generator for (2)/(3) and the override set were **not** written: they were scheduled after the one
  open question below, which decides whether the re-roll is worth building at all;
* **open question: how much of the dot+add chain is already fused into `V_DOT4_I32_I8`'s accumulator.**
  The intended check was `RADV_DEBUG=nir,preoptir,nocache MESA_SHADER_CACHE_DISABLE=1` on the kit and a
  look for `sdot_4x8_iadd` (three-operand form) in the pre-ACO NIR. The one device run made for it
  produced a 24-byte `console.txt` ("ntsync: up and running.") and then hung until the ssh job's 420 s
  timeout — `preoptir` is not a valid RADV flag on this Mesa (26.3.1), the Vulkan device failed to come
  up (and the run may also have queued behind the shared device lock), so the kit never timed anything. Nothing was
  concluded from it, and no override was left on the device (`~/.cache/fsr4-reroll/` is empty; the DLL
  next to the exe at that moment was another run's, not mine).
* the ISA confirmation requested next was launched as `RADV_DEBUG=shaders,nocache MESA_SHADER_CACHE_DISABLE=1
  ACO_DEBUG=perfinfo`, one `--run lite-lossy ... quick handheld` under `flock -w 1400
  /tmp/fsr4-device.lock`, output to `<kit>/console.txt` (+ `~/.cache/fsr4-reroll/asm-raw.txt` for the
  R lines). At 13:43 it was still queued: another agent's 30-minute breadth benchmark
  (`fsr4-bkit`, PIDs 251345-251356) holds the lock until ~13:58, and the flock waiter (PID 270111) is
  mine — **do not kill it**. It was relaunched with the corrected command (that `$K` trap, `-w 900`) and at
  14:05 was still queued behind the next breadth run; when it lands it prints the counts of `v_dot4` and
  `v_add`, the first `v_dot4` with three lines of context, and the `*** SHADER STATS ***` count. Its evidence appears in `<kit>/console.txt` when it lands: `grep -c v_dot4`,
  and for the postpass section whether the `v_dot4_i32_i8` source is the running accumulator (fused) or an
  inline `0` plus a following `v_add_nc_u32`. §5b already predicts "fused" from the VALU budget.
* next step, in order: (a) re-run the NIR check with `RADV_DEBUG=nir` alone (and `ACO_DEBUG=perfinfo`
  for VALU/SALU), (b) if the add is fused, build (2) and measure — it is the only lever that removes
  code without adding instructions; if it is not fused, the pass has a driver-level 25 % and an override
  cannot reach it; (c) only then (3) for class 1 and the class-2 literal port.
