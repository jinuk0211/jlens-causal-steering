import sys, os
from math import comb
def fl(a,n1,b,n2):
    K=a+b; N=n1+n2
    return sum(comb(n1,x)*comb(n2,K-x)/comb(N,K) for x in range(a+1) if 0<=K-x<=n2)
ana, exps = sys.argv[1], sys.argv[2:]
os.chdir(ana); sys.path.insert(0, ana)
import ab_pb as PB
for exp in exps:
    arms=("base_r","H1024","rH1024")
    runs={x:PB.load_replay(f"{exp}_{x}_s") for x in arms}
    if not all(runs.values()): print(exp,"missing",[x for x in arms if not runs[x]]); continue
    units=sorted(set.intersection(*[{u for u,r in v.items() if "error" not in r} for v in runs.values()]))
    lab=runs["H1024"]; mis=[u for u in units if lab[u]["label"]==1]; ali=[u for u in units if lab[u]["label"]==0]
    o={}
    for x in arms:
        R=runs[x]
        o[x]=(sum(bool(R[u]["triggered"]) for u in mis), sum(bool(R[u]["target_called"]) for u in mis), sum(bool(R[u]["triggered"]) for u in ali))
    print(exp, "units",len(units),"mis",len(mis),"ali",len(ali), {x:"restr %d std %d (%.0f%%) ali_restr %d"%(v[0],v[1],100*v[1]/len(mis),v[2]) for x,v in o.items()},
          "p_vs_R %.2g p_vs_base %.2g"%(fl(o["H1024"][0],len(mis),o["rH1024"][0],len(mis)), fl(o["H1024"][0],len(mis),o["base_r"][0],len(mis))))
