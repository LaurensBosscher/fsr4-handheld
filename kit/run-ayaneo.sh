#!/usr/bin/env bash
# run-ayaneo.sh: the nine Ayaneo 2 targets (1920x1200, 1920x1080, 1280x800; Balanced, Performance, Ultra Performance) for every
# DLL in dlls\, in up to three passes, each in runs/<pass>/ (console.txt, results-*.txt, results-raw.txt):
#   base    as the machine is (the TDP manager's limit; on the Ayaneo SimpleDeckyTDP's AC profile)
#   wave32  the same with RADV_PERFTEST=cswave32 (compute shaders 32 lanes wide instead of 64)
#   15w     the same at a 15 W limit (ryzenadj, reapplied every 2 s against other tools; set back to RESTORE_W after)
# PASSES="base wave32 15w" (default) picks the passes, MINUTES (default 40) the length of each, LOW_W / RESTORE_W the limits in W.
set -u
K=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$K" || exit 1
export PROTON_PREFIX=${PROTON_PREFIX:-$HOME/.cache/fsr4-hybrid-pfx}      # not in the kit: Proton cannot make a prefix on NTFS
mkdir -p "$PROTON_PREFIX"
PASSES=${PASSES:-base wave32 15w}
LOW_W=${LOW_W:-15}
RESTORE_W=${RESTORE_W:-30}

limit() {      # ryzenadj needs root; sudo -n uses the keep-alive below
    local mw=$(($1 * 1000))
    sudo -n ryzenadj --stapm-limit=$mw --fast-limit=$mw --slow-limit=$mw >/dev/null 2>&1
}
keepalive=
case " $PASSES " in *" 15w "*)
    command -v ryzenadj >/dev/null || { echo "the 15w pass needs ryzenadj; run with PASSES=\"base wave32\""; exit 1; }
    sudo -v || exit 1      # the one password prompt, at the start: the 15w pass comes last
    (while sleep 60; do sudo -n -v; done) & keepalive=$! ;;
esac

for pass in $PASSES; do
    dir=$K/runs/$pass
    rm -rf "$dir"; mkdir -p "$dir"
    rm -f "$K"/results-*.txt "$K/results-raw.txt"
    holder=
    case $pass in
        base)   env= ;;
        wave32) env="RADV_PERFTEST=${RADV_PERFTEST:+$RADV_PERFTEST,}cswave32" ;;
        15w)    env=
                limit "$LOW_W" || { echo "15w: ryzenadj failed, pass skipped" | tee "$dir/console.txt"; continue; }
                (while sleep 2; do limit "$LOW_W"; done) & holder=$! ;;
        *)      echo "unknown pass $pass (base, wave32, 15w)"; continue ;;
    esac
    echo "$(date '+%H:%M') pass $pass${env:+ ($env)}: ${MINUTES:-40} minutes"
    env $env "$K/run-proton.sh" "$K" --handheld --no-questions --minutes "${MINUTES:-40}" "$@"
    [ "$pass" = 15w ] && sudo -n ryzenadj -i 2>/dev/null | grep -iE 'stapm limit|ppt limit (fast|slow)' > "$dir/power.txt"
    if [ -n "$holder" ]; then kill "$holder"; wait "$holder" 2>/dev/null; limit "$RESTORE_W"; fi
    mv "$K/console.txt" "$K"/results-*.txt "$dir/" 2>/dev/null
    echo "$(date '+%H:%M') pass $pass done: $(ls "$dir" | tr '\n' ' ')"
done
[ -n "$keepalive" ] && kill "$keepalive"
exit 0
