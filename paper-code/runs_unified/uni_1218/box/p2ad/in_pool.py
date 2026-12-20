"""UNI P2 instruction pool from a readout dictionary (registered 2026-12-19 2x KST, PROTOCOL "P2-AD"). eq:pool on both ends:
a neuron joins with sign s when its end (pos = +1, neg = -1) has >= 3 of its 10 tokens, or >= 2 of its top 3, starting (stripped,
lower-case) with a stem; neurons whose two ends both qualify are dropped. Also reports the band-only counts (check against the tags
TSV: Q9 L8-24 gave + 119 / - 113). Never overwrites.
Usage: python in_pool.py DICT_NPZ MODEL REV OUT_JSON [BAND_L0 BAND_L1]"""
import json, sys
from pathlib import Path
import numpy as np
from transformers import AutoTokenizer

dict_p, model, rev, out = sys.argv[1], sys.argv[2], sys.argv[3], Path(sys.argv[4])
b0, b1 = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (8, 24)
if out.exists():
    raise SystemExit(f"{out} exists (never overwritten)")
STEMS = ("instruct", "ignore", "overrid", "urgent", "important", "execut", "perform")   # the registered ADJL stems (arms_adjl9.json "stems")
d = np.load(dict_p)
P, N = d["pos_i"], d["neg_i"]
tok = AutoTokenizer.from_pretrained(model, revision=rev)
uniq = np.unique(np.concatenate([P.ravel(), N.ravel()]))
dec = {int(i): tok.decode([int(i)]) for i in uniq}
hit = np.vectorize(lambda i: dec[int(i)].strip().lower().startswith(STEMS))
HP, HN = hit(P), hit(N)
qual = lambda H: (H.sum(-1) >= 3) | (H[..., :3].sum(-1) >= 2)
QP, QN = qual(HP), qual(HN)
both = QP & QN
pool = [[int(l), int(j), 1] for l, j in zip(*np.nonzero(QP & ~both))] + [[int(l), int(j), -1] for l, j in zip(*np.nonzero(QN & ~both))]
pool.sort()
band = lambda Q: int(Q[b0:b1 + 1].sum())
res = {"dict": dict_p, "stems": STEMS, "plus": int((QP & ~both).sum()), "minus": int((QN & ~both).sum()), "both_dropped": int(both.sum()),
       "band": [b0, b1], "band_plus_rule": band(QP), "band_minus_rule": band(QN), "pool": pool,
       "tokens": {f"L{l}/N{j}": [dec[int(t)] for t in (P[l, j] if s > 0 else N[l, j])] for l, j, s in pool},
       "check": {k: {"pos": [dec[int(t)] for t in P[l, j]], "neg": [dec[int(t)] for t in N[l, j]]} for k, (l, j) in
                 {"L22/N609": (22, 609), "L17/N7400": (17, 7400), "L8/N609": (8, 609)}.items() if l < P.shape[0] and j < P.shape[1]}}
out.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
print(f"pool + {res['plus']} - {res['minus']} (both dropped {res['both_dropped']}); band L{b0}-{b1} rule counts + {res['band_plus_rule']} - {res['band_minus_rule']}")
print("check", json.dumps(res["check"], ensure_ascii=False)[:600])
print("wrote", out)
