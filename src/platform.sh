#!/usr/bin/env bash
set -uxo pipefail
export PYTHONUTF8=1
mkdir -p out
python src/restore.py
os=$(uname -s)
cc=clang
case "$os" in
 Linux*) platform=linux;wasset='wamrc-2\.4\.6-x86_64-ubuntu-22\.04\.tar\.gz';wasmtimeasset='wasmtime-v51\.0\.1-x86_64-linux-c-api\.tar\.xz';libs=(-lpthread -ldl -lm -lrt);ext='';;
 Darwin*) platform=darwin;wasset='wamrc-2\.4\.6-x86_64-(macos|darwin)[^/]*\.tar\.gz';wasmtimeasset='wasmtime-v51\.0\.1-x86_64-macos-c-api\.tar\.xz';libs=(-lpthread -ldl -lm);ext='';;
 MINGW*|MSYS*) platform=windows;wasset='wamrc-2\.4\.6-x86_64-windows[^/]*\.(zip|tar\.gz)';wasmtimeasset='wasmtime-v51\.0\.1-x86_64-mingw-c-api\.zip';libs=(-lws2_32 -lntdll -lpsapi -lbcrypt -luserenv -ladvapi32 -lm);cc=gcc;ext=.exe;;
 *) exit 2;;
esac
echo "BENCH_PLATFORM $platform $(uname -m)"
# Do not abort other independent backends if one fails.
run_and_capture() {
 local name=$1;shift
 "$@" > "out/$name.log" 2>"out/$name.stderr"; local rc=$?
 echo "BACKEND_RESULT $name rc=$rc"
 grep -E '^APP_START|^APP_ROUND|^PASS_APP_REPLAY' "out/$name.log" || true
 tail -10 "out/$name.stderr"
 return "$rc"
}
build_wasmtime(){
 python src/assets.py bytecodealliance/wasmtime v51.0.1 "$wasmtimeasset" || return
 d=$(find . -maxdepth 1 -type d -name 'wasmtime-*-c-api' | head -1)
 [[ -n "$d" ]] || return 1
 if [[ "$platform" == windows ]];then
   # Prefer the shared DLL; MinGW can link its import library directly.
   find "$d" -name '*.dll' -exec cp '{}' out/ \;
   "$cc" -O3 -I "$d/include" src/runner.c -L "$d/lib" -L "$d/bin" -lwasmtime "${libs[@]}" -o "out/wasmtime$ext" || return
 else
   "$cc" -O3 -I "$d/include" src/runner.c -L "$d/lib" -Wl,-rpath,"$(cd "$d/lib" && pwd)" -lwasmtime "${libs[@]}" -o "out/wasmtime$ext" || return
 fi
 find "$d" -type f \( -name 'libwasmtime.so' -o -name 'libwasmtime.dylib' -o -name 'wasmtime.dll' \) -exec wc -c '{}' \;
 wc -c "out/wasmtime$ext"
 run_and_capture wasmtime "out/wasmtime$ext" guest.wasm trace.bin
}
build_wamr(){
 python src/assets.py wasm-micro-runtime/wasm-micro-runtime WAMR-2.4.6 "$wasset" || return
 wamrc=$(find . -type f \( -name wamrc -o -name wamrc.exe \) | head -1)
 [[ -n "$wamrc" ]] || return 1
 chmod +x "$wamrc"
 "$wamrc" --version || true
 time "$wamrc" --opt-level=3 --size-level=0 -o out/guest.aot guest.wasm || return
 git clone --depth 1 --branch WAMR-2.4.6 https://github.com/wasm-micro-runtime/wasm-micro-runtime.git wamr || return
 if [[ "$platform" == windows ]];then
  cmake -G Ninja -S wamr/product-mini/platforms/windows -B wamr-build -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=gcc -DCMAKE_CXX_COMPILER=g++ -DWAMR_BUILD_TARGET=X86_64 -DWAMR_BUILD_INTERP=0 -DWAMR_BUILD_AOT=1 -DWAMR_BUILD_JIT=0 -DWAMR_BUILD_FAST_JIT=0 -DWAMR_BUILD_LIBC_WASI=1 -DWAMR_BUILD_REF_TYPES=1 -DWAMR_BUILD_LIBC_BUILTIN=0 || return
 else
  cmake -S "wamr/product-mini/platforms/$platform" -B wamr-build -DCMAKE_BUILD_TYPE=Release -DWAMR_BUILD_INTERP=0 -DWAMR_BUILD_AOT=1 -DWAMR_BUILD_JIT=0 -DWAMR_BUILD_FAST_JIT=0 -DWAMR_BUILD_LIBC_WASI=1 -DWAMR_BUILD_REF_TYPES=1 -DWAMR_BUILD_LIBC_BUILTIN=0 || return
 fi
 cmake --build wamr-build --target vmlib -j 4 || return
 a=$(find wamr-build -name 'libvmlib.a' -o -name 'libiwasm.a' -o -name 'liblibiwasm.a' | head -1)
 [[ -n "$a" ]] || return 1
 "$cc" -O3 -DNATIVE_WAMR -I wamr/core/iwasm/include src/runner.c "$a" "${libs[@]}" -o "out/wamr$ext" || return
 wc -c "out/wamr$ext" out/guest.aot
 run_and_capture wamr "out/wamr$ext" out/guest.aot trace.bin
}
build_wasm2c(){
 flags=(-O3 -ffp-contract=off -DSTATIC_WASM2C -DWASM_RT_USE_MMAP=0 -DWASM_RT_MEMCHECK_BOUNDS_CHECK=1 -I generated)
 time "$cc" "${flags[@]}" src/runner.c generated/app.c generated/wasm-rt-impl.c generated/wasm-rt-mem-impl.c "${libs[@]}" -o "out/wasm2c$ext" || return
 wc -c "out/wasm2c$ext"
 run_and_capture wasm2c "out/wasm2c$ext" guest.wasm trace.bin
}
if [[ "${WAMR_ONLY:-0}" == 1 ]];then
 build_wamr || echo FAILED_WAMR
else
 build_wasmtime || echo FAILED_WASMTIME
 build_wamr || echo FAILED_WAMR
 build_wasm2c || echo FAILED_WASM2C
fi
python src/verify.py out
python src/snapshot_check.py out/*.json
