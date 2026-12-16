"""GPU-trained multi-head fixed-point tactical neural policy (RED_TACTICS_V2 & RED_TACTICS_V3).

Supports both backwards-compatible V2 and expanded elite V3 architectures:
- RED_TACTICS_V2 (16 -> 24 ReLU -> 4 heads, MAX_BYTES=32768):
    Head 0: pickup_vs_fight       (1 = pursue pickup, 0 = engage enemy)
    Head 1: saber_aggression      (1 = close-in aggressive/heavy, 0 = evasive spacing)
    Head 2: force_offense_bias    (1 = proactive offensive Force, 0 = conserve mana)
    Head 3: carrier_evade_sprint  (1 = sprint home with CTF flag, 0 = duel pursuer)
- RED_TACTICS_V3 (24 -> 32 ReLU -> 8 heads, MAX_BYTES=65536):
    Heads 0..3: same as V2
    Head 4: defensive_saber_block (1 = raise saber guard vs incoming deflectable fire)
    Head 5: midair_fire_commit    (1 = commit mid-air/falling heavy/beam shots)
    Head 6: trap_bait_bias        (1 = arm/bait armed lightning ramp traps)
    Head 7: force_sight_upkeep    (1 = proactively maintain Force Seeing)
- Training: PyTorch (CUDA on RTX 5070 Ti when available, deterministic CPU fallback)
  with Advantage-Weighted Regression (AWR) over same-life match outcomes plus a
  configurable teacher imitation anchor and L2 regularization.
- Deployment: Deterministic signed 64-bit integer quantization matching
  native/red_tactics_v2.inc bit-for-bit, SHA-256 verified at load time.
- Interpretability & Weight Surgery: inspect per-head feature sensitivity and apply
  audited bias/scale/ablation edits without retraining.
"""
from __future__ import annotations

import argparse
from bisect import bisect_left
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
from typing import ClassVar, Iterable, Sequence, TypeVar

# Shared fixed-point quantization constants (bit-exact with native/red_tactics_v2.inc)
Q_SCALE = 1024
Z_CLIP = 2048
H_CLIP = 32768
W_CLIP = 16384
B_CLIP = 33554432

# RED_TACTICS_V2 constants (preserved for 100% backwards compatibility)
IN_DIM = 16
HID_DIM = 24
NUM_HEADS = 4
MAX_BYTES = 32768

FEATURES: tuple[str, ...] = (
    "health",
    "shields",
    "mana",
    "enemy_dist_mm",
    "enemy_dz_mm",
    "enemy_closing_mms",
    "item_dist_mm",
    "weapon",
    "enemy_weapon",
    "ammo",
    "saber_only",
    "force_enabled",
    "carrying_flag",
    "wet",
    "grounded",
    "route_nodes",
)

HEAD_NAMES: tuple[str, ...] = (
    "pickup_vs_fight",
    "saber_aggression",
    "force_offense_bias",
    "carrier_evade_sprint",
)

# RED_TACTICS_V3 constants
V3_IN_DIM = 24
V3_HID_DIM = 32
V3_NUM_HEADS = 8
V3_MAX_BYTES = 65536

V3_FEATURES: tuple[str, ...] = FEATURES + (
    "self_vz_mms",
    "enemy_vz_mms",
    "incoming_deflectable",
    "trap_armed_dist_mm",
    "enemy_trap_dist_mm",
    "sight_active",
    "unseen_ms",
    "has_heavy_gun",
)

V3_HEAD_NAMES: tuple[str, ...] = HEAD_NAMES + (
    "defensive_saber_block",
    "midair_fire_commit",
    "trap_bait_bias",
    "force_sight_upkeep",
)

# Heavy weapons in JKDF2 inventory bin IDs (Rail=7, Concussion=9, matching native/red_tactics_v2.inc)
_HEAVY_GUN_BINS = frozenset((7, 9))

_TACTICS_V2_LINE = re.compile(
    r"BOT_TACTICS_V2\s+name=(\S+)\s+t=([0-9.]+)\s+seq=(\d+)\s+life=(\d+)\s+"
    r"f=([-\d,]+)\s+logits=([-\d,]+)\s+act=([01,]+)\s+teacher=([01,]+)\s+model=(\S+)"
)
_TACTICS_V3_LINE = re.compile(
    r"BOT_TACTICS_V3\s+name=(\S+)\s+t=([0-9.]+)\s+seq=(\d+)\s+life=(\d+)\s+"
    r"f=([-\d,]+)\s+logits=([-\d,]+)\s+act=([01,]+)\s+teacher=([01,]+)\s+model=(\S+)"
)
_RED_STATE_LINE = re.compile(
    r"BOT_RED_STATE\s+name=(\S+)\s+t=([0-9.]+)\s+life=(\d+)\s+.*?hp=(\d+)\s+shields=(\d+)\s+"
    r"weapons=0x([0-9a-fA-F]+)\s+.*?kills=(\d+)\s+deaths=(\d+)\s+.*?dead=([01])"
)
_DUEL_LINE = re.compile(
    r"BOT_DUEL\s+name=(\S+)\s+t=([0-9.]+)\s+seq=(\d+)\s+life=(\d+)\s+target=(-?\d+)\s+item=(-?\d+)\s+"
    r"f=([-\d,]+)\s+teacher=([01])\s+selected=([01])\s+applied=([01])\s+owner=(\S+)\s+model=(\S+)"
)
_BOT_MOVE_LINE = re.compile(r"BOT_MOVE\s+name=(\S+)\s+t=([0-9.]+)\s+(.*)")
_BOT_TRAP_LINE = re.compile(r"BOT_TRAP\s+name=(\S+)\s+(.*)")
_BOT_CONFINED_LINE = re.compile(r"BOT_CONFINED\s+name=(\S+)\s+t=([0-9.]+)\s+(.*)")
_KV_RE = re.compile(r"([a-zA-Z0-9_]+)=([^\s]+)")

TModel = TypeVar("TModel", bound="_BaseTacticsModel")


def _c_trunc_div(a: int, b: int) -> int:
    """Exact C99 integer division truncating toward zero."""
    if b == 0:
        raise ZeroDivisionError("Scale must be non-zero")
    q = abs(a) // abs(b)
    return -q if (a < 0) ^ (b < 0) else q


@dataclass
class _BaseTacticsModel:
    center: list[int]
    scale: list[int]
    b1: list[int]
    w1: list[list[int]]
    b2: list[int]
    w2: list[list[int]]

    FORMAT_HEADER: ClassVar[str]
    VERSION: ClassVar[int]
    IN_DIM: ClassVar[int]
    HID_DIM: ClassVar[int]
    NUM_HEADS: ClassVar[int]
    MAX_BYTES: ClassVar[int]
    FEATURE_NAMES: ClassVar[tuple[str, ...]]
    HEAD_NAMES: ClassVar[tuple[str, ...]]

    def validate(self) -> None:
        if len(self.center) != self.IN_DIM or len(self.scale) != self.IN_DIM:
            raise ValueError(f"Expected {self.IN_DIM} centers/scales")
        if len(self.b1) != self.HID_DIM or len(self.w1) != self.HID_DIM:
            raise ValueError(f"Expected {self.HID_DIM} hidden units")
        if len(self.b2) != self.NUM_HEADS or len(self.w2) != self.NUM_HEADS:
            raise ValueError(f"Expected {self.NUM_HEADS} heads")
        for c in self.center:
            if not (-1073741824 <= int(c) <= 1073741824):
                raise ValueError(f"center out of range: {c}")
        for s in self.scale:
            if not (1 <= int(s) <= 1073741824):
                raise ValueError(f"scale out of range: {s}")
        for b, row in zip(self.b1, self.w1):
            if not (-B_CLIP <= int(b) <= B_CLIP) or len(row) != self.IN_DIM:
                raise ValueError("Invalid hidden layer row")
            for w in row:
                if not (-W_CLIP <= int(w) <= W_CLIP):
                    raise ValueError(f"w1 out of range: {w}")
        for b, row in zip(self.b2, self.w2):
            if not (-B_CLIP <= int(b) <= B_CLIP) or len(row) != self.HID_DIM:
                raise ValueError("Invalid head layer row")
            for w in row:
                if not (-W_CLIP <= int(w) <= W_CLIP):
                    raise ValueError(f"w2 out of range: {w}")

    def forward_logits(self, x: Sequence[int]) -> list[int]:
        if len(x) != self.IN_DIM:
            raise ValueError(f"Expected {self.IN_DIM} features, got {len(x)}")
        z = [
            max(-Z_CLIP, min(Z_CLIP, _c_trunc_div((int(v) - c) * Q_SCALE, s)))
            for v, c, s in zip(x, self.center, self.scale)
        ]
        h = []
        for b, row in zip(self.b1, self.w1):
            acc = b
            for w, zv in zip(row, z):
                acc += w * zv
            act = _c_trunc_div(acc, Q_SCALE)
            h.append(0 if act < 0 else H_CLIP if act > H_CLIP else act)
        out = []
        for b, row in zip(self.b2, self.w2):
            acc = b
            for w, hv in zip(row, h):
                acc += w * hv
            out.append(acc)
        return out

    def predict(self, x: Sequence[int]) -> list[int]:
        return [1 if v >= 0 else 0 for v in self.forward_logits(x)]

    def encode(self) -> bytes:
        self.validate()
        lines = [
            f"{self.FORMAT_HEADER} {self.IN_DIM} {self.HID_DIM} {self.NUM_HEADS}",
            " ".join(str(int(v)) for v in self.center),
            " ".join(str(int(v)) for v in self.scale),
        ]
        for b, row in zip(self.b1, self.w1):
            lines.append(" ".join(str(int(v)) for v in (b, *row)))
        for b, row in zip(self.b2, self.w2):
            lines.append(" ".join(str(int(v)) for v in (b, *row)))
        raw = ("\n".join(lines) + "\n").encode("ascii")
        if len(raw) > self.MAX_BYTES:
            raise ValueError(f"Encoded {self.FORMAT_HEADER} exceeds {self.MAX_BYTES} bytes ({len(raw)})")
        return raw

    def sha256(self) -> str:
        return hashlib.sha256(self.encode()).hexdigest()

    def save(self, path: Path) -> str:
        raw = self.encode()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    @classmethod
    def decode(cls: type[TModel], raw: bytes) -> TModel:
        if not raw or len(raw) > cls.MAX_BYTES or b"\x00" in raw:
            raise ValueError(f"Invalid {cls.FORMAT_HEADER} buffer")
        tokens = raw.decode("ascii").split()
        if not tokens or tokens[0] != cls.FORMAT_HEADER:
            raise ValueError(f"Missing {cls.FORMAT_HEADER} header")
        idx = 1

        def take(n: int) -> list[int]:
            nonlocal idx
            if idx + n > len(tokens):
                raise ValueError(f"Truncated {cls.FORMAT_HEADER} weights")
            vals = [int(t) for t in tokens[idx : idx + n]]
            idx += n
            return vals

        nin, nhid, nheads = take(3)
        if (nin, nhid, nheads) != (cls.IN_DIM, cls.HID_DIM, cls.NUM_HEADS):
            raise ValueError(f"Unexpected dimensions {(nin, nhid, nheads)}")
        center = take(cls.IN_DIM)
        scale = take(cls.IN_DIM)
        b1, w1 = [], []
        for _ in range(cls.HID_DIM):
            row = take(1 + cls.IN_DIM)
            b1.append(row[0])
            w1.append(row[1:])
        b2, w2 = [], []
        for _ in range(cls.NUM_HEADS):
            row = take(1 + cls.HID_DIM)
            b2.append(row[0])
            w2.append(row[1:])
        if idx != len(tokens):
            raise ValueError(f"Trailing tokens in {cls.FORMAT_HEADER} weights")
        model = cls(center=center, scale=scale, b1=b1, w1=w1, b2=b2, w2=w2)
        model.validate()
        return model

    @classmethod
    def load(cls: type[TModel], path: Path, expected_sha256: str | None = None) -> TModel:
        raw = Path(path).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if expected_sha256 is not None and digest != expected_sha256:
            raise ValueError(f"SHA-256 mismatch: {digest} != {expected_sha256}")
        return cls.decode(raw)


@dataclass
class TacticsV2Model(_BaseTacticsModel):
    FORMAT_HEADER: ClassVar[str] = "RED_TACTICS_V2"
    VERSION: ClassVar[int] = 2
    IN_DIM: ClassVar[int] = IN_DIM
    HID_DIM: ClassVar[int] = HID_DIM
    NUM_HEADS: ClassVar[int] = NUM_HEADS
    MAX_BYTES: ClassVar[int] = MAX_BYTES
    FEATURE_NAMES: ClassVar[tuple[str, ...]] = FEATURES
    HEAD_NAMES: ClassVar[tuple[str, ...]] = HEAD_NAMES


@dataclass
class TacticsV3Model(_BaseTacticsModel):
    FORMAT_HEADER: ClassVar[str] = "RED_TACTICS_V3"
    VERSION: ClassVar[int] = 3
    IN_DIM: ClassVar[int] = V3_IN_DIM
    HID_DIM: ClassVar[int] = V3_HID_DIM
    NUM_HEADS: ClassVar[int] = V3_NUM_HEADS
    MAX_BYTES: ClassVar[int] = V3_MAX_BYTES
    FEATURE_NAMES: ClassVar[tuple[str, ...]] = V3_FEATURES
    HEAD_NAMES: ClassVar[tuple[str, ...]] = V3_HEAD_NAMES


def decode_model(raw: bytes) -> TacticsV2Model | TacticsV3Model:
    """Auto-detect and decode either RED_TACTICS_V2 or RED_TACTICS_V3 weights."""
    if not raw or len(raw) > V3_MAX_BYTES or b"\x00" in raw:
        raise ValueError("Invalid RED_TACTICS buffer")
    head = raw.lstrip()[:20].decode("ascii", errors="strict").split(None, 1)[0]
    if head == TacticsV2Model.FORMAT_HEADER:
        return TacticsV2Model.decode(raw)
    if head == TacticsV3Model.FORMAT_HEADER:
        return TacticsV3Model.decode(raw)
    raise ValueError(f"Unsupported RED_TACTICS header: {head!r}")


def load_model(path: Path, expected_sha256: str | None = None) -> TacticsV2Model | TacticsV3Model:
    """Auto-detect and load either RED_TACTICS_V2 or RED_TACTICS_V3 weights from disk."""
    raw = Path(path).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError(f"SHA-256 mismatch: {digest} != {expected_sha256}")
    return decode_model(raw)


def inspect_model(model: TacticsV2Model | TacticsV3Model) -> dict:
    """Compute per-head linear sensitivity |W2 @ W1| and sparsity diagnostics."""
    in_dim = model.IN_DIM
    hid_dim = model.HID_DIM
    num_heads = model.NUM_HEADS
    feat_names = model.FEATURE_NAMES
    head_names = model.HEAD_NAMES
    top_k = 6 if model.VERSION == 2 else 8

    active_hidden = [k for k in range(hid_dim) if any(w != 0 for w in model.w1[k]) or model.b1[k] != 0]
    heads = {}
    for m, name in enumerate(head_names):
        attr = [0.0] * in_dim
        for k in range(hid_dim):
            w2mk = model.w2[m][k]
            if w2mk == 0:
                continue
            for j in range(in_dim):
                attr[j] += abs(w2mk * model.w1[k][j]) / float(Q_SCALE * Q_SCALE)
        ranked = sorted(
            [(feat_names[j], round(attr[j], 4)) for j in range(in_dim)],
            key=lambda kv: kv[1],
            reverse=True,
        )
        heads[name] = {
            "head_index": m,
            "bias": model.b2[m],
            "w2_l1": sum(abs(v) for v in model.w2[m]),
            "top_features": ranked[:top_k],
        }
    return {
        "format": model.FORMAT_HEADER,
        "version": model.VERSION,
        "sha256": model.sha256(),
        "in_dim": in_dim,
        "hid_dim": hid_dim,
        "num_heads": num_heads,
        "active_hidden_units": len(active_hidden),
        "heads": heads,
    }


def apply_surgery(
    model: TModel,
    *,
    head: int | None = None,
    bias_delta: int = 0,
    head_scale: float = 1.0,
    ablate_features: Sequence[str] = (),
) -> TModel:
    """Deterministic weight surgery without retraining (supports V2 and V3)."""
    feat_names = model.FEATURE_NAMES
    hid_dim = model.HID_DIM
    num_heads = model.NUM_HEADS

    w1 = [list(r) for r in model.w1]
    b1 = list(model.b1)
    w2 = [list(r) for r in model.w2]
    b2 = list(model.b2)
    for fname in ablate_features:
        if fname not in feat_names:
            raise ValueError(f"Unknown feature {fname!r}")
        j = feat_names.index(fname)
        for k in range(hid_dim):
            w1[k][j] = 0
    if head is not None:
        if not (0 <= head < num_heads):
            raise ValueError(f"Invalid head index {head}")
        b2[head] = max(-B_CLIP, min(B_CLIP, int(round(b2[head] * head_scale)) + int(bias_delta)))
        w2[head] = [max(-W_CLIP, min(W_CLIP, int(round(v * head_scale)))) for v in w2[head]]
    edited = type(model)(
        center=list(model.center), scale=list(model.scale), b1=b1, w1=w1, b2=b2, w2=w2
    )
    edited.validate()
    return edited


def _embed_v2_to_v3_features(fv16: Sequence[int]) -> list[int]:
    """Embed a 16-feature V2 observation into the 24-feature V3 schema."""
    has_heavy = 1 if int(fv16[7]) in _HEAVY_GUN_BINS else 0
    return list(fv16) + [0, 0, 0, 20000, 20000, 0, 0, has_heavy]


def _parse_kv(tail: str) -> dict[str, str]:
    return {k: v for k, v in _KV_RE.findall(tail)}


def _safe_float(kv: dict[str, str], *keys: str) -> float:
    for k in keys:
        if k in kv:
            try:
                return float(kv[k])
            except ValueError:
                continue
    return 0.0


def _safe_int(kv: dict[str, str], *keys: str) -> int:
    for k in keys:
        if k in kv:
            try:
                return int(kv[k])
            except ValueError:
                continue
    return 0


def extract_rows_from_logs(
    log_paths: Iterable[Path],
    *,
    window: float = 5.0,
    include_legacy_duel: bool = True,
    version: int | None = None,
    credit_halflife: float = 0.0,
    pit_death_penalty: float = 4.5,
) -> list[dict]:
    """Parse BOT_TACTICS_V3, BOT_TACTICS_V2, and legacy BOT_DUEL rows with same-life outcomes.

    Same-life outcome rewards:
    - kills (+3.0), combat deaths (-3.0), pit/self-fall deaths (-pit_death_penalty, default -4.5),
      damage taken (-0.02/HP), weapon pickups (+1.0)
    - bonus/penalty shaping when logged in BOT_TRAP / BOT_CONFINED / BOT_MOVE:
      * trap springs (+0.75, +1.00 for reactor traps), trap baits (+0.50), trap hurt (-0.50)
      * confined/rim freezes (-0.75 per BOT_CONFINED, capped at -1.5 per BOT_MOVE window)
      * mid-air firing (+0.5/sec, capped at +1.5 per BOT_MOVE window)
      * defensive saber blocking (+0.6/sec + 0.25/draw, capped at +1.5 per BOT_MOVE window)
      * saber guard-break/flank swings (+0.40/flank_swing + 0.15/guard_wait, capped at +1.5 per BOT_MOVE window)
    - optional temporal credit propagation (``credit_halflife > 0``) discounting discrete same-life
      outcome rewards across preceding tactical frames within ``min(window, 2.5 * credit_halflife)``.

    When ``version`` is None, automatically returns V3 (24-feature / 8-head) rows if any
    ``BOT_TACTICS_V3`` line is present, and V2 (16-feature / 4-head) rows otherwise.
    """
    if version not in (None, 2, 3):
        raise ValueError(f"Unsupported version {version!r}; expected 2, 3, or None")
    if credit_halflife < 0.0:
        raise ValueError(f"credit_halflife must be >= 0.0, got {credit_halflife}")

    # Parse all files first so version=None can auto-detect V3 across a mixed log set.
    parsed_files: list[dict] = []
    saw_v3 = False

    for path in log_paths:
        text = Path(path).read_text(encoding="utf-8", errors="ignore")
        lines = text.splitlines()
        states: dict[str, list[tuple[float, int, int, int, int, int, int, int]]] = {}
        v3_events: dict[str, list[tuple[float, int, list[int], list[int], list[int]]]] = {}
        v2_events: dict[str, list[tuple[float, int, list[int], list[int], list[int]]]] = {}
        duel_events: dict[str, list[tuple[float, int, list[int], int, int]]] = {}
        trap_events: dict[str, list[tuple[float, int, str, str]]] = {}
        confined_events: dict[str, list[tuple[float, int]]] = {}
        move_events: dict[str, list[tuple[float, int, float, float, int, int, int, int, int, int]]] = {}
        last_ts_life: dict[str, tuple[float, int]] = {}

        for line in lines:
            ms = _RED_STATE_LINE.search(line)
            if ms:
                name, ts, life, hp, shields, weps, kills, deaths, dead = ms.groups()
                ts_f, life_i = float(ts), int(life)
                last_ts_life[name] = (ts_f, life_i)
                states.setdefault(name, []).append(
                    (ts_f, life_i, int(hp), int(shields), int(weps, 16), int(kills), int(deaths), int(dead))
                )
                continue

            mv3 = _TACTICS_V3_LINE.search(line)
            if mv3:
                name, ts, _seq, life, fstr, _lstr, astr, tstr, _mod = mv3.groups()
                fv = [int(v) for v in fstr.split(",")]
                av = [int(v) for v in astr.split(",")]
                tv = [int(v) for v in tstr.split(",")]
                if len(fv) == V3_IN_DIM and len(av) == V3_NUM_HEADS and len(tv) == V3_NUM_HEADS:
                    ts_f, life_i = float(ts), int(life)
                    last_ts_life[name] = (ts_f, life_i)
                    v3_events.setdefault(name, []).append((ts_f, life_i, fv, av, tv))
                    saw_v3 = True
                continue

            mv2 = _TACTICS_V2_LINE.search(line)
            if mv2:
                name, ts, _seq, life, fstr, _lstr, astr, tstr, _mod = mv2.groups()
                fv = [int(v) for v in fstr.split(",")]
                av = [int(v) for v in astr.split(",")]
                tv = [int(v) for v in tstr.split(",")]
                if len(fv) == IN_DIM and len(av) == NUM_HEADS and len(tv) == NUM_HEADS:
                    ts_f, life_i = float(ts), int(life)
                    last_ts_life[name] = (ts_f, life_i)
                    v2_events.setdefault(name, []).append((ts_f, life_i, fv, av, tv))
                continue

            if include_legacy_duel:
                md = _DUEL_LINE.search(line)
                if md:
                    name, ts, _seq, life, _tgt, _itm, fstr, teacher, _selected, applied, owner, _mod = md.groups()
                    f9 = [int(v) for v in fstr.split(",")]
                    if len(f9) == 9 and owner in ("engage", "fight", "supply"):
                        taken = 1 if (owner == "supply" and int(applied) == 1) else 0
                        # Embed 9-feature BOT_DUEL into 16-feature RED_TACTICS_V2 schema
                        fv16 = [
                            f9[0], f9[1], 100, f9[2], 0, 0, f9[3],
                            f9[4], 0, f9[5], 0, 0, 0, f9[7], 1, f9[8],
                        ]
                        ts_f, life_i = float(ts), int(life)
                        last_ts_life[name] = (ts_f, life_i)
                        duel_events.setdefault(name, []).append((ts_f, life_i, fv16, taken, int(teacher)))
                    continue

            mt = _BOT_TRAP_LINE.search(line)
            if mt:
                name, tail = mt.groups()
                kv = _parse_kv(tail)
                ev = kv.get("event", "")
                if ev in ("spring", "sprung", "arm", "armed", "bait", "hurt"):
                    if "t" in kv:
                        try:
                            ts_f = float(kv["t"])
                        except ValueError:
                            ts_f = last_ts_life.get(name, (0.0, 0))[0]
                    else:
                        ts_f = last_ts_life.get(name, (0.0, 0))[0]
                    life_i = _safe_int(kv, "life") if "life" in kv else last_ts_life.get(name, (0.0, 0))[1]
                    if life_i > 0:
                        trap_events.setdefault(name, []).append((ts_f, life_i, ev, kv.get("kind", "")))
                continue

            mc = _BOT_CONFINED_LINE.search(line)
            if mc:
                name, ts, tail = mc.groups()
                kv = _parse_kv(tail)
                ts_f = float(ts)
                life_i = _safe_int(kv, "life") if "life" in kv else last_ts_life.get(name, (0.0, 0))[1]
                if life_i > 0:
                    confined_events.setdefault(name, []).append((ts_f, life_i))
                continue

            mm = _BOT_MOVE_LINE.search(line)
            if mm:
                name, ts, tail = mm.groups()
                kv = _parse_kv(tail)
                ts_f = float(ts)
                air_fire = _safe_float(kv, "air_fire")
                block_sec = _safe_float(kv, "saber_block", "saber_block_sec", "saber_blocks")
                block_draws = _safe_int(kv, "saber_block_draws", "saber_blocks_drawn")
                traps_sprung = _safe_int(kv, "traps")
                trap_baits = _safe_int(kv, "trap_baits")
                confined = _safe_int(kv, "confined")
                saber_flank = _safe_int(kv, "saber_flank_swings", "saber_flank")
                saber_guard_waits = _safe_int(kv, "saber_guard_waits")
                if (
                    air_fire > 0.0
                    or block_sec > 0.0
                    or block_draws > 0
                    or traps_sprung > 0
                    or trap_baits > 0
                    or confined > 0
                    or saber_flank > 0
                    or saber_guard_waits > 0
                ):
                    life_i = _safe_int(kv, "life") if "life" in kv else last_ts_life.get(name, (0.0, 0))[1]
                    move_events.setdefault(name, []).append(
                        (
                            ts_f,
                            life_i,
                            air_fire,
                            block_sec,
                            block_draws,
                            traps_sprung,
                            trap_baits,
                            confined,
                            saber_flank,
                            saber_guard_waits,
                        )
                    )
                continue

        parsed_files.append({
            "states": states,
            "v3_events": v3_events,
            "v2_events": v2_events,
            "duel_events": duel_events,
            "trap_events": trap_events,
            "confined_events": confined_events,
            "move_events": move_events,
        })

    target_version = version if version is not None else (3 if saw_v3 else 2)
    rows: list[dict] = []

    for pf in parsed_files:
        states = pf["states"]
        trap_events = pf["trap_events"]
        confined_events = pf["confined_events"]
        move_events = pf["move_events"]

        def _attribute(name: str, evs: list[tuple], *, is_v3_row: bool = False) -> list[float]:
            pts = sorted(states.get(name, []), key=lambda p: p[0])
            rewards = [0.0] * len(evs)
            if not evs:
                return rewards
            times = [e[0] for e in evs]

            def _add_point_reward(pos: int, life_i: int, floor_t: float, delta: float) -> None:
                if delta == 0.0 or pos < 0:
                    return
                if credit_halflife <= 0.0:
                    rewards[pos] += delta
                    return
                t_anchor = times[pos]
                max_dt = min(window, 2.5 * credit_halflife)
                for i in range(pos, -1, -1):
                    if evs[i][1] != life_i or times[i] < floor_t:
                        break
                    dt = t_anchor - times[i]
                    if dt > max_dt:
                        break
                    rewards[i] += delta * (0.5 ** (dt / credit_halflife))

            # 1. Core same-life outcome rewards from BOT_RED_STATE (including SITH_SECTOR_FALLDEATH pit deaths)
            if pts:
                life_start = pts[0][0]
                precharged_deaths = 0
                pending_dead_ts: float | None = None
                for prev, curr in zip(pts, pts[1:]):
                    if curr[1] != prev[1] or curr[5] < prev[5] or curr[6] < prev[6]:
                        # Catch pit/delayed deaths whose death counter only incremented at respawn
                        if curr[1] != prev[1] and curr[6] > prev[6]:
                            dd_respawn = curr[6] - prev[6]
                            covered = min(dd_respawn, precharged_deaths)
                            uncovered = dd_respawn - covered
                            if uncovered > 0:
                                death_t = pending_dead_ts if pending_dead_ts is not None else prev[0]
                                floor_t = max(life_start, death_t - window)
                                pos = bisect_left(times, death_t) - 1
                                if pos >= 0 and times[pos] >= floor_t and evs[pos][1] == prev[1]:
                                    is_pit = prev[2] > 0 or (
                                        is_v3_row and evs[pos][2][14] == 0 and evs[pos][2][16] <= -3000
                                    )
                                    pen = pit_death_penalty if is_pit else 3.0
                                    _add_point_reward(pos, prev[1], floor_t, -pen * uncovered)
                        life_start = curr[0]
                        precharged_deaths = 0
                        pending_dead_ts = None
                        continue

                    dk = max(0, curr[5] - prev[5])
                    dd = max(0, curr[6] - prev[6])
                    dtaken = max(0, prev[2] - curr[2])
                    dead_edge = prev[7] == 0 and curr[7] == 1

                    # SITH_SECTOR_FALLDEATH sets dead=1 while hp>0 before deaths ticks on respawn
                    pit_fall_now = dead_edge and curr[2] > 0 and dd == 0 and precharged_deaths == 0
                    if dead_edge and dd == 0 and not pit_fall_now:
                        pending_dead_ts = curr[0]

                    eff_dd = 0
                    if dd > 0:
                        covered = min(dd, precharged_deaths)
                        precharged_deaths -= covered
                        eff_dd = dd - covered

                    attr_t = (
                        pending_dead_ts
                        if (eff_dd > 0 and pending_dead_ts is not None and dtaken == 0 and dk == 0)
                        else curr[0]
                    )
                    floor_t = max(life_start, attr_t - window)
                    pos = bisect_left(times, attr_t) - 1
                    if pos >= 0 and times[pos] >= floor_t and evs[pos][1] == curr[1]:
                        new_weps = (curr[4] & ~prev[4] & 0x7FE).bit_count() if (dd == 0 and not dead_edge) else 0
                        if dtaken > 0:
                            rewards[pos] -= 0.02 * dtaken
                        discrete_delta = 3.0 * dk + 1.0 * new_weps
                        if pit_fall_now:
                            discrete_delta -= pit_death_penalty
                        elif eff_dd > 0:
                            is_fall = curr[2] > 0 or (
                                is_v3_row and evs[pos][2][14] == 0 and evs[pos][2][16] <= -3000
                            )
                            discrete_delta -= (pit_death_penalty if is_fall else 3.0) * eff_dd
                        if discrete_delta != 0.0:
                            _add_point_reward(pos, curr[1], floor_t, discrete_delta)

                    if pit_fall_now:
                        precharged_deaths += 1
                        life_start = curr[0]
                    elif dd > 0:
                        pending_dead_ts = None
                        life_start = curr[0]

            # 2. Trap event bonuses/penalties from BOT_TRAP (exact timestamped or stream-aligned)
            traps_for_bot = sorted(trap_events.get(name, []), key=lambda t: t[0])
            for ts_f, life_i, ev_kind, trap_kind in traps_for_bot:
                pos = bisect_left(times, ts_f + 1e-6) - 1
                floor_t = ts_f - window
                if pos < 0 or times[pos] < floor_t:
                    continue
                if evs[pos][1] != life_i:
                    continue
                if ev_kind in ("spring", "sprung", "arm", "armed"):
                    delta = 1.00 if trap_kind == "reactor" else 0.75
                    _add_point_reward(pos, life_i, floor_t, delta)
                elif ev_kind == "bait":
                    _add_point_reward(pos, life_i, floor_t, 0.50)
                elif ev_kind == "hurt":
                    _add_point_reward(pos, life_i, floor_t, -0.50)

            # 2b. Confined / reactor-rim freeze penalties from BOT_CONFINED
            confined_for_bot = sorted(confined_events.get(name, []), key=lambda c: c[0])
            for ts_f, life_i in confined_for_bot:
                pos = bisect_left(times, ts_f + 1e-6) - 1
                floor_t = ts_f - window
                if pos < 0 or times[pos] < floor_t:
                    continue
                if evs[pos][1] != life_i:
                    continue
                _add_point_reward(pos, life_i, floor_t, -0.75)

            # 3. Periodic BOT_MOVE bonuses/penalties for air fire, saber block, guard-break swings, confined, traps
            moves_for_bot = sorted(move_events.get(name, []), key=lambda m: m[0])
            prev_move_t = 0.0
            for (
                ts_f,
                life_i,
                air_fire,
                block_sec,
                block_draws,
                traps_sprung,
                trap_baits,
                confined,
                saber_flank,
                saber_guard_waits,
            ) in moves_for_bot:
                lo_t = max(prev_move_t, ts_f - max(window, 10.5))
                hi_t = ts_f + 1e-6
                # Candidate indices in this BOT_MOVE interval belonging to the active life
                end_idx = bisect_left(times, hi_t)
                start_idx = bisect_left(times, lo_t)
                if life_i <= 0 and end_idx > 0:
                    life_i = evs[end_idx - 1][1]
                in_win = [i for i in range(start_idx, end_idx) if evs[i][1] == life_i]
                if not in_win:
                    prev_move_t = ts_f
                    continue

                if air_fire > 0.0:
                    bonus = min(1.5, 0.5 * air_fire)
                    # Prefer rows where bot was airborne (grounded==0) or committed air fire (head 5)
                    matched = [
                        i for i in in_win
                        if evs[i][2][14] == 0 or (is_v3_row and evs[i][3][5] == 1)
                    ]
                    targets = matched if matched else [in_win[-1]]
                    share = bonus / len(targets)
                    for i in targets:
                        rewards[i] += share

                if block_sec > 0.0 or block_draws > 0:
                    bonus = min(1.5, 0.6 * block_sec + 0.25 * block_draws)
                    matched = [
                        i for i in in_win
                        if is_v3_row and (evs[i][2][18] > 0 or evs[i][3][4] == 1)
                    ]
                    targets = matched if matched else [in_win[-1]]
                    share = bonus / len(targets)
                    for i in targets:
                        rewards[i] += share

                if saber_flank > 0 or saber_guard_waits > 0:
                    bonus = min(1.5, 0.40 * saber_flank + 0.15 * saber_guard_waits)
                    matched = [
                        i for i in in_win
                        if evs[i][2][7] == 10 or evs[i][2][10] == 1
                    ]
                    targets = matched if matched else [in_win[-1]]
                    share = bonus / len(targets)
                    for i in targets:
                        rewards[i] += share

                has_explicit_confined = any(lo_t <= c[0] <= hi_t for c in confined_for_bot)
                if not has_explicit_confined and confined > 0:
                    penalty = min(1.5, 0.75 * confined)
                    rewards[in_win[-1]] -= penalty

                # Only apply BOT_MOVE trap counts if no BOT_TRAP event was already logged in [lo_t, hi_t]
                has_explicit_trap = any(lo_t <= t[0] <= hi_t for t in traps_for_bot)
                if not has_explicit_trap and (traps_sprung > 0 or trap_baits > 0):
                    bonus = min(1.5, 0.75 * traps_sprung + 0.50 * trap_baits)
                    matched = [
                        i for i in in_win
                        if is_v3_row and (evs[i][2][19] < 8000 or evs[i][3][6] == 1)
                    ]
                    targets = matched if matched else [in_win[-1]]
                    share = bonus / len(targets)
                    for i in targets:
                        rewards[i] += share

                prev_move_t = ts_f

            return rewards

        if target_version == 3:
            for name, evs in pf["v3_events"].items():
                evs.sort(key=lambda e: e[0])
                rews = _attribute(name, evs, is_v3_row=True)
                for (_ts, _life, fv, av, tv), r in zip(evs, rews):
                    rows.append({
                        "x": fv,
                        "act": av,
                        "teacher": tv,
                        "mask": [1, 1, 1, 1, 1, 1, 1, 1],
                        "reward": r,
                    })
            for name, evs in pf["v2_events"].items():
                evs.sort(key=lambda e: e[0])
                rews = _attribute(name, evs, is_v3_row=False)
                for (_ts, _life, fv16, av, tv), r in zip(evs, rews):
                    rows.append({
                        "x": _embed_v2_to_v3_features(fv16),
                        "act": av + [0, 0, 0, 0],
                        "teacher": tv + [0, 0, 0, 0],
                        "mask": [1, 1, 1, 1, 0, 0, 0, 0],
                        "reward": r,
                    })
            for name, evs in pf["duel_events"].items():
                evs.sort(key=lambda e: e[0])
                rews = _attribute(name, evs, is_v3_row=False)
                for (_ts, _life, fv16, taken, teacher), r in zip(evs, rews):
                    rows.append({
                        "x": _embed_v2_to_v3_features(fv16),
                        "act": [taken, 0, 0, 0, 0, 0, 0, 0],
                        "teacher": [teacher, 0, 0, 0, 0, 0, 0, 0],
                        "mask": [1, 0, 0, 0, 0, 0, 0, 0],
                        "reward": r,
                    })
        else:
            for name, evs in pf["v2_events"].items():
                evs.sort(key=lambda e: e[0])
                rews = _attribute(name, evs, is_v3_row=False)
                for (_ts, _life, fv, av, tv), r in zip(evs, rews):
                    rows.append({"x": fv, "act": av, "teacher": tv, "mask": [1, 1, 1, 1], "reward": r})
            for name, evs in pf["v3_events"].items():
                evs.sort(key=lambda e: e[0])
                rews = _attribute(name, evs, is_v3_row=True)
                for (_ts, _life, fv24, av8, tv8), r in zip(evs, rews):
                    rows.append({
                        "x": fv24[:IN_DIM],
                        "act": av8[:NUM_HEADS],
                        "teacher": tv8[:NUM_HEADS],
                        "mask": [1, 1, 1, 1],
                        "reward": r,
                    })
            for name, evs in pf["duel_events"].items():
                evs.sort(key=lambda e: e[0])
                rews = _attribute(name, evs, is_v3_row=False)
                for (_ts, _life, fv, taken, teacher), r in zip(evs, rews):
                    rows.append({
                        "x": fv,
                        "act": [taken, 0, 0, 0],
                        "teacher": [teacher, 0, 0, 0],
                        "mask": [1, 0, 0, 0],
                        "reward": r,
                    })

    return rows


def _quantize_mlp(
    model_cls: type[TModel],
    centers: Sequence[float],
    scales: Sequence[float],
    w1_f: Sequence[Sequence[float]],
    b1_f: Sequence[float],
    w2_f: Sequence[Sequence[float]],
    b2_f: Sequence[float],
) -> TModel:
    """Quantize float MLP weights into exact overflow-free fixed-point integers."""
    c_int = [max(-1073741824, min(1073741824, int(round(v)))) for v in centers]
    s_int = [max(1, min(1073741824, int(round(v)))) for v in scales]

    # Layer 1 gain: h[k] = trunc((b1[k] + sum(w1[k][j] * z[j])) / Q_SCALE)
    # Since z == z_f * Q_SCALE with |z_f[j]| <= 2.0, bounding g1 by both weight/bias
    # limits and 30000 / max_h_bound guarantees h[k] never saturates H_CLIP (32768).
    max_w1 = max((abs(v) for row in w1_f for v in row), default=1e-6)
    max_b1 = max((abs(v) for v in b1_f), default=0.0)
    max_h_bound = max(
        (abs(b) + 2.0 * sum(abs(w) for w in row) for b, row in zip(b1_f, w1_f)),
        default=1.0,
    )
    g1 = min(
        14000.0 / max(max_w1, 1e-6),
        24000000.0 / max(max_b1 * Q_SCALE, 1.0),
        30000.0 / max(max_h_bound, 1e-6),
        1024.0,
    )

    w1_int = [[max(-W_CLIP, min(W_CLIP, int(round(v * g1)))) for v in row] for row in w1_f]
    b1_int = [max(-B_CLIP, min(B_CLIP, int(round(v * g1 * Q_SCALE)))) for v in b1_f]

    # Layer 2 gain per head: out[m] = b2[m] + sum(w2[m][k] * h[k])
    # Since h[k] ≈ g1 * h_f[k], setting w2 = g2 * w2_f and b2 = g2 * g1 * b2_f
    # (NO extra Q_SCALE!) produces out[m] ≈ g2 * g1 * out_f[m], preserving exact logit signs.
    w2_int: list[list[int]] = []
    b2_int: list[int] = []
    for m in range(model_cls.NUM_HEADS):
        mw = max((abs(v) for v in w2_f[m]), default=1e-6)
        mb = abs(b2_f[m])
        g2 = min(12000.0 / max(mw, 1e-6), 20000000.0 / max(mb * g1, 1.0))
        w2_int.append([max(-W_CLIP, min(W_CLIP, int(round(v * g2)))) for v in w2_f[m]])
        b2_int.append(max(-B_CLIP, min(B_CLIP, int(round(b2_f[m] * g2 * g1)))))

    model = model_cls(center=c_int, scale=s_int, b1=b1_int, w1=w1_int, b2=b2_int, w2=w2_int)
    model.validate()
    return model


def quantize_mlp(
    centers: Sequence[float],
    scales: Sequence[float],
    w1_f: Sequence[Sequence[float]],
    b1_f: Sequence[float],
    w2_f: Sequence[Sequence[float]],
    b2_f: Sequence[float],
) -> TacticsV2Model:
    """Quantize float MLP weights into exact overflow-free RED_TACTICS_V2 integers."""
    return _quantize_mlp(TacticsV2Model, centers, scales, w1_f, b1_f, w2_f, b2_f)


def quantize_mlp_v3(
    centers: Sequence[float],
    scales: Sequence[float],
    w1_f: Sequence[Sequence[float]],
    b1_f: Sequence[float],
    w2_f: Sequence[Sequence[float]],
    b2_f: Sequence[float],
) -> TacticsV3Model:
    """Quantize float MLP weights into exact overflow-free RED_TACTICS_V3 integers."""
    return _quantize_mlp(TacticsV3Model, centers, scales, w1_f, b1_f, w2_f, b2_f)


def _resolve_head_values(
    default: float,
    overrides: Sequence[float] | dict[int | str, float] | None,
    head_names: Sequence[str],
    *,
    lo: float = 0.0,
    hi: float = 1.0,
    param_name: str = "param",
) -> list[float]:
    """Resolve scalar default + optional per-head overrides (by index or head name)."""
    num_heads = len(head_names)
    if not (lo <= float(default) <= hi):
        raise ValueError(f"{param_name} default {default} out of [{lo}, {hi}]")
    vals = [float(default)] * num_heads
    if overrides is None:
        return vals
    if isinstance(overrides, dict):
        for raw_key, raw_val in overrides.items():
            if isinstance(raw_key, int):
                idx = raw_key
            elif isinstance(raw_key, str) and raw_key.isdigit():
                idx = int(raw_key)
            elif raw_key in head_names:
                idx = head_names.index(raw_key)
            else:
                raise ValueError(f"Unknown head {raw_key!r} for {param_name}")
            if not (0 <= idx < num_heads):
                raise ValueError(f"Head index {idx} out of range for {param_name}")
            v = float(raw_val)
            if not (lo <= v <= hi):
                raise ValueError(f"{param_name}[{idx}]={v} out of [{lo}, {hi}]")
            vals[idx] = v
        return vals
    if len(overrides) != num_heads:
        raise ValueError(f"Expected {num_heads} values for {param_name}, got {len(overrides)}")
    for idx, raw_val in enumerate(overrides):
        v = float(raw_val)
        if not (lo <= v <= hi):
            raise ValueError(f"{param_name}[{idx}]={v} out of [{lo}, {hi}]")
        vals[idx] = v
    return vals


def _parse_head_override_args(pairs: Sequence[str]) -> dict[str, float] | None:
    if not pairs:
        return None
    out: dict[str, float] = {}
    for item in pairs:
        key, sep, val = item.partition("=")
        if not sep or not key.strip():
            raise ValueError(f"Expected HEAD=VALUE override, got {item!r}")
        out[key.strip()] = float(val.strip())
    return out


def _train_tactics(
    model_cls: type[TModel],
    rows: Sequence[dict],
    *,
    epochs: int = 300,
    lr: float = 1e-2,
    l2: float = 1e-3,
    temperature: float = 1.5,
    max_weight: float = 8.0,
    teacher_anchor: float = 0.25,
    head_teacher_anchors: Sequence[float] | dict[int | str, float] | None = None,
    class_balance: float = 0.0,
    head_class_balance: Sequence[float] | dict[int | str, float] | None = None,
    max_pos_weight: float = 4.0,
    seed: int = 20261128,
    device: str | None = None,
) -> tuple[TModel, dict]:
    """Train a multi-head tactical MLP on GPU (PyTorch CUDA) with AWR and exact integer normalization."""
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    if not rows:
        raise ValueError(f"Cannot train {model_cls.FORMAT_HEADER} on empty dataset")
    if max_pos_weight < 1.0:
        raise ValueError(f"max_pos_weight must be >= 1.0, got {max_pos_weight}")
    if device is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"

    in_dim = model_cls.IN_DIM
    hid_dim = model_cls.HID_DIM
    num_heads = model_cls.NUM_HEADS
    head_names = model_cls.HEAD_NAMES

    anchors = _resolve_head_values(
        teacher_anchor, head_teacher_anchors, head_names, lo=0.0, hi=1.0, param_name="teacher_anchor"
    )
    balances = _resolve_head_values(
        class_balance, head_class_balance, head_names, lo=0.0, hi=1.0, param_name="class_balance"
    )

    torch.manual_seed(seed)
    if device.startswith("cuda"):
        torch.cuda.manual_seed_all(seed)

    x_int = torch.tensor([r["x"] for r in rows], dtype=torch.int64, device=device)
    if x_int.shape[1] != in_dim:
        raise ValueError(f"Expected {in_dim} features for {model_cls.FORMAT_HEADER}, got {x_int.shape[1]}")
    x_raw = x_int.to(torch.float32)
    act = torch.tensor([r["act"] for r in rows], dtype=torch.float32, device=device)
    teacher = torch.tensor([r["teacher"] for r in rows], dtype=torch.float32, device=device)
    mask = torch.tensor([r["mask"] for r in rows], dtype=torch.float32, device=device)
    rew = torch.tensor([float(r.get("reward", 0.0)) for r in rows], dtype=torch.float32, device=device)
    if act.shape[1] != num_heads or teacher.shape[1] != num_heads or mask.shape[1] != num_heads:
        raise ValueError(f"Expected {num_heads} heads for {model_cls.FORMAT_HEADER}")

    # Normalize using the exact C99 truncating integer formula so float training and
    # signed fixed-point integer inference see bit-identical normalized inputs.
    centers_i = torch.round(x_raw.mean(dim=0)).clamp(-1073741824.0, 1073741824.0).to(torch.int64)
    scales_i = torch.round(x_raw.std(dim=0, unbiased=False)).clamp(1.0, 1073741824.0).to(torch.int64)
    z_int = torch.div((x_int - centers_i) * Q_SCALE, scales_i, rounding_mode="trunc").clamp(-Z_CLIP, Z_CLIP)
    z = z_int.to(torch.float32) / float(Q_SCALE)

    # Advantage-weighted regression weights per sample (baseline = mean reward)
    adv = rew - rew.mean()
    awr_w = torch.exp(torch.clamp(adv / temperature, math.log(0.15), math.log(max_weight)))
    awr_w = awr_w / awr_w.mean().clamp_min(1e-6)

    net = nn.Sequential(nn.Linear(in_dim, hid_dim), nn.ReLU(), nn.Linear(hid_dim, num_heads)).to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=l2)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, epochs), eta_min=lr * 0.1)

    head_counts = mask.sum(dim=0)
    active_heads = (head_counts > 0).to(torch.float32)
    denom_heads = active_heads.sum().clamp_min(1.0)
    safe_counts = head_counts.clamp_min(1.0)

    anchor_t = torch.tensor(anchors, dtype=torch.float32, device=device).unsqueeze(0)
    act_cw = torch.ones_like(act)
    tch_cw = torch.ones_like(teacher)
    applied_class_weights: dict[str, dict[str, float]] = {}
    for m, hname in enumerate(head_names):
        alpha = balances[m]
        hm = mask[:, m] > 0.5
        if alpha <= 0.0 or not bool(hm.any()):
            applied_class_weights[hname] = {"alpha": round(alpha, 4), "pos_w": 1.0, "neg_w": 1.0}
            continue
        for target_tensor, cw_tensor, record in ((act, act_cw, True), (teacher, tch_cw, False)):
            p = float(target_tensor[hm, m].mean().item())
            p_clamped = max(1e-3, min(1.0 - 1e-3, p))
            w_pos = max(1.0 / max_pos_weight, min(max_pos_weight, (0.5 / p_clamped) ** alpha))
            w_neg = max(1.0 / max_pos_weight, min(max_pos_weight, (0.5 / (1.0 - p_clamped)) ** alpha))
            mean_w = p * w_pos + (1.0 - p) * w_neg
            if mean_w > 1e-6:
                w_pos /= mean_w
                w_neg /= mean_w
            cw_tensor[:, m] = torch.where(target_tensor[:, m] > 0.5, w_pos, w_neg)
            if record:
                applied_class_weights[hname] = {
                    "alpha": round(alpha, 4),
                    "pos_w": round(w_pos, 4),
                    "neg_w": round(w_neg, 4),
                }

    total_loss = torch.tensor(0.0, device=device)
    for _ in range(epochs):
        opt.zero_grad(set_to_none=True)
        logits = net(z)
        bce_act = F.binary_cross_entropy_with_logits(logits, act, reduction="none") * act_cw
        bce_tch = F.binary_cross_entropy_with_logits(logits, teacher, reduction="none") * tch_cw
        per_elem = (1.0 - anchor_t) * (awr_w.unsqueeze(1) * bce_act) + anchor_t * bce_tch
        loss = (per_elem * mask).sum(dim=0) / safe_counts
        total_loss = (loss * active_heads).sum() / denom_heads
        total_loss.backward()
        opt.step()
        sched.step()

    with torch.no_grad():
        logits = net(z)
        float_pred = (logits >= 0).to(torch.float32)
        in_duel = x_int[:, 3] < 20000
        per_head_acc = {}
        for m, hname in enumerate(head_names):
            hm = mask[:, m] > 0.5
            dm = hm & in_duel
            if bool(hm.any()):
                entry = {
                    "rows": int(hm.sum().item()),
                    "vs_action": round(float((float_pred[hm, m] == act[hm, m]).float().mean().item()), 4),
                    "vs_teacher": round(float((float_pred[hm, m] == teacher[hm, m]).float().mean().item()), 4),
                    "act_pos_rate": round(float(act[hm, m].mean().item()), 4),
                    "teacher_pos_rate": round(float(teacher[hm, m].mean().item()), 4),
                    "pred_pos_rate": round(float(float_pred[hm, m].mean().item()), 4),
                    "duel_rows": int(dm.sum().item()),
                    "duel_act_pos_rate": round(float(act[dm, m].mean().item()), 4) if bool(dm.any()) else None,
                    "duel_teacher_pos_rate": round(float(teacher[dm, m].mean().item()), 4) if bool(dm.any()) else None,
                    "duel_pred_pos_rate": round(float(float_pred[dm, m].mean().item()), 4) if bool(dm.any()) else None,
                }
                per_head_acc[hname] = entry
            else:
                per_head_acc[hname] = {
                    "rows": 0,
                    "vs_action": None,
                    "vs_teacher": None,
                    "act_pos_rate": None,
                    "teacher_pos_rate": None,
                    "pred_pos_rate": None,
                    "duel_rows": 0,
                    "duel_act_pos_rate": None,
                    "duel_teacher_pos_rate": None,
                    "duel_pred_pos_rate": None,
                }

        lin1, _, lin2 = net
        w1_f = lin1.weight.detach().cpu().tolist()
        b1_f = lin1.bias.detach().cpu().tolist()
        w2_f = lin2.weight.detach().cpu().tolist()
        b2_f = lin2.bias.detach().cpu().tolist()
        c_list = centers_i.detach().cpu().tolist()
        s_list = scales_i.detach().cpu().tolist()

    qmodel = _quantize_mlp(model_cls, c_list, s_list, w1_f, b1_f, w2_f, b2_f)

    # Measure exact quantization fidelity on up to 2000 evenly spaced rows across the dataset
    n_total = len(rows)
    sample_n = min(n_total, 2000)
    if sample_n == n_total:
        sample_indices = list(range(n_total))
    else:
        sample_indices = [int(i * (n_total - 1) / (sample_n - 1)) for i in range(sample_n)]
    float_cpu = float_pred[sample_indices].cpu().tolist()
    agree = [0] * num_heads
    for idx_pos, row_idx in enumerate(sample_indices):
        qp = qmodel.predict(rows[row_idx]["x"])
        for m in range(num_heads):
            if qp[m] == int(float_cpu[idx_pos][m]):
                agree[m] += 1
    quant_fidelity = {
        head_names[m]: round(agree[m] / sample_n, 4) for m in range(num_heads)
    }

    metrics = {
        "format": model_cls.FORMAT_HEADER,
        "version": model_cls.VERSION,
        "device": device,
        "cuda_name": torch.cuda.get_device_name(0) if device.startswith("cuda") and torch.cuda.is_available() else None,
        "rows": n_total,
        "epochs": epochs,
        "final_loss": round(float(total_loss.item()), 5),
        "reward_mean": round(float(rew.mean().item()), 4),
        "reward_std": round(float(rew.std(unbiased=False).item()), 4),
        "head_teacher_anchors": {head_names[m]: round(anchors[m], 4) for m in range(num_heads)},
        "class_weights": applied_class_weights,
        "heads": per_head_acc,
        "quant_sign_agreement": quant_fidelity,
        "min_quant_sign_agreement": min(quant_fidelity.values()),
        "sha256": qmodel.sha256(),
    }
    return qmodel, metrics


def train_tactics_v2(
    rows: Sequence[dict],
    *,
    epochs: int = 300,
    lr: float = 1e-2,
    l2: float = 1e-3,
    temperature: float = 1.5,
    max_weight: float = 8.0,
    teacher_anchor: float = 0.25,
    head_teacher_anchors: Sequence[float] | dict[int | str, float] | None = None,
    class_balance: float = 0.0,
    head_class_balance: Sequence[float] | dict[int | str, float] | None = None,
    max_pos_weight: float = 4.0,
    seed: int = 20261128,
    device: str | None = None,
) -> tuple[TacticsV2Model, dict]:
    """Train the 16->24->4 multi-head tactical MLP on GPU (PyTorch CUDA) with AWR."""
    return _train_tactics(
        TacticsV2Model,
        rows,
        epochs=epochs,
        lr=lr,
        l2=l2,
        temperature=temperature,
        max_weight=max_weight,
        teacher_anchor=teacher_anchor,
        head_teacher_anchors=head_teacher_anchors,
        class_balance=class_balance,
        head_class_balance=head_class_balance,
        max_pos_weight=max_pos_weight,
        seed=seed,
        device=device,
    )


def train_tactics_v3(
    rows: Sequence[dict],
    *,
    epochs: int = 400,
    lr: float = 1e-2,
    l2: float = 1e-3,
    temperature: float = 1.5,
    max_weight: float = 8.0,
    teacher_anchor: float = 0.25,
    head_teacher_anchors: Sequence[float] | dict[int | str, float] | None = None,
    class_balance: float = 0.0,
    head_class_balance: Sequence[float] | dict[int | str, float] | None = None,
    max_pos_weight: float = 4.0,
    seed: int = 20261128,
    device: str | None = None,
) -> tuple[TacticsV3Model, dict]:
    """Train the 24->32->8 multi-head tactical MLP on GPU (PyTorch CUDA) with AWR."""
    return _train_tactics(
        TacticsV3Model,
        rows,
        epochs=epochs,
        lr=lr,
        l2=l2,
        temperature=temperature,
        max_weight=max_weight,
        teacher_anchor=teacher_anchor,
        head_teacher_anchors=head_teacher_anchors,
        class_balance=class_balance,
        head_class_balance=head_class_balance,
        max_pos_weight=max_pos_weight,
        seed=seed,
        device=device,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RED_TACTICS_V2/V3 multi-head GPU trainer & weight surgery CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_train = sub.add_parser("train", help="Train RED_TACTICS_V2/V3 from match logs on GPU/CPU")
    p_train.add_argument("--logs", nargs="+", type=Path, required=True)
    p_train.add_argument("--out", type=Path, required=True)
    p_train.add_argument("--meta-out", type=Path, default=None, help="Optional JSON path to write training metrics & inspection")
    p_train.add_argument("--version", type=int, choices=(2, 3), default=3, help="Policy schema version (2 or 3, default 3)")
    p_train.add_argument("--epochs", type=int, default=300)
    p_train.add_argument("--lr", type=float, default=1e-2)
    p_train.add_argument("--l2", type=float, default=1e-3)
    p_train.add_argument("--temperature", type=float, default=1.5)
    p_train.add_argument("--max-weight", type=float, default=8.0)
    p_train.add_argument("--teacher-anchor", type=float, default=0.25)
    p_train.add_argument("--head-teacher-anchor", action="append", default=[], help="Per-head override HEAD=VAL (index or name)")
    p_train.add_argument("--class-balance", type=float, default=0.0, help="Global class balancing strength in [0, 1]")
    p_train.add_argument("--head-class-balance", action="append", default=[], help="Per-head class balancing override HEAD=VAL")
    p_train.add_argument("--max-pos-weight", type=float, default=4.0, help="Cap on class balancing weight multiplier")
    p_train.add_argument("--credit-halflife", type=float, default=0.0, help="Optional temporal reward credit half-life in seconds")
    p_train.add_argument("--pit-death-penalty", type=float, default=4.5, help="Penalty for pit/self-fall deaths")
    p_train.add_argument("--seed", type=int, default=20261128)
    p_train.add_argument("--device", default=None)
    p_train.add_argument("--no-legacy-duel", action="store_true")

    p_insp = sub.add_parser("inspect", help="Inspect RED_TACTICS_V2/V3 weights and feature attributions (auto-detected)")
    p_insp.add_argument("weights", type=Path)

    p_surg = sub.add_parser("surgery", help="Apply deterministic weight surgery to a RED_TACTICS_V2/V3 file (auto-detected)")
    p_surg.add_argument("weights", type=Path)
    p_surg.add_argument("--out", type=Path, required=True)
    p_surg.add_argument("--head", type=int, default=None)
    p_surg.add_argument("--bias-delta", type=int, default=0)
    p_surg.add_argument("--head-scale", type=float, default=1.0)
    p_surg.add_argument("--ablate-feature", action="append", default=[])

    args = parser.parse_args(argv)
    if args.cmd == "train":
        expanded: list[Path] = []
        for p in args.logs:
            if p.is_dir():
                expanded.extend(sorted(p.rglob("*.log")))
            else:
                expanded.append(p)
        rows = extract_rows_from_logs(
            expanded,
            include_legacy_duel=not args.no_legacy_duel,
            version=args.version,
            credit_halflife=args.credit_halflife,
            pit_death_penalty=args.pit_death_penalty,
        )
        trainer = train_tactics_v3 if args.version == 3 else train_tactics_v2
        model, metrics = trainer(
            rows,
            epochs=args.epochs,
            lr=args.lr,
            l2=args.l2,
            temperature=args.temperature,
            max_weight=args.max_weight,
            teacher_anchor=args.teacher_anchor,
            head_teacher_anchors=_parse_head_override_args(args.head_teacher_anchor),
            class_balance=args.class_balance,
            head_class_balance=_parse_head_override_args(args.head_class_balance),
            max_pos_weight=args.max_pos_weight,
            seed=args.seed,
            device=args.device,
        )
        digest = model.save(args.out)
        payload = {"weights": str(args.out), "sha256": digest, **metrics}
        if args.meta_out is not None:
            args.meta_out.parent.mkdir(parents=True, exist_ok=True)
            args.meta_out.write_text(
                json.dumps({**payload, "inspect": inspect_model(model)}, indent=2) + "\n",
                encoding="utf-8",
            )
        print(json.dumps(payload, indent=2))
        return 0
    if args.cmd == "inspect":
        model = load_model(args.weights)
        print(json.dumps(inspect_model(model), indent=2))
        return 0
    if args.cmd == "surgery":
        model = load_model(args.weights)
        edited = apply_surgery(
            model,
            head=args.head,
            bias_delta=args.bias_delta,
            head_scale=args.head_scale,
            ablate_features=args.ablate_feature,
        )
        digest = edited.save(args.out)
        print(json.dumps({"weights": str(args.out), "sha256": digest, **inspect_model(edited)}, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
