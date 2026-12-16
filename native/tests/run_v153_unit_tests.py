#!/usr/bin/env python3
"""Standalone C unit tests for Candidate v153 crate/crouch/confinement fixes.

Directly extracts and compiles (with -Wall -Wextra -Werror) the exact C
functions from src/AI/{jkBot.c, jkBotNavigation.inc, jkBotNavigate.inc}:
  1. Bot_AddFixtureNodes: rejects fixture tops with <0.220 JKU overhead
     clearance (e.g. 0.200 JKU crate4_6 under 0.60u bunker ceiling) while
     retaining >=0.220 JKU standable crates (0.353u crate4_5, 0.400u crate4_3).
  2. Bot_CeilingHeightAt / Bot_LowCeilingAt: slim body-sphere upward probe
     triggers dry-land DUCK at 0.200 JKU and 0.210 JKU sloped soffits while
     never crouching in normal >=0.220 JKU rooms.
  3. Bot_OnStaticFixture / Bot_GroundCorridor / Bot_UnplannedCliffOrWaterDropEx:
     permits safe 0-HP <=0.55 JKU dry fixture step-offs (0.400 JKU crate drop)
     while still blocking >0.55 JKU drops, traps, and unplanned water.
  4. Bot_Confinement / Bot_GuardGround: sets nav.crouchEscapeUntil on <0.26 JKU
     confinement, routes fixture step-offs with BOT_ROUTE_DROP + dropEscapeNode
     so Bot_Navigate preserves BOT_ROUTE_DROP, and holds DUCK cleanly.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True


def extract_fn(text: str, sig_prefix: str) -> str:
    pos = 0
    while True:
        idx = text.find(sig_prefix, pos)
        assert idx >= 0, f"Could not find definition of {sig_prefix!r}"
        semi = text.find(";", idx)
        brace = text.find("{", idx)
        if brace >= 0 and (semi < 0 or brace < semi):
            break
        pos = idx + len(sig_prefix)
    depth = 0
    for i in range(brace, len(text)):
        ch = text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[idx : i + 1]
    raise AssertionError(f"Unclosed brace for {sig_prefix!r}")


def build_and_run(src_dir: Path):
    ai = src_dir / "src/AI"
    core_txt = (ai / "jkBot.c").read_text()
    nav_txt = (ai / "jkBotNavigation.inc").read_text()
    navigate_txt = (ai / "jkBotNavigate.inc").read_text()

    # Source-level structural invariants:
    # - Bot_Navigate preserves dropEscapeNode as BOT_ROUTE_DROP
    # - Bot_GuardGround holds DUCK for both Bot_LowCeilingAt and nav.crouchEscapeUntil
    assert "nav.dropEscapeUntil>bot.now && nav.dropEscapeNode==nodeIndex+1" in navigate_txt, (
        "Bot_Navigate must preserve BOT_ROUTE_DROP for confinement dropEscapeNode"
    )
    assert "mode=BOT_ROUTE_DROP;" in navigate_txt
    assert "(Bot_LowCeilingAt(self,self->position,self->sector) || nav.crouchEscapeUntil>bot.now)" in navigate_txt, (
        "Bot_GuardGround must hold DUCK for both Bot_LowCeilingAt and nav.crouchEscapeUntil"
    )

    extracted = "\n\n".join([
        extract_fn(core_txt, "static int Bot_StaticFixture("),
        extract_fn(core_txt, "static flex_t Bot_CeilingHeightAt("),
        extract_fn(core_txt, "static int Bot_LowCeilingAt("),
        extract_fn(core_txt, "static int Bot_IntentionalWaterLeg("),
        extract_fn(core_txt, "static int Bot_OnStaticFixture("),
        extract_fn(core_txt, "static int Bot_UnplannedCliffOrWaterDropEx("),
        extract_fn(core_txt, "static int Bot_GroundCorridor("),
        extract_fn(nav_txt, "static void Bot_AddFixtureNodes("),
        extract_fn(core_txt, "static void Bot_Confinement("),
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
typedef struct { int numVertices; rdVector3 *aVertices; } rdMesh;
typedef struct { uint32_t numMeshes; rdMesh *aMeshes; } rdGeo;
typedef struct { uint32_t numGeos; rdGeo *aGeos; } rdModel3;
typedef struct { int flags; uint32_t id; } SithSector;
typedef struct { int flags; SithSector *pSector; } SithSurface;
typedef struct { rdVector3 vel; flex_t surfDrag; int flags; } SithPhysicsParams;
typedef struct { int flags; flex_t health, maxThrust, extraSpeed; } SithActorParams;
typedef struct { rdVector3 pos; } SithPathFrame;
typedef struct { int loadedFrames, flags; SithPathFrame *aFrames; } SithTrackParams;
typedef struct { int flags; } SithItemParams;
typedef struct { rdModel3 *model3; } SithRenderData;
typedef struct SithThing {
    int type, flags, moveType, attach_flags, collide;
    uint32_t guid, signature;
    flex_t moveSize, collideSize;
    rdVector3 position;
    rdMatrix34 orient;
    SithSector *sector;
    struct SithThing *attachedThing;
    SithPhysicsParams physicsParams;
    SithActorParams actorParams;
    SithTrackParams trackParams;
    SithItemParams itemParams;
    SithRenderData renderData;
} SithThing;

typedef struct {
    int type;
    flex_t distance;
    SithThing *pThingCollided;
    SithSurface *surface;
    rdVector3 hitNorm;
} SithCollision;

typedef struct { int to; flex_t cost; uint16_t drop, c3Doors; } BotEdge;
typedef struct { rdVector3 pos; SithSector *sector; int item, nEdges; flex_t avoidUntil; BotEdge edges[16]; } BotNode;
typedef struct { int thing, node[2]; flex_t top, bottom, minX, maxX, minY, maxY; } BotLift;
typedef struct { int from, to, dive; } BotRunJump;
typedef struct { SithThing *aThings; int numThings; } SithWorld;

enum {
    BOT_ROUTE_WALK=0, BOT_ROUTE_DROP=1, BOT_ROUTE_JUMP=2, BOT_ROUTE_SWIM=3,
    BOT_ROUTE_LIFT=4, BOT_ROUTE_FORCEJUMP=5, BOT_ROUTE_WATER_ENTRY=6,
    BOT_ROUTE_WATER_EXIT=7, BOT_ROUTE_RUNJUMP=8, BOT_ROUTE_GATE=9
};
enum { BOT_DIVE_NONE=0, BOT_DIVE_AIR=1 };
enum { SITH_THING_FREE=0, SITH_THING_COG=1, SITH_THING_ACTOR=2, SITH_THING_ITEM=5, SITH_THING_PLAYER=10 };
enum { SITH_TF_DISABLED=0x1, SITH_TF_DESTROYED=0x2, SITH_TF_DEAD=0x4, SITH_TF_STANDABLE=0x8, SITH_TF_INVULN=0x10 };
enum { SITH_MT_NONE=0, SITH_MT_PHYSICS=1, SITH_MT_PATH=2 };
enum { SITH_COLLIDE_NONE=0, SITH_COLLIDE_SPHERE=1, SITH_COLLIDE_FACE=3 };
enum { SITH_ATTACH_SURFACE=1, SITH_ATTACH_THINGFACE=4 };
enum { SITH_SECTOR_UNDERWATER=2, SITH_SECTOR_USETHRUST=0x400, SITH_SECTOR_NOGRAVITY=0x800, SITH_SECTOR_FALLDEATH=0x1000 };
enum { SITH_PF_CROUCHING=0x20000, SITH_PF_ONWATERSURFACE=0x100000 };
enum { SITHCOLLISION_WORLD=1, SITHCOLLISION_THING=2 };
enum { RAYCAST_200=0x200, RAYCAST_2000=0x2000 };
enum { SITHBIN_F_JUMP=21 };
enum {
    INPUT_FUNC_FORWARD=0, INPUT_FUNC_SLIDE=1, INPUT_FUNC_FAST=2,
    INPUT_FUNC_JUMP=3, INPUT_FUNC_DUCK=4, INPUT_FUNC_MAX=8
};

#define BOT_FOOT_HEIGHT 0.120f
#define BOT_STEP_UP 0.22f
#define BOT_MAX_DROP 1.45f
#define BOT_NODES 64
#define BOT_CONFINE_SAMPLES 8
#define BOT_STRAFE_GAIN 0.70f
#define BT(x) (bt_##x)
static flex_t bt_CONFINE_SECONDS = 4.0f;
static flex_t bt_CONFINE_RADIUS = 0.35f;
static flex_t bt_TABU_SECONDS = 12.0f;

static SithThing *sithPlayer_g_pLocalPlayerThing = NULL;
static SithWorld g_world;
static SithThing g_things[16];
static SithSector g_sec28 = {0, 28};
static SithSector g_secWet = {SITH_SECTOR_UNDERWATER, 52};

static struct {
    char name[32];
    SithWorld *world;
    int followingRoute, routeMode, routePos, routeCount, route[32], nNodes;
    int goal, armItem, armNode, armDirect, forceBin;
    uint32_t armGuid, armSignature;
    flex_t now, nextPlan, nextRecovery, stuckAt, routeStallTime, forceUntil;
    flex_t axes[INPUT_FUNC_MAX];
    unsigned char keys[INPUT_FUNC_MAX];
    BotNode nodes[BOT_NODES];
    BotNode armContact;
    struct {
        rdVector3 at[BOT_CONFINE_SAMPLES];
        int count, next, strikes, holding;
        flex_t nextSample, lastStrike, holdReset;
    } confine;
    struct { int confined, edgeBrakes; } tele;
} bot;

static struct {
    int seekingSurface, crossingEntry, runPhase, runActive, runCount;
    int forceJumpPending, diveEscape, liftCount, shelfLift, liftTrack, waterExitTo;
    int liftForNode[BOT_NODES], dropEscapeNode;
    flex_t waterExitUntil, jumpUntil, crouchEscapeUntil, dropEscapeUntil;
    flex_t shelfBackUntil, dismountUntil, waitUntil;
    BotRunJump runEdges[8];
    BotLift lifts[4];
} nav;

static int botGroundFailDrop = 0;
static int botGroundWantDuck = 0;

/* Controllable mock world geometry */
static flex_t g_ceilZ = 30.0f;
static flex_t g_crateTopZ = 27.100f;
static flex_t g_floorZ = 26.700f;
static flex_t g_crateMaxX = 0.20f;
static int g_floorIsWater = 0;
static int g_floorIsTrap = 0;
static int g_dropArcOk = 1;
static int g_clearAll = 1;
static int g_standingFixIdx = -1;
static flex_t g_standingZ = 27.220f;

static SithCollision g_colStack[4];
static int g_colTop = 0;

static flex_t Bot_Min(flex_t a, flex_t b) { return a < b ? a : b; }
static flex_t Bot_Max(flex_t a, flex_t b) { return a > b ? a : b; }
static rdVector3 Bot_Sub(rdVector3 a, rdVector3 b) { return (rdVector3){a.x-b.x, a.y-b.y, a.z-b.z}; }
static rdVector3 Bot_Mix(rdVector3 a, rdVector3 b, flex_t t) {
    return (rdVector3){a.x+(b.x-a.x)*t, a.y+(b.y-a.y)*t, a.z+(b.z-a.z)*t};
}
static flex_t Bot_Horizontal(rdVector3 v) { return sqrtf(v.x*v.x + v.y*v.y); }
static flex_t Bot_Distance(rdVector3 a, rdVector3 b) {
    rdVector3 d = Bot_Sub(a, b);
    return sqrtf(d.x*d.x + d.y*d.y + d.z*d.z);
}
static int Bot_HoldingPosition(SithThing *self) { (void)self; return 0; }
static void Bot_Avoid(int node, flex_t until) {
    if (node >= 0 && node < bot.nNodes && bot.nodes[node].avoidUntil < until)
        bot.nodes[node].avoidUntil = until;
}
static int Bot_ThingCount(void) { return bot.world ? bot.world->numThings : 0; }
static int Bot_SectorSafe(const SithSector *s) { return s != NULL; }
static SithSector *Bot_SectorAt(const rdVector3 *p, SithSector *hint) {
    (void)p; return hint ? hint : &g_sec28;
}
static SithThing *Bot_NavThing(int idx) {
    return (idx >= 0 && idx < Bot_ThingCount()) ? &bot.world->aThings[idx] : NULL;
}
static int Bot_AddNode(rdVector3 p, SithSector *sec, int item, flex_t depth) {
    (void)depth;
    if (bot.nNodes >= BOT_NODES) return -1;
    int idx = bot.nNodes++;
    memset(&bot.nodes[idx], 0, sizeof(bot.nodes[idx]));
    bot.nodes[idx].pos = p;
    bot.nodes[idx].sector = sec;
    bot.nodes[idx].item = item;
    return idx;
}
static int Bot_StandingFloor(rdVector3 probe, SithSector *sec, flex_t depth,
                             rdVector3 *standing, SithSector **outSec, int a, int *fixIdx, int b) {
    (void)depth; (void)a; (void)b;
    if (standing) *standing = (rdVector3){probe.x, probe.y, g_standingZ};
    if (outSec) *outSec = sec;
    if (fixIdx) *fixIdx = g_standingFixIdx;
    return g_standingFixIdx >= 0;
}
static int Bot_Floor(rdVector3 p, SithSector *hint, flex_t depth, rdVector3 *flr, SithSector **outSec) {
    flex_t z = (p.x <= g_crateMaxX) ? (g_crateTopZ + BOT_FOOT_HEIGHT) : (g_floorZ + BOT_FOOT_HEIGHT);
    flex_t drop = p.z - z;
    if (drop < -0.05f || drop > depth) return 0;
    if (flr) *flr = (rdVector3){p.x, p.y, z};
    if (outSec) *outSec = (p.x > g_crateMaxX && g_floorIsWater) ? &g_secWet : hint;
    return 1;
}
static int Bot_SectorLethalTrap(SithThing *self, rdVector3 flr, SithSector *sec) {
    (void)self; (void)sec;
    return g_floorIsTrap && flr.x > g_crateMaxX;
}
static int Bot_DropIsLethal(rdVector3 p, SithSector *sec) {
    (void)sec;
    return (p.x > g_crateMaxX) && ((g_crateTopZ - g_floorZ) > 2.50f);
}
static int Bot_Clear(SithThing *self, SithSector *sec, rdVector3 a, rdVector3 b, flex_t r, int stat) {
    (void)self; (void)sec; (void)a; (void)b; (void)r; (void)stat;
    return g_clearAll;
}
static void sithCollision_SearchForCollisions(SithSector *sec, SithThing *ign, rdVector3 *start,
                                              rdVector3 *dir, flex_t range, flex_t radius, int flags) {
    (void)sec; (void)ign; (void)flags;
    g_colTop = 0;
    if (dir && dir->z > 0.5f) {
        flex_t dist = (g_ceilZ - radius) - start->z;
        if (dist < 0.0f) dist = 0.0f;
        if (dist <= range) {
            g_colStack[g_colTop++] = (SithCollision){
                .type = SITHCOLLISION_WORLD, .distance = dist, .pThingCollided = NULL,
                .surface = NULL, .hitNorm = {0, 0, -1}
            };
        }
    }
}
static SithCollision *sithCollision_PopStack(void) {
    return g_colTop > 0 ? &g_colStack[--g_colTop] : NULL;
}
static void sithCollision_DecreaseStackLevel(void) { g_colTop = 0; }

/* Confinement stubs */
static int Bot_Nearest(SithThing *self) __attribute__((unused));
static int Bot_Nearest(SithThing *self) { (void)self; return 0; }
static void Bot_ClearEquipment(const char *reason) { (void)reason; }
static int Bot_WetSupply(SithThing *self, SithThing *item) { (void)self; (void)item; return 0; }
static void Bot_RememberFailedApproach(void) {}
static void Bot_RememberFailedDive(void) {}
static int Bot_RecoveryForceJump(SithThing *self, int a, int b) { (void)self; (void)a; (void)b; return 0; }
static int Bot_DropArcClear(BotNode *a, BotNode *b, flex_t *dur) {
    (void)a; (void)b;
    if (dur) *dur = 0.3f;
    return g_dropArcOk;
}

''' + extracted + r'''

static void ResetAll(SithThing *self, SithThing *crate) {
    memset(&bot, 0, sizeof(bot));
    memset(&nav, 0, sizeof(nav));
    memset(&g_world, 0, sizeof(g_world));
    memset(g_things, 0, sizeof(g_things));
    strcpy(bot.name, "Bot_Lilitari");
    bot.world = &g_world;
    g_world.aThings = g_things;
    g_world.numThings = 2;
    bot.now = 50.0f;

    memset(self, 0, sizeof(*self));
    self->type = SITH_THING_PLAYER;
    self->moveSize = 0.065f;
    self->collideSize = 0.065f;
    self->sector = &g_sec28;
    self->position = (rdVector3){0.0f, 0.0f, 27.100f + BOT_FOOT_HEIGHT};
    self->attach_flags = SITH_ATTACH_THINGFACE;
    self->actorParams.health = 100.0f;
    sithPlayer_g_pLocalPlayerThing = self;

    if (crate) {
        memset(crate, 0, sizeof(*crate));
        crate->type = SITH_THING_COG;
        crate->flags = SITH_TF_STANDABLE;
        crate->moveType = SITH_MT_NONE;
        crate->collide = SITH_COLLIDE_FACE;
        crate->sector = &g_sec28;
        self->attachedThing = crate;
    }

    g_ceilZ = 27.300f;
    g_crateTopZ = 27.100f;
    g_floorZ = 26.700f;
    g_crateMaxX = 0.20f;
    g_floorIsWater = 0;
    g_floorIsTrap = 0;
    g_dropArcOk = 1;
    g_clearAll = 1;
    g_standingFixIdx = -1;
}

static void test_fixture_nodes_headroom_filter(void) {
    SithThing self, crate;
    ResetAll(&self, &crate);

    /* Static 0.40x0.40x0.40 crate4_6 at z=26.900 -> maxZ=27.100 */
    static rdVector3 verts[4] = {
        {-0.20f, -0.20f, 0.20f}, {0.20f, -0.20f, 0.20f},
        {0.20f, 0.20f, 0.20f}, {-0.20f, 0.20f, 0.20f}
    };
    static rdMesh mesh = { .numVertices = 4, .aVertices = verts };
    static rdGeo geo = { .numMeshes = 1, .aMeshes = &mesh };
    static rdModel3 model = { .numGeos = 1, .aGeos = &geo };

    g_things[0] = crate;
    g_things[0].position = (rdVector3){0.0f, 0.0f, 26.900f};
    g_things[0].orient.rvec = (rdVector3){1, 0, 0};
    g_things[0].orient.lvec = (rdVector3){0, 1, 0};
    g_things[0].orient.uvec = (rdVector3){0, 0, 1};
    g_things[0].renderData.model3 = &model;
    g_world.numThings = 1;
    g_standingFixIdx = 0;
    g_standingZ = 27.100f + BOT_FOOT_HEIGHT;

    /* 1a. Exact Room 1245 BGJ Sec 28 crate4_6: top=27.100, ceil=27.300 (0.200 JKU) -> REJECTED! */
    g_ceilZ = 27.300f;
    bot.nNodes = 0;
    Bot_AddFixtureNodes();
    assert(bot.nNodes == 0);

    /* 1b. Bespin Sec 125 crate4_5: top=2.053, ceil=2.406 (0.353 JKU >= 0.220) -> ALLOWED! */
    g_things[0].position = (rdVector3){0.0f, 0.0f, 1.853f};
    g_standingZ = 2.053f + BOT_FOOT_HEIGHT;
    g_ceilZ = 2.406f;
    bot.nNodes = 0;
    Bot_AddFixtureNodes();
    assert(bot.nNodes == 1);

    /* 1c. BGJ Sec 28 crate4_3: top=26.900, ceil=27.300 (0.400 JKU >= 0.220) -> ALLOWED! */
    g_things[0].position = (rdVector3){0.0f, 0.0f, 26.700f};
    g_standingZ = 26.900f + BOT_FOOT_HEIGHT;
    g_ceilZ = 27.300f;
    bot.nNodes = 0;
    Bot_AddFixtureNodes();
    assert(bot.nNodes == 1);

    printf("[PASS] v153 Test 1: Bot_AddFixtureNodes rejects 0.200u crate pinch, keeps 0.353u/0.400u crates\n");
}

static void test_low_ceiling_threshold_and_crouch_escape(void) {
    SithThing self, crate;
    ResetAll(&self, &crate);

    /* Exact 0.200 JKU headroom (27.100 -> 27.300) MUST trigger LowCeilingAt! */
    g_ceilZ = 27.300f;
    assert(Bot_CeilingHeightAt(&self, self.position, self.sector, 0.20f) < 0.201f);
    assert(Bot_LowCeilingAt(&self, self.position, self.sector) == 1);

    /* 0.210 JKU tight soffit -> still triggers LowCeilingAt! */
    g_ceilZ = 27.310f;
    assert(Bot_LowCeilingAt(&self, self.position, self.sector) == 1);

    /* Normal standing clearance >= 0.220 JKU (0.225 JKU and 0.400 JKU) -> MUST NOT crouch! */
    g_ceilZ = 27.325f;
    assert(Bot_LowCeilingAt(&self, self.position, self.sector) == 0);
    g_ceilZ = 27.500f;
    assert(Bot_LowCeilingAt(&self, self.position, self.sector) == 0);

    printf("[PASS] v153 Test 2: Bot_LowCeilingAt triggers at 0.200u/0.210u, stays 0 in >=0.220u rooms\n");
}

static void test_fixture_stepoff_corridor_and_cliff_guard(void) {
    SithThing self, crate;
    ResetAll(&self, &crate);
    rdVector3 east = {1.0f, 0.0f, 0.0f}, blocked = {0, 0, 0};

    /* 3a. Exact 0.400 JKU crate step-off (27.100 -> 26.700) on static fixture:
           MUST pass BOTH Bot_GroundCorridor AND Bot_UnplannedCliffOrWaterDropEx! */
    assert(Bot_OnStaticFixture(&self) == 1);
    assert(Bot_UnplannedCliffOrWaterDropEx(&self, self.position, self.sector, east, 0.38f, 0, 0.38f) == 0);
    assert(Bot_GroundCorridor(&self, east, 0, 0.30f, 0, &blocked) == 1);

    /* 3b. Unsafe >0.55 JKU drop (e.g. 0.80u cliff or 8.8u bridge over void) on a static fixture:
           MUST STILL BE REJECTED by both guards! */
    g_floorZ = 26.300f; /* 0.800u drop > 0.55u */
    assert(Bot_UnplannedCliffOrWaterDropEx(&self, self.position, self.sector, east, 0.38f, 0, 0.38f) == 1);
    assert(Bot_GroundCorridor(&self, east, 0, 0.30f, 0, &blocked) == 0);

    /* 3c. 0.400u step-off into unplanned water or lethal trap -> STILL REJECTED! */
    g_floorZ = 26.700f;
    g_floorIsWater = 1;
    assert(Bot_UnplannedCliffOrWaterDropEx(&self, self.position, self.sector, east, 0.38f, 0, 0.38f) == 1);
    assert(Bot_GroundCorridor(&self, east, 0, 0.30f, 0, &blocked) == 0);
    g_floorIsWater = 0;
    g_floorIsTrap = 1;
    assert(Bot_UnplannedCliffOrWaterDropEx(&self, self.position, self.sector, east, 0.38f, 0, 0.38f) == 1);
    assert(Bot_GroundCorridor(&self, east, 0, 0.30f, 0, &blocked) == 0);
    g_floorIsTrap = 0;

    /* 3d. Ordinary dry world surface (NOT static fixture, NOT crouchEscape) keeps strict 0.28u / 0.38u guards! */
    self.attach_flags = SITH_ATTACH_SURFACE;
    self.attachedThing = NULL;
    assert(Bot_OnStaticFixture(&self) == 0);
    assert(Bot_GroundCorridor(&self, east, 0, 0.30f, 0, &blocked) == 0);
    assert(Bot_UnplannedCliffOrWaterDropEx(&self, self.position, self.sector, east, 0.38f, 0, 0.38f) == 1);

    printf("[PASS] v153 Test 3: Safe 0.400u fixture step-off allowed; >0.55u/water/trap/normal-cliff blocked\n");
}

static void test_confinement_crouch_and_drop_route_escape(void) {
    SithThing self, crate;
    ResetAll(&self, &crate);

    /* Node 0: crate top; Node 1: nearby dry floor 0.400u below */
    bot.nNodes = 2;
    bot.nodes[0] = (BotNode){ .pos = {0.0f, 0.0f, 27.100f + BOT_FOOT_HEIGHT}, .sector = &g_sec28, .item = -1 };
    bot.nodes[1] = (BotNode){ .pos = {0.42f, 0.0f, 26.700f + BOT_FOOT_HEIGHT}, .sector = &g_sec28, .item = -1 };
    g_ceilZ = 27.300f; /* 0.200u < 0.26u */
    g_dropArcOk = 1;
    /* Feed BOT_CONFINE_SAMPLES stationary ticks on crate top to trigger confinement strike #1 */
    for (int s = 0; s < BOT_CONFINE_SAMPLES; s++) {
        bot.now = 50.0f + s * 0.55f;
        Bot_Confinement(&self);
    }
    assert(nav.crouchEscapeUntil > bot.now + 1.5f);
    assert(bot.goal == 1);
    assert(bot.routeCount == 1 && bot.route[0] == 1);
    assert(bot.followingRoute == 1);
    assert(bot.routeMode == BOT_ROUTE_DROP);
    assert(nav.dropEscapeNode == 2); /* dropNode + 1 */
    assert(nav.dropEscapeUntil > bot.now + 1.5f);

    printf("[PASS] v153 Test 4: Bot_Confinement sets crouchEscapeUntil + BOT_ROUTE_DROP + dropEscapeNode\n");
}

int main(void) {
    test_fixture_nodes_headroom_filter();
    test_low_ceiling_threshold_and_crouch_escape();
    test_fixture_stepoff_corridor_and_cliff_guard();
    test_confinement_crouch_and_drop_route_escape();
    printf("ALL v153 UNIT TESTS PASSED!\n");
    return 0;
}
'''
    with tempfile.TemporaryDirectory(prefix="v153-unit-") as td:
        c_path = Path(td) / "test_v153_units.c"
        bin_path = Path(td) / "test_v153_units"
        c_path.write_text(harness)
        subprocess.run(
            ["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             str(c_path), "-lm", "-o", str(bin_path)],
            check=True,
        )
        subprocess.run([str(bin_path)], check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=Path("/root/adjoin-mega-runs/v153-src"))
    args = p.parse_args()
    build_and_run(args.source)


if __name__ == "__main__":
    main()
