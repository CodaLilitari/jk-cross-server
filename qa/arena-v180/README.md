# v180 private rooms

Every room ran against a local mock relay in its own network, without the public lobby and without people. The host and the bots were native headless clients with the Elite profiles and competitive Force.

Run the check from the Arena root. It verifies the packaged files, recounts every number below from [rooms.json](rooms.json) and [counted.json](counted.json), and starts no game. The second command also checks the bot patch against a clean OpenJedaii checkout.

    python3 -B qa/arena-v180/verify.py
    python3 -B qa/arena-v180/verify.py --engine "$OPENJEDAII"

## What was compared

`v179` is the client from the previous receipt and `v180` the one in this receipt.

**Packaged clients** (`rooms.json`). 67 rooms with the two packaged clients, named by SHA-256. They use Classic hit detection, where each game decides the hits on its own player.

**Counting builds** (`counted.json`). 112 rooms with eight bots each, half with Classic hit detection and half with Hit what you see, where the shooter's game decides. Both versions were built again with [two more log lines](counting.patch), one for each shot and one for each hit that a bot takes. Their other objects come from the packaged relink kits. The file names both builds and the packaged client behind each.

In a mixed room, half the seats run the old client and half the new one. The next room on the same map swaps them.

## Mixed rooms

v180's share of the kills and of the damage in rooms with both clients, compared with v179's. The seat is accounted for, because some characters are stronger than others. ± is one standard error.

| Rooms | Hit detection | Clients | Kills | Damage |
|---|---|---|---|---|
| Guns on m2, m4, m5 and m10, 40 rooms | Classic | Counting | −2% ± 4% | 0% ± 3% |
| Guns on m2, m4, m5 and m10, 40 rooms | Hit what you see | Counting | −2% ± 4% | 0% ± 4% |
| Sabers on m_boss15 and m_boss17, 8 rooms | Classic | Counting | −6% ± 5% | +2% ± 5% |
| Sabers on m_boss15 and m_boss17, 8 rooms | Hit what you see | Counting | +4% ± 3% | +10% ± 4% |
| CTF without Force on c1 and c2, 8 rooms | Classic | Counting | 0% ± 3% | −4% ± 4% |
| CTF without Force on c1 and c2, 8 rooms | Hit what you see | Counting | +2% ± 9% | +6% ± 9% |
| Guns on m2, m4, m5 and m10, 19 rooms | Classic | Packaged | −2% ± 7% | – |
| Sabers on m_boss15 and m_boss17, 8 rooms | Classic | Packaged | +14% ± 10% | – |
| Mysteries of the Sith, three modes, 6 rooms | Classic | Packaged | +16% ± 19% | – |

## Rooms with one client each

| Rooms | v179 | v180 |
|---|---|---|
| CTF without Force, two against two on c1, c2 and c3, 6 rooms each | 198 kills, 17 captures | 139 kills, 11 captures |
| CTF, one bot alone on c2 and c3, 8 rooms each | 29 captures | 25 captures |
| Purgatory with ManoWar 2 rules, 3 rooms each | 117 kills | 101 kills |

In one of v180's c2 rooms three of the four bots hardly moved, and it had five kills. The mixed CTF rooms above were played to see whether the client was the reason.

Both clients ran at 60 frames a second, with about 0.01% of the frames over 33 ms.

## Reading the numbers

- Kills and deaths come from the last status line of each seat. A room keeps running for a few seconds after its last status line, so the two sums differ slightly.
- Damage counts what each opponent's game took off its own player, at most 100 for one hit and before shields.
- Captures are counted once in each room from the announcement on a seat's screen.
- Machine A played its rooms for five minutes and machine B for about 100 seconds. In the counted rooms a preloaded helper returned the empty part of the script stacks to the system, so that more rooms fit into memory.
- Each seat records the SHA-256 of its original private log. Logs, game files and the mod are not included.

A room is one sample. Kills in one room depend on each other, so treat small differences as chance.
