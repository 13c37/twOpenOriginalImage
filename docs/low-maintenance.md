# low maintenance: photo-link fallback and daily check

## why

the script should keep working when x changes its page, and the maintainer should only hear about it when something needs doing. no new features, no visual changes.

## approaches

- **a. fallback in the script** (picked): any click on a photo link the normal path didn't handle still opens the viewer, using the public embed service.
- **b. scheduled check** (picked): a scheduled read-only check that notifies only when something is off.
- c. do nothing, react to reports (rejected: problems only show up when users complain).

## a. photo-link fallback (0.1.44)

- clicks on `a[href*="/status/"][href*="/photo/"]` that the normal path didn't handle open the viewer on photo `n`, photo list from `get_photo_urls_from_syndication` (cached per post).
- only unhandled clicks: everything that works today stays as it is.
- ctrl / cmd / shift+alt / middle click stay with x; off when the "click on photo" option is off.
- if the embed service returns nothing, the click goes to x as before.
- test: a fixture variant where the normal path finds nothing; the viewer opens on the clicked photo. existing tests stay green.
- changelog: "more robust: photos still open if x changes its page layout."

## b. daily check

- runs every morning (europe/berlin) as a scheduled cloud task, outside the repo; no repo code. weekly at first, daily since 10 dec 2026 so breakage shows up within a day.
- checks: x.com still serves the new client's signals (entry script, `<html data-app-version>`) and its stylesheet still has `TwitterChirp`, the dark/light theme rules and the `--x-*` tokens the script uses; the embed service still answers; greasy fork feedback and github issues/prs of the last day, and whether greasy fork's version matches `@version`; new cpft `xweb:` commits about media, viewers, theme, font or detection; whether cpft's immersive viewer (`/mediaviewer`) still looks video-only.
- shared with the sibling scripts xsave and xembed: the same github and greasy fork checks for both, plus xembed's embed domains (each preset must still return the post preview to discord's crawler).
- reports only when something is off; silent otherwise.
- read-only: never pushes, merges or edits anything.
