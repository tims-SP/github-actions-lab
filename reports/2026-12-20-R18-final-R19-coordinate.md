# R18 final / R19 coordinate input retest — 2026-12-20

## R18: Q11 fixed-work stability

- Lab input commit: `547125b136a0bc7e5aa73f37644fa0181e66a127`.
- [Actions 50580699002](https://github.com/tims-SP/github-actions-lab/actions/runs/50580699002): paired and persist jobs both success.
- [Durable raw evidence](../runs/50580699002-1/stability-pair-linux/): environment.json, stability.json, pair.json, resource samples, gzip frame records, final images and build/driver logs.
- 1,024 moving rectangles, 2,000,000 rendered frames per engine, Linux software Vulkan (lavapipe), synchronous readback, unchanged upstream pins. Each frame center checked; final full image checked against oracle. Pair status pass, final pixel difference fraction zero.

| Metric | GPUI | Rune |
| --- | ---: | ---: |
| Frames | 2,000,000 | 2,000,000 |
| Wall seconds | 3392.395 | 4618.043 |
| Wall minutes | 56.54 | 76.97 |
| P50 frame ms | 1.671708 | 2.328081 |
| P95 frame ms | 1.758263 | 2.603754 |
| P99 frame ms | 1.834932 | 2.688009 |
| Maximum frame ms | 6.839430 | 7.293257 |
| First 10k P50 ms | 1.699158 | 2.329955 |
| Last 10k P50 ms | 1.672785 | 2.337013 |
| Sampled peak RSS MiB | 112.055 | 166.012 |
| Early/late steady RSS median delta bytes | 0 | 0 |
| Last sampled CPU seconds | 6815.62 | 13869.47 |
| Resource samples | 3391 | 4615 |

GPUI is 1.361x faster by total fixed-work wall time and has lower observed peak RSS. Rune used 2.035x the sampled process CPU seconds. No increase in steady sampled median RSS for either engine; this is not proof of no leaks. GPUI does not meet a 60-minute observation threshold (56.54 min); Rune does. Both exceed 30 minutes. No physical GPU, thermal, energy, native presentation or idle evidence is inferred; Q11 remains partial. Per-frame center validation is not per-frame full-image equivalence.

## R19: Q12 actual Scene / Rune probe

- [Attempt 2: 50591092561](https://github.com/tims-SP/github-actions-lab/actions/runs/50591092561) paired job failed; persist succeeded. [Raw runtime log](../runs/50591092561-1/cavetto-rune-bridge-linux/bridge-run.log).
- Actual Cavetto Scene -> Rune draw-list translation passed for independent A and B fixtures. Both produced one 40x30 rectangle with correct color, both node-ID keyed LayoutRect events matched actual paint, and A was unchanged after B was mounted. This is a headless draw-list and layout-event result, not pixel-rendered output or native Surface acceptance.
- `node_rect(NodeId(2))` returned None. `click_node(NodeId(2))` panicked with `cannot click "embed:2": no live element with that key`. The rest of the original probe did not execute.
- Read pinned [headless.rs](https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune-embed/src/headless.rs), [view.rs](https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune-embed/src/view.rs) and [runtime API](https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune-runtime/src/runtime/api/elements.rs). Both failing helpers use element-key lookup; the layout event is generated separately by the node's layout handler. Exact reason the live selector is unavailable is not yet established.
- Lab-only [commit 12c80bc](https://github.com/tims-SP/github-actions-lab/commit/12c80bc203dfb3ffb8b5c9f54268830075163983) preserves named-helper result separately on B, exercises real pointer move/down/up/frame for inside and outside points on A, and passes the ID of the actual emitted Press event into the actual Cavetto dispatch chain instead of a hardcoded target. Existing checks of geometry, event contents, isolation, revision/generation, mutation and rollback retained. No synthesized event. Named helper failure is not reclassified as pass.
- [R19 retest 50596297476](https://github.com/tims-SP/github-actions-lab/actions/runs/50596297476) in progress as of this report. Q12 not passed. No full u64 mapping, SpiderMonkey, native windows/GPU, production host or equivalent GPUI pair yet.

No upstream or Cavetto repository modifications. No duplicate active run launched. Q01–Q13 overall acceptance remains incomplete.
