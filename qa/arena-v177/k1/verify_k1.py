"""Check v177 K1 solo navigation measurements (Python 3.9+, standard library).

Use python3 verify_k1.py in the same directory as k1-lift.csv.
Use --logs PATH_TO_RUNS to also recompute each row from local private logs.
The default checks table integrity, schedule, matched inputs and arithmetic.

Bot_Lilitari, stock MotS JKM_SABER msb4_k1, 120 simulated seconds per
run at 60 control frames/s. The private native fixture places the bot
once on an existing player start, before input, then samples every 15
frames. Both builds use the same timing, rank, seed and starting pose.
Seeds 50xx were used in development. Seeds 71xx repeat the same starts
as a check. Some deterministic trajectories can repeat across seeds.
No human, opponents, scoring comparison or live latency are represented.

Coverage counts distinct half-unit XYZ grid cells and sectors per run,
using live samples. Sums across runs count a location once per run.
A stationary interval ends when any coordinate moves more than 0.21
units from the first sample. Idle counts 0.25 s per stationary sample
from the 5 s threshold onward. Sector times count live samples before
the 120 s endpoint. Landing requires a live observation in sector 83
beyond the lift aperture at floor height before the first death.
High-platform clearance is the first live sample below z=0.15 in
the starting sector. The opening trace covers the first 10 seconds
including each endpoint, recorded at 4 Hz. Digests cover uncompressed
logs and instrumented test engines. Source
identity hashes LF-terminated lines 'file_sha256  basename' sorted by name
for files directly under src/AI. Hashes do not prove independent provenance.
"""
import argparse
import csv
import gzip
import hashlib
import io
import math
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
TABLE_SHA256 = "1d37b25fb54c166eb3ece98d33917c13b06831d0eda850da239bd543edabb840"
MAP_SHA256 = "1daef0b8061d46e56b429bd92b6deb0f039a3ae9498034f08a631337336b1113"
STARTS = {10:180,11:220,14:180,15:239,16:274,17:208,18:208,19:209,
          20:97,23:67,25:83,26:83,27:300,28:300,29:300}
UPPER = (15,16,20,27,28,29)
BUILDS = ("v176","v177")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def schedule():
    for group in (50,71):
        for slot, sector in STARTS.items():
            for force in (0,1):
                yield dict(seed=100*group+slot, spawn=slot, sector=sector,
                           rank=8*force, seconds=120, map_sha256=MAP_SHA256)

def parse(folder, b, row):
    seed, slot, sector, rank = (int(row[k]) for k in ("seed","spawn","sector","rank"))
    group = ("control" if seed<6000 else "fresh24") if b=="v176" else f"k1lift-{seed//100}"
    path = folder/group/f"JKM_SABER-msb4_k1-{seed}-{int(rank!=0)}.log.gz"
    raw = gzip.decompress(path.read_bytes())
    s = raw.decode("latin1")
    require(re.findall(r"^SPAWN .*",s,re.M)==[f"SPAWN {slot} sec={sector}"], f"{path} spawn")
    ctx = re.findall(r"^BOT_RED_CONTEXT .*",s,re.M)
    require(len(ctx)==1, f"{path} context")
    cfg = dict(k.split("=",1) for k in ctx[0].split() if "=" in k)
    for k, v in dict(name="Bot_Lilitari",map="msb4_k1.jkl",map_sha=MAP_SHA256,
                     rank=str(rank),sabers="1",force=str(int(rank!=0)),flags="3080").items():
        require(cfg[k]==v, f"{path} {k}")
    finish = re.findall(r"^FINISH .*",s,re.M)
    require(len(finish)==1 and re.fullmatch(r"FINISH msb4_k1\.jkl 7200 120000 1 12416 [1-9][0-9]*",finish[0]),
            f"{path} finish")
    lines = re.findall(r"^WALK (.*)",s,re.M)
    require(len(lines)==481, f"{path} length")
    sectors, cells, trail = set(), set(), []
    idle = peak = ticks = upper = recess = landed = 0
    clearance = None
    for i,line in enumerate(lines):
        x = list(map(float,line.split()))
        require(len(x)==23 and x[0]==i*15 and all(map(math.isfinite,x)), f"{path} frame {i}")
        pos = tuple(x[1:4])
        sec = int(x[4])
        if i==0:
            require(sector==sec and x[20]==1, f"{path} opening")
            start = ",".join(f"{q:.3f}" for q in pos)
        trail.append(" ".join(line.split()[0:8]))
        if x[20]==0:
            ticks = 0
            continue
        if slot in (14,17) and clearance is None and sec==sector and pos[2]<.15 and x[6]==0:
            clearance=i/4
        sectors.add(sec)
        cells.add(tuple(math.floor(q*2) for q in pos))
        if not ticks or any(abs(a-b)>.21 for a,b in zip(origin,pos)):
            ticks = 1
            origin = pos
        else:
            ticks += 1
        peak=max(peak,ticks)
        idle+=int(ticks>=21)
        if i<480:
            upper+=int(sec==97)
            recess+=int(sec==28)
        if sec==83 and x[6]==0 and abs(pos[2]-.595)<.035 and math.hypot(pos[0],pos[1]+.375)>.36:
            landed=1
    return dict(start=start,clearance_s=clearance if clearance is not None else "",
                opening_sha256=sha(("\n".join(trail[:41])+"\n").encode()),
                edges=int(finish[0].split()[-1]),cells=len(cells),sectors=len(sectors),deaths=int(x[6]),
                idle_s=idle/4,peak_s=(peak-1)/4,s97_s=upper/4,s28_s=recess/4,
                floor83=landed,trace_sha256=sha(("\n".join(trail)+"\n").encode()),log_sha256=sha(raw))

def check(rows, logs):
    expected=list(schedule())
    require(len(rows)==len(expected),"Need all pairs")
    ids={}
    for row,plan in zip(rows,expected):
        where=str(plan["seed"])+" rank "+str(plan["rank"])
        require(all(row[k]==str(v) for k,v in plan.items()),where+" settings")
        require(row["v176_start"]==row["v177_start"],where+" pose")
        if plan["spawn"] in (14,17):
            require(row['v176_opening_sha256']==row['v177_opening_sha256'],where+" platform opening")
            require(row['v176_clearance_s']==row['v177_clearance_s']=="6.0",where+" grounded")
        for key, val in row.items():
            if key.endswith("_sha256"):
                require(re.fullmatch("[a-f0-9]{64}",val),where+" invalid hash")
        for b in BUILDS:
            for k in ("engine_sha256","ai_sha256"):
                tag=b+"_"+k
                require(ids.setdefault(tag,row[tag])==row[tag],where+" changed input")
            for k in ("s97_s","s28_s","idle_s","peak_s"):
                val=float(row[b+"_"+k])
                require(0<=val<=120 and (4*val).is_integer(),where+" sample")
            require(float(row[b+"_s97_s"])+float(row[b+"_s28_s"])<=120,where+" occupancy")
            require(row[b+"_floor83"] in ("0","1"),where+" landing")
            if logs:
                for k,v in parse(logs,b,row).items():
                    require(row[b+"_"+k]==str(v),where+" "+b+" mismatch "+k)
    for key in ("engine_sha256","ai_sha256"):
        require(ids["v176_"+key]!=ids["v177_"+key],"Control and candidate identical")

def results(rows, label):
    def pair(k):
        return "/".join(f"{sum(float(r[b+'_'+k]) for r in rows):g}" for b in BUILDS)
    print(f"{label:19} n={len(rows):2}  cells {pair('cells')}  sectors {pair('sectors')}  "
          f"idle_s {pair('idle_s')}  sector97_s {pair('s97_s')}  sector28_s {pair('s28_s')}  "
          f"floor83 {pair('floor83')}  deaths {pair('deaths')}")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs",type=Path)
    args=parser.parse_args()
    data=(HERE/"k1-lift.csv").read_bytes().replace(b"\r\n",b"\n")
    require(sha(data)==TABLE_SHA256,"CSV differs from the reference table")
    rows=list(csv.DictReader(io.StringIO(data.decode("ascii"))))
    check(rows,args.logs)
    print("Verified table and raw logs." if args.logs else "Verified table only.")
    print("All totals v176/v177. Each row is one matched pair.")
    results(rows,"All starts")
    for group in (50,71):
        results([r for r in rows if int(r["seed"])//100==group],str(group)+"xx")
    for rank in (0,8):
        results([r for r in rows if int(r["rank"])==rank],f"Rank {rank}")
    for label,slots in (("Upper",UPPER),("Sector 209",(19,)),("High platforms",(14,17)),("Low platforms",(10,18))):
        results([r for r in rows if int(r["spawn"]) in slots],label)
    same=sum(r['v176_trace_sha256']==r['v177_trace_sha256'] for r in rows)
    print(f"{same}/{len(rows)} pairs have identical sampled trajectories, sectors, health and deaths.")
    print("8/8 high-platform pairs reach the low floor by 6.0 s and match through 10.0 s.")
    print("Unique sampled trajectories per build",*(len({r[b+"_trace_sha256"] for r in rows}) for b in BUILDS))

if __name__=="__main__":
    main()
