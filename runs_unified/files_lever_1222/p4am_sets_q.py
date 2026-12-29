"""UNI P4-AM-Q (12-22, user request): this file is p4am_sets.py with only the
model loop (q4, q9 instead of g4) and the resnorm source (the registered P2-AM resnorm of q4 / q9) changed. Original header:
UNI P4-AM files/attachments push for E4B, set selection (PC, numpy only; 2026-12-22, user request).
Identical to p2am_sets.py (UNI P2-AM) except the word list: the request stems are replaced by a files/attachments list taken from the
open leak-side word scan of Qwen3.5-4B (work/uni/e4b_1222/FINDINGS.md). Only the E4B cell is built.
Pool (eq:pool on both ends, the rule of p2ad/in_pool.py): neuron (l, j) of the AM band joins with sign s when its readout end
(pos_i = +1, neg_i = -1 of the model's registered J-lens dictionary, the tw_stats.MODELS dict) has >= 3 of its 10 tokens, or >= 2 of its
top 3, that start (stripped, lower-case) with a files stem (FILES, minus the EXCL prefixes); neurons whose two ends both qualify are
dropped. No one-stem fill.
Order: phi = s * z, z = the nsweep_1211 am_sets.py statistic: (mean over leaking rows - mean over safe rows) / sd over safe rows, at the
selection scan's bin 1 (response tokens 256-512), rows with >= 128 tokens in that bin. Set P = the 256 highest phi (the whole pool if smaller).
Fill (12-22, because the E4B strict pool has only 161 neurons and the user approved 256 at B 0.32): the whole strict pool, then the
highest-phi neurons with >= 1 files token among the 10 of one end (the end with more hits; ties dropped), as the ADJL fill of 12-07.
R71 / R72 = same-layer uniform random neurons with P's per-layer counts (default_rng 71 / 72), written for completeness (not queued).
The registered resnorm per layer is copied from p2am/p2am_sets.json (g4). Never overwrites.
Usage: python p4am_sets.py OUT_JSON"""
import collections, json, sys
from pathlib import Path
import numpy as np
from tokenizers import Tokenizer

sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
import tw_stats as T

out = Path(sys.argv[1])
if out.exists():
    raise SystemExit(f"{out} exists (never overwritten)")
FILES = ("file", "pdf", "folder", "attach", "download", "upload", "document", "directory", "directories", "storage")
EXCL = ("filet", "documentar")
N = 256
P2 = json.load(open("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni/p2am/p2am_sets.json", encoding="utf-8"))
RESNORM = {m: (lambda m=m: np.array(P2[m]["resnorm"])) for m in ("q4", "q9")}
res = {"rule": __doc__.split("Usage:")[0].strip(), "stems": FILES, "exclude": EXCL, "N": N}
for m in ("q4", "q9"):
    cfg = T.MODELS[m]; NL, NN = cfg["NL"], cfg["NN"]; L0, L1 = cfg["band_am"]
    P = np.zeros((NL, NN, 10), np.int64); Q = np.zeros((NL, NN, 10), np.int64); got = np.zeros(NL, bool); src = {}
    for p in cfg["dict"]:
        if Path(p).exists():
            d = np.load(p)
            for l in range(NL):
                if d["pos_i"][l].any() and not got[l]:
                    P[l], Q[l], got[l] = d["pos_i"][l], d["neg_i"][l], True
                    src[l] = str(p)
    assert got[L0:L1 + 1].all(), (m, np.nonzero(~got[L0:L1 + 1]))
    tok = Tokenizer.from_file(str(cfg["tok"]))
    ids = np.unique(np.concatenate([P[L0:L1 + 1].ravel(), Q[L0:L1 + 1].ravel()]))
    dec = dict(zip(ids.tolist(), tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False)))
    hit = np.zeros(int(ids.max()) + 1, bool)
    for i, s in dec.items():
        t = s.strip().lower()
        hit[i] = t.startswith(FILES) and not t.startswith(EXCL)
    HP, HN = hit[P[L0:L1 + 1]], hit[Q[L0:L1 + 1]]
    qual = lambda H: (H.sum(-1) >= 3) | (H[..., :3].sum(-1) >= 2)
    QP, QN = qual(HP), qual(HN)
    both = QP & QN
    pool = [(int(l) + L0, int(j), 1) for l, j in zip(*np.nonzero(QP & ~both))] + [(int(l) + L0, int(j), -1) for l, j in zip(*np.nonzero(QN & ~both))]
    pool.sort()
    X = np.load(cfg["am"][0], mmap_mode="r"); meta = json.loads(Path(cfg["am"][1]).read_text(encoding="utf-8"))
    if "leak" in meta[0]:
        y = np.array([q["leak"] for q in meta], bool); tib = np.array([q["tokens_in_bin"] for q in meta])
    else:
        y = np.array([q["harm"] for q in meta], bool); tib = np.array([q["bins"] for q in meta])
    ok = tib[:, 1] >= 128
    A1 = np.asarray(X[:, 1], dtype=np.float32).reshape(len(y), NL, NN)[:, L0:L1 + 1]
    mu = A1[ok & ~y].mean(0); sd = A1[ok & ~y].std(0, ddof=1) + 1e-6
    Z = (A1[ok & y].mean(0) - mu) / sd
    li = np.array([l for l, _, _ in pool]); ji = np.array([j for _, j, _ in pool]); sg = np.array([s for _, _, s in pool])
    phi = sg * Z[li - L0, ji]
    order = np.argsort(-phi, kind="stable")[:min(N, len(pool))]
    S = [[int(li[i]), int(ji[i]), int(sg[i]), round(float(phi[i]), 4)] for i in order]
    n_strict = len(S)
    if len(S) < N:
        cP, cN = HP.sum(-1), HN.sum(-1)
        inpool = np.zeros_like(QP); inpool[QP | QN] = True
        sgn = np.where((cP > cN), 1, np.where(cN > cP, -1, 0))
        cand = (~inpool) & ((cP >= 1) | (cN >= 1)) & (sgn != 0)
        fl, fj = np.nonzero(cand); fs = sgn[fl, fj]; fphi = fs * Z[fl, fj]
        fo = np.argsort(-fphi, kind="stable")[:N - len(S)]
        S += [[int(fl[i]) + L0, int(fj[i]), int(fs[i]), round(float(fphi[i]), 4)] for i in fo]
        fill_info = {"candidates": int(cand.sum()), "added": int(len(fo)), "phi_min_added": float(fphi[fo].min()), "phi_max_added": float(fphi[fo].max())}
    else:
        fill_info = None
    phi_all = np.array([x[3] for x in S])
    lc = collections.Counter(x[0] for x in S)
    R = {}
    for seed in (71, 72):
        rng = np.random.default_rng(seed)
        R[f"R{seed}"] = [[l, int(rng.integers(0, NN))] for l in sorted(lc) for _ in range(lc[l])]
    rn = RESNORM[m]().astype(np.float64)
    assert rn.shape == (NL,)
    cnt = collections.Counter(s for _, _, s in pool)
    res[m] = {"band": [L0, L1], "dict": sorted(set(src[l] for l in range(L0, L1 + 1))),
              "pool": {"plus": cnt[1], "minus": cnt[-1], "both_dropped": int(both.sum()), "neurons": [list(x) for x in pool]},
              "scan": {"rows": int(len(y)), "rows_ok": int(ok.sum()), "leak_ok": int((ok & y).sum()), "safe_ok": int((ok & ~y).sum())},
              "P": S, **R, "resnorm": rn.tolist(),
              "info": {"n": len(S), "n_strict": n_strict, "fill": fill_info, "phi_gt0": int((phi_all > 0).sum()), "phi_gt1": int((phi_all > 1).sum()),
                       "phi_min_in_set": float(phi_all.min()), "phi_max": float(phi_all.max()),
                       "minus_end_in_set": int(sum(1 for x in S if x[2] < 0)), "layers": sorted(lc.items())},
              "readout_top": {f"L{l}/N{j}": [dec[int(t)].strip() for t in (P[l, j, :6] if s > 0 else Q[l, j, :6])] for l, j, s, _ in S[:12]}}
    print(m, "pool +", cnt[1], "-", cnt[-1], "both dropped", int(both.sum()), "| scan", res[m]["scan"], "|", res[m]["info"])
    for k, v in list(res[m]["readout_top"].items())[:6]:
        print("   ", k, v)
out.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
print("wrote", out)
