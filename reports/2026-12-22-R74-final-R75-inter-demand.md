# 2026-12-22 — R74 final / R75 demand-triggered Inter

## Verified evidence

- R74 Lab SHA 9c1bbd33acf7c0c959c114fdb45c5afdc4985991; upstream 7ee62db4ecedbcb62578929f35c9ead219e7549e.
- [CI 51081820134](https://github.com/tims-SP/github-actions-lab/actions/runs/51081820134): browser failure, persist success, 8m56s. [Raw evidence](../runs/51081820134-1/web-diagnostic-r74-rune).
- DPR 1 (390×760) momentum passed all original R74 assertions: idle submits 3→3, rAF 11→11, post-release submits 13→14, changed rendered screenshot, no uncaptured GPU errors. CDP touch command duration sum 2.050 s (not wall gesture duration; excludes inter-event waits). R73 high-DPR failure remains recorded, and R74 does not establish physical GPU performance or isolate every timing variable.
- DPR 1 upstream GPU page-clock helper passed all unchanged helper assertions. CPU page-clock proof was already recorded in R73.
- All three font modes (DPR 1 normal, DPR 1 image proof, DPR 3 normal) timed out waiting for three font resources. Each had zero Inter HTTP requests. Font files were present; the only recorded HTTP 404 was favicon.ico. R74 overall 2/5 passed. It is not an overall Web pass.

## Font hypothesis and targeted test

The pinned [upstream inter_demand.rs](https://github.com/anomalyco/rune/blob/7ee62db4ecedbcb62578929f35c9ead219e7549e/crates/rune-text-fonts/src/fonts/full_faces/inter_demand.rs) implements demand-triggered full Inter fetching when visible cut-face text needs codepoints outside its first subset, or explicitly named Inter falls through to another face. The R74 fixtures did not establish such demand. Upstream smoke still waits for all faces after image proof. This is a likely test expectation/fixture mismatch, not yet a proven explanation of all font behavior.

R75 main commit 9fae5efca77187230ae9054efdf64e96dd18dc90 introduces a Lab-only browser driver and workflow. Two fresh DPR 1 browser runs use the unchanged upstream chat demo: assert no eager fetch after ASCII first frame and ASCII edit; enter Vietnamese text outside the boot subset through the real editor, send it, verify clipboard/model round-trip and changed rendered screenshot; require all three distinct Inter font HTTP requests, 200 status, after demand. Archive raw screenshots, requests, failure and timings. The R74 failures are retained. HTTP success does not by itself prove font registration or glyph correctness.

Q01/Q05: constrained software-GPU momentum and virtual page-clock evidence added. Q07: automatic font fetch still unverified. No GPUI paired result, original-pin retest, physical GPU/real touch/power result, or full six-platform acceptance is implied. No modifications to upstream or Cavetto. Other Q01–Q13 gates remain as recorded in preceding reports; do not treat this report as full closure.

R75 execution status: workflow added via main ref update, not yet verified at report creation. No manual duplicate dispatch.
