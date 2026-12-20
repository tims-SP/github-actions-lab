# 2026-12-20 R24 failures / R25 browser diagnostic

## Verified R24
[CI 50624950878](https://github.com/tims-SP/github-actions-lab/actions/runs/50624950878), both browser jobs failed; persistence succeeded. Lab main fc98f8664d7c37fb6d4f811f9b77bd98524712f6; archive commit 0c61ada92d8510b962a935d9fe3666ad62144083. [Raw evidence](../runs/50624950878-1/).

- Rune job 156210723530: toolchain installed, but Lab's inline Python lock parser has an extra closing parenthesis, SyntaxError: unmatched ')'. No Rune WASM build or browser test executed. This is a Lab driver failure, not an upstream engine failure.
- GPUI job 156210723308: Trunk release build succeeded; Chromium requested /input, input_bg.wasm and font-fallback-test_bg.wasm, and the unchanged official test reached its repeated emoji assertion. Actual Canvas fillText count for 😀 was 0, expected 1. Earlier textarea and fallback-test initialization assertions completed without throwing; no complete rendering/input proof, screenshot, clipboard roundtrip or later grapheme assertions because execution stopped at this failure. [Assertion log](../runs/50624950878-1/web-proof-gpui/canvas-fallback.log), [server log](../runs/50624950878-1/web-proof-gpui/server.log), [build log](../runs/50624950878-1/web-proof-gpui/web-build.log). The cause of zero raster count is not established (focus, scheduling, cache or platform behavior are hypotheses, not findings).
- Both failed jobs uploaded evidence. Job logs checked directly in addition to persisted files.

## R25 correction and diagnostic
Lab main 3ed7a3ddde6c2bd6eddbcd0994c2e92c27cf72f6; [CI 50630989888](https://github.com/tims-SP/github-actions-lab/actions/runs/50630989888), in progress at inspection. No duplicate running workflow for the R24 head at dispatch; workflow triggered by the new commit.

- Correct Rune Python expression to match the pinned upstream build script. Preserve build, smoke and existing log gates.
- GPUI: run the unchanged upstream test first. If it fails, run a separate Lab-generated diagnostic copy with explicit textarea focus, longer 2000 ms waits (original 200 ms), pre-assertion active element, canvas calls and screenshot. Diagnostic source and exit code are archived separately. Original assertions and original exit status are preserved; diagnostic success cannot silently override official test failure. Two diagnostic factors are changed together, so a positive outcome would not isolate one factor.
- No changes to third-party engine or Cavetto. Software GPU, different upstream workloads, no paired performance claim. Q01/Q07 still open; no new full acceptance gate from R24. Other remaining gates are listed in [R23/R24 report](2026-12-20-R23-final-R24-web.md).
