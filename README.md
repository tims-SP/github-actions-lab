# Cavetto native API binding generation lab (2026-12-30)

Isolated lab, not a change to tims-SP/Cavetto. Purpose: verify one generation pipeline, not claim arbitrary SDK APIs are automatically safe to expose.

## Evidence

- Metadata-only extraction: https://github.com/tims-SP/github-actions-lab/actions/runs/52667496686
- Full initial matrix: https://github.com/tims-SP/github-actions-lab/actions/runs/52668696105
- Windows retries: https://github.com/tims-SP/github-actions-lab/actions/runs/52668841407 and https://github.com/tims-SP/github-actions-lab/actions/runs/52669097520
- C success: https://github.com/tims-SP/github-actions-lab/actions/runs/52668696105/job/162994403463
- Apple success: https://github.com/tims-SP/github-actions-lab/actions/runs/52668696105/job/162994403567

## Architecture

WinMD (.NET System.Reflection.Metadata) or Apple/C headers (Clang AST) -> normalized signature metadata -> selected API allowlist + trusted semantic policy -> one generator -> WIT, native C/Objective-C shim and typed Rust Host. Guest uses wit-bindgen 0.64.1; component validation uses wasm-tools 1.264.0; host uses Wasmtime 51.0.0 bindgen. SDK declarations and C/Objective-C bridge are compiled using the original platform headers and SDK.

Use WIT/Component Model for public WASM contracts; C ABI is the private compiled native boundary, not a second public module interface. Generate platform-specific WIT packages, embed the corresponding provider and its native bindings at build time, and version those packages. A production embedding need not use libloading: it is an experiment baseline, not a proposal for downloadable OS API modules. Runtime adapters for other Cavetto WASM engines are outside this lab.

The source policy includes trusted C-expression snippets and callback descriptions. It is not an automatic ownership inference engine; pin and review these expressions and enforce signature drift checks before production. Do not expose raw pointers or platform-native objects to independent WASM memories.

## Footprint and limitations

- Shared generator: 201 physical lines; three input routes use 123 lines of input-reader code (69 Clang + 54 WinMD); generic guest/host templates total 93 lines, including benchmark and test scaffold. 417 combined physical lines, not a production estimate.
- Semantic policy: 60 physical lines, 19-line selection list. There are 0 handwritten per-API typed Host method bodies; policy, callback behavior and test assertions are handwritten.
- Generated output is checked by original platform compiler and Wasmtime component ABI; no entire SDK coverage or validation of all runtime combinations is implied.
- Callback case is native synchronous callback/block counting, not an arbitrary escaping closure running WASM guest code. Async case is a generated background task with logical cancellation; blocking native sleep is NOT interrupted, the worker is joined on drop.
- Thread restriction is an explicit owner-thread test, not inferred SDK-wide semantics. Ordinary resource drop count is checked, not proof of leak-free trap/panic/teardown behavior. Win32 GetLastError is only smoke-tested and should be captured in the same native operation in production.
- Benchmark compares direct calls to the *same generated native bridge* versus Wasmtime component guest -> Host -> bridge. Seven measured medians after one warmup, 300k scalar and 100k complex calls/round. Not a comparison of app performance or other runtimes; short strings/records only.
- The coverage denominator is a deliberately selected set of 16 APIs per source, 48 total. Explicit rejection is not a proof that the rejected API could never be generated; it marks unsupported semantics that do not yet have a generator rule.

## Final results (actual runtime PASS on all three paths)

Windows success: https://github.com/tims-SP/github-actions-lab/actions/runs/52669097520/job/162995724110

| Source | Extracted | Generated, runtime exercised | Without per-API policy | Policy-assisted | Explicitly unsupported | Direct scalar ns | WASM scalar ns | Direct complex ns | WASM complex ns |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| WinMD | 16/16 | 13/16 | 4 | 9 | 3 | 2.161 | 63.249 | 8.640 | 99.606 |
| Apple SDK | 16/16 | 14/16 | 2 | 12 | 2 | 12.033 | 68.085 | 81.045 | 353.331 |
| C headers | 16/16 | 12/16 | 2 | 10 | 4 | 1.357 | 43.311 | 9.627 | 97.826 |
| Total | 48/48 | 39/48 | 8 | 31 | 9 | | | | |

All three logs report PASS_GENERATED_RUNTIME, PASS_GENERATED_BENCH (scalar and complex), PASS_GENERATED_THREAD_GUARD. Resource count after ordinary drop is zero; background completion=1, cancellation status=2. Counts include destructor operations for Win32/SQLite. Test guest returns an API count, not an independent assertion count; two Windows scalar functions are smoke calls only. Strict scalar signature candidates: 14/48; 6 of these have optional explicit guard or background policy. Remaining accepted operations require semantic policy. No unsupported operation is silently emitted.

Generated output: 95 WIT lines, 81 native bridge lines, 368 Rust Host lines (including shared scaffold); compact policy serialized size 5,992 bytes across source-specific configurations. All three inputs use one implementation; Windows runner errors in the first two attempts were respectively MSVC environment variable override and Git Bash link.exe conflict, fixed in the final workflow. The final branch restores the three-platform matrix with the workflow fixes; passing job evidence comes from the concrete commits/runs above.

Generated CI artifacts:
- Windows: https://github.com/tims-SP/github-actions-lab/actions/runs/52669097520/artifacts/18207861168
- Apple: https://github.com/tims-SP/github-actions-lab/actions/runs/52668696105/artifacts/18205833703
- C: https://github.com/tims-SP/github-actions-lab/actions/runs/52668696105/artifacts/18207401485

Recommended single approach: WIT + Component Model Canonical ABI as the public WASM ABI, using one metadata-to-WIT/native-host generator with explicit audited policies. Retain C ABI internally for compiled native bridge modules. Reject unsupported semantics by default; do not maintain a parallel Node-API compatibility system. No changes were made to Cavetto.
