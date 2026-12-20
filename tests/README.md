# tests

release checks: the userscript runs on simulated x.com pages in headless chromium, for the old design (`fixture.html`) and the redesigned website (`fixture_new.html`). photos are served locally, no real x traffic.

```
pip install -r tests/requirements.txt
python -m playwright install chromium
python tests/suite.py
```

`python tests/suite.py path/to/other.user.js` runs the checks against another copy of the script, e.g. the one on `main`, to see whether a check catches a bug.

covers: viewer opening and loading order, the redesigned website (photo clicks, quoted posts, photo carousel and dragging it, post button, key v, status pages, detection, x's theme and accent colours), format fallback for downloads / zip, keyboard shortcuts, copying a photo, scrolling, dark / light mode, new-tab mode, japanese ui, settings window layout, lower-case text, fonts, and page errors.

section n checks the **scripts** entry in x's left nav (`nav_fixture.html`, both layouts): one copy of x's more with a gear right above it, settings opening at once with one script, the shared menu with two, closing, x re-rendering its nav, and no second entry.
