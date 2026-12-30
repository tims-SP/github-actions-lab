#!/usr/bin/env bash
set -euxo pipefail
mode=$1
python3 src/restore.py
mkdir -p out
git clone --depth 1 --branch WAMR-2.4.6 https://github.com/wasm-micro-runtime/wasm-micro-runtime.git wamr
if [[ "$mode" == local ]];then
 git clone --depth 1 --branch 1.0.42 https://github.com/WebAssembly/wabt.git wabt
 git -C wabt submodule update --init third_party/picosha2 || git -C wabt submodule update --init --recursive
fi
for arch in x86_64 arm64; do
 sdk=iphonesimulator;triple=x86_64-apple-ios17.0-simulator;target=x86_64
 if [[ "$arch" == arm64 ]]; then sdk=iphoneos;triple=arm64-apple-ios17.0;target=AARCH64;fi
 sysroot=$(xcrun --sdk "$sdk" --show-sdk-path)
 common=(-DCMAKE_SYSTEM_NAME=iOS "-DCMAKE_OSX_SYSROOT=$sysroot" "-DCMAKE_OSX_ARCHITECTURES=$arch" -DCMAKE_OSX_DEPLOYMENT_TARGET=17.0 -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY -DCMAKE_BUILD_TYPE=Release)
 if [[ "$mode" == local ]];then
  cmake -S wamr/product-mini/platforms/darwin -B "wamr-$arch" "${common[@]}" "-DWAMR_BUILD_TARGET=$target" -DWAMR_BUILD_INTERP=1 -DWAMR_BUILD_FAST_INTERP=1 -DWAMR_BUILD_AOT=0 -DWAMR_BUILD_JIT=0 -DWAMR_BUILD_FAST_JIT=0 -DWAMR_BUILD_LIBC_WASI=1 -DWAMR_BUILD_REF_TYPES=1 -DWAMR_BUILD_LIBC_BUILTIN=0 -DWAMR_DISABLE_HW_BOUND_CHECK=1
  cmake --build "wamr-$arch" --target vmlib -j 4
  a=$(find "wamr-$arch" -name libvmlib.a -o -name libiwasm.a | head -1);test -s "$a"
  cmake -S wabt -B "wabt-$arch" "${common[@]}" -DBUILD_TESTS=OFF -DBUILD_TOOLS=OFF -DBUILD_LIBWASM=OFF -DUSE_INTERNAL_SHA256=ON
  cmake --build "wabt-$arch" --target wabt -j 4
  wa=$(find "wabt-$arch" -name libwabt.a | head -1);test -s "$wa"
  xcrun --sdk "$sdk" clang++ -target "$triple" -O2 -std=c++20 -I wabt/include -I "wabt-$arch/include" -I "wabt-$arch" -I wamr/core/iwasm/include ios-local/local_compile.mm "$wa" "$a" -framework Foundation -o "out/localcompiler-$arch"
  python3 - <<'PYRUN'
from pathlib import Path
s=Path("src/runner.c").read_text()
s=s.replace('char bundle[4096];','char bundle[4096], guest_bundle[4096];')
s=s.replace('tf=bundle;','tf=bundle;snprintf(guest_bundle,sizeof(guest_bundle),"%.*s/guest.wasm",(int)(s-argv[0]),argv[0]);gf=guest_bundle;')
Path("out/ios-runner.c").write_text(s)
PYRUN
  xcrun --sdk "$sdk" clang -target "$triple" -O3 -DNATIVE_WAMR -I wamr/core/iwasm/include out/ios-runner.c "$a" -o "out/wamr-$arch"
  echo PASS_DEVICE_OR_SIM_LINK "$arch" localcompiler wamr
  if [[ "$arch" == x86_64 ]];then
   bash ios-local/sim.sh localcompiler "out/localcompiler-$arch" guest.wasm
   grep -q PASS_LOCAL_COMPILER_ALL out/localcompiler.log
   # runner by default resolves trace against its executable bundle; use explicit bundle-relative guest argument.
   # the guest and trace filenames are supplied by a local runner wrapper prepared below.
   bash ios-local/sim.sh wamr "out/wamr-$arch" guest.wasm trace.bin
   grep -q PASS_APP_REPLAY out/wamr.log
   python3 src/verify.py out
   python3 src/snapshot_check.py out/wamr.json | tee out/snapshot.log
   test "$(grep -c 'diff 0' out/snapshot.log)" = 3
   python3 -c 'import json; assert json.load(open("out/summary.json"))["wamr"]["pass"]'
  fi
 else
  # Actual Mach-O object generation from compiler-generated, section-corrected IR. 
  # Does not imply an AOT loader or the ability to dynamically execute newly generated native code.
  for f in apple-ir/*"$triple"*.apple.ll apple-ir/*aarch64-apple-ios17.0*.apple.ll; do
   [[ -f "$f" ]] || continue
   [[ "$arch" == arm64 && "$f" == *aarch64-apple-ios17.0* || "$arch" == x86_64 && "$f" == *x86_64-apple-ios17.0-simulator* ]] || continue
   dest="out/$(basename "$f" .apple.ll).o"
   if xcrun --sdk "$sdk" clang -target "$triple" -c "$f" -o "$dest" >"$dest.log" 2>&1;then
    file "$dest"; xcrun llvm-nm -u "$dest" || true;echo PASS_WAMR_MACHO_OBJECT "$arch" "$dest"
   else cat "$dest.log";echo FAIL_WAMR_MACHO_OBJECT "$arch" "$dest";fi
  done
 fi
done
