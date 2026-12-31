# Native ManoWar 2 and 3 private practice on v178

Run `python3 -B verify.py` from this folder with Python 3.9 or newer. The offline check compares local file digests, validates the ten recorded configurations and recomputes the summary from the exported samples. This archive omits game assets, executable files and raw private logs. Log and session digests identify the retained originals. The verifier checks this extract for consistency and cannot independently authenticate the original matches or reproduce them from this archive alone.

## What ran

One private room at a time ran inside a fresh Linux network and PID namespace. The runner enabled only the loopback interface, checked the interface list and verified the local mock relay address. The launcher disabled direct connections, navigation memory and taunts. All ten sessions ended at the roster timer, with 234 requested seconds total. Joined clients reported -15 when the host stopped the processes at the timer. The host and early guests can be active during roster wait. Client times are local and include this earlier play, so they cannot be subtracted across clients.

| Case | Test | Seconds | Observed result |
| --- | --- | ---: | --- |
| wbw | ManoWar 3 CTF, Bridge Challenge | 20 | Red joined team 1 at 2.938 s, Lily team 2 at 3.769 s. Both reported the other team model. |
| stock | ManoWar 2 CTF, JK1CTF C3 | 22 | Red joined 1 at 7.189 s, Lily joined 2 at 6.837 s. |
| c1 | ManoWar 2 CTF, manoctf C1 | 32 | **Partial.** Red joined team 1. Lily remained team 0 with the join objective despite having a team 2 request. Her first sampled sector was 261 in the base. Red started in lobby sector 513. This captures the behavior of the original episode and records the map and archive digests for comparison with any later fix. |
| dm2 | ManoWar 2, CC | 20 | Lily observed Red's redmandot.3do. Red engaged the motor three times and logged two shutdowns. The timer ended with the third burst still active. |
| dm3 | ManoWar 3, Cave2 | 20 | Lily's Alliance client observed Red's redmandot.3do. Neither player ignited a jet. |
| tdm2 | ManoWar 2, M_Boss17 | 20 | Lily and Red were assigned 1 and 2. Both used jets. Red died once and one engagement has no matching shutdown record. |
| tdm3 | ManoWar 3, Freezer | 16 | All four classes loaded. VanGuard and Jedi joined team 1. Mandalorian and Alliance joined team 2. Red had five engagements, five shutdowns and a later grounded sample after each burst. |
| ktfy | ManoWar 3, K5 | 35 | Normal hunters reported 0x285. Both clients identified the Ysalamiri. Red's kill and Lily's death are combat events. |
| friendly | ManoWar 3, K1 | 29 | Friendly hunters reported 0x287. Both clients identified the Ysalamiri and registered team 2. |
| gravity | ManoWar 3, M3Gravity | 20 | Both clients sampled world gravity 0. Red engaged and stopped eight times. Z rose from 2.54 to 15.284 with drift. Neither player changed sector. |

The Challenge approach is limited to the ManoWar 3 map and scripts, the six doors, flag markers 789/787 and the unassigned lobby approach in the first nine seconds. No CTF client reported an ignition or sampled a running motor before joining. All sampled CTF flags remained home. The capture objective records navigation intent. There is no demonstrated flag capture or confirmed KTFY carrier cycle here. These short runs check mechanics, class selection and team entry. They do not establish match balance, rendered appearance, public network behavior, universal map support or repeatability of any particular timing.

## Reading the data

`runs.json` stores the requested host options, native mode, gameplay mod, episode and input digests by case. Native mode can be ff-guns or personalities under the dm and tdm launcher aliases. Use runtime scope, mode flags and team traces to distinguish them. The WBW case mounted a distinct CTF skin archive. Team scripts can change a selected player model after spawn. Peer model observations come from the other connected client.

Each client's event list contains selected native mode, class, peer and controller messages. Navigation rows hold local seconds, team, objective, validity, personal score, red score, gold score, carriers and flag home status. They retain transitions plus the final sample. Jet rows hold seconds, life, Z, vertical velocity, attached, actor gravity flag, wet, pending, fuel, motor, fire, X and Y. World gravity is a separate value in the mode events. Powered rise uses the highest sampled Z while the motor was on minus ignition Z. Grounded-after-motor counts bursts with an attached, motor-off sample later in the same life before the next start. These measurements cannot separate jet lift from jump velocity, terrain or drift. Fuel minima may reflect damage.

The summary uses all complete native cadence windows including join time. Across 33,139 frames in 556.136 client seconds the pooled rate was 59.588 FPS. There were 50 frame intervals over 33 ms and 12 over 100 ms. Yun's first window in four-seat TDM ran at 32.31 FPS with a peak interval of 1,302.11 ms. His next two windows were both 60.00 FPS. Headless cadence measures simulation, not GPU rendering.

Excluding the first complete cadence window of approximately five seconds from each client leaves 26,700 frames over 445.995 client seconds, or 59.866 FPS. There were 26 intervals over 33 ms, 24 over 50 ms and 6 over 100 ms. The maximum remaining interval was 269.13 ms in K5 on Red. Yun recovered to 60.000 FPS over 602 intervals with a 55.01 ms peak.

Yun's largest gap coincided with joining Freezer as the fourth client. The first BOT_RED_APPLY and following BOT_RED_STATE entries were 1,307.57 ms apart on the monotonic clock. Game time moved from 2 ms to 19 ms. Yun's model changed from kk.3do on team 0 to kyX0.3do on team 1. All three peers logged events during that interval. See join_gap in runs.json. The events bracket more work than the cadence counter, which explains the small time difference. These traces locate a client startup stall but cannot identify its specific cause.

## Repeating the procedure with local assets

Use matching native binaries, launcher, archives and private stock files. The build applied the v178 delta to a clean v177 AI copy, compared the source replay and compared the resulting executable to an independent original-object relink. Harness and build digests are under harness_sha256. Each case records input filenames and SHA-256 values under bound_files. The launcher, engine and mod archive digests were checked at start. Episode and harness digests were checked at export.

In a new loopback-only namespace start tests.jkzone_mock_lobby on 127.0.0.1 with an ephemeral port and read its local relay URL. Set JK_BOT_ELITE=1 and ADJOIN_RED_TRACE=1. Append the exact options array for the case as individual arguments to the command below. Resolve any episode-gob basename to the corresponding local archive. Select the normal ManoWar 2 rules for JK, the CTF-compatible ManoWar 3 rules for WBW and normal ManoWar 3 rules for the other MotS rooms.

    python3 -B -u -m bots.jkzone host --relay "$LOCAL_MOCK_RELAY" --room-name Practice \
      --runtime "$PRIVATE_RUNTIME" --no-nav-memory --no-taunts --no-direct \
      --wait-for-roster --stats-interval 0 --stagger 0.25 \
      --gameplay-mod "$GAMEPLAY_MOD" --mod-dir "$RULES" --data "$GAME_DATA" \
      --engine "$ENGINE" [case options]

Keep the namespace isolated. Do not substitute a public lobby.
