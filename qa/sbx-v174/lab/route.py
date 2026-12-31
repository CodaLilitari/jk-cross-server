"""Compile each unchanged function body in the same game, selecting one per continuation."""
from pathlib import Path
import shutil,sys
if not __debug__: raise RuntimeError("Enable Python assertions")
v173,staff,local,d=map(Path,sys.argv[1:])
d.mkdir()
for f in ['jkBot.c','jkBotSbx.h','jkBotForce.inc','jkBotCombat.inc']:
 assert (v173/f).read_bytes()==(local/f).read_bytes()==(staff/f).read_bytes()
 shutil.copyfile(local/f,d/f)
sources=[(x/'jkBotSbx.inc').read_text() for x in (v173,staff,local)]
def find(s,n):
 i=s.index('static int '+n+'(')
 return s[i:s.index('\n}',i)+2]
match='Bot_SbxPairedMatch'
names=['Bot_SbxBladeGuard','Bot_SbxCircleLong']
def clean(s):
 for n in [match]+names:
  if 'static int '+n+'(' in s:s=s.replace(find(s,n),'')
 import re
 return ''.join(re.sub(r'/\*.*?\*/','',s,flags=re.S).split())
assert clean(sources[0])==clean(sources[1])==clean(sources[2])
out=sources[2]
match_new=find(out,match)
out=out.replace(match_new,'''extern int lab_branch(void);
static int LabController(void)
{
    /* The two continuations share an unmodified v173 opening. */
    if (!lab_active()) return 0;
    const char *key=getenv(lab_branch() ? "SBX_B" : "SBX_A");
    if (key && key[0]=='1') return 1;
    if (key && key[0]=='2') return 2;
    return 0;
}
'''+find(sources[1],match).replace(match,'OldPair')+'\n'+match_new)
for name,args in zip(names,['self,target,toT,dist,horiz,maxStep','self,target']):
 bodies=[find(s,name) for s in sources]
 assert len({s.split('\n{')[0] for s in bodies})==1
 header=bodies[0].split('\n{')[0]
 named=[s.replace(name,'policy%d_'%i+name,1).replace(match,'OldPair' if i==1 else match) for i,s in enumerate(bodies)]
 wrapper=header+'\n{\n    int which=LabController();\n'+''.join(f'    if(which=={i})return policy{i}_{name}({args});\n' for i in (1,2))+f'    return policy0_{name}({args});\n'+'}'
 out=out.replace(bodies[-1],'\n'.join(named+[wrapper]))
(d/'jkBotSbx.inc').write_text(out)
