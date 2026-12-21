# low maintenance: photo-link fallback and weekly check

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

## b. weekly check

- runs mondays at 13:00 (europe/berlin) as a scheduled cloud task, outside the repo; no repo code. weekly at first, daily from 10 dec 2026, three times a week from 18 dec 2026, weekly again since 21 dec 2026: the daily runs kept hitting the plan's usage limit, and a fix rarely ships faster than a week anyway. each run looks back 7 days, so nothing falls between runs.
- checks: x.com still serves the new client's signals (the entry script; `<html data-app-version>` is gone since december 2026) and its stylesheet still has `TwitterChirp`, the dark/light theme rules and the `--x-*` tokens the script uses; the embed service still answers; greasy fork feedback and github issues/prs of the last 7 days, and whether greasy fork's version matches `@version`; new cpft `xweb:` commits about media, viewers, theme, font or detection, and new cpft bug issues about media or the new layout; new or changed x feature switches on those topics; whether cpft's immersive viewer (`/mediaviewer`) still looks video-only.
- shared with the sibling scripts xsave and xembed and the suite xtweaks: the same github and greasy fork checks for all four, plus xembed's embed domains (each preset must still return the post preview to discord's crawler).
- xtweaks keeping up: each of its modules records `in sync with <script> <version>` (rules in xtweaks' contributing, "fixes between xtweaks and the single scripts"). the check reports a single script whose `@version` is ahead of that marker, an xembed `DOMAINS` list that differs from xtweaks' embed module, and a code change to a single script with no counterpart in xtweaks after a day.
- early warning, before x ships: x publishes no changelog for its web client, so the check reads what x already serves. [fa0311/TwitterInternalAPIDocument](https://github.com/fa0311/TwitterInternalAPIDocument) re-scrapes x's web client (the old layout's bundle and config) every day; its `docs/json/InitialState.json` (develop branch) holds the ~1500 feature switch defaults, and new or flipped switches about media, sharing, downloads, the viewer, theme or the new client (`xweb`) show a rollout before it reaches everyone. cpft's `xweb:` commits and new bug issues about media or the new layout are the other early signal: its users hit breakage first. x's developer channels (`@XDevelopers`, devcommunity.x.com) cover the api only, not the web page.
- reports only when something is off; silent otherwise.
- read-only: never pushes, merges or edits anything.
