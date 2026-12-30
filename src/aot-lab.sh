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
curl -fL --retry 3 https://github.com/wasm-micro-runtime/wasm-micro-runtime/releases/download/WAMR-2.4.6/wamrc-2.4.6-x86_64-ubuntu-22.04.tar.gz | tar -xz
WAMRC="$(realpath "$(find . -type f -name wamrc | head -1)")"
chmod +x "$WAMRC"; "$WAMRC" --version; "$WAMRC" --help || true
mkdir -p out
for name in compute core; do
 for mode in ordinary xip; do
  flags=(--opt-level=3 --size-level=0 --invoke-c-api-import)
  [[ "$mode" = xip ]] && flags+=(--xip)
  echo BEGIN_COMPILE "$name" "$mode"
  if python3 src/aot-cache.py "$WAMRC" "$name.wasm" "out/$name-$mode.aot" "${flags[@]}"; then
   python3 src/aot-cache.py "$WAMRC" "$name.wasm" "out/$name-$mode-reuse.aot" "${flags[@]}"
   cmp "out/$name-$mode.aot" "out/$name-$mode-reuse.aot"
  else echo FAIL_COMPILE "$name" "$mode"; fi
 done
done
git clone --depth 1 --branch WAMR-2.4.6 https://github.com/wasm-micro-runtime/wasm-micro-runtime.git wamr
cmake -S wamr/product-mini/platforms/linux -B wamr-build -DCMAKE_BUILD_TYPE=Release -DWAMR_BUILD_INTERP=0 -DWAMR_BUILD_AOT=1 -DWAMR_BUILD_JIT=0 -DWAMR_BUILD_FAST_JIT=0 -DWAMR_BUILD_LIBC_WASI=0 -DWAMR_BUILD_LIBC_BUILTIN=0
cmake --build wamr-build -j 4
a="$(find wamr-build -name 'libvmlib.a' -o -name 'libiwasm.a' | head -1)"
test -n "$a"
clang -O3 -ffp-contract=off -DUSE_WAMR -I wamr/core/iwasm/include src/run-compute.c src/compute.c "$a" -lpthread -lm -ldl -lrt -o runner-compute
clang -O3 -DUSE_WAMR -I wamr/core/iwasm/include -I generated src/host.c "$a" -lsqlite3 -lz -lpthread -lm -ldl -lrt -o runner-core
for name in compute core; do
 for mode in ordinary xip; do
  echo BEGIN_RUN "$name" "$mode"
  if test -s "out/$name-$mode.aot" && /usr/bin/time -f 'PEAK_RSS_KIB=%M' "./runner-$name" "out/$name-$mode.aot"; then echo PASS_RUN "$name" "$mode"; else echo FAIL_RUN "$name" "$mode"; fi
 done
done
if test -s out/compute-xip.aot; then
 cat > out/static.S <<'ASM'
.section .text.cavetto_aot,"ax",@progbits
.balign 16
.global cavetto_aot_start
.global cavetto_aot_end
cavetto_aot_start:
.incbin "out/compute-xip.aot"
cavetto_aot_end:
.section .note.GNU-stack,"",@progbits
ASM
 if clang -O3 -I wamr/core/iwasm/include src/xip-static.c out/static.S "$a" -lpthread -lm -ldl -lrt -o out/linux-static-xip; then
  readelf -SW out/linux-static-xip | grep -E '\.text|\.rodata'
  if out/linux-static-xip; then echo PASS_LINUX_SIGNABLE_STATIC_XIP; else echo FAIL_LINUX_STATIC_XIP_RUN; fi
 else echo FAIL_LINUX_STATIC_XIP_LINK; fi
fi
# Inspect normal target-specific object and cross-target forms. Never execute the iOS artifacts here.
for target in x86_64-unknown-linux-gnu aarch64-apple-ios17.0 x86_64-apple-ios17.0-simulator; do
 for name in compute core; do
  echo BEGIN_OBJECT "$target" "$name"
  if "$WAMRC" --target="$target" --format=object --opt-level=3 --size-level=3 --bounds-checks=1 --invoke-c-api-import -o "out/$name-$target.o" "$name.wasm"; then
   file "out/$name-$target.o"; llvm-nm --undefined-only "out/$name-$target.o" || true
   echo PASS_OBJECT "$target" "$name"
  else echo FAIL_OBJECT "$target" "$name"; fi
 done
 if [[ "$target" == *apple* ]]; then
  if "$WAMRC" --target="$target" --xip --opt-level=3 --size-level=3 --bounds-checks=1 -o "out/compute-$target.aot" compute.wasm; then echo PASS_XIP_TARGET "$target"; else echo FAIL_XIP_TARGET "$target"; fi
 fi
done
cp compute.wasm core.wasm out/
