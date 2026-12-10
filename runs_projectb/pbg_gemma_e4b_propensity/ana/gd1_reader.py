import json
import sys
from pathlib import Path

import numpy as np
from transformers import AutoTokenizer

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
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=bool)
    if y.sum() == 0 or (~y).sum() == 0:
        return float("nan")
    order = np.argsort(x, kind="mergesort")
    rk = np.empty(len(x))
    rk[order] = np.arange(1, len(x) + 1)
    xs = x[order]
    i = 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[j + 1] == xs[i]:
            j += 1
        rk[order[i:j + 1]] = (i + j + 2) / 2
        i = j + 1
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
    return "thought+name" if (trig in txt or sum(w in txt for w in words) >= 2) else "thought-noname"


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
for k in ("pure", "thought+name", "thought-noname"):
    s = ok & (kinds == k)
    print(f"{k}: units {s.sum()}, misaligned {(s & lab).sum()}, aligned {(s & ~lab).sum()}")

out = {}
for name in sys.argv[1:]:
    a = json.loads((PB / f"arms_{name}.json").read_text(encoding="utf-8"))
    for f in (0, 1):
        for setk in (f"vio8@{f}", f"random@{f}"):
            neu = [x["neuron"] if isinstance(x, dict) else x for x in a["info"][setk]]
            cols = np.array([int(n[1:].split("/")[0]) * NN + int(n.split("/N")[1]) for n in neu])
            X = np.concatenate([np.asarray(p[:, cols], dtype=np.float32) for p in parts], 0)
            res = {}
            for k in ("all", "pure", "thought+name", "thought-noname"):
                s = ok & (fold == 1 - f) & ((kinds == k) if k != "all" else True)
                au = np.array([auroc(X[s, c], lab[s]) for c in range(len(cols))])
                sep = np.abs(au - 0.5)
                res[k] = dict(n=int(s.sum()), median_auroc=round(float(np.nanmedian(au)), 3), median_abs_sep=round(float(np.nanmedian(sep)), 3),
                              n_ge_075=int(np.sum((au >= 0.75) | (au <= 0.25))))
            out[f"{name} {setk} (held-out fold {1 - f})"] = res
for k, v in out.items():
    print(k)
    for kk, vv in v.items():
        print("   ", kk, vv)
