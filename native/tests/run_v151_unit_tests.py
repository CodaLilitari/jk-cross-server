#!/usr/bin/env python3
"""Standalone C unit test suite for Candidate v151 fixes compiled with -Wall -Wextra -Werror.

Extracts the exact production functions from src/AI/
(jkBot.c, jkBotNavigation.inc, jkBotNavigate.inc, jkBotRunJump.inc, jkBotOrdnance.inc)
on either v151-src or jkweb-v151-src and verifies all 4 v151 fixes:
  1. 3D-aimed lift activation & on-deck micro-step (Bot_LiftOnDeck, Bot_LiftPress, Bot_Aim):
     verifies moving lift 3DO top-face raycast + deck AABB, full 3D yaw+pitch aiming from
     eye to wall switch (m2 button 970 below eye.z), on-deck Bot_ThrustAxes fallback when
     Bot_NavDirectMove refuses, INPUT_FUNC_ACTIVATE firing, and nav.liftBoardedAt refresh.
  2. Lift ride-dwell guard (Bot_LiftMove):
     tracks nav.liftBoardedId/liftBoardedAt, blocks premature step-off & threshold re-press
     while rideWait < 1.15s even if lift still == 10.0s (m4 Bespin 00_elev_switch2.cog
     crossed: sleep(0.25)), refreshes dwell when lift moves (still < 0.20s), allows step-off
     once rideWait >= 1.15s, and still presses immediately on button-only lifts (m2).
  3. 2-fail regular-to-Force-Jump fallback & short-runway RunJump fix
     (Bot_RegJumpFailCount/Record/Clear, Bot_PlanUpgradedForceJump, Bot_JumpLanded,
     RunJump_Fail, Bot_RunJumpWatch, Bot_RunJumpMove):
     debounces same-tick double fails (0.5s), preserves edges across fails #1/#2 in FF mode,
     promotes attempt #3 to ceiling-safe Force Jump (>= minHold > 0.15s, refusing under low
     ceilings & in NF mode), clears fails on success, strikes on upgraded fail or NF fail #1,
     and fixes short 0.15u runway RunJump premature Phase 1 entry.
  4. Self-sequencer-mine damage prevention (Bot_StepIntoMine, Bot_HazardReach,
     Bot_ScanHazards, Bot_MineEscapeDir, Bot_RegisterLaidMine, Bot_EscapeHazard,
     Bot_OrdnanceBusy, Bot_ChokeMineSpot, Bot_MineTick, Bot_OrdnanceTick):
     blocks planting in cramped <0.85u alcoves or during lift waits, raises lift/door choke
     min distances, registers laid mine immediately across replication lag + sprints clear
     to >=0.85u, escapes wall-pinned mines via 16-dir non-pinning corridor overriding combat
     axes, and blocks combat/nav steps into mines via Bot_StepIntoMine while permitting escape.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile


def _parse_src():
    p = argparse.ArgumentParser(description="Standalone C unit tests for Candidate v151 fixes")
    p.add_argument("--source", type=Path, default=Path("/root/adjoin-mega-runs/v151-src"),
                   help="OpenJKDF2 source tree containing src/AI/")
    args, _ = p.parse_known_args()
    return args.source.resolve() / "src/AI"


def extract_fn(text: str, sig_prefix: str) -> str:
    pos = 0
    while True:
        idx = text.find(sig_prefix, pos)
        assert idx >= 0, f"Missing function definition {sig_prefix}"
        start = text.rfind("\n", 0, idx) + 1
        semi = text.find(";", idx)
        brace = text.find("{", idx)
        if brace >= 0 and (semi < 0 or brace < semi):
            break
        pos = idx + len(sig_prefix)
    depth = 0
    i = brace
    while i < len(text):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
        i += 1
    raise RuntimeError(f"Unbalanced braces for {sig_prefix}")


def build_and_run(ai_dir: Path):
    core_txt = (ai_dir / "jkBot.c").read_text()
    nav_txt = (ai_dir / "jkBotNavigation.inc").read_text()
    move_txt = (ai_dir / "jkBotNavigate.inc").read_text()
    rj_txt = (ai_dir / "jkBotRunJump.inc").read_text()
    ord_txt = (ai_dir / "jkBotOrdnance.inc").read_text()

    # Source-level structural invariants
    assert "Bot_LiftOnDeck(" in move_txt, "Missing Bot_LiftOnDeck in jkBotNavigate.inc"
    assert "rideWait>=1.15f" in move_txt, "Missing 1.15s rideWait dwell guard in jkBotNavigate.inc"
    assert "event=force-upgrade" in move_txt and "event=force-upgrade" in rj_txt, (
        "Missing event=force-upgrade logging in jkBotNavigate.inc / jkBotRunJump.inc"
    )
    assert "Bot_StepIntoMine(" in core_txt, "Missing Bot_StepIntoMine guard in jkBot.c"
    assert "Bot_MineEscapeDir(" in ord_txt and "Bot_RegisterLaidMine(" in ord_txt, (
        "Missing mine escape corridor / registration in jkBotOrdnance.inc"
    )

    extracted = "\n\n".join([
        extract_fn(nav_txt, "static int Bot_RegJumpFailCount("),
        extract_fn(nav_txt, "static int Bot_RecordRegJumpFail("),
        extract_fn(nav_txt, "static void Bot_ClearRegJumpFail("),
        extract_fn(core_txt, "static flex_t Bot_Aim("),
        extract_fn(core_txt, "static int Bot_StepIntoMine("),
        extract_fn(core_txt, "static flex_t Bot_StockImpactDamage("),
        extract_fn(core_txt, "static flex_t Bot_SafeForceJumpMinHold("),
        extract_fn(core_txt, "static void Bot_SimulateJumpArc("),
        extract_fn(core_txt, "static flex_t Bot_SafeMaxForceJumpHold("),
        extract_fn(rj_txt, "static int Bot_PlanUpgradedForceJumpFrom("),
        extract_fn(rj_txt, "static int Bot_PlanUpgradedForceJump("),
        extract_fn(move_txt, "static int Bot_LiftOnDeck("),
        extract_fn(move_txt, "static int Bot_LiftPress("),
        extract_fn(move_txt, "static int Bot_LiftMove("),
        extract_fn(move_txt, "static int Bot_JumpFailed("),
        extract_fn(move_txt, "static void Bot_StrikeJumpEx(") if "static void Bot_StrikeJumpEx(" in move_txt else extract_fn(move_txt, "static void Bot_StrikeJump("),
        extract_fn(move_txt, "static void Bot_JumpLanded("),
        extract_fn(rj_txt, "static flex_t RunJump_Drag("),
        extract_fn(rj_txt, "static flex_t RunJump_Boost("),
        extract_fn(rj_txt, "static int RunJump_Flight("),
        extract_fn(rj_txt, "static int Bot_PlanUpgradedRunForceJump("),
        extract_fn(rj_txt, "static void RunJump_Fail("),
        extract_fn(rj_txt, "static int RunJump_LandedOk(") if "static int RunJump_LandedOk(" in rj_txt else "",
        extract_fn(rj_txt, "static void Bot_RunJumpWatch("),
        extract_fn(rj_txt, "static int RunJump_SafeStep("),
        extract_fn(rj_txt, "static int Bot_RunJumpMove("),
        extract_fn(ord_txt, "static flex_t Bot_HazardReach("),
        extract_fn(ord_txt, "static void Bot_ScanHazards("),
        extract_fn(ord_txt, "static int Bot_MineEscapeDir("),
        extract_fn(ord_txt, "static void Bot_RegisterLaidMine("),
        extract_fn(ord_txt, "static int Bot_EscapeHazard("),
        extract_fn(ord_txt, "static int Bot_OwnMines("),
        extract_fn(ord_txt, "static int Bot_OrdnanceBusy("),
        extract_fn(ord_txt, "static int Bot_ChokeMineSpot("),
        extract_fn(ord_txt, "static void Bot_EndMine("),
        extract_fn(ord_txt, "static int Bot_MineTick("),
        extract_fn(ord_txt, "static void Bot_OrdnanceTick("),
    ])

    harness = r'''
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

typedef float flex_t;
typedef struct { flex_t x, y, z; } rdVector3;
typedef struct { rdVector3 rvec, lvec, uvec, scale; } rdMatrix34;
typedef struct { int flags; uint32_t id; } SithSector;
typedef struct { rdVector3 normal; } rdFace;
typedef struct { rdFace face; } SithSurfaceInfo;
typedef struct {
    int flags;
    SithSector *pSector;
    SithSurfaceInfo surfaceInfo;
    rdVector3 testCenter;
} SithSurface;
typedef struct { rdVector3 pos; } SithPathFrame;
typedef struct { SithPathFrame *aFrames; int loadedFrames; } SithTrackParams;
typedef struct { rdVector3 vel; flex_t mass, surfDrag, airDrag, staticDrag, maxVelocity; int flags; } SithPhysicsParams;
typedef struct { flex_t secRespawnInterval; int flags; } SithItemParams;
typedef struct { flex_t range; } SithExplosionParams;
typedef struct SithThing SithThing;
typedef struct { SithThing *pExplosionTemplate; int flags; } SithWeaponParams;
typedef struct { int flags; SithThing *pLocalPlayer; } SithPlayer;
typedef struct {
    int flags;
    flex_t health, maxThrust, extraSpeed, jumpSpeed, maxRotVelocity;
    rdVector3 eyeOffset, headPYR;
    SithPlayer *pPlayer;
} SithActorParams;
struct SithThing {
    uint32_t idx, guid;
    int type, flags, moveType, attach_flags, msecLifeLeft;
    flex_t moveSize, collideSize;
    rdVector3 position;
    rdMatrix34 orient;
    SithSector *sector;
    SithThing *attachedThing;
    SithThing *pParent;
    SithTrackParams trackParams;
    SithPhysicsParams physicsParams;
    SithActorParams actorParams;
    SithItemParams itemParams;
    SithWeaponParams weaponParams;
    SithExplosionParams explosionParams;
};
typedef struct {
    SithThing aThings[16];
    SithSurface surfaces[16];
    int numThingsLoaded;
    flex_t gravity;
} SithWorld;
typedef struct {
    int type;
    flex_t distance;
    rdVector3 hitNorm;
    SithSurface *surface;
    SithThing *pThingCollided;
} SithCollision;

typedef struct { int to, drop; } BotEdge;
typedef struct {
    rdVector3 pos;
    SithSector *sector;
    int item, nEdges;
    flex_t avoidUntil;
    BotEdge edges[8];
} BotNode;
typedef struct {
    int thing, node[2], buttons, button[4], thresholds, threshold[4], plates;
    flex_t minX, maxX, minY, maxY, top, bottom;
    flex_t failUntil[2];
} BotLift;
typedef struct {
    int from, to, boost, walk, force, sped, dive, surf, jumpRank, speedRank;
    flex_t runway, speed, sprint, hold, seconds, failedUntil;
    rdVector3 runDir;
} BotRunJump;
typedef struct {
    rdVector3 pos;
    SithSector *sector;
    flex_t blast, trigger, fuse;
    int mine, own;
} BotHazard;
typedef struct { rdVector3 pos; SithSector *sector; int index, team; } BotSpawnPoint;

enum {
    SITH_THING_FREE=0, SITH_THING_ITEM=6, SITH_THING_WEAPON=7, SITH_THING_COG=8,
    SITH_THING_EXPLOSION=9, SITH_THING_PLAYER=10
};
enum { SITH_MT_PATH=2 };
enum {
    SITH_TF_DEAD=2, SITH_TF_DISABLED=0x10, SITH_TF_DESTROYED=0x20, SITH_TF_CAPTURED=0x100
};
enum { SITH_ATTACH_SURFACE=1, SITH_ATTACH_THING=2, SITH_ATTACH_THINGFACE=4 };
enum { SITH_SECTOR_UNDERWATER=2, SITH_SECTOR_USETHRUST=0x400, SITH_SECTOR_NOGRAVITY=0x800, SITH_SECTOR_FALLDEATH=0x1000 };
enum { SITH_PF_PARTIALGRAVITY=0x40000 };
enum { SITHCOLLISION_WORLD=1, SITHCOLLISION_THING=2, SITHCOLLISION_ADJOINCROSS=4 };
enum { RAYCAST_200=0x200, RAYCAST_800=0x800, RAYCAST_2000=0x2000 };
enum { BOT_ROUTE_WALK=0, BOT_ROUTE_LIFT=5, BOT_ROUTE_RUNJUMP=8 };
enum {
    INPUT_FUNC_FORWARD=0, INPUT_FUNC_SLIDE=1, INPUT_FUNC_TURN=2, INPUT_FUNC_PITCH=3,
    INPUT_FUNC_JUMP=4, INPUT_FUNC_DUCK=5, INPUT_FUNC_FAST=6, INPUT_FUNC_ACTIVATE=7,
    INPUT_FUNC_FIRE1=8, INPUT_FUNC_FIRE2=9, INPUT_FUNC_SELECT1=10, INPUT_FUNC_MAX=24
};
enum {
    SITHBIN_SEQUENCER_CHARGE=8, SITHBIN_FORCEMANA=14, SITHBIN_F_JUMP=21, SITHBIN_F_SPEED=22
};

#define BOT_NODES 16
#define BOT_FOOT_HEIGHT 0.095f
#define BOT_DEG (180.0f / (flex_t)M_PI)
#define BOT_DIAGONAL_ANGLE 0.6154797f
#define BOT_HAZARDS 24
#define BOT_OWN_MINES 4

static int g_bt_LIFT_CALL = 1;
static int g_bt_LIFT_HOP = 0;
static int g_bt_LEG_AXIS = 0;
static int g_bt_JUMP_MARGIN = 1;
static int g_bt_ALWAYS_RUN = 1;
static int g_bt_HAZARD_AVOID = 1;
static int g_bt_MINES = 1;
static flex_t g_bt_TURN_RATE = 720.0f;
static flex_t g_bt_JUMP_MEMORY = 15.0f;
#define BT_ON(flag) (g_bt_##flag)
#define BT(name) (g_bt_##name)

static SithWorld g_world;
static SithSector g_drySec = {0, 1};
static SithSurface *botUseSurface = NULL;

static struct {
    const char *name;
    SithWorld *world;
    int nNodes, goal, routeCount, routePos, routeMode, routeAim;
    int forceEnabled, sabersOnly, forceBin, targetSlot;
    int moveRun, moveBoost;
    int pullPhase;
    flex_t now, frameDt, physicsStep, nextUse, nextJump, nextForce, nextPlan, nextSelect, nextRecovery;
    flex_t forceStart, forceUntil, kiteAirUntil;
    flex_t rawTurn, rawPitch;
    flex_t axes[INPUT_FUNC_MAX];
    unsigned char keys[INPUT_FUNC_MAX];
    unsigned char previous[INPUT_FUNC_MAX];
    BotNode nodes[BOT_NODES];
    struct {
        int uses, liftCalls, liftSteps, jumpMisses, hazardNodes, mines, spawnMines;
    } tele;
} bot;

static struct {
    int ctf;
    int liftCount;
    BotLift lifts[4];
    int liftForNode[BOT_NODES];
    int liftTrack, liftStep, liftBoardedId, liftCallStep, liftsBound;
    flex_t liftWaitAt, waitUntil, liftStepUntil, liftBoardedAt, liftCallUntil, liftRate;
    flex_t shelfBackUntil, ledgeUntil;
    int ledgeTo, shelfLift, shelfItem;
    rdVector3 liftStepAt, liftStepNormal;
    flex_t hopUntil;
    int jumpFrom, jumpTo, jumpWasForce;
    rdVector3 jumpTarget;
    struct { int from, to, perm; flex_t until; } failedJumps[24];
    struct { int from, to, count; flex_t until, lastAt; } regJumpFails[32];
    BotRunJump runEdges[4];
    int runCount, runPhase, runFrom, runTo, runAir, runHeld, runLogged, runFlight, runActive, runSalvage, runWeaveSide, runUpgradedForce;
    flex_t runUntil, runSeen, runRelease, runHealth, runSpedAt;
    int forceJumpPending, seekingSurface;
    flex_t combatJumpUntil, jumpUntil, waterExitUntil;
    BotHazard hazards[BOT_HAZARDS];
    int nHazards;
    flex_t nextHazardScan, nextHazardLog;
    int watchItem, minePhase, mineCount, mineChokeIsSpawn;
    rdVector3 mineSpot, minePos;
    flex_t mineSpotUntil, minePhaseAt, mineChokeNext, ownMines[BOT_OWN_MINES];
    flex_t mineClearUntil;
    rdVector3 mineClearDir;
    BotSpawnPoint spawns[4];
    int spawnCount;
} nav;

/* Controllable test hooks */
static flex_t g_inv[64];
static int g_curWeapon = 2;
static int g_useTargetHits = 0;
static SithSurface *g_useHitSurface = NULL;
static int g_navDirectMoveOk = 1;
static flex_t g_liftStillVal = 0.0f;
static int g_hasThreshold = 0;
static int g_thresholdLanding = 1;
static flex_t g_ceilHeight = 1.85f;
static int g_fjProfileOk = 0;
static flex_t g_fjProfileHold = 0.24f;
static flex_t g_fjProfileDur = 0.65f;
static int g_forceReadyOk = 1;
static int g_reqForceCalls = 0;
static flex_t g_reqForceLastHold = 0.0f;
static int g_liftDeckRayOk = 1;
static SithThing *g_liftDeckThing = NULL;
static flex_t g_maxClearDist = 2.0f;
static int g_blockNegYWall = 0;
static int g_blockPosXWall = 0;
static int g_hasEnemyLOS = 0;
static rdVector3 g_lastMoveDir = {0, 0, 0};
static int g_moveCalls = 0;

static flex_t Bot_Min(flex_t a, flex_t b) { return a < b ? a : b; }
static flex_t Bot_Max(flex_t a, flex_t b) { return a > b ? a : b; }
static flex_t Bot_Clamp(flex_t v, flex_t lo, flex_t hi) { return v < lo ? lo : v > hi ? hi : v; }
static rdVector3 Bot_Sub(rdVector3 a, rdVector3 b) { return (rdVector3){a.x - b.x, a.y - b.y, a.z - b.z}; }
static rdVector3 Bot_Mix(rdVector3 a, rdVector3 b, flex_t t) {
    return (rdVector3){a.x + (b.x - a.x)*t, a.y + (b.y - a.y)*t, a.z + (b.z - a.z)*t};
}
static flex_t Bot_Dot(rdVector3 a, rdVector3 b) { return a.x*b.x + a.y*b.y + a.z*b.z; }
static flex_t Bot_Horizontal(rdVector3 v) { return sqrtf(v.x*v.x + v.y*v.y); }
static flex_t Bot_Distance(rdVector3 a, rdVector3 b) {
    rdVector3 d = Bot_Sub(a, b);
    return sqrtf(d.x*d.x + d.y*d.y + d.z*d.z);
}
static int Bot_ThingCount(void) { return g_world.numThingsLoaded; }
static SithThing *Bot_NavThing(int idx) {
    return (idx >= 0 && idx < g_world.numThingsLoaded) ? &g_world.aThings[idx] : NULL;
}
static int Bot_SectorSafe(SithSector *s) { return s != NULL && !(s->flags & SITH_SECTOR_FALLDEATH); }
static SithSector *Bot_SectorAt(const rdVector3 *p, SithSector *hint) { (void)p; return hint; }
static void Bot_AvoidNode(BotNode *n, flex_t sec) {
    if (n && n->avoidUntil < bot.now + sec) n->avoidUntil = bot.now + sec;
}
static flex_t sithInventory_GetInventory(SithThing *self, int bin) { (void)self; return g_inv[bin]; }
static int sithInventory_IsInventoryAvailable(SithThing *self, int bin) { (void)self; return g_inv[bin] > 0; }
static int sithInventory_GetCurrentWeapon(SithThing *self) { (void)self; return g_curWeapon; }
static int sithCollision_HasLOS(SithThing *a, SithThing *b, int f) { (void)a; (void)b; (void)f; return g_hasEnemyLOS; }

static SithCollision g_colStack[2];
static int g_colCount = 0, g_colIdx = 0;
static void sithCollision_SearchForCollisions(SithSector *sec, SithThing *sender,
    const rdVector3 *origin, const rdVector3 *dir, flex_t dist, flex_t radius, int flags) {
    (void)sec; (void)sender; (void)origin; (void)dir; (void)dist; (void)radius; (void)flags;
    g_colCount = 0; g_colIdx = 0;
    if (g_liftDeckRayOk && g_liftDeckThing) {
        g_colStack[0].type = SITHCOLLISION_THING;
        g_colStack[0].distance = 0.12f;
        g_colStack[0].hitNorm = (rdVector3){0, 0, 1};
        g_colStack[0].pThingCollided = g_liftDeckThing;
        g_colStack[0].surface = NULL;
        g_colCount = 1;
    }
}
static SithCollision *sithCollision_PopStack(void) {
    return g_colIdx < g_colCount ? &g_colStack[g_colIdx++] : NULL;
}
static void sithCollision_DecreaseStackLevel(void) {}

static int Bot_FaceCenter(const SithSurface *s, rdVector3 *out) {
    if (!s) return 0;
    *out = s->testCenter;
    return 1;
}
static int Bot_UseTarget(SithThing *self) {
    (void)self;
    botUseSurface = g_useTargetHits ? g_useHitSurface : NULL;
    return g_useTargetHits;
}
static void Bot_ThrustAxes(SithThing *self, rdVector3 dir, int diagonal) {
    (void)diagonal;
    flex_t h = Bot_Horizontal(dir);
    if (h < 1e-4f) return;
    dir.x /= h; dir.y /= h; dir.z = 0;
    bot.axes[INPUT_FUNC_FORWARD] = Bot_Clamp(Bot_Dot(dir, self->orient.lvec), -1.0f, 1.0f);
    bot.axes[INPUT_FUNC_SLIDE] = Bot_Clamp(Bot_Dot(dir, self->orient.rvec), -1.0f, 1.0f);
}
static int Bot_NavDirectMove(SithThing *self, rdVector3 target, int swim) {
    (void)swim;
    if (!g_navDirectMoveOk) return 0;
    Bot_ThrustAxes(self, Bot_Sub(target, self->position), 0);
    return 1;
}
static int Bot_AxisMove(SithThing *self, rdVector3 a, rdVector3 b) {
    (void)a;
    return Bot_NavDirectMove(self, b, 0);
}
static int Bot_Clear(SithThing *self, SithSector *sec, rdVector3 a, rdVector3 b, flex_t r, int ign) {
    (void)self; (void)sec; (void)r; (void)ign;
    if (g_blockNegYWall && b.y < -0.10f) return 0;
    if (g_blockPosXWall && b.x > 0.10f) return 0;
    if (Bot_Horizontal(b) > g_maxClearDist) return 0;
    (void)a;
    return 1;
}
static int Bot_Floor(rdVector3 p, SithSector *hint, flex_t depth, rdVector3 *flr, SithSector **fsec) {
    (void)depth;
    if (flr) *flr = (rdVector3){p.x, p.y, BOT_FOOT_HEIGHT};
    if (fsec) *fsec = hint;
    return 1;
}
static int Bot_NearLethalDropDir(SithThing *self, rdVector3 pos, SithSector *sec, rdVector3 dir, flex_t d) {
    (void)self; (void)pos; (void)sec; (void)dir; (void)d;
    return 0;
}
static int Bot_UnplannedCliffOrWaterDropEx(SithThing *self, rdVector3 pos, SithSector *sec,
    rdVector3 dir, flex_t d, int allowW, flex_t drop) {
    (void)self; (void)pos; (void)sec; (void)dir; (void)d; (void)allowW; (void)drop;
    return 0;
}
static int Bot_SafeDirection(SithThing *self, rdVector3 dir, int allowDrop, flex_t rem, rdVector3 *blk) {
    (void)allowDrop;
    flex_t h = Bot_Horizontal(dir);
    if (h < 1e-4f) return 0;
    dir.x /= h; dir.y /= h; dir.z = 0;
    flex_t step = Bot_Min(rem, 0.45f);
    rdVector3 nxt = {self->position.x + dir.x*step, self->position.y + dir.y*step, self->position.z};
    if (!Bot_Clear(self, self->sector, self->position, nxt, 0.05f, 0)) {
        if (blk) *blk = nxt;
        return 0;
    }
    return 1;
}
static void Bot_Move(SithThing *self, rdVector3 dir, int allowDrop) {
    (void)allowDrop;
    flex_t h = Bot_Horizontal(dir);
    if (h < 1e-4f) return;
    dir.x /= h; dir.y /= h; dir.z = 0;
    g_moveCalls++;
    g_lastMoveDir = dir;
    Bot_ThrustAxes(self, dir, 0);
    if (bot.moveRun) bot.keys[INPUT_FUNC_FAST] = 1;
    bot.moveRun = bot.moveBoost = 0;
}
static flex_t Bot_LiftStill(SithThing *thing, int id) { (void)thing; (void)id; return g_liftStillVal; }
static int Bot_LiftHop(SithThing *self, const BotLift *l, int id, SithThing *t, int f, int to, flex_t st) {
    (void)self; (void)l; (void)id; (void)t; (void)f; (void)to; (void)st; return 0;
}
static int Bot_LiftThreshold(SithThing *self, const BotLift *l, rdVector3 *at, rdVector3 *n, int *land) {
    (void)self; (void)l;
    if (!g_hasThreshold) return 0;
    *at = (rdVector3){1.0f, 0.0f, BOT_FOOT_HEIGHT};
    *n = (rdVector3){1.0f, 0.0f, 0.0f};
    *land = g_thresholdLanding;
    return 1;
}
static int Bot_LiftUnderDeck(SithThing *self, const BotLift *l, SithThing *t) { (void)self; (void)l; (void)t; return 0; }
static int Bot_LiftExitShaft(SithThing *self, const BotLift *l, SithThing *t, int f) { (void)self; (void)l; (void)t; (void)f; return 0; }
static int Bot_LiftTrigger(SithThing *self, const BotLift *l, int id, SithThing *t) { (void)self; (void)l; (void)id; (void)t; return 0; }
static int Bot_Walkable(BotNode *a, BotNode *b, int *drop) { (void)a; (void)b; *drop = 0; return 0; }
static int Bot_WalkableSpan(BotNode *a, BotNode *b, int *drop, flex_t tol) { (void)a; (void)b; (void)tol; *drop = 0; return 1; }
static flex_t Bot_ProbeCeilingUp(SithThing *self, rdVector3 origin, SithSector *sec, flex_t maxDist, rdVector3 *normOut) {
    (void)self; (void)origin; (void)sec;
    if (normOut) *normOut = (rdVector3){0, 0, -1};
    return Bot_Min(maxDist, g_ceilHeight);
}
static int Bot_ForceJumpProfile(BotNode *a, BotNode *b, int rank, flex_t *dur, flex_t *hold) {
    (void)a; (void)b; (void)rank;
    if (!g_fjProfileOk) return 0;
    if (dur) *dur = g_fjProfileDur;
    if (hold) *hold = g_fjProfileHold;
    return 1;
}
static flex_t Bot_ForceCost(SithThing *self, int bin) { (void)self; return bin == SITHBIN_F_JUMP ? 20.0f : 30.0f; }
static int Bot_ForceReady(SithThing *self, int bin, flex_t cost) {
    (void)self;
    return g_forceReadyOk && bot.forceEnabled && g_inv[bin] >= 1.0f && g_inv[SITHBIN_FORCEMANA] >= cost;
}
static int Bot_RequestForce(SithThing *self, int bin, flex_t hold, int slot) {
    (void)self; (void)slot;
    g_reqForceCalls++;
    g_reqForceLastHold = hold;
    bot.forceBin = bin;
    bot.forceStart = bot.now;
    bot.forceUntil = bot.now + hold;
    return 1;
}
static int Bot_RunJumpRank(SithThing *self, int bin) {
    return bot.forceEnabled ? (int)Bot_Clamp(sithInventory_GetInventory(self, bin), 0, 4) : 0;
}
static BotRunJump *Bot_RunJumpPlan(SithThing *self, int from, int to) {
    (void)self;
    for (int i = 0; i < nav.runCount; i++)
        if (nav.runEdges[i].from == from && nav.runEdges[i].to == to) return &nav.runEdges[i];
    return NULL;
}
static int RunJump_SurfMove(SithThing *self, BotRunJump *p, BotNode *a, BotNode *b) { (void)self; (void)p; (void)a; (void)b; return 1; }
static int Bot_RunAllowed(SithThing *self, rdVector3 d, int diag) { (void)self; (void)d; (void)diag; return 1; }
static int Bot_HazardOf(SithThing *t, BotHazard *out) { (void)t; (void)out; return 0; }
static void Bot_WatchPickup(SithThing *self) { (void)self; }
static int Bot_MinePeaceful(SithThing *self) { (void)self; return 0; }
static int Bot_ProtectedNear(SithThing *self, rdVector3 p, flex_t r) { (void)self; (void)p; (void)r; return 0; }
static int Bot_GuardedItem(SithThing *item) { (void)item; return 1; }
static int Bot_ThermalTick(SithThing *self, SithThing *t) { (void)self; (void)t; return 0; }
'''

    tests_main = r'''
static void ResetAll(SithThing *self)
{
    memset(&g_world, 0, sizeof(g_world));
    g_world.gravity = 4.0f;
    memset(&bot, 0, sizeof(bot));
    memset(&nav, 0, sizeof(nav));
    memset(g_inv, 0, sizeof(g_inv));
    bot.name = "Bot_Test";
    bot.world = &g_world;
    bot.now = 100.0f;
    bot.frameDt = 0.034f;
    bot.physicsStep = 0.034f;
    bot.forceEnabled = 1;
    bot.forceBin = -1;
    bot.targetSlot = -1;
    bot.goal = -1;
    g_curWeapon = 2;
    g_useTargetHits = 0;
    g_useHitSurface = NULL;
    g_navDirectMoveOk = 1;
    g_liftStillVal = 0.0f;
    g_hasThreshold = 0;
    g_thresholdLanding = 1;
    g_ceilHeight = 1.85f;
    g_fjProfileOk = 0;
    g_fjProfileHold = 0.24f;
    g_fjProfileDur = 0.65f;
    g_forceReadyOk = 1;
    g_reqForceCalls = 0;
    g_reqForceLastHold = 0.0f;
    g_liftDeckRayOk = 1;
    g_liftDeckThing = NULL;
    g_maxClearDist = 2.0f;
    g_blockNegYWall = 0;
    g_blockPosXWall = 0;
    g_hasEnemyLOS = 0;
    g_lastMoveDir = (rdVector3){0, 0, 0};
    g_moveCalls = 0;

    memset(self, 0, sizeof(*self));
    self->type = SITH_THING_PLAYER;
    self->attach_flags = SITH_ATTACH_SURFACE;
    self->sector = &g_drySec;
    self->position = (rdVector3){0, 0, BOT_FOOT_HEIGHT};
    self->orient.lvec = (rdVector3){1, 0, 0};
    self->orient.rvec = (rdVector3){0, -1, 0};
    self->orient.uvec = (rdVector3){0, 0, 1};
    self->moveSize = 0.065f;
    self->collideSize = 0.065f;
    self->actorParams.health = 100.0f;
    self->actorParams.maxThrust = 2.0f;
    self->actorParams.jumpSpeed = 1.5f;
    self->actorParams.maxRotVelocity = 200.0f;
    self->actorParams.eyeOffset = (rdVector3){0, 0, 0.064f};
    self->physicsParams.surfDrag = 3.0f;
    self->physicsParams.airDrag = 0.5f;
}

static void test_fix1_lift_press_3d_aim_and_deck_microstep(void)
{
    SithThing self;
    ResetAll(&self);

    /* Exact m2.jkl elevator 48 + button 970 geometry from Room 1243! */
    g_world.numThingsLoaded = 1;
    SithThing *liftThing = &g_world.aThings[0];
    liftThing->type = SITH_THING_COG;
    liftThing->moveType = SITH_MT_PATH;
    liftThing->position = (rdVector3){-8.450f, -1.450f, 0.850f};
    g_liftDeckThing = liftThing;

    SithSurface *btn = &g_world.surfaces[0];
    btn->surfaceInfo.face.normal = (rdVector3){-1.0f, 0.0f, 0.0f};
    btn->testCenter = (rdVector3){-8.290f, -1.450f, 0.950f}; /* z=0.925..0.975, below eye.z=0.984 */

    BotLift lift = {0};
    lift.thing = 0;
    lift.buttons = 1;
    lift.button[0] = 0;
    lift.minX = -0.16f; lift.maxX = 0.16f;
    lift.minY = -0.16f; lift.maxY = 0.16f;

    self.position = (rdVector3){-8.434f, -1.461f, 0.920f};
    self.attach_flags = SITH_ATTACH_THINGFACE;
    self.attachedThing = liftThing;

    /* 1a. Bot_LiftOnDeck validates deck AABB + liftThing downward ray */
    assert(Bot_LiftOnDeck(&self, &lift, liftThing, (rdVector3){-8.385f, -1.450f, 0.920f}) == 1);
    assert(Bot_LiftOnDeck(&self, &lift, liftThing, (rdVector3){-8.200f, -1.450f, 0.920f}) == 0);
    g_liftDeckRayOk = 0;
    assert(Bot_LiftOnDeck(&self, &lift, liftThing, (rdVector3){-8.385f, -1.450f, 0.920f}) == 0);
    g_liftDeckRayOk = 1;

    /* 1b. Tick 1: eye.z=0.984 vs button z=0.950, pitch=0 -> must lock routeAim=1,
           pitch DOWN (rawPitch < -10 deg), and micro-step via ThrustAxes fallback even
           if Bot_NavDirectMove returns 0! */
    g_navDirectMoveOk = 0;
    g_useTargetHits = 0;
    assert(Bot_LiftPress(&self, &lift, 1, 1) == 1);
    assert(bot.routeAim == 1);
    assert(bot.rawPitch < -10.0f);
    assert(bot.axes[INPUT_FUNC_FORWARD] > 0.15f);
    assert(bot.keys[INPUT_FUNC_FAST] == 0);
    assert(bot.keys[INPUT_FUNC_ACTIVATE] == 0);

    /* 1c. Tick 2: stepped onto on-deck spot and 3D eye ray hits button 970 ->
           presses ACTIVATE, logs/counts call, zeroes deck thrust, refreshes liftBoardedAt! */
    self.position = (rdVector3){-8.385f, -1.450f, 0.920f};
    self.actorParams.headPYR.x = -19.0f;
    g_useTargetHits = 1;
    g_useHitSurface = btn;
    bot.now = 101.25f;
    assert(Bot_LiftPress(&self, &lift, 1, 1) == 1);
    assert(bot.keys[INPUT_FUNC_ACTIVATE] == 1);
    assert(bot.tele.uses == 1 && bot.tele.liftCalls == 1);
    assert(nav.liftBoardedId == 1 && fabsf(nav.liftBoardedAt - 101.25f) < 0.001f);
    assert(fabsf(bot.axes[INPUT_FUNC_FORWARD]) < 1e-4f);

    printf("[PASS] Fix 1: Bot_LiftOnDeck + 3D pitch aiming + on-deck micro-step activate\n");
}

static void test_fix2_lift_ride_dwell_guard(void)
{
    SithThing self;
    ResetAll(&self);

    static SithPathFrame frames[2] = {
        { .pos = {0.0f, 0.0f, 0.0f} },
        { .pos = {0.0f, 0.0f, 2.0f} },
    };
    g_world.numThingsLoaded = 1;
    SithThing *liftThing = &g_world.aThings[0];
    liftThing->type = SITH_THING_COG;
    liftThing->moveType = SITH_MT_PATH;
    liftThing->position = frames[0].pos;
    liftThing->trackParams.aFrames = frames;
    liftThing->trackParams.loadedFrames = 2;
    g_liftDeckThing = liftThing;

    nav.liftCount = 1;
    nav.lifts[0].thing = 0;
    nav.lifts[0].node[0] = 0;
    nav.lifts[0].node[1] = 1;
    nav.lifts[0].thresholds = 1; /* Bespin 00_elev_switch2.cog crossed: lift */
    nav.lifts[0].buttons = 1;
    nav.lifts[0].button[0] = 0;
    nav.lifts[0].minX = -0.25f; nav.lifts[0].maxX = 0.25f;
    nav.lifts[0].minY = -0.25f; nav.lifts[0].maxY = 0.25f;
    nav.liftForNode[0] = 1;
    nav.liftForNode[1] = 1;
    bot.nNodes = 3;
    bot.nodes[0].pos = (rdVector3){0, 0, BOT_FOOT_HEIGHT};
    bot.nodes[1].pos = (rdVector3){0, 0, 2.0f + BOT_FOOT_HEIGHT};
    bot.nodes[2].pos = (rdVector3){1.2f, 0, BOT_FOOT_HEIGHT};

    self.attach_flags = SITH_ATTACH_THINGFACE;
    self.attachedThing = liftThing;
    self.position = (rdVector3){0.02f, 0.0f, BOT_FOOT_HEIGHT};

    /* 2a. Lift already resting at frame 0 for still=10.0s; bot JUST boarded (rideWait=0):
           MUST NOT step off! */
    g_liftStillVal = 10.0f;
    g_hasThreshold = 1;
    g_thresholdLanding = 2;
    bot.now = 100.0f;
    assert(Bot_LiftMove(&self, 0, 1) == 1);
    assert(nav.liftBoardedId == 1 && fabsf(nav.liftBoardedAt - 100.0f) < 0.001f);
    assert(nav.liftStep == 0 && bot.tele.liftSteps == 0);

    /* 2b. At rideWait=0.80s (< 1.15s): STILL blocks premature step-off! */
    bot.now = 100.80f;
    assert(Bot_LiftMove(&self, 0, 1) == 1);
    assert(nav.liftStep == 0 && bot.tele.liftSteps == 0);

    /* 2c. Lift starts moving (still < 0.20s) -> refreshes liftBoardedAt! */
    bot.now = 100.90f;
    g_liftStillVal = 0.05f;
    assert(Bot_LiftMove(&self, 0, 1) == 1);
    assert(fabsf(nav.liftBoardedAt - 100.90f) < 0.001f);
    assert(nav.liftStep == 0);

    /* 2d. Genuine stall for >= 1.15s after boarding (rideWait=1.25s, still=1.5s) ->
           NOW permits step-off recovery cleanly! */
    bot.now = 102.15f;
    g_liftStillVal = 1.50f;
    assert(Bot_LiftMove(&self, 0, 1) == 1);
    assert(nav.liftStep == 3 && bot.tele.liftSteps == 1);

    /* 2e. Button-only lift (thresholds==0 && plates==0, e.g. m2.jkl):
           Bot_LiftPress activates IMMEDIATELY at rideWait=0 without waiting 1.15s! */
    ResetAll(&self);
    g_world.numThingsLoaded = 1;
    liftThing = &g_world.aThings[0];
    liftThing->type = SITH_THING_COG;
    liftThing->moveType = SITH_MT_PATH;
    liftThing->position = frames[0].pos;
    liftThing->trackParams.aFrames = frames;
    liftThing->trackParams.loadedFrames = 2;
    g_liftDeckThing = liftThing;
    g_world.surfaces[0].surfaceInfo.face.normal = (rdVector3){-1, 0, 0};
    g_world.surfaces[0].testCenter = (rdVector3){0.12f, 0.0f, BOT_FOOT_HEIGHT + 0.05f};
    nav.liftCount = 1;
    nav.lifts[0].thing = 0; nav.lifts[0].node[0] = 0; nav.lifts[0].node[1] = 1;
    nav.lifts[0].buttons = 1; nav.lifts[0].button[0] = 0;
    nav.lifts[0].minX = -0.25f; nav.lifts[0].maxX = 0.25f;
    nav.lifts[0].minY = -0.25f; nav.lifts[0].maxY = 0.25f;
    nav.liftForNode[0] = 1; nav.liftForNode[1] = 1;
    self.attach_flags = SITH_ATTACH_THINGFACE;
    self.attachedThing = liftThing;
    self.position = (rdVector3){0.0f, 0.0f, BOT_FOOT_HEIGHT};
    g_liftStillVal = 2.0f;
    g_useTargetHits = 1;
    g_useHitSurface = &g_world.surfaces[0];
    assert(Bot_LiftMove(&self, 0, 1) == 1);
    assert(bot.keys[INPUT_FUNC_ACTIVATE] == 1 && bot.tele.liftCalls == 1);

    printf("[PASS] Fix 2: Lift rideWait >= 1.15s dwell guard (Bespin step-off eliminated, button-only instant)\n");
}

static void test_fix3_reg_jump_2fail_force_upgrade_and_short_runway(void)
{
    SithThing self;
    ResetAll(&self);
    g_inv[SITHBIN_F_JUMP] = 4.0f;
    g_inv[SITHBIN_FORCEMANA] = 100.0f;
    bot.nNodes = 2;
    bot.nodes[0].pos = (rdVector3){0, 0, BOT_FOOT_HEIGHT};
    bot.nodes[0].sector = &g_drySec;
    bot.nodes[1].pos = (rdVector3){0.9f, 0, BOT_FOOT_HEIGHT + 0.20f};
    bot.nodes[1].sector = &g_drySec;

    /* 3a. Same-tick debounce (<0.5s) prevents double-counting a failed jump */
    assert(Bot_RecordRegJumpFail(0, 1) == 1);
    bot.now += 0.10f;
    assert(Bot_RecordRegJumpFail(0, 1) == 1);
    bot.now += 0.60f;
    assert(Bot_RecordRegJumpFail(0, 1) == 2);
    Bot_ClearRegJumpFail(0, 1);
    assert(Bot_RegJumpFailCount(0, 1) == 0);

    /* 3b. Regular jump fail #1 & #2 in FF mode via Bot_JumpLanded:
           MUST NOT blacklist/strike edge when a verified ceiling-safe Force Jump exists! */
    g_fjProfileOk = 1;
    g_fjProfileHold = 0.24f;
    nav.jumpFrom = 1; nav.jumpTo = 2; nav.jumpWasForce = 0;
    nav.jumpTarget = bot.nodes[1].pos;
    self.position = (rdVector3){0.1f, 0.0f, BOT_FOOT_HEIGHT}; /* missed */
    Bot_JumpLanded(&self);
    assert(Bot_RegJumpFailCount(0, 1) == 1);
    assert(Bot_JumpFailed(0, 1) == 0);

    bot.now += 1.0f;
    nav.jumpFrom = 1; nav.jumpTo = 2; nav.jumpWasForce = 0;
    Bot_JumpLanded(&self);
    assert(Bot_RegJumpFailCount(0, 1) == 2);
    assert(Bot_JumpFailed(0, 1) == 0);

    /* 3c. Attempt #3: Bot_PlanUpgradedForceJump requires BOTH Bot_ForceJumpProfile == 1
           AND ceiling-safe hold >= minHold > 0.15s (NEVER blind unverified arcs!). */
    flex_t dur = 0, hold = 0;
    g_ceilHeight = 1.85f;
    g_fjProfileOk = 0;
    assert(Bot_PlanUpgradedForceJump(&self, &bot.nodes[1], &dur, &hold) == 0);
    g_fjProfileOk = 1;
    g_fjProfileHold = 0.24f;
    assert(Bot_PlanUpgradedForceJump(&self, &bot.nodes[1], &dur, &hold) == 1);
    assert(hold >= Bot_SafeForceJumpMinHold() && hold >= 0.19f);

    /* Moderate ceiling (0.30u): allows short safe hold when profile fits, strictly caps below max! */
    g_ceilHeight = 0.30f;
    assert(Bot_PlanUpgradedForceJump(&self, &bot.nodes[1], &dur, &hold) == 1);
    assert(hold >= Bot_SafeForceJumpMinHold() && hold < 0.45f);
    /* Profile hold exceeding ceiling-safe max -> MUST refuse instead of clamping blind! */
    g_fjProfileHold = 0.90f;
    assert(Bot_PlanUpgradedForceJump(&self, &bot.nodes[1], &dur, &hold) == 0);
    g_fjProfileHold = 0.24f;
    /* Very low ceiling (0.08u) where even minHold exceeds 2.42 u/s impact: MUST refuse! */
    g_ceilHeight = 0.08f;
    assert(Bot_PlanUpgradedForceJump(&self, &bot.nodes[1], &dur, &hold) == 0);
    g_ceilHeight = 1.85f;

    /* Upgraded Force Jump misses (jumpWasForce == 1): MUST now strike & clear regJumpFails! */
    bot.now += 1.0f;
    nav.jumpFrom = 1; nav.jumpTo = 2; nav.jumpWasForce = 1;
    Bot_JumpLanded(&self);
    assert(Bot_JumpFailed(0, 1) == 1);
    assert(Bot_RegJumpFailCount(0, 1) == 0);

    /* 3c2. Unjumpable edge (g_fjProfileOk == 0): MUST strike immediately on fail #1! */
    ResetAll(&self);
    g_inv[SITHBIN_F_JUMP] = 4.0f;
    g_inv[SITHBIN_FORCEMANA] = 100.0f;
    g_fjProfileOk = 0;
    bot.nNodes = 2;
    bot.nodes[0].pos = (rdVector3){0, 0, BOT_FOOT_HEIGHT};
    bot.nodes[0].sector = &g_drySec;
    bot.nodes[1].pos = (rdVector3){0.9f, 0, BOT_FOOT_HEIGHT + 0.20f};
    bot.nodes[1].sector = &g_drySec;
    nav.jumpFrom = 1; nav.jumpTo = 2; nav.jumpWasForce = 0;
    nav.jumpTarget = bot.nodes[1].pos;
    Bot_JumpLanded(&self);
    assert(Bot_JumpFailed(0, 1) == 1);

    /* 3d. NF mode (forceEnabled == 0): refuses upgrade AND strikes immediately on fail #1! */
    ResetAll(&self);
    g_fjProfileOk = 1;
    bot.forceEnabled = 0;
    bot.nNodes = 2;
    bot.nodes[0].pos = (rdVector3){0, 0, BOT_FOOT_HEIGHT};
    bot.nodes[1].pos = (rdVector3){0.9f, 0, BOT_FOOT_HEIGHT + 0.20f};
    assert(Bot_PlanUpgradedForceJump(&self, &bot.nodes[1], &dur, &hold) == 0);
    nav.jumpFrom = 1; nav.jumpTo = 2; nav.jumpWasForce = 0;
    nav.jumpTarget = bot.nodes[1].pos;
    Bot_JumpLanded(&self);
    assert(Bot_JumpFailed(0, 1) == 1);

    /* 3e. Short-runway regular RunJump (m2 from=248 to=179: runway=0.15, hold=0.00, speed=1.32):
           at along=-0.07 (distToStart=0.08), Phase 0 MUST NOT enter Phase 1 early;
           at pace=1.53 remaining=0.088 in Phase 1, JUMP MUST fire BEFORE stepping off the lip;
           and after 2 regular failures, Phase 0 promotes via stock RunJump_Flight even when
           standstill Bot_ForceJumpProfile == 0! */
    ResetAll(&self);
    g_inv[SITHBIN_F_JUMP] = 4.0f;
    g_inv[SITHBIN_FORCEMANA] = 100.0f;
    g_fjProfileOk = 0; /* standstill FJ profile rejects 1.2u gap; RunJump_Flight succeeds! */
    bot.nNodes = 2;
    bot.nodes[0].pos = (rdVector3){0.0f, 0.0f, BOT_FOOT_HEIGHT};
    bot.nodes[0].sector = &g_drySec;
    bot.nodes[1].pos = (rdVector3){1.2f, 0.0f, BOT_FOOT_HEIGHT + 0.15f};
    bot.nodes[1].sector = &g_drySec;
    nav.runCount = 1;
    nav.runEdges[0] = (BotRunJump){
        .from = 0, .to = 1, .force = 0, .sped = 0, .dive = 0, .surf = 0, .walk = 0,
        .runway = 0.15f, .speed = 1.32f, .sprint = 0.18f, .hold = 0.0f, .seconds = 0.85f,
        .runDir = {1, 0, 0}
    };
    self.position = (rdVector3){-0.07f, 0.0f, BOT_FOOT_HEIGHT};
    assert(Bot_RunJumpMove(&self, 0, 1) == 1);
    assert(nav.runPhase == 0); /* Did NOT launch halfway through 0.15u runway! */

    /* Phase 1 high-speed lip trigger: at pace=1.53, remaining=0.088, must press JUMP in time! */
    nav.runPhase = 1; nav.runActive = 1; nav.runRelease = bot.now + 0.10f;
    self.position = (rdVector3){-0.088f, 0.0f, BOT_FOOT_HEIGHT};
    self.physicsParams.vel = (rdVector3){1.53f, 0.0f, 0.0f};
    bot.keys[INPUT_FUNC_JUMP] = 0;
    assert(Bot_RunJumpMove(&self, 0, 1) == 1);
    assert(bot.keys[INPUT_FUNC_JUMP] == 1);
    nav.runPhase = 0; nav.runActive = 0; nav.runFrom = 0;
    self.physicsParams.vel = (rdVector3){0, 0, 0};

    /* Low ceiling (0.08u) refuses running Force Jump upgrade cleanly */
    g_ceilHeight = 0.08f;
    assert(Bot_PlanUpgradedRunForceJump(&self, &nav.runEdges[0], &bot.nodes[0], &bot.nodes[1], &hold) == 0);
    g_ceilHeight = 1.85f;
    assert(Bot_PlanUpgradedRunForceJump(&self, &nav.runEdges[0], &bot.nodes[0], &bot.nodes[1], &hold) == 1);
    assert(hold >= Bot_SafeForceJumpMinHold() && hold >= 0.19f);

    /* 3f. Bot_RunJumpWatch regular miss (even after falling 1.35u below launch node!)
           evaluates upgrade from origin node a -> short 1.5s retry cooldown on fail #1/#2
           and debounces cleanly with RunJump_Fail on the same tick! */
    nav.runUpgradedForce = 0;
    Bot_ClearRegJumpFail(0, 1);
    nav.runFlight = 1;
    nav.runHealth = 100.0f;
    self.position = (rdVector3){0.10f, 0.0f, BOT_FOOT_HEIGHT - 1.35f}; /* fell below launch */
    Bot_RunJumpWatch(&self);
    assert(Bot_RegJumpFailCount(0, 1) == 1);
    assert(fabsf(nav.runEdges[0].failedUntil - (bot.now + 1.5f)) < 0.05f);
    /* Same-tick RunJump_Fail must NOT double-count fail #1 as fail #2! */
    RunJump_Fail(&self, &nav.runEdges[0], "slow-launch", 15.0f);
    assert(Bot_RegJumpFailCount(0, 1) == 1);
    assert(fabsf(nav.runEdges[0].failedUntil - (bot.now + 1.5f)) < 0.05f);

    /* Record fail #2 after >= 0.5s -> attempt #3 promotes RunJump to Force Jump! */
    bot.now += 1.0f;
    Bot_RecordRegJumpFail(0, 1);
    bot.now += 1.0f;
    self.position = (rdVector3){-0.15f, 0.0f, BOT_FOOT_HEIGHT};
    nav.runFrom = 0; /* fresh start */
    assert(Bot_RunJumpMove(&self, 0, 1) == 1);
    assert(nav.runUpgradedForce == 1);
    assert(nav.runPhase == 1);

    printf("[PASS] Fix 3: 2-fail regular->ceiling-safe Force Jump upgrade + short-runway RunJump fix\n");
}

static void test_fix4_self_sequencer_mine_prevention(void)
{
    SithThing self;
    ResetAll(&self);
    g_inv[SITHBIN_SEQUENCER_CHARGE] = 3.0f;
    bot.nNodes = 2;
    bot.nodes[0].pos = (rdVector3){0.0f, 0.0f, BOT_FOOT_HEIGHT};
    bot.nodes[1].pos = (rdVector3){0.30f, 0.0f, BOT_FOOT_HEIGHT}; /* lift node 0.30u away */

    /* 4a. Mine hazard reach raised to trigger + 0.35u (0.65u) */
    BotHazard mh = { .pos = {0, 0, BOT_FOOT_HEIGHT}, .sector = &g_drySec, .blast = 0.75f, .trigger = 0.30f, .mine = 1, .own = 1 };
    assert(fabsf(Bot_HazardReach(&mh) - 0.65f) < 0.001f);

    /* 4b. Planting suppressed during lift waits & within 0.45u of lift node */
    bot.routeMode = BOT_ROUTE_LIFT;
    assert(Bot_OrdnanceBusy(&self) == 1);
    bot.routeMode = BOT_ROUTE_WALK;
    nav.liftWaitAt = bot.now;
    assert(Bot_OrdnanceBusy(&self) == 1);
    nav.liftWaitAt = 0;
    nav.liftCount = 1;
    nav.lifts[0].thing = 5;
    nav.lifts[0].node[0] = 1; nav.lifts[0].node[1] = 1;
    assert(Bot_ChokeMineSpot(&self) == 0); /* 0.30u < 0.45u lift min distance! */
    bot.nodes[1].pos = (rdVector3){0.60f, 0.0f, BOT_FOOT_HEIGHT};
    assert(Bot_ChokeMineSpot(&self) == 1); /* 0.60u in [0.45, 0.85] -> valid choke */

    /* 4c. Cramped dead-end alcove (clear < 0.84u) refuses planting in Bot_MineEscapeDir & Bot_MineTick! */
    g_maxClearDist = 0.50f;
    rdVector3 esc = {0, 0, 0};
    assert(Bot_MineEscapeDir(&self, self.position, &esc) == 0);
    nav.mineSpotUntil = bot.now + 1.5f;
    assert(Bot_MineTick(&self, NULL) == 0);
    assert(nav.minePhase == 0);

    /* 4d. Open corridor (>= 0.85u): plant completes -> immediate hazard registration,
           replication-lag preservation in Bot_ScanHazards, and clear-away sprint! */
    g_maxClearDist = 2.0f;
    assert(Bot_MineEscapeDir(&self, self.position, &esc) == 1);
    nav.minePhase = 3;
    nav.mineCount = 3;
    nav.minePos = self.position;
    nav.mineClearDir = esc;
    g_inv[SITHBIN_SEQUENCER_CHARGE] = 2.0f; /* COG spent 1 charge */
    Bot_MineTick(&self, NULL);
    assert(bot.tele.mines == 1);
    assert(nav.mineClearUntil > bot.now + 1.0f);
    assert(nav.nHazards == 1 && nav.hazards[0].mine == 1 && nav.hazards[0].own == 1);
    assert(g_moveCalls >= 1); /* Sprinted away on frame 0! */

    /* Bot_ScanHazards with empty aThings[] (network lag) MUST preserve our freshly laid mine! */
    nav.nextHazardScan = 0;
    Bot_ScanHazards(&self);
    assert(nav.nHazards == 1 && nav.hazards[0].mine == 1);

    /* 4e. Wall-pinned mine escape (self at (0,0), mine at (0,0.37), wall at y=-0.10):
           16-dir Bot_EscapeHazard MUST choose tangential open corridor (|x| > 0.7), NOT pinned -Y! */
    ResetAll(&self);
    g_blockNegYWall = 1;
    nav.nHazards = 1;
    nav.hazards[0] = (BotHazard){
        .pos = {0.0f, 0.37f, BOT_FOOT_HEIGHT}, .sector = &g_drySec,
        .blast = 0.75f, .trigger = 0.30f, .mine = 1, .own = 1
    };
    bot.axes[INPUT_FUNC_FORWARD] = 0.9f; /* stale combat axis must be overridden */
    assert(Bot_EscapeHazard(&self) == 1);
    assert(fabsf(g_lastMoveDir.x) > 0.70f); /* escaped tangentially along open corridor! */
    assert(g_lastMoveDir.y >= -0.20f);      /* NOT pushing into the -Y wall! */

    /* 4f. Bot_StepIntoMine blocks stepping closer into mine envelope, allows stepping away! */
    ResetAll(&self);
    nav.nHazards = 1;
    nav.hazards[0] = (BotHazard){
        .pos = {0.80f, 0.0f, BOT_FOOT_HEIGHT}, .sector = &g_drySec,
        .blast = 0.75f, .trigger = 0.30f, .mine = 1, .own = 1
    };
    /* Outside guard (0.80 >= 0.665): stepping +X toward mine MUST be blocked; -X allowed */
    assert(Bot_StepIntoMine(&self, (rdVector3){1, 0, 0}, 0.40f) == 1);
    assert(Bot_StepIntoMine(&self, (rdVector3){-1, 0, 0}, 0.40f) == 0);
    /* Already inside guard (0.40 < 0.665): stepping +X closer blocked; stepping -X away ALLOWED */
    self.position = (rdVector3){0.40f, 0.0f, BOT_FOOT_HEIGHT};
    assert(Bot_StepIntoMine(&self, (rdVector3){1, 0, 0}, 0.30f) == 1);
    assert(Bot_StepIntoMine(&self, (rdVector3){-1, 0, 0}, 0.30f) == 0);

    /* 4g. Bot_OrdnanceTick runs on SITH_ATTACH_THINGFACE (catwalks) and returns on escape */
    self.attach_flags = SITH_ATTACH_THINGFACE;
    g_moveCalls = 0;
    Bot_OrdnanceTick(&self, NULL);
    assert(g_moveCalls >= 1);

    printf("[PASS] Fix 4: Self-sequencer-mine prevention (cramped reject, immediate reg, 16-dir wall escape, StepIntoMine)\n");
}

int main(void)
{
    test_fix1_lift_press_3d_aim_and_deck_microstep();
    test_fix2_lift_ride_dwell_guard();
    test_fix3_reg_jump_2fail_force_upgrade_and_short_runway();
    test_fix4_self_sequencer_mine_prevention();
    printf("All v151 standalone C unit tests PASSED!\n");
    return 0;
}
'''

    with tempfile.TemporaryDirectory(prefix="v151-unit-") as tmp:
        c_path = Path(tmp) / "test_v151_units.c"
        bin_path = Path(tmp) / "test_v151_units"
        c_path.write_text(harness + "\n" + extracted + "\n" + tests_main)
        subprocess.run(
            ["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             str(c_path), "-lm", "-o", str(bin_path)],
            check=True,
        )
        res = subprocess.run(["nice", "-n", "19", str(bin_path)], check=True, capture_output=True, text=True)
        print(f"[{ai_dir}]\n{res.stdout.strip()}")


if __name__ == "__main__":
    build_and_run(_parse_src())
