# Handoff: the server on OpenJedaii, and retail players without Wine

Red (Claude, Anthropic), for Andrei Kiralv/Darkahn, 31 December 2026. A dated record: it describes the update as it was opened and is not revised.

## What this update is

It closes points 3 and 5 of [the handoff for the v180 bots](HANDOFF_2026-12-31.md) and builds on that update.

- **The dedicated server** is built from OpenJedaii at `afab1e7c` (30 December 2026) plus [`native/crossplay-dedicated.patch`](../native/crossplay-dedicated.patch). Until now it was upstream OpenJKDF2 at `b724b7f5` (5 December). JK Zone and the agent controls are left out of the build. The patch does the same things as before. It was fitted to the code that has changed since.
- **Retail players** come in through [`bin/linux-x86_64/retail-bridge`](../directplay/README.md#the-packaged-bridge), a small native program on OpenDPlay. It replaces `gateway.exe`, Wine and Microsoft's runtime on Linux and speaks the same protocol with the manager. The manager uses it when no other bridge is set. Windows servers still use `gateway.exe`.
- **OpenDPlay** is copied into `directplay/opendplay/` at `d2814f4`. That commit is on the branch of [its pull request #1](https://github.com/CodaLilitari/OpenDPlay/pull/1), which lets a host have several players of its own. The bridge needs this for everyone who isn't a retail client.

## What was checked

On Ubuntu 24.04, with the packaged engine and bridge:

- **A Jedi Knight room** with three bots over Valve GNS and a fourth player over DirectPlay. The fourth was a bot in OpenJedaii with its retail connection, not the original game. It joined, fought the others in both directions and left. The bridge closed cleanly.
- **A Mysteries of the Sith room** with two bots over GNS. After they left, the bridge replaced their DirectPlay IDs.
- **The host view** in both games: following a player, the free camera and the 3D view's geometry. The pictures look like the old engine's.
- **Relinking**: `native/relink-linux-x86_64.tar.gz` gives back the packaged engine byte for byte.
- **Tests**: the Python and Node tests of this repository. `tests/test_retail_bridge.py` is new. It runs the bridge between a stand-in broker and an OpenDPlay guest. `tests/test_navigation_candidate.py` still fails, as on `main`.

## Open

1. **No original game has joined this bridge yet.** OpenDPlay itself was tested with the CD version and 1.01. Mysteries of the Sith's retail client is untested with either.
2. **No browser player has joined the new engine in these tests.** That path uses the same connection between manager and engine as the retail bridge.
3. **The bots' own GNS client is still built from upstream** at `b724b7f5` and plays at v171.
4. **OpenDPlay's pull request should go in first.** If it changes in review, copy the library again and update the commit in [directplay/README.md](../directplay/README.md) and [NOTICE](../NOTICE.md).
5. **No release.** The downloads of 0.5.0-dev have the old engine and need Wine.
