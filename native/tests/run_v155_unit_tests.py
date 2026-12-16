#!/usr/bin/env python3
"""Standalone C unit test suite for Candidate v155 fixes compiled with -Wall -Wextra -Werror.

Extracts the real v155 functions directly from src/AI/{jkBotRunJump.inc,
jkBotForce.inc, jkBotNavigation.inc, jkBotCombat.inc} on either v155-src or
jkweb-v155-src and verifies all 4 C physics/combat upgrades:
  1. Bot_RunJumpBuildStep 2-stage O(1) candidate pre-filter + high-value/high-ground priority
     + lower +0.35 edge cost for instant !force RunJump edges.
  2. Momentum Force-Speed + Regular Jump (force=0) solver priority over charged Force Jump,
     uphill ramp runway (0.62 grade) & ramp vertical launch velocity (0.82*v*upSlope),
     and dual-state Bot_RunJumpPlan selection.
  3. Alcove back-wall arrest, broad flat ledge overshoot (RunJump_LiftEx / RunJump_Sweep),
     and walkable overshoot landing acceptance (RunJump_LandedOk).
  4. Rolling entry in Bot_RunJumpMove phase 0, Force Speed upkeep on sped RunJumps and
     gun-mode mana reserve in Bot_TryMovementSpeed, elevated power-alcove Bot_ItemValue,
     and upgraded Bot_HighGroundAnchorActive gates.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import tempfile


def _parse_src() -> Path:
    p = argparse.ArgumentParser(description="Standalone C unit tests for Candidate v155 fixes")
    p.add_argument("--source", type=Path, default=Path("/root/adjoin-mega-runs/v155-src"),
                   help="Path to OpenJKDF2 source tree (native or jkweb)")
    return p.parse_args().source / "src/AI"


def extract_fn(text: str, signature_prefix: str) -> str:
    idx = text.find(signature_prefix)
    assert idx >= 0, f"Could not find {signature_prefix!r}"
    brace = text.find("{", idx)
    assert brace >= 0
    depth = 0
    i = brace
    in_str = False
    in_chr = False
    in_line = False
    in_blk = False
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


def build_and_run(ai_dir: Path) -> None:
    rj_txt = (ai_dir / "jkBotRunJump.inc").read_text()
    force_txt = (ai_dir / "jkBotForce.inc").read_text()
    nav_txt = (ai_dir / "jkBotNavigation.inc").read_text()
    cbt_txt = (ai_dir / "jkBotCombat.inc").read_text()

    # Source-level invariants
    assert "static int RunJump_LiftEx(" in rj_txt, "Missing RunJump_LiftEx in jkBotRunJump.inc"
    assert "static int Bot_RunJumpSolveEx(" in rj_txt, "Missing Bot_RunJumpSolveEx in jkBotRunJump.inc"
    assert "static int RunJump_LandedOk(" in rj_txt, "Missing RunJump_LandedOk in jkBotRunJump.inc"
    assert "0.62f*length" in rj_txt, "Missing widened 0.62f ramp envelope in RunJump_Runway"
    assert "topCand[24]" in rj_txt, "Missing 2-stage top-24 pre-filter in Bot_RunJumpBuildStep"
    assert "allowRunJumpSpeed" in force_txt, "Missing pre-runway RunJump Speed upkeep in Bot_TryMovementSpeed"

    speed_macro = (
        "#define BOT_SPEED_NO(why) do { "
        "bot.speedWhy=(why); bot.tele.speedNo[why]+=bot.frameDt; return; } while (0)\n"
    )

    extracted = "\n\n".join([
        extract_fn(nav_txt, "static int Bot_IsHighValueRespawn("),
        extract_fn(nav_txt, "static flex_t Bot_GunPickupValue("),
        extract_fn(nav_txt, "static int Bot_EquipmentMode(void)\n{"),
        extract_fn(nav_txt, "static flex_t Bot_ItemValue("),
        extract_fn(rj_txt, "static flex_t RunJump_Drag("),
        extract_fn(rj_txt, "static flex_t RunJump_Boost("),
        extract_fn(rj_txt, "static int RunJump_Flight("),
        extract_fn(rj_txt, "static int RunJump_LiftEx("),
        extract_fn(rj_txt, "static int RunJump_Lift("),
        "static int runJumpSurf;\n" + extract_fn(rj_txt, "static int RunJump_Sweep("),
        extract_fn(rj_txt, "static int RunJump_Runway("),
        extract_fn(rj_txt, "static void RunJump_Sprint("),
        extract_fn(rj_txt, "static int Bot_RunJumpSolveEx("),
        extract_fn(rj_txt, "static int Bot_RunJumpSolve("),
        extract_fn(rj_txt, "static int Bot_RunJumpRank("),
        extract_fn(rj_txt, "static BotRunJump *Bot_RunJumpPlan("),
        extract_fn(rj_txt, "static void Bot_RunJumpBuildStep("),
        extract_fn(rj_txt, "static int RunJump_LandedOk("),
        extract_fn(rj_txt, "static int Bot_RunJumpMove("),
        speed_macro + extract_fn(force_txt, "static void Bot_TryMovementSpeed(") + "\n#undef BOT_SPEED_NO",
        extract_fn(cbt_txt, "static int Bot_HighGroundAnchorActive("),
    ])

    harness = r'''
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef float flex_t;
typedef struct { flex_t x, y, z; } rdVector3;
typedef struct { rdVector3 rvec, lvec, uvec, scale; } rdMatrix34;
typedef struct { int flags; uint32_t id; } SithSector;
typedef struct { int flags; SithSector *pSector; } SithSurface;
typedef struct { rdVector3 vel; flex_t surfDrag, airDrag; int flags; } SithPhysicsParams;
typedef struct { int flags; flex_t health, maxThrust, extraSpeed, jumpSpeed; } SithActorParams;
typedef struct { flex_t secRespawnInterval; } SithItemParams;
typedef struct SithThing {
    int type, flags, attach_flags;
    uint32_t guid;
    flex_t moveSize, collideSize;
    rdVector3 position;
    rdMatrix34 orient;
    SithSector *sector;
    SithSurface *attachedSurface;
    struct SithThing *attachedThing;
    SithPhysicsParams physicsParams;
    SithActorParams actorParams;
    SithItemParams itemParams;
    int testPickupKind;
    int testPickupBin;
    int testPickupAmmo;
    flex_t testPickupCap;
} SithThing;

typedef struct {
    flex_t gravity;
    int numThings;
    SithThing *aThings;
} SithWorld;

typedef struct { int to; flex_t cost; uint16_t drop, c3Doors; } BotEdge;
typedef struct { rdVector3 pos; SithSector *sector; int item, nEdges; BotEdge edges[16]; } BotNode;
typedef struct {
    int from, to, speedRank, jumpRank;
    flex_t speed, hold, runway, sprint, seconds, failedUntil;
    rdVector3 runDir, launch;
    unsigned char boost, sped, force, dive, walk, surf;
} BotRunJump;
typedef struct { int kind, bin, ammo; flex_t cap; } BotPickupKind;
typedef struct { int floorAim, beam; } BotGunShot;

enum {
    BOT_ROUTE_WALK=0, BOT_ROUTE_DROP=1, BOT_ROUTE_JUMP=2, BOT_ROUTE_SWIM=3,
    BOT_ROUTE_LIFT=4, BOT_ROUTE_FORCEJUMP=5, BOT_ROUTE_WATER_ENTRY=6,
    BOT_ROUTE_WATER_EXIT=7, BOT_ROUTE_RUNJUMP=8, BOT_ROUTE_GATE=9
};
enum {
    BOT_OBJECTIVE_NONE=0, BOT_OBJECTIVE_CAPTURE=1
};
enum {
    BOT_ITEM_UNKNOWN=0, BOT_ITEM_WEAPON, BOT_ITEM_AMMO, BOT_ITEM_BACTA, BOT_ITEM_HEALTH,
    BOT_ITEM_SHIELD, BOT_ITEM_MANA, BOT_ITEM_DAMAGE, BOT_ITEM_LIGHT,
    BOT_ITEM_DARK, BOT_ITEM_REVIVE, BOT_ITEM_PACK, BOT_ITEM_KEY,
    BOT_ITEM_SUPERSHIELD, BOT_ITEM_FLAG, BOT_ITEM_TOOL
};
enum { CP_NONE=0, CP_RESOURCE=1, CP_RECOVER=2 };
enum { SITH_THING_ITEM=6 };
enum { SITH_TF_DEAD=2, SITH_TF_DISABLED=4, SITH_TF_DESTROYED=8 };
enum { SITH_ATTACH_SURFACE=1, SITH_ATTACH_THINGFACE=4 };
enum { SITH_SECTOR_UNDERWATER=2, SITH_SECTOR_USETHRUST=0x400, SITH_SECTOR_NOGRAVITY=0x800, SITH_SECTOR_FALLDEATH=0x1000 };
enum { SITH_PF_CROUCHING=0x20000, SITH_PF_ONWATERSURFACE=0x100000 };
enum { SITH_SURFACE_WATER=4, SITH_SURFACE_VERYDEEPWATER=8 };
enum {
    INPUT_FUNC_FORWARD=0, INPUT_FUNC_SLIDE=1, INPUT_FUNC_JUMP=2, INPUT_FUNC_DUCK=3,
    INPUT_FUNC_ACTIVATE=4, INPUT_FUNC_NEXTSKILL=5, INPUT_FUNC_FAST=6, INPUT_FUNC_MAX=8
};
enum {
    SITHBIN_BRYARPISTOL=2, SITHBIN_STORMTROOPER_RIFLE=3, SITHBIN_THERMAL_DETONATOR=4,
    SITHBIN_TUSKEN_PROD=5, SITHBIN_REPEATER=6, SITHBIN_RAIL_DETONATOR=7,
    SITHBIN_SEQUENCER_CHARGE=8, SITHBIN_CONCUSSION_RIFLE=9, SITHBIN_LIGHTSABER=10,
    SITHBIN_ENERGY=11, SITHBIN_POWER=12, SITHBIN_RAILCHARGES=15,
    SITHBIN_JEDI_RANK=20, SITHBIN_F_JUMP=21, SITHBIN_F_SPEED=22, SITHBIN_F_PULL=24,
    SITHBIN_F_ABSORB=28, SITHBIN_F_GRIP=29, SITHBIN_S_LIGHT=33, SITHBIN_S_DARK=34,
    SITHBIN_FORCEMANA=14, SITHBIN_SHIELDS=60, SITHBIN_SUPERSHIELDS=61, SITHBIN_ALIGNMENT=62
};
#define SITH_AF_IMMOBILE 0x40000u
#define BOT_FOOT_HEIGHT 0.120114f
#define BOT_DIAGONAL_GAIN 1.2206556f
#define BOT_DIAGONAL_ANGLE 0.78539816f
#define BOT_DEG 57.2957795f
#define BOT_NODES 64
#define BOT_EDGES 16
#define BOT_PATH 64
#define BOT_RUNJUMPS 64

static int g_bt_JUMP_MARGIN = 1;
static int g_bt_THERMALS = 0;
static int g_bt_MINES = 0;
static int g_bt_ALWAYS_RUN = 1;
static int g_bt_SPEED_UPKEEP = 1;
static int g_bt_ABSORB_RESERVE = 1;
#define BT_ON(flag) (g_bt_##flag)
static flex_t g_bt_val_VALUE_WEAPON = 4.0f;
static flex_t g_bt_val_VALUE_CONC = 14.0f;
static flex_t g_bt_val_VALUE_RAIL = 12.0f;
static flex_t g_bt_val_VALUE_REPEATER = 8.0f;
#define BT(name) (g_bt_val_##name)

static int runJumpDropped[4];
static SithThing *sithPlayer_g_pLocalPlayerThing = NULL;

static struct {
    char name[32];
    SithWorld *world;
    int graphDone, nNodes, graphEdges, goal, routeCount, routePos, route[BOT_PATH];
    int followingRoute, routeMode, routeAim, moveRun, moveBoost;
    int elite, sabersOnly, competitiveForce, forceEnabled;
    int forceBin, forceAvoid, forceCancel, speedWhy, targetSlot;
    int armItem, armNode, armDirect;
    flex_t now, frameDt, physicsStep, nextPlan, nextForce, nextSpeedProbe, forceStart, forceUntil;
    flex_t axes[INPUT_FUNC_MAX];
    unsigned char keys[INPUT_FUNC_MAX];
    BotNode nodes[BOT_NODES];
    BotNode armContact;
    struct { flex_t speedNo[6]; } tele;
} bot;

static struct {
    int ctf, objective;
    int runCursor, runCount, runPhase, runFrom, runTo, runActive, runSalvage, runHeld;
    int runAir, runLogged, runFlight, runUpgradedForce, runWeaveSide;
    int seekingSurface, crossingEntry;
    int liftForNode[BOT_NODES];
    int unavailable[BOT_NODES];
    unsigned char itemPrevDisabled[BOT_NODES];
    uint32_t itemGuid[BOT_NODES];
    flex_t unavailableAt[BOT_NODES];
    flex_t waitUntil, waterExitUntil, runSeen, runUntil, runRelease, runHealth, runSpedAt;
    BotRunJump runEdges[BOT_RUNJUMPS];
} nav;

static struct {
    struct { int mode, weapon, resource; } policy;
} companion;

static flex_t g_inv[128];
static int g_invAvail[128];
static int g_invActive[128];
static flex_t g_enemyDist = 10.0f;
static int g_hasLOS = 1;
static int g_gunSafe = 1;
static int g_walkableOk = 1;

/* Synthetic geometry controller for RunJump & HighGround tests */
static SithSector g_drySec = {0, 1};
static int g_geomMode = 0;
/* Mode 0: flat gap (floor at x<=0.2 and x>=g_farStart, abyss in between) */
/* Mode 1: uphill ramp behind x=0 (floor.z = g_aZ + g_rampSlope * x for x<=0.1, abyss in (0.1, g_farStart), far ledge at z=g_bZ for x>=g_farStart) */
/* Mode 2: alcove with back wall at x=g_wallX, floor at z=g_bZ for x>=g_farStart (abyss in (0.2, g_farStart)) */
/* Mode 3: broad flat ledge with cliff behind x=g_farEnd */
static flex_t g_aZ = BOT_FOOT_HEIGHT;
static flex_t g_bZ = BOT_FOOT_HEIGHT;
static flex_t g_rampSlope = 0.0f;
static flex_t g_farStart = 1.6f;
static flex_t g_farEnd = 1e9f;
static flex_t g_wallX = 1e9f;
static int g_directMoveCalls = 0;
static int g_requestedForceBin = -1;
static flex_t g_pathDist[BOT_NODES];

static flex_t Bot_Min(flex_t a, flex_t b) { return a < b ? a : b; }
static flex_t Bot_Max(flex_t a, flex_t b) { return a > b ? a : b; }
static flex_t Bot_Clamp(flex_t v, flex_t a, flex_t b) { return Bot_Min(b, Bot_Max(a, v)); }
static rdVector3 Bot_Sub(rdVector3 a, rdVector3 b) { return (rdVector3){a.x-b.x, a.y-b.y, a.z-b.z}; }
static rdVector3 Bot_Mix(rdVector3 a, rdVector3 b, flex_t t) {
    return (rdVector3){a.x+(b.x-a.x)*t, a.y+(b.y-a.y)*t, a.z+(b.z-a.z)*t};
}
static flex_t Bot_Dot(rdVector3 a, rdVector3 b) { return a.x*b.x + a.y*b.y + a.z*b.z; }
static flex_t Bot_Horizontal(rdVector3 a) { return sqrtf(a.x*a.x + a.y*a.y); }
static flex_t Bot_Distance(rdVector3 a, rdVector3 b) {
    rdVector3 d = Bot_Sub(a, b);
    return sqrtf(d.x*d.x + d.y*d.y + d.z*d.z);
}
static int Bot_SectorSafe(SithSector *s) { return s && !(s->flags & SITH_SECTOR_FALLDEATH); }
static int Bot_ThingCount(void) { return bot.world ? bot.world->numThings : 0; }
static flex_t sithInventory_GetInventory(SithThing *self, int bin) { (void)self; return (bin>=0 && bin<128) ? g_inv[bin] : 0; }
static int sithInventory_IsInventoryAvailable(SithThing *self, int bin) { (void)self; return (bin>=0 && bin<128) ? g_invAvail[bin] : 0; }
static int sithInventory_IsInventoryActivated(SithThing *self, int bin) { (void)self; return (bin>=0 && bin<128) ? g_invActive[bin] : 0; }
static BotPickupKind Bot_PickupType(const SithThing *it) {
    return (BotPickupKind){it->testPickupKind, it->testPickupBin, it->testPickupAmmo, it->testPickupCap};
}
static int Bot_FailedDive(const SithThing *it) { (void)it; return 0; }
static int Bot_Starved(SithThing *self) { (void)self; return 0; }
static int Bot_UsesAmmo(SithThing *self, int bin) { (void)self; (void)bin; return 0; }
static flex_t Bot_ItemRespawnETA(int idx) { (void)idx; return 1e9f; }
static flex_t Bot_PackValue(SithThing *self, SithThing *it) { (void)self; (void)it; return 0; }
static flex_t Bot_ForceCost(SithThing *self, int bin) {
    (void)self;
    if (bin == SITHBIN_F_ABSORB) return 200.0f;
    return 20.0f;
}
static int Bot_ForceReady(SithThing *self, int bin, flex_t mana) {
    return bot.forceEnabled && sithInventory_GetInventory(self, bin) >= 1.0f &&
           sithInventory_GetInventory(self, SITHBIN_FORCEMANA) >= mana;
}
static int Bot_RequestForce(SithThing *self, int bin, flex_t hold, int target) {
    (void)self; (void)target;
    bot.forceBin = bin;
    bot.forceStart = bot.now;
    bot.forceUntil = bot.now + hold;
    g_requestedForceBin = bin;
    return 1;
}
static int Bot_EnemyWithin(SithThing *self, flex_t dist) { (void)self; return g_enemyDist <= dist; }
static int Bot_AbsorbDown(SithThing *self) { (void)self; return !g_invActive[SITHBIN_F_ABSORB]; }
static int Bot_NavigationWaiting(SithThing *self) { (void)self; return 0; }
static int Bot_ActuallyOnWaterSurface(SithThing *self) { (void)self; return 0; }
static int Bot_SectorLethalTrap(SithThing *self, rdVector3 p, SithSector *s) { (void)self; (void)p; (void)s; return 0; }
static int Bot_NearLethalDropDir(SithThing *self, rdVector3 p, SithSector *s, rdVector3 dir, flex_t d) {
    (void)self; (void)p; (void)s; (void)dir; (void)d; return 0;
}
static int Bot_NearLethalDrop(SithThing *self, rdVector3 p, SithSector *s, flex_t d) {
    (void)self; (void)p; (void)s; (void)d; return 0;
}
static int Bot_UnplannedCliffOrWaterDropEx(SithThing *self, rdVector3 p, SithSector *s, rdVector3 dir, flex_t d, int a, flex_t m) {
    (void)self; (void)p; (void)s; (void)dir; (void)d; (void)a; (void)m; return 0;
}
static int Bot_RunSafe(SithThing *self, rdVector3 dir, int allowDrop) { (void)self; (void)dir; (void)allowDrop; return 1; }
static int Bot_RunAllowed(SithThing *self, rdVector3 dir, int allowDrop) { (void)self; (void)dir; (void)allowDrop; return 1; }
static int Bot_GroundCorridor(SithThing *self, rdVector3 dir, int a, flex_t d, int s, rdVector3 *blk) {
    (void)self; (void)dir; (void)a; (void)d; (void)s; (void)blk; return 1;
}
static int Bot_SupplySwimRunway(SithThing *self) { (void)self; return 1; }
static int sithCollision_HasLOS(SithThing *a, SithThing *b, int f) { (void)a; (void)b; (void)f; return g_hasLOS; }
static int Bot_GunSafe(SithThing *a, SithThing *b, const BotGunShot *s, flex_t m) { (void)a; (void)b; (void)s; (void)m; return g_gunSafe; }
static flex_t Bot_SafeForceJumpMinHold(void) { return 0.19f; }
static int Bot_RegJumpFailCount(int from, int to) { (void)from; (void)to; return 0; }
static int Bot_PlanUpgradedRunForceJump(SithThing *self, const BotRunJump *plan, const BotNode *a, const BotNode *b, flex_t *h) {
    (void)self; (void)plan; (void)a; (void)b; (void)h; return 0;
}
static void Bot_RunSurfBuild(SithThing *self, int i, int jumpRank) { (void)self; (void)i; (void)jumpRank; }
static int Bot_RunDiveSolve(SithThing *self, const BotNode *a, BotNode *b, int sr, int sp, BotRunJump *p) {
    (void)self; (void)a; (void)b; (void)sr; (void)sp; (void)p; return 0;
}
static int RunJump_SurfMove(SithThing *self, BotRunJump *plan, BotNode *a, BotNode *b) {
    (void)self; (void)plan; (void)a; (void)b; return 0;
}
static int RunJump_SafeStep(SithThing *self, const BotNode *a, rdVector3 dir, flex_t dist) {
    (void)self; (void)a; (void)dir; (void)dist; return 1;
}
static void RunJump_Fail(SithThing *self, BotRunJump *plan, const char *why, flex_t sec) {
    (void)self; (void)plan; (void)why; (void)sec;
    nav.runPhase = 0; nav.runActive = 0;
}
static void Bot_Aim(SithThing *self, rdVector3 target, int combat) {
    (void)combat;
    rdVector3 d = Bot_Sub(target, self->position); d.z = 0;
    flex_t h = Bot_Horizontal(d);
    if (h > 1e-4f) { self->orient.lvec = (rdVector3){d.x/h, d.y/h, 0}; }
}
static int Bot_NavDirectMove(SithThing *self, rdVector3 target, int swim) {
    (void)self; (void)target; (void)swim;
    g_directMoveCalls++;
    return 1;
}
static void Bot_ThrustAxes(SithThing *self, rdVector3 dir, int boost) { (void)self; (void)dir; (void)boost; }
static void Bot_Move(SithThing *self, rdVector3 dir, int swim) { (void)self; (void)dir; (void)swim; }

static SithSector *Bot_SectorAt(rdVector3 *p, SithSector *hint) {
    (void)p;
    return hint ? hint : &g_drySec;
}

static int Bot_Floor(rdVector3 p, SithSector *sec, flex_t maxDrop, rdVector3 *standing, SithSector **support) {
    (void)sec;
    flex_t fz = -999.0f;
    if (g_geomMode == 0 || g_geomMode == 2 || g_geomMode == 3) {
        if (p.x <= 0.25f) fz = g_aZ;
        else if (p.x >= g_farStart && p.x <= g_farEnd) fz = g_bZ;
    } else if (g_geomMode == 1) {
        if (p.x <= 0.15f) fz = g_aZ + g_rampSlope * p.x;
        else if (p.x >= g_farStart && p.x <= g_farEnd) fz = g_bZ;
    }
    if (fz < -900.0f) return 0;
    flex_t drop = p.z - (fz - BOT_FOOT_HEIGHT);
    if (drop < 0.0f || drop > maxDrop) return 0;
    if (standing) *standing = (rdVector3){p.x, p.y, fz};
    if (support) *support = &g_drySec;
    return 1;
}

static int Bot_Clear(SithThing *self, SithSector *sec, rdVector3 from, rdVector3 to, flex_t r, int staticOnly) {
    (void)self; (void)sec; (void)from; (void)staticOnly;
    if (to.x + r > g_wallX) return 0;
    return 1;
}

static int Bot_WaterClear(SithSector *sec, rdVector3 from, rdVector3 to, flex_t r) {
    (void)sec;
    /* Back wall at x == g_wallX */
    if (to.x + r >= g_wallX && from.x < g_wallX) return 0;
    return 1;
}

static int Bot_WalkableSpan(BotNode *a, BotNode *b, int *drop, flex_t tol) {
    (void)tol;
    if (drop) *drop = 0;
    if (!g_walkableOk) return 0;
    if (g_geomMode == 1 && a->pos.x <= 0.15f && b->pos.x <= 0.15f) {
        flex_t h = Bot_Horizontal(Bot_Sub(b->pos, a->pos));
        flex_t slope = h > 1e-4f ? fabsf(b->pos.z - a->pos.z) / h : 0.0f;
        return slope <= 0.65f;
    }
    return fabsf(a->pos.z - b->pos.z) <= 0.25f;
}

static void Bot_PathDistances(SithThing *self, int start, flex_t *dist, int *parent) {
    (void)self; (void)start;
    for (int i = 0; i < bot.nNodes; i++) {
        dist[i] = g_pathDist[i];
        parent[i] = -1;
    }
}

static void Bot_AddEdge(int from, int to, int mode) {
    BotNode *n = &bot.nodes[from];
    if (n->nEdges >= BOT_EDGES) return;
    BotEdge *e = &n->edges[n->nEdges++];
    e->to = to;
    e->drop = (uint16_t)mode;
    e->c3Doors = 0;
    e->cost = Bot_Distance(n->pos, bot.nodes[to].pos) + (mode == BOT_ROUTE_RUNJUMP ? 1.0f : 0.0f);
    bot.graphEdges++;
}

''' + extracted + r'''

static void init_self(SithThing *self, SithWorld *world, SithThing *things, int nThings) {
    memset(self, 0, sizeof(*self));
    memset(world, 0, sizeof(*world));
    memset(&bot, 0, sizeof(bot));
    memset(&nav, 0, sizeof(nav));
    memset(&companion, 0, sizeof(companion));
    memset(g_inv, 0, sizeof(g_inv));
    memset(g_invAvail, 0, sizeof(g_invAvail));
    memset(g_invActive, 0, sizeof(g_invActive));
    strcpy(bot.name, "v155_test");
    world->gravity = 4.0f;
    world->numThings = nThings;
    world->aThings = things;
    bot.world = world;
    bot.physicsStep = 1.0f / 150.0f;
    bot.frameDt = 1.0f / 30.0f;
    bot.now = 10.0f;
    bot.forceBin = -1;
    bot.targetSlot = -1;
    bot.elite = 1;
    bot.competitiveForce = 1;
    bot.forceEnabled = 1;
    self->moveSize = 0.065f;
    self->sector = &g_drySec;
    self->attach_flags = SITH_ATTACH_SURFACE;
    self->orient.lvec = (rdVector3){1.0f, 0.0f, 0.0f};
    self->orient.rvec = (rdVector3){0.0f, -1.0f, 0.0f};
    self->physicsParams.surfDrag = 3.0f;
    self->physicsParams.airDrag = 0.5f;
    self->actorParams.health = 100.0f;
    self->actorParams.maxThrust = 2.0f;
    self->actorParams.jumpSpeed = 1.5f;
    sithPlayer_g_pLocalPlayerThing = self;
    g_enemyDist = 10.0f;
    g_hasLOS = 1;
    g_gunSafe = 1;
    g_walkableOk = 1;
    g_geomMode = 0;
    g_aZ = BOT_FOOT_HEIGHT;
    g_bZ = BOT_FOOT_HEIGHT;
    g_rampSlope = 0.0f;
    g_farStart = 1.6f;
    g_farEnd = 1e9f;
    g_wallX = 1e9f;
    g_directMoveCalls = 0;
    g_requestedForceBin = -1;
}

static void test_1_prefilter_and_high_value_priority(void) {
    SithThing self, things[2];
    SithWorld world;
    memset(things, 0, sizeof(things));
    init_self(&self, &world, things, 2);

    /* Thing 0 = active Concussion Rifle (high-value respawn item) */
    things[0].type = SITH_THING_ITEM;
    things[0].testPickupKind = BOT_ITEM_WEAPON;
    things[0].testPickupBin = SITHBIN_CONCUSSION_RIFLE;
    things[0].testPickupAmmo = SITHBIN_POWER;
    things[0].testPickupCap = 500.0f;

    g_inv[SITHBIN_F_SPEED] = 4.0f;
    g_inv[SITHBIN_F_JUMP] = 4.0f;
    g_inv[SITHBIN_FORCEMANA] = 400.0f;

    g_geomMode = 0;
    g_aZ = BOT_FOOT_HEIGHT;
    g_bZ = BOT_FOOT_HEIGHT;
    g_farStart = 1.75f;
    g_farEnd = 1e9f;
    g_wallX = 1e9f;

    /* Node 0 is launch node at x=0. Nodes 1..40 are mediocre early-index dry nodes
       offset at y=+2.0..+2.8 (well outside 0.85u of node 45's Concussion Rifle;
       would exhaust old floorChecks>=28 cap before reaching node 45!). */
    bot.graphDone = 1;
    bot.nNodes = 46;
    bot.nodes[0] = (BotNode){.pos={0.0f, 0.0f, BOT_FOOT_HEIGHT}, .sector=&g_drySec, .item=-1};
    g_pathDist[0] = 0.0f;
    for (int j = 1; j <= 40; j++) {
        bot.nodes[j] = (BotNode){.pos={2.2f, 2.0f + 0.02f * (flex_t)j, BOT_FOOT_HEIGHT}, .sector=&g_drySec, .item=-1};
        g_pathDist[j] = 9.5f; /* horiz ~3.0, minDetour=2.2*3.0+2.5=9.1, saving ~6.5 */
    }
    for (int j = 41; j <= 44; j++) {
        bot.nodes[j] = (BotNode){.pos={0.2f, 0.0f, BOT_FOOT_HEIGHT}, .sector=&g_drySec, .item=-1};
        g_pathDist[j] = 0.2f;
    }
    /* Node 45 sits AFTER 40 candidates, holds Concussion Rifle, with detour=5.8 (< old 2.2*2.2+2.5=7.34
       but >= new high-value minDetour 1.65*2.2+1.4=5.03!) and gets +4.5 highVal saving boost (saving=8.1 > 6.5)! */
    bot.nodes[45] = (BotNode){.pos={2.2f, 0.0f, BOT_FOOT_HEIGHT}, .sector=&g_drySec, .item=0};
    g_pathDist[45] = 5.8f;

    /* Tick 1: Stage A ranks top 24 + Stage B populates rjBest[0]=45 (not starved!) */
    Bot_RunJumpBuildStep(&self);
    assert(nav.runCursor == 0);
    /* Tick 2: solves node 45 first (highest boosted saving) */
    Bot_RunJumpBuildStep(&self);
    assert(nav.runCount >= 1);
    int found45 = 0;
    for (int e = 0; e < bot.nodes[0].nEdges; e++) {
        if (bot.nodes[0].edges[e].to == 45 && bot.nodes[0].edges[e].drop == BOT_ROUTE_RUNJUMP) {
            found45 = 1;
            /* Instant !force plan gets +0.35f cost instead of +1.0f! */
            flex_t expected = Bot_Distance(bot.nodes[0].pos, bot.nodes[45].pos) + 0.35f;
            assert(fabsf(bot.nodes[0].edges[e].cost - expected) < 0.01f);
        }
    }
    assert(found45 == 1);
    int found45Plan = 0;
    for (int i = 0; i < nav.runCount; i++) {
        if (nav.runEdges[i].from == 0 && nav.runEdges[i].to == 45 &&
            nav.runEdges[i].sped == 1 && nav.runEdges[i].force == 0)
            found45Plan = 1;
    }
    assert(found45Plan == 1);
    printf("[PASS] v155 Test 1: 2-stage top-24 pre-filter prevents starvation, high-value Conc alcove prioritized & +0.35 edge cost\n");
}

static void test_2_speed_jump_priority_uphill_ramp_and_dual_plan(void) {
    SithThing self, things[1];
    SithWorld world;
    init_self(&self, &world, things, 0);
    g_inv[SITHBIN_F_SPEED] = 4.0f;
    g_inv[SITHBIN_F_JUMP] = 4.0f;
    g_inv[SITHBIN_FORCEMANA] = 400.0f;

    /* 2a. Level 1.85u gap: plain sped=0 (~0.95u) cannot make it, straight sped=1 boost=0 force=0 CAN! */
    g_geomMode = 0;
    g_aZ = BOT_FOOT_HEIGHT; g_bZ = BOT_FOOT_HEIGHT;
    g_farStart = 1.45f; g_farEnd = 1e9f; g_wallX = 1e9f;
    BotNode a = {.pos={0.0f, 0.0f, BOT_FOOT_HEIGHT}, .sector=&g_drySec};
    BotNode b = {.pos={1.85f, 0.0f, BOT_FOOT_HEIGHT}, .sector=&g_drySec};
    BotRunJump plan = {0};
    assert(Bot_RunJumpSolve(&self, &a, &b, 4, 4, &plan) == 1);
    assert(plan.force == 0 && "Must prioritize instant Force-Speed regular jump over charged Force Jump");
    assert(plan.sped == 1);
    assert(plan.boost == 0 && "Straight Force-Speed sprint tested before diagonal strafe-sprint");

    /* 2b. Uphill ramp (slope=0.50 > old 0.35 limit, <= new 0.62 limit) launching onto elevated dz=+0.45u ledge:
       flat regular jump apex is 1.6^2/(2*4)=0.32u (< 0.45u, impossible!), but ramp vel.z lift lets sped=1 force=0 clear it! */
    g_geomMode = 1;
    g_rampSlope = 0.50f;
    g_aZ = BOT_FOOT_HEIGHT;
    g_bZ = BOT_FOOT_HEIGHT + 0.45f;
    g_farStart = 1.50f;
    BotNode bUp = {.pos={2.00f, 0.0f, g_bZ}, .sector=&g_drySec};
    assert(RunJump_Runway(&a, (rdVector3){1, 0, 0}, 1.2f) == 1);
    memset(&plan, 0, sizeof(plan));
    assert(Bot_RunJumpSolve(&self, &a, &bUp, 4, 4, &plan) == 1);
    assert(plan.force == 0 && plan.sped == 1 && "Uphill ramp velocity lift solves elevated vault with force=0!");

    /* Verify flat runway (slope=0) cannot clear dz=+0.45 with plain jump (needs force=1) */
    g_rampSlope = 0.0f;
    memset(&plan, 0, sizeof(plan));
    assert(Bot_RunJumpSolve(&self, &a, &bUp, 4, 4, &plan) == 1);
    assert(plan.force == 1 && "Flat runway cannot clear dz=+0.45 with regular jump; falls back cleanly to force=1");

    /* 2c. Dual-state Bot_RunJumpPlan selection */
    nav.runCount = 2;
    nav.runEdges[0] = (BotRunJump){.from=0, .to=1, .speedRank=4, .jumpRank=4, .sped=0, .force=1, .hold=0.6f};
    nav.runEdges[1] = (BotRunJump){.from=0, .to=1, .speedRank=4, .jumpRank=4, .sped=1, .force=0, .hold=0.0f};
    self.actorParams.extraSpeed = 0.0f;
    g_inv[SITHBIN_FORCEMANA] = 100.0f;
    assert(Bot_RunJumpPlan(&self, 0, 1) == &nav.runEdges[1] && "Prefer instant sped=1 force=0 over sped=0 force=1 when Speed ready");
    g_inv[SITHBIN_FORCEMANA] = 10.0f;
    assert(Bot_RunJumpPlan(&self, 0, 1) == &nav.runEdges[0] && "Fall back to sped=0 force=1 when out of Speed mana");
    self.actorParams.extraSpeed = 2.5f;
    assert(Bot_RunJumpPlan(&self, 0, 1) == &nav.runEdges[1] && "When Speed active, pick sped=1 plan");
    /* Same force tier (both force=0) & !active -> prefer zero-mana sped=0 */
    self.actorParams.extraSpeed = 0.0f;
    g_inv[SITHBIN_FORCEMANA] = 200.0f;
    nav.runEdges[0].force = 0;
    assert(Bot_RunJumpPlan(&self, 0, 1) == &nav.runEdges[0] && "Within force=0 tier, prefer zero-mana sped=0");

    printf("[PASS] v155 Test 2: Force-Speed+RegularJump priority, 0.50 uphill ramp vault (force=0) & dual-state Bot_RunJumpPlan\n");
}

static void test_3_alcove_wall_arrest_broad_overshoot_and_landed_ok(void) {
    SithThing self, things[1];
    SithWorld world;
    init_self(&self, &world, things, 0);

    /* 3a. Alcove back-wall arrest: jump toward b at x=2.0, alcove floor starts at x=1.65,
       vertical back wall sits at x=2.35 (stops fast horizontal parabola in midair over alcove floor!). */
    g_geomMode = 2;
    g_aZ = BOT_FOOT_HEIGHT;
    g_bZ = BOT_FOOT_HEIGHT;
    g_farStart = 1.65f;
    g_farEnd = 2.40f;
    g_wallX = 2.35f;
    BotNode a = {.pos={0.0f, 0.0f, g_aZ}, .sector=&g_drySec};
    BotNode b = {.pos={2.00f, 0.0f, g_bZ}, .sector=&g_drySec};
    flex_t vFast = 3.2f, thrustFast = 4.5f;
    /* Without wall arrest, parabola reaches ~2.7u and slams wall at x=2.35 while airborne; Case B accepts! */
    assert(RunJump_Sweep(&self, &a, &b, vFast, 1.6f, thrustFast) == 1);

    /* Exterior cliff face BEFORE alcove lip (wall at x=1.40, floor only starts at x=1.65): MUST REJECT! */
    g_wallX = 1.40f;
    assert(RunJump_Sweep(&self, &a, &b, vFast, 1.6f, thrustFast) == 0);

    /* 3b. Broad flat ledge overshoot: target at x=1.80, fast Force-Speed plain jump reaches ~2.65u (along = length + 0.85 <= length + 1.15).
       Safe floor extends to x=5.0 -> RunJump_LiftEx(sped=1) & RunJump_Sweep ACCEPT! */
    g_geomMode = 3;
    g_wallX = 1e9f;
    g_farStart = 1.40f;
    g_farEnd = 5.00f;
    BotNode bBroad = {.pos={1.80f, 0.0f, g_bZ}, .sector=&g_drySec};
    int force = -1; flex_t hold = -1.0f, secs = 0.0f;
    assert(RunJump_LiftEx(&self, 3.0f, 1.6f, 4.5f, 1.80f, 0.0f, 4, 1, 0, 1, &force, &hold, &secs) == 1 && force == 0);
    /* Stock 9-arg RunJump_Lift wrapper still solves standard regular jump cleanly */
    assert(RunJump_Lift(&self, 1.33f, 2.0f, 1.0f, 0.0f, 0, &force, &hold, &secs) == 1 && force == 0);
    assert(RunJump_Sweep(&self, &a, &bBroad, 3.0f, 1.6f, 4.5f) == 1);
    /* If cliff sits right behind landing (farEnd=2.70 so coast falls off cliff): MUST REJECT! */
    g_farEnd = 2.70f;
    assert(RunJump_Sweep(&self, &a, &bBroad, 3.0f, 1.6f, 4.5f) == 0);

    /* 3c. RunJump_LandedOk accepts walkable overshoot up to 1.45u, rejects non-walkable or > 1.45u */
    BotRunJump plan = {.dive = 0};
    self.position = (rdVector3){3.05f, 0.0f, g_bZ + 0.05f}; /* miss = 1.25u from bBroad(1.80) */
    g_walkableOk = 1;
    assert(RunJump_LandedOk(&self, &plan, &bBroad, 1.25f, 0.05f, 0, 0) == 1);
    g_walkableOk = 0;
    assert(RunJump_LandedOk(&self, &plan, &bBroad, 1.25f, 0.05f, 0, 0) == 0);
    g_walkableOk = 1;
    assert(RunJump_LandedOk(&self, &plan, &bBroad, 1.50f, 0.05f, 0, 0) == 0);

    printf("[PASS] v155 Test 3: Alcove back-wall arrest, broad-ledge overshoot (coast-guarded) & RunJump_LandedOk\n");
}

static void test_4_rolling_entry_speed_upkeep_item_value_and_high_ground(void) {
    SithThing self, enemy, things[4];
    SithWorld world;
    memset(things, 0, sizeof(things));
    init_self(&self, &world, things, 4);

    /* 4a. Rolling momentum entry in Bot_RunJumpMove phase 0 for instant !force jump */
    bot.nNodes = 2;
    bot.nodes[0] = (BotNode){.pos={0.0f, 0.0f, BOT_FOOT_HEIGHT}, .sector=&g_drySec, .item=-1};
    bot.nodes[1] = (BotNode){.pos={2.2f, 0.0f, BOT_FOOT_HEIGHT}, .sector=&g_drySec, .item=-1};
    nav.runCount = 1;
    nav.runEdges[0] = (BotRunJump){
        .from=0, .to=1, .speedRank=4, .jumpRank=4,
        .speed=2.6f, .hold=0.0f, .runway=0.90f, .sprint=0.45f, .seconds=0.70f,
        .runDir={1, 0, 0}, .sped=1, .force=0, .dive=0, .walk=0
    };
    g_inv[SITHBIN_F_SPEED] = 4.0f;
    g_inv[SITHBIN_F_JUMP] = 4.0f;
    g_inv[SITHBIN_FORCEMANA] = 400.0f;
    self.actorParams.extraSpeed = 2.5f;
    /* Approaching at 90% speed, along=-0.15 (way past -0.55*runway=-0.495!), lat=0.05 */
    self.position = (rdVector3){-0.15f, 0.05f, BOT_FOOT_HEIGHT};
    self.physicsParams.vel = (rdVector3){2.35f, 0.0f, 0.0f};
    self.orient.lvec = (rdVector3){1.0f, 0.0f, 0.0f};
    g_directMoveCalls = 0;
    Bot_RunJumpMove(&self, 0, 1);
    assert(nav.runPhase == 1 && "Rolling entry must transition directly to Phase 1 without reversing!");
    assert(g_directMoveCalls == 0);

    /* 4b. Bot_TryMovementSpeed: allow on pre-runway sped=1 RunJump + gun-mode Jump-only reserve */
    memset(bot.keys, 0, sizeof(bot.keys));
    nav.runPhase = 0; nav.runFrom = 1; nav.runTo = 2;
    bot.followingRoute = 1; bot.routeMode = BOT_ROUTE_RUNJUMP;
    bot.routePos = 0; bot.routeCount = 1; bot.route[0] = 1;
    self.actorParams.extraSpeed = 0.0f;
    bot.axes[INPUT_FUNC_FORWARD] = 1.0f;
    bot.forceBin = -1; bot.nextForce = 0; bot.nextSpeedProbe = 0;
    g_inv[SITHBIN_JEDI_RANK] = 8.0f;
    g_inv[SITHBIN_FORCEMANA] = 45.0f; /* >= 20+20 (gunLowReserve), < 20+20+20 */
    bot.sabersOnly = 0;
    g_enemyDist = 5.0f;
    Bot_TryMovementSpeed(&self);
    assert(bot.forceBin == SITHBIN_F_SPEED && "Pre-runway sped=1 RunJump + gunLowReserve allows Speed at 45 mana!");

    /* With enemy close (1.8u <= 2.2u), 45 mana must keep Pull reserve (block Speed) */
    bot.forceBin = -1; bot.nextSpeedProbe = 0;
    g_enemyDist = 1.8f;
    Bot_TryMovementSpeed(&self);
    assert(bot.forceBin == -1 && "Close enemy keeps full Jump+Pull reserve");

    /* Non-sped RunJump still blocks Speed in Bot_TryMovementSpeed */
    g_enemyDist = 5.0f;
    g_inv[SITHBIN_FORCEMANA] = 200.0f;
    nav.runEdges[0].sped = 0;
    bot.forceBin = -1; bot.nextSpeedProbe = 0;
    Bot_TryMovementSpeed(&self);
    assert(bot.forceBin == -1 && "Non-sped RunJump must not trigger Speed upkeep");

    /* 4c. Bot_ItemValue elevated power-alcove & Concussion ammo top-up */
    self.position = (rdVector3){0.0f, 0.0f, 0.0f};
    self.actorParams.health = 80.0f;
    /* Thing 0: ground Concussion Rifle; Thing 1: elevated Concussion Rifle; Thing 2: elevated fullshield */
    things[0] = (SithThing){.type=SITH_THING_ITEM, .position={1,0,0.0f}, .testPickupKind=BOT_ITEM_WEAPON,
                            .testPickupBin=SITHBIN_CONCUSSION_RIFLE, .testPickupAmmo=SITHBIN_POWER, .testPickupCap=500.0f};
    things[1] = (SithThing){.type=SITH_THING_ITEM, .position={1,0,0.65f}, .testPickupKind=BOT_ITEM_WEAPON,
                            .testPickupBin=SITHBIN_CONCUSSION_RIFLE, .testPickupAmmo=SITHBIN_POWER, .testPickupCap=500.0f};
    things[2] = (SithThing){.type=SITH_THING_ITEM, .position={1,0,0.65f}, .testPickupKind=BOT_ITEM_SHIELD,
                            .testPickupBin=SITHBIN_SHIELDS, .testPickupAmmo=0, .testPickupCap=200.0f};
    g_inv[SITHBIN_CONCUSSION_RIFLE] = 1.0f;
    g_invAvail[SITHBIN_CONCUSSION_RIFLE] = 1;
    g_inv[SITHBIN_POWER] = 120.0f; /* < 250 */
    flex_t vGroundConc = Bot_ItemValue(&self, 0);
    flex_t vElevConc = Bot_ItemValue(&self, 1);
    assert(vGroundConc >= 6.49f && "Holding Conc with <250 power values active concrife >= 6.5");
    assert(vElevConc >= 6.5f * 1.24f && "Elevated active concrife gets 1.25x multiplier");
    g_inv[SITHBIN_POWER] = 300.0f;
    assert(Bot_ItemValue(&self, 0) < 2.0f && "Full power (>=250) does not inflate concrife ammo pickup");
    g_inv[SITHBIN_SHIELDS] = 60.0f; /* < 120: base=5.0, elevated=6.25 */
    assert(fabsf(Bot_ItemValue(&self, 2) - 6.25f) < 0.01f);
    g_inv[SITHBIN_SHIELDS] = 150.0f; /* >= 120: base=2.0, NO 1.25x boost */
    assert(fabsf(Bot_ItemValue(&self, 2) - 2.0f) < 0.01f);

    /* 4d. Bot_HighGroundAnchorActive upgraded gates */
    memset(&enemy, 0, sizeof(enemy));
    enemy.actorParams.health = 100.0f;
    BotGunShot shot = {.floorAim = 0, .beam = 0};
    self.position = (rdVector3){0.0f, 0.0f, 0.80f};
    enemy.position = (rdVector3){1.15f, 0.0f, 0.10f}; /* dz=0.70 >= 0.65, hDist=1.15 >= 1.05 */
    self.actorParams.health = 48.0f;
    g_inv[SITHBIN_SHIELDS] = 30.0f; /* effHp=78 >= 75 */
    g_inv[SITHBIN_POWER] = 100.0f;
    g_inv[SITHBIN_ENERGY] = 40.0f;
    assert(Bot_HighGroundAnchorActive(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 1.35f, &shot) == 1);
    /* Stormtrooper rifle anchors at dz >= 0.45 with energy >= 30 */
    assert(Bot_HighGroundAnchorActive(&self, &enemy, SITHBIN_STORMTROOPER_RIFLE, 1.35f, &shot) == 1);
    /* Lower dz=0.40 (< 0.65 and < 0.45): hDist=1.15 < 1.35 rejects Conc, and dz < 0.45 rejects Rifle */
    enemy.position = (rdVector3){1.15f, 0.0f, 0.40f};
    assert(Bot_HighGroundAnchorActive(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 1.22f, &shot) == 0);
    enemy.position = (rdVector3){2.00f, 0.0f, 0.40f};
    assert(Bot_HighGroundAnchorActive(&self, &enemy, SITHBIN_STORMTROOPER_RIFLE, 2.04f, &shot) == 0);
    assert(Bot_HighGroundAnchorActive(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 2.04f, &shot) == 1);
    /* Low HP (< 45) still yields high ground */
    self.actorParams.health = 42.0f;
    g_inv[SITHBIN_SHIELDS] = 100.0f;
    assert(Bot_HighGroundAnchorActive(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 2.04f, &shot) == 0);

    printf("[PASS] v155 Test 4: Rolling RunJump entry, Speed upkeep/reserve, elevated power-alcove ItemValue & HighGroundAnchorActive\n");
}

int main(void) {
    test_1_prefilter_and_high_value_priority();
    test_2_speed_jump_priority_uphill_ramp_and_dual_plan();
    test_3_alcove_wall_arrest_broad_overshoot_and_landed_ok();
    test_4_rolling_entry_speed_upkeep_item_value_and_high_ground();
    printf("ALL v155 UNIT TESTS PASSED!\n");
    return 0;
}
'''

    with tempfile.TemporaryDirectory(prefix="v155-unit-") as tmp:
        c_path = Path(tmp) / "test_v155_units.c"
        bin_path = Path(tmp) / "test_v155_units"
        c_path.write_text(harness)
        subprocess.run(
            ["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             str(c_path), "-lm", "-o", str(bin_path)],
            check=True,
        )
        subprocess.run([str(bin_path)], check=True)


if __name__ == "__main__":
    build_and_run(_parse_src())
