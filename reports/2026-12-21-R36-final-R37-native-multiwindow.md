# R36 final / R37 native multiwindow and Q13 audit checkpoint
Date: 2026-12-21 (Asia/Shanghai). Pins unchanged.

## R36 actual native soak
[CI 50700794761](https://github.com/tims-SP/github-actions-lab/actions/runs/50700794761), input aecd8075845f62bfe7bd4ce32aea22c9c48cbc43, both native jobs and persist success (37m25s total). [Raw evidence](../runs/50700794761-1), archive commit 5409e32bd8c45e27a00f1ff4a31ebae97a3fbc05. Read each result.json and all 481 JSONL samples / 60 cycle records.

| Metric | Rune | GPUI |
|---|---:|---:|
| elapsed seconds | 1800.005 | 1800.005 |
| cycles passed | 60/60 | 60/60 |
| resource samples | 481 | 481 |
| process CPU seconds | 3.56 | 17.37 |
| RSS start bytes | 167092224 | 133038080 |
| RSS end bytes | 167145472 | 140050432 |
| RSS peak bytes | 167149568 | 140050432 |
| first 5 min median RSS bytes | 167120896 | 133578752 |
| last 5 min median RSS bytes | 167145472 | 139689984 |
| sampled thread count min/max | 15/15 | 23/23 |
| minimum changed pixels first/second input | 1161/1161 | 4270/4144 |
| maximum roundtrip pixel delta | 0 | not tested |

Rune net RSS +53248 bytes; GPUI +7012352 bytes. GPUI RSS growth is an observation, not proof of leak; examples and runner CPU differ, no paired performance inference. Both complete the bounded native 30-minute stability check. R18 is separate matched offscreen fixed-work evidence. No physical GPU, Wayland, energy/thermal, or exact GPUI text-state claim.

## Q13 reanalysis of existing R3 evidence (no duplicate compile)
Both Clippy commands completed in R3. Read original source-indicators.json, metadata.log and clippy.log from [Rune](../runs/50508093002-1/verify-rune-audit-ubuntu-24.04) and [GPUI](../runs/50508093002-1/verify-gpui-audit-ubuntu-24.04). Prefix-selected crates only, all Rust src files including inline tests/generated code/comments; lexical not semantic counts. Metadata graph uses unique package-name pairs, excludes dev dependencies, includes optional, target-conditioned and build dependencies, outside scope includes local workspace packages, not necessarily third party. No transitive resolved feature graph.

| metric | Rune | GPUI |
|---|---:|---:|
| selected crates | 93 | 13 |
| Rust src files | 9855 | 210 |
| physical lines | 4298749 | 162320 |
| files over 1500 physical lines | 4 | 34 |
| unsafe lexical tokens | 19784 | 1054 |
| SAFETY comment tokens | 13552 | 118 |
| unsafe tokens per 1000 lines | 4.60 | 6.49 |
| unwrap tokens | 30445 | 636 |
| expect tokens | 20731 | 378 |
| todo/unimplemented tokens | 8 | 26 |
| test attribute tokens | 27618 | 732 |
| internal non-dev dependency edges | 375 | 28 |
| outside-scope non-dev edges | 145 | 254 |
| unique outside-scope dependency names | 22 | 139 |
| warning headers (excluding cargo generated-warning summaries) | 353 | 0 |

Largest file in the archive: Rune crates/rune/src/runtime.rs (4539 lines), GPUI crates/gpui/src/window.rs (10984 lines). Largest scoped crates: Rune rune 1083411 lines, rune-kit-core 316465, rune-host 270720, rune-runtime 232379; GPUI gpui 95361, gpui_linux 17534, gpui_windows 13183, gpui_macos 10296. Rune 240 warning headers are private item shadows public glob re-export. Clippy profiles are not equivalent: Rune full-runtime,text-full,retained-paint; GPUI test-support; GPUI platform paths not fully covered by this lint. Neither counts nor densities constitute a code-quality ranking; Rune scope includes extensive first-party support libraries; GPUI scope excludes many Zed helper crates. Line counts are R3 archived lexical data, not independently re-counted or a measurement of production-only source. No claim on safety documentation coverage, cyclomatic complexity, API churn or maintenance history. Q13 partial.

## R37 next independent Q10 experiment
[Lab commit 580960e](https://github.com/tims-SP/github-actions-lab/commit/580960ef43f2a6eac361a3aea29159a1bb453116), [CI 50707654570](https://github.com/tims-SP/github-actions-lab/actions/runs/50707654570) in progress. Reuse verified Linux native setup. Both fixtures use public window APIs (Rune run_windows/WindowSpec, GPUI open_window) and two independent state objects in one process; same four alternating mouse clicks, center color oracle for active and inactive windows, exact event log order. Each fixture is an untracked example file injected into the pinned checkout for build only; git diff check ensures no tracked upstream modifications. Result/log/screenshots/fixture/lock archived by persist job even on failures. No runtime result yet; new fixture API compile, window geometry, color conversion and X11 focus assumptions are unverified. Independent runner, no performance ranking. Same-process state isolation is not cross-app security or full Cavetto Surface lifecycle.

## Remaining scope (not a new task list)
Q01 native desktop / simulator input evidence plus Web partial Rune and unsupported GPUI Android at pin; physical mobile and native Wayland not verified.
Q02 native launch/idle observations on distinct examples, not matched load or six-platform startup.
Q03/Q04 desktop eager/cached/instant CPU evidence; production/native/mobile parity remains.
Q05 spring CPU only, Hero/Presence/gesture/presentation gaps.
Q06 common effects and primitive software-render results; advanced effects still open.
Q07 text-layout and browser input evidence, equivalent raster/fallback/caret not established.
Q08 fixed-row virtual lists; variable heights, waterfall and real scrolling gaps.
Q09 offscreen software GPU; external texture sharing/video/physical GPU not established.
Q10 offscreen independent targets; native two-window fixture R37 pending; cross-app Surface composition open.
Q11 R18 fixed-work and R36 bounded native soak passed in their scopes; physical energy, thermal and broad leak-free claim not established.
Q12 actual Cavetto Scene/headless bridge partial; selector limitation and production JS runtime/Surface/host remain.
Q13 normalized lexical/manifest and lint reanalysis above; architecture evaluation remains partial. No global pass rate or migration approval.

No upstream engine or Cavetto repository changes. No duplicate active workflow launched.
