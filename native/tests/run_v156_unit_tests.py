#!/usr/bin/env python3
"""Standalone C unit test suite for Candidate v156 (Mysteries of the Sith Bot Support)
compiled with -std=c11 -O2 -Wall -Wextra -Werror.

Includes the real src/AI/{jkBotMots.h, jkBotMots.inc} and extracts the real
functions from src/AI/{jkBotForce.inc, jkBotNavigation.inc, jkBot.c} on either
v156-src (native) or jkweb-v156-src (WASM), plus verifies source invariants in
Main/Main.c, AI/jkBotPersona.c, and Gui/jkGUIMultiplayer.c:
  1. MotS 121..140 dual-slot Bot_RequestWeaponSelect, 0.30s sibling re-tap,
     Bot_CanonicalWeaponSlot (121..140 -> 1..10), OOB safety, & retail pickup/model tables.
  2. MotS weapon mechanics: Carbonite (140) freeze spray, SuperShield/E-Web immunity,
     instant mode-1 butt-shatter & ranged weapon swap on frozen targets; Scope (133)
     Scout 200-dmg priority & strictly FIRE2==0; Concussion (129) mode-1 hitscan
     +concblast2 inside 1.15 JKU; BlasTech (132) FIRE2 hold-charge; Crossbow (135)
     0.65s FIRE1 charge; Seeker Rail (137, ammo 91); E-Web (130); Flash Bomb (134)
     & incoming +flashbomb2 defense; Manual Sequencer (138) remote plant & detonate.
  3. MotS neutral Force loadouts (Ranked Jedi 0..8 + Personalities maxRank=7),
     0.38s..0.44s hold-to-target -> release state machine (38 Push, 24 Pull, 31 Grip,
     27 Blinding, 39 Chain Lightning), <=1.02 JKU Ysalamiri/Force bubble suppression,
     neutral Force Surge (64), Saber Throw (37), and Far Sight (35) hard block/cancel.
  4. All 4 Personality classes (Jedi, Bounty Hunter, Scout, Soldier), mode/MultiModeFlags
     matrix (0x1000/0x2000), and models.dat skin/sound validation & substitution.
  5. KTFY (JKM_KFY.GOO, ys.3do) 30.0s startup lockout (<27.5s farm, 27.5..30.0s converge,
     >=30.0s capture), redundant Fool carrier detection, Fool dry/elevated survival
     circuit, and Friendly (0x1) vs Unfriendly hunter rules.
  6. 100% JK1 (Main_bMotsCompat == 0) non-regression parity with v155.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import tempfile


def _parse_src() -> Path:
    default_src = Path("/root/adjoin-mega-runs/v164-src")
    if not default_src.exists():
        default_src = Path("/root/adjoin-mega-runs/v163-src")
    if not default_src.exists():
        default_src = Path("/root/adjoin-mega-runs/v162-src")
    if not default_src.exists():
        default_src = Path("/root/adjoin-mega-runs/v161-src")
    if not default_src.exists():
        default_src = Path("/root/adjoin-mega-runs/v160-src")
    if not default_src.exists():
        default_src = Path("/root/adjoin-mega-runs/v158-src")
    if not default_src.exists():
        default_src = Path("/root/adjoin-mega-runs/v157-src")
    if not default_src.exists():
        default_src = Path("/root/adjoin-mega-runs/v156-src")
    p = argparse.ArgumentParser(description="Standalone C unit tests for Candidate v156..v161 MotS & JK1 support")
    p.add_argument("--source", type=Path, default=default_src,
                   help="Path to OpenJKDF2 source tree (native v161-src or WASM jkweb-v161-src)")
    return p.parse_args().source.resolve()


def extract_fn(text: str, signature_prefix: str) -> str:
    idx = text.find(signature_prefix)
    assert idx >= 0, f"Could not find {signature_prefix!r}"
    brace = text.find("{", idx)
    assert brace >= 0
    depth = 0
    i = brace
    in_str = in_chr = in_line = in_blk = False
    while i < len(text):
        c = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if in_line:
            if c == "\n":
                in_line = False
        elif in_blk:
            if c == "*" and nxt == "/":
                in_blk = False
                i += 1
        elif in_str:
            if c == "\\":
                i += 1
            elif c == '"':
                in_str = False
        elif in_chr:
            if c == "\\":
                i += 1
            elif c == "'":
                in_chr = False
        else:
            if c == "/" and nxt == "/":
                in_line = True
                i += 1
            elif c == "/" and nxt == "*":
                in_blk = True
                i += 1
            elif c == '"':
                in_str = True
            elif c == "'":
                in_chr = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return text[idx:i + 1]
        i += 1
    raise ValueError(f"Unclosed brace for {signature_prefix!r}")


def check_source_invariants(src_root: Path) -> None:
    ai_dir = src_root / "src/AI"
    assert (ai_dir / "jkBotMots.h").is_file(), "Missing src/AI/jkBotMots.h"
    assert (ai_dir / "jkBotMots.inc").is_file(), "Missing src/AI/jkBotMots.inc"

    nav_txt = (ai_dir / "jkBotNavigation.inc").read_text()
    assert "flex_t stock[SITHBIN_NUMBINS]" in nav_txt, "stock[] in jkBotNavigation.inc must be widened to SITHBIN_NUMBINS"
    assert "flex_t stock[SITHBIN_RAILCHARGES+1]" not in nav_txt, "Stale narrow stock[SITHBIN_RAILCHARGES+1] remains"

    persona_txt = (ai_dir / "jkBotPersona.c").read_text()
    assert '"/mots/bot-persona.tsv"' in persona_txt and '"/jk1/bot-persona.tsv"' in persona_txt, (
        "jkBotPersona.c must switch /mots/bot-persona.tsv vs /jk1/bot-persona.tsv on Main_bMotsCompat"
    )

    gui_path = src_root / "src/Gui/jkGUIMultiplayer.c"
    assert gui_path.is_file(), "Missing src/Gui/jkGUIMultiplayer.c"
    gui_txt = gui_path.read_text()
    assert "jkBotMots_ApplySkin" in gui_txt and "jkBotMots_PlanLoadout" in gui_txt, (
        "Gui/jkGUIMultiplayer.c must validate skins and plan loadouts via jkBotMots_*"
    )
    mots_h_txt = (ai_dir / "jkBotMots.h").read_text()
    assert "jkBotMots_CustomModSkinExists" in mots_h_txt and "jkRes_FileOpen" in mots_h_txt, (
        "jkBotMots.h must check custom mod .3do/.snd via jkRes_FileOpen -> jkRes_FileClose"
    )
    if "jkGuiMultiplayer_WebBotStartup" in gui_txt:
        assert '"/mots/bot-behavior.cfg"' in gui_txt, "WebBotStartup must use /mots/bot-behavior.cfg in MotS"
        assert "Video_dword_5528A0" in gui_txt, (
            "WebBotBeforeControls no-render path must advance Video_dword_5528A0 so MotS kyle_m.cog clears spawn invulnerability (0x8)"
        )
        assert "Main_bMotsCompat || stdComm_WSRelay_bViewer" not in gui_txt, (
            "WebBotStartup still rejects Main_bMotsCompat"
        )
        assert "cycleJoin" in gui_txt and '"JK_BOT_WEB_MOD"' in gui_txt, (
            "WebBotStartup must support JK_BOT_WEB_MOD and JK_BOT_WEB_CYCLE_MAPS joiner map-cycle safety"
        )

    main_path = src_root / "src/Main/Main.c"
    if main_path.is_file():
        main_txt = main_path.read_text()
        if "Main_StartupBot(" in main_txt:
            assert "Main_bMotsCompat || Main_bDwCompat" not in main_txt, (
                "Main.c -botConnect guard still blocks Main_bMotsCompat"
            )
            assert "jkBotMots_ApplySkin" in main_txt, "Main_StartupBot must validate MotS skin/sound"
            assert "bootModel" in main_txt and "jkBotMots_ApplySkin(Main_botModel" not in main_txt, (
                "Main_StartupBot must preserve Main_botModel/Main_botSound untouched across pre-discovery boot"
            )
    if "jkGuiMultiplayer_BotCharacter" in gui_txt:
        assert "Main_GetBotModel(" in gui_txt and "stdString_SafeStrCopy(jkPlayer_model, origModel" in gui_txt, (
            "jkGuiMultiplayer_BotCharacter must restore Main_GetBotModel() before jkBotMots_ApplySkin"
        )

    bot_core_txt = (ai_dir / "jkBot.c").read_text()
    assert "Bot_InUpwardThrustColumn" in bot_core_txt and "Bot_DoorPocketBridge" in bot_core_txt, (
        "jkBot.c must define Bot_InUpwardThrustColumn and declare Bot_DoorPocketBridge"
    )
    assert "melee && weapon==SITHBIN_LIGHTSABER" not in bot_core_txt and "if (weapon==SITHBIN_LIGHTSABER && bot.saberWantThrust" not in bot_core_txt, (
        "jkBot.c Bot_Combat must use Bot_IsSaberWeapon(weapon) instead of weapon==SITHBIN_LIGHTSABER"
    )
    beh_src_txt = (ai_dir / "jkBotBehavior.inc").read_text()
    assert "(sithNet_MultiModeFlags&0x2)!=0" in beh_src_txt, (
        "jkBotBehavior.inc must detect Friendly vs Unfriendly KTFY via 0x2 (NO_FF), not 0x1"
    )
    assert "Bot_InjectThrustEdges" in nav_txt and '"mdm02switch0"' in nav_txt and "branchRadii" in nav_txt, (
        "jkBotNavigation.inc must inject upward USETHRUST edges, skip mdm02switch0, and anchor elevated KTFY branch"
    )
    assert '"br_ctf_main.cog"' in nav_txt and '"br_ctf_challenge.jkl"' in nav_txt and "eceaa0605dc86c83ec7b22821da27cab71e4afc76cde56dc2d6869879f55f881" in nav_txt, (
        "jkBotNavigation.inc must bind WBW br_ctf_main.cog and type=ghost-fixed br_ctf_challenge.jkl colored key doors"
    )
    assert "needGunRoute" in bot_core_txt and "shortDepths" in bot_core_txt, (
        "jkBot.c must keep ff-guns weapon route across vertical gaps and unpinch narrow rib pockets"
    )
    assert "Bot_AddNode(p,sector,-1,8.0f)" in nav_txt, (
        "jkBotNavigation.inc v7 fallback must use Bot_AddNode on dry MotS sectors"
    )
    move_txt = (ai_dir / "jkBotNavigate.inc").read_text()
    assert "Bot_ThrustColumnMove" in move_txt and "Bot_IsSaberWeapon(curWep)" in move_txt and "Bot_IsConcussionWeapon(curWep)" in move_txt, (
        "jkBotNavigate.inc must define Bot_ThrustColumnMove and use Bot_IsSaberWeapon/Bot_IsConcussionWeapon"
    )
    assert "!autoCycleLift" in move_txt and "velLethal" in move_txt, (
        "jkBotNavigate.inc must exempt autoCycle lifts from step-off/uncallable and brake lethal corner coasting"
    )
    traps_txt = (ai_dir / "jkBotTraps.inc").read_text()
    assert "Bot_RegisterFieldPairEx" in traps_txt and '"callbutton"' in traps_txt and '"callswitch0"' in traps_txt and "lift->autoCycle" in traps_txt, (
        "jkBotTraps.inc must bind MotS switch-doors, lift button aliases, and auto-cycling lifts"
    )
    red_tr_path = ai_dir / "red_transfer.inc"
    if red_tr_path.is_file():
        red_tr_txt = red_tr_path.read_text()
        assert '"ktfy"' in red_tr_txt and '"-p%d"' in red_tr_txt, (
            "red_transfer.inc must support ktfy mode and per-personality MotS .nav suffix"
        )
    # v158 invariants across MotS AI & movement files
    for sym in (
        "jkBotMots_IsSealedCapAboveThrust",
        "jkBotMots_ThrustExitDecision",
        "jkBotMots_RibPocketClassify",
        "jkBotMots_DestructionAllowed",
        "jkBotMots_PushCooldownOk",
        "jkBotMots_PullAllowed",
        "jkBotMots_SaberGuardAllowed",
        "JKBM_ABYSS_RUNJUMP_MARGIN",
    ):
        assert sym in mots_h_txt, f"jkBotMots.h missing v158 symbol {sym}"
    bot_c_txt = (ai_dir / "jkBot.c").read_text()
    assert "Video_dword_5528A0" in bot_c_txt, (
        "jkBot_Tick must advance Video_dword_5528A0 in Main_bMotsCompat so headless/no-render bots clear kyle_m.cog spawn invulnerability"
    )
    assert "if (Main_bMotsCompat && functionId==INPUT_FUNC_SLIDE) return -value;" in bot_c_txt, (
        "jkBot_GetAxis must invert INPUT_FUNC_SLIDE in Main_bMotsCompat"
    )
    assert "Bot_RibPocketEscapeMove" in move_txt and "Bot_RibPocketEscapeMove" in bot_c_txt, (
        "Bot_RibPocketEscapeMove must be declared/called in jkBot.c and defined in jkBotNavigate.inc"
    )
    rj_txt = (ai_dir / "jkBotRunJump.inc").read_text()
    assert "JKBM_ABYSS_RUNJUMP_MARGIN" in rj_txt, "jkBotRunJump.inc must enforce JKBM_ABYSS_RUNJUMP_MARGIN"

    # v159 custom/stock CTF, tower slide-chute, lift-anchor, and JKWeb CTF invariants
    for sym in ("JKBM_MODE_CTF", "JKBM_MODE_NF_CTF", "jkBotMots_IsFloorChuteCeiling", "jkBotMots_ChuteDropPoint"):
        assert sym in mots_h_txt, f"jkBotMots.h missing v159 symbol {sym}"
    for sym in ("Bot_InjectSlideChuteEdges", "Bot_ReadCustomCtfDoors", "Bot_CustomCtfDoorEdgeDenied", "Bot_CustomCtfDoorLockedThing"):
        assert sym in nav_txt, f"jkBotNavigation.inc missing v159 symbol {sym}"
    for sym in ("Bot_CtfSwitchSurface", "Bot_CameraConsoleThing"):
        assert sym in traps_txt, f"jkBotTraps.inc missing v159 symbol {sym}"
    assert "inSlideChute" in move_txt and "nextIsDrop" in move_txt, (
        "jkBotNavigate.inc must handle switchback slide-chute drops and narrow-rim safe drop lookahead"
    )
    assert "Bot_IsLiftThing(self->attachedThing)" in bot_c_txt and "2.15f" in bot_c_txt, (
        "jkBot.c must guard Bot_DeadEnd while attached to a lift and treat >2.15u dry void drops as lethal"
    )
    if "jkGuiMultiplayer_WebBotStartup" in gui_txt:
        assert '"JK_BOT_TEAM"' in gui_txt and "JKBM_MODE_CTF" in gui_txt and "JKBM_MODE_NF_CTF" in gui_txt, (
            "WASM jkGUIMultiplayer.c must honor JK_BOT_TEAM and JKBM_MODE_CTF / JKBM_MODE_NF_CTF"
        )
    jkmain_path = src_root / "src/Main/jkMain.c"
    if jkmain_path.is_file():
        jkmain_txt = jkmain_path.read_text()
        assert "JK_EPISODE_SINGLEPLAYER" in jkmain_txt and "jkSmack_gameMode == 2" in jkmain_txt, (
            "Main/jkMain.c must skip singleplayer tally screen in MotS multiplayer"
        )

    # v160 narrow-portal centerline anchoring, S-bend chicane / floor-hatch / arched-tunnel
    # RibPocket exclusion, L-corner start preservation, & portal confinement-tabu protection
    assert "jkBotMots_RibChannelCollinear" in mots_h_txt, (
        "jkBotMots.h must define jkBotMots_RibChannelCollinear"
    )
    for sym in ("Bot_AddRawNodeEx", "nearRad", "clearOffsets"):
        assert sym in nav_txt, f"jkBotNavigation.inc missing v160 symbol {sym}"
    for sym in ("isPortalExit", "secMaxPerp", "touchedIdx"):
        assert sym in bot_c_txt, f"jkBot.c missing v160 symbol {sym}"

    # v161 gun-vs-gun Force-Jump 180 explosive splash kiting, splashHopUntil wiring,
    # apex Bot_AirRecoilSafe (2.65u), Force-Speed ramp continuity & Dark Side mana budget,
    # and no-route underwater / cliff-clamp stall recovery
    cbt_txt = (ai_dir / "jkBotCombat.inc").read_text()
    assert "splashHopUntil" in bot_c_txt and "kiteCharging" in bot_c_txt and "0.85f" in bot_c_txt, (
        "jkBot.c missing v161 splashHopUntil / gun-vs-gun kite / Force-Speed ramp skim invariants"
    )
    assert "maxSafeDrop=activeTrick ? 2.65f : 1.75f" in cbt_txt and ("0.22f,0,0.38f" in cbt_txt or "0.22f,0,maxDrop" in cbt_txt), (
        "jkBotCombat.inc missing v161 apex Bot_AirRecoilSafe (2.65u) or 0.22u cliff-clamp fallback"
    )
    assert "if (!onSurf) bot.keys[INPUT_FUNC_JUMP]=1;" in move_txt and "haveSwim" in move_txt, (
        "jkBotNavigate.inc missing v161 active no-route underwater swim recovery"
    )

    # v164 Grip restoration, Saber alt-fire (FIRE2), and Super Shield / Full Shield priority invariants
    force_txt_inv = (ai_dir / "jkBotForce.inc").read_text()
    hear_txt_inv = (ai_dir / "jkBotHearing.inc").read_text()
    assert "aimError>22.0f" in force_txt_inv and "gripWindowNow" in force_txt_inv and "darkGripNow" in force_txt_inv, (
        "jkBotForce.inc missing v164 wide-cone Grip aim gate, gripWindowNow, or darkGripNow guard"
    )
    assert "if (bin==SITHBIN_F_LIGHTNING &&" in force_txt_inv and "bot.pullCheckAt=bot.now+0.80f;" in force_txt_inv and "bot.now>=bot.forceStart+0.10f" in force_txt_inv, (
        "jkBotForce.inc missing v164 Destruction false-Absorb removal, 0.80s pullCheckAt, or Pull stale-victim guard"
    )
    assert "knownDark" in bot_c_txt and "knownDark" in hear_txt_inv, (
        "jkBot.c / jkBotHearing.inc missing v164 knownDark tracking"
    )
    assert "sepRate>0.35f" in cbt_txt and "waitRem>0.08f" in cbt_txt, (
        "jkBotCombat.inc missing v164 radial-separation Bot_SaberHeavy or fireWait guard"
    )
    assert "if (!hasSuper) value=24.0f;" in nav_txt and "Bot_NearbySuperShield" in bot_c_txt, (
        "jkBotNavigation.inc / jkBot.c missing v164 Super Shield 24.0 priority or Bot_NearbySuperShield"
    )

    # v170 Always-Run locomotion, inert USETHRUST, floor-door drop, bridge wall & reactor hold invariants
    assert "Bot_SectorHasActiveThrust" in bot_c_txt and "Bot_SectorNonDryGround" in bot_c_txt, (
        "jkBot.c missing v170 Bot_SectorHasActiveThrust / Bot_SectorNonDryGround helpers"
    )
    assert "Bot_WallBetween" in bot_c_txt and "fullFallback" in bot_c_txt, (
        "jkBot.c missing v170 Bot_WallBetween bridge-wall guard or fullFallback Always-Run retention"
    )
    assert "mergeAhead" in move_txt and "safeJump" in move_txt and "shoulderLethal" in move_txt and "maxStepClimb=0.34f" in move_txt, (
        "jkBotNavigate.inc missing v170 leg_axis merge, safeJump, one-sided shoulderLethal, or 0.34u step-up climb assist"
    )
    assert "if (ok && *isDrop && Bot_OnFloorDoor(a->pos,a->sector)) return 0;" in nav_txt and "0.0f : 0.35f" in nav_txt, (
        "jkBotNavigation.inc must reject phantom BOT_ROUTE_DROP edges through closed floor doors and allow 2.05u non-MotS drop arcs"
    )
    assert "Bot_ReactorTrapLive" in traps_txt and "Bot_Clear(self,self->sector,self->position,t->stand.pos,0.02f,1)" in traps_txt, (
        "jkBotTraps.inc must expire stale joiner reactor cel==1 and guard Bot_ReactorHoldSafe with wall LOS"
    )


def build_and_run(src_root: Path) -> None:
    check_source_invariants(src_root)
    ai_dir = src_root / "src/AI"
    bot_txt = (ai_dir / "jkBot.c").read_text()
    beh_txt = (ai_dir / "jkBotBehavior.inc").read_text()
    cbt_txt = (ai_dir / "jkBotCombat.inc").read_text()
    force_txt = (ai_dir / "jkBotForce.inc").read_text()
    nav_txt = (ai_dir / "jkBotNavigation.inc").read_text()
    rj_txt = (ai_dir / "jkBotRunJump.inc").read_text()
    mots_h_txt = (ai_dir / "jkBotMots.h").read_text()

    mots_skin_fns = "\n\n".join([
        extract_fn(mots_h_txt, "static inline int jkBotMots_ResFileExists("),
        extract_fn(mots_h_txt, "static inline int jkBotMots_CustomModSkinExists("),
        extract_fn(mots_h_txt, "static inline void jkBotMots_ApplySkin("),
    ])

    force_ctrl_fns = []
    if "static void Bot_ForceControl(" in force_txt:
        force_ctrl_fns.append(extract_fn(force_txt, "static void Bot_ForceControl("))
    force_ctrl_fns.append(extract_fn(force_txt, "static void Bot_ForceTick("))

    extracted = "\n\n".join([
        extract_fn(beh_txt, "static int Bot_EnemyBase("),
        extract_fn(cbt_txt, "static int Bot_ProtectedPlayer("),
        extract_fn(bot_txt, "static int Bot_SectorHasActiveThrust("),
        extract_fn(bot_txt, "static int Bot_SectorUnstable("),
        extract_fn(bot_txt, "static int Bot_SectorNonDryGround("),
        extract_fn(bot_txt, "static int Bot_SectorIsSealedThrustCap("),
        extract_fn(bot_txt, "static int Bot_InRecessedRibPocket("),
        extract_fn(bot_txt, "static int Bot_InUpwardThrustColumn("),
        extract_fn(bot_txt, "static int Bot_EnemyAllowed("),
        extract_fn(nav_txt, "static BotPickupKind Bot_ClassifyPickup("),
        extract_fn(nav_txt, "static BotPickupKind Bot_PickupType("),
        extract_fn(force_txt, "static int Bot_PowerKey("),
        extract_fn(force_txt, "static flex_t Bot_ForceCost("),
        extract_fn(force_txt, "static flex_t Bot_ForceRange("),
        extract_fn(force_txt, "static int Bot_ForceVictim("),
        extract_fn(force_txt, "static void Bot_ForceLookAway("),
        extract_fn(force_txt, "static int Bot_AbsorbDown("),
        extract_fn(force_txt, "static int Bot_ForceReady("),
        extract_fn(force_txt, "static int Bot_RequestForce("),
        *force_ctrl_fns,
    ])

    real_item_value_fn = extract_fn(nav_txt, "static flex_t Bot_ItemValue(").replace(
        "static flex_t Bot_ItemValue(", "static flex_t Bot_RealItemValue(", 1
    )
    extracted_v161 = "\n\n".join([
        extract_fn(bot_txt, "static int Bot_ShouldSaberKite("),
        extract_fn(cbt_txt, "static int Bot_AirRecoilSafe("),
        extract_fn(cbt_txt, "static int Bot_ClampCombatMoveAgainstCliff("),
        extract_fn(cbt_txt, "static int Bot_EnemySaberGuarding("),
        extract_fn(cbt_txt, "static int Bot_SaberHeavy("),
        extract_fn(nav_txt, "static int Bot_OptionalSupply("),
        extract_fn(rj_txt, "static int Bot_RunJumpRank("),
        extract_fn(rj_txt, "static BotRunJump *Bot_RunJumpPlan("),
        extract_fn(rj_txt, "static int Bot_RunJumpUsable("),
        real_item_value_fn,
    ])

    # Added in v179. Older sources read the raw value everywhere.
    has_peer_health = "static flex_t Bot_PeerHealth(" in beh_txt
    peer_health_fn = extract_fn(beh_txt, "static flex_t Bot_PeerHealth(") if has_peer_health else (
        "static flex_t Bot_PeerHealth(const SithThing *t) { return t->actorParams.health; }")

    harness = f"""
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <ctype.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef float flex_t;
typedef struct rdVector3 {{ flex_t x, y, z; }} rdVector3;
typedef struct rdMatrix34 {{ rdVector3 rvec, lvec, uvec, scale; }} rdMatrix34;
typedef struct rdModel3 {{ char filename[64]; }} rdModel3;
typedef struct rdThing {{ int type; rdModel3 *model3; }} rdThing;

enum {{
    INPUT_FUNC_FORWARD=0, INPUT_FUNC_TURN=1, INPUT_FUNC_SLIDE=2, INPUT_FUNC_PITCH=3,
    INPUT_FUNC_JUMP=4, INPUT_FUNC_DUCK=5, INPUT_FUNC_FIRE1=6, INPUT_FUNC_FIRE2=7,
    INPUT_FUNC_ACTIVATE=8, INPUT_FUNC_USESKILL=9, INPUT_FUNC_NEXTSKILL=10,
    INPUT_FUNC_SELECT1=13, INPUT_FUNC_SELECT2=14, INPUT_FUNC_SELECT3=15,
    INPUT_FUNC_SELECT4=16, INPUT_FUNC_SELECT5=17, INPUT_FUNC_SELECT6=18,
    INPUT_FUNC_SELECT7=19, INPUT_FUNC_SELECT8=20, INPUT_FUNC_SELECT9=21,
    INPUT_FUNC_SELECT0=22, INPUT_FUNC_ACTIVATE0=23, INPUT_FUNC_MAX=64
}};

enum {{
    SITHBIN_NONE=0, SITHBIN_FISTS=1, SITHBIN_BRYAR_PISTOL=2, SITHBIN_BRYARPISTOL=2,
    SITHBIN_STORMTROOPER_RIFLE=3, SITHBIN_THERMAL_DETONATOR=4, SITHBIN_TUSKEN_PROD=5,
    SITHBIN_REPEATER=6, SITHBIN_RAIL_DETONATOR=7, SITHBIN_SEQUENCER_CHARGE=8,
    SITHBIN_CONCUSSION_RIFLE=9, SITHBIN_LIGHTSABER=10, SITHBIN_ENERGY=11,
    SITHBIN_POWER=12, SITHBIN_BATTERY=13, SITHBIN_FORCEMANA=14, SITHBIN_RAILCHARGES=15,
    SITHBIN_NEW_STARS=16, SITHBIN_SPEND_STARS=17, SITHBIN_DEFENSE=19, SITHBIN_F_RANK=20,
    SITHBIN_F_JUMP=21, SITHBIN_F_SPEED=22, SITHBIN_F_SEEING=23, SITHBIN_F_PULL=24,
    SITHBIN_F_HEALING=25, SITHBIN_F_PERSUASION=26, SITHBIN_F_BLINDING=27,
    SITHBIN_F_ABSORB=28, SITHBIN_F_PROTECTION=29, SITHBIN_F_THROW=30,
    SITHBIN_F_GRIP=31, SITHBIN_F_LIGHTNING=32, SITHBIN_F_DESTRUCTION=33,
    SITHBIN_F_DEADLYSIGHT=34, SITHBIN_F_FARSIGHT=35, SITHBIN_F_PROJECT=36,
    SITHBIN_F_SABERTHROW=37, SITHBIN_F_PUSH=38, SITHBIN_F_CHAINLIGHT=39,
    SITHBIN_BACTATANK=40, SITHBIN_IRGOGGLES=41, SITHBIN_REDKEY=43, SITHBIN_GOLDKEY=44,
    SITHBIN_SHIELDS=60, SITHBIN_SUPERSHIELDS=62, SITHBIN_POWERBOOST=63,
    SITHBIN_S_DARK=64, SITHBIN_S_LIGHT=65, SITHBIN_REVIVE=66,
    SITHBIN_STAT_YSALIMARI=68, SITHBIN_YSALIMARI=81, SITHBIN_NUMBINS=200
}};

#define SITHINVENTORY_NUM_POWERKEYBINDS 21
#define SITHINVENTORY_POWERKEYBIND_COUNT_JK 16
#define SITHINVENTORY_ITEM_AVAILABLE 4
#define SITHINVENTORY_ITEM_ACTIVATED 1
#define JKPLAYER_NUM_INFOS 32
#define MULTIMODEFLAG_TEAMS 0x1
#define MULTIMODEFLAG_100 0x100
#define MULTIMODEFLAG_1000 0x1000
#define MULTIMODEFLAG_2000 0x2000

#define SITH_THING_FREE 0
#define SITH_THING_ACTOR 2
#define SITH_THING_WEAPON 3
#define SITH_THING_ITEM 5
#define SITH_THING_EXPLOSION 7
#define SITH_THING_PLAYER 10
#define SITH_TF_DEAD 0x2
#define SITH_TF_DISABLED 0x100
#define SITH_TF_DESTROYED 0x200
#define SITH_AF_BLIND 0x800
#define SITH_AF_IMMOBILE 0x40000
#define SITH_AF_CONTROLSDISABLED 0x200000
#define SITH_PF_CROUCHING 0x2000
#define SITH_SECTOR_UNDERWATER 0x2
#define SITH_SECTOR_USETHRUST 0x4
#define SITH_SECTOR_NOGRAVITY 0x8
#define SITH_SECTOR_FALLDEATH 0x4000
#define SITHSURF_ADJOIN_ALLOW_MOVEMENT 0x2
#define SITHSURF_ADJOIN_ALLOW_AI_ONLY 0x8
#define SITH_SURFACE_HAS_COLLISION 0x4
#define SITH_ATTACH_SURFACE 0x1
#define SITH_ATTACH_THING 0x2
#define SITH_ATTACH_THINGFACE 0x4
#define SITH_ATTACH_NOMOVE 0x8
#define SITH_WF_INSTANT_IMPACT 0x20
#define JKFLAG_PERSUASION 0x20
#define JKFLAG_100 0x100
#define BOT_FOOT_HEIGHT 0.09f
#define BOT_DEG 57.2957795f

enum {{ COG_TYPE_INT=3, SITHCOG_VALUE_FLOAT=6 }};
typedef struct SithCogSymbol {{
    const char *pName;
    struct {{ int type; int32_t data[1]; flex_t dataAsFloat[1]; }} val;
}} SithCogSymbol;
typedef struct SithCogSymbolTable {{
    SithCogSymbol *aSymbols;
    uint32_t numUsedSymbols, tableSize;
}} SithCogSymbolTable;
typedef struct sithCog {{ SithCogSymbolTable *pSymbolTable; }} sithCog;
typedef struct SithInventoryType {{ int flags; sithCog *cog; }} SithInventoryType;
typedef struct SithItemState {{ flex_t amount, binWait; int state; }} SithItemState;

struct SithThing;
struct SithSector;
typedef struct rdFace {{ uint32_t numVertices; int *vertexPosIdx; rdVector3 normal; }} rdFace;
typedef struct SithSurfaceAdjoin {{ uint32_t flags; struct SithSector *sector; struct SithSurfaceAdjoin *next; }} SithSurfaceAdjoin;
typedef struct SithSurface {{
    uint32_t flags;
    SithSurfaceAdjoin *pAdjoin;
    struct {{ rdFace face; }} surfaceInfo;
}} SithSurface;
typedef struct SithSector {{
    int flags;
    uint32_t id;
    rdVector3 center, thrust;
    uint32_t numSurfaces;
    SithSurface *surfaces;
}} SithSector;
#define BOT_UNIT_HAS_SUPERSHIELD_FIELD 1
typedef struct SithPlayerInfo {{
    uint32_t flags, playerNetId;
    int teamNum, personality, curWeaponID, curPower, numKills, numSuicides, bHasSuperShields;
    struct SithThing *pLocalPlayer;
    rdThing rd_thing;
    SithItemState aItems[SITHBIN_NUMBINS];
}} SithPlayer;

typedef struct SithPuppetStub {{ int majorMode; }} SithPuppetStub;
typedef struct SithThing {{
    int type;
    uint32_t idx, guid, signature, flags, jkFlags, attach_flags;
    rdVector3 position;
    rdMatrix34 orient;
    SithSector *sector;
    struct SithThing *attachedThing, *pParent, *pTemplate;
    rdThing renderData;
    SithPlayer *playerInfo;
    SithPuppetStub *puppet;
    flex_t moveSize, collideSize;
    char aName[32];
    struct {{ flex_t health, maxHealth, fov, extraSpeed; uint32_t flags; rdVector3 headPYR; SithPlayer *pPlayer; }} actorParams;
    struct {{ rdVector3 vel; uint32_t flags; }} physicsParams;
    struct {{ uint32_t flags; flex_t secRespawnInterval; }} itemParams;
    struct {{
        uint32_t flags;
        flex_t damage, range;
        struct SithThing *pExplosionTemplate, *fleshHitTemplate;
    }} weaponParams;
    struct {{ flex_t range; }} explosionParams;
}} SithThing;

typedef struct SithWorld {{
    SithThing *aThings;
    int numThings, numThingsLoaded, numSectors, numVertices;
    SithSector *aSectors;
    rdVector3 *aVertices;
    char map_jkl_fname[64];
}} SithWorld;

typedef struct jkBubbleInfo {{ SithThing *pThing; flex_t radiusSquared; }} jkBubbleInfo;

/* Engine globals & stubs required by jkBotMots.h Part 2 & jkBotMots.inc */
int32_t Main_bMotsCompat = 1;
int32_t jkPlayer_personality = 1;
int32_t sithNet_MultiModeFlags = 0;
uint32_t jkPlayer_maxPlayers = 4;
SithPlayer jkPlayer_playerInfos[JKPLAYER_NUM_INFOS];
SithThing *sithPlayer_g_pLocalPlayerThing = NULL;
SithPlayer *sithPlayer_g_pLocalPlayer = NULL;
flex_t sithTime_g_secGameTime = 0.0f;
jkBubbleInfo jkPlayer_aBubbleInfo[64];

static flex_t stubPlayerBins[SITHBIN_NUMBINS];
static int stubPlayerRank = 0, stubPlayerChoice = 0;
static void stdString_SafeStrCopy(char *dst, const char *src, size_t cap)
{{
    if (!dst || !cap) return;
    if (!src) {{ dst[0] = 0; return; }}
    size_t n = strlen(src);
    if (n >= cap) n = cap - 1;
    memcpy(dst, src, n);
    dst[n] = 0;
}}
static void sithPlayer_SetInvItemAmount(int bin, flex_t amt)
{{ if (bin >= 0 && bin < SITHBIN_NUMBINS) stubPlayerBins[bin] = amt; }}
static flex_t sithPlayer_GetInvItemAmount(int bin)
{{ return (bin >= 0 && bin < SITHBIN_NUMBINS) ? stubPlayerBins[bin] : 0.0f; }}
static void jkPlayer_SetRank(int r) {{ stubPlayerRank = r; }}
static void jkPlayer_SetChoice(int c) {{ stubPlayerChoice = c; }}
static int jkPlayer_SetAmmoMaximums(int cls) {{ return cls; }}
static void jkPlayer_InitForceBins(void) {{}}
static int jkPlayer_SyncForcePowers(int rank, int isMulti)
{{
    (void)isMulti;
    if (jkPlayer_personality != 1) return 0;
    /* Mirror real jkPlayer_SyncForcePowers category & budget validation */
    int def = (int)stubPlayerBins[19];
    static const int top[5] = {{3, 2, 1, 0, -1}};
    static const int cnt[9][4] = {{
        {{0,0,0,0}},{{2,0,0,0}},{{2,1,0,0}},{{3,1,0,0}},{{4,1,0,0}},
        {{4,2,1,0}},{{4,2,2,0}},{{4,2,2,1}},{{4,2,2,2}}
    }};
    int maxCat = (def >= 0 && def <= 4) ? top[def] : -1;
    int used[4] = {{0,0,0,0}};
    int refund = 0;
    for (int b = 21; b <= 39; b++) {{
        int v = (int)stubPlayerBins[b];
        if (!v) continue;
        int c = -1;
        if (b==21||b==36||b==23||b==22||b==38) c = 0;
        else if (b==24||b==37||b==31||b==35) c = 1;
        else if (b==26||b==25||b==27||b==39) c = 2;
        else if (b==28||b==33||b==34||b==29) c = 3;
        if (c < 0 || c > maxCat || used[c] >= cnt[rank][c]) {{
            refund += v;
            stubPlayerBins[b] = 0;
        }} else {{
            used[c]++;
        }}
    }}
    stubPlayerBins[SITHBIN_SPEND_STARS] += (flex_t)refund;
    return refund;
}}

/* Include Part 1 of the real jkBotMots.h, then bind Part 2 directly without heavy engine headers */
#define JKBOTMOTS_PURE 1
#include "jkBotMots.h"
#undef JKBOTMOTS_PURE

static inline int Bot_IsMots(void) {{ return Main_bMotsCompat != 0; }}
typedef intptr_t stdFile_t;
static char Main_path[128] = "";
static const char *stubVfsFiles[16];
static int stubNumVfsFiles = 0, stubResOpens = 0, stubResCloses = 0;
static stdFile_t jkRes_FileOpen(const char *fpath, const char *mode)
{{
    (void)mode;
    if (!fpath) return 0;
    for (int i = 0; i < stubNumVfsFiles; i++) {{
        if (stubVfsFiles[i] && jkBotMots_NameEq(fpath, stubVfsFiles[i])) {{
            stubResOpens++;
            return (stdFile_t)(i + 1);
        }}
    }}
    return 0;
}}
static int jkRes_FileClose(stdFile_t fd)
{{
    assert(fd > 0);
    stubResCloses++;
    return 0;
}}

{mots_skin_fns}
static inline int jkBotMots_PlanLoadout(int rank, int multiModeFlags, int requestedPersonality,
                                        int sabersOnly, uint32_t seed, jkBotMotsLoadout *out)
{{
    jkBotMotsLoadout plan;
    int rankedJedi=(multiModeFlags&JKBM_FLAG_RANKED_JEDI)!=0;
    int personality=jkBotMots_EffectivePersonality(multiModeFlags,requestedPersonality,seed);
    rank=jkBotMots_EffectiveRank(multiModeFlags,rank);
    if (!jkBotMots_PlanStars(personality,rank,sabersOnly || (multiModeFlags&JKBM_FLAG_SABERS),
                             seed>>2,rankedJedi,&plan) || !jkBotMots_LoadoutLegal(&plan)) return 0;
    jkPlayer_personality=personality;
    jkPlayer_SetAmmoMaximums(personality);
    for (int bin=JKBM_F_DEFENSE;bin<=JKBM_F_CHAINLIGHT;bin++)
        if (bin!=JKBM_F_RANK) sithPlayer_SetInvItemAmount(bin,(flex_t)plan.stars[bin]);
    jkPlayer_SetRank(rank);
    jkPlayer_SetChoice(0);
    sithPlayer_SetInvItemAmount(SITHBIN_NEW_STARS,0);
    sithPlayer_SetInvItemAmount(SITHBIN_SPEND_STARS,(flex_t)plan.unspent);
    int surplus=jkPlayer_SyncForcePowers(rank,1);
    assert(surplus == 0);
    jkPlayer_InitForceBins();
    for (int bin=JKBM_F_DEFENSE;bin<=JKBM_F_CHAINLIGHT;bin++)
        if (bin!=JKBM_F_RANK) plan.stars[bin]=(int)sithPlayer_GetInvItemAmount(bin);
    plan.unspent=(int)sithPlayer_GetInvItemAmount(SITHBIN_SPEND_STARS);
    if (out) *out=plan;
    return 1;
}}

/* SelectWeaponPrior exact engine behavior: supports BOTH 1-based (1..20 when none=120
   has ITEMINFO_WEAPON) and 0-based (0..19 when none lacks ITEMINFO_WEAPON)! */
static int stubZeroBasedPrior = 0;
static int sithInventory_SelectWeaponPrior(int bin)
{{
    int base = stubZeroBasedPrior ? 0 : 1;
    if (!Main_bMotsCompat) return (bin >= 1 && bin <= 10) ? (bin - 1 + base) : -1;
    return (bin >= 121 && bin <= 140) ? (bin - 121 + base) : -1;
}}

static SithInventoryType stubInvTypes[SITHBIN_NUMBINS];
static int stubPowerBinds[SITHINVENTORY_NUM_POWERKEYBINDS];
static int stubHasLOS = 1;
static int stubChokeSpot = 0;
static int stubLethalDrop = 0;

static SithInventoryType *sithInventory_GetType(int bin)
{{ return (bin >= 0 && bin < SITHBIN_NUMBINS) ? &stubInvTypes[bin] : NULL; }}
static int sithInventory_GetPowerKeybind(int i)
{{ return (i >= 0 && i < SITHINVENTORY_NUM_POWERKEYBINDS) ? stubPowerBinds[i] : -1; }}
static int sithInventory_IsInventoryAvailable(SithThing *t, int bin)
{{ return t && t->actorParams.pPlayer && bin >= 0 && bin < SITHBIN_NUMBINS && (t->actorParams.pPlayer->aItems[bin].state & SITHINVENTORY_ITEM_AVAILABLE); }}
static flex_t sithInventory_GetInventory(SithThing *t, int bin)
{{ return (t && t->actorParams.pPlayer && bin >= 0 && bin < SITHBIN_NUMBINS) ? t->actorParams.pPlayer->aItems[bin].amount : 0.0f; }}
static int sithInventory_IsInventoryActivated(SithThing *t, int bin)
{{ return t && t->actorParams.pPlayer && bin >= 0 && bin < SITHBIN_NUMBINS && (t->actorParams.pPlayer->aItems[bin].state & SITHINVENTORY_ITEM_ACTIVATED); }}
static int sithInventory_GetCurrentWeapon(SithThing *t)
{{ return (t && t->actorParams.pPlayer) ? t->actorParams.pPlayer->curWeaponID : 0; }}
static int sithCollision_HasLOS(SithThing *a, SithThing *b, int f)
{{ (void)a; (void)b; (void)f; return stubHasLOS; }}

static SithThing tplConcBlast2, tplConcBullet, tplRailDet, tplSeeker, tplSeq3, tplFlash2;
static SithThing *sithTemplate_GetTemplate(const char *name)
{{
    if (!name) return NULL;
    if (!strcmp(name, "+concblast2")) return &tplConcBlast2;
    if (!strcmp(name, "+concbullet")) return &tplConcBullet;
    if (!strcmp(name, "+raildet")) return &tplRailDet;
    if (!strcmp(name, "+lhraildet")) return &tplSeeker;
    if (!strcmp(name, "+seqchrg3")) return &tplSeq3;
    if (!strcmp(name, "+flashbomb2")) return &tplFlash2;
    return NULL;
}}

/* Minimal bot / nav state & helpers shared by jkBotMots.inc & jkBotForce.inc */
enum {{
    BOT_ITEM_UNKNOWN, BOT_ITEM_WEAPON, BOT_ITEM_AMMO, BOT_ITEM_BACTA, BOT_ITEM_HEALTH,
    BOT_ITEM_SHIELD, BOT_ITEM_MANA, BOT_ITEM_DAMAGE, BOT_ITEM_LIGHT,
    BOT_ITEM_DARK, BOT_ITEM_REVIVE, BOT_ITEM_PACK, BOT_ITEM_KEY,
    BOT_ITEM_SUPERSHIELD, BOT_ITEM_FLAG, BOT_ITEM_TOOL
}};
typedef struct BotPickupKind {{ int kind, bin, ammo; flex_t cap; }} BotPickupKind;

enum {{
    BOT_OBJECTIVE_NONE=0, BOT_OBJECTIVE_JOIN=1, BOT_OBJECTIVE_CAPTURE=2,
    BOT_OBJECTIVE_RETURN=3, BOT_OBJECTIVE_INTERCEPT=4, BOT_OBJECTIVE_RECOVER=5
}};

typedef struct BotNode {{ rdVector3 pos; SithSector *sector; int item; flex_t avoidUntil; }} BotNode;
typedef struct BotRunJump {{
    int from, to, speedRank, jumpRank;
    flex_t speed, hold, runway, sprint, seconds, failedUntil;
    rdVector3 launch, runDir;
    unsigned char boost, sped, force, dive, walk, surf, hasLaunch;
}} BotRunJump;
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif
#ifndef BOT_AF_SABER_AUTOBLOCK
#define BOT_AF_SABER_AUTOBLOCK 0x2000u
#endif
#ifndef SITH_AF_INVISIBLE
#define SITH_AF_INVISIBLE 0x8u
#endif
typedef struct BotGunShot {{
    rdVector3 aim; flex_t radius, blast, flight, muzzleRight;
    SithThing *beam; int floorAim, surfaceSplash, antiSaberRim, jetLead;
}} BotGunShot;
typedef struct BotPeer {{
    flex_t seen, blindUntil, absorbUntil, protectUntil, gripUntil, forceCastUntil, lastForceHitAt, gripLastHp;
    uint32_t pullThingIdx;
    int pullWeapon, pullPendingWeapon, gripNoDmgHits, knownBlinder;
    flex_t pullRetryAt;
}} BotPeer;

enum {{ ABSORB_RESERVE=0, PULL_ON_MOVE=1, ITEM_PULL=2, HEAVY_HOLD=3, RUN_JUMP=4 }};
#define BT_ON(x) (1)
#define BT(x) (20.0f)

static int botSaberTrack = 1;
static int botTacticsV2ForceConserve = 0;

static struct {{
    char name[32];
    SithWorld *world;
    flex_t now, frameDt;
    int sabersOnly, fistsPeace, forceEnabled, competitiveForce, elite;
    int targetSlot;
    flex_t axes[INPUT_FUNC_MAX];
    int keys[INPUT_FUNC_MAX], previous[INPUT_FUNC_MAX];
    flex_t nextSelect, saberGuardUntil, lastSawAnyEnemyAt;
    int forceBin, forceTarget, forceEffectBin, forceEffectTarget, forceCancel, forceAvoid;
    int forceJumpTap, forceJumpTrade;
    flex_t nextForce, forceStart, forceUntil, forceThreatUntil, grippedUntil, nextGripLog;
    flex_t hurtUntil, dodgeBy, reactionUntil;
    flex_t kiteAirUntil, splashHopUntil, strafeUntil;
    int strafeSide;
    int gripSuperHold;
    flex_t gripHoldStart, gripSuperNext;
    int pullItem, pullPhase, pullItemLast, pullCheckSlot, forceDmgCheckSlot, blindCheckSlot, throwCheckSlot;
    flex_t pullPhaseUntil, nextItemPull, pullItemLastUntil, pullCheckAt, forceDmgCheckAt, blindCheckAt, throwCheckAt;
    int pullCheckWeapon, throwPlannedCrates, throwCheckCrates, throwCheckKills, throwCheckSuicides;
    flex_t throwPlannedMass, nextThrowAt, forceDmgCheckHp, throwCheckHp, throwCheckMana;
    rdVector3 pullItemPos;
    flex_t disarmedUntil, disarmStealUntil;
    int nNodes, route[64], routePos, routeCount, routeAim;
    BotNode nodes[64];
    BotPeer peers[JKPLAYER_NUM_INFOS];
    struct {{ uint32_t idx, guid, signature, netId; }} gripTarget;
    struct {{
        int pulls, pullCancels, superGrips, sightCasts, fjCeilCapped, itemCaught, throwCasts, throwCrates, throwCancels;
        int lightningCasts, blindCasts, protectCasts;
    }} tele;
}} bot;

#define BOT_NODES 64
static struct {{
    int ctf, ktfy, ktfyThing, ktfyPhase;
    rdVector3 ktfyHomePos;
    SithSector *ktfyHomeSector;
    int objective, objectiveValid;
    SithThing *objectiveThingPtr;
    rdVector3 objectivePos;
    SithSector *objectiveSector;
    int minePhase, thermalPhase, breakPhase;
    flex_t waterExitUntil, jumpUntil, combatJumpUntil;
    int forceJumpPending, runPhase, runHeld;
    int runActive, runCount, jumpFrom, jumpTo;
    BotRunJump runEdges[4];
    uint32_t itemGuid[BOT_NODES];
    flex_t unavailableAt[BOT_NODES];
    unsigned char unavailable[BOT_NODES], itemPrevDisabled[BOT_NODES];
}} nav;

static inline flex_t Bot_Min(flex_t a, flex_t b) {{ return a < b ? a : b; }}
static inline flex_t Bot_Max(flex_t a, flex_t b) {{ return a > b ? a : b; }}
static inline flex_t Bot_Clamp(flex_t v, flex_t lo, flex_t hi) {{ return v < lo ? lo : (v > hi ? hi : v); }}
static inline rdVector3 Bot_Sub(rdVector3 a, rdVector3 b) {{ return (rdVector3){{a.x-b.x, a.y-b.y, a.z-b.z}}; }}
static inline flex_t Bot_Dot(rdVector3 a, rdVector3 b) {{ return a.x*b.x + a.y*b.y + a.z*b.z; }}
static inline flex_t Bot_Len(rdVector3 v) {{ return sqrtf(Bot_Dot(v, v)); }}
static inline flex_t Bot_Horizontal(rdVector3 v) {{ return sqrtf(v.x*v.x + v.y*v.y); }}
static inline flex_t Bot_Distance(rdVector3 a, rdVector3 b) {{ return Bot_Len(Bot_Sub(a, b)); }}
static int Bot_NameEquals(const char *a, const char *b) {{ return jkBotMots_NameEq(a, b); }}
static int Bot_NameIs(const char *a, const char *b) {{ return jkBotMots_NameEq(a, b); }}
#include "jkBotC3Door.h"
static const char *Bot_ItemName(const SithThing *t) {{ return t ? t->aName : ""; }}
static int Bot_ThingCount(void) {{ return (bot.world && bot.world->aThings) ? bot.world->numThings : 0; }}
static SithThing *Bot_NavThing(int idx)
{{ return (bot.world && idx >= 0 && idx < bot.world->numThings) ? &bot.world->aThings[idx] : NULL; }}
static SithSector *stubSectorAtOverride = NULL;
static SithSector *Bot_SectorAt(rdVector3 *p, SithSector *hint)
{{ return (stubSectorAtOverride && p->z < 1.5f) ? stubSectorAtOverride : hint; }}
static int Bot_SectorSafe(SithSector *s) {{ return s && !(s->flags & SITH_SECTOR_FALLDEATH); }}
static void Bot_ObjectiveSet(int kind, SithThing *thing, rdVector3 pos, SithSector *sec)
{{ nav.objective = kind; nav.objectiveThingPtr = thing; nav.objectivePos = pos; nav.objectiveSector = sec; nav.objectiveValid = 1; }}
static BotPeer *Bot_Peer(int slot) {{ return (slot >= 0 && slot < JKPLAYER_NUM_INFOS) ? &bot.peers[slot] : NULL; }}
static int Bot_PlayerSlot(const SithThing *t)
{{
    for (unsigned i = 0; i < jkPlayer_maxPlayers && i < JKPLAYER_NUM_INFOS; i++)
        if (jkPlayer_playerInfos[i].pLocalPlayer == t) return (int)i;
    return -1;
}}

/* Forward declarations needed before extracted functions & jkBotMots.inc */
static SithThing *Bot_MotsKtfyCarrier(void);
static int Bot_MotsKtfyActive(void) {{ return nav.ktfy != 0; }}
static int Bot_CtfOpponent(SithThing *self, int slot) {{ (void)self; (void)slot; return 1; }}
static int Bot_IsPeaceful(SithThing *self, int slot) {{ (void)self; (void)slot; return 0; }}
static int Bot_Persuaded(const SithThing *peer) {{ (void)peer; return 0; }}
static int Bot_MotsInForceBubble(const SithThing *thing);
static int Bot_MotsSeeingAllowed(const SithThing *self);
static int Bot_MotsForceCombat(SithThing *self, SithThing *target, flex_t aimError);
static int Bot_MotsHasWeapon(SithThing *self, int weapon);
static int Bot_MotsHasAnyRangedGun(SithThing *self);
static int Bot_MotsDestructionSafe(SithThing *self, SithThing *target, flex_t aimError);
static int Bot_MotsPullAllowedNow(int isItemPull, const SithThing *target);
static void Bot_MotsNotePullAttempt(void);
static int Bot_MotsGripAllowedNow(void);
static void Bot_MotsNoteGripAttempt(void);

static int Bot_HasWeapon(SithThing *self, int weapon)
{{
    if (Main_bMotsCompat) return Bot_MotsHasWeapon(self, weapon);
    return weapon >= 1 && weapon <= 10 && sithInventory_IsInventoryAvailable(self, weapon) &&
           sithInventory_GetInventory(self, weapon) > 0;
}}
static int Bot_WeaponFromModel(const rdModel3 *m)
{{
    if (!m) return -1;
    if (Main_bMotsCompat) return Bot_MotsWeaponFromModel(m->filename);
    if (strstr(m->filename, "sab")) return SITHBIN_LIGHTSABER;
    if (strstr(m->filename, "con")) return SITHBIN_CONCUSSION_RIFLE;
    if (strstr(m->filename, "rep")) return SITHBIN_REPEATER;
    if (strstr(m->filename, "bry")) return SITHBIN_BRYAR_PISTOL;
    return -1;
}}

static inline int Bot_PeacefulPlayer(const SithThing *t) {{ (void)t; return 0; }}
static inline int Bot_PeacefulNear(SithThing *s, rdVector3 p, flex_t r) {{ (void)s; (void)p; (void)r; return 0; }}
static inline int Bot_DuelBlocksPeer(int slot) {{ (void)slot; return 0; }}
static inline int Bot_ProtectedPlayer(SithThing *self, int slot);
static inline int Bot_EnemyAllowed(SithThing *self, int slot);
static inline BotPickupKind Bot_PickupType(SithThing *item);

static inline SithThing *Bot_ConcBeam(void) {{ return &tplConcBlast2; }}
static inline rdVector3 Bot_PredictedPosition(SithThing *t, flex_t dt)
{{ return (rdVector3){{t->position.x + t->physicsParams.vel.x*dt, t->position.y + t->physicsParams.vel.y*dt, t->position.z + t->physicsParams.vel.z*dt}}; }}
/* v176..v178 ManoWar and stock saber helpers. These rooms use neither. */
static inline int Bot_Manowar3(void) {{ return 0; }}
static inline int Bot_ManowarDuel(void) {{ return 0; }}
static inline int Bot_ManowarRailPower(int bin) {{ (void)bin; return 0; }}
static inline int Bot_ManowarAirTarget(SithThing *self, SithThing *target) {{ (void)self; (void)target; return 0; }}
static inline int Bot_ManowarFiringPass(const SithThing *self) {{ (void)self; return 0; }}
static inline int Bot_StockSaberDuel(void) {{ return 0; }}
static inline rdVector3 Bot_PredictedMotion(const SithThing *t, flex_t dt, int jet)
{{ (void)jet; return Bot_PredictedPosition((SithThing *)t, dt); }}
static int sithNet_isMulti = 1;
{peer_health_fn}
static flex_t stubClearMaxDist = 1e6f;
static flex_t stubConeMaxDist = 1e6f;
static inline int Bot_Clear(SithThing *ig, SithSector *s, rdVector3 a, rdVector3 b, flex_t r, int g)
{{
    (void)ig; (void)s; (void)g;
    flex_t d = Bot_Distance(a, b);
    if (fabsf(r - 0.08f) < 0.005f && d > stubConeMaxDist) return 0;
    return d <= stubClearMaxDist;
}}
static flex_t stubFloorZ = 0.0f;
static SithSector *stubFloorSec = NULL;
static int stubFloorHit = 1;
static flex_t stubCliffSafeMaxProbe = 1e6f;
static int stubSafeDirOk = 1;
static inline int Bot_Floor(rdVector3 p, SithSector *s, flex_t d, rdVector3 *out, SithSector **os)
{{ (void)d; if (!stubFloorHit) return 0; *out = (rdVector3){{p.x, p.y, stubFloorZ}}; *os = stubFloorSec ? stubFloorSec : s; return 1; }}
static inline int Bot_UnplannedCliffOrWaterDropEx(SithThing *s, rdVector3 pos, SithSector *sec, rdVector3 dir, flex_t dist, int allowW, flex_t maxDrop)
{{ (void)s; (void)pos; (void)sec; (void)dir; (void)allowW; (void)maxDrop; return dist > stubCliffSafeMaxProbe; }}
static inline int Bot_SafeDirection(SithThing *s, rdVector3 dir, int allowW, flex_t dist, rdVector3 *blk)
{{ (void)s; (void)dir; (void)allowW; (void)dist; if (blk) *blk = (rdVector3){{0,0,0}}; return stubSafeDirOk; }}
static inline int Bot_ActuallyOnWaterSurface(const SithThing *s)
{{ return s && s->sector && (s->sector->flags & SITH_SECTOR_UNDERWATER) != 0; }}
static inline flex_t Bot_Unit(void) {{ return 0.5f; }}
static inline int Bot_SplashPointSafe(SithThing *self, rdVector3 pt, flex_t blast, flex_t r, flex_t fl, flex_t mr)
{{ (void)r; (void)fl; (void)mr; return Bot_Distance(self->position, pt) > blast + 0.25f; }}
static inline int Bot_FindSurfaceSplash(SithThing *s, rdVector3 l, SithSector *sec, flex_t bl, flex_t r, flex_t fl, flex_t mr, rdVector3 *o, flex_t *od)
{{ (void)s; (void)l; (void)sec; (void)bl; (void)r; (void)fl; (void)mr; (void)o; (void)od; return 0; }}
static inline rdVector3 Bot_SaberAimPoint(SithThing *self, SithThing *target) {{ (void)self; return target->position; }}
static inline int Bot_SafeLine(SithThing *self, SithThing *target, rdVector3 aim, flex_t splash, flex_t margin)
{{ (void)self; (void)target; (void)aim; (void)splash; (void)margin; return 1; }}
static inline int Bot_SafeShot(SithThing *self, SithThing *target, rdVector3 aim, flex_t splash, flex_t margin)
{{ return Bot_SafeLine(self, target, aim, splash, margin) && (splash <= 0.0f || Bot_Distance(self->position, aim) > splash); }}
static const char *bot_unsafeWhy = "";
static inline int Bot_GunSafe(SithThing *self, SithThing *target, const BotGunShot *shot, flex_t margin)
{{
    (void)target; (void)margin;
    if (shot->blast > 0.0f && Bot_Distance(self->position, shot->aim) <= shot->blast + 0.30f) {{
        bot_unsafeWhy = "close";
        return 0;
    }}
    bot_unsafeWhy = "";
    return 1;
}}
static inline int Bot_HeavyGrounded(SithThing *self, int weapon) {{ (void)self; (void)weapon; return 0; }}
static inline int Bot_EnemySplashThreat(SithThing *self, SithThing *target) {{ (void)self; (void)target; return 0; }}
static inline int Bot_CloseSaberOpportunity(SithThing *self, SithThing *target, flex_t dist)
{{ (void)self; (void)target; return dist < 0.42f; }}
static inline int Bot_BowSafe(SithThing *self, SithThing *target, rdVector3 aim)
{{ (void)target; return Bot_Distance(self->position, aim) >= 0.85f; }}
static inline int Bot_OrdnanceBusy(SithThing *self) {{ (void)self; return 0; }}
static inline int Bot_ChokeMineSpot(SithThing *self) {{ (void)self; return stubChokeSpot; }}
static inline flex_t Bot_Aim(SithThing *self, rdVector3 target, int pitch)
{{
    (void)pitch;
    rdVector3 d = Bot_Sub(target, self->position);
    flex_t len = Bot_Horizontal(d);
    if (len < 1e-4f) return 0.0f;
    flex_t dot = Bot_Clamp((self->orient.lvec.x * d.x + self->orient.lvec.y * d.y) / len, -1.0f, 1.0f);
    bot.axes[INPUT_FUNC_TURN] = (self->orient.rvec.x * d.x + self->orient.rvec.y * d.y) > 0 ? -0.5f : 0.5f;
    return acosf(dot) * BOT_DEG;
}}
static inline int Bot_EnemyBlindImmune(const SithThing *t)
{{ return t && (sithInventory_IsInventoryActivated((SithThing *)t, SITHBIN_F_SEEING) || (t->actorParams.flags & SITH_AF_BLIND)); }}
static inline int Bot_EnemyAbsorbing(const SithThing *t)
{{
    if (!t) return 0;
    int slot = Bot_PlayerSlot(t);
    BotPeer *p = slot >= 0 ? Bot_Peer(slot) : NULL;
    if (p && p->absorbUntil > bot.now) return 1;
    return sithInventory_IsInventoryActivated((SithThing *)t, SITHBIN_F_ABSORB);
}}
static inline int Bot_EnemyProtected(const SithThing *t)
{{ return t && sithInventory_IsInventoryActivated((SithThing *)t, SITHBIN_F_PROTECTION); }}
static inline int Bot_NearLethalDropDir(SithThing *t, rdVector3 pos, SithSector *sec, rdVector3 dir, flex_t dist)
{{ (void)t; (void)pos; (void)sec; (void)dir; (void)dist; return stubLethalDrop; }}
static inline int Bot_HostileForce(int bin)
{{
    return bin==SITHBIN_F_PULL || bin==SITHBIN_F_BLINDING || bin==SITHBIN_F_THROW ||
           bin==SITHBIN_F_GRIP || bin==SITHBIN_F_LIGHTNING || bin==SITHBIN_F_DESTRUCTION ||
           bin==SITHBIN_F_DEADLYSIGHT ||
           (Main_bMotsCompat && (bin==SITHBIN_F_SABERTHROW || bin==SITHBIN_F_PUSH || bin==SITHBIN_F_CHAINLIGHT));
}}
static flex_t Bot_ForceRange(SithThing *self, int bin);
static inline int Bot_HostileForceSafe(SithThing *self, SithThing *target, int bin)
{{
    if (Main_bMotsCompat && Bot_MotsInForceBubble(target)) return 0;
    (void)self; (void)bin;
    return 1;
}}
static inline int Bot_ForceThrowCheck(SithThing *self, SithThing *target, int *cnt, flex_t *mass)
{{ (void)self; (void)target; *cnt = 0; *mass = 0.0f; return 0; }}
static inline void Bot_BrainForce(SithThing *s, int b, flex_t h, int t) {{ (void)s; (void)b; (void)h; (void)t; }}
static inline void Bot_FinishPull(SithThing *s, int ok) {{ (void)s; (void)ok; }}
static inline int Bot_ActiveCompetitiveGrip(SithThing *s) {{ (void)s; return 0; }}
static inline int Bot_GripMarkerMatches(void) {{ return 1; }}
static inline int Bot_GripIdentityMatches(int slot) {{ (void)slot; return 1; }}
static inline flex_t Bot_MeasureCeilingClearance(SithThing *s, rdVector3 v, rdVector3 *n) {{ (void)s; (void)v; *n=(rdVector3){{0,0,-1}}; return 2.0f; }}
static inline flex_t Bot_SafeMaxForceJumpHold(SithThing *s, flex_t h, rdVector3 n, int p) {{ (void)s; (void)h; (void)n; (void)p; return 1.0f; }}
static inline int Bot_PullWeapon(const SithThing *t)
{{
    if (!t) return 0;
    if (!Main_bMotsCompat && t->playerInfo && t->playerInfo->rd_thing.model3) {{
        int w = Bot_WeaponFromModel(t->playerInfo->rd_thing.model3);
        return (w > SITHBIN_FISTS && w < SITHBIN_LIGHTSABER) ? w : 0;
    }}
    return Main_bMotsCompat ? JKBM_CONC : SITHBIN_CONCUSSION_RIFLE;
}}
static inline int Bot_ItemPullTick(SithThing *s, SithThing *t) {{ (void)s; (void)t; return 0; }}
static inline void Bot_TryItemPull(SithThing *s, int l) {{ (void)s; (void)l; }}
static inline int Bot_NeedsSeeing(SithThing *s) {{ (void)s; return 0; }}
static inline int Bot_Walkable(BotNode *a, BotNode *b, int *drop) {{ (void)a; (void)b; *drop=0; return 1; }}
static inline flex_t Bot_SaberBlockConeDot(const SithThing *target, rdVector3 hitPoint)
{{
    if (!target) return -1.0f;
    rdVector3 toPt = Bot_Sub(hitPoint, target->position);
    flex_t len = Bot_Len(toPt);
    if (len < 0.001f) return 1.0f;
    return (target->orient.lvec.x*toPt.x + target->orient.lvec.y*toPt.y + target->orient.lvec.z*toPt.z) / len;
}}

{extracted}

static inline int Bot_KineticEnemyAllowed(SithThing *self, int slot) {{ return Bot_EnemyAllowed(self, slot); }}
static inline int Bot_ProtectedNear(SithThing *self, rdVector3 point, flex_t radius)
{{
    for (unsigned i = 0; i < jkPlayer_maxPlayers && i < JKPLAYER_NUM_INFOS; i++) {{
        if (!Bot_ProtectedPlayer(self, (int)i)) continue;
        SithThing *p = jkPlayer_playerInfos[i].pLocalPlayer;
        if (p && Bot_Distance(p->position, point) <= radius) return 1;
    }}
    return 0;
}}
static inline flex_t Bot_ItemValue(SithThing *self, int itemIdx)
{{
    SithThing *it = Bot_NavThing(itemIdx);
    if (!it) return 0.0f;
    BotPickupKind pk = Bot_PickupType(it);
    (void)self;
    if (pk.kind == BOT_ITEM_SUPERSHIELD || pk.kind == BOT_ITEM_DARK) return 40.0f;
    if (pk.kind == BOT_ITEM_SHIELD || pk.kind == BOT_ITEM_BACTA || pk.kind == BOT_ITEM_WEAPON) return 25.0f;
    return 5.0f;
}}

#include "jkBotMots.inc"

enum {{ CP_NONE=0, CP_RESOURCE=1, CP_RECOVER=2 }};
#define SITHBIN_JEDI_RANK SITHBIN_F_RANK
#define SITHBIN_ALIGNMENT 67
static struct {{ struct {{ int mode, weapon, resource; }} policy; }} companion;
static inline int Bot_FailedDive(const SithThing *it) {{ (void)it; return 0; }}
static inline int Bot_InLiftPit(rdVector3 p) {{ (void)p; return 0; }}
static inline int Bot_MotsSuspendedAbyssStrut(rdVector3 p, SithSector *s) {{ (void)p; (void)s; return 0; }}
static inline flex_t Bot_ItemRespawnETA(int idx) {{ (void)idx; return 1e9f; }}
static inline flex_t Bot_GunPickupValue(SithThing *s, BotPickupKind pk, flex_t av) {{ (void)s; (void)pk; (void)av; return 18.0f; }}
static inline flex_t Bot_PackValue(SithThing *s, SithThing *it) {{ (void)s; (void)it; return 0.0f; }}
static inline int Bot_LivePack(const SithThing *it) {{ (void)it; return 0; }}
static inline flex_t Bot_PackUtility(SithThing *s, SithThing *it, int *r) {{ (void)s; (void)it; if (r) *r=0; return 0.0f; }}
static inline int Bot_EquipmentMode(void) {{ return bot.elite && !bot.sabersOnly && !nav.ctf; }}
static inline int Bot_UsesAmmo(SithThing *s, int bin) {{ (void)s; (void)bin; return 0; }}
static inline int Bot_Starved(SithThing *s) {{ (void)s; return 0; }}

{extracted_v161}

static void CallForceControl(SithThing *self, SithThing *target, flex_t err)
{{
    Bot_ForceTick(self, target, err);
}}

static void ResetHarness(SithWorld *w, SithSector *sec, SithThing *things, int nThings,
                         SithThing *self, SithPlayer *own, SithThing *enemy, SithPlayer *ep)
{{
    memset(&bot, 0, sizeof(bot));
    memset(&nav, 0, sizeof(nav));
    memset(jkPlayer_playerInfos, 0, sizeof(jkPlayer_playerInfos));
    memset(jkPlayer_aBubbleInfo, 0, sizeof(jkPlayer_aBubbleInfo));
    memset(stubInvTypes, 0, sizeof(stubInvTypes));
    for (int i = 0; i < SITHINVENTORY_NUM_POWERKEYBINDS; i++) stubPowerBinds[i] = -1;
    int bindIdx = 0;
    for (int b = 21; b <= 39 && bindIdx < 20; b++) stubPowerBinds[bindIdx++] = b;
    stubPowerBinds[20] = SITHBIN_BACTATANK;
    Bot_MotsResetState();

    Main_bMotsCompat = 1;
    jkPlayer_personality = 1;
    sithNet_MultiModeFlags = 0;
    sithTime_g_secGameTime = 45.0f;
    stubHasLOS = 1;
    stubChokeSpot = 0;
    stubLethalDrop = 0;
    stubClearMaxDist = 1e6f;
    stubConeMaxDist = 1e6f;
    stubFloorZ = 0.0f;
    stubFloorSec = NULL;
    stubFloorHit = 1;
    stubCliffSafeMaxProbe = 1e6f;
    stubSafeDirOk = 1;

    memset(&tplConcBlast2, 0, sizeof(tplConcBlast2));
    tplConcBlast2.type = SITH_THING_WEAPON;
    tplConcBlast2.weaponParams.flags = SITH_WF_INSTANT_IMPACT;
    tplConcBlast2.weaponParams.damage = 80.0f;
    tplConcBlast2.weaponParams.range = 5.0f;
    tplConcBlast2.moveSize = 0.01f;

    memset(sec, 0, sizeof(*sec));
    memset(w, 0, sizeof(*w));
    w->aThings = things;
    w->numThings = w->numThingsLoaded = nThings;
    w->aSectors = sec;
    w->numSectors = 1;
    strcpy(w->map_jkl_fname, "mdm02_freezer.jkl");
    bot.world = w;

    memset(own, 0, sizeof(*own));
    memset(self, 0, sizeof(*self));
    self->type = SITH_THING_PLAYER;
    self->idx = 0;
    self->sector = sec;
    self->orient.rvec = (rdVector3){{1, 0, 0}};
    self->orient.lvec = (rdVector3){{0, 1, 0}};
    self->orient.uvec = (rdVector3){{0, 0, 1}};
    self->actorParams.health = 100.0f;
    self->actorParams.pPlayer = own;
    self->playerInfo = own;
    self->attach_flags = SITH_ATTACH_SURFACE;
    own->flags = 1;
    own->playerNetId = 1;
    own->personality = 1;
    own->curWeaponID = JKBM_BRYAR;
    own->pLocalPlayer = self;
    jkPlayer_playerInfos[0] = *own;
    self->actorParams.pPlayer = &jkPlayer_playerInfos[0];
    self->playerInfo = &jkPlayer_playerInfos[0];
    sithPlayer_g_pLocalPlayerThing = self;
    sithPlayer_g_pLocalPlayer = &jkPlayer_playerInfos[0];

    memset(ep, 0, sizeof(*ep));
    memset(enemy, 0, sizeof(*enemy));
    enemy->type = SITH_THING_PLAYER;
    enemy->idx = 1;
    enemy->sector = sec;
    enemy->position = (rdVector3){{0, 2.0f, 0}};
    enemy->orient.rvec = (rdVector3){{1, 0, 0}};
    enemy->orient.lvec = (rdVector3){{0, -1, 0}};
    enemy->orient.uvec = (rdVector3){{0, 0, 1}};
    enemy->actorParams.health = 100.0f;
    ep->flags = 1;
    ep->playerNetId = 2;
    ep->personality = 1;
    ep->pLocalPlayer = enemy;
    jkPlayer_playerInfos[1] = *ep;
    enemy->actorParams.pPlayer = &jkPlayer_playerInfos[1];
    enemy->playerInfo = &jkPlayer_playerInfos[1];

    jkPlayer_maxPlayers = 2;
    bot.forceEnabled = 1;
    bot.competitiveForce = 1;
    bot.elite = 1;
    bot.now = 10.0f;
    bot.frameDt = 0.05f;
    bot.forceBin = bot.forceTarget = bot.forceEffectBin = bot.forceEffectTarget = -1;
    bot.targetSlot = 1;
}}

static void GiveItem(SithThing *t, int bin, flex_t amt)
{{
    t->actorParams.pPlayer->aItems[bin].amount = amt;
    t->actorParams.pPlayer->aItems[bin].state = SITHINVENTORY_ITEM_AVAILABLE;
}}

/* ------------------------------------------------------------------------- */
/* Suite 1: MotS 121..140 Weapon Select, Sibling Re-Tap, & Retail Tables     */
/* ------------------------------------------------------------------------- */
static void TestWeaponSelectAndTables(void)
{{
    SithWorld w; SithSector sec; SithThing things[8]={{0}}, self, enemy; SithPlayer own, ep;
    ResetHarness(&w, &sec, things, 8, &self, &own, &enemy, &ep);

    /* 1a. Every valid MotS weapon bin maps strictly inside SELECT1..SELECT0 */
    const int validBins[] = {{121,122,123,124,126,127,128,129,130,131,132,133,134,135,137,138,140}};
    GiveItem(&self, JKBM_STRIFLE, 1.0f);
    for (unsigned i = 0; i < sizeof(validBins)/sizeof(validBins[0]); i++) {{
        int b = validBins[i];
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        self.actorParams.pPlayer->curWeaponID = 0;
        assert(Bot_RequestWeaponSelect(&self, b) == 1);
        int ord = b - 120;
        int expectedKey = INPUT_FUNC_SELECT1 + ((ord % 10) ? (ord % 10) - 1 : 9);
        assert(expectedKey >= INPUT_FUNC_SELECT1 && expectedKey <= INPUT_FUNC_SELECT0);
        assert(bot.keys[expectedKey] == 1);
        for (int k = 0; k < INPUT_FUNC_MAX; k++)
            if (k != expectedKey) assert(bot.keys[k] == 0);
    }}
    /* Carbonite (140) & E-Web (130) specifically hit SELECT0 */
    memset(bot.keys, 0, sizeof(bot.keys));
    self.actorParams.pPlayer->curWeaponID = JKBM_BRYAR;
    assert(Bot_RequestWeaponSelect(&self, JKBM_CARBONITE) == 1);
    assert(bot.keys[INPUT_FUNC_SELECT0] == 1);

    /* 1b. Unused MotS bins (125, 136, 139) and OOB bins rejected with 0 key writes */
    const int badBins[] = {{-5, 0, 1, 10, 120, 125, 136, 139, 141, 199, 9999}};
    for (unsigned i = 0; i < sizeof(badBins)/sizeof(badBins[0]); i++) {{
        memset(bot.keys, 0, sizeof(bot.keys));
        assert(Bot_RequestWeaponSelect(&self, badBins[i]) == 0);
        for (int k = 0; k < INPUT_FUNC_MAX; k++) assert(bot.keys[k] == 0);
    }}

    /* 1c. Scope Rifle (133) rejected when 123 ST Rifle is NOT owned */
    self.actorParams.pPlayer->aItems[JKBM_STRIFLE].amount = 0.0f;
    memset(bot.keys, 0, sizeof(bot.keys));
    assert(Bot_RequestWeaponSelect(&self, JKBM_SCOPE) == 0);
    assert(Bot_MotsHasWeapon(&self, JKBM_SCOPE) == 0);

    /* 1d. Dual-slot 0.30s sibling re-tap across all 6 pairs */
    const int pairs[6][2] = {{
        {{JKBM_BRYAR, JKBM_BLASTECH}}, {{JKBM_STRIFLE, JKBM_SCOPE}},
        {{JKBM_THERMAL, JKBM_FLASH}}, {{JKBM_RAIL, JKBM_SEEKER}},
        {{JKBM_SEQCHARGE, JKBM_MANSEQ}}, {{JKBM_EWEB, JKBM_CARBONITE}}
    }};
    GiveItem(&self, JKBM_ENERGY, 100.0f);
    GiveItem(&self, JKBM_POWER, 100.0f);
    GiveItem(&self, JKBM_RAILCHARGES, 10.0f);
    GiveItem(&self, JKBM_SEEKRAILS, 10.0f);
    GiveItem(&self, JKBM_EWEBROUNDS, 100.0f);
    GiveItem(&self, JKBM_CARBPELLETS, 20.0f);
    for (int p = 0; p < 6; p++) {{
        int pri = pairs[p][0], secSlot = pairs[p][1];
        GiveItem(&self, pri, 2.0f);
        GiveItem(&self, secSlot, 2.0f);
        self.actorParams.pPlayer->curWeaponID = JKBM_FISTS;
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now = 20.0f;
        assert(Bot_RequestWeaponSelect(&self, secSlot) == 1);
        /* Engine mounts primary sibling first */
        self.actorParams.pPlayer->curWeaponID = pri;
        memcpy(bot.previous, bot.keys, sizeof(bot.keys));
        memset(bot.keys, 0, sizeof(bot.keys));
        bot.now = 20.15f; /* < 0.30s: must wait */
        assert(Bot_MotsTickWeaponToggle(&self) == 0);
        memset(bot.previous, 0, sizeof(bot.previous));
        bot.now = 20.31f; /* >= 0.30s: must re-tap same key to toggle onto secSlot! */
        assert(Bot_MotsTickWeaponToggle(&self) == 1);
        int ord = secSlot - 120;
        int key = INPUT_FUNC_SELECT1 + ((ord % 10) ? (ord % 10) - 1 : 9);
        assert(bot.keys[key] == 1);
    }}

    /* 1e. Zero-shot MLP slot projection (121..140 -> 1..10) & retail model/pickup tables */
    memset(bot.keys, 0, sizeof(bot.keys));
    assert(Bot_MotsPendingHeavySelect() == 0);
    bot.keys[INPUT_FUNC_SELECT1 + 8] = 1;
    assert(Bot_MotsPendingHeavySelect() == 1);
    memset(bot.keys, 0, sizeof(bot.keys));
    assert(Bot_CanonicalWeaponSlot(121) == 1);
    assert(Bot_CanonicalWeaponSlot(122) == 2 && Bot_CanonicalWeaponSlot(132) == 2);
    assert(Bot_CanonicalWeaponSlot(123) == 3 && Bot_CanonicalWeaponSlot(133) == 3);
    assert(Bot_CanonicalWeaponSlot(124) == 4 && Bot_CanonicalWeaponSlot(134) == 4);
    assert(Bot_CanonicalWeaponSlot(135) == 5);
    assert(Bot_CanonicalWeaponSlot(126) == 6 && Bot_CanonicalWeaponSlot(130) == 6);
    assert(Bot_CanonicalWeaponSlot(127) == 7 && Bot_CanonicalWeaponSlot(137) == 7);
    assert(Bot_CanonicalWeaponSlot(128) == 8 && Bot_CanonicalWeaponSlot(138) == 8);
    assert(Bot_CanonicalWeaponSlot(129) == 9 && Bot_CanonicalWeaponSlot(140) == 9);
    assert(Bot_CanonicalWeaponSlot(131) == 10);

    assert(Bot_MotsWeaponFromModel("BowG.3do") == JKBM_CROSSBOW);
    assert(Bot_MotsWeaponFromModel("CbnG.3do") == JKBM_CARBONITE);
    assert(Bot_MotsWeaponFromModel("SscG.3do") == JKBM_SCOPE);
    assert(Bot_MotsWeaponFromModel("SkrG.3do") == JKBM_SEEKER);
    assert(Bot_MotsWeaponFromModel("BlsG.3do") == JKBM_BLASTECH);
    assert(Bot_MotsWeaponFromModel("FlsG.3do") == JKBM_FLASH);
    assert(Bot_MotsWeaponFromModel("SabG.3do") == JKBM_SABER);
    assert(Bot_MotsWeaponFromModel("ConG.3do") == JKBM_CONC);

    SithThing item = {{0}};
    strcpy(item.aName, "srailcharges");
    BotPickupKind spk = Bot_PickupType(&item);
    assert(spk.kind == BOT_ITEM_AMMO && spk.bin == JKBM_SEEKRAILS);
    strcpy(item.aName, "fivepellets");
    BotPickupKind cpk = Bot_PickupType(&item);
    assert(cpk.kind == BOT_ITEM_AMMO && cpk.bin == JKBM_CARBPELLETS);
    strcpy(item.aName, "ctf_redflag");
    BotPickupKind ypk = Bot_PickupType(&item);
    assert(ypk.kind == BOT_ITEM_FLAG && ypk.bin == JKBM_YSALAMIRI);
    strcpy(item.aName, "darkside");
    BotPickupKind dpk = Bot_PickupType(&item);
    assert(dpk.kind == BOT_ITEM_DARK && dpk.bin == JKBM_SURGE);
    puts("PASS [1/6] MotS 121..140 dual-slot Bot_RequestWeaponSelect, 0.30s re-tap, MLP projection & retail tables");
}}

/* ------------------------------------------------------------------------- */
/* Suite 2: MotS Tactical Weapons, Carbonite Shatter, Scope/Conc & Ordnance  */
/* ------------------------------------------------------------------------- */
static void TestMotsWeaponsAndOrdnance(void)
{{
    SithWorld w; SithSector sec; SithThing things[8]={{0}}, self, enemy; SithPlayer own, ep;
    ResetHarness(&w, &sec, things, 8, &self, &own, &enemy, &ep);

    GiveItem(&self, JKBM_BRYAR, 1.0f);
    GiveItem(&self, JKBM_STRIFLE, 1.0f);
    GiveItem(&self, JKBM_SCOPE, 1.0f);
    GiveItem(&self, JKBM_CONC, 1.0f);
    GiveItem(&self, JKBM_CARBONITE, 1.0f);
    GiveItem(&self, JKBM_ENERGY, 100.0f);
    GiveItem(&self, JKBM_POWER, 100.0f);
    GiveItem(&self, JKBM_CARBPELLETS, 20.0f);

    /* 2a. Bounty Hunter selects Carbonite (140) at <= 1.45 JKU and sprays FIRE1 */
    self.playerInfo->personality = JKBM_PERS_BOUNTY;
    enemy.position = (rdVector3){{0, 1.10f, 0}};
    Bot_MotsSelectWeapon(&self, 1.10f);
    assert(mots.wantWeapon == JKBM_CARBONITE);
    self.actorParams.pPlayer->curWeaponID = JKBM_CARBONITE;
    memset(bot.keys, 0, sizeof(bot.keys));
    BotGunShot dummy = {{.aim = enemy.position}};
    assert(Bot_MotsFireWeapon(&self, &enemy, JKBM_CARBONITE, &dummy, 2.0f, 1.10f) == 1);
    assert(bot.keys[INPUT_FUNC_FIRE1] == 1 && bot.keys[INPUT_FUNC_FIRE2] == 0);

    /* SuperShield (62) or E-Web (130) makes target Carbonite-immune! */
    enemy.actorParams.pPlayer->aItems[SITHBIN_SUPERSHIELDS].state = SITHINVENTORY_ITEM_ACTIVATED;
    memset(bot.keys, 0, sizeof(bot.keys));
    assert(Bot_MotsCarboniteImmune(&enemy) == 1);
    Bot_MotsFireWeapon(&self, &enemy, JKBM_CARBONITE, &dummy, 2.0f, 1.10f);
    assert(bot.keys[INPUT_FUNC_FIRE1] == 0);
    enemy.actorParams.pPlayer->aItems[SITHBIN_SUPERSHIELDS].state = 0;

    rdModel3 ewebMdl = {{"eweb.3do"}};
    SithThing ewebThing = {{0}};
    ewebThing.renderData.model3 = &ewebMdl;
    enemy.attach_flags = SITH_ATTACH_THING;
    enemy.attachedThing = &ewebThing;
    assert(Bot_MotsOnEweb(&enemy) == 1 && Bot_MotsCarboniteImmune(&enemy) == 1);
    enemy.attach_flags = 0; enemy.attachedThing = NULL;

    /* 2b. Frozen target (0x200000 or crbn.3do) -> instant mode-1 butt-shatter at <=0.28u
           even with 0 pellets, OR immediate swap to ranged Conc/Scope at >0.42u! */
    enemy.actorParams.flags = SITH_AF_CONTROLSDISABLED;
    self.actorParams.pPlayer->aItems[JKBM_CARBPELLETS].amount = 0.0f;
    enemy.position = (rdVector3){{0, 0.22f, 0}};
    memset(bot.keys, 0, sizeof(bot.keys));
    assert(Bot_MotsFireWeapon(&self, &enemy, JKBM_CARBONITE, &dummy, 3.0f, 0.22f) == 1);
    assert(bot.keys[INPUT_FUNC_FIRE2] == 1 && bot.keys[INPUT_FUNC_FIRE1] == 0);

    enemy.position = (rdVector3){{0, 1.80f, 0}};
    bot.nextSelect = 0.0f;
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    Bot_MotsSelectWeapon(&self, 1.80f);
    assert(mots.wantWeapon == JKBM_CONC);
    enemy.actorParams.flags = 0;

    /* Also detect freeze via attached crbn.3do */
    rdModel3 crbnMdl = {{"crbn.3do"}};
    things[2].type = SITH_THING_ACTOR;
    things[2].attach_flags = SITH_ATTACH_THING;
    things[2].attachedThing = &enemy;
    things[2].renderData.model3 = &crbnMdl;
    assert(Bot_MotsTargetFrozen(&enemy) == 1);
    memset(&things[2], 0, sizeof(things[2]));

    /* 2c. Scout Scope Rifle (133): top priority at range (without overriding Conc at 3.2u),
           NEVER presses FIRE2, and honors v169 settle delay + shot cooldown! */
    self.playerInfo->personality = JKBM_PERS_SCOUT;
    self.actorParams.pPlayer->curWeaponID = JKBM_STRIFLE;
    self.attach_flags = SITH_ATTACH_SURFACE;
    enemy.position = (rdVector3){{0, 5.2f, 0}};
    bot.nextSelect = 0.0f;
    mots.wantWeapon = 0;
    memset(bot.keys, 0, sizeof(bot.keys));
    Bot_MotsSelectWeapon(&self, 5.2f);
    assert(mots.wantWeapon == JKBM_SCOPE);
    self.actorParams.pPlayer->curWeaponID = JKBM_SCOPE;
    bot.now = 10.0f;
    mots.scopeTargetSlot = -1;
    mots.scopeAcquireAt = 0.0f;
    mots.scopeCooldownUntil = 0.0f;
    memset(bot.keys, 0, sizeof(bot.keys));
    dummy.aim = enemy.position;
    /* Frame 0: acquires target settle window instead of instant flick-aimbot */
    assert(Bot_MotsFireWeapon(&self, &enemy, JKBM_SCOPE, &dummy, 1.0f, 5.2f) == 1);
    assert(bot.keys[INPUT_FUNC_FIRE1] == 0 && bot.keys[INPUT_FUNC_FIRE2] == 0);
    assert(mots.scopeAcquireAt >= bot.now + 0.55f);
    /* After settle window elapses: fires FIRE1 (never FIRE2) and enters cooldown */
    bot.now = mots.scopeAcquireAt + 0.02f;
    mots.scopeLastLosAt = bot.now - 0.05f;
    memset(bot.keys, 0, sizeof(bot.keys));
    assert(Bot_MotsFireWeapon(&self, &enemy, JKBM_SCOPE, &dummy, 1.0f, 5.2f) == 1);
    assert(bot.keys[INPUT_FUNC_FIRE1] == 1 && bot.keys[INPUT_FUNC_FIRE2] == 0);
    assert(mots.scopeCooldownUntil >= bot.now + 1.49f);

    /* 2d. Concussion Rifle (129): mode 1 hitscan +concblast2 inside <1.15 JKU, splash at range */
    enemy.position = (rdVector3){{0, 0.85f, 0}};
    BotGunShot closeConc = Bot_MotsChooseGunShot(&self, &enemy, JKBM_CONC);
    assert(closeConc.beam != NULL);
    enemy.position = (rdVector3){{0, 3.50f, 0}};
    BotGunShot farConc = Bot_MotsChooseGunShot(&self, &enemy, JKBM_CONC);
    assert(farConc.beam == NULL && farConc.blast > 0.0f);

    /* 2e. BlasTech (132) FIRE2 hold-charge & Crossbow (135) 0.65s FIRE1 charge */
    GiveItem(&self, JKBM_BLASTECH, 1.0f);
    GiveItem(&self, JKBM_CROSSBOW, 1.0f);
    enemy.position = (rdVector3){{0, 2.0f, 0}};
    dummy.aim = enemy.position;
    bot.now = 30.0f;
    memset(bot.keys, 0, sizeof(bot.keys));
    Bot_MotsFireWeapon(&self, &enemy, JKBM_BLASTECH, &dummy, 1.0f, 2.0f);
    assert(mots.blastechCharging == 1 && bot.keys[INPUT_FUNC_FIRE2] == 1);
    bot.now = 30.85f;
    memset(bot.keys, 0, sizeof(bot.keys));
    Bot_MotsFireWeapon(&self, &enemy, JKBM_BLASTECH, &dummy, 1.0f, 2.0f);
    assert(mots.blastechCharging == 0 && bot.keys[INPUT_FUNC_FIRE2] == 0);

    bot.now = 40.0f;
    memset(bot.keys, 0, sizeof(bot.keys));
    Bot_MotsFireWeapon(&self, &enemy, JKBM_CROSSBOW, &dummy, 1.0f, 2.0f);
    assert(mots.crossbowCharging == 1 && bot.keys[INPUT_FUNC_FIRE1] == 1);
    bot.now = 40.70f;
    memset(bot.keys, 0, sizeof(bot.keys));
    Bot_MotsFireWeapon(&self, &enemy, JKBM_CROSSBOW, &dummy, 1.0f, 2.0f);
    assert(mots.crossbowCharging == 0 && bot.keys[INPUT_FUNC_FIRE1] == 0);

    /* 2f. Seeker Rail (137, ammo 91) & Manual Sequencer (138) remote plant/detonate + Flash Bomb */
    GiveItem(&self, JKBM_SEEKER, 1.0f);
    GiveItem(&self, JKBM_SEEKRAILS, 5.0f);
    assert(Bot_MotsHasWeapon(&self, JKBM_SEEKER) == 1);

    GiveItem(&self, JKBM_MANSEQ, 1.0f);
    GiveItem(&self, JKBM_SEQCHARGE, 5.0f);
    self.actorParams.pPlayer->curWeaponID = JKBM_MANSEQ;
    Bot_MotsRecordRemoteMine((rdVector3){{0, 2.0f, 0}});
    /* Self too close (<= 0.75u) -> NEVER detonate! */
    self.position = (rdVector3){{0, 1.50f, 0}};
    enemy.position = (rdVector3){{0, 2.10f, 0}};
    assert(Bot_MotsShouldDetonateRemote(&self) == 0);
    /* Self safe (> 0.75u) & enemy inside <= 0.60u -> detonate with FIRE2 (mode 1)! */
    self.position = (rdVector3){{0, 0.0f, 0}};
    assert(Bot_MotsShouldDetonateRemote(&self) == 1);
    memset(bot.keys, 0, sizeof(bot.keys));
    assert(Bot_MotsOrdnanceTick(&self, &enemy) == 1);
    assert(bot.keys[INPUT_FUNC_FIRE2] == 1 && mots.numRemoteMines == 0);

    /* Incoming +flashbomb2: Scout NEVER casts Seeing (turns head away instead!),
       whereas non-Scout Jedi with Seeing casts Seeing (23) with 8.5s backoff! */
    GiveItem(&self, SITHBIN_F_SEEING, 4.0f);
    GiveItem(&self, SITHBIN_FORCEMANA, 150.0f);
    things[3].type = SITH_THING_WEAPON;
    things[3].pTemplate = &tplFlash2;
    things[3].position = (rdVector3){{0, 1.5f, 0}};
    self.playerInfo->personality = JKBM_PERS_SCOUT;
    memset(bot.keys, 0, sizeof(bot.keys));
    assert(Bot_MotsOrdnanceTick(&self, &enemy) == 1);
    assert(bot.forceBin == -1 && mots.flashLookAwayUntil > bot.now);
    self.playerInfo->personality = JKBM_PERS_JEDI;
    self.orient.lvec = (rdVector3){{0, 1, 0}};
    self.orient.rvec = (rdVector3){{1, 0, 0}};
    memset(bot.keys, 0, sizeof(bot.keys));
    Bot_MotsOrdnanceTick(&self, &enemy);
    assert(bot.forceBin == SITHBIN_F_SEEING);
    memset(&things[3], 0, sizeof(things[3]));
    puts("PASS [2/6] MotS Carbonite freeze->shatter, Scope FIRE2==0, Conc <1.15u beam, BlasTech/Bow charge & Ordnance");
}}

/* ------------------------------------------------------------------------- */
/* Suite 3: Neutral Force Planner, 0.38..0.44s Hold-To-Target, & Bubbles     */
/* ------------------------------------------------------------------------- */
static void TestMotsForceAndHoldState(void)
{{
    /* 3a. Ranked Jedi (0..8) & Personalities (maxRank=7) legality */
    for (int r = 0; r <= 8; r++) {{
        for (uint32_t seed = 0; seed < 16; seed++) {{
            jkBotMotsLoadout out;
            assert(jkBotMots_PlanLoadout(r, JKBM_FLAG_RANKED_JEDI, JKBM_PERS_AUTO, 0, seed * 4u, &out) == 1);
            assert(jkBotMots_LoadoutLegal(&out) == 1);
            assert(out.spent + out.unspent == r * 3);
            assert(out.stars[JKBM_F_FARSIGHT] == 0);
        }}
        jkBotMotsLoadout sab;
        assert(jkBotMots_PlanLoadout(r, JKBM_FLAG_RANKED_JEDI | JKBM_FLAG_SABERS, 0, 1, 0, &sab) == 1);
        assert(sab.archetype == JKBM_ARCH_DUELIST && jkBotMots_LoadoutLegal(&sab) == 1);
    }}
    jkBotMotsLoadout bh, sc, so, pj;
    assert(jkBotMots_PlanLoadout(8, 0, JKBM_PERS_BOUNTY, 0, 0, &bh) && bh.rank == 7 && bh.defense == 3 && bh.stars[38] == 3);
    assert(jkBotMots_PlanLoadout(8, 0, JKBM_PERS_SCOUT, 0, 0, &sc) && sc.rank == 7 && sc.defense == 2 && sc.stars[23] == 4 && sc.stars[26] == 2);
    assert(jkBotMots_PlanLoadout(8, 0, JKBM_PERS_SOLDIER, 0, 0, &so) && so.rank == 7 && so.defense == 4);
    assert(jkBotMots_PlanLoadout(8, 0, JKBM_PERS_JEDI, 0, 0, &pj) && pj.rank == 7 && pj.spent <= 21);

    /* 3b. Hold-To-Target 0.38s..0.44s state machine on all 5 hold powers (38, 24, 31, 27, 39) */
    SithWorld w; SithSector sec; SithThing things[4]={{0}}, self, enemy; SithPlayer own, ep;
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    GiveItem(&self, SITHBIN_FORCEMANA, 400.0f);
    enemy.position = (rdVector3){{0, 0.95f, 0}};

    SithCogSymbol victimSym = {{"victim", {{COG_TYPE_INT, {{-1}}, {{0.0f}}}}}};
    SithCogSymbolTable symTab = {{&victimSym, 1, 1}};
    sithCog holdCog = {{&symTab}};

    const int holdPowers[5] = {{JKBM_F_PUSH, JKBM_F_PULL, JKBM_F_GRIP, JKBM_F_BLINDING, JKBM_F_CHAINLIGHT}};
    for (int i = 0; i < 5; i++) {{
        int bin = holdPowers[i];
        GiveItem(&self, bin, 4.0f);
        stubInvTypes[bin].cog = &holdCog;
        self.actorParams.pPlayer->curPower = bin;
        bot.now = 50.0f;
        bot.nextForce = 0.0f;
        bot.forceBin = -1;
        victimSym.val.data[0] = (int)enemy.idx; /* Even if victim is already locked early... */
        assert(Bot_RequestForce(&self, bin, 0.40f, 1) == 1);
        int key = Bot_PowerKey(bin);
        assert(key >= INPUT_FUNC_ACTIVATE0);

        /* At +0.20s (< 0.38s JKBM_HOLD_MIN): MUST STILL HOLD KEY! */
        bot.now = 50.20f;
        memset(bot.keys, 0, sizeof(bot.keys));
        CallForceControl(&self, &enemy, 1.0f);
        assert(bot.keys[key] == 1 && bot.forceBin == bin);

        /* At +0.39s (>= 0.38s JKBM_HOLD_MIN) with victim locked: MUST RELEASE KEY! */
        bot.now = 50.39f;
        memset(bot.keys, 0, sizeof(bot.keys));
        CallForceControl(&self, &enemy, 1.0f);
        assert(bot.keys[key] == 0 && bot.forceBin == -1);
    }}

    /* 3c. Force Bubble (<= 1.02 JKU) suppression for self & targeted powers */
    SithThing bubbleSrc = {{0}};
    bubbleSrc.type = SITH_THING_ITEM;
    bubbleSrc.jkFlags = JKFLAG_100;
    bubbleSrc.position = (rdVector3){{0.50f, 0.0f, 0.0f}};
    jkPlayer_aBubbleInfo[0] = (jkBubbleInfo){{&bubbleSrc, 1.0f}};
    assert(Bot_MotsInForceBubble(&self) == 1);
    assert(Bot_ForceReady(&self, SITHBIN_F_SEEING, 20.0f) == 0);
    assert(Bot_ForceReady(&self, JKBM_F_PUSH, 20.0f) == 0);

    /* Move bubble onto enemy (> 1.02 JKU away from self): self buffs work, targeted Force on enemy blocked! */
    enemy.position = (rdVector3){{0, 1.55f, 0}};
    bubbleSrc.position = enemy.position;
    GiveItem(&self, SITHBIN_F_SEEING, 2.0f);
    assert(Bot_MotsInForceBubble(&self) == 0 && Bot_MotsInForceBubble(&enemy) == 1);
    assert(Bot_ForceReady(&self, SITHBIN_F_SEEING, 20.0f) == 1);
    assert(Bot_HostileForceSafe(&self, &enemy, JKBM_F_PUSH) == 0);
    memset(jkPlayer_aBubbleInfo, 0, sizeof(jkPlayer_aBubbleInfo));

    /* 3d. Neutral Force Surge (64) allows free casts at 0 mana; 65 does NOT block Absorb;
           Saber Throw (37) requires 131 & inv[89]==0; Far Sight (35) hard-blocked & cancelled! */
    self.actorParams.pPlayer->aItems[SITHBIN_FORCEMANA].amount = 0.0f;
    GiveItem(&self, SITHBIN_S_DARK, 1.0f);
    GiveItem(&self, SITHBIN_S_LIGHT, 1.0f);
    GiveItem(&self, SITHBIN_F_ABSORB, 2.0f);
    assert(Bot_AbsorbDown(&self) == 0); /* S_DARK==1 active */
    self.actorParams.pPlayer->aItems[SITHBIN_S_DARK].amount = 0.0f;
    assert(Bot_AbsorbDown(&self) == 1); /* S_LIGHT==1 ignored in MotS! */
    self.actorParams.pPlayer->aItems[SITHBIN_S_DARK].amount = 1.0f;
    assert(Bot_ForceReady(&self, JKBM_F_CHAINLIGHT, 100.0f) == 1); /* Free cast via neutral Surge 64! */

    GiveItem(&self, JKBM_F_SABERTHROW, 3.0f);
    self.actorParams.pPlayer->curWeaponID = JKBM_BRYAR;
    assert(Bot_ForceReady(&self, JKBM_F_SABERTHROW, 60.0f) == 0); /* Not holding 131 */
    self.actorParams.pPlayer->curWeaponID = JKBM_SABER;
    assert(Bot_ForceReady(&self, JKBM_F_SABERTHROW, 60.0f) == 1);
    GiveItem(&self, JKBM_DRAWINGSABER, 1.0f);
    assert(Bot_ForceReady(&self, JKBM_F_SABERTHROW, 60.0f) == 0); /* Saber already thrown! */
    self.actorParams.pPlayer->aItems[JKBM_DRAWINGSABER].amount = 0.0f;

    GiveItem(&self, JKBM_F_FARSIGHT, 4.0f);
    assert(Bot_ForceReady(&self, JKBM_F_FARSIGHT, 50.0f) == 0);
    self.actorParams.pPlayer->aItems[JKBM_F_FARSIGHT].state |= SITHINVENTORY_ITEM_ACTIVATED;
    self.actorParams.pPlayer->curPower = JKBM_F_FARSIGHT;
    memset(bot.keys, 0, sizeof(bot.keys));
    assert(Bot_MotsForceCombat(&self, &enemy, 1.0f) == 1);
    assert(bot.keys[INPUT_FUNC_NEXTSKILL] == 1);
    puts("PASS [3/6] MotS neutral Force planner, 0.38..0.44s hold-to-target state machine, bubbles, Surge 64 & Far Sight block");
}}

/* ------------------------------------------------------------------------- */
/* Suite 4: 4 Personalities, Mode/Flags Matrix, & models.dat Validation      */
/* ------------------------------------------------------------------------- */
static void TestPersonalitiesModesAndSkins(void)
{{
    assert(jkBotMots_ParsePersonality(NULL) == JKBM_PERS_AUTO);
    assert(jkBotMots_ParsePersonality("auto") == JKBM_PERS_AUTO);
    assert(jkBotMots_ParsePersonality("jedi") == JKBM_PERS_JEDI && jkBotMots_ParsePersonality("1") == JKBM_PERS_JEDI);
    assert(jkBotMots_ParsePersonality("bounty") == JKBM_PERS_BOUNTY &&
           jkBotMots_ParsePersonality("bounty_hunter") == JKBM_PERS_BOUNTY &&
           jkBotMots_ParsePersonality("bounty-hunter") == JKBM_PERS_BOUNTY &&
           jkBotMots_ParsePersonality("bh") == JKBM_PERS_BOUNTY &&
           jkBotMots_ParsePersonality("2") == JKBM_PERS_BOUNTY);
    assert(jkBotMots_ParsePersonality("scout") == JKBM_PERS_SCOUT && jkBotMots_ParsePersonality("3") == JKBM_PERS_SCOUT);
    assert(jkBotMots_ParsePersonality("soldier") == JKBM_PERS_SOLDIER && jkBotMots_ParsePersonality("4") == JKBM_PERS_SOLDIER);
    assert(jkBotMots_ParsePersonality("sith_lord") == -1);

    int rk = -1, sb = -1;
    assert(jkBotMots_ParseMode("ff-guns", 1, &rk, &sb) == JKBM_MODE_FF_GUNS && rk == 8 && sb == 0);
    assert(jkBotMots_ParseMode("ff-sabers", 1, &rk, &sb) == JKBM_MODE_FF_SABERS && rk == 8 && sb == 1);
    assert(jkBotMots_ParseMode("nf-guns", 1, &rk, &sb) == JKBM_MODE_NF_GUNS && rk == 0 && sb == 0);
    assert(jkBotMots_ParseMode("nf-sabers", 1, &rk, &sb) == JKBM_MODE_NF_SABERS && rk == 0 && sb == 1);
    assert(jkBotMots_ParseMode("personalities", 1, &rk, &sb) == JKBM_MODE_PERSONALITIES && rk == 7 && sb == 0);
    assert(jkBotMots_ParseMode("ktfy", 1, &rk, &sb) == JKBM_MODE_KTFY && rk == 8 && sb == 0);

    assert(jkBotMots_HostModeFlags(JKBM_MODE_FF_GUNS, 0, 0) == JKBM_FLAG_RANKED_JEDI);
    assert(jkBotMots_HostModeFlags(JKBM_MODE_FF_SABERS, 0, 0) == (JKBM_FLAG_RANKED_JEDI | JKBM_FLAG_SABERS));
    assert(jkBotMots_HostModeFlags(JKBM_MODE_FF_GUNS, 0, JKBM_EPISODE_SABER) == (JKBM_FLAG_RANKED_JEDI | JKBM_FLAG_SABERS));
    assert(jkBotMots_HostModeFlags(JKBM_MODE_PERSONALITIES, 0, 0) == 0);
    assert(jkBotMots_HostModeFlags(JKBM_MODE_KTFY, 0, JKBM_EPISODE_KTFY) == JKBM_FLAG_RANKED_JEDI);
    assert(jkBotMots_HostModeFlags(JKBM_MODE_KTFY, JKBM_PERS_SCOUT, JKBM_EPISODE_KTFY) == 0);

    /* models.dat validation & substitution */
    int nModels = 0;
    const jkBotMotsModel *models = jkBotMots_Models(&nModels);
    assert(nModels == 55);
    char m[32], s[32];
    strcpy(m, "kyMJ.3do"); strcpy(s, "mj.snd");
    jkBotMots_ApplySkin(m, sizeof(m), s, sizeof(s), JKBM_PERS_JEDI, 0, 0);
    assert(!strcmp(m, "kyMJ.3do") && !strcmp(s, "mj.snd"));

    /* JK1-only or wrong-class skin substituted to valid class skin */
    for (int cls = 1; cls <= 4; cls++) {{
        strcpy(m, "kyJ2.3do"); strcpy(s, "kyfemale.snd");
        jkBotMots_ApplySkin(m, sizeof(m), s, sizeof(s), cls, 0, 0);
        int idx = jkBotMots_ModelIndex(m);
        assert(idx >= 0 && models[idx].cls == cls && jkBotMots_SoundKnown(s));
    }}
    /* Team mode selects class 0 skin */
    strcpy(m, "kyMJ.3do"); strcpy(s, "mj.snd");
    jkBotMots_ApplySkin(m, sizeof(m), s, sizeof(s), JKBM_PERS_JEDI, 1, 1);
    int tidx = jkBotMots_ModelIndex(m);
    assert(tidx >= 36 && tidx <= 54 && models[tidx].cls == 0);

    jkBotMotsProfile p1 = Bot_MotsPersonalityProfile(1);
    jkBotMotsProfile p2 = Bot_MotsPersonalityProfile(2);
    jkBotMotsProfile p3 = Bot_MotsPersonalityProfile(3);
    jkBotMotsProfile p4 = Bot_MotsPersonalityProfile(4);
    assert(p1.rusher && p2.ambusher && p3.sniper && p3.trapper && p4.anchor);
    puts("PASS [4/6] MotS 4 Personality classes, mode/MultiModeFlags matrix & 55-entry models.dat validation");
}}

/* ------------------------------------------------------------------------- */
/* Suite 5: KTFY 30s Lockout, Fool Survival Circuit, & Friendly/Unfriendly   */
/* ------------------------------------------------------------------------- */
static void TestKtfyObjectiveAndTeams(void)
{{
    SithWorld w; SithSector sec, wetSec={{0}}, pitSec={{0}};
    SithThing things[8]={{0}}, self, enemy, third; SithPlayer own, ep, tp;
    ResetHarness(&w, &sec, things, 8, &self, &own, &enemy, &ep);
    wetSec.flags = SITH_SECTOR_UNDERWATER;
    pitSec.flags = SITH_SECTOR_FALLDEATH;

    rdModel3 ysMdl = {{"ys.3do"}};
    things[4].type = SITH_THING_ITEM;
    strcpy(things[4].aName, "ctf_redflag");
    things[4].renderData.model3 = &ysMdl;
    things[4].position = (rdVector3){{5.0f, 5.0f, 0.0f}};
    things[4].sector = &sec;

    Bot_MotsBindKtfy();
    assert(nav.ktfy == 1 && nav.ktfyThing == 4);

    /* 5a. 30.0s startup lockout phases */
    nav.objective = BOT_OBJECTIVE_NONE;
    sithTime_g_secGameTime = 12.0f; /* < 27.5s: farm gear, do NOT rush pedestal */
    Bot_MotsKtfyUpdateObjective(&self, NULL);
    assert(nav.ktfyPhase == JKBM_KTFY_FARM && nav.objective == BOT_OBJECTIVE_NONE);

    sithTime_g_secGameTime = 28.5f; /* 27.5..30.0s: converge on pedestal */
    Bot_MotsKtfyUpdateObjective(&self, NULL);
    assert(nav.ktfyPhase == JKBM_KTFY_CONVERGE_HOME && nav.objective == BOT_OBJECTIVE_CAPTURE);

    sithTime_g_secGameTime = 31.0f; /* >= 30.0s: capture unlocked Ysalamiri! */
    nav.objective = BOT_OBJECTIVE_NONE;
    Bot_MotsKtfyUpdateObjective(&self, NULL);
    assert(nav.ktfyPhase == JKBM_KTFY_CAPTURE && nav.objective == BOT_OBJECTIVE_CAPTURE);

    /* 5b. Redundant carrier detection: enemy on Team 1 -> HUNTER INTERCEPT! */
    jkPlayer_playerInfos[1].teamNum = 1;
    Bot_MotsKtfyUpdateObjective(&self, NULL);
    assert(nav.ktfyPhase == JKBM_KTFY_HUNT && nav.objective == BOT_OBJECTIVE_INTERCEPT && nav.objectiveThingPtr == &enemy);
    jkPlayer_playerInfos[1].teamNum = 2;

    /* 5c. Self is Fool (inv[81] > 0): runs dry elevated survival circuit, rejecting water & fall-death! */
    GiveItem(&self, SITHBIN_YSALIMARI, 1.0f);
    strcpy(things[5].aName, "fullshield");
    things[5].type = SITH_THING_ITEM;
    bot.nNodes = 3;
    bot.nodes[0] = (BotNode){{(rdVector3){{0, 2.0f, -0.5f}}, &wetSec, 5, 0.0f}};   /* underwater: MUST REJECT */
    bot.nodes[1] = (BotNode){{(rdVector3){{0, 2.0f, -2.0f}}, &pitSec, 5, 0.0f}};   /* fall-death: MUST REJECT */
    bot.nodes[2] = (BotNode){{(rdVector3){{3.5f, 3.5f, 0.8f}}, &sec, 5, 0.0f}};    /* dry elevated shield: PICK! */
    enemy.position = (rdVector3){{-2.0f, -2.0f, 0.0f}};
    nav.objective = BOT_OBJECTIVE_NONE;
    Bot_MotsKtfyUpdateObjective(&self, NULL);
    assert(nav.ktfyPhase == JKBM_KTFY_FOOL && nav.objective == BOT_OBJECTIVE_RETURN);
    assert(fabsf(nav.objectivePos.x - 3.5f) < 1e-4f && fabsf(nav.objectivePos.z - 0.8f) < 1e-4f);
    self.actorParams.pPlayer->aItems[SITHBIN_YSALIMARI].amount = 0.0f;

    /* 5d. Retail kfy_main.cog Friendly KTFY (0x207: 0x1|0x2|0x4, NO_FF=0x2 ON) vs
           Unfriendly KTFY (0x205: 0x1|0x4, TEAMS=0x1 STILL ON, NO_FF=0x2 OFF!):
           - In Friendly KTFY (0x207), Team 2 hunters do NOT attack fellow hunters,
             only the Team 1 Fool!
           - In Unfriendly KTFY (0x205), ALL players may attack ALL players at all
             times (even before t=30s when carrier == NULL and everyone is team 0)! */
    memset(&third, 0, sizeof(third)); memset(&tp, 0, sizeof(tp));
    third.type = SITH_THING_PLAYER; third.idx = 2; third.sector = &sec; third.actorParams.health = 100.0f;
    tp.flags = 1; tp.playerNetId = 3; tp.teamNum = 2; tp.pLocalPlayer = &third;
    jkPlayer_playerInfos[2] = tp;
    third.actorParams.pPlayer = &jkPlayer_playerInfos[2];
    jkPlayer_maxPlayers = 3;

    sithNet_MultiModeFlags = 0x207; /* Friendly KTFY (kfy_main.cog SetMultiModeFlags(0x7)) */
    jkPlayer_playerInfos[0].teamNum = 2; /* self = hunter */
    jkPlayer_playerInfos[1].teamNum = 1; /* slot 1 = Fool */
    jkPlayer_playerInfos[2].teamNum = 2; /* slot 2 = fellow hunter */
    assert(Bot_EnemyAllowed(&self, 1) == 1);     /* May attack Fool! */
    assert(Bot_EnemyAllowed(&self, 2) == 0);     /* Must NOT attack fellow hunter! */
    assert(Bot_ProtectedPlayer(&self, 2) == 1);  /* Fellow hunter protected from splash/ChainLight! */

    sithNet_MultiModeFlags = 0x205; /* Unfriendly KTFY (0x1 TEAMS still set, 0x2 cleared!) */
    jkPlayer_playerInfos[0].teamNum = 0;
    jkPlayer_playerInfos[1].teamNum = 0; /* Pre-30s: nobody carries Ysalamiri yet! */
    jkPlayer_playerInfos[2].teamNum = 0;
    assert(Bot_MotsKtfyCarrier() == NULL);
    assert(Bot_EnemyAllowed(&self, 1) == 1);     /* Unfriendly FFA combat works pre-30s! */
    assert(Bot_EnemyAllowed(&self, 2) == 1);
    puts("PASS [5/6] KTFY 30s startup lockout, redundant carrier detection, Fool dry circuit & Friendly/Unfriendly rules");
}}

/* ------------------------------------------------------------------------- */
/* Suite 6: 100% JK1 (Main_bMotsCompat == 0) Non-Regression Parity           */
/* ------------------------------------------------------------------------- */
static void TestJk1Parity(void)
{{
    SithWorld w; SithSector sec; SithThing things[4]={{0}}, self, enemy; SithPlayer own, ep;
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 0;

    /* JK1 weapon select 1..10 -> SELECT1+0..9; 121..140 rejected */
    for (int wbin = 1; wbin <= 10; wbin++) {{
        memset(bot.keys, 0, sizeof(bot.keys));
        memset(bot.previous, 0, sizeof(bot.previous));
        assert(Bot_RequestWeaponSelect(&self, wbin) == 1);
        assert(bot.keys[INPUT_FUNC_SELECT1 + wbin - 1] == 1);
        assert(Bot_CanonicalWeaponSlot(wbin) == wbin);
    }}
    assert(Bot_RequestWeaponSelect(&self, 131) == 0);

    /* JK1 rejects MotS-only modes */
    int rk = 0, sb = 0;
    assert(jkBotMots_ParseMode("personalities", 0, &rk, &sb) == -1);
    assert(jkBotMots_ParseMode("ktfy", 0, &rk, &sb) == -1);

    /* JK1 Force rules: Throw (30) & Lightning (32) allowed; S_LIGHT blocks Absorb;
       Blinding releases on victim lock WITHOUT MotS 0.38s wait; Force bubbles inert! */
    SithCogSymbol victimSym = {{"victim", {{COG_TYPE_INT, {{(int)enemy.idx}}, {{0.0f}}}}}};
    SithCogSymbolTable symTab = {{&victimSym, 1, 1}};
    sithCog holdCog = {{&symTab}};
    stubInvTypes[SITHBIN_F_THROW].cog = &holdCog;

    GiveItem(&self, SITHBIN_FORCEMANA, 400.0f);
    GiveItem(&self, SITHBIN_F_THROW, 3.0f);
    GiveItem(&self, SITHBIN_F_LIGHTNING, 3.0f);
    GiveItem(&self, SITHBIN_F_ABSORB, 3.0f);
    assert(Bot_ForceReady(&self, SITHBIN_F_THROW, 50.0f) == 1);
    assert(Bot_ForceReady(&self, SITHBIN_F_LIGHTNING, 30.0f) == 1);
    assert(Bot_ForceReady(&self, SITHBIN_F_PUSH, 20.0f) == 0); /* MotS >34 bins rejected in JK1! */
    assert(Bot_AbsorbDown(&self) == 1);
    GiveItem(&self, SITHBIN_S_LIGHT, 1.0f);
    assert(Bot_AbsorbDown(&self) == 0); /* S_LIGHT blocks Absorb in JK1! */
    self.actorParams.pPlayer->aItems[SITHBIN_S_LIGHT].amount = 0.0f;

    SithThing bubbleSrc = {{0}};
    bubbleSrc.type = SITH_THING_ITEM;
    bubbleSrc.jkFlags = JKFLAG_100;
    jkPlayer_aBubbleInfo[0] = (jkBubbleInfo){{&bubbleSrc, 4.0f}};
    assert(Bot_MotsInForceBubble(&self) == 0);

    GiveItem(&self, SITHBIN_F_BLINDING, 3.0f);
    stubInvTypes[SITHBIN_F_BLINDING].cog = &holdCog;
    enemy.position = (rdVector3){{0, 1.2f, 0}};
    bot.now = 60.0f;
    assert(Bot_RequestForce(&self, SITHBIN_F_BLINDING, 0.46f, 1) == 1);
    bot.now = 60.12f; /* < 0.38s: in JK1 competitive Blinding releases immediately once victim locks! */
    memset(bot.keys, 0, sizeof(bot.keys));
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin == -1);
    puts("PASS [6/7] JK1 (Main_bMotsCompat == 0) 100% non-regression parity with v155");
}}

/* ------------------------------------------------------------------------- */
/* Suite 7: Live Bugs A-D & 20-Map Audit Regressions (#302, #308, #314)      */
/* ------------------------------------------------------------------------- */
static void TestBugsAtoDAnd20MapFixes(void)
{{
    SithWorld w; SithSector sec; SithThing things[4]={{0}}, self, enemy; SithPlayer own, ep;
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);

    /* 7a. Bug A: Both 1-based (1..20) and 0-based (0..19) SelectWeaponPrior
           map identically to SELECT1..SELECT0 in both MotS and JK1! */
    static const struct {{ int bin; int key; }} motsExpected[] = {{
        {{JKBM_FISTS, INPUT_FUNC_SELECT1}},
        {{JKBM_BRYAR, INPUT_FUNC_SELECT2}}, {{JKBM_BLASTECH, INPUT_FUNC_SELECT2}},
        {{JKBM_STRIFLE, INPUT_FUNC_SELECT3}}, {{JKBM_SCOPE, INPUT_FUNC_SELECT3}},
        {{JKBM_THERMAL, INPUT_FUNC_SELECT4}}, {{JKBM_FLASH, INPUT_FUNC_SELECT4}},
        {{JKBM_CROSSBOW, INPUT_FUNC_SELECT5}},
        {{JKBM_REPEATER, INPUT_FUNC_SELECT6}}, {{JKBM_EWEB, INPUT_FUNC_SELECT0}},
        {{JKBM_RAIL, INPUT_FUNC_SELECT7}}, {{JKBM_SEEKER, INPUT_FUNC_SELECT7}},
        {{JKBM_SEQCHARGE, INPUT_FUNC_SELECT8}}, {{JKBM_MANSEQ, INPUT_FUNC_SELECT8}},
        {{JKBM_CONC, INPUT_FUNC_SELECT9}}, {{JKBM_SABER, INPUT_FUNC_SELECT1}},
        {{JKBM_CARBONITE, INPUT_FUNC_SELECT0}}
    }};
    GiveItem(&self, JKBM_STRIFLE, 1.0f);
    for (int zb = 0; zb <= 1; zb++) {{
        stubZeroBasedPrior = zb;
        Main_bMotsCompat = 1;
        for (unsigned i = 0; i < sizeof(motsExpected)/sizeof(motsExpected[0]); i++) {{
            self.actorParams.pPlayer->curWeaponID = 0;
            memset(bot.keys, 0, sizeof(bot.keys));
            memset(bot.previous, 0, sizeof(bot.previous));
            assert(Bot_RequestWeaponSelect(&self, motsExpected[i].bin) == 1);
            assert(bot.keys[motsExpected[i].key] == 1);
        }}
        Main_bMotsCompat = 0;
        for (int jb = 1; jb <= 10; jb++) {{
            memset(bot.keys, 0, sizeof(bot.keys));
            memset(bot.previous, 0, sizeof(bot.previous));
            assert(Bot_RequestWeaponSelect(&self, jb) == 1);
            assert(bot.keys[INPUT_FUNC_SELECT1 + jb - 1] == 1);
        }}
    }}
    stubZeroBasedPrior = 0;

    /* 7b. Bug A live Match B: Boba (Bounty Hunter) out of energy at dist=2.6u
           MUST select Carbonite (140, SELECT0) instead of sticking on Fists (121),
           and keep Carbonite via hysteresis at dist=1.65u! */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    self.actorParams.pPlayer->personality = JKBM_PERS_BOUNTY;
    self.actorParams.pPlayer->curWeaponID = JKBM_FISTS;
    GiveItem(&self, JKBM_FISTS, 1.0f);
    GiveItem(&self, JKBM_STRIFLE, 1.0f);
    GiveItem(&self, JKBM_ENERGY, 0.0f); /* Out of energy! */
    GiveItem(&self, JKBM_CARBONITE, 1.0f);
    GiveItem(&self, JKBM_CARBPELLETS, 10.0f);
    enemy.position = (rdVector3){{0.0f, 2.6f, 0.0f}};
    bot.targetSlot = 1;
    bot.now = 10.0f; bot.nextSelect = 0.0f;
    Bot_MotsSelectWeapon(&self, 2.6f);
    assert(mots.wantWeapon == JKBM_CARBONITE);
    assert(bot.keys[INPUT_FUNC_SELECT0] == 1);
    assert(bot.keys[INPUT_FUNC_SELECT1] == 0);
    /* Once Carbonite mounts, stepping to 1.65u keeps Carbonite equipped (hysteresis)! */
    self.actorParams.pPlayer->curWeaponID = JKBM_CARBONITE;
    mots.wantWeapon = 0;
    enemy.position = (rdVector3){{0.0f, 1.65f, 0.0f}};
    memset(bot.keys, 0, sizeof(bot.keys));
    bot.now = 12.0f; bot.nextSelect = 0.0f;
    Bot_MotsSelectWeapon(&self, 1.65f);
    assert(mots.wantWeapon == 0);
    assert(bot.keys[INPUT_FUNC_SELECT1] == 0);

    /* Commando (Soldier) out of energy/power with Rail (127, 9 charges) + empty Seeker (137, 0 ammo):
       must select Rail without 0.30s mid-putaway double-tap AND keep Rail across LOS breaks / kiting! */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    self.actorParams.pPlayer->personality = JKBM_PERS_SOLDIER;
    self.actorParams.pPlayer->curWeaponID = JKBM_FISTS;
    GiveItem(&self, JKBM_FISTS, 1.0f);
    GiveItem(&self, JKBM_RAIL, 1.0f);
    GiveItem(&self, JKBM_RAILCHARGES, 9.0f);
    GiveItem(&self, JKBM_SEEKER, 1.0f);
    GiveItem(&self, JKBM_SEEKRAILS, 0.0f);
    enemy.position = (rdVector3){{0.0f, 3.0f, 0.0f}};
    bot.targetSlot = 1;
    bot.now = 20.0f; bot.nextSelect = 0.0f;
    Bot_MotsSelectWeapon(&self, 3.0f);
    assert(mots.wantWeapon == JKBM_RAIL);
    assert(bot.keys[INPUT_FUNC_SELECT7] == 1);
    assert(bot.nextSelect >= bot.now + 0.75f); /* Full stow+mount window, no premature 0.30s retap! */
    self.actorParams.pPlayer->curWeaponID = JKBM_RAIL;
    mots.wantWeapon = 0;
    stubHasLOS = 0; /* Target ducked behind pillar */
    memset(bot.keys, 0, sizeof(bot.keys));
    bot.now = 22.0f; bot.nextSelect = 0.0f;
    Bot_MotsSelectWeapon(&self, 2.0f);
    assert(bot.keys[INPUT_FUNC_SELECT1] == 0); /* Keeps Rail (HEAVY_HOLD), never swaps to Fists! */
    stubHasLOS = 1;
    enemy.position = (rdVector3){{0.0f, 0.55f, 0.0f}}; /* Close range while kiting with no other gun */
    memset(bot.keys, 0, sizeof(bot.keys));
    bot.now = 24.0f; bot.nextSelect = 0.0f;
    Bot_MotsSelectWeapon(&self, 0.55f);
    assert(bot.keys[INPUT_FUNC_SELECT1] == 0); /* Still keeps Rail > Fists above 0.35u! */

    /* 7c. Bug B: Pre-discovery Jedi bootModel does NOT overwrite Main_botModel
           for Bounty Hunter (kyH4.3do), Scout (kyA10.3do), or Soldier (kyA11.3do)! */
    static const struct {{ int pers; const char *skin; }} specialists[] = {{
        {{JKBM_PERS_BOUNTY, "kyH4.3do"}},
        {{JKBM_PERS_SCOUT,  "kyA10.3do"}},
        {{JKBM_PERS_SOLDIER,"kyA11.3do"}}
    }};
    for (unsigned i = 0; i < sizeof(specialists)/sizeof(specialists[0]); i++) {{
        char mainModel[32], mainSound[32], bootModel[32], bootSound[32], playerModel[32], playerSound[32];
        stdString_SafeStrCopy(mainModel, specialists[i].skin, sizeof(mainModel));
        stdString_SafeStrCopy(mainSound, "ky.snd", sizeof(mainSound));
        stdString_SafeStrCopy(bootModel, mainModel, sizeof(bootModel));
        stdString_SafeStrCopy(bootSound, mainSound, sizeof(bootSound));
        /* Main_StartupBot pre-discovery Jedi pass mutates bootModel, leaving mainModel intact: */
        jkBotMots_ApplySkin(bootModel, sizeof(bootModel), bootSound, sizeof(bootSound), JKBM_PERS_JEDI, 0, 0);
        assert(strcmp(mainModel, specialists[i].skin) == 0);
        /* jkGuiMultiplayer_BotCharacter restores mainModel before Personalities ApplySkin: */
        stdString_SafeStrCopy(playerModel, mainModel, sizeof(playerModel));
        stdString_SafeStrCopy(playerSound, mainSound, sizeof(playerSound));
        jkBotMots_ApplySkin(playerModel, sizeof(playerModel), playerSound, sizeof(playerSound),
                            specialists[i].pers, 0, 0);
        assert(jkBotMots_NameEq(playerModel, specialists[i].skin));
        int midx = jkBotMots_ModelIndex(playerModel);
        assert(midx >= 0 && jkBotMots_Models(NULL)[midx].cls == specialists[i].pers);
    }}

    /* 7d. Bug C/D & 20-Map: battery + stbp pickups & upward USETHRUST column + sky-cap detection! */
    jkBotMotsPickup pBat = Bot_MotsClassifyPickup("battery");
    assert(pBat.kind == JKBM_PK_AMMO && pBat.bin == JKBM_BATTERY && fabsf(pBat.cap - 200.0f) < 0.01f);
    assert(Bot_MotsClassifyPickup("battery.3do").bin == JKBM_BATTERY);
    jkBotMotsPickup pStbp = Bot_MotsClassifyPickup("stbp");
    assert(pStbp.kind == JKBM_PK_WEAPON && pStbp.bin == JKBM_STRIFLE && pStbp.ammo == JKBM_ENERGY);
    assert(Bot_MotsClassifyPickup("stpack.3do").bin == JKBM_STRIFLE);

    SithSector thrustSec = {{SITH_SECTOR_USETHRUST, 122, {{0,0,0.5f}}, {{0,0,5.0f}}, 0, NULL}};
    SithSector skyCapSec = {{0, 124, {{0,0,2.0f}}, {{0,0,0.0f}}, 0, NULL}};
    SithSector *foundThrust = NULL;
    self.attach_flags = 0;
    self.sector = &thrustSec;
    self.position = (rdVector3){{0, 0, 0.8f}};
    assert(Bot_InUpwardThrustColumn(&self, &foundThrust) == 1 && foundThrust == &thrustSec);
    /* Sky-cap cup (mdm02 Sec 124 at z=2.033 above Sec 122): still detected! */
    self.sector = &skyCapSec;
    self.position = (rdVector3){{0, 0, 2.03f}};
    stubSectorAtOverride = &thrustSec;
    foundThrust = NULL;
    assert(Bot_InUpwardThrustColumn(&self, &foundThrust) == 1 && foundThrust == &thrustSec);
    /* Grounded actor is NOT in airborne thrust column: */
    self.attach_flags = SITH_ATTACH_SURFACE;
    assert(Bot_InUpwardThrustColumn(&self, NULL) == 0);
    stubSectorAtOverride = NULL;
    puts("PASS [7/8] Bugs A-D & 20-map MotS fixes (0/1-based prior, Carbonite/Rail hold, specialist skins, pickups & airlifts)");
}}

/* ------------------------------------------------------------------------- */
/* Suite 8: Pass-3 Scout Seeing Hard Ban, Meta Loadouts & Anti-Absorb (#323) */
/* ------------------------------------------------------------------------- */
static void TestPass3MetaScoutSeeingAndAntiAbsorb(void)
{{
    /* 8a. Competitive MotS Meta Loadouts (#323):
       - Zero unspent stars at R6 (18*), R7 (21*), R8 (24*) across all 4 FF-guns
         archetypes, both FF-sabers Duelist variants, and both Personality Jedi builds!
       - Core Ranked Jedi builds (juggernaut/bruiser/warlock) & Duelist spend 0* on Seeing!
       - Sabers Duelist spends 0* on Pull (24) (Jedi sabers are 100% unpullable)! */
    for (int r = 6; r <= 8; r++) {{
        for (uint32_t s = 0; s < 8; s++) {{
            jkBotMotsLoadout gunPlan, sabPlan;
            assert(jkBotMots_PlanLoadout(r, JKBM_FLAG_RANKED_JEDI, JKBM_PERS_AUTO, 0, s * 4u, &gunPlan) == 1);
            assert(jkBotMots_LoadoutLegal(&gunPlan) == 1);
            assert(gunPlan.spent == r * 3 && gunPlan.unspent == 0);
            if (gunPlan.archetype != JKBM_ARCH_BULWARK)
                assert(gunPlan.stars[JKBM_F_SEEING] == 0);
            else
                assert(gunPlan.stars[JKBM_F_SEEING] <= 1);
            if (r == 8 && gunPlan.archetype == JKBM_ARCH_JUGGERNAUT) {{
                assert(gunPlan.stars[JKBM_F_PROTECTION] == 4 &&
                       gunPlan.stars[JKBM_F_ABSORB] == 4 &&
                       gunPlan.stars[JKBM_F_CHAINLIGHT] == 4 &&
                       gunPlan.stars[JKBM_F_SPEED] == 4);
            }}

            assert(jkBotMots_PlanLoadout(r, JKBM_FLAG_RANKED_JEDI | JKBM_FLAG_SABERS, JKBM_PERS_AUTO, 1, s * 4u, &sabPlan) == 1);
            assert(jkBotMots_LoadoutLegal(&sabPlan) == 1);
            assert(sabPlan.spent == r * 3 && sabPlan.unspent == 0);
            assert(sabPlan.stars[JKBM_F_PULL] == 0 && sabPlan.stars[JKBM_F_SEEING] == 0);
        }}
    }}
    for (uint32_t s = 0; s < 4; s++) {{
        jkBotMotsLoadout pj;
        assert(jkBotMots_PlanLoadout(7, 0, JKBM_PERS_JEDI, 0, s * 4u, &pj) == 1);
        assert(jkBotMots_LoadoutLegal(&pj) == 1);
        assert(pj.spent == 21 && pj.unspent == 0 && pj.stars[JKBM_F_SEEING] <= 1);
    }}

    /* 8b. Scout (personality == 3) HARD BAN on SITHBIN_F_SEEING (23):
       0 Seeing casts across 500 ticks even with Seeing 4, 350 mana, blinded, or
       cloaked enemy — saves mana for proactive Persuasion 2 (26, 250 mana)! */
    SithWorld w; SithSector sec; SithThing things[4]={{0}}, self, enemy; SithPlayer own, ep;
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    self.actorParams.pPlayer->personality = JKBM_PERS_SCOUT;
    jkPlayer_personality = JKBM_PERS_SCOUT;
    GiveItem(&self, SITHBIN_FORCEMANA, 350.0f);
    GiveItem(&self, SITHBIN_F_SEEING, 4.0f);
    GiveItem(&self, SITHBIN_F_PERSUASION, 2.0f);
    GiveItem(&self, SITHBIN_F_JUMP, 2.0f);
    enemy.position = (rdVector3){{0, 2.5f, 0}};
    enemy.jkFlags = JKFLAG_PERSUASION;
    self.actorParams.flags = SITH_AF_BLIND;
    assert(Bot_ForceReady(&self, SITHBIN_F_SEEING, 30.0f) == 0);
    self.actorParams.flags = 0;

    int persuasionCast = 0;
    for (int step = 0; step < 500; step++) {{
        int prevForceBin = bot.forceBin;
        bot.now = 10.0f + step * 0.05f;
        memset(bot.keys, 0, sizeof(bot.keys));
        CallForceControl(&self, &enemy, 2.0f);
        assert(bot.forceBin != SITHBIN_F_SEEING);
        int seeKey = Bot_PowerKey(SITHBIN_F_SEEING);
        if (seeKey >= 0) assert(bot.keys[seeKey] == 0);
        if (prevForceBin != SITHBIN_F_PERSUASION && bot.forceBin == SITHBIN_F_PERSUASION) {{
            persuasionCast++;
            self.actorParams.pPlayer->aItems[SITHBIN_F_PERSUASION].state |= SITHINVENTORY_ITEM_ACTIVATED;
        }}
    }}
    assert(persuasionCast == 1);

    /* 8c. Non-Scout Jedi reactive Seeing + 8.5s spam-proof backoff & Anti-Absorb Grip gate */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    GiveItem(&self, SITHBIN_FORCEMANA, 400.0f);
    GiveItem(&self, SITHBIN_F_SEEING, 1.0f);
    GiveItem(&self, SITHBIN_F_GRIP, 4.0f);
    enemy.position = (rdVector3){{0, 0.85f, 0}};
    /* Uncloaked enemy + Absorb active: neither Seeing (23) nor Grip (31) may fire! */
    enemy.actorParams.pPlayer->aItems[SITHBIN_F_ABSORB].state = SITHINVENTORY_ITEM_ACTIVATED;
    bot.now = 20.0f; bot.nextForce = 0.0f;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin == -1);

    /* Cloaked enemy (0x20): Jedi casts Seeing ONCE, then 8.5s backoff blocks repeat spam! */
    enemy.jkFlags = JKFLAG_PERSUASION;
    bot.now = 21.0f; bot.nextForce = 0.0f;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin == SITHBIN_F_SEEING);
    bot.forceBin = -1; bot.nextForce = 0.0f;
    /* Even if Seeing failed to activate (e.g. edge of unindexed bubble), 100 frames later is still blocked! */
    for (int f = 1; f <= 100; f++) {{
        bot.now = 21.0f + f * 0.05f; /* up to 26.0s (< 29.5s backoff) */
        bot.nextForce = 0.0f;
        CallForceControl(&self, &enemy, 1.0f);
        assert(bot.forceBin != SITHBIN_F_SEEING);
    }}

    /* 8d. MotS FF-guns spawn weapon priority: BlasTech (132) beats Saber (131) at >= 0.75u! */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    GiveItem(&self, JKBM_SABER, 1.0f);
    GiveItem(&self, JKBM_BLASTECH, 1.0f);
    GiveItem(&self, JKBM_ENERGY, 50.0f);
    self.actorParams.pPlayer->curWeaponID = JKBM_SABER;
    enemy.position = (rdVector3){{0, 1.25f, 0}};
    bot.now = 30.0f; bot.nextSelect = 0.0f;
    Bot_MotsSelectWeapon(&self, 1.25f);
    assert(mots.wantWeapon == JKBM_BLASTECH);
    puts("PASS [8/9] Pass-3 Scout Seeing hard ban, competitive meta loadouts, Seeing backoff, Anti-Absorb & BlasTech priority");
}}

static void TestPass4WbwCtfAndFreezerVerticalGap(void)
{{
    SithWorld w; SithSector sec; SithThing things[4];
    SithThing self, enemy; SithPlayer own, ep;

    /* 9a. WBW MotS CTF flag & key pickup classification */
    Main_bMotsCompat = 1;
    jkBotMotsPickup rf = Bot_MotsClassifyPickup("br_ctf_redflag");
    assert(rf.kind == JKBM_PK_FLAG && rf.bin == 81);
    assert(Bot_MotsClassifyPickup("br_flgr.3do").bin == 81);
    jkBotMotsPickup gf = Bot_MotsClassifyPickup("br_ctf_goldflag");
    assert(gf.kind == JKBM_PK_FLAG && gf.bin == 82);
    assert(Bot_MotsClassifyPickup("br_flgy.3do").bin == 82);
    assert(Bot_MotsClassifyPickup("ctf_goldflag").bin == 82);
    assert(Bot_MotsClassifyPickup("flgy.3do").bin == 82);
    jkBotMotsPickup rk = Bot_MotsClassifyPickup("br_ctf_redkey");
    assert(rk.kind == JKBM_PK_KEY && rk.bin == 83);
    assert(Bot_MotsClassifyPickup("br_r-key.3do").bin == 83);
    assert(Bot_MotsClassifyPickup("ctf_redkey").bin == 83);
    assert(Bot_MotsClassifyPickup("r-key.3do").bin == 83);
    jkBotMotsPickup gk = Bot_MotsClassifyPickup("br_ctf_goldkey");
    assert(gk.kind == JKBM_PK_KEY && gk.bin == 84);
    assert(Bot_MotsClassifyPickup("br_y-key.3do").bin == 84);
    assert(Bot_MotsClassifyPickup("ctf_goldkey").bin == 84);
    assert(Bot_MotsClassifyPickup("y-key.3do").bin == 84);

    /* 9b. Bot_C3ScriptBin WBW colored doors (Main_bMotsCompat == 1 vs 0) */
    Main_bMotsCompat = 1;
    assert(Bot_C3ScriptBin("br_ctf_doorred.cog", 0) == 83);
    assert(Bot_C3ScriptBin("br_ctf_doorgold.cog", 0) == 84);
    assert(Bot_C3ScriptBin("br_c3_sascolored.cog", 1) == 83);
    assert(Bot_C3ScriptBin("br_c3_sascolored.cog", 2) == 84);
    assert(Bot_C3Denied(83, 1, 0.0f, 0) == 1 && Bot_C3Denied(83, 1, 1.0f, 0) == 0);
    BotC3Opening op = {{0, 1.0f, -0.5f, 0.5f, 0.0f, 0.5f}};
    assert(Bot_C3Crosses(&op, (rdVector3){{0.8f, 0.0f, 0.2f}}, (rdVector3){{1.2f, 0.0f, 0.2f}}) == 1);
    Main_bMotsCompat = 0;
    assert(Bot_C3ScriptBin("br_ctf_doorred.cog", 0) == 0);
    assert(Bot_C3ScriptBin("ctf_doorred.cog", 0) == 83);

    /* 9c. Red flag (bin 81) in MotS CTF (nav.ktfy == 0) must NOT trigger Force bubble! */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 1;
    nav.ktfy = 0;
    GiveItem(&self, SITHBIN_YSALIMARI, 1.0f); /* bin 81 = redflag in bridge-ctf-ui */
    assert(Bot_MotsInForceBubble(&self) == 0);
    nav.ktfy = 1;
    assert(Bot_MotsInForceBubble(&self) == 1);
    nav.ktfy = 0;
    GiveItem(&self, SITHBIN_STAT_YSALIMARI, 1.0f); /* bin 68 = real Ysalamiri stat */
    assert(Bot_MotsInForceBubble(&self) == 1);

    /* 9d. Vertical catwalk gap (|dz| = 0.52 > 0.34 at 3D dist = 0.60) AND v158
           anti-saber-stare rule (Bryar 122 beats Saber 131 at 0.60u on flat ground
           so bots shoot in ff-guns; Saber 131 only takes over at true contact < 0.46u)! */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    GiveItem(&self, JKBM_SABER, 1.0f);
    GiveItem(&self, JKBM_BRYAR, 1.0f);
    GiveItem(&self, JKBM_ENERGY, 50.0f);
    self.actorParams.pPlayer->curWeaponID = JKBM_SABER;
    enemy.position = (rdVector3){{0, 0.30f, 0.52f}};
    bot.now = 40.0f; bot.nextSelect = 0.0f;
    Bot_MotsSelectWeapon(&self, 0.60f);
    assert(bot.keys[INPUT_FUNC_SELECT2] == 1 && mots.wantWeapon == JKBM_BRYAR);

    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    GiveItem(&self, JKBM_SABER, 1.0f);
    GiveItem(&self, JKBM_BRYAR, 1.0f);
    GiveItem(&self, JKBM_ENERGY, 50.0f);
    self.actorParams.pPlayer->curWeaponID = JKBM_SABER;
    enemy.position = (rdVector3){{0, 0.60f, 0.0f}};
    bot.now = 42.0f; bot.nextSelect = 0.0f;
    Bot_MotsSelectWeapon(&self, 0.60f);
    assert(bot.keys[INPUT_FUNC_SELECT2] == 1 && mots.wantWeapon == JKBM_BRYAR);

    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    GiveItem(&self, JKBM_SABER, 1.0f);
    GiveItem(&self, JKBM_BRYAR, 1.0f);
    GiveItem(&self, JKBM_ENERGY, 50.0f);
    self.actorParams.pPlayer->curWeaponID = JKBM_BRYAR;
    enemy.position = (rdVector3){{0, 0.36f, 0.0f}};
    bot.now = 44.0f; bot.nextSelect = 0.0f;
    Bot_MotsSelectWeapon(&self, 0.36f);
    assert(bot.keys[INPUT_FUNC_SELECT1] == 1 && mots.wantWeapon == JKBM_SABER);

    /* 9e. Pass-5 > 5.0s flat-ground unarmed breakout (unless target HP < 35 or heavy gun owned) */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Bot_MotsResetState();
    GiveItem(&self, JKBM_SABER, 1.0f);
    GiveItem(&self, JKBM_BRYAR, 1.0f);
    GiveItem(&self, JKBM_ENERGY, 50.0f);
    enemy.actorParams.health = 100.0f;
    things[2].type = SITH_THING_ITEM;
    stdString_SafeStrCopy(things[2].aName, "strifle", sizeof(things[2].aName));
    bot.nNodes = 1; bot.nodes[0].item = 2; bot.nodes[0].avoidUntil = 0.0f;
    bot.now = 1.0f; Bot_MotsUpdateUnarmedTimer(&self, 0);
    bot.now = 4.5f; Bot_MotsUpdateUnarmedTimer(&self, 0);
    assert(Bot_MotsNeedFlatGunBreakout(&self, &enemy) == 0); /* <= 5.0s */
    bot.now = 6.2f; Bot_MotsUpdateUnarmedTimer(&self, 0);
    assert(Bot_MotsNeedFlatGunBreakout(&self, &enemy) == 1); /* > 5.0s & weapon node exists! */
    enemy.actorParams.health = 25.0f;
    assert(Bot_MotsNeedFlatGunBreakout(&self, &enemy) == 0); /* finish low-HP (< 35) target! */
    enemy.actorParams.health = 100.0f;
    GiveItem(&self, JKBM_STRIFLE, 1.0f);
    Bot_MotsUpdateUnarmedTimer(&self, 0);
    assert(Bot_MotsNeedFlatGunBreakout(&self, &enemy) == 0); /* armed with ST Rifle -> 0! */

    puts("PASS [9/10] Pass-4/5 WBW MotS CTF flags/keys/doors, bin-81 bubble guard & freezer breakout");
}}

static void TestV157CustomModSkinPreservation(void)
{{
    char model[32], sound[32];
    stubVfsFiles[0] = "3do\\\\dlil.3do";
    stubVfsFiles[1] = "misc\\\\snd\\\\dlil.snd";
    stubVfsFiles[2] = "3do\\\\t800hy4.3do";
    stubVfsFiles[3] = "misc\\\\snd\\\\t8voice.snd";
    stubVfsFiles[4] = "3do\\\\redmando.3do";
    stubVfsFiles[5] = "misc\\\\snd\\\\mj.snd";
    stubNumVfsFiles = 6;
    stubResOpens = stubResCloses = 0;
    unsetenv("JK_BOT_WEB_MOD");

    /* 10a. With Main_path set (-path jkmods/companion), custom .3do+.snd in VFS stay verbatim! */
    stdString_SafeStrCopy(Main_path, "jkmods/companion", sizeof(Main_path));
    stdString_SafeStrCopy(model, "dlil.3do", sizeof(model));
    stdString_SafeStrCopy(sound, "dlil.snd", sizeof(sound));
    jkBotMots_ApplySkin(model, sizeof(model), sound, sizeof(sound), JKBM_PERS_JEDI, 0, 0);
    assert(strcmp(model, "dlil.3do") == 0 && strcmp(sound, "dlil.snd") == 0);
    assert(stubResOpens == 2 && stubResCloses == 2);

    stdString_SafeStrCopy(model, "t800hy4.3do", sizeof(model));
    stdString_SafeStrCopy(sound, "t8voice.snd", sizeof(sound));
    jkBotMots_ApplySkin(model, sizeof(model), sound, sizeof(sound), JKBM_PERS_BOUNTY, 0, 0);
    assert(strcmp(model, "t800hy4.3do") == 0 && strcmp(sound, "t8voice.snd") == 0);
    assert(stubResOpens == 4 && stubResCloses == 4);

    stdString_SafeStrCopy(model, "redmando.3do", sizeof(model));
    stdString_SafeStrCopy(sound, "mj.snd", sizeof(sound));
    jkBotMots_ApplySkin(model, sizeof(model), sound, sizeof(sound), JKBM_PERS_JEDI, 0, 0);
    assert(strcmp(model, "redmando.3do") == 0 && strcmp(sound, "mj.snd") == 0);
    assert(stubResOpens == 6 && stubResCloses == 6);

    /* 10b. Without Main_path or JK_BOT_WEB_MOD=1, non-stock skin substitutes to stock models.dat! */
    Main_path[0] = 0;
    stdString_SafeStrCopy(model, "dlil.3do", sizeof(model));
    stdString_SafeStrCopy(sound, "dlil.snd", sizeof(sound));
    jkBotMots_ApplySkin(model, sizeof(model), sound, sizeof(sound), JKBM_PERS_JEDI, 0, 0);
    assert(jkBotMots_ModelIndex(model) >= 0 && strcmp(model, "dlil.3do") != 0);

    /* 10c. JK_BOT_WEB_MOD=1 also enables VFS custom skin preservation when present */
    setenv("JK_BOT_WEB_MOD", "1", 1);
    stdString_SafeStrCopy(model, "dlil.3do", sizeof(model));
    stdString_SafeStrCopy(sound, "dlil.snd", sizeof(sound));
    jkBotMots_ApplySkin(model, sizeof(model), sound, sizeof(sound), JKBM_PERS_JEDI, 0, 0);
    assert(strcmp(model, "dlil.3do") == 0 && strcmp(sound, "dlil.snd") == 0);
    assert(stubResOpens == stubResCloses);
    unsetenv("JK_BOT_WEB_MOD");

    /* 10d. Missing .snd in VFS falls back safely to stock models.dat skin+sound (zero broken voice) */
    stdString_SafeStrCopy(Main_path, "jkmods/companion", sizeof(Main_path));
    stdString_SafeStrCopy(model, "dlil.3do", sizeof(model));
    stdString_SafeStrCopy(sound, "missing.snd", sizeof(sound));
    jkBotMots_ApplySkin(model, sizeof(model), sound, sizeof(sound), JKBM_PERS_JEDI, 0, 0);
    assert(jkBotMots_ModelIndex(model) >= 0 && strcmp(sound, "missing.snd") != 0);
    assert(stubResOpens == stubResCloses);

    /* 10e. Team skins (teams == 1) always enforce stock Team class 0 (36..54) */
    stdString_SafeStrCopy(model, "dlil.3do", sizeof(model));
    stdString_SafeStrCopy(sound, "dlil.snd", sizeof(sound));
    jkBotMots_ApplySkin(model, sizeof(model), sound, sizeof(sound), JKBM_PERS_JEDI, 1, 1);
    assert(jkBotMots_ModelIndex(model) >= 36);

    /* 10f. Stock MotS Mara Jade (kyMJ.3do) & Darth Vader (kydarth.3do) stay verbatim */
    Main_path[0] = 0;
    stdString_SafeStrCopy(model, "kyMJ.3do", sizeof(model));
    stdString_SafeStrCopy(sound, "mj.snd", sizeof(sound));
    jkBotMots_ApplySkin(model, sizeof(model), sound, sizeof(sound), JKBM_PERS_JEDI, 0, 0);
    assert(strcmp(model, "kyMJ.3do") == 0 && strcmp(sound, "mj.snd") == 0);

    stdString_SafeStrCopy(model, "kydarth.3do", sizeof(model));
    stdString_SafeStrCopy(sound, "kydarth.snd", sizeof(sound));
    jkBotMots_ApplySkin(model, sizeof(model), sound, sizeof(sound), JKBM_PERS_JEDI, 0, 0);
    assert(strcmp(model, "kydarth.3do") == 0 && strcmp(sound, "kydarth.snd") == 0);
    stubNumVfsFiles = 0;

    puts("PASS [10/11] Candidate v157 custom mod skin preservation (dlil/t800hy4/redmando + kyMJ/kydarth)");
}}

static void TestV158FreezerEnduranceAndKillPace(void)
{{
    SithWorld w; SithSector sec; SithThing things[8]={{0}}, self, enemy; SithPlayer own, ep;

    /* 11a. Sealed thrust sky-cap detection (mdm02_freezer 124/173, mdm17_bespin 169/199)
            & portal lintel duck/aim decisions */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    SithSector thrustCol={{0}}, skyCap={{0}};
    thrustCol.id = 122; thrustCol.flags = SITH_SECTOR_USETHRUST; thrustCol.thrust = (rdVector3){{0, 0, 5.0f}};
    SithSurfaceAdjoin capBottomAdj = {{SITHSURF_ADJOIN_ALLOW_MOVEMENT, &thrustCol, NULL}};
    SithSurface capSurfs[2] = {{0}};
    capSurfs[0].pAdjoin = &capBottomAdj;
    capSurfs[0].surfaceInfo.face.normal = (rdVector3){{0, 0, 1.0f}}; /* bottom floor adjoin down to 122 */
    capSurfs[1].pAdjoin = NULL;
    capSurfs[1].surfaceInfo.face.normal = (rdVector3){{1.0f, 0, 0}}; /* solid chimney wall */
    skyCap.id = 124; skyCap.numSurfaces = 2; skyCap.surfaces = capSurfs;
    SithSector *belowOut = NULL;
    assert(Bot_SectorIsSealedThrustCap(&skyCap, &belowOut) == 1 && belowOut == &thrustCol);
    assert(Bot_SectorIsSealedThrustCap(&thrustCol, NULL) == 0);
    self.sector = &skyCap; self.attach_flags = 0;
    SithSector *detectedTs = NULL;
    assert(Bot_InUpwardThrustColumn(&self, &detectedTs) == 1 && detectedTs == &thrustCol);

    int duck=0, aimOvr=0;
    jkBotMots_ThrustExitDecision(2.034f, 0.513f, 2.034f, 0.065f, &duck, &aimOvr);
    assert(duck == 1); /* 2.034 + 0.065 > 2.034 - 0.03 -> DUCK under upper lintel! */
    jkBotMots_ThrustExitDecision(2.08f, 0.513f, 2.034f, 0.065f, &duck, &aimOvr);
    assert(duck == 1 && aimOvr == 1);
    jkBotMots_ThrustExitDecision(0.90f, 0.513f, 2.034f, 0.065f, &duck, &aimOvr);
    assert(duck == 0 && aimOvr == 0);

    /* 11b. Diagonal rib-staircase side-pocket classification (mdm02_freezer Sec 54/55/75) */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    /* Build 0.40u-tall rib staircase step matching Freezer Sec 55:
       2 movement portals centered at (-1.50, 2.50) and (-1.30, 2.70) (45 deg channel, width 0.55u),
       slanted ceiling rib normal.z = -0.707, and side ear at (-1.73, 2.73) (perp ~ 0.325u). */
    rdVector3 verts[12] = {{
        {{-1.65f, 2.35f, 0.00f}}, {{-1.35f, 2.65f, 0.00f}}, {{-1.35f, 2.65f, 0.40f}}, {{-1.65f, 2.35f, 0.40f}},
        {{-1.45f, 2.55f, 0.00f}}, {{-1.15f, 2.85f, 0.00f}}, {{-1.15f, 2.85f, 0.40f}}, {{-1.45f, 2.55f, 0.40f}},
        {{-1.80f, 2.70f, 0.25f}}, {{-1.68f, 2.78f, 0.25f}}, {{-1.68f, 2.78f, 0.40f}}, {{-1.80f, 2.70f, 0.40f}},
    }};
    int vidx0[4] = {{0,1,2,3}}, vidx1[4] = {{4,5,6,7}}, vidx2[4] = {{8,9,10,11}};
    SithSector adjA={{0}}, adjB={{0}}, ribSec={{0}};
    SithSurfaceAdjoin moveA={{SITHSURF_ADJOIN_ALLOW_MOVEMENT, &adjA, NULL}};
    SithSurfaceAdjoin moveB={{SITHSURF_ADJOIN_ALLOW_MOVEMENT, &adjB, NULL}};
    SithSurface ribSurfs[3] = {{0}};
    ribSurfs[0].pAdjoin = &moveA;
    ribSurfs[0].surfaceInfo.face = (rdFace){{4, vidx0, {{0.7071f, 0.7071f, 0.0f}}}};
    ribSurfs[1].pAdjoin = &moveB;
    ribSurfs[1].surfaceInfo.face = (rdFace){{4, vidx1, {{-0.7071f, -0.7071f, 0.0f}}}};
    ribSurfs[2].pAdjoin = NULL; ribSurfs[2].flags = SITH_SURFACE_HAS_COLLISION;
    ribSurfs[2].surfaceInfo.face = (rdFace){{4, vidx2, {{0.5f, -0.5f, -0.7071f}}}};
    ribSec.id = 55; ribSec.numSurfaces = 3; ribSec.surfaces = ribSurfs;
    w.aVertices = verts; w.numVertices = 12;

    rdVector3 chanOut={{0,0,0}};
    /* Centerline point (-1.40, 2.60) -> NOT a pocket (corridor traversal stays 100% connected!) */
    assert(Bot_InRecessedRibPocket((rdVector3){{-1.40f, 2.60f, 0.12f}}, &ribSec, &chanOut) == 0);
    /* Recessed ear point (-1.725, 2.725) -> IS a pocket, and chanOut snaps back onto centerline! */
    assert(Bot_InRecessedRibPocket((rdVector3){{-1.725f, 2.725f, 0.12f}}, &ribSec, &chanOut) == 1);
    assert(fabsf((chanOut.x - (-1.40f)) - (chanOut.y - 2.60f)) < 0.05f);

    /* 11c. Force Destruction (33) strict anti-suicide safety (Rank 4 range=2.0 -> minDist >= 2.55,
            >= 3.20u forward ray, >= 2.30u +-10 deg cone, HP >= 65, grounded, not jumping) */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    GiveItem(&self, SITHBIN_F_DESTRUCTION, 4.0f);
    GiveItem(&self, SITHBIN_FORCEMANA, 250.0f);
    self.actorParams.health = 90.0f;
    /* Too close (2.10 < 2.55) -> rejected! */
    enemy.position = (rdVector3){{0, 2.10f, 0}};
    assert(Bot_MotsDestructionSafe(&self, &enemy, 2.0f) == 0);
    /* Safe open hall at 2.90u -> allowed! */
    enemy.position = (rdVector3){{0, 2.90f, 0}};
    assert(Bot_MotsDestructionSafe(&self, &enemy, 2.0f) == 1);
    /* Obstructed forward wall/crate at 2.40u (< 3.20u) -> rejected! */
    stubClearMaxDist = 2.40f;
    assert(Bot_MotsDestructionSafe(&self, &enemy, 2.0f) == 0);
    stubClearMaxDist = 1e6f;
    /* Doorframe/rib inside +-10 deg autoAimFOV cone at 1.90u (< 2.30u) -> rejected! */
    stubConeMaxDist = 1.90f;
    assert(Bot_MotsDestructionSafe(&self, &enemy, 2.0f) == 0);
    stubConeMaxDist = 1e6f;
    /* Low HP (< 65) or airborne (!attach_flags) or run-jumping -> rejected! */
    self.actorParams.health = 60.0f;
    assert(Bot_MotsDestructionSafe(&self, &enemy, 2.0f) == 0);
    self.actorParams.health = 90.0f;
    self.attach_flags = 0;
    assert(Bot_MotsDestructionSafe(&self, &enemy, 2.0f) == 0);
    self.attach_flags = SITH_ATTACH_SURFACE;
    nav.runPhase = 1;
    assert(Bot_MotsDestructionSafe(&self, &enemy, 2.0f) == 0);
    nav.runPhase = 0;

    /* 11d. Kill-Pace: Push >= 5.8s combat cooldown (2.4s emergency), Pull >= 6.8s,
            Grip >= 4.8s, Chain Lightning >= 4.2s, & HARD BAN on item-pull in combat */
    assert(jkBotMots_PushCooldownOk(10.0f, 0.0f, 0.0f, 0, 0) == 1);
    assert(jkBotMots_PushCooldownOk(13.0f, 15.8f, 12.4f, 0, 0) == 0); /* 13.0 < 15.8 normal */
    assert(jkBotMots_PushCooldownOk(13.0f, 15.8f, 12.4f, 1, 0) == 1); /* 13.0 >= 12.4 ringout */
    assert(jkBotMots_PushCooldownOk(13.0f, 15.8f, 12.4f, 0, 1) == 1); /* 13.0 >= 12.4 point-blank emerg */
    assert(jkBotMots_PushCooldownOk(11.5f, 15.8f, 12.4f, 1, 1) == 0); /* 11.5 < 12.4 even in emergency */
    assert(jkBotMots_PushCooldownOk(15.9f, 15.8f, 12.4f, 0, 0) == 1); /* 15.9 >= 15.8 */

    /* Item-pull banned whenever hasCombatTarget == 1 && targetDist <= 12.0u */
    assert(jkBotMots_PullAllowed(20.0f, 0.0f, 1, 1, 3.5f) == 0);
    assert(jkBotMots_PullAllowed(20.0f, 0.0f, 1, 1, 9.5f) == 0);
    assert(jkBotMots_PullAllowed(20.0f, 0.0f, 1, 0, 20.0f) == 1);
    /* Weapon-disarm pull requires now >= nextPullAt (6.8s cooldown) */
    assert(jkBotMots_PullAllowed(14.0f, 16.8f, 0, 1, 2.0f) == 0);
    assert(jkBotMots_PullAllowed(17.0f, 16.8f, 0, 1, 2.0f) == 1);

    /* Verify Bot_RequestForce enforces 6.8s Pull and 4.8s Grip cooldowns */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    GiveItem(&self, SITHBIN_F_PULL, 3.0f);
    GiveItem(&self, SITHBIN_F_GRIP, 3.0f);
    GiveItem(&self, SITHBIN_FORCEMANA, 250.0f);
    bot.now = 10.0f;
    assert(Bot_RequestForce(&self, SITHBIN_F_PULL, 0.40f, 1) == 1);
    bot.forceBin = bot.forceTarget = -1;
    bot.now = 14.0f; bot.nextForce = 0.0f;
    assert(Bot_RequestForce(&self, SITHBIN_F_PULL, 0.40f, 1) == 0); /* blocked by 6.8s cooldown! */
    bot.now = 17.0f; bot.nextForce = 0.0f;
    assert(Bot_RequestForce(&self, SITHBIN_F_PULL, 0.40f, 1) == 1);
    bot.forceBin = bot.forceTarget = -1;
    enemy.position = (rdVector3){{0, 0.85f, 0}};
    bot.now = 20.0f; bot.nextForce = 0.0f;
    assert(Bot_RequestForce(&self, SITHBIN_F_GRIP, 0.40f, 1) == 1);
    bot.forceBin = bot.forceTarget = -1;
    bot.now = 23.0f; bot.nextForce = 0.0f;
    assert(Bot_RequestForce(&self, SITHBIN_F_GRIP, 0.40f, 1) == 0); /* blocked by 4.8s cooldown! */
    bot.now = 25.0f; bot.nextForce = 0.0f;
    assert(Bot_RequestForce(&self, SITHBIN_F_GRIP, 0.40f, 1) == 1);

    /* 11e. Anti-Saber-Guard stall in ff-guns when holding any ranged gun (including Bryar!) */
    assert(jkBotMots_SaberGuardAllowed(0, 0, 0, 1, 0, 90.0f, 1.40f) == 0); /* Bryar at 1.4u -> SHOOT, do not guard! */
    assert(jkBotMots_SaberGuardAllowed(0, 0, 0, 1, 0, 22.0f, 3.10f) == 1); /* Critical <28 HP under distant fire -> guard ok */
    assert(jkBotMots_SaberGuardAllowed(0, 1, 0, 1, 0, 90.0f, 2.00f) == 1); /* Flag/Fool carrier -> guard ok */
    assert(jkBotMots_SaberGuardAllowed(0, 0, 0, 0, 0, 90.0f, 2.00f) == 1); /* Out of all ranged ammo at range -> guard ok */
    assert(jkBotMots_SaberGuardAllowed(0, 0, 0, 0, 0, 90.0f, 0.90f) == 0); /* Out of ammo inside <=1.35u -> swing saber, do not passive guard! */

    /* 11f. Rail Detonator (127) direct body aim when grounded & clear (instant detonation vs sticky floor!) */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    self.attach_flags = SITH_ATTACH_SURFACE;
    enemy.attach_flags = SITH_ATTACH_SURFACE;
    self.position = (rdVector3){{0.0f, 0.0f, 0.0f}};
    enemy.position = (rdVector3){{0.0f, 2.80f, 0.0f}};
    BotGunShot railShot = Bot_MotsPlanGunShot(&self, &enemy, JKBM_RAIL);
    assert(railShot.floorAim == 0 && railShot.surfaceSplash == 0);
    assert(fabsf(railShot.aim.y - 2.80f) < 0.05f && fabsf(railShot.aim.z) < 0.05f);

    /* 11g. All 4 Ranked Jedi R7/R8 ff-guns archetypes carry Force Jump >= 3 (unlocks >=0.52u Freezer/Bespin ledges!) */
    for (int rk = 7; rk <= 8; rk++) {{
        for (uint32_t s = 0; s < 4; s++) {{
            jkBotMotsLoadout lo;
            assert(jkBotMots_PlanLoadout(rk, JKBM_FLAG_RANKED_JEDI, JKBM_PERS_AUTO, 0, s * 4u, &lo) == 1);
            assert(lo.stars[JKBM_F_JUMP] >= 3);
        }}
    }}

    /* 11h. Unfireable Rail (127) in close LOS (0.75u <= blast+0.30) yields immediately to Bryar/Repeater! */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    GiveItem(&self, JKBM_RAIL, 1.0f);
    GiveItem(&self, JKBM_RAILCHARGES, 10.0f);
    GiveItem(&self, JKBM_BRYAR, 1.0f);
    GiveItem(&self, JKBM_ENERGY, 50.0f);
    self.actorParams.pPlayer->curWeaponID = JKBM_RAIL;
    enemy.position = (rdVector3){{0.0f, 0.75f, 0.0f}};
    bot.now = 50.0f; bot.nextSelect = 0.0f;
    Bot_MotsSelectWeapon(&self, 0.75f);
    assert(mots.wantWeapon == JKBM_BRYAR);

    /* 11i. Chain Lightning (39) fires BEFORE Force Push (38) inside <= 1.23u so wounded targets aren't shoved away! */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Bot_MotsResetState();
    GiveItem(&self, JKBM_F_PUSH, 3.0f);
    GiveItem(&self, JKBM_F_CHAINLIGHT, 4.0f);
    GiveItem(&self, SITHBIN_FORCEMANA, 300.0f);
    self.actorParams.pPlayer->curWeaponID = JKBM_RAIL;
    enemy.position = (rdVector3){{0.0f, 1.10f, 0.0f}};
    bot.now = 60.0f; bot.nextForce = 0.0f;
    assert(Bot_MotsForceCombat(&self, &enemy, 2.0f) == 1);
    assert(bot.forceBin == JKBM_F_CHAINLIGHT);

    puts("PASS [11/12] Candidate v158 Freezer/Bespin thrust-cap & rib-pocket escape, Destruction ray safety & kill-pace");
}}

/* ------------------------------------------------------------------------- */
/* Suite 12: Candidate v159 Custom CTF Floor-Chutes & JKWeb CTF Modes        */
/* ------------------------------------------------------------------------- */
static void TestV159CustomCtfChutesAndModes(void)
{{
    int rk = -1, sb = -1;
    assert(jkBotMots_ParseMode("ctf", 0, &rk, &sb) == JKBM_MODE_CTF && rk == 8 && sb == 0);
    assert(jkBotMots_ParseMode("nf-ctf", 0, &rk, &sb) == JKBM_MODE_NF_CTF && rk == 0 && sb == 0);
    assert(jkBotMots_ParseMode("ctf", 1, &rk, &sb) == -1);
    assert(jkBotMots_ParseMode("nf-ctf", 1, &rk, &sb) == -1);

    /* Exact DralCTF.jkl mark_red (Surf 4128) & mark_gold (Surf 4140) top ceiling normals
       accepted, while shaft bottoms (Surf 4129/4141) and horizontal walls are rejected. */
    assert(jkBotMots_IsFloorChuteCeiling(0.0f, -0.000538f, -1.0f) == 1);
    assert(jkBotMots_IsFloorChuteCeiling(0.0f, -0.000539f, -1.0f) == 1);
    assert(jkBotMots_IsFloorChuteCeiling(0.0f, 0.000539f, 1.0f) == 0);
    assert(jkBotMots_IsFloorChuteCeiling(1.0f, 0.0f, 0.0f) == 0);
    assert(jkBotMots_IsFloorChuteCeiling(0.5f, 0.0f, -0.866f) == 0);

    float ix = 0.0f, iy = 0.0f, iz = 0.0f;
    assert(jkBotMots_ChuteDropPoint(-10.587f, -5.129f, -10.587f, -4.629f, 2.938f, 0.28f, &ix, &iy, &iz) == 1);
    assert(fabsf(ix - (-10.587f)) < 1e-4f);
    assert(iy > -5.129f && iy < -4.128f && fabsf(iy - (-4.849f)) < 1e-4f);
    assert(fabsf(iz - 2.938f) < 1e-4f);

    puts("PASS [12/13] Candidate v159 custom CTF vertical floor-chute entry & JKWeb CTF/NF-CTF modes");
}}

/* ------------------------------------------------------------------------- */
/* Suite 13: Candidate v160 S-Bend Chicane, Hatch, & Arched-Tunnel Guards    */
/* ------------------------------------------------------------------------- */
static void TestV160NarrowPortalAndChicaneNavigation(void)
{{
    /* Straight opposing corridor rib slice (Freezer Sec 55) -> collinear (1) */
    assert(jkBotMots_RibChannelCollinear(-1.50f, 2.50f, 0.7071f, 0.7071f,
                                         -1.30f, 2.70f, -0.7071f, -0.7071f) == 1);
    /* S-bend light-trap chicane (rats.jkl Sec 152/153: (-2.17,-8.38) <-> (-1.95,-7.785),
       opposing +-X portals offset 0.595u in Y -> align = 0.347 < 0.80) -> rejected (0)! */
    assert(jkBotMots_RibChannelCollinear(-2.17f, -8.38f, 1.0f, 0.0f,
                                         -1.95f, -7.785f, -1.0f, 0.0f) == 0);
    /* 90-degree corner portals -> rejected (0)! */
    assert(jkBotMots_RibChannelCollinear(-8.095f, -5.0425f, -1.0f, 0.0f,
                                         -8.1825f, -2.093f, 0.0f, -1.0f) == 0);

    SithWorld w; SithSector sec; SithThing things[4], self, enemy; SithPlayer own, ep;
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 1;

    /* 13a. S-bend chicane sector (Sec 153 geometry) must NOT be classified as a rib pocket */
    rdVector3 cVerts[8] = {{
        {{-2.17f, -8.46f, 7.735f}}, {{-2.17f, -8.30f, 7.735f}}, {{-2.17f, -8.30f, 8.153f}}, {{-2.17f, -8.46f, 8.153f}},
        {{-1.95f, -7.865f, 7.735f}}, {{-1.95f, -7.705f, 7.735f}}, {{-1.95f, -7.705f, 7.858f}}, {{-1.95f, -7.865f, 7.858f}},
    }};
    int cv0[4] = {{0,1,2,3}}, cv1[4] = {{4,5,6,7}};
    SithSector adjA={{0}}, adjB={{0}}, chicaneSec={{0}};
    SithSurfaceAdjoin moveA={{SITHSURF_ADJOIN_ALLOW_MOVEMENT, &adjA, NULL}};
    SithSurfaceAdjoin moveB={{SITHSURF_ADJOIN_ALLOW_MOVEMENT, &adjB, NULL}};
    SithSurface cSurfs[2] = {{0}};
    cSurfs[0].pAdjoin = &moveA;
    cSurfs[0].surfaceInfo.face = (rdFace){{4, cv0, {{1.0f, 0.0f, 0.0f}}}};
    cSurfs[1].pAdjoin = &moveB;
    cSurfs[1].surfaceInfo.face = (rdFace){{4, cv1, {{-1.0f, 0.0f, 0.0f}}}};
    chicaneSec.id = 153; chicaneSec.numSurfaces = 2; chicaneSec.surfaces = cSurfs;
    w.aVertices = cVerts; w.numVertices = 8;
    assert(Bot_InRecessedRibPocket((rdVector3){{-2.06f, -8.38f, 7.855f}}, &chicaneSec, NULL) == 0);
    assert(Bot_InRecessedRibPocket((rdVector3){{-2.06f, -7.785f, 7.855f}}, &chicaneSec, NULL) == 0);

    /* 13b. Ramp-top landing with open floor hatch (Sec 86<-85, normal.z=+1.0) -> rejected (0)! */
    rdVector3 hVerts[12] = {{
        {{-2.99f, -5.35f, 4.025f}}, {{-2.635f, -5.35f, 4.025f}}, {{-2.635f, -5.35f, 4.351f}}, {{-2.99f, -5.35f, 4.351f}},
        {{-3.87f, -5.94f, 4.000f}}, {{-3.005f, -5.94f, 4.000f}}, {{-3.005f, -5.35f, 4.000f}}, {{-3.87f, -5.35f, 4.000f}},
        {{-3.87f, -5.94f, 4.000f}}, {{-3.34f, -5.94f, 4.405f}}, {{-3.34f, -5.35f, 4.405f}}, {{-3.87f, -5.35f, 4.000f}},
    }};
    int hv0[4] = {{0,1,2,3}}, hv1[4] = {{4,5,6,7}}, hv2[4] = {{8,9,10,11}};
    SithSurface hSurfs[3] = {{0}};
    hSurfs[0].pAdjoin = &moveA;
    hSurfs[0].surfaceInfo.face = (rdFace){{4, hv0, {{0.0f, -1.0f, 0.0f}}}};
    hSurfs[1].pAdjoin = &moveB;
    hSurfs[1].surfaceInfo.face = (rdFace){{4, hv1, {{0.0f, 0.0f, 1.0f}}}};
    hSurfs[2].pAdjoin = NULL; hSurfs[2].flags = SITH_SURFACE_HAS_COLLISION;
    hSurfs[2].surfaceInfo.face = (rdFace){{4, hv2, {{0.60f, 0.0f, -0.80f}}}};
    SithSector hatchSec={{0}};
    hatchSec.id = 86; hatchSec.numSurfaces = 3; hatchSec.surfaces = hSurfs;
    w.aVertices = hVerts; w.numVertices = 12;
    assert(Bot_InRecessedRibPocket((rdVector3){{-3.44f, -5.64f, 4.12f}}, &hatchSec, NULL) == 0);

    /* 13c. Arched mouse-hole tunnel (Sec 87: slanted roof facet, zero side recess beyond portal width) -> 0! */
    rdVector3 aVerts[12] = {{
        {{-8.57f, -5.755f, 0.14f}}, {{-8.57f, -5.385f, 0.14f}}, {{-8.57f, -5.385f, 0.43f}}, {{-8.57f, -5.755f, 0.43f}},
        {{-8.20f, -5.755f, 0.14f}}, {{-8.20f, -5.385f, 0.14f}}, {{-8.20f, -5.385f, 0.43f}}, {{-8.20f, -5.755f, 0.43f}},
        {{-8.57f, -5.755f, 0.28f}}, {{-8.20f, -5.755f, 0.28f}}, {{-8.20f, -5.680f, 0.35f}}, {{-8.57f, -5.680f, 0.35f}},
    }};
    SithSurface aSurfs[3] = {{0}};
    aSurfs[0].pAdjoin = &moveA;
    aSurfs[0].surfaceInfo.face = (rdFace){{4, hv0, {{1.0f, 0.0f, 0.0f}}}};
    aSurfs[1].pAdjoin = &moveB;
    aSurfs[1].surfaceInfo.face = (rdFace){{4, hv1, {{-1.0f, 0.0f, 0.0f}}}};
    aSurfs[2].pAdjoin = NULL; aSurfs[2].flags = SITH_SURFACE_HAS_COLLISION;
    aSurfs[2].surfaceInfo.face = (rdFace){{4, hv2, {{0.0f, 0.71f, -0.71f}}}};
    SithSector archSec={{0}};
    archSec.id = 87; archSec.numSurfaces = 3; archSec.surfaces = aSurfs;
    w.aVertices = aVerts; w.numVertices = 12;
    assert(Bot_InRecessedRibPocket((rdVector3){{-8.38f, -5.66f, 0.26f}}, &archSec, NULL) == 0);

    puts("PASS [13/14] Candidate v160 S-bend chicane, floor-hatch, & arched-tunnel RibPocket exclusion");
}}

/* ------------------------------------------------------------------------- */
/* Suite 14: Candidate v161 Explosive Kite, Apex Recoil Safety & Cliff Clamp */
/* ------------------------------------------------------------------------- */
static void TestV161ExplosiveKiteSpeedAndStallFixes(void)
{{
    SithWorld w; SithSector sec; SithThing things[4], self, enemy; SithPlayer own, ep;
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 0;
    bot.elite = 1;
    bot.sabersOnly = 0;
    bot.forceEnabled = 1;
    bot.now = 30.0f;
    GiveItem(&self, SITHBIN_CONCUSSION_RIFLE, 1.0f);
    GiveItem(&self, SITHBIN_F_JUMP, 4.0f);

    /* 14a. Bot_ShouldSaberKite: gun-vs-gun explosive kite returns 2 when pressured in 1.15..3.40u */
    rdModel3 concMod = {{"concv.3do"}}, bryMod = {{"bryv.3do"}}, sabMod = {{"sabv.3do"}};
    enemy.playerInfo = &ep;
    ep.rd_thing.model3 = &concMod;
    enemy.position = (rdVector3){{0.0f, 2.20f, 0.0f}};
    self.position = (rdVector3){{0.0f, 0.0f, 0.0f}};
    assert(Bot_ShouldSaberKite(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 2.20f) == 2);

    /* Out of range (too close <1.15u or too far >3.40u) -> 0 */
    assert(Bot_ShouldSaberKite(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 0.90f) == 0);
    assert(Bot_ShouldSaberKite(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 3.55f) == 0);

    /* NF (forceEnabled==0) -> gun-vs-gun kite disabled (0), saber kite still allowed (1)! */
    bot.forceEnabled = 0;
    assert(Bot_ShouldSaberKite(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 2.20f) == 0);
    ep.rd_thing.model3 = &sabMod;
    assert(Bot_ShouldSaberKite(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 1.80f) == 1);

    /* Unpressured Bryar opponent at full HP, not closing -> 0; hurtUntil or <85 HP -> 2! */
    bot.forceEnabled = 1;
    ep.rd_thing.model3 = &bryMod;
    self.actorParams.health = 100.0f;
    enemy.physicsParams.vel = (rdVector3){{0.0f, 0.0f, 0.0f}};
    bot.hurtUntil = 0.0f;
    assert(Bot_ShouldSaberKite(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 2.20f) == 0);
    bot.hurtUntil = 31.0f;
    assert(Bot_ShouldSaberKite(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 2.20f) == 2);
    bot.hurtUntil = 0.0f;
    self.actorParams.health = 75.0f;
    assert(Bot_ShouldSaberKite(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 2.20f) == 2);

    /* 14b. Bot_AirRecoilSafe: allows 2.40u Force-Jump apex during active kiteAirUntil / splashHopUntil,
            blocks 2.40u outside active tricks (>1.75u), blocks >2.65u, and blocks FALLDEATH / UNDERWATER */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 0;
    bot.now = 40.0f;
    self.position = (rdVector3){{0.0f, 0.0f, 2.40f}};
    self.orient.lvec = (rdVector3){{0.0f, 1.0f, 0.0f}};
    stubFloorZ = 0.0f;
    /* Inactive trick at 2.40u > 1.75u -> blocked */
    assert(Bot_AirRecoilSafe(&self) == 0);
    /* Active kiteAirUntil at 2.40u <= 2.65u -> allowed! */
    bot.kiteAirUntil = 41.2f;
    assert(Bot_AirRecoilSafe(&self) == 1);
    /* Active splashHopUntil at 2.40u <= 2.65u -> allowed! */
    bot.kiteAirUntil = 0.0f;
    bot.splashHopUntil = 41.2f;
    assert(Bot_AirRecoilSafe(&self) == 1);
    /* Excess height 2.80u > 2.65u even during trick -> blocked! */
    self.position.z = 2.80f;
    assert(Bot_AirRecoilSafe(&self) == 0);
    /* Underwater or FALLDEATH floor beneath during trick -> ALWAYS blocked! */
    self.position.z = 1.20f;
    SithSector wetSec = {{0}}, pitSec = {{0}};
    wetSec.flags = SITH_SECTOR_UNDERWATER;
    pitSec.flags = SITH_SECTOR_FALLDEATH;
    stubFloorSec = &wetSec;
    assert(Bot_AirRecoilSafe(&self) == 0);
    stubFloorSec = &pitSec;
    assert(Bot_AirRecoilSafe(&self) == 0);
    stubFloorSec = NULL;

    /* 14c. Bot_ClampCombatMoveAgainstCliff: falls back to short-depth 0.22u radial safe direction
            instead of returning {0,0,0} when all 0.42u probes trip a ledge/rim */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    stubCliffSafeMaxProbe = 0.30f; /* 0.42u fails, 0.22u succeeds! */
    stubLethalDrop = 0;
    stubSafeDirOk = 1;
    rdVector3 moveOut = {{0, 0, 0}};
    assert(Bot_ClampCombatMoveAgainstCliff(&self, (rdVector3){{0.0f, 1.0f, 0.0f}}, 0.5f, 1.0f, &moveOut) == 1);
    assert(Bot_Horizontal(moveOut) > 0.5f);
    /* If even short 0.22u probes hit a lethal drop -> properly returns 0 / {0,0,0} */
    stubLethalDrop = 1;
    assert(Bot_ClampCombatMoveAgainstCliff(&self, (rdVector3){{0.0f, 1.0f, 0.0f}}, 0.5f, 1.0f, &moveOut) == 0);
    assert(Bot_Horizontal(moveOut) == 0.0f);

    /* 14d. Candidate v162 Force Lightning 1.50 JKU engine range & mid-hold cancel:
            +force_lightning weaponParams.range == 1.50 JKU -> reject 1.60u/3.00u,
            cast cleanly at 1.20u (outside Grip 0.98u reach), cancel mid-hold at 1.65u! */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 0;
    bot.elite = 1;
    bot.forceEnabled = 1;
    bot.now = 50.0f;
    self.attach_flags = SITH_ATTACH_SURFACE;
    self.actorParams.health = 100.0f;
    enemy.actorParams.health = 100.0f;
    GiveItem(&self, SITHBIN_F_LIGHTNING, 4.0f);
    GiveItem(&self, SITHBIN_F_GRIP, 4.0f);
    GiveItem(&self, SITHBIN_FORCEMANA, 250.0f);
    GiveItem(&self, SITHBIN_BRYAR_PISTOL, 1.0f);
    self.actorParams.pPlayer->curWeaponID = SITHBIN_BRYAR_PISTOL;
    assert(fabsf(Bot_ForceRange(&self, SITHBIN_F_LIGHTNING) - 1.50f) < 1e-4f);
    /* Out of range (3.00u and 1.60u > 1.50u) -> must NOT cast Lightning! */
    enemy.position = (rdVector3){{0.0f, 3.00f, 0.0f}};
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin != SITHBIN_F_LIGHTNING);
    enemy.position = (rdVector3){{0.0f, 1.60f, 0.0f}};
    bot.nextForce = 0.0f;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin != SITHBIN_F_LIGHTNING);
    /* Inside range (1.20u <= 1.45u, outside Grip 0.98u) -> casts Lightning! */
    enemy.position = (rdVector3){{0.0f, 1.20f, 0.0f}};
    bot.nextForce = 0.0f;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin == SITHBIN_F_LIGHTNING);
    /* Still holding while target stays in 1.40u <= 1.50u */
    bot.now = 50.10f;
    enemy.position = (rdVector3){{0.0f, 1.40f, 0.0f}};
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin == SITHBIN_F_LIGHTNING);
    /* Target steps out to 1.65u > 1.50u -> cancels hold immediately! */
    bot.now = 50.20f;
    enemy.position = (rdVector3){{0.0f, 1.65f, 0.0f}};
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin == -1);

    /* 14e. Candidate v163 Dark Side combat rules:
            (1) Lightning restricted to no-strong-gun or <=45 HP finishers
            (2) Pull disarm BEFORE Grip when enemy has strong gun (Conc/Rail/Repeater)
            (3) Never Pull/Lightning/Destruction vs Absorb + mid-hold Pull cancel
            (4) Tightened Destruction (<=5.0u vs strafer, <=6.8u vs slow, <=4 deg aim)
            (5) Proactive Seeing ONLY when directly engaging an observed knownBlinder */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 0;
    bot.elite = 1; bot.forceEnabled = 1; bot.competitiveForce = 1; bot.now = 60.0f;
    self.attach_flags = SITH_ATTACH_SURFACE; enemy.attach_flags = SITH_ATTACH_SURFACE;
    self.actorParams.health = 100.0f; enemy.actorParams.health = 100.0f;
    enemy.playerInfo = &ep;
    GiveItem(&self, SITHBIN_F_LIGHTNING, 4.0f);
    GiveItem(&self, SITHBIN_F_DESTRUCTION, 4.0f);
    GiveItem(&self, SITHBIN_F_GRIP, 4.0f);
    GiveItem(&self, SITHBIN_F_PULL, 4.0f);
    GiveItem(&self, SITHBIN_F_SEEING, 4.0f);
    GiveItem(&self, SITHBIN_FORCEMANA, 300.0f);
    GiveItem(&self, SITHBIN_CONCUSSION_RIFLE, 1.0f);
    self.actorParams.pPlayer->curWeaponID = SITHBIN_CONCUSSION_RIFLE;

    /* (5) Unknown blinder at 3.0u -> must NOT waste mana on proactive Seeing */
    rdModel3 bryG = {{"bryg.3do"}}, concG = {{"cong.3do"}};
    ep.rd_thing.model3 = &bryG;
    enemy.position = (rdVector3){{0.0f, 3.00f, 0.0f}};
    bot.peers[1].knownBlinder = 0;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin != SITHBIN_F_SEEING);
    /* Known blinder at 3.0u -> casts proactive Seeing! */
    bot.forceBin = -1; bot.nextForce = 0.0f;
    bot.peers[1].knownBlinder = 1;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin == SITHBIN_F_SEEING);
    /* Reset Seeing active so remaining checks test offensive powers */
    bot.forceBin = -1; bot.nextForce = 0.0f; bot.peers[1].knownBlinder = 0;

    /* (1) Holding strong gun (Conc) at 1.20u vs 100 HP enemy -> NO Lightning! */
    ep.rd_thing.model3 = &bryG;
    enemy.position = (rdVector3){{0.0f, 1.20f, 0.0f}};
    enemy.actorParams.health = 100.0f;
    GiveItem(&self, SITHBIN_F_PULL, 0.0f); /* isolate Lightning vs strongGun */
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin != SITHBIN_F_LIGHTNING);
    /* Same setup vs <=45 HP finisher -> casts Lightning! */
    enemy.actorParams.health = 40.0f;
    bot.nextForce = 0.0f;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin == SITHBIN_F_LIGHTNING);
    /* With Absorb up -> NO Lightning even on finisher! */
    bot.forceBin = -1; bot.nextForce = 0.0f;
    bot.peers[1].absorbUntil = 75.0f;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin != SITHBIN_F_LIGHTNING);
    bot.peers[1].absorbUntil = 0.0f;

    /* (2) & (3) Pull disarm BEFORE Grip when enemy has Conc at 0.85u; blocked vs Absorb & mid-hold cancel */
    GiveItem(&self, SITHBIN_F_PULL, 4.0f);
    enemy.actorParams.health = 100.0f;
    enemy.position = (rdVector3){{0.0f, 0.85f, 0.0f}};
    ep.rd_thing.model3 = &concG;
    bot.forceBin = -1; bot.nextForce = 0.0f;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin == SITHBIN_F_PULL);
    /* Mid-hold Absorb pops -> Pull cancels immediately! */
    self.actorParams.pPlayer->curPower = SITHBIN_F_PULL;
    bot.peers[1].absorbUntil = 75.0f;
    bot.now = 60.10f;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceCancel == 1);
    /* New Pull request while Absorb active -> refused! */
    bot.forceBin = -1; bot.forceCancel = 0; bot.nextForce = 0.0f;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin != SITHBIN_F_PULL && bot.forceBin != SITHBIN_F_GRIP);
    bot.peers[1].absorbUntil = 0.0f;
    /* Enemy with Bryar (non-strong gun) at 0.85u -> Grip fires before Pull! */
    ep.rd_thing.model3 = &bryG;
    bot.forceBin = -1; bot.nextForce = 0.0f;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin == SITHBIN_F_GRIP);

    /* (4) Tightened Destruction: blocked at 6.0u vs fast strafer, allowed at 6.0u vs slow/grounded,
           allowed at 4.5u vs strafer, blocked vs Absorb! */
    bot.forceBin = -1; bot.nextForce = 0.0f;
    enemy.position = (rdVector3){{0.0f, 6.00f, 0.0f}};
    enemy.physicsParams.vel = (rdVector3){{1.40f, 0.0f, 0.0f}}; /* fast sideways strafe */
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin != SITHBIN_F_DESTRUCTION);
    enemy.physicsParams.vel = (rdVector3){{0.0f, 0.0f, 0.0f}}; /* grounded slow target */
    bot.nextForce = 0.0f;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin == SITHBIN_F_DESTRUCTION);
    bot.forceBin = -1; bot.nextForce = 0.0f;
    enemy.position = (rdVector3){{0.0f, 4.50f, 0.0f}};
    enemy.physicsParams.vel = (rdVector3){{1.40f, 0.0f, 0.0f}};
    bot.peers[1].absorbUntil = 75.0f;
    CallForceControl(&self, &enemy, 1.0f);
    assert(bot.forceBin != SITHBIN_F_DESTRUCTION);

    puts("PASS [14/14] Candidate v161..v163 explosive kite, 1.50u Lightning, Pull>Grip, Absorb guards, Destruction & knownBlinder Seeing");

    /* 14f. Candidate v164: Grip restoration, Saber alt-fire (FIRE2), and Super Shield / Full Shield priority */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 0;
    bot.elite = 1; bot.forceEnabled = 1; bot.competitiveForce = 1; bot.now = 80.0f;
    self.attach_flags = SITH_ATTACH_SURFACE; enemy.attach_flags = SITH_ATTACH_SURFACE;
    self.actorParams.health = 100.0f; enemy.actorParams.health = 100.0f;
    self.playerInfo = &own; enemy.playerInfo = &ep;
    GiveItem(&self, SITHBIN_F_GRIP, 4.0f);
    GiveItem(&self, SITHBIN_F_PULL, 4.0f);
    GiveItem(&self, SITHBIN_F_SPEED, 4.0f);
    GiveItem(&self, SITHBIN_F_DESTRUCTION, 4.0f);
    GiveItem(&self, SITHBIN_FORCEMANA, 300.0f);
    GiveItem(&self, SITHBIN_LIGHTSABER, 1.0f);
    self.actorParams.pPlayer->curWeaponID = SITHBIN_LIGHTSABER;

    /* 14f-1: Wide-cone Force Grip fires at aimError=16 deg (fast strafe/saber sweep) & beats speedDownDry */
    rdModel3 sabG = {{"sabg.3do"}}, concM = {{"cong.3do"}};
    ep.rd_thing.model3 = &sabG;
    enemy.position = (rdVector3){{0.0f, 0.85f, 0.0f}};
    CallForceControl(&self, &enemy, 16.0f);
    assert(bot.forceBin == SITHBIN_F_GRIP);
    /* Still preserves Pull-before-Grip when enemy holds Concussion Rifle! */
    bot.forceBin = -1; bot.nextForce = 0.0f;
    ep.rd_thing.model3 = &concM;
    CallForceControl(&self, &enemy, 14.0f);
    assert(bot.forceBin == SITHBIN_F_PULL);
    /* Pull stale-victim protection: BEFORE forceStart+0.10f, stale victim in force_pull.cog
       must NOT trigger early release; AFTER +0.10f fresh pulse lock releases cleanly with 0.80s RTT pullCheckAt! */
    bot.forceStart = 80.00f;
    bot.now = 80.04f;
    bot.forceUntil = 80.46f;
    sithCog pullCog = {{0}}; SithCogSymbolTable pullTab = {{0}}; SithCogSymbol pullSym = {{0}};
    pullSym.pName = "victim"; pullSym.val.type = COG_TYPE_INT; pullSym.val.data[0] = (intptr_t)enemy.idx;
    pullTab.numUsedSymbols = 1; pullTab.tableSize = 1; pullTab.aSymbols = &pullSym;
    pullCog.pSymbolTable = &pullTab; stubInvTypes[SITHBIN_F_PULL].cog = &pullCog;
    CallForceControl(&self, &enemy, 4.0f);
    assert(bot.forceBin == SITHBIN_F_PULL); /* held past stale-victim window */
    bot.now = 80.35f;
    CallForceControl(&self, &enemy, 4.0f);
    assert(bot.forceBin == -1);
    assert(fabsf(bot.pullCheckAt - (bot.now + 0.80f)) < 0.01f);
    stubInvTypes[SITHBIN_F_PULL].cog = NULL;
    /* Destruction release NEVER arms forceDmgCheckAt (eliminates 16s false-Absorb Grip lockout!) */
    bot.forceBin = -1; bot.nextForce = 0.0f; bot.forceDmgCheckAt = 0.0f;
    ep.rd_thing.model3 = &sabG;
    enemy.position = (rdVector3){{0.0f, 4.20f, 0.0f}};
    self.actorParams.pPlayer->aItems[SITHBIN_F_SPEED].state |= SITHINVENTORY_ITEM_ACTIVATED;
    CallForceControl(&self, &enemy, 2.0f);
    assert(bot.forceBin == SITHBIN_F_DESTRUCTION);
    bot.now = 80.50f;
    CallForceControl(&self, &enemy, 2.0f);
    assert(bot.forceBin == -1 && bot.forceDmgCheckAt == 0.0f);
    /* Immediately after Destruction, enemy is NOT falsely marked Absorbing -> Grip works at 0.85u! */
    enemy.position = (rdVector3){{0.0f, 0.85f, 0.0f}};
    bot.nextForce = 0.0f;
    CallForceControl(&self, &enemy, 8.0f);
    assert(bot.forceBin == SITHBIN_F_GRIP);
    /* Mid-charge Grip tolerates brief strafe to 1.12u while bot.now < bot.forceUntil without aborting! */
    enemy.position = (rdVector3){{0.0f, 1.12f, 0.0f}};
    bot.now = 80.54f; /* before +0.06s stub-marker earlyRelease, testing allowed range tolerance */
    CallForceControl(&self, &enemy, 8.0f);
    assert(bot.forceBin == SITHBIN_F_GRIP && !bot.forceCancel);
    /* Dark Side Grip at 55 mana inside 0.95u is NOT starved by Light-Side botTacticsV2ForceConserve! */
    bot.forceBin = -1; bot.nextForce = 0.0f;
    enemy.position = (rdVector3){{0.0f, 0.90f, 0.0f}};
    GiveItem(&self, SITHBIN_FORCEMANA, 55.0f);
    botTacticsV2ForceConserve = 1;
    CallForceControl(&self, &enemy, 8.0f);
    assert(bot.forceBin == SITHBIN_F_GRIP);
    botTacticsV2ForceConserve = 0;
    GiveItem(&self, SITHBIN_FORCEMANA, 300.0f);
    /* Super-Grip tolerates 2 rapid replication ticks before 0.70s without aborting via false Absorb */
    bot.forceBin = -1; bot.forceEffectBin = SITHBIN_F_GRIP; bot.forceEffectTarget = 1;
    self.actorParams.pPlayer->aItems[SITHBIN_F_GRIP].state |= SITHINVENTORY_ITEM_ACTIVATED;
    self.actorParams.pPlayer->curPower = SITHBIN_F_GRIP;
    bot.gripTarget.idx = enemy.idx; bot.gripTarget.guid = enemy.guid;
    bot.gripTarget.signature = enemy.signature; bot.gripTarget.netId = jkPlayer_playerInfos[1].playerNetId;
    bot.gripHoldStart = 81.0f; bot.now = 81.20f; bot.gripSuperHold = 1;
    bot.peers[1].gripLastHp = 100.0f; bot.peers[1].gripNoDmgHits = 1; bot.peers[1].absorbUntil = 0.0f;
    stubInvTypes[SITHBIN_F_GRIP].cog = &pullCog;
    CallForceControl(&self, &enemy, 5.0f);
    assert(bot.peers[1].absorbUntil == 0.0f);
    stubInvTypes[SITHBIN_F_GRIP].cog = NULL;

    /* 14f-2: Saber alt-fire (Bot_SaberHeavy -> FIRE2) triggers reliably on circling, closing, opening & dry air */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 0; bot.elite = 1;
    self.attach_flags = SITH_ATTACH_SURFACE; self.collideSize = 0.065f; enemy.collideSize = 0.065f;
    self.orient.lvec = (rdVector3){{0, 1, 0}}; self.orient.rvec = (rdVector3){{1, 0, 0}}; self.orient.uvec = (rdVector3){{0, 0, 1}};
    enemy.orient.lvec = (rdVector3){{0, -1, 0}}; enemy.orient.rvec = (rdVector3){{-1, 0, 0}}; enemy.orient.uvec = (rdVector3){{0, 0, 1}};
    enemy.actorParams.fov = 0.71f;
    /* Force-Speed circling strafe at 0.20u (old v163 rejected via tangential Bot_Len!) -> Heavy FIRE2 (1)! */
    enemy.position = (rdVector3){{0.0f, 0.20f, 0.0f}};
    enemy.physicsParams.vel = (rdVector3){{1.80f, 0.0f, 0.0f}};
    assert(Bot_SaberHeavy(&self, &enemy, 0.20f) == 1);
    /* Head-on Force-Speed closing charge at 0.26u (old v163 rejected via overshoot & outer band!) -> Heavy FIRE2 (1)! */
    enemy.position = (rdVector3){{0.0f, 0.26f, 0.0f}};
    self.physicsParams.vel = (rdVector3){{0.0f, 1.50f, 0.0f}};
    enemy.physicsParams.vel = (rdVector3){{0.0f, -1.50f, 0.0f}};
    assert(Bot_SaberHeavy(&self, &enemy, 0.26f) == 1);
    /* Opening punish at outer reach 0.27u (enemy NOT guarding) -> Heavy FIRE2 (1)! */
    self.physicsParams.vel = (rdVector3){{0, 0, 0}};
    enemy.physicsParams.vel = (rdVector3){{0, 0, 0}};
    enemy.position = (rdVector3){{0.0f, 0.27f, 0.0f}};
    enemy.actorParams.flags = 0;
    assert(Bot_SaberHeavy(&self, &enemy, 0.27f) == 1);
    /* Static outer tip vs frontal guard -> Standing Snap FIRE1 (0) preserved */
    enemy.actorParams.flags = BOT_AF_SABER_AUTOBLOCK;
    assert(Bot_SaberHeavy(&self, &enemy, 0.27f) == 0);
    /* Airborne dry slash at 0.20u -> Heavy FIRE2 (1)! */
    self.attach_flags = 0;
    enemy.position = (rdVector3){{0.0f, 0.20f, 0.0f}};
    assert(Bot_SaberHeavy(&self, &enemy, 0.20f) == 1);
    /* Target fleeing straight away -> quick FIRE1 (0)! */
    self.attach_flags = SITH_ATTACH_SURFACE;
    enemy.physicsParams.vel = (rdVector3){{0.0f, 1.20f, 0.0f}};
    assert(Bot_SaberHeavy(&self, &enemy, 0.20f) == 0);
    /* Underwater -> FIRE1 (0), out of reach 0.31u -> hold (-1) */
    enemy.physicsParams.vel = (rdVector3){{0, 0, 0}};
    sec.flags = SITH_SECTOR_UNDERWATER;
    assert(Bot_SaberHeavy(&self, &enemy, 0.20f) == 0);
    sec.flags = 0;
    assert(Bot_SaberHeavy(&self, &enemy, 0.31f) == -1);

    /* 14f-3: Super Shield scored top-tier (>=24.0) even at 100 HP / 200 full shields, skipped while active,
              and Full Shield (vest.3do) outscores standard shieldrecharge */
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 0; bot.elite = 1; bot.sabersOnly = 0;
    self.playerInfo = &own;
    self.actorParams.health = 100.0f;
    GiveItem(&self, SITHBIN_SHIELDS, 200.0f); /* FULL 200/200 shields! */
    things[0] = (SithThing){{.type=SITH_THING_ITEM, .sector=&sec, .position={{0, 1.0f, 0}}}};
    strcpy(things[0].aName, "supershield");
    things[1] = (SithThing){{.type=SITH_THING_ITEM, .sector=&sec, .position={{0, 1.0f, 0}}}};
    strcpy(things[1].aName, "fullshield");
    things[2] = (SithThing){{.type=SITH_THING_ITEM, .sector=&sec, .position={{0, 1.0f, 0}}}};
    strcpy(things[2].aName, "shieldrecharge");
    /* At full 100 HP & 200/200 shields with !bHasSuperShields -> Super Shield STILL scored 24.0 (> Conc 18.0)! */
    self.playerInfo = self.actorParams.pPlayer;
    self.playerInfo->bHasSuperShields = 0;
    self.actorParams.pPlayer->aItems[SITHBIN_SUPERSHIELDS].state = 0;
    assert(Bot_RealItemValue(&self, 0) >= 23.9f);
    assert(Bot_RealItemValue(&self, 1) == 0.0f); /* Full Shield at 200/200 is uncollectible -> 0 */
    /* When active via IsInvActivated(SITHBIN_SUPERSHIELDS) -> skipped (0.0)! */
    self.actorParams.pPlayer->aItems[SITHBIN_SUPERSHIELDS].state = SITHINVENTORY_ITEM_ACTIVATED;
    assert(Bot_RealItemValue(&self, 0) == 0.0f);
    /* When active via bHasSuperShields flag -> skipped (0.0)! */
    self.actorParams.pPlayer->aItems[SITHBIN_SUPERSHIELDS].state = 0;
    self.playerInfo->bHasSuperShields = 1;
    assert(Bot_RealItemValue(&self, 0) == 0.0f);
    self.playerInfo->bHasSuperShields = 0;
    /* Underwater Super Shield is NEVER treated as optional supply! */
    sec.flags = SITH_SECTOR_UNDERWATER;
    assert(Bot_OptionalSupply(&self, &things[0]) == 0);
    sec.flags = 0;
    /* Full Shield (vest.3do) at 50/100/150 shields scores 15/12/8 vs shieldrecharge 5/2/2 */
    GiveItem(&self, SITHBIN_SHIELDS, 50.0f);
    assert(fabsf(Bot_RealItemValue(&self, 1) - 15.0f) < 0.01f);
    assert(fabsf(Bot_RealItemValue(&self, 2) - 5.0f) < 0.01f);
    GiveItem(&self, SITHBIN_SHIELDS, 100.0f);
    assert(fabsf(Bot_RealItemValue(&self, 1) - 12.0f) < 0.01f);
    assert(fabsf(Bot_RealItemValue(&self, 2) - 2.0f) < 0.01f);
    GiveItem(&self, SITHBIN_SHIELDS, 150.0f);
    assert(fabsf(Bot_RealItemValue(&self, 1) - 8.0f) < 0.01f);
    assert(fabsf(Bot_RealItemValue(&self, 2) - 2.0f) < 0.01f);

    puts("PASS [14f/14] Candidate v164 Grip restoration, Saber alt-fire (FIRE2), & Super Shield / Full Shield priority");
}}

static void TestV170MotsMagsealAndScoutSettle(void)
{{
    SithWorld w; SithSector sec; SithThing things[4];
    SithThing self, enemy; SithPlayer own, ep;
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 1;
    /* Carbonite-frozen targets carry SITH_TF_MAGSEALED (0x4): blasters/bolts ricochet,
       while melee, explosives, rail, conc, flash, and carbonite punch through. */
    assert(Bot_MotsIsMagsealDeflectedWeapon(JKBM_BRYAR) == 1);
    assert(Bot_MotsIsMagsealDeflectedWeapon(JKBM_BLASTECH) == 1);
    assert(Bot_MotsIsMagsealDeflectedWeapon(JKBM_STRIFLE) == 1);
    assert(Bot_MotsIsMagsealDeflectedWeapon(JKBM_SCOPE) == 1);
    assert(Bot_MotsIsMagsealDeflectedWeapon(JKBM_CROSSBOW) == 1);
    assert(Bot_MotsIsMagsealDeflectedWeapon(JKBM_REPEATER) == 1);
    assert(Bot_MotsIsMagsealDeflectedWeapon(JKBM_EWEB) == 1);
    assert(Bot_MotsIsMagsealDeflectedWeapon(JKBM_FISTS) == 0);
    assert(Bot_MotsIsMagsealDeflectedWeapon(JKBM_SABER) == 0);
    assert(Bot_MotsIsMagsealDeflectedWeapon(JKBM_CARBONITE) == 0);
    assert(Bot_MotsIsMagsealDeflectedWeapon(JKBM_RAIL) == 0);
    assert(Bot_MotsIsMagsealDeflectedWeapon(JKBM_CONC) == 0);
    /* Scout Trooper sniper settling window checks */
    self.actorParams.pPlayer->curWeaponID = JKBM_SCOPE;
    bot.now = 10.0f;
    mots.scopeCooldownUntil = 9.0f;
    mots.scopeAcquireAt = 10.10f;
    assert(Bot_MotsScopeSettling(&self, &enemy, 1.0f) == 0);  /* too close */
    assert(Bot_MotsScopeSettling(&self, &enemy, 2.5f) == 1);  /* inside settle window */
    enemy.actorParams.flags |= SITH_AF_CONTROLSDISABLED;
    assert(Bot_MotsScopeSettling(&self, &enemy, 2.5f) == 0);  /* frozen target exempt */
    enemy.actorParams.flags &= ~SITH_AF_CONTROLSDISABLED;
    bot.now = 8.5f;
    assert(Bot_MotsScopeSettling(&self, &enemy, 2.5f) == 0);  /* on cooldown */
    puts("PASS [15/16] Candidate v170 MotS carbonite magseal & Scout Trooper settle checks");
}}

static void TestV170RunJumpNullSafety(void)
{{
    SithWorld w; SithSector sec; SithThing things[4];
    SithThing self, enemy; SithPlayer own, ep;
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 0;
    bot.forceEnabled = 1;
    bot.now = 10.0f;
    bot.nNodes = 3;
    bot.nodes[0].pos = (rdVector3){{0.0f, 0.0f, 1.0f}};
    bot.nodes[1].pos = (rdVector3){{1.0f, 0.0f, 0.5f}};
    bot.nodes[2].pos = (rdVector3){{2.0f, 0.0f, 0.5f}};
    GiveItem(&self, SITHBIN_F_SPEED, 4.0f);
    GiveItem(&self, SITHBIN_F_JUMP, 4.0f);
    GiveItem(&self, SITHBIN_FORCEMANA, 200.0f);

    /* Plain non-sped, non-surf RunJump edge (0 -> 1) */
    nav.runCount = 1;
    memset(&nav.runEdges[0], 0, sizeof(nav.runEdges[0]));
    nav.runEdges[0].from = 0;
    nav.runEdges[0].to = 1;
    nav.runEdges[0].speedRank = 4;
    nav.runEdges[0].jumpRank = 4;

    /* With Force Speed OFF, plan exists and minHp=20 applies for plain dropDz<=1.25 */
    self.actorParams.extraSpeed = 0.0f;
    self.actorParams.health = 25.0f;
    assert(Bot_RunJumpPlan(&self, 0, 1) == &nav.runEdges[0]);
    assert(Bot_RunJumpUsable(&self, 0, 1) == 1);

    /* With Force Speed ACTIVE, Bot_RunJumpPlan returns NULL for non-sped/non-surf edges:
       Bot_RunJumpUsable MUST return 0 cleanly instead of dereferencing plan->force! */
    self.actorParams.extraSpeed = 2.5f;
    assert(Bot_RunJumpPlan(&self, 0, 1) == NULL);
    assert(Bot_RunJumpUsable(&self, 0, 1) == 0);
    /* Missing edge (0 -> 2) also returns NULL -> 0 cleanly */
    assert(Bot_RunJumpPlan(&self, 0, 2) == NULL);
    assert(Bot_RunJumpUsable(&self, 0, 2) == 0);

    /* With a sped=1 plan and Force Speed active, minHp=40 applies */
    nav.runCount = 2;
    memset(&nav.runEdges[1], 0, sizeof(nav.runEdges[1]));
    nav.runEdges[1].from = 0;
    nav.runEdges[1].to = 1;
    nav.runEdges[1].speedRank = 4;
    nav.runEdges[1].jumpRank = 4;
    nav.runEdges[1].sped = 1;
    assert(Bot_RunJumpPlan(&self, 0, 1) == &nav.runEdges[1]);
    self.actorParams.health = 35.0f;
    assert(Bot_RunJumpUsable(&self, 0, 1) == 0);
    self.actorParams.health = 45.0f;
    assert(Bot_RunJumpUsable(&self, 0, 1) == 1);

    puts("PASS [16/17] Candidate v170 Bot_RunJumpUsable NULL-plan safety under active Force Speed");
}}

static void TestV170InertUseThrustDryGround(void)
{{
    SithWorld w; SithSector sec; SithThing things[4];
    SithThing self, enemy; SithPlayer own, ep;
    ResetHarness(&w, &sec, things, 4, &self, &own, &enemy, &ep);
    Main_bMotsCompat = 0;

    /* Bespin sec 102 / sec 155 carry static SITH_SECTOR_USETHRUST with thrust==(0,0,0)
       while m4_reactorthrust.cog is idle: must behave as ordinary dry ground! */
    sec.flags = SITH_SECTOR_USETHRUST;
    sec.thrust = (rdVector3){{0.0f, 0.0f, 0.0f}};
    assert(Bot_SectorHasActiveThrust(&sec) == 0);
    assert(Bot_SectorUnstable(&sec) == 0);
    assert(Bot_SectorNonDryGround(&sec) == 0);

    /* Active reactor thrust (0,0,8) or antigrav tube (0,0,5) IS unstable non-dry ground! */
    sec.thrust = (rdVector3){{0.0f, 0.0f, 8.0f}};
    assert(Bot_SectorHasActiveThrust(&sec) == 1);
    assert(Bot_SectorUnstable(&sec) == 1);
    assert(Bot_SectorNonDryGround(&sec) == 1);

    /* NOGRAVITY and UNDERWATER remain flagged regardless of thrust vector */
    sec.flags = SITH_SECTOR_NOGRAVITY;
    sec.thrust = (rdVector3){{0.0f, 0.0f, 0.0f}};
    assert(Bot_SectorHasActiveThrust(&sec) == 0);
    assert(Bot_SectorUnstable(&sec) == 1);
    assert(Bot_SectorNonDryGround(&sec) == 1);

    sec.flags = SITH_SECTOR_UNDERWATER;
    assert(Bot_SectorHasActiveThrust(&sec) == 0);
    assert(Bot_SectorUnstable(&sec) == 0);
    assert(Bot_SectorNonDryGround(&sec) == 1);

    /* Bot_ShouldSaberKite must NOT be muted in an inert USETHRUST sector (Bespin 102/155),
       and MUST still be muted when thrust is genuinely active! */
    bot.elite = 1;
    bot.sabersOnly = 0;
    GiveItem(&self, SITHBIN_CONCUSSION_RIFLE, 1.0f);
    GiveItem(&self, SITHBIN_POWER, 80.0f);
    rdModel3 sabMod = {{"sabv.3do"}};
    enemy.playerInfo = &ep;
    ep.rd_thing.model3 = &sabMod;
    self.position = (rdVector3){{0.0f, 0.0f, 0.0f}};
    enemy.position = (rdVector3){{1.0f, 0.0f, 0.0f}};
    enemy.physicsParams.vel = (rdVector3){{-1.0f, 0.0f, 0.0f}};
    sec.flags = SITH_SECTOR_USETHRUST;
    sec.thrust = (rdVector3){{0.0f, 0.0f, 0.0f}};
    assert(Bot_ShouldSaberKite(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 1.0f) == 1);
    sec.thrust = (rdVector3){{0.0f, 0.0f, 8.0f}};
    assert(Bot_ShouldSaberKite(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 1.0f) == 0);

    puts("PASS [17/17] Candidate v170 inert USETHRUST dry-ground vs active thrust gating");
}}

static void TestV179PeerHealth(void)
{{
    /* The engine leaves a remote player's health at zero after a respawn. */
    SithThing local = {{0}}, peer = {{0}};
    SithThing *kept = sithPlayer_g_pLocalPlayerThing;
    sithPlayer_g_pLocalPlayerThing = &local;
    sithNet_isMulti = 1;
    local.actorParams.health = 0.0f;
    assert(Bot_PeerHealth(&local) == 0.0f);          /* our own value is exact */
    local.actorParams.health = 37.0f;
    assert(Bot_PeerHealth(&local) == 37.0f);
    peer.actorParams.health = 100.0f;
    assert(Bot_PeerHealth(&peer) == 100.0f);         /* first life */
    peer.actorParams.health = 0.0f;
    peer.flags |= SITH_TF_DEAD;
    assert(Bot_PeerHealth(&peer) == 0.0f);           /* dead */
#if {int(has_peer_health)}
    peer.flags &= ~SITH_TF_DEAD;
    assert(Bot_PeerHealth(&peer) == 100.0f);         /* respawned: alive again */
    peer.actorParams.health = 12.0f;
    assert(Bot_PeerHealth(&peer) == 100.0f);         /* a value from their join is stale */
    peer.flags |= SITH_TF_DESTROYED;
    assert(Bot_PeerHealth(&peer) == 0.0f);
    peer.flags = 0;
    sithNet_isMulti = 0;
    assert(Bot_PeerHealth(&peer) == 12.0f);          /* single player keeps it up to date */
    sithNet_isMulti = 1;
    puts("PASS [18/18] Candidate v179 opponents count as alive again after their first death");
#else
    puts("SKIP [18/18] this source predates Bot_PeerHealth");
#endif
    sithPlayer_g_pLocalPlayerThing = kept;
}}

int main(void)
{{
    TestWeaponSelectAndTables();
    TestMotsWeaponsAndOrdnance();
    TestMotsForceAndHoldState();
    TestPersonalitiesModesAndSkins();
    TestKtfyObjectiveAndTeams();
    TestJk1Parity();
    TestBugsAtoDAnd20MapFixes();
    TestPass3MetaScoutSeeingAndAntiAbsorb();
    TestPass4WbwCtfAndFreezerVerticalGap();
    TestV157CustomModSkinPreservation();
    TestV158FreezerEnduranceAndKillPace();
    TestV159CustomCtfChutesAndModes();
    TestV160NarrowPortalAndChicaneNavigation();
    TestV161ExplosiveKiteSpeedAndStallFixes();
    TestV170MotsMagsealAndScoutSettle();
    TestV170RunJumpNullSafety();
    TestV170InertUseThrustDryGround();
    TestV179PeerHealth();
    puts("ALL v156..v179 MOTS, CTF & JK1 UNIT TESTS PASSED!");
    return 0;
}}
"""

    with tempfile.TemporaryDirectory(prefix="v156-unit-") as tmp:
        c_path = Path(tmp) / "test_v156_units.c"
        bin_path = Path(tmp) / "test_v156_units"
        c_path.write_text(harness)
        subprocess.run(
            [
                "gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                f"-I{ai_dir}", str(c_path), "-lm", "-o", str(bin_path),
            ],
            check=True,
        )
        subprocess.run([str(bin_path)], check=True)


if __name__ == "__main__":
    build_and_run(_parse_src())
