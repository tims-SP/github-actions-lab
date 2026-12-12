# JS runtime benchmark lab — v2 pilot

Linux x64 first batch, independent of Cavetto. Upstream pins in native.py. Run workflow js-runtime-native.yml. Octane 2 shell adapter is a diagnostic legacy standard, not official browser scoring or a modern suite. Source text is concatenated in the upstream load order; algorithm/scoring are unchanged. Fixed-size startup bundles are synthetic. Warmup curves use a fixed integer workload for 10 seconds; the first correctness call is excluded from timed windows and explicitly disclosed. No CPU affinity restriction for this first run. Separate diagnostic sampling from primary timing.

## Size protocol
Report download archive, extracted distribution (regular file bytes), runtime executable, source, code cache, HBC, and standalone executable (including runtime) separately. Each individual file has SHA256, raw bytes and gzip level 6 bytes; gzip is an estimate, not network transfer size. Linked system libraries listed separately; do not call executable size a complete deployment size. For WASM follow-up measure wasm binary, JS glue, other required files, combined install and gzip/Brotli transport size. Do not compare standalone executable bytes with bytecode-only bytes as equivalent.

## Evidence
Raw JSONL, CSV, environment, manifest, compiler and process output, 100ms diagnostic RSS/PSS/private pages and CPU ticks, time windows, Octane sub-scores, size records and summary. Invalid and unsupported runs retained. The compile sentinel detects observable target output (not a general proof of no execution); a stronger no-execution probe and JIT configuration verification are pending. V8 cache loader fails if cached data rejected. Bun and QJS standalone bytecode are a different packaging mode, not standalone bytecode files. Node cache source comparison uses identical vm loader and flags. Source Deno samples use fresh DENO_DIR. File system cache is uncontrolled.

## Remaining gates
JetStream 3, Test262, JIT tier probes, true cold/warm host separation, fixed call-count sweeps, GC traces, multi-instance RSS/PSS, PGO, AOT, native engine shells, browsers and real WASM runtimes, mobile and cross-platform runs, independent runner replications and uncertainty analysis. No simulated values count as results. This is first-batch data collection, not final acceptance.
