"""Private four-seat JKWeb arena: same-origin relay, WASM files and companion exchange."""
from __future__ import annotations

import argparse
import asyncio
import base64
import binascii
import contextlib
import hmac
import hashlib
import sqlite3
import http.server
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import signal
import socket
import stat
import struct
import sys
import threading
import time

from bots.navigation_memory import NavigationMemory, memory_root, parse_observation, web_navigation_rules
from aiohttp import ClientSession, ClientTimeout, WSMsgType, web
from bots.run import load_profiles
from bots.settings import (DEFAULT_FORCE_STYLE, GAMES, assign_personalities, default_elite,
                           personality_index, resolve_mots_skin)
from bots.companion import ACK, HEADER, KINDS, LILY_COMMANDS, LILY_EVENTS, UINT_MAX, Hub, create_private_directory
from web_bots.mods import ModMount, parse_mod_gobs, resolve_mod_mount

HERE = Path(__file__).resolve().parent
ASSETS = ("resource/Res1hi.gob", "resource/Res2.gob", "resource/jk_.cd", "episode/JK1MP.gob")
ARENA_MODES = ("ff-guns", "ff-sabers", "nf-guns", "nf-sabers")
CTF_MODES = ("ctf", "nf-ctf")
# Mysteries of the Sith only: Personalities class mode and Kill the Fool with the Ysalamiri.
MOTS_MODES = ("personalities", "ktfy")
MODES = ARENA_MODES + CTF_MODES + MOTS_MODES
# Canonical MotS VFS names (InstallHelper under -motsCompat) for retail .GOO files.
MOTS_EPISODES = {"jkm_mp": "JKM_MP.goo", "jkm_kfy": "JKM_KFY.goo", "jkm_saber": "JKM_SABER.goo", "jkm": "JKM.goo"}
JK_CD_MARKER = struct.pack("<I", 0x3B426929)
HIT_RULES = ("classic", "hit-what-you-see")
NF_SABER_ENTRY_HELP = "Try a predictive secondary saber swing against compatible Hit what you see peers in no-Force saber play."
SEATS = {
    "lily": ("Bot_Lilitari", "ky.3do", "ky.snd", "dark"),
    "boba": ("Bot_BobaFett", "kyh4.3do", "kybobafett.snd", "dark"),
    "jan": ("Bot_JanOrs", "kya10.3do", "kyfemale.snd", "light"),
    "yun": ("Bot_Yun", "kya18.3do", "kyyun.snd", "light"),
}
# Named visitors wear ordinary retail models on unmodified WSRelay hosts.
ROOM_PLAYERS = {
    **SEATS,
    "red": ("Bot_Red", "kyh4.3do", "kybobafett.snd", "dark"),
    "lilivane": ("Bot_Lilivane", "kya9.3do", "kyfemale.snd", "dark"),
    "biddy": ("Bot_BiddyBlas", "ky.3do", "ky.snd", "light"),
    "t800": ("Bot_T800Hybrid", "kyi14.3do", "kybossk.snd", "dark"),
    "crownbraid": ("Bot_CrownBraid", "kya10.3do", "kyfemale.snd", "light"),
    # MotS class specialists (bots/profiles.json); JK1 rooms keep these stock JK1 bodies,
    # MotS rooms wear each profile's models.dat skin (see seat_mots_character).
    "mara": ("Bot_MaraJade", "kya10.3do", "kyfemale.snd", "light"),
    "dark_mara": ("Bot_DarkMara", "kya9.3do", "kyfemale.snd", "dark"),
    "luke": ("Bot_Luke", "ky.3do", "ky.snd", "light"),
    "vader": ("Bot_Vader", "kye6.3do", "ky.snd", "dark"),
    "bossk": ("Bot_Bossk", "kyi14.3do", "kybossk.snd", "dark"),
    "ig88": ("Bot_IG88", "kyc5.3do", "ky.snd", "dark"),
    "greedo": ("Bot_Greedo", "kya17.3do", "kygreedo.snd", "dark"),
    "scout_trooper": ("Bot_ScoutTrp", "kym13.3do", "kytrooper.snd", "dark"),
    "tie_pilot": ("Bot_TIEPilot", "kym13.3do", "kytrooper.snd", "dark"),
    "cyborg_scout": ("Bot_Cyborg", "kyb3.3do", "ky.snd", "dark"),
    "imp_commando": ("Bot_Commando", "kya11.3do", "kytrooper.snd", "dark"),
    "stormtrooper": ("Bot_Trooper", "kym13.3do", "kytrooper.snd", "dark"),
    "rebel_cmdr": ("Bot_RebelCmdr", "kyl8.3do", "ky.snd", "light"),
    "imp_admiral": ("Bot_Admiral", "kyg7.3do", "ky.snd", "dark"),
    "emperors_hand": ("Bot_EmperorsHnd", "kya10.3do", "kyfemale.snd", "light"),
    "lord_vader": ("Bot_LordVader", "kye6.3do", "ky.snd", "dark"),
}
PROFILE_ALIASES = {"boba": "boba_fett", "jan": "jan_ors"}
# Character models in a roster GOB (a JK -path mod such as RedRosterPhoto, the
# owner's private files): each seat wears its own body when the GOB carries it,
# and keeps its stock Kyle variant otherwise.
ROSTER_MODELS = {
    # Model, optional custom voice, stock voice used by older skin packs.
    "lily": ("dlil.3do", "dlil.snd", "ky.snd"),
    "lilivane": ("lvane.3do", "lvvoice.snd", "kyfemale.snd"),
    "biddy": ("biddybl.3do", "biddybl.snd", "ky.snd"),
    "t800": ("t800hy4.3do", "t8voice.snd", "ky.snd"),
    "red": ("redmando.3do", None, "kyfemale.snd"),
    "crownbraid": ("redmandoh.3do", None, "kyfemale.snd"),
}
# Browser-only characters supplement the native roster's existing dialogue.
VISITOR_LINES = {
    "red": ("Helmet sealed.", "Mark cleared.", "Updating the range card.", "I've got eyes on the approach."),
    "lilivane": ("I'll take the other stair.", "There was your opening.", "I know that step now.", "Listen for the lift."),
    "biddy": ("I call the high ground!", "That's one for Biddy!", "Ow. Round two?", "Who put the lift way over there?"),
    "t800": {
        "spawn": (
            "Visual acquisition online.",
            "Cyberdyne Systems Model 101. Combat chassis active.",
            "Threat matrix initialized. Acquiring primary targets.",
            "Power cells nominal. Resuming tactical sweep.",
            "HUD overlay calibrated. No friendly signatures registered.",
        ),
        "kill": (
            "Target assessment complete.",
            "Hostile terminated. Zero probability of recovery.",
            "Ballistic intercept confirmed. Advancing to next sector.",
            "Hasta la vista. Threat removed from grid.",
            "Armor penetration optimal. Logging neutralization.",
        ),
        "death": (
            "Reinitializing.",
            "Alternate power routing engaged. I will be back.",
            "Chassis damage critical. Rerouting servo control.",
            "Intercept vector logged for next engagement cycle.",
            "Diagnostic complete. Updating evasion parameters.",
        ),
        "ambient": (
            "Scanning approaches.",
            "Infrared sweep clear. Monitoring lift acoustics.",
            "Calculating projectile lead across sector junctions.",
            "Endoskeleton integrity nominal. Munitions indexed.",
            "Tracking footsteps through bulkhead resonance.",
        ),
    },
    "crownbraid": ("My watch begins.", "Clean strike.", "A lesson paid for.", "Hold the crossing."),
}


def persona_tsv(ident, profiles):
    key = PROFILE_ALIASES.get(ident, ident)
    if profiles and key in profiles:
        taunts = profiles[key]["taunts"]
        rows = ((event, line) for event, lines in taunts.items() for line in lines)
    elif ident in VISITOR_LINES:
        entry = VISITOR_LINES[ident]
        if isinstance(entry, dict):
            rows = ((event, line) for event, lines in entry.items() for line in lines)
        else:
            rows = zip(("spawn", "kill", "death", "ambient"), entry)
    else:
        profile = profiles[key]
        rows = ((event, line) for event, lines in profile["taunts"].items() for line in lines)
    return "".join(f"{event}\t{line}\n" for event, line in rows)


SABER_COLORS = ("red", "green", "yellow", "blue", "orange", "purple", "dred", "lblue", "dpurple", "silver")
SBX_STYLE_RE = re.compile(r"^[a-z0-9_-]{1,31}$")
CANON_SABERS = {"yun": "yellow", "emperors_hand": "purple", "lord_vader": "dred"}
TACTICS_MEMFS_PATH = "/jk1/persist/red_tactics_v3_elite.txt"
MOTS_TACTICS_MEMFS_PATH = "/mots/persist/red_tactics_v3_elite.txt"
MAX_TACTICS_MODEL_BYTES = 65536
MAX_CHUNK, MAX_CAPTURE = 8*1024*1024, 512*1024*1024
CAPTURE_IDLE_SECONDS = 10.


def validate_tactics_model(path):
    """Validate a RED_TACTICS_V2/V3 weights file (regular non-empty file <= 64 KB, no NUL bytes)."""
    p = Path(path)
    try:
        st = p.stat()
    except OSError as exc:
        raise ValueError("Supply a readable regular --tactics-model weights file.") from exc
    if not stat.S_ISREG(st.st_mode) or not 0 < st.st_size <= MAX_TACTICS_MODEL_BYTES:
        raise ValueError(f"--tactics-model must be a regular file of 1..{MAX_TACTICS_MODEL_BYTES} bytes.")
    raw = p.read_bytes()
    if not 0 < len(raw) <= MAX_TACTICS_MODEL_BYTES or b"\x00" in raw:
        raise ValueError(f"--tactics-model must be 1..{MAX_TACTICS_MODEL_BYTES} non-NUL bytes.")
    return p.resolve(), hashlib.sha256(raw).hexdigest()


def seat_saber_color(ident, red_sabers=("lily",), saber_colors=None):
    """Saber color for a seat: explicit saber_colors map first, then red_sabers, then canon, else green."""
    if saber_colors and ident in saber_colors:
        color = saber_colors[ident]
        if color not in SABER_COLORS:
            raise ValueError(f"Unknown saber color {color!r}; choose from {', '.join(SABER_COLORS)}.")
        return color
    if ident in red_sabers:
        return "red"
    return CANON_SABERS.get(ident, "green")


def parse_saber_colors(text):
    """Parse ``seat=color,...`` overrides validated against ROOM_PLAYERS and SABER_COLORS."""
    items = [x.strip() for x in str(text).split(",") if x.strip()]
    if not items:
        raise argparse.ArgumentTypeError("Give seat=color pairs, e.g. lily=red,emperors_hand=purple.")
    result = {}
    for item in items:
        if "=" not in item:
            raise argparse.ArgumentTypeError(f"--saber-colors entry {item!r} must be seat=color.")
        seat, color = (x.strip() for x in item.split("=", 1))
        color = color.casefold()
        if seat not in ROOM_PLAYERS:
            raise argparse.ArgumentTypeError(f"--saber-colors: unknown seat {seat!r}.")
        if color not in SABER_COLORS:
            raise argparse.ArgumentTypeError(
                f"--saber-colors: unknown color {color!r} (choose from {', '.join(SABER_COLORS)})."
            )
        if seat in result:
            raise argparse.ArgumentTypeError(f"--saber-colors: {seat!r} appears twice.")
        result[seat] = color
    return result


def seat_sbx_style(ident, sbx_style=None, sbx_styles=None):
    """Per-seat SBX stance/style override: explicit sbx_styles map first, else global sbx_style, else None."""
    if sbx_styles and ident in sbx_styles:
        style = str(sbx_styles[ident]).strip().casefold()
        if not SBX_STYLE_RE.match(style):
            raise ValueError(f"Invalid SBX style {style!r} for seat {ident!r}.")
        return style
    return sbx_style


def parse_sbx_styles(text):
    """Parse ``seat=style,...`` SBX overrides validated against ROOM_PLAYERS and safe style tokens."""
    items = [x.strip() for x in str(text).split(",") if x.strip()]
    if not items:
        raise argparse.ArgumentTypeError("Give seat=style pairs, e.g. lily=dual-reverse,t800=single-jerec.")
    result = {}
    for item in items:
        if "=" not in item:
            raise argparse.ArgumentTypeError(f"--sbx-styles entry {item!r} must be seat=style.")
        seat, style = (x.strip() for x in item.split("=", 1))
        style = style.casefold()
        if seat not in ROOM_PLAYERS:
            raise argparse.ArgumentTypeError(f"--sbx-styles: unknown seat {seat!r}.")
        if not SBX_STYLE_RE.match(style):
            raise argparse.ArgumentTypeError(
                f"--sbx-styles: invalid style {style!r} (1..31 ASCII letters, digits, underscores, or hyphens)."
            )
        if seat in result:
            raise argparse.ArgumentTypeError(f"--sbx-styles: {seat!r} appears twice.")
        result[seat] = style
    return result


TEAM_ALIASES = {"1": "1", "red": "1", "2": "2", "gold": "2"}


def normalize_team(value) -> str:
    """'1' (Red) or '2' (Gold) from a team number or colour name."""
    key = str(value if value is not None else "").strip().casefold()
    if key not in TEAM_ALIASES:
        raise ValueError("Team must be 1 (red) or 2 (gold).")
    return TEAM_ALIASES[key]


def parse_seat_teams(text):
    """Parse ``seat=team,...`` or a positional ``1,2,1,2`` / ``red,gold,...`` list."""
    items = [x.strip() for x in str(text).split(",") if x.strip()]
    if not items:
        raise argparse.ArgumentTypeError("Give seat=team pairs (e.g. lily=1,t800=2) or a team list.")
    for item in items:
        try:
            normalize_team(item.split("=", 1)[-1])
        except ValueError as exc:
            raise argparse.ArgumentTypeError(str(exc)) from None
    return items


def seat_team_map(items, roster) -> dict[str, str]:
    """seat -> '1'|'2' from parse_seat_teams() items against an ordered seat roster."""
    roster = tuple(roster)
    pairs = all("=" in item for item in items)
    if not pairs and any("=" in item for item in items):
        raise ValueError("--seat-teams: use either seat=team pairs or a plain team list, not both.")
    if pairs:
        result = {}
        for item in items:
            seat, team = (x.strip() for x in item.split("=", 1))
            if seat not in roster:
                raise ValueError(f"--seat-teams: {seat} is not one of this run's seats.")
            if seat in result:
                raise ValueError(f"--seat-teams: {seat} appears twice.")
            result[seat] = normalize_team(team)
        return result
    if len(items) > len(roster):
        raise ValueError("--seat-teams lists more teams than this run has seats.")
    return {seat: normalize_team(team) for seat, team in zip(roster, items)}


def assign_seat_teams(roster, overrides=None) -> dict[str, str]:
    """Balanced Red ('1') / Gold ('2') assignment across an ordered seat roster.

    With no overrides, alternates '1', '2', '1', '2' (index % 2 == 0 -> '1',
    index % 2 == 1 -> '2') so four seats form a balanced 2v2 match. Explicit
    seat overrides win first; any remaining seats fill the smaller team.
    """
    roster = tuple(roster)
    overrides = overrides or {}
    if not isinstance(overrides, dict):
        raise ValueError("seat_teams must map seat ids to teams.")
    result, counts = {}, {"1": 0, "2": 0}
    for seat, raw in overrides.items():
        if seat not in ROOM_PLAYERS:
            raise ValueError(f"Unknown seat {seat!r} in seat_teams.")
        team = normalize_team(raw)
        if seat in roster:
            result[seat] = team
            counts[team] += 1
    for seat in roster:
        if seat not in result:
            choice = "1" if counts["1"] <= counts["2"] else "2"
            result[seat] = choice
            counts[choice] += 1
    return result


def private_json(path, data):
    with os.fdopen(os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def game_file(root, relative):
    path = Path(root).resolve()
    for part in relative.split("/"):
        hits = [p for p in path.iterdir() if p.name.casefold() == part.casefold()]
        if len(hits) != 1:
            raise ValueError(f"Expected one installed {relative}.")
        path = hits[0]
    if not path.is_file():
        raise ValueError(f"Expected a game file for {relative}.")
    return path


def optional_game_file(root, relative):
    """game_file, or None when the (case-insensitive) file is absent."""
    try:
        return game_file(root, relative)
    except (ValueError, OSError):
        return None


def mots_assets(data):
    """(VFS path, local file) pairs for a MotS seat, discovered case-insensitively.

    Retail installs ship JKMRES.GOO / JKMSNDLO.GOO / JKM_MP.GOO in upper case;
    the engine opens its canonical names under /mots. A missing jk_.cd marker
    maps to None, which the host replaces with the standard 4-byte marker.
    """
    assets = [("/mots/resource/Jkmres.goo", game_file(data, "resource/JKMRES.GOO"))]
    for name in ("JKMsndLO.goo", "JKMsnd.goo"):
        sound = optional_game_file(data, "resource/" + name)
        if sound:
            assets.append(("/mots/resource/" + name, sound))
            break
    else:
        raise ValueError("Expected one installed resource/JKMsndLO.goo or resource/JKMsnd.goo.")
    assets.append(("/mots/resource/jk_.cd", optional_game_file(data, "resource/jk_.cd")))
    assets.append(("/mots/episode/JKM_MP.goo", game_file(data, "episode/JKM_MP.goo")))
    for stem in ("jkm_kfy", "jkm_saber"):
        found = optional_game_file(data, "episode/" + MOTS_EPISODES[stem])
        if found:
            assets.append(("/mots/episode/" + MOTS_EPISODES[stem], found))
    return assets


def mots_episode_name(path):
    """Canonical /mots/episode basename for a local episode archive."""
    stem = Path(path).stem
    return MOTS_EPISODES.get(stem.casefold(), stem + ".goo")


def mots_behavior(mode):
    """/mots/bot-behavior.cfg seed, matching the engine's own WebBotStartup policy."""
    return (f"version=1\nsabers_only={int(mode in ('ff-sabers', 'nf-sabers'))}\nfists_peace=0\n"
            f"force_enabled={int(not mode.startswith('nf-'))}\n")


def seat_personalities(seats, mode, overrides=None, profiles=None):
    """seat -> jedi|bounty|scout|soldier in MotS Personalities rooms, else auto.

    Personalities mode (or KTFY with an explicit --personalities map) uses each
    seat's override, then its specialist profile class, then a balanced rotation.
    """
    seats = tuple(seats)
    if not (mode == "personalities" or (mode == "ktfy" and overrides is not None)):
        return dict.fromkeys(seats, "auto")
    profiles = load_profiles(mots=True) if profiles is None else profiles
    preferred = {ident: profiles.get(PROFILE_ALIASES.get(ident, ident), {}).get("mots_personality", "auto")
                 for ident in seats}
    return assign_personalities(seats, overrides=overrides or {}, preferred=preferred)


def seat_mots_character(ident, personality="auto", profiles=None, *, teams=False, team=0, gob_files=frozenset()):
    """(name, model, sound, side) for MotS: custom companion body if mounted, else models.dat."""
    name, model, _, side = ROOM_PLAYERS[ident]
    body = ROSTER_MODELS.get(ident)
    if not teams and body and gob_files:
        mounted = {f.casefold() for f in gob_files}
        if body[0].casefold() in mounted:
            custom_model, custom_voice, stock_voice = body
            mots_stock = "mj.snd" if stock_voice == "kyfemale.snd" else stock_voice
            sound = custom_voice if custom_voice and custom_voice.casefold() in mounted else mots_stock
            return name, custom_model, sound, side
    profiles = load_profiles(mots=True) if profiles is None else profiles
    profile = profiles.get(PROFILE_ALIASES.get(ident, ident), {})
    skin, sound = resolve_mots_skin(ident, model, personality_index(personality) or 1,
                                    teams=teams, team=team, preferred=profile.get("mots_skin"))
    return name, skin, sound, side


def gob_names(path):
    """Lower-case entry names of a GOB (JK's resource archive), from its index only."""
    with open(path, "rb") as f:
        magic, _version, offset = struct.unpack("<4sII", f.read(12))
        if magic != b"GOB ":
            raise ValueError("Not a GOB archive.")
        f.seek(offset)
        count, = struct.unpack("<I", f.read(4))
        if count > 100000:
            raise ValueError("GOB index is implausibly large.")
        names = set()
        for _ in range(count):
            entry = f.read(136)
            if len(entry) != 136:
                raise ValueError("GOB index is truncated.")
            names.add(entry[8:].split(b"\0")[0].decode("latin1").replace("/", "\\").casefold())
    return names


def seat_character(ident, gob_files=frozenset()):
    """(name, model, sound, side) for a seat; a roster body applies when the mod GOB has it."""
    name, model, sound, side = ROOM_PLAYERS[ident]
    body = ROSTER_MODELS.get(ident)
    if body and body[0] in gob_files:
        model, custom_voice, stock_voice = body
        sound = custom_voice if custom_voice in gob_files else stock_voice
    return name, model, sound, side


def browser_pair():
    # AF_UNIX datagrams are unavailable on native Windows. Connected local UDP
    # endpoints preserve atomic record boundaries and filter unrelated peers.
    if os.name != "nt":
        return socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
    a = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        b = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            a.bind(("127.0.0.1",0))
            b.bind(("127.0.0.1",0))
            a.connect(b.getsockname())
            b.connect(a.getsockname())
            return a,b
        except BaseException:
            b.close()
            raise
    except BaseException:
        a.close()
        raise


def child_relay(path):
    # Import the pinned author's relay unchanged; restrict its HTTP handler to
    # the socket upgrade so even its private listener has no file-serving root.
    bootstrap = sys.stdin.buffer.readline(66)
    if not re.fullmatch(rb"[0-9a-f]{64}\n", bootstrap):
        raise RuntimeError("Private relay requires its supervisor bootstrap.")
    proxy_proof = bootstrap[:-1].decode("ascii")
    m = runpy.run_path(str(path))
    class RelayOnly(m["Handler"]):
        def do_GET(self):
            if self.path.partition("?")[0] != "/relay" or self.headers.get("Upgrade","").lower() != "websocket":
                self.send_error(404)
                return
            proof = self.headers.get_all("X-JK-Relay-Proof", [])
            if len(proof) != 1 or not proof[0].isascii() or not hmac.compare_digest(proof[0], proxy_proof):
                self.send_error(403)
                return
            self.handle_websocket()

        def do_POST(self):
            self.send_error(404)

        def log_message(self, *args):
            pass

    RelayOnly.ice = m["IceConfig"]([], [], None, None, None, 3600)
    RelayOnly.relay = m["Relay"](m["HOLD_S"], RelayOnly.ice, "host", None)
    with http.server.ThreadingHTTPServer(("127.0.0.1",0), RelayOnly) as server:
        def stop_with_parent():
            sys.stdin.buffer.read(1)
            server.shutdown()
        threading.Thread(target=stop_with_parent, daemon=True).start()
        print(server.server_port, flush=True)
        server.serve_forever()


class Host:
    def __init__(self, data, engine, runtime, room, model, chat, mode="ff-guns", *, adaptive_lily=False, external=None,
                 hosted=None, red_sabers=("lily",), saber_colors=None, taunts=True, private_duels=False, learn_navigation=True,
                 practice_rate=None, hit_rules=None, nf_saber_entry=False, joiner_no_render=False,
                 tactics_model=None, score_limit=0, cycle_maps=False, game=None, personalities=None, seat_teams=None,
                 mod_pack=None, mod_dir=None, mod_gobs=None, mod_name=None, mod_mount=None,
                 sbx=None, sbx_style=None, sbx_styles=None):
        room_spec = external or hosted
        game = game or getattr(room_spec, "game", None) or "jk1"
        if game not in GAMES:
            raise ValueError("Unknown game. Choose jk1 or mots.")
        if mode not in MODES:
            raise ValueError("Unknown arena mode. Choose one of " + ", ".join(MODES) + ".")
        if mode in MOTS_MODES and game != "mots":
            raise ValueError("Personalities and KTFY modes need a Mysteries of the Sith (mots) room.")
        if mode in CTF_MODES and game != "jk1":
            raise ValueError("CTF modes (ctf, nf-ctf) need a Jedi Knight (jk1) room.")
        if seat_teams is not None and mode not in CTF_MODES:
            raise ValueError("seat_teams requires ctf or nf-ctf mode.")
        self.game = game
        if external and hosted:
            raise ValueError("A seat either joins a listed room or hosts one.")
        if hit_rules is not None and (external or hit_rules not in HIT_RULES):
            raise ValueError("Only a host can select Classic or Hit what you see.")
        if type(score_limit) is not int or not 0 <= score_limit <= 999:
            raise ValueError("score_limit must be an integer 0..999.")
        eff_score_limit = score_limit if score_limit else (getattr(hosted, "score_limit", 0) if hosted else 0)
        if type(eff_score_limit) is not int or not 0 <= eff_score_limit <= 999:
            raise ValueError("score_limit must be an integer 0..999.")
        eff_cycle_maps = bool(cycle_maps or (getattr(hosted, "cycle_maps", False) if hosted else False))
        if external and (eff_score_limit or eff_cycle_maps):
            raise ValueError("Only a host can select score_limit or cycle_maps.")
        self.hit_rules = None if external else hit_rules or "classic"
        self.score_limit = eff_score_limit
        self.cycle_maps = eff_cycle_maps
        self.nf_saber_entry = nf_saber_entry
        self.joiner_no_render = bool(joiner_no_render)
        self.mode = mode
        self.external = external
        self.taunts = taunts
        self.private_duels = private_duels
        self.profiles = load_profiles(mots=True) if taunts or game == "mots" else {}
        # PR4: one seat that hosts an ordinary WSRelay room on a chosen relay
        # (web_bots.headless host). Other players join it by its lobby ID.
        self.hosted = hosted
        seat_ids = (external.seat,) if external else (hosted.seat,) if hosted else tuple(SEATS)
        if not isinstance(room,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,31}",room) or room != room.strip():
            raise ValueError("Room must be 1..31 ASCII letters, digits, underscores or hyphens.")
        self.room, self.engine, self.runtime = room, Path(engine), Path(runtime)
        if game == "mots":
            self.assets = mots_assets(data)
            if room_spec and room_spec.episode_file:
                path = "/mots/episode/" + mots_episode_name(room_spec.episode_file)
                if all(path.casefold() != vfs.casefold() for vfs, _ in self.assets):
                    self.assets.append((path, room_spec.episode_file))
        else:
            self.assets = [("/jk1/"+name, game_file(data,name)) for name in ASSETS]
            ctf = optional_game_file(data, "episode/JK1CTF.gob")
            if ctf is not None:
                self.assets.append(("/jk1/episode/JK1CTF.gob", ctf))
            if room_spec and room_spec.episode_file:
                episode_stem = (getattr(room_spec, "episode", "") or room_spec.episode_file.stem)
                if episode_stem.lower().endswith((".gob", ".goo")):
                    episode_stem = episode_stem[:-4]
                path = f"/jk1/episode/{episode_stem}.gob"
                if all(path.casefold() != vfs.casefold() for vfs, _ in self.assets):
                    self.assets.append((path, room_spec.episode_file))
        self.personalities = (seat_personalities(seat_ids, mode, personalities, self.profiles)
                              if game == "mots" else {})
        self.seat_teams = assign_seat_teams(seat_ids, seat_teams) if mode in CTF_MODES else {}
        if mod_mount is not None:
            if any(x is not None for x in (model, mod_pack, mod_dir, mod_gobs, mod_name)):
                raise ValueError("Pass either mod_mount or individual mod source options, not both.")
            if not isinstance(mod_mount, ModMount):
                raise ValueError("mod_mount must be a resolved ModMount.")
            mount = mod_mount
        else:
            mount = resolve_mod_mount(
                model_gob=model,
                mod_pack=mod_pack,
                mod_dir=mod_dir,
                mod_gobs=parse_mod_gobs(mod_gobs) if mod_gobs is not None else None,
                mod_name=mod_name,
                data_dir=data,
                game=game,
            )
        self.mod_mount = mount
        self.mod_pack_file = mount.pack_file if mount else None
        self.model = mount is not None
        self.gob_models = mount.gob_models if mount else frozenset()
        sbx_val = sbx if sbx is not None else os.environ.get("JK_BOT_SBX")
        if sbx_val is not None:
            sbx_key = str(sbx_val).strip().casefold()
            sbx_map = {"auto": "auto", "on": "1", "1": "1", "off": "0", "0": "0"}
            if sbx_key not in sbx_map:
                raise ValueError("sbx must be auto, on/1, or off/0.")
            sbx_val = sbx_map[sbx_key]
        self.sbx = sbx_val
        style_val = sbx_style if sbx_style is not None else os.environ.get("JK_BOT_SBX_STYLE")
        if style_val is not None:
            style_val = str(style_val).strip().casefold()
            if not SBX_STYLE_RE.match(style_val):
                raise ValueError("sbx_style must be 1..31 ASCII letters, digits, underscores, or hyphens.")
        self.sbx_style = style_val
        self.sbx_styles = {}
        if sbx_styles is not None:
            if not isinstance(sbx_styles, dict):
                raise ValueError("sbx_styles must map seat ids to SBX style tokens.")
            for seat_key, style_token in sbx_styles.items():
                token = str(style_token).strip().casefold()
                if seat_key not in ROOM_PLAYERS or not SBX_STYLE_RE.match(token):
                    raise ValueError(f"Invalid sbx_styles entry {seat_key}={style_token}.")
                self.sbx_styles[seat_key] = token
        self.is_sbx = bool(self.sbx == "1" or (self.sbx != "0" and self.mod_mount is not None and self.mod_mount.is_sbx))
        self.red_sabers = frozenset(red_sabers)
        self.saber_colors = {}
        if saber_colors is not None:
            if not isinstance(saber_colors, dict):
                raise ValueError("saber_colors must map seat ids to saber colors.")
            for seat_key, color in saber_colors.items():
                if seat_key not in ROOM_PLAYERS or color not in SABER_COLORS:
                    raise ValueError(f"Invalid saber_colors entry {seat_key}={color}.")
            self.saber_colors = dict(saber_colors)
        if mount and mount.files:
            # Mount mod files in exact canonical sorted order so MEMFS readdir /
            # jkRes_LoadNew loads higher-priority GOBs (e.g. 001- before 002-) first.
            for rel, src in sorted(mount.files, key=lambda item: item[0]):
                self.assets.append((f"/{game}/{mount.vfs_path}/{rel}", src))
        self.tactics_model = None
        self.tactics_memfs = MOTS_TACTICS_MEMFS_PATH if game == "mots" else TACTICS_MEMFS_PATH
        if tactics_model is not None:
            tactics_path, tactics_sha = validate_tactics_model(tactics_model)
            self.tactics_model = (tactics_path, tactics_sha)
            self.assets.append((self.tactics_memfs, tactics_path))
        for name in ("openjkdf2.js","openjkdf2.wasm"):
            if not (self.engine/name).is_file():
                raise ValueError("Supply the current bot-enabled JS/WASM engine directory.")
        create_private_directory(self.runtime, parents=True)
        if any(local is None for _, local in self.assets):
            # Retail MotS trees sometimes lack the CD marker; serve the standard one.
            marker = self.runtime/"jk_.cd"
            with os.fdopen(os.open(marker, os.O_WRONLY|os.O_CREAT|os.O_TRUNC, 0o600), "wb") as f:
                f.write(JK_CD_MARKER)
            self.assets = [(vfs, local or marker) for vfs, local in self.assets]
        self.secrets_dir = self.runtime/"engines"
        create_private_directory(self.secrets_dir)
        self.hub = Hub(self.runtime, seat_ids, 0, allow_chat=chat, channel_factory=browser_pair,
                       experimental_ids=("lily",) if adaptive_lily and "lily" in seat_ids else ())
        self.tokens = {ident: secrets.token_urlsafe(32) for ident in seat_ids}
        self.channels = {ident:self.hub.open_browser_channel(ident) for ident in seat_ids}
        self.seats = {ident: {"instance":None,"cookie":None,"poll":0., "seq_base":0,"world_base":0,
                              "graphics":None, "view":None, "stage":"waiting", "dropped":0, "nav_dropped":0} for ident in seat_ids}
        self.nav_memories = {}
        self.nav_errors = {}
        self.nav_root = memory_root() if learn_navigation else None
        if self.nav_root is not None and game == "mots":
            self.nav_root = self.nav_root / "mots"  # MotS geometry never mixes with JK1 banks.
        if self.nav_root is not None and self.mod_mount is not None and self.mod_mount.kind != "model_gob":
            # Gameplay mods (e.g. SBX flips/rolls/physics) keep an isolated navigation bank.
            self.nav_root = self.nav_root / f"mod-{self.mod_mount.fingerprint[:16]}"
        if practice_rate is not None and self.nav_root is not None:
            if practice_rate not in (1, 2, 4):
                raise ValueError("Practice navigation needs a supported clock rate.")
            self.nav_root = self.nav_root / f"practice-{practice_rate}x"
        self.nav_build = None
        if self.nav_root:
            try:
                with (self.engine / "openjkdf2.wasm").open("rb") as stream:
                    self.nav_build = hashlib.file_digest(stream, "sha256").hexdigest()
            except OSError:
                self.nav_errors.update((ident, "Unable to read the engine build.") for ident in seat_ids)
            else:
                for ident in seat_ids:
                    self.open_navigation(ident)
        self.proxy_proof = secrets.token_hex(32)
        self.port = self.relay_port = self.http = None
        self.capture = None

    def navigation_rules(self, ident):
        return web_navigation_rules(self.mode, game=self.game,
                                    personality=self.personalities.get(ident, "auto"))

    def open_navigation(self, ident):
        if self.nav_build and ident not in self.nav_memories:
            try:
                self.nav_memories[ident] = NavigationMemory(self.nav_root, ident, self.nav_build,
                                                            self.navigation_rules(ident))
            except (OSError, ValueError, sqlite3.Error):
                self.nav_errors[ident] = "Unable to open this seat's navigation database."
            else:
                self.nav_errors.pop(ident, None)
        return self.nav_memories.get(ident)

    def set_port(self, port):
        self.port = port
        self.url = f"http://127.0.0.1:{port}"
        for ident,token in self.tokens.items():
            private_json(self.secrets_dir/(ident+".json"),{"version":1,"id":ident,"url":self.url,"token":token})
        private_json(self.runtime/"run.json", {"url":self.url,"status":self.url+"/status","room":self.room,"mode":self.mode,
            "adaptive_lily":bool("lily" in self.seats and self.hub.bots["lily"].adaptive_lily),
            **({"external":self.external.public()} if self.external else {}),
            **({"hosted":self.hosted.public()} if self.hosted else {}),
            "nf_saber_entry":self.nf_saber_entry,
            **({"game":"mots","personalities":self.personalities} if self.game == "mots" else {}),
            **({"mod":self.mod_mount.public()} if self.mod_mount else {}),
            **({"sbx_styles":self.sbx_styles} if self.sbx_styles else {}),
            **({"seat_teams":self.seat_teams} if self.seat_teams else {}),
            **({"requested_hit_rules":self.hit_rules} if self.hit_rules else {}),
            "pages":{i:self.url+"/bot/"+i for i in self.seats}, "companion":self.hub.url,
            "engine_credentials":"engines","companion_credentials":"companion"})

    def close(self):
        for channel in self.channels.values():
            channel.close()
        self.hub.close()
        for ident in self.tokens:
            (self.secrets_dir/(ident+".json")).unlink(missing_ok=True)
        if self.capture and self.capture["file"]:
            self.capture["file"].close()
            self.capture["file"] = None

    def abort_capture(self, reason):
        if self.capture and self.capture["file"] is not None:
            self.capture["file"].close()
            self.capture.update(file=None, status="aborted", reason=reason)

    def expire_capture(self):
        if (self.capture and self.capture["file"] is not None and
                time.monotonic()-self.capture["last_chunk_mono"] >= CAPTURE_IDLE_SECONDS):
            # Keep the incomplete file for inspection, but release the handle
            # and capture slot after a crashed or disconnected recorder.
            self.abort_capture("Recording stopped sending chunks.")

    def app(self):
        @web.middleware
        async def guard(request,handler):
            peer = request.transport.get_extra_info("peername") if request.transport else None
            if (not peer or peer[0] != "127.0.0.1" or not self.port or
                    request.headers.getall("Host",[]) != [f"127.0.0.1:{self.port}"] or
                    request.headers.getall("Origin",[]) not in ([],[self.url]) or
                    request.headers.get("Sec-Fetch-Site") == "cross-site"):
                raise web.HTTPForbidden()
            if request.path.startswith("/engine/"):
                ident = request.match_info.get("ident")
                target = self.tokens.get(ident)
                auth = request.headers.getall("Authorization",[])
                if not target or len(auth) != 1 or not auth[0].isascii() or not hmac.compare_digest(auth[0],"Bearer "+target):
                    raise web.HTTPUnauthorized()
            response = await handler(request)
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Referrer-Policy"] = "no-referrer"
            return response

        app = web.Application(middlewares=[guard],client_max_size=MAX_CHUNK)
        app.router.add_get("/status",self.status)
        app.router.add_get("/bot/{ident}",self.page)
        app.router.add_get("/client.js",self.javascript)
        app.router.add_get("/wasm/{name}",self.wasm)
        app.router.add_post("/engine/{ident}/boot",self.boot)
        app.router.add_get("/engine/{ident}/assets/{idx}",self.asset)
        app.router.add_get("/engine/{ident}/mod-pack",self.mod_pack)
        app.router.add_post("/engine/{ident}/frames",self.frames)
        app.router.add_post("/engine/{ident}/navigation",self.navigation)
        app.router.add_post("/engine/{ident}/capture/{step}",self.record)
        app.router.add_get("/relay",self.relay)
        return app

    async def page(self, request):
        if request.match_info["ident"] not in self.seats:
            raise web.HTTPNotFound()
        connections = ["'self'", f"ws://127.0.0.1:{self.port}"]
        if self.outside_relay:
            feed = self.outside_feed
            # The host streams over WebSocket; the observer can fetch feed data over HTTP.
            connections.extend((self.outside_relay, feed,
                                ("https" if feed.startswith("wss:") else "http") + feed[feed.index(":"):]))
        policy = ("default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'unsafe-inline'; "
                  "worker-src 'self' blob:; connect-src " + " ".join(connections) +
                  "; frame-ancestors 'none'; base-uri 'none'")
        return web.FileResponse(HERE/"index.html", headers={"Content-Security-Policy": policy})

    @property
    def outside_relay(self):
        room = self.external or self.hosted
        return room.relay if room else None

    @property
    def outside_feed(self):
        """The lobby's spectator feed beside its relay (wss://<host>/feed/<room>),
        where a JKWeb host sends what it sends everyone plus keyframes."""
        relay = self.outside_relay
        if not relay:
            return None
        cut = relay.rfind("/relay")
        return (relay[:cut] if cut >= 0 else relay.rstrip("/")) + "/feed/"

    async def javascript(self, request):
        return web.FileResponse(HERE/"client.js",headers={"Content-Type":"text/javascript"})

    async def wasm(self, request):
        name=request.match_info["name"]
        if name not in ("openjkdf2.js","openjkdf2.wasm"):
            raise web.HTTPNotFound()
        return web.FileResponse(self.engine/name,headers={"Content-Type":"application/wasm" if name.endswith("wasm") else "text/javascript"})

    @staticmethod
    async def body(request):
        if request.content_type != "application/json" or request.content_length is None or request.content_length > 35000:
            raise web.HTTPBadRequest(text="Expected a bounded JSON request.")
        try:
            data=await request.json()
        except (UnicodeError,ValueError,RecursionError):
            raise web.HTTPBadRequest(text="Malformed JSON.")
        if type(data) is not dict:
            raise web.HTTPBadRequest()
        return data

    async def boot(self, request):
        ident = request.match_info["ident"]
        body = await self.body(request)
        if set(body) != {"instance"} or not isinstance(body["instance"],str) or not re.fullmatch("[0-9a-f]{32}",body["instance"]):
            raise web.HTTPBadRequest()
        seat = self.seats[ident]
        if seat["instance"] != body["instance"]:
            if seat["instance"] and time.monotonic()-seat["poll"] < 8:
                raise web.HTTPConflict(text="This seat already has a live browser engine.")
            if ident == "lily" and seat["instance"]:
                self.abort_capture("Recording browser restarted.")
            # Make frames from a restarted WASM instance advance monotonically
            # across its reset. Revoke the old ticket before the new browser polls.
            self.hub.pump()
            with self.hub.lock:
                bot = self.hub.bots[ident]
                seat.update(world_base=bot.world,seq_base=bot.event_seq)
                bot.reset_state()
            self.channels[ident].outgoing_frames()
            seat.update(instance=body["instance"],cookie=secrets.token_urlsafe(24),stage="boot",graphics=None,view=None,hit_rules=None)
        seat["poll"] = time.monotonic()
        mots = self.game == "mots"
        personality = self.personalities.get(ident, "auto") if mots else None
        if mots:
            name,model,sound,side = seat_mots_character(ident, personality, self.profiles, gob_files=self.gob_models)
        else:
            name,model,sound,side = seat_character(ident, self.gob_models)
        memory = await asyncio.to_thread(self.open_navigation, ident)
        try:
            prior = await asyncio.to_thread(memory.snapshot) if memory else None
            if memory:
                self.nav_errors.pop(ident, None)
        except (OSError, ValueError, sqlite3.Error):
            self.nav_errors[ident] = "Unable to read this seat's navigation database."
            prior = None
        role = "host" if ident=="lily" or self.hosted else "join"
        team = self.seat_teams.get(ident)
        seat_style = seat_sbx_style(ident, self.sbx_style, self.sbx_styles)
        if self.is_sbx and ident not in self.saber_colors and ident not in self.red_sabers:
            saber_color = None
        else:
            saber_color = seat_saber_color(ident, self.red_sabers, self.saber_colors)
        mod_extra = {}
        if self.mod_mount is not None:
            if self.mod_mount.kind != "model_gob":
                mod_extra["mod_path"] = self.mod_mount.vfs_path
                mod_extra["mod_name"] = self.mod_mount.name
                mod_extra["mod_fp"] = self.mod_mount.fingerprint
                if self.mod_pack_file is not None:
                    mod_extra["mod_pack"] = f"/engine/{ident}/mod-pack"
            elif self.mod_mount.name != "companion":
                mod_extra["mod_name"] = self.mod_mount.name
        response = web.json_response({"id":ident,"navigation":bool(memory),"prior":prior,
            **({"relay":self.outside_relay} if self.outside_relay else {}),
            "assets":[{"path":path,"url":f"/engine/{ident}/assets/{n}"} for n,(path,_) in enumerate(self.assets)],
            "persona": persona_tsv(ident, self.profiles) if self.taunts else "",
            **({"game":"mots","behavior":mots_behavior(self.mode)} if mots else {}),
            "mod":self.model,**mod_extra,"env":{"JK_BOT_WEB_ROLE":"external" if self.external else role,"JK_BOT_WEB_ROOM":self.room,"JK_BOT_WEB_MODE":self.mode,
                "JK_BOT_TAUNTS":"1" if self.taunts else "0",
                "JK_BOT_PRIVATE_DUELS":"1" if self.private_duels and not self.external and role=="host" else "0",
                **({"JK_BOT_WEB_HIT_RULES":self.hit_rules} if self.hit_rules and role=="host" else {}),
                **({"JK_BOT_WEB_SCORE_LIMIT":str(self.score_limit)} if self.score_limit and not self.external and role=="host" else {}),
                **({"JK_BOT_WEB_CYCLE_MAPS":"1"} if self.cycle_maps and not self.external and role=="host" else {}),
                **({"JK_BOT_WEB_NF_SABER_ENTRY":"1"} if self.nf_saber_entry else {}),
                **({"JK_BOT_LILY":"1"} if self.hub.bots[ident].adaptive_lily else {}),
                **({"JK_BOT_WEB_EPISODE":self.external.episode,"JK_BOT_WEB_MAP":self.external.level} if self.external else {}),
                **({"JK_BOT_WEB_MAX_PLAYERS":str(self.hosted.max_players),"JK_BOT_WEB_EPISODE":self.hosted.episode,
                    "JK_BOT_WEB_MAP":self.hosted.level} if self.hosted else {}),
                **({"JK_BOT_TEAM":team} if team else {}),
                "JK_BOT_WEB_NAME":name,"JK_BOT_WEB_MODEL":model,"JK_BOT_WEB_SOUND":sound,
                **({"JK_BOT_WEB_GAME":"mots","JK_BOT_PERSONALITY":personality} if mots else {}),
                **({"JK_BOT_WEB_SABER_COLOR":saber_color} if saber_color is not None else {}),
                **({"JK_BOT_WEB_NO_RENDER":"1"} if (self.joiner_no_render or os.environ.get("JK_BOT_WEB_NO_RENDER")=="1") and (self.external or role!="host") else {}),
                **({"JK_BOT_WEB_MOD":"1"} if self.model else {}),
                **({"JK_BOT_SBX":self.sbx} if self.sbx is not None else {}),
                **({"JK_BOT_SBX_STYLE":seat_style} if seat_style is not None else {}),
                **({"ADJOIN_TACTICS_MODEL":self.tactics_memfs,
                    "ADJOIN_TACTICS_MODEL_SHA256":self.tactics_model[1]} if self.tactics_model else {}),
                "JK_BOT_TRACE_FORCE":"1" if os.environ.get("JK_BOT_TRACE_FORCE")=="1" else "0",
                "JK_BOT_ELITE":"1" if default_elite(ident) else "0",
                "JK_BOT_FORCE_SIDE":side,"JK_BOT_FORCE_STYLE":DEFAULT_FORCE_STYLE,"JK_BOT_WEB_THIRD_PERSON":"1" if ident=="lily" else "0"}})
        response.set_cookie("jkrelay_"+ident,seat["cookie"],httponly=True,samesite="Strict",path="/relay")
        return response

    async def navigation(self, request):
        ident = request.match_info["ident"]
        body = await self.body(request)
        if set(body) != {"instance", "first", "lines"}:
            raise web.HTTPBadRequest()
        self.session(ident, body["instance"])
        first, lines = body["first"], body["lines"]
        if (type(first) is not int or not 1 <= first < 2**52 or type(lines) is not list
                or not 1 <= len(lines) <= 32):
            raise web.HTTPBadRequest()
        name = (seat_mots_character(ident, self.personalities.get(ident, "auto"), self.profiles,
                                    gob_files=self.gob_models)[0]
                if self.game == "mots" else seat_character(ident, self.gob_models)[0])
        observations = [parse_observation(s, name) if isinstance(s, str) and len(s) <= 512 else None
                        for s in lines]
        memory = self.nav_memories.get(ident)
        if memory:
            try:
                await asyncio.to_thread(memory.observe, body["instance"], first, observations)
            except ValueError as exc:
                raise web.HTTPConflict(text=str(exc))
            except (OSError, sqlite3.Error) as exc:
                self.nav_errors[ident] = "Unable to write this seat's navigation database."
                raise web.HTTPServiceUnavailable(text="Navigation memory is unavailable.")
            self.nav_errors.pop(ident, None)
        return web.json_response({"next": first+len(lines), "discarded": observations.count(None)})

    async def asset(self, request):
        idx=request.match_info["idx"]
        if not re.fullmatch(r"[0-9]{1,5}",idx) or int(idx)>=len(self.assets):
            raise web.HTTPNotFound()
        item = self.assets[int(idx)][1]
        if isinstance(item, (bytes, bytearray)):
            return web.Response(body=bytes(item), headers={"Content-Type":"application/octet-stream"})
        return web.FileResponse(item,headers={"Content-Type":"application/octet-stream"})

    async def mod_pack(self, request):
        if self.mod_pack_file is None:
            raise web.HTTPNotFound()
        return web.FileResponse(self.mod_pack_file, headers={"Content-Type":"application/octet-stream"})

    def session(self,ident,instance):
        seat=self.seats[ident]
        if not instance or instance != seat["instance"]:
            raise web.HTTPConflict(text="Browser engine session expired.")
        return seat

    async def frames(self, request):
        ident=request.match_info["ident"]
        msg=await self.body(request)
        if set(msg)-{"instance","frames","graphics","stage","dropped","navigation_dropped","view","hit_rules"} or not {"instance","frames"}<=msg.keys():
            raise web.HTTPBadRequest()
        seat=self.session(ident,msg["instance"])
        hit_rules=msg.get("hit_rules")
        if hit_rules is not None and hit_rules not in HIT_RULES:
            raise web.HTTPBadRequest()
        if not isinstance(msg["frames"],list) or len(msg["frames"])>32:
            raise web.HTTPBadRequest()
        frames=[]
        for text in msg["frames"]:
            if not isinstance(text,str) or len(text)>684:
                raise web.HTTPBadRequest()
            try:
                frame=bytearray(base64.b64decode(text,validate=True))
            except (ValueError,binascii.Error):
                raise web.HTTPBadRequest()
            if not HEADER.size<=len(frame)<=512:
                raise web.HTTPBadRequest()
            magic,ver,kind,length,world,life,seq=HEADER.unpack_from(frame)
            allowed = kind in (1, 2, 3, 4) or (self.hub.bots[ident].adaptive_lily and kind in LILY_EVENTS)
            if (magic != b"JKCP" or ver != 1 or not allowed or length != len(frame) - HEADER.size
                    or not world or not life or not seq):
                raise web.HTTPBadRequest()
            struct.pack_into("<I",frame,8,(world - 1 + seat["world_base"]) % UINT_MAX + 1)
            if kind!=ACK:
                struct.pack_into("<I",frame,16,(seq - 1 + seat["seq_base"]) % UINT_MAX + 1)
            frames.append(bytes(frame))
        if "graphics" in msg:
            info=msg["graphics"]
            if (not isinstance(info,dict) or set(info)!={"vendor","renderer","width","height"} or
                any(type(info[k]) is not str or len(info[k])>256 for k in ("vendor","renderer")) or
                any(type(info[k]) is not int or not 0<=info[k]<=16384 for k in ("width","height"))):
                raise web.HTTPBadRequest()
            seat["graphics"]=info
        if "view" in msg:
            view=msg["view"]
            if (type(view) is not dict or set(view)!={"flags","model"} or type(view["flags"]) is not int
                    or not 0<=view["flags"]<=15 or type(view["model"]) is not str or len(view["model"])>96):
                raise web.HTTPBadRequest()
            seat["view"]=view
        stage=msg.get("stage","running")
        if stage not in ("assets","startup","running","failed"):
            raise web.HTTPBadRequest()
        dropped=msg.get("dropped",seat["dropped"])
        if type(dropped) is not int or not 0<=dropped<=2**32-1:
            raise web.HTTPBadRequest()
        nav_dropped=msg.get("navigation_dropped",seat["nav_dropped"])
        if type(nav_dropped) is not int or not 0<=nav_dropped<=2**32-1:
            raise web.HTTPBadRequest()
        seat.update(stage=stage,poll=time.monotonic(),dropped=dropped,nav_dropped=nav_dropped,hit_rules=hit_rules)
        for frame in frames:
            self.channels[ident].enqueue_native_frame(frame)
        self.hub.pump()
        result=[]
        for frame in self.channels[ident].outgoing_frames():
            raw=bytearray(frame)
            _, _, kind, _, world, life, _ = HEADER.unpack_from(raw)
            bot = self.hub.bots[ident]
            if (bot.state is None or (world, life) != (bot.world, bot.life)
                    or kind not in KINDS.values() or kind in LILY_COMMANDS.values() and not bot.adaptive_lily):
                continue
            struct.pack_into("<I", raw, 8, (world - 1 - seat["world_base"]) % UINT_MAX + 1)
            result.append(base64.b64encode(raw).decode())
        return web.json_response({"frames":result,"server_mono":self.hub.clock()})

    async def status(self, request):
        self.expire_capture()
        self.hub.pump()
        seats={}
        now=time.monotonic()
        with self.hub.lock:
            for ident,seat in self.seats.items():
                b=self.hub.bots[ident]
                active=bool(b.state and now-b.observed<=3)
                seats[ident]={"joined":active,"world_epoch":b.world,"life_epoch":b.life,
                    "self":None if not active else {k:b.state[k] for k in ("slot","net_id","position","health","kills","deaths","mode")},
                    "graphics":seat["graphics"],"view":seat["view"],"stage":seat["stage"],"browser_dropped":seat["dropped"],
                    "hit_rules":seat.get("hit_rules"),
                    "navigation_memory": "degraded" if ident in self.nav_errors else
                                         "enabled" if ident in self.nav_memories else "disabled",
                    **({"navigation_memory_error": self.nav_errors[ident]} if ident in self.nav_errors else {}),
                    "navigation_discarded":seat["nav_dropped"]}
        capture={k:v for k,v in self.capture.items() if k not in ("file","capture_id","instance")} if self.capture else None
        return web.json_response({"room":self.room,"mode":self.mode,**({"game":"mots"} if self.game=="mots" else {}),"joined_count":sum(v["joined"] for v in seats.values()),
                                  "custom_model":self.model,**({"mod":self.mod_mount.public()} if self.mod_mount else {}),"seats":seats,"capture":capture})

    async def record(self, request):
        ident=request.match_info["ident"]
        if ident!="lily":
            raise web.HTTPForbidden()
        instance=request.headers.get("X-Engine-Instance","")
        self.session(ident,instance)
        self.expire_capture()
        step=request.match_info["step"]
        if step=="start":
            meta=await self.body(request)
            if (set(meta)!={"mime","audio_tracks","width","height"} or type(meta["mime"]) is not str or
                not meta["mime"].startswith("video/webm") or len(meta["mime"])>128 or
                any(type(meta[k]) is not int for k in ("audio_tracks","width","height")) or
                not 0<=meta["audio_tracks"]<=2 or not all(1<=meta[k]<=8192 for k in ("width","height"))):
                raise web.HTTPBadRequest()
            self.session(ident,instance)
            self.expire_capture()
            if self.capture and self.capture["file"] is not None:
                raise web.HTTPConflict(text="A recording is in progress.")
            key=secrets.token_hex(12)
            path=self.runtime/("canyon-"+key+".webm.part")
            now=time.monotonic()
            self.capture={**meta,"capture_id":key,"instance":instance,"bytes":0,"chunks":0,"status":"recording",
                          "started_mono":now,"last_chunk_mono":now,
                          "file":os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb")}
            return web.json_response({"capture_id":key})
        cap=self.capture
        if not cap or not cap["file"] or request.headers.get("X-Capture-ID")!=cap["capture_id"] or instance!=cap["instance"]:
            raise web.HTTPConflict(text="No matching recording.")
        key=cap["capture_id"]
        if step=="chunk":
            if (request.content_length is None or not 0<request.content_length<=MAX_CHUNK or
                    cap["bytes"]+request.content_length>MAX_CAPTURE):
                raise web.HTTPRequestEntityTooLarge(max_size=MAX_CHUNK,actual_size=request.content_length or 0)
            if request.headers.get("X-Chunk-Index")!=str(cap["chunks"]):
                raise web.HTTPConflict(text="Recording chunk is out of sequence.")
            data=await request.read()
            if cap is not self.capture or not cap["file"] or request.headers.get("X-Chunk-Index")!=str(cap["chunks"]):
                raise web.HTTPConflict()
            if cap["chunks"] == 0 and not data.startswith(b"\x1a\x45\xdf\xa3"):
                raise web.HTTPBadRequest(text="First recording chunk is missing its WebM header.")
            cap["file"].write(data)
            cap["chunks"]+=1
            cap["bytes"]+=len(data)
            cap["last_chunk_mono"]=time.monotonic()
        elif step=="finish":
            meta=await self.body(request)
            if cap is not self.capture or not cap["file"]:
                raise web.HTTPConflict(text="Recording changed while finishing.")
            if (set(meta)!={"chunks","duration_seconds"} or type(meta["chunks"]) is not int or
                    meta["chunks"]!=cap["chunks"] or not cap["bytes"] or
                    type(meta["duration_seconds"]) not in (float,int) or not 0<meta["duration_seconds"]<=360):
                raise web.HTTPBadRequest()
            cap["file"].close()
            cap["file"]=None
            path=self.runtime/("canyon-"+key+".webm")
            (self.runtime/(path.name+".part")).rename(path)
            cap.update(status="saved",filename=path.name,duration_seconds=meta["duration_seconds"])
        elif step=="abort":
            self.abort_capture("Recording browser aborted.")
        else:
            raise web.HTTPNotFound()
        return web.json_response({"chunks":cap["chunks"],"bytes":cap["bytes"],"status":cap["status"]})

    async def relay(self,request):
        if not any(s["cookie"] and hmac.compare_digest(request.cookies.get("jkrelay_"+ident,""),s["cookie"])
                   for ident,s in self.seats.items()):
            raise web.HTTPForbidden()
        if not self.relay_port or self.http is None:
            raise web.HTTPServiceUnavailable()
        ws=web.WebSocketResponse(max_msg_size=65536)
        suffix=request.rel_url.query_string
        url=f"http://127.0.0.1:{self.relay_port}/relay"+("?"+suffix if suffix else "")
        async with self.http.ws_connect(url, max_msg_size=65536, compress=0,
                                        headers={"X-JK-Relay-Proof":self.proxy_proof}) as upstream:
            await ws.prepare(request)
            async def forward(source,dest):
                async for message in source:
                    if message.type==WSMsgType.TEXT:
                        await dest.send_str(message.data)
                    elif message.type==WSMsgType.BINARY:
                        await dest.send_bytes(message.data)
                    else:
                        break
            tasks=[asyncio.create_task(forward(ws,upstream)),asyncio.create_task(forward(upstream,ws))]
            try:
                await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                await ws.close()
        return ws


def parse_personalities(text):
    """Parse ``seat=class,...`` or a positional ``jedi,bounty,...`` list (validated later)."""
    items = [x.strip() for x in str(text).split(",") if x.strip()]
    if not items:
        raise argparse.ArgumentTypeError("Give seat=class pairs or a class list.")
    for item in items:
        try:
            personality_index(item.split("=", 1)[-1])
        except ValueError as exc:
            raise argparse.ArgumentTypeError(str(exc)) from None
    return items


def personality_map(items, roster):
    """seat -> class from parse_personalities() items against an ordered seat roster."""
    roster = tuple(roster)
    pairs = all("=" in item for item in items)
    if not pairs and any("=" in item for item in items):
        raise ValueError("--personalities: use either seat=class pairs or a plain class list, not both.")
    if pairs:
        result = {}
        for item in items:
            seat, cls = (x.strip() for x in item.split("=", 1))
            if seat not in roster:
                raise ValueError(f"--personalities: {seat} is not one of this run's seats.")
            if seat in result:
                raise ValueError(f"--personalities: {seat} appears twice.")
            result[seat] = cls
    else:
        if len(items) > len(roster):
            raise ValueError("--personalities lists more classes than this run has seats.")
        result = dict(zip(roster, items))
    names = {seat: cls.casefold() for seat, cls in result.items()}
    return {seat: ("auto" if not personality_index(cls) else
                   ("jedi", "bounty", "scout", "soldier")[personality_index(cls) - 1]) for seat, cls in names.items()}


def relay_ready_port(line):
    """Decode the relay's complete ASCII port line on Unix or Windows."""
    if not re.fullmatch(rb"[0-9]{1,5}\r?\n", line):
        raise ValueError("Missing or malformed relay port.")
    port = int(line)
    if not 1 <= port <= 65535:
        raise ValueError("Relay port outside 1..65535.")
    return port


async def serve(args):
    run=Path(args.runtime)/("arena-"+time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(4))
    host=Host(args.data,args.engine_dir,run,args.room,args.model_gob,args.companion_chat,mode=args.mode,
              adaptive_lily=args.adaptive_lily, taunts=not args.no_taunts, private_duels=args.private_duels,
              hit_rules=args.hit_rules, nf_saber_entry=args.nf_saber_entry,
              tactics_model=args.tactics_model, score_limit=args.score_limit, cycle_maps=args.cycle_maps,
              game=args.game, personalities=args.personalities, saber_colors=args.saber_colors,
              seat_teams=args.seat_teams, mod_pack=args.mod_pack, mod_dir=args.mod_dir,
              mod_gobs=args.mod_gobs, mod_name=args.mod_name, sbx=args.sbx,
              sbx_style=args.sbx_style, sbx_styles=args.sbx_styles)
    runner=web.AppRunner(host.app(),access_log=None,shutdown_timeout=1.)
    proc=drain=None
    try:
        if not args.relay_script.is_file():
            raise ValueError("Supply relay/relay.py from the current pinned JKWeb relay repository.")
        relay_log = run / "relay.stderr.log"
        log_fd = os.open(relay_log, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(log_fd, "wb") as errors:
            proc = await asyncio.create_subprocess_exec(
                sys.executable, "-u", "-m", "web_bots.serve", "--relay-child",
                str(args.relay_script.resolve()), stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=errors)
        try:
            proc.stdin.write(host.proxy_proof.encode("ascii") + b"\n")
            await proc.stdin.drain()
            line = await asyncio.wait_for(proc.stdout.readline(), 10)
            host.relay_port = relay_ready_port(line)
        except (OSError, ValueError, TimeoutError) as error:
            raise RuntimeError(f"Private upstream relay did not report a valid port. See {relay_log}.") from error
        async def discard():
            while await proc.stdout.read(8192):
                pass
        drain=asyncio.create_task(discard())
        # Bound the local relay's TCP/HTTP upgrade. A live WebSocket's receive
        # lifetime remains unlimited; this is not a match-duration timeout.
        async with ClientSession(timeout=ClientTimeout(total=None,connect=5,sock_connect=5,sock_read=5)) as session:
            host.http=session
            await runner.setup()
            site=web.TCPSite(runner,"127.0.0.1",args.port)
            await site.start()
            host.set_port(runner.addresses[0][1])
            print(json.dumps({"runtime":str(run.resolve()),"url":host.url,"pages":list(SEATS),"room":host.room,"mode":host.mode}),flush=True)
            while proc.returncode is None:
                host.hub.pump()
                host.expire_capture()
                await asyncio.sleep(.05)
            raise RuntimeError(f"Private relay exited with {proc.returncode}.")
    finally:
        await runner.cleanup()
        if proc and proc.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(),3)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
        if drain:
            drain.cancel()
            await asyncio.gather(drain,return_exceptions=True)
        host.close()


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--relay-child",type=Path,help=argparse.SUPPRESS)
    p.add_argument("--data",type=Path)
    p.add_argument("--engine-dir",type=Path,default=HERE.parent/"bin"/"bots-jkweb")
    p.add_argument("--relay-script",type=Path)
    p.add_argument("--runtime",type=Path,default=HERE.parent/"runtime"/"web-bots")
    p.add_argument("--model-gob",type=Path)
    p.add_argument("--mod-pack",type=Path,default=None,
                   help="JKWeb packed mod GOB/GOO unpacked into every seat's -path folder.")
    p.add_argument("--mod-dir",type=Path,default=None,
                   help="Unpacked -path mod directory mounted into every seat in sorted load order.")
    p.add_argument("--mod-gobs",action="extend",nargs="+",default=None,
                   help="Ordered mod GOB/GOO files (highest priority first) combined with JKWeb overlay rules.")
    p.add_argument("--mod-name",default=None,
                   help="Optional JKMD lobby display name for the mounted mod (<= 63 ASCII chars).")
    p.add_argument("--sbx",choices=("auto","on","off"),default=None,
                   help="Optional SBX bot policy override (default: engine auto-detect).")
    p.add_argument("--sbx-style",default=None,
                   help="Optional global SBX saber stance/style override passed as JK_BOT_SBX_STYLE.")
    p.add_argument("--sbx-styles",type=parse_sbx_styles,default=None,
                   help="Optional per-seat seat=style,... SBX overrides (e.g. lily=dual-reverse,t800=single-jerec).")
    p.add_argument("--tactics-model",type=Path,default=None,
                   help="Optional RED_TACTICS_V2/V3 weights file (<= 64 KB) mounted into every seat.")
    p.add_argument("--port",type=int,default=0)
    p.add_argument("--game", choices=GAMES, default=None,
                   help="jk1 (default) or mots (Mysteries of the Sith .GOO data, -motsCompat engine).")
    p.add_argument("--mode", choices=MODES, default="ff-guns",
                   help="Force profile and bot weapon policy; ctf/nf-ctf are JK1 CTF, personalities/ktfy are MotS-only.")
    p.add_argument("--personalities", type=parse_personalities, default=None,
                   help="MotS seat classes: seat=class,... or a jedi,bounty,scout,soldier list in seat order.")
    p.add_argument("--seat-teams", type=parse_seat_teams, default=None,
                   help="JK1 CTF team assignments (1/red or 2/gold): seat=team,... or a positional list.")
    p.add_argument("--saber-colors", type=parse_saber_colors, default=None,
                   help="Optional seat=color,... overrides (" + ", ".join(SABER_COLORS) + ").")
    p.add_argument("--room",default="Canyon_"+secrets.token_hex(4))
    p.add_argument("--adaptive-lily",action="store_true",help="Enable experimental controls on the Lily seat.")
    p.add_argument("--no-taunts",action="store_true")
    p.add_argument("--private-duels",action="store_true",help="Allow JKWeb's private saber challenges on this hosted free-for-all.")
    p.add_argument("--nf-saber-entry", action="store_true", help=NF_SABER_ENTRY_HELP)
    p.add_argument("--hit-rules", choices=HIT_RULES, default="classic", help="Host's JKWeb hit registration rule (default: classic).")
    p.add_argument("--score-limit", type=int, default=0, help="Optional kill/score limit per map (0 = no limit, 1..999).")
    p.add_argument("--cycle-maps", action="store_true", help="Advance to the next map in the episode when a limit is hit.")
    p.add_argument("--companion-chat",action="store_true")
    args=p.parse_args(argv)
    if args.relay_child:
        child_relay(args.relay_child)
        return
    if args.data is None or args.relay_script is None or not 0<=args.port<=65535:
        p.error("Supply --data, --relay-script and a valid port.")
    if not 0<=args.score_limit<=999:
        p.error("--score-limit must be 0..999.")
    if args.game is None:
        args.game = "mots" if args.mode in MOTS_MODES or args.personalities is not None else "jk1"
    if args.mode in CTF_MODES and args.game != "jk1":
        p.error("--mode ctf and nf-ctf need --game jk1.")
    if args.personalities is not None:
        try:
            args.personalities = personality_map(args.personalities, tuple(SEATS))
        except ValueError as exc:
            p.error(str(exc))
    if args.seat_teams is not None:
        if args.mode not in CTF_MODES:
            p.error("--seat-teams needs --mode ctf or nf-ctf.")
        try:
            args.seat_teams = seat_team_map(args.seat_teams, tuple(SEATS))
        except ValueError as exc:
            p.error(str(exc))
    async def run():
        loop=asyncio.get_running_loop()
        task=asyncio.current_task()
        for sig in (signal.SIGINT,signal.SIGTERM):
            with contextlib.suppress(NotImplementedError):
                loop.add_signal_handler(sig,task.cancel)
        await serve(args)
    try:
        asyncio.run(run())
    except (KeyboardInterrupt,asyncio.CancelledError):
        pass


if __name__=="__main__":
    main()
