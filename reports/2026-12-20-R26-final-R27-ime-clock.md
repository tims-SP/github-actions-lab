# R26 final / R27 browser diagnostics — 2026-12-20

## Provenance

- Lab R26: 903223fed778d3cf2db9c1b1c59ebe24b79d81b3; [run 50637220326](https://github.com/tims-SP/github-actions-lab/actions/runs/50637220326). Both browser jobs failed; persist succeeded.
- [Raw R26 evidence](../runs/50637220326-1/), results archive commit 91ef9e5cf9eab83049f08bac7844ac558653231c.
- Rune 295c17c77be13f6477935de0b390af7b1debc760; GPUI 610ea4b8de1c6e887f03563f067278002f41256e. Linux Chromium/SwiftShader, different upstream workloads, no paired performance or physical device claim.

## Results

GPUI: explicit Trunk config fixed wrong-example issue; built-index.html has gallery module and input route. Original official test reached line 165: copy expected three spider-web emoji but produced replacement character followed by two spider-web emoji. The earlier font fallback helper, bundled glyph no-Canvas assertion, repeated grinning emoji single raster, model copy, caret no-reraster, and spider-web single raster assertions precede this failure and therefore passed. Diagnostic copy reproduced failure and records one measureText/fillText for grinning emoji and textarea value of three emoji. Mixed graphemes, deletion, remaining assertions not reached. Do not call the replacement-character defect a proven engine root cause; example and test action ordering also remain hypotheses.

Rune: original full test passed WebGPU submit, DPR dimensions, idle submits/RAFs, nonuniform screenshot, then failed touch release momentum. Input-only run printed inputRegressions:passed (12 named checks: stable editor focus, recomposition range, beforeinput Enter, multiline vs single-line, password sink and deletion, Tab to canvas, Escape shortcuts, outside dismiss, coalesced pointer frames, visibility, app title, nonfatal window requests). It then timed out at pinned web-smoke.mjs line 339, waiting for exactly three Inter resource timing entries. JPEG/PNG dimension and cursor assertions on lines 321–337 precede timeout and passed; all three TTF files are present in web-files.txt, which is not proof they were loaded. Page clock was not reached. A Failed to fetch error was logged; relationship to font wait unconfirmed.

## R27

Lab workflow commit 037da98b7015b812a246ddf618b8c79ddfe024cb, [run 50643680322](https://github.com/tims-SP/github-actions-lab/actions/runs/50643680322), queued when inspected. Keeps original tests and failures. Rune Lab copy logs response/resource timing, separate image/cursor milestone, release/timeout submit and RAF state, and independently invokes existing clock helper. GPUI Lab copy logs selection and text before/after insertion, polls deferred mirror select-all and waits 50ms after insertion. The GPUI variant changes timing at two points, so even a pass is not a single-factor causal proof. Diagnostic instrumentation can affect timing; original test remains authoritative. No upstream engine or Cavetto modifications. R27 not yet validated. Q01/Q07/Q09 partial evidence only; Q01–Q13 not complete.
