"""Combine the first spacing trial and the frozen-policy confirmation by measured start."""
from pathlib import Path
from collections import Counter,defaultdict
from decimal import Decimal
import csv,hashlib,json,sys,random,io
if not __debug__:raise SystemExit('Enable assertions')
here=Path(__file__).resolve().parent
bundle=here

def table(rows):
 f=io.StringIO(newline='')
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
 w.writeheader();w.writerows(rows)
 return f.getvalue()
def aggregate(rows):
 group=defaultdict(dict)
 seedmap={}
 for r in rows:
  key=r['sample'],r['batch'],int(r['pair'])
  assert r['sample'] in ('circle','confirm')
  assert r['batch'] in ('aa','maul','guard')
  seed=int(r['seed'])
  assert seedmap.setdefault(seed,key)==key
  stream={'aa':17621,'maul':17623,'guard':17622}[r['batch']]+20*(r['sample']=='confirm')
  assert seed==random.Random(stream).sample(range(1,2147483647),24 if r['batch']=='maul' else 8)[int(r['pair'])]
  assert r['map']in ('m_boss15','m_boss17') and r['host']in ('jan','lily')
  for seat in ('jan','lily'):
   assert int(r[seat+'_frames'])==int(r[seat+'_controls'])==60*int(r['seconds'])
   assert int(r[seat+'_steps'])==150*int(r['seconds'])
   assert int(r[seat+'_max_age'])==1 and int(r[seat+'_gap'])<=14
   assert all(int(r[seat+'_'+k])==0 for k in ('early','mount','stale'))
  order=int(r['order'])
  assert order not in group[key]
  group[key][order]=r
 assert len(seedmap)==len(group)==80
 pairs=[]
 for (sample,batch,pair),g in group.items():
  assert set(g)=={1,2}
  x,y=sorted(g.values(),key=lambda r:int(r['policy']))
  assert (int(x['policy']),int(y['policy']))==((0,0)if batch=='aa'else(0,1))
  assert all(x[k]==y[k]for k in ('host','map','seed','opponent','rep','seconds'))
  if batch!='maul':
   for seat in ('lily','jan'):
    for k in ('gameplay','kills','deaths'):assert x[seat+'_'+k]==y[seat+'_'+k]
   continue
  assert x['opponent']=='v175_maul' and x['seconds']=='180'
  pairs.append((x,y))
 assert Counter((x['sample'],x['host'],x['map'])for x,y in pairs)==Counter({(sample,h,m):6 for sample in ('circle','confirm')for h in ('lily','jan') for m in ('m_boss15','m_boss17')})
 def net(r):return int(r['lily_kills'])-int(r['lily_deaths'])
 for sample in ('circle','confirm','pooled'):
  pool=[(x,y)for x,y in pairs if sample=='pooled'or x['sample']==sample]
  for group in ('all','lily','jan','m_boss15','m_boss17'):
   q=[(x,y)for x,y in pool if group=='all'or group in (x['host'],x['map'])]
   ds=[net(y)-net(x)for x,y in q]
   out=dict(sample=sample,group=group,pairs=len(q))
   for key in ('lily_kills','lily_deaths','jan_kills','jan_deaths','blade_hp','incoming_blade_hp','jan_kicks','jan_follow','jan_follow_hp','lily_kicks','lily_follow','lily_follow_hp'):
    for a,label in enumerate(('reference','candidate')):out[label+'_'+key]=sum(Decimal(pair[a][key])for pair in q)
   out['kill_delta']=out['candidate_lily_kills']-out['reference_lily_kills']
   out['death_delta']=out['candidate_lily_deaths']-out['reference_lily_deaths']
   out['net_delta']=sum(ds)
   assert out['net_delta']==out['kill_delta']-out['death_delta']
   out.update(higher=sum(d>0 for d in ds),tied=ds.count(0),lower=sum(d<0 for d in ds))
   yield out

if __name__=="__main__":
 with (bundle/'pairs.csv').open(newline='')as f:rows=list(csv.DictReader(f))
 totals=list(aggregate(rows))
 assert (bundle/'scores.csv').read_text()==table(totals)
for r in totals:
 print(r['sample'],r['group'],f"{r['reference_lily_kills']}/{r['reference_lily_deaths']} to {r['candidate_lily_kills']}/{r['candidate_lily_deaths']}",'net',r['net_delta'],'better/tied/worse',r['higher'],r['tied'],r['lower'])
