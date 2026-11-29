# low maintenance: photo-link fallback and weekly check

## why

the script should keep working when x changes its page, and the maintainer should only hear about it when something needs doing. no new features, no visual changes.

## approaches

- **a. fallback in the script** (picked): any click on a photo link the normal path didn't handle still opens the viewer, using the public embed service.
- **b. weekly check** (picked): a scheduled read-only check that notifies only when something is off.
- c. do nothing, react to reports (rejected: problems only show up when users complain).

## a. photo-link fallback (0.1.44)

- clicks on `a[href*="/status/"][href*="/photo/"]` that the normal path didn't handle open the viewer on photo `n`, photo list from `get_photo_urls_from_syndication` (cached per post).
- only unhandled clicks: everything that works today stays as it is.
- ctrl / cmd / shift+alt / middle click stay with x; off when the "click on photo" option is off.
- if the embed service returns nothing, the click goes to x as before.
- test: a fixture variant where the normal path finds nothing; the viewer opens on the clicked photo. existing tests stay green.
- changelog: "more robust: photos still open if x changes its page layout."

## b. weekly check

- scheduled task, monday morning (europe/berlin), fresh session each time.
- checks: x.com still serves the new client's signals (entry script, `<html data-app-version>`, `TwitterChirp`); the embed service still returns photos for a known 4-photo post; new greasy fork feedback or github issues in the last 7 days.
- notifies by push only when something is off; silent otherwise.
- read-only: never pushes, merges or edits anything.

## builder's calls

the test post for the embed check, notification wording, file and test names.
