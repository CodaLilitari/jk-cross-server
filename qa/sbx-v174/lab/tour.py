from pathlib import Path
import os,sys,subprocess,itertools,hashlib,time,json,random
from concurrent.futures import ThreadPoolExecutor
lab, b, stock, mod, repo, l = [
    Path(os.environ[k]).resolve(strict=True)
    for k in ('TRAINING','JOBS','STOCK','MOD','ARENA','RESULTS')
]
sys.path.insert(0,str(lab))
from practice import summary, outside
outside(b)
outside(l)
if not __debug__:raise RuntimeError()
def hashbin(p):return hashlib.sha256(p.read_bytes()).hexdigest()
name,policy,foes,choices,n,duration,jobs=sys.argv[1:]
if name not in ('aa1','longA','longB','staffA','staffB','probeA','probeB'):
 raise ValueError('Unknown comparison')
if policy != ('control' if name=='aa1' else 'mroute') or choices != ('0' if name=='aa1' else '2'):
 raise ValueError('Unexpected controller')
if (l/(name+'.plan')).exists():raise FileExistsError('Use a fresh run directory')
root=b/name
root.mkdir()
conditions={'orig':('frozen/control','jan','long-kyle'),'press':('frozen/revised','jan','long-kyle')}
for who in ['jan','mara','red']:
 for style in ['maul','sariss']:
  conditions[who+'-'+style]=('frozen/control' if who=='jan' else 'control/revised',who,'staff-'+style)
def prepare(opp):
 bins=[b/(policy+'/revised/openjkdf2'),b/conditions[opp][0]/'openjkdf2']
 for role,f in zip(['revised','control'],bins):
  d=root/opp/role;d.mkdir(parents=True)
  os.link(f,d/'openjkdf2')
 return [hashbin(f) for f in bins]
binaries={k:prepare(k) for k in foes.split(',')}
tasks=list(itertools.product(range(int(n)),['m_boss15','m_boss17'],['lily','jan'],foes.split(','),choices.split(',')))
random.Random(174).shuffle(tasks)
items=[]
for j,(rep,level,host,opp,opt) in enumerate(tasks):
 arms=[1 if name in ('staffA','staffB') else 0,int(opt)]
 if (rep+(host=='jan')+(level=='m_boss15')+foes.split(',').index(opp))%2:arms.reverse()
 items.append(dict(rep=rep,level=level,host=host,opp=opp,opt=int(opt),arms=arms,job=f'{j:03}-{opp}-{level}-{host}-{opt}'))
meta=dict(policy=policy,conditions={k:conditions[k] for k in binaries},binaries=binaries,jobs=int(jobs),duration=int(duration),planned=items)
(l/(name+'.plan')).write_text(json.dumps(meta,sort_keys=True,indent=1)+'\n')
class Log:
 def __init__(self,text):self.text=text
 def read_text(self,**kw):return self.text
def launch(t):
 job=root/t['job']
 _,who,style=conditions[t['opp']]
 cmd=[sys.executable,'-B',lab/'practice.py','--arena',repo,'--data',stock,'--mod',mod,'--engines',root/t['opp'],'--job',job,'--map',t['level'],'--host',t['host'],'--lily-seat','lily','--lily-style','staff-maul','--jan-seat',who,'--jan-style',style,'--seconds',duration,'--timeout','170','--lily','revised','--jan','control']
 with job.with_suffix('.log').open('wb') as log:
  subprocess.run(cmd,check=True,env=dict(os.environ,SBX_TWIN='1',SBX_A=str(t['arms'][0]),SBX_B=str(t['arms'][1]),TMPDIR=str(b)),stdout=log,stderr=subprocess.STDOUT,cwd=lab,timeout=340)
 data=json.loads((job/'result.json').read_text())
 assert data['valid'] and data['mode']=='match' and not data['model'] and not data['cap']
 rounds=[{},{}]
 for role in ['lily','jan']:
  f,=(job/'run').glob('*/'+role+'/client.log')
  text=f.read_text(errors='replace')
  pre,x=text.split('LAB_CONTINUATION 0\n')
  for idx,part in enumerate(x.split('LAB_CONTINUATION 1\n')):
   assert part.count('LAB_END ')==1 and 'LAB_ERROR' not in part
   s=summary(Log(pre+part),int(duration),role,None,data[role+'_style'],player=data['roster'][role])
   assert s['valid'] and (idx or s==data['stats'][role])
   actions='\n'.join(x for x in part.splitlines() if x.startswith(('LAB_','BOT_TACTICS_V3 ','BOT_RED_NAV ')) and not x.startswith('LAB_END '))
   s['trajectory']=hashlib.sha256(actions.encode()).hexdigest()
   s['gameplay']=hashlib.sha256('\n'.join(x for x in actions.splitlines() if not x.startswith('LAB_NET ')).encode()).hexdigest()
   rounds[idx][role]=s
 for a in rounds:
  for me,peer in [('lily','jan'),('jan','lily')]:
   diff=a[me]['tx']-a[peer]['rx']
   assert diff>=0 and (diff==0)==(a[me]['final_bytes']==0)
 same=all(rounds[0][p]['trajectory']==rounds[1][p]['trajectory'] for p in ['lily','jan'])
 row=dict(**t,rounds=rounds,same=same,players=data['roster'],seconds=data['seconds'],wall=data['total_wall'])
 (job/'twin.json').write_text(json.dumps(row))
 print(t['job'],t['arms'],*[str(a['lily']['kills'])+'/'+str(a['lily']['deaths']) for a in rounds],int(same),flush=True)
 return row
start=time.monotonic()
with ThreadPoolExecutor(int(jobs)) as pool:rows=list(pool.map(launch,items))
meta.update(wall=time.monotonic()-start,results=rows)
(l/(name+'.json')).write_text(json.dumps(meta)+'\n')
matches = sum(all(t['rounds'][0][k][field] == t['rounds'][1][k][field]
                  for k in ('lily','jan') for field in ('gameplay','kills','deaths')) for t in rows)
print('pairs', len(rows), 'matching gameplay', matches, 'including network totals',
      sum(r['same'] for r in rows), 'speedup', round(2*len(rows)*int(duration)/meta['wall'], 1))
if name == 'aa1' and (matches != len(rows) or len(rows)!=8):
 raise RuntimeError('A/A mismatch. Check simulation timing and logs before scoring.')
