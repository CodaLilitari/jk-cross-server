"""Unit tests for bots.brain_v2 (RED_TACTICS_V2 & RED_TACTICS_V3 GPU/CPU training, surgery, log extraction, C parity)."""
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest

from bots.brain_v2 import (
    B_CLIP,
    FEATURES,
    HEAD_NAMES,
    HID_DIM,
    IN_DIM,
    NUM_HEADS,
    V3_FEATURES,
    V3_HEAD_NAMES,
    V3_HID_DIM,
    V3_IN_DIM,
    V3_MAX_BYTES,
    V3_NUM_HEADS,
    W_CLIP,
    TacticsV2Model,
    TacticsV3Model,
    apply_surgery,
    decode_model,
    extract_rows_from_logs,
    inspect_model,
    load_model,
    main as cli_main,
    quantize_mlp_v3,
    train_tactics_v2,
    train_tactics_v3,
)

try:
    import torch
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False

REPO_ROOT = Path(__file__).resolve().parents[1]
NATIVE_DIR = REPO_ROOT / "native"
NATIVE_TACTICS_INC = NATIVE_DIR / "red_tactics_v2.inc"


class BrainV2Tests(unittest.TestCase):
    def _sample_model(self) -> TacticsV2Model:
        rng = random.Random(7)
        return TacticsV2Model(
            center=[50] * IN_DIM,
            scale=[100] * IN_DIM,
            b1=[rng.randint(-1000, 1000) for _ in range(HID_DIM)],
            w1=[[rng.randint(-500, 500) for _ in range(IN_DIM)] for _ in range(HID_DIM)],
            b2=[0, 100, -100, 50],
            w2=[[rng.randint(-500, 500) for _ in range(HID_DIM)] for _ in range(NUM_HEADS)],
        )

    def _sample_v3_model(self, seed: int = 19) -> TacticsV3Model:
        rng = random.Random(seed)
        return TacticsV3Model(
            center=[rng.randint(-1000, 5000) for _ in range(V3_IN_DIM)],
            scale=[rng.randint(1, 2000) for _ in range(V3_IN_DIM)],
            b1=[rng.randint(-B_CLIP, B_CLIP) for _ in range(V3_HID_DIM)],
            w1=[[rng.randint(-W_CLIP, W_CLIP) for _ in range(V3_IN_DIM)] for _ in range(V3_HID_DIM)],
            b2=[rng.randint(-B_CLIP, B_CLIP) for _ in range(V3_NUM_HEADS)],
            w2=[[rng.randint(-W_CLIP, W_CLIP) for _ in range(V3_HID_DIM)] for _ in range(V3_NUM_HEADS)],
        )

    def test_encode_decode_inspect_and_surgery(self):
        model = self._sample_model()
        raw = model.encode()
        self.assertEqual(TacticsV2Model.decode(raw), model)
        self.assertEqual(decode_model(raw), model)
        info = inspect_model(model)
        self.assertEqual(info["sha256"], model.sha256())
        self.assertEqual(info["version"], 2)
        self.assertEqual(set(info["heads"].keys()), set(HEAD_NAMES))

        # Surgery: ablate health + shift head 1 bias
        edited = apply_surgery(model, head=1, bias_delta=50000, ablate_features=("health",))
        self.assertIsInstance(edited, TacticsV2Model)
        self.assertEqual(edited.b2[1], model.b2[1] + 50000)
        for k in range(HID_DIM):
            self.assertEqual(edited.w1[k][FEATURES.index("health")], 0)
        # Changing health input must no longer alter any output logit!
        x_a = [10] + [100] * (IN_DIM - 1)
        x_b = [190] + [100] * (IN_DIM - 1)
        self.assertEqual(edited.forward_logits(x_a), edited.forward_logits(x_b))

    def test_v3_encode_decode_forward_inspect_and_surgery(self):
        self.assertEqual(len(V3_FEATURES), V3_IN_DIM)
        self.assertEqual(len(V3_HEAD_NAMES), V3_NUM_HEADS)
        self.assertEqual(V3_MAX_BYTES, 65536)

        model = self._sample_v3_model()
        raw = model.encode()
        self.assertTrue(raw.startswith(b"RED_TACTICS_V3 24 32 8\n"))
        self.assertLessEqual(len(raw), V3_MAX_BYTES)
        self.assertEqual(TacticsV3Model.decode(raw), model)
        self.assertEqual(decode_model(raw), model)

        # Reject bad buffers
        with self.assertRaises(ValueError):
            TacticsV3Model.decode(raw + b" 0")
        with self.assertRaises(ValueError):
            TacticsV3Model.decode(raw + b"\x00")
        with self.assertRaises(ValueError):
            TacticsV3Model.decode(raw.replace(b"RED_TACTICS_V3 24 32 8", b"RED_TACTICS_V3 24 32 4", 1))
        with self.assertRaises(ValueError):
            TacticsV3Model.decode(b"x" * (V3_MAX_BYTES + 1))

        # Forward logits & predictions on extreme int32 inputs
        for obs in (
            [0] * V3_IN_DIM,
            list(model.center),
            [2147483647] * V3_IN_DIM,
            [-2147483648] * V3_IN_DIM,
        ):
            logits = model.forward_logits(obs)
            preds = model.predict(obs)
            self.assertEqual(len(logits), V3_NUM_HEADS)
            self.assertEqual(preds, [1 if v >= 0 else 0 for v in logits])

        info = inspect_model(model)
        self.assertEqual(info["format"], "RED_TACTICS_V3")
        self.assertEqual(info["version"], 3)
        self.assertEqual(info["in_dim"], V3_IN_DIM)
        self.assertEqual(info["hid_dim"], V3_HID_DIM)
        self.assertEqual(info["num_heads"], V3_NUM_HEADS)
        self.assertEqual(info["sha256"], model.sha256())
        self.assertEqual(set(info["heads"].keys()), set(V3_HEAD_NAMES))

        # Surgery on V3 new features and new heads
        edited = apply_surgery(
            model,
            head=6,
            bias_delta=-25000,
            head_scale=0.5,
            ablate_features=("incoming_deflectable", "unseen_ms"),
        )
        self.assertIsInstance(edited, TacticsV3Model)
        self.assertEqual(edited.b2[6], int(round(model.b2[6] * 0.5)) - 25000)
        for fname in ("incoming_deflectable", "unseen_ms"):
            j = V3_FEATURES.index(fname)
            for k in range(V3_HID_DIM):
                self.assertEqual(edited.w1[k][j], 0)
        x_a = [100] * V3_IN_DIM
        x_b = [100] * V3_IN_DIM
        x_a[V3_FEATURES.index("incoming_deflectable")] = 0
        x_b[V3_FEATURES.index("incoming_deflectable")] = 8
        x_a[V3_FEATURES.index("unseen_ms")] = 0
        x_b[V3_FEATURES.index("unseen_ms")] = 15000
        self.assertEqual(edited.forward_logits(x_a), edited.forward_logits(x_b))

        # File load auto-detection
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "v3.txt"
            sha = model.save(p)
            self.assertEqual(load_model(p, expected_sha256=sha), model)
            with self.assertRaises(ValueError):
                load_model(p, expected_sha256="0" * 64)

    def test_log_extraction_v2_and_legacy_duel(self):
        log_text = "\n".join([
            "BOT_RED_STATE name=Bot_A t=1.0000 life=1 game_ms=1000 mono_ns=1 hp=100 shields=50 weapons=0x404 weapon=2 energy=100 power=0 rails=0 thermal=0 seqcharges=0 kills=0 deaths=0 target=1 dead=0",
            "BOT_TACTICS_V2 name=Bot_A t=1.5000 seq=1 life=1 f=100,50,120,400,0,50,800,10,10,0,1,1,0,0,1,3 logits=1024,1024,-1024,1024 act=1,1,0,1 teacher=1,1,0,1 model=teacher game_ms=1500",
            "BOT_RED_STATE name=Bot_A t=2.0000 life=1 game_ms=2000 mono_ns=2 hp=80 shields=50 weapons=0x404 weapon=2 energy=100 power=0 rails=0 thermal=0 seqcharges=0 kills=1 deaths=0 target=1 dead=0",
            "BOT_DUEL name=Bot_A t=8.0000 seq=2 life=1 target=1 item=5 f=80,50,600,300,2,50,0,0,2 teacher=1 selected=1 applied=1 owner=supply model=teacher forward=1.0 slide=0.0 fire1=0 fire2=0 pid=1 mono_ns=3 game_ms=8000",
            "BOT_RED_STATE name=Bot_A t=8.5000 life=1 game_ms=8500 mono_ns=4 hp=80 shields=50 weapons=0x424 weapon=5 energy=100 power=0 rails=0 thermal=0 seqcharges=0 kills=1 deaths=0 target=1 dead=0",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "seat.log"
            p.write_text(log_text, encoding="utf-8")
            rows = extract_rows_from_logs([p])
            self.assertEqual(len(rows), 2)
            # First row: kill (+3.0) and damage taken 20 (-0.4) => +2.6
            self.assertEqual(rows[0]["mask"], [1, 1, 1, 1])
            self.assertAlmostEqual(rows[0]["reward"], 2.6, places=4)
            # Second row: legacy BOT_DUEL embedded into head 0 with acquired_weapon (+1.0)
            self.assertEqual(rows[1]["mask"], [1, 0, 0, 0])
            self.assertAlmostEqual(rows[1]["reward"], 1.0, places=4)

            # Same V2+DUEL log explicitly requested as version=3 embeds into 24-feature / 8-head masked rows
            rows_v3 = extract_rows_from_logs([p], version=3)
            self.assertEqual(len(rows_v3), 2)
            self.assertEqual(len(rows_v3[0]["x"]), V3_IN_DIM)
            self.assertEqual(rows_v3[0]["mask"], [1, 1, 1, 1, 0, 0, 0, 0])
            self.assertEqual(rows_v3[1]["mask"], [1, 0, 0, 0, 0, 0, 0, 0])

    def test_log_extraction_v3_mixed_and_elite_bonuses(self):
        log_text = "\n".join([
            "BOT_RED_STATE name=Bot_A t=1.0000 life=1 game_ms=1000 mono_ns=1 hp=100 shields=50 weapons=0x444 weapon=6 energy=100 power=50 rails=0 thermal=0 seqcharges=0 kills=0 deaths=0 target=1 dead=0",
            # Airborne V3 frame with incoming deflectable fire & armed trap nearby
            "BOT_TACTICS_V3 name=Bot_A t=1.5000 seq=1 life=1 f=100,50,120,600,100,50,1200,6,3,80,0,1,0,0,0,2,-450,0,2,2500,1800,1,0,1 logits=1024,-1024,1024,-1024,1024,1024,1024,1024 act=1,0,1,0,1,1,1,1 teacher=1,0,1,0,1,1,1,1 model=teacher game_ms=1500",
            "BOT_TRAP name=Bot_A event=spring trap=0 kind=lightning presses=1",
            "BOT_TRAP name=Bot_A event=bait trap=0 kind=lightning",
            "BOT_RED_STATE name=Bot_A t=2.0000 life=1 game_ms=2000 mono_ns=2 hp=90 shields=50 weapons=0x444 weapon=6 energy=90 power=50 rails=0 thermal=0 seqcharges=0 kills=1 deaths=0 target=1 dead=0",
            "BOT_MOVE name=Bot_A t=2.5 alive=2.5 wet=0.0 air_fire=1.0 saber_block_sec=0.5 saber_block_draws=2 traps=1 trap_baits=1",
            # Also mix a V2 row in the same log to verify mixed V3+V2 embedding
            "BOT_TACTICS_V2 name=Bot_A t=15.0000 seq=2 life=2 f=80,40,90,500,0,0,900,9,2,30,0,1,0,0,1,4 logits=512,512,-512,-512 act=1,1,0,0 teacher=1,1,0,0 model=teacher game_ms=15000",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "v3_mixed.log"
            p.write_text(log_text, encoding="utf-8")
            rows = extract_rows_from_logs([p])  # auto-detects version=3 because BOT_TACTICS_V3 is present
            self.assertEqual(len(rows), 2)
            # First row: V3 full mask; reward = kill(+3.0) - dmg(10*0.02=0.2) + spring(0.75) + bait(0.50)
            #   + air_fire(0.5*1.0=0.50) + saber_block(0.6*0.5 + 0.25*2 = 0.80) = 5.35 (traps in BOT_MOVE not double-counted!)
            self.assertEqual(len(rows[0]["x"]), V3_IN_DIM)
            self.assertEqual(rows[0]["mask"], [1] * V3_NUM_HEADS)
            self.assertAlmostEqual(rows[0]["reward"], 5.35, places=4)
            # Second row: V2 embedded into V3 with heads 0..3 active and has_heavy_gun=1 (weapon=9 Concussion)
            self.assertEqual(len(rows[1]["x"]), V3_IN_DIM)
            self.assertEqual(rows[1]["x"][V3_FEATURES.index("has_heavy_gun")], 1)
            self.assertEqual(rows[1]["mask"], [1, 1, 1, 1, 0, 0, 0, 0])

    def test_log_extraction_bespin_pit_deaths_confined_reactor_and_saber_flank(self):
        log_text = "\n".join([
            # Life 1: Bespin SITH_SECTOR_FALLDEATH pit death (dead=0->1 with hp=100, deaths increments only on respawn life=2!)
            "BOT_RED_STATE name=Bot_A t=1.0000 life=1 game_ms=1000 mono_ns=1 hp=100 shields=50 weapons=0x444 weapon=9 energy=100 power=50 rails=0 thermal=0 seqcharges=0 kills=0 deaths=0 target=1 dead=0",
            "BOT_TACTICS_V3 name=Bot_A t=1.5000 seq=1 life=1 f=100,50,120,1200,0,0,1500,9,3,80,0,1,0,0,0,2,-500,0,0,20000,20000,1,0,1 logits=1024,-1024,1024,-1024,-1024,1024,-1024,1024 act=1,0,1,0,0,1,0,1 teacher=1,0,1,0,0,1,0,1 model=teacher game_ms=1500",
            "BOT_TACTICS_V3 name=Bot_A t=2.0000 seq=2 life=1 f=100,50,120,1200,0,0,1500,9,3,80,0,1,0,0,0,2,-1800,0,0,20000,20000,1,0,1 logits=1024,-1024,1024,-1024,-1024,1024,-1024,1024 act=1,0,1,0,0,1,0,1 teacher=1,0,1,0,0,1,0,1 model=teacher game_ms=2000",
            "BOT_RED_STATE name=Bot_A t=2.2000 life=1 game_ms=2200 mono_ns=2 hp=100 shields=50 weapons=0x444 weapon=9 energy=100 power=50 rails=0 thermal=0 seqcharges=0 kills=0 deaths=0 target=-1 dead=1",
            "BOT_RED_STATE name=Bot_A t=3.5000 life=2 game_ms=3500 mono_ns=3 hp=100 shields=100 weapons=0x406 weapon=2 energy=50 power=0 rails=0 thermal=0 seqcharges=0 kills=0 deaths=1 target=-1 dead=0",
            # Life 2: Reactor trap event=sprung (+1.00), live event=bait (+0.50), BOT_CONFINED (-0.75; BOT_MOVE confined=1 must not double-count!)
            "BOT_TACTICS_V3 name=Bot_A t=10.0000 seq=3 life=2 f=100,100,200,1500,0,0,1000,6,2,80,0,1,0,0,1,2,0,0,0,3000,2000,1,0,0 logits=-1024,-1024,1024,-1024,-1024,1024,1024,1024 act=0,0,1,0,0,1,1,1 teacher=0,0,1,0,0,1,1,1 model=teacher game_ms=10000",
            "BOT_TRAP name=Bot_A event=sprung trap=0 kind=reactor presses=1",
            "BOT_TRAP name=Bot_A t=10.20 event=bait trap=0 dist_self=3.50 dist_target=3.10 node=25",
            "BOT_CONFINED name=Bot_A t=10.40 sector=15 pos=0.89,-0.10,-1.50 wet=0 strikes=1 tabu=12.0 reach=0.00 node=380 goal=39",
            "BOT_MOVE name=Bot_A t=11.0 alive=10.0 wet=0.0 confined=1 traps=1 trap_baits=1",
            # Life 3: BGJ saber guard-break / flank-swing bonus (+0.40*2 + 0.15*2 = +1.10)
            "BOT_RED_STATE name=Bot_A t=20.0000 life=3 game_ms=20000 mono_ns=4 hp=100 shields=100 weapons=0x400 weapon=10 energy=0 power=0 rails=0 thermal=0 seqcharges=0 kills=0 deaths=1 target=1 dead=0",
            "BOT_TACTICS_V3 name=Bot_A t=20.5000 seq=4 life=3 f=100,100,200,450,0,0,20000,10,10,0,1,1,0,0,1,1,0,0,0,20000,20000,1,0,0 logits=-1024,1024,1024,-1024,-1024,-1024,-1024,1024 act=0,1,1,0,0,0,0,1 teacher=0,1,1,0,0,0,0,1 model=teacher game_ms=20500",
            "BOT_MOVE name=Bot_A t=21.5 alive=10.0 wet=0.0 saber_flank_swings=2 saber_guard_waits=2",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bespin_bgj.log"
            p.write_text(log_text, encoding="utf-8")

            # Single-row attribution (credit_halflife=0.0 default)
            rows = extract_rows_from_logs([p])
            self.assertEqual(len(rows), 4)
            # Row 0 (t=1.5): untouched with halflife=0; Row 1 (t=2.0): -4.5 pit death, NOT double-charged on respawn!
            self.assertAlmostEqual(rows[0]["reward"], 0.0, places=4)
            self.assertAlmostEqual(rows[1]["reward"], -4.5, places=4)
            # Row 2 (t=10.0): reactor sprung (+1.00) + bait (+0.50) - confined (0.75) = +0.75
            self.assertAlmostEqual(rows[2]["reward"], 0.75, places=4)
            # Row 3 (t=20.5): saber_flank_swings=2 (+0.80) + saber_guard_waits=2 (+0.30) = +1.10
            self.assertAlmostEqual(rows[3]["reward"], 1.10, places=4)

            # Temporal credit propagation (credit_halflife=0.5s): row 0 (0.5s before row 1) gets 0.5 * -4.5 = -2.25;
            # life boundary prevents leaking into life 2 or life 3.
            rows_hl = extract_rows_from_logs([p], credit_halflife=0.5)
            self.assertAlmostEqual(rows_hl[0]["reward"], -2.25, places=4)
            self.assertAlmostEqual(rows_hl[1]["reward"], -4.5, places=4)
            self.assertAlmostEqual(rows_hl[2]["reward"], 0.75, places=4)
            self.assertAlmostEqual(rows_hl[3]["reward"], 1.10, places=4)

    @unittest.skipUnless(HAS_TORCH, "PyTorch required for GPU/CPU MLP training test")
    def test_v3_per_head_teacher_anchor_and_class_balancing(self):
        rng = random.Random(20261129)
        rows = []
        # Create an imbalanced Head 0 dataset (90% pickup act=1, 10% close high-reward fight act=0)
        for i in range(400):
            close_duel = (i % 10 == 0)
            dist = rng.randint(500, 1500) if close_duel else rng.randint(2500, 9000)
            hp = rng.randint(80, 100) if close_duel else rng.randint(20, 75)
            heavy = 1 if close_duel else rng.randint(0, 1)
            x = [
                hp, 50, 200, dist, 0, 0, 1200, 9 if heavy else 2, 3, 60,
                0, 1, 0, 0, 1, 3,
                0, 0, 0, 20000, 20000, 1, 0, heavy,
            ]
            # Deliberately test class balancing & low Head-0 teacher anchor against an overly-pickup-biased teacher
            act0 = 0 if close_duel else 1
            tch0 = 1  # biased v143-like teacher always says pickup=1
            rew = 3.0 if close_duel else 0.0
            act = [act0, 0, 1, 0, 0, 1, 0, 1 if i % 20 == 0 else 0]
            tch = [tch0, 0, 1, 0, 0, 1, 0, 1 if i % 20 == 0 else 0]
            rows.append({"x": x, "act": act, "teacher": tch, "mask": [1] * V3_NUM_HEADS, "reward": rew})

        model, metrics = train_tactics_v3(
            rows,
            epochs=160,
            lr=2e-2,
            teacher_anchor=0.4,
            head_teacher_anchors={"pickup_vs_fight": 0.05},
            head_class_balance={"pickup_vs_fight": 0.8, "force_sight_upkeep": 0.5},
            max_pos_weight=4.0,
            seed=99,
        )
        self.assertIsInstance(model, TacticsV3Model)
        self.assertAlmostEqual(metrics["head_teacher_anchors"]["pickup_vs_fight"], 0.05, places=4)
        self.assertAlmostEqual(metrics["head_teacher_anchors"]["trap_bait_bias"], 0.4, places=4)
        self.assertGreater(metrics["class_weights"]["pickup_vs_fight"]["neg_w"], 2.0)
        self.assertGreater(metrics["class_weights"]["force_sight_upkeep"]["pos_w"], 2.0)
        # Head 0 should recover the minority fight class cleanly instead of collapsing to 1.0 pickup
        h0 = metrics["heads"]["pickup_vs_fight"]
        self.assertGreaterEqual(h0["vs_action"], 0.90)
        self.assertLess(h0["duel_pred_pos_rate"], 0.95)
        self.assertGreaterEqual(metrics["min_quant_sign_agreement"], 0.99)

        # Invalid head names or out-of-range anchor values must be rejected cleanly
        with self.assertRaises(ValueError):
            train_tactics_v3(rows[:10], epochs=5, head_teacher_anchors={"nonexistent_head": 0.2})
        with self.assertRaises(ValueError):
            train_tactics_v3(rows[:10], epochs=5, head_class_balance={0: 1.5})

    @unittest.skipUnless(HAS_TORCH, "PyTorch required for GPU/CPU MLP training test")
    def test_train_quantize_and_cli_roundtrip(self):
        rng = random.Random(42)
        rows = []
        for _ in range(240):
            hp = rng.randint(10, 100)
            dist = rng.randint(100, 3000)
            mana = rng.randint(0, 200)
            carry = rng.randint(0, 1)
            x = [hp, 50, mana, dist, 0, 0, rng.randint(100, 2000), 2, 2, 50, 0, 1, carry, 0, 1, 4]
            # Separable synthetic tactical signals across all 4 heads
            y0 = 1 if hp < 50 else 0
            y1 = 1 if dist < 1200 else 0
            y2 = 1 if mana > 100 else 0
            y3 = 1 if carry == 1 else 0
            rows.append({"x": x, "act": [y0, y1, y2, y3], "teacher": [y0, y1, y2, y3], "mask": [1, 1, 1, 1], "reward": 2.0})

        model, metrics = train_tactics_v2(rows, epochs=120, lr=2e-2, seed=123)
        for hname in HEAD_NAMES:
            self.assertGreaterEqual(metrics["heads"][hname]["vs_action"], 0.90)
            self.assertGreaterEqual(metrics["quant_sign_agreement"][hname], 0.98)

        with tempfile.TemporaryDirectory() as tmp:
            w1 = Path(tmp) / "v2.weights"
            w2 = Path(tmp) / "v2_surg.weights"
            sha = model.save(w1)
            loaded = TacticsV2Model.load(w1, expected_sha256=sha)
            self.assertEqual(loaded, model)
            self.assertEqual(cli_main(["inspect", str(w1)]), 0)
            self.assertEqual(cli_main(["surgery", str(w1), "--out", str(w2), "--head", "0", "--bias-delta", "128"]), 0)
            self.assertTrue(w2.is_file())
            self.assertIsInstance(load_model(w2), TacticsV2Model)

    @unittest.skipUnless(HAS_TORCH, "PyTorch required for GPU/CPU MLP training test")
    def test_v3_train_quantize_and_cli_roundtrip(self):
        rng = random.Random(31415)
        rows = []
        for _ in range(360):
            hp = rng.randint(10, 100)
            dist = rng.randint(100, 3000)
            mana = rng.randint(0, 200)
            carry = rng.randint(0, 1)
            grounded = rng.randint(0, 1)
            inc_def = rng.randint(0, 4)
            trap_d = rng.randint(500, 18000)
            etrap_d = rng.randint(500, 18000)
            sight = rng.randint(0, 1)
            unseen = rng.randint(0, 10000)
            heavy = rng.randint(0, 1)
            vz = rng.randint(-1500, 1500)
            x = [
                hp, 50, mana, dist, 0, 0, rng.randint(100, 2000), 6 if heavy else 2, 3, 50,
                0, 1, carry, 0, grounded, 4,
                vz, 0, inc_def, trap_d, etrap_d, sight, unseen, heavy,
            ]
            y = [
                1 if hp < 50 else 0,
                1 if dist < 1200 else 0,
                1 if mana > 100 else 0,
                1 if carry == 1 else 0,
                1 if (inc_def >= 2 and heavy == 0) else 0,
                1 if (grounded == 0 and heavy == 1) else 0,
                1 if (trap_d < 6000 and etrap_d < 6000) else 0,
                1 if (sight == 0 and unseen > 3000) else 0,
            ]
            rows.append({"x": x, "act": y, "teacher": y, "mask": [1] * V3_NUM_HEADS, "reward": 2.0})

        model, metrics = train_tactics_v3(rows, epochs=180, lr=2e-2, seed=77)
        self.assertIsInstance(model, TacticsV3Model)
        self.assertEqual(metrics["version"], 3)
        for hname in V3_HEAD_NAMES:
            self.assertGreaterEqual(metrics["heads"][hname]["vs_action"], 0.90)
            self.assertGreaterEqual(metrics["quant_sign_agreement"][hname], 0.99)
        self.assertGreaterEqual(metrics["min_quant_sign_agreement"], 0.99)

        with tempfile.TemporaryDirectory() as tmp:
            w1 = Path(tmp) / "v3.txt"
            w2 = Path(tmp) / "v3_surg.txt"
            meta = Path(tmp) / "v3_meta.json"
            logp = Path(tmp) / "train.log"
            log_lines = [
                "BOT_RED_STATE name=Bot_A t=0.5000 life=1 game_ms=500 mono_ns=1 hp=100 shields=50 weapons=0x444 weapon=6 energy=100 power=50 rails=0 thermal=0 seqcharges=0 kills=0 deaths=0 target=1 dead=0",
            ]
            for i, r in enumerate(rows[:40]):
                f_csv = ",".join(map(str, r["x"]))
                a_csv = ",".join(map(str, r["act"]))
                l_csv = ",".join("1024" if v else "-1024" for v in r["act"])
                log_lines.append(
                    f"BOT_TACTICS_V3 name=Bot_A t={1.0 + i * 0.25:.4f} seq={i+1} life=1 "
                    f"f={f_csv} logits={l_csv} act={a_csv} teacher={a_csv} model=teacher game_ms={1000 + i * 250}"
                )
            logp.write_text("\n".join(log_lines) + "\n", encoding="utf-8")

            self.assertEqual(
                cli_main(["train", "--logs", str(logp), "--out", str(w1), "--meta-out", str(meta), "--epochs", "40"]),
                0,
            )
            self.assertTrue(w1.is_file())
            self.assertTrue(meta.is_file())
            meta_json = json.loads(meta.read_text(encoding="utf-8"))
            self.assertEqual(meta_json["version"], 3)
            self.assertIsInstance(load_model(w1), TacticsV3Model)

            self.assertEqual(cli_main(["inspect", str(w1)]), 0)
            self.assertEqual(
                cli_main([
                    "surgery", str(w1), "--out", str(w2),
                    "--head", "5", "--bias-delta", "256", "--ablate-feature", "unseen_ms",
                ]),
                0,
            )
            edited = load_model(w2)
            self.assertIsInstance(edited, TacticsV3Model)
            self.assertEqual(edited.b2[5], load_model(w1).b2[5] + 256)

    def test_quantize_mlp_v3_no_h_clip_saturation(self):
        # Verify large layer-1 float weights do not saturate H_CLIP and preserve exact signs
        rng = random.Random(99)
        centers = [0.0] * V3_IN_DIM
        scales = [100.0] * V3_IN_DIM
        w1_f = [[rng.uniform(-4.0, 4.0) for _ in range(V3_IN_DIM)] for _ in range(V3_HID_DIM)]
        b1_f = [rng.uniform(-2.0, 2.0) for _ in range(V3_HID_DIM)]
        w2_f = [[rng.uniform(-2.0, 2.0) for _ in range(V3_HID_DIM)] for _ in range(V3_NUM_HEADS)]
        b2_f = [rng.uniform(-1.0, 1.0) for _ in range(V3_NUM_HEADS)]

        q = quantize_mlp_v3(centers, scales, w1_f, b1_f, w2_f, b2_f)
        agree = 0
        total = 0
        for _ in range(100):
            x = [rng.randint(-200, 200) for _ in range(V3_IN_DIM)]
            zf = [max(-2.0, min(2.0, int((v * 1024) / 100) / 1024.0)) for v in x]
            hf = [max(0.0, b + sum(w * zv for w, zv in zip(row, zf))) for b, row in zip(b1_f, w1_f)]
            of = [b + sum(w * hv for w, hv in zip(row, hf)) for b, row in zip(b2_f, w2_f)]
            qp = q.predict(x)
            for m in range(V3_NUM_HEADS):
                total += 1
                if qp[m] == (1 if of[m] >= 0.0 else 0):
                    agree += 1
        self.assertGreaterEqual(agree / total, 0.99)

    def test_shipped_gen2_weights_decode_and_match_sha(self):
        weights_path = REPO_ROOT / "bots/models/red_tactics_v2_gen2.weights"
        expected = "9558fbf0b7d78f48dc4b59060206e3369bd83e47cfdc64fb0d55dc3e6669d986"
        model = TacticsV2Model.load(weights_path, expected_sha256=expected)
        info = inspect_model(model)
        self.assertEqual(info["sha256"], expected)
        self.assertEqual(info["active_hidden_units"], HID_DIM)

    def test_shipped_v3_elite_weights_decode_sha_and_c_parity(self):
        weights_path = REPO_ROOT / "bots/weights/red_tactics_v3_elite.txt"
        expected = "d718fdb4147e6bf30da0e5b70a12560f4865d6f338062da1802e70fba218d4f8"
        model = load_model(weights_path, expected_sha256=expected)
        self.assertIsInstance(model, TacticsV3Model)
        info = inspect_model(model)
        self.assertEqual(info["format"], "RED_TACTICS_V3")
        self.assertEqual(info["sha256"], expected)
        self.assertEqual(info["active_hidden_units"], V3_HID_DIM)

        if shutil.which("cc") and NATIVE_TACTICS_INC.is_file():
            rng = random.Random(143)
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                c_src = tmp / "parity_elite.c"
                exe = tmp / "parity_elite"
                c_src.write_text(
                    '#define RED_TACTICS_V2_TEST\n'
                    '#include "red_tactics_v2.inc"\n'
                    'int main(int argc, char **argv) {\n'
                    '    RedTacticsV3 net; char digest[65]; int x[RED_V3_IN]; int64_t out[RED_V3_HEADS];\n'
                    '    if (argc != 3 || !RedV3_Load(argv[1], argv[2], &net, digest)) return 2;\n'
                    '    while (scanf("%d", &x[0]) == 1) {\n'
                    '        for (int i = 1; i < net.nin; ++i) if (scanf("%d", &x[i]) != 1) return 3;\n'
                    '        RedV3_Forward(&net, x, out);\n'
                    '        for (int m = 0; m < net.nheads; ++m) printf("%s%" PRId64, m ? " " : "", out[m]);\n'
                    '        putchar(\'\\n\');\n'
                    '    }\n'
                    '    return 0;\n'
                    '}\n',
                    encoding="utf-8",
                )
                subprocess.run(
                    ["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-I", str(NATIVE_DIR), str(c_src), "-lcrypto", "-o", str(exe)],
                    check=True,
                )
                obs = [
                    [0] * V3_IN_DIM,
                    list(model.center),
                    [100, 50, 200, 1200, 0, 100, 1500, 9, 3, 80, 0, 1, 0, 0, 0, 3, -500, 0, 2, 2000, 1500, 0, 4000, 1],
                    [40, 0, 150, 800, 100, 200, 20000, 2, 6, 40, 0, 1, 1, 0, 1, 5, 0, 0, 3, 20000, 20000, 1, 0, 0],
                ] + [[rng.randint(-10000, 20000) for _ in range(V3_IN_DIM)] for _ in range(200)]
                inp = "".join(" ".join(map(str, x)) + "\n" for x in obs)
                res = subprocess.run([str(exe), str(weights_path), expected], input=inp, text=True, capture_output=True, check=True)
                c_rows = [[int(tok) for tok in line.split()] for line in res.stdout.strip().splitlines()]
                self.assertEqual([model.forward_logits(x) for x in obs], c_rows)

    @unittest.skipUnless(shutil.which("cc") and NATIVE_TACTICS_INC.is_file(), "C compiler and native/red_tactics_v2.inc required")
    def test_c_vs_python_bit_exact_parity_v2(self):
        rng = random.Random(20261128)
        model = TacticsV2Model(
            center=[rng.randint(-1000, 5000) for _ in range(IN_DIM)],
            scale=[rng.randint(1, 2000) for _ in range(IN_DIM)],
            b1=[rng.randint(-B_CLIP, B_CLIP) for _ in range(HID_DIM)],
            w1=[[rng.randint(-W_CLIP, W_CLIP) for _ in range(IN_DIM)] for _ in range(HID_DIM)],
            b2=[rng.randint(-B_CLIP, B_CLIP) for _ in range(NUM_HEADS)],
            w2=[[rng.randint(-W_CLIP, W_CLIP) for _ in range(HID_DIM)] for _ in range(NUM_HEADS)],
        )
        raw = model.encode()
        digest = model.sha256()

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            c_src = tmp / "parity_v2.c"
            exe = tmp / "parity_v2"
            wpath = tmp / "v2.weights"
            c_src.write_text(
                '#define RED_TACTICS_V2_TEST\n'
                '#include "red_tactics_v2.inc"\n'
                'int main(int argc, char **argv) {\n'
                '    RedTacticsV2 net; char digest[65]; int x[RED_V2_IN]; int64_t out[RED_V2_HEADS];\n'
                '    if (argc != 3 || !RedV2_Load(argv[1], argv[2], &net, digest)) return 2;\n'
                '    while (scanf("%d", &x[0]) == 1) {\n'
                '        for (int i = 1; i < RED_V2_IN; ++i) if (scanf("%d", &x[i]) != 1) return 3;\n'
                '        RedV2_Forward(&net, x, out);\n'
                '        printf("%" PRId64 " %" PRId64 " %" PRId64 " %" PRId64 "\\n", out[0], out[1], out[2], out[3]);\n'
                '    }\n'
                '    return 0;\n'
                '}\n',
                encoding="utf-8",
            )
            subprocess.run(
                ["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-I", str(NATIVE_DIR), str(c_src), "-lcrypto", "-o", str(exe)],
                check=True,
            )
            wpath.write_bytes(raw)
            observations = [
                [0] * IN_DIM,
                list(model.center),
                [2147483647] * IN_DIM,
                [-2147483648] * IN_DIM,
            ] + [[rng.randint(-10000, 20000) for _ in range(IN_DIM)] for _ in range(200)]
            inp = "".join(" ".join(map(str, x)) + "\n" for x in observations)
            res = subprocess.run([str(exe), str(wpath), digest], input=inp, text=True, capture_output=True, check=True)
            c_rows = [[int(tok) for tok in line.split()] for line in res.stdout.strip().splitlines()]
            py_rows = [model.forward_logits(x) for x in observations]
            self.assertEqual(py_rows, c_rows)

    @unittest.skipUnless(shutil.which("cc") and NATIVE_TACTICS_INC.is_file(), "C compiler and native/red_tactics_v2.inc required")
    def test_c_vs_python_bit_exact_parity_v3(self):
        rng = random.Random(20261129)
        model = self._sample_v3_model(seed=20261129)
        raw = model.encode()
        digest = model.sha256()

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            c_src = tmp / "parity_v3.c"
            exe = tmp / "parity_v3"
            wpath = tmp / "v3.txt"
            c_src.write_text(
                '#define RED_TACTICS_V2_TEST\n'
                '#include "red_tactics_v2.inc"\n'
                'int main(int argc, char **argv) {\n'
                '    RedTacticsV3 net; char digest[65]; int x[RED_V3_IN]; int64_t out[RED_V3_HEADS];\n'
                '    if (argc != 3 || !RedV3_Load(argv[1], argv[2], &net, digest)) return 2;\n'
                '    while (scanf("%d", &x[0]) == 1) {\n'
                '        for (int i = 1; i < net.nin; ++i) if (scanf("%d", &x[i]) != 1) return 3;\n'
                '        RedV3_Forward(&net, x, out);\n'
                '        for (int m = 0; m < net.nheads; ++m) printf("%s%" PRId64, m ? " " : "", out[m]);\n'
                '        putchar(\'\\n\');\n'
                '    }\n'
                '    return 0;\n'
                '}\n',
                encoding="utf-8",
            )
            subprocess.run(
                ["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-I", str(NATIVE_DIR), str(c_src), "-lcrypto", "-o", str(exe)],
                check=True,
            )
            wpath.write_bytes(raw)
            observations = [
                [0] * V3_IN_DIM,
                list(model.center),
                [2147483647] * V3_IN_DIM,
                [-2147483648] * V3_IN_DIM,
            ] + [[rng.randint(-10000, 20000) for _ in range(V3_IN_DIM)] for _ in range(300)]
            inp = "".join(" ".join(map(str, x)) + "\n" for x in observations)
            res = subprocess.run([str(exe), str(wpath), digest], input=inp, text=True, capture_output=True, check=True)
            c_rows = [[int(tok) for tok in line.split()] for line in res.stdout.strip().splitlines()]
            py_rows = [model.forward_logits(x) for x in observations]
            self.assertEqual(py_rows, c_rows)

            # Verify RedV3_Load also loads V2 weights bit-for-bit
            v2_model = self._sample_model()
            v2_raw = v2_model.encode()
            wpath.write_bytes(v2_raw)
            v2_obs = [[0] * IN_DIM, list(v2_model.center)] + [
                [rng.randint(-10000, 20000) for _ in range(IN_DIM)] for _ in range(50)
            ]
            v2_inp = "".join(" ".join(map(str, x)) + "\n" for x in v2_obs)
            res2 = subprocess.run([str(exe), str(wpath), v2_model.sha256()], input=v2_inp, text=True, capture_output=True, check=True)
            c_rows2 = [[int(tok) for tok in line.split()] for line in res2.stdout.strip().splitlines()]
            self.assertEqual([v2_model.forward_logits(x) for x in v2_obs], c_rows2)

            # Verify corrupt / wrong-SHA / oversized payloads rejected
            self.assertEqual(subprocess.run([str(exe), str(wpath), "0" * 64]).returncode, 2)
            for bad in (
                raw + b" 0",
                raw + b"\x00",
                raw[:-16],
                raw.replace(b"RED_TACTICS_V3 24 32 8", b"RED_TACTICS_V3 24 32 7", 1),
                b"x" * (V3_MAX_BYTES + 1),
            ):
                wpath.write_bytes(bad)
                self.assertEqual(subprocess.run([str(exe), str(wpath), hashlib.sha256(bad).hexdigest()]).returncode, 2)


if __name__ == "__main__":
    unittest.main()
