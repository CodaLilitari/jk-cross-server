# Candidate v173 · Native JKZone SBX close combat

The Linux JKZone client now estimates horizontal closing speed against a long saber when wielding Boc duals or a Maul staff. It can retreat while holding range, step inside and use a stationary hook kick through the normal evasion key. It checks the enemy, allies, nearby opponents, direction, navigation hazards, active attacks, Grip and cooldowns. Remote actor health can read zero while enemy eligibility still passes. The new kick uses the engine's eligibility checks including the death flags. The blade guard also considers both active ends when Boc faces Maul and when Kyle Long faces Maul or Boc.

Only the native JKZone client changed. The v0.8.0 release, GNS and JKWeb clients retain their earlier versions.

## Private native tests

[Per-game scores](../qa/sbx-v173.csv) include 160 final games and 44 earlier comparison games across m_boss15 and m_boss17. Each comparison balances both host roles. Scores use credited kills and all deaths, including falls. T800 used red Boc duals, Lilitari a red Maul staff. Both faced a green Kyle long saber in the first four comparisons.

| Bot and opponent | Earlier Predict | v173 | v173 K/D | Games per version, earlier / v173 |
|---|---:|---:|---:|---:|
| T800 vs Pressure Jan | 11–21 | 95–38 | 2.50 | 8 / 20 |
| Lilitari vs Pressure Jan | 12–18 | 80–39 | 2.05 | 8 / 20 |
| T800 vs v171 Jan | 23–20 | 55–32 | 1.72 | 12 / 12 |
| Lilitari vs v171 Jan | 39–22 | 58–27 | 2.15 | 16 / 12 |
| T800 vs six other styles | 49–46 | 56–50 | 1.12 | 24 / 24 |
| Lilitari vs six other styles | 48–48 | 49–42 | 1.17 | 24 / 24 |

The four-minute Long games ran with autonomous inputs. Both bots exceeded parity against Pressure in every map and host grouping. Standing hook activations rose from 7.8 to 42.6 per game for T800 and 7.4 to 32.1 for Lilitari. The 650 ms evasion cooldown records an activation, which can still miss.

The 96 two-minute games in scother interleave Predict and v173 against v171 Jan with Kyle single, Boc dual, Academy dual, reverse dual, Maul staff and Sariss staff. No new Long hook requests appeared there. Four games per style per version give noisy scores. Some individual averages fell, including T800 against Academy. Independent games cannot rule out small regressions.

All final games passed 60 Hz control, 150 Hz physics, delivery and loadout checks. Two short local paced checks used the actual packaged executable on both sides and recorded 60.00–60.14 simulation frames per second with no sampled frame over 33 ms. These checks do not measure public latency or rendered FPS. See [hashes and cadence](../native/jkzone-mots-fixes-v173-build.json).

## Reproduce

Use the [v172 build order](CANDIDATE_V172.md) starting at engine commit 12d43b064e28f1ffd49d8fc50b63420145726b56. Retain a separate v171 src/AI copy for original Jan. After applying the v172 delta, save a v172 copy for each reference. From the v172 engine root with ARENA set to this checkout, run the following commands.

~~~bash
git apply "$ARENA/native/candidate/jkzone-v172-to-v173.patch"
python3 "$ARENA/qa/sbx-v173/test_entry.py" src/AI
python3 "$ARENA/qa/sbx-v173/test_guard.py" src/AI
python3 -B scripts/sbx_training/check.py
python3 -B scripts/sbx_training/check_metrics.py
(cd scripts/sbx_training && python3 -B -m unittest test_drills test_learn_drills test_roster)
~~~

For the frozen opponents and controls, apply [Pressure](../qa/sbx-v173/pressure.patch) and [Predict](../qa/sbx-v173/predict.patch) independently to separate v172 copies. Neither goes on top of v173. Use scripts/sbx_training/README.md and build.py with --candidate-ai for each version and --control-ai for v171. Keep work outside Git and supply your own game and mod data. The CSV uses spready for v173, base for v171, range for Pressure and edge for Predict. The first practice slot is called lily even for T800. Supply revised for the tested client and control for the specified opponent. In scother the original slot holds the Predict binary with the updated pose cache. No tactics model or score cap was used.

The [relink archive](../native/jkzone-relink-linux-x86_64.tar.gz) includes application objects, the revised controller, libsmacker sources and relink.py. The original-object relink with the Ubuntu 24.04 libraries reproduced the shipped binary byte for byte. Rebuilding libsmacker and relinking also passed. The [v172 build receipt](../native/jkzone-mots-fixes-v172-build.json) describes files at b10ea7e.
