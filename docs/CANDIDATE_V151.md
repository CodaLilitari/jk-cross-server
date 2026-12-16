# Candidate v151 lane (3D-Aimed Riding Lift Activation, Lift Ride-Dwell Guard, 2-Fail Regular-to-Ceiling-Safe Force Jump Fallback & Short-Runway `RunJump`, Self-Sequencer-Mine Damage Prevention, and Pure-`v151` `RED_TACTICS_V3` Retrain)

Candidate `v151` stacks cleanly on `feat/combat-runjump-v150` (`3bed118f`, PR #11 including opt-in `--score-limit` & `--cycle-maps` WASM map rotation, [`docs/CANDIDATE_V150.md`](CANDIDATE_V150.md)) without altering the `RED_TACTICS_V3` (`24 → 32 ReLU → 8`) schema/ABI (`native/red_tactics_v2.inc`, `6681691f…`), the canonical 8-argument `Bot_StandingFloor` signature, `BotTrap` `t->thing = -1` invariants, or the stock `bin/bots-jkweb/`, `web_bots/BUILD.json`, and `web_bots/engine-relink.tar.gz` lane. All 4 fixes use 100% general stock JK1 physics, COG, and input rules (zero map-name checks, zero hardcoded coordinates, `0` AI GCC warnings), mirrored bit-exact across native OpenJKDF2 (`candidate-v151.patch`, 21 files) and JKWeb WASM (`unified-v151.patch`, Emscripten `6.0.12` bit-exact, recompiling both `AI/jkBot.c.o` and `Gui/jkGUIMultiplayer.c.o`), paired with a 3-round pure-`v151` `RED_TACTICS_V3` retrain (`d718fdb4…`, `108` matches / `95,262` V3 rows on `NVIDIA GeForce RTX 5070 Ti`).

## Candidate v151 Engine, AI & `RED_TACTICS_V3` Deliverables

1. **3D-Aimed Riding Lift Activation (`jkBotNavigate.inc`)**:
   - Added `Bot_LiftOnDeck` (3DO top-face ray + deck AABB), full 3D eye-to-button yaw+pitch aiming (`bot.routeAim = 1`) inside `Bot_LiftPress` (fixing dry-land horizontal `pitch = 0` aiming flying over below-eye wall switches such as `m2` button `970`), and an on-deck `Bot_ThrustAxes` (`fast = 0`) micro-step fallback when `Bot_NavDirectMove` refuses on the deck (`m2` `button=970 riding=1`, `m4` `button=1672/1678 riding=1`, and `bgj` `button=609/777 riding=1` all verified live with **`0` riding lift timeouts** across all `31/31` auditor matches).
2. **Lift Ride-Dwell Guard (`jkBotNavigation.inc`, `jkBotNavigate.inc`)**:
   - Tracked `nav.liftBoardedId` / `nav.liftBoardedAt` (reset on map join / `!riding` / lift change, refreshed on lift motion `still < 0.20s` and on riding `Bot_LiftPress` press) and enforced `rideWait >= 1.15s` before `canStepOff` or threshold-lift re-press, eliminating Bespin `00_elev_switch2.cog` (`sleep(0.25)`) premature `still = 0.8–0.9s` step-off loops (`0 / 4` premature step-offs on `v151` vs `4 / 13` in MP2 and `3 / 6` in TDM on `v150`) while keeping button-only lifts (`thresholds == 0 && plates == 0`) instant.
3. **2-Fail Regular-to-Ceiling-Safe Force Jump Fallback & Short-Runway `RunJump` (`jkBotNavigation.inc`, `jkBotNavigate.inc`, `jkBotRunJump.inc`)**:
   - Added a `35s`-window / `0.5s`-debounced per-edge `nav.regJumpFails[16]` tracker, origin-aware `Bot_PlanUpgradedForceJumpFrom` (requiring verified `Bot_ForceJumpProfile` and `minHold <= hold <= safeMax`, zero blind arcs, strictly Force-enabled modes only) + `Bot_PlanUpgradedRunForceJump` (stock `RunJump_Flight` + ceiling safety for regular `hold = 0.00` RunJumps), fixed `nav.jumpUntil` expiry leaks and `forceJumpPending` abort strikes, and tightened short-runway (`< 0.25u`) Phase-0 entry plus Phase-1 lip jump lookahead (`1.8 * dt + 0.055u`).
   - Verified live on `m2` (`BOT_ROUTE_JUMP` `380→351 fails=2 hold=0.25`), `m4` (`177→289 fails=2 hold=0.22 runjump=1`), and `m_boss17` (`67→174 fails=2 hold=0.22 runjump=1 → ok=1`), while boosting `m10` Concussion alcove RunJump climbs to **`26 / 30` (`86.7%`, `+117%` more climbs than `v150`)** with **`fj_tap (< 0.15s) == 0 == fj_tr`** across all `31/31` auditor matches.
4. **Self-Sequencer-Mine Damage Prevention (`jkBot.c`, `jkBotOrdnance.inc`)**:
   - Added 16-direction `Bot_MineEscapeDir` (`>= 0.85u` dry unobstructed escape corridor required pre-plant + post-plant sprint), lift-wait plant suppression and raised choke minimums (`lift 0.45..0.85u`, `door 0.35..0.68u`), immediate post-plant `Bot_RegisterLaidMine` + `nav.mineClearUntil` (persisting across replication lag in `Bot_ScanHazards` and completing Phase-3 `laid` cleanly in `Bot_OrdnanceTick`), 16-direction non-pinning `Bot_EscapeHazard` (`limit = trigger + collideSize + 0.28u`, `Bot_HazardReach = trigger + 0.35u`), and `Bot_StepIntoMine` guarding `Bot_Move` and `saberKite`.
   - Slashed own-mine hazard encounters **`-83.3%` to `-97.6%`** (`own<0.45u` cut **`-98.3%` to `-100%`**) with **`0` self-mine damage events and `0` self-mine suicides** across every match (vs `6` self-mine blast hits + `1` lethal self-mine suicide on `v150`).
5. **3-Round Pure-`v151` `RED_TACTICS_V3` Retrain on RTX 5070 Ti (`bots/weights/red_tactics_v3_elite.{txt,meta.json}`)**:
   - Collected **`108/108` verified pure-`v151` matches** (`236` bot logs = **`95,262` `BOT_TACTICS_V3` rows** / `267,556` `BOT_RED_STATE` rows across all 12 MP/TDM/CTF scenarios: `r1` `46` → `r2` `36` → `r3` `26`) and trained `2,000` epochs in `2.96s` on `NVIDIA GeForce RTX 5070 Ti` (`final_loss = 0.05055`, **`32/32` active hidden units**, **`min_quant_sign_agreement = 0.9995`**, **`1,004/1,004` bit-exact C `RedV3_Forward` == Python `TacticsV3Model.forward_logits`**).
   - Beat frozen `v149_V3` (`5966e126…`) **`9–7–2`** (`+40 vs +39` net, **`-46%` self-destructs `13 → 7`**, **`-18%` confinements `38 → 31`**, **`+1.61 pp` `run%`**) in the 18-match multi-mode A/B gate and passed 4-seat `60 FPS` JKWeb WASM `--tactics-model` verification.

## Frozen Build & Reproducibility Pins

All hashes below were verified bit-exact across two independent builds (native GCC `15.2.0` with `0` AI warnings `-Werror=implicit-function-declaration`, and JKWeb Emscripten `6.0.12`) and cross-checked on disk with `sha256sum`:

| Artifact | SHA-256 |
| --- | --- |
| Frozen `v150` baseline `jk-bot-client` (reference H2H opponent, `9,186,656` B) | `d809e5fdbf9f36883442660bdc495be13963cd014fbb978757064931cbcc16be` |
| `native/candidate/candidate-v151.patch` (`21` files, `13,856` lines, `0` AI GCC warnings) | `46bf7f8cf567e79d9d79edec5db158214b4c2d8f9cf3e34f0697d4bdb6bddd42` |
| `native/red_tactics_v2.inc` (unchanged V2/V3 schema) | `6681691fafad4b22da0675ec151a60fcbe534ffba4ce991f990ea116e7a9f088` |
| `native/red-candidate-build.json` (native candidate receipt) | `57e113d9630d54c810226dfcb26ded859bba5982f544278bf4a471610c007f54` |
| `native/build_red_candidate.py` (native candidate builder) | `106fbd3d9e035131118566c174469a3a2fe79ea118d1777fcfbf0a62332e38bb` |
| Native `v151` `jk-bot-client` (bit-exact across 2 independent builds, `9,215,872` B) | `475e7ea5b688e735ca221873e9f7c898faa3d465f267ad665b8c065466d30edc` |
| `bots/weights/red_tactics_v3_elite.txt` (`v151`-retrained V3 weights, `5,078` B) | `d718fdb4147e6bf30da0e5b70a12560f4865d6f338062da1802e70fba218d4f8` |
| `bots/weights/red_tactics_v3_elite.meta.json` (`108` matches / `95,262` rows provenance) | `d167292e395ba614280787ef8aa4371c9ce9b93c73e466c36bd5d3b9dc7f03af` |
| `web_bots/candidate/unified-v151.patch` (`17` files incl. `red_tactics_v2.inc`, zero `.orig`, `13,318` lines) | `408aac27598d02d32fb62061db37ec18cf4b98c3887598c408644425a0be15e4` |
| `web_bots/candidate/build_unified_v151.py` (relinks PR #8 `rdCache` archive `92a0489e…`) | `9d46640f09ff70246ff728fdccf68cf136e5a4a3205284dfe69b6b89209cf5c4` |
| JKWeb WASM `jkBot.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `dd9c43c096009ce9dbbadda81c08f9d9c546f5b813358c90ca8f9e65f0c7472a` |
| JKWeb WASM `jkGUIMultiplayer.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `6893c5c09b84fd58677c61a7f4d56046a5d79815faf2314a44dc44ae737a18a4` |
| JKWeb WASM `openjkdf2.wasm` (Emscripten `6.0.12`, bit-exact, `4,359,397` B) | `e49043629534e6c37d86948ba98124e51d20195bb86c99b4d6a70dc0b094c296` |
| JKWeb WASM `openjkdf2.js` (Emscripten `6.0.12`, bit-exact, `573,024` B) | `9873f037b08f98d073d3b79657a031d2d125b9bebabf0da8118f518288514265` |
| `native/tests/run_v151_unit_tests.py` (4-fix standalone `v151` C unit suite) | `525b0acd55c4e1d7110372d628077f6046428e90fcd35ef70f3898f476d5759f` |

## Phase 1 — Independent 4-Auditor Sign-Off (`31/31` First-Pass Verified — `v151` Won ALL 4 Suites vs Frozen `v150`)

Four independent domain auditors verified `v151` (`475e7ea5…`) against frozen `v150` (`d809e5fd…`) under controlled `RED_TACTICS_V3` weights (`5966e126…`) across **`31/31` first-pass matches (`0` retries, `0` crashes)**: **`v151` won every single domain** (`tdm-auditor` `3–2–1`, `mp-auditor-1` `4–2–2`, `mp-auditor-2` `6–4–4`, `ctf-auditor` `143–117` pts / `7–5` caps), alongside `11/11` dev H2H (`5–2–4`, `-71%` SDs). Across **100% of `v151` bot-runs**: **`0 / 147` (`0.0%`) loaded-heavy saber guards**, **`0` riding lift timeouts**, **`0` Bespin premature step-offs**, **`fj_tap (< 0.15s) = 0 == fj_tr = 0`**, **`0` self-mine damage / suicides**, **`0` TDM TKs**, **`0` CTF drownings**, **`fullhp_hp == 0`**, **`nav_dryDuck == 0`**, and **`100%` V3 `ready`**.

### Track A — 2v2 Team H2H Sign-Off (`tdm-auditor`, `6/6` First-Pass PASS — `v151` Team WON `3–2–1`, `+35 vs +29`)

Side-balanced `2× v151` vs `2× v150` Team H2H (`180s` `rate=0`; `/root/adjoin-mega-runs/v151-audit/tdm-auditor/summary.json`):

| Match (`2v2` H2H, `180s`, `r0`) | `v151` Side | Result | Team Score (`151:150`) | PvP K (`151:150`) | TK (`151:150`) | SD (`151:150`) | `run%` (`151/150`) | Lift (`ridePress` / `premStep`) | RJ (`151` vs `150`) | Nav |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | ---: |
| `m2` `ff-guns 0x100` | Red | `L` | `5 : 6` | `6 : 6` | **`0 : 0`** | `1 : 0` | **`68.8% / 66.2%`** | `rp=0v0, prem=0v0` | `0/0` vs `0/0` | `35/46` |
| `m4` `ff-guns 0x100` | Gold | **`W`** | **`4 : -3`** | **`6 : 2`** | **`0 : 0`** | **`2 : 5`** | **`62.8% / 49.4%` (`+13.4`)** | **`rp=2v0, prem=0/0 vs 3/6`** | **`2/2`** vs `1/1` | **`70/70`** |
| `m10` `ff-guns 0x100` | Red | **`W`** | **`9 : 8`** | **`9 : 8`** | **`0 : 0`** | **`0 : 0`** | `85.4% / 86.6%` | `rp=0v0, prem=0v0` | **`4/5` (`80%`)** vs `9/11` | **`41/42`** |
| `m5` `ff-guns 0x100` | Gold | `L` | `0 : 2` | `3 : 3` | **`0 : 0`** | `3 : 1` | `65.6% / 69.0%` | `rp=0v0, prem=0v0` | `1/2` vs `0/0` | `120/129` |
| `m_boss17` `ff-guns 0x100` | Red | **`W`** | **`10 : 9`** | **`10 : 9`** | **`0 : 0`** | **`0 : 0`** | **`84.1% / 77.6%` (`+6.5`)** | `rp=0v0, prem=0v0` | `2/9 (up=1)` vs `1/6` | `12/13` |
| `bgj` (`m_boss15`) `ff-sabers` | Gold | `D` | `7 : 7` | `7 : 7` | **`0 : 0`** | **`0 : 0`** | `76.6% / 78.8%` | **`rp=1v0`**, `prem=0v0` | `0/0` vs `0/0` | **`16/16`** |
| **Aggregate (`6m`, `12v12` bots)** | `3R/3G` | **`3–2–1`** | **`+35 : +29`** | **`41 : 35` (`+17.1%`)** | **`0 : 0`** | `6 : 6` | **`74.4% / 71.7%` (`+2.7`)** | **`rp=3v0, prem=0/0 vs 3/6`** | `9/18 (up=1)` vs `11/18` | **`100%`** |

### Track B — Stock DM H2H Sign-Off: `m2`, `m5`, `m_boss17` (`mp-auditor-1`, `8/8` First-Pass PASS — `v151` WON `4–2–2`)

Seat- and join-order-swapped H2H (`180s` `rate=0`; `/root/adjoin-mega-runs/v151-audit/mp-auditor-1/summary.json`):

| Suite (`n`) | W–L–D (`D`/`L`) | PvP K (`v151` vs `v150`) | SD (`fan/fall/mine`) | Run% (`v151` vs `v150`) | Spd% | Conf | Key Checks |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `m2` `ff-guns` (`4`) | **`2–0–2`** (`0–0–2`/`2–0–0`) | `3` vs `3` | **`0` vs `3`** (`0/0v2/0v1`) | **`74%` vs `73%`** | `97/97%` | **`10` vs `15`** | **`btn=970 riding=1` (`liftTO 0v2`)**, **`ownHaz 2 vs 85` (`-97.6%`, `0` vs `1` mine suicide!)** |
| `m5` `ff-guns` (`2`) | `1–1–0` (`0–1`/`1–0`) | **`4` vs `3`** | `1` vs `0` | **`76%` vs `72%`** | `97/98%` | `7` vs `5` | `nav 120/125/129`, `m1` won `3–0` |
| `m_boss17` `ff-guns` (`2`) | `1–1–0` (`1–0`/`0–1`) | `5` vs `6` | **`0` vs `0`** | `83%` vs `84%` | **`95/87%`** | **`0` vs `1`** | **`item 15` `2/2` (`100%`)**, **`fails=2` `67→174` `ok=1` live!** |
| **Total (`8`)** | **`4–2–2`** (`L 3–1–0`) | `12` vs `12` | **`1` vs `3` (`-67%`)** | **`76.6%` vs `75.3%`** | **`96.6%` vs `94.8%`** | **`17` vs `21` (`-19%`)** | **`own<0.45u 0` vs `37` (`-100%`)**, `fj_tap = 0 == fj_tr = 0` |

### Track C — Core Stock DM + JHS H2H Sign-Off: `m4`, `m10`, `m_boss15`, `jhs` (`mp-auditor-2`, `14/14` First-Pass PASS — `v151` WON `6–4–4`)

Seat- and join-order-swapped H2H (`180s` `rate=0`; `/root/adjoin-mega-runs/v151-audit/mp-auditor-2/summary.json`):

| Suite (`180s`, `r0`) | `M` | `v151` W–L–D | `v151` K/D (SD) | `v150` K/D (SD) | `run%` (`151/150`) | `spd%` (`151/150`) | `cnf` (`151/150`) | `mines` (`151/150`) | Nav (`151` / `150`) |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `m10` `ff-guns` | `4` | `1–2–1` | `7/9 (0)` | `9/7 (0)` | **`87.0 / 86.4%`** | `79.5 / 81.0%` | `12 / 12` | `13 / 17` | **`41/42` / `41/42`** |
| `m10` `nf-sabers` | `2` | `0–0–2` | `4/4 (0)` | `4/4 (0)` | **`91.8 / 91.8%`** | `0.0 / 0.0%` | `2 / 1` | **`0 / 0`** | **`41/42` / `41/42`** |
| `m4` Bespin `ff-guns` | `4` | **`2–1–1`** | **`5/8 (6)`** | `2/10 (5)` | **`59.3 / 57.1%`** | `92.9 / 93.0%` | `19 / 8` | `8 / 18` | **`69–70/70` / `70/70`** |
| `bgj` (`m_boss15`) `ff-guns` | `2` | **`2–0–0`** | **`3/1 (0)`** | `1/5 (2)` | **`74.2 / 44.7%` (`+29.5`)** | **`91.0 / 88.8%`** | **`1 / 3`** | `0 / 0` | **`16/16` / `16/16`** |
| `jhs` `nf-guns` | `2` | `1–1–0` | `2/6 (2)` | `4/2 (0)` | `62.4 / 83.2%` | `0.0 / 0.0%` | **`1 / 10` (`-90%`)** | `6 / 2` | **`90/115` / `90/115`** |
| **Overall (`14m`)** | `14` | **`6–4–4`** (`D 3–2–2` / `L 3–2–2`) | **`21/28 (8)`** | `20/28 (7)` | **`75.2 / 73.2%` (`+2.0`)** | **`63.5 / 63.1%`** | `35 / 34` | `27 / 37` | **`26/30` (`86.7%`) `m10` alcove RJ!** |

- **`ridePress = 8` vs `0`** (`0` riding lift timeouts vs `129.1s` `bgj` deck hang on `v150`), **`premStepOff = 0/4` vs `4/13` (`30.8%`)**, **`ownHaz` cut `-83.3%` (`17` vs `102`, `own<0.45u` `1` vs `59` `-98.3%`, `cramped = 9`, `0` self-mine dmg vs `2` on `v150`)**, **`0` NF Force-Jump violations**, and **`fj_tap = 0 == fj_tr = 0`**.

### Track D — Stock CTF H2H Sign-Off: `c1`, `c2`, `c3` (`ctf-auditor`, `3/3` First-Pass PASS — `v151` Leads `143–117` & `7–5` Caps)

Direct CTF H2H (`v151+V3` vs frozen `v150+V3`; `/root/adjoin-mega-runs/v151-audit/ctf-auditor/summary.json`):

| Match | Score (`151` vs `150`) | Caps (`151` vs `150`) | Coverage (`T1` / `T2`) | Lifts / `liftTO` / `premStep` | `run%` (`151` vs `150`) | `spd%` (`151` vs `150`) | `still_10s` (`lift`) | Safety |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- | --- |
| `c1` `1×` `60s` (`151R` vs `150G`) | **`42 – 3` (W)** | **`2 – 0`** | **`85/90` / `85/90`** | `1/1` / **`0` / `0`** | **`82.9%`** vs `82.0%` | **`99.8%`** vs `88.4%` | **`0 (0)`** vs `0 (0)` | `0` `2v0`, `drn=0, fl=0` |
| `c2` `r0` `300s` (`150R` vs `151G`) | `101 – 95` (`151G`) | **`5 – 5`** | **`129/133` / `129/133`** | **`6/6` / `0` / `0`** | `77.9%` vs `81.0%` | **`92.0%`** vs `81.9%` | **`0 (0)`** vs `0 (0)` | **`0` `dE`**, `drn=0, fl=0` |
| `c3` `r0` `600s` (`151R` vs `150G`) | `6 – 13` | `0 – 0` | **`146/161` / `146/161`** | **`14/14` / `0` / `0`** | `55.6%` vs `76.8%` | `70.0%` (`89.7%` dry) | **`8 (1)` vs `2 (9)`** | **`0` drn, `0` fl** |
| **Aggregate (`3m`)** | **`143 – 117`** | **`7 – 5` (`+2` caps)** | **`100%` baseline** | **`21/21` / `0` / `0`** | `72.1%` vs `79.9%` | **`87.3%` vs `80.2%` (`+7.1`)** | **`c3` lift `still_10s` `9→1` (`-89%`)** | **`0` drn, `0` fl, `0` SG-hvy** |

## Phase 2 — Pure-`v151` `RED_TACTICS_V3` Retrain, 18-Match A/B Gate & 4-Seat 60 FPS JKWeb Verification

- **18-Match Hard Multi-Mode A/B Gate (`v151 + new_v151_V3` `d718fdb4…` vs `v151 + frozen_v149_V3` `5966e126…`, `9` Side-A + `9` Side-B; `/root/adjoin-mega-runs/v151-train/summary.json`)**:
  - **Overall (`18/18` first-pass, `40` bot-runs)**: **`new_v151_V3` WON `9–7–2`**, **Net Score `+40 vs +39` (`+1`)**, **Self-Destructs slashed `13 → 7` (`-46%`)**, **Confinements cut `38 → 31` (`-18%`)**, **On-Foot `run%` `74.56% vs 72.95%` (`+1.61 pp`)** *(all 3 Round-3 candidates beat `v149_V3` for a combined `25–21–8`)*.
  - **Per-mode highlights**: `m10_ff_guns` Net `+6 vs +4` (SD `0 vs 1`), `mboss17_ff_guns` `+5 vs +1`, `m5_ff_guns` `+1 vs 0` (SD `0 vs 1`), `jhs_nf_guns` `1–0–1` (`+4 vs +1`), `m10_sabers` `1–1–0` (`+5 vs +5`, `0` SD), `tdm_m2_2v2` `+5 vs +2` (SD `1 vs 4`), `ctf` (`c1+c2+c3`) **`2–1–0`** (`+9 vs +6` net, SD `0 vs 1`).
  - **Strict invariants (`100%` PASS)**: **`40/40` V3 `ready` (`0` rejects)**, **`0` loaded-heavy saber guards**, **`0` TDM TKs**, **`0` CTF drownings**, **`0` self-mine suicides**, **`fullhp_hp == 0`**, **`nav_dryDuck == 0`**, **`fj_tr == 0`**.
- **4-Seat Local JKWeb WASM `--tactics-model` Smoke (`jkweb-v151-verified` `e4904362…`, `m10.jkl`, `lily,t800,jan,yun` on WSLg RTX 5070 Ti + Joiner Zero-Render; `/root/adjoin-mega-runs/v151-train/jkweb-smoke/summary.json`)**:
  - **`30.0s` game in `30.09s` wall (`0.997×`)**, **`4/4` seats logged `version=3 mode=learned model=d718fdb4… status=ready`**, locked **`60 FPS`** (`dt_median = 0.016–0.017s`, **`dt_max = 0.017s` across all 4 seats, `0` frames `> 36 ms`**), **`90.9%` mean on-foot `run%`**, **`93.4%` mean dry Force Speed**, `fullhp_hp == 0`, crisp 3D `lily-final.png` (`350 KB`, `99.9%` non-black), plus 2-seat `m2.jkl` `--score-limit 2 --cycle-maps` WASM smoke (`58.8–62.5 FPS`, `0` crashes).

## Stage 3 — Repository & Standalone Test Suites

- **Native & JKWeb standalone C suites**: **`20/20` PASS** (`10/10` native `v151-src` + `10/10` `jkweb-v151-src`: `run_v151_unit_tests.py` 4 fixes, `run_v150_unit_tests.py`, `run_v149_unit_tests.py`, `run_v148_unit_tests.py`, `run_force_jump_ceiling_tests.py`, `run_bot_loadout_tests.py`, `run_bot_brain_model_tests.py`, `run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`).
- **Python harness, tactics & packaging suites**:
  - `native/tests/test_red_tactics_v2.py` (`1/1` PASS) + `tests/test_brain_v2.py` (`1,004/1,004` bit-exact C-vs-Python parity on `d718fdb4…`): **PASS**.
  - `tests/test_candidate_harness.py` (`ADJOIN_CANDIDATE_BUILD=/root/adjoin-mega-runs/v151-build`), `tests/test_release_packaging.py`, `tests/test_platform_releases.py`, and `tests/test_native_red_match.py`: **PASS**.
  - PR CI Python suite (`tests.test_bots` through `tests.test_shallow_wading`, 13 modules): **`169/169` PASS** (`3` skipped).
- **Node.js suites**: **`4/4` files (`35/35` tests) PASS** (`test_web_bot_client.js`, `test_panel_ui.js`, `test_spectator_ui.js`, `test_spectator_geometry_ui.js`).
- **Release manifest & checksums**: `python3 scripts/build_release.py --check` PASS (`999` managed files) and `sha256sum -c SHA256SUMS --quiet` **`1000/1000` (`100%`) PASS**.

## Honest Caveats & Future Follow-Ups

- **Pre-existing `c3` base-tower `sec 693/700` dwells & stock map physics ceilings**: Symmetric `c3` base-tower unrouted-drop edge-braking (`146/161` reachability and `0` drownings preserved; `c3` lift `still_10s` cut `9 → 1`), stock map physics ceilings (`m10` `item 48`, `m5` 4 antigrav weapons, `c3` NF `team=2` `73/161`), pre-existing upstream `tests/test_navigation_candidate.py` receipt mismatch, and stock-only `stock_navigation_replay` remain unchanged.
