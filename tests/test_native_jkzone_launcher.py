"""Unit tests for bots/jkzone.py (native -headless JKZone launcher) and tests/jkzone_mock_lobby.py."""
from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import aiohttp

from bots import jkzone as J
from bots import run as bot_run
from bots.navigation_memory import LiveNavigationMemory
from tests.jkzone_mock_lobby import (
    DEFAULT_DEMO_DIR,
    DEMO_EPISODE_FILENAME,
    DEMO_EPISODE_SHA256,
    DEMO_EPISODE_SIZE,
    DEMO_RES_FILENAME,
    ICE_EMPTY_B64,
    JKZoneMockLobby,
    LOBBY_CAPS,
    make_entry_hex,
    parse_feed_chunk,
    parse_jkf1_record,
)
from web_bots.mods import pack_sources_bytes, resolve_mod_dir, resolve_mod_gobs, resolve_mod_pack


LOCAL_RELAY = "ws://127.0.0.1:19876/relay"


def _make_gob(path: Path, entries: dict[str, bytes]) -> Path:
    data, _ = pack_sources_bytes(sorted(entries.items()))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _make_feed_chunk(kind: int, records: list[bytes]) -> bytes:
    out = bytearray([kind])
    for rec in records:
        out.extend(struct.pack("<H", len(rec)))
        out.extend(rec)
    return bytes(out)


class NativeJKZoneLauncherConfigTests(unittest.TestCase):
    def test_all_jk1_and_mots_mode_settings(self):
        cases = [
            # (game, mode, kwargs, want_rank, want_flags, want_sabers, want_force, want_teams, want_pers)
            ("jk1", "ff-guns", {}, 8, 0x80, False, True, False, False),
            ("jk1", "nf-guns", {}, 0, 0x80, False, False, False, False),
            ("jk1", "ff-sabers", {}, 8, 0x80, True, True, False, False),
            ("jk1", "nf-sabers", {}, 0, 0x80, True, False, False, False),
            ("jk1", "ctf", {}, 8, 0x81, False, True, True, False),
            ("jk1", "nf-ctf", {}, 0, 0x81, False, False, True, False),
            ("jk1", "ff-guns", {"score_limit": 25, "time_limit": 10}, 8, 0x98, False, True, False, False),
            ("jk1", "ff-guns", {"score_limit": 2, "cycle_maps": True}, 8, 0x10, False, True, False, False),
            ("jk1", "nf-sabers", {"score_limit": 5, "playlist": [("JK1MP", "m4.jkl")]}, 0, 0x10, True, False, False, False),
            ("mots", "personalities", {}, 7, 0x80, False, True, False, True),
            ("mots", "ranked-jedi", {}, 8, 0x1080, False, True, False, False),
            ("mots", "sabers", {}, 8, 0x3080, True, True, False, False),
            ("mots", "ktfy", {}, 7, 0x80, False, True, False, True),
            ("mots", "ctf", {}, 7, 0x81, False, True, True, True),
            ("mots", "personalities", {"multi_flags": 0x103, "max_rank": 6}, 6, 0x103, False, True, True, True),
        ]
        for game, mode, kw, rank, flags, sabers, force, teams, pers in cases:
            with self.subTest(game=game, mode=mode, kw=kw):
                ms = J.compute_mode_settings(game, mode, **kw)
                self.assertEqual(ms.max_rank, rank)
                self.assertEqual(ms.multi_flags, flags)
                self.assertEqual(ms.sabers_only, sabers)
                self.assertEqual(ms.force_enabled, force)
                self.assertEqual(ms.teams, teams)
                self.assertEqual(ms.personalities, pers)

        with self.assertRaises(ValueError):
            J.compute_mode_settings("jk1", "personalities")
        with self.assertRaises(ValueError):
            J.compute_mode_settings("jk1", "ktfy")

    def test_playlist_parsing_and_validation(self):
        entries = J.parse_playlist("JK1MP.gob:m4:Bespin Mining Station, lumen_cistern:LC.JKL;jk1mpdem:m4.jkl")
        self.assertEqual(
            entries,
            [
                ("JK1MP", "m4.jkl", "Bespin Mining Station"),
                ("lumen_cistern", "LC.jkl", ""),
                ("jk1mpdem", "m4.jkl", ""),
            ],
        )
        self.assertEqual(
            J.format_playlist(entries),
            "JK1MP:m4.jkl:Bespin Mining Station,lumen_cistern:LC.jkl,jk1mpdem:m4.jkl",
        )
        for bad in ("JK1MP", "bad/ep:m4.jkl", "JK1MP:../evil.jkl", "JK1MP:m4.gob"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                J.parse_playlist(bad)

    def test_cli_validation_demo_playlist_mots_and_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data"
            (data / "resource").mkdir(parents=True)
            (data / "episode").mkdir(parents=True)

            def parse(*argv: str):
                p = J.build_parser()
                return J.validate_args(p.parse_args(list(argv)), p)

            # Demo host defaults to jk1mpdem + m4.jkl, allows empty --seats (solo host).
            demo_host = parse(
                "host", "--relay", LOCAL_RELAY, "--data", str(data), "--demo",
                "--mode", "nf-sabers", "--hit-rules", "hit-what-you-see",
                "--hit-reach", "250", "--tick-rate", "20", "--cycle-maps",
            )
            self.assertEqual(demo_host.game, "jk1")
            self.assertTrue(demo_host.demo)
            self.assertEqual(demo_host.episode, "jk1mpdem")
            self.assertEqual(demo_host.map, "m4.jkl")
            self.assertEqual(demo_host.seat_list, [])
            self.assertEqual(demo_host.hit_rules, "hit-what-you-see")
            self.assertEqual(demo_host.hit_reach, 250)
            self.assertEqual(demo_host.tick_rate, 20)
            self.assertEqual(demo_host.mode_settings.max_rank, 0)
            self.assertEqual(demo_host.mode_settings.multi_flags, 0)  # cycle-maps omits 0x80

            # Cross-episode playlist auto-derives initial episode & map.
            pl_host = parse(
                "host", "--relay", LOCAL_RELAY, "--data", str(data),
                "--seats", "t800,boba,greedo",
                "--playlist", "JK1MP:m4.jkl,JK1MP:m2_bgj.jkl",
                "--score-limit", "2", "--cycle-maps",
            )
            self.assertEqual(pl_host.episode, "JK1MP")
            self.assertEqual(pl_host.map, "m4.jkl")
            self.assertEqual(pl_host.playlist_entries, [("JK1MP", "m4.jkl", ""), ("JK1MP", "m2_bgj.jkl", "")])
            self.assertEqual(pl_host.mode_settings.multi_flags, J.MULTIMODEFLAG_SCORELIMIT)

            # MotS Personalities auto-inferred from --mode personalities.
            mots_host = parse(
                "host", "--relay", LOCAL_RELAY, "--data", str(data),
                "--mode", "personalities", "--host-seat", "mara",
                "--seats", "boba,jan,imp_commando",
            )
            self.assertEqual(mots_host.game, "mots")
            self.assertEqual(mots_host.episode, "JKM_MP")
            self.assertEqual(mots_host.map, "mdm02_freezer.jkl")
            self.assertEqual(mots_host.mode_settings.max_rank, 7)
            self.assertFalse(mots_host.mode_settings.multi_flags & J.MULTIMODEFLAG_RANKED_JEDI)

            # Join by room-id or room-name (with spaces).
            join_by_id = parse("join", "--relay", LOCAL_RELAY, "--data", str(data), "--room-id", "7", "--seats", "t800")
            self.assertEqual(join_by_id.room_id, 7)
            join_by_name = parse(
                "join", "--relay", LOCAL_RELAY, "--data", str(data),
                "--room-name", "Demo Bespin", "--seats", "t800", "--demo",
            )
            self.assertEqual(join_by_name.room_name, "Demo Bespin")
            self.assertTrue(join_by_name.demo)

            # Guards: public relay requires --public-room; non-loopback ws:// rejected; join needs target; demo+mots rejected.
            for bad in (
                ["host", "--data", str(data)],
                ["host", "--relay", "ws://example.com/relay", "--data", str(data)],
                ["host", "--relay", LOCAL_RELAY, "--data", str(data), "--demo", "--game", "mots"],
                ["join", "--relay", LOCAL_RELAY, "--data", str(data), "--seats", "t800"],
                ["host", "--relay", LOCAL_RELAY, "--data", str(data), "--hit-reach", "999"],
            ):
                with self.subTest(bad=bad), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    parse(*bad)

    def test_every_spelling_of_the_public_lobby_needs_consent(self):
        public = (
            "wss://jediknight.zone/relay", "wss://jediknight.zone/relay/", "wss://JediKnight.Zone/relay",
            "wss://jediknight.zone:443/relay", "wss://jediknight.zone./relay", "wss://jediknight.zone/relay?net=2",
            "wss://www.jediknight.zone/relay", " wss://jediknight.zone/relay ",
        )
        private = (LOCAL_RELAY, "wss://relay.example.org/relay", "wss://notjediknight.zone/relay")
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            (data / "resource").mkdir()
            (data / "episode").mkdir()
            engine = data / "engine"
            engine.touch(mode=0o755)
            def parse(relay, *extra):
                parser = J.build_parser()
                argv = ["host", "--engine", str(engine), "--data", str(data), "--relay", relay, *extra]
                return J.validate_args(parser.parse_args(argv), parser)
            for relay in public:
                errors = io.StringIO()
                with self.subTest(relay=relay):
                    with contextlib.redirect_stderr(errors), self.assertRaises(SystemExit):
                        parse(relay)
                    self.assertIn("--public-room", errors.getvalue())
                    self.assertTrue(parse(relay, "--public-room").public_room)
            for relay in private:
                with self.subTest(relay=relay):
                    self.assertFalse(parse(relay).public_room)

    def test_process_control_without_posix_calls(self):
        """A Windows engine can use this launcher: no sysconf, /proc or process groups there."""
        with patch.object(J.os, "sysconf", create=True):
            del J.os.sysconf
            sampler = J.ProcessStatsSampler()
        with patch.object(sampler, "_read_proc", return_value=None):
            self.assertEqual(sampler.sample({"boba": 1}, elapsed=1.0)["process_count"], 0)
        with patch.object(bot_run.os, "name", "nt"), patch.object(bot_run.os, "killpg", side_effect=AssertionError):
            process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
            bot_run.stop_group(process, grace=1)
            self.assertIsNotNone(process.returncode)
            bot_run.stop_group(process, grace=1)
            stuck = Mock(pid=7)
            stuck.poll.return_value = None
            stuck.wait.side_effect = subprocess.TimeoutExpired("bot", 2)
            with self.assertRaisesRegex(RuntimeError, "did not exit"):
                bot_run.stop_group(stuck, grace=0)
            stuck.terminate.assert_called_once_with()

    def test_spectator_upload_rate_only_reaches_the_host(self):
        key = "OPENJKDF2_JKZONE_FEED_KIBPS"
        def build(role, rate):
            return J.build_seat_env(
                engine=Path("openjkdf2"), seat_dir=Path("seat"), run_dir=Path("run"),
                relay=LOCAL_RELAY, role=role, index=0, name="Bot_Jan", skin="ky.3do",
                sound="ky.snd", mode_settings=J.compute_mode_settings("jk1", "ff-guns"),
                behavior_file=Path("behavior.cfg"), persona_file=Path("persona.tsv"),
                room_id=1, base_env={key: rate, "OPENJKDF2_JKZONE_STALE": "bad"},
            )

        for value in ("128", "002048", "4096"):
            with self.subTest(rate=value):
                env = build("host", value)
                self.assertEqual(env[key], str(int(value)))
                self.assertNotIn("OPENJKDF2_JKZONE_STALE", env)
                self.assertNotIn(key, build("join", value))
        for value in ("", "0", "127", "4097", "-256", "512K", "2.5", " 512", "9" * 5000):
            self.assertNotIn(key, build("host", value))

    def test_command_and_env_generation_contracts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = root / "build" / "openjkdf2"
            seat_dir = root / "run" / "lily"
            run_dir = root / "run"
            behavior = run_dir / "behavior.cfg"
            persona = seat_dir / "persona.tsv"
            nav_dir = root / "nav" / "lily"
            tactics_model = (root / "v3.txt", "a" * 64)
            edge_model = (seat_dir / "geometry.weights", "b" * 64)

            gob = _make_gob(root / "mods" / "sbx.gob", {
                "cog/evasion.cog": b"symbols\nend\ncode\nend\n",
                "cog/saberstance.cog": b"symbols\nend\ncode\nend\n",
                "3do/dlil.3do": b"3do",
            })
            mount = resolve_mod_gobs([gob], mod_name="SBX Special")

            ms = J.compute_mode_settings("jk1", "nf-sabers", score_limit=2, cycle_maps=True,
                                         playlist=[("JK1MP", "m4.jkl"), ("JK1MP", "m2_bgj.jkl")])
            cmd = J.build_seat_command(
                engine, mots=False, demo=True, mod_rel_path=J.MOD_REL_PATH,
                name="Bot_Lilitari", skin="dlil.3do", sound="ky.snd",
            )
            self.assertEqual(cmd, [
                str(engine), "-headless", "-jkzoneDemo", "-path", "jkmods/set",
                "-botName", "Bot_Lilitari", "-botSkin", "dlil.3do", "-botSound", "ky.snd",
            ])

            env = J.build_seat_env(
                engine=engine,
                seat_dir=seat_dir,
                run_dir=run_dir,
                relay=LOCAL_RELAY,
                role="host",
                index=0,
                name="Bot_Lilitari",
                skin="dlil.3do",
                sound="ky.snd",
                mode_settings=ms,
                behavior_file=behavior,
                persona_file=persona,
                force_side="dark",
                demo=True,
                direct=True,
                room_name="Demo_SBX",
                password="secret",
                max_players=10,
                episode="JK1MP",
                map_jkl="m4.jkl",
                score_limit=2,
                time_limit=5,
                hit_rules="hit-what-you-see",
                hit_reach=275,
                tick_rate=16,
                playlist=[("JK1MP", "m4.jkl"), ("JK1MP", "m2_bgj.jkl")],
                cycle_maps=True,
                mod_mount=mount,
                sbx="1",
                sbx_style="dual-reverse",
                saber_color="red",
                tactics_model=tactics_model,
                nav_cache_dir=nav_dir,
                edge_model=edge_model,
                base_env={"DISPLAY": ":99", "WAYLAND_DISPLAY": "wayland-0",
                          "LD_LIBRARY_PATH": "/usr/local/lib", "JK_BOT_STALE": "bad"},
            )
            self.assertNotIn("DISPLAY", env)
            self.assertNotIn("WAYLAND_DISPLAY", env)
            self.assertNotIn("JK_BOT_STALE", env)
            self.assertEqual(env["LD_LIBRARY_PATH"], f"{engine.parent}:/usr/local/lib")
            self.assertEqual(env["OPENJKDF2_ROOT"], str(seat_dir))
            self.assertNotIn("OPENJKMOTS_ROOT", env)
            self.assertEqual(env["OPENJKDF2_JKZONE"], LOCAL_RELAY)
            self.assertEqual(env["OPENJKDF2_JKZONE_DEMO"], "1")
            self.assertEqual(env["OPENJKDF2_JKZONE_DIRECT"], "1")
            self.assertEqual(env["OPENJKDF2_JKZONE_MOD_NAME"], "SBX Special")
            self.assertEqual(env["JK_BOT_TRANSPORT"], "jkzone")
            self.assertEqual(env["JK_BOT_JKZONE_HOST"], "1")
            self.assertNotIn("JK_BOT_JKZONE_JOIN", env)
            self.assertEqual(env["JK_BOT_ROOM_NAME"], "Demo_SBX")
            self.assertEqual(env["JK_BOT_PASSWORD"], "secret")
            self.assertEqual(env["JK_BOT_MAX_PLAYERS"], "10")
            self.assertEqual(env["JK_BOT_EPISODE"], "JK1MP")
            self.assertEqual(env["JK_BOT_MAP"], "m4.jkl")
            self.assertEqual(env["JK_BOT_SCORE_LIMIT"], "2")
            self.assertEqual(env["JK_BOT_TIME_LIMIT"], "5")
            self.assertEqual(env["JK_BOT_MULTI_FLAGS"], "0x10")
            self.assertEqual(env["JK_BOT_MAX_RANK"], "0")
            self.assertEqual(env["JK_BOT_HIT_RULES"], "hit-what-you-see")
            self.assertEqual(env["JK_BOT_HIT_REACH"], "275")
            self.assertEqual(env["JK_BOT_TICK_RATE"], "16")
            self.assertEqual(env["JK_BOT_PLAYLIST"], "JK1MP:m4.jkl,JK1MP:m2_bgj.jkl")
            self.assertEqual(env["OPENJKDF2_JKZONE_PLAYLIST"], "JK1MP:m4.jkl,JK1MP:m2_bgj.jkl")
            self.assertEqual(env["JK_BOT_CYCLE_MAPS"], "1")
            self.assertEqual(env["OPENJKDF2_JKZONE_PLAYLIST_LOOP"], "1")
            self.assertEqual(env["JK_BOT_SBX"], "1")
            self.assertEqual(env["JK_BOT_SBX_STYLE"], "dual-reverse")
            self.assertEqual(env["JK_BOT_SABER_COLOR"], "red")
            self.assertEqual(env["ADJOIN_NAV_CACHE"], str(nav_dir))
            self.assertEqual(env["JK_BOT_NAV_MEMORY"], str(nav_dir))
            self.assertEqual(env["JK_BOT_NAV_OBSERVE"], "1")
            self.assertEqual(env["ADJOIN_RED_TRACE"], "1")
            self.assertEqual(env["ADJOIN_EDGE_MODEL"], str(edge_model[0]))
            self.assertEqual(env["ADJOIN_TACTICS_MODEL"], str(tactics_model[0]))

            # MotS joiner sets OPENJKMOTS_ROOT, -motsCompat, JK_BOT_JKZONE_JOIN=1, JK_BOT_PERSONALITY.
            mots_ms = J.compute_mode_settings("mots", "personalities")
            mots_cmd = J.build_seat_command(
                engine, mots=True, demo=False, mod_rel_path=None,
                name="Bot_MaraJade", skin="kyMJ.3do", sound="mj.snd",
            )
            self.assertIn("-motsCompat", mots_cmd)
            self.assertNotIn("-jkzoneDemo", mots_cmd)
            mots_env = J.build_seat_env(
                engine=engine, seat_dir=seat_dir, run_dir=run_dir, relay=LOCAL_RELAY,
                role="join", index=1, name="Bot_MaraJade", skin="kyMJ.3do", sound="mj.snd",
                mode_settings=mots_ms, behavior_file=behavior, persona_file=persona,
                room_id=42, personality="jedi", base_env={},
            )
            self.assertEqual(mots_env["OPENJKMOTS_ROOT"], str(seat_dir))
            self.assertEqual(mots_env["JK_BOT_PERSONALITY"], "jedi")
            self.assertEqual(mots_env["JK_BOT_JKZONE_JOIN"], "1")
            self.assertEqual(mots_env["JK_BOT_JKZONE_ROOM"], "42")
            self.assertNotIn("JK_BOT_JKZONE_HOST", mots_env)

    def test_demo_and_mod_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Pure demo data without jk_.cd -> staged cleanly with generated jk_.cd.
            demo_data = root / "demo-data"
            (demo_data / "resource").mkdir(parents=True)
            (demo_data / "episode").mkdir(parents=True)
            (demo_data / "resource" / "res1demo.gob").write_bytes(b"DEMO_RES")
            (demo_data / "episode" / "jk1mpdem.gob").write_bytes(b"DEMO_EP")
            extra_ep = root / "custom.gob"
            extra_ep.write_bytes(b"CUSTOM_EP")

            seat = root / "seat"
            J.stage_data_tree(demo_data, seat, extra_episodes=[extra_ep])
            self.assertTrue((seat / "resource" / "res1demo.gob").is_file())
            self.assertTrue((seat / "resource" / "jk_.cd").is_file())
            self.assertTrue((seat / "episode" / "jk1mpdem.gob").is_file())
            self.assertTrue((seat / "episode" / "custom.gob").is_file())

            # Multi-GOB staging (priority 001-/002- + merged misc/models.dat).
            g1 = _make_gob(root / "m1.gob", {
                "misc/models.dat": b"numModels: 1\r\n0:\tdlil.3do\tky.snd\r\n",
                "3do/dlil.3do": b"A",
            })
            g2 = _make_gob(root / "m2.gob", {
                "misc/models.dat": b"numModels: 1\r\n0:\tt800hy4.3do\tky.snd\r\n",
                "3do/t800hy4.3do": b"B",
            })
            mount_gobs = resolve_mod_gobs([g1, g2], mod_name="Skins")
            rel = J.stage_mod_mount(mount_gobs, seat)
            self.assertEqual(rel, "jkmods/set")
            self.assertTrue((seat / "jkmods/set/001-m1.gob").is_file())
            self.assertTrue((seat / "jkmods/set/002-m2.gob").is_file())
            merged_models = (seat / "jkmods/set/misc/models.dat").read_text(encoding="latin1")
            self.assertIn("dlil.3do", merged_models)
            self.assertIn("t800hy4.3do", merged_models)

            # mod_dir staging.
            mod_dir = root / "unpacked"
            (mod_dir / "cog").mkdir(parents=True)
            (mod_dir / "cog" / "test.cog").write_bytes(b"symbols\nend\ncode\nend\n")
            mount_dir = resolve_mod_dir(mod_dir)
            J.stage_mod_mount(mount_dir, seat)
            self.assertTrue((seat / "jkmods/set/cog/test.cog").is_file())

            # mod_pack staging.
            pack = _make_gob(root / "packed.gob", {"cog/p.cog": b"pack"})
            mount_pack = resolve_mod_pack(pack)
            J.stage_mod_mount(mount_pack, seat)
            self.assertEqual((seat / "jkmods/set/cog/p.cog").read_bytes(), b"pack")

    def test_nav_line_parsing_and_end_to_end_fake_engine_launch(self):
        edge = (
            "BOT_EDGE_ATTEMPT name=Bot_Lilitari t=3.500 event=arrive "
            "from_key=1a to_key=2b edge=1 dist_mm=800 dz_mm=100 "
            "from_water=0 to_water=0 dest_item=1 base_cost_milli=1200 degree_from=2 degree_to=3"
        )
        obs = edge.replace("BOT_EDGE_ATTEMPT ", "BOT_NAV_OBS ")
        self.assertIsNotNone(J.parse_nav_line(edge, "Bot_Lilitari"))
        self.assertEqual(J.parse_nav_line(obs, "Bot_Lilitari"), J.parse_nav_line(edge, "Bot_Lilitari"))
        self.assertIsNone(J.parse_nav_line(edge, "Bot_Other"))

        # ProcessStatsSampler reads current process cleanly.
        sampler = J.ProcessStatsSampler()
        s1 = sampler.sample({"self": os.getpid()}, elapsed=0.0)
        s2 = sampler.sample({"self": os.getpid()}, elapsed=0.2)
        self.assertGreater(s1["total_rss_mib"], 0.0)
        self.assertGreaterEqual(s2["total_cpu_pct"], 0.0)
        self.assertEqual(sampler.summary()["sample_count"], 2)

        # Full launch() test with a mock headless engine script verifying host->joiner handoff,
        # LiveNavigationMemory persistence, stats.jsonl, and zero stray processes after teardown.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "demo-data"
            (data / "resource").mkdir(parents=True)
            (data / "episode").mkdir(parents=True)
            (data / "resource" / "res1demo.gob").write_bytes(b"RES")
            (data / "episode" / "jk1mpdem.gob").write_bytes(b"EP")
            nav_dir = root / "nav"
            runtime = root / "runtime"
            marker_dir = root / "markers"
            marker_dir.mkdir()

            fake_engine = root / "openjkdf2"
            fake_engine.write_text(
                f"#!{sys.executable}\n"
                "import json, os, signal, sys, time\n"
                "alive = True\n"
                "def stop(_s, _f):\n"
                "    global alive\n"
                "    alive = False\n"
                "signal.signal(signal.SIGTERM, stop)\n"
                "name = os.environ['JK_BOT_NAME']\n"
                "role = 'host' if os.environ.get('JK_BOT_JKZONE_HOST') == '1' else 'join'\n"
                f"open({str(marker_dir)!r} + '/' + name + '.json', 'w').write(json.dumps({{\n"
                "    'role': role, 'argv': sys.argv[1:], 'room': os.environ.get('JK_BOT_JKZONE_ROOM'),\n"
                "    'demo': os.environ.get('OPENJKDF2_JKZONE_DEMO'),\n"
                "    'elite': os.environ.get('JK_BOT_ELITE'), 'style': os.environ.get('JK_BOT_FORCE_STYLE'),\n"
                "    'relay': os.environ.get('OPENJKDF2_JKZONE'),\n"
                "    'display': os.environ.get('DISPLAY'),\n"
                "    'ld': os.environ.get('LD_LIBRARY_PATH'),\n"
                "}))\n"
                "if role == 'host':\n"
                "    print('BOT_JKZONE_HOST room=77 episode=jk1mpdem map=m4.jkl hit_rules=classic', flush=True)\n"
                "    print('BOT_JOINED slot=0 net=1', flush=True)\n"
                "else:\n"
                "    print('BOT_JOINED slot=1 net=2', flush=True)\n"
                "print(f'BOT_EDGE_ATTEMPT name={name} t=1.200 event=arrive from_key=aa to_key=bb edge=1 dist_mm=500 dz_mm=0 from_water=0 to_water=0 dest_item=0 base_cost_milli=1000 degree_from=2 degree_to=2', flush=True)\n"
                "print(f'BOT_NAV_OBS name={name} t=2.200 event=stall from_key=bb to_key=cc edge=1 dist_mm=600 dz_mm=100 from_water=0 to_water=0 dest_item=0 base_cost_milli=1100 degree_from=2 degree_to=2', flush=True)\n"
                "while alive:\n"
                "    time.sleep(0.05)\n",
                encoding="utf-8",
            )
            fake_engine.chmod(fake_engine.stat().st_mode | stat.S_IEXEC)

            parser = J.build_parser()
            args = J.validate_args(
                parser.parse_args([
                    "host",
                    "--relay", LOCAL_RELAY,
                    "--engine", str(fake_engine),
                    "--data", str(data),
                    "--runtime", str(runtime),
                    "--demo",
                    "--host-seat", "lily",
                    "--seats", "boba,scout_trooper",
                    "--nav-memory", str(nav_dir),
                    "--stagger", "0.05",
                    "--stats-interval", "0.1",
                    "--seconds", "0.4",
                ]),
                parser,
            )
            code, run_dir = J.launch(args)
            self.assertEqual(code, 0)
            session = json.loads((run_dir / "session.json").read_text(encoding="utf-8"))
            self.assertEqual(session["result"], "duration_complete")
            self.assertEqual(session["room_id"], 77)
            self.assertEqual(len(session["bots"]), 3)
            self.assertTrue(all(b["joined"] for b in session["bots"]))
            self.assertIn("stats_summary", session)
            self.assertTrue((run_dir / "stats.jsonl").is_file())

            # Verify host and joiner received exact env/args and zero DISPLAY.
            host_meta = json.loads((marker_dir / "Bot_Lilitari.json").read_text(encoding="utf-8"))
            join_meta = json.loads((marker_dir / "Bot_BobaFett.json").read_text(encoding="utf-8"))
            scout_meta = json.loads((marker_dir / "Bot_ScoutTrp.json").read_text(encoding="utf-8"))
            for meta, flag in ((host_meta, "1"), (join_meta, "1"), (scout_meta, "0")):
                self.assertEqual(meta["elite"], flag)
                self.assertEqual(meta["style"], "competitive")
            self.assertEqual({b["id"] for b in session["bots"] if not b["elite"]}, {"scout_trooper"})
            self.assertEqual(host_meta["role"], "host")
            self.assertEqual(join_meta["role"], "join")
            self.assertEqual(join_meta["room"], "77")
            self.assertEqual(host_meta["demo"], "1")
            self.assertEqual(join_meta["demo"], "1")
            self.assertIsNone(host_meta["display"])
            self.assertIn(str(fake_engine.parent), host_meta["ld"])
            self.assertIn("-headless", host_meta["argv"])
            self.assertIn("-jkzoneDemo", host_meta["argv"])

            # Verify LiveNavigationMemory persisted BOTH BOT_EDGE_ATTEMPT and BOT_NAV_OBS to SQLite!
            engine_sha = hashlib.sha256(fake_engine.read_bytes()).hexdigest()
            mem = LiveNavigationMemory(nav_dir, "lily", engine_sha, 8, game="jk")
            snap = mem.bank("ff-guns").snapshot()
            self.assertIsNotNone(snap)
            self.assertEqual(snap[2], 2)

            # Verify 0 stray child processes remain.
            for bot in session["bots"]:
                with self.assertRaises(ProcessLookupError):
                    os.kill(bot["pid"], 0)

    def test_join_subcommand_retail_demo_staging_and_sigterm_teardown(self):
        """Retail JK1 data without jk1mpdem.gob stages cleanly for join and tears down on SIGTERM."""
        import subprocess
        import time

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Retail JK1 data WITHOUT jk1mpdem.gob (relies on engine auto-fetch).
            retail_data = root / "retail-jk1"
            (retail_data / "resource").mkdir(parents=True)
            (retail_data / "episode").mkdir(parents=True)
            (retail_data / "resource" / "Res1hi.gob").write_bytes(b"R1")
            (retail_data / "resource" / "Res2.gob").write_bytes(b"R2")
            (retail_data / "episode" / "JK1MP.gob").write_bytes(b"MP")
            runtime = root / "runtime"
            pid_file = root / "bot.pid"
            env_file = root / "bot.env.json"

            fake_engine = root / "openjkdf2"
            fake_engine.write_text(
                f"#!{sys.executable}\n"
                "import json, os, signal, time\n"
                "alive = True\n"
                "def stop(_s, _f):\n"
                "    global alive\n"
                "    alive = False\n"
                "signal.signal(signal.SIGTERM, stop)\n"
                f"open({str(pid_file)!r}, 'w').write(str(os.getpid()))\n"
                f"open({str(env_file)!r}, 'w').write(json.dumps({{\n"
                "    'join': os.environ.get('JK_BOT_JKZONE_JOIN'),\n"
                "    'room': os.environ.get('JK_BOT_JKZONE_ROOM'),\n"
                "    'room_name': os.environ.get('JK_BOT_JKZONE_ROOM_NAME'),\n"
                "    'pw': os.environ.get('JK_BOT_PASSWORD'),\n"
                "    'root': os.environ.get('OPENJKDF2_ROOT'),\n"
                "}))\n"
                "print('BOT_JOINED slot=1 net=2', flush=True)\n"
                "while alive:\n"
                "    time.sleep(0.05)\n",
                encoding="utf-8",
            )
            fake_engine.chmod(fake_engine.stat().st_mode | stat.S_IEXEC)

            proc = subprocess.Popen(
                [
                    sys.executable, "-m", "bots.jkzone", "join",
                    "--relay", LOCAL_RELAY,
                    "--engine", str(fake_engine),
                    "--data", str(retail_data),
                    "--runtime", str(runtime),
                    "--room-id", "12",
                    "--room-name", "Demo Bespin",
                    "--password", "pass",
                    "--seats", "t800",
                    "--no-nav-memory",
                    "--stats-interval", "0",
                    "--seconds", "30",
                ],
                cwd=str(Path(__file__).resolve().parents[1]),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            try:
                deadline = time.monotonic() + 10.0
                while not pid_file.is_file() and time.monotonic() < deadline:
                    time.sleep(0.05)
                self.assertTrue(pid_file.is_file(), "Fake joiner engine never started")
                child_pid = int(pid_file.read_text(encoding="ascii").strip())
                meta = json.loads(env_file.read_text(encoding="utf-8"))
                self.assertEqual(meta["join"], "1")
                self.assertEqual(meta["room"], "12")
                self.assertEqual(meta["room_name"], "Demo Bespin")
                self.assertEqual(meta["pw"], "pass")
                # Staged episode/ exists and is writable for auto-fetch of jk1mpdem.gob.
                self.assertTrue((Path(meta["root"]) / "episode").is_dir())
                self.assertFalse((Path(meta["root"]) / "episode" / "jk1mpdem.gob").exists())

                proc.terminate()
                proc.wait(timeout=10)
                self.assertEqual(proc.returncode, 0)
                with self.assertRaises(ProcessLookupError):
                    os.kill(child_pid, 0)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
                if proc.stdout:
                    proc.stdout.close()


class JKZoneMockLobbyTests(unittest.IsolatedAsyncioTestCase):
    async def test_relay_protocol_demo_room_signal_binary_and_close(self):
        async with JKZoneMockLobby() as lobby:
            async with aiohttp.ClientSession() as sess:
                host_ws = await sess.ws_connect(f"{lobby.relay_url}?net=2&pw=1")
                join_ws = await sess.ws_connect(f"{lobby.relay_url}?net=2&pw=1")
                mots_ws = await sess.ws_connect(f"{lobby.relay_url}?net=2&pw=1")
                watch_ws = await sess.ws_connect(f"{lobby.relay_url}?net=2&pw=1")
                old_ws = await sess.ws_connect(f"{lobby.relay_url}?net=1&pw=1")

                # Initial handshake: ice W10= + lobby links pw spect feed.
                for ws in (host_ws, join_ws, mots_ws, watch_ws, old_ws):
                    self.assertEqual(await ws.receive_str(), f"ice {ICE_EMPTY_B64}")
                    self.assertEqual(await ws.receive_str(), LOBBY_CAPS)

                # ping -> pong, ice -> ice W10=.
                await host_ws.send_str("ping")
                self.assertEqual(await host_ws.receive_str(), "pong")
                await host_ws.send_str("ice")
                self.assertEqual(await host_ws.receive_str(), f"ice {ICE_EMPTY_B64}")

                # hello + host passworded Demo room.
                await host_ws.send_str("hello jk1 " + base64.b64encode(b"Bot_Lilitari").decode())
                await join_ws.send_str("hello jk1 " + base64.b64encode(b"Bot_T800Hybrid").decode())
                demo_entry = make_entry_hex("Demo_Bespin", episode="jk1mpdem", level="m4.jkl",
                                            max_players=10, password="pw123")
                await host_ws.send_str(f"host {demo_entry}")
                self.assertEqual(await host_ws.receive_str(), "hosted 1")
                seat_host = await host_ws.receive_str()
                self.assertRegex(seat_host, r"^seat 1 1 [0-9a-f]{32}$")

                # list & list jk1 include demo room with password stripped; list mots excludes jk1 room.
                await join_ws.send_str("list jk1")
                listed = await join_ws.receive_str()
                parts = listed.split()
                self.assertEqual(parts[0], "list")
                self.assertEqual(parts[1], "1")
                self.assertEqual(parts[2], "1")
                # Password region in listed entry must be zeroed while 0x400 flag is set.
                listed_raw = bytes.fromhex(parts[3][:480])
                self.assertEqual(listed_raw[152:216], b"\x00" * 64)
                self.assertTrue(struct.unpack_from("<I", listed_raw, 216)[0] & 0x400)

                await mots_ws.send_str("list mots")
                self.assertEqual(await mots_ws.receive_str(), "list")

                # watch receives live status JSON with Demo room.
                await watch_ws.send_str("watch")
                status_line = await watch_ws.receive_str()
                self.assertTrue(status_line.startswith("status "))
                status_obj = json.loads(base64.b64decode(status_line[7:]))
                self.assertEqual(len(status_obj["games"]), 1)
                self.assertEqual(status_obj["games"][0]["episode"], "jk1mpdem")
                self.assertTrue(status_obj["games"][0]["locked"])

                # Netcode mismatch rejected.
                await old_ws.send_str("join 1")
                self.assertEqual(await old_ws.receive_str(), "error version newer")

                # Wrong password rejected, correct UTF-16LE hex password accepted.
                await join_ws.send_str("join 1")
                self.assertEqual(await join_ws.receive_str(), "error password")
                await join_ws.send_str("join 1 " + "wrong".encode("utf-16-le").hex())
                self.assertEqual(await join_ws.receive_str(), "error password")
                await join_ws.send_str("join 1 " + "pw123".encode("utf-16-le").hex())
                self.assertEqual(await host_ws.receive_str(), "peer-joined 2")
                seat_join = await join_ws.receive_str()
                self.assertRegex(seat_join, r"^seat 1 2 [0-9a-f]{32}$")

                # welcome forwarded stripped from host to peer.
                await host_ws.send_str(f"welcome 2 {demo_entry}")
                welcome_msg = await join_ws.receive_str()
                self.assertTrue(welcome_msg.startswith("welcome 2 "))
                self.assertEqual(bytes.fromhex(welcome_msg.split()[2][:480])[152:216], b"\x00" * 64)

                # WebRTC signaling relayed in both directions with sender ID swapped.
                sdp = base64.b64encode(b'{"type":"offer","sdp":"v=0"}').decode()
                await join_ws.send_str(f"signal 1 {sdp}")
                self.assertEqual(await host_ws.receive_str(), f"signal 2 {sdp}")
                ans = base64.b64encode(b'{"type":"answer","sdp":"v=0"}').decode()
                await host_ws.send_str(f"signal 2 {ans}")
                self.assertEqual(await join_ws.receive_str(), f"signal 1 {ans}")

                # Binary relay: joiner->host stamps real from=2; host->joiner preserves forwarded from.
                await join_ws.send_bytes(struct.pack("<II", 999, 1) + b"HELLO_HOST")
                pkt_at_host = await host_ws.receive_bytes()
                self.assertEqual(struct.unpack_from("<II", pkt_at_host, 0), (2, 1))
                self.assertEqual(pkt_at_host[8:], b"HELLO_HOST")

                await host_ws.send_bytes(struct.pack("<II", 1, 2) + b"HELLO_PEER")
                pkt_at_peer = await join_ws.receive_bytes()
                self.assertEqual(struct.unpack_from("<II", pkt_at_peer, 0), (1, 2))
                self.assertEqual(pkt_at_peer[8:], b"HELLO_PEER")

                # Host bye closes room and notifies peer with host-left.
                await host_ws.send_str("bye")
                self.assertEqual(await join_ws.receive_str(), "host-left")

                await join_ws.send_str("list")
                self.assertEqual(await join_ws.receive_str(), "list")

                for ws in (host_ws, join_ws, mots_ws, watch_ws, old_ws):
                    await ws.close()

    async def test_spectator_feed_jkf1_validation_commands_and_uploads(self):
        async with JKZoneMockLobby() as lobby:
            async with aiohttp.ClientSession() as sess:
                host_ws = await sess.ws_connect(f"{lobby.relay_url}?net=2&pw=1")
                await host_ws.receive_str()  # ice
                await host_ws.receive_str()  # lobby
                entry = make_entry_hex("FeedRoom", episode="JK1MP", level="m4.jkl")
                await host_ws.send_str(f"host {entry}")
                await host_ws.receive_str()  # hosted 1
                await host_ws.receive_str()  # seat 1 1 <key>

                await host_ws.send_str("feed")
                feed_line = await host_ws.receive_str()
                parts = feed_line.split()
                self.assertEqual(parts[0], "feed")
                self.assertEqual(parts[1], "1")
                token = parts[2]
                self.assertRegex(token, r"^[0-9a-f]{32}$")

                # Wrong upload token rejected with 403.
                async with sess.get(f"{lobby.http_url}/feed/1?up={'0' * 32}") as bad_r:
                    self.assertEqual(bad_r.status, 403)

                feed_ws = await sess.ws_connect(f"ws://{lobby.host}:{lobby.port}/feed/1?up={token}")

                # Send multi-chunk keyframe (kind 1 + kind 2 with JKF1 header & end trailer).
                header_json = {
                    "v": 1, "game": "jk1", "episode": "JK1MP", "map": "m4.jkl",
                    "t": 1234, "mode": 0x80, "sum": 0xDEADBEEF, "tail": "",
                }
                kf1 = _make_feed_chunk(1, [
                    b"JKF1" + json.dumps(header_json).encode("utf-8"),
                    b"\x01\x02world-packet-1",
                ])
                kf2 = _make_feed_chunk(2, [
                    b"\x03\x04world-packet-2",
                    b'JKF1{"v":1,"end":true}',
                ])
                live0 = _make_feed_chunk(0, [b"pktA", b"pktB"])
                bad_chunk = b"\x00\x05\x00AB"  # truncated length

                # Verify helper parsers directly too.
                self.assertEqual(parse_jkf1_record(parse_feed_chunk(kf1)["records"][0])["map"], "m4.jkl")
                self.assertTrue(parse_jkf1_record(parse_feed_chunk(kf2)["records"][-1])["end"])

                await feed_ws.send_bytes(kf1)
                await feed_ws.send_bytes(kf2)
                await feed_ws.send_bytes(live0)
                await feed_ws.send_bytes(bad_chunk)

                # Trigger "key" and "say" commands via /_test/feed_cmd!
                async with sess.post(f"{lobby.http_url}/_test/feed_cmd", json={"room": 1, "cmd": "key"}) as r:
                    self.assertEqual(r.status, 200)
                    self.assertTrue((await r.json())["ok"])
                self.assertEqual(await feed_ws.receive_str(), "key")

                say_cmd = "say WatchTester (watching): hello"
                async with sess.post(f"{lobby.http_url}/_test/feed_cmd", json={"room": 1, "cmd": say_cmd}) as r:
                    self.assertEqual(r.status, 200)
                self.assertEqual(await feed_ws.receive_str(), say_cmd)

                # Test BOTH PUT /feed/<room>/mod/<fp>/<part> (kit 310) AND POST /feed/<room>/upload.
                fp = "a" * 64
                async with sess.put(f"{lobby.http_url}/feed/1/mod/{fp}/info?up={token}",
                                    data=b'{"status":"ok","parts":1}') as r:
                    self.assertEqual(r.status, 200)
                async with sess.put(f"{lobby.http_url}/feed/1/mod/{fp}/0?up={token}",
                                    data=b"\x00BLOCKDATA") as r:
                    self.assertEqual(r.status, 200)
                async with sess.get(f"{lobby.http_url}/feed/1/mod/{fp}/0") as r:
                    self.assertEqual(r.status, 200)
                    self.assertEqual(await r.read(), b"\x00BLOCKDATA")
                async with sess.post(f"{lobby.http_url}/feed/1/upload?up={token}",
                                     data=b"CUSTOM_BLOCK") as r:
                    self.assertEqual(r.status, 200)
                async with sess.post(f"{lobby.http_url}/feed/1/upload?up={'f' * 32}",
                                     data=b"NOPE") as r:
                    self.assertEqual(r.status, 403)

                # Verify /_test/stats captured everything accurately.
                async with sess.get(f"{lobby.http_url}/_test/stats") as r:
                    self.assertEqual(r.status, 200)
                    stats = await r.json()
                feed_stat = stats["feeds"]["1"]
                self.assertTrue(feed_stat["connected"])
                self.assertEqual(feed_stat["keyframes"], 1)
                self.assertEqual(feed_stat["complete_keyframes"], 1)
                self.assertEqual(feed_stat["end_markers"], 1)
                self.assertEqual(feed_stat["kind0_chunks"], 1)
                self.assertEqual(feed_stat["kind1_chunks"], 1)
                self.assertEqual(feed_stat["kind2_chunks"], 1)
                self.assertEqual(feed_stat["live_packets"], 2)
                self.assertEqual(feed_stat["keyframe_packets"], 4)
                self.assertEqual(feed_stat["invalid_chunks"], 1)
                self.assertEqual(feed_stat["last_header"]["episode"], "JK1MP")
                self.assertEqual(feed_stat["commands_sent"], ["key", say_cmd])
                self.assertEqual(len(feed_stat["uploads"]), 3)

                await feed_ws.close()
                await host_ws.close()

    async def test_demo_http_endpoint_synthetic_and_verified_real(self):
        # Synthetic demo directory (verify_demo_sha=False).
        with tempfile.TemporaryDirectory() as tmp:
            demo_dir = Path(tmp)
            (demo_dir / "episode").mkdir()
            (demo_dir / "resource").mkdir()
            (demo_dir / "episode" / "jk1mpdem.gob").write_bytes(b"FAKE_DEMO_EP")
            (demo_dir / "resource" / "res1demo.gob").write_bytes(b"FAKE_DEMO_RES")
            async with JKZoneMockLobby(demo_dir=demo_dir, verify_demo_sha=False) as lobby:
                async with aiohttp.ClientSession() as sess:
                    async with sess.get(f"{lobby.http_url}/levels/demo/{DEMO_EPISODE_FILENAME}") as r:
                        self.assertEqual(r.status, 200)
                        self.assertEqual(await r.read(), b"FAKE_DEMO_EP")
                    async with sess.get(f"{lobby.http_url}/levels/demo/{DEMO_RES_FILENAME}") as r:
                        self.assertEqual(r.status, 200)
                        self.assertEqual(await r.read(), b"FAKE_DEMO_RES")
                    async with sess.get(f"{lobby.http_url}/levels/demo/unknown.gob") as r:
                        self.assertEqual(r.status, 404)
                    async with sess.get(f"{lobby.http_url}/_test/stats") as r:
                        stats = await r.json()
                        self.assertEqual(len(stats["demo_downloads"]), 2)

        # Verified real 1997 demo GOB test when local demo-data exists.
        real_ep = DEFAULT_DEMO_DIR / "episode" / "jk1mpdem.gob"
        if real_ep.is_file():
            async with JKZoneMockLobby(demo_dir=DEFAULT_DEMO_DIR, verify_demo_sha=True) as lobby:
                async with aiohttp.ClientSession() as sess:
                    async with sess.get(f"{lobby.http_url}/levels/demo/{DEMO_EPISODE_FILENAME}") as r:
                        self.assertEqual(r.status, 200)
                        body = await r.read()
                        self.assertEqual(len(body), DEMO_EPISODE_SIZE)
                        self.assertEqual(hashlib.sha256(body).hexdigest(), DEMO_EPISODE_SHA256)

    async def test_two_arg_host_password_peer_leave_and_cli_mode(self):
        import subprocess

        # 2-arg `host <entryHex> <pw>` + peer `leave` -> host receives `peer-left 2`.
        async with JKZoneMockLobby() as lobby:
            async with aiohttp.ClientSession() as sess:
                host_ws = await sess.ws_connect(f"{lobby.relay_url}?net=2&pw=1")
                join_ws = await sess.ws_connect(f"{lobby.relay_url}?net=2&pw=1")
                for ws in (host_ws, join_ws):
                    await ws.receive_str()
                    await ws.receive_str()
                entry = make_entry_hex("ArgPwRoom", episode="JK1MP", level="m10.jkl")
                await host_ws.send_str(f"host {entry} topsecret")
                self.assertEqual(await host_ws.receive_str(), "hosted 1")
                await host_ws.receive_str()  # seat

                await join_ws.send_str("join 1 wrong")
                self.assertEqual(await join_ws.receive_str(), "error password")
                await join_ws.send_str("join 1 topsecret")
                self.assertEqual(await host_ws.receive_str(), "peer-joined 2")
                await join_ws.receive_str()  # seat

                await join_ws.send_str("leave")
                self.assertEqual(await host_ws.receive_str(), "peer-left 2")
                await join_ws.close()
                await host_ws.close()

        # Standalone CLI mode boots cleanly, writes ready-file, serves /_test/stats, stops on SIGTERM.
        with tempfile.TemporaryDirectory() as tmp:
            ready = Path(tmp) / "ready.json"
            proc = subprocess.Popen(
                [
                    sys.executable, "tests/jkzone_mock_lobby.py",
                    "--host", "127.0.0.1", "--port", "0",
                    "--ready-file", str(ready),
                ],
                cwd=str(Path(__file__).resolve().parents[1]),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            try:
                line = await asyncio.to_thread(proc.stdout.readline)
                info = json.loads(line)
                self.assertTrue(info["ready"])
                self.assertGreater(info["port"], 0)
                self.assertTrue(ready.is_file())
                async with aiohttp.ClientSession() as sess:
                    async with sess.get(f"{info['http_url']}/_test/stats") as r:
                        self.assertEqual(r.status, 200)
                        self.assertEqual((await r.json())["totals"]["active_rooms"], 0)
                proc.terminate()
                await asyncio.to_thread(proc.wait, 5)
                self.assertEqual(proc.returncode, 0)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
                for s in (proc.stdout, proc.stderr):
                    if s:
                        s.close()


if __name__ == "__main__":
    unittest.main()
