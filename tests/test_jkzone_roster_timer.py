"""A join may take longer than the whole requested interval."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from bots import jkzone as J


class RosterTimer(unittest.TestCase):
    def test_late_join_starts_clock(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            for name in ("resource/res1demo.gob", "episode/jk1mpdem.gob"):
                path = base / "data" / name
                path.parent.mkdir(parents=True)
                path.write_bytes(b"stub")
            engine = base / "mock-engine"
            engine.write_text(
                f"#!{sys.executable}\n"
                "import os, time\n"
                "if os.environ.get('JK_BOT_JKZONE_HOST') == '1':\n"
                "    print('BOT_JKZONE_HOST room=77 episode=jk1mpdem map=m4.jkl hit_rules=classic', flush=True)\n"
                "    print('BOT_JOINED slot=0 net=1', flush=True)\n"
                "else:\n"
                "    time.sleep(0.45)\n"
                "    print('BOT_JOINED slot=1 net=2', flush=True)\n"
                "    time.sleep(0.1)\n"
                f"    open({str(base / 'alive')!r}, 'w').close()\n"
                "time.sleep(5)\n", encoding="utf-8")
            engine.chmod(0o700)
            parser = J.build_parser()
            argv = ["host", "--engine", str(engine), "--demo", "--host-seat", "lily",
                    "--seats", "jan", "--relay", "ws://127.0.0.1:18765/relay",
                    "--runtime", str(base / "runtime"), "--data", str(base / "data"),
                    "--no-nav-memory", "--stagger", "0", "--stats-interval", "0",
                    "--join-timeout", "4", "--seconds", "0.25"]
            self.assertFalse(parser.parse_args(argv).wait_for_roster)
            args = J.validate_args(parser.parse_args(argv + ["--wait-for-roster"]), parser)
            code, run_dir = J.launch(args)
            self.assertEqual(code, 0)
            session = json.loads((run_dir / "session.json").read_text(encoding="utf-8"))
            self.assertEqual(session["result"], "duration_complete")
            self.assertGreaterEqual(session["roster_wait_seconds"], 0.4)
            self.assertTrue((base / "alive").exists())
