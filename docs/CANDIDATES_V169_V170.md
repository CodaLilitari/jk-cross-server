# Candidates v169 and v170 (and native headless JKZone bots)

This page continues [`CANDIDATES_V153_V168.md`](CANDIDATES_V153_V168.md) for the changes promoted to `main` after release 0.7.5 (`3fc478e`), compiled from the repository's commit history, the [changelog](../CHANGELOG.md), and the committed build receipts.

It was compiled on 16 December 2026. **Nothing here was re-run for this documentation pass.** Where a benchmark or test result is quoted, it comes from the commit messages and committed JSON build receipts (`native/v170-stock-build.json`, `web_bots/candidate/unified-v170-wasm.json`, and `native/jkzone-mots-fixes-v170-build.json`).

## Summary

| Milestone | Commit | Date | Change |
|---|---|---|---|
| Candidate v169 + v170 promotion | `c3ca626` | 2026-12-14 | MotS ledge recovery, carbonite magseal awareness, Scout sniper tuning (v169); BGJ No-Force cliff strafe-run jumps and ship-deck drop navigation (v170) across JKWeb WASM and native Linux x86_64 |
| Native `-headless` JKZone launcher | `ed83ead`, `f124144` | 2026-12-15 | `python3 -m bots.jkzone` launcher, local mock lobby (`tests/jkzone_mock_lobby.py`), reproducible `OpenJKDF2-MotS-Fixes` bot patch (`native/candidate/bot-jkzone-mots-fixes-v170.patch`), and build receipt (`native/jkzone-mots-fixes-v170-build.json`) |
| v170 hotfix and 60 Hz headless pacer | `6e972e3` | 2026-12-15 | `Bot_RunJumpUsable` NULL-plan guard under Force Speed, `Bot_Plan` goal bounds check, 60 Hz `SDL_DelayNS` headless pacer, headless 3D/HUD render skip, and `jkzone_rtc` offer-timer underflow fix |
| v170 locomotion QA pass | `2f3efa2` | 2026-12-15 | Inert `SITH_SECTOR_USETHRUST` dry-ground gating, Always-Run corridor/lift retention, closed floor-door phantom-drop rejection and escape, wall-safe rail checks, reactor-pin expiry, and Bespin step/drop fixes across all three v170 targets |
| `HostMod` `ext` and `name` fix | `f1a1f2c` | 2026-12-15 | Base `OpenJKDF2-MotS-Fixes` commit bumped to `e14bd394` so `KIND_MOD` `T_INFO` replies include `"ext"` (`"gob"`/`"goo"`) and `"name"` for JKWeb browser joiners |
| Native JKZone CTF & late-join promotion | `jkzone-bots-v170` `9c2eff30` | 2026-12-16 | Promotes CTF spawn-slot cap preservation (`19781467`), multi-round timer reset / elevated flag-lift nav / Stage-4 late-join looks (`846826e8`), and CTF objective cognizance (`9c2eff30`) into `native/candidate/bot-jkzone-mots-fixes-v170.patch` |

## What is in the tree for Candidate v170

| Target | Patch | Receipt | Packaged artifact |
|---|---|---|---|
| Native dedicated/GNS bot (`shinyquagsire23/OpenJKDF2` `b724b7f5`) | `native/candidate/bot-competitive-v170.patch` | `native/v170-stock-build.json` | `bin/bots-linux-x86_64/jk-bot-competitive` and `native/competitive-relink-linux-x86_64.tar.gz` |
| JKWeb WASM bot (`tristamus/OpenJKDF2` `web-mp` `2bc6a33b`, kit 265) | `web_bots/candidate/unified-v170.patch` (builder `web_bots/candidate/build_unified_v170.py`) | `web_bots/candidate/unified-v170-wasm.json` | `bin/bots-jkweb/openjkdf2.wasm` and `bin/bots-jkweb/openjkdf2.js` |
| Native `-headless` JKZone bot (`CodaLilitari/OpenJKDF2-MotS-Fixes` `feat/jkzone-demo-playlist-watch` `e14bd394`) | `native/candidate/bot-jkzone-mots-fixes-v170.patch` | `native/jkzone-mots-fixes-v170-build.json` | Built from source; no binary is committed in `bin/` |

Verified against the tree on 16 December 2026:
- `bin/bots-jkweb/openjkdf2.wasm` (`4aa07fe8…`) and `bin/bots-jkweb/openjkdf2.js` (`89aaf6ae…`) match `web_bots/candidate/unified-v170-wasm.json`.
- `bin/bots-linux-x86_64/jk-bot-competitive` (`01063a3a…`) and `native/competitive-relink-linux-x86_64.tar.gz` (`68769cd9…`) match `native/v170-stock-build.json`.
- `native/candidate/bot-jkzone-mots-fixes-v170.patch` (`b408c7f7…`) matches `native/jkzone-mots-fixes-v170-build.json`, tracking `jkzone-bots-v170` `9c2eff30` on base `e14bd394` (verified `git apply --check` clean; adds CTF objective cognizance, multi-round timer reset, and Stage-4 late-join fixes on top of the packaged v170 AI).

## Changes by milestone

### Candidate v169 and v170 (`c3ca626`)

Candidate v169 was promoted together with v170 in `c3ca626`.

- **MotS fixes (v169)**: stops MotS bots from hanging on ledges (`jkBotNavigation.inc`, `jkBotMots.inc`); detects blaster-deflecting magseals on carbonite-frozen targets (`Bot_MotsIsMagsealDeflectedWeapon`) so bots switch to non-deflected/melee attacks instead of firing reflected bolts; adds target-acquisition settle, grounded checks, and shot cadence/jitter to Scout Trooper Scope Rifle sniping (`Bot_MotsScopeSettling`).
- **BGJ No-Force cliff and ship navigation (v170)**: accepts continuous downhill cliff/ship runways in `RunJump_Runway`, shifts NF takeoff points up to `0.05u` toward the cliff lip (`plan->hasLaunch` / `plan->launch`), relaxes sloped non-lethal cliff landing and post-landing coast checks in `RunJump_Sweep` while keeping lethal pit/water rejection strict, and prioritizes nearest lip targets (`24.0 - horizontal`). Updates `Bot_GuardGround` and `Bot_ClampCombatMoveAgainstCliff` for planned 2-hop drops, zero-damage dry step-downs (`<= 1.05u`), and HP-gated saber drops (`1.55–2.12u`); hands off cross-canyon melee stare-downs to `Bot_Navigate`; raises JK1 dry drop cap to `1.95u` (`1.25u` horizontal drop arc); lowers the low-ceiling cutoff (`0.27u -> 0.215u`) so `m_boss17.jkl` `Sec 27` connects cleanly.

Commit message: `native/tests/run_v156_unit_tests.py` `15/15` (`-Wall -Wextra -Werror`), `run_sbx_unit_tests.py`, `run_force_jump_ceiling_tests.py`, Python `unittest` 48 passed (3 skipped), Node tests `35/35`, and `scripts/build_release.py --check` `ok=true` (1090 managed files).

### Native `-headless` JKZone bot stack (`ed83ead`, `f124144`)

Adds [`bots/jkzone.py`](../bots/jkzone.py), a launcher that runs native `-headless` `OpenJKDF2-MotS-Fixes` processes directly against a JKZone WebSocket relay and `libdatachannel` WebRTC links without Chromium, Xvfb, or a GPU. It supports `host` and `join`, JK1 and MotS (`-motsCompat`), Free Demo Room (`--demo` / `jk1mpdem.gob`), custom episodes and `-path` mods (`--episode-gob`, `--model-gob`, `--mod-pack`, `--mod-dir`, `--mod-gobs`, `--mod-name`), cross-episode playlists (`--playlist`, `--cycle-maps`), Hit What You See / Classic hit rules, and direct local-disk `navigation_memory.py`. Adds `tests/jkzone_mock_lobby.py` (local mock lobby, `JKF1` spectator feed, and Demo GOB server) and `tests/test_native_jkzone_launcher.py`.

`native/jkzone-mots-fixes-v170-build.json` records the initial 4-bot `JK1MP:m4.jkl` FF Guns comparison before the 60 Hz pacer: native headless averaged `1100.0 MiB` RSS and `230.4%` CPU across 4 processes versus `3609.0 MiB` RSS and `1191.7%` CPU across 20 Chromium/JKWeb processes.

### v170 hotfix, 60 Hz headless pacer, and WebRTC timer fix (`6e972e3`)

- Fixes a NULL-plan dereference in `Bot_RunJumpUsable` when Force Speed is active (`extraSpeed > 0.01f`) and adds explicit `Bot_Plan` goal bounds checking (`TestV170RunJumpNullSafety`, `run_v156_unit_tests.py` `16/16`).
- Skips 3D scene/HUD rendering in `jkGame_Update()` when `Main_bHeadless && !stdCapture_IsActive()` (keeping palette fades and POV puppet updates), raises headless bot `jkPlayer_fpslimit` from `30` to `60`, and paces `Window_Main_Loop()` / `Window_MessageLoop()` on a monotonic 60 Hz `SDL_DelayNS` deadline (`Window_HeadlessBotPace()`).
- Fixes a 64-bit unsigned underflow in `jkzone_rtc.cpp` offer-timeout tracking so joiner WebRTC offers no longer abort immediately and fall back to the lobby relay.

Receipt (`native/jkzone-mots-fixes-v170-build.json`, 4 bots on `jk1mpdem:m4.jkl` NF Guns): total 4-bot CPU fell from `230.4%` to `26.7%` (8.6× lower), mean RSS `1079.7 MiB`, steady `0.017 s` frame cadence (`60 Hz`), `0` initial WebRTC timeouts, `0` half-speed `motion_step`s, and `0` clock-reset `motion_warp`s.

### v170 locomotion QA pass (`2f3efa2`)

Fixes six locomotion issues audited from 60 Hz Demo Bespin NF/FF live logs and syncs them across all three v170 targets (`0`-byte AI drift across 40 `src/AI/*` files, `0` AI warnings):
1. Treats inert `SITH_SECTOR_USETHRUST` sectors (`thrust == (0,0,0)`) as dry ground via `Bot_SectorHasActiveThrust` / `Bot_SectorUnstable` / `Bot_SectorNonDryGround` while keeping active thrust (`>= 0.1 JKU/s`) guarded (`TestV170InertUseThrustDryGround`, `run_v156_unit_tests.py` `17/17`).
2. Smooths forward `leg_axis`/`leg_square` Always-Run merge (`squareUntil` `1.0 s -> 0.25 s`), keeps Always-Run on stationary lift board/exit, exempts safe upward jump/runjump edges in `Bot_BrakeAhead`, and widens `Bot_Move` sidesteps.
3. Rejects phantom `BOT_ROUTE_DROP` edges through closed horizontal floor doors and enables floor-door `Bot_DeadEnd` escape (`sec 19` confinements `150 -> 0`).
4. Adds wall-safe `Bot_WallBetween` in `Bot_BridgeRailClear`, tightens curved-walkway rail lookahead, and defers one-sided `0.26u` balcony shoulders to `0.14u` `dropEdge` in `Bot_GuardGround`.
5. Adds wall LOS checks and `12 s` stale joiner `cel` expiry in `Bot_ReactorHoldSafe`/`Bot_ReactorTrapLive` (`sec 151/152` pins `207.9 s -> 0.0 s`).
6. Raises step-up climb assist to `0.34u` (`sec 15`) and non-MotS drop arc to `2.05u` with static-fixture `Bot_DeadEnd` jump (`sec 102 -> sec 3`).

Receipt (`native/jkzone-mots-fixes-v170-build.json`, 95 s Demo Bespin `jk1mpdem:m4.jkl`): NF Guns `RUN` `52.0% -> 73.8%` (`want` `66.9% -> 86.0%`), FF Guns `RUN` `35.3% -> 67.4%` (`want` `65.7% -> 83.7%`), `0` pit/bridge falls in both modes, steady `dt = 0.017 s`, `~28.4%` CPU per 4-bot room.

### `HostMod` `ext` and `name` fix for JKWeb browser joiners (`f1a1f2c`)

Bumps `native/jkzone-mots-fixes-v170-build.json` to `CodaLilitari/OpenJKDF2-MotS-Fixes` `feat/jkzone-demo-playlist-watch` commit `e14bd394` (`jkzone_demo_playlist_test` `83/83`). `xfer::HostMod()` now emits `"ext"` (`"gob"` for JK1, `"goo"` for MotS) and `"name"` in `KIND_MOD` `T_INFO` replies so JKWeb browser joiners no longer mistake native-hosted JK1 mods for Mysteries of the Sith.

### Native JKZone CTF spawn-slot, late-join looks, and CTF objective cognizance (`9c2eff30`)

Promotes three `OpenJKDF2-MotS-Fixes` `jkzone-bots-v170` commits (`19781467`, `846826e8`, `9c2eff30`) into `native/candidate/bot-jkzone-mots-fixes-v170.patch` on base `e14bd394`:
- Preserves `jkPlayer_maxPlayers` across room-cap enforcement so CTF joiners never spawn outside the team start room (`19781467`).
- Fixes multi-round bot timer reset, elevated CTF flag/lift navigation, and Stage-4 late-join player looks (`846826e8`).
- Improves CTF objective cognizance with dedicated base defense, carrier cutoff intercepts, and urgent flag runs (`9c2eff30`).

Verified on 16 December 2026: `git apply --check` clean on `e14bd394`, `jkzone_demo_playlist_test` `99/99`, `ctf_spawn_slot_test` `486/486`, `late_join_looks_test` `14/14` invariants + `26/26` runtime, `jkzone_hitcheck_test` `437/437`, `jkzone_playout_test` `80/80`, `jkzone_feed_test` `129/129`, `run_v156_unit_tests.py` `17/17`, `run_sbx_unit_tests.py`, and `run_force_jump_ceiling_tests.py`.

## What this record does not include

- Raw match logs or `qa/*.json` match receipts for v169 or v170 (only the build and benchmark summaries recorded in the JSON build receipts).
- A re-run of [`MAP_PLAY_COVERAGE.md`](MAP_PLAY_COVERAGE.md) or [`QUALIFICATION.md`](QUALIFICATION.md) on the v170 engines.
- Rebuilding the packaged `bin/bots-linux-x86_64/jk-bot-competitive` and `bin/bots-jkweb/openjkdf2.wasm` binaries with the `9c2eff30` CTF objective cognizance additions (those currently live in `native/candidate/bot-jkzone-mots-fixes-v170.patch`).
