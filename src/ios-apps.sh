#!/usr/bin/env bash
set -euxo pipefail
python3 src/restore.py
mkdir -p out
flags=(-O3 -ffp-contract=off -DSTATIC_WASM2C -DWASM_RT_USE_MMAP=0 -DWASM_RT_MEMCHECK_BOUNDS_CHECK=1 -I generated)
for arch in arm64 x86_64; do
 sdk=iphoneos;triple=arm64-apple-ios17.0
 if [[ "$arch" = x86_64 ]];then sdk=iphonesimulator;triple=x86_64-apple-ios17.0-simulator;fi
 xcrun --sdk "$sdk" clang -target "$triple" "${flags[@]}" src/runner.c generated/app.c generated/wasm-rt-impl.c generated/wasm-rt-mem-impl.c -o "out/probe-$arch"
 file "out/probe-$arch";wc -c "out/probe-$arch";echo APPLE_APP_LINK "$arch"
done
mkdir -p AppProbe.app
cp out/probe-x86_64 AppProbe.app/Probe
cp trace.bin AppProbe.app/
cat > AppProbe.app/Info.plist <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleIdentifier</key><string>org.cavetto.appreplay</string><key>CFBundleExecutable</key><string>Probe</string><key>CFBundleName</key><string>AppProbe</string><key>CFBundleVersion</key><string>1</string><key>CFBundleShortVersionString</key><string>1.0</string><key>CFBundlePackageType</key><string>APPL</string><key>MinimumOSVersion</key><string>17.0</string><key>CFBundleSupportedPlatforms</key><array><string>iPhoneSimulator</string></array></dict></plist>
PLIST
codesign --force --sign - AppProbe.app;codesign --verify --strict AppProbe.app
id=$(xcrun simctl list devices available -j | python3 -c 'import json,sys;print(next(d["udid"] for r,ds in reversed(list(json.load(sys.stdin)["devices"].items())) if "iOS-" in r for d in ds if d["name"].startswith("iPhone") and d.get("isAvailable")))')
xcrun simctl boot "$id" || true
xcrun simctl bootstatus "$id" -b
xcrun simctl install "$id" AppProbe.app
xcrun simctl launch --console "$id" org.cavetto.appreplay > out/wasm2c.log 2>out/sim.stderr
grep -E '^APP_START|^APP_ROUND|PASS_APP_REPLAY' out/wasm2c.log
python3 src/verify.py out
python3 src/snapshot_check.py out/*.json
