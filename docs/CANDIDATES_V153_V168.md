# Candidates v153 to v168

Candidates v140 to v152 each have a record of their own, from [`CANDIDATE_V140.md`](CANDIDATE_V140.md) to [`CANDIDATE_V152.md`](CANDIDATE_V152.md). No record was written for the sixteen candidates after v152. This page fills that gap from the repository's own history: the commit messages, the [changelog](../CHANGELOG.md), and the patches and receipts in the tree.

It was compiled on 7 December 2026 for release 0.7.5. **Nothing here was re-run.** Where a result is quoted, it is what the commit message states. No match receipt or log was committed for any of these candidates, so those results cannot be checked from the repository. Where a commit message carries no result, the entry says so.

## Summary

| Candidate | Commit | Date | First release | Change |
|---|---|---|---|---|
| v153 | `a5d1abd` | 2026-11-30 | 0.7.0 | Crate-top headroom, low-ceiling crouch, step-off escape from static fixtures; spectator bridge for custom-map rooms |
| v154 | `1090d18` | 2026-11-30 | 0.7.0 | Saber joint-matrix tick for joining seats, elevator call and edge fixes, catwalk sprint, anti-saber aim |
| v155 | `1eaa6ef` | 2026-12-01 | 0.7.0 | Momentum Force Speed with regular-jump priority, alcove wall-arrest, high-ground control, dead-host guard |
| v156 | `f92f835` to `a70cb63`, merged as `466d01d` | 2026-12-01 to 12-02 | 0.7.0 | Mysteries of the Sith support in the launchers and the engine |
| v157 | `ef705df`, `3661f51`, merged as `e9a22cf` | 2026-12-02 | 0.7.0 | Custom mod skins kept in MotS, map-rotation safety for joining seats, MotS companion skin packs, saber colours, personas |
| v158 | `54d4dba`, merged as `d20d673` | 2026-12-02 | 0.7.0 | MotS endurance, airlift, rib and lift safety, kill pace |
| v159 | `d6acf44`, merged as `beeda8f` | 2026-12-03 | 0.7.0 | Vertical navigation for custom CTF levels; JKWeb CTF support |
| v160 | `d492bf1` | 2026-12-03 | 0.7.0 | Narrow-portal, S-bend chicane and armory-exit navigation |
| v161 | `bfa2b93` | 2026-12-04 | 0.7.1 | Force-Jump splash kiting in gun fights, Force Speed pacing, water and cliff stall fixes |
| v162 | `5018797` | 2026-12-04 | 0.7.2 | Force Lightning held to its stock 1.50-unit range, with mid-hold cancel |
| v163 | `71630de` | 2026-12-04 | 0.7.3 | Lightning restricted, Pull before Grip against strong guns, Absorb guards, tighter Destruction, Seeing against known blinders |
| v164 | `9e730c4` | 2026-12-06 | 0.7.4 | Saber Battle X support, elite saber combat, Force Grip and heavy-slash changes, multi-mod support in `web_bots` |
| v165 | `b187b24` | 2026-12-06 | 0.7.5 | SBX ledge confidence, less jump spam, soft-landing Force Jump tap |
| v166 | `555e97e` | 2026-12-07 | 0.7.5 | SBX locomotion moved into `jkBotSbxLoco.inc`; shared geometry fixes |
| v167 | `d12f4e5` | 2026-12-07 | 0.7.5 | SBX pitch leveling, Academy twin-saber stance, varied twin-saber attacks, situational hook kicks |
| v168 | `e8eeb93` | 2026-12-07 | 0.7.5 | SBX void recovery by chained Force Jumps; Force Destruction for dark-side bots under SBX |

Two changes in this period were not candidates. `dd04b55` (2026-12-02) added the JKWeb CTF modes, the Red and Gold seat teams and mixed-case `TYPE 8` episode handling to the launchers. `94f9d69` (2026-12-06) rebased both engines onto current upstream; see [Engine synchronisation](#engine-synchronisation).

## What is in the tree for each candidate

| Candidate | Native patch in `native/candidate/` | Native receipt | JKWeb patch and builder in `web_bots/candidate/` | JKWeb receipt | Unit-test runner in `native/tests/` |
|---|---|---|---|---|---|
| v153 to v156 | `candidate-vNNN.patch` | none | `unified-vNNN.patch`, `build_unified_vNNN.py` | none | `run_vNNN_unit_tests.py` |
| v157 to v159 | `candidate-vNNN.patch` | none | as above | `unified-vNNN-wasm.json` | none of its own |
| v160 to v163 | `candidate-vNNN.patch` | `native/vNNN-stock-build.json` | as above | `unified-vNNN-wasm.json` | none of its own |
| v164 | `candidate-v164.patch` and `bot-competitive-v164.patch` | `native/v164-stock-build.json` | as above | `unified-v164-wasm.json` | `run_sbx_unit_tests.py` |
| v165 to v168 | `bot-competitive-vNNN.patch` | `native/vNNN-stock-build.json` | as above | `unified-vNNN-wasm.json` | `run_sbx_unit_tests.py` |

The native builder `native/build_red_candidate.py` and its receipt `native/red-candidate-build.json` stop at v164. For v165 to v168 the native client is recorded by its consolidated patch and `vNNN-stock-build.json` receipt only, and no builder script is committed. Every JKWeb candidate has its own builder.

The packaged engines are v168. The hash of `bin/bots-jkweb/openjkdf2.wasm` equals the one in `web_bots/candidate/unified-v168-wasm.json`, and the hash of `native/competitive-relink-linux-x86_64.tar.gz` equals `relink_tar_sha256` in `native/v168-stock-build.json`. Both were checked when this page was written.

## Candidates

### v153

Fixture tops with less than 0.220 units of overhead clearance are no longer used as nodes. The low-ceiling trigger rises from 0.195 to 0.215 units, so a 0.200-unit crate or beam top makes the bot duck while ordinary rooms do not. A bot standing on a static fixture may take a safe dry step-off of at most 0.55 units at once. The same commit lets a headless host publish a non-retail custom episode to JKWeb's spectator page.

Commit message: verified across 24 of 24 native and JKWeb C AI suites, including `run_v153_unit_tests.py`; 201 of 201 Python tests; 35 of 35 Node tests; and 8 of 8 live head-to-head and 600-second four-bot matches against the frozen v152.

### v154

Changes, in the commit's words: a joiner saber joint-matrix tick, elevator call and edge fixes, a catwalk sprint, and anti-saber aim.

Commit message: 26 of 26 C AI unit suites, 201 of 201 Python tests, 35 of 35 Node tests, a four-bot JKWeb live proof, and "12/12 H2H win vs frozen `v153` (33-20, +65% kills)".

### v155

Changes: Force Speed used for momentum with regular jumps preferred, wall-arrest in alcoves, high-ground control, and a guard against a dead host.

Commit message: 28 of 28 C AI unit suites; a "12-match side-swapped native H2H matrix (28/26 K/D vs 24/29, c1 CTF 7-4 caps, confinement -54.3%)"; and a 120-second four-bot loopback JKWeb proof.

### v156: Mysteries of the Sith

Eight commits. The launchers gained `--game mots`, the Personalities and Kill the Fool with the Ysalamiri modes, the MotS class specialists and persistent navigation memory for MotS maps. The engine gained a MotS loadout planner, hold-to-target Force powers, the four Personalities specialists, Kill the Fool rules, and fixes found in live MotS play. Later passes added competitive loadouts, bindings for a custom MotS CTF level, and Freezer fixes. [JKWeb MotS rooms](../web_bots/README.md#mysteries-of-the-sith-mots-rooms) · [native MotS launcher](../bots/README.md#standalone-launcher)

Commit messages: `8f6613c` states bit-identical native and WASM v156 builds and no change to JK1 behaviour. `1b323dc` states 7 of 7 suites in `run_v156_unit_tests.py`. `f92f835` adds 31 tests in `tests/test_web_bot_mots.py`. No match result is stated.

### v157 to v160

| Candidate | Change | Result in the commit message |
|---|---|---|
| v157 | Custom mod `.3do` and `.snd` skins kept in MotS; map rotation made safe for joining seats; MotS `.goo` companion skin packs; `--saber-colors`; expanded personas | Tests added to `tests/test_web_bot_mots.py` and `tests/test_web_bot_client.js`. No match result. |
| v158 | MotS endurance; airlift, rib and lift safety; kill pace | None. The commit has no body. |
| v159 | Vertical navigation for custom CTF levels: floor-chute team entry, keyed doors, dry-shaft drop protection | None. The commit has no body. |
| v160 | Centerline anchoring through narrow portals, guards for S-bends, floor hatches and arched tunnels, pickup cooldowns, long-ramp subdivision | None. The commit has no body. |

The [0.7.0 changelog entry](../CHANGELOG.md) describes these four together.

### v161 to v164

Each was promoted in a single commit without a body. The changelog entries for 0.7.1, 0.7.2, 0.7.3 and 0.7.4 are the only description. None states a test or match result.

v164 is the largest change in this period. It added Saber Battle X play, with detection of the mod, sabers-only rules, per-bot stance profiles, saber colours, SBX Force moves and ledge recovery. It also added multi-mod hosting and joining to `web_bots`. [Mods and Saber Battle X rooms](../web_bots/README.md#mods-and-saber-battle-x-rooms)

### Engine synchronisation

`94f9d69` rebased the JKWeb engine onto `tristamus/OpenJKDF2` `web-mp` at `2bc6a33b` (kit 265) and the native server and bot clients onto `shinyquagsire23/OpenJKDF2` at `b724b7f5`, and rebuilt v164 on both. The changelog lists the upstream changes pulled in and two native bot-parity fixes made during the rebase.

Commit message: no change to the AI sources on either engine ("0-byte AI drift"); 4 of 4 live interoperability checks against kit 265, covering JK1, reverse JK1, an SBX Dual Sabers cold mod download with spectating, and MotS; updated stock ground tests; audited and approved in two passes by a second model, named there as `gemini-4-carbon-high`.

### v165

A soft-landing controller taps Force Jump near the floor in place of the earlier high mid-air halt. A ceiling check ahead of flips and Force Jumps prevents ceiling collisions. Force Jump spam in flat-ground combat is removed. Under SBX the maximum drop the bot accepts rises to 4.85 units while the stock limit stays 1.70, and fall-death sectors keep their strict protection.

Commit message: audited and approved in two passes by `gemini-4-carbon-high`; no suicides across SBX soaks on `m10`, `m_boss15` and `jhs`; no navigation-graph difference on those three maps without SBX.

### v166

SBX locomotion moves into one module, `src/AI/jkBotSbxLoco.inc`. Geometry fixes shared by JK1, MotS and SBX: bridging of recessed door tracks, routing up thrust columns, centering under overhead lifts, and filtering of fast lift hops under low ceilings.

Commit message: audited and approved in two passes by `gemini-4-carbon-high`; "64/64 clean PvP kills, 0 suicides, 0 died" across `m5`, `m4`, `m_boss15` and `m_boss17`; 4 of 4 void survivals on `m_boss15`; no navigation-graph difference on `m10`, `m_boss15` and `jhs` without SBX.

### v167

The view pitch returns to level while roaming. The Academy twin-saber stance (`ky_ja.pup`) is supported, and the `dual` style rotates through Boc, Academy and reverse grip. Each twin stance has at least six different attacks. Standing hook kicks have five triggers and a 2.20-second cooldown.

Commit message: audited and approved by `gemini-4-carbon-high`; a second hilt present in all three twin stances; 14 hook kicks in a 45-second live check; no view pitch stuck at -80 degrees; 6 of 6 C unit suites and 22 of 22 Python and Node tests.

### v168

Over a void, the bot switches off mana-draining powers below 140 mana and chains Force Jumps to recover. Dark-side bots may use Force Destruction under SBX, with checks on range, blast radius, allies and Absorb.

Commit message: audited and approved by `gemini-4-carbon-high`. On `m_boss15` over 150 seconds, 12 of 13 void recoveries survived, with one environment death against 30 combat kills, and 7 of 7 Destruction casts without a self-kill. On `m10` over 120 seconds, no environment or self deaths against 28 combat kills, and 5 of 5 Destruction casts. 6 of 6 C unit suites and 35 of 35 Node tests.

## What these records do not include

- Match receipts, logs or recordings for v153 to v168. The `qa/` directory gained no file after v152.
- The auditor sign-off tables that the later individual records, such as v152, carry.
- Results against human players for any candidate.
- A re-run of the [map and ruleset coverage](MAP_PLAY_COVERAGE.md) or the [server qualification](QUALIFICATION.md) on the v168 engines.
