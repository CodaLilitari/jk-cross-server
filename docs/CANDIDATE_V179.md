# Candidate v179 · Jet travel and opponents after a respawn

The Linux x86-64 JKZone controller crosses large ManoWar 2 maps with its jetpack, hunts opponents again after they respawn, and leaves its own flag when nobody threatens it. The launcher, the network code, the spectator feed, SBX and the ManoWar 3 controls are unchanged from v178.

## Jet travel

On Purgatory v178 bots with the ManoWar 2 rules stayed in the pocket they spawned in. No walking route joins the deep level, the pit, the halls and the upper floor, and the jet served only for combat hops and falls. Armed and healthy bots met about twice in five minutes.

v179 plans routes through the air. A level is a set of convex sectors, so a straight line between two openings of one sector is clear of its walls. The controller searches the openings, pulls the route tight, sweeps a body along every leg and flies the result with the ordinary movement keys and the two jetpack hotkeys. The player script still owns thrust, fuel and shutdown.

- An armed bot with at least 45 health and nobody in sight flies to the nearest opponent it can reach. Elite bots know where opponents are, as in earlier versions. Standard bots need a sighting within the last six seconds.
- Items out of walking reach count as goals when a flight can reach them.
- A visible opponent more than 7 units away or 2.6 above or below is approached by air.
- With no way through open air a route may swim, ride a strong wind and use a teleport pad.
- The bot opens doors and hatches that answer the use key. It lines up in front, presses, stands back and passes once the leaf is out of the way. Where crossing an opening starts a hatch or a sliding panel, it crosses, stands back and waits.
- It lands on level, solid ground with a view of the opponent. Lifts, hatches, steep slopes and ledges over a lethal drop are left out.
- Damage always resets the tank to 7.5 seconds of thrust. A route that no longer fits the tank ends at the nearest landing. The tank fills as fast as it empties, so the bot then stays down for the time that was missing, up to five seconds.

Jet travel needs the ManoWar 2 inventory scripts and also works in mods that build on them. It is off in CTF, in companion mode, with SBX and without gravity. ManoWar 3 keeps the v178 controls.

## Opponents after a respawn

The engine does not tell a client how healthy another player is. The value stays as it was when that player joined and drops to zero at their first death. It is not restored when they respawn. The controller used it to decide who is alive. After one death each, opponents could no longer be hunted, the CTF base alarm ignored them, and a teammate standing in a trap no longer stopped the bot from pressing its switch.

`Bot_PeerHealth` now answers that question from the dead flag alone.

- **Hunting.** An Elite bot looks for a distant opponent again after 12 seconds without a sighting. Until then it finishes the item run it started. Hunting without that pause cost more than it brought.
- **CTF.** The base alarm and the check for a living defender count everyone who is alive.
- **Traps.** A teammate in the zone always keeps the bot from the switch. Opponents still count only until their first death, as in v178.

Six combat habits also read the raw value and so end with an opponent's first life: the overwatch after a kill, holding high ground, saber drops, camping a medkit, Force Speed before Destruction, and springing traps. Private rooms gave each bot its own random mix of these habits for the whole match. None showed a measurable gain and traps showed a loss, so all six stay as they were.

## CTF

An opponent within 11 units of the home flag counts as an attacker. The bases on the stock maps stand 3 to 8 units apart, so both teams took each other's defenders for attackers and stayed at home. An opponent now has to be closer to our base than to theirs.

## Results

The packaged v178 and v179 clients played 68 private rooms with bots only. An earlier v179 build played 17 more. [Setup, single rooms and a script that recounts the numbers](../qa/arena-v179/README.md)

**Four bots of one build in a room**

| Rooms | v178 | v179 |
| --- | --- | --- |
| Purgatory, no Force | 7 kills in 14 minutes | 138 kills in 21 minutes |
| Purgatory, full Force | 2 kills in 7 minutes | 80 kills in 14 minutes |
| CTF on c1, c2 and c3 | 5 kills and 1 capture in 42 minutes | 194 kills and 20 captures in 42 minutes |
| Plain Jedi Knight on m2, m4, m5 and m10 | 281 kills in 39 minutes | 299 kills in 39 minutes |

The v179 bots landed 1,468 of 1,548 flights. The rest were mostly shot down.

**Both builds in the same room**

| Rooms | Kills a minute, v178 and v179 | Deaths a minute, v178 and v179 |
| --- | --- | --- |
| Purgatory, 4 rooms | 0.74 and 1.20 | 0.86 and 1.17 |
| Stock maps with the mod, 7 rooms | 2.00 and 2.00 | 2.19 and 2.18 |
| Plain Jedi Knight with eight bots, 20 rooms | 2.89 and 2.69 | 3.07 and 3.13 |

- **Purgatory.** With the seat accounted for, a v179 bot takes 38% ± 11% more kills than a v178 bot and dies 18% ± 4% more often. It fights more, because it looks for opponents.
- **Stock maps with the mod.** Walking already joins these maps. The rooms show no reliable difference in strength.
- **Plain Jedi Knight.** The 20 rooms gave v179 9% ± 4% fewer kills. The 17 rooms of the earlier build, which plays these rooms with the same code, gave 6% ± 4% more. Together that is 3% ± 3% fewer kills and the same number of deaths, so v179 is about as strong as v178 here.

Both builds held 60 frames a second, with 0.06% of frames over 33 ms.

## Switches for tests

| Variable | Effect |
| --- | --- |
| `ADJOIN_MW_GROUND=1` | Keeps the v178 ground behaviour with ManoWar 2 |
| `ADJOIN_FLY_TRACE=1` | Logs the flown path ten times a second, why a bot stays on the ground and which plans were blocked |
| `ADJOIN_FLY_PROBE=1` | Plans between every pair of player starts once at the start of a map and logs the coverage and the planning time |
| `ADJOIN_PEER_TRACE=1` | Logs each change in what the client believes about the other players |

`BOT_FLIGHT` lines report each start, turn, landing and abandoned flight without a switch.

## Limits

- No person and no public lobby took part. How the bots feel to play against is untested.
- MotS rooms were not run. The hunting and CTF rules apply there too. Jet travel does not.
- On c3 neither build captured a flag in 14 minutes. The way between its bases is long.
- About one flight in twenty does not reach its landing. On m4 pilots often break off for lack of fuel, because damage cuts the tank to 7.5 seconds and the way up its tower is long.
- Low passages such as the crawlway on m2 can hold a pilot for two or three seconds.
- The JKWeb and stock GNS clients still judge other players by the frozen health value and still keep both CTF teams at home.
- The controller object was compiled with Ubuntu Clang 18.1.3 and linked with binutils 2.42. The v178 object came from Clang 21.1.8 and binutils 2.46. The other 330 kit members are unchanged.

## Offline verification

Run the first command from the Arena root. It checks the package and recounts the rooms. The second also applies the patch to a copy of a clean v178 controller. The third estimates the strength figures above. None starts a game.

    python3 -B qa/arena-v179/verify.py
    python3 -B qa/arena-v179/verify.py --v178-tree "$CLEAN_V178"
    python3 -B qa/arena-v179/strength.py

The [build receipt](../native/jkzone-mots-fixes-v179-build.json) lists the patches, sources, compiler and hashes. The controller unit tests run against the patched tree:

    python3 -B native/tests/run_v156_unit_tests.py --source "$V179_TREE"
