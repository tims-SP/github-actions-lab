# R28 final / R29 independent mirror — 2026-12-20 UTC

R28 run [50650074478](https://github.com/tims-SP/github-actions-lab/actions/runs/50650074478), lab SHA `74f25d7622ee8c537692f28f81cbcc4e2706e3e8`. Both browser jobs completed; Rune failed, GPUI succeeded, persistence succeeded. Raw evidence: [runs/50650074478-1](../runs/50650074478-1).

## Evidence
- GPUI **unmodified upstream test passed**, exit 0, log "Canvas fallback checks passed", result.json browser_functional. Prior failures remain valid evidence of intermittency; no causal isolation (conditional factor trials did not execute because baseline passed).
- Rune full smoke failed at "touch release continues momentum"; independent input mode logged all 12 input regressions passed, then timed out at web-smoke.mjs line 339. Neither whole test passed.
- Rune Lab diagnostic failed before execution: generated JS line 235 SyntaxError: Invalid regular expression flags. No fresh font, clock or mirror diagnostic outcome in R28. This is a Lab driver error, not an engine defect.
- R28 raw logs preserved by persist; results head before report c814ed45346dad6abbfc0e888478bdd047be15ab.

## R29
Main commit `0d879832fe531bfc6ca08a652228d4c018c059a3`, [run 50656446498](https://github.com/tims-SP/github-actions-lab/actions/runs/50656446498) observed in progress. No duplicate dispatch.
Uses prior escaping correction in 6b3b346; additionally separates mirror-wait diagnostic from touch momentum/pan prerequisites (explicit skipped scope; original full smoke is unchanged); records pipeline exit codes explicitly. GPUI baseline repeated under existing matrix; isolated factor tests execute only if baseline fails. R29 output not yet available. No upstream/Cavetto modification.

## Scope
Functional Chromium tests with software GPU and different upstream workloads, not paired performance or physical-device proof. GPUI one baseline pass is not stability or root-cause proof. Q01/Q05/Q07/Q09 remain partial, not all Q01–Q13 accepted. Existing paired evidence remains unchanged. No further result claimed.
