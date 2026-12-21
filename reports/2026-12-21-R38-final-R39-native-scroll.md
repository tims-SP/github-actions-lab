# R38 final / R39 actual native wheel input
Date: 2026-12-21. Upstream pins unchanged.

## R38 Q02 matched native resources
[CI 50714200183](https://github.com/tims-SP/github-actions-lab/actions/runs/50714200183) succeeded, native and persist jobs both success, duration 21m21s. Input commit 89c78b3f8d293c1fea5a7cbf6054fc21e00aa16b; archive commit 9b949e1eb11035d67804e0b0f8f565406bac5368. [Raw evidence](../runs/50714200183-1/paired-native-linux). Read paired.json, actual probe, CPU/Vulkan identification and both job logs. One common Ubuntu 24.04 runner, AMD EPYC 7763 (4 logical CPUs), Xvfb/X11, Mesa llvmpipe CPU Vulkan. Equivalent two 320x240 window / centered colored rectangle fixture, both built Release at the existing pins. One excluded warm-up per engine; ABBA x3. All 14 executions including warmups passed, all ready/final RGB exact, each sampled 21 times over 10 s (252 measured samples total). No failed trial excluded.

| Engine | Label | Result | Observed readiness ms | Idle CPU % one core | Median idle RSS MiB | Samples |
|---|---|---|---:|---:|---:|---:|
| rune | warmup-0 | pass | 177.734 | 0.000 | 182.180 | 21 |
| gpui | warmup-1 | pass | 771.733 | 0.300 | 134.652 | 21 |
| rune | trial-2 | pass | 123.661 | 0.000 | 135.281 | 21 |
| gpui | trial-3 | pass | 228.505 | 0.300 | 121.848 | 21 |
| gpui | trial-4 | pass | 228.239 | 0.500 | 121.273 | 21 |
| rune | trial-5 | pass | 138.160 | 0.000 | 135.117 | 21 |
| rune | trial-6 | pass | 121.614 | 0.000 | 134.871 | 21 |
| gpui | trial-7 | pass | 245.809 | 0.400 | 121.887 | 21 |
| gpui | trial-8 | pass | 225.862 | 0.400 | 122.066 | 21 |
| rune | trial-9 | pass | 135.587 | 0.000 | 134.914 | 21 |
| rune | trial-10 | pass | 121.129 | 0.000 | 135.332 | 21 |
| gpui | trial-11 | pass | 226.296 | 0.400 | 122.277 | 21 |
| gpui | trial-12 | pass | 227.164 | 0.300 | 122.172 | 21 |
| rune | trial-13 | pass | 135.438 | 0.000 | 135.133 | 21 |

Formal trial min / median / max:
| Metric | Rune | GPUI |
|---|---|---|
| observed readiness ms | 121.129 / 129.549 / 138.160 | 225.862 / 227.702 / 245.809 |
| idle CPU % single core | 0 / 0 / 0 | 0.300 / 0.400 / 0.500 |
| trial-median RSS MiB | 134.871 / 135.125 / 135.332 | 121.273 / 121.977 / 122.277 |
| largest observed idle RSS MiB | 135.332 | 122.277 |
| sampled threads | 18 | 25 |

Rune median observed readiness is about 43.1% shorter in this workload, GPUI median idle process RSS about 9.7% lower. Rune CPU zero means no increment at process CPU sampling resolution, not literally no CPU use. Both observed readiness intervals include polling, window movement and screenshot detection, not intrinsic first-frame latency; warmed process starts do not measure cold boot. Process RSS includes mapped pages, not unique memory or system-wide cost; software Vulkan and single host do not establish physical GPU, cross-platform performance, power, statistical population or production workload ranking. Q02 gains bounded matched native evidence; other platforms and cold-start variants remain open.

## R39 Q08 actual wheel scrolling
[Lab commit f1ee824](https://github.com/tims-SP/github-actions-lab/commit/f1ee8242a59d6962844c743a5a3c1b27afae6c92), [CI 50721167570](https://github.com/tims-SP/github-actions-lab/actions/runs/50721167570) in progress at check. Checked repository running and queued lists (both empty before submission) and main/results heads. No duplicate launch. Reuse successful R38 native build/persist workflow and R17-style fixed-row public list APIs already present in experiments/rune-gpui/list_rune.rs and list_gpui.rs. Same 10,000 fixed 20px colored rows, 320x400 view, actual X11 mouse wheel down twice and return to top. Verify interior screenshot stripe order/height, visible range progression, initial/return color scan and bounded unique row construction. Archive every stage, logs, fixture, pins and per-engine status. No timing ranking: event behavior, inertia and instrumentation differ. Variable heights/waterfall, actual device scrolling and pixel-perfect entire viewport remain outside this specific check. New native list integration and screenshot/visible-range assumptions not yet verified; do not treat a driver assertion failure as engine failure until diagnosed.

Remaining acceptance scope from [R36 checkpoint](2026-12-21-R36-final-R37-native-multiwindow.md) and [R37 checkpoint](2026-12-21-R37-final-R38-paired-native-resources.md) still applies; Q02 matched Linux evidence added. No Cavetto or third-party engine repository modifications.
