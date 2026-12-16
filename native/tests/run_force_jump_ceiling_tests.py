"""Exercise stock-physics Force Jump ceiling clearance and explosive cost-benefit logic in C."""
import argparse
from pathlib import Path
import subprocess
import tempfile


FIXTURE = r"""
#include <assert.h>
#include <math.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

typedef float flex_t;
typedef struct { flex_t x, y, z; } rdVector3;
typedef struct { int flags; } SithSector;
typedef struct { SithSector *sector; } SithAdjoin;
typedef struct { rdVector3 normal; } SithFace;
typedef struct { SithFace face; } SithSurfaceInfo;
typedef struct { int flags; SithAdjoin *pAdjoin; SithSector *pSector; SithSurfaceInfo surfaceInfo; } SithSurface;
typedef struct {
    rdVector3 vel;
    flex_t airDrag;
    flex_t maxVelocity;
    int flags;
} SithPhysicsParams;
typedef struct {
    flex_t health;
    flex_t jumpSpeed;
} SithActorParams;
typedef struct {
    int flags;
    SithSector *sector;
    rdVector3 position;
    flex_t moveSize;
    flex_t collideSize;
    SithPhysicsParams physicsParams;
    SithActorParams actorParams;
} SithThing;
typedef struct {
    int type;
    rdVector3 hitNorm;
    SithSurface *surface;
    SithThing *pThingCollided;
    flex_t distance;
} SithCollision;

enum {
    SITH_PF_CROUCHING = 0x20,
    SITH_PF_PARTIALGRAVITY = 0x40,
    SITHCOLLISION_ADJOINCROSS = 1,
    SITHCOLLISION_WORLD = 2,
    SITHCOLLISION_THING = 4,
    RAYCAST_200 = 0x200,
    RAYCAST_800 = 0x800,
    RAYCAST_2000 = 0x2000,
    SITHBIN_FORCEMANA = 14,
    SITHBIN_F_JUMP = 21,
    SITHBIN_F_SPEED = 22,
    SITHBIN_F_ABSORB = 28,
    SITHBIN_F_PROTECTION = 29,
    SITHBIN_SHIELDS = 60,
    SITHBIN_FORCEARMOR = 61,
};

typedef struct { flex_t gravity; } TestWorld;
static TestWorld testWorld = { 4.0f };
static struct {
    TestWorld *world;
    flex_t now, frameDt, nextForce;
    int forceEnabled, forceBin;
    struct { int fjCeilCapped, fjCeilTrade; } tele;
} bot = { &testWorld, 10.0f, 0.02f, 0.0f, 1, -1, {0, 0} };

static flex_t invAmount[64];
static int invActive[64];
static flex_t stubCeilingAtX0 = 5.0f;
static flex_t stubCeilingAtDrift = 5.0f;
static rdVector3 stubCeilingNorm = { 0.0f, 0.0f, -1.0f };
static int stubHasHit = 0;
static SithCollision stubHit;
static SithSurface stubSurf;

static flex_t Bot_Min(flex_t a, flex_t b) { return a < b ? a : b; }
static flex_t Bot_Max(flex_t a, flex_t b) { return a > b ? a : b; }
static flex_t Bot_Clamp(flex_t v, flex_t lo, flex_t hi) { return v < lo ? lo : (v > hi ? hi : v); }
static flex_t Bot_Len(rdVector3 v) { return sqrtf(v.x*v.x + v.y*v.y + v.z*v.z); }
static flex_t Bot_Horizontal(rdVector3 v) { return sqrtf(v.x*v.x + v.y*v.y); }
static rdVector3 Bot_Sub(rdVector3 a, rdVector3 b) { return (rdVector3){a.x-b.x, a.y-b.y, a.z-b.z}; }
static int Bot_SectorSafe(SithSector *s) { return s != NULL && s->flags == 0; }
static SithSector *Bot_SectorAt(rdVector3 *p, SithSector *hint) { (void)p; return hint; }
static int Bot_StaticFixture(SithThing *t) { return t != NULL; }
static int Bot_Clear(SithThing *self, SithSector *sec, rdVector3 a, rdVector3 b, flex_t r, int m) {
    (void)self; (void)sec; (void)a; (void)b; (void)r; (void)m; return 1;
}
static flex_t sithInventory_GetInventory(SithThing *self, int bin) {
    (void)self; return (bin >= 0 && bin < 64) ? invAmount[bin] : 0.0f;
}
static int sithInventory_IsInventoryActivated(SithThing *self, int bin) {
    (void)self; return (bin >= 0 && bin < 64) ? invActive[bin] : 0;
}
static flex_t Bot_ForceCost(SithThing *self, int bin) { (void)self; return bin == SITHBIN_F_JUMP ? 20.0f : 0.0f; }
static int Bot_ForceReady(SithThing *self, int bin, flex_t mana) {
    return sithInventory_GetInventory(self, bin) >= 1.0f &&
           sithInventory_GetInventory(self, SITHBIN_FORCEMANA) >= mana;
}
static int Bot_ActiveCompetitiveGrip(SithThing *self) { (void)self; return 0; }
static int Main_bMotsCompat = 0;
static int Bot_NearLethalDrop(SithThing *self, rdVector3 pos, SithSector *hint, flex_t r) { (void)self; (void)pos; (void)hint; (void)r; return 0; }

static void sithCollision_SearchForCollisions(SithSector *sec, SithThing *self,
    const rdVector3 *from, const rdVector3 *dir, flex_t maxDist, flex_t radius, int flags)
{
    (void)sec; (void)self; (void)dir; (void)radius; (void)flags;
    flex_t ceilDist = (from->x > 0.15f) ? stubCeilingAtDrift : stubCeilingAtX0;
    if (ceilDist < maxDist) {
        memset(&stubHit, 0, sizeof(stubHit));
        stubHit.type = SITHCOLLISION_WORLD;
        stubHit.distance = ceilDist;
        stubHit.hitNorm = stubCeilingNorm;
        stubSurf.surfaceInfo.face.normal = stubCeilingNorm;
        stubHit.surface = &stubSurf;
        stubHasHit = 1;
    } else {
        stubHasHit = 0;
    }
}
static SithCollision *sithCollision_PopStack(void) {
    if (stubHasHit) { stubHasHit = 0; return &stubHit; }
    return NULL;
}
static void sithCollision_DecreaseStackLevel(void) {}
"""

CASES = r"""
static SithThing make_player(void)
{
    SithThing p;
    memset(&p, 0, sizeof(p));
    p.moveSize = 0.065f;
    p.collideSize = 0.065f;
    p.position = (rdVector3){0.0f, 0.0f, 0.12f};
    p.physicsParams.airDrag = 0.5f;
    p.physicsParams.maxVelocity = 1.0f;
    p.actorParams.health = 100.0f;
    p.actorParams.jumpSpeed = 1.5f;
    return p;
}

int main(void)
{
    SithSector sec = {0};
    SithThing self = make_player();
    self.sector = &sec;
    memset(invAmount, 0, sizeof(invAmount));
    memset(invActive, 0, sizeof(invActive));
    invAmount[SITHBIN_F_JUMP] = 4.0f;
    invAmount[SITHBIN_FORCEMANA] = 300.0f;

    /* 1. Exact stock JK1 impact/fall damage threshold & physics check */
    assert(Bot_StockImpactDamage(2.50f) == 0.0f);
    assert(Bot_StockImpactDamage(2.64f) == 0.0f);
    assert(Bot_StockImpactDamage(2.65f) > 1.0f);
    assert(fabsf(Bot_StockImpactDamage(3.00f) - 11.25f) < 0.01f);
    {
        flex_t apex, chv, cd, ld;
        /* Open sky: Rank-4 tap (3.90) reaches ~1.40u and hurts on flat landing (~6.65 HP). */
        Bot_SimulateJumpArc(&self, 3.90f, 5.0f, (rdVector3){0,0,-1}, 0.0f, &apex, NULL, &chv, &cd, &ld);
        assert(apex > 1.35f && apex < 1.45f && cd == 0.0f && ld > 5.0f);
        /* Controlled hold 0.20s (2.70) reaches ~0.72u with 0 ceiling and 0 landing dmg. */
        Bot_SimulateJumpArc(&self, 2.70f, 5.0f, (rdVector3){0,0,-1}, 0.0f, &apex, NULL, &chv, &cd, &ld);
        assert(apex > 0.68f && apex < 0.76f && cd == 0.0f && ld == 0.0f);
        /* Low ceiling H=0.40u: R4 tap slams hard (>20 HP), hold 0.20s takes 0 HP! */
        Bot_SimulateJumpArc(&self, 3.90f, 0.40f, (rdVector3){0,0,-1}, 0.0f, &apex, NULL, &chv, &cd, &ld);
        assert(cd > 20.0f);
        Bot_SimulateJumpArc(&self, 2.70f, 0.40f, (rdVector3){0,0,-1}, 0.0f, &apex, NULL, &chv, &cd, &ld);
        assert(cd == 0.0f && ld == 0.0f && chv <= 2.42f);
    }

    /* 2a. Low ceiling + non-explosive / routine hop -> caps hold or declines FJ (0 dmg!) */
    int mode = -1; flex_t hold = 0.0f, ceilDmg = 0.0f, avoided = 0.0f;
    stubCeilingAtX0 = stubCeilingAtDrift = 0.45f;
    Bot_PlanSafeForceJump(&self, 0.75f, NULL, 0, 20.0f, &mode, &hold, &ceilDmg, &avoided);
    assert(mode == 2 && hold >= 0.19f && ceilDmg == 0.0f);
    {
        flex_t chv, cd, ld;
        Bot_SimulateJumpArc(&self, 2.5f + hold, 0.45f, (rdVector3){0,0,-1}, 0.0f, NULL, NULL, &chv, &cd, &ld);
        assert(chv <= 2.42f && cd == 0.0f && ld == 0.0f);
    }

    /* Very low ceiling H=0.22u: normal jump reaches ceiling, decline Force Jump (0 mana, 0 dmg). */
    stubCeilingAtX0 = stubCeilingAtDrift = 0.22f;
    Bot_PlanSafeForceJump(&self, 0.75f, NULL, 0, 20.0f, &mode, &hold, &ceilDmg, &avoided);
    assert(mode == 1 && ceilDmg == 0.0f);

    /* Ultra-low ceiling H=0.03u: decline all jumps (0 dmg). */
    stubCeilingAtX0 = stubCeilingAtDrift = 0.03f;
    Bot_PlanSafeForceJump(&self, 0.75f, NULL, 0, 20.0f, &mode, &hold, &ceilDmg, &avoided);
    assert(mode == 0 && ceilDmg == 0.0f);

    /* Horizontal drift toward low overhang: open above p0 (5.0u), low ahead (0.22u) -> must NOT bonk! */
    self.physicsParams.vel = (rdVector3){1.0f, 0.0f, 0.0f};
    stubCeilingAtX0 = 5.0f; stubCeilingAtDrift = 0.22f;
    Bot_PlanSafeForceJump(&self, 0.75f, NULL, 0, 20.0f, &mode, &hold, &ceilDmg, &avoided);
    assert(mode == 1 && ceilDmg == 0.0f);
    self.physicsParams.vel = (rdVector3){0.0f, 0.0f, 0.0f};

    /* 2b. Open / high ceiling -> full Force Jump charge permitted */
    stubCeilingAtX0 = stubCeilingAtDrift = 5.0f;
    flex_t maxOpen = Bot_SafeMaxForceJumpHold(&self, 5.0f, (rdVector3){0,0,-1}, 1);
    assert(fabsf(maxOpen - 1.40f) < 0.02f);
    Bot_PlanSafeForceJump(&self, 0.90f, NULL, 0, 20.0f, &mode, &hold, &ceilDmg, &avoided);
    assert(mode == 2 && hold >= 0.45f && ceilDmg == 0.0f);

    /* 2c-1. Low ceiling H=0.50u + unavoidable high-damage Conc blast (cornered, 0 shields, tight eta=0.22s):
             MUST permit ceiling-bump Force Jump because ceilDmg (~11) << avoidedBlastDmg (~50+)! */
    stubCeilingAtX0 = stubCeilingAtDrift = 0.50f;
    BotEvadeThreat conc = {0};
    conc.kind = 2; conc.wantJump = 1; conc.lateralOk = 0;
    conc.eta = 0.22f; conc.impPos = (rdVector3){0.35f, 0.0f, 0.0f};
    conc.impDist = 0.37f; conc.blastRange = 0.80f; conc.blastDamage = 80.0f;
    conc.directDamage = 0.0f; conc.miss = 0.35f; conc.damageType = 4;
    Bot_PlanSafeForceJump(&self, 0.75f, &conc, 1, 20.0f, &mode, &hold, &ceilDmg, &avoided);
    assert(mode == 2 && ceilDmg > 0.0f && ceilDmg < avoided);

    /* 2c-2. Very low ceiling H=0.20u (ceilDmg ~49 HP) + distant/edge blast (~20 HP):
             MUST REJECT ceiling-bump Force Jump because ceiling hit costs MORE than blast! */
    stubCeilingAtX0 = stubCeilingAtDrift = 0.20f;
    BotEvadeThreat edgeConc = conc;
    edgeConc.impPos = (rdVector3){0.74f, 0.0f, 0.0f};
    edgeConc.impDist = 0.75f; edgeConc.miss = 0.75f;
    Bot_PlanSafeForceJump(&self, 0.75f, &edgeConc, 1, 20.0f, &mode, &hold, &ceilDmg, &avoided);
    assert(ceilDmg == 0.0f);

    /* 2c-3. Same H=0.50u Conc blast, EXCEPT player has 200 shields (0 raw HP blast loss,
             while SITH_DAMAGE_FALL bypasses shields to raw HP!) -> MUST REJECT ceiling bump! */
    stubCeilingAtX0 = stubCeilingAtDrift = 0.50f;
    invAmount[SITHBIN_SHIELDS] = 200.0f;
    Bot_PlanSafeForceJump(&self, 0.75f, &conc, 1, 20.0f, &mode, &hold, &ceilDmg, &avoided);
    assert(mode == 0 && ceilDmg == 0.0f);
    invAmount[SITHBIN_SHIELDS] = 0.0f;

    /* 2c-4. Low ceiling H=0.50u + plenty of lead time (eta=0.46s):
             Controlled non-tap Force Jump (hold >= 0.19s, 0 ceiling dmg) already clears blast ->
             MUST pick zero-damage controlled Force Jump, NOT ceiling-bumping tap! */
    BotEvadeThreat earlyConc = conc;
    earlyConc.eta = 0.46f;
    Bot_PlanSafeForceJump(&self, 0.75f, &earlyConc, 1, 20.0f, &mode, &hold, &ceilDmg, &avoided);
    assert(mode == 2 && hold >= 0.19f && ceilDmg == 0.0f);

    /* 2c-5. Low HP (20 HP) + H=0.25u (ceilDmg ~35 >= hp) + non-lethal blast (15 HP < hp):
             MUST NEVER suicide on ceiling! */
    self.actorParams.health = 20.0f;
    stubCeilingAtX0 = stubCeilingAtDrift = 0.25f;
    BotEvadeThreat nonLethal = conc;
    nonLethal.blastDamage = 18.0f;
    Bot_PlanSafeForceJump(&self, 0.75f, &nonLethal, 1, 20.0f, &mode, &hold, &ceilDmg, &avoided);
    assert(ceilDmg == 0.0f);

    printf("Force Jump ceiling clearance, tap-cliff, and explosive cost-benefit cases passed.\n");
    return 0;
}
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Patched engine source directory")
    parser.add_argument("--cc", default="cc")
    args = parser.parse_args()
    core = (args.source / "src/AI/jkBot.c").read_text(encoding="utf-8")
    p1_start = core.index("static flex_t Bot_StockImpactDamage(")
    p1_end = core.index('#include "AI/jkBotRunJump.inc"', p1_start)
    p2_start = core.index("typedef struct {\n    int kind;", p1_end)
    p2_end = core.index("/* Scan all active hostile projectiles", p2_start)
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "fj_ceiling.c"
        source.write_text(FIXTURE + core[p1_start:p1_end] + core[p2_start:p2_end] + CASES, encoding="utf-8")
        exe = source.with_suffix(".exe")
        subprocess.run([args.cc, "-std=c11", "-Wall", "-Wextra", "-Werror", str(source), "-lm", "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
