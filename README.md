# GitHub Actions Lab

A public test repository for reproducible builds, benchmarks, and cross-platform verification on GitHub Actions. Each experiment has its own workflow so it can be run independently.

## Available experiments

| Workflow | What it measures |
| --- | --- |
| [iOS no-JIT simulator benchmark](https://github.com/tims-SP/github-actions-lab/actions/workflows/ios-nojit.yml) | Hermes and QuickJS-ng with source and precompiled bytecode |
| [iOS Simulator QuickJS-JIT verification](https://github.com/tims-SP/github-actions-lab/actions/workflows/ios-quickjs-jit.yml) | QuickJS-JIT interpreter and tier requests, checked against native-entry counters and a platform capability probe |

Open [Actions](https://github.com/tims-SP/github-actions-lab/actions), select a workflow, and choose **Run workflow**. Each run publishes its own logs and artifacts.

## iOS no-JIT benchmark

GitHub Actions → iOS no-JIT simulator benchmark → Run workflow. Standard arm64 macOS runner with iPhone Simulator (not physical iPhone performance). Uses pinned Hermes and QuickJS-ng source plus the original QuickJS-JIT numeric function. The benchmark driver adds 32 fixed invocations and checks the final sum. All four modes use the same program; both engines compare source and their own build-time bytecode. Hermes is configured with JIT disabled in both the build and the runtime. This is a smoke benchmark, not a comprehensive engine ranking.

Ten interleaved, independent processes per mode. Reports file-reading, VM-initialization, evaluation and process RSS/peak; no App time-to-interactive or per-VM heap claim. The timed evaluation includes source compilation or bytecode decoding depending on format. The job exports simulator identity, platform markers, build logs, per-process samples and a summary CSV. No secrets, paid runners, or business source are required. Upstream workloads and dependencies retain their upstream licenses.
