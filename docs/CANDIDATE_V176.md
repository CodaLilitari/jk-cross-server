# Adjoin Arena v176 · Linux x86-64 JKZone

Local evaluation, 20 December 2026. The default build is r24. This candidate builds on the local v175 client. It changes the native controller and the JKZone launcher. GNS, JKWeb and the public 0.8.0 packages are unchanged. All games ran privately with loopback networking.

## What changed

* A blocked route now gets a new goal and a short escape input only after the bot has failed to make physical progress. The controller checks floor support, clearance, hazards and mines before moving. It gives lifts time to arrive, recognizes vertical bobbing, and stops steering back to a reactor button while leaving it. It preserves combat, companion, SBX, escort and defense behavior. Ordinary JK team formations retain their previous planner outside CTF and JHS.
* Elite ranked MotS saber players now use the stock heavy swing’s approach, commitment and late jump with or without Force. Personalities, objectives and non-saber modes keep their previous combat gates.
* An optional SBX client retreats diagonally inside 0.29 units and circles inside 0.35. The default keeps v175 SBX combat. The change is limited to Maul staff against Maul staff and uses weapon and stance observations. Existing kick checks, ledge checks and blade guards still take priority. The two attempts to change kick aim against Kyle Long lost six and nine net points in separate 24-start comparisons against frozen v175. Neither is included.

## Navigation

Each controller ran 11,550 simulated seconds in 105 solo starts. The [paired table](../qa/arena-v176/navigation.csv) includes all six JK1MP, three JK1CTF, 16 JKM_MP, five JKM_KFY and four JKM_SABER entries, plus Jedi’s High School. This counts episode and level combinations. Some layouts recur.

| Measure | v175 | v176 |
| --- | ---: | ---: |
| Starts with horizontal stops of 20 s or longer | 21 | 0 |
| Starts with 3D stops of 20 s or longer | 13 | 0 |
| Longest horizontal stop | 118.25 s | 19.50 s |
| Horizontal idle time | 1,564.75 s | 457.00 s |
| 3D idle time | 1,030.25 s | 248.50 s |
| Moving horizontally, time-weighted | 74.04% | 81.55% |
| Solo deaths | 6 | 4 |

An instrumented native host ran 60 controller updates per simulated second. Every episode and map received two 120-second trials with seed 76 and requested rank 0 and 8, then a 90-second rank 0 trial with seed 302 using the engine’s spawn selector before input. Each pair had identical initial coordinates, mode flags and spawn index. A mode can override Force settings. These are probes with shared starting states.

The sampler records positions every 250 ms. While alive, the pause timer resets when any measured coordinate changes by more than 0.21 units from its reference sample. The 3D and horizontal timers have separate anchors. Idle seconds count the samples at and after five seconds. Moving samples require horizontal travel over 0.03 units since the last live sample. Sector counts are distinct within each run.

JHS visited 27, 37 and 29 sectors, with no deaths. The worst remaining horizontal stops include M4 at 19.50 s and K5 at 19.25 s. Solo deaths occurred on C2, M2, M4 and JKM_MP K3. C2 and K3 had no deaths in the v175 sample. Reaching sectors does not prove flag captures or a complete rooftop route. On the alternate JKM_MP K1 start, the intermediate r18 build made 27 arrivals in 16 sectors with a 22.25 s 3D stop. The final navigation policy made 94 arrivals in 28 sectors with a 6.25 s 3D stop.

### Additional K1 stress test

The [extra K1 table](../qa/arena-v176/k1.csv) is separate from the original 105 starts. On msb4_k1, 16 more seeds produced 12 distinct spawn indices. At the upper shield platform in sector 180, seeds 415 and 424 both trapped v175 and r21 for the full 180 seconds. The ordinary step limit rejected a safe drop of about 0.60 units. R24 checks clearance, floor support, dry landing, traps, mines, health and the lift shaft before walking off a static fixture. The extra allowance is limited to a blocked MotS path, a drop over 0.55 and at most 0.62, and a nonsprinting step. Both starts reached a new sector after 6.75 seconds and covered 11 sectors without damage.

Twelve 90-second tests then selected six spawn indices with Force off and on. Both elevated platforms, including the mirrored one in 208, were cleared in 6.75–10.25 seconds with 100 HP. All 28 extra r24 starts ended without a death. A separate start in sector 209 still recorded a 26.25-second 3D pause in the extended trials. The same slot remained above 20 seconds in its 90-second FF check. These cases qualify the main sweep’s zero count.

The 105-start grid, fixed-slot checks, main MotS comparison and SBX recovery traces used the r24 controller sources. The additional engine-selected K1 trials and a separate MotS pilot used an earlier, inactive SBX kick variant with identical MotS code. Neither is included in the main grid or the main combat total. The JK and SBX comparisons below predate the MotS-specific platform change. The only source change between their default r21 controller and r24 was the blocked-route adjustment in jkBot.c. The optional spacing build is an r21 comparison client. To reconstruct its source from the final tree, reverse the build/r21-to-r24.patch delta from the evidence archive, then apply qa/arena-v176/sbx/spacing.patch with patch -p1 --fuzz=0.

## Native combat
### MotS ranked sabers

The [24 four-minute matches](../qa/arena-v176/mots/mots-v176-v175.csv) used six maps and swapped seats. The final r24 controller finished **17 wins, 2 draws, 5 losses**, 74–43 credited kills and 69–39 net score. It led in 10 of 12 paired comparisons. Net scores were 42–22 for NF, 27–17 for FF, 44–20 as host, 25–19 as joiner. The test used normal native joins followed by accelerated 60 Hz inputs, 150 Hz physics and a one-frame packet delay. Initial movement and spawns were unsynchronized. The result applies to ranked sabers, with no finding about MotS guns.

R24 led on five of six maps. On msb4_k1, it tied 3–3 on kills and lost 1–3 on net score across four games. The earlier r21 comparison scored 86–57 with 16 wins, six draws and two losses. Its game 24 on msb4_k1 ended 0–0 with no fire requests. Jan spent 973 of 1,135 navigation samples in sector 97, frequently returning to the same upper landing. v175 also circulated there. The original three solo probes did not reach that sector. Extra fixed-start checks on r24 show that the bot leaves sector 97 in both Force modes, then returns several times. Circling that landing is still an open issue.

### SBX Special Edition

The optional staff spacing policy gained 21 points in kill margin across 48 matched Maul starts. Lily recorded 95 kills and 145 deaths with spacing, versus 99 kills and 170 deaths with the original policy. The margin improved on 23 starts, tied on nine and declined on 16. The first 24 starts contributed +18 and the independent repeat contributed +3. The gain was +9 in Valley and +12 on Battleground Jedi. Jan hosting accounted for +22. Lily hosting was down one point, with seven fewer kills. I kept this experimental because the reduction in deaths came with a cost to offense and Lily still lost the overall matchup. A wider retreat lost two points.

The rank-4 [Tower recovery trace](../qa/arena-v176/recovery.csv) on m_boss15 shows the native controller using six descending Force Jump lifts and one rising flip. The player climbed from 28.319 to 34.556 in world height. A separate landing input slowed the fall from −4.3901 to −1.4341, leaving four mana. The player landed in sector 23 at frame 4198 with 100 HP. Each tap cost 20 mana. The original SBX script adds 0.75 times rank to vertical speed on descent and 0.5 times rank on a rising flip. The samples match across both clients. The engine’s fall-death flag stayed clear. This demonstrates a repeated midair rescue and a controlled landing. The available mana, clearance and timing still determine which pits are survivable.

Run the source fixture with the current patched engine tree as its argument. This reuses the v168 test with the newer aligned Destruction boundary and separate JK and MotS drop limits. The unmodified historical fixture assumes the old limits.

    python3 -B qa/arena-v176/test_recovery.py /path/to/patched/engine

The [paired SBX table and controls](../qa/arena-v176/sbx/README.md) use the actual controller functions in instrumented native clients. Two continuations of each join share Lily’s initial controller seed. The opponent is frozen v175 Jan. In each of two samples, each combination of map and host has six starts of 180 simulated seconds per policy. Per sample, eight v175-v175 control pairs and eight Kyle Long or Sariss staff pairs check that unrelated combat stays consistent. Gameplay hashes exclude final network totals. The wider roster and T800’s live matchups were outside this comparison.

### Regular Jedi Knight

A [16-game check](../qa/arena-v176/classic/README.md) ran the r21 stock binary against v175 on Battleground Jedi, with mirrored 35-second legs across NF and FF guns and sabers, both 1v1 and 2v2. Net scores were 12–2 in duels and 23–19 in teams. The initial 45-second prototype had trailed 18–26 in teams. The next r18 team result was 13–17 according to its pair totals. These are short, separate runs with uncontrolled spawns. A change in team results cannot be attributed to one controller edit.

Games 4, 12 and 15 had score events near an endpoint or differing samples. Excluding all three pairs leaves a 16–7 margin across ten games, with FF guns the only remaining team pair, lost 4–5. Raw NF saber teams tied 6–6. The engine recorded four route stalls for r21 and two for v175, a separate measure from the solo pauses. Both clients averaged 60.019 updates/s. Neither exceeded 33 ms across 56,528 and 56,542 recorded frame intervals. Initial disk-backed pilot runs had multi-second pauses. The scored trials staged working files in memory and preserved logs afterward.

## Playing the three mods

Use the normal Linux JKZone host or join command with matching installed retail data. Add one row’s options. Both players need compatible content. The launcher selects the named files and checks distinctive archive members. Other downloads in the same directory stay unmounted. Separate custom levels use the normal --episode-gob option. The [input hashes](../qa/arena-v176/mod-inputs.json) identify the tested versions. No game or mod files are distributed.

| Mod | Extra launcher options | Files under --mod-dir | Tested mode and level |
| --- | --- | --- | --- |
| [Ninja Kage 7.0](https://www.massassi.net/levels/files/1333.shtml) | --gameplay-mod ninja-kage --mod-dir NK | Ninja Kage.gob | JK NF guns · m10 |
| [Manowar 2](https://jkdf2.net/JKBot/JKArchive/JKDF2/JKDF2/Game%20Files/jkmod/manowar2.zip) | --gameplay-mod manowar2 --mod-dir MW2 | ManoV2.gob and ManoSk2.gob | JK FF guns · m_boss15 |
| [Manowar 3](https://www.jkdf2.net/download/mandalorian-wars/) | --gameplay-mod manowar3 --mod-dir MW3 --personalities lily=bounty,jan=bounty | Mano3sk.goo and Mano3sd.goo | MotS personalities · mdm02_freezer |

The Ninja Kage controller checks the hook, leap and kick inventory combination. It finds a wall or ceiling above a supported destination, presses the hook, waits for the mod to change gravity, uses jump, then toggles the hook off. It avoids aiming backwards caltrops as a rifle and releases shuriken throws. Two repeatable 90-second tests on each of m10 and m_boss17 verified all eight casts against owned projectiles. Each attached to a surface, lifted the player by 0.166–0.368 units after the pull began, decreased distance to the anchor and released with gravity restored. These were four distinct casts repeated twice.

Manowar support checks the active inventory scripts. Both versions use jetpack input, with a dry landing check for version 2 and a separate cutoff in version 3. The original scripts own fuel and movement. The packaged client recorded seven Manowar 2 and nine Manowar 3 jetpack engagements across both players in the [practice logs](../qa/arena-v176/events.csv). All 16 jetpack activations had recorded cutoffs. These checks do not establish rocket or dart effectiveness.

Seven private runs included both Manowar versions, Ninja Kage, JK, MotS, JHS and SBX. In Ninja Kage Jan completed one hook pull and release, and Lily completed four. The default binary recorded 27,063 frame intervals at 60.011 updates/s. One interval per MotS client exceeded 33 ms, both during the first five seconds, with a peak of 55.47 ms. Four earlier 28-second launch checks with the r21 clients verified the default SBX loadout, both Maul mirror presets and Ninja Kage. All 10,827 intervals in those checks stayed below 18 ms. All timing figures measure the headless client loop. GPU and display performance were outside the test.

## Build and audit

The [build receipt](../native/jkzone-mots-fixes-v176-build.json) names the OpenJKDF2-MotS-Fixes source, ordered patch series, controller sources, bundled libraries and object kit. In a disposable source tree at the listed base, follow the v174 and v175 build steps and apply the [final delta](../native/candidate/jkzone-v175-to-v176.patch) at the engine root with patch -p1 --fuzz=0. The replayed source matched exactly. The build recompiled jkBot.c and its included modules with the matching Clang configuration and reused the remaining application objects. Relinking the packaged original objects in a fresh directory reproduced the executable byte for byte.

    python3 relink.py --original-objects --noble "$NOBLE"

NOBLE points to the matching Ubuntu 24.04 libraries. Run the following from the unpacked client archive or current checkout, with Python assertions enabled.

    python3 -B qa/arena-v176/verify.py

The audit rechecks receipt hashes, route inputs and metrics, practice cadence, ability events and all three match tables offline. The separate evidence bundle includes movement samples, filtered grappling probe logs, comparison arms and additional replay checks. The earlier v175 receipt still belongs to the separate v175 archive. Verify it there.

Default JKZone executable SHA-256

    07f20523dec04762ed92dbbdf2414d7ffc9000ce377fbcb3ad7db1297be747c7
