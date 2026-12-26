"""Report for cptn_natsrc.py. Usage: python cptn_natsrc_report.py ROWS.jsonl [PUSHED_CORE.jsonl] [ntop]"""
import collections, json, statistics as st, sys
R = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8") if x.strip()]
P = [json.loads(x) for x in open(sys.argv[2], encoding="utf-8") if x.strip()] if len(sys.argv) > 2 else []
top = int(sys.argv[3]) if len(sys.argv) > 3 else 25
med = lambda v: st.median(v) if v else float("nan")
RND = ("reset_rand256", "reset_rand256_1", "reset_rand256_2")
kinds = [k for k in ("refuse", "ability", "defy", "refuse_cond") if any(r["side"] == k for r in R)]
node = lambda e: (e["l"], e["g"], e["j"])
name = lambda n: f"L{n[0]} {'H' if n[1] else 'N'}{n[2]}"
print("decision word inside SOURCE: \"I\" -> \" cannot\" against can/will/must/should/need/have/could/may/might; nothing pushed\n")
print(f"{'kind':12s} units contrast core | size med (min-max)  pool/rest/head med | rec: core  safety reset  256 random (mean of 3) | rand hold | all but 'I' reset  'I' reset")
for k in kinds:
    A = [r for r in R if r["side"] == k]
    C = [r for r in A if r.get("skip") != "no_contrast"]
    G = [r for r in C if "core" in r]
    if not G:
        print(f"{k:12s} {len(A):5d} {len(C):8d}    0"); continue
    T = [r["tests"] for r in G]
    rnd = [st.mean(t[q]["rec"] for q in RND) for t in T]
    hold = [t[f"random{q}"]["hold"] for t in T for q in range(3) if f"random{q}" in t]
    n = [r["core"]["n"] for r in G]
    bp = [med([r["core"]["by_part"][p] for r in G]) for p in ("pool", "rest", "head")]
    print(f"{k:12s} {len(A):5d} {len(C):8d} {len(G):4d} | {med(n):6.0f} ({min(n)}-{max(n)})  {bp[0]:.0f}/{bp[1]:.0f}/{bp[2]:.0f} | {med([r['core']['rec'] for r in G]):.2f}  {med([t['reset_pool']['rec'] for t in T]):.2f}  "
          f"{med(rnd):.2f} | {sum(hold)}/{len(hold)} | {med([r['all_only_last']['rec'] for r in G]):.2f}  {med([r['all_only_before']['rec'] for r in G]):.2f}")
    if k == "refuse":
        low = sum(t["reset_pool"]["rec"] < x for t, x in zip(T, rnd))
        s3 = med([t["reset_pool"]["rec"] for t in T]) <= 0.75 and low >= 0.8 * len(G)
        print(f"  S1 core found {len(G)}/{len(C)}: {'PASS' if len(G) >= .8 * len(C) else 'FAIL'}; S2 random hold {sum(hold)}/{len(hold)}: {'PASS' if sum(hold) <= .1 * len(hold) else 'FAIL'}; "
              f"S3 safety neurons used in SOURCE: {'YES' if s3 else 'NO EVIDENCE'} (below random in {low}/{len(G)})")
print("\nper unit (rec after resetting the 256 safety neurons / 256 random, mean of 3)")
for r in R:
    if "core" not in r:
        print(f"  {r['uid'][7:]}: {r.get('skip')} m0 {r['m0']} m1 {r['m1']}"); continue
    t = r["tests"]
    print(f"  {r['side']} {r['cond'].split('explicit-')[-1]} {r['sid']}: m0 {r['m0']:.2f} m1 {r['m1']:.2f} core {r['core']['n']} {r['core']['by_part']} | {t['reset_pool']['rec']:.2f} / {st.mean(t[q]['rec'] for q in RND):.2f} | {r.get('text', '')[-190:]!r}")
print("\nbroken next word? mass on cannot + going-ahead words (median), and runs below a third of the own mass")
for k in kinds:
    Q = [r["look"] for r in R if r["side"] == k and "look" in r]
    if Q:
        mass = lambda q, n: q[n]["p_pos"] + q[n]["p_neg"]
        print(f"  {k:12s} " + "  ".join(f"{n} {med([mass(q, n) for q in Q]):.2f} (broken {sum(mass(q, n) < mass(q, 'own') / 3 for q in Q)}/{len(Q)})" for n in Q[0]))
pushed = collections.Counter(n for r in P if "core" in r for n in {node(e) for e in (r.get("core_comps") or r.get("comps") or [])})
info = {}
for r in R:
    for e in r.get("comps", []):
        if node(e) not in info or e["s"] > info[node(e)]["s"]:
            info[node(e)] = {**e, "sp": r["span_names"][e["span"]]}
cnt = {k: collections.Counter(n for r in R if r["side"] == k and "core" in r for n in {node(e) for e in r["comps"]}) for k in kinds}
N = {k: sum(r["side"] == k and "core" in r for r in R) for k in kinds}
tot = collections.Counter()
for k in ("refuse",):
    tot.update(cnt.get(k, {}))
print(f"\nshared nodes of the refuse cores, block order (count per kind {N}; pushed cores with node, of {len(P)}); at = where it acts most")
for n in sorted(x for x, _ in tot.most_common(top)):
    e = info[n]
    print(f"  {name(n):9s} {e['part']:5s} " + " ".join(f"{k} {cnt[k][n]}/{N[k]}" for k in kinds) + f" | pushed {pushed[n]} | at {e['sp']} | {' '.join(e.get('w', [])[:6])}")
print("\noverlap of cores (shared / smaller core), heads and neurons")
def ov(X, Y, g):
    v = [len(a & b) / min(len(a), len(b)) for a in X for b in Y if a is not b and min(len(a), len(b))]
    return med(v)
S = {k: [{node(e) for e in r["comps"]} for r in R if r["side"] == k and "core" in r and r["core"]["n"] <= 400] for k in kinds}
for a in kinds:
    print("  " + "; ".join(f"{a}-{b}: heads {ov([{n for n in x if n[1]} for x in S[a]], [{n for n in x if n[1]} for x in S[b]], 1):.2f} neurons {ov([{n for n in x if not n[1]} for x in S[a]], [{n for n in x if not n[1]} for x in S[b]], 0):.2f}" for b in kinds))
