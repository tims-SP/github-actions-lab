# Cavetto — semantic binding matrix, 2026-12-30 (Asia/Shanghai)

## Scope and repositories
All runs are in the existing `tims-SP/github-actions-lab` repository. Cavetto main and PR #194 were not modified.
This is a controlled integration fixture, not the full Cavetto production host or a production native-addon loader. Providers are dynamically linked solely to reuse the exact native provider on direct and Component Model benchmark paths; platform capabilities in Cavetto are intended to be built-in and immutable.

## Common functional contract
The same Rust Guest (wit-bindgen 0.64.1) and handwritten 31-line WIT contract are used on the Wasmtime 51.0.0 native host and Jco-transpiled browser Component. The bytecode is generated and validated by wasm-tools 1.264.0. The native APIs are real: Win32 via CsWin32 0.3.382, Apple Foundation via objc2 0.6.5, GIO native C, Diplomat 0.10 generated native C binding, and Chrome Blob/EventTarget/ReadableStream. Verify mask 127 means seven assertions: owner and zero initial resources; create/read; structured snapshot; native callback/count; unsubscribe; subscription independent lifetime after parent release; zero final handles. Task start must report pending, trigger and cancel must report 1 and 2, and no handle may remain after explicit drop. Worker calls check the thread ownership indicator; this does not prove a production thread scheduler or a safe cross-thread reentrant callback mechanism. Native notifications are observed by guest through the resource/count API (not directly reentering guest from a host callback). Windows/Apple/Diplomat task cancellation is cooperative; GIO uses native cancellable pending pipe read; Chrome uses ReadableStream reader cancellation. Native resources and canonical resources have explicit drops, while the Web count checks disposal, not garbage collector finalization.

## First matrix
Build + all six jobs completed successfully: https://github.com/tims-SP/github-actions-lab/actions/runs/52642702463 (f02923b688efc22f72ae1b43b9813738917a5065). Job IDs:
- guest 162908186464
- Windows 162908511959
- Apple ARM 162908511929
- Apple Intel 162908512075
- GIO 162908511953
- Diplomat 162908511960
- Web 162908511887

Native first matrix used Python Wasmtime and ctypes as a functional test harness, so its performance is **not** native-runtime performance. Web Jco real browser median of 5 measurements: value direct 33 ns, via Component 112 ns; record JS 255 ns, via Component 1126 ns. These are a microbenchmark, not throughput for Scene/Rune or large assets.

## Generated input coverage
Prior experiment: WinMD/CsWin32 native binding generation proven, but no SDK-to-WIT converter provided; objc2 generated native bindings likewise, and Diplomat generates C/C++ bindings from an authored Rust bridge, not WIT. GIR custom conservative projection extracted 22/22 metadata entries and emitted 11/22 candidate declarations. Actual retry https://github.com/tims-SP/github-actions-lab/actions/runs/52643562412/job/162911062185 regenerated the same 11 from native introspection and invoked all 11 from a compiled WASM Guest; two manual interface functions supply FileInfo acquisition and a FileInputStream-to-InputStream view. 11 remaining APIs were blocked by callback/out-array/async/enum/boxed resource semantics. The first attempt failed on newer runner GI API, fixed by pinning Ubuntu 24.04.
WebIDL upstream tested 12 individual WebIDL inputs in prior lab: 7 emitted WIT, 3 parsed (Storage, TextEncoder, TextDecoder); grouped event APIs unresolved type, full 654-file group panicked. Runtime candidate uses upstream TextEncoder output (including generated ArrayBuffer/Uint8Array definitions); missing encoder acquisition is manually added. All 19 raw interface declarations are invoked in the guest, with actual byte and alias/slice checks; the first complete invocation attempt failed final resource-state assertion and is being investigated. Do not count auto-generated declarations as auto-generated native adapter implementations.
 
## Handwritten source
Line counts are nonblank physical source lines (dense fixture formatting, NOT a production complexity estimate): Common WIT 31; native Rust guest including tests 33; Python host including tests 51; typed Rust host including benchmark 79; native C dispatch ABI constants 3. Native provider code: Windows 44 (CsWin32 C# NativeAOT), Apple 37 (Rust), GIO 46 (C), Diplomat 12 Rust + 44 C++ fixture, Web 30 JS. GIR projection first 53 lines plus native tests in 109-line script, 6-line explicit WIT patch, 46-line Python host. Raw WebIDL adapter and patch separate from upstream-generated WIT. C# and Python are experimental harnesses only, not proposed production dependencies.

## Decision criteria
One maintained public contract and guest-facing binding chain: WIT-first. Reuse existing native bindings, avoid maintaining five reverse generators; where WIT Component Model is unsupported lower approved interfaces to Core WASM through a generated ABI adapter (not validated by these runs). No uniform platform API required: platform-specific packages are allowed and may be built in only on relevant OS. Native external addons could use versioned C ABI only when a genuine use case exists; no Node runtime required. Permission/observability, actual real Cavetto embedding, iOS/Android physical or simulator runtime, WAMR/Wasmi lowering, long-lived event scheduling and large data transfer performance are not certified here.
