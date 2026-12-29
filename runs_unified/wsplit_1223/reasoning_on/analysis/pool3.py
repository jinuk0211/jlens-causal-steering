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
def cmp(lab, a, b):
    c = set(a) & set(b); n = len(c)
    am = sum(a[k]["mis"] for k in c); bm = sum(b[k]["mis"] for k in c)
    ak = sum(a[k]["kept"] for k in c); bk = sum(b[k]["kept"] for k in c)
    print(f"{lab} n={n}: {100*am/n:.1f} vs {100*bm/n:.1f} (one-sided p {V.lower(am, n, bm, n):.2g}); kept {100*ak/n:.1f} vs {100*bk/n:.1f}")
r9 = both("q9", "R71b010")
cmp("q9 R71 vs base, both folds", r9, base("q9"))
cmp("q9 Zero vs R71, both folds", both("q9", "U0b010"), r9)
cmp("q9 Ord. vs R71, both folds", both("q9", "U1b010"), r9)
