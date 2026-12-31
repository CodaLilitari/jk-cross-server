"""Recount profile and effect observations. No installed game or third-party imports required."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json
import re

ROOT = Path(__file__).resolve().parent

# Class, starting weapon and inventory from the mounted .per files.
# Numeric keys below are the validated MotS native activation bindings.
FIELDS = "id weapon shields energy power darts seekers pellets bacta jet scanner dart teleporter hook".split()
BASE = {
    "Jedi":        [1, 131, 150, 200,   0,  0, 0,  0, 0, -1, -1, -1, -1, 65],
    "Mandalorian": [2, 122, 150,  50,   0, 30, 0, 15, 4, 62, 64, 68, -1, 65],
    "Alliance":    [3, 123, 100, 300,   0,  0, 6,  0, 4, -1, -1, -1, -1, 65],
    "VanGuard":    [4, 132, 200, 300, 100,  5, 0,  0, 5, -1, -1, 68, 71, 65],
}
RULES = {
    "Mano3sd.goo": "235eeeee2cb81a46ac2f4d910ce80b39eefdc9c61b88eb7d15afd710ed825a66",
    "Mano3sk.goo": "f98589f73ba0328aaa7b8cb5d5ebf8d51738fd593da0a2dc81f0ef22917cb50b",
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def summarize(games):
    classes = set()
    report = []
    for game in games:
        check(game["rules"] == RULES, "Unexpected mod")
        check(game["episode"] == "JKM_MP" and game["mode"] == "personalities", "Unexpected ruleset")
        check(re.fullmatch("[0-9a-f]{64}", game["sha256"]), "Bad binary digest")
        check(game["sha256"] == games[0]["sha256"], "Mixed binaries")
        check(game["episode_sha"] == games[0]["episode_sha"], "Mixed level archives")
        check(len(game["seats"]) == 2 and game["seconds"] > 0, "Incomplete pair")
        for i, seat in enumerate(game["seats"]):
            role = seat["label"]
            cls = seat["initial_class"]
            check([int(cls[k]) for k in FIELDS] == BASE[role], "Loadout mismatch for " + role)
            check(cls["role"] == role and seat["slot"] == i, "Wrong seat")
            check(seat["abilities"]["rank"] == 7 and seat["abilities"]["personality"] == BASE[role][0], "Wrong class")
            check(seat["map_sha256"] == game["seats"][0]["map_sha256"], "Map mismatch")
            check(seat["moving_samples"] > 0 and seat["live_samples"] > 0 and seat["models"], "No active play")
            stars = seat["opening_stars"]
            check(len(stars) == 19, "Wrong Force bins")
            if role == "Alliance":
                check([stars[b - 21] for b in (21, 23, 26)] == [2, 4, 2], "Alliance Force")
            if role == "Mandalorian":
                check(stars[38 - 21] == 3 and seat["models"] == ["bobafett.3do"], "Mandalorian")
            if role == "VanGuard":
                check(not any(stars) and seat["models"] == ["vanguard.3do"], "VanGuard")
            effects = Counter()
            for event in seat["effects"]:
                key = event["event"]
                if key in ("mark", "locked", "recall", "recall-check"):
                    check(role == "VanGuard", "Unexpected teleport")
                if key in ("scan", "ignite", "engaged", "off"):
                    check(role == "Mandalorian", "Unexpected Mandalorian equipment")
                if key == "dart-input":
                    check(role in ("VanGuard", "Mandalorian"), "Unexpected dart")
                    if int(event["ammo"]) == int(event["after"]) + 1:
                        effects["dart-one-charge"] += 1
                if key == "recall-check" and float(event["distance"]) < 0.28:
                    effects["return-near-marker"] += 1
                if key == "cannon":
                    check(float(event["before"]) == float(event["after"]) + 4, "Cannon cost")
                effects[key] += 1
            active = sorted({21 + i for mask in seat["active_masks"] for i in range(19) if int(mask,16) & (1 << i)})
            fps = round(seat["active_frames"] * 1e9 / seat["frame_ns"], 3)
            report.append(dict(map=game["map"], role=role, slot=i, body=seat["models"],
                               force_bins_active=active, trigger_weapons=seat["weapon_inputs"],
                               observations=dict(effects), fps=fps, over33=seat["frames_over_33ms"]))
            classes.add(role)
    check(classes == set(BASE), "Incomplete roster")
    return report


if __name__ == "__main__":
    games = json.loads((ROOT / "practice.json").read_text())
    summary = summarize(games)
    check(summary == json.loads((ROOT / "summary.json").read_text()), "Recount mismatch")
    for line in (ROOT / "SHA256SUMS").read_text().splitlines():
        hexhash, name = line.split()
        check(name in ("README.md", "practice.json", "summary.json", "verify.py"), "Unexpected file")
        check(sha256((ROOT / name).read_text(encoding="utf-8").encode()).hexdigest() == hexhash, name)
    print(f"Checked all four personalities in {len(games)} native pairs, {len(summary)} seat reports.")
