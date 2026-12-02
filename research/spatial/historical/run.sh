#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
steam=$HOME/.steam/steam
proton="$steam/steamapps/common/Proton - Experimental/proton"
dll="$steam/steamapps/common/Lossless Scaling/Lossless.dll"
export STEAM_COMPAT_CLIENT_INSTALL_PATH="$steam" STEAM_COMPAT_DATA_PATH="$PWD/proton-prefix"
export SteamAppId=0 SteamGameId=0 WINEDEBUG=-all DXVK_LOG_LEVEL=info DXVK_LOG_PATH="$PWD"
export DISPLAY=:0
mkdir -p "$STEAM_COMPAT_DATA_PATH" results
power() {
  date -Is
  cat /sys/class/power_supply/{ADP1/online,BAT0/status,BAT0/capacity}
  sha256sum "$dll"
  grep -E '"buildid"' "$steam/steamapps/appmanifest_993090.acf"
  for p in /sys/class/drm/card*/device/power_dpm_force_performance_level; do cat "$p"; done
}
power > results/conditions.txt
run_vk() {
  local mode=$1 input=$2 out=$3
  local -a variants
  local scale=scale.spv stops=0.777 tile=16 strength=0 easu=0
  case "$mode" in
    fsr1) scale=easu.spv; stops=0.1; easu=1; variants=(post=post.spv);;
    cross12) variants=(post=post.spv);;
    directional) variants=(post=directional.spv);;
    smaa|smaa-guided)
      local post=post=post.spv
      [[ $mode != smaa-guided ]] || post=postmask=postmask.spv
      variants=(edge=edge.spv weights=weights.spv blend=blend.spv "scale=$scale" "$post")
      ;;
    mako-fp16|mako-fp32) scale=$mode.spv; tile=8; strength=1; variants=();;
  esac
  if [[ $mode != smaa* ]]; then variants=("scale=$scale" "${variants[@]}"); fi
  SPATIAL_SCALE_EASU=$easu SPATIAL_SCALE_TILE=$tile SPATIAL_SCALE_STRENGTH=$strength \
  SPATIAL_RCAS_STOPS=$stops SPATIAL_POST_STRENGTH=0.558 \
    ./aa-bench "$input" "$out" 1280 800 1920 1200 phase.f32 area.rgba search.rgba "${variants[@]}"
}
run_ls() {
  local mode=$1 input=$2 out=$3
  local q=${mode##*-} path=${mode#ls1-}
  path=${path%-*}
  "$proton" run "$PWD/ls1.exe" "Z:$dll" "Z:$PWD/$input" "Z:$PWD/$out" 1280 800 1920 1200 "$q" "$path" --timing >"results/$mode.proton.log" 2>&1
  cat "$out.timing.txt"
  rm "$out.timing.txt"
}
ls_modes=(ls1-performance-0 ls1-performance-2 ls1-performance-4 ls1-full-0 ls1-full-2 ls1-full-4)
if ! run_ls ls1-full-2 synthetic-0.rgba smoke.rgba; then
  cat results/ls1-full-2.proton.log >&2
  echo 'LS1 smoke failed; continuing native rows' >&2
  ls_modes=()
fi
if [[ -f smoke.rgba ]]; then rm smoke.rgba; fi
modes=(fsr1 cross12 directional smaa smaa-guided mako-fp16 mako-fp32 "${ls_modes[@]}")
printf 'frame\tmode\tgpu\n' > results/timings.tsv
index=0
for input in synthetic-{0,1,2}.rgba openarena-{0,1,2}.rgba; do
  frame=${input%.rgba}
  for ((m=0; m<${#modes[@]}; m++)); do
    mode=${modes[(index+m)%${#modes[@]}]}
    out=results/$frame-$mode.rgba
    fn=run_vk
    [[ $mode != ls1-* ]] || fn=run_ls
    if log=$($fn "$mode" "$input" "$out") && [[ $(stat -c %s "$out") == 9216000 ]] && [[ $log == *' ms median '* ]]; then
      printf '%s\t%s\t%s\n' "$frame" "$mode" "$log" | tee -a results/timings.tsv
      # Keep image-quality inputs small; the original frames remain on the workstation.
      gzip -1 "$out"
    else
      echo "FAILED $frame $mode: $log" | tee -a results/errors.txt >&2
    fi
  done
  index=$((index+1))
done
power >> results/conditions.txt
cp -f ls1_d3d11.log results/ 2>/dev/null || true
