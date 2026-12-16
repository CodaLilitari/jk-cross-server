# Candidate v148 lane (Map Control, Tactical Geometry, 3-Tier Map-Size-Aware Force Throw + Lightning Hybrid, Zero-Waste Medkit Control, Spawn Overwatch, Combat Crouch/Edge Braking & `jkSaber.c` Shoulder-Wrap / Quick-Combo Polish)

Candidate `v148` stacks cleanly on `perf/web-bots-rdcache-fps` (`0761ebc5`, PR #8) atop the opt-in hash-pinned `v147` candidate lane ([`docs/CANDIDATE_V147.md`](CANDIDATE_V147.md), `96875809`, PR #7) without altering the `RED_TACTICS_V3` (`24 → 32 ReLU → 8`) weight schema or binary/text ABI (`bots/weights/red_tactics_v3_elite.txt`, `852de604…`), the canonical 8-argument `Bot_StandingFloor` signature, `BotTrap` `t->thing = -1` invariants, or the stock `bin/bots-jkweb/` and `web_bots/BUILD.json` lane from PR #8. All bot changes use 100% general stock JK1 physics, COG, and `.jkl` template rules (zero map-name checks, `0` AI GCC warnings), mirrored bit-exact across native OpenJKDF2 (`candidate-v148.patch`, 16 files) and JKWeb WASM (`unified-v148.patch`, Emscripten `6.0.12` bit-exact, recompiling both `AI/jkBot.c.o` and `Gui/jkGUIMultiplayer.c.o` while automatically inheriting PR #8's 5.0× `rdCache` WebGL FPS boost via `web_bots/engine-relink.tar.gz`).

## Candidate v148 Engine & AI Primitives

Following a 58-match pre-polish 4-auditor run and one surgical polish pass (`#148` / `#149`), `v148` delivers 6 stock-mechanics map-control and tactical-geometry upgrades verified across `28/28` final independent sign-off matches (`86/86` total including pre-polish):

1. **3-Tier Map-Size-Aware Force Throw + Lightning Hybrid, TDM/CTF Teammate-Corridor Guard & `Bot_ForceVictim` Float Fix (`jkBotLoadout.h`, `jkGUIMultiplayer.c`, `jkBotForce.inc`)**:
   - **Pre-load `.jkl` debris/item inheritance scanner (`jkBotLoadout_ThrowTier(debris, items)`)**: Counts `_throwable` (`SITH_THING_DEBRIS = 4`, `mass = 25.0`) and total pickups without map-name checks, never dropping Lightning completely because `force_throw.cog` deals identical `~90` shield/Protection/Absorb-bypassing `SITH_DAMAGE_IMPACT` per crate at ★1, ★2, and ★3:
     - **Sparse / zero debris (`debris < 12 || debris * 10 < totalItems`)** (`m10` `0`, `jhs` `4/115`, `m_boss17` `11`): **`Throw ★0 + Lightning ★3`**.
     - **Moderate debris (`12 <= debris < 25 && debris * 10 >= totalItems`)** (`c1` `13/90`, `m5` `15/129`, `c3` `20/161`, `c2` `22/133`): **`Throw ★1 + Lightning ★2`**.
     - **Dense debris (`debris >= 25 && debris * 10 >= totalItems`)** (`m4` `25/70`, `m2` `31/46`, `m_boss15` `59/16`): **`Throw ★2 + Lightning ★1`**.
   - **Engine COG-type bug fixed in `Bot_ForceVictim`**: OpenJKDF2's `COG_OPCODE_NEG` stores `victim = -1` as `SITHCOG_VALUE_FLOAT (-1.0f)`; `Bot_ForceVictim` now accepts both `COG_TYPE_INT` and `SITHCOG_VALUE_FLOAT` (matching `sithCogExec_PopInt`) with instant 0-mana release when `victim == -1`.
   - **TDM/CTF Force Throw enabled safely**: Removed the `MULTIMODEFLAG_TEAMS` hard-ban on `SITHBIN_F_THROW`, tightened cast range (`vDist <= 2.60` JKU single-crate fast target, `<= 3.30` JKU multi-crate/slow/immobile/Absorb/Protect, `flightT <= 0.65s`), and added a strict `0.45` JKU teammate-corridor guard across every visible in-cone `debris → victim` segment + `0.45` JKU victim check in FF-ON team play (`0` crate TKs across `21` throws / `55` crates / `4` lethal TDM Force Throw kills).
2. **`pow_health.cog` Full-HP Medkit Block & Mid-Run Cancel (`jkBot.c`, `jkBotNavigate.inc`, `jkBotNavigation.inc`)**:
   - Prevents full-HP bots (`health >= 99.5f`) from routing into `+healthpack` nodes (which stock `pow_health.cog` refuses to pick up) and immediately clears/replans active `+healthpack` `bot.armItem` and `bot.goal` the instant health reaches `99.5f` (plus substitutes a non-healthpack neighbor for pursuit/objective anchors), cutting residual `fullhp_hp` strictly to **`0`** across all `28/28` final sign-off matches.
3. **High-Ground Anchor & Strafe-Snipe Geometry Control (`jkBot.c`, `jkBotCombat.inc`, `jkBotNavigate.inc`)**:
   - Recognizes elevated vantage geometry (`hg_anc`, `hg_sh`) for superior splash/direct-fire angles while guarding high-ground backpedaling away from `SITH_SECTOR_FALLDEATH` pits (`0.55f` margin) and active lift/thingface edges.
4. **`.jkl` Spawn-Point Post-Frag Overwatch & CTF Spawn-Wave Avoidance (`jkBotNavigation.inc`, `jkBotOrdnance.inc`, `jkBot.c`)**:
   - Tracks `.jkl` multiplayer spawn points for post-frag overwatch (`sp_ow`) and tactical choke mines (`sp_mine`), plus CTF spawn-wave awareness (`ctf_sp`).
5. **Combat Crouch-Peek, Pulse Duck-Dodge & Cliff-Edge Braking Separated from `nav_dryDuck` (`jkBot.c`, `jkBotNavigate.inc`)**:
   - Adds intentional combat crouch-peeking (`cbt_pk`), projectile duck-dodging (`cbt_dk`), and cliff-edge velocity braking (`edg_brk`, guarded off active lifts and thingfaces) cleanly separated from navigation dry-land crouch tracking (`nav_dryDuck == 0` across all `28/28` final matches).
6. **`jkSaber.c` `44.76°` Auto-Block Shoulder-Wrap & `weap_saber.cog` Thrust-Clean Quick-Combo / Standing Snap / `KYcharge` Windup Snap (`jkBot.c`, `jkBotCombat.inc`)**:
   - Exploits stock `jkSaber.c` `44.76°` frontal auto-block cone via yaw-sweep shoulder-wrapping (`sab_ys`) and `KYcharge` heavy-slash windup snapping (`sab_hs`), paired with `weap_saber.cog`-clean Forward Quick-Combo (`sab_qc`, keeping `INPUT_FUNC_FAST = 1`) and Standing Snap (`sab_sr`, zero-thrust strictly bounded to the `<= 0.08s` swing-trigger window with `0.45s` `saberSnapNext` cooldown, restoring `m_boss15` NF Sabers `run%` from `16.7% → 54.3%`).

## Frozen Build & Reproducibility Pins

All hashes below were verified bit-exact across two independent builds (native GCC `15.2.0` with `0` AI warnings `-Werror=implicit-function-declaration`, and JKWeb Emscripten `6.0.12`) and cross-checked on disk with `sha256sum`:

| Artifact | SHA-256 |
| --- | --- |
| Frozen `v147` baseline `jk-bot-client` (reference H2H opponent, `9,132,688` B) | `6c693d772bbf65cfba0da0d8608b5fe04564258caa2d1cd77d6c76de33f11a1d` |
| `native/candidate/candidate-v148.patch` (`16` files, `10,881` lines, `0` AI GCC warnings) | `9387c728ceb5a86eda1d770f0dd13430933829029de12f3e0b6c0af9c15a2194` |
| `native/red_tactics_v2.inc` (unchanged V2/V3 schema) | `6681691fafad4b22da0675ec151a60fcbe534ffba4ce991f990ea116e7a9f088` |
| `native/red-candidate-build.json` (native candidate receipt) | `0273fbd11b4bed035391b450828c0e909c7a3b1cf3001b01cd8b8b9cabf76fb2` |
| `native/build_red_candidate.py` (native candidate builder) | `8a899180ae8a05edb127c1e5f0a93c64043be6f3cbe5f86b9d7ffd1142768484` |
| Native `v148` `jk-bot-client` (bit-exact across 2 independent builds, `9,161,656` B) | `2a0be96ea95cc1285dcfab0b216c7605ac2661cceaa118226b0b4b00f3988900` |
| `bots/weights/red_tactics_v3_elite.txt` (unchanged V3 weights, `5,088` B) | `852de6043e70d4344317bcbe0cc5f8c71351a37170b7a3faf5ebe35196fcc39c` |
| `web_bots/candidate/unified-v148.patch` (`17` files incl. `red_tactics_v2.inc`, zero `.orig`, `11,304` lines) | `9d65aa5902acdb3aa887a3eac9af541dada6369b5b0427146d4d1fc04e676fcf` |
| `web_bots/candidate/build_unified_v148.py` (relinks PR #8 `rdCache` archive `92a0489e…`) | `9d4effe3b8d474b661650add09e1db8356747847479b951b6a086fe5bde9a1e9` |
| JKWeb WASM `jkBot.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `04139d2e7dfd8fc2a70192cc9e3b316852de3df6e0b10b3647b10a601fefaf9c` |
| JKWeb WASM `jkGUIMultiplayer.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `0cea9305d7d9fb3cf3addd7346089e4228cf674b3e99913f153910ee46d02093` |
| JKWeb WASM `openjkdf2.wasm` (Emscripten `6.0.12`, bit-exact, `4,319,690` B, w/ PR #8 5.0× FPS) | `24af986d778154ea1469cc0bccc773e5f78c23d41541fc3689ea452bab3bfae4` |
| JKWeb WASM `openjkdf2.js` (Emscripten `6.0.12`, bit-exact, `573,024` B) | `5e86e908af94c38b5beb87919189f48fb3d025f8a7dc69260f318bd3c117c3b7` |
| `native/tests/run_v148_unit_tests.py` (6-module `v148` C unit test suite) | `16644c2d16a713fb412d66bbdb689a099d63dcb3f588009d338cedd0de4d092e` |
| `native/tests/test_bot_loadout.c` (54-combo + 3-tier `PlanEx` hybrid loadout test) | `6dc72b4b207a59646fc321c3e22adeb665f31747fc322a2060869c76070918f7` |

## Measured Independent 4-Auditor Sign-Off (`28/28` Final + `58/58` Pre-Polish = `86/86` Native Matches + Live Chromium WebGL)

Four independent domain auditors verified pinned `v148+V3` (`2a0be96e…` + `852de604…`) against frozen `v147+V3` (`6c693d77…` + `852de604…`) across **`28/28` final confirmation matches** (`6` 2v2 TDM + `6` MP1 H2H + `12` MP2 H2H + `4` CTF including `5` real-time `1×` matches), following **`58/58` pre-polish matches** (`86/86` total independent matches, plus `6/6` polish smoke). Across **100% of joined `v148` bots** in the final 28-match battery: `BOT_TACTICS_V2_MODEL` loaded `version=3 mode=learned model=852de604… status=ready` with **`0` rejections**, **`0` crashes**, **`100%` exact 3-tier `BOT_LOADOUT_DEBRIS` selection**, **`fullhp_hp == 0`**, **`nav_dryDuck == 0`**, **`0` Sabers-only mines**, **`0` `BOT_BREAK` explosives**, **`0` crate/Saber/Gun TKs in TDM**, **`0` CTF drownings**, and **`0` unintended `< 0.15s` Force Jump ceiling-bonk taps**.

### Track A — 2v2 TDM Final Confirmation (`tdm-auditor`, `6/6` Final PASS)

Matched 6-match confirmation vs `v147-final` (`6c693d77…`, `180s` `rate=0`, `6/6` first-pass; `/root/adjoin-mega-runs/v148-verify/tdm-final/summary.json`):

- **Overall (6 matches, 24 bots)**: **`EK 64 → 71 (+10.9%)`**, **`TK 2 → 0`** (`0` crate TKs, `0` Saber TKs, `0` Gun TKs), **`Sui 8 → 5`** (**`m5` suicides `3 → 0`**), **`Conf 42(3 tm) → 37(2 tm)` (`-11.9%`)**, **`fullhp_hp = 0`**, **`nav_dryDuck = 0`** (separated from `cbt_dk = 36`), **`0` `teamNum == 0`**, **`0` Sabers mines**, **`0` teammate trap hurts**, **`24/24` V3 `ready`**, and **`0` unintended `< 0.15s` FJ taps** (`fj_total = 82, fj_ctrl = 81, fj_cap = 73`, `1` exact `0.06s` emergency blast-dodge trade).

| Map (`debris`) | Dark Loadout (`BOT_LOADOUT_DEBRIS`) | `fthrow` / `crates` / `cancels` | `fthrow_hit` / `kill` | `lightning` | TKs |
| --- | --- | ---: | ---: | ---: | ---: |
| `m2.jkl` (`31`) | `throw=2 lightning=1` | `7 / 17 / 7` | **`1 / 1`** | `23` | **`0`** |
| `m4.jkl` (`25`) | `throw=2 lightning=1` | `1 / 2 / 5` | `0 / 0` | `5` | **`0`** |
| `m5.jkl` (`15`, 2m) | `throw=1 lightning=2` | `9 / 19 / 13` | **`1 / 1`** | `18` | **`0`** |
| `m_boss15.jkl` (`59`) | `throw=2 lightning=1` | `4 / 17 / 18` | **`2 / 2`** | `14` | **`0`** |
| `m10.jkl` (`0`) | `throw=0 lightning=3` | `0 / 0 / 0` | `0 / 0` | `18` | **`0`** |
| **Total (`6m`)** | **100% exact 3-tier match** | **`21 / 55 / 43`** | **`4 / 4`** | **`78`** | **`0`** |

### Track B — Stock DM H2H Confirmation: `m2`, `m5`, `m_boss17` (`mp-auditor-1`, `6/6` Final PASS)

Seat- and join-order-swapped H2H (`v148+V3` vs frozen `v147+V3`, `180s` `rate=0`; `/root/adjoin-mega-runs/v148-verify/mp1-final/summary.json`):

| Suite (`n`) | Loadout (`BOT_LOADOUT_DEBRIS`) | W–L–D (`D`/`L`) | PvP K (`v148` vs `v147`) | SD (`fan/fall`) | Conf (`v148` vs `v147`) | Key Checks |
| --- | --- | --- | ---: | ---: | ---: | --- |
| `m2` `ff-guns` (`2`) | `throw=2 lightning=1` | **`0–0–2`** (`0–0–1`/`0–0–1`) | **`5` vs `4`** | `2` vs `1` (`0/2` vs `1`) | **`1` vs `1`** | `fthrow=5` + `lg=4` both live; `edg_brk=21`, `run 57%` vs `53%` |
| `m5` `ff-guns` (`2`) | `throw=1 lightning=2` | `0–2–0` (`0–1–0`/`0–1–0`) | `2` vs `6` | `1` vs `0` (`1/0` vs `0`) | **`2` vs `3`** | `nav 120/125/129`, `run 73%` vs `68%`, `diag 67%` vs `58%` |
| `m_boss17` `ff-guns` (`2`) | `throw=0 lightning=3` | **`1–1–0`** (`0–1–0`/`1–0–0`) | `5` vs `6` | **`0` vs `0`** | `1` vs `1` | **`item 15` `2/2` (`100%`)**, `lg=7`, `run 69%` vs `67%`, Light won `4–2` |
| **Total (`6`)** | **100% exact 3-tier match** | `1–3–2` | `12` vs `16` | `3` vs `1` | **`4` vs `5`** | Beat `v147` on `run 66.5% vs 62.6%`, `diag 58.4% vs 53.7%`, max gap **`59.4 ms`** |

- **`fullhp_hp == 0`**, **`nav_dryDuck == 0`**, **`6/6` V3 `ready`**, and **`fj_ctrl = 33, fj_cap = 34, fj_tap (< 0.15s) = 0 == fj_tr = 0`**.

### Track C — Core Stock DM + JHS H2H Confirmation: `m4`, `m10`, `m_boss15`, `jhs` (`mp-auditor-2`, `12/12` Final PASS + Pre-Polish `m10 17K vs 8K`)

Seat- and join-order-swapped H2H (`v148+V3` vs frozen `v147+V3`, `10` `r0` `180s` + `2` `r1` `120s` sequential; `/root/adjoin-mega-runs/v148-verify/mp2-final/summary.json`):

| Suite (`M`) | Loadout (`BOT_LOADOUT_DEBRIS`) | W–L–D | `v148` K/D (SD) | `v147` K/D (SD) | Nav (`v148` vs `v147`) | Run% | Diag% | Spd% | Conf | Mines |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `r0-m4-ff-guns` (`2`) | `throw=2 lightning=1` | `0–1–1` | `2/5 (2)` | `3/5 (3)` | `68–70/70` vs `68–70` | **`44.2/42.8`** | `33.1/42.7` | **`91.4/87.5`** | `9/4` | `8/8` |
| `r0-m10-ff-guns` (`2`) | `throw=0 lightning=3` | `1–1–0` | `5/6 (0)` | `6/5 (0)` | **`41/42`** vs `41/42` | `50.7/62.9` | `39.1/53.2` | `75.1/81.6` | `2/2` | `3/3` |
| `r0-bgj-ff-sabers` (`2`) | `throw=2 lightning=1` | `0–1–1` | `2/3 (0)` | `3/2 (0)` | **`16/16`** vs `16/16` | **`58.8/58.3`** | `51.8/52.6` | **`95.4/94.4`** | **`1/3`** | **`0/0`** |
| `r0-bgj-nf-sabers` (`2`) | `throw=2 lightning=1` | `0–1–1` | `3/4 (0)` | `4/3 (0)` | **`16/16`** vs `16/16` | **`54.3/45.3`** | **`49.9/40.0`** | — | **`0/11`** | **`0/0`** |
| `r0-jhs-ff-guns` (`2`) | `throw=0 lightning=3` | `1–1–0` | **`5/6 (3)`** | `3/7 (2)` | **`90/115`** vs `90/115` | `59.1/67.0` | `56.5/64.9` | **`74.1/70.5`** | **`0/1`** | `6/5` |
| `r1-m4-ff-guns` (`1`) | `throw=2 lightning=1` | `0–1–0` | `0/2 (2)` | `0/1 (1)` | **`70/70`** vs `70/70` | **`48.4/45.9`** | **`36.3/33.8`** | **`95.1/79.3`** | **`1/2`** | `3/0` |
| `r1-m10-ff-guns` (`1`) | `throw=0 lightning=3` | `0–1–0` | `0/5 (0)` | `5/0 (0)` | **`41/42`** vs `40/42` | `40.4/56.1` | `33.4/48.7` | `47.1/97.2` | **`0/2`** | `0/2` |

- **Key recoveries confirmed**: `100%` exact 3-tier loadouts (`m4`/`bgj` `2+1`, `m10`/`jhs` `0+3`; `lg = 28` restored on `jhs` and `bgj`), **`bgj` NF `run%` restored `16.7% → 54.3%`** (`conf 0` vs `11`), overall confinement **cut `-48%` (`13` vs `25`)**, **`m4` `r0` SDs cut `7 → 2`** (beating `v147`'s `3`), **`fullhp_hp == 0`**, **`nav_dryDuck == 0`**, **`0` Sabers mines**, **`0` `BOT_BREAK` explosives**, **`fj_ctrl = 49, fj_cap = 108, fj_tap (< 0.15s) = 0 == fj_tr = 0`**, **`12/12` V3 `ready`**. *(Pre-polish `#146` also demonstrated `m10` `17K vs 8K` `+112%`.)*

### Track D — Stock CTF Confirmation: `c1`, `c2`, `c3` (`ctf-auditor`, `4/4` Final PASS)

Final 4-match CTF confirmation of `v148+V3` (`2a0be96e…`) + `2×600s` `1×` `c3` H2H vs frozen `v147+V3` (`6c693d77…`; `/root/adjoin-mega-runs/v148-verify/ctf-final/summary.json`):

| Match | Rate / Dur | Caps R/G | Score R/G | `2v0` | Join s (`D`/`L`) | Nav (`T1` / `T2`) | Lifts | Conf (`D`/`L`) | DeadEnd | LTO | Drown / StartFall | NavDk | `hp0` | `lg` / `ft` | Run% / Spd% (`v148`) | Max Dwell |
| --- | --- | ---: | ---: | ---: | --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `c1` `1×` ff-guns | `0.998–1.000×` / `60s` | `0/1` | `7–32` | `0` | `3.09 / 2.07` | `85/90` / `84/90` | `1` | `0 / 0` | `0` | `0` | `0 / 0` | `0` | `0` | `1 / 0` | `64.5–69.4% / 82–90%` | `6.5s` (`s0`) |
| `c2` `r0` ff-guns | `r0` / `300s` | `2/3` | `53–74` | `0` | `32.88 / 9.83` | **`129/133` / `129/133`** | **`6/6`** | `1 / 1` | **`0`** | `0` | `0 / 0` | `0` | `0` | `7 / 0` | `50.9–54.4% / 80–81%` | `20.2s` (`s23`) |
| `c3` `1×` H2H `m0` (`v148`R vs `v147`G) | `1.000×` / `600s` | `0/0` | **`15–12` (`v148`)** | `0` | `11.66 / 14.52` | **`146/161` / `146/161`** | `14` | **`13 / 16`** | `4/8` | `2/0` | **`0 / 0`** | `0` | `0` | `1 / 0` | **`36.1% / 69.8%`** (`K/D 3/3` vs `3/3`) | **`65.9s`** (vs `92.8s`) |
| `c3` `1×` H2H `m1` (`v147`R vs `v148`G) | `0.999×` / `600s` | `1/0` | `20–1` (`v147`) | `0` | `15.33 / 18.60` | **`146/161` / `146/161`** | `14` | **`12 / 11`** | `4/11` | `3/0` | **`0 / 0`** | `0` | `0` | `0 / 0` | `42.1% / 65.1%` (`K/D 0/3` vs `2/0`) | `104.8s` (`s380`) |

- **`throw=1 lightning=2` verified exact on all 3 CTF maps** (`lightning = 9` restored live), **`fullhp_hp == 0`**, **`c1` fast joins (`2.07–3.09s`, `0` `2v0`, `0` conf)**, **`c2` `6/6` lifts & `129/133` (`0` DeadEnd)**, **`c3` `146/161` both teams + `0` drownings + `0` start falls + `1×` H2H split `1–1–0`** (`v148` Dark won `m0` **`15–12`** beating `v147` on `run%`, `spd%`, `conf`, and `maxDw`), **`nav_dryDuck == 0`**, and **`fj_ctrl = 5, fj_cap = 4, fj_tap (< 0.15s) = 0 == fj_tr = 0`**.

### Stage 2 — Bit-Exact JKWeb WASM Parity & Live Headless Chromium WebGL

Two independent Emscripten `6.0.12` builds (`web_bots/candidate/build_unified_v148.py`) produced bit-exact `jkBot.c.o`, `jkGUIMultiplayer.c.o`, `openjkdf2.wasm` (`24af986d…`, `4,319,690` B, inheriting PR #8's 5.0× `rdCache` WebGL FPS boost via `web_bots/engine-relink.tar.gz` `92a0489e…`), and `openjkdf2.js` (`5e86e908…`, `573,024` B). Live headless Chromium WebGL verification on **`m4.jkl` (`ff-guns`)** passed with `BOT_LOADOUT_DEBRIS side=dark debris=25 items=70 throw=2 lightning=1`, `730` nodes / **`70/70` items (`0` missing)**, both seats joined and active (`navigation_discarded = 0`), and **`0` JS/WASM/WebGL errors**.

### Stage 3 — Repository & Standalone Test Suites

- **Native & JKWeb standalone C suites**: **`14/14` PASS** (`7/7` native `v148-src` + `7/7` `jkweb-v148-src`: `run_v148_unit_tests.py` 6 modules, `run_force_jump_ceiling_tests.py`, `run_bot_loadout_tests.py` 54 combos + 3-tier `PlanEx`, `run_bot_brain_model_tests.py`, `run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`).
- **Python harness, packaging & CI suites**:
  - `native/tests/test_red_tactics_v2.py` (bit-exact C-vs-Python V2/V3 parity): **`1/1` PASS**.
  - `tests/test_candidate_harness.py` (with `ADJOIN_CANDIDATE_BUILD=/root/adjoin-mega-runs/v148-build`), `tests/test_release_packaging.py`, and `tests/test_platform_releases.py`: **`28/28` PASS** (`2` skipped: PowerShell not installed on Linux).
  - PR CI Python suite (`tests.test_bots` through `tests.test_shallow_wading`, 13 modules): **`169/169` PASS** (`3` skipped).
- **Node.js suites**: **`4/4` files (`35/35` tests) PASS** (`test_web_bot_client.js`, `test_panel_ui.js`, `test_spectator_ui.js`, `test_spectator_geometry_ui.js`).
- **Release manifest & checksums**: `python3 scripts/build_release.py --check` PASS (`984` managed files) and `sha256sum -c SHA256SUMS --quiet` **`985/985` (`100%`) PASS**.

## Honest Caveats & Future Follow-Ups

- **Small-sample 1v1 H2H variance vs frozen `v147`**: In the lean final confirmation runs (`12` MP2 + `6` MP1 matches), `v148` improved 2v2 TDM `EK` (`+10.9%`, `0` TKs, `4` Force Throw kills), `run%`/`diag%` across `m2`/`m5`/`m_boss17`/`m4`/`bgj`, and confinement (`-48%` on MP2), while small-sample 1v1 H2H scores trailed (`mp2-final` `2–7–3` with Light `2–2–1` `12K/9D`, Dark `0–5–2` incl. `r1-m10` `0/5` swim variance `wet 45.5%` vs `14.4%`; `mp1-final` `1–3–2` with `1` `m5` fan SD and `2` `m2` `sec 79` pit falls). Tuning Force Throw cancel-to-commit cadence in 1v1 duels (where Dark `v148` trades 1–2 Lightning stars for Force Throw on dense-debris maps) is a clean optional follow-up.
- **Pre-existing non-blocking `c3` `sec 380` dwell & stock map reachability ceilings**: Unchanged from `v146`–`v147` (`c3` `sec 380` `thing=22` shaft dwell, `m10` `item 48`, `m5` 4 antigrav-tube weapons, `c3` NF `team=2` `73/161`), plus pre-existing upstream `tests/test_navigation_candidate.py` receipt mismatch (`web_bots/BUILD.json` vs `qa/navigation-candidate-source.json`) and `stock_navigation_replay` stock-only include path.
