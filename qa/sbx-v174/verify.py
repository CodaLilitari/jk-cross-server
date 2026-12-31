"""Check the recorded comparisons without running the game."""
from collections import Counter
import csv
from itertools import product
from pathlib import Path

if not __debug__:
    raise RuntimeError("Enable Python assertions")

HERE = Path(__file__).resolve().parent


def read(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def group(label):
    if label.endswith("-15-host"):
        label = label[:-8]
        return [r for r in group(label) if r["host"] == "lily" and r["map"] == "m_boss15"]
    if label.startswith("staff-"):
        return [r for r in games if r["batch"].startswith("probe") and r["style"] == label]
    return [r for r in primary if r["opponent"].split("-")[-1] == label]


def compare(row):
    matches = group(row["match"])
    assert len(matches) == int(row["starts"])
    assert sum(int(r["game_events_equal"]) for r in matches) == int(row["game_events_equal"])
    totals = []
    for arm in ("ref", "new"):
        kills, deaths = [sum(int(r[f"{arm}_{key}"]) for r in matches) for key in ("kills", "deaths")]
        assert kills == int(row[f"{arm}_kills"]) and deaths == int(row[f"{arm}_deaths"])
        assert round(kills / deaths, 4) == float(row[f"{arm}_kd"])
        totals.append((kills, deaths))
    (a, b), (c, d) = totals
    assert c*b >= a*d and row["at_least_reference"] == "True"
    print(row["match"], len(matches), "pairs", totals)


games = read(HERE.parent / "sbx-v174.csv")
long = ["orig", "press"]
staff = ["jan-maul", "jan-sariss"]
others = [f"{who}-{style}" for who, style in product(("red", "mara"), ("maul", "sariss"))]
schedule = {
    "aa1": (long, 1, 120), "longA": (long, 4, 240), "longB": (long, 4, 240),
    "staffA": (staff, 2, 210), "staffB": (others, 1, 210),
    "probeA": (staff, 2, 210), "probeB": (others, 1, 210),
}
assert {r["batch"] for r in games} == set(schedule)
for batch, (opponents, reps, seconds) in schedule.items():
    actual = Counter((r["opponent"], int(r["repetition"]), r["map"], r["host"], int(r["seconds"]))
                     for r in games if r["batch"] == batch)
    assert actual == Counter(product(opponents, range(reps), ("m_boss15", "m_boss17"),
                                     ("lily", "jan"), [seconds]))
primary = [r for r in games if r["batch"].startswith(("long", "staff"))]
assert len(primary) == 96
for r in games:
    if r["batch"].startswith("probe"):
        continue
    assert r["game_events_equal"] == "1"
    for field in ("kills", "deaths", "opp_kills", "opp_deaths", "fires", "kicks", "saber_hp"):
        assert r["ref_" + field] == r["new_" + field]
rows = read(HERE / "scores.csv") + read(HERE / "probe-scores.csv")
assert [r["match"] for r in rows] == [
    "orig", "orig-15-host", "press", "press-15-host", "maul", "sariss", "staff-maul", "staff-sariss"
]
for row in rows:
    compare(row)
