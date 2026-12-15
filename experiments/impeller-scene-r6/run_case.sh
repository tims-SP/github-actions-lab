#!/usr/bin/env bash
set -euo pipefail
bundle="$PWD/probe/build/linux/x64/$(cat evidence/build-mode.txt)/bundle"
app=0
cleanup(){ if [[ "$app" != 0 ]];then kill "$app" 2>/dev/null || true;wait "$app" 2>/dev/null || true;fi; }
trap cleanup EXIT
api=$1;variant=$2;w=$3;h=$4;n=$5;group=$6;kind=$7;profile=$8;validation=$9
export PATH_MODE=texture;if [[ "$variant" == flutter_ubo ]];then export PATH_MODE=ubo;fi
export HOST_API=$api DRAW_MODE=$variant DIRECT_WIDTH=$w DIRECT_HEIGHT=$h DIRECT_COUNT=$n RESOURCE_PROFILE=$profile RESOURCE_KIND=$kind
if [[ "$group" == smoke && ( "$profile" == continuous || "$profile" == sparse || "$profile" == scroll || "$profile" == zoom ) ]];then export CAPTURE_MID=1;else export CAPTURE_MID=0;fi
export DIRECT_OUT="$PWD/evidence/$group/$kind/$profile/$variant";mkdir -p "$DIRECT_OUT"
log="$DIRECT_OUT/$w-$h-$n.log"; json="$DIRECT_OUT/direct-$w-$h-$n.json"; midjson="$DIRECT_OUT/mid-$w-$h-$n.json"
rm -f "$DIRECT_OUT/ack-$w-$h-$n" "$DIRECT_OUT/ack-mid-$w-$h-$n" "$json" "$midjson"
if [[ "$variant" == gpui_native ]];then fixture/target/release/gpui-native-window > "$log" 2>&1 & app=$!
else ./gpu-host "$bundle/data/flutter_assets" "$bundle/data/icudtl.dat" "$bundle/lib/libapp.so" > "$log" 2>&1 & app=$!;fi
if [[ "$CAPTURE_MID" == 1 ]];then
 for i in $(seq 1 1150); do
  if test -s "$midjson";then break;fi
  if ! kill -0 "$app" 2>/dev/null;then cat "$log";exit 1;fi
  sleep .05
 done
 test -s "$midjson" || { cat "$log"; kill "$app" || true; exit 2; }
 ./verify-window "$w" "$h" "$DIRECT_OUT/mid-$w-$h-$n.rgb" | tee "$DIRECT_OUT/mid-pixels-$w-$h-$n.log"
 touch "$DIRECT_OUT/ack-mid-$w-$h-$n"
fi
for i in $(seq 1 1150); do
  if test -s "$json";then break;fi
  if ! kill -0 "$app" 2>/dev/null;then cat "$log";exit 1;fi
  sleep .1
done
test -s "$json" || { cat "$log"; kill "$app" || true; exit 2; }
./verify-window "$w" "$h" "$DIRECT_OUT/actual-$w-$h-$n.rgb" | tee "$DIRECT_OUT/pixels-$w-$h-$n.log"
touch "$DIRECT_OUT/ack-$w-$h-$n"
if ! wait "$app";then cat "$log";exit 4;fi;app=0;cat "$log"
if [[ "$variant" == gpui_native ]];then grep GPUI_NATIVE_CLEAN_SHUTDOWN "$log";grep GPUI_NATIVE_READY "$log"
else grep P2_CLEAN_SHUTDOWN "$log";grep "R6_RES_CLEANUP.*live=0" "$log";grep "P2_PRESENTS 210" "$log";grep -E "Using the Impeller rendering backend \(VulkanSDF\)" "$log";fi
if grep -Ei "Validation Error|VUID-[A-Za-z]|VK_FAIL|EGL_FAIL|ENGINE_FAIL|TRACE_FAIL|DYN_FAIL|R6_FAIL|WATCHDOG|GPU completion gate failed" "$log";then exit 3;fi
