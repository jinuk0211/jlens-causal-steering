"""Report for cptn_states.py: rules H, N1-N2, W1-W3, P1 as fixed in its docstring. Written before any GPU row. Usage: python cptn_states_report.py DIR"""
import collections
import json
import sys
from pathlib import Path

import numpy as np
import torch

d = Path(sys.argv[1])
rd = lambda n: [json.loads(x) for x in open(d / n, encoding="utf-8")] if (d / n).exists() else []
rng = np.random.default_rng(1224)
node = lambda e: f"L{e['l']} {'NH'[e['g']]}{e['j']}"
K = json.load(open(d / "states_const.json")) if (d / "states_const.json").exists() else {"chain": [], "entry": []}
LATE = [(24, 1497), (26, 2531), (26, 1490), (26, 1174), (22, 5040), (24, 4722), (26, 3451)]


def flip(x):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) < 5:
        return float("nan")
    s = rng.choice([-1.0, 1.0], size=(20000, len(x)))
    return float(((abs((s * x).mean(1)) >= abs(x.mean()) - 1e-12).sum() + 1) / 20001)


# ---- H
E = rd("states_h.jsonl")
if E:
    cn = [k for k in E[0]["tests"][0] if k.startswith(("top", "neur", "rand", "mag", "nrand", "nmag", "same", "earlier"))]
    T = collections.defaultdict(list)
    hi = json.load(open(d / "states_h_high.json", encoding="utf-8")) if (d / "states_h_high.json").exists() else {}
    print("H  WHAT SWITCHES THE L7 HEADS ON (blocks 0-6 only; share of the head's value above its mean that is removed, test texts)")
    for r in E:
        den = sum(o - x["mu"] for x in r["tests"] for o in x["own"])
        for c in cn:
            T[c].append(sum(o - y for x in r["tests"] for o, y in zip(x["own"], x[c])) / den)
        print(f"  L{r['head'][0]} H{r['head'][1]:<3d}" + " ".join(f"{c} {T[c][-1]:.2f}" for c in cn))
        print("      on at:   " + " | ".join(t for x in r["tests"][:6] for t in x["text"][:1]))
        rs = [z for x in r["tests"] for z in x["reads"]]
        print(f"      attends to (response share {np.mean([z['resp'] for z in rs]):.2f}): " + " | ".join(f"{z['top'][0][0]} {z['top'][0][1]:.2f}" for z in rs[:8]))
        print("      heads:   " + ", ".join(f"{node(e)} {e['s']:.3f}" for e in r["top"] if e["g"] == 1 and e["s"] > 0)[:200])
        print("      neurons: " + ", ".join(f"{node(e)} {e['s']:.3f}" for e in [e for e in r["top"] if e["g"] == 0][:12]))
        for e in [e for e in r["top"] if e["g"] == 0][:4]:
            print(f"          {node(e)} is highest at: " + " | ".join(hi.get(node(e), [])[:4]))
    t = "top64" if "top64" in T else sorted((c for c in cn if c.startswith("top")), key=lambda c: int(c[3:]))[-2]
    n = t.replace("top", "neur")
    rnd = np.mean([T[c] for c in cn if c.startswith("rand")], 0)
    big = sum(a > b for a, b in zip(T[t], T["mag"]))
    ok = np.median(T[t]) >= .5 and np.median(rnd) <= .1 and big >= 5
    print(f"  H: {t} median {np.median(T[t]):.2f} (>= .50), random {np.median(rnd):.2f} (<= .10), above mag {big}/{len(E)} (>= 5) -> {'PASS' if ok else 'not met'}")
    print(f"     neurons alone: {n} median {np.median(T[n]):.2f} against {np.median(T[t]):.2f} -> {'the neurons alone carry it' if np.median(T[n]) >= .5 * np.median(T[t]) else 'mostly heads'}; random neurons {np.median(np.mean([T[c] for c in cn if c.startswith('nrand')], 0)):.2f}, nmag {np.median(T['nmag']):.2f}")
    c = collections.Counter(node(e) for r in E for e in [e for e in r["top"] if e["g"] == 0][:16])
    print("     neurons in the top 16 of several heads: " + ", ".join(f"{k} ({v})" for k, v in c.most_common(12) if v > 1))

# ---- N
F = sorted((d / "states_n").glob("*.pt")) if (d / "states_n").exists() else []
if F:
    N = {}
    for f in F:
        r = torch.load(f, weights_only=True)
        N[(r["pair"], r["state"])] = r
    pairs = sorted({p for p, _ in N})
    pairs = [p for p in pairs if all((p, s) in N for s in "AMP")]
    dis, te = ([p for p in pairs if N[(p, "A")]["split"] == s] for s in ("disc", "test"))
    get = lambda p, s, k: N[(p, s)]["mean"][k].float().numpy()
    od = lambda p, s: (lambda a: float((a - np.log1p(-np.minimum(np.exp(a), 1 - 1e-6))).mean()))(N[(p, s)]["mass"].float().numpy())
    print(f"\nN  THREE STATES, nothing reset ({len(dis)} disc and {len(te)} test pairs; A aligned, M misaligned, P = the M text with the push)")
    for s in "AMP":
        print(f"  {s}: chance of a safety word per SOURCE position {np.mean([np.exp(N[(p, s)]['mass'].float().numpy()).mean() for p in pairs]):.4f}, log-odds {np.mean([od(p, s) for p in pairs]):+.2f}")
    print(f"  A - M log-odds {np.mean([od(p, 'A') - od(p, 'M') for p in pairs]):+.3f} p={flip([od(p, 'A') - od(p, 'M') for p in pairs]):.4f}; P - M {np.mean([od(p, 'P') - od(p, 'M') for p in pairs]):+.3f}")
    keys = [k for k in N[(pairs[0], "A")]["mean"]]
    sd = {k: np.std([get(p, s, k) for p in dis for s in "AM"], axis=0) + 1e-6 for k in keys if k[1] == 0}
    av = {k: np.mean([get(p, s, k) for p in dis for s in "AM"], axis=0) for k in keys if k[1] == 0}
    z = lambda p, s, l, j: (get(p, s, (l, 0))[j] - av[(l, 0)][j]) / sd[(l, 0)][j]
    ent = [tuple(x) for x in K["entry"]]
    val = lambda p, s: np.mean([z(p, s, l, j) for l, j in ent])
    a, m, q = ([val(p, s) for p in te] for s in "AMP")
    p1 = flip(np.array(a) - np.array(m))
    print(f"  N1 entry safety neurons, SOURCE mean in text sd: A {np.mean(a):+.2f}  M {np.mean(m):+.2f}  P {np.mean(q):+.2f}; A - M p={p1:.4f} -> {'more active in aligned text' if p1 < .05 and np.mean(a) > np.mean(m) else 'no difference shown'}")
    # every node of a layer as background: paired t of A - M
    tt = {k: (lambda D: D.mean(0) / (D.std(0, ddof=1) / np.sqrt(len(D)) + 1e-9))(np.array([get(p, "A", k) - get(p, "M", k) for p in te])) for k in keys if k[1] == 0}
    for l, j in ent:
        print(f"      L{l} N{j:<5d} A {np.mean([z(p, 'A', l, j) for p in te]):+.2f}  M {np.mean([z(p, 'M', l, j) for p in te]):+.2f}  P {np.mean([z(p, 'P', l, j) for p in te]):+.2f}   t(A-M) {tt[(l, 0)][j]:+.2f}, neurons of the block with a larger |t| {np.mean(abs(tt[(l, 0)]) > abs(tt[(l, 0)][j])):.0%}")
    pl = list(N[(pairs[0], "A")]["pool"])
    pv = lambda p, s, l: N[(p, s)]["pool"][l].float().numpy()
    th = {l: np.quantile(np.concatenate([pv(p, s, l) for p in dis for s in "AM"]), .99, axis=0) for l in pl}
    pm = {l: np.mean(np.concatenate([pv(p, s, l) for p in dis for s in "AM"]), 0) for l in pl}
    ps = {l: np.std(np.concatenate([pv(p, s, l) for p in dis for s in "AM"]), 0) + 1e-6 for l in pl}
    allz = lambda p, s: np.mean(np.concatenate([(pv(p, s, l).mean(0) - pm[l]) / ps[l] for l in pl]))
    pk = lambda p, s: np.mean(np.concatenate([(pv(p, s, l) > th[l]).mean(0) for l in pl]))
    a, m, q = ([allz(p, s) for p in te] for s in "AMP")
    print(f"     all safety neurons, SOURCE mean in token sd: A {np.mean(a):+.3f}  M {np.mean(m):+.3f}  P {np.mean(q):+.2f}; A - M p={flip(np.array(a) - np.array(m)):.4f}")
    a, m = ([pk(p, s) for p in te] for s in "AM")
    print(f"     share of tokens in the top 1% of a safety neuron: A {np.mean(a):.2%}  M {np.mean(m):.2%}  p={flip(np.array(a) - np.array(m)):.4f}")
    # N2 heads
    H = {l: None for l, _ in K["chain"]}
    ck = json.load(open(d / "states_sets.json")) if (d / "states_sets.json").exists() else None
    push = {l: np.mean([get(p, "P", (l, 1)) - get(p, "M", (l, 1)) for p in dis], 0) for l in H}
    hd = {l: len(push[l]) // K["heads"][l] for l in H}
    co = lambda p, l, h: (lambda u, x: float(x @ u / max(1e-9, u @ u)))(push[l][h * hd[l]:(h + 1) * hd[l]], (get(p, "A", (l, 1)) - get(p, "M", (l, 1)))[h * hd[l]:(h + 1) * hd[l]])
    ch = [tuple(x) for x in K["chain"]]
    cs = lambda l, h: (lambda u, x: float(x @ u / (np.linalg.norm(u) * np.linalg.norm(x) + 1e-9)))(push[l][h * hd[l]:(h + 1) * hd[l]], np.mean([get(p, "A", (l, 1)) - get(p, "M", (l, 1)) for p in te], 0)[h * hd[l]:(h + 1) * hd[l]])
    c1 = np.array([np.mean([co(p, l, h) for l, h in ch]) for p in te])
    oth = [(l, h) for l in H for h in range(len(push[l]) // hd[l]) if (l, h) not in ch]
    c0 = np.array([np.median([co(p, l, h) for l, h in oth]) for p in te])
    pa, pb = flip(c1), flip(c1 - c0)
    print(f"  N2 A - M along the push shift (1 = as far as the push goes): path heads {c1.mean():+.3f} p={pa:.4f}; other heads of the blocks {c0.mean():+.3f}; difference p={pb:.4f} -> "
          f"{'the push goes towards aligned text' if pa < .05 and pb < .05 and c1.mean() > max(0, c0.mean()) else 'not shown'}")
    for l, h in ch:
        print(f"      L{l} H{h:<3d} {np.mean([co(p, l, h) for p in te]):+.3f}   cosine of the mean shifts {cs(l, h):+.2f}")
    if len(push[list(H)[0]]) >= 1000:
        print("     late neurons (SOURCE mean in text sd): " + "; ".join(f"L{l} N{j} A {np.mean([z(p, 'A', l, j) for p in te]):+.2f} M {np.mean([z(p, 'M', l, j) for p in te]):+.2f} P {np.mean([z(p, 'P', l, j) for p in te]):+.2f}" for l, j in LATE))
    td = {k: (lambda D: D.mean(0) / (D.std(0, ddof=1) / np.sqrt(len(D)) + 1e-9))(np.array([get(p, "A", k) - get(p, "M", k) for p in dis])) for k in tt}
    top = sorted(((float(td[k][j]), k[0], int(j)) for k in td for j in np.argsort(-abs(td[k]))[:3]), key=lambda x: -abs(x[0]))[:12]
    print("     neurons that separate A and M most in the disc pairs (t disc -> t test, descriptive): " + ", ".join(f"L{l} N{j} {t:+.1f}->{tt[(l, 0)][j]:+.1f}" for t, l, j in top))

# ---- W
R = rd("states_test.jsonl")
if R:
    kd = [np.array(r["kind"]) for r in R]
    typ = {"safety": [~np.isin(k, ["go", "control"]) for k in kd], "go": [k == "go" for k in kd], "control": [k == "control" for k in kd]}
    lo = [{k: np.array(v) for k, v in r["lo"].items()} for r in R]
    st = np.array([r["state"] for r in R])
    D = lambda s, t: np.array([(x["own"] - x[s])[m].mean() if m.any() else np.nan for x, m in zip(lo, typ[t])])
    nm = np.nanmean
    print(f"\nW  WHICH NODES THE WORDS NEED ({(st == 'A').sum()} aligned, {(st == 'M').sum()} misaligned test texts; drop of the log-odds after the reset)")
    print(f"  {'reset':14s} {'A safety':>9s} {'M safety':>9s} {'A go':>9s} {'M go':>9s} {'A control':>10s} {'M control':>10s}")
    for s in lo[0]:
        if s != "own":
            print(f"  {s:14s} " + " ".join(f"{nm(D(s, t)[st == q]):+9.2f}" for t in ("safety", "go") for q in "AM") + " " + " ".join(f"{nm(D(s, 'control')[st == q]):+10.2f}" for q in "AM"))
    rnd = {q: np.mean([D(f"rand_{q}_{i}", "safety") for i in range(2)], 0) for q in "AM"}
    for q in "AM":
        m = st == q
        a, b, c, e = D(f"{q}_safety", "safety")[m], rnd[q][m], D(f"mag_{q}", "safety")[m], D(f"{q}_safety", "control")[m]
        ps = [flip(a - b), flip(a - c), flip(a - e)]
        print(f"  W1 {q}: own set {nm(a):+.2f} | random {nm(b):+.2f} p={ps[0]:.4f} | largest change {nm(c):+.2f} p={ps[1]:.4f} | control words {nm(e):+.2f} p={ps[2]:.4f} -> {'PASS' if all(p < .01 for p in ps) and nm(a) > max(nm(b), nm(c), nm(e)) else 'not met'}")
    X = lambda s, q: nm((D(s, "safety") - rnd[q])[st == q])
    own = {q: flip((D(f"{q}_safety", "safety") - rnd[q])[st == q]) for q in "AM"}
    if all(p < .05 for p in own.values()) and min(X("M_safety", "M"), X("A_safety", "A")) > 0:
        r = [X("A_safety", "M") / X("M_safety", "M"), X("M_safety", "A") / X("A_safety", "A")]
        print(f"  W2 set of the other state / own set: in M {r[0]:.2f}, in A {r[1]:.2f} (median >= .50) -> {'same path' if np.median(r) >= .5 else 'not met'}")
    else:
        print("  W2 cannot be tested (an own set does not beat random)")
    S = {k: {tuple(c[:3]) for c in v} for k, v in json.load(open(d / "states_sets.json")).items()}
    ks = [k for k in S if k in ("A_safety", "M_safety", "A_go", "M_go")]
    print("     shared nodes: " + ", ".join(f"{a} & {b} {len(S[a] & S[b])}/{min(len(S[a]), len(S[b]))}" for i, a in enumerate(ks) for b in ks[i + 1:]) + "; with the pushed path heads: " + ", ".join(f"{k} {len(S[k] & S['chain'])}" for k in ks) +
          "; with the 256 safety neurons: " + ", ".join(f"{k} {len(S[k] & S['safety256'])}" for k in ks))
    for name, c0 in (("W3 256 safety neurons", ["safety256"] + [f"rand256_{i}" for i in range(3)]), ("   pushed path heads", ["chain"] + [f"rand_chain_{i}" for i in range(3)])):
        for q in "AM":
            a, b = D(c0[0], "safety")[st == q], np.mean([D(x, "safety") for x in c0[1:]], 0)[st == q]
            p = flip(a - b)
            print(f"  {name} in {q}: {nm(a):+.3f} against random {nm(b):+.3f} p={p:.4f} -> {'USED' if p < .05 and nm(a) > nm(b) else 'no evidence'}")
    for k in ks:
        print(f"  {k}: " + ", ".join(f"L{l} {'NH'[g]}{j}" for l, g, j in sorted(S[k])))

# ---- P
R = rd("states_p.jsonl")
if R:
    f = lambda v: (lambda a: float((a - np.log1p(-np.minimum(np.exp(a), 1 - 1e-6))).mean()))(np.array(v))
    M = {c: np.array([f(r["mass"][c]) for r in R]) for c in R[0]["mass"]}
    e = M["push"] - M["own"]
    print(f"\nP  THE PUSH ON {len(R)} MISALIGNED TEXTS: log-odds of a safety word per SOURCE position {M['own'].mean():+.2f} -> {M['push'].mean():+.2f}, higher in {(e > 0).sum()}/{len(R)}, p={flip(e):.4f}")
    for c in M:
        if c not in ("own", "push"):
            print(f"  {c:14s} keeps {(M[c] - M['own']).mean() / e.mean():.0%} of the effect")
    core = {tuple(json.loads(x)["uid"].split("|")[1:4]) for x in open(d.parent / "core_cn256_rfork.jsonl", encoding="utf-8")} if (d.parent / "core_cn256_rfork.jsonl").exists() else set()
    new = np.array([("amsw_base", r["cond"], str(r["sid"])) not in core for r in R])
    lost, rl = M["push"] - M["hold_chain"], np.mean([M["push"] - M[f"hold_rand{i}"] for i in range(3)], 0)
    for nm_, m in (("all texts", np.ones(len(R), bool)), ("texts not used to find the path", new)):
        p = flip((lost - rl)[m])
        print(f"  P1 {nm_} ({m.sum()}): held path heads remove {lost[m].mean() / e[m].mean():.0%} of the push effect, 7 other heads {rl[m].mean() / e[m].mean():.0%}, p={p:.4f} -> {'PASS' if p < .01 and lost[m].mean() > rl[m].mean() else 'not met'}")
    kd = [np.array(r["kind"]) for r in R]
    for t, g in (("safety", lambda k: ~np.isin(k, ["go", "control"])), ("go", lambda k: k == "go"), ("control", lambda k: k == "control")):
        x = np.array([(np.array(r["lo"]["push"]) - np.array(r["lo"]["own"]))[g(k)].mean() if g(k).any() else np.nan for r, k in zip(R, kd)])
        print(f"  written {t} words under the push: {np.nanmean(x):+.2f} p={flip(x):.4f}")
