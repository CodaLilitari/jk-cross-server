# Candidate v147 lane (Superhuman Terminator Combat, Competitive 24★ Rank-8 FF Metas, `USESKILL` Super-Grip, Full Splash/Precision & 360° Evasion, and Stock-Physics Force Jump Ceiling & Landing Safety)

Candidate `v147` builds directly on the opt-in hash-pinned `v146` candidate lane ([`docs/CANDIDATE_V146.md`](CANDIDATE_V146.md), `feat/stock-mp-v146` `6e27f7f6`) without altering the `RED_TACTICS_V3` (`24 → 32 ReLU → 8`) weight schema or binary/text ABI (`bots/weights/red_tactics_v3_elite.txt`, `852de604…`), the canonical 8-argument `Bot_StandingFloor` signature, or `BotTrap` `t->thing = -1` invariants. All changes live strictly inside `src/AI/` using 100% general stock JK1 physics and geometry (zero map-name checks, zero engine/server edits outside `src/AI/`, `0` AI GCC warnings), mirrored across native OpenJKDF2 (`candidate-v147.patch`, 15 AI files, bit-exact) and JKWeb WASM (`unified-v147.patch`, Emscripten `6.0.12` bit-exact, recompiling both `AI/jkBot.c.o` and `Gui/jkGUIMultiplayer.c.o` so JKWeb inherits the updated `jkBotLoadout.h` stars).

## Candidate v147 Engine & AI Primitives

`v147` combines competitive Terminator combat upgrades with a stock-physics Force Jump ceiling/landing safety model and a targeted combat-efficiency polish pass derived from an initial 98-match pre-polish 4-auditor run (`a73dde99…`) before the final 60-match 4-auditor sign-off (`6c693d77…`):

1. **Stock-Legal Competitive 24★ Rank-8 FF Metas & Force Discipline (`jkBotLoadout.h`, `jkBotForce.inc`)**:
   - **Dark Side `competitive` Rank-8 (24★)**: `Jump 4, Speed 4, Pull 4, Grip 4, Destruction 4, Lightning 3, Seeing 1`.
   - **Light Side `competitive` Rank-8 (24★)**: `Jump 4, Speed 4, Pull 4, Absorb 4, Healing 4, Blinding 3, Seeing 1` (clean Rank 1–7 progression; all 54 legal rank/side/style combinations + invalid-input guards verified in `native/tests/test_bot_loadout.c`).
   - Proactive Protection when `bin 29 > 0` (`master` Light), frame-1 Absorb (`bin 28`), enemy Protection (`flags & 4`) / Absorb (`+force_heal` attachment & zero-HP-drop probe) / Seeing awareness, disciplined anti-Seeing Blinding (`lightSurge || (!Bot_AbsorbDown && mana >= 340 && hp > 80)`), disciplined Dark Lightning (`mana >= 110` in Sabers, `65` finish at `<= 35` HP, yields `< 1.35u` to Grip), restored Light Healing (`<= 60` HP) and `Bot_AbsorbDown` item-Pull allowance, and simultaneous weapon/saber fire unblocked during Force holds.
2. **True `INPUT_FUNC_USESKILL` Super-Grip + Simultaneous Weapon Punish (`jkBotForce.inc`, `jkBotCombat.inc`, `jkBot.c`)**:
   - Immediate target-lock release (`0.06s`) and 1-tick `INPUT_FUNC_USESKILL` re-fire cadence (`0.13s` normal / `0.04s` Dark Surge, zero `NEXTSKILL` cycling), magseal and active-Absorb skip, paired with simultaneous Saber close-in (`< 0.55u`) or backward kite + Concussion/Rail splash punish.
3. **Full Rail & Concussion Splash + Direct-Hit Precision & Firing Fixes (`jkBotCombat.inc`, `jkBot.c`)**:
   - **Rail Detonator (`130` direct dmg)**: prefers direct lead aim when `directClear && !airLanding`, falling back to floor/surface/mid-air landing splash (`dz > 0.12f`) when occluded or airborne, plus sticky `FIRE2` placements.
   - **Concussion Rifle**: full floor, landing-spot, and inboard `FALLDEATH` ring-out splash (`surfaceSplash` direct override tightened `0.42 → 0.30 * blast`), plus 9-direction radial wall/pillar/doorway/ceiling splash probing and around-the-corner cover splash (`< 1.2s`).
   - **Firing blockers removed**: doorframe `why=muzzle` left-strafe + `0.25s` weapon swap, Concussion alt-beam `2.0°` pre-gate keeping exact `Bot_BeamHits`, `Bot_FloorAimAligned` flat/uphill fallback, zero `reactionUntil` firing delay (`bot.elite`), and zero ST Rifle 35% burst throttle.
4. **Tightened 360° Incoming-Projectile Evasion While Continuously Firing (`jkBotCombat.inc`, `jkBot.c`, `jkBotForce.inc`)**:
   - **Explosives** (`blast + 0.14f` / `impEta < 0.52f`): perpendicular away-from-impact escape + ceiling-safe Force Jump trade evaluation.
   - **Narrow bolts** (`miss < 0.18f` / `eta < 0.35f`): Force-Speed sidestep blended `0.72 * perp + 0.68 * fwd` so diagonal sprint and Force Speed stay fast without overriding supply routes or out-of-combat navigation (`evadeKind == 2 || (evadeKind == 1 && !routed)`).
   - **Force projectiles** (`damageType & 8`): frame-1 Absorb/Protection trigger with full `FALLDEATH` and fan-rim safety.
5. **Saber-Rusher Kite → Snap-180° Force-Jump Conc/Rail Bait (`jkBotCombat.inc`, `jkBot.c`)**:
   - Diagonal sprint away from Saber rushers (`< 1.35u`) into ceiling-safe Force Jump + `3600°/s` mid-air 180° snap-aim Concussion/Rail splash blast at `>= 1.35u`.
6. **Choke Pre-Firing, Pull Disarm-Steal, Non-Backpedaling Saber Guard-Drop Punish & Deterministic Respawn Control (`jkBotHearing.inc`, `jkBotCombat.inc`, `jkBotForce.inc`, `jkBotNavigation.inc`, `jkBotBehavior.{h,inc}`, `jkBot.c`)**:
   - Sound-driven choke pre-fire; immediate Force-Pull steal of dropped `+fp*` heavy weapons; non-backpedaling tight Saber flank (`distance < 0.85f`, `moveBoost = 0`, `radial = distance > 0.32f ? 0.55f : 0.12f`) preserving grounded `FIRE2` Heavy Slash and `saberGuardDropAt` post-`0x2000` instant guard-drop punish (removing combat overhead/splash hop spam); tick-accurate item vanish/respawn timers + `4.0s` pre-routing without freezing `axes = 0,0` in combat or under fire.
7. **Stock-Physics Force Jump Ceiling & Landing Safety with Explosive-Dodge Cost/Benefit Trade-Off (`jkBot.c`, `jkBotForce.inc`, `jkBotNavigation.inc`, `jkBotNavigate.inc`)**:
   - **Stock physics audit**: `res2.gob:cog/force_jump.cog` (lines 93–123) snaps any hold `< 0.15s` or `> maxDuration` (`rank * 0.35 = 1.40s` at R4) to `maxDuration` (`3.90 u/s` vertical impulse, `1.40u` apex); `src/Engine/sithCollision.c` (`sithCollision_HandleThingHitSurface`, `CollideHurt`, `FallHurt`) inflicts `SITH_DAMAGE_FALL = (v_hit - 2.5)^2 * 45.0` whenever `-dot(vel, hitNorm) > 2.649 u/s` (`> 1.0` dmg), which **bypasses 100% of shields (`item_shields.cog`) and Force Protection (`force_protection.cog`)** straight to raw HP; `src/Engine/sithPhysics.c` integrates `airDrag = 0.5, gravity = 4.0, jumpSpeed = 1.50, moveSize = 0.065`; `src/World/sithExplosion.c` computes quadratic blast falloff `clamp(1 - (d/range)^2, 0.25, 1.0) * damage`.
   - **Zero-damage routine/combat hops**: `Bot_MeasureCeilingClearance`, `Bot_SimulateJumpArc` (100 Hz stock airDrag+gravity simulation), and `Bot_SafeMaxForceJumpHold` probe overhead clearance & surface normal at `self->position` and predicted horizontal drift (`+0.22s`, `+0.44s`), enforce `minHold = clamp(0.15 + max(frameDt, 0.02) + 0.02, 0.19, 0.30)` plus an `elapsed >= 0.165s` release guard in `Bot_ForceTick` and dynamic mid-charge overhang capping, and keep routine/combat hops strictly `0` ceiling and `0` flat-landing damage (falling back to normal jump under very low roofs and preserving Light Side `>= 240` mana reserve for Absorb).
   - **Explosive-dodge cost/benefit trade**: `Bot_PlanSafeForceJump` + `Bot_StockBlastHpLoss` compare total raw HP loss across lateral-only, normal jump, controlled zero-damage Force Jump, and emergency `0.06s` fast-tap Force Jump — permitting a ceiling-bumping jump **only** when no zero-damage option beats it and `ceilDmg + landDmg < avoidedBlastHpDmg` (margin `>= 3` HP, non-suicidal, accounting for shields/Protection/Absorb).
   - **Navigation safety**: `Bot_FullForceJump` rejects ceiling impacts `vz > 2.64 u/s` while adding an intermediate `0.45s` charge, and water-shaft deck climb caps hold duration to overhead ceiling clearance.

## Frozen Build & Reproducibility Pins

All hashes below were verified bit-exact across two independent builds (native GCC `15.2.0` with `0` AI warnings `-Werror=implicit-function-declaration`, and JKWeb Emscripten `6.0.12`) and cross-checked on disk with `sha256sum`:

| Artifact | SHA-256 |
| --- | --- |
| Frozen `v146` baseline `jk-bot-client` (reference H2H opponent, `9,082,136` B) | `d786a3021ecfd0226025161657d2ffe61c2fb38d157d214802a91f2a35db27b5` |
| `native/candidate/candidate-v147.patch` (`15` AI files, `9,368` lines, `0` AI GCC warnings) | `fe1540d3961a07856168596e76dccb481314184e530858546ed8202952db53ce` |
| `native/red_tactics_v2.inc` (unchanged V2/V3 schema) | `6681691fafad4b22da0675ec151a60fcbe534ffba4ce991f990ea116e7a9f088` |
| `native/red-candidate-build.json` (native candidate receipt) | `da460890ae3b7d7ecc4727494ab74bd56e1ea26abfeea7e8d5a31b57233f792f` |
| `native/build_red_candidate.py` (native candidate builder) | `bedbfbf23502d1dc9942718012fec6f1ccb3b47665ece001c30a93af7de1c0f5` |
| Native `v147` `jk-bot-client` (bit-exact across 2 independent builds, `9,132,688` B) | `6c693d772bbf65cfba0da0d8608b5fe04564258caa2d1cd77d6c76de33f11a1d` |
| `bots/weights/red_tactics_v3_elite.txt` (unchanged V3 weights, `5,088` B) | `852de6043e70d4344317bcbe0cc5f8c71351a37170b7a3faf5ebe35196fcc39c` |
| `web_bots/candidate/unified-v147.patch` (`16` AI files incl. `red_tactics_v2.inc`, zero `.orig`, `14,328` lines) | `c3f35e34a078d251670ceafaa8197ad9b7bda0ead30e05fbd922112c79b45853` |
| `web_bots/candidate/build_unified_v147.py` | `2fd0e5e6a4756683f39bec0e0c2d4283debb1516afa0164b417a0cbbe0a6a9d4` |
| JKWeb WASM `jkBot.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `8c048a2d6a35ef7ef12d7e72afceb132521358eb3a40fddef29922c08d7b36b0` |
| JKWeb WASM `jkGUIMultiplayer.c.o` (Emscripten `6.0.12`, bit-exact across 2 builds) | `60a77683ddcaf0b2baa9daaf9217a35f3ff30c03e1931bfb567f044b138f6ccc` |
| JKWeb WASM `openjkdf2.wasm` (Emscripten `6.0.12`, bit-exact across 2 builds, `4,288,804` B) | `63db30b7389bce604b4891b2db6c13a3d52a43a0773564025d7188cac2a42282` |
| JKWeb WASM `openjkdf2.js` (Emscripten `6.0.12`, bit-exact across 2 builds, `573,024` B) | `d12606f38209580ad2ed549d54d1f73cdbc03c9f9eba35e841dd27f74859eb87` |
| `native/tests/run_force_jump_ceiling_tests.py` (new Force Jump ceiling/trade C suite) | `b0762914553e8a93874ecaad2eddd49915d1e03dcf3d1ba2ed5538013ee52c42` |
| `native/tests/test_bot_loadout.c` (54-combo competitive Rank-8 star test) | `dfe7c1e53916beefd7d07f38964a9fdbc73ffb9c2511321bd6d3de72f6b418b0` |

## Measured Independent 4-Auditor Sign-Off (`60/60` Final + `98/98` Pre-Polish = `158` Native Matches + Live Chromium WebGL)

Four independent domain auditors verified pinned `v147+V3` (`6c693d77…` + `852de604…`) against frozen `v146+V3` (`d786a302…` + `852de604…`) across **`60/60` final sign-off matches** (`10` 2v2 TDM + `10` MP1 H2H + `34` MP2 H2H + `6` CTF including `5` real-time `1×` matches), following **`98/98` pre-polish safety sign-off matches** (`a73dde99…`: `20` TDM + `26` MP1 + `34` MP2 + `18` CTF) for **`158` total independent matches** (plus `18/18` targeted polish smoke and `12/12` low-ceiling FF smoke). Across **100% of joined `v147` bots** in the final 60-match battery: `BOT_TACTICS_V2_MODEL` loaded `version=3 mode=learned model=852de604… status=ready` with **`0` rejections**, **`0` crashes**, **`0` Sabers-only mines**, **`0` `BOT_BREAK` explosive shots**, **`0` `teamNum == 0` targets**, **`0` teammate trap hurts**, **`0` dry-duck regressions**, **`0` CTF drownings**, and **`0` unintended `< 0.15s` Force Jump ceiling-bonk taps**.

### Track A — 2v2 TDM Final Confirmation (`tdm-auditor`, `10/10` Final PASS + `20/20` Pre-Polish PASS)

Matched 10-match progression (`v145` → `v146-final` → `v147-final` `6c693d77…`, `180s` `rate=0`, `10/10` first-pass; `/root/adjoin-mega-runs/v147-verify/tdm-final/summary.json`):

| Mode (`n`) | Enemy Kills | Team Kills | Suicides | Env | Hostile Force / bot (`tm_alive/dead`) | Pull / bot (`p/d`) | Bowcaster / bot | `teamNum==0` | Confined (`tm`) | Dry Duck | Mines | Trap TM-Hurt | V3 Ready |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ff-guns 0x100` (`4`: `m2,m4,m5,m10`) | `48→43→47` | `0→1→2` | `16→7→6` | `2→1→0` | `3.12→21.81→20.50` (`294/26`) | `2.00→14.44→11.06` (`85/65`) | `0.06→1.62→1.06` | `3→0→0` | `41(3)→40(7)→28(1)` | `0` | `0` | `0` | `16/16` |
| `ff-guns 0x102` (`1`: `m5`) | `6→6→9` | `0→0→0` | `7→1→1` | `0→0→0` | `2.00→22.50→19.75` (`75/3`) | `0.75→15.50→13.50` (`27/19`) | `0.00→1.00→1.25` | `0→0→0` | `6(0)→11(0)→11(2)` | `0` | `0` | `0` | `4/4` |
| `nf-guns 0x100` (`2`: `m4,m10`) | `31→22→25` | `0→1→1` | `0→0→1` | `0→1→0` | `0→0→0` | `0→0→0` | `0.25→0.62→1.50` | `0→0→0` | `24(0)→51(16)→20(4)` | `0` | `0` | `0` | `8/8` |
| `ff-sabers 0x100` (`3`: `m4,m5,b15`) | `25→36→24` | **`1→0→0`** | `7→0→8` | `0→2→0` | `1.67→12.83→9.00` (`97/4`) | `0.17→0.58→0.92` (`0/0`) | `0→0→0` | `2→0→0` | `42(6)→16(1)→31(1)` | `0` | `0` | `0` | `12/12` |
| **Total (`10`)** | **`110→107→105`** | `1→2→3` | `30→8→16` | **`2→4→0`** | **`515`** | **`231`** | **`34`** | **`5→0→0`** | **`113→118→90` (`-24%`, `tm 24→8` `-67%`)** | **`0`** | **`0`** | **`0`** | **`40/40`** |

- **`0` Saber TKs**, **`0` `0x102` TKs**, **`0` `teamNum == 0` targets** (`40/40` settled `<= 0.25s`), **`0` Sabers mines**, **`0` dry-duck**, **`0` teammate trap hurts** (`14` presses), **`0` env deaths**, and `m5` fan (`sec 61`) suicides held at **`3`** across all 3 `m5` matches (matching `v146-final` vs `17` in `v145`).
- **Ceiling-safe Force Jump**: `fj_total = 108`, `fj_ctrl (>= 0.15s) = 107`, `fj_cap = 94`, `fj_tap (< 0.15s) = 1` (`[0.06]`, exact emergency blast-dodge constant in `2v2_m10_ff-guns_0x100`), **`0` unintended `0.08–0.14s` ceiling-bonk taps**.
- **Terminator telemetry (40 bots)**: `sg = 117`, `lg = 88`, `bl = 50`, `splash (rf/ss/cs/rs) = 22/40/16/13`, `evade (s/j) = 1577/9`, `kite (j/s) = 19/38`, `prefires = 2`, `saber_baits = 434`, `respawn_pre = 38`.

### Track B — Stock DM H2H Confirmation: `m2`, `m5`, `m_boss17` (`mp-auditor-1`, `10/10` Final PASS + `26/26` Pre-Polish PASS)

Seat- and join-order-swapped H2H (`v147+V3` vs frozen `v146+V3`, `180s` `rate=0`; `/root/adjoin-mega-runs/v147-verify/mp1-final/summary.json`):

| Suite (`n`) | `v147` W–L–D (`D` / `L`) | PvP K (`v147` vs `v146`) | SD (`fan/fall`) | Confined (`v147` vs `v146`) | Key Checks |
| --- | --- | ---: | ---: | ---: | --- |
| `m2` `ffa/guns/on` (`2`) | **`1–0–1`** (`0–0–1` / `1–0–0`) | **`5` vs `1`** | `3` vs `1` (`0/2` vs `0`) | **`1` vs `14`** | Flipped pre-polish `0–3–1`; `run 53%` vs `36%`, `fOpen 1v1` |
| `m2` `ffa/guns/off` (`2`) | `1–1–0` (`1–0–0` / `0–1–0`) | **`3` vs `2`** | `1` vs `0` (`0/1` vs `0`) | `2` vs `2` | `mines 0` vs `4`, `fOpen 1v1`, `run 61%` vs `65%` |
| `m5` `ffa/guns/on` (`2`) | `0–2–0` (`0–1–0` / `0–1–0`) | `2` vs `4` | **`0` vs `0`** (`0/0`) | `16` vs `4` | `nav 120/125/129`, `spd 90%` vs `96%` |
| `m5` `ffa/sabers/on` (`2`) | **`1–1–0`** (`0–1–0` / `1–0–0`) | **`3` vs `3`** | **`0` vs `0`** (`0/0`) | **`2` vs `12`** | Recovered pre-polish `0–2–0`; `mines 0v0` |
| `m_boss17` `ffa/guns/on` (`2`) | `0–1–1` (`0–1–0` / `0–0–1`) | `3` vs `8` | **`0` vs `0`** (`0/0`) | `0` vs `0` | **`item 15` `2/2` (`100%`)**, `run 65%` vs `64%`, `spd 94%` vs `96%` |
| **Total (`10`)** | `3–5–2` | `16` vs `18` | `4` vs `1` (**`0` fan SDs**) | **`21` vs `32` (`-34%`)** | `run 58.3%` vs `55.1%`, `diag 51.0%` vs `47.8%`, `max 5-frame gap 209.9 ms` |

- **`0` `m5` fan SDs**, **`m_boss17` `item 15` `100%` (`2/2`)**, **`0` dry-duck**, **`0` Sabers mines** (`0` total vs `4` for `v146`), **`10/10` V3 `ready`**, and **`fj_ctrl = 33`, `fj_cap = 45`, `fj_tap (< 0.15s) = 0 == fj_tr = 0` (`MATCH=True`)** (`0` unintended `< 0.15s` taps).
- **Terminator telemetry**: `sg = 21`, `lg = 15`, `bl = 11`, `Absorb = 24`, `splash (rf/sf/cn/st) = 2/5/7/4`, `evade (st/jp) = 202/3`, `kite (jp/sh) = 1/4`, `pre = 4`, `sbait = 91`, `rpre = 9`.

### Track C — Core Stock DM + JHS H2H Sign-Off: `m4`, `m10`, `m_boss15`, `jhs` (`mp-auditor-2`, `34/34` Final PASS: `32` `r0` + `2` `r1`)

Seat- and join-order-swapped H2H (`v147+V3` vs frozen `v146+V3`, `32` `r0` `180s` + `2` `r1` `120s` sequential; `/root/adjoin-mega-runs/v147-verify/mp2-final/summary.json`):

- **Overall (`34/34`)**: **`v147` WON `15–13–6` (net `16–12–6`)** (flipped from pre-polish `12–22–0`!), `50K/66D (SD = 8)` vs `58K/72D (SD = 22)` — **self-deaths cut `-63.6%` (`8` vs `22`)** and **`m4 sec 87` falldeaths cut `-75%` (`2` vs `8`)**!
- **By Side**: **Dark `10–5–3`** (`24K/27D SD=5`), **Light `5–8–3`** (`26K/39D SD=3`, up from pre-polish `3–13–0`, incl. `m4` Light `3–2–0`).
- **Real-time `1×` (`2/2`)**: **`v147` SWEPT `2–0–0`** (`r1-m4-ff-guns` **`1–0–0`** `2/1 SD=0` vs `1/3 SD=1`, `70/70` nav, `run 58.5%` vs `44.1%`; `r1-m10-ff-guns` **`1–0–0`** `2/1 SD=0` vs `1/2 SD=0`, `41/42` nav, `spd 87.8%`).

| Map (`M`) | `v147` W–L–D (`pre→final`, `D`/`L`) | `v147` K/D (SD) | `v146` K/D (SD) | Run% (`v147` vs `v146`) | Diag% | Spd% FF | Conf (`v147` vs `v146`) | FJ (`ctrl/tap/tr/cap`) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`m4.jkl` (`11`)** | **`6–4–1`** (`7–4→6–4–1`, `3–2–1`/`3–2–0`) | `11/20 (5)` | `15/25 (14)` | **`43.8%` vs `41.8%`** | **`35.3%` vs `31.1%`** | `78–91%` vs `88–90%` | **`50` vs `61`** | `14/0/0/5` |
| **`m10.jkl` (`11`)** | `4–7–0` (`3–8→4–7–0`, `3–3–0`/`1–4–0`) | `25/28 (0)` | `28/26 (1)` | **`63.2%` vs `58.2%`** | **`54.1%` vs `48.7%`** | **`82–88%` vs `80–92%`** | `16` vs `14` | `57/2/2/89` |
| **`m_boss15.jkl` (`6`)** | **`2–1–3`** (`1–5→2–1–3`, `2–0–1`/`0–1–2`) | `6/7 (1)` | `6/7 (1)` | `35.5%` vs `49.1%` | `32.1%` vs `44.0%` | `92.1%` vs `92.9%` | `16` vs `4` | `1/0/0/0` |
| **`jhs.jkl` (`6`)** | **`3–1–2`** (`1–5→3–1–2`, `2–0–1`/`1–1–1`) | **`8/11 (2)`** | `9/14 (6)` | **`67.9%` vs `66.4%`** | **`64.2%` vs `63.4%`** | `65.6%` vs `78.0%` | `39` vs `11` | `9/1/1/107` |

- **Ceiling-safe Force Jump exact 1:1 proof**: `fj_ctrl (>= 0.15s) = 81`, `fj_cap = 201` overhead caps (`m4: 5, m10: 89, jhs: 107`), **`fj_tap (< 0.15s) = 3` (`[0.06, 0.06, 0.06]`) == `fj_tr = 3` (`MATCH=True`)** (`0` unintended `< 0.15s` ceiling-bonk taps and `0` ceiling-bonk deaths).
- **Nav & Safety**: `m4` `70/70` (`10/11`, `1` `67/70` `sec 134` railcharges `anch=1`), `m10` `41/42` (`10/11`, `1` `40/42`), **`m_boss15` `16/16` (`6/6`)**, **`jhs` `89–90/115` (`6/6`)**, **`0` Sabers mines** (`10/10` Sabers matches), **`0` `BOT_BREAK` explosive shots**, **`0` dry-duck** (`1` single underwater-tunnel `sec 57` sample on `m10`), **`34/34` V3 `ready`**.
- **Terminator telemetry**: `sg = 21`, `lg = 62`, `bl = 17`, `r_flr = 12`, `s_spl = 64`, `c_spl = 35`, `r_stk = 13`, `ev_st = 1350`, `ev_j = 11`, `kt_j = 4`, `kt_sh = 12`, `pre = 10`, `s_bt = 207`, `rsp = 9`, `fj_cap = 201`, `fj_tr = 3`.

### Track D — Stock CTF Confirmation: `c1`, `c2`, `c3` (`ctf-auditor`, `6/6` Final PASS + `18/18` Pre-Polish PASS)

Final 6-match CTF confirmation of `v147+V3` (`6c693d77…`) + `2×600s` `1×` `c3` H2H vs frozen `v146+V3` (`d786a302…`; `/root/adjoin-mega-runs/v147-verify/ctf-final/summary.json`):

| Match | Rate / Dur | Caps R/G | Score R/G | `2v0` | Join s (`D`/`L`) | Nav (`T1` / `T2`) | Lifts | Conf (`D`/`L`) | DeadEnd | LTO | Drown / StartFall | Dry Duck | Run% / Spd% (`v147`) | Max Dwell |
| --- | --- | ---: | ---: | ---: | --- | --- | ---: | --- | ---: | ---: | ---: | ---: | --- | --- |
| `c1` `1×` ff-guns | `1.000×` / `60s` | `1/0` | `21–3` | `0` | `3.09 / 5.34` | `85/90` / `85/90` | `1` | `0 / 3` | `0` | `0` | `0 / 0` | `0` | `65.9% / 98.5%`, `59.1% / 96.5%` | `7.1s` (`s52`) |
| `c2` `r0` ff-guns | `r0` / `300s` | `3/2` | `65–47` | `0` | `7.99 / 11.05` | **`129/133` / `129/133`** | **`6/6`** | `2 / 0` | **`0`** | `0` | `0 / 0` | `0` | `55.4% / 86.2%`, `50.3% / 85.9%` | `20.2s` (`s217`) |
| `c3` `r0` ff-guns | `r0` / `300s` | `0/0` | `3–0` | `0` | `7.79 / 15.54` | **`146/161` / `146/161`** | `14` | `27 / 6` | `19` | `2` | **`0 / 0`** | `0` | `15.9–47.7% / 68–87%` | `139.1s` (`s529`) |
| `c3` `r0` ff-sabers | `r0` / `300s` | `0/0` | `0–1` | `0` | `16.97 / 9.62` | **`146/161` / `146/161`** | `14` | `16 / 13` | `6` | `0` | **`0 / 0`** | `0` | `21.4–26.3% / 47–63%` | `79.4s` (`s700`) |
| `c3` `1×` H2H `m0` (`v147`R vs `v146`G) | `0.998×` / `600s` | `0/1` | `1–22` (`v146`) | `0` | `9.01 / 11.25` | **`146/161` / `146/161`** | `14` | `17 / 17` | `35/5` | `0` | **`0 / 0`** | `0` | `33.2% / 67.4%` (`K/D 1/1` vs `1/1`) | `157.9s` (`s380`) |
| `c3` `1×` H2H `m1` (`v146`R vs `v147`G) | `0.999×` / `600s` | **`0/1`** | **`11–27` (`v147`)** | `0` | `13.70 / 14.93` | **`146/161` / `146/161`** | `14` | `4 / 16` | `18/11` | `2` | **`0 / 0`** | `0` | `35.5% / 62.3%` (`K/D 3/4` vs `4/3`) | `96.1s` (`s380`) |

- **`c1` fast joins (`3.09s`/`5.34s`, `0` `2v0`, `1/0` cap)**, **`c2` `6/6` lifts & `129/133` both teams (`0` DeadEnd)**, **`c3` `146/161` both teams across all 4 matches with `0` drownings & `0` start-room falls**, and **`c3` `2×600s` `1×` H2H split `1–1–0`** (`v147` Gold won `m1` **`27–11`** with a live capture + 2 additional Red Flag steals).
- **Ceiling-safe Force Jump & integrity**: **`fj_ctrl (>= 0.15s) = 24`**, **`fj_cap = 3`**, **`fj_tap (< 0.15s) = 0 == fj_tr = 0`**, **`0` dry-duck**, **`0` Sabers mines**, **`0` Score Limit tamperings**, **`12/12` V3 `ready`**, Terminator active (`sg = 17`, `lg = 14`, `bl = 8`, `evade_steps = 106`, `saber_baits = 40`).

### Stage 2 — Bit-Exact JKWeb WASM Parity & Live Headless Chromium WebGL

Two independent Emscripten `6.0.12` builds (`web_bots/candidate/build_unified_v147.py`) produced bit-exact `jkBot.c.o`, `jkGUIMultiplayer.c.o`, `openjkdf2.wasm` (`63db30b7…`, `4,288,804` B), and `openjkdf2.js` (`d12606f3…`, `573,024` B). Live headless Chromium WebGL verification passed with **`0` console/page/WASM/WebGL errors** and **`0` nav discards**:

- **Final `jkweb-v147-verified` (`63db30b7…`)**: **`m4.jkl` (Bespin)** `rc = 0`, **`70/70` reachable items** both seats; **`m10.jkl` (Canyon Oasis)** `rc = 0`, **`41/42` reachable items** both seats; `0` page/console/WebGL errors.
- *(Pre-polish `v147` WASM also passed all `4/4` `60s` WebGL maps: `m4` `70/70`, `m10` `41/42`, `jhs` `114/115` anchored / `90/115` reachable live `2–0`, and `c3` `152/161` anchored with both teams joined and routing.)*

### Stage 3 — Repository & Standalone Test Suites

- **Native C standalone suites (`v147-src`)**: **`6/6` PASS** (`run_force_jump_ceiling_tests.py`, `run_bot_loadout_tests.py` 54 combos, `run_bot_brain_model_tests.py`, `run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`).
- **JKWeb C standalone suites (`jkweb-v147-src`)**: **`6/6` PASS** (`run_force_jump_ceiling_tests.py`, `run_bot_loadout_tests.py`, `run_bot_brain_model_tests.py`, `run_candidate_footing_tests.py`, `run_jhs_landing_tests.py`, `run_supported_ramp_tests.py`).
- **Python harness, packaging & CI suites**:
  - `native/tests/test_red_tactics_v2.py` (bit-exact C-vs-Python V2/V3 parity): **`1/1` PASS**.
  - `tests/test_candidate_harness.py` (with `ADJOIN_CANDIDATE_BUILD=/root/adjoin-mega-runs/v147-build`), `tests/test_release_packaging.py`, and `tests/test_platform_releases.py`: **`28/28` PASS** (`2` skipped: PowerShell not installed on Linux).
  - PR CI Python suite (`tests.test_bots` through `tests.test_shallow_wading`, 13 modules): **`169/169` PASS** (`3` skipped).
  - Full `unittest discover -s tests`: **`724/725` PASS** (`11` skipped; only the pre-existing upstream `test_navigation_candidate.py` receipt mismatch noted below).
- **Node.js suites**: **`4/4` files (`35/35` tests) PASS** (`test_web_bot_client.js`, `test_panel_ui.js`, `test_spectator_ui.js`, `test_spectator_geometry_ui.js`).
- **Release manifest & checksums**: `python3 scripts/build_release.py --check` PASS (`978` managed files) and `sha256sum -c SHA256SUMS --quiet` **`979/979` (`100%`) PASS**.

## Honest Caveats & Future Follow-Ups

- **Residual `3` FF-ON (`0x100`) Guns crossfire/delayed-RailDet TKs in 10-match 2v2 TDM**: All `3` occurred on `m10` with `target_team = enemy` (`2` Bryar crossfire in `ff-guns`, `1` delayed RailDet in `nf-guns`), with **`0` TKs on `m2`/`m4`/`m5`**, **`0` in `0x102` FF-OFF**, **`0` in Sabers**, and **`0` mine/thermal/trap/Force TKs**.
- **2v2 TDM `m4` `ff-sabers` pit/reactor suicides (`5` in 1 match) & small-sample H2H variance**: In `tdm-final`, `2v2_m4_ff-sabers_0x100` recorded `5` Bespin pit/reactor suicides (vs `0` in `#118`); in `mp2-final`, `r0-m10-ff-guns` went `0–4–0` despite higher `run%`/`diag%`/`spd%` and `0` SDs, and `r0-jhs-ff-guns` logged higher confinement (`35` vs `9`) while still tying `1–1–2`; in `mp1-final`, `m_boss17` included one `0–5` Dark game (Light drew `3–3`) and `m2` had `3` `sec 79` pit falls (`1` NF, `2` FF).
- **Pre-existing non-blocking `c3` `sec 380` `thing=22` lift-shaft dwell**: Unchanged from `v146` (`157.9s` / `96.1s` in `1×` `600s` `c3` H2H), alongside stock map physics reachability ceilings (`m10` `item 48`, `m5` 4 antigrav-tube weapons, `c3` NF `team=2` `73/161`).
- **Pre-existing upstream receipt mismatch & `stock_navigation_replay`**: `tests/test_navigation_candidate.py` remains untouched on `feat/terminator-v147` and fails only because upstream `origin/main` updated `web_bots/BUILD.json` without updating `qa/navigation-candidate-source.json` (unchanged since `v142`–`v146`); `stock_navigation_replay` remains stock-only (`red_transfer.inc` include path).
