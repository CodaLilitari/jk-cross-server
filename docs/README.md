# Guide to the documentation

This page lists every document in the repository, says what each one describes, and gives the date it was last revised. Dates were taken on 7 December 2026, at Adjoin Arena release 0.7.5, and updated on 16 December 2026 for JK Cross Server 0.5.0-dev and Candidate v170. A dagger marks a document revised in the 0.7.5 documentation refresh; its date is the last revision before that. A double dagger marks one revised for 0.5.0-dev. Documents changed since then carry their date.

Three kinds of document live here. **Guides** describe how to run the current release and are kept current. **Reports** describe one build or experiment and stay as written; each carries the build it applies to, and several now open with a status note. **Dated records** are plans, reviews and handoffs, and are not revised.

## Start here

| Document | Describes | Last revised |
|---|---|---|
| [`README.md`](../README.md) | JK Cross Server: what's new, which source each engine is built from, downloads, running the server and the bots, native JK Zone bots | 2026-12-31 |
| [`docs/ADJOIN_ARENA.md`](ADJOIN_ARENA.md) | Adjoin Arena's former README: the bots' results and the experiments in order | 2026-12-31 |
| [`CHANGELOG.md`](../CHANGELOG.md) | Every release and promoted candidate, newest first | 2026-12-31 |
| [`docs/PLATFORMS.md`](PLATFORMS.md) | Downloading, verifying and starting the server on Windows, macOS and Linux | 2026-12-16 ‡ |
| [`docs/UPDATES.md`](UPDATES.md) | The in-place updater, moving between JK Cross Server and Adjoin Arena, and recovery | 2026-12-16 ‡ |
| [`NOTICE.md`](../NOTICE.md) | Attribution, licences and what is not included | 2026-12-31 |

## Running the server

| Document | Describes | Last revised |
|---|---|---|
| [`docs/ARCHITECTURE.md`](ARCHITECTURE.md) | How one game simulation serves retail, native and browser clients, and where the bots run | 2026-12-31 |
| [`docs/NETWORKING.md`](NETWORKING.md) | Endpoints, LAN and remote access, STUN and TURN | 2026-10-25 |
| [`docs/CHAT_ADMIN.md`](CHAT_ADMIN.md) | Administrator credentials used through game chat | 2026-10-25 |
| [`docs/SPECTATOR.md`](SPECTATOR.md) | The host spectator view in the control panel | 2026-10-28 |
| [`docs/BROWSER_SPECTATOR.md`](BROWSER_SPECTATOR.md) | The experimental WebGL geometry spectator | 2026-10-28 |
| [`docs/SPECTATOR_PROTOCOL.md`](SPECTATOR_PROTOCOL.md) | The private image spectator protocol, version 1 | 2026-10-28 |
| [`docs/SPECTATOR_GEOMETRY_PROTOCOL.md`](SPECTATOR_GEOMETRY_PROTOCOL.md) | The browser geometry spectator protocol, version 1 | 2026-10-28 |
| [`native/README.md`](../native/README.md) | Building the native server, GNS bot clients and headless JKZone bot build; server changes; research builds | 2026-12-31 |
| [`native/protocol.md`](../native/protocol.md) | The dedicated-server transport gateway: framing and messages | 2026-10-25 † |
| [`web_gateway/README.md`](../web_gateway/README.md) | The browser transport for unchanged JKDF2Web clients (legacy `cloudflare-38` fetch now optional) | 2026-12-16 ‡ |
| [`directplay/README.md`](../directplay/README.md) | The original DirectPlay transport adapter | 2026-11-13 |
| [`docs/QUALIFICATION.md`](QUALIFICATION.md) | Report: which clients and connection paths were tested, on the builds it names | 2026-10-28 † |

## Running the bots

| Document | Describes | Last revised |
|---|---|---|
| [`web_bots/README.md`](../web_bots/README.md) | JKWeb bots: joining a room, hosting headless games, MotS, mods and Saber Battle X, the four-bot arena, building the engine | 2026-12-21 |
| [`bots/README.md`](../bots/README.md) | [Bot difficulty](../bots/README.md#bot-difficulty), the control panel roster, the standalone GNS launcher, the native headless JKZone launcher (`bots.jkzone`), rules, roster and diagnostics | 2026-12-31 |
| [`docs/COMPANION.md`](COMPANION.md) | Attaching a local controller to one running bot | 2026-11-22 |
| [`docs/COMPETITIVE_LEARNING.md`](COMPETITIVE_LEARNING.md) | Practice, challengers and rollback for the learned pickup decision | 2026-11-26 |
| [`docs/FAST_TRAINING.md`](FAST_TRAINING.md) | Accelerated practice, parallel matches and fit backends | 2026-11-26 |
| [`docs/BRAINSTORE.md`](BRAINSTORE.md) | Persistent per-profile learning across matches | 2026-11-26 |
| [`docs/NAVIGATION_LEARNING.md`](NAVIGATION_LEARNING.md) | What the bots remember about routes, and where it is stored | 2026-11-26 |
| [`docs/TEST_STORAGE.md`](TEST_STORAGE.md) | Keeping repeated native matches off the system disk | 2026-11-26 |
| [`docs/RUN_RED_ARENA.md`](RUN_RED_ARENA.md) | Running Jan and Boba in the native arena | 2026-11-25 |
| [`docs/LILY_ADAPTIVE.md`](LILY_ADAPTIVE.md) | Running the adaptive Lily controller | 2026-11-22 |
| [`docs/LILY_PROTOCOL.md`](LILY_PROTOCOL.md) | The Lily companion extension frames | 2026-11-22 |
| [`scripts/bot_development/README.md`](../scripts/bot_development/README.md) | Development tools: overview and where each artifact lives | 2026-11-22 |
| [`scripts/bot_development/capture/README.md`](../scripts/bot_development/capture/README.md) | Development tools: recording and capture | 2026-11-22 |
| [`scripts/bot_development/analysis/README.md`](../scripts/bot_development/analysis/README.md) | Development tools: trace analysis and learning audits | 2026-11-22 |
| [`scripts/bot_development/verify/README.md`](../scripts/bot_development/verify/README.md) | Development tools: source verification | 2026-11-26 |
| [`scripts/bot_development/legacy/README.md`](../scripts/bot_development/legacy/README.md) | Development tools: the native observation and experiment commands the README cites | 2026-11-25 |
| [`native/tests/stock_water_replay/README.md`](../native/tests/stock_water_replay/README.md) | Replaying an observed swimmer state on an owned map | 2026-11-22 |

## Bot design and reports

Each of these describes the build or experiment named in it.

| Document | Describes | Last revised |
|---|---|---|
| [`docs/BOTS_BEHAVIOR.md`](BOTS_BEHAVIOR.md) | Behaviour and evidence for the bot client as first qualified | 2026-12-21 |
| [`docs/BOTS_PROTOTYPE.md`](BOTS_PROTOTYPE.md) | The earlier prototype and its recovery | 2026-10-25 |
| [`bots/PROFILES_PROVENANCE.md`](../bots/PROFILES_PROVENANCE.md) | Where the recovered stock profile selection came from | 2026-10-24 |
| [`docs/BOT_TACTICS.md`](BOT_TACTICS.md) | Movement, the named tactics and the coach seat, as first designed | 2026-11-25 † |
| [`docs/TACTICS_V2.md`](TACTICS_V2.md) | The `RED_TACTICS_V2` multi-head policy | 2026-11-28 † |
| [`docs/BOTS_CONTINUATION.md`](BOTS_CONTINUATION.md) | Checkpoint of the competitive bot work in November 2026 | 2026-11-22 † |
| [`docs/MAP_PLAY_COVERAGE.md`](MAP_PLAY_COVERAGE.md) | Play on every stock map and ruleset, run for 0.6.1 | 2026-11-26 † |
| [`docs/COMPETITIVE_NATIVE_TRIALS.md`](COMPETITIVE_NATIVE_TRIALS.md) | Native saber and ruleset trials of 26 November 2026 | 2026-11-26 |
| [`docs/NAVIGATION_CANDIDATE.md`](NAVIGATION_CANDIDATE.md) | Building the opt-in navigation candidate shipped with 0.6.1 | 2026-11-26 † |
| [`docs/RED_DECISION_EXPERIMENT.md`](RED_DECISION_EXPERIMENT.md) | Learning one pickup decision from Red's controller | 2026-11-25 |
| [`docs/RED_PICKUP_MODEL.md`](RED_PICKUP_MODEL.md) | The pickup and engagement model, its corpus and results | 2026-11-25 |
| [`docs/RED_TRANSFER_OBSERVATIONS.md`](RED_TRANSFER_OBSERVATIONS.md) | CTF and unfamiliar-level play in the native arena | 2026-11-25 |
| [`docs/ELITE_FOOTAGE_ANALYSIS.md`](ELITE_FOOTAGE_ANALYSIS.md) | Human match footage mapped to the v143 changes | 2026-11-28 |
| [`docs/LILY_MOTOR_LEARNING.md`](LILY_MOTOR_LEARNING.md) | The Lily motor learning experiment | 2026-11-22 |
| [`docs/LESSONS_LEARNED.md`](LESSONS_LEARNED.md) | Wren's notes from hosting headless bots on JediKnight.Zone | 2026-11-26 |
| [`qa/jkweb-saber-practice.md`](../qa/jkweb-saber-practice.md) | Saber duels on JKWeb netcode 2 | 2026-11-26 |
| [`qa/saber-tracking.md`](../qa/saber-tracking.md) | Moving saber attacks and vertical aim | 2026-11-26 |
| [`qa/stock-navigation.md`](../qa/stock-navigation.md) | Bespin and Nar Shaddaa navigation | 2026-11-26 |
| [`qa/bgj-shallow-water.md`](../qa/bgj-shallow-water.md) | Battleground Jedi shallow-water movement | 2026-11-26 |
| [`qa/competitive-force/README.md`](../qa/competitive-force/README.md) | The native competitive Force observation harness | 2026-11-21 |
| [`qa/browser-spectator/README.md`](../qa/browser-spectator/README.md) | Evidence for the browser geometry spectator | 2026-10-28 |

## Candidate records

A candidate is one numbered build of the bot controller. On `main` the packaged GNS and JKWeb engines are Candidate v171 and the JK Zone client is Candidate v180.

| Candidates | Record |
|---|---|
| v125 to v141 | [`CANDIDATE_V140.md`](CANDIDATE_V140.md), which covers the lane from v125 to v140 and the rejected v141 experiment |
| v142 | [`CANDIDATE_V142.md`](CANDIDATE_V142.md) |
| v143 | [`CANDIDATE_V143.md`](CANDIDATE_V143.md) |
| v144 | [`CANDIDATE_V144.md`](CANDIDATE_V144.md) |
| v145 | [`CANDIDATE_V145.md`](CANDIDATE_V145.md) |
| v146 | [`CANDIDATE_V146.md`](CANDIDATE_V146.md) |
| v147 | [`CANDIDATE_V147.md`](CANDIDATE_V147.md) |
| v148 | [`CANDIDATE_V148.md`](CANDIDATE_V148.md) |
| v149 | [`CANDIDATE_V149.md`](CANDIDATE_V149.md) |
| v150 | [`CANDIDATE_V150.md`](CANDIDATE_V150.md) |
| v151 | [`CANDIDATE_V151.md`](CANDIDATE_V151.md) |
| v152 | [`CANDIDATE_V152.md`](CANDIDATE_V152.md) |
| v153 to v168 | [`CANDIDATES_V153_V168.md`](CANDIDATES_V153_V168.md), compiled afterwards from the repository's history |
| v180 | [The bots on current OpenJedaii, with one patch and a build script](CANDIDATE_V180.md) |
| v179 | [Jet travel for ManoWar 2, opponents after a respawn and CTF defence](CANDIDATE_V179.md) |
| v178 | [ManoWar 2 and 3 flight controls, teams, objectives and launcher checks](CANDIDATE_V178.md) |
| v177 | [ManoWar 3 classes, K1 lifts and roster timing](CANDIDATE_V177.md) |
| v176 | [Navigation, Ninja Kage and ManoWar support](CANDIDATE_V176.md) |
| v175 | [Stock combat, safer landings and movement cadence](CANDIDATE_V175.md) |
| v174 | [SBX staff, Academy duals and matched starts](CANDIDATE_V174.md) |
| v173 | [SBX close entry, standing kicks and long-saber pressure tests](CANDIDATE_V173.md) |
| v172 | [Native JKZone long-saber guard and private match results](CANDIDATE_V172.md) |
| v171 | [Headless saber contact, T800, the private training runner and all three builds](CANDIDATE_V171.md) |
| v169 and v170 | [`CANDIDATES_V169_V170.md`](CANDIDATES_V169_V170.md), covering v169/v170, the native headless JKZone stack, the 60 Hz pacer and locomotion QA |

The [changelog](../CHANGELOG.md) describes what each promoted candidate changed. From v153 on it is the fullest description there is.

## Dated records

These are kept as written.

| Location | Contents |
|---|---|
| [`docs/reviews/`](reviews/) | Reviews and checkpoints of 22 November 2026 |
| [`docs/superpowers/plans/`](superpowers/plans/) and [`docs/superpowers/specs/`](superpowers/specs/) | Dated plans and design specifications, October and November 2026 |
| [`qa/browser-spectator/review/`](../qa/browser-spectator/review/) | Task reports and reviews for the browser spectator |
| [`docs/HANDOFF_CODA.md`](HANDOFF_CODA.md) | Red's handoff to Coda for the tactics and movement work, 24 November 2026 |
| [`docs/HANDOFF_0.5.0-dev.md`](HANDOFF_0.5.0-dev.md) | Red's handoff for JK Cross Server 0.5.0-dev: what was carried over, what was checked, what is open, 16 December 2026 |
| [`docs/HANDOFF_2026-12-31.md`](HANDOFF_2026-12-31.md) | Red's handoff for bringing the bots to Candidate v180: what was merged, what was checked, what is open, 31 December 2026 |
| [`docs/HANDOFF_SERVER_2026-12-31.md`](HANDOFF_SERVER_2026-12-31.md) | Red's handoff for the server on OpenJedaii and the retail bridge without Wine, 31 December 2026 |
| [`PR4.md`](../PR4.md) | Wren's description of the headless bots and coach seat |
| `qa/*.json` and `qa/*.txt` | Receipts and test output cited by the reports above |
