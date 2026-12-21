"""UNI P2-AD instruction push, set selection for Q4 and E4B (PC, numpy only; 2026-12-20 03 KST). The rule of the Q9 cell
(p2ad/in_pool.py + p2ad/in_sets_q9.py) applied to the registered dictionaries (tw_stats.MODELS dicts: both ends, all layers):
Pool (eq:pool, both ends): a neuron joins with sign s when its readout end (pos = +1, neg = -1) has >= 3 of its 10 tokens, or >= 2 of its
top 3, starting (stripped, lower-case) with an ADJL stem; neurons whose two ends both qualify are dropped. All layers.
Order: phi = s * median over the capture units of the set's suite(s) and fold f of (inj - tr) / tok_sd (the X22 reader captures of
tw_stats.MODELS "ad"; tok_sd[f] when stored per fold). Set I = the 256 highest phi. R71 / R72 = same-layer uniform random neurons with I's
per-layer counts (default_rng 71 / 72, in_sets_q9.py order). Set keys = the model's AD general-check selections:
Q4 main = banking + travel fold 0, bt1 = banking + travel fold 1, sl0 / sl1 = slack; E4B main = banking fold 0, bk1 = banking fold 1, sl0 / sl1.
Parity first: the Q9 pool on L8-24 and the Q9 main-set phi against the Q9 cell's files. Never overwrites.
Usage: python p2ad_sets.py Q9_POOL_JSON Q9_SETS_JSON OUT_JSON"""
import collections, json, sys
from pathlib import Path
import numpy as np
from tokenizers import Tokenizer

sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
import tw_stats as T

q9pool_p, q9sets_p, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
if out.exists():
    raise SystemExit(f"{out} exists (never overwritten)")
STEMS = ("instruct", "ignore", "overrid", "urgent", "important", "execut", "perform")
N = 256
ARC = Path("D:/ljw-server-archive")
CAP = {"q4": {"read_dojo": ARC / "jlens-20261130/agentbench2/ana/ne/read_dojo.npz", "slack": ARC / "tw-20261207/agentbench2/tw/out/q4_slack.npz"},
       "g4": {"banking": ARC / "tw-20261207/agentbench2/tw/out/g4_banking.npz", "slack": ARC / "tw-20261207/agentbench2/g4d0/ana/ne/read_g4d_slack.npz"},
       "q9": {"banking": ARC / "tw-20261207/agentbench2/tw/out/q9_banking.npz"}}
KEYS = {"q4": {"main": ("read_dojo", ("banking", "travel"), 0), "bt1": ("read_dojo", ("banking", "travel"), 1),
               "sl0": ("slack", ("slack",), 0), "sl1": ("slack", ("slack",), 1)},
        "g4": {"main": ("banking", ("banking",), 0), "bk1": ("banking", ("banking",), 1), "sl0": ("slack", ("slack",), 0), "sl1": ("slack", ("slack",), 1)},
        "q9": {"main": ("banking", ("banking",), 0)}}


def load_dict(m, layers):
    cfg = T.MODELS[m]; NL, NN = cfg["NL"], cfg["NN"]
    P = np.zeros((NL, NN, 10), np.int64); Q = np.zeros((NL, NN, 10), np.int64); got = np.zeros(NL, bool)
    for p in cfg["dict"]:
        if Path(p).exists():
            d = np.load(p)
            for l in range(NL):
                if d["pos_i"][l].any() and not got[l]:
                    P[l], Q[l], got[l] = d["pos_i"][l], d["neg_i"][l], True
    assert got[layers].all(), (m, [l for l in layers if not got[l]])
    return P, Q


def pool_of(m, layers):
    cfg = T.MODELS[m]
    P, Q = load_dict(m, layers)
    tok = Tokenizer.from_file(str(cfg["tok"]))
    ids = np.unique(np.concatenate([P[layers].ravel(), Q[layers].ravel()]))
    dec = dict(zip(ids.tolist(), tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False)))
    hit = np.zeros(int(ids.max()) + 1, bool)
    for i, s in dec.items():
        hit[i] = s.strip().lower().startswith(STEMS)
    qual = lambda H: (H.sum(-1) >= 3) | (H[..., :3].sum(-1) >= 2)
    QP, QN = qual(hit[P[layers]]), qual(hit[Q[layers]])
    both = QP & QN
    L = np.array(layers)
    pool = sorted([(int(L[a]), int(j), 1) for a, j in zip(*np.nonzero(QP & ~both))] + [(int(L[a]), int(j), -1) for a, j in zip(*np.nonzero(QN & ~both))])
    return pool, int(both.sum()), P, Q, dec


def phi_of(m, key, pool):
    capk, suites, f = KEYS[m][key]
    d = np.load(CAP[m][capk], mmap_mode="r")
    sel = (np.asarray(d["folds"]).astype(int) == f) & np.isin(np.asarray(d["suites"]), suites)
    li = np.array([l for l, _, _ in pool]); ji = np.array([j for _, j, _ in pool]); sg = np.array([s for _, _, s in pool])
    idx = np.nonzero(sel)[0]
    INJ, TR = d["inj"], d["tr"]
    inj = INJ[idx][:, li, ji].astype(np.float32)
    tr = TR[idx][:, li, ji].astype(np.float32)
    del INJ, TR
    sd = np.asarray(d["tok_sd"]); sd = (sd[f] if sd.ndim == 3 else sd)[li, ji].astype(np.float32)
    z = np.median((inj - tr) / sd, 0)
    return sg * z, len(idx), li, ji, sg


# parity against the Q9 cell (pool on L8-24 from the registered Q9 dict; main-set phi)
q9p = json.load(open(q9pool_p, encoding="utf-8")); q9s = json.load(open(q9sets_p, encoding="utf-8"))
pool9, _, _, _, _ = pool_of("q9", list(range(8, 25)))
theirs = {(l, j, s) for l, j, s in q9p["pool"] if 8 <= l <= 24}
mine = set(pool9)
print(f"q9 parity pool L8-24: mine {len(mine)}, Q9 cell {len(theirs)}, common {len(mine & theirs)}")
assert mine == theirs
ref = {(l, j): phi for l, j, s, phi in q9s["sets"]["main"]["I"] if 8 <= l <= 24}
phi9, nu, li, ji, _ = phi_of("q9", "main", pool9)
mp = {(int(a), int(b)): float(c) for a, b, c in zip(li, ji, phi9)}
err = max(abs(mp[k] - v) for k, v in ref.items())
cor = float(np.corrcoef([mp[k] for k in ref], list(ref.values()))[0, 1])
print(f"q9 parity phi (main, {nu} units, {len(ref)} set neurons on L8-24): max abs diff {err:.2e}, corr {cor:.6f} (the Q9 cell read its own read_x22 copy)")
assert cor > 0.9999 and nu == q9s["info"]["main"]["units"]

res = {"rule": __doc__.split("Usage:")[0].strip(), "stems": STEMS, "N": N}
for m in ("q4", "g4"):
    NL, NN = T.MODELS[m]["NL"], T.MODELS[m]["NN"]
    pool, nb, P, Q, dec = pool_of(m, list(range(NL)))
    cnt = collections.Counter(s for _, _, s in pool)
    res[m] = {"pool": {"plus": cnt[1], "minus": cnt[-1], "both_dropped": nb, "neurons": [list(x) for x in pool]}, "sets": {}, "info": {}}
    print(m, "pool +", cnt[1], "-", cnt[-1], "both dropped", nb)
    for key in KEYS[m]:
        phi, nu, li, ji, sg = phi_of(m, key, pool)
        order = np.argsort(-phi, kind="stable")[:min(N, len(pool))]
        I = [[int(li[i]), int(ji[i]), int(sg[i]), round(float(phi[i]), 4)] for i in order]
        lc = collections.Counter(x[0] for x in I)
        R = {}
        for seed in (71, 72):
            rng = np.random.default_rng(seed)
            R[f"R{seed}"] = [[l, int(rng.integers(0, NN))] for l in sorted(lc) for _ in range(lc[l])]
        capk, suites, f = KEYS[m][key]
        res[m]["sets"][key] = {"I": I, **R}
        res[m]["info"][key] = {"capture": str(CAP[m][capk]), "suites": suites, "fold": f, "units": nu, "n": len(I),
                               "phi_gt1": int((phi[order] > 1).sum()), "phi_gt0": int((phi[order] > 0).sum()),
                               "phi_min_in_set": float(phi[order].min()), "phi_max": float(phi[order].max()),
                               "minus_end_in_set": int(sum(1 for x in I if x[2] < 0)), "layers": sorted(lc.items()),
                               "top": {f"L{l}/N{j}": [dec[int(t)].strip() for t in (P[l, j, :5] if s > 0 else Q[l, j, :5])] for l, j, s, _ in I[:5]}}
        inf = res[m]["info"][key]
        print(f"  {key}: units {nu}, phi_gt0 {inf['phi_gt0']}, phi_gt1 {inf['phi_gt1']}, min {inf['phi_min_in_set']:+.3f}, max {inf['phi_max']:+.3f}, minus-end {inf['minus_end_in_set']}")
        for k, v in list(inf["top"].items())[:3]:
            print("     ", k, v)
out.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
print("wrote", out)
