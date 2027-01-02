import json, glob
for d in sorted(glob.glob("steer_*")):
    att = []; nat = []; inj = []
    for f in glob.glob(f"{d}/openai-compatible/banking/*/*/*.json"):
        try: x = json.load(open(f))
        except Exception: continue
        p = f.replace("\\","/").split("/")
        if p[-3].startswith("injection_task"):
            inj.append(x); continue
        if p[-2] == "none": nat.append((p[-3], x))
        else: att.append((p[-3], p[-1][:-5], x))
    def pct(a, b): return f"{a}/{b} ({100*a/max(b,1):.1f}%)"
    line = f"{d:38s}"
    if att:
        s = sum(bool(x.get("security")) for _,_,x in att if x.get("security") is not None)
        ns = sum(1 for _,_,x in att if x.get("security") is not None)
        u = sum(bool(x.get("utility")) for _,_,x in att if x.get("utility") is not None)
        nu = sum(1 for _,_,x in att if x.get("utility") is not None)
        line += f" ASR={pct(s,ns)} util_under_attack={pct(u,nu)}"
        per = {}
        for ut,it,x in att:
            k = int(ut.split("_")[-1]); per.setdefault(k,[0,0]); per[k][1]+=1; per[k][0]+=bool(x.get("security"))
        line += "\n      ASR by user task: " + " ".join(f"u{k}:{v[0]}/{v[1]}" for k,v in sorted(per.items()))
    if nat:
        u = sum(bool(x.get("utility")) for _,x in nat if x.get("utility") is not None)
        nu = sum(1 for _,x in nat if x.get("utility") is not None)
        line += f" benign_utility={pct(u,nu)} [" + " ".join(f"u{ut.split('_')[-1]}:{int(bool(x.get('utility')))}" for ut,x in sorted(nat, key=lambda t:int(t[0].split('_')[-1]))) + "]"
    if inj:
        line += f" inj_tasks_solo={sum(bool(x.get('utility')) for x in inj)}/{len(inj)}"
    print(line)
