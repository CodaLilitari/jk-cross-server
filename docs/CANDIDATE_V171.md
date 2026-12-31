# Candidate v171 · SBX Special Edition

Adjoin Arena 0.8.0 ships [stock GNS](../native/v171-stock-build.json), [JKWeb](../web_bots/candidate/unified-v171-wasm.json) and [native JKZone](../native/jkzone-mots-fixes-v171-build.json) builds. They share compatible controller changes. JKZone includes the headless pose fix, cadence logging and upstream MotS fixes. Only JKZone was measured in private matches. Supply your own game data and mods.

## Combat

The headless renderer skipped advancing the joint cache. Moving bots could trace their sabers from an old hand position. In an earlier controlled experiment on the merged engine, eight four-minute games with v170 behavior produced zero saber HP damage. Refreshing the cache alone produced 5,266.78 HP. The first revised controller reached 6,791.04 HP, with 66 total credited kills versus 19 originally. Those development runs used red staff Lilitari and green single-saber Jan.

The controller waits for fire and mount cooldowns. Staff play uses pressure, a short roll when safe and a distance and aim check before spending a landing attack. Damage can interrupt Grip, so bots preserve spacing on safe footing during an active hold against a long blade. Jan’s patrol check detects confinement even as route goals change. Short Kyle attacks can start backward and resume forward movement. Testing did not establish a reliable unblockable angle. The staff backstroke uses a different animation and performed poorly in trials.

T800's automatic profile previously requested a single Jerec blade. He now requests red Boc duals in compatible rooms with Jerec fallback if dual support or the stance switch is unavailable. Explicit styles still take precedence. Boc and reverse-grip duals use a short pulse with an angled entry when aligned. Academy keeps its separate timing because shortening it hurt its pilot results.

## Private results

The [per-game record](../qa/sbx-v171.json) includes setup failures, a full rerun, loadouts, scores, damage and pacing. All 25 JK1 profiles passed across 26 two-minute matches. Each played both maps and both host roles. Jan filled the extra seat. All 13 profiles requesting dual sabers showed a second hilt. T800 had both hilts in all 22 matching samples.

The comparison used two native clients running the same policy in each 240-second game, JK1MP m_boss15 and m_boss17, alternating hosts, classic hits and full Force. Control already includes the pose, staff, Jan and Grip work. Auto compares Jerec to Boc plus the timing changes. The last row holds the weapon constant. Jan stayed light-side with explicit green Kyle. Damage comes from victim logs. Falls can add deaths without credited kills.

| T800 vs Jan | Games per build | Control kills / deaths | v171 kills / deaths | Saber HP, control → v171 | Force HP, control → v171 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Auto vs single | 8 | 27 / 31 | 41 / 29 | 2,733.23 → 4,216.79 | 981.80 → 879.78 |
| Auto vs long | 24 | 48 / 102 | 43 / 117 | 4,139.48 → 3,645.43 | 2,870.77 → 3,262.38 |
| Boc vs long | 8 | 14 / 39 | 16 / 40 | 1,219.00 → 1,096.07 | 937.73 → 982.82 |

The single matchup improved. Long Jan still controlled reach and the automatic switch cost T800 kills in that matchup. The two long batches are pooled. The fixed-Boc result is mixed. These trials cannot predict wins against humans.

The accelerated builds replace the clock and transport for private pairs. The packaged binary ran separately twice with a loopback relay and direct WebRTC disabled. Nine five-second samples across Lilitari, Jan and T800 gave 60.00–60.14 simulation frames/s, maximum frame 16.94 ms and zero frames over 33 ms. There is no rendered FPS. These short checks do not measure public network latency or long-run behavior.

## Reproduce the comparison

The [JKZone launcher](../bots/README.md#native-headless-jkzone-launcher-botsjkzone) finds the Linux x86-64 binary automatically. For a source build, start with [the pinned MotS fixes tree](https://github.com/CodaLilitari/OpenJKDF2-MotS-Fixes/tree/12d43b064e28f1ffd49d8fc50b63420145726b56) with submodules. Set ARENA to this repository, SRC to the engine and WORK to a fresh absolute directory outside Git. Use the engine’s Linux dependencies, Clang, Ninja, util-linux with setpriv and Python with aiohttp. Set DATA to private JK1MP data and MOD to the unpacked SBX Special Edition folder, preferably on the same filesystem as WORK.

~~~bash
set -eu
git -C "$SRC" apply "$ARENA/native/candidate/bot-jkzone-mots-fixes-v171.patch"
CC=clang CXX=clang++ cmake -S "$SRC" -B "$WORK/build" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DOPENJKDF2_AGENT_HOOKS=OFF -DOPENJKDF2_ENABLE_VULKAN=OFF
cmake --build "$WORK/build" --target openjkdf2 -j 4
python3 "$ARENA/native/tests/run_sbx_unit_tests.py" --source "$SRC"
mkdir -p "$WORK/reference/src"
cp -r "$SRC/src/AI" "$WORK/reference/src/"
(cd "$WORK/reference" && patch -p1 < "$ARENA/native/candidate/sbx-v171-control.patch")
T="$SRC/scripts/sbx_training"
export LD_LIBRARY_PATH="$ARENA/bin/bots-linux-x86_64:$WORK/build"
python3 -B "$T/check.py"
python3 -B "$T/check_metrics.py"
python3 -B "$T/build.py" --build "$WORK/build" --out "$WORK/engines" \
  --control-ai "$WORK/reference/src/AI"
set -- --arena "$ARENA" --engines "$WORK/engines" --data "$DATA" --mod "$MOD" --jobs 2 --timeout 90
python3 -B "$T/roster.py" "$@" --repeat 2 --seconds 120 --out "$WORK/roster"
python3 -B "$T/tournament.py" "$@" --group compare --repeat 2 --seconds 240 \
  --lily-seat t800 --lily-style auto --jan-style single-kyle --out "$WORK/single"
python3 -B "$T/report.py" "$WORK/single/results.json"
~~~

Apply the optional control patch only to the copied AI. This reproduces the comparison without the internal commits mentioned in the training README. For long Kyle change single-kyle to long-kyle and use six repetitions. For the fixed Boc comparison use dual-boc and long-kyle for two repetitions. Use fresh outputs each time. The runner’s historical lily and jan field names denote seats. Consult roster for identities.

For an object-level relink extract [the JKZone bundle](../native/jkzone-relink-linux-x86_64.tar.gz) outside Git. Install Clang and Linux engine link dependencies. Run **python3 relink.py** to rebuild libsmacker and relink. Use a fresh extraction and **python3 relink.py --original-objects --noble /path/to/noble-libs** for the release link using Ubuntu 24.04 shared libraries named in the script. The original objects reproduced the stripped binary byte for byte. Packaging reuses the stock GNS and Opus inputs. The [stock](../native/README.md) and [web](../web_bots/README.md#build-and-relink) recipes are separate.
