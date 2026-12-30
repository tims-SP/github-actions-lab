#!/usr/bin/env bash
set -euxo pipefail
mode=$1
mkdir -p out
python3 src/restore.py
if [[ "$mode" == prepare ]]; then
 curl -fL --retry 3 https://github.com/wasm-micro-runtime/wasm-micro-runtime/releases/download/WAMR-2.4.6/wamrc-2.4.6-x86_64-ubuntu-22.04.tar.gz | tar -xz
 w=$(find . -type f -name wamrc | head -1);chmod +x "$w";"$w" --version
 for kind in ordinary xip;do
  flags=(--target=aarch64v8 --target-abi=gnu --cpu=generic --cpu-features=+reserve-x18 --opt-level=3 --size-level=0 --bounds-checks=1)
  if [[ "$kind" == xip ]];then flags+=(--xip);fi
  if { time "$w" "${flags[@]}" -o "out/$kind.aot" guest.wasm; } >"out/$kind.compile.log" 2>&1;then
   echo PASS_AOT_COMPILE "$kind";wc -c "out/$kind.aot"
  else cat "out/$kind.compile.log";echo FAIL_AOT_COMPILE "$kind";fi
 done
 sha256sum guest.wasm trace.bin out/*.aot
 test -s out/ordinary.aot
 exit
fi
test "$(uname -m)" = arm64
test -s out/ordinary.aot
test -s generated/app.c
git clone --depth 1 --branch WAMR-2.4.6 https://github.com/wasm-micro-runtime/wasm-micro-runtime.git wamr
flagset=(-DCMAKE_SYSTEM_NAME=iOS "-DCMAKE_OSX_SYSROOT=$(xcrun --sdk iphonesimulator --show-sdk-path)" -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=17.0 -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY -DCMAKE_BUILD_TYPE=Release -DWAMR_BUILD_TARGET=AARCH64 -DWAMR_BUILD_INTERP=0 -DWAMR_BUILD_AOT=1 -DWAMR_BUILD_JIT=0 -DWAMR_BUILD_FAST_JIT=0 -DWAMR_BUILD_LIBC_WASI=1 -DWAMR_BUILD_REF_TYPES=1 -DWAMR_BUILD_LIBC_BUILTIN=0 -DWAMR_DISABLE_HW_BOUND_CHECK=1)
cmake -S wamr/product-mini/platforms/darwin -B wamr-ios "${flagset[@]}"
cmake --build wamr-ios --target vmlib -j 4
a=$(find wamr-ios -name libvmlib.a -o -name libiwasm.a | head -1);test -s "$a"
python3 - <<'PY'
from pathlib import Path
s=Path("src/runner.c").read_text()
s=s.replace('char bundle[4096];','char bundle[4096], guest_bundle[4096];')
s=s.replace('tf=bundle;','tf=bundle;snprintf(guest_bundle,sizeof(guest_bundle),"%.*s/guest.aot",(int)(s-argv[0]),argv[0]);gf=guest_bundle;')
Path("out/ios-runner.c").write_text(s)
# For XIP use only the prelinked, signed, immutable AOT artifact; stock WAMR loader.
a=s.index('static void startup(const char*path){',s.index('static NativeSymbol symbols[]'))
b=s.index('static uint32_t ncall(',a)
s=s[:a]+'''extern const unsigned char cavetto_aot_start[],cavetto_aot_end[];
static void startup(const char*path){
 (void)path;ck(wasm_runtime_init(),"runtime init");
 uint32_t n=(uint32_t)(cavetto_aot_end-cavetto_aot_start);
 ck(wasm_runtime_is_xip_file(cavetto_aot_start,n),"XIP file");
 char error[256]={0};LoadArgs args={0};args.wasm_binary_freeable=true;
 wamr_module=wasm_runtime_load_ex((uint8_t*)cavetto_aot_start,n,&args,error,sizeof(error));
 if(!wamr_module)fprintf(stderr,"XIP LOAD %s\\n",error);
 ck(wamr_module!=NULL,"XIP module");
}
'''+s[b:]
Path("out/ios-xip.c").write_text(s)
PY
common=(-target arm64-apple-ios17.0-simulator -O3 -ffp-contract=off)
xcrun --sdk iphonesimulator clang "${common[@]}" -DNATIVE_WAMR -I wamr/core/iwasm/include out/ios-runner.c "$a" -o out/ordinary-runner
cp out/ordinary.aot out/guest.aot
# All executions use standard Simulator launch and the unmodified WAMR runtime.
if bash ios-local/sim.sh ordinary out/ordinary-runner out/guest.aot trace.bin;then echo RUN_FINISHED ordinary;else echo RUN_FAILED ordinary;fi
if [[ -s out/xip.aot ]];then
 cat >out/xip.S <<'ASM'
.section __TEXT,__cavetto,regular,pure_instructions
.p2align 4
.globl _cavetto_aot_start
.globl _cavetto_aot_end
_cavetto_aot_start:
.incbin "out/xip.aot"
_cavetto_aot_end:
ASM
 if xcrun --sdk iphonesimulator clang "${common[@]}" -DNATIVE_WAMR -I wamr/core/iwasm/include out/ios-xip.c out/xip.S "$a" -o out/xip-runner;then
  otool -l out/xip-runner | grep -A 4 __cavetto || true
  if bash ios-local/sim.sh xip out/xip-runner trace.bin;then echo RUN_FINISHED xip;else echo RUN_FAILED xip;fi
 else echo FAIL_XIP_LINK;fi
fi
# Same runner, same WASM, same host/SDK, same inputs and 8 rounds.
xcrun --sdk iphonesimulator clang "${common[@]}" -DSTATIC_WASM2C -DWASM_RT_USE_MMAP=0 -DWASM_RT_MEMCHECK_BOUNDS_CHECK=1 -I generated src/runner.c generated/app.c generated/wasm-rt-impl.c generated/wasm-rt-mem-impl.c -o out/wasm2c-runner
if bash ios-local/sim.sh wasm2c out/wasm2c-runner trace.bin;then echo RUN_FINISHED wasm2c;else echo RUN_FAILED wasm2c;fi
for kind in ordinary xip wasm2c;do
 mkdir -p "out/check-$kind"
 if ! test -s "out/$kind.log";then echo NO_LOG "$kind";continue;fi
 if [[ "$kind" == wasm2c ]];then name=wasm2c;else name=wamr;fi
 cp "out/$kind.log" "out/check-$kind/$name.log"
 python3 src/verify.py "out/check-$kind" || true
 python3 src/snapshot_check.py "out/check-$kind/$name.json" >"out/check-$kind/snapshot.log" 2>&1 || true
 cat "out/check-$kind/snapshot.log"
 if grep -q '^PASS_APP_REPLAY' "out/$kind.log" && python3 -c 'import json,sys;assert json.load(open(sys.argv[1]))[sys.argv[2]]["pass"]' "out/check-$kind/summary.json" "$name" && [[ "$(grep -c 'diff 0' "out/check-$kind/snapshot.log")" == 3 ]];then
  echo PASS_EXACT_REPLAY "$kind"
 else echo FAIL_EXACT_REPLAY "$kind";fi
done
wc -c out/*runner out/*.aot
grep -q '^PASS_APP_REPLAY' out/wasm2c.log
grep -q '^PASS_APP_REPLAY' out/ordinary.log || grep -q '^PASS_APP_REPLAY' out/xip.log
