#!/usr/bin/env bash
set -euxo pipefail
case "$1" in
wasmtime)
  curl -fL --retry 3 https://github.com/bytecodealliance/wasmtime/releases/download/v51.0.1/wasmtime-v51.0.1-x86_64-linux-c-api.tar.xz | tar -xJ
  d="$(find . -maxdepth 1 -type d -name 'wasmtime-*-c-api' | head -1)"
  cc -O3 -I "$d/include" -I generated src/host.c -L "$d/lib" -Wl,-rpath,"$(realpath "$d/lib")" -lwasmtime -lsqlite3 -lz -lpthread -lm -ldl -o runner
  ./runner core.wasm
  ;;
wasmi)
  git clone --depth 1 --branch v2.0.6 --recurse-submodules --shallow-submodules https://github.com/wasmi-labs/wasmi.git wasmi
  cargo build --release --manifest-path wasmi/crates/c_api/artifact/Cargo.toml
  find wasmi -name 'wasm.h' -o -name 'libwasmi*.a' -o -name 'libwasmi*.so'
  h="$(find wasmi -name wasm.h | head -1)"
  a="$(find wasmi/target/release -maxdepth 1 -name 'libwasmi*.a' | head -1)"
  test -n "$h" && test -n "$a"
  cc -O3 -I "$(dirname "$h")" -I generated src/host.c "$a" -lsqlite3 -lz -lpthread -lm -ldl -o runner
  ./runner core.wasm
  ;;
wamr)
  curl -fL --retry 3 https://github.com/wasm-micro-runtime/wasm-micro-runtime/releases/download/WAMR-2.4.6/wamrc-2.4.6-x86_64-ubuntu-22.04.tar.gz | tar -xz
  WAMRC="$(find . -type f -name wamrc | head -1)"
  test -n "$WAMRC"; chmod +x "$WAMRC"; "$WAMRC" --version
  "$WAMRC" --opt-level=3 --size-level=0 --invoke-c-api-import -o core.aot core.wasm
  git clone --depth 1 --branch WAMR-2.4.6 https://github.com/wasm-micro-runtime/wasm-micro-runtime.git wamr
  cmake -S wamr/product-mini/platforms/linux -B wamr-build -DCMAKE_BUILD_TYPE=Release -DWAMR_BUILD_INTERP=0 -DWAMR_BUILD_AOT=1 -DWAMR_BUILD_JIT=0 -DWAMR_BUILD_FAST_JIT=0 -DWAMR_BUILD_LIBC_WASI=0 -DWAMR_BUILD_LIBC_BUILTIN=0
  cmake --build wamr-build -j 4
  find wamr-build -name '*.a' -o -name '*.so'
  a="$(find wamr-build -name 'libvmlib.a' -o -name 'libiwasm.a' | head -1)"
  test -n "$a"
  cc -O3 -DUSE_WAMR -I wamr/core/iwasm/include -I generated src/host.c "$a" -lsqlite3 -lz -lpthread -lm -ldl -lrt -o runner
  ./runner core.aot
  ;;
esac
