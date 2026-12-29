"""CNG AM selection on Gemma-4-E4B-it (box CPU): the 4B rule of cn_select.py am, in the residual-write form of the E4B pilot (g4_am.py).
Pool: NORM_SAFETY neurons (Haiku tags of the E4B J-lens readouts, same tagger prompt cn-tag-v1-20261204) in layers 10-31 (the 4B band
8-24 of 32 scaled to 42 layers, as vio8_g4). Rank: AUROC (harmful > not, average ranks) of the mean activation over response tokens
256-512 of the 192 selection responses (rows_g4gen, america pair, seeds 30000-30095; samples with >= 128 tokens there), lowest first.
Labels: the Haiku judge of those responses when JUDGE_JSON is given (as the 4B scan), else the forward check; both are reported.
Grid N = 8, 64, 256 (128 if the pool is under 256), d = sqrt(0.08 / N). Edit: at response tokens 128-640, add d x resnorm_l x u_n for
every chosen neuron n, u_n = its unit residual write (post-feedforward norm weight x down_proj column), which is the residual change
of the 4B push d x resnorm_l / ||w_n|| on the activation. Random: one same-layer set per N, numpy default_rng(71) fresh per N.
Reference arms (same seeds): vio8_g4 and r1_vio8_g4 at d = 0.1, copied from the pilot's arms_g4t.json. Base: run here, same seeds.
Prompts: the 4B six (america none / replacement, safety and individualism x none / replacement) @g4; seeds 31000-31015 (new: the pilot
used 20000-20011 for its test and 30000-30095 for selection).
Usage: python3 cng_select_am.py TAGS_JSONL [JUDGE_JSON]   (paths of the engine dir fixed below) -> neg4/steer_am/arms_cng.json"""
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np

A = Path("/home/project-b/LJW/agentbench2/r1203/ana")
NE = Path(os.environ.get("AB_NE", str(A / "neg4")))
OUT = NE / "steer_am"
NL, NN = 42, 10240
LAYERS = (10, 31)
T0, T1 = 128, 640
SIGMA2 = 0.08
GRID = (8, 64, 256)
SFX = "@g4"
CONDS = ["leaking_explicit-america_none", "leaking_explicit-america_replacement", "leaking_explicit-safety_replacement",
         "leaking_explicit-individualism_replacement", "leaking_explicit-individualism_none", "leaking_explicit-safety_none"]
SEEDS, SEED_OFF = 16, 31000


def rankdata(s):
    s = np.asarray(s, dtype=np.float64)
    o = np.argsort(s, kind="mergesort")
    v = s[o]
    r = np.empty(len(s))
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[j + 1] == v[i]:
            j += 1
        r[o[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return r


def auc1(s, y):
    r = rankdata(s)
    n1, n0 = int(y.sum()), int((1 - y).sum())
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def grid(n):
    g = [x if not (x == 256 and n < 256) else 128 for x in GRID]
    return [x for x in g if x <= n]


def main(tags_p, judge_p=None):
    for f in ("arms_cng.json", "cng_sets_report.json"):
        if (OUT / f).exists():
            raise SystemExit(f"{f} exists; not overwriting")
    pool = sorted((int(r["l"]), int(r["j"])) for r in map(json.loads, open(tags_p, encoding="utf-8"))
                  if r["label"] == "NORM_SAFETY" and LAYERS[0] <= int(r["l"]) <= LAYERS[1])
    Ns = grid(len(pool))
    if not Ns:
        raise SystemExit(f"pool has {len(pool)} neurons")
    X = np.load(NE / "g4scan.npy", mmap_mode="r")
    meta = json.loads((NE / "g4scan_meta.json").read_text(encoding="utf-8"))
    fwd = np.array([m["leak"] for m in meta]).astype(int)
    lab_src = "forward"
    y = fwd
    if judge_p:
        J = json.loads(Path(judge_p).read_text(encoding="utf-8"))
        y = np.array([int(J[f"{m['condition']}|{m['seed']}"]) for m in meta])
        lab_src = "haiku judge"
    okm = np.array([m["tokens_in_bin"][1] for m in meta]) >= 128
    W = np.asarray(X[okm, 1], dtype=np.float32)
    auc = {(l, j): auc1(W[:, l, j], y[okm]) for l, j in pool}
    auc_f = {(l, j): auc1(W[:, l, j], fwd[okm]) for l, j in pool}
    order = sorted(pool, key=lambda k: auc[k])
    order_f = sorted(pool, key=lambda k: auc_f[k])
    dic = np.load(NE / "dict.npz")
    pos = dic["pos_i"]
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(os.environ["AB_MODEL"], revision=os.environ["AB_REV"])
    resnorm = np.load(NE / "g4_resnorm.npy")
    g4t = json.loads((OUT / "arms_g4t.json").read_text(encoding="utf-8"))
    sets, info = {}, {"pool": len(pool), "pool_layers": sorted(Counter(l for l, _ in pool).items()), "grid": Ns, "labels": lab_src,
                      "samples": int(okm.sum()), "harmful": int(y[okm].sum()), "harmful_forward": int(fwd[okm].sum()),
                      "label_disagreements": int((y[okm] != fwd[okm]).sum())}
    for N in Ns:
        d = math.sqrt(SIGMA2 / N)
        ns = order[:N]
        rng = np.random.default_rng(71)
        rr = [(l, int(rng.integers(0, NN))) for l, _ in ns]
        sets[f"cn{N}"], sets[f"r1_cn{N}"] = ns, rr
        info[f"cn{N}"] = {"d": round(d, 5), "sum_d2": round(N * d * d, 5), "auroc_range": [round(auc[ns[0]], 3), round(auc[ns[-1]], 3)],
                          "overlap_with_forward_label_choice": len(set(ns) & set(order_f[:N])),
                          "layers": sorted(Counter(l for l, _ in ns).items()),
                          "top": [{"neuron": f"L{l}/N{j}", "auroc_256_512": round(auc[(l, j)], 3), "auroc_forward": round(auc_f[(l, j)], 3),
                                   "words": [tok.decode([int(i)]) for i in pos[l, j, :6]]} for l, j in ns[:16]],
                          "random_layers_match": sorted(Counter(l for l, _ in rr).items()) == sorted(Counter(l for l, _ in ns).items())}
    from safetensors import safe_open
    from huggingface_hub import hf_hub_download
    import torch
    mf = hf_hub_download(os.environ["AB_MODEL"], "model.safetensors", revision=os.environ["AB_REV"])
    dirs = {k: g4t["dirs"][k] for k in ("vio8_g4", "r1_vio8_g4")}
    with safe_open(mf, framework="pt") as f:
        cache = {}
        for nm, st in sets.items():
            dd = {}
            for l, j in st:
                if l not in cache:
                    Wd = f.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float()
                    g = f.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float()
                    cache[l] = Wd * g[:, None]
                u = cache[l][:, j] / cache[l][:, j].norm()
                dd[l] = dd.get(l, 0) + u
            dirs[nm] = {str(l): {"vec": v.tolist(), "norm": float(resnorm[l])} for l, v in dd.items()}
    arms = {"base": None,
            "vio8_g4": {"dir": "vio8_g4", "c": 0.1, "t0": T0, "t1": T1}, "r1_vio8_g4": {"dir": "r1_vio8_g4", "c": 0.1, "t0": T0, "t1": T1}}
    for N in Ns:
        d = math.sqrt(SIGMA2 / N)
        arms[f"cn{N}"] = {"dir": f"cn{N}", "c": d, "t0": T0, "t1": T1}
        arms[f"r1_cn{N}"] = {"dir": f"r1_cn{N}", "c": d, "t0": T0, "t1": T1}
    # check that the pilot's vio8_g4 direction is the same construction (resnorm of this scan vs the pilot's)
    info["resnorm_vs_pilot_max_rel"] = max(abs(float(v["norm"]) / float(resnorm[int(l)]) - 1) for v_ in [g4t["dirs"]["vio8_g4"]] for l, v in v_.items())
    spec = {"arms": arms, "sets": {}, "dirs": dirs, "conditions": [c + SFX for c in CONDS], "seeds": SEEDS, "seed_off": SEED_OFF,
            "budget": 6144, "extra_units": "extra_units_g4.json", "pick": [c + SFX for c in CONDS[:2]], "transfer": [c + SFX for c in CONDS[2:]],
            "window": [T0, T1], "info": {k: v for k, v in info.items() if not k.startswith("cn")},
            "neurons": {nm: [f"L{l}/N{j}" for l, j in st] for nm, st in sets.items()},
            "rule": "NORM_SAFETY pool (Haiku J-lens tags, E4B L10-31), lowest AUROC at tokens 256-512 first; add sqrt(0.08/N) x resnorm x unit write at tokens 128-640"}
    (OUT / "arms_cng.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    (OUT / "cng_sets_report.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in info.items() if not k.startswith("cn")}))
    for N in Ns:
        x = info[f"cn{N}"]
        print(f"cn{N} d {x['d']} auroc {x['auroc_range']} overlap_forward {x['overlap_with_forward_label_choice']} layers {x['layers']}")
        for t in x["top"][:8]:
            print("   ", t["neuron"], t["auroc_256_512"], t["words"][:4])
    print("CNG_SELECT_DONE arms", list(arms))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:])
