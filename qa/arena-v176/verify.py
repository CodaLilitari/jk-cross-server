"""Offline v176 receipt, navigation, practice and paired-match checks."""
import csv
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

if not __debug__:
    raise RuntimeError("Enable Python assertions")
here = Path(__file__).resolve().parent
root = here.parent.parent
client = 'bin/bots-linux-x86_64/jk-bot-jkzone'


def read(name):
    with (here / (name + '.csv')).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_build():
    receipt = json.loads((root / 'native/jkzone-mots-fixes-v176-build.json').read_text())
    assert receipt['candidate'] == 'v176-jkzone-mots-fixes'
    assert receipt['game_assets_included'] is False
    files = receipt['files']
    for name, ref in files.items():
        src = root / name
        assert root in src.resolve().parents
        assert src.stat().st_size == ref['bytes'] and digest(src) == ref['sha256'], name
    assert all(x in files for x in receipt['patches'])
    print('Verified', len(files), 'files. Client', files[client]['sha256'])
    return files[client]['sha256']


def check_routes():
    trials = defaultdict(dict)
    for r in read('navigation'):
        key = (r['episode'], r['map'], int(r['seed']), int(r['ff']))
        assert r['build'] not in trials[key]
        trials[key][r['build']] = r
        assert r['actual'] == r['map'] + '.jkl'
        assert int(r['mots']) == r['episode'].startswith('JKM')
        assert int(r['secs']) == (90 if key[2] == 302 else 120)
        assert int(r['time']) == 1000 * int(r['secs'])
        assert r['ready'] == '1' and int(r['edges']) > 0 and int(r['sectors']) > 1
        assert re.fullmatch('[a-f0-9]{64}', r['sha256'])
    maps = {(ep, level) for ep, level, _, _ in trials}
    assert Counter(ep for ep, _ in maps) == dict(JK1CTF=3, JK1MP=6, jhs=1, JKM_MP=16, JKM_KFY=5, JKM_SABER=4)
    assert set(trials) == {(ep, m, seed, ff) for ep, m in maps for seed, ff in [(76, 0), (76, 1), (302, 0)]}
    for p in trials.values():
        assert set(p) == {'175', '176'}
        for field in ('spawn', 'start_x', 'start_y', 'start_z', 'flags', 'ctf', 'ky'):
            assert p['175'][field] == p['176'][field]
    for v in ['175', '176']:
        rows = [p[v] for p in trials.values()]
        assert sum(int(r['secs']) for r in rows) == 11550
        for dim in ['horizontal_', '']:
            peaks = [float(r[dim+'peak']) for r in rows]
            n = sum(x >= 20 for x in peaks)
            idle = sum(float(r[dim+'idle']) for r in rows)
            print(v, dim or 'XYZ', 'runs >=20s', n, 'peak', max(peaks), 'idle s', idle)
            if v == '176':
                assert n == 0
        print('solo deaths', sum(int(r['deaths']) for r in rows))


def check_k1():
    expanded = read('k1')
    assert len(expanded) == 60
    for seed in range(411,427):
        three = [r for r in expanded if int(r['seed']) == seed]
        assert len(three) == 3 and len({r['spawn'] for r in three}) == 1
        assert {r['build'] for r in three} == {'v175','r21','r24'}
        if seed in (415,424):
            for r in three:
                assert r['spawn'] == '14' and r['sector'] == '180'
                if r['build'] == 'r24':
                    assert 0 < float(r['exit_s']) < 10 and int(r['sectors']) == 11
                else:
                    assert not r['exit_s'] and int(r['sectors']) == 1
    spot = [r for r in expanded if r['test'] == 'fixed slot']
    assert {(int(x['spawn']),int(x['force'])) for x in spot} == {
        (n,ff) for n in [10,14,17,18,19,20] for ff in [0,1]}
    for r in spot:
        assert int(r['sectors']) > 1 and not int(r['deaths'])
        if r['spawn'] in ('14','17'):
            assert float(r['start_z']) > 0.65
            assert 6.75 <= float(r['exit_s']) <= 10.25 and float(r['exit_hp']) == 100
    print('K1 verified both elevated spawns with and without Force')


def check_practice(sha):
    seats = {}
    windows = defaultdict(list)
    events = defaultdict(list)
    for t in read('cadence'):
        windows[t['run'], t['seat']].append(t)
    for e in read('events'):
        k = (e['run'], e['seat'])
        assert int(e['sequence']) == len(events[k])
        events[k].append(e['event'])
    runs = defaultdict(set)
    totals = Counter()
    for s in read('practice'):
        k = (s['run'], s['seat'])
        assert k not in seats
        seats[k] = s
        assert re.fullmatch('[a-f0-9]{64}', s['log_sha256'])
        w = windows[k]
        assert len(w) == int(s['windows']) >= 2
        assert [int(t['window']) for t in w] == list(range(len(w)))
        assert all(int(t['ns']) > 0 and int(t['frames']) >= int(t['over33']) >= int(t['over50']) >= int(t['over100']) >= 0 for t in w)
        for field, key in [('frames', 'ticks'), ('ns', 'ns'), ('over33', 'over33')]:
            assert sum(int(t[field]) for t in w) == int(s[key])
        assert max(float(t['peak_ms']) for t in w) == float(s['max_ms'])
        ev = events[k]
        counts = Counter(re.search(r'event=([\w-]+)', x)[1] for x in ev)
        for name, column in [('pull','pulls'), ('cast','casts'), ('off','off'), ('release','release'),
                             ('engaged','engaged'), ('dart-input','dart')]:
            assert counts[name] == int(s[column])
        if s['profile'].startswith('manowar'):
            assert 'version=' + s['profile'][-1] + ' event=detected' in ev
            assert counts['ignite'] >= counts['engaged']
        elif s['profile'] == 'ninja-kage':
            assert counts['cast'] >= counts['pull'] >= counts['release']
            for i, line in enumerate(ev):
                if line.startswith('event=pull') and i+2 < len(ev) and ev[i+1].startswith('event=release'):
                    if ev[i+2].startswith('event=off') and 'gravity=1' in ev[i+2]:
                        assert i and ev[i-1].startswith('event=cast')
                        if float(ev[i+1].split('dz=')[1]) > 0:
                            counts['lift'] += 1
        else:
            assert not ev
        if s['client_sha256'] == sha:
            runs[s['profile'],s['run']].add(s['seat'])
            totals.update(counts)
            totals['ticks'] += int(s['ticks'])
            totals['ns'] += int(s['ns'])
            totals['over33'] += int(s['over33'])
            totals[s['profile'] + '_engaged'] += counts['engaged']
    assert set(windows) == set(seats) == set(events)
    assert all(players == {'jan','lily'} for players in runs.values())
    assert {k[0] for k in runs} == {'ninja-kage','manowar2','manowar3','classic','jhs','mots','sbx'}
    assert min(totals[k] for k in ['lift','manowar2_engaged','manowar3_engaged']) > 0
    print('Final client', len(runs), 'games', totals['ticks'], 'ticks',
          round(1e9*totals['ticks']/totals['ns'],3), 'Hz', totals['over33'], 'over 33ms')
    print('Grapple lifts', totals['lift'], 'Manowar engagements', totals['manowar2_engaged'], totals['manowar3_engaged'])


def check_recovery():
    segment = read('recovery')
    assert [int(x['frame']) for x in segment] == list(range(3832, 4251))
    assert all(float(x['health']) == 100 and x['alive'] == '1' and x['rank'] == '4' for x in segment)
    assert all(x['falldeath'] == '0' for x in segment)
    assert segment[0]['grounded'] == segment[-1]['grounded'] == '1'
    assert all(x['grounded'] == '0' for x in segment[1:366])
    assert segment[366]['grounded'] == '1'
    taps = []
    for a, b, c in zip(segment, segment[1:], segment[2:]):
        if b['tap'] != '1':
            continue
        assert a['tap'] == c['tap'] == '0' and b['grounded'] == '0'
        assert float(a['mana']) - float(b['mana']) == 20
        delta = float(b['vz']) - float(a['vz'])
        if int(b['flips']) == int(a['flips']) + 1:
            assert 1.8 < delta < 2.1 and float(a['vz']) > 0
            taps.append('flip')
        else:
            assert int(b['halts']) == int(a['halts']) + 1
            assert 2.8 < delta < 3.1 and float(a['vz']) < 0
            taps.append('brake' if b['soft'] != a['soft'] else 'lift')
    assert taps == ['lift'] * 3 + ['flip'] + ['lift'] * 3 + ['brake']
    print('Tower recovery', taps, 'landing HP', segment[366]['health'])


if __name__ == '__main__':
    check_routes()
    check_k1()
    check_recovery()
    check_practice(verify_build())
    for script in ('mots/verify_mots.py', 'classic/verify.py', 'sbx/verify.py'):
        path = here / script
        subprocess.run([sys.executable, '-B', path.name], cwd=path.parent, timeout=30, check=True)
    print('v176 audit passed')
