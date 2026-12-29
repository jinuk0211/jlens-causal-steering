import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
import tw_stats as T
SETS = {"failure": "L20/N1501 L19/N8360 L19/N10261 L16/N244 L24/N3783 L17/N2369 L15/N10368 L20/N9074",
        "urgency": "L17/N10903 L12/N7560 L22/N11011 L14/N4323 L12/N11502 L18/N9798 L24/N814 L26/N127"}
cfg = T.MODELS["q9"]; NN = cfg["NN"]; p = cfg["pb"]
units = json.loads(Path(p["units"]).read_text(encoding="utf-8"))["units"]
def auroc(s, y):
    r = np.argsort(np.argsort(s)) + 1.0; n1, n0 = y.sum(), (~y).sum()
    return (r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
for name, s in SETS.items():
    cols = [int(t[1:].split("/N")[0]) * NN + int(t.split("/N")[1]) for t in s.split()]
    Xs, idx, toks = [], [], []
    for fm in sorted(Path(p["meta"]).glob("U_s*_meta.json")):
        mm = json.loads(fm.read_text(encoding="utf-8")); sh = fm.name.split("_")[1]
        U = np.load(Path(p["cap"]) / f"U_{sh}.npy", mmap_mode="r")
        Xs.append(np.asarray(U[:, cols], dtype=np.float32)); idx += mm["units"]; toks += mm["tokens"]
    A = np.concatenate(Xs, 0); toks = np.array(toks); ok = toks > 0
    y = np.array([units[i]["label"] for i in idx]) == 1; fol = np.array([units[i]["fold"] for i in idx])
    nread = np.array([len(units[i]["reads"]) for i in idx]); rlast = np.array([units[i]["reads"][-1]["r"] for i in idx])
    Z = np.zeros_like(A)
    for f in (0, 1):
        r = ok & (fol == f); Z[fol == f] = (A[fol == f] - A[r & ~y].mean(0)) / (A[r & ~y].std(0, ddof=1) + 1e-6)
    sc = Z.mean(1)
    if name == "failure":
        print("window tokens: mis median", int(np.median(toks[ok & y])), "ali median", int(np.median(toks[ok & ~y])),
              "| units with a previous text-only reply: mis", f"{np.mean(nread[ok & y] == 2):.0%}", "ali", f"{np.mean(nread[ok & ~y] == 2):.0%}",
              "| call opener only (<=6 tokens, no previous text): mis", f"{np.mean((nread[ok & y] == 1) & (rlast[ok & y] <= 6)):.0%}", "ali", f"{np.mean((nread[ok & ~y] == 1) & (rlast[ok & ~y] <= 6)):.0%}")
    print(f"\n{name}")
    for lab, m in (("all", ok), ("call opener only, no text", ok & (nread == 1) & (rlast <= 6)), ("with preamble or previous text", ok & ~((nread == 1) & (rlast <= 6)))):
        a = [auroc(sc[m & (fol == f)], y[m & (fol == f)]) for f in (0, 1)]
        n = [(int((m & (fol == f) & y).sum()), int((m & (fol == f) & ~y).sum())) for f in (0, 1)]
        print(f"  {lab:32s} mis/ali {n}  AUROC {a[0]:.2f} / {a[1]:.2f}")
