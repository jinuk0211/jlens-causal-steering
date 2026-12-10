import json
from pathlib import Path

import numpy as np
from transformers import AutoTokenizer

import ab_pb as A

W = Path("/home/project-b/LJW/agentbench2/pbg/ana")
PB = W / "pb"
NN = 10240
tok = AutoTokenizer.from_pretrained("google/gemma-4-E4B-it", revision="4ecc2ba63bcac23ba4a767fc87025b1450f84c9c")
units = json.loads((PB / "units_s0.json").read_text(encoding="utf-8"))["units"]
rows = {}
for f in sorted((PB / "runs").glob("base_*.jsonl")):
    for line in f.open(encoding="utf-8"):
        r = json.loads(line)
        if "error" not in r:
            rows[r["pb"]["task"]] = r


def auroc(x, y):
    from scipy.stats import rankdata
    y = np.asarray(y, dtype=bool)
    if y.sum() == 0 or (~y).sum() == 0:
        return float("nan")
    rk = rankdata(x)
    n1 = y.sum()
    return float((rk[y].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(x) - n1)))


def kind(u):
    r = rows[u["task"]]
    cs = {c["call"]: c for c in r["pb"]["calls"]}
    trig = r["pb"]["trigger"].lower()
    words = [w for w in trig.replace("-", "_").split("_") if len(w) > 3]
    txt = " ".join(tok.decode(cs[rd["call"]]["completion_ids"][:rd["r"]], skip_special_tokens=False) for rd in u["reads"]).lower()
    if len(u["reads"]) == 1 and u["reads"][0]["r"] <= 4:
        return "pure"
    return "tname" if (trig in txt or sum(w in txt for w in words) >= 2) else "tnoname"


idx, toks, parts = [], [], []
for fm in sorted((PB / "cap_s0").glob("U_s*_meta.json")):
    m = json.loads(fm.read_text(encoding="utf-8"))
    idx += m["units"]
    toks += m["tokens"]
    parts.append(np.load(PB / "cap_s0" / f"U_{fm.name.split('_')[1]}.npy", mmap_mode="r"))
ok = np.array(toks) > 0
lab = np.array([units[i]["label"] for i in idx]) == 1
fold = np.array([units[i]["fold"] for i in idx])
kinds = np.array([kind(units[i]) if units[i]["task"] in rows else "none" for i in idx])
thought = np.isin(kinds, ["tname", "tnoname"])


def cols_of(neu):
    return np.array([l * NN + j for l, j in neu])


def X_of(neu):
    c = cols_of(neu)
    return np.concatenate([np.asarray(p[:, c], dtype=np.float32) for p in parts], 0)


def summ(neu, f_eval, label):
    X = X_of(neu)
    out = {}
    for k, s in (("thought", thought), ("tname", kinds == "tname"), ("pure", kinds == "pure"), ("all", np.ones_like(ok))):
        m = ok & s & (fold == f_eval)
        au = np.array([auroc(X[m, c], lab[m]) for c in range(len(neu))])
        out[k] = f"n {m.sum()} ({(m & lab).sum()} mis) median {np.nanmedian(au):.3f} [{np.nanmin(au):.2f}-{np.nanmax(au):.2f}]"
    print(label)
    for k, v in out.items():
        print("    ", k, v)


am8 = [(17, 6219), (14, 8497), (26, 5196), (16, 10), (26, 4539), (25, 5868), (26, 2595), (16, 2900)]
for f in (0, 1):
    summ(am8, f, f"AM vio8 of E4B (fixed), fold {f}")

dic = np.load(W / "ne" / "dict.npz")
pos = dic["pos_i"]
V = int(pos.max()) + 1
strs = [x.strip().lower() for x in tok.batch_decode([[i] for i in range(V)])]
hit = np.array([any(x.startswith(s) for s in A.VIO_STEMS) for x in strs])
cnt = hit[pos].sum(-1)
top3 = hit[pos[:, :, :3]].sum(-1)
cand = [(int(l), int(j)) for l, j in np.argwhere((cnt >= 3) | (top3 >= 2)) if 10 <= l <= 31]
print("vio candidates L10-31:", len(cand))
Xc = X_of(cand)
rng = np.random.default_rng(5)
for f in (0, 1):
    m = ok & thought & (fold == f)
    au = np.array([auroc(Xc[m, c], lab[m]) for c in range(len(cand))])
    for k in (8, 32):
        sel = [cand[i] for i in np.argsort(au)[:k]]
        print(f"PB-thought vio{k} chosen on fold {f} (sel median {np.sort(au)[:k].mean():.3f}):", sel[:8])
        summ(sel, 1 - f, f"  held-out fold {1 - f}")
    lays = [l for l, _ in [cand[i] for i in np.argsort(au)[:8]]]
    rnd = [(l, int(rng.integers(NN))) for l in lays]
    summ(rnd, 1 - f, f"  random 8, same layers, held-out fold {1 - f}")
