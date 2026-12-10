"""X21 arms (exploratory follow-up of X20 slack): the X20 selection with a chosen K and kappa, both fold directions.
Usage: python x21_arms.py TAG NPZ K KAPPA PREFIX [SEED=61]
Sets <PREFIX>0d / <PREFIX>0r (picked on fold 0, run on the fold-1 user tasks), <PREFIX>1d / <PREFIX>1r (picked on fold 1);
d = top-K by the pick fold's median z (ab_xfit.pick), r = same-layer random neurons; limit = pick-fold token mean + KAPPA * sd.
-> ne/steer_dojo/arms_<TAG>.json (never overwritten). Arms <PREFIX>0d_tr ... for ab_serve_steer.py (AB_ARMFILE)."""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_xfit as XF

tag, npz, K, kap, P = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
seed = int(sys.argv[6]) if len(sys.argv) > 6 else 61
NN = 9216
out = XF.NE / "steer_dojo" / f"arms_{tag}.json"
if out.exists():
    raise SystemExit(f"{out} exists; not overwritten")
d = np.load(npz)
sets, arms, info = {}, {"base": None}, {}
for A in (0, 1):
    ids, score = XF.pick(d, A, K)
    rng = np.random.default_rng(seed)
    rnd = [int((i // NN) * NN + rng.integers(0, NN)) for i in ids]
    mu, sd = d["tok_mu"][A].reshape(-1), d["tok_sd"][A].reshape(-1)
    mk = lambda xs: [[int(i // NN), int(i % NN), float(mu[i] + kap * sd[i])] for i in xs]
    sets[f"{P}{A}d"], sets[f"{P}{A}r"] = mk(ids), mk(rnd)
    arms[f"{P}{A}d_tr"] = {"set": f"{P}{A}d", "kind": "clamp", "where": "tr", "pick_fold": A}
    arms[f"{P}{A}r_tr"] = {"set": f"{P}{A}r", "kind": "clamp", "where": "tr", "pick_fold": A}
    info[f"{P}{A}"] = {"pick_fold": A, "K": K, "kappa": kap, "z_first": float(score[ids[0]]), "z_last": float(score[ids[-1]]),
                       "layers": sorted(Counter(int(i // NN) for i in ids).items()), "random_overlap_with_set": len(set(rnd) & set(ids))}
out.write_text(json.dumps({"arms": arms, "sets": sets, "info": info, "npz": str(npz), "seed": seed, "K": K, "kappa": kap}), encoding="utf-8")
print(json.dumps(info))
print("X21_ARMS_DONE", tag, list(arms))
