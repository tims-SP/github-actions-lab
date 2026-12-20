# R31 final / R32 Windows native — 2026-12-21 (Asia/Shanghai)

## R31 verified
[Run 50669538045](https://github.com/tims-SP/github-actions-lab/actions/runs/50669538045), main 679f3bac428d85e25175d62c8151d0f324aa8279. Both native jobs and persist succeeded. Raw archive e0a16421dc62e12211efed07b73aa515233f012a; [directory](../runs/50669538045-1/). Actual job logs checked; release build succeeded on both, artifacts uploaded and persisted.

| Observation | Rune | GPUI |
|---|---:|---:|
| Official example | hello switch | input |
| Native visible X11 client | 320x200 | 300x300 |
| First nonuniform window observed (ms) | 382.058 | 414.558 |
| First frame distinct colors | 147 | 1149 |
| Input pixel difference | click 1161; second 1161; round-trip 0 | ASCII typing 3523 |
| 10-second process CPU % of one core | 0.099907 | 0.199862 |
| Last process RSS bytes | 166219776 | 133279744 |
| Last process RSS MiB | 158.52 | 127.11 |
| Runner CPU | EPYC 7763 (4 vCPU) | EPYC 9V74 (4 vCPU) |

[Rune result](../runs/50669538045-1/native-linux-rune/result.json), [GPUI result](../runs/50669538045-1/native-linux-gpui/result.json), [Rune idle samples](../runs/50669538045-1/native-linux-rune/idle.json), [GPUI idle samples](../runs/50669538045-1/native-linux-gpui/idle.json). Both report llvmpipe CPU Vulkan device (LLVM 20.1.2). Input checks are image-delta oracles; GPUI does not establish exact text contents. Rune initial idle RSS 232046592 bytes then 166219776 for remaining ten samples. Process-only RSS, 11 samples each over approximately ten seconds, one launch each; first nonuniform observation includes polling/capture. Different CPU models, examples, resolutions and separate runners make ratios or performance ranking invalid. Xvfb/software graphics are not physical GPU or Wayland evidence. Q01 Linux X11 functional subitems and Q02 exploratory native resources now have actual evidence, not entire Q01/Q02 passes.

## R32
Before pushing, repository queued and in_progress queries both returned zero. [New workflow](https://github.com/tims-SP/github-actions-lab/blob/a8a172a1a1711d86e909ea8b096e9bc3030a1667/.github/workflows/rune-gpui-windows-native.yml) committed to main at a8a172a1a1711d86e909ea8b096e9bc3030a1667. Push triggered [50675692570](https://github.com/tims-SP/github-actions-lab/actions/runs/50675692570), queued at first verification. No separate dispatch.
Windows-2025 matrix builds pinned official examples with locked dependencies; detects foreground Win32 client window owned by launched PID, screen capture, OS click/typing and image delta, 11 idle CPU/RSS samples, system/video/session metadata, locks, logs and images. Probe and build scripts are syntax-checked in CI. Actual Windows interactive desktop availability, graphics support, window geometry and input assertions remain unverified; if environment is not interactive, classify based on evidence, not as automatic engine failure. Example startup working directory is Lab root, unlike R31 upstream root; if assets fail to load this must be checked. No upstream or Cavetto changes. Different official workloads, no paired performance or physical device claim. Full Q01–Q13 remains open.