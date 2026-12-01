#!/usr/bin/env bash
# OPENARENA_ROOT has usr/lib/ioquake3, usr/lib/openarena and any private runtime libraries.
set -euo pipefail
if (( $# < 3 )); then
    echo "Usage: $0 OPENARENA_ROOT GAME_LOG BENCHMARK [ARGS...]" >&2
    exit 2
fi
root=$(realpath "$1")
log=$(realpath "$2")
shift 2
lib=$root/usr/lib
profile=$(mktemp -d "$root/profile-bench.XXXXXX")
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
setsid env -u DISPLAY -u WAYLAND_DISPLAY gamescope --backend headless \
    -w 1280 -h 800 -W 1920 -H 1200 -r 60 -- \
    env LD_LIBRARY_PATH="$lib/x86_64-linux-gnu:$lib/ioquake3" SDL_VIDEODRIVER=x11 \
    "$lib/ioquake3/ioquake3" +set fs_basepath "$lib/openarena" +set fs_homepath "$profile" \
    +set com_basegame baseoa +set r_mode -1 +set r_customwidth 1280 +set r_customheight 800 \
    +set r_fullscreen 1 +set cl_renderer opengl2 +set r_ext_multisample 0 +set r_multisample 0 \
    +set r_fxaa 0 +set s_initsound 0 +set com_maxfps 120 +set bot_minplayers 8 +map oa_dm3 >"$log" 2>&1 &
load=$!
cleanup() {
    kill -TERM -- "-$load" 2>/dev/null || true
    wait "$load" 2>/dev/null || true
    rm -r -- "$profile"
}
trap cleanup EXIT
ready=0
for ((i=0; i<60; ++i)); do
    if grep -q 'CL_InitCGame:' "$log" && grep -qi 'GL_RENDERER: .*radeonsi.*rembrandt' "$log"; then
        ready=1
        break
    fi
    kill -0 "$load" 2>/dev/null || break
    sleep .25
done
if (( ! ready )); then
    echo "OpenArena did not initialize on Rembrandt; see $log" >&2
    exit 1
fi
"$@"
kill -0 "$load"
