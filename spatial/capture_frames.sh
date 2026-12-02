#!/bin/bash
# capture_frames.sh [minutes] [interval_s]: on the Ayaneo (gamescope session), save a lossless PNG of the composited
# output every interval_s seconds while a game (not the Steam UI, app 769) has focus. Frames go to
# ${OUT:-~/fsr1plus/frames}/<appid>/<time>.png; a frame identical to the previous one of that app (paused menu) is dropped.
# Ground truth for the spatial-upscaler tests, so the game must render at the output size (1:1, no upscaler).
# Device-only: needs an active gamescope session, xprop and gamescopectl. It writes only under $out.
minutes=${1:-60}
interval=${2:-4}
for tool in xprop gamescopectl; do
    command -v "$tool" >/dev/null || { echo "missing $tool (run inside the gamescope session)" >&2; exit 1; }
done
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
export GAMESCOPE_WAYLAND_DISPLAY=${GAMESCOPE_WAYLAND_DISPLAY:-gamescope-0}
out=${OUT:-$HOME/fsr1plus/frames}
mkdir -p "$out"
end=$(( $(date +%s) + minutes * 60 ))
declare -A last
while [ "$(date +%s)" -lt "$end" ]; do
    app=$(DISPLAY=:0 xprop -root GAMESCOPE_FOCUSED_APP 2>/dev/null | grep -oE '[0-9]+$')
    if [ -n "$app" ] && [ "$app" != 0 ] && [ "$app" != 769 ]; then
        mkdir -p "$out/$app"
        f="$out/$app/$(date +%H%M%S).png"
        gamescopectl screenshot "$f" >/dev/null 2>&1
        for _ in 1 2 3 4 5 6 7 8 9 10; do [ -s "$f" ] && break; sleep 0.3; done
        if [ -s "$f" ]; then
            h=$(md5sum < "$f" | cut -c1-32)
            if [ "${last[$app]}" = "$h" ]; then rm -f "$f"; else last[$app]=$h; echo "$(date +%T) $app $(basename "$f")"; fi
        fi
    fi
    sleep "$interval"
done
