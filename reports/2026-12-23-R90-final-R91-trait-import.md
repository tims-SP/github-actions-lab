# R90 final / R91 correction — 2026-12-23

Scope: Q08, application-managed virtual masonry, 10,000 deterministic predecoded images, seven scroll offsets. Fixed upstream revisions and existing pixel oracle unchanged.

- [R90](https://github.com/tims-SP/github-actions-lab/actions/runs/51310200784): completed failure; paired job 158507102968 failed, persistence job 158514951102 succeeded.
- [Persisted raw data](../runs/51310200784-1/rune-gpui-masonry-r90-linux/): Rune passed seven stages (offsets 0, 37, 179, 1000, 20000, 179, 0), 246,144 oracle-selected pixels, maximum error 0, bad 0; seven RGBA files of 245,760 bytes each. Summary and file sizes checked against persistence, not independently re-decoded.
- GPUI did not execute. Persisted gpui/build.log shows exactly two E0599 errors at the two child calls in fixture src/main.rs: ParentElement trait not in scope. This is an experiment driver compilation error, not a GPUI rendering failure. No paired result or relative performance conclusion.
- [Correction](https://github.com/tims-SP/github-actions-lab/commit/23d23017b22f96b4f12e197713483cdf61a9a595): import gpui::ParentElement; rename workflow to R91 to trigger its existing push path; no fixture geometry, inputs, oracle or engine changes.
- Checked queued, in_progress, waiting, requested and pending counts twice before update; all zero. Main ref update verified. [R91](https://github.com/tims-SP/github-actions-lab/actions/runs/51320331930) observed in_progress on the correction SHA.
- Limits: software Vulkan, no physical GPU performance, native virtual-list implementation, decode or genuine pointer scrolling evidence. Q08 remains incomplete; no Cavetto or third-party engine changes.

Next: inspect R91 actual outputs, compare both oracle results, preserve failure if any; avoid reruns when active.
