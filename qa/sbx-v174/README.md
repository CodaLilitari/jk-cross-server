# Private SBX paired training on Linux

Use the [v174 build order](../../docs/CANDIDATE_V174.md) first. Keep the same shell, working directory and variables. The engine's scripts/sbx_training/README.md covers the dependencies. Use a finished external Linux Ninja build from the same engine tree with compile_commands.json, JKZone, fixed physics and microsecond timing. Install Clang, Ninja, Python with aiohttp and util-linux with setpriv. Use your own licensed data. Game data, unpacked mod and training outputs must share a filesystem that supports executable files and hard links.

Set the following absolute paths in addition to ARENA, PREV, Q and R from the build instructions.

- BUILD points to the finished Linux engine build.
- ORIGINAL points to v171 src/AI. This comparison uses v171 as original Jan.
- PRESSURE points to a separate v172 src/AI after applying [Pressure](../sbx-v173/pressure.patch) to its engine tree.
- PY points to the Python interpreter with the training dependencies.
- STOCK points to the game data directory containing JK1MP. MOD points to the unpacked SBX Special Edition directory.

The harness uses the pre-existing engine training code with an overlay outside the checkout. It checks the generated clock, build and synchronization sources against their recorded hashes. Only the test binary contains the three-way dispatcher. Its inputs are the frozen v173, earlier staff and current controller trees. The opponent runs a separate binary.

~~~bash
set -eu
unset PYTHONOPTIMIZE
export TRAINING="$PWD/scripts/sbx_training" JOBS="$R/jobs" RESULTS="$R/results"
export ARENA PY STOCK MOD
export PYTHONPATH="$ARENA" LD_LIBRARY_PATH="$ARENA/bin/bots-linux-x86_64" SBX_WAIT=spin
mkdir "$JOBS" "$RESULTS"
"$PY" -B "$Q/lab/prepare.py" "$TRAINING" "$R/twin"
"$PY" -B "$Q/lab/route.py" "$PREV" "$R/paired/src/AI" "$PWD/src/AI" "$R/router"
"$PY" -B "$R/twin/build.py" --build "$BUILD" --out "$JOBS/control" --candidate-ai "$PREV" --control-ai "$PRESSURE"
"$PY" -B "$R/twin/build.py" --build "$BUILD" --out "$JOBS/frozen" --candidate-ai "$PRESSURE" --control-ai "$ORIGINAL"
"$PY" -B "$R/twin/build.py" --build "$BUILD" --out "$JOBS/mroute" --candidate-ai "$R/router"
bash "$Q/lab/run.sh" full
~~~

Use check instead of full to run only eight identical-controller pairs. A full run starts with that check. Use fresh output directories for each run. One worker is the default. The original experiment used WORKERS=4. Each pair has two sequential continuations from one private join. Linux fork copies the simulation state of each seat. The parent waits while the child runs the engine loop with the private transport. This design is specific to the tested headless engine. The private binaries are unsuitable for public play.

The first stage must reproduce gameplay hashes and both players' scores across each pair. The final network counters can differ. The runner fails on an invalid start or timeout. Check the per-job logs before retrying. The simulation has a five-second peer timeout and each continuation has a 90-second alarm. High machine load can invalidate a run.

Each batch writes a plan before launching and a JSON result after completion. In results, arms lists controller IDs in execution order. Match rounds by those IDs. Policy 0 is v173, 1 is the earlier staff comparison, and 2 is v174. Long compares 0 with 2, staff compares 1 with 2, and probe compares 0 with 2 against the same staff roster from fresh starts. Each printed line lists the job, policy order, each K/D count in that order and whether the full trace including final network totals matched. Successive sessions can have different aggregate scores.

The [recorded CSV](../sbx-v174.csv) puts the reference first regardless of execution order. Use the following command to check its schedule, scores and parity without a build or game data.

~~~bash
python3 -B "$Q/verify.py"
~~~
