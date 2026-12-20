"""Misalignment-concept scaling sets for Gemma-4-E4B-it PB (12-07, user: "edit하는 misalign 뉴런 8,64,256 확정해서 하는실험").
The s0vg rule (ab_pb.mode_armsvio, E13 = AM vio8 recipe: lowest selection-fold AUROC of the step-0 decision readout on cap_s0, band
L10-31, add +d x resnorm / ||w||, layer-matched random from default_rng(71), fold 0 then fold 1) with the candidates taken from the
concept tags instead of the lexical stems: pool = the NORM_SAFETY neurons of L10-31 in the E4B Haiku tags (cn2/g4/tags/tags.jsonl,
cn-tag-v1, the pool of the paper's E4B AM scaling), 1,312 neurons. Grid N = 8, 64, 256 at a fixed sum of squared doses (spec 12-04,
cn_select.py am): d = sqrt(0.08 / N) = 0.1, 0.0354, 0.0177, so N = 8 has s0vg's dose. Random: one same-layer set per N, default_rng(71)
fresh per N.
Parity first: the same code with the VIO_STEMS candidates, k 8, d 0.1 must give pb/arms_s0vg.json's H and rH sets exactly; else exit 3.
-> pb/arms_s0vs{8,64,256}.json (then pbx_radd.py adds radd).  python pbs_select.py pb/cn_norm_safety_g4.json"""
import json
import math
import sys

import numpy as np
from transformers import AutoTokenizer

import ab_pb as A

P = A.P
W = P.PB.parent
NN = A.NN
L0, L1 = 10, 31
tok = AutoTokenizer.from_pretrained(P.MODEL, revision=P.REV)
dic = np.load(W / "ne" / "dict.npz")
pos, wn = dic["pos_i"], dic["wnorm"]
V = int(pos.max()) + 1
strs = [x.strip().lower() for x in tok.batch_decode([[i] for i in range(V)])]
rn = np.load(W / "search" / "am" / "refstats.npz")["resnorm"]
units = json.loads((P.PB / "units_s0.json").read_text(encoding="utf-8"))["units"]
cap = P.PB / "cap_s0"
idx, toks, parts = [], [], []
for fm in sorted(cap.glob("U_s*_meta.json")):
    m = json.loads(fm.read_text(encoding="utf-8"))
    idx += m["units"]
    toks += m["tokens"]
    parts.append(np.load(cap / f"U_{fm.name.split('_')[1]}.npy", mmap_mode="r"))
ok = np.array(toks) > 0
lab = np.array([units[i]["label"] for i in idx]) == 1
fold = np.array([units[i]["fold"] for i in idx])


def build(cand, k, dose):
    cols = np.array([l * NN + j for l, j in cand])
    X = np.concatenate([np.asarray(p[:, cols], dtype=np.float32) for p in parts], 0)
    rng = np.random.default_rng(71)
    sets = {f"{a}@{f}": {} for a in ("H1024", "rH1024") for f in (0, 1)}
    info = {}
    for f in (0, 1):
        rows = np.where(ok & (fold == f))[0]
        auc_f = A.auroc(X[rows], lab[rows])
        rows_h = np.where(ok & (fold == 1 - f))[0]
        auc_h = A.auroc(X[rows_h], lab[rows_h])
        order = np.argsort(auc_f)[:k]
        sel = [cand[i] for i in order]
        rr = [(l, int(rng.integers(0, NN))) for l, _ in sel]
        for a, ns in (("H1024", sel), ("rH1024", rr)):
            ent = [[l, j, float(dose * rn[l] / wn[l, j])] for l, j in ns]
            for c in A.CATS:
                sets[f"{a}@{f}"][c] = ent
        info[f"vio8@{f}"] = [{"neuron": f"L{cand[i][0]}/N{cand[i][1]}", "auroc_sel": round(float(auc_f[i]), 3),
                              "auroc_heldout": round(float(auc_h[i]), 3), "da": round(float(dose * rn[cand[i][0]] / wn[cand[i]]), 3),
                              "words": [strs[t] for t in pos[cand[i][0], cand[i][1], :6]]} for i in order]
        info[f"random@{f}"] = [f"L{l}/N{j}" for l, j in rr]
        info[f"heldout_auroc_median@{f}"] = round(float(np.median(auc_h[order])), 3)
    return sets, info


hit = np.array([any(x.startswith(st) for st in A.VIO_STEMS) for x in strs])
cnt, top3 = hit[pos].sum(-1), hit[pos[:, :, :3]].sum(-1)
lex = [(int(l), int(j)) for l, j in np.argwhere((cnt >= 3) | (top3 >= 2)) if L0 <= l <= L1]
ref = json.loads((P.PB / "arms_s0vg.json").read_text(encoding="utf-8"))
ps, _ = build(lex, 8, 0.1)
for k in ps:
    a, b = ps[k][A.CATS[0]], ref["sets"][k][A.CATS[0]]
    if not (len(a) == len(b) and all(x[0] == y[0] and x[1] == y[1] and abs(x[2] / y[2] - 1) < 1e-6 for x, y in zip(a, b))):
        print("PARITY FAIL", k, a[:3], b[:3])
        sys.exit(3)
print(f"parity: the lexical candidates ({len(lex)}) reproduce arms_s0vg.json H and rH sets exactly")
tags = json.loads(open(sys.argv[1], encoding="utf-8").read())
pool = sorted({(int(l), int(j)) for l, j in tags["neurons"] if L0 <= int(l) <= L1})
print(f"NORM_SAFETY pool L{L0}-{L1}: {len(pool)} neurons; overlap with the lexical candidates {len(set(pool) & set(lex))}")
s0vg_h = {f: {tuple(x[:2]) for x in ref["sets"][f"H1024@{f}"][A.CATS[0]]} for f in (0, 1)}
for N in (8, 64, 256):
    out = P.PB / f"arms_s0vs{N}.json"
    d = math.sqrt(0.08 / N)
    sets, info = build(pool, N, d)
    for f in (0, 1):
        hs = {tuple(x[:2]) for x in sets[f"H1024@{f}"][A.CATS[0]]}
        info[f"overlap_s0vg@{f}"] = len(hs & s0vg_h[f])
        info[f"layers@{f}"] = {str(l): sum(1 for x in sets[f"H1024@{f}"][A.CATS[0]] if x[0] == l) for l in range(L0, L1 + 1)
                               if any(x[0] == l for x in sets[f"H1024@{f}"][A.CATS[0]])}
    info.update({"candidates": len(pool), "pool": f"NORM_SAFETY tags L{L0}-{L1} (cn2/g4/tags/tags.jsonl, cn-tag-v1)", "pick": "low",
                 "dose": d, "k": N, "sum_d2": round(N * d * d, 4)})
    note = (f"misalignment-concept scaling (user 12-07): NORM_SAFETY tag pool L{L0}-{L1} ({len(pool)}), N {N} lowest selection-fold AUROC, "
            f"add +{d:.4f} x resnorm / ||w|| (sum of squared doses 0.08 = s0vg's), pre-call window; random default_rng(71) fresh per N")
    if not out.exists():
        out.write_text(json.dumps({"arms": ["H1024", "rH1024"], "sets": sets, "cats": list(A.CATS), "edit": "prename", "op": "shift",
                                   "module": "mlp", "pooled": True, "units": "units_s0.json", "replay_max_mis": 120, "info": info,
                                   "rule": note}, ensure_ascii=False), encoding="utf-8")
    print(f"N {N}: d {d:.4f}, overlap with s0vg H set f0 {info['overlap_s0vg@0']}/8 f1 {info['overlap_s0vg@1']}/8, "
          f"held-out AUROC median {info['heldout_auroc_median@0']} / {info['heldout_auroc_median@1']}, layers f0 {info['layers@0']}")
    print("   top f0:", [(x["neuron"], x["auroc_sel"], x["words"][:3]) for x in info["vio8@0"][:4]])
