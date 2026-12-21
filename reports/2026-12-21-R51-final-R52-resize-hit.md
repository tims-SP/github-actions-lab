# R51 native window lifecycle / R52 resize hit test

## R51 verified evidence

- Run [50833692442](https://github.com/tims-SP/github-actions-lab/actions/runs/50833692442), Lab SHA `63e1cc22e3300b063cc3f6023ba07c9d0450d75b`, 2026-12-21 15:25:38–15:33:57 UTC. Both native jobs and persistence succeeded. Raw archive commit `b091b23f5cb14c044261d1deb1a68694b339ff34`.
- [Rune result](../runs/50833692442-1/window-lifecycle-linux-rune/result.json), [GPUI result](../runs/50833692442-1/window-lifecycle-linux-gpui/result.json). Both have status pass; 8 observation stages per engine, 13 center-patch observations per engine (26 total), all exact expected RGB. Both report WM_DELETE_WINDOW advertised and A no longer visible after request. B retained blue state and then toggled yellow/blue with two subsequent clicks. Six input events per engine exactly matched expected ordering; no unintended toggle.
- [Rune native log](../runs/50833692442-1/window-lifecycle-linux-rune/native.log) explicitly reports "the window stays on the CPU renderer for now (try 1 of 3): no GPU gave a device". Do not infer that Rune used Vulkan or physical GPU for this functional proof. GPUI native log contains the six expected input events.
- Scope: Linux Xvfb, two windows in the same process, center patch color checks rather than full-frame independent oracle. Window disappearance and surviving input do not demonstrate destruction of all GPU resources, process-level security, cross-app Surface composition, or platform parity. No performance comparison: separate CI matrix jobs and renderer paths are not established equivalent.
- Q10 gains native normal-close/surviving-input evidence; remains partial. Q01/Q03/Q04/Q10 gain only the evidence appropriate to the tested scope, not blanket completion.

## R52

- [Lab commit 026b7a2](https://github.com/tims-SP/github-actions-lab/commit/026b7a238fc132ed79c4e008dbc8597dce6153ea); [run 50845711317](https://github.com/tims-SP/github-actions-lab/actions/runs/50845711317) observed in progress, not a pass.
- Reuses R51 fixture and pinned public APIs. Resize A 320x240 -> 460x340 and B 320x240 -> 600x400. Assert exact X11 geometry and actual screenshot dimensions, other-window geometry/state unchanged, old center becomes background and a click there yields no state event; new center toggles twice with exact event sequence, then retain original WM close and surviving input assertions. Preserve screenshots, logs and JSON with partial failures.
- Chosen to exercise native geometry invalidation and hit testing after resize, rather than repeating static window proof. No third-party engine or Cavetto change. R52 is not yet verified.
- Remaining coverage: refer to [R50 global index](2026-12-21-R50-final-R51-window-lifecycle.md); Q01–Q13 not complete. Physical GPU, media interoperability, real devices and measured power remain unverified.
