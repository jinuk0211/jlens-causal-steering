"""Plan B, Agentic Misalignment zero-shot arm (RECIPE_B_PLAN.md v4/v5, 12-08): adds arm U0 to an existing AM scaling arms file
(arms_cnam.json 4B, arms_cn9.json 9B, arms_cng4.json E4B) so prompts, seeds, window and the ordered (cn256) and random (r1_cn256)
rows of that run are reused. U0 = 256 neurons drawn at random from the model's Haiku NORM_SAFETY pool with the layer counts of cn256
(default_rng(72)), same dose rule as cn256: Qwen add d x resnorm[l] / ||w|| (side 2), Gemma block-output add of the summed unit
gamma-scaled writes with c = d. Parity: cn256's own adds (Qwen) are rebuilt from RESNORM and WNORM before anything is written.
python rb_am_u0.py SRC_ARMS OUT_ARMS POOL_JSONL L0 L1 --resnorm R --dict D     (Qwen, on the PC)
python rb_am_u0.py SRC_ARMS OUT_ARMS POOL_JSONL L0 L1 --gemma-model MODEL_FILE  (Gemma, on the server)"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rb_select import load_rn, zero_shot

ap = argparse.ArgumentParser()
ap.add_argument("src")
ap.add_argument("out")
ap.add_argument("pool")
ap.add_argument("l0", type=int)
ap.add_argument("l1", type=int)
ap.add_argument("--resnorm", default="")
ap.add_argument("--dict", default="")
ap.add_argument("--gemma-model", default="")
ap.add_argument("--set", default="cn256")
a = ap.parse_args()
out = Path(a.out)
if out.exists():
    raise SystemExit(f"{out} exists")
spec = json.loads(Path(a.src).read_text(encoding="utf-8"))
pool = []
for line in open(a.pool, encoding="utf-8"):
    r = json.loads(line)
    if r["label"] == "NORM_SAFETY" and a.l0 <= r["l"] <= a.l1:
        pool.append((int(r["l"]), int(r["j"])))
pool = sorted(pool)
arm = spec["arms"][a.set]
if "set" in arm:
    ref = [(int(x[0]), int(x[1])) for x in spec["sets"][arm["set"]]]
    adds = [float(x[2]) for x in spec["sets"][arm["set"]]]
else:
    ref = [tuple(int(v[1:]) for v in n.split("/")) for n in spec["info"][a.set]["neurons"]]
d = float(spec["info"][a.set]["d"])
assert set(ref) <= set(pool), f"{len(set(ref) - set(pool))} of the {a.set} neurons are not in the pool"
u0 = zero_shot(pool, ref, 72)
assert Counter(l for l, _ in u0) == Counter(l for l, _ in ref)
spec["arms"]["U0"] = {k: v for k, v in arm.items() if k not in ("set", "dir")}
if "set" in arm:
    rn, wn = load_rn(a.resnorm), np.load(a.dict)["wnorm"]
    mine = [d * rn[l] / wn[l, j] for l, j in ref]
    err = max(abs(x / y - 1) for x, y in zip(mine, adds))
    print(json.dumps({"parity_cn256_adds_max_rel_err": round(err, 6)}))
    if err > 1e-3:
        raise SystemExit(3)
    spec["sets"]["U0"] = [[l, j, float(d * rn[l] / wn[l, j]), 2.0] for l, j in u0]
    spec["arms"]["U0"]["set"] = "U0"
else:
    import torch
    from safetensors import safe_open
    acc = {}
    with safe_open(a.gemma_model, framework="pt") as st:
        for l in sorted({l for l, _ in u0}):
            Wd = st.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float()
            g = st.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float()
            GW = Wd * g[:, None]
            for ll, j in u0:
                if ll == l:
                    acc[l] = acc.get(l, 0) + GW[:, j] / GW[:, j].norm()
    norms = {k: v["norm"] for k, v in spec["dirs"][arm["dir"]].items()}
    spec["dirs"]["U0"] = {str(l): {"vec": v.tolist(), "norm": float(norms.get(str(l)))} for l, v in acc.items()}
    spec["arms"]["U0"]["dir"] = "U0"
spec["info"]["U0"] = {"d": d, "neurons": [f"L{l}/N{j}" for l, j in u0], "overlap_with_" + a.set: len(set(u0) & set(ref)),
                      "rule": f"plan B zero-shot: random from the NORM_SAFETY pool L{a.l0}-{a.l1} ({len(pool)}) with {a.set}'s layer counts, rng 72"}
spec["rule"] = "plan B: arm U0 (zero-shot) added; other arms as before. " + spec["rule"]
out.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
print(json.dumps({"out": out.name, "pool": len(pool), "U0": len(u0), "overlap": len(set(u0) & set(ref)), "d": d}))
