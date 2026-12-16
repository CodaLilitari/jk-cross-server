"""SBX modded-room & multi-mod overlay support across mods.py, serve.py, join_room.py, headless.py, and spectator_roster.py."""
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
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from web_bots import headless as H
from web_bots import join_room as J
from web_bots import mods as M
from web_bots import serve
from web_bots import spectator_roster as roster
from web_bots.join_room import SelectedRoom

LOCAL = "ws://127.0.0.1:18080/relay"
SBX_ASSETS = Path("/root/adjoin-mega-runs/sbx-assets")
RETAIL_JK1 = Path("/root/adjoin-competitive-20261126/data")
ROOM1322_FP = "e3281e9f0f212d1a61cfcdd507c02209c54164d4ee654008f7dcc7739a9a34ef"
ROOM1322_NAME = "SBX Dual Sabers + SBX-JK v31"


def make_gob(path: Path, entries: list[tuple[str, bytes]]) -> Path:
    """Write a valid GOB v20 archive preserving exact entry order."""
    payload = bytearray()
    table = bytearray(struct.pack("<I", len(entries)))
    for name, raw in entries:
        offset = 12 + len(payload)
        payload.extend(raw)
        encoded = name.encode("latin1")
        table.extend(struct.pack("<II", offset, len(raw)))
        table.extend(encoded + b"\0" * (128 - len(encoded)))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"GOB " + struct.pack("<II", 20, 12 + len(payload)) + payload + table)
    return path


def jk1_tree(root: Path, *, strings_bytes: bytes | None = None) -> Path:
    for rel in serve.ASSETS:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if rel == "resource/Res2.gob" and strings_bytes is not None:
            make_gob(target, [("ui\\jkstrings.uni", strings_bytes)])
        else:
            target.write_bytes(b"fixture")
    return root


def engine_tree(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "openjkdf2.js").write_text("", encoding="utf-8")
    (root / "openjkdf2.wasm").write_bytes(b"wasm-sbx-fixture")
    return root


def lobby_entry(episode: bytes = b"islandruins", level: bytes = b"level.jkl",
                flags: int = 0x10, rank: int = 8) -> bytearray:
    raw = bytearray(240)
    raw[88:88 + len(episode)] = episode
    raw[120:120 + len(level)] = level
    struct.pack_into("<I", raw, 228, flags)
    struct.pack_into("<i", raw, 236, rank)
    return raw


class ModsCoreTests(unittest.TestCase):
    def test_packable_valid_rel_and_set_mod_name(self):
        self.assertTrue(M.packable("001-SBX Dual Sabers.gob"))
        self.assertTrue(M.packable("ui/jkstrings.uni"))
        for bad in (".hidden", "a/.git/x", "__MACOSX/foo.gob", "Thumbs.db", "Desktop.ini",
                    "readme.txt", "doc.pdf", "patch.zip", "mod.exe"):
            self.assertFalse(M.packable(bad), bad)
        self.assertTrue(M.valid_rel("001-SBX Dual Sabers.gob"))
        self.assertTrue(M.valid_rel("ui/jkstrings.uni"))
        for bad in ("", "../evil.gob", "a/./b", "a\\b", "bad?.gob", "trailing ", "trailing.",
                    "/".join(["d"] * 10), "a" * 128, "bad\x7f.gob"):
            self.assertFalse(M.valid_rel(bad), bad)
        self.assertEqual(M.set_mod_name(["SBX Dual Sabers", "SBX-JK v31"]), ROOM1322_NAME)
        long_names = [f"VeryLongModNameNumber{i:02d}" for i in range(6)]
        combined = M.set_mod_name(long_names)
        self.assertLessEqual(len(combined), M.MAX_NAME)
        self.assertIn("more", combined)

    def test_tail_round_trip_and_malformed_rejection(self):
        fp = "a" * 64
        pack_fp = "b" * 32
        self.assertIsNone(M.parse_tail(""))
        self.assertEqual(M.encode_tail(None, None, None), "")

        t_mod = M.encode_tail(fp, ROOM1322_NAME)
        self.assertEqual(M.parse_tail(t_mod), {"fp": fp, "name": ROOM1322_NAME, "pack": None})

        t_pack = M.encode_tail(None, None, pack_fp)
        self.assertEqual(M.parse_tail(t_pack), {"fp": None, "name": None, "pack": pack_fp})

        t_both = M.encode_tail(fp, "SBX", pack_fp)
        self.assertEqual(M.parse_tail(t_both), {"fp": fp, "name": "SBX", "pack": pack_fp})

        for bad in ("zz", "4a4b4d44", "4a4b4d44010100", "4a4b4d44020000", "4a4b4d44020100" + "00" * 32):
            self.assertEqual(M.parse_tail(bad), {"bad": True}, bad)

    def test_non_canonical_mod_pack_computes_canonical_fingerprint(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            unsorted = make_gob(root / "unsorted.gob", [
                ("ui/jkstrings.uni", b"MSGS 1\r\nEND\r\n"),
                ("002-Base.gob", b"base-payload"),
                ("001-Top.gob", b"top-payload"),
            ])
            canonical_bytes, canonical_fp = M.pack_sources_bytes([
                ("001-Top.gob", b"top-payload"),
                ("002-Base.gob", b"base-payload"),
                ("ui/jkstrings.uni", b"MSGS 1\r\nEND\r\n"),
            ])
            self.assertNotEqual(unsorted.read_bytes(), canonical_bytes)
            mount = M.resolve_mod_pack(unsorted)
            self.assertEqual(mount.fingerprint, canonical_fp)
            self.assertEqual(mount.name, "Top + Base")

    def test_multi_mod_gob_overlay_merges_strings_and_lists_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            base_strings = (
                'MSGS 2\r\n'
                '"KEY_STOCK" 0 "Stock"\r\n'
                '"KEY_SHARED" 0 "Original"\r\n'
                'END\r\n'
            ).encode("latin1")
            data = jk1_tree(root / "jk", strings_bytes=base_strings)

            top_strings = (
                'MSGS 3\r\n'
                '"KEY_STOCK" 0 "Stock"\r\n'
                '"KEY_SHARED" 0 "Original"\r\n'
                '"KEY_TOP" 0 "From Top"\r\n'
                'END\r\n'
            ).encode("latin1")
            low_strings = (
                'MSGS 3\r\n'
                '"KEY_STOCK" 0 "Stock"\r\n'
                '"KEY_SHARED" 0 "Changed By Low"\r\n'
                '"KEY_LOW" 0 "From Low"\r\n'
                'END\r\n'
            ).encode("latin1")
            top_models = b"numModels: 2\r\n0: top.3do ky.snd\r\n1: shared.3do top.snd\r\n"
            low_models = b"numModels: 2\r\n0: shared.3do low.snd\r\n1: low.3do ky.snd\r\n"

            g_top = make_gob(root / "Dual.gob", [
                ("ui\\jkstrings.uni", top_strings),
                ("misc\\models.dat", top_models),
                ("3do\\sab.3do", b"top-3do"),
            ])
            g_low = make_gob(root / "SBX.gob", [
                ("ui\\jkstrings.uni", low_strings),
                ("misc\\models.dat", low_models),
                ("cog\\sbx.cog", b"low-cog"),
            ])
            g_dup = root / "DualCopy.gob"
            shutil.copy2(g_top, g_dup)

            mount = M.resolve_mod_gobs([g_top, g_dup, g_low], data_dir=data, game="jk1")
            self.assertEqual(mount.name, "Dual + SBX")
            self.assertEqual(mount.entry_names, (
                "001-Dual.gob",
                "002-SBX.gob",
                "misc/models.dat",
                "ui/jkstrings.uni",
            ))
            files_map = dict(mount.files)
            merged_uni = files_map["ui/jkstrings.uni"].decode("latin1")
            # Low's override of KEY_SHARED survives because top left KEY_SHARED at stock value!
            self.assertIn('"KEY_SHARED" 0 "Changed By Low"', merged_uni)
            self.assertIn('"KEY_TOP" 0 "From Top"', merged_uni)
            self.assertIn('"KEY_LOW" 0 "From Low"', merged_uni)
            merged_models = files_map["misc/models.dat"].decode("latin1")
            self.assertIn("numModels: 3", merged_models)
            self.assertIn("0:\ttop.3do ky.snd", merged_models)
            self.assertIn("1:\tshared.3do top.snd", merged_models)
            self.assertIn("2:\tlow.3do ky.snd", merged_models)

    @unittest.skipUnless(shutil.which("node"), "Node is required to cross-check openjkdf2.js Module.jkMods")
    def test_python_pack_and_tail_match_openjkdf2_js_byte_for_byte(self):
        repo_root = Path(__file__).resolve().parents[1]
        entries = [
            ("001-SBX Dual Sabers.gob", b"dual-saber-bytes"),
            ("002-SBX-JK v31.gob", b"sbx-v31-bytes"),
            ("ui/jkstrings.uni", b"MSGS 1\r\n\"COG_00055\" 0 \"Color\"\r\nEND\r\n"),
        ]
        packed, fp = M.pack_sources_bytes(entries)
        tail = M.encode_tail(fp, ROOM1322_NAME)
        script = r"""
const assert = require('node:assert/strict');
const crypto = require('node:crypto').webcrypto;
const fs = require('node:fs');
const vm = require('node:vm');
async function main() {
  const engine = fs.readFileSync(process.argv[1], 'utf8');
  const wantFp = process.argv[2];
  const wantTail = process.argv[3];
  const wantName = process.argv[4];
  const Module = {};
  const loaded = Symbol();
  let mods;
  Object.defineProperty(Module, 'jkMods', { get: () => mods, set(v) { mods = v; throw loaded; } });
  try { vm.runInNewContext(engine, {Module, crypto, console, TextEncoder, TextDecoder}); }
  catch (e) { if (e !== loaded) throw e; }
  const files = [
    ['001-SBX Dual Sabers.gob', Buffer.from('dual-saber-bytes')],
    ['002-SBX-JK v31.gob', Buffer.from('sbx-v31-bytes')],
    ['ui/jkstrings.uni', Buffer.from('MSGS 1\r\n"COG_00055" 0 "Color"\r\nEND\r\n')],
  ].map(([rel, bytes]) => ({rel, bytes, size: bytes.length}));
  const pack = mods.lib.packFiles(files, f => f.bytes);
  const fp = await Module.jkMaps.lib.sha256(pack.bytes);
  assert.equal(fp, wantFp);
  assert.equal(mods.lib.encodeTail(fp, wantName, null), wantTail);
  assert.deepEqual(Object.assign({}, mods.lib.parseTail(wantTail)), {fp: wantFp, name: wantName, pack: null});
}
main().catch(e => { console.error(e); process.exitCode = 1; });
"""
        subprocess.run(
            ["node", "-e", script, str(repo_root / "bin/bots-jkweb/openjkdf2.js"), fp, tail, ROOM1322_NAME],
            check=True, timeout=20,
        )

    @unittest.skipUnless(
        (SBX_ASSETS / "room1322-sbx-pack.gob").is_file()
        and (SBX_ASSETS / "room1322-unpacked").is_dir()
        and (SBX_ASSETS / "islandruins.gob").is_file()
        and (RETAIL_JK1 / "resource/res2.gob").is_file(),
        "Real Room 1322 SBX assets not present",
    )
    def test_real_room1322_pack_dir_and_gobs_all_match_exact_fingerprint_and_islandruins(self):
        m_pack = M.resolve_mod_pack(SBX_ASSETS / "room1322-sbx-pack.gob")
        m_dir = M.resolve_mod_dir(SBX_ASSETS / "room1322-unpacked")
        self.assertEqual((m_pack.name, m_pack.fingerprint), (ROOM1322_NAME, ROOM1322_FP))
        self.assertEqual((m_dir.name, m_dir.fingerprint, m_dir.tail), (ROOM1322_NAME, ROOM1322_FP, m_pack.tail))
        with tempfile.TemporaryDirectory() as td:
            dual = Path(td) / "SBX Dual Sabers.gob"
            sbx = Path(td) / "SBX-JK v31.gob"
            shutil.copy2(SBX_ASSETS / "room1322-unpacked/001-SBX Dual Sabers.gob", dual)
            shutil.copy2(SBX_ASSETS / "SBX-JK v31.gob", sbx)
            m_gobs = M.resolve_mod_gobs([dual, sbx], data_dir=RETAIL_JK1, game="jk1")
            self.assertEqual((m_gobs.name, m_gobs.fingerprint, m_gobs.tail),
                             (ROOM1322_NAME, ROOM1322_FP, m_pack.tail))
        island = SBX_ASSETS / "islandruins.gob"
        self.assertEqual(J.archive_default_map(island), "level.jkl")
        self.assertFalse(J.is_ctf_episode("islandruins", island))
        self.assertEqual(J.episode_file(RETAIL_JK1, "islandruins", "level.jkl", island, "jk1"), island)


class HostAndRelaySbxModTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        nav_env = patch.dict(os.environ, {"ADJOIN_NAV_MEMORY": str(self.root / "nav")})
        nav_env.start()
        self.addCleanup(nav_env.stop)
        self.data = jk1_tree(self.root / "jk", strings_bytes=b'MSGS 1\r\n"A" 0 "Stock"\r\nEND\r\n')
        self.engine = engine_tree(self.root / "engine")
        self.episode = make_gob(self.root / "maps/islandruins.gob", [
            ("episode.jk", b'"Island Ruins"\r\nTYPE 2\r\nSEQ 1\r\n11:\t0\t2\tLEVEL\tlevel.jkl\t0\t0\t-1\t-1\r\nend\r\n'),
            ("jkl\\level.jkl", b"# islandruins\n"),
        ])
        self.pack_entries = [
            ("001-SBX Dual Sabers.gob", b"dual-sabers-payload"),
            ("002-SBX-JK v31.gob", b"sbx-v31-payload"),
            ("ui/jkstrings.uni", b'MSGS 1\r\n"A" 0 "SBX"\r\nEND\r\n'),
        ]
        packed, self.pack_fp = M.pack_sources_bytes(self.pack_entries)
        self.pack_file = self.root / "room1322-sbx-pack.gob"
        self.pack_file.write_bytes(packed)

    async def test_host_mod_pack_boot_auth_nav_isolation_and_manifest(self):
        hosted = H.HostedRoom(LOCAL, "lily", 8, "level.jkl", "SBX_Test", "islandruins", self.episode)
        host = serve.Host(
            self.data, self.engine, self.root / "run-pack", "SBX_Test", None, False,
            mode="ff-sabers", hosted=hosted, mod_pack=self.pack_file,
            sbx="on", sbx_style="dual",
        )
        self.addCleanup(host.close)
        # Gameplay mod uses an isolated navigation bank under mod-<fp[:16]>.
        self.assertEqual(host.nav_root, self.root / "nav" / f"mod-{self.pack_fp[:16]}")

        async with TestClient(TestServer(host.app(), host="127.0.0.1")) as cli:
            host.set_port(cli.port)
            hdr = {"Authorization": "Bearer " + host.tokens["lily"]}
            res = await cli.post("/engine/lily/boot", json={"instance": "a" * 32}, headers=hdr)
            self.assertEqual(res.status, 200)
            boot = await res.json()
            self.assertTrue(boot["mod"])
            self.assertEqual(boot["mod_path"], "jkmods/set")
            self.assertEqual(boot["mod_name"], ROOM1322_NAME)
            self.assertEqual(boot["mod_fp"], self.pack_fp)
            self.assertEqual(boot["mod_pack"], "/engine/lily/mod-pack")
            self.assertEqual(boot["env"]["JK_BOT_WEB_MOD"], "1")
            self.assertEqual(boot["env"]["JK_BOT_SBX"], "1")
            self.assertEqual(boot["env"]["JK_BOT_SBX_STYLE"], "dual")
            self.assertEqual(boot["env"]["JK_BOT_WEB_SABER_COLOR"], "red")
            self.assertEqual(boot["env"]["JK_BOT_WEB_MODE"], "ff-sabers")
            # /mod-pack requires seat Bearer auth.
            self.assertEqual((await cli.get("/engine/lily/mod-pack")).status, 401)
            pack_res = await cli.get("/engine/lily/mod-pack", headers=hdr)
            self.assertEqual(pack_res.status, 200)
            self.assertEqual(await pack_res.read(), self.pack_file.read_bytes())
            # run.json and /status expose mod identity & tail.
            run_manifest = json.loads((host.runtime / "run.json").read_text(encoding="utf-8"))
            self.assertEqual(run_manifest["mod"]["fingerprint"], self.pack_fp)
            self.assertEqual(run_manifest["mod"]["tail"], M.encode_tail(self.pack_fp, ROOM1322_NAME))
            status = await (await cli.get("/status")).json()
            self.assertTrue(status["custom_model"])
            self.assertEqual(status["mod"]["name"], ROOM1322_NAME)

    async def test_host_mod_dir_with_over_100_files_serves_sorted_assets(self):
        mod_dir = self.root / "many-files-mod"
        (mod_dir / "mat").mkdir(parents=True)
        for i in range(105):
            (mod_dir / "mat" / f"m{i:03d}.mat").write_bytes(f"mat-{i}".encode())
        # Non-packable file must be ignored.
        (mod_dir / "readme.txt").write_text("ignored", encoding="utf-8")
        host = serve.Host(
            self.data, self.engine, self.root / "run-many", "ManyMod", None, False,
            mode="ff-sabers", mod_dir=mod_dir, mod_name="Many Files",
        )
        self.addCleanup(host.close)
        async with TestClient(TestServer(host.app(), host="127.0.0.1")) as cli:
            host.set_port(cli.port)
            hdr = {"Authorization": "Bearer " + host.tokens["lily"]}
            boot = await (await cli.post("/engine/lily/boot", json={"instance": "b" * 32}, headers=hdr)).json()
            self.assertNotIn("mod_pack", boot)
            self.assertEqual((await cli.get("/engine/lily/mod-pack", headers=hdr)).status, 404)
            mod_assets = [a for a in boot["assets"] if a["path"].startswith("/jk1/jkmods/set/")]
            self.assertEqual(len(mod_assets), 105)
            # Asset index >= 100 must succeed (regex widened past 2 digits).
            last = mod_assets[-1]
            res = await cli.get(last["url"], headers=hdr)
            self.assertEqual(res.status, 200)
            self.assertEqual(await res.read(), b"mat-104")

    async def test_join_room_tail_extraction_and_mod_parity_verification(self):
        tail = M.encode_tail(self.pack_fp, ROOM1322_NAME)
        other_fp = "f" * 64
        other_tail = M.encode_tail(other_fp, "Other Mod")
        raw_entry = lobby_entry(b"islandruins", b"level.jkl", flags=0x10, rank=8)

        game_row = dict(
            id=1322, name="SBX & Is. Ruins", game="jk1", net=2, locked=False,
            players=1, max=8, mod=ROOM1322_NAME, episode="islandruins", map="level.jkl",
        )
        self.assertEqual(J.unsupported(game_row, allow_mod=False, want="auto"), "requires a host mod")
        self.assertEqual(J.unsupported(game_row, allow_mod=True, want="auto"), "")

        spec = SimpleNamespace(
            data=self.data, room_id=1322, seat="lily", relay=LOCAL,
            episode_gob=self.episode, allow_mod=False, mod_pack=self.pack_file, game="auto",
        )
        selected = J.select_room([game_row], spec)
        self.assertEqual(selected.mod_name, ROOM1322_NAME)
        self.assertEqual(selected.public()["mod"], ROOM1322_NAME)

        # Mock WSRelay serving the room entry + JKMD tail.
        current_tail = {"hex": tail}

        async def relay(request):
            ws = web.WebSocketResponse()
            await ws.prepare(request)
            msg = await ws.receive_str()
            self.assertEqual(msg, "list jk1")
            await ws.send_str("list 1322 1 " + raw_entry.hex() + current_tail["hex"])
            return ws

        app = web.Application()
        app.router.add_get("/relay", relay)
        async with TestServer(app, host="127.0.0.1") as srv:
            relay_addr = f"ws://127.0.0.1:{srv.port}/relay"
            probe = SelectedRoom(relay_addr, 1322, "islandruins", "level.jkl", "lily",
                                 self.episode, "jk1", mod_name=ROOM1322_NAME)
            detail = await J.jk1_join_rules(probe, sabers_only=True)
            self.assertEqual((detail["mode"], detail["learn"], detail["rank"]), ("ff-sabers", True, 8))
            self.assertEqual(detail["tail"], tail)
            self.assertEqual(detail["mod"], {"fp": self.pack_fp, "name": ROOM1322_NAME, "pack": None})

            mount = M.resolve_mod_pack(self.pack_file)
            self.assertEqual(J.verify_room_mod(detail["tail"], mount, advertised_mod=ROOM1322_NAME), detail["mod"])

            # Missing local mod fails clearly before Chrome starts.
            with self.assertRaisesRegex(ValueError, "requires mod"):
                J.verify_room_mod(detail["tail"], None, advertised_mod=ROOM1322_NAME)

            # Wrong mod fingerprint fails clearly showing both fingerprints.
            with self.assertRaisesRegex(ValueError, "does not match room mod"):
                J.verify_room_mod(other_tail, mount, advertised_mod="Other Mod")

            # Unmodded room rejects a mounted local mod.
            current_tail["hex"] = ""
            unmodded = await J.jk1_join_rules(probe, sabers_only=True)
            self.assertEqual(unmodded["tail"], "")
            with self.assertRaisesRegex(ValueError, "runs without a mod"):
                J.verify_room_mod(unmodded["tail"], mount)

            # Unreadable tail or Remastered pack rejected cleanly.
            with self.assertRaisesRegex(ValueError, "unreadable JKMD"):
                J.verify_room_mod("deadbeef", mount)
            with self.assertRaisesRegex(ValueError, "Remastered pack"):
                J.verify_room_mod(M.encode_tail(None, None, "c" * 32), None)

    def test_headless_cli_mod_flags_and_validation(self):
        parser = H.build_parser()
        # Host with --mod-pack + --episode-gob islandruins.gob auto-infers episode & map.
        args = parser.parse_args([
            "host", "--relay", LOCAL, "--mode", "ff-sabers",
            "--episode-gob", str(self.episode),
            "--mod-pack", str(self.pack_file),
            "--host-seat", "lily", "--seats", "boba,jan,yun",
            "--data", str(self.data), "--runtime", str(self.root / "rt-host"),
        ])
        H.validate(args, parser)
        self.assertEqual((args.episode, args.map), ("islandruins", "level.jkl"))
        self.assertEqual(args.mod_mount.fingerprint, self.pack_fp)
        self.assertEqual(args.mod_mount.name, ROOM1322_NAME)

        # Join with --allow-mod + --mod-pack and custom --mod-name.
        jargs = parser.parse_args([
            "join", "--relay", LOCAL, "--room-id", "1322", "--allow-mod", "--sabers-only",
            "--episode-gob", str(self.episode),
            "--mod-pack", str(self.pack_file), "--mod-name", "Custom SBX",
            "--sbx", "on", "--sbx-style", "dual",
            "--seats", "lily", "--data", str(self.data), "--runtime", str(self.root / "rt-join"),
        ])
        H.validate(jargs, parser)
        self.assertTrue(jargs.allow_mod and jargs.sabers_only)
        self.assertEqual((jargs.sbx, jargs.sbx_style), ("on", "dual"))
        self.assertEqual(jargs.mod_mount.name, "Custom SBX")

        # --mod-gobs supports both space-separated and comma-separated forms.
        g1 = make_gob(self.root / "A.gob", [("cog\\a.cog", b"a")])
        g2 = make_gob(self.root / "B.gob", [("cog\\b.cog", b"b")])
        for gflag in (["--mod-gobs", str(g1), str(g2)], ["--mod-gobs", f"{g1},{g2}"]):
            margs = parser.parse_args([
                "host", "--relay", LOCAL, "--mode", "ff-sabers", *gflag,
                "--host-seat", "lily", "--seats", "boba",
                "--data", str(self.data), "--runtime", str(self.root / "rt-gobs"),
            ])
            H.validate(margs, parser)
            self.assertEqual(margs.mod_mount.name, "A + B")
            self.assertEqual(margs.mod_mount.entry_names, ("001-A.gob", "002-B.gob"))

        # Mutual exclusion & --mod-name without mod are rejected.
        for bad in (
            ["--mod-pack", str(self.pack_file), "--mod-gobs", str(g1)],
            ["--mod-name", "Orphan"],
        ):
            with self.subTest(bad=bad), self.assertRaises(SystemExit), patch("sys.stderr"):
                H.validate(parser.parse_args([
                    "host", "--relay", LOCAL, "--seats", "boba",
                    "--data", str(self.data), "--runtime", str(self.root / "rt-bad"), *bad,
                ]), parser)

    @unittest.skipUnless(shutil.which("node"), "Node is required for spectator_roster PREPARE verification")
    def test_spectator_roster_prepare_supports_multi_mod_jkmods_set(self):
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
  const retailBytes = Buffer.from('retail ky.3do stock payload bytes');
  const dualGob = pack([['3do/ky.3do', retailBytes], ['cog/dual.cog', Buffer.from('dual-cog')]]);
  const sbxGob = pack([['cog/sbx.cog', Buffer.from('sbx-v31-cog')]]);
  const outer = pack([
    ['001-SBX Dual Sabers.gob', dualGob.bytes],
    ['002-SBX-JK v31.gob', sbxGob.bytes],
    ['ui/jkstrings.uni', Buffer.from('MSGS 1\r\nEND\r\n')],
  ]);
  const fp = await maps.lib.sha256(outer.bytes);
  const retail = [{entries: [{offset: 0, size: retailBytes.length, name: '3do/ky.3do'}],
    read: (offset, count) => retailBytes.subarray(offset, offset + count)}];
  mods.current = () => ({name: 'SBX Dual Sabers + SBX-JK v31', fp, path: 'jkmods/set'});
  mods.lib.pack = dir => { assert.equal(dir, '/jk1/jkmods/set'); return outer; };
  maps.core.gameRoot = () => '/jk1';
  maps.core.retailSources = () => retail;
  const prepare = vm.runInNewContext('(' + fs.readFileSync(0, 'utf8') + ')', {window: {Module}});
  const {stream, info} = await prepare(fp);
  const payload = Buffer.from(stream.bytes());
  assert.equal(info.name, 'SBX Dual Sabers + SBX-JK v31');
  assert.equal(info.sha256, fp);
  assert.equal(payload.includes(retailBytes), false);
  assert.deepEqual(Buffer.from((await maps.lib.rebuild(info, payload, retail, false)).bytes), Buffer.from(outer.bytes));
  // Non-jkmods and dot-segment traversal paths must still be rejected.
  for (const badPath of ['../escape', 'jkmods/.', 'jkmods/..', 'jkmods/.hidden', 'jkmods/a..b']) {
    mods.current = () => ({name: 'Bad', fp, path: badPath});
    await assert.rejects(prepare(fp), /no longer mounted/);
  }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
"""
        subprocess.run(
            ["node", "-e", script, str(repo_root / "bin/bots-jkweb/openjkdf2.js")],
            input=roster.PREPARE, text=True, check=True, timeout=20,
        )

    def test_vfs_mod_path_regex_rejects_dot_segments_and_traversal(self):
        mod_dir = self.root / "safe-mod"
        mod_dir.mkdir()
        (mod_dir / "mod.gob").write_bytes(self.pack_file.read_bytes())
        g1 = make_gob(self.root / "Single.gob", [("cog\\x.cog", b"x")])
        for bad_vfs in ("jkmods/.", "jkmods/..", "jkmods/.hidden", "jkmods/a..b", "jkmods/a/b", "../oops", ""):
            with self.subTest(bad_vfs=bad_vfs):
                with self.assertRaisesRegex(ValueError, "Invalid mod VFS path"):
                    M.resolve_mod_pack(self.pack_file, vfs_path=bad_vfs)
                with self.assertRaisesRegex(ValueError, "Invalid mod VFS path"):
                    M.resolve_mod_dir(mod_dir, vfs_path=bad_vfs)
                with self.assertRaisesRegex(ValueError, "Invalid mod VFS path"):
                    M.resolve_mod_gobs([g1], vfs_path=bad_vfs)

    async def test_per_seat_sbx_styles_sbx_colors_and_multi_gob_skins_detection(self):
        # Extended SBX colors are accepted; invalid colors still fail.
        parsed_colors = serve.parse_saber_colors("jan=lblue,dark_mara=dpurple,crownbraid=silver,t800=red")
        self.assertEqual(parsed_colors, {"jan": "lblue", "dark_mara": "dpurple", "crownbraid": "silver", "t800": "red"})
        for bad_color in ("lily=white", "nobody=lblue", "lily=silver,lily=red"):
            with self.subTest(bad_color=bad_color), self.assertRaises(Exception):
                serve.parse_saber_colors(bad_color)

        # --sbx-styles parser accepts valid seat=style pairs and rejects malformed inputs.
        parsed_styles = serve.parse_sbx_styles("lily=dual-reverse,t800=single-jerec,yun=long-ninja")
        self.assertEqual(parsed_styles, {"lily": "dual-reverse", "t800": "single-jerec", "yun": "long-ninja"})
        for bad_style in ("", "lily", "nobody=dual", "lily=../bad", "lily=has space", "lily=" + "a" * 32,
                          "lily=dual,lily=staff"):
            with self.subTest(bad_style=bad_style), self.assertRaises(Exception):
                serve.parse_sbx_styles(bad_style)

        # Build a 3-GOB SBX + Lilitari/T-800 skins overlay and verify gob_models + is_sbx across dir/pack/gobs.
        skins_dir = self.root / "sbx-skins-mod"
        g_skins = make_gob(skins_dir / "000-SBX-Lilitari-T800.gob", [
            ("3do\\dlil.3do", b"dlil-mesh"),
            ("misc\\snd\\dlil.snd", b"dlil-snd"),
            ("3do\\t800hy4.3do", b"t800-mesh"),
            ("misc\\snd\\t8voice.snd", b"t800-snd"),
        ])
        g_dual = make_gob(skins_dir / "001-SBX Dual Sabers.gob", [
            ("cog\\dualsabers.cog", b"dual-cog"),
        ])
        g_sbx = make_gob(skins_dir / "002-SBX-JK v31.gob", [
            ("cog\\evasion.cog", b"evasion-cog"),
            ("cog\\saberstance.cog", b"stance-cog"),
        ])
        (skins_dir / "ui").mkdir(parents=True)
        (skins_dir / "ui" / "jkstrings.uni").write_bytes(b'MSGS 1\r\n"DLIL" 0 "Lilitari"\r\nEND\r\n')

        pack_bytes, _ = M.pack_sources_bytes(M.list_mod_dir_files(skins_dir))
        skins_pack = self.root / "sbx-dual-lilitari-t800-pack.gob"
        skins_pack.write_bytes(pack_bytes)

        m_dir = M.resolve_mod_dir(skins_dir, mod_name="SBX Dual Sabers + Lilitari & T800")
        m_pack = M.resolve_mod_pack(skins_pack, mod_name="SBX Dual Sabers + Lilitari & T800")
        m_gobs = M.resolve_mod_gobs([g_skins, g_dual, g_sbx], data_dir=self.data, game="jk1")
        for label, mount in (("dir", m_dir), ("pack", m_pack), ("gobs", m_gobs)):
            with self.subTest(mount=label):
                self.assertTrue(mount.is_sbx)
                self.assertTrue({"dlil.3do", "dlil.snd", "t800hy4.3do", "t8voice.snd"} <= mount.gob_models)

        # Boot 4 seats with SBX+skins: lily wears dlil.3do/dlil.snd + red + per-seat style;
        # jan gets explicit lblue + global fallback style; boba & yun omit JK_BOT_WEB_SABER_COLOR
        # (so engine built-in SBX defaults apply) and omit JK_BOT_SBX_STYLE when no global fallback is set.
        arena = serve.Host(
            self.data, self.engine, self.root / "run-sbx-styles", "SBX_Skins", None, False,
            mode="ff-sabers", mod_mount=m_dir,
            saber_colors={"jan": "lblue"},
            sbx_styles={"lily": "dual-reverse", "yun": "long-ninja"},
        )
        self.addCleanup(arena.close)
        self.assertTrue(arena.is_sbx)
        async with TestClient(TestServer(arena.app(), host="127.0.0.1")) as cli:
            arena.set_port(cli.port)
            envs = {}
            for ident in serve.SEATS:
                res = await cli.post(f"/engine/{ident}/boot", json={"instance": "e" * 32},
                                     headers={"Authorization": "Bearer " + arena.tokens[ident]})
                self.assertEqual(res.status, 200)
                envs[ident] = (await res.json())["env"]
            self.assertEqual((envs["lily"]["JK_BOT_WEB_MODEL"], envs["lily"]["JK_BOT_WEB_SOUND"]),
                             ("dlil.3do", "dlil.snd"))
            self.assertEqual(envs["lily"]["JK_BOT_WEB_SABER_COLOR"], "red")
            self.assertEqual(envs["lily"]["JK_BOT_SBX_STYLE"], "dual-reverse")
            self.assertEqual(envs["jan"]["JK_BOT_WEB_SABER_COLOR"], "lblue")
            self.assertNotIn("JK_BOT_SBX_STYLE", envs["jan"])
            self.assertNotIn("JK_BOT_WEB_SABER_COLOR", envs["boba"])
            self.assertNotIn("JK_BOT_SBX_STYLE", envs["boba"])
            self.assertNotIn("JK_BOT_WEB_SABER_COLOR", envs["yun"])
            self.assertEqual(envs["yun"]["JK_BOT_SBX_STYLE"], "long-ninja")
            run_manifest = json.loads((arena.runtime / "run.json").read_text(encoding="utf-8"))
            self.assertEqual(run_manifest["sbx_styles"], {"lily": "dual-reverse", "yun": "long-ninja"})

        # Check T-800 visitor seat gets t800hy4.3do + t8voice.snd and omits color for engine RED default.
        ext_t800 = SelectedRoom(LOCAL, 99, "JK1MP", "m10.jkl", "t800", None, "jk1", mod_name=m_dir.name)
        t800_host = serve.Host(
            self.data, self.engine, self.root / "run-t800", "99", None, False,
            mode="ff-sabers", external=ext_t800, mod_mount=m_pack,
            sbx_style="single-jerec",
        )
        self.addCleanup(t800_host.close)
        async with TestClient(TestServer(t800_host.app(), host="127.0.0.1")) as cli:
            t800_host.set_port(cli.port)
            res = await cli.post("/engine/t800/boot", json={"instance": "f" * 32},
                                 headers={"Authorization": "Bearer " + t800_host.tokens["t800"]})
            env = (await res.json())["env"]
            self.assertEqual((env["JK_BOT_WEB_MODEL"], env["JK_BOT_WEB_SOUND"]), ("t800hy4.3do", "t8voice.snd"))
            self.assertNotIn("JK_BOT_WEB_SABER_COLOR", env)
            self.assertEqual(env["JK_BOT_SBX_STYLE"], "single-jerec")

        # Headless CLI validates --sbx-styles against active seats on host and join.
        parser = H.build_parser()
        hargs = parser.parse_args([
            "host", "--relay", LOCAL, "--mode", "ff-sabers",
            "--mod-dir", str(skins_dir),
            "--host-seat", "lily", "--seats", "t800,jan,yun",
            "--saber-colors", "jan=lblue,yun=silver",
            "--sbx-styles", "lily=lily-staff,t800=single-jerec",
            "--data", str(self.data), "--runtime", str(self.root / "rt-sbx-styles"),
        ])
        H.validate(hargs, parser)
        self.assertEqual(hargs.sbx_styles, {"lily": "lily-staff", "t800": "single-jerec"})
        self.assertEqual(hargs.saber_colors, {"jan": "lblue", "yun": "silver"})
        with self.assertRaises(SystemExit), patch("sys.stderr"):
            H.validate(parser.parse_args([
                "host", "--relay", LOCAL, "--host-seat", "lily", "--seats", "t800",
                "--sbx-styles", "boba=long-sariss",
                "--data", str(self.data), "--runtime", str(self.root / "rt-sbx-bad-seat"),
            ]), parser)


if __name__ == "__main__":
    unittest.main()
