#!/usr/bin/env bash
set -euxo pipefail
# Common Simulator install/run. Simulator signing is ad hoc, not an iPhone provisioning result.
name=$1; exe=$2; shift 2
appid="org.cavetto.local.$name"; app="out/$name.app"
mkdir -p "$app"; cp "$exe" "$app/Probe"
for f in "$@"; do cp "$f" "$app/";done
cat > "$app/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleIdentifier</key><string>$appid</string><key>CFBundleExecutable</key><string>Probe</string><key>CFBundleName</key><string>$name</string><key>CFBundleVersion</key><string>1</string><key>CFBundleShortVersionString</key><string>1.0</string><key>CFBundlePackageType</key><string>APPL</string><key>MinimumOSVersion</key><string>17.0</string><key>CFBundleSupportedPlatforms</key><array><string>iPhoneSimulator</string></array></dict></plist>
PLIST
codesign --force --sign - "$app"; codesign --verify --strict "$app"
id=$(xcrun simctl list devices available -j | python3 -c 'import json,sys;print(next(d["udid"] for r,ds in reversed(list(json.load(sys.stdin)["devices"].items())) if "iOS-" in r for d in ds if d["name"].startswith("iPhone") and d.get("isAvailable")))')
xcrun simctl boot "$id" || true
xcrun simctl bootstatus "$id" -b
xcrun simctl install "$id" "$app"
python3 - "$id" "$appid" "$name" <<'PY'
import subprocess,sys
with open("out/"+sys.argv[3]+".log","w") as out,open("out/"+sys.argv[3]+".stderr","w") as err:
 r=subprocess.run(["xcrun","simctl","launch","--console",sys.argv[1],sys.argv[2]],stdout=out,stderr=err,timeout=360)
 print("SIM_LAUNCH_RC",sys.argv[3],r.returncode)
 sys.exit(r.returncode)
PY
grep -E '^PASS_|^FAIL_|^APP_START|^APP_ROUND' "out/$name.log" || true
if [[ "$name" == localcompiler ]]; then
 datadir=$(xcrun simctl get_app_container "$id" "$appid" data)
 find "$datadir" -name full-app.c -o -name 'edit*.wasm'
 cp -R "$datadir/tmp/CavettoLocalCompiler" out/local-generated
fi
