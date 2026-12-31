# JKWeb multiplayer bots

**Bot difficulty.** JKWeb hosts and joiners default to **Elite**, the highest
setting. Only Scout Trooper (`scout_trooper`) uses **Standard** to temper his
sniping. Assigning another bot the `scout` class keeps that bot on Elite.
[Difficulty and Force settings](../bots/README.md#bot-difficulty)

## Join an existing JediKnight.Zone game

Use Python 3.11 or newer, a WebGL 2 browser, and a local installation of Jedi Knight: Dark Forces II. From the repository root, install the browser launcher's dependency and list currently advertised games.

```sh
python -m pip install "aiohttp==3.14.5"
python -m web_bots.join_room list
```

Pick an entry with an open slot and `"unavailable": null`. In this example, replace `42` with its numeric `id` and the two paths with your installed game directory and a writable location for the bot's local session.

```sh
python -m web_bots.join_room join --room-id 42 --seat boba --data "/path/to/Jedi Knight" --runtime "/path/to/bot-runs"
```

Open the printed `page` URL in the browser. Use **Open engine credential** to select the exact local JSON file named by `credential`. Keep the command running while the bot plays. Look for the bot's name on the host's **Player Scores** screen. Close the bot tab to leave the game, then stop the launcher with Ctrl+C.

Choose `lily`, `red`, `lilivane`, `biddy`, `t800`, or `crownbraid` for the six identities from the JHS recording. The room launcher also offers `boba`, `jan`, and `yun`, and the Mysteries of the Sith specialists listed under [MotS rooms](#mysteries-of-the-sith-mots-rooms). For an unmodified host, these identities use stock appearances. For example, `--seat red` appears as `Bot_Red` with the stock Mandalorian model. The bot joins the selected room as a player, using the rank advertised by the host. Add `--sabers-only` to restrict its weapon choices. For a room using a custom map, supply its matching installed episode or add `--episode-gob "/path/to/episode.gob"`. The launcher checks the GOB name and the advertised JKL. The browser uses this project's WebAssembly controller. The pickup-versus-fight weights and the mapped JHS entrance described in the native arena studies run in the native client.

This path supports open, full-game Jedi Knight and Mysteries of the Sith rooms on the Zone's WSRelay netcode 2. The room list explains exclusions such as a full session or a password. A room that runs a host mod is listed as unavailable until you supply the same mod; see [Mods and Saber Battle X rooms](#mods-and-saber-battle-x-rooms). Demo and Imperial Network Protocol sessions use different game or connection paths; for headless Linux hosting or joining without Chromium/Xvfb (including Free Demo Room matches via `--demo`), see the [native headless JKZone launcher](../bots/README.md#native-headless-jkzone-launcher-botsjkzone). The player reads their own game assets locally. For testing on your own relay, append `--relay ws://127.0.0.1:PORT/relay` to both commands. [JediKnight.Zone game rooms](https://jediknight.zone/) · [Upstream lobby protocol and deployment](https://github.com/tristamus/jkdf2mp-bb-server/blob/main/cloudflare/README.md)

We checked public room discovery against JediKnight.Zone. We tested joining and moving on a local copy of its relay with the unmodified deployed browser client hosting Nar Shaddaa Loading Terminal. The host and bot appeared together on the stock scoreboard. The public lobby had no advertised games at the time of the discovery check. [Host’s Player Scores screen](../docs/images/jkweb-stock-host-scoreboard.png) · [Match evidence](../qa/adjoin-arena-jkzone-join.json)

## Host a headless game

For a headless match on a loopback relay, the host can select a stock episode
and level. This example opens the first stock CTF map with no Force and guns.
The bots request alternating team entrances by player slot. The map's stock
scripts assign teams and handle flags and scoring.

```sh
python -m web_bots.headless host --relay ws://127.0.0.1:8080/relay \
  --episode JK1CTF --map c1.jkl --mode nf-ctf --host-seat lily --seats t800,red,yun \
  --room-name CtfPractice --data "/path/to/installed/JK" --runtime "/path/to/private/runs" \
  --chrome "/path/to/chrome"
```

For private accelerated practice, the headless host supports a separately
built engine with `--practice-rate 4` and an owner-clock budget such as
`--game-seconds 60`. [Build instructions and measured speed](../docs/FAST_TRAINING.md#private-jkweb-practice)

For Jedi's High School, use `--episode-gob "/path/to/jhs.gob" --map jhs.jkl`.
The host and the joining browsers use the operator's local episode.
`headless join` and `join_room join` can also mount the selected room's
locally supplied episode. They read the selected room's Force rank from
JKWeb's lobby entry before choosing the NF or FF navigation weights.
Intermediate or unavailable ranks still allow ordinary play and leave
the persistent NF and FF banks untouched.
Each seat reports its navigation memory as `enabled`, `disabled`, or `degraded`
in `/status`. A damaged database affects its own seat only. After repairing
that seat's database, opening its browser again retries the connection.
The browser host enables teams for `--mode ctf` (full Force, rank 8) and
`--mode nf-ctf` (no Force, rank 0) on both stock `JK1CTF` and custom `TYPE 8`
CTF episodes (`--episode-gob "/path/to/DralCTF.gob"`). Four seats default to
alternating Red (`1`) and Gold (`2`) across `[host_seat, *seats]` (`2v2`);
override per seat with `--seat-teams lily=1,red=1,t800=2,yun=2`.
`--mode ff-sabers` or `--mode nf-sabers` sets the bots' weapon rules.
The separate `--model-gob` option supplies roster artwork.

### Match length and map rotation

`--seconds N` stops the launcher N wall-clock seconds after the join phase
(default 600). `--game-seconds N` stops once every requested seat has advanced
N seconds on its own game clock; use it with `--practice-rate`.
`--join-timeout N` bounds the join phase (default 180 seconds).

`--score-limit N` sets the stock score limit for each map, from 1 to 999. The
default, 0, sets no limit. With `--cycle-maps`, reaching a limit advances the
room to the next map in the episode. Without it the match ends after one map.
`web_bots.serve` accepts both options.

`--max-players N` sets the room size from 2 to 16 (default 12). Without
`--relay`, the launcher uses the public JediKnight.Zone relay, and hosting
there requires `--public-room`: the room is then listed in the lobby and
counted on its leaderboard. Name a loopback relay for private matches.
`--practice-rate` is accepted only on a loopback relay.

### Display and rendering

| Option | Default | Effect |
|---|---|---|
| `--display headless\|xvfb` | `headless` | `xvfb` runs Chrome on a private Xvfb display, which must be installed. `--xvfb-display N` picks the display number. |
| `--software-gl` / `--no-software-gl` | software | Software rendering needs no GPU. `--no-software-gl` uses the machine's GPU. |
| `--joiner-no-render` / `--no-joiner-no-render` | on | Joining seats skip 3D drawing. The host seat always draws the full scene. Turn this off to watch or record a joining seat. |
| `--width N`, `--height N` | 480, 300 | Page size for each seat. |
| `--fps-cap N` | 0 (off) | Limits each page to N animation frames a second. |
| `--raster-threads N` | 0 (Chrome's default) | Passes `--num-raster-threads` to Chrome. |
| `--netlog` | off | Writes each engine network-log line to the seat's console log. |
| `--exit-on-drop` / `--no-exit-on-drop` | on | Exits non-zero if Chrome disconnects or the host seat crashes or drops. |

### Watching a public game with custom skins

Open **Watch** on the room in the [Zone lobby](https://jediknight.zone/).
The direct link is `https://jediknight.zone/#watch-ROOM_ID`. The 3D viewer
uses a spectator connection and leaves the player slots available.
On a phone, extract your own Jedi Knight game files first. Tap **Watch in the
game**, then choose the parent folder containing `Episode` and `Resource`. Keeping
the files saved in the browser lets you watch later matches on the same device.

A public `web_bots.headless host` with `--model-gob` serves the requested
roster through the Zone's room-scoped host upload. The engine packs the mounted
mod and substitutes references for original game resources. The Python host
sends those blocks using the upload ticket issued for its own room. Keep that
ticket private. Match logs report `spectator_roster_sent` after the Zone accepts
every block. To verify the viewer, open the official **Watch** page in a fresh
browser profile with only the stock game files, let it get the mod, and check
that the camera follows a player in motion.

For new six-character 16-bit cosmetic games, mount the matching
`BGJ-Six-R4-16.gob` on both peers. R4 supersedes R3 for Darth Lilitari's
in-game idle animations. Future roster builds should install her retail
`3do/world/dlil.3do` as `3do/dlil.3do` in the cosmetic archive. R4 carries
the earlier Biddy and Lilivane models, whose stock weapon animations can
still affect parts of their bodies.

Two-seat loopback trials exercised the original JHS episode with the 16-bit
roster, both no-Force deathmatch formats on Canyon Oasis, and C1 with bots
on opposing stock teams. Both C1 browsers reported the same two red-team
captures. The receipt includes per-seat models, camera flags, weapon inputs,
coach acknowledgments and native item-collection events.
[Browser gameplay and rebuild receipt](../qa/jkweb-competitive-rebuild.json)

In a 100-second C2 no-Force sabers match, both clients reported three Red
captures and one Gold capture. On C3, two 105-second full-Force matches
(sabers and guns) reached opposing team assignment and moved toward the
enemy flag. Both ended without a recorded capture. On the guns run both
players stayed in the same respective sectors over their final five
ten-second checks. [Windows C2 and C3 match telemetry](../qa/windows-stock-ctf-c2-c3.json)

## Mysteries of the Sith (MotS) rooms

The same JS/WASM engine runs MotS when `--game mots` is selected (or inferred):
each seat boots with `-motsCompat`, and the launcher mounts the retail `.GOO`
files under `/mots` (`resource/Jkmres.goo`, `resource/JKMsndLO.goo` or
`JKMsnd.goo`, `resource/jk_.cd`, `episode/JKM_MP.goo`, plus `JKM_KFY.goo` and
`JKM_SABER.goo` when installed). File names are matched case-insensitively, so
a CD-style `JKMRES.GOO` tree works unchanged. JK1 rooms keep every `/jk1` path.

```bash
# Personalities: one class specialist per class (Jedi, Bounty Hunter, Scout, Soldier)
python -m web_bots.headless host --mode personalities --host-seat mara \
    --seats boba,jan,imp_commando --relay ws://127.0.0.1:8080/relay \
    --data "/path/to/MotS" --runtime runtime/headless
# Kill the Fool with the Ysalamiri (JKM_KFY k1.jkl), classes chosen per seat
python -m web_bots.headless host --mode ktfy --seats red,biddy \
    --personalities lily=jedi,red=bounty,biddy=scout --relay ... --data ... --runtime ...
# Join any listed JK or MotS room; MotS modes are decoded from the room entry
python -m web_bots.join_room join --room-id 42 --game auto --personality soldier \
    --data "/path/to/MotS" --runtime runtime/join
```

| Option | Effect |
|---|---|
| `--game jk1\|mots` (host) | Defaults to `jk1`; `mots` is inferred for `--mode personalities`/`ktfy` or a `JKM*` episode. |
| `--game auto\|jk1\|mots` (join) | Default `auto` accepts both games and queries `list mots` for MotS rooms. |
| `--mode personalities` | MotS class mode (`MultiModeFlags` bit `0x1000` clear, rank 7). Defaults to `JKM_MP` `mdm02_freezer.jkl`. |
| `--mode ktfy` | Kill the Fool with the Ysalamiri on `JKM_KFY` `k1.jkl`; ranked Jedi unless `--personalities` is given. |
| `ff-sabers` / `nf-sabers` with `--game mots` | Saber-only `JKM_SABER` `MSB1_Home.jkl` when installed, else `JKM_MP`. |
| `--personalities seat=class,...` | Per-seat class (`jedi`, `bounty`, `scout`, `soldier`), or a plain class list in seat order (host first). Unlisted seats use their specialist class, then a balanced rotation, so four seats show all four classes. |
| `--episode-archive FILE` | Local `.gob`/`.goo` episode (`--episode-gob` still works). |
| `--personality CLASS` (join_room) | Class for the single joining seat in a Personalities room. |

Joiners decode the room's `jkMultiEntry`: `JKM_KFY` → `ktfy`; `0x1000`
clear → `personalities`; `0x2000` → `ff-sabers`/`nf-sabers`; otherwise
`ff-guns`/`nf-guns` (`nf` when `maxRank == 0`). Every
seat wears a retail `models.dat` skin of its class: the MotS specialists
(`mara`, `dark_mara`, `luke`, `vader`, `bossk`, `ig88`, `greedo`,
`scout_trooper`, `tie_pilot`, `cyborg_scout`, `imp_commando`, `stormtrooper`,
`rebel_cmdr`, `imp_admiral`, plus `boba` and `jan`) wear their own, and JK1
seats map to the closest MotS body (`lily` → Dark Mara, `t800` → Red1Eye,
`yun` → Yun). Each seat gets `JK_BOT_PERSONALITY` and
`Module.jkBotConfig.personality`. Ranked rooms always send `auto`.

## Mods and Saber Battle X rooms

`web_bots.headless host`, `web_bots.serve`, `web_bots.headless join` and
`web_bots.join_room join` can mount a mod into every local seat. Give exactly
one mod source.

| Option | Mod source |
|---|---|
| `--mod-gobs A.gob B.gob ...` | Mod archives in priority order, highest first. They are combined by JKWeb's overlay rules, including its merging of `ui/jkstrings.uni`, `misc/models.dat` and `misc/sabers.dat`. |
| `--mod-pack FILE` | One mod pack in the form JKWeb builds. |
| `--mod-dir DIR` | An unpacked mod folder. |
| `--model-gob FILE` | One cosmetic archive, as described under [Start the arena](#start-the-arena). |

`--mod-name NAME` sets the name shown in the lobby, up to 63 ASCII characters.
The launcher computes the fingerprint JKWeb computes for the same files and
advertises it with the room. The mod itself comes from you; none is included
in this repository.

To join a room that runs a mod, mount the same mod. The launcher compares its
fingerprint with the room's and refuses to join when they differ. `--allow-mod`
only stops `list` and `join` from excluding modded rooms, and any mod source
implies it. A room that requires the MotS Remastered pack is refused.

This example hosts a two-seat Saber Battle X match on Nar Shaddaa Loading
Terminal from the mod's own two GOBs.

```sh
python -m web_bots.headless host --relay ws://127.0.0.1:8080/relay \
  --mod-gobs "/path/to/001-SBX Dual Sabers.gob" "/path/to/002-SBX-JK v31.gob" \
  --mode ff-sabers --episode JK1MP --map m2.jkl --host-seat lily --seats t800 \
  --sbx-styles lily=staff-maul,t800=dual-boc --saber-colors t800=blue \
  --data "/path/to/installed/JK" --runtime "/path/to/private/runs" --chrome "/path/to/chrome"
```

### Saber Battle X

The engine recognises Saber Battle X (SBX-JK v31, with or without SBX Dual
Sabers) from the mounted mod and switches the bots to its rules: sabers only,
SBX stances, and SBX moves and Force powers. `--sbx on` or `--sbx off`
overrides the detection. The default is `auto`. The SBX behaviour runs only
while SBX is active, so stock Jedi Knight and Mysteries of the Sith games are
played as before.

Each bot has a built-in SBX profile. `--sbx-style STYLE` overrides it for
every seat, and `--sbx-styles lily=dual-reverse,t800=single-jerec` overrides
it per seat.

| Style | Saber and stance |
|---|---|
| `auto` | The bot's built-in profile. |
| `single`, `single-classic`, `single-kyle`, `single-ninja`, `single-jerec`, `single-sariss` | The regular saber, in any stance or the named one. |
| `long`, `long-classic`, `long-kyle`, `long-ninja`, `long-jerec`, `long-sariss` | The long saber, in any stance or the named one. |
| `staff-maul` (also `staff`, `maul`), `staff-sariss` (also `sariss`) | The lightstaff in the Maul or Sariss stance. |
| `lily-staff` | Bot_Lilitari's mix of the two staff stances. |
| `dual-boc` (also `boc`), `dual-ja` (also `academy`, `jarkai`), `dual-reverse` (also `reverse`, `rg`) | Twin sabers from SBX Dual Sabers: Boc, Academy or reverse grip. |
| `dual` | Twin sabers, rotating through the three twin stances. A pack without the Academy stance is detected and that stance is skipped. |

An unrecognised style name falls back to `auto`.

`--saber-colors seat=colour,...` chooses blade colours from `red`, `green`,
`yellow`, `blue`, `orange`, `purple`, `dred`, `lblue`, `dpurple` and `silver`.
`--red-sabers` lists the seats that carry a red blade without an override
(default `lily`).

The changes to SBX play in each candidate are in the
[changelog](../CHANGELOG.md) and the
[candidate records](../docs/CANDIDATES_V153_V168.md).

## Private four-bot arena

This launcher runs the bot-enabled **current JKWeb browser engine**. Lily's browser hosts the game and the other three browser engines join through a private instance of the upstream relay. The match runs on stock JK1MP Canyon Oasis. The default is full Force with guns (`ff-guns`). The browser clients execute gameplay and ordinary multiplayer traffic. The external companion can observe or issue expiring strategy requests through a separate local API.

## Start the arena

Use Python 3.11 or later with `aiohttp`, a WebGL 2 browser, an installed copy of JKDF2, and the bot-enabled `openjkdf2.js` and `openjkdf2.wasm` pair from the same build. The default engine directory is `bin/bots-jkweb`. Select another with `--engine-dir`.

Supply `relay/relay.py` from the upstream `tristamus/jkdf2mp-bb-server` revision `642afa116f392e5734bad742bfd77c65119a0c52`. Its SHA-256 is `c7d24a708e90ad827952f11c18f1095fdb37ceb95128f0820b76df481da18619`. It runs locally in a child process. The launcher accepts the script path explicitly. Note: `tristamus/jkdf2mp-bb-server` currently returns HTTP 404, so `web_bots/fetch_relay.py` requires an existing verified local copy of `relay.py`; for local headless testing without `relay.py`, the repository includes `tests/jkzone_mock_lobby.py`.

From the repository root:

```sh
python -m web_bots.serve --data "/path/to/installed/JK" --relay-script "/path/to/relay.py" --runtime "/path/to/private/runs" --room CanyonPractice
```

Choose a match format with `--mode`. Each of the four browsers receives the same format at startup.

| Mode | Stock rank | Bot combat policy |
| --- | --- | --- |
| `ff-guns` (default) | 8 | Full Force and normal stock weapon decisions |
| `ff-sabers` | 8 | Full Force and saber-only weapon attacks |
| `nf-guns` | 0 | No Force and normal stock weapon decisions |
| `nf-sabers` | 0 | No Force and saber-only weapon attacks |
| `ctf` | 8 | Full Force, guns, and Red/Gold CTF teams (`JK1CTF` default) |
| `nf-ctf` | 0 | No Force, guns, and Red/Gold CTF teams (`JK1CTF` default) |

`personalities` and `ktfy` select the Mysteries of the Sith modes described
under [MotS rooms](#mysteries-of-the-sith-mots-rooms). The arena also accepts
`--game`, `--personalities`, `--seat-teams`, `--score-limit`, `--cycle-maps`
and the mod and Saber Battle X options with the meanings given for the
headless launcher. `--tactics-model FILE` mounts a `RED_TACTICS_V2` or `V3`
weights file of at most 64 KB into every seat. `--port N` fixes the game
origin's port; the default, 0, picks a free one.

In full-Force sabers, the bot can still use stock offensive Force powers. The saber restriction governs weapon attacks. Stock game rules still determine what a player can pick up, damage, and how fast a player moves. All four formats disable the bot's fists-as-peace convention for this competitive arena. The launcher records the selected mode in `run.json` and reports it at `/status`.

Hosts can add `--hit-rules hit-what-you-see` to `web_bots.headless host`
or `web_bots.serve`. This selects JKWeb’s **Hit what you see** option. The
attacker’s game reports a saber contact and the target’s game checks the
claim. The default, `classic`, resolves the hit in the target’s game.
Joining bots adopt the room’s rule. Each updated bot reports its own active
`hit_rules` in `/status` and headless status samples once its match opens.
An older peer can still use Classic for its interactions under JKWeb’s
compatibility handshake. [Upstream hit rules and handshake](https://github.com/tristamus/OpenJKDF2/blob/6f6d376063954f86b8d01561aad03c26fec2e4ed/src/Platform/Networking/WSRelay/stdComm_WSRelayHits.c)

For the experimental NF saber opening, add `--nf-saber-entry` when launching
local bots. On `web_bots.serve` or `web_bots.headless host`, combine it with
`--mode nf-sabers --hit-rules hit-what-you-see`. When joining a listed rank-zero
room through `web_bots.join_room join` or `web_bots.headless join`, combine it
with `--sabers-only`. The option applies to the local seats in that launch.
Omit it to use the usual contact timing.

With the option on, a bot can start a secondary swing when relative motion
predicts contact 0.33–0.55 seconds ahead. The engine checks the individual
opponent’s negotiated Hit what you see handshake, the local player’s actual
rank zero, the saber-only weapon policy and the map’s CTF status. The usual
water and protected-player checks still apply. The owner console shows
`BOT_NF_SABER_ENTRY requested=1` on startup. Each applied predictive secondary
input edge emits `BOT_SABER_ENTRY`. Use the hit ledger to count registered contacts.

Use `--model-gob /path/to/cosmetic.gob` to stage a privately supplied cosmetic archive containing `dlil.3do` and `dlil.snd`. Lily uses those resources. All four clients mount the same archive under the same mod path. Without it, Lily uses a stock model and sound. Lily uses the stock red saber materials through the normal multiplayer character profile. The launcher treats the supplied GOB as trusted mod content; prepare a cosmetic-only archive when retaining stock game rules. The only retail files it serves are the local installation's `resource/Res1hi.gob`, `resource/Res2.gob`, `resource/jk_.cd` and `episode/JK1MP.gob`. These routes require a seat credential. Each browser gets its own in-memory copy and profile.

The launcher chooses free loopback ports. Its first output line identifies the run directory and game origin. That directory contains `run.json` with all four page URLs. Open the host first at `/bot/lily`, then the joiners at `/bot/boba`, `/bot/jan` and `/bot/yun`. Each page accepts the corresponding private JSON file from `engines/`. The service and current relay stay on the local computer. Keep their credential files local.

For automated private sessions, create one fresh browser context per seat. Read the matching engine credential in the local harness and set `window.__JK_BOT_TOKEN` through a context initialization script before navigating. The page consumes and deletes this value at startup. Tokens are excluded from page URLs. Every page reads its own assets on boot. A replacement browser can reclaim an inactive seat after eight seconds without engine heartbeats. Its first state advances the companion world fence and invalidates the previous controller lease.

## Observe, speak and record

`GET /status` on the private game origin reports each seat's last joined state, slot and network ID, position, kills/deaths, renderer information, model, view flags, and recording progress. Four distinct joined seats are evidence of a four-client game. The browser's initial page load alone only confirms that the interface opened. View flag 1 indicates active game rendering, 2 indicates third person focused on the local player, 4 indicates engine acceleration, and 8 indicates the software rendering path. Check the actual WebGL renderer separately to distinguish hardware from a driver such as SwiftShader.

For a bounded diagnostic run, set `JK_BOT_TRACE_FORCE=1` in the arena server environment. This enables own Force state, equipment-plan and firing-input traces in each bot console; requests do not establish successful casts, shots, hits or pickups.

Companion credentials live under `companion/` and grant observation or control of a single bot. The game-facing credentials in `engines/` serve a different purpose. Use `python -m bots.companion_cli --credentials /path/to/run/companion/lily.json observe` to inspect Lily's state. The hub supports the same [lease, strategy and chat operations](../docs/COMPANION.md) as the native launcher. Enable outbound private-match chat explicitly with `--companion-chat`.

Select **Record 120 seconds** on Lily's page to capture the game canvas at a requested 30 fps. The recorder connects to the engine's active OpenAL master gain when browser audio is available. It reports the number of audio tracks actually captured. A harness can request up to four minutes with `await window.jkBot.startRecording(240)` or `--record-seconds 240` on `launch_chrome`. The page button still records two minutes. The server appends sequential bounded WebM chunks in the private run directory. A completed file is reported in `/status` under `capture.filename`. Interrupted recordings retain a `.part` suffix. Check the finished file's streams, duration and visible player model before using it as a demo.

If the recorder stops sending chunks for ten seconds, or Lily's browser instance restarts, the host closes the incomplete file and frees the recording slot. A late chunk cannot append to a newer recording. The incomplete file remains available for inspection. The local relay connection and HTTP upgrade have a five-second timeout; an established game WebSocket has no match-duration timeout.

The local frame bridge transfers bounded datagrams outside the engine tick. For each batch the browser translates command expiration using the exact native Emscripten monotonic clock before the poll, plus the remaining lifetime at the server. This conservatively includes the round trip and preserves the native lease limit even when the two clocks have different origins.

The separate Cross Server adapter for unchanged classic browser clients continues to target its pinned historical build. This browser-hosted arena uses the current upstream relay protocol. Results for either setup belong with the exact engine build, relay revision and client combination tested.

### Challenges and game chat

Use `--private-duels` with `web_bots.headless host` or `web_bots.serve` to enable JKWeb's private saber challenges in a peer-hosted free-for-all. In a game hosted by someone else, the host controls this rule. An eligible player equips a saber, approaches a bot in sight and types `/duel <slot>` in the game chat. The bot equips its saber if necessary and acknowledges the incoming offer through JKWeb's duel protocol. Host range, sight, equipment, power-effect and timeout checks still apply. JKWeb excludes team games and CTF from private duels.

A browser bot can send a character line after joining, scoring or dying, or an occasional ambient remark. Its usual interval is 90–150 seconds. Public game chat delays its next line. Use `--no-taunts` to silence these lines across the launched roster.

A coach can read a bot's public chat while automatic tactics continue. Run `python -m bots.coach_seat --run <headless.json> --seat red --control <private-directory>`. Incoming messages appear as `chat` records with player slot and network ID in the coach log and in the control directory's status file. Start the host or join launcher with `--companion-chat` to enable replies, then type `say On my way.` at the coach prompt or append the line to `commands.txt`. Acknowledged replies, rejected replies and tactics have independent status. The current learning window continues across a reply.

### Verified private sessions

On Canyon Oasis, Red accepted a challenge from Darth Lilitari once with both seats configured for sabers and once while carrying a Bryar pistol in a guns-configured seat. In the second match she equipped her saber and both clients reported the duel result. Both coaches read and replied through public game chat, heard the other bot's character line and continued grading tactics.

An 86-second repeat on the combined engine produced one challenge, one automatic acceptance and a win for Red reported by both clients. Both coaches acknowledged their replies, received the other player's words and graded two tactics windows apiece. [Results from all three private matches](../qa/jkweb-browser-duels-chat.json)

The [final live receipt](../qa/bots-jkweb-companion-live.json) records two
separate four-player runs of runtime `42154174`. The first produced a
120.0155-second third-person recording with the supplied cosmetic model,
hardware WebGL and game audio. During the full session, Lily equipped the
stormtrooper rifle, bowcaster and repeater; Boba and Jan equipped concussion
rifles. The live navigation graphs reported 39 of 42 pickups reachable.
These observations include warmup and the hold after capture, so they do not
describe only the two-minute clip. Reachability is a planned route, not proof
that every route was traversed successfully.

In the second run, the engine acknowledged a companion strategy and one chat
message as applied in Lily's current world and life. All three other players
independently received the message. The recording itself is autonomous and
does not contain this separate companion test.

The [additional format receipt](../qa/bots-jkweb-formats-live.json) covers
four-player FF Sabers, NF Guns and NF Sabers sessions on runtime `91a1265`.
No-Force observations had zero active Force masks. The source regression
suite separately checks the saber-only attack guard; a selected weapon sample
alone cannot identify every weapon attack between observations.

These are private Canyon Oasis integration checks. They do not establish
strength against skilled humans, public-lobby interoperability, reliable
navigation from every spawn, or mastery of every stock map.

The [recording follow-up](../qa/bots-movement-force-followup.json) records two
execution problems found by reviewing that demo. Combat and recurring sounds
could keep control of movement during wall stalls or delay the decision to seek
air. Recovery now temporarily gives navigation control, preserves the heading
needed for a jump, and penalizes only a route it actually drove unsuccessfully.
The new regression exercises the normal bot tick; the earlier aligned water-exit
replay had started after route selection and missed this arbitration failure.

Two subsequent live trials exposed deeper shaft failures. Recovery now credits
vertical progress, seeks air earlier, and plans around the browser's actual
control and physics cadence. The bot uses normal upward-facing swimming and
surface jumps, preserves the shore route through a brief breach, and can clear
crouch through an ordinary hop. A dry approach also walks to its water-entry
anchor instead of repeatedly discarding a still-distant opening.

The later sector 42 pool failure exposed two more gaps. Swim links now require
clearance for the player's full body. When a blocked route leaves a swimmer
needing air, a clear surface directly above is an immediate escape option. Bank
prediction also checks the engine's wider floor-contact sweep, so a supported
rim landing is not discarded just because a ray through the player's center
misses the bank. An intervening standable object still blocks that prediction.

The follow-up receipt retains the failed intermediate trials and explains the
limits of the original simplified fixtures. An independent replay using stock
engine collision, surface capture, sector transitions, drowning and controls
reached sustained dry footing in all 36 shaft cases. The three recorded pool
states also reach dry ground; the previous build drowns from all three on the
same replay. The [reusable runner](../native/tests/stock_water_replay/README.md)
accepts the observed control interval and initial wet sector. Actual browser
multiplayer qualification is recorded separately.

Battleground Jedi also has a shallow stream where the player's feet rest on
solid rock while the player's center stays in air. The movement controller
checks the depth and the ground ahead before walking or strafe-running there.
In two private spawn drills, the bot walked off this bed in under 2.4 game
seconds. All six bots strafe-ran in the stock-map follow-up.
[BGJ measurements and test conditions](../qa/bgj-shallow-water.md)

Stock multiplayer permits pulling the Bryar. Active Absorb prevents the
disarm, and repeated requests against an unchanged weapon were wasting Lily's
mana. The bot now checks the intended target again at release and backs off
repeated Pulls on the same unchanged opponent weapon. A known weapon change or
new life clears that history. The decision uses synchronized weapon changes;
the victim's stock script remains authoritative about immunity and disarming.

Seeing now requires local Blind or an observed hostile Persuasion effect.
Ordinary engagement, unexplained damage and generic Force threats do not trigger
it. The Persuasion check requires both synchronized effect and actor invisibility
flags, so Force Jump's shared twinkle alone does not qualify. Seeing protects
against a subsequent Blind; the current Blind timer remains
under stock script control.

Charged Force Jump now includes the stock rank limit, the actual first-anchor
approach, and a checked uphill escape after a grounded movement stall. The
full-charge predictor uses body clearance, stock air drag and thrust, and
the observed browser control cadence. At Lily's recorded grounded stall,
the normal bot tick selects and lands on an upper ledge at 30 and 60 Hz. It
declines that tested jump at 15 and 20 Hz, where the current movement falls
short. The follow-up receipt distinguishes these controlled stock-script
replays from live browser observations.

## Build and relink

The engine pin is `tristamus/OpenJKDF2` `web-mp` commit
`2bc6a33b09a26da2d73bfbe3bde3cb8bf7b5ea36` (netcode 2), the revision
JediKnight.Zone was serving as kit 265 when the engines were synchronised for
0.7.5. Releases up to 0.7.4 used `6f6d376063954f86b8d01561aad03c26fec2e4ed`.
Original game assets are not included.

### Reproduce the packaged v171 client

The files in `bin/bots-jkweb` come from
[candidate v171](candidate/unified-v171-wasm.json). This build updates SBX
saber timing, Force use and patrol recovery, plus CTF interception, defence
and flag contact. It preserves the web client's Lily controls and WSRelay
join limits.

Activate **Emscripten 6.0.12** and use Python 3.12 or newer, Git, CMake,
Make and GNU patch. Run the following in Bash from the repository root.
Choose a temporary directory outside any checkout. Setting both build
variables keeps the base build from overwriting the packaged client.

```sh
set -e
work=$(mktemp -d)
export JK_WEB_BUILD_ROOT="$work/engine"
export JK_WEB_OUTPUT_ROOT="$work/base"
bash web_bots/build.sh

python3 -B web_bots/candidate/build_unified_v171.py \
  --source "$JK_WEB_BUILD_ROOT/source" \
  --generated "$JK_WEB_BUILD_ROOT/build/generated" \
  --output "$work/v171"

cmp "$work/v171/unified-v171-wasm.json" web_bots/candidate/unified-v171-wasm.json
cmp "$work/v171/openjkdf2.js" bin/bots-jkweb/openjkdf2.js
cmp "$work/v171/openjkdf2.wasm" bin/bots-jkweb/openjkdf2.wasm
```

`build.sh` checks out the engine pin, applies the
[ordered base overlays](engine_patches.py) and generates `globals.h` during
the CMake build. If you already have that source tree and its generated
headers, you can run the candidate step directly with a fresh output path.
The candidate builder checks the bundled `engine-relink.tar.gz` against
[BUILD.json](BUILD.json), verifies the v171 patch hash and applies
[c3-door-access.patch](candidate/c3-door-access.patch) followed by
[unified-v171.patch](candidate/unified-v171.patch) in a temporary copy.
It recompiles five objects and links the JS and WASM pair. The three `cmp`
commands exit silently on a byte-for-byte match.

### Build records and relinking

[BUILD.json](BUILD.json) records the **base build** hashes. Use the
[v171 receipt](candidate/unified-v171-wasm.json) to check the packaged files.
The [v170 receipt](candidate/unified-v170-wasm.json),
[builder](candidate/build_unified_v170.py) and
[patch](candidate/unified-v170.patch) remain available for historical
comparison. The v170 patch also references two temporary `.orig` backups.
The v171 patch applies to the clean base tree after the C3 patch without
those backups.

`engine-relink.tar.gz` contains the application object files, exact link arguments
and libsmacker source/license. Packaging recompiles libsmacker and verifies both
JS and WASM byte-for-byte in an empty directory. With the same compiler active, extract it to a
fresh directory, modify its libsmacker sources if desired, and run
`python relink.py`. The upstream engine and third-party licenses still apply.

The separately distributed relay can be verified (or fetched if mirrored) with
`python -m web_bots.fetch_relay runtime/web-bots/relay.py` (note that upstream
`tristamus/jkdf2mp-bb-server` currently returns HTTP 404; use an existing
verified `relay.py` or `tests/jkzone_mock_lobby.py` for local tests). For automated PC
qualification, install Python Playwright and use an already installed Chrome:

```sh
python -m web_bots.launch_chrome --chrome /path/to/chrome \
  --run-json /path/to/private/arena/run.json --record-seconds 120 --hold-seconds 30
```

Omit `--record-seconds` to keep the four browsers open for companion testing.
The launcher writes private diagnostics; an actual game and captured video must
still be inspected before reporting a successful demo or competitive strength.
