"""Check the v177 private SBX trial table using the Python standard library."""
import csv,itertools,re,sys,random,hashlib,json
from collections import Counter,defaultdict
from decimal import Decimal
from pathlib import Path
if not __debug__: raise SystemExit('Run without -O')
if sys.argv[1:] not in ([],['--evidence-only']):raise SystemExit('usage: verify.py [--evidence-only]')
report=Path(__file__).with_name('sbx-v177.csv')
failed_controls=[]
if report.exists():
 record=json.loads(report.with_name('inputs.json').read_text())
 assert hashlib.sha256(report.read_bytes()).hexdigest()==record['csv']
 assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest()==record['verifier']
 selection=report.with_name('selection.csv')
 assert hashlib.sha256(selection.read_bytes()).hexdigest()==record['selection']
 assert hashlib.sha256(report.with_name('v177-experiment.patch').read_bytes()).hexdigest()==record['patch']
 with selection.open(newline='')as g:pilots=list(csv.DictReader(g))
 assert [int(r['id'])for r in pilots]==list(range(1,25))
 for q in pilots:
  assert re.fullmatch('[a-f0-9]{64}',q['source'])
  for field in q:
   if field!='source':q[field]=int(q[field])
  assert q['change']==q['lily_host_change']+q['jan_host_change']==q['tower_change']+q['bgj_change']==q['K']-q['D']-q['old_K']+q['old_D']
  assert q['higher']+q['tied']+q['lower']==4
  assert q['eligible']==int(min(q['lily_host_change'],q['jan_host_change'])>0)
  assert q['both_parity']==int(q['weak_net']>=0)
 selected=max(pilots,key=lambda q:tuple(q[k]for k in ('eligible','both_parity','weak_net','change','K')))
 assert selected['eligible'] and 'p'+str(selected['id'])==record['pilot'] and selected['source']==record['challenger_sbx']
 print('Selected pilot',record['pilot'],'from',len(pilots),'screens')
with report.open(newline='')as f: rows=list(csv.DictReader(f))
schedule={'aa':(60,2,['v176_maul']),'maul':(180,6,['v176_maul']),'guard':(120,1,['v176','v176_sariss'])}
groups=defaultdict(list)
assert len(rows)==80
for row in rows:
 for k,v in row.items():
  if k.endswith(('_gameplay','_trajectory')):assert re.fullmatch('[a-f0-9]{64}',v)
  elif k.endswith('_hp'):row[k]=Decimal(v);assert row[k]>=0
  elif k not in ('batch','opponent','map','host'):row[k]=int(v);assert row[k]>=0
 r=row
 assert r['batch'] in schedule and r['order'] in (1,2)
 assert r['retreat_frames']<=r['lily_frames']
 assert r['hooks']>=r['connecting']>=r['multiple']>=r['triple']
 assert r['hooks']==r['lily_kicks'] and r['hook_hp']==r['lily_kick_hp']
 for seat in ['jan','lily']:
  assert r[seat+'_follow']<=r[seat+'_kicks']
  assert r[seat+'_follow_hp']<=r[seat+'_kick_hp']
 for role,opp in [('jan','lily'),('lily','jan')]:
  def col(k):return r[role+'_'+k]
  assert col('frames')==col('controls')==60*r['seconds']
  assert col('steps')==150*r['seconds'] and col('ms')==1000*r['seconds']
  assert col('max_age')==1 and col('gap')<=14 and col('pos_rx')>0
  assert col('early')==col('stale')==col('mount')==0
  assert 0<col('equipped')<=col('samples')
  assert col('want_wep')==(5 if role=='lily'or r['opponent'] in ('v176_maul','v176_sariss') else 9)
  assert col('want_color')==(6 if role=='lily' else 0)
  assert col('want_stance')==int(role=='jan' and r['opponent']=='v176_sariss')
  assert col('tx')>=r[opp+'_rx'] and (col('tx')==r[opp+'_rx'])==(col('final_bytes')==0)
 groups[r['batch'],r['pair']].append(r)
assert len({r['seed'] for r in rows})==40
streams={'aa':17761,'guard':17762,'maul':17763}
for name,(seconds,reps,opps)in schedule.items():
 pairs=[sorted(v,key=lambda r:r['order'])for (k,p),v in groups.items() if k==name]
 planned_seeds=random.Random(streams[name]).sample(range(1,2147483647),len(pairs))
 expected_order=list(itertools.product(range(reps),['m_boss15','m_boss17'],['lily','jan'],opps))
 random.Random(177).shuffle(expected_order)
 assert all(len(p)==2 for p in pairs)
 assert sorted(p[0]['pair']for p in pairs)==list(range(len(pairs)))
 expected=Counter(itertools.product(range(reps),opps,['m_boss15','m_boss17'],['lily','jan']))
 assert expected==Counter((x['rep'],x['opponent'],x['map'],x['host'])for x,y in pairs)
 for x,y in pairs:
  assert x['seed']==y['seed']==planned_seeds[x['pair']]
  assert (x['rep'],x['map'],x['host'],x['opponent'])==expected_order[x['pair']]
  assert x['policy']==(0 if name=='aa' else (x['rep']+(x['host']=='jan')+(x['map']=='m_boss15')+opps.index(x['opponent']))%2)
  assert x['seconds']==y['seconds']==seconds and (x['order'],y['order'])==(1,2)
  assert all(x[k]==y[k] for k in ('rep','opponent','map','host'))
  assert sorted((x['policy'],y['policy']))==([0,0] if name=='aa' else [0,1])
  for marker,key in [('game_events_equal','gameplay'),('including_network_equal','trajectory')]:
   assert x[marker]==y[marker]==int(all(x[seat+'_'+key]==y[seat+'_'+key] for seat in ('lily','jan')))
  if name=='guard' and not x['game_events_equal']:
   failed_controls.append((x['pair'],x['opponent'],x['map'],x['host']))
  if name=='aa' or x['game_events_equal']:
   assert x['game_events_equal']==1
   assert all(x[k]==y[k] for k in x if k!='order' and k!='policy' and not k.endswith(('_tx','_rx','_final_bytes','_trajectory','_gap','_max_age')))
 if name!='aa': assert sum(x['policy'] for x,y in pairs)*2==len(pairs)
 print(name,len(pairs),'pairs, equal gameplay',sum(x['game_events_equal'] for x,y in pairs),'equal including network',sum(x['including_network_equal'] for x,y in pairs))
 for opp in ['all']+opps:
  q=[sorted(p,key=lambda r:r['policy'])for p in pairs if opp=='all' or p[0]['opponent']==opp]
  def net(r):return r['lily_kills']-r['lily_deaths']
  ds=[net(y)-net(x) for x,y in q]
  def summary(arm):
   def total(k):return sum(r[k] for r in arm)
   return str(total('lily_kills'))+'/'+str(total('lily_deaths'))+' hook HP '+str(total('hook_hp'))+'/'+str(total('hooks'))
  print(' ',opp,*map(summary,zip(*q)),'net delta',sum(ds),'better/tied/worse',sum(d>0 for d in ds),ds.count(0),sum(d<0 for d in ds))

if failed_controls:
 print('FAILED noninterference. A control changed gameplay in',failed_controls)
 for pair,opponent,level,host in failed_controls:
  a,b=sorted(groups['guard',pair],key=lambda r:r['policy'])
  print(f"Guard {pair} against {opponent} on {level}, {host} hosting. Frozen kills/deaths {a['lily_kills']}/{a['lily_deaths']} changed to {b['lily_kills']}/{b['lily_deaths']}. Candidate rejected.")
 if not sys.argv[1:]:raise SystemExit(2)
assert failed_controls==[(3,'v176_sariss','m_boss15','lily')]
print('Evidence consistent. The control mismatch remains a failure.')
