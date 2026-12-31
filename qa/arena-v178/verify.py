#!/usr/bin/env python3
"""Verify the archived v178 gameplay evidence, spectator sessions, field controller and optional source replay."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ENGINE = "bin/bots-linux-x86_64/jk-bot-jkzone"
LAUNCHER = "bots/jkzone.py"
ACTIVE = "native/jkzone-mots-fixes-v178-build.json"
CURRENT = "native/jkzone-mots-fixes-v179-build.json"
SUPERSEDED = "qa/superseded.json"
KIT = "native/jkzone-relink-linux-x86_64.tar.gz"
OBJECT = "CMakeFiles/sith_engine.dir/src/AI/jkBot.c.o"
EVIDENCE = "qa/arena-v178/native-proof"
GAMEPLAY = "native/jkzone-mots-fixes-v178-gameplay.json"
GAMEPLAY_SHA = "cbc21ef542fc5f3006d175a64b0ec84ba04235e9aa393ab99448b30981cf5a7f"
FEED_DELTA = "native/candidate/jkzone-v178-spectator.patch"
FEED_OBJECT = "CMakeFiles/sith_engine.dir/src/Platform/Networking/JKZone/jkzone_feed.cpp.o"
SPECTATOR = "native/jkzone-mots-fixes-v178-spectator.json"
SPECTATOR_SHA = "ab6bfbc6eebad5eb3a48f3f918fbc3e246d061acadd02c9b9643a1c961c6e8a9"
FIELD_DELTA = "native/candidate/jkzone-v178-field.patch"
FIELD_SHA = "62d9fd98d98cec7b49e4ee55aa664c8688f004c1ce55ca1e6700a4eac02e8fdf"
FIELD_OBJECT_SHA = "f4540e0be86961e8f8b9bb7edaaf40036366f2ce5edb0b3a8d83a99553f40a32"
FIELD_SOURCES_SHA = "4944aa4613aa14dbd265d4d98854714d70538b134054cc2833c5d833e65f25a5"
FIELD = "native/jkzone-mots-fixes-v178-field.json"
FIELD_RECEIPT_SHA = "0b5bedf4ba74f30f6c663fc65207ccf7596751ac07851082ade2d674e993e992"
SESSION_DELTA = "native/candidate/jkzone-v178-session.patch"
SESSION_PATCH_SHA = "a99530755449e51a8d48b128f8e426a89cbcc9e144e4cb061f48b5ac886426c0"
SESSION_SHA = "11e48ff68c82a9329a7603dea4a944e0c5ddd50422609e7bfba8e43e38adc5a5"
EXPECTED = "690efe6b46f2a0bdd1ecd51ddaa9b9b6c41e5b03b5ce76f672decefe1db1787b"
NO_MEDIA = {".gob", ".goo", ".jkl", ".3do", ".key", ".mat", ".wav", ".cog", ".iso", ".sft", ".bm", ".cmp", ".pup", ".snd"}

def require(ok, detail):
    if not ok:
        raise SystemExit(f"Verification failed for {detail}")

def local_name(name):
    p = PurePosixPath(name)
    return bool(name) and not p.is_absolute() and ".." not in p.parts and ":" not in name and "\\" not in name and p.as_posix()==name and p.suffix.lower() not in NO_MEDIA

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def manifest(receipt):
    files = json.loads((ROOT / "release-manifest.json").read_text(encoding="utf8"))["files"]
    entries = {}
    for name in [ACTIVE, *receipt["files"]]:
        require(local_name(name) and name in files, name)
        f = ROOT / name
        require(f.is_file() and f.resolve().is_relative_to(ROOT) and not f.is_symlink(), name)
        entries[name] = digest(f)
        require(entries[name] == files[name]["sha256"], name)
    return entries


def check_tree(source, old, gameplay, current):
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)/"src/AI"
        dest.mkdir(parents=True)
        for name, h in old["controller_sources"].items():
            require(local_name(name) and "/" not in name, name)
            f = source/"src/AI"/name
            require(f.is_file() and digest(f)==h, f"v177 {name}")
            shutil.copyfile(f,dest/name)
        for label, receipt in (("gameplay", gameplay), ("field", current)):
            subprocess.run(["patch", "--batch", "--forward", "--fuzz=0", "-p1", "-i",
                            str(ROOT / receipt["patches"][-1])], cwd=tmp, check=True, timeout=30)
            require({f.name: digest(f) for f in dest.iterdir()} == receipt["controller_sources"],
                    f"{label} controller replay")
            print(f"Verified {label} controller against {len(receipt['controller_sources'])} source hashes.")


def check_feed_tree(source, feed, session):
    """Replay the spectator and session patches on copies of their original inputs."""
    with tempfile.TemporaryDirectory() as tmp:
        for name, before in feed["before"].items():
            require(local_name(name) and digest(source / name) == before, f"pre-feed {name}")
            dest = Path(tmp) / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, dest)
        subprocess.run(["patch", "--batch", "--forward", "--fuzz=0", "-p1", "-i",
                        str(ROOT / FEED_DELTA)], cwd=tmp, check=True, timeout=30)
        require({path.relative_to(tmp).as_posix(): digest(path)
                 for path in Path(tmp).rglob("*") if path.is_file()} == feed["after"], "feed patch outputs")
        print("Spectator replay matched all four source hashes.")
        for name, before in session["before"].items():
            require(local_name(name), name)
            dest = Path(tmp) / name
            if name not in feed["after"]:
                require(digest(source / name) == before, f"pre-session {name}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / name, dest)
            require(digest(dest) == before, f"session input {name}")
        subprocess.run(["patch", "--batch", "--forward", "--fuzz=0", "-p1", "-i",
                        str(ROOT / SESSION_DELTA)], cwd=tmp, check=True, timeout=30)
        require({path.relative_to(tmp).as_posix(): digest(path)
                 for path in Path(tmp).rglob("*") if path.is_file()} == feed["after"] | session["after"],
                "session patch outputs")
        print("Session replay matched both network sources.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v177-tree", type=Path, help="apply both controller patches to temporary copies of v177 src/AI")
    parser.add_argument("--feed-tree", type=Path, help="replay spectator and session changes against the pre-update v178 source tree")
    opts = parser.parse_args()
    read = lambda name: json.loads((ROOT/name).read_text(encoding="utf8"))
    new = read(ACTIVE)
    hashes = manifest(new)
    # v179 replaced the client, one kit object and the guides. Check those files
    # against its receipt and everything else against the original evidence.
    current = read(CURRENT)
    require(current["baseline_receipt"] == ACTIVE and current["baseline_client_sha256"] == new["client_sha256"]
            and current["baseline_controller_object_sha256"] == new["controller_object_sha256"], "v179 baseline")
    replaced = {ENGINE, KIT, new["qa"], "qa/arena-v177/verify.py", "NOTICE.md", "bots/README.md", "native/README.md"}
    # manifest() has already compared these later edits with the release manifest.
    later = read(SUPERSEDED)["files"]
    previous = read(new["baseline_receipt"])
    require(previous["repository"]==new["repository"] and previous["base_commit"]==new["base_commit"],"origin")
    require(hashes[GAMEPLAY] == GAMEPLAY_SHA, "original v178 receipt")
    gameplay = read(GAMEPLAY)
    require(gameplay["patches"] == previous["patches"] + ["native/candidate/jkzone-v177-to-v178.patch"], "AI patch order")
    require(hashes[SPECTATOR] == SPECTATOR_SHA, "spectator receipt")
    spectator = read(SPECTATOR)
    require(spectator["patches"] == gameplay["patches"] + [FEED_DELTA], "feed patch order")
    require(hashes[FIELD] == FIELD_RECEIPT_SHA, "field receipt")
    built = read(FIELD)
    require(new["patches"] == built["patches"] + [SESSION_DELTA] and
            hashes[SESSION_DELTA] == SESSION_PATCH_SHA, "session patch order and content")
    session = new["session"]
    require(hashlib.sha256(json.dumps(session, sort_keys=True).encode()).hexdigest() == SESSION_SHA,
            "session source and object hashes")
    require(session["previous_receipt"] == FIELD and session["patch"] == SESSION_DELTA, "session inputs")
    for key in built:
        if key not in {"patches", "source_origin", "build", "files", "client_sha256", "independent_relink_sha256"}:
            require(new[key] == built[key], "session preserved " + key)
    require(built["patches"] == spectator["patches"] + [FIELD_DELTA] and hashes[FIELD_DELTA] == FIELD_SHA,
            "field patch order and content")
    for key in ("base_commit", "repository", "controller_object_sha256", "controller_sources",
                "practice_launcher_sha256", "changed_sources", "kit_members"):
        require(spectator[key] == gameplay[key], "spectator preserved " + key)
    for key in ("base_commit", "repository", "practice_launcher_sha256", "launcher_sha256",
                "kit_members", "spectator", "engine_release_identifier"):
        require(new[key] == spectator[key], "field preserved " + key)
    for name in spectator["patches"]:
        require(hashes[name] == spectator["files"][name]["sha256"], name)
    field = new["field"]
    require(field["previous_receipt"] == SPECTATOR and field["patch"] == FIELD_DELTA and
            field["previous_object_sha256"] == spectator["controller_object_sha256"], "field inputs")
    sources = json.dumps(new["controller_sources"], sort_keys=True).encode()
    require(hashlib.sha256(sources).hexdigest() == FIELD_SOURCES_SHA, "field source hashes")
    changed = {name for name, h in new["controller_sources"].items()
               if gameplay["controller_sources"].get(name) != h}
    require(changed == set(field["changed_sources"]) == {"jkBot.c", "jkBotCombat.inc", "jkBotForce.inc",
            "jkBotManowar.inc", "jkBotMots.inc", "jkBotNavigation.inc", "jkBotPurgatory.inc"}, "field sources")
    feed = new["spectator"]
    require(feed["object"] == FEED_OBJECT and feed["before"].keys() == feed["after"].keys()
            and len(feed["before"]) == 4, "feed input set")
    require(new["candidate"] == "v178-jkzone-mots-fixes" and not new["game_assets_included"], "candidate")
    require(new["qa"] in hashes and new["baseline_receipt"] in hashes, "QA and baseline")
    require(new["controller_sources"].keys() == previous["controller_sources"].keys() | {"jkBotPurgatory.inc"}, "source inventory")
    require(new["client_sha256"] == new["independent_relink_sha256"] == EXPECTED, "client hash")
    for name, data in new["files"].items():
        if name in later:
            continue
        data = current["files"][name] if name in replaced else data
        require(hashes[name]==data["sha256"] and (ROOT/name).stat().st_size==data["bytes"],name)
    for name in previous["patches"]+[ENGINE.rsplit("/",1)[0]+"/"+x for x in ["libdatachannel.so","libGameNetworkingSockets.so"]]:
        require(hashes[name]==previous["files"][name]["sha256"], name)
    require(new["baseline_client_sha256"]==previous["files"][ENGINE]["sha256"],"v177 client")
    require(LAUNCHER in later or hashes[LAUNCHER]==new["launcher_sha256"],"launcher")
    since_v177 = {name for name, h in new["controller_sources"].items()
                  if previous["controller_sources"].get(name) != h}
    require(since_v177 == set(new["changed_sources"]), "source set")
    kit = "The kit was replaced later."
    if KIT not in later:
        with tarfile.open(ROOT/KIT) as bundle:
            items = bundle.getmembers()
            require(len(items)==len(set(t.name for t in items))==new["kit_members"],"relink members")
            require(all(t.isfile() and local_name(t.name) for t in items),"relink contents")
            members = {t.name: hashlib.sha256(bundle.extractfile(t).read()).hexdigest() for t in items}
            # Put the archived v178 controller object back in place of its successor.
            require(members[OBJECT] == current["controller_object_sha256"], "v179 controller object")
            members[OBJECT] = new["controller_object_sha256"]
            for name, expected in session["objects"].items():
                require(members.pop(name) == expected, name)
            unchanged = json.dumps(members, sort_keys=True).encode()
            require(hashlib.sha256(unchanged).hexdigest() == session["unchanged_members_sha256"],
                    "unchanged session kit members")
            # Restore both pre-session object hashes to verify the archived field build.
            members.update(session["previous_objects"])
            require(members.pop(OBJECT) == new["controller_object_sha256"] == FIELD_OBJECT_SHA, "field controller object")
            remaining = json.dumps(members, sort_keys=True).encode()
            require(hashlib.sha256(remaining).hexdigest() == field["unchanged_members_sha256"], "non-controller members")
            # Reconstruct the original feed check with the archived gameplay object hash.
            require(members.pop(FEED_OBJECT) == feed["object_sha256"], "feed object")
            members[OBJECT] = gameplay["controller_object_sha256"]
            original = json.dumps(members, sort_keys=True).encode()
            require(hashlib.sha256(original).hexdigest() == feed["unchanged_members_sha256"], "pre-field members")
        kit = f"{len(items)} kit members."

    # These matches ran before the spectator upgrade. Keep their original hashes.
    native = read(EVIDENCE+"/runs.json")
    harness = native["harness_sha256"]
    require(harness["final/relink.tar.gz"] == gameplay["files"][KIT]["sha256"] and harness["final/delta.patch"] == hashes[gameplay["patches"][-1]],"QA build inputs")
    for f in gameplay["changed_sources"]:
        require(harness["final/src/AI/"+f]==gameplay["controller_sources"][f], f)
    for case in native["runs"]:
        bound = case["bound_files"]
        require(bound["jk-bot-jkzone"] == gameplay["client_sha256"] and bound["jkzone.py"]==new["practice_launcher_sha256"],case["id"])
    print(f"Checked {len(hashes)} files. {kit}",flush=True)
    for group in ("jet","native-proof"):
        subprocess.run([sys.executable,"-B",str(ROOT/"qa/arena-v178"/group/"verify.py")],check=True,timeout=30)
    if opts.v177_tree is not None:
        check_tree(opts.v177_tree.resolve(), previous, gameplay, built)
    if opts.feed_tree is not None:
        check_feed_tree(opts.feed_tree.resolve(), feed, session)
    print("v178 evidence consistent. A later client supersedes this one. No game launched.")

if __name__=="__main__":
    main()
