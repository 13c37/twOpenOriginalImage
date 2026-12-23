# low maintenance: photo-link fallback and weekly check

## why

the script should keep working when x changes its page, and the maintainer should only hear about it when something needs doing. no new features, no visual changes.

## approaches

- **a. fallback in the script** (picked): any click on a photo link the normal path didn't handle still opens the viewer.
- **b. scheduled check** (picked): a scheduled read-only check that notifies only when something is off.
- c. do nothing, react to reports (rejected: problems only show up when users complain).

## a. photo-link fallback (0.1.44)

- clicks on `a[href*="/status/"][href*="/photo/"]` that the normal path didn't handle open the viewer on photo `n`, photo list from x's relay store on the page (`get_photo_urls_from_relay_store`), else the clicked photo alone. until 0.1.67 the public embed service came in between; removed in 0.1.68 because it refuses every request (see [notes](x-new-ui-notes.md#media-tab-and-the-embed-service-0161-19-dec-2026)).
- only unhandled clicks: everything that works today stays as it is.
- ctrl / cmd / shift+alt / middle click stay with x; off when the "click on photo" option is off.
- if there is neither, the click goes to x as before.
- test: a fixture variant where the normal path finds nothing; the viewer opens on the clicked photo. existing tests stay green.
- changelog: "more robust: photos still open if x changes its page layout."

## b. weekly check

- `.github/workflows/canary.yml` in xtweaks, weekly on github actions, for this script and its siblings xsave, xembed and xtweaks. what it checks: xtweaks' [tests/README.md](https://github.com/13c37/xtweaks/blob/main/tests/README.md#live-canary).
- it opens an issue labelled `canary` in xtweaks when something the scripts rely on changed; silent otherwise.
- until 21 dec 2026 this was a scheduled task outside the repo that also watched feature switches, other projects' commits, feedback and releases. dropped: too much noise for what it caught.
