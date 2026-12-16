#!/usr/bin/env python3
"""Self-contained unit tests for v168 SBX locomotion, 4-seam architecture,
3D ceiling safety, anti-jump-spam, physics-exact soft-landing Force Jump tap,
ceiling-aware under-bridge void recovery, 80-mana void reserve, immediate
MHALTTAP -> MFLIP void chaining, active void drain shutoff, blast-safe Dark Side
Force Destruction (Bin 33), turn-bounded runway, pit jump-out, Speed hysteresis,
v167 pitch-leveling, Academy Dual, Dual Saber attack variety, situational
Standing Hook Kicks, and strict !Bot_SbxActive() vanilla invariance.

Supports both patch-mode (extracting jkBotSbx.h, jkBotSbx.inc, jkBotSbxLoco.inc
from web_bots/candidate/unified-v168.patch & native/candidate/bot-competitive-v168.patch)
and `--source PATH` against checked-out OpenJKDF2 source trees.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
WASM_PATCH = REPO / "web_bots/candidate/unified-v168.patch"
NATIVE_PATCH = REPO / "native/candidate/bot-competitive-v168.patch"

C_HARNESS = r"""
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

#define JKBOTSBX_PURE 1
#include "AI/jkBotSbx.h"

static int near_f(float a, float b, float eps) {
    return fabsf(a - b) <= eps;
}

typedef struct SimDropResult {
    int taps;
    int stage1Count;
    int stage2Count;
    int stage3Count;
    int relaunches;
    float touchdownVn;
    float touchdownDmg;
    float manaLeft;
    float firstTapFloor;
    float minReleaseFloor;
} SimDropResult;

/* Exact JK1 sithPhysics.c vertical free-fall (g=4.0, airDrag=0.5) +
   exact SBX force_jump.cog 2-frame airborne press/release state machine. */
static SimDropResult sim_drop(float startZ, float dt, float mana, float health, int fjRank) {
    SimDropResult r;
    memset(&r, 0, sizeof(r));
    r.firstTapFloor = -1.0f;
    r.minReleaseFloor = 999.0f;

    float z = startZ;
    float vz = 0.0f;
    float t = 0.0f;
    int phase = 0;         /* 0=idle, 1=airborne release due next frame */
    float cdUntil = 0.0f;
    int latchedOnGround = 0;

    for (int step = 0; step < 5000 && z > 0.0f; step++) {
        if (phase == 1) {
            if (z < r.minReleaseFloor) r.minReleaseFloor = z;
            phase = 0;
            cdUntil = t + 0.05f;
        } else if (t >= cdUntil) {
            int act = jkBotSbx_PlanSoftLandingTap(
                0.0f, 0.0f, vz,
                0.0f, 0.0f, 1.0f,
                z, 8.0f, mana, health, fjRank, dt,
                0, 0);
            if (act != JKBSBX_SOFT_TAP_NONE) {
                float dv = 0.75f * (float)fjRank;
                vz += dv;
                mana -= 20.0f;
                r.taps++;
                if (act == JKBSBX_SOFT_TAP_PREBRAKE) r.stage1Count++;
                else if (act == JKBSBX_SOFT_TAP_TOUCHDOWN) r.stage2Count++;
                else if (act == JKBSBX_SOFT_TAP_EMERGENCY) r.stage3Count++;
                if (r.firstTapFloor < 0.0f) r.firstTapFloor = z;
                phase = 1;
            }
        }

        vz = vz * (1.0f - 0.5f * dt) - 4.0f * dt;
        z += vz * dt;
        t += dt;

        if (z <= 0.0f) {
            if (phase == 1) {
                r.relaunches++;
                latchedOnGround = 1;
            }
            r.touchdownVn = -vz;
            r.touchdownDmg = jkBotSbx_FallDamage(r.touchdownVn);
            r.manaLeft = mana;
            (void)latchedOnGround;
            break;
        }
    }
    return r;
}

static void test_sbx_fall_damage_exact_curve(void) {
    assert(jkBotSbx_FallDamage(0.0f) == 0.0f);
    assert(jkBotSbx_FallDamage(2.50f) == 0.0f);
    assert(jkBotSbx_FallDamage(2.649f) == 0.0f);
    assert(near_f(jkBotSbx_FallDamage(2.65f), 0.50625f, 1e-4f));
    assert(near_f(jkBotSbx_FallDamage(3.0f), 5.625f, 1e-4f));
    assert(near_f(jkBotSbx_FallDamage(3.83f), 39.80025f, 0.05f));
    assert(near_f(jkBotSbx_FallDamage(4.0f), 50.625f, 1e-4f));
    assert(jkBotSbx_FallDamage(4.6082f) >= 100.0f);
    printf("PASS test_sbx_fall_damage_exact_curve\n");
}

static void test_soft_landing_never_pogos_high_in_midair(void) {
    static const float vzs[] = { -1.80f, -2.50f, -3.50f, -4.50f };
    static const float dts[] = { 0.02f, 0.05f };
    static const float heights[] = { 1.50f, 2.50f, 3.50f };
    for (size_t i = 0; i < sizeof(vzs) / sizeof(vzs[0]); i++) {
        for (size_t j = 0; j < sizeof(dts) / sizeof(dts[0]); j++) {
            for (size_t k = 0; k < sizeof(heights) / sizeof(heights[0]); k++) {
                int act = jkBotSbx_PlanSoftLandingTap(
                    0.0f, 0.0f, vzs[i],
                    0.0f, 0.0f, 1.0f,
                    heights[k], 8.0f, 200.0f, 100.0f, 4, dts[j],
                    0, 0);
                assert(act == JKBSBX_SOFT_TAP_NONE);
            }
        }
        int mAct = jkBotSbx_PlanMidairForceJump(
            0, 0, 1, 4, 200.0f, 1, vzs[i], 0.0f, 0, 0, 0);
        assert(mAct == JKBSBX_MIDAIR_NONE);
    }
    printf("PASS test_soft_landing_never_pogos_high_in_midair\n");
}

static void test_soft_landing_jhs_roof_4_57u_zero_damage_and_airborne_release(void) {
    static const float dts[] = { 0.01f, 0.02f, 1.0f / 30.0f, 0.05f };
    for (size_t i = 0; i < sizeof(dts) / sizeof(dts[0]); i++) {
        SimDropResult r = sim_drop(4.57f, dts[i], 20.0f, 100.0f, 4);
        assert(r.taps == 1);
        assert(r.relaunches == 0);
        assert(r.minReleaseFloor > 0.0f);
        assert(r.firstTapFloor <= 0.55f);
        assert(r.touchdownVn < 2.65f);
        assert(r.touchdownDmg == 0.0f);
        assert(near_f(r.manaLeft, 0.0f, 1e-4f));
    }
    printf("PASS test_soft_landing_jhs_roof_4_57u_zero_damage_and_airborne_release\n");
}

static void test_soft_landing_ultra_high_8_9u_shaft_two_stage(void) {
    static const float dts[] = { 0.01f, 0.02f, 1.0f / 30.0f, 0.05f };
    for (size_t i = 0; i < sizeof(dts) / sizeof(dts[0]); i++) {
        SimDropResult r = sim_drop(8.90f, dts[i], 40.0f, 100.0f, 4);
        assert(r.taps == 2);
        assert(r.stage1Count == 1);
        assert(r.stage2Count == 1);
        assert(r.relaunches == 0);
        assert(r.minReleaseFloor > 0.0f);
        assert(r.touchdownVn < 2.65f);
        assert(r.touchdownDmg == 0.0f);
        assert(near_f(r.manaLeft, 0.0f, 1e-4f));
    }
    printf("PASS test_soft_landing_ultra_high_8_9u_shaft_two_stage\n");
}

static void test_soft_landing_skips_water_and_falldeath_and_harmless_drops(void) {
    assert(jkBotSbx_PlanSoftLandingTap(
        0.0f, 0.0f, -4.5f, 0.0f, 0.0f, 1.0f,
        0.30f, 8.0f, 200.0f, 100.0f, 4, 0.02f, 1, 0) == JKBSBX_SOFT_TAP_NONE);
    assert(jkBotSbx_PlanSoftLandingTap(
        0.0f, 0.0f, -4.5f, 0.0f, 0.0f, 1.0f,
        0.30f, 8.0f, 200.0f, 100.0f, 4, 0.02f, 0, 1) == JKBSBX_SOFT_TAP_NONE);
    assert(jkBotSbx_PlanSoftLandingTap(
        0.0f, 0.0f, -2.20f, 0.0f, 0.0f, 1.0f,
        0.25f, 8.0f, 200.0f, 100.0f, 4, 0.02f, 0, 0) == JKBSBX_SOFT_TAP_NONE);
    assert(jkBotSbx_PlanSoftLandingTap(
        0.0f, 0.0f, -4.5f, 0.0f, 0.0f, 1.0f,
        0.30f, 8.0f, 19.5f, 100.0f, 4, 0.02f, 0, 0) == JKBSBX_SOFT_TAP_NONE);
    printf("PASS test_soft_landing_skips_water_and_falldeath_and_harmless_drops\n");
}

static void test_ceiling_governor_blocks_flat_and_sloped_arch_splatter(void) {
    assert(jkBotSbx_CeilingSafeForImpulse(0.0f, 0.0f, 5.9f, 1.65f, 0.0f, 0.0f, -1.0f, 0.0f) == 0);
    assert(jkBotSbx_PlanMidairForceJumpEx(
        0, 0, 0, 1, 4, 120.0f,
        0.0f, 0.0f, 3.9f,
        1.2f, 1, 1, 1.2f,
        1.65f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_MIDAIR_NONE);

    const float invSqrt2 = 0.70710678f;
    assert(jkBotSbx_CeilingSafeForImpulse(
        4.0f, 0.0f, 3.2f, 1.65f, -invSqrt2, 0.0f, -invSqrt2, 0.0f) == 0);
    assert(jkBotSbx_PlanMidairForceJumpEx(
        0, 0, 0, 1, 4, 120.0f,
        4.0f, 0.0f, 1.2f,
        1.2f, 1, 1, 1.2f,
        1.65f, -invSqrt2, 0.0f, -invSqrt2, 0) == JKBSBX_MIDAIR_NONE);

    assert(jkBotSbx_CeilingSafeForImpulse(0.0f, 0.0f, 4.5f, 3.2f, 0.0f, 0.0f, -1.0f, 0.0f) == 1);
    assert(jkBotSbx_PlanMidairForceJumpEx(
        0, 0, 0, 1, 4, 120.0f,
        0.0f, 0.0f, 2.5f,
        1.0f, 1, 0, 0.0f,
        3.2f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_MIDAIR_FORCE_FLIP_FWD);

    assert(jkBotSbx_PlanMidairForceJumpEx(
        0, 0, 1, 1, 4, 120.0f,
        0.0f, 0.0f, 2.5f,
        1.2f, 1, 1, 1.2f,
        6.0f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_MIDAIR_NONE);
    float holdOut = 0.0f;
    assert(jkBotSbx_PlanGroundForceJumpEx(
        1, 0, 0, 1, 1, 4, 120.0f, 100.0f,
        1, 1.8f, 1.0f, 0, JKBSBX_RMODE_NONE, 0.0f,
        0, 6.0f, 0.0f, 0.0f, 0.0f, 0.0f, -1.0f,
        0.25f, 1, &holdOut) == 0);

    printf("PASS test_ceiling_governor_blocks_flat_and_sloped_arch_splatter\n");
}

static void test_anti_spam_no_flat_combat_fj_and_no_stair_lift_fj(void) {
    float holdOut = 0.0f;
    assert(jkBotSbx_PlanGroundForceJumpEx(
        1, 0, 0, 0, 1, 4, 200.0f, 100.0f,
        1, 1.8f, 0.0f, 0, JKBSBX_RMODE_NONE, 0.0f,
        0, 6.0f, 0.0f, 0.0f, 0.0f, 0.0f, -1.0f,
        0.25f, 1, &holdOut) == 0);
    assert(jkBotSbx_PlanGroundForceJumpEx(
        1, 0, 0, 0, 1, 4, 200.0f, 100.0f,
        1, 1.8f, 0.40f, 0, JKBSBX_RMODE_NONE, 0.0f,
        0, 6.0f, 0.0f, 0.0f, 0.0f, 0.0f, -1.0f,
        0.25f, 1, &holdOut) == 0);
    assert(jkBotSbx_PlanGroundForceJumpEx(
        1, 0, 0, 0, 1, 4, 80.0f, 100.0f,
        1, 1.8f, 0.80f, 0, JKBSBX_RMODE_NONE, 0.0f,
        0, 6.0f, 0.0f, 0.0f, 0.0f, 0.0f, -1.0f,
        0.25f, 1, &holdOut) == 1);
    assert(jkBotSbx_PlanGroundForceJumpEx(
        1, 0, 0, 0, 1, 4, 42.0f, 50.0f,
        1, 1.8f, 0.80f, 0, JKBSBX_RMODE_NONE, 0.0f,
        0, 6.0f, 0.0f, 0.0f, 0.0f, 0.0f, -1.0f,
        0.25f, 1, &holdOut) == 0);

    static const int blockedModes[] = {
        JKBSBX_RMODE_WALK, JKBSBX_RMODE_LIFT, JKBSBX_RMODE_SWIM, JKBSBX_RMODE_WATER_EXIT
    };
    for (size_t i = 0; i < sizeof(blockedModes) / sizeof(blockedModes[0]); i++) {
        assert(jkBotSbx_PlanGroundForceJumpEx(
            1, 0, 0, 0, 1, 4, 200.0f, 100.0f,
            0, 0.0f, 0.0f, 1, blockedModes[i], 1.2f,
            0, 6.0f, 0.0f, 0.0f, 0.0f, 0.0f, -1.0f,
            0.25f, 1, &holdOut) == 0);
    }
    assert(jkBotSbx_PlanGroundForceJumpEx(
        1, 0, 0, 0, 1, 4, 200.0f, 100.0f,
        0, 0.0f, 0.0f, 1, JKBSBX_RMODE_JUMP, 1.2f,
        0, 6.0f, 0.0f, 0.0f, 0.0f, 0.0f, -1.0f,
        0.25f, 1, &holdOut) == 1);

    jkBotSbxEvadePlan ev;
    jkBotSbx_PlanEvasionEx(
        1, 0, 0, 0, 1, 1.2f, 0.0f, 100.0f, 120.0f,
        0, 0, 0, 1, 1, 1, 1, 0, 1, 0, 0,
        6.0f, JKBSBX_RMODE_NONE, &ev);
    assert(ev.move == JKBSBX_EVADE_NONE);
    jkBotSbx_PlanEvasionEx(
        1, 1, 0, 0, 1, 1.2f, 0.0f, 100.0f, 120.0f,
        0, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0,
        1.15f, JKBSBX_RMODE_NONE, &ev);
    assert(ev.move == JKBSBX_EVADE_NONE);
    jkBotSbx_PlanEvasionEx(
        1, 0, 0, 0, 1, 1.2f, 0.0f, 100.0f, 120.0f,
        0, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0,
        6.0f, JKBSBX_RMODE_JUMP, &ev);
    assert(ev.move == JKBSBX_EVADE_NONE);
    jkBotSbx_PlanEvasionEx(
        1, 0, 0, 0, 1, 1.2f, 0.0f, 100.0f, 120.0f,
        0, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0,
        6.0f, JKBSBX_RMODE_RUNJUMP, &ev);
    assert(ev.move == JKBSBX_EVADE_NONE);

    printf("PASS test_anti_spam_no_flat_combat_fj_and_no_stair_lift_fj\n");
}

static void test_v166_nav_physics_profile_vanilla_vs_sbx(void) {
    BotNavPhysicsProfile van = jkBotSbx_NavPhysicsProfile(0, 1);
    assert(near_f(van.maxWalkDrop, 0.28f, 1e-5f));
    assert(near_f(van.maxSafeFall, 1.70f, 1e-5f));
    assert(near_f(van.deadEndDrop, 2.15f, 1e-5f));
    assert(near_f(van.maxJumpRise, 1.60f, 1e-5f));
    assert(van.allowMflipJumpEdge == 0);
    assert(near_f(van.manaFloorNearVoid, 0.0f, 1e-5f));

    BotNavPhysicsProfile sbxFF = jkBotSbx_NavPhysicsProfile(1, 1);
    assert(near_f(sbxFF.maxWalkDrop, 0.95f, 1e-5f));
    assert(near_f(sbxFF.maxSafeFall, 9.20f, 1e-5f));
    assert(near_f(sbxFF.deadEndDrop, 9.20f, 1e-5f));
    assert(near_f(sbxFF.maxJumpRise, 2.95f, 1e-5f));
    assert(sbxFF.allowMflipJumpEdge == 1);
    assert(near_f(sbxFF.manaFloorNearVoid, 80.0f, 1e-5f));

    BotNavPhysicsProfile sbxNF = jkBotSbx_NavPhysicsProfile(1, 0);
    assert(near_f(sbxNF.maxWalkDrop, 0.95f, 1e-5f));
    assert(near_f(sbxNF.maxSafeFall, 3.10f, 1e-5f));
    assert(near_f(sbxNF.deadEndDrop, 3.10f, 1e-5f));
    assert(near_f(sbxNF.maxJumpRise, 1.60f, 1e-5f));
    assert(sbxNF.allowMflipJumpEdge == 0);
    assert(near_f(sbxNF.manaFloorNearVoid, 0.0f, 1e-5f));
    printf("PASS test_v166_nav_physics_profile_vanilla_vs_sbx\n");
}

static void test_v166_void_mana_reserve_and_evasion_guard(void) {
    /* v168: Near void blocks any cast dropping mana below 80.0f (4 consecutive FJ taps!) */
    assert(jkBotSbx_VoidManaReserveAllows(95.0f,  20.0f, 1, 80.0f) == 0); /* 95-20 = 75 < 80 */
    assert(jkBotSbx_VoidManaReserveAllows(100.0f, 20.0f, 1, 80.0f) == 1); /* 100-20 = 80 >= 80 */
    assert(jkBotSbx_VoidManaReserveAllows(175.0f, 100.0f, 1, 80.0f) == 0); /* Saber Throw 100 -> 75 < 80 */
    assert(jkBotSbx_VoidManaReserveAllows(180.0f, 100.0f, 1, 80.0f) == 1); /* Saber Throw 100 -> 80 >= 80 */
    assert(jkBotSbx_VoidManaReserveAllows(310.0f, 250.0f, 1, 80.0f) == 0); /* Destruction 250 -> 60 < 80 */
    assert(jkBotSbx_VoidManaReserveAllows(330.0f, 250.0f, 1, 80.0f) == 1); /* Destruction 250 -> 80 >= 80 */
    /* Away from void: reserve does not block */
    assert(jkBotSbx_VoidManaReserveAllows(40.0f, 20.0f, 0, 80.0f) == 1);

    /* Within 1.20u of FALLDEATH: Rolls & Back-Handsprings BLOCKED! */
    assert(jkBotSbx_EvasionAllowedNearVoid(JKBSBX_EVADE_BACK_HANDSPRING, 1) == 0);
    assert(jkBotSbx_EvasionAllowedNearVoid(JKBSBX_EVADE_ROLL_LEFT, 1) == 0);
    assert(jkBotSbx_EvasionAllowedNearVoid(JKBSBX_EVADE_ROLL_RIGHT, 1) == 0);
    assert(jkBotSbx_EvasionAllowedNearVoid(JKBSBX_EVADE_ROLL_DIAG_FL, 1) == 0);
    assert(jkBotSbx_EvasionAllowedNearVoid(JKBSBX_EVADE_ROLL_DIAG_BR, 1) == 0);
    /* Flying kick & away-from-void ground rolls remain allowed */
    assert(jkBotSbx_EvasionAllowedNearVoid(JKBSBX_EVADE_FLYING_KICK, 1) == 1);
    assert(jkBotSbx_EvasionAllowedNearVoid(JKBSBX_EVADE_BACK_HANDSPRING, 0) == 1);
    assert(jkBotSbx_EvasionAllowedNearVoid(JKBSBX_EVADE_ROLL_RIGHT, 0) == 1);
    printf("PASS test_v166_void_mana_reserve_and_evasion_guard\n");
}

static void test_v166_ceiling_aware_under_bridge_void_recovery(void) {
    /* Solid bridge underside (15c4x47/15c4x50) at ceilH=0.80 < dzToSafe(1.60)+0.25 -> SWING_LATERAL! */
    assert(jkBotSbx_PlanVoidRecovery(1, 4, 80.0f, 0, 0, 0.0f, 0.0f, -0.45f, 0.0f, 1.60f,
                                     0.80f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_VOIDREC_SWING_LATERAL);
    assert(jkBotSbx_PlanVoidRecovery(1, 4, 80.0f, 0, 0, 0.0f, 0.0f,  0.30f, 0.0f, 1.60f,
                                     1.20f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_VOIDREC_SWING_LATERAL);
    /* Early ceiling-safe hover-halt under bridge (vz=-1.35 -> vzPost=+1.65, apex=0.56 < 0.80 -> safe!) */
    assert(jkBotSbx_PlanVoidRecovery(1, 4, 80.0f, 0, 0, 0.0f, 0.0f, -1.35f, 0.0f, 1.60f,
                                     0.80f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_VOIDREC_MHALTTAP);
    /* Emergency MHALTTAP under bridge when vz <= -1.85f (prevents -3.0 FALLDEATH instant kill!) */
    assert(jkBotSbx_PlanVoidRecovery(1, 4, 80.0f, 0, 0, 0.0f, 0.0f, -1.90f, 0.0f, 1.60f,
                                     0.40f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_VOIDREC_MHALTTAP);
    /* Clear open sky (ceilH=4.0) while descending -> MHALTTAP (+3.0 Z)! */
    assert(jkBotSbx_PlanVoidRecovery(1, 4, 80.0f, 0, 0, 0.0f, 0.0f, -0.45f, 0.0f, 1.60f,
                                     4.00f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_VOIDREC_MHALTTAP);
    /* Clear open sky while ascending (dzToSafe=1.60, !doneFlip) -> MFLIP (+2.0 Z)! */
    assert(jkBotSbx_PlanVoidRecovery(1, 4, 80.0f, 0, 0, 0.0f, 0.0f,  0.35f, 0.0f, 1.60f,
                                     4.00f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_VOIDREC_MFLIP);
    assert(jkBotSbx_PlanVoidRecovery(1, 4, 80.0f, 0, 0, 0.0f, 0.0f,  2.20f, 0.0f, 2.20f,
                                     5.50f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_VOIDREC_MFLIP);
    /* Already flipped (doneFlip == 1) -> NONE while still ascending */
    assert(jkBotSbx_PlanVoidRecovery(1, 4, 80.0f, 0, 0, 0.0f, 0.0f,  0.35f, 0.0f, 1.60f,
                                     4.00f, 0.0f, 0.0f, -1.0f, 1) == JKBSBX_VOIDREC_NONE);
    /* v168 ballistic MFLIP: dzToSafe=1.00 with vz=1.80 has predApexZ=0.368 < needZ=1.4725 -> immediate MFLIP! */
    assert(jkBotSbx_PlanVoidRecovery(1, 4, 80.0f, 0, 0, 0.0f, 0.0f,  1.80f, 0.0f, 1.00f,
                                     4.00f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_VOIDREC_MFLIP);
    /* Already clearing recoverZ + margin (selfZ=1.20, recoverZ=1.00, vz=2.00 -> predApexZ=1.655 >= 1.4725) -> saves mana (NONE)! */
    assert(jkBotSbx_PlanVoidRecovery(1, 4, 80.0f, 0, 0, 0.0f, 0.0f,  2.00f, 1.20f, 1.00f,
                                     4.00f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_VOIDREC_NONE);
    /* Insufficient mana (< 20) in open sky -> NONE */
    assert(jkBotSbx_PlanVoidRecovery(1, 4, 15.0f, 0, 0, 0.0f, 0.0f, -0.45f, 0.0f, 1.60f,
                                     4.00f, 0.0f, 0.0f, -1.0f, 0) == JKBSBX_VOIDREC_NONE);
    printf("PASS test_v166_ceiling_aware_under_bridge_void_recovery\n");
}

static void test_v166_speed_hysteresis_and_toggle_off(void) {
    /* Out-of-combat roam activates at >= 60 mana; chase at >= 45 mana; ledge recovery at >= 140; nearVoid >= 100 */
    assert(jkBotSbx_WantSpeedOnEx(60.0f,  100.0f, 0, 0, 0) == 1);
    assert(jkBotSbx_WantSpeedOnEx(59.0f,  100.0f, 0, 0, 0) == 0);
    assert(jkBotSbx_WantSpeedOnEx(45.0f,  100.0f, 1, 0, 0) == 1);
    assert(jkBotSbx_WantSpeedOnEx(44.0f,  100.0f, 1, 0, 0) == 0);
    assert(jkBotSbx_WantSpeedOnEx(139.0f, 100.0f, 0, 1, 0) == 0);
    assert(jkBotSbx_WantSpeedOnEx(140.0f, 100.0f, 0, 1, 0) == 1);
    /* Near void: respects 80-mana reserve after 20-mana pulse (>= 100 mana) */
    assert(jkBotSbx_WantSpeedOnEx(99.0f,  100.0f, 1, 0, 1) == 0);
    assert(jkBotSbx_WantSpeedOnEx(100.0f, 100.0f, 1, 0, 1) == 1);

    /* Never toggle Speed OFF while chasing target at distance > 0.95f (unless mana < 25 or near void < 80)! */
    assert(jkBotSbx_ShouldToggleOffPowerEx(22, 30.0f, 100.0f, 1, 1, 1.50f, 0, 0, 0, 0) == 0);
    assert(jkBotSbx_ShouldToggleOffPowerEx(22, 24.0f, 100.0f, 1, 1, 1.50f, 0, 0, 0, 0) == 1);
    assert(jkBotSbx_ShouldToggleOffPowerEx(22, 79.0f, 100.0f, 1, 1, 1.50f, 0, 0, 0, 1) == 1); /* near void < 80 */
    assert(jkBotSbx_ShouldToggleOffPowerEx(22, 80.0f, 100.0f, 1, 1, 1.50f, 0, 0, 0, 1) == 0); /* near void >= 80 */
    /* Close melee (<= 0.95f) or roam turns OFF below 35 mana */
    assert(jkBotSbx_ShouldToggleOffPowerEx(22, 34.0f, 100.0f, 1, 1, 0.50f, 0, 0, 0, 0) == 1);
    assert(jkBotSbx_ShouldToggleOffPowerEx(22, 36.0f, 100.0f, 1, 1, 0.50f, 0, 0, 0, 0) == 0);
    assert(jkBotSbx_ShouldToggleOffPowerEx(22, 34.0f, 100.0f, 0, 0, 9.00f, 0, 0, 0, 0) == 1);
    assert(jkBotSbx_ShouldToggleOffPowerEx(22, 36.0f, 100.0f, 0, 0, 9.00f, 0, 0, 0, 0) == 0);
    printf("PASS test_v166_speed_hysteresis_and_toggle_off\n");
}

static void test_v166_turn_bounded_runway_pit_jump_out_and_slope_skim(void) {
    /* Turn-bounded forward probe: runway=1.40, turn node at dn=0.45 turning 90 deg (dot=0.0 < 0.70) -> 0.45+0.32 = 0.77! */
    assert(near_f(jkBotSbx_TurnBoundedProbeDist(1.40f, 1, 0.45f, 0.0f), 0.77f, 1e-4f));
    /* Straight outgoing leg (dot=0.95 >= 0.70) -> keeps full runway 1.40! */
    assert(near_f(jkBotSbx_TurnBoundedProbeDist(1.40f, 1, 0.45f, 0.95f), 1.40f, 1e-4f));
    /* No turn waypoint -> keeps full runway 1.40! */
    assert(near_f(jkBotSbx_TurnBoundedProbeDist(1.40f, 0, 0.45f, 0.0f), 1.40f, 1e-4f));

    /* Pit Jump-Out (m4 Sec 45/52 0.275u pit lip): 0.25 < stepRise <= 0.65 onto non-hazard walkable corridor */
    assert(jkBotSbx_PitJumpOutAllowed(0.275f, 1, 0) == 1);
    assert(jkBotSbx_PitJumpOutAllowed(0.65f,  1, 0) == 1);
    assert(jkBotSbx_PitJumpOutAllowed(0.24f,  1, 0) == 0); /* normal step-up */
    assert(jkBotSbx_PitJumpOutAllowed(0.66f,  1, 0) == 0); /* too tall for plain jump */
    assert(jkBotSbx_PitJumpOutAllowed(0.275f, 1, 1) == 0); /* target is FALLDEATH/hazard -> NEVER! */
    assert(jkBotSbx_PitJumpOutAllowed(0.275f, 0, 0) == 0); /* target not walkable */

    /* Slope skim under Force Speed: -2.20 <= vel.z <= 1.10 allowed */
    assert(jkBotSbx_SpeedSkimAllowed( 1.10f) == 1);
    assert(jkBotSbx_SpeedSkimAllowed(-1.10f) == 1);
    assert(jkBotSbx_SpeedSkimAllowed(-2.20f) == 1);
    assert(jkBotSbx_SpeedSkimAllowed( 1.15f) == 0);
    assert(jkBotSbx_SpeedSkimAllowed(-2.25f) == 0);
    printf("PASS test_v166_turn_bounded_runway_pit_jump_out_and_slope_skim\n");
}

static int classify_dual_move_bucket(const jkBotSbxAttackPlan *p) {
    if (!p->fire) return 0;
    if (p->alternate) return 1;                      /* FIRE2 heavy / hopspin */
    if (p->wantSlide > 0.1f) return 2;               /* right sweep */
    if (p->wantSlide < -0.1f) return 3;              /* left sweep */
    if (p->wantForward < -0.1f) return 4;            /* back slash */
    if (p->wantForward > 0.1f) return 5;             /* fwd slash */
    if (p->wantSpin != 0) return 6;                  /* 360 cyclone spin */
    return 7;                                        /* standing combo */
}

static void test_v167_pitch_leveling_academy_dual_variety_and_hook_kick(void) {
    /* 1. Pitch leveling: -80 deg stuck on dry ground levels smoothly toward 0 deg at 240 deg/s! */
    float dp = jkBotSbx_ComputeLevelPitch(0, 0, 0, 0.0f, 0.0f, -80.0f, 0.05f);
    assert(near_f(dp, 12.0f, 1e-4f)); /* 240 * 0.05 = +12 deg upward */
    float dpUp = jkBotSbx_ComputeLevelPitch(0, 0, 0, 0.0f, 0.0f, 45.0f, 0.05f);
    assert(near_f(dpUp, -12.0f, 1e-4f)); /* downward toward 0 */
    float dpSmall = jkBotSbx_ComputeLevelPitch(0, 0, 0, 0.0f, 0.0f, -5.0f, 0.05f);
    assert(near_f(dpSmall, 5.0f, 1e-4f)); /* exact snap to 0 without overshoot */
    /* Deadband <= 3 deg, active target, routeAim, underwater, or existing pitch input -> 0 */
    assert(jkBotSbx_ComputeLevelPitch(0, 0, 0, 0.0f, 0.0f, -2.5f, 0.05f) == 0.0f);
    assert(jkBotSbx_ComputeLevelPitch(1, 0, 0, 0.0f, 0.0f, -80.0f, 0.05f) == 0.0f);
    assert(jkBotSbx_ComputeLevelPitch(0, 1, 0, 0.0f, 0.0f, -80.0f, 0.05f) == 0.0f);
    assert(jkBotSbx_ComputeLevelPitch(0, 0, 1, 0.0f, 0.0f, -80.0f, 0.05f) == 0.0f);
    assert(jkBotSbx_ComputeLevelPitch(0, 0, 0, 2.0f, 0.0f, -80.0f, 0.05f) == 0.0f);
    assert(jkBotSbx_ComputeLevelPitch(0, 0, 0, 0.0f, 0.2f, -80.0f, 0.05f) == 0.0f);
    /* Close overlap combat pitch clamp [-42, +55] with effHoriz >= 0.15f */
    assert(jkBotSbx_CombatTargetPitch(-0.30f, 0.01f) >= -42.01f);
    assert(near_f(jkBotSbx_CombatTargetPitch(-0.30f, 0.01f), -42.0f, 0.05f));
    assert(near_f(jkBotSbx_CombatTargetPitch(0.50f, 0.01f), 55.0f, 0.05f));
    assert(near_f(jkBotSbx_CombatTargetPitch(0.0f, 0.02f), 0.0f, 0.05f));

    /* 2. Academy Dual (ky_ja.pup) detection BEFORE hasSecondHilt + 3-stance Dual rotation */
    assert(jkBotSbx_ClassifySithStance(5, JKBSBX_FLAG_SABERON | JKBSBX_FLAG_DUALSABERS, 1, "ky_ja.pup") == JKBSBX_STANCE_ACADEMY_DUAL);
    assert(jkBotSbx_ClassifySithStance(5, JKBSBX_FLAG_SABERON | JKBSBX_FLAG_DUALSABERS, 1, "ky_bo.pup") == JKBSBX_STANCE_BOC_DUAL);
    assert(jkBotSbx_ClassifySithStance(5, JKBSBX_FLAG_SABERON | JKBSBX_FLAG_DUALSABERS | JKBSBX_FLAG_REVERSEGRIP, 1, "ky_rg.pup") == JKBSBX_STANCE_REVERSE_DUAL);
    assert(jkBotSbx_ParseStyle("dual-ja") == JKBSBX_STYLE_ACADEMY_DUAL);
    assert(jkBotSbx_ParseStyle("ja") == JKBSBX_STYLE_ACADEMY_DUAL);
    assert(jkBotSbx_ParseStyle("academy") == JKBSBX_STYLE_ACADEMY_DUAL);
    assert(jkBotSbx_ParseStyle("dual-academy") == JKBSBX_STYLE_ACADEMY_DUAL);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_DUAL_ANY, 0, 1, 1, 0) == JKBSBX_STANCE_BOC_DUAL);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_DUAL_ANY, 0, 1, 1, 1) == JKBSBX_STANCE_ACADEMY_DUAL);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_DUAL_ANY, 0, 1, 1, 2) == JKBSBX_STANCE_REVERSE_DUAL);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_DUAL_ANY, 0, 1, 1, 3) == JKBSBX_STANCE_BOC_DUAL);

    /* 3. Dual Saber Attack Variety: Boc, Academy Dual, and Reverse-Grip each emit >= 6 distinct moves! */
    static const int dualStances[3] = {
        JKBSBX_STANCE_BOC_DUAL, JKBSBX_STANCE_ACADEMY_DUAL, JKBSBX_STANCE_REVERSE_DUAL
    };
    for (int si = 0; si < 3; si++) {
        unsigned mask = 0;
        for (int sc = 0; sc < 20; sc++) {
            static const float dists[3] = { 0.22f, 0.28f, 0.34f };
            static const float closes[3] = { -0.15f, 0.10f, 0.45f };
            for (int di = 0; di < 3; di++) {
                for (int ci = 0; ci < 3; ci++) {
                    jkBotSbxAttackPlan ap;
                    jkBotSbx_PlanSaberAttackEx(JKBSBX_WEAP_SITH, dualStances[si], dists[di], 0.12f, 0.0f,
                                               1, 0, (sc % 3 == 0), (sc == 19), 0, 1, (sc == 18 ? 2 : 1), 1, 1,
                                               closes[ci], 0.96f, 0.85f, 100.0f, 100.0f, 5, sc, 0, &ap);
                    int b = classify_dual_move_bucket(&ap);
                    if (b > 0) mask |= (1u << b);
                }
            }
        }
        int distinct = 0;
        for (int b = 1; b <= 7; b++) if (mask & (1u << b)) distinct++;
        assert(distinct >= 6);
    }

    /* 4. Relaxed Standing Hook Kick: 3rd-party veto <=0.60, dist 0.10..0.30, dz<=0.14, all 5 triggers! */
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 0.55f, 0.20f, 0.0f, 0.95f, 0.0f, 0.90f, 1, 0, 100.0f, 35.0f, 0.0f, 0.0f, 0, 0, 0.0f) == 0);
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 0.90f, 0.28f, 0.12f, 0.82f, 0.40f, 0.20f, 0, 0, 100.0f, 45.0f, 0.0f, 0.0f, 0, 0, 0.0f) == 1);
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 0.90f, 0.29f, 0.0f, 0.85f, 0.0f, 0.30f, 0, 0, 100.0f, 100.0f, 0.0f, 0.0f, 1, 0, 0.0f) == 2);
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 0.90f, 0.26f, 0.0f, 0.85f, 0.0f, 0.70f, 1, 0, 100.0f, 100.0f, 0.0f, 0.0f, 0, 0, 0.0f) == 3);
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 0.90f, 0.24f, 0.0f, 0.85f, 0.0f, 0.10f, 0, 1, 100.0f, 100.0f, 0.0f, 0.0f, 0, 0, 0.0f) == 4);
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 0.90f, 0.24f, 0.0f, 0.85f, 0.0f, 0.40f, 0, 0, 40.0f, 100.0f, 200.0f, 0.0f, 0, 0, 0.0f) == 5);
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 0.90f, 0.24f, 0.0f, 0.85f, 0.0f, 0.40f, 0, 0, 100.0f, 100.0f, 200.0f, 0.35f, 0, 0, 0.0f) == 5);
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 0.90f, 0.32f, 0.0f, 0.95f, 0.0f, 0.90f, 1, 0, 100.0f, 20.0f, 0.0f, 0.0f, 0, 0, 0.0f) == 0);
    printf("PASS test_v167_pitch_leveling_academy_dual_variety_and_hook_kick\n");
}

static void test_v168_void_mana_fj_chain_and_destruction(void) {
    /* 1. Multi-step ballistic C sim: horizontal push-off over void at mana=80, vz=-0.08 (old dead zone!)
     *    proves immediate MHALTTAP -> 0.10s cadence -> MFLIP chain clears recoverZ = 1.60u! */
    {
        float z = 0.0f, vz = -0.08f, mana = 80.0f, t = 0.0f;
        const float recoverZ = 1.60f, horiz = 1.20f, dt = 0.02f;
        int phase = 0, doneFlip = 0, halts = 0, flips = 0;
        float cdUntil = 0.0f, maxZ = z, minVz = vz;

        /* Frame 0: vz = -0.08 is inside old [-0.10, +0.05] dead zone -> MUST fire MHALTTAP immediately! */
        assert(jkBotSbx_PlanVoidRecoveryEx(1, 4, mana, 0, 0, 0.0f, 0.0f, vz, z, recoverZ,
                                           6.0f, 0.0f, 0.0f, -1.0f, 0, horiz) == JKBSBX_VOIDREC_MHALTTAP);
        assert(jkBotSbx_PlanLedgeRecoveryForceJump(1, 4, mana, 0, -0.08f, z, recoverZ, 0) == JKBSBX_MIDAIR_FORCE_HALT);
        assert(jkBotSbx_PlanLedgeRecoveryForceJump(1, 4, mana, 0,  0.02f, z, recoverZ, 0) == JKBSBX_MIDAIR_FORCE_FLIP_FWD);

        for (int step = 0; step < 120; step++) {
            if (vz < 0.0f) doneFlip = 0;
            if (phase == 1) {
                phase = 0;
                cdUntil = t + 0.10f;
            } else if (t >= cdUntil) {
                int act = jkBotSbx_PlanVoidRecoveryEx(1, 4, mana, 0, 0, 0.0f, 0.0f, vz, z, recoverZ,
                                                      6.0f, 0.0f, 0.0f, -1.0f, doneFlip, horiz);
                if (act == JKBSBX_VOIDREC_MHALTTAP) {
                    vz += 3.0f;
                    mana -= 20.0f;
                    doneFlip = 0;
                    halts++;
                    phase = 1;
                } else if (act == JKBSBX_VOIDREC_MFLIP) {
                    vz += 2.0f;
                    mana -= 20.0f;
                    doneFlip = 1;
                    flips++;
                    phase = 1;
                }
            }
            vz = vz * (1.0f - 0.5f * dt) - 4.0f * dt;
            z += vz * dt;
            t += dt;
            if (z > maxZ) maxZ = z;
            if (vz < minVz) minVz = vz;
            if (z >= recoverZ + 0.25f) break;
        }
        assert(halts == 1 && flips == 1);
        assert(maxZ >= recoverZ + 0.25f); /* Clears 1.60u deck + 0.25u margin on 1 MHALTTAP + 1 MFLIP in <0.9s! */
        assert(t < 0.90f);
        assert(near_f(mana, 40.0f, 1e-4f));
        assert(minVz > -0.15f);
    }

    /* 1b. Deep abyss climb (recoverZ = 2.60u) using the 80-mana void reserve (4 FJ taps available):
     *     proves seamless MHALTTAP -> MFLIP -> MHALTTAP chaining with zero vz dead zone! */
    {
        float z = 0.0f, vz = -0.08f, mana = 80.0f, t = 0.0f;
        const float recoverZ = 2.60f, horiz = 1.20f, dt = 0.02f;
        int phase = 0, doneFlip = 0, halts = 0, flips = 0;
        float cdUntil = 0.0f, maxZ = z, minVz = vz;
        for (int step = 0; step < 120; step++) {
            if (vz < 0.0f) doneFlip = 0;
            if (phase == 1) {
                phase = 0;
                cdUntil = t + 0.10f;
            } else if (t >= cdUntil) {
                int act = jkBotSbx_PlanVoidRecoveryEx(1, 4, mana, 0, 0, 0.0f, 0.0f, vz, z, recoverZ,
                                                      6.0f, 0.0f, 0.0f, -1.0f, doneFlip, horiz);
                if (act == JKBSBX_VOIDREC_MHALTTAP) {
                    vz += 3.0f; mana -= 20.0f; doneFlip = 0; halts++; phase = 1;
                } else if (act == JKBSBX_VOIDREC_MFLIP) {
                    vz += 2.0f; mana -= 20.0f; doneFlip = 1; flips++; phase = 1;
                }
            }
            vz = vz * (1.0f - 0.5f * dt) - 4.0f * dt;
            z += vz * dt;
            t += dt;
            if (z > maxZ) maxZ = z;
            if (vz < minVz) minVz = vz;
            if (z >= recoverZ + 0.25f) break;
        }
        assert(halts == 2 && flips >= 1);
        assert(maxZ >= recoverZ + 0.25f);
        assert(minVz > -0.25f);
    }

    /* 2. Under-bridge hover-halt sim: ceilH=0.80, falling under bridge deck while sliding out laterally.
     *    NEVER crosses vz <= -2.00 (safe margin above FALLDEATH -3.0!) and 0 ceiling splatter! */
    {
        float z = 0.0f, vz = -0.10f, mana = 80.0f, t = 0.0f;
        const float recoverZ = 1.60f, ceilH = 0.80f, dt = 0.02f;
        int phase = 0, halts = 0;
        float cdUntil = 0.0f, minVz = vz;

        for (int step = 0; step < 50; step++) { /* 1.0s lateral slide under bridge */
            if (phase == 1) {
                phase = 0;
                cdUntil = t + 0.10f;
            } else if (t >= cdUntil) {
                int act = jkBotSbx_PlanVoidRecoveryEx(1, 4, mana, 0, 0, 0.0f, 0.0f, vz, z, recoverZ,
                                                      ceilH, 0.0f, 0.0f, -1.0f, 0, 1.50f);
                if (act == JKBSBX_VOIDREC_MHALTTAP) {
                    float vzPost = vz + 3.0f;
                    assert(jkBotSbx_CeilingSafeForImpulse(0.0f, 0.0f, vzPost, ceilH, 0.0f, 0.0f, -1.0f, 0.0f) == 1);
                    vz = vzPost;
                    mana -= 20.0f;
                    halts++;
                    phase = 1;
                }
            }
            vz = vz * (1.0f - 0.5f * dt) - 4.0f * dt;
            z += vz * dt;
            t += dt;
            if (vz < minVz) minVz = vz;
        }
        assert(halts >= 1);
        assert(minVz > -2.00f); /* Never even approaches FALLDEATH's -3.0 instant kill! */
    }

    /* 3. Void-mana Speed & drain hysteresis (100/80 nearVoid, 140/100 inLedgeRecovery, ShouldToggleOffInVoidRecovery) */
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(34, 400.0f, 0) == 1); /* Deadly Sight kills immediately */
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(26, 400.0f, 0) == 1); /* Persuasion kills immediately */
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(23, 400.0f, 0) == 1); /* Seeing kills immediately */
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(28, 139.0f, 0) == 1); /* Absorb < 140 kills */
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(28, 140.0f, 0) == 0); /* Absorb >= 140 stays */
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(28, 40.0f,  1) == 0); /* Absorb >= 40 gripped stays */
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(28, 39.0f,  1) == 1); /* Absorb < 40 gripped kills */
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(22, 99.0f,  0) == 1); /* Speed < 100 kills */
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(22, 100.0f, 0) == 0); /* Speed >= 100 stays */
    /* nearVoid 80-mana shutoff across all 5 toggles (22, 28, 23, 26, 34) */
    assert(jkBotSbx_ShouldToggleOffPowerEx(28, 79.0f, 100.0f, 1, 1, 1.5f, 1, 0, 0, 1) == 1);
    assert(jkBotSbx_ShouldToggleOffPowerEx(28, 80.0f, 100.0f, 1, 1, 1.5f, 1, 0, 0, 1) == 0);
    assert(jkBotSbx_ShouldToggleOffPowerEx(23, 79.0f, 100.0f, 1, 1, 1.5f, 0, 0, 1, 1) == 1);
    assert(jkBotSbx_ShouldToggleOffPowerEx(23, 80.0f, 100.0f, 1, 1, 1.5f, 0, 0, 1, 1) == 0);
    assert(jkBotSbx_ShouldToggleOffPowerEx(26, 79.0f, 40.0f,  1, 1, 1.5f, 0, 0, 0, 1) == 1);
    assert(jkBotSbx_ShouldToggleOffPowerEx(26, 80.0f, 40.0f,  1, 1, 1.5f, 0, 0, 0, 1) == 0);
    assert(jkBotSbx_ShouldToggleOffPowerEx(34, 79.0f, 100.0f, 1, 1, 1.5f, 0, 0, 0, 1) == 1);

    /* 4. Blast-safe Dark Side Force Destruction (Bin 33) across all 3 blast profiles */
    assert(near_f(jkBotSbx_DestructionBlastRange(4, 0.70f), 0.70f, 1e-5f));
    assert(near_f(jkBotSbx_DestructionBlastRange(4, 2.00f), 2.00f, 1e-5f));
    assert(near_f(jkBotSbx_DestructionBlastRange(4, 0.00f), 2.00f, 1e-5f)); /* fallback 0.50*rank */
    assert(near_f(jkBotSbx_DestructionBlastRange(3, 5.00f), 1.50f, 1e-5f)); /* invalid >3.0 -> 0.50*rank */

    /* Profile A: range=0.70, immune=0 -> minDist=2.15, needCone=1.75, selfHealth>=45 */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 275.0f, 0, 80.0f, 50.0f, 100.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 3.20f, 2.50f) == 1);
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 275.0f, 0, 80.0f, 44.0f, 100.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 3.20f, 2.50f) == 0); /* selfHP < 45 */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 275.0f, 0, 80.0f, 50.0f, 100.0f,
                                       2.10f, 0.30f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 3.20f, 2.50f) == 0); /* dist < 2.15 */
    /* Profile B: range=2.00, immune=1 (0x53 stock JK1MP/Bespin/JHS) -> minDist=1.65, fwd=1.65, cone=1.45, selfHP exempt! */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 275.0f, 0, 80.0f, 30.0f, 100.0f,
                                       1.65f, 0.30f, 0, 4.0f, 1, 0, 2.00f, 1, 1, 1.65f, 1.45f) == 1);
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 275.0f, 0, 80.0f, 30.0f, 100.0f,
                                       1.60f, 0.30f, 0, 4.0f, 1, 0, 2.00f, 1, 1, 1.65f, 1.45f) == 0); /* dist < 1.65 */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 275.0f, 0, 80.0f, 30.0f, 100.0f,
                                       1.80f, 0.30f, 0, 4.0f, 1, 0, 2.00f, 1, 1, 1.80f, 1.40f) == 0); /* cone < 1.45 */
    /* Profile C: range=2.00, immune=0 -> selfBlast=2.00, minDist=2.55, needCone=2.85, selfHealth>=65! */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 275.0f, 0, 80.0f, 64.0f, 100.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 0, 2.00f, 0, 1, 3.20f, 3.00f) == 0); /* selfHP < 65 */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 275.0f, 0, 80.0f, 70.0f, 100.0f,
                                       2.50f, 0.30f, 0, 4.0f, 1, 0, 2.00f, 0, 1, 3.20f, 3.00f) == 0); /* dist < 2.55 */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 275.0f, 0, 80.0f, 70.0f, 100.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 0, 2.00f, 0, 1, 3.20f, 2.80f) == 0); /* cone < 2.85 */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 275.0f, 0, 80.0f, 70.0f, 100.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 0, 2.00f, 0, 1, 3.20f, 2.90f) == 1);
    /* Vetoes: Absorb, Formal Duel, +-10 deg cone snag, nearVoid 330 vs dry 275/265, aim > 7.5, lateral speed maxDist */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 350.0f, 0, 80.0f, 100.0f, 100.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 1, 0.70f, 0, 1, 3.20f, 2.50f) == 0); /* Absorb */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 1, 350.0f, 0, 80.0f, 100.0f, 100.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 3.20f, 2.50f) == 0); /* formal duel */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 350.0f, 0, 80.0f, 100.0f, 100.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 3.20f, 1.70f) == 0); /* cone snag */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 329.0f, 1, 80.0f, 100.0f, 60.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 3.20f, 2.50f) == 0); /* nearVoid < 330 */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 330.0f, 1, 80.0f, 100.0f, 60.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 3.20f, 2.50f) == 1); /* nearVoid >= 330 */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 264.0f, 0, 80.0f, 100.0f, 80.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 3.20f, 2.50f) == 0); /* <=80 HP < 265 */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 265.0f, 0, 80.0f, 100.0f, 80.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 3.20f, 2.50f) == 1); /* <=80 HP @ 265 */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 274.0f, 0, 80.0f, 100.0f, 100.0f,
                                       3.20f, 0.30f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 3.20f, 2.50f) == 0); /* >80 HP needs 275 */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 300.0f, 0, 80.0f, 100.0f, 100.0f,
                                       3.20f, 0.30f, 0, 7.6f, 1, 0, 0.70f, 0, 1, 3.20f, 2.50f) == 0); /* aim > 7.5 */
    /* Lateral speed maxDist bands: 6.20 (<0.50 or immobile), 5.40 (<=1.35), 4.60 (>1.35) */
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 300.0f, 0, 80.0f, 100.0f, 100.0f,
                                       6.10f, 0.40f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 6.10f, 2.50f) == 1);
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 300.0f, 0, 80.0f, 100.0f, 100.0f,
                                       5.50f, 1.00f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 5.50f, 2.50f) == 0);
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 300.0f, 0, 80.0f, 100.0f, 100.0f,
                                       5.30f, 1.00f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 5.30f, 2.50f) == 1);
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 300.0f, 0, 80.0f, 100.0f, 100.0f,
                                       4.70f, 1.80f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 4.70f, 2.50f) == 0);
    assert(jkBotSbx_DestructionAllowed(4, 0, 1, 1, 0, 0, 0, 300.0f, 0, 80.0f, 100.0f, 100.0f,
                                       4.50f, 1.80f, 0, 4.0f, 1, 0, 0.70f, 0, 1, 4.50f, 2.50f) == 1);
    printf("PASS test_v168_void_mana_fj_chain_and_destruction\n");
}

int main(void) {
    test_sbx_fall_damage_exact_curve();
    test_soft_landing_never_pogos_high_in_midair();
    test_soft_landing_jhs_roof_4_57u_zero_damage_and_airborne_release();
    test_soft_landing_ultra_high_8_9u_shaft_two_stage();
    test_soft_landing_skips_water_and_falldeath_and_harmless_drops();
    test_ceiling_governor_blocks_flat_and_sloped_arch_splatter();
    test_anti_spam_no_flat_combat_fj_and_no_stair_lift_fj();
    test_v166_nav_physics_profile_vanilla_vs_sbx();
    test_v166_void_mana_reserve_and_evasion_guard();
    test_v166_ceiling_aware_under_bridge_void_recovery();
    test_v166_speed_hysteresis_and_toggle_off();
    test_v166_turn_bounded_runway_pit_jump_out_and_slope_skim();
    test_v167_pitch_leveling_academy_dual_variety_and_hook_kick();
    test_v168_void_mana_fj_chain_and_destruction();
    printf("ALL PURE SBX NAV V168 TESTS PASSED\n");
    return 0;
}
"""

VANILLA_GUARD_C_TEMPLATE = r"""
#include <assert.h>
#include <math.h>
#include <stdio.h>

typedef float flex_t;
#define BOT_MAX_DROP 1.70f
#define JKBOT_SBX_ACTIVE 1
#define JKBOTSBX_PURE 1
#include "AI/jkBotSbx.h"

static int g_sbxActive = 0;
static int g_softCap = 1;
static int Bot_SbxActive(void) { return g_sbxActive; }
static BotNavPhysicsProfile Bot_SbxNavPhysicsProfile(void) {
    return jkBotSbx_NavPhysicsProfile(1, g_softCap);
}

__EXTRACTED_ACTIVE_PROF__
__EXTRACTED_MAX_DROP__

int main(void) {
    g_sbxActive = 0;
    BotNavPhysicsProfile pv = Bot_ActiveNavPhysicsProfile();
    assert(fabsf(pv.maxSafeFall - 1.70f) < 1e-6f);
    assert(fabsf(pv.deadEndDrop - 2.15f) < 1e-6f);
    assert(fabsf(pv.maxJumpRise - 1.60f) < 1e-6f);
    assert(pv.allowMflipJumpEdge == 0);
    assert(fabsf(pv.manaFloorNearVoid) < 1e-6f);
    assert(fabsf(Bot_MaxDropLimit() - 1.70f) < 1e-6f);

    g_sbxActive = 1;
    g_softCap = 1;
    assert(fabsf(Bot_MaxDropLimit() - 9.20f) < 1e-6f);
    assert(fabsf(Bot_ActiveNavPhysicsProfile().manaFloorNearVoid - 80.0f) < 1e-6f);
    g_softCap = 0;
    assert(fabsf(Bot_MaxDropLimit() - 3.10f) < 1e-6f);
    printf("PASS test_vanilla_invariance_guard_compiled\n");
    return 0;
}
"""


def extract_fn(text: str, prefix: str) -> str:
    start = 0
    while True:
        idx = text.find(prefix, start)
        assert idx >= 0, f"Missing definition for {prefix!r}"
        semi = text.find(";", idx)
        brace = text.find("{", idx)
        if semi >= 0 and (brace < 0 or semi < brace):
            start = semi + 1
            continue
        assert brace >= 0
        depth = 0
        i = brace
        while i < len(text):
            c = text[i]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return text[idx : i + 1]
            i += 1
        raise ValueError(f"Unclosed brace in {prefix!r}")


def extract_added_file_from_patch(patch_path: Path, rel_path: str) -> str:
    lines = patch_path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    target_hdr = f"+++ b/{rel_path}"
    out: list[str] = []
    in_file = False
    in_hunk = False
    for line in lines:
        if line.startswith("+++ "):
            in_file = line.startswith(target_hdr) and (
                len(line) == len(target_hdr) + 1 or line[len(target_hdr)] in ("\t", "\n", " ")
            )
            in_hunk = False
            continue
        if not in_file:
            continue
        if line.startswith("diff ") or line.startswith("--- "):
            break
        if line.startswith("@@ "):
            in_hunk = True
            continue
        if in_hunk:
            if line.startswith("+"):
                out.append(line[1:])
            elif line.startswith(" "):
                out.append(line[1:])
    assert out, f"Failed to extract {rel_path} from {patch_path}"
    return "".join(out)


def run_pure_c_tests(sbx_h_text: str, label: str) -> str:
    with tempfile.TemporaryDirectory(prefix="sbx-nav-v168-pure-") as tmp:
        work = Path(tmp)
        ai_dir = work / "src/AI"
        ai_dir.mkdir(parents=True)
        (ai_dir / "jkBotSbx.h").write_text(sbx_h_text, encoding="utf-8")
        c_file = work / "test_sbx_nav.c"
        exe = work / "test_sbx_nav"
        c_file.write_text(C_HARNESS, encoding="utf-8")
        subprocess.run(
            [
                "gcc",
                "-std=c11",
                "-O2",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-DJKBOTSBX_PURE",
                f"-I{work / 'src'}",
                str(c_file),
                "-lm",
                "-o",
                str(exe),
            ],
            check=True,
        )
        out = subprocess.check_output([str(exe)], text=True)
        assert "ALL PURE SBX NAV V168 TESTS PASSED" in out, f"{label}: {out}"
        return out


def run_for_tree(tree: Path) -> None:
    src_dir = tree / "src"
    ai_dir = src_dir / "AI"
    for req in ("jkBotSbx.h", "jkBotSbx.inc", "jkBotSbxLoco.inc"):
        assert (ai_dir / req).is_file(), f"Missing {req} in {tree}"
    sbx_h_text = (ai_dir / "jkBotSbx.h").read_text(encoding="utf-8")
    out = run_pure_c_tests(sbx_h_text, tree.name)
    print(f"[{tree.name}] pure tests:\n{out.strip()}")

    jkbot_c = (ai_dir / "jkBot.c").read_text(encoding="utf-8")
    combat_inc = (ai_dir / "jkBotCombat.inc").read_text(encoding="utf-8")
    navigate_inc = (ai_dir / "jkBotNavigate.inc").read_text(encoding="utf-8")
    navigation_inc = (ai_dir / "jkBotNavigation.inc").read_text(encoding="utf-8")
    force_inc = (ai_dir / "jkBotForce.inc").read_text(encoding="utf-8")
    sbx_inc = (ai_dir / "jkBotSbx.inc").read_text(encoding="utf-8")
    loco_inc = (ai_dir / "jkBotSbxLoco.inc").read_text(encoding="utf-8")

    assert '#include "AI/jkBotSbxLoco.inc"' in jkbot_c
    active_prof_fn = extract_fn(jkbot_c, "static inline BotNavPhysicsProfile Bot_ActiveNavPhysicsProfile(void)")
    max_drop_fn = extract_fn(jkbot_c, "static inline flex_t Bot_MaxDropLimit(void)")
    with tempfile.TemporaryDirectory(prefix="sbx-nav-v168-vg-") as tmp:
        work = Path(tmp)
        (work / "src/AI").mkdir(parents=True)
        (work / "src/AI/jkBotSbx.h").write_text(sbx_h_text, encoding="utf-8")
        vg_c = work / "test_vanilla_guard.c"
        vg_exe = work / "test_vanilla_guard"
        vg_c.write_text(
            VANILLA_GUARD_C_TEMPLATE
            .replace("__EXTRACTED_ACTIVE_PROF__", active_prof_fn)
            .replace("__EXTRACTED_MAX_DROP__", max_drop_fn),
            encoding="utf-8",
        )
        subprocess.run(
            ["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", f"-I{work / 'src'}", str(vg_c), "-lm", "-o", str(vg_exe)],
            check=True,
        )
        out2 = subprocess.check_output([str(vg_exe)], text=True)
        print(f"[{tree.name}] {out2.strip()}")

    drop_lethal_fn = extract_fn(jkbot_c, "static int Bot_DropIsLethal(")
    assert "2.15f" in drop_lethal_fn and "Bot_Sbx" not in drop_lethal_fn
    clamp_fn = extract_fn(combat_inc, "static int Bot_ClampCombatMoveAgainstCliff(")
    assert "if (Bot_SbxActive())" in clamp_fn and "Bot_SbxClampCombatMove" in clamp_fn
    for fn_sig in (
        "static int Bot_GroundCorridor(",
        "static int Bot_RunSafeDrop(",
        "static flex_t Bot_Runway(",
        "static inline int Bot_DropSafeForHealth(",
        "static int Bot_UnplannedCliffOrWaterDropEx(",
        "static int Bot_NearLethalDropDir(",
        "static int Bot_NearLethalDrop(",
        "static int Bot_BridgeRailClear(",
    ):
        assert "Bot_SbxActive()" in extract_fn(jkbot_c, fn_sig), f"{fn_sig} missing Bot_SbxActive() guard"
    guard_fn = extract_fn(navigate_inc, "static void Bot_GuardGround(")
    assert "Bot_SbxActive()" in guard_fn and "Bot_SbxGuardGround" in guard_fn
    speed_fn = extract_fn(force_inc, "static void Bot_TryMovementSpeed(")
    assert "Bot_SbxActive()" in speed_fn and "Bot_SbxTryMovementSpeed" in speed_fn
    assert "Bot_SbxActive()" in extract_fn(force_inc, "static flex_t Bot_ForceCost(")
    assert "Bot_SbxActive()" in extract_fn(force_inc, "static int Bot_RequestForce(")
    assert "Bot_SbxDestructionTemplateInfo(" in force_inc
    assert "!Bot_SbxActive()" in force_inc
    assert "Bot_SbxTryForceDestruction(" in sbx_inc
    assert "jkBotSbx_ShouldToggleOffInVoidRecovery(" in loco_inc
    assert "jkBotSbx_PlanVoidRecoveryEx(" in loco_inc
    assert "Bot_MaxDropLimit()" in navigation_inc and "Bot_SbxSelectObjective" in navigation_inc
    assert "Bot_SbxPursuitFallbackNode" in navigation_inc
    assert "Bot_SectorIsRecessedDoorTrack" in navigation_inc
    assert "Bot_InjectThrustEdges" in navigation_inc
    assert "Bot_AvoidOverheadLiftCrush" in navigate_inc
    assert "Bot_AnyLethalTrapDrop" in jkbot_c
    # Verify 8.5 JKU/s inbound-only mid-shaft lift hop ban
    edge_mode_fn = extract_fn(navigation_inc, "static int Bot_EdgeMode(")
    assert "nav.liftForNode[from] && lift->speed>8.5f" in edge_mode_fn
    assert "lift->speed>5.0f" not in edge_mode_fn
    lift_move_fn = extract_fn(navigate_inc, "static int Bot_LiftMove(")
    assert "(lift->speed>8.5f || fabsf(nav.liftRate)>8.5f)" in lift_move_fn
    assert "lift->speed>5.0f" not in lift_move_fn

    for sbx_sig in (
        "static void Bot_SbxPostMoveTick(",
        "static int Bot_SbxForceCombat(",
    ):
        assert "!Bot_SbxActive()" in extract_fn(sbx_inc, sbx_sig)[:300]
    for loco_sig in (
        "static int Bot_SbxSoftLandingTick(",
        "static int Bot_SbxLedgeRecovery(",
        "static int Bot_SbxNeedsLandingManaReserve(",
        "static void Bot_SbxAerialTick(",
        "static int Bot_SbxVoidReserveBlocks(",
        "static int Bot_SbxSelectObjective(",
        "static void Bot_SbxLevelPitch(",
    ):
        assert "!Bot_SbxActive()" in extract_fn(loco_inc, loco_sig)[:350]
    print(f"[{tree.name}] PASS test_vanilla_invariance_guard (source + compiled)")


class SbxNavV168Tests(unittest.TestCase):
    def test_pure_c_physics_soft_landing_ceiling_and_v168_seams_both_patches(self) -> None:
        w_h = extract_added_file_from_patch(WASM_PATCH, "src/AI/jkBotSbx.h")
        n_h = extract_added_file_from_patch(NATIVE_PATCH, "src/AI/jkBotSbx.h")
        self.assertEqual(w_h, n_h, "jkBotSbx.h must be byte-for-byte identical between WASM and Native patches")
        run_pure_c_tests(w_h, "unified-v168.patch")

    def test_sbx_runtime_and_loco_parity_and_vanilla_entry_guards(self) -> None:
        for rel in ("src/AI/jkBotSbx.inc", "src/AI/jkBotSbxLoco.inc"):
            w_f = extract_added_file_from_patch(WASM_PATCH, rel)
            n_f = extract_added_file_from_patch(NATIVE_PATCH, rel)
            self.assertEqual(w_f, n_f, f"{rel} must be byte-for-byte identical between WASM and Native patches")
        w_inc = extract_added_file_from_patch(WASM_PATCH, "src/AI/jkBotSbx.inc")
        w_loco = extract_added_file_from_patch(WASM_PATCH, "src/AI/jkBotSbxLoco.inc")
        self.assertIn("Bot_SbxTryForceDestruction(", w_inc)
        self.assertIn("jkBotSbx_ShouldToggleOffInVoidRecovery(", w_loco)
        self.assertIn("jkBotSbx_PlanVoidRecoveryEx(", w_loco)
        for sbx_sig in ("static void Bot_SbxPostMoveTick(", "static int Bot_SbxForceCombat("):
            self.assertIn("!Bot_SbxActive()", extract_fn(w_inc, sbx_sig)[:300])
        for loco_sig in (
            "static int Bot_SbxSoftLandingTick(",
            "static int Bot_SbxLedgeRecovery(",
            "static int Bot_SbxNeedsLandingManaReserve(",
            "static void Bot_SbxAerialTick(",
            "static int Bot_SbxVoidReserveBlocks(",
            "static int Bot_SbxSelectObjective(",
            "static void Bot_SbxLevelPitch(",
        ):
            self.assertIn("!Bot_SbxActive()", extract_fn(w_loco, loco_sig)[:350])

    def test_compiled_vanilla_nav_profile_invariance_from_patch(self) -> None:
        w_h = extract_added_file_from_patch(WASM_PATCH, "src/AI/jkBotSbx.h")
        patch_text = WASM_PATCH.read_text(encoding="utf-8", errors="replace")
        self.assertIn("+static inline BotNavPhysicsProfile Bot_ActiveNavPhysicsProfile(void)", patch_text)
        idx = patch_text.index("+static inline BotNavPhysicsProfile Bot_ActiveNavPhysicsProfile(void)")
        chunk = []
        braces = 0
        fns = 0
        for ln in patch_text[idx:].splitlines():
            if not ln.startswith("+"):
                break
            body = ln[1:]
            chunk.append(body)
            braces += body.count("{") - body.count("}")
            if "}" in body and braces == 0:
                fns += 1
                if fns == 2:
                    break
        extracted = "\n".join(chunk)
        with tempfile.TemporaryDirectory(prefix="sbx-nav-v168-vg-") as tmp:
            work = Path(tmp)
            (work / "src/AI").mkdir(parents=True)
            (work / "src/AI/jkBotSbx.h").write_text(w_h, encoding="utf-8")
            vg_c = work / "test_vanilla_guard.c"
            vg_exe = work / "test_vanilla_guard"
            vg_c.write_text(
                VANILLA_GUARD_C_TEMPLATE
                .replace("__EXTRACTED_ACTIVE_PROF__", extracted)
                .replace("__EXTRACTED_MAX_DROP__", ""),
                encoding="utf-8",
            )
            subprocess.run(
                ["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", f"-I{work / 'src'}", str(vg_c), "-lm", "-o", str(vg_exe)],
                check=True,
            )
            out = subprocess.check_output([str(vg_exe)], text=True)
            self.assertIn("PASS test_vanilla_invariance_guard_compiled", out)


def main() -> int:
    global WASM_PATCH, NATIVE_PATCH
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, action="append", help="Optional OpenJKDF2 source tree(s) to test directly")
    ap.add_argument("--wasm-patch", type=Path, help="Optional override path to unified-v168.patch")
    ap.add_argument("--native-patch", type=Path, help="Optional override path to bot-competitive-v168.patch")
    args = ap.parse_args()
    if args.wasm_patch:
        WASM_PATCH = args.wasm_patch.resolve()
    if args.native_patch:
        NATIVE_PATCH = args.native_patch.resolve()
    if args.source:
        for tree in args.source:
            run_for_tree(tree.resolve())
        return 0
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(SbxNavV168Tests)
    res = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if res.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
