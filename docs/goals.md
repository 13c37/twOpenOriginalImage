# goals

working means: a click or key on x opens and saves the photo in original size, in both layouts, and nobody has to report a breakage first.

| part | number | today | target | how to measure |
|---|---|---|---|---|
| **whole project** | things the script needs from x that the canary checks | 2 of 2 (2026-12-29) | 2 of 2 | `node tests/canary.js` in xtweaks, count `PASS` on the two `x:` lines |
| breakage | open github issues reporting something broken | 0 (2026-12-29) | 0 | `gh issue list -R 13c37/twOpenOriginalImage --state open` |
| copy in xtweaks | canary sync check for this script | 1 of 1 (2026-12-29) | 1 of 1 | `node tests/canary.js` in xtweaks, line `in sync with twOpenOriginalImage` |
| live check | places where a photo opens and saves at original size | not measured, needs a pass in a real browser on both layouts | all, before each release | released version in violentmonkey, tick off each place |
