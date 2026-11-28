#!/usr/bin/env bash
# bootstrap.sh: everything the build needs that is not in git, into .cache/ and third_party/ (both ignored):
#   - llvm-mingw 20261117 (ucrt), the toolchain the kit and the router are built with
#   - HelixSR's timing kit at a01c031 (third_party/helixsr), patched copy in build/timing-kit (timing-kit/handheld.patch)
#   - the overrides repo (third_party/overrides): reference only, its docs, research and tools
#   - the backend DLLs (.cache/dl/backends/<name>) and the FFX loader (.cache/dl/amd_fidelityfx_loader_dx12.dll)
#   - Intel's XeSS SDK 2.1.1 (.cache/dl/xess: headers + libxess.dll; its headers are copied to build/timing-kit/third_party-xess)
# Safe to run again: whatever is already there is kept.
set -euo pipefail
R=$(cd -- "$(dirname -- "$0")/.." && pwd)
C=$R/.cache
mkdir -p "$C/dl" "$R/third_party" "$R/build"

get() { curl -sSL --retry 5 --fail -o "$1" "$2"; }

LM=llvm-mingw-20261117-ucrt-ubuntu-22.04-x86_64
if [ ! -x "$C/toolchain/$LM/bin/x86_64-w64-mingw32-clang" ]; then
    mkdir -p "$C/toolchain"
    get "$C/toolchain/lm.tar.xz" "https://github.com/mstorsjo/llvm-mingw/releases/download/20261117/$LM.tar.xz"
    tar -xJf "$C/toolchain/lm.tar.xz" -C "$C/toolchain" && rm "$C/toolchain/lm.tar.xz"
fi

HELIXSR_REV=a01c031      # the last commit touching timing-kit/ when the patch was made
if [ ! -d "$R/third_party/helixsr/.git" ]; then
    git clone -q --filter=blob:none --sparse https://github.com/lonewolf0622/HelixSR.git "$R/third_party/helixsr"
    git -C "$R/third_party/helixsr" sparse-checkout set timing-kit
fi
git -C "$R/third_party/helixsr" checkout -q "$HELIXSR_REV"
rm -rf "$R/build/timing-kit"
cp -r "$R/third_party/helixsr/timing-kit" "$R/build/timing-kit"
(cd "$R/build" && patch -p1 -s < "$R/timing-kit/handheld.patch")

[ -d "$R/third_party/overrides/.git" ] ||
    git clone -q --depth 1 https://github.com/zgauthier2000/fsr4-shader-performance-overrides.git "$R/third_party/overrides"

B=$C/dl/backends
if [ ! -f "$B/lite-lossy/amd_fidelityfx_upscaler_dx12.dll" ]; then
    get "$C/dl/igpu-rdna2.zip" https://github.com/zgauthier2000/fsr4-shader-performance-overrides/releases/download/dll-2026-11-22/fsr4.1.2-igpu-cyboman-rdna2-2026-11-22.zip
    rm -rf "$C/dl/ovr" && unzip -q "$C/dl/igpu-rdna2.zip" -d "$C/dl/ovr"
    for pair in lite-lossy:4.1.2l-lossy lite-exact:4.1.2l-exact full-lossy:lossy full-exact:exact; do
        mkdir -p "$B/${pair%%:*}" && cp "$C/dl/ovr/${pair#*:}/amd_fidelityfx_upscaler_dx12.dll" "$B/${pair%%:*}/"
    done
fi
if [ ! -f "$B/hlx/amd_fidelityfx_upscaler_dx12.dll" ]; then
    get "$C/dl/HelixSR-3.4.1.zip" https://github.com/lonewolf0622/HelixSR/releases/download/v3.4.1/HelixSR-3.4.1.zip
    echo "31ab3fcee0aa385712c123c6717dc579c60aeaeff40f705dbe91753f96ac46da  $C/dl/HelixSR-3.4.1.zip" | sha256sum -c --quiet
    rm -rf "$C/dl/hlx" && unzip -q "$C/dl/HelixSR-3.4.1.zip" -d "$C/dl/hlx"
    mkdir -p "$B/hlx" && cp -r "$C/dl/hlx/HelixSR-3.4.1/HLX-FSR4/." "$B/hlx/"
fi
if [ ! -f "$C/dl/xess/bin/libxess.dll" ] || [ ! -f "$C/dl/xess/inc/xess/xess.h" ]; then
    get "$C/dl/XeSS_SDK_2.1.1.zip" https://github.com/intel/xess/releases/download/v2.1.1/XeSS_SDK_2.1.1.zip
    echo "afbcd939160cbd7c5c6db4c4c6f79cab482492be23582b938f280d94561c9d40  $C/dl/XeSS_SDK_2.1.1.zip" | sha256sum -c --quiet
    rm -rf "$C/dl/xess" && mkdir -p "$C/dl/xess"
    unzip -q "$C/dl/XeSS_SDK_2.1.1.zip" -d "$C/dl/xess" 'inc/xess/*' 'bin/libxess.dll' 'LICENSE.txt'
fi
rm -rf "$R/build/timing-kit/third_party-xess" && mkdir -p "$R/build/timing-kit/third_party-xess"
cp -r "$C/dl/xess/inc" "$C/dl/xess/LICENSE.txt" "$R/build/timing-kit/third_party-xess/"
if [ ! -f "$C/dl/amd_fidelityfx_loader_dx12.dll" ]; then
    get "$C/dl/kit.tgz" https://github.com/zgauthier2000/fsr4-shader-performance-overrides/releases/download/timing-kit-2026-11-14/fsr4-timing-kit-linux-2026-11-14.tar.gz
    tar -xzf "$C/dl/kit.tgz" -C "$C/dl" fsr4-timing-kit-linux/amd_fidelityfx_loader_dx12.dll
    mv "$C/dl/fsr4-timing-kit-linux/amd_fidelityfx_loader_dx12.dll" "$C/dl/" && rmdir "$C/dl/fsr4-timing-kit-linux" && rm "$C/dl/kit.tgz"
fi
echo "bootstrap done: toolchain, build/timing-kit (HelixSR $HELIXSR_REV + handheld.patch), backends: $(ls "$B" | tr '\n' ' '), XeSS $C/dl/xess"
