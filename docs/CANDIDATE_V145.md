# Candidate v145 lane (Full Bespin 70/70 Reachability, Continuous Strafe-Running & Force Speed, Under-Bridge Escape, Spawn Saber, Faster/Bolder Reactor Trap, Out-of-LOS Sequencer Mines & Reactive Force Sight)

Candidate `v145` builds directly on the opt-in hash-pinned `v144` candidate lane ([`docs/CANDIDATE_V144.md`](CANDIDATE_V144.md)) without altering the `RED_TACTICS_V3` (`24 → 32 ReLU → 8`) weight schema or binary/text ABI (`bots/weights/red_tactics_v3_elite.txt`, `852de604…`). Driven by a 1-hour live 4-bot public JKZone Bespin Mining Station (`m4.jkl`) session (`Room 1216`, `~13,305s` combined alive telemetry across `Darth_Lilitari`, `Bot_T800Hybrid`, `Bot_Red`, and `Bot_BiddyBlas` plus 4 HD gameplay recordings on RTX 5070 Ti), `v145` implements seven strictly stock-mechanics C AI upgrades mirrored identically across native OpenJKDF2 (`candidate-v145.patch`) and JKWeb WASM (`unified-v145.patch`).

## Pre-v145 Live Room 1216 Forensic Audit Summary

A 1-hour public JKZone live match (`v144` WASM, `m4.jkl`, 4 bots at ~55 FPS on RTX 5070 Ti) surfaced seven concrete gaps directly confirmed in telemetry and video:

- **Incomplete map reachability (`reachable_items=57–59/70`, `missing_nodes=1`)**: `item 84` (`concrifle` over closed horizontal sliding floor doors `3x3door_1` in `sec 19`), `items 32/33` (`seqcharge`/`healthpack` in walkable under-lift tunnels `sec 52`/`sec 45`), `items 27/65/66` (`bactatank` on `crate4_5` in `sec 125`) and `85–88` (`railcharges` in `sec 134`), and `items 44/116/117` (`supershield`/`powerboost`/`crossbow` on suspended `2x6catwalk` in `sec 102`) were missing or unreachable in the navigation graph.
- **Under-bridge confinement (`sec 15` = `208` of `376` total `BOT_CONFINED` events, `55.3%`)**: bots stuck under the central bridge rarely triggered Force Jump escape (or NF drop-out) and repeatedly stalled or slid off edges (`sec 19` floor hatch also logged `58` confinements, `sec 52` logged `19`).
- **Mid-path stopping and low strafe-run / Force Speed uptime**: across `7,318.7s` on-foot and `13,304.7s` alive time, bots sprinted only `30.2%` (`run=2,213.1s`), diagonal strafe-ran only `12.5%` (`diagonal=915.3s`), and kept Force Speed active only `55.0%` (`speed_up=7,315.4s`) because `v144`'s single-side `0.26u` shoulder check in `Bot_GuardGround`, `Bot_Move` sidesteps, `Bot_ArmingMove` direct pickups, `Bot_InvestigateSound`, and `Bot_TryMovementSpeed`'s strict `0.60u` full-body corridor check stripped sprint/speed on safe walkways.
- **Proactive Force Sight mana drain (`sight_up=96.0%`, `12,776.0s` / `13,304.7s`)**: continuous proactive Force Sight burned Force pool constantly and was requested to be reverted to reactive-only Force Seeing (blind / persuaded enemy).
- **FF spawn Bryar overuse**: weapon samples showed Bryar Pistol (`weapon=2`) held `421` times vs Lightsaber (`weapon=10`) `232` times, even in close FF skirmishes immediately off spawn when saber mobility, deflection, and damage outperform Bryar.
- **Bespin reactor trap under-use and slow escape**: across 4 bot-hours, bots triggered the reactor trap only **`1` time** total and logged only **`2` escapes** (`m4_reactorthrust.cog` calls `DetachThing()` immediately on `cel==1`, causing grounded-only `Bot_TrapEscape` to bail out until landing!).
- **Sequencer mines under-used (`8` total mines placed across 4 bot-hours)**: the second `seqcharge` in `sec 52` was unreachable under the lift deck, and `jkBotOrdnance.inc` had no safe out-of-LOS lift/choke mine placement routine.

## Candidate v145 Engine & AI Primitives

All seven upgrades are implemented in `src/AI/` (`jkBot.c`, `jkBotCombat.inc`, `jkBotForce.inc`, `jkBotHearing.inc`, `jkBotNavigate.inc`, `jkBotNavigation.inc`, `jkBotOrdnance.inc`, `jkBotTraps.inc`) using strictly general stock physics and geometry (zero map-name cheats or custom maps) and mirrored cleanly across native OpenJKDF2 (`candidate-v145.patch`, 13 AI files) and JKWeb WASM (`unified-v145.patch`, 13 AI files):

1. **Full General Reachability — `70/70` Bespin Items (`missing_nodes=0`) (`jkBot.c`, `jkBotNavigation.inc`, `jkBotNavigate.inc`)**:
   - **Standable closed horizontal floor doors (`Bot_StandableFloorDoor`, `Bot_OnFloorDoor`)**: `Bot_FloorProbe` now recognizes flat standable closed horizontal sliding floor doors (`loadedFrames==2`, `hitNorm.z >= 0.55`), anchoring `item 84 concrifle` in `sec 19` over `3x3door_1`, blocking bogus drop-through edges in `Bot_DropArcClear` while standing on closed doors, and issuing `INPUT_FUNC_JUMP=1` on `ACTIVATE` inside `Bot_DeadEnd` so `SITH_ATTACH_THINGFACE` detaches cleanly when the floor door parts instead of riding the sliding leaf into the wall.
   - **Walkable under-lift tunnels vs real crush pits (`Bot_InLiftPit`, `Bot_InLiftShaftXY`)**: distinguishes walkable under-lift spaces where the lift's lowest frame bottom clears standing head (`lowBottom >= foot + 0.21f`, e.g., Bespin `sec 52` `seqcharge` and `sec 45` `healthpack` under `3x3elev`) from genuine crush pits (like C3 lift shafts), raises `recessedPit` threshold `0.05f → 0.18f` (`sec 69`/`sec 91`/`sec 120`), and guards `Bot_DropArcClear` and `Bot_DeadEnd` against dropping into vertical lift shafts.
   - **Static `3DO` crate/ledge jumps (`Bot_ArcClear`, `Bot_FullForceJump`)**: models stock JK airborne foot-tuck clearance (`BOT_FOOT_HEIGHT - moveSize = 0.055u`, `maxRise = 0.32f`) so normal NF jumps cleanly reach `0.300u` `crate4_5` tops (`items 27, 65, 66` in `sec 125`; `items 85–88` in `sec 134`), backed by ceiling-skimming `Bot_FullForceJump` in FF.
   - **Suspended catwalk rim drops & vertical graph connectivity (`Bot_DropArcClear`, `Bot_BuildGraphStep`)**: reserves vertical cross-sector candidate slots (`vertUp[3]` / `vertDown[3]`) alongside same-floor neighbors and validates rim walk-off drops across short horizontal gaps (`Bot_DropArcClear`), cleanly connecting suspended `2x6catwalk` (`items 44, 116, 117` in `sec 102`).
2. **Under-Bridge Force Jump & NF Drop Escape (`jkBot.c`, `jkBotNavigate.inc`)**:
   - Calls `Bot_RecoveryForceJump(..., forceEscape=1)` directly from dry-ground `Bot_Confinement` with overhang open-sky step-out routing so FF bots Force Jump out of under-bridge wedges (`sec 15`) instead of grinding walls.
   - In NF (`!force`), allows `strikes >= 2` controlled drop-out to survivable lower chambers (capped at `2.15f` non-`FALLDEATH` drops, never into vertical lift shafts).
3. **Continuous Strafe-Running & Force Speed with Lethal-Abyss Catwalk Guard (`jkBot.c`, `jkBotNavigate.inc`, `jkBotForce.inc`, `jkBotHearing.inc`)**:
   - Replaces `v144`'s aggressive single-side `0.26u` shoulder sprint-stripping in `Bot_GuardGround` with `narrowBeam` (drops on BOTH lateral sides) plus `nearLethal` (no safe floor within `BOT_MAX_DROP = 1.55u`), keeping Bespin's lethal abyss catwalks (`sec 35/36/37` over `sec 87` `FALLDEATH`) and deep shafts guarded while enabling full diagonal strafe-running on ordinary walkways and balconies.
   - Suppresses `Bot_TryCombatJump` when standing on narrow unrailed catwalks (drops on both lateral shoulders, completing the `v144` follow-up).
   - Enables continuous diagonal strafe-running across `Bot_Navigate` (`brake = min(RUN_BRAKE, 0.26f)`, `moveBoost` gated by `Bot_RunSafe(self, desired, 1)`), `Bot_Move` sidesteps, `Bot_ArmingMove` direct pickups, `Bot_InvestigateSound`, and item-pull approaches, plus 1-tick floor-seam skim preservation in `Bot_Runway`.
   - Broadens `Bot_TryMovementSpeed`: accepts `SITH_ATTACH_THINGFACE`, permits walk/jump/drop/gate legs, replaces strict `0.60f` full-body corridor veto with `Bot_RunSafe(self, direction, 0) || Bot_GroundCorridor(..., 0.34f, 0)`, and tightens retry cadence to `0.18s`.
4. **Revert Proactive Force Sight (`jkBotForce.inc`, `jkBotTactics.inc`)**:
   - Restores `Bot_NeedsSeeing` to reactive-only Force Seeing (active blind / persuaded enemy) and sets `botForceSightUpkeep = 0`, preserving the `RED_TACTICS_V3` (`24 → 32 → 8`) schema and weights intact.
5. **FF Spawn Weapon Selection — Lightsaber over Bryar (`jkBotCombat.inc`)**:
   - In FF gun modes when holding no real gun yet (`!hasRealGun`, dry), scores Lightsaber `38` roaming / `42` in `< 1.8u` combat against non-splash opponents (beating Bryar `32`), retaining Bryar at `>= 1.8u` or vs Concussion/Rail splash, and immediately yielding once any real gun is picked up.
6. **Bespin Reactor Trap — Airborne/Proactive Escape & Wider Upper-Deck Triggers (`jkBotTraps.inc`, `jkBot.c`)**:
   - Detects firing immediately via `t->live || Bot_TrapCel(t) == 1`, removes the grounded-only `SITH_ATTACH_SURFACE` guard for `BOT_TRAP_REACTOR` so airborne air-control + full diagonal sprint + Force Speed escape engages immediately after `m4_reactorthrust.cog` calls `DetachThing()`, and adds proactive chamber flee when an opponent nears the switch (`< 0.85u`) while the bot is inside the reactor room.
   - Widens reactor trigger engagement (`reach = max(TRAP_USE, 8.0f)`, `reactorDuck` radius `4.5f`, `0.20s` near-reactor consider cadence, `1.75×` chance boost, `1.5s` retry) and avoids aborting at the switch when an enemy is inside or within `0.55u`.
7. **Out-of-LOS Lift/Choke Sequencer Mines (`jkBotOrdnance.inc`)**:
   - Adds `Bot_ChokeMineSpot` (strictly out-of-LOS, aborting immediately on `"fight"`, enforcing `Bot_OwnMines() < 3`, `1.0u` hazard spacing, and `10s` cooldown) to place mines outside lift landings, doorway frames, and passed guarded powerups, paired with the newly reachable second `seqcharge` in `sec 52`.

## Frozen Build & Reproducibility Pins

| Artifact | SHA-256 |
| --- | --- |
| Frozen `v144` baseline `jk-bot-client` (reference opponent) | `3a0ffc7a4618182145096f59a4ed9ccd2a478f1bb21fe35966a014fffc27bb40` |
| `native/candidate/candidate-v145.patch` (`13` AI files, `0` gcc warnings) | `8dc5f871437d136f65ab398f316c4602fd800ba0d0e80bafff3ff8ea18e52e17` |
| `native/red_tactics_v2.inc` (unchanged schema) | `6681691fafad4b22da0675ec151a60fcbe534ffba4ce991f990ea116e7a9f088` |
| Native `v145` `jk-bot-client` (`native/red-candidate-build.json`, bit-exact across 2 builds) | `f106597275fd2e2f64b0b590b2f369f99f4907564cdfb68f3f5b555214747816` |
| `bots/weights/red_tactics_v3_elite.txt` (unchanged V3 weights, `5,088` B) | `852de6043e70d4344317bcbe0cc5f8c71351a37170b7a3faf5ebe35196fcc39c` |
| `web_bots/candidate/unified-v145.patch` (`13` AI files, zero `.orig`) | `bfef10a296170113afcc0ceb5409d215d4214b5ce1b5fd780a02406fa0513802` |
| `web_bots/candidate/build_unified_v145.py` | `a489e2e47f147b2447b6e61d7c3a409c0a6ddb43a8585c16699383b7ece3fda8` |
| JKWeb WASM `jkBot.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `0fb3174317454b8abeb7bdce743beed8befbd50daac61b012983a3212af4007e` |
| JKWeb WASM `openjkdf2.wasm` (Emscripten `6.0.12`, bit-exact across 2 builds) | `c9db77ee7656950fa78f5cfad49889a8ec44b6ed36f7d2b57f12fb7ed8913684` (`4,201,756` B) |
| JKWeb WASM `openjkdf2.js` (Emscripten `6.0.12`, bit-exact across 2 builds) | `8309b957478792ed3e4054388b276309b5e773dfd1c6e114bc8b6ea8009001e0` (`573,024` B) |

## Measured Independent Verification Evidence (2026-11-28 / 2026-11-29)

All native counts come from **`34/34` `live_join_and_loadout_verified` receipts** (`22/22` rate-0 + `12/12` real-time `1×`) under `/root/adjoin-mega-runs/v145-verify/` (`stage1_summary.json`, `stage2_summary.json`) using seat- and join-order-swapped head-to-head matchups (`v145+V3` vs frozen `v144+V3`) on owned game files pinned by SHA-256 (`m4.jkl`, `m10.jkl`, `m_boss15.jkl`, `jhs.jkl`, `c3.jkl`). Across all `34/34` `v145` bot runs, `BOT_TACTICS_V2_MODEL` loaded `version=3 mode=learned model=852de604… status=ready` with **`0` rejections** and **`0` weapon autoswitch hijacks**.

### Stage 1 — Native Head-to-Head A/B (`34/34` verified: `22/22` rate-0, `12/12` real-time `1×`)

- **Combined Stage 1 (`34/34`)**: `v145+V3` led frozen `v144+V3` **`18W–10L–6D`** (`19W–10L–5D` counting `r1-c3-ctf` `3–0` CTF score win), **`61K/60D (1.017)`** vs **`43K/70D (0.614)`**, `run 51.1%` vs `40.5%`, **`diagonal 46.1%` vs `19.4%` (`2.4×`)**, **`speed_up 74.3%` vs `47.9%`**, **`sight_up 0.0%` vs `78.4%`**, **`conf 70` vs `167` (`-58%`)**, **`mines 96` vs `20` (`4.8×`)**, **`trap_escapes 29` vs `12` (`2.4×`)**.
- **Rate-0 (`22/22`)**: `v145+V3` won **all 5/5 maps**: **`15W–4L–3D`**, **`52K/38D (1.368)`** vs **`26K/58D (0.448)`** (`2.0×` kills, `3.05×` K/D).
- **Combined Bespin (`m4.jkl`, `16/16` across FF+NF, `r0`+`r1`)**: **`10W–5L–1D`**, **`29K/29D (1.000)`** vs **`19K/34D (0.559)`**, **`70/70` reachable items (`missing_nodes=0`)** vs `v144`'s `57/70` (`missing_nodes=1`), **`57` sequencer mines** vs `5` (`11.4×`), **`25` reactor trap escapes** vs `0`, plus `1` live `r1` reactor spring (`BOT_TRAP event=sprung`) vs `0`.

| Suite (`v145+V3` vs `v144+V3`) | Pace / Duration | Verified | Record (`v145` vs `v144`) | Key Measured Outcomes (`v145+V3` vs `v144+V3`) |
| --- | --- | ---: | --- | --- |
| **Bespin FF (`m4.jkl`)** | `r0` 6×180s | `6/6` | **`5W–1L–0D`**, `12K/9D (self=3)` vs `6K/14D (self=2)` | **`70/70` reachable (`missing=0`)** vs `57/70`; `run 46.8%/39.8%`; **`diag 40.3%/14.4%` (`2.8×`)**; **`spd 89.8%/64.9%`**; `sight 0.0%/95.5%`; `sec15_conf 2/4`; **`mines 29/1`**; **`tesc 5/0`**; **`Bryar:Saber 2:20` vs `26:5`**. |
| **Bespin NF (`m4.jkl`)** | `r0` 4×180s | `4/4` | **`3W–1L–0D`**, `10K/9D (self=3)` vs `6K/11D (self=1)` | **`70/70` reachable (`missing=0`)**; `run 46.2%/41.1%`; **`diag 44.5%/17.9%` (`2.5×`)**; **`sec15_conf 0/5`**; **`mines 14/2`**; **`tesc 12/0`**. |
| **Canyon Oasis FF (`m10.jkl`)** | `r0` 4×180s | `4/4` | **`2W–1L–1D`**, `14K/9D (self=0)` vs `9K/14D (self=0)` | `run 56.5%/38.1%`; **`diag 55.3%/29.4%`**; **`spd 86.5%/74.0%`**; `sight 0.0%/76.2%`; `mines 10/3`; `Bryar:Saber 4:21` vs `16:21`; `11` live `BOT_TRAP event=bait`. |
| **BGJ FF Sabers (`m_boss15.jkl`)** | `r0` 4×180s | `4/4` | **`3W–0L–1D`**, **`8K/0D` shutout** vs `0K/8D` | `reachable_items 9/16` vs `4/16` (`234` vs `149` reachable nodes); `run 52.9%/41.2%`; **`diag 47.4%/13.6%` (`3.5×`)**; **`spd 94.6%/83.5%`**; `sight 0.0%/98.1%`. |
| **JHS FF (`jhs.jkl`)** | `r0` 4×180s | `4/4` | **`2W–1L–1D`**, `8K/11D (self=6)` vs `5K/11D (self=3)` | `reachable_items 90/115` vs `89/114`; `run 69.6%/50.9%`; **`diag 66.8%/29.3%`**; **`spd 78.8%/61.1%`**; **`conf 6/21` (`-71%`)**; **`mines 29/12`**; **`Bryar:Saber 2:23` vs `25:7`**. |
| **Bespin FF (`m4.jkl`)** | `r1` 4×120s (`0.994–1.000×`) | `4/4` | `0W–3L–1D`, `2K/10D (self=4)` vs `6K/4D (self=2)` | `diag 35.6%/16.7%`; **`spd 91.8%/61.3%`**; `sight 0.0%/92.5%`; **`mines 10/0`**; **`tesc 6/0`**; **live reactor `sprung=1`** vs `0`; `Bryar:Saber 3:8` vs `11:3` (see Honest Caveats). |
| **Bespin NF (`m4.jkl`)** | `r1` 2×120s (`1.0000×`) | `2/2` | **`2W–0L–0D`**, **`5K/1D (self=0)`** vs `1K/5D (self=0)` | `diag 43.7%/21.8%`; `mines 4/2`; `tesc 2/0`. |
| **Canyon Oasis FF (`m10.jkl`)** | `r1` 2×120s (`1.0000×`) | `2/2` | `0W–2L–0D`, `1K/7D (self=0)` vs `7K/1D (self=0)` | `diag 55.2%/17.9%`; **`spd 86.4%/66.8%`**; `sight 0.0%/80.3%`; `4` live `bait` + `1` `sprung` (see Honest Caveats). |
| **BGJ FF Sabers (`m_boss15.jkl`)** | `r1` 2×120s (`1.0000×`) | `2/2` | `0W–1L–1D`, `0K/4D (self=1)` vs `3K/1D (self=1)` | `run 41.5%/20.0%`; `diag 35.8%/15.8%`; **`spd 96.6%/55.8%`**; `sight 0.0%/96.9%` (see Honest Caveats). |
| **C3 CTF (`c3.jkl`)** | `r1` 2×600s (`0.9987–0.9989×`) | `2/2` | **`1W–0L–1D` frags (`1K/0D` vs `0K/1D`), `2–0` CTF score (`22–0`)** | **`match-0000`: `v145` (Red) wins `19–0` with live `1×` `Red Team Captured The Flag!`**; `match-0001`: `v145` (Gold) wins `3–0`; **`spd 80.9%` vs `4.3%`**; **`conf 10` vs `114` (`-91%`)**. |

### Stage 2 — Bit-Exact JKWeb WASM Parity & Live Headless Chromium WebGL (`4/4` PASS)

Two independent Emscripten `6.0.12` builds (`build_unified_v145.py`) produced bit-exact `jkBot.c.o`, `openjkdf2.wasm`, and `openjkdf2.js`, and all **`4/4` live 60s Chromium WebGL matches** via pinned `relay.py` exited `rc=0` with `0` page/JS/WASM/WebGL errors, `0` discarded nav frames, and `0` proactive `BOT_FORCE_INPUT_SIGHT` activations:

| Map | Duration | Verified | Key Measured Outcomes (`lily` / `red`) |
| --- | ---: | ---: | --- |
| **Bespin Mining Station** (`m4.jkl`) | `60s` | PASS | `lily 68.9s / red 60.8s`; `disc=0/0`; **`BOT_NAV_COVERAGE ... items_total=70 anchored_items=70 reachable_items=70 missing_nodes=0` confirmed inside WASM** (`nodes=730, reachable_nodes=585`); `BOT_LIFT=16/4`; `BOT_TRAP=2/1`; `BOT_MINE=0/1`; `BOT_FORCE_INPUT_SIGHT=0/0`; `errors=0`. |
| **Canyon Oasis** (`m10.jkl`) | `60s` | PASS | `lily 65.5s / red 60.6s`; `disc=0/0`; `BOT_RUNJUMP=59/79`; `reachable_items=40/42`; `BOT_TRAP=2/2`; `BOT_FORCE_INPUT_SIGHT=0/0`; `errors=0`. |
| **JHS** (`jhs.jkl`) | `60s` | PASS | `lily 71.9s (1K/1D) / red 60.6s (0K/1D)`; `disc=0/0`; `BOT_CONFINED=0/0`; `BOT_TRAP=7/13`; `BOT_MINE=1/1`; `BOT_FORCE_INPUT_SIGHT=0/0`; `errors=0`. |
| **C3 CTF** (`c3.jkl`) | `60s` | PASS | `lily 74.5s (team 1) / red 60.6s (team 2)`; `disc=0/0`; `BOT_LIFT=14/14`; `BOT_RUNJUMP=76/27`; `BOT_FORCE_INPUT_SIGHT=0/0`; `errors=0`. |

### Stage 3 — Repository & Standalone Test Suites

- **Python unittest (`discover -s tests`)**: `724/725` PASS (`12` skipped), plus `native/tests/test_red_tactics_v2.py` PASS (`1/1`, bit-exact C-vs-Python parity).
- **Node.js suites**: `4/4` PASS (`test_web_bot_client.js`, `test_panel_ui.js`, `test_spectator_ui.js`, `test_spectator_geometry_ui.js`).
- **Native C standalone suites (`v145-src`)**: `5/5` PASS (`run_bot_brain_model_tests.py`, `run_bot_loadout_tests.py`, `run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`). Added a 1-line `Bot_StandableFloorDoor` stub in `native/tests/run_candidate_footing_tests.py` so the standalone footing harness compiles with the new floor-door check.
- **JKWeb C standalone suites (`jkweb-v145-src`)**: `3/3` PASS (`run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`).

## Honest Caveats & Future Follow-Ups

- **Short `r1` (`120s`) FF matchups vs proactive-Sight `v144` and self-deaths**: While `v145+V3` won decisively overall (`18W–10L–6D`, `61K/60D` vs `43K/70D`), swept all 5/5 rate-0 maps (`15W–4L–3D`, `52K/38D` vs `26K/58D`), swept `r1-bespin-nf` (`2W–0L`, `5K/1D` vs `1K/5D`), and swept `r1-c3-ctf` (`22–0` with a live `1×` capture), short `120s` real-time `1×` FF duels favored `v144` (`r1-bespin-ff` `0W–3L–1D` `2K/10D`, `r1-oasis-ff` `0W–2L` `1K/7D`, `r1-bgj-ff-sabers` `0W–1L–1D` `0K/4D`). Two real factors explain this honestly: (1) `v144` still runs continuous proactive Force Sight (`92.5%–96.9%` uptime) in those FF duels whereas `v145` reverted proactive Force Sight (`0.0%`) per user preference, and (2) `v145` logged more self-deaths (`17` vs `9` overall, including `4` in `r1-bespin-ff` and `6` in `r0-jhs-ff`, driven primarily by close-range Concussion Rifle splash in tight corridors/newly reachable chambers plus one `sec 37` catwalk fall). Tightening close-range Concussion primary splash gating (`Bot_SelectWeapon` / `Bot_FireGunShot`) and retraining `RED_TACTICS_V3` on `v145` trajectories (with reactive-only Sight and `70/70` Bespin reachability) are clean next steps for `v146`.
- **Single harmless Emscripten Clang warning**: Compiling `unified-v145.patch` under Emscripten `6.0.12` emits 1 `-Wunused-but-set-global` warning on `botForceSightUpkeep` because proactive Force Sight upkeep was disabled (`= 0`) while retaining the `RED_TACTICS_V3` head mapping intact. Native GCC 15.2.0 compiles with `0` warnings.
- **Transient upstream software-renderer crash on headless BGJ**: One initial `r1-bgj-ff-sabers` run aborted inside OpenJKDF2's stock software 3DO clipper (`rdClip_Face3GS` → `sithRender_Draw`, zero `jkBot` frames); re-running `r1-bgj-ff-sabers` cleanly verified `2/2` at `1.0000×`.
- **Pre-existing upstream receipt mismatch**: `tests/test_navigation_candidate.py` remains untouched on `feat/bespin-v145` and fails only because upstream `origin/main` updated `web_bots/BUILD.json` (`f0c52394…`) without updating `qa/navigation-candidate-source.json` (`0b006588…`), as documented in `docs/CANDIDATE_V142.md`–`docs/CANDIDATE_V144.md`.
- **`stock_navigation_replay` include path**: `stock_navigation_replay` was skipped against candidate `v145-src` because candidate `jkBotNavigation.inc` includes `red_transfer.inc`, outside `stock_navigation_replay`'s stock-only include path.
