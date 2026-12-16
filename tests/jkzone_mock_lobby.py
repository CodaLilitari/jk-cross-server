#!/usr/bin/env python3
"""Faithful local aiohttp JKZone mock lobby + spectator feed + demo-files HTTP server.

Mirrors jediknight.zone's exact wire protocol for zero-network local E2E testing
with both native OpenJKDF2-MotS-Fixes (`stdComm_JKZone`) and JKWeb WASM bots:

- WS `/relay?net=2[&pw=1]`:
    hello, list [<game>], host <entryHex> [pw], update <entryHex>,
    join <room> [pw], welcome <id> <entryHex>, leave, bye, ping -> pong,
    signal <to> <b64>, turn / ice -> ice W10=, lobby links pw spect feed,
    feed -> feed <room> <token>, seat <room> <id> <key>,
    rejoin / rehost, watch / spectate / spectators,
    binary relay ([u32 LE from][u32 LE to][payload]), host-leave room close.
- WS `/feed/<room>?up=<token>`:
    accepts binary chunks (kind 0 live packets, kind 1/2 JKF1 keyframes),
    validates JKF1 JSON header and `{"v":1,"end":true}` trailer, records stats,
    and forwards control commands (`key`, `say <msg>`, `mod <fp>`, `map <name> <fp>`)
    triggered via HTTP `/_test/feed_cmd`.
- HTTP `GET/HEAD /levels/demo/<file>`:
    serves verified LucasArts 1997 MP demo GOB files (`jk1mpdem.b7bab76a6552.gob`,
    `res1demo.9708ac558b00.gob`) from `--demo-dir`.
- HTTP `PUT /feed/<room>/mod/<fp>/<part>?up=<token>` & `POST /feed/<room>/upload?up=<token>`:
    accepts custom map/mod block uploads and records receipts.
- HTTP `GET /_test/stats` & `POST /_test/feed_cmd`:
    test inspection and spectator command injection endpoints.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import contextlib
from dataclasses import dataclass, field
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import signal
import struct
import sys
import time
import unicodedata
from typing import Any

from aiohttp import WSMsgType, web

DEFAULT_DEMO_DIR = Path("/root/adjoin-mega-runs/jkzone-live-demo-bespin/demo-data")

DEMO_EPISODE_FILENAME = "jk1mpdem.b7bab76a6552.gob"
DEMO_EPISODE_SHA256 = "b7bab76a6552fed1f5e7fe120625dafb037f21b4645f05914326974fa966bc92"
DEMO_EPISODE_SIZE = 674061

DEMO_RES_FILENAME = "res1demo.9708ac558b00.gob"
DEMO_RES_SHA256 = "9708ac558b00e76bc4e0dc2e663cc9e867b32bc1b283499734fad0982f8e852e"
DEMO_RES_SIZE = 31326451

DEMO_FILE_SPECS: dict[str, dict[str, Any]] = {
    DEMO_EPISODE_FILENAME: {
        "rel_candidates": ("episode/jk1mpdem.gob", "jk1mpdem.gob"),
        "sha256": DEMO_EPISODE_SHA256,
        "size": DEMO_EPISODE_SIZE,
    },
    "jk1mpdem.gob": {
        "rel_candidates": ("episode/jk1mpdem.gob", "jk1mpdem.gob"),
        "sha256": DEMO_EPISODE_SHA256,
        "size": DEMO_EPISODE_SIZE,
    },
    DEMO_RES_FILENAME: {
        "rel_candidates": ("resource/res1demo.gob", "res1demo.gob"),
        "sha256": DEMO_RES_SHA256,
        "size": DEMO_RES_SIZE,
    },
    "res1demo.gob": {
        "rel_candidates": ("resource/res1demo.gob", "res1demo.gob"),
        "sha256": DEMO_RES_SHA256,
        "size": DEMO_RES_SIZE,
    },
}

ENTRY_BYTES = 240
ENTRY_HEX = ENTRY_BYTES * 2
MAX_ENTRY_HEX = 4096
MAX_SIGNAL_B64 = 32768
MAX_UPLOAD_BYTES = 16 * 1024 * 1024
FIRST_PEER_ID = 2
LAST_PEER_ID = 64
PW_AT = 152
PW_UNITS = 32
FLAGS_AT = 216
SESSIONFLAG_PASSWORD = 0x400
SPECT_MIN_DELAY_S = 30
SPECT_MAX_DELAY_S = 300
SPECT_DELAY_S = 30
GAMES = ("jk1", "mots")
ICE_EMPTY_B64 = base64.b64encode(b"[]").decode("ascii")  # "W10="
LOBBY_CAPS = "lobby links pw spect feed"

HEX_RE = re.compile(r"^[0-9a-fA-F]+$")
B64_RE = re.compile(r"^[A-Za-z0-9+/]+={0,2}$")
KEY_RE = re.compile(r"^[0-9a-f]{32}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
NET_RE = re.compile(r"^[0-9]{1,3}$")
PW_HEX_RE = re.compile(r"^(?:[0-9a-fA-F]{4}){1,31}$")
PART_RE = re.compile(r"^(?:info|[0-9]{1,6})$")
HIDDEN_RE = re.compile("[\u0000-\u001f\u007f-\u009f\u00ad\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff]")


def valid_entry(text: str) -> bool:
    return bool(text) and len(text) <= MAX_ENTRY_HEX and len(text) % 2 == 0 and HEX_RE.match(text) is not None


def valid_password_hex(text: str) -> bool:
    if PW_HEX_RE.fullmatch(text) is None:
        return False
    return "0000" not in (text[i:i + 4] for i in range(0, len(text), 4))


def normalize_password_hex(text: str) -> str:
    """Accept UTF-16LE hex (wire format) or plain text (test convenience)."""
    if not text:
        return ""
    if valid_password_hex(text):
        return text.lower()
    raw = text[:31].encode("utf-16-le")
    return raw.hex()


def entry_password(entry: str) -> str:
    if len(entry) < ENTRY_HEX:
        return ""
    units: list[str] = []
    for i in range(PW_UNITS - 1):
        at = (PW_AT + i * 2) * 2
        unit = entry[at:at + 4].lower()
        if unit == "0000":
            break
        units.append(unit)
    return "".join(units)


def strip_entry(entry: str, box: bool | None = None) -> str:
    if len(entry) < ENTRY_HEX:
        return entry
    out = entry[:PW_AT * 2] + ("0" * (PW_UNITS * 4)) + entry[(PW_AT + PW_UNITS * 2) * 2:]
    if box is not None:
        at = (FLAGS_AT + 1) * 2
        bit = SESSIONFLAG_PASSWORD >> 8
        was = int(out[at:at + 2], 16)
        out = out[:at] + f"{(was | bit if box else was & ~bit):02x}" + out[at + 2:]
    return out


def clean_text(text: str, limit: int) -> str:
    return HIDDEN_RE.sub("", text).strip()[:limit].strip()


def c_string(data: bytes) -> str:
    data = data.split(b"\0", 1)[0]
    return "".join(chr(b) if 0x20 <= b < 0x7F else "?" for b in data)


def mod_name_from_tail(tail: str) -> str:
    if not tail:
        return ""
    try:
        raw = bytes.fromhex(tail[:len(tail) // 2 * 2])
    except ValueError:
        return ""
    if len(raw) < 7 or raw[:5] != b"JKMD\x02":
        return ""
    flags = raw[5]
    name_len = raw[6]
    at = 7 + (32 if flags & 1 else 0) + (16 if flags & 2 else 0)
    name = c_string(raw[at:at + name_len]) if flags & 1 else ""
    if flags & 2:
        return f"{name}, Remastered pack" if name else "Remastered pack"
    return name


def read_entry(entry: str) -> dict[str, Any]:
    """Decode jkMultiEntry (240 bytes) + optional JKMD tail; fallback for compact test entries."""
    if len(entry) < ENTRY_HEX:
        return {"max": 10, "name": "", "episode": "", "map": "", "locked": False, "mod": "", "flags": 0, "rank": 0}
    raw = bytes.fromhex(entry[:ENTRY_HEX])
    max_players = struct.unpack_from("<i", raw, 16)[0]
    server = raw[24:88].decode("utf-16-le", "replace").split("\0", 1)[0]
    multi_flags = struct.unpack_from("<I", raw, 228)[0]
    max_rank = struct.unpack_from("<i", raw, 236)[0]
    return {
        "max": max_players if 0 < max_players <= LAST_PEER_ID else 0,
        "name": clean_text(server, 32),
        "episode": c_string(raw[88:120]),
        "map": c_string(raw[120:152]),
        "locked": raw[152:154] != b"\0\0",
        "mod": mod_name_from_tail(entry[ENTRY_HEX:]),
        "flags": multi_flags,
        "rank": max_rank,
    }


def make_entry_hex(
    name: str,
    episode: str = "JK1MP",
    level: str = "m10.jkl",
    *,
    max_players: int = 10,
    multi_flags: int = 0x80,
    max_rank: int = 8,
    password: str = "",
    tick_rate_ms: int = 16,
    tail_hex: str = "",
) -> str:
    """Build a valid 240-byte jkMultiEntry hex string (+ optional JKMD tail) for testing."""
    buf = bytearray(ENTRY_BYTES)
    struct.pack_into("<i", buf, 16, max_players)
    enc_name = name[:31].encode("utf-16-le")
    buf[24:24 + len(enc_name)] = enc_name
    enc_ep = episode[:31].encode("ascii")
    buf[88:88 + len(enc_ep)] = enc_ep
    enc_map = level[:31].encode("ascii")
    buf[120:120 + len(enc_map)] = enc_map
    session_flags = 0
    if password:
        enc_pw = password[:31].encode("utf-16-le")
        buf[PW_AT:PW_AT + len(enc_pw)] = enc_pw
        session_flags |= SESSIONFLAG_PASSWORD
    struct.pack_into("<I", buf, FLAGS_AT, session_flags)
    struct.pack_into("<I", buf, 224, 10)  # field_E0 == 10 (standard JK/MotS version tag)
    struct.pack_into("<I", buf, 228, multi_flags)
    struct.pack_into("<I", buf, 232, tick_rate_ms)
    struct.pack_into("<i", buf, 236, max_rank)
    return buf.hex() + tail_hex


def is_demo_episode(episode: str) -> bool:
    return episode.casefold().removesuffix(".gob") == "jk1mpdem"


def guess_game(episode: str) -> str:
    return "mots" if episode.casefold().startswith("jkm") else "jk1"


def decode_player_name(b64: str) -> str | None:
    if len(b64) > 128 or not B64_RE.match(b64):
        return None
    try:
        raw = base64.b64decode(b64, validate=True)
    except ValueError:
        return None
    return clean_text(raw.decode("utf-8", "replace"), 15)


def sort_key(name: str) -> tuple[str, str]:
    return unicodedata.normalize("NFKD", name).casefold(), name


def parse_feed_chunk(data: bytes) -> dict[str, Any]:
    """Decode a JKZone/WSRelay binary spectator feed chunk: `[kind:u8][u16 LE len][payload]...`."""
    if not data:
        raise ValueError("Empty feed chunk.")
    kind = data[0]
    if kind not in (0, 1, 2):
        raise ValueError(f"Unsupported feed chunk kind: {kind}")
    records: list[bytes] = []
    at = 1
    total = len(data)
    while at < total:
        if at + 2 > total:
            raise ValueError(f"Truncated record length at offset {at}.")
        (rec_len,) = struct.unpack_from("<H", data, at)
        at += 2
        if at + rec_len > total:
            raise ValueError(f"Truncated record payload at offset {at} (need {rec_len}, have {total - at}).")
        records.append(data[at:at + rec_len])
        at += rec_len
    return {"kind": kind, "records": records, "bytes": total}


def parse_jkf1_record(payload: bytes) -> dict[str, Any] | None:
    """Parse a `JKF1{...}` keyframe header or end marker record, or return None if not JKF1."""
    if not payload.startswith(b"JKF1"):
        return None
    try:
        obj = json.loads(payload[4:].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Malformed JKF1 JSON: {exc}") from exc
    if not isinstance(obj, dict) or obj.get("v") != 1:
        raise ValueError(f"Invalid JKF1 record version/type: {obj!r}")
    return obj


def _find_casefold_rel(root: Path, rel: str) -> Path | None:
    cur = root
    for part in rel.split("/"):
        if not cur.is_dir():
            return None
        match = next((p for p in cur.iterdir() if p.name.casefold() == part.casefold()), None)
        if match is None:
            return None
        cur = match
    return cur if cur.is_file() else None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(eq=False)
class RelayConn:
    ws: web.WebSocketResponse
    net: int = 0
    pw: bool = False
    room: LobbyRoom | None = None
    seat_id: int = 0
    name: str | None = None
    game: str = ""
    watch: bool = False
    spect: int = 0


@dataclass
class Seat:
    key: str = field(default_factory=lambda: secrets.token_hex(16))
    until: float | None = None
    name: str | None = None
    game: str = ""
    net: int = 0
    expire_task: asyncio.Task | None = None


@dataclass(eq=False)
class FeedUploader:
    ws: web.WebSocketResponse
    room_id: int
    seat_id: int
    token: str
    in_keyframe: bool = False


@dataclass
class FeedStats:
    connections: int = 0
    chunks: int = 0
    kind0_chunks: int = 0
    kind1_chunks: int = 0
    kind2_chunks: int = 0
    live_packets: int = 0
    keyframes: int = 0
    complete_keyframes: int = 0
    keyframe_packets: int = 0
    invalid_chunks: int = 0
    bytes: int = 0
    last_header: dict[str, Any] | None = None
    headers: list[dict[str, Any]] = field(default_factory=list)
    end_markers: int = 0
    errors: list[str] = field(default_factory=list)
    commands_sent: list[str] = field(default_factory=list)
    uploads: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class LobbyRoom:
    id: int
    host: RelayConn | None
    entry: str
    pw_salt: bytes | None = None
    pw_mac: bytes | None = None
    peers: dict[int, RelayConn] = field(default_factory=dict)
    seats: dict[int, Seat] = field(default_factory=lambda: {1: Seat()})
    spect: tuple[bool, int] | None = None
    feed_tokens: dict[str, int] = field(default_factory=dict)  # token -> seat_id
    seat_feed_tokens: dict[int, str] = field(default_factory=dict)  # seat_id -> token
    feed_uploaders: list[FeedUploader] = field(default_factory=list)
    feed_viewers: list[web.WebSocketResponse] = field(default_factory=list)
    feed_stats: FeedStats = field(default_factory=FeedStats)
    binary_packets_relayed: int = 0
    binary_bytes_relayed: int = 0
    signals_relayed: int = 0

    @property
    def has_password(self) -> bool:
        return self.pw_mac is not None

    def spect_on(self, locked: bool) -> bool:
        return self.spect[0] if self.spect is not None else not locked

    def net(self) -> int:
        if self.host is not None:
            return self.host.net
        return self.seats[1].net if 1 in self.seats else 0

    def seated(self) -> list[tuple[int, RelayConn | None, Seat | None]]:
        held = [(i, None, s) for i, s in self.seats.items() if s.until is not None]
        live: list[tuple[int, RelayConn | None, Seat | None]] = []
        if self.host is not None:
            live.append((1, self.host, self.seats.get(1)))
        for i, conn in self.peers.items():
            live.append((i, conn, self.seats.get(i)))
        return sorted(live + held, key=lambda item: item[0])

    def token_for_seat(self, seat_id: int) -> str:
        tok = self.seat_feed_tokens.get(seat_id)
        if not tok:
            tok = secrets.token_hex(16)
            self.seat_feed_tokens[seat_id] = tok
            self.feed_tokens[tok] = seat_id
        return tok


class JKZoneMockLobby:
    """In-process or standalone local JKZone lobby + spectator feed + demo file server."""

    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 0,
        demo_dir: Path | str | None = DEFAULT_DEMO_DIR,
        verify_demo_sha: bool = True,
        hold_seconds: float = 0.0,
        ice_on_connect: bool = True,
    ) -> None:
        self.host = host
        self._requested_port = port
        self.port: int = 0
        self.demo_dir = Path(demo_dir) if demo_dir is not None else None
        self.verify_demo_sha = verify_demo_sha
        self.hold_seconds = max(0.0, float(hold_seconds))
        self.ice_on_connect = ice_on_connect

        self._pw_key = secrets.token_bytes(32)
        self._next_room = 1
        self._rooms: dict[int, LobbyRoom] = {}
        self._archived_feeds: dict[int, FeedStats] = {}
        self._conns: set[RelayConn] = set()
        self._last_status: str | None = None
        self._demo_sha_cache: dict[tuple[str, int, int], str] = {}
        self._demo_downloads: list[dict[str, Any]] = []
        self._uploads: list[dict[str, Any]] = []
        self._upload_blobs: dict[tuple[int, str, str], bytes] = {}
        self._total_connections = 0
        self._rooms_opened = 0
        self._total_binary_packets = 0
        self._total_binary_bytes = 0
        self._total_signals = 0

        self._runner: web.AppRunner | None = None
        self._site: web.TCPSite | None = None

    @property
    def http_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    @property
    def relay_url(self) -> str:
        return f"ws://{self.host}:{self.port}/relay"

    def build_app(self) -> web.Application:
        app = web.Application(client_max_size=MAX_UPLOAD_BYTES)
        app.router.add_get("/relay", self.handle_relay_ws)
        app.router.add_get("/feed/{room}", self.handle_feed_ws)
        app.router.add_post("/feed/{room}/upload", self.handle_feed_upload)
        app.router.add_put("/feed/{room}/mod/{fp}/{part}", self.handle_feed_mod_put)
        app.router.add_post("/feed/{room}/mod/{fp}/{part}", self.handle_feed_mod_put)
        app.router.add_get("/feed/{room}/mod/{fp}/{part}", self.handle_feed_mod_get)
        app.router.add_get("/levels/demo/{filename}", self.handle_demo_file)
        app.router.add_post("/summary", self.handle_summary)
        app.router.add_get("/_test/stats", self.handle_test_stats)
        app.router.add_post("/_test/feed_cmd", self.handle_test_feed_cmd)
        return app

    async def start(self) -> "JKZoneMockLobby":
        app = self.build_app()
        self._runner = web.AppRunner(app, access_log=None, shutdown_timeout=1.0)
        await self._runner.setup()
        self._site = web.TCPSite(self._runner, self.host, self._requested_port)
        await self._site.start()
        self.port = int(self._runner.addresses[0][1])
        return self

    async def stop(self) -> None:
        # Cancel any pending hold-expiry tasks and close open sockets cleanly.
        for room in list(self._rooms.values()):
            for seat in room.seats.values():
                if seat.expire_task and not seat.expire_task.done():
                    seat.expire_task.cancel()
            for uploader in list(room.feed_uploaders):
                with contextlib.suppress(Exception):
                    await uploader.ws.close(code=1000, message=b"shutdown")
            for viewer in list(room.feed_viewers):
                with contextlib.suppress(Exception):
                    await viewer.ws.close(code=1000, message=b"shutdown")
        for conn in list(self._conns):
            with contextlib.suppress(Exception):
                await conn.ws.close(code=1000, message=b"shutdown")
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None
            self._site = None

    async def __aenter__(self) -> "JKZoneMockLobby":
        return await self.start()

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.stop()

    # ---- Password & entry helpers ----

    def _mac(self, salt: bytes, pw_hex: str) -> bytes:
        return hmac.new(self._pw_key, salt + bytes.fromhex(pw_hex), hashlib.sha256).digest()

    def _set_room_entry(self, room: LobbyRoom, entry_hex: str, explicit_pw: str = "") -> None:
        pw_hex = normalize_password_hex(explicit_pw) if explicit_pw else entry_password(entry_hex)
        if not pw_hex:
            room.pw_salt = None
            room.pw_mac = None
        else:
            if room.pw_salt is None or room.pw_mac is None or not hmac.compare_digest(self._mac(room.pw_salt, pw_hex), room.pw_mac):
                salt = secrets.token_bytes(16)
                room.pw_salt = salt
                room.pw_mac = self._mac(salt, pw_hex)
        room.entry = strip_entry(entry_hex, room.has_password)

    def _listed_entry(self, room: LobbyRoom, conn: RelayConn) -> str:
        return strip_entry(room.entry, room.has_password)

    def _password_matches(self, room: LobbyRoom, pw_arg: str) -> bool:
        if not room.has_password:
            return True
        if not pw_arg or room.pw_salt is None or room.pw_mac is None:
            return False
        pw_hex = normalize_password_hex(pw_arg)
        if not pw_hex:
            return False
        return hmac.compare_digest(self._mac(room.pw_salt, pw_hex), room.pw_mac)

    # ---- Outbound WS helpers ----

    @staticmethod
    async def _send_text(ws: web.WebSocketResponse, text: str) -> bool:
        if ws.closed:
            return False
        try:
            await ws.send_str(text)
            return True
        except Exception:
            return False

    @staticmethod
    async def _send_bytes(ws: web.WebSocketResponse, payload: bytes) -> bool:
        if ws.closed:
            return False
        try:
            await ws.send_bytes(payload)
            return True
        except Exception:
            return False

    # ---- Status broadcasts for watch clients ----

    def _build_status_line(self) -> str:
        waiting = [c for c in self._conns if c.room is None and c.name is not None]
        lobby = sorted((c.name for c in waiting if c.name is not None), key=sort_key)
        by_game = {
            g: {
                "online": 0,
                "lobby": sorted((c.name for c in waiting if c.game == g and c.name is not None), key=sort_key),
            }
            for g in GAMES
        }
        watching: dict[int, int] = {}
        for conn in self._conns:
            if conn.watch and conn.spect:
                watching[conn.spect] = watching.get(conn.spect, 0) + 1
        games: list[dict[str, Any]] = []
        online = len(lobby)
        for room in sorted(self._rooms.values(), key=lambda r: r.id):
            info = read_entry(room.entry)
            host = room.host or room.seats.get(1)
            names = [((c.name if c is not None else (s.name if s is not None else "")) or "")
                     for _, c, s in room.seated()]
            online += len(names)
            host_game = (host.game if host is not None else "") or guess_game(info["episode"])
            if host_game not in by_game:
                host_game = "jk1"
            by_game[host_game]["online"] += len(names)
            locked = bool(info["locked"] or room.has_password)
            spect = room.spect_on(locked)
            row: dict[str, Any] = {
                "id": room.id,
                "name": info["name"],
                "game": host_game,
                "map": info["map"],
                "episode": info["episode"],
                "mod": info["mod"],
                "locked": locked,
                "players": len(names),
                "max": info["max"],
                "names": names[:64],
                "net": room.net(),
                "spect": 1 if spect else 0,
            }
            if spect and watching.get(room.id):
                row["watching"] = watching[room.id]
            games.append(row)
        for g in by_game.values():
            g["online"] += len(g["lobby"])
            g["lobby"] = g["lobby"][:64]
        payload = json.dumps(
            {"online": online, "lobby": lobby[:64], "byGame": by_game, "games": games[:64]},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return "status " + base64.b64encode(payload.encode("utf-8")).decode("ascii")

    async def _broadcast_status(self, target: RelayConn | None = None) -> None:
        watchers = [c for c in self._conns if c.watch and not c.ws.closed]
        if not watchers:
            self._last_status = None
            return
        line = self._build_status_line()
        if target is not None and line == self._last_status:
            await self._send_text(target.ws, line)
            return
        if line == self._last_status:
            return
        self._last_status = line
        for w in watchers:
            await self._send_text(w.ws, line)

    # ---- Room lifecycle ----

    async def _end_room(self, room: LobbyRoom) -> None:
        if self._rooms.pop(room.id, None) is None:
            return
        self._archived_feeds[room.id] = room.feed_stats
        for seat in room.seats.values():
            if seat.expire_task and not seat.expire_task.done():
                seat.expire_task.cancel()
        peers = list(room.peers.values())
        room.peers.clear()
        room.host = None
        for peer in peers:
            peer.room = None
            peer.seat_id = 0
            await self._send_text(peer.ws, "host-left")
        for uploader in list(room.feed_uploaders):
            with contextlib.suppress(Exception):
                await uploader.ws.close(code=1000, message=b"room-closed")
        for viewer in list(room.feed_viewers):
            with contextlib.suppress(Exception):
                await viewer.ws.close(code=1000, message=b"room-closed")

    async def _leave_room(self, conn: RelayConn) -> None:
        room = conn.room
        if room is None:
            return
        seat_id = conn.seat_id
        conn.room = None
        conn.seat_id = 0
        if room.host is conn:
            await self._end_room(room)
            return
        if room.peers.get(seat_id) is conn:
            del room.peers[seat_id]
            seat = room.seats.pop(seat_id, None)
            if seat and seat.expire_task and not seat.expire_task.done():
                seat.expire_task.cancel()
            if room.host is not None:
                await self._send_text(room.host.ws, f"peer-left {seat_id}")

    async def _drop_conn(self, conn: RelayConn) -> None:
        room = conn.room
        if room is None or self.hold_seconds <= 0.0:
            await self._leave_room(conn)
            return
        seat = room.seats.get(conn.seat_id)
        if seat is None or conn is not (room.host if conn.seat_id == 1 else room.peers.get(conn.seat_id)):
            await self._leave_room(conn)
            return
        seat_id = conn.seat_id
        seat.until = time.monotonic() + self.hold_seconds
        seat.name = conn.name
        seat.game = conn.game
        seat.net = conn.net
        conn.room = None
        conn.seat_id = 0
        if seat_id == 1:
            room.host = None
            for peer in list(room.peers.values()):
                await self._send_text(peer.ws, "host-lost")
        else:
            room.peers.pop(seat_id, None)
            if room.host is not None:
                await self._send_text(room.host.ws, f"peer-lost {seat_id}")

        async def expire() -> None:
            await asyncio.sleep(self.hold_seconds)
            if self._rooms.get(room.id) is not room or room.seats.get(seat_id) is not seat or seat.until is None:
                return
            if seat_id == 1:
                await self._end_room(room)
            else:
                room.seats.pop(seat_id, None)
                if room.host is not None:
                    await self._send_text(room.host.ws, f"peer-left {seat_id}")
            await self._broadcast_status()

        seat.expire_task = asyncio.create_task(expire())

    async def _take_seat(self, conn: RelayConn, room_id: int, seat_id: int, key: str, entry: str | None) -> None:
        room = self._rooms.get(room_id)
        seat = room.seats.get(seat_id) if room is not None else None
        if room is None or seat is None or not hmac.compare_digest(seat.key, key) or (seat_id == 1) != (entry is not None):
            await self._send_text(conn.ws, "error no-seat")
            return
        old = room.host if seat_id == 1 else room.peers.get(seat_id)
        if old is not conn:
            await self._leave_room(conn)
            if old is not None:
                old.room = None
                old.seat_id = 0
                with contextlib.suppress(Exception):
                    await old.ws.close(code=4001, message=b"replaced")
        was_held = seat.until is not None
        seat.until = None
        if seat.expire_task and not seat.expire_task.done():
            seat.expire_task.cancel()
            seat.expire_task = None
        if seat_id == 1:
            room.host = conn
            if entry:
                self._set_room_entry(room, entry)
        else:
            room.peers[seat_id] = conn
        conn.room = room
        conn.seat_id = seat_id
        if seat_id == 1:
            await self._send_text(conn.ws, f"rehosted {room.id}")
            if was_held:
                for peer in list(room.peers.values()):
                    await self._send_text(peer.ws, "host-back")
        else:
            await self._send_text(conn.ws, f"rejoined {room.id} {seat_id}")
            if was_held and room.host is not None:
                await self._send_text(room.host.ws, f"peer-back {seat_id}")
        await self._broadcast_status()

    # ---- Relay WS handler ----

    async def handle_relay_ws(self, request: web.Request) -> web.WebSocketResponse:
        net_raw = request.query.get("net", "")
        net = int(net_raw) if NET_RE.match(net_raw) else 0
        pw_flag = request.query.get("pw", "") == "1"

        ws = web.WebSocketResponse(max_msg_size=65536)
        await ws.prepare(request)
        conn = RelayConn(ws=ws, net=net, pw=pw_flag)
        self._conns.add(conn)
        self._total_connections += 1

        if self.ice_on_connect:
            await self._send_text(ws, f"ice {ICE_EMPTY_B64}")
        await self._send_text(ws, LOBBY_CAPS)

        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    should_close = await self._on_relay_text(conn, msg.data)
                    if should_close:
                        await ws.close(code=1000, message=b"bye")
                        break
                elif msg.type == WSMsgType.BINARY:
                    await self._on_relay_binary(conn, msg.data)
                elif msg.type in (WSMsgType.ERROR, WSMsgType.CLOSE):
                    break
        finally:
            await self._drop_conn(conn)
            self._conns.discard(conn)
            await self._broadcast_status()
        return ws

    async def _on_relay_text(self, conn: RelayConn, line: str) -> bool:
        parts = line.strip().split()
        if not parts:
            return False
        op, args = parts[0], parts[1:]

        if op == "ping":
            await self._send_text(conn.ws, "pong")
            return False

        if op == "hello":
            if len(args) >= 1 and args[0] in GAMES:
                conn.game = args[0]
                if len(args) >= 2:
                    decoded = decode_player_name(args[1])
                    if decoded is not None:
                        conn.name = decoded
                elif conn.name is None:
                    conn.name = ""
                await self._broadcast_status()
            else:
                await self._send_text(conn.ws, "error bad-request")
            return False

        if op == "list":
            want = args[0] if args and args[0] in GAMES else None
            entries = []
            for room in sorted(self._rooms.values(), key=lambda r: r.id):
                if room.host is None:
                    continue
                if room.net() != conn.net:
                    continue
                host_game = room.host.game or guess_game(read_entry(room.entry)["episode"])
                if want and host_game and host_game != want:
                    continue
                entries.append(f"{room.id} {len(room.seated())} {self._listed_entry(room, conn)}")
            reply = " ".join(["list"] + entries)
            await self._send_text(conn.ws, reply)
            return False

        if op == "host" and len(args) in (1, 2) and valid_entry(args[0]):
            await self._leave_room(conn)
            room = LobbyRoom(id=self._next_room, host=conn, entry="")
            self._set_room_entry(room, args[0], explicit_pw=args[1] if len(args) == 2 else "")
            self._next_room += 1
            self._rooms_opened += 1
            self._rooms[room.id] = room
            conn.room = room
            conn.seat_id = 1
            await self._send_text(conn.ws, f"hosted {room.id}")
            await self._send_text(conn.ws, f"seat {room.id} 1 {room.seats[1].key}")
            await self._broadcast_status()
            return False

        if op == "update" and len(args) == 1 and valid_entry(args[0]):
            room = conn.room
            if room is not None and room.host is conn:
                self._set_room_entry(room, args[0])
                await self._broadcast_status()
            return False

        if op == "join" and len(args) in (1, 2) and args[0].isdigit():
            await self._leave_room(conn)
            room = self._rooms.get(int(args[0]))
            if room is None or room.host is None:
                await self._send_text(conn.ws, "error no-room")
            elif room.net() != conn.net:
                msg = "error version newer" if room.net() > conn.net else "error version older"
                await self._send_text(conn.ws, msg)
            elif room.has_password and not self._password_matches(room, args[1] if len(args) == 2 else ""):
                await self._send_text(conn.ws, "error password")
            else:
                peer_id = next(
                    (i for i in range(FIRST_PEER_ID, LAST_PEER_ID + 1) if i not in room.peers and i not in room.seats),
                    None,
                )
                if peer_id is None:
                    await self._send_text(conn.ws, "error full")
                else:
                    room.peers[peer_id] = conn
                    room.seats[peer_id] = Seat()
                    conn.room = room
                    conn.seat_id = peer_id
                    await self._send_text(room.host.ws, f"peer-joined {peer_id}")
                    await self._send_text(conn.ws, f"seat {room.id} {peer_id} {room.seats[peer_id].key}")
            await self._broadcast_status()
            return False

        if op == "welcome" and len(args) == 2 and args[0].isdigit() and valid_entry(args[1]):
            room = conn.room
            if room is not None and room.host is conn:
                peer = room.peers.get(int(args[0]))
                if peer is not None:
                    await self._send_text(peer.ws, f"welcome {args[0]} {strip_entry(args[1])}")
            return False

        if op == "signal" and len(args) == 2 and args[0].isdigit() and len(args[1]) <= MAX_SIGNAL_B64 and B64_RE.match(args[1]):
            room = conn.room
            to_id = int(args[0])
            if room is not None and conn is (room.host if conn.seat_id == 1 else room.peers.get(conn.seat_id)):
                target = room.host if to_id == 1 else room.peers.get(to_id)
                if target is not None and target is not conn:
                    room.signals_relayed += 1
                    self._total_signals += 1
                    await self._send_text(target.ws, f"signal {conn.seat_id} {args[1]}")
            return False

        if op in ("turn", "ice") and not args:
            await self._send_text(conn.ws, f"ice {ICE_EMPTY_B64}")
            return False

        if op == "feed" and not args:
            room = conn.room
            if room is None or conn.seat_id <= 0:
                await self._send_text(conn.ws, "feed off")
            else:
                token = room.token_for_seat(conn.seat_id)
                await self._send_text(conn.ws, f"feed {room.id} {token}")
            return False

        if op == "rejoin" and len(args) == 3 and args[0].isdigit() and args[1].isdigit() and KEY_RE.match(args[2]):
            await self._take_seat(conn, int(args[0]), int(args[1]), args[2], None)
            return False

        if op == "rehost" and len(args) in (2, 3) and args[0].isdigit() and KEY_RE.match(args[1]) and (len(args) == 2 or valid_entry(args[2])):
            await self._take_seat(conn, int(args[0]), 1, args[1], args[2] if len(args) == 3 else "")
            return False

        if op == "leave":
            await self._leave_room(conn)
            await self._broadcast_status()
            return False

        if op == "bye":
            await self._leave_room(conn)
            await self._broadcast_status()
            return True

        if op == "watch" and not args:
            conn.watch = True
            await self._broadcast_status(target=conn)
            return False

        if op == "spectate" and len(args) == 1 and args[0].isdigit() and len(args[0]) <= 9 and conn.watch:
            room_id = int(args[0]) if int(args[0]) in self._rooms else 0
            if conn.spect != room_id:
                conn.spect = room_id
                await self._broadcast_status()
            return False

        if op == "spectators" and len(args) in (1, 2) and args[0] in ("on", "off") and (len(args) == 1 or (args[1].isdigit() and len(args[1]) <= 4)):
            room = conn.room
            if room is not None and room.host is conn:
                delay = int(args[1]) if len(args) == 2 else 0
                spect = (args[0] == "on", min(SPECT_MAX_DELAY_S, max(SPECT_MIN_DELAY_S, delay or SPECT_DELAY_S)))
                if spect != room.spect:
                    room.spect = spect
                    await self._broadcast_status()
            return False

        await self._send_text(conn.ws, "error bad-request")
        return False

    async def _on_relay_binary(self, conn: RelayConn, data: bytes) -> None:
        if len(data) < 8:
            return
        room = conn.room
        if room is None:
            return
        id_to = struct.unpack_from("<I", data, 4)[0]
        if room.host is conn:
            target = room.peers.get(id_to)
            payload = data
        else:
            target = room.host if id_to in (0, 1) else room.peers.get(id_to)
            payload = struct.pack("<I", conn.seat_id) + data[4:]
        if target is not None and target is not conn:
            if await self._send_bytes(target.ws, payload):
                room.binary_packets_relayed += 1
                room.binary_bytes_relayed += len(payload)
                self._total_binary_packets += 1
                self._total_binary_bytes += len(payload)

    # ---- Spectator Feed WS handler ----

    async def handle_feed_ws(self, request: web.Request) -> web.WebSocketResponse:
        room_str = request.match_info["room"]
        if not room_str.isdigit():
            raise web.HTTPBadRequest(text="Invalid room id.")
        room_id = int(room_str)
        room = self._rooms.get(room_id)
        if room is None:
            raise web.HTTPNotFound(text="Room not found.")

        up_token = request.query.get("up")
        if up_token is not None:
            seat_id = room.feed_tokens.get(up_token)
            if seat_id is None:
                raise web.HTTPForbidden(text="Invalid feed upload token.")
            ws = web.WebSocketResponse(max_msg_size=128 * 1024)
            await ws.prepare(request)
            uploader = FeedUploader(ws=ws, room_id=room_id, seat_id=seat_id, token=up_token)
            room.feed_uploaders.append(uploader)
            room.feed_stats.connections += 1
            try:
                async for msg in ws:
                    if msg.type == WSMsgType.BINARY:
                        self._record_feed_chunk(room, uploader, msg.data)
                        for viewer in list(room.feed_viewers):
                            await self._send_bytes(viewer, msg.data)
                    elif msg.type in (WSMsgType.ERROR, WSMsgType.CLOSE):
                        break
            finally:
                with contextlib.suppress(ValueError):
                    room.feed_uploaders.remove(uploader)
            return ws

        # Optional spectator viewer connection (no `?up=`).
        ws = web.WebSocketResponse(max_msg_size=65536)
        await ws.prepare(request)
        room.feed_viewers.append(ws)
        viewer_name = "Viewer"
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    text = msg.data.strip()
                    if text.startswith("name "):
                        viewer_name = clean_text(text[5:], 24) or "Viewer"
                    elif text.startswith("say "):
                        rest = text[4:]
                        if "\t" in rest:
                            who, body = rest.split("\t", 1)
                            who = clean_text(who, 24) or viewer_name
                        else:
                            who, body = viewer_name, rest
                        body = clean_text(body, 96)
                        if body:
                            await self.send_feed_command(room_id, f"say {who} (watching): {body}")
                    elif text == "key" or text.startswith("mod "):
                        await self.send_feed_command(room_id, text)
                elif msg.type in (WSMsgType.ERROR, WSMsgType.CLOSE):
                    break
        finally:
            with contextlib.suppress(ValueError):
                room.feed_viewers.remove(ws)
        return ws

    def _record_feed_chunk(self, room: LobbyRoom, uploader: FeedUploader, data: bytes) -> None:
        stats = room.feed_stats
        stats.chunks += 1
        stats.bytes += len(data)
        try:
            parsed = parse_feed_chunk(data)
        except ValueError as exc:
            stats.invalid_chunks += 1
            stats.errors.append(str(exc))
            return

        kind = parsed["kind"]
        records: list[bytes] = parsed["records"]
        if kind == 0:
            stats.kind0_chunks += 1
            stats.live_packets += len(records)
            return

        if kind == 1:
            stats.kind1_chunks += 1
            stats.keyframes += 1
            stats.keyframe_packets += len(records)
            if not records:
                stats.invalid_chunks += 1
                stats.errors.append("Keyframe kind=1 chunk had no records.")
                uploader.in_keyframe = False
                return
            try:
                header = parse_jkf1_record(records[0])
            except ValueError as exc:
                stats.invalid_chunks += 1
                stats.errors.append(str(exc))
                uploader.in_keyframe = False
                return
            if header is None or header.get("end") is True:
                stats.invalid_chunks += 1
                stats.errors.append("Keyframe kind=1 first record missing JKF1 header.")
                uploader.in_keyframe = False
                return
            stats.last_header = header
            stats.headers.append(header)
            uploader.in_keyframe = True
            if len(records) >= 2:
                self._check_keyframe_end(stats, uploader, records[-1])
            return

        # kind == 2: keyframe continuation
        stats.kind2_chunks += 1
        stats.keyframe_packets += len(records)
        if not uploader.in_keyframe:
            stats.invalid_chunks += 1
            stats.errors.append("Received kind=2 keyframe continuation outside active keyframe.")
            return
        if records:
            self._check_keyframe_end(stats, uploader, records[-1])

    @staticmethod
    def _check_keyframe_end(stats: FeedStats, uploader: FeedUploader, last_record: bytes) -> None:
        try:
            trailer = parse_jkf1_record(last_record)
        except ValueError as exc:
            stats.invalid_chunks += 1
            stats.errors.append(str(exc))
            return
        if trailer is not None and trailer.get("end") is True:
            stats.end_markers += 1
            stats.complete_keyframes += 1
            uploader.in_keyframe = False

    async def send_feed_command(self, room_id: int, cmd: str) -> int:
        room = self._rooms.get(room_id)
        if room is None:
            raise KeyError(f"Room {room_id} not found.")
        if cmd == "feed off":
            sent = 0
            for conn in ([room.host] if room.host else []) + list(room.peers.values()):
                if await self._send_text(conn.ws, "feed off"):
                    sent += 1
            room.feed_stats.commands_sent.append(cmd)
            return sent
        # Prefer host uploader (seat_id == 1) if present; fall back to all uploaders in the room.
        targets = [u for u in room.feed_uploaders if u.seat_id == 1 and not u.ws.closed]
        if not targets:
            targets = [u for u in room.feed_uploaders if not u.ws.closed]
        sent = 0
        for uploader in targets:
            if await self._send_text(uploader.ws, cmd):
                sent += 1
        if sent:
            room.feed_stats.commands_sent.append(cmd)
        return sent

    # ---- Feed HTTP upload endpoints ----

    def _authorize_upload(self, request: web.Request) -> tuple[LobbyRoom, int]:
        room_str = request.match_info["room"]
        if not room_str.isdigit():
            raise web.HTTPBadRequest(text="Invalid room id.")
        room = self._rooms.get(int(room_str))
        if room is None:
            raise web.HTTPNotFound(text="Room not found.")
        token = request.query.get("up", "")
        seat_id = room.feed_tokens.get(token)
        if seat_id is None:
            raise web.HTTPForbidden(text="Invalid upload token.")
        return room, seat_id

    async def handle_feed_upload(self, request: web.Request) -> web.Response:
        room, seat_id = self._authorize_upload(request)
        body = await request.read()
        fp = request.query.get("fp") or request.headers.get("X-Mod-Sha256") or ""
        part = request.query.get("part") or request.headers.get("X-Part") or "upload"
        digest = hashlib.sha256(body).hexdigest()
        receipt = {
            "room": room.id,
            "seat_id": seat_id,
            "method": request.method,
            "path": request.path,
            "fp": fp,
            "part": part,
            "bytes": len(body),
            "sha256": digest,
            "ts": round(time.time(), 3),
        }
        room.feed_stats.uploads.append(receipt)
        self._uploads.append(receipt)
        if fp:
            self._upload_blobs[(room.id, fp, part)] = body
        return web.json_response({"ok": True, "bytes": len(body), "sha256": digest})

    async def handle_feed_mod_put(self, request: web.Request) -> web.Response:
        room, seat_id = self._authorize_upload(request)
        fp = request.match_info["fp"].lower()
        part = request.match_info["part"]
        if not SHA256_RE.match(fp) or not PART_RE.match(part):
            raise web.HTTPBadRequest(text="Invalid fingerprint or part identifier.")
        body = await request.read()
        digest = hashlib.sha256(body).hexdigest()
        receipt = {
            "room": room.id,
            "seat_id": seat_id,
            "method": request.method,
            "path": request.path,
            "fp": fp,
            "part": part,
            "bytes": len(body),
            "sha256": digest,
            "ts": round(time.time(), 3),
        }
        room.feed_stats.uploads.append(receipt)
        self._uploads.append(receipt)
        self._upload_blobs[(room.id, fp, part)] = body
        return web.json_response({"ok": True, "bytes": len(body), "sha256": digest})

    async def handle_feed_mod_get(self, request: web.Request) -> web.Response:
        room_str = request.match_info["room"]
        if not room_str.isdigit():
            raise web.HTTPBadRequest(text="Invalid room id.")
        fp = request.match_info["fp"].lower()
        part = request.match_info["part"]
        blob = self._upload_blobs.get((int(room_str), fp, part))
        if blob is None:
            raise web.HTTPNotFound(text="Uploaded part not found.")
        return web.Response(body=blob, content_type="application/octet-stream")

    # ---- Demo GOB HTTP endpoint ----

    def _resolve_demo_file(self, filename: str) -> tuple[Path, str]:
        spec = DEMO_FILE_SPECS.get(filename)
        if spec is None or self.demo_dir is None:
            raise web.HTTPNotFound(text="Demo file not found.")
        found: Path | None = None
        for rel in spec["rel_candidates"]:
            found = _find_casefold_rel(self.demo_dir, rel)
            if found is not None:
                break
        if found is None:
            raise web.HTTPNotFound(text="Demo file missing in demo_dir.")
        st = found.stat()
        cache_key = (str(found), st.st_mtime_ns, st.st_size)
        digest = self._demo_sha_cache.get(cache_key)
        if digest is None:
            digest = _sha256_file(found)
            self._demo_sha_cache[cache_key] = digest
        if self.verify_demo_sha and digest != spec["sha256"]:
            raise web.HTTPInternalServerError(
                text=f"Demo file {filename} SHA-256 mismatch: got {digest}, expected {spec['sha256']}."
            )
        return found, digest

    async def handle_demo_file(self, request: web.Request) -> web.StreamResponse:
        filename = request.match_info["filename"]
        path, digest = self._resolve_demo_file(filename)
        size = path.stat().st_size
        headers = {
            "Content-Type": "application/octet-stream",
            "Cache-Control": "public, max-age=31536000, immutable",
            "X-Demo-Sha256": digest,
        }
        if request.method == "HEAD":
            headers["Content-Length"] = str(size)
            return web.Response(status=200, headers=headers)
        self._demo_downloads.append({
            "filename": filename,
            "path": str(path),
            "bytes": size,
            "sha256": digest,
            "ts": round(time.time(), 3),
        })
        return web.FileResponse(path, headers=headers)

    async def handle_summary(self, request: web.Request) -> web.Response:
        await request.read()
        return web.Response(status=204)

    # ---- Test inspection & control endpoints ----

    def stats_snapshot(self) -> dict[str, Any]:
        rooms_out: dict[str, Any] = {}
        feeds_out: dict[str, Any] = {}
        total_feed_bytes = 0
        total_feed_chunks = 0
        total_feed_keyframes = 0

        for room_id, fs in self._archived_feeds.items():
            feeds_out[str(room_id)] = self._feed_stats_dict(fs, connected=False, active_uploaders=0)
            total_feed_bytes += fs.bytes
            total_feed_chunks += fs.chunks
            total_feed_keyframes += fs.complete_keyframes

        for room in sorted(self._rooms.values(), key=lambda r: r.id):
            info = read_entry(room.entry)
            host = room.host or room.seats.get(1)
            names = [((c.name if c is not None else (s.name if s is not None else "")) or "")
                     for _, c, s in room.seated()]
            host_game = (host.game if host is not None else "") or guess_game(info["episode"])
            active_up = sum(1 for u in room.feed_uploaders if not u.ws.closed)
            rooms_out[str(room.id)] = {
                "id": room.id,
                "name": info["name"],
                "game": host_game,
                "episode": info["episode"],
                "map": info["map"],
                "mod": info["mod"],
                "locked": bool(info["locked"] or room.has_password),
                "max": info["max"],
                "players": len(names),
                "peer_ids": [i for i, _, _ in room.seated()],
                "names": names,
                "net": room.net(),
                "flags": info["flags"],
                "rank": info["rank"],
                "entry_hex": room.entry,
                "is_demo": is_demo_episode(info["episode"]),
                "feed_token": room.seat_feed_tokens.get(1),
                "feed_connected": active_up > 0,
                "feed_connections": room.feed_stats.connections,
                "binary_packets_relayed": room.binary_packets_relayed,
                "binary_bytes_relayed": room.binary_bytes_relayed,
                "signals_relayed": room.signals_relayed,
            }
            feeds_out[str(room.id)] = self._feed_stats_dict(
                room.feed_stats, connected=active_up > 0, active_uploaders=active_up
            )
            total_feed_bytes += room.feed_stats.bytes
            total_feed_chunks += room.feed_stats.chunks
            total_feed_keyframes += room.feed_stats.complete_keyframes

        return {
            "rooms": rooms_out,
            "feeds": feeds_out,
            "demo_downloads": list(self._demo_downloads),
            "uploads": list(self._uploads),
            "totals": {
                "connections": self._total_connections,
                "active_connections": len(self._conns),
                "rooms_opened": self._rooms_opened,
                "active_rooms": len(self._rooms),
                "binary_packets_relayed": self._total_binary_packets,
                "binary_bytes_relayed": self._total_binary_bytes,
                "signals_relayed": self._total_signals,
                "feed_bytes": total_feed_bytes,
                "feed_chunks": total_feed_chunks,
                "feed_keyframes": total_feed_keyframes,
            },
        }

    @staticmethod
    def _feed_stats_dict(fs: FeedStats, *, connected: bool, active_uploaders: int) -> dict[str, Any]:
        return {
            "connected": connected,
            "active_uploaders": active_uploaders,
            "connections": fs.connections,
            "chunks": fs.chunks,
            "kind0_chunks": fs.kind0_chunks,
            "kind1_chunks": fs.kind1_chunks,
            "kind2_chunks": fs.kind2_chunks,
            "live_packets": fs.live_packets,
            "keyframes": fs.keyframes,
            "complete_keyframes": fs.complete_keyframes,
            "keyframe_packets": fs.keyframe_packets,
            "invalid_chunks": fs.invalid_chunks,
            "bytes": fs.bytes,
            "last_header": fs.last_header,
            "headers": list(fs.headers),
            "end_markers": fs.end_markers,
            "errors": list(fs.errors),
            "commands_sent": list(fs.commands_sent),
            "uploads": list(fs.uploads),
        }

    async def handle_test_stats(self, request: web.Request) -> web.Response:
        return web.json_response(self.stats_snapshot())

    async def handle_test_feed_cmd(self, request: web.Request) -> web.Response:
        room_id: int | None = None
        cmd: str | None = None
        if request.content_length:
            try:
                body = await request.json()
            except ValueError as exc:
                raise web.HTTPBadRequest(text=f"Invalid JSON: {exc}") from exc
            if not isinstance(body, dict):
                raise web.HTTPBadRequest(text="Expected JSON object.")
            if "room" in body and body["room"] is not None:
                if not isinstance(body["room"], int):
                    raise web.HTTPBadRequest(text="room must be an integer.")
                room_id = body["room"]
            cmd = body.get("cmd")
        if room_id is None and "room" in request.query:
            if not request.query["room"].isdigit():
                raise web.HTTPBadRequest(text="room query parameter must be an integer.")
            room_id = int(request.query["room"])
        if cmd is None:
            cmd = request.query.get("cmd")
        if not isinstance(cmd, str) or not cmd.strip():
            raise web.HTTPBadRequest(text="Missing cmd.")
        cmd = cmd.strip()
        if room_id is None:
            active_rooms = [r.id for r in self._rooms.values() if r.feed_uploaders]
            if len(active_rooms) == 1:
                room_id = active_rooms[0]
            elif len(self._rooms) == 1:
                room_id = next(iter(self._rooms))
            else:
                raise web.HTTPBadRequest(text="Specify room when zero or multiple rooms are active.")
        if room_id not in self._rooms:
            raise web.HTTPNotFound(text=f"Room {room_id} not found.")
        sent = await self.send_feed_command(room_id, cmd)
        return web.json_response({"ok": sent > 0, "room": room_id, "cmd": cmd, "sent_to": sent},
                                 status=200 if sent > 0 else 404)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--demo-dir", type=Path, default=DEFAULT_DEMO_DIR,
                        help="Directory containing episode/jk1mpdem.gob and resource/res1demo.gob.")
    parser.add_argument("--no-verify-demo-sha", action="store_true",
                        help="Skip SHA-256 verification for synthetic demo GOB test fixtures.")
    parser.add_argument("--hold", type=float, default=0.0,
                        help="Seconds to hold dropped seats before closing (default 0 for instant cleanup).")
    parser.add_argument("--ready-file", type=Path, default=None,
                        help="Optional path where readiness JSON is written atomically once listening.")
    return parser


async def _serve_cli(args: argparse.Namespace) -> None:
    lobby = JKZoneMockLobby(
        host=args.host,
        port=args.port,
        demo_dir=args.demo_dir,
        verify_demo_sha=not args.no_verify_demo_sha,
        hold_seconds=args.hold,
    )
    await lobby.start()
    info = {
        "ready": True,
        "host": lobby.host,
        "port": lobby.port,
        "http_url": lobby.http_url,
        "relay_url": lobby.relay_url,
        "demo_dir": str(lobby.demo_dir) if lobby.demo_dir else None,
    }
    if args.ready_file is not None:
        tmp = args.ready_file.with_suffix(args.ready_file.suffix + ".tmp")
        tmp.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
        tmp.replace(args.ready_file)
    print(json.dumps(info), flush=True)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, stop_event.set)
    try:
        await stop_event.wait()
    finally:
        await lobby.stop()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        asyncio.run(_serve_cli(args))
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
