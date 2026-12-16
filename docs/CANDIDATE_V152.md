# Candidate v152 lane (Splash-Only Dodge & Pure-Query `fj_cap`, Physical Jump-Clearance & Permanent 2-Fail Strike, Wall-Safe `BOT_RUNJUMP` & Lateral-Clearance Strafe, Wall-Slide `Bot_FullForceJump` + Walkable 3DO Crate-Top Nodes, and Light-Side Anti-Grip / Saber-Fight `Blinding`)

Candidate `v152` branches directly off `origin/main` (`548e1567`, Candidate `v151`, [`docs/CANDIDATE_V151.md`](CANDIDATE_V151.md)) without altering the `RED_TACTICS_V3` (`24 → 32 ReLU → 8`) schema/ABI (`native/red_tactics_v2.inc`, `6681691f…`) or `v151`-retrained weights (`bots/weights/red_tactics_v3_elite.txt`, `d718fdb4…`), the canonical 8-argument `Bot_StandingFloor` signature, `BotTrap` `t->thing = -1` invariants, or the stock `bin/bots-jkweb/`, `web_bots/BUILD.json`, and `web_bots/engine-relink.tar.gz` lane. All 5 fixes use 100% general stock JK1 physics, COG, and 3DO collision rules (zero map-name checks, zero hardcoded coordinates, `0` AI GCC warnings), mirrored bit-exact across native OpenJKDF2 (`candidate-v152.patch`, 21 files) and JKWeb WASM (`unified-v152.patch`, Emscripten `6.0.12` bit-exact, recompiling both `AI/jkBot.c.o` and `Gui/jkGUIMultiplayer.c.o`).

## Candidate v152 Engine & AI Primitives

1. **Splash-Only Dodge + Pure-Query Honest `fj_cap` (`jkBotBehavior.inc`, `jkBot.c`, `jkBotForce.inc`)**:
   - Replaced raw `pExplosionTemplate != NULL` with `Bot_IsSplashWeaponThing(projectile)`, eliminating bogus `hold = 0.20` combat hops against non-splash projectiles whose impact templates exist solely for hit-sparks (Bryar `+laserhit`, Force Lightning `+lightninghit`).
   - Removed `bot.tele.fjCeilCapped++` side effects from query helpers `Bot_SafeMaxForceJumpHold` and `Bot_PlanSafeForceJump` (incrementing `fj_cap` strictly at actual Force Jump execution/downgrade/clamp sites, plus a `0.5s` cooldown on refused splash-dodge hops), slashing `BOT_DODGE` `-43.5%` to `-100%` and `fj_cap` **`-85.7%` to `-100%`** (`98 → 1` across MP2's 14 matches).
2. **Physical Jump-Clearance Guard + Permanent 2-Fail Un-Upgradeable Strike (`jkBotNavigation.inc`, `jkBotNavigate.inc`)**:
   - Enforced exact player-sphere (`moveSize`) launch and mid-span clearance inside `Bot_Jumpable` (accounting for stock `0.045u` foot-tuck on `dz > 0.21u` steps so low-ceiling alcoves are rejected without severing `m_boss15` Sector `12→24` or `m4` Sector `125` `crate4_5`).
   - Expanded `failedJumps[24]` with a `perm` flag and permanently struck un-upgradeable (`canUpgrade == 0`) regular jump edges after `2` misses in `Bot_JumpLanded`, eliminating `90s` ceiling-bonk retry loops (`0` edges exceeded `2` misses across all `31/31` auditor matches while preserving `100%` item reachability).
3. **Wall-Safe `BOT_RUNJUMP` Runway + Lateral-Clearance Strafe + Map-Persistent `regJumpFails` (`jkBotRunJump.inc`, `jkBotNavigation.inc`)**:
   - Enforced `self->moveSize` wall standoff inside `RunJump_Runway`, replaced arbitrary `(from & 1)` node-ID parity with lateral wall/ledge clearance probing for `±45°` diagonal boost, made `nav.regJumpFails[32]` map-persistent (cleared only on `ok = 1`), kept a `1.5s` upgrade retry when `Bot_PlanUpgradedRunForceJump` succeeds, and retired (`600s`) only if an upgraded Force Jump fails (`m10` `BOT_RUNJUMP` climbed to **`18 / 20` (`90.0%`) overall and `16 / 18` (`88.9%`) Concussion alcove climbs** in MP2, `7 / 8` (`87.5%`) in TDM, and `1 / 1` (`100%`) on `c3`).
4. **Wall-Slide-Aware `Bot_FullForceJump` + Sloped Landings + Walkable 3DO Crate-Top Nodes (`jkBotWaterExit.inc`, `jkBotNavigation.inc`)**:
   - Added `Bot_WaterClearNorm` so `vz > 2.64f` ceiling-slam rejection applies strictly to downward ceiling normals (`hitNorm.z < -0.5f`) while vertical wall grazes (`hitNorm.z >= -0.5f`) preserve `vz` via stock wall slide, relaxed sloped landing tolerance (`0.24f`) verified by `Bot_WalkableSpan(&foothold, b)`, and added `Bot_AddFixtureNodes()` seeding walkable top nodes (`span >= 0.18u`) on static standable `SITH_COLLIDE_FACE` 3DOs (**`+18..+20` reachable nodes on `bgj`, `+18..+36` on `m4`, `+11..+12` on `jhs`, `+5` on `m10`, `+3` on `c2`**; planned `BOT_ROUTE_FORCEJUMP` casts `+30%` to `+81%`; `fj_tap (< 0.15s) = 0 == fj_tr = 0` across TDM/MP2/CTF).
5. **Light-Side Anti-Grip `Blinding` + Saber-Fight Offensive `Blinding` (`jkBotForce.inc`)**:
   - Exempted gripped `SITHBIN_F_BLINDING` from `ABSORB_RESERVE` inside `Bot_ForceReady`, firing immediately at `FORCEMANA >= 100` with zero `health > 80` lockout whenever `bot.now < bot.grippedUntil`, and lowered offensive `Blinding` reserve from `340` (`health > 80`) to `160` (no `health > 80` lockout) when `!Bot_AbsorbDown` and `!Bot_PullWeapon(target)`.
   - Surged Light `Blinding` casts **`+193%` to `+517%`**, slashed TDM Light `BOT_GRIPPED` **`78 → 27` (`-65.4%`; `bgj` `22 → 5` `-77.3%`)**, and flipped Light-Side PvP K/D from **`15 / 29` (`0.52`) → `25 / 12` (`2.08`)** in TDM and **`15 / 20` → `16 / 12` (`4–2–1`)** in MP2 (plus `c2` CTF `67–32` `3–1` caps win).

## Frozen Build & Reproducibility Pins

All hashes below were verified bit-exact across two independent builds (native GCC `15.2.0` with `0` AI warnings `-Werror=implicit-function-declaration`, and JKWeb Emscripten `6.0.12`) and cross-checked on disk with `sha256sum`:

| Artifact | SHA-256 |
| --- | --- |
| Frozen `v151` baseline `jk-bot-client` (reference H2H opponent, `9,215,872` B) | `475e7ea5b688e735ca221873e9f7c898faa3d465f267ad665b8c065466d30edc` |
| `native/candidate/candidate-v152.patch` (`21` files, `14,118` lines, `0` AI GCC warnings) | `59ce42153231169b27f5a32060614f46bbc00d42f49afa67b5c28246ce5a57ce` |
| `native/red_tactics_v2.inc` (unchanged V2/V3 schema) | `6681691fafad4b22da0675ec151a60fcbe534ffba4ce991f990ea116e7a9f088` |
| `native/red-candidate-build.json` (native candidate receipt) | `3845482f8c763489e31e52c14a8becd06aa068518c65dec21a916f370dd82071` |
| `native/build_red_candidate.py` (native candidate builder) | `7ade591e91cbc36e37482550ba26722d619642f1ae31330af4705e9418e4d8b3` |
| Native `v152` `jk-bot-client` (bit-exact across 2 independent builds, `9,215,944` B) | `a54443e46f8f9197b55e4fa3fc3df65d19bb8f634f71029d70db5c231f6235d1` |
| `bots/weights/red_tactics_v3_elite.txt` (unchanged `v151` V3 weights, `5,078` B) | `d718fdb4147e6bf30da0e5b70a12560f4865d6f338062da1802e70fba218d4f8` |
| `bots/weights/red_tactics_v3_elite.meta.json` | `d167292e395ba614280787ef8aa4371c9ce9b93c73e466c36bd5d3b9dc7f03af` |
| `web_bots/candidate/unified-v152.patch` (`17` files incl. `red_tactics_v2.inc`, zero `.orig`, `13,580` lines) | `00531cb1522cc52a64bcfd768c50673b2bb2e0b8c5fcd3e8b67e2f4a7e3aa775` |
| `web_bots/candidate/build_unified_v152.py` (relinks PR #8 `rdCache` archive `92a0489e…`) | `e766fae9f1461cfe10a90ebd7c64f1b5d9bd184c79859b6fe449ee5bf4607d42` |
| JKWeb WASM `jkBot.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `8f2cad6b72d478bed9795f2b5024ef07e1c5df5f068522ddc805a71f638b0e69` |
| JKWeb WASM `jkGUIMultiplayer.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `6893c5c09b84fd58677c61a7f4d56046a5d79815faf2314a44dc44ae737a18a4` |
| JKWeb WASM `openjkdf2.wasm` (Emscripten `6.0.12`, bit-exact, `4,364,984` B) | `828eda48698a9ba3db6d468e64414104662f199fb69a97679b609aa96e3d22b1` |
| JKWeb WASM `openjkdf2.js` (Emscripten `6.0.12`, bit-exact, `573,024` B) | `a3f465c7567d15a4629ce00079642b5b27debc1b542e1a78b1bee08595465748` |
| `native/tests/run_v152_unit_tests.py` (5-fix standalone `v152` C unit suite) | `849880f4a85fb85e84103f63a69eb36386b6aa0382913a4122ac18840fd6ad3d` |

## Independent 4-Auditor Sign-Off (`31/31` Verified Matches vs Frozen `v151+V3`)

Four independent domain auditors verified `v152+V3` (`a54443e4…` + `d718fdb4…`) against frozen `v151+V3` (`475e7ea5…` + `d718fdb4…`) across **`31/31` matches** (`6` 2v2 TDM + `8` MP1 H2H + `14` MP2 H2H + `3` CTF): **`v152` won TDM `5–1–0` (`+41.2%` PvP kills), CTF `2–1–0` (`4–1` caps, `96–44` pts `+118%`), and MP2 `8–5–1` net (`+26 vs +16` `+62.5%`, `32K/31D` vs `25K/41D`)**, with **`0 / 166` (`0.0%`) loaded-heavy saber guards**, **`0` TDM TKs**, **`0` riding lift timeouts**, **`0` premature lift step-offs**, **`0` CTF drownings**, **`0` self-mine suicides**, **`fullhp_hp == 0`**, **`nav_dryDuck == 0`**, **`0` unintended `< 0.15s` Force Jump ceiling taps**, and **`100%` V3 `ready`**.

### Track A — 2v2 Team H2H Sign-Off (`tdm-auditor`, `6/6` First-Pass PASS — `v152` Team WON `5–1–0`, `+44 vs +26`, PvP K `48 vs 34` `+41.2%`)

Side-balanced `2× v152` vs `2× v151` Team H2H (`180s` `rate=0`; `/root/adjoin-mega-runs/v152-audit/tdm-auditor/summary.json`):

| Match (`2v2` H2H, `180s`, `r0`) | `v152` Side | Result | Score (`152:151`) | PvP K (`152:151`) | TK (`152:151`) | SD (`152:151`) | `run%` (`152/151`) | `dodges` / `fj_cap` | `rj` (`152` vs `151`) | Light `bl` / `grip` | Reachable Nodes (`152` vs `151`) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| `m2` `ff-guns 0x100` | Red | **`W`** | **`6 : 4`** | **`8 : 4`** | **`0 : 1`** | `2 : 1` | **`76.1% / 70.3%`** | **`0v8` / `0v8`** | `0/0(f=0)` vs `0/0(f=4)` | **`5v0` / `0v5`** | `531/605 (35/46)` vs `530/606` |
| `m4` `ff-guns 0x100` | Gold | **`W`** | **`8 : 0`** | **`9 : 4`** | **`0 : 0`** | **`1 : 4`** | **`62.7% / 60.2%`** | **`0v5` / `2v1`** | `0/0` vs `0/0` | **`5v0` / `3v26`** | **`618/743 (70/70)`** vs `582/727` (**`+36`**) |
| `m10` `ff-guns 0x100` | Red | **`W`** | **`10 : 7`** | **`10 : 8`** | **`0 : 0`** | **`0 : 1`** | `84.0% / 85.9%` | **`6v19` / `0v4`** | **`7/8(f=1)`** vs `4/4(f=2)` | **`3v0` / `2v11`** | **`506/572 (41/42)`** vs `501/571` (**`+5`**) |
| `m5` `ff-guns 0x100` | Gold | **`W`** | **`6 : 2`** | **`6 : 4`** | **`0 : 0`** | **`0 : 2`** | **`73.1% / 69.2%`** | **`0v0` / `0v5`** | `0/0(f=1)` vs `0/1(f=1)` | **`15v3` / `10v8`** | `1000/1355 (120/129)` vs `1002/1357` |
| `m_boss17` `ff-guns 0x100` | Red | **`W`** | **`8 : 6`** | **`8 : 6`** | **`0 : 0`** | **`0 : 0`** | **`84.3% / 83.5%`** | **`0v7` / `2v10`** | `1/7(f=10)` vs `1/7(f=13)` | `9v11` / `7v6` | `318/419 (12/13)` vs `319/419` |
| `bgj` (`m_boss15`) `ff-sabers` | Gold | `L` | `6 : 7` | `7 : 8` | **`0 : 0`** | `1 : 1` | `67.6% / 76.6%` | **`0v0` / `0v0`** | `0/0` vs `0/0` | **`7v1` / `5v22`** | **`344/367 (16/16)`** vs `326/349` (**`+18`**) |
| **Aggregate (`6m`, `12v12`)** | `3R/3G` | **`5–1–0`** | **`+44 : +26`** | **`48 : 34`** | **`0 : 1`** | **`4 : 9`** | **`74.8% / 74.3%`** | **`6v39` / `4v28`** | **`8/15(f=12)`** vs `5/12(f=20)` | **`44v15` / `27v78`** | **`still_10s 0v0`, Light K/D `25/12` (`2.08`)** |

### Track B — Stock DM H2H Sign-Off: `m2`, `m5`, `m_boss17` (`mp-auditor-1`, `8/8` First-Pass PASS — Light `2–1–1`, `14K/10D`)

Seat- and join-order-swapped H2H (`180s` `rate=0`; `/root/adjoin-mega-runs/v152-audit/mp-auditor-1/summary.json`):

| Suite (`n`) | W–L–D (`D`/`L`) | PvP K (`v152` vs `v151`) | SD (`fan/fall`) | `dodges` | `fj_cap` | `jMiss` | `blinds` (`152` vs `151`) | `run%` / `spd%` | Key Checks |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `m2` `ff-guns` (`4`) | `2–2–0` (`1–1`/`1–1`) | `8` vs `8` | `5` vs `5` (`0/`**`3v5`**) | **`3v13`** | **`0v5`** | **`1v8`** | **`12v2`** | **`67/66%`** / **`93/89%`** | **`ridePress=3v0` (`liftTO=0`)**, Light won `4–1` |
| `m5` `ff-guns` (`2`) | `0–1–1` (`0–1`/`0–0–1`) | `2` vs `5` | **`0` vs `1`** | **`0v1`** | **`0v0`** | **`4v6`** | **`7v3`** | `66/74%` / `96/97%` | **`0` fan SDs**, `nav 120/125/129` |
| `m_boss17` `ff-guns` (`2`) | `1–1–0` (`0–1`/`1–0`) | **`8` vs `7`** | **`0` vs `0`** | **`1v3`** | **`0v6`** | **`1v4`** | **`12v5`** | **`86/84%`** / `93/97%` | **`item 15` `2/2` (`100%`)**, Light won **`6–2`** |
| **Total (`8`)** | `3–4–1` (`L 2–1–1`) | `18` vs `20` | **`5` vs `6`** | **`4v17` (`-76.5%`)** | **`0v11` (`-100%`)** | **`6v18` (`-66.7%`)** | **`31v10` (`3.1×`)** | `71.4/72.3%` / **`93.8/93.1%`** | **`runway-blocked -54.5%`**, `fails=2` upgrades `1→4` |

### Track C — Core Stock DM + JHS H2H Sign-Off: `m4`, `m10`, `m_boss15`, `jhs` (`mp-auditor-2`, `14/14` PASS — `v152` WON `7–6–1` / Net `8–5–1`, `+26 vs +16`)

Seat- and join-order-swapped H2H (`180s` `rate=0`; `/root/adjoin-mega-runs/v152-audit/mp-auditor-2/summary.json`):

| Suite (`180s`, `r0`) | `M` | `v152` W–L–D (Net) | `v152` K/D (SD) | `v151` K/D (SD) | Reachable Nodes (`152` vs `151`) | Items (`152`/`151`) | `dodges` | `fj_cap` | `jMiss` | `blinds` | `gripped` |
| --- | ---: | --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `m10` `ff-guns` | `4` | **`3–1–0` (`3–1–0`)** | **`13/10 (1)`** | `9/13 (0)` | `505–506/571–572` vs `500–507/570–573` | **`41/42` / `41/42`** | **`13v20`** | **`1v57`** | **`6v9`** | **`5v0`** | **`8v11`** |
| `m10` `nf-sabers` | `2` | `0–1–1` (`0–1–1`) | `3/4 (0)` | `4/3 (0)` | `506–507/572–573` vs `506–507/572–573` | **`41/42` / `41/42`** | `0v0` | `0v0` | `2v0` | `0v0` | `0v0` |
| `m4` Bespin `ff-guns` | `4` | `2–2–0` (**`3–1–0`**) | **`5/7 (2)`** | `5/12 (7)` | **`607–609/740–744`** vs `582–591/727–729` | **`70/70` / `70/70`** | **`0v1`** | **`0v30`** | **`0v1`** | **`17v2`** | `16v9` |
| `bgj` (`m_boss15`) `ff-guns` | `2` | `1–1–0` (`0–2–0`) | **`3/5 (3)`** | `2/3 (0)` | **`345/368`** vs `325–326/348–349` (**`+19..+20`**) | **`16/16` / `16/16`** | **`0v2`** | **`0v11`** | `1v0` | **`15v4`** | **`5v8`** |
| `jhs` `nf-guns` | `2` | `1–1–0` (**`2–0–0`**) | **`8/5 (0)`** | `5/10 (2)` | **`1106–1107/1352–1353`** vs `1095/1333` (**`+11..+12`**) | **`90/115` / `90/115`** | `0v0` | `0v0` | `0v0` | `0v0` | `0v0` |
| **Overall (`14m`)** | `14` | **`7–6–1` (`8–5–1`)** | **`32/31 (6)`** | `25/41 (9)` | **`0` `trunc` across `28/28` runs** | **`100%` baseline+** | **`13v23`** | **`1v98` (`-99%`)** | **`9v10`** | **`37v6` (`6.17×`)** | `29v28` |

- **`m10` `BOT_RUNJUMP` `18 / 20` (`90.0%`) overall & `16 / 18` (`88.9%`) Concussion alcove high-climbs (`+60%` more alcove landings)**, **`m4 sec 87` falldeaths cut `-71.4%` (`7 → 2`)**, **Light K/D flipped `15/20` → `16/12` (`4–2–1`)**, and **`fj_tap (< 0.15s) = 0 == fj_tr = 0`**.

### Track D — Stock CTF H2H Sign-Off: `c1`, `c2`, `c3` (`ctf-auditor`, `3/3` First-Pass PASS — `v152` WON `2–1–0`, `4–1` Caps, `96–44` Pts `+118%`)

Direct CTF H2H (`v152+V3` vs frozen `v151+V3`; `/root/adjoin-mega-runs/v152-audit/ctf-auditor/summary.json`):

| Match | Score (`152` vs `151`) | Caps (`152` vs `151`) | Reachable Nodes & Items (`152` vs `151`) | `run%` (`152` vs `151`) | `spd%` (`152` vs `151`) | `dodges` / `fj_cap` | `rj` (`f`) | Light `bl`/`grip` | `conf` / `still_10s` |
| --- | ---: | ---: | --- | ---: | ---: | --- | --- | --- | --- |
| `c1` `1×` `60s` (`152R` vs `151G`) | **`24 – 4` (W)** | **`1 – 0`** | `710/1167` (**`85/90`**) vs `710/1168` | **`80.1%`** vs `77.8%` | **`97.9%`** vs `95.1%` | **`0v0` / `0v2`** | `0/0 (0)` | `151G`: `0 / 1` | **`0v0` / `0v0`** |
| `c2` `r0` `300s` (`151R` vs `152G`) | **`67 – 32` (W)** | **`3 – 1`** | **`1320/1766` (`+3`, `129/133`)** vs `1317/1763` | **`76.4%`** vs `68.3%` | **`92.7%`** vs `75.7%` | **`0v2` / `0v0`** | `0/0 (0)` | **`152G`: `9 / 8`!** | **`1v5` / `1v2`** |
| `c3` `r0` `600s` (`152R` vs `151G`) | `5 – 8` (`L`) | `0 – 0` | **`1981/2742` (`146/161`)** vs `1980/2742` | **`66.6%` vs `42.3%` (`+24.3`)** | **`73.3%`** vs `66.9%` | **`0v0` / `0v0`** | **`1/1 (0)`** | `151G`: `0 / 6` | **`9v23` / `6v9`** |
| **Aggregate (`3m`)** | **`96 – 44` (`2–1–0`)** | **`4 – 1` (`4×`)** | **`100%` items + `+3` `c2` crate nodes** | **`74.4%` vs `62.8%` (`+11.6`)** | **`88.0%` vs `79.2%` (`+8.8`)** | **`0v2` / `0v2`** | **`1/1 (0)`** | **`9/8` vs `0/7`** | **`10v28` (`-64%`) / `7v11`** |

- **`0` actual `c3` drownings / `0` `BOT_WATER` exit failures**, **`21/21` CTF lifts bound (`lift_to_riding == 0`, `prem_stepoff == 0`)**, **`65 / 78` (`83.3%`) item-pull catches (`+86%` over `v151`)**, and **`fj_tap (< 0.15s) = 0 == fj_tr = 0`**.

## Stage 3 — Repository & Standalone Test Suites

- **Native & JKWeb standalone C suites**: **`22/22` PASS** (`11/11` native `v152-src` + `11/11` `jkweb-v152-src`: `run_v152_unit_tests.py` 5 fixes, `run_v151_unit_tests.py`, `run_v150_unit_tests.py`, `run_v149_unit_tests.py`, `run_v148_unit_tests.py`, `run_force_jump_ceiling_tests.py`, `run_bot_loadout_tests.py`, `run_bot_brain_model_tests.py`, `run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`).
- **Python harness, tactics & packaging suites**:
  - `native/tests/test_red_tactics_v2.py` (`1/1` PASS) + `tests/test_brain_v2.py` (`1,004/1,004` bit-exact C-vs-Python parity on `d718fdb4…`): **PASS**.
  - `tests/test_candidate_harness.py` (`ADJOIN_CANDIDATE_BUILD=/root/adjoin-mega-runs/v152-build`), `tests/test_release_packaging.py`, and `tests/test_platform_releases.py`: **`28/28` PASS** (`2` skipped: PowerShell not installed on Linux).
  - PR CI Python suite (`tests.test_bots` through `tests.test_shallow_wading`, 13 modules): **`169/169` PASS** (`3` skipped).
- **Node.js suites**: **`4/4` files (`35/35` tests) PASS** (`test_web_bot_client.js`, `test_panel_ui.js`, `test_spectator_ui.js`, `test_spectator_geometry_ui.js`).
- **Release manifest & checksums**: `python3 scripts/build_release.py --check` PASS (`1004` managed files) and `sha256sum -c SHA256SUMS --quiet` **`1005/1005` (`100%`) PASS**.

## Honest Caveats & Future Follow-Ups

- **Stock map physics ceilings & pre-existing notes**: Symmetric `c3` base-tower `sec 693/700` dwells (`conf` cut `23 → 9` on `c3`), stock map physics ceilings (`m10` `item 48`, `m5` 4 antigrav weapons, `c3` NF `team=2` `73/161`), pre-existing upstream `tests/test_navigation_candidate.py` receipt mismatch, and stock-only `stock_navigation_replay` remain unchanged.
