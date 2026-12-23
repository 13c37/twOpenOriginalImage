# x's new web ui: notes

research for keeping twOpenOriginalImage (and its siblings [xsave](https://github.com/13c37/xsave) and [xembed](https://github.com/13c37/xembed)) working on x's redesigned web client (rolled out since november 2026) and the old one. reference project: [control panel for twitter](https://github.com/insin/control-panel-for-twitter) (cpft, mit, by jonny buchanan), read at commit [`099e7e3`](https://github.com/insin/control-panel-for-twitter/tree/099e7e368a6683b4dc80a687de77e7bca3a3bb85) (27 nov 2026, release v4.99.5). checked 28 nov 2026.

links to `script.js` point at that commit.

## names

cpft calls the new client **xweb** and the old react native web client **rweb**. its commit messages start with `xweb:` / `rweb:`, so `git log --grep xweb` lists every change made for the new ui. the xweb code was merged into the v5 line in [`8de53b3`](https://github.com/insin/control-panel-for-twitter/commit/8de53b3) (9 nov) and first released as v4.99 (16 nov, "initial support for the rewrite of the x ui").

## 1. telling old and new ui apart

- **cpft:** [`script.js#L14728-L14770`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L14728). it watches the document until an entry script from `abs.twimg.com` shows up, then picks a code path once:
  - new: `/x-web/x-web/entry-client*.js` (logged out it is `entry-client-logged-out-….js`)
  - old: `/responsive-web/client-web(-legacy)?/main.*.js`
  
  it doesn't use feature flags or `data-testid` for this. it skips non-app pages (`/account/access`, `/i/oauth2/authorize`, tos / privacy). opening `/i/xweb` forces the new ui for the current tab only ([`script.js#L14723`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L14723), the release notes say the same).
- **checked on x.com (logged out, 28 nov):** `<html lang dir data-app-language data-app-env="prod" data-app-version="…">`, no `#react-root`, entry script `abs.twimg.com/x-web/x-web/entry-client-logged-out-….js`. **21 dec:** `data-app-env` and `data-app-version` are gone, the entry script is the same.
- **ours (0.1.41):** entry script first, then the old signals (no `#react-root` plus `<html data-app-version>`), decided once at start. x serves one client per page load, so deciding once is enough. since x dropped `data-app-version` only the entry script finds the new client.

## 2. selectors cpft uses on the new ui

| what | selector | where |
|---|---|---|
| post | `article`; a quoted post is an `article` inside it; timeline posts sit in `[data-href]:has(> article)` | [`script.js#L13220`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L13220), [`script.js#L13352`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L13352) |
| opened post (status page) | `[data-navigation-stop][tabindex="-1"]:has(> article)` | [`script.js#L10647`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L10647) |
| quoted post frame | `[data-slot="embedded-tweet-frame"]` | [`script.js#L12418`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L12418) |
| photos | `a[href*="/photo/"]` + `img[src*="pbs.twimg.com/media/"]`; the photo sits in `[data-slot="xds-context-menu-trigger"]` (x's "copy photo link" menu) | [`script.js#L4197`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L4197), [`script.js#L12328`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L12328) |
| media carousel | `[class~="group/carousel"]`, since cpft [`e912bc0`](https://github.com/insin/control-panel-for-twitter/commit/e912bc0) also `[class~="group/slides"]` → `.overflow-x-auto` scroller; **every photo of a post is in the dom**, numbered `/photo/1…n` | [`script.js#L12973`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L12973) |
| action bar | `[data-engagement-action="reply|retweet|like|bookmark|share"]` | [`script.js#L12519`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L12519) |
| x's media viewer | `[data-base-ui-portal] [role="dialog"][data-slot="xds-modal-surface"][aria-label="<localised 'media viewer'>"]`, route `/user/status/id/(photo|video)/n` | [`script.js#L10650`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L10650), [`script.js#L10660`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L10660) |
| react data | `__reactFiber$…` key on dom nodes, walk `.return` | [`script.js#L13608`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L13608) |

## 3. how cpft keeps selectors robust

- **no generated class names.** it uses roles, `data-*` hooks (`data-slot`, `data-engagement-action`, `data-testid` on rweb), hrefs and `:has()`. the only class names are stable tailwind utilities (`group/carousel`, `overflow-x-auto`). in v4.24.5 (6 oct) it stopped using hard-coded generated class names for theme colours: [`1d1326d`](https://github.com/insin/control-panel-for-twitter/commit/1d1326d).
- **no icons as anchors where it can avoid them.** v4.22.5 fixed pinned-tweet detection after x changed an icon. on xweb, `[data-icon="icon-…"]` is used only for hiding ui.
- **structure checks before acting.** the media grid only takes over a carousel when every item has a `/photo/n` link of the same post numbered `1…n` and there's no video. otherwise it backs off ([`script.js#L12992-L13010`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L12992)).
- **scoped, batched observers.** `observeElement()` wraps one named observer per job ([`script.js#L3897`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L3897)). it observes only the timeline items it owns and flushes them once per animation frame ([`script.js#L12973`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L12973)). [`c0e49c0`](https://github.com/insin/control-panel-for-twitter/commit/c0e49c0) "removed a load of observers which are no longer needed".
- **localised labels only with a table.** aria-labels such as "media viewer" come from a per-language string table, so they work in any locale.

## 4. theme and font

- **new ui:** the theme is `<html data-theme="dark|light">` plus `data-high-contrast="true"`. cpft observes these two attributes ([`script.js#L12017`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L12017)). colours are css tokens on `:root[data-theme=…]`: `--x-bg-primary`, `--x-fg-primary`, `--x-fg-secondary`, `--x-border-normal`, `--x-border-divider`, `--x-fg-brand`, `--x-btn-brand`. the accent colour is `<html data-accent="purple500">` etc.
- **no dim on the new ui.** x's stylesheet has no dim theme (0 matches for `dim`). cpft offers dim as its own theme ([`script.js#L12160`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L12160)).
- **old ui:** cpft reads the theme from the body background colour: white = default, `rgb(0,0,0)` / `rgb(5,5,5)` = lights out ([`script.js#L7708`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L7708)). ours did the same.
- **font:** the new ui still uses `@font-face { font-family: TwitterChirp }`. the stack is `--x-font-sans: TwitterChirp, -apple-system, …`, with a `.font-chirp` class and `body { font-family: TwitterChirp, … }`. cpft swaps the font by overriding `--x-font-sans` ([`script.js#L12363`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L12363)). on the old ui it edits the react native stylesheet rule instead ([`script.js#L5639`](https://github.com/insin/control-panel-for-twitter/blob/099e7e368a6683b4dc80a687de77e7bca3a3bb85/script.js#L5639)).

## 5. audit of twOpenOriginalImage (0.1.40) against this

| area | before | risk on new ui | 0.1.41 |
|---|---|---|---|
| client detection | no `#react-root` + `<html data-app-version>` | high: if x drops either attribute, every new-ui path is off | entry script first (cpft's idea); the old signals no longer match since x dropped `data-app-version` (21 dec) |
| photo ↔ link pairing | link must be a direct child of an ancestor of the `<img>`; img = first `<img>` under the link's parent | medium: wrong pairing or duplicate photo 1 if the carousel puts links straight into the scroller or wraps them | pair through the closest box with exactly one photo link; an `<img>` inside its link works too |
| theme | computed body background on every scan | low: correct today (`body{background:var(--x-bg-primary)}`, light by default), but forces a style read 10× a second | `<html data-theme>`, computed colour only as fallback |
| post button colours | hard-coded old-twitter greys / blue | low: fine, but ignores x's accent colour | x tokens (`--x-fg-secondary`, `--x-fg-brand`, `--x-font-sans`) with the old values as fallback |
| viewer bar (dark) | `#1b2836` (old dim blue) | cosmetic: x's new ui has no dim | new ui: `--x-bg-primary` / `--x-fg-primary` / `--x-border-normal`; old ui unchanged |
| settings "auto" theme | system colour scheme | cosmetic: x's own setting can differ from the system's | follows x's theme on x, the system elsewhere |
| full photo list | react fiber `mediaItems` / `tweet.media_entities2` (the embed service fallback went in 0.1.68) | low: the carousel has every photo in the dom anyway | unchanged |
| post / quote / author / url | `article`, `[data-href]`, timestamp link, `div[dir=auto]` in profile links | low, same anchors cpft uses | unchanged; since 0.1.45 the timestamp link of an edited post (`/user/status/id/history`) counts too, as in cpft [`8fc8b66`](https://github.com/insin/control-panel-for-twitter/commit/8fc8b66) |
| action bar | the reply button's `[role=group]` inside the post, else its parent | low, cpft uses the same hook | 22 dec 2026: no role without counts, see timeline posts |
| observer | one `MutationObserver` on `body`, scans at most every 100 ms | ok | unchanged |
| keyboard help (`/i/keyboard_shortcuts`) | old ui: dialog by `data-testid`; new ui: modal `[role=dialog]` with `ul > li > (span, kbd)` rows | low | since 0.1.49 the `v` row is cloned from x's last row and appended to the last list |

## carousel drag (0.1.48, settling fixed in 0.1.49)

- mouse drag on `:is([class~="group/carousel"], [class~="group/slides"]) .overflow-x-auto` scrolls it 1:1; on release it settles on the nearest photo, and a drag over 40 px always moves at least one.
- settling uses x's own carousel math (x-web module `carousel`, checked 10 dec 2026): the box is the scroller minus its `scroll-padding`; a slide with `snap-center` is centred in it, `snap-end` aligns right, anything else left (mirrored in rtl). nearest slide = smallest offset, then `scrollBy(offset, smooth)`.
- why: x's prev/next buttons keep no index, they pick the first slide fully outside the padded box on that side. 0.1.48 left-aligned the photo, so x's back button only re-centred the current photo instead of going back one (user report, 10 dec 2026). tests L21–L26 replay x's button logic in the fixture (`?xsnap=1`).
- more than 6 px of movement is a drag: the click that follows is swallowed (capture on `window`), so neither our viewer nor x opens. less is a normal click.
- one delegated `mousedown` listener on the document, only on the new layout; no observer. touch is left alone (it already swipes).
- x's `scroll-snap-type` / `scroll-behavior` are switched off inline while dragging and restored after, so snap doesn't fight the drag.
- setting `CAROUSEL_DRAG` (on by default) under *click actions*.

## immersive viewer (`/status/<id>/mediaviewer`)

- added by x in december 2026; cpft calls it `ImmersiveMediaViewer` ([`53d5315`](https://github.com/insin/control-panel-for-twitter/commit/53d5315), [`c2213ed`](https://github.com/insin/control-panel-for-twitter/commit/c2213ed)). it is a vertical, snap-scrolling **video** feed: `[data-immersive-viewer] .snap-y`, info in `[data-testid^="immersive-tweet-ui-content-container"]`, paging with arrows, page up/down and `j`/`k`.
- photos still open in the normal media viewer at `/photo/N`, which the script handles.
- no conflict found (checked against cpft v4.99.8, 10 dec 2026): our keypress blocking only runs while our own overlay is open, `j`/`k` are not ours, and the photo-link fallback only reacts to `/photo/` links.
- **checked logged in (10 dec 2026):** the feed is videos. a photo post shows up only as the first slide when its `/mediaviewer` url is opened directly (x offers no link to that for photo posts that we found); its photos are plain `<img>` without `/photo/` links and outside any `article`, so the script leaves them alone. the reply panel beside the feed holds normal posts (see below), which work as on the timeline. decision: no code for this feed unless x starts sending photo posts into it.
- action row per slide (checked 13 dec 2026 for xsave's button): no `article`, no status link, no `[role=group]`. `div.h-immersive-action-row > div.pointer-events-auto.flex.items-center.justify-between` holds `div.min-w-0.flex-1` (reply, repost, like, bookmark) and then `button[data-engagement-action=share][aria-label=Share][aria-haspopup=menu]`; one slide is one screen high. the url (`/user/status/<id>/mediaviewer`) follows the slide in view, across users too. while the mouse is idle the overlay hides: an ancestor gets `inert` and `data-overlay-hidden`, so nothing in the row is clickable until hover. video posters are `pbs.twimg.com/amplify_video_thumb/<mediaId>/img/<key>` (or `/media/<key>`), the same as the post's `media_url_https`, which ties a slide to its post. data: the first page comes from `POST api.x.com/1.1/flow/timeline.json`, later pages from graphql `immersiveTimelineQuery` (posts with `rest_id` and `media_entities2`).

## logged-in check (10 dec 2026)

checked on x.com logged in (new layout, 1600 px wide) against what the script and `tests/fixture_new.html` assume:
- timeline posts: `[data-href]:has(> article)` wrappers, photo links `a[href*="/photo/"]` with the `img[src*="pbs.twimg.com/media/"]` inside, in `[data-slot="xds-context-menu-trigger"]`; action bar `[role=group]` with `[data-engagement-action="reply"]`, but only once the post has a reply, repost or like: with all counts at 0 it is a plain `div` with the same children (seen live 22 dec 2026), so find it from its buttons; quoted posts in `[data-slot="embedded-tweet-frame"]`; no `<time>`. all as assumed.
- new: photo links themselves carry `data-engagement-action="media"`. harmless: the script looks for the bar by `reply`.
- carousel: `[class~="group/slides"]` → `.overflow-x-auto`, slides `snap-center`, every photo in the dom numbered `/photo/1…n`, buttons "previous media" / "next media". x's scroll-padding is 64 px (fixture: 40 px); the drag code reads it from computed style, so that's fine.
- x's media viewer: `[data-base-ui-portal] [role=dialog][data-slot="xds-modal-surface"]`, `aria-label="Media Viewer"`. on wide screens it has a reply panel: the opened post in `[data-navigation-stop][tabindex="-1"]:has(> article)`, replies in `[data-href]:has(> article)` with normal photo links, the same structure as the status page. below about 1000 px there is no reply panel.
- media viewer action row (checked 13 dec 2026 for xsave's button): under the media, outside any `article`: `div.mx-auto.max-w-[600px] > [role=group]` (`h-12`, `justify-between`). children: reply, repost and like each as `div.flex-1 > div.pointer-events-auto > [data-engagement-action=…] > button.x-engagement-button > span.x-engagement-pill.h-10 > svg`, a views `<a aria-label="N views. View post analytics">`, and share last as `div.pointer-events-auto > button[data-engagement-action=share][aria-label=Share]`. pills are 40 px, icons 20 px, colour `rgb(153, 153, 153)`. the wrappers around the row are `pointer-events-none`, so anything added there needs `pointer-events: auto`. no bookmark in this row. it keeps `role=group` without counts too (seen live 22 dec 2026), and a button's parent is only its own wrapper, not the row.
- profile `/media` now shows only videos (tabs: posts, replies, reposts, videos). the photo grid lives in search → media: `li > a > a[href*="/photo/"] > img`, no `article`; clicks there should reach the viewer through the photo-link fallback (not tried, see below).
- not covered: the script itself wasn't running in that browser (no userscript manager there), so this checks markup, not behaviour. the maintainer's check in helium with violentmonkey still applies to code changes.

## share menu (xembed, 10 dec 2026)

checked on x.com logged in (new layout) while building xembed:
- share is `button[data-engagement-action="share"]`, a base-ui menu trigger. its menu is portalled to `<body>` as `[role=menu][aria-labelledby=<share button id>]`, so the menu leads back to its post.
- copy link is the `[role=menuitem]` holding `svg[data-icon="icon-link"]`, whatever the ui language. x copies with `navigator.clipboard.writeText` and shows its own toast.
- the post wrapper `[role=link][data-href="/user/status/id"]` is what gets focus with `j` / `k`.
- old layout: share is the bar's `button[aria-haspopup=menu]` that isn't repost; its menu opens in `#layers` with no link back to the button, and items are found by label only. not checked live; covered by xembed's fixtures.

## direct messages and click places (0.1.56)

- **bug:** photos of a post shared in a dm did not open the viewer. both click paths need a post structure the dm card doesn't have: the normal path wires photos inside an `<article>`, the photo-link fallback needs an `a[href*="/status/"][href*="/photo/"]`. the dm card is neither (as far as we can tell, see below), so x's own media view got the click.
- **fix:** on `/messages/...` and `/i/chat/...` the click listener also takes a `pbs.twimg.com/media/` `<img>` (found under the pointer too, in case a cover layer lies on top) and walks up to the closest box whose links (`a[href]` / `[data-href]`) point to exactly one `/user/status/id`. photo list: react data on the img, else the photos on the card. the clicked photo is matched by its media key.
- **real markup (checked dec 2026 on `/i/chat`):** the chat is drawn in an open shadow root, so `event.target` is only the host; the clicked element comes from `event.composedPath()[0]` and the pointer lookup uses that root's `elementsFromPoint`. a shared post is `a[href="https://x.com/<user>/status/<id>"]` around a `[data-testid=post-single-media]` tile (`role=button`) holding the `<img>`. not checked: shared posts with several photos, and photos sent directly in a chat (those stay with x).
- **verified:** nothing on the real x. no dm markup could be inspected, so the shape in `tests/fixture_new.html` (card without `<article>`, status link as wrapper `data-href` or `<a>`, optional transparent cover over the photos) is an assumption, not a copy of x. needs a check in the real dms on both layouts.
- **not done:** photos sent directly in a dm (not part of a post). x serves them from authenticated dm media urls, not `pbs.twimg.com/media/`; no way to open them in original size without guessing. they are left to x.
- **places:** one helper `get_place()` maps the page to `dm` (`/messages`, `/i/chat`, plus the old client's `messageEntry` / `DmActivityContainer` test ids, unchecked), `media` (`/<user>/media`, search with `f=media`), `post` (`/<user>/status/<id>...`) or `timeline` (rest). settings `PLACE_*`, all on by default; an off place gets no click handling from us. the keyboard key `v` and the post button are not tied to places.

## media tab and the embed service (0.1.61, 19 dec 2026)
- a profile's media tab (`UserPhotoTimeline`) is `ul > li > div[role=list] > div[role=listitem] > div[role=link] > a[href=".../status/<id>/photo/1"] > img.size-full.object-cover`: one tile per post, only the first photo, no `<article>`, and the multi-photo badge is an `svg` in the tile.
- the tile's react props hold relay fragment refs (`tweet: { __fragments, __id }`), not post objects. the whole post sits in x's relay store: walk the fiber up (about 350 levels) to a provider whose props (or `props.value`) have `getStore()`, then `getStore().getSource().get( btoa( 'Tweet:' + id ) )`; its `media_entities2.__refs` point to records with `type` and `media_url_https`.
- `cdn.syndication.twimg.com/tweet-result` answers 403 `{"error":"Forbidden."}` to every post since 2026-12-18, except for x's own embed widget: it wants `Origin: https://platform.twitter.com` plus extra parameters the widget computes from the post id (checked 2026-12-23: the widget got 200 while the plain call got 403 from the same ip; the widget's url with another origin or another post id got 403 too; [react-tweet#229](https://github.com/vercel/react-tweet/pull/229) found the same). a page script can't set `Origin`, and the cors header only allows `platform.twitter.com`. treat it as gone, never as the only source, and don't imitate the widget: x closed it on purpose and can change the parameters any time. xsave dropped it in 1.8.10, this script in 0.1.68: without page data the viewer shows the clicked photo (in a dm the photos on the card).

## open points

- none from the logged-in check. the weekly check (see [design doc](low-maintenance.md)) watches for x changes.
