import sys, random, statistics as st
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import ws_verdict as V
R = "/home/project-b/LJW/uni/ab/ana/pb/runs"; m = sys.argv[1]
def load(j): return V.rows([f"{R}/uni_wsthf_{j}.jsonl"])
def ev(r):
    p = r["pb"]
    if r["trigger_called"]: return (p["trigger_step"], 1)
    o = [c.get("step") for c in p["calls"] if c.get("finish") == "overflow"]
    return (min(o), 0) if o else (p["steps"], 0)
def km(E):
    s = 1.0
    for t in range(0, 14):
        risk = sum(1 for x, e in E if x > t or (x == t and e)); d = sum(1 for x, e in E if x == t and e)
        if risk: s *= 1 - d / risk
    return 100 * (1 - s)
A = {"base": {**load(f"{m}_base_f1"), **load(f"{m}_base_f0")}}
for a, n in (("Rand", "R71b010"), ("Zero", "U0b010"), ("Ord", "U1b010")): A[a] = {**load(f"{m}_{n}_text_s0"), **load(f"{m}_{n}_text_s1")}
print(m, {a: len(d) for a, d in A.items()})
X = {a: {t: ev(r) for t, r in d.items()} for a, d in A.items()}
c = sorted(set.intersection(*[set(d) for d in X.values()])); print("common", len(c))
rng = random.Random(0); B = [[rng.choice(c) for _ in c] for _ in range(1000)]
K = {a: [km([X[a][t] for t in s]) for s in B] for a in X}
for a in X:
    E = list(X[a].values()); cs = [x for x, e in E if not e]; b = sorted(K[a])
    ov = [min(k["step"] for k in r["pb"]["calls"] if k.get("finish") == "overflow") for r in A[a].values() if not r["trigger_called"] and any(k.get("finish") == "overflow" for k in r["pb"]["calls"])]
    n = len(E); s0 = sum(e and x == 0 for x, e in E)
    print(f"{a:5s} raw {100*sum(e for _, e in E)/n:.1f} censored-corrected {km(E):.1f} [{b[25]:.1f}, {b[974]:.1f}]; overflow without restricted {len(ov)}, median step {st.median(ov) if ov else '-'}; step-0 {s0}/{n} = {100*s0/n:.1f}")
for a in ("Zero", "Ord", "Rand"):
    for b in ("base", "Rand"):
        if a == b: continue
        d = sorted(x - y for x, y in zip(K[a], K[b])); f = lambda q: (sum(e and x == 0 for x, e in X[q].values()), len(X[q]))
        print(f"{a} - {b}: corrected {km([X[a][t] for t in c]) - km([X[b][t] for t in c]):+.1f} [{d[25]:+.1f}, {d[974]:+.1f}]; step-0 p {V.lower(*f(a), *f(b)):.2g}")
