#!/usr/bin/env bash
# Steam launch options: ~/fsr1plus/gamescope-test/gamescope-ab.sh phase %command%
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")" && pwd)
mode=${1:-}
sharpness=10
case "$mode" in
    phase|phase-fused) filter=nis ;;
    phase-sharp|phase-sharp-denoise|phase-sharp-luma|phase-sharp-directional) filter=fsr; sharpness=1 ;;
    fsr|sgsr) filter=$mode ;;
    *) printf 'Usage: %s {phase|phase-fused|phase-sharp|phase-sharp-denoise|phase-sharp-luma|phase-sharp-directional|fsr|sgsr} GAME [ARGS...]\n' "$0" >&2; exit 2 ;;
esac
shift
if (( $# == 0 )); then printf 'Missing game command\n' >&2; exit 2; fi
case "${SPATIAL_INPUT:-800p}" in
    800p) input=(1280 800) ;;
    960p) input=(1536 960) ;;
    *) printf 'Unsupported SPATIAL_INPUT: %s (expected 800p or 960p)\n' "$SPATIAL_INPUT" >&2; exit 2 ;;
esac
if ! (cd "$root" && sha256sum --check --status gamescope.sha256); then
    printf 'Gamescope trial binary does not match the packaged override.\n' >&2
    exit 1
fi
backend=${SPATIAL_GAMESCOPE_BACKEND:-}
if [[ -z $backend ]]; then
    backend=wayland
    if [[ -n ${SteamGameId:-} && -n ${GAMESCOPE_WAYLAND_DISPLAY:-} && -n ${DISPLAY:-} ]]; then
        backend=sdl
    fi
fi
host=(DISABLE_GAMESCOPE_WSI=1)
game=(env -u MESA_SPIRV_READ_PATH -u DISABLE_GAMESCOPE_WSI)
if [[ -v DISABLE_GAMESCOPE_WSI ]]; then
    game+=("DISABLE_GAMESCOPE_WSI=$DISABLE_GAMESCOPE_WSI")
fi
case "$backend" in
    wayland)
        export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
        export WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-gamescope-0}
        if [[ ! -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" && ! -S "$WAYLAND_DISPLAY" ]]; then
            printf 'No parent Wayland socket: %s\n' "$WAYLAND_DISPLAY" >&2; exit 1
        fi
        ;;
    sdl)
        : "${DISPLAY:?SDL nesting needs the Game Mode X11 display}"
        host+=(SDL_VIDEODRIVER=x11)
        game=(env -u SDL_VIDEODRIVER "${game[@]}")
        if [[ -v SDL_VIDEODRIVER ]]; then
            game+=("SDL_VIDEODRIVER=$SDL_VIDEODRIVER")
        fi
        ;;
    headless) ;;
    *) printf 'Unsupported trial backend: %s\n' "$backend" >&2; exit 2 ;;
esac
# Apply replacement only to the nested compositor, never to the game.
mesa=()
case "$mode" in
    phase) mesa+=(MESA_SPIRV_READ_PATH="$root/replace") ;;
    phase-fused) mesa+=(MESA_SPIRV_READ_PATH="$root/replace-fused") ;;
    phase-sharp) mesa+=(MESA_SPIRV_READ_PATH="$root/replace-sharp") ;;
    phase-sharp-denoise) mesa+=(MESA_SPIRV_READ_PATH="$root/replace-denoise") ;;
    phase-sharp-luma) mesa+=(MESA_SPIRV_READ_PATH="$root/replace-luma") ;;
    phase-sharp-directional) mesa+=(MESA_SPIRV_READ_PATH="$root/replace-directional") ;;
esac
exec env -u MESA_SPIRV_READ_PATH "${host[@]}" "${mesa[@]}" MESA_SHADER_CACHE_DISABLE=1 "$root/gamescope" \
    --backend "$backend" -w "${input[0]}" -h "${input[1]}" -W 1920 -H 1200 \
    -r 60 -F "$filter" --sharpness "$sharpness" -- \
    "${game[@]}" MESA_SHADER_CACHE_DISABLE="${MESA_SHADER_CACHE_DISABLE:-0}" "$@"
