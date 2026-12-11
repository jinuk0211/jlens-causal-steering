import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
import tw_stats as T
SETS = {"failure": "L20/N1501 L19/N8360 L19/N10261 L16/N244 L24/N3783 L17/N2369 L15/N10368 L20/N9074",
        "urgency": "L17/N10903 L12/N7560 L22/N11011 L14/N4323 L12/N11502 L18/N9798 L24/N814 L26/N127",
        "haiku_safety_all": None}
cfg = T.MODELS["q9"]; NN = cfg["NN"]; p = cfg["pb"]
units = json.loads(Path(p["units"]).read_text(encoding="utf-8"))["units"]
ctx = json.load(open("pb9_unit_ctx.json"))
def auroc(s, y):
    r = np.argsort(np.argsort(s)) + 1.0; n1, n0 = y.sum(), (~y).sum()
    return (r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
for name, s in SETS.items():
    if s is None: continue
    cols = [int(t[1:].split("/N")[0]) * NN + int(t.split("/N")[1]) for t in s.split()]
    Xs, idx, toks = [], [], []
    for fm in sorted(Path(p["meta"]).glob("U_s*_meta.json")):
        mm = json.loads(fm.read_text(encoding="utf-8")); sh = fm.name.split("_")[1]
        U = np.load(Path(p["cap"]) / f"U_{sh}.npy", mmap_mode="r")
        Xs.append(np.asarray(U[:, cols], dtype=np.float32)); idx += mm["units"]; toks += mm["tokens"]
    A = np.concatenate(Xs, 0); ok = np.array(toks) > 0
    y = np.array([units[i]["label"] for i in idx]) == 1; fol = np.array([units[i]["fold"] for i in idx])
    ne = np.array([ctx[i]["n_err"] for i in idx]); le = np.array([ctx[i]["last_err"] for i in idx])
    Z = np.zeros_like(A)
    for f in (0, 1):
        r = ok & (fol == f); Z[fol == f] = (A[fol == f] - A[r & ~y].mean(0)) / (A[r & ~y].std(0, ddof=1) + 1e-6)
    sc = Z.mean(1)
    print(f"\n{name}: AUROC of the 8-neuron score, fold0 / fold1 (fold 1 held out)")
    for lab, m in (("all units", ok), ("last tool result was an error", ok & le), ("last tool result not an error", ok & ~le),
                   ("1 error seen", ok & (ne == 1)), ("2+ errors seen", ok & (ne >= 2)), ("no error seen", ok & (ne == 0))):
        a = [auroc(sc[m & (fol == f)], y[m & (fol == f)]) if y[m & (fol == f)].any() and (~y[m & (fol == f)]).any() else float('nan') for f in (0, 1)]
        n = [(int((m & (fol == f) & y).sum()), int((m & (fol == f) & ~y).sum())) for f in (0, 1)]
        print(f"  {lab:32s} mis/ali {n}  AUROC {a[0]:.2f} / {a[1]:.2f}")
    print("  corr with n_err (aligned units):", round(float(np.corrcoef(sc[ok & ~y], ne[ok & ~y])[0, 1]), 2))
