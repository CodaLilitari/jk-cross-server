"""Verify the opt-in JKWeb WASM unified-v142 candidate overlay pin and builder guards."""
from pathlib import Path
import tempfile
import unittest

from web_bots.candidate import build_unified_v142 as builder


class WebUnifiedV142Tests(unittest.TestCase):
    def test_unified_patch_exists_and_matches_pin(self):
        self.assertTrue(builder.C3_DOOR_PATCH.is_file())
        self.assertTrue(builder.UNIFIED_PATCH.is_file())
        self.assertEqual(builder.digest(builder.UNIFIED_PATCH), builder.UNIFIED_PATCH_SHA)
        text = builder.UNIFIED_PATCH.read_text(encoding="utf-8")
        for needle in ("Bot_LiftTrigger", "Bot_BindBreakable", "Bot_GuardGround", "jkBotRouteHints.inc",
                       "BOT_TRAP_MANUAL_TURRET", "BOT_TRAP_CONSOLE", "Bot_TrapStandThing"):
            self.assertIn(needle, text)

    def test_rejects_archive_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            fake_archive = t / "bad.tar.gz"
            fake_archive.write_bytes(b"not-a-valid-archive")
            with self.assertRaisesRegex(ValueError, "Relink archive does not match"):
                builder.build(t, t, t / "out", archive=fake_archive)


if __name__ == "__main__":
    unittest.main()
