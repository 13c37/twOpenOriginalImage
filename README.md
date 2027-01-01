# twOpenOriginalImage

open and save images from x (twitter) in original size (`name=orig`). works on posts with up to 20 photos, on the new twitter / x layout (2026 redesign) and the old one.

[![greasy fork version](https://img.shields.io/greasyfork/v/606352?label=greasy%20fork)](https://greasyfork.org/en/scripts/606352-twopenoriginalimage)
[![greasy fork installs](https://img.shields.io/greasyfork/dt/606352?label=installs)](https://greasyfork.org/en/scripts/606352-twopenoriginalimage)
[![license: mit](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 560px)" srcset="docs/demo-phone-still.webp">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/demo-still.webp">
  <source media="(max-width: 560px)" srcset="docs/demo-phone.webp">
  <img src="docs/demo.webp" width="960" alt="demo: a click opens a photo from a post, s makes it larger twice, scrolling moves through it at original size, esc goes back to the post">
</picture>

<sub>demo artwork: [@hex_termina](https://x.com/hex_termina).</sub>

**actively maintained.** continuation of furyu's *twitter 原寸びゅー* (twOpenOriginalImage), which was discontinued at 0.1.16.

## install

1. install a userscript manager: [violentmonkey](https://violentmonkey.github.io/), [tampermonkey](https://www.tampermonkey.net/) or [scriptcat](https://docs.scriptcat.org/en/).
2. chrome / edge only: open `chrome://extensions` (or `edge://extensions`), open your manager's **details** and enable **allow user scripts** (on older versions: turn on **developer mode** instead). without this, manifest v3 browsers don't run userscripts.
3. install the script from **[greasy fork](https://greasyfork.org/en/scripts/606352-twopenoriginalimage)** or from the [latest github release](https://github.com/13c37/twOpenOriginalImage/releases/latest/download/twOpenOriginalImage.user.js), published automatically for every version ([all releases](https://github.com/13c37/twOpenOriginalImage/releases)).

updates arrive automatically through your userscript manager.

want embed links and the download button too? [xtweaks](https://github.com/13c37/xtweaks) has xembed, xsave and twOpenOriginalImage in one script, with a switch each. if both are installed, xtweaks leaves the photo viewer to twOpenOriginalImage, so nothing runs twice.

## usage

click any photo in a post (or enable the icon button under *post button* in settings):

| action | default |
|---|---|
| all images on one page | click |
| one image per page | <kbd>alt</kbd> + click |
| download selected image | <kbd>shift</kbd> + click |

on the new layout you can also drag a photo carousel with the mouse, like scrolling a page.

in the viewer: <kbd>j</kbd> / <kbd>k</kbd> next / previous · <kbd>d</kbd> download · <kbd>z</kbd> zip · <kbd>c</kbd> copy · <kbd>s</kbd> size · <kbd>b</kbd> background · <kbd>esc</kbd> close.

settings: **scripts** in x's more menu, right above settings and privacy (or the userscript manager menu → **settings**); with more than one 13c37 script installed, **scripts** lists them and **twooi** opens this one. under *where* you pick the places where a click opens the viewer: timeline, post pages, media tab and photo grids, direct messages. theme (dark / light / auto, which follows x) is under *general*.

<img src="docs/settings.webp" alt="the twOpenOriginalImage settings panel" width="300">

## troubleshooting

open an [issue](https://github.com/13c37/twOpenOriginalImage/issues) with the post url and your browser + userscript manager.

## changelog

### 0.1.71

- settings: a quieter look with one colour, the same as in xtweaks, in the dark and the light theme. same settings, nothing to set again.
- settings that do nothing with the others as they are stay out of the way, for example the places while a click on a photo is left to x.
- settings: "button click" is now "click", as it counts for photos too.

### 0.1.70

- fix: `v` with no post selected opens the post on screen, not one that was scrolled out above it.
- fix: a photo opened on its own page (alt + click) has its download bar again, with `d` to download and `c` to copy.

### 0.1.69

- fix: pressing `s` no longer shows another photo for a moment before the current one is back in place.

### 0.1.68

- a photo whose post can't be read from the page opens right away: the script no longer asks x's embed service first, which has refused every request since 18 dec 2026.

### 0.1.67

- fix: on the new layout, posts without any reply, repost or like had no open image button, `v` opened another post, and a click on a quoted photo left out the outer post.

### 0.1.66

- settings open from **scripts** in x's more menu now, right above settings and privacy, instead of x's left nav. new icons, and the list of several scripts looks like x's own menus.
- until every 13c37 script is updated, older ones show in that list without an icon.

### 0.1.65

- settings: changes saved in another tab are no longer undone by the next change here.
- photos that fail to download are named in a message now instead of missing silently.
- the button under a post keeps its place after the buttons of [xtweaks](https://github.com/13c37/xtweaks) too.

### 0.1.64

- settings open from **scripts** in x's left nav, right above more (**twooi** in its list when more than one 13c37 script is installed). the userscript manager menu still works.

### 0.1.63

- lighter script description.

### 0.1.62

- shorter, lowercase script description.

### 0.1.61

- clicking a photo on a profile's media tab opens the viewer again instead of x's own: the photos of the post are read from the page, so it works even though x's embed service now refuses requests. if no photo list can be found, the clicked photo opens on its own.

### 0.1.60

- new setting "one photo at a time, slide sideways (carousel)", off by default: the viewer shows one photo per slide and slides between them with j/k, the arrow keys, the mouse wheel or a drag/swipe, instead of scrolling a long page. the photos next to the one on screen load first, so a slide doesn't wait for them. with reduced motion it jumps instead of sliding.

### 0.1.59

- dragging a photo carousel with the mouse (new layout) no longer stutters when it comes to rest: it eases straight to the next photo in one motion, starting at the speed of the flick, instead of crawling a pixel at a time and then jumping back and forth for a frame.

### 0.1.58

- the optional post button sits right after share (after xsave's download and xembed's copy button when those are installed) and takes share's size and colour, so it matches x in light, dim and dark.
- in direct messages, a click on something drawn over a shared post's photo (x's reaction picker, menus) goes to that control again instead of opening the viewer.
- key v does nothing while one of x's own dialogs or menus is open, so it no longer opens a post underneath (x's photo viewer still works).

### 0.1.57

- <kbd>c</kbd> in the viewer shows `[c]copying…` in amber the moment you press it, so you can switch away while the photo is copied; then `[c]copied` or `[c]copy failed` as before.
- pressing <kbd>c</kbd> right after opening the viewer no longer fails: it waits for the photo, and extra presses while a copy runs are ignored.

### 0.1.56

- fixed: photos of a post shared in a direct message now open in the viewer too.
- new settings under *where*: choose where a photo click opens the viewer (timeline, post pages, media tab and photo grids, direct messages). a place you switch off is left to x. all on by default.

### 0.1.55

- new layout: after a drag or fling the photo carousel eases to the nearest photo instead of stopping between two. with reduced motion on, there is no glide and it snaps at once. a fling that hits the end stops there.

### 0.1.54

- settings: the same layout as xtweaks, xembed and xsave. name and version top left, close top right, original author bottom left, reset and "maintained by 13c37" in the bottom row.
- settings: changes save as you make them, no save button; x reloads on close when needed. reset asks twice.
- settings: one column, 600px wide, taller rows, keyboard stays in the window, full screen on small screens. the see-through option is gone.

### 0.1.53

- new layout: quick repeated flicks on a photo carousel no longer stutter. a press on a gliding carousel grabs it at once, a new flick adds to its speed, and a click on it just stops it.

### 0.1.52

- settings: "reset to defaults" is red, so it stands apart from save and close

### 0.1.51
- new layout: dragging a photo carousel now works like scrolling a page. it stays where you let go instead of snapping to a photo, and a quick fling glides on. a plain click still opens the viewer.
- fixed: the settings window no longer covers x with a white sheet. the page now shows through x's own modal mask, the same as in [xsave](https://github.com/13c37/xsave).

### 0.1.50
- settings: opening the settings of [xsave](https://github.com/13c37/xsave) closes these and vice versa, so the two windows never stack.

### 0.1.49
- fixed: after dragging a carousel the photo now settles centred like x does, so x's back/next buttons step exactly one photo.
- new layout: the keyboard-shortcut help (<kbd>?</kbd>) lists <kbd>v</kbd> again.

### 0.1.48
- new layout: drag a multi-photo carousel with the mouse to flip through it. it settles on the nearest photo; a plain click still opens the viewer. toggle under *click actions* → *drag photo carousels with the mouse*.

### 0.1.47
- the <kbd>c</kbd> result stands out: `[c]copied` in the accent colour, `[c]copy failed` in red, for 1.5 s.

### 0.1.46
- new: <kbd>c</kbd> in the viewer copies the current photo to the clipboard (as png). also works on the image page in new-tab mode.

### 0.1.45
- fixed: on an opened post that was edited, the viewer had no post link and photos of a quoted post didn't open.

### 0.1.44
- more robust: photos still open if x changes its page layout.

### 0.1.43
- fixed: downloads and zips no longer save error pages as photos, and one failed photo no longer stops the whole zip.
- fixed: the viewer could start on the wrong photo, keep a too small size after enlarging the window, or get mixed up when closed and reopened quickly.
- fixed: pressing <kbd>v</kbd> in a search box or other text field opened the viewer; <kbd>ctrl</kbd> / <kbd>cmd</kbd> + key is left to the browser.
- fixed: an image page that x answers with "not found" retries in another format.
- lighter: no repeated network requests for posts with many photos, fewer page scans, about 400 lines of unused code removed.

### 0.1.42
- smaller script: removed leftover tweetdeck code.

### 0.1.41
- more reliable on x's new layout: it is recognised even when x changes page details, and photos in the new photo carousel are picked up correctly.
- new layout: the post button and the dark viewer bar use x's colours, including your accent colour.
- settings: the *auto* theme follows x's display setting instead of the system's.

### 0.1.40
- fixed: opening a later photo of a post scrolled visibly through the other photos; the viewer now opens right on the clicked one.

### 0.1.39
- script description mentions the new twitter / x layout; the japanese one no longer mentions tweetdeck.

### 0.1.38
- works on x's redesigned website (being rolled out since november 2026); the old design keeps working.

### 0.1.37
- viewer and download buttons use x's font, matching the settings window and post button.

### 0.1.36
- viewer opens immediately with a loading indicator; the clicked photo loads first. much faster on posts with many photos.
- classic compact viewer bar restored.
- interface text is lower case throughout.
- fixed: mouse wheel over the viewer could scroll the page behind it.

### 0.1.35
- fixed: settings content overlapping the title bar and buttons when *see-through panel* is on.

### 0.1.34
- faster viewer: photos decode in the background and the clicked photo is loaded first.
- loading spinner bundled with the script.

### 0.1.33
- greasy fork no longer shows a donation link to the maintainer; furyu's link stays in credits and settings.

### 0.1.32
- uses `@match` instead of `@include` (https only).

### 0.1.31
- removed the obsolete tweetdeck match.

### 0.1.30
- post button is off by default and shows only an icon unless a label is set. clicking a photo opens the original.

### 0.1.28
- fixed: post button stayed highlighted after closing the viewer.
- new option: see-through settings panel.

### 0.1.27
- on opened posts, the button sits in the action bar next to reply / repost / like.

### 0.1.26
- post button and settings follow x's look (font, colours, switches); settings laid out in two columns.

### 0.1.25
- settings fit on one screen with clearer names; obsolete tweetdeck options hidden.
- lower cpu use: page scans are batched instead of running on every page change.

### 0.1.24
- new settings window with dark / light / auto theme. click outside or press <kbd>esc</kbd> to close.

### 0.1.23
- supports posts with up to 20 photos.

### 0.1.17 – 0.1.22 (coxxs)
- `x.com` support, layout fixes, configurable click actions, `name=orig` url handling.

### ≤ 0.1.16 (furyu)
- original script.

## credits

- **[furyu](https://github.com/furyutei)** — original author (2016–). donations: <https://memo.furyutei.com/about#send_donation>
- **coxxs** — maintained 0.1.17–0.1.22
- **13c37** — current maintainer (0.1.23+)
- new-layout detection follows ideas from [control panel for twitter](https://github.com/insin/control-panel-for-twitter) by jonny buchanan (mit), see [docs/x-new-ui-notes.md](docs/x-new-ui-notes.md)

## license

[mit](LICENSE). original copyright © 2016 furyu; bundled libraries keep their own notices (see the script header).
