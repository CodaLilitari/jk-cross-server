"""Run the stock physics fixture on a patched JKZone source tree.

Use the current direct-shot boundary alongside the earlier off-axis checks.
The original v168 suite remains pinned to its own historical patches.
"""
from pathlib import Path
import sys
import runpy

if not __debug__:
    raise RuntimeError("Use assertions")
if len(sys.argv) != 2:
    raise SystemExit("Specify a patched engine source directory")
path = Path(__file__).resolve().parents[2] / "tests/test_bot_sbx_nav.py"
suite = runpy.run_path(str(path))
source = suite["C_HARNESS"].splitlines()
# The v171+ JKZone controller can spend the final 25 mana on an aligned
# shot over safe ground. Retain the original off-axis health thresholds.
extra = []
for mana in (264, 265, 274):
    line, = [i for i, s in enumerate(source)
             if "assert(jkBotSbx_DestructionAllowed" in s and f", {mana}.0f, 0," in s]
    assert "0, 4.0f, 1, 0," in source[line + 1]
    if mana == 264:
        for value, allowed in [(249, 0), (250, 1), (264, 1)]:
            extra.append(source[line].replace("264.0f", f"{value}.0f"))
            extra.append(source[line + 1].split(" == ")[0] + f" == {allowed});")
    source[line + 1] = source[line + 1].replace("0, 4.0f, 1, 0,", "0, 4.01f, 1, 0,")
extra.append('    printf("PASS aligned vs off-axis Destruction thresholds\\n");')
offset, = [i for i, s in enumerate(source) if 'printf("PASS test_v168_void_mana' in s]
source[offset:offset] = extra
run = suite["run_for_tree"]
run.__globals__["C_HARNESS"] = '\n'.join(source) + '\n'
# The newer vanilla planner splits JK and MotS. Check both and preserve
# the SBX profiles for enabled and disabled Force.
guard = suite['VANILLA_GUARD_C_TEMPLATE']
old = "assert(fabsf(Bot_MaxDropLimit() - 1.70f) < 1e-6f);"
assert guard.count(old) == 1
run.__globals__["VANILLA_GUARD_C_TEMPLATE"] = (
    "static int Main_bMotsCompat;\n" +
    guard.replace(old, """
    assert(fabsf(Bot_MaxDropLimit() - 1.95f) < 1e-6f);
    Main_bMotsCompat=1;
    assert(fabsf(Bot_MaxDropLimit() - 1.70f) < 1e-6f);
    Main_bMotsCompat=0;""")
)
run(Path(sys.argv[1]).resolve())
