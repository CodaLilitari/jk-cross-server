# Experimental ordinary-player bots

Each bot runs its own native client and joins the dedicated server as a normal
player. Its private executable drives ordinary movement, weapon, inventory, and
Force inputs. The stock game handles collisions, pickups, ammunition, mana,
damage, death, respawn, scores, flags, and chat. Human retail, OpenJKDF2, and JKWeb
players use their existing clients; the bots consume ordinary player slots.

This extension adds managed rosters, live combat rules, legal Force character
builds, weapon and pickup decisions, and stock CTF objectives. The packaged
client is `bin/bots-linux-x86_64/jk-bot-competitive`, currently Candidate v171;
its [build receipt](../native/v171-stock-build.json) names the patch and the
executable. The same controller runs in the [JKWeb engine](../web_bots/README.md)
and in the native `-headless` [JKZone launcher](#native-headless-jkzone-launcher-botsjkzone)
(`python3 -m bots.jkzone`).
Changes since the evidence below was gathered are listed in the
[changelog](../CHANGELOG.md) and the [candidate records](../docs/README.md#candidate-records).

The first qualification, on an earlier build, is recorded here. The qualification harness launched two ordinary native bot clients
against the packaged dedicated server on each of two stock maps. Both clients joined
and loaded their rank-eight competitive builds in each session. Both showed active Jump on
[m2.jkl](../qa/bots-competitive-force-native-m2.json). On
[m_boss17.jkl](../qa/bots-competitive-force-native-m_boss17.json), the traces
showed active Seeing on both clients, Grip on the dark client, and Absorb and
Healing on the light client. Later work verified two playing JKWeb clients and stock CTF captures. See the [integration guide](../docs/COMPETITIVE_LEARNING.md) and [four-ruleset trials](../docs/COMPETITIVE_NATIVE_TRIALS.md). Full traversal and performance against human opponents remain open. Read the
[current behavior and evidence report](../docs/BOTS_BEHAVIOR.md) for the exact
build, checks, and outstanding limits. The earlier rank-zero reconstruction and
its mixed-client results remain in the
[historical prototype report](../docs/BOTS_PROTOTYPE.md); those results apply to
that earlier executable.

## Bot difficulty

The native GNS, headless JKZone and JKWeb launchers set combat difficulty
by profile. Every bot defaults to **Elite** (`JK_BOT_ELITE=1`), the highest
setting, except **Scout Trooper** (`scout_trooper`, shown as `Bot_ScoutTrp`).
He uses **Standard** (`JK_BOT_ELITE=0`) to keep his sniping in check.
Cyborg Scout and other bots assigned the MotS Scout class stay on Elite.

All bots default to the `competitive` Force build, including Scout Trooper.
Changing Force rank or build leaves combat difficulty unchanged.
The [MotS Scope Rifle rules](../docs/CANDIDATES_V169_V170.md#changes-by-milestone)
still require all bots to steady their footing and aim before firing.

## Start bots from the server control panel

The packaged bot executable targets Linux x86-64. Use your installed original JK
game data, including the stock CTF episode for CTF sessions. Install Xvfb and the
server's normal display/GL dependencies for a host without `DISPLAY`. Follow
the [server setup instructions](../README.md#start-on-linux) to open the panel.

1. While the session is stopped, select **Jedi Knight: Dark Forces II**, the
   locally installed multiplayer episode and map, and a **Force rank** from 0 through 8.
2. In **Bot roster**, check **Add bots when the server starts** and choose one
   to four different characters. Set **Player slots** to at least the bot count
   plus two, allowing one slot for the dedicated host and one for a human.
   Set **Occasional character chat** as desired.
3. In **Combat rules**, choose **Sabers only**, **Fists = peace**, and **Use Force
   powers**. These settings govern the bots in this roster.
4. Save settings, check the files, and start the session. The manager starts
   the bots after the server transports are ready. The roster shows each bot's
   join state and any launcher error.

During a running session, change the combat checkboxes and click **Apply bot
rules**. Running bots read the complete new settings within approximately one
second, and the manager saves them for the next session. Stop the session before
changing the roster, chat setting, rank, map, or team mode. Stopping the session
also stops its bot clients and any display process created for them. If the bot
runner fails, the manager cleans up that roster and reports the error while the
human server keeps running.

### Defaults and saved settings

Existing configurations remain **bots disabled** until explicitly enabled.

| Panel setting | Configuration key | Default |
|---|---|---|
| Add bots when the server starts | `bots_enabled` | `false` |
| Selected characters | `bots_profiles` | `["boba_fett", "jan_ors"]` |
| Sabers only | `bots_sabers_only` | `false` |
| Fists = peace | `bots_fists_peace` | `false` (taken out for now: bots ignore it) |
| Use Force powers | `bots_force_enabled` | `true` |
| Occasional character chat | `bots_taunts` | `true` |
| Bot client executable | `bots_engine` | Empty: use the packaged client |

**Sabers only** prevents bot gun, explosive, and fist attacks. **Use Force
powers** is independent: turn it off as well for saber combat without Force.
Rank-zero characters have no Force powers regardless of that checkbox. Bacta
use is an ordinary inventory action and remains available with Force disabled.

Live switches affect subsequent decisions and inputs. Projectiles already in
flight and effects already started by the stock scripts retain their normal
lifetimes. The bot suppresses further fire and turns away when an active Deadly
Sight effect becomes incompatible with a changed rule; this cannot instantly
cancel that stock effect.

## Accepted sessions and map coverage

| Mode | Required settings | Stock maps |
|---|---|---|
| Deathmatch | `game: "jk"`, `episode: "JK1MP"`, rank 0–8 | `m2.jkl`, `m4.jkl`, `m5.jkl`, `m10.jkl`, `m_boss15.jkl`, `m_boss17.jkl` |
| Team deathmatch | As above, **Team game** enabled and **Additional game flags** including `256` for stock team skins | The same six JK1MP maps |
| Capture the flag | `game: "jk"`, `episode: "JK1CTF"`, rank 0–8, **Team game** enabled | `c1.jkl`, `c2.jkl`, `c3.jkl` |

To play a custom level, install the same episode GOB in the `episode` folder of
the server's and bots' JK data directories. For Jedi's High School, choose
`jhs` and `jhs.jkl` in the server configuration. With the dedicated server
running, the ordinary Linux launcher can join it directly:

```sh
python -m bots.run --server-config /path/to/server-config.json \
  --profiles jan_ors,boba_fett --connect 127.0.0.1:3500 \
  --runtime /path/to/private/bot-runs
```

Use the configured native port for `--connect`, or omit this option for the
local server. The bot checks the selected endpoint, advertised episode, level
and mode, the installed archive digest and the digest of the level its engine
actually opened. A map can start with no saved navigation weights. In two JHS
visits, the launcher staged each seat's learned geometry weights on the second
visit. [Native JHS match observations](../qa/native-custom-jhs.json)

Leave the legacy game password and mod folder empty. The launcher accepts
ordinary full-version Jedi Knight multiplayer games with supported flags.
For advanced configuration, additional flags must be a subset of `0x1bf`;
normally leave them at `0`, except the `256` team-skin bit for JK1MP team games.
Selecting **Team game** alone is insufficient for JK1MP bots. Stock CTF uses its
own lobby and team rules and does not require that team-skin flag.

One to four bots may be selected. `max_players` includes the dedicated host,
so it must be at least the bot count plus two: one bot needs at least three
slots, and four bots need at least six. This leaves a configured allowance for
one human; it does not reserve that place in a live match. The launcher does not
coordinate occupancy with another bot invocation or replace bots automatically
when a human joins. Disabled bots do not restrict a manual session's slot limit.

The read-only [stock map audit](../qa/bots-stock-map-audit.json) classifies all
700 authored pickups across these nine maps and checks the stock CTF bindings.
At runtime, bots locate actual world items and prioritize health, shields,
needed weapons and ammunition, bacta, mana, and useful powerups according to
their current state and combat rules. Saber-only bots omit gun/ammunition
goals. Recognizing every pickup is separate from finding a usable route to it.
Navigation includes collision and floor checks, route recovery, mover handling,
and ordinary jump/Force-jump inputs; complete traversal, reliable use of every
lift, and access to every pickup have not been established for every map.

## Combat and fists-peace behavior

Gun decisions consider distance, ammunition, sight lines, nearby protected
players, and the current weapon. Bots lead moving targets with a bounded aim
prediction, use bursts with the stormtrooper rifle at longer range, and consider
repeater alternate fire at close range. Bowcasters use the immediate alternate
shot: their stock primary attack fires on key release, which would otherwise
make stopping an attack unsafe when a target switches to fists. Splash weapons
need space around the bot and target; shots are withheld when a teammate or
peaceful player lies in the checked firing corridor or blast area. The
first build omitted hand grenades and planted mines. The packaged controller
uses thermal detonators, lays sequencer charges as proximity mines out of its
opponent's sight, and keeps clear of charges and grenades on the ground. These precautions reduce accidental hits; moving players,
ricochets, network delay, and projectiles already in flight still matter.

With **Fists = peace**, a bot respects a player visibly holding fists until that
player provokes that particular bot. Detection uses the ordinary synchronized
weapon model, attributed damage, and visible attack events. A nearby armed
player remains a possible combat target.

Detected provocation includes:

- Attributed damage, aimed incoming fire, or a nearby punch attempt at the bot.
- Hostile Force targeting events reported by the stock game.
- Sustained body blocking for about three seconds while obstructing the bot's
  intended movement; brief contact or passing in front does not suffice.
- Four observed weapon changes within three seconds nearby and in sight.

Provocation lifts that bot's peace protection for **15 seconds after the latest
detected event**. Each bot tracks its own relationship with each player. The
memory resets when that player's network or thing identity changes; an observed
death also clears it. Environmental damage, self-damage, and invalid or recycled
projectile ownership are not assigned to a nearby player.

There is a stock-game attribution limit: **Force Throw can accelerate loose
debris without recording its caster as the debris owner or sending a targeted
Force event.** A resulting impact cannot always be attributed to the human who
threw it. The bot does not guess who was responsible. This remains a gap in the
peace rule for that particular form of provocation.

## Force powers and legal characters

Bots create an ordinary saved multiplayer character before joining, using the
rank actually advertised by the server. They follow the stock editor's budget:
three stars per rank, at most four stars per power, neutral powers available
from rank 1, and successive light/dark side powers available at ranks 4–7.
The normal profile-loading and inventory lifecycle installs that character;
Force use does not grant live mana, ammunition, health, or extra stars.

The shipped profiles request `competitive`, which the packaged
`jk-bot-competitive` and `jk-bot-client` executables both accept. An older
executable rejects the style when creating the saved character. At rank 8 the competitive builds put
four stars in Jump, Speed, Seeing and Pull. Dark adds Grip and Destruction.
Light adds Absorb and Healing. At lower ranks the planner adds one star per
eligible power in that order, repeating until the budget is spent.

Custom profiles default to `competitive` when `force_style` is omitted.
Set it to `balanced` or `master` to change how stars are spent.
Balanced distributes stars among neutral and accessible side powers.
At rank 8 a master build puts four stars
in each side power and leaves eight stars unspent, allowing the stock game to
derive Protection or Deadly Sight. A master uses the balanced allocation at
lower ranks.

Force Jump considers the actual approach to the first route anchor and can use
the full learned charge: 1.05 seconds at three stars or 1.40 at four. A sustained
grounded stall can also trigger a bounded search for a nearby higher foothold.
It checks at most four candidates, requires an attempted move and available
Force, and predicts the new full-charge landing with the player's body size,
stock air movement and current control cadence. Charging and flight keep their
route heading. Stock scripts still own takeoff, the 20-mana cost and bin wait;
losing support during charge releases the ordinary key.

Seeing requires a specific countering opportunity: the bot is currently Blind,
or an eligible hostile player's synchronized Persuasion effect is within the
normal forward view, range and line of sight. Persuasion requires both its
twinkle flag and actor invisibility flag; Force Jump's brief twinkle alone
does not trigger Seeing or hide the opponent from ordinary target selection.
Ordinary combat, damage and a
generic Force threat do not trigger Seeing. Stock Seeing protects against a
subsequent Blind; it does not clear an existing Blind timer. Competitive bots
can still prepare Absorb during a visible engagement or on receiving a Force
threat. They allow 0.15 seconds between power requests while honoring each
power’s own cooldown. Before
releasing Grip, the controller checks the local targeting script’s victim
against the intended player’s identity. Weapon fire can continue during a
valid active Grip.

If the game disables the actor's controls during a held power, its inventory
handler can force a release before a cancellation input is processed. Grip's
stock script then controls that outcome. The target check above applies to a
release initiated by the bot; it does not replace the game's forced-release
handler.

The controller uses ordinary power hotkeys and lets the stock COG scripts
enforce costs and effects. Decisions check availability, mana, cooldowns,
distance, sight lines, and protected players. Healing, protection, absorption,
seeing, persuasion, movement powers, and hostile powers have situational
policies. **Force Throw and Deadly Sight are not started when fists-peace or
team play is enabled**, because their stock area effects cannot provide the
same target protection as directed attacks. Turning off Force prevents new
casts and releases or cancels held input where the stock script permits it;
already active effects retain the boundary described above.

## Stock CTF behavior

For a team session, the launcher requests alternating red and gold teams in
roster order. In stock CTF, bots must physically enter the normal team-selection
corridors. The original COGs assign the team and teleport the player into play.
Those scripts also apply the stock red/gold team model and saber, so a bot's
roster skin is replaced by the team appearance in CTF. Its name and chat persona
remain recognizable.

The objective policy distinguishes taking the enemy flag, returning a dropped
own flag, carrying the enemy flag home, and escorting or defending as needed.
Captures still require touching the own flag at home while carrying the enemy
flag, through normal movement and the stock scripts. The bot does not write
flag ownership, teams, teleports, or scores to bypass those rules. Later
live matches are in the [map and ruleset coverage](../docs/MAP_PLAY_COVERAGE.md):
both players pursued flag objectives in all 12 stock CTF combinations, and six
produced a confirmed capture. The first build's catalog and policy checks are
in the [behavior and evidence report](../docs/BOTS_BEHAVIOR.md).

## Roster and chat

| Profile id | Visible player name | Stock model | Stock sound class | Force build |
|---|---|---|---|---|
| `boba_fett` | `Bot_BobaFett` | `kyh4.3do` | `kybobafett.snd` | Dark, competitive |
| `jan_ors` | `Bot_JanOrs` | `kya10.3do` | `kyfemale.snd` | Light, competitive |
| `kyle_katarn` | `Bot_Katarn` | `ky.3do` | `ky.snd` | Light, competitive |
| `stormtrooper` | `Bot_Trooper` | `kym13.3do` | `kytrooper.snd` | Dark, competitive |
| `bossk` | `Bot_Bossk` | `kyi14.3do` | `kybossk.snd` | Dark, competitive |
| `greedo` | `Bot_Greedo` | `kya17.3do` | `kygreedo.snd` | Dark, competitive |
| `sariss` | `Bot_Sariss` | `kya9.3do` | `kyfemale.snd` | Dark, competitive |
| `yun` | `Bot_Yun` | `kya18.3do` | `kyyun.snd` | Dark, competitive |
| `lily` | `Bot_Lilitari` | `ky.3do` | `ky.snd` | Dark, competitive |

`python3 -m bots.run --list-profiles` prints this roster followed by the
fourteen Mysteries of the Sith specialists described under
[Standalone launcher](#standalone-launcher).

The `Bot_` prefix identifies the players as bots. The nine profiles above
contain 148 original fan-written lines, divided into spawn, kill, death, and
ambient contexts. They are not official dialogue or live language-model output. Bots
do not generate replies to arbitrary player chat.

The scheduler uses ordinary multiplayer chat, a per-bot cooldown of 90–150
seconds, staggered first lines, and a shared 35-second minimum between lines
from bots launched in the same invocation. Separate invocations do not share
this gate. Disable **Occasional character chat** before starting, or use
`--no-taunts` for a standalone run.

## Standalone launcher

The CLI remains available. Start the dedicated server first, then use its
configuration file with `game_data` pointing to your original installed JK
data. An explicit CLI invocation launches bots independently of the manager's
`bots_enabled` switch, so avoid also enabling the same roster in the panel.

From the repository root:

```bash
python3 -m bots.run --list-profiles
python3 -m bots.run --server-config examples/jk.json --profiles boba_fett,jan_ors
```

`examples/jk.json` is a template: update its game path and session settings
first. The launcher connects to `127.0.0.1:<native_port>` by default. It does
not start, reconfigure, or stop the server. Without `--profiles`, it uses the
configuration's `bots_profiles` roster and reads the configured combat and chat
defaults.

For a bounded run against another address:

```bash
python3 -m bots.run --server-config /absolute/path/server.json \
  --connect game-server.example:3500 \
  --profiles boba_fett,jan_ors --seconds 300
```

For a Mysteries of the Sith server (`"game": "mots"`, `game_data` pointing
to the MotS install), each client starts with `-motsCompat` and gets
`OPENJKMOTS_ROOT` (the engine ignores `OPENJKDF2_ROOT` in MotS mode). It also
gets `JK_BOT_PERSONALITY`. In a Personalities session (`game_flags` without
`4096`), bots take their specialist class or a balanced rotation, and wear a
matching retail `models.dat` skin. Ranked-Jedi sessions (`4096`, plus `8192`
for saber-only `JKM_SABER`) send `auto`. `--profiles` also accepts the MotS
specialists from `mots_profiles`: `mara`, `dark_mara`, `luke`, `vader`, `ig88`,
`scout_trooper`, `tie_pilot`, `cyborg_scout`, `imp_commando`, `rebel_cmdr`,
`imp_admiral`, `t800`, `emperors_hand` and `lord_vader`.

```bash
python3 -m bots.run --server-config mots.json --profiles mara,boba_fett,jan_ors,imp_commando
```

The manager panel's roster and `bots_enabled` switch remain JK-only for now.

| Option | Effect |
|---|---|
| `--profiles ID,ID` | Select 1–4 different members of the roster. |
| `--engine /absolute/path/jk-bot-client` | Use another bot executable in place of the server-configured or packaged `jk-bot-competitive`. |
| `--runtime /absolute/path/bot-runs` | Store isolated run directories here. |
| `--seconds 300` | Stop this invocation's bots after five minutes. `0` runs until interrupted. |
| `--no-taunts` | Disable all bot chat for this invocation. |
| `--behavior-file /absolute/path/behavior.cfg` | Read live rules from an existing file managed by the caller. |
| `--tactics-file /absolute/path/tactics.cfg` | Baseline tactic values for every bot; see [Tactics and the coach](#tactics-and-the-coach). |
| `--connect HOST:PORT` | Join this server in place of `127.0.0.1:<native_port>`. |
| `--companion-port N` | Enable the private loopback [companion](../docs/COMPANION.md) API. `0` chooses a port. |
| `--companion-chat` | Authorize companion chat for this run. |
| `--adaptive-lily` | Enable the adaptive controls on a selected `lily` seat. |
| `--scratch-root /absolute/path` | Stage the private game copy here; `ADJOIN_MATCH_SCRATCH` sets the same directory. |

A standalone run uses fixed rules by default. Its retained `behavior.cfg`
records the settings, and the engines read a private snapshot. This allows a
later match with the same seat, engine and rules to apply a learned geometry
prior at startup. To use live controls from the command line, create a
behavior file before launching and pass its path with `--behavior-file`.
The control panel uses live mode for its managed seats.

In a live run, replace the supplied file atomically with all four lines:

```ini
version=1
sabers_only=0
fists_peace=0
force_enabled=1
```

`fists_peace` is still read so older files stay valid, but bots currently
ignore it: a player holding fists is fought like anyone else.

Only `0` and `1` are accepted. A missing, partial, duplicate, or invalid setting
preserves the last valid rules. Each seat's engine reports when it applies a
change. Subsequent edge outcomes train the corresponding guns/sabers and Force
bank. Intermediate Force ranks can play and train the no-Force bank whenever
Force is explicitly disabled. Map-specific route recall follows the effective
rules. The distributed native engine loads a general geometry prior once at
startup, so live runs leave automatic general priors off. A later fixed run can
use the weights earned in live games. The panel handles live file updates for
its managed bots.

Use Ctrl+C to stop the launched bots. The launcher owns their process groups
and its own Xvfb, if needed, and leaves the running server and unrelated
processes alone. If a component exits, a join is rejected, or a bot has not
joined after 90 seconds, it stops its own roster and returns failure. A bounded
run that ends before all bots join also returns failure.

## Native headless JKZone launcher (`bots.jkzone`)

`python3 -m bots.jkzone` hosts or joins JediKnight.Zone (or private WSRelay)
rooms directly with native `-headless` [OpenJedaii](https://github.com/CodaLilitari/OpenJedaii) bot processes
from the bundled Linux x86-64 `jk-bot-jkzone` executable. The [v180 receipt](../native/jkzone-openjedaii-v180-build.json) names its base and patch. See the
[native build guide](../native/README.md#native-headless-jkzone-build-openjedaii) for building, verification and relinking.
It requires no Chromium, Xvfb, or GPU, uses `libdatachannel` direct WebRTC links
by default (`--direct` / `--no-direct`), and reads/writes `navigation_memory.py`
directly on local disk (`--nav-memory` / `--no-nav-memory`).

**Spectator downloads.** When a spectator requests a custom map or mod, the
bundled Linux host sends it over up to two HTTP connections. They share a
single upload budget of 1,024 KiB/s of encoded data by default. The host
uses level 6 raw DEFLATE when it makes a block smaller. If the feed is busy,
the host slows down and sends the remaining blocks one at a time. After
a connection failure, it retries the affected block on a fresh connection.

Set
`OPENJKDF2_JKZONE_FEED_KIBPS=2048` before starting the host to allow up to
2,048 KiB/s. Use an integer from 128 to 4096. Invalid values select the
default. Reduce the budget on a narrow uplink if latency increases. This
setting affects the host's uploads to the spectator feed. Players joining a
room use a separate transfer path with direct links and relay fallback.

Two subcommands are provided: `host` (1 host bot plus 0 or more joining bots)
and `join` (1 or more joining bots entering an existing room by `--room-id` or
exact `--room-name`).

```sh
# Host a public JK1 CTF room with 4 bots on a custom episode
python3 -m bots.jkzone host \
  --engine /path/to/openjkdf2 --data /path/to/jk1-data \
  --runtime /path/to/bot-runs --public-room \
  --room-name "CTF_NF_Guns" --game jk1 --mode nf-ctf \
  --episode-gob /path/to/episode.gob --episode EpisodeName --map map.jkl \
  --playlist EpisodeName:map.jkl --cycle-maps --score-limit 100 \
  --hit-rules hit-what-you-see --hit-reach 300 --tick-rate 16 \
  --max-players 10 --host-seat boba --seats jan,yun,greedo \
  --seat-teams boba=1,jan=2,yun=1,greedo=2

# Host a Free Demo Room match (uses jk1mpdem.gob)
python3 -m bots.jkzone host \
  --engine /path/to/openjkdf2 --data /path/to/demo-data \
  --runtime /path/to/bot-runs --demo --public-room \
  --room-name "Demo_NF_Guns" --game jk1 --mode nf-guns \
  --host-seat boba --seats jan,lily,t800

# Join an existing room by ID
python3 -m bots.jkzone join \
  --engine /path/to/openjkdf2 --data /path/to/jk1-data \
  --runtime /path/to/bot-runs --room-id 42 --seats boba,jan
```

Key options:

- `--game {jk1,mots}` (plus `auto` on `join`) and `--mode` (`ff-guns`,
  `nf-guns`, `ff-sabers`, `nf-sabers`, `ctf`, `nf-ctf` for JK1;
  `personalities`, `ranked-jedi`, `sabers`, `ktfy`, `ctf` for MotS).
- `--demo` enables Free Demo Room mode (`-jkzoneDemo` /
  `OPENJKDF2_JKZONE_DEMO=1`).
- Custom content and mods: repeatable `--episode-gob`, `--model-gob`,
  `--mod-pack`, `--mod-dir`, `--mod-gobs` (highest priority first),
  `--mod-name`, `--sbx {auto,on,off}`, `--sbx-style`, `--sbx-styles`,
  `--saber-colors`, `--red-sabers`, `--personalities`, and `--seat-teams`.
- Host room controls: `--room-name`, `--max-players`, `--episode`, `--map`,
  `--playlist`, `--cycle-maps`, `--score-limit`, `--time-limit`,
  `--hit-rules {classic,hit-what-you-see}`, `--hit-reach`, `--tick-rate`,
  `--password`, and `--public-room`. Hosting on JediKnight.Zone needs
  `--public-room` however its address is written.
- Lifecycle and diagnostics: `--seconds` (`0` runs until `SIGINT`/`SIGTERM`),
  `--join-timeout`, `--stagger`, `--stats-interval` (periodic `/proc` RSS and
  CPU sampling), and `--keep-staged`.

For [ManoWar 2 and 3](../docs/CANDIDATE_V178.md), select the mod with
`--gameplay-mod manowar2` or `--gameplay-mod manowar3` and pass its extracted
rules directory with `--mod-dir`. Both support `--mode dm`, `tdm` and `ctf`.
ManoWar 3 also accepts `ktfy` and `ktfy-friendly`. Add `--wait-for-roster`
to start the match timer once the requested bots have joined. The
[v175 pacing checks](../docs/CANDIDATE_V175.md) describe an earlier client.

With the ManoWar 2 rules on Jedi Knight, bots
[travel by jetpack](../docs/CANDIDATE_V179.md#jet-travel) between places that
no walking route joins. `ADJOIN_MW_GROUND=1` in the launcher's environment
turns that off. `ADJOIN_FLY_TRACE=1` and `ADJOIN_PEER_TRACE=1` add
[diagnostic lines](../docs/CANDIDATE_V179.md#switches-for-tests) to each
bot's log.

In the earlier 60 Hz headless benchmark recorded in
[`native/jkzone-mots-fixes-v170-build.json`](../native/jkzone-mots-fixes-v170-build.json),
four native headless bots on `jk1mpdem:m4.jkl` used `26.7%` total CPU and
`1079.7 MiB` mean RSS across four processes at steady `0.017 s` frame cadence
(`0` initial WebRTC timeouts).

Local launcher tests and the mock JKZone relay/spectator harness:

```sh
python3 -m unittest tests.test_native_jkzone_launcher -v
```

## Tactics and the coach

The tactics overlay first proposed in `native/bot-tactics.patch` is part of the
packaged engines: the native candidate patch carries its tactic table, and the
JKWeb base build applies `web_bots/bot-tactics-web.patch`.
See [Bot movement, tactics and the coach seat](../docs/BOT_TACTICS.md) for the
design as first written.

Seventy named values steer the planner and the movement code: what each heavy gun is worth, how much water costs, whether
the bot runs, how long it may stay in one spot before it must go elsewhere,
whether it fights its way out of water and keeps Force Speed up, whether it
pulls items on the run, how it goes after dropped packs, whether it keeps
clear of, springs and disarms the stock levels' traps and works Nar
Shaddaa's force field, whether it calls a lift that will not come, whether
it opens the floor door of a pit it fell into, how it gets through a narrow
opening from against the wall beside it, whether it swings the saber's heavy
secondary, and how much margin a running jump or a Force Jump leg must have.
`python3 -m bots.tactics list` prints them with their ranges and presets.

- `python3 -m bots.tactics write PATH --preset NAME --set name=value` writes a
  baseline file; pass it to the launcher with `--tactics-file PATH`.
- `python3 -m bots.companion_cli --credentials BOT.json tactics --preset NAME`
  adjusts a running bot through the companion. The engine accepts one
  adjustment every 8 seconds.
- `python3 -m bots.coach --credentials BOT.json --memory FILE --label NAME`
  tries presets on a running bot and keeps the ones that score.

## Isolation and diagnostics

Standalone runs have timestamp/random identifiers under `runtime/bots`;
managed bot runs live inside the corresponding server session directory.
Every bot has its own player profile, XDG directories, registry, log, and
generated `persona.tsv`. Only `resource` and `episode` trees are staged from
the installed game; human profiles and settings are not imported. Game input
filenames are lowercased for the Linux client, ambiguous case collisions and
directory cycles are rejected, and video directories are skipped. Archives are
normally hardlinked as read-only game inputs, with copying across filesystems.
Never edit staged game archives in place: a hardlink shares the original bytes.

The run's `session.json` records the roster, requested teams and Force builds,
behavior file, model, directory, PID, joined slot/network ID, exit status, and
errors. `requested_team` is the requested team, not evidence that the stock CTF
lobby assigned it; actual team selection must be observed in gameplay or logs.
Each `client.log` contains the native client's detailed output,
including `BOT_LOADOUT`, `BOT_BEHAVIOR`, `BOT_PROVOKED`, `BOT_FORCE_INPUT`, and
status diagnostics when those events occur. `BOT_JOINED` establishes a joined
client; `BOT_FORCE_INPUT` establishes a requested input. Neither alone proves
successful damage, a Force effect, a route, a capture, or client compatibility.

For a direct native diagnostic run, `JK_BOT_TRACE_FORCE=1` enables
`BOT_FORCE_STATE` at most twice per bot-clock second. It samples only the bot's
own health, shields, mana, actor flags, stars and active-power mask. The stars
run from bin 21 through 34; active-mask bit zero is bin 21. An `immobile` sample
reports the stock actor flag, not which player or power caused it. The managed
launcher deliberately does not forward arbitrary ambient bot environment
variables. A sampled trace can miss effects shorter than its interval.
`xvfb.log` is present when the launcher created the display.

Configuration, lifecycle, and catalog regression checks:

```bash
python3 -m unittest tests.test_bots tests.test_bot_manager tests.test_bot_maps -v
```

The process tests use small helper programs. Engine policy tests use controlled
game-state and collision fixtures. Their scope and the separate live evidence
are recorded in [the current behavior report](../docs/BOTS_BEHAVIOR.md).

### Authored multiplayer starts

Run `python -m bots.spawn_atlas --game-data PATH --output atlas.json` from the
repository root with your installed JKDF2 game-data directory. The command reads
`Episode/JK1MP.GOB` and `Episode/JK1CTF.GOB`, recording archive and map SHA-256
hashes and the authored player starts from the nine expected maps. Keep generated
map data private. Check the exit code and report status before using the output.
Incomplete input or invalid records produce an error report and a nonzero exit.

Each start retains the source thing index, zero-based order among all placed
things, position, orientation (pitch, yaw, roll), sector and effective template
properties. Authored order can differ from index order. Engine start ordinals,
team/lobby eligibility and traversable routes require separate qualification.
