# 2026-12-20 — R19 Cavetto contract probe (source audit, test pending)
Cavetto read-only pin: d3570cc095b9d5b8c6c1c8ae689e320605c059a9. Rune pin: 295c17c77be13f6477935de0b390af7b1debc760. Lab: 8d22376705927fbb0a6f8ea7abc87e15c6334b7e. R19 run: https://github.com/tims-SP/github-actions-lab/actions/runs/50585910903. At verification the run was queued; no functional pass or performance result claimed. R18 https://github.com/tims-SP/github-actions-lab/actions/runs/50580699002 remains in progress; not restarted.

## Actual pinned API audit (Q12 partial)
- Cavetto Scene::apply_batch/apply_mutations stages an immutable candidate revision; same_snapshot uses Arc identity, not just revision numbers. A backend must not independently become the business-state authority.
- Cavetto node IDs are u64, Rune NodeId is u32. Silent casts are unsafe; a production mapping must account for the full Cavetto ID range and app/surface scope. The fixture deliberately rejects IDs outside u32 and tests two separate hosts with identical numeric IDs; it does not solve production mapping.
- Rune HeadlessEmbed provides replace_tree, apply_ops, runtime_mut (explicit Tx::instant verified in R16/R17), click_node, pointer input, node_rect and drain_events. It is synchronous GPU-free; it is not itself a native window or PNG capture backend.
- Cavetto UiHostState::painted_input_scene rejects stale generation and (for named input) pending Scene changes. build_dispatch_chain produces actual HostEvent target and bubble records, including scene revision. Rune Press returns id and optional key; the bridge must preserve Cavetto's own generation/revision and routing semantics rather than rely on Rune event IDs alone.
- UiBackendHost requires identity, capture_frame_png, capture_render_png, gpu_renderer_name and run_window with UiEventSink. R19 does not implement that complete trait, JS runtime dispatch, Motion, native windows, real GPU, or full Surface authorization.

## Executable test added in Lab only
The fixture links actual Cavetto scene-mutation (and its transitive Motion/platform-core dependencies) plus pinned unmodified Rune. It creates two independent scenes, translates a narrow fragment/box subset, checks actual geometry/color primitives, clicks through Rune headless hit testing, checks the actual Cavetto dispatch chain and stale generation, applies a Scene update via explicit instant transaction, tests independence and malformed-batch rollback. An in-test callback represents application response, not SpiderMonkey. This is a functional bridge probe, not a GPUI paired benchmark or a production integration acceptance. Raw logs, lock, scope and result are configured to archive on the existing results branch.

Sources:
- https://github.com/tims-SP/Cavetto/blob/d3570cc095b9d5b8c6c1c8ae689e320605c059a9/crates/cavetto-scene-mutation/src/lib.rs
- https://github.com/tims-SP/Cavetto/blob/d3570cc095b9d5b8c6c1c8ae689e320605c059a9/crates/cavetto-scene-mutation/src/ui_backend.rs
- https://github.com/tims-SP/Cavetto/blob/d3570cc095b9d5b8c6c1c8ae689e320605c059a9/docs/specs/gpui-backend.md
- https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune-embed/src/types.rs
- https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune-embed/src/headless.rs

No upstream or Cavetto changes. Q12 remains partial; no overall acceptance claim.
