# contributing

userscript that opens original-size images on x (twitter); usage and changelog in [README.md](README.md), notes on x's page layouts and design decisions in [docs/](docs/).

## git and prs

- work on a branch, open a pr, squash-merge it once ci is green (title = pr title), then delete the branch.
- lasting decisions go into this file or `docs/` in the same pr that makes them.

## writing style: lowercase only

everything written in this repo is lowercase: commit messages, pr titles and bodies, issue and review comments, readmes and other docs, headings, changelog entries.
- this includes names and acronyms: x, twitter, github, url, ci, pr.
- keep the original case only where changing it would break something: code, identifiers (`twOpenOriginalImage`), file names and paths, commands, env vars, urls, and anything inside `backticks` or code blocks.
- commits: conventional commits, lowercase subject, e.g. `fix(viewer): keep scroll position on close`.

## repo-specific rules

### releases

- every release: bump `@version` in the userscript header and add a readme changelog entry `### <version>` in the same commit.
- github releases are automatic: never create tags or releases by hand. on every push to main that touches the script, `.github/workflows/release.yml` reads `@version` and, if tag `v<version>` doesn't exist yet, creates it plus a release titled `<version>` with the readme changelog entry as notes and `twOpenOriginalImage.user.js` attached. a push without a version bump releases nothing; a bump without a changelog entry fails the workflow.
- changelog: only user-facing changes, short. no internal refactors.
- run `python tests/suite.py` (all pass) before every push; check new-layout changes in the real browser too. ci runs the same suite on every pr.
- ci also runs `actionlint` (with shellcheck) on `.github/workflows/`; keep it clean when you change a workflow.
- update `GREASYFORK.md` when user-facing text changes. greasy fork (script 606352) syncs automatically from the raw github file after a push.
- keep the mit licence and credit furyu (original author) and coxxs (0.1.17–0.1.22). credit control panel for twitter (mit) where its ideas or code are used.

### ui rules

- all ui text lower case (viewer bar, settings, buttons).
- keep the old compact viewer bar (`[j]next [k]previous … close [esc]`), no x-style pill headers.
- keys stay: `j` next, `k` previous, `esc` close. don't remap ←/→.
- x's font (chirp stack) and colours, dark and light themes. on the new layout use x's css tokens (`--x-*`) with fallbacks.
- all settings on one screen.
- keep it fast: one scoped `MutationObserver`, cheap checks, no polling.

### x's two layouts

x serves the old react native client (`#react-root`, `data-testid`) or the new one (`<html data-app-version>`, entry script `abs.twimg.com/x-web/x-web/entry-client*.js`, no `data-testid`). both must keep working. notes and selectors: [docs/x-new-ui-notes.md](docs/x-new-ui-notes.md).

### testing setup

maintainer: violentmonkey on helium (chromium, windows), 1440p at 125 % and 1080p, dark and light themes.
