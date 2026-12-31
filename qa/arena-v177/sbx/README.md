# SBX Special Edition Maul staff experiment

**Rejected candidate.** In the held-out 24 Maul pairs Lily lost 31 kills while avoiding ten deaths. Her net change was −21. All of that net loss occurred when Lily hosted. One of eight noninterference pairs also changed gameplay.

Run the default verifier to reproduce the noninterference failure (exit code 2). Run `python3 -B verify.py --evidence-only` with standard-library Python to verify the saved inputs, schedule, controller and physics counts, equipment, paired trace comparisons and score totals. The native runs used a separate private Linux harness, local licensed data and an existing game engine. The table checker does not run matches.

## Selection and controller

Each of the 24 pilots used one 120-second pair per map and host combination. The openings are separate local joins. Bot_Lilitari's RNG seed stream was 17711, shared across pilot screens. The two exploratory expansions used stream 17712 and eight 150-second pairs each. Selection required an increase in kills minus deaths under both host roles in the four-pair screens. P12 alone cleared that filter. Its four-pair score moved from 4/9 to 5/5. Its separate exploratory expansion moved from 13/27 to 9/18. No scouting or expansion samples appear in the challenge table.

The selection table reports each pilot, source SHA-256, pilot totals and paired changes. Pilot 18 had one peer timeout before the first continuation ended. A fresh join for that single pair reused its planned roles, map, seed and arm order. The challenge outcome below includes all planned pairs. All challenge pairs completed on their original start.

The supplied patch applies to v176's src/AI/jkBotSbx.inc and reproduces the exact P12 source tested. In a recognized Maul mirror, it broadens Grip aim tolerance from 15 to 26 degrees, shortens the maximum request from 0.46 to 0.145 seconds, and reserves Force for Grip. It uses a predicted separation band of 0.69 to 0.83 units. A literal constant in the experimental condition makes that spacing active whenever the matchup, Grip inventory and movement checks qualify, including when mana is low. The original movement and action safety checks remain. The policy patch excludes the laboratory code.

## Held-out challenge

Bot_Lilitari is dark-side rank 8, red Maul staff. Bot_JanOrs is light-side rank 8, green, with the indicated stance. Identities and Force builds stay with their seats. Both players use the same competitive 24-star budget. Each new game runs two sequential continuations from a single native join on isolated loopback. Policy 0 selects frozen v176 Lily, and policy 1 selects the P12 bodies of the two changed functions. A separate frozen v176 Jan runs in both. The A/A rows use policy 0 twice. RNG seeds apply to Lily at control frame zero. They do not recreate a full join state. Both arms receive identical instrumentation. Each map by host cell in the Maul challenge includes six pairs, three with each policy running first.

| Group | Pairs | v176 kills/deaths | P12 kills/deaths | Net change | Higher / equal / lower |
| --- | ---: | ---: | ---: | ---: | ---: |
| Maul staff | 24 | 63/88 | 32/78 | -21 | 5 / 3 / 16 |
| The Valley of the Jedi Tower | 12 | 35/55 | 18/46 | -8 | 3 / 1 / 8 |
| Battleground Jedi | 12 | 28/33 | 14/32 | -13 | 2 / 2 / 8 |
| Lilitari hosts | 12 | 35/40 | 13/39 | -21 | 1 / 0 / 11 |
| Jan hosts | 12 | 28/48 | 19/39 | +0 | 4 / 3 / 5 |
| Long Kyle | 4 | 13/4 | 13/4 | +0 | 0 / 4 / 0 |
| Sariss staff | 4 | 5/6 | 6/6 | +1 | 1 / 3 / 0 |

Net is Lily's kills minus her deaths. Higher, equal and lower count paired net changes. Host and map rows describe the same 24 Maul pairs. Long and Sariss are separate checks of whether the experimental rules stay inactive.

| Event totals in 24 Maul pairs | v176 | P12 |
| --- | ---: | ---: |
| Lilitari retreat frames | 4,607 | 56,823 |
| Lilitari Grip activations | 107 | 133 |
| Jan HP lost to type 8 damage | 1,880.13 | 2,432.22 |
| Jan healing activations | 20 | 24 |
| Lilitari standing hooks | 234 | 60 |
| Jan HP lost near Lilitari hooks | 2,701.89 | 731.00 |
| Jan standing hooks | 460 | 991 |
| Lilitari HP lost near Jan hooks | 5,865.47 | 6,287.63 |
| Jan HP lost to blades | 4,124.53 | 2,194.54 |
| Lilitari HP lost to blades | 4,915.69 | 2,467.41 |

The A/A controls matched 8/8 gameplay traces and 8/8 traces including network totals. The Long and Sariss controls matched 7/8 gameplay traces and 2/8 traces including network totals. The 40 pairs comprise 1,382,400 control frames and 3,456,000 physics steps over both seats and continuations at 60 and 150 Hz respectively. Network totals can differ at shutdown without changing gameplay. The trace comparison covers recorded events and score totals.

The Long controls matched in all four pairs. Sariss matched in three of four. In guard pair 3 (Tower, Lily hosting) the score changed from 0/1 to 1/1. The first differing recorded Lily command was a retreat on frame 104. Jan's local Sariss stance confirmation was logged between frames 120 and 134 in the frozen continuation. This is consistent with an opening stance transition. The logs do not establish the exact cause. That original pair remains in the CSV.

A retreat frame requires a grounded player, a target seen on that frame, horizontal distance below 1.10 units, and final forward axis below −0.30. A command can be blocked. Consecutive frames can describe one retreat. A standing hook is the 650 ms evasion cooldown. A follow-up is a second hook 35–55 control frames later. Associated HP sums non-self type 1 damage 8–26 frames after each hook, capped at remaining HP per event. This timing rule estimates attribution. Connecting, multiple and triple count hooks with one or more, two or more and three or more matching hits. Blade HP uses type 16. Type 8 includes Force damage and does not identify Grip uniquely. Seeing and Blind fields count input requests. The challenge assesses performance against this fixed opponent over these two maps only.
