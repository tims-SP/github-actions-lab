# R62 final / R63 Windows screenshot dimension assertion fix
Date: 2026-12-22. Q01/Q10 remain open.
- R62: https://github.com/tims-SP/github-actions-lab/actions/runs/50953832670 (18m32s, native failed, persist passed; both release builds succeeded).
- Raw evidence: [paired.json](../runs/50953832670-1/window-lifecycle-windows/paired.json), native job 157299552499.
- Both engines created two foreground clients, each captured at 480x440 with exact red A and blue B centers at ready and baseline. Rune readiness observed 594 ms; GPUI 688 ms (not a benchmark).
- Both aborted at baseline A geometry assertion, before any input or closure. In-memory Pillow Image.size is tuple (480,440) but the driver compared it to list [480,440]. JSON serialization masks the type mismatch. Both native event logs empty; no inference about input/lifecycle behavior.
- R63 commit 7b6a74e3b6d191cf60d8814018e08960adb05b3b: change assertion to tuple(row["capture_size"])==(480,440); exact geometry, pixel, event, input and WM_CLOSE requirements unchanged. Local Pillow reproduction confirmed old comparison false, corrected comparison true for tuple/list exact size, false for wrong size. Full Windows validation pending.
- R63 automatic push run: https://github.com/tims-SP/github-actions-lab/actions/runs/50962899700 (confirmed in progress). No manual duplicate dispatch. Prior main HEAD push/dispatch/schedule run checks found only completed R62; global active list unavailable, so not claiming repo-wide absence of concurrent runs.
- No third-party engine or Cavetto changes. No new performance conclusions. Physical hardware and remaining Q01–Q13 evidence gaps remain open.
