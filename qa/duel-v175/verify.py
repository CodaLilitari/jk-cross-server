"""Validate paired openings, results, side swaps, cadence and the native client receipt."""
import csv
import hashlib
import json
from collections import Counter,defaultdict
from pathlib import Path
if not __debug__:
    raise RuntimeError('Enable Python assertions')
here=Path(__file__).resolve().parent
def read(name):
    with (here/name).open(newline='',encoding='utf-8') as f:
        return list(csv.DictReader(f))
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def check_jerec():
    pairs=defaultdict(dict)
    for r in read('jerec.csv'):
        k=(r['pool'],r['id'])
        assert r['build'] not in pairs[k]
        pairs[k][r['build']]=r
        assert int(r['ms'])==180000 and int(r['frames'])==10800
        assert int(r['illegal_fire'])==int(r['illegal_foe_samples'])==0
        assert int(r['lily'])==int(r['kills_lily'])-int(r['self_lily'])
        assert int(r['jerec'])==int(r['kills_jerec'])-int(r['self_jerec'])
        d=int(r['lily'])-int(r['jerec'])
        assert r['outcome']==('W' if d>0 else 'L' if d<0 else 'D')
    assert Counter(k[0] for k in pairs)==dict(hold=160,confirm=100,fresh=25,additional=100,blind=100)
    for pair in pairs.values():
        a,b=pair['duel'],pair['v175']
        for k in ('seed','map','weapon','force','opponent_start','player_start'):
            assert a[k]==b[k],(k,a,b)
        assert int(b['self_lily'])==int(b['fatal_impacts'])==0
        if a['force']=='On':
            assert a['trace']==b['trace']
    for name,pred in {
        'Canyon Oasis NF Sabers':lambda r:r['map']=='m10' and r['weapon']=='Sabers' and r['force']=='Off',
        'Battleground Jedi NF':lambda r:r['map']=='m_boss17' and r['force']=='Off',
        'Full Force':lambda r:r['force']=='On'
    }.items():
        for engine in ('duel','v175'):
            row=[p[engine] for p in pairs.values() if pred(p[engine])]
            print(name,engine,len(row),dict(Counter(r['outcome']for r in row)),sum(int(r['lily'])for r in row),sum(int(r['jerec'])for r in row))
    return pairs
def check_league():
    games=read('games.csv')
    seats=read('seats.csv')
    groups=defaultdict(list)
    for r in games:
        groups[(r['series'],r['mode'],r['size'],r['map'])].append(r)
        assert int(r['seconds'])==90 and int(r['end'])-int(r['begin'])==90000000000
        players=[p for p in seats if p['key']==r['key']]
        assert len(players)==int(r['size'])*2
        assert (int(r['challenger_score'])-int(r['main_score']))==int(r['score_margin'])
        assert r['outcome']==('W' if int(r['score_margin'])>0 else 'L' if int(r['score_margin'])<0 else 'D')
        assert {int(p['slot'])for p in players}==set(range(len(players)))
        assert ('join_order' in r['flags'])==any(int(p['slot'])!=i for i,p in enumerate(players))
        assert [p['engine']for p in players if p['host']=='True']==[r['host']]
        for version in ('main','challenger'):
            side=[p for p in players if p['engine']==version]
            assert len(side)==int(r['size'])
            assert all(sum(int(p[f]) for p in side)==int(r[version+'_'+f]) for f in ('kills','deaths','score'))
            if len(side)>1:
                assert {p['side'] for p in side}=={'light','dark'}
                assert len({p['team'] for p in side})==1
    assert set(groups)=={(b,m,s,p) for b in ('league','cross') for m in ('nf-sabers','ff-sabers','nf-guns','ff-guns') for s in ('1','2') for p in ('m10','m_boss17')}
    for v in groups.values():
        assert len(v)==2 and {g['host'] for g in v}=={'main','challenger'}
        assert v[0]['players']==v[1]['players']
        assignments=[{p['id']:(p['team'],p['slot'],p['engine']) for p in seats if p['key']==g['key']} for g in v]
        assert assignments[0].keys()==assignments[1].keys()
        for name,x in assignments[0].items():
            y=assignments[1][name]
            assert x[0]==y[0] and x[2]!=y[2]
            if x[1]!=y[1]:
                assert any('join_order' in g['flags'] for g in v)
    assert len({r['key'] for r in games})==len(games)
    for (batch,mode,size,mp),legs in groups.items():
        if batch=='league':
            other='m10' if mp=='m_boss17' else 'm_boss17'
            assert legs[0]['players']==groups['cross',mode,size,other][0]['players']
    assert len(games)==64 and len(seats)==192
    print('Native multiplayer',len(games),'games',len(seats),'seat records',sum(bool(g['flags'])for g in games),'flagged')
    for key in ('main','challenger'):
        t=[x for x in read('cadence.csv') if x['engine']==key]
        assert {(r['key'],r['id'])for r in seats if r['engine']==key}=={(r['key'],r['name'])for r in t}
        print(key,'updates per second',round(sum(int(x['frames'])for x in t)*1e9/sum(int(x['ns'])for x in t),4),'peak ms',max(float(x['peak']) for x in t),'over 33ms',sum(int(x['over33'])for x in t))

def check_speed():
    rows=read('movement.csv')
    key=lambda r:(r['pool'],r['id'],r['build'])
    source={key(x):x for x in read('jerec.csv') if x['pool']=='blind' or x['force']=='On'}
    assert set(source)=={key(x) for x in rows} and len(source)==len(rows)==320
    for r in rows:
        a=source[key(r)]
        assert all(a[k]==r[k] for k in ('map','weapon','seed','force','trace'))
        assert int(a['self_move'])<=int(r['live_pairs'])<=10800
        assert float(r['distance_3d'])>=float(r['distance_xy'])>0
    by_id={key(r):r for r in rows}
    for r in rows:
        if r['force']=='On':
            peer=by_id[r['pool'],r['id'],'duel']
            assert all(r[k]==peer[k] for k in ('live_pairs','distance_xy','distance_3d','sum_vxy'))
    for version in ('duel','v175'):
        t=[r for r in rows if r['build']==version]
        print('Horizontal speed',version,round(60*sum(float(x['distance_xy']) for x in t)/sum(int(x['live_pairs']) for x in t),5))

if __name__=='__main__':
    check_jerec()
    check_league()
    check_speed()
    root=here.parent.parent
    receipt=root/'native/jkzone-mots-fixes-v175-build.json'
    if receipt.exists():
        for path,meta in json.loads(receipt.read_text())['files'].items():
            assert (root/path).stat().st_size==meta['bytes'] and digest(root/path)==meta['sha256'],path
        print('v175 package hashes verified')
