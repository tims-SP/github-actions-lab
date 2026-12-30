# Cavetto WIT -> Core WASM runtime compatibility lab — 2026-12-30

Isolated github-actions-lab branch only. No Cavetto repository changes.

## Same contract, same guest

The exact WIT and Rust guest from the previous native code-generation experiment are byte-identical to that lab's C/SQLite/zlib fixture. WIT SHA-256:
`91e81076bc08fa2f7ecf6e7dbbcad2afb1a29e9e301cdbf3e549b244b09a8228`.
wit-bindgen 0.64.1 generated the core guest; wasm-tools 1.264.0 validated it and produced a Component Model artifact without modifying guest logic. Core WASM 23,519 bytes, SHA-256:
`537d660a681079ce85b2b3aac3316011d406dcfa447f57eb749ee46ca3cdef89`.
All completed build runs produced the same hash. 16 imports (14 ordinary and 2 resource destructors) and the same 12 original native API exercises with additional task lifecycle checks. Coverage here is of this selected world, NOT the entire WIT type system or all SDK APIs.

## One portable path

1. Use official `wit-parser` 0.264.0 Resolve/wasm_signature/SizeAlign to generate a typed JSON descriptor for the world.
2. Render the common C descriptor header and browser JSON; `wit-bindgen` produces the guest. All 16 signatures, sizes, alignments, payload offsets match the independently implemented reference; the generated header is byte-identical.
3. Native runtimes use one wasm-c-api C host with actual SQLite and zlib. WAMR has a small conditional for its extended vector initialization, header and instance setup; wamrc 2.4.6 uses `--opt-level=3 --size-level=0 --invoke-c-api-import`.
4. Browser uses Jco 1.44.0 to transpile the standard component to generated JS + core wasm; raw core also runs using the descriptor. Browser SQL.js and CRC32 are real implementations, but zlib version, native database status, error messages, blocking sleep and task behavior are test substitutes; not OS-native equivalence.

Official parser and header equality evidence: https://github.com/tims-SP/github-actions-lab/actions/runs/52782269822/job/163373904539
Core artifact: https://github.com/tims-SP/github-actions-lab/actions/runs/52782269822/artifacts/18254272376

## Same-machine native benchmark (authoritative for this fixture)

Ubuntu 22.04 x86_64, 4 vCPUs, AMD EPYC 9V74. One VM, one guest digest, same C code and same SQLite/zlib, engine-specific embedding. One warmup + seven measured rounds, scalar n=100,000, string n=20,000. Median ns per iteration inside guest. Direct provider calls do not allocate or copy guest memory.

| Engine | Core scalar ns | Core short string ns | Direct provider scalar ns | Direct provider short string ns | Runtime representation size | Result |
|---|---:|---:|---:|---:|---:|---|
| Wasmtime C API 51.0.1 | 56.621 | 257.693 | 4.603 | 8.120 | 23,519 B core | PASS |
| Wasmi C API 2.0.6 | 84.437 | 286.837 | 5.498 | 8.123 | 23,519 B core | PASS |
| WAMR AOT O3 2.4.6 | 13.147 | 103.580 | 4.937 | 8.662 | 41,220 B AOT | PASS |

All 16 imported signatures checked, Guest verify=12, normal resource drops count=0, logical async completion/cancellation=1/2. Guest linear memory 1,179,648 bytes for all three; NOT total process RSS. AOT file size is CPU/compilation dependent. WAMR's optimized C-API import path helps this narrow microbenchmark; it does not establish superiority on actual applications.
Evidence: https://github.com/tims-SP/github-actions-lab/actions/runs/52782269822/job/163374422002

## Browser engines, actual Playwright

| Engine | Raw core scalar ns | Raw core string ns | Jco scalar ns | Jco string ns |
|---|---:|---:|---:|---:|
| Chromium | 48 | 1505 | 43 | 585 |
| Firefox | 80 | 600 | 100 | 850 |
| WebKit | 70 | 750 | 80 | 550 |

All six paths functionally PASS (including normal resource drops and task status). Playwright 1.66.1, SQL.js 1.17.0, crc-32 1.2.2, Jco 1.44.0. Jco generated 22.2 KiB core and 85.8 KiB JS before minification. Not directly comparable to native benchmarks due to provider implementation and timing resolution. WebKit is a desktop headless browser engine, NOT the iOS app runtime.
Evidence: https://github.com/tims-SP/github-actions-lab/actions/runs/52781068352/job/163370250909

## Maintenance count / missing semantics

52 Rust lines official type descriptor, 22 Python lines rendering, 170 C lines shared host (includes native business provider, resource table and benchmarks), 94 JS lines browser test provider, raw descriptor adapter, Jco binding and checks; 12 JS lines Playwright runner. Build scripts separate. The older 70-line reference parser and comparison script are only independent proof, not production dependencies. These are compact physical lab lines, not an estimated production budget.

The experiment supports only tested memory32 synchronous WIT types and explicit task resources. Host still implements canonical lowering, bounds checks, allocation, resource table and trusted provider business semantics. It is not a general Component Model implementation, not a safe production host: trap/teardown cleanup, malformed input handling (lab aborts), full UTF-8 validation, arbitrary variants/nested values, resource transfer across separate components, actual native async cancellation and multi-instance isolation remain untested. Multiple runtime libraries in one process may require symbol isolation; test runs use separate processes. No claim for arbitrary WASM languages; this guest uses Rust. No JIT engine is required by Wasmi.

## iOS status (separate compile and execution gates)

Wasmi 2.0.6 was actually built as static libraries for both `aarch64-apple-ios` (25,278,792 B) and `aarch64-apple-ios-sim` (25,253,952 B) on Linux. Archive members validated as Mach-O ARM64 objects. These unlinked archives include Rust dependencies and are not the size of a final app binary. The interpreter performs no JIT compilation.
- Compile evidence: https://github.com/tims-SP/github-actions-lab/actions/runs/52782741895/job/163375553099
- Static archives: https://github.com/tims-SP/github-actions-lab/actions/runs/52782741895/artifacts/18253712410

The Apple SDK application link, actual iOS Simulator run and iOS-side performance **have not been verified**. At the checkpoint, macos-15 was cancelled before execution, macos-26 was also cancelled before execution, and macos-15-intel had started but had not finished:
- https://github.com/tims-SP/github-actions-lab/actions/runs/52780595221/job/163368515847
- https://github.com/tims-SP/github-actions-lab/actions/runs/52781813890/job/163373067605
- https://github.com/tims-SP/github-actions-lab/actions/runs/52782269822/job/163374421971

Do not treat a static archive build as an iOS Host runtime PASS. Simulators are not a substitute for physical iPhone/iPad measurements or distribution policy verification. The jobs are preserved so their eventual results can be checked without re-running the native or Web tests.

## Decision

Keep WIT / Component Model Canonical ABI as the single public interface contract. Build one Core WASM from official bindings, and optionally wrap the same guest into a component for Jco or native Component Model runtimes. Use the official parser and one native host adapter for engines without native Component Model support; the runtime-specific binding is a backend detail. For the selected native fixture, WAMR AOT is fastest, Wasmi is the non-JIT candidate, Wasmtime is a verified native implementation, Jco is the mature browser path. The iOS runtime acceptance is still pending. No main repository modifications.

Initial failures were infrastructure/adapter issues, not counted as passes: an obsolete Jco CLI option, WAMR's vector initialized before its engine plus its extra vector fields. Both fixed and retested. Final workflow restores the full official-generation matrix and retains reference scripts for regression evidence only.
