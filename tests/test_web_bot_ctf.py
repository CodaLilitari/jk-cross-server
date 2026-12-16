"""JKWeb stock & custom Capture the Flag (--mode ctf / nf-ctf), mixed-case TYPE 8
.gob/.jkl handling, 2v2 Red/Gold team assignment, navigation bank parity, and
join_room CTF room detection."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from bots.navigation_memory import NavigationMemory, navigation_rules, web_navigation_rules
from web_bots import headless as H
from web_bots import join_room as J
from web_bots import serve
from web_bots import spectator_roster as roster
from web_bots.join_room import SelectedRoom

LOCAL = "ws://127.0.0.1:18080/relay"


def _optional_dralctf_gob() -> Path | None:
    raw = os.environ.get("ADJOIN_DRALCTF_GOB")
    if not raw:
        return None
    try:
        path = Path(raw)
        return path if path.is_file() else None
    except OSError:
        return None


DRALCTF_GOB = _optional_dralctf_gob()


def build_gob(path: Path, *, episode_type: int = 8, episode_map: str = "DralCTF.jkl",
              index_map: str = "jkl\\dralctf.jkl", title: str = "Dralloc CTF") -> Path:
    """Build a valid GOB archive whose episode.jk and index entry can differ in case."""
    ep_text = (
        f'"{title}"\r\n\r\nTYPE {episode_type}\r\n\r\nSEQ 1\r\n\r\n'
        f"10:\t0\t1\tLEVEL\t{episode_map}\t0\t0\t-1\t-1\r\n\r\nend\r\n"
    ).encode("latin-1")
    members = [("episode.jk", ep_text), (index_map, b"# synthetic CTF level\n")]
    payload, entries = bytearray(), []
    for name, raw in members:
        entries.append(struct.pack("<II128s", 12 + len(payload), len(raw), name.encode("latin-1")))
        payload.extend(raw)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"GOB " + struct.pack("<II", 20, 12 + len(payload)) + payload +
                     struct.pack("<I", len(entries)) + b"".join(entries))
    return path


def jk1_tree(root: Path, *, with_ctf: bool = False, ctf_filename: str = "JK1CTF.gob") -> Path:
    """Synthetic JK1 install with stock ASSETS and optional JK1CTF.gob."""
    for rel in serve.ASSETS:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"fixture")
    if with_ctf:
        build_gob(root / "episode" / ctf_filename, episode_type=8, episode_map="c1.jkl",
                  index_map="jkl\\c1.jkl", title="Capture The Flag")
    return root


def engine_tree(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "openjkdf2.js").write_text("", encoding="utf-8")
    (root / "openjkdf2.wasm").write_bytes(b"wasm-v159-fixture")
    return root


def lobby_entry(episode: bytes = b"DralCTF", level: bytes = b"DralCTF.jkl",
                flags: int = 0x81, rank: int = 8) -> bytearray:
    raw = bytearray(240)
    raw[88:88 + len(episode)] = episode
    raw[120:120 + len(level)] = level
    struct.pack_into("<I", raw, 228, flags)
    struct.pack_into("<i", raw, 236, rank)
    return raw


class NavigationRulesParityTests(unittest.TestCase):
    def test_ctf_modes_share_native_jk1_rules_banks(self):
        self.assertEqual(web_navigation_rules("ctf", game="jk1"), "ff-guns")
        self.assertEqual(web_navigation_rules("nf-ctf", game="jk1"), "nf-guns")
        self.assertEqual(web_navigation_rules("ctf", game="jk1"),
                         navigation_rules(8, False, True, game="jk", episode="DralCTF", game_flags=0x81))
        self.assertEqual(web_navigation_rules("nf-ctf", game="jk1"),
                         navigation_rules(0, False, False, game="jk", episode="DralCTF", game_flags=0x81))
        for bad_mode in ("ctf", "nf-ctf"):
            with self.assertRaises(ValueError):
                web_navigation_rules(bad_mode, game="mots")

    def test_host_ctf_seats_open_shared_ff_and_nf_guns_databases(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            nav_root = root / "nav"
            data = jk1_tree(root / "jk", with_ctf=True)
            engine = engine_tree(root / "engine")
            with patch.dict(os.environ, {"ADJOIN_NAV_MEMORY": str(nav_root)}):
                ctf_host = serve.Host(data, engine, root / "run-ctf", "CtfRoom", None, False, mode="ctf")
                self.addCleanup(ctf_host.close)
                nf_host = serve.Host(data, engine, root / "run-nf", "NfCtfRoom", None, False, mode="nf-ctf")
                self.addCleanup(nf_host.close)
                self.assertEqual(ctf_host.navigation_rules("lily"), "ff-guns")
                self.assertEqual(nf_host.navigation_rules("lily"), "nf-guns")
                native_bank = NavigationMemory(nav_root, "lily", ctf_host.nav_build, "ff-guns")
                self.assertEqual(ctf_host.nav_memories["lily"].db, native_bank.db)


class TeamAssignmentTests(unittest.TestCase):
    def test_default_2v2_alternates_red_and_gold_across_room_order(self):
        roster_order = ["lily", "t800", "red", "yun"]
        self.assertEqual(serve.assign_seat_teams(roster_order),
                         {"lily": "1", "t800": "2", "red": "1", "yun": "2"})
        self.assertEqual(serve.assign_seat_teams(tuple(serve.SEATS)),
                         {"lily": "1", "boba": "2", "jan": "1", "yun": "2"})

    def test_seat_team_overrides_and_colour_aliases(self):
        roster_order = ["lily", "red", "t800", "yun"]
        items = serve.parse_seat_teams("lily=1,red=red,t800=2,yun=GOLD")
        mapped = serve.seat_team_map(items, roster_order)
        self.assertEqual(mapped, {"lily": "1", "red": "1", "t800": "2", "yun": "2"})
        self.assertEqual(serve.assign_seat_teams(roster_order, mapped),
                         {"lily": "1", "red": "1", "t800": "2", "yun": "2"})

        pos = serve.seat_team_map(serve.parse_seat_teams("gold,red,gold,red"), roster_order)
        self.assertEqual(pos, {"lily": "2", "red": "1", "t800": "2", "yun": "1"})

        # Partial override keeps explicit choice and balances the remaining seats to 2v2.
        balanced = serve.assign_seat_teams(roster_order, {"lily": "2"})
        self.assertEqual(balanced["lily"], "2")
        self.assertEqual(list(balanced.values()).count("1"), 2)
        self.assertEqual(list(balanced.values()).count("2"), 2)

    def test_invalid_team_inputs_rejected(self):
        for bad_text in ("", "lily=3", "lily=blue", "3,1"):
            with self.subTest(bad_text=bad_text), self.assertRaises(Exception):
                serve.parse_seat_teams(bad_text)
        for bad_items in (["unknown=1"], ["lily=1", "lily=2"], ["lily=1", "2"], ["1", "2", "1", "2", "1"]):
            with self.subTest(bad_items=bad_items), self.assertRaises(ValueError):
                serve.seat_team_map(bad_items, ("lily", "red", "t800", "yun"))
        with self.assertRaises(ValueError):
            serve.assign_seat_teams(("lily",), {"nobody": "1"})
        with self.assertRaises(ValueError):
            serve.assign_seat_teams(("lily",), {"lily": "purple"})


class HostAndMixedCaseArchiveTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        nav_env = patch.dict(os.environ, {"ADJOIN_NAV_MEMORY": str(self.root / "nav")})
        nav_env.start()
        self.addCleanup(nav_env.stop)
        self.engine = engine_tree(self.root / "engine")

    async def test_optional_jk1ctf_mount_and_boot_team_env(self):
        # Without JK1CTF.gob installed, Host still boots cleanly with stock ASSETS.
        plain_data = jk1_tree(self.root / "jk-plain", with_ctf=False)
        plain_host = serve.Host(plain_data, self.engine, self.root / "run-plain", "CtfPlain",
                                None, False, mode="ctf")
        self.addCleanup(plain_host.close)
        self.assertEqual([vfs for vfs, _ in plain_host.assets], ["/jk1/" + a for a in serve.ASSETS])

        # With mixed-case episode/jk1ctf.GOB on disk, Host mounts /jk1/episode/JK1CTF.gob once.
        ctf_data = jk1_tree(self.root / "jk-ctf", with_ctf=True, ctf_filename="jk1ctf.GOB")
        self.assertIsNone(J.episode_file(ctf_data, "JK1CTF", "c1.jkl"))
        hosted_ctf = H.HostedRoom(LOCAL, "lily", 8, "c1.jkl", "StockCtf", "JK1CTF", None)
        ctf_host = serve.Host(ctf_data, self.engine, self.root / "run-ctf", "StockCtf", None, False,
                              mode="nf-ctf", hosted=hosted_ctf,
                              seat_teams={"lily": "1", "t800": "2", "red": "1", "yun": "2"})
        self.addCleanup(ctf_host.close)
        vfs_paths = [vfs for vfs, _ in ctf_host.assets]
        self.assertEqual(vfs_paths.count("/jk1/episode/JK1CTF.gob"), 1)

        # Full 4-seat private arena defaults to alternating 1, 2, 1, 2 and writes run.json.
        arena = serve.Host(ctf_data, self.engine, self.root / "run-arena", "ArenaCtf", None, False, mode="ctf")
        self.addCleanup(arena.close)
        async with TestClient(TestServer(arena.app(), host="127.0.0.1")) as cli:
            arena.set_port(cli.port)
            run_manifest = json.loads((arena.runtime / "run.json").read_text(encoding="utf-8"))
            self.assertEqual(run_manifest["mode"], "ctf")
            self.assertEqual(run_manifest["seat_teams"],
                             {"lily": "1", "boba": "2", "jan": "1", "yun": "2"})
            for idx, ident in enumerate(serve.SEATS):
                res = await cli.post(f"/engine/{ident}/boot", json={"instance": "a" * 32},
                                     headers={"Authorization": "Bearer " + arena.tokens[ident]})
                self.assertEqual(res.status, 200)
                boot = await res.json()
                self.assertEqual(boot["env"]["JK_BOT_WEB_MODE"], "ctf")
                self.assertEqual(boot["env"]["JK_BOT_TEAM"], "1" if idx % 2 == 0 else "2")

        # CTF modes reject MotS, and seat_teams rejects non-CTF modes.
        with self.assertRaisesRegex(ValueError, "Jedi Knight"):
            serve.Host(ctf_data, self.engine, self.root / "bad-mots", "Bad", None, False, mode="ctf", game="mots")
        with self.assertRaisesRegex(ValueError, "ctf or nf-ctf"):
            serve.Host(ctf_data, self.engine, self.root / "bad-ffa", "Bad", None, False,
                       mode="ff-guns", seat_teams={"lily": "1"})

    async def test_mixed_case_dralctf_gob_and_jkl_across_headless_and_host(self):
        data = jk1_tree(self.root / "jk", with_ctf=True)
        dral_gob = build_gob(self.root / "maps" / "DralCTF.gob", episode_type=8,
                             episode_map="DralCTF.jkl", index_map="jkl\\dralctf.jkl")

        # Case-insensitive matching for lowercase --episode dralctf --map dralctf.jkl,
        # mixed-case --episode DralCTF --map DralCTF.JKL, and auto-inferred defaults!
        parser = H.build_parser()
        for extra, expected_ep, expected_map in (
            (["--episode", "dralctf", "--episode-gob", str(dral_gob), "--map", "dralctf.jkl"],
             "dralctf", "dralctf.jkl"),
            (["--episode", "DralCTF.gob", "--episode-gob", str(dral_gob), "--map", "DralCTF.JKL"],
             "DralCTF", "DralCTF.jkl"),
            (["--episode-gob", str(dral_gob)],
             "DralCTF", "DralCTF.jkl"),
            ([], "JK1CTF", "c1.jkl"),
        ):
            with self.subTest(extra=extra):
                args = parser.parse_args([
                    "host", "--relay", LOCAL, "--mode", "ctf",
                    "--host-seat", "lily", "--seats", "t800,red,yun",
                    "--data", str(data), "--runtime", str(self.root / "rt"), *extra,
                ])
                H.validate(args, parser)
                self.assertEqual((args.episode, args.map), (expected_ep, expected_map))
                self.assertEqual(args.seat_team_overrides,
                                 {"lily": "1", "t800": "2", "red": "1", "yun": "2"})
                resolved = J.episode_file(args.data, args.episode, args.map, args.episode_gob, args.game)
                if extra:
                    self.assertEqual(resolved, dral_gob)
                    hosted = H.HostedRoom(LOCAL, "lily", 8, args.map, "DralRoom", args.episode, resolved)
                    h = serve.Host(data, self.engine, self.root / ("h-" + expected_ep + str(len(extra))),
                                   "DralRoom", None, False, mode="ctf", hosted=hosted,
                                   seat_teams=args.seat_team_overrides)
                    self.addCleanup(h.close)
                    self.assertIn(f"/jk1/episode/{expected_ep}.gob", [vfs for vfs, _ in h.assets])
                else:
                    self.assertIsNone(resolved)

        # Explicit --seat-teams overrides on headless host:
        args_override = parser.parse_args([
            "host", "--relay", LOCAL, "--mode", "nf-ctf",
            "--host-seat", "lily", "--seats", "red,t800,yun",
            "--seat-teams", "lily=1,red=1,t800=2,yun=2",
            "--data", str(data), "--runtime", str(self.root / "rt-ovr"),
        ])
        H.validate(args_override, parser)
        self.assertEqual(args_override.seat_team_overrides,
                         {"lily": "1", "red": "1", "t800": "2", "yun": "2"})

        # Reject --seat-teams on non-CTF modes or MotS:
        for bad_argv in (
            ["host", "--relay", LOCAL, "--mode", "ff-guns", "--seats", "red",
             "--seat-teams", "lily=1,red=2", "--data", str(data), "--runtime", str(self.root / "rt-bad1")],
            ["host", "--relay", LOCAL, "--game", "mots", "--mode", "ctf", "--seats", "red",
             "--data", str(data), "--runtime", str(self.root / "rt-bad2")],
            ["join", "--relay", LOCAL, "--room-id", "5", "--game", "mots", "--seats", "red",
             "--seat-teams", "red=1", "--data", str(data), "--runtime", str(self.root / "rt-bad3")],
        ):
            with self.subTest(bad_argv=bad_argv), self.assertRaises(SystemExit):
                H.validate(parser.parse_args(bad_argv), parser)

    @unittest.skipUnless(DRALCTF_GOB is not None, "ADJOIN_DRALCTF_GOB not configured")
    def test_real_dralloc_ctf_archive_discovery_and_type8_detection(self):
        assert DRALCTF_GOB is not None
        data = jk1_tree(self.root / "jk-real")
        self.assertTrue(J.is_ctf_episode("DralCTF", DRALCTF_GOB))
        self.assertEqual(J.archive_default_map(DRALCTF_GOB), "DralCTF.jkl")
        for ep, level in (("dralctf", "dralctf.jkl"), ("DralCTF", "DralCTF.jkl")):
            found = J.episode_file(data, ep, level, DRALCTF_GOB, "jk1")
            self.assertEqual(found, DRALCTF_GOB)


class JoinRoomCtfTests(unittest.IsolatedAsyncioTestCase):
    async def test_join_rules_and_select_room_for_ctf(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            data = jk1_tree(root / "jk", with_ctf=True)
            dral_gob = build_gob(root / "maps" / "DralCTF.gob", episode_type=8,
                                 episode_map="DralCTF.jkl", index_map="jkl\\dralctf.jkl")

            # select_room strips .gob and normalizes .JKL case while matching DralCTF.gob.
            games = [
                dict(id=77, name="Dralloc_2v2", game="jk1", net=2, locked=False,
                     players=2, max=8, mod="", episode="DralCTF.gob", map="DralCTF.JKL"),
                dict(id=78, name="Stock_CTF", game="jk1", net=2, locked=False,
                     players=1, max=8, mod="", episode="JK1CTF", map="c1.jkl"),
            ]
            spec_dral = SimpleNamespace(data=data, room_id=77, seat="t800", relay=LOCAL,
                                        episode_gob=dral_gob, allow_mod=False, game="auto")
            room_dral = J.select_room(games, spec_dral)
            self.assertEqual((room_dral.episode, room_dral.level, room_dral.episode_file),
                             ("DralCTF", "DralCTF.jkl", dral_gob))

            spec_stock = SimpleNamespace(data=data, room_id=78, seat="red", relay=LOCAL,
                                         episode_gob=None, allow_mod=False, game="jk1")
            room_stock = J.select_room(games, spec_stock)
            self.assertEqual((room_stock.episode, room_stock.level, room_stock.episode_file),
                             ("JK1CTF", "c1.jkl", None))

            current = {"raw": lobby_entry(b"DralCTF", b"DralCTF.jkl", flags=0x81, rank=8)}

            async def relay(request):
                ws = web.WebSocketResponse()
                await ws.prepare(request)
                msg = await ws.receive_str()
                self.assertEqual(msg, "list jk1")
                await ws.send_str("list 77 2 " + current["raw"].hex())
                return ws

            app = web.Application()
            app.router.add_get("/relay", relay)
            async with TestServer(app, host="127.0.0.1") as srv:
                relay_addr = f"ws://127.0.0.1:{srv.port}/relay"
                probe = SelectedRoom(relay_addr, 77, "dralctf", "dralctf.jkl", "t800", dral_gob)
                self.assertEqual(await J.join_rules(probe, False), ("ctf", True))

                current["raw"] = lobby_entry(b"DralCTF", b"DralCTF.jkl", flags=0x81, rank=0)
                self.assertEqual(await J.join_rules(probe, False), ("nf-ctf", True))

                current["raw"] = lobby_entry(b"DralCTF", b"DralCTF.jkl", flags=0x81, rank=4)
                self.assertEqual(await J.join_rules(probe, False), ("ctf", False))

                # Even when flags lack 0x1 (or list reply is absent), TYPE 8 episode_file detects CTF.
                current["raw"] = lobby_entry(b"DralCTF", b"DralCTF.jkl", flags=0x80, rank=8)
                self.assertEqual(await J.join_rules(probe, False), ("ctf", True))

                # --sabers-only keeps saber weapon restriction if explicitly requested.
                self.assertEqual(await J.join_rules(probe, True), ("ff-sabers", True))

    @unittest.skipUnless(shutil.which("node"), "Node is required for PREPARE_MAP verification")
    async def test_spectator_publisher_accepts_mixed_case_dralctf_gob(self):
        page = MagicMock()
        page.is_closed.return_value = False
        url = "http://127.0.0.1:4321/bot/lily"
        page.main_frame.url = url
        source = {"frame": page.main_frame}
        page.evaluate_handle = AsyncMock()
        fp = "b" * 64
        ticket = "2" * 32
        events = []
        pub = roster.ZoneRosterPublisher(page, url, lambda: 42, lambda **ev: events.append(ev))
        raw = b"D" * 1024
        plan = page.evaluate_handle.return_value
        plan.evaluate.side_effect = lambda expr, *_: (
            {"streamSize": len(raw), "sha256": fp, "name": "dralctf", "ext": "gob"}
            if expr != roster.READ_BLOCK else __import__("base64").b64encode(raw)
        )
        with patch.object(roster.aiohttp, "ClientSession") as factory, \
                patch.object(roster.asyncio, "sleep", new_callable=AsyncMock):
            session = MagicMock()
            factory.return_value.__aenter__.return_value = session
            session.put.return_value.__aenter__.return_value.status = 200
            self.assertTrue(await pub.requested(source, 42, ticket, fp, "map", "DralCTF", "GOB"))
            page.evaluate_handle.assert_awaited_once_with(roster.PREPARE_MAP, [fp, "dralctf", "gob"])

        # Verify PREPARE_MAP in Node against a mixed-case /jk1/episode/DralCTF.gob VFS path.
        repo_root = Path(__file__).resolve().parents[1]
        script = r"""
const assert = require('node:assert/strict');
const crypto = require('node:crypto').webcrypto;
const fs = require('node:fs');
const vm = require('node:vm');
async function main() {
  const engine = fs.readFileSync(process.argv[1], 'utf8');
  const Module = {};
  const loaded = Symbol();
  let mods;
  Object.defineProperty(Module, 'jkMods', { get: () => mods, set(v) { mods = v; throw loaded; } });
  try { vm.runInNewContext(engine, {Module, crypto, console, TextEncoder, TextDecoder}); }
  catch (e) { if (e !== loaded) throw e; }
  const maps = Module.jkMaps;
  const pack = (files) => mods.lib.packFiles(files.map(([rel, bytes]) => ({rel, bytes, size: bytes.length})), f => f.bytes);
  const gob = pack([['jkl/DralCTF.jkl', Buffer.from('dralloc ctf custom map payload')]]);
  const fp = await maps.lib.sha256(gob.bytes);
  maps.hostedSha = (name, ext) => (name === 'dralctf' && ext === 'gob') ? fp : '';
  maps.core.gameRoot = () => '/jk1';
  maps.core.findPath = (root, rel) => rel.toLowerCase() === 'episode/dralctf.gob' ? '/jk1/episode/DralCTF.gob' : null;
  maps.core.isFile = (p) => p === '/jk1/episode/DralCTF.gob';
  maps.core.fileBytes = (p) => { assert.equal(p, '/jk1/episode/DralCTF.gob'); return gob.bytes; };
  maps.core.retailSources = () => [];
  const prepareMap = vm.runInNewContext('(' + fs.readFileSync(0, 'utf8') + ')', {window: {Module}});
  const {stream, info} = await prepareMap([fp, 'dralctf', 'gob']);
  assert.equal(info.name, 'dralctf');
  assert.equal(info.ext, 'gob');
  assert.equal(info.sha256, fp);
  assert.ok(stream.length > 0);
}
main().catch(e => { console.error(e); process.exitCode = 1; });
"""
        subprocess.run(["node", "-e", script, str(repo_root / "bin/bots-jkweb/openjkdf2.js")],
                       input=roster.PREPARE_MAP, text=True, check=True, timeout=20)


if __name__ == "__main__":
    unittest.main()
