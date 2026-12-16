"""Run several JKWeb bot seats with no desktop: join a listed room, or host one.

Each seat is the same bot page as web_bots.join_room, opened in its own
browser context of one headless Chrome (``--display headless``, the default)
or of a Chrome on a private Xvfb display (``--display xvfb``). The seat's
engine credential is injected before navigation, exactly like
web_bots/launch_chrome.py, so no file picker is involved. The launcher serves
the operator's own game files to each seat.

    # N bots into an open listed room
    python -m web_bots.headless join --room-id 42 --seats red,lilivane,biddy \\
        --data "/path/to/Jedi Knight" --runtime runtime/headless

    # one bot hosts a room (12 slots, Canyon Oasis, full Force), the rest join it
    python -m web_bots.headless host --room-name Canyon_Wren --max-players 12 \\
        --host-seat lily --seats red,lilivane,biddy,t800,crownbraid \\
        --relay ws://127.0.0.1:8080/relay --data ... --runtime ...

    # Mysteries of the Sith Personalities room: one specialist per class
    python -m web_bots.headless host --game mots --mode personalities \\
        --host-seat mara --seats boba,jan,imp_commando --relay ... --data "/path/to/MotS" ...

Hosting on the public Jedi Knight Zone relay lists the room publicly and its
matches reach the public leaderboard, so it also needs --public-room.
Every seat writes its companion credential; ``headless.json`` in the run
directory lists them for bots.coach_seat. Wren (AI collaborator, via Grok Bot).
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
from dataclasses import dataclass
from functools import cached_property
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

from aiohttp import web
from bots.settings import STOCK_EPISODES
from web_bots.join_room import (GAME_CHOICES, ZONE_RELAY, archive_default_map, episode_file, jk1_join_rules,
                                join_rules, list_games, mots_join_rules, relay_url, select_room, verify_room_mod)
from web_bots.mods import parse_mod_gobs, resolve_mod_mount
from web_bots.serve import (ARENA_MODES, CTF_MODES, HERE, HIT_RULES, MODES, MOTS_MODES, NF_SABER_ENTRY_HELP,
                            ROOM_PLAYERS, SABER_COLORS, Host, assign_seat_teams, optional_game_file,
                            parse_personalities, parse_saber_colors, parse_sbx_styles, parse_seat_teams, personality_map,
                            seat_personalities, seat_team_map, validate_tactics_model)

MAX_BOTS = 11
SOFTWARE_GL = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
HARDWARE_GL = ["--use-gl=angle", "--use-angle=gl", "--ignore-gpu-blocklist", "--enable-gpu-rasterization",
               "--disable-gpu-sandbox"]
QUIET = ["--disable-background-timer-throttling", "--disable-renderer-backgrounding",
         "--disable-backgrounding-occluded-windows", "--autoplay-policy=no-user-gesture-required",
         "--mute-audio", "--no-first-run", "--no-default-browser-check"]


@dataclass(frozen=True)
class HostedRoom:
    relay: str
    seat: str
    max_players: int
    level: str
    room: str
    episode: str = "JK1MP"
    episode_file: Path | None = None
    score_limit: int = 0
    cycle_maps: bool = False
    game: str = "jk1"

    @cached_property
    def content_identity(self):
        from bots.jhs_roof import episode_identity
        return episode_identity(self.episode_file, self.level)

    def public(self):
        return {"relay": self.relay, "seat": self.seat, "max_players": self.max_players,
                "episode": self.episode, "map": self.level, "room": self.room, "netcode": 2,
                **({"score_limit": self.score_limit} if self.score_limit else {}),
                **({"cycle_maps": True} if self.cycle_maps else {}),
                **({"game": "mots"} if self.game == "mots" else {}),
                **self.content_identity}


def parse_seats(text, *, host_seat=None, max_players=None):
    seats = [s for s in (text or "").split(",") if s]
    if host_seat is None and not seats:
        raise ValueError("Specify at least one seat.")
    if len(set(seats)) != len(seats):
        raise ValueError("Each seat may appear once.")
    unknown = [s for s in seats if s not in ROOM_PLAYERS]
    if unknown:
        raise ValueError("Unknown seats: " + ", ".join(unknown) + ". Choose from " + ", ".join(ROOM_PLAYERS) + ".")
    if host_seat is not None and host_seat in seats:
        raise ValueError("The host seat is started separately; leave it out of --seats.")
    total = len(seats) + (host_seat is not None)
    if total > MAX_BOTS:
        raise ValueError(f"At most {MAX_BOTS} bots per launcher.")
    if max_players is not None and total > max_players:
        raise ValueError("More bots than the room has player slots.")
    return seats


# MotS host defaults: (episode, map) per mode; sabers prefer JKM_SABER when installed.
MOTS_MAPS = {"jkm_mp": "mdm02_freezer.jkl", "jkm_kfy": "k1.jkl", "jkm_saber": "MSB1_Home.jkl"}


def mots_host_defaults(mode, data):
    """(episode, map) for a MotS host with no --episode."""
    if mode == "ktfy":
        return "JKM_KFY", MOTS_MAPS["jkm_kfy"]
    if mode in ("ff-sabers", "nf-sabers") and data is not None and optional_game_file(data, "episode/JKM_SABER.goo"):
        return "JKM_SABER", MOTS_MAPS["jkm_saber"]
    return "JKM_MP", MOTS_MAPS["jkm_mp"]


def infer_host_game(args):
    """--game for host: explicit, else mots for MotS modes / JKM episodes / --personalities."""
    if args.game:
        return args.game
    episode = (args.episode or (args.episode_gob.stem if args.episode_gob else "") or "")
    if (args.mode in MOTS_MODES or episode.casefold().startswith("jkm")
            or (args.episode_gob and args.episode_gob.suffix.casefold() == ".goo")):
        return "mots"
    return "jk1"


def run_personalities(items, roster, mode, active=False):
    """The whole roster's seat -> class map (each Host gets it), or None when Personalities is off.

    Computed once across every seat so the balanced rotation spans the room,
    not each single-seat Host.
    """
    overrides = personality_map(items, roster) if items else ({} if active else None)
    if not (mode == "personalities" or (mode == "ktfy" and overrides is not None)):
        return None
    return seat_personalities(roster, mode, overrides)


def run_seat_teams(items, roster, mode):
    """Whole-roster seat -> '1'|'2' map for JK1 CTF modes, else None.

    Computed once across [host_seat, *join_seats] (or joining seats) so the
    default alternating 2v2 Red/Gold split spans the room rather than one seat.
    """
    overrides = seat_team_map(items, roster) if items else None
    if mode not in CTF_MODES:
        if overrides is not None:
            raise ValueError("--seat-teams requires a CTF room (--mode ctf or nf-ctf).")
        return None
    return assign_seat_teams(roster, overrides)


def find_hosted(games, room_name, max_players):
    hits = [g for g in games if isinstance(g, dict) and g.get("name") == room_name
            and g.get("max") == max_players and type(g.get("id")) is int]
    if len(hits) != 1:
        return None
    return hits[0]["id"]


def game_window_complete(window, seats, seconds):
    """Measure each owner's clock from the first shared, fresh observation."""
    for ident, seat in seats.items():
        stamp = seat["game_time"]
        if stamp is None or not math.isfinite(stamp):
            raise ValueError(f"Missing native game time for {ident}.")
        owner = window.setdefault(ident, dict(start=stamp, end=stamp, world_epoch=seat["world_epoch"]))
        if owner["world_epoch"] != seat["world_epoch"] or stamp < owner["end"]:
            raise ValueError(f"{ident}'s world or game clock changed during the measured window.")
        owner["end"] = stamp
    return bool(window) and all(owner["end"] - owner["start"] >= seconds for owner in window.values())


class Launcher:
    def __init__(self, args):
        self.args, self.hosts, self.runners, self.seats = args, {}, {}, {}
        stamp = time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
        self.run = Path(args.runtime).resolve() / ("headless-" + stamp)
        self.run.mkdir(parents=True)
        self.status_log = (self.run / "status.jsonl").open("a", encoding="utf-8")
        self.xvfb = None
        self.started = time.monotonic()
        self.manifest = {"relay": args.relay, "display": args.display, "seats": {}, "started": time.time()}
        self.personalities = getattr(args, "personality_overrides", None)
        self.seat_teams = getattr(args, "seat_team_overrides", None)
        if getattr(args, "game", None) == "mots":
            self.manifest["game"] = "mots"
            if self.personalities is not None:
                self.manifest["personalities"] = self.personalities
        if self.seat_teams is not None:
            self.manifest["seat_teams"] = self.seat_teams
        if getattr(args, "mod_mount", None) is not None:
            self.manifest["mod"] = args.mod_mount.public()
        if getattr(args, "sbx_styles", None):
            self.manifest["sbx_styles"] = dict(args.sbx_styles)
        if getattr(args, "practice_rate", None):
            self.manifest["practice_rate"] = args.practice_rate

    def log(self, **fields):
        line = json.dumps(dict(t=round(time.monotonic() - self.started, 1), **fields), sort_keys=True)
        print(line, flush=True)

    def save(self):
        temp = self.run / "headless.json.tmp"
        temp.write_text(json.dumps(self.manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(temp, self.run / "headless.json")

    async def add_host(self, ident, host, role):
        runner = web.AppRunner(host.app(), access_log=None, shutdown_timeout=1.)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        host.set_port(runner.addresses[0][1])
        self.hosts[ident], self.runners[ident] = host, runner
        self.manifest["seats"][ident] = {
            "role": role, "page": host.url + "/bot/" + ident + ("?netlog" if self.args.netlog else ""),
            "status": host.url + "/status",
            "companion_credential": str((host.runtime / "companion" / (ident + ".json")).resolve()),
            "engine_credential": str((host.secrets_dir / (ident + ".json")).resolve()),
            "run": str((host.runtime / "run.json").resolve())}
        self.save()

    async def open_browser(self, pw):
        env = dict(os.environ)
        crashes = self.run / "crashes"
        crashes.mkdir(exist_ok=True)
        env["CHROME_LOG_FILE"] = str(self.run / "chrome.log")
        headless = self.args.display == "headless"
        if not headless:
            if not shutil.which("Xvfb"):
                raise ValueError("--display xvfb needs Xvfb installed.")
            display = ":" + str(self.args.xvfb_display or (90 + os.getpid() % 300))
            self.xvfb = subprocess.Popen(["Xvfb", display, "-screen", "0", "1280x800x24", "-nolisten", "tcp"],
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            await asyncio.sleep(1.0)
            env["DISPLAY"] = display
        extra = ["--enable-logging", f"--crash-dumps-dir={crashes}"]
        if self.args.raster_threads > 0:
            extra.append(f"--num-raster-threads={self.args.raster_threads}")
        gl_flags = SOFTWARE_GL if self.args.software_gl else list(HARDWARE_GL)
        if not self.args.software_gl:
            wsl_lib = Path("/usr/lib/wsl/lib")
            if wsl_lib.is_dir() and Path("/dev/dxg").exists():
                prev_ld = env.get("LD_LIBRARY_PATH", "")
                if str(wsl_lib) not in prev_ld.split(":"):
                    env["LD_LIBRARY_PATH"] = f"{wsl_lib}:{prev_ld}" if prev_ld else str(wsl_lib)
                env.setdefault("GALLIUM_DRIVER", "d3d12")
                if (wsl_lib / "libnvwgf2umx.so").exists():
                    env.setdefault("MESA_D3D12_DEFAULT_ADAPTER_NAME", "NVIDIA")
                if headless and Path("/tmp/.X11-unix/X0").exists():
                    env.setdefault("DISPLAY", ":0")
                    headless = False
                    extra.extend(["--no-sandbox", "--window-position=-32000,-32000"])
        browser = await pw.chromium.launch(
            executable_path=str(self.args.chrome), headless=headless, env=env,
            args=QUIET + extra + gl_flags)
        browser.on("disconnected", lambda: self.log(event="browser_disconnected"))
        return browser

    async def open_seat(self, browser, ident):
        host = self.hosts[ident]
        page_url = self.manifest["seats"][ident]["page"]
        ctx = await browser.new_context(viewport={"width": self.args.width, "height": self.args.height},
                                        device_scale_factor=1)
        page = await ctx.new_page()
        custom_episode = bool(self.args.episode_gob) or (
            getattr(self.args, "episode", "JK1MP") or "JK1MP"
        ).casefold() not in STOCK_EPISODES
        if host.hosted and self.args.relay == ZONE_RELAY and self.args.public_room and (
            host.model or custom_episode
        ):
            from web_bots.spectator_roster import ZoneRosterPublisher
            publisher = ZoneRosterPublisher(page, page_url, lambda: self.manifest.get("room_id"), self.log)
            await page.expose_binding("adjoinPublishZoneRoster", publisher.requested)
        token = host.tokens[ident]
        init_js = ("if(window===top && location.href===" + json.dumps(page_url) +
                   ") window.__JK_BOT_TOKEN=" + json.dumps(token) + ";")
        if getattr(self.args, "practice_rate", None):
            init_js += ("if(window===top && location.href===" + json.dumps(page_url) +
                        ") window.adjoinPracticeRate=" + str(self.args.practice_rate) + ";")
        if self.args.fps_cap > 0:
            min_ms = 1000.0 / self.args.fps_cap
            init_js += (
                "(()=>{const m=" + f"{min_ms:.3f}" + ",o=window.requestAnimationFrame.bind(window);let l=0;"
                "window.requestAnimationFrame=cb=>o(t=>{if(!l||t-l>=m-1){l=t;cb(t);}else{window.requestAnimationFrame(cb);}});})();"
            )
        await page.add_init_script(init_js)
        console = (self.run / (ident + ".console.log")).open("a", encoding="utf-8")
        def note(kind, text):
            text = re.sub(r"([?&]up=)[0-9a-fA-F]+", r"\1[redacted]", str(text).replace(token, "[redacted]"))
            # Movement reports end with saber input counters. Keep the whole
            # native report while retaining a bound on arbitrary page output.
            limit = 4096 if text.startswith("BOT_MOVE ") else 800
            console.write(f"{time.monotonic()-self.started:8.2f} {kind} {text[:limit]}\n"); console.flush()
            if "BOT_WEB_HOST " in text:
                self.seats[ident]["hosted"] = True
            if "BOT_JOIN_REJECTED" in text:
                self.seats[ident]["rejected"] = text[:200]
        page.on("console", lambda m: note(m.type, m.text))
        page.on("pageerror", lambda e: note("pageerror", e))
        page.on("crash", lambda: (note("crash", "page crashed"), self.seats[ident].update(crashed=True)))
        page.on("close", lambda: (note("close", "page closed"), self.seats[ident].update(closed=True)))
        self.seats[ident] = {"ctx": ctx, "page": page, "hosted": False, "rejected": None, "crashed": False, "closed": False}
        await page.goto(page_url, wait_until="domcontentloaded", timeout=30000)

    def seat_status(self, ident):
        host = self.hosts[ident]
        host.hub.pump()
        with host.hub.lock:
            bot = host.hub.bots[ident]
            state = bot.state or {}
            fresh = bot.state is not None and host.hub.clock() - bot.observed <= 3
            world = bot.world
        seat = host.seats[ident]
        return {"joined": bool(fresh), "stage": seat["stage"], "world_epoch": world,
                "hit_rules": seat.get("hit_rules"),
                "game_time": state.get("game_time"), "kills": state.get("kills"),
                "deaths": state.get("deaths"), "health": state.get("health"),
                "renderer": (seat.get("graphics") or {}).get("renderer"),
                "navigation_discarded": seat["nav_dropped"]}

    async def wait_joined(self, ident, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.seat_status(ident)
            if status["joined"]:
                return True
            if status["stage"] == "failed" or self.seats[ident].get("rejected"):
                return False
            await asyncio.sleep(0.5)
        return False

    async def pump(self, until, *, browser=None, watch_seat=None, drop_grace=20.0, game_seconds=None):
        next_status = 0
        dropped_since = None
        window = {}
        wall_start = None
        while time.monotonic() < until:
            for host in self.hosts.values():
                host.hub.pump()
                host.expire_capture()
            if browser is not None and not browser.is_connected():
                self.log(event="abort", reason="browser_disconnected")
                raise RuntimeError("Chrome browser disconnected.")
            if watch_seat and watch_seat in self.seats:
                s = self.seats[watch_seat]
                if s.get("crashed") or s.get("closed"):
                    self.log(event="abort", reason="watch_seat_crashed", seat=watch_seat)
                    raise RuntimeError(f"Seat {watch_seat} crashed or closed.")
            if watch_seat and watch_seat in self.hosts:
                hseat = self.hosts[watch_seat].seats.get(watch_seat)
                if hseat and hseat.get("stage") == "failed":
                    self.log(event="abort", reason="watch_seat_failed", seat=watch_seat)
                    raise RuntimeError(f"Seat {watch_seat} entered failed stage.")
            now = time.monotonic()
            if game_seconds is not None or now >= next_status:
                row = {ident: self.seat_status(ident) for ident in self.hosts}
            if game_seconds is not None and all(s["joined"] for s in row.values()):
                if not window:
                    wall_start = now
                if game_window_complete(window, row, game_seconds):
                    result = dict(requested_game_seconds=game_seconds, wall_seconds=now-wall_start, owners=window)
                    self.manifest["game_window"] = result
                    self.save()
                    self.log(event="game_window_complete", **result)
                    return
            if now >= next_status:
                next_status = time.monotonic() + 5
                self.status_log.write(json.dumps({"t": round(time.monotonic() - self.started, 1), "seats": row}) + "\n")
                self.status_log.flush()
                if watch_seat and watch_seat in row:
                    if row[watch_seat].get("stage") == "failed":
                        self.log(event="abort", reason="watch_seat_failed", seat=watch_seat)
                        raise RuntimeError(f"Seat {watch_seat} entered failed stage.")
                    if row[watch_seat]["joined"]:
                        dropped_since = None
                    else:
                        dropped_since = dropped_since or time.monotonic()
                        if time.monotonic() - dropped_since >= drop_grace:
                            self.log(event="abort", reason="watch_seat_dropped", seat=watch_seat)
                            raise RuntimeError(f"Seat {watch_seat} stopped reporting state for {drop_grace:.0f}s.")
            await asyncio.sleep(0.05)
        if game_seconds is not None:
            self.log(event="abort", reason="game_clock_timeout", owners=window)
            raise RuntimeError("The requested game-clock window did not finish on all owners.")

    async def join_seats(self, browser, room_id, seats):
        games = await list_games(self.args.relay)
        results = {}
        game = getattr(self.args, "game", None) or "jk1"
        host_mode = self.args.command == "host"
        rules = (self.args.mode, self.args.mode in MODES) if host_mode else None
        personalities = self.personalities if host_mode else None
        seat_teams = self.seat_teams if host_mode else None
        mod_mount = getattr(self.args, "mod_mount", None)
        allow_mod = bool(
            getattr(self.args, "allow_mod", False)
            or mod_mount is not None
            or self.args.model_gob is not None
            or getattr(self.args, "mod_pack", None) is not None
            or getattr(self.args, "mod_dir", None) is not None
            or getattr(self.args, "mod_gobs", None)
        )
        for ident in seats:
            spec = SimpleNamespace(data=self.args.data, room_id=room_id, seat=ident, relay=self.args.relay,
                                   episode_gob=self.args.episode_gob, allow_mod=allow_mod,
                                   game=game)
            room = select_room(games, spec)
            if mod_mount is None and (self.args.model_gob or getattr(self.args, "mod_pack", None)
                                      or getattr(self.args, "mod_dir", None) or getattr(self.args, "mod_gobs", None)):
                mod_mount = resolve_mod_mount(
                    model_gob=self.args.model_gob,
                    mod_pack=getattr(self.args, "mod_pack", None),
                    mod_dir=getattr(self.args, "mod_dir", None),
                    mod_gobs=getattr(self.args, "mod_gobs", None),
                    mod_name=getattr(self.args, "mod_name", None),
                    data_dir=self.args.data,
                    game=room.game,
                )
            if rules is None:
                if room.game == "mots":
                    detail = await mots_join_rules(room, self.args.sabers_only)
                    rules = (detail["mode"], detail["learn"])
                    personalities = run_personalities(getattr(self.args, "personalities", None), list(seats),
                                                      detail["mode"], active=detail["personalities"])
                else:
                    detail = await jk1_join_rules(room, self.args.sabers_only)
                    rules = (detail["mode"], detail["learn"])
                    seat_teams = run_seat_teams(getattr(self.args, "seat_teams", None), list(seats), rules[0])
                verify_room_mod(detail.get("tail"), mod_mount, advertised_mod=room.mod_name)
                self.manifest["mode"] = rules[0]
                if mod_mount is not None:
                    self.manifest["mod"] = mod_mount.public()
                if personalities is not None:
                    self.manifest["personalities"] = personalities
                if seat_teams is not None:
                    self.manifest["seat_teams"] = seat_teams
            host = Host(self.args.data, self.args.engine_dir, self.run / ident, str(room_id), None, self.args.companion_chat,
                        rules[0], nf_saber_entry=self.args.nf_saber_entry, learn_navigation=rules[1], practice_rate=getattr(self.args, "practice_rate", None),
                        adaptive_lily=self.args.adaptive_lily and ident == "lily", external=room,
                        red_sabers=self.args.red_sabers, saber_colors=getattr(self.args, "saber_colors", None),
                        taunts=not self.args.no_taunts,
                        joiner_no_render=self.args.joiner_no_render,
                        tactics_model=self.args.tactics_model,
                        mod_mount=mod_mount,
                        sbx=getattr(self.args, "sbx", None),
                        sbx_style=getattr(self.args, "sbx_style", None),
                        sbx_styles=getattr(self.args, "sbx_styles", None),
                        **({"seat_teams": seat_teams} if seat_teams is not None else {}),
                        **({"game": room.game, "personalities": personalities} if room.game == "mots" else {}))
            await self.add_host(ident, host, "join")
            await self.open_seat(browser, ident)
            ok = await self.wait_joined(ident, self.args.join_timeout)
            results[ident] = ok
            self.manifest["seats"][ident]["joined"] = ok
            self.save()
            self.log(event="seat", seat=ident, joined=ok, rejected=self.seats[ident].get("rejected"))
            if ok:
                games = await list_games(self.args.relay)  # the next seat checks the updated slot count
        return results

    async def main(self):
        from playwright.async_api import async_playwright
        a = self.args
        self.log(event="run", dir=str(self.run), relay=a.relay, display=a.display)
        async with async_playwright() as pw:
            browser = await self.open_browser(pw)
            try:
                if a.command == "host":
                    archive = episode_file(a.data, a.episode, a.map, a.episode_gob, a.game)
                    hosted = HostedRoom(a.relay, a.host_seat, a.max_players, a.map, a.room_name, a.episode, archive,
                                        score_limit=a.score_limit, cycle_maps=a.cycle_maps, game=a.game)
                    host_mod = getattr(a, "mod_mount", None)
                    host = Host(a.data, a.engine_dir, self.run / a.host_seat, a.room_name, None, a.companion_chat, a.mode,
                                practice_rate=a.practice_rate,
                                adaptive_lily=a.adaptive_lily and a.host_seat == "lily", hosted=hosted,
                                red_sabers=a.red_sabers, saber_colors=getattr(a, "saber_colors", None),
                                taunts=not a.no_taunts, private_duels=a.private_duels,
                                hit_rules=a.hit_rules, nf_saber_entry=a.nf_saber_entry,
                                tactics_model=a.tactics_model,
                                score_limit=a.score_limit, cycle_maps=a.cycle_maps,
                                mod_mount=host_mod,
                                sbx=getattr(a, "sbx", None),
                                sbx_style=getattr(a, "sbx_style", None),
                                sbx_styles=getattr(a, "sbx_styles", None),
                                **({"seat_teams": self.seat_teams} if self.seat_teams is not None else {}),
                                **({"game": "mots", "personalities": self.personalities} if a.game == "mots" else {}))
                    self.manifest["hosted"] = hosted.public()
                    self.manifest["hosted"]["requested_hit_rules"] = a.hit_rules
                    await self.add_host(a.host_seat, host, "host")
                    await self.open_seat(browser, a.host_seat)
                    ok = await self.wait_joined(a.host_seat, a.join_timeout)
                    room_id = None
                    deadline = time.monotonic() + 30
                    while ok and room_id is None and time.monotonic() < deadline:
                        room_id = find_hosted(await list_games(a.relay), a.room_name, a.max_players)
                        if room_id is None:
                            await asyncio.sleep(1)
                    self.manifest["room_id"] = room_id
                    self.manifest["seats"][a.host_seat]["joined"] = ok
                    self.save()
                    self.log(event="hosted", seat=a.host_seat, joined=ok, room_id=room_id,
                             max_players=a.max_players, map=a.map, mode=a.mode)
                    if not ok or room_id is None:
                        raise RuntimeError("The host seat did not open a listed room.")
                else:
                    room_id = a.room_id
                    self.manifest["room_id"] = room_id
                joined = await self.join_seats(browser, room_id, a.seat_list)
                game_seconds = getattr(a, "game_seconds", None)
                if game_seconds is not None and not all(joined.values()):
                    raise RuntimeError("The game-clock window requires all requested owners to join.")
                watchdog = a.seconds
                duration = dict(seconds=a.seconds)
                if game_seconds is not None:
                    watchdog = 30 + 2 * game_seconds / (a.practice_rate or 1)
                    duration = dict(game_seconds=game_seconds, wall_timeout_seconds=watchdog)
                self.log(event="playing", manifest=str(self.run / "headless.json"), **duration)
                watch, drop_grace = host_watch_policy(a)
                await self.pump(time.monotonic() + watchdog, browser=browser, watch_seat=watch,
                                drop_grace=drop_grace, game_seconds=game_seconds)
                for ident, seat in self.seats.items():
                    with contextlib.suppress(Exception):
                        await seat["page"].screenshot(path=str(self.run / (ident + "-final.png")), timeout=5000)
            finally:
                for seat in self.seats.values():
                    with contextlib.suppress(Exception):
                        await seat["ctx"].close()   # closing the page = the bot leaves the game
                with contextlib.suppress(Exception):
                    await browser.close()

    async def close(self):
        final = {ident: self.seat_status(ident) for ident in self.hosts}
        self.manifest["final"] = final
        self.save()
        for ident, runner in self.runners.items():
            with contextlib.suppress(Exception):
                await runner.cleanup()
            self.hosts[ident].close()
        if self.xvfb:
            self.xvfb.terminate()
        self.status_log.close()


def host_watch_policy(args):
    """Always watch the host seat so a trapped/dead host never leaves a phantom room."""
    if getattr(args, "command", None) != "host":
        return None, 20.0
    exit_on_drop = getattr(args, "exit_on_drop", True)
    cycle_maps = getattr(args, "cycle_maps", False)
    drop_grace = 90.0 if (not exit_on_drop or cycle_maps) else 20.0
    return args.host_seat, drop_grace


def build_parser():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    join = sub.add_parser("join", help="Add bot seats to an open listed room.")
    host = sub.add_parser("host", help="One bot hosts a room; the other seats join it.")
    for c in (join, host):
        c.add_argument("--relay", default=ZONE_RELAY)
        c.add_argument("--seats", required=True, help="Comma-separated joining seats, e.g. red,lilivane,biddy.")
        c.add_argument("--data", type=Path, required=True)
        c.add_argument("--runtime", type=Path, required=True)
        c.add_argument("--engine-dir", type=Path, default=HERE.parent / "bin/bots-jkweb")
        c.add_argument("--episode-archive", "--episode-gob", dest="episode_gob", type=Path,
                       help="Locally owned episode .gob (JK) or .goo (MotS).")
        c.add_argument("--personalities", type=parse_personalities, default=None,
                       help="MotS Personalities classes: seat=class,... or jedi,bounty,scout,soldier in seat order "
                            "(host seat first). Unlisted seats use their specialist class or a balanced rotation.")
        c.add_argument("--seat-teams", type=parse_seat_teams, default=None,
                       help="JK1 CTF team assignments (1/red or 2/gold): seat=team,... or a positional list "
                            "(host seat first). Defaults to alternating 1,2,1,2 across the room.")
        c.add_argument("--nf-saber-entry", action="store_true", help=NF_SABER_ENTRY_HELP)
        c.add_argument("--adaptive-lily", action="store_true")
        duration = c.add_mutually_exclusive_group()
        duration.add_argument("--seconds", type=float, default=600, help="Wall seconds after the join phase.")
        if c is host:
            duration.add_argument("--game-seconds", type=float,
                                  help="Stop after every requested seat advances this many native game seconds.")
        c.add_argument("--join-timeout", type=float, default=180)
        c.add_argument("--display", choices=("headless", "xvfb"), default="headless")
        c.add_argument("--xvfb-display", type=int)
        c.add_argument("--chrome", type=Path, default=Path(shutil.which("google-chrome") or "/usr/bin/google-chrome"))
        c.add_argument("--software-gl", action=argparse.BooleanOptionalAction, default=True,
                       help="Render WebGL through SwiftShader (default; pass --no-software-gl for hardware GPU).")
        c.add_argument("--joiner-no-render", action=argparse.BooleanOptionalAction, default=True,
                       help="Skip 3D WebGL rasterization on non-host joining bot seats (host always renders full 3D).")
        c.add_argument("--width", type=int, default=480)
        c.add_argument("--height", type=int, default=300)
        c.add_argument("--netlog", action="store_true",
                       help="Open seats with ?netlog: every engine network-log line goes to the console log.")
        c.add_argument("--fps-cap", type=float, default=0.0, help="Throttle requestAnimationFrame to N fps (0 = uncapped).")
        c.add_argument("--raster-threads", type=int, default=0, help="Chromium --num-raster-threads (0 = default).")
        c.add_argument("--exit-on-drop", action=argparse.BooleanOptionalAction, default=True,
                       help="Exit non-zero if Chrome disconnects or the host seat crashes/drops.")
        c.add_argument("--companion-chat", action="store_true", help="Allow an attached local coach to reply in public game chat.")
        c.add_argument("--no-taunts", action="store_true", help="Silence automatic character lines.")
        c.add_argument("--model-gob", "--model-archive", dest="model_gob", type=Path,
                       help="A -path mod GOB/GOO loaded by every seat (jkmods/companion); seats whose roster body it "
                            "carries wear it. The host's JKWeb shares it with joiners and spectators in-game.")
        c.add_argument("--mod-pack", type=Path, default=None,
                       help="JKWeb packed mod GOB/GOO unpacked into every seat's -path folder (exact JKMD fingerprint).")
        c.add_argument("--mod-dir", type=Path, default=None,
                       help="Unpacked -path mod directory mounted into every seat in sorted load order.")
        c.add_argument("--mod-gobs", action="extend", nargs="+", default=None,
                       help="Ordered mod GOB/GOO files (highest priority first) combined with JKWeb overlay rules.")
        c.add_argument("--mod-name", default=None,
                       help="Optional JKMD lobby display name for the mounted mod (<= 63 ASCII chars).")
        c.add_argument("--sbx", choices=("auto", "on", "off"), default=None,
                       help="Optional SBX bot policy override (default: engine auto-detect).")
        c.add_argument("--sbx-style", default=None,
                       help="Optional global SBX saber stance/style override passed as JK_BOT_SBX_STYLE.")
        c.add_argument("--sbx-styles", type=parse_sbx_styles, default=None,
                       help="Optional per-seat seat=style,... SBX overrides (e.g. lily=dual-reverse,t800=single-jerec).")
        c.add_argument("--tactics-model", type=Path, default=None,
                       help="Optional RED_TACTICS_V2/V3 weights file (<= 64 KB) mounted into every seat.")
        c.add_argument("--red-sabers", type=lambda t: tuple(x for x in t.split(",") if x), default=("lily",),
                       help="Comma-separated seats with a red saber (saberred1/0.mat); the rest use canon or green.")
        c.add_argument("--saber-colors", type=parse_saber_colors, default=None,
                       help="Optional seat=color,... saber overrides (" + ", ".join(SABER_COLORS) + ").")
    join.add_argument("--room-id", type=int, required=True)
    join.add_argument("--game", choices=GAME_CHOICES, default="auto",
                      help="Room game: auto (Jedi Knight or Mysteries of the Sith), jk1 or mots.")
    join.add_argument("--allow-mod", action="store_true",
                      help="Allow joining a modded room (implied when --mod-pack/--mod-dir/--mod-gobs/--model-gob is set).")
    join.add_argument("--sabers-only", action="store_true")
    host.add_argument("--room-name", default="Canyon_" + secrets.token_hex(3))
    host.add_argument("--host-seat", default="lily", choices=tuple(ROOM_PLAYERS))
    host.add_argument("--max-players", type=int, default=12)
    host.add_argument("--game", choices=("jk1", "mots"), default=None,
                      help="jk1 (default) or mots; inferred as mots for --mode personalities/ktfy or a JKM* episode.")
    host.add_argument("--episode", help="Host JK1MP, JK1CTF, JKM_MP, JKM_KFY, JKM_SABER, or the basename of a "
                                        "locally owned episode GOB/GOO.")
    host.add_argument("--map", help="JKL inside the episode. Defaults to m10.jkl in JK1MP, c1.jkl in JK1CTF, "
                                    "mdm02_freezer.jkl in JKM_MP, k1.jkl in JKM_KFY or MSB1_Home.jkl in JKM_SABER.")
    host.add_argument("--mode", choices=MODES, default="ff-guns",
                      help="ff-guns hosts Jedi rank 8 (full Force); ctf/nf-ctf host JK1 CTF; personalities/ktfy are MotS-only.")
    host.add_argument("--private-duels", action="store_true", help="Allow ordinary JKWeb saber challenges in this hosted free-for-all.")
    host.add_argument("--hit-rules", choices=HIT_RULES, default="classic", help="Host's JKWeb hit registration rule (default: classic).")
    host.add_argument("--score-limit", type=int, default=0,
                      help="Optional kill/score limit per map (0 = no limit, 1..999 = stock MULTIMODEFLAG_SCORELIMIT).")
    host.add_argument("--cycle-maps", action="store_true",
                      help="Advance to the next map in the episode when a limit is hit instead of ending after one map.")
    host.add_argument("--practice-rate", type=int, choices=(1, 2, 4),
                      help="Run a private fixed-step practice engine at 1×, 2× or 4× on a loopback relay.")
    host.add_argument("--public-room", action="store_true",
                      help="Required to host on the public Jedi Knight Zone relay (listed, on its leaderboard).")
    return p


def validate(args, parser):
    try:
        relay_url(args.relay)
        if args.tactics_model is not None:
            validate_tactics_model(args.tactics_model)
        if args.command == "host":
            if args.game_seconds is not None and (not math.isfinite(args.game_seconds) or args.game_seconds <= 0):
                raise ValueError("--game-seconds must be a positive finite duration")
            if args.practice_rate:
                if urlsplit(args.relay).hostname not in ("127.0.0.1", "::1") or args.public_room:
                    raise ValueError("--practice-rate requires a private loopback relay.")
                try:
                    record = json.loads((args.engine_dir / "practice-clock.json").read_bytes())
                    if args.practice_rate not in record.get("supported_rates", [1, 2]):
                        raise ValueError("This private engine build does not support the requested practice rate.")
                    if any(hashlib.sha256((args.engine_dir/n).read_bytes()).hexdigest() != record["files"][n]
                           for n in ("openjkdf2.wasm", "openjkdf2.js")):
                        raise ValueError("Private practice engine files differ from the build receipt.")
                except (OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
                    raise ValueError("--practice-rate needs a relinked --engine-dir with a practice-clock.json receipt.") from exc
            if args.relay == ZONE_RELAY and not args.public_room:
                raise ValueError("Hosting on the public Jedi Knight Zone relay lists the room publicly and "
                                 "reports matches to its leaderboard. Add --public-room to confirm.")
            if not 2 <= args.max_players <= 16:
                raise ValueError("--max-players must be 2..16.")
            if not 0 <= args.score_limit <= 999:
                raise ValueError("--score-limit must be 0..999.")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,31}", args.room_name):
                raise ValueError("--room-name: 1..31 letters, digits, _ or -.")
            args.game = infer_host_game(args)
            if args.game != "mots" and args.mode in MOTS_MODES:
                raise ValueError("--mode personalities and ktfy need --game mots.")
            if args.game != "jk1" and args.mode in CTF_MODES:
                raise ValueError("--mode ctf and nf-ctf need --game jk1.")
            if args.game == "mots" and not args.episode and not args.episode_gob:
                args.episode, default_map = mots_host_defaults(args.mode, args.data)
                args.map = args.map or default_map
            if args.episode and args.episode.lower().endswith((".gob", ".goo")):
                args.episode = args.episode[:-4]
            default_ep = "JK1CTF" if args.mode in CTF_MODES else "JK1MP"
            args.episode = args.episode or (args.episode_gob.stem if args.episode_gob else default_ep)
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,31}", args.episode):
                raise ValueError("--episode must be a GOB basename, such as JK1CTF.")
            args.map = args.map or {"jk1mp": "m10.jkl", "jk1ctf": "c1.jkl", **MOTS_MAPS}.get(args.episode.casefold())
            if not args.map and args.episode_gob and args.episode_gob.is_file():
                args.map = archive_default_map(args.episode_gob)
            if not args.map or not re.fullmatch(r"[A-Za-z0-9_-]{1,26}\.jkl", args.map, re.I):
                raise ValueError("--map must identify a JKL inside the selected episode.")
            args.map = args.map[:-4] + ".jkl"
            args.seat_list = parse_seats(args.seats, host_seat=args.host_seat, max_players=args.max_players)
            args.personality_overrides = None
            args.seat_team_overrides = None
            if args.game == "mots":
                if args.seat_teams:
                    raise ValueError("--seat-teams needs a Jedi Knight CTF room (--game jk1).")
                if args.personalities and args.mode not in MOTS_MODES:
                    raise ValueError("--personalities needs --mode personalities or ktfy (ranked modes play Jedi only).")
                args.personality_overrides = run_personalities(args.personalities, [args.host_seat] + args.seat_list,
                                                               args.mode)
            else:
                if args.personalities:
                    raise ValueError("--personalities needs a Mysteries of the Sith room (--game mots).")
                args.seat_team_overrides = run_seat_teams(args.seat_teams, [args.host_seat] + args.seat_list, args.mode)
        else:
            args.seat_list = parse_seats(args.seats)
            args.seat_team_overrides = None
            if args.personalities:
                if args.game == "jk1":
                    raise ValueError("--personalities needs a Mysteries of the Sith room (--game mots or auto).")
                personality_map(args.personalities, args.seat_list)  # validate seat names early
            if args.seat_teams:
                if args.game == "mots":
                    raise ValueError("--seat-teams needs a Jedi Knight CTF room (--game jk1 or auto).")
                seat_team_map(args.seat_teams, args.seat_list)  # validate seat names early
        args.mod_gobs = parse_mod_gobs(getattr(args, "mod_gobs", None))
        args.mod_mount = None
        if args.command == "host":
            args.mod_mount = resolve_mod_mount(
                model_gob=args.model_gob,
                mod_pack=args.mod_pack,
                mod_dir=args.mod_dir,
                mod_gobs=args.mod_gobs,
                mod_name=args.mod_name,
                data_dir=args.data,
                game=args.game,
            )
        else:
            supplied = sum(bool(x) for x in (args.model_gob, args.mod_pack, args.mod_dir, args.mod_gobs))
            if supplied > 1:
                raise ValueError("Choose only one of --model-gob, --mod-pack, --mod-dir, or --mod-gobs.")
            if args.mod_name and not supplied:
                raise ValueError("--mod-name requires --model-gob, --mod-pack, --mod-dir, or --mod-gobs.")
            if args.mod_pack or args.mod_dir or (supplied and args.game in ("jk1", "mots")):
                args.mod_mount = resolve_mod_mount(
                    model_gob=args.model_gob,
                    mod_pack=args.mod_pack,
                    mod_dir=args.mod_dir,
                    mod_gobs=args.mod_gobs,
                    mod_name=args.mod_name,
                    data_dir=args.data,
                    game=args.game if args.game in ("jk1", "mots") else "jk1",
                )
            elif supplied:
                # Defer game-dependent (.gob vs .goo) resolution until select_room identifies game,
                # while validating that all supplied archive paths exist.
                for p in ([args.model_gob] if args.model_gob else list(args.mod_gobs or ())):
                    if not Path(p).is_file() or Path(p).suffix.lower() not in (".gob", ".goo"):
                        raise ValueError(f"Expected a regular .gob or .goo mod archive: {p}")
        if getattr(args, "sbx_style", None) is not None:
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,31}", args.sbx_style):
                raise ValueError("--sbx-style must be 1..31 ASCII letters, digits, underscores, or hyphens.")
        active_seats = args.seat_list + ([args.host_seat] if args.command == "host" else [])
        if getattr(args, "sbx_styles", None):
            unlisted = [s for s in args.sbx_styles if s not in active_seats]
            if unlisted:
                raise ValueError("--sbx-styles seats are not in this run: " + ", ".join(unlisted) + ".")
        if getattr(args, "saber_colors", None):
            unlisted = [s for s in args.saber_colors if s not in active_seats]
            if unlisted:
                raise ValueError("--saber-colors seats are not in this run: " + ", ".join(unlisted) + ".")
        if args.adaptive_lily and "lily" not in active_seats:
            raise ValueError("--adaptive-lily needs the lily seat.")
    except ValueError as error:
        parser.error(str(error))


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    validate(args, parser)
    async def run():
        launcher = Launcher(args)
        loop = asyncio.get_running_loop()
        task = asyncio.current_task()
        for sig in (signal.SIGINT, signal.SIGTERM):
            with contextlib.suppress(NotImplementedError):
                loop.add_signal_handler(sig, task.cancel)
        try:
            await launcher.main()
        finally:
            await launcher.close()
    try:
        asyncio.run(run())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    except (OSError, ValueError, RuntimeError, TimeoutError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
