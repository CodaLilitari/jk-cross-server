# v179 private rooms

Every room ran on one machine with a local mock relay in its own network, no public lobby and no people. Bots joined a native headless host with the Elite profiles and competitive Force. Nobody assigned a position, item or score.

Run the check from the Arena root. It verifies the packaged files, recounts every number below from [rooms.json](rooms.json) and starts no game.

    python3 -B qa/arena-v179/verify.py
    python3 -B qa/arena-v179/verify.py --v178-tree "$CLEAN_V178"
    python3 -B qa/arena-v179/strength.py

## What was compared

Both sides are packaged clients. `v178` is the client from the previous receipt. `v179` is the client in this one. `rooms.json` names both by SHA-256.

| Rooms | Bots | Setup |
| --- | --- | --- |
| Purgatory, one build | 4 | SM Sith Lord's Purgatory, enhanced 31-start revision, ManoWar 2 inventory scripts, 7 minutes |
| Purgatory, mixed | 4 | The same, with old and new clients in one room |
| Stock maps with the mod | 4 | m2, m4, m5 and m10 with the same scripts, mixed, 5 minutes |
| Plain Jedi Knight, one build | 4 | m2, m4, m5 and m10 with guns, with and without Force, 5 minutes |
| Plain Jedi Knight, mixed | 8 | m2, m4, m5 and m10 with guns, m_boss15 and m_boss17 with sabers, 5 minutes |
| CTF | 2 against 2 | c1, c2 and c3 with and without Force, one build in a room, 7 minutes |

Seventeen of the plain mixed rooms ran an earlier v179 client. Its controller differed only in `jkBotFlight.inc`, which stays off without the ManoWar 2 scripts. They appear as their own group.

In a mixed room a hash of the room name and the bot name decides which client each seat runs, so seats, maps and modes even out by chance. In `Sm4_ff` chance picked v178 for all four seats, so the recount does not treat that room as mixed.

## Reading the numbers

- Kills and deaths come from the last status line of each seat. A room keeps running for a few seconds after its last status line, so the two sums differ slightly.
- *Opponent in sight* is the share of ten-second samples in which the bot had a target.
- A flight counts as landed when the bot reached its landing on its feet. The rest were shot down, ran dry, were let out by a teleport pad or were still in the air when the room ended.
- Captures are counted once in each room from the announcement on one seat's screen.
- Each seat records the SHA-256 of its original private log. Logs, game files and the mod are not included.

- `strength.py` asks who got each kill and each death of a mixed room. It allows for the seat, because some characters are stronger than others. The ± figures are standard errors.

A room is one sample. Kills in one room depend on each other, so treat small differences as chance.
