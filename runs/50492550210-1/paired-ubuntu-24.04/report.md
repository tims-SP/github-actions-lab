# Paired headless grid benchmark
Pairs: 15/18 passed.
CPU-only; counts are draw-list correctness smoke checks, not pixel equality. GPUI forced redraw vs Rune invalidate/frame.
P99 with 11/21 samples is a coarse estimate; do not rank GPU or real mobile performance from these results.

| Nodes | Update | Pair | GPUI p50 ms | Rune p50 ms | Rune/GPUI |
|---:|---|---:|---:|---:|---:|
| 1000 | single | 0 | 3.643 | 0.317 | 0.087 |
| 1000 | single | 1 | 3.631 | 0.312 | 0.086 |
| 1000 | single | 2 | 3.639 | 0.321 | 0.088 |
| 1000 | all | 0 | 3.636 | 6.502 | 1.788 |
| 1000 | all | 1 | 3.633 | 6.496 | 1.788 |
| 1000 | all | 2 | 3.627 | 6.485 | 1.788 |
| 10000 | single | 0 | 43.343 | 2.762 | 0.064 |
| 10000 | single | 1 | 43.661 | 2.772 | 0.063 |
| 10000 | single | 2 | 43.421 | 2.782 | 0.064 |
| 10000 | all | 0 | 44.007 | 191.605 | 4.354 |
| 10000 | all | 1 | 43.434 | 189.894 | 4.372 |
| 10000 | all | 2 | 44.225 | 189.383 | 4.282 |
| 100000 | single | 0 | 1145.254 | 35.040 | 0.031 |
| 100000 | single | 1 | 1156.494 | 34.416 | 0.030 |
| 100000 | single | 2 | 1158.889 | 34.865 | 0.030 |
| 100000 | all | 0 | failed | failed pair | — |
| 100000 | all | 1 | failed | failed pair | — |
| 100000 | all | 2 | failed | failed pair | — |
