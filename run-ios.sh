#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
test "$(uname -m)" = arm64
bash setup.sh
root="$PWD"
deps="$root/deps"
out="$root/out"
arch=arm64
min=15.1
sdk="$(xcrun --sdk iphonesimulator --show-sdk-path)"
target="$arch-apple-ios$min-simulator"
{ xcodebuild -version; sw_vers; uname -m; xcrun simctl list -j devices available; } >out/environment.txt
cmake -S "$deps/hermes" -B out/hermes-host -DCMAKE_BUILD_TYPE=Release -DHERMESVM_ALLOW_JIT=0 -DHERMES_ENABLE_TEST_SUITE=OFF
cmake --build out/hermes-host --target hermesc --parallel 3
cmake -S "$deps/hermes" -B out/hermes-sim \
 -DHERMES_APPLE_TARGET_PLATFORM=iphonesimulator -DCMAKE_OSX_ARCHITECTURES="$arch" -DCMAKE_OSX_DEPLOYMENT_TARGET="$min" \
 -DCMAKE_BUILD_TYPE=Release -DIMPORT_HOST_COMPILERS="$out/hermes-host/ImportHostCompilers.cmake" \
 -DHERMESVM_ALLOW_JIT=0 -DHERMES_ENABLE_DEBUGGER=OFF -DHERMES_ENABLE_INTL=OFF \
 -DHERMES_ENABLE_TEST_SUITE=OFF -DHERMES_BUILD_APPLE_FRAMEWORK=ON -DHERMES_BUILD_SHARED_JSI=OFF
grep -q '^HERMESVM_ALLOW_JIT:STRING=0$' out/hermes-sim/CMakeCache.txt
cmake --build out/hermes-sim --target hermesvm --parallel 3
cmake -S "$deps/quickjs" -B out/qjs-host -DCMAKE_BUILD_TYPE=Release
cmake --build out/qjs-host --target qjs --parallel 3
cmake -S "$deps/quickjs" -B out/qjs-sim -DCMAKE_SYSTEM_NAME=iOS -DCMAKE_OSX_SYSROOT=iphonesimulator \
 -DCMAKE_OSX_ARCHITECTURES="$arch" -DCMAKE_OSX_DEPLOYMENT_TARGET="$min" -DCMAKE_BUILD_TYPE=Release
cmake --build out/qjs-sim --target qjs --parallel 3
xcrun clang++ -std=c++20 -O3 bench.cpp -I"$deps/quickjs" "$out/qjs-host/libqjs.a" -o out/qjs-compiler
out/qjs-compiler source out/numeric.js out/numeric.qbc
out/hermes-host/bin/hermesc -O -emit-binary -out out/numeric.hbc out/numeric.js
xcrun --sdk iphonesimulator clang++ -std=c++20 -O3 -target "$target" -isysroot "$sdk" bench.cpp -I"$deps/quickjs" "$out/qjs-sim/libqjs.a" -o out/qjs-bench
xcrun --sdk iphonesimulator clang++ -std=c++20 -O3 -target "$target" -isysroot "$sdk" bench.cpp -DHERMES \
 -I"$deps/hermes/API" -I"$deps/hermes/API/jsi" -I"$deps/hermes/public" \
 -F"$out/hermes-sim/lib" -framework hermesvm -Wl,-rpath,@executable_path/hermes-sim/lib -o out/hermes-bench
codesign --force --sign - out/qjs-bench
codesign --force --sign - out/hermes-bench
codesign --force --sign - out/hermes-sim/lib/hermesvm.framework
{
 for binary in out/qjs-bench out/hermes-bench out/hermes-sim/lib/hermesvm.framework/hermesvm; do
  printf '\n%s\n' "$binary"
  test "$(xcrun lipo -archs "$binary")" = "$arch"
  evidence="$(xcrun vtool -show-build "$binary")"
  printf '%s\n' "$evidence"
  grep -q 'platform IOSSIMULATOR' <<<"$evidence"
 done
} | tee out/binary-platform.txt
python3 run.py
