# Candidate v150 lane (Heavy-Gun Saber-Guard Gate, Rolling Running Force Jumps & High-Ledge Alcove Landings, Stuck `SITH_PF_ONWATERSURFACE` Immunity & Zero Standing Freezes, and Mid-Combat Disarm Force-Pull Recovery)

Candidate `v150` stacks cleanly on `feat/walkway-speed-v149` (`047679ea`, PR #10, [`docs/CANDIDATE_V149.md`](CANDIDATE_V149.md)) without altering the `RED_TACTICS_V3` (`24 → 32 ReLU → 8`) schema/ABI (`native/red_tactics_v2.inc`, `6681691f…`) or `v149`-retrained weights (`bots/weights/red_tactics_v3_elite.txt`, `5966e126…`), the canonical 8-argument `Bot_StandingFloor` signature, `BotTrap` `t->thing = -1` invariants, or the stock `bin/bots-jkweb/`, `web_bots/BUILD.json`, and `web_bots/engine-relink.tar.gz` lane. Driven by live telemetry from 2-hour JKZone Room `1242`, all 4 fixes use 100% general stock JK1 physics, COG, and input rules (zero map-name checks, zero hardcoded coordinates, `0` AI GCC warnings), mirrored bit-exact across native OpenJKDF2 (`candidate-v150.patch`, 21 files) and JKWeb WASM (`unified-v150.patch`, Emscripten `6.0.12` bit-exact, recompiling both `AI/jkBot.c.o` and `Gui/jkGUIMultiplayer.c.o`).

## Candidate v150 Engine & AI Primitives

1. **Heavy-Gun Saber-Guard Gate (`jkBot.c`, `jkBotCombat.inc`)**:
   - Added `Bot_HasHeavierGun(self)` (`Concussion | Rail | Crossbow/Tusken Prod | Repeater`) and hard-gated `canSaberGuard` (both C teacher `teacherSaberBlock` and `RED_TACTICS_V3` Head 4) plus `Bot_SelectWeapon`'s `saberGuardUntil` override on `!hasHeavierGun`, while keeping close offensive saber (`< 0.55u` Super-Grip / `Bot_CloseSaberOpportunity`) intact and appending `wep=%d` to `BOT_SABER_GUARD` telemetry.
   - Eliminated loaded-heavy-gun defensive saber swaps from `26.4–43.8%` on `v149` to **`0 / 200` (`0.0%`)** across all `31/31` 4-auditor sign-off matches (plus `0 / 31` in dev H2H and `0` across all 4 live WASM seats).
2. **True Rolling Running Force Jumps & High-Ledge Alcove Landings (`jkBotRunJump.inc`, `jkBotForce.inc`, `jkBotNavigation.inc`)**:
   - **Root cause of high-ledge misses fixed**: `jkBotForce.inc` previously ran flat-ground `Bot_SafeMaxForceJumpHold(..., /*allowLandingDmg=*/0)` during active RunJump charges because `nav.runPhase` was unchecked, truncating Force Jump holds `50–70 ms` early (`fjCeilCapped` at `pace = 1.44` vs `2.01`). Guarded with `!nav.runPhase && !nav.runHeld` while preserving `100%` of `#112` combat/nav overhead ceiling safety (`fj_tap == fj_tr` across every match).
   - Tightened `RunJump_Lift` high-ledge `shortTol = dz > 0.35f ? 0.06f : 0.22f` (rejecting underpowered `boost = 0` plans) with `high = Bot_Min(0.35f * jumpRank, 1.38f)` plus diagonal `preferBoost` and angled runway probes in `Bot_RunJumpSolve`.
   - Rewrote `Bot_RunJumpMove` for true rolling human execution: removed the `3s` Force-Speed-expiry freeze (`nav.runSpedAt`), removed the `vel <= 0.05` dead-stop brake and `1.05s` standing charge freeze, added rolling Phase-0 approach + on-the-move Force Jump charge + full-speed lip release + launch-tick `vel.z >= 1.2f` protection against false `"knocked-off"` aborts (`0/14` Room `1242` alcove misses → **`11/14` `m10` high-ledge `ok=1` climbs in MP2, `5/5` at `1×` real-time, `0` Force-Speed/dead-stop freezes, and `0` `knocked-off` aborts**).
3. **Stuck `SITH_PF_ONWATERSURFACE` Immunity & Zero Standing Freezes (`jkBot.c`, `jkBotCombat.inc`, `jkBotForce.inc`, `jkBotNavigate.inc`, `jkBotRunJump.inc`)**:
   - Added `Bot_ActuallyOnWaterSurface(self)` (verifying underwater sector, water `attachedSurface`, or deep water directly below) across `Bot_Runway`, `Bot_TryMovementSpeed`, `Bot_Combat`, `Bot_SaberHeavy`, `Bot_FireGunShot`, `Bot_NavDirectMove`, `Bot_Navigate`, and `RunJump_SurfMove`, eliminating stuck `0x100000` dry-land walk streaks after water deaths (`m10` `2v2` `run%` **`76.4% → 86.9%`**, `4`-seat JKWeb `run%` **`87.9% → 92.5%`**).
   - Rewrote `Bot_HighGroundAnchorMove` to probe inward steps away from narrow ledge lips and return `0` (never `1` with `{0, 0, 0}`) when boxed in, and eliminated dodge-hop grounded charge brakes, `Bot_Move` corner freezes, `BOT_ROUTE_JUMP` edge pacing, and zero-axis saber/arming stalls (`still_10s` slashed **`-80%` to `-100%`** across TDM/MP1/MP2/JKWeb).
4. **Mid-Combat Force-Pull Recovery of Disarmed Weapons (`jkBot.c`, `jkBotForce.inc`)**:
   - Added an alive-tick self-disarm detector (`prevHeavyMask & ~heavyMask -> bot.disarmedUntil = bot.now + 3.5f; nextItemPull = 0`), mid-combat `Bot_TryItemPull(self, 1)` bypassing the `240`-mana Absorb reserve under urgent self-disarm, and permitted `Bot_ItemPullTick` phases 1–2 with `target != NULL` strictly for high-value loose dropped weapons (`Bot_LooseWeapon && Bot_LooseValue >= 10`, zeroing `FIRE1/FIRE2` while aiming and releasing immediately on `matched`) while preserving standard `"aim-fight"` aborts on static map pickups (**`514 / 601` = `85.5%` item-pull catches** across the 31-match sign-off battery with live mid-combat `+fp*` heavy-weapon recoveries and `0` pull suicides).

## Frozen Build & Reproducibility Pins

All hashes below were verified bit-exact across two independent builds (native GCC `15.2.0` with `0` AI warnings `-Werror=implicit-function-declaration`, and JKWeb Emscripten `6.0.12`) and cross-checked on disk with `sha256sum`:

| Artifact | SHA-256 |
| --- | --- |
| Frozen `v149` baseline `jk-bot-client` (reference H2H opponent, `9,174,112` B) | `b5bf2ee9b79aef7f2e47f2171f52d399255fb1ab902105d17160f61837f46fd3` |
| `native/candidate/candidate-v150.patch` (`21` files, `13,083` lines, `0` AI GCC warnings) | `fc86d2b9062168e9c1880e1ae58363a698748614a543b60b3d6c73b2d612d564` |
| `native/red_tactics_v2.inc` (unchanged V2/V3 schema) | `6681691fafad4b22da0675ec151a60fcbe534ffba4ce991f990ea116e7a9f088` |
| `native/red-candidate-build.json` (native candidate receipt) | `d3abcc2a02b9b9eb4e1ad62d8acab427f25ce1501d1f1345b11b8c9bfbb591b3` |
| `native/build_red_candidate.py` (native candidate builder) | `69fd13400beb82c20e997433070f0ee4cc48ef55c47dcaaf7a9a96cc089d21f7` |
| Native `v150` `jk-bot-client` (bit-exact across 2 independent builds, `9,186,656` B) | `d809e5fdbf9f36883442660bdc495be13963cd014fbb978757064931cbcc16be` |
| `bots/weights/red_tactics_v3_elite.txt` (unchanged `v149` V3 weights, `5,121` B) | `5966e126bd9102c9a3da2dc3317cb35b9ba02fdf4b813fe4aaf817a36b988d1d` |
| `bots/weights/red_tactics_v3_elite.meta.json` | `b512c4b560ae2b453d05da526b13f3a4e816044f3b7e2c7a48be21c1e96cceca` |
| `web_bots/candidate/unified-v150.patch` (`17` files incl. `red_tactics_v2.inc`, zero `.orig`, `12,545` lines) | `b2652fdf86b26aad34a00aeaad2685bd3865213da9ad90e687a9aa2541bc7059` |
| `web_bots/candidate/build_unified_v150.py` (relinks PR #8 `rdCache` archive `92a0489e…`) | `c575295e85974d95caeb0faf51e596d6702627cdaf751c2ba48e82b9ba7c9c6f` |
| JKWeb WASM `jkBot.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `58580ff421ed6d93ae3e4e93baa219822860975d6bb3a2cbe1e69cb62cc01f0a` |
| JKWeb WASM `jkGUIMultiplayer.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `6893c5c09b84fd58677c61a7f4d56046a5d79815faf2314a44dc44ae737a18a4` |
| JKWeb WASM `openjkdf2.wasm` (Emscripten `6.0.12`, bit-exact, `4,340,319` B) | `b6d16d6de56027d0aee716412590521795138f1e9f9f0f4675789260afbe40a8` |
| JKWeb WASM `openjkdf2.js` (Emscripten `6.0.12`, bit-exact, `573,024` B) | `307e1bc1a7870f5b75271afe154f17eae171e80da495e9ee0459741d567d1c14` |
| `native/tests/run_v150_unit_tests.py` (4-fix standalone `v150` C unit suite) | `c03dc353945623d67507c87d212c0983915c55dcf64eb9bd317174f15afacc39` |

## Development H2H (`12/12` Native) & 4-Seat `60s` Live JKWeb Benchmark

- **12-Match Development Native H2H (`v150+V3` vs frozen `v149+V3` `b5bf2ee9…`, `5966e126…`)**: **`v150` WON `6–4–2`**, **`31K/29D (net +23)` vs `21K/35D (net +17)` (`+48%` PvP kills)**:
  - `m10` FF Guns (`4m`): **`3–0–1` (`15K/10D` vs `9K/16D`)**, `run%` `85.6%` vs `79.6%`, `run_no[0]` **`21.5s` vs `48.2s` (`-55%`)**; `m10` Concussion alcove RunJumps **`3/4` (`75%`, plus `5/5` in 4-bot smoke)** & `12/14` (`85.7%`) total RunJumps; `0/31` (`0.0%`) loaded-heavy saber guards vs `32/73` (`43.8%`) on `v149`; live mid-combat `+fprailgun:caught:tgt=2` & `+fprepeatergun:caught`.
  - `m2` FF Guns (`2m`): `1–1–0` (`6K/7D` vs `4K/7D`, `run%` **`66.6%` vs `52.3%`**); `m4` FF Guns (`2m`): `1–1–0` (`3K/4D` vs `1K/5D`, `70/70`); `m10` NF Sabers (`2m`): `0–1–1` (`run% 90.4%`, `0` still pairs); `c3` CTF FF Guns (`2m`): `1–1–0` (`146/161`, `0` drownings).
- **60s 4-Seat Local JKWeb `m10.jkl` Benchmark (`lily,t800,jan,yun`, RTX 5070 Ti + Joiner Zero-Render + `--tactics-model`)**:
  - **`60.0s` game in `60.14s` wall (`0.998×`)**, locked **`58–60 FPS`** across all 4 seats (`dt_med = 0.017s`, `dt_max = 0.017–0.018s`, **`0` frames `> 36 ms`**), `4/4` V3 `ready` (`5966e126…`), crisp 3D `lily-final.png` (`640×360`, `99.9%` non-black) + canon yellow `Bot_Yun` saber.
  - **`0` loaded-heavy saber guards**, **`92.5%` mean on-foot `run%`** (`lily 86.0%, t800 94.4%, jan 92.7%, yun 96.8%`, **`+4.6 pp` over `v149`**), **`0` `still_10s` across all 4 seats**, rolling RunJump `2→159` `1/1` (`ok=1`), and live WASM loose-weapon catches (`+fpconcrifle:caught`, mid-combat `+fpcrossbow:caught:tgt=1`, `+fprepeatergun:caught`).
- **JKWeb Host `--score-limit` & `--cycle-maps` Multi-Map Rotation (`web_bots/headless.py`, `web_bots/serve.py`, `web_bots/client.js`, WASM `jkGUIMultiplayer.c` & `jkBot.c`)**:
  - Added optional host-only `--score-limit` (`0..999`, default `0`, setting stock `MULTIMODEFLAG_SCORELIMIT` & `sithNet_scorelimit`) and `--cycle-maps` (default `False`, clearing `MULTIMODEFLAG_SINGLE_LEVEL` so stock `JK1MP`/`JK1CTF` episodes loop continuously, and raising `headless.py` `pump()` `drop_grace` from `20s → 90s` across the stock `30s` `jkGuiMultiTally` scoreboard). Defaults emit zero extra env vars (100% backwards-compatible).
  - Hardened WASM map transitions against `dlmalloc` `SithWorld*` pointer reuse (`webBotSectors`, `webBotMap`, `webBotLastGameMs` + `bot.worldSectors`/`bot.worldMap`) and reset all `bot.now`-relative timers, dangling `botUseSurface`/`botUseThing` pointers, and `redV2` logging state inside `jkBot_OnJoined()`.
  - **Live 4-Seat Local JKWeb E2E Cycle Proof (`--score-limit 2 --cycle-maps`, `--hit-rules hit-what-you-see`, `lily,t800,jan,yun`, `150s` wall)**:
    - `BOT_WEB_HOST netcode=2 episode=JK1MP map=m10.jkl seats=8 mode=ff-guns rank=8 score_limit=2 cycle_maps=1`
    - All 4 seats played through **3 maps in one continuous session (`m10.jkl → m_boss15.jkl → m_boss17.jkl`, `world_epoch` `1 → 2 → 3`)** with **0 crashes, 0 dropped seats, 0 false `watch_seat_dropped`, 0 browser errors, and 0 loaded-heavy saber guards**.
    - All 4 seats reset scores to `0` on each new map, rebuilt nav graphs cleanly (`m_boss15.jkl` `16/16` items on `lily`/`t800`/`yun`, `15/15` anchored on `jan`), ran locked at `58.8–62.5 FPS` (`dt_max = 0.017s`), and rendered crisp 3D on map 3 (`lily-final.png`, `640×360`, `99.9%` non-black, `316 KB`).

## Independent 4-Auditor Sign-Off (`31/31` Matches vs Frozen `v149+V3`)

Four independent domain auditors verified `v150+V3` (`d809e5fd…` + `5966e126…`) against frozen `v149+V3` (`b5bf2ee9…` + `5966e126…`) across **`31/31` matches** (`6` 2v2 TDM + `6` MP1 H2H + `14` MP2 H2H + `5` CTF including `5` real-time `1×` matches): **`0 / 200` (`0.0%`) loaded-heavy saber guards**, **`0` Force-Speed/dead-stop RunJump freezes**, **`0` `knocked-off` aborts**, **`514 / 601` (`85.5%`) item-pull catches**, **`0` TDM TKs**, **`fullhp_hp == 0`**, **`nav_dryDuck == 0`**, **`0` Sabers mines**, **`0` CTF drownings**, **`0` unintended `< 0.15s` Force Jump taps**, and **`100%` V3 `ready`**.

### Track A — 2v2 TDM Confirmation (`tdm-auditor`, `6/6` First-Pass PASS)

Matched 6-match progression (`v149` → `v150`, `180s` `rate=0`; `/root/adjoin-mega-runs/v150-verify/tdm/summary.json`):

| Match (`2v2`, `180s`, `r0`) | EK (`149→150`) | TK (`149→150`) | Sui / Env (`149→150`) | On-Foot `run%` | `run_no[0]` | Dry `spd%` | Conf (`tm`) | SG (`hvy`) | RJ (`ok/ln`) | Throw (`v/cr/k`) + Ltg |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `m2` `ff-guns 0x100` | `17 → 12` | **`0 → 0`** | `3/0 → 4/1` | `69.4% → 68.3%` | **`38.0 → 31.7s`** | **`91.3% → 91.6%`** | `3(0) → 4(0)` | `47 (0)` | `0/0` | **`3/8/1`** + `9` |
| `m4` `ff-guns 0x100` | **`7 → 9`** | **`0 → 0`** | `3/2 → 5/1` | **`52.2% → 56.7%`** | **`31.6 → 23.5s`** | **`81.9% → 83.8%`** | **`12(0) → 4(0)`** | `14 (0)` | **`1/1`** | **`3/4/1`** + `11` |
| `m5` `ff-guns 0x100` | `9 → 9` | **`0 → 0`** | `2/0 → 4/0` | `75.5% → 72.1%` | `26.4 → 28.7s` | **`96.3% → 97.8%`** | `10(0) → 10(0)` | `23 (0)` | `0/2` | `0/0/0` + `4` |
| `m10` `ff-guns 0x100` | **`15 → 17`** | **`0 → 0`** | **`0/0 → 0/0`** | **`76.4% → 86.9%` (`+10.5`)** | **`61.5 → 22.0s`** | **`86.6% → 94.0%`** | **`5(0) → 4(0)`** | `35 (0)` | **`4/7`** | `0/0/0` + `16` |
| `m5` `ff-guns 0x102` | `13 → 9` | **`0 → 0`** | **`2/0 → 0/0`** | `71.4% → 70.8%` | `34.6 → 35.3s` | **`94.9% → 96.7%`** | **`14(0) → 8(0)`** | `30 (0)` | **`2/2`** | `3/14/0` + `4` |
| `m_boss15` `ff-sabers 0x100` | **`6 → 8`** | **`0 → 0`** | `2/0 → 0/5` | **`51.5% → 66.6%` (`+15.1`)** | `42.8 → 42.2s` | **`85.5% → 92.4%`** | **`9(1) → 2(1)`** | `0 (0)` | `0/0` | **`20/44/3`** + `27` |
| **Total (`6m`)** | `67 → 64` | **`0 → 0`** | `12/2 → 13/7` | **`66.8% → 70.6%` (`+3.8`)** | **`234.9 → 183.4s`** | **`89.5% → 92.7%`** | **`53(1) → 32(1)` (`-40%`)** | **`149 (0)`** | **`7/12`** | **`29/70/5k` + `71` ltg** |

- **`0 / 149` loaded-heavy saber guards**, **`still_10s = 0` across all `24/24` bots**, **`227 / 276` (`82.2%`) item-pull catches** (`7` live `+fp*` dropped-weapon combat catches), **`0` TKs total** (`5` lethal Force Throw enemy kills), and `fj_tap (< 0.15s) = 1 ([0.06s]) == fj_tr = 1`.

### Track B — Stock DM H2H Confirmation: `m2`, `m5`, `m_boss17` (`mp-auditor-1`, `6/6` First-Pass PASS)

Seat- and join-order-swapped H2H (`v150+V3` vs frozen `v149+V3`, `180s` `rate=0`; `/root/adjoin-mega-runs/v150-verify/mp1/summary.json`):

| Suite (`n`) | W–L–D (`D`/`L`) | PvP K (`v150` vs `v149`) | SD (`fan/fall`) | Run% (`v150` vs `v149`) | Diag% | Spd% | Conf (`vent`) | Key Checks |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `m2` `ff-guns` (`2`) | `1–1–0` (`1–0`/`0–1`) | `3` vs `4` | **`0` vs `0`** | **`72%` vs `52%` (`+20`)** | **`69%` vs `50%`** | **`94%` vs `89%`** | **`0` vs `11` (`0` vs `10`)** | `still_10s 0v6`, `ip=26/34`, `0` falls |
| `m5` `ff-guns` (`2`) | `0–2–0` (`0–1`/`0–1`) | `0` vs `4` | `1` vs `1` (`1v1/0`) | **`73%` vs `66%` (`+7`)** | **`60%` vs `53%`** | `96%` vs `99%` | **`6` vs `14`** | `nav 120/125/129`, `ip=51/60`, `rj 1/1` |
| `m_boss17` `ff-guns` (`2`) | `0–0–2` (`0–0–1`/`0–0–1`) | `2` vs `2` | **`0` vs `0`** | `84%` vs `85%` | `70%` vs `72%` | **`96%` vs `95%`** | **`2` vs `3`** | **`item 15` `2/2` (`100%`)**, `rj 5/6` |
| **Total (`6`)** | `1–3–2` | `5` vs `10` | **`1` vs `1` (`0` falls)** | **`76.5%` vs `66.7%` (`+9.8 pp`)** | **`66.4%` vs `57.8%`** | **`95.4%` vs `94.2%`** | **`8` vs `28` (`-71%`)** | **`still_10s 2` vs `12` (`-83%`)**, `maxGap 62.2 ms` |

- **`0 / 24` (`0.0%`) loaded-heavy saber guards** vs `14 / 53` (`26.4%`) on `v149`, **`6 / 7` (`85.7%`) `ok=1` RunJump landings** (`0` `knocked-off` aborts vs `2` on `v149`), **`88 / 105` (`83.8%`) item-pull catches** (`+72.5%` over `v149`), and `fj_tap (< 0.15s) = 0 == fj_tr = 0`.

### Track C — Core Stock DM + JHS H2H Sign-Off: `m4`, `m10`, `m_boss15`, `jhs` (`mp-auditor-2`, `14/14` PASS)

Seat- and join-order-swapped H2H (`v150+V3` vs frozen `v149+V3`, `12` `r0` `180s` + `2` `r1` `120s`; `/root/adjoin-mega-runs/v150-verify/mp2/summary.json`):

- **Overall (`14/14`)**: **`v150` WON `7–4–3` (`net 6–3–5`, sum `16` vs `12`)**, **`24K/26D (SD=8)` vs `18K/30D (SD=6)` (`+33.3%` PvP kills; Dark `4–2–2`, Light `3–2–1`)**, **`m10` UNDEFEATED `3–0–2` (`10K/7D SD=0`)**, and confinement cut **`-26.8%` (`30` vs `41`)**!

| Suite (`n`) | W–L–D | `v150` K/D (SD) | `v149` K/D (SD) | Nav (`v150` vs `v149`) | On-Foot `run%` | `diag%` | `spd%` (`drySpd%`) | `rn0` (`v150`/`v149`) | `wet%` (`slips`) | Conf | Mines |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `r0-m10-ff-guns` (`2`) | **`1–0–1`** | **`5/4 (0)`** | `4/5 (0)` | **`41/42`** vs `41/42` | `86.3/88.2%` | `76.4/76.5%` | `76.4%` (`swim+dry`) | `5.1/3.5s` | **`29.6/39.5%` (`5/9`)** | `7/7` | `5/3` |
| `r0-m10-nf-sabers` (`2`) | **`1–0–1`** | **`3/2 (0)`** | `2/3 (0)` | **`41/42`** vs `41/42` | **`92.3/89.4%`** | **`75.3/73.2%`** | — | **`10.3/11.6s`** | **`4.0/6.4%`** (`2/2`) | **`1/3`** | **`0/0`** |
| `r0-m4-ff-guns` (`2`) | **`1–0–1`** | **`5/3 (2)`** | `1/9 (4)` | **`70/70`** vs `70/70` | `52.4/52.8%` | **`42.4/33.4%`** | `86.7/89.3%` | `20.9/10.3s` | `0/0%` | **`10/13`** | `3/2` |
| `r0-bgj-ff-sabers` (`2`) | `1–1–0` | `2/3 (1)` | `2/3 (1)` | **`16/16`** vs `16/16` | **`67.9/59.1%` (`+9`)** | **`62.2/52.4%`** | **`97.8/92.6%`** | `16.9/13.5s` | `0/0%` | **`2/7`** | **`0/0`** |
| `r0-bgj-nf-sabers` (`2`) | `1–1–0` | `2/2 (0)` | `2/2 (0)` | **`16/16`** vs `16/16` | `49.8/69.8%` | `49.8/65.1%` | — | **`14.4/16.1s`** | `0/0%` | **`5/6`** | **`0/0`** |
| `r0-jhs-ff-guns` (`2`) | `1–1–0` | `5/8 (3)` | `5/6 (1)` | **`90/115`** vs `90/115` | `64.0/79.1%` | `60.0/74.3%` | `67.7/81.2%` | `10.9/10.7s` | `0/0%` | **`0/1`** | **`3/11`** |
| `r1-m10-ff-guns` (`1`) | **`1–0–0`** | **`2/1 (0)`** | `1/2 (0)` | **`41/42`** vs `41/42` | **`92.9/85.6%` (`+7`)** | **`79.5/76.4%`** | `71.5%` (**`92.0%`**) | **`1.6/7.8s` (`-79%`)** | `22.3/12.1%` (`5/0`) | `2/2` | `4/1` |
| `r1-m4-ff-guns` (`1`) | `0–1–0` | `0/3 (2)` | `1/0 (0)` | **`70/70`** vs `70/70` | `40.6/68.4%` | `46.9/47.7%` | **`97.4/96.5%`** | `4.8/4.4s` | `0/0%` | `3/2` | **`1/4`** |

- **`0 / 6` (`0.0%`) loaded-heavy saber guards** vs `5 / 13` (`38.5%`) on `v149`, **`15 / 15` (`100%`) RunJump launch rate** with **`11 / 14` (`78.6%`) `m10` high-ledge `ok=1` landings (`5 / 5` = `100%` at `1×`)**, **`still_10s` non-lift freezes cut `-80%` (`5 → 1`)**, **`89 / 94` (`94.7%`) item-pull catches** (`22` weapon/ammo catches + `1` mid-combat `tgt != -1` catch), and `fj_tap (< 0.15s) = 0 == fj_tr = 0`.

### Track D — Stock CTF Confirmation: `c1`, `c2`, `c3` (`ctf-auditor`, `5/5` PASS)

5-match confirmation + direct `c3` H2H vs frozen `v149+V3` (`/root/adjoin-mega-runs/v150-verify/ctf/summary.json`):

| Match | Score / Caps | Joins (`T1/T2`) | Coverage (`T1` / `T2`) | On-Foot `run%` | `spd%` (`dry`) | `rno0` / `rno1` | `still_10s` | Safety & Lifts |
| --- | --- | --- | --- | ---: | ---: | --- | ---: | --- |
| `c1` `1×` `60s` (`150v150`) | **`38–0` (`2/0` caps!)** | **`1.46s / 2.07s`** (`0` `2v0`) | **`85/90` / `85/90`** | **`80.0 / 68.6%`** | **`93.7 / 97.6%`** | `1.4,8.0s` / `0.6,0.2s` | **`0 / 0`** | **`conf=0/0`**, `dE=0`, `drn=0, fl=0` |
| `c2` `r0` `300s` (`150v150`) | `56–75` (**`3/4` caps**) | **`7.58s / 8.60s`** (`0` `2v0`) | **`129/133` / `129/133`** | **`79.1 / 76.4%`** | **`91.7 / 88.2%`** | `10.9,17.3s` / `7.4,7.9s` | `1 / 0` | **`6/6` lifts (`lto=0`)**, **`0` `dE`** |
| `c3` `r0` `600s` (`149R` vs `150G`) | **`4–4` Draw** | `15.33s / 13.09s` | **`146/161` / `146/161`** | `40.0%` vs `47.7%` | **`74.2%` (`101.0%`)** vs `78.1%` | `25.1/1.9s` vs `18.5/3.3s` | `13*` vs `7*` | **`14/14` lifts**, **`0` drn, `0` fl** |
| `c3` `1×` `300s` `m0` (`150R` vs `149G`) | `3–6` | **`8.60s / 9.42s`** | **`146/161` / `146/161`** | **`66.3%`** vs `60.5%` (`+5.8`) | **`77.9%` (`92.5%`)** vs `57.8%` | `6.6/2.9s` vs `5.6/0.4s` | **`0`** vs `1*` | **`14/14` lifts**, **`conf=5v6`**, **`0` drn, `0` fl** |
| `c3` `1×` `300s` `m1` (`149R` vs `150G`) | **`4–4` Draw** | **`9.21s / 7.99s`** | **`146/161` / `146/161`** | `62.8%` vs `69.0%` | **`85.2%` (`102.8%`)** vs `83.2%` | `12.0/0.2s` vs `5.1/5.4s` | `3*` vs `0` | **`14/14` lifts**, **`0` drn, `0` fl** |

- **`0 / 21` (`0.0%`) loaded-heavy saber guards** vs `6 / 15` (`40.0%`) on `v149`, **`110 / 126` (`87.3%`) item-pull catches** (`33` weapon/ammo catches), **`0` drownings**, **`0` start falls**, **`1+2` hybrid exact on all 3 CTF maps**, **`fullhp_hp == 0`**, **`nav_dryDuck == 0`**, **`fj_tap (< 0.15s) = 0 == fj_tr = 0`**.

## Stage 3 — Repository & Standalone Test Suites

- **Native & JKWeb standalone C suites**: **`18/18` PASS** (`9/9` native `v150-src` + `9/9` `jkweb-v150-src`: `run_v150_unit_tests.py` 4 fixes, `run_v149_unit_tests.py`, `run_v148_unit_tests.py`, `run_force_jump_ceiling_tests.py`, `run_bot_loadout_tests.py`, `run_bot_brain_model_tests.py`, `run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`).
- **Python harness, tactics & packaging suites**:
  - `native/tests/test_red_tactics_v2.py` (bit-exact C-vs-Python V2/V3 parity): **`1/1` PASS**.
  - `tests/test_candidate_harness.py` (`ADJOIN_CANDIDATE_BUILD=/root/adjoin-mega-runs/v150-build`), `tests/test_release_packaging.py`, and `tests/test_platform_releases.py`: **`28/28` PASS** (`2` skipped: PowerShell not installed on Linux).
  - PR CI Python suite (`tests.test_bots` through `tests.test_shallow_wading`, 13 modules): **`169/169` PASS** (`3` skipped).
- **Node.js suites**: **`4/4` files (`35/35` tests) PASS** (`test_web_bot_client.js`, `test_panel_ui.js`, `test_spectator_ui.js`, `test_spectator_geometry_ui.js`).
- **Release manifest & checksums**: `python3 scripts/build_release.py --check` PASS (`994` managed files) and `sha256sum -c SHA256SUMS --quiet` **`995/995` (`100%`) PASS**.

## Honest Caveats & Future Follow-Ups

- **Pre-existing `c3` base-tower `sec 693/700` dwells & sunken-fan crouch-brake**: Residual `c3` `still_10s` samples remain confined to symmetric base-tower `sec 693/700` unrouted-drop edge-brakes (with `146/161` reachability and `0` drownings preserved, and `1× m0` confinement cut `21 → 5`); `Bot_GuardGround` sunken `BOT_TRAP_FAN` crouch-braking (`m5` `sec 61`), stock map physics ceilings (`m10` `item 48`, `m5` 4 antigrav weapons, `c3` NF `team=2` `73/161`), pre-existing upstream `tests/test_navigation_candidate.py` receipt mismatch, and stock-only `stock_navigation_replay` remain unchanged.
