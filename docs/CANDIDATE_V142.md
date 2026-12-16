# Candidate v142 lane (Unified JHS Secrets/Cannon/Nav + C3 CTF + JKWeb WASM Parity)

Candidate `v142` extends the opt-in hash-pinned `v140` candidate lane (`docs/CANDIDATE_V140.md`) by unifying:

1. **Dynamic 1× wall-clock deadline (`native_force_observation.py`, `train_matches.py`)**: replaces the hardcoded `172s` `overall_deadline` with `default_wall_deadline(duration, pace_rate)` plus `--wall-deadline`, preserving `172s` for legacy `<= 75s` runs, keeping `rate 0` tight (`max(172, duration // 4 + 97)`), and unblocking real-time `1×` long-duration matches (such as 420–600s C3 CTF).
2. **Jedi's High School (JHS) autonomous navigation, roof traversal, secret areas & traps**:
   - Unified `Bot_FloorProbe` / canonical 8-arg `Bot_StandingFloor` merging `shallow-wading`, `supported-ramp` (`RAYCAST_10` uphill-chute verification), and standable static fixtures (`FALLDEATH` bridges/platforms) while keeping `run_jhs_landing_tests.py` and `run_candidate_footing_tests.py` passing.
   - Built-in `jkBotRouteHints.inc` (JHS sector 5→7 bridge exit, lip landing, and `Platform_Recover`), shelf-lift dismount in `jkBot_ObserveItemTouch`, close-range saber tracking (`saber-combat.patch` parity), and small-step lip hopping (`0.065–0.25` vertical lips like the `0.09` secret alcove step into `SEC 133` and `0.095` broken window sills).
   - Generalized autonomous breakable adjoins (`00_SLASHGRATE.COG` grates cut with heavy saber `FIRE2`; `00_BREAKINGGLASS.COG` glass broken with primary fire/saber) in `jkBotTraps.inc` / `jkBotNavigate.inc`:
     - Allows lift-node endpoints (`grate 868/327` → roof lift `thing 11`).
     - Adds torso-height frame clearance + walkable anchor-node probing for raised-sill windows (`glass 250/301`, `252/295` → exterior balcony `SEC 19`).
     - Supports horizontal floor/ceiling breakables (`attic floor grate 401/575` → secret attic `SEC 56–58`, and `ceiling shaft grate 1360/1276` with jump-slash reach).
   - Generalized thing-activated traps (`jkBotTraps.inc`):
     - `BOT_TRAP_MANUAL_TURRET` (`TURRET.COG` — e.g. JHS hidden concussion cannon `m2boxturret` `thing 134` behind one-way walk-through wall `s=293` in `SEC 133`): computes a verified activation-ray stand point behind the muzzle (`Bot_TrapStandThing`), routes into the hidden alcove when an opponent enters the hallway firing cone with clear LOS, and fires multi-volley bursts of twin auto-aiming `+concbullet` bolts down the West Hallway.
     - `BOT_TRAP_CONSOLE` (`DETROLL-*.COG` — e.g. JHS remote ambush consoles `56/57/58/114` in upstairs control room `SEC 52` and `177` in `SEC 133`): verifies world-floor stand points (`fix < 0`), respects COG `delay` cooldowns, and activates consoles remotely when opponents enter their target rooms (`SEC 33`, `99`, `146`, `199`, `52`).
     - `Bot_TrapThing` prevents accidental blind activation of trap consoles/turrets during normal movement/recovery.
   - Generalized 2-frame COG `"elevator"` discovery in `Bot_AddLiftNodes` (discovers JHS diagonal `trooptran` thing 9 under `SPEEDER.COG`), diagonal ride-forward & lip-hop dismount, and immediate bailout (`event=uncallable`) when waiting at an enter-only `SPEEDER.COG` top stop with zero call buttons/plates/thresholds (eliminating the JHS roof lift-11 stall).
   - Scoped `Bot_GuardGround` raised-shaft exclusion so bots freely enter and exit pass-through shaft alcoves (such as JHS secret armory `SEC 197` → `SEC 76` when lift 65 is parked overhead) while still avoiding recessed elevator pits (`> 0.09` deep) and descending decks.
3. **C3 CTF return-leg & airlock fixes**:
   - `Bot_BindLifts` binds `C3_MTRIGELEV.COG` `plate0..plate3` floor pressure plates and `cross0..cross3` threshold adjoins.
   - `Bot_LiftTrigger` triggers pressure plates outside the shaft footprint (preferring an adjacent non-current plate, or exiting the actual polygon bounding box of large `0.77`-unit plates like sectors 505/513/529 before re-entering), eliminating `sec 505 / 513 / 386` stalls.
   - `Bot_LiftMove` preserves `nav.liftStep` across waypoint changes (eliminating `step-dropped`), waits past `C3_MTRIGELEV.COG`'s `delay=3.0s` return timer at `frame 1` before stepping off, and supports `step-off-plate` re-triggering when stuck riding at `frame 0` on buttonless plate lifts (e.g. thing 30 in sector 793).
   - `Bot_InLiftPit` excludes recessed vertical elevator pits (C3 sectors 380 / 530) from non-item floor nodes; `Bot_LiftExitShaft` provides pit jump-out recovery.
   - `Bot_Move` closes the final step to closed sliding/airlock doors (`C3_SASCOLORED.COG` / `00_DOOR.COG`) when `SectorAdjoins(..., 0)` stops `Bot_SafeDirection` short of `sithPlayerActions_Activate` reach, eliminating the 450-second C3 sector 605 Gold airlock trap.
4. **Opt-in `RED_TACTICS_V2` multi-head tactical policy (`native/red_tactics_v2.inc`)**: see [`docs/TACTICS_V2.md`](TACTICS_V2.md). Backwards-compatible with `RED_NEURAL_V1`; zero behavioral drift when `ADJOIN_TACTICS_MODEL` is unset.
5. **JKWeb WASM parity port (`web_bots/candidate/unified-v142.patch`, `web_bots/candidate/build_unified_v142.py`)**: ports the verified navigation, JHS secrets/cannon/consoles/breakables, diagonal-transporter, airlock, and C3 lift upgrades cleanly onto the packaged JKWeb stack + `c3-door-access.patch` without breaking the shipped `web_bots/BUILD.json` manifest, verified bit-for-bit on Emscripten `6.0.12` and live in headless Chromium.

## Frozen Build & Reproducibility Pins

| Artifact | SHA-256 |
| --- | --- |
| `native/candidate/candidate-v142.patch` | `6e9a69768cce0dac871cefa33032c9b6055fe0208e8f579a4be2f550c597a5ab` |
| `native/red_tactics_v2.inc` | `95c83fafd2d1c4d5ee09928761bf268d0962d0a5dc73f1753736d6ca51f23d31` |
| Native `v142` `jk-bot-client` (`native/red-candidate-build.json`) | `c11462830e2d00c77b71635613bc579c9f3a1446e37df1b2f19799885f44268d` |
| `web_bots/candidate/unified-v142.patch` | `6ee27c3d3cce746f0394ab7a89a52610866c41c6122c6037cbb27d1e1fb79a32` |
| JKWeb WASM `openjkdf2.wasm` (Emscripten 6.0.12, bit-exact across 2 independent builds) | `b2adb3e35402444649696cdd9f11b102c48e53c1ba5020af4cd227c6d2f60552` (`4,153,430` B) |
| JKWeb WASM `openjkdf2.js` (Emscripten 6.0.12, bit-exact) | `71dca0bf33dc482abd70b75067af286c29f9d27bc6776c132e3ff24790dc5d31` (`573,024` B) |

## Measured Verification Evidence (2026-11-28)

All native counts come from `live_join_and_loadout_verified` receipts in unique external output directories under `/root/adjoin-mega-runs/` using owned game files pinned by SHA-256 (`c3.jkl` `b4d80459…`, `jhs.jkl` `90e2641a…`, `jhs.gob` `a62c9478…`, `m_boss15.jkl` `1f8502de…`, `m4.jkl` `150eda1c…`, `m5.jkl` `61713ac7…`, `nar-drill.gob` `33f91472…`).

| Suite | Pace / Duration | Verified | Key Measured Outcomes |
| --- | --- | ---: | --- |
| **C3 CTF Real-Time `1×` Capture Proof** (`c1146283…`, `qual-1x-c3-600-x4`) | `rate 1`, 600 s | `4/4` | `wall=626.2–626.5s`, clocks `0.9997–1.0000×`; **3 live real-time `1×` flag captures** (`+15` pts each) across 3 of 4 matches (**Red + Gold both captured**: `match-0000` Red at `267.7s` `R18–G2`, `match-0001` Gold at `588.5s` `R5–G25`, `match-0002` Gold at `160.0s` `R12–G34`, `match-0003` contested `R15–G14`); `67–101` distinct sectors; **zero `step-dropped`**. |
| **C3 CTF Pooled Fast Sweep** (`v142` `600s × 30`) | `rate 0`, 600 s | `29/30` | **14 captures** across 13 matches (Red + Gold both captured; 1 mid-match ejection under concurrent Emscripten load). Zero `step-dropped`, zero `sec 605` airlock traps, zero `sec 380/386` stalls. |
| **Original JHS 4-Cell Coverage + Secrets/Cannon** (`c1146283…`, FFA/TDM × guns/sabers × NF/FF) | `rate 0`, 180 s | `8/8` | 100% verified across all 4 cells (vs `0/2` on `v140` stuck in sector 5). **All 6/6 JHS traps bound (`usable=1`)**: `4` live hallway concussion cannon volleys (`manual_turret` `thing 134` in `SEC 133`, `226` nav ticks in `SEC 133` + `63` in hallway `SEC 24`) and `3` live remote console ambushes (`SEC 52`, `264` nav ticks). **7/8 breakables bound & 5 opened live**: roof lift grate `868/327` (`3×`), thin-sill glass `250/301` (`2×`) & `252/295` (`4×`, `266` ticks on balcony `SEC 19`), horizontal attic floor grate `401/575` (`2×`, `92` ticks in secret attic `SEC 56–58`), and overhead ceiling shaft grate `1360/1276` via jump-slash (`1×`); plus `644` ticks on the roof (`SEC 0`) and `78` in secret armory `SEC 197`. |
| **Live Headless Chromium JKWeb WASM Playback** (`b2adb3e3…` over pinned loopback relay) | Real-time Chromium WebGL | `2/2` | **JHS (`90s`, `lily` + `red`, `ff-guns`)**: hosted in `4.9s`, `Darth_Lilitari` `3–2` kills (`9` sectors incl. `SEC 197` & `SEC 199`), `Bot_Red` `1–3` kills; all 6 traps (`manual_turret` + 5 consoles) & 7 breakables bound inside Chromium WASM. **C3 CTF (`120s`, `lily` + `red`, `ff-guns`)**: hosted in `1.4s`, opposing Red/Gold teams joined, `2,871` nav nodes & all 14 lifts (incl. `C3_MTRIGELEV` plates/crosses) bound; full 3D WebGL screenshots verified. |
| **Stock Regression Gate** (BGJ FF sabers, Bespin guns FF, BoD guns FF) | `rate 0`, 180 s | `12/12` | BGJ: 21 kills, 18 runjump/surge events; Bespin: 16 kills, 13 runjump events; BoD: 16 kills, 8 runjump events. |
| **Nar Drill V4 NF-Guns Verification** (`7e88e16d…` on `v140` baseline) | `rate 0`, 90 s | `8/8` | V4 beat teacher `5W–2L–1D` (`11–7` kills) across `2,766` live `BOT_DUEL` decisions. |
| **Native C Standalone Suites** (`v142-src`) | Host `cc` | `5/5` | `run_jhs_landing_tests.py` (unmodified), `run_candidate_footing_tests.py`, `run_supported_ramp_tests.py`, `run_bot_brain_model_tests.py`, `run_bot_loadout_tests.py` (54 combos) — all PASS. |

### Honest Scope & Remaining Edge Cases

- **JHS slanted roof skylight `501/505`**: 7 of 8 JHS breakable adjoins bind (`gates=1..2`) and open live (including thin-sill glass `250/301` & `252/295`, horizontal attic grate `401/575`, and ceiling shaft grate `1360/1276`). Only the slanted chute skylight `501/505` (`SEC 48 → SEC 49`) still reports `gates=0` because `SEC 49` slopes diagonally (`x=[-6.87,-6.55]` at top to `x=[-7.08,-6.75]` at bottom) so a straight vertical downward floor ray from the face center hits the slanted wall rather than a horizontal floor.
- **Pre-existing upstream receipt mismatch**: `tests/test_navigation_candidate.py` fails on `origin/main` because upstream commit `67666f4` updated `web_bots/BUILD.json` without updating `qa/navigation-candidate-source.json` (intentionally left untouched outside PR #2's scope).
