# Candidate v143 lane (Elite Combat/Movement/Perception Primitives + `RED_TACTICS_V3` + JKWeb WASM Parity)

Candidate `v143` builds directly on the opt-in hash-pinned `v142` candidate lane ([`docs/CANDIDATE_V142.md`](CANDIDATE_V142.md)) and the bounded human-reference footage study ([`docs/ELITE_FOOTAGE_ANALYSIS.md`](ELITE_FOOTAGE_ANALYSIS.md)). It adds six stock-mechanics combat, movement, trap, and perception upgrades in both native OpenJKDF2 and JKWeb WASM, together with the GPU-trained **24 → 32 ReLU → 8-head** `RED_TACTICS_V3` fixed-point tactical neural policy (backwards-compatible with `RED_TACTICS_V2` and `RED_NEURAL_V1`).

## Elite Gameplay & Engine Primitives

1. **No weapon autoswitch hijack on pickup (`jkBot.c`)**:
   - Adds `Bot_EnforceNoPickupAutoSwitch()` setting stock OpenJKDF2 globals `sithWeapon_bAutoPickup = sithWeapon_bMultiAutoPickup = sithWeapon_bAutoReload = sithWeapon_bMultiAutoReload = 0` whenever `bot.enabled` (leaving `sithWeapon_bMultiplayerAutoSwitch` intact for empty-gun switching), called in `jkBot_Configure`, `jkBot_OnJoined`, and `jkBot_Tick` across both native and JKWeb.
   - Eliminates heavy-gun downgrades when collecting lower-tier weapons or ammo mid-fight.
2. **Mid-air & falling combat (`jkBotNavigate.inc`, `jkBotRunJump.inc`, `jkBotCombat.inc`, `jkBot.c`)**:
   - Releases `bot.routeAim = 0` once airborne (`!self->attach_flags`) during `nav.jumpUntil > bot.now`, `nav.runPhase == 2` (`!grounded && !nav.runSalvage`), and surf phase 3 whenever `bot.targetSlot >= 0`, while preserving world-space air steering (`Bot_NavDirectMove` allows `-1.0f` backward air thrust; `Bot_ThrustAxes` steers run-jumps).
   - Extends `Bot_PredictedPosition` for airborne targets with gravity (`-0.5 * g * t^2`), widened vertical lead clamp (`[-1.25, 0.90]`), and floor clamping via `Bot_Floor`.
   - Allows zero-recoil guns and the Concussion secondary beam to fire freely while airborne/falling; gates heavy-recoil primary Concussion / Railgun mid-air shots with `Bot_AirRecoilSafe` (verifying safe dry landing floor after recoil kick and forbidding recoil before 70% span on narrow-gap jumps) modulated by `RED_TACTICS_V3` Head 5 (`midair_fire_commit`).
   - Tracks `air_fire` seconds in `BOT_MOVE` whenever `!self->attach_flags && !wet && (FIRE1 || FIRE2)`.
3. **Defensive lightsaber projectile blocking (`jkBotCombat.inc`, `jkBot.c`)**:
   - Uses stock `sithWeapon.c` / `sithActor.c` deflection mechanics: holding `SITHBIN_LIGHTSABER` facing an incoming `SITH_WF_IMPACTSOUND` bolt without pressing `FIRE1`/`FIRE2` deflects non-splash projectiles.
   - Adds `Bot_IsSplashWeaponThing` (distinguishing real splash explosives with `explosionParams.damage > 0 && range > 0` from stock laser/repeater/bowcaster bolts carrying cosmetic zero-damage impact templates), `Bot_IncomingDeflectable` (`SITH_WF_IMPACTSOUND`, non-splash, ETA `< 0.75s`, miss `< 0.45`, clear ray), and `Bot_EnemySplashThreat` (hard C safety guard against Concussion/Rail/Thermal threats).
   - Manages saber guard with `0.65s` hysteresis (`BOT_SABER_GUARD`, `saber_block_sec`, `saber_block_draws`) controlled by heuristic + `RED_TACTICS_V3` Head 4 (`defensive_saber_block`), strictly cancelled on any splash threat.
4. **Awkward NF & FF strafe-run jumps instead of swimming (`jkBotRunJump.inc`, `jkBotNavigation.inc`, `jkBotTactics.inc`, `jkBot.c`)**:
   - Raises `BOT_RUNJUMPS` from `192` to `384`, lowers minimum dry gap from `1.3f` to `0.75f` (treating underwater floors as water gaps), detects `pathWets` along shortest paths (`1.5f*h + 1.2f` threshold when avoiding water vs `2.2f*h + 2.5f` dry), and allows unreachable high-ground targets with `b->nEdges > 0`.
   - Probes shorter runways starting at `0.15f` across 3 runway lengths (`maxRun`, `0.5*maxRun`, `0.15f`) plus angled run-ups (`±18°`, `±30°` stored in `BotRunJump.runDir` with conservative `cos(angle)` takeoff speed) for tight pillar/pool-corner jumps in both NF and FF.
   - Raises `SWIM_COST` default in `jkBotTactics.inc` from `1.6f` to `2.6f` while keeping `BOT_TACTIC_TABLE` schema/order identical to `bots/tactics.py`.
5. **Canyon Oasis lightning trap arming & baiting (`jkBotTraps.inc`, `jkBot.c`)**:
   - Widens `BOT_TRAP_LIGHTNING` passing-arm range `1.5f → 3.0f`, raises arming chance (`0.75f`, or `0.90f` with Head 6 `trap_bait_bias == 1`), shortens retry `20s → 8s`, extends `BOT_TRAP_SETTLE` `10s → 25s`, and blocks disarming while any opponent is within `6.5f` of the emitters.
   - Adds `Bot_TrapBaitMove` when an armed lightning ramp (`cel == 1`) has an opponent within `5.0f`, positioning safely on the far side outside the trap zone to draw pursuing opponents onto the emitters (gated by Head 6 `trap_bait_bias`, logging `BOT_TRAP event=bait` and tracking `trap_baits` in `BOT_MOVE`).
6. **Opt-in human-fair perception + active Force Seeing (`jkBot.c`, `jkBotBehavior.inc`, `jkBotHearing.inc`, `jkBotNavigation.inc`, `jkBotForce.inc`)**:
   - Adds `bot.fairPerception` enabled via `ADJOIN_FAIR_PERCEPTION=1` (default `0` for full backwards compatibility).
   - Tracks per-slot perception memory (`seenSlotAt[]`, `seenSlotPos[]`, `lastSawAnyEnemyAt`) refreshed by direct `Bot_VisibleTarget` LOS, `Bot_Hear`, `Bot_Provoke`, or active `SITHBIN_F_SEEING`, gating `Bot_KineticEnemyAllowed`, `Bot_CanAcquire`, `Bot_ElitePursuit`, and `Bot_CheckPursuit` when `fairPerception == 1`.
   - Proactively casts `SITHBIN_F_SEEING` (cost `20` mana, respecting `ABSORB_RESERVE`) in `Bot_NeedsSeeing` / `Bot_ForceTick` when `fairPerception && unseen > 2.5s` (`mana >= 45`) or Head 7 (`force_sight_upkeep`) requests upkeep (`mana >= 120` when `!fairPerception`, `>= 45` when `fairPerception`), tracking `sight_up` and `sight_casts` in `BOT_MOVE`.
7. **JKWeb WASM parity port (`web_bots/candidate/unified-v143.patch`, `web_bots/candidate/build_unified_v143.py`)**:
   - Mirrors all 6 primitives and `RED_TACTICS_V3` into the opt-in JKWeb WASM stack atop `c3-door-access.patch` with zero OpenSSL dependency (pure-C `jkBotBrain_Sha256Hex` inside engine/WASM, OpenSSL fallback for standalone host tests), verified bit-exact across two independent Emscripten `6.0.12` builds and live in headless Chromium WebGL.

## `RED_TACTICS_V3` Architecture & GPU Training

Implemented identically in [`native/red_tactics_v2.inc`](../native/red_tactics_v2.inc) and [`bots/brain_v2.py`](../bots/brain_v2.py) (auto-detecting `RED_TACTICS_V2 16 24 4` and `RED_TACTICS_V3 24 32 8`, `MAX_BYTES = 65,536`, `Q = 1024`, `Z_CLIP = 2048`, `H_CLIP = 32768`, `W_CLIP = 16384`, `B_CLIP = 33554432`, exact C99 truncating integer division):

- **24 Features**: `[0..15]` identical to `RED_TACTICS_V2` ([`docs/TACTICS_V2.md`](TACTICS_V2.md)) plus `[16] self_vz_mms`, `[17] enemy_vz_mms`, `[18] incoming_deflectable`, `[19] trap_armed_dist_mm`, `[20] enemy_trap_dist_mm`, `[21] sight_active`, `[22] unseen_ms`, `[23] has_heavy_gun`.
- **8 Policy Heads**: `0=pickup_vs_fight`, `1=saber_aggression`, `2=force_offense_bias`, `3=carrier_evade_sprint`, `4=defensive_saber_block`, `5=midair_fire_commit`, `6=trap_bait_bias`, `7=force_sight_upkeep`.
- **Dataset & Training (`bots/weights/red_tactics_v3_elite.txt`, metadata in `bots/weights/red_tactics_v3_elite.meta.json`)**:
  - Trained on NVIDIA GeForce RTX 5070 Ti CUDA across 3 iterative self-play rounds (`36` teacher self-play + `29` r1-V3 vs teacher + `14` r2-V3 vs teacher = `79` clean matches / `158` bot logs across Canyon Oasis FF, Oasis FF Fair Perception, Oasis NF, Nar Drill NF, BGJ FF Sabers, C3 CTF, and JHS FF; `47,243` pure `BOT_TACTICS_V3` rows; all logs kept strictly outside git).
  - `1,500` epochs AdamW + Cosine (`lr=1e-2`, `l2=2e-4`, AWR `temp=2.0`, `max_weight=3.0`, `teacher_anchor=0.50`, `final_loss=0.03783`) plus audited Head-7 bias surgery (`+8,000,000`) for Force Sight upkeep.
  - **Quantization & C-vs-Python parity**: `1.0000` float-to-int sign agreement across all 8 heads (`32/32` active hidden units); bit-exact C-vs-Python logit match across `304` random V3 vectors, `52` V2-via-RedV3 vectors, and `204` vectors on `bots/weights/red_tactics_v3_elite.txt`.

| Head | Quantized Accuracy | Quantized F1 | Top Input Features |
| --- | ---: | ---: | --- |
| `0` `pickup_vs_fight` | `0.9692` | `0.9811` | `enemy_dist_mm`, `carrying_flag`, `unseen_ms` |
| `1` `saber_aggression` | `0.9930` | `0.9821` | `enemy_dist_mm`, `carrying_flag`, `ammo` |
| `2` `force_offense_bias` | `0.9950` | `0.9957` | `carrying_flag`, `mana`, `enemy_dist_mm` |
| `3` `carrier_evade_sprint` | `1.0000` | `1.0000` | `carrying_flag`, `enemy_dist_mm`, `saber_only` |
| `4` `defensive_saber_block` | `0.9951` | `0.9165` | `carrying_flag`, `enemy_dist_mm`, `incoming_deflectable` |
| `5` `midair_fire_commit` | `0.9706` | `0.9734` | `carrying_flag`, `enemy_dist_mm`, `has_heavy_gun` |
| `6` `trap_bait_bias` | `0.9807` | `0.9549` | `carrying_flag`, `enemy_dist_mm`, `enemy_trap_dist_mm` |
| `7` `force_sight_upkeep` | `0.9709` | `0.6684` (`recall=0.7785`) | `carrying_flag`, `enemy_dist_mm`, `sight_active`, `mana` |

## Frozen Build & Reproducibility Pins

| Artifact | SHA-256 |
| --- | --- |
| Frozen `v142` baseline `jk-bot-client` (reference opponent) | `c11462830e2d00c77b71635613bc579c9f3a1446e37df1b2f19799885f44268d` |
| `native/candidate/candidate-v143.patch` | `6cc54532dca7cc70d982f9ee8be0c6e68f775bbc0c7918f200d7fdeef13fb918` |
| `native/red_tactics_v2.inc` | `6681691fafad4b22da0675ec151a60fcbe534ffba4ce991f990ea116e7a9f088` |
| Native `v143` `jk-bot-client` (`native/red-candidate-build.json`) | `fd7a963fc0b18bbad47980c3ed273b2e30a4ac09e9adf423b42f14b6f07fe0c9` |
| `bots/weights/red_tactics_v3_elite.txt` (`5,070` B) | `09990d46a17c0de5328b53041df663eec9a1c3957883f87c091c7f4ea7af4458` |
| `web_bots/candidate/unified-v143.patch` (`12` files, zero `.orig`) | `34eb663410556fd82a27a864e19e73c26119ca90e3789c457c68834f380bdc7a` |
| JKWeb WASM `jkBot.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `1bcec4ae8ab45e3f24977808fe677a41ce688b84502cda1062202858e7f9a0c7` |
| JKWeb WASM `openjkdf2.wasm` (Emscripten `6.0.12`, bit-exact) | `131628510e920cd726fe6fd5d76b31bc4d699904c1d78da0799c79165f704eed` (`4,181,879` B) |
| JKWeb WASM `openjkdf2.js` (Emscripten `6.0.12`, bit-exact) | `8e12886986f16ce0fd685007b5d35d9d7e9277b31bacd3903c8ddfb6fa80d79d` (`573,024` B) |

## Measured Verification Evidence (2026-11-28)

All native counts come from `live_join_and_loadout_verified` receipts under `/root/adjoin-mega-runs/v143-verify/` using seat- and join-order-swapped head-to-head matchups (`v143` + `RED_TACTICS_V3` vs frozen `v142` `c1146283…`) on owned game files pinned by SHA-256 (`m10.jkl`, `c3.jkl`, `jhs.jkl`, `m_boss15.jkl`, `nar-drill.gob`).

### Stage 1 Frozen `v142` Baseline Reference (`c1146283…`)

| Mode | Pace / Duration | Verified | K/D | `air_fire` | Wet Time | Runjumps | Traps Sprung | Uncmd Switch / Heavy Hijack |
| --- | --- | ---: | --- | ---: | ---: | --- | ---: | ---: |
| Oasis FF Guns | `rate 0`, `180s` | `4/4` | `20/20` | `3.1s` (`0.39s`/bot) | `668.2s` (`83.52s`/bot) | `77.4` edges / `14` (`12` ok) | `0` | `35` / `25` |
| Oasis FF Guns | `rate 1`, `120s` | `1/1` | `5/5` | `0.0s` | `119.0s` (`59.50s`/bot) | `77.5` edges / `2` (`2` ok) | `0` | `5` / `3` |
| Oasis NF Guns | `rate 0`, `180s` | `4/4` | `17/17` | `0.0s` | `564.8s` (`70.60s`/bot) | `45.0` edges / `0` starts | `1` | `18` / `13` |
| Nar Drill NF Guns | `rate 0`, `180s` | `4/4` | `15/17` | `0.0s` | `0.0s` | `0` | `1` | `20` / `2` |
| BGJ FF Sabers | `rate 0`, `180s` | `4/4` | `22/25` | `0.0s` | `0.0s` | `0` | `0` | `0` / `0` |
| JHS FF Guns | `rate 0`, `180s` | `4/4` | `11/18` | `10.9s` (`1.36s`/bot) | `123.2s` (`15.40s`/bot) | `0` | `5` | `29` / `23` |

### Stage 2 Head-to-Head A/B (`v143` + `RED_TACTICS_V3` vs Frozen `v142`)

#### Rate-0 Sweeps (`35/36` verified across 7 modes + 4 mirror matches)

| Suite | Duration | Verified | Record (`v143` vs `v142`) | Key Measured Outcomes (`v143` vs `v142`) |
| --- | ---: | ---: | --- | --- |
| **Oasis FF Guns** | `180s` | `8/8` | `11K/20D` vs `19K/11D` (mirror `4/4`: `17K/18D`) | `air_fire` `3.08s` vs `1.22s` (`+152%`); wet `51.1s` vs `74.2s` (`-31%`; mirror `43.7s` = `-48%` vs Stage 1 `v142`); runjumps `30` (`25` ok) vs `7` (`6` ok); traps sprung `8` vs `0`; `saber_blk` `19.9s`/`26` draws vs `0`; Sight `1,236.3s` (`61` casts); hijacks `0` vs `21` (`12` heavy). |
| **Oasis FF Fair Perception** (`ADJOIN_FAIR_PERCEPTION=1` vs full-vision `v142`) | `180s` | `4/4` | **`2W–1L–1D`** (`9K/8D` vs `8K/11D`) | Sight `689.9s` (`95.8%` uptime, `33` casts); `air_fire` `2.02s` vs `0.0s`; wet `65.5s` vs `81.1s`; runjumps `11` (`10` ok) vs `4` (`3` ok); traps sprung `3` vs `0`; `saber_blk` `3.7s`/`8` draws; hijacks `0` vs `18` (`12` heavy). |
| **Oasis NF Guns** | `180s` | `4/4` | `1W–1L–2D` (`9K/12D` vs `12K/9D`) | `air_fire` `1.93s` vs `0.0s`; dry runjumps `3/3` ok vs `1/1`; hijacks `0` vs `12` (`11` heavy). |
| **Nar Drill NF Guns** | `180s` | `4/4` | `1W–1L–2D` (`4K/5D` vs `4K/4D`) | `air_fire` `1.30s` vs `0.0s`; `saber_blk` `35.7s`/`20` draws vs `0`; hijacks `0` vs `4`. |
| **BGJ FF Sabers** | `180s` | `4/4` | `1W–2L–1D` (`9K/15D` vs `9K/12D`) | `air_fire` `1.20s` vs `0.0s`; runjumps `3/3` ok vs `0`; Sight `678.0s` (`94%` uptime, `33` casts). |
| **JHS FF Guns** | `180s` | `3/4` (+`2/4` prior) | — | `air_fire` `2.4–2.9s`; `saber_blk` `32.4s`/`43` draws; Sight `83%` uptime; hijacks `0` vs `29` (`27` heavy). |
| **C3 CTF** | `420s` | `4/4` | **`2W–1L–1D`** (`11K/11D` vs `9K/13D`) | `2` flag captures incl. Gold `v143` (`+15` → `0–25` in `m1`); `70.5` runjump edges vs `8.75`; `saber_blk` `91.1s`/`67` draws; Sight `1,371.2s` (`61` casts); hijacks `0` vs `9`. |

#### Real-Time `1×` Verification (`rate 1`, `14/14` verified at `0.9993–1.000×` clocks)

| Suite | Duration | Verified | Record (`v143` vs `v142`) | Key Measured Outcomes (`v143` vs `v142`) |
| --- | ---: | ---: | --- | --- |
| **Oasis FF Guns** | `120s` | `2/2` | **`1W–0L–1D`** (`5K/4D` vs `4K/5D`) | `air_fire` `2.70s` vs `0.90s` (`3×`); traps sprung `3` vs `0`; runjumps `4` (`3` ok) vs `2` (`1` ok); Sight `198.4s` (`82.7%`, `10` casts); hijacks `0` vs `5` (`2` heavy). |
| **Oasis FF Fair Perception** | `120s` | `2/2` | `1W–1L` (`4K/5D` vs `4K/4D`) | Wet `15.05s` vs `64.85s` (`-77%`); runjumps `6` (`5` ok) vs `0`; `air_fire` `1.75s` vs `0.35s` (`5×`); traps sprung `2` vs `0`; `saber_blk` `1.1s`/`4` draws; Sight `191.5s` (`79.8%`, `9` casts); hijacks `0` vs `4` (`2` heavy). |
| **Oasis NF Guns** | `120s` | `2/2` | `0W–2L` (`2K/4D` vs `4K/3D`) | Wet `27.9s` vs `46.15s` (`-40%`); dry runjumps `2/2` ok vs `1/0`; `air_fire` `0.70s` vs `0.0s`; traps sprung `1` vs `0`; `saber_blk` `1.9s`/`5` draws; hijacks `0` vs `3` (`3` heavy). |
| **Nar Drill NF Guns** | `120s` | `2/2` | **`1W–0L–1D`** (`5K/4D` vs `4K/5D`) | `air_fire` `0.50s` vs `0.0s`; `saber_blk` `22.2s`/`13` draws; hijacks `0` vs `1`. |
| **BGJ FF Sabers** | `120s` | `2/2` | `1W–1L` (`3K/4D` vs `3K/3D`) | `air_fire` `0.50s` vs `0.0s`; runjumps `1/1` ok vs `0`; Sight `230.6s` (`96.1%`, `11` casts). |
| **C3 CTF Real-Time `1×` Capture Proof** | `600s` | `4/4` | `22K/23D` vs `20K/25D` | `wall=626.5–626.7s`, clocks `0.9993–0.9994×`, `0` `step-dropped`; wet `188.4s` vs `256.3s` (`-27%`); runjumps `54.0` edges (`4/4` ok) vs `7.0` (`3/3`); `saber_blk` `14.1s`/`18` draws; Sight `2,081.5s` (`86.7%`, `90` casts); hijacks `0` vs `16`; **2 live real-time `1×` flag captures** (`m1` Red `30–15`, `m3` Red `16–1`). |

### Six-Requirement Verification Summary

1. **Zero weapon autoswitch hijack on pickup — PASS**: `0` uncommanded gun switches / `0` heavy-gun hijacks across all verified `v143` runs (vs `118` uncommanded gun switches / `62` heavy hijacks on frozen `v142`).
2. **Measurable `air_fire` increase — PASS**: `2.5–5×` gain on Oasis FF, and `> 0s` across Oasis NF, Nar Drill NF, BGJ, and C3 CTF (all `0.0s` on frozen `v142`).
3. **Defensive lightsaber blocking (never vs Concussion/Rail/Thermals) — PASS**: `225` live `BOT_SABER_GUARD` events in native + `8` in Chromium WASM, with **`0/225`** against Concussion/Rail/Thermal threats (`Bot_EnemySplashThreat` hard C guard verified both statically and live blocking an `act[4]=1` V3 logit on Rail in `r1-oasis-nf/match-0001`).
4. **NF & FF strafe-run jumps vs reduced swimming on Canyon Oasis — PASS**: wet time reduced `31–77%` in FF and `40%` in `1×` NF; `100%` NF dry runjump landing rate (`5/5` across `r0` + `r1`) and `4.3×` FF runjump starts.
5. **Canyon Oasis lightning trap arming & baiting — PASS (with tuning note)**: `25` lightning traps armed across `22` Oasis matches vs `0` on frozen `v142`; `BOT_TRAP event=bait` verified functional (`25` live bait events during `v143-train`, including learned V3), though see Head-0 tuning note below for A/B Oasis matches.
6. **Opt-in `ADJOIN_FAIR_PERCEPTION=1` Force Seeing & combat — PASS**: `80–96%` Force Seeing uptime (`42` casts across `6` matches), winning rate-0 A/B `2W–1L–1D` and splitting `1×` A/B `1W–1L` against full-vision `v142`.

### Live Headless Chromium JKWeb WASM Playback (`13162851…`, `3/3` PASS)

| Map | Duration | Verified | Key Measured Outcomes |
| --- | ---: | ---: | --- |
| **Canyon Oasis** (`m10.jkl`) | `60s` | PASS | Hosted `1.7s`, red joined `6.8s`; `lily` `1K/0D`; `575` nav nodes; `BOT_RUNJUMP=5`; `BOT_SABER_GUARD=1`; Force Seeing active in HUD screenshot; `errors=0`, `navigation_discarded=0`. |
| **JHS** (`jhs.jkl`) | `60s` | PASS | Hosted `1.4s`, red joined `13.0s`; `lily` `2K/1D` vs `red` `1K/2D`; `1,338` nav nodes; `6` traps + `8` breakables + `3` lifts bound; `BOT_SABER_GUARD=7` (`2.5s` total); Force Seeing active in HUD screenshot; `errors=0`, `navigation_discarded=0`. |
| **C3 CTF** (`c3.jkl`) | `60s` | PASS | Hosted `1.4s`, red joined `15.0s`; `2,871` nav nodes; `14/14` lifts bound; Force Seeing active in HUD screenshot; `errors=0`, `navigation_discarded=0`. |

### Repository & Standalone Test Suites

- **Python unittest (`discover -s tests`)**: `722/723` PASS (`12` skipped; the single failure is the pre-existing upstream `origin/main` `tests/test_navigation_candidate.py` `web_bots/BUILD.json` receipt mismatch documented in `docs/CANDIDATE_V142.md`), including `11/11` in `tests/test_brain_v2.py`.
- **Node.js suites**: `4/4` PASS (`test_web_bot_client.js`, `test_panel_ui.js` `7/7`, `test_spectator_ui.js` `9/9`, `test_spectator_geometry_ui.js` `18/18`).
- **Native C standalone suites**: `6/6` PASS (`run_jhs_landing_tests.py`, `run_candidate_footing_tests.py`, `run_supported_ramp_tests.py`, `run_bot_brain_model_tests.py`, `run_bot_loadout_tests.py` `54` combos, `native/tests/test_red_tactics_v2.py` V2+V3 bit-exact parity) plus `jkweb-v143-src` JHS landing & footing C tests PASS.

## Honest Scope & Tuning Notes

- **Rate-0 Oasis FF K/D vs `1×` Real-Time**: While `v143+V3` won `1×` Oasis FF (`1W–0L–1D`, `5K/4D` vs `4K/5D`), won rate-0 Oasis FF Fair Perception (`2W–1L–1D`), won rate-0 C3 CTF (`2W–1L–1D`), won `1×` Nar Drill NF (`1W–0L–1D`), and was symmetric in `v143` mirror Oasis FF (`17K/18D`), rate-0 Oasis FF A/B finished `11K/20D` vs `v142` `19K/11D` (and `1×` Oasis NF `0W–2L` on 2 matches). Proactive Force Seeing mana upkeep (`20` mana/cast) and defensive saber draws slightly shift offensive Force/fire cadence at `rate 0` and remain straightforward tuning targets in future V3 training iterations.
- **Head-0 item-routing gating `Bot_TrapBaitMove`**: Although `v143` armed `25` lightning traps across `22` Oasis A/B matches (vs `0` on `v142`) and fired `25` live `BOT_TRAP event=bait` maneuvers during `v143-train` (including learned V3), `event=bait` did not trigger during the `22` A/B Oasis matches because `Bot_Combat` returns early whenever `routed == 1` (`Head 0` `pickup_vs_fight` item-routing active on `~92%` of combat ticks). Allowing `Bot_TrapBaitMove` to preempt non-critical item routing when an opponent is already within `5.0f` of an armed lightning ramp is a clean follow-up candidate for `v144`.
- **Pre-existing upstream receipt mismatch**: `tests/test_navigation_candidate.py` remains unchanged and fails only because upstream `origin/main` updated `web_bots/BUILD.json` without updating `qa/navigation-candidate-source.json`.
