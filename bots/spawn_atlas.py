"""Export authored JKDF2/MotS multiplayer player-start metadata from owned .gob/.goo archives."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from bots.map_audit import STOCK_MAPS, STOCK_MOTS_MAPS, find_episode_archive, parse_jkl
from manager.content import archive_index, child_casefold


def build_map_atlas(name: str, data: bytes) -> dict:
    parsed = parse_jkl(data.decode("latin-1"))
    errors = list(parsed["errors"])
    starts = []
    for index, thing in parsed["things"].items():
        if thing["properties"].get("type") == "player":
            starts.append({"source_kind": "authored_player_thing", "engine_eligibility": "not_checked",
                           "thing_index": index, **thing})
    if not starts:
        errors.append("No authored player starts found")
    return {"map": name, "sha256": hashlib.sha256(data).hexdigest(), "world": parsed["counts"],
            "authored_things": len(parsed["things"]), "player_starts": len(starts),
            "starts": starts, "errors": errors, "status": "incomplete" if errors else "pass"}


def build_archive_atlas(archive: Path, expected: set[str] | None = None, *, episode: str | None = None) -> dict:
    """Index player starts across expected (or all) JKL maps in a .gob or .goo archive."""
    errors = []
    maps = []
    result = {"episode": episode or archive.stem.casefold(), "maps": maps, "errors": errors}
    try:
        wanted = {m.casefold() for m in expected} if expected is not None else None
        entries = {}
        for entry in archive_index(archive):
            if not entry["name"].lower().endswith(".jkl"):
                continue
            name = Path(entry["name"]).name.casefold()
            if wanted is None or name in wanted:
                if name in entries:
                    raise ValueError(f"Ambiguous map basename {name} in {archive.name}")
                entries[name] = entry
        missing = sorted((wanted - entries.keys()) if wanted is not None else ())
        result["missing_maps"] = missing
        if missing:
            errors.append("Missing maps: " + ", ".join(missing))
        if wanted is None and not entries:
            errors.append(f"No JKL maps in {archive.name}")
        with archive.open("rb") as handle:
            result["archive_sha256"] = hashlib.file_digest(handle, "sha256").hexdigest()
            for name, entry in sorted(entries.items()):
                if entry["size"] > 32 * 1024 * 1024:
                    raise ValueError(f"{name} exceeds the stock map audit size limit")
                handle.seek(entry["offset"])
                data = handle.read(entry["size"])
                if len(data) != entry["size"]:
                    raise ValueError(f"Incomplete archive entry {name}")
                row = build_map_atlas(name, data)
                maps.append(row)
                if row["errors"]:
                    errors.append(f"{name} failed map validation")
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
    result["status"] = "incomplete" if errors else "pass"
    return result


def _read_episode(episode_dir: Path, episode: str, expected: set[str] | None, *, game: str = "jk") -> dict:
    ext = ".goo" if game == "mots" else ".gob"
    try:
        archive = find_episode_archive(episode_dir, episode, game=game)
    except (OSError, ValueError) as exc:
        return {"episode": episode, "maps": [], "errors": [str(exc)], "status": "incomplete"}
    if archive is None:
        return {"episode": episode, "maps": [], "errors": [f"Missing archive {episode}{ext}"], "status": "incomplete"}
    return build_archive_atlas(archive, expected, episode=episode)


def build_atlas(data: Path, *, game: str = "jk", episodes: dict[str, set[str] | None] | None = None) -> dict:
    rows = []
    errors = []
    try:
        directory = child_casefold(data, "episode")
        if directory is None or not directory.is_dir():
            raise ValueError("Game data needs an Episode directory")
        if episodes is not None:
            plan = episodes
        elif game == "mots":
            plan = STOCK_MOTS_MAPS
        elif game == "auto":
            plan = {p.name: None for p in sorted(directory.iterdir(), key=lambda x: x.name.casefold())
                    if p.is_file() and p.suffix.casefold() in (".gob", ".goo")}
            if not plan:
                raise ValueError("No .gob or .goo archives found in Episode directory")
        else:
            plan = STOCK_MAPS
        for episode, expected in plan.items():
            row = _read_episode(directory, episode, expected, game=game)
            rows.append(row)
            if row["errors"]:
                errors.append(f"{episode} failed archive or map validation")
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
    return {"schema": 1, "episodes": rows, "errors": errors, "status": "incomplete" if errors else "pass"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-data", type=Path)
    parser.add_argument("--game", choices=("jk", "mots", "auto"), default="jk")
    parser.add_argument("--archive", type=Path, action="append", default=None,
                        help="Index one or more explicit .gob/.goo episode archives.")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.output.exists():
        if args.archive:
            for archive in args.archive:
                if archive.exists() and args.output.samefile(archive):
                    parser.error(f"Output identifies an input game archive: {archive}")
        if args.game_data and args.game_data.is_dir():
            archive_names = ({name + ".gob" for name in STOCK_MAPS}
                             | {name + ".goo" for name in STOCK_MOTS_MAPS})
            for directory in args.game_data.iterdir():
                if directory.name.casefold() != "episode" or not directory.is_dir():
                    continue
                for archive in directory.iterdir():
                    if (archive.suffix.casefold() in (".gob", ".goo") or archive.name.casefold() in archive_names) \
                            and archive.exists() and args.output.samefile(archive):
                        parser.error(f"Output identifies an input game archive: {archive}")
    if args.archive:
        episodes = [build_archive_atlas(a) for a in args.archive]
        errors = [f"{r['episode']} failed archive or map validation" for r in episodes if r["errors"]]
        report = {"schema": 1, "episodes": episodes, "errors": errors,
                  "status": "incomplete" if errors or not episodes else "pass"}
    else:
        if args.game_data is None:
            parser.error("Supply --game-data or --archive.")
        report = build_atlas(args.game_data, game=args.game)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return 0 if report["status"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
