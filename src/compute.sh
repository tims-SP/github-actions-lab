#!/usr/bin/env bash
set -euxo pipefail
clang --target=wasm32 -O3 -ffp-contract=off -fno-builtin -nostdlib -Wl,--no-entry -Wl,--export=mix -Wl,--export=memory_work -Wl,--export=float_work src/compute.c -o compute.wasm
sha256sum compute.wasm
lscpu | grep -E 'Model name|Architecture|CPU\(s\):'
curl -fL --retry 3 https://github.com/bytecodealliance/wasmtime/releases/download/v51.0.1/wasmtime-v51.0.1-x86_64-linux-c-api.tar.xz | tar -xJ
d="$(find . -maxdepth 1 -type d -name 'wasmtime-*-c-api' | head -1)"
clang -O3 -ffp-contract=off -I "$d/include" src/run-compute.c src/compute.c -L "$d/lib" -Wl,-rpath,"$(realpath "$d/lib")" -lwasmtime -lpthread -lm -ldl -o compute-wasmtime
echo BEGIN_WASMTIME
/usr/bin/time -f 'PEAK_RSS_KIB=%M' ./compute-wasmtime compute.wasm
git clone --depth 1 --branch v2.0.6 --recurse-submodules --shallow-submodules https://github.com/wasmi-labs/wasmi.git wasmi
cargo build --release --manifest-path wasmi/crates/c_api/artifact/Cargo.toml
h="$(find wasmi -name wasm.h | head -1)"
a="$(find wasmi/target/release -maxdepth 1 -name 'libwasmi*.a' | head -1)"
clang -O3 -ffp-contract=off -I "$(dirname "$h")" src/run-compute.c src/compute.c "$a" -lpthread -lm -ldl -o compute-wasmi
echo BEGIN_WASMI
/usr/bin/time -f 'PEAK_RSS_KIB=%M' ./compute-wasmi compute.wasm
curl -fL --retry 3 https://github.com/wasm-micro-runtime/wasm-micro-runtime/releases/download/WAMR-2.4.6/wamrc-2.4.6-x86_64-ubuntu-22.04.tar.gz | tar -xz
WAMRC="$(find . -type f -name wamrc | head -1)"; chmod +x "$WAMRC"
"$WAMRC" --opt-level=3 --size-level=0 --invoke-c-api-import -o compute.aot compute.wasm
git clone --depth 1 --branch WAMR-2.4.6 https://github.com/wasm-micro-runtime/wasm-micro-runtime.git wamr
cmake -S wamr/product-mini/platforms/linux -B wamr-build -DCMAKE_BUILD_TYPE=Release -DWAMR_BUILD_INTERP=1 -DWAMR_BUILD_FAST_INTERP=1 -DWAMR_BUILD_AOT=1 -DWAMR_BUILD_JIT=0 -DWAMR_BUILD_FAST_JIT=0 -DWAMR_BUILD_LIBC_WASI=0 -DWAMR_BUILD_LIBC_BUILTIN=0
cmake --build wamr-build -j 4
a="$(find wamr-build -name 'libvmlib.a' -o -name 'libiwasm.a' | head -1)"
clang -O3 -ffp-contract=off -DUSE_WAMR -I wamr/core/iwasm/include src/run-compute.c src/compute.c "$a" -lpthread -lm -ldl -lrt -o compute-wamr
echo BEGIN_WAMR_FAST_INTERP
/usr/bin/time -f 'PEAK_RSS_KIB=%M' ./compute-wamr compute.wasm
echo BEGIN_WAMR_AOT
/usr/bin/time -f 'PEAK_RSS_KIB=%M' ./compute-wamr compute.aot
