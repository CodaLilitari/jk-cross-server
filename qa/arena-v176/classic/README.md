# Classic Jedi Knight multiplayer comparison

This is a short regression check of the v175 and v176 r21 (keeper) native Linux clients. The v176 columns refer to the r21 binary with SHA-256 `ca7e0bd96f9ed03bb2da2ccccb7e0b67564d68507bca32a1cb2798945c283b9d`. This build limits the new blocked-route recovery in regular JK team games. The two binaries played ordinary JK1MP on the stock map `m_boss17.jkl` with classic hit rules. The runs used a private loopback relay with no direct connections, no custom mods and no persistent navigation memory. Two rooms ran at a time with temporary files in memory.

## Reading the results

- **matches.csv** gives scores, kills, deaths, route stalls and arrivals for all 16 games. A game is one 35-second leg.
- **pairs.csv** adds the two legs for each of eight conditions. The pair winner has the higher combined score.
- **cadence.csv** gives measured frames, elapsed nanoseconds, mean FPS and frame intervals over 33, 50 and 100 milliseconds for each build.
- **summary.json** reports all legs, complete pairs without warnings, results by team size and all flagged game IDs.
- **seats.json** contains the underlying 48 seat records, the order of fields in each cadence interval, the map hash and the two client SHA-256 digests.

NF means no Force, rank 0. FF means full Force, rank 8. Each setting was tested with guns and with sabers only, in 1v1 and 2v2. Slot 0 hosted. Slots 0 and 1 played dark and light respectively. For the team games, slots 2 and 3 added a light and a dark player respectively. Slots 0 and 2 formed red. Slots 1 and 3 formed gold. The second leg kept identities, teams and launch order fixed while swapping the builds at every seat.

Scoring started two seconds after all expected slots and teams were present. The score is the change in the native player score counter during the shared 35-second monotonic window. The team score is the sum of both players' changes. The recorder checked this against the team scoreboard. Kills and deaths are separate counters. The kills_minus_score columns show the gap between credited kills and net score. It can reflect a suicide, an environmental hazard or differing sample times. The counters alone do not identify the cause. Route arrivals and stalls count navigation events. Combat can interrupt a route.

State and navigation telemetry arrived roughly five times per second. The score reader used the latest samples at or before each boundary. A kill or death observed within 250 ms of either boundary raises a warning. Additional checks cover clock drift, gaps, score accounting and agreement between clients. A flagged leg remains in the overall result and excludes its pair from the unflagged subset.

In seats.json each score_samples edge gives the last observation before or at that boundary and the first one after it. Each observation is [milliseconds relative to that boundary, own score]. The team_score_samples entries use the same times and give [milliseconds relative to boundary, red score, gold score]. The sample times use the native game clock interpolated from the two bracketing heartbeats. The counter_changes times are milliseconds from the start of the 35-second window.

Frame cadence comes from complete native timing reports, including startup where sampled. These intervals need not line up with the score window. FPS equals all reported frames divided by their total elapsed time in seconds. The heartbeat maximum covers the score window. Both measurements include data from every seat.

## Boundary warnings

The following times are when the recorder first saw the changed counters. Sampling limits how precisely they locate an event.

- In game 4, NF guns 2v2, the recorder saw a v175 death 161.44 ms after the start and a v176 kill 176.35 ms after the start. The v176 slot 0 score rose from 0 to 1 between samples bracketing the start. The scorer counted that point.
- In game 12, NF sabers 2v2, the recorder saw a v176 kill 240.74 ms before the start. The v176 slot 2 score was 1 in both samples bracketing the start and 4 at the end. The scorer counted three points for that seat.
- In game 15, FF sabers 2v2, the recorder saw a v175 death 46.47 ms before the end and a v176 kill 44.46 ms before the end. Slots 0 and 3 last sampled 91.34 and 143.23 ms before the end and showed gold at 2. Slots 1 and 2 last sampled 27.40 and 12.87 ms before the end and showed gold at 3. All four next samples showed gold at 3. The original scoring rule gave v176 a 3–2 win in this leg. The team score disagreement and the timing warning remain visible.

The conservative subset omits pairs 2, 6 and 8. Only one team pair remains in that subset, FF guns. None of the 16 games was repeated.

## Verify offline

Run `python3 -B verify.py` from this directory with Python 3.8 or later. No game installation or network access is needed. The verifier checks the manifest, build and map identifiers, slot assignments and timing, then rebuilds the CSV and summary files from the supplied seat records. The file hashes use UTF-8 text with LF line endings. The verifier normalizes CRLF on read.

The check establishes consistency of the supplied measurements. Independent replay would require the game data and binaries. The original private logs and game assets are excluded. Random spawns and activity during warmup can affect the starting state. With one short mirrored pair per condition the results can identify issues worth retesting, but they cannot establish a stable skill ranking.
