# Rune / GPUI continuous comparison

This experiment uses **unmodified upstream** Rune and GPUI, pinned in pins.json. GPUI is the exact Cavetto v1.30.2 baseline before local patches. Both use Rust 1.99.1, opt-level 3, 16 codegen units, no LTO. Local fixtures link against public APIs; generated dependency locks are retained per run.

The workflow runs on pushes to experiment files, manual dispatch, and every Monday 08:17 UTC. Three desktop hosted runner types run the same headless CPU workload. For each grid size 1k/10k/100k, update either one or all cell colors; alternate GPUI/Rune processes over three repetitions with three warmups. GPUI explicitly refreshes/draws; Rune invalidates/steps a frame. These are CPU pipeline measurements, not equivalent GPU presentation or native startup. Draw-list counts are sanity checks only. Sampled process RSS is a lower bound, init_ms is first headless runtime frame, not user-visible startup. Small-sample p99 is descriptive only.

queue.json lists all required tasks; only the CPU grid driver is currently implemented. Q02 and Q04 are partial; Q03 covers grid construction/update, not pixel parity; Q01, Q05–Q12 remain pending until actual drivers and assertions are supplied. No missing task is treated as passed. Android/iOS/Web and hardware GPU/power measurements require separate verified environments; hosted desktop runner numbers must not be represented as physical device performance. Do not compare different runner instances or software/physical GPUs as a hardware ranking.

Each run retains raw logs, pins, samples, CSV, pair results and queue status in artifacts. The publish job appends available evidence to branch bench/rune-gpui-results, independent of artifact expiry, with a unique run/attempt directory. Failed benchmark cases are kept and the matrix reports failure; the next scheduled execution repeats enabled work. GitHub concurrency serializes active runs, but may replace pending runs; this is a recurring durable task registry/evidence ledger, not an exactly-once FIFO scheduler.

Workflow: https://github.com/tims-SP/github-actions-lab/actions/workflows/rune-gpui-queue.yml

## R2
The grid driver sweeps single, 1, 5, 10, 25, 50 and 100 percent updates; 100k uses one warmup and three measured frames with a 600s deadline. Smaller cases retain three warmups and 21 frames. RSS polling is 5ms, still a lower bound. R1 and R2 must be labeled separately. Q03/Q04 remain partial because pixel/color correctness and GPUI cached entity comparison are not established. See evaluation.md for the separate architectural rubric.