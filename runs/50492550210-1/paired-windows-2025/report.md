# Paired headless grid benchmark
Pairs: 15/18 passed.
CPU-only; counts are draw-list correctness smoke checks, not pixel equality. GPUI forced redraw vs Rune invalidate/frame.
P99 with 11/21 samples is a coarse estimate; do not rank GPU or real mobile performance from these results.

| Nodes | Update | Pair | GPUI p50 ms | Rune p50 ms | Rune/GPUI |
|---:|---|---:|---:|---:|---:|
| 1000 | single | 0 | 3.882 | 0.312 | 0.080 |
| 1000 | single | 1 | 3.941 | 0.313 | 0.079 |
| 1000 | single | 2 | 3.952 | 0.313 | 0.079 |
| 1000 | all | 0 | 3.905 | 5.967 | 1.528 |
| 1000 | all | 1 | 3.954 | 5.966 | 1.509 |
| 1000 | all | 2 | 3.961 | 5.947 | 1.501 |
| 10000 | single | 0 | 69.945 | 2.494 | 0.036 |
| 10000 | single | 1 | 69.273 | 2.494 | 0.036 |
| 10000 | single | 2 | 68.779 | 2.511 | 0.037 |
| 10000 | all | 0 | 68.919 | 187.002 | 2.713 |
| 10000 | all | 1 | 70.927 | 187.993 | 2.650 |
| 10000 | all | 2 | 68.651 | 191.546 | 2.790 |
| 100000 | single | 0 | 1056.305 | 35.358 | 0.033 |
| 100000 | single | 1 | 1052.886 | 36.167 | 0.034 |
| 100000 | single | 2 | 1077.917 | 35.717 | 0.033 |
| 100000 | all | 0 | failed | failed pair | — |
| 100000 | all | 1 | failed | failed pair | — |
| 100000 | all | 2 | failed | failed pair | — |
