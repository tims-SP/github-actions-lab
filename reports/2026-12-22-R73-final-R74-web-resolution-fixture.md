# R73 final / R74 controls — 2026-12-22

R73 run [51069209256](https://github.com/tims-SP/github-actions-lab/actions/runs/51069209256), Lab 4efbbd7f296658e1830af05f1a291d9ed0375cf0, Rune 7ee62db4ecedbcb62578929f35c9ead219e7549e. Browser job failed; persist job succeeded. Evidence: [archive](https://github.com/tims-SP/github-actions-lab/tree/b49b269634c4b5d43bb573294783b91ea6c28ae4/runs/51069209256-1/web-diagnostic-r73-rune).

| Isolated mode | Result | Evidence |
|---|---|---|
| momentum | failed | idle 3 submits/10 rAF unchanged; rendered content changed, but post-release submit wait failed |
| input | pass | upstream input helper completed, 19 submits, no uncaptured GPU errors |
| image | pass | JPEG and PNG 12x6, image cursor and reset |
| fonts | failed | 30s timeout, zero Inter requests; all three TTF files present in build manifest |
| clock | failed | 30s screenshot timeout with fake clock paused, fonts reported loaded |
| cpu-clock | pass | upstream CPU click/clock helper completed without pageerror |

3/6 passed; not a full Web pass or paired benchmark. Actual touch dispatch took 31.112 s from start to end, including 2.86–3.41 s for most move calls (nominal 16 ms interval); this is not a normal fling. Release counter 16, later 17, but timeout and screenshot sampling do not establish momentum. Do not attribute failure to Rune alone. The image-only fixture contains no ordinary text workload, so missing Inter HTTP requests cannot by themselves prove a font loader defect. Original failure retained.

R74: Lab driver a12ab05dfa9cdb8eaacd0a5804261c57c761b6e8, workflow 9c1bbd33acf7c0c959c114fdb45c5afdc4985991. Same Rune revision, browser flags and logical viewport. DPR=1 reduces pixels from 2,667,600 to 296,400. Run momentum and upstream fake-clock test at DPR 1, image-only and normal text fixture font checks at DPR 1, plus normal text fixture at DPR 3. Same functional assertions; changed font HTTP MIME to font/ttf. No upstream changes; original DPR3 failures retained. Two checks of queued, in_progress, requested and waiting returned zero before launching. Push trigger requested by new workflow commit; run not yet confirmed at report creation. No physical GPU, physical touch, GPUI parity or full Web acceptance claim.

Q01/Q05/Q07 partial evidence only. Q01–Q13 overall incomplete. No changes to Cavetto.
