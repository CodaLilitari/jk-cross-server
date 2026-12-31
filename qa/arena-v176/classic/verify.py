"""Check saved JK1MP measurements offline with Python's standard library."""
import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILDS = {
    "v175": "92ef1141c7901e2cdca573c73ee1dabfcaa57f3e99ffff3fb31537ee872e717e",
    "v176": "ca7e0bd96f9ed03bb2da2ccccb7e0b67564d68507bca32a1cb2798945c283b9d",
}
MODES = ("nf-guns", "ff-guns", "nf-sabers", "ff-sabers")
MAP_SHA = "5c0795709ff3f2da525d0ad9ce4a3e41b13445febc1b5f88f727c864b606349f"
COLUMNS = ("frames", "ns", "over33", "over50", "over100", "max_ms")


def require(ok, issue):
    if not ok:
        raise ValueError(issue)


def as_csv(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def winner(old, new):
    return "v176" if new > old else "v175" if old > new else "draw"


def aggregate(rows):
    sums = {"count": len(rows)}
    for label in ("v175", "draw", "v176"):
        sums[label + "_wins" if label != "draw" else "draws"] = sum(
            row["winner"] == label for row in rows
        )
    for key in ("score", "kills", "deaths", "kills_minus_score", "stalls", "arrivals"):
        for build in BUILDS:
            sums[f"{build}_{key}"] = sum(row[f"{build}_{key}"] for row in rows)
    return sums


def derive(data):
    require(data["sha256"] == BUILDS, "Unexpected client digests")
    require(data["map"] == "m_boss17.jkl" and data["map_sha256"] == MAP_SHA, "Map mismatch")
    require(data["hit_rules"] == "classic" and data["episode"] == "JK1MP", "Wrong ruleset")
    require(data["seconds"] == 35 and data["warmup"] == 2, "Wrong timing")
    require(data["cadence_columns"] == list(COLUMNS), "Unknown interval format")
    seats = data["seats"]
    require(len(seats) == 48, "Expected 48 seats")
    matches, pairs = [], []
    for pair, (mode, size) in enumerate(((m, n) for m in MODES for n in (1, 2)), 1):
        legs = []
        for leg in range(2):
            game = pair * 2 - 1 + leg
            group = sorted((s for s in seats if s["game"] == game), key=lambda s: s["slot"])
            require(len(group) == size * 2, f"Seat count in game {game}")
            flags = set()
            for i, seat in enumerate(group):
                require(seat["slot"] == i and seat["mode"] == mode, f"Wrong slot or mode in {game}")
                expected = "v176" if (i + leg + pair) % 2 else "v175"
                require(seat["build"] == expected, f"Mirror failed in game {game}")
                require(seat["rank"] == (8 if mode.startswith("ff") else 0), "Wrong rank")
                require(seat["side"] == ("dark" if i in (0, 3) else "light"), "Wrong side")
                require(seat["team"] == (1 + i % 2 if size == 2 else 0), "Wrong team")
                require(0 < seat["max_gap_ms"] < 1000, f"Clock gap in game {game}")
                require(abs(seat["window_ms"] - 35000) < 1000, "Clock did not bracket the window")
                require(seat["cadence"], f"Missing client cadence in game {game}")
                for frames, ns, slow, slower, slowest, longest in seat["cadence"]:
                    require(frames > 0 and ns > 0 and longest > 0, "Invalid frame counter")
                    require(0 <= slowest <= slower <= slow <= frames, "Frame threshold mismatch")
                samples = seat["score_samples"]
                for edge in ("begin", "end"):
                    before, after = samples[edge]
                    require(-500 <= before[0] <= 0 <= after[0], "Missing score bracket")
                delta = samples["end"][0][1] - samples["begin"][0][1]
                require(delta == seat["score"], "Score delta mismatch")
                changes = seat["counter_changes"]
                for counter in ("kills", "deaths"):
                    counted = sum(c[counter] for c in changes if 0 < c["ms"] <= 35000)
                    require(counted == seat[counter], "Counter delta mismatch")
                nearby = any(min(abs(c["ms"]), abs(c["ms"] - 35000)) < 250 for c in changes)
                require(nearby == ("score_near_boundary" in seat["flags"]), "Boundary warning mismatch")
                flags.update(seat["flags"])
            row = dict(game=game, pair=pair, mode=mode, size=f"{size}v{size}",
                       host=group[0]["build"], seconds=35)
            for key in ("score", "kills", "deaths", "stalls", "arrivals"):
                for build in BUILDS:
                    selected = [s for s in group if s["build"] == build]
                    row[f"{build}_{key}"] = sum(s[key] for s in selected)
            for build, other in (("v175", "v176"), ("v176", "v175")):
                penalty = row[build + "_kills"] - row[build + "_score"]
                row[build + "_kills_minus_score"] = penalty
                if penalty < 0 or row[build + "_deaths"] != row[other + "_kills"] + penalty:
                    flags.add("score_accounting")
            if size == 2:
                for t, name in ((1, "red"), (2, "gold")):
                    points = sum(s["score"] for s in group if s["team"] == t)
                    if any(s[name] != points for s in group):
                        flags.add("team_score_disagreement")
            row["winner"] = winner(row["v175_score"], row["v176_score"])
            row["flags"] = ",".join(sorted(flags))
            legs.append(row)
            matches.append(row)
        combined = aggregate(legs)
        pairs.append(dict(pair=pair, mode=mode, size=f"{size}v{size}", **combined,
                          winner=winner(combined["v175_score"], combined["v176_score"]),
                          flagged_legs=sum(bool(r["flags"]) for r in legs)))
    cadence = []
    for build in BUILDS:
        group = [s for s in seats if s["build"] == build]
        samples = [interval for s in group for interval in s["cadence"]]
        frames, ns, slow, slower, slowest = (sum(c[i] for c in samples) for i in range(5))
        cadence.append(dict(build=build, seats=len(group), intervals=len(samples), frames=frames,
                            elapsed_ns=ns, fps=round(frames * 1e9 / ns, 3), over33=slow,
                            over50=slower, over100=slowest, max_frame_ms=max(c[-1] for c in samples),
                            max_heartbeat_ms=max(s["max_gap_ms"] for s in group)))
    eligible = {p["pair"] for p in pairs if not p["flagged_legs"]}
    summary = {
        "all_legs": aggregate(matches),
        "unflagged_paired_legs": aggregate([m for m in matches if m["pair"] in eligible]),
        "all_pairs": aggregate(pairs),
        "unflagged_pairs": aggregate([p for p in pairs if p["pair"] in eligible]),
        "by_size": {size: aggregate([m for m in matches if m["size"] == size])
                    for size in ("1v1", "2v2")},
        "flags": {str(m["game"]): m["flags"] for m in matches if m["flags"]},
        "cadence": cadence,
    }
    return {"matches.csv": as_csv(matches), "pairs.csv": as_csv(pairs),
            "cadence.csv": as_csv(cadence), "summary.json": json.dumps(summary, indent=2) + "\n"}


def main():
    evidence = json.loads((ROOT / "seats.json").read_text(encoding="utf-8"))
    results = derive(evidence)
    files = {"README.md", "seats.json", "verify.py", *results}
    manifest = (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    hashes = {line.split()[1]: line.split()[0] for line in manifest}
    require(set(hashes) == files, "Manifest incomplete")
    for name in files:
        content = (ROOT / name).read_text(encoding="utf-8")
        require(hashlib.sha256(content.encode()).hexdigest() == hashes[name], f"Digest mismatch in {name}")
        if name in results:
            require(content == results[name], f"Recount differs for {name}")
    summary = json.loads(results["summary.json"])
    print("Verified 16 games, 8 mirrored pairs, 48 seats and both builds' frame totals.")
    print("Flagged games", summary["flags"])


if __name__ == "__main__":
    main()
