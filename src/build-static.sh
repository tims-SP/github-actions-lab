#!/usr/bin/env bash
set -euxo pipefail
python src/restore.py
python src/assets.py WebAssembly/wabt 1.0.42 'wabt-1\.0\.42-linux-x64\.tar\.gz'
git clone --depth 1 --branch 1.0.42 https://github.com/WebAssembly/wabt.git wabt-source
mkdir -p generated
wabt-1.0.42/bin/wasm2c --version
time wabt-1.0.42/bin/wasm2c -n app guest.wasm -o generated/app.c
cp wabt-source/wasm2c/wasm-rt* generated/
wc -c generated/app.c generated/app.h
