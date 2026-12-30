#!/usr/bin/env bash
set -euxo pipefail
python src/assets.py WebAssembly/wabt 1.0.42 'wabt-1\.0\.42-linux-x64\.tar\.gz'
git clone --depth 1 --branch 1.0.42 https://github.com/WebAssembly/wabt.git wabt-source
for n in provider caller; do wabt-1.0.42/bin/wat2wasm cross/$n.wat -o $n.wasm; wabt-1.0.42/bin/wasm2c -n $n $n.wasm -o cross/$n.c; done
cp wabt-source/wasm2c/wasm-rt* cross/
clang -O3 -DSTATIC -DWASM_RT_USE_MMAP=0 -DWASM_RT_MEMCHECK_BOUNDS_CHECK=1 -Icross cross/cross.c cross/provider.c cross/caller.c cross/wasm-rt-impl.c cross/wasm-rt-mem-impl.c -lm -o cross-static
mkdir -p out
./cross-static | tee out/static.log
python src/assets.py bytecodealliance/wasmtime v51.0.1 'wasmtime-v51\.0\.1-x86_64-linux-c-api\.tar\.xz'
d=$(find . -maxdepth 1 -type d -name 'wasmtime-*-c-api' | head -1)
clang -O3 -I"$d/include" cross/cross.c -L"$d/lib" -Wl,-rpath,"$(cd "$d/lib" && pwd)" -lwasmtime -lm -ldl -lpthread -o cross-wasmtime
./cross-wasmtime | tee out/wasmtime.log
clang -O3 -DDIRECT -I"$d/include" cross/cross.c -L"$d/lib" -Wl,-rpath,"$(cd "$d/lib" && pwd)" -lwasmtime -lm -ldl -lpthread -o cross-wasmtime-direct
./cross-wasmtime-direct | tee out/wasmtime-direct.log
python src/assets.py wasm-micro-runtime/wasm-micro-runtime WAMR-2.4.6 'wamrc-2\.4\.6-x86_64-ubuntu-22\.04\.tar\.gz'
wamrc=$(find . -type f -name wamrc | head -1);chmod +x "$wamrc"
for n in provider caller;do "$wamrc" --opt-level=3 --size-level=0 -o $n.aot $n.wasm;done
git clone --depth 1 --branch WAMR-2.4.6 https://github.com/wasm-micro-runtime/wasm-micro-runtime.git wamr
cmake -S wamr/product-mini/platforms/linux -B wamr-build -DCMAKE_BUILD_TYPE=Release -DWAMR_BUILD_INTERP=0 -DWAMR_BUILD_AOT=1 -DWAMR_BUILD_JIT=0 -DWAMR_BUILD_FAST_JIT=0 -DWAMR_BUILD_LIBC_WASI=0 -DWAMR_BUILD_LIBC_BUILTIN=0 -DWAMR_BUILD_REF_TYPES=1 -DWAMR_BUILD_MULTI_MODULE=1
cmake --build wamr-build --target vmlib -j 4
clang -O3 -DWAMR -Iwamr/core/iwasm/include cross/cross.c wamr-build/libiwasm.a -ldl -lpthread -lm -lrt -o cross-wamr
./cross-wamr 2>&1 | tee out/wamr.log || true
clang -O3 -DWAMR -DWAMR_DIRECT -Iwamr/core/iwasm/include cross/cross.c wamr-build/libiwasm.a -ldl -lpthread -lm -lrt -o cross-wamr-direct
./cross-wamr-direct 2>&1 | tee out/wamr-direct.log
