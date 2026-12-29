"""Post-hoc ablation A2b (12-04 07:2x, pbg/ana): E4B at dose x PCT/100 with another same-layer random draw. python3 abl_garms.py SEED PCT
-> arms_s0nm64gd<PCT>r<SEED>.json in pb/ and pbc/: H1024 as s0nm64gd<PCT>; rH1024 = default_rng(SEED) draw (armsviox procedure, fold 0 then 1,
one random neuron per H neuron's layer, NN 10240); radd = sum of dose x resnorm[l] x unit gamma-scaled write (G4AM step 6). Seed 71 must give
back the rH1024 sets of s0nm64g (checked). base_r and H1024 replays are linked from s0nm64gd<PCT>."""
import json
import os
import sys
from pathlib import Path

import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

W = Path.cwd()
seed, pct = int(sys.argv[1]), int(sys.argv[2])
NN = 10240
src = json.loads((W / "pb" / f"arms_s0nm64gd{pct}.json").read_text(encoding="utf-8"))
orig = json.loads((W / "pb" / "arms_s0nm64g.json").read_text(encoding="utf-8"))
cat0 = src["cats"][0]
dose = float(src["info"]["dose"])
rn = np.load(W / "search" / "am" / "refstats.npz")["resnorm"]
mf = hf_hub_download(os.environ["PB_MODEL"], "model.safetensors", revision=os.environ["PB_REV"])


def draw(s):
    rng = np.random.default_rng(s)
    return {f: [(int(l), int(rng.integers(0, NN))) for l, _, _ in src["sets"][f"H1024@{f}"][cat0]] for f in (0, 1)}


chk = draw(71)
for f in (0, 1):
    assert [tuple(x[:2]) for x in orig["sets"][f"rH1024@{f}"][cat0]] == chk[f], f"seed 71 does not reproduce rH1024@{f}"
new = draw(seed)
cache = {}
with safe_open(mf, framework="pt") as st:
    def write(l):
        if l not in cache:
            Wd = st.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float().numpy()
            g = st.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float().numpy()
            cache[l] = Wd * g[:, None]
        return cache[l]
    for f in (0, 1):
        for l, j, lim in src["sets"][f"H1024@{f}"][cat0]:
            nw = np.linalg.norm(write(int(l))[:, int(j)])
            assert abs(lim * nw / (dose * rn[int(l)]) - 1) < 0.01, (l, j)
    sets = {k: v for k, v in src["sets"].items() if k.startswith("H1024")}
    radd = {k: v for k, v in src["radd"].items() if k.startswith("H1024")}
    for f in (0, 1):
        ent, d = [], {}
        for l, j in new[f]:
            c = write(l)[:, j]
            nw = float(np.linalg.norm(c))
            ent.append([l, j, dose * float(rn[l]) / nw])
            d[l] = d.get(l, 0) + dose * float(rn[l]) * c / nw
        sets[f"rH1024@{f}"] = {c: ent for c in src["cats"]}
        radd[f"rH1024@{f}"] = {str(l): v.astype(np.float32).tolist() for l, v in sorted(d.items())}
exp = f"s0nm64gd{pct}r{seed}"
spec = dict(src, sets=sets, radd=radd)
spec["info"] = dict(src["info"], **{f"random@{f}": [f"L{l}/N{j}" for l, j in new[f]] for f in (0, 1)}, random_seed=seed)
spec["rule"] = f"post-hoc ablation A2b (12-04): rH1024 = random draw seed {seed}; " + src["rule"]
for dname in ("pb", "pbc"):
    d = W / dname
    sp = dict(spec)
    if dname == "pbc":
        sp["rule"] = "confirmation on lane a5000 with the dev sets unchanged; " + spec["rule"]
    (d / f"arms_{exp}.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    for a in ("base_r", "H1024"):
        for fp in sorted((d / "replay").glob(f"s0nm64gd{pct}_{a}_s*")):
            dst = fp.with_name(fp.name.replace(f"s0nm64gd{pct}_", f"{exp}_", 1))
            if not dst.exists():
                os.symlink(os.readlink(fp) if fp.is_symlink() else fp.name, dst)
print(exp, "ok")
