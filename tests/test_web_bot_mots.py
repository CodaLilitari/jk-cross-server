"""Mysteries of the Sith (MotS) bot support: .GOO discovery, /mots VFS, Personalities
class specialists, jkMultiEntry mode decoding, headless defaults, catalog and native
launcher. Synthetic fixtures always run; retail-data checks run when the clean retail
MotS baseline is mounted."""
from __future__ import annotations

import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from argparse import Namespace
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from bots import run, settings
from manager import config as conf, content
from web_bots import headless as H
from web_bots import join_room as J
from web_bots import serve
from web_bots.join_room import SelectedRoom

RETAIL = Path(os.environ.get("ADJOIN_MOTS_RETAIL_DATA") or "/nonexistent/mots-retail-clean")
LOCAL = "ws://127.0.0.1:18080/relay"
SPECIALISTS = {
    # profile id: (class, models.dat skin, sound) -- exact JKMRES.GOO/misc/models.dat pairs.
    "mara": ("jedi", "kyMJ.3do", "mj.snd"), "dark_mara": ("jedi", "kydm.3do", "mj.snd"),
    "luke": ("jedi", "kyluke.3do", "ky.snd"), "vader": ("jedi", "kydarth.3do", "kydarth.snd"),
    "boba_fett": ("bounty", "kyH4.3do", "kyBobaFett.snd"), "bossk": ("bounty", "kyI14.3do", "kybossk.snd"),
    "ig88": ("bounty", "kyC5.3do", "ky.snd"), "greedo": ("bounty", "kyA17.3do", "kygreedo.snd"),
    "jan_ors": ("scout", "kyA10.3do", "mj.snd"), "scout_trooper": ("scout", "kyst.3do", "kyst.snd"),
    "tie_pilot": ("scout", "kytp.3do", "kyst.snd"), "cyborg_scout": ("scout", "kyB3.3do", "ky.snd"),
    "imp_commando": ("soldier", "kyA11.3do", "kyipcom.snd"), "stormtrooper": ("soldier", "kyM13.3do", "kyipcom.snd"),
    "rebel_cmdr": ("soldier", "kyrm.3do", "ky.snd"), "imp_admiral": ("soldier", "kyG7.3do", "kyipcom.snd"),
}


def goo(path, episode_type=2, maps=("mdm02_freezer.jkl",), title="Fixture"):
    """A real GOB/GOO index with episode.jk and JKL members."""
    members = [("episode.jk", f'"{title}"\nTYPE {episode_type}\n'.encode())]
    members += [("jkl\\" + name, b"# authored fixture\n") for name in maps]
    payload, entries = bytearray(), []
    for name, data in members:
        entries.append(struct.pack("<II128s", 12 + len(payload), len(data), name.encode()))
        payload.extend(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"GOB " + struct.pack("<II", 20, 12 + len(payload)) + payload +
                     struct.pack("<I", len(entries)) + b"".join(entries))


def mots_tree(root, *, saber=True, marker=True, sound="JKMSNDLO.GOO", resource="JKMRES.GOO"):
    """A retail-shaped MotS install (upper-case names, as on the CD)."""
    (root / "resource").mkdir(parents=True)
    (root / "resource" / resource).write_bytes(b"jkmres")
    (root / "resource" / sound).write_bytes(b"jkmsnd")
    if marker:
        (root / "resource" / "JK_.CD").write_bytes(struct.pack("<I", 0x3B426929))
    goo(root / "episode/JKM_MP.GOO", 2, ("mdm02_freezer.jkl", "k1.jkl"))
    goo(root / "episode/JKM_KFY.GOO", 8, ("k1.jkl", "k2.jkl"))
    if saber:
        goo(root / "episode/JKM_SABER.GOO", 16, ("MSB1_Home.jkl",))
    goo(root / "episode/JKM.GOO", 1, ("s1l1_rebelbase.jkl",))
    return root


def entry(episode=b"JKM_MP", level=b"mdm02_freezer.jkl", flags=0x1000, rank=8):
    raw = bytearray(240)
    raw[88:88 + len(episode)] = episode
    raw[120:120 + len(level)] = level
    struct.pack_into("<I", raw, 228, flags)
    struct.pack_into("<i", raw, 236, rank)
    return raw


class SharedTables(unittest.TestCase):
    def test_models_dat_has_55_entries_across_classes(self):
        self.assertEqual(len(settings.MOTS_MODELS), 55)
        counts = {cls: sum(1 for row in settings.MOTS_MODELS if row[2] == cls) for cls in range(5)}
        self.assertEqual(counts, {0: 19, 1: 10, 2: 8, 3: 9, 4: 9})
        self.assertEqual(settings.mots_model("KYMJ.3DO"), ("kyMJ.3do", "mj.snd", 1))
        self.assertIsNone(settings.mots_model("dlil.3do"))

    @unittest.skipUnless((RETAIL / "resource/JKMRES.GOO").is_file(), "retail MotS baseline not mounted")
    def test_table_matches_retail_models_dat(self):
        rows = {r["name"].casefold(): r for r in content.archive_index(RETAIL / "resource/JKMRES.GOO")}
        found = rows["misc/models.dat"]
        with (RETAIL / "resource/JKMRES.GOO").open("rb") as f:
            f.seek(found["offset"])
            text = f.read(found["size"]).decode("latin1")
        retail = []
        for line in text.splitlines():
            parts = line.split("#")[0].split()
            if parts and parts[0].rstrip(":").isdigit() and len(parts) >= 4:
                retail.append((parts[1], parts[2], int(parts[3])))
        self.assertEqual(retail, [row[:3] for row in settings.MOTS_MODELS])

    def test_personality_aliases(self):
        for value, index in (("jedi", 1), ("BH", 2), ("bounty-hunter", 2), ("bounty_hunter", 2), ("3", 3),
                             ("Soldier", 4), ("auto", 0), ("", 0), (None, 0)):
            self.assertEqual(settings.personality_index(value), index)
        with self.assertRaises(ValueError):
            settings.personality_index("mercenary")

    def test_balanced_rotation_and_overrides(self):
        roster = ["lily", "red", "biddy", "t800", "crownbraid"]
        self.assertEqual(settings.assign_personalities(roster),
                         {"lily": "jedi", "red": "bounty", "biddy": "scout", "t800": "soldier", "crownbraid": "jedi"})
        mixed = settings.assign_personalities(roster, overrides={"red": "jedi"}, preferred={"t800": "bounty"})
        self.assertEqual(mixed["red"], "jedi")
        self.assertEqual(mixed["t800"], "bounty")
        self.assertEqual(sorted(list(mixed.values())[:4]), sorted(["jedi", "bounty", "scout", "soldier"]))
        # Deterministic: same input, same map.
        self.assertEqual(settings.assign_personalities(roster), settings.assign_personalities(roster))


class Profiles(unittest.TestCase):
    def test_only_scout_trooper_defaults_to_standard_combat(self):
        profiles = run.load_profiles(mots=True)
        self.assertEqual({p["force_style"] for p in profiles.values()}, {"competitive"})
        for roster in (profiles, serve.ROOM_PLAYERS):
            self.assertEqual({key for key in roster if not settings.default_elite(key)}, {"scout_trooper"})

    def test_jk_roster_unchanged_and_specialists_opt_in(self):
        jk = run.load_profiles()
        self.assertEqual(tuple(jk), settings.PROFILE_IDS)
        everyone = run.load_profiles(mots=True)
        self.assertEqual(tuple(everyone), settings.PROFILE_IDS + settings.MOTS_PROFILE_IDS)
        for ident in settings.PROFILE_IDS:
            self.assertEqual((jk[ident]["model"], jk[ident]["sound"]),
                             (everyone[ident]["model"], everyone[ident]["sound"]))

    def test_all_four_class_specialists(self):
        profiles = run.load_profiles(mots=True)
        by_class = {}
        for ident, (cls, skin, sound) in SPECIALISTS.items():
            row = profiles[ident]
            self.assertEqual((row["mots_personality"], row["mots_skin"], row["mots_sound"]), (cls, skin, sound))
            self.assertEqual(settings.mots_model(skin)[1:], (sound, settings.personality_index(cls)))
            by_class.setdefault(cls, []).append(ident)
            # Wearing its own class it keeps the exact retail skin/sound pair.
            self.assertEqual(run.bot_character({"game": "mots", "teams": False, "game_flags": 0}, row, cls),
                             (skin, sound))
        self.assertEqual({k: len(v) for k, v in by_class.items()}, {"jedi": 4, "bounty": 4, "scout": 4, "soldier": 4})

    def test_bad_mots_metadata_is_rejected(self):
        original = json.loads(run.PROFILE_FILE.read_text())
        for field, value in (("mots_skin", "dlil.3do"), ("mots_skin", "../kyMJ.3do"),
                             ("mots_personality", "mercenary"), ("mots_sound", "x.wav")):
            changed = json.loads(json.dumps(original))
            changed["mots_profiles"][0][field] = value
            with tempfile.TemporaryDirectory() as d, self.subTest(field=field, value=value):
                path = Path(d) / "p.json"
                path.write_text(json.dumps(changed))
                with self.assertRaises(ValueError):
                    run.load_profiles(path, mots=True)
                with self.assertRaises(ValueError):  # validated even when only JK rows are returned
                    run.load_profiles(path)
        changed = json.loads(json.dumps(original))
        changed["mots_profiles"][0]["name"] = "Bot_bobafett"
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "p.json"
            path.write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError, "unique"):
                run.load_profiles(path)


class SkinResolution(unittest.TestCase):
    def test_jk1_bots_fall_back_to_matching_mots_skins(self):
        cases = {"lily": ("jedi", "kydm.3do", "mj.snd"), "crownbraid": ("jedi", "kyMJ.3do", "mj.snd"),
                 "t800": ("bounty", "kyC5.3do", "ky.snd"), "yun": ("jedi", "kyA18.3do", "kyYun.snd"),
                 "sariss": ("jedi", "kyA9.3do", "mj.snd"), "jerec": ("jedi", "kyA19.3do", "kyJerec.snd"),
                 "boba": ("bounty", "kyH4.3do", "kyBobaFett.snd"), "jan": ("scout", "kyA10.3do", "mj.snd"),
                 "biddy": ("jedi", "ky.3do", "ky.snd")}
        for ident, (cls, skin, sound) in cases.items():
            with self.subTest(ident=ident):
                self.assertEqual(settings.resolve_mots_skin(ident, None, cls), (skin, sound))

    def test_wrong_class_picks_a_valid_skin_of_the_seat_class(self):
        for ident in list(serve.ROOM_PLAYERS) + ["anyone"]:
            for cls in settings.PERSONALITIES:
                model = serve.ROOM_PLAYERS.get(ident, ("", "ky.3do"))[1]
                skin, sound = settings.resolve_mots_skin(ident, model, cls)
                found = settings.mots_model(skin)
                self.assertEqual(found[2], settings.personality_index(cls), (ident, cls, skin))
                self.assertEqual(found[1], sound)
        # Stable per seat.
        self.assertEqual(settings.resolve_mots_skin("t800", "kyi14.3do", "jedi"),
                         settings.resolve_mots_skin("t800", "kyi14.3do", "jedi"))
        # Auto/ranked Jedi seats wear Jedi (class 1) skins.
        self.assertEqual(settings.mots_model(settings.resolve_mots_skin("red", "kyh4.3do", "auto")[0])[2], 1)

    def test_team_play_uses_class_zero_team_skins(self):
        self.assertEqual(settings.resolve_mots_skin("boba", "kyh4.3do", "bounty", teams=True, team=1),
                         ("kyh4r.3do", "ky.snd"))
        self.assertEqual(settings.resolve_mots_skin("stormtrooper", "kym13.3do", "soldier", teams=True, team=2)[0],
                         "kym13y.3do")
        self.assertEqual(settings.resolve_mots_skin("luke", None, "jedi", teams=True, team=1,
                                                    preferred="kyluke.3do")[0], "kyX0.3do")
        for team in (0, 1, 2):
            skin, _ = settings.resolve_mots_skin("lily", "ky.3do", "jedi", teams=True, team=team)
            self.assertEqual(settings.mots_model(skin)[2], 0)

    def test_web_seat_characters(self):
        profiles = run.load_profiles(mots=True)
        self.assertEqual(serve.seat_mots_character("mara", "jedi", profiles), ("Bot_MaraJade", "kyMJ.3do", "mj.snd", "light"))
        self.assertEqual(serve.seat_mots_character("boba", "bounty", profiles)[1:3], ("kyH4.3do", "kyBobaFett.snd"))
        self.assertEqual(serve.seat_mots_character("lily", "auto", profiles)[1:3], ("kydm.3do", "mj.snd"))
        # JK1 rooms keep the JK1 roster bodies untouched.
        self.assertEqual(serve.seat_character("mara")[1:3], ("kya10.3do", "kyfemale.snd"))
        self.assertEqual(serve.seat_character("lily")[1:3], ("ky.3do", "ky.snd"))

    def test_web_seat_personalities(self):
        profiles = run.load_profiles(mots=True)
        seats = tuple(serve.SEATS)  # lily, boba, jan, yun
        self.assertEqual(serve.seat_personalities(seats, "personalities", None, profiles),
                         {"boba": "bounty", "jan": "scout", "lily": "jedi", "yun": "soldier"})
        self.assertEqual(serve.seat_personalities(seats, "personalities", {"lily": "scout"}, profiles)["lily"], "scout")
        for mode in ("ff-guns", "nf-sabers", "ktfy"):
            self.assertEqual(set(serve.seat_personalities(seats, mode, None, profiles).values()), {"auto"})
        self.assertEqual(serve.seat_personalities(seats, "ktfy", {}, profiles)["boba"], "bounty")
        self.assertEqual(serve.personality_map(["mara=bh", "boba=auto"], ("mara", "boba")),
                         {"mara": "bounty", "boba": "auto"})
        self.assertEqual(serve.personality_map(["jedi", "soldier"], ("a", "b", "c")), {"a": "jedi", "b": "soldier"})
        for bad in (["x=jedi"], ["jedi", "a=scout"], ["jedi"] * 4, ["a=jedi", "a=scout"]):
            with self.assertRaises(ValueError):
                serve.personality_map(bad, ("a", "b", "c"))


class Discovery(unittest.TestCase):
    def test_case_insensitive_goo_discovery_and_vfs_paths(self):
        with tempfile.TemporaryDirectory() as d:
            root = mots_tree(Path(d) / "MotS")
            assets = serve.mots_assets(root)
            self.assertEqual([vfs for vfs, _ in assets], [
                "/mots/resource/Jkmres.goo", "/mots/resource/JKMsndLO.goo", "/mots/resource/jk_.cd",
                "/mots/episode/JKM_MP.goo", "/mots/episode/JKM_KFY.goo", "/mots/episode/JKM_SABER.goo"])
            self.assertEqual(assets[0][1].name, "JKMRES.GOO")
        with tempfile.TemporaryDirectory() as d:
            # Mixed-case names, full sound set, no saber episode, no CD marker.
            root = mots_tree(Path(d) / "m", saber=False, marker=False, sound="JKMsnd.goo", resource="Jkmres.goo")
            assets = dict(serve.mots_assets(root))
            self.assertIn("/mots/resource/JKMsnd.goo", assets)
            self.assertIsNone(assets["/mots/resource/jk_.cd"])
            self.assertNotIn("/mots/episode/JKM_SABER.goo", assets)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "resource").mkdir()
            with self.assertRaises(ValueError):
                serve.mots_assets(Path(d))

    @unittest.skipUnless((RETAIL / "resource/JKMRES.GOO").is_file(), "retail MotS baseline not mounted")
    def test_retail_baseline_discovery(self):
        assets = dict(serve.mots_assets(RETAIL))
        self.assertEqual(assets["/mots/resource/Jkmres.goo"].name, "JKMRES.GOO")
        self.assertEqual(assets["/mots/resource/JKMsndLO.goo"].name, "JKMSNDLO.GOO")
        self.assertEqual(assets["/mots/resource/jk_.cd"].name, "JK_.CD")
        for name in ("JKM_MP", "JKM_KFY", "JKM_SABER"):
            self.assertEqual(assets[f"/mots/episode/{name}.goo"].name, name + ".GOO")
        self.assertNotIn("/mots/episode/JKM.goo", assets)  # single-player is never mounted by default
        found = {row["episode"]: row for row in content.catalog(RETAIL)["episodes"]}
        self.assertEqual({k: v["type"] for k, v in found.items()}, {"JKM_KFY": 8, "JKM_MP": 2, "JKM_SABER": 16})
        self.assertIn("MSB1_Home.jkl".lower(), [m.lower() for m in found["JKM_SABER"]["maps"]])
        self.assertIsNone(J.episode_file(RETAIL, "JKM_KFY", "k1.jkl", game="mots"))


class Catalog(unittest.TestCase):
    def test_saber_type_16_is_cataloged_and_preflighted(self):
        with tempfile.TemporaryDirectory() as d:
            root = mots_tree(Path(d) / "MotS")
            found = content.catalog(root)
            self.assertFalse(found["errors"])
            self.assertEqual({row["episode"]: row["type"] for row in found["episodes"]},
                             {"JKM_KFY": 8, "JKM_MP": 2, "JKM_SABER": 16})
            checked = conf.validate({"game": "mots", "game_data": str(root), "episode": "JKM_SABER",
                                     "map": "MSB1_Home.jkl", "game_flags": 0x3000})
            self.assertEqual(content.preflight(checked)["episode"], "JKM_SABER.GOO")


class HostedMots(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, {"ADJOIN_NAV_MEMORY": str(self.root / "navigation")})
        env.start()
        self.addCleanup(env.stop)
        self.data = mots_tree(self.root / "MotS", marker=False)
        self.engine = self.root / "engine"
        self.engine.mkdir()
        (self.engine / "openjkdf2.js").write_text("")
        (self.engine / "openjkdf2.wasm").write_bytes(b"x")

    def host(self, *args, **kwargs):
        host = serve.Host(*args, **kwargs)
        self.addCleanup(host.close)
        return host

    async def start(self, host):
        server = TestServer(host.app(), host="127.0.0.1")
        client = TestClient(server)
        await client.start_server()
        host.set_port(server.port)
        self.addAsyncCleanup(client.close)
        return client

    async def boot(self, client, host, ident):
        result = await client.post(f"/engine/{ident}/boot", json={"instance": "a" * 32},
                                   headers={"Authorization": "Bearer " + host.tokens[ident]})
        self.assertEqual(result.status, 200)
        return await result.json()

    async def test_personalities_arena_boot(self):
        host = self.host(self.data, self.engine, self.root / "run", "Sith_Room", None, False,
                          "personalities", game="mots")
        self.assertEqual(host.nav_root, self.root / "navigation" / "mots")
        client = await self.start(host)
        classes = {}
        for ident in serve.SEATS:
            data = await self.boot(client, host, ident)
            env = data["env"]
            self.assertTrue(data["navigation"])
            self.assertEqual(data["game"], "mots")
            self.assertEqual(env["JK_BOT_WEB_GAME"], "mots")
            self.assertEqual(env["JK_BOT_WEB_MODE"], "personalities")
            classes[ident] = env["JK_BOT_PERSONALITY"]
            found = settings.mots_model(env["JK_BOT_WEB_MODEL"])
            self.assertEqual(found[2], settings.personality_index(classes[ident]))
            self.assertEqual(found[1], env["JK_BOT_WEB_SOUND"])
            self.assertTrue(all(a["path"].startswith("/mots/") for a in data["assets"]))
            self.assertIn("force_enabled=1", data["behavior"])
        self.assertEqual(sorted(classes.values()), sorted(settings.PERSONALITIES))
        paths = [path for path, _ in host.assets]
        self.assertIn("/mots/resource/jk_.cd", paths)
        marker = dict(host.assets)["/mots/resource/jk_.cd"]
        self.assertEqual(marker.read_bytes(), struct.pack("<I", 0x3B426929))
        status = await (await client.get("/status")).json()
        self.assertEqual(status["game"], "mots")
        run_json = json.loads((host.runtime / "run.json").read_text())
        self.assertEqual(run_json["game"], "mots")
        self.assertEqual(set(run_json["personalities"].values()), set(settings.PERSONALITIES))

    async def test_elite_exception_is_by_seat_not_personality_or_skin(self):
        for ident, cls, flag in (("scout_trooper", "jedi", "0"), ("cyborg_scout", "scout", "1"),
                                 ("jan", "scout", "1"), ("lily", "scout", "1")):
            with self.subTest(ident=ident):
                room = H.HostedRoom(LOCAL, ident, 8, "mdm02_freezer.jkl", "Practice", "JKM_MP", None, game="mots")
                host = self.host(self.data, self.engine, self.root / ident, "Practice", None, False,
                                 "personalities", hosted=room, personalities={ident: cls})
                env = (await self.boot(await self.start(host), host, ident))["env"]
                self.assertEqual(env["JK_BOT_PERSONALITY"], cls)
                self.assertEqual(env["JK_BOT_FORCE_STYLE"], "competitive")
                self.assertEqual(env["JK_BOT_ELITE"], flag)

    async def test_hosted_ktfy_and_ranked_sabers(self):
        hosted = H.HostedRoom(LOCAL, "mara", 8, "k1.jkl", "Fool_Room", "JKM_KFY", None, game="mots")
        host = self.host(self.data, self.engine, self.root / "k", "Fool_Room", None, False, "ktfy", hosted=hosted)
        self.assertEqual(host.game, "mots")
        client = await self.start(host)
        env = (await self.boot(client, host, "mara"))["env"]
        self.assertEqual(env["JK_BOT_PERSONALITY"], "auto")  # ranked KTFY keeps 0x1000
        self.assertEqual((env["JK_BOT_WEB_EPISODE"], env["JK_BOT_WEB_MAP"]), ("JKM_KFY", "k1.jkl"))
        self.assertEqual((env["JK_BOT_WEB_MODEL"], env["JK_BOT_WEB_SOUND"]), ("kyMJ.3do", "mj.snd"))
        self.assertEqual(hosted.public()["game"], "mots")
        pk = self.host(self.data, self.engine, self.root / "pk", "Fool_Two", None, False, "ktfy",
                        hosted=H.HostedRoom(LOCAL, "boba", 8, "k1.jkl", "Fool_Two", "JKM_KFY", None, game="mots"),
                        personalities={"boba": "bounty"})
        self.assertEqual(pk.personalities, {"boba": "bounty"})
        sabers = self.host(self.data, self.engine, self.root / "s", "Saber_Room", None, False, "nf-sabers",
                            game="mots")
        self.assertEqual(sabers.nav_root, self.root / "navigation" / "mots")
        self.assertIn("sabers_only=1", serve.mots_behavior("nf-sabers"))
        self.assertIn("force_enabled=0", serve.mots_behavior("nf-sabers"))

    async def test_custom_and_stock_room_episodes(self):
        goo(self.data / "episode/SithArena.goo", 2, ("arena.jkl",))
        room = SelectedRoom(LOCAL, 9, "SithArena", "arena.jkl", "red",
                            J.episode_file(self.data, "SithArena", "arena.jkl", game="mots"), "mots")
        host = self.host(self.data, self.engine, self.root / "c", "9", None, False, "ff-guns", external=room)
        self.assertEqual(dict(host.assets)["/mots/episode/SithArena.goo"].name, "SithArena.goo")
        self.assertEqual(room.public()["game"], "mots")
        with self.assertRaisesRegex(ValueError, "mots"):
            self.host(self.data, self.engine, self.root / "x", "Room", None, False, "personalities")
        with self.assertRaisesRegex(ValueError, "game"):
            self.host(self.data, self.engine, self.root / "y", "Room", None, False, "ff-guns", game="dw")
        self.assertIsNone(J.episode_file(self.data, "JKM_MP", "k1.jkl", game="mots"))
        with self.assertRaisesRegex(ValueError, "GOO must match"):
            J.episode_file(self.data, "SithArena", "arena.jkl", self.data / "episode/JKM_MP.GOO", game="mots")

    async def test_tactics_and_model_gob_mount_under_mots(self):
        tactics = self.root / "w.txt"
        tactics.write_text("RED_TACTICS_V3 1\n")
        host = self.host(self.data, self.engine, self.root / "t", "Room", None, False, "ff-guns",
                          game="mots", tactics_model=tactics)
        self.assertIn("/mots/persist/red_tactics_v3_elite.txt", dict(host.assets))
        client = await self.start(host)
        env = (await self.boot(client, host, "lily"))["env"]
        self.assertEqual(env["ADJOIN_TACTICS_MODEL"], "/mots/persist/red_tactics_v3_elite.txt")


class JoinRoomMots(unittest.IsolatedAsyncioTestCase):
    def test_mode_decoding(self):
        cases = [
            ("JKM_MP", 0x1000, 8, ("ff-guns", False)),        # Ranked Jedi, full Force
            ("JKM_MP", 0x1000, 0, ("nf-guns", False)),        # Ranked Jedi, rank 0
            ("JKM_MP", 0x1080, 8, ("ff-guns", False)),        # 0x80 = MULTIMODEFLAG_SINGLE_LEVEL (non-cycling), rank 8
            ("JKM_MP", 0x1080, 0, ("nf-guns", False)),        # single-level, rank 0 (No-Force)
            ("JKM_MP", 0x0080, 7, ("personalities", True)),   # single-level Personalities
            ("JKM_MP", 0x0000, 7, ("personalities", True)),   # Personalities
            ("JKM_SABER", 0x3000, 8, ("ff-sabers", False)),   # Saber-only
            ("JKM_SABER", 0x3080, 8, ("ff-sabers", False)),   # single-level Saber-only, rank 8
            ("JKM_SABER.goo", 0x3000, 0, ("nf-sabers", False)),
            ("JKM_KFY", 0x1000, 8, ("ktfy", False)),          # Ranked KTFY
            ("jkm_kfy", 0x0000, 7, ("ktfy", True)),           # Personalities KTFY
        ]
        for episode, flags, rank, expected in cases:
            with self.subTest(episode=episode, flags=flags, rank=rank):
                self.assertEqual(J.mots_mode(episode, flags, rank), expected)
        self.assertEqual(J.mots_mode("JKM_MP", 0x1000, 8, sabers_only=True), ("ff-sabers", False))

    def test_entry_offsets(self):
        room = SelectedRoom(LOCAL, 31, "JKM_SABER", "MSB1_Home.jkl", "mara", None, "mots")
        raw = entry(b"JKM_SABER", b"msb1_home.jkl", 0x3000, 8)
        self.assertEqual(J.listed_entry("list 31 1 " + raw.hex(), room),
                         {"episode": "JKM_SABER", "level": "msb1_home.jkl", "flags": 0x3000, "rank": 8})
        self.assertIsNone(J.listed_entry("list 30 1 " + raw.hex(), room))
        self.assertIsNone(J.listed_entry("list 31 1 " + entry(b"JKM_MP").hex(), room))
        self.assertEqual(J.listed_rank("list 31 1 " + raw.hex(), room), 8)

    async def test_relay_list_mots(self):
        queries, replies = [], []

        async def relay(request):
            socket = web.WebSocketResponse()
            await socket.prepare(request)
            queries.append(await socket.receive_str())
            await socket.send_str("list 40 1 " + replies[-1].hex())
            return socket

        app = web.Application()
        app.router.add_get("/relay", relay)
        async with TestServer(app, host="127.0.0.1") as server:
            url = f"ws://127.0.0.1:{server.port}/relay"
            room = SelectedRoom(url, 40, "JKM_MP", "mdm02_freezer.jkl", "mara", None, "mots")
            for flags, rank, mode, learn, pers in ((0x1000, 8, "ff-guns", True, False),
                                                   (0x1080, 8, "ff-guns", True, False),
                                                   (0x1080, 0, "nf-guns", True, False),
                                                   (0, 7, "personalities", True, True),
                                                   (0x1000, 4, "ff-guns", False, False)):
                replies.append(entry(flags=flags, rank=rank))
                detail = await J.mots_join_rules(room, False)
                self.assertEqual((detail["mode"], detail["learn"], detail["personalities"]), (mode, learn, pers))
                self.assertEqual(await J.join_rules(room, False), (mode, learn))
            kfy = SelectedRoom(url, 40, "JKM_KFY", "k1.jkl", "mara", None, "mots")
            for flags, rank, pers in ((0, 7, True), (0x1000, 8, False), (0x1000, 0, False)):
                replies.append(entry(b"JKM_KFY", b"k1.jkl", flags, rank))
                detail = await J.mots_join_rules(kfy, False)
                self.assertEqual((detail["mode"], detail["learn"], detail["personalities"]), ("ktfy", True, pers))
            self.assertEqual(set(queries), {"list mots"})

    def test_room_eligibility_by_game(self):
        game = dict(id=7, name="Sith", game="mots", net=2, locked=False, players=1, max=8, mod="",
                    episode="JKM_KFY", map="k1.jkl")
        self.assertTrue(J.unsupported(game))                  # JK1 callers keep their rule
        self.assertEqual(J.unsupported(game, want="auto"), "")
        self.assertEqual(J.unsupported(game, want="mots"), "")
        self.assertIn("Mysteries", J.unsupported({**game, "game": "jk1"}, want="mots"))
        self.assertEqual(J.unsupported({**game, "episode": "JKM_KFY.goo"}, want="auto"), "")
        with tempfile.TemporaryDirectory() as d:
            data = mots_tree(Path(d) / "MotS")
            args = Namespace(data=data, room_id=7, seat="mara", relay=LOCAL, episode_gob=None, game="auto")
            room = J.select_room([game], args)
            self.assertEqual((room.game, room.episode_file), ("mots", None))
            args.game = "jk1"
            with self.assertRaisesRegex(ValueError, "Jedi Knight"):
                J.select_room([game], args)

    def test_cli_options(self):
        parser_args = []

        async def fake_run(args):
            parser_args.append(args)

        with patch.object(J, "run", fake_run):
            J.main(["join", "--room-id", "5", "--data", "d", "--runtime", "r", "--seat", "mara",
                    "--episode-gob", "x.goo", "--personality", "bounty"])
            J.main(["join", "--room-id", "5", "--data", "d", "--runtime", "r", "--episode-archive", "y.goo",
                    "--game", "mots"])
        self.assertEqual((parser_args[0].game, parser_args[0].episode_gob, parser_args[0].personality),
                         ("auto", Path("x.goo"), "bounty"))
        self.assertEqual((parser_args[1].game, parser_args[1].episode_gob, parser_args[1].personality),
                         ("mots", Path("y.goo"), "auto"))


class HeadlessMots(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = mots_tree(self.root / "MotS")

    def parse(self, *argv, data=None):
        parser = H.build_parser()
        args = parser.parse_args(list(argv) + ["--data", str(data or self.data), "--runtime", str(self.root / "r")])
        H.validate(args, parser)
        return args

    def test_inference_and_defaults(self):
        jk = self.parse("host", "--relay", LOCAL, "--seats", "red")
        self.assertEqual((jk.game, jk.episode, jk.map, jk.personality_overrides), ("jk1", "JK1MP", "m10.jkl", None))
        pers = self.parse("host", "--relay", LOCAL, "--mode", "personalities", "--host-seat", "mara",
                          "--seats", "boba,jan,imp_commando")
        self.assertEqual((pers.game, pers.episode, pers.map), ("mots", "JKM_MP", "mdm02_freezer.jkl"))
        self.assertEqual(pers.personality_overrides,
                         {"mara": "jedi", "boba": "bounty", "jan": "scout", "imp_commando": "soldier"})
        rotation = self.parse("host", "--relay", LOCAL, "--mode", "personalities", "--seats", "red,biddy,t800")
        self.assertEqual(sorted(rotation.personality_overrides.values()), sorted(settings.PERSONALITIES))
        kfy = self.parse("host", "--relay", LOCAL, "--mode", "ktfy", "--seats", "red")
        self.assertEqual((kfy.game, kfy.episode, kfy.map, kfy.personality_overrides), ("mots", "JKM_KFY", "k1.jkl", None))
        sabers = self.parse("host", "--relay", LOCAL, "--game", "mots", "--mode", "nf-sabers", "--seats", "red")
        self.assertEqual((sabers.episode, sabers.map), ("JKM_SABER", "MSB1_Home.jkl"))
        no_saber = mots_tree(self.root / "NoSaber", saber=False)
        fallback = self.parse("host", "--relay", LOCAL, "--game", "mots", "--mode", "ff-sabers", "--seats", "red",
                              data=no_saber)
        self.assertEqual((fallback.episode, fallback.map), ("JKM_MP", "mdm02_freezer.jkl"))
        by_episode = self.parse("host", "--relay", LOCAL, "--episode", "JKM_SABER", "--seats", "red")
        self.assertEqual((by_episode.game, by_episode.map), ("mots", "MSB1_Home.jkl"))
        guns = self.parse("host", "--relay", LOCAL, "--game", "mots", "--seats", "red")
        self.assertEqual((guns.episode, guns.map, guns.mode), ("JKM_MP", "mdm02_freezer.jkl", "ff-guns"))

    def test_personalities_flag(self):
        pairs = self.parse("host", "--relay", LOCAL, "--mode", "ktfy", "--seats", "red,biddy",
                           "--personalities", "red=soldier,biddy=bh")
        self.assertEqual(pairs.personality_overrides, {"lily": "jedi", "red": "soldier", "biddy": "bounty"})
        ordered = self.parse("host", "--relay", LOCAL, "--mode", "personalities", "--seats", "red,biddy,t800",
                             "--personalities", "scout,scout")
        self.assertEqual(ordered.personality_overrides,
                         {"lily": "scout", "red": "scout", "biddy": "jedi", "t800": "bounty"})
        joined = self.parse("join", "--relay", LOCAL, "--room-id", "4", "--seats", "mara,boba",
                            "--personalities", "mara=jedi")
        self.assertEqual((joined.game, joined.personalities), ("auto", ["mara=jedi"]))
        self.assertEqual(H.run_personalities(["mara=jedi"], ["mara", "boba"], "personalities"),
                         {"mara": "jedi", "boba": "bounty"})
        self.assertIsNone(H.run_personalities(None, ["mara", "boba"], "ff-guns"))
        self.assertEqual(H.run_personalities(None, ["red", "lily"], "ktfy", active=True),
                         {"red": "jedi", "lily": "bounty"})
        for argv in (("host", "--relay", LOCAL, "--game", "jk1", "--mode", "personalities", "--seats", "red"),
                     ("host", "--relay", LOCAL, "--game", "mots", "--seats", "red", "--personalities", "jedi"),
                     ("host", "--relay", LOCAL, "--seats", "red", "--personalities", "jedi", "--game", "jk1"),
                     ("host", "--relay", LOCAL, "--mode", "personalities", "--seats", "red",
                      "--personalities", "nobody=jedi"),
                     ("host", "--relay", LOCAL, "--mode", "personalities", "--seats", "red",
                      "--personalities", "wizard"),
                     ("join", "--relay", LOCAL, "--room-id", "4", "--seats", "red", "--game", "jk1",
                      "--personalities", "jedi")):
            with self.subTest(argv=argv), self.assertRaises(SystemExit):
                with patch("sys.stderr"):
                    self.parse(*argv)

    def test_archive_alias_and_stock_allowlist(self):
        args = self.parse("host", "--relay", LOCAL, "--seats", "red", "--episode-archive",
                          str(self.data / "episode/JKM_KFY.GOO"), "--mode", "ktfy")
        self.assertEqual((args.game, args.episode, args.map), ("mots", "JKM_KFY", "k1.jkl"))
        legacy = self.parse("host", "--relay", LOCAL, "--seats", "red", "--episode-gob",
                            str(self.data / "episode/JKM_MP.GOO"))
        self.assertEqual((legacy.game, legacy.episode), ("mots", "JKM_MP"))
        for stem in ("jkm_mp", "jkm_kfy", "jkm_saber", "jkm", "jk1mp", "jk1ctf", "jk1"):
            self.assertIn(stem, settings.STOCK_EPISODES)
        self.assertEqual(H.HostedRoom(LOCAL, "lily", 4, "m10.jkl", "R").public().get("game"), None)


class NativeLauncherMots(unittest.TestCase):
    def config(self, **values):
        base = {"game": "mots", "password": "", "mod_dir": "", "game_flags": 0, "episode": "JKM_MP",
                "map": "mdm02_freezer.jkl", "rank": 7, "teams": False, "max_players": 8}
        base.update(values)
        return base

    def test_scope_accepts_mots_flags_only_for_mots(self):
        settings.check_scope(self.config(game_flags=0x3000), 2, allow_mots=True)
        settings.check_scope(self.config(game_flags=0x1000, rank=8), 2, allow_mots=True)
        with self.assertRaises(ValueError):  # managed-server path stays JK-only
            settings.check_scope(self.config(), 2)
        with self.assertRaises(ValueError):
            settings.check_scope(self.config(game="jk", game_flags=0x1000, episode="JK1MP", map="m2.jkl"), 2,
                                 allow_mots=True)
        with self.assertRaises(ValueError):
            settings.check_scope(self.config(game_flags=0x4000), 2, allow_mots=True)

    def test_environment_and_personalities(self):
        directory, runtime = Path("/tmp/bot-a"), Path("/tmp/run")
        with patch.dict(os.environ, {"OPENJKMOTS_ROOT": "/elsewhere"}):
            jk = run.bot_environment(Path("/opt/jk-bot"), directory, runtime, 0, ":1", True)
            self.assertNotIn("OPENJKMOTS_ROOT", jk)
            self.assertNotIn("JK_BOT_PERSONALITY", jk)
            mots = run.bot_environment(Path("/opt/jk-bot"), directory, runtime, 0, ":1", True,
                                       game="mots", personality="scout")
        self.assertEqual((mots["OPENJKDF2_ROOT"], mots["OPENJKMOTS_ROOT"]), (str(directory), str(directory)))
        self.assertEqual(mots["JK_BOT_PERSONALITY"], "scout")
        profiles = list(run.load_profiles(mots=True).values())
        picked = [p for p in profiles if p["id"] in ("mara", "boba_fett", "jan_ors", "lily")]
        self.assertEqual(run.bot_personalities(self.config(), picked),
                         {"boba_fett": "bounty", "jan_ors": "scout", "lily": "soldier", "mara": "jedi"})
        self.assertEqual(set(run.bot_personalities(self.config(game_flags=0x1000), picked).values()), {"auto"})
        self.assertEqual(set(run.bot_personalities(self.config(game="jk"), picked).values()), {"auto"})
        self.assertEqual(run.bot_character(self.config(game="jk"), picked[0], "auto"),
                         (picked[0]["model"], picked[0]["sound"]))
        team = run.bot_character(self.config(teams=True, game_flags=0x101), run.load_profiles()["boba_fett"], "bounty", 2)
        self.assertEqual(team, ("kyh4y.3do", "ky.snd"))
        self.assertEqual(run.mots_session(self.config(episode="JKM_KFY", game_flags=0x3000)),
                         {"personalities": False, "sabers_only": True, "ktfy": True})

    def test_custom_goo_episode_admission(self):
        with tempfile.TemporaryDirectory() as d:
            data = mots_tree(Path(d) / "MotS")
            self.assertEqual(run.custom_episode(self.config(episode="JKM_SABER", map="MSB1_Home.jkl"), data,
                                                "127.0.0.1:3500"), {})
            goo(data / "episode/Duel.goo", 16, ("duel.jkl",))
            admitted = run.custom_episode(self.config(episode="Duel", map="duel.jkl"), data, "127.0.0.1:3500")
            self.assertEqual(admitted["ADJOIN_CUSTOM_MODE"], "ffa")
            with self.assertRaisesRegex(ValueError, "Duel.gob"):
                run.custom_episode(self.config(game="jk", episode="Duel", map="duel.jkl"), data, "127.0.0.1:3500")

    def test_launch_passes_mots_compat_and_root(self):
        with tempfile.TemporaryDirectory(prefix="jk-mots-") as d:
            root = Path(d)
            data = mots_tree(root / "MotS")
            (data / "player").mkdir()
            engine = root / "engine"
            engine.write_text("#!/bin/sh\nexit 0\n")
            engine.chmod(0o700)
            config = conf.validate({"game": "mots", "game_data": str(data), "episode": "JKM_MP",
                                    "map": "mdm02_freezer.jkl", "max_players": 8})
            everyone = run.load_profiles(mots=True)
            profiles = [everyone["mara"], everyone["boba_fett"]]
            seen = []

            def popen(command, **kwargs):
                seen.append((command, kwargs["env"]))
                raise OSError("fixture stop")

            with patch.dict(os.environ, {"DISPLAY": ":99", "ADJOIN_NAV_MEMORY": "off"}), \
                    patch.object(run.subprocess, "Popen", side_effect=popen), \
                    patch("sys.stdout"), patch("sys.stderr"):
                code, directory = run.launch(config, profiles, engine=engine, connect="127.0.0.1:3500",
                                             runtime=root / "runs", seconds=0.1, taunts=False)
            self.assertEqual(code, 1)
            command, env = seen[0]  # the fixture stops the run at the first (mara) client
            self.assertEqual(command[:3], [str(engine.resolve()), "-motsCompat", "-headless"])
            self.assertEqual(command[command.index("-botSkin") + 1], "kyMJ.3do")
            self.assertEqual(command[command.index("-botSound") + 1], "mj.snd")
            self.assertEqual(env["OPENJKMOTS_ROOT"], env["OPENJKDF2_ROOT"])
            self.assertEqual(env["JK_BOT_PERSONALITY"], "jedi")
            session = json.loads((directory / "session.json").read_text())
            self.assertEqual(session["game"], "mots")
            self.assertEqual({b["id"]: b["personality"] for b in session["bots"]}.get("mara"), "jedi")


class NavigationMemoryMots(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.nav_dir = self.root / "navigation"
        env = patch.dict(os.environ, {"ADJOIN_NAV_MEMORY": str(self.nav_dir)})
        env.start()
        self.addCleanup(env.stop)
        self.data = mots_tree(self.root / "MotS")
        self.engine = self.root / "engine"
        self.engine.mkdir()
        (self.engine / "openjkdf2.js").write_text("")
        (self.engine / "openjkdf2.wasm").write_bytes(b"mots-wasm-v156")

    def host(self, *args, **kwargs):
        host = serve.Host(*args, **kwargs)
        self.addCleanup(host.close)
        return host

    async def start(self, host):
        server = TestServer(host.app(), host="127.0.0.1")
        client = TestClient(server)
        await client.start_server()
        host.set_port(server.port)
        self.addAsyncCleanup(client.close)
        return client

    @staticmethod
    def edge_line(player_name, event="arrive", edge=1, dist=650, dz=350):
        return (f"BOT_EDGE_ATTEMPT name={player_name} t=4.250 event={event} from_key=a1 to_key=b2 "
                f"edge={edge} dist_mm={dist} dz_mm={dz} from_water=0 to_water=0 dest_item=1 "
                f"base_cost_milli=1400 degree_from=2 degree_to=3")

    async def test_web_save_and_reload_across_ff_guns_personalities_and_ktfy(self):
        from bots.navigation_memory import NavigationMemory

        build = None
        scenarios = [
            ("ff-guns", None, "lily", "Bot_Lilitari", "ff-guns"),
            ("personalities", {"lily": "jedi"}, "lily", "Bot_Lilitari", "personalities-jedi"),
            ("personalities", {"lily": "soldier"}, "lily", "Bot_Lilitari", "personalities-soldier"),
            ("ktfy", None, "lily", "Bot_Lilitari", "ktfy"),
            ("ktfy", {"lily": "bounty"}, "lily", "Bot_Lilitari", "ktfy-bounty"),
        ]
        digests = {}
        for idx, (mode, pers, seat, player, expected_bank) in enumerate(scenarios):
            with self.subTest(mode=mode, bank=expected_bank):
                h1 = self.host(self.data, self.engine, self.root / f"m1-{idx}", "Room_A", None, False,
                               mode, game="mots", personalities=pers)
                build = h1.nav_build
                self.assertEqual(h1.navigation_rules(seat), expected_bank)
                c1 = await self.start(h1)
                auth1 = {"Authorization": "Bearer " + h1.tokens[seat]}
                instance1 = f"{idx:032x}"
                boot1 = await (await c1.post(f"/engine/{seat}/boot", json={"instance": instance1}, headers=auth1)).json()
                self.assertTrue(boot1["navigation"])
                self.assertIsNone(boot1["prior"])
                lines = [self.edge_line(player, "arrive" if n % 2 == 0 else "stall", edge=1 + idx)
                         for n in range(idx + 2)]
                saved = await (await c1.post(f"/engine/{seat}/navigation",
                                             json={"instance": instance1, "first": 1, "lines": lines},
                                             headers=auth1)).json()
                self.assertEqual(saved, {"next": len(lines) + 1, "discarded": 0})

                # Second match reloads the exact learned prior for that mode/class bank.
                h2 = self.host(self.data, self.engine, self.root / f"m2-{idx}", "Room_B", None, False,
                               mode, game="mots", personalities=pers)
                c2 = await self.start(h2)
                auth2 = {"Authorization": "Bearer " + h2.tokens[seat]}
                boot2 = await (await c2.post(f"/engine/{seat}/boot", json={"instance": "f" * 32}, headers=auth2)).json()
                self.assertTrue(boot2["navigation"])
                self.assertIsNotNone(boot2["prior"])
                weights_text, digest, steps = boot2["prior"]
                self.assertTrue(weights_text.startswith("ADJOIN_EDGE_V1"))
                self.assertEqual(steps, len(lines))
                digests[expected_bank] = digest

        # All 5 MotS banks remain distinct, and JK1's root has zero pollution.
        self.assertEqual(len(set(digests.values())), 5)
        for rules in ("ff-guns", "nf-guns", "ff-sabers", "nf-sabers"):
            self.assertIsNone(NavigationMemory(self.nav_dir, "lily", build, rules).snapshot())

    def test_native_rules_and_persistent_reload_across_mots_modes(self):
        from bots.navigation_memory import LiveNavigationMemory, NavigationMemory, navigation_rules

        self.assertEqual(navigation_rules(8, False, True, game="mots", episode="JKM_MP", game_flags=0x1000), "ff-guns")
        self.assertEqual(navigation_rules(8, False, True, game="mots", episode="JKM_SABER", game_flags=0x3000), "ff-sabers")
        self.assertEqual(navigation_rules(0, False, True, game="mots", episode="JKM_MP", game_flags=0x1000), "nf-guns")
        self.assertEqual(navigation_rules(7, False, True, game="mots", episode="JKM_MP", game_flags=0,
                                          personality="scout"), "personalities-scout")
        self.assertEqual(navigation_rules(8, False, True, game="mots", episode="JKM_KFY", game_flags=0x1000), "ktfy")
        self.assertEqual(navigation_rules(0, False, False, game="mots", episode="JKM_KFY", game_flags=0x1000), "ktfy-nf")
        self.assertEqual(navigation_rules(7, False, True, game="mots", episode="JKM_KFY", game_flags=0,
                                          personality="bounty"), "ktfy-bounty")
        self.assertIsNone(navigation_rules(4, False, True, game="mots", episode="JKM_MP", game_flags=0x1000))
        # JK1 intermediate rank rule stays unchanged.
        self.assertIsNone(navigation_rules(7, False, True))

        live = LiveNavigationMemory(self.nav_dir / "mots", "mara", "d" * 64, 7,
                                    game="mots", episode="JKM_MP", game_flags=0, personality="jedi")
        self.assertEqual(live.rules, "personalities-jedi")
        self.assertEqual(live.rules_for(True, False), "nf-sabers")

        # Native launcher persists BOT_EDGE_ATTEMPT in match 1 and reloads geometry.weights in match 2.
        (self.data / "player").mkdir(exist_ok=True)
        edge_mara = self.edge_line("Bot_MaraJade", "arrive")
        edge_boba = self.edge_line("Bot_BobaFett", "stall")
        script = self.root / "fake-bot"
        script.write_text(
            "#!" + os.sys.executable + "\n"
            "import json, os, sys, time\n"
            "from pathlib import Path\n"
            "name = sys.argv[sys.argv.index('-botName') + 1]\n"
            "Path('env.json').write_text(json.dumps({k: v for k, v in os.environ.items() "
            "if k.startswith(('ADJOIN_', 'JK_BOT_', 'OPENJK'))}))\n"
            "print('BOT_JOINED slot=1 net=' + str(os.getpid()), flush=True)\n"
            f"print({edge_mara!r} if name == 'Bot_MaraJade' else {edge_boba!r}, flush=True)\n"
            # Stay alive until the launcher stops this fixture, even on a slow CI worker.
            "time.sleep(8)\n",
            encoding="utf-8",
        )
        script.chmod(0o700)
        everyone = run.load_profiles(mots=True)
        profiles = [everyone["mara"], everyone["boba_fett"]]
        cfg = conf.validate({"game": "mots", "game_data": str(self.data), "episode": "JKM_MP",
                             "map": "mdm02_freezer.jkl", "max_players": 8})
        with patch.dict(os.environ, {"DISPLAY": ":99"}), patch("sys.stdout"), patch("sys.stderr"):
            code1, run1 = run.launch(cfg, profiles, engine=script, connect="127.0.0.1:3500",
                                     runtime=self.root / "native1", seconds=0.75, taunts=False)
            code2, run2 = run.launch(cfg, profiles, engine=script, connect="127.0.0.1:3500",
                                     runtime=self.root / "native2", seconds=0.75, taunts=False)
        s1 = json.loads((run1 / "session.json").read_text())
        s2 = json.loads((run2 / "session.json").read_text())
        self.assertEqual((code1, code2), (0, 0), (s1.get("errors"), s2.get("errors")))
        self.assertEqual({b["id"]: b["navigation_rules"] for b in s1["bots"]},
                         {"mara": "personalities-jedi", "boba_fett": "personalities-bounty"})
        for bot in s2["bots"]:
            self.assertEqual(bot["navigation_prior_steps"], 1)
            self.assertTrue((run2 / bot["id"] / "geometry.weights").is_file())
        # JK1 bank for boba_fett remains empty.
        build = next((self.nav_dir / "mots").iterdir()).name
        self.assertIsNone(NavigationMemory(self.nav_dir, "boba_fett", build, "ff-guns").snapshot())


class MapAuditAndSpawnAtlasMots(unittest.TestCase):
    MOTS_JKL = (
        "SECTION: SECTORS\nWorld sectors 3\nend\n"
        "SECTION: COGS\n0: kfy_main.cog 2 3\nend\n"
        "SECTION: TEMPLATES\nWorld templates 6\n"
        "_actor none type=actor\n"
        "walkplayer _actor type=player\n"
        "_powerup none type=item\n"
        "carbgun _powerup model3d=cbnp.3do\n"
        "ctf_redflag _powerup model3d=ys.3do\n"
        "ysalamiribranch none model3d=ysbranch.3do\n"
        "end\n"
        "SECTION: THINGS\nWorld things 8\n"
        "0: walkplayer walkplayer 0 0 0.1 0 0 0 0 -1\n"
        "1: carbgun carbgun 1 0 0.1 0 0 0 1 0 respawnfactor=.9\n"
        "2: ctf_redflag ysalamiri 2 0 0.1 0 0 0 2 -1\n"
        "3: ysalamiribranch branch 2 0 0 0 0 0 2 -1\n"
        "end\n"
        "SECTION: ARCHLIGHTING\nend\n"
    ).encode("latin-1")

    def test_goo_archive_audit_and_spawn_atlas(self):
        from bots import map_audit, spawn_atlas

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            wbw_goo = root / "wbw_jk1mp_mots.goo"
            payload = bytearray()
            entries = []
            for name, body in (("episode.jk", b'"WBW"\nTYPE 2\n'), ("jkl\\m10.jkl", self.MOTS_JKL)):
                entries.append(struct.pack("<II128s", 12 + len(payload), len(body), name.encode()))
                payload.extend(body)
            wbw_goo.write_bytes(b"GOB " + struct.pack("<II", 20, 12 + len(payload)) + payload
                                + struct.pack("<I", len(entries)) + b"".join(entries))

            atlas = spawn_atlas.build_archive_atlas(wbw_goo)
            self.assertEqual(atlas["status"], "pass", atlas["errors"])
            self.assertEqual(atlas["maps"][0]["player_starts"], 1)
            self.assertEqual(atlas["maps"][0]["starts"][0]["properties"]["archlight"], "-1")
            out_json = root / "atlas.json"
            self.assertEqual(spawn_atlas.main(["--archive", str(wbw_goo), "--output", str(out_json)]), 0)

            text, _ = map_audit._default_catalog_source("mots")
            cat = map_audit.pickup_catalog(text)
            audited = map_audit.audit_archive(wbw_goo, cat, ktfy=True)
            self.assertEqual(audited["status"], "pass", audited)
            self.assertEqual(audited["maps"][0]["item_categories"], {"flag": 1, "weapon": 1})
            self.assertTrue(audited["maps"][0]["ktfy_bindings"]["validated"])

    @unittest.skipUnless((RETAIL / "episode/JKM_MP.GOO").is_file(), "retail MotS baseline not mounted")
    def test_retail_mots_spawn_atlas_and_map_audit(self):
        from bots import map_audit, spawn_atlas

        atlas = spawn_atlas.build_atlas(RETAIL, game="mots")
        self.assertEqual(atlas["status"], "pass", atlas["errors"])
        self.assertEqual({e["episode"]: len(e["maps"]) for e in atlas["episodes"]},
                         {"jkm_mp": 16, "jkm_kfy": 5, "jkm_saber": 4})
        self.assertTrue(all(m["player_starts"] > 0 for e in atlas["episodes"] for m in e["maps"]))

        report = map_audit.audit(RETAIL, game="mots")
        self.assertEqual({e["episode"]: len(e["maps"]) for e in report["episodes"]},
                         {"jkm_mp": 16, "jkm_kfy": 5, "jkm_saber": 4})
        for ep in report["episodes"]:
            self.assertEqual(ep["missing_maps"], [])
            for m in ep["maps"]:
                self.assertEqual(m["errors"], [], m["map"])
        kfy = next(e for e in report["episodes"] if e["episode"] == "jkm_kfy")
        self.assertTrue(all(m["ktfy_bindings"]["validated"] for m in kfy["maps"]))


class CompanionSkinPackAndPersonasMots(unittest.IsolatedAsyncioTestCase):
    @staticmethod
    def companion_archive(path: Path, names: tuple[str, ...]) -> Path:
        body = b"".join(b"x" for _ in names)
        index_at = 12 + len(body)
        index = struct.pack("<I", len(names)) + b"".join(
            struct.pack("<II", 12 + i, 1) + n.encode("ascii").ljust(128, b"\0")
            for i, n in enumerate(names)
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(struct.pack("<4sII", b"GOB ", 0x14, index_at) + body + index)
        return path

    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, {"ADJOIN_NAV_MEMORY": "off"})
        env.start()
        self.addCleanup(env.stop)
        self.data = mots_tree(self.root / "MotS")
        self.engine = self.root / "engine"
        self.engine.mkdir()
        (self.engine / "openjkdf2.js").write_text("")
        (self.engine / "openjkdf2.wasm").write_bytes(b"v157")

    def test_custom_companion_skins_and_mots_voice_fallbacks(self):
        profiles = run.load_profiles(mots=True)
        pack_files = frozenset({"dlil.3do", "dlil.snd", "t800hy4.3do", "t8voice.snd",
                                "redmando.3do", "redmandoh.3do"})
        self.assertEqual(serve.seat_mots_character("lily", "auto", profiles, gob_files=pack_files),
                         ("Bot_Lilitari", "dlil.3do", "dlil.snd", "dark"))
        self.assertEqual(serve.seat_mots_character("t800", "auto", profiles, gob_files=pack_files),
                         ("Bot_T800Hybrid", "t800hy4.3do", "t8voice.snd", "dark"))
        # Missing custom voice falls back to MotS ky.snd; female stock fallback maps to mj.snd.
        self.assertEqual(serve.seat_mots_character("lily", "auto", profiles, gob_files=frozenset({"dlil.3do"}))[1:3],
                         ("dlil.3do", "ky.snd"))
        self.assertEqual(serve.seat_mots_character("t800", "auto", profiles, gob_files=frozenset({"t800hy4.3do"}))[1:3],
                         ("t800hy4.3do", "ky.snd"))
        self.assertEqual(serve.seat_mots_character("red", "auto", profiles, gob_files=pack_files)[1:3],
                         ("redmando.3do", "mj.snd"))
        self.assertEqual(serve.seat_mots_character("crownbraid", "auto", profiles, gob_files=pack_files)[1:3],
                         ("redmandoh.3do", "mj.snd"))
        # Stock MotS seats keep their stock models.dat bodies even when a companion GOO is mounted.
        self.assertEqual(serve.seat_mots_character("emperors_hand", "auto", profiles, gob_files=pack_files),
                         ("Bot_EmperorsHnd", "kyMJ.3do", "mj.snd", "light"))
        self.assertEqual(serve.seat_mots_character("lord_vader", "auto", profiles, gob_files=pack_files),
                         ("Bot_LordVader", "kydarth.3do", "kydarth.snd", "dark"))
        # Team games still enforce class-0 team skins.
        _, team_skin, _, _ = serve.seat_mots_character("lily", "auto", profiles, teams=True, team=1,
                                                       gob_files=pack_files)
        self.assertEqual(settings.mots_model(team_skin)[2], 0)

    def test_bespoke_personas_taunts_and_saber_colors(self):
        profiles = run.load_profiles(mots=True)
        jk_profiles = run.load_profiles()
        for ident in ("lily", "t800", "emperors_hand", "lord_vader"):
            tsv = serve.persona_tsv(ident, profiles)
            by_event = {}
            for row in tsv.splitlines():
                ev, text = row.split("\t", 1)
                by_event.setdefault(ev, []).append(text)
            self.assertEqual(set(by_event), {"spawn", "kill", "death", "ambient"})
            for ev, lines in by_event.items():
                self.assertGreaterEqual(len(lines), 4, (ident, ev))
        # Visitor fallback (without mots_profiles) also emits multi-line T-800 taunts.
        self.assertGreaterEqual(len(serve.persona_tsv("t800", jk_profiles).splitlines()), 16)
        hand_tsv = serve.persona_tsv("emperors_hand", profiles)
        for keyword in ("Emperor's Hand", "Altyr V", "Ka'Pa", "Jade's Fire", "Dromund Kaas"):
            self.assertIn(keyword, hand_tsv)
        vader_tsv = serve.persona_tsv("lord_vader", profiles)
        for keyword in ("carbon-freezing", "Bespin", "Throne Room", "Dark Side"):
            self.assertIn(keyword, vader_tsv)

        # Canon sabers + red_sabers + explicit saber_colors overrides.
        red = ("lily", "t800")
        self.assertEqual(serve.seat_saber_color("lily", red), "red")
        self.assertEqual(serve.seat_saber_color("t800", red), "red")
        self.assertEqual(serve.seat_saber_color("emperors_hand", red), "purple")
        self.assertEqual(serve.seat_saber_color("lord_vader", red), "dred")
        self.assertEqual(serve.seat_saber_color("yun", red), "yellow")
        overrides = serve.parse_saber_colors("lily=orange,lord_vader=purple")
        self.assertEqual(serve.seat_saber_color("lily", red, overrides), "orange")
        self.assertEqual(serve.seat_saber_color("lord_vader", red, overrides), "purple")
        for bad in ("", "lily", "nobody=red", "lily=white", "lily=red,lily=blue"):
            with self.subTest(bad=bad), self.assertRaises(Exception):
                serve.parse_saber_colors(bad)

        parser = H.build_parser()
        args = parser.parse_args([
            "host", "--relay", LOCAL, "--game", "mots", "--host-seat", "lily",
            "--seats", "t800,emperors_hand,lord_vader", "--red-sabers", "lily,t800",
            "--saber-colors", "emperors_hand=purple,lord_vader=dred",
            "--data", str(self.data), "--runtime", str(self.root / "r"),
        ])
        H.validate(args, parser)
        self.assertEqual(args.saber_colors, {"emperors_hand": "purple", "lord_vader": "dred"})
        bad_args = parser.parse_args([
            "host", "--relay", LOCAL, "--game", "mots", "--host-seat", "lily",
            "--seats", "t800", "--saber-colors", "lord_vader=dred",
            "--data", str(self.data), "--runtime", str(self.root / "r"),
        ])
        with self.assertRaises(SystemExit), patch("sys.stderr"):
            H.validate(bad_args, parser)

    async def test_goo_skin_pack_mounts_as_lilitari_goo_and_boots_four_seat_roster(self):
        skin_goo = self.companion_archive(
            self.root / "BGJ-MotS-R5-16-opt.goo",
            ("3do\\dlil.3do", "misc\\snd\\dlil.snd", "3do\\t800hy4.3do", "misc\\snd\\t8voice.snd"),
        )
        expected = {
            "lily": ("Bot_Lilitari", "dlil.3do", "dlil.snd", "red"),
            "t800": ("Bot_T800Hybrid", "t800hy4.3do", "t8voice.snd", "red"),
            "emperors_hand": ("Bot_EmperorsHnd", "kyMJ.3do", "mj.snd", "purple"),
            "lord_vader": ("Bot_LordVader", "kydarth.3do", "kydarth.snd", "dred"),
        }
        for seat, (player_name, skin, snd, color) in expected.items():
            hosted = H.HostedRoom(LOCAL, seat, 10, "mdm02_freezer.jkl", "MotS_FFA22", "JKM_MP", None,
                                  score_limit=100, cycle_maps=True, game="mots")
            host = serve.Host(self.data, self.engine, self.root / f"seat-{seat}", "MotS_FFA22", skin_goo, False,
                              "ff-guns", hosted=hosted, red_sabers=("lily", "t800"), game="mots")
            self.addCleanup(host.close)
            self.assertIn("/mots/jkmods/companion/lilitari.goo", dict(host.assets))
            self.assertNotIn("/mots/jkmods/companion/lilitari.gob", dict(host.assets))
            server = TestServer(host.app(), host="127.0.0.1")
            client = TestClient(server)
            await client.start_server()
            host.set_port(server.port)
            self.addAsyncCleanup(client.close)
            res = await client.post(f"/engine/{seat}/boot", json={"instance": "a" * 32},
                                    headers={"Authorization": "Bearer " + host.tokens[seat]})
            self.assertEqual(res.status, 200)
            boot = await res.json()
            self.assertTrue(boot["mod"])
            env = boot["env"]
            self.assertEqual((env["JK_BOT_WEB_NAME"], env["JK_BOT_WEB_MODEL"], env["JK_BOT_WEB_SOUND"],
                              env["JK_BOT_WEB_SABER_COLOR"], env["JK_BOT_WEB_MOD"]),
                             (player_name, skin, snd, color, "1"))

    def test_spectator_roster_prepare_packs_mots_lilitari_goo(self):
        import shutil
        import subprocess
        from web_bots import spectator_roster as roster

        if not shutil.which("node"):
            self.skipTest("Node is required for the bundled JKWeb modules")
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
  const retailBytes = Buffer.from('stock jkmres models.dat bytes from retail goo');
  const customSkin = Buffer.from('dlil.3do and t800hy4.3do custom companion bytes');
  const goo = pack([['misc/models.dat', retailBytes], ['3do/dlil.3do', customSkin]]);
  const outer = pack([['lilitari.goo', goo.bytes]]);
  const fp = await maps.lib.sha256(outer.bytes);
  const retail = [{entries: [{offset: 0, size: retailBytes.length, name: 'misc/models.dat'}],
    read: (offset, count) => retailBytes.subarray(offset, offset + count)}];
  mods.current = () => ({name: 'BGJ-MotS-R5-16-opt', fp, path: 'jkmods/companion'});
  mods.lib.pack = dir => { assert.equal(dir, '/mots/jkmods/companion'); return outer; };
  maps.core.gameRoot = () => '/mots';
  maps.core.retailSources = (root, ext) => { assert.equal(root, '/mots'); assert.equal(ext, 'goo'); return retail; };
  const prepare = vm.runInNewContext('(' + fs.readFileSync(0, 'utf8') + ')', {window: {Module}});
  const {stream, info} = await prepare(fp);
  const payload = Buffer.from(stream.bytes());
  assert.equal(info.ext, 'goo');
  assert.equal(payload.includes(retailBytes), false);
  assert.equal(payload.includes(customSkin), true);
  assert.deepEqual(Buffer.from((await maps.lib.rebuild(info, payload, retail, false)).bytes), Buffer.from(outer.bytes));
}
main().catch(e => { console.error(e); process.exitCode = 1; });
"""
        subprocess.run(["node", "-e", script, str(repo_root / "bin/bots-jkweb/openjkdf2.js")],
                       input=roster.PREPARE, text=True, check=True, timeout=20)


if __name__ == "__main__":
    unittest.main()
