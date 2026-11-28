#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
# scripts/build_variants.sh [variant ...]
#
# Builds the DXIL-level variants of lt15 (4.1.2l-lossy-igpu-r2-cyboman) into build/variants/<name>/:
#   rhu          DeckyUpscaler's rounding halves up in the Lite model passes (wround_dxil.py)
#   hist1        one history fetch instead of the postpass's 3x3 nine (hist1_dxil.py)
#   upskip       Ultra Performance skips by the jitter's sign alone, like Balanced/Performance
#   rhu-hist1    both of the above
# Each variant is repatched onto the released lt15 DLL with tools/repatch.py --name 4.1.2l-ayn-<name>,
# so the version name stays shorter than lt15's own (4.1.2l-lossy-igpu-r2-cyboman, 29 characters).
# A variant is checked by recovering its shader set (dll/recover_set.py) and comparing it against
# .cache/lt15/set: exactly the shaders the tools changed may differ. Re-running is cheap for the
# steps already done (the disassembly cache is kept; a variant is rebuilt from scratch).
#
# Needs the bootstrap downloads: .cache/dl/amd411, .cache/dl/backends/lite-lossy, .cache/lt15/set,
# .cache/dl/dxc. No network, no device. Unmodified from a clean build/ except for the disassembly
# cache: every output is rebuilt.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
root=$(cd -- "$here/.." && pwd)
# shellcheck source=../tools/dxil/env.sh
. "$root/tools/dxil/env.sh"

amd=$root/.cache/dl/amd411/amd_fidelityfx_upscaler_dx12.dll
base=$root/.cache/dl/backends/lite-lossy/amd_fidelityfx_upscaler_dx12.dll
setdir=$root/.cache/lt15/set
out=$root/build/variants
work=$out/work
ovr=$root/third_party/overrides

for f in "$amd" "$base" "$setdir"; do [[ -e $f ]] || { echo "missing $f (run scripts/bootstrap.sh)" >&2; exit 1; }; done
ensure_dxilasm

mkdir -p "$work/ll" "$out"

# hash -> category (postpass / prepass / passN) from AMD's DLL, for the shaders lt15 replaces
if [[ ! -s $work/names.tsv ]]; then
    python3 - "$amd" "$setdir" "$work/names.tsv" <<'PY'
import os, re, struct, sys
d = open(sys.argv[1], 'rb').read()
names, i = {}, 0
while (i := d.find(b'DXBC', i)) >= 0:
    size = struct.unpack_from('<I', d, i + 24)[0]
    if 32 < size < 5_000_000 and i + size <= len(d):
        blob = d[i:i + size]
        m = re.search(rb'fsr4_model_v07_fp8_no_scale_(postpass|prepass|pass[0-9]+)\x00', blob)
        if m:
            names[blob[4:20].hex()] = m.group(1).decode()
    i += 4
with open(sys.argv[3], 'w') as f:
    for h in sorted(x[:-5] for x in os.listdir(sys.argv[2]) if x.endswith('.dxil')):
        f.write(f'{h}\t{names.get(h, "?")}\n')
PY
fi

# disassemble each lt15 shader once
for f in "$setdir"/*.dxil; do
    h=$(basename "$f" .dxil)
    [[ -s $work/ll/$h.ll ]] || dxil_disasm "$f" "$work/ll/$h.ll"
done

tool_for() {  # <category> -> tool name, or empty
    case $1 in
        pass[0-9]*) echo rhu ;;
        postpass) echo hist1 ;;
        prepass) echo upskip ;;
        *) echo '' ;;
    esac
}

make_variant() {  # <name> <+ separated tools>
    local name=$1 tools=$2
    local dir=$out/$name
    local t
    (( ${#name} <= 29 )) || { echo "version name too long: $name" >&2; exit 1; }
    echo "== $name ($tools)"
    rm -rf "$dir"
    mkdir -p "$dir/shaders" "$dir/work"
    cp "$setdir"/*.dxil "$dir/shaders/"
    : > "$dir/work/intended"
    : > "$dir/work/left"
    while IFS=$'\t' read -r h cat; do
        local cur=$work/ll/$h.ll changed=0 applied="" ll
        for t in ${tools//+/ }; do
            [[ $(tool_for "$cat") == "$t" ]] || continue
            ll=$dir/work/$h.$t.ll
            case $t in
                rhu)    python3 "$ovr/research/lossy/wround_dxil.py" < "$cur" > "$ll" 2>>"$dir/work/tools.log" || continue ;;
                hist1)  python3 "$root/tools/dxil/hist1_dxil.py" < "$cur" > "$ll" 2>>"$dir/work/tools.log" || continue ;;
                upskip) python3 "$root/tools/dxil/upskip_dxil.py" < "$cur" > "$ll" 2>>"$dir/work/tools.log" || continue ;;
            esac
            cur=$ll; changed=1; applied=$applied${applied:+,}$t
        done
        if (( changed )); then
            dxil_asm "$cur" "$dir/shaders/$h.dxil"
            printf '%s\t%s\t%s\n' "$h" "$cat" "$applied" >> "$dir/work/intended"
        else
            printf '%s\t%s\n' "$h" "$cat" >> "$dir/work/left"
        fi
    done < "$work/names.tsv"

    python3 "$root/tools/repatch.py" --name "4.1.2l-ayn-$name" "$amd" "$base" \
        "$dir/shaders" "$dir/amd_fidelityfx_upscaler_dx12.dll" > "$dir/work/repatch.log"

    # sanity: the recovered set must differ from lt15's exactly where a tool changed a shader
    rm -rf "$dir/work/recovered"
    python3 "$ovr/dll/recover_set.py" "$amd" "$dir/amd_fidelityfx_upscaler_dx12.dll" "$dir/work/recovered" \
        > "$dir/work/recover.log"
    local nrec
    nrec=$(ls "$dir/work/recovered" | wc -l)
    [[ $nrec -eq $(ls "$setdir" | wc -l) ]] || { echo "$name: recovered $nrec shaders, expected $(ls "$setdir" | wc -l)" >&2; exit 1; }
    : > "$dir/work/differs"
    for f in "$dir/work/recovered"/*.dxil; do
        h=$(basename "$f" .dxil)
        cmp -s "$f" "$setdir/$h.dxil" || printf '%s\n' "$h" >> "$dir/work/differs"
    done
    cut -f1 "$dir/work/intended" | sort > "$dir/work/intended.sorted"
    sort "$dir/work/differs" > "$dir/work/differs.sorted"
    if ! diff -u "$dir/work/intended.sorted" "$dir/work/differs.sorted" > "$dir/work/set.diff"; then
        echo "$name: the recovered set differs from the intended shaders (see $dir/work/set.diff)" >&2
        exit 1
    fi
    grep -aq "4.1.2l-ayn-$name" "$dir/amd_fidelityfx_upscaler_dx12.dll" || { echo "$name: version name not in the DLL" >&2; exit 1; }
    {
        echo "$name: $(wc -l < "$dir/work/intended") shaders changed"
        cut -f2 "$dir/work/intended" | sed -E 's/^pass[0-9]+$/model pass/' | sort | uniq -c
    } | tee "$dir/manifest.txt"
}

variants=("$@")
(( ${#variants[@]} )) || variants=(rhu hist1 upskip rhu-hist1)
for v in "${variants[@]}"; do
    case $v in
        rhu) make_variant rhu rhu ;;
        hist1) make_variant hist1 hist1 ;;
        upskip) make_variant upskip upskip ;;
        rhu-hist1) make_variant rhu-hist1 rhu+hist1 ;;
        *) echo "unknown variant: $v" >&2; exit 2 ;;
    esac
done
