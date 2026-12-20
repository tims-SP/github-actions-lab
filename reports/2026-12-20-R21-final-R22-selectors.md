# R21 final / R22 selector diagnostic — 2026-12-20

## Verified R21
- Lab SHA `6607cc5ac4d97a55b094ec7b3aa8fbf0155dd423`, run [50607385077](https://github.com/tims-SP/github-actions-lab/actions/runs/50607385077), both paired and persistence jobs succeeded.
- [Raw JSON](../runs/50607385077-1/cavetto-rune-bridge-linux/bridge-result.json), [actual output](../runs/50607385077-1/cavetto-rune-bridge-linux/bridge-run.log), [feature/pin manifest](../runs/50607385077-1/cavetto-rune-bridge-linux/bridge-scope.json).
- Four core groups pass, including high ID mapping, actual coordinate hit/miss, layout events, immediate patch, rollback, isolation. Named helpers still fail: both node_rect calls return None, try_click_node returns NotFound { key: "embed:2" }; named_helpers_pass=false.
- Compared with R20, enabling the public headless feature alone does not resolve the failure. No assertion was weakened. CI success is not named-helper success.
- Pinned upstream [headless.rs](https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune-embed/src/headless.rs) forwards the generated key to Runtime::presented and Runtime::try_click. [view.rs](https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune-embed/src/view.rs) sets the generated element key. The [public Runtime element API](https://github.com/anomalyco/rune/blob/295c17c77be13f6477935de0b390af7b1debc760/crates/rune-runtime/src/runtime/api/elements.rs) provides elements(), presented(), try_click().

## R22
Lab commit `7ce9c8463763c006e7ee29ab25cd06fdfbc65e9f` adds actual mounted key/path/geometry inventory, queries bare keys and paths, and tries the full path of the unique presented fixture geometry. The emitted Press must exactly match the original expected ID and public key to count as diagnostic success. Original coordinate and named helper checks remain unchanged; feature set and pins remain identical to R21. No upstream or Cavetto mutation. New test result not yet verified at report creation; the existing workflow is configured for push of the changed fixture path. Driver's legacy R21 feature label remains unchanged intentionally; identify R22 by Lab commit and added JSON fields.

Q12 remains partial. Production ID reclamation, native window, physical GPU, SpiderMonkey and actual cross-app Surface integration are not verified. Q01–Q13 not fully accepted.
