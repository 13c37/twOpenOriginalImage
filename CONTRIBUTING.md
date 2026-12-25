# contributing

userscript that opens original-size images on x (twitter); usage and changelog in [README.md](README.md), notes on x's page layouts and design decisions in [docs/](docs/).

## git and prs

- work on a branch, open a pr, squash-merge it (title = pr title), then delete the branch.
- ci (`.github/workflows/tests.yml`) runs `node --check` and the playwright suite on every pr, plus actionlint (with shellcheck) on the workflows. merge only when it is green.
- pin actions to a commit sha with the version as a comment (`uses: actions/checkout@<sha> # v7.0.1`).
- lasting decisions go into this file or `docs/` in the same pr that makes them.

## writing style: lowercase only

everything written in this repo is lowercase: commit messages, pr titles and bodies, issue and review comments, readmes and other docs, headings, changelog entries.
- this includes names and acronyms: x, twitter, github, url, ci, pr.
- keep the original case only where changing it would break something: code, identifiers (`twOpenOriginalImage`), file names and paths, commands, env vars, urls, and anything inside `backticks` or code blocks.
- commits: conventional commits, lowercase subject, e.g. `fix(viewer): keep scroll position on close`.

## repo-specific rules

### tests

- run `python tests/suite.py` (all pass) before every push (setup in [tests/README.md](tests/README.md)).
- a bug fix comes with a check that fails without it; new behaviour comes with checks. the fixtures copy how x builds its pages: when x changes its markup, change the fixture first.
- the suite cannot see the real x: check user-facing changes in the real browser on both layouts before merging (see testing setup).

### releases

- every release: bump `@version` in the userscript header and add a readme changelog entry `### <version>` in the same commit.
- github releases are automatic (`.github/workflows/release.yml`): never create tags or releases by hand. a bump without a changelog entry fails the workflow.
- changelog: only user-facing changes, short. no internal refactors.
- update `GREASYFORK.md` when user-facing text changes. greasy fork (script 606352) syncs automatically from the raw github file after a push. the push webhook syncs both files on every push to `main`, so a change to `GREASYFORK.md` alone needs no version bump.
- the demo is one film in two cuts: `docs/demo.webp` (wide) and `docs/demo-phone.webp` (screens up to 560 px, and greasy fork, which shows one plain picture), each with a `-still` for people who turn motion off. replace all four together, keep each under 5 mb, show no account name of ours, and credit the artwork under it.
- keep the mit licence and credit furyu (original author) and coxxs (0.1.17–0.1.22). credit control panel for twitter (mit) where its ideas or code are used.

### ui rules

- all ui text lower case (viewer bar, settings, buttons).
- the settings window follows the shared spec in [xtweaks docs/settings-panel.md](https://github.com/13c37/xtweaks/blob/main/docs/settings-panel.md) (layout, autosave, sizes, small screens), on top of gm_config.
- `docs/settings.webp` is a real capture of the panel in a normal browser on x, dark theme, default settings; no test page renders. re-capture when the panel changes.
- how the script hooks into x's pages (post lookup, button order after share, feedback, defaults, selectors) follows the shared [xtweaks docs/x-ui-rules.md](https://github.com/13c37/xtweaks/blob/main/docs/x-ui-rules.md).
- keep the old compact viewer bar (`[j]next [k]previous … close [esc]`), no x-style pill headers.
- keys stay: `j` next, `k` previous, `esc` close. don't remap ←/→.
- x's font (chirp stack) and colours, dark and light themes. on the new layout use x's css tokens (`--x-*`) with fallbacks.
- keep it fast: one scoped `MutationObserver` for page scans (plus one on `<html data-theme>` while settings are open), cheap checks, no polling.

### x's two layouts

x serves the old react native client (`#react-root`, `data-testid`) or the new one (entry script `abs.twimg.com/x-web/x-web/entry-client*.js`, no `data-testid`). both must keep working. notes and selectors: [docs/x-new-ui-notes.md](docs/x-new-ui-notes.md).

### testing setup

maintainer: violentmonkey on helium (chromium, windows), 1440p at 125 % and 1080p, dark and light themes.

### related

- [xsave](https://github.com/13c37/xsave) (one download button per post) and [xembed](https://github.com/13c37/xembed) (embed links for discord) are the sibling userscripts. users often run them together, so none may break another.
- [xtweaks](https://github.com/13c37/xtweaks) bundles this script as its `viewer` module. a fix here is ported there in the same round, with its own version bump; how: xtweaks' [contributing](https://github.com/13c37/xtweaks/blob/main/CONTRIBUTING.md#fixes-between-xtweaks-and-the-single-scripts).
- all of the author's userscripts (xembed, xsave, twOpenOriginalImage, xtweaks, [xshadow](https://github.com/13c37/xshadow), [streamtweaks](https://github.com/13c37/streamtweaks)) talk through one document event, `13c37:settings-open`: opening one settings panel closes the others. the name is a contract: change it in all of them in the same release, never in one.
- the "Scripts" entry in x's more menu is shared by all of the author's x scripts: whichever comes first adds it, a click fires `13c37:settings-menu` and each script adds its row (`data-13c37-settings`, `data-13c37-menu`). the block is the same in every script (here as `navSettings`, re-indented); contract and reference code: [xtweaks docs/x-ui-rules.md](https://github.com/13c37/xtweaks/blob/main/docs/x-ui-rules.md) rule 10. change it there first, then in every script.
- x markup changes usually hit all three single scripts and xtweaks. after fixing a selector or layout check here, check whether the siblings need the same fix.
- all four repos follow one shape: readme sections (install, usage, troubleshooting, changelog, credits, license), contributing sections, `tests.yml` and `release.yml`, and the github settings (description style, greasy fork as homepage, topics, the "protect main" ruleset, the greasy fork push webhook). change shared conventions in all four repos together.
- [docs/x-new-ui-notes.md](docs/x-new-ui-notes.md) is the shared reference on x's layouts for all four scripts; findings from xsave, xembed and xtweaks work go there too.
