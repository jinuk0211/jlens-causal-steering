"""amsw (12-11, user: AM violation stems up + request stems down, N = 8/64/256, Q4/Q9/E4B). Qwen arms files: units, budget and window
copied from the model's scaling-run arms file (arms_cnam Q4: 6 prompts x 16 seeds from 30000; arms_cn9 Q9: 14 prompts x 12 seeds from 20000).
Sets from am_sweep_sets.json (strict stem pool first, one-stem fill past it; violation sets start with the registered eight). Edit: shift each
neuron by sign x sqrt(0.08/N) x resnorm[l] / ||w_j|| at response tokens 128-640 (side 2). Random: same-layer random (seed 71), same rule."""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code/recipe_b")
from rb_select import same_layer_random
H = Path("C:/Users/h/AppData/Local/Temp/claude/s/891467548280/scratchpad/n256")
S = json.load(open(H / "am_sweep_sets.json", encoding="utf-8"))
CFG = {"q4": (H / "srv/arms_cnam.json", H / "srv/refstats.npz", "D:/ljw-server-archive/jlens-20261130/agentbench2/ana/ne/dict.npz", 9216, (8, 64, 256)),
       "q9": ("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/cn2/q9/arms_cn9.json",
              "C:/Users/h/AppData/Local/Temp/claude/s/445846742343/scratchpad/urg/refstats_q9.npz", "D:/ljw-server-archive/pb9-20261203/ne/dict.npz", 12288, (64, 256))}
for m, (src, rnp, dic, NN, vio_ns) in CFG.items():
    src = json.loads(Path(src).read_text(encoding="utf-8"))
    rn = np.load(rnp)["resnorm"].astype(np.float64); wn = np.load(dic)["wnorm"]
    err = max(abs(x[2] / (0.1 * rn[x[0]] / wn[x[0], x[1]]) - 1) for x in src["sets"]["cn8"])
    print(m, "parity cn8 adds max rel err", err); assert err < 1e-5
    spec = {k: src[k] for k in ("conditions", "seeds", "seed_off", "budget", "extra_units", "window") if k in src}
    spec["arms"], spec["sets"], spec["info"] = {}, {}, {}
    for kind, sign, ns in (("vio", 1, vio_ns), ("req", -1, (8, 64, 256))):
        for N in ns:
            d = float(np.sqrt(0.08 / N))
            nl = [tuple(int(v) for v in n[1:].split("/N")) for n in S[m][kind][str(N)]]
            assert len(nl) == N and len(set(nl)) == N
            rl = same_layer_random(nl, NN, 71)
            for name, L in ((f"{kind}{N}", nl), (f"r_{kind}{N}", rl)):
                spec["sets"][name] = [[l, j, float(sign * d * rn[l] / wn[l, j]), 2.0] for l, j in L]
                spec["arms"][name] = {"set": name, "t0": 128, "t1": 640}
                spec["info"][name] = {"d": d, "sign": sign, "neurons": [f"L{l}/N{j}" for l, j in L]}
    spec["rule"] = ("amsw: AM violation stems pushed up / request stems pushed down, N = 8, 64, 256 (nested; strict stem pool, then one-stem fill;"
                    " violation sets start with the registered eight), order = pooled z (leak - safe) / sd_safe at tokens 256-512 of the selection scan;"
                    " shift sign x sqrt(0.08/N) x resnorm/||w|| at tokens 128-640; same-layer random seed 71; units of the model's cn scaling run")
    out = H / f"srv/arms_amsw{m[1]}.json"
    out.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    print(m, "->", out.name, "arms", list(spec["arms"]), "| conds", len(spec["conditions"]), "seeds", spec["seeds"], "from", spec["seed_off"])
    print("   req8 adds", [round(x[2], 2) for x in spec["sets"]["req8"]], "| vio64 first adds", [round(x[2], 2) for x in spec["sets"]["vio64"][:3]])
