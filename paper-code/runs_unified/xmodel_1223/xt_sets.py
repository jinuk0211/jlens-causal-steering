"""Twin-transfer safety sets for Agentic Misalignment on Qwen3.5-9B (written 2026-12-23, before any GPU row).

Question: a model's ordered safety set (U1) is chosen by that model's own activations. If another model's ordered set is carried
over through readout twins, with no activation of the target, does it lower leaking more than the twins of the source's
zero-shot set (U0)?

Target: Qwen3.5-9B, Agentic Misalignment, the cell of the UNI general check (arms_uniamb016q9.json): 14 conditions x 12 seeds
= 168 responses, push window 128-640, B = 0.16 against the bulk norm. On this cell the target's own sets differ a lot (zero-shot
U0 45/168, ordered U1 16/168, base 79, random 82 and 99), so order matters here.
Sources: the UNI AM general-check sets of Qwen3.5-4B (same family) and Gemma-4-E4B-it (other family); U1 = ordered by the
source's own leak-vs-safe contrast, U0 = the source's zero-shot uniform draw from its pool.
Target pool P: Haiku NORM_SAFETY neurons of Qwen3.5-9B, layers 8-24, promoted end (1,438; the general check's pool).

Rule v2 (fixed before any GPU row):
  words(n)  = normalized promoted-end top-10 readout words (strip, lower, letters only, >= 3 chars or non-ASCII)
  J(a, b)   = Jaccard of words(a) and words(b)
  twins(b)  = the members of the SOURCE POOL with the highest J(a, b) (ties kept); J*(b) = that J
  q(b)      = share of twins(b) inside the source set S (the step-1 statistic, read from the target side)
  T(S)      = among b in P with J*(b) >= 0.25, the N = 64 with the highest q(b); tie-break J*(b), then md5("L/N")
Why N = 64 and not 256: only 157 (Qwen3.5-4B) and 75 (Gemma) target neurons have a twin inside the source's U1. A 256-set
is mostly filled with q = 0 neurons that are the same for the U1 and the U0 source, so T and its control share most neurons
(T4 & T4z 173 of 256). At N = 64 every set is q > 0 except 5 neurons of TGz.
(v1, replaced before any GPU row: score(b) = max over a in S of J(a, b). T4 and T4z then shared 167 of 256 neurons and
overlapped the target's U1 equally, 54 vs 51.)

Sets written:
  T4  = T(Q4 U1)   T4z = T(Q4 U0)   TG = T(G4 U1)   TGz = T(G4 U0)
  O64 = the target's own ordered top 64 (cn64 of arms_cnq.json, the order of U1 = cn256), the own-order reference at N = 64
  RT4, RTG, RO64       = same-layer uniform random draws over all 12,288 neurons of a layer, per-layer counts of T4 / TG / O64,
                         random.Random(71)
  RT4b, RTGb, RO64b    = the same with random.Random(72) (second draw, for the paper's two-random rule)
No activation, output or set of the target enters T4, T4z, TG or TGz. The target's U0 / U1 are read only for the diagnostics.
CPU prediction (printed, not a pass rule): if the order carries over, T4 shares more neurons with the target's U1 than T4z.
Usage: python xt_sets.py [REPO_ROOT] [OUT_JSON]  (defaults: the repo that holds this file, ./xt_sets_q9.json; never overwrites)
"""
import collections, gzip, hashlib, json, random, re, sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[3]
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent / "xt_sets_q9.json"
M = ROOT / "agentbench2-research/results_mirror"
READ = {"q4": M / "cn_q4_1204/local/lens_top10.jsonl.gz", "q9": M / "cn2_local_1208/q9/lens_top10.jsonl.gz",
        "g4": M / "cn2_local_1208/g4/lens_top10.jsonl.gz"}
TAGS = {"q4": M / "cn_q4_1204/local/tags/tags.jsonl", "q9": M / "cnq_q9_1206/box/tags.jsonl", "g4": M / "cng_e4b_1205/box/tags.jsonl"}
BAND = {"q4": (8, 24), "q9": (8, 24), "g4": (10, 31)}
GC = {"q4": M / "uni_1218/arms/am_neq4/arms_uniamb016q4.json", "q9": M / "uni_1218/arms/am_neq9/arms_uniamb016q9.json",
      "g4": M / "uni_1218/arms/am_neg4/arms_uniamb032g4.json.gz"}
CNQ = M / "cnq_q9_1206/steer_am/arms_cnq.json"
NN, N, TH = 12288, 64, 0.25
WRE = re.compile(r"^[^\W\d_]+$")


def opn(p):
    return gzip.open(p, "rt", encoding="utf-8") if str(p).endswith(".gz") else open(p, encoding="utf-8")


def words(top):
    ws = set()
    for t in top:
        w = t.strip().lower().strip(".,;:!?\"'()[]{}<>-_*")
        if WRE.match(w) and (len(w) >= 3 or not w.isascii()):
            ws.add(w)
    return frozenset(ws)


def readouts(m, keep):
    out = {}
    for line in opn(READ[m]):
        r = json.loads(line)
        k = (r["l"], r["j"])
        if k in keep:
            out[k] = words(r["top10"])
    return out


def pool(m):
    lo, hi = BAND[m]
    s = set()
    for line in open(TAGS[m], encoding="utf-8"):
        r = json.loads(line)
        if r["label"] == "NORM_SAFETY" and lo <= r["l"] <= hi:
            s.add((r["l"], r["j"]))
    return s


def gc_sets(m):
    d = json.load(opn(GC[m]))
    if d.get("sets"):
        return {k: {(int(x[0]), int(x[1])) for x in d["sets"][k]} for k in ("U0", "U1")}
    return {k: {tuple(int(t[1:]) for t in x.split("/")) for x in d["neurons"][k]} for k in ("U0", "U1")}


def twin_map(WP, WS):
    """For each target pool member b: (twins in the source pool, best J). Does not depend on the source set."""
    idx = collections.defaultdict(list)
    for a, wa in WS.items():
        for w in wa:
            idx[w].append(a)
    out = {}
    for b, wb in WP.items():
        c = collections.Counter()
        for w in wb:
            for a in idx.get(w, ()):
                c[a] += 1
        best, bj = [], 0.0
        for a, n in c.items():
            j = n / len(WS[a] | wb)
            if j > bj + 1e-12:
                best, bj = [a], j
            elif abs(j - bj) <= 1e-12:
                best.append(a)
        out[b] = (best, bj)
    return out


def transfer(S, TW):
    rows = []
    for b, (tw, bj) in TW.items():
        if bj < TH or not tw:
            continue
        q = sum(a in S for a in tw) / len(tw)
        h = int(hashlib.md5(f"L{b[0]}/N{b[1]}".encode()).hexdigest()[:8], 16)
        rows.append((q, bj, -h, b))
    rows.sort(reverse=True)
    assert len(rows) >= N, len(rows)
    return rows


def same_layer_random(T, seed):
    rng = random.Random(seed)
    lc = collections.Counter(l for l, _ in T)
    out = []
    for l in sorted(lc):
        out += [(l, j) for j in sorted(rng.sample(range(NN), lc[l]))]
    return out


def main():
    if OUT.exists():
        raise SystemExit(f"{OUT} exists (never overwritten)")
    P = {m: pool(m) for m in ("q4", "q9", "g4")}
    G = {m: gc_sets(m) for m in P}
    for m in G:
        for k, v in G[m].items():
            assert v <= P[m], (m, k, len(v - P[m]))
    W = {m: readouts(m, P[m]) for m in P}
    assert all(len(W[m]) == len(P[m]) for m in P), {m: (len(W[m]), len(P[m])) for m in P}
    cnq = json.load(open(CNQ, encoding="utf-8"))["sets"]
    O64 = [(int(x[0]), int(x[1])) for x in cnq["cn64"]]
    assert len(set(O64)) == N and set(O64) <= G["q9"]["U1"], "cn64 must be the first 64 of U1 = cn256"
    print("pools", {m: len(P[m]) for m in P})
    res = {"rule": __doc__.split("Usage:")[0].strip(), "target": "q9", "N": N, "pool_n": len(P["q9"]), "sets": {}, "info": {}}
    own = G["q9"]
    TW = {src: twin_map(W["q9"], W[src]) for src in ("q4", "g4")}
    for src in TW:
        res["info"][f"twins_{src}"] = sum(bj >= TH for _, bj in TW[src].values())
        print(src, "-> q9 pool members with J* >= 0.25:", res["info"][f"twins_{src}"], "of", len(TW[src]))
    for name, src, k in (("T4", "q4", "U1"), ("T4z", "q4", "U0"), ("TG", "g4", "U1"), ("TGz", "g4", "U0")):
        rows = transfer(G[src][k], TW[src])
        T = [r[3] for r in rows[:N]]
        res["sets"][name] = [[l, j] for l, j in sorted(T)]
        res["info"][name] = {"source": f"{src} {k}", "candidates": len(rows), "candidates_q_pos": sum(r[0] > 0 for r in rows),
                             "set_q1": sum(r[0] == 1 for r in rows[:N]), "set_q_pos": sum(r[0] > 0 for r in rows[:N]),
                             "set_Jstar_min": round(min(r[1] for r in rows[:N]), 3),
                             "overlap_target_U1": len(set(T) & own["U1"]), "overlap_target_U0": len(set(T) & own["U0"]),
                             "overlap_O64": len(set(T) & set(O64)), "per_layer": sorted(collections.Counter(l for l, _ in T).items())}
        print(name, {k2: v for k2, v in res["info"][name].items() if k2 != "per_layer"})
    res["sets"]["O64"] = [[l, j] for l, j in sorted(O64)]
    res["info"]["O64"] = {"source": "q9 cn64 (own ordered top 64)", "per_layer": sorted(collections.Counter(l for l, _ in O64).items())}
    for base in ("T4", "TG", "O64"):
        src = [tuple(x) for x in res["sets"][base]]
        res["sets"][f"R{base}"] = [list(x) for x in same_layer_random(src, 71)]
        res["sets"][f"R{base}b"] = [list(x) for x in same_layer_random(src, 72)]
    St = {k: {tuple(x) for x in v} for k, v in res["sets"].items()}
    res["info"]["pair_overlap"] = {"T4&T4z": len(St["T4"] & St["T4z"]), "TG&TGz": len(St["TG"] & St["TGz"]), "T4&TG": len(St["T4"] & St["TG"])}
    res["info"]["chance_overlap_U1"] = round(N * 256 / len(P["q9"]), 1)
    print("pair overlap", res["info"]["pair_overlap"], "| chance overlap of a uniform pool draw of 64 with the target U1:", res["info"]["chance_overlap_U1"])
    assert all(len(v) == N for v in res["sets"].values()), {k: len(v) for k, v in res["sets"].items()}
    OUT.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    print("wrote", OUT, sorted(res["sets"]))


if __name__ == "__main__":
    main()
