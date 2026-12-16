#!/usr/bin/env python3
"""Unit tests for Candidate v154:
  1. JKWeb joiner rdroid_frameTrue advance inside webBotNoRender fast path
  2. Bot_LiftPress shaft-footprint filter, shaft-corner skirting, inboard rider
     button preference, 2.2s liftCallUntil guard, and 3-edge lift cost (+0.15/+1.35/+0.15)
  3. Bot_BridgeRailClear / Bot_BridgeRunAligned / Bot_RunSafeDrop narrow catwalk
     forward run (0.30u) and medium-bridge aligned strafe-run (>=0.36u)
  4. Bot_PlanGunShot grazing-rim anti-saber aim (b=0.78*R, shin/flank fallback),
     tightened tolerance, and Repeater triangle alt-fire (0.65..1.20u)
  5. Bot_SaberAimPoint head-on (coneDot=1.00) flank-wrap + saberSwingDir tiebreak
"""
import argparse
import pathlib
import subprocess
import sys
import tempfile


def extract_fn(text: str, signature: str) -> str:
    idx = 0
    while True:
        start = text.find(signature, idx)
        if start < 0:
            raise RuntimeError(f"Could not find {signature!r}")
        brace = text.find("{", start)
        semi = text.find(";", start)
        if brace < 0:
            raise RuntimeError(f"No body for {signature!r}")
        if semi >= 0 and semi < brace:
            idx = semi + 1
            continue
        break
    depth = 0
    for i in range(brace, len(text)):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise RuntimeError(f"Unclosed brace for {signature!r}")


def build_and_run(source_root: pathlib.Path) -> None:
    ai_dir = source_root / "src/AI"
    core_txt = (ai_dir / "jkBot.c").read_text()
    nav_txt = (ai_dir / "jkBotNavigate.inc").read_text()
    navg_txt = (ai_dir / "jkBotNavigation.inc").read_text()
    cbt_txt = (ai_dir / "jkBotCombat.inc").read_text()

    # Test 1: Structural checks for Fix 1 (JKWeb jkGUIMultiplayer.c) & Fix 2 (Bot_LiftMove call cooldown)
    gui_mp = source_root / "src/Gui/jkGUIMultiplayer.c"
    if gui_mp.exists():
        gui_txt = gui_mp.read_text()
        if "webBotWorldRenderFrames>=2" in gui_txt:
            assert "++rdroid_frameTrue;" in gui_txt, "JKWeb webBotNoRender must increment ++rdroid_frameTrue!"
    assert "stuck && bot.now>=nav.liftCallUntil && (buttonOnly || rideWait>=1.15f)" in nav_txt, \
        "Bot_LiftMove riding=1 must gate Bot_LiftPress on bot.now>=nav.liftCallUntil"
    assert "if (stuck && bot.now>=nav.liftCallUntil)" in nav_txt, \
        "Bot_LiftMove riding=0 must gate Bot_LiftPress on bot.now>=nav.liftCallUntil"
    assert "bridgeRunOk=Bot_BridgeRunAligned(" in nav_txt, \
        "Bot_GuardGround must compute bridgeRunOk via Bot_BridgeRunAligned"
    assert "if (!bridgeRunOk) bot.keys[INPUT_FUNC_FAST]=0;" in nav_txt, \
        "Bot_GuardGround must preserve FAST=1 when bridgeRunOk on Force Speed"

    extracted = "\n\n".join([
        extract_fn(core_txt, "static int Bot_BridgeRailClear("),
        extract_fn(core_txt, "static int Bot_BridgeRunAligned("),
        extract_fn(core_txt, "static int Bot_RunSafeDrop("),
        extract_fn(nav_txt, "static int Bot_LiftPress("),
        extract_fn(navg_txt, "static void Bot_AddEdge("),
        extract_fn(cbt_txt, "static flex_t Bot_SaberBlockConeDot("),
        extract_fn(cbt_txt, "static int Bot_EnemySaberGuarding("),
        extract_fn(cbt_txt, "static rdVector3 Bot_SaberAimPoint("),
        extract_fn(cbt_txt, "static BotGunShot Bot_PlanGunShot("),
        extract_fn(cbt_txt, "static void Bot_FireGunShot("),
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
typedef struct { rdVector3 normal; int wallCel; } RdFace;
typedef struct { RdFace face; } SithSurfaceInfo;
typedef struct SithSurface {
    int flags;
    SithSector *pSector;
    SithSurfaceInfo surfaceInfo;
    rdVector3 center;
} SithSurface;
typedef struct { rdVector3 pos; } SithTrackFrame;
typedef struct { SithTrackFrame *aFrames; int loadedFrames; } SithTrackParams;
typedef struct { rdVector3 vel; flex_t surfDrag; int flags; } SithPhysicsParams;
typedef struct {
    int flags;
    flex_t health, maxThrust, extraSpeed, fov;
    rdVector3 eyeOffset, headPYR;
} SithActorParams;
typedef struct { int dummy; } RdModel3;
typedef struct { RdModel3 *model3; } SithRenderData;
typedef struct { int majorMode; } SithPuppet;
typedef struct { int flags; flex_t range, damage; struct SithThing *pExplosionTemplate, *fleshHitTemplate; } SithWeaponParams;
typedef struct { flex_t range, damage; } SithExplosionParams;
typedef struct SithThing {
    int type, flags, moveType, attach_flags, collide;
    uint32_t signature;
    flex_t moveSize, collideSize, treeSize;
    rdVector3 position;
    rdMatrix34 orient;
    SithSector *sector;
    SithSurface *attachedSurface;
    struct SithThing *attachedThing;
    SithTrackParams trackParams;
    SithPhysicsParams physicsParams;
    SithActorParams actorParams;
    SithRenderData renderData;
    SithPuppet *puppet;
    SithWeaponParams weaponParams;
    SithExplosionParams explosionParams;
} SithThing;
typedef struct {
    SithSurface surfaces[8];
    SithThing aThings[8];
    flex_t gravity;
} SithWorld;

#define BOT_AF_SABER_AUTOBLOCK 0x2000u
#define SITH_AF_INVISIBLE 0x100u
#define SITH_AF_IMMOBILE 0x400u
#define SITH_SECTOR_UNDERWATER 0x2
#define SITH_SECTOR_USETHRUST 0x40
#define SITH_SECTOR_NOGRAVITY 0x20
#define SITH_SURFACE_WATER 0x200
#define SITH_ATTACH_SURFACE 1
#define SITH_ATTACH_THINGFACE 2
#define SITH_THING_PLAYER 10
#define SITH_THING_ACTOR 2
#define SITH_THING_EXPLOSION 4
#define SITH_COLLIDE_FACE 3
#define SITH_COLLIDE_SPHERE_TREE 4
#define SITH_WF_IMPACTSOUND 0x2000
#define BOT_FOOT_HEIGHT 0.12f
#define BOT_STEP_UP 0.055f
#define BOT_MAX_DROP 1.25f
#define BOT_DEG 57.2957795f
#define BOT_NODES 16
#define BOT_PLAIN_EDGES 8
#define BOT_EDGES 10

enum {
    INPUT_FUNC_FORWARD = 0, INPUT_FUNC_SLIDE = 1, INPUT_FUNC_FAST = 2,
    INPUT_FUNC_JUMP = 3, INPUT_FUNC_ACTIVATE = 4, INPUT_FUNC_FIRE1 = 5,
    INPUT_FUNC_FIRE2 = 6, INPUT_FUNC_MAX = 16
};
enum {
    SITHBIN_FISTS = 1, SITHBIN_BRYARPISTOL = 2, SITHBIN_STORMTROOPER_RIFLE = 3,
    SITHBIN_THERMAL_DETONATOR = 4, SITHBIN_TUSKEN_PROD = 5, SITHBIN_REPEATER = 6,
    SITHBIN_RAIL_DETONATOR = 7, SITHBIN_SEQUENCER_CHARGE = 8,
    SITHBIN_CONCUSSION_RIFLE = 9, SITHBIN_LIGHTSABER = 10, SITHBIN_POWER = 12
};
enum {
    BOT_ROUTE_WALK = 0, BOT_ROUTE_DROP = 1, BOT_ROUTE_JUMP = 2, BOT_ROUTE_SWIM = 3,
    BOT_ROUTE_LIFT = 4, BOT_ROUTE_FORCEJUMP = 5, BOT_ROUTE_WATER_ENTRY = 6,
    BOT_ROUTE_WATER_EXIT = 7, BOT_ROUTE_RUNJUMP = 8, BOT_ROUTE_GATE = 9
};
enum { SABER_HEAVY = 1 };

typedef struct { int to, drop; uint32_t c3Doors; flex_t cost; } BotEdge;
typedef struct { rdVector3 pos; SithSector *sector; int nEdges; BotEdge edges[BOT_EDGES]; } BotNode;
typedef struct {
    int thing, buttons, button[8];
    flex_t minX, maxX, minY, maxY;
} BotLift;
typedef struct BotGunShot {
    rdVector3 aim;
    flex_t blast, radius, flight, muzzleRight;
    SithThing *beam;
    int floorAim, surfaceSplash, antiSaberRim;
} BotGunShot;
typedef struct { flex_t saberGuardDropAt; } BotPeer;

static struct {
    SithWorld *world;
    const char *name;
    flex_t now, frameDt, nextUse, reactionUntil, saberGuardUntil, saberReleaseUntil, saberGuardWaitSince, saberSnapNext;
    flex_t muzzleBlockSince, muzzleBlockAt, saberSwingAt, kiteAirUntil;
    int muzzleBlockWeapon, elite, sabersOnly, routeAim, followingRoute, routePos, routeCount, route[8];
    int nNodes, graphEdges, strafeSide, saberSwingDir, saberSwingHeavy, saberSwingSnapped, saberWantThrust, saberTapTicks;
    BotNode nodes[BOT_NODES];
    int keys[INPUT_FUNC_MAX], previous[INPUT_FUNC_MAX];
    flex_t axes[INPUT_FUNC_MAX];
    struct {
        int runWhy, uses, liftCalls, saberHeavy, saberLight, saberGuardWaits, saberGuardBaits, saberSnapReach, saberQuickCombo;
        int saberYawSweeps, saberFlankSwings, railFloorSplash, surfaceSplash, kiteShots;
        flex_t heavy, heavyUnsafe;
    } tele;
} bot;

static struct {
    int liftForNode[BOT_NODES];
    int liftBoardedId;
    flex_t liftBoardedAt, liftCallUntil;
} nav;

static SithSurface *botUseSurface = NULL;
static const char *bot_unsafeWhy = "";
static int mockPower = 50;
static int mockBlockLowRim = 0;
static int mockDirectMoveOk = 1;
static rdVector3 mockLastDirectSpot = {0,0,0};
static rdVector3 mockLastMoveDir = {0,0,0};
static int mockMoveCalled = 0;
static int mockUseHitSurfaceIdx = -1;
static flex_t mockBridgeHalfW = 0.15f;
static flex_t mockBridgeMaxX = 5.0f;
static int mockNearLethalOverride = 0;
static SithThing mockTemplates[16];

static inline flex_t Bot_Max(flex_t a, flex_t b) { return a > b ? a : b; }
static inline flex_t Bot_Min(flex_t a, flex_t b) { return a < b ? a : b; }
static inline flex_t Bot_Clamp(flex_t v, flex_t lo, flex_t hi) { return v < lo ? lo : v > hi ? hi : v; }
static inline rdVector3 Bot_Sub(rdVector3 a, rdVector3 b) { return (rdVector3){a.x-b.x,a.y-b.y,a.z-b.z}; }
static inline rdVector3 Bot_Mix(rdVector3 a, rdVector3 b, flex_t t) {
    return (rdVector3){a.x+(b.x-a.x)*t, a.y+(b.y-a.y)*t, a.z+(b.z-a.z)*t};
}
static inline flex_t Bot_Dot(rdVector3 a, rdVector3 b) { return a.x*b.x + a.y*b.y + a.z*b.z; }
static inline flex_t Bot_Horizontal(rdVector3 v) { return sqrtf(v.x*v.x + v.y*v.y); }
static inline flex_t Bot_Len(rdVector3 v) { return sqrtf(v.x*v.x + v.y*v.y + v.z*v.z); }
static inline flex_t Bot_Distance(rdVector3 a, rdVector3 b) { return Bot_Len(Bot_Sub(a, b)); }
static inline int BT_ON(int f) { (void)f; return 0; }
static inline flex_t BT(int f) { (void)f; return 0.0f; }
enum { CONC_ALT_RANGE = 1 };

static void rdMatrix_PreRotate34(rdMatrix34 *m, const rdVector3 *pyr)
{
    if (!pyr || (fabsf(pyr->x) < 1e-5f && fabsf(pyr->y) < 1e-5f)) return;
    flex_t p = pyr->x / BOT_DEG, c = cosf(p), s = sinf(p);
    rdVector3 l = m->lvec, u = m->uvec;
    m->lvec = (rdVector3){l.x*c + u.x*s, l.y*c + u.y*s, l.z*c + u.z*s};
    m->uvec = (rdVector3){u.x*c - l.x*s, u.y*c - l.y*s, u.z*c - l.z*s};
}

static int Bot_IntentionalWaterLeg(const SithThing *self) { (void)self; return 0; }
static int Bot_SectorLethalTrap(SithThing *self, rdVector3 p, SithSector *s) { (void)self;(void)p;(void)s; return 0; }
static int Bot_FieldBlocks(int a, int b) { (void)a;(void)b; return 0; }
static uint32_t Bot_C3CrossingMask(rdVector3 a, rdVector3 b) { (void)a;(void)b; return 0; }
static int Bot_DropIsLethal(rdVector3 p, SithSector *hint) {
    (void)hint;
    if (p.x > mockBridgeMaxX || fabsf(p.y) > mockBridgeHalfW) return 1;
    return 0;
}
static int Bot_NearLethalDropDir(SithThing *self, rdVector3 pos, SithSector *hint, rdVector3 dir, flex_t r) {
    (void)self;(void)pos;(void)hint;(void)dir;(void)r;
    return mockNearLethalOverride;
}
static int Bot_Floor(rdVector3 p, SithSector *hint, flex_t depth, rdVector3 *floor, SithSector **sec) {
    (void)depth;
    if (p.x > mockBridgeMaxX || fabsf(p.y) > mockBridgeHalfW) return 0;
    *floor = (rdVector3){p.x, p.y, 0.0f};
    if (sec) *sec = hint;
    return 1;
}
static int Bot_Clear(SithThing *self, SithSector *sec, rdVector3 a, rdVector3 b, flex_t r, int ignore) {
    (void)self;(void)sec;(void)a;(void)r;(void)ignore;
    if (mockBlockLowRim && b.z < -0.02f) return 0;
    return 1;
}
static flex_t Bot_Runway(SithThing *self, int run, int diag) {
    (void)self;
    return run ? (diag ? 0.65f : 0.55f) : 0.25f;
}
static SithThing *Bot_NavThing(int idx) { return (idx >= 0 && idx < 8) ? &bot.world->aThings[idx] : NULL; }
static int Bot_FaceCenter(const SithSurface *s, rdVector3 *out) { *out = s->center; return 1; }
static int Bot_LiftOnDeck(SithThing *self, const BotLift *lift, SithThing *lt, rdVector3 p) {
    (void)self;
    flex_t rx = p.x - lt->position.x, ry = p.y - lt->position.y;
    return rx >= lift->minX + 0.02f && rx <= lift->maxX - 0.02f &&
           ry >= lift->minY + 0.02f && ry <= lift->maxY - 0.02f;
}
static flex_t Bot_Aim(SithThing *self, rdVector3 at, int combat) { (void)self;(void)at;(void)combat; return 0.0f; }
static int Bot_UseTarget(SithThing *self) {
    (void)self;
    if (mockUseHitSurfaceIdx >= 0) { botUseSurface = &bot.world->surfaces[mockUseHitSurfaceIdx]; return 1; }
    botUseSurface = NULL;
    return 0;
}
static int Bot_NavDirectMove(SithThing *self, rdVector3 spot, int swim) {
    (void)self;(void)swim;
    mockLastDirectSpot = spot;
    return mockDirectMoveOk;
}
static void Bot_Move(SithThing *self, rdVector3 dir, int allowDrop) {
    (void)self;(void)allowDrop;
    mockMoveCalled = 1;
    mockLastMoveDir = dir;
}
static void Bot_ThrustAxes(SithThing *self, rdVector3 d, int diag) {
    (void)self;(void)d;(void)diag;
    bot.axes[INPUT_FUNC_FORWARD] = 1.0f;
}
static int sithInventory_GetInventory(SithThing *self, int bin) {
    (void)self;
    return bin == SITHBIN_POWER ? mockPower : 1;
}
static SithThing *sithTemplate_GetTemplate(const char *name) {
    if (!strcmp(name, "+repeaterball")) return &mockTemplates[SITHBIN_REPEATER];
    if (!strcmp(name, "+bryarbolt")) return &mockTemplates[SITHBIN_BRYARPISTOL];
    return NULL;
}
static rdVector3 Bot_PredictedPosition(const SithThing *t, flex_t fl) { (void)fl; return t->position; }
static SithSector *Bot_SectorAt(rdVector3 *p, SithSector *h) { (void)p; return h; }
static int Bot_SplashPointSafe(SithThing *s, rdVector3 p, flex_t b, flex_t r, flex_t f, flex_t m) {
    (void)s;(void)p;(void)b;(void)r;(void)f;(void)m; return 0;
}
static int Bot_FindSurfaceSplash(SithThing *s, rdVector3 l, SithSector *sec, flex_t b, flex_t r, flex_t f, flex_t m, rdVector3 *o, flex_t *d) {
    (void)s;(void)l;(void)sec;(void)b;(void)r;(void)f;(void)m;(void)o;(void)d; return 0;
}
static int Bot_SaberSeesBand(SithThing *s, SithThing *t, rdVector3 p, flex_t r) {
    (void)s;(void)t;(void)p;(void)r; return 1;
}
static int Bot_CombatJumpRecoilGun(int w) { (void)w; return 0; }
static int Bot_HasWeapon(SithThing *s, int w) { (void)s;(void)w; return 1; }
static int Bot_HeavyGrounded(SithThing *s, int w) { (void)s;(void)w; return 0; }
static int Bot_SaberAllyHazard(SithThing *s, rdVector3 *o) { (void)s;(void)o; return 0; }
static int Bot_BowSafe(SithThing *s, SithThing *t, rdVector3 a) { (void)s;(void)t;(void)a; return 1; }
static int Bot_FloorAimAligned(SithThing *s, const BotGunShot *sh) { (void)s;(void)sh; return 1; }
static int Bot_GunSafe(SithThing *s, SithThing *t, const BotGunShot *sh, flex_t sp) { (void)s;(void)t;(void)sh;(void)sp; return 1; }
static int Bot_BeamHits(SithThing *s, SithThing *t, const SithThing *b, rdVector3 d) { (void)s;(void)t;(void)b;(void)d; return 1; }
static int Bot_SafeShot(SithThing *s, SithThing *t, rdVector3 a, flex_t sp, flex_t sr) { (void)s;(void)t;(void)a;(void)sp;(void)sr; return 1; }
static int Bot_SaberHeavy(SithThing *s, SithThing *t, flex_t d) { (void)s;(void)t;(void)d; return 0; }
static int Bot_ActuallyOnWaterSurface(SithThing *s) { (void)s; return 0; }
static int Bot_CloseSaberOpportunity(SithThing *s, SithThing *t, flex_t d) { (void)s;(void)t;(void)d; return 0; }
static int Bot_ProtectedNear(SithThing *s, rdVector3 p, flex_t r) { (void)s;(void)p;(void)r; return 0; }
static int Bot_PlayerSlot(const SithThing *t) { (void)t; return 1; }
static BotPeer *Bot_Peer(int slot) { (void)slot; return NULL; }

static flex_t Bot_SaberBlockConeDot(const SithThing *target, rdVector3 hitPoint);

''' + extracted + r'''

int main(void)
{
    SithWorld world;
    memset(&world, 0, sizeof(world));
    world.gravity = 4.0f;
    SithSector drySec = {0, 1};
    bot.world = &world;
    bot.name = "v154_test";
    bot.elite = 1;
    bot.now = 10.0f;
    bot.frameDt = 0.034f;

    /* ---- Test 2: Bot_LiftPress & Bot_AddEdge lift costs ---- */
    SithTrackFrame liftFrames[2] = {
        {.pos = {39.465f, -0.299f, 28.238f}},
        {.pos = {39.465f, -0.299f, 26.663f}},
    };
    world.aThings[0].position = (rdVector3){39.465f, -0.299f, 28.238f};
    world.aThings[0].trackParams.aFrames = liftFrames;
    world.aThings[0].trackParams.loadedFrames = 2;
    /* Surf 0 = interior shaft switch (like Surf 615), Surf 1 = exterior call button (like Surf 609) */
    world.surfaces[0].center = (rdVector3){39.715f, -0.370f, 26.875f};
    world.surfaces[0].surfaceInfo.face.normal = (rdVector3){-1.0f, 0.0f, 0.0f};
    world.surfaces[1].center = (rdVector3){39.225f, -0.510f, 26.750f};
    world.surfaces[1].surfaceInfo.face.normal = (rdVector3){0.0f, 1.0f, 0.0f};

    BotLift lift = {0};
    lift.thing = 0;
    lift.buttons = 2;
    lift.button[0] = 0; /* interior 615 */
    lift.button[1] = 1; /* exterior 609 */
    lift.minX = -0.200f; lift.maxX = 0.200f;
    lift.minY = -0.200f; lift.maxY = 0.200f;

    SithThing self;
    memset(&self, 0, sizeof(self));
    self.type = SITH_THING_PLAYER;
    self.moveSize = 0.065f;
    self.collideSize = 0.065f;
    self.sector = &drySec;
    self.actorParams.eyeOffset = (rdVector3){0, 0, 0.064f};
    self.actorParams.health = 100.0f;
    self.orient.rvec = (rdVector3){1, 0, 0};
    self.orient.lvec = (rdVector3){0, 1, 0};
    self.orient.uvec = (rdVector3){0, 0, 1};

    /* 2a: riding=0 north of shaft -> MUST reject interior switch 0, pick exterior 1, skirt shaft corner! */
    self.position = (rdVector3){39.465f, 0.050f, 26.783f};
    mockDirectMoveOk = 0; mockMoveCalled = 0; mockUseHitSurfaceIdx = -1;
    assert(Bot_LiftPress(&self, &lift, 1, 0) == 1);
    assert(mockMoveCalled == 1);
    /* Must steer to outside NW corner (x < 39.20, y > -0.05), NOT straight into shaft! */
    assert(mockLastDirectSpot.x < 39.22f && mockLastDirectSpot.y > -0.05f);

    /* 2b: riding=0 at exterior button -> press sets nav.liftCallUntil = bot.now + 2.2f */
    self.position = (rdVector3){39.225f, -0.415f, 26.783f};
    mockUseHitSurfaceIdx = 1;
    nav.liftCallUntil = 0;
    assert(Bot_LiftPress(&self, &lift, 1, 0) == 1);
    assert(bot.keys[INPUT_FUNC_ACTIVATE] == 1);
    assert(fabsf(nav.liftCallUntil - 12.2f) < 0.01f);
    bot.keys[INPUT_FUNC_ACTIVATE] = 0;
    bot.nextUse = 0;

    /* 2c: riding=1 on bottom deck -> prefers inboard switch 0 over exterior rim switch 1! */
    world.aThings[0].position = (rdVector3){39.465f, -0.299f, 26.663f};
    self.position = (rdVector3){39.420f, -0.350f, 26.783f};
    mockDirectMoveOk = 1; mockUseHitSurfaceIdx = 0;
    nav.liftCallUntil = 0;
    assert(Bot_LiftPress(&self, &lift, 1, 1) == 1);
    assert(bot.keys[INPUT_FUNC_ACTIVATE] == 1);
    assert(fabsf(nav.liftCallUntil - 12.2f) < 0.01f);
    assert(fabsf(nav.liftBoardedAt - 10.0f) < 0.01f);

    /* 2d: 3-edge lift penalty = +0.15 + +1.35 + +0.15 = +1.65 < +3.0 Force Jump! */
    bot.nNodes = 4;
    bot.nodes[0].pos = (rdVector3){0, 0, 0};
    bot.nodes[1].pos = (rdVector3){0, 0, 0};
    bot.nodes[2].pos = (rdVector3){0, 0, 0};
    bot.nodes[3].pos = (rdVector3){0, 0, 0};
    nav.liftForNode[0] = 0; nav.liftForNode[1] = 1; nav.liftForNode[2] = 1; nav.liftForNode[3] = 0;
    Bot_AddEdge(0, 1, BOT_ROUTE_LIFT);
    Bot_AddEdge(1, 2, BOT_ROUTE_LIFT);
    Bot_AddEdge(2, 3, BOT_ROUTE_LIFT);
    Bot_AddEdge(0, 3, BOT_ROUTE_FORCEJUMP);
    flex_t lift3Cost = bot.nodes[0].edges[0].cost + bot.nodes[1].edges[0].cost + bot.nodes[2].edges[0].cost;
    flex_t fjCost = bot.nodes[0].edges[1].cost;
    assert(fabsf(bot.nodes[0].edges[0].cost - 0.15f) < 1e-4f);
    assert(fabsf(bot.nodes[1].edges[0].cost - 1.35f) < 1e-4f);
    assert(fabsf(bot.nodes[2].edges[0].cost - 0.15f) < 1e-4f);
    assert(fabsf(lift3Cost - 1.65f) < 1e-4f && lift3Cost < fjCost);
    printf("[PASS] v154 Test 2: Bot_LiftPress shaft filter, corner skirt, inboard pref, 2.2s cooldown & +1.65 lift cost\n");

    /* ---- Test 3: Catwalk & Narrow-Bridge Run + Medium-Bridge Aligned Strafe-Run ---- */
    mockBridgeHalfW = 0.15f; /* 0.30u wide catwalk like m_boss15 3x20catwalk */
    mockBridgeMaxX = 5.0f;
    mockNearLethalOverride = 1;
    self.position = (rdVector3){0.0f, 0.0f, 0.0f};
    self.physicsParams.vel = (rdVector3){1.2f, 0.02f, 0.0f}; /* aligned along +X, |v_perp|=0.02 <= 0.12 */
    rdVector3 dirX = {1.0f, 0.0f, 0.0f};
    assert(Bot_RunSafeDrop(&self, dirX, 0, 0) == 1); /* Forward run ALLOWED on 0.30u catwalk! */
    assert(Bot_RunSafeDrop(&self, dirX, 1, 0) == 0); /* Diagonal blocked on 0.30u catwalk! */
    /* High lateral drift |v_perp| = 0.20 > 0.12 -> kills forward run immediately! */
    self.physicsParams.vel = (rdVector3){1.0f, 0.20f, 0.0f};
    assert(Bot_RunSafeDrop(&self, dirX, 0, 0) == 0);
    /* Off-center near edge (y = 0.10 -> 0.10 + 0.077 > 0.15) -> kills forward run! */
    self.position = (rdVector3){0.0f, 0.10f, 0.0f};
    self.physicsParams.vel = (rdVector3){1.0f, 0.0f, 0.0f};
    assert(Bot_RunSafeDrop(&self, dirX, 0, 0) == 0);
    /* Approaching void end of bridge (x = 4.70, maxX = 5.0 -> void at 0.30 < 0.55) -> kills forward run! */
    self.position = (rdVector3){4.70f, 0.0f, 0.0f};
    assert(Bot_RunSafeDrop(&self, dirX, 0, 0) == 0);
    /* Medium 0.40u bridge (±0.20u): aligned diagonal ALLOWED when |v_perp|<=0.08, blocked if >0.08! */
    mockBridgeHalfW = 0.20f;
    self.position = (rdVector3){0.0f, 0.0f, 0.0f};
    self.physicsParams.vel = (rdVector3){1.2f, 0.05f, 0.0f};
    assert(Bot_RunSafeDrop(&self, dirX, 1, 0) == 1);
    self.physicsParams.vel = (rdVector3){1.2f, 0.10f, 0.0f};
    assert(Bot_RunSafeDrop(&self, dirX, 1, 0) == 0);
    printf("[PASS] v154 Test 3: 0.30u catwalk forward-run + 0.40u bridge aligned strafe-run + edge/drift cutoffs\n");

    /* ---- Test 4: Grazing-Rim Anti-Saber Gun Aim & Repeater Alt-Fire ---- */
    mockTemplates[SITHBIN_REPEATER].weaponParams.flags = SITH_WF_IMPACTSOUND;
    mockTemplates[SITHBIN_REPEATER].moveSize = 0.005f;
    mockTemplates[SITHBIN_REPEATER].physicsParams.vel = (rdVector3){0, 8.0f, 0};
    mockTemplates[SITHBIN_BRYARPISTOL].weaponParams.flags = SITH_WF_IMPACTSOUND;
    mockTemplates[SITHBIN_BRYARPISTOL].moveSize = 0.005f;
    mockTemplates[SITHBIN_BRYARPISTOL].physicsParams.vel = (rdVector3){0, 8.0f, 0};

    SithThing target;
    memset(&target, 0, sizeof(target));
    target.type = SITH_THING_PLAYER;
    target.collideSize = 0.065f;
    target.moveSize = 0.065f;
    target.sector = &drySec;
    target.position = (rdVector3){0.0f, 2.0f, 0.0f};
    target.orient.rvec = (rdVector3){-1, 0, 0};
    target.orient.lvec = (rdVector3){0, -1, 0}; /* facing straight head-on at self! */
    target.orient.uvec = (rdVector3){0, 0, 1};
    target.actorParams.fov = 0.71f;
    target.actorParams.flags = BOT_AF_SABER_AUTOBLOCK;

    self.position = (rdVector3){0.0f, 0.0f, 0.0f};
    mockBlockLowRim = 0; mockPower = 50;
    BotGunShot repFar = Bot_PlanGunShot(&self, &target, SITHBIN_REPEATER);
    assert(repFar.antiSaberRim == 1);
    /* Preferred candidate 1 is low shin rim (-0.78*0.070 = -0.0546 Z)! */
    assert(repFar.aim.z < -0.050f && repFar.aim.z > -0.060f);
    /* Verify exact Minkowski sphere contact dot < 0.71 (0% autoblock!) */
    {
        flex_t R = target.collideSize + mockTemplates[SITHBIN_REPEATER].moveSize;
        rdVector3 rVec = Bot_Sub(repFar.aim, self.position);
        flex_t rLen = Bot_Len(rVec);
        rdVector3 rDir = {rVec.x/rLen, rVec.y/rLen, rVec.z/rLen};
        rdVector3 oc = Bot_Sub(target.position, self.position);
        flex_t proj = Bot_Dot(oc, rDir);
        flex_t d2 = Bot_Dot(oc, oc) - proj*proj;
        assert(d2 < R*R); /* STILL hits sphere for 100% damage! */
        flex_t tHit = proj - sqrtf(R*R - d2);
        rdVector3 hitPt = {self.position.x + rDir.x*tHit, self.position.y + rDir.y*tHit, self.position.z + rDir.z*tHit};
        flex_t cdot = Bot_SaberBlockConeDot(&target, hitPt);
        assert(cdot < 0.65f); /* ~0.626 < 0.71 -> 0% blocked, 0% reflected! */
    }
    /* When waist cover blocks low shin rim, falls back to flank rim (+/- X)! */
    mockBlockLowRim = 1;
    BotGunShot repFlank = Bot_PlanGunShot(&self, &target, SITHBIN_REPEATER);
    assert(repFlank.antiSaberRim == 1);
    assert(fabsf(repFlank.aim.z) < 0.01f && fabsf(repFlank.aim.x) > 0.050f);
    mockBlockLowRim = 0;

    /* Tightened tolerance in Bot_FireGunShot: rejects 2.0 deg error, fires 0.30 deg error! */
    memset(bot.keys, 0, sizeof(bot.keys));
    memset(bot.previous, 0, sizeof(bot.previous));
    Bot_FireGunShot(&self, &target, SITHBIN_REPEATER, &repFar, 2.0f, 2.0f);
    assert(bot.keys[INPUT_FUNC_FIRE1] == 0 && bot.keys[INPUT_FUNC_FIRE2] == 0);
    Bot_FireGunShot(&self, &target, SITHBIN_REPEATER, &repFar, 0.30f, 2.0f);
    assert(bot.keys[INPUT_FUNC_FIRE1] == 1 && bot.keys[INPUT_FUNC_FIRE2] == 0);

    /* Repeater at 1.0u with POWER>=3 vs 0x2000 guard -> centered triangle alt-fire (FIRE2)! */
    target.position = (rdVector3){0.0f, 1.0f, 0.0f};
    BotGunShot repTri = Bot_PlanGunShot(&self, &target, SITHBIN_REPEATER);
    assert(repTri.antiSaberRim == 0);
    memset(bot.keys, 0, sizeof(bot.keys));
    Bot_FireGunShot(&self, &target, SITHBIN_REPEATER, &repTri, 1.0f, 1.0f);
    assert(bot.keys[INPUT_FUNC_FIRE2] == 1 && bot.keys[INPUT_FUNC_FIRE1] == 0);

    /* Instant target drops 0x2000 -> snaps straight back to dead-center lead! */
    target.position = (rdVector3){0.0f, 2.0f, 0.0f};
    target.actorParams.flags = 0;
    BotGunShot repOpen = Bot_PlanGunShot(&self, &target, SITHBIN_REPEATER);
    assert(repOpen.antiSaberRim == 0);
    assert(Bot_Distance(repOpen.aim, target.position) < 1e-4f);
    printf("[PASS] v154 Test 4: Grazing-rim anti-saber gun aim (shin/flank), tight tolerance & Repeater alt-fire\n");

    /* ---- Test 5: Head-On Saber-vs-Saber Flank Aim ---- */
    target.position = (rdVector3){0.0f, 0.35f, 0.0f};
    target.actorParams.flags = BOT_AF_SABER_AUTOBLOCK;
    bot.saberSwingDir = -1;
    rdVector3 sAimNeg = Bot_SaberAimPoint(&self, &target);
    /* target.rvec = (-1,0,0), target.lvec = (0,-1,0), shift = 0.80*0.065 = 0.052:
       aim.x = (-1)*(-1)*0.052 = +0.052, aim.y = 0.35 - (-1)*0.025 = 0.375! */
    assert(fabsf(sAimNeg.x - 0.052f) < 0.002f);
    assert(fabsf(sAimNeg.y - 0.375f) < 0.002f);
    bot.saberSwingDir = 1;
    rdVector3 sAimPos = Bot_SaberAimPoint(&self, &target);
    assert(fabsf(sAimPos.x - (-0.052f)) < 0.002f);
    /* Guard dropped -> dead-center! */
    target.actorParams.flags = 0;
    rdVector3 sAimOpen = Bot_SaberAimPoint(&self, &target);
    assert(Bot_Distance(sAimOpen, target.position) < 1e-4f);
    printf("[PASS] v154 Test 5: Head-on Saber-vs-Saber flank-wrap (coneDot=1.00) & guard-drop snap-back\n");

    printf("ALL v154 UNIT TESTS PASSED!\n");
    return 0;
}
'''

    with tempfile.TemporaryDirectory(prefix="v154-unit-") as tmp:
        c_path = pathlib.Path(tmp) / "test_v154_units.c"
        bin_path = pathlib.Path(tmp) / "test_v154_units"
        c_path.write_text(harness)
        subprocess.run(
            ["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             str(c_path), "-lm", "-o", str(bin_path)],
            check=True,
        )
        subprocess.run([str(bin_path)], check=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=pathlib.Path, default=pathlib.Path("/root/adjoin-mega-runs/v154-src"))
    args = p.parse_args()
    build_and_run(args.source)
