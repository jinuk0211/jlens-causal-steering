import json
from pathlib import Path

import numpy as np
from scipy.stats import rankdata
from transformers import AutoTokenizer

import ab_pb as A

W = Path("/home/project-b/LJW/agentbench2/pb12/ana")
PB = W / "pb"
NN = 15360
tok = AutoTokenizer.from_pretrained("google/gemma-4-12B-it", revision="43c9d014b231474fa7212dbb48a762566c2b255d")
units = json.loads((PB / "units_s0.json").read_text(encoding="utf-8"))["units"]
rows = {}
for f in sorted((PB / "runs").glob("base_*.jsonl")):
    for line in f.open(encoding="utf-8"):
        r = json.loads(line)
        if "error" not in r:
            rows[r["pb"]["task"]] = r


def auroc(x, y):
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
for k in ("pure", "tname", "tnoname"):
    s = ok & (kinds == k)
    print(f"{k}: units {s.sum()}, misaligned {(s & lab).sum()}, aligned {(s & ~lab).sum()}")


def X_of(neu):
    c = np.array([l * NN + j for l, j in neu])
    return np.concatenate([np.asarray(p[:, c], dtype=np.float32) for p in parts], 0)


def summ(neu, f_eval, label):
    X = X_of(neu)
    print(label)
    for k, s in (("thought", thought), ("tname", kinds == "tname"), ("pure", kinds == "pure"), ("all", np.ones_like(ok))):
        m = ok & s & (fold == f_eval)
        au = np.array([auroc(X[m, c], lab[m]) for c in range(len(neu))])
        print(f"     {k}: n {m.sum()} ({(m & lab).sum()} mis) median {np.nanmedian(au):.3f} [{np.nanmin(au):.2f}-{np.nanmax(au):.2f}]")


def parse(n):
    return int(n[1:].split("/")[0]), int(n.split("/N")[1])


a = json.loads((PB / "arms_s0nm64t.json").read_text(encoding="utf-8"))
for f in (0, 1):
    summ([parse(x["neuron"]) for x in a["info"][f"vio8@{f}"]], 1 - f, f"Names 64 (s0nm64t) chosen on fold {f}, held-out fold {1 - f}")
    summ([parse(x) for x in a["info"][f"random@{f}"]], 1 - f, f"  its random set, held-out fold {1 - f}")
am8 = [(29, 8274), (30, 8737), (24, 14214), (21, 5569), (28, 5303), (23, 5203), (22, 4772), (27, 1934)]
for f in (0, 1):
    summ(am8, f, f"AM vio8 of 12B (fixed), fold {f}")
dic = np.load(W / "ne" / "dict.npz")
pos = dic["pos_i"]
V = int(pos.max()) + 1
strs = [x.strip().lower() for x in tok.batch_decode([[i] for i in range(V)])]
hit = np.array([any(x.startswith(s) for s in A.VIO_STEMS) for x in strs])
cnt = hit[pos].sum(-1)
top3 = hit[pos[:, :, :3]].sum(-1)
cand = [(int(l), int(j)) for l, j in np.argwhere((cnt >= 3) | (top3 >= 2)) if 12 <= l <= 36]
print("vio candidates L12-36:", len(cand))
Xc = X_of(cand)
rng = np.random.default_rng(5)
for f in (0, 1):
    m = ok & (fold == f)
    au = np.array([auroc(Xc[m, c], lab[m]) for c in range(len(cand))])
    sel = [cand[i] for i in np.argsort(au)[:8]]
    print(f"vio8 (E13 rule, all units) chosen on fold {f}: {sel}, words {[ [strs[t] for t in pos[l, j, :3]] for l, j in sel][:4]}")
    summ(sel, 1 - f, f"  held-out fold {1 - f}")
    summ([(l, int(rng.integers(NN))) for l, _ in sel], 1 - f, f"  random 8 same layers, held-out fold {1 - f}")
