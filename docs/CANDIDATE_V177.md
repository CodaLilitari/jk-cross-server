# Adjoin Arena v177 · Linux JKZone client

Local candidate, 20 December 2026. This update adds the four Manowar 3 class names, changes how bots use the central lift on K1 and adds an optional practice timer. The SBX combat and recovery files are byte-identical to v176. The staff experiment below was rejected. All matches were private with loopback networking.

## Manowar 3

Choose `--gameplay-mod manowar3 --mod-dir PATH --mode personalities` with the original Mano3sk.goo and Mano3sd.goo. The native JKZone launcher accepts these names in any case or the previous native aliases. The game still uses the original class slots.

| Class | Native alias | Evidence from merged two-player games |
| --- | --- | --- |
| Jedi | jedi | Saber trigger, Speed, Protection and Chain Lightning |
| Mandalorian | bounty | Jetpack, scanner, Push, dart expenditure and Big Gun energy use |
| Alliance | scout | Jump and Persuasion active, Seeing rank 4 assigned, rifle and sequencer inputs |
| VanGuard | soldier | Three marker returns across Throne and K5, repeater and dart inputs |

For a four-player game, the roster options are `--host-seat lily --seats jan,yun,boba --max-players 4 --personalities lily=VanGuard,jan=Mandalorian,yun=Jedi,boba=Alliance`. For timed practice add `--wait-for-roster --seconds 36`. Without that option the original start time remains in effect. Join timeouts apply either way.

The mod reassigns several stock models. Outside team modes the launcher prefers the mounted class-specific models for Mandalorian and VanGuard. The inventory checks identify the active mod before the controller changes stock Scout Seeing restrictions or weapon costs. The controller supplies ordinary inputs. The mod handles movement, fuel, projectiles and teleportation. The return requires a safe origin and a confirmed marker. At most one return is attempted per life.

The [profile records](../qa/arena-v177/mano/README.md) cover six seats in three games. Separate Freezer practices put all four roles together, including Lily in both VanGuard and Mandalorian roles. In one four-way game VanGuard recalled from 3.791 units to 0.028 from the marker. The isolated controller also showed active Alliance Seeing. The merged profile games showed its assignment. The shared grapple key was present, but no Manowar 3 pull was observed. Ninja Kage separately completed a hook, pull, release and disengagement. There is no claim of complete gadget coverage, team-skin validation or equal strength across classes.

## K1 and the stock maps

The route problem had two parts. The upper branches frequently returned bots to sector 97. At the bottom a missed dismount could put them in the recess in sector 28. The new controller waits for the deck to approach, boards it, then steps off onto the intermediate floor as the lift passes. Combat, objectives, invalid lift geometry and a timeout cancel the maneuver. It uses normal movement keys on MotS saber K1.

| 60 matched K1 starts, 120 s per controller per start | v176 | v177 |
| --- | ---: | ---: |
| Upper starts reaching floor 83 beyond the lift before death | 0/24 | 24/24 |
| Time on upper landing, seconds | 1,805 | 337 |
| Time in bottom recess, seconds | 425 | 16.25 |
| Stationary time counted from five seconds, seconds | 281.75 | 97 |
| Deaths | 5 | 0 |
| Distinct half-unit cells, summed per start | 1,787 | 2,285 |
| Distinct sectors, summed per start | 895 | 1,134 |

The [K1 fixture](../qa/arena-v177/k1/verify_k1.py) covers ranks 0 and 8. Starting positions repeat across two seed groups. There were 41 unique v176 trajectories and 40 v177 trajectories. Eight higher platform starts matched for ten seconds, then explored fewer cells overall, 285 to 268. A second run with all merged controller files matched all 481 movement samples on each of the 60 candidate starts. The [standard grid](../qa/arena-v177/navigation.csv) covered 35 maps including JHS in 105 starts per build. All 105 movement traces matched v176 at four samples per second. Both had four deaths, 457 s of horizontal idle time from five seconds, and a 19.5 s longest pause. The standard spawns did not expose the lift improvement.

### Ranked MotS saber results

Two 24-game sets swapped seats across six maps. Each game used four simulated minutes, 60 controller updates and 150 physics steps per second after a native join. These are separate starts with unsynchronized openings. The scores include penalties.

| Net score | v177 | v176 |
| --- | ---: | ---: |
| [First set](../qa/arena-v177/mots/mots-v177-v176.csv) | 60 | 70 |
| [Repeat](../qa/arena-v177/mots/repeat/mots-v177-v176.csv) | 71 | 54 |
| Combined | 131 | 124 |
| No Force | 65 | 69 |
| Full Force | 66 | 55 |
| K1 only | 10 | 6 |

Overall v177 recorded 20 wins, 12 draws and 16 losses. K1 recorded three wins and five draws. Variation between sets is large relative to the combined margin. The navigation measurement is stronger evidence for the change than the scores. The no-Force subset and the joiner subset (62–71) trailed.

## SBX Special Edition

### Rejected staff experiment

The [24 pilot variants](../qa/arena-v177/sbx/selection.csv) explored faster sweeps, reverse inputs, hops, ducking, Grip timing, preemptive Seeing, spacing and hook aim. P12 was the only pilot to improve margin under both host roles. Its independent confirmation failed. Read the [matched results](../qa/arena-v177/sbx/README.md) for the raw schedule and control checks. Lily used her dark-side Maul staff build against a frozen light-side Jan with Maul staff. Each continuation used 180 simulated seconds and the same opening as its paired control.

| Lily kills / deaths | Frozen v176 | Rejected P12 |
| --- | ---: | ---: |
| Lily hosts, 12 pairs | 35 / 40 | 13 / 39 |
| Jan hosts, 12 pairs | 28 / 48 | 19 / 39 |
| Total | 63 / 88 | 32 / 78 |

P12 spent too much of the exchange moving backward. Confirmed Grip activations rose from 107 to 133 and saber presses rose from 755 to 1,202. Standing hooks fell from 234 to 60, and follow-up hooks 35–55 frames after another hook fell from 112 to zero. The extra inputs did not recover the lost damage. One Sariss control on Tower with Lily hosting also changed from 0/1 to 1/1. The first differing retreat preceded the first recorded stance confirmation. The cause remains unresolved. All eight identical-controller pairs and all four Long controls matched. The experimental patch is retained only as test evidence.

[Movement counts](../qa/arena-v177/sbx/movement.csv) use grounded backward input below −0.30 with a target seen within 1.10 units. A new episode needs a gap over 12 frames since the last backward input and a full 60-frame observation period that does not overlap a previous period. In those windows, 290 of 400 retreats led to a strike, hook or Grip for v176 versus 436 of 641 for P12. Opponent damage followed 130/400 versus 135/641. An airborne strike was followed by opponent blade damage within 24 frames on 4/71 versus 6/65 occasions. For descending attacks the counts were 2/45 versus 4/46. A strike followed a flip within 90 frames on 7/98 versus 37/118 occasions. These are timing associations. The traces cannot identify the exact damage source or guarantee an attack landed during a flip.

### Recovery and shortcuts

[Four policies](../qa/arena-v177/flights.csv) each ran the six JK1MP maps and JHS for 120 seconds at three seeds in full Force. Suppressing just the navigation chain's midair flip left emergency recovery available. It reduced summed coverage from 1,337 to 1,251 cells, with zero close landings in eight high attempts versus two in four. Close means the first grounded sample after leaving the floor was within 0.40 units of the planned target within three seconds, before death or retargeting. The wider shortcut search changed one run and added two cells. Each policy recorded two deaths on JHS. The merged default matched v176 in all 21 frame traces. Keep the existing chained jump and braking logic. No new bottomless-pit escape guarantee is implied.

## Cadence and timing

[Practice](../qa/arena-v177/practice.csv) and [timing windows](../qa/arena-v177/cadence.csv) cover 13 completed real-time launches with the same native executable and 38 seat logs. An earlier 28-second JHS test stopped before the fourth join. The timed retries waited 30.094 and 29.954 s for the roster before starting the 28 seconds. The practice launcher enables this behavior. The first seven completed tests used the earlier timer, identified by their launcher hashes.

Across 77,206 reported intervals the headless clients averaged 59.729 updates/s. There were 131 intervals over 33 ms. The worst interval was 1,797.11 ms during a four-way Freezer practice with concurrent trials. WSL reported 10.327 seconds of system-wide full memory pressure and the independent timing monitor also paused. This is evidence of contention, without identifying one cause. After training stopped, the same roster and map averaged 60.001 across 9,921 intervals, 25.84 ms maximum and zero intervals over 33 ms. In the final JHS 2v2 run 46 intervals exceeded 33 ms in the first window per seat. The remaining 8,420 intervals averaged 60.000 with a 17.25 ms peak. Startup hitches remain. These are native headless updates, independent of rendered or GPU frame rates.

## Reproduction

Use a compatible v176 Linux x86-64 installation with the game and mod files available separately. The [build receipt](../native/jkzone-mots-fixes-v177-build.json) lists controller hashes, launcher revisions, libraries and the patch chain. The compiled controller uses the baseline relink kit. Applying the delta and rebuilding with the original objects reproduced the binary byte for byte. The default SBX checks covered 591,920 Long and 887,880 paired movement and input combinations plus the blade guard and recovery fixtures.

    python3 -B qa/arena-v177/verify.py
    python3 -B qa/arena-v177/test_recovery.py PATH_TO_PATCHED_ENGINE
    python3 -B qa/arena-v177/sbx/verify.py --evidence-only

The strict SBX verifier without the final option intentionally exits 2 on the rejected experiment. The main audit requires that rejection. For the separate evidence bundle, run `python3 -B verify_walk.py` and `python3 -B verify.py --tables-only`. The bundle contains no retail or mod data.

Client SHA-256

    5cf48a3e57c3b24b5b8eb56748f8d17d8986644ab90f49c7a2ec07d6070572b6
