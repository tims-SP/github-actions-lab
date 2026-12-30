#!/usr/bin/env bash
set -euxo pipefail
bash src/build-static.sh
mkdir -p apple-ir
cat > apple-ir/probe.wat <<'WAT'
(module
  (func (export "answer") (result i32)
    i32.const 42))
WAT
wabt-1.0.42/bin/wat2wasm apple-ir/probe.wat -o apple-ir/probe.wasm
curl -fL --retry 3 https://github.com/wasm-micro-runtime/wasm-micro-runtime/releases/download/WAMR-2.4.6/wamrc-2.4.6-x86_64-ubuntu-22.04.tar.gz | tar -xz
w=$(find . -type f -name wamrc | head -1); chmod +x "$w"; "$w" --version
for target in aarch64-apple-ios17.0 x86_64-apple-ios17.0-simulator;do
 for input in apple-ir/probe.wasm guest.wasm;do
  n=$(basename "$input" .wasm); p="apple-ir/$n-$target"
  if "$w" --target="$target" --format=llvmir-opt --opt-level=3 --size-level=0 --bounds-checks=1 -o "$p.ll" "$input" >"$p.log" 2>&1;then
   echo PASS_WAMR_APPLE_IR "$target" "$n"
   # Only repair the spelling of the section for Mach-O. Do not remove checks or metadata.
   python3 - "$p.ll" <<'PY'
import sys,pathlib,re
f=pathlib.Path(sys.argv[1]); s=f.read_text()
orig=s
s=s.replace('section ".aot_stack_sizes"', 'section "__DATA,__aot_stack_size"')
if s!=orig:
 print("PASS_STACK_SECTION_RENAMED",f.name)
else:
 print("STACK_SECTION_NOT_PRESENT",f.name)
f.with_suffix(".apple.ll").write_text(s)
PY
  else cat "$p.log";echo FAIL_WAMR_APPLE_IR "$target" "$n";fi
 done
done
