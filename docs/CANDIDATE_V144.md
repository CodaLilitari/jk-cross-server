# Candidate v144 lane (Bespin Mastery + Duel/Saber/Trap-Bait Polish + 9-Mode `RED_TACTICS_V3` Retrain)

Candidate `v144` builds directly on the opt-in hash-pinned `v143` candidate lane ([`docs/CANDIDATE_V143.md`](CANDIDATE_V143.md)). Driven by a 10-match live forensic audit of Bespin Mining Station (`m4.jkl`) plus Stage-2 Canyon Oasis and BGJ saber telemetry, `v144` adds five targeted stock-mechanics C AI upgrades mirrored identically across native OpenJKDF2 and JKWeb WASM, paired with a Bespin-inclusive **9-mode `RED_TACTICS_V3`** fixed-point tactical neural policy retrained on NVIDIA GeForce RTX 5070 Ti CUDA (preserving the exact `24 → 32 ReLU → 8` binary/text schema).

## Pre-v144 Live Forensic Audit Summary

Before writing C code, a 10-match live baseline audit of `v143+V3` vs frozen `v142` on Bespin (`m4.jkl`, `150eda1c…`) plus Stage-2 Oasis/BGJ forensic logs identified the exact failure modes addressed in `v144`:

- **Bespin Mining Station (`m4.jkl`, 10 verified matches: 4×180s r0-FF, 2×120s r1-FF, 4×180s r0-NF)**:
  - `v143+V3` vs `v142` was `4W–3L–3D` (`14K/23D`, `0.609`) vs `15K/25D` (`0.600`), with `8/23` (`34.8%`) self-deaths on `v143` and `11/25` (`44.0%`) on `v142`.
  - **Catwalk abyss falls (`7/7` = `100%` of `sec 87` `FALLDEATH`s)**: bots sprinted off the `0.30u`-wide unrailed lower catwalks (`sec 37`, `x=[0.50,0.80]` and `sec 35`, `x=[0.50,0.80]`), braking one tick too late.
  - **`BOT_TRAP_REACTOR` (`m4_reactorthrust.cog`) 100% presser self-kill (`3/3` springs)**: switch `1811` sits in safe alcove `sec 109` whose sole exit enters active thrust `sec 155`; immediately upon `cel=1`, `Bot_TrapEscape` walked out of `sec 109` into live reactor thrust and killed the presser.
  - **Under-deck lift-pit crushes (`6` deaths + `15` `BOT_CONFINED`)**: items beneath moving decks in `sec 91` (lift 2) and `sec 120` (lift 3) were added to the nav graph before `Bot_AddLiftNodes()`, luring bots under descending lift decks.
  - **Freezes / confinements (`31` `v143` vs `13` `v142`)**: `sec 15` (`central_pit_ring_low`) generated `18` `BOT_CONFINED` events (`119.5s` lost) under the `z=-1.40` cross-bridge ceiling wedge; `sec 102` NF spawn generated `40` `BOT_DEADEND` + `3` `BOT_CONFINED` (`60–100s` stranded with `reach=4/733` and no Force Jump); `sec 155`/`109` reactor rim (surface `1835`) produced `4` rim freezes (`4.1–8.2s` zero-move).
- **Canyon Oasis FF & BGJ FF Sabers (`v143` Stage-2 audit)**:
  - **Head-0 `pickup_vs_fight` over-routing**: `act[0]==1` fired on `100.0%` (`2,031/2,031`) of `1.5–3.5u` ticks and `81.7–97.4%` of armed healthy close LOS duels (`<3.5u`), blocking `702/809` (`86.8%`) Head-6-approved Oasis lightning trap-bait windows.
  - **Saber frontal auto-block & hold cadence**: `85.7%` (r0) and `86.5%` (r1) of BGJ saber swings dealt `<15` damage into stock `0x2000` (`weap_saber.cog`) frontal auto-block, while continuous `0.52–0.83s` trigger holds prevented our own `0x2000` guard from re-engaging (`0.5s` after `deactivated:`).

## Candidate v144 Engine & AI Primitives

All five upgrades are implemented in `src/AI/` (`jkBot.c`, `jkBotCombat.inc`, `jkBotNavigate.inc`, `jkBotNavigation.inc`, `jkBotTraps.inc`) and mirrored cleanly across native OpenJKDF2 and JKWeb WASM (preserving `Bot_StandingFloor`'s canonical 8-arg signature, `t->thing=-1` across `BotTrap` init sites, `BOT_TACTIC_TABLE` schema parity with `bots/tactics.py`, and `RED_TACTICS_V3` `24 → 32 → 8` ABI):

1. **Bespin Reactor-Rim 16-Dir Escape, Catwalk Centering & Pit/Ledge Recoil Guard (`jkBot.c`, `jkBotNavigate.inc`, `jkBotCombat.inc`)**:
   - Tracks `botGroundFailDrop` inside `Bot_GroundCorridor` and extends `LIP_ESCAPE` in `Bot_Move`: when all 5 forward/side headings fail over drops (`onDropRim = !underfoot || primaryDrop || dropCount >= 3`), suppresses jumping in place and searches all 16 radial directions (including stepping backward away from the drop edge), falling back to narrow-rim probe depths (`0.14f`, `0.10f`, `0.07f`).
   - Hardens `Bot_GuardGround` for narrow unrailed catwalks (`sec 35`/`sec 37`): suppresses `INPUT_FUNC_FAST` when a `>0.35u` drop sits within `±0.26f` laterally, applies inward edge-centering when drifting within `0.11f` of an unrailed drop with solid floor on the opposite side, and checks current velocity, 1-tick predicted velocity, and desired input direction so braking fires before momentum or a 180° replan slides off the edge.
   - Tightens `Bot_AirRecoilSafe` (and grounds it in `Bot_HeavyGrounded` + `Bot_SelectWeapon`) so heavy recoil shots (Concussion primary shell / Rail Detonator) never fire if standing/airborne over `SITH_SECTOR_FALLDEATH` or if the backward recoil vector (`0.24f`, `0.48f`, `0.70f` along `-orient.lvec`) crosses off solid dry floor into a `>1.50u` drop; zero-recoil guns and the Concussion secondary alt-beam remain free to fire.
2. **Bespin Autonomous Lift-Shelf Heavy Guns, Shaft/Pit Stability & Safe Reactor Trap (`jkBotNavigation.inc`, `jkBotNavigate.inc`, `jkBotTraps.inc`, `jkBot.c`)**:
   - Excludes ALL under-deck lift-pit nodes (including items) via `Bot_InLiftPit` in `Bot_AddNode`, `Bot_EdgeMode`, and `Bot_FindEquipment`, eliminating `sec 91`/`sec 120` under-deck item crush traps.
   - Adds ceiling-headroom verification (`floor.z + 0.072f`) in `Bot_AddNode` (eliminating unreachable wedge nodes under Bespin `sec 15`'s `z=-1.40` cross-bridge) plus step-up jump assist (`nav.stepJumpUntil`) in `Bot_Navigate` and tighter `leg_square` jamb clearance before squaring begins.
   - Improves Bespin threshold lifts (`Bot_LiftExitShaft` threshold/axis/jump-out support, shorter shelf/threshold step-off wait, and `nav.liftsBound` gating premature `uncallable` events).
   - Adds survivable non-`FALLDEATH` drop escape (`1.55–3.2u`, logging `BOT_DEADEND event=drop`) in `Bot_DeadEnd` so Bespin NF `sec 102` spawns drop cleanly onto `sec 15` instead of stranding for 60–100s.
   - Fixes `BOT_TRAP_REACTOR` (`m4_reactorthrust.cog`): allows ducking from `sec 155` into safe alcove `sec 109` (`<3.5u`), verifies `!Bot_TrapHolds` + live shaft target before pressing switch `1811`, and adds `Bot_ReactorHoldSafe(self)` to hold the presser inside `sec 109` until `cel==0` while keeping outside bots out of active `sector0`/`sector1` thrust (eliminating presser self-kills).
3. **Oasis Trap-Bait Preemption & Head-0 Duel Commitment (`jkBot.c`, `jkBotTraps.inc`)**:
   - Adds `Bot_TrapBusyForBait()` and moves `Bot_TrapBaitMove` ahead of `if (routed) return;` in `Bot_Combat` so an armed lightning ramp with an opponent within `5.0u` (approved by Head 6 `trap_bait_bias`, while `!urgent && !carrying && hp >= 40 && !Bot_TrapBusyForBait()`) preempts routine pickup routing and actually executes live trap-baiting.
   - Adds `Bot_TeacherPickup(self, target, distance)` (used in both `Bot_EvalTacticsPolicy` and `Bot_Combat`) returning `0` (fight!) when holding a loaded strong gun (Concussion/Rail/Repeater `>=12` power), `hp >= 45` and `hp + shields >= 70`, facing an opponent in direct LOS within `3.5u`, unless a top-tier missing upgrade/health (`GearValue >= 10`) is right beside the bot (`<0.85u`). Also fixes `armingDistance = supply ? Bot_Max(distance, 0.45f) : 0.0f` when `supply == 0`.
4. **Lightsaber `0x2000` Guard-Break Timing & Tap-to-Reblock (`jkBotCombat.inc`, `jkBot.c`)**:
   - Verified directly against OpenJKDF2 `jkSaber.c:266-288`, `sithWeapon.c:725`, `sithDSSThing.c`, and retail `weap_saber.cog`: `actorParams.flags & 0x2000` (`BOT_AF_SABER_AUTOBLOCK`) blocks 100% of frontal hits inside `actorParams.fov` (`0.71`, `±45°`) and re-engages `0.5s` after trigger release.
   - Adds `Bot_EnemySaberGuarding(self, target)`: when the opponent is guarding frontally inside melee range (`<0.85u`), `Bot_Combat` circles aggressively toward their flank to clear the `±45°` cone while `Bot_FireGunShot` holds the swing up to `0.45s` (`saber_guard_waits`), counter-swinging immediately once their guard drops or we clear the cone (`saber_flank_swings`).
   - Replaces continuous trigger hold with a 2-tick trigger tap pulse followed by a release window (`0.58s` heavy / `0.22s` light) so `weap_saber.cog` `deactivated:` restores our own `0x2000` auto-block between swings.
   - Appends `saber_guard_waits=%d saber_flank_swings=%d` to `BOT_MOVE` telemetry (backwards-compatible with existing log parsers).
5. **JKWeb WASM Parity Packaging (`web_bots/candidate/unified-v144.patch`, `web_bots/candidate/build_unified_v144.py`)**:
   - Mirrors all `v144` C edits cleanly into `unified-v144.patch` (`12` AI files, zero `.orig`, applies cleanly `--fuzz=0 -p1` atop `c3-door-access.patch`), compiling with `0` warnings under Emscripten `6.0.12` and verified bit-exact across two independent builds plus `4/4` live headless Chromium WebGL matches (including Bespin `m4.jkl`).

## 9-Mode Bespin-Inclusive `RED_TACTICS_V3` GPU Retrain

Retrained on NVIDIA GeForce RTX 5070 Ti CUDA (`bots/brain_v2.py` upgrades verified by `13/13` tests in `tests/test_brain_v2.py` + bit-exact C-vs-Python parity in `native/tests/test_red_tactics_v2.py`, keeping the `24 → 32 ReLU → 8` schema unchanged):

- **Training Signal Upgrades (`bots/brain_v2.py`)**: adds `SITH_SECTOR_FALLDEATH` pit-death attribution (`dead=0→1` with `hp>0`, `-4.5`, zero respawn double-count), fixed `BOT_TRAP event=sprung` (`+1.0` reactor, `+0.75` other, `+0.50` bait), `BOT_CONFINED` penalty (`-0.75`), `BOT_MOVE` `saber_flank_swings`/`saber_guard_waits` shaping, temporal `credit_halflife=0.75s`, and per-head `head_teacher_anchors` + `head_class_balance` (eliminating both `v143`'s Head-0 `92%` pickup collapse and Head-7 manual bias surgery).
- **Dataset (`bots/weights/red_tactics_v3_elite.txt`, metadata in `bots/weights/red_tactics_v3_elite.meta.json`)**:
  - 3 iterative self-play rounds on native `v144` (`r1=47` teacher self-play, `r2=38` `r1_v3` vs teacher, `r3=18` `r2_v3_cand` vs teacher = **`103` verified matches / `206` bot logs** across all 9 modes: `bespin-ff=22`, `bespin-nf=20`, `bgj-ff-sabers=32`, `c3-ctf=30`, `jhs-ff=16`, `nar-nf=24`, `oasis-ff=26`, `oasis-ff-fair=16`, `oasis-nf=20`; **`59,993` pure `BOT_TACTICS_V3` rows**, `include_legacy_duel=False`; all training logs stored strictly outside git).
  - `1,800` epochs AdamW + Cosine (`lr=1e-2`, `l2=2e-4`, AWR `temperature=2.0`, `max_weight=4.0`, `final_loss=0.05828`, `32/32` active hidden units, `min_quant_sign=0.9995`, **zero manual bias surgery**, bit-exact C-vs-Python logit parity).

| Head | Quantized Accuracy | Quantized F1 | Precision / Recall | Top Input Features |
| --- | ---: | ---: | ---: | --- |
| `0` `pickup_vs_fight` | `0.9306` (`duel_pred=0.433`) | `0.9465` | `0.9608` / `0.9327` | `enemy_dist_mm`, `carrying_flag`, `weapon`, `has_heavy_gun` |
| `1` `saber_aggression` | `0.9940` | `0.9873` | `0.9839` / `0.9907` | `carrying_flag`, `enemy_dist_mm`, `weapon`, `wet` |
| `2` `force_offense_bias` | `0.9944` | `0.9952` | `0.9952` / `0.9951` | `mana`, `carrying_flag`, `enemy_dist_mm`, `wet` |
| `3` `carrier_evade_sprint` | `1.0000` | `1.0000` | `1.0000` / `1.0000` | `carrying_flag`, `wet`, `enemy_dist_mm`, `sight_active` |
| `4` `defensive_saber_block` | `0.9950` | `0.9486` | `0.9157` / `0.9839` | `carrying_flag`, `wet`, `has_heavy_gun`, `sight_active` |
| `5` `midair_fire_commit` | `0.9726` | `0.9771` | `0.9639` / `0.9908` | `carrying_flag`, `enemy_dist_mm`, `has_heavy_gun`, `wet` |
| `6` `trap_bait_bias` | `0.9546` (`duel_pred=0.265`) | `0.8586` | `0.8194` / `0.9018` | `carrying_flag`, `enemy_dist_mm`, `wet`, `sight_active` |
| `7` `force_sight_upkeep` | `0.9778` | `0.7115` | `0.5779` / `0.9255` | `carrying_flag`, `wet`, `mana`, `sight_active` |

## Frozen Build & Reproducibility Pins

| Artifact | SHA-256 |
| --- | --- |
| Frozen `v142` baseline `jk-bot-client` (reference opponent) | `c11462830e2d00c77b71635613bc579c9f3a1446e37df1b2f19799885f44268d` |
| Frozen `v143` baseline `jk-bot-client` + `v143` V3 weights | `fd7a963fc0b18bbad47980c3ed273b2e30a4ac09e9adf423b42f14b6f07fe0c9` / `09990d46a17c0de5328b53041df663eec9a1c3957883f87c091c7f4ea7af4458` |
| `native/candidate/candidate-v144.patch` | `6d350d15934f2f3db7577670a978369b680da1218b3fb8e4e390c7a4d9d00b8e` |
| `native/red_tactics_v2.inc` (unchanged schema) | `6681691fafad4b22da0675ec151a60fcbe534ffba4ce991f990ea116e7a9f088` |
| Native `v144` `jk-bot-client` (`native/red-candidate-build.json`, bit-exact repro) | `3a0ffc7a4618182145096f59a4ed9ccd2a478f1bb21fe35966a014fffc27bb40` |
| `bots/weights/red_tactics_v3_elite.txt` (`5,088` B) | `852de6043e70d4344317bcbe0cc5f8c71351a37170b7a3faf5ebe35196fcc39c` |
| `web_bots/candidate/unified-v144.patch` (`12` files, zero `.orig`) | `7cca5de5d5547d708b1d8b8f3718f22543ef09da0e78b79e84f58b0c961f003f` |
| `web_bots/candidate/build_unified_v144.py` | `3ba90d23d508fb2e8bb5a5c321e8ea143d8b09be2ab652e65bcb1d9d70002035` |
| JKWeb WASM `jkBot.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `02479e008f2508b6bbacf002c7043ae280b74afbf80fb3f0b8cc4644ab89282b` |
| JKWeb WASM `openjkdf2.wasm` (Emscripten `6.0.12`, bit-exact across 2 builds) | `0e5f28c778607185f010e6a908ba6d2423256240fe92c91ae4b8240bfae09543` (`4,187,529` B) |
| JKWeb WASM `openjkdf2.js` (Emscripten `6.0.12`, bit-exact across 2 builds) | `b76bb1d3af87460da6a68ef40c15b00b49680efd0ce4e91bf1885bf2632c1d3f` (`573,024` B) |

## Measured Independent Verification Evidence (2026-11-28)

All native counts come from `86/86` `live_join_and_loadout_verified` receipts (`60/60` rate-0 + `26/26` real-time `1×`) under `/root/adjoin-mega-runs/v144-verify/` (`stage1_summary.json`, `stage2_summary.json`, `stage3_summary.json`) using seat- and join-order-swapped head-to-head matchups (`v144+V3` vs frozen `v143+V3` and frozen `v142`) on owned game files pinned by SHA-256 (`m4.jkl`, `m10.jkl`, `c3.jkl`, `jhs.jkl`, `m_boss15.jkl`, `nar-drill.gob`). Across all `86/86` `v144` bot runs, `RED_TACTICS_V3` loaded `version=3 mode=learned status=ready` with **`0` rejections** and **`0` weapon autoswitch hijacks**.

### Stage 1 — Native Head-to-Head A/B (`86/86` verified: `60/60` rate-0, `26/26` real-time `1×`)

| Suite & Opponent | Pace / Duration | Verified | Record (`v144+V3` vs opp) | Key Measured Outcomes (`v144+V3` vs opp) |
| --- | --- | ---: | --- | --- |
| **Bespin FF (`m4.jkl`) vs `v143+V3`** | `r0` 6×180s + `r1` 4×120s | `10/10` | **`6W–1L–3D`**, `14K/13D (1.077)` vs `9K/19D (0.474)` (`r0`: `4W–1L–1D` `11/12` vs `8/15`; `r1`: **`2W–0L–2D`** `3/1` [0 self/pit] vs `1/4`) | Auto shelf pickups **13 Conc + 11 Rail** vs 7+2; lift crushes **1** vs 3 (**0** lift confined vs 12); `frz>=3s=0`; `rim_conf=2` vs 3; `sec15_conf=1` vs 9; `reactor` traps **0** self-kills; `air_fire=5.8s`, `blk=11.7s/27`, `flank=48`, `gwait=22`, `sight=89.8%/93.4%`. |
| **Bespin FF (`m4.jkl`) vs `v142`** | `r0` 6×180s + `r1` 4×120s | `10/10` | `3W–4L–3D`, `10K/17D (0.588)` vs `11K/16D (0.688)` (`r0`: `7/14` vs `9/13`; `r1`: `3/3` vs `2/3`) | Auto shelf pickups **16 Conc + 10 Rail + 1 pit Conc** vs 8+5+2; lift crushes **0** vs 4; hijacks **0** vs 11 (`2` heavy); `sec-87` catwalk falls `5` vs `1` (see Honest Caveats). |
| **Bespin NF (`m4.jkl`) vs `v142`** | `r0` 4×180s | `4/4` | **`2W–0L–2D`**, `5K/4D (1.250)` vs `1K/7D (0.143)` | `confined=3` vs `26`; `deadend=0` vs `40`. |
| **Bespin NF (`m4.jkl`) vs `v143+V3`** | `r0` 4×180s + `r1` 2×120s | `6/6` | `r0`: `1W–2L–1D` `3K/10D` vs `8K/10D`; `r1`: **`2W–0L`** `2K/2D` vs `0K/2D` (`1.000×` clocks) | `r0`: `2` self-deaths vs `8` self / `6` lift crushes on `v143` (one `v144` match had `24` `sec 15` confined). |
| **Canyon Oasis FF (`m10.jkl`) vs `v143+V3`** | `r0` 6×180s + `r1` 2×120s | `8/8` | `r0`: **`3W–2L–1D`**, `14K/11D (1.273)` vs `11K/14D (0.786)`; `r1`: `2D` `2K/2D` vs `2K/2D` | **Rate-0 recovery confirmed**: **14 live `BOT_TRAP event=bait` + 5 sprung** vs `2/3` (`r1`: `3` bait); `wet=131s` vs `384s` (`r1`: `34s` vs `63s`); `H0_duel=0.259` vs `0.835`. |
| **Canyon Oasis FF (`m10.jkl`) vs `v142`** | `r0` 6×180s + `r1` 2×120s | `8/8` | `r0`: `2W–3L–1D` `10K/14D` vs `14K/10D`; `r1`: `1W–1L` `4K/3D (1.333)` vs `3K/4D` | `r0`: `7` live `bait` / `4` sprung; `r1`: `5` live `bait` / `3` sprung. |
| **Oasis FF Fair Perception (`ADJOIN_FAIR_PERCEPTION=1`) vs `v143+V3`** | `r0` 4×180s | `4/4` | **`2W–1L–1D`**, `8K/6D (1.333)` vs `6K/8D (0.750)` | `4` live `bait` + `2` sprung; Force Sight `77.2%` uptime. |
| **Oasis NF (`m10.jkl`) vs `v143+V3`** | `r0` 4×180s + `r1` 2×120s | `6/6` | `r0`: `1W–2L–1D` `12K/13D` vs `13K/12D`; `r1`: `1W–1L` `4K/5D` vs `5K/4D` | `r0`: `air_fire=14.4s` vs `7.1s`; `r1`: `wet=73.5s` vs `109.3s`. |
| **BGJ FF Sabers (`m_boss15.jkl`) vs `v143+V3`** | `r0` 6×180s + `r1` 2×120s | `8/8` | **`4W–1L–3D`**, **`13K/8D (1.625, 0 self/pit)`** vs `8K/15D (0.533)` (`r0`: **`3W–0L–3D`** `9/5` vs `5/11`; `r1`: `1W–1L` `4/3` vs `3/4`) | `r0`: **`flank=150` / `gwait=69`**, tap swings `113H/195L` vs `v143` `260H/335L` (far fewer wasted blocked swings, `0` self-deaths); `r1`: `flank=27` / `gwait=33`. |
| **BGJ FF Sabers (`m_boss15.jkl`) vs `v142`** | `r0` 6×180s + `r1` 2×120s | `8/8` | `r0`: `2W–3L–1D` `7K/9D` (`0` self) vs `9K/11D` (`4` self); `r1`: `2D` `0K/0D` | Zero self/pit deaths on `v144` vs `4` self-deaths on `v142`. |
| **Nar Drill NF (`nar-drill.gob`) vs `v143+V3`** | `r0` 4×180s + `r1` 2×120s | `6/6` | `r0`: `1W–1L–2D` `6K/6D` vs `6K/6D`; `r1`: `1W–1L` `4K/5D` vs `4K/4D` (`1.000×` clocks) | `r0`: `confined=15` vs `34` (`-56%`). |
| **JHS FF (`jhs.jkl`) vs `v143+V3`** | `r0` 4×180s | `4/4` | `1W–2L–1D` `7K/12D` (`6` self) vs `6K/9D` (`2` self) | Force Sight `86.9%` vs `56.6%`. |
| **C3 CTF Real-Time `1×` (`c3.jkl`) vs `v143+V3`** | `r1` 4×600s | `4/4` | **`14K/13D (1.077)`** vs `11K/17D (0.647)` | Exact **`1.00000×`** clocks on host/dark/light across all 4 matches, `0` step mismatches, `0` `step-dropped`; **live real-time `1×` flag capture** (`match-0001`: `Gold Team Captured The Flag!`, `v144` wins `27–5`, `6K/2D` vs `2K/7D`; active carries/returns in `match-0000` `9–9` and `match-0003` `5–5`). |

### Stage 2 — Bit-Exact JKWeb WASM Parity & Live Headless Chromium WebGL (`4/4` PASS)

Two independent Emscripten `6.0.12` builds (`build1=15.5s`, `build2=14.7s`) produced bit-exact `jkBot.c.o`, `openjkdf2.wasm`, and `openjkdf2.js`, and all `4/4` live 60s Chromium WebGL matches via pinned `relay.py` exited `rc=0` with `0` page/JS/WASM/WebGL errors and `0` discarded nav frames:

| Map | Duration | Verified | Key Measured Outcomes (`lily` / `red`) |
| --- | ---: | ---: | --- |
| **Bespin Mining Station** (`m4.jkl`) | `60s` | PASS | `lily 68.8s / red 60.7s`; `disc=0/0`; `BOT_LIFT=19`; `BOT_TRAP=3`; `BOT_RUNJUMP=6`; `Force Sight=6`; `saber_block=12`; `errors=0`. |
| **Canyon Oasis** (`m10.jkl`) | `60s` | PASS | `lily 65.5s (1K/0D) / red 60.7s (0K/1D)`; `disc=0/0`; `BOT_TRAP=8`; `BOT_RUNJUMP=132`; `Force Sight=6`; `saber_block=12`; `errors=0`. |
| **JHS** (`jhs.jkl`) | `60s` | PASS | `lily 72.0s / red 60.8s`; `disc=0/0`; `BOT_LIFT=6`; `BOT_TRAP=18`; `BOT_RUNJUMP=10`; `Force Sight=6`; `saber_block=13`; `errors=0`. |
| **C3 CTF** (`c3.jkl`) | `60s` | PASS | `lily 74.6s / red 60.6s`; `disc=0/0`; `BOT_LIFT=30`; `BOT_TRAP=2`; `BOT_RUNJUMP=186`; `BOT_CONFINED=0/0`; `Force Sight=6`; `saber_block=13`; `errors=0`. |

### Stage 3 — Repository & Standalone Test Suites

- **Python unittest (`discover -s tests`)**: `724/725` PASS (`12` skipped), including `13/13` in `tests/test_brain_v2.py`, `16/16` in `tests/test_bot_tactics.py`, and `native/tests/test_red_tactics_v2.py` bit-exact C-vs-Python parity.
- **Node.js suites**: `4/4` PASS (`test_web_bot_client.js`, `test_panel_ui.js`, `test_spectator_ui.js`, `test_spectator_geometry_ui.js`).
- **Native C standalone suites (`v144-src`)**: `5/5` bot C suites PASS (`run_bot_brain_model_tests.py`, `run_bot_loadout_tests.py`, `run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`) + C tactics/V2 parity + `21/21` `test_bot_tactic_fixes` + `test_bot_arming` + `4/4` `v144` primitive unit assertions (reactor-rim 16-dir escape, air/ledge recoil pit guard, saber `0x2000` guard-break & tap-to-reblock, catwalk edge centering). *(The 6th runner, `run_native_probe_traffic_tests.py`, targets server `sithNet.c` rather than bot `v144-src`.)*
- **JKWeb C standalone suites (`jkweb-v144-src`)**: `3/3` PASS (`run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`), plus single-unit `emcc 6.0.12 -Wall -c jkBot.c` (`0` warnings).

## Honest Caveats & Future Follow-Ups

- **Remaining `sec 87` catwalk / combat-jump falls on Bespin**: While `v144+V3` decisively beat `v143+V3` on Bespin FF (`6W–1L–3D`, `14K/13D` vs `9K/19D`, `0` self/pit in `r1-FF`) and eliminated under-deck lift crushes (`0` vs `4` on `v142`; `1` vs `3` on `v143`) and reactor presser self-kills (`0`), `sec 87` abyss falls still occurred during airborne combat Force jumps and knockback over `sec 35`/`sec 37` (`5` vs `1` `v142` in FF, contributing to the `3W–4L–3D` `10K/17D` vs `11K/16D` split against `v142`, plus `3` vs `1` `v143` in `r0-FF` and `5` across Bespin NF). Suppressing `Bot_TryCombatJump` while standing on narrow unrailed catwalks (`nearDrop`) is a clean follow-up for `v145`.
- **Single-match `sec 15` confinement outlier in Bespin NF**: While `sec 15` confinement dropped sharply on Bespin FF (`1` vs `9` on `v143`), one `r0` Bespin NF match still logged `24` `sec 15` confinements when a bot was pushed onto the steep funnel wall without Force Jump.
- **Pre-existing upstream receipt mismatch**: `tests/test_navigation_candidate.py` remains untouched on `feat/bespin-v144` and fails only because upstream `origin/main` updated `web_bots/BUILD.json` (`f0c52394…`) without updating `qa/navigation-candidate-source.json` (`0b006588…`), as previously documented in `docs/CANDIDATE_V142.md` and `docs/CANDIDATE_V143.md`.
- **`stock_navigation_replay` include path**: `stock_navigation_replay` was skipped against candidate `v144-src` because candidate `jkBotNavigation.inc` includes `red_transfer.inc`, which is outside `stock_navigation_replay`'s stock-only include path.
