#!/usr/bin/env bash
set -euo pipefail
cd -- "${1:?Usage: bash guidance-run.sh KIT}"
mkdir -p guidance-results
out=guidance-results
cat /sys/class/power_supply/{ADP1/online,BAT0/capacity} > "$out/power.txt"
printf 'scene\tframe\tmode\trun\tgpu\n' > "$out/timings.tsv"
modes=(off plain three one)
for scene in synthetic openarena; do
 count=3; [[ $scene != synthetic ]] || count=12
 for ((frame=0;frame<count;frame++)); do
  for pass in 0 1 2; do
   for i in 0 1 2 3; do
    mode=${modes[(i+pass+frame)%4]}; blend=blend.spv; alpha=0; post=()
    case $mode in
     plain) post=(post=post.spv);;
     three) post=(postmask=postmask.spv);;
     one) blend=blend-guidance.spv; alpha=1; post=(postmask=postmask-guidance.spv);;
    esac
    dst="$out/$scene-$frame-$mode.rgba"
    log=$(SPATIAL_RCAS_STOPS=0.777 SPATIAL_SMAA_RG8=1 SPATIAL_SMAA_GUIDANCE_ALPHA=$alpha ./aa-bench-guidance "$scene-$frame.rgba" "$dst" 1280 800 1920 1200 phase.f32 area.rgba search.rgba edge=edge-rg8.spv weights=weights-compact.spv "blend=$blend" scale=scale.spv "${post[@]}")
    [[ $log == *'RADV REMBRANDT'* ]]
    printf '%s\t%s\t%s\t%s\t%s\n' "$scene" "$frame" "$mode" "$pass" "$log" >> "$out/timings.tsv"
   done
  done
  cmp -s "$out/$scene-$frame-off.rgba" "$out/$scene-$frame-three.rgba" && { echo 'guided sharpening had no effect' >&2; exit 1; }
  gzip -1f "$out/$scene-$frame-"*.rgba
  echo "Measured $scene $frame"
 done
done
# Reproduce the old benchmark output with the old executable and confirm the diagnosis.
SPATIAL_RCAS_STOPS=0.777 ./aa-bench-rdna synthetic-0.rgba "$out/legacy.rgba" 1280 800 1920 1200 phase.f32 area.rgba search.rgba edge=edge.spv weights=weights.spv blend=blend.spv scale=scale.spv postmask=postmask.spv > "$out/legacy.txt"
gzip -1f "$out/legacy.rgba"
cat /sys/class/power_supply/{ADP1/online,BAT0/capacity} >> "$out/power.txt"
