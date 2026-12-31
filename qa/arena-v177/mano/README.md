# Manowar 3 native personality checks

Three local two-player matches used the merged v177 Linux native client. Its SHA-256 is 5cf48a3e57c3b24b5b8eb56748f8d17d8986644ab90f49c7a2ec07d6070572b6. The receipts identify this build only.

The players used Azlon's Manowar 3 rules on retail JKM_MP maps in Personalities mode, rank 7, classic hits, with per-session navigation. Each practice ran inside its own Linux network and process namespaces with loopback as the only interface. The two 34-second runs on mdm14_throne covered all four classes. A 58-second K5 pair put Alliance and VanGuard on a map with more uphill routes. A two-second warmup followed both joins. Live samples use the stated window. Class, input, effect and frame observations cover the complete client logs including startup, host wait, warmup and respawns. These checks establish operation on native clients. They do not measure comparative player strength.

## Identity and evidence

GUI_PERSONALITY1 through GUI_PERSONALITY4 in ui/jkstrings.uni supply the display names. The mapping follows misc/models.dat and the mod's misc/per files. The launcher uses native MotS class names for the saved character. In the table, the final column lists observations on mdm14_throne.

| Display name | Native class | First weapon | Observed |
|---|---|---:|---|
| Jedi | jedi | 131 | Speed, Protection and Chain Lightning active, saber trigger input |
| Mandalorian | bounty | 122 | Push, scanner activation, one jetpack cycle, cannon energy use and a rocket dart |
| Alliance | scout | 123 | Jump and Persuasion active, rank 4 Seeing assigned, rifle and manual sequencer trigger inputs |
| VanGuard | soldier | 132 | Two confirmed returns, rocket dart and repeater inputs |

On Throne, VanGuard recalled from 3.857 and 1.711 world units away to within 0.001 of each marker at the logged precision. The Mandalorian used four energy per observed cannon shot. A dart is corroborated by the rail inventory dropping one unit. The grapple key was available in all six seats. These routes did not exercise its pull or release. The run did not check visual-only controls such as the spy camera.

## Offline check

Run `python3 -B verify.py` here using Python 3.9 or newer. The script checks the file hashes, exact mod identities and starting equipment, identifies both players in every game, and recomputes summary.json from practice.json. The initial weapon is the actual native weapon bin. Inventory keys use the active native control index, with -1 for unavailable. The first entry of opening_stars represents Force bin 21. The lowest bit of each active mask represents the same bin. Weapon inputs show trigger attempts. Neither a trigger attempt nor ammo consumption proves damage.

Movement samples count nonzero steering requests. The live sample count covers living player heartbeats in the measured interval. Frame timing uses complete BOT_CADENCE reports. Each log_sha256 identifies the original uncompressed client log retained privately. This verifier checks the exported observations for consistency. It cannot recreate the matches without the client, retail data and mod. No game data, personal paths, account details or runtime files are included.
