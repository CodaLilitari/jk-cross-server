#!/usr/bin/env python3
"""Standalone C unit test suite for Candidate v150 fixes compiled with -Wall -Wextra -Werror.

Extracts the exact production functions from src/AI/
(jkBot.c, jkBotCombat.inc, jkBotForce.inc, jkBotRunJump.inc) on either
v150-src or jkweb-v150-src and verifies all 4 v150 fixes:
  1. Heavy-gun saber-guard gate (Bot_HasHeavierGun, Bot_EvalTacticsPolicy, Bot_SelectWeapon):
     holding loaded Concussion, Rail, Crossbow (Tusken Prod), or Repeater hard-blocks
     defensive BOT_SABER_GUARD (both C teacher AND RED_TACTICS_V3 Head 4 + Bot_SelectWeapon
     saberGuardUntil override), while permitting defensive saber-guard on Bryar/ST-Rifle or
     empty heavy ammo and keeping close offensive saber intact.
  2. True rolling running Force Jumps & high-ledge alcove landings (RunJump_Lift,
     RunJump_Flight, Bot_RunJumpMove + jkBotForce.inc fjCeilCapped RunJump guard):
     rejects underpowered boost=0 on dz=1.00/dist=2.28 (shortTol=0.06), selects boost=1
     max-hold, never waits for Force Speed to expire, never brakes to vel<=0.05 dead stop,
     starts max Force Jump charge while rolling in Phase 0, and transitions cleanly into
     Phase 2 air thrust without false "knocked-off" aborts on launch tick.
  3. Zero standing freezes & stuck SITH_PF_ONWATERSURFACE immunity
     (Bot_ActuallyOnWaterSurface, Bot_Runway, Bot_HighGroundAnchorMove):
     stuck 0x100000 flag on dry land after water death no longer zeroes Bot_Runway, real
     water surface still returns 1, and Bot_HighGroundAnchorMove never returns 1 with {0,0,0}
     (steps inward away from narrow ledge lip, or returns 0 when boxed in).
  4. Mid-combat Force-Pull recovery of disarmed loose weapons (Bot_ItemPullable,
     Bot_TryItemPull, Bot_ItemPullTick):
     looseOnly=1 selects dropped heavy weapons even under Absorb mana hoard during urgent
     self-disarm, Bot_ItemPullTick keeps aiming/releasing with target!=NULL for high-value
     loose weapons (zeroing FIRE1/FIRE2 and throwing on matched), while still aborting
     ("aim-fight") for ordinary static map pickups when an enemy is visible.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile


def _parse_src():
    p = argparse.ArgumentParser(description="Standalone C unit tests for Candidate v150 fixes")
    p.add_argument("--source", type=Path, default=Path("/root/adjoin-mega-runs/v150-src"),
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
    combat_txt = (ai_dir / "jkBotCombat.inc").read_text()
    force_txt = (ai_dir / "jkBotForce.inc").read_text()
    rj_txt = (ai_dir / "jkBotRunJump.inc").read_text()

    # Source-level structural invariant: flat-ground fjCeilCapped must NEVER fire during RunJump!
    assert "if (!nav.forceJumpPending && !nav.runPhase && !nav.runHeld && !bot.forceJumpTrade && bot.now<bot.forceUntil)" in force_txt, (
        "Missing !nav.runPhase && !nav.runHeld guard on flat-ground fjCeilCapped in jkBotForce.inc"
    )
    # Source-level structural invariant: no Force-Speed-expiry freeze in jkBotRunJump.inc!
    assert "nav.runSpedAt+" not in rj_txt, "Stale Force-Speed-expiry freeze still present in jkBotRunJump.inc"

    extracted = "\n\n".join([
        extract_fn(core_txt, "static int Bot_ActuallyOnWaterSurface("),
        extract_fn(core_txt, "static flex_t Bot_Runway("),
        extract_fn(combat_txt, "static int Bot_HasHeavierGun("),
        extract_fn(combat_txt, "static int Bot_HighGroundAnchorMove("),
        extract_fn(combat_txt, "static int Bot_SelectWeapon("),
        extract_fn(core_txt, "static void Bot_EvalTacticsPolicy("),
        extract_fn(rj_txt, "static int RunJump_Flight("),
        extract_fn(rj_txt, "static int RunJump_LiftEx(") if "static int RunJump_LiftEx(" in rj_txt else "",
        extract_fn(rj_txt, "static int RunJump_Lift("),
        extract_fn(rj_txt, "static int RunJump_LandedOk(") if "static int RunJump_LandedOk(" in rj_txt else "",
        extract_fn(rj_txt, "static int RunJump_SafeStep("),
        extract_fn(rj_txt, "static int Bot_RunJumpMove("),
        extract_fn(force_txt, "static int Bot_ItemPullable("),
        extract_fn(force_txt, "static SithThing *Bot_PulledItem("),
        extract_fn(force_txt, "static void Bot_PullStill("),
        extract_fn(force_txt, "static int Bot_PullRunAt("),
        extract_fn(force_txt, "static void Bot_PullMove("),
        extract_fn(force_txt, "static void Bot_EndItemPull("),
        extract_fn(force_txt, "static int Bot_ItemPullBusy("),
        extract_fn(force_txt, "static void Bot_TryItemPull("),
        extract_fn(force_txt, "static int Bot_ItemPullTick("),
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
typedef struct { rdVector3 vel; flex_t mass, surfDrag, airDrag, staticDrag, maxVelocity; int flags; } SithPhysicsParams;
typedef struct { int flags; } SithItemParams;
typedef struct { flex_t range; } SithWeaponParams;
typedef struct SithThing SithThing;
typedef struct { int flags; int curPower; SithThing *pLocalPlayer; } SithPlayer;
typedef struct { int flags; flex_t health, maxThrust, extraSpeed, jumpSpeed; SithPlayer *pPlayer; } SithActorParams;
struct SithThing {
    uint32_t idx, guid;
    int type, flags, attach_flags;
    flex_t moveSize, collideSize;
    rdVector3 position;
    rdMatrix34 orient;
    SithSector *sector;
    SithSurface *attachedSurface;
    SithPhysicsParams physicsParams;
    SithActorParams actorParams;
    SithItemParams itemParams;
    SithWeaponParams weaponParams;
    /* test-only fields */
    int testKind;
    int testLoose;
    flex_t testValue;
    const char *testName;
};

typedef struct { SithThing aThings[16]; int numThingsLoaded; flex_t gravity; } SithWorld;
typedef struct { int kind; } BotPickupKind;
typedef struct { rdVector3 aim; } BotGunShot;
typedef struct { rdVector3 pos; SithSector *sector; int item; } BotNode;
typedef struct {
    int from, to, boost, walk, force, sped, dive, surf, jumpRank, speedRank;
    flex_t runway, speed, sprint, hold, flight;
    rdVector3 runDir;
} BotRunJump;

enum {
    SITH_THING_ITEM=6, SITH_THING_PLAYER=10
};
enum {
    SITH_TF_DEAD=2, SITH_TF_DISABLED=0x10, SITH_TF_DESTROYED=0x20
};
enum { SITH_ITEM_8=8 };
enum { SITH_ATTACH_SURFACE=1, SITH_ATTACH_THINGFACE=4 };
enum { SITH_SECTOR_UNDERWATER=2, SITH_SECTOR_USETHRUST=0x400, SITH_SECTOR_NOGRAVITY=0x800, SITH_SECTOR_FALLDEATH=0x1000 };
enum { SITH_PF_CROUCHING=0x20000, SITH_PF_ONWATERSURFACE=0x100000, SITH_PF_200000=0x200000 };
enum { SITH_SURFACE_WATER=4, SITH_SURFACE_VERYDEEPWATER=8, SITH_SURFACE_ICY=16, SITH_SURFACE_VERYICY=32 };
enum {
    BOT_ITEM_UNKNOWN=0, BOT_ITEM_HEALTH=1, BOT_ITEM_SHIELD=2, BOT_ITEM_WEAPON=3,
    BOT_ITEM_KEY=4, BOT_ITEM_FLAG=5, BOT_ITEM_TOOL=6
};
enum { BOT_OBJECTIVE_NONE=0, BOT_OBJECTIVE_RETURN=2 };
enum { BOT_ROUTE_WALK=0, BOT_ROUTE_RUNJUMP=8 };
enum {
    INPUT_FUNC_FORWARD=0, INPUT_FUNC_SLIDE=1, INPUT_FUNC_JUMP=2, INPUT_FUNC_DUCK=3,
    INPUT_FUNC_FAST=4, INPUT_FUNC_FIRE1=5, INPUT_FUNC_FIRE2=6, INPUT_FUNC_NEXTSKILL=7,
    INPUT_FUNC_FPULL=8, INPUT_FUNC_SELECT1=10, INPUT_FUNC_MAX=24
};
enum {
    SITHBIN_FISTS=1, SITHBIN_BRYARPISTOL=2, SITHBIN_STORMTROOPER_RIFLE=3,
    SITHBIN_THERMAL_DETONATOR=4, SITHBIN_TUSKEN_PROD=5, SITHBIN_REPEATER=6,
    SITHBIN_RAIL_DETONATOR=7, SITHBIN_SEQUENCER_CHARGE=8, SITHBIN_CONCUSSION_RIFLE=9,
    SITHBIN_LIGHTSABER=10,
    SITHBIN_FORCEMANA=14, SITHBIN_F_JUMP=21, SITHBIN_F_SPEED=22, SITHBIN_F_SEEING=23,
    SITHBIN_F_PULL=24, SITHBIN_F_ABSORB=28, SITHBIN_S_LIGHT=33
};

#define SITH_AF_IMMOBILE 0x40000u
#define JKPLAYER_NUM_INFOS 4
#define BOT_FOOT_HEIGHT 0.075f
#define BOT_DIAGONAL_GAIN 1.2206556f
#define BOT_DIAGONAL_ANGLE 0.6154797f
#define BOT_GRAVITY 4.0f
#define BOT_RUNJUMP_STEP 0.034f
#define BOT_NODES 16

static int g_bt_PULL_ON_MOVE = 1;
static int g_bt_ALWAYS_RUN = 1;
static int g_bt_HEAVY_HOLD = 1;
static int g_bt_JUMP_MARGIN = 1;
static flex_t g_bt_ITEM_PULL = 10.0f;
#define BT_ON(flag) (g_bt_##flag)
#define BT(name) (g_bt_##name)

static SithWorld g_world;
static SithPlayer jkPlayer_playerInfos[JKPLAYER_NUM_INFOS];
static unsigned jkPlayer_maxPlayers = 2;
static const char *bot_unsafeWhy = "";
static struct { struct { int mode, weapon; } policy; } companion;

static struct {
    const char *name;
    SithWorld *world;
    int life;
    int sabersOnly, forceEnabled, competitiveForce, fairPerception, elite;
    int forceBin, forceTarget, forceCancel;
    int goal, routeCount, routePos, routeMode, routeAim;
    int moveRun, moveBoost, strafeSide, targetSlot;
    int pullItem, pullPhase, pullItemLast;
    uint32_t pullItemGuid;
    rdVector3 pullItemPos;
    flex_t now, frameDt, physicsStep, forceStart, forceUntil, nextForce, nextPlan, nextRecovery, nextSelect;
    flex_t nextItemPull, pullPhaseUntil, pullItemLastUntil, disarmStealUntil, disarmedUntil;
    flex_t lastSawAnyEnemyAt, saberGuardUntil, saberCommitUntil, burstUntil, strafeUntil;
    flex_t muzzleBlockSince;
    int saberGuardActive, burstWeapon, muzzleBlockWeapon;
    rdVector3 saberGuardPos;
    flex_t axes[INPUT_FUNC_MAX];
    unsigned char keys[INPUT_FUNC_MAX];
    unsigned char previous[INPUT_FUNC_MAX];
    BotNode nodes[BOT_NODES];
    struct {
        int saberBlockDraws, itemPulls, itemCaught, pullCancels, heavySwitch, runWhy;
    } tele;
} bot;

static struct {
    int ctf, objective;
    int minePhase, thermalPhase, breakPhase;
    int runFrom, runTo, runPhase, runActive, runFlight, runSalvage, runAir, runLogged, runHeld, runCount, runWeaveSide, runUpgradedForce;
    flex_t runSeen, runUntil, runRelease, runHealth, waitUntil;
    flex_t combatJumpUntil, jumpUntil, waterExitUntil;
    int forceJumpPending, seekingSurface;
    BotRunJump runEdges[4];
} nav;

static struct { int life; } red;
static struct { int acts[8]; int loaded[8]; } redV2;
static int botTacticsV2ForceConserve = 0;
static int botMidairFireCommit = 1;
static int botTrapBaitBias = 1;
static int botForceSightUpkeep = 0;

/* Controllable test hooks */
static flex_t g_inv[64];
static int g_invActive[64];
static int g_invAvail[64];
static int g_hasWeapon[16];
static int g_curWeapon = SITHBIN_BRYARPISTOL;
static int g_incoming = 0;
static int g_splashThreat = 0;
static int g_lastTeacherSaberBlock = -1;
static int g_closeSaber = 0;
static int g_activeGrip = 0;
static int g_absorbDown = 0;
static int g_forceVictim = -1;
static int g_hasLOS = 1;
static int g_safeDirMask = 0xFF;
static int g_dryFloor = 1;
static int g_underwaterBelow = 0;
static int g_hgBlockLeft = 0, g_hgBlockRight = 0, g_hgBlockBack = 0;
static int g_rjFailCount = 0;
static char g_rjLastFail[64];
static int g_reqForceBin = -1;
static flex_t g_reqForceHold = 0.0f;

static SithSector g_drySec = {0, 1};
static SithSector g_wetSec = {SITH_SECTOR_UNDERWATER, 34};

static flex_t Bot_Min(flex_t a, flex_t b) { return a < b ? a : b; }
static flex_t Bot_Max(flex_t a, flex_t b) { return a > b ? a : b; }
static flex_t Bot_Clamp(flex_t v, flex_t a, flex_t b) { return Bot_Min(b, Bot_Max(a, v)); }
static rdVector3 Bot_Sub(rdVector3 a, rdVector3 b) { return (rdVector3){a.x-b.x, a.y-b.y, a.z-b.z}; }
static flex_t Bot_Dot(rdVector3 a, rdVector3 b) { return a.x*b.x + a.y*b.y + a.z*b.z; }
static flex_t Bot_Horizontal(rdVector3 a) { return sqrtf(a.x*a.x + a.y*a.y); }
static flex_t Bot_Len(rdVector3 a) { return sqrtf(a.x*a.x + a.y*a.y + a.z*a.z); }
static flex_t Bot_Distance(rdVector3 a, rdVector3 b) { return Bot_Len(Bot_Sub(a, b)); }
static flex_t Bot_Unit(void) { return 0.5f; }
static int Bot_ThingCount(void) { return g_world.numThingsLoaded; }

static SithSector *Bot_SectorAt(rdVector3 *p, SithSector *hint) {
    if (g_underwaterBelow && p->z < 0.0f) return &g_wetSec;
    return hint ? hint : &g_drySec;
}
static int Bot_SectorLethalTrap(SithThing *self, rdVector3 pos, SithSector *sec) {
    (void)self; (void)pos;
    return sec && (sec->flags & SITH_SECTOR_FALLDEATH);
}
static int Bot_FloorHit(rdVector3 p, SithSector *hint, flex_t depth, rdVector3 *flr, SithSector **outSec, SithSurface *req) {
    (void)depth; (void)req;
    if (!g_dryFloor) return 0;
    if (flr) *flr = (rdVector3){p.x, p.y, BOT_FOOT_HEIGHT};
    if (outSec) *outSec = hint ? hint : &g_drySec;
    return 1;
}
static int Bot_Floor(rdVector3 p, SithSector *hint, flex_t depth, rdVector3 *flr, SithSector **outSec) {
    return Bot_FloorHit(p, hint, depth, flr, outSec, NULL);
}
static flex_t sithInventory_GetInventory(SithThing *s, int bin) { (void)s; return (bin>=0 && bin<64) ? g_inv[bin] : 0.0f; }
static int sithInventory_IsInventoryActivated(SithThing *s, int bin) { (void)s; return (bin>=0 && bin<64) ? g_invActive[bin] : 0; }
static int sithInventory_IsInventoryAvailable(SithThing *s, int bin) { (void)s; return (bin>=0 && bin<64) ? g_invAvail[bin] : 0; }
static int sithInventory_GetCurrentWeapon(SithThing *s) { (void)s; return g_curWeapon; }
static int Bot_HasWeapon(SithThing *self, int bin) { (void)self; return (bin>=0 && bin<16) ? g_hasWeapon[bin] : 0; }
static int Bot_KineticEnemyAllowed(SithThing *self, int slot) {
    (void)self;
    return slot >= 0 && slot < JKPLAYER_NUM_INFOS && jkPlayer_playerInfos[slot].pLocalPlayer != NULL;
}
static int Bot_IncomingDeflectable(SithThing *self, rdVector3 *pos) { (void)self; if (pos) *pos=(rdVector3){2,0,0}; return g_incoming; }
static int Bot_EnemySplashThreat(SithThing *self, SithThing *t) { (void)self; (void)t; return g_splashThreat; }
static void Bot_LightningTrapDists(SithThing *self, SithThing *t, flex_t *a, flex_t *b) { (void)self; (void)t; *a=20.0f; *b=20.0f; }
static int Bot_TeacherPickup(SithThing *self, SithThing *t, flex_t d) { (void)self; (void)t; (void)d; return 0; }
static int Bot_CombatJumpRecoilGun(int w) { return w == SITHBIN_CONCUSSION_RIFLE || w == SITHBIN_RAIL_DETONATOR; }
static int Bot_AirRecoilSafe(SithThing *s) { (void)s; return 1; }
static int Bot_AbsorbDown(SithThing *s) { (void)s; return g_absorbDown; }
static int RedV2_HeadLoaded(int h) { return (h>=0 && h<8) ? redV2.loaded[h] : 0; }
static void RedV2_EvalCombat(SithThing *self, SithThing *target, flex_t dist, int life, int inc,
                             flex_t ad, flex_t ed, flex_t us, int tp, int tsa, int tfo, int tce,
                             int tsb, int tmf, int ttb, int tfs) {
    (void)self; (void)target; (void)dist; (void)life; (void)inc; (void)ad; (void)ed; (void)us;
    (void)tp; (void)tsa; (void)tfo; (void)tce; (void)tmf; (void)ttb; (void)tfs;
    g_lastTeacherSaberBlock = tsb;
}
static SithThing *Bot_ConcBeam(void) { return NULL; }
static int Bot_SaberAllyHazard(SithThing *self, SithThing *t) { (void)self; (void)t; return 0; }
static int Bot_CloseSaberOpportunity(SithThing *self, SithThing *t, flex_t d) { (void)self; (void)t; (void)d; return g_closeSaber; }
static int Bot_BowSafe(SithThing *self, SithThing *t, rdVector3 pos) { (void)self; (void)t; (void)pos; return 1; }
static BotGunShot Bot_ChooseGunShot(SithThing *self, SithThing *t, int w) { (void)self; (void)w; return (BotGunShot){t ? t->position : (rdVector3){0,0,0}}; }
static int Bot_GunSafe(SithThing *self, SithThing *t, const BotGunShot *s, flex_t m) { (void)self; (void)t; (void)s; (void)m; return 1; }
static void Bot_BrainWeapon(SithThing *self, int cur, int chosen, flex_t score, flex_t dist, int los, int air, const char *why) {
    (void)self; (void)cur; (void)chosen; (void)score; (void)dist; (void)los; (void)air; (void)why;
}
static int Bot_NearLethalDropDir(SithThing *self, rdVector3 pos, SithSector *hint, rdVector3 dir, flex_t r) {
    (void)self; (void)pos; (void)hint; (void)dir; (void)r;
    return 0;
}
static __attribute__((unused)) int Bot_SectorSafe(const SithSector *s) { return s != NULL; }
static __attribute__((unused)) int Bot_Clear(SithThing *self, SithSector *sec, rdVector3 from, rdVector3 to, flex_t r, int so) {
    (void)self; (void)sec; (void)from; (void)to; (void)r; (void)so; return 1;
}
static __attribute__((unused)) flex_t Bot_SafeForceJumpMinHold(void) { return 0.19f; }
static __attribute__((unused)) int Bot_RegJumpFailCount(int from, int to) { (void)from; (void)to; return 0; }
static __attribute__((unused)) int Bot_PlanUpgradedForceJump(SithThing *self, const BotNode *target, flex_t *dur, flex_t *hold) {
    (void)self; (void)target; (void)dur; (void)hold; return 0;
}
static __attribute__((unused)) int Bot_PlanUpgradedRunForceJump(SithThing *self, const BotRunJump *plan, const BotNode *origin, const BotNode *target, flex_t *hold) {
    (void)self; (void)plan; (void)origin; (void)target; (void)hold; return 0;
}
static int Bot_UnplannedCliffOrWaterDropEx(SithThing *self, rdVector3 pos, SithSector *hint,
                                           rdVector3 dir, flex_t dist, int allowDrop, flex_t maxDrop) {
    (void)self; (void)pos; (void)hint; (void)dist; (void)allowDrop; (void)maxDrop;
    if (g_hgBlockLeft && dir.x < -0.35f) return 1;
    if (g_hgBlockRight && dir.x > 0.35f) return 1;
    if (g_hgBlockBack && dir.y < -0.35f) return 1;
    return 0;
}
static int Bot_SafeDirection(SithThing *self, rdVector3 dir, int allowDrop, flex_t len, rdVector3 *blk) {
    (void)self; (void)allowDrop; (void)len; (void)blk;
    if (g_safeDirMask == 0) return 0;
    if (g_hgBlockLeft && dir.x < -0.35f) return 0;
    if (g_hgBlockRight && dir.x > 0.35f) return 0;
    if (g_hgBlockBack && dir.y < -0.35f) return 0;
    return 1;
}
static void Bot_ThrustAxes(SithThing *self, rdVector3 dir, int boost) {
    (void)boost;
    flex_t h = Bot_Horizontal(dir);
    if (h > 1e-4f) {
        bot.axes[INPUT_FUNC_FORWARD] = Bot_Clamp(Bot_Dot(dir, self->orient.lvec) / h, -1.0f, 1.0f);
        bot.axes[INPUT_FUNC_SLIDE] = Bot_Clamp(Bot_Dot(dir, self->orient.rvec) / h, -1.0f, 1.0f);
    }
}
static void Bot_Move(SithThing *self, rdVector3 dir, int allowDrop) {
    (void)allowDrop;
    Bot_ThrustAxes(self, dir, 0);
}
static flex_t Bot_Aim(SithThing *self, rdVector3 to, int pitch) {
    (void)self; (void)to; (void)pitch;
    return 2.0f;
}
static int Bot_WalkableSpan(const BotNode *a, const BotNode *b, int *drop, flex_t tol) {
    (void)a; (void)b; (void)tol;
    if (drop) *drop = 0;
    return 1;
}
static int Bot_NavDirectMove(SithThing *self, rdVector3 to, int allowDrop) {
    Bot_Move(self, Bot_Sub(to, self->position), allowDrop);
    return 1;
}
static int Bot_RunAllowed(SithThing *self, rdVector3 dir, int diag) {
    (void)self; (void)dir; (void)diag;
    return 1;
}
static int Bot_RunJumpRank(SithThing *self, int bin) { (void)self; return (int)g_inv[bin]; }
static flex_t RunJump_Boost(int rank) { return rank > 0 ? 0.5f + 0.5f * rank : 0.0f; }
static flex_t RunJump_Drag(SithThing *self) { return self->physicsParams.surfDrag > 0.1f ? self->physicsParams.surfDrag : 3.0f; }
static BotRunJump *Bot_RunJumpPlan(SithThing *self, int from, int to) {
    (void)self; (void)from; (void)to;
    return nav.runCount > 0 ? &nav.runEdges[0] : NULL;
}
static int RunJump_SurfMove(SithThing *self, BotRunJump *plan, BotNode *a, BotNode *b) {
    (void)self; (void)plan; (void)a; (void)b; return 1;
}
static void RunJump_Fail(SithThing *self, BotRunJump *plan, const char *why, flex_t cool) {
    (void)self; (void)plan; (void)cool;
    g_rjFailCount++;
    snprintf(g_rjLastFail, sizeof(g_rjLastFail), "%s", why ? why : "");
    nav.runPhase = 0; nav.runHeld = 0;
}
static flex_t Bot_ForceCost(SithThing *self, int bin) {
    (void)self;
    if (bin == SITHBIN_F_PULL) return 20.0f;
    if (bin == SITHBIN_F_JUMP) return 25.0f;
    if (bin == SITHBIN_F_SPEED) return 25.0f;
    return 20.0f;
}
static flex_t Bot_ForceRange(SithThing *self, int bin) { (void)self; (void)bin; return 2.5f; }
static int Bot_ForceReady(SithThing *self, int bin, flex_t cost) {
    (void)self;
    return g_inv[bin] > 0.0f && g_inv[SITHBIN_FORCEMANA] >= cost;
}
static int Bot_RequestForce(SithThing *self, int bin, flex_t hold, int slot) {
    (void)self; (void)slot;
    g_reqForceBin = bin; g_reqForceHold = hold;
    bot.forceBin = bin; bot.forceStart = bot.now; bot.forceUntil = bot.now + hold;
    return 1;
}
static int Bot_PowerKey(int bin) { return bin == SITHBIN_F_PULL ? INPUT_FUNC_FPULL : -1; }
static int Bot_ForceVictim(int bin, int *out) { (void)bin; if (g_forceVictim >= 0) { *out = g_forceVictim; return 1; } return 0; }
static int Bot_ActiveCompetitiveGrip(SithThing *self) { (void)self; return g_activeGrip; }
static int sithCollision_HasLOS(SithThing *a, SithThing *b, int flags) { (void)a; (void)b; (void)flags; return g_hasLOS; }
static BotPickupKind Bot_PickupType(SithThing *it) { return (BotPickupKind){it->testKind}; }
static int Bot_LooseWeapon(SithThing *it) { return it && it->testLoose; }
static flex_t Bot_LooseValue(SithThing *self, SithThing *it) { (void)self; return it ? it->testValue : 0.0f; }
static flex_t Bot_ItemValue(SithThing *self, int idx) { (void)self; return g_world.aThings[idx].testValue; }
static const char *Bot_ItemName(SithThing *it) { return (it && it->testName) ? it->testName : "item"; }

static void ResetAll(SithThing *self, SithPlayer *pl)
{
    memset(&g_world, 0, sizeof(g_world));
    memset(jkPlayer_playerInfos, 0, sizeof(jkPlayer_playerInfos));
    memset(&companion, 0, sizeof(companion));
    memset(&bot, 0, sizeof(bot));
    memset(&nav, 0, sizeof(nav));
    memset(&red, 0, sizeof(red));
    memset(&redV2, 0, sizeof(redV2));
    memset(g_inv, 0, sizeof(g_inv));
    memset(g_invActive, 0, sizeof(g_invActive));
    memset(g_invAvail, 0, sizeof(g_invAvail));
    memset(g_hasWeapon, 0, sizeof(g_hasWeapon));
    memset(self, 0, sizeof(*self));
    memset(pl, 0, sizeof(*pl));
    g_world.gravity = BOT_GRAVITY;
    bot.name = "Bot_Test";
    bot.world = &g_world;
    bot.forceBin = -1;
    bot.forceTarget = -1;
    bot.targetSlot = -1;
    bot.now = 20.0f;
    bot.frameDt = 1.0f / 30.0f;
    bot.physicsStep = 1.0f / 150.0f;
    bot.strafeSide = 1;
    bot.forceEnabled = 1;
    bot.competitiveForce = 1;
    bot.elite = 1;
    g_bt_PULL_ON_MOVE = 1;
    g_bt_ALWAYS_RUN = 1;
    g_bt_HEAVY_HOLD = 1;
    g_bt_JUMP_MARGIN = 1;
    g_bt_ITEM_PULL = 10.0f;
    g_curWeapon = SITHBIN_BRYARPISTOL;
    g_incoming = g_splashThreat = g_closeSaber = g_activeGrip = g_absorbDown = 0;
    g_lastTeacherSaberBlock = -1;
    g_forceVictim = -1;
    g_hasLOS = 1;
    g_safeDirMask = 0xFF;
    g_dryFloor = 1;
    g_underwaterBelow = 0;
    g_hgBlockLeft = g_hgBlockRight = g_hgBlockBack = 0;
    g_rjFailCount = 0; g_rjLastFail[0] = 0;
    g_reqForceBin = -1; g_reqForceHold = 0.0f;
    self->type = SITH_THING_PLAYER;
    self->attach_flags = SITH_ATTACH_SURFACE;
    self->moveSize = 0.065f;
    self->collideSize = 0.065f;
    self->position = (rdVector3){0.0f, 0.0f, BOT_FOOT_HEIGHT};
    self->orient.lvec = (rdVector3){1.0f, 0.0f, 0.0f};
    self->orient.rvec = (rdVector3){0.0f, -1.0f, 0.0f};
    self->orient.uvec = (rdVector3){0.0f, 0.0f, 1.0f};
    self->sector = &g_drySec;
    self->physicsParams.surfDrag = 3.0f;
    self->physicsParams.airDrag = 0.5f;
    self->physicsParams.mass = 2.5f;
    self->actorParams.health = 100.0f;
    self->actorParams.maxThrust = 2.0f;
    self->actorParams.jumpSpeed = 1.5f;
    self->actorParams.pPlayer = pl;
    jkPlayer_playerInfos[0].flags = 1;
    jkPlayer_playerInfos[0].pLocalPlayer = self;
}
'''

    tests_main = r'''
static void test_fix1_heavy_gun_saber_guard_gate(void)
{
    SithThing self, enemy;
    SithPlayer pl;
    const int heavyGuns[4] = {
        SITHBIN_CONCUSSION_RIFLE, SITHBIN_RAIL_DETONATOR,
        SITHBIN_TUSKEN_PROD, SITHBIN_REPEATER
    };

    /* 1a. Each of the 4 loaded heavy guns MUST hard-block BOT_SABER_GUARD even
           when RED_TACTICS_V3 Head 4 is loaded and asserts redV2.acts[4]=1 at low HP! */
    for (int i = 0; i < 4; i++) {
        ResetAll(&self, &pl);
        memset(&enemy, 0, sizeof(enemy));
        jkPlayer_playerInfos[1] = (SithPlayer){ .flags = 1, .pLocalPlayer = &enemy };
        bot.targetSlot = 1;
        g_curWeapon = heavyGuns[i];
        g_hasWeapon[SITHBIN_LIGHTSABER] = 1;
        g_hasWeapon[heavyGuns[i]] = 1;
        g_incoming = 3;
        self.actorParams.health = 35.0f;
        redV2.loaded[4] = 1;
        redV2.acts[4] = 1;
        bot.saberGuardUntil = bot.now + 0.50f; /* stale guard timer MUST be cleared! */
        bot.saberGuardActive = 1;

        assert(Bot_HasHeavierGun(&self) == 1);
        int inc = 0; rdVector3 tp = {0,0,0};
        Bot_EvalTacticsPolicy(&self, &enemy, 3.0f, heavyGuns[i], &inc, &tp);
        assert(bot.saberGuardActive == 0);
        assert(bot.saberGuardUntil == 0.0f);
        assert(bot.tele.saberBlockDraws == 0);
        assert(g_lastTeacherSaberBlock == 0);

        /* Bot_SelectWeapon must also refuse saberGuardUntil override while holding heavy gun */
        bot.saberGuardUntil = bot.now + 0.50f;
        memset(bot.keys, 0, sizeof(bot.keys));
        Bot_SelectWeapon(&self, 3.0f);
        assert(bot.keys[INPUT_FUNC_SELECT1 + SITHBIN_LIGHTSABER - 1] == 0);
    }

    /* 1b. Holding ONLY Bryar / ST-Rifle (no heavy guns): defensive saber-guard works! */
    ResetAll(&self, &pl);
    memset(&enemy, 0, sizeof(enemy));
    jkPlayer_playerInfos[1] = (SithPlayer){ .flags = 1, .pLocalPlayer = &enemy };
    bot.targetSlot = 1;
    g_curWeapon = SITHBIN_STORMTROOPER_RIFLE;
    g_hasWeapon[SITHBIN_LIGHTSABER] = 1;
    g_hasWeapon[SITHBIN_BRYARPISTOL] = 1;
    g_hasWeapon[SITHBIN_STORMTROOPER_RIFLE] = 1;
    g_incoming = 2;
    self.actorParams.health = 80.0f;
    redV2.loaded[4] = 1;
    redV2.acts[4] = 1;
    assert(Bot_HasHeavierGun(&self) == 0);
    Bot_EvalTacticsPolicy(&self, &enemy, 3.0f, SITHBIN_STORMTROOPER_RIFLE, NULL, NULL);
    assert(bot.saberGuardActive == 1);
    assert(bot.saberGuardUntil > bot.now);
    assert(bot.tele.saberBlockDraws == 1);
    assert(g_lastTeacherSaberBlock == 1);
    memset(bot.keys, 0, sizeof(bot.keys));
    Bot_SelectWeapon(&self, 3.0f);
    assert(bot.keys[INPUT_FUNC_SELECT1 + SITHBIN_LIGHTSABER - 1] == 1);

    /* 1c. Close offensive saber & Super-Grip <0.55u execution remain untouched even with heavy guns! */
    ResetAll(&self, &pl);
    memset(&enemy, 0, sizeof(enemy));
    jkPlayer_playerInfos[1] = (SithPlayer){ .flags = 1, .pLocalPlayer = &enemy };
    bot.targetSlot = 1;
    g_curWeapon = SITHBIN_REPEATER;
    g_hasWeapon[SITHBIN_LIGHTSABER] = 1;
    g_hasWeapon[SITHBIN_REPEATER] = 1;
    g_closeSaber = 1;
    memset(bot.keys, 0, sizeof(bot.keys));
    Bot_SelectWeapon(&self, 0.45f);
    assert(bot.keys[INPUT_FUNC_SELECT1 + SITHBIN_LIGHTSABER - 1] == 1);

    /* Super-Grip <0.55u executes with Saber even while holding Concussion Rifle! */
    ResetAll(&self, &pl);
    memset(&enemy, 0, sizeof(enemy));
    jkPlayer_playerInfos[1] = (SithPlayer){ .flags = 1, .pLocalPlayer = &enemy };
    bot.targetSlot = 1;
    g_curWeapon = SITHBIN_CONCUSSION_RIFLE;
    g_hasWeapon[SITHBIN_LIGHTSABER] = 1;
    g_hasWeapon[SITHBIN_CONCUSSION_RIFLE] = 1;
    g_activeGrip = 1;
    memset(bot.keys, 0, sizeof(bot.keys));
    Bot_SelectWeapon(&self, 0.45f);
    assert(bot.keys[INPUT_FUNC_SELECT1 + SITHBIN_LIGHTSABER - 1] == 1);

    printf("[PASS] Fix 1: Heavy-gun saber-guard gate (Conc/Rail/Bow/Repeater + V3 Head 4 + SelectWeapon)\n");
}

static void test_fix2_rolling_runjump_and_high_ledge_alcove(void)
{
    SithThing self;
    SithPlayer pl;
    ResetAll(&self, &pl);

    /* 2a. High-ledge alcove geometry: dz = 1.00, dist = 2.18, airDrag = 0.5, jumpRank = 4 (max hold 1.38).
           Underpowered boost=0 (v=1.85, thrust=4.5) reaches ~2.00u (which v149's 0.22u tolerance
           erroneously accepted and slammed below the lip!) — v150's shortTol=0.06 MUST reject it,
           while diagonal boost=1 (v=2.01, thrust=4.5*DIAG, reach ~2.20u) MUST solve cleanly! */
    int force = 0; flex_t hold = 0, secs = 0;
    flex_t tNoBoost = self.actorParams.maxThrust + RunJump_Boost(4);
    flex_t tBoost = tNoBoost * BOT_DIAGONAL_GAIN;
    int okNoBoost = RunJump_Lift(&self, 1.85f, tNoBoost, 2.18f, 1.00f, 4, &force, &hold, &secs);
    assert(okNoBoost == 0);

    int okBoost = RunJump_Lift(&self, 2.01f, tBoost, 2.18f, 1.00f, 4, &force, &hold, &secs);
    assert(okBoost == 1);
    assert(force == 1);
    assert(hold >= 1.25f && hold <= 1.38f);

    /* 2b. Rolling entry with active Force Speed + max-hold jump:
           NO Force-Speed-expiry freeze, NO dead-stop vel<=0.05 brake! */
    ResetAll(&self, &pl);
    g_inv[SITHBIN_F_JUMP] = 4.0f;
    g_inv[SITHBIN_F_SPEED] = 4.0f;
    g_inv[SITHBIN_FORCEMANA] = 200.0f;
    self.actorParams.extraSpeed = RunJump_Boost(4); /* Force Speed ALREADY active! */
    self.position = (rdVector3){-0.45f, 0.0f, BOT_FOOT_HEIGHT};
    self.physicsParams.vel = (rdVector3){1.65f, 0.0f, 0.0f}; /* already rolling fast! */

    bot.nodes[0] = (BotNode){ .pos = {0.0f, 0.0f, BOT_FOOT_HEIGHT}, .sector = &g_drySec, .item = -1 };
    bot.nodes[1] = (BotNode){ .pos = {2.28f, 0.0f, BOT_FOOT_HEIGHT + 1.00f}, .sector = &g_drySec, .item = -1 };
    nav.runCount = 1;
    nav.runEdges[0] = (BotRunJump){
        .from = 0, .to = 1, .boost = 0, .walk = 0, .force = 1, .sped = 1,
        .jumpRank = 4, .speedRank = 4,
        .runway = 0.70f, .speed = 2.01f, .sprint = 0.45f, .hold = 1.38f, .flight = 1.15f,
        .runDir = {1.0f, 0.0f, 0.0f}
    };

    assert(Bot_RunJumpMove(&self, 0, 1) == 1);
    /* Must transition IMMEDIATELY to Phase 1 without waiting for Speed to expire or braking to 0! */
    assert(nav.runPhase == 1);
    assert(nav.runHeld == 1);
    assert(g_reqForceBin == SITHBIN_F_JUMP);
    assert(g_rjFailCount == 0);

    /* 2c. Launch tick (!grounded with vel.z >= 1.2 after releasing Force Jump):
           MUST advance to Phase 2 flight, NEVER abort as "knocked-off"! */
    bot.now += 1.40f;
    nav.runSeen = bot.now - 0.03f; /* normal tick cadence up to release */
    bot.forceBin = -1; /* Force Jump just released */
    self.attach_flags = 0;
    self.physicsParams.vel = (rdVector3){2.05f, 0.0f, 3.85f};
    self.position = (rdVector3){0.05f, 0.0f, BOT_FOOT_HEIGHT + 0.12f};
    assert(Bot_RunJumpMove(&self, 0, 1) == 1);
    assert(nav.runPhase == 2);
    assert(nav.runAir == 1);
    assert(g_rjFailCount == 0);

    printf("[PASS] Fix 2: Rolling RunJump (no speed-wait, no dead-stop, high-ledge boost=1, clean launch)\n");
}

static void test_fix3_water_surface_flag_and_hg_anchor_no_freeze(void)
{
    SithThing self, enemy;
    SithPlayer pl;
    SithSurface drySurf = {0, &g_drySec};
    SithSurface waterSurf = {SITH_SURFACE_WATER, &g_drySec};

    /* 3a. Stuck SITH_PF_ONWATERSURFACE (0x100000) after water death on dry land:
           Bot_ActuallyOnWaterSurface MUST return 0, and Bot_Runway MUST allow full sprint! */
    ResetAll(&self, &pl);
    self.physicsParams.flags |= SITH_PF_ONWATERSURFACE;
    self.attachedSurface = &drySurf;
    self.sector = &g_drySec;
    assert(Bot_ActuallyOnWaterSurface(&self) == 0);
    assert(Bot_Runway(&self, 1, 0) > 0.35f);

    /* Also when unattached briefly (attach_flags==0) above dry floor */
    self.attach_flags = 0;
    self.attachedSurface = NULL;
    g_dryFloor = 1;
    assert(Bot_ActuallyOnWaterSurface(&self) == 0);

    /* 3b. Real water surface (attached to SITH_SURFACE_WATER, or underwater sector,
           or unattached hovering over deep water): Bot_ActuallyOnWaterSurface MUST return 1! */
    ResetAll(&self, &pl);
    self.physicsParams.flags |= SITH_PF_ONWATERSURFACE;
    self.attachedSurface = &waterSurf;
    assert(Bot_ActuallyOnWaterSurface(&self) == 1);
    assert(Bot_Runway(&self, 1, 0) == 0.0f);

    self.attachedSurface = NULL;
    self.attach_flags = 0;
    g_dryFloor = 0;
    g_underwaterBelow = 1;
    assert(Bot_ActuallyOnWaterSurface(&self) == 1);

    self.sector = &g_wetSec;
    assert(Bot_ActuallyOnWaterSurface(&self) == 1);

    /* 3c. Bot_HighGroundAnchorMove NEVER returns 1 with zero movement!
           When both left & right lip strafes are blocked, it steps inward away from lip;
           when boxed in on all probes, it returns 0 so active combat movement takes over! */
    ResetAll(&self, &pl);
    memset(&enemy, 0, sizeof(enemy));
    self.position = (rdVector3){0.0f, 0.0f, BOT_FOOT_HEIGHT};
    enemy.position = (rdVector3){0.0f, 3.0f, BOT_FOOT_HEIGHT - 0.70f}; /* enemy along +Y -> left=-X, right=+X, back=-Y */
    g_hgBlockLeft = 1;
    g_hgBlockRight = 1;
    g_hgBlockBack = 0;
    rdVector3 mv = {0, 0, 0};
    assert(Bot_HighGroundAnchorMove(&self, &enemy, &mv) == 1);
    assert(Bot_Horizontal(mv) > 0.05f);
    assert(mv.y < -0.5f); /* stepped inward away from the drop lip! */

    /* Now block back too -> MUST return 0, NEVER 1 with {0,0,0}! */
    g_hgBlockBack = 1;
    mv = (rdVector3){0, 0, 0};
    assert(Bot_HighGroundAnchorMove(&self, &enemy, &mv) == 0);

    printf("[PASS] Fix 3: Bot_ActuallyOnWaterSurface dry-land immunity & hgAnchor zero-freeze fix\n");
}

static void test_fix4_mid_combat_disarm_weapon_pull(void)
{
    SithThing self, enemy;
    SithPlayer pl;
    ResetAll(&self, &pl);
    memset(&enemy, 0, sizeof(enemy));
    enemy.type = SITH_THING_PLAYER;
    enemy.position = (rdVector3){3.0f, 0.0f, BOT_FOOT_HEIGHT};

    /* Setup: bot was just disarmed of Concussion Rifle, low mana (35 < 240 Absorb hoard),
       two items in LOS within 2.5u:
         [0] static map shield cell (value=25, loose=0)
         [1] dropped loose Concussion Rifle (value=30, loose=1) */
    g_inv[SITHBIN_F_PULL] = 4.0f;
    g_inv[SITHBIN_FORCEMANA] = 35.0f;
    g_absorbDown = 1;
    bot.disarmedUntil = bot.now + 3.5f;
    g_world.numThingsLoaded = 2;
    g_world.aThings[0] = (SithThing){
        .idx = 0, .guid = 101, .type = SITH_THING_ITEM, .sector = &g_drySec,
        .position = {1.2f, 0.2f, BOT_FOOT_HEIGHT},
        .testKind = BOT_ITEM_SHIELD, .testLoose = 0, .testValue = 25.0f, .testName = "+shields"
    };
    g_world.aThings[1] = (SithThing){
        .idx = 1, .guid = 202, .type = SITH_THING_ITEM, .sector = &g_drySec,
        .position = {1.5f, 0.0f, BOT_FOOT_HEIGHT},
        .testKind = BOT_ITEM_WEAPON, .testLoose = 1, .testValue = 30.0f, .testName = "+fpconcrifle"
    };

    /* 4a. Mid-combat Bot_TryItemPull(self, 1) selects ONLY the dropped loose weapon,
           bypassing Absorb 240-mana hoard & jump reserve under urgentDisarm! */
    Bot_TryItemPull(&self, 1);
    assert(bot.pullItem == 2);
    assert(bot.pullPhase == 1);

    /* 4b. Bot_ItemPullTick with target != NULL does NOT abort "aim-fight",
           clears FIRE1/FIRE2, and begins holding Force Pull (phase 2)! */
    bot.keys[INPUT_FUNC_FIRE1] = 1;
    bot.keys[INPUT_FUNC_FIRE2] = 1;
    assert(Bot_ItemPullTick(&self, &enemy) == 1);
    assert(bot.pullPhase == 2);
    assert(bot.forceBin == SITHBIN_F_PULL);
    assert(bot.keys[INPUT_FUNC_FIRE1] == 0 && bot.keys[INPUT_FUNC_FIRE2] == 0);

    /* 4c. Once item is marked in Force Pull cone during combat, release immediately
           to yank it into hands (phase 3, tele.itemPulls == 1)! */
    g_forceVictim = 1; /* thing index 1 == bot.pullItem - 1 */
    Bot_ItemPullTick(&self, &enemy);
    assert(bot.pullPhase == 3);
    assert(bot.forceBin == -1);
    assert(bot.tele.itemPulls == 1);

    /* 4d. Ordinary static map pickup MUST STILL abort ("aim-fight") when target != NULL! */
    ResetAll(&self, &pl);
    g_inv[SITHBIN_F_PULL] = 4.0f;
    g_inv[SITHBIN_FORCEMANA] = 250.0f;
    g_world.numThingsLoaded = 1;
    g_world.aThings[0] = (SithThing){
        .idx = 0, .guid = 101, .type = SITH_THING_ITEM, .sector = &g_drySec,
        .position = {1.4f, 0.0f, BOT_FOOT_HEIGHT},
        .testKind = BOT_ITEM_SHIELD, .testLoose = 0, .testValue = 25.0f, .testName = "+shields"
    };
    Bot_TryItemPull(&self, 0);
    assert(bot.pullItem == 1 && bot.pullPhase == 1);
    assert(Bot_ItemPullTick(&self, &enemy) == 0);
    assert(bot.pullItem == 0);
    assert(bot.pullPhase == 0);

    printf("[PASS] Fix 4: Mid-combat Force-Pull disarm weapon recovery (and static pickup combat abort)\n");
}

int main(void)
{
    test_fix1_heavy_gun_saber_guard_gate();
    test_fix2_rolling_runjump_and_high_ledge_alcove();
    test_fix3_water_surface_flag_and_hg_anchor_no_freeze();
    test_fix4_mid_combat_disarm_weapon_pull();
    printf("All v150 standalone C unit tests PASSED!\n");
    return 0;
}
'''

    with tempfile.TemporaryDirectory(prefix="v150-unit-") as tmp:
        c_path = Path(tmp) / "test_v150_units.c"
        bin_path = Path(tmp) / "test_v150_units"
        c_path.write_text(harness + "\n" + extracted + "\n" + tests_main)
        subprocess.run(
            ["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             str(c_path), "-lm", "-o", str(bin_path)],
            check=True,
        )
        res = subprocess.run([str(bin_path)], check=True, capture_output=True, text=True)
        print(f"[{ai_dir}]\n{res.stdout.strip()}")


if __name__ == "__main__":
    build_and_run(_parse_src())
