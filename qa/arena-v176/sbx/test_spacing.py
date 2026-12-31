"""Compare the two actual controller functions on identical staff/Academy inputs.
Adapted from test_staff.py. Supply qa/sbx-v174, then the two AI directories.
"""
import ast,sys,subprocess,tempfile,hashlib
from pathlib import Path
if not __debug__:raise RuntimeError("Enable assertions")
here=Path(sys.argv.pop(1)).resolve()
old,new=[Path(x).resolve() for x in sys.argv[1:]]
for k in ('jkBot.c','jkBotSbx.h','jkBotForce.inc','jkBotCombat.inc'):
    assert (old/k).read_bytes()==(new/k).read_bytes()
def body(ai,name):
    text=(ai/'jkBotSbx.inc').read_text()
    i=text.index('static int Bot_Sbx'+name+'(')
    return text[i:text.index('\n}',i)+2]
def literals(script):
    d={}
    for node in ast.parse((here/script).read_text()).body:
        if isinstance(node,ast.Assign) and isinstance(node.value,ast.Constant):
            d[node.targets[0].id]=node.value.value
    return d['pre'],d['post']
def run(pre,post,fn,common,fixtures):
    same='\n'.join(body(new,n) for n in common)
    for n in common:assert body(old,n)==body(new,n)
    source=[pre,'#include <string.h>','#define fprintf(...) ((void)0)','#define fflush(...) ((void)0)',
            same,body(new,'PairedMatch'),body(old,'PairedMatch').replace('Bot_SbxPairedMatch','OldPair'),
            body(old,fn).replace('Bot_Sbx'+fn,'Old'+fn).replace('Bot_SbxPairedMatch','OldPair'),body(new,fn),post,fixtures]
    with tempfile.TemporaryDirectory() as tmp:
        c=Path(tmp)/'test.c';c.write_text('\n'.join(source))
        subprocess.run(['cc','-std=gnu11','-O2','-DJKBOTSBX_PURE','-I',new,c,'-lm','-o',c.with_suffix('')],check=True,timeout=20)
        subprocess.run([c.with_suffix('')],check=True,timeout=20)
pre,post=literals('test_entry.py')
run(pre,post.split('int main(void)')[0],'CircleLong',['VsLong','ClearLongKick'],r"""
int main(void){
 unsigned count=0,kicks=0,exits=0;
 for(int style=0;style<3;style++)
 for(int r=0;r<=150;r++) for(int u=-3;u<=3;u++) for(int v=-3;v<=3;v++)
 for(int bias=-2;bias<=2;bias++) for(int lock=0;lock<8;lock++) {
    stance=style==2?2:0;reset();
    b.position=(rdVector3){r*.01f*bias*.36f,r*.01f,u*.052f};
    b.physicsParams.vel.y=v*.31f;b.physicsParams.vel.z=u*.5f;
    b.jkFlags=0x13;b.weapon=style==2?10:5;b.hilt=style==2;b.pup=style==2?"ky_ja.pup":style==1?"ky_ls2.pup":"ky_ls.pup";bot.strafeSide=bias;
    switch(lock){
        case 1:bot.forceBin=31;break;
        case 2:bot.keys[INPUT_FUNC_FIRE1]=1;break;
        case 3:sbx.nextHookKickAt=2;break;
        case 4:ally=1;break;
        case 5:drop=1;break;
        case 6:safe=0;break;
        case 7:sbx.holdingGripTarget=1;break;
    }
    __typeof__(bot) init=bot;__typeof__(sbx) initial=sbx;
    int x=OldCircleLong(&a,&b);
    __typeof__(bot) expected=bot;__typeof__(sbx) expectedSbx=sbx;
    bot=init;sbx=initial;
    assert(x==MOVE);
    float dist=Bot_Horizontal(b.position);
    if (!style && x && !bot.keys[HOOK] && dist<0.35f) {
        expected.axes[INPUT_FUNC_FORWARD]=dist<0.29f ? -1.0f:0.0f;
        expected.axes[INPUT_FUNC_SLIDE]=bias<0 ? -0.56f:0.56f;
        exits++;
    }
    assert(!memcmp(&bot,&expected,sizeof bot) && !memcmp(&sbx,&expectedSbx,sizeof sbx));
    count++;kicks+=bot.keys[HOOK];
 }
 assert(exits>0 && kicks>0);printf("Maul mirror exits checked %u\n",exits);printf("Paired movement and input matches %u, including %u hooks\n",count,kicks);
}
""")
pre,post=literals('test_guard.py')
run(pre,post.split('  TIP(s); assert')[0],'BladeGuard',[],r"""
  unsigned count=0,active=0;
  pi.polyline.length=.123f;
  for(int st=0;st<3;st++)
  for(int z=-3;z<=3;z++) for(int x=-8;x<=8;x++) for(int y=1;y<=25;y++)
  for(int angle=0;angle<24;angle++) for(int state=0;state<4;state++){
    memset(&bot,0,sizeof bot);a.stance=st==2?2:0;b.weapon=st==2?10:5;b.hilt=st==2;b.pup=st==2?"ky_ja.pup":st==1?"ky_ls2.pup":"ky_ls.pup";
    b.jkFlags=state==1?0x11:0x13;pi.bHasLastJointMat=state!=2;
    b.position=(rdVector3){0,.02f*y,.05f*z};
    p->scale=(rdVector3){.025f*x,.02f*y,.05f*z};
    p->lvec=(rdVector3){sinf(.2618f*angle),cosf(.2618f*angle),0};
    s->scale=p->scale;s->scale.x=-p->scale.x;s->lvec=p->lvec;TIP(s);if(state==3)b.actorParams.saberBladePos.z+=.1f;
    float dist=Bot_Len(b.position);
    int prev=OldBladeGuard(&a,&b,b.position,dist,b.position.y,5);
    __typeof__(bot) expected=bot;memset(&bot,0,sizeof bot);
    int now=Bot_SbxBladeGuard(&a,&b,b.position,dist,b.position.y,5);
    assert(prev==now && !memcmp(&bot,&expected,sizeof bot));active+=now;count++;
  }
  assert(active>0);printf("Paired guard matches %u, including %u active defenses\n",count,active);
}
""")
