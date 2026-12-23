# R96 final — native window retention, R97 pacing isolation (2026-12-24 Asia/Shanghai)

[R96 run 51393901661](https://github.com/tims-SP/github-actions-lab/actions/runs/51393901661) native Rune, GPUI and persist succeeded. Main pin 773cfa7b3c4a4cea15f59c555bcc71ada67979b2; raw archive c22920050cd8cd667379777e285cf7e40a0c3c25. Reviewed 6,352 Rune, 2,182 GPUI and 477 persistence log lines (9,011 split lines including trailing newline). Independently parsed both archived results and checked exact RGB match for all 172 observations per engine; all 24 cycles per engine retained B's identity, had new A ID and expected cumulative four-event sequence. No screenshot file re-decode.

- [Rune result](../runs/51393901661-1/window-reopen-r96-linux-rune/result.json)
- [GPUI result](../runs/51393901661-1/window-reopen-r96-linux-gpui/result.json)

| Resource (MiB for memory) | Rune | GPUI |
|---|---:|---:|
| Baseline RSS (two windows) | 178.152 | 127.883 |
| Reopened RSS cycle 1 | 186.469 | 131.684 |
| Reopened RSS cycle 6 | 186.102 | 137.551 |
| Reopened RSS cycle 12 | 186.121 | 138.055 |
| Reopened RSS cycle 18 | 186.422 | 138.082 |
| Reopened RSS cycle 24 | 153.070 | 138.199 |
| Final closed +30s RSS (one window) | 151.688 | 136.727 |
| Final closed +30s PSS | 144.604 | 131.793 |
| Final closed +30s USS | 143.035 | 130.711 |
| Baseline / final threads | 20 / 15 | 25 / 23 |
| Baseline / final fds | 11 / 9 | 21 / 21 |

No repeat of R95's monotonically rising Rune RSS (+116.24 MiB baseline-to-final in R95). R96 Rune reopened RSS stayed near 186 MiB in sampled first 18 cycles, fell to 153 MiB in cycle 24; GPUI approached a plateau. R96 introduced extra idle checkpoints and PSS/USS collection; different runners and timing confound attribution. Neither a leak nor its absence is proven. Baseline and final window counts differ; no cross-engine strict performance ratio. Xvfb/software Vulkan, not physical GPU or OS-wide power. Q10 bounded native lifecycle pass; Q11 retention risk remains conditional.

## Next
Before launching, two repository-wide active checks (queued/in_progress/waiting/requested/pending) returned zero. [R97 commit](https://github.com/tims-SP/github-actions-lab/commit/640712c57ee3ca38fd240f93af139b9a65748984) adds a Lab-only workflow with four fresh Rune processes (ABBA order: no intermediate checkpoints / checkpoint / checkpoint / no intermediate checkpoints), 12 reopen cycles each, same Runner, pins, fixture and assertions. Each trial has its own Xvfb and logs/raw result; both conditions use the same resource sampler and final 30-second idle, differing by intermediate 5-second pauses. Records elapsed time. This tests pacing as one potential contributor, not the root cause or GPUI performance. [Run 51406381041](https://github.com/tims-SP/github-actions-lab/actions/runs/51406381041) confirmed queued; compile/run not yet verified. No upstream or Cavetto edits. Stop expanding this narrow case after bounded evidence unless result reveals a concrete actionable defect; Q01–Q13 remain incomplete.
