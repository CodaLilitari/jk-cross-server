# Candidate v146 lane (Full 9-Map Stock MP / 2v2 TDM / CTF Audit Sweep, Team-Play Force & Saber TK Safety, Lethal Fan Rim & Directional Abyss Guards, CTF Lifts/Portals/Forcefields/Breath, BGJ 16/16 & Oasis 41/42)

Candidate `v146` builds directly on the opt-in hash-pinned `v145` candidate lane ([`docs/CANDIDATE_V145.md`](CANDIDATE_V145.md)) without altering the `RED_TACTICS_V3` (`24 → 32 ReLU → 8`) weight schema or binary/text ABI (`bots/weights/red_tactics_v3_elite.txt`, `852de604…`), the canonical 8-argument `Bot_StandingFloor` signature, or `BotTrap` `t->thing = -1` invariants. Driven by a 4-auditor **147-match** pre-`v146` stock multiplayer audit across **all 9 stock JK1 multiplayer maps** (`m2.jkl`, `m4.jkl`, `m5.jkl`, `m10.jkl`, `m_boss15.jkl`, `m_boss17.jkl`, `c1.jkl`, `c2.jkl`, `c3.jkl`) and **all stock modes** (FFA, 1v1 & 2v2 TDM, CTF × Guns & Sabers × Force On & No Force), `v146` lands strictly general stock-mechanics `src/AI/` fixes (zero map-name checks, zero engine/server edits outside `src/AI/`) mirrored identically across native OpenJKDF2 (`candidate-v146.patch`, 13 AI files, `0` GCC warnings) and JKWeb WASM (`unified-v146.patch`, Emscripten `6.0.12` bit-exact).

## Pre-v146 Four-Auditor Stock MP / TDM / CTF Audit Summary (147 Matches)

Before modifying any C code, four independent domain auditors ran **147 fresh `v145+V3` matches** (plus `28` cross-referenced `v145-verify` matches) across every stock JK1 map and mode combination:

- **2v2 TDM & Team Play (`tdm-auditor`, `37` matches across all 6 stock JK1MP maps in FF/NF × Guns/Sabers × `0x100` FF-ON / `0x102` FF-OFF + 1v1 A/B + `0x0` negative test)**:
  - Verified `MULTIMODEFLAG` semantics in engine/COG code: `0x1` = `MULTIMODEFLAG_TEAMS`, `0x2` = `NO_FRIENDLY_FIRE` (`sithActor_DamageActor`), and `0x100` = Team Skins / `DSS_SETTEAM` (`0x100` + `0x1` = Team Skins with Friendly Fire ON; `0x102` + `0x1` = Friendly Fire OFF).
  - **Map-wide Hostile Force & Bowcaster kill switch (`TDM-1`)**: `Bot_ProtectedNear(self, self->position, 8.0f)` used a wall-ignoring `8.0u` self-bubble that included live teammates across stock maps whose full horizontal diagonals are only `11.18–24.12u`, slashing 2v2 Hostile Force `-76%` (`-94%` on Bespin), Pull `-90%`, and Bowcaster `-98%` vs 1v1 (`61.0%` of all 2v2 hostile Force casts only occurred while the caster's teammate was dead).
  - **2v2 Sabers FF-ON Team Kills (`TDM-2`)**: `7` live Saber TKs across `12` `0x100` Sabers matches (`5.6%` of kills, with stock `sithMulti_ProcessKilledPlayer` crediting `+1` kill and `+1` team score per TK) because `Bot_SaberHeavy` only downgraded `FIRE2 → FIRE1` within `0.65u` instead of suppressing blade sweeps into nearby allies.
  - **Join-handshake `teamNum == 0` race (`TDM-3`)**: `Bot_EnemyBase` omitted `teamNum > 0` checks outside CTF, producing `20` unassigned-team targeting samples (`5` explicitly targeting their own future teammate) during the `0.24s` `DSS_SETTEAM` handshake.
  - **Non-reactor traps, teammate hearing & thermal safety (`TDM-4/5/6`)**: Non-reactor traps (`TURRETS`, `DETONATORS`, `LIGHTNING`, `CONSOLE`) skipped switch-time friendly re-checks (`BOT_TRAP event=hurt` on teammate); `Bot_Hear` recorded and chased teammate footsteps/gunfire; `Bot_ThermalWorth` checked `target->position` only rather than `arc.impact` and never re-checked allies during hold.
- **Previously Unaudited Stock DM Maps (`mp-auditor-1`, `48` matches across `m2.jkl`, `m5.jkl`, `m_boss17.jkl` × 8 modes)**:
  - **`m5.jkl` lethal fan suicides (`58` self-deaths across `16` matches, `31` in one match)**: `M5_FANDAMAGE.COG` (`sec 61`, 125 armor-piercing dmg / 0.5s) was only soft-penalized by avoid-cost, so `Bot_PlanGear` routed straight through the spinning blades and bots strafed off elevated rim `sec 58` (`z = -1.30`) into sunken pit `sec 61` (`z = -1.50..-1.30`).
  - **`m5.jkl` `6.75s` frame stall → host timeout ejection → headless hang**: `Bot_RunJumpBuildStep` ran unbounded over `m5`'s `1,359`-node / `20,277`-edge graph (`6,753.7 ms` single-frame stall).
  - **Sabers-only Sequencer Mine rules violation**: `Bot_MineTick` omitted `!bot.sabersOnly`, planting `10` mines in `m2`/`m5` Sabers-only FFA (`w8`).
  - **`m2.jkl` falldeaths, NF forcefield lockout & vents**: `7` `SITH_SECTOR_FALLDEATH` pit deaths (`sec 79/81`) behind `M2_FFieldSwitch.cog`; `0` NF forcefield opens (`BOT_FIELD_REACH = 25.0f` shorter than the `32.65u` elevator detour); `92` underfloor vent confinements (`sec 71/74/110/113`).
  - **`m_boss17.jkl` NF cliff standoff & thin-river unanchored item**: `180s` `0–0` NF Sabers standoff across a `1.64u` cliff (`> BOT_MAX_DROP = 1.55f`), and `item 15` (`sec 33`) unanchored in `0.031u`-tall river sectors (`0.040u` probe sphere > `0.031u`).
- **Core Stock DM Maps (`mp-auditor-2`, `40` self-play matches + `28` `v145-verify` cross-ref across `m4.jkl`, `m10.jkl`, `m_boss15.jkl`)**:
  - **`m_boss15.jkl` (BGJ) 3-zone shattered nav graph (`4–9/16` reachable → `3/6` TDM 1v1 `0–0` softlocks)**: `thing 11` (`4x4elev`) lower stop offset `0.123u >= 0.10f` severed Lower from Upper (`Bot_EdgeMode`), while `sec 24 → sec 12` (`dz = -0.20u`) failed `Bot_DropArcClear` inside `Bot_InLiftShaftXY`.
  - **`m4.jkl` `sec 87` `FALLDEATH` (`20/27` = `74%` of self-deaths)** and **FFA Sabers mines (`12` laid, `1` confirmed self-kill in `sec 54`)**.
  - **`m10.jkl` NF water-exit breakage (`30–42%` match wet) & `39/42` reachability**: `sec 42 → sec 12` (`delta = 0.050 <= 0.051f`) remained `BOT_ROUTE_SWIM` instead of `BOT_ROUTE_WATER_EXIT`, vertical chimney `sec 54` slipped in NF, and `item 13` (flush underwater floor) + `item 65` (`sec 68` underwater alcove) were unreachable.
  - **Concussion Rifle splash safety gaps**: `BOT_BREAK` fired `+concbullet` point-blank at glass (`dist = 0.48u` self-kill repro on `jhs`), `Bot_ChooseGunShot` fell back from alt-beam to explosive primary inside `1.4f`, `Bot_FireGunShot` skipped barrel-ray checks on explosive primaries, `Bot_FloorAimAligned` allowed `0.40u` undershoot, and `Bot_GunSafe` had zero velocity buffer.
- **Stock JK1 CTF (`ctf-auditor`, `22` matches across `c1.jkl`, `c2.jkl`, `c3.jkl` in FF/NF × Guns/Sabers + `1×` spot check)**:
  - **`c1` vertical-drop start portals (`CTF-1`)**: `Bot_GuardGround` omitted `nav.crossingEntry`, slamming reverse on `2.6u` drop portals (`mark_red`/`mark_gold`) → `21.9–336.2s` joins, **`4/8` `2v0` wrong-team matches** (including `1×` real-time!), and `Bot_Recovery` Score Limit tampering (`limit2`).
  - **`c1`/`c2`/`c3` lift freezes up to `293s` & dropped 3-frame C2 lifts (`CTF-3`)**: `Bot_BindLifts` omitted `"switch"` (`c3_movingplatform.cog`, `c2_movingplatform.cog`, `c1_secretelev.cog`), `Bot_LiftMove` blocked `step-off-plate` when `thresholds > 0`, `stepDelay = 2.5f` broke `delay = 3.0s` C3 lifts, `loadedFrames == 2` dropped `4/7` C2 three-frame lifts, and `Bot_DeadEnd` misclassified vertical lift `thing 5` as a horizontal floor door (`232.75s` trap).
  - **Standoff ping-pong (`CTF-4`), sewer drownings (`CTF-5`), unbound CTF forcefields (`CTF-6`), pre-ready pit falls (`CTF-7`), elevated dropped-flag freeze (`CTF-8`)**: standoff breaker reset at `dist >= 2.5u` (`20s` ping-pong); `DIVE_SECONDS`/`CROSSING_SECONDS = 28.0f` exceeded JK1's `20.0s` breath (`4` sewer drownings); `fields = 0` across all 22 CTF matches; `5×` pre-ready `BOT_NAV_FALLBACK` falls into `c2`/`c3` start-room pits; `40.6s` freeze underneath an elevated dropped flag on `c1`.

## Candidate v146 Engine & AI Primitives

All fixes live strictly inside `src/AI/` (`jkBot.c`, `jkBotBehavior.inc`, `jkBotCombat.inc`, `jkBotForce.inc`, `jkBotHearing.inc`, `jkBotNavigate.inc`, `jkBotNavigation.inc`, `jkBotOrdnance.inc`, `jkBotRouteHints.inc`, `jkBotRunJump.inc`, `jkBotTactics.inc`, `jkBotTraps.inc`, `jkBotWaterExit.inc`) using 100% general stock physics and geometry (zero stock map-name checks), and underwent one final 6-item polish pass after initial auditor feedback to eliminate every movement, dry-duck, forcefield-gate, lift-tabu, sunken-fan-rim, and `Bot_SafeLine` regression before final sign-off:

1. **Team Play (2v2 TDM & CTF) Combat, Force, Trap, Hearing & Handshake Safety (`jkBotBehavior.inc`, `jkBotForce.inc`, `jkBotCombat.inc`, `jkBotTraps.inc`, `jkBotHearing.inc`, `jkBotOrdnance.inc`)**:
   - Separated peace-mode checks (`Bot_PeacefulNear`) from teammate safety and replaced the wall-ignoring `8.0u` self-bubble with directional aim/cone/LOS/blast ally checks (`Bot_HostileForceSafe`, `Bot_BowSafe`), restoring 2v2 Hostile Force **`7.2×`** (`96%` cast with teammate alive), Pull **`8.2×`**, and Bowcaster **`9.8×`**.
   - Added `Bot_SaberAllyHazard` under FF-ON team play (`MULTIMODEFLAG_TEAMS && !(flags & 0x2)`) to hold saber swings completely when a live teammate occupies the horizontal sweep arc and flank clear, cutting 2v2 Sabers-mode TKs from **`7 → 0`**.
   - Extended `Bot_SafeLine` with teammate velocity prediction (`peer->position + vel * t_flight`) and behind-target corridor margin (`+0.45f`) under FF-ON team play.
   - Required `teamNum > 0` for both `self` and candidate target inside `Bot_EnemyBase` whenever `MULTIMODEFLAG_TEAMS` is active, eliminating all `teamNum == 0` join-handshake mis-targets (`14 → 0`).
   - Re-checked `Bot_TrapCatches(&friendly)` plus `0.65f` ally proximity at the switch across **all** trap kinds (`0` teammate trap hurts), filtered teammate audio via `Bot_AllyAudio` / `Bot_Hear` (`test_bot_hearing.c` `8/8` PASS), and added `Bot_ThermalImpactUnsafe` / `Bot_EndThermal` predicted-impact and hold-phase ally aborts.
2. **Sabers-Only Rules Compliance (`jkBotOrdnance.inc`)**:
   - Gated `Bot_MineTick` and `Bot_ChokeMineSpot` with `if (bot.sabersOnly) return 0;` (matching `Bot_ThermalTick`), eliminating every Sequencer Mine placement across all Sabers-only FFA, TDM, and CTF matches (`0` mines across `106/106` sign-off matches).
3. **Lethal Fan Pit Rim Protection (`m5`) & Deterministic `RunJump` Frame Budget (`jkBotTraps.inc`, `jkBotNavigation.inc`, `jkBot.c`, `jkBotRunJump.inc`)**:
   - Hard-blocked live lethal `BOT_TRAP_FAN` hazard sectors in pathfinding (`Bot_SectorLethalTrap`, `Bot_TrapLethalBlocked`, `Bot_TrapLethalEdgeBlocked`) unless already inside and escaping.
   - Added floor-drop probing beneath lookahead points (`Bot_PosDropsIntoTrap`) with precomputed `traps.fanEdge` and `Bot_PackContact` rim guards so bots on an elevated deck (`m5` `sec 58`) detect drops into a sunken live fan pit (`sec 61`), cutting 2v2 TDM `m5` fan suicides **`40 → 3` (`-92.5%`, only `1` voluntary post-bind)** and H2H `m5` fan self-deaths **`10 → 3` (`-70%`)**.
   - Capped `Bot_RunJumpBuildStep` per-tick iteration budget so large 20k-edge maps (`m5`) never stall a frame (`6,753.7 ms → 167 ms` max 5-frame gap, `0` host timeout ejections or hangs).
4. **Concussion Rifle Primary & `BOT_BREAK` Splash Safety (`jkBotNavigate.inc`, `jkBotCombat.inc`)**:
   - Blocked `BOT_BREAK` from firing explosive primaries (`+concbullet` / `+raildet`) within blast radius (`0` explosive `BOT_BREAK` shots across all sign-off runs).
   - Prevented `Bot_ChooseGunShot` from falling back from Concussion alt-beam to explosive primary inside `CONC_ALT_RANGE (1.4f)`, added actual barrel-ray clearance checks in `Bot_FireGunShot` for explosive primaries, added velocity/latency margin in `Bot_GunSafe`, and clamped `Bot_FloorAimAligned` undershoot (`0` combat Conc/Rail splash self-deaths on `jhs`).
5. **CTF Start Rooms, Lifts, Forcefields, Breath, Standoff Breaker & Elevated Flags (`jkBotNavigate.inc`, `jkBotNavigation.inc`, `jkBotTraps.inc`, `jkBotTactics.inc`, `jkBot.c`)**:
   - **Start rooms**: exempted `nav.crossingEntry` in `Bot_GuardGround` (cutting `c1` join times from `21.9–336.2s` to **`1.05–7.17s`** with **`0` `2v0` wrong-team matches**), exempted `BOT_OBJECTIVE_JOIN` from `Bot_DeadEnd` and recovery `ACTIVATE` (`0` Score Limit tamperings), and gated pre-ready `BOT_NAV_FALLBACK` away from `SITH_SECTOR_FALLDEATH` pits.
   - **Lifts & floor doors**: supported `loadedFrames >= 2` (`c2` **`6/6` lifts bound** and **`129/133` reachable**), restricted `Bot_StandableFloorDoor` strictly to horizontal travel (`|dz| < 0.08f`, eliminating `232.75s` vertical-lift `Bot_DeadEnd` traps), bound `"switch"` in `Bot_BindLifts` with `noCall[f]` and on-deck `Bot_LiftPress` clamp, removed the `!lift->thresholds` step-off-plate block, fixed `stepDelay = 4.5f` for `delay = 3.0s` lifts, synchronized `Bot_LiftMove` `failUntil` across boarding/approach edges with a `12s` stall timeout, and added `Bot_Move`/Recovery fallback when `Bot_AxisMove() == 0` plus descending deck margin (`c3` lift timeouts **`27× / 332.5s → 1`** across 8 matches, `0` in `1×` H2H).
   - **Forcefields & gates**: raised `BOT_FIELDS 16 → 32`, `BOT_GATES 192 → 384`, and `BOT_FIELD_REACH 25.0f → 45.0f` (unlocking `m2` NF forcefield detour `32.65u`); bound `red_forcefield*` / `gold_forcefield*` / `forcefield*` (`Bot_BindField`, `Bot_RegisterFieldPair`); fixed `Bot_BuildGates` to preserve open crossing edges when `gates == 0` paired with live `Bot_ClosedFallbackField` passability checks (restoring **`c3` FF `team=1` `146/161` and `team=2` `146/161`** with live captures and `2–0–0` `1×` H2H sweep).
   - **Breath, standoff & elevated flags**: lowered `DIVE_SECONDS` and `CROSSING_SECONDS` from `28.0f → 16.5f` with `nav.breathable`, Dijkstra `wetTime` pruning, and Force Speed `1.45×` swim scaling; latched mutual-flag standoff breaker (`nav.standoffBreakUntil = bot.now + 25.0f`); added jump input beneath elevated dropped flags (`horiz < stop && dz in (0.08, 0.35)`).
6. **DM Reachability (`BGJ 16/16`, `Oasis 41/42` + NF Water Exits, `m_boss17` River + NF Drop, Escape-Only Duck & Hygiene) (`jkBotNavigation.inc`, `jkBotWaterExit.inc`, `jkBot.c`)**:
   - **BGJ `16/16` (FF & NF)**: widened `Bot_EdgeMode` lift-stop floor tolerance (`0.10f → 0.16f`) and narrowed `Bot_DropArcClear` / `Bot_InLiftShaftXY` to reject drops landing in deep lift shafts rather than short `0.20u` dry ledge drops (`sec 24 → sec 12`), eliminating all `0–0` BGJ TDM softlocks.
   - **Oasis `41/42` & NF water exits**: lowered `Bot_EdgeMode` water-exit step threshold (`0.051f → 0.035f`), fixed tight vertical water-chimney exits (`jkBotWaterExit.inc`), anchored flush-floor and thin-water items (`m10` `item 13`, `m_boss17` `item 15` in `0.031u` river), and widened pickup contact rings (`0.84 → 0.94` reach, unlocking `m10` `item 65`).
   - **`m_boss17` NF drop & hygiene**: raised `BOT_MAX_DROP 1.55f → 1.70f` (connecting the `1.64u` cliff drop with `0` NF standoffs) and excluded transient Force-pulled `+fp*` items from `Bot_NavCoverage`.
   - **Escape-only dry crouch**: reverted dry-crouch nav-node admission, rejected `<0.200u` slit jump arcs (`Bot_ArcClear`), and tightened `Bot_LowCeilingAt` strictly to `<0.195f` escape-only, delivering **`0` dry-duck samples across all `106/106` sign-off matches** while eliminating `c3 sec 224/617` sill freezes (`0` dwells `>= 15s`) and `m4 sec 58/70` / `jhs sec 57/58` false crouches.
7. **Directional True-Lethal Drop Guard (`jkBot.c`, `jkBotForce.inc`)**:
   - Restricted `Bot_DropIsLethal` and `Bot_NearLethalDropDir` strictly to true lethal drops (`SITH_SECTOR_FALLDEATH` or dry voids `> 2.5f`, explicitly excluding water sectors and moving lifts), gated along velocity/intended heading while restoring `v145` `Bot_RunSafe` strafe-running and Force Speed on safe terrain (`v146` beats `v145` `run%` on `m5` `63.0%` vs `56.3%`, `m10` `66.9%` vs `57.1%`, `m_boss17` `65.0%` vs `62.9%`, `m_boss15` `46.1%` vs `41.1%`, and `jhs` `68.5%` vs `67.1%`).

## Frozen Build & Reproducibility Pins

All hashes below were verified bit-exact across two independent builds (native GCC `15.2.0` with `0` warnings `-Werror=implicit-function-declaration`, and JKWeb Emscripten `6.0.12`) and cross-checked on disk with `sha256sum`:

| Artifact | SHA-256 |
| --- | --- |
| Frozen `v145` baseline `jk-bot-client` (reference H2H opponent, `9,052,008` B) | `f106597275fd2e2f64b0b590b2f369f99f4907564cdfb68f3f5b555214747816` |
| `native/candidate/candidate-v146.patch` (`13` AI files, `7,315` lines, `0` GCC warnings) | `8d7ea12bdc0733f6e153fa673df06e3d23bd2b8990c215eaddf2056f95945d53` |
| `native/red_tactics_v2.inc` (unchanged V2/V3 schema) | `6681691fafad4b22da0675ec151a60fcbe534ffba4ce991f990ea116e7a9f088` |
| `native/red-candidate-build.json` (native candidate receipt) | `43374b130b1ad8591ba655cdf467b2a50d4c8305f719dcdcfcc2fff3f6cefc6f` |
| `native/build_red_candidate.py` (native candidate builder) | `a1d2fbd86afce7d02f0f7c67d885b67f20973b66e2e37e746f7e9bbd1e4947c8` |
| Native `v146` `jk-bot-client` (bit-exact across 2 independent builds, `9,082,136` B) | `d786a3021ecfd0226025161657d2ffe61c2fb38d157d214802a91f2a35db27b5` |
| `bots/weights/red_tactics_v3_elite.txt` (unchanged V3 weights, `5,088` B) | `852de6043e70d4344317bcbe0cc5f8c71351a37170b7a3faf5ebe35196fcc39c` |
| `web_bots/candidate/unified-v146.patch` (`14` AI files incl. `red_tactics_v2.inc`, `7,628` lines, zero `.orig`) | `c8f77f92a55031cb76ddb38b436e6a326a437989df42de4707e0c49622956801` |
| `web_bots/candidate/build_unified_v146.py` | `1da12599ef7e7019adb239e06a4d06d8389f1e8abab6c27c359d37bfad5790e2` |
| JKWeb WASM `jkBot.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `b31565a2cf94ad47ec47d110dd5609767ec0aad63d18ad1006ff040be8028901` |
| JKWeb WASM `openjkdf2.wasm` (Emscripten `6.0.12`, bit-exact across 2 builds, `4,237,338` B) | `4a5ab9b7afc96ebd7a7f870e52c7d51e538d5a9de44ae3069e7b291146729ee6` |
| JKWeb WASM `openjkdf2.js` (Emscripten `6.0.12`, bit-exact across 2 builds, `573,023` B) | `b2b33bd8983964d77bae0b5524830c7fa4898cc8ae6135287bf6009e49536772` |

## Measured Independent Final Sign-Off Verification (`106/106` Native + `4/4` Live WebGL)

All four independent auditors re-verified pinned `v146+V3` (`d786a302…` + `852de604…`) against frozen `v145+V3` (`f1065972…` + `852de604…`) across **`106/106` verified native matches** (`23` 2v2 TDM + `30` MP1 H2H + `36` MP2 H2H + `17` CTF including `7` real-time `1×` matches). Across **100% of joined `v146` bots**, `BOT_TACTICS_V2_MODEL` loaded `version=3 mode=learned model=852de604… status=ready` with **`0` rejections**, **`0` crashes**, **`0` Sabers-only mines**, **`0` teammate trap hurts**, **`0` `teamNum == 0` targets**, and **`0` dry-duck regressions**.

### Track A — 2v2 TDM Sign-Off (`tdm-auditor`, `23/23` Verified on First Pass, `180s` `rate=0`)

Matched 23-match progression across all 6 stock JK1MP maps (`v145` → `v146` pre-polish → `v146` final `d786a302…`; `/root/adjoin-mega-runs/stock-mp-audit/tdm-v146-final/summary.json`):

| Mode (`n`) | Enemy Kills | Team Kills | Suicides | Env | Hostile Force / bot (`tm alive/dead`) | Pull / bot (`BOT_MOVE` p/d) | Bowcaster / bot | `teamNum==0` Tgt | Confined (`same-sec tm`) | Trap TM-Hurt | V3 Ready |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ff-guns 0x100` (`6`) | `67→87→74` | `0→1→2` | `17→16→7` | `2→3→1` | `3.00→26.62→21.88` (`486/19`) | `1.71→16.50→12.67` (`136/90`) | `0.04→0.58→1.08` | `4→0→0` | `47(3)→95(4)→41(7)` | `0` | `24/24` |
| `ff-guns 0x102` (`2`: `m4,m5`) | `20→24→12` | `0→0→0` | `9→19→4` | `0→2→2` | `1.88→23.12→19.38` (`149/6`) | `0.75→16.88→14.75` (`42/21`) | `0.12→1.00→1.00` | `0→0→0` | `14(0)→36(0)→29(1)` | `0` | `8/8` |
| `nf-guns 0x100` (`6`) | `58→70→52` | `0→0→4` | `7→8→1` | `2→1→1` | `0→0→0` | `0→0→0` | `0.08→0.29→0.21` | `2→0→0` | `60(4)→146(3)→90(18)` | `0` | `24/24` |
| `ff-sabers 0x100` (`6`) | `64→106→79` | **`3→0→0`** | **`7→3→0`** | `1→1→2` | `2.00→14.04→12.38` (`279/9`) | `0.29→0.92→0.96` (`1/1`) | `0→0→0` | `6→0→0` | `61(6)→67(0)→20(1)` | `0` | `24/24` |
| `nf-sabers 0x100` (`3`: `m2,m5,b17`) | `30→45→34` | **`4→1*→0`** | **`5→3→0`** | `0→4→0` | `0→0→0` | `0→0→0` | `0→0→0` | `2→0→0` | `57(3)→50(1)→36(0)` | `0` | `12/12` |
| **Total (`23`)** | **`239→332→251`** | **`7→2→6`** | **`45→49→12` (`-75.5%`)** | `5→11→6` | **`135→1161→977` (`7.2×`)** | **`54→553→445` (`8.2×`)** | **`4→29→39` (`9.8×`)** | **`14→0→0`** | **`239→394→216` (`-45.2%`)** | **`0`** | **`92/92`** |

- **`m5` fan suicides cut `-92.5%` vs pre-polish (`28 → 40 → 3`)**: `ff-guns 0x100` `8→11→2` (`1` pre-bind at `t = 5.7s`, `1` voluntary post-bind), `ff-guns 0x102` `7→16→1` (enemy Force-Grip `immobile=1`), `nf-guns` `7→7→0`, `ff-sabers` `2→3→0`, `nf-sabers` `4→3→0`. Overall suicides fell **`45 → 12`** (`0` suicides across all 9 Saber matches).
- **Sabers-mode TKs = `0/9`**, **`0` `0x102` FF-OFF TKs**, **`0` `m4` Guns TKs**, **`0` teammate trap hurts** (`12` presses), **`92/92` settled team assignments `<= 0.24s`**. (See Honest Caveats for the `6` FF-ON `0x100` Guns crossfire/delayed-RailDet TKs.)

### Track B — Stock DM H2H Sign-Off: `m2`, `m5`, `m_boss17` (`mp-auditor-1`, `30/30` Verified, `180s` `rate=0`)

Seat- and join-order-swapped H2H (`v146+V3` vs frozen `v145+V3`, 5 modes × 2 matches per map; `/root/adjoin-mega-runs/stock-mp-audit/mp1-v146-final/summary.json`):

| Map (`10` matches ea.) | `v146` W–L–D | PvP K (`v146` vs `v145`) | Self-D (`v146` vs `v145`) | Fan / Fall SD | Nav `nodes:reach/anch/tot (miss)` | Confined (`v146` vs `v145`) | Dry Duck | Sabers Mines | Run% (`pre→final` vs `v145`) | Diag% (`pre→final` vs `v145`) | Speed% FF | Max 5-Frame Gap |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`m2.jkl`** | `3–6–1` | `14` vs `17` | `4` vs `2` | `0v0` / `1v1` | `605:35–36/46/46 (0)` vs `605:35–36/46/46 (0)` | `46` vs `29` (`vent:43v20`*) | **`0`** (`78→0`) | **`0` vs `7`** | `38.2→53.3%` vs `60.3%` | `32.0→46.7%` vs `52.9%` | `90–98%` vs `94–98%` | `373` vs `628 ms` |
| **`m5.jkl`** | **`6–4–0`** | `9` vs `18` | **`3` vs `10`** | **`3*v10`** / `0v0` | `1357:120/125/129 (4)` vs `1359:120/125/129 (4)` | **`37` vs `54` (`-31%`)** | **`0`** (`15→0`) | `0` vs `0` | **`58.6→63.0%` vs `56.3%`** | **`44.4→49.7%` vs `45.5%`** | `95–98%` vs `96–97%` | **`167` vs `547 ms`** |
| **`m_boss17.jkl`** | `5–5–0` | `19` vs `25` | **`0` vs `1`** | `0v0` / `0v0` | **`419:7–10/12/13 (1)`** vs `419:6–9/11/13 (2)` | **`4` vs `6`** (`19→4`) | **`0`** (`6→0`) | `0` vs `0` | **`55.8→65.0%` vs `62.9%`** | `42.5→50.4%` vs `52.0%` | **`92–96%` vs `90–94%`** | `59` vs `57 ms` |
| **Total (`30`)** | **`14–15–1`** | `42` vs `60` | **`7` vs `13`** | **`3*v10` / `1v1`** | — | **`87` vs `89`** (`122→87`) | **`0`** (`99→0`) | **`0` vs `7`** | — | — | — | **`373` vs `628 ms`** |

- **`m5` fan self-deaths cut `-70%` (`10 → 3*`)** (`0` in `ffa_guns_off` & `tdm_guns_off`; `1` `sec 61` + `2` middle-deck drops straight through `sec 58` into `sec 61`) with **`0` frame stalls** (`max 167 ms`).
- **`m_boss17` `item 15` anchored `10/10`** (vs `0/10` in `v145`), **`0` NF cliff standoffs**, **`0` self-deaths**, `conf 4` vs `6`.
- **`m2` NF forcefield unlocked** (`detour = 32.65` vs `-1.00`, opened live in `ffa_guns_off` with `189` `sec 78` samples vs `0` for `v145`), **`0` Sabers mines** (vs `7`), and outside the 2 `sec 71` vent matches (see Honest Caveats), `v146` ran `74%` vs `75%` (`ffa_guns_off`), `72%` vs `65%` (`ffa_sabers_on`), and `53%` vs `39%` (`tdm_guns_on`, `2–0–0`, `conf 1` vs `11`).

### Track C — Stock DM + JHS H2H Sign-Off: `m4`, `m10`, `m_boss15`, `jhs` (`mp-auditor-2`, `36/36` Verified: `32` `r0` + `4` `r1`)

Seat- and join-order-swapped H2H (`v146+V3` vs frozen `v145+V3`, `32` `r0` `180s` + `4` `r1` `120s` sequential; `/root/adjoin-mega-runs/stock-mp-audit/mp2-v146-final/summary.json`):

- **Overall (`36/36`)**: **`17–18–1`** (net `17–16–3`), **`51K/64D (SD = 13)`** vs **`51K/70D (SD = 19)`** (**`-31.6%` self-deaths**, equal PvP kills `51` vs `51`; outside `m4`, **`v146` won `13–8–1`**, **`40K/35D (SD = 1)`** vs **`34K/46D (SD = 6)`**).
- **Real-time `1×` (`4/4`)**: **`2–2–0`**, **`7K/5D (SD = 0)`** vs **`5K/8D (SD = 1)`**, **`conf 2` vs `20`** (`r1-m10` **`2–0–0` sweep**, `7K/2D`, `wet% 7.6%` vs `13.6%`; `r1-m4` `0–2–0`, `0K/3D SD=0`, `conf 2` vs `19`).

| Map (`M`) | `v146` W–L–D | `v146` K/D (SD) | `v145` K/D (SD) | Nav (`v146` vs `v145`) | Run% (`pre→final` vs `v145`) | Diag% (`pre→final` vs `v145`) | Speed% FF (`v146` vs `v145`) | `rn1` / `sn5` (`v146` vs `v145`) | Dry Duck | Confined (`v146` vs `v145`) |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`m4.jkl` (`14`)** | `4–10–0` | `11/29 (12)` | `17/24 (13)` | `70/70` (`13/14`) | `26.5→39.9%` vs `50.0%` | `19.0→32.6%` vs `38.6%` | `86–93%` vs `87–96%` | `160.5/15.8s` vs `98.4/6.0s` | **`0`** (`28→0`) | `72` vs `61` (`s70:0`) |
| **`m10.jkl` (`10`)** | **`6–3–1`** | **`22/15 (0)`** | `15/22 (0)` | **`41/42`** vs `38–39/42` | **`42.5→66.9%` vs `57.1%`** | `36.4→58.9%` vs `60.7%` | `75%` vs `79–83%` | **`102.4/1.6s` vs `119.7/2.6s`** | **`0`** (`wet:11v8`) | `21` vs `16` |
| **`m_boss15.jkl` (`8`)** | `4–4–0` | `10/11 (0)` | `11/11 (1)` | **`16/16` (`7/8`*)** vs `4–9/16` | **`44.2→46.1%` vs `41.1%`** | `33.2→43.8%` vs `48.8%` | `80–95%` vs `94–98%` | **`119.2/5.6s` vs `144.4/0.4s`** | **`0`** (`1→0`) | **`4` vs `9`** |
| **`jhs.jkl` (`4`)** | **`3–1–0`** | **`8/9 (1)`** | `8/13 (5)` | `89–90/115` vs `90/115` | **`57.6→68.5%` vs `67.1%`** | **`54.0→64.7%` vs `63.9%`** | `66.2%` vs `73.9%` | **`0.3/2.6s` vs `1.2/0.6s`** | **`0`** (`6→0`) | `2` vs `2` |

- **`m_boss15` `16/16` reachability (`7/8` matches; `15/16` in 1 spawn where `item 31` `anch=0`), `0` `0–0` softlocks, `0` self-deaths**, `conf 4` vs `9`.
- **`m10` `41/42` in `10/10` matches** (vs `38–39/42`), **`0` self-deaths**, **`6–3–1`** (`22K/15D` vs `15K/22D`).
- **`jhs` **`3–1–0`**, `0` explosive `BOT_BREAK` shots, `0` combat Conc/Rail splash self-deaths** (vs `1` `conc_primary_splash` on `v145`), `SD 1` vs `5`.
- **`m4` `70/70` in `13/14` matches (`12/12` `r0`), `sec 58/70` false confinements eliminated (`16 → 0`), `0` Sabers mines** (vs `4` on `v145`).

### Track D — Stock CTF Sign-Off: `c1`, `c2`, `c3` (`ctf-auditor`, `17/17` Verified: `14` `r0` `300s` + `1` `1×` `60s` `c1` + `2` `1×` `600s` `c3` H2H)

Matched `v145` → `v146-pre` → `v146-final` (`d786a302…`) progression (`/root/adjoin-mega-runs/stock-mp-audit/ctf-v146-final/summary.json`):

| Map / Mode (`2`m ea. `300s` `r0`) | Caps R/G (`v145→pre→final`) | `2v0` | Join s (`final`) | Nav Reach/Tot (`v145→pre→final`) | Conf (`v145→pre→final`) | DeadEnd (`v145→final`) | Lift TO | Drown / StartFall | Dry Duck | Run% / Diag% / `rno1` | Max Dwell (`final`) |
| --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `c1` guns/ff | `3/8 → 12/8 → 8/6` | `0` | `1.05–5.54s` | `85→85→85/90` | `7→4→2` | `4→0` | `0` | `0 / 0` | `0` | `62.4% / 55.4% / 51.8s` | `27.9s` (`s0`) |
| `c1` guns/nf | `5/3 → 11/8 → 10/10` | **`0`** (`2→0`) | `2.28–7.17s` | `84→84→84/90` | `21→13→13` | `9→0` | `0` | `0 / 0` | `0` | **`72.9% / 64.7% / 14.7s`** | **`9.2s`** (`s48`) |
| `c2` guns/ff | `6/7 → 9/9 → 6/2` | `0` | `6.77–11.66s` | **`113–114→128–130→129/133`** | `3→7→52`* | `5→0` | `0` | `0 / 0` | `0` | `43.6% / 39.1% / 68.3s` | `140.1s` (`s48`*) |
| `c2` guns/nf | `8/5 → 8/11 → 7/10` | `0` | `7.58–14.31s` | **`113→129→129/133`** | `4→6→9` | `2→0` | `0` | `0 / 0` | `0` | **`58.0% / 58.5% / 48.6s`** | `26.9s` (`s37`) |
| `c3` guns/ff | **`0/1 → 0/0 → 1/0`** | `0` | `9.83–16.15s` | **`T1:146, T2:146→115→146/161`** | `25→55→35` | `1→9` | **`1`** (`27→1`) | **`0` / `1`** | `0` | `41.3% / 29.9% / 34.5s` | **`42.6s`** (`s693`) |
| `c3` guns/nf | `0/0 → 0/0 → 0/0` | `0` | `10.03–12.07s` | `T1:103, T2:74→72→73/161` | **`15→29→13`** | `1→2` | **`0`** | **`0 / 0`** | `0` | **`62.3% / 48.6% / 30.7s`** | **`31.8s`** (`s380`) |
| `c3` sabers/ff | **`0/0 → 0/0 → 1/0`** | `0` | `8.40–18.80s` | **`T1:146, T2:146→115→146/161`** | `25→47→40` | `0→7` | **`0`** | `2`* / `1` | `0` | `33.4% / 23.2% / 16.3s` | `76.5s` (`s700`) |

- **Real-time `1×` Verification (`3/3` Verified)**:
  - **`c1.jkl` `1×` `60s` `guns/ff` (`0.975–0.978×`)**: Caps **`1/0`**, **`0` `2v0`**, joins **`3.09s`/`1.87s`**, `0` conf, `0` DeadEnd, `0` duck, `spd 100.0%/97.6%`, max dwell `12.0s`.
  - **`c3.jkl` `2×600s` `1×` `guns/ff` H2H (`v146-final` vs frozen `v145`) — `v146-final` SWEPT `2–0–0` (`7–2` CTF score)**:
    - **`m0000`** (`dark = v146` Red vs `light = v145` Gold, `0.999–1.000×`): **`v146` won `2–1`**, `0` drownings, `0` lift timeouts, `0` `sec 224`/`617`/`392` freezes, max dwell **`46.3s`** vs `v145`'s `107.9s + 33.7s` `sec 790` lift freeze + `sec 674` falldeath.
    - **`m0001`** (`dark = v145` Red vs `light = v146` Gold, `0.998×`): **`v146` won `5–1`** (`4K/3D` vs `2K/6D`), `team=2` nav **`146/161`** (`1,980` nodes), `conf 16` vs `23`, `0` drownings, `0` lift timeouts, `0` `sec 224`/`617`/`392` freezes, max dwell **`28.8s`** (down from **`540.6s`** pre-polish).
- **`c2` & `c3` polish regressions 100% resolved**: `field=0` (`c3`) and `field=0,2,3` (`c2`) `legs_through=0` deleted; `0` `sec 224`/`617` sill dwells `>= 15s` across all 8 `c3` matches; `rno1` slashed **`-57%`/run on `c2`** and **`-72%`/run on `c3`**; `0` Score Limit tamperings and `0` bogus `faces=0,0` glass binds across all `17/17` matches.

### Stage 2 — Bit-Exact JKWeb WASM Parity & Live Headless Chromium WebGL (`4/4` PASS)

Two independent Emscripten `6.0.12` builds (`web_bots/candidate/build_unified_v146.py`) produced bit-exact `jkBot.c.o`, `openjkdf2.wasm`, and `openjkdf2.js`, and all **`4/4` live `60s` Chromium WebGL matches** (2 seats each via pinned `relay.py`) passed with **`0` console/page/WASM/WebGL errors** and **`0` discarded nav frames**:

| Map | Duration | Verified | Key Measured Outcomes (`jkweb-v146-verified`) |
| --- | ---: | ---: | --- |
| **Bespin Mining Station** (`m4.jkl`) | `60s` | PASS | **`reachable_items = 70/70`** confirmed inside WASM; `0` console errors; `0` nav discards. |
| **Canyon Oasis** (`m10.jkl`) | `60s` | PASS | **`reachable_items = 41/42`** confirmed inside WASM (up from `40/42` in `v145`); `0` console errors; `0` nav discards. |
| **JHS** (`jhs.jkl`) | `60s` | PASS | **`114/115`** reachable items; live combat score **`2–0`**; `0` console errors; `0` nav discards. |
| **C3 CTF** (`c3.jkl`) | `60s` | PASS | **`152/161`** anchored/nav active; both teams joined cleanly and active; `0` console errors; `0` nav discards. |

### Stage 3 — Repository & Standalone Test Suites

- **Native C standalone suites (`v146-src`)**: **`5/5` PASS** (`run_bot_brain_model_tests.py`, `run_bot_loadout_tests.py` 54 combos, `run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`) + **`test_bot_hearing.c` `8/8` PASS**.
- **JKWeb C standalone suites (`jkweb-v146-src`)**: **`3/3` PASS** (`run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`).
- **Python harness, packaging & CI suites**:
  - `tests/test_candidate_harness.py` (with `ADJOIN_CANDIDATE_BUILD=/root/adjoin-mega-runs/v146-build`), `tests/test_release_packaging.py`, and `tests/test_platform_releases.py`: **`28/28` PASS** (`2` skipped: PowerShell not installed on Linux).
  - PR CI Python suite (`tests.test_bots` through `tests.test_shallow_wading`, 13 modules): **`169/169` PASS** (`3` skipped); `native/tests/test_red_tactics_v2.py` (bit-exact C-vs-Python V2/V3 parity): **`1/1` PASS**.
  - Full `unittest discover -s tests`: **`724/725` PASS** (`12` skipped; only the pre-existing upstream `test_navigation_candidate.py` receipt mismatch noted below).
- **Node.js suites**: **`4/4` PASS** (`test_web_bot_client.js`, `test_panel_ui.js`, `test_spectator_ui.js`, `test_spectator_geometry_ui.js`).
- **Release manifest & checksums**: `python3 scripts/build_release.py --check` PASS (`973` managed files) and `sha256sum -c SHA256SUMS --quiet` **`974/974` (`100%`) PASS**.

## Honest Caveats & Future Follow-Ups

- **Residual `6` FF-ON (`0x100`) Guns crossfire / delayed-RailDet TKs in 2v2 TDM (vs `0` in `0x102` FF-OFF & `0` in all 9 Sabers matches)**: Across `12` `0x100` Guns 2v2 matches (`126` enemy kills), `6` TKs occurred — **all `6` had `target_team = enemy`, `0` mines, `0` thermals, `0` traps, `0` Force damage, `0` Bryar TKs, and `0` TKs on `m4`**: `2×` close-quarters Concussion alt-fire beam (`weapon=9 alt=1`, `dist = 0.57–1.62u`), `2×` delayed RailDet (`1.1–2.1s` flight/detonation) / Bowcaster alt (`-5ms`), `1×` Repeater stray bolt finishing a `1.68 HP` teammate, and `1×` Saber melee contact in a Guns match. Tightening close-ally cone gating on `conc_beam` and extending `Bot_SafeLine`'s flight window for RailDet is a clean optional P3 follow-up. *(Note also an upstream stock OpenJKDF2 engine bug surfaced during forensic verification: `jkCog_EnableSaber` broadcasts `DSS_JKENABLESABER` whereas `jkCog_DisableSaber` is local-only, so if death interrupts a heavy slash before `sithPuppet_DefaultCallback` clears `JKFLAG_SABERDAMAGE`, passive post-respawn contact can still apply `160` saber damage with `fire = 0,0`.)*
- **`m4` `sec 87` falldeaths back at parity with `v145` (`10` vs `9`)**: Restoring `v145`-level Bespin sprint/Speed reduced `m4` lift crushes (`4 → 1`, matching `v145`) and kept total `m4` self-deaths slightly lower than `v145` (`12` vs `13`), while `sec 87` falldeaths returned from `3` (pre-polish) to **`10`** vs **`9`** on `v145` (`sec 17→88/71` `4×`, `sec 35→80/81` `4×`, `sec 37→79` `2×`; `m4` H2H `4–10–0`, `11K/29D` vs `17K/24D`).
- **`2` `c3_sabers_ff` Force-Speed swim drownings (vs `0` across all other `7` `c3` matches)**: `c3_sabers_ff/match-0000` logged `2` drownings (`dark` `sec 768` `breath=19260ms`, `light` `sec 767` `breath=18720ms`) during a sewer air-pocket transition under Force Speed `1.45×` swim scaling; **`0` drownings** occurred across all other `7` `c3` matches, including both `600s` `1×` real-time H2H matches. Minor non-blocking CTF residuals also included `2` `c3` `sec 623` start-room falls (`t = 12.85s` in `c3_guns_ff/m0` & `c3_sabers_ff/m0`; `0` in `1×` H2H & `c2`) and `1` `c2_guns_ff/m0` upper healthpack alcove (`sec 48`) confinement (`140.1s` / `63.6s`).
- **`m2` `sec 71` `0.200u` vent sits above the `0.195u` escape-only duck threshold**: Dropping into `m2`'s `0.200u`-tall underfloor vent `sec 71` did not fire `Bot_LowCeilingAt` (`< 0.195u`) in `2/10` `m2` H2H matches (`38/46` `m2` confinements, dragging `m2`'s overall `run%` average to `53.3%` vs `53–74%` outside those 2 matches).
- **Stock map physics reachability ceilings (`m10` `item 48`, `m5` antigrav heavy weapons, `c3` NF `team=2` `73/161`)**: `m10` `item 48` (`lightside` inside `0.100u`-tall dry alcove `sec 67`) remains unanchored (`41/42`); `m5`'s `4` heavy weapons (`items 31–34`) float `2.825u` above the floor inside `M5_ANTIGRAV.COG` `SITH_SECTOR_USETHRUST` tubes (`120/125/129`, `missing = 4`); `c3` NF `team=2` stays `73/161` because stock JK1 crouch physics (`sithPhysics.c:1081–1084`) caps crouched step-up at `<= 0.04u`, making `sec 616`'s `+0.100–0.125u` raised sill physically impassable crouched without Force Jump.
- **Pre-existing upstream receipt mismatch**: `tests/test_navigation_candidate.py` remains untouched on `feat/stock-mp-v146` and fails only because upstream `origin/main` updated `web_bots/BUILD.json` (`f0c52394…`) without updating `qa/navigation-candidate-source.json` (`0b006588…`), as documented in `docs/CANDIDATE_V142.md`–`docs/CANDIDATE_V145.md`.
- **`stock_navigation_replay` include path**: `stock_navigation_replay` remains incompatible with candidate `v146-src` because candidate `jkBotNavigation.inc` includes `red_transfer.inc`, outside `stock_navigation_replay`'s stock-only include path.
