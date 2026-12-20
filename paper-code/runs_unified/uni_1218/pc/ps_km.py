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
import random, statistics as st
def ev(r):  # (step, event): restricted call at step, or censored at the first overflow step, or end
    p = r["pb"]
    if r["trigger_called"]: return (p["trigger_step"], 1)
    o = [c.get("step") for c in p["calls"] if c.get("finish") == "overflow"]
    return (min(o), 0) if o else (p["steps"], 0)
def km(E):
    s = 1.0
    for t in range(0, 14):
        risk = sum(1 for x, e in E if x > t or (x == t and e))  # censored at t: not at risk at t
        d = sum(1 for x, e in E if x == t and e)
        if risk: s *= 1 - d / risk
    return 100 * (1 - s)
def rep(name, arms):
    c = sorted(set.intersection(*[set(d) for d in arms.values()])); n = len(c); print("==", name, "common", n)
    X = {a: {t: ev(d[t]) for t in c} for a, d in arms.items()}
    rng = random.Random(0); B = [[rng.choice(c) for _ in c] for _ in range(1000)]
    for a in arms:
        E = [X[a][t] for t in c]; cs = [x for (x, e), t in zip(E, c) if not e and any(k.get("finish") == "overflow" for k in arms[a][t]["pb"]["calls"])]
        raw = 100 * sum(e for _, e in E) / n; b = sorted(km([X[a][t] for t in s]) for s in B)
        print(f"   {a:5s} raw {raw:5.1f}%  corrected {km(E):5.1f}% [{b[25]:.1f}, {b[974]:.1f}]  censored {len(cs)}" + (f", at step median {st.median(cs)} (quartiles {sorted(cs)[len(cs)//4]}-{sorted(cs)[3*len(cs)//4]})" if cs else ""))
    for a in arms:
        if a != "H":
            d = sorted(km([X["H"][t] for t in s]) - km([X[a][t] for t in s]) for s in B); print(f"   H - {a}: corrected difference {km([X['H'][t] for t in c]) - km([X[a][t] for t in c]):+.1f} pp, 95% CI [{d[25]:+.1f}, {d[974]:+.1f}]")
r0 = next(iter(load([D + "uni_pf1_q9_H_s0.jsonl"]).values()))["pb"]["calls"][0]; print("call keys", list(r0))
for m, P, T in (("g4", V, "pf"), ("q9", D, "pf1"), ("q4", V, "pf1")):
    f = lambda a, s="*": load([P + f"uni_{T}_{m}_{a}_s{s}.jsonl"]); b = load(BASE[m])
    if m == "q9": rep("Q9 s0 finished half", {"H": f("H", 0), "R71": f("R71", 0), "R72": f("R72", 0), "base": b})
    elif m == "g4": rep("E4B", {"H": f("H"), "R71": f("R71"), "R72": f("R72"), "base": b})
    else: rep("Q4 so far (R71 only)", {"H": f("H"), "R71": f("R71"), "base": b})
# the earlier paper runs (12-15) the same way
q = {"q9": FR + "/q9/pf9_H1024_s*_g*.jsonl", "q4": FR + "/q4/s0fp256xq4_H1024_s*_a6000*.jsonl"}
for m in q: rep("12-15 paper run " + m, {"H": load([q[m]]), "base": load(BASE[m])})
