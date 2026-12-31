#!/usr/bin/env python3
"""Estimate how much stronger one build is in rooms that mixed both. Reads rooms.json only.

Each kill in a room went to one of its bots, and so did each death. The model gives every
bot a share that depends on its seat and its build. Errors allow for kills in one room
depending on each other."""
from collections import defaultdict
from math import exp, sqrt
from pathlib import Path
import json

ROOMS = Path(__file__).with_name("rooms.json")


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
    """Return the relative change that v179 brings to a bot's share, and its standard error."""
    names = sorted({s["seat"] for r in rooms for s in r["seats"]})[1:]
    size = len(names) + 1
    data = [([[float(s["seat"] == n) for n in names] + [float(s["build"] == "v179")] for s in r["seats"]],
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


def main():
    groups = defaultdict(list)
    for room in json.loads(ROOMS.read_text(encoding="utf8"))["rooms"]:
        if room["builds"] == "mixed" and len({s["build"] for s in room["seats"]}) == 2:
            groups[room["group"]].append(room)
    groups["plain, both sets"] = groups["plain"] + groups["plain, earlier build"]
    for name, rooms in groups.items():
        kills, deaths = effect(rooms, "kills"), effect(rooms, "deaths")
        print(f"{name:24s} {len(rooms):2d} rooms: v179 gets {kills[0]:+4.0%} (±{kills[1]:.0%}) of the kills "
              f"and {deaths[0]:+4.0%} (±{deaths[1]:.0%}) of the deaths")


if __name__ == "__main__":
    main()
