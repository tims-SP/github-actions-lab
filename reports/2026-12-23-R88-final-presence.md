# R88 final — Presence lifecycle (2026-12-23)

Run [51286416102](https://github.com/tims-SP/github-actions-lab/actions/runs/51286416102), main 89402ef56df001e293de9d1169886cae2072eb6a, archived result ede592baacceeedee0b6c97086fe299ad11182bd. Both execution and persistence jobs succeeded; artifact 17643253426 digest sha256:857699e16759478736fd0d9cffbf1e6cbc345b325014c2ef3c293308bacd162f. Read all 11,833 execution log lines, archived [cases.tsv](../runs/51286416102-1/rune-presence-r88-linux/cases.tsv) and all eight case logs. Eight exit codes zero, eight PASS markers.

| Hz | complete opacity | complete opacity+scale | reenter opacity | reenter opacity+scale |
|---|---|---|---|---|
|60|PASS|PASS|PASS|PASS|
|120|PASS|PASS|PASS|PASS|

6,518 stage samples (483+483+606+606+963+963+1207+1207), no duplicate keyed panel in samples, all end with zero nodes and no presented panel. Four reentry samples report opacity 0.9284493 before and after frame(0), delta zero. Entry and retained exit show intermediate opacity, entry/reentry settle to 1 within 0.01. Scale was configured but rect only checked for finite values; no scale-specific correctness oracle or visual pixel assertion. Virtual clock, no native presentation/physical GPU and no GPUI paired result. This closes bounded lifecycle only, not all Q05. R87 Hero is already closed; do not repeat it.

Next decisive Q05 gap: gesture-driven progress, reversal, cancel/commit via public runtime input and independent presented geometry assertions. This is a distinct contract, not a claim of OS touch or physical display latency. Repository-wide active runs were zero in queued/in_progress/waiting/pending/requested at inspection. No engine or Cavetto edits.
