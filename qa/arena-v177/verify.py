"""Audit the private v177 build or run --tables-only on its evidence export."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import hashlib
import json
import subprocess
import sys

if not __debug__:
    raise SystemExit("Enable Python assertions")
here = Path(__file__).resolve().parent
root = here.parents[1]
client = "bin/bots-linux-x86_64/jk-bot-jkzone"


def rows(name):
    with (here / (name + ".csv")).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(tool, *args, code=0):
    p = subprocess.run([sys.executable, "-B", "-I", str(here / tool), *args],
                       capture_output=True, text=True, timeout=30)
    assert p.returncode == code, (tool, p.stdout[-250:], p.stderr[-500:])
    return p.stdout


def check_build():
    receipt = root / "native/jkzone-mots-fixes-v177-build.json"
    # Keep the v177 build and its two practice launchers bound to the original evidence.
    assert sha(receipt) == "60625f061e960a86b88bb84ea8395b45bf57b7dd3b71ea70655c48d9fa885bb3"
    obj = json.loads(receipt.read_text())
    # The archived evidence identifies the original v177 executable and launchers.
    # Check their replacements against the current package without changing those inputs.
    active = json.loads((root / "native/jkzone-mots-fixes-v178-build.json").read_text())
    assert active["baseline_receipt"] == receipt.relative_to(root).as_posix()
    assert active["baseline_client_sha256"] == obj["files"][client]["sha256"]
    assert obj["candidate"] == "v177-jkzone-mots-fixes" and not obj["game_assets_included"]
    # v179 replaced the client and the kit again.
    latest = json.loads((root / "native/jkzone-mots-fixes-v179-build.json").read_text())
    assert latest["baseline_receipt"] == "native/jkzone-mots-fixes-v178-build.json"
    replaced = {client, "native/jkzone-relink-linux-x86_64.tar.gz", "bots/jkzone.py", obj["qa"]}
    later = json.loads((root / "qa/superseded.json").read_text())["files"]
    packaged = json.loads((root / "release-manifest.json").read_text())["files"]
    for name, item in obj["files"].items():
        p = root / name
        assert root in p.resolve().parents, name
        if name in later:
            assert sha(p) == packaged[name]["sha256"], name
            continue
        if name in replaced:
            item = latest["files"].get(name, active["files"][name])
        assert p.stat().st_size == item["bytes"] and sha(p) == item["sha256"], name
    old = json.loads((root / obj["baseline_receipt"]).read_text())["controller_sources"]
    changes = {k for k, v in obj["controller_sources"].items() if old.get(k) != v}
    assert old.keys() == obj["controller_sources"].keys()
    assert changes == {"jkBot.c", "jkBotNavigation.inc", "jkBotManowar.inc", "jkBotMots.inc"}
    assert set(obj["patches"]) <= obj["files"].keys()
    print("Verified v177 evidence and the files that replaced its own")
    return obj


def check_routes():
    grid = defaultdict(dict)
    for r in rows("navigation"):
        index = (r["episode"], r["map"], r["seed"], r["ff"])
        assert r["build"] not in grid[index]
        grid[index][r["build"]] = r
    assert len(grid) == 105 and len({k[:2] for k in grid}) == 35
    for a in grid.values():
        assert all(a["176"][k] == a["177"][k] for k in a["176"] if k not in {"build","sha256"})
    lifts = rows("k1/k1-lift")
    proof = rows("k1/merged")
    assert len(lifts) == len(proof) == 60
    assert {r["pilot"] for r in proof} == {r["v177_log_sha256"] for r in lifts}
    print("105 matched navigation traces unchanged")
    print(run("k1/verify_k1.py").strip())
    air = defaultdict(dict)
    for r in rows("flights"):
        group = air[r["map"],r["seed"]]
        assert r["policy"] not in group
        group[r["policy"]] = r
    assert len(air) == 21
    for g in air.values():
        assert set(g) == {"reference","wide","noassist","merged"}
        assert g["reference"]["motion"] == g["merged"]["motion"]
        assert int(g["noassist"]["assist"]) == 0
    for p in ["noassist","reference","wide","merged"]:
        print(p, "cells / high attempts / high landings / deaths",
              *(sum(int(g[p][k]) for g in air.values()) for k in ("cells","high","high_land","deaths")))


def check_combat():
    results = []
    for directory in ["mots/", "mots/repeat/"]:
        print(next(line for line in run(directory+"verify_mots.py").splitlines() if line.startswith("All " ) and "n=24" in line))
        results.extend(rows(directory+"mots-v177-v176"))
    assert len({r["v177_test_engine_sha256"] for r in results}) == 1
    assert len(results) == 48
    for sample in (results, [r for r in results if r["map"] == "msb4_k1"]):
        print(len(sample), "MotS games, v177 / v176 score",
              *(sum(int(r[v+"_score"]) for r in sample) for v in ("v177","v176")))
    # The rejected experiment has a real mismatch. Validate the data and
    # require the rejection to remain reproducible.
    strict = run("sbx/verify.py", code=2)
    assert "FAILED noninterference" in strict and "v176_sariss" in strict
    print(run("sbx/verify.py","--evidence-only").strip().splitlines()[-2])
    duels = {(int(r["pair"]),r["policy"]):r for r in rows("sbx/sbx-v177") if r["batch"]=="maul"}
    movement = rows("sbx/movement")
    assert len(duels) == len(movement) == 48
    counts = [Counter(), Counter()]
    for r in movement:
        pair = int(r["job"].split("-")[0])
        s = duels.pop((pair,r["arm"]))
        for k in ("map","host","seconds"):
            assert r[k] == s[k]
        for k, v in (("kills","kills"), ("deaths","deaths"), ("strike","presses")):
            assert r[k] == s["lily_"+v]
        assert int(s["order"]) == 1+int(r["side"])
        counts[int(r["arm"])].update({k:int(v) for k,v in r.items() if v.isdigit()})
    for x in counts:
        print("Lily kills / deaths / retreats / follow-ups / aerial / nearby blade damage",
              *(x[k] for k in ("kills","deaths","episodes","next_any","air","air_hit")))


def check_practice(receipt):
    print(run("mano/verify.py").strip())
    seats = rows("practice")
    assert len({s["client"] for s in seats}) == 1
    if receipt:
        assert all(r["client"] == receipt["files"][client]["sha256"] for r in seats)
        first = receipt["first_launcher_sha256"]
        timed = receipt["files"]["bots/jkzone.py"]["sha256"]
        assert {r["launcher"] for r in seats} == {first, timed}
        assert all(r["launcher"] == (timed if r["roster_wait"] else first) for r in seats)
    rosters = defaultdict(set)
    for row in seats:
        if row["size"] == "4ffa":
            rosters[row["run"]].add(row["role"])
    assert len(rosters) >= 2 and all(v == {"jedi","mandalorian","alliance","vanguard"} for v in rosters.values())
    assert any(r["game"] == "jhs" and r["size"]=="2v2" and r["roster_wait"] for r in seats)
    periods = rows("cadence")
    assert {(r["run"],r["seat"]) for r in periods} == {(r["run"],r["seat"]) for r in seats}
    for sample in [periods, [r for r in periods if int(r["window"])>0]]:
        ticks = sum(int(r["frames"]) for r in sample)
        hz = ticks*1e9/sum(int(r["ns"]) for r in sample)
        print(ticks, "intervals at", round(hz,3), "Hz, peak ms",max(float(r["peak_ms"]) for r in sample),
              "over 33 ms", sum(int(r["over33"]) for r in sample))


if __name__ == "__main__":
    assert sys.argv[1:] in ([], ["--tables-only"])
    identity = None if sys.argv[1:] else check_build()
    check_routes()
    check_combat()
    check_practice(identity)
    print("v177 evidence verified. Experimental SBX policy rejected.")
