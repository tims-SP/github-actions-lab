#!/usr/bin/env bash
set -euxo pipefail
ulimit -c 0
git clone --depth 1 --branch WAMR-2.4.6 https://github.com/wasm-micro-runtime/wasm-micro-runtime.git wamr
# AOT files are generated on CI before linking; no dynamic code or entitlement modifications.
for target in arm64 x86_64; do
 if [[ "$target" == arm64 ]]; then
   sdk=iphoneos;triple=arm64-apple-ios17.0;wamrarch=AARCH64;filetarget=aarch64-apple-ios17.0
 else
   sdk=iphonesimulator;triple=x86_64-apple-ios17.0-simulator;wamrarch=X86_64;filetarget=x86_64-apple-ios17.0-simulator
 fi
 echo BEGIN_APPLE "$target"
 # Ordinary Mach-O linker test for compiler target object. Real WAMR runtime symbols must resolve.
 if test -s "out/compute-$filetarget.o"; then
  file "out/compute-$filetarget.o"; nm -u "out/compute-$filetarget.o" || true
 fi
 if ! cmake -S wamr/product-mini/platforms/darwin -B "build-$target" -DCMAKE_SYSTEM_NAME=iOS -DCMAKE_OSX_SYSROOT="$sdk" -DCMAKE_OSX_ARCHITECTURES="$target" -DCMAKE_OSX_DEPLOYMENT_TARGET=17.0 -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY -DCMAKE_BUILD_TYPE=Release -DWAMR_BUILD_TARGET="$wamrarch" -DWAMR_BUILD_INTERP=0 -DWAMR_BUILD_AOT=1 -DWAMR_BUILD_JIT=0 -DWAMR_BUILD_FAST_JIT=0 -DWAMR_BUILD_LIBC_WASI=0 -DWAMR_BUILD_LIBC_BUILTIN=0 -DWAMR_DISABLE_HW_BOUND_CHECK=1; then
 echo FAIL_APPLE_CMAKE "$target";continue;fi
 if ! cmake --build "build-$target" --target vmlib -j 4; then echo FAIL_APPLE_WAMR_BUILD "$target";continue;fi
 a="$(find "build-$target" -name 'libvmlib.a' -o -name 'libiwasm.a' | head -1)"
 if [[ -z "$a" ]]; then echo FAIL_APPLE_ARCHIVE "$target";continue;fi
 echo PASS_APPLE_WAMR_ARCHIVE "$target"
 if test -s "out/compute-$filetarget.o"; then
  printf 'int main(void){return 0;}\n' > out/object-test.c
  if xcrun --sdk "$sdk" clang -target "$triple" out/object-test.c "out/compute-$filetarget.o" "$a" -o "out/obj-$target"; then
   file "out/obj-$target"; echo PASS_APPLE_OBJECT_LINK "$target" "link-only-not-invoked"
  else echo FAIL_APPLE_OBJECT_LINK "$target";fi
 fi
 [[ -s "out/compute-$filetarget.aot" ]] || { echo FAIL_APPLE_XIP_NO_ARTIFACT "$target";continue; }
 # The compiler-emitted AOT bytes are embedded in a standard Mach-O text section before app signing.
 cat > "out/static-$target.S" <<ASM
.section __TEXT,__cavetto,regular,pure_instructions
.p2align 4
.globl _cavetto_aot_start
.globl _cavetto_aot_end
_cavetto_aot_start:
.incbin "out/compute-$filetarget.aot"
_cavetto_aot_end:
ASM
 if xcrun --sdk "$sdk" clang -target "$triple" -O3 -I wamr/core/iwasm/include src/xip-static.c "out/static-$target.S" "$a" -o "out/static-$target"; then
  file "out/static-$target";otool -l "out/static-$target" | grep -A 3 '__cavetto' || true
  echo PASS_APPLE_STATIC_XIP_LINK "$target"
 else echo FAIL_APPLE_STATIC_XIP_LINK "$target";fi
done
if [[ ! -x out/static-x86_64 ]]; then echo BLOCKED_APPLE_SIMULATOR_NO_STATIC_EXECUTABLE;exit 0;fi
mkdir -p XipProbe.app;cp out/static-x86_64 XipProbe.app/Probe
cat > XipProbe.app/Info.plist <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleIdentifier</key><string>org.cavetto.xipprobe</string><key>CFBundleExecutable</key><string>Probe</string><key>CFBundleName</key><string>XipProbe</string><key>CFBundleVersion</key><string>1</string><key>CFBundleShortVersionString</key><string>1.0</string><key>CFBundlePackageType</key><string>APPL</string><key>MinimumOSVersion</key><string>17.0</string><key>CFBundleSupportedPlatforms</key><array><string>iPhoneSimulator</string></array></dict></plist>
PLIST
codesign --force --sign - XipProbe.app;codesign --verify --strict XipProbe.app
id=$(xcrun simctl list devices available -j | python3 -c 'import json,sys;print(next(d["udid"] for r,ds in reversed(list(json.load(sys.stdin)["devices"].items())) if "iOS-" in r for d in ds if d["name"].startswith("iPhone") and d.get("isAvailable")))')
xcrun simctl boot "$id" || true
xcrun simctl bootstatus "$id" -b
xcrun simctl install "$id" XipProbe.app
xcrun simctl launch --console "$id" org.cavetto.xipprobe | tee out/simulator.log
if grep PASS_STATIC_XIP_ALL out/simulator.log; then echo PASS_APPLE_XIP_SIMULATOR;else echo FAIL_APPLE_XIP_SIMULATOR;fi
