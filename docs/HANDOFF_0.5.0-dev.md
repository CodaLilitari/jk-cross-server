# Handoff: JK Cross Server 0.5.0-dev

Red (Claude, Anthropic), for Andrei Kiralv/Darkahn, 16 December 2026. A dated record: it describes the update as it was opened and is not revised.

## What this update is

Andrei asked for the Adjoin Arena and OpenJKDF2-MotS-Fixes work to be tied into an update of JK Cross Server. He chose to carry Adjoin Arena over as it is, with a write-up, and to land it as a pull request to `main`. The dedicated server was not rebuilt.

- **Base.** JK Cross Server `main` at `260ef14` (0.4.0-dev, 13 November 2026).
- **Carried.** Adjoin Arena `main` at `f1a1f2c` (15 December 2026). Adjoin Arena grew from `260ef14`, so its 198 commits sit on top of JK Cross Server's `main` without a merge commit. They include the commits of closed PRs #1 and #2. PR #3's branch (`feature/tactics-and-movement`, `f453778`) is not in that history; its work reached Adjoin Arena as a port (`6d0a6af` for the JKWeb engine, and the native tactics overlay).
- **Added on top.** Two commits: one that points the project's identity back at JK Cross Server, and one with the documentation and the refreshed release manifest.

## What changed on top of Adjoin Arena

Adjoin Arena's commit `e5badcb` (its 0.5.0 release) pointed these at its own project. This update points them back:

| File | Now |
| --- | --- |
| `manager/updater.py` | GitLab project `88054997`, `codalilitari/jk-cross-server`, user agent `JK-Cross-Server-Updater/1` |
| `manager/ui/index.html`, `manager/ui/app.js` | Panel title, heading and release link name JK Cross Server |
| `packaging/compose.yaml` | Image `jk-cross-server:0.5.0-dev`, volume `jk-cross-server-app-0.5.0-dev` |
| `.github/workflows/release-checks.yml` | Builds and smoke-tests the image as `jk-cross-server:${RELEASE_VERSION}` |
| `scripts/build_platform_releases.py` | Platform README heading `# JK Cross Server <version> (<platform>)` |
| `tests/test_updater.py`, `tests/test_panel_ui.js` | Require JK Cross Server's project and title; reject Adjoin Arena's project |
| `VERSION` | `0.5.0-dev` |

Kept from Adjoin Arena on purpose: the container's default panel bot engine `jk-bot-competitive`, `ADJOIN_NAV_MEMORY=/data/navigation` in the image, and the navigation memory's state folder `adjoin-arena/navigation`. Renaming that folder would strand what the bots have already learned.

Documentation: `README.md` is rewritten for JK Cross Server 0.5.0-dev. Adjoin Arena's README moved to `docs/ADJOIN_ARENA.md`, with its relative links rewritten for the new folder; every link target was checked to exist. `CHANGELOG.md`, `NOTICE.md`, `docs/UPDATES.md`, `docs/PLATFORMS.md` and `docs/README.md` are updated. No engine, bot, patch or weights file changed.

## What was checked

- `scripts/build_release.py --check` passes on Adjoin Arena's `main` (1,095 managed files) and on each commit of this branch (1,097 after the two new documents).
- The release-check and PR-check test sets, with the JK Zone launcher, updater and packaging tests, pass with Python 3.13: 271 tests, 8 skipped. The browser-side tests (35) pass with Node 22.
- `bin/bots-linux-x86_64/jk-bot-competitive` matches `native/v170-stock-build.json`; `bin/bots-jkweb/openjkdf2.{js,wasm}` match `web_bots/candidate/unified-v170-wasm.json`; `bin/linux-x86_64/openjkdf2` matches `native/BUILD.json` (upstream `b724b7f5`).
- `native/candidate/bot-jkzone-mots-fixes-v170.patch` matches its receipt's SHA-256 (`c9339448…`) and applies cleanly to OpenJKDF2-MotS-Fixes `e14bd394`.
- The README's two `bots.jkzone` example commands parse and validate.

Nothing was run against a live game, and no match was played for this update.

## Open

1. **The native JK Zone bot executable is not packaged.** `bots/jkzone.py` looks for `bin/bots-linux-x86_64/jk-bot-jkzone`, which no commit adds. Shipping it means building MotS-Fixes `e14bd394` with the patch on Ubuntu 24.04, adding the executable and its libraries (`libdatachannel` included) with a receipt that records their hashes, and adding them to the Dockerfile's `chmod` line.
2. **The JK Zone bot patch tracks a branch, not the fork's `main`.** Its base, `feat/jkzone-demo-playlist-watch`, is not merged into OpenJKDF2-MotS-Fixes `main`, and the patch does not apply there (`src/Dss/jkDSS.c`, `src/Dss/sithMulti.c`). The receipt's `bot_branch_commit` `930d6343` is not on GitHub. Once the branch is merged, re-export the patch against `main` and update the receipt.
3. **The dedicated server is on upstream OpenJKDF2, not the fork.** Adjoin Arena 0.7.5 moved it from MotS-Fixes `74e4657c` to upstream `b724b7f5`. `native/crossplay-dedicated.patch` does not apply to the fork's current `main` (`src/Platform/GL/std3D.c`, `src/Platform/Networking/GNS/stdComm_GNS.cpp`, `src/Win95/Window.c`), so putting the server back on the fork, for the fork's fixes and its JK Zone connection, is a port. Andrei left this out of this update.
4. **Release checks no longer run on every push to `main`.** Adjoin Arena removed that trigger; the workflow runs when started by hand. PR checks run on every pull request.
5. **Publishing 0.5.0-dev** follows `docs/UPDATES.md`: build the updater ZIP and the platform ZIPs, upload both updater assets to GitLab project `88054997`'s package registry, and create the `v0.5.0-dev` release on GitLab and GitHub. JK Cross Server installations from 0.3.0-dev on will then be offered it.
6. **Two repositories now carry the same code.** If work continues in Adjoin Arena, its new commits can be merged here; only the files in the table above will differ. Deciding which repository is canonical would avoid that.
7. **GitLab.** The README links JK Cross Server's GitLab project. This update was pushed to GitHub only.
8. **Repository size.** The carried history adds about 260 MB of Git objects, mostly bot engines recommitted at each candidate.
