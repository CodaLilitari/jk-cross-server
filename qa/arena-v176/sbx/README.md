# SBX Maul staff spacing across two samples

Run `python3 -B verify.py` to check the paired schedule and seed matching and recalculate scores.csv from pairs.csv. Each row in pairs.csv is one continuation. Policy 0 uses frozen v175. Policy 1 uses the same staff movement file in both samples. The physical player roles, named maps, hosts and control frequencies are the same. Each sample has 24 independent Maul starts, eight identical-policy controls and eight Long or Sariss controls. Every measured start has two sequential continuations with the same initial controller seed.

The first sample used the r18 combined controller. The repeat used the keeper combined controller. The only input difference between the two candidate source trees was in jkBot.c, within a blocked-route recovery routine that exits early in SBX. Both samples have the same measured function-body hashes and the same jkBotSbx.inc. Inputs.json identifies each CSV and private binary. The two samples are shown separately because other code and game openings can affect results.

The staff fallback backs diagonally below 0.29 units and circles below 0.35. It runs after existing kick and safety checks, only for Maul staff versus Maul staff. The turning and hook aiming policy stays at v175. These rows exclude the separately tested wider retreat and aim changes.

## Two samples combined

| Group | Pairs | v175 K/D | Spacing K/D | Kill gain | Net gain | Higher / equal / lower |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All Maul starts | 48 | 99/170 | 95/145 | -4 | +21 | 23/9/16 |
| Lilitari hosts | 24 | 52/77 | 45/71 | -7 | -1 | 11/3/10 |
| Jan hosts | 24 | 47/93 | 50/74 | +3 | +22 | 12/6/6 |
| Valley | 24 | 55/95 | 55/86 | +0 | +9 | 12/2/10 |
| Battleground | 24 | 44/75 | 40/59 | -4 | +12 | 11/7/6 |

## First sample

| Group | Pairs | v175 K/D | Spacing K/D | Kill gain | Net gain | Higher / equal / lower |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All Maul starts | 24 | 45/82 | 48/67 | +3 | +18 | 15/2/7 |
| Lilitari hosts | 12 | 25/42 | 20/34 | -5 | +3 | 6/1/5 |
| Jan hosts | 12 | 20/40 | 28/33 | +8 | +15 | 9/1/2 |
| Valley | 12 | 29/45 | 27/43 | -2 | +0 | 6/0/6 |
| Battleground | 12 | 16/37 | 21/24 | +5 | +18 | 9/2/1 |

## Confirmation sample

| Group | Pairs | v175 K/D | Spacing K/D | Kill gain | Net gain | Higher / equal / lower |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All Maul starts | 24 | 54/88 | 47/78 | -7 | +3 | 8/7/9 |
| Lilitari hosts | 12 | 27/35 | 25/37 | -2 | -4 | 5/2/5 |
| Jan hosts | 12 | 27/53 | 22/41 | -5 | +7 | 3/5/4 |
| Valley | 12 | 26/50 | 28/43 | +2 | +9 | 6/2/4 |
| Battleground | 12 | 28/38 | 19/35 | -9 | -6 | 2/5/5 |

Scores are Lilitari kills/deaths. Net gain compares kills minus deaths. The last column counts individual starts with higher, equal and lower net scores for the spacing policy. The map and host rows describe the same starts. Valley is The Valley of the Jedi Tower and Battleground is Battleground Jedi. The control rows are included in pairs.csv for parity checks and excluded from the Maul scores.

The events table distinguishes blade HP from hook-associated HP. A hook is a 650 ms evasion cooldown. A follow-up is 35–55 control frames after the same player's prior hook. Associated HP counts positive non-self type 1 damage during frames 8–26 after confirmation, capped by the receiving player's remaining health per event. This is a timing-based estimate. These private bot results alone cannot establish performance against a human.

One confirmation control against Sariss on The Valley of the Jedi Tower timed out waiting for the other client before either arm completed. The retry used one room, a fresh join and the same seed (10225335), map, host and arm order. All seven other completed controls were retained. No Maul comparison start was retried.
