# R91 outcome and R92 fixture correction (2026-12-23)

## R91 actual evidence
- Lab commit: 23d23017b22f96b4f12e197713483cdf61a9a595.
- [Workflow run 51320331930](https://github.com/tims-SP/github-actions-lab/actions/runs/51320331930): paired job failed, persistence job succeeded.
- [Persisted evidence](https://github.com/tims-SP/github-actions-lab/tree/bench/rune-gpui-results/runs/51320331930-1/rune-gpui-masonry-r90-linux).
- Rune: 7/7 stages, 246144 checked pixels, max channel error 0, no bad pixels, as recorded by the existing independent Python oracle. Raw RGBA not independently decoded again during this audit.
- GPUI: release executable built and invoked; exit 101 before a successful paired result. [Runtime log](https://github.com/tims-SP/github-actions-lab/blob/bench/rune-gpui-results/runs/51320331930-1/rune-gpui-masonry-r90-linux/gpui/run.log): `cannot update masonry_fixture::Gallery while it is already being updated`.
- 818 workflow log lines inspected; the stored runtime log contains the specific panic, not the workflow's generic subprocess error.

## Root-cause evidence and minimal correction
The fixture used typed `WindowHandle<Gallery>::update` for both mutation and draw. At the pinned GPUI commit, [WindowHandle::update](https://github.com/zed-industries/zed/blob/610ea4b8de1c6e887f03563f067278002f41256e/crates/gpui/src/window.rs#L7899-L7913) invokes `view.update`, retaining a mutable root-entity update during rendering. [HeadlessAppContext::update_window](https://github.com/zed-industries/zed/blob/610ea4b8de1c6e887f03563f067278002f41256e/crates/gpui/src/app/headless_app_context.rs#L163-L180) accepts an AnyWindowHandle and invokes the application-level window update instead. Preserve the typed state mutation, then draw in a separate untyped window update. Add RUST_BACKTRACE=1 to aid future diagnosis. This is a fixture correction, not evidence of an engine defect or a validated fix yet.

## R92
- [Lab commit ab98cbd499e3178dc10ba3a4ffda0ab726bcac3d](https://github.com/tims-SP/github-actions-lab/commit/ab98cbd499e3178dc10ba3a4ffda0ab726bcac3d).
- [Workflow run 51331701772](https://github.com/tims-SP/github-actions-lab/actions/runs/51331701772) observed queued. All five active workflow statuses checked twice before launch, zero active runs.
- Same fixed engine revisions, seven offsets, application-managed layout, 10,000 predecoded images and independent pixel oracle. No third-party engine or Cavetto modification.
- Q08 is still partial: no successful GPUI pixel result or paired performance result. Software Vulkan is not physical GPU evidence; application-managed virtualization is not native masonry virtualization; image decoding is excluded. Do not count a successful compile as runtime acceptance.
