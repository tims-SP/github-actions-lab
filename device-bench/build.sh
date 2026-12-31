#!/bin/bash
set -euo pipefail
sdk="${1:-iphoneos}"
target=arm64-apple-ios17.0
[[ "$sdk" == iphonesimulator ]] && target="$target-simulator"
dest="$PWD/build-$sdk"
mkdir -p "$dest"
python3 src/restore.py
python3 - "$dest" <<'PY'
import pathlib,sys
d=pathlib.Path(sys.argv[1])
s=pathlib.Path('src/runner.c').read_text()
start=s.index('static void startup(const char*path){\n ck(wasm_runtime_init()')
end=s.index('static uint32_t ncall',start)
xip=s[:start]+'''extern const unsigned char cavetto_aot_start[],cavetto_aot_end[];
static void startup(const char*path){
 (void)path;ck(wasm_runtime_init(),"runtime init");
 uint32_t n=(uint32_t)(cavetto_aot_end-cavetto_aot_start);
 ck(wasm_runtime_is_xip_file(cavetto_aot_start,n),"XIP file");
 char error[256]={0};LoadArgs args={0};args.wasm_binary_freeable=false;
 wamr_module=wasm_runtime_load_ex((uint8_t*)cavetto_aot_start,n,&args,error,sizeof(error));
 if(!wamr_module)fprintf(stderr,"XIP LOAD %s\\n",error);
 ck(wamr_module!=NULL,"XIP module");
}
'''+s[end:]
for name,src in [('xip',xip),('wasm2c',s)]:
 src=src.replace('static void ck(','''#include <setjmp.h>
#include <stdarg.h>
static FILE *cv_log;
static jmp_buf cv_jmp;
static void cv_fail(int code){longjmp(cv_jmp,code);}
#define printf(...) fprintf(cv_log,__VA_ARGS__)
#define puts(s) fputs(s "\\n",cv_log)
#define stderr cv_log
#define stdout cv_log
#define exit cv_fail
static void ck(''')
 # avoid stdio macros on Darwin; redefine only after undef
 src=src.replace('#define stderr cv_log','#undef stderr\n#define stderr cv_log').replace('#define stdout cv_log','#undef stdout\n#define stdout cv_log')
 src=src.replace('int main(int argc,char**argv)','static int run_internal(int argc,char**argv)')
 src=src.replace('puts("PASS_APP_REPLAY");return 0;', '''puts("PASS_APP_REPLAY");
 for(uint32_t j=0;j<count;j++)free(rows[j].data);free(rows);
 #ifdef STATIC_WASM2C
 for(int a=0;a<3;a++)wasm2c_app_free(&apps[a].guest);
 wasm_rt_free();
 #elif defined(NATIVE_WAMR)
 for(int a=0;a<3;a++){wasm_runtime_destroy_exec_env(apps[a].exec);wasm_runtime_deinstantiate(apps[a].inst);}
 wasm_runtime_unload(wamr_module);wasm_runtime_destroy();
 #endif
 return 0;''')
 src+='\nint cv_'+name+'(const char *trace,const char *path){cv_log=fopen(path,"w");if(!cv_log)return 3;int r=setjmp(cv_jmp);if(!r){char *argv[]={"bench","embedded",(char*)trace};r=run_internal(3,argv);}fclose(cv_log);cv_log=NULL;return r;}\n'
 (d/(name+'.c')).write_text(src)
PY
# Both native code paths are linked into the signed executable at build time.
cat > "$dest/xip.S" <<'ASM'
.section __TEXT,__cavetto,regular,pure_instructions
.p2align 4
.globl _cavetto_aot_start
.globl _cavetto_aot_end
_cavetto_aot_start:
.incbin "optimized/arm64.aot"
_cavetto_aot_end:
ASM
[[ -d wamr ]] || git clone --depth 1 --branch WAMR-2.4.6 https://github.com/wasm-micro-runtime/wasm-micro-runtime.git wamr
cmake -S wamr/product-mini/platforms/darwin -B "$dest/wamr" -DCMAKE_SYSTEM_NAME=iOS "-DCMAKE_OSX_SYSROOT=$(xcrun --sdk "$sdk" --show-sdk-path)" -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=17.0 -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY -DCMAKE_BUILD_TYPE=Release -DWAMR_BUILD_TARGET=AARCH64 -DWAMR_BUILD_INTERP=0 -DWAMR_BUILD_AOT=1 -DWAMR_BUILD_JIT=0 -DWAMR_BUILD_FAST_JIT=0 -DWAMR_BUILD_LIBC_WASI=1 -DWAMR_BUILD_REF_TYPES=1 -DWAMR_BUILD_LIBC_BUILTIN=0 -DWAMR_DISABLE_HW_BOUND_CHECK=1
cmake --build "$dest/wamr" --target vmlib -j 4
lib=$(find "$dest/wamr" -name libiwasm.a -o -name libvmlib.a | head -1)
cc=(xcrun --sdk "$sdk" clang -target "$target" -O3 -ffp-contract=off)
"${cc[@]}" -DNATIVE_WAMR -I wamr/core/iwasm/include -c "$dest/xip.c" -o "$dest/xip.o"
"${cc[@]}" -c "$dest/xip.S" -o "$dest/xipblob.o"
flags=(-DSTATIC_WASM2C -DWASM_RT_USE_MMAP=0 -DWASM_RT_MEMCHECK_BOUNDS_CHECK=1 -I generated)
"${cc[@]}" "${flags[@]}" -c "$dest/wasm2c.c" -o "$dest/wasm2c.o"
for source in app wasm-rt-impl wasm-rt-mem-impl; do
 "${cc[@]}" "${flags[@]}" -c "generated/$source.c" -o "$dest/$source.o"
done
xcrun libtool -static -o "$dest/libBench.a" "$dest/xip.o" "$dest/xipblob.o" "$dest/wasm2c.o" "$dest/app.o" "$dest/wasm-rt-impl.o" "$dest/wasm-rt-mem-impl.o" "$lib"
app="$dest/CavettoBench.app"
mkdir -p "$app"
"${cc[@]}" -fobjc-arc -framework UIKit -framework Foundation device-bench/DeviceBench.m "$dest/libBench.a" -o "$app/CavettoBench"
cp trace.bin fixtures/trace.json fixtures/expected.json "$app/"
python3 - "$app" "$sdk" <<'PY'
import pathlib,plistlib,sys
d=pathlib.Path(sys.argv[1]); sdk=sys.argv[2]
p=dict(CFBundleIdentifier='org.cavetto.benchmark',CFBundleExecutable='CavettoBench',CFBundleName='CavettoBench',CFBundleDisplayName='Cavetto Bench',CFBundleShortVersionString='1.0',CFBundleVersion='1',CFBundlePackageType='APPL',CFBundleInfoDictionaryVersion='6.0',LSRequiresIPhoneOS=True,MinimumOSVersion='17.0',UIDeviceFamily=[1,2],UILaunchScreen={},CFBundleSupportedPlatforms=['iPhoneOS' if sdk=='iphoneos' else 'iPhoneSimulator'])
(d/'Info.plist').write_bytes(plistlib.dumps(p))
PY
xcrun vtool -show-build "$app/CavettoBench" > "$dest/build-platform.txt"
otool -l "$app/CavettoBench" > "$dest/macho.txt"
grep -A5 'sectname __cavetto' "$dest/macho.txt"
if [[ "$sdk" == iphoneos ]]; then
 mkdir -p dist "$dest/Payload"
 # This is an unsigned package awaiting the user's ordinary developer signature.
 codesign --remove-signature "$app/CavettoBench" || true
 cp -R "$app" "$dest/Payload/"
 (cd "$dest" && zip -qry "$OLDPWD/dist/CavettoBench-iOS-ARM64-unsigned.ipa" Payload)
 cp "$dest/build-platform.txt" dist/
 cp "$dest/macho.txt" dist/
else
 codesign --force --sign - "$app"
 codesign --verify --strict "$app"
fi
