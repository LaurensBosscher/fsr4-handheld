# SPDX-License-Identifier: GPL-2.0-or-later
# source tools/dxil/env.sh: sets ROOT, DXC_DIR, DXC, DXILASM and the two helpers.
# DXC_DIR may be set before sourcing (default: .cache/dl/dxc, the DXC 1.9.2609.5 Linux release).
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
DXC_DIR=${DXC_DIR:-$ROOT/.cache/dl/dxc}
export LD_LIBRARY_PATH=$DXC_DIR/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
DXC=$DXC_DIR/bin/dxc
DXILASM=${DXILASM:-$ROOT/build/dxil/dxilasm}

ensure_dxilasm() {
    [[ -x $DXILASM ]] && return 0
    [[ -x $DXC ]] || { echo "DXC not found in $DXC_DIR (set DXC_DIR)" >&2; return 1; }
    mkdir -p "$(dirname -- "$DXILASM")"
    g++ -std=c++17 -O1 -I"$DXC_DIR/include" \
        "$ROOT/third_party/overrides/windows/tools/dxilasm.cpp" -ldl -o "$DXILASM"
}

dxil_disasm() {  # <in.dxil> <out.ll>
    "$DXC" -dumpbin "$1" > "$2"
}

dxil_asm() {     # <in.ll> <out.dxil>; the assembler validates and signs the container
    ensure_dxilasm || return 1
    "$DXILASM" "$DXC_DIR/lib/libdxcompiler.so" "$1" "$2"
}
