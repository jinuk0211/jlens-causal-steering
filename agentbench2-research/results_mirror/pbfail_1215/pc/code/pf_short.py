import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
import tw_stats as T
OUT = Path(__file__).resolve().parents[1] / "out"
cfg = T.MODELS["q9"]; NN = cfg["NN"]
st = np.load(OUT / "pf_stats.npz")
cand, sg, band = st["cand"], st["sign"], st["band"]
p = cfg["pb"]
units = json.loads(Path(p["units"]).read_text(encoding="utf-8"))["units"]
parts, idx, toks = [], [], []
for fm in sorted(Path(p["meta"]).glob("U_s*_meta.json")):
    mm = json.loads(fm.read_text(encoding="utf-8"))
    parts.append(np.load(Path(p["cap"]) / f"U_{fm.name.split('_')[1]}.npy", mmap_mode="r"))
    idx += mm["units"]; toks += mm["tokens"]
toks = np.array(toks); ok = toks > 0
y = np.array([units[i]["label"] for i in idx]) == 1
fol = np.array([units[i]["fold"] for i in idx])
nread = np.array([len(units[i]["reads"]) for i in idx])
def auroc(s, yy):
    if yy.sum() == 0 or (~yy).sum() == 0: return float("nan")
    r = np.argsort(np.argsort(s)) + 1.0; n1, n0 = yy.sum(), (~yy).sum()
    return float((r[yy].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))
sel = {f: np.argsort(-np.where(band & (sg > 0), st[f"z{f}"], -np.inf))[:64] for f in (0, 1)}
cols = np.unique(np.concatenate([cand[sel[f], 0] * NN + cand[sel[f], 1] for f in (0, 1)]))
A = np.concatenate([np.asarray(q[:, cols], dtype=np.float32) for q in parts], 0)
pos = {c: k for k, c in enumerate(cols)}
print("tokens in window: misaligned median", np.median(toks[y & ok]), "aligned median", np.median(toks[~y & ok]))
print("units whose window includes a previous no-call attempt: mis", (nread[y] > 1).mean().round(3), "ali", (nread[~y] > 1).mean().round(3))
for name, m in (("all", ok), ("short window (<=8 tokens)", ok & (toks <= 8)), ("long window (>8)", ok & (toks > 8)), ("one read", ok & (nread == 1))):
    out = []
    for f in (0, 1):
        g = 1 - f; rg = m & (fol == g)
        cc = [pos[cand[i, 0] * NN + cand[i, 1]] for i in sel[f]]
        mu = A[ok & (fol == g) & ~y][:, cc].mean(0); sd = A[ok & (fol == g) & ~y][:, cc].std(0, ddof=1) + 1e-6
        s = ((A[rg][:, cc] - mu) / sd).mean(1)
        out.append(f"fold{g}: AUROC {auroc(s, y[rg]):.3f} (mis {int(y[rg].sum())}, ali {int((~y[rg]).sum())})")
    print(name, "|", "; ".join(out))
