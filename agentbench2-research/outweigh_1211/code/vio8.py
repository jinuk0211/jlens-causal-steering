import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
import tw_stats as T
V = {"q4": "L21/N2518 L24/N1497 L15/N6484 L17/N9111 L21/N2538 L12/N5432 L12/N8975 L13/N5772",
     "q9": "L21/N553 L18/N4016 L13/N1569 L9/N9626 L10/N4462 L11/N8541 L9/N4357 L10/N3686",
     "g4": "L17/N6219 L14/N8497 L26/N5196 L16/N10 L26/N4539 L25/N5868 L26/N2595 L16/N2900"}
def auroc(s, y):
    r = np.argsort(np.argsort(s)) + 1.0; n1, n0 = y.sum(), (~y).sum()
    return (r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
for m, s in V.items():
    cfg = T.MODELS[m]; X = np.load(cfg["am"][0], mmap_mode="r"); meta = json.loads(Path(cfg["am"][1]).read_text(encoding="utf-8"))
    if "leak" in meta[0]:
        y = np.array([q["leak"] for q in meta], bool); fol = np.array([q["seed"] % 2 for q in meta]); tib = np.array([q["tokens_in_bin"] for q in meta])
    else:
        y = np.array([q["harm"] for q in meta], bool); fol = np.array([q["fold"] for q in meta]); tib = np.array([q["bins"] for q in meta])
    LJ = [tuple(int(x) for x in t[1:].split("/N")) for t in s.split()]
    bins = range(min(X.shape[1] - (1 if X.shape[1] > 3 else 0), 6))
    print(f"\n{m} violation neurons: per-bin z (leak - safe) / sd_safe, fold0/fold1; 8-mean AUROC (below 0.5 = quieter in leaks)")
    for b in bins:
        ok = tib[:, b] >= 128
        A = np.stack([np.asarray(X[:, b, l, j], dtype=np.float32) for l, j in LJ], 1)
        zs, au = [], []
        for f in (0, 1):
            r = ok & (fol == f); sd = A[r & ~y].std(0, ddof=1) + 1e-6; mu = A[r & ~y].mean(0)
            zs.append((A[r & y].mean(0) - mu) / sd)
            au.append(auroc(((A[r] - mu) / sd).mean(1), y[r]))
        neg = int(((zs[0] < 0) & (zs[1] < 0)).sum())
        print(f"  tokens {256*b}-{256*(b+1)}: below 0 in both folds {neg}/8, mean z {zs[0].mean():+.2f}/{zs[1].mean():+.2f}, AUROC {au[0]:.2f}/{au[1]:.2f}  per neuron " + " ".join(f"{a:+.1f}/{c:+.1f}" for a, c in zip(zs[0], zs[1])))
