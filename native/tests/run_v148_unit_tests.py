#!/usr/bin/env python3
"""Standalone C unit test suite for all 6 Candidate v148 modules compiled with -Wall -Wextra -Werror.

Extracts the exact production functions from /root/adjoin-mega-runs/v148-src/src/AI/
(jkBotLoadout.h, jkBotForce.inc, jkBotNavigation.inc, jkBotCombat.inc, jkBotOrdnance.inc)
and tests every requirement & edge case under a deterministic C stub harness.
"""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

def _parse_src():
    p = argparse.ArgumentParser(description="Standalone C unit tests for Candidate v148 modules")
    p.add_argument("--source", type=Path, default=Path("/root/adjoin-mega-runs/v148-src"),
                   help="OpenJKDF2 source tree containing src/AI/")
    args, _ = p.parse_known_args()
    return args.source.resolve() / "src/AI"

SRC = _parse_src()
_TMP_DIR = tempfile.TemporaryDirectory(prefix="v148-unit-")
OUT_DIR = Path(_TMP_DIR.name)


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


def build_and_run():
    force_txt = (SRC / "jkBotForce.inc").read_text()
    nav_txt = (SRC / "jkBotNavigation.inc").read_text()
    combat_txt = (SRC / "jkBotCombat.inc").read_text()
    ord_txt = (SRC / "jkBotOrdnance.inc").read_text()

    extracted = "\n\n".join([
        extract_fn(force_txt, "static int Bot_WorldThrowableDebrisCount("),
        extract_fn(force_txt, "static int Bot_ForceThrowCheck("),
        extract_fn(nav_txt, "static int Bot_ItemCollectible("),
        extract_fn(nav_txt, "static int Bot_PickupNeedsContact("),
        extract_fn(nav_txt, "static int Bot_WoundedEnemyNearItem("),
        extract_fn(nav_txt, "static int Bot_SkipFullHpHealthNode("),
        extract_fn(nav_txt, "static int Bot_SpawnOverwatchNode("),
        extract_fn(combat_txt, "static flex_t Bot_SaberBlockConeDot("),
        extract_fn(combat_txt, "static int Bot_EnemySaberGuarding("),
        extract_fn(combat_txt, "static void Bot_SaberSwingYawAccel("),
        extract_fn(combat_txt, "static int Bot_HighGroundAnchorActive("),
        extract_fn(combat_txt, "static int Bot_HighGroundAnchorMove("),
        extract_fn(combat_txt, "static int Bot_CombatCrouchPeek("),
        extract_fn(combat_txt, "static int Bot_CombatDuckDodge("),
        extract_fn(combat_txt, "static int Bot_SaberHeavy("),
        extract_fn(ord_txt, "static int Bot_ChokeMineSpot("),
    ])

    harness = r'''
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "AI/jkBotLoadout.h"

typedef float flex_t;
typedef struct { flex_t x, y, z; } rdVector3;
typedef struct { rdVector3 rvec, lvec, uvec, scale; } rdMatrix34;
typedef struct { int flags; uint32_t id; } SithSector;
typedef struct { rdVector3 pos; } SithPathFrame;
typedef struct { int loadedFrames; SithPathFrame *aFrames; int flags; } SithTrackParams;
typedef struct { flex_t range, damage; int damageType; } SithExplosionParams;
typedef struct SithThing SithThing;
typedef struct { flex_t damage, range; int flags, damageType; SithThing *pExplosionTemplate; SithThing *fleshHitTemplate; } SithWeaponParams;
typedef struct { int flags; flex_t secRespawnInterval; } SithItemParams;
typedef struct { rdVector3 vel; flex_t mass, surfDrag, airDrag, staticDrag, maxVelocity; int flags; } SithPhysicsParams;
typedef struct { int majorMode; } SithPuppet;
typedef struct { int flags; uint32_t playerNetId, teamNum, respawnMask; SithThing *pLocalPlayer; SithSector *pInSector; rdMatrix34 orient; } SithPlayer;
typedef struct { int flags; flex_t health, fov, chance, maxThrust, extraSpeed; rdVector3 headPYR; SithPlayer *pPlayer; } SithActorParams;
struct SithThing {
    uint32_t idx, guid, signature, parentSignature;
    int type, flags, jkFlags, moveType, collide, attach_flags;
    flex_t moveSize, collideSize, treeSize;
    rdVector3 position;
    rdMatrix34 orient;
    SithSector *sector;
    SithThing *pParent, *attachedThing;
    SithPhysicsParams physicsParams;
    SithActorParams actorParams;
    SithItemParams itemParams;
    SithWeaponParams weaponParams;
    SithExplosionParams explosionParams;
    SithTrackParams trackParams;
    SithPuppet *puppet;
    int testKind;
    int testBin;
};
typedef struct { int kind, bin, ammo; flex_t cap; } BotPickupKind;
typedef struct { rdVector3 aim; flex_t blast, radius, flight, muzzleRight; SithThing *beam; int floorAim, surfaceSplash; } BotGunShot;
typedef struct { rdVector3 pos; SithSector *sector; int item; flex_t avoidUntil; } BotNode;
typedef struct { int thing, node[2]; } BotLift;
typedef struct { rdVector3 pos; SithSector *sector; int index, team; } BotSpawnPoint;

enum {
    SITH_THING_FREE=0, SITH_THING_ACTOR=2, SITH_THING_WEAPON=3, SITH_THING_DEBRIS=4,
    SITH_THING_ITEM=5, SITH_THING_EXPLOSION=6, SITH_THING_COG=7, SITH_THING_PLAYER=10
};
enum { SITH_MT_NONE=0, SITH_MT_PHYSICS=1, SITH_MT_PATH=2 };
enum { SITH_COLLIDE_NONE=0, SITH_COLLIDE_SPHERE=1, SITH_COLLIDE_FACE=3 };
enum { SITH_TF_DEAD=0x200, SITH_TF_DISABLED=0x80000, SITH_TF_DESTROYED=0x200000, SITH_TF_CAPTURED=0x400 };
enum { SITH_AF_INVISIBLE=0x1000, SITH_AF_BLIND=0x800, SITH_AF_BLEEDS=0x2000 };
enum { SITH_ATTACH_SURFACE=1, SITH_ATTACH_THING=2, SITH_ATTACH_THINGFACE=4 };
enum { SITH_SECTOR_UNDERWATER=2, SITH_SECTOR_FALLDEATH=0x1000, SITH_SECTOR_USETHRUST=0x400, SITH_SECTOR_NOGRAVITY=0x800 };
enum { SITH_PF_ONWATERSURFACE=0x100000, SITH_PF_CROUCHING=0x20000 };
enum {
    SITHBIN_FISTS=1, SITHBIN_BRYARPISTOL=2, SITHBIN_STORMTROOPER_RIFLE=3, SITHBIN_TUSKEN_PROD=5,
    SITHBIN_REPEATER=6, SITHBIN_RAIL_DETONATOR=7, SITHBIN_SEQUENCER_CHARGE=8,
    SITHBIN_CONCUSSION_RIFLE=9, SITHBIN_LIGHTSABER=10, SITHBIN_ENERGY=11, SITHBIN_POWER=12,
    SITHBIN_RAILCHARGES=15, SITHBIN_F_JUMP=21, SITHBIN_F_SEEING=23, SITHBIN_F_THROW=30,
    SITHBIN_SHIELDS=60
};
enum { BOT_ITEM_UNKNOWN=0, BOT_ITEM_WEAPON, BOT_ITEM_AMMO, BOT_ITEM_BACTA, BOT_ITEM_HEALTH,
       BOT_ITEM_SHIELD, BOT_ITEM_MANA, BOT_ITEM_DAMAGE, BOT_ITEM_LIGHT, BOT_ITEM_DARK,
       BOT_ITEM_REVIVE, BOT_ITEM_PACK, BOT_ITEM_KEY, BOT_ITEM_SUPERSHIELD, BOT_ITEM_FLAG, BOT_ITEM_TOOL };
enum { BOT_OBJECTIVE_NONE=0, BOT_OBJECTIVE_RETURN=3 };
enum { CP_NONE=0, CP_RESOURCE=1, CP_RECOVER=2 };
enum { MULTIMODEFLAG_TEAMS=0x100, MULTIMODEFLAG_NO_FRIENDLY_FIRE=2 };
enum { BOT_ROUTE_WALK=0, BOT_ROUTE_LIFT=6 };
enum { INPUT_FUNC_TURN=0, INPUT_FUNC_JUMP=1, INPUT_FUNC_DUCK=2, INPUT_FUNC_FAST=3, INPUT_FUNC_MAX=16 };
#define SITH_AF_IMMOBILE 0x40000u
#define BOT_AF_SABER_AUTOBLOCK 0x2000u
#define BOT_DEG 57.295779513f
#define BOT_NODES 64
#define JKPLAYER_NUM_INFOS 32
#define BT(x) (400.0f)

typedef struct TestWorld { SithThing *aThings; int numThings, numThingsLoaded; } TestWorld;
static struct { SithThing aThings[64]; int numThings, numThingsLoaded; } g_world;
static TestWorld g_world_view;
static SithPlayer jkPlayer_playerInfos[JKPLAYER_NUM_INFOS];
static unsigned jkPlayer_maxPlayers = 4;
static int sithNet_MultiModeFlags = 0;
static flex_t sithTime_g_secGameTime = 10.0f;
static flex_t sithWeapon_fireWait = -1.0f;

static struct {
    int elite, sabersOnly, routeAim, routeMode, strafeSide, saberSwingHeavy, saberSwingDir, saberSwingSnapped, forceBin;
    flex_t now, frameDt, strafeUntil, rawTurn, saberSwingAt, saberSnapNext, peekDuckUntil, duckDodgeUntil, nextDuckDodge;
    flex_t fragOverwatchUntil;
    flex_t axes[INPUT_FUNC_MAX];
    unsigned char keys[INPUT_FUNC_MAX];
    flex_t seenSlotAt[JKPLAYER_NUM_INFOS];
    rdVector3 seenSlotPos[JKPLAYER_NUM_INFOS];
    int nNodes;
    BotNode nodes[BOT_NODES];
    TestWorld *world;
    struct { int saberHeavySnaps, cbtPeeks, cbtDucks; } tele;
} bot;

static struct {
    int ctf, objective, liftCount, liftForNode[BOT_NODES], spawnCount, mineChokeIsSpawn, liftStep, forceJumpPending;
    flex_t jumpUntil, combatJumpUntil, liftWaitAt, mineClearUntil;
    uint32_t itemGuid[BOT_NODES];
    BotLift lifts[8];
    BotSpawnPoint spawns[32];
} nav;

static struct { struct { int mode; } policy; } companion;

static flex_t g_inv[64];
static int g_invActive[64];
static int g_curWeapon = SITHBIN_LIGHTSABER;
static int g_starved = 0;
static int g_gunSafe = 1;
static int g_hasLos = 1;
static int g_clearWall = 0; /* 1=block debris->victim ray, 2=block crouchEye ray, 3=block all except standEye */
static flex_t g_dropAhead = 0.0f; /* simulated drop floor delta for forward probes */
static flex_t g_leftDrop = 0.0f;  /* simulated drop for +tang */
static flex_t g_rightDrop = 0.0f; /* simulated drop for -tang */
static int g_nearLethal = 0;

static flex_t Bot_Min(flex_t a, flex_t b) { return a<b ? a : b; }
static flex_t Bot_Max(flex_t a, flex_t b) { return a>b ? a : b; }
static flex_t Bot_Clamp(flex_t v, flex_t a, flex_t b) { return Bot_Min(b,Bot_Max(a,v)); }
static rdVector3 Bot_Sub(rdVector3 a, rdVector3 b) { return (rdVector3){a.x-b.x,a.y-b.y,a.z-b.z}; }
static flex_t Bot_Dot(rdVector3 a, rdVector3 b) { return a.x*b.x+a.y*b.y+a.z*b.z; }
static flex_t Bot_Len(rdVector3 a) { return sqrtf(Bot_Dot(a,a)); }
static flex_t Bot_Distance(rdVector3 a, rdVector3 b) { return Bot_Len(Bot_Sub(a,b)); }
static flex_t Bot_Horizontal(rdVector3 a) { return sqrtf(a.x*a.x+a.y*a.y); }
static flex_t Bot_Unit(void) { return 0.5f; }
static int Bot_ThingCount(void) { return g_world.numThingsLoaded; }
static SithThing *Bot_NavThing(int idx) { return (idx>=0 && idx<g_world.numThingsLoaded) ? &g_world.aThings[idx] : NULL; }
static flex_t sithInventory_GetInventory(SithThing *s, int bin) { (void)s; return (bin>=0 && bin<64) ? g_inv[bin] : 0.0f; }
static int sithInventory_IsInventoryActivated(SithThing *s, int bin) { (void)s; return (bin>=0 && bin<64) ? g_invActive[bin] : 0; }
static int sithInventory_GetCurrentWeapon(SithThing *s) { (void)s; return g_curWeapon; }
static int sithCollision_HasLOS(SithThing *a, SithThing *b, int f) { (void)a; (void)b; (void)f; return g_hasLos; }
static SithSector *Bot_SectorAt(rdVector3 *p, SithSector *hint) { (void)p; return hint; }
static int Bot_Starved(SithThing *s) { (void)s; return g_starved; }
static int Bot_GunSafe(SithThing *s, SithThing *t, const BotGunShot *sh, flex_t sp) { (void)s;(void)t;(void)sh;(void)sp; return g_gunSafe; }
static int Bot_EnemyBase(SithThing *self, int slot) {
    if (slot<0 || slot>=(int)jkPlayer_maxPlayers) return 0;
    SithThing *t=jkPlayer_playerInfos[slot].pLocalPlayer;
    return (jkPlayer_playerInfos[slot].flags&1) && jkPlayer_playerInfos[slot].playerNetId && t && t!=self && !(t->flags&SITH_TF_DEAD);
}
static int Bot_IsPeaceful(SithThing *s, int slot) { (void)s; (void)slot; return 0; }
static int Bot_ProtectedPlayer(SithThing *self, int slot) {
    if (slot<0 || slot>=(int)jkPlayer_maxPlayers) return 0;
    SithThing *t=jkPlayer_playerInfos[slot].pLocalPlayer;
    if (!(jkPlayer_playerInfos[slot].flags&1) || !jkPlayer_playerInfos[slot].playerNetId || !t || t==self) return 0;
    if ((sithNet_MultiModeFlags&MULTIMODEFLAG_TEAMS) && self->actorParams.pPlayer &&
        jkPlayer_playerInfos[slot].teamNum==self->actorParams.pPlayer->teamNum) return 1;
    return 0;
}
static int Bot_EnemyAbsorbing(const SithThing *t) { (void)t; return 0; }
static int Bot_EnemyProtected(const SithThing *t) { (void)t; return 0; }
static int Bot_NearLethalDrop(SithThing *s, rdVector3 p, SithSector *sec, flex_t r) {
    (void)s; (void)p; (void)sec; (void)r; return g_nearLethal;
}
static int Bot_ProtectedNear(SithThing *self, rdVector3 pos, flex_t r) {
    for (unsigned i=0;i<jkPlayer_maxPlayers;i++)
        if (Bot_ProtectedPlayer(self,(int)i) && Bot_Distance(pos,jkPlayer_playerInfos[i].pLocalPlayer->position)<r) return 1;
    return 0;
}
static int Bot_PlayerSlot(SithThing *t) {
    for (unsigned i=0;i<jkPlayer_maxPlayers;i++)
        if (jkPlayer_playerInfos[i].pLocalPlayer==t) return (int)i;
    return -1;
}
static BotPickupKind Bot_PickupType(SithThing *it) { return (BotPickupKind){it->testKind,it->testBin,0,100}; }
static int Bot_GuardedItem(SithThing *it) { return it->testKind==BOT_ITEM_WEAPON || it->testKind==BOT_ITEM_SHIELD; }
static int Bot_IsSplashWeaponThing(const SithThing *w) {
    return w && w->weaponParams.pExplosionTemplate &&
        w->weaponParams.pExplosionTemplate->type==SITH_THING_EXPLOSION &&
        w->weaponParams.pExplosionTemplate->explosionParams.range>0.0f;
}
static void rdMatrix_PreRotate34(rdMatrix34 *m, const rdVector3 *pyr) {
    /* Pitch around rvec (x), yaw around uvec (y) — sufficient for exact 3D cone unit tests */
    flex_t p = pyr->x / BOT_DEG, cp = cosf(p), sp = sinf(p);
    rdVector3 nl = { m->lvec.x*cp + m->uvec.x*sp, m->lvec.y*cp + m->uvec.y*sp, m->lvec.z*cp + m->uvec.z*sp };
    rdVector3 nu = { -m->lvec.x*sp + m->uvec.x*cp, -m->lvec.y*sp + m->uvec.y*cp, -m->lvec.z*sp + m->uvec.z*cp };
    m->lvec = nl; m->uvec = nu;
}
static int Bot_Clear(SithThing *self, SithSector *sec, rdVector3 from, rdVector3 to, flex_t r, int staticOnly) {
    (void)self; (void)sec; (void)r; (void)staticOnly;
    if (g_clearWall==1 && from.x < 1.5f && to.x > 1.5f) return 0; /* wall at x=1.5 blocking debris->victim */
    if (g_clearWall==2 && from.z < 0.98f) return 0; /* crouch-eye blocked by ridge crest while stand-eye clears! */
    return 1;
}
static int Bot_Floor(rdVector3 p, SithSector *hint, flex_t depth, rdVector3 *flr, SithSector **outSec) {
    (void)depth;
    if (outSec) *outSec=hint;
    flex_t z = 1.0f;
    if (p.y > 0.15f) z -= g_dropAhead;
    if (p.x < -0.15f) z -= g_leftDrop;
    if (p.x > 0.15f) z -= g_rightDrop;
    if (p.z - z > depth) return 0;
    if (flr) *flr = (rdVector3){p.x, p.y, z};
    return 1;
}
static int Bot_ActuallyOnWaterSurface(SithThing *self) {
    return self && (self->physicsParams.flags & SITH_PF_ONWATERSURFACE) != 0;
}
static int Bot_NearLethalDropDir(SithThing *self, rdVector3 pos, SithSector *hint, rdVector3 dir, flex_t r) {
    (void)self; (void)pos; (void)hint; (void)dir; (void)r;
    return g_nearLethal;
}
static int Bot_UnplannedCliffOrWaterDropEx(SithThing *self, rdVector3 pos, SithSector *hint,
                                           rdVector3 dir, flex_t dist, int allowDrop, flex_t maxDrop) {
    (void)self; (void)pos; (void)hint; (void)dist;
    if (allowDrop) return 0;
    if (g_leftDrop > maxDrop && dir.x < -0.3f) return 1;
    if (g_rightDrop > maxDrop && dir.x > 0.3f) return 1;
    if (g_dropAhead > maxDrop && dir.y > 0.3f) return 1;
    return g_nearLethal;
}
static int Bot_SafeDirection(SithThing *self, rdVector3 dir, int allowDrop, flex_t len, rdVector3 *blk) {
    (void)allowDrop; (void)len; (void)blk;
    if (g_leftDrop > 0.25f && dir.x < -0.3f) return 0;
    if (g_rightDrop > 0.25f && dir.x > 0.3f) return 0;
    if (g_dropAhead > 0.25f && dir.y > 0.3f) return 0;
    (void)self;
    return 1;
}

''' + extracted + r'''

static void reset_env(void) {
    memset(&g_world, 0, sizeof(g_world));
    memset(jkPlayer_playerInfos, 0, sizeof(jkPlayer_playerInfos));
    memset(&bot, 0, sizeof(bot));
    memset(&nav, 0, sizeof(nav));
    memset(&companion, 0, sizeof(companion));
    memset(g_inv, 0, sizeof(g_inv));
    memset(g_invActive, 0, sizeof(g_invActive));
    g_world_view.aThings = g_world.aThings;
    bot.world = &g_world_view;
    bot.elite = 1;
    bot.forceBin = -1;
    bot.now = 10.0f;
    bot.frameDt = 0.034f;
    bot.strafeSide = 1;
    sithTime_g_secGameTime = 10.0f;
    sithWeapon_fireWait = -1.0f;
    sithNet_MultiModeFlags = 0;
    g_curWeapon = SITHBIN_LIGHTSABER;
    g_starved = 0; g_gunSafe = 1; g_hasLos = 1; g_clearWall = 0;
    g_dropAhead = 0.0f; g_leftDrop = 0.0f; g_rightDrop = 0.0f; g_nearLethal = 0;
}

static rdMatrix34 ident_orient(void) {
    rdMatrix34 m = { {1,0,0}, {0,1,0}, {0,0,1}, {0,0,0} };
    return m;
}

int main(void) {
    /* ================================================================
       TEST 1: Debris-Aware Loadout (.jkl scanner + Throw★3 vs Lightning★3)
               + Strict Zero-Waste Bot_ForceThrowCheck
       ================================================================ */
    {
        /* 1a) Generic .jkl template inheritance scanner (0 map-name checks!) */
        jkBotDebrisScan scan;
        jkBotDebrisScan_Init(&scan);
        const char *m_with_debris[] = {
            "SECTION: TEMPLATES",
            "_throwable none type=debris collide=1 move=physics mass=25.0",
            "throwcrate1 _throwable model3d=crttoss1.3do size=0.0364",
            "decor_static none type=cog collide=3 move=none",
            "zero_mass_deb _throwable mass=0.0",
            "SECTION: THINGS",
            "0: throwcrate1 0 0 0",
            "1: throwcrate1 1 0 0",
            "2: decor_static 2 0 0",
            "3: zero_mass_deb 3 0 0",
            NULL
        };
        for (int i=0; m_with_debris[i]; i++) jkBotDebrisScan_FeedLine(&scan, m_with_debris[i]);
        assert(jkBotDebrisScan_Count(&scan) == 2);

        jkBotDebrisScan scan0;
        jkBotDebrisScan_Init(&scan0);
        const char *m_zero_debris[] = {
            "SECTION: TEMPLATES",
            "walkplayer none type=player move=physics mass=150.0",
            "SECTION: THINGS",
            "0: walkplayer 0 0 0",
            NULL
        };
        for (int i=0; m_zero_debris[i]; i++) jkBotDebrisScan_FeedLine(&scan0, m_zero_debris[i]);
        assert(jkBotDebrisScan_Count(&scan0) == 0);

        /* 1b) Map-size-aware 3-tier hybrid Throw + Lightning PlanEx (never drops Lightning!) */
        assert(jkBotLoadout_ThrowTier(0, 42) == 0);
        assert(jkBotLoadout_ThrowTier(4, 115) == 0);
        assert(jkBotLoadout_ThrowTier(11, 30) == 0);
        assert(jkBotLoadout_ThrowTier(15, 50) == 1);
        assert(jkBotLoadout_ThrowTier(20, 70) == 1);
        assert(jkBotLoadout_ThrowTier(25, 70) == 2);
        assert(jkBotLoadout_ThrowTier(59, 16) == 2);
        jkBotLoadout pT0, pT1, pT2, pLight;
        for (int rank=0; rank<=8; rank++) {
            assert(jkBotLoadout_PlanEx(rank, 1, JKBOT_STYLE_COMPETITIVE, 0, &pT0));
            assert(jkBotLoadout_PlanEx(rank, 1, JKBOT_STYLE_COMPETITIVE, 1, &pT1));
            assert(jkBotLoadout_PlanEx(rank, 1, JKBOT_STYLE_COMPETITIVE, 2, &pT2));
            assert(jkBotLoadout_PlanEx(rank, 0, JKBOT_STYLE_COMPETITIVE, 2, &pLight));
            int s0=0, s1=0, s2=0, sL=0;
            for (int b=0; b<35; b++) { s0+=pT0.stars[b]; s1+=pT1.stars[b]; s2+=pT2.stars[b]; sL+=pLight.stars[b]; }
            assert(s0 == rank*3 && pT0.unspent == 0);
            assert(s1 == rank*3 && pT1.unspent == 0);
            assert(s2 == rank*3 && pT2.unspent == 0);
            assert(sL == rank*3 && pLight.unspent == 0);
        }
        assert(pT0.stars[30] == 0 && pT0.stars[32] == 3); /* Sparse/0 debris: Lightning 3 */
        assert(pT1.stars[30] == 1 && pT1.stars[32] == 2); /* Moderate debris: Throw 1 + Lightning 2 */
        assert(pT2.stars[30] == 2 && pT2.stars[32] == 1); /* Dense debris: Throw 2 + Lightning 1 */
        assert(pLight.stars[28] == 4 && pLight.stars[25] == 4 && pLight.stars[27] == 3); /* Light untouched */

        /* 1c) Strict Zero-Waste Bot_ForceThrowCheck + TDM/CTF teammate-corridor safety */
        reset_env();
        SithSector sec = {0, 1};
        SithThing self = {0}, enemy = {0}, mate = {0};
        SithPlayer pSelf = { .pLocalPlayer=&self, .flags=1, .playerNetId=1, .teamNum=1 };
        SithPlayer pMate = { .pLocalPlayer=&mate, .flags=1, .playerNetId=3, .teamNum=1 };
        self.type = SITH_THING_PLAYER; self.sector = &sec; self.orient = ident_orient(); self.position = (rdVector3){0,0,0}; self.collideSize = 0.065f; self.actorParams.pPlayer = &pSelf;
        enemy.type = SITH_THING_PLAYER; enemy.sector = &sec; enemy.orient = ident_orient(); enemy.position = (rdVector3){0,2.4f,0}; enemy.collideSize = 0.065f;
        mate.type = SITH_THING_PLAYER; mate.sector = &sec; mate.orient = ident_orient(); mate.position = (rdVector3){5.0f,5.0f,0}; mate.collideSize = 0.065f; mate.actorParams.pPlayer = &pMate;
        jkPlayer_playerInfos[0] = pSelf;
        jkPlayer_playerInfos[2] = pMate;
        g_inv[SITHBIN_F_THROW] = 2;
        g_world.numThingsLoaded = 2;
        g_world.aThings[0] = (SithThing){ .type=SITH_THING_DEBRIS, .moveType=SITH_MT_PHYSICS, .sector=&sec, .position={0.2f,1.2f,0}, .collideSize=0.036f, .moveSize=0.036f, .physicsParams={.mass=25.0f} };
        g_world.aThings[1] = (SithThing){ .type=SITH_THING_DEBRIS, .moveType=SITH_MT_PHYSICS, .sector=&sec, .position={-0.2f,1.4f,0}, .collideSize=0.036f, .moveSize=0.036f, .physicsParams={.mass=25.0f} };
        assert(Bot_WorldThrowableDebrisCount() == 2);

        int cnt = 0; flex_t mass = 0;
        assert(Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass) && cnt == 2 && fabsf(mass - 50.0f) < 0.1f);

        /* Team mode (TDM/CTF): safe when teammate far away, REJECTED when teammate <=0.45 of corridor or victim! */
        sithNet_MultiModeFlags = MULTIMODEFLAG_TEAMS;
        assert(Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass) && cnt == 2);
        mate.position = (rdVector3){0.1f, 1.8f, 0}; /* inside 0.45 JKU of debris->victim corridor */
        jkPlayer_playerInfos[2].pLocalPlayer = &mate;
        assert(!Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass));
        mate.position = (rdVector3){0.3f, 2.4f, 0}; /* within 0.45 JKU of victim in FF-ON team mode */
        assert(!Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass));
        mate.position = (rdVector3){5.0f, 5.0f, 0};
        sithNet_MultiModeFlags = 0;

        /* Single-crate fast-strafing enemy > 2.60 JKU rejected; <= 2.60 accepted */
        g_world.numThingsLoaded = 1;
        enemy.position = (rdVector3){0, 3.0f, 0};
        enemy.physicsParams.vel = (rdVector3){0.0f, 0.8f, 0};
        assert(!Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass));
        enemy.position = (rdVector3){0, 2.4f, 0};
        enemy.physicsParams.vel = (rdVector3){0, 0, 0};
        assert(Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass) && cnt == 1);
        g_world.numThingsLoaded = 2;

        /* Blinded bot -> MUST reject (0 waste) */
        self.actorParams.flags |= SITH_AF_BLIND;
        assert(!Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass) && cnt == 0);
        self.actorParams.flags &= ~SITH_AF_BLIND;

        /* Enemy out of 4.0 JKU range -> MUST reject */
        enemy.position = (rdVector3){0, 4.1f, 0};
        assert(!Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass));
        enemy.position = (rdVector3){0, 2.5f, 0};

        /* Persuaded enemy without Force Seeing -> MUST reject */
        enemy.jkFlags |= 0x20u;
        assert(!Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass));
        g_invActive[SITHBIN_F_SEEING] = 1;
        assert(Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass) && cnt == 2);
        enemy.jkFlags &= ~0x20u;

        /* High lateral velocity dodging crate -> MUST reject */
        enemy.physicsParams.vel = (rdVector3){4.5f, 0, 0};
        assert(!Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass));
        enemy.physicsParams.vel = (rdVector3){0, 0, 0};

        /* Wall blocking debris->victim trajectory -> MUST reject */
        enemy.position = (rdVector3){2.2f, 2.2f, 0};
        g_clearWall = 1;
        assert(!Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass));
        g_clearWall = 0;
        enemy.position = (rdVector3){0, 2.5f, 0};

        /* Debris behind bot (outside 40+20*rank FOV) -> MUST reject */
        g_world.aThings[0].position = (rdVector3){0, -1.5f, 0};
        g_world.aThings[1].position = (rdVector3){0, -1.2f, 0};
        assert(!Bot_ForceThrowCheck(&self, &enemy, &cnt, &mass));
        printf("[PASS] Test 1: Debris-Aware Force Throw Loadout & Zero-Waste Gate\n");
    }

    /* ================================================================
       TEST 2: Full-HP Healthpack Routing Block (preserving Bacta/Shields/Ambush)
       ================================================================ */
    {
        reset_env();
        SithSector sec = {0, 1};
        SithThing self = {0}, woundedEnemy = {0};
        self.type = SITH_THING_PLAYER; self.sector = &sec; self.moveSize = 0.065f;
        self.actorParams.health = 100.0f;
        g_world.numThingsLoaded = 2;
        g_world.aThings[0] = (SithThing){ .type=SITH_THING_ITEM, .collide=SITH_COLLIDE_SPHERE, .collideSize=0.05f, .sector=&sec, .position={1,0,0}, .testKind=BOT_ITEM_HEALTH };
        g_world.aThings[1] = (SithThing){ .type=SITH_THING_ITEM, .collide=SITH_COLLIDE_SPHERE, .collideSize=0.05f, .sector=&sec, .position={2,0,0}, .testKind=BOT_ITEM_BACTA };
        BotNode hpNode = { .pos={1,0,0}, .sector=&sec, .item=0 };
        BotNode bacNode = { .pos={2,0,0}, .sector=&sec, .item=1 };

        assert(!Bot_ItemCollectible(&self, &g_world.aThings[0]));
        assert(Bot_ItemCollectible(&self, &g_world.aThings[1]));
        assert(!Bot_PickupNeedsContact(&self, &hpNode));
        assert(Bot_SkipFullHpHealthNode(&self, &hpNode));
        assert(!Bot_SkipFullHpHealthNode(&self, &bacNode));

        /* 99.6 HP still blocked (>= 99.5), 99.0 HP collectible */
        self.actorParams.health = 99.6f;
        assert(!Bot_ItemCollectible(&self, &g_world.aThings[0]));
        self.actorParams.health = 99.0f;
        assert(Bot_ItemCollectible(&self, &g_world.aThings[0]));
        assert(!Bot_SkipFullHpHealthNode(&self, &hpNode));

        /* Full HP BUT wounded enemy (< 85 HP) spotted near medkit -> ambush allowed! */
        self.actorParams.health = 100.0f;
        woundedEnemy.type = SITH_THING_PLAYER; woundedEnemy.actorParams.health = 45.0f;
        jkPlayer_playerInfos[1] = (SithPlayer){ .flags=1, .playerNetId=99, .pLocalPlayer=&woundedEnemy };
        bot.seenSlotAt[1] = bot.now - 1.0f;
        bot.seenSlotPos[1] = (rdVector3){1.8f, 0, 0};
        assert(!Bot_SkipFullHpHealthNode(&self, &hpNode));
        printf("[PASS] Test 2: Full-HP Healthpack Routing Fix & Wounded-Enemy Ambush\n");
    }

    /* ================================================================
       TEST 3: High-Ground Anchor & Strafe-Snipe Geometry Control
       ================================================================ */
    {
        reset_env();
        SithSector sec = {0, 1};
        SithThing self = {0}, enemy = {0};
        self.type = SITH_THING_PLAYER; self.sector = &sec; self.attach_flags = SITH_ATTACH_SURFACE;
        self.position = (rdVector3){0, 0, 1.0f}; self.moveSize = 0.065f;
        self.actorParams.health = 100.0f;
        enemy.type = SITH_THING_PLAYER; enemy.sector = &sec;
        enemy.position = (rdVector3){0, 3.0f, 0.3f}; enemy.actorParams.health = 100.0f;
        g_inv[SITHBIN_SHIELDS] = 100.0f;
        g_inv[SITHBIN_POWER] = 100.0f;
        BotGunShot shot = { .aim = enemy.position, .floorAim = 1 };

        /* Well-armed on ridge above enemy -> anchor active */
        assert(Bot_HighGroundAnchorActive(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 3.1f, &shot));

        /* Same elevation -> anchor NOT active */
        enemy.position.z = 0.95f;
        assert(!Bot_HighGroundAnchorActive(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 3.0f, &shot));
        enemy.position.z = 0.3f;

        /* Low HP -> yields high ground for survival */
        self.actorParams.health = 40.0f;
        assert(!Bot_HighGroundAnchorActive(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 3.1f, &shot));
        self.actorParams.health = 100.0f;

        /* Active CTF objective -> yields high ground for flag */
        nav.ctf = 1; nav.objective = BOT_OBJECTIVE_RETURN;
        assert(!Bot_HighGroundAnchorActive(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 3.1f, &shot));
        nav.ctf = 0; nav.objective = BOT_OBJECTIVE_NONE;

        /* Strafe-snipe motion stays tangential along ridge and flips when one side drops off! */
        g_dropAhead = 0.6f; /* cliff toward enemy */
        g_leftDrop = 0.6f;  /* left side blocked by drop, right side open */
        bot.strafeSide = 1; /* -d.y*1 = -1 (left) blocked -> must flip to right (+x)! */
        rdVector3 mv = {0,0,0};
        assert(Bot_HighGroundAnchorMove(&self, &enemy, &mv));
        assert(mv.x > 0.5f && mv.y <= 0.05f); /* moves right along ridge, NEVER forward off cliff! */
        assert(bot.strafeSide == -1);
        printf("[PASS] Test 3: High-Ground Anchor & Strafe-Snipe Geometry Control\n");
    }

    /* ================================================================
       TEST 4: Spawn-Point Prediction, Post-Frag Overwatch & Spawn-Choke Mines
       ================================================================ */
    {
        reset_env();
        SithSector sec = {0, 1};
        SithThing self = {0};
        self.type = SITH_THING_PLAYER; self.sector = &sec; self.attach_flags = SITH_ATTACH_SURFACE;
        self.position = (rdVector3){0, 0, 0.5f}; self.actorParams.health = 100.0f;
        bot.fragOverwatchUntil = bot.now + 5.0f;

        nav.spawnCount = 2;
        nav.spawns[0] = (BotSpawnPoint){ .pos={3.0f, 0, 0}, .sector=&sec, .index=0, .team=0 };
        nav.spawns[1] = (BotSpawnPoint){ .pos={0, 6.0f, 0}, .sector=&sec, .index=1, .team=0 };

        /* Place a Concussion Rifle near spawn 0 so spawn 0 scores highest */
        g_world.numThingsLoaded = 1;
        g_world.aThings[0] = (SithThing){ .type=SITH_THING_ITEM, .sector=&sec, .position={5.5f, 0, 0}, .testKind=BOT_ITEM_WEAPON, .testBin=SITHBIN_CONCUSSION_RIFLE, .itemParams={.secRespawnInterval=25.0f} };

        /* Nodes: 0=start, 1=directly on spawn 0 (MUST NOT BLOCK!), 2=low vantage, 3=HIGH-GROUND vantage */
        bot.nNodes = 4;
        bot.nodes[0] = (BotNode){ .pos={0, 0, 0.5f}, .sector=&sec, .item=-1 };
        bot.nodes[1] = (BotNode){ .pos={3.1f, 0, 0.0f}, .sector=&sec, .item=-1 };
        bot.nodes[2] = (BotNode){ .pos={1.5f, 1.0f, 0.0f}, .sector=&sec, .item=-1 };
        bot.nodes[3] = (BotNode){ .pos={1.5f, -1.0f, 0.8f}, .sector=&sec, .item=-1 };
        flex_t dists[BOT_NODES] = {0.0f, 3.0f, 1.8f, 1.8f};
        rdVector3 watch = {0,0,0};
        int ow = Bot_SpawnOverwatchNode(&self, 0, dists, &watch);
        assert(ow == 3); /* picked high-ground vantage overlooking spawn 0, NOT node 1 blocking spawn! */
        assert(Bot_Distance(watch, nav.spawns[0].pos) < 0.01f);

        /* Spawn-to-gear exit choke mine: 1.5u from spawn 0 toward Conc (past 1.5s invuln), Guns mode */
        self.position = (rdVector3){4.4f, 0, 0};
        bot.sabersOnly = 0; nav.mineChokeIsSpawn = 0;
        assert(Bot_ChokeMineSpot(&self) && nav.mineChokeIsSpawn == 1);
        /* Sabers mode -> strictly 0 mines! */
        bot.sabersOnly = 1;
        assert(!Bot_ChokeMineSpot(&self));
        printf("[PASS] Test 4: Spawn-Point Prediction, Post-Frag Overwatch & Spawn-Choke Mines\n");
    }

    /* ================================================================
       TEST 5: Combat Crouch-Peek / Pulse Duck-Dodge & Explosive Abort
       ================================================================ */
    {
        reset_env();
        SithSector sec = {0, 1};
        SithThing self = {0}, enemy = {0};
        SithPlayer sp = {0};
        self.type = SITH_THING_PLAYER; self.sector = &sec; self.attach_flags = SITH_ATTACH_SURFACE;
        self.position = (rdVector3){0, 0, 1.0f}; self.actorParams.pPlayer = &sp;
        enemy.type = SITH_THING_PLAYER; enemy.sector = &sec; enemy.position = (rdVector3){0, 3.0f, 0.2f};

        /* 5a) Crest-peek crouch between Concussion shots when crouchEye is occluded behind lip */
        g_clearWall = 2;
        sithWeapon_fireWait = sithTime_g_secGameTime + 0.50f;
        assert(Bot_CombatCrouchPeek(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 3.1f, 0) == 1);
        assert(bot.tele.cbtPeeks == 1);
        /* Pop-up firing window: fireWait <= 0.12s -> stands up! */
        sithWeapon_fireWait = sithTime_g_secGameTime + 0.08f;
        assert(Bot_CombatCrouchPeek(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 3.1f, 0) == 0);
        /* Incoming explosive (evadeKind==2) -> never crouch-peeks! */
        sithWeapon_fireWait = sithTime_g_secGameTime + 0.50f;
        assert(Bot_CombatCrouchPeek(&self, &enemy, SITHBIN_CONCUSSION_RIFLE, 3.1f, 2) == 0);
        g_clearWall = 0;

        /* 5b) Pulse duck-dodge under flat upper-torso bolt, aborted immediately by floor explosive! */
        g_world.numThingsLoaded = 2;
        g_world.aThings[0] = (SithThing){
            .type=SITH_THING_WEAPON, .sector=&sec, .position={0, 1.2f, 1.03f},
            .physicsParams={.vel={0, -8.0f, 0}}, .pParent=&enemy, .parentSignature=enemy.signature
        };
        jkPlayer_playerInfos[1] = (SithPlayer){ .flags=1, .playerNetId=7, .pLocalPlayer=&enemy };
        assert(Bot_CombatDuckDodge(&self, 1) == 1);
        assert(bot.tele.cbtDucks == 1);
        flex_t dur = bot.duckDodgeUntil - bot.now;
        assert(dur >= 0.15f && dur <= 0.25f);
        /* Immediate abort on floor explosive (evadeKind==2) */
        assert(Bot_CombatDuckDodge(&self, 2) == 0);
        printf("[PASS] Test 5: Combat Crouch-Peek & Pulse Duck-Dodge\n");
    }

    /* ================================================================
       TEST 6: jkSaber.c Auto-Block Cone, Outer-Reach Snap & Heavy Windup Snap
       ================================================================ */
    {
        reset_env();
        SithSector sec = {0, 1};
        SithThing self = {0}, enemy = {0};
        self.type = SITH_THING_PLAYER; self.sector = &sec; self.attach_flags = SITH_ATTACH_SURFACE;
        self.collideSize = 0.065f; self.orient = ident_orient(); self.position = (rdVector3){0, 0, 0};
        enemy.type = SITH_THING_PLAYER; enemy.sector = &sec; enemy.collideSize = 0.065f;
        enemy.orient = ident_orient(); enemy.orient.lvec = (rdVector3){0, -1, 0}; enemy.orient.rvec = (rdVector3){-1, 0, 0};
        enemy.position = (rdVector3){0, 0.30f, 0};
        enemy.actorParams.flags = BOT_AF_SABER_AUTOBLOCK;
        enemy.actorParams.fov = 0.71f;

        /* Dead ahead (0 deg, dot=1.0 >= 0.71) -> guarded */
        assert(Bot_EnemySaberGuarding(&self, &enemy) == 1);
        /* Flank at 55 deg (cos 55 = 0.573 < 0.71) -> outside cone -> NOT guarded! */
        self.position = (rdVector3){0.30f * sinf(55.0f/BOT_DEG), 0.30f - 0.30f * cosf(55.0f/BOT_DEG), 0};
        assert(Bot_EnemySaberGuarding(&self, &enemy) == 0);
        self.position = (rdVector3){0, 0, 0};

        /* Outer-reach Standing Snap band (contact=0.23, outer=0.27): returns 0 (FIRE1) instead of -1! */
        enemy.position = (rdVector3){0, 0.27f, 0};
        assert(Bot_SaberHeavy(&self, &enemy, 0.27f) == 0);
        enemy.position = (rdVector3){0, 0.20f, 0};
        assert(Bot_SaberHeavy(&self, &enemy, 0.20f) == 1); /* close contact -> Heavy FIRE2 */

        /* Heavy FIRE2 off-angle windup snap -> Window 1 left (+yaw) -> Window 2 right (-yaw) */
        bot.saberSwingAt = bot.now;
        bot.saberSwingHeavy = 1; bot.saberSwingSnapped = 0; bot.rawTurn = 0;
        Bot_SaberSwingYawAccel(&self, &enemy);
        assert(bot.rawTurn < -5.0f && bot.tele.saberHeavySnaps == 1); /* windup off-angle right */
        bot.now += 0.45f; bot.rawTurn = 0;
        Bot_SaberSwingYawAccel(&self, &enemy);
        assert(bot.rawTurn > 5.0f); /* Window 1 snap left */
        bot.now += 0.50f; bot.rawTurn = 0;
        Bot_SaberSwingYawAccel(&self, &enemy);
        assert(bot.rawTurn < -5.0f); /* Window 2 backhand sweep right */
        printf("[PASS] Test 6: jkSaber.c Auto-Block Cone, Standing Snap & Heavy Windup Yaw-Accel\n");
    }

    printf("ALL 6 v148 MODULE UNIT TESTS PASSED!\n");
    return 0;
}
'''
    c_path = OUT_DIR / "test_v148_modules.c"
    bin_path = OUT_DIR / "test_v148_modules"
    c_path.write_text(harness)
    cmd = ["cc", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
           "-I" + str(SRC.parent), str(c_path), "-lm", "-o", str(bin_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.stderr:
        print(proc.stderr)
    if proc.returncode != 0:
        sys.exit(proc.returncode)
    subprocess.run([str(bin_path)], check=True)


if __name__ == "__main__":
    build_and_run()
