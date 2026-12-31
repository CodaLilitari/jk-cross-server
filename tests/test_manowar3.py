"""Manowar 3 CLI checks use synthetic archives and never open a network socket."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from bots import jkzone as j
from web_bots.mods import pack_sources_bytes


class ManowarClasses(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.relay = "ws://127.0.0.1:18765/relay"
        for archive, marker in j.GAMEPLAY_MODS["manowar3"][-1].items():
            (self.root / archive).write_bytes(pack_sources_bytes([(marker, b"test")])[0])

    def parse(self, text, *, mod=True, join=False, mode="personalities"):
        argv = (["join", "--room-id", "13", "--seats", "lily,jan,yun,boba"] if join else
                ["host", "--host-seat", "lily", "--seats", "jan,yun,boba"])
        argv += ["--mode", mode, "--data", str(self.root), "--relay", self.relay, "--personalities", text]
        if mod:
            argv += ["--gameplay-mod", "manowar3", "--mod-dir", str(self.root)]
        parser = j.build_parser()
        return j.validate_args(parser.parse_args(argv), parser)

    def test_labels_positional_named_and_native(self):
        roster = ["lily", "jan", "yun", "boba"]
        labels = ["Jedi", "Mandalorian", "Alliance", "VanGuard"]
        canonical = ["jedi", "bounty", "scout", "soldier"]
        self.assertEqual(j.MANOWAR3_CLASSES, dict(zip(canonical, labels)))
        for join in (True, False):
            for text in (",".join(labels), "lily=jedi,jan=MANDALORIAN,yun=Alliance,boba=Vanguard",
                         "1,2,3,4", "jedi,bh,scout,soldier"):
                with self.subTest(join=join, text=text):
                    args = self.parse(text, join=join)
                    seats = j.seat_personalities(roster, args.mode, j.personality_map(args.personalities, roster), {})
                    self.assertEqual(seats, dict(zip(roster, canonical)))
                    for i, ident in enumerate(roster):
                        env = j.build_seat_env(
                            engine=self.root / "client", seat_dir=self.root / ident, run_dir=self.root,
                            relay=self.relay, role="join" if join or i else "host", index=i,
                            name="Bot_" + ident, skin="ky.3do", sound="ky.snd",
                            mode_settings=args.mode_settings, behavior_file=self.root / "behavior.cfg",
                            persona_file=self.root / "persona.tsv", personality=seats[ident],
                            mod_mount=args.mod_mount, sbx=args.sbx, base_env={})
                        self.assertEqual(env["JK_BOT_PERSONALITY"], canonical[i])

    def test_stock_compatibility_and_rejections(self):
        self.assertEqual(self.parse("scout", mod=False).personalities, ["scout"])
        for text, opts in (("Alliance", {"mod": False}), ("Mandalorian", {"mode": "ranked-jedi"}),
                           ("lily=VanGuard,lily=Alliance", {}), ("Mandalorian,yun=Alliance", {}),
                           ("bad=VanGuard", {}), ("Pilot", {}), ("", {})):
            with self.subTest(text=text), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as err:
                self.parse(text, **opts)
            self.assertEqual(err.exception.code, 2)
