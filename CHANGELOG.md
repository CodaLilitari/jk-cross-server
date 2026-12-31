# Changes

## Unreleased

### The server on OpenJedaii, and retail players without Wine

- Build the dedicated server from OpenJedaii as of 30 December 2026 instead of upstream OpenJKDF2 from 5 December. It gets the fork's fixes for saber hits, movement, MotS object messages and join slots. Clients and protocols stay the same.
- Bring original Jedi Knight clients in without Wine or Microsoft's DirectPlay. The new [retail bridge](directplay/README.md#the-packaged-bridge) speaks their protocol through [OpenDPlay](https://github.com/CodaLilitari/OpenDPlay) and is used unless another one is set. Ticking **Retail DirectPlay** is enough on Linux. `gateway.exe` still works through Wine.

### Adjoin Arena's bots, up to Candidate v180

- Merge Adjoin Arena's bot work since `07f5186` with its history. Cross Server keeps its own version number, updater feed, names and optional browser client. [Handoff note](docs/HANDOFF_2026-12-31.md)
- Include the Linux client for JK Zone bots. Until now it had to be built from the fork by hand. The Docker image marks it executable.

- Build the Linux JKZone bot on current OpenJedaii, the fork formerly called OpenJKDF2-MotS-Fixes. [v180](docs/CANDIDATE_V180.md) follows its `main` as of 30 December 2026, 118 commits after v179's base, and plays with v179's controller. Bots get the fork's fixes since then, among them saber hits that no longer pass through a target on a quick cut. They still share rooms with v179 bots and OpenJedaii players.

- Replace the client's base commit and twelve patches with [one patch](native/candidate/bot-openjedaii-v180.patch) and [one build command](native/README.md#native-headless-jkzone-build-openjedaii).

- Ask for `--public-room` however the JediKnight.Zone address is written. A trailing slash, capitals or an explicit port used to skip the native launcher's question. The launcher also no longer needs `os.sysconf` or process groups, so it can drive a Windows build of the bot engine. No Windows engine ships here yet. Both Windows fixes come from the community JKZone Bot Launcher.

- Update the Linux JKZone bot to [v179](docs/CANDIDATE_V179.md). With the ManoWar 2 rules on Jedi Knight, bots now cross large maps by jetpack to reach each other. They plan around walls, open doors and hatches on the way, and land before the fuel runs out. On Purgatory four bots now score about six kills a minute instead of one every two minutes.

- Native JKZone bots keep hunting opponents who have [respawned](docs/CANDIDATE_V179.md#opponents-after-a-respawn), and never spring a trap on a teammate who has. In CTF they [leave their own flag](docs/CANDIDATE_V179.md#ctf) unless an opponent is closer to it than to the other base.

- Keep the native JKZone spectator feed tied to the current room. Reconnecting spectators can request the same map or mod while an old upload winds down. Verbose logs now omit incoming lobby command arguments to protect seat keys and feed tokens.

- Teach the native JKZone bots to leave the graves and pool on supported versions of SM Sith Lord’s Purgatory. The [v178 controller update](docs/CANDIDATE_V178.md#purgatory-and-manowar-combat) also improves jetpack steering, weapon selection and targeting in ManoWar.

- Speed up the native JKZone host’s spectator map and mod uploads with per-block lossless compression and up to two connections sharing one [configurable upload rate](bots/README.md#native-headless-jkzone-launcher-botsjkzone).

- Update the Linux JKZone bot to [v178](docs/CANDIDATE_V178.md). ManoWar 2 and 3 get fuel-aware jetpack controls, team deathmatch and objective mode checks. ManoWar 3 also supports friendly hunters and short zero-gravity bursts. The host checks the selected maps against the rules before starting a room.

- Default native and JKWeb bots to [Elite difficulty](bots/README.md#bot-difficulty). Scout Trooper alone uses Standard to limit his sniping. Custom profiles that omit `force_style` now get `competitive`.

- Native Linux JKZone v174 improves Maul staff defense against Maul and Sariss, and Boc duals against Academy duals. Long sabers keep the v173 spacing and guard. A private [paired training runner and results](docs/CANDIDATE_V174.md) compare controllers from the same start.

- Native Linux JKZone v173 improves short-range SBX combat for Boc duals and the Maul staff against long sabers. Both can step inside for a standing hook kick. The guard also tracks both ends of selected opposing weapons. See [the matchup results](docs/CANDIDATE_V173.md).

- Native Linux JKZone v172 improves Boc dual and Maul staff guards against a long saber. It circles at Grip range on safe ground and saves Force for Grip. See [the tests and limits](docs/CANDIDATE_V172.md).
- Add controlled SBX exchange drills and paired scoring tools to the native engine patch. The practice overlay stays separate from the packaged client.

### Candidate v171 (Adjoin Arena 0.8.0, 19 December 2026)

- Ship the Linux x86-64 native JKZone bot and its relay/direct dependencies alongside the updated stock GNS and JKWeb bots. The JKZone patch follows OpenJKDF2-MotS-Fixes main at 12d43b06.
- Refresh headless saber collision poses, respect weapon cooldowns and improve Jan’s patrol recovery, staff attacks, short reverse attacks and Grip spacing.
- Equip T800 with two red Boc sabers in dual-capable SBX, retaining the single fallback. Preserve Academy flurry timing and explicit loadouts.
- Add private accelerated training and a roster verification pass to the JKZone source patch. See [Candidate v171](docs/CANDIDATE_V171.md) for the measured effects and remaining problems.

## 0.5.0-dev (2026-12-16) — Adjoin Arena's bots and native JK Zone bots on OpenJKDF2-MotS-Fixes

### What this update brings to JK Cross Server

- Carry Adjoin Arena's `main` through `07f5186` (`f1a1f2c` carried initially, then `d060c95` and `07f5186` merged with history preserved) into JK Cross Server. Adjoin Arena grew from this repository's `main` at `260ef14` (0.4.0-dev), so all 200 commits carry over: the competitive bot foundation and adaptive player (closed PRs #1 and #2, by their commits), Red's tactics and movement (closed PR #3, by its port into the bot engines), Candidates up to v170, the [`docs/CANDIDATES_V169_V170.md`](docs/CANDIDATES_V169_V170.md) record, and the promoted `9c2eff30` CTF objective cognizance / spawn-slot cap / Stage-4 late-join fixes in `native/candidate/bot-jkzone-mots-fixes-v170.patch` (`b408c7f7…`).
- The sections from 0.5.0 to 0.7.5 below are Adjoin Arena releases, published from this code between 25 November and 7 December 2026. JK Cross Server's own releases are 0.4.0-dev and earlier.
- Point the release updater back at JK Cross Server (GitLab project `88054997`, user agent `JK-Cross-Server-Updater/1`), with the panel's title and release link, the Compose image and volume names, the release-check image tag and the platform README heading. Installations of Adjoin Arena keep its feed. The updater test now requires JK Cross Server's project and rejects Adjoin Arena's.
- Set `VERSION` to `0.5.0-dev`.
- Rewrite the [README](README.md) for JK Cross Server 0.5.0-dev: what's new, which source each engine is built from, the `v0.5.0-dev` downloads, and [native JK Zone bots](README.md#native-jk-zone-bots). Adjoin Arena's README moves to [docs/ADJOIN_ARENA.md](docs/ADJOIN_ARENA.md) with its links rewritten. [UPDATES](docs/UPDATES.md), [PLATFORMS](docs/PLATFORMS.md), [NOTICE](NOTICE.md), [web_gateway/README.md](web_gateway/README.md), [web_bots/README.md](web_bots/README.md), and the [documentation guide](docs/README.md) follow, and a [handoff note](docs/HANDOFF_0.5.0-dev.md) records the initial update snapshot.
- Make the legacy `cloudflare-38` browser client fetch optional in `web_gateway/fetch_client.py` (`--optional`, `--base-url`, keeping strict SHA-256 verification), `packaging/Dockerfile` (`ARG WEB_CLIENT_BASE_URL`), and `packaging/container_runtime.py` (defaulting `web_enabled` to `false` when `/opt/jk-web` is unpopulated), so Docker builds and containers work out of the box for native OpenJKDF2, competitive bots, and host spectator while `tristamus/jkdf2mp-bb-server` returns HTTP 404.
- Checked for this update: the native JK Zone bot patch (`b408c7f7…`) applies cleanly to OpenJKDF2-MotS-Fixes `e14bd394` and matches its receipt's SHA-256; the packaged `jk-bot-competitive` and `openjkdf2.{js,wasm}` match their v170 receipts. `release-manifest.json` and `SHA256SUMS` are refreshed.

### Documentation refresh for Candidate v170 and native headless JKZone bots

- Add [`docs/CANDIDATES_V169_V170.md`](docs/CANDIDATES_V169_V170.md) recording Candidate v169/v170, the native `-headless` JKZone bot stack, the 60 Hz pacer and WebRTC timer fix, the v170 locomotion QA pass, and the `HostMod` `ext`/`name` fix from commit history and committed build receipts (nothing re-run).
- Update [`README.md`](README.md), [`docs/README.md`](docs/README.md), [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`bots/README.md`](bots/README.md), [`web_bots/README.md`](web_bots/README.md), [`native/README.md`](native/README.md), and [`NOTICE.md`](NOTICE.md) to reflect Candidate v170 across all three bot targets and document `python3 -m bots.jkzone` and `native/candidate/bot-jkzone-mots-fixes-v170.patch`.
- Refresh `release-manifest.json` and `SHA256SUMS` for the revised documents.

### Native `-headless` `OpenJKDF2-MotS-Fixes` JKZone Bot Stack (Candidate v170)

- **CTF Spawn-Slot Cap, Multi-Round Timer Reset, Stage-4 Late-Join Looks & CTF Objective Cognizance** (`native/candidate/bot-jkzone-mots-fixes-v170.patch` updated to `jkzone-bots-v170` `9c2eff30` on base `e14bd394`, `jkzone_demo_playlist_test` `99/99`, `ctf_spawn_slot_test` `486/486`, `late_join_looks_test` `14/14` invariants + `26/26` runtime, `run_v156_unit_tests` `17/17`, `run_sbx_unit_tests`, `run_force_jump_ceiling_tests`):
  - Preserve `jkPlayer_maxPlayers` when capping room slots (`19781467`) so CTF joiners never spawn outside the team start room.
  - Reset bot timers cleanly across multi-round CTF cycling, improve CTF elevated flag/lift navigation, and propagate Stage-4 late-join player looks (`846826e8`).
  - Improve CTF objective cognizance (`9c2eff30`): dedicated base defense, carrier cutoff intercepts, and urgent flag runs.
- Add [bots/jkzone.py](bots/jkzone.py), a native zero-X11 `-headless` JKZone bot launcher for `CodaLilitari/OpenJKDF2-MotS-Fixes` (`feat/jkzone-demo-playlist-watch` `e14bd394`) supporting `host` and `join` across all JK1, MotS (`-motsCompat`), Free Demo Room (`--demo` / `jk1mpdem.gob`), SBX / custom `-path` mods, cross-episode Netcode 2 playlists (`--playlist`, `--cycle-maps`), Hit What You See / Classic hit rules, `libdatachannel` direct WebRTC links, and direct local-disk `navigation_memory.py` with zero Chromium/Xvfb/GPU overhead.
- **Fix JKWeb Browser Mod-Transfer `"need MotS"` False-Mismatch** (`OpenJKDF2-MotS-Fixes` `e14bd394`, `jkzone_xfer.{h,cpp}` / `jkzone_content.cpp` / `jkzone_demo_playlist_test.cpp` `83/83 PASS`): pass `GameExt()` (`"gob"` for JK1, `"goo"` for MotS) and `ModName()` into `xfer::HostMod()`, populating `info.ext`, `info.name`, and `info.streamSha256` on `KIND_MOD` `T_INFO` replies so JKWeb browser joiners (`mods.js` `info.ext !== gameExt()`) no longer mistake native-hosted JK1 mods for MotS (and MotS mod hosting uses `"goo"`).
- Add reproducible fork bot patch `native/candidate/bot-jkzone-mots-fixes-v170.patch` (0-byte AI drift vs. Candidate v170, true zero-X11 `-headless`, JKZone auto-host/auto-join hooks, and headless tally bypass) + build/benchmark receipt `native/jkzone-mots-fixes-v170-build.json`.
- **Headless 60 Hz Pacing, Render Bypass, WebRTC Timer & FF-Mode Crash Fixes**:
  - **Fix `Bot_RunJumpUsable` NULL-plan SIGSEGV** (`src/AI/jkBotRunJump.inc`) when Force Speed is active (`extraSpeed > 0.01f`) and `Bot_RunJumpPlan()` returns `NULL` for an edge, plus explicit `Bot_Plan` goal bounds guard (`src/AI/jkBotNavigation.inc`, 0 GCC 15 warnings) and regression test `TestV170RunJumpNullSafety` (`native/tests/run_v156_unit_tests.py`, `16/16 PASS`) — rebuilt across all three v170 targets (`bot-jkzone-mots-fixes-v170.patch`, JKWeb WASM `openjkdf2.{js,wasm}`, and native Linux x86_64 `jk-bot-competitive` on Ubuntu 24.04 `GLIBC_2.38` / `GLIBCXX_3.4.32` / `CXXABI_1.3.9` / `$ORIGIN`).
  - **Eliminate `-headless` CPU busy-spin & 3D software rendering overhead** (`OpenJKDF2-MotS-Fixes` `cd1548d3` + `bot-jkzone-mots-fixes-v170.patch`): bypass 3D scene/HUD rendering in `jkGame_Update()` when `Main_bHeadless && !stdCapture_IsActive()` (preserving palette fades and POV `rdPuppet_UpdateTracks`), raise headless bot `jkPlayer_fpslimit` from `30` to `60`, and pace `Window_Main_Loop()` / `Window_MessageLoop()` on a monotonic `SDL_DelayNS` 60 Hz deadline (`Window_HeadlessBotPace()`). Cuts 4-bot CPU from `230.4%` (`271.9%` peak) to **`26.7%` total** (**8.6× lower CPU**), doubles frame/netcode cadence from `29.4 FPS` (`34 ms`) to `60.0 FPS` (`16.7 ms`), and eliminates Hit What You See half-speed `motion_step`s (`0`) and clock-reset `motion_warp`s (`0`).
  - **Fix `jkzone_rtc.cpp` 64-bit unsigned underflow** (`OpenJKDF2-MotS-Fixes` `cd1548d3`): re-sample `NowMs()` after `Offer(1, out)` and guard `now > offeredAt` / `now >= hostOfferAskedAt` / `now > holdSince` so freshly created joiner WebRTC offers no longer abort immediately with `"not up after 15 s"` and fall back to the 5 Hz lobby relay (`0/3` joiner timeouts verified).
- **Always-Run Locomotion & Bespin Carbon-High QA Fixes** (`src/AI/jkBot.c`, `jkBotCombat.inc`, `jkBotForce.inc`, `jkBotNavigate.inc`, `jkBotNavigation.inc`, `jkBotOrdnance.inc`, `jkBotRunJump.inc`, `jkBotTraps.inc`, synced across all three v170 targets with `0`-byte native AI drift and `0` compiler warnings):
  - **Inert `SITH_SECTOR_USETHRUST` dry-ground gating** (`Bot_SectorHasActiveThrust` / `Bot_SectorUnstable` / `Bot_SectorNonDryGround`, regression test `TestV170InertUseThrustDryGround` in `native/tests/run_v156_unit_tests.py`, `17/17 PASS`): stops treating idle `thrust == (0,0,0)` sectors (e.g. Bespin `sec 102`/`155` while `m4_reactorthrust.cog` is inactive) as unstable/non-dry ground, while keeping genuinely active thrust (`>= 0.1 JKU/s`) guarded.
  - **Always-Run corridor, brake & lift retention**: smooth forward `leg_axis`/`leg_square` Always-Run merge (shortening `squareUntil` `1.0s -> 0.25s`), Always-Run retention on stationary lift board/exit, safe upward `BOT_ROUTE_JUMP`/`BOT_ROUTE_RUNJUMP` exemption in `Bot_BrakeAhead`, full-corridor `Bot_Move` sidesteps (`fullFallback`), wall-safe `Bot_WallBetween` in `Bot_BridgeRailClear`, tightened curved-walkway rail lookahead, and one-sided `0.26u` balcony shoulder deferral to `0.14u` `dropEdge` in `Bot_GuardGround`.
  - **Floor-door, reactor-pin & Bespin step/drop escape**: reject phantom `BOT_ROUTE_DROP` edges through closed horizontal floor doors (`Bot_OnFloorDoor` + vertical clearance in `Bot_WalkableSpan`) and enable floor-door `Bot_DeadEnd` escape when stalled or target unreachable (`sec 19` confinements `150 -> 0`); add wall LOS + `12s` stale joiner `cel` expiry in `Bot_ReactorHoldSafe`/`Bot_ReactorTrapLive` (`sec 151/152` through-wall pins `207.9s -> 0.0s`); raise step-up climb assist to `0.34u` (`sec 15`) and non-MotS drop arc to `2.05u` with static-fixture `Bot_DeadEnd` jump (`sec 102 -> sec 3`).
  - **Measured 95s Demo Bespin (`jk1mpdem:m4.jkl`) results**: NF Guns `RUN` **`52.0% -> 73.8%`** (`want` `66.9% -> 86.0%`), FF Guns `RUN` **`35.3% -> 67.4%`** (`want` `65.7% -> 83.7%`, `speed_up=90.4%`), **`0` pit/bridge falls** in both modes, steady `dt=0.017s` (`60 Hz`), `~28.4%` CPU per 4-bot room.
- Add local JKZone mock lobby + `JKF1` Spectator Watch Feed + verified Demo GOB HTTP server (`tests/jkzone_mock_lobby.py`) and unit tests (`tests/test_native_jkzone_launcher.py`).

### Candidate v170 — MotS Ledge/Carbonite/Scout Fixes (v169) & BGJ No-Force Cliff/Ship Navigation

- Promote **Candidate v170** (combining the live-verified **v169** MotS fixes and **v170** BGJ NF navigation fixes on top of Candidate v168) across JKWeb WASM (`bin/bots-jkweb/openjkdf2.{js,wasm}`, `web_bots/candidate/unified-v170.patch`, `build_unified_v170.py`, `unified-v170-wasm.json`; Emscripten `6.0.12` on `2bc6a33b` kit 265 with 4/4 untouched objects bit-identical to v168) and Native Linux x86_64 (`bin/bots-linux-x86_64/jk-bot-competitive`, `native/candidate/bot-competitive-v170.patch`, `native/competitive-relink-linux-x86_64.tar.gz`, `native/v170-stock-build.json`; Ubuntu 24.04 `GLIBC_2.38` / `GLIBCXX_3.4.32` / `$ORIGIN` on `b724b7f5`, `0` AI warnings, 5/5 untouched objects bit-identical to v168).
- **MotS Ledge Recovery, Carbonite Magseal Awareness & Scout Sniper Tuning (v169, `src/AI/jkBot.c`, `jkBotMots.inc`, `jkBotNavigation.inc`)**:
  - Prevents MotS bots from hanging on ledges (`jkBotNavigation.inc` / `jkBotMots.inc`), detects blaster-deflecting magseals on carbonite-frozen targets (`Bot_MotsIsMagsealDeflectedWeapon`) so bots close in with saber/fists/carbonite instead of firing deflected bolts, and adds human-like target acquisition settle + shot cadence/jitter to Scout Trooper sniping (`Bot_MotsScopeSettling`).
- **BGJ No-Force Cliff Strafe-Run Jumps & Ship Deck Navigation (v170, `src/AI/jkBot.c`, `jkBotCombat.inc`, `jkBotNavigate.inc`, `jkBotNavigation.inc`, `jkBotRunJump.inc`)**:
  - **NF Strafe-Run Cliff & Ship Jumps**: accepts smooth continuous downhill cliff/ship runways in `RunJump_Runway`, shifts NF takeoff points forward up to `0.05u` from the physical cliff lip (`plan->hasLaunch` / `plan->launch`), relaxes sloped/narrow non-lethal cliff landing & post-landing coast checks in `RunJump_Sweep` (preserving strict lethal-pit/water rejection), and ranks unreachable cliff nodes by `24.0 - horizontal` so closest lip targets are prioritized.
  - **Ship Deck Drop Confidence & Cliff Rim Unstuck**: updates `Bot_GuardGround` lateral edge checks and `Bot_ClampCombatMoveAgainstCliff` to respect planned drops (2 hops ahead), zero-damage dry step-downs (`<= 1.05u`), and HP-gated saber combat drops (`1.55–2.12u`), hands off cross-canyon/elevated melee stare-downs to `Bot_Navigate` inside `Bot_Combat`, throttles sprint instead of full-reversing short of dry lip waypoints, raises JK1 dry drop cap to `1.95u` (`1.25u` horizontal drop arc), and lowers the low-ceiling cutoff (`0.27u -> 0.215u`) so `m_boss17.jkl` `Sec 27` connects cleanly.

### Documentation refresh for 0.7.5

- Add a [guide to the documentation](docs/README.md) that lists every document, what it describes and when it was last revised, and a [record of Candidates v153 to v168](docs/CANDIDATES_V153_V168.md) compiled from the commit history. Nothing in that record was re-run.
- Document what the code already does: mods and Saber Battle X rooms, match length and map rotation, display options and the candidate build in the [JKWeb bot guide](web_bots/README.md); the nine-profile roster, the MotS specialists, the launcher options and the shipped tactics in the [native bot guide](bots/README.md); where the bots run in the [architecture](docs/ARCHITECTURE.md); and the legacy gateway's netcode check in `web_gateway/README.md`.
- Correct statements the code had overtaken: the JKWeb engine pin (`2bc6a33b`, was `6f6d3760`) and the native base (upstream OpenJKDF2 `b724b7f5`, was the OpenJKDF2-MotS-Fixes fork at `74e4657c`) in the build guides, `NOTICE.md` and `native/protocol.md`; the container volume name and example version in `docs/PLATFORMS.md`; the statements that MotS bots were out of scope and that the tactics overlay was not packaged; and garbled characters in `README.md` and `web_bots/README.md`.
- Add a status note to six build-specific reports saying which build each describes.
- No code, engine, patch or weights file changes. `release-manifest.json` and `SHA256SUMS` are refreshed for the edited documents.

## 0.7.5 — Candidate v168: Upstream Engine Sync (`2bc6a33b` Kit 265 / `b724b7f5`), SBX Locomotion & Void-Recovery FJ Chaining, Academy Dual & Dark Side Force Destruction

### Candidate v168 — SBX Void-Recovery Force Jump Chaining & Dark Side Force Destruction

- Promote **Candidate v168** across JKWeb WASM (`bin/bots-jkweb/openjkdf2.{js,wasm}`, bit-exact Emscripten `6.0.12` on exact `2bc6a33b` kit 265 with 4/4 untouched objects bit-identical to v167) and Native Linux x86_64 (`bin/bots-linux-x86_64/jk-bot-competitive`, Ubuntu 24.04 `GLIBC_2.38` / `GLIBCXX_3.4.32` / `$ORIGIN` on `b724b7f5`), strictly scoped to `src/AI/jkBot.{c}` + `src/AI/jkBotForce.inc` + `src/AI/jkBotSbx.{h,inc}` + `src/AI/jkBotSbxLoco.inc` (**100% mathematical `!Bot_SbxActive()` vanilla invariance**).
- **SBX Void-Recovery Force Jump Chaining & Mana Preservation (`Bot_SbxLedgeRecovery`, `jkBotSbx_PlanVoidRecoveryEx`, `jkBotSbx_ShouldToggleOffPowerEx`)**:
  - Eliminates Force Speed mana starvation over `SITH_SECTOR_FALLDEATH` voids: adds Step 2b immediate toggle-off of active mana drains (`Speed`, `Deadly Sight`, `Persuasion`, `Seeing`, `Absorb`) inside `Bot_SbxLedgeRecovery` when mana `< 140`, prevents enabling `Force Speed` over void below `140` mana, and raises near-void mana reserves (`80` for Speed/Seeing/Persuasion, `100` for Absorb, `140` for Deadly Sight).
  - Closes the `vz in [-0.10, +0.05]` recovery dead zone, unlocks ballistic `mflip` chaining up to `2.95f` (`0.10s` cadence) right after `mhalt` hover-halts, lowers ceiling-safe hover-halt triggers (`-1.15f` / `-1.85f` well above `sithPlayer.c`'s `-3.0` instant `FALLDEATH` kill velocity), adds dual `{0.20s, 0.42s}` push-off lookahead, and hardens `lastSafePos` recording inboard from cliff lips (`+0.45u` recovery nudge).
- **Blast-Safe Dark Side Force Destruction (`Bot_SbxTryForceDestruction`, `Bot_SbxDestructionTemplateInfo`, `jkBotSbx_DestructionAllowed`)**:
  - Unblocks `SITHBIN_F_DESTRUCTION` (Bin 33) under `Bot_SbxActive()` for Dark Side bots with live `+force_dest1..4` template inspection (`range` and `0x40` `SITHEXPLOSION_FLAG_NO_DAMAGE_TO_SHOOTER` immunity detection at runtime), muzzle/eye-height (`0.03u` radius) forward and `±10°` auto-aim cone raycasts that ignore open-sky `FALLDEATH` chasms, ally/self blast-sphere guards, Absorb veto, and `nearVoid` `330` mana floor (`>= 80` reserve left after `250` cost).
- Updates `tests/test_bot_sbx_nav.py` and `native/tests/run_sbx_unit_tests.py` with full void-recovery, drain-shutoff, and Force Destruction muzzle-raycast regression coverage.

### Candidate v167 — SBX Pitch Leveling, Full Dual Saber Variety & Academy Dual (`ky_ja.pup`) Support, Situational Standing Hook Kicks

- Promote **Candidate v167** across JKWeb WASM (`bin/bots-jkweb/openjkdf2.{js,wasm}`, bit-exact Emscripten `6.0.12` on exact `2bc6a33b` kit 265 with 4/4 untouched objects bit-identical to v166) and Native Linux x86_64 (`bin/bots-linux-x86_64/jk-bot-competitive`, Ubuntu 24.04 `GLIBC_2.38` / `GLIBCXX_3.4.32` / `$ORIGIN` on `b724b7f5`), strictly scoped to `src/AI/jkBotSbx.{h,inc}` and `src/AI/jkBotSbxLoco.inc` (**100% mathematical `!Bot_SbxActive()` vanilla invariance**).
- **SBX Pitch Leveling & Close-Overlap Clamp (`Bot_SbxLevelPitch`, `jkBotSbx_CombatTargetPitch`)**:
  - Smoothly returns `headPYR.x` to horizontal (`0°` at `240 deg/s`) during dry-ground roaming (`!target && !bot.routeAim && !underwater`) when no pitch input is active, eliminating lingering `-80°` ground stares after drops, traps, or floor objectives, and clamps close-overlap combat pitch to `[-42°, +55°]`.
- **Full Dual Saber Repertoire & Jedi Academy Dual Stance (`ky_ja.pup`) Support**:
  - Adds `JKBSBX_STANCE_ACADEMY_DUAL` (`ky_ja.pup`), `JKBSBX_STYLE_ACADEMY_DUAL` (`dual-ja` / `academy` / `jarkai`), 3-stance rotation (`Boc -> Academy Dual -> Reverse-Grip`) under `JKBSBX_STYLE_DUAL_ANY` (`dual`, with automatic `academyDualMissing` fallback for older Dual v1 packs), and `ACTIVATE20` direct split stepping (`second_hilt=1` verified across all 3 Dual stances).
  - Replaces single-move spam in `jkBotSbx_PlanSaberAttackEx` with `>= 6` varied attacks per Dual stance (standing combos, advancing cross-cuts, retreating counters, alternating left/right sweeps, `FIRE2` heavies, and zero-thrust 360° cyclones).
- **Situational Standing Hook Kicks (`jkBotSbx_EvalHookKick`)**:
  - Relaxes overly restrictive FFA vetoes (`thirdPartyDist <= 0.60f`, `dist in [0.10, 0.30]`, `|dz| <= 0.14`, `facingDot >= 0.80`) with 5 clean high-EV triggers (finishers `<= 45 HP`, ledge ringouts, immediate guard-breaks, immobile punishes, close peel) and a `2.20s` cooldown.

### Candidate v166 — Dedicated `jkBotSbxLoco.inc` Architecture & Shared Geometry Fixes

- Promote **Candidate v166** across JKWeb WASM (`bin/bots-jkweb/openjkdf2.{js,wasm}`, `web_bots/candidate/unified-v166.patch` + `build_unified_v166.py`, bit-exact Emscripten `6.0.12` on `2bc6a33b` kit 265) and Native Linux x86_64 (`bin/bots-linux-x86_64/jk-bot-competitive`, `native/candidate/bot-competitive-v166.patch` + `native/competitive-relink-linux-x86_64.tar.gz`, Ubuntu 24.04 `GLIBC_2.38` / `GLIBCXX_3.4.32` / `$ORIGIN` on `b724b7f5`), with **100% strict `!Bot_SbxActive()` vanilla invariance** across JK1, MotS, and JHS (verified `0` nav-graph node/edge diff on `m10.jkl`, `m_boss15.jkl`, and `jhs.jkl`).
- **4-Seam SBX Locomotion Consolidation (`src/AI/jkBotSbxLoco.inc`)**:
  - Replaces scattered SBX locomotion micro-branches with a single dedicated locomotion module owning four clean top-level seams: `BotNavPhysicsProfile` (Seam 1, unified drop/rise/mflip/void-reserve physics table), ground locomotion & Speed pacing (Seam 2: `Bot_NearLethalDrop`, `Bot_GroundCorridor`, `Bot_Runway` Speed slope skim `|vel.z| <= 1.10`, turn-bounded `Bot_RunSafeDrop`, `Bot_GuardGround`, `Bot_TryMovementSpeed` hysteresis, `Bot_SbxPitJumpOut`, `0.95u` dry combat step-downs), aerial/soft-landing/void recovery (Seam 3: `25`-mana void reserve, `1.20u` `FALLDEATH` roll/handspring ban, `9.60u` soft-landing probe, ceiling-aware `SWING_LATERAL` before `ACTIVATE0` 2-frame `mhalt -> mflip` chaining), and FFA pursuit (Seam 4: `BOT_OBJECTIVE_INTERCEPT` + `3.5u`/`2.5u` reachable-node fallback).
  - Unlocks SBX `Tap-FJ -> mflip` (`1.38..2.95u`) nav edges and drops `edg_brk`, `run_no[1]`, and `lip_steps` by 95–99% across `m4`, `m5`, `m_boss15`, `m_boss17`, `m2`, `m10`, and `jhs`.
- **De-Siloed Shared JK1/MotS/SBX Geometry Fixes**:
  - Generalizes recessed thin-track door bridging (`Bot_SectorIsRecessedDoorTrack` + `Bot_DoorPocketBridge`, reconnecting `m5` `Sec 58+61` `+70` nodes with `0` effect on flush doors), upward thrust-column airlift routing (`Bot_InjectThrustEdges` + `Bot_SectorIsSealedThrustCap` + `Bot_ThrustColumnMove` with shaft-centering through `M5_ANTIGRAV.COG`'s `0.5s` detach delay), overhead lift-crush deck centering (`Bot_AvoidOverheadLiftCrush`), `Bot_AnyLethalTrapDrop` in `Bot_DeadEnd`, and inbound-only `> 8.5 JKU/s` low-ceiling (`< 0.55u`) `LIFT_HOP` filtering (eliminating `m4` `10.0 JKU/s` elevator crushes while preserving `Sec 61/75` spawn exits and `jhs` `8.0 JKU/s` lifts).
- Updates `tests/test_bot_sbx_nav.py` and `native/tests/run_sbx_unit_tests.py` with full v166 4-seam, ceiling-aware void-recovery, `8.5 JKU/s` inbound-only `LIFT_HOP`, and vanilla-invariance coverage.

### Candidate v165 — SBX Ledge Confidence, Anti-Jump-Spam & Soft-Landing Force Jump Tap

- Promote **Candidate v165** across JKWeb WASM (`bin/bots-jkweb/openjkdf2.{js,wasm}`, `web_bots/candidate/unified-v165.patch` + `build_unified_v165.py`, bit-exact Emscripten `6.0.12` on `2bc6a33b` kit 265) and Native Linux x86_64 (`bin/bots-linux-x86_64/jk-bot-competitive`, `native/candidate/bot-competitive-v165.patch` + `native/competitive-relink-linux-x86_64.tar.gz`, Ubuntu 24.04 `GLIBC_2.38` / `GLIBCXX_3.4.32` / `$ORIGIN` on `b724b7f5`), with **100% strict `!Bot_SbxActive()` vanilla invariance** across JK1, MotS, and JHS (verified `0` nav-graph node/edge diff on `m10.jkl`, `m_boss15.jkl`, and `jhs.jkl`).
- **Physics-exact SBX Soft-Landing Force Jump Tap (`Bot_SbxSoftLandingTick`)**:
  - Replaces sky-high premature `mhalt` pogo bouncing (`vz < -1.55`) with a floor-proximity soft-landing controller using exact `sithCollision_FallHurt` / `kyle.cog` half-fall math (`dmg_sbx = 22.5 * (v_n - 2.5)^2`), Stage-1 pre-brake for ultra-high `> 5.5u` shafts (`m4`), and Stage-2 touchdown tap (`d_floor in [d_min, d_max]`) delivering `0.0 HP` landings on `4.57u` JHS roof drops and `8.90u` `m4` shafts at 20–100 Hz.
  - Runs unconditionally every alive frame (no longer bypassed by Force Grip, `nextForce`, `target == NULL`, or `Bot_SbxLedgeRecovery`), enforces a 2-frame airborne press/release state machine (`sbx.fjTapPhase`) with `curPower == 21` hotkey suppression (preventing `sithInventory.c:1363` latch desync and `force_jump.cog` grounded `+3.90 Z` re-launches), reserves `20` mana during damaging drops, and skips water & `SITH_SECTOR_FALLDEATH` pits.
- **3D Sloped/Flat Ceiling Governor & Anti-Jump-Spam**:
  - Adds `jkBotSbx_CeilingSafeForImpulse` (`-dot(vel, ceilNorm)` up to `3.20u` ahead) to prevent `mflip` / Force Jump ceiling splatters on flat ceilings and sloped arches (`m_boss17`, `m2`, `m5`, `jhs`), plus a `SITH_SECTOR_USETHRUST` guard for `m5.jkl` antigrav tubes.
  - Eliminates flat-ground combat Force Jump spam (`targetDz >= 0.65f` + `0.60/1.20/1.80u` chasm-landing guard), forbids `routeElevated` Force Jumps on `BOT_ROUTE_WALK` / `BOT_ROUTE_LIFT` stairs & ramps, upgrades shortcut scanning to `Bot_ForceJumpProfile` ballistic checks with Dijkstra savings & 25s strike memory, trims neutral front-flip spam, and caps `modeNavChain` to `1.45s` with immediate grounded release.
- **SBX Ledge Confidence & Stock / JHS Compatibility**:
  - Introduces `Bot_SbxDropIsTrueHazard`, `Bot_MaxDropLimit()` (`4.85f` in SBX vs unchanged `1.70f` in vanilla), and SBX-only relaxation of dry-terrace `Bot_GroundCorridor`, `Bot_RunSafeDrop`, `Bot_ClampCombatMoveAgainstCliff`, and `Bot_GuardGround` (scoping high-ground hold to active close-range combat `<= 2.60u` and eliminating dry-terrace crouch-braking) while preserving strict void protection on `SITH_SECTOR_FALLDEATH` (`m_boss15`, `jhs` `sec 5/6/8`).
  - Protects `jhs.jkl` `sec 5` `Hint_Walk` / `SITH_TF_STANDABLE` stepping-stone bridges from `Bot_SbxLedgeRecovery` preemption / `FALLDEATH` `lastSafePos` recording, and uses `SITHBIN_F_JUMP` fallback when `jhs_start.cog` zeroes `bin 20`.
- Adds `tests/test_bot_sbx_nav.py` and updates `native/tests/run_sbx_unit_tests.py` & `native/tests/run_force_jump_ceiling_tests.py`.

### Upstream Engine Sync — JKWeb `2bc6a33b` (Kit 265) & OpenJKDF2 `b724b7f5`

- **JKWeb WASM bot engine (`web_bots/` → `tristamus/OpenJKDF2:web-mp` `2bc6a33b09a26da2d73bfbe3bde3cb8bf7b5ea36`, kit 265)**:
  - Rebase `web_bots` base & Candidate v164/SBX WASM (`bin/bots-jkweb/openjkdf2.{js,wasm}` + `web_bots/engine-relink.tar.gz`) onto exact live `jediknight.zone` kit 265 HEAD (47 upstream commits, PRs `#144..#192`), preserving 100% v164/SBX AI (0-byte diff across all 32 `src/AI/*` files) and live player/spectator compatibility (`STDCOMM_WSRELAY_NETCODE == 2`).
  - Pulls in upstream `#160` (`rdCache` batching + multi-cel texture cache ownership fix, retiring local `web_bots/rdcache-fps-opt.patch`), `#177`/`#183` (1997-faithful stepped air/water physics & pre-control clock rewind), `#180` (MP bounds checks), `#181`/`#182` (overflow texture atlas pages, signed 3DO material indices, lighting & HUD fixes), `#191` (`0x4000` shared startup-template projectiles), `#192` (UI bitmap alpha discard fix), and `#155`/`#158`/`#162`/`#179`.
  - Add `!jkBot_IsEnabled()` guard on Roleplay activate hooks (`#186`/`#188`) in `web_bots/engine.patch` so bots joining RP-enabled external `jediknight.zone` rooms never sit on ledges or props, plus `/jk1/controls`, `/mots/controls` MEMFS directories and `net.endSeat()` teardown in `web_bots/client.js`.
- **Native OpenJKDF2 Linux x86_64 server & bot clients (`native/` → `shinyquagsire23/OpenJKDF2:master` `b724b7f5bc8c01c4b587b959cb1b47b044f70cbd`)**:
  - Rebase `bin/linux-x86_64/openjkdf2`, `bin/bots-linux-x86_64/{jk-bot-client,jk-bot-competitive}`, `libGameNetworkingSockets.so`, patches (`native/crossplay-dedicated.patch`, `native/bot-client.patch`, `native/candidate/bot-competitive-v164.patch`), and LGPL relink archives onto upstream `b724b7f5` (71 commits, PRs `#455..#541`, stopping cleanly before `INPUT_FUNC_MAX` bump & WIP graphics commits), all linked for Ubuntu 24.04 compatibility (`GLIBC <= 2.38`, `GLIBCXX <= 3.4.32`, `$ORIGIN` RUNPATH).
  - Pulls in `#541` (`0x4000` shared startup-template projectiles matching JKWeb `#191`), `#524`/`#525`/`#511` (stepped physics & clocks), `#533`/`#535..#539` (`rdCache` batching, lighting, reticle & MAT fixes), and `#487..#507` MP/COG/MotS fixes while retaining dedicated-server wire fixes and all 15 `std3D.c` / `Window.c` `!jkObserver_IsRenderPass()` spectator guards.
  - Fix two upstream native bot-parity hazards caught in audit and ground-physics tests: prevent `799d8ee7` `sithControl_turnAxisBank` from banking closed-loop bot yaw across `0`-step frames (plus reset in `sithControl_Open()`), and guard PR `#480`'s `sithControl_GetStrafeSpeedScale()` to return stock `0.7` when `jkBot_IsEnabled()` (preserving exact JK1/MotS/JKWeb `Bot_ThrustAxes` parity).

## 0.7.4 — Candidate v164: Saber Battle X (SBX v31 + Dual Sabers), Elite Saber Combat, Force Grip/FIRE2 & Multi-Mod Support

- Promote **Candidate v164** to the packaged default native bot client (`bin/bots-linux-x86_64/jk-bot-competitive`, original engine clock, Ubuntu 24.04 `GLIBC_2.38`) and JKWeb WASM bot engine (`bin/bots-jkweb/openjkdf2.wasm` + `openjkdf2.js`, Emscripten `6.0.12`).
- Restore frequent **Force Grip** and upgrade stock JK1/MotS combat & pickups: fix Destruction/Pull false-Absorb poisoning, widen close-range Grip cone (`22°`), add Pull early-release & Super-Grip replication tolerance, increase Saber alt-fire `FIRE2` heavy slashes (radial separation + closing/opening/airborne triggers + `fireWait` guard), and prioritize Super Shield (`24.0` even at 200 shields) + Full Shield vests (`15/12/8`).
- Add full **Saber Battle X (`SBX-JK v31` + `SBX Dual Sabers`)** bot support across native and JKWeb engines with zero regressions to stock JK1 or MotS:
  - Automatic SBX detection (from SBX bins/COGs/templates or explicit `JK_BOT_SBX`), strict sabers-only enforcement, 13 built-in per-bot profiles & stance families across Weapons `5`/`9`/`10` (including Bot_Lilitari's 70/30 Maul/Sariss Light Staff stances and Boba Long Kyle), 10-color `glowcolor` selection (`red`, `green`, `blue`, `yellow`, `orange`, `purple`, `dred`, `lblue`, `dpurple`, `silver`) with post-respawn re-ignition, and per-seat `JK_BOT_SBX_STYLE` / `JK_BOT_WEB_SABER_COLOR` overrides.
  - **SBX Force powers & arena mobility**: curved & boomerang **Force Saber Throw** (`saberthrowl`/`r`/`back`/`f`, plane-gated `|predDz| <= 0.18f`, 2-phase yaw-whip, and Kick/Push->Throw combos replacing Lightning/Throw in SBX FF), **Force Push off ledges** (`30/50/60` with Light Jedi Absorb-reserve exemption), 4-part **Midair Ledge Recovery** (yaw-snap air-control / emergency Force Speed / 0-mana diagonal midair rolls / repeatable Midair Force Halt + Force Flip), Force Speed + proactive Nav Force Jump chaining, and catwalk sprint restoration.
  - **Phase 4 Elite Saber Combat**: eliminate stock `-24°` saber swing yaw yank via idempotent `Bot_SbxCombatAim`, fix `nkfrontflip`/`nkbackflip`/`mflip` Marker `5` dead-saber disarm recovery, analog `±0.35f` `KYstab2` & straight-back counters, Staff 1-tick release & mandatory `wantForward=0` Staff `FIRE2`, high-EV Standing Hook Kick (`1.85s` cooldown, alive guard, `+14° -> -8°` sweep) & lead-predicted Flying Kick, and Front Jedi Flip / Back Handspring / 6-way roll evasion.
- Add **multi-mod & SBX room support** to `web_bots` (`web_bots/mods.py`, `serve.py`, `client.js`, `join_room.py`, `headless.py`, `spectator_roster.py`): multi-GOB & directory overlay packing with deterministic fingerprints, automatic SBX mod & skin detection, per-seat `--saber-colors` / `--sbx-styles` CLI and seat boot flags, and expanded Python/Node/C unit tests (`tests/test_web_bot_sbx_mods.py`, `tests/test_web_bot_client.js`, `native/tests/run_v156_unit_tests.py`, `native/tests/run_sbx_unit_tests.py`).

## 0.7.3 — Candidate v163 Dark Side Force Economy, Absorb Guards & Blinder-Aware Seeing

- Promote **Candidate v163** to the packaged default native bot client (`bin/bots-linux-x86_64/jk-bot-competitive`, original engine clock, Ubuntu 24.04 `GLIBC_2.38`) and JKWeb WASM bot engine (`bin/bots-jkweb/openjkdf2.wasm` + `openjkdf2.js`, Emscripten `6.0.12`).
- Restrict **Force Lightning** to unarmed/weak-weapon engagements (without Concussion/Rail/Repeater, `0.40s` hold) or `<= 45 HP` low-health finishers (`0.36s` hold), never casting against an Absorbing opponent.
- Prioritize **Force Pull disarm** ahead of Grip and Destruction when the opponent holds a strong gun (Concussion/Rail/Repeater or MotS heavy guns) and is not Absorbing, while blocking Pull against Absorb (including mid-hold `SITHBIN_F_PULL` cancel, refused-JK1-Pull Absorb detection, `ForceAbsorb02.wav` `16s` tracking, and dead/respawn Absorb clear).
- Tighten **Force Destruction** aim and range gates (never cast into Absorb, `aimError <= 4.0°`, `<= 5.0` JKU against active strafers, `<= 6.8` JKU against slowed/grounded targets with lateral speed `< 0.45`).
- Make proactive **Force Seeing** strictly blinder-aware via per-player `knownBlinder` tracking (retained across respawns for the same `playerNetId`, set only from observing `ForceBlind01.wav` or getting blinded while facing that opponent, and cast proactively only when directly engaging a known blinder within `5.5` JKU with LOS and `>= 140` mana or Dark Surge).

## 0.7.2 — Candidate v162 Force Lightning Range & Mid-Hold Cancel

- Promote **Candidate v162** to the packaged default native bot client (`bin/bots-linux-x86_64/jk-bot-competitive`, original engine clock, Ubuntu 24.04 `GLIBC_2.38`) and JKWeb WASM bot engine (`bin/bots-jkweb/openjkdf2.wasm` + `openjkdf2.js`, Emscripten `6.0.12`).
- Enforce stock JK1 Force Lightning's exact `1.50` JKU engine raycast range (`+force_lightning` `weaponParams.range = 1.500000` in `sithWeapon.c`): add `SITHBIN_F_LIGHTNING` (`1.50` JKU) to `Bot_ForceRange`, tighten `Bot_ForceTick`'s Lightning cast gate from `4.50` JKU to `<= 1.45` JKU, align `closeForGrip` yield to Grip's real `0.98` JKU reach, and release the Force Lightning key immediately mid-hold if the target leaves `1.50` JKU, breaks LOS, or activates Absorb.

## 0.7.1 — Candidate v161 Explosive Splash Kiting, Force-Speed Pacing & Stall Fixes

- Promote **Candidate v161** to the packaged default native bot client (`bin/bots-linux-x86_64/jk-bot-competitive`, original engine clock, Ubuntu 24.04 `GLIBC_2.38`) and JKWeb WASM bot engine (`bin/bots-jkweb/openjkdf2.wasm` + `openjkdf2.js`, Emscripten `6.0.12`).
- Add gun-vs-gun **Force-Jump 180° explosive splash kiting** (`Bot_ShouldSaberKite` mode `2`, wired `splashHopUntil` `1.60–5.20` JKU launched ahead of `Bot_ForceTick` / bolt evasion, continuous firing during mid-range jump charge, `3600 deg/s` aerial turn rate, `2.65` JKU Force-Jump apex clearance in `Bot_AirRecoilSafe`, and Concussion primary shell mid-air preference).
- Improve movement pace and Force Speed uptime: raise non-`FALLDEATH` dry drop clearance to `2.15` JKU (clearing Canyon Oasis `2.00` JKU balconies without breaking Bespin/MotS pit protection), widen `Bot_Runway` dry-ramp skim tolerance (`vel.z <= 0.85`), enable diagonal `moveBoost` on safe `hgAnchor` strafes, and prioritize Force Speed (`20` mana) on dry ground ahead of heavy Dark Side casts.
- Eliminate dry lip and underwater rim stalls: enable JK1 short-depth sidestep and sector-center recovery in `Bot_Move`, add a `0.22` JKU 8-direction radial fallback in `Bot_ClampCombatMoveAgainstCliff`, and replace motionless surface-rim spinning in `jkBotNavigate.inc` with active open-water swim recovery.

## 0.7.0 — Mysteries of the Sith, Custom CTF, and Candidate v160 Navigation

- Promote **Candidate v160** to the packaged default native bot client (`bin/bots-linux-x86_64/jk-bot-competitive`, original engine clock, Ubuntu 24.04 `GLIBC_2.38`) and JKWeb WASM bot engine (`bin/bots-jkweb/openjkdf2.wasm` + `openjkdf2.js`, Emscripten `6.0.12`).
- Add full **Mysteries of the Sith (`-motsCompat`)** multiplayer support across native and JKWeb rooms: all four Personalities classes (Jedi, Bounty Hunter, Scout, Soldier), neutral Force loadouts and hold-to-target powers, MotS weapons and ordnance (Carbonite freeze-to-shatter, Scope, Seeker Rail, BlasTech, E-Web, Flash Bombs, Manual Sequencer), Kill the Fool with the Ysalamiri (`JKM_KFY`), bespoke companion skin/mod preservation, and multiplayer end-of-level tally auto-advance.
- Add stock and custom **Capture the Flag (`--mode ctf` / `nf-ctf`)** support on JKWeb with `2v2` Red/Gold team assignments, mixed-case `TYPE 8` archive handling, vertical floor-chute team entry, keyed CTF door routing, dry-shaft drop protection, and close-range Concussion/Rail lift/door muzzle safety.
- Ship `RED_TACTICS_V3` (`bots/weights/red_tactics_v3_elite.txt`), accelerated `rdCache` WebGL performance, Freezer/Bespin thrust-cap and rib-pocket recovery, and **Candidate v160** general narrow-portal (`0.155–0.36` JKU) centerline anchoring, S-bend chicane / floor-hatch / arched-tunnel `RibPocket` guards, L-corner `start`-anchor preservation, cross-sector doorway confinement-tabu protection, wall-flush/refused pickup cooldowns, and long-ramp centerline subdivision.

## 0.6.1 — Competitive play and persistent learning

- Jan and Boba play on join, keep moving through supported saber swings and track opponents at different heights. Red's pickup-versus-fight script provides a baseline for training local challengers.
- Both players showed physical play in all 68 stock and original JHS map/rules combinations across native and JKWeb trials. Both selected flag objectives in all 12 CTF combinations, and six combinations produced a confirmed capture. [Map results](docs/MAP_PLAY_COVERAGE.md)
- Bots retain route weights between matches and can use them on unfamiliar maps. The Docker image saves these weights in the persistent state directory. [Learning and storage](docs/NAVIGATION_LEARNING.md)
- Lilivane's optional coach route reached the original JHS roof under all four weapon and Force rules. The native bridge-landing and C3 keyed-door changes ship as experimental source candidates.
- JKWeb bots can accept duel challenges and send occasional character taunts. A coach can read and reply in chat while the bot plays. [JKWeb operator guide](web_bots/README.md)

## 0.5.0 — Adjoin Arena

- Join an open JediKnight.Zone game by room ID with one named JKWeb bot. The stock host scoreboard test used Nar Shaddaa Loading Terminal. See the [operator guide](web_bots/README.md#join-an-existing-jediknightzone-game).
- Run Red’s native pickup-versus-fight policy and local practice learner. The [evaluation](docs/RED_PICKUP_MODEL.md) records imitation accuracy, match scores and the rulesets where the script still plays. The [map and mode tests](docs/RED_TRANSFER_OBSERVATIONS.md) cover CTF, persistent route costs and JHS navigation.
- Watch a six-bot native match on Jedi’s High School from Darth Lilitari’s third-person camera, with 16-bit character textures and game audio. [Capture details](qa/adjoin-arena-jhs-third-person-video.json)
- Install the first Adjoin Arena packages for Linux, Windows Docker and macOS Docker. The packaged panel checks Adjoin Arena’s public GitLab releases. [Setup](docs/PLATFORMS.md) · [Updating](docs/UPDATES.md)

## 0.4.0-dev — Bots, spectator and desktop launchers

- Bring configurable player bots, persistent chat administration, noclip/free-flight
  and player-follow spectators, and the optional browser geometry view into main.
- Ship native Linux x86-64 and Windows/macOS Docker launcher bundles from the same
  source payload. Desktop launchers run the Linux amd64 server, not a native port.
- Keep the administration panel on host localhost, mount original game data read-only,
  and persist configuration and writable application updates separately.
- Preserve the retail scoreboard and departure corrections. Original retail/Wine
  setup and Docker networking remain separate from native/browser hosting.

## Unreleased — Bot branch refresh and host spectator

- Incorporate main into the configurable-player-bots branch while retaining
  bots, normal map progression, persistent chat administration, reconnect
  identities and the later DirectPlay surrogate lifecycle behavior.
- Add explicit auto/offscreen/Xvfb/existing-display startup, separate Wine
  display preparation, and readiness based on a valid current session descriptor.
- Retain the web interface and its controls in an original JK-inspired console
  with section navigation, responsive layouts and clear keyboard focus.
- Add toggleable free-flight and player-follow spectator modes. The host camera
  has no gameplay actor, collision, health or network identity, and consumes no
  player slot. It uses an authenticated private frame/control path.
- Protect gameplay from render-pass side effects, expire held movement, tie
  camera commands to current epochs, reject departed follow identities, and
  close observation when the viewer lease expires.
- Retain retail, native OpenJKDF2 and unchanged JKWeb connection routes and
  game-facing packet formats. Keep the JK Cross Server name.
- Correct player-limit wording: the dedicated host is added separately.
  Configuration ceilings and the existing conservative bot headroom rule remain.

## Unreleased — Original JK DirectPlay adapter corrections

- Correct original JK roster statistics: team is U8 before signed 16-bit
  kills, deaths, suicides and score. Reorder the native fields in both
  directions without narrowing kills or changing the other signed values.
- On eligible failed JK sends, query DirectPlay before discarding an obsolete
  destination. Require a complete player snapshot and an owned, local, present
  sender; reject present destinations and broadcasts with live remote players.
  Keep other send failures fatal and log sender, destination and byte count.
- Include the tested gateway `73158f1dda3782ab9ab80b175fcf9d08ba576c36db24687bfbb9fbfb29af3c95`,
  score-layout regressions and 15 departure-policy assertions. MotS handling
  is unchanged; its roster field semantics were not newly verified.
- Import three adapter QA receipts with their original fixture identities and
  historical outcomes. The scoreboard retest passed field conversion but
  failed on retail departure. The final gateway passed normal join, leave,
  rejoin and leave; its failed-send reconciliation branch was not exercised
  live. See `docs/QUALIFICATION.md` for exact scope and provenance.

At that earlier main-branch checkpoint, the integration changed only the
adapter and its documentation/tests. The native engine, browser transport,
updater, dependencies and version were unchanged, and the separate bot
prototype used by its test fixture was not included. The current bot-branch
refresh above retains the newer bot and adapter behavior and rebuilds the
dedicated engine with the host spectator.

## 0.3.0-dev — GitLab release updates

- Check this project's public GitLab releases on startup and every six hours,
  with manual checking in the browser panel.
- Install verified release ZIPs between sessions, with optional automatic
  installation, persistent preferences, and an automatic panel restart.
- Preserve configuration, game content, browser files, Wine prefixes, and other
  unmanaged data; reject local application edits and file collisions.
- Coordinate installations and sessions across panel instances, defer while a
  session uses the installation, and prevent stale panels from starting games.
- Verify package and file hashes, retain a previous-version backup, roll back
  failed writes, and recover interrupted installations before server startup.
- Provide a deterministic release packager, manifests, focused updater tests,
  and documented upgrade instructions. Git checkouts and dependency changes
  use an explicit manual upgrade path.

At the original 0.3 updater checkpoint, the native engine, DirectPlay bridge,
client transports and dependency lists were unchanged from 0.2.0-dev. That
historical updater qualification is separate from the adapter correction above
and the retained stock-session and browser-download qualification.

## 0.2.0-dev — Browser asset delivery

- Send the selected missing custom JK/MotS episode through the published
  browser client's existing JKMT transfer protocol.
- Advertise the active mod with the existing JKMD fingerprint and prepare a
  deterministic mod pack for the browser's normal download/restart flow.
- Reconstruct matching original content through the client's retail-reference
  scheme; original game files and the special MotS Remastered pack remain
  local client requirements.
- Add a default-enabled download switch and a live browser-content section in
  the Python administration panel, including fingerprints and transfer counts.
- Keep asset work separate from game messages, with bounded queues,
  backpressure, retry handling and cancellation on departure.
- Reject resource overrides that would be missing from the advertised content;
  custom resources belong in the selected episode or configured mod folder.
- Accept the original installed resource aliases `res1.gob`, `res1low.gob` and
  `jkmsnd.goo` during server preflight.

The regression suite has 34 passing checks. Actual unchanged-browser download,
restart and rendered-game observations are recorded separately in
`docs/QUALIFICATION.md`. The native engine and original-retail bridge binaries
are unchanged from 0.1.0-dev. Clients do not need an engine patch.

## 0.1.0-dev — Dedicated cross-client session

Initial native dedicated engine, original DirectPlay adapter, browser gateway,
Python administration panel, pinned-client fetcher and reproducible source /
build materials. Qualification includes simultaneous original-retail, native
and published-browser stock sessions in JK and MotS; see the recorded limits
in the qualification report.
