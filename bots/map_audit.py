#!/usr/bin/env python3
"""Audit owned stock JK multiplayer maps against the compiled bot pickup catalog.

No game content is copied to the report. This checks map structure, authored item
bindings, CTF references and classification coverage, not successful traversal or
connected gameplay. The engine builds collision-checked routes at runtime.
"""
from __future__ import annotations
import argparse
from collections import Counter
from ctypes import c_float
import hashlib
import json
import math
from pathlib import Path
import re
from manager.content import archive_index, child_casefold

STOCK_MAPS = {
    "jk1mp": {"m2.jkl", "m4.jkl", "m5.jkl", "m10.jkl", "m_boss15.jkl", "m_boss17.jkl"},
    "jk1ctf": {"c1.jkl", "c2.jkl", "c3.jkl"},
}
STOCK_MOTS_MAPS = {
    "jkm_mp": {
        "k1.jkl", "k2.jkl", "k3.jkl", "k4.jkl", "k5.jkl",
        "mdm02_freezer.jkl", "mdm03_canopy.jkl", "mdm04_palace.jkl",
        "mdm05_reactor.jkl", "mdm07_vaporator.jkl", "mdm08_cargo.jkl",
        "mdm10_gantry.jkl", "mdm12_spaceport.jkl", "mdm14_throne.jkl",
        "mdm15_homestead.jkl", "mdm17_bespin.jkl",
    },
    "jkm_kfy": {"k1.jkl", "k2.jkl", "k3.jkl", "k4.jkl", "k5.jkl"},
    "jkm_saber": {"msb1_home.jkl", "msb2_gantry.jkl", "msb3_throne.jkl", "msb4_k1.jkl"},
}


def pickup_catalog(source: str) -> dict[str, str]:
    rows = re.findall(r'\{"([^"\n]+)","([^"\n]+)",\{(?:BOT_ITEM_|JKBM_PK_)([A-Z_]+),', source)
    if not rows:
        raise ValueError("No Bot_ClassifyPickup table found in engine source or published bot patch")
    result: dict[str, str] = {}
    for template, model, kind in rows:
        result[template.casefold()] = kind.casefold()
        result[model.casefold()] = kind.casefold()
    return result


_PROPERTY = re.compile(r"(\w+)=(\([^()=]*\)|[^\s=()]+)(?:\s+|$)")
_POSE_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_SECTOR_INTEGER = re.compile(r"[+-]?[0-9]+")


def _property_fields(fields: str) -> dict[str, str]:
    """Read contiguous assignments; a parenthesized value may contain spaces."""
    props = {}
    cursor = 0
    while cursor < len(fields):
        match = _PROPERTY.match(fields, cursor)
        if match is None:
            token = fields[cursor:].split(None, 1)[0]
            if re.fullmatch(r"\w+=", token):
                raise ValueError(f"Property {token[:-1]} has an empty value")
            raise ValueError(f"Malformed property assignment at {token!r}")
        props[match[1].casefold()] = match[2].casefold()
        cursor = match.end()
    return props


def _pose_component(token: str) -> float:
    if not _POSE_DECIMAL.fullmatch(token):
        raise ValueError(f"Invalid pose decimal {token!r}")
    value = float(token)
    # The engine stores its parsed double in a float. Keep the source precision in the atlas.
    if not math.isfinite(c_float(value).value):
        raise ValueError(f"Pose component {token!r} exceeds finite binary32 range")
    return value


def parse_jkl(text: str) -> dict:
    """Parse only metadata needed by the audit, preserving inherited templates."""
    section = ""
    templates: dict[str, dict[str, str]] = {}
    things: dict[int, dict] = {}
    cogs: list[dict] = []
    counts: dict[str, int] = {}
    errors: list[str] = []
    authored_order = 0
    for line_number, original in enumerate(text.splitlines(), 1):
        line = original.split("#", 1)[0].strip()
        if not line:
            continue
        match = re.fullmatch(r"(?i)section:\s*(\w+)", line)
        if match:
            section = match[1].lower()
            continue
        match = re.fullmatch(r"(?i)world\s+(vertices|surfaces|sectors|things)\s+(\d+)", line)
        if match:
            counts[match[1].lower()] = int(match[2])
        if section == "templates":
            row = line.split(maxsplit=2)
            if len(row) < 2 or row[0].lower() in {"world", "end"}:
                continue
            name, base = (v.casefold() for v in row[:2])
            if name in templates:
                errors.append(f"Line {line_number}: Duplicate template {name}")
                continue
            if base != "none" and base not in templates:
                errors.append(f"Template {name} has unknown earlier base {base}")
            props = templates.get(base, {}).copy()
            try:
                if len(row) == 3:
                    props.update(_property_fields(row[2]))
            except ValueError as exc:
                errors.append(f"Line {line_number}, template {name}: {exc}")
                continue
            templates[name] = props
        elif section == "things":
            row = line.split(maxsplit=10)
            if line.casefold() == "end" or re.fullmatch(r"(?i)world\s+things\s+\d+", line):
                continue
            order = authored_order
            authored_order += 1
            if not re.fullmatch(r"\d+:", row[0]):
                errors.append(f"Malformed thing index on line {line_number}")
                continue
            if len(row) < 10:
                errors.append(f"Incomplete thing row on line {line_number}")
                continue
            try:
                index = int(row[0][:-1]); name = row[1].casefold()
                if name not in templates:
                    raise ValueError(f"Thing {index} has unknown template {name}")
                if index in things:
                    raise ValueError(f"Duplicate thing {index}")
                props = templates[name].copy()
                if len(row) == 11:
                    tail = row[10]
                    # MotS (JKM_LIGHTING) places an integer archlight index (-1 or >=0)
                    # immediately after sector and before key=value assignments.
                    first, *rest = tail.split(maxsplit=1)
                    if re.fullmatch(r"-1|[0-9]+", first):
                        props["archlight"] = first
                        tail = rest[0] if rest else ""
                    if tail:
                        props.update(_property_fields(tail))
                position = tuple(_pose_component(x) for x in row[3:6])
                orientation = tuple(_pose_component(x) for x in row[6:9])
                if not _SECTOR_INTEGER.fullmatch(row[9]):
                    raise ValueError(f"Thing {index} has invalid sector integer {row[9]!r}")
                things[index] = {"template": name, "position": position, "orientation": orientation,
                                 "authored_order": order, "sector": int(row[9]), "properties": props}
            except ValueError as exc:
                errors.append(f"Line {line_number}: {exc}")
        elif section == "cogs":
            row = line.split()
            if len(row) >= 2 and re.fullmatch(r"\d+:", row[0]):
                cogs.append({"script": row[1].casefold(), "args": row[2:]})
    for index, thing in things.items():
        if not 0 <= thing["sector"] < counts.get("sectors", 0):
            errors.append(f"Thing {index} references invalid sector")
        if index >= counts.get("things", 0):
            errors.append(f"Thing {index} exceeds reserved capacity")
    return {"counts": counts, "things": things, "cogs": cogs, "errors": errors}


def audit_map(name: str, data: bytes, catalog: dict[str, str], *, ctf: bool = False, ktfy: bool = False) -> dict:
    parsed = parse_jkl(data.decode("latin-1"))
    categories: Counter[str] = Counter()
    unknown: Counter[str] = Counter()
    starts = paths = 0
    for thing in parsed["things"].values():
        props = thing["properties"]
        if props.get("type") == "player":
            starts += 1
        if props.get("move") == "path" and int(props.get("numframes", "0")) > 1:
            paths += 1
        if props.get("type") != "item":
            continue
        category = catalog.get(thing["template"], catalog.get(props.get("model3d", "")))
        if category:
            categories[category] += 1
        else:
            unknown[thing["template"]] += 1
    errors = list(parsed["errors"])
    bindings = None
    if ctf:
        instances = [c for c in parsed["cogs"] if c["script"] == "ctf_main.cog"]
        if len(instances) != 1:
            errors.append("CTF requires exactly one stock CTF_MAIN instance")
        else:
            try:
                args = instances[0]["args"]
                indices = [int(x) for x in args[:7]]
                if len(indices) != 7:
                    raise ValueError("CTF_MAIN has incomplete initial binding list")
                red, gold, red_base, gold_base, lobby, red_mark, gold_mark = indices
                if red == gold or red_mark == gold_mark:
                    raise ValueError("CTF team objects/sectors must be distinct")
                for index in (red, gold, red_base, gold_base):
                    if index not in parsed["things"]:
                        raise ValueError("CTF_MAIN references an absent flag or base thing")
                for index in (lobby, red_mark, gold_mark):
                    if not 0 <= index < parsed["counts"].get("sectors", 0):
                        raise ValueError("CTF_MAIN references an invalid lobby/team sector")
                if parsed["things"][red]["template"] != "ctf_redflag" or parsed["things"][gold]["template"] != "ctf_goldflag":
                    raise ValueError("CTF_MAIN flag references are not stock flag templates")
                bindings = {"validated": True, "flags": 2, "bases": 2, "selection_sectors": 2,
                            "team_selection": "walk_into_mark_sector", "capture": "touch_own_flag_at_home_while_carrying_enemy_flag"}
            except ValueError as exc:
                errors.append(str(exc))
    ktfy_bindings = None
    if ktfy:
        instances = [c for c in parsed["cogs"] if c["script"] == "kfy_main.cog"]
        if len(instances) != 1:
            errors.append("KTFY requires exactly one stock KFY_MAIN instance")
        else:
            try:
                indices = [int(x) for x in instances[0]["args"][:2]]
                if len(indices) != 2 or indices[0] == indices[1]:
                    raise ValueError("KFY_MAIN requires distinct ysalamiri and branch things")
                ysalamiri, branch = indices
                if ysalamiri not in parsed["things"] or branch not in parsed["things"]:
                    raise ValueError("KFY_MAIN references an absent ysalamiri or branch thing")
                if parsed["things"][ysalamiri]["template"] != "ctf_redflag":
                    raise ValueError("KFY_MAIN ysalamiri reference is not ctf_redflag")
                ktfy_bindings = {"validated": True, "ysalamiri_thing": ysalamiri, "branch_thing": branch}
            except ValueError as exc:
                errors.append(str(exc))
    out = {"map": name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
           "world": parsed["counts"], "authored_things": len(parsed["things"]),
           "player_starts": starts, "path_movers": paths,
           "item_count": sum(categories.values()) + sum(unknown.values()),
           "classified_items": sum(categories.values()), "item_categories": dict(sorted(categories.items())),
           "unclassified_templates": dict(sorted(unknown.items())), "ctf_bindings": bindings,
           "errors": errors, "status": "structure_and_pickup_catalog_pass" if not errors and not unknown else "needs_review"}
    if ktfy:
        out["ktfy_bindings"] = ktfy_bindings
    return out


def find_episode_archive(episode_dir: Path, episode: str, *, game: str = "jk") -> Path | None:
    """Resolve an episode .gob (JK), .goo (MotS), or either (auto) inside episode_dir."""
    if episode.casefold().endswith((".gob", ".goo")):
        return child_casefold(episode_dir, episode)
    if game in ("jk", "jk1"):
        return child_casefold(episode_dir, episode + ".gob")
    if game == "mots":
        return child_casefold(episode_dir, episode + ".goo")
    gob = child_casefold(episode_dir, episode + ".gob")
    goo = child_casefold(episode_dir, episode + ".goo")
    if gob is not None and goo is not None:
        raise ValueError(f"Ambiguous .gob and .goo archives for {episode} in {episode_dir}")
    return gob or goo


def audit_archive(archive: Path, catalog: dict[str, str], *, expected: set[str] | None = None,
                  ctf: bool = False, ktfy: bool = False, episode: str | None = None) -> dict:
    """Audit all (or expected) JKL maps inside a single .gob or .goo archive."""
    entries = archive_index(archive)
    maps = {Path(e["name"]).name.casefold(): e for e in entries if e["name"].lower().endswith(".jkl")}
    wanted = {m.casefold() for m in expected} if expected is not None else set(maps)
    missing = wanted - maps.keys()
    rows = []
    with archive.open("rb") as handle:
        for name in sorted(wanted & maps.keys()):
            entry = maps[name]
            if entry["size"] > 32 * 1024 * 1024:
                raise ValueError("Stock map audit size limit exceeded")
            handle.seek(entry["offset"])
            rows.append(audit_map(name, handle.read(entry["size"]), catalog, ctf=ctf, ktfy=ktfy))
    return {"episode": episode or archive.stem.casefold(),
            "archive": archive.name,
            "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
            "missing_maps": sorted(missing), "maps": rows,
            "status": "pass" if rows and not missing and all(r["status"] == "structure_and_pickup_catalog_pass" for r in rows) else "needs_review"}


def _default_catalog_source(game: str) -> tuple[str, bytes]:
    root = Path(__file__).resolve().parents[1]
    paths = [root / "native/bot-client.patch"]
    if game == "mots":
        cand = root / "native/candidate/candidate-v156.patch"
        if cand.is_file():
            paths.append(cand)
    raw = b"\n".join(p.read_bytes() for p in paths)
    return raw.decode("latin-1"), raw


def audit(data: Path, source: Path | None = None, *, game: str = "jk") -> dict:
    if source is not None:
        raw_bytes = source.read_bytes()
        catalog = pickup_catalog(raw_bytes.decode("latin-1"))
    else:
        text, raw_bytes = _default_catalog_source(game)
        catalog = pickup_catalog(text)
    episode_dir = child_casefold(data, "episode")
    if episode_dir is None:
        raise ValueError("Game data needs an episode directory")
    stock = STOCK_MOTS_MAPS if game == "mots" else STOCK_MAPS
    scope = "original MotS stock multiplayer maps" if game == "mots" else "original JKDF2 stock multiplayer maps"
    report = {"schema": 1, "scope": scope,
              "evidence": "read_only_archive_structure_and_pickup_classification",
              "not_established": ["collision-route reachability", "complete traversal", "CTF captures", "live multiplayer compatibility"],
              "classifier_sha256": hashlib.sha256(raw_bytes).hexdigest(), "episodes": []}
    for episode, expected in stock.items():
        archive = find_episode_archive(episode_dir, episode, game=game)
        if archive is None:
            report["episodes"].append({"episode": episode, "status": "missing_owned_archive", "maps": []})
            continue
        row = audit_archive(archive, catalog, expected=expected,
                            ctf=episode == "jk1ctf", ktfy=episode == "jkm_kfy", episode=episode)
        row.pop("archive", None)
        report["episodes"].append(row)
    report["status"] = "pass" if all(e["status"] == "pass" for e in report["episodes"]) else "incomplete"
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-data", type=Path)
    parser.add_argument("--game", choices=("jk", "mots"), default="jk")
    parser.add_argument("--archive", type=Path, action="append", default=None,
                        help="Audit one or more explicit .gob/.goo episode archives.")
    parser.add_argument("--source", type=Path, default=None,
                        help="jkBotNavigation.inc / jkBotMots.h or published patch containing the pickup catalog")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.archive:
        if args.source is not None:
            raw_bytes = args.source.read_bytes()
            catalog = pickup_catalog(raw_bytes.decode("latin-1"))
        else:
            text, raw_bytes = _default_catalog_source("mots" if any(a.suffix.casefold() == ".goo" for a in args.archive) else args.game)
            catalog = pickup_catalog(text)
        episodes = [audit_archive(a, catalog, ktfy=a.stem.casefold() == "jkm_kfy", ctf=a.stem.casefold() == "jk1ctf")
                    for a in args.archive]
        report = {"schema": 1, "scope": "explicit episode archives",
                  "evidence": "read_only_archive_structure_and_pickup_classification",
                  "classifier_sha256": hashlib.sha256(raw_bytes).hexdigest(),
                  "episodes": episodes,
                  "status": "pass" if episodes and all(e["status"] == "pass" for e in episodes) else "incomplete"}
    else:
        if args.game_data is None:
            parser.error("Supply --game-data or --archive.")
        report = audit(args.game_data, args.source, game=args.game)
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text)
    else:
        print(text, end="")
    return 0 if report["status"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
