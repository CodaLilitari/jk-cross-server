# `RED_TACTICS_V2`: GPU-Trained Multi-Head Tactical Neural Policy

> **Status at 0.7.5.** `RED_TACTICS_V3` (24 inputs, 32 hidden units, 8 heads) succeeded this model in [Candidate v143](CANDIDATE_V143.md) and ships as `bots/weights/red_tactics_v3_elite.txt`. `--tactics-model` on the JKWeb launchers mounts a V2 or V3 weights file.

`RED_TACTICS_V2` extends the single-head 9-feature `RED_NEURAL_V1` pickup network (`native/red_policy.inc`) to a deterministic **16 → 24 ReLU → 4-head** fixed-point integer MLP trained with PyTorch CUDA on an RTX 5070 Ti while keeping `RED_NEURAL_V1` 100% intact and backwards-compatible.

## Architecture & Exact Fixed-Point Integer ABI

Implemented identically in [`native/red_tactics_v2.inc`](../native/red_tactics_v2.inc) and [`bots/brain_v2.py`](../bots/brain_v2.py):

- **Format**: ASCII `RED_TACTICS_V2 16 24 4`, SHA-256 verified over the exact bounded bytes (`<= 32,768` B) parsed at startup via `ADJOIN_TACTICS_MODEL` and `ADJOIN_TACTICS_MODEL_SHA256`.
- **16 Signed Integer Inputs**: `health`, `shields`, `mana`, `enemy_dist_mm`, `enemy_dz_mm`, `enemy_closing_mms`, `item_dist_mm`, `weapon`, `enemy_weapon`, `ammo`, `saber_only`, `force_enabled`, `carrying_flag`, `wet`, `grounded`, `route_nodes`.
- **Arithmetic**:
  - `z[j] = clamp(trunc((x[j] - center[j]) * 1024 / scale[j]), -2048, 2048)`
  - `h[k] = clamp(trunc((b1[k] + sum_j w1[k][j] * z[j]) / 1024), 0, 32768)`
  - `out[m] = b2[m] + sum_k w2[m][k] * h[k]` (`int64_t`; action bit = `out[m] >= 0`)
- **4 Tactical Heads**:
  - **Head 0 (`pickup_vs_fight`)**: chooses whether to pursue a valid supply objective (`1`) or engage the visible opponent (`0`) when `ADJOIN_RED_MODEL` is not overriding it.
  - **Head 1 (`saber_aggression`)**: modulates melee close-in spacing (`0.13` aggressive pressure vs `0.24` cautious spacing).
  - **Head 2 (`force_offense_bias`)**: gates offensive Force casting (`1` = proactive offense vs `0` = preserve 65-mana reserve for Heal/Absorb/Jump).
  - **Head 3 (`carrier_evade_sprint`)**: chooses whether a CTF flag carrier sprints directly home (`1`) or turns to duel a close pursuer within `1.25` units (`0`).
- **Bit-Exact C ↔ Python Parity**: verified by [`native/tests/test_red_tactics_v2.py`](../native/tests/test_red_tactics_v2.py), compiling `native/red_tactics_v2.inc` with `-std=gnu11 -Wall -Wextra -Werror` and asserting exact 64-bit logit equality across 404 vectors (including `INT32_MAX`, `INT32_MIN`, and random stress inputs) plus SHA-256/corruption rejection.

## Training, Weight Surgery & CLI (`bots/brain_v2.py`)

`bots/brain_v2.py` trains the shared 16→24 ReLU trunk and 4 heads jointly on PyTorch CUDA (`torch 2.15.0+cu132`, `NVIDIA GeForce RTX 5070 Ti`) using **Advantage-Weighted Regression (AWR)** over same-life outcomes (`+3` kill, `-3` death, `-0.02` damage taken, `+1` acquired weapon) anchored with a configurable teacher imitation fraction, using exact integer standardization centers/scales during training so float-to-integer quantization sign agreement reaches `0.999–1.000`.

```sh
# Train from BOT_TACTICS_V2 (+ legacy BOT_DUEL) match logs on GPU
python3 -m bots.brain_v2 train --logs /path/to/matches --epochs 500 --teacher-anchor 0.15 --out v2.weights

# Inspect per-head feature attributions (|W2 @ W1|) and sparsity
python3 -m bots.brain_v2 inspect bots/models/red_tactics_v2_gen2.weights

# Deterministic weight surgery (bias shift, head scaling, or feature ablation)
python3 -m bots.brain_v2 surgery bots/models/red_tactics_v2_gen2.weights --head 0 --bias-delta -1800000 --out surg.weights
```

## Measured Results (`bots/models/red_tactics_v2_gen2.weights`)

Frozen weights artifact checked into [`bots/models/red_tactics_v2_gen2.weights`](../bots/models/red_tactics_v2_gen2.weights) (`2,558` B ASCII integers, SHA-256 `9558fbf0b7d78f48dc4b59060206e3369bd83e47cfdc64fb0d55dc3e6669d986`).

1. **Gen-1 GPU Training (`dc9fb098…`)**: `23,124` live combat rows (`13,622` 4-head `BOT_TACTICS_V2` + `9,502` `BOT_DUEL` across C3 CTF, BGJ FF/NF sabers, and Nar Drill NF guns), `quant_sign_agreement = 1.0000` on all 4 heads.
2. **Off-Policy Weight-Surgery Exploration (`16/16` verified `rate 0` matches)**:
   - `Surg-Fight` (Head 0 bias `-1.8M`, blindly fight-first) lost to `v142` baseline on Nar Drill NF guns: **`1W–4L–3D` (`5–12` kills, `-7`)**.
   - `Surg-Saber` (Head 1 bias `+2.0M`, blindly close-in saber) lost to `v142` baseline on BGJ FF sabers: **`1W–3L–4D` (`16–21` kills, `-5`)**.
   - Both negative rollouts supplied concrete off-teacher failure counterexamples for Gen-2 AWR training.
3. **Gen-2 GPU AWR Training (`9558fbf0…`, RTX 5070 Ti)**: `29,115` total live combat rows (`18,290` full 4-head rows), `500` epochs, final loss `0.03207`, `quant_sign_agreement = {pickup_vs_fight: 0.999, saber_aggression: 1.0, force_offense_bias: 1.0, carrier_evade_sprint: 1.0}`.
4. **Matched Head-to-Head Qualification (`--tactics-side alternate --swap-join-order`)**:

| Cell | Pace / Duration | Verified | Model Loaded | W–L–D (Gen-2 vs `v142`) | Kills (Gen-2 vs Base) | Deaths (Gen-2 vs Base) |
| --- | --- | ---: | ---: | :---: | :---: | :---: |
| **Nar Drill NF Guns (screen)** | `rate 0`, 90 s × 8 | `8/8` | `8/8` | **`5–1–2`** | **`14 vs 4` (`+10`)** | `5 vs 15` |
| **BGJ FF Sabers (screen)** | `rate 0`, 180 s × 8 | `8/8` | `8/8` | `2–2–4` | `23 vs 25` (`-2`) | `33 vs 26` |
| **Nar Drill NF Guns (1× qual)** | `rate 1`, 75 s × 4 | `4/4` | `4/4` | **`2–1–1`** | **`5 vs 3` (`+2`)** | `3 vs 5` |

All 4 real-time `1×` matches verified clocks at `0.9965–1.0000×` (`wall=86.69–87.06s`), with Gen-2 winning on both seats (`dark` 2–0, `light` 1–0). Pooled across all 12 matched Nar Drill NF guns games (`rate 0` + `1×`), `RED_TACTICS_V2` Gen-2 went **`7W–2L–3D` (`19–7` kills, `+12`)** against the `v142` baseline.
