#!/usr/bin/env python3
"""Comprehensive SBX (Saber Battle X v3.1 + Dual Sabers) C unit test suite.

Compiles with -std=c11 -O2 -Wall -Wextra -Werror against BOTH native (sbx-src)
and WASM (jkweb-sbx-src) trees, verifying:
  1. Auto-detection via bins 142..144 (+ 147 Dual Sabers) & 0% trigger on JK1/MotS
  2. Strict Sabers-Only enforcement (bins 5/9/10 with POWER=0, zero guns/fists/pickups/talisman 62)
  3. Bot_Lilitari Light Staff & Dual Sabers stance selection, maintenance, fallback & combat
  4. Bot_Lilitari Pure RED saber color (color=6, -r.3do vs -dr.3do) via Bin 45 glowcolor.cog
     with strict curItemID==45 gate so Bin 49 (saberdamage) & 50 (toggletrails) are NEVER pressed
  5. SBX Force Saber Throw (Bin 37 = ACTIVATE14) in FF in lieu of Force Lightning (32) / Throw (30),
     Force Push (Bin 38) with enemy Absorb check, and toggleable Force Speed mana discipline
  6. SBX Mobility & Evasion (Front Jedi Flip, Back Handspring, 6-Way Rolls, Flying Kick,
     Midair Force Flip & Force Halt, Reverse Grip Fire2 Hop-Spin) + zero Hook Kick self-freeze
  7. 00_sectordamage.cog hazard sector detection (damageSector + damage >= 20)
"""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import tempfile


PURE_TEST_C = r"""
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "AI/jkBotSbx.h"

static void test_predicates_and_colors(void)
{
    /* Strict sabers-only bins */
    assert(jkBotSbx_IsSaberWeapon(JKBSBX_WEAP_SITH) == 1);
    assert(jkBotSbx_IsSaberWeapon(JKBSBX_WEAP_LONG) == 1);
    assert(jkBotSbx_IsSaberWeapon(JKBSBX_WEAP_SINGLE) == 1);
    for (int w = 1; w <= 10; w++) {
        if (w == 5 || w == 9 || w == 10) assert(!jkBotSbx_IsForbiddenWeapon(w));
        else assert(jkBotSbx_IsForbiddenWeapon(w));
    }
    assert(jkBotSbx_IsForbiddenBin(49) == 1);
    assert(jkBotSbx_IsForbiddenBin(50) == 1);
    assert(jkBotSbx_IsForbiddenBin(62) == 1);
    assert(jkBotSbx_IsForbiddenBin(45) == 0);
    assert(jkBotSbx_IsForbiddenBin(37) == 0);

    /* Model -> weapon mapping */
    assert(jkBotSbx_WeaponFromModel("ls_sabg-r.3do") == JKBSBX_WEAP_SITH);
    assert(jkBotSbx_WeaponFromModel("ls_sabfan-r1.3do") == JKBSBX_WEAP_SITH);
    assert(jkBotSbx_WeaponFromModel("ls_fan-r1.3do") == JKBSBX_WEAP_SITH);
    assert(jkBotSbx_WeaponFromModel("2x_sabg-r.3do") == JKBSBX_WEAP_LONG);
    assert(jkBotSbx_WeaponFromModel("2x_sabfan-y1.3do") == JKBSBX_WEAP_LONG);
    assert(jkBotSbx_WeaponFromModel("2x_fan-g2.3do") == JKBSBX_WEAP_LONG);
    assert(jkBotSbx_WeaponFromModel("sabg-r.3do") == JKBSBX_WEAP_SINGLE);
    assert(jkBotSbx_WeaponFromModel("sabfan-r1.3do") == JKBSBX_WEAP_SINGLE);
    assert(jkBotSbx_WeaponFromModel("bryg.3do") == -1);
    assert(jkBotSbx_WeaponFromModel("strg.3do") == -1);
    /* Stale JKFLAG_SABERON after respawn with unlit hilt mesh -> NOT lit! */
    assert(jkBotSbx_IsLitMesh(JKBSBX_FLAG_SABERON | JKBSBX_FLAG_SABERDAMAGE, "sabg-jerec.3do") == 0);
    assert(jkBotSbx_IsLitMesh(JKBSBX_FLAG_SABERON | JKBSBX_FLAG_SABERDAMAGE, "sabg-sariss.3do") == 0);
    assert(jkBotSbx_IsLitMesh(JKBSBX_FLAG_SABERON | JKBSBX_FLAG_SABERDAMAGE, "ls_sabg.3do") == 0);
    assert(jkBotSbx_IsLitMesh(JKBSBX_FLAG_SABERON | JKBSBX_FLAG_SABERDAMAGE, "sabg-r.3do") == 1);
    assert(jkBotSbx_IsLitMesh(JKBSBX_FLAG_SABERON | JKBSBX_FLAG_SABERDAMAGE, "2x_sabfan-y1.3do") == 1);

    /* Lilitari & T800 identity & default pure RED (6), plus all 13 built-in per-bot SBX defaults */
    assert(jkBotSbx_IsLilitari("Bot_Lilitari") == 1);
    assert(jkBotSbx_IsLilitari("lily") == 1);
    assert(jkBotSbx_IsLilitari("Lilitari") == 1);
    assert(jkBotSbx_IsLilitari("Bot_Boba") == 0);
    assert(jkBotSbx_IsT800("Bot_T800Hybrid") == 1);
    assert(jkBotSbx_IsT800("t800") == 1);
    assert(jkBotSbx_IsT800("Bot_Lilitari") == 0);
    assert(jkBotSbx_ParseColor(NULL, "Bot_Lilitari") == JKBSBX_COLOR_RED);
    assert(jkBotSbx_ParseColor("", "lily") == JKBSBX_COLOR_RED);
    assert(jkBotSbx_ParseColor(NULL, "Bot_T800Hybrid") == JKBSBX_COLOR_RED);
    assert(jkBotSbx_ParseColor("red", "Bot_Unknown") == JKBSBX_COLOR_RED);
    assert(jkBotSbx_ParseColor("dred", "Bot_Lilitari") == JKBSBX_COLOR_DRED);
    assert(jkBotSbx_ParseColor(NULL, "Bot_Unknown") == JKBSBX_COLOR_GREEN);

    /* MPC saber material mapping with & without SBX .mat pack */
    {
        const char *nm = NULL, *side = NULL, *tip = NULL;
        jkBotSbx_MpcColorMats(JKBSBX_COLOR_LBLUE, 1, &nm, &side, &tip);
        assert(!strcmp(nm, "lblue") && !strcmp(side, "saberlblue1.mat") && !strcmp(tip, "saberlblue0.mat"));
        jkBotSbx_MpcColorMats(JKBSBX_COLOR_LBLUE, 0, &nm, &side, &tip);
        assert(!strcmp(nm, "lblue") && !strcmp(side, "saberblue1.mat") && !strcmp(tip, "saberblue0.mat"));
        jkBotSbx_MpcColorMats(JKBSBX_COLOR_DPURPLE, 1, &nm, &side, &tip);
        assert(!strcmp(nm, "dpurple") && !strcmp(side, "saberdpurple1.mat") && !strcmp(tip, "saberdpurple0.mat"));
        jkBotSbx_MpcColorMats(JKBSBX_COLOR_DPURPLE, 0, &nm, &side, &tip);
        assert(!strcmp(nm, "dpurple") && !strcmp(side, "saberpurple1.mat") && !strcmp(tip, "saberpurple0.mat"));
        jkBotSbx_MpcColorMats(JKBSBX_COLOR_SILVER, 1, &nm, &side, &tip);
        assert(!strcmp(nm, "silver") && !strcmp(side, "sabersilver1.mat") && !strcmp(tip, "sabersilver0.mat"));
        jkBotSbx_MpcColorMats(JKBSBX_COLOR_SILVER, 0, &nm, &side, &tip);
        assert(!strcmp(nm, "silver") && !strcmp(side, "saberblue1.mat") && !strcmp(tip, "saberblue0.mat"));
    }

    /* Exact 10-color mesh decoding (Pure RED=6 vs Dark Red=3!) */
    assert(jkBotSbx_MeshColor("sabg-g.3do") == JKBSBX_COLOR_GREEN);
    assert(jkBotSbx_MeshColor("ls_sabg-y.3do") == JKBSBX_COLOR_YELLOW);
    assert(jkBotSbx_MeshColor("2x_sabg-o.3do") == JKBSBX_COLOR_ORANGE);
    assert(jkBotSbx_MeshColor("sabg-dr.3do") == JKBSBX_COLOR_DRED);
    assert(jkBotSbx_MeshColor("ls_sabg-dr.3do") == JKBSBX_COLOR_DRED);
    assert(jkBotSbx_MeshColor("sabgfan-dr1.3do") == JKBSBX_COLOR_DRED);
    assert(jkBotSbx_MeshColor("sabg-b.3do") == JKBSBX_COLOR_BLUE);
    assert(jkBotSbx_MeshColor("ls_sabg-dp.3do") == JKBSBX_COLOR_DPURPLE);
    assert(jkBotSbx_MeshColor("sabg-r.3do") == JKBSBX_COLOR_RED);
    assert(jkBotSbx_MeshColor("ls_sabg-r.3do") == JKBSBX_COLOR_RED);
    assert(jkBotSbx_MeshColor("2x_sabg-r.3do") == JKBSBX_COLOR_RED);
    assert(jkBotSbx_MeshColor("sabgfan-r1.3do") == JKBSBX_COLOR_RED);
    assert(jkBotSbx_MeshColor("ls_fan-r2.3do") == JKBSBX_COLOR_RED);
    assert(jkBotSbx_MeshColor("sabg-lb.3do") == JKBSBX_COLOR_LBLUE);
    assert(jkBotSbx_MeshColor("sabg-p.3do") == JKBSBX_COLOR_PURPLE);
    assert(jkBotSbx_MeshColor("sabg-s.3do") == JKBSBX_COLOR_SILVER);
    assert(jkBotSbx_MeshColor("sabg.3do") == -1);
    assert(jkBotSbx_MeshColor("ls_sabg.3do") == -1);

    /* Color pulse distances */
    assert(jkBotSbx_ColorStepsNeeded(JKBSBX_COLOR_GREEN, JKBSBX_COLOR_RED) == 6);
    assert(jkBotSbx_ColorStepsNeeded(JKBSBX_COLOR_DRED, JKBSBX_COLOR_RED) == 3);
    assert(jkBotSbx_ColorStepsNeeded(JKBSBX_COLOR_RED, JKBSBX_COLOR_RED) == 0);
    assert(jkBotSbx_ColorStepsNeeded(JKBSBX_COLOR_LBLUE, JKBSBX_COLOR_RED) == 9);
}

static void test_stances_and_combat_planner(void)
{
    /* Lilitari selects Weapon 5 (Sith Lightsaber: Light Staff / Dual Sabers) */
    assert(jkBotSbx_TargetWeapon(JKBSBX_STYLE_AUTO, 1, 1, 1, 1, 0) == JKBSBX_WEAP_SITH);
    /* Formal duel forces Weapon 10 (single saber) */
    assert(jkBotSbx_TargetWeapon(JKBSBX_STYLE_AUTO, 1, 1, 1, 1, 1) == JKBSBX_WEAP_SINGLE);
    /* Explicit style overrides */
    assert(jkBotSbx_TargetWeapon(JKBSBX_STYLE_LONG, 1, 1, 1, 1, 0) == JKBSBX_WEAP_LONG);
    assert(jkBotSbx_TargetWeapon(JKBSBX_STYLE_SINGLE, 1, 1, 1, 1, 0) == JKBSBX_WEAP_SINGLE);

    /* Preferred stances for Lilitari: Weapon 5 Light Staff ONLY, ~70% Maul (0) / ~30% Sariss (1)
       (Life 0=Maul, 1=Maul, 2=Sariss, 3=Maul, 4=Maul, 5=Sariss); explicit reverse/boc/dual overrides still work! */
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_AUTO, 1, 1, 1, 0) == JKBSBX_STANCE_MAUL_STAFF);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_AUTO, 1, 1, 1, 1) == JKBSBX_STANCE_MAUL_STAFF);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_AUTO, 1, 1, 1, 2) == JKBSBX_STANCE_SARISS_STAFF);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_AUTO, 1, 1, 1, 3) == JKBSBX_STANCE_MAUL_STAFF);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_DUAL_ANY, 1, 1, 1, 0) == JKBSBX_STANCE_BOC_DUAL);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_DUAL_ANY, 1, 1, 1, 1) == JKBSBX_STANCE_ACADEMY_DUAL);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_DUAL_ANY, 1, 1, 1, 2) == JKBSBX_STANCE_REVERSE_DUAL);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_DUAL_ANY, 1, 1, 1, 3) == JKBSBX_STANCE_BOC_DUAL);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_ACADEMY_DUAL, 1, 1, 1, 0) == JKBSBX_STANCE_ACADEMY_DUAL);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_AUTO, 1, 1, 0, 0) == JKBSBX_STANCE_MAUL_STAFF);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_AUTO, 1, 1, 0, 2) == JKBSBX_STANCE_SARISS_STAFF);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_AUTO, 1, 0, 0, 0) == JKBSBX_STANCE_MAUL_STAFF);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_BOC_DUAL, 1, 1, 1, 0) == JKBSBX_STANCE_BOC_DUAL);
    assert(jkBotSbx_PreferredSithStance(JKBSBX_STYLE_REVERSE_DUAL, 1, 1, 1, 0) == JKBSBX_STANCE_REVERSE_DUAL);

    /* Classify current Weapon 5 (incl. Academy Dual ky_ja.pup BEFORE hasSecondHilt!), Weapon 10, and Weapon 9 stances */
    assert(jkBotSbx_ClassifySithStance(5, JKBSBX_FLAG_SABERON | JKBSBX_FLAG_DUALSABERS | JKBSBX_FLAG_REVERSEGRIP, 1, "ky_rgd.pup") == JKBSBX_STANCE_REVERSE_DUAL);
    assert(jkBotSbx_ClassifySithStance(5, JKBSBX_FLAG_SABERON | JKBSBX_FLAG_DUALSABERS, 1, "ky_ja.pup") == JKBSBX_STANCE_ACADEMY_DUAL);
    assert(jkBotSbx_ClassifySithStance(5, JKBSBX_FLAG_SABERON | JKBSBX_FLAG_DUALSABERS, 1, "ky_bo.pup") == JKBSBX_STANCE_BOC_DUAL);
    assert(jkBotSbx_ClassifySithStance(5, JKBSBX_FLAG_SABERON | JKBSBX_FLAG_DUALSABERS, 0, "ky_ls2.pup") == JKBSBX_STANCE_SARISS_STAFF);
    assert(jkBotSbx_ClassifySithStance(5, JKBSBX_FLAG_SABERON | JKBSBX_FLAG_DUALSABERS, 0, "ky_ls.pup") == JKBSBX_STANCE_MAUL_STAFF);
    assert(jkBotSbx_ClassifyStance(10, JKBSBX_FLAG_SABERON, 0, "ky.pup") == JKBSBX_SINGLE_CLASSIC);
    assert(jkBotSbx_ClassifyStance(10, JKBSBX_FLAG_SABERON, 0, "misc\\pup\\ky_ext.pup") == JKBSBX_SINGLE_KYLE);
    assert(jkBotSbx_ClassifyStance(10, JKBSBX_FLAG_SABERON, 0, "ky_nk.pup") == JKBSBX_SINGLE_NINJA);
    assert(jkBotSbx_ClassifyStance(10, JKBSBX_FLAG_SABERON, 0, "ky_je.pup") == JKBSBX_SINGLE_JEREC);
    assert(jkBotSbx_ClassifyStance(10, JKBSBX_FLAG_SABERON, 0, "ky_sa.pup") == JKBSBX_SINGLE_SARISS);
    assert(jkBotSbx_ClassifyStance(10, JKBSBX_FLAG_SABERON, 0, "ky_ls.pup") == JKBSBX_STANCE_UNKNOWN);
    assert(jkBotSbx_ClassifyStance(9, JKBSBX_FLAG_SABERON, 0, "ky_ext.pup") == JKBSBX_LONG_KYLE);
    assert(jkBotSbx_ClassifyStance(9, JKBSBX_FLAG_SABERON, 0, "ky_nk.pup") == JKBSBX_LONG_NINJA);
    assert(jkBotSbx_ClassifyStance(9, JKBSBX_FLAG_SABERON, 0, "ky_je.pup") == JKBSBX_LONG_JEREC);
    assert(jkBotSbx_ClassifyStance(9, JKBSBX_FLAG_SABERON, 0, "ky_sa.pup") == JKBSBX_LONG_SARISS);
    assert(jkBotSbx_ClassifyStance(9, JKBSBX_FLAG_SABERON, 0, "misc/pup/ky.pup") == JKBSBX_LONG_CLASSIC);
    assert(jkBotSbx_ClassifyStance(9, JKBSBX_FLAG_SABERON, 0, "sky.pup") == JKBSBX_STANCE_UNKNOWN);

    /* All 13 per-bot built-in SBX defaults + Lilitari Light Staff ONLY (70% Maul 0 / 30% Sariss 1) */
    {
        jkBotSbxLoadoutPlan lp;
        const int expectLily[6] = {0, 0, 1, 0, 0, 1};
        for (int life = 0; life < 6; life++) {
            jkBotSbx_ResolveLoadout(JKBSBX_STYLE_AUTO, "Bot_Lilitari", NULL, 1, 1, 1, 1, 1, life, 0, &lp);
            assert(lp.weapon == JKBSBX_WEAP_SITH && lp.stance == expectLily[life] && lp.color == JKBSBX_COLOR_RED);
        }
        /* Explicit dual override STILL works for Lilitari when requested */
        jkBotSbx_ResolveLoadout(JKBSBX_STYLE_REVERSE_DUAL, "Bot_Lilitari", NULL, 1, 1, 1, 1, 1, 0, 0, &lp);
        assert(lp.weapon == 5 && lp.stance == 3 && lp.color == 6);
        jkBotSbx_ResolveLoadout(JKBSBX_STYLE_BOC_DUAL, "Bot_Lilitari", NULL, 1, 1, 1, 1, 1, 0, 0, &lp);
        assert(lp.weapon == 5 && lp.stance == 2 && lp.color == 6);
        /* Lilitari without retargeting uses exact same Light Staff weighting (0, 0, 1) */
        jkBotSbx_ResolveLoadout(JKBSBX_STYLE_AUTO, "Bot_Lilitari", NULL, 1, 1, 1, 1, 0, 0, 0, &lp);
        assert(lp.weapon == 5 && lp.stance == 0 && lp.color == 6);
        jkBotSbx_ResolveLoadout(JKBSBX_STYLE_AUTO, "Bot_Lilitari", NULL, 1, 1, 1, 1, 0, 2, 0, &lp);
        assert(lp.weapon == 5 && lp.stance == 1 && lp.color == 6);

        const struct { const char *name; int wep, stance, color; } roster[] = {
            {"Bot_T800Hybrid",   5, JKBSBX_STANCE_BOC_DUAL,     JKBSBX_COLOR_RED},
            {"Bot_JanOrs",      10, JKBSBX_SINGLE_KYLE,         JKBSBX_COLOR_BLUE},
            {"Bot_Yun",          9, JKBSBX_LONG_NINJA,          JKBSBX_COLOR_YELLOW},
            {"Bot_BobaFett",     9, JKBSBX_LONG_KYLE,           JKBSBX_COLOR_ORANGE},
            {"Bot_Red",          5, JKBSBX_STANCE_BOC_DUAL,     JKBSBX_COLOR_RED},
            {"Bot_Lilivane",     5, JKBSBX_STANCE_REVERSE_DUAL, JKBSBX_COLOR_PURPLE},
            {"Bot_BiddyBlas",    5, JKBSBX_STANCE_MAUL_STAFF,   JKBSBX_COLOR_GREEN},
            {"Bot_CrownBraid",  10, JKBSBX_SINGLE_SARISS,       JKBSBX_COLOR_SILVER},
            {"Bot_Vader",       10, JKBSBX_SINGLE_JEREC,        JKBSBX_COLOR_DRED},
            {"Bot_LordVader",   10, JKBSBX_SINGLE_JEREC,        JKBSBX_COLOR_DRED},
            {"Bot_Luke",        10, JKBSBX_SINGLE_CLASSIC,      JKBSBX_COLOR_GREEN},
            {"Bot_MaraJade",    10, JKBSBX_SINGLE_NINJA,        JKBSBX_COLOR_PURPLE},
            {"Bot_EmperorsHnd", 10, JKBSBX_SINGLE_NINJA,        JKBSBX_COLOR_PURPLE},
            {"Bot_DarkMara",     5, JKBSBX_STANCE_SARISS_STAFF, JKBSBX_COLOR_DPURPLE},
        };
        for (unsigned i = 0; i < sizeof(roster) / sizeof(roster[0]); i++) {
            jkBotSbx_ResolveLoadout(JKBSBX_STYLE_AUTO, roster[i].name, NULL, 1, 1, 1, 1, 1, 0, 0, &lp);
            assert(lp.weapon == roster[i].wep && lp.stance == roster[i].stance && lp.color == roster[i].color);
        }

        /* T800's red single fallback and explicit overrides. */
        jkBotSbx_ResolveLoadout(0, "Bot_T800Hybrid", NULL, 1,1,1,1,0,0,0, &lp);
        assert(lp.weapon == 10 && lp.stance == JKBSBX_SINGLE_JEREC && lp.color == 6);
        jkBotSbx_ResolveLoadout(JKBSBX_STYLE_SINGLE_JEREC, "t800", NULL, 1,1,1,1,1,0,0, &lp);
        assert(lp.weapon == 10 && lp.stance == JKBSBX_SINGLE_JEREC && lp.color == 6);
        jkBotSbx_ResolveLoadout(JKBSBX_STYLE_ACADEMY_DUAL, "t800", "blue", 1,1,1,1,1,1,0, &lp);
        assert(lp.weapon == 5 && lp.stance == JKBSBX_STANCE_ACADEMY_DUAL && lp.color == JKBSBX_COLOR_BLUE);

        /* Explicit JK_BOT_SBX_STYLE tokens (all 15 new + legacy tokens) */
        const struct { const char *tok; int wep, stance; } styles[] = {
            {"single-classic", 10, 0}, {"single-kyle", 10, 1}, {"single-ninja", 10, 2},
            {"single-jerec",   10, 3}, {"single-sariss", 10, 4},
            {"long-kyle",       9, 0}, {"long-ninja", 9, 1}, {"long-jerec", 9, 2},
            {"long-sariss",     9, 3}, {"long-classic", 9, 4},
            {"staff-maul",      5, 0}, {"staff-sariss", 5, 1},
            {"dual-boc",        5, 2}, {"dual-reverse", 5, 3},
            {"dual-ja",         5, 4}, {"ja", 5, 4}, {"academy", 5, 4}, {"dual-academy", 5, 4},
            {"lily-staff",      5, 0},
            {"reverse",         5, 3}, {"boc", 5, 2}, {"dual", 5, 2},
            {"staff",           5, 0}, {"maul", 5, 0}, {"sariss", 5, 1},
            {"single",         10, 0}, {"long", 9, 0},
        };
        for (unsigned i = 0; i < sizeof(styles) / sizeof(styles[0]); i++) {
            int sp = jkBotSbx_ParseStyle(styles[i].tok);
            assert(sp != JKBSBX_STYLE_AUTO);
            jkBotSbx_ResolveLoadout(sp, "Bot_Unknown", NULL, 1, 1, 1, 1, 1, 0, 0, &lp);
            assert(lp.weapon == styles[i].wep && lp.stance == styles[i].stance);
        }
        assert(jkBotSbx_ParseStyle("auto") == JKBSBX_STYLE_AUTO);
        /* Explicit colorEnv overrides bot default */
        jkBotSbx_ResolveLoadout(JKBSBX_STYLE_AUTO, "Bot_JanOrs", "silver", 1, 1, 1, 1, 1, 0, 0, &lp);
        assert(lp.color == JKBSBX_COLOR_SILVER);
    }

    /* Weapon 9 (Long, 0.246 JKU 2x reach) vs Weapon 10 (Single, 0.123 JKU) Carbon High combat polish */
    {
        jkBotSbxAttackPlan p9, p10;
        /* 1. test_kystab2_analog_walk_speed_invariant:
         *    W9 at dist=0.41f and W10 at dist=0.32f output analog +-0.35f FAST=0 KYstab2 (works w/ Force Speed ON!). */
        jkBotSbx_PlanSaberAttackEx(JKBSBX_WEAP_LONG, JKBSBX_LONG_NINJA, 0.41f, 0.14f, 0.0f,
                                   1, 0, 0, 0, 0, 0, 1, 0, 1, 0.50f, 0.96f, 0.80f, 100.0f, 100.0f, 10, 0, 0, &p9);
        assert(p9.fire == 1 && p9.alternate == 1 && p9.wantFast == 0 && fabsf(p9.wantForward - (-0.35f)) < 0.001f);
        assert(fabsf(p9.wantForward * 4.5f * 0.5f) <= 1.9f);
        jkBotSbx_PlanSaberAttackEx(JKBSBX_WEAP_LONG, JKBSBX_LONG_NINJA, 0.41f, 0.14f, 0.0f,
                                   1, 0, 0, 0, 0, 0, 1, 0, 1, 0.05f, 0.96f, 0.80f, 100.0f, 100.0f, 10, 0, 0, &p9);
        assert(p9.fire == 1 && p9.alternate == 1 && p9.wantFast == 0 && fabsf(p9.wantForward - 0.35f) < 0.001f);
        assert(fabsf(p9.wantForward * 4.5f) <= 3.9f);
        jkBotSbx_PlanSaberAttackEx(JKBSBX_WEAP_SINGLE, JKBSBX_SINGLE_JEREC, 0.32f, 0.14f, 0.0f,
                                   1, 0, 0, 0, 0, 0, 1, 0, 1, 0.40f, 0.96f, 0.80f, 100.0f, 100.0f, 10, 0, 0, &p10);
        assert(p10.fire == 1 && p10.alternate == 1 && p10.wantFast == 0 && fabsf(p10.wantForward - (-0.35f)) < 0.001f);
        jkBotSbx_PlanSaberAttackEx(JKBSBX_WEAP_SINGLE, JKBSBX_SINGLE_JEREC, 0.42f, 0.14f, 0.0f,
                                   1, 0, 0, 0, 0, 0, 1, 0, 1, 0.0f, 0.96f, 0.80f, 100.0f, 100.0f, 10, 0, 0, &p10);
        assert(p10.fire == 0); /* 0.42 out of Single range, in Long range! */

        /* 2. test_longsaber_never_charges_into_pocket: W9 at dist=0.24f outputs KYsabrb1/b2 (-1.0f, 0, FAST=1, FIRE1)! */
        jkBotSbx_PlanSaberAttackEx(JKBSBX_WEAP_LONG, JKBSBX_LONG_KYLE, 0.24f, 0.14f, 0.0f,
                                   1, 0, 0, 0, 0, 1, 1, 0, 1, 0.30f, 0.96f, 0.90f, 100.0f, 100.0f, 10, 0, 0, &p9);
        assert(p9.fire == 1 && p9.alternate == 0 && p9.wantForward == -1.0f && p9.wantSlide == 0.0f && p9.wantFast == 1);

        /* Weapon 9 Saber Throw reaches up to 1.06 JKU (1.02 JKU allowed for Long, blocked for Single) */
        assert(jkBotSbx_SaberThrowAllowed(JKBSBX_WEAP_LONG, 0, 0, 1, 200.0f, 8, 0,
                                          1.02f, 6.0f, 1, 0, 0, 1, 100.0f, 0.0f, 0) == 1);
        assert(jkBotSbx_SaberThrowAllowed(JKBSBX_WEAP_SINGLE, 0, 0, 1, 200.0f, 8, 0,
                                          1.02f, 6.0f, 1, 0, 0, 1, 100.0f, 0.0f, 0) == 0);
        /* Weapon 10 Single: Jerec Shred (FIRE2) vs frontal guard, Qui-Gon Double Slash vs immobile, Cyclone vs 2 foes */
        jkBotSbx_PlanSaberAttack(JKBSBX_WEAP_SINGLE, JKBSBX_SINGLE_JEREC, 0.28f, 0.14f, 0.0f,
                                 1, 0, 1, 0, 0, 1, 1, 0, 1, &p10);
        assert(p10.fire == 1 && p10.alternate == 1 && p10.wantForward == 0.0f && p10.wantSlide == 1.0f);
        jkBotSbx_PlanSaberAttack(JKBSBX_WEAP_SINGLE, JKBSBX_SINGLE_JEREC, 0.28f, 0.14f, 0.0f,
                                 1, 0, 0, 1, 0, 0, 1, 0, 1, &p10);
        assert(p10.fire == 1 && p10.alternate == 1 && p10.wantForward == 1.0f && p10.wantFast == 1);
        jkBotSbx_PlanSaberAttack(JKBSBX_WEAP_SINGLE, JKBSBX_SINGLE_KYLE, 0.26f, 0.14f, 0.0f,
                                 1, 0, 0, 0, 0, 0, 2, 1, 1, &p10);
        assert(p10.fire == 1 && p10.alternate == 0 && p10.wantSpin == 1);
    }

    /* Reverse Grip Dual Hop-Spin (~18%, swingCount % 5 == 4), suppressed nearHazard, plus rg_highlow/rg_catch! */
    jkBotSbxAttackPlan p;
    jkBotSbx_PlanSaberAttackEx(JKBSBX_WEAP_SITH, JKBSBX_STANCE_REVERSE_DUAL, 0.28f, 0.14f, 0.12f,
                               1, 0, 0, 0, 0, 1, 1, 0, 1, 0.0f, 0.96f, 0.80f, 100.0f, 100.0f, 10, 4, 0, &p);
    assert(p.fire == 1 && p.alternate == 1);
    jkBotSbx_PlanSaberAttackEx(JKBSBX_WEAP_SITH, JKBSBX_STANCE_REVERSE_DUAL, 0.28f, 0.14f, 0.12f,
                               1, 0, 0, 0, 1, 1, 1, 0, 1, 0.0f, 0.96f, 0.80f, 100.0f, 100.0f, 10, 4, 0, &p);
    assert(p.fire == 1 && p.alternate == 0);
    jkBotSbx_PlanSaberAttackEx(JKBSBX_WEAP_SITH, JKBSBX_STANCE_REVERSE_DUAL, 0.38f, 0.14f, 0.0f,
                               1, 0, 0, 0, 0, 0, 1, 0, 1, 0.0f, 0.96f, 0.80f, 100.0f, 100.0f, 10, 0, 0, &p);
    assert(p.fire == 1 && p.alternate == 0 && p.wantForward == 0.0f && p.wantSlide == 0.0f); /* rg_highlow 0.410 c2c */
    jkBotSbx_PlanSaberAttackEx(JKBSBX_WEAP_SITH, JKBSBX_STANCE_REVERSE_DUAL, 0.28f, 0.14f, 0.0f,
                               1, 0, 0, 0, 0, 0, 1, 0, 1, 0.45f, 0.96f, 0.80f, 100.0f, 100.0f, 10, 1, 0, &p);
    assert(p.fire == 1 && p.alternate == 0 && p.wantForward == -1.0f && p.wantSlide == 0.0f); /* rg_catch 0.373 c2c */

    /* Cyclone Spin (|rotVel.y| > 200 + standing + FIRE1) when surrounded by >=2 foes */
    jkBotSbx_PlanSaberAttack(JKBSBX_WEAP_SITH, JKBSBX_STANCE_REVERSE_DUAL, 0.24f, 0.14f, 0.0f,
                             1, 0, 0, 0, 0, 0, 2, 1, 1, &p);
    assert(p.fire == 1 && p.alternate == 0 && p.wantSpin == 1 && p.wantForward == 0.0f && p.wantSlide == 0.0f);

    /* 3. test_staff_fire2_never_triggers_midair_ls_stab: Staff (0/1) grounded AND midair FIRE2 ALWAYS wantForward==0! */
    for (int st = 0; st <= 1; st++) {
        for (int grd = 0; grd <= 1; grd++) {
            for (int sc = 0; sc < 6; sc++) {
                for (int i = 0; i < 20; i++) {
                    float d = 0.15f + i * 0.02f;
                    for (int g = 0; g <= 1; g++) {
                        for (int imm = 0; imm <= 1; imm++) {
                            jkBotSbx_PlanSaberAttackEx(JKBSBX_WEAP_SITH, st, d, 0.14f, 0.0f,
                                                       grd, 0, g, imm, 0, 1, 1, 0, 1, 0.0f, 0.96f, 0.80f,
                                                       100.0f, 100.0f, 10, sc, 0, &p);
                            if (p.fire && p.alternate) {
                                assert(p.overrideAxes == 1 && p.wantFast == 1 && p.wantForward == 0.0f && p.pulseSingleTick == 1);
                            }
                        }
                    }
                }
            }
        }
    }

    /* 4. test_dual_saber_attack_variety (v167): Boc, Academy Dual, and Reverse-Grip each emit >= 5 distinct attack patterns! */
    {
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
                        jkBotSbx_PlanSaberAttackEx(JKBSBX_WEAP_SITH, dualStances[si], dists[di], 0.14f, 0.0f,
                                                   1, 0, (sc % 3 == 0), (sc == 19), 0, 1, (sc == 18 ? 2 : 1), 1, 1,
                                                   closes[ci], 0.96f, 0.85f, 100.0f, 100.0f, 10, sc, 0, &p);
                        if (!p.fire) continue;
                        int b = p.alternate ? 1
                              : p.wantSlide > 0.1f ? 2
                              : p.wantSlide < -0.1f ? 3
                              : p.wantForward < -0.1f ? 4
                              : p.wantForward > 0.1f ? 5
                              : p.wantSpin != 0 ? 6 : 7;
                        mask |= (1u << b);
                    }
                }
            }
            int distinct = 0;
            for (int b = 1; b <= 7; b++) if (mask & (1u << b)) distinct++;
            assert(distinct >= 6);
        }
    }

    /* 5. test_hook_kick_gates_and_3rd_party_veto (v167 relaxed envelope & 5 triggers) */
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 5.0f, 0.19f, 0.0f, 0.95f, 0.0f, 0.90f, 1, 0, 100.0f, 40.0f, 200.0f, 0.2f, 0, 0, 0.0f) == 1); /* finisher <= 45 HP */
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 0.55f, 0.19f, 0.0f, 0.95f, 0.0f, 0.90f, 1, 0, 100.0f, 20.0f, 200.0f, 0.2f, 0, 0, 0.0f) == 0); /* 3rd party <=0.60 veto */
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 0.90f, 0.28f, 0.0f, 0.85f, 0.0f, 0.90f, 1, 0, 100.0f, 20.0f, 200.0f, 0.2f, 0, 0, 0.0f) == 1); /* 3rd party at 0.90u allowed! */
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 5.0f, 0.32f, 0.0f, 0.95f, 0.0f, 0.90f, 1, 0, 100.0f, 20.0f, 200.0f, 0.2f, 0, 0, 0.0f) == 0); /* too far (>0.30) */
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 5.0f, 0.19f, 0.16f, 0.95f, 0.0f, 0.90f, 1, 0, 100.0f, 20.0f, 200.0f, 0.2f, 0, 0, 0.0f) == 0); /* dz > 0.14 veto */
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 5.0f, 0.28f, 0.0f, 0.85f, 0.0f, 0.85f, 1, 0, 100.0f, 90.0f, 0.0f, 0.1f, 1, 0, 0.0f) == 2); /* 0-mana ledge ringout */
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 5.0f, 0.25f, 0.0f, 0.85f, 0.0f, 0.70f, 1, 0, 100.0f, 90.0f, 200.0f, 0.1f, 0, 0, 0.0f) == 3); /* immediate guard break */
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 5.0f, 0.25f, 0.0f, 0.85f, 0.0f, 0.20f, 0, 1, 100.0f, 90.0f, 200.0f, 0.0f, 0, 0, 0.0f) == 4); /* immobile punish */
    assert(jkBotSbx_EvalHookKick(1, 0, 0, 0, 0, 1, 5.0f, 0.24f, 0.0f, 0.85f, 0.0f, 0.20f, 0, 0, 40.0f, 90.0f, 200.0f, 0.0f, 0, 0, 0.0f) == 5); /* close low-HP peel */

    /* 6. test_flying_kick_lead_and_foot_offset */
    /* P_self(0.16).z - P_target(0.16).z == +0.13f and horizDist(0.16) == 0.18f -> FIRE! */
    assert(jkBotSbx_EvalFlyingKick(0, 0, 0, 0, 0, 1,
                                   0.0f, 0.0f, 0.13f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f,
                                   0.0f, 0.25f, 0.0f, 0.0f, 0.0f, 0.0f) == 1);
    /* t=0 dist=0.22f but fast flyby overshoots to ~0.40f at t=+0.16s -> VETO! */
    assert(jkBotSbx_EvalFlyingKick(0, 0, 0, 0, 0, 1,
                                   0.0f, 0.0f, 0.13f, 0.0f, 4.2f, 0.0f, 0.0f, 1.0f,
                                   0.0f, 0.22f, 0.0f, 0.0f, 0.0f, 0.0f) == 0);

    /* Curved Saber Throw plane gate (|predDz| <= 0.18f), frontal blocker curve & Boc/RG cap */
    {
        jkBotSbxThrowPlan tp;
        /* Out of horizontal plane (dz=0.25 > 0.18) -> VETO! */
        jkBotSbx_PlanSaberThrow(JKBSBX_WEAP_SITH, JKBSBX_STANCE_MAUL_STAFF, 0, 0, 1, 200.0f, 8,
                                0.72f, 5.0f, 1, 0.0f, 0.25f, 0.0f, 0, 1, 0, 0.30f, 100.0f, 0.0f, 1, 1, 0, 0, &tp);
        assert(tp.fire == 0);
        /* Frontal blocker in-plane -> curved saberthrowl (fwd=0, slide=-1, curveSide=+1) */
        jkBotSbx_PlanSaberThrow(JKBSBX_WEAP_SITH, JKBSBX_STANCE_MAUL_STAFF, 0, 0, 1, 200.0f, 8,
                                0.70f, 5.0f, 1, 0.0f, 0.05f, 0.0f, 0, 1, 1, 0.85f, 100.0f, 0.0f, 1, 1, 0, 0, &tp);
        assert(tp.fire == 1 && tp.dir == JKBSBX_THROW_LEFT && tp.wantSlide == -1.0f && tp.curveSide == 1);
        /* Wall on right -> falls over to saberthrowr (fwd=0, slide=+1, curveSide=-1) */
        jkBotSbx_PlanSaberThrow(JKBSBX_WEAP_SITH, JKBSBX_STANCE_MAUL_STAFF, 0, 0, 1, 200.0f, 8,
                                0.70f, 5.0f, 1, 0.0f, 0.05f, 0.0f, 0, 1, 1, 0.85f, 100.0f, 0.0f, 1, 0, 0, 0, &tp);
        assert(tp.fire == 1 && tp.dir == JKBSBX_THROW_RIGHT && tp.wantSlide == 1.0f && tp.curveSide == -1);
        /* Boc/RG Dual skips Saber Throw when targetHealth > 50 (1-hit cap!) */
        jkBotSbx_PlanSaberThrow(JKBSBX_WEAP_SITH, JKBSBX_STANCE_BOC_DUAL, 0, 0, 1, 200.0f, 8,
                                0.75f, 5.0f, 1, 0.0f, 0.0f, 0.0f, 0, 1, 0, 0.30f, 80.0f, 0.0f, 1, 1, 0, 0, &tp);
        assert(tp.fire == 0);
    }
}

static void test_saberthrow_push_and_evasion(void)
{
    /* Force Saber Throw replaces Force Lightning (32) and Force Throw (30) in SBX FF ONLY */
    assert(jkBotSbx_ForceReplacedBySaberThrow(32, 1, 1, 1) == 1);
    assert(jkBotSbx_ForceReplacedBySaberThrow(30, 1, 1, 1) == 1);
    assert(jkBotSbx_ForceReplacedBySaberThrow(37, 1, 1, 1) == 0);
    assert(jkBotSbx_ForceReplacedBySaberThrow(38, 1, 1, 1) == 0);
    assert(jkBotSbx_ForceReplacedBySaberThrow(31, 1, 1, 1) == 0);
    assert(jkBotSbx_ForceReplacedBySaberThrow(32, 0, 1, 1) == 0); /* stock JK1/MotS unaffected! */
    assert(jkBotSbx_ForceReplacedBySaberThrow(30, 0, 1, 1) == 0);
    assert(jkBotSbx_ForceReplacedBySaberThrow(32, 1, 0, 1) == 0); /* NF */

    /* Rank-scaled costs (weap_sithsaber.cog:727-729: rank<=1 -> 30, rank==2 -> 70, rank>=3 -> 100) */
    assert(fabsf(jkBotSbx_SaberThrowCost(1) - 30.0f) < 0.01f);
    assert(fabsf(jkBotSbx_SaberThrowCost(2) - 70.0f) < 0.01f);
    assert(fabsf(jkBotSbx_SaberThrowCost(3) - 100.0f) < 0.01f);
    assert(fabsf(jkBotSbx_SaberThrowCost(8) - 100.0f) < 0.01f);

    /* Saber Throw allowed at 0.72 JKU, even if enemy is Absorbing (bypasses Absorb!) */
    assert(jkBotSbx_SaberThrowAllowed(JKBSBX_WEAP_SITH, 0, 0, 1, 200.0f, 8, 0,
                                      0.72f, 6.0f, 1, 1, 0, 1, 100.0f, 0.0f, 0) == 1);
    /* Blocked if out of range (> 0.95 for Sith saber), bad aim (> 14 deg), no LOS, drawing, or low mana */
    assert(jkBotSbx_SaberThrowAllowed(JKBSBX_WEAP_SITH, 0, 0, 1, 200.0f, 8, 0,
                                      1.10f, 6.0f, 1, 0, 0, 1, 100.0f, 0.0f, 0) == 0);
    assert(jkBotSbx_SaberThrowAllowed(JKBSBX_WEAP_SITH, 0, 0, 1, 200.0f, 8, 0,
                                      0.72f, 25.0f, 1, 0, 0, 1, 100.0f, 0.0f, 0) == 0);
    assert(jkBotSbx_SaberThrowAllowed(JKBSBX_WEAP_SITH, 0, 0, 1, 200.0f, 8, 0,
                                      0.72f, 6.0f, 0, 0, 0, 1, 100.0f, 0.0f, 0) == 0);
    assert(jkBotSbx_SaberThrowAllowed(JKBSBX_WEAP_SITH, 1, 0, 1, 200.0f, 8, 0,
                                      0.72f, 6.0f, 1, 0, 0, 1, 100.0f, 0.0f, 0) == 0);
    assert(jkBotSbx_SaberThrowAllowed(JKBSBX_WEAP_SITH, 0, 0, 1, 80.0f, 8, 0,
                                      0.72f, 6.0f, 1, 0, 0, 1, 100.0f, 0.0f, 0) == 0);
    /* Blocked at 80 mana even if surge flag set (SBX surges refill mana once, no infinite mana!) */
    assert(jkBotSbx_SaberThrowAllowed(JKBSBX_WEAP_SITH, 0, 0, 1, 80.0f, 8, 1,
                                      0.72f, 6.0f, 1, 0, 0, 1, 100.0f, 0.0f, 0) == 0);
    /* Respects Absorb reserve (+25) when self Absorb is down and mana < cost + 25 */
    assert(jkBotSbx_SaberThrowAllowed(JKBSBX_WEAP_SITH, 0, 0, 1, 110.0f, 8, 0,
                                      0.72f, 6.0f, 1, 0, 1, 1, 100.0f, 0.0f, 0) == 0);
    /* Blocked in formal duel */
    assert(jkBotSbx_SaberThrowAllowed(JKBSBX_WEAP_SINGLE, 0, 0, 1, 200.0f, 8, 0,
                                      0.72f, 6.0f, 1, 0, 0, 1, 100.0f, 0.0f, 1) == 0);

    /* Force Push (Bin 38) ledge tiers:
       - Tier 2 lethal ringout: 60 mana, <=28 deg cone!
       - Tier 1 high-ledge knockoff: 80 mana!
       - Tier 0 routine close spacing: 150 mana (or 80 mana at selfHealth < 35)!
       - Always blocked by enemy Absorb and aim > 28 deg! */
    assert(jkBotSbx_PushAllowed(4, 0, 1, 200.0f, 8, 0, 0.65f, 10.0f, 1, 1, 2, 80.0f, 0) == 0);
    assert(jkBotSbx_PushAllowed(4, 0, 1, 60.0f,  8, 0, 0.85f, 27.0f, 1, 0, 2, 80.0f, 0) == 1);
    assert(jkBotSbx_PushAllowed(4, 0, 1, 60.0f,  8, 0, 0.85f, 30.0f, 1, 0, 2, 80.0f, 0) == 0);
    assert(jkBotSbx_PushAllowed(4, 0, 1, 70.0f,  8, 0, 0.85f, 20.0f, 1, 0, 1, 80.0f, 0) == 0);
    assert(jkBotSbx_PushAllowed(4, 0, 1, 80.0f,  8, 0, 0.85f, 20.0f, 1, 0, 1, 80.0f, 0) == 1);
    assert(jkBotSbx_PushAllowed(4, 0, 1, 120.0f, 8, 0, 0.45f, 10.0f, 1, 0, 0, 80.0f, 0) == 0);
    assert(jkBotSbx_PushAllowed(4, 0, 1, 150.0f, 8, 0, 0.45f, 10.0f, 1, 0, 0, 80.0f, 0) == 1);
    assert(jkBotSbx_PushAllowed(4, 0, 1, 80.0f,  8, 0, 0.65f, 10.0f, 1, 0, 0, 30.0f, 0) == 1);

    /* v168 Force Speed ON/OFF hysteresis (60 roam, 45 chase, 100/80 nearVoid, 140/100 inLedgeRecovery) */
    assert(jkBotSbx_WantSpeedOn(45.0f, 100.0f, 1, 0) == 1);
    assert(jkBotSbx_WantSpeedOn(44.0f, 100.0f, 1, 0) == 0);
    assert(jkBotSbx_WantSpeedOn(60.0f, 100.0f, 0, 0) == 1);
    assert(jkBotSbx_WantSpeedOn(59.0f, 100.0f, 0, 0) == 0);
    assert(jkBotSbx_WantSpeedOn(140.0f, 100.0f, 0, 1) == 1);
    assert(jkBotSbx_WantSpeedOn(139.0f, 100.0f, 0, 1) == 0);
    assert(jkBotSbx_WantSpeedOnEx(99.0f,  100.0f, 1, 0, 1) == 0); /* near void needs >=100 */
    assert(jkBotSbx_WantSpeedOnEx(100.0f, 100.0f, 1, 0, 1) == 1);

    /* All 5 SBX toggleable Force mana drains (22, 23, 26, 28, 34) shut off cleanly */
    assert(jkBotSbx_ShouldToggleOffPower(22, 30.0f,  100.0f, 1, 1, 1.5f, 0, 0, 0) == 0); /* chase >0.95u keeps Speed ON >=25 */
    assert(jkBotSbx_ShouldToggleOffPower(22, 24.0f,  100.0f, 1, 1, 1.5f, 0, 0, 0) == 1); /* <25 drops even in chase */
    assert(jkBotSbx_ShouldToggleOffPower(22, 34.0f,  100.0f, 1, 1, 0.5f, 0, 0, 0) == 1); /* close melee <35 drops */
    assert(jkBotSbx_ShouldToggleOffPower(22, 34.0f,  100.0f, 0, 0, 9.0f, 0, 0, 0) == 1); /* roam <35 drops */
    assert(jkBotSbx_ShouldToggleOffPower(22, 40.0f,  100.0f, 0, 0, 9.0f, 0, 0, 0) == 0); /* roam >=35 stays ON */
    assert(jkBotSbx_ShouldToggleOffPowerEx(22, 79.0f, 100.0f, 1, 1, 1.5f, 0, 0, 0, 1) == 1); /* near void <80 drops */
    assert(jkBotSbx_ShouldToggleOffPowerEx(22, 80.0f, 100.0f, 1, 1, 1.5f, 0, 0, 0, 1) == 0); /* near void >=80 stays */
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(34, 300.0f, 0) == 1);
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(23, 300.0f, 0) == 1);
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(26, 300.0f, 0) == 1);
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(22, 99.0f, 0) == 1);
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(22, 100.0f, 0) == 0);
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(28, 139.0f, 0) == 1);
    assert(jkBotSbx_ShouldToggleOffInVoidRecovery(28, 40.0f, 1) == 0);
    assert(jkBotSbx_ShouldToggleOffPower(28, 200.0f, 100.0f, 1, 1, 1.0f, 0, 0, 0) == 1); /* threat ended */
    assert(jkBotSbx_ShouldToggleOffPower(28, 150.0f, 100.0f, 1, 1, 1.0f, 1, 0, 0) == 0); /* threat active */
    assert(jkBotSbx_ShouldToggleOffPower(28, 60.0f,  100.0f, 1, 1, 1.0f, 1, 0, 0) == 1); /* low mana */
    assert(jkBotSbx_ShouldToggleOffPower(28, 40.0f,  100.0f, 1, 1, 1.0f, 0, 1, 0) == 0); /* gripped */
    assert(jkBotSbx_ShouldToggleOffPower(23, 200.0f, 100.0f, 1, 1, 1.0f, 0, 0, 0) == 1); /* !needsSeeing */
    assert(jkBotSbx_ShouldToggleOffPower(26, 200.0f, 80.0f,  1, 1, 1.0f, 0, 0, 0) == 1); /* healthy */
    assert(jkBotSbx_ShouldToggleOffPower(34, 100.0f, 100.0f, 1, 1, 1.0f, 0, 0, 0) == 1); /* low mana */
    assert(jkBotSbx_ShouldToggleOffPower(34, 250.0f, 100.0f, 1, 1, 5.0f, 0, 0, 0) == 1); /* target too far */

    /* Evasion planner: Back Handspring, 6-Way Rolls, Front Jedi Flip, Flying Kick */
    jkBotSbxEvadePlan ev;
    jkBotSbx_PlanEvasion(1, 0, 0, 0, 1, 0.42f, 0.0f, 70.0f, 1, 0, 0, 1, 1, 1, 1, 0, 1, 0, &ev);
    assert(ev.move == JKBSBX_EVADE_BACK_HANDSPRING && ev.wantForward < -0.5f && ev.wantSlide == 0.0f);

    jkBotSbx_PlanEvasion(1, 0, 0, 0, 1, 0.80f, 0.0f, 100.0f, 0, 1, 0, 1, 1, 1, 1, 0, 1, 0, &ev);
    assert((ev.move == JKBSBX_EVADE_ROLL_RIGHT || ev.move == JKBSBX_EVADE_ROLL_DIAG_FR) && ev.wantSlide > 0.5f);

    jkBotSbx_PlanEvasion(1, 0, 0, 0, 1, 1.30f, 0.30f, 100.0f, 0, 0, 0, 1, 1, 1, 1, 1, 1, 0, &ev);
    assert(ev.move == JKBSBX_EVADE_FRONT_FLIP && ev.wantForward > 0.5f && ev.wantSlide == 0.0f);

    jkBotSbx_PlanEvasion(0, 0, 0, 0, 1, 0.20f, 0.0f, 100.0f, 0, 0, 0, 1, 1, 1, 1, 0, 1, 0, &ev);
    assert(ev.move == JKBSBX_EVADE_FLYING_KICK);

    /* Maw skin blocks Flying Kick (evasion.cog skips kick on maw.3do) */
    jkBotSbx_PlanEvasion(0, 0, 0, 0, 1, 0.20f, 0.0f, 100.0f, 0, 0, 0, 1, 1, 1, 1, 0, 1, 1, &ev);
    assert(ev.move == JKBSBX_EVADE_NONE);

    /* Exhaustive Hook-Kick zero-thrust safety invariant: grounded evasion NEVER has fwd==0 && slide==0! */
    for (int g = 0; g <= 1; g++)
      for (int ws = 0; ws <= 1; ws++)
        for (int tc = 0; tc <= 1; tc++)
          for (int inc = 0; inc <= 1; inc++)
            for (int eg = 0; eg <= 1; eg++)
              for (int sb = 0; sb <= 1; sb++)
                for (int sf = 0; sf <= 1; sf++)
                  for (int sl = 0; sl <= 1; sl++)
                    for (int sr = 0; sr <= 1; sr++)
                      for (int cl = 0; cl <= 1; cl++) {
                          jkBotSbx_PlanEvasion(g, ws, 0, 0, 1, 0.55f, 0.25f, 60.0f,
                                               tc, inc, eg, sb, sf, sl, sr, cl, 1, 0, &ev);
                          if (g && ev.move != JKBSBX_EVADE_NONE) {
                              assert(fabsf(ev.wantForward) > 0.1f || fabsf(ev.wantSlide) > 0.1f);
                          }
                      }

    /* v165: JKBSBX_MIDAIR_FORCE_HALT deleted from PlanMidairForceJump (owned by PlanSoftLandingTap);
       mflip requires targetDz > 0.55f and mana >= 40 (preserving 20 mana landing reserve). */
    assert(jkBotSbx_PlanMidairForceJump(0, 0, 1, 4, 120.0f, 0, -1.65f, 0.0f, 0, 0, 0) == JKBSBX_MIDAIR_NONE);
    assert(jkBotSbx_PlanMidairForceJump(0, 0, 1, 4, 120.0f, 0, 0.30f,  0.35f, 1, 0, 0) == JKBSBX_MIDAIR_NONE); /* < 0.55f bump */
    assert(jkBotSbx_PlanMidairForceJump(0, 0, 1, 4, 120.0f, 0, 0.30f,  0.70f, 1, 0, 0) == JKBSBX_MIDAIR_FORCE_FLIP_FWD);
    assert(jkBotSbx_PlanMidairForceJump(0, 0, 1, 4, 120.0f, 0, 0.30f,  0.70f, 1, 0, 1) == JKBSBX_MIDAIR_NONE);
    assert(jkBotSbx_PlanMidairForceJump(0, 0, 1, 4, 35.0f,  0, 0.30f,  0.70f, 1, 0, 0) == JKBSBX_MIDAIR_NONE); /* needs 40 mana */

    /* Ledge Recovery 6-way midair Roll planner: exhaustive check that |slide| == 1.0 ALWAYS (NEVER 0!) */
    {
        float rf = 0.0f, rs = 0.0f;
        assert(jkBotSbx_PlanLedgeRecoveryRoll(0.90f, 0.40f, 0.0f, &rf, &rs) == JKBSBX_EVADE_ROLL_DIAG_FR && rf == 1.0f && rs == 1.0f);
        assert(jkBotSbx_PlanLedgeRecoveryRoll(0.90f, -0.40f, 0.0f, &rf, &rs) == JKBSBX_EVADE_ROLL_DIAG_FL && rf == 1.0f && rs == -1.0f);
        assert(jkBotSbx_PlanLedgeRecoveryRoll(0.95f, 0.05f, 0.50f, &rf, &rs) == JKBSBX_EVADE_ROLL_DIAG_FL && rf == 1.0f && rs == -1.0f); /* cancels +velR */
        assert(jkBotSbx_PlanLedgeRecoveryRoll(0.05f, 0.95f, 0.0f, &rf, &rs) == JKBSBX_EVADE_ROLL_RIGHT && rf == 0.0f && rs == 1.0f);
        assert(jkBotSbx_PlanLedgeRecoveryRoll(0.05f, -0.95f, 0.0f, &rf, &rs) == JKBSBX_EVADE_ROLL_LEFT && rf == 0.0f && rs == -1.0f);
        assert(jkBotSbx_PlanLedgeRecoveryRoll(-0.80f, 0.50f, 0.0f, &rf, &rs) == JKBSBX_EVADE_ROLL_DIAG_BR && rf == -1.0f && rs == 1.0f);
        assert(jkBotSbx_PlanLedgeRecoveryRoll(-0.80f, -0.50f, 0.0f, &rf, &rs) == JKBSBX_EVADE_ROLL_DIAG_BL && rf == -1.0f && rs == -1.0f);
        for (int a = -10; a <= 10; a++)
          for (int b = -10; b <= 10; b++)
            for (int c = -4; c <= 4; c++) {
                int mv = jkBotSbx_PlanLedgeRecoveryRoll(a * 0.1f, b * 0.1f, c * 0.25f, &rf, &rs);
                assert(mv >= JKBSBX_EVADE_ROLL_LEFT && mv <= JKBSBX_EVADE_ROLL_DIAG_BR);
                assert(fabsf(rs) == 1.0f);
            }
    }

    /* Repeatable Ledge Recovery Force Halt (vz < -0.10) + Force Flip (vz > 0.05 && !doneFlip) chain */
    assert(jkBotSbx_PlanLedgeRecoveryForceJump(1, 4, 40.0f, 0, -0.15f, 0.0f, 1.0f, 1) == JKBSBX_MIDAIR_FORCE_HALT);
    assert(jkBotSbx_PlanLedgeRecoveryForceJump(1, 4, 40.0f, 0,  0.40f, 0.2f, 1.0f, 0) == JKBSBX_MIDAIR_FORCE_FLIP_FWD);
    assert(jkBotSbx_PlanLedgeRecoveryForceJump(1, 4, 40.0f, 0,  0.40f, 0.2f, 1.0f, 1) == JKBSBX_MIDAIR_NONE);
    assert(jkBotSbx_PlanLedgeRecoveryForceJump(1, 4, 40.0f, 1, -0.40f, 0.0f, 1.0f, 0) == JKBSBX_MIDAIR_NONE); /* activated */
    assert(jkBotSbx_PlanLedgeRecoveryForceJump(1, 4, 15.0f, 0, -0.40f, 0.0f, 1.0f, 0) == JKBSBX_MIDAIR_NONE); /* low mana */

    /* Tactical Ground Force Jump planner (elevation climb vs combat gap-close + ceiling control) */
    {
        float hold = 0.0f;
        /* Open air elevated climb -> full <0.15s tap (0.08s) */
        assert(jkBotSbx_PlanGroundForceJump(1, 0, 0, 1, 4, 40.0f, 1, 2.2f, 0.85f, 0, 9.0f, 0, 2.0f, 0.35f, 1, &hold) == 1);
        assert(hold > 0.0f && hold < 0.15f);
        /* Moderate ceiling -> controlled 0.20..0.35s hold */
        assert(jkBotSbx_PlanGroundForceJump(1, 0, 0, 1, 4, 40.0f, 0, 9.0f, 0.0f, 1, 1.8f, 0, 1.20f, 0.25f, 1, &hold) == 1);
        assert(hold >= 0.20f && hold <= 0.35f);
        /* Low ceiling < 0.70 -> blocked */
        assert(jkBotSbx_PlanGroundForceJump(1, 0, 0, 1, 4, 200.0f, 1, 2.0f, 0.80f, 1, 1.5f, 1, 0.60f, 0.25f, 1, &hold) == 0);
        /* v165: flat combat jump spam removed (targetDz == 0 -> 0); requires targetDz >= 0.65f */
        assert(jkBotSbx_PlanGroundForceJump(1, 0, 0, 1, 4, 90.0f, 1, 1.80f, 0.0f, 0, 9.0f, 1, 2.0f, 0.35f, 1, &hold) == 0);
        assert(jkBotSbx_PlanGroundForceJump(1, 0, 0, 1, 4, 90.0f, 1, 1.80f, 0.80f, 0, 9.0f, 1, 2.0f, 0.35f, 1, &hold) == 1);
    }
}

int main(void)
{
    test_predicates_and_colors();
    test_stances_and_combat_planner();
    test_saberthrow_push_and_evasion();
    printf("PASS [1/2] Pure SBX predicates, 10-color mesh decode, stances, Saber Throw, Push & Evasion\n");
    return 0;
}
"""


RUNTIME_HARNESS_TEMPLATE = r"""
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <ctype.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define SITH_DEBUG_STRUCT_NAMES 1

typedef float flex_t;
typedef struct { flex_t x, y, z; } rdVector3;
typedef struct { rdVector3 rvec, lvec, uvec; } rdMatrix34;
typedef struct { char name[32]; } rdHierarchyNode;
typedef struct { int numVertices; rdVector3 *aVertices; } rdMesh;
typedef struct { uint32_t numMeshes; rdMesh *aMeshes; } rdGeo;
typedef struct {
    char filename[64];
    uint32_t numGeos;
    rdGeo aGeos[1];
    uint32_t numHNodes;
    rdHierarchyNode *aHierarchyNodes;
} rdModel3;
typedef struct { rdModel3 *model3; } rdThing;
typedef struct { char name[32]; int32_t aJoints[10]; } SithPuppetClass;
typedef struct { int majorMode; } SithPuppet;
typedef struct SithSector { uint32_t id; uint32_t flags; rdVector3 thrust; } SithSector;
typedef struct { SithSector *sector; } SithAdjoin;
typedef struct { rdVector3 normal; } SithFace;
typedef struct { SithFace face; } SithSurfaceInfo;
typedef struct { uint32_t flags; SithAdjoin *pAdjoin; SithSector *pSector; SithSurfaceInfo surfaceInfo; } SithSurface;
typedef struct { flex_t binWait; } SithItemSlot;
typedef struct {
    int curWeaponID;
    int curItemID;
    SithItemSlot aItems[200];
} SithPlayerInfo;
typedef struct { rdThing rd_thing; } jkPlayerInfo;
typedef struct {
    flex_t health, maxThrust, extraSpeed;
    uint32_t flags;
    rdVector3 eyeOffset;
    rdVector3 headPYR;
    rdVector3 saberBladePos;
    SithPlayerInfo *pPlayer;
} SithActorParams;
typedef struct { rdVector3 vel; flex_t airDrag, surfDrag; uint32_t flags; } SithPhysicsParams;
typedef struct SithThing {
    uint32_t idx;
    uint32_t type;
    uint32_t flags;
    uint32_t jkFlags;
    uint32_t attach_flags;
    uint32_t moveType;
    struct SithThing *attachedThing;
    SithSurface *attachedSurface;
    flex_t collideSize;
    flex_t moveSize;
    rdVector3 position;
    rdMatrix34 orient;
    SithSector *sector;
    rdThing renderData;
    SithPuppetClass *pPuppetClass;
    SithPuppet *puppet;
    SithActorParams actorParams;
    SithPhysicsParams physicsParams;
    jkPlayerInfo *playerInfo;
} SithThing;

enum {
    SITHCOG_VALUE_FLOAT = 2,
    SITHCOG_VALUE_INT = 3,
    SITHINVENTORY_TYPE_REGISTERED = 1,
    JOINTTYPE_PRIMARYWEAP = 3,
    JOINTTYPE_SECONDARYWEAP = 4,
    SITH_ATTACH_SURFACE = 1,
    SITH_ATTACH_THINGFACE = 4,
    SITH_SECTOR_UNDERWATER = 2,
    SITH_SECTOR_USETHRUST = 8,
    SITH_SECTOR_NOGRAVITY = 16,
    SITH_SECTOR_FALLDEATH = 0x20,
    SITH_SECTOR_NOACTORENTER = 0x40,
    SITH_SURFACE_WATER = 0x2,
    SITH_SURFACE_VERYDEEPWATER = 0x4,
    SITH_SURFACE_ICY = 0x8,
    SITH_SURFACE_VERYICY = 0x10,
    SITH_SURFACE_200000 = 0x200000,
    SITH_PF_200000 = 0x200000,
    SITH_TF_STANDABLE = 0x10,
    SITH_TF_DEAD = 0x20,
    SITH_MT_PATH = 2,
    SITH_AF_IMMOBILE = 0x40000,
    SITH_PF_CROUCHING = 0x100,
    SITH_PF_ONWATERSURFACE = 0x2000,
    SITHCOLLISION_ADJOINCROSS = 1,
    SITHCOLLISION_WORLD = 2,
    SITHCOLLISION_THING = 4,
    RAYCAST_200 = 0x200,
    RAYCAST_800 = 0x800,
    RAYCAST_2000 = 0x2000,
    SITHBIN_JEDI_RANK = 20,
    SITHBIN_F_JUMP = 21,
    SITHBIN_F_SPEED = 22,
    SITHBIN_F_SEEING = 23,
    SITHBIN_F_PULL = 24,
    SITHBIN_F_HEALING = 25,
    SITHBIN_F_PERSUASION = 26,
    SITHBIN_F_ABSORB = 28,
    SITHBIN_F_THROW = 30,
    SITHBIN_F_GRIP = 31,
    SITHBIN_F_LIGHTNING = 32,
    SITHBIN_F_DESTRUCTION = 33,
    SITHBIN_F_DEADLYSIGHT = 34,
    SITHBIN_FORCEMANA = 14,
    SITHBIN_S_DARK = 64,
    SITHBIN_S_LIGHT = 65,
    INPUT_FUNC_FORWARD = 1,
    INPUT_FUNC_SLIDE = 2,
    INPUT_FUNC_JUMP = 3,
    INPUT_FUNC_DUCK = 4,
    INPUT_FUNC_FAST = 5,
    INPUT_FUNC_FIRE1 = 6,
    INPUT_FUNC_FIRE2 = 7,
    INPUT_FUNC_TURN = 8,
    INPUT_FUNC_PITCH = 9,
    INPUT_FUNC_SELECT1 = 10,
    INPUT_FUNC_SELECT0 = 19,
    INPUT_FUNC_NEXTINV = 20,
    INPUT_FUNC_USEINV = 21,
    INPUT_FUNC_NEXTSKILL = 22,
    INPUT_FUNC_PREVSKILL = 23,
    INPUT_FUNC_USESKILL = 24,
    INPUT_FUNC_ACTIVATE = 25,
    INPUT_FUNC_ACTIVATE0 = 42,
    INPUT_FUNC_ACTIVATE31 = 73,
    INPUT_FUNC_MAX = 96
};

typedef struct {
    int type;
    intptr_t data[1];
    flex_t dataAsFloat[1];
} SithCogVal;
typedef struct {
    const char *pName;
    SithCogVal val;
} SithCogSymbol;
typedef struct {
    uint32_t numUsedSymbols;
    uint32_t tableSize;
    SithCogSymbol *aSymbols;
} SithCogSymbolTable;
typedef struct { SithCogSymbolTable *pSymbolTable; } sithCog;
typedef struct {
    uint32_t flags;
    char fpath[128];
    sithCog *cog;
} SithInventoryType;
typedef struct {
    int numCogs;
    sithCog *aCogs;
    int numThings;
    SithThing *aThings;
    flex_t gravity;
} SithWorld;

typedef struct { rdVector3 pos; SithSector *sector; flex_t avoidUntil; } BotNode;
typedef struct { int sped; } BotRunJump;
enum { CP_NONE = 0, CP_RESOURCE = 1, CP_RECOVER = 2 };
static struct { struct { int mode; } policy; } companion;
enum {
    BOT_NODES = 64,
    BOT_ROUTE_WALK = 0,
    BOT_ROUTE_DROP = 1,
    BOT_ROUTE_JUMP = 2,
    BOT_ROUTE_RUNJUMP = 3,
    BOT_ROUTE_LIFT = 4,
    BOT_ROUTE_SWIM = 5,
    BOT_ROUTE_WATER_ENTRY = 6,
    BOT_ROUTE_WATER_EXIT = 7,
    BOT_ROUTE_FORCEJUMP = 8,
    BOT_ROUTE_GATE = 9,
    BOT_OBJECTIVE_INTERCEPT = 3
};
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif
#define BOT_STEP_UP 0.25f
#define BOT_DIAGONAL_GAIN 1.2f
#define BOT_STRAFE_GAIN 0.7f
#define JKBOT_SBX_ACTIVE 1
#define BOT_FOOT_HEIGHT 0.120114f
#define BOT_MAX_DROP 1.70f
#define BOT_DEG 57.2957795f
#define BT_ON(x) 1
#define BT(x) 720.0f

static int Main_bMotsCompat = 0;
static flex_t sithTime_g_secGameTime = 10.0f;
static flex_t sithWeapon_fireWait = 0.0f;
static SithInventoryType mockTypes[200];
static flex_t mockInv[200];
static int mockAvail[200];
static int mockAct[200];
static int mockEnemyAbs = 0;
static int mockSelfAbsDown = 0;
static int mockEnemyGuard = 0;
static int mockHasLos = 1;
static int mockNearHazard = 0;
static int mockOnWaterSurf = 0;
static int mockDirSafe = 1;
static int mockHasDryFloor = 1;
static int mockDropLethal = 0;
static flex_t mockFloorZ = 0.0f;
static int mockClear = 1;
static flex_t mockCeilH = 2.0f;
static int mockNeedsSeeing = 0;
static int mockReqForceBin = -1;
static flex_t mockDestBlast = 0.70f;
static int mockDestImmune = 0;
static flex_t mockFwdRayHit = -1.0f;
enum { JKPLAYER_NUM_INFOS = 4 };
static unsigned jkPlayer_maxPlayers = 2;
static struct { SithThing *pLocalPlayer; } jkPlayer_playerInfos[JKPLAYER_NUM_INFOS];

static struct {
    char name[32];
    int sabersOnly, forceEnabled, followingRoute, routePos, routeCount, routeMode, routeAim, nNodes, goal, hintWalkActive, targetSlot;
    int competitiveForce, fairPerception, cbtDuckActive, edgeBrakeTicks, speedWhy;
    flex_t hintWalkAt, physicsStep, frameSmooth, nextEdgeBrake, nextSpeedProbe, forceAvoid;
    flex_t seenSlotAt[JKPLAYER_NUM_INFOS];
    rdVector3 seenSlotPos[JKPLAYER_NUM_INFOS];
    int moveRun, moveBoost;
    int route[16];
    BotNode nodes[BOT_NODES];
    SithWorld *world;
    flex_t now, frameDt, rawTurn, rawPitch, nextSelect, nextForce, nextJump, hurtUntil, dodgeBy, forceThreatUntil, grippedUntil, kiteAirUntil, strafeUntil;
    int forceBin, forceTarget, forceCancel, strafeSide, saberTapTicks, saberSwingHeavy, saberSwingDir, saberSwingSnapped;
    flex_t saberSwingAt, saberReleaseUntil;
    flex_t axes[INPUT_FUNC_MAX];
    int keys[INPUT_FUNC_MAX], previous[INPUT_FUNC_MAX];
    struct { int saberHeavy, saberLight, runWhy, edgeBrakes, moved; flex_t speedNo[6]; } tele;
} bot;

static struct {
    flex_t waterExitUntil, crouchEscapeUntil, deadDropUntil, hopUntil, jumpUntil, liftWaitAt, jumpVelocity, maxRunSpeed;
    int liftCount, liftForNode[BOT_NODES], crossingEntry, ctf, fjBuild, forceJumpPending, liftStep, objective, objectiveValid, runFrom, runPhase, runSeen, runTo, seekingSurface;
    rdVector3 objectivePos;
} nav;
static SithThing *sithPlayer_g_pLocalPlayerThing = NULL;
static int botGroundFailDrop = 0, botGroundWantDuck = 0;
typedef struct {
    int type;
    rdVector3 hitNorm;
    SithSurface *surface;
    SithThing *pThingCollided;
    flex_t distance;
} SithCollision;
static int mockCollPending = 0;
static SithCollision mockCollHit;
static SithSurface mockCollSurf;

static flex_t Bot_Min(flex_t a, flex_t b) { return a < b ? a : b; }
static flex_t Bot_Max(flex_t a, flex_t b) { return a > b ? a : b; }
static flex_t Bot_Clamp(flex_t v, flex_t a, flex_t b) { return Bot_Min(b, Bot_Max(a, v)); }
static rdVector3 Bot_Sub(rdVector3 a, rdVector3 b) { return (rdVector3){a.x - b.x, a.y - b.y, a.z - b.z}; }
static flex_t Bot_Dot(rdVector3 a, rdVector3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static flex_t Bot_Len(rdVector3 a) { return sqrtf(Bot_Dot(a, a)); }
static flex_t Bot_Distance(rdVector3 a, rdVector3 b) { return Bot_Len(Bot_Sub(a, b)); }
static flex_t Bot_Horizontal(rdVector3 a) { return sqrtf(a.x * a.x + a.y * a.y); }
static flex_t Bot_Unit(void) { return 0.5f; }
static void sithCollision_SearchForCollisions(SithSector *sec, SithThing *self, const rdVector3 *from,
                                              const rdVector3 *dir, flex_t maxDist, flex_t radius, int flags)
{
    (void)self; (void)radius; (void)flags;
    mockCollPending = 0;
    if (!dir) return;
    if (dir->z >= -0.5f) {
        /* Horizontal / +-10 deg cone forward rays (Bot_SbxRayClearDistance).
         * Explicitly simulate real flat-floor intersection at z == mockFloorZ so a
         * -10 deg floor-stabbing ray regression would ALWAYS be caught! */
        flex_t hitD = -1.0f;
        if (mockHasDryFloor && from && dir->z < -0.01f) {
            flex_t dzAbove = (from->z - radius) - mockFloorZ;
            flex_t dFloorHit = dzAbove > 0.0f ? (dzAbove / (-dir->z)) : 0.0f;
            if (dFloorHit <= maxDist) hitD = dFloorHit;
        }
        if (mockFwdRayHit >= 0.0f && mockFwdRayHit <= maxDist && (hitD < 0.0f || mockFwdRayHit < hitD))
            hitD = mockFwdRayHit;
        if (hitD >= 0.0f) {
            memset(&mockCollHit, 0, sizeof(mockCollHit));
            memset(&mockCollSurf, 0, sizeof(mockCollSurf));
            mockCollSurf.pSector = sec;
            mockCollSurf.surfaceInfo.face.normal = (rdVector3){0, -1, 0};
            mockCollHit.type = SITHCOLLISION_WORLD;
            mockCollHit.distance = hitD;
            mockCollHit.hitNorm = (rdVector3){0, -1, 0};
            mockCollHit.surface = &mockCollSurf;
            mockCollPending = 1;
        }
        return;
    }
    if (!mockHasDryFloor || (sec && (sec->flags & SITH_SECTOR_FALLDEATH))) return;
    if (mockDropLethal == 1) return; /* simulate void / lethal drop */
    if (mockDropLethal == 2 && from && from->x > 0.25f && from->y <= 1.10f) return;
    flex_t dist = from ? (from->z - mockFloorZ) : 0.12f;
    if (dist < 0.0f) dist = 0.12f;
    if (dist <= maxDist) {
        memset(&mockCollHit, 0, sizeof(mockCollHit));
        memset(&mockCollSurf, 0, sizeof(mockCollSurf));
        mockCollSurf.pSector = sec;
        mockCollSurf.surfaceInfo.face.normal = (rdVector3){0, 0, 1};
        mockCollHit.type = SITHCOLLISION_WORLD;
        mockCollHit.distance = dist;
        mockCollHit.hitNorm = (rdVector3){0, 0, 1};
        mockCollHit.surface = &mockCollSurf;
        mockCollPending = 1;
    }
}
static SithCollision *sithCollision_PopStack(void)
{
    if (mockCollPending) { mockCollPending = 0; return &mockCollHit; }
    return NULL;
}
static void sithCollision_DecreaseStackLevel(void) { mockCollPending = 0; }

static SithInventoryType *sithInventory_GetType(int bin) { return (bin >= 0 && bin < 200) ? &mockTypes[bin] : NULL; }
static int sithInventory_GetCurrentWeapon(SithThing *s) { return s->actorParams.pPlayer->curWeaponID; }
static int sithInventory_IsInventoryAvailable(SithThing *s, int b) { (void)s; return (b >= 0 && b < 200) ? mockAvail[b] : 0; }
static flex_t sithInventory_GetInventory(SithThing *s, int b) { (void)s; return (b >= 0 && b < 200) ? mockInv[b] : 0.0f; }
static int sithInventory_IsInventoryActivated(SithThing *s, int b) { (void)s; return (b >= 0 && b < 200) ? mockAct[b] : 0; }
static int sithCollision_HasLOS(SithThing *a, SithThing *b, int f) { (void)a; (void)b; (void)f; return mockHasLos; }

static int Bot_ThingCount(void) { return bot.world ? bot.world->numThings : 0; }
static int Bot_StaticFixture(const SithThing *t) { (void)t; return 0; }
static int Bot_SectorSafe(SithSector *s) { return s != NULL; }
static SithSector *Bot_SectorAt(rdVector3 *p, SithSector *h) { (void)p; return h; }
static int Bot_StandingFloor(rdVector3 p, SithSector *h, flex_t d, rdVector3 *o, SithSector **s, int a, int *f, int b)
{ (void)p; (void)d; (void)a; (void)f; (void)b; if (!mockHasDryFloor) return 0; if (o) { *o = p; o->z = mockFloorZ; } if (s) *s = h; return 1; }
static int Bot_Floor(rdVector3 p, SithSector *h, flex_t d, rdVector3 *o, SithSector **s)
{ (void)d; if (!mockHasDryFloor) return 0; if (o) { *o = p; o->z = mockFloorZ; } if (s) *s = h; return 1; }
static int Bot_Clear(SithThing *self, SithSector *s, rdVector3 a, rdVector3 b, flex_t r, int st)
{ (void)self; (void)s; (void)r; (void)st; if (mockFwdRayHit >= 0.0f && Bot_Distance(a, b) > mockFwdRayHit) return 0; return mockClear; }
static int Bot_DropIsLethal(rdVector3 p, SithSector *h)
{
    if (h && (h->flags & SITH_SECTOR_FALLDEATH) != 0) return 1;
    if (mockDropLethal == 2) return p.x > 0.25f && p.y <= 1.10f;
    return mockDropLethal != 0;
}
__attribute__((unused)) static flex_t Bot_MeasureCeilingClearance(SithThing *self, rdVector3 v, rdVector3 *n)
{ (void)self; (void)v; if (n) *n = (rdVector3){0, 0, -1}; return mockCeilH; }
static flex_t Bot_SafeMaxForceJumpHold(SithThing *self, flex_t h, rdVector3 n, int t)
{ (void)self; (void)n; (void)t; return h >= 1.0f ? 0.30f : 0.0f; }
static flex_t Bot_ProbeCeilingUp(SithThing *self, rdVector3 pos, SithSector *sec, flex_t maxDist, rdVector3 *normOut)
{ (void)self; (void)pos; (void)sec; if (normOut) *normOut = (rdVector3){0,0,-1}; return mockCeilH < maxDist ? mockCeilH : maxDist; }
static int Bot_SectorLethalTrap(SithThing *self, rdVector3 pos, SithSector *sec)
{ (void)self; (void)pos; (void)sec; return 0; }
static flex_t Bot_CeilingHeightAt(SithThing *self, rdVector3 pos, SithSector *sec, flex_t maxDist)
{ (void)self; (void)pos; (void)sec; (void)maxDist; return mockCeilH; }
static int Bot_ForceJumpProfile(BotNode *a, BotNode *b, int rank, flex_t *durOut, flex_t *holdOut)
{ (void)a; (void)b; (void)rank; if (durOut) *durOut = 0.65f; if (holdOut) *holdOut = 0.08f; return 1; }
static int Bot_IntentionalWaterLeg(const SithThing *self)
{ (void)self; return 0; }
static int Bot_NeedsSeeing(SithThing *s) { (void)s; return mockNeedsSeeing; }
static int Bot_AddNode(rdVector3 p, SithSector *s, int i, flex_t d) { (void)p; (void)s; (void)i; (void)d; return 0; }
static int Bot_SaberAllyHazard(SithThing *s, rdVector3 *o) { (void)s; (void)o; return 0; }
static int Bot_ActuallyOnWaterSurface(SithThing *s) { (void)s; return mockOnWaterSurf; }
static int Bot_EnemySaberGuarding(const SithThing *s, const SithThing *t) { (void)s; (void)t; return mockEnemyGuard; }
static int Bot_NearLethalDrop(SithThing *s, rdVector3 p, SithSector *h, flex_t r) { (void)s; (void)h; if (mockDropLethal == 2) return (p.x + r > 0.25f) && (p.y <= 1.10f); return mockNearHazard; }
__attribute__((unused)) static int Bot_NearLethalDropDir(SithThing *s, rdVector3 p, SithSector *h, rdVector3 d, flex_t r) { (void)s; (void)p; (void)h; (void)d; (void)r; return !mockDirSafe; }
__attribute__((unused)) static int Bot_UnplannedCliffOrWaterDropEx(SithThing *s, rdVector3 p, SithSector *h, rdVector3 d, flex_t r, int a, flex_t b)
{ (void)s; (void)p; (void)h; (void)d; (void)r; (void)a; (void)b; return mockNearHazard || !mockDirSafe; }
static int Bot_SafeDirection(SithThing *s, rdVector3 d, int a, flex_t r, rdVector3 *b) { (void)s; (void)d; (void)a; (void)r; (void)b; return mockDirSafe; }
static int Bot_PlayerSlot(SithThing *t) { return t ? 1 : -1; }
static int Bot_EnemyAllowed(SithThing *s, int slot) { (void)s; return slot >= 0; }
static flex_t Bot_Aim(SithThing *s, rdVector3 at, int c) { (void)s; (void)at; (void)c; return 2.0f; }
static int Bot_PeacefulNear(SithThing *s, rdVector3 p, flex_t r) { (void)s; (void)p; (void)r; return 0; }
static int Bot_EnemyAbsorbing(const SithThing *t) { (void)t; return mockEnemyAbs; }
static int Bot_AbsorbDown(SithThing *s) { (void)s; return mockSelfAbsDown; }
static void Bot_SbxOnForceRequested(int bin);
static flex_t Bot_SbxDestructionTemplateInfo(int rank, int *shooterImmuneOut)
{
    (void)rank;
    if (shooterImmuneOut) *shooterImmuneOut = mockDestImmune;
    return mockDestBlast;
}
static int Bot_HostileForceSafe(SithThing *s, SithThing *t, int b) { (void)s; (void)t; (void)b; return 1; }
static int Bot_RequestForce(SithThing *s, int b, flex_t h, int slot) { (void)s; (void)h; (void)slot; mockReqForceBin = b; Bot_SbxOnForceRequested(b); return 1; }

static int Bot_PowerKey(int bin)
{
    switch (bin) {
        case SITHBIN_F_JUMP: return INPUT_FUNC_ACTIVATE0 + 0;
        case SITHBIN_F_SPEED: return INPUT_FUNC_ACTIVATE0 + 1;
        case SITHBIN_F_SEEING: return INPUT_FUNC_ACTIVATE0 + 2;
        case SITHBIN_F_PERSUASION: return INPUT_FUNC_ACTIVATE0 + 5;
        case SITHBIN_F_ABSORB: return INPUT_FUNC_ACTIVATE0 + 7;
        case SITHBIN_F_DESTRUCTION: return INPUT_FUNC_ACTIVATE0 + 12;
        case SITHBIN_F_DEADLYSIGHT: return INPUT_FUNC_ACTIVATE0 + 13;
        case 37: return INPUT_FUNC_ACTIVATE0 + 14;
        case 38: return INPUT_FUNC_ACTIVATE0 + 15;
        case 142: return INPUT_FUNC_ACTIVATE0 + 17;
        case 143: return INPUT_FUNC_ACTIVATE0 + 18;
        case 144: return INPUT_FUNC_ACTIVATE0 + 19;
        case 147: return INPUT_FUNC_ACTIVATE0 + 20;
        default: return -1;
    }
}

static rdVector3 Bot_Mix(rdVector3 a, rdVector3 b, flex_t t) {
    return (rdVector3){a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t};
}
static int Bot_StandingLiftFloor(SithThing *s, rdVector3 p, rdVector3 *f, SithSector **sec) { (void)s; (void)p; (void)f; (void)sec; return 0; }
static int Bot_DoorPocketBridge(rdVector3 p, SithSector *h, rdVector3 *f, SithSector **sec) { (void)p; (void)h; (void)f; (void)sec; return 0; }
static int Bot_LowCeilingAt(SithThing *s, rdVector3 p, SithSector *h) { (void)s; (void)p; (void)h; return 0; }
static int Bot_OnFloorDoor(rdVector3 p, SithSector *h) { (void)p; (void)h; return 0; }
static int Bot_InLiftShaftXY(rdVector3 p) { (void)p; return 0; }
static int Bot_WalkableSpan(BotNode *a, BotNode *b, int *d, flex_t m) { (void)a; (void)b; if (d) *d = 0; (void)m; return 1; }
static int Bot_WaterClear(SithSector *s, rdVector3 a, rdVector3 b, flex_t r) { (void)s; (void)a; (void)b; (void)r; return mockClear; }
static int Bot_WaterClearNorm(SithSector *s, rdVector3 a, rdVector3 b, flex_t r, rdVector3 *n) { (void)s; (void)a; (void)b; (void)r; if (n) *n = (rdVector3){0,0,-1}; return mockClear; }
static int Bot_InUpwardThrustColumn(const SithThing *s, SithSector **out) { (void)s; if (out) *out = NULL; return 0; }
static int Bot_SectorIsSealedThrustCap(const SithSector *s, rdVector3 *o) { (void)s; (void)o; return 0; }
static int Bot_IsChuteMouthNode(int n) { (void)n; return 0; }
static int Bot_BridgeRunAligned(SithThing *s, rdVector3 p, SithSector *h, rdVector3 d, flex_t dist, int diag) { (void)s; (void)p; (void)h; (void)d; (void)dist; (void)diag; return 0; }
static flex_t Bot_ForceCost(SithThing *s, int bin) { (void)s; return bin == SITHBIN_F_DESTRUCTION ? 250.0f : (bin == SITHBIN_F_SPEED ? 60.0f : 20.0f); }
static int Bot_ForceReady(SithThing *s, int bin, flex_t mana) { return sithInventory_IsInventoryAvailable(s, bin) && sithInventory_GetInventory(s, SITHBIN_FORCEMANA) >= mana; }
static int Bot_NavigationWaiting(SithThing *s) { (void)s; return 0; }
static int Bot_RunSafe(SithThing *s, rdVector3 d, int diag) { (void)s; (void)d; (void)diag; return 1; }
static int Bot_SupplySwimRunway(SithThing *s) { (void)s; return 0; }
static flex_t Bot_PrecisionThrottle(SithThing *s) { (void)s; return 1.0f; }
static void Bot_ThrustAxes(SithThing *s, rdVector3 d, int diag) { (void)s; (void)d; (void)diag; }
static BotRunJump *Bot_RunJumpPlan(SithThing *s, int a, int b) { (void)s; (void)a; (void)b; return NULL; }
static int Bot_EnemyBase(SithThing *s, int slot) { (void)s; return slot == 1; }
static int Bot_IsPeaceful(SithThing *s, int slot) { (void)s; (void)slot; return 0; }
static void Bot_ObjectiveSet(int kind, SithThing *who, rdVector3 pos, SithSector *sec) { (void)who; (void)sec; nav.objective = kind; nav.objectiveValid = 1; nav.objectivePos = pos; }
static flex_t Bot_Runway(SithThing *s, int run, int diag) { (void)s; (void)run; (void)diag; return 1.20f; }
static int Bot_GroundCorridor(SithThing *s, rdVector3 d, int ad, flex_t la, int sp, rdVector3 *bl) { (void)s; (void)d; (void)ad; (void)la; (void)sp; if (bl) *bl = (rdVector3){0,0,0}; return mockDirSafe; }
static flex_t Bot_MaxDropLimit(void) { return 9.20f; }
static int Bot_DropSafeForHealth(const SithThing *s, flex_t d) { (void)s; (void)d; return 1; }
#include "AI/jkBotSbx.h"
#include "AI/jkBotSbx.inc"
#include "AI/jkBotSbxLoco.inc"

static void reset_mocks(void)
{
    memset(mockTypes, 0, sizeof(mockTypes));
    memset(mockInv, 0, sizeof(mockInv));
    memset(mockAvail, 0, sizeof(mockAvail));
    memset(mockAct, 0, sizeof(mockAct));
    memset(&bot, 0, sizeof(bot));
    memset(&nav, 0, sizeof(nav));
    Main_bMotsCompat = 0;
    bot.forceEnabled = 1;
    bot.forceBin = -1;
    bot.strafeSide = 1;
    bot.now = 10.0f;
    bot.frameDt = 0.016f;
    sithTime_g_secGameTime = 10.0f;
    sithWeapon_fireWait = 0.0f;
    mockEnemyAbs = mockSelfAbsDown = mockEnemyGuard = mockNearHazard = mockOnWaterSurf = mockNeedsSeeing = mockDropLethal = 0;
    mockHasLos = mockDirSafe = mockHasDryFloor = mockClear = 1;
    mockFloorZ = 0.0f;
    mockCeilH = 2.0f;
    bot.goal = -1; bot.targetSlot = -1;
    mockReqForceBin = -1;
    mockDestBlast = 0.70f;
    mockDestImmune = 0;
    mockFwdRayHit = -1.0f;
    memset(jkPlayer_playerInfos, 0, sizeof(jkPlayer_playerInfos));
}

static sithCog dummyCog;

static void register_sbx_bins(int withDual)
{
    mockTypes[142].flags = SITHINVENTORY_TYPE_REGISTERED;
    strcpy(mockTypes[142].fpath, "evasion");
    mockTypes[142].cog = &dummyCog;
    mockTypes[143].flags = SITHINVENTORY_TYPE_REGISTERED;
    strcpy(mockTypes[143].fpath, "saberswitch");
    mockTypes[143].cog = &dummyCog;
    mockTypes[144].flags = SITHINVENTORY_TYPE_REGISTERED;
    strcpy(mockTypes[144].fpath, "saberstance");
    mockTypes[144].cog = &dummyCog;
    if (withDual) {
        mockTypes[147].flags = SITHINVENTORY_TYPE_REGISTERED;
        strcpy(mockTypes[147].fpath, "dualsabers");
        mockTypes[147].cog = &dummyCog;
    }
}

int main(void)
{
    /* 1. Detection: stock JK1 & MotS -> inactive; SBX -> active + sabersOnly */
    reset_mocks();
    strcpy(bot.name, "Bot_Lilitari");
    Bot_SbxConfigure();
    assert(Bot_SbxDetect() == 0);
    assert(Bot_SbxActive() == 0);
    assert(bot.sabersOnly == 0);

    register_sbx_bins(1);
    Main_bMotsCompat = 1;
    assert(Bot_SbxDetect() == 0);
    assert(Bot_SbxActive() == 0);

    Main_bMotsCompat = 0;
    assert(Bot_SbxDetect() == 1);
    assert(Bot_SbxActive() == 1);
    assert(sbx.hasDualAddon == 1);
    assert(bot.sabersOnly == 1);
    assert(sbx.isLilitari == 1);
    assert(sbx.wantColor == JKBSBX_COLOR_RED);

    /* 2. Strict Sabers-Only Bot_SbxHasWeapon even with POWER == 0 */
    SithPlayerInfo pinfo = {0};
    jkPlayerInfo jkp = {0};
    rdModel3 weapMesh = {0};
    rdModel3 bodyMesh = {0};
    rdHierarchyNode hnodes[5];
    strcpy(hnodes[3].name, "k_rhand");
    strcpy(hnodes[4].name, "k_lhand");
    bodyMesh.numHNodes = 5;
    bodyMesh.aHierarchyNodes = hnodes;
    strcpy(bodyMesh.filename, "ky.3do");
    SithPuppetClass pup = {0};
    strcpy(pup.name, "ky_ls.pup");
    pup.aJoints[JOINTTYPE_PRIMARYWEAP] = 3;
    pup.aJoints[JOINTTYPE_SECONDARYWEAP] = 3;
    SithSector sec0 = {.id = 0, .flags = 0};
    SithSector sec2 = {.id = 2, .flags = 0};

    SithThing self = {0};
    self.sector = &sec0;
    self.attach_flags = SITH_ATTACH_SURFACE;
    self.collideSize = 0.06f;
    self.orient.lvec = (rdVector3){0, 1, 0};
    self.orient.rvec = (rdVector3){1, 0, 0};
    self.orient.uvec = (rdVector3){0, 0, 1};
    self.actorParams.health = 100.0f;
    self.actorParams.pPlayer = &pinfo;
    self.playerInfo = &jkp;
    jkp.rd_thing.model3 = &weapMesh;
    self.renderData.model3 = &bodyMesh;
    self.pPuppetClass = &pup;

    for (int b = 1; b <= 10; b++) { mockAvail[b] = 1; mockInv[b] = 1.0f; }
    assert(Bot_SbxHasWeapon(&self, 5) == 1);
    assert(Bot_SbxHasWeapon(&self, 9) == 1);
    assert(Bot_SbxHasWeapon(&self, 10) == 1);
    assert(Bot_SbxHasWeapon(&self, 1) == 0);
    assert(Bot_SbxHasWeapon(&self, 2) == 0);
    assert(Bot_SbxHasWeapon(&self, 6) == 0);
    assert(Bot_SbxHasWeapon(&self, 8) == 0);

    /* 3. Lilitari loadout maintenance: Light Staff ONLY (Sariss 1 on Life 1 -> Maul 0 on Life 2), Pure RED */
    pinfo.curWeaponID = 2; /* holding bryar initially */
    self.jkFlags = 0;
    Bot_SbxMaintainLoadout(&self);
    assert(bot.keys[INPUT_FUNC_SELECT1 + 5 - 1] == 1); /* SELECT5 (NOT dualsabers ACTIVATE20!) */
    assert(bot.keys[Bot_PowerKey(147)] == 0);

    /* Now lit Weapon 5 in Sariss Staff (1), Life 1 wants Maul Staff (0) -> cycles ACTIVATE19 */
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    pinfo.curWeaponID = 5;
    self.jkFlags = JKBSBX_FLAG_SABERON | JKBSBX_FLAG_DUALSABERS;
    strcpy(pup.name, "ky_ls2.pup");
    strcpy(weapMesh.filename, "ls_sabg-g.3do");
    bot.now = 12.0f;
    Bot_SbxMaintainLoadout(&self);
    assert(bot.keys[Bot_PowerKey(144)] == 1); /* ACTIVATE19 saberstance */

    /* Now reached Maul Staff (0, ky_ls.pup), blade is Green, curItemID == 49 (DANGER saberdamage!) */
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    strcpy(pup.name, "ky_ls.pup");
    strcpy(weapMesh.filename, "ls_sabg-g.3do");
    mockAvail[45] = 1; mockInv[45] = 1.0f;
    pinfo.curItemID = 49; /* Bin 49 saberdamage! MUST NEVER press USEINV! */
    bot.now = 13.0f;
    Bot_SbxMaintainLoadout(&self);
    assert(bot.keys[INPUT_FUNC_NEXTINV] == 1);
    assert(bot.keys[INPUT_FUNC_USEINV] == 0);

    /* Advance inventory cursor to Bin 45 (glowcolor) -> presses USEINV through Dark Red (3) until Pure Red (6) */
    pinfo.curItemID = 45;
    const char *cycle[7] = {"ls_sabg-g.3do", "ls_sabg-y.3do", "ls_sabg-o.3do",
                            "ls_sabg-dr.3do", "ls_sabg-b.3do", "ls_sabg-dp.3do", "ls_sabg-r.3do"};
    for (int step = 0; step < 6; step++) {
        strcpy(weapMesh.filename, cycle[step]);
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 0.10f;
        Bot_SbxMaintainLoadout(&self);
        assert(bot.keys[INPUT_FUNC_USEINV] == 1);
        assert(bot.keys[INPUT_FUNC_NEXTINV] == 0);
    }
    /* At Pure RED (ls_sabg-r.3do), stops pressing USEINV! */
    strcpy(weapMesh.filename, cycle[6]);
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 0.10f;
    Bot_SbxMaintainLoadout(&self);
    assert(bot.keys[INPUT_FUNC_USEINV] == 0);
    assert(sbx.colorLogged == 1);

    /* 4. SBX Force Saber Throw (Bin 37 = ACTIVATE14) + axisLock preservation through Bot_SbxPostMoveTick */
    mockAvail[37] = 1; mockInv[37] = 4.0f;
    mockInv[SITHBIN_JEDI_RANK] = 8.0f;
    mockInv[SITHBIN_FORCEMANA] = 300.0f;
    mockEnemyAbs = 1; /* enemy Absorbing - Saber Throw STILL fires because it deals saber damage! */
    SithThing enemy = {0};
    enemy.sector = &sec0;
    enemy.position = (rdVector3){0.0f, 0.72f, 0.0f};
    enemy.orient.lvec = (rdVector3){0.0f, -1.0f, 0.0f};
    enemy.actorParams.health = 100.0f;
    enemy.collideSize = 0.06f;

    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 1.0f;
    assert(Bot_SbxForceCombat(&self, &enemy, 5.0f) == 1);
    assert(bot.keys[Bot_PowerKey(37)] == 1);
    assert(sbx.axisLock == 1);
    /* Simulate Bot_Move overwriting SLIDE before Bot_SbxPostMoveTick */
    bot.axes[INPUT_FUNC_SLIDE] = 0.8f;
    bot.axes[INPUT_FUNC_FORWARD] = 0.2f;
    Bot_SbxPostMoveTick(&self, &enemy);
    assert(fabsf(bot.axes[INPUT_FUNC_FORWARD] - 1.0f) < 0.01f);
    assert(fabsf(bot.axes[INPUT_FUNC_SLIDE]) < 0.01f);

    /* 5. Toggleable Force Speed AND Absorb turn OFF cleanly when budget/threat expires */
    mockAct[SITHBIN_F_SPEED] = 1;
    mockInv[SITHBIN_FORCEMANA] = 30.0f; /* < 35 close-range floor (enemy at 0.72 <= 0.95u) */
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 2.0f;
    assert(Bot_SbxForceCombat(&self, &enemy, 5.0f) == 1);
    assert(bot.keys[Bot_PowerKey(SITHBIN_F_SPEED)] == 1);
    mockAct[SITHBIN_F_SPEED] = 0;

    mockAct[SITHBIN_F_ABSORB] = 1;
    mockInv[SITHBIN_FORCEMANA] = 200.0f;
    bot.forceThreatUntil = 0.0f;
    bot.grippedUntil = 0.0f;
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 1.0f;
    assert(Bot_SbxForceCombat(&self, &enemy, 5.0f) == 1);
    assert(bot.keys[Bot_PowerKey(SITHBIN_F_ABSORB)] == 1);
    mockAct[SITHBIN_F_ABSORB] = 0;

    /* 6. 00_sectordamage.cog hazard sector scan (damageSector=2, damage=50) */
    SithCogSymbol syms[2] = {
        {"damageSector", {SITHCOG_VALUE_INT, {2}, {0.0f}}},
        {"damage",       {SITHCOG_VALUE_FLOAT, {0}, {50.0f}}}
    };
    SithCogSymbolTable st = {2, 2, syms};
    sithCog hazCog = {&st};
    SithWorld w = {1, &hazCog, 0, NULL, 4.0f};
    bot.world = &w;
    Bot_SbxScanHazardSectors();
    assert(Bot_SbxSectorHazard(&sec2) == 1);
    assert(Bot_SbxSectorHazard(&sec0) == 0);

    /* 7. Back Handspring evasion on close enemy saber threat */
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    sbx.axisLock = 0;
    sbx.saberThrowUntil = 0.0f;
    enemy.position = (rdVector3){0.0f, 0.42f, 0.0f};
    enemy.jkFlags = JKBSBX_FLAG_SABERDAMAGE;
    bot.now += 2.0f;
    Bot_SbxPostMoveTick(&self, &enemy);
    assert(bot.keys[Bot_PowerKey(142)] == 1);
    assert(bot.axes[INPUT_FUNC_FORWARD] < -0.5f);
    assert(sbx.teleBackFlips == 1);

    /* 8. Exercise Bot_SbxFireSaber (Reverse Grip Hop-Spin cap + Staff 1-tick release + Flip dead-saber re-arm +
     * Bot_SbxCombatAim), dry-floor ocean guard, LogTelemetry, ResetLife (70% Maul 0 / 30% Sariss 1), OnNewWorld */
    self.jkFlags = JKBSBX_FLAG_SABERON | JKBSBX_FLAG_DUALSABERS | JKBSBX_FLAG_REVERSEGRIP;
    pup.aJoints[JOINTTYPE_SECONDARYWEAP] = 4;
    strcpy(pup.name, "ky_rgd.pup");
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    sbx.axisLock = 0;
    sbx.swingCount = 4; /* swingCount % 5 == 4 -> allowed ~18% RG Hop-Spin */
    enemy.position = (rdVector3){0.0f, 0.25f, 0.12f};
    bot.now += 2.0f;
    assert(Bot_SbxFireSaber(&self, &enemy, 5, 4.0f, 0.27f) == 1);
    assert(bot.keys[INPUT_FUNC_FIRE2] == 1);
    assert(sbx.teleHopSpins == 1);

    /* Open-ocean Front Flip guard: refuses allowNarrowWaterGap when no dry floor exists! */
    mockHasDryFloor = 0;
    assert(Bot_SbxDirSafe(&self, (rdVector3){0, 1, 0}, 0.65f, 1) == 0);
    mockHasDryFloor = 1;
    assert(Bot_SbxDirSafe(&self, (rdVector3){0, 1, 0}, 0.65f, 1) == 1);

    /* Staff FIRE2: 1-tick pulse + immediate release on tick 2 (deactivated: reset!) & wantForward==0! */
    self.jkFlags = JKBSBX_FLAG_SABERON | JKBSBX_FLAG_DUALSABERS;
    pup.aJoints[JOINTTYPE_SECONDARYWEAP] = 3;
    strcpy(pup.name, "ky_ls.pup");
    enemy.position = (rdVector3){0.0f, 0.22f, 0.0f};
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.saberTapTicks = 0;
    bot.saberReleaseUntil = 0.0f;
    sbx.swingCount = 2; /* swingCount % 3 == 2 -> Staff ls_charge FIRE2! */
    bot.now += 3.0f;
    assert(Bot_SbxFireSaber(&self, &enemy, 5, 4.0f, 0.22f) == 1);
    assert(bot.keys[INPUT_FUNC_FIRE2] == 1 && sbx.axisLock == 1 && sbx.axisLockFast == 1 && sbx.axisLockFwd == 0.0f);
    bot.previous[INPUT_FUNC_FIRE2] = 1;
    bot.keys[INPUT_FUNC_FIRE2] = 0;
    sbx.axisLock = 0;
    assert(Bot_SbxFireSaber(&self, &enemy, 5, 4.0f, 0.22f) == 1);
    assert(bot.keys[INPUT_FUNC_FIRE2] == 0); /* 1-tick release triggers deactivated: multi-hit reset! */

    /* P0-B Flip dead-saber re-arm: saberDisarmedByFlip=1 within 0.75 JKU immediately fires fast FIRE1 & clears latch! */
    sbx.saberDisarmedByFlip = 1;
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.saberReleaseUntil = 0.0f;
    sithWeapon_fireWait = 0.0f;
    enemy.position = (rdVector3){0.0f, 0.65f, 0.0f};
    bot.now += 1.0f;
    assert(Bot_SbxFireSaber(&self, &enemy, 5, 4.0f, 0.65f) == 1);
    assert(bot.keys[INPUT_FUNC_FIRE1] == 1 && sbx.saberDisarmedByFlip == 0);

    /* P0-A + P1 Bot_SbxCombatAim: Hook Kick +14 -> -8 yaw counter-sweep, cooldown preservation,
     * defensive pitch & high-FPS idempotent convergence (zero spinout when |extraYaw| > maxStep)! */
    bot.rawTurn = 0.0f;
    bot.rawPitch = 0.0f;
    sbx.hookKickAt = bot.now - 0.15f;
    sbx.nextHookKickAt = bot.now + 1.85f;
    enemy.position = (rdVector3){0.0f, 0.20f, 0.10f};
    Bot_SbxCombatAim(&self, &enemy);
    assert(bot.rawTurn > 5.0f && bot.rawPitch > 1.0f);
    sbx.hookKickAt = bot.now - 0.30f;
    bot.rawTurn = 0.0f;
    Bot_SbxCombatAim(&self, &enemy);
    assert(bot.rawTurn < -3.0f);
    /* Bug 1 regression (#419): clearing hookKickAt at hkAge > 0.45f MUST preserve nextHookKickAt! */
    sbx.hookKickAt = bot.now - 0.50f;
    flex_t savedNextHk = sbx.nextHookKickAt;
    Bot_SbxCombatAim(&self, &enemy);
    assert(sbx.hookKickAt == 0.0f && sbx.nextHookKickAt == savedNextHk);
    sbx.nextHookKickAt = 0.0f;

    /* Bug 2 regression (#419): idempotent convergence at dt=0.008f (maxStep=5.76 deg < extraYaw=+18 deg)! */
    {
        flex_t savedDt = bot.frameDt;
        rdMatrix34 savedOrient = self.orient;
        bot.frameDt = 0.008f; /* maxStep = 720 * 0.008 = 5.76 deg < 18 deg */
        sbx.saberThrowStartAt = bot.now - 1.00f; /* inbound return phase -> extraYaw = +18 deg */
        sbx.saberThrowUntil = bot.now + 0.50f;
        sbx.saberThrowCurveSide = 1;
        enemy.position = (rdVector3){0.0f, 0.80f, 0.0f};
        flex_t headingDeg = 0.0f;
        for (int step = 0; step < 8; step++) {
            flex_t rad = headingDeg / BOT_DEG;
            self.orient.lvec = (rdVector3){-sinf(rad), cosf(rad), 0.0f};
            self.orient.rvec = (rdVector3){cosf(rad), sinf(rad), 0.0f};
            bot.rawTurn = 0.0f;
            Bot_SbxCombatAim(&self, &enemy);
            headingDeg += bot.rawTurn;
        }
        assert(fabsf(headingDeg - 18.0f) < 0.25f); /* Converges cleanly to +18 deg, NO spinout! */
        assert(fabsf(bot.rawTurn) < 0.10f);        /* Holds 0 deg step once converged! */
        sbx.saberThrowStartAt = 0.0f;
        sbx.saberThrowUntil = 0.0f;
        sbx.saberThrowCurveSide = 0;
        self.orient = savedOrient;
        bot.frameDt = savedDt;
    }

    /* Bug 3 regression (#419): force_jump.cog Midair Force Flip (mflip) MUST latch saberDisarmedByFlip=1! */
    {
        self.attach_flags = 0;
        self.physicsParams.vel = (rdVector3){0.0f, 1.0f, 1.0f};
        enemy.position = (rdVector3){0.0f, 1.0f, 0.80f};
        mockAvail[SITHBIN_F_JUMP] = 1; mockInv[SITHBIN_F_JUMP] = 4.0f; mockAct[SITHBIN_F_JUMP] = 0;
        mockInv[SITHBIN_FORCEMANA] = 100.0f;
        sbx.doneMidairFlip = 0;
        sbx.saberDisarmedByFlip = 0;
        sbx.nextMidairAt = 0.0f;
        bot.forceBin = -1;
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 1.0f;
        assert(Bot_SbxForceCombat(&self, &enemy, 5.0f) == 1);
        assert(sbx.doneMidairFlip == 1 && sbx.saberDisarmedByFlip == 1);
        /* Clean frame T+1 airborne release (v165 fjTapPhase 1 -> 0) before next midair FJ! */
        memcpy(bot.previous, bot.keys, sizeof(bot.previous));
        memset(bot.keys, 0, sizeof(bot.keys));
        bot.now += 0.02f;
        Bot_SbxSoftLandingTick(&self);
        /* Also verify Bot_SbxLedgeRecovery mflip latches saberDisarmedByFlip=1! */
        sbx.hasLastSafe = 1;
        sbx.lastSafePos = (rdVector3){0.0f, 0.0f, 2.0f};
        self.position = (rdVector3){0.0f, 1.2f, 0.5f};
        mockDropLethal = 1;
        sbx.doneMidairFlip = 0;
        sbx.saberDisarmedByFlip = 0;
        sbx.nextMidairAt = 0.0f;
        sbx.inLedgeRec = 0;
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 1.0f;
        assert(Bot_SbxLedgeRecovery(&self) == 1);
        assert(sbx.doneMidairFlip == 1 && sbx.saberDisarmedByFlip == 1);
        memcpy(bot.previous, bot.keys, sizeof(bot.previous));
        memset(bot.keys, 0, sizeof(bot.keys));
        bot.now += 0.02f;
        Bot_SbxSoftLandingTick(&self);
        /* Restore grounded state */
        mockDropLethal = 0;
        self.attach_flags = SITH_ATTACH_SURFACE;
        self.position = (rdVector3){0.0f, 0.0f, 0.0f};
        self.physicsParams.vel = (rdVector3){0.0f, 0.0f, 0.0f};
        sbx.saberDisarmedByFlip = 0;
        sbx.inLedgeRec = 0;
        sbx.teleLedgeRec = 0;
    }

    Bot_SbxLogTelemetry(&self);
    Bot_SbxSeedTerrainNodes();
    Bot_SbxResetLife();
    assert(sbx.lifeIndex == 1);
    /* Verify Lilitari Light Staff 70/30 weighting: Life 1(idx 1) -> Maul (0), Life 2(idx 2) -> Sariss (1), Life 3(idx 3) -> Maul (0) */
    Bot_SbxMaintainLoadout(&self);
    assert(sbx.targetWeapon == JKBSBX_WEAP_SITH && sbx.targetStance == JKBSBX_STANCE_MAUL_STAFF);
    Bot_SbxResetLife();
    Bot_SbxMaintainLoadout(&self);
    assert(sbx.targetWeapon == JKBSBX_WEAP_SITH && sbx.targetStance == JKBSBX_STANCE_SARISS_STAFF);
    Bot_SbxResetLife();
    Bot_SbxMaintainLoadout(&self);
    assert(sbx.targetWeapon == JKBSBX_WEAP_SITH && sbx.targetStance == JKBSBX_STANCE_MAUL_STAFF);

    /* 8b. Tier-2 Lethal Ringout Force Push preempts Saber Throw + Midair 4-part Ledge Recovery chain! */
    mockAvail[37] = 1; mockInv[37] = 4.0f;
    mockAvail[38] = 1; mockInv[38] = 4.0f;
    mockAvail[SITHBIN_F_JUMP] = 1; mockInv[SITHBIN_F_JUMP] = 4.0f;
    mockAvail[SITHBIN_F_SPEED] = 1; mockInv[SITHBIN_F_SPEED] = 4.0f;
    mockInv[SITHBIN_JEDI_RANK] = 8.0f;
    mockInv[SITHBIN_FORCEMANA] = 200.0f;
    mockEnemyAbs = 0;
    mockDropLethal = 1; /* lethal pit right behind enemy along pushDir! */
    mockReqForceBin = -1;
    sbx.nextPushAt = 0.0f;
    sbx.nextSaberThrowAt = 0.0f;
    sbx.saberThrowUntil = 0.0f;
    enemy.position = (rdVector3){0.0f, 0.72f, 0.0f};
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 2.0f;
    assert(Bot_SbxForceCombat(&self, &enemy, 12.0f) == 1);
    assert(mockReqForceBin == JKBSBX_F_PUSH); /* Lethal ringout Push beat Saber Throw! */
    assert(sbx.telePushLedge == 1);

    /* 4-part Midair Ledge Recovery: record lastSafePos, knock off over void -> Speed ON + Halt -> Roll -> Flip -> Halt! */
    mockDropLethal = 0;
    mockHasDryFloor = 1;
    self.attach_flags = SITH_ATTACH_SURFACE;
    self.position = (rdVector3){0.0f, 0.0f, 1.0f};
    Bot_SbxTrackSafePos(&self);
    assert(sbx.hasLastSafe == 1);
    /* Now airborne over Valley Tower chasm at (0, 1.5, 0.4), falling vel.z = -0.35 */
    mockDropLethal = 1;
    mockHasDryFloor = 0;
    self.attach_flags = 0;
    self.position = (rdVector3){0.0f, 1.5f, 0.4f};
    self.physicsParams.vel = (rdVector3){0.0f, 0.5f, -0.35f};
    mockInv[SITHBIN_FORCEMANA] = 160.0f; /* >=140 inLedgeRecovery Speed budget */
    mockAct[SITHBIN_F_SPEED] = 0;
    mockAct[SITHBIN_F_JUMP] = 0;
    sbx.nextMidairAt = 0.0f;
    sbx.nextEvadeAt = 0.0f;
    sbx.nextSpeedOnAt = 0.0f;
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 1.0f;
    /* v165/v168 curPower==21 fix: Force Jump and Force Speed NEVER share the same tick!
       Tick 1: Force Jump Halt fires (and suppresses Speed so curPower stays 21).
       Tick 2: fjTapPhase==1 releases Force Jump cleanly while airborne.
       Tick 3: Emergency Force Speed ON (at >=140 mana) + 0-mana Midair Roll with |slide| == 1.0f! */
    assert(Bot_SbxLedgeRecovery(&self) == 1);
    assert(sbx.teleLedgeRec == 1);
    assert(bot.keys[Bot_PowerKey(SITHBIN_F_JUMP)] == 1);  /* Midair Force Halt (+3.0 Z)! */
    assert(bot.keys[Bot_PowerKey(SITHBIN_F_SPEED)] == 0); /* Suppressed on FJ press tick (curPower==21 invariant)! */
    assert(sbx.teleMidairHalts >= 1);
    /* Tick 2: clean airborne release of Force Jump (fjTapPhase 1 -> 0) */
    memcpy(bot.previous, bot.keys, sizeof(bot.previous));
    memset(bot.keys, 0, sizeof(bot.keys));
    bot.now += 0.02f;
    assert(Bot_SbxLedgeRecovery(&self) == 1);
    Bot_SbxSoftLandingTick(&self);
    assert(bot.keys[Bot_PowerKey(SITHBIN_F_JUMP)] == 0);
    assert(sbx.fjTapPhase == 0);
    /* Tick 3 (Force Jump cooldown active): Emergency Force Speed ON (>=140 mana) + 0-mana Midair Roll with |slide| == 1.0f! */
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 0.02f;
    assert(Bot_SbxLedgeRecovery(&self) == 1);
    assert(bot.keys[Bot_PowerKey(SITHBIN_F_SPEED)] == 1); /* Emergency Force Speed ON on clean non-FJ tick! */
    assert(bot.keys[Bot_PowerKey(JKBSBX_BIN_EVASION)] == 1);
    assert(fabsf(bot.axes[INPUT_FUNC_SLIDE]) == 1.0f); /* NEVER 0 (no Flying Kick)! */
    /* After Halt slows near apex (vel.z = +0.55 in [0.05, 0.65]) -> chains Midair Force Flip (+2.0 Z)! */
    mockAct[SITHBIN_F_SPEED] = 1;
    mockCeilH = 4.0f;
    self.physicsParams.vel.z = 0.55f;
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 0.30f;
    assert(Bot_SbxLedgeRecovery(&self) == 1);
    assert(bot.keys[Bot_PowerKey(SITHBIN_F_JUMP)] == 1);
    assert(sbx.doneMidairFlip == 1);
    /* Clean release tick */
    memcpy(bot.previous, bot.keys, sizeof(bot.previous));
    memset(bot.keys, 0, sizeof(bot.keys));
    bot.now += 0.02f;
    Bot_SbxSoftLandingTick(&self);
    /* Falling again (vel.z = -0.20) resets doneMidairFlip and repeats Force Halt! */
    self.physicsParams.vel.z = -0.20f;
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 0.30f;
    assert(Bot_SbxLedgeRecovery(&self) == 1);
    assert(sbx.doneMidairFlip == 0);
    assert(bot.keys[Bot_PowerKey(SITHBIN_F_JUMP)] == 1);
    memcpy(bot.previous, bot.keys, sizeof(bot.previous));
    memset(bot.keys, 0, sizeof(bot.keys));
    bot.now += 0.02f;
    Bot_SbxSoftLandingTick(&self);
    /* Valley Tower regression: recovery MUST pick upper deck (z=5.20) over fatal ground node (z=-0.50)! */
    {
        sbx.hasLastSafe = 1;
        sbx.lastSafePos = (rdVector3){0.0f, 0.0f, 5.20f};
        self.position = (rdVector3){0.65f, 0.0f, 5.30f};
        bot.nNodes = 1;
        bot.nodes[0].pos = (rdVector3){0.68f, 0.05f, -0.50f};
        bot.nodes[0].sector = &sec0;
        mockHasDryFloor = 1;
        rdVector3 rec = {0, 0, 0};
        assert(Bot_SbxBestRecoveryTarget(&self, &rec) == 1);
        assert(rec.z > 4.0f); /* Upper tower deck beats 5.80u fatal drop below! */
        bot.nNodes = 0;
        /* Shallow water / non-lethal drop MUST NOT trigger void! */
        mockDropLethal = 0;
        assert(Bot_SbxIsOverVoid(&self, self.position, &sec0) == 0);
    }
    /* Exercise Bot_SbxLedgeFlankBias, Bot_SbxCenterlineLethalAhead, NavForceJumpStart,
       Bot_SbxNavJumpActive, Bot_SbxOnForceRequested & Bot_SbxSampleMoveFast */
    mockDropLethal = 0;
    mockHasDryFloor = 1;
    self.attach_flags = SITH_ATTACH_SURFACE;
    self.position = (rdVector3){0.0f, 0.0f, 0.0f};
    self.physicsParams.vel = (rdVector3){0.0f, 0.0f, 0.0f};
    assert(Bot_SbxCenterlineLethalAhead(&self, self.position, &sec0, (rdVector3){0, 1, 0}, 0.42f) == 0);
    mockDropLethal = 1;
    assert(Bot_SbxCenterlineLethalAhead(&self, self.position, &sec0, (rdVector3){0, 1, 0}, 0.42f) == 1);
    /* Active ledge-angle flank bias:
     * (a) When pushDir (+Y) already aligns onto a Tier-2 lethal drop -> returns 0 (don't strafe off!).
     * (b) When drop is ONLY to +X (mockDropLethal == 2) while enemy is at (0, 1.0, 0) -> circles inland (-X)! */
    sbx.nextPushAt = 0.0f;
    sbx.nextFlankScanAt = 0.0f;
    sbx.flankBiasSide = 0;
    sbx.flankBiasUntil = 0.0f;
    mockInv[SITHBIN_FORCEMANA] = 120.0f;
    enemy.position = (rdVector3){0.0f, 1.0f, 0.0f};
    assert(Bot_SbxLedgeFlankBias(&self, &enemy) == 0); /* Already aligned on Tier-2! */
    mockDropLethal = 2; /* Lethal pit ONLY at p.x > 0.25f -> pushDir (+Y) is Tier 0, +X is Tier 2! */
    sbx.nextFlankScanAt = 0.0f;
    int fb = Bot_SbxLedgeFlankBias(&self, &enemy);
    assert(fb == -1); /* Inland side of +X pit is -X (left)! */
    mockDropLethal = 0;
    Bot_SbxOnForceRequested(SITHBIN_F_SPEED);
    assert(sbx.teleSpeedOn >= 1);

    /* Bug 2 regression: Nav Force Jump grace (hold=0.35s, flight=0.60s) + upward +1.80u shortcut climb! */
    {
        self.attach_flags = SITH_ATTACH_SURFACE;
        self.position = (rdVector3){0.0f, 0.0f, 0.0f};
        self.physicsParams.vel = (rdVector3){0.0f, 0.0f, 0.0f};
        sbx.navJumpActive = 0;
        sbx.inLedgeRec = 0;
        int prevLedgeRec = sbx.teleLedgeRec;
        Bot_SbxOnNavForceJumpStart(self.position, (rdVector3){0.0f, 2.5f, 1.80f}, 0.60f, 0.35f);
        assert(Bot_SbxNavJumpActive() == 1);
        /* Still grounded while charging hold=0.35s -> MUST NOT wipe navJumpActive! */
        bot.now += 0.02f; Bot_SbxTrackSafePos(&self); assert(Bot_SbxNavJumpActive() == 1);
        bot.now += 0.18f; Bot_SbxTrackSafePos(&self); assert(Bot_SbxNavJumpActive() == 1);
        bot.now += 0.15f; Bot_SbxTrackSafePos(&self); assert(Bot_SbxNavJumpActive() == 1);
        /* Now airborne rising (+1.80u leap, z=0.25 < target.z - 0.85) over void -> MUST stay in modeNavChain! */
        self.attach_flags = 0;
        self.position = (rdVector3){0.0f, 0.6f, 0.25f};
        self.physicsParams.vel = (rdVector3){0.0f, 1.8f, 2.40f};
        mockDropLethal = 1;
        mockCeilH = 4.0f;
        mockInv[SITHBIN_FORCEMANA] = 120.0f;
        mockAct[SITHBIN_F_JUMP] = 0;
        sbx.doneMidairFlip = 0;
        sbx.nextMidairAt = 0.0f;
        flex_t prevUntil = sbx.navJumpUntil;
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 0.10f;
        assert(Bot_SbxLedgeRecovery(&self) == 1);
        assert(sbx.teleLedgeRec == prevLedgeRec); /* NOT hijacked by emergency ledge rec! */
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_JUMP)] == 1); /* Chains Midair Force Flip toward upper deck! */
        assert(sbx.navJumpUntil >= prevUntil);
        memcpy(bot.previous, bot.keys, sizeof(bot.previous));
        memset(bot.keys, 0, sizeof(bot.keys));
        bot.now += 0.02f;
        Bot_SbxSoftLandingTick(&self);
        /* Falling far below takeoff (z=-1.00 < startZ - 0.85) -> DOES yield to emergency BOT_SBX_LEDGE_REC! */
        self.position = (rdVector3){0.0f, 0.8f, -1.00f};
        self.physicsParams.vel = (rdVector3){0.0f, 0.5f, -0.50f};
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 0.35f;
        assert(Bot_SbxLedgeRecovery(&self) == 1);
        assert(sbx.teleLedgeRec == prevLedgeRec + 1);
        /* Landing back on ground after grace period clears navJumpActive cleanly. */
        mockDropLethal = 0;
        self.attach_flags = SITH_ATTACH_SURFACE;
        self.position = (rdVector3){0.0f, 2.5f, 1.80f};
        bot.now = sbx.navJumpGraceUntil + 0.05f;
        Bot_SbxTrackSafePos(&self);
        assert(Bot_SbxNavJumpActive() == 0);
    }
    bot.axes[INPUT_FUNC_FORWARD] = 1.0f;
    bot.keys[INPUT_FUNC_FAST] = 1;
    Bot_SbxSampleMoveFast(&self, NULL);
    assert(sbx.teleMoveTicks == 1 && sbx.teleFastTicks == 1);
    /* v166: SITH_AF_IMMOBILE and close melee (<0.55u) excluded from fast_pct denominator! */
    self.actorParams.flags |= SITH_AF_IMMOBILE;
    Bot_SbxSampleMoveFast(&self, NULL);
    assert(sbx.teleMoveTicks == 1);
    self.actorParams.flags &= ~SITH_AF_IMMOBILE;
    enemy.position = (rdVector3){self.position.x, self.position.y + 0.30f, self.position.z};
    Bot_SbxSampleMoveFast(&self, &enemy);
    assert(sbx.teleMoveTicks == 1);

    Bot_SbxOnNewWorld();
    assert(Bot_SbxActive() == 1);
    assert(Bot_SbxSectorHazard(&sec2) == 1);

    /* 9. Automatic two-hilt T800, classic Jerec fallback, and long Yun. */
    reset_mocks();
    register_sbx_bins(1);
    strcpy(bot.name, "Bot_T800Hybrid");
    Bot_SbxConfigure();
    assert(Bot_SbxDetect() == 1);
    assert(sbx.targetWeapon == JKBSBX_WEAP_SITH && sbx.targetStance == JKBSBX_STANCE_BOC_DUAL);
    assert(sbx.wantColor == JKBSBX_COLOR_RED);
    for (int b=1; b<=10; b++) { mockAvail[b]=1; mockInv[b]=1.0f; }
    pinfo.curWeaponID = 10;
    self.jkFlags = 0;
    Bot_SbxMaintainLoadout(&self);
    assert(bot.keys[Bot_PowerKey(147)] == 1);

    reset_mocks();
    register_sbx_bins(0);
    strcpy(bot.name, "Bot_T800Hybrid");
    Bot_SbxConfigure();
    assert(Bot_SbxDetect() == 1);
    assert(sbx.wantColor == JKBSBX_COLOR_RED);
    assert(sbx.targetWeapon == JKBSBX_WEAP_SINGLE && sbx.targetStance == JKBSBX_SINGLE_JEREC);
    for (int b = 1; b <= 10; b++) { mockAvail[b] = 1; mockInv[b] = 1.0f; }
    mockAvail[45] = 1; mockInv[45] = 1.0f;
    pinfo.curWeaponID = 10;
    pinfo.curItemID = 45;
    self.jkFlags = 0; /* unlit at spawn */
    strcpy(pup.name, "ky.pup");
    strcpy(weapMesh.filename, "sabg-g.3do");
    Bot_SbxMaintainLoadout(&self);
    assert(bot.keys[Bot_PowerKey(143)] == 1); /* ACTIVATE18 saberswitch ignite */
    /* Now lit in Classic (0), cycles ACTIVATE19 until Jerec (3 ky_je.pup), then logs stance & cycles color to RED */
    self.jkFlags = JKBSBX_FLAG_SABERON;
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 1.0f;
    Bot_SbxMaintainLoadout(&self);
    assert(bot.keys[Bot_PowerKey(144)] == 1); /* ACTIVATE19 saberstance */
    strcpy(pup.name, "ky_je.pup");
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 1.0f;
    Bot_SbxMaintainLoadout(&self);
    assert(sbx.stanceLogged == 1);
    assert(bot.keys[INPUT_FUNC_USEINV] == 1); /* glowcolor step toward RED */
    /* Simulate respawn with stale jkFlags=0x3 and unlit hilt sabg-jerec.3do -> MUST re-ignite via ACTIVATE18! */
    Bot_SbxResetLife();
    self.jkFlags = JKBSBX_FLAG_SABERON | JKBSBX_FLAG_SABERDAMAGE;
    strcpy(weapMesh.filename, "sabg-jerec.3do");
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 1.0f;
    Bot_SbxMaintainLoadout(&self);
    assert(bot.keys[Bot_PowerKey(143)] == 1); /* ACTIVATE18 re-ignite despite stale jkFlags=0x3! */

    reset_mocks();
    register_sbx_bins(1);
    strcpy(bot.name, "Bot_Yun");
    Bot_SbxConfigure();
    assert(Bot_SbxDetect() == 1);
    assert(sbx.wantColor == JKBSBX_COLOR_YELLOW);
    assert(sbx.targetWeapon == JKBSBX_WEAP_LONG && sbx.targetStance == JKBSBX_LONG_NINJA);
    for (int b = 1; b <= 10; b++) { mockAvail[b] = 1; mockInv[b] = 1.0f; }
    mockAvail[45] = 1; mockInv[45] = 1.0f;
    pinfo.curWeaponID = 10; /* spawn with Wep 10 -> selects Wep 9 */
    self.jkFlags = 0;
    Bot_SbxMaintainLoadout(&self);
    assert(bot.keys[INPUT_FUNC_SELECT1 + 9 - 1] == 1); /* SELECT9 */
    pinfo.curWeaponID = 9;
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 1.0f;
    Bot_SbxMaintainLoadout(&self);
    assert(bot.keys[Bot_PowerKey(143)] == 1); /* ACTIVATE18 ignite */
    self.jkFlags = JKBSBX_FLAG_SABERON;
    strcpy(pup.name, "ky_ext.pup"); /* Wep 9 initial stance 0 (Kyle) -> needs 1 tap to Ninja (1) */
    strcpy(weapMesh.filename, "2x_sabg-g.3do");
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 1.0f;
    Bot_SbxMaintainLoadout(&self);
    assert(bot.keys[Bot_PowerKey(144)] == 1); /* ACTIVATE19 saberstance */
    strcpy(pup.name, "ky_nk.pup");
    strcpy(weapMesh.filename, "2x_sabg-y.3do");
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    bot.now += 1.0f;
    Bot_SbxMaintainLoadout(&self);
    assert(sbx.stanceLogged == 1 && sbx.colorLogged == 1);

    /* 10. v165 runtime nav, ledge confidence & soft-landing Force Jump tap checks */
    {
        self.attach_flags = SITH_ATTACH_SURFACE;
        self.position = (rdVector3){0.0f, 0.0f, 0.0f};
        self.physicsParams.vel = (rdVector3){0.0f, 0.0f, 0.0f};
        self.actorParams.health = 100.0f;
        mockInv[SITHBIN_JEDI_RANK] = 4.0f;
        mockInv[SITHBIN_F_JUMP] = 4.0f;
        mockInv[SITHBIN_FORCEMANA] = 100.0f;
        mockHasDryFloor = 1;
        mockDropLethal = 0;
        mockFloorZ = 0.0f;
        assert(Bot_SbxDropSafeForHealth(&self, 4.57f) == 1);
        assert(Bot_SbxDropSafeForHealth(&self, 6.00f) == 1);
        int sprintOk = 0;
        assert(Bot_SbxEffectiveWalkDrop(&self, 1, &sprintOk) >= 4.80f);
        rdVector3 clampedMove = {0, 0, 0};
        assert(Bot_SbxClampCombatMove(&self, (rdVector3){0, 1, 0}, 1.0f, 0.0f, &clampedMove) == 1);
        assert(Bot_SbxGuardShouldBrake(&self, (rdVector3){0, 0.4f, 0}, (rdVector3){0, 0.4f, -0.5f}, &sec0, 0.0f, 1, 0) == 0);
        Bot_SbxCountNavForceJump();
        /* Airborne soft-landing reserve + 2-frame tap state machine */
        self.attach_flags = 0;
        self.position = (rdVector3){0.0f, 0.0f, 0.40f};
        self.physicsParams.vel = (rdVector3){0.0f, 0.0f, -4.40f};
        mockInv[SITHBIN_FORCEMANA] = 25.0f;
        assert(Bot_SbxNeedsLandingManaReserve(&self) == 1);
        sbx.fjTapPhase = 0;
        sbx.nextMidairFjAt = 0.0f;
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 0.5f;
        assert(Bot_SbxSoftLandingTick(&self) == 1);
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_JUMP)] == 1);
        assert(sbx.fjTapPhase == 1);
        /* Next frame airborne release */
        memcpy(bot.previous, bot.keys, sizeof(bot.previous));
        memset(bot.keys, 0, sizeof(bot.keys));
        bot.now += 0.02f;
        assert(Bot_SbxSoftLandingTick(&self) == 1);
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_JUMP)] == 0);
        assert(sbx.fjTapPhase == 0);
        /* Surgical fix #1: Bot_SbxGuardHoldHighGround requires !followingRoute, dist<=2.60u, seen<=0.60s */
        {
            jkPlayer_playerInfos[1].pLocalPlayer = &enemy;
            bot.targetSlot = 1;
            self.position = (rdVector3){0.0f, 0.0f, 0.0f};
            enemy.position = (rdVector3){0.0f, 1.50f, 0.50f};
            bot.seenSlotAt[1] = bot.now - 0.10f;
            bot.followingRoute = 0;
            assert(Bot_SbxGuardHoldHighGround(&self) == 1);
            bot.followingRoute = 1;
            assert(Bot_SbxGuardHoldHighGround(&self) == 0); /* following route -> 0 */
            bot.followingRoute = 0;
            enemy.position = (rdVector3){0.0f, 4.00f, 0.50f};
            assert(Bot_SbxGuardHoldHighGround(&self) == 0); /* > 2.60u away -> 0 */
            enemy.position = (rdVector3){0.0f, 1.50f, 0.50f};
            bot.seenSlotAt[1] = bot.now - 1.20f;
            assert(Bot_SbxGuardHoldHighGround(&self) == 0); /* unseen > 0.60s -> 0 */
            bot.targetSlot = -1;
        }
        /* Surgical fix #2: JHS sec 5 Hint_Walk seam (<=0.40s, z>-0.15, vz>-0.90) & never record FALLDEATH lastSafePos */
        {
            SithSector secFd;
            memset(&secFd, 0, sizeof(secFd));
            secFd.id = 5;
            secFd.flags = SITH_SECTOR_FALLDEATH;
            SithSector *savedSec = self.sector;
            self.sector = &secFd;
            self.attach_flags = SITH_ATTACH_THINGFACE;
            self.position = (rdVector3){-0.36f, -9.35f, 0.13f};
            sbx.hasLastSafe = 0;
            sbx.lastSafeSec = NULL;
            Bot_SbxTrackSafePos(&self);
            assert(sbx.hasLastSafe == 0); /* NEVER record lastSafePos in FALLDEATH sector! */
            /* Stepping off fixture 181 across 0.17s seam onto sec 7 -> LedgeRecovery skips! */
            self.attach_flags = 0;
            self.physicsParams.vel = (rdVector3){0.0f, -0.50f, -0.08f};
            bot.hintWalkActive = 0;
            bot.hintWalkAt = bot.now - 0.17f;
            sbx.hasLastSafe = 1;
            sbx.lastSafePos = (rdVector3){0.0f, -10.5f, 0.0f};
            sbx.lastSafeSec = &sec0;
            mockDropLethal = 1;
            mockHasDryFloor = 0;
            assert(Bot_SbxLedgeRecovery(&self) == 0); /* Seam uninterrupted! */
            /* True slip (vz <= -0.90f) -> LedgeRecovery catches immediately! */
            self.physicsParams.vel.z = -1.10f;
            sbx.fjTapPhase = 0;
            sbx.nextMidairAt = 0.0f;
            sbx.nextMidairFjAt = 0.0f;
            mockInv[SITHBIN_FORCEMANA] = 100.0f;
            assert(Bot_SbxLedgeRecovery(&self) == 1);
            /* Clean up */
            bot.hintWalkAt = 0.0f;
            sbx.fjTapPhase = 0;
            self.sector = savedSec;
            mockDropLethal = 0;
            mockHasDryFloor = 1;
        }
        /* Surgical fix #3: Part B Ground Force Jump blocked when 0.60/1.20/1.80u heading lands over FALLDEATH hazard */
        {
            self.attach_flags = SITH_ATTACH_SURFACE;
            self.position = (rdVector3){0.0f, 0.0f, 0.0f};
            self.physicsParams.vel = (rdVector3){0.0f, 0.0f, 0.0f};
            enemy.position = (rdVector3){1.20f, 0.0f, 1.00f};
            mockCeilH = 6.0f;
            mockInv[SITHBIN_FORCEMANA] = 150.0f;
            mockInv[SITHBIN_F_JUMP] = 4.0f;
            sbx.nextGroundJumpAt = 0.0f;
            bot.nextJump = 0.0f;
            bot.forceBin = -1;
            mockDropLethal = 2; /* p.x > 0.25f && p.y <= 1.10f -> true hazard along +X! */
            mockHasDryFloor = 1;
            mockReqForceBin = -1;
            assert(Bot_SbxTryGroundForceJump(&self, &enemy) == 0);
            mockDropLethal = 0;
        }
        /* jhs_start.cog bin 20 = 0 fallback: F_JUMP = 4 still works! */
        mockInv[SITHBIN_JEDI_RANK] = 0.0f;
        assert(Bot_SbxEffectiveJediRank(&self) == 4);
    }
    /* 11. v166 runtime seams: 9.20u drop safe, 25-mana void reserve, ceiling-aware under-bridge swing, FFA INTERCEPT */
    {
        self.attach_flags = SITH_ATTACH_SURFACE;
        self.position = (rdVector3){0.0f, 0.0f, 0.0f};
        self.physicsParams.vel = (rdVector3){0.0f, 0.0f, 0.0f};
        self.actorParams.health = 100.0f;
        mockInv[SITHBIN_JEDI_RANK] = 4.0f;
        mockInv[SITHBIN_F_JUMP] = 4.0f;
        mockInv[SITHBIN_FORCEMANA] = 40.0f;
        assert(Bot_SbxDropSafeForHealth(&self, 8.90f) == 1);
        assert(Bot_SbxDropSafeForHealth(&self, 9.20f) == 1);
        assert(Bot_SbxDropSafeForHealth(&self, 9.50f) == 0);
        /* v168: Void-edge 80-mana reserve blocks 20-mana Speed at 95 mana (allows 100) and 250-mana Destruction at 310 (allows 330)! */
        mockNearHazard = 1;
        mockInv[SITHBIN_FORCEMANA] = 95.0f;
        assert(Bot_SbxVoidReserveBlocks(&self, SITHBIN_F_SPEED) == 1);
        mockInv[SITHBIN_FORCEMANA] = 100.0f;
        assert(Bot_SbxVoidReserveBlocks(&self, SITHBIN_F_SPEED) == 0);
        mockInv[SITHBIN_FORCEMANA] = 310.0f;
        assert(Bot_SbxVoidReserveBlocks(&self, SITHBIN_F_DESTRUCTION) == 1);
        mockInv[SITHBIN_FORCEMANA] = 330.0f;
        assert(Bot_SbxVoidReserveBlocks(&self, SITHBIN_F_DESTRUCTION) == 0);
        mockNearHazard = 0;
        /* Ceiling-aware under-bridge void recovery: solid underside (ceilH=0.80) swings laterally instead of burning FJ! */
        self.attach_flags = 0;
        self.position = (rdVector3){0.0f, 1.2f, 0.2f};
        self.physicsParams.vel = (rdVector3){0.0f, 0.0f, -0.40f};
        sbx.hasLastSafe = 1;
        sbx.lastSafePos = (rdVector3){0.0f, 0.0f, 1.80f};
        sbx.lastSafeSec = &sec0;
        mockDropLethal = 1;
        mockHasDryFloor = 0;
        mockCeilH = 0.80f;
        mockInv[SITHBIN_FORCEMANA] = 100.0f;
        sbx.fjTapPhase = 0;
        sbx.nextMidairAt = 0.0f;
        sbx.nextMidairFjAt = 0.0f;
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 1.0f;
        assert(Bot_SbxLedgeRecovery(&self) == 1);
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_JUMP)] == 0); /* Swings laterally instead of slamming underside! */
        mockCeilH = 4.0f;
        mockDropLethal = 0;
        mockHasDryFloor = 1;
        self.attach_flags = SITH_ATTACH_SURFACE;
        self.position = (rdVector3){0.0f, 0.0f, 0.0f};
        /* Seam 4: FFA INTERCEPT enabled after >6.0s out of combat */
        nav.ctf = 0;
        nav.objective = 0;
        bot.targetSlot = -1;
        sbx.lastCombatAt = bot.now - 7.5f;
        bot.nNodes = 1;
        bot.nodes[0].pos = (rdVector3){1.0f, 1.0f, 0.0f};
        bot.nodes[0].sector = &sec0;
        jkPlayer_playerInfos[1].pLocalPlayer = &enemy;
        enemy.position = (rdVector3){1.1f, 1.0f, 0.0f};
        enemy.actorParams.health = 100.0f;
        assert(Bot_SbxSelectObjective(&self) == 1);
        assert(nav.objective == BOT_OBJECTIVE_INTERCEPT);
        /* Seam 4 fallback node checks (within 3.5u horiz / 2.5u vert) */
        flex_t dists[BOT_NODES];
        for (int k = 0; k < BOT_NODES; k++) dists[k] = 1e20f;
        dists[0] = 2.0f;
        assert(Bot_SbxObjectiveFallbackNode(&self, dists) == 0);
        int pSlot = -1;
        assert(Bot_SbxPursuitFallbackNode(&self, -1, dists, &pSlot) == 0 && pSlot == 1);
        /* Exercise Seam 1-3 top-level dispatches cleanly */
        Bot_SbxNoteCombat(&self, &enemy);
        assert(sbx.lastCombatAt == bot.now);
        rdVector3 blk = {0, 0, 0};
        assert(Bot_SbxNearLethalDrop(&self, self.position, &sec0, 0.50f) == 0);
        assert(Bot_SbxNearLethalDropDir(&self, self.position, &sec0, (rdVector3){0,1,0}, 0.50f) == 0);
        self.physicsParams.surfDrag = 4.0f;
        self.actorParams.maxThrust = 4.0f;
        assert(Bot_SbxRunway(&self, 1, 0) > 0.0f);
        assert(Bot_SbxGroundCorridor(&self, (rdVector3){0,1,0}, 0, 0.40f, 0, &blk) == 1);
        assert(Bot_SbxRunSafeDrop(&self, (rdVector3){0,1,0}, 0, 0) == 1);
        assert(Bot_SbxPitJumpOut(&self, (rdVector3){0,1,0}) == 0);
        Bot_SbxGuardGround(&self);
        Bot_SbxTryMovementSpeed(&self);
        Bot_SbxAerialTick(&self);
        {
            BotNode na = {.pos = {0,0,2.0f}, .sector = &sec0, .avoidUntil = 0.0f};
            BotNode nb = {.pos = {0,0.4f,0.0f}, .sector = &sec0, .avoidUntil = 0.0f};
            flex_t dur = 0.0f, hld = 0.0f;
            bot.world = &w;
            bot.world->gravity = 4.0f;
            nav.jumpVelocity = 1.5f; nav.maxRunSpeed = 2.5f;
            sithPlayer_g_pLocalPlayerThing = &self;
            self.moveSize = 0.065f; self.physicsParams.airDrag = 0.5f;
            bot.physicsStep = 0.02f;
            (void)Bot_SbxDropArcClear(&na, &nb, &dur);
            (void)Bot_SbxMflipForceJump(&nb, &na, 4, &dur, &hld);
        }
        bot.nNodes = 0;
    }
    /* 12. v167 runtime tests: pitch leveling, close-overlap pitch clamp, Academy Dual stepping + v1 fallback, relaxed Hook Kick */
    {
        /* (a) Bot_SbxLevelPitch smooths stuck -80 deg back to 0 when roaming dry ground with no target/routeAim/pitch input */
        self.sector = &sec0;
        sec0.flags = 0;
        self.actorParams.headPYR.x = -80.0f;
        bot.routeAim = 0;
        bot.rawPitch = 0.0f;
        bot.axes[INPUT_FUNC_PITCH] = 0.0f;
        bot.frameDt = 0.05f;
        Bot_SbxPostMoveTick(&self, NULL);
        assert(fabsf(bot.rawPitch - 12.0f) < 0.05f); /* 240 * 0.05 = +12 deg upward */
        /* Skips underwater! */
        sec0.flags = SITH_SECTOR_UNDERWATER;
        bot.rawPitch = 0.0f;
        Bot_SbxLevelPitch(&self, NULL);
        assert(fabsf(bot.rawPitch) < 0.001f);
        sec0.flags = 0;
        /* (b) Bot_SbxCombatAim clamps close overlap (horiz=0.005, dz=-0.30) into [-42, +55] deg instead of -80! */
        self.position = (rdVector3){0.0f, 0.0f, 0.30f};
        self.actorParams.headPYR.x = 0.0f;
        enemy.position = (rdVector3){0.0f, 0.005f, 0.0f};
        bot.rawPitch = 0.0f;
        bot.frameDt = 0.25f;
        Bot_SbxCombatAim(&self, &enemy);
        assert(bot.rawPitch >= -42.05f && bot.rawPitch <= -41.95f);
        self.position = (rdVector3){0.0f, 0.0f, 0.0f};
        /* (c) Academy Dual stepping via ACTIVATE20 -> Boc -> ACTIVATE19 -> Academy (<=2 taps from Staff!) + v1 fallback */
        sbx.stylePref = JKBSBX_STYLE_ACADEMY_DUAL;
        sbx.academyDualMissing = 0;
        sbx.dualRetargetLive = 1;
        sbx.hasDualAddon = 1;
        sbx.stanceSteps = 0;
        sbx.stanceLogged = 0;
        sbx.nextStanceAt = 0.0f;
        pinfo.curWeaponID = JKBSBX_WEAP_SITH;
        self.jkFlags = JKBSBX_FLAG_SABERON | JKBSBX_FLAG_DUALSABERS;
        strcpy(weapMesh.filename, "ls_sabg-r.3do");
        strcpy(pup.name, "ky_ls.pup");
        pup.aJoints[JOINTTYPE_SECONDARYWEAP] = 3;
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 1.0f;
        Bot_SbxMaintainLoadout(&self);
        assert(bot.keys[Bot_PowerKey(JKBSBX_BIN_DUALSABERS)] == 1); /* Tap 1: ACTIVATE20 split to Boc! */
        strcpy(pup.name, "ky_bo.pup");
        pup.aJoints[JOINTTYPE_SECONDARYWEAP] = 4;
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 0.5f;
        Bot_SbxMaintainLoadout(&self);
        assert(bot.keys[Bot_PowerKey(JKBSBX_BIN_SABERSTANCE)] == 1); /* Tap 2: ACTIVATE19 to Academy Dual! */
        strcpy(pup.name, "ky_ja.pup");
        assert(Bot_SbxCurrentStance(&self) == JKBSBX_STANCE_ACADEMY_DUAL);
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 0.5f;
        Bot_SbxMaintainLoadout(&self);
        assert(sbx.stanceLogged == 1 && sbx.stanceSteps == 0);
        /* Dual v1 fallback: when ky_ja.pup never appears after 4 taps -> sets academyDualMissing=1 without looping! */
        sbx.stanceLogged = 0;
        sbx.stanceSteps = 4;
        strcpy(pup.name, "ky_bo.pup");
        bot.now += 0.5f;
        Bot_SbxMaintainLoadout(&self);
        assert(sbx.academyDualMissing == 1 && sbx.stanceSteps == 0);
        /* (d) Relaxed Standing Hook Kick fires at dist=0.28f with 2.20s cooldown! */
        self.attach_flags = SITH_ATTACH_SURFACE;
        self.position = (rdVector3){0.0f, 0.0f, 0.0f};
        self.orient.lvec = (rdVector3){0.0f, 1.0f, 0.0f};
        enemy.position = (rdVector3){0.0f, 0.28f, 0.0f};
        enemy.orient.lvec = (rdVector3){0.0f, -1.0f, 0.0f};
        enemy.actorParams.health = 40.0f;
        jkPlayer_playerInfos[1].pLocalPlayer = &enemy;
        sbx.nextHookKickAt = 0.0f;
        sbx.nextEvadeAt = 0.0f;
        sbx.saberThrowUntil = 0.0f;
        bot.forceBin = -1;
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 1.0f;
        assert(Bot_SbxEvasionTick(&self, &enemy) == 1);
        assert(bot.keys[Bot_PowerKey(JKBSBX_BIN_EVASION)] == 1);
        assert(fabsf(sbx.nextHookKickAt - (bot.now + 2.20f)) < 0.01f);
    }
    /* 13. v168 runtime tests: active void drain shutoff, 0.10s mhalt->mflip chain, inboard anchor protection, and SBX Dark Side Force Destruction */
    {
        /* (a) Inboard anchor protection in Bot_SbxTrackSafePos: moving onto cliff lip preserves prior inboard anchor!
         *     mockDropLethal=2 places a real void cliff at x > 0.25f (y <= 1.10f):
         *       - x = -2.0f is safely inboard (all 0.45u radial probes safe -> curInboard=1)
         *       - x =  0.0f is on the cliff lip (+0.45u probe hits x=0.45 > 0.25 -> curInboard=0) */
        self.sector = &sec0;
        sec0.flags = 0;
        self.attach_flags = SITH_ATTACH_SURFACE;
        self.position = (rdVector3){-2.0f, 0.0f, 1.0f};
        mockHasDryFloor = 1;
        mockDropLethal = 2;
        mockNearHazard = 0;
        sbx.hasLastSafe = 0;
        sbx.lastSafeSec = NULL;
        Bot_SbxTrackSafePos(&self);
        assert(sbx.hasLastSafe == 1 && fabsf(sbx.lastSafePos.x - (-2.0f)) < 1e-4f);
        /* Step onto cliff lip (x=0.0f, 0.25u from void): inboard lastSafePos (-2.0f) MUST NOT be overwritten! */
        self.position = (rdVector3){0.0f, 0.0f, 1.0f};
        Bot_SbxTrackSafePos(&self);
        assert(fabsf(sbx.lastSafePos.x - (-2.0f)) < 1e-4f);

        /* (b) Bot_SbxLedgeRecovery at mana=76 with DeadlySight(34)+Seeing(23)+Speed(22) active:
         *     Tick 1 fires FJ mhalt (and suppresses drain shutoff so curPower==21!).
         *     Tick 2 releases FJ cleanly.
         *     Tick 3 shuts off Deadly Sight (34), then Seeing (23), then Speed (22), NEVER toggling Speed ON!
         *     0.10s later while climbing fast (vel.z = +2.40) immediately chains MFLIP! */
        self.attach_flags = 0;
        self.position = (rdVector3){0.0f, 1.5f, 0.2f};
        self.physicsParams.vel = (rdVector3){0.0f, 0.4f, -0.08f}; /* inside old [-0.10, +0.05] dead zone! */
        mockDropLethal = 1;
        mockHasDryFloor = 0;
        mockCeilH = 5.0f;
        mockInv[SITHBIN_JEDI_RANK] = 8.0f;
        mockAvail[SITHBIN_F_JUMP] = 1; mockInv[SITHBIN_F_JUMP] = 4.0f; mockAct[SITHBIN_F_JUMP] = 0;
        mockAvail[SITHBIN_F_SPEED] = 1; mockInv[SITHBIN_F_SPEED] = 4.0f; mockAct[SITHBIN_F_SPEED] = 1;
        mockAvail[SITHBIN_F_SEEING] = 1; mockInv[SITHBIN_F_SEEING] = 4.0f; mockAct[SITHBIN_F_SEEING] = 1;
        mockAvail[SITHBIN_F_DEADLYSIGHT] = 1; mockInv[SITHBIN_F_DEADLYSIGHT] = 4.0f; mockAct[SITHBIN_F_DEADLYSIGHT] = 1;
        mockInv[SITHBIN_FORCEMANA] = 76.0f;
        sbx.inLedgeRec = 0;
        sbx.fjTapPhase = 0;
        sbx.doneMidairFlip = 0;
        sbx.nextMidairAt = 0.0f;
        sbx.nextMidairFjAt = 0.0f;
        sbx.nextToggleOffAt = 0.0f;
        sbx.nextSpeedOnAt = 0.0f;
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 1.0f;
        assert(Bot_SbxLedgeRecovery(&self) == 1);
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_JUMP)] == 1); /* Immediate MHALTTAP at vz = -0.08! */
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_DEADLYSIGHT)] == 0); /* Suppressed on FJ tick */
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_SPEED)] == 0);
        /* Tick 2: clean airborne release */
        memcpy(bot.previous, bot.keys, sizeof(bot.previous));
        memset(bot.keys, 0, sizeof(bot.keys));
        bot.now += 0.02f;
        assert(Bot_SbxLedgeRecovery(&self) == 1);
        Bot_SbxSoftLandingTick(&self);
        assert(sbx.fjTapPhase == 0);
        /* Tick 3 (non-FJ tick during 0.10s cadence): Step 2b kills Deadly Sight (34) first! */
        self.physicsParams.vel.z = 2.40f; /* Post-halt ascent */
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 0.02f;
        assert(Bot_SbxLedgeRecovery(&self) == 1);
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_DEADLYSIGHT)] == 1);
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_JUMP)] == 0);
        mockAct[SITHBIN_F_DEADLYSIGHT] = 0;
        /* Tick 4 (0.10s cadence elapsed while still climbing fast at vel.z = +2.40): immediate MFLIP! */
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 0.10f;
        assert(Bot_SbxLedgeRecovery(&self) == 1);
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_JUMP)] == 1 && sbx.doneMidairFlip == 1);
        /* Release FJ, then drain shutoff kills Speed (22, 20/s) before Seeing (23, 15/s) on subsequent non-FJ ticks! */
        memcpy(bot.previous, bot.keys, sizeof(bot.previous));
        memset(bot.keys, 0, sizeof(bot.keys));
        bot.now += 0.02f;
        Bot_SbxSoftLandingTick(&self);
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 0.14f;
        assert(Bot_SbxLedgeRecovery(&self) == 1);
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_SPEED)] == 1); /* Speed (20/s) toggled OFF first (<100)! */
        mockAct[SITHBIN_F_SPEED] = 0;
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 0.14f;
        assert(Bot_SbxLedgeRecovery(&self) == 1);
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_SEEING)] == 1); /* Seeing (15/s) toggled OFF next! */
        mockAct[SITHBIN_F_SEEING] = 0;
        /* Once Speed is OFF at mana=76 (<140), Step 3 MUST NOT turn Speed back ON! */
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now += 0.14f;
        assert(Bot_SbxLedgeRecovery(&self) == 1);
        assert(bot.keys[Bot_PowerKey(SITHBIN_F_SPEED)] == 0);

        /* (c) Dark Side Force Destruction (Bin 33) runtime checks in Bot_SbxForceCombat */
        mockDropLethal = 0;
        mockHasDryFloor = 1;
        mockNearHazard = 0;
        mockEnemyAbs = 0;
        mockFwdRayHit = -1.0f;
        mockDestBlast = 0.70f;
        mockDestImmune = 0;
        self.attach_flags = SITH_ATTACH_SURFACE;
        self.position = (rdVector3){0.0f, 0.0f, 0.097f}; /* exact Kyle standing height above floor z=0 */
        self.actorParams.eyeOffset = (rdVector3){0.0f, 0.0f, 0.064f};
        self.actorParams.headPYR = (rdVector3){0.0f, 0.0f, 0.0f};
        self.orient.lvec = (rdVector3){0.0f, 1.0f, 0.0f};
        self.orient.rvec = (rdVector3){1.0f, 0.0f, 0.0f};
        self.orient.uvec = (rdVector3){0.0f, 0.0f, 1.0f};
        self.physicsParams.vel = (rdVector3){0.0f, 0.0f, 0.0f};
        self.actorParams.health = 100.0f;
        enemy.position = (rdVector3){0.0f, 3.40f, 0.097f};
        enemy.physicsParams.vel = (rdVector3){0.0f, 0.0f, 0.0f};
        enemy.actorParams.health = 100.0f;
        mockFloorZ = 0.0f;
        mockAvail[SITHBIN_F_DESTRUCTION] = 1;
        mockInv[SITHBIN_F_DESTRUCTION] = 4.0f;
        mockAct[SITHBIN_F_DESTRUCTION] = 0;
        pinfo.aItems[SITHBIN_F_DESTRUCTION].binWait = 0.0f;
        mockInv[SITHBIN_FORCEMANA] = 280.0f;
        sbx.inLedgeRec = 0;
        sbx.navJumpActive = 0;
        sbx.inFormalDuel = 0;
        sbx.nextDestructionAt = 0.0f;
        sbx.teleDestruction = 0;
        bot.forceBin = -1;
        mockReqForceBin = -1;
        bot.now += 2.0f;
        sithTime_g_secGameTime = bot.now;
        assert(Bot_SbxForceCombat(&self, &enemy, 3.0f) == 1);
        assert(mockReqForceBin == SITHBIN_F_DESTRUCTION);
        assert(sbx.teleDestruction == 1);
        assert(fabsf(sbx.nextDestructionAt - (bot.now + 2.80f)) < 0.01f);

        /* Shooter-immune (0x40 stock JK1MP/Bespin/JHS) fires crisply at dist=1.80u, mana=275! */
        mockDestBlast = 2.00f;
        mockDestImmune = 1;
        enemy.position = (rdVector3){0.0f, 1.80f, 0.097f};
        mockInv[SITHBIN_FORCEMANA] = 275.0f;
        mockReqForceBin = -1;
        sbx.nextDestructionAt = 0.0f;
        bot.now += 3.0f;
        sithTime_g_secGameTime = bot.now;
        assert(Bot_SbxForceCombat(&self, &enemy, 3.0f) == 1);
        assert(mockReqForceBin == SITHBIN_F_DESTRUCTION && sbx.teleDestruction == 2);
        mockDestBlast = 0.70f;
        mockDestImmune = 0;
        enemy.position = (rdVector3){0.0f, 3.40f, 0.097f};
        mockInv[SITHBIN_FORCEMANA] = 300.0f;

        /* Blocked when enemy is Absorbing */
        mockEnemyAbs = 1;
        mockReqForceBin = -1;
        sbx.nextDestructionAt = 0.0f;
        bot.now += 3.0f;
        sithTime_g_secGameTime = bot.now;
        assert(Bot_SbxForceCombat(&self, &enemy, 3.0f) == 0);
        assert(mockReqForceBin == -1);
        mockEnemyAbs = 0;

        /* Blocked when forward / +-10 deg cone hits wall at 1.50u (< 1.75u) */
        mockFwdRayHit = 1.50f;
        mockReqForceBin = -1;
        sbx.nextDestructionAt = 0.0f;
        bot.now += 3.0f;
        sithTime_g_secGameTime = bot.now;
        assert(Bot_SbxForceCombat(&self, &enemy, 3.0f) == 0);
        assert(mockReqForceBin == -1);
        mockFwdRayHit = -1.0f;

        /* Blocked near void at mana=310 (<330), ALLOWED near void at mana=330! */
        mockNearHazard = 1;
        mockInv[SITHBIN_FORCEMANA] = 310.0f;
        mockReqForceBin = -1;
        sbx.nextDestructionAt = 0.0f;
        bot.now += 3.0f;
        sithTime_g_secGameTime = bot.now;
        assert(Bot_SbxForceCombat(&self, &enemy, 3.0f) == 0);
        assert(mockReqForceBin == -1);
        mockInv[SITHBIN_FORCEMANA] = 330.0f;
        assert(Bot_SbxForceCombat(&self, &enemy, 3.0f) == 1);
        assert(mockReqForceBin == SITHBIN_F_DESTRUCTION && sbx.teleDestruction == 3);
        mockNearHazard = 0;
    }
    printf("PASS [2/2] Runtime SBX detection, Wep 5/9/10 stance+color maintenance, Academy Dual + v1 fallback, pitch leveling, Hook Kick, Saber Throw, 5x Toggles, v168 Void FJ Chain & Destruction\n");
    return 0;
}
"""


def check_source_invariants(src_root: Path) -> None:
    is_wasm = "jkBotWebOption" in (src_root / "src/Gui/jkGUIMultiplayer.c").read_text()
    required_files = [
        "src/AI/jkBotSbx.h",
        "src/AI/jkBotSbx.inc",
        "src/AI/jkBotSbxLoco.inc",
        "src/AI/jkBot.c",
        "src/AI/jkBotBehavior.inc",
        "src/AI/jkBotCombat.inc",
        "src/AI/jkBotForce.inc",
        "src/AI/jkBotNavigation.inc",
        "src/AI/jkBotNavigate.inc",
    ]
    for rel in required_files:
        assert (src_root / rel).is_file(), f"Missing {rel}"

    bot_c = (src_root / "src/AI/jkBot.c").read_text()
    for needle in (
        '#include "AI/jkBotSbx.h"',
        '#include "AI/jkBotSbx.inc"',
        '#include "AI/jkBotSbxLoco.inc"',
        "Bot_SbxConfigure()",
        "Bot_SbxOnNewWorld()",
        "Bot_SbxMaintainLoadout(self)",
        "Bot_SbxPostMoveTick(self,target)",
        "Bot_SbxLogTelemetry(self)",
        "Bot_SbxSectorHazard(s)",
    ):
        assert needle in bot_c, f"Missing {needle} in jkBot.c"

    force_inc = (src_root / "src/AI/jkBotForce.inc").read_text()
    assert "jkBotSbx_ForceReplacedBySaberThrow" in force_inc
    assert "Bot_SbxForceCombat(self,target,aimError)" in force_inc
    assert "!(Bot_SbxActive() && (bin==JKBSBX_F_PUSH || bin==SITHBIN_F_SPEED))" in force_inc
    assert "Bot_SbxDestructionTemplateInfo(" in force_inc
    assert "!Bot_SbxActive()" in force_inc
    sbx_inc = (src_root / "src/AI/jkBotSbx.inc").read_text()
    assert "Bot_SbxTryForceDestruction(" in sbx_inc

    nav_inc = (src_root / "src/AI/jkBotNavigation.inc").read_text()
    assert "Bot_SbxSeedTerrainNodes()" in nav_inc
    assert "Bin 62 is Sith Talisman" in nav_inc

    if is_wasm:
        gui = (src_root / "src/Gui/jkGUIMultiplayer.c").read_text()
        assert '#include "AI/jkBotSbx.h"' in gui
        assert '{"sbx","JK_BOT_SBX"}' in gui
        assert "jkBotSbx_DefaultBotColor(name)" in gui
        assert '"lblue"' in gui and '"dpurple"' in gui and '"silver"' in gui
        assert "sbx.inFormalDuel=1;" in bot_c
    else:
        main_c = (src_root / "src/Main/Main.c").read_text()
        assert '#include "AI/jkBotSbx.h"' in main_c
        assert "jkBotSbx_ParseColor(saberEnv, Main_botName)" in main_c
        assert "jkBotSbx_MpcColorMats(" in main_c
    assert "JKBSBX_WEAP_LONG" in bot_c
    assert "Bot_SbxLedgeRecovery(self)" in bot_c
    assert "Bot_SbxLedgeFlankBias(self,target)" in bot_c
    loco_inc = (src_root / "src/AI/jkBotSbxLoco.inc").read_text()
    assert "Bot_SbxCenterlineLethalAhead(" in loco_inc
    assert "Bot_SbxRunSafeDrop(" in bot_c
    assert "Bot_SbxAerialTick(" in bot_c
    nav_run = (src_root / "src/AI/jkBotNavigate.inc").read_text()
    assert "Bot_SbxOnNavForceJumpStart(" in nav_run
    assert "Bot_SbxGuardGround(" in nav_run
    assert "Bot_SbxNavJumpActive()" in loco_inc
    combat_inc = (src_root / "src/AI/jkBotCombat.inc").read_text()
    assert "Bot_SbxCombatAim(self, target);" in combat_inc


FORCE_READY_TEST_TEMPLATE = r"""
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define JKBOT_SBX_ACTIVE 1
#define COG_CRC32_SYMBOL_NAMES 1
typedef float flex_t;
enum {
    SITHBIN_FORCEMANA = 14, SITHBIN_JEDI_RANK = 20,
    SITHBIN_F_JUMP = 21, SITHBIN_F_SPEED = 22, SITHBIN_F_SEEING = 23,
    SITHBIN_F_PULL = 24, SITHBIN_F_HEALING = 25, SITHBIN_F_PERSUASION = 26,
    SITHBIN_F_BLINDING = 27, SITHBIN_F_ABSORB = 28, SITHBIN_F_PROTECTION = 29,
    SITHBIN_F_THROW = 30, SITHBIN_F_GRIP = 31, SITHBIN_F_LIGHTNING = 32,
    SITHBIN_F_DESTRUCTION = 33, SITHBIN_F_DEADLYSIGHT = 34,
    SITHBIN_S_LIGHT = 35, SITHBIN_S_DARK = 36,
    SITH_AF_BLIND = 0x800, SITH_AF_CONTROLSDISABLED = 0x40000,
    MULTIMODEFLAG_TEAMS = 0x1,
    BT_ABSORB_RESERVE = 1, BT_SPEED_UPKEEP = 2
};
typedef struct { flex_t binWait; } SithItem;
typedef struct { int curWeaponID; SithItem aItems[200]; } SithPlayerInfo;
typedef struct { SithPlayerInfo *pPlayer; uint32_t flags; flex_t health; } SithActorParams;
typedef struct { SithActorParams actorParams; } SithThing;
static struct { int forceEnabled; int fistsPeace; int targetSlot; flex_t now; flex_t grippedUntil; } bot;
static int sithNet_MultiModeFlags = 0;
static flex_t sithTime_g_secGameTime = 10.0f;
static int mockSbxActive = 1, mockHasSaberThrow = 1, mockSpeedUpkeep = 0, mockAbsorbReserve = 1;
static flex_t mockInv[200];
static int mockAvail[200], mockAct[200];
#define BT_ON(flag) ((BT_##flag == BT_ABSORB_RESERVE) ? mockAbsorbReserve : mockSpeedUpkeep)
static flex_t Bot_Clamp(flex_t v, flex_t lo, flex_t hi) { return v < lo ? lo : (v > hi ? hi : v); }
static int Bot_SbxActive(void) { return mockSbxActive; }
static int Bot_SbxHasSaberThrow(SithThing *s) { (void)s; return mockHasSaberThrow; }
static flex_t sithInventory_GetInventory(SithThing *s, int b) { (void)s; return mockInv[b]; }
static int sithInventory_IsInventoryAvailable(SithThing *s, int b) { (void)s; return mockAvail[b]; }
static int sithInventory_IsInventoryActivated(SithThing *s, int b) { (void)s; return mockAct[b]; }
static int sithInventory_GetCurrentWeapon(SithThing *s) { return s->actorParams.pPlayer->curWeaponID; }
static int Bot_PowerKey(int bin) { return bin >= 21 && bin <= 38 ? bin : -1; }
static int Bot_ForceVictim(int bin, int *v) { (void)bin; *v = 1; return 1; }
static int Bot_HostileForce(int bin) { return bin == 38 || bin == 37 || (bin >= 30 && bin <= 34); }
static int Bot_AbsorbDown(SithThing *self) {
    (void)self;
    return mockAvail[SITHBIN_F_ABSORB] && mockInv[SITHBIN_F_ABSORB] > 0.0f && !mockAct[SITHBIN_F_ABSORB];
}
#include "AI/jkBotSbx.h"
/* SLICED_FORCE_COST_AND_READY */
int main(void) {
    SithPlayerInfo pi = {0};
    SithThing self = {0};
    self.actorParams.pPlayer = &pi;
    self.actorParams.health = 100.0f;
    pi.curWeaponID = JKBSBX_WEAP_SINGLE;
    bot.forceEnabled = 1;
    bot.now = 10.0f;
    mockInv[SITHBIN_JEDI_RANK] = 8.0f;
    /* Light Jedi with Absorb available & DOWN, ABSORB_RESERVE=1, SPEED_UPKEEP=0 */
    mockAvail[SITHBIN_F_ABSORB] = 1; mockInv[SITHBIN_F_ABSORB] = 4.0f; mockAct[SITHBIN_F_ABSORB] = 0;
    mockAvail[JKBSBX_F_PUSH] = 1;    mockInv[JKBSBX_F_PUSH] = 4.0f;    mockAct[JKBSBX_F_PUSH] = 0;
    mockAvail[SITHBIN_F_SPEED] = 1;  mockInv[SITHBIN_F_SPEED] = 4.0f;  mockAct[SITHBIN_F_SPEED] = 0;
    mockAvail[SITHBIN_F_SEEING] = 1; mockInv[SITHBIN_F_SEEING] = 4.0f; mockAct[SITHBIN_F_SEEING] = 0;

    /* Bug 1 regression: Light Jedi SBX Push MUST succeed at 60 mana (NOT blocked by +110 Absorb reserve!) */
    mockSbxActive = 1;
    mockInv[SITHBIN_FORCEMANA] = 60.0f;
    assert(Bot_ForceReady(&self, JKBSBX_F_PUSH, Bot_ForceCost(&self, JKBSBX_F_PUSH)) == 1);
    mockInv[SITHBIN_FORCEMANA] = 59.0f;
    assert(Bot_ForceReady(&self, JKBSBX_F_PUSH, Bot_ForceCost(&self, JKBSBX_F_PUSH)) == 0);
    /* v166: SBX Force Speed activates at >=60 mana out of combat and >=45 mana in chase despite Absorb down! */
    bot.targetSlot = -1;
    mockInv[SITHBIN_FORCEMANA] = 60.0f;
    assert(Bot_ForceReady(&self, SITHBIN_F_SPEED, Bot_ForceCost(&self, SITHBIN_F_SPEED)) == 1);
    mockInv[SITHBIN_FORCEMANA] = 59.0f;
    assert(Bot_ForceReady(&self, SITHBIN_F_SPEED, Bot_ForceCost(&self, SITHBIN_F_SPEED)) == 0);
    bot.targetSlot = 1;
    mockInv[SITHBIN_FORCEMANA] = 45.0f;
    assert(Bot_ForceReady(&self, SITHBIN_F_SPEED, Bot_ForceCost(&self, SITHBIN_F_SPEED)) == 1);
    bot.targetSlot = -1;
    /* v168: SBX Force Destruction (Bin 33, cost 250) is allowed by Bot_ForceReady at >=250 mana for Dark Jedi! */
    mockAvail[SITHBIN_F_ABSORB] = 0; mockInv[SITHBIN_F_ABSORB] = 0.0f;
    mockAvail[SITHBIN_F_DESTRUCTION] = 1; mockInv[SITHBIN_F_DESTRUCTION] = 4.0f; mockAct[SITHBIN_F_DESTRUCTION] = 0;
    mockInv[SITHBIN_FORCEMANA] = 250.0f;
    assert(Bot_ForceReady(&self, SITHBIN_F_DESTRUCTION, Bot_ForceCost(&self, SITHBIN_F_DESTRUCTION)) == 1);
    mockInv[SITHBIN_FORCEMANA] = 249.0f;
    assert(Bot_ForceReady(&self, SITHBIN_F_DESTRUCTION, Bot_ForceCost(&self, SITHBIN_F_DESTRUCTION)) == 0);
    mockAvail[SITHBIN_F_ABSORB] = 1; mockInv[SITHBIN_F_ABSORB] = 4.0f;
    /* Optional SBX Seeing STILL keeps +110 Absorb reserve (100 + 110 = 210)! */
    mockInv[SITHBIN_FORCEMANA] = 150.0f;
    assert(Bot_ForceReady(&self, SITHBIN_F_SEEING, Bot_ForceCost(&self, SITHBIN_F_SEEING)) == 0);
    mockInv[SITHBIN_FORCEMANA] = 210.0f;
    assert(Bot_ForceReady(&self, SITHBIN_F_SEEING, Bot_ForceCost(&self, SITHBIN_F_SEEING)) == 1);
    /* Non-SBX stock JK1 STILL enforces +200 Absorb reserve on Speed when SPEED_UPKEEP==0! */
    mockSbxActive = 0;
    mockInv[SITHBIN_FORCEMANA] = 105.0f;
    assert(Bot_ForceReady(&self, SITHBIN_F_SPEED, Bot_ForceCost(&self, SITHBIN_F_SPEED)) == 0);
    mockInv[SITHBIN_FORCEMANA] = 220.0f;
    assert(Bot_ForceReady(&self, SITHBIN_F_SPEED, Bot_ForceCost(&self, SITHBIN_F_SPEED)) == 1);
    printf("PASS [3/3] Compiled jkBotForce.inc Bot_ForceReady SBX Light-Jedi Push(60)/Speed(105/65) Absorb-reserve exemption\n");
    return 0;
}
"""


def build_force_ready_test(src_root: Path) -> str:
    txt = (src_root / "src/AI/jkBotForce.inc").read_text()
    c_start = txt.index("static flex_t Bot_ForceCost(")
    c_end = txt.index("/* Read local inventory COG target")
    r_start = txt.index("static int Bot_ForceReady(")
    r_end = txt.index("static int Bot_HostileForce(int bin)\n")
    sliced = txt[c_start:c_end] + "\n" + txt[r_start:r_end]
    return FORCE_READY_TEST_TEMPLATE.replace("/* SLICED_FORCE_COST_AND_READY */", sliced)


def run_suite(src_root: Path) -> None:
    check_source_invariants(src_root)
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", f"-I{src_root / 'src'}"]
    with tempfile.TemporaryDirectory(prefix="sbx-unit-") as tmp:
        t = Path(tmp)
        tests = (
            ("test_sbx_pure.c", PURE_TEST_C),
            ("test_sbx_runtime.c", RUNTIME_HARNESS_TEMPLATE),
            ("test_sbx_force_ready.c", build_force_ready_test(src_root)),
        )
        for name, code in tests:
            c_file = t / name
            bin_file = t / name.replace(".c", "")
            c_file.write_text(code)
            subprocess.run(["cc", *flags, str(c_file), "-o", str(bin_file), "-lm"], check=True)
            subprocess.run([str(bin_file)], check=True)
    print(f"ALL SBX UNIT TESTS PASSED for {src_root}!", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    args = ap.parse_args()
    run_suite(args.source)


if __name__ == "__main__":
    main()
