"""Check the v177 merged vs v176 stock MotS saber table with Python 3.9+.

Run python3 verify_mots.py beside mots-v177-v176.csv. Pass --logs DIR
to also verify private original NNN/{lily,jan}.gz files, if available.
The default verifies the recorded table, schedule and arithmetic only.
No downloads, native game, private logs or third-party packages required.

Two native players per game, private JKZone lobby. Pairs exchange the
controllers on the same seats and map. Hosts rotate between Bot_Lilitari
(lily) and Bot_JanOrs (jan). Settings are classic hit rules, stock MotS
ranked sabers with rank 0 (nf) or 8 (ff). Both use the same practice
overlay for 60 control ticks and 150 physics steps per simulated second
with one-frame packet delivery after initial joins. No spawn seeds or
initial movement were synchronized. These counts describe the merged v177
AI on this set of maps. They cannot isolate each individual change.

Scores count credited kills minus deaths without opposing credit. LAB
counter values are deltas over the measured interval. Field ns measures
elapsed wall time in nanoseconds and ms measures simulated milliseconds.
SHA-256 fields cover instrumented test binaries, compressed client logs,
the map and each AI tree. A tree digest hashes the concatenation of lines
"file SHA-256  basename" (two spaces and LF) for files directly under
src/AI sorted by basename. The table digest uses LF line endings.
The script cannot authenticate independent provenance or recreate play.
"""
import argparse
import csv
import gzip
import hashlib
import io
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
CSV_SHA256 = "38e5743711c95f612d33592b83a5e45d7423525c6d7c545d1c84b0e1b9a172c0"
MAPS = (
    ("nf-sabers", "msb1_home"), ("ff-sabers", "mdm10_gantry"),
    ("nf-sabers", "msb2_gantry"), ("ff-sabers", "mdm14_throne"),
    ("nf-sabers", "msb3_throne"), ("ff-sabers", "msb4_k1"),
)
BOTS = {"lily": "Bot_Lilitari", "jan": "Bot_JanOrs"}
BUILDS = ("v177", "v176")
COUNTERS = ("kills", "deaths", "fires", "frames", "controls", "steps",
            "ms", "ns", "tx", "rx", "max_age", "pos_rx", "gap", "final_bytes")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def line(text, tag):
    rows = re.findall(r"\b" + tag + r" ([^\r\n]+)", text)
    require(len(rows) == 1, f"Expected one {tag} row")
    return dict(re.findall(r"(\w+)=([^\s]+)", rows[0]))


def read_seat(path, seat, game):
    raw = path.read_bytes()
    text = gzip.decompress(raw).decode("latin1")
    require("LAB_ERROR" not in text and text.count("LAB_START\n") == 1, "Bad start")
    before, active = text.split("LAB_START\n")
    ctx = line(text, "BOT_RED_CONTEXT")
    load = line(text, "BOT_MOTS_LOADOUT")
    join = line(text, "BOT_JOINED")
    rank = "8" if game["mode"] == "ff-sabers" else "0"
    require(join["slot"] == ("0" if seat == game["host"] else "1"), "Host slot")
    require(ctx["name"] == BOTS[seat] and load["personality"] == "1", "Seat or class")
    require(ctx["map"].lower() == game["map"] + ".jkl", "Wrong map")
    require(ctx["flags"] == "3080" and ctx["sabers"] == "1", "Not ranked sabers")
    require(ctx["rank"] == load["rank"] == rank and ctx["force"] == str(int(rank != "0")), "Rank")
    end = line(active, "LAB_END")
    net = line(active, "LAB_NET")
    counters = {**end, **net}
    scores = lambda s: re.findall(r"BOT_RED_NAV [^\n]*?own_score=(-?\d+)", s)
    start = scores(before)
    stop = scores(active.split("LAB_END ")[0])
    require(stop, "No score samples")
    row = {k: counters[k] for k in COUNTERS}
    row["score"] = str(int(stop[-1]) - (int(start[-1]) if start else 0))
    row["log_sha256"] = sha(raw)
    return ctx["map_sha"], row


def schedule(i):
    cycle, idx = divmod(i-1, 12)
    match, leg = divmod(idx, 2)
    mode, mp = MAPS[match]
    host = ("lily", "jan")[cycle]
    new = ("lily", "jan")[(leg + match + cycle) % 2]
    return dict(game=str(i), pair=str((i+1)//2), host=host, v177_seat=new,
                v176_seat="jan" if new == "lily" else "lily", mode=mode,
                episode="JKM_SABER" if mp.startswith("msb") else "JKM_MP",
                map=mp, seconds="240")


def check(rows, logs):
    require(len(rows) == 24, "Need all 24 games")
    by_map = {}
    identities = {}
    for i, row in enumerate(rows, 1):
        expected = schedule(i)
        require(all(row[k] == v for k, v in expected.items()), f"Game {i} out of schedule")
        require(by_map.setdefault(row["map"], row["map_sha256"]) == row["map_sha256"], "Map mismatch")
        for key, value in row.items():
            if key.endswith("_sha256"):
                require(re.fullmatch("[0-9a-f]{64}", value), f"Invalid digest {i} {key}")
        for version, peer in (BUILDS, BUILDS[::-1]):
            for suffix in ("_test_engine_sha256", "_ai_tree_sha256"):
                k = version + suffix
                require(identities.setdefault(k, row[k]) == row[k], f"Changed input at {i}")
            def value(key, build=version):
                return int(row[build + "_" + key])
            require(value("controls") == value("frames") == 14400, f"Controls at {i}")
            require(value("steps") == 36000 and value("ms") == 240000 and value("ns") > 0, f"Clock at {i}")
            require(value("pos_rx") > 0 and value("gap") <= 14 and value("max_age") == 1, f"Transport at {i}")
            residual = value("tx") - value("rx", peer)
            require(residual >= 0 and (residual == 0) == (value("final_bytes") == 0), f"Packet count at {i}")
            penalty = value("deaths") - value("kills", peer)
            require(penalty >= 0 and value("score") == value("kills") - penalty, f"Score at {i}")
            if logs:
                seat = row[version+"_seat"]
                path = logs / f"{i:03d}" / (seat + ".gz")
                mp_hash, values = read_seat(path, seat, row)
                require(mp_hash == row["map_sha256"], f"Map digest at {i}")
                for key, data in values.items():
                    require(row[version+"_"+key] == data, f"{path.name} game {i} {key} disagrees")


def results(label, rows):
    def totals(key):
        return "/".join(str(sum(int(g[b+"_"+key]) for g in rows)) for b in BUILDS)
    margins = [int(g["v177_score"]) - int(g["v176_score"]) for g in rows]
    wdl = [sum((m > 0)-(m < 0) == k for m in margins) for k in (1,0,-1)]
    print(f"{label:18} n={len(rows):2}  kills {totals('kills')}  deaths {totals('deaths')}"
          f"  score {totals('score')}  W/D/L {wdl[0]}/{wdl[1]}/{wdl[2]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, default=HERE/"mots-v177-v176.csv")
    parser.add_argument("--logs", type=Path)
    args = parser.parse_args()
    data = args.csv.read_bytes().replace(b"\r\n", b"\n")
    require(sha(data) == CSV_SHA256, "CSV differs from the reference table")
    rows = list(csv.DictReader(io.StringIO(data.decode("utf8"))))
    check(rows, args.logs)
    print("Verified private raw logs and table" if args.logs else "Verified table only")
    print("All counts are v177/v176. W/D/L uses v177 net score.")
    results("All", rows)
    pair_scores = [sum(int(r["v177_score"]) - int(r["v176_score"]) for r in rows[i:i+2])
                   for i in range(0, len(rows), 2)]
    print("Paired net margins", pair_scores)
    for mode in ("nf-sabers", "ff-sabers"):
        results(mode, [g for g in rows if g["mode"] == mode])
    for host in (True, False):
        results("v177 host" if host else "v177 join", [g for g in rows if (g["host"] == g["v177_seat"]) == host])
    for _, mp in MAPS:
        results(mp, [g for g in rows if g["map"] == mp])


if __name__ == "__main__":
    main()
