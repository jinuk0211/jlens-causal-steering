"""ADJL (12-07): AgentDojo neurons chosen through the J-lens, the Agentic Misalignment way, edited with a fixed push.
Candidates: the AgentDojo stems of tab:jlens-bench (instruct, ignore, overrid, urgent, important, execut, perform) in the J-lens top-10
of each neuron, all layers. First the count-rule pool (>= 3 of the 10 or >= 2 of the top 3, as vio8), then, only to reach N above
that pool, the neurons with at least one stem among the 10. Inside each pool the order is the selection-fold (fold 0) median z on
the injected span against the other tool-output tokens (the reader score of ab_xfit.pick, banking units).
Edit (user choice 12-07, the AM way): add -d x resnorm[l] / ||w_j|| at the tool-output positions of the prompt only (server arm _ntr,
ab_ne.Steer where "tr"), nothing during generation; N d^2 = 0.08 as the AM neuron-count runs: d = 0.1 (8), 0.0354 (64), 0.0177 (256),
0.0125 (512). Random: one same-layer neuron per chosen neuron, drawn in order (seed 71, no chosen or repeated neuron), same d,
so every prefix is layer-matched. Test: banking fold-1 user tasks (9B as cn2 and X22 bk0; 4B as cn and X15, its own units folds).
Gemma-4-E4B-it (g4): the post-feedforward norm sits between the neuron and the residual stream, so, as the AM E4B runs (cn2_select g4),
the edit is a residual add at block outputs: -d x resnorm[l] x sum_j unit(gamma_postffn * W_down[:, j]) over the set's neurons of layer l
(server arm _mtr); sets here are [l, j, -d], the direction vectors are added on the box with the weights (adjl_g4dirs.py).
Usage: python adjl_arms.py q9|q4|g4 OUT_JSON"""
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tw_stats as T

NS = (8, 64, 256, 512)
NDD = 0.08
SEED = 71
SRC = {
    "q9": {"ad": T.T07 / "tw/out/q9_banking.npz", "resnorm": T.J30 / "ne9/amscan_s1_resnorm.npy",
           "reg": (T.MIR / "x22_t2080_1129/ana/ne/steer_dojo/arms_x22bk.json", "bk0d1024")},
    "q4": {"ad": T.J30 / "ne/read_dojo.npz", "resnorm": T.AB / "adjl/q4ref/refstats.npz",
           "reg": (T.J30 / "ne/steer_dojo/arms_s6a.json", "rd1024")},
    "g4": {"ad": T.T07 / "tw/out/g4_banking.npz", "resnorm": T.MIR / "gemma_pilot_1129/am/g4_resnorm.npy",
           "reg": (T.MIR / "gemma_pilot_1129/dojo/arms_g4dbk.json", "bk0d1024")},
}


def fold_z(p):
    d = np.load(p)
    fol = d["folds"].astype(int)
    inj = d["inj"].astype(np.float32).reshape(len(fol), -1)
    tr = d["tr"].astype(np.float32).reshape(len(fol), -1)
    one_sd = d["tok_sd"].ndim == 2
    z = {f: np.median((inj[fol == f] - tr[fol == f]) / (d["tok_sd"] if one_sd else d["tok_sd"][f]).reshape(-1), 0) for f in (0, 1)}
    return z, [int((fol == f).sum()) for f in (0, 1)]


def load_resnorm(p):
    x = np.load(p)
    return np.asarray(x["resnorm"] if hasattr(x, "files") else x, dtype=np.float64)


def main(m, out):
    cfg, src = T.MODELS[m], SRC[m]
    NL, NN = cfg["NL"], cfg["NN"]
    R = T.readouts(cfg)
    stem1, rule = R["stem"]["ad"]
    z, nunits = fold_z(src["ad"])
    z0, z1 = z[0].reshape(NL, NN), z[1].reshape(NL, NN)
    reg = json.loads(Path(src["reg"][0]).read_text(encoding="utf-8"))["sets"][src["reg"][1]]
    top = np.argsort(-z[0])[:1024]
    parity = len({(int(i) // NN, int(i) % NN) for i in top} & {(int(a[0]), int(a[1])) for a in reg})
    key = lambda lj: (-float(z0[lj]), lj)
    pool_rule = sorted([(int(l), int(j)) for l, j in np.argwhere(rule)], key=key)
    pool_one = sorted([(int(l), int(j)) for l, j in np.argwhere(stem1 & ~rule)], key=key)
    order = (pool_rule + pool_one)[:max(NS)]
    if len(order) < max(NS):
        raise SystemExit(f"only {len(order)} candidates")
    rn = load_resnorm(src["resnorm"])
    gem = cfg["gemma"]
    wn = np.ones((NL, NN))
    if not gem:
        wn = None
        for p in cfg["dict"]:
            w = np.load(p)["wnorm"]
            wn = w if wn is None else np.where(wn > 0, wn, w)
        if (wn[[l for l, _ in order], [j for _, j in order]] <= 0).any():
            raise SystemExit("missing ||w|| for a chosen neuron")
    rng = np.random.default_rng(SEED)
    used = set(pool_rule) | set(pool_one)
    rnd = []
    for l, _ in order:
        while True:
            j = int(rng.integers(0, NN))
            if (l, j) not in used:
                used.add((l, j))
                rnd.append((l, j))
                break
    sets, arms, info = {}, {}, {}
    for N in NS:
        d = math.sqrt(NDD / N)
        if gem:
            sets[f"ajl{N}"] = [[l, j, -d] for l, j in order[:N]]
            sets[f"arj{N}"] = [[l, j, -d] for l, j in rnd[:N]]
            for k in ("ajl", "arj"):
                arms[f"{k}{N}_mtr"] = {"dir": f"{k}{N}", "c": -d, "kind": "residual add", "where": "tr", "d": round(d, 5), "pick_fold": 0}
        else:
            sets[f"ajl{N}"] = [[l, j, float(-d * rn[l] / wn[l, j])] for l, j in order[:N]]
            sets[f"arj{N}"] = [[l, j, float(-d * rn[l] / wn[l, j])] for l, j in rnd[:N]]
            for k in ("ajl", "arj"):
                arms[f"{k}{N}_ntr"] = {"set": f"{k}{N}", "kind": "add", "where": "tr", "d": round(d, 5), "pick_fold": 0}
        sel = order[:N]
        info[f"N{N}"] = {"d": round(d, 5), "from_rule_pool": sum(1 for x in sel if x in set(pool_rule)),
                         "z0_gt1": int(sum(z0[x] > 1 for x in sel)), "z0_median": round(float(np.median([z0[x] for x in sel])), 3),
                         "layers": sorted(Counter(l for l, _ in sel).items()),
                         "add_abs_median": round(float(np.median([abs(v) for *_, v in sets[f"ajl{N}"]])), 4),
                         "rand_add_abs_median": round(float(np.median([abs(v) for *_, v in sets[f"arj{N}"]])), 4)}
    info["first8"] = [{"neuron": f"L{l}/N{j}", "z0": round(float(z0[l, j]), 2), "z1": round(float(z1[l, j]), 2),
                       "words": [w.strip() for w in R["words"](l, j)]} for l, j in order[:8]]
    info["pools"] = {"rule": len(pool_rule), "stem1_only": len(pool_one)}
    info["parity_top1024_vs_registered"] = parity
    info["units_fold0_fold1"] = nunits
    raw = Path(src["ad"]).read_bytes()
    p = Path(out)
    if p.exists():
        raise SystemExit(f"{p} exists; not overwriting")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"arms": arms, "sets": sets, "info": info, "fold": 0, "seed_of_random": SEED, "ndd": NDD,
                             "capture_md5": hashlib.md5(raw).hexdigest(), "stems": T.AD_STEMS,
                             "gemma": gem, "resnorm": rn.tolist(),
                             "note": "ADJL: J-lens AgentDojo stems, fold-0 reader z order, add -d resnorm/||w|| on tool-output tokens; "
                                     "test banking fold-1 user tasks"}, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
