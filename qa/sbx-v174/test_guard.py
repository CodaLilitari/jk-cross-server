"""Extract the exact guard body from patched src/AI, test with controlled joint matrices.
Usage: python3 test_guard.py /path/to/src/AI
"""
from pathlib import Path
import subprocess,sys,tempfile
ai=Path(sys.argv[1]).resolve()
src=(ai/'jkBotSbx.inc').read_text()
start=src.index('static int Bot_SbxBladeGuard(')
guard=src[start:src.index('\n}',start)+2]
i=src.index('static int Bot_SbxPairedMatch(')
guard=src[i:src.index('\n}',i)+2]+'\n'+guard
pre=r'''
#include "jkBotSbx.h"
#include <assert.h>
#define BOT_DEG 57.29577951f
enum { JOINTTYPE_SECONDARYWEAP=0, BOT_AF_SABER_AUTOBLOCK=1, SITH_AF_INVISIBLE=2, INPUT_FUNC_TURN=0, INPUT_FUNC_PITCH=1 };
typedef float flex_t;
typedef struct {float x,y,z;} rdVector3;
typedef struct {rdVector3 scale,lvec,rvec;} rdMatrix34;
typedef struct {int aJoints[1];} Puppet;
typedef struct {void *actorThing; int bHasLastJointMat; rdMatrix34 lastSaberJointMat,lastSecondarySaberJointMat; struct {float length;} polyline;} jkPlayerInfo;
typedef struct {
    jkPlayerInfo *playerInfo; Puppet *pPuppetClass;
    struct {unsigned flags;rdVector3 headPYR,saberBladePos;} actorParams;
    rdVector3 position; rdMatrix34 orient; float collideSize;
    int weapon,stance,hilt,jkFlags; const char *pup;
} SithThing;
static struct { float now, rawTurn, rawPitch, axes[2]; } bot;
static struct { float saberThrowUntil; } sbx;
#define sithInventory_IsInventoryActivated(s,b) 0
#define Bot_SbxGuessEnemyWeapon(t) ((t)->weapon)
#define sithInventory_GetCurrentWeapon(s) ((s)->weapon)
#define Bot_SbxCurrentStance(s) ((s)->stance)
#define Bot_SbxPuppetName(t) ((t)->pup)
#define Bot_SbxHasSecondHilt(t) ((t)->hilt)
static rdVector3 Bot_Sub(rdVector3 a,rdVector3 b){return (rdVector3){a.x-b.x,a.y-b.y,a.z-b.z};}
static float Bot_Dot(rdVector3 a,rdVector3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static float Bot_Len(rdVector3 a){return sqrtf(Bot_Dot(a,a));}
static float Bot_Horizontal(rdVector3 a){return hypotf(a.x,a.y);}
static float Bot_Distance(rdVector3 a,rdVector3 b){return Bot_Len(Bot_Sub(a,b));}
static float Bot_Clamp(float a,float lo,float hi){return fminf(hi,fmaxf(lo,a));}
static void rdVector_ScaleAdd3Acc(rdVector3*a,const rdVector3*b,float k){a->x+=b->x*k;a->y+=b->y*k;a->z+=b->z*k;}
static rdVector3 Bot_Mix(rdVector3 a,rdVector3 b,float t){rdVector3 d=Bot_Sub(b,a);rdVector_ScaleAdd3Acc(&a,&d,t);return a;}
'''
post=r'''
int main(void){
  Puppet pup={{1}};
  SithThing a={0},b={0};
  jkPlayerInfo pi={0}; pi.actorThing=&b; pi.bHasLastJointMat=1;pi.polyline.length=.123f;
  b.playerInfo=&pi;b.pPuppetClass=&pup;
  a.orient.rvec.x=a.orient.lvec.y=1;a.collideSize=.065f;
  a.actorParams.flags=BOT_AF_SABER_AUTOBLOCK;a.weapon=5;a.stance=JKBSBX_STANCE_BOC_DUAL;
  b.weapon=5;b.pup="ky_ls.pup";b.jkFlags=0x13;b.position.y=.2f;
  rdMatrix34 *p=&pi.lastSaberJointMat,*s=&pi.lastSecondarySaberJointMat;
  p->scale=(rdVector3){.04f,.17f,0};p->lvec.y=-1;
  s->scale=(rdVector3){-.04f,.17f,0};s->lvec.y=1;
  #define TIP(m) do{b.actorParams.saberBladePos=(m)->scale; rdVector_ScaleAdd3Acc(&b.actorParams.saberBladePos,&(m)->lvec,pi.polyline.length);}while(0)
  #define GUARD Bot_SbxBladeGuard(&a,&b,b.position,.2f,.2f,5)
  TIP(s); assert(GUARD && bot.rawTurn<0 && bot.rawTurn>=-5);
  p->lvec.y=1;s->lvec.y=-1;TIP(s);assert(GUARD && bot.rawTurn>0 && bot.rawTurn<=5);
  TIP(p);assert(!GUARD);TIP(s);p->lvec.y=NAN;assert(!GUARD);p->lvec.y=1;
  b.jkFlags=0x11;assert(!GUARD);b.jkFlags=0x13;
  b.actorParams.flags=SITH_AF_INVISIBLE;assert(!GUARD);b.actorParams.flags=0;
  pup.aJoints[0]=-1;assert(!GUARD);pup.aJoints[0]=1;
  pi.bHasLastJointMat=0;assert(!GUARD);pi.bHasLastJointMat=1;
  sbx.saberThrowUntil=1;assert(!GUARD);sbx.saberThrowUntil=0;
  b.pup="ky_ls2.pup";assert(!GUARD);b.pup="ky_ls.pup";
  a.stance=JKBSBX_STANCE_MAUL_STAFF;assert(GUARD);
  b.pup="ky_ls2.pup";assert(GUARD);b.pup="ky_ls.pup";
  a.weapon=9;a.stance=JKBSBX_LONG_KYLE;assert(GUARD);
  b.weapon=10;b.pup="ky_bo.pup";assert(!GUARD);b.hilt=1;assert(GUARD);
  b.pup="ky_ja.pup";assert(!GUARD);
  a.weapon=5;a.stance=JKBSBX_STANCE_BOC_DUAL;assert(GUARD);b.hilt=0;assert(!GUARD);
  b.hilt=1;b.jkFlags=3;assert(!GUARD);
  b.weapon=9;b.jkFlags=3;b.pup="ky_ext.pup";pi.polyline.length=.246f;p->lvec.y=-1;TIP(p);
  a.weapon=5;a.stance=JKBSBX_STANCE_MAUL_STAFF;assert(GUARD);
  a.stance=JKBSBX_STANCE_BOC_DUAL;assert(GUARD);
  b.jkFlags=0x13;assert(!GUARD);
  const char *pups[]={"ky_ext.pup","ky_ls.pup","ky_bo.pup","ky_ls2.pup","ky_ja.pup","ky_rgd.pup","ky.pup"};
  const int mesh[]={9,5,10,5,10,10,10},weapons[]={5,9,10};
  int tested=0;
  for (int i=0;i<7;i++) for(int w=0;w<3;w++) for(int st=-1;st<=4;st++){
    a.weapon=weapons[w];a.stance=st;b.weapon=mesh[i];b.pup=pups[i];
    b.hilt=i==2||i==4||i==5;
    b.jkFlags=(i==0||i==6)?3:(i==5?0x213:0x13);
    pi.polyline.length=i==0?.246f:.123f;
    p->lvec.y=-1;s->lvec.y=1;TIP((i==0||i==6)?p:s);
    int eligible=(i==0&&a.weapon==5&&(st==0||st==2)) ||
                 (i==1&&a.weapon==5&&st==2) ||
                 ((i==1||i==3)&&a.weapon==5&&st==0) ||
                 (i==4&&a.weapon==5&&st==2) ||
                 ((i==1||i==2)&&a.weapon==9&&st==0);
    if (GUARD!=eligible) return 3;
    ++tested;
  }
  printf("Guard fixture and %d matchup combinations passed\n",tested);
}
'''
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'test.c';p.write_text(pre+guard+post)
 subprocess.run(['cc','-std=c11','-O2','-DJKBOTSBX_PURE','-I',ai,p,'-lm','-o',p.with_suffix('')],check=True,timeout=20)
 subprocess.run([p.with_suffix('')],check=True,timeout=5)
print(post.count('assert('),'checks')
