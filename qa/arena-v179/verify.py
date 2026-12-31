#!/usr/bin/env python3
"""Verify the v179 client, relink kit, controller patch and recorded rooms. No game is launched."""
from collections import Counter
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ACTIVE = "native/jkzone-mots-fixes-v179-build.json"
BASELINE = "native/jkzone-mots-fixes-v178-build.json"
PATCH = "native/candidate/jkzone-v178-to-v179.patch"
KIT = "native/jkzone-relink-linux-x86_64.tar.gz"
ENGINE = "bin/bots-linux-x86_64/jk-bot-jkzone"
OBJECT = "CMakeFiles/sith_engine.dir/src/AI/jkBot.c.o"
ROOMS = "qa/arena-v179/rooms.json"
SUPERSEDED = "qa/superseded.json"
NO_MEDIA = {".gob", ".goo", ".jkl", ".3do", ".key", ".mat", ".wav", ".cog", ".iso", ".sft", ".bm", ".cmp", ".pup", ".snd"}


def require(ok, detail):
    if not ok:
        raise SystemExit(f"Verification failed for {detail}")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def local_name(name):
    p = PurePosixPath(name)
    return (bool(name) and not p.is_absolute() and ".." not in p.parts and "\\" not in name
            and p.as_posix() == name and p.suffix.lower() not in NO_MEDIA)


def check_package(new, old):
    require(new["candidate"] == "v179-jkzone-mots-fixes" and not new["game_assets_included"], "candidate")
    require(new["baseline_receipt"] == BASELINE, "baseline receipt")
    for key in ("repository", "base_commit", "kit_members", "launcher_sha256", "engine_release_identifier"):
        require(new[key] == old[key], "preserved " + key)
    require(new["baseline_client_sha256"] == old["client_sha256"]
            and new["baseline_controller_object_sha256"] == old["controller_object_sha256"], "baseline build")
    require(new["patches"] == old["patches"] + [PATCH], "patch order")
    packaged = json.loads((ROOT / "release-manifest.json").read_text(encoding="utf8"))["files"]
    later = json.loads((ROOT / SUPERSEDED).read_text(encoding="utf8"))["files"]
    for name, item in new["files"].items():
        path = ROOT / name
        require(local_name(name) and path.is_file() and not path.is_symlink()
                and path.resolve().is_relative_to(ROOT), name)
        require(packaged[name]["sha256"] == digest(path), "manifest entry for " + name)
        require(name in later or (path.stat().st_size == item["bytes"] and digest(path) == item["sha256"]), name)
    require(set(new["patches"]) | {ENGINE, KIT, new["qa"], ROOMS} <= new["files"].keys(), "file list")
    for name in old["patches"]:
        require(new["files"][name] == old["files"][name], "unchanged " + name)
    require(new["client_sha256"] == new["independent_relink_sha256"] == new["files"][ENGINE]["sha256"], "client")
    changed = {n for n, h in new["controller_sources"].items() if old["controller_sources"].get(n) != h}
    require(changed == set(new["changed_sources"]) and old["controller_sources"].keys() | {"jkBotFlight.inc"}
            == new["controller_sources"].keys(), "controller sources")
    if KIT in later:
        print(f"Checked {len(new['files'])} files. The client and its kit were replaced later.")
        return
    with tarfile.open(ROOT / KIT) as bundle:
        items = bundle.getmembers()
        require(len(items) == len({t.name for t in items}) == new["kit_members"]
                and all(t.isfile() and local_name(t.name) for t in items), "relink members")
        members = {t.name: hashlib.sha256(bundle.extractfile(t).read()).hexdigest() for t in items}
    require(members.pop(OBJECT) == new["controller_object_sha256"], "controller object")
    rest = json.dumps(members, sort_keys=True).encode()
    require(hashlib.sha256(rest).hexdigest() == new["unchanged_members_sha256"], "other kit members")
    # The v178 receipt hashes its kit without the two session objects. Rebuild that view.
    for name, expected in old["session"]["objects"].items():
        require(members.pop(name) == expected, name)
    members[OBJECT] = old["controller_object_sha256"]
    view = json.dumps(members, sort_keys=True).encode()
    require(hashlib.sha256(view).hexdigest() == old["session"]["unchanged_members_sha256"], "v178 kit members")
    print(f"Checked {len(new['files'])} files and {len(items)} kit members. One member differs from v178.")


def check_tree(source, new, old):
    """Apply the patch to a temporary copy of the v178 controller."""
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "src/AI"
        dest.mkdir(parents=True)
        for name, h in old["controller_sources"].items():
            require(local_name(name) and "/" not in name and digest(source / "src/AI" / name) == h, f"v178 {name}")
            shutil.copyfile(source / "src/AI" / name, dest / name)
        subprocess.run(["patch", "--batch", "--forward", "--fuzz=0", "-p1", "-i", str(ROOT / PATCH)],
                       cwd=tmp, check=True, timeout=30, stdout=subprocess.DEVNULL)
        require({f.name: digest(f) for f in dest.iterdir()} == new["controller_sources"], "controller replay")
    print(f"The patch turns the v178 controller into all {len(new['controller_sources'])} recorded sources.")


def rate(seats):
    minutes = sum(s["seconds"] for s in seats) / 60
    kills, deaths = sum(s["kills"] for s in seats), sum(s["deaths"] for s in seats)
    return minutes, kills, deaths


def check_rooms(new, old):
    data = json.loads((ROOT / ROOMS).read_text(encoding="utf8"))
    require(data["clients"] == {"v178": old["client_sha256"], "v179": new["client_sha256"]}, "clients in the rooms")
    require(len({r["room"] for r in data["rooms"]}) == len(data["rooms"]), "room names")
    logs = [s["log_sha256"] for r in data["rooms"] for s in r["seats"]]
    require(len(logs) == len(set(logs)), "one log for each seat")
    for r in data["rooms"]:
        builds = {s["build"] for s in r["seats"]}
        require(builds == ({"v178", "v179"} if r["builds"] == "mixed" else {r["builds"]}), r["room"])
        for s in r["seats"]:
            require(0 < s["seconds"] and s["samples_with_target"] <= s["samples"], r["room"])
            f = s.get("flights")
            require(not f or (s["build"] == "v179" and f["landed"] <= f["started"]), r["room"])
    print(f"\n{len(data['rooms'])} rooms, {len(logs)} seats\n")
    for title, group, mode, builds in (
            ("Purgatory, no Force, four of one build", "purgatory", "nf-guns", ("v178", "v179")),
            ("Purgatory, full Force, four of one build", "purgatory", "ff-guns", ("v178", "v179"))):
        print(title)
        for b in builds:
            rooms = [r for r in data["rooms"] if r["group"] == group and r["mode"] == mode and r["builds"] == b]
            if not rooms:
                continue
            seats = [s for r in rooms for s in r["seats"]]
            minutes, kills, deaths = rate(seats)
            seen = sum(s["samples_with_target"] for s in seats) / sum(s["samples"] for s in seats)
            flights = Counter()
            for s in seats:
                flights.update({k: s.get("flights", {}).get(k, 0) for k in ("started", "landed")})
            print(f"  {b}: {len(rooms)} rooms, {minutes / 4:5.1f} minutes, {kills:4d} kills, "
                  f"{4 * kills / minutes:.2f} a minute, opponent in sight {seen:4.0%}, "
                  f"flights {flights['landed']} landed of {flights['started']}")
    print("Plain Jedi Knight, four of one build")
    for b in ("v178", "v179"):
        rooms = [r for r in data["rooms"] if r["group"] == "plain, one build" and r["builds"] == b]
        minutes, kills, _ = rate([s for r in rooms for s in r["seats"]])
        if rooms:
            print(f"  {b}: {len(rooms)} rooms, {minutes / 4:5.1f} minutes, {kills:4d} kills, {4 * kills / minutes:.2f} a minute")
    print("CTF, two against two")
    for b in ("v178", "v179"):
        rooms = [r for r in data["rooms"] if r["group"] == "ctf" and r["builds"] == b]
        minutes, kills, _ = rate([s for r in rooms for s in r["seats"]])
        if rooms:
            print(f"  {b}: {len(rooms)} rooms, {minutes / 4:5.1f} minutes, {kills:4d} kills, "
                  f"{sum(r['captures'] for r in rooms)} captures")
    print("Old and new in the same rooms")
    for group in ("purgatory", "stock maps with the mod", "plain", "plain, earlier build"):
        rooms = [r for r in data["rooms"] if r["group"] == group and r["builds"] == "mixed"]
        for b in ("v178", "v179"):
            seats = [s for r in rooms for s in r["seats"] if s["build"] == b]
            if seats:
                minutes, kills, deaths = rate(seats)
                print(f"  {group:24s} {b}: {len(seats):3d} seats in {len(rooms):2d} rooms, {kills / minutes:.2f} kills "
                      f"and {deaths / minutes:.2f} deaths a minute each ({kills} and {deaths})")
    frames = [s for r in data["rooms"] for s in r["seats"] if s["build"] == "v179"]
    print(f"Pace of the v179 seats: {sum(s['frames'] for s in frames) / sum(s['frame_seconds'] for s in frames):.2f} "
          f"frames a second, {sum(s['frames_over_33ms'] for s in frames)} of {sum(s['frames'] for s in frames)} frames over 33 ms")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v178-tree", type=Path, help="apply the controller patch to a temporary copy of v178 src/AI")
    opts = parser.parse_args()
    new, old = (json.loads((ROOT / name).read_text(encoding="utf8")) for name in (ACTIVE, BASELINE))
    check_package(new, old)
    if opts.v178_tree is not None:
        check_tree(opts.v178_tree.resolve(), new, old)
    check_rooms(new, old)
    print("\nv179 package consistent. No game launched.")


if __name__ == "__main__":
    main()
