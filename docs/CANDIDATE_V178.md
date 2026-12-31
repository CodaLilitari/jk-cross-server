# Candidate v178 · ManoWar flight and objective modes

The Linux x86-64 JKZone client adds fuel-aware jetpack controls and checks whether a room’s maps and inventory support its game mode. The controller checks the ground before climbing, limits thrust in zero gravity and reads the motor state when a position correction changes the gravity flag. On Bridge Challenge, the bot lines up with the lobby doorway and jumps the sill after matching the map, doors and team markers. SBX combat remains at v176.

## Hosting and joining

Use the [native JKZone launcher](../bots/README.md#native-headless-jkzone-launcher-botsjkzone) with your own game and mod files. Add the matching options to the host or join command.

| Game | Options | Files under the rules directory |
| --- | --- | --- |
| Jedi Knight | `--gameplay-mod manowar2 --mod-dir "$MW2"` | ManoV2.gob and ManoSk2.gob |
| Mysteries of the Sith | `--gameplay-mod manowar3 --mod-dir "$MW3"` | Mano3sk.goo and Mano3sd.goo |

Keep levels separate from the rules. Pass a custom episode with `--episode-gob`. All maps in a host playlist must match the mode. When timing a private practice, `--wait-for-roster` starts the timer after the requested players join. Earlier seats can already move.

| Mode | Games | Setup |
| --- | --- | --- |
| `--mode dm` | Both | JK uses full Force guns. MotS uses Personalities. |
| `--mode tdm` | Both | Team skins take priority. Use `--friendly-fire` to enable team damage. |
| `--mode ctf` | Both | Supply a CTF episode. For MotS Bridge Challenge, use the matching CTF rules. |
| `--mode ktfy` | MotS | Use the objective inventory and let the mode assign the teams. |
| `--mode ktfy-friendly` | MotS | Enable friendly hunters in the same objective mode. |

ManoWar 3 accepts **Mandalorian**, **VanGuard**, **Alliance** and **Jedi**. For example, `--personalities red=Mandalorian,lily=VanGuard` sets two seats. [Bot difficulty](../bots/README.md#bot-difficulty) follows the bot profile even after a class override. To request an optional Red model for a compatible seat, supply a pack containing `redmandot.3do` and add `--mandalorian-red SEAT`. No game, skin, map or mod archive ships with this update.

Keep WBW CTF and KTFY inventories separate. They assign different objects to bin 81. A mismatched rules pair can otherwise start with the wrong objective.

## Purgatory and ManoWar combat

The Linux JKZone client recognizes SM Sith Lord’s Jedi Knight map by JKL name, geometry counts and one of three exact file hashes. On those revisions it waits through scripted transfers, jumps clear of the graves, avoids known hazards and swims to a wide bank if it falls into the pool. Only the enhanced 31-start revision enables the route from the northern field through the bowl to the tower. Combat takes priority over that route. The level controls spawn placement. Supply the episode separately.

Set `ADJOIN_PURG_TRACE=1` for sector transitions and return attempts. The `BOT_RESPAWN` line reports the first live tick with life number, time, sector, mask and position. This records where a bot reappears even if it dies and returns in the same sector.

The controller checks the loaded ManoWar 2 COG bindings before treating weapon 7 as a concussion cannon or using a remapped Force key as a wrist launcher. It checks blast clearance, leads visible pilots and looks for a reachable landing when braking near a drop. ManoWar 3 pilots can switch to automatic fire beyond freeze range and move closer before attempting a shatter.

## Spectator uploads

The revised host sends custom assets to the spectator feed in independent 1 MiB blocks. The host tries level 6 raw DEFLATE and sends the original bytes if compression does not shrink the block. Up to two HTTP connections share one budget of 1 MiB/s of encoded data by default. A busy response (HTTP 409, 425, 429 or 5xx) triggers backoff and serial uploads for the rest of that asset. For transient connection failures the host opens a fresh connection and retries the same block, preserving the progress already made. See the [host setting](../bots/README.md#native-headless-jkzone-launcher-botsjkzone) for tuning. The original stream hashes, map files and mod fingerprints stay the same.

The [spectator receipt](../native/jkzone-mots-fixes-v178-spectator.json) records the feed update. The [field receipt](../native/jkzone-mots-fixes-v178-field.json) records the subsequent controller update. That step replaces only `jkBot.c.o`. All 330 other kit members, including the feed, match the spectator build. The standalone feed tests check compression, raw fallback, rate bounds and pacing.

The [current receipt](../native/jkzone-mots-fixes-v178-build.json) covers the final session update. Leaving a room and handling incoming feed commands now use the same connection lock. New feed sessions track uploads separately, so a cancelled transfer cannot suppress a new request for the same asset. Verbose network logs show only the incoming lobby command name. The update replaces `jkzone_net.cpp.o` and `jkzone_feed.cpp.o`. The other 329 kit members, including the field controller, remain byte-identical.

## Evidence and limits

The [ten recorded rooms](../qa/arena-v178/native-proof/README.md) used the original v178 binary and practice launcher before the spectator update. The [original build receipt](../native/jkzone-mots-fixes-v178-gameplay.json) identifies that launcher separately from the integrated launcher with Elite defaults. Both games reached the timer in DM, TDM and CTF. MotS also covered both KTFY variants, all four personalities and zero gravity. In the original custom manoctf C1 case one guest remained unassigned. The private episode correction is separate. The runs did not establish a flag capture, a complete carrier cycle or a win-rate increase.

The [jetpack observations](../qa/arena-v178/jet/README.md) cover separately identified builds. They show lift, fuel use and motor stops. Recovery from deep shafts remains inconsistent. In the integrated zero-gravity trial both players stayed in their starting sectors.

## Offline verification

From the project root, run the following checks with the project Python dependencies installed.

    python3 -B qa/arena-v178/verify.py
    python3 -B -m unittest tests.test_gameplay_mods tests.test_jkzone_roster_timer tests.test_manowar3 tests.test_manowar_modes tests.test_native_jkzone_launcher

See the [build guide](../native/README.md#native-headless-jkzone-build-openjkdf2-mots-fixes) for source replay and relinking. The [v177 report](CANDIDATE_V177.md) retains the earlier controller and launcher history.
