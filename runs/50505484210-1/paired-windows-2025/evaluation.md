# External UI framework evaluation / 外部 UI 框架评估
Pins: Rune 295c17c77be13f6477935de0b390af7b1debc760; GPUI (Zed) 610ea4b8de1c6e887f03563f067278002f41256e. No upstream modification. R1 evidence: https://github.com/tims-SP/github-actions-lab/tree/bench/rune-gpui-results/runs/50492550210-1

## Reusable rubric
Proposed weights, not approved Cavetto policy: functionality 20, performance/resources 20, architecture 15, platform maturity 15, source quality 10, roadmap alignment 10, integration/maintenance 10. Score 0-5 only with evidence; unknown is null, never zero or pass. Report evidence coverage separately; no final aggregate while hard gates are unknown. Distinguish source claim, compile, headless execution, simulator, real device, production. Hard gates: public API only/no new upstream patches, preserve Cavetto contracts/permissions/isolation, correct output before performance, actual six-platform evidence.

## Pinned-source observations
| Dimension | Rune | GPUI |
|---|---|---|
| Goal | Unified six-platform native behavior, app-owned visual tokens, 120Hz target, retained motion, headless agent verification | Hybrid immediate/retained general Rust UI, actively developed alongside Zed editor, desktop production emphasis |
| State/UI | Plain Rust state + keyed El + Live + explicit state machines | Entity + Context, declarative Render and imperative Element, cached views |
| Rendering | First-party rune-gpu/window; core, paint, present, text, motion, host split | Scene/Window/Element, platform-specific renderer and text; test-support and bench-support |
| Embedding | Public rune-embed HeadlessEmbed, patch, event, layout queries; mobile embedding not verified | Public test window and cached Entity, Cavetto adapter already exists |
| Code quality process | File-size hard cap 1500 non-test lines, generated API index, lint and reference-renderer policies | Typed entity ownership, arena lifecycle, tests and benchmark support |
| Quality observations | R1 builds produced hundreds of warnings, including private glob shadowing and invalid path-on-use attribute; not a normalized quality score | R1 fixture unused import warning is Lab code, not upstream defect; normalized lint audit pending |
| Governance | Pre-release dev SHA pins; README explicitly rejects external PRs | Pre-1.0 breaking changes, external integration docs; upstream collaboration comparison needs evidence |
| Risk | Wide self-owned GPU/window/compiler surface; PLAN GPU description lags AGENTS.md | Current Cavetto baseline requires controlled patches for Android/compositing etc. |
| Performance | R1 local update fast, full update 100k times out | R1 forced redraw slower for local update, full update completes |

## Evidence sources
- https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/README.md
- https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/AGENTS.md
- https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/PLAN.md
- https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune-embed/src/headless.rs
- https://github.com/zed-industries/zed/blob/610ea4b8de1c6e887f03563f067278002f41256e/crates/gpui/README.md
- https://github.com/zed-industries/zed/blob/610ea4b8de1c6e887f03563f067278002f41256e/crates/gpui/src/view.rs
- https://github.com/zed-industries/zed/blob/610ea4b8de1c6e887f03563f067278002f41256e/crates/gpui/src/window.rs
- https://github.com/tims-SP/Cavetto/blob/main/docs/specs/gpui-backend.md

## Pending verification
Actual GPU and pixel parity, cached GPUI entity vs Rune patch path, six-platform native host, animation, effects, text, virtualization, media, multi-surface, long-running stability and power, Cavetto integration. Source audit must quantify unsafe boundaries, dependency graph, normalized clippy diagnostics, tests, file complexity, CI outcomes and API churn without equating raw counts with quality. No aggregate score or migration approval yet.
