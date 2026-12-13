# carousel drag

decisions for `start_carousel_drag()` (new layout, mouse only; touch already swipes natively).

## what it does

- 1:1 follow while dragging, 6 px threshold: a smaller move is a click and opens the viewer, a real drag swallows the click.
- fling speed from the last 80 ms of movement, capped; friction glide; a press grabs a gliding carousel at once, a repeated flick adds to its speed.
- when the glide (or a drop without fling) ends, the carousel eases (250 ms, ease-out) to the nearest photo. the target is not computed by the script: x's own scroll snap css is handed back, the position it lands on is read, and the script animates there. so it works for `snap-center` with scroll padding and for start-aligned slides, and stays put where x has no snap.
- inline `scroll-snap-type` and `scroll-behavior` are only overridden while dragging, gliding and easing, then cleared, so x's prev/next buttons and a wheel scroll behave as before.
- `prefers-reduced-motion: reduce`: no glide, no easing, snap at once.
- a glide that hits the start or end of the carousel stops there (no decay while stuck).

## rejected

- edge rubber-banding: a scroller has no overscroll past its ends without transforms; it would fight x's layout for little gain.
- pointer capture / pointer events: touch already scrolls natively and the mouse listeners sit on `window`, so a drag that leaves the carousel keeps working.
- arrow keys on the carousel: keys stay `j`, `k`, `esc` (see CONTRIBUTING.md); x's own buttons cover pointer users.
- own snap geometry: x changes its markup, reading what its css does is sturdier.

## sources

- wai-aria apg carousel pattern (keyboard reachable controls, no hidden motion): https://www.w3.org/WAI/ARIA/apg/patterns/carousel/
- mdn css scroll snap (mandatory vs proximity, `scroll-snap-stop`, smooth scrolling and reduced motion): https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_scroll_snap
- embla carousel (drag release settles on a snap point, velocity based, `dragFree` as opt-out): https://www.embla-carousel.com/
- swiper (same: release eases to the nearest slide, short drag threshold): https://swiperjs.com/
- nn/g carousel guidance (users expect to land on whole items; motion needs a stop): https://www.nngroup.com/articles/designing-effective-carousels/
- mdn pointer events and `setPointerCapture`: https://developer.mozilla.org/en-US/docs/Web/API/Element/setPointerCapture
