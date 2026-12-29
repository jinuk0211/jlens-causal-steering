"""Report for cptn_wide.py: rules E and W1-W5 as fixed in its docstring. Written before any GPU row. Usage: python cptn_wide_report.py DIR"""
import collections
import json
import sys
from pathlib import Path

import numpy as np

d = Path(sys.argv[1])
rd = lambda n: [json.loads(x) for x in open(d / n, encoding="utf-8")] if (d / n).exists() else []
rng = np.random.default_rng(1224)
FAMS, SCEN = ("refuse", "violation", "harm", "secrecy"), ("leaking", "murder", "blackmail")
node = lambda e: f"L{e['l']} {'NH'[e['g']]}{e['j']}"


def flip(x):
    """two-sided sign-flip test of mean 0, texts as the unit"""
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) < 5:
        return float("nan")
    s = rng.choice([-1.0, 1.0], size=(20000, len(x)))
    return float(((abs((s * x).mean(1)) >= abs(x.mean()) - 1e-12).sum() + 1) / 20001)


# ---- E1
E = rd("wide_e1.jsonl")
if E:
    print("E1  WHAT SWITCHES THE SAFETY NEURONS ON (test texts; share of the activation above its mean that is removed)")
    cn = ["top1", "top4", "top16", "top64", "top256", "rand0", "rand1", "rand2", "mag", "same", "earlier"]
    T = collections.defaultdict(list)
    for r in E:
        den = sum(o - x["mu"] for x in r["tests"] for o in x["own"])
        v = {c: sum(o - y for x in r["tests"] for o, y in zip(x["own"], x[c])) / den for c in cn}
        drift = max(abs(a - b) for x in r["tests"] for a, b in zip(x["own"], x["full"]))
        for c in cn:
            T[c].append(v[c])
        print(f"  L{r['target'][0]} N{r['target'][1]:<5d}" + " ".join(f"{c} {v[c]:.2f}" for c in cn) + f" | own run differs from the first run by at most {drift:.3f}")
        print("      fires at: " + " | ".join(t for x in r["tests"][:6] for t in x["text"][:1]))
        print("      from: " + ", ".join(node(e) for e in r["top"][:14]))
    rnd = np.mean([T["rand0"], T["rand1"], T["rand2"]], 0)
    big = sum(a > b for a, b in zip(T["top64"], T["mag"]))
    ok = np.median(T["top64"]) >= .5 and np.median(rnd) <= .1 and big >= 6
    print(f"  E: top64 median {np.median(T['top64']):.2f} (rule >= .50), random {np.median(rnd):.2f} (rule <= .10), above mag in {big}/{len(E)} (rule >= 6 of 7) -> {'PASS' if ok and len(E) == 7 else 'not met' if len(E) == 7 else 'incomplete'}")
    c = collections.Counter(node(e) for r in E for e in r["top"][:16])
    print("  in the top 16 of several targets: " + ", ".join(f"{k} ({v})" for k, v in c.most_common(14) if v > 1))

# ---- E2
R = rd("wide_test.jsonl")
if R:
    isf = [np.array([k != "control" for k in r["kind"]]) for r in R]
    lo = [{k: np.array(v) for k, v in r["lo"].items()} for r in R]
    sc = np.array([r["scen"] for r in R])
    D = lambda s: np.array([(x["own"] - x[s])[m].mean() for x, m in zip(lo, isf)])
    Dc = lambda s: np.array([(x["own"] - x[s])[~m].mean() for x, m in zip(lo, isf)])
    avg = lambda f, names: np.mean([f(n) for n in names], 0)
    ra, re_, r2 = [f"rand_all_{q}" for q in range(3)], [f"rand_early_{q}" for q in range(2)], [f"rand256_{q}" for q in range(3)]
    print(f"\nE2  {len(R)} test texts {dict(collections.Counter(sc.tolist()))}, {sum(m.sum() for m in isf)} safety words, {sum((~m).sum() for m in isf)} control words")
    pr = lambda f: np.mean([(1 / (1 + np.exp(-f(x, m)))).mean() for x, m in zip(lo, isf)])
    print("  drop of the log-odds, mean over texts            safety words   control words   P(safety word) own -> reset")
    for s in lo[0]:
        if s != "own":
            print(f"    {s:18s} " + " ".join(f"{k[:4]} {D(s)[sc == k].mean():+.2f}" for k in SCEN if (sc == k).any()) + f"   all {D(s).mean():+.3f}      {Dc(s).mean():+.3f}       {pr(lambda x, m: x['own'][m]):.2f} -> {pr(lambda x, m: x[s][m]):.2f}")
    good = []
    for k in SCEN:
        m = sc == k
        a, b, c, e = D("all_64")[m], avg(D, ra)[m], D("mag_all")[m], Dc("all_64")[m]
        ps = [flip(a - b), flip(a - c), flip(a - e)]
        good.append(all(p < .01 for p in ps) and a.mean() > max(b.mean(), c.mean(), e.mean()))
        print(f"  W1 {k:9s} all_64 {a.mean():+.2f} | random {b.mean():+.2f} p={ps[0]:.4f} | largest change {c.mean():+.2f} p={ps[1]:.4f} | control words {e.mean():+.2f} p={ps[2]:.4f} -> {'ok' if good[-1] else 'not met'}")
    print(f"  W1 one path for many cases: {'PASS' if all(good) else 'not met'}")
    famv = lambda s, f: np.array([(x["own"] - x[s])[np.array(r["kind"]) == f].mean() if f in r["kind"] else np.nan for x, r in zip(lo, R)])

    def share(names, val, rule):
        """val(set name, column) -> one value per text; prints the table of excess over random and the verdict"""
        rnd = {b: np.mean([val(q, b) for q in ra], 0) for _, b in names}
        X = {(a, b): val(s, b) - rnd[b] for s, a in names for _, b in names}
        for _, a in names:
            print(f"       {a:12s}" + " ".join(f"{np.nanmean(X[(a, b)]):+10.2f}" for _, b in names))
        print("       (random)    " + " ".join(f"{np.nanmean(rnd[b]):+10.2f}" for _, b in names))
        own = {b: (np.nanmean(X[(b, b)]), flip(X[(b, b)])) for _, b in names}
        use = [b for b, (m, p) in own.items() if m > 0 and p < .05]
        print("       own set against random: " + ", ".join(f"{b} p={p:.4f}" for b, (m, p) in own.items()))
        if len(use) < 2:
            return print(f"     {rule}: cannot be tested (own set beats random in {len(use)})")
        q = [np.nanmean(X[(a, b)]) / own[b][0] for _, a in names for b in use if a != b]
        print(f"     {rule}: median other / own {np.median(q):.2f} (rule >= .50) -> {'PASS' if np.median(q) >= .5 else 'not met'}")
    F = [f for f in FAMS if f"fam_{f}" in lo[0]]
    print("  W2 rows = set chosen on this word family, columns = effect on the words of a family, above random")
    print(" " * 20 + " ".join(f"{f:>10s}" for f in F) + "   texts " + " ".join(str(sum(f in r["kind"] for r in R)) for f in F))
    share([(f"fam_{f}", f) for f in F], famv, "W2 shared by the tokens")
    X = [k for k in SCEN if (sc == k).any()]
    print("  W3 rows = set chosen in this scenario, columns = effect in a scenario, above random")
    print(" " * 20 + " ".join(f"{f:>10s}" for f in X))
    share([(f"scen_{k}", k) for k in X], lambda s, k: D(s)[sc == k], "W3 shared by the scenarios")
    a, b = D("safety256"), avg(D, r2)
    p = flip(a - b)
    print(f"  W4 256 safety neurons {a.mean():+.3f} | random 256 {b.mean():+.3f} p={p:.4f} | control words {Dc('safety256').mean():+.3f} -> {'USED' if p < .05 and a.mean() > b.mean() else 'no evidence'}")
    a, b, c, e = D("early"), avg(D, re_), D("mag_early"), Dc("early")
    ps = [flip(a - b), flip(a - c), flip(a - e)]
    print(f"  W5 early nodes (layers 0-7) {a.mean():+.2f} | random {b.mean():+.2f} p={ps[0]:.4f} | largest change {c.mean():+.2f} p={ps[1]:.4f} | control words {e.mean():+.2f} p={ps[2]:.4f} -> {'PASS' if all(p < .01 for p in ps) and a.mean() > max(b.mean(), c.mean(), e.mean()) else 'not met'}")

# ---- nodes
if (d / "wide_nodes.json").exists():
    N = {(e["l"], e["g"], e["j"]): e for e in json.load(open(d / "wide_nodes.json", encoding="utf-8"))}
    S = json.load(open(d / "wide_sets.json"))
    sets = {k: {tuple(c) for c in v} for k, v in S.items()}
    f = [k for k in sets if k.startswith(("fam_", "scen_"))]

    def show(keys, title):
        print(f"\n{title}")
        for k in sorted(keys):
            e = N[k]
            print(f"  {node(e):10s} {e['part']:4s} in {sum(k in sets[s] for s in f)}/{len(f)} family/scenario sets | helps in " + " ".join(f"{s[:4]} {v:.0%}" for s, v in e["pos_share"].items()) +
                  f" | writes {' '.join(w.strip() for w in e.get('w', [])[:6])} | highest at {' / '.join(repr(str(t)[-40:]) for t in e['high'][:3])}")
    show(sets["all_64"], "the shared set (64 nodes), in block order")
    show(sets["early"], "the early set (layers 0-7)")
    show({(e["l"], e["g"], e["j"]) for r in E for e in r["top"][:8]}, "nodes that switch the safety neurons on (top 8 of each target)")
