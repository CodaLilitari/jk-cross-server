# Candidate v174 · Native JKZone staff and dual-saber combat

This development build updates the Linux JKZone client. GNS, JKWeb and the published 0.8.0 packages stay on v171.

A Maul user now guards against both active ends of Maul and Sariss staffs. Against Maul, the bot can step in for a close hook kick. Against Sariss it keeps the previous footwork. Boc users recognize Academy duals by their animation set and second hilt, since a single saber can share the mesh. A long saber keeps the v173 guard and range control. These decisions use the visible weapon and stance. The patch leaves Force costs, damage and saber reach unchanged.

## Private SBX comparisons

Lilitari used a red Maul staff. Each pair shared a single private opening. The two games ran sequentially with a frozen opponent, alternating controller order across the schedule. K/D uses credited kills and all deaths including falls. Host rows are subsets.

| Opponent | Starts | Reference | Reference K–D | v174 K–D | v174 K/D |
|---|---:|---|---:|---:|---:|
| v171 Jan with Kyle Long | 32 | v173 | 155–68 | 155–68 | 2.28 |
| Lilitari hosting m_boss15 against v171 Jan | 8 | v173 | 48–16 | 48–16 | 3.00 |
| Pressure Jan with Kyle Long | 32 | v173 | 143–59 | 143–59 | 2.42 |
| Lilitari hosting m_boss15 against Pressure | 8 | v173 | 44–14 | 44–14 | 3.14 |
| Maul staff | 16 | Earlier staff candidate | 61–36 | 61–36 | 1.69 |
| Sariss staff | 16 | Earlier staff candidate | 54–36 | 54–36 | 1.50 |

The [96 primary pairs](../qa/sbx-v174/scores.csv) preserved both players' recorded gameplay events. The trace covers training events, tactics and navigation. Including final network counters, 20 pairs matched exactly. Transmit totals differed by at most two. The historical v173 run against Pressure scored 42–11 with Lilitari hosting m_boss15. Different openings can produce different totals.

In [32 additional pairs](../qa/sbx-v174/probe-scores.csv), the reference was v173 for both staff styles. Against Maul the score changed from 46–60 to 61–34 and against Sariss from 41–52 to 46–38. These are fresh starts. Each stance included Jan (8), Mara Jade (4) and Red (4). An [earlier independent screen](../qa/sbx-v174/earlier-comparison.csv) recorded T800 against Academy at 52–49 for v173 and 64–38 for the earlier staff candidate. Compiled fixtures check the retained Boc behavior. This round of paired scoring focused on Lilitari.

[All pairs](../qa/sbx-v174.csv) cover m_boss15 and m_boss17 with both hosts. Long games ran for 240 seconds and staff games for 210. Eight identical-controller pairs of 120 seconds each checked the harness. Controls ran at 60 Hz and physics at 150 Hz. One Mara Jade start timed out before posting a score. The same scheduled pairing was retried, retaining all valid results. [Batch timings](../qa/sbx-v174/timing.csv) include that interruption in staffB. In the CSV, lily is Lilitari and jan denotes the opposing seat regardless of roster. Policies 0, 1 and 2 are v173, the earlier staff candidate and v174.

## Build and verify

Start from the [v173 instructions](CANDIDATE_V173.md) and apply the deltas in order. Retain separate copies of v171, Pressure on v172 and the unmodified v173 AI for comparisons. From the engine root, set ARENA to the absolute Arena checkout, PREV to the saved v173 src/AI directory and R to a fresh work directory outside Git. The paired patch creates a separate reference for testing.

~~~bash
set -eu
Q="$ARENA/qa/sbx-v174"
mkdir -p "$R/paired/src"
cp -r "$PREV" "$R/paired/src/AI"
(cd "$R/paired" && git apply "$Q/paired.patch")
git apply "$ARENA/native/candidate/jkzone-v173-to-v174.patch"
python3 -B "$Q/test_entry.py" src/AI
python3 -B "$Q/test_guard.py" src/AI
python3 -B "$Q/test_long.py" "$PREV" src/AI
python3 -B "$Q/test_staff.py" "$R/paired/src/AI" src/AI
~~~

The [build receipt](../native/jkzone-mots-fixes-v174-build.json) pins the source, packaged binary, dependencies and [relink archive](../native/jkzone-relink-linux-x86_64.tar.gz). Relinking the supplied objects with the Ubuntu 24.04 libraries reproduced the packaged binary byte for byte. Rebuilding libsmacker and relinking also passed. Four short private launch checks reported 60.00–60.13 simulation FPS with a longest sampled frame of 21.59 ms. These headless measurements do not cover public latency or GPU rendering.

See the [Linux paired training instructions](../qa/sbx-v174/README.md) for a fresh comparison. The training dispatcher and snapshot code are confined to the test clients.
