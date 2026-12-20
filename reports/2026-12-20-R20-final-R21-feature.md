# R20 final / R21 feature isolation — 2026-12-20

## R20 observed results
- Lab SHA: dd7f3cc6de09ae94a5e283c582027ca2611da6d3; run [50601710084](https://github.com/tims-SP/github-actions-lab/actions/runs/50601710084), paired and persistence jobs succeeded.
- [Raw JSON](../runs/50601710084-1/cavetto-rune-bridge-linux/bridge-result.json) and [run log](../runs/50601710084-1/cavetto-rune-bridge-linux/bridge-run.log) reviewed.
- Four assertion groups pass. Root 4294967298 and button 8589934594 share low 32 bits but round-trip through distinct local IDs 1 and 2. Actual coordinate hit/miss, dispatch target/bubble, generation and revision rejection, immediate patch, atomic Scene rollback and independent hosts pass.
- Both node_rect calls still return None; try_click_node returns NotFound for embed:2. LayoutRect events match draw-list geometry. Do not mark named helpers as passing or imply a production backend.
- Mapping never reuses IDs during the fixture; no lifecycle reclamation, native window, JS engine, physical GPU or GPUI paired integration tested.

## R21 next discriminating experiment
Pinned Rune source [headless.rs](https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune-embed/src/headless.rs) delegates both failing helpers to Runtime key queries. [view.rs](https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune-embed/src/view.rs) uses id.element_key(), not the caller-facing TreeSpec key. Upstream [Cargo.toml](https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune/Cargo.toml) documents the optional headless feature; upstream embed tests enable Rune default features, while our lean fixture did not. This is a feature-configuration hypothesis, not a proven root cause.
- Change only the explicit headless feature, retain identical Rust fixture and pins; record feature variant and named-helper status separately in persisted JSON. No upstream edits.
- Lab commit 6607cc5ac4d97a55b094ec7b3aa8fbf0155dd423; [R21 run 50607385077](https://github.com/tims-SP/github-actions-lab/actions/runs/50607385077) queued at inspection. If still failing, inspect feature gates/element keys and consider devtools feature or an independent minimal fixture. No result yet.
- Q12 partial; Q01–Q13 not fully accepted. No aggregate score. No duplicate CI dispatch.
