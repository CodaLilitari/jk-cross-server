"""Run the real long-match and entry code against controlled player inputs."""
from pathlib import Path
import subprocess,sys,tempfile
ai=Path(sys.argv[1]).resolve()
src=(ai/'jkBotSbx.inc').read_text()
def body(name):
    i=src.index('static int '+name+'(')
    return src[i:src.index('\n}',i)+2]
pre=r'''
#include "jkBotSbx.h"
#include <assert.h>
#include <string.h>
enum { SITH_ATTACH_SURFACE=1,SITH_ATTACH_THINGFACE=2,SITH_SECTOR_UNDERWATER=4,SITH_PF_CROUCHING=8 };
enum { INPUT_FUNC_FIRE1,INPUT_FUNC_FIRE2,INPUT_FUNC_FAST,INPUT_FUNC_JUMP,INPUT_FUNC_DUCK,HOOK,INPUT_FUNC_FORWARD=0,INPUT_FUNC_SLIDE=1 };
typedef float flex_t;
typedef struct { float x,y,z; } rdVector3;
typedef struct {int flags;} Sector;
typedef struct {struct {float binWait;} aItems[256];} Player;
typedef struct {
  rdVector3 position;
  struct {rdVector3 lvec,rvec;} orient;
  struct {rdVector3 vel;int flags;} physicsParams;
  struct {Player *pPlayer;float health;} actorParams;
  int attach_flags,weapon,stance,jkFlags,hilt;const char *pup;
  Sector *sector;
} SithThing;
static struct {const char *name;int targetSlot,routeAim,followingRoute,keys[6],previous[6],forceBin,strafeSide;float seenAt,now,nextRecovery,axes[2];} bot;
static struct {int holdingGripTarget,inFormalDuel,teleHookKicks;int lastKnockbackSlot;float lastKnockbackUntil,stalemateSince,recentlyBlockedUntil,nextHookKickAt,nextEvadeAt,saberThrowUntil,hookKickAt;} sbx;
static struct {int seekingSurface;float combatJumpUntil;} nav;
static int ally,maw,thrown,drop,safe,urgent,wait,wet,key_id;
#define JKPLAYER_NUM_INFOS 4
static unsigned jkPlayer_maxPlayers=3;
static struct { SithThing *pLocalPlayer; } jkPlayer_playerInfos[JKPLAYER_NUM_INFOS];
static int allowed;
#define Bot_PlayerSlot(s) 1
#define Bot_EnemyAllowed(s,i) ((i)==1 ? allowed : (i)==2)
static float sithTime_g_secGameTime=1;
#define Bot_SbxPuppetName(t) ((t)->pup)
#define Bot_SbxHasSecondHilt(t) ((t)->hilt)
#define Bot_PowerKey(b) key_id
#define Bot_SbxGuessEnemyWeapon(t) ((t)->weapon)
#define sithInventory_GetCurrentWeapon(s) ((s)->weapon)
#define Bot_SbxCurrentStance(s) ((s)->stance)
#define Bot_ObjectiveUrgent(s) urgent
#define Bot_NavigationWaiting(s) wait
#define Bot_ActuallyOnWaterSurface(s) wet
#define Bot_NearLethalDrop(a,b,c,d) drop
#define Bot_SbxIsMawSkin(s) maw
#define sithInventory_IsInventoryActivated(s,b) thrown
#define Bot_SaberAllyHazard(a,b) ally
#define Bot_SbxDirSafe(a,b,c,d) safe
static rdVector3 Bot_Sub(rdVector3 a,rdVector3 b){return (rdVector3){a.x-b.x,a.y-b.y,a.z-b.z};}
static float Bot_Dot(rdVector3 a,rdVector3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static float Bot_Horizontal(rdVector3 a){return hypotf(a.x,a.y);}
static float Bot_Distance(rdVector3 a,rdVector3 b){rdVector3 d=Bot_Sub(a,b);return sqrtf(Bot_Dot(d,d));}
static float Bot_Clamp(float a,float l,float h){return fminf(h,fmaxf(l,a));}
'''
post=r'''
static SithThing a,b,third;
static Sector sector;
static Player p;
static int stance;
static void reset(void){
    memset(&bot,0,sizeof bot);memset(&sbx,0,sizeof sbx);memset(&nav,0,sizeof nav);
    ally=maw=thrown=drop=urgent=wait=wet=sector.flags=0;safe=1;key_id=HOOK;
    bot.seenAt=bot.now=1;bot.forceBin=-1;bot.axes[0]=bot.axes[1]=1;
    p=(Player){0};a=(SithThing){0};b=(SithThing){0};
    a.actorParams.pPlayer=&p;a.sector=&sector;a.attach_flags=1;
    a.orient.lvec.y=a.orient.rvec.x=1;a.stance=stance;a.weapon=5;b.weapon=9;allowed=1;b.actorParams.health=100;
    bot.targetSlot=1;bot.name="fixture";sbx.recentlyBlockedUntil=2;
    jkPlayer_playerInfos[2].pLocalPlayer=&third;third.position.y=.61f;b.position.y=.18f;
}
#define MOVE Bot_SbxCircleLong(&a,&b)
#define PASS(x) do{reset();x;assert(!MOVE && !bot.keys[HOOK] && bot.axes[0]==1 && bot.axes[1]==1);}while(0)
#define SKIP(x) do{reset();x;assert(MOVE && !bot.keys[HOOK] && !sbx.teleHookKicks);}while(0)
int main(void){
  for (stance=0;stance<=2;stance+=2){
    reset();assert(MOVE && bot.keys[HOOK] && !bot.axes[0] && !bot.axes[1] && sbx.teleHookKicks==1);
    assert(sbx.lastKnockbackSlot==1 && sbx.lastKnockbackUntil>1.84f && !sbx.recentlyBlockedUntil && sbx.stalemateSince==1);
    bot.keys[HOOK]=0;bot.seenAt=bot.now=1.65f;assert(MOVE && !bot.keys[HOOK]);
    bot.seenAt=bot.now=1.69f;assert(MOVE && bot.keys[HOOK] && sbx.teleHookKicks==2);
    reset();b.jkFlags=0x13;b.hilt=1;
    b.weapon=stance==2?10:5;b.pup=stance==2?"ky_ja.pup":"ky_ls.pup";
    assert(MOVE && bot.keys[HOOK]);
    reset();b.jkFlags=0x13;b.weapon=stance==2?10:5;b.pup=stance==2?"ky_ja.pup":"ky_ls2.pup";
    assert(!MOVE);
    PASS(b.jkFlags=0x13;b.weapon=10;b.hilt=1;b.pup="ky_rgd.pup");
    PASS(b.jkFlags=0x13;b.weapon=10;b.hilt=1;b.pup="ky_bo.pup");
    PASS(b.jkFlags=0x13;b.weapon=5;b.pup="ky_ja.pup");
    PASS(b.jkFlags=0x13;b.weapon=10;b.hilt=1;b.pup=NULL);
    PASS(b.weapon=5);PASS(b.weapon=10);PASS(a.weapon=9);PASS(a.stance=1);
    PASS(bot.seenAt=0);PASS(bot.targetSlot=-1);PASS(bot.keys[INPUT_FUNC_JUMP]=1);
    PASS(bot.keys[INPUT_FUNC_DUCK]=1);PASS(bot.routeAim=1);PASS(bot.followingRoute=1);
    PASS(bot.nextRecovery=1);PASS(nav.seekingSurface=1);PASS(nav.combatJumpUntil=2);
    PASS(urgent=1);PASS(wait=1);PASS(drop=1);PASS(wet=1);PASS(a.attach_flags=0);
    PASS(sector.flags=4);PASS(a.sector=NULL);PASS(sbx.holdingGripTarget=1);
    PASS(b.position.y=0);PASS(b.position.y=1.41f);PASS(b.position.z=.2f);
    PASS(b.position.y=-.2f);PASS(safe=0;b.position.y=.60f);
    reset();b.position.z=.09f;b.physicsParams.vel.z=2;assert(MOVE && bot.keys[HOOK]);
    SKIP(third.position.y=.60f);SKIP(allowed=0);reset();b.actorParams.health=0;assert(MOVE && bot.keys[HOOK]);SKIP(bot.targetSlot=2);
    reset();b.position.y=.09f;assert(MOVE && bot.keys[HOOK]);SKIP(b.position.y=.29f;b.position.z=.10f);
    SKIP(ally=1);SKIP(maw=1);SKIP(thrown=1);SKIP(key_id=-1);SKIP(sbx.inFormalDuel=1);
    SKIP(bot.keys[INPUT_FUNC_FIRE1]=1);assert(bot.keys[INPUT_FUNC_FIRE1]);
    SKIP(bot.keys[INPUT_FUNC_FIRE2]=1);assert(bot.keys[INPUT_FUNC_FIRE2]);
    SKIP(bot.forceBin=31);SKIP(a.physicsParams.flags=8);SKIP(a.actorParams.pPlayer=NULL);
    SKIP(p.aItems[JKBSBX_BIN_EVASION].binWait=2);SKIP(bot.previous[HOOK]=1);
    SKIP(sbx.nextEvadeAt=2);SKIP(sbx.nextHookKickAt=2);SKIP(sbx.saberThrowUntil=2);
    SKIP(b.position.z=.11f);SKIP(b.position.x=.14f);SKIP(b.physicsParams.vel.y=.3f);
    SKIP(b.position.y=.50f);assert(bot.axes[0]==1 && bot.axes[1]==.05f);
    SKIP(b.position.y=.60f);assert(bot.axes[0]==-1 && bot.axes[1]==.08f);
    SKIP(b.position.y=.86f);assert(!bot.axes[0] && bot.axes[1]==.56f);
    SKIP(b.position.y=.86f;b.physicsParams.vel.y=-1);assert(bot.axes[0]==-1);
    SKIP(b.position.y=1.2f);assert(bot.axes[0]==1);
  }
  puts("Long entry, cooldown, movement and safety passed for both stances.");
}
'''
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'entry.c'
    p.write_text(pre+body('Bot_SbxPairedMatch')+'\n'+body('Bot_SbxVsLong')+'\n'+body('Bot_SbxClearLongKick')+'\n'+body('Bot_SbxCircleLong')+post)
    subprocess.run(['cc','-std=c11','-O2','-DJKBOTSBX_PURE','-I',ai,p,'-lm','-o',p.with_suffix('')],check=True,timeout=20)
    subprocess.run([p.with_suffix('')],check=True,timeout=5)
