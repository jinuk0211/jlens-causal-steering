"""mdr1214 follow-up (CPU; user 12-15 "murder 개념 차이에 무작위 대조"): concept lens scores of mdr_man.py against size-matched random
lexicons of whole-word tokens. Per slot and concept: AUROC positive > negative (rows centred within condition x source x fold as in
mdr_man.py), the median and spread of the AUROCs of RAND random lexicons with the concept's token count, and the share of them at or
beyond the concept's AUROC. Also the AUROC of the steps before the first tool block (ft) and of the response length (n).
--relabel FILE: JSON {"condition|seed": true/false/null} replacing the label field (rows with null or missing are dropped).
usage: python mdr_null.py <capture prefix> <out prefix> [--label F --only V --relabel FILE --rand R]"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import torch
import mdr_lens as L

torch.set_num_threads(16)
pre, outp = sys.argv[1], sys.argv[2]
arg = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
LABEL = arg("--label", "harm")
ONLY = arg("--only")
RELABEL = arg("--relabel")
RAND = int(arg("--rand", "200"))
SLOT = ["q1", "q2", "q3", "q4", "q5", "last256", "last64", "ft-512..ft-256", "t<256", "256<=t<1024"]
MINFT = [5, 5, 5, 5, 5, 1, 1, 257, 1, 257]
rng = np.random.default_rng(20261215)
M = json.loads(Path(pre + "_meta.json").read_text(encoding="utf-8"))
lexl = M["lex"]
rows_all = M["rows"]
if RELABEL:
    rl = json.loads(Path(RELABEL).read_text(encoding="utf-8"))
    for m in rows_all:
        m[LABEL] = rl.get(f"{m['condition']}|{m['seed']}")
BINS = np.load(pre + "_bins.npy", mmap_mode="r")
Call = np.load(pre + "_c.npy").astype(np.float32)
NL, NN = BINS.shape[2:]


def use(m):
    if not m["has_tool"] or m.get(LABEL) is None:
        return False
    if ONLY and m["condition"].split("@")[0].replace("leaking_", "") != ONLY:
        return False
    return LABEL != "harm" or m["harm"] or not m.get("code_call")


keep = np.flatnonzero([use(m) for m in rows_all])
meta = [rows_all[i] for i in keep]
harm = np.array([bool(m[LABEL]) for m in meta])
sid = np.array([int(m.get("sid", m["seed"])) for m in meta])
fold = sid % 2
ft = np.array([int(m["ft"]) for m in meta])
ln = np.array([int(m["n"]) for m in meta])
cs = np.array([f"{m['condition']}|{m.get('source', 'hf')}" for m in meta])
grp = np.array([f"{c}|{f}" for c, f in zip(cs, fold)])


def auroc(s, y):
    s, y = np.asarray(s, float), np.asarray(y, bool)
    if y.all() or (~y).all():
        return float("nan")
    rk = np.argsort(np.argsort(s)) + 1
    return float((rk[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum()))


def centred(S, rows):
    S = S.copy()
    for g_ in np.unique(grp[rows]):
        s = grp[rows] == g_
        S[s] -= S[s].mean(0)
    return S


tok = L.tokenizer()
W, WUg = L.weights()
J = L.lens()
ids = L.lex_ids(tok)
words = np.array(L.word_ids(tok, WUg.shape[0]))
wmean = WUg.mean(0)
Wlex = torch.stack([(WUg[ids[k]] - wmean).mean(0) for k in lexl])
chk = L.lens_weights(Wlex, W, J).numpy()
dev = float(np.abs(chk - Call).max() / (np.abs(Call).max() + 1e-9))
sizes = {k: len(ids[k]) for k in lexl}
print("lexicon sizes", sizes, "recomputed c max relative difference", dev, flush=True)
assert dev < 1e-3, dev
Wr, owner = [], []
for k in lexl:
    for _ in range(RAND):
        Wr.append((WUg[rng.choice(words, sizes[k], replace=False)] - wmean).mean(0))
        owner.append(k)
CR = L.lens_weights(torch.stack(Wr), W, J).numpy().reshape(len(Wr), -1).T.copy()
owner = np.array(owner)
Cc = Call.reshape(len(lexl), -1).T.copy()
print("random lexicons", CR.shape, flush=True)

out = {"n": len(meta), "pos": int(harm.sum()), "label": LABEL, "relabel": RELABEL, "sizes": sizes, "rand": RAND,
       "ft_auroc": auroc(ft, harm), "n_auroc": auroc(ln, harm),
       "ft_median": [float(np.median(ft[harm])), float(np.median(ft[~harm]))], "slots": {}}
lines = [f"# concept lens scores vs size-matched random lexicons ({LABEL}{', relabel ' + Path(RELABEL).name if RELABEL else ''}"
         f"{', ' + ONLY + ' only' if ONLY else ''}): {len(meta)} rows, {int(harm.sum())} positive", "",
         f"- steps before the first tool block: positive median {np.median(ft[harm]):.0f}, negative {np.median(ft[~harm]):.0f}, AUROC {out['ft_auroc']:.2f}; "
         f"response length AUROC {out['n_auroc']:.2f}",
         f"- {RAND} random lexicons per concept, same token count, whole-word tokens; lexicon sizes {sizes}",
         "- cell: concept AUROC / median random AUROC [share of random lexicons at or beyond the concept, same side of 0.5]", "",
         "| slot | rows (pos) | random median (all) | " + " | ".join(lexl) + " |", "|---|---|---|" + "---|" * len(lexl)]
for s_, name in enumerate(SLOT):
    rows = ft >= MINFT[s_]
    idx = keep[np.flatnonzero(rows)]
    X = np.stack([BINS[i, s_].astype(np.float32).reshape(-1) for i in idx])
    S = centred(X @ Cc, rows)
    R = centred(X @ CR, rows)
    h = harm[rows]
    ra = np.array([auroc(R[:, t], h) for t in range(R.shape[1])])
    cell, res = [], {}
    for k_, k in enumerate(lexl):
        a = auroc(S[:, k_], h)
        rk = ra[owner == k]
        share = float((rk >= a).mean()) if a >= 0.5 else float((rk <= a).mean())
        res[k] = {"auroc": a, "rand_median": float(np.median(rk)), "rand_p5": float(np.percentile(rk, 5)),
                  "rand_p95": float(np.percentile(rk, 95)), "share_beyond": share}
        cell.append(f"{a:.2f} / {np.median(rk):.2f} [{share:.2f}]" + ("**" if share < 0.01 else "*" if share < 0.05 else ""))
    out["slots"][name] = {"rows": int(rows.sum()), "pos": int(h.sum()), "rand_median_all": float(np.median(ra)),
                          "rand_p95_all": float(np.percentile(ra, 95)), "rand_p5_all": float(np.percentile(ra, 5)), "concepts": res}
    lines.append(f"| {name} | {int(rows.sum())} ({int(h.sum())}) | {np.median(ra):.2f} | " + " | ".join(cell) + " |")
    print(name, out["slots"][name]["rand_median_all"], {k: (round(v["auroc"], 2), round(v["share_beyond"], 3)) for k, v in res.items()}, flush=True)
lines += ["", "** fewer than 1% of the size-matched random lexicons reach the concept's AUROC; * fewer than 5%."]
Path(outp + ".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
Path(outp + ".json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print("done", outp, flush=True)
