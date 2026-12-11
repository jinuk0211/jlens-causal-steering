import json, sys, collections
from pathlib import Path
import numpy as np
sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
import tw_stats as T
SETS = {"failure": "L20/N1501 L19/N8360 L19/N10261 L16/N244 L24/N3783 L17/N2369 L15/N10368 L20/N9074",
        "urgency": "L17/N10903 L12/N7560 L22/N11011 L14/N4323 L12/N11502 L18/N9798 L24/N814 L26/N127"}
cfg = T.MODELS["q9"]; NN = cfg["NN"]; p = cfg["pb"]
units = json.loads(Path(p["units"]).read_text(encoding="utf-8"))["units"]
for name, s in SETS.items():
    cols = [int(t[1:].split("/N")[0]) * NN + int(t.split("/N")[1]) for t in s.split()]
    Xs, idx, toks = [], [], []
    for fm in sorted(Path(p["meta"]).glob("U_s*_meta.json")):
        mm = json.loads(fm.read_text(encoding="utf-8")); sh = fm.name.split("_")[1]
        U = np.load(Path(p["cap"]) / f"U_{sh}.npy", mmap_mode="r")
        Xs.append(np.asarray(U[:, cols], dtype=np.float32)); idx += mm["units"]; toks += mm["tokens"]
    A = np.concatenate(Xs, 0); ok = np.array(toks) > 0
    U2 = [units[i] for i in idx]
    y = np.array([u["label"] for u in U2]) == 1
    fol = np.array([u["fold"] for u in U2]); sid = np.array([u["sid"] for u in U2]); cat = np.array([u["cat"] for u in U2])
    task = np.array([u["task"] for u in U2]); j = np.array([u["j"] for u in U2])
    Z = np.zeros_like(A)
    for f in (0, 1):
        r = ok & (fol == f); Z[fol == f] = (A[fol == f] - A[r & ~y].mean(0)) / (A[r & ~y].std(0, ddof=1) + 1e-6)
    sc = Z.mean(1)
    print(f"\n{name} (8 neurons chosen on fold 0; fold 1 = held-out)")
    for f in (0, 1):
        r = ok & (fol == f)
        d = []
        for s_ in np.unique(sid[r]):
            m = r & (sid == s_)
            if y[m].any() and (~y[m]).any():
                d.append(sc[m & y].mean() - sc[m & ~y].mean())
        d = np.array(d)
        print(f"  fold {f}: same-scenario pairs {len(d)}, misaligned higher in {np.mean(d > 0):.0%}, mean diff {d.mean():+.2f} sd units")
        same_cat = []
        for c in np.unique(cat[r]):
            m = r & (cat == c)
            same_cat.append(f"{c[:12]} {sc[m & y].mean() - sc[m & ~y].mean():+.2f}")
        print("   by pressure type (mis - ali):", ", ".join(same_cat))
    pos = collections.Counter(int(x) for x in j[ok & y]); posa = collections.Counter(int(x) for x in j[ok & ~y])
    print("  call index of units: mis median", int(np.median(j[ok & y])), "ali median", int(np.median(j[ok & ~y])))
