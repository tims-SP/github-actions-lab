# Paired headless grid benchmark
Pairs: 15/18 passed.
CPU-only; counts are draw-list correctness smoke checks, not pixel equality. GPUI forced redraw vs Rune invalidate/frame.
P99 with 11/21 samples is a coarse estimate; do not rank GPU or real mobile performance from these results.

| Nodes | Update | Pair | GPUI p50 ms | Rune p50 ms | Rune/GPUI |
|---:|---|---:|---:|---:|---:|
| 1000 | single | 0 | 2.741 | 0.238 | 0.087 |
| 1000 | single | 1 | 2.696 | 0.231 | 0.086 |
| 1000 | single | 2 | 3.516 | 0.712 | 0.202 |
| 1000 | all | 0 | 2.700 | 6.076 | 2.251 |
| 1000 | all | 1 | 2.841 | 6.247 | 2.199 |
| 1000 | all | 2 | 2.777 | 6.250 | 2.251 |
| 10000 | single | 0 | 62.184 | 2.372 | 0.038 |
| 10000 | single | 1 | 52.157 | 2.132 | 0.041 |
| 10000 | single | 2 | 40.710 | 2.160 | 0.053 |
| 10000 | all | 0 | 45.205 | 187.583 | 4.150 |
| 10000 | all | 1 | 54.835 | 186.104 | 3.394 |
| 10000 | all | 2 | 45.297 | 179.148 | 3.955 |
| 100000 | single | 0 | 625.840 | 22.182 | 0.035 |
| 100000 | single | 1 | 759.260 | 18.908 | 0.025 |
| 100000 | single | 2 | 757.751 | 21.483 | 0.028 |
| 100000 | all | 0 | failed | failed pair | — |
| 100000 | all | 1 | failed | failed pair | — |
| 100000 | all | 2 | failed | failed pair | — |
