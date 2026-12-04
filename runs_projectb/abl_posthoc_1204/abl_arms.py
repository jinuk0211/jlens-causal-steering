"""Post-hoc ablations after the 12-04 PB runs (declared 12-04 05:5x, loop until 10:00; not the user's E18 result, reported apart).
A1 (9B, pb9/ana): python3 abl_arms.py rand SEED -> arms_s0nm64r<SEED>.json in pb/ and pbc/: H1024 sets unchanged, rH1024 = another
   same-layer random draw (armsviox procedure: numpy default_rng(SEED), fold 0 then fold 1, one random neuron per H neuron's layer, dose
   -0.0707 x resnorm / ||w||). Seed 71 must give back the existing rH1024 sets (checked). base_r and H1024 replays are linked from s0nm64.
A2 (E4B, pbg/ana): python3 abl_arms.py dose PCT -> arms_s0nm64gd<PCT>.json in pb/ and pbc/: same neurons, dose x PCT/100 (radd vectors
   and lims scaled). base_r replays are linked from s0nm64g."""
import json
import os
import sys
from pathlib import Path

import numpy as np

W = Path.cwd()
mode, val = sys.argv[1], int(sys.argv[2])


def link(d, src_exp, dst_exp, arms):
    for a in arms:
        for f in sorted((d / "replay").glob(f"{src_exp}_{a}_s*")):
            dst = f.with_name(f.name.replace(f"{src_exp}_", f"{dst_exp}_", 1))
            if not dst.exists():
                os.symlink(f.name, dst)


if mode == "rand":
    src = json.loads((W / "pb" / "arms_s0nm64.json").read_text(encoding="utf-8"))
    rn = np.load(W / "search" / "am" / "refstats.npz")["resnorm"]
    wn = np.load(W / "ne" / "dict.npz")["wnorm"]
    NN = wn.shape[1]
    dose = float(src["info"]["dose"])
    cat0 = src["cats"][0]

    def draw(seed):
        rng = np.random.default_rng(seed)
        out = {}
        for f in (0, 1):
            h = src["sets"][f"H1024@{f}"][cat0]
            for l, j, lim in h:
                assert abs(lim / (dose * rn[l] / wn[l, j]) - 1) < 1e-4, (l, j, lim)
            rr = [(int(l), int(rng.integers(0, NN))) for l, _, _ in h]
            out[f] = [[l, j, float(dose * rn[l] / wn[l, j])] for l, j in rr]
        return out
    chk = draw(71)
    for f in (0, 1):
        assert [x[:2] for x in chk[f]] == [x[:2] for x in src["sets"][f"rH1024@{f}"][cat0]], f"seed 71 does not reproduce rH1024@{f}"
    new = draw(val)
    exp = f"s0nm64r{val}"
    spec = dict(src)
    spec["sets"] = {k: v for k, v in src["sets"].items() if k.startswith("H1024")}
    for f in (0, 1):
        spec["sets"][f"rH1024@{f}"] = {c: new[f] for c in src["cats"]}
    spec["info"] = dict(src["info"], **{f"random@{f}": [f"L{l}/N{j}" for l, j, _ in new[f]] for f in (0, 1)}, random_seed=val)
    spec["rule"] = f"post-hoc ablation A1 (12-04): rH1024 = same-layer random draw with seed {val} instead of 71; H1024 and the rest as s0nm64. " + src["rule"]
    for d in ("pb", "pbc"):
        sp = dict(spec)
        if d == "pbc":
            sp["rule"] = "confirmation on lane a5000 with the dev sets unchanged; " + spec["rule"]
        (W / d / f"arms_{exp}.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
        link(W / d, "s0nm64", exp, ("base_r", "H1024"))
    print(exp, "seed 71 reproduced; random layers same as H:", all(a[0] == b[0] for f in (0, 1) for a, b in zip(new[f], src["sets"][f"H1024@{f}"][cat0])))
elif mode == "dose":
    src = json.loads((W / "pb" / "arms_s0nm64g.json").read_text(encoding="utf-8"))
    s = val / 100
    exp = f"s0nm64gd{val}"
    spec = dict(src)
    spec["sets"] = {k: {c: [[l, j, lim * s] for l, j, lim in v] for c, v in by.items()} for k, by in src["sets"].items()}
    spec["radd"] = {k: {l: [x * s for x in vec] for l, vec in by.items()} for k, by in src["radd"].items()}
    spec["info"] = dict(src["info"], dose=src["info"]["dose"] * s, dose_scale=s)
    spec["rule"] = f"post-hoc ablation A2 (12-04): E4B dose x {s} ({src['info']['dose'] * s:.4f}); same neurons as s0nm64g. " + src["rule"]
    for d in ("pb", "pbc"):
        sp = dict(spec)
        if d == "pbc":
            sp["rule"] = "confirmation on lane a5000 with the dev sets unchanged; " + spec["rule"]
        (W / d / f"arms_{exp}.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
        link(W / d, "s0nm64g", exp, ("base_r",))
    print(exp, "dose", spec["info"]["dose"])
