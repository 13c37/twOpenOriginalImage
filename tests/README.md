# tests

release checks: the userscript runs on simulated x.com pages in headless chromium, for the old design (`fixture.html`) and the redesigned website (`fixture_new.html`). photos are served locally, no real x traffic.

```
pip install -r tests/requirements.txt
python -m playwright install chromium
python tests/suite.py
```

`python tests/suite.py path/to/other.user.js` runs the checks against another copy of the script, e.g. the one on `main`, to see whether a check catches a bug.

the suite is a list of sections (`@section` functions), each with its own browser, so they run in any order. `--part 2/4` runs every 4th section starting with the 2nd; ci runs the four parts side by side, and a new section lands in one of them by itself.

wait for what should happen (`until`, `still`, `quiet`, `moved` at the top of the suite), not for a fixed time. a fixed wait is right only where the check is that nothing happens (no viewer after ctrl + click) or where the time itself is tested.

covers: viewer opening and loading order, the redesigned website (photo clicks, quoted posts, photo carousel and dragging it, post button, key v, status pages, detection, x's theme and accent colours), format fallback for downloads / zip, keyboard shortcuts, copying a photo, scrolling, dark / light mode, new-tab mode, japanese ui, settings window layout, lower-case text, fonts, and page errors.

section n checks the **scripts** entry in x's more menu (`nav_fixture.html`, both layouts): one copy of x's settings row right above it with its own icon and no link, x's menu closing, settings opening at once with one script, the shared list with two where x's menu was, arrow keys in both, closing, x re-rendering its rows, and an older script's nav entry staying hidden.
