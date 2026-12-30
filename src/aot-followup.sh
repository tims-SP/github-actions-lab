#!/usr/bin/env bash
set -euxo pipefail
ulimit -c 0
cargo run --release --manifest-path descriptor/Cargo.toml
python3 render.py
rustup target add wasm32-unknown-unknown
cargo build --manifest-path guest/Cargo.toml --release --target wasm32-unknown-unknown
cp guest/target/wasm32-unknown-unknown/release/abi_guest.wasm core.wasm
clang --target=wasm32 -O3 -ffp-contract=off -fno-builtin -nostdlib -Wl,--no-entry -Wl,--export=mix -Wl,--export=memory_work -Wl,--export=float_work src/compute.c -o compute.wasm
sha256sum core.wasm compute.wasm
mkdir -p static-generated out
curl -fL --retry 3 https://github.com/wasm-micro-runtime/wasm-micro-runtime/releases/download/WAMR-2.4.6/wamrc-2.4.6-x86_64-ubuntu-22.04.tar.gz | tar -xz
wamrc="$(realpath "$(find . -type f -name wamrc | head -1)")"
chmod +x "$wamrc"
git clone --depth 1 --branch WAMR-2.4.6 https://github.com/wasm-micro-runtime/wasm-micro-runtime.git wamr
cmake -S wamr/product-mini/platforms/linux -B wamr-build -DCMAKE_BUILD_TYPE=Release -DWAMR_BUILD_INTERP=0 -DWAMR_BUILD_AOT=1 -DWAMR_BUILD_JIT=0 -DWAMR_BUILD_FAST_JIT=0
cmake --build wamr-build -j 4
iwasm="$(find wamr-build -type f -name iwasm | head -1)"
"$iwasm" --help || true
for mode in ordinary xip; do
 flags=(--opt-level=3 --size-level=3 --bounds-checks=1)
 [[ "$mode" = xip ]] && flags+=(--xip)
 if "$wamrc" "${flags[@]}" -o "out/compute-$mode.aot" compute.wasm; then
  for func in mix memory_work float_work; do
   if "$iwasm" -f "$func" "out/compute-$mode.aot" 2000000 2>&1 | tee "out/cli-$mode-$func.txt"; then echo PASS_CLI_EXEC "$mode" "$func";else echo FAIL_CLI_EXEC "$mode" "$func";fi
  done
 else echo FAIL_CLI_COMPILE "$mode";fi
done
# Build-time conversion only: all code generated from trusted lab inputs, software bounds checks enabled.
curl -fL --retry 3 https://github.com/WebAssembly/wabt/releases/download/1.0.42/wabt-1.0.42-linux-x64.tar.gz | tar -xz
wasm2c="$(realpath "$(find . -type f -name wasm2c | head -1)")"
"$wasm2c" --version
git clone --depth 1 --branch 1.0.42 https://github.com/WebAssembly/wabt.git wabt
"$wasm2c" -n calc compute.wasm -o static-generated/calc.c
"$wasm2c" -n core core.wasm -o static-generated/core.c
cp wabt/wasm2c/wasm-rt* static-generated/
flags=(-O3 -ffp-contract=off -DWASM_RT_USE_MMAP=0 -DWASM_RT_MEMCHECK_BOUNDS_CHECK=1 -I static-generated)
clang "${flags[@]}" src/wasm2c-probe.c src/compute.c static-generated/calc.c static-generated/wasm-rt-impl.c static-generated/wasm-rt-mem-impl.c -lm -o out/wasm2c-probe
/usr/bin/time -f 'PEAK_RSS_KIB=%M' out/wasm2c-probe
clang "${flags[@]}" -c static-generated/core.c -o out/wasm2c-core.o
echo PASS_WIT_GENERATED_OBJECT
wc -c compute.wasm core.wasm static-generated/calc.c static-generated/core.c out/wasm2c-probe out/wasm2c-core.o
cp -a static-generated out/
