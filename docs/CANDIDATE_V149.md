# Candidate v149 lane (Always-Run Walkways, Steep-Drop & Unplanned-Water Cliff Guard, Spectator-Safe Joiner Zero-Render + WSLg RTX 5070 Ti 60 FPS WebGL, `Bot_Lilitari` & Canon Yellow `Bot_Yun`, First-Class `web_bots --tactics-model`, and `v149` `RED_TACTICS_V3` Retrain)

Candidate `v149` stacks cleanly on `feat/map-control-v148` (`45908133`, PR #9, [`docs/CANDIDATE_V148.md`](CANDIDATE_V148.md)) without altering the `RED_TACTICS_V3` (`24 → 32 ReLU → 8`) schema/ABI (`native/red_tactics_v2.inc`, `6681691f…`), the canonical 8-argument `Bot_StandingFloor` signature, `BotTrap` `t->thing = -1` invariants, or the stock `bin/bots-jkweb/` and `web_bots/BUILD.json` lane. All gameplay fixes use 100% general stock JK1 physics, COG, and wire-protocol rules (zero map-name checks, `0` AI GCC warnings), mirrored bit-exact across native OpenJKDF2 (`candidate-v149.patch`, 16 files) and JKWeb WASM (`unified-v149.patch`, Emscripten `6.0.12` bit-exact, recompiling both `AI/jkBot.c.o` and `Gui/jkGUIMultiplayer.c.o` atop PR #8's 5.0× `rdCache` WebGL FPS archive), paired with a 3-round pure-`v149` `RED_TACTICS_V3` retrain (`5966e126…`, `106` matches / `88,305` rows on `NVIDIA GeForce RTX 5070 Ti`).

## Candidate v149 Engine, AI, `web_bots` & `RED_TACTICS_V3` Deliverables

1. **True Human Always-Run + Continuous Force Speed Across Walkways & Ramps (`jkBot.c`, `jkBotForce.inc`, `jkBotNavigate.inc`, `jkBotRunJump.inc`)**:
   - Eliminated all three causes of `48.5–64.4%` walkway walk-downshifts: (a) `Bot_Runway` slope/curb `attach_flags == 0` skims over safe nearby floor; (b) `Bot_RunSafeDrop` probing `1.65u` past turn nodes and rejecting `allowDrop = 1` step-downs (`Bot_RunAllowedDrop` preserves sprint across walkways, ramps, water-entry legs, and `BOT_ROUTE_DROP` step-downs, refusing only imminent `FALLDEATH`/trap hazards or `<= 0.26u` unplanned drops); and (c) `Bot_GuardGround` zeroing `INPUT_FUNC_FAST` on non-lethal bridges/one-sided walkways and falsely braking on continuous `35–40°` ramps (`prevFloorZ - floor.z > 0.25f` step discontinuity check vs smooth slope) or `BOT_ROUTE_DROP` legs.
   - `Bot_TryMovementSpeed` keeps Force Speed active across walkways, `BOT_ROUTE_DROP`, `BOT_ROUTE_WATER_ENTRY`, and `BOT_ROUTE_SWIM` (`87.0–96.3%` dry Force Speed uptime on `m10`).
2. **General Steep-Drop (`> 0.38u`) & Unplanned-Water Cliff Guard (`jkBot.c`, `jkBotCombat.inc`, `jkBotNavigate.inc`)**:
   - Added `Bot_IntentionalWaterLeg`, `Bot_UnplannedCliffOrWaterDropEx` (`> 0.38f` floor drop when `!allowDrop` OR unplanned dry-to-`SITH_SECTOR_UNDERWATER` entry), `Bot_ClampCombatMoveAgainstCliff`, `Bot_GroundCorridor` unplanned-water block, guards on `hg_anc` / `evade_steps` / `Bot_Move`, a `SITH_PF_ONWATERSURFACE` 2 mm bob filter on `WATER_SLIP`, and a 2-tick `edg_brk` crouch-brake (`cbtDuckActive = 3`, `nav_dryDuck == 0`) at `<= 0.35u` / `sp > 0.55f` over `> 0.55f` cliffs or unplanned river drops without blocking `allowDrop = 1` or intentional swim routes (`m10` `41/42`, `m4` `70/70`, `m_boss17` `item 15` `100%`, `c3` `146/161`; `c3` unplanned river slips slashed **`35 → 5`, `-86%`**).
3. **Spectator-Safe Joiner-Only Zero-Render + WSLg RTX 5070 Ti Hardware GPU (`web_bots/serve.py`, `web_bots/client.js`, `web_bots/headless.py`, WASM `jkGUIMultiplayer.c`)**:
   - Added `JK_BOT_WEB_NO_RENDER=1` strictly suppressed whenever `role == "host"` (`lily` renders 100% full 3D for JKZone spectators!), decrementing `jkMain_lastTickMs -= 1` inside `jkGuiMultiplayer_WebBotBeforeControls()` after 2 initial world frames on non-host joiner seats without touching `web_bots/engine-relink.tar.gz`.
   - Fixed WSLg hardware GPU acceleration in `web_bots/headless.py` (`--no-software-gl`): launches offscreen (`--window-position=-32000,-32000 --disable-gpu-sandbox --use-gl=angle --use-angle=gl` with `/usr/lib/wsl/lib`, `GALLIUM_DRIVER=d3d12`, `DISPLAY=:0`) binding **`ANGLE (Microsoft Corporation, D3D12 (NVIDIA GeForce RTX 5070 Ti), OpenGL 4.6)`** (`2.2s` boot+join, locked **`58–60 FPS`** across 4 concurrent JKWeb seats with `0` frames `> 36 ms`).
4. **15-Char JK1 Wire-Protocol Audit (`Bot_Lilitari`) & Canon Yellow Saber for `Bot_Yun` (`web_bots/serve.py`, WASM `jkGUIMultiplayer.c`)**:
   - Audited stock JK1 wire protocol (`sithMulti.c` `NETMSG_PUSHWSTR(..., 0x10)` / `stdString_CharToWchar(..., 15)`) and `jkGuiMultiplayer_WebName(name, 15, NULL)`: player names cap strictly at **15 chars**, so `"lily"` uses **`Bot_Lilitari`** (`12` chars, matching `bots/profiles.json:78`) + `dlil.3do` + `dlil.snd` + red saber.
   - Wired the full 7-color `Res2.gob` `misc\sabers.dat` MAT table (`saberyellow1.mat` side / `saberyellow0.mat` tip) across `JK_BOT_WEB_SABER_COLOR` and set `CANON_SABERS = {"yun": "yellow"}` (overridden only when explicitly listed in `--red-sabers`).
5. **First-Class `--tactics-model` Support Across `web_bots` (`web_bots/serve.py`, `web_bots/headless.py`, `web_bots/client.js`, WASM `jkBot.c` / `jkGUIMultiplayer.c`)**:
   - Added `--tactics-model <path>` with strict `1..65536` B NUL-free validation, mounting `/jk1/persist/red_tactics_v3_elite.txt` into scoped MEMFS and setting `ADJOIN_TACTICS_MODEL` + `ADJOIN_TACTICS_MODEL_SHA256` across `local`, `hosted`, and `external` browser seats (`4/4` seats verified loading `version=3 mode=learned model=5966e126… status=ready` with zero monkey-patching).
6. **3-Round Pure-`v149` `RED_TACTICS_V3` Retrain on RTX 5070 Ti (`bots/weights/red_tactics_v3_elite.{txt,meta.json}`)**:
   - Collected **`106/106` verified `v149` native matches** (`232` bot logs = **`88,305` pure `v149` `BOT_TACTICS_V3` rows**, `include_legacy_duel=False`) across 12 scenarios (`oasis-ff` `28`, `bespin-ff` `28`, `oasis-ff-fair` `20`, `bgj-ff-sabers` `20`, `c3-ctf` `20`, `m2-ff` `20`, `m2-tdm` `20`, `m5-tdm` `20`, `oasis-nf` `16`, `bespin-nf` `16`, `jhs-ff` `16`, `nar-nf` `8`) across 3 rounds (`r1` `46` → `r2` `36` → `r3` `24`, `pit_death_penalty = 5.0`).
   - Fit `1,800` epochs in `2.70s` on `NVIDIA GeForce RTX 5070 Ti` (`final_loss = 0.06078`, **`32/32` active hidden units**, **`min_quant_sign_agreement = 0.9995`**, **`1,004/1,004` bit-exact C `RedV3_Forward` == Python `TacticsV3Model.forward_logits`**) and beat `v144_V3` (`852de604…`) **`6–4–8`** (`+45 vs +32` net, **`-46%` SDs**, **`+11.27 pp` `run%`**) in an 18-match swapped-side/join-order multi-mode A/B gate.

## Frozen Build & Reproducibility Pins

All hashes below were verified bit-exact across two independent builds (native GCC `15.2.0` with `0` AI warnings `-Werror=implicit-function-declaration`, and JKWeb Emscripten `6.0.12`) and cross-checked on disk with `sha256sum`:

| Artifact | SHA-256 |
| --- | --- |
| Frozen `v148` baseline `jk-bot-client` (reference H2H opponent, `9,161,656` B) | `2a0be96ea95cc1285dcfab0b216c7605ac2661cceaa118226b0b4b00f3988900` |
| `native/candidate/candidate-v149.patch` (`16` files, `11,287` lines, `0` AI GCC warnings) | `cf9ef1f0ee6908b4c9cb1b418d3367c13f35ab3b251f94ae58699b7d67f87400` |
| `native/red_tactics_v2.inc` (unchanged V2/V3 schema) | `6681691fafad4b22da0675ec151a60fcbe534ffba4ce991f990ea116e7a9f088` |
| `native/red-candidate-build.json` (native candidate receipt) | `3a1b93a9dd0b17e4fca255fcfa59421a658837fa76e8acbfdc6f04b229945c8e` |
| `native/build_red_candidate.py` (native candidate builder) | `5e3a745cf03a411819a34a5ed8d18acc8e1db18625f50e6f7ae41de8e29a4618` |
| Native `v149` `jk-bot-client` (bit-exact across 2 independent builds, `9,174,112` B) | `b5bf2ee9b79aef7f2e47f2171f52d399255fb1ab902105d17160f61837f46fd3` |
| `bots/weights/red_tactics_v3_elite.txt` (`v149`-retrained V3 weights, `5,121` B) | `5966e126bd9102c9a3da2dc3317cb35b9ba02fdf4b813fe4aaf817a36b988d1d` |
| `bots/weights/red_tactics_v3_elite.meta.json` (`106` matches / `88,305` rows provenance) | `b512c4b560ae2b453d05da526b13f3a4e816044f3b7e2c7a48be21c1e96cceca` |
| `web_bots/candidate/unified-v149.patch` (`17` files incl. `red_tactics_v2.inc`, zero `.orig`, `11,811` lines) | `aebfd0eb2b70121c783f86a99c703da6251fa8e151701ac840d3051c999821fb` |
| `web_bots/candidate/build_unified_v149.py` (relinks PR #8 `rdCache` archive `92a0489e…`) | `eb2399e7649cb93934271a9effc25bd3476284139537c52cb94354175aeafe04` |
| JKWeb WASM `jkBot.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `1e781f79075c345c91ea62b09f3fa1c4ad5e157da111d11bf308ca6c9380d6d2` |
| JKWeb WASM `jkGUIMultiplayer.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `87888591d7e55e894df397de07a231cbca14de7bcabb88d6334751a0fdb9593d` |
| JKWeb WASM `openjkdf2.wasm` (Emscripten `6.0.12`, bit-exact, `4,328,639` B) | `37de264118a692e6b7b2115ca278ebefeed5a390ac96b7ef665b2d41dc54f7b4` |
| JKWeb WASM `openjkdf2.js` (Emscripten `6.0.12`, bit-exact, `573,024` B) | `90b444a88701f2b7c3e98d17c42757a021d15ee11cc4ee2de98ea5b85edfecff` |
| `web_bots/serve.py` / `web_bots/headless.py` / `web_bots/client.js` | `c53d182c…` / `2a128717…` / `484cbc4c…` |
| `native/tests/run_v149_unit_tests.py` (standalone `v149` walkway/cliff C unit suite) | `7e68138b45ebddd2cd406f22d12cf95f3f5fd63c0d840f88c4a2d720a22345ff` |

## Phase 1 — Independent 4-Auditor Sign-Off (`31/31` Controlled Native Matches vs Frozen `v148`)

Four independent domain auditors verified `v149` (`b5bf2ee9…`) against frozen `v148` (`2a0be96e…`) under controlled `RED_TACTICS_V3` weights (`852de604…`) across **`31/31` first-pass matches (`0` retries, `0` crashes)**: `6` 2v2 TDM + `6` MP1 H2H + `14` MP2 H2H + `5` CTF (including `5` real-time `1×` matches). Every joined `v149` bot loaded V3 `status=ready` with **`0` rejections**, **`100%` exact 3-tier `BOT_LOADOUT_DEBRIS`**, **`fullhp_hp == 0`**, **`nav_dryDuck == 0`**, **`0` Sabers mines**, **`0` TDM TKs**, **`0` CTF drownings**, and **`0` unintended `< 0.15s` Force Jump ceiling-bonk taps**.

### Track A — 2v2 TDM Confirmation (`tdm-auditor`, `6/6` First-Pass PASS)

Matched 6-match progression (`v148-final` → `v149`, `180s` `rate=0`; `/root/adjoin-mega-runs/v149-verify/tdm/summary.json`):

| Match (`2v2`, `180s`, `r0`) | EK (`148→149`) | TK (`148→149`) | Sui (`148→149`) | Env (`148→149`) | On-Foot `run%` | Dry `spd%` | `wet%` | Conf (`tm`) | Throw (`v/cr`) + Ltg |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `m2` `ff-guns 0x100` | **`11 → 17`** | **`0 → 0`** | `2 → 3` | **`3 → 0`** | **`54.8% → 69.4%` (`+14.6`)** | **`83.1% → 91.3%`** | `0.0%` | **`5(0) → 3(0)`** | `4/10` + `16` (`2+1`) |
| `m4` `ff-guns 0x100` | `8 → 7` | **`0 → 0`** | `3 → 3` | `1 → 2` | **`44.8% → 52.2%` (`+7.4`)** | `90.9% → 81.9%` | `0.0%` | `6(0) → 12(0)` | `2/3` + `13` (`2+1`) |
| `m5` `ff-guns 0x100` | `15 → 9` | **`0 → 0`** | `0 → 2` | `0 → 0` | **`60.3% → 75.5%` (`+15.2`)** | **`95.9% → 96.3%`** | `0.0%` | `9(0) → 10(0)` | `2/4` + `4` (`1+2`) |
| `m10` `ff-guns 0x100` | **`15 → 15`** | **`0 → 0`** | **`0 → 0`** | **`0 → 0`** | **`61.5% → 76.4%` (`+14.9`)** | `102.7% → 86.6%` | **`32.3% → 20.6%` (`-11.7`)** | **`7(0) → 5(0)`** | `0/0` + `26` (`0+3`) |
| `m5` `ff-guns 0x102` | **`11 → 13`** | **`0 → 0`** | `0 → 2` | **`1 → 0`** | **`60.8% → 71.4%` (`+10.6`)** | `95.3% → 94.9%` | `0.0%` | `9(2) → 14(0)` | `2/4` + `2` (`1+2`) |
| `m_boss15` `ff-sabers 0x100` | `11 → 6` | **`0 → 0`** | `0 → 2` | **`3 → 0`** | **`45.1% → 51.5%` (`+6.4`)** | `91.7% → 85.5%` | `0.0%` | `1(0) → 9(1)` | `5/18` + `15` (`2+1`) |
| **Total (`6m`)** | `71 → 67` | **`0 → 0`** | `5 → 12` | **`8 → 2`** | **`54.7% → 66.8%` (`+12.1 pp`)** | `92.7% → 89.5%` | **`5.3% → 3.3%` (`-38%`)** | `37(2) → 53(1)` | **`15/39` + `76` ltg** |

- **`0` TKs total** (`0` gun/saber/crate TKs, `0` trap tm-hurts, `24/24` team handshakes `<= 0.24s`), `m10` `run_no[1] = 0.0s` & `0` slips (`41/42`), **`fullhp_hp == 0`**, **`nav_dryDuck == 0`**, **`fj_total = 102 == fj_ctrl = 102`, `fj_tap (< 0.15s) = 0 == fj_tr = 0`**, **`24/24` V3 `ready`**.

### Track B — Stock DM H2H Confirmation: `m2`, `m5`, `m_boss17` (`mp-auditor-1`, `6/6` First-Pass PASS)

Seat- and join-order-swapped H2H (`v149+V3` vs frozen `v148+V3`, `180s` `rate=0`; `/root/adjoin-mega-runs/v149-verify/mp1/summary.json`):

| Suite (`n`) | W–L–D (`D`/`L`) | PvP K (`v149` vs `v148`) | SD (`fan/fall`) | Run% (`v149` vs `v148`) | Diag% | Spd% | Conf (`vent`) | Key Checks |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `m2` `ff-guns` (`2`) | `1–1–0` (`1–0`/`0–1`) | `6` vs `6` | **`0` vs `0`** | **`72%` vs `60%` (`+12`)** | **`69%` vs `56%`** | `77%` vs `93%` | **`1` vs `1` (`0` vs `1`)** | `0` pit falls (`edg_brk=13`), `ft=3, lg=9`, `fOpen=1v1` |
| `m5` `ff-guns` (`2`) | **`1–0–1`** (`1–0`/`0–0–1`) | **`5` vs `1`** | `3` vs `1` (`2v1/0`) | **`67%` vs `59%` (`+8`)** | **`52%` vs `49%`** | `92%` vs `96%` | `12` vs `3` | `nav 120/125/129`, `m0` won `3–1` (`0` SD) |
| `m_boss17` `ff-guns` (`2`) | `0–1–1` (`0–0–1`/`0–1`) | `5` vs `9` | **`0` vs `0`** | **`85%` vs `74%` (`+11`)** | **`71%` vs `62%`** | `92%` vs `92%` | **`0` vs `0`** | **`item 15` `2/2` (`100%`)**, `0` slips |
| **Total (`6`)** | **`2–2–2`** (`D 2–0–1`) | **`16` vs `16`** | `3` vs `1` (**`0` falls**) | **`74.3%` vs `64.5%` (`+9.8 pp`)** | **`64.0%` vs `55.7%` (`+8.3 pp`)** | — | `13` vs `4` (`0` vent) | `run_no[0,1]` **`-40% / -51%`**, max gap **`58.4 ms`** |

### Track C — Core Stock DM + JHS H2H Sign-Off: `m4`, `m10`, `m_boss15`, `jhs` (`mp-auditor-2`, `14/14` First-Pass PASS)

Seat- and join-order-swapped H2H (`v149+V3` vs frozen `v148+V3`, `12` `r0` `180s` + `2` `r1` `120s`; `/root/adjoin-mega-runs/v149-verify/mp2/summary.json`):

- **Overall (`14/14`)**: **`v149` WON `7–6–1`** (`r0` **`6–5–1`**, `r1` `1–1–0`; Light `4–2–0`, Dark `3–4–1`, **`2` lethal Force Throw kills**), while on-foot **`run%` surged `47.5% → 75.3%` (`+27.8 pp`)** and **`diag%` surged `43.5% → 66.0%` (`+22.5 pp`)**!

| Suite (`n`) | W–L–D | `v149` K/D (SD) | `v148` K/D (SD) | Nav (`v149` vs `v148`) | On-Foot `run%` | `diag%` | `spd%` (`drySpd%`) | `wet%` (`slips`) | Conf | Mines | FJ (`c/t/tr/cp`) |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `r0-m10-ff-guns` (`2`) | `0–2–0` | `3/6 (0)` | `6/3 (0)` | **`41/42`** vs `41/42` | **`85.8/59.8%` (`+26`)** | **`74.2/49.8%`** | `76.1%` (**`94.0%`**) | **`19.0/23.4%`** (`4/0`) | **`1/2`** | `0/7` | `26/1/1/71` |
| `r0-m10-nf-sabers` (`2`) | `1–1–0` | `3/4 (0)` | `4/3 (0)` | **`41/42`** vs `41/42` | **`91.6/56.6%` (`+35`)** | **`74.1/44.8%`** | — | `14.9/5.7%` (`1/2`) | `3/1` | **`0/0`** | `0/0/0/0` |
| `r0-m4-ff-guns` (`2`) | **`2–0–0`** | **`4/9 (8)`** | `1/11 (7)` | `0*–70/70` vs `70/70` | **`60.8/44.6%` (`+16`)** | **`53.9/38.4%`** | **`87.6/86.4%`** | `0/0%` | `4/4` | `4/3` | `4/0/0/2` |
| `r0-bgj-ff-sabers` (`2`) | `1–1–0` | `0/3 (0)` | `3/2 (2)` | **`16/16`** vs `16/16` | **`71.9/29.4%` (`+43`)** | **`62.0/27.7%`** | `81.2/95.8%` | `0/0%` | **`1/5`** | **`0/0`** | `0/0/0/11` |
| `r0-bgj-nf-sabers` (`2`) | **`1–0–1`** | **`3/2 (0)`** | `2/3 (0)` | **`16/16`** vs `16/16` | **`77.6/39.5%` (`+38`)** | **`68.3/42.7%`** | — | `0/0%` | `6/5` | **`0/0`** | `0/0/0/0` |
| `r0-jhs-ff-guns` (`2`) | `1–1–0` | `2/8 (3)` | `5/5 (3)` | **`90/115`** vs `90/115` | **`68.4/58.6%` (`+10`)** | **`64.1/56.7%`** | `68.6/77.8%` | `0/0%` | **`0/2`** | `9/12` | `12/0/0/65` |
| `r1-m10-ff-guns` (`1`) | **`1–0–0`** | **`3/2 (0)`** | `2/3 (0)` | **`41/42`** vs `41/42` | **`94.6/58.3%` (`+36`)** | **`80.2/48.9%`** | **`80.5/79.0%`** | `32.8/22.3%` (`2/1`) | `2/2` | `1/1` | `9/0/0/8` |
| `r1-m4-ff-guns` (`1`) | `0–1–0` | `1/2 (0)` | `2/1 (0)` | **`70/70`** vs `70/70` | **`42.2/29.6%` (`+13`)** | **`46.3/42.4%`** | **`92.2/98.0%`** | `0/0%` | `3/0` | `4/7` | `2/0/0/0` |

### Track D — Stock CTF Confirmation: `c1`, `c2`, `c3` (`ctf-auditor`, `5/5` First-Pass PASS)

5-match confirmation + direct `c3` H2H vs frozen `v148` (`/root/adjoin-mega-runs/v149-verify/ctf/summary.json`):

| Match | Score / Caps | Joins (`T1/T2`) | Coverage (`T1` / `T2`) | On-Foot `run%` | `spd%` (`dry`) | `rno1` (`no floor`) | `wet%` / Slips | Safety & Lifts |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| `c1` `1×` `60s` (`149v149`) | `21–9` (**`1/0` cap**) | **`2.28s / 3.09s`** (`0` `2v0`) | **`85/90` / `85/90`** | **`78.3 / 82.9%`** (`+13.6 pp`) | **`97.7 / 73.8%`** | **`0.2s / 0.4s`** (`-94%`) | `0%` / `0,0` | `conf=0/1`, `dE=0`, `drn=0, fl=0` |
| `c2` `r0` `300s` (`149v149`) | `105–45` (**`5/2` caps**) | `22.07s / 9.01s` (`0` `2v0`) | **`129/133` / `129/133`** | **`84.1 / 81.8%`** (`+30.3 pp`) | **`96.5 / 85.6%`** | **`4.0s / 1.7s`** (`-90%`) | `0%` / `0,0` | **`6/6` lifts**, `0` `dE`, `lg=10` |
| `c3` `r0` `600s` (`148R` vs `149G`) | **`3–4` (`149` W)** (`KD 4/3`) | `15.74s / 15.74s` | **`146/161` / `146/161`** | `37.7%` vs `41.3%` | **`70.1%` (`91.9%`)** vs `61.7%` | **`0.4s`** vs `9.9s` | **`23.7% / 3`** vs `28.0% / 17` | **`14/14` lifts**, **`0` drn, `0` fl** |
| `c3` `1×` `300s` `m0` (`149R` vs `148G`) | `0–3` (`KD 0/1` vs `0/0`) | `14.93s / 14.72s` | **`146/161` / `146/161`** | **`36.8%`** vs `36.3%` | **`82.9%`** vs `57.9%` | `12.9s` vs `2.7s` | **`0.0% / 0`** vs `31.2% / 9` | **`14/14` lifts**, **`0` drn, `0` fl** |
| `c3` `1×` `300s` `m1` (`148R` vs `149G`) | `6–3` (`KD 0/1`) | `14.93s / 13.50s` | **`146/161` / `146/161`** | **`57.3%`** vs `32.4%` (`+24.9 pp`) | `61.4%` (`77.4%`) vs `65.9%` | **`0.1s`** vs `7.7s` | **`20.6% / 2`** vs `10.9% / 9` | **`14/14` lifts**, **`0` drn, `0` fl** |

- **`c3` unplanned river slips cut `-86%` (`35 → 5`)**, **`0` drownings**, **`0` start falls**, **`1+2` hybrid exact on all 3 CTF maps**, **`fullhp_hp == 0`**, **`nav_dryDuck == 0`**, **`fj_tap (< 0.15s) = 0 == fj_tr = 0`**.

## Phase 2 — 18-Match `RED_TACTICS_V3` Retrain A/B Gate (`v149 + new_V3` `5966e126…` vs `v149 + old_v144_V3` `852de604…`)

18-match first-pass multi-mode A/B gate (`18/18` verified, swapped sides & join order, `44/44` V3 `ready`, `fullhp_hp == 0`, `nav_dryDuck == 0`, `fj_tap == fj_tr`; `/root/adjoin-mega-runs/v149-train/summary.json`):

| Suite (`n`) | `new_V3` W–L–T | Net Score (`new` vs `old`) | PvP Kills (`new` vs `old`) | Self-Destructs (`new` vs `old`) | Slips (`new` vs `old`) |
| --- | --- | ---: | ---: | ---: | ---: |
| `bgj_ff_sabers` (`2`) | **`2–0–0`** | **`+5` vs `0`** | **`5` vs `2`** | **`0` vs `2`** | `0` vs `0` |
| `m2_ff_guns` (`2`) | **`1–0–1`** | **`+4` vs `+1`** | **`4` vs `3`** | **`0` vs `2`** | `0` vs `0` |
| `m4_ff_guns` (`4`) | `1–1–2` | **`0` vs `-3`** | `3` vs `4` | **`3` vs `7` (`-57%`)** | `0` vs `0` |
| `m10_ff_guns` (`4`) | `1–1–2` | `+11` vs `+11` | `11` vs `11` | `0` vs `0` | **`8` vs `11` (`-27%`)** |
| `c3_ctf_guns` (`2`) | `0–0–2` | `+2` vs `+2` | `2` vs `2` | `0` vs `0` | `7` vs `5` |
| `tdm_m10_2v2` (`2`) | `1–1–0` | **`+14` vs `+9`** | **`16` vs `9`** | `2` vs `0` | `12` vs `10` |
| `tdm_m2_2v2` (`2`) | `0–1–1` | `+9` vs `+12` | `11` vs `14` | `2` vs `2` | `0` vs `0` |
| **Overall (`18/18`)** | **WON `6–4–8`** | **`+45` vs `+32` (`+13`)** | **`52K/52D` (`1.00`) vs `45K/65D` (`0.69`)** | **`7` vs `13` (`-46%`)** | **On-Foot `run%`: `76.13%` vs `64.86%` (`+11.27 pp`)** |

## Stage 2 — 4-Seat Live Chromium JKWeb Canyon Oasis Benchmark (Before vs After `v149` + `--tactics-model`)

4-seat Canyon Oasis (`m10.jkl`, `BGJ-Six-R5-16-opt.gob`) benchmark comparing `v148` 4× CPU SwiftShader against `v149` WSLg RTX 5070 Ti + Joiner Zero-Render + `--tactics-model bots/weights/red_tactics_v3_elite.txt` (`/root/adjoin-mega-runs/v149-verify/jkweb-m10-4seat-v3/summary.json`):

| Metric | Pre-`v149` (`v148` 4× SwiftShader CPU) | `v149` (`lily` Full 3D + 3× Zero-Render Joiners on RTX 5070 Ti + `5966e126…`) |
| --- | --- | --- |
| **GPU / Render Mode** | 4× SwiftShader CPU (`no_render = 0`) | **`ANGLE (Microsoft, D3D12 (NVIDIA GeForce RTX 5070 Ti), OpenGL 4.6)`** (`lily` 100% 3D ON + 3× `no_render = 1`) |
| **Frame `dt` (`med / max`)** | `0.070–0.190s` (`5–14 FPS` lag) | **`0.017s / 0.017–0.018s` (locked `58–60 FPS`, `0` frames `> 36 ms`, `0.997×` wall!)** |
| **On-Foot `run%`** | `48.5–70.3%` (`red 48.5%, yun 50.7%`) | **`87.9%` Phase 1 / `92.3%` mean w/ `5966e126…`** (`4/4` seats `V3 mode=learned status=ready`) |
| **Dry Force Speed `%`** | `~58%` (`speed_no[1,3]` `71–158s`) | **`87.0–96.3%` (mean `93.4%`)** |
| **`wet%` & Cliff-Walkway Slips** | `30.4–42.7%` wet, `14` slips, `28–57` conf | **`18.5%` mean wet, `0` cliff-walkway slips, `0–1` conf/bot, `fullhp_hp == 0`** |
| **Roster, Models & Canon Sabers** | `Bot_BobaFett, Bot_Red, Bot_JanOrs, Bot_Yun (green)` | **`Bot_Lilitari` (`dlil.3do`, `red`, crisp `640×360` `99.9%` non-black 3D PNG), `Bot_T800Hybrid` (`t800hy4.3do`, `red`), `Bot_JanOrs` (`kya10.3do`, `green`), `Bot_Yun` (`kya18.3do`, `saberyellow1.mat`/`saberyellow0.mat`)** |

## Stage 3 — Repository & Standalone Test Suites

- **Native & JKWeb standalone C suites**: **`16/16` PASS** (`8/8` native `v149-src` + `8/8` `jkweb-v149-src`: `run_v149_unit_tests.py`, `run_v148_unit_tests.py`, `run_force_jump_ceiling_tests.py`, `run_bot_loadout_tests.py`, `run_bot_brain_model_tests.py`, `run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`).
- **Python harness, tactics, web & packaging suites**:
  - `native/tests/test_red_tactics_v2.py` (bit-exact C-vs-Python V2/V3 parity): **`1/1` PASS** (+ `1,004/1,004` bit-exact C-vs-Python parity on `5966e126…`).
  - `tests/test_candidate_harness.py` (`ADJOIN_CANDIDATE_BUILD=/root/adjoin-mega-runs/v149-build`), `tests/test_release_packaging.py`, and `tests/test_platform_releases.py`: **`28/28` PASS** (`2` skipped: PowerShell not installed on Linux).
  - PR CI Python suite (`tests.test_bots` through `tests.test_shallow_wading`, 13 modules) + `tests.test_brain_v2` + `tests.test_web_bot_host`: **PASS** (`0` failures).
- **Node.js suites**: **`4/4` files (`35/35` tests) PASS** (`test_web_bot_client.js`, `test_panel_ui.js`, `test_spectator_ui.js`, `test_spectator_geometry_ui.js`).
- **Release manifest & checksums**: `python3 scripts/build_release.py --check` PASS (`989` managed files) and `sha256sum -c SHA256SUMS --quiet` **`990/990` (`100%`) PASS**.

## Honest Caveats & Future Follow-Ups

- **`Bot_GuardGround` sunken lethal-trap (`m5` fan) crouch-brake**: When `Bot_SectorLethalTrap` sets `noSafeFloor = 1` over sunken `BOT_TRAP_FAN`/`REACTOR` sectors (`m5` `sec 61`), `Bot_GuardGround` reverses thrust without also firing the 2-tick `edg_brk` crouch-brake (`1` post-bind `m5` fan slip in `360s` 4-bot TDM and `2` in `m5` DM `m1`; `0` in `m5` DM `m0`). Extending `cliffOrRiverBrake` to `noSafeFloor && Bot_PosDropsIntoTrap` is a 1-line optional follow-up.
- **Pre-existing `c3` tower `sec 700/693` unrouted-drop edge-braking & stock physics ceilings**: Unrouted drops inside `c3` symmetric tower rooms trigger periodic `edg_brk` confinement while preserving `146/161` reachability and `0` drownings; stock map physics ceilings (`m10` `item 48`, `m5` 4 antigrav weapons, `c3` NF `team=2` `73/161`), pre-existing upstream `tests/test_navigation_candidate.py` receipt mismatch, and stock-only `stock_navigation_replay` remain unchanged.
