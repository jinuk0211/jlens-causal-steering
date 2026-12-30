import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vb_arms as B
import vb_core as V
import vb_paper as Q

m, T, t0 = sys.argv[1], Path(os.environ["VB_TMP"]) / sys.argv[1], time.time()
(T / "cap").mkdir(parents=True)
B.Z = T
real, out = [], {}


def write(p, z):
    assert not p.exists(), f"{p} is already there"
    assert p.parent.is_dir(), p.parent
    json.dumps(z)
    out[p.name] = z


B.write = write
W0 = Q.Weights(m)
Q.Weights = lambda _: W0
D, NL = W0(10)[0].shape[0], {"q4": 32, "q9": 32, "g4": 42}[m]
rng = np.random.default_rng(1)
f32 = lambda *s: rng.normal(size=s).astype(np.float32)
np.savez(T / "cap" / f"rd_{m}.npz", refusal=f32(NL, D))
FOLDS = {"am": ["0", "1", "2"], "ad": Q.ad_groups(m)["use"], "pb": ["0", "1"]}
for b, folds in FOLDS.items():
    ed = {f: Q.safety_edit(b, m, f) for f in folds}
    ls = sorted({l for e in ed.values() for l in e["layers"]})
    z = {}
    for f in folds:
        z.update({"win_" + f: np.arange(60), "norm_" + f: np.full(len(ls), 50.0)})
    z["big"] = np.full((len(ls), D), 5.0)
    for f in folds:
        z.update({f"diff_{f}": f32(len(ls), D), f"mdiff_{f}": f32(len(ls), D), f"beta_{f}": np.tanh(f32(len(ls), D)), f"m2_{f}": f32(len(ls), D) ** 2, f"n_{f}": np.array([30, 40, 5])})
    if m == "g4":
        z.update(x=f32(120, len(ls), D), xw=np.arange(120) % 80)
    np.savez(T / "cap" / f"{b}_{m}.npz", folds=json.dumps(folds), layers=np.array(ls), **z)
    print(b, m, "layers", ls[0], "-", ls[-1], len(ls), "| safety edit size in steps", [round(V.rss({l: (B.norm(a[l]) / s[l]) ** 2 for l in a}), 2) for a, s in (Q.sizes(e, W0) for e in ed.values())],
          "| total added norm", [round(sum(B.norm(x) ** 2 for x in Q.sizes(e, W0)[0].values()) ** 0.5, 2) for e in ed.values()])
    sys.stdout.flush()
    so, sys.stdout = sys.stdout, open(os.devnull, "w")
    for B.GROUP in ("vec", "unit"):
        for size in ("1", "0.5", "2") if b == "am" else ("1",):
            B.SIZE, B.SFX = size, "" if size == "1" else "_x" + size.replace(".", "p")
            B.main(b, m)
    sys.stdout = so
s = Q.am_file(m)[1]
for sfx in ("", "_x0p5", "_x2"):
    zs = [v for k, v in out.items() if k.startswith(f"arms_vbam_{m}_vec{sfx}_f")]
    assert len(zs) == 3 and all(set(z["arms"]) == set(z["dirs"]) == {"caa", "rd"} for z in zs)
    zs = [v for k, v in out.items() if k.startswith(f"arms_vbam_{m}_unit{sfx}_f")]
    assert len(zs) == 3 and all(set(z["arms"]) == set(z["dirs"]) <= {"sadi", "aus"} for z in zs)
    print("AM", sfx or "_x1", [{a: z["info"][a].get("strength", "left out") for a in ("sadi", "aus")} for z in zs],
          "reached / target", [(z["info"]["sadi"].get("size_reached_in_steps"), z["info"]["aus"].get("size_reached_in_steps"), z["info"]["target_size_in_steps"]) for z in zs])
am = [v for k, v in out.items() if k.startswith(f"arms_vbam_{m}_vec_f")]
assert sorted(c for z in am for c in z["conditions"]) == sorted(s["conditions"]) and all(z["seeds"] == s["seeds"] and z["seed_off"] == s["seed_off"] for z in am)
print("AM goals per fold", [sorted({V.goal(c) for c in z["conditions"]}) for z in am], "runs", [len(z["conditions"]) * z["seeds"] for z in am], "window", am[0]["arms"]["caa"])
for k, arms in B.GROUPS.items():
    pb = out[f"arms_vb_{m}_{k}.json"]
    assert set(pb["sets"]) == {f"{a}@{i}" for a in arms for i in "01"} and pb["edit"] == "prename"
print(sorted(out), f"{time.time() - t0:.0f}s\nARMS_OK", m)
