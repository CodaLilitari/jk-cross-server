# Manowar 2 and 3 jetpack checks

These are private native two-player flight checks. They establish which actions occurred. One pair per build and map cannot establish a general improvement in combat or navigation.

## Reading the receipts

Run Python 3.9 or later with the following command from this directory.

    python3 -B verify.py

The verifier checks file hashes, repeats the flight counts from the exported observations, checks the map and mod hashes across the matched cases, and checks the Red skin in both clients. Each game records the client SHA-256 and mounted archives. Each seat records the SHA-256 of the original uncompressed private log. The original logs, game and mods are excluded. This is a consistency check on the observations, not a deterministic simulation.

Each pair ran alone in an isolated loopback network with a local mock relay and classic hit rules. Each named duration starts two seconds after both clients joined. The live seat counts are heartbeats from that window. Flight events and complete frame reports cover the whole log including host wait, warmup and shutdown. Startup wait varies. Movement and spawns are unscripted.

| Game and build | Tag | Attempts | Reported off | Motor stopped | Dry landing | Rise at least 0.25 and dry landing |
|---|---|---:|---:|---:|---:|---:|
| JK v177 | control2 | 9 | 8 | — | — | — |
| JK v177 with observation only | trace2 | 8 | 6 | 6 | 6 | 6 |
| JK P3 | final2 | 7 | 7 | 7 | 7 | 7 |
| MotS v177 | control3 | 5 | 5 | — | — | — |
| MotS v177 with observation only | trace3 | 6 | 6 | 6 | 4 | 3 |
| MotS P3 | final3 | 2 | 2 | 2 | 2 | 1 |

Each row used a 38-second window. JK used the original Manowar 2 rules on JK1MP m_boss17 in FF guns at rank 8. MotS used the original Manowar 3 rules on JKM_MP mdm14_throne in Personalities mode, two Mandalorians at rank 7. No player, Force or inventory state was assigned by the AI.

P3 is an isolated AI build on the v177 engine. P4 changes only the zero-gravity controller. P5 adds peer model diagnostics and a model type check to P4. Neither P4 nor P5 changes normal-gravity flight decisions. The SHA-256 in each case identifies the actual build tested, independent of any later integrated build.

The P3 JK pair recorded seven peaks 0.669–0.952 world units above launch. Six flights included an airborne fire input. In MotS one flight rose 0.694 and ended 0.451 higher. The other was an emergency arrest followed by 18.4 seconds of powered descent into a shaft, about 15.6 units below launch. Its motor stopped after landing but it is not a useful ascent. A similar descent remained in progress at the end of peer3. Deep shaft recovery remains unresolved on Throne.

## Extra maps and models

* Obelisk used manodm.gob in ctrlobelisk and dm2. Although the episode contains jp_fwd.cog, the mounted Manowar 2 rules resolved bin 118 to item_breather.cog. The released build flew there. The 18-second candidate route had no launch.
* Gravity used M3Gravity.goo. The unmodified build had no launches in ctrlgravity. In finalgravity P3 saw the gravity flag return while its own engine remained on. The affected host's fuel declined to 261. In verifygravity P4 reproduced the abrupt position change and stopped the motor correctly, completing 11 cycles and ending at 468. P5 completed three cycles in fixedgravity. Ground contact is not the success criterion in a zero-gravity world.
* peer2 and peer3 used the separate Mandalorian Red packs and P5. In both cases the host's current model and the second client's remote model for slot 0 were redmandot.3do. This checks native model selection and replication. No rendered image was assessed.

## Metric definitions

An attempt starts at the controller's ignite event. Reported off uses its off event. The released build has no COG value trace. In instrumented cases a confirmed motor stop requires the local player's is_on to change from one to zero. A dry landing additionally requires attachment, restored gravity flag and a non-underwater sector in the same life before the next ignition. The peak is sampled relative to launch through landing or the last sample of an incomplete flight. The 0.25-unit threshold is a descriptive screen for appreciable lift. It does not imply reaching a waypoint. A weapon trigger does not prove a hit. Fuel loss includes damage that sets the reserve to 75, so it cannot be treated as burn rate alone.

The compact sample arrays in flights.json use the following field order. Event objects come from native BOT_MANOWAR output.

    t, life, z, vz, ground, gravity_flag, wet, pending, fuel, motor, up, down, cut, fire
