#!/usr/bin/env python3
"""Verify the v180 client, relink kit, engine patch and recorded rooms. No game is launched."""
from collections import defaultdict
from math import exp, sqrt
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[2]
ACTIVE = "native/jkzone-openjedaii-v180-build.json"
BASELINE = "native/jkzone-mots-fixes-v179-build.json"
KIT = "native/jkzone-relink-linux-x86_64.tar.gz"
ENGINE = "bin/bots-linux-x86_64/jk-bot-jkzone"
ROOMS = "qa/arena-v180/rooms.json"
COUNTED = "qa/arena-v180/counted.json"
OLD, NEW = "v179", "v180"
NO_MEDIA = {".gob", ".goo", ".jkl", ".3do", ".key", ".mat", ".wav", ".cog", ".iso", ".sft", ".bm", ".cmp", ".pup", ".snd"}


def require(ok, detail):
    if not ok:
        raise SystemExit(f"Verification failed for {detail}")


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def local_name(name):
    p = PurePosixPath(name)
    return (bool(name) and not p.is_absolute() and ".." not in p.parts and "\\" not in name
            and p.as_posix() == name and p.suffix.lower() not in NO_MEDIA)


def check_package(new, old):
    require(new["candidate"] == "v180-openjedaii" and not new["game_assets_included"], "candidate")
    require(new["baseline_receipt"] == BASELINE and new["baseline_client_sha256"] == old["client_sha256"], "baseline")
    require(new["controller_sources"] == old["controller_sources"], "the controller sources of v179")
    packaged = read("release-manifest.json")["files"]
    for name, item in new["files"].items():
        path = ROOT / name
        require(local_name(name) and path.is_file() and not path.is_symlink()
                and path.resolve().is_relative_to(ROOT), name)
        require(path.stat().st_size == item["bytes"] and digest(path) == item["sha256"], name)
        require(packaged[name]["sha256"] == item["sha256"], "manifest entry for " + name)
    require({ENGINE, KIT, new["patch"], new["build_script"], ROOMS} <= new["files"].keys(), "file list")
    require(new["client_sha256"] == new["files"][ENGINE]["sha256"], "client")
    script = (ROOT / new["build_script"]).read_text(encoding="utf8")
    require(all(f'"{new[key]}"' in script for key in ("base_commit", "patched_tree", "patch")), "build script inputs")
    for name in ("libdatachannel.so", "libGameNetworkingSockets.so"):
        name = "bin/bots-linux-x86_64/" + name
        require(new["files"][name] == old["files"][name], "unchanged " + name)
    with tarfile.open(ROOT / KIT) as bundle:
        items = bundle.getmembers()
        require(len(items) == len({t.name for t in items}) == new["kit_members"]
                and all(t.isfile() and local_name(t.name) for t in items), "relink members")
        controller = hashlib.sha256(bundle.extractfile(new["controller_object"]).read()).hexdigest()
        command = json.loads(bundle.extractfile("link.json").read())
        names = {t.name for t in items}
    require(controller == new["controller_object_sha256"], "controller object")
    require({w for w in command if w.endswith((".o", ".a", ".so"))} <= names, "objects named in the link step")
    print(f"Checked {len(new['files'])} files and {len(items)} kit members. The bot controller is v179's.")


def check_engine(engine, new):
    """The patch must fit the named OpenJedaii commit exactly."""
    git = ["git", "-C", str(engine)]
    head = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    require(head == new["base_commit"], "engine checkout")
    subprocess.run([*git, "apply", "--check", "--whitespace=nowarn", str(ROOT / new["patch"])], check=True, timeout=120)
    print("The patch applies cleanly to OpenJedaii " + head[:8] + ".")


def solve(a, b):
    """Gauss-Jordan elimination. b holds one column for each right-hand side."""
    n = len(a)
    m = [row[:] + extra[:] for row, extra in zip(a, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        m[i] = [v / m[i][i] for v in m[i]]
        for r in range(n):
            if r != i and m[r][i]:
                m[r] = [v - m[r][i] * w for v, w in zip(m[r], m[i])]
    return [row[n:] for row in m]


def effect(rooms, count):
    """The new client's relative change of a bot's share, with its standard error (as in arena-v179/strength.py)."""
    names = sorted({s["seat"] for r in rooms for s in r["seats"]})[1:]
    size = len(names) + 1
    data = [([[float(s["seat"] == n) for n in names] + [float(s["build"] == NEW)] for s in r["seats"]],
             [max(0, s[count]) for s in r["seats"]]) for r in rooms]
    beta = [0.0] * size
    for _ in range(50):
        score, info, spread = [0.0] * size, [[1e-3 * (i == j) for j in range(size)] for i in range(size)], []
        for x, y in data:
            weight = [exp(sum(b * v for b, v in zip(beta, row))) for row in x]
            share = [w / sum(weight) for w in weight]
            mean = [sum(p * row[i] for p, row in zip(share, x)) for i in range(size)]
            part = [sum((k - sum(y) * p) * row[i] for k, p, row in zip(y, share, x)) for i in range(size)]
            spread.append(part)
            for i in range(size):
                score[i] += part[i]
                for j in range(size):
                    info[i][j] += sum(y) * (sum(p * row[i] * row[j] for p, row in zip(share, x)) - mean[i] * mean[j])
        step = [row[0] for row in solve(info, [[v] for v in score])]
        beta = [b + s for b, s in zip(beta, step)]
        if max(map(abs, step)) < 1e-9:
            break
    inverse = solve(info, [[float(i == j) for j in range(size)] for i in range(size)])
    error = sqrt(sum(sum(a * b for a, b in zip(inverse[-1], part)) ** 2 for part in spread))
    return exp(beta[-1]) - 1, error


def check_rooms(new, old):
    data = read(ROOMS)
    require(data["clients"] == {OLD: old["client_sha256"], NEW: new["client_sha256"]}, "clients in the rooms")
    require(len({r["room"] for r in data["rooms"]}) == len(data["rooms"]), "room names")
    logs = [s["log_sha256"] for r in data["rooms"] for s in r["seats"]]
    require(len(logs) == len(set(logs)), "one log for each seat")
    groups = defaultdict(list)
    for r in data["rooms"]:
        builds = {s["build"] for s in r["seats"]}
        require(builds == ({OLD, NEW} if r["builds"] == "mixed" else {r["builds"]}), r["room"])
        groups[r["group"]].append(r)
    print(f"\n{len(data['rooms'])} rooms, {len(logs)} seats")
    for name, rooms in groups.items():
        mixed = [r for r in rooms if r["builds"] == "mixed"]
        print(f"\n{name}: {len(rooms)} rooms" + (", both clients in each" if mixed else ", one client in each"))
        for build in (OLD, NEW):
            seats = [s for r in rooms for s in r["seats"] if s["build"] == build]
            minutes = sum(s["seconds"] for s in seats) / 60
            kills, deaths = sum(s["kills"] for s in seats), sum(s["deaths"] for s in seats)
            line = f"  {build}: {len(seats):3d} seats, {kills:4d} kills, {deaths:4d} deaths, " \
                   f"{kills / minutes:.2f} and {deaths / minutes:.2f} a minute each"
            own = [r for r in rooms if r["builds"] == build and "captures" in r]
            print(line + (f", {sum(r['captures'] for r in own)} captures" if own else ""))
        if mixed:
            kills, deaths = effect(mixed, "kills"), effect(mixed, "deaths")
            print(f"  With the seat accounted for, {NEW} gets {kills[0]:+.0%} (±{kills[1]:.0%}) of the kills "
                  f"and {deaths[0]:+.0%} (±{deaths[1]:.0%}) of the deaths.")
    print()
    for build in (OLD, NEW):
        seats = [s for r in data["rooms"] for s in r["seats"] if s["build"] == build]
        frames, late = sum(s["frames"] for s in seats), sum(s["frames_over_33ms"] for s in seats)
        print(f"{build}: {frames / sum(s['frame_seconds'] for s in seats):.2f} frames a second, "
              f"{late / frames:.3%} of frames over 33 ms")


def check_counted(new, old):
    """Rooms of the counting builds, which also log each shot and each hit. Both clients play in every room."""
    data = read(COUNTED)
    require({k: c["packaged"] for k, c in data["clients"].items()}
            == {OLD: old["client_sha256"], NEW: new["client_sha256"]}, "clients behind the counting builds")
    require(len({r["room"] for r in data["rooms"]}) == len(data["rooms"]), "names of the counted rooms")
    logs = [s["log_sha256"] for r in data["rooms"] for s in r["seats"]]
    require(len(logs) == len(set(logs)), "one log for each counted seat")
    groups = defaultdict(list)
    for r in data["rooms"]:
        require(sorted(s["build"] for s in r["seats"]) == [OLD] * 4 + [NEW] * 4, r["room"])
        groups[r["kind"], r["hit_rule"]].append(r)
        groups[r["kind"], "both hit rules"].append(r)
    print(f"\n{len(data['rooms'])} counted rooms, {len(logs)} seats")
    order = {"classic": 0, "hit what you see": 1, "both hit rules": 2}
    for kind, rule in sorted(groups, key=lambda k: (k[0] != "guns", k[0], order[k[1]])):
        rooms = groups[kind, rule]
        print(f"\n{kind}, {rule}: {len(rooms)} rooms")
        for build in (OLD, NEW):
            seats = [s for r in rooms for s in r["seats"] if s["build"] == build]
            minutes = sum(s["seconds"] for s in seats) / 60
            rate = {k: sum(s[k] for s in seats) / minutes for k in ("kills", "deaths", "shots", "hits", "damage")}
            line = f"  {build}: {rate['kills']:.2f} kills, {rate['deaths']:.2f} deaths, "
            line += f"{rate['shots']:.1f} shots, " if kind != "sabers" else ""
            line += f"{rate['hits']:.1f} hits and {rate['damage']:.0f} damage a minute each"
            if kind == "ctf":
                line += f", {sum(r['captures'][build] for r in rooms)} captures"
            print(line)
        kills, damage = effect(rooms, "kills"), effect(rooms, "damage")
        print(f"  With the seat accounted for, {NEW} gets {kills[0]:+.0%} (±{kills[1]:.0%}) of the kills "
              f"and {damage[0]:+.0%} (±{damage[1]:.0%}) of the damage.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, help="also check the patch against a clean OpenJedaii checkout")
    opts = parser.parse_args()
    new, old = read(ACTIVE), read(BASELINE)
    check_package(new, old)
    if opts.engine is not None:
        check_engine(opts.engine.resolve(), new)
    check_rooms(new, old)
    check_counted(new, old)
    print("\nv180 package consistent. No game launched.")


if __name__ == "__main__":
    main()
