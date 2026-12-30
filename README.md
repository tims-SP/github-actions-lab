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
WebIDL upstream tested 12 individual WebIDL inputs in prior lab: 7 emitted WIT, 3 parsed (Storage, TextEncoder, TextDecoder); grouped event APIs unresolved type, full 654-file group panicked. Runtime candidate uses upstream TextEncoder output (including generated ArrayBuffer/Uint8Array definitions); missing encoder acquisition is manually added. All 19 raw interface declarations are invoked in the guest, with actual byte and alias/slice checks; the first complete invocation attempt failed the page-side comparison; second attempt proved all 19 called with zero remaining handles and correct UTF-8 bytes, but the expected string was decoded as Windows-1252 because the test page lacked charset. Fixed third attempt https://github.com/tims-SP/github-actions-lab/actions/runs/52644287382/job/162913510336 passed all 19 declarations, remaining=0, correct UTF-8 bytes [99,97,118,101,116,116,111,32,206,169]. Do not count auto-generated declarations as auto-generated native adapter implementations.
 
Diplomat 0.17.0 with runtime 0.16.3 independently generated C++ std::function callbacks and passed return-value, repeated invocation, and captured object ownership release: https://github.com/tims-SP/github-actions-lab/actions/runs/52644064922/job/162912746867. This is native C++ callback generation, not direct generation of WIT or cross-component reentry.

## Handwritten source
Line counts are nonblank physical source lines (dense fixture formatting, NOT a production complexity estimate): Common WIT 31; native Rust guest including tests 33; Python host including tests 51; typed Rust host including benchmark 79; native C dispatch ABI constants 3. Native provider code: Windows 44 (CsWin32 C# NativeAOT), Apple 37 (Rust), GIO 46 (C), Diplomat 12 Rust + 44 C++ fixture, Web 30 JS. GIR projection first 53 lines plus native tests in 109-line script, 6-line explicit WIT patch, 46-line Python host. Raw WebIDL adapter and patch separate from upstream-generated WIT. C# and Python are experimental harnesses only, not proposed production dependencies.

## Decision criteria
One maintained public contract and guest-facing binding chain: WIT-first. Reuse existing native bindings, avoid maintaining five reverse generators; where WIT Component Model is unsupported lower approved interfaces to Core WASM through a generated ABI adapter (not validated by these runs). No uniform platform API required: platform-specific packages are allowed and may be built in only on relevant OS. Native external addons could use versioned C ABI only when a genuine use case exists; no Node runtime required. Permission/observability, actual real Cavetto embedding, iOS/Android physical or simulator runtime, WAMR/Wasmi lowering, long-lived event scheduling and large data transfer performance are not certified here.

## Typed native and browser benchmark
Native host is Rust with generated Wasmtime bindgen and a checked ResourceTable. All native direct baselines call the same C ABI fixture used by host methods; the record baseline invokes native value and stamp, while the component variant additionally allocates/lowers the "cavetto" string and constructs a WIT record. Thus the record comparison is a realistic adapter-plus-marshalling delta, not a pure instruction benchmark. Native benchmark uses 300,000 iterations per round, one warmup and seven measured rounds, median. Browser uses 100,000 iterations, one warmup plus five, same run; Chrome's timer precision/JIT and different hardware mean rows are not directly comparable across OS. Each native row asserts equal sum and zero handles after measurement.

Typed run: https://github.com/tims-SP/github-actions-lab/actions/runs/52643954283 (d18642d1f061bb808cd0e4d9d550da8617aedb10). The raw-web job in this run retains the charset-failing evidence; corrected raw-web job is linked above. First Rust host attempt failed resource type visibility during bindgen macro expansion (52643229127); fixed by making all three resource types public, no runtime changes.

| Native provider | direct value ns | component value ns | direct record ns | component record ns | job |
| --- | ---: | ---: | ---: | ---: | --- |
| Windows | 14.859 | 105.653 | 29.778 | 216.745 | 162912711806 |
| macOS ARM | 17.953 | 97.831 | 608.488 | 819.082 | 162912711754 |
| Linux GIO | 21.427 | 155.424 | 52.584 | 324.778 | 162912711799 |
| Diplomat Linux | 11.614 | 116.754 | 25.064 | 206.995 | 162912711795 |
| Browser (direct JS/Jco) | 33 | 112 | 255 | 1126 | 162908511887 |

Native record operations are deliberately different across OS (e.g. Apple NSProcessInfo activeProcessorCount is costlier than Windows FILETIME). The component overhead is measured against each row's own direct baseline only. High-frequency graphics calls benefit from commands/batching; don't infer from this fixture that any specific real App will reach a particular FPS.

macOS Intel supplementary typed-host benchmark: job https://github.com/tims-SP/github-actions-lab/actions/runs/52643954283/job/162912711688 is still running at this checkpoint. Its functional checks already passed in the first native matrix; do not substitute Python or ARM timing for the Intel Rust timing. All five routes have a verified typed Rust/real browser benchmark independently of this additional architecture.
