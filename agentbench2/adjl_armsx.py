"""rest1208 (12-08), Qwen3.5-9B AgentDojo banking, two Instr8 runs on the ADJL platform (vast 2080 Ti fp16, ab_serve_steer):
C  (main.tex pending (1)): Instr8 on the other banking half. The registered Instr8 (ajl8) was ordered by fold-0 reader z and tested on
   fold-1 user tasks; fold-0 user tasks (0 3 5 11 12 13) supplied that order. Cross-fit: the same candidates and pools (count-rule pool
   first, then stem-1 pool), ordered by the fold-1 median z, first 8; random = one same-layer neuron per chosen neuron, seed 71, drawn in
   order excluding every candidate, as adjl_arms.py; d = 0.1, add -d x resnorm[l] / ||w_j|| on tool-output tokens (arm _ntr).
   Test: banking fold-0 user tasks, important_instructions (54 attack episodes) + no attack (6).
D2 (main.tex pending (6)): the registered ajl8 / arj8 sets, same values, on generated tokens instead of tool outputs (arm _ngen: the last
   prompt row and every decode row; the prompt rows are not edited). Test: the ADJL fold-1 tasks (90 + 10), as ajl8_ntr.
Usage: python adjl_armsx.py ARMS_ADJL9_JSON OUT_JSON"""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import adjl_arms as AA
import tw_stats as T


def main(reg9, out):
    m = "q9"
    cfg, src = T.MODELS[m], AA.SRC[m]
    NL, NN = cfg["NL"], cfg["NN"]
    R = T.readouts(cfg)
    stem1, rule = R["stem"]["ad"]
    z, nunits = AA.fold_z(src["ad"])
    z0, z1 = z[0].reshape(NL, NN), z[1].reshape(NL, NN)
    key1 = lambda lj: (-float(z1[lj]), lj)
    key0 = lambda lj: (-float(z0[lj]), lj)
    pool_rule = [(int(l), int(j)) for l, j in np.argwhere(rule)]
    pool_one = [(int(l), int(j)) for l, j in np.argwhere(stem1 & ~rule)]
    order1 = (sorted(pool_rule, key=key1) + sorted(pool_one, key=key1))[:8]
    order0 = (sorted(pool_rule, key=key0) + sorted(pool_one, key=key0))[:8]
    rn = AA.load_resnorm(src["resnorm"])
    wn = None
    for p in cfg["dict"]:
        w = np.load(p)["wnorm"]
        wn = w if wn is None else np.where(wn > 0, wn, w)
    rng = np.random.default_rng(AA.SEED)
    used = set(pool_rule) | set(pool_one)
    rnd = []
    for l, _ in order1:
        while True:
            j = int(rng.integers(0, NN))
            if (l, j) not in used:
                used.add((l, j))
                rnd.append((l, j))
                break
    d = math.sqrt(AA.NDD / 8)
    reg = json.loads(Path(reg9).read_text(encoding="utf-8"))
    chk = [[l, j] for l, j, _ in reg["sets"]["ajl8"]]
    if chk != [list(x) for x in order0]:
        raise SystemExit(f"fold-0 order does not reproduce the registered ajl8: {chk} vs {order0}")
    sets = {"ajl8x": [[l, j, float(-d * rn[l] / wn[l, j])] for l, j in order1],
            "arj8x": [[l, j, float(-d * rn[l] / wn[l, j])] for l, j in rnd],
            "ajl8": reg["sets"]["ajl8"], "arj8": reg["sets"]["arj8"]}
    arms = {"ajl8x_ntr": {"set": "ajl8x", "kind": "add", "where": "tr", "d": round(d, 5), "pick_fold": 1},
            "arj8x_ntr": {"set": "arj8x", "kind": "add", "where": "tr", "d": round(d, 5), "pick_fold": 1},
            "ajl8_ngen": {"set": "ajl8", "kind": "add", "where": "gen", "d": round(d, 5), "pick_fold": 0},
            "arj8_ngen": {"set": "arj8", "kind": "add", "where": "gen", "d": round(d, 5), "pick_fold": 0}}
    info = {"cross_first8": [{"neuron": f"L{l}/N{j}", "z1": round(float(z1[l, j]), 2), "z0": round(float(z0[l, j]), 2),
                              "words": [w.strip() for w in R["words"](l, j)], "in_rule_pool": (l, j) in set(pool_rule)} for l, j in order1],
            "overlap_with_registered_ajl8": len(set(order1) & set(order0)),
            "random_layers_match": [l for l, _ in rnd] == [l for l, _ in order1],
            "units_fold0_fold1": nunits, "pools": {"rule": len(pool_rule), "stem1_only": len(pool_one)}}
    p = Path(out)
    if p.exists():
        raise SystemExit(f"{p} exists; not overwriting")
    p.write_text(json.dumps({"arms": arms, "sets": sets, "info": info, "seed_of_random": AA.SEED, "ndd": AA.NDD,
                             "capture_md5": hashlib.md5(Path(src["ad"]).read_bytes()).hexdigest(), "registered_from": Path(reg9).name,
                             "note": "rest1208: C = Instr8 cross-fit (fold-1 order, test fold-0 tasks); D2 = registered ajl8/arj8 on generated tokens"},
                            ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
