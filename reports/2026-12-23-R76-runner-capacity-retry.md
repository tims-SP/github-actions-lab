# R76 hosted runner capacity failure and retry

Audit: 2026-12-23 (China local date). Lab main: 28da90a0d077d6e913786bd2bd2fa43916659d6c; results head before report: 9f736c55fd65aa585ffc44c14a0134966794dcf9.

- [Attempt 1](https://github.com/tims-SP/github-actions-lab/actions/runs/51109480852/attempts/1): overall failure after 15m14s. media job 157825692775 cancelled, no runner name, no steps, log endpoint returns 404. Public annotation: hosted runner not acquired after multiple attempts; macOS arm64 capacity constraint and internal server error. No build or native media test executed; 0 artifacts. Persist job 157837629188 succeeded, archived [run metadata](../runs/51109480852-1/run.json) with job_result=abandoned.
- Q09 classification: infrastructure blocked, not an engine failure and not a passed test. No frames, GPU timing, zero-copy or paired evidence.
- Checked queued, in_progress, waiting, requested and pending repo runs immediately before retry: all zero. Retried failed jobs of same run (API success) without changing workload, pinned revision, runner or assertions. Observed after retry: attempt 2, status queued, conclusion null. [Run](https://github.com/tims-SP/github-actions-lab/actions/runs/51109480852).
- If capacity failure repeats, consider a supported alternate macOS runner label with architecture explicitly recorded; do not infer physical GPU performance or GPUI parity from this fixture. No upstream/Cavetto changes.
