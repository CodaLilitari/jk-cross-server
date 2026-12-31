"""Offline verifier for the exported Manowar flight and model checks."""
from pathlib import Path
from hashlib import sha256
import json
import re

ROOT=Path(__file__).resolve().parent

def check(condition,message):
    if not condition:
        raise ValueError(message)

def flights(events,zero):
    launches=[]
    for i,start in enumerate(events):
        if not isinstance(start,dict) or start['event']!='ignite':
            continue
        section=[]
        for event in events[i+1:]:
            if isinstance(event,dict) and event['event'] in ('detected','ignite'):
                break
            section.append(event)
        status={x['event']:x for x in section if isinstance(x,dict)}
        r=dict(t=float(start['t']),why=start.get('why','legacy'),engaged='engaged' in status,
               reported_off='off' in status)
        if 'off' in status:
            r['off_gain']=float(status['off']['dz'])
            r['ground_at_off']=int(status['off']['ground'])
        samples=[x for x in section if isinstance(x,list)]
        active=[j for j,s in enumerate(samples) if s[9]==1]
        if active:
            first=active[0]
            tail=samples[first:]
            off=next((j for j,s in enumerate(tail) if s[9]==0),None)
            r['motor_off']=off is not None
            contact=None if off is None or zero else next((j for j,s in enumerate(tail)
                if j>=off and s[4] and s[5] and not s[6] and s[9]==0),None)
            if contact is not None:
                r['landed_after']=round(tail[contact][0]-float(start['t']),3)
                r['landing_gain']=round(tail[contact][2]-float(start['z']),3)
            stop=off if zero else contact
            span=tail[:stop+1] if stop is not None else tail
            r['fuel_floor']=min(s[8] for s in span)
            r['fuel_start']=int(start.get('fuel',samples[0][8]))
            r['air_trigger']=any(not s[4] and s[13] for s in span)
            if not zero:
                r['peak_gain']=round(max(s[2] for s in span)-float(start['z']),3)
            if off is not None:
                r['motor_run']=round(tail[off][0]-tail[0][0],3)
        launches.append(r)
    return launches

def report(games):
    summary={}
    for game in games:
        tag=game['tag']
        version=int(game['mod'][-1])
        zero=game['map']=='gravity'
        check(game['mode']==('personalities' if version==3 else 'ff-guns'),tag)
        check([s['slot'] for s in game['seats']]==[0,1],tag)
        records=[]
        for s in game['seats']:
            check(s['rank']==(7 if version==3 else 8) and s['live']>0 and s['fps']>0,tag)
            check(re.fullmatch(r'[a-f0-9]{64}',s['log_sha256']),tag)
            e=s['events']
            all_events=[x for x in e if isinstance(x,dict)]
            check(any(x['event']=='detected' and int(x['version'])==version for x in all_events),tag)
            if version==3:
                check(any(x.get('role')=='Mandalorian' and int(x['jet'])>=0 for x in all_events),tag)
            if tag.startswith('peer'):
                kind='peer' if s['slot']==1 else 'mode'
                check(any(x['event']==kind and x['model'].lower()=='redmandot.3do' and
                          (kind=='mode' or x['slot']=='0') for x in all_events),tag)
            samples=[x for x in e if isinstance(x,list)]
            check(all(len(x)==14 and 0<=x[8]<=500 and x[9] in (0,1) for x in samples),tag)
            details=flights(e,zero)
            info=dict(slot=s['slot'],launches=len(details),reported_off=sum(f['reported_off'] for f in details))
            if samples:
                info.update(fuel_end=samples[-1][8],confirmed_off=sum(f.get('motor_off',False) for f in details),
                            airborne_trigger=sum(f.get('air_trigger',False) for f in details))
                if not zero:
                    info.update(landed=sum('landed_after' in f for f in details),
                                lifts=sum(f.get('peak_gain',0)>=.25 for f in details),
                                lifts_landed=sum(f.get('peak_gain',0)>=.25 and 'landed_after' in f for f in details))
            info['flights']=details
            records.append(info)
        summary[tag]=records
    return summary

if __name__=='__main__':
    for row in (ROOT/'SHA256SUMS').read_text().splitlines():
        digest,name=row.split('  ',1)
        check(name in ('README.md','verify.py','flights.json','summary.json'),'Unexpected member')
        check(sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    games=json.loads((ROOT/'flights.json').read_text())
    summary=report(games)
    check(summary==json.loads((ROOT/'summary.json').read_text()),'Summary mismatch')
    groups={g['tag']:g for g in games}
    for suffix in ('2','3'):
        for key in ('mode','map','episode_sha','seconds','rules'):
            check(groups['control'+suffix][key]==groups['trace'+suffix][key]==groups['final'+suffix][key],key)
    print('Verified',len(games),'private pairs and both peer model checks.')
