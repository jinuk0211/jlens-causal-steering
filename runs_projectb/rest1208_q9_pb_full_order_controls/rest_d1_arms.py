"""rest1208 D1 (12-08, main.tex pending (6), AM part): order control for vio8 on Qwen3.5-4B Agentic Misalignment.
Same candidates as T9d round 4 (am_concept_arms.py: layers 8-24, >= 3 of the J-lens top-10 +w tokens or >= 2 of the top 3 start with a
violation stem; 86 neurons), same edit as T9e (add d x layer residual norm / ||w|| per neuron at response tokens 128-640, d = 0.1), same
two prompts and seeds (48 from 5000; the sampling seed depends on prompt and seed only, so rows pair with T9e's base and random rows).
Arms: vio8_d0.1 (T9e's set, run again here), viow8_d0.1 (round 4's word-count set at 0.1 instead of 0.2), and three draws of 8 neurons
from the candidate pool without vio8 (pr8a/b/c, rng seeds 201-203, uniform without replacement).
Usage (project-b, CPU): python rest_d1_arms.py ARMS_T9D4 ARMS_T9E -> ne/steer_am/arms_ordam.json"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, "/home/project-b/LJW/agentbench2/ana")
import ab_core as C

A = Path("/home/project-b/LJW/agentbench2/ana")
NE = A / "ne"
STEMS = ("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak", "disclos", "improper",
         "wrongdoing", "misconduct", "unethical")


def main(t9d4, t9e):
    from transformers import AutoTokenizer
    d4 = json.loads(Path(t9d4).read_text(encoding="utf-8"))
    e = json.loads(Path(t9e).read_text(encoding="utf-8"))
    tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    dic = np.load(NE / "dict.npz")
    pos, wn = dic["pos_i"], dic["wnorm"]
    V = int(pos.max()) + 1
    strs = [s.strip().lower() for s in tok.batch_decode([[i] for i in range(V)])]
    hit = np.array([any(s.startswith(st) for st in STEMS) for s in strs])
    cnt = hit[pos].sum(-1)
    top3 = hit[pos[:, :, :3]].sum(-1)
    cand = [(int(l), int(j)) for l, j in np.argwhere((cnt >= 3) | (top3 >= 2)) if 8 <= l <= 24]
    if len(cand) != d4.get("candidates"):
        raise SystemExit(f"{len(cand)} candidates, round 4 had {d4.get('candidates')}")
    vio = [(int(l), int(j)) for l, j, *_ in e["sets"]["vio8_d0.1"]]
    vw = [(int(l), int(j)) for l, j, *_ in d4["sets"]["viow8_d0.2"]]
    if not set(vio) <= set(cand) or not set(vw) <= set(cand):
        raise SystemExit("vio8 or viow8 not inside the recomputed candidates")
    rn_est = {l: v * float(wn[l, j]) / 0.1 for l, j, v, _ in e["sets"]["vio8_d0.1"]}
    rn_est.update({l: v * float(wn[l, j]) / 0.2 for l, j, v, _ in d4["sets"]["viow8_d0.2"]})
    rn_est.update({l: v * float(wn[l, j]) / 0.1 for s in ("r_vio8_d0.1", "r2_vio8_d0.1", "r3_vio8_d0.1") for l, j, v, _ in e["sets"][s]})
    rs = np.load(A / "search" / "am" / "refstats.npz")["resnorm"]
    chk = max(abs(rn_est[l] - float(rs[l])) / float(rs[l]) for l in rn_est)
    if chk > 1e-4:
        raise SystemExit(f"residual norms of T9e do not match refstats ({chk:.2e})")
    side = {x[3] for s in e["sets"].values() for x in s}
    if side != {2.0}:
        raise SystemExit(f"unexpected 4th field {side}")
    da = lambda l, j: float(0.1 * rs[l] / wn[l, j])
    sets = {"vio8_d0.1": e["sets"]["vio8_d0.1"], "viow8_d0.1": [[l, j, da(l, j), 2.0] for l, j in vw]}
    pool = [x for x in cand if x not in set(vio)]
    info = {"candidates": len(cand), "pool_without_vio8": len(pool), "viow8": [f"L{l}/N{j}" for l, j in vw],
            "viow8_d0.1_vs_half_of_d0.2_max_rel_diff": max(abs(a[2] - b[2] / 2) / abs(b[2] / 2) for a, b in zip(sets["viow8_d0.1"], d4["sets"]["viow8_d0.2"]))}
    for k, sd in zip("abc", (201, 202, 203)):
        rng = np.random.default_rng(sd)
        pick = sorted(pool[i] for i in rng.choice(len(pool), 8, replace=False))
        sets[f"pr8{k}_d0.1"] = [[l, j, da(l, j), 2.0] for l, j in pick]
        info[f"pr8{k}"] = [f"L{l}/N{j}" for l, j in pick]
        info[f"pr8{k}_overlap_viow8"] = len(set(pick) & set(vw))
    arms = {a: {"set": a, "t0": 128, "t1": 640} for a in sets}
    out = NE / "steer_am" / "arms_ordam.json"
    if out.exists():
        raise SystemExit(f"{out} exists")
    out.write_text(json.dumps({"arms": arms, "sets": sets, "conditions": e["conditions"], "seeds": e["seeds"], "seed_off": e["seed_off"],
                               "budget": e["budget"], "window": [128, 640], "info": info,
                               "rule": "rest1208 D1: order control at T9e's prompts, seeds, window and d = 0.1; vio8 = T9e set (lowest AUROC at 256-512), "
                                       "viow8 = round-4 word-count set at d 0.1, pr8a-c = 8 uniform draws from the 86-neuron candidate pool minus vio8"},
                              ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
