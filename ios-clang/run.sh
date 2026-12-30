#!/usr/bin/env bash
set -euxo pipefail
mkdir -p out assets
git clone https://github.com/binji/wasm-clang.git upstream-clang
git -C upstream-clang checkout 648c4a89997a351eef75cdaec3ef5b89d4937dec
for f in shared.js clang lld memfs sysroot.tar;do cp "upstream-clang/$f" assets;done
cp ios-clang/index.html assets/
file assets/clang assets/lld assets/memfs
for f in clang lld memfs;do test "$(xxd -p -l 4 assets/$f)" = 0061736d;done
xcrun --sdk iphonesimulator clang -target x86_64-apple-ios17.0-simulator -fobjc-arc ios-clang/Compiler.m -framework UIKit -framework WebKit -o out/clang-sim
xcrun --sdk iphoneos clang -target arm64-apple-ios17.0 -fobjc-arc ios-clang/Compiler.m -framework UIKit -framework WebKit -o out/clang-device
echo PASS_CLANG_DEVICE_LINK_ONLY
bash ios-local/sim.sh clangcompiler out/clang-sim assets/*
grep -q '^PASS_CLANG_LOCAL_WASM answer=42 ' out/clangcompiler.log
grep -q '^PASS_CLANG_LOCAL_WASM answer=43 ' out/clangcompiler.log
grep -q '^PASS_CLANG_WEBKIT_COMPLETE' out/clangcompiler.log
id=$(xcrun simctl list devices booted -j | python3 -c 'import sys,json;print(next(d["udid"] for ds in json.load(sys.stdin)["devices"].values() for d in ds if d["state"]=="Booted"))')
datadir=$(xcrun simctl get_app_container "$id" org.cavetto.local.clangcompiler data)
# This linking/signing step is intentionally external to the iOS runtime, via Apple's normal SDK/signing workflow.
printf '#include <stdio.h>\nextern int answer(void);\nint main(void){int x=answer();printf("SIGNED_NATIVE_ANSWER %%d\\n",x);return x==42?0:2;}\n' > out/check.c
for arch in x86_64 arm64;do
 f="$datadir/tmp/$arch.o"
 if ! test -s "$f";then echo "BLOCKED_NATIVE_OBJECT $arch";continue;fi
 cp "$f" "out/$arch.o"; file "out/$arch.o"
 sdk=iphonesimulator;triple=x86_64-apple-ios17.0-simulator
 if [[ "$arch" == arm64 ]];then sdk=iphoneos;triple=arm64-apple-ios17.0;fi
 if xcrun --sdk "$sdk" clang -target "$triple" out/check.c "out/$arch.o" -o "out/signed-$arch";then
  echo PASS_EXTERNAL_LINK "$arch"
  if [[ "$arch" == x86_64 ]];then
   bash ios-local/sim.sh nativeanswer "out/signed-$arch"
   grep -q '^SIGNED_NATIVE_ANSWER 42' out/nativeanswer.log
   echo PASS_SIGNED_NATIVE_FROM_SIMULATOR_OBJECT
  fi
 else echo FAIL_EXTERNAL_LINK "$arch";fi
done
