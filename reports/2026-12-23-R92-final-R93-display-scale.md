# R92 final / R93 display scale correction — 2026-12-23

- R92 run: https://github.com/tims-SP/github-actions-lab/actions/runs/51331701772
- Lab SHA: ab98cbd499e3178dc10ba3a4ffda0ab726bcac3d
- Persisted result: 5ee600493a5f474d6dd0ef0d280c487fa03e30a3; runs/51331701772-1/rune-gpui-masonry-r90-linux/
- Paired job failed; persistence job succeeded. Reviewed 823 lines of paired job log, summary.json and GPUI run.log. Rune: seven stages pass, 246144 checked pixels, max error 0, zero bad pixels. GPUI compiled and reached screenshot assertion; prior duplicate entity update panic did not recur. First screenshot dimensions (512,480) differ from expected (256,240). No GPUI raw image was written, so no paired result.
- The fixed upstream GPUI revision 610ea4b8de1c6e887f03563f067278002f41256e exposes HeadlessAppContext::simulate_window_scale_factor_change in crates/gpui/src/app/headless_app_context.rs. R93 uses this public interface with scale 1.0 before the first draw, keeping viewport, pixel oracle, workload and upstream versions unchanged. No image resizing, no relaxed assertion.
- Driver commit 489026fb40504ef3963b6ca343eb344c8d07023c; workflow trigger commit 9b67dc7c8a68931e68718b931bdce37f8cd86e59. Push-event run not yet returned by commit workflow query at first check; execution unverified.
- Q08 remains partial. Application-level virtual masonry, software Vulkan, predecoded images. No physical GPU, native virtualization, image decode or paired performance claim. Raw RGBA has not been independently decoded in this review.
