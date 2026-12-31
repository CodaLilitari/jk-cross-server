#!/usr/bin/env python3
"""Native -headless OpenJKDF2-MotS-Fixes JKZone bot launcher.

Supports hosting (`host`: 1 host bot + 0..N joiner bots) and joining (`join`:
1..N joiner bots into an existing room) directly over JKZone's WebSocket lobby +
libdatachannel WebRTC transport with ZERO Chromium, ZERO Xvfb, and ZERO X11/GPU.

Supports all JK1 modes (ff-guns, nf-guns, ff-sabers, nf-sabers, ctf, nf-ctf),
all MotS modes (-motsCompat: personalities, ranked-jedi, sabers, ktfy, ctf),
Free Demo Room (--demo, both pure demo-data and retail auto-fetch), SBX and
custom -path mods (--mod-gobs/--mod-dir/--mod-pack/--model-gob), cross-episode
playlists (--playlist/--cycle-maps), Hit What You See / Classic hit rules,
direct local SQLite LiveNavigationMemory, and live /proc RSS/CPU sampling.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import sqlite3
import struct
import subprocess
import sys
import time
from dataclasses import dataclass, field, replace
from typing import Any, BinaryIO, Sequence
from urllib.parse import urlsplit

from .navigation_memory import (
    LiveNavigationMemory,
    memory_root,
    navigation_rules,
    parse_observation,
)
from .run import (
    STOP_GRACE,
    ensure_separate,
    load_profiles,
    stop_group,
    utc_now,
    write_json,
)
from .settings import (
    DEFAULT_FORCE_STYLE,
    MOTS_FLAG_RANKED_JEDI,
    MOTS_FLAG_SABERS,
    default_elite,
    write_behavior,
)
from web_bots.join_room import ZONE_RELAY, archive_default_map
from web_bots.mods import (
    ModMount,
    _scan_gob_metadata_from_paths,
    clean_mod_name,
    encode_tail,
    fingerprint_sources,
    parse_gob_table,
    parse_mod_gobs,
    resolve_mod_mount,
)
from web_bots.serve import (
    HIT_RULES,
    JK_CD_MARKER,
    ROOM_PLAYERS,
    SABER_COLORS,
    assign_seat_teams,
    optional_game_file,
    parse_personalities,
    parse_saber_colors,
    parse_sbx_styles,
    parse_seat_teams,
    persona_tsv,
    personality_map,
    seat_character,
    seat_mots_character,
    seat_personalities,
    seat_saber_color,
    seat_sbx_style,
    seat_team_map,
    validate_tactics_model,
)

ROOT = Path(__file__).resolve().parents[1]


def _default_engine_path() -> Path:
    for env_key in ("OPENJKDF2_ENGINE", "ADJOIN_JKZONE_ENGINE"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return Path(val)
    for candidate in (
        ROOT / "bin/bots-linux-x86_64/jk-bot-jkzone",
        ROOT / "bin/bots-linux-x86_64/openjkdf2",
        ROOT.parent / "openjkdf2-mots-fixes-bots-build/openjkdf2",
    ):
        if candidate.is_file():
            return candidate
    return ROOT / "bin/bots-linux-x86_64/jk-bot-jkzone"


DEFAULT_ENGINE = _default_engine_path()
MAX_BOTS = 16
MOD_REL_PATH = "jkmods/set"

# sithMultiModeFlags (OpenJKDF2-MotS-Fixes src/types_enums.h)
MULTIMODEFLAG_TEAMS = 0x1
MULTIMODEFLAG_NO_FF = 0x2
MULTIMODEFLAG_TIMELIMIT = 0x8
MULTIMODEFLAG_SCORELIMIT = 0x10
MULTIMODEFLAG_SINGLE_LEVEL = 0x80
MULTIMODEFLAG_SKIN_TEAMS = 0x100
MULTIMODEFLAG_RANKED_JEDI = MOTS_FLAG_RANKED_JEDI  # 0x1000
MULTIMODEFLAG_SABER_ONLY = MOTS_FLAG_SABERS        # 0x2000

JK1_MODES = ("ff-guns", "nf-guns", "ff-sabers", "nf-sabers", "ctf", "nf-ctf")
MOTS_ONLY_MODES = ("personalities", "ranked-jedi", "sabers", "ktfy")
MOTS_MODES = ("personalities", "ranked-jedi", "sabers", "ktfy", "ctf",
              "ff-guns", "nf-guns", "ff-sabers", "nf-sabers")
ALL_MODES = ("ff-guns", "nf-guns", "ff-sabers", "nf-sabers", "ctf", "nf-ctf",
             "personalities", "ranked-jedi", "sabers", "ktfy")
CTF_MODES = ("ctf", "nf-ctf")

DEFAULT_MAPS = {
    "jk1mp": "m10.jkl",
    "jk1mpdem": "m4.jkl",
    "jk1ctf": "c1.jkl",
    "jkm_mp": "mdm02_freezer.jkl",
    "jkm_kfy": "k1.jkl",
    "jkm_saber": "MSB1_Home.jkl",
}

HOSTED_RE = re.compile(rb"^BOT_JKZONE_HOST\s+room=(\d+)\s+episode=(\S+)\s+map=(\S+)\s+hit_rules=(\S+)")
JOINED_RE = re.compile(rb"^BOT_JOINED\s+slot=(\d+)\s+net=(\d+)(?:\s|$)")
BEHAVIOR_RE = re.compile(rb"^BOT_BEHAVIOR\s+name=(\S+)\s+sabers_only=([01])\s+fists_peace=[01]\s+force_enabled=([01])\r?$")
EPISODE_RE = re.compile(r"^[A-Za-z0-9_-]{1,31}$")
MAP_RE = re.compile(r"^[A-Za-z0-9_-]{1,26}\.jkl$", re.I)
ROOM_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]{1,31}$")
SBX_STYLE_RE = re.compile(r"^[A-Za-z0-9_-]{1,31}$")


@dataclass(frozen=True)
class ModeSettings:
    game: str          # "jk1" | "mots"
    mode: str
    max_rank: int
    multi_flags: int
    sabers_only: bool
    force_enabled: bool
    teams: bool
    personalities: bool


def validate_relay_url(url: str) -> str:
    parsed = urlsplit(str(url or "").strip())
    if parsed.scheme not in ("ws", "wss") or not parsed.hostname:
        raise ValueError(f"Invalid JKZone relay URL: {url!r} (expected ws:// or wss:// URL).")
    if parsed.scheme == "ws" and parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("Plain ws:// relays are restricted to loopback (127.0.0.1 / localhost / ::1).")
    return str(url).strip()


def is_public_lobby(url: str) -> bool:
    """Any spelling of the public lobby's address: capitals, a port, a trailing slash or dot."""
    host = (urlsplit(url).hostname or "").rstrip(".")
    zone = urlsplit(ZONE_RELAY).hostname
    return host == zone or host.endswith("." + zone)


def parse_int_flags(value: str | int) -> int:
    if isinstance(value, int):
        flags = value
    else:
        text = str(value).strip()
        flags = int(text, 0)
    if flags < 0 or flags > 0xFFFFFFFF:
        raise ValueError("--multi-flags must be an unsigned 32-bit integer.")
    return flags


def parse_playlist(text: str | None) -> list[tuple[str, str, str]]:
    """Parse comma/semicolon-separated `episode:map[.jkl][:Title]` playlist entries."""
    if not text or not str(text).strip():
        return []
    entries: list[tuple[str, str, str]] = []
    for raw in re.split(r"[,;]+", str(text).strip()):
        item = raw.strip()
        if not item:
            continue
        parts = [part.strip() for part in item.split(":", 2)]
        if len(parts) < 2 or not parts[0] or not parts[1]:
            raise ValueError(f"Playlist entry {item!r} must have format episode:map[.jkl][:Title].")
        ep, level = parts[0], parts[1]
        title = parts[2] if len(parts) == 3 else ""
        if ep.lower().endswith((".gob", ".goo")):
            ep = ep[:-4]
        if not EPISODE_RE.fullmatch(ep):
            raise ValueError(f"Invalid playlist episode name: {ep!r}.")
        if "." not in level:
            level = level + ".jkl"
        if not MAP_RE.fullmatch(level):
            raise ValueError(f"Invalid playlist map name: {level!r} (expected *.jkl).")
        level = level[:-4] + ".jkl"
        if title and (len(title) > 63 or any(not 32 <= ord(c) <= 126 for c in title)):
            raise ValueError(f"Invalid playlist display title: {title!r}.")
        entries.append((ep, level, title))
    if not entries:
        raise ValueError("Playlist must contain at least one episode:map.jkl entry.")
    return entries


def format_playlist(entries: Sequence[tuple[str, ...]]) -> str:
    formatted: list[str] = []
    for entry in entries:
        ep, level = entry[0], entry[1]
        title = entry[2] if len(entry) >= 3 else ""
        formatted.append(f"{ep}:{level}:{title}" if title else f"{ep}:{level}")
    return ",".join(formatted)


def parse_seats(text: str | None, *, host_seat: str | None = None, max_players: int | None = None) -> list[str]:
    seats = [s.strip() for s in (text or "").split(",") if s.strip()]
    if host_seat is None and not seats:
        raise ValueError("Specify at least one seat with --seats.")
    if len(set(seats)) != len(seats):
        raise ValueError("Each seat may appear only once.")
    unknown = [s for s in seats if s not in ROOM_PLAYERS]
    if unknown:
        raise ValueError("Unknown seats: " + ", ".join(unknown) + ". Choose from " + ", ".join(ROOM_PLAYERS) + ".")
    if host_seat is not None and host_seat in seats:
        raise ValueError("The host seat is started separately; leave it out of --seats.")
    total = len(seats) + (1 if host_seat is not None else 0)
    if total > MAX_BOTS:
        raise ValueError(f"At most {MAX_BOTS} bots per launcher.")
    if max_players is not None and total > max_players:
        raise ValueError("More bots than --max-players slots.")
    return seats


def infer_game(
    game: str | None,
    mode: str,
    *,
    demo: bool = False,
    episode: str | None = None,
    episode_gobs: Sequence[Path] = (),
    playlist: Sequence[tuple[str, str]] = (),
    personalities: Any = None,
) -> str:
    if demo:
        if game == "mots":
            raise ValueError("--demo is only supported for Jedi Knight (--game jk1).")
        return "jk1"
    if game in ("jk1", "mots"):
        return game
    if mode in MOTS_ONLY_MODES or personalities:
        return "mots"
    ep = episode or (playlist[0][0] if playlist else "") or (episode_gobs[0].stem if episode_gobs else "")
    if ep.casefold().startswith("jkm"):
        return "mots"
    if any(Path(p).suffix.casefold() == ".goo" for p in episode_gobs):
        return "mots"
    return "jk1"


def default_episode_and_map(game: str, mode: str, data: Path | None, *, demo: bool = False) -> tuple[str, str]:
    if demo:
        return "jk1mpdem", "m4.jkl"
    if game == "mots":
        if mode == "ktfy":
            return "JKM_KFY", DEFAULT_MAPS["jkm_kfy"]
        if mode in ("sabers", "ff-sabers", "nf-sabers"):
            if data is not None and optional_game_file(data, "episode/JKM_SABER.goo"):
                return "JKM_SABER", DEFAULT_MAPS["jkm_saber"]
            return "JKM_MP", DEFAULT_MAPS["jkm_mp"]
        return "JKM_MP", DEFAULT_MAPS["jkm_mp"]
    if mode in CTF_MODES:
        return "JK1CTF", DEFAULT_MAPS["jk1ctf"]
    return "JK1MP", DEFAULT_MAPS["jk1mp"]


def compute_mode_settings(
    game: str,
    mode: str,
    *,
    episode: str = "",
    score_limit: int = 0,
    time_limit: int = 0,
    cycle_maps: bool = False,
    playlist: Sequence[tuple[str, str]] = (),
    max_rank: int | None = None,
    multi_flags: int | None = None,
) -> ModeSettings:
    """Resolve exact rank, sithMultiModeFlags bitmask, behavior flags, and team/personality settings."""
    if game not in ("jk1", "mots"):
        raise ValueError(f"Unsupported game: {game!r}.")
    if game == "jk1":
        if mode not in JK1_MODES:
            raise ValueError(f"Mode {mode!r} is not valid for jk1 (choose from {', '.join(JK1_MODES)}).")
        teams = mode in CTF_MODES
        force_enabled = not mode.startswith("nf-")
        sabers_only = mode.endswith("-sabers")
        rank = 8 if force_enabled else 0
        flags = MULTIMODEFLAG_TEAMS if teams else 0
        personalities = False
    else:
        if mode not in MOTS_MODES:
            raise ValueError(f"Mode {mode!r} is not valid for mots (choose from {', '.join(MOTS_MODES)}).")
        ep_low = episode.casefold().removesuffix(".goo")
        teams = mode == "ctf"
        if mode == "personalities":
            personalities = True
            sabers_only = False
            force_enabled = True
            rank = 7
            flags = 0
        elif mode == "ktfy":
            personalities = True
            sabers_only = False
            force_enabled = True
            rank = 7
            flags = 0
        elif mode in ("ranked-jedi", "ff-guns"):
            personalities = False
            sabers_only = False
            force_enabled = True
            rank = 8
            flags = MULTIMODEFLAG_RANKED_JEDI
        elif mode == "nf-guns":
            personalities = False
            sabers_only = False
            force_enabled = False
            rank = 0
            flags = MULTIMODEFLAG_RANKED_JEDI
        elif mode in ("sabers", "ff-sabers"):
            personalities = False
            sabers_only = True
            force_enabled = True
            rank = 8
            flags = MULTIMODEFLAG_RANKED_JEDI | MULTIMODEFLAG_SABER_ONLY
        elif mode == "nf-sabers":
            personalities = False
            sabers_only = True
            force_enabled = False
            rank = 0
            flags = MULTIMODEFLAG_RANKED_JEDI | MULTIMODEFLAG_SABER_ONLY
        else:  # mots ctf
            personalities = True
            sabers_only = False
            force_enabled = True
            rank = 7
            flags = MULTIMODEFLAG_TEAMS
        if ep_low == "jkm_saber":
            flags |= MULTIMODEFLAG_RANKED_JEDI | MULTIMODEFLAG_SABER_ONLY
            personalities = False

    if score_limit > 0:
        flags |= MULTIMODEFLAG_SCORELIMIT
    if time_limit > 0:
        flags |= MULTIMODEFLAG_TIMELIMIT
    if not cycle_maps and not playlist:
        flags |= MULTIMODEFLAG_SINGLE_LEVEL

    if max_rank is not None:
        if not 0 <= max_rank <= 8:
            raise ValueError("--max-rank must be 0..8.")
        rank = max_rank
    if multi_flags is not None:
        flags = multi_flags
        teams = bool(flags & MULTIMODEFLAG_TEAMS)
        if game == "mots":
            personalities = not bool(flags & MULTIMODEFLAG_RANKED_JEDI)

    return ModeSettings(
        game=game,
        mode=mode,
        max_rank=rank,
        multi_flags=flags,
        sabers_only=sabers_only,
        force_enabled=force_enabled,
        teams=teams,
        personalities=personalities,
    )


def parse_nav_line(line: str, name: str):
    """Parse BOT_EDGE_ATTEMPT or BOT_NAV_OBS telemetry lines via navigation_memory.parse_observation."""
    cleaned = line.rstrip("\r\n")
    if cleaned.startswith("BOT_NAV_OBS "):
        cleaned = "BOT_EDGE_ATTEMPT " + cleaned[len("BOT_NAV_OBS "):]
    if not cleaned.startswith("BOT_EDGE_ATTEMPT "):
        return None
    return parse_observation(cleaned, name)


def _find_child_dir(parent: Path, name: str) -> Path | None:
    if not parent.is_dir():
        return None
    matches = [p for p in parent.iterdir() if p.is_dir() and p.name.casefold() == name.casefold()]
    return matches[0] if len(matches) == 1 else None


def _copy_or_link(src: Path, dst: Path, *, private_source: bool = False) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if private_source:
        try:
            os.link(src.resolve(), dst)
            return
        except OSError:
            pass
    shutil.copy2(src, dst)


def _stage_subdir(source: Path, destination: Path, *, private_source: bool = False,
                  ancestors: frozenset[Path] = frozenset()) -> None:
    resolved = source.resolve()
    if resolved in ancestors:
        raise ValueError(f"Directory symlink cycle in game data: {source}")
    ancestors = ancestors | {resolved}
    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    used: set[str] = set()
    for child in sorted(source.iterdir(), key=lambda p: p.name):
        low = child.name.casefold()
        if low in ("video", "authority") or (low.startswith("jk-admin-key-") and low.endswith(".cog")):
            continue
        if low in used:
            raise ValueError(f"Ambiguous filename case in {source}: {child.name}")
        used.add(low)
        out = destination / child.name
        if child.is_dir():
            _stage_subdir(child, out, private_source=private_source, ancestors=ancestors)
        elif child.is_file():
            _copy_or_link(child, out, private_source=private_source)


def stage_data_tree(
    source: Path,
    destination: Path,
    *,
    extra_episodes: Sequence[Path] = (),
    private_source: bool = False,
) -> None:
    """Stage game resource/ and episode/ trees into an isolated per-seat OPENJKDF2_ROOT.

    Works cleanly with retail JK1, pure Demo data (jk1mpdem.gob + res1demo.gob),
    retail JK1 without jk1mpdem.gob (writable episode/ for auto-fetch), and MotS .GOO trees.
    """
    ensure_separate(source, destination)
    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    res_src = _find_child_dir(source, "resource")
    if res_src is None:
        raise ValueError(f"Expected a resource/ directory in {source}.")
    _stage_subdir(res_src, destination / "resource", private_source=private_source)

    ep_src = _find_child_dir(source, "episode")
    ep_dst = destination / "episode"
    if ep_src is not None:
        _stage_subdir(ep_src, ep_dst, private_source=private_source)
    else:
        ep_dst.mkdir(mode=0o700, parents=True, exist_ok=True)

    # Ensure standard jk_.cd marker exists (retail MotS trees occasionally omit it).
    if not any(p.name.casefold() == "jk_.cd" for p in (destination / "resource").iterdir()):
        (destination / "resource" / "jk_.cd").write_bytes(JK_CD_MARKER)

    # Stage any explicitly supplied custom episode archives into episode/.
    for archive in extra_episodes:
        src = Path(archive).resolve()
        if not src.is_file():
            raise ValueError(f"Supplied episode archive does not exist: {archive}")
        existing = [p for p in ep_dst.iterdir() if p.name.casefold() == src.name.casefold()]
        for old in existing:
            old.unlink()
        _copy_or_link(src, ep_dst / src.name, private_source=private_source)

    for sub in ("player", "xdg", "config"):
        (destination / sub).mkdir(mode=0o700, parents=True, exist_ok=True)


def stage_mod_mount(mount: ModMount, seat_dir: Path, *, rel_path: str = MOD_REL_PATH,
                    private_source: bool = False) -> str:
    """Materialize a resolved ModMount into `<seat_dir>/<rel_path>` for `-path <rel_path>`."""
    dest = seat_dir / rel_path
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)

    if mount.pack_file is not None:
        entries = parse_gob_table(mount.pack_file)
        with mount.pack_file.open("rb") as stream:
            for rel, offset, size in sorted(entries, key=lambda e: e[0]):
                target = dest / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                stream.seek(offset)
                target.write_bytes(stream.read(size))
    else:
        for rel, src in sorted(mount.files, key=lambda item: item[0]):
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(src, (bytes, bytearray)):
                target.write_bytes(bytes(src))
            else:
                _copy_or_link(Path(src), target, private_source=private_source)
    return rel_path


def build_seat_command(
    engine: Path,
    *,
    mots: bool,
    demo: bool,
    mod_rel_path: str | None,
    name: str,
    skin: str,
    sound: str,
) -> list[str]:
    cmd = [str(engine)]
    if mots:
        cmd.append("-motsCompat")
    cmd.append("-headless")
    if demo:
        cmd.append("-jkzoneDemo")
    if mod_rel_path:
        cmd.extend(["-path", mod_rel_path])
    cmd.extend(["-botName", name, "-botSkin", skin, "-botSound", sound])
    return cmd


def build_seat_env(
    *,
    engine: Path,
    seat_dir: Path,
    run_dir: Path,
    relay: str,
    role: str,  # "host" | "join"
    index: int,
    name: str,
    skin: str,
    sound: str,
    mode_settings: ModeSettings,
    behavior_file: Path,
    persona_file: Path,
    force_side: str = "light",
    force_style: str = DEFAULT_FORCE_STYLE,
    elite: bool = True,
    taunts: bool = True,
    demo: bool = False,
    direct: bool = True,
    room_name: str = "",
    room_id: int | None = None,
    password: str = "",
    max_players: int = 10,
    episode: str = "",
    map_jkl: str = "",
    score_limit: int = 0,
    time_limit: int = 0,
    hit_rules: str = "classic",
    hit_reach: int = 300,
    tick_rate: int = 16,
    playlist: Sequence[tuple[str, str]] = (),
    cycle_maps: bool = False,
    mod_mount: ModMount | None = None,
    personality: str = "auto",
    team: int = 0,
    sbx: str | None = None,
    sbx_style: str | None = None,
    saber_color: str | None = None,
    tactics_model: tuple[Path, str] | None = None,
    tactics_file: Path | None = None,
    nav_cache_dir: Path | None = None,
    edge_model: tuple[Path, str] | None = None,
    base_env: dict[str, str] | None = None,
) -> dict[str, str]:
    """Build a clean, deterministic native OpenJKDF2-MotS-Fixes JKZone bot environment."""
    source_env = os.environ if base_env is None else base_env
    env = {
        k: v for k, v in source_env.items()
        if not k.startswith(("OPENJKDF2_GATEWAY_", "JK_GATEWAY_", "JK_BOT_", "OPENJKDF2_JKZONE"))
        and k not in ("OPENJKDF2_REQUIRE_DP_POOL", "OPENJKDF2_ROOT", "OPENJKMOTS_ROOT",
                      "DISPLAY", "WAYLAND_DISPLAY")
    }
    mots = mode_settings.game == "mots"
    env.update({
        "OPENJKDF2_ROOT": str(seat_dir),
        "XDG_RUNTIME_DIR": str(seat_dir / "xdg"),
        "XDG_CONFIG_HOME": str(seat_dir / "config"),
        "ALSOFT_DRIVERS": "null",
        "SDL_AUDIODRIVER": "dummy",
        "OPENJKDF2_JKZONE": relay,
        "OPENJKDF2_JKZONE_DIRECT": "1" if direct else "0",
        "JK_BOT_TRANSPORT": "jkzone",
        "JK_BOT_NAME": name,
        "JK_BOT_SKIN": skin,
        "JK_BOT_SOUND": sound,
        "JK_BOT_BEHAVIOR_FILE": str(behavior_file),
        "JK_BOT_PERSONA_FILE": str(persona_file),
        "JK_BOT_CHAT_LOCK": str(run_dir / "chat.lock"),
        "JK_BOT_CHAT_PHASE": str(15 + 40 * index),
        "JK_BOT_TAUNTS": "1" if taunts else "0",
        "JK_BOT_TEAM": str(team),
        "JK_BOT_FORCE_SIDE": force_side,
        "JK_BOT_FORCE_STYLE": force_style,
        "JK_BOT_ELITE": "1" if elite else "0",
    })
    if mots:
        env["OPENJKMOTS_ROOT"] = str(seat_dir)
        env["JK_BOT_PERSONALITY"] = personality
    if demo:
        env["OPENJKDF2_JKZONE_DEMO"] = "1"
    if password:
        env["JK_BOT_PASSWORD"] = password

    if role == "host":
        # Only the host uploads spectator assets. Keep all other inherited
        # JKZone settings filtered and leave invalid rates at the native default.
        rate_key = "OPENJKDF2_JKZONE_FEED_KIBPS"
        rate = source_env.get(rate_key, "").lstrip("0")
        if re.fullmatch(r"[0-9]{3,4}", rate) and 128 <= int(rate) <= 4096:
            env[rate_key] = rate
        env.update({
            "JK_BOT_JKZONE_HOST": "1",
            "JK_BOT_ROOM_NAME": room_name,
            "JK_BOT_MAX_PLAYERS": str(max_players),
            "JK_BOT_EPISODE": episode,
            "JK_BOT_MAP": map_jkl,
            "JK_BOT_SCORE_LIMIT": str(score_limit),
            "JK_BOT_TIME_LIMIT": str(time_limit),
            "JK_BOT_MULTI_FLAGS": f"0x{mode_settings.multi_flags:x}",
            "JK_BOT_MAX_RANK": str(mode_settings.max_rank),
            "JK_BOT_HIT_RULES": hit_rules,
            "JK_BOT_HIT_REACH": str(hit_reach),
            "JK_BOT_TICK_RATE": str(tick_rate),
        })
        if playlist:
            encoded = format_playlist(playlist)
            env["JK_BOT_PLAYLIST"] = encoded
            env["OPENJKDF2_JKZONE_PLAYLIST"] = encoded
        if cycle_maps:
            env["JK_BOT_CYCLE_MAPS"] = "1"
            env["OPENJKDF2_JKZONE_PLAYLIST_LOOP"] = "1"
    elif role == "join":
        env["JK_BOT_JKZONE_JOIN"] = "1"
        if room_id is not None:
            env["JK_BOT_JKZONE_ROOM"] = str(room_id)
        if room_name:
            env["JK_BOT_JKZONE_ROOM_NAME"] = room_name
    else:
        raise ValueError(f"Unknown seat role: {role!r}")

    if mod_mount is not None:
        env["OPENJKDF2_JKZONE_MOD_NAME"] = mod_mount.name
        env["JK_BOT_WEB_MOD"] = "1"
    if sbx is not None:
        env["JK_BOT_SBX"] = sbx
    if sbx_style is not None:
        env["JK_BOT_SBX_STYLE"] = sbx_style
    if saber_color is not None:
        env["JK_BOT_SABER_COLOR"] = saber_color
        env["JK_BOT_WEB_SABER_COLOR"] = saber_color
    if tactics_model is not None:
        env["ADJOIN_TACTICS_MODEL"] = str(tactics_model[0])
        env["ADJOIN_TACTICS_MODEL_SHA256"] = tactics_model[1]
    if tactics_file is not None:
        env["JK_BOT_TACTICS_FILE"] = str(tactics_file)
    if nav_cache_dir is not None:
        env["ADJOIN_NAV_CACHE"] = str(nav_cache_dir)
        env["JK_BOT_NAV_MEMORY"] = str(nav_cache_dir)
        env["JK_BOT_NAV_OBSERVE"] = "1"
        env["ADJOIN_RED_TRACE"] = "1"
    if edge_model is not None:
        env["ADJOIN_EDGE_MODEL"] = str(edge_model[0])
        env["ADJOIN_EDGE_MODEL_SHA256"] = edge_model[1]
        env["JK_BOT_EDGE_MODEL"] = str(edge_model[0])
        env["JK_BOT_EDGE_MODEL_SHA256"] = edge_model[1]
    if source_env.get("JK_BOT_DIAG"):
        env["JK_BOT_DIAG"] = source_env["JK_BOT_DIAG"]

    engine_dir = str(engine.parent)
    prev_ld = env.get("LD_LIBRARY_PATH", "")
    parts = [p for p in prev_ld.split(os.pathsep) if p] if prev_ld else []
    if engine_dir not in parts:
        env["LD_LIBRARY_PATH"] = engine_dir + (os.pathsep + prev_ld if prev_ld else "")
    return env


class ProcessStatsSampler:
    """Lightweight /proc-based RSS (MiB) and CPU% sampler for supervised bot processes."""

    def __init__(self) -> None:
        # Windows has neither sysconf nor /proc, so its samples stay empty.
        self._clk_tck = float(os.sysconf("SC_CLK_TCK")) if hasattr(os, "sysconf") else 100.0
        self._prev: dict[int, tuple[float, float]] = {}  # pid -> (wall_mono, cpu_sec)
        self.samples: list[dict[str, Any]] = []

    def _read_proc(self, pid: int) -> tuple[float, float] | None:
        try:
            status_text = Path(f"/proc/{pid}/status").read_text(encoding="ascii", errors="replace")
            stat_text = Path(f"/proc/{pid}/stat").read_text(encoding="ascii", errors="replace")
        except OSError:
            return None
        rss_kb = 0.0
        for line in status_text.splitlines():
            if line.startswith("VmRSS:"):
                parts = line.split()
                if len(parts) >= 2 and parts[1].isdigit():
                    rss_kb = float(parts[1])
                break
        rparen = stat_text.rfind(")")
        if rparen < 0:
            return None
        fields = stat_text[rparen + 2:].split()
        if len(fields) < 15:
            return None
        utime = int(fields[11])
        stime = int(fields[12])
        cpu_sec = (utime + stime) / self._clk_tck
        return rss_kb / 1024.0, cpu_sec

    def sample(self, seat_pids: dict[str, int], *, elapsed: float) -> dict[str, Any]:
        now = time.monotonic()
        per_seat: dict[str, dict[str, Any]] = {}
        total_rss = 0.0
        total_cpu = 0.0
        alive = 0
        for ident, pid in seat_pids.items():
            reading = self._read_proc(pid)
            if reading is None:
                continue
            rss_mib, cpu_sec = reading
            prev = self._prev.get(pid)
            cpu_pct = 0.0
            if prev is not None and now > prev[0]:
                cpu_pct = max(0.0, (cpu_sec - prev[1]) / (now - prev[0]) * 100.0)
            self._prev[pid] = (now, cpu_sec)
            per_seat[ident] = {
                "pid": pid,
                "rss_mib": round(rss_mib, 2),
                "cpu_pct": round(cpu_pct, 2),
                "cpu_sec": round(cpu_sec, 3),
            }
            total_rss += rss_mib
            total_cpu += cpu_pct
            alive += 1
        row = {
            "t": round(elapsed, 2),
            "process_count": alive,
            "total_rss_mib": round(total_rss, 2),
            "total_cpu_pct": round(total_cpu, 2),
            "seats": per_seat,
        }
        self.samples.append(row)
        return row

    def summary(self) -> dict[str, Any]:
        if not self.samples:
            return {}
        rss_vals = [s["total_rss_mib"] for s in self.samples if s["process_count"] > 0]
        cpu_vals = [s["total_cpu_pct"] for s in self.samples[1:] if s["process_count"] > 0]
        return {
            "sample_count": len(self.samples),
            "mean_total_rss_mib": round(sum(rss_vals) / len(rss_vals), 2) if rss_vals else 0.0,
            "max_total_rss_mib": round(max(rss_vals), 2) if rss_vals else 0.0,
            "mean_total_cpu_pct": round(sum(cpu_vals) / len(cpu_vals), 2) if cpu_vals else 0.0,
            "max_total_cpu_pct": round(max(cpu_vals), 2) if cpu_vals else 0.0,
            "last": self.samples[-1],
        }


@dataclass
class SeatChild:
    ident: str
    label: str
    role: str
    process: subprocess.Popen
    log: BinaryIO
    log_path: Path
    record: dict[str, Any]
    started: float
    offset: int = 0
    pending: bytes = b""
    memory: LiveNavigationMemory | None = None
    navigation_session: str = ""
    observations: int = 0
    pending_observations: list[Any] = field(default_factory=list)
    next_navigation_write: float = 0.0


def inspect_seat_log(child: SeatChild, *, final: bool = False) -> bool:
    """Incrementally parse host/join markers, behavior updates, and nav observations."""
    try:
        with child.log_path.open("rb") as source:
            source.seek(child.offset)
            chunk = source.read(1024 * 1024)
            child.offset += len(chunk)
    except OSError:
        return False

    changed = False
    lines = (child.pending + chunk).split(b"\n")
    child.pending = lines.pop()[-8192:]
    discarded = 0

    for raw_line in lines:
        line = raw_line.rstrip(b"\r")
        if not line:
            continue

        hosted = HOSTED_RE.match(line)
        if hosted and not child.record.get("hosted"):
            room_id = int(hosted.group(1))
            child.record.update(
                hosted=True,
                hosted_room_id=room_id,
                hosted_episode=hosted.group(2).decode("utf-8", "replace"),
                hosted_map=hosted.group(3).decode("utf-8", "replace"),
                hosted_hit_rules=hosted.group(4).decode("utf-8", "replace"),
                hosted_at=utc_now(),
            )
            print(
                f"{child.label}: hosted JKZone room {room_id} "
                f"({child.record['hosted_episode']}:{child.record['hosted_map']} "
                f"hit_rules={child.record['hosted_hit_rules']})",
                flush=True,
            )
            changed = True

        joined = JOINED_RE.match(line)
        if joined and not child.record.get("joined"):
            slot, net_id = int(joined.group(1)), int(joined.group(2))
            if 0 <= slot < 32 and 0 < net_id <= 0xFFFFFFFF:
                child.record.update(joined=True, slot=slot, network_id=net_id, joined_at=utc_now())
                print(f"{child.label}: joined slot {slot}, net {net_id}", flush=True)
                changed = True

        if line.startswith(b"BOT_JOIN_REJECTED"):
            msg = line[:500].decode("utf-8", "replace")
            child.record["error"] = msg
            raise RuntimeError(f"{child.label}: {msg}")

        if child.memory is not None and line.startswith(b"BOT_BEHAVIOR "):
            beh = BEHAVIOR_RE.match(line)
            if beh and beh.group(1) == child.label.encode("ascii"):
                child.memory.rules = child.memory.rules_for(beh.group(2) == b"1", beh.group(3) == b"1")
                child.record["navigation_rules"] = child.memory.rules
                changed = True

        if child.memory is not None and (line.startswith(b"BOT_EDGE_ATTEMPT ") or line.startswith(b"BOT_NAV_OBS ")):
            event = parse_nav_line(line.decode("utf-8", "replace"), child.label)
            if event is not None and child.memory.rules:
                child.pending_observations.append((child.memory.rules, event))
            else:
                discarded += 1

    if child.memory is not None and child.pending_observations and (final or time.monotonic() >= child.next_navigation_write):
        try:
            while child.pending_observations:
                batch = child.pending_observations[:256]
                child.memory.observe(child.navigation_session, child.observations + 1, batch)
                child.observations += len(batch)
                del child.pending_observations[:len(batch)]
                child.record["navigation_observations"] = child.observations
            child.next_navigation_write = 0.0
            changed |= child.record.pop("navigation_memory_error", None) is not None
        except (OSError, sqlite3.Error, ValueError) as exc:
            changed |= child.record.get("navigation_memory_error") != str(exc)
            child.record["navigation_memory_error"] = str(exc)
            child.next_navigation_write = time.monotonic() + 1.0

    if len(child.pending_observations) > 256:
        discarded += len(child.pending_observations) - 256
        del child.pending_observations[256:]
    if discarded:
        child.record["navigation_discarded"] = child.record.get("navigation_discarded", 0) + discarded
        changed = True
    if child.memory is not None:
        child.record["navigation_pending"] = len(child.pending_observations)
    return changed


def _resolve_nav_root(arg_value: str | None, *, disabled: bool, game: str, mod_mount: ModMount | None) -> Path | None:
    if disabled or (arg_value is not None and arg_value.strip().casefold() == "off"):
        return None
    base = Path(arg_value).expanduser().resolve() if arg_value else memory_root()
    if base is None:
        return None
    if game == "mots":
        base = base / "mots"
    if mod_mount is not None and mod_mount.kind != "model_gob":
        base = base / f"mod-{mod_mount.fingerprint[:16]}"
    return base


def _resolve_seat_identity(
    ident: str,
    *,
    game: str,
    personality: str,
    teams: bool,
    team: int,
    mod_mount: ModMount | None,
    profiles: dict[str, dict],
) -> tuple[str, str, str, str]:
    gob_models = mod_mount.gob_models if mod_mount is not None else frozenset()
    if game == "mots":
        return seat_mots_character(ident, personality, profiles, teams=teams, team=team, gob_files=gob_models)
    return seat_character(ident, gob_models)


def launch(args: argparse.Namespace) -> tuple[int, Path]:
    engine = Path(args.engine).resolve()
    if not engine.is_file() or not os.access(engine, os.X_OK):
        raise ValueError(f"OpenJKDF2 executable is missing or not executable: {engine}")
    data = Path(args.data).resolve()
    if not data.is_dir():
        raise ValueError(f"--data directory does not exist: {data}")
    runtime = Path(args.runtime).resolve()
    ensure_separate(data, runtime)
    if args.command == "host" and args.gameplay_mod in ("manowar2", "manowar3"):
        _check_manowar_maps(args)

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)
    run_dir = runtime / f"jkzone-{stamp}"
    run_dir.mkdir(parents=True, mode=0o700)

    mode_settings: ModeSettings = args.mode_settings
    mots = mode_settings.game == "mots"
    mod_mount: ModMount | None = args.mod_mount
    profiles = load_profiles(mots=True)

    roster = ([args.host_seat] if args.command == "host" else []) + list(args.seat_list)
    if mots and mode_settings.personalities:
        overrides = personality_map(args.personalities, roster) if args.personalities else {}
        if args.gameplay_mod == "manowar3":
            if args.mandalorian_red:
                overrides[args.mandalorian_red] = "bounty"
            if "red" in roster:
                overrides.setdefault("red", "bounty")
        personalities = seat_personalities(roster, "personalities", overrides, profiles)
    else:
        personalities = dict.fromkeys(roster, "auto")

    if mode_settings.teams:
        team_overrides = seat_team_map(args.seat_teams, roster) if args.seat_teams else None
        seat_teams = {k: int(v) for k, v in assign_seat_teams(roster, team_overrides).items()}
    else:
        seat_teams = dict.fromkeys(roster, 0)

    is_sbx = bool(args.sbx == "1" or (args.sbx != "0" and mod_mount is not None and mod_mount.is_sbx))

    behavior_file = run_dir / "behavior.cfg"
    write_behavior(
        behavior_file,
        {
            "bots_sabers_only": mode_settings.sabers_only,
            "bots_fists_peace": False,
            "bots_force_enabled": mode_settings.force_enabled,
        },
    )

    nav_root = _resolve_nav_root(args.nav_memory, disabled=args.no_nav_memory, game=mode_settings.game, mod_mount=mod_mount)
    with engine.open("rb") as stream:
        engine_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()

    session: dict[str, Any] = {
        "version": 1,
        "launcher": "bots.jkzone",
        "command": args.command,
        "started_at": utc_now(),
        "relay": args.relay,
        "engine": str(engine),
        "engine_sha256": engine_sha256,
        "game": mode_settings.game,
        "mode": mode_settings.mode,
        "friendly_hunters": args.friendly_hunters,
        "skin_teams": bool(mode_settings.multi_flags & MULTIMODEFLAG_SKIN_TEAMS),
        "demo": bool(args.demo),
        "direct": bool(args.direct),
        "max_rank": mode_settings.max_rank,
        "multi_flags": mode_settings.multi_flags,
        "result": "starting",
        "bots": [],
    }
    if args.command == "host":
        session["hosted"] = {
            "host_seat": args.host_seat,
            "room_name": args.room_name,
            "max_players": args.max_players,
            "episode": args.episode,
            "map": args.map,
            "score_limit": args.score_limit,
            "time_limit": args.time_limit,
            "hit_rules": args.hit_rules,
            "hit_reach": args.hit_reach,
            "tick_rate": args.tick_rate,
            "cycle_maps": bool(args.cycle_maps),
            "playlist": [f"{e[0]}:{e[1]}:{e[2]}" if len(e) >= 3 and e[2] else f"{e[0]}:{e[1]}"
                         for e in args.playlist_entries],
        }
    else:
        session["target"] = {
            "room_id": args.room_id,
            "room_name": args.room_name,
        }
    if mod_mount is not None:
        session["mod"] = mod_mount.public()
        if args.gameplay_mod:
            session["gameplay_mod"] = args.gameplay_mod

    receipt_path = run_dir / "session.json"
    stats_path = run_dir / "stats.jsonl"

    def publish() -> None:
        write_json(receipt_path, session)

    publish()
    print(f"JKZone native bot run: {run_dir}", flush=True)

    children: list[SeatChild] = []
    staged_bulk: list[Path] = []
    stopped: list[int] = []
    prev_signals: dict[int, Any] = {}
    errors: list[str] = []
    exit_code = 1
    sampler = ProcessStatsSampler()
    stats_log = stats_path.open("a", encoding="utf-8") if args.stats_interval > 0 else None

    def start_seat(index: int, ident: str, role: str, *, target_room_id: int | None = None,
                   target_room_name: str = "") -> SeatChild:
        seat_dir = run_dir / ident
        stage_data_tree(data, seat_dir, extra_episodes=args.episode_gobs or (), private_source=True)
        if not args.keep_staged:
            staged_bulk.extend([seat_dir / "resource", seat_dir / "episode"])

        mod_rel = None
        if mod_mount is not None:
            mod_rel = stage_mod_mount(mod_mount, seat_dir, private_source=True)
            if not args.keep_staged:
                staged_bulk.append(seat_dir / "jkmods")

        write_json(
            seat_dir / "registry.json",
            {
                "Window_isFullscreen": False,
                "Window_isHiDpi": False,
                "enableVsync": False,
                "enableBloom": False,
                "enableSSAO": False,
                "fpslimit": 60,
            },
        )

        personality = personalities[ident]
        team = seat_teams[ident]
        name, skin, sound, force_side = _resolve_seat_identity(
            ident,
            game=mode_settings.game,
            personality=personality,
            teams=mode_settings.teams,
            team=team,
            mod_mount=mod_mount,
            profiles=profiles,
        )

        mano_class = None
        if args.gameplay_mod == "manowar3" and mode_settings.personalities:
            mano_class = MANOWAR3_CLASSES.get(personality)
            # The mod reassigns stock soldier models to Alliance and nearly all
            # stock bounty hunters to Alliance. Use class-correct mod skins for
            # those two classes. Team colors still take priority in team modes.
            if not mode_settings.teams and mod_mount is not None:
                custom = {"bounty": ("bobafett.3do", "kyBobaFett.snd"),
                          "soldier": ("vanguard.3do", "kyBobaFett.snd")}.get(personality)
                if personality == "jedi" and skin.casefold() == "ky.3do":
                    custom = ("katarn.3do", "ky.snd")
                if custom and custom[0] in mod_mount.gob_models:
                    skin, sound = custom

        if args.gameplay_mod in ("manowar2", "manowar3"):
            skin, sound = _manowar_skin(args, ident, personality, team, skin, sound)

        persona_file = seat_dir / "persona.tsv"
        persona_file.write_text(persona_tsv(ident, profiles) if not args.no_taunts else "", encoding="ascii")

        seat_style = seat_sbx_style(ident, args.sbx_style, args.sbx_styles)
        if is_sbx and ident not in (args.saber_colors or {}) and ident not in args.red_sabers:
            saber_color = None
        else:
            saber_color = seat_saber_color(ident, args.red_sabers, args.saber_colors)

        memory: LiveNavigationMemory | None = None
        nav_cache_dir: Path | None = None
        edge_model: tuple[Path, str] | None = None
        nav_episode = args.episode if args.command == "host" else ("jkm_kfy" if mode_settings.mode == "ktfy" else "")
        initial_rules = navigation_rules(
            mode_settings.max_rank,
            mode_settings.sabers_only,
            mode_settings.force_enabled,
            game="mots" if mots else "jk",
            episode=nav_episode,
            game_flags=mode_settings.multi_flags,
            personality=personality,
        )
        record: dict[str, Any] = {
            "id": ident,
            "role": role,
            "name": name,
            "model": skin,
            "sound": sound,
            "directory": str(seat_dir),
            "joined": False,
            "hosted": False,
            "requested_team": team,
            "force_side": force_side,
            "elite": default_elite(ident),
            "saber_color": saber_color,
        }
        if mots:
            record["personality"] = personality
            if mano_class:
                record["manowar3_class"] = mano_class
        if seat_style:
            record["sbx_style"] = seat_style

        if nav_root is not None:
            try:
                memory = LiveNavigationMemory(
                    nav_root,
                    ident,
                    engine_sha256,
                    mode_settings.max_rank,
                    game="mots" if mots else "jk",
                    episode=nav_episode,
                    game_flags=mode_settings.multi_flags,
                    personality=personality,
                )
                memory.rules = initial_rules
                nav_cache_dir = nav_root / engine_sha256 / ident
                if initial_rules:
                    nav_cache_dir = nav_cache_dir / initial_rules
                nav_cache_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
                record["navigation_rules"] = initial_rules
                if initial_rules:
                    snapshot = memory.bank(initial_rules).snapshot()
                    if snapshot:
                        weights_path = seat_dir / "geometry.weights"
                        weights_path.write_bytes(snapshot[0].encode("ascii"))
                        edge_model = (weights_path, snapshot[1])
                        record["navigation_prior_sha256"] = snapshot[1]
                        record["navigation_prior_steps"] = snapshot[2]
            except (OSError, sqlite3.Error, ValueError) as exc:
                record["navigation_memory_error"] = str(exc)
                memory = None

        write_json(seat_dir / "profile.json", record)
        session["bots"].append(record)

        command = build_seat_command(
            engine,
            mots=mots,
            demo=bool(args.demo),
            mod_rel_path=mod_rel,
            name=name,
            skin=skin,
            sound=sound,
        )
        env = build_seat_env(
            engine=engine,
            seat_dir=seat_dir,
            run_dir=run_dir,
            relay=args.relay,
            role=role,
            index=index,
            name=name,
            skin=skin,
            sound=sound,
            mode_settings=mode_settings,
            behavior_file=behavior_file,
            persona_file=persona_file,
            force_side=force_side,
            elite=record["elite"],
            taunts=not args.no_taunts,
            demo=bool(args.demo),
            direct=bool(args.direct),
            room_name=args.room_name if role == "host" else target_room_name,
            room_id=target_room_id,
            password=args.password or "",
            max_players=args.max_players if role == "host" else 10,
            episode=args.episode if role == "host" else "",
            map_jkl=args.map if role == "host" else "",
            score_limit=args.score_limit if role == "host" else 0,
            time_limit=args.time_limit if role == "host" else 0,
            hit_rules=args.hit_rules if role == "host" else "classic",
            hit_reach=args.hit_reach if role == "host" else 300,
            tick_rate=args.tick_rate if role == "host" else 16,
            playlist=args.playlist_entries if role == "host" else (),
            cycle_maps=bool(args.cycle_maps) if role == "host" else False,
            mod_mount=mod_mount,
            personality=personality,
            team=team,
            sbx=args.sbx,
            sbx_style=seat_style,
            saber_color=saber_color,
            tactics_model=args.tactics_model_info,
            tactics_file=args.tactics_file,
            nav_cache_dir=nav_cache_dir,
            edge_model=edge_model,
        )

        log_path = seat_dir / "client.log"
        log_fh = log_path.open("wb")
        try:
            proc = subprocess.Popen(
                command,
                cwd=seat_dir,
                stdin=subprocess.DEVNULL,
                stdout=log_fh,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                env=env,
            )
        except BaseException:
            log_fh.close()
            raise

        record["pid"] = proc.pid
        child = SeatChild(
            ident=ident,
            label=name,
            role=role,
            process=proc,
            log=log_fh,
            log_path=log_path,
            record=record,
            started=time.monotonic(),
            memory=memory,
            navigation_session=secrets.token_hex(16),
        )
        children.append(child)
        publish()
        return child

    def check_children(*, check_join_timeout: bool = True) -> bool:
        changed = False
        now = time.monotonic()
        for child in children:
            changed |= inspect_seat_log(child)
            rc = child.process.poll()
            if rc is not None:
                child.record["returncode"] = rc
                raise RuntimeError(f"{child.label} ({child.role}) exited unexpectedly with status {rc}; see {child.log_path}.")
            if check_join_timeout and not child.record.get("joined") and now - child.started >= args.join_timeout:
                child.record["error"] = "join watchdog expired"
                raise RuntimeError(f"{child.label} did not join within {args.join_timeout:g}s.")
        return changed

    try:
        for sig in (signal.SIGINT, signal.SIGTERM):
            prev_signals[sig] = signal.signal(sig, lambda signum, _frame: stopped.append(signum))

        join_room_id = args.room_id if args.command == "join" else None
        join_room_name = (args.room_name or "") if args.command == "join" else ""

        if args.command == "host":
            host_child = start_seat(0, args.host_seat, "host")
            deadline = time.monotonic() + args.join_timeout
            while not stopped:
                if check_children(check_join_timeout=False):
                    publish()
                if host_child.record.get("hosted") and host_child.record.get("joined"):
                    join_room_id = host_child.record["hosted_room_id"]
                    session["room_id"] = join_room_id
                    publish()
                    break
                if time.monotonic() >= deadline:
                    raise RuntimeError(f"Host {host_child.label} did not open a JKZone room within {args.join_timeout:g}s.")
                time.sleep(0.05)

            for idx, ident in enumerate(args.seat_list, start=1):
                if stopped:
                    break
                if args.stagger > 0:
                    time.sleep(args.stagger)
                start_seat(idx, ident, "join", target_room_id=join_room_id)
        else:
            for idx, ident in enumerate(args.seat_list):
                if stopped:
                    break
                if idx > 0 and args.stagger > 0:
                    time.sleep(args.stagger)
                start_seat(idx, ident, "join", target_room_id=join_room_id, target_room_name=join_room_name)

        run_started = time.monotonic()
        next_sample = run_started
        # Lobby handshakes can take multiple engine ticks per seat. Timed
        # practice can opt in to a full interval with the entire roster.
        duration_start = None if args.wait_for_roster else run_started
        session["result"] = "running"
        publish()

        while not stopped:
            if check_children(check_join_timeout=True):
                publish()
            now = time.monotonic()
            if args.stats_interval > 0 and now >= next_sample:
                seat_pids = {c.ident: c.process.pid for c in children if c.process.poll() is None}
                sample = sampler.sample(seat_pids, elapsed=now - run_started)
                if stats_log is not None:
                    stats_log.write(json.dumps(sample, sort_keys=True) + "\n")
                    stats_log.flush()
                print(
                    f"BOT_STATS t={sample['t']:.1f} procs={sample['process_count']} "
                    f"rss_mib={sample['total_rss_mib']:.1f} cpu_pct={sample['total_cpu_pct']:.1f}",
                    flush=True,
                )
                next_sample = now + args.stats_interval
            if duration_start is None and all(c.record.get("joined") for c in children):
                duration_start = now
                session["roster_wait_seconds"] = round(now - run_started, 3)
                print(f"BOT_ROSTER_READY seats={len(children)} wait={now - run_started:.3f}", flush=True)
                publish()
            if args.seconds > 0 and duration_start is not None and now - duration_start >= args.seconds:
                if not all(c.record.get("joined") for c in children):
                    raise RuntimeError("Duration ended before all bots joined; increase --seconds or inspect logs.")
                session["result"] = "duration_complete"
                break
            time.sleep(0.05)

        if stopped:
            session.update(result="stopped", signal=stopped[0])
        exit_code = 0
    except (OSError, ValueError, RuntimeError) as exc:
        errors.append(str(exc))
        session["result"] = "failed"
    finally:
        # Stop joiners first, then host, so peers receive clean teardown before room closes.
        for child in reversed(children):
            try:
                stop_group(child.process, grace=STOP_GRACE)
            except Exception as exc:
                errors.append(f"Cleanup {child.label}: {exc}")
            child.record["returncode"] = child.process.poll()
            try:
                while child.offset < child.log_path.stat().st_size:
                    inspect_seat_log(child)
                if child.pending_observations:
                    inspect_seat_log(child, final=True)
            except (OSError, RuntimeError):
                pass
            with _suppress_all():
                child.log.close()

        if stats_log is not None:
            with _suppress_all():
                stats_log.close()
        if sampler.samples:
            session["stats_summary"] = sampler.summary()

        for tree in staged_bulk:
            try:
                if tree.is_dir() and not tree.is_symlink() and run_dir in tree.resolve().parents:
                    shutil.rmtree(tree)
            except OSError as exc:
                errors.append(f"Clean staged {tree.name}: {exc}")

        for sig, prev in prev_signals.items():
            signal.signal(sig, prev)

        if errors:
            exit_code = 1
            session.update(result="failed", errors=errors)
        session["finished_at"] = utc_now()
        publish()

    for err in errors:
        print("JKZone bot launcher failed: " + err, file=sys.stderr, flush=True)
    return exit_code, run_dir


class _suppress_all:
    def __enter__(self):
        return None

    def __exit__(self, exc_type, exc, tb):
        return True


# Exact rules archives only. Levels remain separate --episode-gob inputs.
# One distinctive member per file catches substituted or mislabeled archives
# without tying the launcher to one binary revision of a mod.
GAMEPLAY_MODS = {
    "ninja-kage": ("jk1", "Ninja Kage", "nf-guns", {
        "Ninja Kage.gob": "misc/snd/kunai.snd",
    }),
    "manowar2": ("jk1", "Manowar 2", "ff-guns", {
        "ManoV2.gob": "cog/jp_up.cog",
        "ManoSk2.gob": "misc/snd/mp2fett.snd",
    }),
    "manowar3": ("mots", "Manowar 3", "personalities", {
        "Mano3sk.goo": "misc/per/bounty.per",
        "Mano3sd.goo": "sound/rocketdart.wav",
    }),
}


# Manowar 3 GUI_PERSONALITY1..4 correspond to the four stock .per *filenames*.
# Keep the engine, saved character and navigation interfaces in native MotS terms.
MANOWAR3_CLASSES = {"jedi": "Jedi", "bounty": "Mandalorian",
                    "scout": "Alliance", "soldier": "VanGuard"}


def _native_personalities(text: str, *, allow_manowar3: bool) -> list[str]:
    names = {label.casefold(): key for key, label in MANOWAR3_CLASSES.items()}
    result = []
    for item in text.split(","):
        seat, sep, label = item.partition("=")
        token = (label if sep else seat).strip().casefold()
        if token in names and token != "jedi":
            if not allow_manowar3:
                raise ValueError(f"{token} requires --gameplay-mod manowar3.")
            item = (seat + "=" if sep else "") + names[token]
        result.append(item)
    try:
        return parse_personalities(",".join(result))
    except argparse.ArgumentTypeError as exc:
        raise ValueError(str(exc)) from exc


def gameplay_options(args: argparse.Namespace) -> None:
    """Fill missing game and mode, preserving explicit compatible choices."""
    key = args.gameplay_mod
    args.friendly_hunters = args.mode == "ktfy-friendly"
    if key not in ("manowar2", "manowar3"):
        if (args.mode in ("dm", "tdm", "ktfy-friendly") or args.team_play or
                args.friendly_fire or args.mandalorian_red is not None):
            raise ValueError("Manowar options require --gameplay-mod manowar2 or manowar3.")
    else:
        if args.mode in ("dm", "tdm"):
            args.team_play |= args.mode == "tdm"
            args.mode = GAMEPLAY_MODS[key][2]
        if args.friendly_hunters:
            args.mode = "ktfy"
        if args.team_play and args.mode in (*CTF_MODES, "ktfy"):
            raise ValueError("CTF and KTFY control their own teams. Remove --team-play.")
        if args.friendly_fire and not args.team_play:
            raise ValueError("--friendly-fire requires --team-play or --mode tdm.")
        if (args.team_play or args.friendly_hunters) and args.multi_flags is not None:
            raise ValueError("Choose the named team options or --multi-flags, not both.")
    if isinstance(args.personalities, str):
        args.personalities = _native_personalities(args.personalities, allow_manowar3=key == "manowar3")
    if not key:
        args.mode = args.mode or "ff-guns"
        return
    game, _, default_mode, rules = GAMEPLAY_MODS[key]
    if args.game not in (None, "auto", game):
        raise ValueError(f"{key} requires --game {game}.")
    if args.demo:
        raise ValueError("--gameplay-mod requires retail game data, not --demo.")
    if args.model_gob or args.mod_pack or args.mod_gobs:
        raise ValueError("--gameplay-mod uses --mod-dir alone. Remove --model-gob, --mod-pack and --mod-gobs.")
    if not args.mod_dir or not args.mod_dir.is_dir():
        raise ValueError(f"{key} requires --mod-dir pointing to an extracted directory with {', '.join(rules)}.")
    if args.sbx == "1" or args.sbx_style is not None or args.sbx_styles:
        raise ValueError("--gameplay-mod cannot be combined with --sbx on, --sbx-style or --sbx-styles.")
    args.game = game
    args.mode = args.mode or default_mode
    args.sbx = "0"
    ext = ".goo" if game == "mots" else ".gob"
    for archive in args.episode_gobs:
        if archive.suffix.casefold() != ext or archive.name.casefold() in {n.casefold() for n in rules}:
            raise ValueError(f"{key}: --episode-gob expects a separate {ext} level archive, got {archive.name!r}.")


def _manowar_settings(args: argparse.Namespace, seats: list[str]) -> None:
    """Separate fixed teams from the moving carrier team in KTFY."""
    settings = args.mode_settings
    flags = settings.multi_flags
    if args.team_play:
        flags |= MULTIMODEFLAG_TEAMS | MULTIMODEFLAG_SKIN_TEAMS
        if not args.friendly_fire:
            flags |= MULTIMODEFLAG_NO_FF
        settings = replace(settings, multi_flags=flags, teams=True)
    if settings.mode == "ktfy":
        # The KFY script consumes bit 1 at startup. It assigns hunters and
        # the carrier itself, even when the host selected friendly hunters.
        if flags & MULTIMODEFLAG_SKIN_TEAMS or args.seat_teams:
            raise ValueError("KTFY assigns its own teams. Do not specify team skins or --seat-teams.")
        if args.friendly_hunters:
            flags |= MULTIMODEFLAG_TEAMS
        args.friendly_hunters = bool(flags & MULTIMODEFLAG_TEAMS)
        settings = replace(settings, multi_flags=flags, teams=False)
    elif settings.mode in CTF_MODES:
        if not settings.teams or flags & MULTIMODEFLAG_SKIN_TEAMS:
            raise ValueError("CTF uses map team pads and requires teams without skin teams.")
        if args.command == "host" and args.game == "mots" and args.episode.casefold() in DEFAULT_MAPS:
            raise ValueError("Manowar 3 CTF requires a separate MotS CTF episode via --episode-gob.")
    elif settings.teams and not flags & MULTIMODEFLAG_SKIN_TEAMS:
        raise ValueError("Team deathmatch requires skin teams. Use --team-play.")
    args.mode_settings = settings
    seat = args.mandalorian_red
    if seat is not None:
        if seat not in seats or settings.teams:
            raise ValueError("--mandalorian-red requires an active seat outside fixed team modes.")
        if args.game == "mots":
            classes = personality_map(args.personalities, seats) if args.personalities else {}
            if not settings.personalities or classes.get(seat, "bounty") not in ("auto", "bounty"):
                raise ValueError("--mandalorian-red requires the Mandalorian class in Manowar 3.")


def _manowar_skin(args: argparse.Namespace, ident: str, personality: str,
                  team: int, skin: str, sound: str) -> tuple[str, str]:
    mounted = args.mod_mount.gob_models
    if team:
        # Keep team colors. MotS uses class zero models for skin teams.
        if args.game == "mots":
            family = {"bounty": "kyh4", "scout": "kypr", "soldier": "kym13"}.get(personality)
            if family:
                return family + ("r.3do" if team == 1 else "y.3do"), "ky.snd"
        else:
            return ("kyX0.3do" if team == 1 else "kyU0.3do"), "mp2fett.snd"
    elif (args.mandalorian_red == ident or (not args.mandalorian_red and ident == "red")):
        if "redmandot.3do" in mounted and (args.game == "jk1" or personality == "bounty"):
            return "redmandot.3do", "kyfemale.snd"
    if not team and args.game == "jk1":
        body = {"lily": "triton", "red": "jodokast", "jan": "branlen", "boba": "bobafett",
                "t800": "draskon", "yun": "legion"}.get(ident)
        if body and body + ".3do" in mounted:
            return body + ".3do", "mp2fett.snd"
    return skin, sound


def _manowar_bindings(jkl: bytes) -> set[str]:
    """Only numbered COG instances bind objectives. Both MotS modes can use TYPE 8."""
    modes = set()
    in_cogs = False
    for raw in io.BytesIO(jkl):
        line = raw.partition(b"#")[0].strip().lower()
        if line.startswith(b"section"):
            in_cogs = bool(re.fullmatch(rb"section[ \t]*:[ \t]*cogs", line))
        elif line == b"end":
            in_cogs = False
        elif in_cogs:
            number, colon, body = line.partition(b":")
            if not colon or not number.strip().isdigit():
                continue
            fields = body.split(None, 3)
            if not fields or fields[0] not in (b"ctf_main.cog", b"br_ctf_main.cog", b"kfy_main.cog"):
                continue
            # Zero is a valid thing index. Later optional bindings can be -1.
            if len(fields) < 3 or not fields[1].isdigit() or not fields[2].isdigit():
                raise ValueError("Invalid CTF or KTFY binding. Expected two nonnegative thing indices.")
            modes.add("ktfy" if fields[0] == b"kfy_main.cog" else "ctf")
    return modes or {"dm"}


def _check_manowar_maps(args: argparse.Namespace) -> None:
    """Check the actual JKL instance table, including each playlist entry."""
    archives = {}
    for archive in args.episode_gobs:
        key = archive.stem.casefold()
        if key in archives:
            raise ValueError(f"Duplicate episode archive for {key}.")
        archives[key] = archive
    expected = "ctf" if args.mode in CTF_MODES else "ktfy" if args.mode == "ktfy" else "dm"
    ext = ".goo" if args.game == "mots" else ".gob"
    for ep, level in dict.fromkeys([(args.episode, args.map)] + [(ep, level) for ep, level, _ in args.playlist_entries]):
        archive = archives.get(ep.casefold()) or optional_game_file(args.data, f"episode/{ep}{ext}")
        if not archive or not archive.is_file():
            raise ValueError(f"Install {ep}{ext} or specify it with --episode-gob.")
        try:
            matches = [(o, size) for name, o, size in parse_gob_table(archive)
                       if name.replace("\\", "/").casefold() == "jkl/" + level.casefold()]
            if len(matches) != 1 or not 0 < matches[0][1] <= 64 * 1024 * 1024:
                raise ValueError(f"Expected one playable {level} in {archive.name}.")
            with archive.open("rb") as f:
                f.seek(matches[0][0])
                jkl = f.read(matches[0][1])
        except OSError as exc:
            raise ValueError(f"Could not read {archive.name}: {exc}") from exc
        actual = _manowar_bindings(jkl)
        if actual != {expected}:
            raise ValueError(f"{ep}/{level} has {sorted(actual)} bindings, expected {expected} for {args.mode}.")


def _manowar_inventory(files: list[tuple[str, Path]], ctf: bool, *, ktfy: bool = False) -> None:
    inventories = []
    for _, path in files:
        for name, offset, size in parse_gob_table(path):
            if name.replace("\\", "/").casefold() != "misc/items.dat":
                continue
            if not 0 < size <= 1024 * 1024:
                raise ValueError("Invalid Manowar 3 inventory size.")
            with path.open("rb") as f:
                f.seek(offset)
                inventories.append(f.read(size))
    if len(inventories) > 1:
        raise ValueError("Conflicting Manowar 3 inventories.")
    if not inventories and not (ctf or ktfy):
        return
    names = []
    for line in io.BytesIO(inventories[0] if inventories else b""):
        fields = line.partition(b"#")[0].lower().split()
        if fields == [b"end"]:
            break
        if len(fields) >= 2 and fields[1] == b"81":
            if len(fields) < 5:
                raise ValueError("Incomplete Manowar 3 inventory descriptor at bin 81.")
            names.append(fields[0])
    expected = b"redflag" if ctf else b"ysalamiri"
    if names != [expected]:
        raise ValueError(f"Manowar 3 needs {expected.decode()} at bin 81. "
                         "Choose the CTF-specific pack for CTF and the normal pack for all other modes.")


def gameplay_mount(args: argparse.Namespace) -> ModMount:
    """Match a clean --mod-dir fingerprint without mounting the rest of a download."""
    game, title, _, rules = GAMEPLAY_MODS[args.gameplay_mod]
    if args.personalities and not args.mode_settings.personalities:
        raise ValueError("--personalities needs a class-based mode, e.g. --mode personalities.")
    episodes = [getattr(args, "episode", "")] + [ep for ep, _, _ in args.playlist_entries]
    for ep in episodes:
        if (game == "jk1" and ep.casefold().startswith("jkm")) or (
            game == "mots" and ep.casefold() in ("jk1mp", "jk1ctf", "jk1mpdem")
        ):
            raise ValueError(f"{args.gameplay_mod}: episode {ep!r} is incompatible with --game {game}.")
    root = args.mod_dir.resolve()
    files = []
    try:
        names = list(root.iterdir())
        for filename, marker in sorted(rules.items()):
            matches = [p for p in names if p.name.casefold() == filename.casefold()]
            if not matches:
                raise ValueError(f"{args.gameplay_mod}: missing {filename} in {root}. Required: {', '.join(rules)}.")
            if len(matches) != 1 or matches[0].is_symlink() or not matches[0].is_file():
                raise ValueError(f"{args.gameplay_mod}: expected one regular file named {filename} in {root}.")
            path = matches[0]
            members = {name.replace("\\", "/").lstrip("/").casefold()
                       for name, _, size in parse_gob_table(path) if size}
            if marker not in members:
                raise ValueError(f"{args.gameplay_mod}: wrong archive {path.name}, missing {marker}.")
            files.append((filename, path))
        models, is_sbx = _scan_gob_metadata_from_paths(p for _, p in files)
        if is_sbx:
            raise ValueError("--gameplay-mod cannot mount SBX content.")
        fp = fingerprint_sources(files)
    except OSError as exc:
        raise ValueError(f"Could not read {args.gameplay_mod} from {root}: {exc}") from exc
    if args.gameplay_mod == "manowar3":
        # KFY and CTF reuse inventory 81, with different names. Check the
        # rules pair before startup, never swap the stock inventory into a mod.
        _manowar_inventory(files, args.mode in CTF_MODES, ktfy=args.mode == "ktfy")
    name = clean_mod_name(args.mod_name or title)
    return ModMount(kind="mod_dir", vfs_path=MOD_REL_PATH, name=name, fingerprint=fp,
                    tail=encode_tail(fp, name), files=tuple(files), gob_models=models,
                    entry_names=tuple(rel for rel, _ in files))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    host_p = sub.add_parser("host", help="Host a JKZone room with 1 host bot + 0..N joiner bots.")
    join_p = sub.add_parser("join", help="Join an existing JKZone room with 1..N native headless bots.")

    for cmd_p in (host_p, join_p):
        cmd_p.add_argument("--relay", default=ZONE_RELAY, help="JKZone WebSocket relay URL.")
        cmd_p.add_argument("--engine", type=Path, default=_default_engine_path(),
                           help="Path to native OpenJKDF2-MotS-Fixes executable.")
        cmd_p.add_argument("--data", type=Path, required=True, help="Game data root (retail JK1, demo-data, or MotS).")
        cmd_p.add_argument("--runtime", type=Path, default=ROOT / "runtime/jkzone-bots",
                           help="Run output root (per-seat logs, profiles, session.json).")
        cmd_p.add_argument("--seats", default="" if cmd_p is host_p else None, required=(cmd_p is join_p),
                           help="Comma-separated joining seats (empty allowed on host for solo host).")
        cmd_p.add_argument("--game", choices=("jk1", "mots") if cmd_p is host_p else ("auto", "jk1", "mots"),
                           default=None if cmd_p is host_p else "auto",
                           help="Target game (jk1 or mots; auto-inferred when omitted).")
        cmd_p.add_argument("--mode", choices=ALL_MODES + ("dm", "tdm", "ktfy-friendly"), default=None,
                           help="JK1: ff-guns, nf-guns, ff-sabers, nf-sabers, ctf, nf-ctf. "
                                "MotS: personalities, ranked-jedi, sabers, ktfy, ctf. "
                                "Manowar adds dm, tdm and (in MotS) ktfy-friendly.")
        cmd_p.add_argument("--team-play", action="store_true",
                           help="Manowar team deathmatch. Combine with the chosen guns, sabers or class mode.")
        cmd_p.add_argument("--friendly-fire", action="store_true",
                           help="Allow teammate damage in Manowar team deathmatch.")
        cmd_p.add_argument("--mandalorian-red", metavar="SEAT",
                           help="Wear the optional Mandalorian Red skin on a Manowar seat. "
                                "Requires redmandot.3do and the Mandalorian class in Manowar 3.")
        cmd_p.add_argument("--demo", action="store_true",
                           help="Enable Free Demo Room mode (-jkzoneDemo / OPENJKDF2_JKZONE_DEMO=1).")
        cmd_p.add_argument("--password", default="", help="Optional room password (<= 31 chars).")
        cmd_p.add_argument("--episode-gob", "--episode-archive", dest="episode_gobs",
                           action="append", type=Path, default=[],
                           help="Custom episode .gob/.goo archive to stage into episode/ (repeatable).")
        cmd_p.add_argument("--model-gob", "--model-archive", dest="model_gob", type=Path, default=None,
                           help="Single -path model/skin GOB/GOO archive.")
        cmd_p.add_argument("--mod-pack", type=Path, default=None,
                           help="JKWeb packed mod GOB/GOO unpacked into each seat's -path folder.")
        cmd_p.add_argument("--gameplay-mod", choices=tuple(GAMEPLAY_MODS),
                           help="Select only required archives in --mod-dir. Defaults: ninja-kage "
                                "(JK1 nf-guns), manowar2 (JK1 ff-guns), manowar3 (MotS personalities, "
                                "use --personalities lily=Mandalorian,jan=VanGuard). Override with --mode.")
        cmd_p.add_argument("--mod-dir", type=Path, default=None,
                           help="Unpacked -path mod directory staged into each seat.")
        cmd_p.add_argument("--mod-gobs", action="extend", nargs="+", default=None,
                           help="Ordered mod GOB/GOO files (highest priority first) combined with JKWeb rules.")
        cmd_p.add_argument("--mod-name", default=None,
                           help="Human display name override (OPENJKDF2_JKZONE_MOD_NAME, <= 63 ASCII chars).")
        cmd_p.add_argument("--sbx", choices=("auto", "on", "off"), default=None,
                           help="SBX bot policy override (default: engine auto-detect).")
        cmd_p.add_argument("--sbx-style", default=None, help="Global SBX stance/style override (JK_BOT_SBX_STYLE).")
        cmd_p.add_argument("--sbx-styles", type=parse_sbx_styles, default=None,
                           help="Per-seat SBX overrides (seat=style,...).")
        cmd_p.add_argument("--red-sabers", type=lambda t: tuple(x.strip() for x in t.split(",") if x.strip()),
                           default=("lily",), help="Comma-separated seats using a red saber.")
        cmd_p.add_argument("--saber-colors", type=parse_saber_colors, default=None,
                           help="Per-seat saber colors (seat=color,... from " + ", ".join(SABER_COLORS) + ").")
        cmd_p.add_argument("--personalities", default=None,
                           help="MotS classes (seat=class,... or positional). With --gameplay-mod manowar3 "
                                "use Jedi, Mandalorian, Alliance, VanGuard or the native jedi, bounty, "
                                "scout, soldier aliases respectively.")
        cmd_p.add_argument("--seat-teams", type=parse_seat_teams, default=None,
                           help="Team assignments (seat=1|2|red|gold,... or positional).")
        cmd_p.add_argument("--tactics-model", type=Path, default=None,
                           help="Optional RED_TACTICS_V2/V3 weights file (<= 64 KB).")
        cmd_p.add_argument("--tactics-file", type=Path, default=None,
                           help="Optional JK_BOT_TACTICS_FILE key=value overrides.")
        cmd_p.add_argument("--no-taunts", action="store_true", help="Disable bot chat taunts.")
        cmd_p.add_argument("--direct", action=argparse.BooleanOptionalAction, default=True,
                           help="Enable libdatachannel direct WebRTC links (default: on).")
        cmd_p.add_argument("--nav-memory", default=None,
                           help="Override local LiveNavigationMemory directory (or 'off' to disable).")
        cmd_p.add_argument("--no-nav-memory", action="store_true", help="Disable LiveNavigationMemory.")
        cmd_p.add_argument("--max-rank", type=int, default=None, help="Optional Force rank override (0..8).")
        cmd_p.add_argument("--multi-flags", default=None, help="Optional sithMultiModeFlags override (dec or 0x hex).")
        cmd_p.add_argument("--seconds", type=float, default=0.0,
                           help="Run duration in seconds after startup (0 = run until SIGINT/SIGTERM).")
        cmd_p.add_argument("--wait-for-roster", action="store_true",
                           help="Start --seconds once all requested seats have joined. Join timeouts still apply.")
        cmd_p.add_argument("--join-timeout", type=float, default=60.0,
                           help="Seconds to wait for host/joiners to enter the match.")
        cmd_p.add_argument("--stats-interval", type=float, default=5.0,
                           help="Seconds between /proc RSS/CPU samples (0 disables).")
        cmd_p.add_argument("--stagger", type=float, default=0.5,
                           help="Delay in seconds between launching consecutive joiner bots.")
        cmd_p.add_argument("--keep-staged", action="store_true",
                           help="Keep per-seat staged resource/episode/jkmods directories after exit.")

    host_p.add_argument("--host-seat", default="lily", choices=tuple(ROOM_PLAYERS))
    host_p.add_argument("--room-name", default="JKZone_" + secrets.token_hex(3))
    host_p.add_argument("--max-players", type=int, default=10)
    host_p.add_argument("--episode", default=None, help="Episode GOB/GOO basename (e.g. JK1MP, jk1mpdem, JKM_MP).")
    host_p.add_argument("--map", default=None, help="Map .jkl inside the episode (e.g. m4.jkl, m10.jkl).")
    host_p.add_argument("--playlist", default=None,
                        help="Cross-episode playlist: comma/semicolon-separated episode:map.jkl entries.")
    host_p.add_argument("--cycle-maps", action="store_true",
                        help="Loop playlist or cycle maps within episode (JK_BOT_CYCLE_MAPS=1).")
    host_p.add_argument("--score-limit", type=int, default=0, help="Kill/score limit per map (0..999).")
    host_p.add_argument("--time-limit", type=int, default=0, help="Time limit in minutes (0..1000).")
    host_p.add_argument("--hit-rules", choices=HIT_RULES, default="classic",
                        help="Hit registration rule: classic or hit-what-you-see.")
    host_p.add_argument("--hit-reach", type=int, default=300,
                        help="Hit What You See lag-compensation reach in ms (150..500).")
    host_p.add_argument("--tick-rate", type=int, default=16, help="Host simulation tick interval in ms (8..100).")
    host_p.add_argument("--public-room", action="store_true",
                        help="Required when hosting on the live public wss://jediknight.zone/relay.")

    join_p.add_argument("--room-id", type=int, default=None, help="Numeric JKZone lobby room ID.")
    join_p.add_argument("--room-name", default=None, help="Exact JKZone room title to join.")
    join_p.add_argument("--sabers-only", action="store_true", help="Force sabers-only bot behavior when joining.")
    return parser


def validate_args(args: argparse.Namespace, parser: argparse.ArgumentParser) -> argparse.Namespace:
    try:
        args.relay = validate_relay_url(args.relay)
        if not math.isfinite(args.seconds) or args.seconds < 0:
            raise ValueError("--seconds must be >= 0.")
        if not math.isfinite(args.join_timeout) or args.join_timeout <= 0:
            raise ValueError("--join-timeout must be > 0.")
        if not math.isfinite(args.stats_interval) or args.stats_interval < 0:
            raise ValueError("--stats-interval must be >= 0.")
        if not math.isfinite(args.stagger) or args.stagger < 0:
            raise ValueError("--stagger must be >= 0.")
        if len(args.password) > 31:
            raise ValueError("--password must be at most 31 characters.")

        args.tactics_model_info = validate_tactics_model(args.tactics_model) if args.tactics_model else None
        if args.tactics_file is not None:
            args.tactics_file = args.tactics_file.resolve()
            if not args.tactics_file.is_file():
                raise ValueError(f"--tactics-file does not exist: {args.tactics_file}")

        if args.sbx is not None:
            args.sbx = {"auto": "auto", "on": "1", "off": "0"}[args.sbx]
        if args.sbx_style is not None:
            args.sbx_style = args.sbx_style.strip().casefold()
            if not SBX_STYLE_RE.fullmatch(args.sbx_style):
                raise ValueError("--sbx-style must be 1..31 ASCII letters, digits, underscores, or hyphens.")

        gameplay_options(args)
        parsed_flags = parse_int_flags(args.multi_flags) if args.multi_flags is not None else None

        if args.command == "host":
            if is_public_lobby(args.relay) and not args.public_room:
                raise ValueError("Hosting on wss://jediknight.zone/relay requires --public-room confirmation.")
            if not 2 <= args.max_players <= 32:
                raise ValueError("--max-players must be 2..32.")
            if not 0 <= args.score_limit <= 999:
                raise ValueError("--score-limit must be 0..999.")
            if not 0 <= args.time_limit <= 1000:
                raise ValueError("--time-limit must be 0..1000.")
            if not 150 <= args.hit_reach <= 500:
                raise ValueError("--hit-reach must be 150..500 ms.")
            if not 8 <= args.tick_rate <= 100:
                raise ValueError("--tick-rate must be 8..100 ms.")
            if not ROOM_NAME_RE.fullmatch(args.room_name):
                raise ValueError("--room-name must be 1..31 ASCII letters, digits, _, -, or .")

            args.playlist_entries = parse_playlist(args.playlist)
            args.game = infer_game(
                args.game,
                args.mode,
                demo=args.demo,
                episode=args.episode,
                episode_gobs=args.episode_gobs,
                playlist=args.playlist_entries,
                personalities=args.personalities,
            )

            ep = args.episode
            lvl = args.map
            if not ep and args.playlist_entries:
                ep = args.playlist_entries[0][0]
            if not lvl and args.playlist_entries and (not ep or ep.casefold() == args.playlist_entries[0][0].casefold()):
                lvl = args.playlist_entries[0][1]
            if ep and ep.lower().endswith((".gob", ".goo")):
                ep = ep[:-4]
            if not ep and args.episode_gobs:
                ep = args.episode_gobs[0].stem
            def_ep, def_map = default_episode_and_map(args.game, args.mode, args.data if args.data.is_dir() else None,
                                                      demo=args.demo)
            ep = ep or def_ep
            if not EPISODE_RE.fullmatch(ep):
                raise ValueError(f"Invalid --episode: {ep!r}.")
            if not lvl:
                lvl = DEFAULT_MAPS.get(ep.casefold())
            if not lvl and args.episode_gobs:
                for arch in args.episode_gobs:
                    if arch.stem.casefold() == ep.casefold() and arch.is_file():
                        lvl = archive_default_map(arch)
                        break
            lvl = lvl or def_map
            if not MAP_RE.fullmatch(lvl):
                raise ValueError(f"Invalid --map: {lvl!r} (expected *.jkl).")
            args.episode = ep
            args.map = lvl[:-4] + ".jkl"
            args.seat_list = parse_seats(args.seats, host_seat=args.host_seat, max_players=args.max_players)
            args.mode_settings = compute_mode_settings(
                args.game,
                args.mode,
                episode=args.episode,
                score_limit=args.score_limit,
                time_limit=args.time_limit,
                cycle_maps=args.cycle_maps,
                playlist=args.playlist_entries,
                max_rank=args.max_rank,
                multi_flags=parsed_flags,
            )
            active_seats = [args.host_seat] + args.seat_list
        else:
            if args.room_id is None and not args.room_name:
                raise ValueError("join requires --room-id or --room-name.")
            if args.room_id is not None and not 0 < args.room_id < 10**9:
                raise ValueError("--room-id must be a positive integer < 1e9.")
            if args.room_name is not None:
                if not 1 <= len(args.room_name) <= 31 or any(not 32 <= ord(c) <= 126 for c in args.room_name):
                    raise ValueError("--room-name must be 1..31 printable ASCII characters.")
            args.playlist_entries = []
            args.game = infer_game(
                None if args.game == "auto" else args.game,
                args.mode,
                demo=args.demo,
                episode_gobs=args.episode_gobs,
                personalities=args.personalities,
            )
            if args.sabers_only and args.mode in (*CTF_MODES, "ktfy"):
                raise ValueError("--sabers-only cannot replace a CTF or KTFY objective mode.")
            eff_mode = args.mode
            if args.sabers_only and args.game == "jk1" and not eff_mode.endswith("-sabers"):
                eff_mode = "nf-sabers" if eff_mode.startswith("nf-") else "ff-sabers"
            elif args.sabers_only and args.game == "mots":
                eff_mode = "sabers"
            args.seat_list = parse_seats(args.seats)
            args.mode_settings = compute_mode_settings(
                args.game,
                eff_mode,
                max_rank=args.max_rank,
                multi_flags=parsed_flags,
            )
            active_seats = list(args.seat_list)

        if args.gameplay_mod in ("manowar2", "manowar3"):
            _manowar_settings(args, active_seats)
        if args.personalities:
            if args.game != "mots":
                raise ValueError("--personalities requires --game mots.")
            personality_map(args.personalities, active_seats)
        if args.seat_teams:
            if not args.mode_settings.teams:
                raise ValueError("--seat-teams requires a team/CTF mode.")
            seat_team_map(args.seat_teams, active_seats)
        if args.sbx_styles:
            extra = [s for s in args.sbx_styles if s not in active_seats]
            if extra:
                raise ValueError("--sbx-styles seats not in this run: " + ", ".join(extra))
        if args.saber_colors:
            extra = [s for s in args.saber_colors if s not in active_seats]
            if extra:
                raise ValueError("--saber-colors seats not in this run: " + ", ".join(extra))

        args.mod_gobs = parse_mod_gobs(args.mod_gobs)
        args.mod_mount = gameplay_mount(args) if args.gameplay_mod else resolve_mod_mount(
            model_gob=args.model_gob,
            mod_pack=args.mod_pack,
            mod_dir=args.mod_dir,
            mod_gobs=args.mod_gobs,
            mod_name=args.mod_name,
            data_dir=args.data if args.data.is_dir() else None,
            game=args.game,
        )
        if args.mandalorian_red and "redmandot.3do" not in args.mod_mount.gob_models:
            raise ValueError("--mandalorian-red requires a Manowar pack containing redmandot.3do.")
    except ValueError as exc:
        parser.error(str(exc))
    return args


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = validate_args(parser.parse_args(argv), parser)
    try:
        code, _ = launch(args)
        return code
    except (OSError, ValueError, RuntimeError) as exc:
        print("JKZone bot launcher: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
