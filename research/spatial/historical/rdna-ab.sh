#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
mkdir -p rdna-results
cat /sys/class/power_supply/{ADP1/online,BAT0/capacity} >rdna-results/power.txt
scratch=$(mktemp -d "$PWD/rdna.XXXXXX")
trap 'rm -r "$scratch"' EXIT
export SPATIAL_RCAS_STOPS=0.777
run() {
  local path=$1 variant=$2 source=$3 dest=$4 row=$5
  local dim=(1280 800 1920 1200)
  [[ $source != partial.rgba ]] || dim=(38 34 57 51)
  local edge=edge.spv weight=weights.spv post=post=post.spv packed=0
  if [[ $variant == rg8* ]]; then edge=edge-rg8.spv; packed=1; fi
  case "$variant" in
    *-skip*) weight=weights-skip.spv;;
    *-compact*) weight=weights-compact.spv;;
  esac
  if [[ $path == guided ]]; then
    post=postmask=postmask.spv
    [[ $variant != *quad ]] || post=postmask=postmask-quad.spv
  fi
  local log
  log=$(SPATIAL_SMAA_RG8=$packed ./aa-bench-rdna "$source" "$dest" "${dim[@]}" phase.f32 area.rgba search.rgba \
    "edge=$edge" "weights=$weight" blend=blend.spv scale=scale.spv "$post")
  [[ $log == *'RADV REMBRANDT'* ]]
  if [[ $row != test ]]; then printf '%s\t%s\t%s\t%s\t%s\n' "$row" "${source%.rgba}" "$path" "$variant" "$log" >>rdna-results/timings.tsv; fi
}
printf 'round\tframe\tpath\tvariant\tgpu\n' >rdna-results/timings.tsv
for input in partial.rgba synthetic-{0,1,2}.rgba openarena-{0,1,2}.rgba; do
  for path in plain guided; do
    modes=(reference skip compact rg8 rg8-skip rg8-compact)
    if [[ $path == guided ]]; then modes+=(quad rg8-quad rg8-skip-quad rg8-compact-quad); fi
    run "$path" reference "$input" "$scratch/reference" test
    for round in 0 1 2; do
      for ((n=0;n<${#modes[@]};n++)); do
        variant=${modes[(n+round*3)%${#modes[@]}]}
        row=$round
        [[ $input != partial.rgba ]] || row=test
        run "$path" "$variant" "$input" "$scratch/variant" "$row"
        cmp "$scratch/reference" "$scratch/variant" || { echo "Mismatch: $input $path $variant" >&2; exit 1; }
      done
    done
    echo "Verified $input $path (${#modes[@]} variants × 3)"
  done
done
cat /sys/class/power_supply/{ADP1/online,BAT0/capacity} >>rdna-results/power.txt
