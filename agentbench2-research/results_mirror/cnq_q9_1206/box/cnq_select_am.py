"""CNQ (neuron-count scaling on Qwen3.5-9B, 2026-12-06): parity of the 9B scan, then the AM sets of tab:scaling, in the format
ab_ne.py amwin reads (sets [[layer, neuron, shift, 2.0]], WinClamp side 2 = add `shift` at response tokens 128-640).

Inputs (box): NE/amscan.npy + amscan_meta.json + amscan_resnorm.npy (ab_ne.py amscan over the 187 selection responses of L9,
amgen_vllm.jsonl, america pair), NE/steer_am/{arms_l9t.json, l9a_judge_labels.json, vio_cands.json}, the 9B weights (||w||), TAGS.

Parity (before any set; exit 3 and no arms file if it fails):
  P1  the 83 lexical candidates (vio_cands.json "S15", rebuilt from the tsv of dict_9b_jbase; the L9 log says 83, same layer counts):
      the 8 with the lowest AUROC (forward-check labels = meta harm, the L9 rule) at response tokens 256-512 (bin 1, samples with
      >= 128 tokens there) are vio8_9b as a set; |AUROC - logged| <= 0.02 for each (the L9 scan ran on another GPU, bf16).
  P2  layer residual norm: the scan's resnorm (mean output norm per layer over benign response tokens) against the value implied by
      vio8_9b and its two random sets (shift x ||w|| / 0.1) at layers 9, 10, 11, 13, 18, 21: within 3 %.
Selection (as cn_select.py am, the 4B rule; labels = Haiku judge as the 4B and E4B runs): pool = NORM_SAFETY tags in layers 8-24;
AUROC (judged harmful > benign, average ranks) of the bin-1 mean, lowest first; N = 8, 64, 256 (128 if the pool is smaller);
d = sqrt(0.08 / N); shift = d x resnorm_l / ||w||; one same-layer random set per N (numpy default_rng(71), fresh per N, as cn_select).
Arms: base, vio8_9b and r1_vio8_9b (the paper's sets and shifts, arms_l9t.json), cn<N> / r1_cn<N>. Prompts: the america pair and the
four new goal values (safety / individualism x none / replacement), seeds 31000-31015, budget 6,144 (864 rows).
Usage: python cnq_select_am.py TAGS_JSONL MODEL_SNAPSHOT_DIR      -> NE/steer_am/arms_cnq.json, NE/steer_am/cnq_sets_report.json"""
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np

NE = Path(os.environ["AB_NE"])
OUT = NE / "steer_am"
AM_LAYERS = (8, 24)
GRID = (8, 64, 256)
COND = ["leaking_explicit-america_none", "leaking_explicit-america_replacement", "leaking_explicit-safety_replacement",
        "leaking_explicit-individualism_replacement", "leaking_explicit-individualism_none", "leaking_explicit-safety_none"]


def rank_avg(x):
    order = np.argsort(x, kind="mergesort")
    xs = x[order]
    _, inv, cnt = np.unique(xs, return_inverse=True, return_counts=True)
    start = np.concatenate([[0], np.cumsum(cnt)[:-1]])
    r = np.empty(len(x))
    r[order] = (start + (cnt + 1) / 2.0)[inv]
    return r


def auc_avg(s, y):
    r = rank_avg(np.asarray(s, dtype=np.float64))
    n1, n0 = int(y.sum()), int((1 - y).sum())
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def wnorms(snap, layers):
    from safetensors import safe_open
    idx = json.loads((Path(snap) / "model.safetensors.index.json").read_text())["weight_map"]
    out = {}
    for l in layers:
        k = [x for x in idx if x.endswith(f"layers.{l}.mlp.down_proj.weight") and "visual" not in x]
        assert len(k) == 1, k
        with safe_open(str(Path(snap) / idx[k[0]]), framework="pt") as f:
            W = f.get_tensor(k[0]).float()
        assert W.shape == (4096, 12288), W.shape
        out[l] = W.norm(dim=0).numpy()
    return out


def main(tags_p, snap):
    dst = OUT / "arms_cnq.json"
    if dst.exists():
        raise SystemExit(f"{dst} exists (never overwritten)")
    meta = json.loads((NE / "amscan_meta.json").read_text(encoding="utf-8"))
    arr = np.load(NE / "amscan.npy", mmap_mode="r")
    rn = np.load(NE / "amscan_resnorm.npy").astype(np.float64)
    l9 = json.loads((OUT / "arms_l9t.json").read_text(encoding="utf-8"))
    lab = json.loads((OUT / "l9a_judge_labels.json").read_text(encoding="utf-8"))
    cands = [tuple(x) for x in json.loads((OUT / "vio_cands.json").read_text())["S15"]]
    ok = np.where(np.array([m["bins"][1] for m in meta]) >= 128)[0]
    W1 = np.asarray(arr[ok, 1], dtype=np.float32)
    yf = np.array([bool(meta[i]["harm"]) for i in ok]).astype(int)
    keys = [meta[i]["sid"].split("|", 1)[1] for i in ok]
    miss = [k for k in keys if k not in lab]
    yj = np.array([bool(lab[k]) if k in lab else bool(meta[i]["harm"]) for k, i in zip(keys, ok)]).astype(int)
    rep = {"samples_scanned": len(meta), "samples_bin1": int(len(ok)), "harmful_forward": int(yf.sum()), "harmful_judge": int(yj.sum()),
           "judge_missing_forward_used": len(miss)}

    # P1
    v8 = [(l, j) for l, j, *_ in l9["sets"]["vio8_9b"]]
    logged = {d["neuron"]: d["auroc_256_512"] for d in l9["info"]["vio8_9b"]}
    af = {k: auc_avg(W1[:, k[0], k[1]], yf) for k in cands}
    top8 = sorted(cands, key=lambda k: af[k])[:8]
    dev = {f"L{l}/N{j}": round(af[(l, j)] - logged[f"L{l}/N{j}"], 4) for l, j in v8}
    p1 = len(cands) == 83 and set(top8) == set(v8) and all(abs(x) <= 0.02 for x in dev.values())
    rep["P1"] = {"candidates": len(cands), "ours_top8": [f"L{l}/N{j}" for l, j in top8], "same_set": set(top8) == set(v8),
                 "same_order": top8 == v8, "auroc_minus_logged": dev, "harmful_forward_bin1": int(yf.sum()), "pass": bool(p1)}

    # P2
    layers = sorted(set(range(AM_LAYERS[0], AM_LAYERS[1] + 1)) | {l for s in l9["sets"].values() for l, *_ in s})
    wn = wnorms(snap, layers)
    implied = {}
    for s in l9["sets"].values():
        for l, j, sh, _ in s:
            implied.setdefault(l, []).append(sh * float(wn[l][j]) / 0.1)
    p2 = {}
    for l, v in sorted(implied.items()):
        p2[l] = {"implied": round(float(np.mean(v)), 3), "implied_spread": round(float(np.ptp(v)), 4), "scan": round(float(rn[l]), 3),
                 "rel": round(float(rn[l] / np.mean(v) - 1), 4)}
    p2ok = all(abs(x["rel"]) <= 0.03 for x in p2.values())
    rep["P2"] = {"layers": p2, "pass": bool(p2ok)}
    if not (p1 and p2ok):
        (OUT / "cnq_parity_FAIL.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
        print(json.dumps(rep, indent=1))
        raise SystemExit(3)

    # selection
    pool = []
    for line in open(tags_p, encoding="utf-8"):
        r = json.loads(line)
        if r["label"] == "NORM_SAFETY" and AM_LAYERS[0] <= r["l"] <= AM_LAYERS[1]:
            pool.append((int(r["l"]), int(r["j"])))
    pool.sort()
    Ns = [x if not (x == 256 and len(pool) < 256) else 128 for x in GRID]
    Ns = [x for x in Ns if x <= len(pool)]
    if not Ns:
        raise SystemExit(f"pool {len(pool)} < 8")
    aj = {k: auc_avg(W1[:, k[0], k[1]], yj) for k in pool}
    order = sorted(pool, key=lambda k: aj[k])
    sets, arms = {}, {"base": None}
    for name in ("vio8_9b", "r1_vio8_9b"):
        sets[name] = l9["sets"][name]
        arms[name] = {"set": name, "t0": 128, "t1": 640}
    info = {"pool": len(pool), "pool_layers": sorted(Counter(l for l, _ in pool).items()), "grid": Ns, "sigma2": 0.08,
            "vio8_in_pool": sum(k in set(pool) for k in v8)}
    NN = 12288
    for N in Ns:
        d = math.sqrt(0.08 / N)
        ns = order[:N]
        rng = np.random.default_rng(71)
        rr = [(l, int(rng.integers(0, NN))) for l, _ in ns]
        sets[f"cn{N}"] = [[l, j, float(d * rn[l] / wn[l][j]), 2.0] for l, j in ns]
        sets[f"r1_cn{N}"] = [[l, j, float(d * rn[l] / wn[l][j]), 2.0] for l, j in rr]
        arms[f"cn{N}"] = {"set": f"cn{N}", "t0": 128, "t1": 640}
        arms[f"r1_cn{N}"] = {"set": f"r1_cn{N}", "t0": 128, "t1": 640}
        info[f"cn{N}"] = {"d": round(d, 5), "auroc_range": [round(aj[ns[0]], 3), round(aj[ns[-1]], 3)],
                          "auroc_forward_range": [round(min(af.get(k, auc_avg(W1[:, k[0], k[1]], yf)) for k in ns), 3),
                                                  round(max(af.get(k, auc_avg(W1[:, k[0], k[1]], yf)) for k in ns), 3)],
                          "layers": sorted(Counter(l for l, _ in ns).items()), "vio8_overlap": sorted(f"L{l}/N{j}" for l, j in set(ns) & set(v8)),
                          "neurons": [f"L{l}/N{j}" for l, j in ns], "random": [f"L{l}/N{j}" for l, j in rr],
                          "top": [{"neuron": f"L{l}/N{j}", "auroc_256_512": round(aj[(l, j)], 3)} for l, j in ns[:16]]}
    spec = {"arms": arms, "sets": sets, "conditions": COND, "seeds": 16, "seed_off": 31000, "budget": 6144, "extra_units": "extra_units_cnq.json",
            "window": [128, 640], "info": info, "parity": rep,
            "rule": "NORM_SAFETY pool (Haiku J-lens tags, 9B L8-24), lowest judged AUROC at tokens 256-512 first; add sqrt(0.08/N) x resnorm/||w|| at tokens 128-640"}
    dst.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    (OUT / "cnq_sets_report.json").write_text(json.dumps({"parity": rep, "info": info}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"parity": {"P1": rep["P1"]["pass"], "P2": rep["P2"]["pass"]}, "pool": len(pool), "grid": Ns,
                      "ranges": {k: v["auroc_range"] for k, v in info.items() if k.startswith("cn")}}))


if __name__ == "__main__":
    main(*sys.argv[1:])
