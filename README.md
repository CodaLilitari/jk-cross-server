# JK Cross Server

A dedicated Jedi Knight / Mysteries of the Sith host with a small browser control panel and server-side adapters for original DirectPlay, native OpenJKDF2 and the published JKDF2Web client. It comes with competitive player bots from [Adjoin Arena](https://github.com/CodaLilitari/adjoin-arena), for native clients, JKWeb rooms and JK Zone rooms.

**Development build.** [Server qualification](docs/QUALIFICATION.md) lists the clients and connection paths tested. An actual OpenJKDF2 game simulation drives the session. Clients do not install an engine patch. JK and MotS are distinct session modes.

## On `main` since 0.5.0-dev

The downloads below don't include these changes yet.

- **JK Zone bots need no compiling on Linux.** The client `bin/bots-linux-x86_64/jk-bot-jkzone` is included. It is [Candidate v180](docs/CANDIDATE_V180.md), built on [OpenJedaii](https://github.com/CodaLilitari/OpenJedaii) as of 30 December 2026. OpenJedaii is the new name of the OpenJKDF2-MotS-Fixes fork. [Native JK Zone bots](#native-jk-zone-bots)
- **Those bots play more kinds of rooms.** ManoWar 2 and 3 with jetpacks, teams and objectives, better duels with staffs and dual sabers in Saber Battle X, hunting an opponent who has respawned, and a CTF defence that lets attackers leave the base. [Candidates v171 to v180](docs/README.md#candidate-records)
- **The other two bot engines are at Candidate v171.** That covers the bots of this server and the ones in JKWeb rooms. [Candidate v171](docs/CANDIDATE_V171.md)
- **Bots default to Elite difficulty.** Only Scout Trooper plays at Standard. [Bot difficulty](bots/README.md#bot-difficulty)
- **Public lobbies need `--public-room`** however the lobby's address is written, and the bot launchers no longer depend on Linux-only calls. A Windows bot engine is not included.

[Handoff note for this update](docs/HANDOFF_2026-12-31.md)

## What's new in 0.5.0-dev

Since 0.4.0-dev ([Downloads](#downloads-for-windows-linux-and-macos)):

- **Adjoin Arena's bots come back, with their history.** From late November the bot work went on in [Adjoin Arena](https://github.com/CodaLilitari/adjoin-arena), and JK Cross Server's three bot pull requests were closed on 10 December. That repository grew from this one's `main`, so 0.5.0-dev carries all of it: PRs #1 and #2 through their commits, PR #3 through its port into the bot engines, and 200 commits in all (through `07f5186`), covering Candidate v170 and the native JK Zone bots. The native client `jk-bot-competitive` and the JKWeb engine are both v170. The Docker launchers start panel bots with `jk-bot-competitive`. [Results and experiments](docs/ADJOIN_ARENA.md) · [Candidates v169 and v170](docs/CANDIDATES_V169_V170.md) · [Native bot guide](bots/README.md)
- **Bots in JKWeb rooms.** Mysteries of the Sith Personalities and Kill the Fool with the Ysalamiri, stock and custom Capture the Flag, score limits and map rotation, Saber Battle X and other mods, and joining a room that someone else hosts on JediKnight.Zone. [JKWeb bot guide](web_bots/README.md)
- **Native bots on JK Zone, through OpenJKDF2-MotS-Fixes.** Headless native bots host and join jediknight.zone rooms using the fork's JK Zone connection, with no browser. [Native JK Zone bots](#native-jk-zone-bots)
- **Server.** Mysteries of the Sith saber-only episodes (`JKM_SABER`, type 16) now appear in the panel's episode catalog. The legacy browser gateway refuses browsers that ask for netcode 2 with HTTP 409 and points them to the JKWeb bot runtime. The dedicated engine is built from upstream OpenJKDF2 `b724b7f5`; 0.4.0-dev built it from OpenJKDF2-MotS-Fixes `74e4657c`. [Engines](#engines-and-where-each-comes-from)
- **Updates stay on JK Cross Server's feed.** Adjoin Arena had pointed the updater, the panel and the container names at its own project. 0.5.0-dev points them back at JK Cross Server. Adjoin Arena installations are unaffected.

[Changelog](CHANGELOG.md) · [Handoff note for this update](docs/HANDOFF_0.5.0-dev.md)

## Engines and where each comes from

| Component | File | Built from | Receipt |
| --- | --- | --- | --- |
| Dedicated server | `bin/linux-x86_64/openjkdf2` | [OpenJedaii](https://github.com/CodaLilitari/OpenJedaii) `afab1e7c` with `native/crossplay-dedicated.patch` | [Build guide](native/README.md) · [`native/BUILD.json`](native/BUILD.json) |
| Retail bridge | `bin/linux-x86_64/retail-bridge` | `directplay/bridge.c` with [OpenDPlay](https://github.com/CodaLilitari/OpenDPlay) | [`directplay/README.md`](directplay/README.md) |
| Native competitive bots | `bin/bots-linux-x86_64/jk-bot-competitive` | Upstream OpenJKDF2 `b724b7f5` with `native/candidate/bot-competitive-v171.patch` | [`native/v171-stock-build.json`](native/v171-stock-build.json) |
| JKWeb bots | `bin/bots-jkweb/openjkdf2.{js,wasm}` | Tristamus's `web-mp` at `2bc6a33b`, JediKnight.Zone kit 265, with `web_bots/candidate/unified-v171.patch` | [`unified-v171-wasm.json`](web_bots/candidate/unified-v171-wasm.json) |
| Native JK Zone bots | `bin/bots-linux-x86_64/jk-bot-jkzone` | [OpenJedaii](https://github.com/CodaLilitari/OpenJedaii) `afab1e7c` with `native/candidate/bot-openjedaii-v180.patch` | [`jkzone-openjedaii-v180-build.json`](native/jkzone-openjedaii-v180-build.json) |

The packaged engines match their receipts byte for byte. Desktop players can join JK Zone rooms with an [OpenJedaii release](https://github.com/CodaLilitari/OpenJedaii/releases). Its [JK Zone guide](https://github.com/CodaLilitari/OpenJedaii/blob/main/docs/JKZONE_JOINING.md) shows how.

## What is included

- Python administration: start/stop, saved settings, stock/custom episode catalog, map selection, limits, log output, file preflight and isolated run directories.
- Persistent admin credentials for ordinary player chat commands, with explicit key issuance/revocation, an offline proof helper, and server-executed kick/next-level actions. See [Chat administration](docs/CHAT_ADMIN.md).
- GitLab release checks on startup and every six hours, verified package installation, optional automatic installation between sessions, and rollback recovery.
- A compiled Linux x86-64 dedicated engine, built from pinned OpenJedaii (`afab1e7c`) with server-side transport changes. JK Cross Server 0.5.0-dev built it from upstream OpenJKDF2. JK Cross Server 0.4.0-dev and Adjoin Arena up to 0.7.4 built it from the OpenJKDF2-MotS-Fixes fork.
- Competitive player bots: a native Linux client for this server, a JKWeb engine and a native Linux client for JK Zone, with their launchers, patches, relink inputs and build receipts.
- A bridge for original Jedi Knight clients that needs neither Wine nor Microsoft's DirectPlay, with its C source. The earlier Windows bridge is still included.
- A Python WebSocket/WebRTC gateway with custom episode and active-mod downloads, plus a hash-verifying fetcher for the unchanged published browser client.
- Source patches, build instructions, tests, and qualification receipts.

Commercial game archives, retail executables, DirectPlay DLLs, and ISOs are not included. Point the server at your installed game data. Browser players select their own game data through the existing client.

## Downloads for Windows, Linux and macOS

Download **0.5.0-dev** from [GitHub Releases](https://github.com/CodaLilitari/jk-cross-server/releases/tag/v0.5.0-dev) (GitLab [releases](https://gitlab.com/codalilitari/jk-cross-server/-/releases) carry the same packages once uploaded there; earlier releases remain available at [0.4.0-dev](https://github.com/CodaLilitari/jk-cross-server/releases/tag/v0.4.0-dev), and Adjoin Arena's [0.7.5 release](https://github.com/CodaLilitari/adjoin-arena/releases/tag/v0.7.5) checks Adjoin Arena's feed). A source checkout on `main` also has everything in 0.5.0-dev; start it as [Start on Linux](#start-on-linux) describes.

Each release has the same four packages, named for its version:

| Host | Package | Runtime |
| --- | --- | --- |
| Windows | `JK_Cross_Server_<version>-windows-docker.zip` | Docker Desktop with Linux containers |
| macOS | `JK_Cross_Server_<version>-macos-docker.zip` | Docker Desktop, with amd64 emulation on Apple Silicon |
| Linux x86-64 | `JK_Cross_Server_<version>-linux-x86_64.zip` | Ubuntu 24.04-compatible runtime or Docker |
| Any (updater) | `JK_Cross_Server_<version>.zip` | The in-place updater, or manual setup |

Each ZIP has a SHA-256 checksum file. [Verify a ZIP and launch the server](docs/PLATFORMS.md)

To **join someone else’s JKWeb game**, extract any package, open its `jk-cross-server` directory and use Python 3.11+ and a WebGL 2 browser. List games with the following commands, then select an available room and a bot in the [room guide](web_bots/README.md#join-an-existing-jediknightzone-game).

```sh
python -m pip install "aiohttp==3.14.5"
python -m web_bots.join_room list
```

## Start on Linux

Use Python 3.11 or newer. The tested build environment and exact dependency pins are recorded under `native/` and `web_gateway/`.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r web_gateway/requirements-lock.txt
python -m web_gateway.fetch_client --destination runtime/browser-client --optional
python app.py
```

Open **http://127.0.0.1:8765**. Set the engine path to the included `bin/linux-x86_64/openjkdf2`, the game-data directory to your install containing `resource` and `episode`, and (when using the legacy netcode-1 browser gateway) the browser build folder to `runtime/browser-client`. Read the episode catalog, select a map, save, then start. Note: upstream `tristamus/jkdf2mp-bb-server` currently returns HTTP 404, so `--optional` skips the legacy `cloudflare-38` browser client cleanly and Docker containers default `web_enabled` to `false` unless those hash-verified files are supplied via `--base-url` / `WEB_CLIENT_BASE_URL` or copied into `/opt/jk-web`; native OpenJKDF2, competitive bots, host spectator, JKWeb netcode-2 bots (`bin/bots-jkweb`), and native JK Zone bots (`bots.jkzone`) work without it.

The native engine can start without an X server using SDL's offscreen driver and Mesa/EGL. **Engine display** in Advanced settings defaults to **Auto**: it respects an existing display or explicit SDL video driver, and otherwise selects offscreen rendering. Choose **Offscreen**, **Xvfb**, or **Existing display** to select a backend explicitly. A working OpenGL/EGL implementation is still required; sound uses null/dummy drivers. Player bots and the retail Wine adapter have separate display requirements. Install Xvfb and xauth for those components on a host without a display. The panel distinguishes engine IPC connection, actual session readiness and the selected backend.

For stock JK use episode `JK1MP` and map `m2.jkl`. For stock MotS use `JKM_MP` and `mdm02_freezer.jkl`, with the MotS resource archives installed. The original data directory is not used for generated profiles or configuration. The supervisor stages data with normalized filename case and saves each run's settings and logs separately.

MotS personality sessions use advertised rank 7, which permits the tested unchanged native client to select its normal character. The panel and MotS example select this automatically. Lower ranks require ranked-Jedi mode (game flag 4096).

Optional CLI:

```bash
python app.py --config instance.json --check
python app.py --config instance.json --start
python app.py --config another-instance.json --state-dir another-state --port 8766
```

For multiple instances, assign distinct native, IPC, broker, browser, and administration ports. Retail DirectPlay also has its own legacy transport port constraints; do not assume changing the native UDP port relocates DirectPlay.

## Keep the server updated

The **Server updates** panel checks this project's published GitLab releases on
startup and every six hours. Choose **Install update** while the server is
stopped, or enable **Install automatically when the server is stopped**.
Automatic installation is opt-in and never interrupts a match. It verifies the
release, preserves local settings and game data, retains a backup, and restarts
the panel with the game still stopped.

JK Cross Server installations from 0.3.0-dev on check JK Cross Server's GitLab releases, and are offered 0.5.0-dev once it is published there. An Adjoin Arena installation checks Adjoin Arena's releases; to move it to JK Cross Server, install a JK Cross Server ZIP over it once by hand. Source checkouts update through Git. [Updates, migration and recovery](docs/UPDATES.md)

## Host spectator view

Open **Spectator view** in the existing control panel to follow a joined player or fly an invisible camera through walls and floors. It does not take a player slot, interact with the game, or change client checksums. Closing the view keeps the match running. The Linux implementation provides a 640 × 360 view at up to five frames per second; see [controls, setup and compatibility limits](docs/SPECTATOR.md).

**Image view** remains the default. The optional **Experimental geometry (WebGL 2)** view draws the observer's validated triangle stream in the browser. It shares the same camera and player roster. This first geometry profile uses vertex colours, with no textures and approximate transparency/effects; the server still prepares and renders the native scene. See [browser geometry setup and qualification](docs/BROWSER_SPECTATOR.md).

![Host spectator view in the JK Cross Server control panel](docs/images/spectator-view.png)

## Current JKWeb bot arena

The experimental [browser bot arena](web_bots/README.md) uses the current
JKWeb engine and its netcode-2 relay. One browser hosts and the others join
it. The four-seat private arena and the headless launcher run full-Force and
no-Force games with guns or sabers, Capture the Flag, and the Mysteries of
the Sith modes. The headless launcher also selects the episode and map, hosts
rooms of up to 16 players, and mounts mods, including Saber Battle X. A bot
can also join a room that someone else hosts. This path runs independently of
the older Cross Server browser adapter.

The bots can use privileged game-state and sound observations while submitting
normal movement, weapon, and Force inputs. The [companion bridge](docs/COMPANION.md)
lets a local controller observe a bot, issue expiring strategy preferences, and
speak through ordinary game chat. The arena guide includes the pinned build,
private setup, optional cosmetic model, and hardware capture instructions.
Competitive strength remains experimental and requires human match evaluation.

The [development tools](scripts/bot_development/README.md) preserve the recording,
trace analysis, source verification and native observation helpers used during
the bot refinements. The custom JKWeb JavaScript/WebAssembly runtime, complete
engine patch and reproducible build inputs are included in this branch.
The [continuation checkpoint](docs/BOTS_CONTINUATION.md) records that work as
it stood in November 2026. Later changes are in the [changelog](CHANGELOG.md)
and the [candidate records](docs/README.md#candidate-records).

## Native JK Zone bots

`bots/jkzone.py` hosts or joins [jediknight.zone](https://jediknight.zone) rooms with native bots that run headless, with no browser, X server or GPU. Each seat is its own OpenJedaii client with the bots' controller and the fork's JK Zone connection: the lobby, direct WebRTC links, and the Classic or Hit what you see hit rules. The launcher hosts and joins JK and MotS rooms, the Free Demo Room, custom episodes, mods including Saber Battle X and ManoWar, and cross-episode playlists. [Launcher guide](bots/README.md#native-headless-jkzone-launcher-botsjkzone) · [Candidate v180](docs/CANDIDATE_V180.md)

The client for Linux x86-64 is included. [Build it yourself](native/README.md#native-headless-jkzone-build-openjedaii) with one command, or name another engine with `--engine` or `OPENJKDF2_ENGINE`.

```sh
python3 -m bots.jkzone host --data /path/to/game-data --seats boba,jan --mode ff-guns --public-room
python3 -m bots.jkzone join --data /path/to/game-data --room-id 1234 --seats lily
```

Hosting on the public lobby needs `--public-room`. Without `--episode` and `--map`, a JK host starts `JK1MP` on `m10.jkl`. `--relay` points the bots at another lobby, such as the local test lobby in `tests/jkzone_mock_lobby.py`. `--help` lists every option.

## Optional native player bots

The Linux server panel can start one to four ordinary player bots, chosen from
nine multiplayer identities with occasional original character chat.
Each bot runs a separate native client and uses the stock movement, weapons,
inventory, Force powers, damage, scoring and respawn rules. Retail, OpenJKDF2
and JKWeb human clients keep their existing executables and connection routes.

The panel's **Sabers only**, **Fists = peace**, and **Use Force powers** checkboxes
can be applied during a match without restarting it. Bots seek useful pickups,
choose weapons according to ammunition and range, and pursue stock CTF
objectives. From the panel, supported content is stock **JK1MP and JK1CTF, ranks 0–8**,
or a custom episode installed in the game data; the implementation remains
experimental. The standalone launcher also joins Mysteries of the Sith
servers. Native sessions with a password or a mod are outside the native
launcher's scope. Modded rooms, including Saber Battle X, run through the
[JKWeb launchers](web_bots/README.md#mods-and-saber-battle-x-rooms).

The server also preserves all authored spawn points independently of the
configured player limit. This is required by stock CTF's lobby and team spawn
masks and applies to every connection route. Normal admission still enforces
the configured limit. See [the bot guide](bots/README.md) and
[behavior, build evidence and limitations](docs/BOTS_BEHAVIOR.md). The
[earlier recovery qualification](docs/BOTS_PROTOTYPE.md) is retained with its
original executable hashes.

```bash
python3 -m bots.run --list-profiles
python3 -m bots.run --server-config config/server.json --profiles boba_fett,jan_ors
```

## Client connection routes

| Client | How it connects |
|---|---|
| Original JK / MotS | Its ordinary TCP/IP DirectPlay multiplayer UI, to the server host |
| Native OpenJKDF2 | Its ordinary network UI, to the native host and UDP port |
| JKDF2Web | This server's browser origin, serving the byte-identical published client and `/relay` |

The existing public JKDF2Web website points to its own lobby. This package serves an unchanged copy of that client at your own origin; it does not insert your server into somebody else's public lobby. See `web_gateway/README.md` for exact pins, the WebRTC route, fallback behavior, and custom-content limits.

## Browser content downloads

**Send missing custom maps and mods to browser players** is enabled by default in the panel (`web_asset_downloads: true`). Select the custom episode on the host as usual. If the server uses a mod, select its folder in **Mod folder**. On startup, the server prepares the selected episode and mod for the published client's existing transfer protocol. The **Browser downloads** panel shows the offered content, fingerprints, transfer sizes, and activity.

A browser player picks their original game data and joins through the normal multiplayer UI. The unchanged client checks the host's episode, downloads a missing or different custom archive, verifies its SHA-256, and installs it. If the selected mod differs, its existing flow downloads the mod and restarts into it. Follow the client's prompt to return to Multiplayer and rejoin the session after that restart; a missing episode is downloaded during the rejoin. The client caches downloaded content using its existing browser storage.

The server uses the upstream retail-reference scheme: byte-identical original content is represented by hashes and byte ranges that the browser reconstructs from the player's own game data. Original episodes and the MotS Remastered pack are not downloads. The Remastered pack, when active in a supported location, must already be available on the client with the matching fingerprint.

Custom assets belong in the selected episode archive or configured mod folder. Unadvertised resource overrides are rejected when preparing browser content so the server does not advertise an incomplete mod. Retail and native clients continue to install matching custom content themselves.

Disabling downloads prevents asset chunks from being sent. The server still advertises the selected mod and supplies custom-map fingerprint metadata so a browser with matching local content can join. A browser genuinely missing the custom map follows its existing download timeout. See `web_gateway/README.md` for transfer limits and exact behavior.

## Enable retail

Tick **Retail DirectPlay** in the control panel. On Linux nothing else is needed: the packaged bridge speaks DirectPlay itself. Original players join with the game's own TCP/IP connection and the server's address. Open UDP 47624, TCP 2300–2349 and UDP 2350–2400 for them, and expect to need a LAN or VPN, because the original protocol doesn't pass through NAT.

The earlier bridge through Wine and Microsoft's DirectPlay still works. Set the path to `directplay/gateway.exe`, a Wine executable and a prefix as described in [`directplay/README.md`](directplay/README.md).

Mixed sessions reserve DirectPlay identities for native/browser participants. The engine uses those real identities, so an ordinary retail peer can address them. Mixed mode supports up to 15 playing clients, shared by humans and bots. The engine adds the dedicated host separately. Stock maps may impose a lower practical spawn limit. The retail session browser also counts reserved transport identities. The administration panel's joined-player count excludes these reservations.

## Network configuration

Defaults keep administration and the browser gateway on loopback. Native GNS uses UDP 3500 by default. The retail bridge uses the ports of the original TCP/IP provider: UDP 47624, TCP 2300–2349 and UDP 2350–2400. For an Internet host, configure the appropriate routing/firewall and browser TLS/WebSocket reverse proxy deliberately. Do not expose the administration port as a game endpoint.

See `docs/NETWORKING.md` for the endpoint table, LAN connection steps, remote administration, browser profile setup, and STUN/TURN configuration.

The browser has reliable ordered WebRTC channels and its existing WebSocket fallback. The unchanged client limits some movement updates to 200 ms when using fallback. No public STUN/TURN service is contacted by default. The native IPC and adapter broker are authenticated loopback services, not client endpoints.

Optional STUN/TURN configuration is available in the advanced panel as `web_ice_servers`. For example, a TURN entry has `urls`, `username`, and `credential` fields. Keep the array empty for direct connections. Internet NAT traversal is a separate deployment check from the local compatibility tests.

## Content and compatibility

Use the same episode and mod resources on all participants. Browser downloads establish matching custom content through the published client's existing checks. Archive hashes establish content identity; gameplay parity still depends on the participating engine versions and the mod itself. The qualification report separates stock multiplayer interoperability from missing-content download checks.

MotS has a known legacy native-client sector-field mismatch. The server adapts that field at the native edge while preserving retail/browser format. See `native/README.md` for the tested native reader and the explicit corrected-reader option. This is a server setting, not a patch installed on clients.

## Source and credit

Project direction: Andrei. Implementation and integration: Lilitari, with parallel native-engine, browser-transport, and retail-runtime collaborators. The bots: Lilitari's competitive foundation and adaptive player, Red's tactics and movement, Muse Code's learner, Wren's coach seat and Lilivane's health, shield and weapon policy, continued in Adjoin Arena; the native JK Zone bots are Coda Lilitari's work with Vespera. Based on work by the OpenJKDF2 contributors, Coda Lilitari's MotS-fixes fork, and Tristamus's JKDF2Web client, lobby protocol and JK Zone work. Original game, community, and dependency authors retain their credits and licenses. See `NOTICE.md` and `licenses/`.
