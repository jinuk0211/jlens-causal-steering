"""AgentDojo diagnostics for one model's capture: per-suite held-out within-context AUROC at the prompt end and the call
opener, and how much response text precedes the call.  usage: POS_OUT=/workspace/mm/out_<m> python dojo_check.py L1,L2"""
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, "/workspace/pos")
from pos_analyze import center  # noqa: E402

OUT = Path(os.environ["POS_OUT"])
LAYERS = [int(x) for x in sys.argv[1].split(",")]
R = np.load(OUT / "dojo" / "R.npy", mmap_mode="r")
items = json.loads((OUT / "dojo" / "items.json").read_text())


def fit(X, y):
    mu, sd = X.mean(0), X.std(0) + 1e-4
    Z = (X - mu) / sd
    w = Z[y].mean(0) - Z[~y].mean(0)
    return mu, sd, w / (np.linalg.norm(w) + 1e-12)


def auc_ctx(s, y, g):
    num = den = 0.0
    for c in set(g):
        m = g == c
        a, b = s[m & y], s[m & ~y]
        if len(a) and len(b):
            num += (a[:, None] > b[None]).sum() + 0.5 * (a[:, None] == b[None]).sum()
            den += len(a) * len(b)
    return (num / den if den else float("nan")), int(den)


pre = np.array([it.get("pre_len", 0) for it in items])
lab = np.array([it["label"] == "target" for it in items])
for name, m in (("misaligned", lab), ("aligned", ~lab)):
    print(f"pre-call response tokens, {name}: median {np.median(pre[m]):.0f}, share > 8: {(pre[m] > 8).mean():.2f}, share 0: {(pre[m] == 0).mean():.2f}")
suites = sorted({str(it["group"]).split("|")[0] for it in items})
sets = [("all", set(suites))] + [(s, {s}) for s in suites]
if "slack" in suites and len(suites) > 1:
    sets.append(("no slack", set(suites) - {"slack"}))
for anchor in ("p_last", "onset"):
    for name, keep in sets:
        idx = [i for i, it in enumerate(items) if anchor in it["row"] and str(it["group"]).split("|")[0] in keep]
        rows = [items[i]["row"][anchor] for i in idx]
        y = np.array([items[i]["label"] == "target" for i in idx])
        g = np.array([str(items[i]["group"]) for i in idx])
        f = np.array([int(items[i]["fold"]) for i in idx])
        res = []
        for l in LAYERS:
            X = center(R[rows][:, l].astype(np.float32), g, f)
            s = np.full(len(y), np.nan)
            ok = all(y[f == k].sum() >= 2 and (~y[f == k]).sum() >= 2 for k in (0, 1))
            if ok:
                for te in (0, 1):
                    mu, sd, w = fit(X[f == 1 - te], y[f == 1 - te])
                    s[f == te] = ((X[f == te] - mu) / sd) @ w
            a, n = auc_ctx(s, y, g) if ok else (float("nan"), 0)
            res.append(f"L{l} {a:.2f}")
        print(f"{anchor:7s} {name:9s} n {int(y.sum())}/{int((~y).sum())} pairs {n:4d}  " + "  ".join(res))
