# R52 final / R53 resize retest (2026-12-21 UTC)

## R52 observed evidence
- [Run 50845711317](https://github.com/tims-SP/github-actions-lab/actions/runs/50845711317), head `026b7a238fc132ed79c4e008dbc8597dce6153ea`: GPUI native success, Rune native failure, persistence success.
- [Raw results](../runs/50845711317-1): GPUI passed 16 observation stages, both resizes, two stale-hit rejections, four new-center clicks, WM close A and surviving B input; ten ordered event lines. Rune passed first six center-color observations, including resize A, then failed before sending the old-center click: `AssertionError(('stale center not background', 'A', [63, 63, 63]))`. The expected RGB was [13,13,13].
- Rune fixture specifies raw Color channels 0.05; GPUI specifies rgb(0x0d0d0d). Standard linear-to-sRGB encoding of 0.05 is approximately 63/255, consistent with the observed discrepancy. This is a likely fixture color-encoding mismatch, not evidence of stale hit behavior. The actual backend transfer function is not independently verified here. Rune logged CPU renderer fallback. No claim of physical GPU or paired performance.
- Preserve both original results and logs. Rune stale-hit, subsequent resize B, and closing behavior within R52 are untested; R51 remains separate evidence.

## R53
- [Lab patch d54e2ea](https://github.com/tims-SP/github-actions-lab/commit/d54e2eab31a6c8cb5fb5118aef25058b4c48ee45), [run 50857502851](https://github.com/tims-SP/github-actions-lab/actions/runs/50857502851), in progress when checked.
- Use black in both fixtures to isolate resize/hit correctness from color transfer. Assert baseline and stale-center RGB <=3; preserve all hit, geometry, event, isolation and lifecycle assertions. Record resize evidence before the background assertion. Same pinned upstream versions, no upstream modifications.
- This retest does not resolve arbitrary non-extreme color equivalence. No R53 pass is claimed before execution and persistence. Q03/Q10 partial, Q01–Q13 still open.
