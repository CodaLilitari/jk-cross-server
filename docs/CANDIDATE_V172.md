# Candidate v172 · Native JKZone long-saber combat

19 December 2026 · Linux x86-64 development build

The native JKZone client adjusts its guard, movement and Force reserve when Boc duals or a Maul staff face a long blade in SBX. Stock GNS, JKWeb and the 0.8.0 release remain on [v171](CANDIDATE_V171.md).

## Combat changes

The contact point can be near the shoulder even when the tip has already passed the defender. The bot estimates the approaching segment from the most recent visible grip and blade pose. It checks the pose against the current tip, blends the guard toward the estimated contact point and retains its normal turn limits.

On safe ground the bot circles at Grip range, approaching beyond 0.92 game units and stepping away inside 0.78. Committed moves, routes and existing grips retain priority. Eligible bots save mana for Grip before optional throws, pushes and distant Destruction. Urgent ringouts take precedence. Saber reach, blocking rules and damage are unchanged.

## Private autonomous matches

The [200-game record](../qa/sbx-v172.csv) includes the following four-minute games against a frozen v171 green Kyle long-saber Jan Ors. Both maps (JK1MP m_boss15 and m_boss17) and both host roles had equal representation. K/D divides total credited kills by all deaths. Every match used two independent native clients through the private accelerated runner.

| Bot | v171 baseline, 4 games | v172 initial, 12 games | v172 confirmation, 20 games | v172 combined |
| --- | ---: | ---: | ---: | ---: |
| T800, red Boc duals | 8–24 | 30–24 | 47–33 | 77–57 (1.35) |
| Lilitari, red Maul staff | 7–16 | 27–19 | 43–36 | 70–55 (1.27) |

The incoming contact share outside guard went from 33.0% to 16.7% for T800 and from 36.2% to 16.4% for Lilitari. The small baseline limits comparisons. Lilitari still lost 13–18 when hosting m_boss15 across both sets. The 64 scored games delivered 60 control updates and 150 physics steps per simulated second without stale blade poses or early presses.

The separate audit counted guard, movement and reserve decisions. All three activated in all eight positive controls against Long. None activated in 48 games against Kyle single, Boc, reverse dual, Academy dual, Maul staff or Sariss staff. Independent scores fluctuate. In 12 games per version against Maul staff, T800 went from 32–50 to 34–56, Lilitari from 38–46 to 44–41. These samples do not establish equal K/D across all opponents.

Short paced loopback checks of the packaged executable recorded 60.00–60.13 simulation frames per second with no sampled frame over 33 ms. See [build receipt and samples](../native/jkzone-mots-fixes-v172-build.json). These checks did not measure public latency or rendered graphics FPS.

## Source and retesting

Start with a clean [OpenJKDF2-MotS-Fixes](https://github.com/CodaLilitari/OpenJKDF2-MotS-Fixes) tree at 12d43b064e28f1ffd49d8fc50b63420145726b56. Set ARENA to this checkout's absolute path and V171 to an empty external scratch path. Run from the engine root.

~~~bash
set -eu
git apply "$ARENA/native/candidate/bot-jkzone-mots-fixes-v171.patch"
mkdir -p "$V171/src"
cp -r src/AI "$V171/src/"
git apply "$ARENA/native/candidate/jkzone-v171-to-v172.patch"
python3 -B scripts/sbx_training/check.py
python3 -B scripts/sbx_training/check_metrics.py
(cd scripts/sbx_training && python3 -B -m unittest test_drills test_learn_drills test_roster)
~~~

Follow scripts/sbx_training/README.md in the patched tree for build requirements and the private comparison. Use the saved v171 AI as control. Keep Jan on control for each comparison. The drill and telemetry overlays are compiled separately from the regular game. Supply your own legal game and SBX data.

The [relink bundle](../native/jkzone-relink-linux-x86_64.tar.gz) includes the revised controller object, application objects, libsmacker source, license and relink script. Extract in external scratch space. Use python3 relink.py to rebuild libsmacker and link against local libraries. For the packaged link use the original objects and the Ubuntu 24.04 library directory as described in the script. The previous JKZone executable and corresponding relink archive remain available at tag v0.8.0.
