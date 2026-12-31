"""Offline Manowar mode, inventory and roster tests using synthetic archives."""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from bots import jkzone as J
from web_bots.mods import pack_sources_bytes


YS = b"ysalamiri\t81\t0 1 0x048\r\n"
FLAG = b"REDFLAG   81  0 1 0x048\r\n"
CTF = b"CTF_MAIN.COG 11 12 13 14 20 21 22 -1 -1 -1"
BRIDGE = b"br_ctf_main.cog 11 12 13 14 20 21 22"
KFY = b"KFY_MAIN.COG 1 0"
BODIES = ("redmandot", "katarn", "vanguard", "bobafett", "jodokast", "triton", "branlen",
          "draskon", "legion", "kyh4r", "kyh4y", "kyprr", "kypry", "kym13r", "kym13y")


def pack(path, members):
    path.write_bytes(pack_sources_bytes(members)[0])
    return path


def world(*cogs):
    # Both CTF and KTFY can be TYPE 8. Unused resources do not identify the mode.
    lines = [b"Section: cogscripts", b"World scripts 3", b"0: ctf_main.cog", b"1: kfy_main.cog",
             b"2: br_ctf_main.cog", b"end", b"SECTION:\tCOGS  # instances",
             b"World cogs %d" % len(cogs)]
    lines.extend(b"%d:\t%s" % (i, row) for i, row in enumerate(cogs))
    return b"\r\n".join(lines + [b"end", b""])


class ManowarModes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "data"
        self.episodes = self.data / "episode"
        self.episodes.mkdir(parents=True)
        (self.data / "resource").mkdir()
        self.rules(2)
        self.rules(3, YS)

    def rules(self, version, inventory=None, *, second=None, bodies=BODIES):
        folder = self.root / f"manowar{version}"
        folder.mkdir(exist_ok=True)
        if version == 2:
            first, other = "ManoSk2.gob", "ManoV2.gob"
            markers = "misc/snd/mp2fett.snd", "cog/jp_up.cog"
        else:
            first, other = "Mano3sk.goo", "Mano3sd.goo"
            markers = "misc/per/bounty.per", "sound/rocketdart.wav"
        for name, marker, inv in ((first, markers[0], inventory), (other, markers[1], second)):
            entries = [(marker, b"marker")]
            if name == first:
                entries.extend((f"3do/{body}.3do", b"model") for body in bodies)
            if inv is not None:
                entries.append(("MiSc/ITEMS.DAT", inv))
            pack(folder / name, entries)

    def episode(self, filename, **maps):
        level = next(iter(maps))
        header = f'"test"\nTYPE 8\nSEQ 1\n10: 1 1 LEVEL {level}.jkl 0 0 10 10\nend\n'.encode()
        return pack(self.root / filename, [("episode.jk", header)] +
                    [(f"jkl/{name}.jkl", data) for name, data in maps.items()])

    def args(self, version, *options, join=False, seat="red"):
        parser = J.build_parser()
        command = (["join", "--room-id", "23", "--seats", seat] if join else
                   ["host", "--host-seat", seat, "--seats", "jan"])
        command += ["--data", str(self.data), "--relay", "ws://127.0.0.1:19876/relay",
                    "--engine", sys.executable, "--runtime", str(self.root / "run"),
                    "--no-nav-memory", "--stats-interval", "0"]
        if version:
            key = f"manowar{version}"
            command += ["--gameplay-mod", key, "--mod-dir", str(self.root / key)]
        return J.validate_args(parser.parse_args(command + list(map(str, options))), parser)

    def reject(self, message, version, *options, **kwargs):
        out = io.StringIO()
        with contextlib.redirect_stderr(out), self.assertRaises(SystemExit) as err:
            self.args(version, *options, **kwargs)
        self.assertEqual(err.exception.code, 2)
        self.assertIn(message, out.getvalue().split("error: ")[-1])

    def preview(self, args):
        """Inspect the real first seat build, stopping before any child is spawned."""
        class Captured(Exception):
            pass

        with patch.object(J.subprocess, "Popen", side_effect=Captured) as spawn, \
                patch.object(J.signal, "signal"), contextlib.redirect_stdout(io.StringIO()), \
                self.assertRaises(Captured):
            J.launch(args)
        spawn.assert_called_once()
        call = spawn.call_args.kwargs
        seat = call["cwd"]
        return (call["env"], json.loads((seat / "profile.json").read_text()),
                json.loads((seat.parent / "session.json").read_text()))

    def test_aliases_and_team_fire_bits(self):
        for version, game, mode, rank in ((2, "jk1", "ff-guns", 8), (3, "mots", "personalities", 7)):
            for join in (False, True):
                for options, flags in ((("--mode", "dm"), 0x80), (("--mode", "tdm"), 0x183),
                                       (("--team-play",), 0x183), (("--mode", "tdm", "--friendly-fire"), 0x181)):
                    with self.subTest(version=version, join=join, options=options):
                        a = self.args(version, *options, join=join)
                        settings = a.mode_settings
                        self.assertEqual((a.game, a.mode, settings.max_rank), (game, mode, rank))
                        self.assertEqual((settings.multi_flags, settings.teams), (flags, bool(flags & 1)))
                        self.assertEqual(settings.personalities, version == 3)
                        self.assertFalse(a.friendly_hunters)

    def test_teams_preserve_rank_limits_and_cycle(self):
        a = self.args(3, "--mode", "nf-sabers", "--team-play", "--score-limit", "8",
                      "--time-limit", "3", "--cycle-maps").mode_settings
        self.assertEqual((a.multi_flags, a.max_rank, a.sabers_only, a.force_enabled),
                         (0x311B, 0, True, False))
        b = self.args(2, "--mode", "nf-ctf", "--time-limit", "3").mode_settings
        self.assertEqual((b.multi_flags, b.max_rank, b.teams), (0x89, 0, True))

    def test_friendly_hunters_have_no_fixed_team(self):
        for mode, extra, flags in (("ktfy", (), 0x80), ("ktfy-friendly", (), 0x81),
                                   ("ktfy", ("--multi-flags", "0x81"), 0x81)):
            for join in (False, True):
                with self.subTest(mode=mode, extra=extra, join=join):
                    a = self.args(3, "--mode", mode, *extra, join=join)
                    self.assertEqual((a.mode, a.mode_settings.mode), ("ktfy", "ktfy"))
                    self.assertEqual((a.mode_settings.multi_flags, a.friendly_hunters), (flags, bool(flags & 1)))
                    self.assertFalse(a.mode_settings.teams)
                    if not join:
                        self.assertEqual((a.episode, a.map), ("JKM_KFY", "k1.jkl"))

    def test_incompatible_team_controls(self):
        for version, options, expected in (
            (2, ["--friendly-fire"], "--friendly-fire"),
            (3, ["--team-play", "--mode", "ktfy"], "own teams"),
            (2, ["--mode", "nf-ctf", "--team-play"], "own teams"),
            (3, ["--mode", "ktfy-friendly", "--multi-flags", "0x81"], "--multi-flags"),
            (3, ["--mode", "ktfy", "--seat-teams", "red=gold"], "own teams"),
            (3, ["--mode", "ktfy", "--multi-flags", "0x181"], "own teams"),
            (2, ["--mode", "ctf", "--multi-flags", "0x181"], "team pads"),
            (2, ["--mode", "ctf", "--multi-flags", "0x80"], "team pads"),
            (3, ["--mode", "dm", "--multi-flags", "0x81"], "skin teams"),
            (2, ["--mode", "tdm", "--multi-flags", "0x181"], "--multi-flags"),
            (3, ["--mode", "ctf"], "separate MotS CTF"),
            (2, ["--mode", "ktfy-friendly"], "not valid"),
        ):
            with self.subTest(version=version, options=options):
                self.reject(expected, version, *options)

    def test_stock_does_not_inherit_manowar_options(self):
        for option in (("--mode", "dm"), ("--mode", "tdm"), ("--mode", "ktfy-friendly"),
                       ("--team-play",), ("--friendly-fire",), ("--mandalorian-red", "red")):
            with self.subTest(option=option):
                self.reject("--gameplay-mod", None, *option)

    def test_sabers_only_cannot_erase_objectives(self):
        for version, mode in ((2, "ctf"), (2, "nf-ctf"), (3, "ctf"), (3, "ktfy"), (3, "ktfy-friendly")):
            with self.subTest(version=version, mode=mode):
                self.reject("--sabers-only", version, "--mode", mode, "--sabers-only", join=True)
        for version, mode in ((2, "ff-sabers"), (3, "sabers")):
            self.assertEqual(self.args(version, "--sabers-only", join=True).mode_settings.mode, mode)

    def test_ctf_inventory_must_be_unique_and_mode_specific(self):
        for inventory, expected in ((None, "redflag"), (YS, "redflag"), (FLAG + FLAG, "redflag"),
                                    (b"# redflag 81 0 1 0x048\n", "redflag"),
                                    (b"end\n" + FLAG, "redflag"), (b"redflag 81\n", "Incomplete"),
                                    (b"", "size"), (b"#" * 1048577, "size")):
            with self.subTest(expected=expected, size=len(inventory or b"")):
                self.rules(3, inventory)
                self.reject(expected, 3, "--mode", "ctf", join=True)
        self.rules(3, FLAG, second=FLAG)
        self.reject("Conflicting", 3, "--mode", "ctf", join=True)
        self.rules(3, FLAG)
        for mode in ("dm", "tdm", "ktfy", "ktfy-friendly"):
            with self.subTest(mode=mode):
                self.reject("ysalamiri", 3, "--mode", mode)
        self.rules(3)
        self.reject("ysalamiri", 3, "--mode", "ktfy")

    def test_fingerprints_follow_only_selected_rules(self):
        normal = self.args(3, "--mode", "ktfy").mod_mount
        self.rules(3, None, second=b"# other descriptors\n" + FLAG + b"end\n")
        ctf = self.args(3, "--mode", "ctf", join=True).mod_mount
        self.assertNotEqual(normal.fingerprint, ctf.fingerprint)
        self.assertEqual(normal.entry_names, ctf.entry_names)
        self.assertEqual(ctf.entry_names, ("Mano3sd.goo", "Mano3sk.goo"))

    def test_map_checks_use_bound_instances_in_the_cogs_section(self):
        for script, expected in ((KFY, "ktfy"), (BRIDGE, "ctf"), (CTF, "ctf")):
            with self.subTest(script=script):
                self.assertEqual(J._manowar_bindings(world(script)), {expected})
        unused = (b"SECTION: COGSCRIPTS\n0: " + CTF + b"\nend\n" +
                  world(b"light.cog 1 2") + b"0: " + KFY + b"\nSECTION: THINGS\n0: " + BRIDGE)
        self.assertEqual(J._manowar_bindings(unused), {"dm"})
        self.assertEqual(J._manowar_bindings(world(CTF, KFY)), {"ctf", "ktfy"})
        for row in (b"ctf_main.cog -1 2", b"br_ctf_main.cog 2 -1", b"kfy_main.cog 2",
                    b"kfy_main.cog 0 1.0", b"ctf_main.cog 2 # 3"):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "nonnegative"):
                J._manowar_bindings(world(row))

    def test_type8_and_authored_default_map_do_not_choose_the_mode(self):
        custom = self.episode("Custom.GOO", Zed=world(BRIDGE), Alpha=world(KFY))
        self.rules(3, FLAG)
        a = self.args(3, "--mode", "ctf", "--episode-gob", custom)
        self.assertEqual((a.episode, a.map), ("Custom", "Zed.jkl"))
        J._check_manowar_maps(a)
        self.assertEqual((a.mode_settings.multi_flags, a.mode_settings.teams), (0x81, True))
        a.map = "ALPHA.jkl"
        with self.assertRaisesRegex(ValueError, "expected ctf"):
            J._check_manowar_maps(a)
        self.rules(3, YS)
        a = self.args(3, "--mode", "ktfy-friendly", "--episode-gob", custom, "--map", "ALPHA.jkl")
        J._check_manowar_maps(a)

    def test_every_playlist_level_must_match(self):
        first = self.episode("a.gob", duel=world(CTF))
        second = self.episode("b.gob", good=world(CTF), bad=world(), mixed=world(CTF, KFY))
        for level in ("good", "bad", "mixed"):
            with self.subTest(level=level):
                a = self.args(2, "--episode-gob", first, "--episode-gob", second, "--mode", "nf-ctf",
                              "--playlist", f"A:duel,B:{level}")
                if level == "good":
                    J._check_manowar_maps(a)
                else:
                    with self.assertRaisesRegex(ValueError, "expected ctf"):
                        J._check_manowar_maps(a)

    def test_installed_episode_and_explicit_override_match_staging_order(self):
        self.episode("JK1CTF.GOB", c1=world(CTF)).rename(self.episodes / "JK1CTF.GOB")
        J._check_manowar_maps(self.args(2, "--mode", "ctf"))
        override = self.episode("jk1ctf.gob", c1=world())
        a = self.args(2, "--mode", "ctf", "--episode-gob", override)
        with patch.object(J.subprocess, "Popen") as spawn, self.assertRaisesRegex(ValueError, "expected ctf"):
            J.launch(a)
        spawn.assert_not_called()
        self.assertFalse(a.runtime.exists())

    def test_missing_duplicate_or_ambiguous_maps(self):
        demo = self.episode("A.gob", duel=world())
        for options, error in (
            (["--episode", "missing"], "Install"),
            (["--episode-gob", demo, "--episode-gob", demo], "Duplicate"),
            (["--episode-gob", demo, "--map", "missing.jkl"], "one playable"),
        ):
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, error):
                J._check_manowar_maps(self.args(2, *options))
        duplicate = pack(self.root / "dup.gob", [("jkl/one.jkl", world()), ("jkl/ONE.jkl", world())])
        with self.assertRaisesRegex(ValueError, "one playable"):
            J._check_manowar_maps(self.args(2, "--episode-gob", duplicate, "--map", "one.jkl"))

    def test_optional_red_skin_requires_active_compatible_seat(self):
        self.reject("active seat", 3, "--mandalorian-red", "lily")
        self.reject("active seat", 2, "--mode", "tdm", "--mandalorian-red", "red")
        self.reject("Mandalorian class", 3, "--mandalorian-red", "red", "--personalities", "red=VanGuard")
        self.reject("Mandalorian class", 3, "--mode", "ranked-jedi", "--mandalorian-red", "red")
        self.rules(3, YS, bodies=())
        self.reject("redmandot.3do", 3, "--mandalorian-red", "red")
        self.assertEqual(J._manowar_skin(self.args(3), "red", "bounty", 0, "a", "b"), ("a", "b"))

    def test_mw2_roster_and_team_colors(self):
        a = self.args(2)
        for seat, body in (("lily", "triton"), ("jan", "branlen"), ("t800", "draskon"),
                           ("boba", "bobafett"), ("yun", "legion")):
            with self.subTest(seat=seat):
                self.assertEqual(J._manowar_skin(a, seat, "auto", 0, "a", "b"), (body + ".3do", "mp2fett.snd"))
        self.assertEqual(J._manowar_skin(a, "red", "auto", 0, "a", "b"), ("redmandot.3do", "kyfemale.snd"))
        for team, body in ((1, "kyX0.3do"), (2, "kyU0.3do")):
            self.assertEqual(J._manowar_skin(a, "red", "auto", team, "a", "b"), (body, "mp2fett.snd"))
        a = self.args(2, "--mandalorian-red", "jan")
        self.assertEqual(J._manowar_skin(a, "red", "auto", 0, "a", "b"), ("jodokast.3do", "mp2fett.snd"))

    def test_mw3_team_colors_take_priority_over_roster_bodies(self):
        a = self.args(3, "--mode", "tdm")
        for team, color in ((1, "r"), (2, "y")):
            for pers, family in (("bounty", "kyh4"), ("scout", "kypr"), ("soldier", "kym13")):
                with self.subTest(team=team, pers=pers):
                    result = J._manowar_skin(a, "red", pers, team, "a", "b")
                    self.assertEqual(result, (family + color + ".3do", "ky.snd"))
            self.assertEqual(J._manowar_skin(a, "red", "jedi", team, "a", "b"), ("a", "b"))

    def test_join_environment_and_profile_respect_explicit_classes(self):
        for seat, options, personality, label, model in (
            ("scout_trooper", ["--personalities", "Mandalorian"], "bounty", "Mandalorian", "bobafett.3do"),
            ("red", [], "bounty", "Mandalorian", "redmandot.3do"),
            ("red", ["--personalities", "red=VanGuard"], "soldier", "VanGuard", "vanguard.3do"),
            ("jan", ["--mandalorian-red", "jan"], "bounty", "Mandalorian", "redmandot.3do"),
            ("jan", ["--personalities", "Mandalorian"], "bounty", "Mandalorian", "bobafett.3do"),
            ("red", ["--mode", "tdm", "--seat-teams", "red=gold",
                     "--personalities", "Alliance"], "scout", "Alliance", "kypry.3do"),
        ):
            with self.subTest(seat=seat, options=options):
                env, profile, session = self.preview(self.args(3, *options, join=True, seat=seat))
                self.assertEqual((env["JK_BOT_PERSONALITY"], profile["personality"]), (personality, personality))
                self.assertEqual(profile["manowar3_class"], label)
                self.assertEqual(profile["elite"], seat != "scout_trooper")
                self.assertEqual(env["JK_BOT_ELITE"], "0" if seat == "scout_trooper" else "1")
                self.assertEqual((profile["model"], env["JK_BOT_SKIN"]), (model, model))
                self.assertEqual(env["JK_BOT_TEAM"], "2" if session["skin_teams"] else "0")
                self.assertEqual(profile["requested_team"], int(env["JK_BOT_TEAM"]))

    def test_both_objective_hosts_use_team_bit_with_distinct_seat_semantics(self):
        for mode, inventory, cog, team in (("ktfy-friendly", YS, KFY, 0), ("ctf", FLAG, BRIDGE, 1)):
            with self.subTest(mode=mode):
                self.rules(3, inventory)
                ep = self.episode("arena.goo", level=world(cog))
                env, profile, session = self.preview(self.args(3, "--mode", mode, "--episode-gob", ep))
                self.assertEqual(env["JK_BOT_MULTI_FLAGS"], "0x81")
                self.assertEqual(env["JK_BOT_TEAM"], str(team))
                self.assertEqual(profile["requested_team"], team)
                self.assertEqual(session["friendly_hunters"], mode == "ktfy-friendly")
                self.assertFalse(session["skin_teams"])


if __name__ == "__main__":
    unittest.main()
