# Candidate v175 · Stock Jedi Knight combat and safer landings

This local Linux x86-64 JKZone client is based on Adjoin Arena v174 at 123b18ee7aa3c1267ee605dbcdca9d211a8449de. It uses the same movement speeds, inputs, damage, gravity, maps and game scripts. No test adapter, opponent-specific logic or map-name check is part of the shipped delta.

## What changed

* Nine of the previous duel build's ten self-frags in the original 285 openings were fatal falls on Battleground Jedi. A downward route marked as a jump could turn into a walk off a ledge without the health check used for a drop. The JK no-Force controller now checks both edges while planning and rechecks the descent before leaving the ground, with extra clearance for a wounded bot. Submerged destinations retain their own handling.
* The tenth was a wall hit at 2.64 health while moving at Force speed. An off-target walker at 5 health or below now checks whether the velocity into a nearby wall predicts lethal damage before braking. The check uses the surface normal so a glancing pass can continue.
* Elite stock NF sabers begin the heavy attack on approach. During recovery the bot can jump over a counterattack on open, dry ground, subject to cliff, ceiling, routing and timing checks.
* When there are supplies but no higher gun pickups, elite NF gun play keeps the Bryar out through more incoming fire, refines grounded leads and dodges based on the relative velocity of player and bolt. Emergency defense remains available. These combat choices now extend to team deathmatch. The SBX stance code is unchanged.

## Darth_Lilitari vs Inhuman Jerec

The baseline here is the previous local duel variant derived from v174. The following table reports Lily's wins, draws and losses and both players' net points. Rows overlap.

| P78 setting | Starts | Previous W/D/L | v175 W/D/L | Previous points | v175 points |
|---|---:|---:|---:|---:|---:|
| Canyon Oasis NF sabers | 80 | 31/16/33 | 57/11/12 | 266–278 | 312–192 |
| Canyon Oasis NF sabers, final set only | 25 | 12/4/9 | 18/2/5 | 87–79 | 95–60 |
| Battleground Jedi NF, combined | 285 | 203/52/30 | 241/37/7 | 1,427–1,050 | 1,520–950 |
| Battleground Jedi NF sabers | 80 | 53/12/15 | 75/4/1 | 537–433 | 585–330 |
| Battleground Jedi NF All Weapons | 125 | 86/26/13 | 101/19/5 | 514–373 | 553–373 |
| Battleground Jedi NF Guns Only | 80 | 64/14/2 | 65/14/1 | 376–244 | 382–247 |
| Force On | 60 | 48/7/5 | 48/7/5 | 321–176 | 321–176 |
| Force Mixed | 30 | 21/3/6 | 21/3/6 | 157–89 | 161–89 |
| All settings | 485 | 321/81/83 | 385/62/38 | 2,280–1,667 | 2,423–1,480 |

Each side played 485 accelerated native matches of 180 game seconds at 60 control samples per second. Each opening used the same seed, initial positions and settings for both builds. The experiment used [SM Sith Lord's Elite Arena generation 2, build 1](https://smsithlord.com/library/cogfactory-p78-elite-arena/) on stock JK1MP. Both lab clients used the same adapter for the P78 actor and blocked fire inputs from excluded weapon categories after respawns. The actor lacks the usual multiplayer weapon model cue. No disallowed fire inputs or out-of-category opponent samples were recorded. P78 All Weapons corresponds to Arena guns with the saber available. P78 Guns Only excludes the saber.

The original 285 and additional 100 openings were available during development. The final 100 were held back until the rules were fixed. In that last set the combined result rose from 64/19/17 to 78/15/7. Battleground Jedi NF All Weapons alone gave up one win for a draw, going from 17/6/2 (102–75) to 16/7/2 (103–78). No claim that every subset improved.

Lily's self-frags fell from 12 to zero overall. New fatal impact count was zero, including replays of the nine known falls. The older Canyon NF saber sample already had zero self-frags. The Canyon win gain cannot be attributed to eliminating falls there. Positions changed on 4,909,483 consecutive live samples versus 4,871,250 previously. This counts movement, not distance or top speed. All 60 Force On pairs had identical sampled score, health and position traces, including 17/3/0 and 92–41 in Force On All Weapons. The [paired records](../qa/duel-v175/jerec.csv) retain trace digests. Older excerpts without collision telemetry have empty impact fields.

### Measured movement

The final 100 no-Force starts and all 60 Force On starts were replayed with distance counters. All 320 replays matched their earlier score, health and position checkpoint hashes. The first two speed columns show horizontal distance per live second in game units. The last two include vertical movement. The counts omit respawns and death transitions. This comparison includes combat, routing, recoil and time spent stationary. It measures movement in these fights, not maximum sprint speed.

| Sample | Pairs | Previous XY | v175 XY | Change | Previous 3D | v175 3D |
|---|---:|---:|---:|---:|---:|---:|
| All measured | 160 | 0.9190 | 0.9213 | +0.26% | 1.0336 | 1.0386 |
| NF final set | 100 | 0.7151 | 0.7208 | +0.79% | 0.8146 | 0.8247 |
| Canyon NF sabers | 25 | 0.7769 | 0.8010 | +3.10% | 0.8631 | 0.8945 |
| Battleground NF sabers | 25 | 0.6921 | 0.6721 | -2.89% | 0.7874 | 0.7816 |
| Battleground NF All Weapons | 25 | 0.6923 | 0.7061 | +1.99% | 0.7959 | 0.8065 |
| Battleground NF Guns Only | 25 | 0.6981 | 0.7018 | +0.53% | 0.8110 | 0.8144 |
| Force On | 60 | 1.2542 | 1.2542 | +0.00% | 1.3937 | 1.3937 |

For each of the [movement records](../qa/duel-v175/movement.csv), divide the distance by live_pairs / 60 to obtain the mean speed. A second measure averages the in-engine horizontal velocity magnitude using sum_vxy / live_pairs.

## Regular v175 vs main v174

The two uninstrumented JKZone clients played stock JK1MP with SBX off and classic hit rules. Each network namespace had only loopback and a private mock lobby. Each 90-second scoring window began two seconds after readiness. The metric is the change in net points over the common window. Starting health, item state and spawns can be influenced by startup. Both clients ran simultaneously, so match timings can differ even with identical behavior.

Each combination of map, mode, size and roster ran twice. The builds traded seats, including host duty. Teams paired a light and a dark bot on each build with friendly fire off. The second series exchanged the two rosters between maps. Players included Lilitari, Jan, Yun, Boba, T800, Mara, Luke and Lilivane. See the [games](../qa/duel-v175/games.csv), [players](../qa/duel-v175/seats.csv) and [timing samples](../qa/duel-v175/cadence.csv). Main means v174 and challenger means v175.

Results use v175 first. W/D/L counts individual games. Each cell in the first four rows covers eight games.

| Mode | 1v1 W/D/L | 1v1 points | 2v2 W/D/L | 2v2 points |
|---|---:|---:|---:|---:|
| NF Sabers | 5/3/0 | 20–10 | 6/0/2 | 43–31 |
| FF Sabers | 5/0/3 | 15–14 | 4/2/2 | 48–44 |
| FF Guns | 3/1/4 | 11–12 | 5/0/3 | 40–31 |
| NF Guns | 3/2/3 | 12–10 | 6/1/1 | 39–21 |
| All | 16/6/10 | 58–46 | 21/3/8 | 170–127 |

Overall v175 went 37/9/18, with 228–173 net points and 230–175 credited kills. The first series finished 19/5/8 (115–79). The second series finished 18/4/10 (113–94). The table retains 3 flagged games. Removing both legs of any flagged pair gives 34/9/17 (207–158) in 60 games.

A join_order flag marks guests joining in a different order. The scorer checked each name and actual slot against the host, unique slots, team membership on every navigation record and score accounting. A score_near_boundary flag marks a score event within 250 ms of the start or end.

* cross-ff-sabers-m10-003 — score_near_boundary
* cross-ff-sabers-m10-004 — score_near_boundary
* cross-nf-sabers-m10-003 — join_order

Canyon Oasis NF sabers are worth separating by team lineup. Each row represents one pair of games with the builds swapped.

| Map | 2v2 planned order | v175 W/D/L | Net points |
|---|---|---:|---:|
| Canyon Oasis | t800 / mara / luke / lilivane | 0/0/2 | 6–10 |
| Canyon Oasis | lily / jan / yun / boba | 2/0/0 | 11–5 |
| Battleground Jedi | lily / jan / yun / boba | 2/0/0 | 9–7 |
| Battleground Jedi | t800 / mara / luke / lilivane | 2/0/0 | 17–9 |

The first and third listed players form one team. The second and fourth form the other. Each lineup has very few games, so a lead in this screen is provisional. The stock Force policy is nearly unchanged. Only a lethal wall check at critical health touches its movement. The Force results include run-to-run variation.

| Native build | Intervals | Updates/s | Peak interval (ms) | Over 33 ms |
|---|---:|---:|---:|---:|
| v174 | 547,350 | 60.0084 | 33.82 | 1 |
| v175 | 548,216 | 60.0083 | 23.38 | 0 |

Timing uses complete client windows of roughly five seconds, including setup. Rates are weighted by duration. Headless loopback results measure simulation cadence. GPU display FPS and internet latency remain unmeasured.

## Reproduce and verify

Use the [v174 instructions](CANDIDATE_V174.md) in a disposable engine source tree through the v174 patch. Apply the [v175 delta](../native/candidate/jkzone-v174-to-v175.patch) at its root. The [v175 receipt](../native/jkzone-mots-fixes-v175-build.json) records patch order, edited controller hashes, libraries, native binary, relink archive and QA artifacts. For a source build recompile jkBot.c with the matching JKZone build configuration. For an object relink extract the archive into a fresh directory outside the checkout and run the following using the matching Ubuntu 24.04 libraries.

~~~sh
python3 relink.py --original-objects --noble "$NOBLE"
cmp jk-bot-jkzone "$ARENA/bin/bots-linux-x86_64/jk-bot-jkzone"
python3 -B "$ARENA/qa/duel-v175/verify.py"
~~~

The original-object relink matched v175 byte for byte. The SBX entry, guard, long and paired controller fixtures passed on the patched source. These were compiled compatibility checks. No new SBX tournament is included.
