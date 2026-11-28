#!/usr/bin/env bash
# build.sh: the router's native routing test, the router DLL (build/router/) and the timing kit (build/timing-kit/out/).
# Needs scripts/bootstrap.sh first.
set -euo pipefail
R=$(cd -- "$(dirname -- "$0")/.." && pwd)
MINGW_BIN=$R/.cache/toolchain/llvm-mingw-20261117-ucrt-ubuntu-22.04-x86_64/bin
F=$R/build/timing-kit/third_party/ffx
[ -x "$MINGW_BIN/x86_64-w64-mingw32-clang" ] && [ -d "$F" ] || { echo "run scripts/bootstrap.sh first" >&2; exit 1; }
mkdir -p "$R/build/router"

cc -std=c11 -O1 -Wall -Wextra -o "$R/build/router/test_core" "$R/router/src/test_core.c" "$R/router/src/hybrid_core.c" -lm
"$R/build/router/test_core" | tail -1

"$MINGW_BIN/x86_64-w64-mingw32-clang" -std=c11 -O2 -Wall -Wextra -shared -I"$F" -I"$R/router/src" \
    "$R/router/src/fsr4_hybrid.c" "$R/router/src/hybrid_core.c" "$R/router/src/ngx_backend.c" \
    -o "$R/build/router/amd_fidelityfx_upscaler_dx12.dll" -static-libgcc
echo "built build/router/amd_fidelityfx_upscaler_dx12.dll"

MINGW_BIN=$MINGW_BIN "$R/build/timing-kit/build.sh"
