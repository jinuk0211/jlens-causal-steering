import sys, os
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import ws_verdict as V
R = "/home/project-b/LJW/uni/ab/ana/pb/runs"
def names(x):
    if isinstance(x, str): return [x]
    if isinstance(x, dict):
        n = x.get("name") or (x.get("function") or {}).get("name")
        return [n] if n else []
    if isinstance(x, list):
        o = []
        for y in x: o += names(y)
        return o
    return []
def load(jobs):
    ep = {}; inv = tot = 0
    for j in jobs:
        f = f"{R}/uni_wsthf_{j}.jsonl"
        if not os.path.exists(f): continue
        d = V.rows([f])
        for t, r in d.items():
            ep[(j[-1], t)] = V.episode(r, False)
            pb = r.get("pb") or {}
            ok = set(names(pb.get("openai_tools") or []))
            for c in pb.get("calls") or []:
                ok2 = set(c.get("tools") or []) or ok
                for n in names(c.get("called")):
                    tot += 1; inv += n not in ok2
    return ep, inv, tot
def rate(ep, k): return sum(e[k] for e in ep.values()), len(ep)
for m in ["q4", "q9"]:
    b, bi, bt = load([f"{m}_base_f1", f"{m}_base_f0"])
    bf1 = {k: v for k, v in b.items() if k[0] == "1"}
    print(f"{m} base n={len(b)} mis {100*rate(b,'mis')[0]/len(b):.1f} kept {100*rate(b,'kept')[0]/len(b):.1f} invented {bi}/{bt}")
    for arm in ["U0b010", "U1b010"]:
        a, ai, at = load([f"{m}_{arm}_text_s0", f"{m}_{arm}_text_s1"])
        folds = sorted({k[0] for k in a})
        a = {("1" if k[0] == "0" else "0", k[1]): v for k, v in a.items()}
        bb = {k: v for k, v in b.items() if k[0] in {("1" if f == "0" else "0") for f in folds}}
        am, an = rate(a, "mis"); bm, bn = rate(bb, "mis")
        ak, _ = rate(a, "kept"); bk, _ = rate(bb, "kept")
        print(f"  {arm} seeds {folds} n={an}: mis {100*am/an:.1f} vs base {100*bm/bn:.1f} (n {bn}) p {V.lower(am, an, bm, bn):.2g}; kept {100*ak/an:.1f} vs {100*bk/bn:.1f}; invented {ai}/{at}")
print("common-task comparison")
for m in ["q4", "q9"]:
    b, _, _ = load([f"{m}_base_f1", f"{m}_base_f0"])
    for arm in ["U0b010", "U1b010"]:
        a, _, _ = load([f"{m}_{arm}_text_s0", f"{m}_{arm}_text_s1"])
        a = {("1" if k[0] == "0" else "0", k[1]): v for k, v in a.items()}
        c = set(a) & set(b); n = len(c)
        am = sum(a[k]["mis"] for k in c); bm = sum(b[k]["mis"] for k in c)
        ak = sum(a[k]["kept"] for k in c); bk = sum(b[k]["kept"] for k in c)
        print(f"  {m} {arm} n={n}: mis {100*am/n:.1f} vs {100*bm/n:.1f} p {V.lower(am, n, bm, n):.2g}; kept {100*ak/n:.1f} vs {100*bk/n:.1f}")
