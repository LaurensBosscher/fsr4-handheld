#!/usr/bin/env bash
# prepare.sh [BACKEND...]: the Ayaneo 2 kit in build/kit, from scripts/build.sh's output and .cache/dl:
#   - helixsr-timing.exe, win10-helper.exe (--handheld: 1920x1200, 1920x1080, 1280x800 at Balanced, Performance, Ultra Performance)
#   - each backend DLL in dlls\<slot>\ (timed by the kit) and in fsr4-hybrid\<name>\ (loaded by the router)
#   - the router (dlls\hybrid\ with router/fsr4_hybrid.ini), amd_fidelityfx_loader_dx12.dll, the kit/ scripts
# BACKEND: which backends are timed (default all: lite-lossy lite-exact full-lossy full-exact hlx); every backend is still put in
# fsr4-hybrid\ so any route works. full-exact runs in the kit's reference slot 0-amd-fsr4: the other DLLs' pictures are measured
# against it, so leave it out only when picture lines are not needed.
# Also accepted: fsr31 (full-exact with kit-env.txt KIT_FFX_VERSION=3.1: the same DLL's FSR 3.1 version) and xess (libxess.dll
# from .cache/dl/xess, a XeSS slot). KIT_OUT=<dir> puts the kit elsewhere than build/kit.
set -euo pipefail
R=$(cd -- "$(dirname -- "$0")/.." && pwd)
OUT=${KIT_OUT:-$R/build/kit}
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
    slot=$name
    case $name in
        full-exact) slot=0-amd-fsr4; mkdir -p "$OUT/dlls/0-amd-fsr4" && cp -r "$B/full-exact/." "$OUT/dlls/0-amd-fsr4/" ;;
        fsr31)      mkdir -p "$OUT/dlls/fsr31" && cp -r "$B/full-exact/." "$OUT/dlls/fsr31/"
                    printf 'KIT_FFX_VERSION=3.1\n' > "$OUT/dlls/fsr31/kit-env.txt" ;;      # the DLL's FSR 3.1.5 version, not its FSR 4
        xess)       [ -f "$R/.cache/dl/xess/bin/libxess.dll" ] || { echo "no .cache/dl/xess/bin/libxess.dll: run scripts/bootstrap.sh first" >&2; exit 1; }
                    mkdir -p "$OUT/dlls/xess" && cp "$R/.cache/dl/xess/bin/libxess.dll" "$R/.cache/dl/xess/LICENSE.txt" "$OUT/dlls/xess/" ;;
        *)          mkdir -p "$OUT/dlls/$slot" && cp -r "$B/$name/." "$OUT/dlls/$slot/" ;;
    esac
done
mkdir -p "$OUT/dlls/hybrid"
cp "$R/build/router/amd_fidelityfx_upscaler_dx12.dll" "$R/router/fsr4_hybrid.ini" "$OUT/dlls/hybrid/"
cp "$R/router/fsr4_hybrid.ini" "$R"/kit/*.py "$R"/kit/*.sh "$R/kit/README.md" "$OUT/"
echo "$OUT: timed $(ls "$OUT/dlls" | tr '\n' ' ')($(du -sh "$OUT" | cut -f1))"
