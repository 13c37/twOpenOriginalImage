# low maintenance implementation plan


**goal:** photos keep opening when x changes its page (fallback), and a weekly read-only check reports breakage.

**architecture:** one capture-phase click listener in `initialize()` catches photo-link clicks the normal path didn't wire up, gets the photo list from the embed service (existing cache) and calls the existing `show_overlay()` / `open_page()`. the weekly check is a scheduled cloud task with a standalone prompt; no repo code.

**tech stack:** userscript (plain js), playwright test suite (`tests/suite.py`).

**spec:** `docs/design/2026-11-29-low-maintenance-design.md`

## global constraints

- all ui text and docs lowercase; commit as 13c37, no attribution lines.
- normal click path unchanged; existing 84 tests stay green.
- ctrl / cmd / shift+alt / middle click and option "click on photo" off: fallback does nothing.

## review focus

- a click on a photo the normal path already handles must not open the viewer twice → covered by existing f/g tests staying green (viewer opens once, `__nav` empty).
- embed service returns nothing → click goes to x (`location.assign(link.href)`) → test n2.
- photo link of a video post (`/video/`) → not matched by the selector → no test needed.
- modifier clicks → test n3 (ctrl+click reaches x).

---

### task 1: photo-link fallback (0.1.44)

**files:** modify `twOpenOriginalImage.user.js` (click wiring ~l.4465, `get_photo_urls_from_syndication` ~l.1069, new listener next to `start_key_observer`), `tests/fixture_new.html`, `tests/suite.py`, `README.md`.

**interfaces:**
- produces `get_photo_urls_by_tweet_id( tweet_id: string ) -> Promise<string[]>` (cached; `get_photo_urls_from_syndication` uses it).
- normal path marks its click target with attribute `data-twooi-click`.
- `start_photo_link_fallback()` inside `initialize()`, called after `start_key_observer()`.

- [ ] fixture: query `?nohooks=1` renders posts whose photo links have no `<img>` inside an `article` the script can pair (e.g. photo link outside any article), and the stub for `GM_xmlhttpRequest` answers `cdn.syndication.twimg.com/tweet-result?id=ID` with `{"mediaDetails":[{type:'photo',media_url_https:'https://pbs.twimg.com/media/ID_N.jpg'} …]}` for post 111 (20 photos); `?nosyn=1` answers with `{}`.
- [ ] tests (fail first): n1 click `/nasa/status/111/photo/3` with `nohooks` → viewer open, status `3 / 20`, 20 photos, `__nav` empty. n2 `nohooks&nosyn` → no viewer, page navigated to the photo url. n3 ctrl+click → left to x. n4 no page errors.
- [ ] implement; run `python tests/suite.py` → all pass (88).
- [ ] bump `@version` 0.1.44, readme changelog: "more robust: photos still open if x changes its page layout."
- [ ] commit `feat: open photos even when x changes its page layout`, pr, merge when green.

### task 2: weekly check

- [ ] create a scheduled task (fresh session per run, monday 08:41 europe/berlin, push notifications on) with a standalone read-only prompt: curl x.com (entry-client script, `data-app-version`, `TwitterChirp` in the css), syndication endpoint for post 111-style real 4-photo post id, greasy fork feedback + github issues of the last 7 days; notify only when something is off.
- [ ] fire it once to verify it runs and stays silent when everything is fine.
