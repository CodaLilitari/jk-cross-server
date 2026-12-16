#!/usr/bin/env python3
"""Standalone C unit test suite for Candidate v149 modules compiled with -Wall -Wextra -Werror.

Extracts the exact production functions from src/AI/
(jkBot.c, jkBotForce.inc, jkBotCombat.inc, jkBotNavigate.inc) on either
v149-src or jkweb-v149-src and verifies:
  1. Human Always-Run walkway sprint retention (non-lethal step-downs, turn nodes
     before cliffs, allowDrop=1 drop legs, slope/curb skims, while still refusing
     true FALLDEATH / lethal trap pits across the full stopping runway!).
  2. Bot_IntentionalWaterLeg & Bot_UnplannedCliffOrWaterDrop[Ex] (blocks >0.38u
     unplanned cliff drops and dry-to-water river slips, allows solid wall/railing
     stops, allows allowDrop=1 non-lethal drops, and allows intentional swim/water
     entry legs!).
  3. Combat strafe clamp (Bot_ClampCombatMoveAgainstCliff & Bot_HighGroundAnchorMove)
     flips strafeSide inward away from >0.38u cliffs or unplanned water, falls back
     to walkway centerline when both sides drop, and allows allowDrop=1 route drops.
  4. Continuous Force Speed upkeep (Bot_TryMovementSpeed) on walkways, step-downs,
     water-entry legs, and active swim legs while vetoing imminent FALLDEATH cliffs.
"""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile


def _parse_src():
    p = argparse.ArgumentParser(description="Standalone C unit tests for Candidate v149 modules")
    p.add_argument("--source", type=Path, default=Path("/root/adjoin-mega-runs/v149-src"),
                   help="OpenJKDF2 source tree containing src/AI/")
    args, _ = p.parse_known_args()
    return args.source.resolve() / "src/AI"


SRC = _parse_src()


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
    force_txt = (ai_dir / "jkBotForce.inc").read_text()
    combat_txt = (ai_dir / "jkBotCombat.inc").read_text()
    nav_txt = (ai_dir / "jkBotNavigate.inc").read_text()

    speed_macro = (
        "#define BOT_SPEED_NO(reason) do { "
        "int why_=(reason); if (why_>0) bot.speedWhy=why_; "
        "if (!sithInventory_IsInventoryActivated(self,SITHBIN_F_SPEED) && "
        "sithInventory_GetInventory(self,SITHBIN_F_SPEED)>0) "
        "bot.tele.speedNo[why_]+=bot.frameDt; "
        "return; } while (0)\n"
    )

    extracted = "\n\n".join([
        extract_fn(core_txt, "static int Bot_ActuallyOnWaterSurface(")
        if "static int Bot_ActuallyOnWaterSurface(" in core_txt
        else "static int Bot_ActuallyOnWaterSurface(SithThing *self) { return self && (self->physicsParams.flags & SITH_PF_ONWATERSURFACE) != 0; }",
        extract_fn(core_txt, "static int Bot_IntentionalWaterLeg("),
        extract_fn(core_txt, "static int Bot_BridgeRailClear(")
        if "static int Bot_BridgeRailClear(" in core_txt
        else "",
        extract_fn(core_txt, "static int Bot_BridgeRunAligned(")
        if "static int Bot_BridgeRunAligned(" in core_txt
        else "",
        extract_fn(core_txt, "static int Bot_OnStaticFixture(")
        if "static int Bot_OnStaticFixture(" in core_txt
        else "static int Bot_OnStaticFixture(const SithThing *self) { (void)self; return 0; }",
        extract_fn(core_txt, "static int Bot_UnplannedCliffOrWaterDropEx("),
        extract_fn(core_txt, "static int Bot_UnplannedCliffOrWaterDrop("),
        extract_fn(core_txt, "static int Bot_GroundCorridor("),
        extract_fn(core_txt, "static int Bot_SafeDirection("),
        extract_fn(core_txt, "static flex_t Bot_Runway("),
        extract_fn(core_txt, "static int Bot_RunClear("),
        extract_fn(core_txt, "static int Bot_RunSafeDrop("),
        extract_fn(core_txt, "static int Bot_RunSafe("),
        extract_fn(core_txt, "static int Bot_RunAllowedDrop("),
        extract_fn(core_txt, "static int Bot_RunAllowed("),
        extract_fn(combat_txt, "static int Bot_HighGroundAnchorMove("),
        extract_fn(combat_txt, "static int Bot_ClampCombatMoveAgainstCliff("),
        extract_fn(nav_txt, "static flex_t Bot_StraightWalk("),
        extract_fn(nav_txt, "static int Bot_BrakeAhead("),
        speed_macro + extract_fn(force_txt, "static void Bot_TryMovementSpeed(") + "\n#undef BOT_SPEED_NO",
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
typedef struct { rdVector3 vel; flex_t surfDrag; int flags; } SithPhysicsParams;
typedef struct { int flags; flex_t health, maxThrust, extraSpeed; } SithActorParams;
typedef struct SithThing {
    int attach_flags;
    flex_t moveSize, collideSize;
    rdVector3 position;
    rdMatrix34 orient;
    SithSector *sector;
    SithSurface *attachedSurface;
    struct SithThing *attachedThing;
    SithPhysicsParams physicsParams;
    SithActorParams actorParams;
} SithThing;

typedef struct { int to; flex_t cost; uint16_t drop, c3Doors; } BotEdge;
typedef struct { rdVector3 pos; SithSector *sector; int item, nEdges; BotEdge edges[16]; } BotNode;
typedef struct { int from, to, dive, sped; } BotRunJump;

enum {
    BOT_ROUTE_WALK=0, BOT_ROUTE_DROP=1, BOT_ROUTE_JUMP=2, BOT_ROUTE_SWIM=3,
    BOT_ROUTE_LIFT=4, BOT_ROUTE_FORCEJUMP=5, BOT_ROUTE_WATER_ENTRY=6,
    BOT_ROUTE_WATER_EXIT=7, BOT_ROUTE_RUNJUMP=8, BOT_ROUTE_GATE=9
};
enum { SITH_ATTACH_SURFACE=1, SITH_ATTACH_THINGFACE=4 };
enum { SITH_SECTOR_UNDERWATER=2, SITH_SECTOR_USETHRUST=0x400, SITH_SECTOR_NOGRAVITY=0x800, SITH_SECTOR_FALLDEATH=0x1000 };
enum { SITH_PF_CROUCHING=0x20000, SITH_PF_ONWATERSURFACE=0x100000, SITH_PF_200000=0x200000 };
enum { SITH_SURFACE_WATER=4, SITH_SURFACE_VERYDEEPWATER=8, SITH_SURFACE_ICY=16, SITH_SURFACE_VERYICY=32 };
enum {
    INPUT_FUNC_FORWARD=0, INPUT_FUNC_SLIDE=1, INPUT_FUNC_JUMP=2, INPUT_FUNC_DUCK=3,
    INPUT_FUNC_ACTIVATE=4, INPUT_FUNC_NEXTSKILL=5, INPUT_FUNC_MAX=8
};
enum {
    SITHBIN_JEDI_RANK=20, SITHBIN_F_JUMP=21, SITHBIN_F_SPEED=22, SITHBIN_F_PULL=24, SITHBIN_F_ABSORB=28,
    SITHBIN_F_GRIP=29, SITHBIN_S_LIGHT=33, SITHBIN_S_DARK=34
};
#define SITH_AF_IMMOBILE 0x40000u
#define BOT_FOOT_HEIGHT 0.075f
#define BOT_STEP_UP 0.22f
#define BOT_MAX_DROP 1.45f
#define BOT_DIAGONAL_GAIN 1.2206556f
#define BOT_NODES 32

static int g_alwaysRun = 1;
static int g_speedUpkeep = 1;
static int g_absorbReserve = 1;
#define BT_ON(flag) (g_bt_##flag)
static int g_bt_ALWAYS_RUN = 1;
static int g_bt_SPEED_UPKEEP = 1;
static int g_bt_ABSORB_RESERVE = 1;

static struct {
    int competitiveForce, forceEnabled, forceBin, forceAvoid, forceCancel, speedWhy;
    int followingRoute, routeMode, routePos, routeCount, route[32], nNodes;
    int armItem, armNode, armDirect, strafeSide, sabersOnly;
    int requestedForceBin;
    flex_t now, frameDt, nextSpeedProbe, nextForce, strafeUntil;
    flex_t axes[INPUT_FUNC_MAX];
    unsigned char keys[INPUT_FUNC_MAX];
    BotNode nodes[BOT_NODES];
    BotNode armContact;
    struct { int runWhy; flex_t speedNo[6]; } tele;
} bot;

static struct {
    int seekingSurface, crossingEntry, runPhase, runActive, runCount, runFrom, runTo;
    int liftForNode[BOT_NODES];
    flex_t waterExitUntil, runSeen, crouchEscapeUntil;
    BotRunJump runEdges[8];
} nav;
static BotRunJump *Bot_RunJumpPlan(SithThing *self, int from, int to) { (void)self; (void)from; (void)to; return NULL; }
static int Bot_StaticFixture(const SithThing *t) { return t != NULL; }

static int botGroundFailDrop = 0;
static int botGroundWantDuck = 0;
static flex_t g_inv[64];
static int g_invActive[64];

/* Geometry simulation state */
static SithSector g_drySec = {0, 1};
static SithSector g_wetSec = {SITH_SECTOR_UNDERWATER, 34};
static SithSector g_deathSec = {SITH_SECTOR_FALLDEATH, 99};
static flex_t g_wallX = 1e9f;          /* solid wall at x >= g_wallX */
static flex_t g_cliffX = 1e9f;         /* x >= g_cliffX drops floor by g_cliffDropX */
static flex_t g_cliffDropX = 0.0f;
static int g_cliffLethalX = 0;
static flex_t g_leftDropY = 0.0f;      /* y > +0.18 drops floor by g_leftDropY */
static int g_leftWaterY = 0;           /* y > +0.18 enters SITH_SECTOR_UNDERWATER */
static flex_t g_rightDropY = 0.0f;     /* y < -0.18 drops floor by g_rightDropY */
static int g_rightWaterY = 0;          /* y < -0.18 enters SITH_SECTOR_UNDERWATER */
static int g_lowCeiling = 0;
static int g_swimRunwayOk = 1;

static flex_t Bot_Min(flex_t a, flex_t b) { return a < b ? a : b; }
static flex_t Bot_Max(flex_t a, flex_t b) { return a > b ? a : b; }
static flex_t Bot_Clamp(flex_t v, flex_t a, flex_t b) { return Bot_Min(b, Bot_Max(a, v)); }
static rdVector3 Bot_Sub(rdVector3 a, rdVector3 b) { return (rdVector3){a.x-b.x, a.y-b.y, a.z-b.z}; }
static rdVector3 Bot_Mix(rdVector3 a, rdVector3 b, flex_t t) {
    return (rdVector3){a.x+(b.x-a.x)*t, a.y+(b.y-a.y)*t, a.z+(b.z-a.z)*t};
}
static flex_t Bot_Horizontal(rdVector3 a) { return sqrtf(a.x*a.x + a.y*a.y); }
static flex_t Bot_Unit(void) { return 0.5f; }
static int Bot_SectorSafe(SithSector *s) { return s && !(s->flags & SITH_SECTOR_FALLDEATH); }

static SithSector *Bot_SectorAt(rdVector3 *p, SithSector *hint)
{
    if (p->x >= g_cliffX && g_cliffLethalX) return &g_deathSec;
    if (p->y > 0.18f && g_leftWaterY) return &g_wetSec;
    if (p->y < -0.18f && g_rightWaterY) return &g_wetSec;
    return hint ? hint : &g_drySec;
}

static int Bot_Clear(SithThing *self, SithSector *sec, rdVector3 from, rdVector3 to, flex_t r, int staticOnly)
{
    (void)self; (void)sec; (void)from; (void)staticOnly;
    if (to.x + r > g_wallX) return 0;
    return 1;
}

static int Bot_LowCeilingAt(SithThing *self, rdVector3 p, SithSector *sec)
{
    (void)self; (void)p; (void)sec;
    return g_lowCeiling;
}

static int Bot_SectorLethalTrap(SithThing *self, rdVector3 pos, SithSector *sec)
{
    (void)self; (void)pos;
    return sec && (sec->flags & SITH_SECTOR_FALLDEATH);
}

static int Bot_FloorHit(rdVector3 p, SithSector *hint, flex_t depth,
                        rdVector3 *standing, SithSector **outSector, SithSurface *req)
{
    (void)req;
    SithSector *sec = Bot_SectorAt(&p, hint);
    if (!Bot_SectorSafe(sec)) return 0;
    flex_t floorZ = 0.0f;
    if (p.x >= g_cliffX) floorZ = -g_cliffDropX;
    if (p.y > 0.18f) floorZ = Bot_Min(floorZ, -g_leftDropY);
    if (p.y < -0.18f) floorZ = Bot_Min(floorZ, -g_rightDropY);
    flex_t dist = p.z - floorZ;
    if (dist < 0.0f || dist > depth) return 0;
    *standing = (rdVector3){p.x, p.y, floorZ + BOT_FOOT_HEIGHT};
    *outSector = sec;
    return 1;
}

static int Bot_Floor(rdVector3 p, SithSector *hint, flex_t depth,
                     rdVector3 *standing, SithSector **outSector)
{
    return Bot_FloorHit(p, hint, depth, standing, outSector, NULL);
}

static int Bot_DropIsLethal(rdVector3 sh, SithSector *hint)
{
    SithSector *sec = Bot_SectorAt(&sh, hint);
    if (sec && (sec->flags & SITH_SECTOR_FALLDEATH)) return 1;
    if (sec && (sec->flags & SITH_SECTOR_UNDERWATER)) return 0;
    if (sh.x >= g_cliffX && (g_cliffLethalX || g_cliffDropX > 2.50f)) return 1;
    if (sh.y > 0.18f && !g_leftWaterY && g_leftDropY > 2.50f) return 1;
    if (sh.y < -0.18f && !g_rightWaterY && g_rightDropY > 2.50f) return 1;
    return 0;
}

static int Bot_NearLethalDropDir(SithThing *self, rdVector3 pos, SithSector *hint,
                                 rdVector3 dir, flex_t probeRadius)
{
    if (!self || !hint || (hint->flags & SITH_SECTOR_UNDERWATER)) return 0;
    flex_t h = Bot_Horizontal(dir);
    if (h < 0.01f) return 0;
    rdVector3 sh = {pos.x + (dir.x/h)*probeRadius, pos.y + (dir.y/h)*probeRadius, pos.z + 0.03f};
    return Bot_Clear(self, hint, pos, sh, self->moveSize*0.65f, 0) && Bot_DropIsLethal(sh, hint);
}

static int Bot_NearLethalDrop(SithThing *self, rdVector3 pos, SithSector *hint, flex_t probeRadius)
{
    static const flex_t dirs[4][2] = {{1,0},{-1,0},{0,1},{0,-1}};
    for (int i=0;i<4;i++) {
        rdVector3 d = {dirs[i][0], dirs[i][1], 0};
        if (Bot_NearLethalDropDir(self, pos, hint, d, probeRadius)) return 1;
    }
    return 0;
}

static int Bot_NavigationWaiting(SithThing *self) { (void)self; return 0; }
static flex_t sithInventory_GetInventory(SithThing *s, int bin) { (void)s; return (bin>=0 && bin<64) ? g_inv[bin] : 0.0f; }
static int sithInventory_IsInventoryActivated(SithThing *s, int bin) { (void)s; return (bin>=0 && bin<64) ? g_invActive[bin] : 0; }
static flex_t Bot_ForceCost(SithThing *s, int bin) { (void)s; (void)bin; return 20.0f; }
static int Bot_AbsorbDown(SithThing *s) { (void)s; return 0; }
static int Bot_EnemyWithin(SithThing *s, flex_t d) { (void)s; (void)d; return 0; }
static int Bot_ForceReady(SithThing *s, int bin, flex_t cost) {
    (void)s;
    return g_inv[bin] > 0.0f && !g_invActive[bin] && g_inv[0] >= cost;
}
static int Bot_SupplySwimRunway(SithThing *s) { (void)s; return g_swimRunwayOk; }
static int Bot_RequestForce(SithThing *s, int bin, flex_t hold, int slot) {
    (void)s; (void)hold; (void)slot;
    bot.requestedForceBin = bin;
    return 1;
}

static void ResetAll(SithThing *self)
{
    memset(&bot, 0, sizeof(bot));
    memset(&nav, 0, sizeof(nav));
    memset(g_inv, 0, sizeof(g_inv));
    memset(g_invActive, 0, sizeof(g_invActive));
    memset(self, 0, sizeof(*self));
    g_bt_ALWAYS_RUN = g_alwaysRun = 1;
    g_bt_SPEED_UPKEEP = g_speedUpkeep = 1;
    g_bt_ABSORB_RESERVE = g_absorbReserve = 1;
    g_wallX = g_cliffX = 1e9f;
    g_cliffDropX = g_leftDropY = g_rightDropY = 0.0f;
    g_cliffLethalX = g_leftWaterY = g_rightWaterY = g_lowCeiling = 0;
    g_swimRunwayOk = 1;
    bot.forceBin = -1;
    bot.requestedForceBin = -1;
    bot.now = 10.0f;
    bot.frameDt = 0.02f;
    bot.strafeSide = 1;
    self->attach_flags = SITH_ATTACH_SURFACE;
    self->moveSize = 0.065f;
    self->collideSize = 0.065f;
    self->position = (rdVector3){0.0f, 0.0f, BOT_FOOT_HEIGHT};
    self->orient.lvec = (rdVector3){1.0f, 0.0f, 0.0f};
    self->orient.rvec = (rdVector3){0.0f, 1.0f, 0.0f};
    self->orient.uvec = (rdVector3){0.0f, 0.0f, 1.0f};
    self->sector = &g_drySec;
    self->physicsParams.surfDrag = 3.0f;
    self->actorParams.maxThrust = 2.0f;
    self->actorParams.health = 100.0f;
}
'''

    tests_main = r'''
static void test_always_run_walkways_and_drops(void)
{
    SithThing self;
    ResetAll(&self);
    rdVector3 east = {1.0f, 0.0f, 0.0f};

    /* 1. Non-lethal 0.75u step-down 0.55u ahead along a walkway: v148 walked
          for the entire 1.65u runway; v149 keeps Always-Run ON until the lip! */
    self.actorParams.extraSpeed = 1.5f;
    g_cliffX = 0.55f;
    g_cliffDropX = 0.75f;
    g_cliffLethalX = 0;
    assert(Bot_RunAllowed(&self, east, 1) == 1);

    /* 2. Even closer (0.35u) to a non-lethal cliff when the active route turns
          at a node 0.18u ahead: never downshift for geometry past the turn node! */
    g_cliffX = 0.20f;
    bot.followingRoute = 1;
    bot.routeMode = BOT_ROUTE_WALK;
    bot.nNodes = 2;
    bot.nodes[0].pos = (rdVector3){0.12f, 0.0f, BOT_FOOT_HEIGHT};
    bot.nodes[0].sector = &g_drySec;
    bot.route[0] = 0;
    bot.routePos = 0;
    bot.routeCount = 1;
    assert(Bot_RunAllowed(&self, east, 1) == 1);
    bot.followingRoute = 0;

    /* 3. Intentional BOT_ROUTE_DROP (allowDrop=1) over a 0.90u safe drop:
          keeps full Always-Run & diagonal sprint ON! */
    g_cliffX = 0.12f;
    g_cliffDropX = 0.90f;
    assert(Bot_RunAllowedDrop(&self, east, 1, 1) == 1);

    /* 4. True FALLDEATH pit 0.80u ahead: MUST STILL REFUSE sprint across the
          entire stopping runway even when allowDrop=1! */
    g_cliffX = 0.80f;
    g_cliffDropX = 3.50f;
    g_cliffLethalX = 1;
    assert(Bot_RunAllowedDrop(&self, east, 1, 0) == 0);
    assert(Bot_RunAllowedDrop(&self, east, 1, 1) == 0);
    assert(bot.tele.runWhy == 1);

    /* 5. Downward ramp / curb skim (attach_flags==0 while moving with floor 0.20u below)
          keeps runway > 0, whereas stationary unattached actor still returns 0. */
    ResetAll(&self);
    self.attach_flags = 0;
    assert(Bot_Runway(&self, 1, 0) == 0.0f);
    self.position.z = BOT_FOOT_HEIGHT + 0.18f;
    self.physicsParams.vel = (rdVector3){1.2f, 0.0f, -0.95f};
    assert(Bot_Runway(&self, 1, 0) > 0.35f);

    /* 6. Bot_BrakeAhead does NOT brake for non-lethal BOT_ROUTE_DROP or WATER_ENTRY,
          but DOES brake for BOT_ROUTE_LIFT or lethal-rim drops! */
    ResetAll(&self);
    bot.nNodes = 3;
    bot.nodes[0] = (BotNode){.pos={0.10f,0,BOT_FOOT_HEIGHT}, .sector=&g_drySec, .nEdges=1};
    bot.nodes[1] = (BotNode){.pos={0.40f,0,BOT_FOOT_HEIGHT-0.50f}, .sector=&g_drySec, .nEdges=0};
    bot.nodes[0].edges[0] = (BotEdge){.to=1, .cost=1.0f, .drop=BOT_ROUTE_DROP};
    bot.route[0] = 0; bot.route[1] = 1; bot.routePos = 0; bot.routeCount = 2;
    assert(Bot_StraightWalk(&self, 1.0f) > 0.35f);
    assert(Bot_BrakeAhead(&self, 0.30f) == 0);
    nav.liftForNode[1] = 1;
    assert(Bot_BrakeAhead(&self, 0.30f) == 1);
}

static void test_cliff_and_water_drop_guard(void)
{
    SithThing self;
    ResetAll(&self);
    rdVector3 left = {0.0f, 1.0f, 0.0f};
    rdVector3 right = {0.0f, -1.0f, 0.0f};
    rdVector3 east = {1.0f, 0.0f, 0.0f};

    /* 1. >0.38u cliff drop on +Y triggers Bot_UnplannedCliffOrWaterDrop when !allowDrop,
          but is permitted when allowDrop=1 (<= BOT_MAX_DROP). */
    g_leftDropY = 0.65f;
    assert(Bot_UnplannedCliffOrWaterDrop(&self, self.position, self.sector, left, 0.40f) == 1);
    assert(Bot_UnplannedCliffOrWaterDropEx(&self, self.position, self.sector, left, 0.40f, 1, 0.38f) == 0);
    assert(Bot_UnplannedCliffOrWaterDrop(&self, self.position, self.sector, right, 0.40f) == 0);

    /* 2. Shallow dry-to-water river bank (only 0.15u drop, which v148 treated as flat dry floor!)
          is blocked when unplanned, and allowed when routeMode == BOT_ROUTE_WATER_ENTRY! */
    ResetAll(&self);
    g_leftDropY = 0.15f;
    g_leftWaterY = 1;
    assert(Bot_UnplannedCliffOrWaterDrop(&self, self.position, self.sector, left, 0.40f) == 1);
    rdVector3 blk;
    assert(Bot_GroundCorridor(&self, left, 0, 0.35f, 0, &blk) == 0);

    bot.followingRoute = 1;
    bot.routeMode = BOT_ROUTE_WATER_ENTRY;
    assert(Bot_UnplannedCliffOrWaterDrop(&self, self.position, self.sector, left, 0.40f) == 0);
    assert(Bot_GroundCorridor(&self, left, 0, 0.35f, 0, &blk) == 1);

    /* 3. Solid wall/parapet before a cliff returns 0 (safe to move up to wall). */
    ResetAll(&self);
    g_wallX = 0.18f;
    g_cliffX = 0.25f;
    g_cliffDropX = 1.20f;
    assert(Bot_UnplannedCliffOrWaterDrop(&self, self.position, self.sector, east, 0.42f) == 0);
}

static void test_combat_strafe_clamp_and_hg_anchor(void)
{
    SithThing self, target;
    ResetAll(&self);
    memset(&target, 0, sizeof(target));
    target.position = (rdVector3){3.0f, 0.0f, BOT_FOOT_HEIGHT - 0.60f};
    target.sector = &g_drySec;

    rdVector3 d = {1.0f, 0.0f, 0.0f};
    rdVector3 out = {0, 0, 0};

    /* For d=(1,0,0) and strafeSide=+1, cand = (forward, +lateral, 0) steps toward +Y.
       Put an unplanned river drop on +Y and safe walkway on -Y: clamp MUST flip
       strafeSide to -1 and steer toward -Y! */
    g_leftDropY = 0.12f;
    g_leftWaterY = 1;
    bot.strafeSide = 1;
    assert(Bot_ClampCombatMoveAgainstCliff(&self, d, 0.5f, 0.8f, &out) == 1);
    assert(out.y < -0.2f);
    assert(bot.strafeSide == -1);

    /* Narrow cliff walkway with >0.55u drops on BOTH +Y and -Y: clamp holds
       pure centerline forward motion (out.y == 0, out.x > 0) instead of slipping off! */
    g_leftWaterY = 0;
    g_leftDropY = 0.70f;
    g_rightDropY = 0.70f;
    bot.strafeSide = 1;
    assert(Bot_ClampCombatMoveAgainstCliff(&self, d, 0.6f, 0.8f, &out) == 1);
    assert(fabsf(out.y) < 1e-5f && out.x > 0.5f);

    /* High-ground anchor also refuses unplanned water on +Y and flips to -Y! */
    ResetAll(&self);
    g_leftDropY = 0.05f;
    g_leftWaterY = 1;
    bot.strafeSide = 1;
    assert(Bot_HighGroundAnchorMove(&self, &target, &out) == 1);
    assert(out.y < -0.5f);
    assert(bot.strafeSide == -1);
}

static void test_continuous_force_speed(void)
{
    SithThing self;
    ResetAll(&self);
    bot.competitiveForce = 1;
    bot.forceEnabled = 1;
    g_inv[0] = 200.0f; /* mana */
    g_inv[SITHBIN_F_SPEED] = 4.0f;
    bot.axes[INPUT_FUNC_FORWARD] = 1.0f;

    /* 1. Activate Force Speed on a BOT_ROUTE_DROP step-down leg! */
    g_cliffX = 0.20f;
    g_cliffDropX = 0.85f;
    bot.followingRoute = 1;
    bot.routeMode = BOT_ROUTE_DROP;
    bot.nNodes = 2;
    bot.nodes[0] = (BotNode){.pos={0.60f,0,BOT_FOOT_HEIGHT-0.85f}, .sector=&g_drySec};
    bot.route[0] = 0; bot.routePos = 0; bot.routeCount = 1;
    Bot_TryMovementSpeed(&self);
    assert(bot.requestedForceBin == SITHBIN_F_SPEED);

    /* 2. Activate Force Speed on active BOT_ROUTE_SWIM even without armDirect! */
    ResetAll(&self);
    bot.competitiveForce = 1;
    bot.forceEnabled = 1;
    g_inv[0] = 200.0f;
    g_inv[SITHBIN_F_SPEED] = 4.0f;
    self.sector = &g_wetSec;
    bot.axes[INPUT_FUNC_FORWARD] = 1.0f;
    bot.followingRoute = 1;
    bot.routeMode = BOT_ROUTE_SWIM;
    bot.routePos = 0; bot.routeCount = 1;
    Bot_TryMovementSpeed(&self);
    assert(bot.requestedForceBin == SITHBIN_F_SPEED);

    /* 3. Veto Force Speed when facing an imminent FALLDEATH cliff! */
    ResetAll(&self);
    bot.competitiveForce = 1;
    bot.forceEnabled = 1;
    g_inv[0] = 200.0f;
    g_inv[SITHBIN_F_SPEED] = 4.0f;
    bot.axes[INPUT_FUNC_FORWARD] = 1.0f;
    g_cliffX = 0.25f;
    g_cliffDropX = 4.0f;
    g_cliffLethalX = 1;
    Bot_TryMovementSpeed(&self);
    assert(bot.requestedForceBin == -1);
}

int main(void)
{
    test_always_run_walkways_and_drops();
    test_cliff_and_water_drop_guard();
    test_combat_strafe_clamp_and_hg_anchor();
    test_continuous_force_speed();
    printf("All v149 standalone C unit tests PASSED!\n");
    return 0;
}
'''

    with tempfile.TemporaryDirectory(prefix="v149-unit-") as tmp:
        c_path = Path(tmp) / "test_v149_units.c"
        bin_path = Path(tmp) / "test_v149_units"
        c_path.write_text(harness + "\n" + extracted + "\n" + tests_main)
        subprocess.run(
            ["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             str(c_path), "-lm", "-o", str(bin_path)],
            check=True,
        )
        res = subprocess.run([str(bin_path)], check=True, capture_output=True, text=True)
        print(f"[{ai_dir}] {res.stdout.strip()}")


if __name__ == "__main__":
    build_and_run(SRC)
