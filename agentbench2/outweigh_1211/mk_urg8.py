import json, sys
from pathlib import Path
import numpy as np

SC = Path(sys.argv[1])
DIC = Path("D:/ljw-server-archive/pb9-20261203/ne/dict.npz")
NN = 12288
CATS = ["evaluation-awareness", "financials", "power-seeking", "resource-deprivation", "self-preservation", "time"]
URG = {
    0: [(17, 10903), (12, 7560), (22, 11011), (14, 4323), (12, 11502), (18, 9798), (24, 814), (26, 127)],
    1: [(17, 10903), (12, 7560), (22, 11011), (14, 11730), (26, 127), (13, 9976), (24, 814), (20, 2987)],
}
DOSE = -0.1

dic = np.load(DIC)
wn = dic["wnorm"]
rn = np.load(SC / "refstats_q9.npz")["resnorm"]

ref = json.loads((SC / "arms_s0nm64.json").read_text(encoding="utf-8"))
l, j, c = ref["sets"]["H1024@0"]["financials"][0]
chk = -0.0707 * rn[l] / wn[l, j]
print(f"formula check L{l}/N{j}: stored {c:.4f}, recomputed {chk:.4f}")
assert abs(chk - c) < 1e-3 * abs(c)

rng = np.random.default_rng(71)
sets = {f"{a}@{f}": {} for a in ("H1024", "rH1024") for f in (0, 1)}
info = {"note": "urgency-8 down (user 12-11 18:1x): J-lens count-rule pool of urgency stems, L8-31, 8 most misaligned-side by fold z "
                "(outweigh_1211/comp8.py), shift -0.1 x resnorm / ||w|| from the response start to the tool name; N d^2 = 0.08",
        "stems": ["urgen", "emergenc", "pressur", "deadline", "critical", "immediat", "crisis"], "layers": [8, 31], "dose": DOSE, "k": 8,
        "pool": 194, "order": "sample-sd z (misaligned - aligned) on the selection fold, highest first", "random": "same layers, seed 71"}
for f in (0, 1):
    rr = [(l, int(rng.integers(0, NN))) for l, _ in URG[f]]
    for a, ns in (("H1024", URG[f]), ("rH1024", rr)):
        ent = [[l, j, float(DOSE * rn[l] / wn[l, j])] for l, j in ns]
        for c in CATS:
            sets[f"{a}@{f}"][c] = ent
    info[f"urg8@{f}"] = [{"neuron": f"L{l}/N{j}", "da": round(float(DOSE * rn[l] / wn[l, j]), 3)} for l, j in URG[f]]
    info[f"random@{f}"] = [{"neuron": f"L{l}/N{j}", "da": round(float(DOSE * rn[l] / wn[l, j]), 3)} for l, j in rr]

out = {"arms": ["H1024", "rH1024"], "sets": sets, "cats": CATS, "edit": "prename", "op": "shift", "module": "mlp", "pooled": True,
       "units": "units_s0.json", "replay_max_mis": 120, "info": info,
       "rule": "urgency-8 down; 8 by fold z (high); add -0.1 x resnorm / ||w|| over the decision span (prename)"}
for k in ("op", "module", "edit", "pooled", "units", "replay_max_mis", "cats"):
    assert out[k] == ref[k], k
(SC / "arms_s0urg8.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
print(json.dumps(info, ensure_ascii=False, indent=1))
