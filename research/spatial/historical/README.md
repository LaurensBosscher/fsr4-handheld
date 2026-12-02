# Early Ayaneo benchmark harnesses

These are archived experiment runners, not the supported benchmark interface. Use [`spatial.rdna_ab`](../../../spatial/rdna_ab.py) for the final frontier. The [iteration ledger](../ITERATIONS.md) records which conclusions survived confirmation. Run these scripts only in a disposable benchmark kit: they write results and, for LS1, a local Proton prefix. Do not publish the Proton logs or proprietary DLL.

| Experiment | Archived runner | Requirements |
|---|---|---|
| E9, first sweep | [`run.sh`](run.sh) and [`score.py`](score.py) | Native `aa-bench` from [`9703b20`](https://github.com/LaurensBosscher/fsr4-handheld/tree/9703b20/spatial), installed Lossless Scaling and Proton Experimental, and `ls1.exe` built from `spatial/ls1.cpp`. The runner assumes the original Steam layout and X11 display. |
| E10, SMAA scheduling | [`rdna-ab.sh`](rdna-ab.sh) | Intermediate `aa-bench-rdna` with the packed RG8/quad changes before the guided-strength fix. That exact intermediate binary is not available. Compile the quad post-pass with `SMAA_POSTMASK` and `SMAA_POSTMASK_QUAD` in addition to the native kit shaders. |
| E11, guidance | [`guidance-run.sh`](guidance-run.sh) and [`guidance-score.py`](guidance-score.py) | `aa-bench-guidance` from [`50bf982`](https://github.com/LaurensBosscher/fsr4-handheld/tree/50bf982/spatial), plus the E10 executable for the legacy negative control. Compile `blend-guidance.spv` with `SMAA_BLEND` and `SMAA_BLEND_GUIDANCE`, and `postmask-guidance.spv` with `SMAA_POSTMASK` and `SMAA_POSTMASK_GUIDANCE`. |

Use the [dataset guide](../DATASETS.md) to stage the native shaders, phase table, SMAA lookups, and AA-off OpenArena frames. Rename the kit's `controlled-N.rgba` to `synthetic-N.rgba` for these scripts. E10 also used the partial workgroup fixture from [`smaa_sparse_ab.patterns()`](../../../spatial/smaa_sparse_ab.py). The first two runners operate next to their staged kit; `guidance-run.sh` accepts the kit directory as its argument.

To score retained output, place the contents of `results/` (E9) or `guidance-results/` (E11), including the compressed RGBA outputs and `timings.tsv`, in `OUTPUT_ROOT/device/`. From the repository root, run `PYTHONPATH=. python research/spatial/historical/score.py OUTPUT_ROOT` or the corresponding `guidance-score.py` command. The archived tables are indexed in the [experiment ledger](../ITERATIONS.md); only the [final controlled and boundary GPU images](https://github.com/LaurensBosscher/fsr4-handheld/releases/tag/spatial-research-2026-12-02) are distributed.
