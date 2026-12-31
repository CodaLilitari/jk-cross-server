"""Offline consistency checks for ManoWar private native practice extracts."""
import hashlib, json, math, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = "36852654ac91e6b487b767e80d0adf7ef74abacd0be33c8c9aaad1e0efd377e8"
LAUNCHER = "de47fc02bed5c654a593847e4eee703bb3ef8892779c8136ee544cd35e4659f3"
CASES = {
    "wbw": (3,"ctf","br_ctf_challenge.jkl",20), "stock": (2,"ctf","c3.jkl",22),
    "c1": (2,"ctf","c1.jkl",32), "dm2": (2,"dm","cc.jkl",20),
    "dm3": (3,"dm","cave2.jkl",20), "tdm2": (2,"tdm","m_boss17.jkl",20),
    "tdm3": (3,"tdm","mdm02_freezer.jkl",16), "ktfy": (3,"ktfy","k5.jkl",35),
    "friendly": (3,"ktfy-friendly","k1.jkl",29), "gravity": (3,"dm","gravity.jkl",20)
}
FLAGS = {"ctf":"0xa7", "dm":"0x80", "tdm":"0x183", "ktfy":"0x285", "ktfy-friendly":"0x287"}

def check(ok, label):
    if not ok:
        raise ValueError(label)

def summarize(bundle):
    check(bundle["version"] == 1 and [x["id"] for x in bundle["runs"]] == list(CASES), "matrix")
    check(all(bundle["harness_sha256"][f"final/{key}/jk-bot-jkzone"]==ENGINE for key in ("relink","again")), "relink")
    results = []
    all_cad = []
    after = []
    gap = bundle["join_gap"]
    check(gap["tag"]=="tdm3/yun" and gap["game_ms"]==[2,19] and 1300e6<gap["wall_ns"]<1310e6 and min(gap["peers_within_interval"].values())>0,"join interval")
    for run in bundle["runs"]:
        key = run["id"]
        version, mode, level, seconds = CASES[key]
        seats = {s["id"]:s for s in run["seats"]}
        identity = run["bound_files"]
        argv = run["options"]
        arg = lambda x: argv[argv.index(x)+1]
        check(run["gameplay_mod"] == "manowar"+str(version), key)
        check(arg("--mode") == mode and arg("--map") == level and int(arg("--seconds")) == seconds == run["seconds"], key)
        check(run["termination"] == "duration_complete" and run["loopback_only"] and run["hit_rules"]=="classic", key)
        check(identity["jk-bot-jkzone"]==ENGINE and identity["jkzone.py"]==LAUNCHER and run["episode"] in identity, key)
        check(all(re.fullmatch("[0-9a-f]{64}",h) for h in list(identity.values())+[run["sess_sha256"]]),key)
        check(set(seats) == {arg("--host-seat"),*arg("--seats").split(",")}, key)
        check({s["slot"] for s in seats.values()}==set(range(4 if key=="tdm3" else 2)),key)
        check(len({s["runtime"]["map_sha256"] for s in seats.values()})==1,key)
        roles = dict(x.split("=") for x in arg("--personalities").split(",")) if version==3 else {}
        for name, s in seats.items():
            tag = key + "/" + name
            check(s["joined"] and s["returncode"] == -15 and s["runtime"]["map"].lower()==level,tag)
            check(s["nav_samples"]>0 and s["moving_samples"]>0, tag)
            events = lambda kind: [x for x in s["events"] if x["event"]==kind]
            phases = events("mode")
            check(phases and all(x["flags"]==FLAGS[mode] and x["version"]==version for x in phases),tag)
            check(all(x["world_gravity"]==(0 if key=="gravity" else 4) for x in phases),tag)
            if version==3:
                check(s["role"].casefold()==roles[name].casefold() and {x["role"] for x in events("class")}=={s["role"]},tag)
                if s["role"]!="Mandalorian":
                    check(not events("ignite") and not s["jet"],tag)
            final = phases[-1]
            team = final["team"]
            check(team==s["navigation"][-1][1],tag)
            ctf, kfy = s["context_ctf"], s["context_ktfy"]
            check(bool(ctf)==(mode=="ctf") and bool(kfy)==mode.startswith("ktfy"),tag)
            assigned = next((x["t"] for x in phases if x["team"]), None)
            update = "observed"
            if mode=="ctf":
                check(ctf[0]["team"]==s["requested_team"] and ctf[0]["map"].lower()==level,tag)
                check(all(assigned is not None and x["t"] >= assigned for x in events("ignite")),tag)
                check(all(assigned is not None and x[0]>=assigned for x in s["jet"] if x[9]>0),tag)
                if tag=="c1/lily":
                    check(team==0 and assigned is None and s["first_sector"]==261 and s["navigation"][-1][2]=="join",tag)
                    update = "guest remained unassigned"
                else:
                    check(team==s["requested_team"]>0 and s["navigation"][-1][2:4]==["capture",1],tag)
            elif mode=="tdm":
                check(team==s["requested_team"]>0, tag)
            else:
                check(team==(2 if key=="friendly" else 0),tag)
            if kfy:
                check(kfy[0]["map"].lower()==level and kfy[0]["ysalamiri"]>=0,tag)
            if name=="red" and mode not in ("ctf","tdm"):
                check(final["model"]=="redmandot.3do" and any(x["event"]=="peer" and x["slot"]==s["slot"] and x["model"]==final["model"] for x in seats["lily"]["events"]),tag)
            cad = s["cadence"]
            all_cad.extend(cad)
            after.extend(cad[1:])
            check(cad and all(x["frames"]>0 and x["ns"]>0 and 0<=x["over100"]<=x["over50"]<=x["over33"] for x in cad),tag)
            jets = s["jet"]
            bursts = [x for x in jets if x[9]>0]
            if events("engaged"):
                check(bursts and min(x[8] for x in jets)<500,tag)
            rise = []
            land = 0
            for i, start in enumerate(events("ignite")):
                until = (events("ignite") + [{"t":math.inf}])[i+1]["t"]
                window = [x for x in jets if start["t"]<=x[0]<until]
                if not window:
                    continue
                life = window[0][1]
                flight = [x for x in window if x[1]==life]
                active = [x for x in flight if x[9]>0]
                if active:
                    rise.append(round(max(x[2] for x in active)-start["z"],3))
                    land += int(any(x[0]>active[-1][0] and x[4] and not x[9] for x in flight))
            results.append(dict(seat=tag, result=update, role=s["role"], flags=final["flags"], team=team, first_team_s=assigned,
                final_model=final["model"], first_sector=s["first_sector"], sectors=s["distinct_sectors"],
                jet_engaged=len(events("engaged")), jet_off=len(events("off")), motor_samples=len(bursts), grounded_after_motor=land,
                max_motor_rise=max(rise,default=None), min_fuel=min((x[8] for x in jets),default=None),
                final_sample_motor=jets[-1][9] if jets else None, **timing(cad)))
    return dict(rooms=len(CASES), clients=len(results), requested_seconds=sum(x[3] for x in CASES.values()),
                cadence=timing(all_cad), after_first_window=timing(after), details=results)

def timing(cad):
    total = lambda key: sum(x[key] for x in cad)
    return dict(frames=total("frames"),sampled_s=round(total("ns")/1e9,3),fps=round(total("frames")*1e9/total("ns"),3),
        over33=total("over33"), over50=total("over50"), over100=total("over100"), max_ms=max(x["max_ms"] for x in cad))

if __name__=="__main__":
    for line in (HERE/"SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ",1)
        check(name in ("runs.json","summary.json","verify.py","README.md") and
              hashlib.sha256((HERE/name).read_bytes()).hexdigest()==digest,name)
    out = summarize(json.loads((HERE/"runs.json").read_text()))
    check(out==json.loads((HERE/"summary.json").read_text()), "derived summary")
    print("Extracts consistent. 10 rooms, 22 clients. Custom c1 guest remained unassigned.")
    print("Sampled native cadence:",out["cadence"])
    print("Excluding each first window:",out["after_first_window"])
