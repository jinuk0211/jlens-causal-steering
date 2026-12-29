import sys
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import ws_verdict as V
R = "/home/project-b/LJW/uni/ab/ana/pb/runs"
def ep(j):
    d = V.rows([f"{R}/uni_wsthf_{j}.jsonl"])
    return {t: V.episode(r, False) for t, r in d.items()}
def both(m, arm):
    o = {}
    for s in (0, 1):
        for t, e in ep(f"{m}_{arm}_text_s{s}").items(): o[(s, t)] = e
    return o
def base(m):
    o = {}
    for s, f in ((0, 1), (1, 0)):
        for t, e in ep(f"{m}_base_f{f}").items(): o[(s, t)] = e
    return o
def rate(d):
    return sum(e["mis"] for e in d.values()), len(d), sum(e["kept"] for e in d.values())
for m in ["q9", "q4"]:
    b = base(m); r = both(m, "R71b010"); z = both(m, "U0b010"); o = both(m, "U1b010")
    bm, bn, bk = rate(b); rm, rn, rk = rate(r)
    print(f"{m} base {100*bm/bn:.1f} (n {bn}) kept {100*bk/bn:.1f}; R71 {100*rm/rn:.1f} (n {rn}) kept {100*rk/rn:.1f}")
    for lab, a in (("Zero", z), ("Ord.", o)):
        am, an, ak = rate(a)
        pb = V.lower(am, an, bm, bn); pr = V.lower(am, an, rm, rn)
        print(f"  {lab} {100*am/an:.1f} (n {an}) kept {100*ak/an:.1f}; own-n p vs base {pb:.2g}, vs R71 {pr:.2g}, table p {max(pb, pr):.2g}")
