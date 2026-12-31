"""Offline selection of native JKZone rules. Synthetic archives, no game data."""
from __future__ import annotations

import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from bots import jkzone as J
from web_bots.mods import pack_sources_bytes, resolve_mod_dir


RELAY = "ws://127.0.0.1:19876/relay"
RULES = {
    "ninja-kage": {"Ninja Kage.gob": "misc/snd/kunai.snd"},
    "manowar2": {"ManoV2.gob": "cog/jp_up.cog", "ManoSk2.gob": "misc/snd/mp2fett.snd"},
    "manowar3": {"Mano3sk.goo": "misc/per/bounty.per", "Mano3sd.goo": "sound/rocketdart.wav"},
}


def archive(path, *members):
    path.write_bytes(pack_sources_bytes([(n, b"fixture") for n in members])[0])


class GameplayMods(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for key, files in RULES.items():
            folder = self.root / key
            folder.mkdir()
            for filename, marker in files.items():
                archive(folder / filename, marker, "3do/test.3do")

    def parse(self, key, *options, join=False, directory=True):
        parser = J.build_parser()
        args = ["join", "--room-id", "23"] if join else ["host"]
        args.extend(["--data", str(self.root), "--relay", RELAY, "--seats", "jan"])
        if key:
            args.extend(["--gameplay-mod", key])
            if directory:
                args.extend(["--mod-dir", str(self.root / key)])
        return J.validate_args(parser.parse_args(args + list(options)), parser)

    def reject(self, message, *options, **kwargs):
        output = io.StringIO()
        with contextlib.redirect_stderr(output), self.assertRaises(SystemExit) as cm:
            self.parse(*options, **kwargs)
        self.assertEqual(cm.exception.code, 2)
        self.assertIn(message, output.getvalue().split("error: ")[-1])

    def test_host_and_join_exact_file_sets(self):
        for key, game, mode in (("ninja-kage", "jk1", "nf-guns"), ("manowar2", "jk1", "ff-guns"),
                                ("manowar3", "mots", "personalities")):
            folder = self.root / key
            reference = resolve_mod_dir(folder)
            for name in ("optional.goo", "other.gob", "loose.cog", "M3Gravity.goo", "ManoDM.gob"):
                (folder / name).write_bytes(b"ignored")
            (folder / "cog").mkdir()
            (folder / "cog/evasion.cog").write_bytes(b"ignored")
            for join in (False, True):
                with self.subTest(key=key, join=join):
                    args = self.parse(key, join=join)
                    self.assertEqual((args.game, args.mode, args.sbx), (game, mode, "0"))
                    mod = args.mod_mount
                    self.assertEqual(mod.fingerprint, reference.fingerprint)
                    self.assertEqual(mod.gob_models, reference.gob_models)
                    self.assertEqual(mod.entry_names, tuple(sorted(RULES[key])))
                    seat = self.root / "seat"
                    path = J.stage_mod_mount(mod, seat)
                    self.assertEqual(path, "jkmods/set")
                    self.assertEqual(resolve_mod_dir(seat / path).fingerprint, mod.fingerprint)
                    self.assertEqual({p.name for p in (seat / path).iterdir()}, set(RULES[key]))

    def test_case_and_explicit_mode_episode_name(self):
        folder = self.root / "manowar2"
        for p in folder.iterdir():
            p.rename(p.with_name(p.name.upper()))
        args = self.parse("manowar2", "--mode", "ctf", "--mod-name", "Mandalore",
                          "--episode-gob", "ManoCTF.gob", "--map", "arena.jkl", "--sbx", "off")
        self.assertTrue(args.mode_settings.teams)
        self.assertEqual((args.episode, args.map), ("ManoCTF", "arena.jkl"))
        self.assertEqual(args.mod_mount.entry_names, ("ManoSk2.gob", "ManoV2.gob"))
        self.assertEqual(args.mod_mount.name, "Mandalore")
        self.assertEqual(self.parse("ninja-kage", "--mode", "ff-sabers").mode_settings.max_rank, 8)
        self.assertEqual(self.parse("manowar3", "--mode", "ranked-jedi").mode_settings.max_rank, 8)

    def test_mandalorian_personality_reaches_engine(self):
        args = self.parse("manowar3", "--mode", "personalities", "--personalities", "lily=bounty,jan=scout")
        self.assertTrue(args.mode_settings.personalities)
        seats = ["lily", "jan"]
        classes = J.seat_personalities(seats, args.mode, J.personality_map(args.personalities, seats), {})
        self.assertEqual(classes, {"lily": "bounty", "jan": "scout"})
        env = J.build_seat_env(
            engine=self.root / "client", seat_dir=self.root / "lily", run_dir=self.root, relay=RELAY,
            role="host", index=0, name="Bot_Lilitari", skin="kybh.3do", sound="ky.snd",
            mode_settings=args.mode_settings, behavior_file=self.root / "behavior.cfg",
            persona_file=self.root / "persona.tsv", personality=classes["lily"], mod_mount=args.mod_mount,
            sbx=args.sbx, base_env={"JK_BOT_SBX": "1"},
        )
        self.assertEqual(env["JK_BOT_PERSONALITY"], "bounty")
        self.assertEqual(env["JK_BOT_SBX"], "0")
        self.assertEqual(env["JK_BOT_WEB_MOD"], "1")

    def test_missing_wrong_and_corrupt_files(self):
        self.reject("--mod-dir", "ninja-kage", directory=False)
        for key in ("manowar2", "manowar3"):
            path = self.root / key / next(iter(RULES[key]))
            path.unlink()
            self.reject(path.name, key)
            archive(path, "misc/other.dat")
            self.reject("wrong archive", key)
            path.write_bytes(b"oops")
            self.reject("GOB", key)

    def test_no_mixed_rules(self):
        self.reject("--game jk1", "ninja-kage", "--game", "mots")
        self.reject("--game mots", "manowar3", "--game", "jk1", join=True)
        self.reject("episode", "manowar3", "--episode", "JK1MP")
        self.reject("episode", "manowar2", "--playlist", "JK1MP:m10.jkl,JKM_MP:mdm10_gantry.jkl")
        self.reject("--episode-gob", "manowar2", "--episode-gob", "ManoV2.gob")
        self.reject("--episode-gob", "manowar3", "--episode-gob", "custom.gob")
        self.reject("--demo", "ninja-kage", "--demo")
        self.reject("--personalities", "manowar3", "--mode", "ranked-jedi", "--personalities", "jan=bounty")
        for option in ("--mod-gobs", "--mod-pack", "--model-gob"):
            self.reject("--mod-dir", "manowar3", option, "extra.goo")
        for option, value in (("--sbx", "on"), ("--sbx-style", "auto"), ("--sbx-styles", "jan=auto")):
            self.reject("--sbx", "ninja-kage", option, value)
        archive(self.root / "ninja-kage/Ninja Kage.gob", "misc/snd/kunai.snd", "cog/evasion.cog", "cog/saberstance.cog")
        self.reject("SBX", "ninja-kage")

    def test_unselected_stock_and_generic_mod_unchanged(self):
        stock = self.parse(None)
        self.assertEqual((stock.game, stock.mode, stock.mod_mount, stock.sbx), ("jk1", "ff-guns", None, None))
        folder = self.root / "ninja-kage"
        (folder / "mod.cog").write_bytes(b"extra")
        generic = self.parse(None, "--mod-dir", str(folder))
        self.assertEqual(generic.mod_mount, resolve_mod_dir(folder))


if __name__ == "__main__":
    unittest.main()
