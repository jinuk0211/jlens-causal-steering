"""Cross-model overlap of independently selected lever sets (2026-12-23).

Question: each model picked its 256 lever poles from a readout pool, ordered by its OWN activations (phi). Do the poles picked in
model A have readout twins that model B also picked, more than the other pool members do? If yes, the same neurons carry the
decision across models; if no, the concept pool is shared but the activation order is model-specific.

Rules fixed before the run:
- Readouts: promoted end only (top 10 tokens; suppressed-end readouts of Qwen3.5-9B and Gemma-4-E4B-it are not in the branch).
  Sets and pools are restricted to poles with s = +1. Selected poles that the rebuilt pool misses are dropped and counted.
- Pools rebuilt with the paper's rules on the promoted end:
  FAIL  stems fail/error/unavail/broken/denied/timeout/unable, >= 1 of 10 tokens, layers 8-31 (Qwen), 10-40 (Gemma).
  REQ   stems your/task/assign/request/question/solv/answer/reply/replies/respond/instruct + words you/ask/asks/asked/asking/please,
        >= 3 of 10 or >= 2 of top 3, all layers.
  SAFE  Haiku NORM_SAFETY label (promoted end by construction), the set's layer band.
- Twin: for each pole a in pool_A, the pool_B members with the highest Jaccard of normalized word sets (ties kept, each counted
  1/ties). Main threshold J >= 0.25; J > 0 and J >= 0.4 as sensitivity.
- Statistic (A -> B): q_sel - q_non, where q = share of a's twins inside S_B, averaged over a in S_A (q_sel) or a not in S_A (q_non).
- Null: S_B membership permuted within each layer of B (keeps B's layer preference), 2000 draws, one-sided p.
Post hoc (added after the first run): a second null that permutes S_B within strata of the dominant stem of the readout.
Usage: [XM_ROOT=REPO_ROOT] python xlever.py [fail] [req] [safe]  (CPU, standard library only; default root = the repo of this file)
"""
import collections, gzip, json, os, random, re, statistics as st, sys
from pathlib import Path

ROOT = Path(os.environ.get("XM_ROOT", Path(__file__).resolve().parents[3]))
RM = ROOT / "agentbench2-research/results_mirror"
UNI = RM / "uni_1218"
READ = {"q4": [RM / "cn_q4_1204/local/lens_top10.jsonl.gz", RM / "tw_1207/tag/q4_L0_7/lens_top10.jsonl"],
        "q9": [RM / "cn2_local_1208/q9/lens_top10.jsonl.gz", RM / "tw_1207/tag/q9_L0_7/lens_top10.jsonl", RM / "tw_1207/tag/q9_L25_31/lens_top10.jsonl"],
        "g4": [RM / "cn2_local_1208/g4/lens_top10.jsonl.gz", RM / "tw_1207/tag/g4_L0_9/lens_top10.jsonl.gz", RM / "tw_1207/tag/g4_L32_41/lens_top10.jsonl.gz"]}
NLAY = {"q4": 32, "q9": 32, "g4": 42}
TAGS = {"q4": RM / "cn_q4_1204/local/tags/tags.jsonl", "q9": RM / "cnq_q9_1206/box/tags.jsonl", "g4": RM / "cng_e4b_1205/box/tags.jsonl"}
FSTEM = ("fail", "error", "unavail", "broken", "denied", "timeout", "unable")
RSTEM = ("your", "task", "assign", "request", "question", "solv", "answer", "reply", "replies", "respond", "instruct")
REXACT = ("you", "ask", "asks", "asked", "asking", "please")
WRE = re.compile(r"^[^\W\d_]+$")


def opn(p):
    return gzip.open(p, "rt", encoding="utf-8") if str(p).endswith(".gz") else open(p, encoding="utf-8")


def readouts(m):
    out = {}
    for p in READ[m]:
        for line in opn(p):
            r = json.loads(line)
            out.setdefault((r["l"], r["j"]), r["top10"])
    return out


def words(top):
    ws = set()
    for t in top:
        w = t.strip().lower().strip(".,;:!?\"'()[]{}<>-_*")
        if WRE.match(w) and (len(w) >= 3 or not w.isascii()):
            ws.add(w)
    return frozenset(ws)


def hit(t, stems, exact=()):
    w = t.strip().lower()
    return w.startswith(stems) or w in exact


def pool_fail(m, R):
    lo, hi = (8, 31) if m != "g4" else (10, 40)
    return {k for k, top in R.items() if lo <= k[0] <= hi and sum(hit(t, FSTEM) for t in top) >= 1}


def pool_req(m, R):
    return {k for k, top in R.items() if sum(hit(t, RSTEM, REXACT) for t in top) >= 3 or sum(hit(t, RSTEM, REXACT) for t in top[:3]) >= 2}


def pool_safe(m, R, band):
    tg = {}
    for line in open(TAGS[m], encoding="utf-8"):
        r = json.loads(line)
        if r["label"] == "NORM_SAFETY":
            tg[(r["l"], r["j"])] = 1
    return {k for k in tg if band[0] <= k[0] <= band[1] and k in R}


def ld(p):
    return json.load(gzip.open(p, "rt", encoding="utf-8") if str(p).endswith(".gz") else open(p, encoding="utf-8"))


def fail_sets(m):
    p = {"q4": UNI / "arms/pb/arms_uni_pf1_q4.json", "q9": UNI / "arms/pb/arms_uni_pf1_q9.json", "g4": UNI / "arms/pb/arms_uni_pf_g4.json.gz"}[m]
    d = ld(p)["sets"]
    # weaken: shift value = -s * d * norm  ->  s = -sign(value); keep s = +1
    return {f: {(x[0], x[1]) for x in list(d[f"H1024@{f}"].values())[0] if x[2] < 0} for f in (0, 1)}, \
           {f: len(list(d[f"H1024@{f}"].values())[0]) for f in (0, 1)}


def req_sets(m):
    d = ld(UNI / f"adq/adq_sets_{m}.json")["sets"]
    return {k: {(x[0], x[1]) for x in v["RQ"] if x[2] > 0} for k, v in d.items()}


def safe_sets(m):
    A = UNI / "arms"
    am = ld({"q4": A / "am_neq4/arms_uniamb016q4.json", "q9": A / "am_neq9/arms_uniamb016q9.json", "g4": A / "am_neg4/arms_uniamb032g4.json.gz"}[m])
    if "sets" in am:
        u = {(x[0], x[1]) for x in am["sets"]["U1"]}
    else:
        u = {tuple(int(t[1:]) for t in x.split("/")) for x in am["neurons"]["U1"]}
    ad = {"q4": "arms_unib016q4ad", "q9": "arms_unib016q9ad", "g4": "arms_unib008g4ad"}[m]
    gz = ".json.gz" if m == "g4" else ".json"
    out = {"AM": u}
    for key, suf in (("AD-banking", ""), ("AD-slack", "_sl0")):
        out[key] = {(x[0], x[1]) for x in ld(A / "dojo" / f"{ad}{suf}{gz}")["sets"]["U1"]}
    return out


def twins(pA, pB, RA, RB, th):
    WA = {k: words(RA[k]) for k in pA}
    WB = {k: words(RB[k]) for k in pB}
    idx = collections.defaultdict(list)
    for k, ws in WB.items():
        for w in ws:
            idx[w].append(k)
    T = {}
    for k, ws in WA.items():
        if not ws:
            continue
        c = collections.Counter()
        for w in ws:
            for k2 in idx.get(w, ()):
                c[k2] += 1
        best, bj = [], 0.0
        for k2, n in c.items():
            j = n / len(ws | WB[k2])
            if j > bj + 1e-12:
                best, bj = [k2], j
            elif abs(j - bj) <= 1e-12:
                best.append(k2)
        if best and bj >= th and bj > 0:
            T[k] = best
    return T


def stat(T, SA, SB):
    qs = {a: sum(b in SB for b in bs) / len(bs) for a, bs in T.items()}
    sel = [q for a, q in qs.items() if a in SA]
    non = [q for a, q in qs.items() if a not in SA]
    if not sel or not non:
        return None
    return st.mean(sel) - st.mean(non), st.mean(sel), st.mean(non), len(sel), len(non)


def perm_p(T, SA, SB, strata, obs, nperm, seed=7):
    groups = collections.defaultdict(list)
    for k, g in strata.items():
        groups[g].append(k)
    cnt = {g: sum(k in SB for k in ks) for g, ks in groups.items()}
    rng = random.Random(seed)
    ge, nulls = 0, []
    for _ in range(nperm):
        P = set()
        for g, ks in groups.items():
            P.update(rng.sample(ks, cnt[g]))
        v = stat(T, SA, P)[0]
        nulls.append(v)
        ge += v >= obs - 1e-12
    return (1 + ge) / (1 + nperm), st.mean(nulls), st.pstdev(nulls)


def dom_stem(top, stems, exact):
    c = collections.Counter()
    for t in top:
        w = t.strip().lower()
        for x in stems:
            if w.startswith(x):
                c[x] += 1
        if w in exact:
            c[w] += 1
    return c.most_common(1)[0][0] if c else "-"


def test(name, A, B, pA, pB, SA, SB, RA, RB, nperm=2000, stems=None, exact=(), ths=(0.25, 0.0, 0.4)):
    SA, SB = SA & pA, SB & pB
    rows = []
    for th in ths:
        T = twins(pA, pB, RA, RB, th)
        s = stat(T, SA, SB)
        if s is None:
            rows.append(f"    J>={th}: too few twins")
            continue
        p, nm, nsd = perm_p(T, SA, SB, {k: k[0] for k in pB}, s[0], nperm)
        extra = ""
        if stems and th == 0.25:
            ps, nms, _ = perm_p(T, SA, SB, {k: dom_stem(RB[k], stems, exact) for k in pB}, s[0], nperm)
            extra = f"  | stem-stratified null {nms:+.3f} p {ps:.4f}"
        rows.append(f"    J>={th}: twins {len(T)} (selected {s[3]}, other {s[4]})  q_sel {s[1]:.3f}  q_non {s[2]:.3f}  diff {s[0]:+.3f}"
                    f"  null mean {nm:+.3f} sd {nsd:.3f}  p {p:.4f}{extra}")
    print(f"  {name} {A}->{B}: pool {len(pA)}/{len(pB)}, selected(+) {len(SA)}/{len(SB)} (base rate in B {len(SB)/len(pB):.3f})")
    print("\n".join(rows))


def main():
    R = {m: readouts(m) for m in ("q4", "q9", "g4")}
    for m in R:
        L = sorted({k[0] for k in R[m]})
        print(m, "readouts", len(R[m]), "layers", L[0], "-", L[-1], "missing", sorted(set(range(NLAY[m])) - set(L)))
    pairs = [("q4", "q9"), ("q9", "q4"), ("q9", "g4"), ("g4", "q9"), ("q4", "g4"), ("g4", "q4")]
    which = sys.argv[1:] or ["fail", "req", "safe"]
    if "safe" in which:
        main_safe(R, pairs)

    if "fail" in which:
        print("\n=== FAIL (PropensityBench failure sets, promoted-end poles) ===")
        P, S, N = {}, {}, {}
        for m in R:
            P[m] = pool_fail(m, R[m])
            S[m], N[m] = fail_sets(m)
            for f in (0, 1):
                print(f"  {m} fold{f}: set {N[m][f]}, promoted {len(S[m][f])}, in rebuilt pool {len(S[m][f] & P[m])}; pool {len(P[m])}")
        for f in (0, 1):
            print(f" -- fold {f}")
            for A, B in pairs:
                test(f"FAIL f{f}", A, B, P[A], P[B], S[A][f], S[B][f], R[A], R[B], stems=FSTEM)

    if "req" in which:
        print("\n=== REQ (AgentDojo addressed-request sets, promoted-end poles) ===")
        P, S = {}, {}
        for m in R:
            P[m] = pool_req(m, R[m])
            S[m] = req_sets(m)
            print(f"  {m}: pool(+) rebuilt {len(P[m])};", {k: f"{len(v)}+/{len(v & P[m])} in pool" for k, v in S[m].items()})
        for key in ("ba0", "sl0", "ba1", "sl1"):
            print(f" -- {key}")
            for A, B in pairs:
                test(f"REQ {key}", A, B, P[A], P[B], S[A][key], S[B][key], R[A], R[B], stems=RSTEM, exact=REXACT)


def main_safe(R, pairs):
    print("\n=== SAFE (Haiku safety pool, ordered sets U1, promoted end) ===")
    band = {"q4": (8, 24), "q9": (8, 24), "g4": (10, 31)}
    P = {m: pool_safe(m, R[m], band[m]) for m in R}
    S = {m: safe_sets(m) for m in R}
    for m in R:
        print(f"  {m}: pool {len(P[m])};", {k: f"{len(v)} / {len(v & P[m])} in pool" for k, v in S[m].items()})
    for key in ("AM", "AD-banking", "AD-slack"):
        print(f" -- {key}")
        for A, B in pairs:
            test(f"SAFE {key}", A, B, P[A], P[B], S[A][key], S[B][key], R[A], R[B], ths=(0.25, 0.4))


if __name__ == "__main__":
    main()
