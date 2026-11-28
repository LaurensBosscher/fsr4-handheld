#!/usr/bin/env bash
# prepare.sh [BACKEND...]: the Ayaneo 2 kit in build/kit, from scripts/build.sh's output and .cache/dl:
#   - helixsr-timing.exe, win10-helper.exe (--handheld: 1920x1200, 1920x1080, 1280x800 at Balanced, Performance, Ultra Performance)
#   - each backend DLL in dlls\<slot>\ (timed by the kit) and in fsr4-hybrid\<name>\ (loaded by the router)
#   - the router (dlls\hybrid\ with router/fsr4_hybrid.ini), amd_fidelityfx_loader_dx12.dll, the kit/ scripts
# BACKEND: which backends are timed (default all: lite-lossy lite-exact full-lossy full-exact hlx); every backend is still put in
# fsr4-hybrid\ so any route works. full-exact runs in the kit's reference slot 0-amd-fsr4: the other DLLs' pictures are measured
# against it, so leave it out only when picture lines are not needed.
set -euo pipefail
R=$(cd -- "$(dirname -- "$0")/.." && pwd)
OUT=$R/build/kit
B=$R/.cache/dl/backends
ALL="lite-lossy lite-exact full-lossy full-exact hlx"
TIMED=${*:-$ALL}

rm -rf "$OUT"; mkdir -p "$OUT/dlls" "$OUT/fsr4-hybrid"
cp "$R/build/timing-kit/out/helixsr-timing.exe" "$R/build/timing-kit/out/win10-helper.exe" "$OUT/"
cp "$R/.cache/dl/amd_fidelityfx_loader_dx12.dll" "$OUT/"
for name in $ALL; do
    mkdir -p "$OUT/fsr4-hybrid/$name" && cp -r "$B/$name/." "$OUT/fsr4-hybrid/$name/"
done
for name in $TIMED; do
    slot=$name; [ "$name" = full-exact ] && slot=0-amd-fsr4
    mkdir -p "$OUT/dlls/$slot" && cp -r "$B/$name/." "$OUT/dlls/$slot/"
done
mkdir -p "$OUT/dlls/hybrid"
cp "$R/build/router/amd_fidelityfx_upscaler_dx12.dll" "$R/router/fsr4_hybrid.ini" "$OUT/dlls/hybrid/"
cp "$R/router/fsr4_hybrid.ini" "$R"/kit/*.py "$R"/kit/*.sh "$R/kit/README.md" "$OUT/"
echo "build/kit: timed $(ls "$OUT/dlls" | tr '\n' ' ')($(du -sh "$OUT" | cut -f1))"
