**maintained continuation of furyu's *twitter 原寸びゅー* (twitter view original images)**, which was discontinued and removed. earlier forks (coxxs) are no longer updated for x's changes.

<img src="https://raw.githubusercontent.com/13c37/twOpenOriginalImage/main/docs/demo-phone.webp" alt="demo: a click opens a photo from a post, s makes it larger twice, scrolling moves through it at original size, esc goes back to the post" width="640">

<sub>demo artwork: @hex_termina</sub>

**works on the new twitter / x layout** (the redesign rolling out since november 2026) **and the old one.** the script detects which one you have on every page load, nothing to set up.

### what's new compared to older versions
- works with posts that have **up to 20 photos** (older versions only picked up ~6)
- viewer opens instantly with a loading indicator
- redesigned settings: dark / light / auto theme, changes save as you make them
- optional post button that matches x's own icons (off by default)
- lighter on the page: batched scans instead of running on every dom change

### usage
- **click** a photo → all originals on one page
- **alt + click** → one image per page
- **shift + click** → download the selected image
- **drag** a photo carousel with the mouse → flip through it (new layout)
- in the viewer: **j** / **k** next / previous · **d** download · **z** zip · **c** copy · **s** size · **b** background · **esc** close
- settings: **scripts** in x's more menu (or the userscript manager menu → **settings**); under *where* switch the viewer on or off for the timeline, post pages, media tab and direct messages

### related
- [xsave](https://greasyfork.org/en/scripts/610085-xsave): one download button per post for photos, videos and gifs.
- [xembed](https://greasyfork.org/en/scripts/610190-xembed): copy post links as embed links (vxtwitter, fixupx or your own domain) for discord.
- [xtweaks](https://greasyfork.org/en/scripts/610378-xtweaks): all three in one script, with a switch each.

the settings panels close each other.

### credits
original author: **furyu** ([website](https://memo.furyutei.com/) · [support furyu](https://memo.furyutei.com/about#send_donation)). versions 0.1.17–0.1.22 by coxxs. maintained by 13c37.

source & bug reports: [github.com/13c37/twOpenOriginalImage](https://github.com/13c37/twOpenOriginalImage)
