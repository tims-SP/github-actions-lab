#!/usr/bin/env bash
set -euxo pipefail
git clone --depth 1 --branch v2.0.6 --recurse-submodules --shallow-submodules https://github.com/wasmi-labs/wasmi.git wasmi
if [[ "$(uname -m)" == arm64 ]]; then simtarget=aarch64-apple-ios-sim; simarch=arm64; else simtarget=x86_64-apple-ios; simarch=x86_64; fi
rustup target add "$simtarget" aarch64-apple-ios
h="$(find wasmi -name wasm.h | head -1)";test -n "$h"
# Wasmi is an interpreter. No JIT backend is linked.
for target in "$simtarget" aarch64-apple-ios; do
 cargo build --release --manifest-path wasmi/crates/c_api/artifact/Cargo.toml --target "$target"
 a="$(find "wasmi/target/$target/release" -maxdepth 1 -name 'libwasmi*.a' | head -1)";test -n "$a"
 if [[ "$target" == "$simtarget" ]]; then sdk=iphonesimulator; triple="$simarch-apple-ios17.0-simulator"; out=Probe.app/Probe; mkdir -p Probe.app
 else sdk=iphoneos; triple=arm64-apple-ios17.0; out=Probe-device; fi
 xcrun --sdk "$sdk" clang -target "$triple" -isysroot "$(xcrun --sdk "$sdk" --show-sdk-path)" -O3 -I "$(dirname "$h")" -I generated src/host.c "$a" -lsqlite3 -lz -framework Foundation -framework Security -liconv -lresolv -o "$out"
 file "$out"
done
echo PASS_IOS_DEVICE_LINK
cp core.wasm Probe.app/core.wasm
cat > Probe.app/Info.plist <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleIdentifier</key><string>org.cavetto.coreprobe</string><key>CFBundleExecutable</key><string>Probe</string><key>CFBundleName</key><string>Probe</string><key>CFBundleVersion</key><string>1</string><key>CFBundleShortVersionString</key><string>1.0</string><key>CFBundlePackageType</key><string>APPL</string><key>MinimumOSVersion</key><string>17.0</string><key>CFBundleSupportedPlatforms</key><array><string>iPhoneSimulator</string></array><key>UIDeviceFamily</key><array><integer>1</integer></array></dict></plist>
PLIST
codesign --force --sign - Probe.app
xcrun simctl list devices available -j > devices.json
id=$(python3 - <<'PY'
import json
d=json.load(open('devices.json'))['devices']
for runtime,devs in reversed(list(d.items())):
 if 'iOS-' in runtime:
  for device in devs:
   if device['name'].startswith('iPhone') and device.get('isAvailable'): print(device['udid']);raise SystemExit
raise SystemExit('no simulator')
PY
)
xcrun simctl boot "$id" || true
xcrun simctl bootstatus "$id" -b
xcrun simctl install "$id" Probe.app
path="$(xcrun simctl get_app_container "$id" org.cavetto.coreprobe app)"
xcrun simctl launch --console "$id" org.cavetto.coreprobe "$path/core.wasm" | tee ios.log
grep PASS_CORE_ALL ios.log
echo PASS_IOS_SIMULATOR_INTERPRETER
