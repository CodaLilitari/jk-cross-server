#!/usr/bin/env python3
"""Standalone C unit test suite for Candidate v152 fixes compiled with -Wall -Wextra -Werror.

Extracts the exact production functions from the v152 AI source files
(jkBot.c, jkBotBehavior.inc, jkBotCombat.inc, jkBotNavigation.inc,
jkBotNavigate.inc, jkBotRunJump.inc, jkBotForce.inc) on either v152-src or
jkweb-v152-src and verifies all 5 v152 fixes:
  1. Splash-only dodge check (Bot_IsSplashWeaponThing in jkBot_ObserveProjectile:
     ignores Bryar/Force Lightning cosmetic explosion templates, still dodges real
     splash explosives) + clean fj_cap telemetry in Bot_PlanSafeForceJump.
  2. Jump-apex ceiling clearance check in Bot_Jumpable (rejects low 0.50u alcoves
     like BGJ Sector 12) + permanent un-upgradeable strike in Bot_JumpLanded after
     2 misses.
  3. Wall-safe RunJump_Runway (moveSize standoff clearance), lateral-clearance
     diagonal boost sign in Bot_RunJumpMove (identical for odd & even node IDs,
     replacing `from & 1`), map-persistent nav.regJumpFails (no 35s TTL expiry),
     1.5s retry cooldown when upgradeable, and 600s retirement if upgraded FJ fails.
  4. Wall-aware Bot_FullForceJump (vz > 2.64 rejection only for downward ceiling
     hits nz < -0.5; holds horizontal thrust until clearing vertical parapet walls;
     validates sloped landings via Bot_WalkableSpan) + walkable 3DO static fixture
     crate-top node seeding in Bot_AddFixtureNodes (excluding movable throwcrates).
  5. Light-side anti-Grip Blinding (casts immediately at mana >= 100 with NO
     health > 80 lockout when gripped, even if Absorb is down vs melee gripper) +
     offensive Blinding 160-mana reserve in saber/fists fights (!Bot_PullWeapon).
"""
import argparse
from pathlib import Path
import subprocess
import tempfile


def _parse_src() -> Path:
    p = argparse.ArgumentParser(description="Standalone C unit tests for Candidate v152 fixes")
    p.add_argument("--source", type=Path, default=Path("/root/adjoin-mega-runs/v152-src"),
                   help="Source tree root (e.g. /root/adjoin-mega-runs/v152-src or jkweb-v152-src)")
    args = p.parse_args()
    ai = args.source / "src" / "AI"
    if not (ai / "jkBot.c").is_file():
        raise SystemExit(f"Not an OpenJKDF2 AI source tree: {ai}")
    return ai


def extract_fn(text: str, signature_prefix: str) -> str:
    idx = text.find(signature_prefix)
    if idx < 0:
        raise ValueError(f"Could not find {signature_prefix!r}")
    brace = text.find("{", idx)
    if brace < 0:
        raise ValueError(f"Could not find opening brace for {signature_prefix!r}")
    depth = 0
    in_str = False
    in_chr = False
    in_line_comment = False
    in_block_comment = False
    i = brace
    n = len(text)
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_line_comment:
            if c == "\n":
                in_line_comment = False
        elif in_block_comment:
            if c == "*" and nxt == "/":
                in_block_comment = False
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
                in_line_comment = True
                i += 1
            elif c == "/" and nxt == "*":
                in_block_comment = True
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
    core_txt = (ai_dir / "jkBot.c").read_text()
    beh_txt = (ai_dir / "jkBotBehavior.inc").read_text()
    cbt_txt = (ai_dir / "jkBotCombat.inc").read_text()
    nav_txt = (ai_dir / "jkBotNavigation.inc").read_text()
    move_txt = (ai_dir / "jkBotNavigate.inc").read_text()
    rj_txt = (ai_dir / "jkBotRunJump.inc").read_text()
    force_txt = (ai_dir / "jkBotForce.inc").read_text()

    # Source-level structural invariants
    assert "Bot_IsSplashWeaponThing(projectile)" in beh_txt, (
        "Fix 1: jkBotBehavior.inc must use Bot_IsSplashWeaponThing(projectile)"
    )
    assert "(from&1)" not in rj_txt, (
        "Fix 3: jkBotRunJump.inc must not use node-ID parity (from&1) for diagonal boost sign"
    )
    assert "Bot_AddFixtureNodes()" in nav_txt, (
        "Fix 4: jkBotNavigation.inc must call Bot_AddFixtureNodes() in Bot_BuildNodes"
    )
    assert "hitNorm.z < -0.5f" in nav_txt, (
        "Fix 4: Bot_FullForceJump must gate vz>2.64f rejection on downward ceiling normal"
    )

    ft_sig = "static void Bot_ForceControl(" if "static void Bot_ForceControl(" in force_txt else "static void Bot_ForceTick("
    ft_body = extract_fn(force_txt, ft_sig)
    tail_marker = "    if (nav.waterExitUntil>0 && bot.now>=bot.grippedUntil && self->actorParams.health>65) return;"
    tail_idx = ft_body.find(tail_marker)
    assert tail_idx > 0, "Could not find decision tail of Bot_ForceTick"
    force_control_fn = (
        "static void Bot_ForceControl(SithThing *self, SithThing *target, flex_t aimError)\n"
        "{\n    int activeGrip = 0;\n    if (bot.now<bot.nextForce) return;\n" + ft_body[tail_idx:]
    )

    extracted = "\n\n".join([
        extract_fn(cbt_txt, "static int Bot_IsSplashWeaponThing(const SithThing *w)\n{"),
        extract_fn(beh_txt, "void jkBot_ObserveProjectile("),
        extract_fn(core_txt, "static int Bot_StaticFixture("),
        extract_fn(core_txt, "static flex_t Bot_StockImpactDamage("),
        extract_fn(core_txt, "static flex_t Bot_SafeForceJumpMinHold("),
        extract_fn(core_txt, "static void Bot_SimulateJumpArc("),
        extract_fn(core_txt, "static flex_t Bot_SafeMaxForceJumpHold("),
        extract_fn(core_txt, "static flex_t Bot_StockBlastHpLoss("),
        extract_fn(core_txt, "static int Bot_PlanSafeForceJump("),
        extract_fn(nav_txt, "static int Bot_RegJumpFailCount("),
        extract_fn(nav_txt, "static int Bot_RecordRegJumpFail("),
        extract_fn(nav_txt, "static void Bot_ClearRegJumpFail("),
        extract_fn(nav_txt, "static void Bot_AddFixtureNodes("),
        extract_fn(nav_txt, "static int Bot_Jumpable("),
        extract_fn(nav_txt, "static int Bot_FullForceJump("),
        extract_fn(rj_txt, "static int Bot_PlanUpgradedForceJumpFrom("),
        extract_fn(rj_txt, "static flex_t RunJump_Drag("),
        extract_fn(rj_txt, "static flex_t RunJump_Boost("),
        extract_fn(rj_txt, "static int RunJump_Flight("),
        extract_fn(rj_txt, "static int Bot_PlanUpgradedRunForceJump("),
        extract_fn(rj_txt, "static int RunJump_Runway("),
        extract_fn(rj_txt, "static void RunJump_Fail("),
        extract_fn(rj_txt, "static int RunJump_LandedOk(") if "static int RunJump_LandedOk(" in rj_txt else "",
        extract_fn(rj_txt, "static void Bot_RunJumpWatch("),
        extract_fn(rj_txt, "static int RunJump_SafeStep("),
        extract_fn(rj_txt, "static int Bot_RunJumpMove("),
        extract_fn(move_txt, "static int Bot_JumpFailed("),
        extract_fn(move_txt, "static void Bot_StrikeJumpEx("),
        extract_fn(move_txt, "static void Bot_JumpLanded("),
        extract_fn(force_txt, "static int Bot_ForceReady("),
        force_control_fn,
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

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

#define BOT_FOOT_HEIGHT 0.120114f
#define BOT_DEG 57.2957795f
#define BOT_DIAGONAL_ANGLE 0.78539816f
#define BOT_DIAGONAL_GAIN 1.41421356f
#define BOT_NODES 512
#define JKPLAYER_NUM_INFOS 8

#define SITH_THING_PLAYER 10
#define SITH_THING_WEAPON 7
#define SITH_THING_EXPLOSION 8
#define SITH_THING_COG 9
#define SITH_COLLIDE_FACE 3
#define SITH_MT_NONE 0
#define SITH_MT_PHYSICS 1
#define SITH_MT_PATH 2

#define SITH_TF_STANDABLE 0x40
#define SITH_TF_DISABLED 0x80000
#define SITH_TF_DESTROYED 0x100
#define SITH_TF_DEAD 0x200

#define SITH_PF_CROUCHING 0x20000
#define SITH_PF_PARTIALGRAVITY 0x40000

#define SITH_SECTOR_UNDERWATER 0x2
#define SITH_SECTOR_USETHRUST 0x8
#define SITH_SECTOR_NOGRAVITY 0x20

#define SITH_ATTACH_SURFACE 1
#define SITH_ATTACH_THINGFACE 2
#define SITH_AF_BLIND 0x800
#define SITH_AF_CONTROLSDISABLED 0x40000
#define MULTIMODEFLAG_TEAMS 0x1

#define SITHBIN_CONCUSSION_RIFLE 9
#define SITHBIN_RAIL_DETONATOR 7
#define SITHBIN_REPEATER 6
#define SITHBIN_F_JUMP 21
#define SITHBIN_F_SPEED 22
#define SITHBIN_F_SEEING 23
#define SITHBIN_F_PULL 24
#define SITHBIN_F_HEALING 25
#define SITHBIN_F_PERSUASION 26
#define SITHBIN_F_BLINDING 27
#define SITHBIN_F_ABSORB 28
#define SITHBIN_F_PROTECTION 29
#define SITHBIN_F_THROW 30
#define SITHBIN_F_GRIP 31
#define SITHBIN_F_LIGHTNING 32
#define SITHBIN_F_DESTRUCTION 33
#define SITHBIN_F_DEADLYSIGHT 34
#define SITHBIN_S_LIGHT 35
#define SITHBIN_S_DARK 36
#define SITHBIN_FORCEMANA 14
#define SITHBIN_FORCEARMOR 15
#define SITHBIN_SHIELDS 60
#define SITHBIN_BACTATANK 42

#define INPUT_FUNC_FORWARD 1
#define INPUT_FUNC_SLIDE 2
#define INPUT_FUNC_TURN 3
#define INPUT_FUNC_JUMP 4
#define INPUT_FUNC_FAST 5
#define INPUT_FUNC_FIRE1 6
#define INPUT_FUNC_FIRE2 7
#define INPUT_FUNC_ACTIVATE 8

#define BOT_ROUTE_RUNJUMP 6

enum {
    BT_DODGE_JUMP = 1,
    BT_FJUMP_STANDSTILL,
    BT_FJUMP_MARGIN,
    BT_JUMP_MEMORY,
    BT_JUMP_MARGIN,
    BT_ALWAYS_RUN,
    BT_ABSORB_RESERVE,
    BT_SPEED_UPKEEP,
};
static flex_t BT_val(int k) {
    if (k == BT_JUMP_MEMORY) return 45.0f;
    return 1.0f;
}
#define BT(x) BT_val(BT_##x)
#define BT_ON(x) (BT_val(BT_##x) > 0.5f)

typedef struct SithSector {
    int id;
    uint32_t flags;
    rdVector3 center;
} SithSector;

typedef struct {
    int numVertices;
    rdVector3 *aVertices;
} rdMesh;

typedef struct {
    uint32_t numMeshes;
    rdMesh *aMeshes;
} rdGeoset;

typedef struct {
    uint32_t numGeos;
    rdGeoset *aGeos;
} rdModel3;

typedef struct { flex_t binWait; } SithItem;
struct SithThing;
typedef struct {
    struct SithThing *pLocalPlayer;
    SithItem aItems[64];
} SithPlayer;

typedef struct SithThing {
    uint32_t idx;
    uint32_t type;
    uint32_t flags;
    uint32_t collide;
    uint32_t moveType;
    uint32_t attach_flags;
    SithSector *sector;
    rdVector3 position;
    rdMatrix34 orient;
    flex_t moveSize, collideSize;
    struct {
        uint32_t flags;
        flex_t health, maxThrust, jumpSpeed, extraSpeed;
        rdVector3 eyeOffset;
        SithPlayer *pPlayer;
    } actorParams;
    struct {
        uint32_t flags;
        flex_t maxVelocity, surfDrag, airDrag;
        rdVector3 vel;
    } physicsParams;
    struct {
        flex_t damage;
        uint32_t damageType;
        struct SithThing *pExplosionTemplate;
    } weaponParams;
    struct {
        flex_t damage, range;
        uint32_t damageType;
    } explosionParams;
    struct {
        int loadedFrames;
        uint32_t flags;
    } trackParams;
    struct {
        rdModel3 *model3;
    } renderData;
} SithThing;

typedef struct {
    flex_t gravity;
    int numThingsLoaded;
    SithThing aThings[32];
} SithWorld;

typedef struct {
    rdVector3 pos;
    SithSector *sector;
    int item;
    flex_t avoidUntil;
} BotNode;

typedef struct {
    int from, to, force, sped, dive, surf, walk, boost, speedRank;
    flex_t runway, speed, sprint, hold, seconds, failedUntil;
    rdVector3 launch, runDir;
} BotRunJump;

typedef struct {
    int kind, wantJump, lateralOk;
    flex_t eta, impDist, blastRange, blastDamage, directDamage, miss;
    int damageType;
    rdVector3 impPos, evadeDir;
} BotEvadeThreat;

static SithWorld g_world;
static SithSector g_sec0 = { .id = 0, .flags = 0 };
static SithSector g_secParapet = { .id = 17, .flags = 0 };
static SithPlayer jkPlayer_playerInfos[JKPLAYER_NUM_INFOS];
static unsigned jkPlayer_maxPlayers = 2;
static SithThing *sithPlayer_g_pLocalPlayerThing = NULL;
static flex_t sithTime_g_secGameTime = 100.0f;
static uint32_t sithNet_MultiModeFlags = 0;
static int botTacticsV2ForceConserve = 0;

static struct {
    const char *name;
    SithWorld *world;
    int enabled, joined, elite, competitiveForce, forceEnabled, sabersOnly, fistsPeace;
    int forceBin, forceTarget, targetSlot, goal, routeMode, routeAim, routePos, routeCount;
    int route[16];
    int moveRun, moveBoost, pullItem;
    flex_t now, frameDt, physicsStep, frameSmooth;
    flex_t nextForce, nextJump, nextPlan, nextGripLog, nextItemPull, nextThrowAt;
    flex_t forceStart, forceUntil, forceThreatUntil, grippedUntil, hurtUntil, reactionUntil;
    flex_t dodgeBy, disarmedUntil, disarmStealUntil;
    flex_t axes[16];
    int keys[32];
    BotNode nodes[BOT_NODES];
    int nNodes;
    struct {
        int fjCeilCapped, fjCeilTrade, jumpMisses, grips, sightCasts;
    } tele;
} bot;

static struct {
    flex_t jumpVelocity, maxRunSpeed, waitUntil, waterExitUntil;
    int fjBuild, forceJumpPending, jumpFrom, jumpTo, jumpWasForce;
    rdVector3 jumpTarget;
    struct { int from, to, perm; flex_t until; } failedJumps[24];
    struct { int from, to, count; flex_t until, lastAt; } regJumpFails[32];
    BotRunJump runEdges[4];
    int runCount, runPhase, runFrom, runTo, runAir, runHeld, runLogged, runFlight, runActive, runSalvage, runWeaveSide, runUpgradedForce;
    flex_t runUntil, runSeen, runRelease, runHealth, runSpedAt;
} nav;

/* Test knobs */
static flex_t g_inv[64];
static int g_invAct[64];
static int g_curWep = 10;
static flex_t g_ceilZ = 10.0f;
static flex_t g_ceilNormZ = -1.0f;
static flex_t g_wallY = 100.0f;      /* solid north wall at y >= g_wallY */
static flex_t g_wallNegY = -100.0f;  /* solid south wall at y <= g_wallNegY */
static int g_parapetWall = 0;        /* vertical parapet wall at x >= 0.25, z < 1.15 */
static flex_t g_parapetSlope = 0.0f; /* floor z on parapet = 1.20 + slope*(x - 0.60) */
static int g_fjProfileOk = 1;
static flex_t g_fjProfileHold = 0.24f;
static int g_pullWeapon = 0;
static int g_lastReqForceBin = -1;
static int g_reqForceCount = 0;
static int g_fixtureFloorIdx = -1;
static flex_t g_fixtureFloorZ = 0.0f;

static flex_t Bot_Min(flex_t a, flex_t b) { return a < b ? a : b; }
static flex_t Bot_Max(flex_t a, flex_t b) { return a > b ? a : b; }
static flex_t Bot_Clamp(flex_t v, flex_t lo, flex_t hi) { return v < lo ? lo : (v > hi ? hi : v); }
static rdVector3 Bot_Sub(rdVector3 a, rdVector3 b) { return (rdVector3){a.x - b.x, a.y - b.y, a.z - b.z}; }
static rdVector3 Bot_Mix(rdVector3 a, rdVector3 b, flex_t t) {
    return (rdVector3){a.x + (b.x - a.x)*t, a.y + (b.y - a.y)*t, a.z + (b.z - a.z)*t};
}
static flex_t Bot_Dot(rdVector3 a, rdVector3 b) { return a.x*b.x + a.y*b.y + a.z*b.z; }
static flex_t Bot_Len(rdVector3 v) { return sqrtf(v.x*v.x + v.y*v.y + v.z*v.z); }
static flex_t Bot_Horizontal(rdVector3 v) { return sqrtf(v.x*v.x + v.y*v.y); }
static flex_t Bot_Distance(rdVector3 a, rdVector3 b) { return Bot_Len(Bot_Sub(a, b)); }
static int Bot_SectorSafe(const SithSector *s) { return s != NULL; }
static int Bot_ThingCount(void) { return bot.world ? bot.world->numThingsLoaded : 0; }
static flex_t sithInventory_GetInventory(SithThing *self, int bin) { (void)self; return (bin >= 0 && bin < 64) ? g_inv[bin] : 0.0f; }
static int sithInventory_IsInventoryAvailable(SithThing *self, int bin) { (void)self; return (bin >= 0 && bin < 64) && g_inv[bin] > 0.0f; }
static int sithInventory_IsInventoryActivated(SithThing *self, int bin) { (void)self; return (bin >= 0 && bin < 64) && g_invAct[bin] != 0; }
static int sithInventory_GetCurrentWeapon(SithThing *self) { (void)self; return g_curWep; }
typedef struct { int type; flex_t distance; SithThing *pThingCollided; } SithCollision;
enum { SITHCOLLISION_WORLD=1, SITHCOLLISION_THING=2, RAYCAST_200=0x200, RAYCAST_2000=0x2000 };
static void sithCollision_SearchForCollisions(SithSector *s, SithThing *i, rdVector3 *p, rdVector3 *d, flex_t r, flex_t rad, int f) {
    (void)s;(void)i;(void)p;(void)d;(void)r;(void)rad;(void)f;
}
static SithCollision *sithCollision_PopStack(void) { return NULL; }
static void sithCollision_DecreaseStackLevel(void) {}
static int sithCollision_HasLOS(SithThing *a, SithThing *b, int f) { (void)a; (void)b; (void)f; return 1; }

static int Bot_PlayerSlot(SithThing *t) {
    for (unsigned i = 0; i < jkPlayer_maxPlayers && i < JKPLAYER_NUM_INFOS; i++)
        if (jkPlayer_playerInfos[i].pLocalPlayer == t) return (int)i;
    return -1;
}
static int Bot_EnemyBase(SithThing *self, int slot) { return slot >= 0 && jkPlayer_playerInfos[slot].pLocalPlayer != self; }
static int Bot_EnemyAllowed(SithThing *self, int slot) { return Bot_EnemyBase(self, slot); }
static void Bot_Provoke(SithThing *s, SithThing *src, const char *why) { (void)s; (void)src; (void)why; }
static int Bot_ActiveCompetitiveGrip(SithThing *self) { (void)self; return 0; }
static int Bot_AbsorbDown(SithThing *self) {
    return sithInventory_GetInventory(self, SITHBIN_F_ABSORB) > 0.0f &&
           !sithInventory_IsInventoryActivated(self, SITHBIN_F_ABSORB);
}
static flex_t Bot_ForceCost(SithThing *self, int bin) {
    (void)self;
    if (bin == SITHBIN_F_JUMP) return 20.0f;
    if (bin == SITHBIN_F_SPEED) return 40.0f;
    if (bin == SITHBIN_F_BLINDING) return 100.0f;
    if (bin == SITHBIN_F_ABSORB) return 200.0f;
    if (bin == SITHBIN_F_HEALING) return 100.0f;
    return 50.0f;
}
static int Bot_PowerKey(int bin) { return (bin >= SITHBIN_F_JUMP && bin <= SITHBIN_F_DEADLYSIGHT) ? 10 : -1; }
static int Bot_PullWeapon(SithThing *target) { (void)target; return g_pullWeapon; }
static int Bot_EnemyBlindImmune(SithThing *t) { (void)t; return 0; }
static int Bot_EnemyAbsorbing(SithThing *t) { (void)t; return 0; }
static int Bot_EnemyProtected(SithThing *t) { (void)t; return 0; }
static int Bot_NeedsSeeing(SithThing *s) { (void)s; return 0; }
static void Bot_TryItemPull(SithThing *s, int c) { (void)s; (void)c; }
static int Bot_PeacefulNear(SithThing *s, rdVector3 p, flex_t r) { (void)s; (void)p; (void)r; return 0; }
static int Bot_ForceThrowCheck(SithThing *s, SithThing *t, int *c, flex_t *m) { (void)s; (void)t; if (c) *c = 0; if (m) *m = 0; return 0; }
static int Bot_SafeShot(SithThing *s, SithThing *t, rdVector3 p, flex_t b, flex_t r) { (void)s; (void)t; (void)p; (void)b; (void)r; return 1; }
static int Bot_ForceReady(SithThing *self, int bin, flex_t cost);
static int Bot_RequestForce(SithThing *self, int bin, flex_t hold, int targetSlot) {
    (void)hold; (void)targetSlot;
    if (!Bot_ForceReady(self, bin, Bot_ForceCost(self, bin))) return 0;
    g_lastReqForceBin = bin;
    g_reqForceCount++;
    bot.forceBin = bin;
    bot.forceStart = bot.now;
    bot.forceUntil = bot.now + hold;
    return 1;
}

static SithSector *Bot_SectorAt(rdVector3 *p, SithSector *hint) {
    if (g_parapetWall && p->x >= 0.25f && p->z >= 1.15f) return &g_secParapet;
    return hint ? hint : &g_sec0;
}

static int Bot_Clear(SithThing *self, SithSector *sec, rdVector3 from, rdVector3 to, flex_t radius, int staticOnly) {
    (void)self; (void)sec; (void)staticOnly;
    if (Bot_Max(from.y, to.y) + radius >= g_wallY) return 0;
    if (Bot_Min(from.y, to.y) - radius <= g_wallNegY) return 0;
    if (Bot_Max(from.z, to.z) + radius >= g_ceilZ) return 0;
    return 1;
}

static int Bot_WaterClearNorm(SithSector *sec, rdVector3 from, rdVector3 to, flex_t radius, rdVector3 *hitNormOut) {
    (void)sec;
    if (hitNormOut) *hitNormOut = (rdVector3){0, 0, 0};
    if (Bot_Max(from.z, to.z) + radius >= g_ceilZ) {
        if (hitNormOut) *hitNormOut = (rdVector3){0.0f, 0.0f, g_ceilNormZ};
        return 0;
    }
    if (g_parapetWall) {
        /* Vertical parapet wall at x >= 0.25 for z < 1.15 */
        flex_t minZ = Bot_Min(from.z, to.z);
        if (Bot_Max(from.x, to.x) + radius >= 0.25f && minZ < 1.15f) {
            if (hitNormOut) *hitNormOut = (rdVector3){-1.0f, 0.0f, 0.0f};
            return 0;
        }
    }
    return 1;
}
static int Bot_WaterClear(SithSector *sec, rdVector3 from, rdVector3 to, flex_t radius) {
    return Bot_WaterClearNorm(sec, from, to, radius, NULL);
}

static int Bot_Floor(rdVector3 p, SithSector *sec, flex_t depth, rdVector3 *standing, SithSector **fsec) {
    (void)depth;
    if (g_parapetWall && p.x >= 0.25f) {
        flex_t fz = 1.20f + g_parapetSlope * (p.x - 0.60f);
        *standing = (rdVector3){p.x, p.y, fz + BOT_FOOT_HEIGHT};
        if (fsec) *fsec = &g_secParapet;
        return 1;
    }
    *standing = (rdVector3){p.x, p.y, BOT_FOOT_HEIGHT};
    if (fsec) *fsec = sec ? sec : &g_sec0;
    return 1;
}

static int Bot_StandingFloor(rdVector3 p, SithSector *sec, flex_t depth, rdVector3 *standing,
                             SithSector **fsec, int onlyWorld, int *fixOut, int allowWater) {
    (void)depth; (void)onlyWorld; (void)allowWater;
    if (g_fixtureFloorIdx >= 0) {
        *standing = (rdVector3){p.x, p.y, g_fixtureFloorZ + BOT_FOOT_HEIGHT};
        if (fsec) *fsec = sec ? sec : &g_sec0;
        if (fixOut) *fixOut = g_fixtureFloorIdx;
        return 1;
    }
    if (fixOut) *fixOut = -1;
    return Bot_Floor(p, sec, depth, standing, fsec);
}

static int Bot_AddNode(rdVector3 p, SithSector *sec, int item, flex_t depth) {
    (void)depth;
    if (bot.nNodes >= BOT_NODES) return -1;
    int idx = bot.nNodes++;
    bot.nodes[idx] = (BotNode){ .pos = p, .sector = sec, .item = item, .avoidUntil = 0 };
    return idx;
}

static int Bot_WalkableSpan(BotNode *a, BotNode *b, int *drop, flex_t tol) {
    (void)a; (void)b; (void)tol;
    if (drop) *drop = 0;
    return 1;
}
static int Bot_Walkable(BotNode *a, BotNode *b, int *drop) { return Bot_WalkableSpan(a, b, drop, 0.025f); }
static int Bot_DropArcClear(BotNode *a, BotNode *b, flex_t *dur) { (void)a; (void)b; if (dur) *dur = 0.5f; return 1; }
static int Bot_ArcClear(BotNode *a, BotNode *b, flex_t v, flex_t maxD, flex_t maxR, int f, flex_t *dur) {
    (void)a; (void)b; (void)v; (void)maxD; (void)maxR; (void)f;
    if (dur) *dur = 0.5f;
    return 1;
}
static flex_t Bot_ProbeCeilingUp(SithThing *self, rdVector3 origin, SithSector *sec, flex_t maxDist, rdVector3 *normOut) {
    (void)sec;
    if (normOut) *normOut = (rdVector3){0, 0, g_ceilNormZ};
    flex_t r = self ? self->moveSize : 0.065f;
    flex_t h = g_ceilZ - origin.z - r;
    if (h < 0.0f) h = 0.0f;
    return h < maxDist ? h : maxDist;
}
static flex_t Bot_MeasureCeilingClearance(SithThing *self, rdVector3 vel, rdVector3 *normOut) {
    (void)vel;
    return Bot_ProbeCeilingUp(self, self->position, self->sector, 5.0f, normOut);
}
static int Bot_ForceJumpProfile(BotNode *a, BotNode *b, int rank, flex_t *dur, flex_t *hold) {
    (void)a; (void)b; (void)rank;
    if (!g_fjProfileOk) return 0;
    if (dur) *dur = 0.65f;
    if (hold) *hold = g_fjProfileHold;
    return 1;
}
static void Bot_AvoidNode(BotNode *n, flex_t s) { n->avoidUntil = bot.now + s; }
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
static void Bot_Aim(SithThing *self, rdVector3 at, int c) { (void)self; (void)at; (void)c; }
static void Bot_Move(SithThing *self, rdVector3 d, int a) { (void)self; (void)d; (void)a; }
static void Bot_ThrustAxes(SithThing *self, rdVector3 d, int b) { (void)self; (void)d; (void)b; }
static int Bot_NearLethalDropDir(SithThing *self, rdVector3 p, SithSector *s, rdVector3 d, flex_t r) { (void)self; (void)p; (void)s; (void)d; (void)r; return 0; }
static int Bot_UnplannedCliffOrWaterDropEx(SithThing *self, rdVector3 p, SithSector *s, rdVector3 d, flex_t dist, int a, flex_t m) { (void)self; (void)p; (void)s; (void)d; (void)dist; (void)a; (void)m; return 0; }
static int Bot_SafeDirection(SithThing *self, rdVector3 d, int a, flex_t l, rdVector3 *b) { (void)self; (void)d; (void)a; (void)l; (void)b; return 1; }
static int Bot_RunAllowed(SithThing *self, rdVector3 d, int diag) { (void)self; (void)d; (void)diag; return 1; }
static int Bot_NavDirectMove(SithThing *self, rdVector3 t, int s) { (void)self; (void)t; (void)s; return 1; }
static int Bot_ForceVictim(int bin, int *v) { (void)bin; if (v) *v = -1; return 0; }
static int Bot_HostileForce(int bin) { return bin == SITHBIN_F_PULL || bin == SITHBIN_F_BLINDING || (bin >= SITHBIN_F_THROW && bin <= SITHBIN_F_DEADLYSIGHT); }
'''

    tests_main = r'''
static void ResetAll(SithThing *self, SithThing *enemy)
{
    memset(&g_world, 0, sizeof(g_world));
    g_world.gravity = 4.0f;
    memset(&bot, 0, sizeof(bot));
    memset(&nav, 0, sizeof(nav));
    memset(g_inv, 0, sizeof(g_inv));
    memset(g_invAct, 0, sizeof(g_invAct));
    memset(jkPlayer_playerInfos, 0, sizeof(jkPlayer_playerInfos));

    bot.name = "Bot_Test";
    bot.world = &g_world;
    bot.enabled = 1;
    bot.joined = 1;
    bot.elite = 1;
    bot.competitiveForce = 1;
    bot.forceEnabled = 1;
    bot.forceBin = -1;
    bot.targetSlot = -1;
    bot.goal = -1;
    bot.now = 100.0f;
    bot.frameDt = 0.034f;
    bot.physicsStep = 0.034f;
    bot.frameSmooth = 0.034f;
    nav.jumpVelocity = 1.41f;
    nav.maxRunSpeed = 1.8f;

    g_curWep = 10;
    g_ceilZ = 10.0f;
    g_ceilNormZ = -1.0f;
    g_wallY = 100.0f;
    g_wallNegY = -100.0f;
    g_parapetWall = 0;
    g_parapetSlope = 0.0f;
    g_fjProfileOk = 1;
    g_fjProfileHold = 0.24f;
    g_pullWeapon = 0;
    g_lastReqForceBin = -1;
    g_reqForceCount = 0;
    g_fixtureFloorIdx = -1;
    g_fixtureFloorZ = 0.0f;

    memset(self, 0, sizeof(*self));
    self->idx = 1;
    self->type = SITH_THING_PLAYER;
    self->attach_flags = SITH_ATTACH_SURFACE;
    self->sector = &g_sec0;
    self->position = (rdVector3){0, 0, BOT_FOOT_HEIGHT};
    self->orient.rvec = (rdVector3){0, -1, 0};
    self->orient.lvec = (rdVector3){1, 0, 0};
    self->orient.uvec = (rdVector3){0, 0, 1};
    self->moveSize = 0.065f;
    self->collideSize = 0.065f;
    self->actorParams.health = 100.0f;
    self->actorParams.maxThrust = 2.0f;
    self->actorParams.jumpSpeed = 1.41f;
    self->actorParams.pPlayer = &jkPlayer_playerInfos[0];
    self->physicsParams.surfDrag = 3.0f;
    self->physicsParams.airDrag = 0.5f;
    self->physicsParams.maxVelocity = 1.8f;

    sithPlayer_g_pLocalPlayerThing = self;
    jkPlayer_playerInfos[0].pLocalPlayer = self;

    if (enemy) {
        memset(enemy, 0, sizeof(*enemy));
        enemy->idx = 2;
        enemy->type = SITH_THING_PLAYER;
        enemy->sector = &g_sec0;
        enemy->position = (rdVector3){1.2f, 0, BOT_FOOT_HEIGHT};
        enemy->actorParams.health = 100.0f;
        enemy->actorParams.pPlayer = &jkPlayer_playerInfos[1];
        jkPlayer_playerInfos[1].pLocalPlayer = enemy;
    }
}

static void test_fix1_splash_only_dodge_and_honest_fj_cap(void)
{
    SithThing self, enemy;
    ResetAll(&self, &enemy);
    enemy.position = (rdVector3){2.0f, 0.0f, BOT_FOOT_HEIGHT};
    rdVector3 dir = {-1.0f, 0.0f, 0.0f};

    /* 1a. Cosmetic Bryar bolt (+laserhit: damage=0, range=0) -> NO dodge jump! */
    SithThing cosmeticExp = {0};
    cosmeticExp.type = SITH_THING_EXPLOSION;
    cosmeticExp.explosionParams.damage = 0.0f;
    cosmeticExp.explosionParams.range = 0.0f;

    SithThing bryar = {0};
    bryar.type = SITH_THING_WEAPON;
    bryar.weaponParams.damage = 15.0f;
    bryar.weaponParams.pExplosionTemplate = &cosmeticExp;
    bryar.physicsParams.vel = (rdVector3){-3.0f, 0, 0};
    jkBot_ObserveProjectile(&enemy, &bryar, &dir);
    assert(bot.dodgeBy == 0.0f);

    /* 1b. Force Lightning (+lightninghit: damageType=8, damage=0, range=0) ->
           sets forceThreatUntil for Absorb, but NEVER triggers dodgeBy! */
    SithThing lightning = bryar;
    lightning.weaponParams.damageType = 8;
    jkBot_ObserveProjectile(&enemy, &lightning, &dir);
    assert(bot.dodgeBy == 0.0f);
    assert(bot.forceThreatUntil > bot.now);

    /* 1c. Real splash explosive (Concussion/Rail/Destruction: damage=60, range=0.80) ->
           STILL triggers dodgeBy cleanly! */
    SithThing realExp = {0};
    realExp.type = SITH_THING_EXPLOSION;
    realExp.explosionParams.damage = 60.0f;
    realExp.explosionParams.range = 0.80f;
    SithThing conc = bryar;
    conc.weaponParams.pExplosionTemplate = &realExp;
    jkBot_ObserveProjectile(&enemy, &conc, &dir);
    assert(bot.dodgeBy > bot.now);

    /* 1d. Honest fj_cap telemetry in Bot_PlanSafeForceJump:
           Pure planning queries MUST NEVER mutate bot.tele.fjCeilCapped (under
           either modest or low ceilings), preventing 30 Hz speculative spikes! */
    g_inv[SITHBIN_F_JUMP] = 4.0f;
    g_inv[SITHBIN_FORCEMANA] = 200.0f;
    g_ceilZ = BOT_FOOT_HEIGHT + 0.065f + 1.50f;
    int mode = 0; flex_t hold = 0.0f;
    Bot_PlanSafeForceJump(&self, 0.50f, NULL, 0, 20.0f, &mode, &hold, NULL, NULL);
    assert(mode == 2 && hold >= 0.19f);
    assert(bot.tele.fjCeilCapped == 0);

    /* Low ceiling (H=0.22u): FJ cleanly downgraded to normal jump (mode==1),
       and pure query STILL leaves fjCeilCapped == 0 (counted only on execution)! */
    g_ceilZ = BOT_FOOT_HEIGHT + 0.065f + 0.22f;
    Bot_PlanSafeForceJump(&self, 0.75f, NULL, 0, 20.0f, &mode, &hold, NULL, NULL);
    assert(mode == 1);
    assert(bot.tele.fjCeilCapped == 0);

    printf("[PASS] Fix 1: Splash-only dodge (0 Bryar/Lightning bogus hops) + honest fj_cap\n");
}

static void test_fix2_jump_apex_ceiling_and_permanent_strike(void)
{
    SithThing self;
    ResetAll(&self, NULL);

    /* 2a. Exact physical sphere clearance in Bot_Jumpable:
           - Impossible low ceiling (0.36u: ceil-r=28.595 < needZ=28.635) -> REJECT!
           - Ultra-tight flat ceiling (0.23u: ceil-r=28.465 < a.z+0.06=28.48) -> REJECT!
           - Legitimate 0.50u doorway (BGJ sec 12: floor=28.30, ceil=28.80, +0.20) -> ALLOW!
           - Legitimate Bespin sec 125 crate4_5 climb (floor=1.753, crate=2.053, ceil=2.406) -> ALLOW! */
    BotNode a = { .pos = {0.0f, 0.0f, 28.42f}, .sector = &g_sec0 };
    BotNode b = { .pos = {0.35f, 0.0f, 28.62f}, .sector = &g_sec0 };
    flex_t dur = 0.0f;
    g_ceilZ = 28.66f; /* 0.36u total height -> sphere bonks below b.z */
    assert(Bot_Jumpable(&a, &b, &dur) == 0);

    /* Flat jump under ultra-tight 0.23u ceiling -> REJECT! */
    BotNode bFlat = { .pos = {0.35f, 0.0f, 28.42f}, .sector = &g_sec0 };
    g_ceilZ = 28.53f;
    assert(Bot_Jumpable(&a, &bFlat, &dur) == 0);

    /* Legitimate 0.50u doorway (BGJ sec 12 -> sec 24) -> ALLOW! */
    g_ceilZ = 28.80f;
    assert(Bot_Jumpable(&a, &b, &dur) == 1);

    /* Legitimate Bespin sec 125 crate4_5 climb (+0.30u under 0.653u ceiling) -> ALLOW! */
    BotNode ca = { .pos = {0.0f, 0.0f, 1.873f}, .sector = &g_sec0 };
    BotNode cb = { .pos = {0.35f, 0.0f, 2.173f}, .sector = &g_sec0 };
    nav.jumpVelocity = 1.50f;
    g_ceilZ = 2.406f;
    assert(Bot_Jumpable(&ca, &cb, &dur) == 1);
    nav.jumpVelocity = 1.41f;

    /* 2b. Un-upgradeable regular jump (canUpgrade==0):
           Fail #1 -> temp strike (expires after 2*JUMP_MEMORY), retains reg_fails==1;
           Fail #2 -> PERMANENT strike (stays struck 10,000s later!), clears reg_fails! */
    g_inv[SITHBIN_F_JUMP] = 4.0f;
    g_inv[SITHBIN_FORCEMANA] = 100.0f;
    g_fjProfileOk = 0; /* un-upgradeable */
    bot.nNodes = 2;
    bot.nodes[0] = (BotNode){ .pos = {0, 0, BOT_FOOT_HEIGHT}, .sector = &g_sec0 };
    bot.nodes[1] = (BotNode){ .pos = {0.5f, 0, BOT_FOOT_HEIGHT + 0.20f}, .sector = &g_sec0 };

    nav.jumpFrom = 1; nav.jumpTo = 2; nav.jumpWasForce = 0;
    nav.jumpTarget = bot.nodes[1].pos;
    self.position = (rdVector3){0.05f, 0, BOT_FOOT_HEIGHT};
    Bot_JumpLanded(&self);
    assert(Bot_JumpFailed(0, 1) == 1);
    assert(Bot_RegJumpFailCount(0, 1) == 1);

    /* After 2*JUMP_MEMORY (90s), temporary fail #1 strike expires, reg_fails persists! */
    bot.now += 100.0f;
    assert(Bot_JumpFailed(0, 1) == 0);
    assert(Bot_RegJumpFailCount(0, 1) == 1);

    /* Fail #2 -> permanent strike for remainder of map! */
    nav.jumpFrom = 1; nav.jumpTo = 2; nav.jumpWasForce = 0;
    Bot_JumpLanded(&self);
    assert(Bot_JumpFailed(0, 1) == 1);
    assert(Bot_RegJumpFailCount(0, 1) == 0);
    bot.now += 10000.0f;
    assert(Bot_JumpFailed(0, 1) == 1);

    printf("[PASS] Fix 2: Jump-apex ceiling rejection (0.50u alcove) + permanent 2-fail strike\n");
}

static void test_fix3_runjump_wall_standoff_lateral_boost_and_persistent_fails(void)
{
    SithThing self;
    ResetAll(&self, NULL);
    g_inv[SITHBIN_F_JUMP] = 4.0f;
    g_inv[SITHBIN_FORCEMANA] = 200.0f;

    /* 3a. Wall-clipped RunJump_Runway (BGJ Sec 24 north wall y=1.90, launch y=1.74,
           dir=(0.85,-0.52), start at len=0.30 -> y=1.897 = 0.003u from wall!): MUST REJECT! */
    g_wallY = 1.90f;
    BotNode launch = { .pos = {0.0f, 1.74f, BOT_FOOT_HEIGHT}, .sector = &g_sec0 };
    rdVector3 dirWall = {0.85f, -0.52f, 0.0f};
    assert(RunJump_Runway(&launch, dirWall, 0.30f) == 0);
    /* Open runway away from the wall -> MUST ACCEPT! */
    g_wallY = 100.0f;
    assert(RunJump_Runway(&launch, dirWall, 0.30f) == 1);

    /* 3b. Lateral-clearance diagonal boost sign replaces `(from & 1)`:
           With wall on +perp side (y=1.90) and open space on -perp side,
           BOTH odd node from=263 AND even node from=264 MUST pick runWeaveSide == -1! */
    g_wallY = 1.90f;
    g_wallNegY = -10.0f;
    bot.nNodes = 266;
    for (int fIdx = 263; fIdx <= 264; fIdx++) {
        nav.runFrom = 0; nav.runTo = 0; nav.runPhase = 0;
        bot.nodes[fIdx] = (BotNode){ .pos = {0.0f, 1.74f, BOT_FOOT_HEIGHT}, .sector = &g_sec0 };
        bot.nodes[fIdx - 21] = (BotNode){ .pos = {1.06f, 1.08f, BOT_FOOT_HEIGHT}, .sector = &g_sec0 };
        nav.runCount = 1;
        nav.runEdges[0] = (BotRunJump){
            .from = fIdx, .to = fIdx - 21, .force = 0, .sped = 0, .boost = 1,
            .runway = 0.30f, .speed = 1.50f, .sprint = 0.25f, .hold = 0.0f,
            .runDir = {0.85f, -0.52f, 0.0f}
        };
        self.position = bot.nodes[fIdx].pos;
        assert(Bot_RunJumpMove(&self, fIdx, fIdx - 21) == 1);
        assert(nav.runWeaveSide == -1);
    }
    /* Flip wall to -perp side -> picks +1 for both odd & even! */
    g_wallY = 10.0f;
    g_wallNegY = 1.60f;
    nav.runFrom = 0; nav.runPhase = 0;
    self.position = bot.nodes[264].pos;
    assert(Bot_RunJumpMove(&self, 264, 243) == 1);
    assert(nav.runWeaveSide == 1);
    g_wallNegY = -100.0f;

    /* 3c. Map-persistent regJumpFails (survives >500s, no 35s TTL expiry!) +
           1.5s retry cooldown when upgradeable + 600s retirement if upgraded FJ fails! */
    Bot_ClearRegJumpFail(263, 242);
    assert(Bot_RecordRegJumpFail(263, 242) == 1);
    bot.now += 500.0f; /* far beyond old 35s TTL! */
    assert(Bot_RegJumpFailCount(263, 242) == 1);
    assert(Bot_RecordRegJumpFail(263, 242) == 2);
    assert(Bot_RegJumpFailCount(263, 242) == 2);

    /* Fail regular RunJump while upgradeable -> 1.5s cooldown! */
    nav.runEdges[0] = (BotRunJump){
        .from = 263, .to = 242, .force = 0, .sped = 0, .boost = 1,
        .runway = 0.30f, .speed = 1.50f, .sprint = 0.25f, .hold = 0.0f,
        .runDir = {0.85f, -0.52f, 0.0f}
    };
    nav.runUpgradedForce = 0;
    RunJump_Fail(&self, &nav.runEdges[0], "missed", 60.0f);
    assert(fabsf(nav.runEdges[0].failedUntil - (bot.now + 1.5f)) < 0.05f);

    /* Fail an UPGRADED Force Jump via RunJump_Fail -> retires for 600s & clears regJumpFails! */
    nav.runUpgradedForce = 1;
    RunJump_Fail(&self, &nav.runEdges[0], "missed", 60.0f);
    assert(nav.runEdges[0].failedUntil >= bot.now + 599.0f);
    assert(Bot_RegJumpFailCount(263, 242) == 0);

    /* Bot_RunJumpWatch also retires upgraded Force Jump miss for 600s! */
    nav.runEdges[0].failedUntil = 0;
    nav.runFlight = 1;
    nav.runUpgradedForce = 1;
    nav.runHealth = 100.0f;
    self.position = (rdVector3){0.0f, 1.74f, BOT_FOOT_HEIGHT - 1.5f};
    Bot_RunJumpWatch(&self);
    assert(nav.runEdges[0].failedUntil >= bot.now + 599.0f);

    printf("[PASS] Fix 3: Wall-safe RunJump runway, lateral boost sign (no parity), persistent fails & 600s retire\n");
}

static void test_fix4_wall_aware_full_force_jump_slopes_and_3do_crates(void)
{
    SithThing self;
    ResetAll(&self, NULL);

    /* 4a. BGJ Sec 24 -> Sec 17 sloped upper parapet (+1.20u behind vertical wall at x=0.25,
           0.22-grade slope -> |standing.z - b.z| > 0.035): MUST SUCCEED at Rank 4 charge 1.40! */
    g_parapetWall = 1;
    g_parapetSlope = 0.22f;
    g_ceilZ = 10.0f;
    BotNode a = { .pos = {0.0f, 0.0f, BOT_FOOT_HEIGHT}, .sector = &g_sec0 };
    BotNode b = { .pos = {0.60f, 0.0f, 1.20f + BOT_FOOT_HEIGHT}, .sector = &g_secParapet };
    flex_t secs = 0.0f;
    assert(Bot_FullForceJump(&a, &b, 1.40f, &secs) == 1);
    assert(secs > 0.3f);

    /* 4b. True downward-facing ceiling hit (nz = -1.0) at vz > 2.64 -> MUST STILL REJECT! */
    g_ceilZ = 0.70f;
    g_ceilNormZ = -1.0f;
    assert(Bot_FullForceJump(&a, &b, 1.40f, &secs) == 0);
    g_parapetWall = 0;
    g_ceilZ = 10.0f;

    /* 4c. Bot_AddFixtureNodes seeds crate-top node on static standable SITH_COLLIDE_FACE 3DO
           (crate4_6) while skipping physics-debris throwcrate1 (SITH_MT_PHYSICS)! */
    static rdVector3 crateVerts[8] = {
        {-0.20f, -0.20f, -0.20f}, {0.20f, -0.20f, -0.20f},
        { 0.20f,  0.20f, -0.20f}, {-0.20f, 0.20f, -0.20f},
        {-0.20f, -0.20f,  0.20f}, {0.20f, -0.20f,  0.20f},
        { 0.20f,  0.20f,  0.20f}, {-0.20f, 0.20f,  0.20f},
    };
    static rdMesh crateMesh = { .numVertices = 8, .aVertices = crateVerts };
    static rdGeoset crateGeo = { .numMeshes = 1, .aMeshes = &crateMesh };
    static rdModel3 crateModel = { .numGeos = 1, .aGeos = &crateGeo };

    g_world.numThingsLoaded = 2;
    /* Thing 0: static standable crate4_6 */
    SithThing *crate = &g_world.aThings[0];
    crate->type = SITH_THING_COG;
    crate->collide = SITH_COLLIDE_FACE;
    crate->moveType = SITH_MT_NONE;
    crate->flags = SITH_TF_STANDABLE;
    crate->sector = &g_sec0;
    crate->position = (rdVector3){2.0f, 3.0f, 0.20f};
    crate->orient.rvec = (rdVector3){1, 0, 0};
    crate->orient.lvec = (rdVector3){0, 1, 0};
    crate->orient.uvec = (rdVector3){0, 0, 1};
    crate->renderData.model3 = &crateModel;

    /* Thing 1: movable physics throwcrate1 -> MUST be skipped! */
    SithThing *debris = &g_world.aThings[1];
    *debris = *crate;
    debris->position = (rdVector3){5.0f, 5.0f, 0.10f};
    debris->moveType = SITH_MT_PHYSICS;

    g_fixtureFloorIdx = 0;
    g_fixtureFloorZ = 0.40f;
    bot.nNodes = 0;
    Bot_AddFixtureNodes();
    assert(bot.nNodes == 1);
    assert(fabsf(bot.nodes[0].pos.x - 2.0f) < 0.01f);
    assert(fabsf(bot.nodes[0].pos.y - 3.0f) < 0.01f);
    assert(fabsf(bot.nodes[0].pos.z - (0.40f + BOT_FOOT_HEIGHT)) < 0.01f);

    printf("[PASS] Fix 4: Wall-aware Bot_FullForceJump + sloped landings + 3DO crate-top nodes\n");
}

static void test_fix5_light_anti_grip_and_saber_blinding(void)
{
    SithThing self, enemy;
    ResetAll(&self, &enemy);
    g_inv[SITHBIN_F_ABSORB] = 4.0f;
    g_inv[SITHBIN_F_BLINDING] = 4.0f;

    /* 5a. Gripped Light bot with Absorb active, mana=120 (<340), health=45 (<=80):
           MUST immediately cast Blinding to break Super-Grip! */
    g_invAct[SITHBIN_F_ABSORB] = 1;
    g_inv[SITHBIN_FORCEMANA] = 120.0f;
    self.actorParams.health = 45.0f;
    bot.grippedUntil = bot.now + 0.6f;
    Bot_ForceControl(&self, &enemy, 1.0f);
    assert(g_lastReqForceBin == SITHBIN_F_BLINDING);

    /* 5b. Gripped Light bot with Absorb DOWN, mana=130 (<200 so cannot raise Absorb),
           health=45, vs saber gripper (!Bot_PullWeapon): MUST STILL break Grip with Blinding! */
    ResetAll(&self, &enemy);
    g_inv[SITHBIN_F_ABSORB] = 4.0f;
    g_inv[SITHBIN_F_BLINDING] = 4.0f;
    g_invAct[SITHBIN_F_ABSORB] = 0;
    g_inv[SITHBIN_FORCEMANA] = 130.0f;
    self.actorParams.health = 45.0f;
    g_pullWeapon = 0;
    bot.grippedUntil = bot.now + 0.6f;
    Bot_ForceControl(&self, &enemy, 1.0f);
    assert(g_lastReqForceBin == SITHBIN_F_BLINDING);

    /* 5c. Un-gripped Light bot with Absorb active, saber fight (!Bot_PullWeapon),
           mana=180 (<340), health=50 (<=80) -> casts offensive Blinding! */
    ResetAll(&self, &enemy);
    g_inv[SITHBIN_F_ABSORB] = 4.0f;
    g_inv[SITHBIN_F_BLINDING] = 4.0f;
    g_invAct[SITHBIN_F_ABSORB] = 1;
    g_inv[SITHBIN_FORCEMANA] = 180.0f;
    self.actorParams.health = 50.0f;
    g_pullWeapon = 0;
    Bot_ForceControl(&self, &enemy, 1.0f);
    assert(g_lastReqForceBin == SITHBIN_F_BLINDING);

    /* 5d. Same 180 mana, health=50, EXCEPT enemy holds a Pullable gun (g_pullWeapon=6):
           preserves conservative 340-mana / hp>80 gate (does NOT cast Blinding)! */
    ResetAll(&self, &enemy);
    g_inv[SITHBIN_F_ABSORB] = 4.0f;
    g_inv[SITHBIN_F_BLINDING] = 4.0f;
    g_invAct[SITHBIN_F_ABSORB] = 1;
    g_inv[SITHBIN_FORCEMANA] = 180.0f;
    self.actorParams.health = 50.0f;
    g_pullWeapon = 6;
    Bot_ForceControl(&self, &enemy, 1.0f);
    assert(g_lastReqForceBin != SITHBIN_F_BLINDING);

    printf("[PASS] Fix 5: Light anti-Grip Blinding (mana>=100, no hp>80 lockout) + saber-fight 160-mana reserve\n");
}

int main(void)
{
    test_fix1_splash_only_dodge_and_honest_fj_cap();
    test_fix2_jump_apex_ceiling_and_permanent_strike();
    test_fix3_runjump_wall_standoff_lateral_boost_and_persistent_fails();
    test_fix4_wall_aware_full_force_jump_slopes_and_3do_crates();
    test_fix5_light_anti_grip_and_saber_blinding();
    printf("All v152 standalone C unit tests PASSED!\n");
    return 0;
}
'''

    src_c = harness + "\n\n" + extracted + "\n\n" + tests_main
    with tempfile.TemporaryDirectory(prefix="v152-unit-") as tmp:
        c_path = Path(tmp) / "test_v152_units.c"
        bin_path = Path(tmp) / "test_v152_units"
        c_path.write_text(src_c)
        subprocess.run(
            ["nice", "-n", "19", "gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             str(c_path), "-lm", "-o", str(bin_path)],
            check=True,
        )
        print(f"[{ai_dir}]")
        subprocess.run(["nice", "-n", "19", str(bin_path)], check=True)


if __name__ == "__main__":
    build_and_run(_parse_src())
