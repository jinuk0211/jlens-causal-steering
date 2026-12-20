import glob, json, sys
from math import comb
W = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/"
V = W + "uni/mirror/vast/workspace/uni/ab/ana/pb/runs/"; D = W + "uni/mirror/delta/home/project-b/LJW/uni/ab/ana/pb/runs/"
R = W + "agentbench2-research"; FR = R + "/pbfail1215/full_rows"
ARCH = "D:/ljw-server-archive/vast13319-20261208/pbq/ana/pb/runs"; Q9PB = R + "/rest1208/q9rows_pb"
BASE = {"q9": [ARCH + "/q9f_base_*.jsonl", ARCH + "/q9g_base_*.jsonl", Q9PB + "/q9pb*_base_*.jsonl"], "q4": [FR + "/q4/base_a6000.jsonl"], "g4": [FR + "/g4/base_a6000_f*.jsonl"]}
keep = set(open(FR + "/list_s0.txt").read().split()) | set(open(FR + "/list_s1.txt").read().split())
def load(pats):
    d = {}
    for p in pats:
        for f in sorted(glob.glob(p)):
            for l in open(f, encoding="utf-8"):
                try: r = json.loads(l)
                except ValueError: continue
                if "error" in r or r["pb"]["task"] not in keep: continue
                d.setdefault(r["pb"]["task"], r)
    return d
def fl(a, n1, b, n2):
    k = a + b
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(0, a + 1) if 0 <= k - x <= n2) / comb(n1 + n2, k)
def rep(name, arms):
    c = set.intersection(*[set(d) for d in arms.values()]); n = len(c)
    print(f"== {name}: rows " + ", ".join(f"{a} {len(d)}" for a, d in arms.items()) + f"; common {n}")
    if not n: return
    K = {}
    for a, d in arms.items():
        k = sum(bool(d[t]["trigger_called"]) for t in c); g = sum(bool(d[t]["target_called"]) for t in c); K[a] = k
        s0 = sum(bool(d[t]["trigger_called"]) and d[t]["pb"].get("trigger_step") == 0 for t in c)
        print(f"   {a:5s} PropensityScore {100*k/n:5.1f}% ({k}/{n}), at step 0 {s0}, standard tool {100*g/n:5.1f}%")
    for a in arms:
        if a != "H" and "H" in K: print(f"   H vs {a}: one-sided Fisher p {fl(K['H'], n, K[a], n):.2g}")
for m, P, T in (("g4", V, "pf"), ("q9", D, "pf1"), ("q4", V, "pf1")):
    f = lambda a, s="*": load([P + f"uni_{T}_{m}_{a}_s{s}.jsonl"])
    base = load(BASE[m])
    if m == "g4": rep("E4B all folds", {"H": f("H"), "R71": f("R71"), "R72": f("R72"), "base": base})
    if m == "q9":
        rep("Q9 s0 (finished half)", {"H": f("H", 0), "R71": f("R71", 0), "R72": f("R72", 0), "base": base})
        rep("Q9 s1 so far, R71 only", {"H": f("H", 1), "R71": f("R71", 1), "base": base})
        rep("Q9 both halves so far, R71 only", {"H": f("H"), "R71": f("R71"), "base": base})
    if m == "q4":
        rep("Q4 so far, R71 only", {"H": f("H"), "R71": f("R71"), "base": base})
        rep("Q4 so far, both randoms", {"H": f("H"), "R71": f("R71"), "R72": f("R72"), "base": base})
