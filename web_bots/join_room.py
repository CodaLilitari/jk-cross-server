"""List JKWeb games and connect one bot to an operator-selected ordinary player slot."""
from __future__ import annotations

import argparse
import asyncio
import base64
import binascii
from dataclasses import dataclass
from functools import cached_property
import json
from pathlib import Path
import re
import secrets
import time
from urllib.parse import urlsplit

from aiohttp import ClientError, ClientSession, WSMsgType, web
from manager.content import archive_index
from bots.settings import MOTS_FLAG_RANKED_JEDI, MOTS_FLAG_SABERS, PERSONALITIES
from web_bots.mods import ModMount, parse_mod_gobs, parse_tail, resolve_mod_mount
from web_bots.serve import (CTF_MODES, HERE, NF_SABER_ENTRY_HELP, ROOM_PLAYERS, SABER_COLORS, TEAM_ALIASES,
                            Host, game_file, normalize_team, parse_saber_colors, parse_sbx_styles)

ZONE_RELAY = "wss://jediknight.zone/relay"
MULTIMODEFLAG_TEAMS = 0x1


def relay_url(value):
    """Accept the official game service or an explicitly selected local replica."""
    if value == ZONE_RELAY:
        return value
    parsed = urlsplit(value)
    if (parsed.scheme == "ws" and parsed.hostname == "127.0.0.1" and parsed.port
            and value == f"ws://127.0.0.1:{parsed.port}/relay"):
        return value
    raise ValueError("Choose the official Jedi Knight Zone relay or ws://127.0.0.1:PORT/relay.")


async def list_games(url):
    async with asyncio.timeout(12), ClientSession() as client:
        async with client.ws_connect(relay_url(url), max_msg_size=512*1024, compress=0) as ws:
            # The same read-only counts subscription as the official landing page.
            await ws.send_str("watch")
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    raise ValueError("Lobby closed before returning its room list.")
                if msg.data.startswith("status "):
                    value = json.loads(base64.b64decode(msg.data[7:], validate=True))
                    if not isinstance(value, dict) or not isinstance(value.get("games"), list):
                        raise ValueError("Malformed lobby status.")
                    return value["games"]
                if msg.data.startswith("error "):
                    raise ValueError("Lobby declined the status subscription.")
    raise ValueError("Lobby returned no room status.")


@dataclass(frozen=True)
class SelectedRoom:
    relay: str
    room_id: int
    episode: str
    level: str
    seat: str
    episode_file: Path | None
    game: str = "jk1"
    mod_name: str = ""

    @cached_property
    def content_identity(self):
        from bots.jhs_roof import episode_identity
        return episode_identity(self.episode_file, self.level)

    def public(self):
        return {"relay":self.relay, "id":self.room_id, "episode":self.episode,
                "map":self.level, "seat":self.seat, "netcode":2,
                **({"game":"mots"} if self.game == "mots" else {}),
                **({"mod":self.mod_name} if self.mod_name else {}),
                **self.content_identity}


def _listed_entry_and_tail(message: str, room: SelectedRoom) -> tuple[dict, str] | None:
    """Internal parser returning ``(jkMultiEntry_fields, tail_hex)`` for ``room``."""
    words = message.split()
    if not words or words[0] != "list" or (len(words)-1) % 3:
        return None
    for ident, _, entry in zip(words[1::3], words[2::3], words[3::3]):
        if ident != str(room.room_id):
            continue
        try:
            raw = bytes.fromhex(entry[:480])
            if len(raw) != 240:
                return None
            episode = raw[88:120].split(b"\0",1)[0].decode("ascii")
            level = raw[120:152].split(b"\0",1)[0].decode("ascii")
        except (ValueError, UnicodeError):
            return None
        if (episode.casefold().removesuffix(".goo").removesuffix(".gob") !=
                room.episode.casefold().removesuffix(".goo").removesuffix(".gob")
                or level.casefold() != room.level.casefold()):
            return None
        rank = int.from_bytes(raw[236:240], "little", signed=True)
        info = {"episode": episode, "level": level, "flags": int.from_bytes(raw[228:232], "little"),
                "rank": rank if 0 <= rank <= 8 else None}
        return info, entry[480:]
    return None


def listed_entry(message: str, room: SelectedRoom) -> dict | None:
    """The selected room's jkMultiEntry fields from a v2 ``list`` reply.

    Offsets (types.h jkMultiEntry, 240 bytes): episodeGobName [88:120],
    mapJklFname [120:152], multiModeFlags [228:232], maxRank [236:240].
    """
    parsed = _listed_entry_and_tail(message, room)
    return parsed[0] if parsed is not None else None


def listed_tail(message: str, room: SelectedRoom) -> str | None:
    """Hex-encoded ``JKMD`` lobby tail after the 240-byte jkMultiEntry, ``""`` if unmodded, or ``None``."""
    parsed = _listed_entry_and_tail(message, room)
    return parsed[1] if parsed is not None else None


def verify_room_mod(entry_tail: str | None, mod_mount: ModMount | None, *, advertised_mod: str = "") -> dict | None:
    """Verify exact ``JKMD`` mod fingerprint parity between a listed room and the local ``ModMount``."""
    want = parse_tail(entry_tail) if entry_tail else None
    if want and want.get("bad"):
        raise ValueError("Selected room advertises an unreadable JKMD mod tail.")
    want_fp = want["fp"] if want else None
    want_pack = want["pack"] if want else None
    have_fp = mod_mount.fingerprint if mod_mount else None
    if want_pack:
        raise ValueError("Selected room requires the MotS Remastered pack, which is not mounted.")
    if want_fp and not have_fp:
        raise ValueError(
            f"Selected room requires mod {want['name']!r} (fp={want_fp[:16]}...); "
            "supply --mod-pack, --mod-dir, --mod-gobs, or --model-gob."
        )
    if not want_fp and advertised_mod and not have_fp:
        raise ValueError(
            f"Selected room advertises mod {advertised_mod!r}; "
            "supply --mod-pack, --mod-dir, --mod-gobs, or --model-gob."
        )
    if want_fp and have_fp and want_fp != have_fp:
        raise ValueError(
            f"Mounted mod {mod_mount.name!r} (fp={have_fp[:16]}...) does not match room mod "
            f"{want['name']!r} (fp={want_fp[:16]}...)."
        )
    if entry_tail is not None and not want_fp and have_fp:
        raise ValueError(
            f"Selected room runs without a mod, but local mod {mod_mount.name!r} "
            f"(fp={have_fp[:16]}...) is mounted."
        )
    return want


def mots_mode(episode: str, flags: int, max_rank: int | None, sabers_only: bool = False) -> tuple[str, bool]:
    """(launcher mode, Personalities on) for an advertised MotS room.

    0x1000 set = ranked Jedi only, clear = Personalities; 0x2000 = saber-only;
    0x80 is MULTIMODEFLAG_SINGLE_LEVEL (not No-Force), so No-Force is max_rank == 0;
    JKM_KFY is Kill the Fool with the Ysalamiri (Personalities KTFY when 0x1000 is clear).
    """
    personalities = not flags & MOTS_FLAG_RANKED_JEDI
    if episode.casefold().removesuffix(".goo") == "jkm_kfy":
        return "ktfy", personalities
    if personalities:
        return "personalities", True
    nf = max_rank == 0
    sabers = bool(flags & MOTS_FLAG_SABERS) or sabers_only
    return ("nf" if nf else "ff") + ("-sabers" if sabers else "-guns"), False


def listed_rank(message: str, room: SelectedRoom) -> int | None:
    entry = listed_entry(message, room)
    return entry["rank"] if entry is not None else None


def is_ctf_episode(episode: str, episode_path: Path | None = None) -> bool:
    """True when the episode is stock JK1CTF or its archive declares TYPE 8 (CTF)."""
    stem = episode.casefold().removesuffix(".goo").removesuffix(".gob")
    if stem == "jk1ctf":
        return True
    if episode_path is None or not episode_path.is_file():
        return False
    try:
        entries = archive_index(episode_path)
        ep = next((x for x in entries if x["name"].casefold() == "episode.jk"), None)
        if not ep or ep["size"] > 1024 * 1024:
            return False
        with episode_path.open("rb") as f:
            f.seek(ep["offset"])
            text = f.read(ep["size"]).decode("latin-1")
    except (OSError, ValueError):
        return False
    kind = re.search(r"(?im)^\s*TYPE\s+(\d+)\b", text)
    return bool(kind and (int(kind[1]) & 8))


def archive_default_map(path: Path) -> str | None:
    """First authored multiplayer JKL in a GOB/GOO (episode.jk LEVEL row, else index)."""
    try:
        entries = archive_index(path)
    except (OSError, ValueError):
        return None
    jkls = {Path(x["name"]).name.casefold(): Path(x["name"]).name
            for x in entries if x["name"].lower().endswith(".jkl") and x["size"] > 0}
    if not jkls:
        return None
    ep = next((x for x in entries if x["name"].casefold() == "episode.jk"), None)
    if ep and ep["size"] <= 1024 * 1024:
        try:
            with path.open("rb") as f:
                f.seek(ep["offset"])
                text = f.read(ep["size"]).decode("latin-1")
            for match in re.finditer(r"(?im)^\s*\d+:\s+\S+\s+\S+\s+LEVEL\s+([^\s#]+)", text):
                candidate = match[1]
                if candidate.casefold() in jkls and re.fullmatch(r"[A-Za-z0-9_-]{1,26}\.jkl", candidate, re.I):
                    return candidate[:-4] + ".jkl"
        except OSError:
            pass
    for name in sorted(jkls.values(), key=str.casefold):
        if re.fullmatch(r"[A-Za-z0-9_-]{1,26}\.jkl", name, re.I):
            return name[:-4] + ".jkl"
    return None


async def jk1_join_rules(room: SelectedRoom, sabers_only: bool) -> dict:
    """Query ``list jk1`` and decode the room's JK1 mode, rank, flags, and ``JKMD`` tail."""
    entry = None
    tail = None
    try:
        async with asyncio.timeout(4), ClientSession() as client:
            async with client.ws_connect(relay_url(room.relay)+"?net=2&pw=1",
                                         max_msg_size=512*1024, compress=0) as ws:
                await ws.send_str("list jk1")
                async for reply in ws:
                    if reply.type == WSMsgType.TEXT and reply.data.split(" ",1)[0] == "list":
                        parsed = _listed_entry_and_tail(reply.data, room)
                        if parsed is not None:
                            entry, tail = parsed
                        break
                    if reply.type != WSMsgType.TEXT or reply.data.startswith("error "):
                        break
    except (OSError, TimeoutError, ClientError):
        pass
    rank = entry["rank"] if entry is not None else None
    # JKWeb itself negotiates the actual force rank. Restrict persistent
    # geometry to the two exact banks the launcher supports.
    if rank not in (0, 8):
        print("Navigation learning disabled for this visit: the advertised rank is unverified or intermediate.",
              flush=True)
    teams = bool(entry and (entry["flags"] & MULTIMODEFLAG_TEAMS)) or is_ctf_episode(room.episode, room.episode_file)
    if teams and not sabers_only:
        mode = "nf-ctf" if rank == 0 else "ctf"
    else:
        mode = ("nf" if rank == 0 else "ff") + ("-sabers" if sabers_only else "-guns")
    return {"mode": mode, "learn": rank in (0, 8), "flags": entry["flags"] if entry else 0,
            "rank": rank, "tail": tail, "mod": parse_tail(tail) if tail else None}


async def join_rules(room: SelectedRoom, sabers_only: bool) -> tuple[str, bool]:
    if room.game == "mots":
        detail = await mots_join_rules(room, sabers_only)
        return detail["mode"], detail["learn"]
    detail = await jk1_join_rules(room, sabers_only)
    return detail["mode"], detail["learn"]


async def mots_join_rules(room: SelectedRoom, sabers_only: bool) -> dict:
    """Query ``list mots`` and decode the room's MotS mode, Personalities, rank, and ``JKMD`` tail."""
    entry = None
    tail = None
    try:
        async with asyncio.timeout(4), ClientSession() as client:
            async with client.ws_connect(relay_url(room.relay)+"?net=2&pw=1",
                                         max_msg_size=512*1024, compress=0) as ws:
                await ws.send_str("list mots")
                async for reply in ws:
                    if reply.type == WSMsgType.TEXT and reply.data.split(" ",1)[0] == "list":
                        parsed = _listed_entry_and_tail(reply.data, room)
                        if parsed is not None:
                            entry, tail = parsed
                        break
                    if reply.type != WSMsgType.TEXT or reply.data.startswith("error "):
                        break
    except (OSError, TimeoutError, ClientError):
        pass
    verified = entry is not None and entry["rank"] is not None
    if entry is None:
        # Unverified entry: the ordinary MotS ranked-Jedi default (full Force).
        entry = {"flags": MOTS_FLAG_RANKED_JEDI, "rank": None}
    mode, personalities = mots_mode(room.episode, entry["flags"], entry["rank"], sabers_only)
    learn = verified and entry["rank"] in ((7, 8) if personalities and mode != "ktfy" else (0, 7, 8))
    if not learn:
        print("Navigation learning disabled for this visit: the MotS room's mode or rank has no exact bank.",
              flush=True)
    return {"mode": mode, "learn": learn, "personalities": personalities,
            "flags": entry["flags"], "rank": entry["rank"],
            "tail": tail, "mod": parse_tail(tail) if tail else None}


GAME_CHOICES = ("auto", "jk1", "mots")


def unsupported(game, allow_mod=False, want="jk1"):
    accepted = ("jk1", "mots") if want == "auto" else (want,)
    if game.get("game") not in accepted or game.get("net") != 2:
        if accepted == ("mots",):
            return "requires full Mysteries of the Sith on WSRelay netcode 2"
        return "requires full Jedi Knight on WSRelay netcode 2"
    if game.get("locked") is not False:
        return "password required"
    if game.get("mod") and not allow_mod:
        return "requires a host mod"
    if type(game.get("players")) != int or type(game.get("max")) != int or not 0 < game["players"] < game["max"]:
        return "no open player slot"
    episode = game.get("episode", "")
    level = game.get("map", "")
    if not (isinstance(episode, str) and isinstance(level, str) and
            re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_ -]{0,29}(?:\.go[bo])?", episode, re.I) and
            len(episode) < 32 and re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_. -]{0,25}\.jkl", level, re.I)):
        return "unsupported episode or map name"
    if episode.casefold().removesuffix(".gob") == "jk1mpdem":
        return "demo episode"
    return ""


def episode_file(data, episode, level, supplied=None, game="jk1"):
    ext = ".goo" if game == "mots" else ".gob"
    stem = episode[:-4] if episode.lower().endswith((".gob", ".goo")) else episode
    archive = supplied or game_file(data, "episode/" + stem + ext)
    if not archive.is_file() or archive.name.casefold() != (stem + ext).casefold():
        raise ValueError("The locally supplied " + ext[1:].upper() + " must match the selected episode name.")
    required = ("jkl/" + level).casefold()
    if not any(row["name"].casefold() == required and row["size"] > 0 for row in archive_index(archive)):
        raise ValueError("The local episode does not contain the advertised JKL.")
    if game != "mots" and stem.casefold() in ("jk1mp", "jk1ctf"):
        if not archive.samefile(game_file(data, "episode/" + stem + ".gob")):
            raise ValueError("Use the installed " + stem.upper() + " for this stock episode.")
        return None
    if game == "mots" and stem.casefold() in ("jkm_mp", "jkm_kfy", "jkm_saber"):
        # The host already mounts the installed stock MotS multiplayer archives.
        if not archive.samefile(game_file(data, "episode/" + stem + ".goo")):
            raise ValueError("Use the installed " + stem.upper() + " for this stock episode.")
        return None
    return archive


def select_room(games, args):
    if not 0 < args.room_id < 10**9:
        raise ValueError("A positive, exact lobby room ID is required (maximum nine digits).")
    choices = [g for g in games if isinstance(g, dict) and type(g.get("id")) is int and g["id"] == args.room_id]
    if len(choices) != 1:
        raise ValueError("Selected room is absent or ambiguous on this relay.")
    game = choices[0]
    want = getattr(args, "game", "jk1") or "jk1"
    allow_mod = bool(
        getattr(args, "allow_mod", False)
        or getattr(args, "model_gob", None)
        or getattr(args, "mod_pack", None)
        or getattr(args, "mod_dir", None)
        or getattr(args, "mod_gobs", None)
        or getattr(args, "mod_mount", None)
    )
    reason = unsupported(game, allow_mod, want)
    if reason:
        raise ValueError("Selected room is unavailable: "+reason)
    kind = game["game"]
    episode = game["episode"]
    if episode.lower().endswith((".gob", ".goo")):
        episode = episode[:-4]
    level = game["map"]
    if level.lower().endswith(".jkl"):
        level = level[:-4] + ".jkl"
    archive = episode_file(args.data, episode, level, args.episode_gob, kind)
    return SelectedRoom(args.relay, args.room_id, episode, level, args.seat, archive, kind,
                        mod_name=str(game.get("mod") or ""))


async def run(args):
    games = await list_games(args.relay)
    if args.command == "list":
        allow_mod = bool(getattr(args, "allow_mod", False))
        for game in games:
            if isinstance(game, dict):
                print(json.dumps({**{k:game.get(k) for k in ("id","name","game","episode","map","players","max","net","mod")},
                                  "unavailable":unsupported(game, allow_mod=allow_mod, want=args.game) or None}, ensure_ascii=True))
        if not games:
            print("No WSRelay rooms are currently listed.")
        return
    room = select_room(games, args)
    mod_mount = resolve_mod_mount(
        model_gob=getattr(args, "model_gob", None),
        mod_pack=getattr(args, "mod_pack", None),
        mod_dir=getattr(args, "mod_dir", None),
        mod_gobs=parse_mod_gobs(getattr(args, "mod_gobs", None)),
        mod_name=getattr(args, "mod_name", None),
        data_dir=args.data,
        game=room.game,
    )
    runtime = args.runtime / ("selected-room-"+time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(4))
    personalities = None
    seat_teams = None
    if room.game == "mots":
        detail = await mots_join_rules(room, args.sabers_only)
        mode, learn = detail["mode"], detail["learn"]
        if detail["personalities"] or args.personality != "auto":
            personalities = {} if args.personality == "auto" else {room.seat: args.personality}
    else:
        detail = await jk1_join_rules(room, args.sabers_only)
        mode, learn = detail["mode"], detail["learn"]
    verify_room_mod(detail.get("tail"), mod_mount, advertised_mod=room.mod_name)
    if getattr(args, "team", "auto") != "auto":
        if mode not in CTF_MODES:
            raise ValueError("--team requires a Jedi Knight CTF room.")
        seat_teams = {room.seat: normalize_team(args.team)}
    host = Host(args.data, args.engine_dir, runtime, str(room.room_id), None, args.companion_chat, mode,
                adaptive_lily=args.adaptive_lily, nf_saber_entry=args.nf_saber_entry, external=room, taunts=not args.no_taunts, learn_navigation=learn,
                game=room.game, personalities=personalities, seat_teams=seat_teams,
                red_sabers=getattr(args, "red_sabers", ("lily",)),
                saber_colors=getattr(args, "saber_colors", None),
                mod_mount=mod_mount,
                sbx=getattr(args, "sbx", None),
                sbx_style=getattr(args, "sbx_style", None),
                sbx_styles=getattr(args, "sbx_styles", None))
    runner = web.AppRunner(host.app(), access_log=None, shutdown_timeout=1.)
    try:
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        host.set_port(runner.addresses[0][1])
        print(json.dumps({"page":host.url+"/bot/"+room.seat,
                          "credential":str((host.secrets_dir/(room.seat+".json")).resolve()),
                          "run":str((runtime/"run.json").resolve()), "room":room.public()}), flush=True)
        while True:
            host.hub.pump()
            host.expire_capture()
            await asyncio.sleep(.05)
    finally:
        await runner.cleanup()
        host.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="Print advertised room IDs and availability, then disconnect.")
    join = commands.add_parser("join", help="Prepare one local bot page for the selected game.")
    for command in (listing, join):
        command.add_argument("--relay", default=ZONE_RELAY)
        command.add_argument("--game", choices=GAME_CHOICES, default="auto",
                             help="Room game: auto (Jedi Knight or Mysteries of the Sith), jk1 or mots.")
        command.add_argument("--allow-mod", action="store_true",
                             help="Allow rooms running a host mod (implied on join when a mod source is supplied).")
    join.add_argument("--room-id", type=int, required=True)
    join.add_argument("--data", type=Path, required=True)
    join.add_argument("--runtime", type=Path, required=True)
    join.add_argument("--engine-dir", type=Path, default=HERE.parent/"bin/bots-jkweb")
    join.add_argument("--episode-archive", "--episode-gob", dest="episode_gob", type=Path,
                      help="Locally owned episode .gob (JK) or .goo (MotS) containing the advertised map.")
    join.add_argument("--model-gob", "--model-archive", dest="model_gob", type=Path,
                      help="Legacy single -path mod GOB/GOO mounted at jkmods/companion/lilitari.{gob|goo}.")
    join.add_argument("--mod-pack", type=Path, default=None,
                      help="JKWeb packed mod GOB/GOO unpacked into -path (exact JKMD fingerprint).")
    join.add_argument("--mod-dir", type=Path, default=None,
                      help="Unpacked -path mod directory mounted in sorted load order.")
    join.add_argument("--mod-gobs", action="extend", nargs="+", default=None,
                      help="Ordered mod GOB/GOO files (highest priority first) combined with JKWeb overlay rules.")
    join.add_argument("--mod-name", default=None,
                      help="Optional JKMD display name for the mounted mod (<= 63 ASCII chars).")
    join.add_argument("--sbx", choices=("auto", "on", "off"), default=None,
                      help="Optional SBX bot policy override (default: engine auto-detect).")
    join.add_argument("--sbx-style", default=None,
                      help="Optional global SBX saber stance/style override passed as JK_BOT_SBX_STYLE.")
    join.add_argument("--sbx-styles", type=parse_sbx_styles, default=None,
                      help="Optional per-seat seat=style,... SBX overrides (e.g. lily=dual-reverse,t800=single-jerec).")
    join.add_argument("--red-sabers", type=lambda t: tuple(x for x in t.split(",") if x), default=("lily",),
                      help="Comma-separated seats with a red saber (default: lily).")
    join.add_argument("--saber-colors", type=parse_saber_colors, default=None,
                      help="Optional seat=color,... saber overrides (" + ", ".join(SABER_COLORS) + ").")
    join.add_argument("--personality", choices=("auto",) + PERSONALITIES, default="auto",
                      help="MotS Personalities class for this seat (auto: specialist profile or jedi).")
    join.add_argument("--team", choices=("auto",) + tuple(TEAM_ALIASES), default="auto",
                      help="JK1 CTF team for this seat (auto, 1/red or 2/gold).")
    join.add_argument("--seat", choices=tuple(ROOM_PLAYERS), default="lily")
    join.add_argument("--sabers-only", action="store_true", help="Restrict this bot's weapon choices.")
    join.add_argument("--companion-chat", action="store_true", help="Allow an attached local coach to reply in public game chat.")
    join.add_argument("--no-taunts", action="store_true", help="Silence automatic character lines.")
    join.add_argument("--nf-saber-entry", action="store_true", help=NF_SABER_ENTRY_HELP)
    join.add_argument("--adaptive-lily", action="store_true", help="Enable the existing experimental Lily controls.")
    args = parser.parse_args(argv)
    try:
        if getattr(args,"adaptive_lily",False) and args.seat != "lily":
            parser.error("--adaptive-lily requires --seat lily.")
        asyncio.run(run(args))
    except (OSError, ValueError, TimeoutError, binascii.Error) as exc:
        parser.exit(1, f"{exc}\n")
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
