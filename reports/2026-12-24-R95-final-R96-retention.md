# R95 final — native window reopen lifecycle and retention (2026-12-24 Asia/Shanghai)

Main R95: 9a7cefc63c1596576a8cd6b2a79c87c1307de0ac. Results archive: 72e91d96919138e5f28839ff8f38be39fa641cf6. [Run 51381767930](https://github.com/tims-SP/github-actions-lab/actions/runs/51381767930): Rune, GPUI and persist jobs completed successfully. Both archived result.json files were parsed again; all 45 recorded center-patch RGB observations per engine matched exactly, six cycles per engine and final closure passed. Each cycle preserved B's X11 ID, reopened A with a fresh ID/state, and checked the cumulative expected event sequence. This is bounded native X11 functionality evidence (Q10), not physical display/input or a general cross-app permission test.

- [Rune result](../runs/51381767930-1/window-reopen-r95-linux-rune/result.json)
- [GPUI result](../runs/51381767930-1/window-reopen-r95-linux-gpui/result.json)

| RSS MiB (bytes / 1048576) | Rune | GPUI |
|---|---:|---:|
| Initial two windows | 194.66 | 127.96 |
| After reopen cycle 1 | 206.31 | 133.89 |
| After reopen cycle 6 | 313.02 | 138.11 |
| Final one window | 310.89 | 136.70 |
| Final minus initial | +116.24 | +8.74 |

Rune threads initial/final 20/15; GPUI 25/23. Rune observed reopened RSS grows in all six cycles; GPUI's increases are much smaller in these separate jobs. RSS includes allocator, driver and shared pages, and baseline/final window counts differ. These are not paired performance ratios or proof of a leak. Screenshots were not independently decoded again; archived RGB assertions and CI job logs were checked.

R96 next evidence: repository-wide active status checks (in_progress/queued/waiting/requested/pending) all zero before adding [R96 workflow commit](https://github.com/tims-SP/github-actions-lab/commit/773cfa7b3c4a4cea15f59c555bcc71ada67979b2). Reuses R95 public API fixtures/pins, extends to 24 cycles, PSS/USS/RSS/thread/fd observations and 5s checkpoints plus 30s final idle; retains functional assertions. This directly tests whether the observed resource growth persists or stabilizes, not a leak verdict or physical GPU test. R96 runtime and dispatch not yet confirmed at report preparation. No third-party or Cavetto edits. Q10/Q11 resource reclamation remains open; all Q01–Q13 gates not certified complete.
