#!/usr/bin/env bash
set -euxo pipefail
cd out
flags=(-O3 -ffp-contract=off -DWASM_RT_USE_MMAP=0 -DWASM_RT_MEMCHECK_BOUNDS_CHECK=1 -I static-generated)
for arch in arm64 x86_64; do
 sdk=iphoneos;triple=arm64-apple-ios17.0
 if [[ "$arch" = x86_64 ]];then sdk=iphonesimulator;triple=x86_64-apple-ios17.0-simulator;fi
 xcrun --sdk "$sdk" clang -target "$triple" "${flags[@]}" ../src/wasm2c-probe.c ../src/compute.c static-generated/calc.c static-generated/wasm-rt-impl.c static-generated/wasm-rt-mem-impl.c -o "probe-$arch"
 xcrun --sdk "$sdk" clang -target "$triple" "${flags[@]}" -c static-generated/core.c -o "core-$arch.o"
 file "probe-$arch" "core-$arch.o"
 echo PASS_APPLE_WASM2C_LINK "$arch"
done
mkdir -p StaticProbe.app
cp probe-x86_64 StaticProbe.app/Probe
cat > StaticProbe.app/Info.plist <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleIdentifier</key><string>org.cavetto.staticprobe</string><key>CFBundleExecutable</key><string>Probe</string><key>CFBundleName</key><string>StaticProbe</string><key>CFBundleVersion</key><string>1</string><key>CFBundleShortVersionString</key><string>1.0</string><key>CFBundlePackageType</key><string>APPL</string><key>MinimumOSVersion</key><string>17.0</string><key>CFBundleSupportedPlatforms</key><array><string>iPhoneSimulator</string></array></dict></plist>
PLIST
codesign --force --sign - StaticProbe.app;codesign --verify --strict StaticProbe.app
id=$(xcrun simctl list devices available -j | python3 -c 'import json,sys;print(next(d["udid"] for r,ds in reversed(list(json.load(sys.stdin)["devices"].items())) if "iOS-" in r for d in ds if d["name"].startswith("iPhone") and d.get("isAvailable")))')
xcrun simctl boot "$id" || true
xcrun simctl bootstatus "$id" -b
xcrun simctl install "$id" StaticProbe.app
xcrun simctl launch --console "$id" org.cavetto.staticprobe | tee simulator-wasm2c.log
grep PASS_WASM2C_ALL simulator-wasm2c.log
