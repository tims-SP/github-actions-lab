# R46 final / R47 clipped multi-layer source-over — 2026-12-21

R46 [CI 50780025210](https://github.com/tims-SP/github-actions-lab/actions/runs/50780025210), Lab dc3f01437a73a97c4a48562f7d61710589b5ccee, paired and persist jobs successful (7m36s). Both job logs read. [Raw evidence](../runs/50780025210-1/clip-pair-linux), durable archive commit 1e92c660029cc5cbe74d318f2b38eaff0333665b. AMD EPYC 7763, four logical CPUs, Linux lavapipe software Vulkan. Actual workload was 64/256/1024 cells with two quads per cell, i.e. 128/512/2048 primitives, not 128/512/2048 cells.

18/18 independent process pairs pass; all 36 final images independently checked (9,437,184 pixels total), zero oracle mismatch and maximum channel delta 0. All 18 paired final-frame SHA256 hashes identical. 756 timed frames across both engines; final image only was validated per process, not every intermediate frame. Both modes have alternating base colors; moving-mask mode also alternates integer clip offset. The final moving-mask image alone does not prove both positions were rendered correctly. Raw compressed RGBA, per-process timings, logs and environment retained.

| Cells | Mode | GPUI ms | Rune ms | GPUI lower elapsed % | Rune/GPUI ratio |
|---:|---|---:|---:|---:|---:|
|64|static-clip|1.228|2.916|57.9|2.375|
|64|moving-clip|1.245|2.929|57.5|2.353|
|256|static-clip|1.836|3.416|46.2|1.860|
|256|moving-clip|1.847|3.446|46.4|1.865|
|1024|static-clip|4.199|5.760|27.1|1.372|
|1024|moving-clip|4.141|5.899|29.8|1.425|

Median of three process medians, scene construction plus synchronous render/readback. GPUI lower elapsed time in all 18 pairs; no physical GPU/native display performance conclusion. Different Runner from R45, so do not compare cross-run absolute times as isolated effect costs. R14 previously passed a single 50% source-over layer; R45 rounded geometry and R46 rectangular masks do not establish arbitrary blend modes, rounded masks, blur or transforms.

R47 [CI 50790398143](https://github.com/tims-SP/github-actions-lab/actions/runs/50790398143), [Lab a51d242](https://github.com/tims-SP/github-actions-lab/commit/a51d242b0a49d97fdd884fe4f035d2db32f94fb5), observed in_progress. Adds two overlapping translucent source-over layers (green 50%, white 25%) clipped by independent integer masks over opaque red/blue base. One mask moves every frame; one mode alternates painter order every frame, one retains fixed order. 64/256/1024 cells, three quads per cell, 18 process pairs, 21 measured frames per process. All timed RGBA images retained and checked against independent per-frame sRGB byte oracle (4/255 tolerance), including background, base, single-layer and overlap regions; first mismatch and per-frame diagnostics persisted. Pair differences diagnostic, independent oracle is the functional gate. Uses same pinned public renderer APIs and build/persistence infrastructure; only four new Lab files. Extra frame buffering occurs outside measured sections but can affect memory/cache behavior, so do not interpret as pure presentation timing. New driver has not yet been compiled/run successfully as of report.

No upstream or Cavetto changes; no duplicate active run dispatched. This is a distinct multi-layer compositing and temporal correctness test, not a repeat of R14 single overlay. Q01–Q13 remain incomplete; physical GPU, mobile hardware, actual media resource sharing, production integration and power remain unverified. Node 20 deprecation warnings from existing workflow actions do not change R46 outcome.
